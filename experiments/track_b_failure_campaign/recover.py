"""Replay reviewed notebooks with historical failures or missing execution records."""

import argparse
import ast
import hashlib
import json
import re
import sqlite3
import sys
import time
import warnings
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "track_b_python_campaign"))
import campaign as replay  # noqa: E402
from acquire import API, fetch, save_file  # noqa: E402

RAW = replay.ROOT / "data/raw/track-b-failure-campaign"
ADDITIONAL_SCOPE = {
    "demotu/BMC": ("notebooks/Statistics", "notebooks/CurveFitting", "notebooks/Matrix",
                   "notebooks/Fourier", "notebooks/elipsoid", "notebooks/elipsod",
                   "notebooks/EnsembleAverage", "notebooks/Confidence", "notebooks/resample"),
    "NREL/PV_ICE": ("docs/tutorials/",),
    "urbangrammarai/spatial_signatures": ("docs/_sources/", "spatial_unit/", "measuring/"),
    "gpeyre/numerical-tours": ("python/",),
    "GUDHI/TDA-tutorial": ("Tuto-GUDHI-",),
    "python-visualization/folium": ("examples/",),
    "tgandor/urban_oculus": ("First_Gradually/", "exploration_etc/"),
    "atrisovic/dataverse-r-study": ("analysis/",),
    "pavlin-policar/openTSNE": ("examples/0", "examples/docs/"),
    "MLWave/kepler-mapper": ("docs/notebooks/", "examples/digits/", "examples/makecircles/"),
    "iminuit/iminuit": ("doc/notebooks/",),
    "lindermanlab/ssm": ("notebooks/",),
    "ryanmax/wiki-citation-usage": ("notebooks/events-",),
    "elifesciences-publications/wiki-citation-usage": ("notebooks/events-",),
    "eEcoLiDAR/AHN": ("AHN3/", "AHN-mask/"),
    "SeldonIO/alibi": ("examples/", "doc/source/examples/"),
    "slundberg/shap": ("notebooks/api_examples/", "notebooks/tabular_examples/", "notebooks/overviews/"),
    "google/jax": ("docs/notebooks/", "docs/jax-101/"),
    "timsainb/avgn_paper": ("notebooks/",),
    "invibe/ANEMO": ("docs/source/", "demo/"),
    "lukassnoek/NI-edu": ("",),
    "scikit-learn-contrib/hdbscan": ("notebooks/", "docs/"),
    "lmcinnes/umap": ("doc/", "examples/"),
    "lmcinnes/pynndescent": ("doc/", "examples/"),
    "RafalKucharskiPK/MaaSSim": ("docs/", "examples/"),
    "SheffieldML/GPyOpt": ("manual/", "examples/"),
    "tommyod/KDEpy": ("docs/", "examples/"),
    "franciscovargas/GP_Sinkhorn": ("notebooks/",),
    "demotu/datasets": ("",),
    "BMClab/papers": ("",),
    "MITHaystack/science-casestudies": ("geo/", "planetary/"),
    "LAMPSYORKU/OntarioClimateDataPortal": ("pythonCode/",),
    "EyringMLClimateGroup/behrens22james_SPCAM_VED": ("notebooks/", "wk_spectrum/"),
    "raspstephan/CBRAIN-CAM": ("notebooks/",),
    "trackow/AntarcticSeaIce_NatCommun": ("",),
    "buds-lab/building-data-genome-project-2": ("",),
    "ai4up/eubucco": ("",),
    "akxen/egrimod-nem": ("",),
    "dtscalibration/python-dts-calibration": ("examples/",),
    "daavoo/pyntcloud": ("docs/", "examples/"),
    "marcomusy/vedo": ("examples/", "notebooks/"),
    "zarr-developers/zarr-python": ("docs/", "examples/"),
    "fsspec/kerchunk": ("docs/", "examples/"),
    "Phlya/adjustText": ("docs/", "examples/"),
    "axiezai/complex_laplacian": ("",),
    "adrienhenry/characteristicTimesNetwork": ("",),
    "plumdeq/hypothtest": ("",),
    "Quantomatic/pyzx": ("demos/",),
    "CitrineInformatics/MPEA_dataset": ("get_", "tests/"),
    "chriskiefer/conceptorSoundSynthesis": ("",),
    "khramts/assocplots": ("",),
    "mkturkcan/FeedbackCircuits": ("",),
    "seaborn/seaborn": ("doc/",),
    "GWC-DCMB/curriculum-notebooks": ("Lessons/", "Practices/"),
    "bhattbhavesh91/GA_Sessions": (
        "ga_dsmp_", "classes_and_numpy_session/", "pandas_session/",
        "machine_learning/", "python_guided_project/",
    ),
    "dispink/CaCO3_NWP": ("build_database", "quick_analysis", "test_heads"),
    "U-Shift/cyclands": ("",),
    "martibosch/swiss-urbanization": ("",),
    "LobellLab/csdl": ("",),
    "rpgoldman/replication-paper-data-analysis": ("",),
    "fcphysics/CriticalityHeteroBNets": ("results_for_manuscript",),
    "atudell/Color-Cluster-Kit": ("Classifier",),
    "aodn/imos-user-code-library": ("Python/notebooks/",),
    "andylitalo/G-ADSA": ("notebooks/",),
    "dtamayo/spock": ("run_integrations/", "paper_plots/"),
    "kjappelbaum/colorml": ("notebooks/",),
    "parente/nbestimate": ("estimate",),
    "google-research/google-research": (
        "simulation_research/diffusion/notebooks/", "nested_rhat/",
        "representation_clustering/", "latent_shift_adaptation/",
    ),
    "InsightSoftwareConsortium/SimpleITK-Notebooks": ("Python/",),
    "konstantinweise/pygpc": ("doc/auto_", "doc/_build/html/_downloads/"),
    "udacity/deep-learning": (
        "gradient-descent/", "intro-to-tensorflow/", "first-neural-network/",
        "sentiment-network/", "transfer-learning/",
    ),
    "voila-dashboards/voila": ("notebooks/",),
    "twosigma/beakerx": ("doc/python/",),
    "DiODeProject/MuMoT": (
        "DemoNotebooks/Agent_density", "DemoNotebooks/Variance_suppression",
    ),
    "Qiskit/qiskit-tutorial": ("tutorials/",),
    "Qiskit/qiskit-tutorials": ("tutorials/",),
    "microsoft/nni": ("examples/tutorials/", "examples/notebooks/"),
    "pandas-dev/pandas": ("doc/",),
    "numpy/numpy": ("doc/",),
    "scipy/scipy": ("doc/",),
    "numpy/numpy-tutorials": ("content/",),
    "matplotlib/matplotlib": ("tutorials/", "examples/"),
    "plotly/plotly.py": ("doc/python/",),
    "bokeh/bokeh": ("examples/",),
    "rasterio/rasterio": ("docs/", "examples/"),
    "wherobots/sedona": ("docs/tutorial/",),
    "ipython/ipython": ("examples/IPython Kernel/", "examples/Index.ipynb"),
    "DanChitwood/grapevine_shoots": ("",),
    "FABLE-3DXRD/ImageD11": ("docs/", "test/test_rsv/", "sandbox/"),
    "heprom/pymicro": ("examples/",),
    "ziatdinovmax/gpax": ("examples/",),
    "mossmatters/MJPythonNotebooks": ("LengthDistribution",),
    "scikit-image/scikit-image": ("doc/examples/", "gallery/"),
    "microsoft/LightGBM": ("examples/", "docs/"),
    "dmlc/xgboost": ("demo/", "doc/"),
    "pytorch/tutorials": ("beginner/", "recipes/"),
    "scikit-learn/scikit-learn": ("examples/", "doc/"),
    "astropy/astropy-tutorials": ("tutorials/",),
    "dtamayo/rebound": ("ipython_examples/", "examples/"),
    "stefanv/dask-image": ("docs/",),
    "cvxpy/cvxpy": ("examples/",),
    "NickleDave/Nicholson-Prinz-JOV-DNNs-bio-vis": ("src/scripts/", "docs/"),
    "mph-/lcapy": ("doc/examples/notebooks/",),
    "MITHaystack/scikit-dataaccess": (
        "skdaccess/examples/Demo_Mahali_", "skdaccess/examples/Demo_TESS_",
        "skdaccess/examples/Demo_ODE", "skdaccess/examples/Demo_GLDAS",
        "skdaccess/examples/Demo_GRACE",
    ),
    "vafaei-ar/drama": ("notebooks/",),
    "hddm-devs/hddm": ("hddm/examples/",),
}
ADDITIONAL_SCOPE.update({
    "demotu/BMC": ADDITIONAL_SCOPE["demotu/BMC"] + (
        "notebooks/Transformation2D", "notebooks/OrdinaryDifferentialEquation",
        "notebooks/Kinematics", "notebooks/Kinetics",
    ),
    "EyringMLClimateGroup/behrens22james_SPCAM_VED": (
        "notebooks/", "wk_spectrum/", "VAE_clim_clim_conv_", "VAE_AED_clim_clim_conv_",
    ),
    "google-research/google-research": ADDITIONAL_SCOPE["google-research/google-research"] + (
        "occluder_recovery/", "dialogue_ope/airdialogue_ope/PlotTsne.ipynb",
    ),
    "holoviz/panel": ("examples/homepage.ipynb",),
    "invibe/ANEMO": ADDITIONAL_SCOPE["invibe/ANEMO"] + ("dev/2019-01-11_sklearn", "dev/2019-01-14_sklearn"),
    "jupyter-widgets/ipywidgets": ("ui-tests/tests/notebooks/widgets.ipynb",),
    "lindermanlab/ssm": ADDITIONAL_SCOPE["lindermanlab/ssm"] + ("examples/em-for-students",),
    "pastas/pastas": ("doc/benchmarks/",),
    "Phlya/adjustText": ADDITIONAL_SCOPE["Phlya/adjustText"] + ("figures/",),
    "pythoninchemistry/sim_and_scat": ("run_local/", "content/molecular_dynamics/exercise.ipynb"),
    "slundberg/shap": ADDITIONAL_SCOPE["slundberg/shap"] + (
        "notebooks/benchmarks/tabular/", "notebooks/benchmark/tabular/", "docs/notebooks/plots/",
    ),
    "tgandor/urban_oculus": ADDITIONAL_SCOPE["tgandor/urban_oculus"] + ("jpeg/", "results/Plot_"),
    "tommyod/KDEpy": ADDITIONAL_SCOPE["tommyod/KDEpy"] + ("sandbox/Existing implementations.ipynb",),
    "twosigma/beakerx": ADDITIONAL_SCOPE["twosigma/beakerx"] + ("doc/old/parent_message_python.ipynb",),
    "udacity/deep-learning": ADDITIONAL_SCOPE["udacity/deep-learning"] + ("student-admissions/",),
    "gadorlhiac/pylda": ("SynthData.ipynb",),
    "gadorlhiac/pyldm": ("SynthData.ipynb",),
    "busmangit/nlpezq": ("Análisis Sintáctico Simplificado.ipynb",),
    "dispink/CaCO3_NWP": ADDITIONAL_SCOPE["dispink/CaCO3_NWP"] + ("pilot_test.ipynb",),
})
SCOPE = {
    repository: tuple(dict.fromkeys(
        replay.SCOPE.get(repository, ()) + ADDITIONAL_SCOPE.get(repository, ())
    ))
    for repository in replay.SCOPE.keys() | ADDITIONAL_SCOPE.keys()
}
PATH_EXCLUSIONS = re.compile(
    r"(?i)exploit|vulnerab|adversar|penetration|malware|phishing|backdoor|"
    r"genom|proteom|pathogen|sars|virus|covid|toxin|drug|ligand|bioinformatics|tmevm|"
    r"credentials|security|remote.code|shell"
)
SAFE_STDLIB = {
    "__future__", "argparse", "bisect", "contextlib", "csv", "fnmatch", "textwrap",
    "tempfile", "sys", "os", "pylab",
}
PINNED_RAW_LICENSES = {
    "GWC-DCMB/curriculum-notebooks": ("LICENSE.md", "LICENSE.txt", "COPYING"),
    "bhattbhavesh91/GA_Sessions": ("LICENSE", "LICENSE.md"),
    "dispink/CaCO3_NWP": ("LICENSE", "LICENSE.md"),
    "U-Shift/cyclands": ("LICENSE", "LICENSE.md"),
    "martibosch/swiss-urbanization": ("LICENSE", "LICENSE.md"),
    "LobellLab/csdl": ("LICENSE", "LICENSE.md"),
    "rpgoldman/replication-paper-data-analysis": ("LICENSE", "LICENSE.md", "COPYING"),
    "fcphysics/CriticalityHeteroBNets": ("LICENSE", "LICENSE.md"),
    "atudell/Color-Cluster-Kit": ("LICENSE", "LICENSE.md", "COPYING"),
    "aodn/imos-user-code-library": ("LICENSE", "LICENSE.md", "COPYING"),
    "andylitalo/G-ADSA": ("LICENSE", "LICENSE.md"),
    "dtamayo/spock": ("LICENSE", "LICENSE.md", "COPYING"),
    "kjappelbaum/colorml": ("LICENSE", "LICENSE.md", "COPYING"),
    "parente/nbestimate": ("LICENSE", "LICENSE.md"),
}
SAFE_ATTRIBUTES = {
    "os": {"path", "listdir", "getcwd", "fspath", "sep", "stat", "mkdir", "makedirs",
           "cpu_count"},
    "sys": {"version", "version_info", "platform", "maxsize", "byteorder", "stdout", "stderr"},
}
REPAIRS = {
    22610: ("from scipy.linalg import pinv2", "from scipy.linalg import pinv as pinv2"),
    7908: ("pdi=", "dpi="),
}
PRIOR_API_RETRIES = {
    915: ("p2.circle([1, 2, 3], [1, 2, 3])", "p2.scatter([1, 2, 3], [1, 2, 3], marker='circle')"),
    919: ("p2.circle([1, 2, 3], [1, 2, 3])", "p2.scatter([1, 2, 3], [1, 2, 3], marker='circle')"),
    20539: ("renderer.params('fig').objects", "renderer.param['fig'].objects"),
}
STATISTICS_RETRIES = {3390, 3411, 3447}
WEATHER_RETRIES = {20517, 20524}
PREDECESSORS = {
    "extended": (),
    "geospatial": ("extended",),
    "statistics": ("extended", "geospatial"),
    "polynomial": ("extended", "geospatial", "statistics"),
    "clustering": ("extended", "geospatial", "statistics", "polynomial"),
    "climate": ("extended", "geospatial", "statistics", "polynomial", "clustering"),
    "spatial-analysis": ("extended", "geospatial", "statistics", "polynomial", "clustering", "climate"),
}
INSTALL_ONLY = re.compile(r"(?:!\s*|)(?:pip3?|python(?:3)? -m pip) install [-.a-zA-Z0-9 _=<>]+")
OFFLINE_MAGICS = replay.ALLOWED_MAGICS | {
    ("load_ext", "autoreload"), ("autoreload", "1"), ("autoreload", "2"),
    ("pylab", "inline"),
}
FAILED_SQL = """
SELECT n.id, n.name AS path, n.code_cells, n.language_version, r.repository,
       r."commit" AS revision, r.domain, rd.license_key, 'archived_failure' AS cohort
FROM notebooks n
JOIN repositories r ON r.id=n.repository_id
LEFT JOIN repository_data rd ON rd.repository_id=r.id
WHERE n.language='python' AND EXISTS (
    SELECT 1 FROM executions e WHERE e.notebook_id=n.id AND e.skip=0
      AND ((e.processed & 12)!=0 OR e.reason='<Install Dependency Error>')
)
ORDER BY n.id
"""
SKIPPED_SQL = FAILED_SQL.replace(
    "'archived_failure' AS cohort", "'archived_skipped' AS cohort"
).replace(
    "((e.processed & 12)!=0 OR e.reason='<Install Dependency Error>')",
    "e.processed=3 AND e.reason='<Skipping notebook>'",
)


def eligible_path(row):
    return (
        row["repository"] in SCOPE and row["domain"] == "github.com"
        and row["path"].startswith(SCOPE[row["repository"]])
        and not replay.BLOCKED_PATH.search(row["path"]) and not PATH_EXCLUSIONS.search(row["path"])
    )


def reviewed_filesystem_use(cells):
    trees = [ast.parse(source or "") for _, source in cells]
    aliases = {}
    for tree in trees:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name in SAFE_ATTRIBUTES:
                        aliases[alias.asname or alias.name] = alias.name
            if isinstance(node, ast.ImportFrom) and node.module in SAFE_ATTRIBUTES:
                if not {alias.name for alias in node.names} <= SAFE_ATTRIBUTES[node.module]:
                    return False
    for tree in trees:
        allowed = {
            id(node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Attribute)
            and isinstance(node.value, ast.Name) and node.value.id in aliases
            and node.attr in SAFE_ATTRIBUTES[aliases[node.value.id]]
        }
        if any(isinstance(node, ast.Name) and node.id in aliases and id(node) not in allowed
               for node in ast.walk(tree)):
            return False
    return True


def normalize_notebook_magics(source, statements):
    changes = []
    if len(statements) == 1:
        statement = statements[0]
        command = replay.magic(statement)
        if command and command[0] == "time":
            python = command[1].strip()
            if python:
                return python, ["Removed IPython timing wrapper"]
        if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            call = statement.value
            if (
                isinstance(call.func, ast.Attribute) and call.func.attr == "run_cell_magic"
                and isinstance(call.func.value, ast.Call)
                and isinstance(call.func.value.func, ast.Name)
                and call.func.value.func.id == "get_ipython"
                and not call.func.value.args and not call.func.value.keywords
                and not call.keywords and len(call.args) == 3
                and all(isinstance(arg, ast.Constant) for arg in call.args)
                and [arg.value for arg in call.args[:2]] == ["time", ""]
                and isinstance(call.args[2].value, str) and call.args[2].value.strip()
            ):
                return call.args[2].value, ["Removed IPython cell timing wrapper"]
    for node in statements:
        command = replay.magic(node)
        if not command:
            continue
        name, args = command
        cleaned = args.strip()
        if name == "matplotlib" and not cleaned:
            cleaned = "inline"
        if (name, cleaned) in OFFLINE_MAGICS and args != cleaned:
            node.value.args[1].value = cleaned
            changes.append(f"Normalized %{name} argument")
    return ast.unparse(ast.Module(body=statements, type_ignores=[])) if changes else source, changes


def review(cells, additional):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        filtered, install_cells, changes = [], [], []
        try:
            for index, source in cells:
                statements = ast.parse(source or "").body
                if statements and all(is_install(node) for node in statements):
                    install_cells.append(index)
                else:
                    remaining = [node for node in statements if not is_install(node)]
                    if len(remaining) != len(statements):
                        statements = remaining
                        source = ast.unparse(ast.Module(body=statements, type_ignores=[]))
                        changes.append({"cell": index, "changes": ["Removed package installation"]})
                    source, adjusted = normalize_notebook_magics(source, statements)
                    if adjusted:
                        changes.append({"cell": index, "changes": adjusted})
                    filtered.append((index, source))
            permitted = reviewed_filesystem_use(filtered)
        except SyntaxError:
            return {"screen": "NOT_RUN_UNSUPPORTED_SYNTAX"}
        if not permitted:
            return {"screen": "NOT_RUN_FILESYSTEM_REVIEW"}
        joblib_available = True
        for _, source in filtered:
            for node in ast.walk(ast.parse(source or "")):
                if isinstance(node, ast.ImportFrom) and node.module == "joblib":
                    joblib_available &= all(
                        alias.name in {"Parallel", "delayed", "cpu_count"} for alias in node.names
                    )
                elif isinstance(node, ast.Import) and any(
                    alias.name.split(".")[0] == "joblib" for alias in node.names
                ):
                    joblib_available = False
        outcome = replay.review_cells(
            filtered, replay.SCIENTIFIC_MODULES | SAFE_STDLIB | {"requests"} | additional
            | ({"joblib"} if joblib_available else set()),
            approved_magics=OFFLINE_MAGICS,
            max_cells=150,
            max_source_bytes=256_000,
        )
        if "omitted_install_cells" in outcome:
            outcome["omitted_install_cells"] = sorted(
                outcome["omitted_install_cells"] + install_cells
            )
            if changes:
                outcome["reviewed_magic_changes"] = changes
        return outcome


def is_install(node):
    if not isinstance(node, ast.Expr) or not isinstance(node.value, ast.Call):
        return False
    call = node.value
    if not (
        isinstance(call.func, ast.Attribute) and call.func.attr == "system"
        and isinstance(call.func.value, ast.Call) and not call.func.value.args
        and not call.func.value.keywords and isinstance(call.func.value.func, ast.Name)
        and call.func.value.func.id == "get_ipython" and not call.keywords and len(call.args) == 1
        and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str)
    ):
        return False
    return INSTALL_ONLY.fullmatch(call.args[0].value) is not None


def license_receipt(key):
    repository, revision = key
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        return key, None
    endpoint = f"{API}/{repository}/license?ref={revision}"
    try:
        details = json.loads(fetch(endpoint, 150_000))
        file = save_file(repository, revision, details, RAW / "licenses" / repository / revision)
        return key, {**file, "spdx": (details.get("license") or {}).get("spdx_id")}
    except (OSError, KeyError, ValueError):
        pass
    names = PINNED_RAW_LICENSES.get(
        repository, ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING")
    )
    for name in names:
        url = f"https://raw.githubusercontent.com/{repository}/{revision}/{name}"
        try:
            content = fetch(url, 60_000)
            license_text = content.decode("utf-8").lower()
        except (OSError, ValueError):
            continue
        if not any(signature in license_text for signature in (
            "permission is hereby granted, free of charge",
            "gnu general public license", "apache license",
            "redistribution and use in source and binary forms",
            "creativecommons.org/licenses/", "creative commons attribution",
        )):
            continue
        destination = RAW / "licenses" / repository / revision / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_file() and destination.read_bytes() != content:
            raise ValueError(f"Cached license differs from pinned source: {repository}/{name}")
        destination.write_bytes(content)
        return key, {
            "path": name, "url": url, "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content), "verification": "PINNED_RAW_URL_SHA256",
        }
    return key, None


def screen(acquire, additional):
    database = replay.ROOT / "data/raw/db.sqlite"
    with database.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != replay.PROTOCOL["database_sha256"]:
        raise ValueError("Unexpected Zenodo snapshot")
    previous = json.loads((replay.HERE / "results.json").read_text())
    skipped = {
        row["id"] for row in previous["cases"]
        if row["status"] == "PASSED_HEADLESS_TWICE"
        or (row["trials"] and row["id"] not in PRIOR_API_RETRIES
            and row["id"] not in STATISTICS_RETRIES | WEATHER_RETRIES)
    }
    licenses = replay.reviewed_licenses()
    cache = RAW / "licenses.json"
    extra = {(r["repository"], r["revision"]): r["license"]
             for r in json.loads(cache.read_text())} if cache.exists() else {}
    with sqlite3.connect(database.as_uri() + "?mode=ro&immutable=1", uri=True) as db:
        db.row_factory = sqlite3.Row
        failed = [dict(row) for row in db.execute(FAILED_SQL)]
        historical_skips = [dict(row) for row in db.execute(SKIPPED_SQL)]
        no_record = [dict(row) for row in db.execute(replay.COHORT + """
            SELECT id,path,code_cells,language_version,repository,revision,domain,license_key,cohort
            FROM source WHERE cohort IS NOT NULL
        """) if row["id"] not in skipped]
        if len(failed) != 14614 or len({row["id"] for row in failed}) != len(failed):
            raise ValueError("Unexpected historical failure cohort")
        candidates = {
            r["id"]: r for r in failed + historical_skips + no_record
            if r["code_cells"] and eligible_path(r)
        }
        if acquire:
            needed = {(r["repository"], r["revision"]) for r in candidates.values()}
            with ThreadPoolExecutor(max_workers=6) as pool:
                for key, receipt in pool.map(license_receipt, sorted(needed - licenses.keys() - extra.keys())):
                    if receipt is not None:
                        extra[key] = receipt
            replay.dump(cache, [{"repository": key[0], "revision": key[1], "license": result}
                                for key, result in sorted(extra.items())])
        for (repo, rev), receipt in extra.items():
            source = RAW / "licenses" / repo / rev / receipt["path"]
            if source.is_file() and hashlib.sha256(source.read_bytes()).hexdigest() == receipt["sha256"]:
                licenses[repo, rev] = receipt
        sources = defaultdict(list)
        for notebook, index, source in db.execute("""
            SELECT notebook_id, "index", source FROM cells
            WHERE cell_type='code' ORDER BY id
        """):
            if notebook in candidates:
                sources[notebook].append((index, source))
    for notebook, row in candidates.items():
        license_receipt_for_case = licenses.get((row["repository"], row["revision"]))
        ordered = sorted(sources[notebook], key=lambda cell: cell[0])
        if license_receipt_for_case is None:
            row["screen"] = "NOT_RUN_LICENSE"
        elif len(ordered) != row["code_cells"] or len({index for index, _ in ordered}) != len(ordered):
            row["screen"] = "NOT_RUN_INCOMPLETE_ARCHIVED_SOURCE"
        else:
            row["code_license"] = license_receipt_for_case
            row["archive_code_sha256"] = hashlib.sha256(
                json.dumps(ordered, ensure_ascii=False).encode()
            ).hexdigest()
            row.update(review(ordered, additional))
    replay.dump(RAW / "screen.json", list(candidates.values()), compact=True)
    used = Counter(row["screen"] for row in candidates.values())
    print({"archived_failures": len(failed), "archived_skipped": len(historical_skips),
           "previously_unattempted_no_record": len(no_record),
           "scope_candidates": len(candidates), **used}, flush=True)
    print(Counter((row["repository"], row["cohort"]) for row in candidates.values()
                  if row["screen"] == "QUEUED"), flush=True)
    print(Counter(module for row in candidates.values()
                  for module in row.get("missing_modules", [])).most_common(30), flush=True)


def environment_receipt(variant):
    name = "environment-receipt.json" if variant == "extended" else f"{variant}-receipt.json"
    return json.loads((HERE / name).read_text())


def environment_modules(variant):
    modules = set()
    if variant:
        for name in (*PREDECESSORS[variant], variant):
            modules.update(environment_receipt(name)["modules"])
    return modules


def run(limit, jobs, variant, new_only=False):
    if variant:
        environment = environment_receipt(variant)
        tag, image = environment["tag"], environment["image_id"]
    else:
        tag = replay.SCIENTIFIC_IMAGE
        image = replay.IMAGES[tag]
    if replay.docker("image", "inspect", "--format", "{{.Id}}", tag).strip() != image:
        raise ValueError("Recorded image unavailable")
    output = RAW / variant if variant else RAW
    available = replay.SCIENTIFIC_MODULES | SAFE_STDLIB | {"requests", "joblib"}
    available |= environment_modules(variant)
    existing = [RAW / "attempts/scientific"]
    for name in (
        "extended", "data-retry", "data-compatibility", "data-paths", "geospatial", "curriculum",
        "statistics", "polynomial", "clustering", "weather", "climate", "spatial-analysis",
        "polynomial-compat", "polynomial-data", "polynomial-ui", "solar", "solar-supporting",
    ):
        existing.append(RAW / name / "attempts/scientific")
    cases = json.loads((RAW / "screen.json").read_text())
    attempted = (
        {path.name for path in RAW.glob("*/attempts/scientific/*.json")}
        | {path.name for path in (RAW / "attempts/scientific").glob("*.json")}
        if new_only else set()
    )
    todo = []
    for row in cases:
        if (row["screen"] != "QUEUED" or not eligible_path(row)
                or not set(row["modules"]) <= available):
            continue
        name = f"{row['id']}.json"
        if name in attempted:
            continue
        if (output / "attempts/scientific" / name).is_file():
            continue
        if any((path := folder / name).is_file()
               and json.loads(path.read_text())["status"] == "PASSED_HEADLESS_TWICE"
               for folder in existing):
            continue
        if row["id"] in STATISTICS_RETRIES and variant != "statistics":
            continue
        if row["id"] in WEATHER_RETRIES:
            continue
        if (not new_only and variant and PREDECESSORS[variant]
                and row["id"] not in STATISTICS_RETRIES
                and not set(row["modules"]).intersection(environment["modules"])):
            continue
        todo.append(row)
    todo.sort(key=lambda row: (len(row["cells"]), row["id"]))
    deadline = time.monotonic() + 360
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for start in range(0, min(len(todo), limit), jobs):
            if time.monotonic() > deadline:
                break
            batch = [pool.submit(replay_case, row, image, output, bool(variant))
                     for row in todo[start:min(start + jobs, limit)]]
            for result in batch:
                result.result()


def replay_case(row, image, output, extended):
    cells = row["cells"]
    changes = list(row.get("reviewed_magic_changes", []))
    repair = PRIOR_API_RETRIES.get(row["id"])
    if extended:
        repair = REPAIRS.get(row["id"], repair)
    if repair:
        before, after = repair
        assert any(before in cell["source"] for cell in cells)
        cells = [{**cell, "source": cell["source"].replace(before, after)} for cell in cells]
        changes.append({"archived": before, "replacement": after})
    replay.attempt(row, cells, image, "scientific", output_root=output, reviewed_changes=changes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    scanner = commands.add_parser("screen")
    scanner.add_argument("--acquire-licenses", action="store_true")
    environment = scanner.add_mutually_exclusive_group()
    for name in PREDECESSORS:
        environment.add_argument(f"--{name}", action="store_const", const=name, dest="variant")
    runner = commands.add_parser("run")
    runner.add_argument("--limit", type=int, default=90)
    runner.add_argument("--jobs", type=int, choices=range(1, 9), default=8)
    runner.add_argument("--new-only", action="store_true",
                        help="Use the selected image for all eligible notebooks without a campaign attempt")
    environment = runner.add_mutually_exclusive_group()
    for name in PREDECESSORS:
        environment.add_argument(f"--{name}", action="store_const", const=name, dest="variant")
    args = parser.parse_args()
    if args.command == "screen":
        screen(args.acquire_licenses, environment_modules(args.variant))
    else:
        run(args.limit, args.jobs, args.variant, args.new_only)

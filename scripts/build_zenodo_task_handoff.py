"""Build, verify, and package reviewed Zenodo tasks for a curator and a solver."""

import argparse
import base64
import csv
import hashlib
import io
import json
import tempfile
import zipfile
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation, localcontext
from itertools import groupby
from pathlib import Path

from scientific_notebook_agents.d3.isolation import export_solver_inputs
from scripts.package_notebook_additions import CAP, prior_tasks

from experiments.track_b_recovery_estimate.replay import docker, isolated_run

ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "experiments/zenodo_task_handoff"
IMAGE_TAG = "sna-track-b-python-recovery:scientific-20261203"
IMAGE_ID = "sha256:9963420192d9ff219290bfeacb6176df2b28138990b2dcbe4d9a63361b4a4d7f"
ARCHIVE = ROOT / "deliverables/zenodo-notebooks-complete.zip"
DATA_PATH = "benchmark/datasets/input.csv"


def encoded(data):
    return (json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_bytes(archive, name, checksum):
    contents = archive.read(name)
    if sha(contents) != checksum:
        raise ValueError(f"Input hash mismatch: {name}")
    return contents


def project_csv(content, spec, fields, *, right=None):
    stream = io.StringIO(content.decode("utf-8-sig"), newline="")
    reader = csv.DictReader(stream, fieldnames=spec.get("header"), delimiter=spec.get("delimiter", ","))
    required_integers = spec.get("required_integer_columns", [])
    join = spec.get("join")
    joined_columns = {join["column"]} if join else set()
    required = (set(fields) - joined_columns) | set(required_integers)
    required |= set(spec.get("include_values", {}))
    lookup = {}
    if join:
        required.add(join["key"])
        other = csv.DictReader(io.StringIO(right.decode("utf-8-sig"), newline=""))
        for row in other:
            key = row[join["key"]]
            year = row[join["column"]]
            if not key or not year.isdecimal() or key in lookup:
                raise ValueError("Invalid or duplicate attribution-table key")
            lookup[key] = year
    if not required <= set(reader.fieldnames or ()):
        raise ValueError("Required dataset columns are missing")
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    excluded = 0
    excluded_by_scope = 0
    for row in reader:
        if None in row or any(row[field] is None for field in required):
            raise ValueError("Malformed dataset row")
        if any(not (row[field] or "").strip().isascii() or not row[field].strip().isdecimal()
               for field in required_integers):
            excluded += 1
            continue
        if any(row[key].strip() not in allowed
               for key, allowed in spec.get("include_values", {}).items()):
            excluded_by_scope += 1
            continue
        if join:
            year = lookup.get(row[join["key"]])
            if year is None or int(year) < join["first_year"]:
                excluded_by_scope += 1
                continue
            row[join["column"]] = year
        writer.writerow({field: row[field].strip() for field in fields})
    return output.getvalue(), excluded, excluded_by_scope


def exact_stat(values, method):
    if method == "nonzero_count":
        return sum(value != 0 for value in values)
    if method == "sum":
        return float(sum(values, Decimal(0)))
    if not values or (method == "sample_stdev" and len(values) < 2):
        return None
    if method == "median":
        midpoint = len(values) // 2
        return float((values[midpoint] + values[~midpoint]) / Decimal(2))
    if method == "range":
        return float(values[-1] - values[0])
    if method in {"minimum", "maximum"}:
        return float(values[0] if method == "minimum" else values[-1])
    if method == "iqr":
        end = len(values) - 1
        def quartile(numerator):
            low, remainder = divmod(numerator * end, 4)
            high = min(low + 1, end)
            return (values[low] * (4 - remainder) + values[high] * remainder) / 4
        return float(quartile(3) - quartile(1))
    average = sum(values, Decimal(0)) / len(values)
    if method == "mean":
        return float(average)
    if method == "sample_stdev":
        variance = sum((value - average) ** 2 for value in values) / (len(values) - 1)
        return float(variance.sqrt())
    raise ValueError(f"Unknown reviewed statistic {method}")


def exact_fit(rows, x_index, y_index):
    pairs = [(Decimal(row[x_index]), Decimal(row[y_index])) for row in rows
             if row[x_index] and row[y_index]]
    n = len(pairs)
    sx = sum(x for x, _ in pairs)
    sy = sum(y for _, y in pairs)
    xx = n * sum(x * x for x, _ in pairs) - sx * sx
    if n < 2 or xx == 0:
        return {"intercept": None, "slope": None}
    xy = n * sum(x * y for x, y in pairs) - sx * sy
    slope = xy / xx
    return {"intercept": float((sy - slope * sx) / n), "slope": float(slope)}


def exact_correlation(rows, x_index, y_index):
    pairs = [(Decimal(row[x_index]), Decimal(row[y_index])) for row in rows
             if row[x_index] and row[y_index]]
    if len(pairs) < 2:
        return None
    x, y = zip(*pairs, strict=True)
    n = len(pairs)
    xx = n * sum(v * v for v in x) - sum(x)**2
    yy = n * sum(v * v for v in y) - sum(y)**2
    xy = n * sum(a * b for a, b in pairs) - sum(x) * sum(y)
    return float(xy / (xx * yy).sqrt()) if xx and yy else None


def independent_oracle(csv_text, spec):
    reader = csv.reader(io.StringIO(csv_text))
    header = next(reader)
    group_indices = tuple(header.index(field) for field in spec["group"])

    def key(row):
        return tuple(row[index] for index in group_indices)

    rows = (row for row in reader if spec.get("missing_groups") or "" not in key(row))
    result = []
    with localcontext() as context:
        context.prec = 50
        for group, matching in groupby(sorted(rows, key=key), key=key):
            group_rows = list(matching)
            answer = dict(zip(spec["group"], group, strict=True))
            if "ecdf" in spec:
                field = spec["ecdf"]
                index = header.index(field)
                values = sorted(Decimal(row[index]) for row in group_rows if row[index])
                if not all(value.is_finite() for value in values):
                    raise ValueError("ECDF input contains a nonfinite value")
                result.extend(
                    {**answer, field: float(value),
                     "cumulative_fraction": float(Decimal(bisect_right(values, value)) / len(values))}
                    for value in sorted(set(values))
                )
                continue
            if "regression" in spec:
                x, y = (header.index(field) for field in spec["regression"])
                answer.update(exact_fit(group_rows, x, y))
            if "correlation" in spec:
                x, y = (header.index(field) for field in spec["correlation"])
                answer["pearson_r"] = exact_correlation(group_rows, x, y)
            for field, operations in spec["statistics"].items():
                if field == "*":
                    if operations != ["count"]:
                        raise ValueError("Only count applies to the whole row")
                    answer["count"] = len(group_rows)
                    continue
                index = header.index(field)
                if operations == ["files_with_short_names"]:
                    identifiers = {
                        pos for pos, row in enumerate(group_rows) if row[index]
                        for item in row[index].split(";")
                        if len(item) < 3 and item not in ("r", "R")
                    }
                    answer[f"{field}_files_with_short_names"] = len(identifiers)
                    continue
                values = sorted(Decimal(row[index]) for row in group_rows if row[index])
                if not all(value.is_finite() for value in values):
                    raise ValueError("Numeric input contains a nonfinite value")
                for operation in operations:
                    answer[f"{field}_{operation}"] = (
                        len(group_rows) - len(values) if operation == "missing_count"
                        else exact_stat(values, operation)
                    )
            result.append(answer)
    if "top" in spec:
        result.sort(key=lambda row: (-row["count"], tuple(row[field] for field in spec["group"])))
        return result[: spec["top"]]
    return result


def task_instruction(recipe):
    groups = recipe["group"]
    fields = [field for field in recipe["statistics"] if field != "*"]
    if "ecdf" in recipe:
        grouping = ", ".join(f"`{field}`" for field in groups) or "the whole table"
        field = recipe["ecdf"]
        group_keys = "Include the group keys as JSON strings. " if groups else ""
        return (
            f"{recipe['question']}\n\n"
            "Read `input.csv` in the supplied dataset directory. Ignore rows where a grouping "
            f"field or `{field}` is blank. Compute the empirical cumulative distribution "
            f"separately for {grouping}. For every distinct observed `{field}` in each group, "
            "divide the number of observations at or below that value by the number of "
            f"observations in that group. Sort by group then increasing numeric `{field}`. "
            "Write `pred_results/result.json` as an array of objects with exactly the group "
            f"keys, `{field}`, and `cumulative_fraction`. {group_keys}Use JSON numbers for "
            "measurement and fraction.\n"
        )
    missing = (
        "Keep missing group values as the empty string."
        if recipe.get("missing_groups")
        else "Drop a row from grouping if any of its group values is blank."
    )
    ranking = (
        f"Keep the top {recipe['top']} rows by count descending, breaking ties by ascending "
        "group values."
        if "top" in recipe
        else "Sort rows lexicographically by the group fields in the stated order."
    )
    definitions = {
        "count": "Count all rows in the group.",
        "nonzero_count": "Count nonzero numeric values, excluding missing values.",
        "sum": "Add nonblank numeric values. Return zero when all values are blank.",
        "mean": "Take the arithmetic mean of the nonblank numeric values.",
        "median": "Take the sample median of the nonblank numeric values.",
        "sample_stdev": "Use sample standard deviation with denominator n minus 1.",
        "range": "Subtract the minimum observed value from the maximum observed value.",
        "minimum": "Return the smallest nonblank numeric value.",
        "maximum": "Return the largest nonblank numeric value.",
        "iqr": (
            "Subtract the first quartile from the third. For quantile fraction q, "
            "linearly interpolate between the sorted observations at the floor and ceiling "
            "of the zero-based index q times (n minus 1)."
        ),
        "missing_count": "Count blank measurements in the group.",
        "files_with_short_names": (
            "Count a file once if its nonblank semicolon-delimited name list has at least "
            "one name shorter than three characters, ignoring the names r and R."
        ),
    }
    stats = [
        f"- `{field}_{op}` for `{field}`. {definitions[op]}"
        for field in fields
        for op in recipe["statistics"][field]
    ]
    if "*" in recipe["statistics"]:
        stats.append("- `count`. Count all rows in the group.")
    if "regression" in recipe:
        predictor, response = recipe["regression"]
        stats.append(
            f"- `intercept` and `slope`. Fit ordinary least squares for `{response}` "
            f"as a linear function of `{predictor}`, with intercept. Use rows for which both "
            "values are present. Write null for both if fewer than two distinct predictor "
            "values remain."
        )
    if "correlation" in recipe:
        left, right = recipe["correlation"]
        stats.append(
            f"- `pearson_r`. Compute Pearson's correlation of `{left}` and `{right}` using "
            "complete pairs only. Return null if there are fewer than two pairs or either field is constant."
        )
    group_text = (
        "Group by " + ", ".join(f"`{value}`" for value in groups)
        + ". Include those keys in each output object as strings."
        if groups
        else "Use a single group for the entire table."
    )
    return (
        f"{recipe['question']}\n\n"
        "Read `input.csv` from the supplied dataset directory. Write "
        "`pred_results/result.json` as an array with one object per retained group.\n\n"
        f"{group_text} {missing} {ranking}\n\n"
        "Use exactly the required keys and write counts as JSON integers. "
        "Write JSON null for a mean, median, range, minimum, maximum or interquartile range with zero observations or "
        "sample standard deviation with fewer than two observations.\n\n"
        + "\n".join(stats) + "\n"
    )


def recipe_task(archive, recipe, datasets, source_catalog, data_catalog, templates):
    source = source_catalog[recipe["source"]]
    source_notebook = check_bytes(archive, source["path"], source["sha256"])
    source_cells = {cell["id"]: cell["source"] for cell in json.loads(source_notebook)["cells"]}
    reviewed_cells = {f"archived-{index}": source_cells[f"archived-{index}"] for index in recipe["cells"]}
    license_prefix = f"code-licenses/{source['source_repository']}/{source['source_revision']}/"
    notices = [name for name in archive.namelist() if name.startswith(license_prefix)]
    if not notices:
        raise ValueError("Missing source code license")
    dataset = datasets[recipe["dataset"]]
    info = data_catalog[dataset["path"]]
    reviewed_licenses = {
        "CC0-1.0", "CC-BY-2.0", "CC-BY-4.0", "US_GOVERNMENT_PUBLIC_DOMAIN",
        "PUBLIC_DOMAIN", "LicenseRef-NERACOOS",
    }
    if info["license"] not in reviewed_licenses or not info.get("terms_url"):
        raise ValueError("Dataset is outside the reviewed license set")
    stats = recipe["statistics"]
    distribution = (recipe["ecdf"],) if "ecdf" in recipe else ()
    columns = tuple(dict.fromkeys([
        *recipe["group"], *recipe.get("regression", []), *recipe.get("correlation", []), *distribution,
        *(field for field in stats if field != "*"),
    ]))
    original = check_bytes(archive, dataset["path"], info["sha256"])
    supporting = None
    right = None
    if "join" in dataset:
        path = dataset["join"]["right_path"]
        supporting = data_catalog[path]
        if supporting["license"] != info["license"] or not supporting.get("terms_url"):
            raise ValueError("Supporting input lacks compatible documented rights")
        right = check_bytes(archive, path, supporting["sha256"])
    projection, excluded, excluded_by_scope = project_csv(original, dataset, columns, right=right)
    spec = {
        name: recipe[name]
        for name in ("group", "statistics", "top", "missing_groups", "regression", "correlation", "ecdf")
        if name in recipe
    }
    oracle = independent_oracle(projection, spec)
    if not oracle:
        raise ValueError("Task produces no rows")
    fingerprint = sha(encoded({
        "computation": spec, "projection_sha256": sha(projection.encode()),
    }))
    task_id = f"task_zenodo_{recipe['source']}_{recipe['id']}"
    instructions = task_instruction(recipe)
    files = {
        DATA_PATH: projection,
        "gold_program.py": templates["reference.py"],
        "eval_script.py": templates["evaluator.py"],
        "computation.json": encoded(spec).decode(),
        "gold_results/result.json": encoded(oracle).decode(),
    }
    source_url = f"https://github.com/{source['source_repository']}/tree/{source['source_revision']}"
    provenance = {
        "source_notebook_id": recipe["source"], "source_revision": source["source_revision"],
        "source_path": source["source_path"], "notebook_sha256": source["sha256"],
        "source_url": source_url,
        "source_cell_sha256": {name: sha(value.encode()) for name, value in reviewed_cells.items()},
        "source_code_notices": {Path(name).name: archive.read(name).decode("utf-8") for name in notices},
        "input": {
            **info, "projected_columns": columns, "projection_sha256": sha(projection.encode()),
            "excluded_malformed_numeric_rows": excluded,
            "excluded_by_scope": excluded_by_scope,
            "supporting_input": supporting,
        },
        "task_fingerprint": fingerprint,
    }
    return {
        "id": task_id, "provenance": provenance, "files": files, "oracle": oracle,
        "instruction": instructions, "preview": "CSV columns: " + ", ".join(columns) + "\n",
    }


def check_task(task, worker_source):
    checks = []
    files = {
        path: ({"base64": base64.b64encode(content).decode()} if isinstance(content, bytes)
               else content)
        for path, content in task["files"].items()
    }
    for attempt in range(2):
        result = isolated_run(
            IMAGE_ID, {"mode": "repair", "source": worker_source, "inputs": {
                "curator_files": files, "oracle": task["oracle"],
            }},
            container_seconds=40,
        )
        checks.append({key: value for key, value in result.items() if key != "reference"})
        if (result.get("status") != "CHECKED"
                or not result.get("controls") or not all(result["controls"].values())):
            return {"status": "BLOCKED", "runs": checks}
        if attempt == 0:
            expected_first = result["reference"]
        elif expected_first != result["reference"]:
            return {"status": "NONDETERMINISTIC_REFERENCE", "runs": checks}
    return {"status": "REFERENCE_AND_EVALUATOR_VALIDATED", "runs": checks}


def write_file(root, relative, content):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode())


def stage_task(task, work, receipt):
    task_id = task["id"]
    curator = work / "curator" / "matched_tasks" / task_id
    public = work / "solver" / "matched_tasks" / task_id
    for relative, content in task["files"].items():
        write_file(curator, relative, content)
    write_file(curator, "task_instruction.txt", task["instruction"])
    write_file(curator, "input_preview.txt", task["preview"])
    data_path = task.get("data_path", DATA_PATH)
    public_data = data_path.removeprefix("benchmark/")
    write_file(curator, public_data, task["files"][data_path])
    write_file(curator, "provenance.json", encoded(task["provenance"]))
    public_paths = ["task_instruction.txt", "input_preview.txt", public_data]
    input_receipt = task["provenance"]["input"]
    synthetic = str(input_receipt.get("evidence_type", "")).startswith("SYNTHETIC")
    evidence_type = "SYNTHETIC" if synthetic else "REAL"
    manifest = {
        "schema_version": 1, "task_id": task_id, "source_repo": task["provenance"]["source_url"],
        "evidence_type": evidence_type, "instruction": "task_instruction.txt",
        "previews": ["input_preview.txt"], "datasets": [public_data],
        "environment": {"kind": "offline", "tested_image": IMAGE_ID},
        "restricted": {"reference_code": [name for name in ("gold_program.py", "computation.json")
                                         if name in task["files"]],
                       "gold": ["gold_results/result.json"], "eval": ["eval_script.py"]},
        "licenses": {"repository_code": "VERIFIED", "datasets": "SYNTHETIC" if synthetic else "VERIFIED"},
        "run_status": "PASS", "error_category": None,
    }
    write_file(curator, "manifest.json", encoded(manifest))
    hashes = {path: sha((curator / path).read_bytes()) for path in public_paths}
    export_solver_inputs(curator / "manifest.json", public, expected_hashes=hashes)
    # Retain both the pinned check data and the upstream stage layout.
    gold = task["files"]["gold_results/result.json"]
    for relative in ("pred_results/result.json", "benchmark/eval_programs/gold_results/result.json"):
        write_file(curator, relative, gold)
    write_file(curator, "verification.json", encoded({"image": IMAGE_ID, **receipt}))
    result = {"task_id": task_id, "public_files_sha256": hashes,
              "fingerprint": task["provenance"]["task_fingerprint"],
              "source_notebook_id": task["provenance"]["source_notebook_id"],
              "dataset": input_receipt, "evidence_type": evidence_type,
              "validation": receipt["status"],
              "independent_model_solver": "NOT_RUN", "upstream_workflow": "NOT_RUN"}
    if "analysis_origin" in task["provenance"]:
        result["analysis_origin"] = task["provenance"]["analysis_origin"]
    return result


def pack(directory, path, expected, *, blinded=False):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as output:
        for source in sorted(directory.rglob("*")):
            if source.is_file():
                output.write(source, source.relative_to(directory))
    with zipfile.ZipFile(path) as output:
        names = set(output.namelist())
        if output.testzip() is not None or len(names) != len(output.namelist()):
            raise ValueError("Corrupt or duplicate ZIP entries")
        allowed = {"README.md", "ATTRIBUTION.json"}
        for row in expected:
            prefix = f"matched_tasks/{row['task_id']}/"
            for file, checksum in row["public_files_sha256"].items():
                allowed.add(prefix + file)
                if sha(output.read(prefix + file)) != checksum:
                    raise ValueError(f"Packaged input mismatch: {row['task_id']}")
        if blinded and names != allowed:
            raise ValueError("The solver archive contains a file outside its allowlist")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--minimum", type=int, default=1000)
    parser.add_argument("--recipes", type=Path, default=FACTORY / "recipes.json")
    parser.add_argument("--archive", type=Path, default=ARCHIVE)
    parser.add_argument("--prior-coverage", type=Path)
    parser.add_argument("--prior-additions", type=Path, nargs="+")
    parser.add_argument("--baseline", type=Path, default=ROOT / "deliverables/handoff-2000-target")
    args = parser.parse_args()
    out = args.output.resolve()
    if ROOT not in out.parents or out.exists() or args.minimum < 1:
        parser.error("Use a new output directory within the project and a positive minimum")
    if args.prior_coverage and args.prior_additions:
        parser.error("Select either the legacy coverage inventory or the cumulative reports")
    if docker("image", "inspect", "--format", "{{.Id}}", IMAGE_TAG).strip() != IMAGE_ID:
        raise ValueError("Recorded Docker image is unavailable")
    recipes = json.loads(args.recipes.read_text())
    by_notebook = Counter()
    prior_ids = set()
    prior_fingerprints = set()
    if args.prior_additions:
        prior_ids, prior_fingerprints, counts = prior_tasks(args.baseline)
        by_notebook.update({int(source): n for source, n in counts.items()})
        for path in args.prior_additions:
            for row in json.loads(path.read_text())["tasks"]:
                task = row["task_id"]
                fingerprint = row["fingerprint"]
                if task in prior_ids or fingerprint in prior_fingerprints:
                    parser.error(f"Duplicate task in the prior additions: {task}")
                prior_ids.add(task)
                prior_fingerprints.add(fingerprint)
                by_notebook[int(row["source_notebook_id"])] += 1
    if args.prior_coverage:
        coverage = json.loads(args.prior_coverage.read_text())
        by_notebook.update({
            row["notebook_id"]: len(set(row["accepted_team_tasks"] + row["validated_track_b_tasks"]))
            for row in coverage
        })
        requested = Counter(recipe["source"] for recipe in recipes["tasks"])
        if any(by_notebook[source] + count > 10 for source, count in requested.items()):
            parser.error("The requested tasks would exceed ten per source notebook")
    templates = {name: (FACTORY / name).read_text() for name in ("reference.py", "evaluator.py")}
    worker = (FACTORY / "verification_worker.py").read_text()
    accepted, rejected = [], []
    seen = prior_fingerprints.copy()
    selected_by_source = Counter()
    tasks = []
    with zipfile.ZipFile(args.archive) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        sources = {row["notebook_id"]: row for row in manifest["notebooks"]}
        input_catalog = json.loads(archive.read("inputs/index.json"))
        for recipe in recipes["tasks"]:
            try:
                task = recipe_task(archive, recipe, recipes["datasets"], sources, input_catalog, templates)
            except (KeyError, ValueError, InvalidOperation) as error:
                rejected.append({"id": recipe["id"], "status": "INPUT_CHECK_FAILED", "reason": str(error)})
                continue
            fingerprint = task["provenance"]["task_fingerprint"]
            if fingerprint in seen or task["id"] in prior_ids:
                rejected.append({"id": task["id"], "status": "DUPLICATE"})
                continue
            source_id = recipe["source"]
            if args.prior_additions and by_notebook[source_id] + selected_by_source[source_id] >= CAP:
                rejected.append({"id": task["id"], "status": "CAP_REACHED", "source_notebook_id": source_id})
                continue
            seen.add(fingerprint)
            selected_by_source[source_id] += 1
            tasks.append(task)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".task-build-", dir=out.parent) as scratch:
        work = Path(scratch)
        for role in ("solver", "curator"):
            (work / role).mkdir()
        with ThreadPoolExecutor(max_workers=4) as pool:
            evidence = pool.map(lambda task: check_task(task, worker), tasks)
            for task, receipt in zip(tasks, evidence, strict=True):
                if receipt["status"] != "REFERENCE_AND_EVALUATOR_VALIDATED":
                    rejected.append({"id": task["id"], **receipt})
                    continue
                accepted.append(stage_task(task, work, receipt))
                print(f"{task['id']} {receipt['status']}", flush=True)
        report = {
            "requested_minimum": args.minimum, "verified_tasks": len(accepted),
            "remaining": max(0, args.minimum - len(accepted)),
            "sources_with_local_notebooks": len(sources),
            "reviewed_recipes": len(recipes["tasks"]),
            "source_package_sha256": sha(args.archive.read_bytes()),
            "tasks": accepted, "unresolved": rejected,
        }
        if args.prior_coverage or args.prior_additions:
            additions = Counter(row["source_notebook_id"] for row in accepted)
            report["notebook_task_counts"] = {
                source: {"previous": by_notebook[source], "new": count,
                         "total": by_notebook[source] + count}
                for source, count in sorted(additions.items())
            }
        attribution = {row["task_id"]: row["dataset"] for row in accepted}
        write_file(work / "solver", "ATTRIBUTION.json", encoded(attribution))
        write_file(work / "solver", "README.md", (
            "# Zenodo solver inputs\n\n"
            "Use each directory in matched_tasks/ as a separate input. Read input.csv "
            "from its datasets directory. Keep attribution outside the solver workspace. "
            "Keep evaluator and reference artifacts on the curator side.\n"
        ))
        write_file(work / "curator", "verification-report.json", encoded(report))
        deliverable = work / "delivery"
        deliverable.mkdir()
        pack(work / "solver", deliverable / "sio-solver-inputs.zip", accepted, blinded=True)
        pack(work / "curator", deliverable / "curator-tasks.zip", accepted)
        write_file(deliverable, "verification-report.json", encoded(report))
        if out.exists():
            raise FileExistsError(out)
        deliverable.rename(out)
    print(f"{len(accepted)} verified tasks; {report['remaining']} remaining.", flush=True)
    return 0 if not report["remaining"] else 2


if __name__ == "__main__":
    raise SystemExit(main())

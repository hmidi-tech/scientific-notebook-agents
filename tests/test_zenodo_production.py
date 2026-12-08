"""Offline regressions for the autonomous production orchestrator.

These exercise the pure decision logic: the source inventory (per-file rights
eligibility, verified-record reuse, per-computation exhaustion) and the
pre-inference gate. No model is contacted and no Docker is launched.
"""

import hashlib
import json
from pathlib import Path

from scripts import zenodo_production as prod


def _source(nid, *, signals=1, acquired=True, dup=False):
    rec = {
        "id": nid,
        "state": "SOURCE_ACQUIRED" if acquired else "BLOCKED",
        "sha256": hashlib.sha256(f"nb{nid}".encode()).hexdigest(),
        "analysis": {"subtasks": [{"i": i} for i in range(signals)]},
    }
    if dup:
        rec["duplicate_content_of"] = nid - 1
    return rec


def _asset(filename, data, license="CC-BY-4.0"):
    return {
        "url": f"https://raw.githubusercontent.com/o/r/{'a' * 40}/data/{filename}",
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "license": license,
        "license_url": "https://raw.githubusercontent.com/o/r/{}/LICENSE".format("a" * 40),
        "attribution": "o/r repository, reviewed.",
        "filename": filename,
    }


def _build_state(tmp_path, sources, rights_records, cached_assets):
    (tmp_path / "sources").mkdir()
    for s in sources:
        (tmp_path / "sources" / f"{s['id']}.json").write_text(json.dumps(s))
    (tmp_path / "tasks").mkdir()
    (tmp_path / "inputs").mkdir()
    for sha, data in cached_assets.items():
        (tmp_path / "inputs" / sha).write_bytes(data)
    (tmp_path / "production-rights.json").write_text(json.dumps(rights_records))
    return tmp_path


def _empty_ledger(monkeypatch, tmp_path, tasks=None):
    """Point the orchestrator's ledger reads at a controlled fixture."""
    ledger_path = tmp_path / "ledger.json"
    ledger_path.write_text(json.dumps({"summary": {}, "tasks": tasks or []}))
    monkeypatch.setattr(prod, "ROOT", tmp_path)
    (tmp_path / "reports").mkdir(exist_ok=True)
    (tmp_path / "reports" / "final-acceptance.json").write_text(
        json.dumps({"summary": {}, "tasks": tasks or []})
    )
    # No committed verified-rights files in the fake ROOT, so only fresh
    # records drive eligibility unless a test writes them.
    return tmp_path


def test_inventory_fresh_content_license_eligible(tmp_path, monkeypatch):
    _empty_ledger(monkeypatch, tmp_path)
    data = b"Mass\n1\n2\n3\n"
    asset = _asset("x.csv", data)
    rights_records = [
        {
            "notebook_id": 100,
            "path": "data/x.csv",
            "data_rights": "CONTENT_LICENSE_COVERS_DATA",
            "asset": asset,
        },
        {"notebook_id": 101, "path": "data/y.csv", "data_rights": "CONTENT_LICENSE_PENDING_FETCH"},
    ]
    state = _build_state(
        tmp_path, [_source(100), _source(101)], rights_records, {asset["sha256"]: data}
    )
    inv = prod.inventory(state, tmp_path)
    assert inv["rights"]["eligible_notebooks"] == [100]
    assert inv["rights"]["fresh_content_license_eligible"] == [100]
    assert inv["rights"]["content_license_pending_fetch"] == [101]
    assert inv["pilot_pool"]["candidate_pool_for_new_work"] == [100]


def test_inventory_reuses_verified_committed_rights(tmp_path, monkeypatch):
    # A code-licensed (MIT) asset that the fresh extractor would NOT auto-clear,
    # but which has a committed verified record, stays eligible.
    data = b"pH\n6.1\n6.4\n"
    asset = _asset("endpoint_ph.csv", data, license="MIT")
    _empty_ledger(monkeypatch, tmp_path)
    # Plant a verified rights file inside the fake ROOT used by the loader.
    vf = tmp_path / "experiments/zenodo_d3_factory"
    vf.mkdir(parents=True)
    (vf / "production-five-rights.json").write_text(
        json.dumps([{"notebook_id": 200, "asset": asset, "rights_scope": "author-generated"}])
    )
    monkeypatch.setattr(
        prod,
        "VERIFIED_RIGHTS_FILES",
        ("experiments/zenodo_d3_factory/production-five-rights.json",),
    )
    state = _build_state(tmp_path, [_source(200)], [], {asset["sha256"]: data})
    inv = prod.inventory(state, tmp_path)
    assert inv["rights"]["verified_file_level_eligible"] == [200]
    assert inv["pilot_pool"]["candidate_pool_for_new_work"] == [200]


def test_inventory_does_not_exhaust_notebook_on_one_accepted_task(tmp_path, monkeypatch):
    data = b"a\n1\n2\n"
    asset = _asset("x.csv", data)
    # Notebook 300 has 3 signals and 1 accepted task -> still a candidate.
    tasks = [
        {
            "notebook_id": 300,
            "status": "FINAL_ACCEPTED",
            "dataset_hashes": ["h"],
            "oracle_fingerprint": "f",
        }
    ]
    _empty_ledger(monkeypatch, tmp_path, tasks=tasks)
    rights = [{"notebook_id": 300, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset}]
    state = _build_state(tmp_path, [_source(300, signals=3)], rights, {asset["sha256"]: data})
    inv = prod.inventory(state, tmp_path)
    assert inv["exploitation"]["accepted_task_count_by_notebook"] == {"300": 1}
    assert 300 in inv["pilot_pool"]["candidate_pool_for_new_work"]
    assert inv["exploitation"]["eligible_fully_exploited"] == []


def test_inventory_marks_fully_exploited_when_no_signals_remain(tmp_path, monkeypatch):
    data = b"a\n1\n2\n"
    asset = _asset("x.csv", data)
    # 1 signal, 1 accepted -> fully exploited, not a candidate.
    tasks = [
        {
            "notebook_id": 301,
            "status": "FINAL_ACCEPTED",
            "dataset_hashes": ["h"],
            "oracle_fingerprint": "f",
        }
    ]
    _empty_ledger(monkeypatch, tmp_path, tasks=tasks)
    rights = [{"notebook_id": 301, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset}]
    state = _build_state(tmp_path, [_source(301, signals=1)], rights, {asset["sha256"]: data})
    inv = prod.inventory(state, tmp_path)
    assert inv["exploitation"]["eligible_fully_exploited"] == [301]
    assert 301 not in inv["pilot_pool"]["candidate_pool_for_new_work"]


def test_candidate_pool_puts_unexploited_notebooks_first(tmp_path, monkeypatch):
    # Two eligible notebooks: 400 has one accepted task, 401 has none. The pool
    # must attempt the never-accepted 401 before the partially-exploited 400, so
    # a bounded budget targets the sources most likely to yield new work.
    data = b"a\n1\n2\n"
    asset400 = _asset("x.csv", data)
    asset401 = _asset("y.csv", data)
    tasks = [
        {
            "notebook_id": 400,
            "status": "FINAL_ACCEPTED",
            "dataset_hashes": ["h"],
            "oracle_fingerprint": "f",
        }
    ]
    _empty_ledger(monkeypatch, tmp_path, tasks=tasks)
    rights = [
        {"notebook_id": 400, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset400},
        {"notebook_id": 401, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset401},
    ]
    state = _build_state(
        tmp_path,
        [_source(400, signals=3), _source(401, signals=3)],
        rights,
        {asset400["sha256"]: data, asset401["sha256"]: data},
    )
    inv = prod.inventory(state, tmp_path)
    pool = inv["pilot_pool"]["candidate_pool_for_new_work"]
    assert pool.index(401) < pool.index(400)


def test_gate_rejects_code_license_only_and_reports_shortage(tmp_path):
    good = _asset("good.csv", b"a\n1\n")
    bad = _asset("bad.csv", b"a\n1\n", license="UNKNOWN")  # fails valid_input
    rights_records = [
        {"notebook_id": 100, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": good},
        {"notebook_id": 101, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": bad},
    ]
    (tmp_path / "production-rights.json").write_text(json.dumps(rights_records))
    # Gate reuses only cached content-license assets (same contract as synthesis
    # and the Docker reference step), so plant the bytes for both.
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / good["sha256"]).write_bytes(b"a\n1\n")
    (tmp_path / "inputs" / bad["sha256"]).write_bytes(b"a\n1\n")
    inv_report = {"pilot_pool": {"candidate_pool_for_new_work": [100, 101]}}
    gated = prod.gate(tmp_path, inv_report, target=5, run_dir=tmp_path)
    assert gated["selected_notebooks"] == [100]
    assert gated["shortage"] == 4
    rejected = [d for d in gated["decisions"] if d["state"] == "REJECTED_PREINFERENCE"]
    assert [d["notebook_id"] for d in rejected] == [101]


def test_gate_respects_target_bound(tmp_path):
    records = [
        {
            "notebook_id": nid,
            "data_rights": "CONTENT_LICENSE_COVERS_DATA",
            "asset": _asset(f"f{nid}.csv", b"a\n1\n"),
        }
        for nid in range(100, 110)
    ]
    (tmp_path / "production-rights.json").write_text(json.dumps(records))
    (tmp_path / "inputs").mkdir()
    for rec in records:
        (tmp_path / "inputs" / rec["asset"]["sha256"]).write_bytes(b"a\n1\n")
    inv_report = {"pilot_pool": {"candidate_pool_for_new_work": list(range(100, 110))}}
    gated = prod.gate(tmp_path, inv_report, target=3, run_dir=tmp_path)
    assert gated["selected_count"] == 3
    assert gated["shortage"] == 0


def test_gate_excludes_rights_blocked_bsp_even_if_marked_covers_data(tmp_path, monkeypatch):
    # A third-party BSP table mistakenly marked COVERS_DATA with cached bytes
    # must still be rejected; a legitimate author-derived table on the same
    # notebook is still eligible.
    _empty_ledger(monkeypatch, tmp_path)
    bsp_bytes = b"seg,mass\nhead,0.08\n"
    bsp = _asset("BSP_DempsterWinter.txt", bsp_bytes)
    ok = _asset("dempster.tsv", b"seg\tmass\nhead\t0.08\n")
    (tmp_path / "inputs").mkdir()
    (tmp_path / "inputs" / bsp["sha256"]).write_bytes(bsp_bytes)
    (tmp_path / "inputs" / ok["sha256"]).write_bytes(b"x")
    (tmp_path / "production-rights.json").write_text(
        json.dumps(
            [
                {"notebook_id": 22606, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": bsp},
                {"notebook_id": 22606, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": ok},
            ]
        )
    )
    inv_report = {"pilot_pool": {"candidate_pool_for_new_work": [22606]}}
    gated = prod.gate(tmp_path, inv_report, target=5, run_dir=tmp_path)
    assert gated["selected_notebooks"] == [22606]
    written = json.loads((tmp_path / "synthesis-rights.json").read_text())
    names = sorted(r["asset"]["filename"] for r in written)
    assert names == ["dempster.tsv"]  # BSP file excluded, author table kept


def test_counts_from_ledger_reads_summary():
    ledger = {
        "summary": {
            "final_accepted": 29,
            "reference_validated": 30,
            "evaluator_validated": 30,
            "independently_solved_unique": 29,
            "unique_after_dedup": 29,
            "duplicates": 1,
            "status_counts": {},
        }
    }
    counts = prod._counts_from_ledger(ledger)
    assert counts["final_accepted"] == 29
    assert counts["duplicates"] == 1


def test_solver_rejection_categories_on_missing_dir(tmp_path):
    cats, tokens, seconds = prod._solver_rejection_categories(tmp_path / "nope")
    assert cats == {} and tokens == 0 and seconds == 0.0


# --- Integration regression: gate rights actually reach synthesis -----------


def _integration_state(tmp_path, monkeypatch, *, cache_eligible=True):
    """Build a fake factory state with one eligible verified source (nb 900)
    plus a rights-blocked BSP source (nb 22606), and point the orchestrator's
    ROOT at the tmp dir so committed-rights and ledger reads are controlled.

    Returns (state_root, eligible_asset).
    """
    state_root = tmp_path / "data" / "raw" / "zenodo-task-factory"
    state_root.mkdir(parents=True)
    (state_root / "tasks").mkdir()
    (state_root / "inputs").mkdir()

    data = b"state,GDD\nIA,110\nIL,120\n"
    eligible = _asset("weather.csv", data, license="MIT")
    eligible["source_path"] = "data/example_samples/weather.csv"
    eligible["measure"] = "GDD"
    eligible["unit"] = "growing degree days"
    eligible["group"] = ["state"]
    if cache_eligible:
        (state_root / "inputs" / eligible["sha256"]).write_bytes(data)

    # One acquired source with a scientific signal; load_sources reads
    # sources/<id>.json in the real factory, so write it there.
    (state_root / "sources").mkdir()
    (state_root / "sources" / "900.json").write_text(json.dumps(_source(900, signals=2)))

    # A committed verified rights file carrying the eligible asset for nb 900.
    vf = tmp_path / "experiments/zenodo_d3_factory"
    vf.mkdir(parents=True)
    (vf / "production-five-rights.json").write_text(
        json.dumps(
            [
                {
                    "notebook_id": 900,
                    "path": eligible["source_path"],
                    "measure": "GDD",
                    "unit": "growing degree days",
                    "group": ["state"],
                    "asset": eligible,
                    "rights_scope": "author-generated exception",
                },
            ]
        )
    )
    monkeypatch.setattr(
        prod,
        "VERIFIED_RIGHTS_FILES",
        ("experiments/zenodo_d3_factory/production-five-rights.json",),
    )

    # A rights-blocked BSP record (the kind wrongly listed in acquire_only_01):
    # CONTENT_LICENSE_PENDING_FETCH must never reach synthesis.
    bsp = _asset("BSP_DempsterWinter.txt", b"seg,mass\nhead,0.08\n")
    bsp["source_path"] = "data/BSP_DempsterWinter.txt"
    (state_root / "production-rights.json").write_text(
        json.dumps(
            [
                {
                    "notebook_id": 22606,
                    "path": "data/BSP_DempsterWinter.txt",
                    "data_rights": "CONTENT_LICENSE_PENDING_FETCH",
                    "asset": bsp,
                },
            ]
        )
    )

    monkeypatch.setattr(prod, "ROOT", tmp_path)
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "final-acceptance.json").write_text(
        json.dumps({"summary": {"final_accepted": 29}, "tasks": []})
    )
    return state_root, eligible


def _args(state_root, run_dir, **over):
    import types

    base = dict(
        state=state_root,
        output=str(run_dir),
        batch="batch-test",
        target=1,
        acquire=0,
        execute=True,
        repair=False,
        provider="swissai",
        model=None,
        synthesis_budget=3,
        solve_budget=3,
        attempts=2,
        max_attempts=1,
        workers=2,
        execution_seconds=40,
        reasoning="medium",
    )
    base.update(over)
    return types.SimpleNamespace(**base)


def test_integration_eligible_source_triggers_synthesis(tmp_path, monkeypatch):
    """Eligible verified source -> gate selects it, writes synthesis-rights.json
    with the SAME asset record, synthesis consumes exactly that file and
    produces a proposal, and the run reports productive COMPLETE.
    """
    state_root, eligible = _integration_state(tmp_path, monkeypatch)
    run_dir = tmp_path / ".local" / "pytest" / "prod_run"

    captured = {}

    def fake_python(module, *extra):
        argv = [str(module), *(str(a) for a in extra)]
        if module.endswith("zenodo_task_factory.py") and "synthesize" in argv:
            # The orchestrator must hand synthesis the gate's rights file, not
            # the stale production-rights.json.
            rights = extra[extra.index("--rights") + 1]
            output = extra[extra.index("--output") + 1]
            captured["rights_path"] = str(rights)
            captured["rights_records"] = json.loads(Path(rights).read_text())
            # A mocked provider proposes one recipe for the approved asset.
            recipe = {
                "id": 900,
                "slug": "gdd_describe",
                "template": "describe",
                "metric": "describe",
            }
            Path(output).write_text(json.dumps([recipe]))
            summary = {
                "proposals": 1,
                "sources_examined": 1,
                "model_synthesis": {
                    "cache_hits": 0,
                    "model_calls": 1,
                    "cache_misses": 1,
                    "rejected": 0,
                    "last_outcome": "OK",
                },
            }
            return 0, json.dumps(summary), ""
        if module.endswith("zenodo_task_factory.py") and "batch" in argv:
            # Reference validation marks the task REFERENCE_VALIDATED.
            tdir = state_root / "tasks" / "task_zenodo_900_gdd_describe"
            tdir.mkdir(parents=True, exist_ok=True)
            (tdir / "state.json").write_text(
                json.dumps(
                    {
                        "state": "REFERENCE_VALIDATED",
                        "notebook_id": 900,
                        "task_id": "task_zenodo_900_gdd_describe",
                    }
                )
            )
            return (
                0,
                json.dumps(
                    {"task_id": "task_zenodo_900_gdd_describe", "state": "REFERENCE_VALIDATED"}
                ),
                "",
            )
        if "export" in argv:
            return 0, "exported", ""
        if module.endswith("zenodo_factory_final.py"):
            return 0, "", ""
        return 0, "", ""

    monkeypatch.setattr(prod, "_python", fake_python)
    rc = prod.produce(_args(state_root, run_dir))
    assert rc == 0

    gate = json.loads((run_dir / "gate.json").read_text())
    assert gate["selected_notebooks"] == [900]
    # Gate wrote the exact verified asset record for synthesis.
    assert gate["synthesis_rights_records"] == 1
    # Synthesis consumed the gate's rights file (not production-rights.json).
    assert captured["rights_path"] == gate["synthesis_rights_path"]
    assert captured["rights_path"].endswith("synthesis-rights.json")
    rec = captured["rights_records"][0]
    assert rec["notebook_id"] == 900
    assert rec["asset"]["sha256"] == eligible["sha256"]
    assert rec["path"] == eligible["source_path"]
    # The rights-blocked BSP file never appears in what synthesis received.
    assert all(r["notebook_id"] != 22606 for r in captured["rights_records"])
    assert all("BSP" not in r["asset"]["filename"] for r in captured["rights_records"])

    report = json.loads((run_dir / "production-report.json").read_text())
    assert report["status"] == "COMPLETE"
    # Downstream progressed: a proposal was produced and the task reached
    # reference validation + export.
    assert report["phases"]["2_synthesize"]["summary"]
    assert report["phases"]["3_reference"]["task_states"].get("REFERENCE_VALIDATED") == 1
    assert report["phases"]["4_export"]["exported"] == 1


def test_integration_zero_proposals_reports_reasons_and_no_proposals(tmp_path, monkeypatch):
    """A selected source that yields zero proposals is NOT reported COMPLETE:
    the run status is NO_PROPOSALS with an explicit per-source reason.
    """
    state_root, _ = _integration_state(tmp_path, monkeypatch)
    run_dir = tmp_path / ".local" / "pytest" / "prod_run_empty"

    def fake_python(module, *extra):
        argv = [str(module), *(str(a) for a in extra)]
        if module.endswith("zenodo_task_factory.py") and "synthesize" in argv:
            output = extra[extra.index("--output") + 1]
            Path(output).write_text(json.dumps([]))  # zero proposals
            # The factory records an explicit decision for the examined source.
            (state_root / "synthesis-decisions.json").write_text(
                json.dumps(
                    [
                        {
                            "id": 900,
                            "state": "BLOCKED",
                            "reason": "No supported computation with approved data provenance",
                        },
                    ]
                )
            )
            summary = {
                "proposals": 0,
                "sources_examined": 1,
                "model_synthesis": {
                    "cache_hits": 0,
                    "model_calls": 1,
                    "cache_misses": 1,
                    "rejected": 1,
                    "last_outcome": "OK",
                },
            }
            return 0, json.dumps(summary), ""
        return 0, "", ""

    monkeypatch.setattr(prod, "_python", fake_python)
    rc = prod.produce(_args(state_root, run_dir))
    assert rc == 0

    report = json.loads((run_dir / "production-report.json").read_text())
    assert report["status"] == "NO_PROPOSALS"
    reasons = report["phases"]["2_synthesize_empty"]["rejection_reasons"]
    assert reasons["900"] == "No supported computation with approved data provenance"


# --- P0: independent synthesis and solve budgets ----------------------------


def test_solve_budget_zero_runs_synthesis_but_skips_stage_h(tmp_path, monkeypatch):
    """Mission P0: --solve-budget 0 must perform synthesis/reference/export but
    never launch Stage H, and must not raise. Synthesis runs, the solver module
    is never invoked, and the run completes."""
    state_root, _ = _integration_state(tmp_path, monkeypatch)
    run_dir = tmp_path / ".local" / "pytest" / "prod_zero_solve"
    solver_invoked = {"count": 0}

    def fake_python(module, *extra):
        argv = [str(module), *(str(a) for a in extra)]
        if module.endswith("zenodo_factory_solver.py"):
            solver_invoked["count"] += 1
            return 0, "", ""
        if module.endswith("zenodo_task_factory.py") and "synthesize" in argv:
            output = extra[extra.index("--output") + 1]
            Path(output).write_text(
                json.dumps(
                    [{"id": 900, "slug": "gdd_describe", "template": "describe"}]
                )
            )
            return 0, json.dumps({"proposals": 1, "sources_examined": 1}), ""
        if module.endswith("zenodo_task_factory.py") and "batch" in argv:
            tdir = state_root / "tasks" / "task_zenodo_900_gdd_describe"
            tdir.mkdir(parents=True, exist_ok=True)
            (tdir / "state.json").write_text(
                json.dumps({"state": "REFERENCE_VALIDATED", "notebook_id": 900})
            )
            return 0, json.dumps({"state": "REFERENCE_VALIDATED"}), ""
        return 0, "", ""

    monkeypatch.setattr(prod, "_python", fake_python)
    rc = prod.produce(_args(state_root, run_dir, synthesis_budget=3, solve_budget=0))
    assert rc == 0
    # Synthesis ran; Stage H solver was never launched.
    assert solver_invoked["count"] == 0
    report = json.loads((run_dir / "production-report.json").read_text())
    assert report["phases"]["2_synthesize"]["summary"]
    assert report["phases"]["6_solve"]["skipped"] == "SOLVE_BUDGET_ZERO"


def test_main_accepts_solve_budget_zero(monkeypatch):
    """The CLI must not reject --solve-budget 0 (it was previously rejected)."""
    captured = {}

    def fake_produce(args):
        captured["solve_budget"] = args.solve_budget
        captured["synthesis_budget"] = args.synthesis_budget
        return 0

    monkeypatch.setattr(prod, "produce", fake_produce)
    monkeypatch.setattr(
        prod.sys,
        "argv",
        [
            "zenodo_production.py",
            "--output",
            "experiments/runs/x",
            "--batch",
            "batch-x",
            "--execute",
            "--synthesis-budget",
            "5",
            "--solve-budget",
            "0",
        ],
    )
    assert prod.main() == 0
    assert captured["solve_budget"] == 0
    assert captured["synthesis_budget"] == 5


# --- P1: pre-solve deduplication reuses the Stage I implementation ----------


def _pkg(tmp_path, name, candidates, oracles, instructions):
    """Build a minimal delivery package the dedup functions can read."""
    pkg = tmp_path / "experiments/zenodo_d3_factory" / name
    for sub in ("evidence", "verification", "matched_tasks"):
        (pkg / sub).mkdir(parents=True, exist_ok=True)
    (pkg / "candidates.json").write_text(json.dumps(candidates))
    for tid, oracle in oracles.items():
        (pkg / "verification" / f"{tid}.json").write_text(json.dumps(oracle))
        td = pkg / "matched_tasks" / tid
        td.mkdir(parents=True, exist_ok=True)
        (td / "task_instruction.txt").write_text(instructions[tid])
    return pkg


def test_prededup_excludes_existing_duplicate_from_solver(tmp_path, monkeypatch):
    """Mission P1/P5: a candidate identical to an already-delivered task is
    flagged a duplicate and excluded from the solve set, so it can never reach
    the solver. Reuses zenodo_factory_final fingerprints."""
    oracle = [{"key": [], "values": [3.0, 2.0, 1.0]}]
    config = {
        "task_id": "task_zenodo_42_new",
        "notebook_id": 42,
        "source": {"notebook_sha256": "a" * 64},
        "files": {"benchmark/datasets/x.csv": {"sha256": "d" * 64}},
        "output_schema": {"key": [], "values": ["mean", "std", "min"]},
    }
    existing_config = dict(config, task_id="task_zenodo_42_old")
    instr = "Describe column v. Use benchmark/datasets/x.csv. Report mean std min."

    # Make load_candidate return our config/oracle/instruction directly.
    def fake_load(package, task_id):
        cfg = existing_config if "old" in task_id else config
        src = package / "matched_tasks" / task_id
        src.mkdir(parents=True, exist_ok=True)
        (src / "task_instruction.txt").write_text(instr)
        return dict(cfg, task_id=task_id), oracle, src

    monkeypatch.setattr(prod.final, "load_candidate", fake_load)

    existing_pkg = tmp_path / "exist"
    (existing_pkg / "evidence").mkdir(parents=True)
    (existing_pkg / "candidates.json").write_text(json.dumps({"task_zenodo_42_old": {}}))
    new_pkg = tmp_path / "newp"
    (new_pkg / "evidence").mkdir(parents=True)
    (new_pkg / "candidates.json").write_text(json.dumps({"task_zenodo_42_new": {}}))

    monkeypatch.setattr(prod.final, "PACKAGES", {"exist": existing_pkg, "newp": new_pkg})

    report = prod.prededup(new_pkg, tmp_path)
    assert report["duplicate_count"] == 1
    assert report["solve_task_ids"] == []
    assert report["duplicates"][0]["kind"] == "DUPLICATE_OF_EXISTING"
    assert report["duplicates"][0]["representative"] == "task_zenodo_42_old"


def test_prededup_keeps_genuinely_new_candidate(tmp_path, monkeypatch):
    """A candidate with a distinct computation is NOT a duplicate and reaches
    the solve set."""
    instr_a = "Describe v. Use benchmark/datasets/x.csv. Report mean std min."
    instr_b = "Correlate a and b. Use benchmark/datasets/y.csv. Report pearson."

    def fake_load(package, task_id):
        src = package / "matched_tasks" / task_id
        src.mkdir(parents=True, exist_ok=True)
        if "old" in task_id:
            cfg = {
                "source": {"notebook_sha256": "a" * 64},
                "files": {"benchmark/datasets/x.csv": {"sha256": "d" * 64}},
                "output_schema": {"values": ["mean"]},
            }
            oracle = [{"key": [], "values": [3.0]}]
            (src / "task_instruction.txt").write_text(instr_a)
        else:
            cfg = {
                "source": {"notebook_sha256": "b" * 64},
                "files": {"benchmark/datasets/y.csv": {"sha256": "e" * 64}},
                "output_schema": {"values": ["pearson"]},
            }
            oracle = [{"key": [], "values": [0.9]}]
            (src / "task_instruction.txt").write_text(instr_b)
        return dict(cfg, task_id=task_id), oracle, src

    monkeypatch.setattr(prod.final, "load_candidate", fake_load)
    existing_pkg = tmp_path / "exist"
    (existing_pkg / "evidence").mkdir(parents=True)
    (existing_pkg / "candidates.json").write_text(json.dumps({"task_zenodo_42_old": {}}))
    new_pkg = tmp_path / "newp"
    (new_pkg / "evidence").mkdir(parents=True)
    (new_pkg / "candidates.json").write_text(json.dumps({"task_zenodo_43_new": {}}))
    monkeypatch.setattr(prod.final, "PACKAGES", {"exist": existing_pkg, "newp": new_pkg})

    report = prod.prededup(new_pkg, tmp_path)
    assert report["duplicate_count"] == 0
    assert report["solve_task_ids"] == ["task_zenodo_43_new"]


def test_prededup_collapses_value_subset_within_batch(tmp_path, monkeypatch):
    """Mission P1: two siblings in the SAME batch where one (count) is a value
    subset of the other (describe) must not both reach the solver; the narrower
    one is a duplicate of the wider one."""
    instr = "Describe v. Use benchmark/datasets/x.csv. Report count mean std min max."

    def fake_load(package, task_id):
        src = package / "matched_tasks" / task_id
        src.mkdir(parents=True, exist_ok=True)
        (src / "task_instruction.txt").write_text(instr + (" " + task_id))
        if "wide" in task_id:
            oracle = [{"key": [], "values": [10.0, 5.0, 2.0, 1.0, 9.0]}]  # describe (5)
            schema = {"values": ["count", "mean", "std", "min", "max"]}
        else:
            oracle = [{"key": [], "values": [10.0]}]  # count only (subset)
            schema = {"values": ["count"]}
        cfg = {
            "source": {"notebook_sha256": "a" * 64},
            "files": {"benchmark/datasets/x.csv": {"sha256": "d" * 64}},
            "output_schema": schema,
        }
        return dict(cfg, task_id=task_id), oracle, src

    monkeypatch.setattr(prod.final, "load_candidate", fake_load)
    new_pkg = tmp_path / "newp"
    (new_pkg / "evidence").mkdir(parents=True)
    (new_pkg / "candidates.json").write_text(
        json.dumps({"task_zenodo_7_wide": {}, "task_zenodo_7_narrow": {}})
    )
    monkeypatch.setattr(prod.final, "PACKAGES", {"newp": new_pkg})

    report = prod.prededup(new_pkg, tmp_path)
    assert report["duplicate_count"] == 1
    assert report["solve_task_ids"] == ["task_zenodo_7_wide"]
    dup = report["duplicates"][0]
    assert dup["kind"] == "VALUE_SUBSET_IN_BATCH"
    assert dup["task_id"] == "task_zenodo_7_narrow"
    assert dup["representative"] == "task_zenodo_7_wide"


# --- P3: persisted blocked-proposal ledger, no endless replay ---------------


def test_classify_blocked_schema_keyerror_is_permanent():
    cat, disp = prod.classify_blocked("KeyError: 'growth_phase'")
    assert disp == "PERMANENT"
    cat, disp = prod.classify_blocked(
        "ValueError: Template 'summary' summarizes exactly 1 column(s); got 4: ['a','b','c','d']"
    )
    assert disp == "PERMANENT"
    cat, disp = prod.classify_blocked("ValueError: Invalid literal for Fraction: 'HB'")
    assert disp == "PERMANENT"


def test_classify_blocked_cache_miss_is_recoverable():
    cat, disp = prod.classify_blocked("ValueError: cached-only: asset not present")
    assert disp == "RECOVERABLE"
    assert cat == "CACHE_MISS"


def test_classify_blocked_rights_and_unknown_are_recoverable():
    """Rights-unresolved and unrecognized reasons must stay retryable, never
    permanently suppressed (fail-open on the non-structural default)."""
    _, disp = prod.classify_blocked("ValueError: Input rights not cleared for this file")
    assert disp == "RECOVERABLE"
    _, disp = prod.classify_blocked("Some brand new transient infrastructure hiccup")
    assert disp == "RECOVERABLE"


def test_blocked_ledger_persists_and_filters_permanent(tmp_path):
    """Mission P3: a permanently blocked proposal is recorded and, on the next
    run, filtered out before reference so it is never replayed."""
    state_root = tmp_path / "data" / "raw" / "zenodo-task-factory"
    (state_root / "tasks" / "task_zenodo_5_bad").mkdir(parents=True)
    (state_root / "tasks" / "task_zenodo_5_bad" / "state.json").write_text(
        json.dumps(
            {
                "task_id": "task_zenodo_5_bad",
                "state": "BLOCKED",
                "recipe_sha256": "deadbeef",
                "reason": "KeyError: 'nonexistent_col'",
            }
        )
    )
    recipe = {"id": 5, "slug": "bad", "template": "describe", "columns": ["nonexistent_col"]}
    # recipe_key must match the stored recipe_sha256 for the filter to fire, so
    # compute it from the recipe and use it as the stored sha.
    key = prod.factory.recipe_key(recipe)
    (state_root / "tasks" / "task_zenodo_5_bad" / "state.json").write_text(
        json.dumps(
            {
                "task_id": "task_zenodo_5_bad",
                "state": "BLOCKED",
                "recipe_sha256": key,
                "reason": "KeyError: 'nonexistent_col'",
            }
        )
    )

    ledger, newly = prod.record_blocked_proposals(state_root, [recipe])
    assert newly == 1
    assert ledger[key]["disposition"] == "PERMANENT"
    # Persisted to disk.
    assert prod._blocked_ledger_path(state_root).is_file()

    # On the next run, the permanent proposal is dropped before reference.
    kept, dropped = prod.filter_known_permanent([recipe], ledger, allow_repair=True)
    assert kept == []
    assert dropped and dropped[0]["task_id"] == "task_zenodo_5_bad"


def test_blocked_ledger_clears_when_proposal_later_validates(tmp_path):
    """A recipe that previously blocked but now validates is removed from the
    ledger (recoverable repair path), not kept as blocked forever."""
    state_root = tmp_path / "data" / "raw" / "zenodo-task-factory"
    tdir = state_root / "tasks" / "task_zenodo_6_ok"
    tdir.mkdir(parents=True)
    recipe = {"id": 6, "slug": "ok", "template": "describe", "columns": ["v"]}
    key = prod.factory.recipe_key(recipe)
    # Pre-seed a stale blocked ledger entry.
    prod._blocked_ledger_path(state_root).parent.mkdir(parents=True, exist_ok=True)
    prod._blocked_ledger_path(state_root).write_text(
        json.dumps({key: {"task_id": "task_zenodo_6_ok", "disposition": "RECOVERABLE"}})
    )
    (tdir / "state.json").write_text(
        json.dumps(
            {"task_id": "task_zenodo_6_ok", "state": "REFERENCE_VALIDATED", "recipe_sha256": key}
        )
    )
    ledger, newly = prod.record_blocked_proposals(state_root, [recipe])
    assert key not in ledger
    assert newly == 0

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

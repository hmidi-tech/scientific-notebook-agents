"""Offline regressions for the autonomous production orchestrator.

These exercise the pure decision logic: the source inventory (per-file rights
eligibility, verified-record reuse, per-computation exhaustion) and the
pre-inference gate. No model is contacted and no Docker is launched.
"""

import hashlib
import json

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
        "url": f"https://raw.githubusercontent.com/o/r/{'a'*40}/data/{filename}",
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
        {"notebook_id": 100, "path": "data/x.csv",
         "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset},
        {"notebook_id": 101, "path": "data/y.csv",
         "data_rights": "CONTENT_LICENSE_PENDING_FETCH"},
    ]
    state = _build_state(tmp_path, [_source(100), _source(101)], rights_records,
                         {asset["sha256"]: data})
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
    monkeypatch.setattr(prod, "VERIFIED_RIGHTS_FILES",
                        ("experiments/zenodo_d3_factory/production-five-rights.json",))
    state = _build_state(tmp_path, [_source(200)], [], {asset["sha256"]: data})
    inv = prod.inventory(state, tmp_path)
    assert inv["rights"]["verified_file_level_eligible"] == [200]
    assert inv["pilot_pool"]["candidate_pool_for_new_work"] == [200]


def test_inventory_does_not_exhaust_notebook_on_one_accepted_task(tmp_path, monkeypatch):
    data = b"a\n1\n2\n"
    asset = _asset("x.csv", data)
    # Notebook 300 has 3 signals and 1 accepted task -> still a candidate.
    tasks = [{"notebook_id": 300, "status": "FINAL_ACCEPTED",
              "dataset_hashes": ["h"], "oracle_fingerprint": "f"}]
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
    tasks = [{"notebook_id": 301, "status": "FINAL_ACCEPTED",
              "dataset_hashes": ["h"], "oracle_fingerprint": "f"}]
    _empty_ledger(monkeypatch, tmp_path, tasks=tasks)
    rights = [{"notebook_id": 301, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": asset}]
    state = _build_state(tmp_path, [_source(301, signals=1)], rights, {asset["sha256"]: data})
    inv = prod.inventory(state, tmp_path)
    assert inv["exploitation"]["eligible_fully_exploited"] == [301]
    assert 301 not in inv["pilot_pool"]["candidate_pool_for_new_work"]


def test_gate_rejects_code_license_only_and_reports_shortage(tmp_path):
    good = _asset("good.csv", b"a\n1\n")
    bad = _asset("bad.csv", b"a\n1\n", license="UNKNOWN")  # fails valid_input
    rights_records = [
        {"notebook_id": 100, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": good},
        {"notebook_id": 101, "data_rights": "CONTENT_LICENSE_COVERS_DATA", "asset": bad},
    ]
    (tmp_path / "production-rights.json").write_text(json.dumps(rights_records))
    inv_report = {"pilot_pool": {"candidate_pool_for_new_work": [100, 101]}}
    gated = prod.gate(tmp_path, inv_report, target=5, run_dir=tmp_path)
    assert gated["selected_notebooks"] == [100]
    assert gated["shortage"] == 4
    rejected = [d for d in gated["decisions"] if d["state"] == "REJECTED_PREINFERENCE"]
    assert [d["notebook_id"] for d in rejected] == [101]


def test_gate_respects_target_bound(tmp_path):
    records = [
        {"notebook_id": nid, "data_rights": "CONTENT_LICENSE_COVERS_DATA",
         "asset": _asset(f"f{nid}.csv", b"a\n1\n")}
        for nid in range(100, 110)
    ]
    (tmp_path / "production-rights.json").write_text(json.dumps(records))
    inv_report = {"pilot_pool": {"candidate_pool_for_new_work": list(range(100, 110))}}
    gated = prod.gate(tmp_path, inv_report, target=3, run_dir=tmp_path)
    assert gated["selected_count"] == 3
    assert gated["shortage"] == 0


def test_counts_from_ledger_reads_summary():
    ledger = {"summary": {"final_accepted": 29, "reference_validated": 30,
                          "evaluator_validated": 30, "independently_solved_unique": 29,
                          "unique_after_dedup": 29, "duplicates": 1, "status_counts": {}}}
    counts = prod._counts_from_ledger(ledger)
    assert counts["final_accepted"] == 29
    assert counts["duplicates"] == 1


def test_solver_rejection_categories_on_missing_dir(tmp_path):
    cats, tokens, seconds = prod._solver_rejection_categories(tmp_path / "nope")
    assert cats == {} and tokens == 0 and seconds == 0.0

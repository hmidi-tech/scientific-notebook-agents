"""Consistency guards for the accepted-task inventory and runnable queue.

These pin the invariants the D3-Gym handoff relies on: the inventory reconstructs
exactly the ledger's FINAL_ACCEPTED set, with no repeated id, and every accepted
task's committed package carries the agent-visible files Simo needs. They read
the committed reports and packages only; they run no model inference.
"""

import json
from pathlib import Path

import pytest

from scripts import zenodo_accepted_inventory as inv_mod
from scripts import zenodo_runnable_queue as queue_mod

ROOT = Path(__file__).resolve().parent.parent
LEDGER = ROOT / "reports" / "final-acceptance.json"


def _ledger_accepted():
    data = json.loads(LEDGER.read_text())
    return [t for t in data["tasks"] if t["status"] == "FINAL_ACCEPTED"]


def test_inventory_matches_ledger_accepted_set():
    inventory = inv_mod.build_inventory()
    ids = [r["task_id"] for r in inventory["tasks"]]
    ledger_ids = [t["task_id"] for t in _ledger_accepted()]
    keys = [(r["batch"], r["task_id"]) for r in inventory["tasks"]]
    assert keys == sorted(keys), "Inventory not stably sorted by (batch, task_id)"
    assert set(ids) == set(ledger_ids)
    assert len(ids) == len(set(ids)), "Repeated accepted task id"
    assert inventory["accepted_task_count"] == len(ledger_ids)


def test_every_accepted_task_has_agent_visible_files():
    inventory = inv_mod.build_inventory()
    for r in inventory["tasks"]:
        instruction = ROOT / r["paths"]["task_instruction"]
        datasets_dir = ROOT / r["paths"]["datasets_dir"]
        assert instruction.is_file(), f"{r['task_id']} missing instruction"
        assert datasets_dir.is_dir(), f"{r['task_id']} missing datasets dir"
        assert any(datasets_dir.iterdir()), f"{r['task_id']} has empty datasets dir"


def test_rich_pilot_carries_output_schema():
    inventory = inv_mod.build_inventory()
    pilot = [
        r
        for r in inventory["tasks"]
        if r["task_id"] == "task_zenodo_18913_rich_e674d77f030150d4"
    ]
    if not pilot:
        pytest.skip("rich pilot not present in this checkout")
    schema = pilot[0]["output"]["output_schema"]
    assert schema == {"key": ["sample_name"], "values": ["mean_f12c_cyto"]}


def test_runnable_queue_is_fully_reconstructable_from_git():
    queue = queue_mod.build()
    # Every accepted task must be reconstructable from committed packages; a
    # regression here means a package lost an agent-visible or trusted artifact.
    assert queue["portability_blocked"] == 0, (
        f"portability-blocked tasks: "
        f"{[a['task_id'] for a in queue['portability_blocked_tasks']]}"
    )
    assert queue["runnable_from_git"] == queue["accepted_total"]


def test_model_inference_clearance_split_is_honest():
    queue = queue_mod.build()
    clearance = queue["execution_clearance"]
    # The permission-pending model-inference tasks are exactly the ones the
    # ledger marks non-eligible; they must not be silently promoted.
    pending_ids = set(clearance["model_inference_permission_pending_ids"])
    ledger_pending = {
        t["task_id"]
        for t in _ledger_accepted()
        if t["training_permission_status"] != "ELIGIBLE_PENDING_REVIEW"
    }
    assert pending_ids == ledger_pending

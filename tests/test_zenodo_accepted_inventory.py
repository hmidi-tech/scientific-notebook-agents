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
    missing = inventory.get("packages_not_in_checkout", [])
    missing_ids = [m["task_id"] for m in missing]
    ledger_ids = [t["task_id"] for t in _ledger_accepted()]
    keys = [(r["batch"], r["task_id"]) for r in inventory["tasks"]]
    assert keys == sorted(keys), "Inventory not stably sorted by (batch, task_id)"
    assert len(ids) == len(set(ids)), "Repeated accepted task id"
    # Every ledger-accepted task is either reconstructed or explicitly reported.
    assert set(ids).isdisjoint(missing_ids)
    assert set(ids) | set(missing_ids) == set(ledger_ids)
    assert inventory["accepted_task_count"] == len(ids)
    if missing:
        # Accepted status and artifact availability are reported separately.
        assert inventory["ledger_accepted_count"] == len(ledger_ids)
    for m in missing:
        assert m["reason"] == "PACKAGE_NOT_IN_CHECKOUT"
        assert m["batch"] not in inv_mod.PACKAGES
    # Pin the known gap so a newly missing package cannot pass unnoticed: the
    # batch-sourcepilot01 delivery directory is excluded by .gitignore.
    assert {m["batch"] for m in missing} <= {"batch-sourcepilot01"}


def test_inventory_reproduces_committed_inventory():
    """The reconstructable part must equal the committed inventory exactly."""
    committed = json.loads((ROOT / "reports" / "zenodo-accepted-tasks.json").read_text())
    inventory = inv_mod.build_inventory()
    assert inventory["tasks"] == committed["tasks"]
    assert inventory["accepted_task_count"] == committed["accepted_task_count"]


def test_missing_package_is_reported_not_raised():
    """Regression for KeyError 'batch-sourcepilot01' (package absent from Git).

    Uses the committed ledger with one discovered package withheld (a
    simulated checkout gap, not modified data), and checks the builder reports its
    accepted tasks instead of raising, and never invents provenance for them.
    """
    packages = dict(inv_mod.PACKAGES)
    dropped = "batch-01"
    assert dropped in packages
    del packages[dropped]
    inventory = inv_mod.build_inventory(packages)
    expected = {t["task_id"] for t in _ledger_accepted() if t["batch"] == dropped}
    reported = {
        m["task_id"] for m in inventory["packages_not_in_checkout"] if m["batch"] == dropped
    }
    assert expected and reported == expected
    assert not any(r["batch"] == dropped for r in inventory["tasks"])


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
        r for r in inventory["tasks"] if r["task_id"] == "task_zenodo_18913_rich_e674d77f030150d4"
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
        f"portability-blocked tasks: {[a['task_id'] for a in queue['portability_blocked_tasks']]}"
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


def test_task_missing_from_package_is_reported(tmp_path):
    """SYNTHETIC package whose candidates.json lacks an accepted task."""
    target = next(t for t in _ledger_accepted() if t["batch"] in inv_mod.PACKAGES)
    fake = tmp_path / target["batch"]
    fake.mkdir()
    (fake / "candidates.json").write_text("{}")
    packages = dict(inv_mod.PACKAGES)
    packages[target["batch"]] = fake
    inventory = inv_mod.build_inventory(packages)
    reasons = {m["task_id"]: m["reason"] for m in inventory["packages_not_in_checkout"]}
    assert reasons[target["task_id"]] == "TASK_NOT_IN_PACKAGE"
    assert target["task_id"] not in {r["task_id"] for r in inventory["tasks"]}
    assert inventory["ledger_accepted_count"] == len(_ledger_accepted())

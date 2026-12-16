"""Register an already solved private pilot without re-running either model.

Dry-run is read-only. Apply copies the validated package and registers local
Stage G/H evidence aliases, then atomically replaces the ledger only if all
historical accepted IDs survive and every proposed new ID is accepted.
Never publishes, changes permissions, or spends inference quota.
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def accepted(ledger):
    return {row["task_id"] for row in ledger["tasks"] if row["status"] == "FINAL_ACCEPTED"}


def verify_delta(before, after, new_ids):
    require(not before & new_ids, "candidate ID already accepted")
    require(
        after == before | new_ids,
        "acceptance delta differs from requested new IDs; no ledger update",
    )


def verify_reference(receipt, task_id, candidate_sha, expected_values):
    require(
        receipt.get("execution_backend") != "trusted_host",
        "Local generated-code pilot evidence is ineligible for promotion",
    )
    require(
        receipt.get("task_id") == task_id
        and receipt.get("manifest_sha256") == candidate_sha
        and receipt.get("status") == "REFERENCE_VALIDATED"
        and receipt.get("evidence_type") == "TESTED_REAL",
        "reference identity/status mismatch",
    )
    runs = receipt.get("runs", [])
    require(
        len(runs) == 2
        and len({r.get("output_sha256") for r in runs}) == 1
        and bool(runs[0].get("output_sha256"))
        and all(
            r.get("exit_code") == 0
            and r.get("check", {}).get("passed") is True
            and r["check"].get("compared_values") == expected_values
            for r in runs
        )
        and receipt.get("negative_control", {}).get("passed") is False,
        "reference reruns or negative control failed",
    )


def verify_solver(record, task_id, candidate_sha, expected_values):
    require(
        record.get("task_id") == task_id
        and record.get("candidate_sha256") == candidate_sha
        and record.get("status") == "SOLVED"
        and record.get("isolation_probe", {}).get("isolation_verified") is True,
        "solver identity/status/workspace check mismatch",
    )
    attempts = record.get("attempts", [])
    require(bool(attempts), "missing solver attempt")
    last = attempts[-1]
    v = last.get("verification", {})
    c = v.get("oracle_check", {})
    require(
        last.get("category") == "SOLVED"
        and v.get("category") == "SOLVED"
        and v.get("exit_code") == 0
        and c.get("passed") is True
        and c.get("compared_values") == expected_values
        and bool(v.get("output_sha256")),
        "solver oracle verification missing",
    )


def find_evaluator(run, ids):
    matches = []
    for p in run.rglob("evaluator-summary.json"):
        result = read(p).get("results")
        if isinstance(result, list) and {x.get("task_id") for x in result} == ids:
            if all(x.get("passed") is True for x in result):
                matches.append(p.parent)
    require(
        len(matches) == 1,
        f"expected one matching Stage G summary; found {matches}; use --evaluator",
    )
    return matches[0]


def verify_package(package, evaluator, solver):
    from scripts import zenodo_factory_evaluator as evmod
    from scripts import zenodo_task_factory as factory

    ids = set(read(package / "candidates.json"))
    require(bool(ids), "empty package")
    require(set(read(package / "readiness.json")) == ids, "readiness mismatch")
    require(not list((package / "evidence").glob("*.INVALIDATED.json")), "invalidated package")
    results = read(evaluator / "evaluator-summary.json")["results"]
    require(
        len(results) == len({r["task_id"] for r in results})
        and ids <= {r["task_id"] for r in results},
        "Stage G task set mismatch",
    )
    by_id = {r["task_id"]: r for r in results}
    for tid in sorted(ids):
        config, oracle, _ = factory.verified_export(package, tid)
        workflow = config.get("workflow", {})
        require(
            workflow.get("source_evidence_type") != "SYNTHETIC"
            and workflow.get("category") not in {"Completion", "Correction"},
            "Experimental or synthetic workflow cannot enter the primary corpus",
        )
        identity = factory.recipe_key(config)
        count = config["expected_values"]
        verify_reference(read(package / "evidence" / f"{tid}.json"), tid, identity, count)
        g = by_id[tid]
        require(g.get("passed") is True and g.get("controls") == 8, "Stage G summary not 8/8")
        control = (ROOT / g["controls_receipt"]).resolve()
        script = (ROOT / g["evaluator_path"]).resolve()
        require(
            evaluator.resolve() in control.parents and evaluator.resolve() in script.parents,
            "Stage G paths outside run",
        )
        receipt = read(control)
        require(
            receipt.get("task_id") == tid
            and receipt.get("passed") is True
            and len(receipt.get("controls", [])) == 8
            and len({c.get("name") for c in receipt["controls"]}) == 8
            and all(
                type(c.get("expected")) is bool and c.get("observed") is c["expected"]
                for c in receipt["controls"]
            )
            and sha(script) == receipt.get("evaluator_sha256") == g.get("evaluator_sha256")
            and script.read_text() == evmod.generate(config, oracle),
            "Stage G control or evaluator mismatch",
        )
        ref = read(control.parent.parent / "reference/reference-receipt.json")
        verify_reference(ref, tid, identity, count)
        require(
            receipt.get("reference_sha256") == ref["runs"][0]["output_sha256"],
            "Stage G reference mismatch",
        )
        verify_solver(read(solver / tid / "solver-state.json"), tid, identity, count)
    return ids


def run(args):
    from scripts import zenodo_factory_final as final
    from scripts import zenodo_task_factory as factory

    package = args.package.resolve()
    solver = args.solver.resolve()
    runs = (ROOT / "experiments/runs").resolve()
    require(runs in package.parents and runs in solver.parents, "private run paths required")
    ids = set(read(package / "candidates.json"))
    evaluator = (
        args.evaluator.resolve()
        if args.evaluator
        else find_evaluator(package.parent, ids).resolve()
    )
    require(runs in evaluator.parents, "private evaluator run required")
    verify_package(package, evaluator, solver)
    require(re.fullmatch(r"batch-[a-z0-9-]+", args.batch) is not None, "invalid batch name")
    ledger_path = ROOT / "reports/final-acceptance.json"
    before = accepted(read(ledger_path))
    delivery = final.FACTORY_DIR / args.batch
    ga = runs / f"evaluator_stageG_{args.batch}"
    ha = final.solver_run_dir(args.batch)
    existing = final.discover_packages()
    if args.batch in existing:
        require(
            delivery.is_dir()
            and read(delivery / "candidates.json") == read(package / "candidates.json")
            and ga.resolve() == evaluator
            and ha.resolve() == solver
            and ids <= before,
            "destination exists but does not match completed promotion",
        )
        verify_package(delivery, evaluator, solver)
        print(json.dumps({"status": "ALREADY_PROMOTED", "accepted": len(before)}, indent=2))
        return
    require(
        not any(p.exists() or p.is_symlink() for p in (delivery, ga, ha)), "destination collision"
    )
    old_g, old_h, old_packages = final.evaluator_run_dir, final.solver_run_dir, final.PACKAGES
    try:
        final.PACKAGES = {**existing, args.batch: package}
        final.evaluator_run_dir = lambda name: evaluator if name == args.batch else old_g(name)
        final.solver_run_dir = lambda name: solver if name == args.batch else old_h(name)
        preview = final.build(final.collect())
        verify_delta(before, accepted(preview), ids)
    finally:
        final.PACKAGES = old_packages
        final.evaluator_run_dir = old_g
        final.solver_run_dir = old_h
    print(
        json.dumps(
            {
                "status": "PREVIEW_OK",
                "before": len(before),
                "after": len(accepted(preview)),
                "new_ids": sorted(ids),
                "external_calls": 0,
            },
            indent=2,
        )
    )
    if not args.apply:
        return
    require(args.confirm, "--apply requires --confirm (scientific review and permissions)")
    # Prepare the package in a private non-discoverable directory. No symlinks
    # are allowed in its payload. Evidence aliases refer to immutable local runs.
    staging = delivery.with_name("." + delivery.name + ".staging")
    require(not staging.exists(), "staging directory already exists; inspect it")
    created = []
    try:
        shutil.copytree(package, staging, symlinks=False)
        created.append(staging)
        for tid in ids:
            factory.verified_export(staging, tid)
        ga.symlink_to(evaluator)
        created.append(ga)
        ha.symlink_to(solver)
        created.append(ha)
        staging.rename(delivery)
        created.remove(staging)
        created.append(delivery)
        final.PACKAGES = final.discover_packages()
        after = final.build(final.collect())
        verify_delta(before, accepted(after), ids)
        backup = package.parent / "ledger-before-promotion.json"
        if not backup.exists():
            shutil.copy2(ledger_path, backup)
        factory.atomic_json(ledger_path, after)
    except Exception:
        for path in reversed(created):
            if path.is_symlink():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
        raise
    print(
        json.dumps(
            {"status": "PROMOTED", "accepted": len(accepted(after)), "batch": args.batch}, indent=2
        )
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--package", type=Path, required=True)
    p.add_argument("--solver", type=Path, required=True)
    p.add_argument("--evaluator", type=Path)
    p.add_argument("--batch", default="batch-sourcepilot01")
    p.add_argument("--apply", action="store_true")
    p.add_argument("--confirm", action="store_true")
    args = p.parse_args()
    # Cooperating new operators serialize. Legacy controllers do not use this
    # lock: the operator must stop them before invoking this command.
    lock = ROOT / "experiments/runs/.factory-operator.lock"
    with lock.open("a") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        run(args)


if __name__ == "__main__":
    main()

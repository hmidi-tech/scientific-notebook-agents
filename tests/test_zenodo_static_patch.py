"""SYNTHETIC tests only; no notebook execution, Docker, model or network calls."""

import hashlib
import json
from pathlib import Path

import pytest

from scripts import zenodo_factory_recipes as factory
from scripts import zenodo_promote_verified as promote
from scripts import zenodo_static_campaign as campaign
from scripts import zenodo_static_subflows as static


def notebook(*cells):
    return json.dumps(
        {"nbformat": 4, "cells": [{"cell_type": "code", "source": c} for c in cells]}
    ).encode()


SOURCE = 'import pandas as pd\nimport numpy as np\ndf=pd.read_csv("data.csv")'
DATA = b"condition,strain,n,runtime,irrelevant\na,x,10,2,123\na,x,20,2,234\nb,y,10,4,345\n"


def test_joint_group_dependency_closure_and_reference(tmp_path):
    plans = static.discover(
        notebook(
            SOURCE,
            'df["rate"]=df["n"]/df["runtime"]*60',
            'df.groupby(["condition","strain"])["rate"].mean()',
        )
    )
    assert len(plans) == 1
    plan = plans[0]
    required, assignments = static.required_columns(plan)
    assert required == {"condition", "strain", "n", "runtime"}
    assert plan["cells"] == [0, 1, 2]
    oracle = static.oracle_rows(DATA, plan, required, assignments)
    (tmp_path / "data.csv").write_bytes(DATA)
    assert oracle == [(["a", "x"], [450.0]), (["b", "y"], [150.0])]
    assert static.same_rows(
        oracle,
        static.reference_rows(tmp_path, "data.csv", plan["groups"], "rate", "mean", assignments),
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "df = df.dropna()",
        "other = df",
        'df.loc[0,"n"]=0',
        "unknown(df)",
        "pd.read_csv = evil",
        "df = something()",
    ],
)
def test_unknown_mutations_fail_closed(mutation):
    assert not static.discover(notebook(SOURCE, mutation, 'df["n"].mean()'))


def test_no_exec_and_no_untrusted_call():
    assert not static.discover(
        notebook(SOURCE, 'df["rate"]=__import__("os").system("bad")', 'df["rate"].mean()')
    )


def test_missing_data_and_invalid_group_keys():
    plan = static.discover(notebook(SOURCE, 'df.groupby("condition")["n"].mean()'))[0]
    req, assign = static.required_columns(plan)
    with pytest.raises(ValueError):
        static.oracle_rows(b"condition,n\na,\nb,1\n", plan, req, assign)
    with pytest.raises(ValueError):
        static.oracle_rows(b"condition,n\n1,2\n2,3\n", plan, req, assign)


def test_real_recipe_contract_on_synthetic_data(tmp_path, monkeypatch):
    # Keep artifacts inside this synthetic root and let the existing factory
    # validate against its own root-relative artifact contract.
    root = Path(factory.__file__).resolve().parents[1]
    run = root / ".local" / "static_patch_synthetic_test"
    state = tmp_path / "state"
    (state / "inputs").mkdir(parents=True)
    digest = hashlib.sha256(DATA).hexdigest()
    (state / "inputs" / digest).write_bytes(DATA)
    commit = "a" * 40
    source = {
        "id": 999999,
        "sha256": "b" * 64,
        "repository_key": "test/synthetic",
        "commit": commit,
        "path": "notebook.ipynb",
    }
    rights = [
        {
            "notebook_id": 999999,
            "repository_key": "test/synthetic",
            "commit": commit,
            "source_path": "data.csv",
            "data_rights": "AUTHOR_GENERATED_EXPERIMENT",
            "asset": {
                "filename": "data.csv",
                "url": f"https://raw.githubusercontent.com/test/synthetic/{commit}/data.csv",
                "sha256": digest,
                "bytes": len(DATA),
                "license": "CC0-1.0",
                "license_url": "https://example.invalid/license",
                "attribution": "SYNTHETIC fixture",
            },
        }
    ]
    p = static.discover(
        notebook(
            SOURCE,
            'df["rate"]=df["n"]/df["runtime"]*60',
            'df.groupby(["condition","strain"])["rate"].mean()',
        )
    )[0]
    import shutil

    try:
        rec = static.build(state, run, source, p, rights)
        _, gold, oracle, packaged = factory.synthesize(root, rec, {"data.csv": DATA})
        assert rec["synthesis"] == "STATIC_SOURCE_SUBFLOW"
        assert rec["inputs"][0]["projection"]["mapping"] == {
            x: x for x in ("condition", "strain", "n", "runtime")
        }
        assert b"irrelevant" not in packaged["data.csv"]
        assert oracle[0]["values"] == [450.0]
        compile(gold, "gold_program.py", "exec")
        # Only execute the trusted generated reference on a SYNTHETIC fixture.
        env = {"__name__": "not_main"}
        exec(gold, env)
        (tmp_path / "data.csv").write_bytes(packaged["data.csv"])
        assert env["compute"](tmp_path) == [(["a", "x"], [450.0]), (["b", "y"], [150.0])]
        with pytest.raises(ValueError):
            static.build(state, run, source, p, [])
        (state / "inputs" / digest).write_bytes(b"tampered")
        with pytest.raises(ValueError):
            static.build(state, run, source, p, rights)
    finally:
        shutil.rmtree(run, ignore_errors=True)


def test_promotion_preserves_old_ids():
    promote.verify_delta({"old"}, {"old", "new"}, {"new"})
    with pytest.raises(ValueError):
        promote.verify_delta({"old"}, {"new"}, {"new"})
    with pytest.raises(ValueError):
        promote.verify_delta({"old"}, {"old"}, {"new"})


def test_solver_receipt_must_bind_candidate_and_oracle():
    receipt = {
        "task_id": "x",
        "candidate_sha256": "h",
        "status": "SOLVED",
        "isolation_probe": {"isolation_verified": True},
        "attempts": [
            {
                "category": "SOLVED",
                "verification": {
                    "category": "SOLVED",
                    "exit_code": 0,
                    "output_sha256": "o",
                    "oracle_check": {"passed": True, "compared_values": 2},
                },
            }
        ],
    }
    promote.verify_solver(receipt, "x", "h", 2)
    with pytest.raises(ValueError):
        promote.verify_solver(receipt, "x", "other", 2)
    with pytest.raises(ValueError):
        promote.verify_solver(receipt, "x", "h", 3)
    receipt["isolation_probe"]["isolation_verified"] = False
    with pytest.raises(ValueError):
        promote.verify_solver(receipt, "x", "h", 2)


def test_policy_fails_closed():
    config = {
        "synthesis": "STATIC_SOURCE_SUBFLOW",
        "notebook_id": 1,
        "source": {"data": [{"sha256": "asset"}]},
    }
    policy = {
        "allow_codex": True,
        "static_protocol": "static-source-subflow-v1",
        "scientific_protocol_approved": True,
        "solver_isolation_approved": True,
        "approval_reference": "SYNTHETIC",
        "notebook_ids": [1],
        "dataset_sha256": ["asset"],
    }
    assert not campaign.authorized(config, {})
    assert campaign.authorized(config, policy)
    assert not campaign.authorized(config, {**policy, "dataset_sha256": []})
    assert not campaign.authorized(config, {**policy, "solver_isolation_approved": False})


def test_reservations_include_failed_and_interrupted_calls(tmp_path):
    for i, n in enumerate([3, 2]):
        p = tmp_path / f"wave-{i:04d}" / "solver"
        p.mkdir(parents=True)
        (p / "inference-budget.json").write_text(json.dumps({"reserved": n}))
    assert campaign.reserved(tmp_path) == 5

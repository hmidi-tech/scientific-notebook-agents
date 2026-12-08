"""SYNTHETIC tests for the original-catalog inventory and local work mask."""

import json

from scripts import zenodo_mass_inventory as inventory
from scripts import zenodo_task_factory as factory


def catalog_row(notebook_id, path):
    return {
        "notebook_id": notebook_id,
        "repository": "synthetic/fixture",
        "source_commit": "a" * 40,
        "notebook_path": path,
        "notebook_url": f"https://github.com/synthetic/fixture/blob/{'a' * 40}/{path}",
        "language": "python",
        "archived_repository_license": "mit",
        "matches_exploratory_license_filter": True,
    }


def test_catalog_dispositions_preserve_aliases_and_unacquired_rows(tmp_path):
    catalog = tmp_path / "SYNTHETIC-catalog.json"
    rows = [catalog_row(1, "a.ipynb"), catalog_row(2, "a.ipynb"), catalog_row(3, "b.ipynb")]
    factory.atomic_json(catalog, {"notebooks": rows, "notebook_count": 3})
    result, work = inventory.reconcile(catalog, [], [], {}, set())

    assert result["counts"]["catalog_screened"] == 3
    assert [row["id"] for row in result["sources"]] == [1, 2, 3]
    assert result["sources"][0]["disposition"] == "ACQUISITION_NEEDED"
    assert result["sources"][1]["disposition"] == "DUPLICATE_SOURCE"
    assert result["sources"][1]["duplicate_of"] == 1
    assert result["sources"][2]["acquisition"] == "NOT_RUN"
    assert work == {}


def test_corrupt_or_remote_assigned_cache_cannot_enter_local_work(tmp_path):
    catalog = tmp_path / "SYNTHETIC-catalog.json"
    source_rows = [catalog_row(1, "a.ipynb"), catalog_row(2, "b.ipynb")]
    factory.atomic_json(catalog, {"notebooks": source_rows, "notebook_count": 2})
    root = tmp_path / "SYNTHETIC-cache"
    raw = b'{"nbformat":4,"cells":[]}'
    digest = factory.batch.sha(raw)
    notice = b"Permission is hereby granted, free of charge. SYNTHETIC fixture."
    notice_digest = factory.batch.sha(notice)
    for item in source_rows:
        row = factory.normalized_row(item)
        row.update(
            state="SOURCE_ACQUIRED",
            sha256=digest if row["id"] == 1 else "b" * 64,
            bytes=len(raw),
            code_license={
                "url": f"https://raw.githubusercontent.com/synthetic/fixture/{'a' * 40}/LICENSE",
                "status": "NOTICE_ACQUIRED",
                "sha256": notice_digest,
                "archived_spdx": "mit",
            },
        )
        factory.atomic_json(root / "sources" / f"{row['id']}.json", row)
    (root / "notebooks").mkdir()
    (root / "notebooks" / f"{digest}.ipynb").write_bytes(raw)
    (root / "notebooks" / f"{'b' * 64}.ipynb").write_bytes(b"SYNTHETIC corruption")
    (root / "licenses").mkdir()
    (root / "licenses" / notice_digest).write_bytes(notice)
    result, work = inventory.reconcile(catalog, [root], [], {}, {1})

    first, second = result["sources"]
    assert first["assignment"] == "REMOTE_RESERVED"
    assert first["acquisition"] == "VERIFIED_LOCAL"
    assert second["acquisition"] == "CACHE_INVALID"
    assert work == {}


def test_parse_checkpoint_reuses_exact_inputs_without_execution(tmp_path):
    root = tmp_path / "SYNTHETIC-cache"
    root.mkdir()
    path = root / "SYNTHETIC.ipynb"
    raw = json.dumps(
        {
            "nbformat": 4,
            "cells": [{"cell_type": "code", "source": "raise ValueError('SYNTHETIC')\nx.mean()"}],
        }
    ).encode()
    path.write_bytes(raw)
    digest = factory.batch.sha(raw)

    first = inventory.scan(path, digest, root)
    repeated = inventory.scan(path, digest, root)

    assert first["status"] == "PARSED"
    assert first["subtasks"][0]["operations"] == ["mean"]
    assert repeated == first
    path.write_bytes(b"SYNTHETIC altered source")
    assert inventory.scan(path, digest, root)["status"] == "CACHE_INVALID"


def test_typed_draft_preserves_scientific_operation_and_input_contract():
    raw = json.dumps(
        {
            "nbformat": 4,
            "cells": [
                {"cell_type": "code", "source": "import pandas as pd"},
                {"cell_type": "code", "source": "df = pd.read_csv('SYNTHETIC/table.csv')"},
                {"cell_type": "code", "source": "result = df.groupby('site')['value'].median()"},
            ],
        }
    ).encode()
    drafts = inventory.grounded_drafts(raw, factory.batch.sha(raw))

    assert len(drafts) == 1
    assert drafts[0]["original_dataset_paths"] == ["SYNTHETIC/table.csv"]
    assert drafts[0]["output_schema"] == {"key": ["site"], "values": ["median_value"]}
    assert "Read benchmark/datasets/table.csv" in drafts[0]["task_instruction"]
    assert drafts[0]["reference"] == "NOT_RUN"


def test_remote_receipt_counts_file_without_claiming_local_or_data_admission(tmp_path):
    catalog = tmp_path / "SYNTHETIC-catalog.json"
    row = catalog_row(1, "a.ipynb")
    factory.atomic_json(catalog, {"notebooks": [row], "notebook_count": 1})
    inv, _ = inventory.reconcile(catalog, [], [], {}, set())
    remote = tmp_path / "SYNTHETIC-remote.json"
    source = factory.normalized_row(row)
    source.update(state="SOURCE_ACQUIRED", sha256="a" * 64, code_notice_status="NOTICE_ACQUIRED")
    factory.atomic_json(
        remote,
        {
            "state_entries": {"intake12_state": [], "intake12_acquired": [source]},
            "rights_reviews": [],
            "supplementary_records": [{"record_id": 2}],
            "processed": {},
        },
    )

    deposits, pending = inventory.reconcile_remote(inv, remote)
    assert inv["sources"][0]["acquisition"] == "ACQUIRED_REMOTE_RECEIPT"
    assert inv["sources"][0]["data_rights"] == "REVIEW_NEEDED"
    assert inv["sources"][0]["assignment"] == "UNASSIGNED"
    assert inv["remote_evidence"]["original_notebooks_acquired_remote_only"] == 1
    assert deposits[0]["disposition"] == "DISCOVERY_ONLY"
    assert pending == []

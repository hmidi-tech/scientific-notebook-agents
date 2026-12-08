"""SYNTHETIC regression cases for reusing the CRC reference archive."""

import pytest

from scripts import zenodo_task_factory as factory


def test_reused_crc_reference_requires_same_receipt_and_gold_bytes(tmp_path):
    from scripts.hpc import scitas_crc_export_repair as repair

    config = {"task_id": "SYNTHETIC_crc", "output": "synthetic.json"}
    gold = b'[{"key":["SYNTHETIC"],"values":[2]}]'
    receipt = {"runs": [{"output_sha256": factory.batch.sha(gold)}] * 2}
    saved = tmp_path / "reference-receipt.json"
    factory.atomic_json(saved, receipt)
    reference = tmp_path / "docker-SYNTHETIC"
    reference.mkdir()
    (reference / saved.name).write_bytes(saved.read_bytes())
    destination = (
        reference
        / "step2_executed/SYNTHETIC_crc"
        / "benchmark/eval_programs/gold_results/synthetic.json"
    )
    destination.parent.mkdir(parents=True)
    destination.write_bytes(gold)

    assert repair.archived_reference(saved, config, receipt) == reference

    destination.write_bytes(gold + b"\n")
    with pytest.raises(ValueError, match="gold checksum"):
        repair.archived_reference(saved, config, receipt)

    destination.write_bytes(gold)
    (reference / saved.name).write_bytes(saved.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="reference replay archive"):
        repair.archived_reference(saved, config, receipt)

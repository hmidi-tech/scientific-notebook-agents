from scientific_notebook_agents.core.experiment import (
    ExperimentStatus,
    build_receipt,
    canonical_json_sha256,
    validate_receipt,
)


def test_experiment_receipt_is_hash_bound_and_does_not_infer_acceptance():
    receipt = build_receipt(
        experiment_id="task95-native-v4",
        track="track_a",
        task_id="task_95",
        configuration={"container": {"network": "none"}},
        source_revision="97ec586bae7a65e07296746f0f9856dc802eee9f",
        input_hashes={"prediction.pdb": "a" * 64},
        environment={"python": "3.12", "docker": "NOT_RUN"},
        status=ExperimentStatus.BLOCKED_SCIENTIFIC_REVIEW,
        scientific_acceptance="NOT_RUN",
    )
    data = receipt.as_dict()
    assert data["configuration_hash"] == canonical_json_sha256({"container": {"network": "none"}})
    assert data["status"] == "BLOCKED_SCIENTIFIC_REVIEW"
    assert data["scientific_acceptance"] == "NOT_RUN"
    assert validate_receipt(data).as_dict() == data


def test_receipt_rejects_unknown_status_and_bad_digest():
    base = build_receipt(
        experiment_id="fixture",
        track="track_b",
        task_id="notebook-18",
        configuration={},
        source_revision="fixture",
        input_hashes={},
        environment={},
        status=ExperimentStatus.NOT_RUN,
    ).as_dict()
    try:
        validate_receipt(base | {"status": "PASS"})
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown status must be rejected")
    try:
        validate_receipt(base | {"input_hashes": {"source.ipynb": "xyz"}})
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid digest must be rejected")


def test_receipt_requires_timezone_and_rejects_naive_timestamp():
    base = build_receipt(
        experiment_id="fixture",
        track="track_b",
        task_id="notebook-18",
        configuration={},
        source_revision="fixture",
        input_hashes={},
        environment={},
        status=ExperimentStatus.NOT_RUN,
    ).as_dict()
    try:
        validate_receipt(base | {"created_utc": "2026-11-18T12:00:00"})
    except ValueError:
        pass
    else:
        raise AssertionError("Naive timestamps must be rejected")

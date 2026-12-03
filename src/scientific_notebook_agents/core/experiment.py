"""Typed lifecycle statuses and receipt validation for scientific experiments."""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ExperimentStatus(StrEnum):
    NOT_RUN = "NOT_RUN"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"
    BLOCKED_DATA = "BLOCKED_DATA"
    BLOCKED_RIGHTS = "BLOCKED_RIGHTS"
    BLOCKED_ENVIRONMENT = "BLOCKED_ENVIRONMENT"
    BLOCKED_SECURITY = "BLOCKED_SECURITY"
    BLOCKED_SCIENTIFIC_REVIEW = "BLOCKED_SCIENTIFIC_REVIEW"
    BLOCKED_MODEL_ACCESS = "BLOCKED_MODEL_ACCESS"


@dataclass(frozen=True)
class ExperimentReceipt:
    experiment_id: str
    track: str
    task_id: str
    configuration_hash: str
    source_revision: str
    input_hashes: dict[str, str]
    environment: dict[str, Any]
    status: ExperimentStatus
    scientific_acceptance: str
    created_utc: str

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["status"] = self.status.value
        return data


def canonical_json_sha256(value: Any) -> str:
    """Hash a JSON-compatible value using sorted, compact, UTF-8 encoding."""
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_receipt(
    *,
    experiment_id: str,
    track: str,
    task_id: str,
    configuration: dict[str, Any],
    source_revision: str,
    input_hashes: dict[str, str],
    environment: dict[str, Any],
    status: ExperimentStatus,
    scientific_acceptance: str = "NOT_RUN",
) -> ExperimentReceipt:
    """Build a receipt without claiming acceptance or an execution result."""
    if not all(isinstance(value, str) and value for value in (experiment_id, track, task_id)):
        raise ValueError("Experiment identity fields are required")
    if not isinstance(configuration, dict):
        raise ValueError("Configuration must be an object")
    if not isinstance(source_revision, str) or not source_revision:
        raise ValueError("Source revision is required")
    if not isinstance(input_hashes, dict):
        raise ValueError("Input hashes must be an object")
    for name, digest in input_hashes.items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise ValueError("Input names and SHA-256 digests must be strings")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid SHA-256 input digest")
    if not isinstance(environment, dict):
        raise ValueError("Environment must be an object")
    if not isinstance(scientific_acceptance, str):
        raise ValueError("Scientific acceptance must be text")
    return ExperimentReceipt(
        experiment_id=experiment_id,
        track=track,
        task_id=task_id,
        configuration_hash=canonical_json_sha256(configuration),
        source_revision=source_revision,
        input_hashes=dict(sorted(input_hashes.items())),
        environment=environment,
        status=status,
        scientific_acceptance=scientific_acceptance,
        created_utc=datetime.now(UTC).isoformat(),
    )


def validate_receipt(data: dict[str, Any]) -> ExperimentReceipt:
    """Validate a serialized receipt before it is consumed or published."""
    required = {
        "experiment_id",
        "track",
        "task_id",
        "configuration_hash",
        "source_revision",
        "input_hashes",
        "environment",
        "status",
        "scientific_acceptance",
        "created_utc",
    }
    if not isinstance(data, dict) or set(data) != required:
        raise ValueError("Unexpected experiment receipt fields")
    try:
        status = ExperimentStatus(data["status"])
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid experiment status") from exc
    if not all(
        isinstance(data[name], str) and data[name]
        for name in (
            "experiment_id",
            "track",
            "task_id",
            "source_revision",
            "scientific_acceptance",
        )
    ):
        raise ValueError("Receipt identity fields are required")
    if not isinstance(data["input_hashes"], dict) or not isinstance(data["environment"], dict):
        raise ValueError("Receipt inputs and environment must be objects")
    for name, digest in data["input_hashes"].items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise ValueError("Input names and SHA-256 digests must be strings")
        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
            raise ValueError("Invalid SHA-256 input digest")
    if len(data["configuration_hash"]) != 64:
        raise ValueError("Invalid configuration hash")
    if any(c not in "0123456789abcdef" for c in data["configuration_hash"]):
        raise ValueError("Invalid configuration hash")
    if not isinstance(data["created_utc"], str):
        raise ValueError("created_utc must be an ISO timestamp")
    try:
        timestamp = datetime.fromisoformat(data["created_utc"])
    except ValueError as exc:
        raise ValueError("created_utc must be an ISO timestamp") from exc
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("created_utc must include a timezone")
    return ExperimentReceipt(
        experiment_id=data["experiment_id"],
        track=data["track"],
        task_id=data["task_id"],
        configuration_hash=data["configuration_hash"],
        source_revision=data["source_revision"],
        input_hashes=dict(sorted(data["input_hashes"].items())),
        environment=data["environment"],
        status=status,
        scientific_acceptance=data["scientific_acceptance"],
        created_utc=data["created_utc"],
    )

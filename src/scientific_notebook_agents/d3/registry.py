"""Curator metadata and a guarded adapter to the existing local task manifest.

Registry validity is not scientific task acceptance. This module never launches
an agent, imports an upstream evaluator, or treats registry digests as local images.
"""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from ..safety import SafetyError, contained, project_output
from .isolation import FORBIDDEN, export_solver_inputs
from .manifest import TaskManifest

STAGES = (
    "METADATA_INSPECTED",
    "PUBLIC_BUNDLE_AUDITED",
    "ENVIRONMENT_AVAILABLE",
    "REFERENCE_CHECKED",
    "EVALUATOR_VALIDATED",
    "AGENT_RUN_VALIDATED",
    "REPEATED_MEASUREMENT",
)
DEPENDENCIES = {
    "PUBLIC_BUNDLE_AUDITED": ("METADATA_INSPECTED",),
    "ENVIRONMENT_AVAILABLE": ("METADATA_INSPECTED",),
    "REFERENCE_CHECKED": ("PUBLIC_BUNDLE_AUDITED", "ENVIRONMENT_AVAILABLE"),
    "EVALUATOR_VALIDATED": ("REFERENCE_CHECKED",),
    "AGENT_RUN_VALIDATED": ("EVALUATOR_VALIDATED",),
    "REPEATED_MEASUREMENT": ("AGENT_RUN_VALIDATED",),
}
TASK_KEYS = {
    "task_id",
    "discipline",
    "scientific_purpose",
    "source",
    "upstream",
    "public_bundle",
    "outputs",
    "environment",
    "evaluation",
    "validation",
    "licenses",
    "limitations",
    "next_action",
    "card_path",
}


def _sha(value: str | None, *, nullable: bool = False) -> None:
    if nullable and value is None:
        return
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{64}", value):
        raise ValueError("Expected a SHA-256 digest")


def _relative(value: str) -> None:
    if not isinstance(value, str) or not value or any(ord(c) < 32 for c in value):
        raise SafetyError("Expected a printable relative POSIX path")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or "\\" in value
        or path.as_posix() != value
        or any(p in {".", ".."} or p.startswith(".") for p in path.parts)
    ):
        raise SafetyError("Noncanonical or unsafe relative path")


def _timestamp(value: str) -> None:
    if not isinstance(value, str) or datetime.fromisoformat(value).utcoffset() is None:
        raise ValueError("Evidence requires a timezone-aware timestamp")


def validate_stages(stages: dict) -> None:
    """Require independent receipts; never infer a later PASS from implementation."""
    if not isinstance(stages, dict) or set(stages) != set(STAGES):
        raise ValueError("All seven validation stages must be recorded independently")
    for name, entry in stages.items():
        if not isinstance(entry, dict) or set(entry) != {
            "status",
            "timestamp",
            "evidence",
            "reason",
        }:
            raise ValueError("Stage must contain status, timestamp, evidence and reason")
        if entry["status"] not in ("PASS", "FAIL", "BLOCKED", "NOT_RUN"):
            raise ValueError("Invalid validation status")
        _timestamp(entry["timestamp"])
        if not isinstance(entry["reason"], str) or not entry["reason"].strip():
            raise ValueError("Every stage needs an explanation")
        if not isinstance(entry["evidence"], list) or any(
            not isinstance(item, str) or not item.strip() for item in entry["evidence"]
        ):
            raise ValueError("Evidence must be a list of references")
        if entry["status"] == "PASS":
            if not entry["evidence"]:
                raise ValueError("PASS requires recorded evidence")
            if any(stages[p]["status"] != "PASS" for p in DEPENDENCIES.get(name, ())):
                raise ValueError("PASS requires independently passed prerequisite stages")


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key in registry")
        result[key] = value
    return result


def load_registry(path: Path) -> dict:
    """Validate the versioned metadata and instruction bytes without external I/O."""
    if path.stat().st_size > 1_000_000:
        raise ValueError("Registry exceeds the 1 MB metadata limit")
    raw = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    try:
        return _validate_registry(raw, path)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Malformed registry field") from exc


def _validate_registry(raw: dict, path: Path) -> dict:
    if not isinstance(raw, dict) or set(raw) != {
        "schema_version",
        "benchmark_id",
        "package_version",
        "evidence_type",
        "scope",
        "tasks",
    }:
        raise ValueError("Unexpected registry schema")
    if type(raw["schema_version"]) is not int or raw["schema_version"] != 1:
        raise ValueError("Unsupported registry schema version")
    if raw["scope"] != "CURATOR_ONLY" or raw["evidence_type"] not in ("REAL_METADATA", "SYNTHETIC"):
        raise ValueError("Registry must be explicitly classified curator metadata")
    if not all(isinstance(raw[k], str) and raw[k] for k in ("benchmark_id", "package_version")):
        raise ValueError("Benchmark identity and version are required")
    if not isinstance(raw["tasks"], list) or not raw["tasks"]:
        raise ValueError("Nonempty task list required")
    ids = set()
    for task in raw["tasks"]:
        if not isinstance(task, dict) or set(task) != TASK_KEYS:
            raise ValueError("Unexpected task fields; evaluator payloads are not registry fields")
        task_id = task["task_id"]
        if not isinstance(task_id, str) or not re.fullmatch(r"task_[A-Za-z0-9_-]+", task_id):
            raise ValueError("Invalid task ID")
        if task_id in ids:
            raise ValueError("Duplicate task ID")
        ids.add(task_id)
        if raw["evidence_type"] == "REAL_METADATA" and not re.fullmatch(r"task_[0-9]+", task_id):
            raise ValueError("Real D3 task IDs must be numeric")
        source = task["source"]
        if raw["evidence_type"] == "REAL_METADATA" and task["licenses"]["datasets"] == "SYNTHETIC":
            raise ValueError("Real inputs cannot inherit synthetic rights")
        if not source["repo_url"].startswith("https://"):
            raise ValueError("HTTPS source provenance required")
        upstream = task["upstream"]
        if not re.fullmatch(r"[a-f0-9]{40}", upstream["revision"]):
            raise ValueError("Pin the upstream metadata revision")
        for field in ("row_sha256", "public_metadata_sha256"):
            _sha(upstream[field])
        _timestamp(upstream["retrieved_at"])
        validate_stages(task["validation"])
        bundle = task["public_bundle"]
        instruction = bundle["instruction"]
        _relative(instruction["path"])
        _sha(instruction["sha256"])
        content = contained(path.parent, instruction["path"]).read_bytes()
        if (
            hashlib.sha256(content).hexdigest() != instruction["sha256"]
            or len(content) != instruction["size_bytes"]
        ):
            raise SafetyError("Instruction bytes differ from the pinned receipt")
        card_path = task["card_path"]
        _relative(card_path)
        if not card_path.startswith("cards/") or not card_path.endswith(".md"):
            raise SafetyError("Human-readable cards must be in cards/*.md")
        contained(path.parent, card_path)
        paths = []
        for item in bundle["data_files"]:
            _relative(item["source_path"])
            _relative(item["export_path"])
            parts = PurePosixPath(item["export_path"]).parts
            if len(parts) < 2 or parts[0] != "datasets" or FORBIDDEN.intersection(parts):
                raise SafetyError("Dataset export path crosses the public boundary")
            _sha(item["sha256"], nullable=True)
            if item["size_bytes"] is not None and (
                type(item["size_bytes"]) is not int or item["size_bytes"] < 0
            ):
                raise ValueError("Unknown input sizes are null, otherwise nonnegative integers")
            paths.append(item["export_path"])
        if not paths or len(set(paths)) != len(paths):
            raise ValueError("Dataset inventory must be nonempty and unique")
        for preview in bundle["preview_files"]:
            _relative(preview["path"])
            _sha(preview["sha256"])
            preview_path = PurePosixPath(preview["path"])
            if len(preview_path.parts) != 1 or not preview_path.name.endswith("_preview.txt"):
                raise SafetyError("Only top-level preview files can be exported")
            paths.append(preview["path"])
        if len(set(paths)) != len(paths):
            raise ValueError("Public inventory contains duplicate paths")
        outputs = []
        for output in task["outputs"]:
            _relative(output["path"])
            parts = PurePosixPath(output["path"]).parts
            if len(parts) < 2 or parts[0] != "pred_results" or FORBIDDEN.intersection(parts):
                raise SafetyError("Outputs must be below pred_results/")
            outputs.append(output["path"])
        if not outputs or len(set(outputs)) != len(outputs):
            raise ValueError("Output contract must be nonempty and unique")
        env = task["environment"]
        if env["image_tag"] != f"hananemoussa/d3-gym:{task_id}":
            raise ValueError("Image tag does not match task ID")
        for field in ("registry_digest", "local_digest"):
            if env[field] is not None and not re.fullmatch(r"sha256:[a-f0-9]{64}", env[field]):
                raise ValueError("Invalid image digest")
        if (
            task["validation"]["ENVIRONMENT_AVAILABLE"]["status"] == "PASS"
            and env["local_digest"] is None
        ):
            raise ValueError("A registry tag is not an available local environment")
        _sha(task["evaluation"]["script_sha256"])
        if set(task["evaluation"]) != {
            "script_sha256",
            "source_field",
            "confidentiality",
            "oracle",
            "static_stdout_contract",
            "image_stdout_contract",
            "verdict_parser",
            "confidence",
            "reviewer",
            "human_review_status",
            "native_vs_separate",
        }:
            raise ValueError("Only evaluation metadata is permitted, never evaluator payloads")
        if task["validation"]["EVALUATOR_VALIDATED"]["status"] == "PASS" and (
            task["evaluation"]["image_stdout_contract"] is None
            or task["evaluation"]["verdict_parser"] is None
        ):
            raise ValueError("Evaluator validation needs a reviewed image verdict contract")
        if task["validation"]["PUBLIC_BUNDLE_AUDITED"]["status"] == "PASS":
            if (
                bundle["inventory_complete"] is not True
                or bundle["path_mapping_status"] != "VERIFIED"
                or task["licenses"]["datasets"] not in ("VERIFIED", "SYNTHETIC")
                or any(i["sha256"] is None or i["size_bytes"] is None for i in bundle["data_files"])
            ):
                raise ValueError("Public audit PASS requires complete inputs, mapping and rights")
            _sha(bundle["content_review_sha256"])
    return raw


def readiness(registry: dict) -> dict:
    """Count preparation stages separately; absent agent measurements remain null."""
    counts = {
        stage: sum(t["validation"][stage]["status"] == "PASS" for t in registry["tasks"])
        for stage in STAGES
    }
    return {
        "evidence_type": registry["evidence_type"],
        "selected_candidates": len(registry["tasks"]),
        "stage_pass_counts": counts,
        "agent_success_rate": None,
        "agent_success_rate_reason": "Registry stages are not a run-level outcome ledger",
        "execution_enabled": False,
    }


def export_registered_inputs(
    registry_path: Path,
    task_id: str,
    manifest_path: Path,
    destination: Path,
    *,
    receipt_path: Path | None = None,
    validator_version: str | None = None,
    permitted_dependencies: tuple[str, ...] = (),
) -> dict[str, str]:
    """Check curated hashes, then delegate to the established public exporter.

    The optional receipt lives outside solver inputs and carries reviewed public
    metadata and the selected validator version. It is not solver authorization.
    """
    registry = load_registry(registry_path)
    matches = [t for t in registry["tasks"] if t["task_id"] == task_id]
    if len(matches) != 1:
        raise ValueError("Task is not selected in this registry")
    task = matches[0]
    if task["validation"]["PUBLIC_BUNDLE_AUDITED"]["status"] != "PASS":
        raise SafetyError("BLOCKED_PUBLIC_BUNDLE: audited inputs are required")
    manifest = TaskManifest.load(manifest_path)
    expected_type = "REAL" if registry["evidence_type"] == "REAL_METADATA" else "SYNTHETIC"
    if (
        manifest.task_id != task_id
        or manifest.source_repo != task["source"]["repo_url"]
        or manifest.evidence_type != expected_type
    ):
        raise SafetyError("Registry and local task manifest disagree")
    expected = {i["export_path"]: i["sha256"] for i in task["public_bundle"]["data_files"]}
    expected["task_instruction.txt"] = task["public_bundle"]["instruction"]["sha256"]
    for preview in task["public_bundle"]["preview_files"]:
        _relative(preview["path"])
        _sha(preview["sha256"])
        expected[preview["path"]] = preview["sha256"]
    if set(manifest.public_paths()) != set(expected):
        raise SafetyError("Public inventory differs from the audited registry")
    sizes = {
        item["export_path"]: item["size_bytes"] for item in task["public_bundle"]["data_files"]
    }
    sizes["task_instruction.txt"] = task["public_bundle"]["instruction"]["size_bytes"]
    if receipt_path is not None:
        receipt_path = project_output(receipt_path)
        destination_path = project_output(destination)
        if (
            receipt_path.is_relative_to(destination_path)
            or receipt_path.is_relative_to(manifest_path.parent.resolve())
            or receipt_path.exists()
        ):
            raise SafetyError("Use a fresh export receipt outside both task roots")
        if not validator_version or any(not entry.strip() for entry in permitted_dependencies):
            raise ValueError("Declare the validator version and permitted dependencies")
    exported = export_solver_inputs(
        manifest_path, destination, expected_hashes=expected, expected_sizes=sizes
    )
    if receipt_path is not None:
        receipt = {
            "schema_version": 1,
            "task_id": task_id,
            "evidence_type": manifest.evidence_type,
            "package_version": registry["package_version"],
            "upstream_metadata_revision": task["upstream"]["revision"],
            "dataset_source_commit": task["source"]["source_commit"],
            "instruction_sha256": exported["task_instruction.txt"],
            "public_artifacts_sha256": exported,
            "solver_environment": {
                "kind": manifest.environment["kind"],
                "platform": task["environment"]["platform"],
                "solver_image_digest": task["environment"]["solver_image_digest"],
            },
            "output_contract": task["outputs"],
            "permitted_dependencies": list(permitted_dependencies),
            "rights": manifest.licenses,
            "validator_version": validator_version,
            "exported_utc": datetime.now(UTC).isoformat(),
        }
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        with receipt_path.open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write("\n")
    return exported

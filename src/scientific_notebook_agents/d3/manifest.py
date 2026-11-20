"""Our manifest format, not a claim about D3-Gym's upstream schema."""

import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from ..safety import SafetyError, contained

Status = Literal["NOT_RUN", "BLOCKED", "PASS", "FAIL"]
LICENSE_STATES = {"UNKNOWN", "VERIFIED", "SYNTHETIC"}


@dataclass(frozen=True)
class TaskManifest:
    task_id: str
    source_repo: str
    evidence_type: str
    instruction: str
    previews: tuple[str, ...]
    datasets: tuple[str, ...]
    environment: dict
    restricted: dict
    licenses: dict
    run_status: Status
    error_category: str | None

    @classmethod
    def load(cls, path: Path) -> "TaskManifest":
        raw = json.loads(path.read_text(encoding="utf-8"))
        required = {
            "schema_version",
            "task_id",
            "source_repo",
            "evidence_type",
            "instruction",
            "previews",
            "datasets",
            "environment",
            "restricted",
            "licenses",
            "run_status",
            "error_category",
        }
        if (
            not isinstance(raw, dict)
            or set(raw) != required
            or type(raw["schema_version"]) is not int
            or raw["schema_version"] != 1
        ):
            raise ValueError("Manifest must match schema_version 1 exactly")
        if not isinstance(raw["task_id"], str) or not re.fullmatch(
            r"task_[A-Za-z0-9_-]+", raw["task_id"]
        ):
            raise ValueError("Invalid task_id")
        if not isinstance(raw["evidence_type"], str) or raw["evidence_type"] not in {
            "SYNTHETIC",
            "REAL",
        }:
            raise ValueError("Invalid evidence_type")
        if not isinstance(raw["source_repo"], str) or not raw["source_repo"].startswith(
            ("https://", "synthetic://")
        ):
            raise ValueError("source_repo must be an explicit URL")
        if raw["evidence_type"] == "REAL" and not raw["source_repo"].startswith("https://"):
            raise ValueError("Real sources require an HTTPS provenance URL")
        if not isinstance(raw["run_status"], str) or raw["run_status"] not in {
            "NOT_RUN",
            "BLOCKED",
            "PASS",
            "FAIL",
        }:
            raise ValueError("Invalid run_status")
        if raw["error_category"] is not None and not isinstance(raw["error_category"], str):
            raise ValueError("Invalid error_category")
        environment = raw["environment"]
        if (
            not isinstance(environment, dict)
            or not isinstance(environment.get("kind"), str)
            or environment["kind"] not in {"offline", "docker"}
        ):
            raise ValueError("Invalid environment")
        image = environment.get("image")
        if environment["kind"] == "docker" and (
            not isinstance(image, str)
            or not re.fullmatch(r"hananemoussa/d3-gym:task_[0-9]+", image)
        ):
            raise ValueError("Expected one named upstream D3 image")
        licenses = raw["licenses"]
        if not isinstance(licenses, dict) or set(licenses) != {"repository_code", "datasets"}:
            raise ValueError("Separate repository and dataset licenses are required")
        if any(
            not isinstance(value, str) or value not in LICENSE_STATES for value in licenses.values()
        ):
            raise ValueError("Invalid license status")
        if raw["evidence_type"] == "REAL" and "SYNTHETIC" in licenses.values():
            raise ValueError("Real data cannot use synthetic license status")
        for name in ("previews", "datasets"):
            if not isinstance(raw[name], list) or any(not isinstance(p, str) for p in raw[name]):
                raise ValueError(f"{name} must be a list of relative paths")
        if not raw["datasets"]:
            raise ValueError("At least one dataset file is required")
        restricted = raw["restricted"]
        if not isinstance(restricted, dict) or set(restricted) != {
            "reference_code",
            "gold",
            "eval",
        }:
            raise ValueError("Missing restricted fields")
        if any(not isinstance(v, list) for v in restricted.values()):
            raise ValueError("Restricted entries must be lists")
        paths = [raw["instruction"], *raw["previews"], *raw["datasets"]]
        private = [p for group in restricted.values() for p in group]
        if any(not isinstance(p, str) for p in [*paths, *private]):
            raise ValueError("All manifest paths must be strings")
        if any(
            Path(p).as_posix() != p
            or unicodedata.normalize("NFC", p) != p
            or ":" in p
            or not p.isprintable()
            or any(part.rstrip(" .") != part for part in Path(p).parts)
            for p in [*paths, *private]
        ):
            raise SafetyError("Manifest paths must use a canonical portable spelling")
        public_names = {p.casefold() for p in paths}
        if len(paths) != len(public_names) or public_names & {p.casefold() for p in private}:
            raise SafetyError("Public paths must be unique and disjoint from restricted paths")
        for item in [*paths, *private]:
            file = contained(path.parent, item)
            if not file.is_file():
                raise ValueError("Manifest paths must name files explicitly")
        if raw["instruction"] != "task_instruction.txt":
            raise ValueError("Expected task_instruction.txt")
        if any(len(Path(p).parts) != 1 or not p.endswith("_preview.txt") for p in raw["previews"]):
            raise SafetyError("Only top-level *_preview.txt files are public previews")
        if any(Path(p).parts[0] != "datasets" for p in raw["datasets"]):
            raise SafetyError("Dataset paths must be below datasets/")
        raw.pop("schema_version")
        raw["previews"], raw["datasets"] = tuple(raw["previews"]), tuple(raw["datasets"])
        return cls(**raw)

    def public_paths(self) -> tuple[str, ...]:
        return (self.instruction, *self.previews, *self.datasets)

"""Inspect an approved local pilot image without starting a container."""

import argparse
import ast
import hashlib
import json
import os
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from scientific_notebook_agents.agents.process import run_streamed  # noqa: E402
from scientific_notebook_agents.safety import project_output  # noqa: E402

IMAGE = (
    "hananemoussa/d3-gym@sha256:5198bf29dc812e5cec1c45f5ad366e8ecbac573291b7af0f627de5714a527e9d"
)
TARGETS = {
    "VALSARTAN.pdb": "/task/benchmark/datasets/sensaas/examples/VALSARTAN.pdb",
    "tran.txt": "/task/benchmark/datasets/sensaas/examples/tran.txt",
    "task_instruction.txt": "/task/task_instruction.txt",
    "entrypoint.sh": "/task/entrypoint.sh",
    "eval_script.py": "/task/eval_script.py",
    "requirements.txt": "/task/requirements.txt",
}
SOURCE_HASHES = {
    "VALSARTAN.pdb": "71bb8b00b701448790539b6b66db6b02c980b9c70d5fd37ffa0dc29c59db4fb2",
    "tran.txt": "05417fac9ece6eeeabbfebf420355fe9c3c1d82d0f0f7251d9531b841bdf7d5a",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect(private: Path, output: Path, task_id: str = "task_95") -> dict:
    registry = json.loads((ROOT / "benchmarks/pilot/tasks.json").read_text())
    task = next(t for t in registry["tasks"] if t["task_id"] == task_id)
    selected_image = "hananemoussa/d3-gym@" + task["environment"]["registry_digest"]
    targets = {
        Path(item["source_path"]).name: "/task/" + item["source_path"]
        for item in task["public_bundle"]["data_files"]
    }
    targets.update(
        {
            name: TARGETS[name]
            for name in (
                "task_instruction.txt",
                "entrypoint.sh",
                "eval_script.py",
                "requirements.txt",
            )
        }
    )
    private, output = project_output(private), project_output(output)
    if not private.is_relative_to(ROOT / ".local"):
        raise ValueError("Curation files must remain below ignored .local/")
    if output.exists() or private.exists():
        raise FileExistsError("Fresh receipt and curation directory required")
    os.umask(0o077)
    private.mkdir(parents=True, mode=0o700)
    output.parent.mkdir(parents=True, exist_ok=True)
    run_id = uuid.uuid4().hex
    name = "sna-inspect-" + run_id
    result = {
        "schema_version": 1,
        "evidence_type": "STATIC_SOURCE_INSPECTION",
        "created_utc": datetime.now(UTC).isoformat(),
        "image": selected_image,
        "task_id": task_id,
        "script_sha256": sha256(Path(__file__)),
        "execution_status": "NOT_RUN",
        "files": {},
        "commands": [],
        "cleanup": "NOT_RUN",
    }
    deadline = time.monotonic() + 180

    def call(args):
        start = time.monotonic()
        record = {"argv": ["docker", *args], "start_utc": datetime.now(UTC).isoformat()}
        result["commands"].append(record)
        try:
            response = run_streamed(
                record["argv"], cwd=ROOT, timeout=max(1, min(20, deadline - start))
            )
            record.update(
                returncode=response.returncode, stdout=response.stdout, stderr=response.stderr
            )
            return response.stdout
        except Exception as exc:
            record.update(error=str(exc))
            raise
        finally:
            record["seconds"] = time.monotonic() - start

    attempted = False
    try:
        info = json.loads(
            call(
                [
                    "image",
                    "inspect",
                    "--format",
                    '{"Id":{{json .Id}},"RepoDigests":{{json .RepoDigests}},'
                    '"RepoTags":{{json .RepoTags}},"Size":{{.Size}},"Os":{{json .Os}},'
                    '"Architecture":{{json .Architecture}},'
                    '"WorkingDir":{{json .Config.WorkingDir}},'
                    '"Entrypoint":{{json .Config.Entrypoint}},"Cmd":{{json (index .Config "Cmd")}},'
                    '"User":{{json (index .Config "User")}}}',
                    selected_image,
                ]
            )
        )
        if selected_image not in info["RepoDigests"] or (info["Os"], info["Architecture"]) != (
            "linux",
            "amd64",
        ):
            raise ValueError("Image digest/platform mismatch")
        result["image_inspection"] = info
        attempted = True
        call(
            [
                "create",
                "--name",
                name,
                "--label",
                f"sna.run_id={run_id}",
                "--pull=never",
                "--network=none",
                "--entrypoint=/bin/true",
                selected_image,
            ]
        )
        for filename, source in targets.items():
            destination = private / filename
            call(["cp", f"{name}:{source}", str(destination)])
            if (
                destination.is_symlink()
                or not destination.is_file()
                or destination.stat().st_size > 1_000_000
            ):
                raise ValueError("Curation target is not a bounded regular file")
            destination.chmod(0o600)
            digest = sha256(destination)
            result["files"][filename] = {
                "source_path": source,
                "local_path": str(destination.relative_to(ROOT)),
                "bytes": destination.stat().st_size,
                "sha256": digest,
                "source_snapshot_comparison": (
                    "MATCH" if digest == SOURCE_HASHES[filename] else "MISMATCH"
                )
                if filename in SOURCE_HASHES
                else None,
                "data_rights_independently_verified": False,
                "redistribution": "BLOCKED_FOR_RIGHTS",
                "method": "docker cp; container never started",
            }
        ast.parse((private / "eval_script.py").read_text())
        state = json.loads(call(["inspect", "--format", "{{json .State}}", name]))
        if state["Status"] != "created" or state["Running"]:
            raise ValueError("Inspection container unexpectedly started")
        result["container_state"] = state
        result["status"] = "PASS"
    except Exception as exc:
        result.update(status="BLOCKED", failure_reason=str(exc))
    finally:
        if attempted:
            try:
                label = call(
                    ["inspect", "--format", '{{index .Config.Labels "sna.run_id"}}', name]
                ).strip()
                if label != run_id:
                    raise ValueError("Container ownership mismatch")
                call(["rm", name])
                result["cleanup"] = "REMOVED"
            except Exception as exc:
                result.update(status="BLOCKED", cleanup="FAILED", cleanup_error=str(exc))
        with output.open("x") as stream:
            json.dump(result, stream, indent=2, allow_nan=False)
            stream.write("\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--task", choices=["task_95", "task_88", "task_290"], default="task_95")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = inspect(args.private, args.output, args.task)
    print(json.dumps({"status": receipt["status"], "cleanup": receipt["cleanup"]}))
    raise SystemExit(0 if receipt["status"] == "PASS" else 2)

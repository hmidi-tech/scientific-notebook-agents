"""Batch the curator ZIP into the existing D3-Gym creation runner.

Only ``run --execute`` can invoke Docker or a model. The archive is read-only.
No evaluator controls or solver are run by this entry point.
"""

import argparse
import base64
import fcntl
import gzip
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PurePosixPath
from tempfile import mkdtemp
from types import SimpleNamespace
from zipfile import ZipFile

from scripts import zenodo106_creation as previous
from scripts import zenodo_codex_judge as codex_judge
from scripts import zenodo_factory_creation as creation
from scripts import zenodo_task_factory as factory

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "data/raw/2025-d3gym-creation.zip"
RUNS = ROOT / "experiments/runs"
INPUTS = RUNS / "d3_archive_2025_inputs"
OUTPUT = RUNS / "d3_archive_2025_qwen_codex_v1"
CACHE = RUNS / "d3_archive_2025_codex_cache_v1"
TASK_ID = re.compile(r"task_(?:zenodo|noaa)_[a-z0-9_]+")
DATASET = re.compile(r"benchmark/datasets/[A-Za-z0-9_][A-Za-z0-9_.-]{0,95}")
PUBLIC_DATA = {
    "CC0-1.0",
    "CC-BY-4.0",
    "US_GOVERNMENT_PUBLIC_DOMAIN",
    "NOAA_NCEI_DATA_WITH_CITATION",
    "NOAA_CDR_OPEN_DATA",
}
PUBLIC_CODE = {"PROJECT_AUTHORED_REFERENCE", "CC-BY-4.0"}
SHA256 = "7f72a7bfc834bd94a27929f02f83a00426bb127b3945d281aa984d81812b7011"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive_identity(archive=ARCHIVE):
    h = hashlib.sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            h.update(block)
    if h.hexdigest() != SHA256:
        raise ValueError("Curator archive differs from the inspected SHA-256")
    return h.hexdigest()


def _members(z):
    members = {}
    folded = set()
    for info in z.infolist():
        name = info.filename
        path = PurePosixPath(name)
        if (
            name.startswith("/")
            or "\\" in name
            or path.as_posix() != name
            or any(part in (".", "..", "") for part in name.split("/"))
            or info.is_dir()
            or info.flag_bits & 1
            or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)
            or name.casefold() in folded
            or name in members
        ):
            raise ValueError("Unsafe or duplicate archive member")
        folded.add(name.casefold())
        members[name] = info
    return members


def _permission(task_id, provenance, attribution):
    """Apply documented exclusions and explicit public code/data terms.

    License-based admission is an intake policy, not a claim of final scientific
    acceptance or permission for model training/post-training.
    """
    if provenance.get("training_permission_status") == "PENDING_INSTITUTIONAL_PERMISSION":
        return "BLOCKED_INSTITUTIONAL_PERMISSION"
    if provenance.get("acceptance_status") == "FINAL_ACCEPTED":
        if (
            provenance.get("training_permission_status") != "ELIGIBLE_PENDING_REVIEW"
            or not provenance.get("datasets")
            or any(not d.get("data_license") for d in provenance["datasets"])
        ):
            return "BLOCKED_INCOMPLETE_RIGHTS"
        return "ELIGIBLE_DOCUMENTED_LEDGER"
    if (
        provenance.get("acceptance_status") is not None
        or provenance.get("training_permission_status") is not None
    ):
        return "BLOCKED_EXPLICIT_STATUS"
    if not isinstance(attribution, dict) or not attribution.get("terms_url"):
        return "BLOCKED_MISSING_DATA_TERMS"
    if attribution.get("license") not in PUBLIC_DATA:
        return "BLOCKED_DATA_RIGHTS"
    if provenance.get("source_code_notices"):
        return "BLOCKED_CODE_NOTICE_REVIEW"
    if provenance.get("source_code_terms") not in PUBLIC_CODE:
        return "BLOCKED_CODE_RIGHTS"
    if not provenance.get("source_url"):
        return "BLOCKED_SOURCE_PROVENANCE"
    return "ELIGIBLE_PUBLIC_TERMS"


def _member_hash(z, name, decompress=False):
    result = hashlib.sha256()
    with z.open(name) as member:
        stream = gzip.GzipFile(fileobj=member) if decompress else member
        with stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                result.update(block)
    return result.hexdigest()


def inventory(archive=ARCHIVE):
    archive_sha = archive_identity(archive)
    with ZipFile(archive) as z:
        members = _members(z)
        attribution = json.loads(z.read("ATTRIBUTION.json"))
        old = {row["task_id"]: row for row in previous.accepted_queue()["tasks"]}
        by_task = defaultdict(dict)
        for name, info in members.items():
            parts = name.split("/", 2)
            if name in ("README.md", "ATTRIBUTION.json"):
                continue
            if len(parts) != 3 or parts[0] != "matched_tasks" or not TASK_ID.fullmatch(parts[1]):
                raise ValueError("Archive has an unsupported member path")
            by_task[parts[1]][parts[2]] = info
        if not set(old) <= set(by_task) or len(by_task) != 2025:
            raise ValueError("Archive task count or prior 106-task overlap changed")
        if set(attribution) != set(by_task) - {
            t
            for t in by_task
            if "acceptance_status" in json.loads(z.read(f"matched_tasks/{t}/provenance.json"))
        }:
            raise ValueError("Attribution coverage differs from provenance formats")
        rows = []
        for task_id, files in sorted(by_task.items()):
            essential = {"gold_program.py", "task_instruction.txt", "provenance.json"}
            datasets = {n for n in files if n.startswith("benchmark/datasets/")}
            allowed = essential | datasets | {"computation.json", "input_preview.txt"}
            if (
                not essential <= files.keys()
                or not datasets
                or set(files) - allowed
                or any(not DATASET.fullmatch(n) for n in datasets)
                or any(i.file_size <= 0 or i.file_size > 10_000_000 for i in files.values())
            ):
                raise ValueError(f"Unsupported task payload: {task_id}")
            provenance = json.loads(z.read(f"matched_tasks/{task_id}/provenance.json"))
            status = (
                "EXCLUDED_PREVIOUS_106"
                if task_id in old
                else _permission(task_id, provenance, attribution.get(task_id))
            )
            if status.startswith("ELIGIBLE_"):
                if task_id in attribution:
                    if len(datasets) != 1:
                        raise ValueError("Attribution requires one projected dataset")
                    name = next(iter(datasets))
                    expected = attribution[task_id].get("projection_sha256")
                    actual = _member_hash(
                        z, f"matched_tasks/{task_id}/{name}", decompress=name.endswith(".gz")
                    )
                    if actual != expected:
                        raise ValueError(f"Projected dataset differs from attribution: {task_id}")
                else:
                    for dataset in provenance["datasets"]:
                        name = f"benchmark/datasets/{dataset['filename']}"
                        if name not in datasets or _member_hash(
                            z, f"matched_tasks/{task_id}/{name}"
                        ) != dataset.get("sha256"):
                            raise ValueError(f"Ledger dataset differs from provenance: {task_id}")
            payload = sorted(set(files) - {"provenance.json"})
            # The bundled preview and computation configuration stay with the
            # task; this Docker path never sweeps top-level text/JSON as output.
            records = {n: {"bytes": files[n].file_size, "zip_crc32": files[n].CRC} for n in payload}
            rows.append(
                {
                    "task_id": task_id,
                    "status": status,
                    "files": records,
                    "source_bytes": sum(files[n].file_size for n in payload),
                }
            )
        for task_id, item in old.items():
            for name, record in item["files"].items():
                data = z.read(f"matched_tasks/{task_id}/{name}")
                if len(data) != record["bytes"] or digest(data) != record["sha256"]:
                    raise ValueError("Previous 106-task payload differs")
    eligible = [r for r in rows if r["status"].startswith("ELIGIBLE_")]
    return {
        "version": "d3-archive-intake-v1",
        "archive_sha256": archive_sha,
        "counts": dict(Counter(r["status"] for r in rows)),
        "eligible": eligible,
        "total": len(rows),
    }


def selection(index, offset):
    if offset < 0 or offset % 20:
        raise ValueError("Offset must be a nonnegative multiple of 20")
    return index["eligible"][offset : offset + 20]


def run_selection(index, offset, task_id=None):
    selected = selection(index, offset)
    if task_id is None:
        return selected
    matching = [row for row in selected if row["task_id"] == task_id]
    if not matching:
        raise ValueError("Task is not eligible in the selected batch")
    return matching


def prepare(index, offset, archive=ARCHIVE):
    selected = selection(index, offset)
    if not selected:
        raise ValueError("No eligible tasks at this offset")
    path = INPUTS / f"batch_{offset:04d}"
    manifest = {
        "version": index["version"],
        "archive_sha256": index["archive_sha256"],
        "offset": offset,
        "tasks": selected,
    }
    if path.exists():
        if factory.read(path / "manifest.json") != manifest:
            raise ValueError("Existing batch manifest differs")
        expected_ids = {row["task_id"] for row in selected}
        if {p.name for p in (path / "matched_tasks").iterdir()} != expected_ids or {
            p.stem for p in (path / "configs").iterdir()
        } != expected_ids:
            raise ValueError("Existing batch task inventory differs")
        for row in selected:
            config = factory.read(path / "configs" / f"{row['task_id']}.json")
            folder = path / "matched_tasks" / row["task_id"]
            if (
                config["task_id"] != row["task_id"]
                or config["archive_sha256"] != index["archive_sha256"]
                or set(config["files"]) != set(row["files"])
                or {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
                != set(config["files"])
                or any(p.is_symlink() for p in folder.rglob("*"))
            ):
                raise ValueError("Existing batch payload differs")
            factory.batch.checked_payload(config, folder)
        return path
    INPUTS.mkdir(parents=True, exist_ok=True)
    staged = Path(mkdtemp(dir=INPUTS, prefix=f".batch_{offset:04d}-"))
    with ZipFile(archive) as z:
        for row in selected:
            task_id = row["task_id"]
            folder = staged / "matched_tasks" / task_id
            files = {}
            for name, record in row["files"].items():
                data = z.read(f"matched_tasks/{task_id}/{name}")
                if len(data) != record["bytes"]:
                    raise ValueError("Archive member size changed")
                target = folder / name
                factory.save_blob(target, data)
                files[name] = {"bytes": len(data), "sha256": digest(data)}
            config = {"task_id": task_id, "files": files, "archive_sha256": index["archive_sha256"]}
            factory.batch.checked_payload(config, folder)
            factory.atomic_json(staged / "configs" / f"{task_id}.json", config)
    factory.atomic_json(staged / "manifest.json", manifest)
    staged.rename(path)
    return path


CONTAINER_RUNNER = """
import base64, hashlib, json, pathlib, subprocess, sys
p = subprocess.run([sys.executable, '-I', 'gold_program.py'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                   timeout=int(sys.argv[1]), check=True)
root = pathlib.Path('pred_results')
files = sorted(x for x in root.rglob('*') if x.is_file())
if not files or len(files) > 20 or any(x.is_symlink() for x in root.rglob('*')):
    raise ValueError('Invalid reference output inventory')
out = {}
for path in files:
    rel = path.relative_to(root).as_posix()
    if '..' in pathlib.PurePosixPath(rel).parts or not rel.endswith(('.json','.csv','.txt')):
        raise ValueError('Unsupported reference output path')
    data = path.read_bytes()
    if not data or len(data) > 1048576:
        raise ValueError('Reference output size invalid')
    out[rel] = base64.b64encode(data).decode('ascii')
if sum(len(x) for x in out.values()) > 2800000:
    raise ValueError('Reference outputs exceed transfer limit')
print(json.dumps({'outputs':out, 'sha256':{k:hashlib.sha256(base64.b64decode(v)).hexdigest()
                                            for k,v in out.items()}}))
"""


def _docker_command(task, seconds):
    image = reference_image()
    return [
        "docker",
        "run",
        "--rm",
        "--pull=never",
        "--platform=linux/amd64",
        "--network=none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        f"{os.getuid()}:{os.getgid()}",
        "--pids-limit=32",
        "--cpus=1",
        "--memory=512m",
        "--mount",
        f"type=bind,src={task},dst=/task,readonly",
        "--tmpfs",
        "/task/pred_results:rw,noexec,nosuid,nodev,size=4m,mode=1777",
        "--workdir",
        "/task",
        "--entrypoint=python",
        image,
        "-I",
        "-c",
        CONTAINER_RUNNER,
        str(seconds),
    ]


def reference_image():
    """Resolve the pinned image, including Docker's local image-ID fallback."""
    pinned = factory.batch.IMAGE
    image_id = "sha256:" + pinned.rsplit("sha256:", 1)[1]
    errors = []
    for candidate in (pinned, image_id):
        result = subprocess.run(
            ["docker", "image", "inspect", candidate],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if result.returncode:
            errors.append(result.stderr.strip())
            continue
        details = json.loads(result.stdout)[0]
        if (
            pinned not in details.get("RepoDigests", [])
            or details.get("Os") != "linux"
            or details.get("Architecture") != "amd64"
        ):
            raise ValueError("Local Docker image does not match the pinned linux/amd64 image")
        if candidate == image_id and details.get("Id") != image_id:
            raise ValueError("Local Docker image ID does not match the pinned digest")
        return candidate
    raise ValueError(
        "Pinned Docker image cannot be resolved: "
        + (errors[-1] if errors else "Docker inspect failed")
    )


def execute_reference(config, source, target, seconds):
    """Run the reference twice in Docker; report repeatability, not oracle truth."""
    task_id = config["task_id"]
    stage = factory.batch.copy_candidate(config, source, target / "reference_input")
    (stage / "pred_results").mkdir()
    runs = []
    previous_outputs = None
    for _ in range(2):
        result = subprocess.run(
            _docker_command(stage, seconds), capture_output=True, timeout=seconds + 20, check=False
        )
        if result.returncode:
            raise ValueError(f"Docker reference exited {result.returncode}")
        response = json.loads(result.stdout)
        outputs = {n: base64.b64decode(v, validate=True) for n, v in response["outputs"].items()}
        if (
            not outputs
            or any(digest(v) != response["sha256"].get(n) for n, v in outputs.items())
            or sum(map(len, outputs.values())) > 2_000_000
        ):
            raise ValueError("Invalid Docker reference output receipt")
        hashes = {n: digest(v) for n, v in sorted(outputs.items())}
        runs.append(hashes)
        if previous_outputs is not None and outputs != previous_outputs:
            raise ValueError("Docker reference outputs differ between runs")
        previous_outputs = outputs
    task = factory.batch.copy_candidate(config, source, target / "step2_executed")
    paths = sorted(n for n in config["files"] if n.startswith("benchmark/datasets/"))
    (task / "dataset_folder_tree.txt").write_text("\n".join(paths) + "\n")
    for name, data in outputs.items():
        for directory in ("pred_results", "benchmark/eval_programs/gold_results"):
            factory.save_blob(task / directory / name, data)
    receipt = {
        "task_id": task_id,
        "status": "REFERENCE_EXECUTED_DETERMINISTIC",
        "oracle_status": "NOT_AVAILABLE",
        "image": factory.batch.IMAGE,
        "output_sha256": runs[0],
        "runs": 2,
    }
    factory.atomic_json(target / "reference-receipt.json", receipt)
    verify_reference(config, target)
    return {"reference_status": receipt["status"], "oracle_status": "NOT_AVAILABLE"}


def verify_reference(config, directory):
    """Recheck the frozen Docker handoff before resuming later stages."""
    directory = Path(directory)
    receipt = factory.read(directory / "reference-receipt.json")
    if (
        receipt.get("task_id") != config["task_id"]
        or receipt.get("status") != "REFERENCE_EXECUTED_DETERMINISTIC"
        or receipt.get("oracle_status") != "NOT_AVAILABLE"
        or receipt.get("image") != factory.batch.IMAGE
        or receipt.get("runs") != 2
        or not isinstance(receipt.get("output_sha256"), dict)
        or not receipt["output_sha256"]
    ):
        raise ValueError("Reference receipt differs from the frozen handoff")
    task = directory / "step2_executed" / config["task_id"]
    factory.batch.checked_payload(config, task)
    expected = receipt["output_sha256"]
    for folder in (task / "pred_results", task / "benchmark/eval_programs/gold_results"):
        actual = {
            p.relative_to(folder).as_posix(): digest(p.read_bytes())
            for p in folder.rglob("*")
            if p.is_file() and not p.is_symlink()
        }
        if actual != expected or any(p.is_symlink() for p in folder.rglob("*")):
            raise ValueError("Reference outputs differ from the Docker receipt")


def run(index, offset, args):
    selected = run_selection(index, offset, getattr(args, "task", None))
    if not selected:
        raise ValueError("No eligible tasks at this offset")
    if not args.execute:
        print(
            json.dumps(
                {
                    "status": "NOT_RUN",
                    "offset": offset,
                    "task_count": len(selected),
                    "maximum_model_calls": 4 * len(selected),
                }
            )
        )
        return
    if not args.external_inference_authorized:
        raise ValueError("Live run requires explicit external inference authorization")
    if not 1 <= args.inference_budget <= 8000 or not 1 <= args.judge_budget <= 2000:
        raise ValueError("Live run needs bounded cumulative model and Judge budgets")
    workflow = args.workflow.resolve()
    creation.revision(workflow)
    creation.strict_judge_patch(workflow)
    codex_judge.preflight(ROOT)
    if shutil.which("claude") is None:
        raise ValueError("Qwen CLI transport is unavailable")
    reference_image()
    prepared = prepare(index, offset, args.archive)
    output = args.output.resolve()
    if RUNS.resolve() not in output.parents or output in (INPUTS, CACHE):
        raise ValueError("Output must be a distinct directory beneath experiments/runs")
    condition = {
        "mode": "closed",
        "model": "gpt-6-sol",
        "provider": "codex_cli_chatgpt",
        "endpoint_id": "codex-cli-chatgpt",
        "prompt_version": "d3-original",
        "prompt_sha256": digest(creation.original_judge_prompt(workflow).encode()),
        "cli_version": "0.155.1",
    }
    identity = {
        "version": index["version"],
        "archive_sha256": index["archive_sha256"],
        "model": "qwen3.7-plus",
        "judge_condition": condition,
    }
    identity_path = output / "run-identity.json"
    if output.exists() and any(output.iterdir()) and not identity_path.is_file():
        raise ValueError("Existing nonempty output has no matching run identity")
    output.mkdir(parents=True, exist_ok=True)
    if identity_path.exists() and factory.read(identity_path) != identity:
        raise ValueError("Creation run identity changed")
    if not identity_path.exists():
        factory.atomic_json(identity_path, identity)
    configs = {
        row["task_id"]: factory.read(prepared / "configs" / f"{row['task_id']}.json")
        for row in selected
    }
    settings = SimpleNamespace(
        backend="claude_cli",
        model="qwen3.7-plus",
        workflow=workflow,
        judge_mode="closed",
        judge_model="gpt-6-sol",
        judge_provider="codex_cli_chatgpt",
        judge_condition=condition,
        judge_inference_budget=args.judge_budget,
        closed_cache=CACHE,
        reference_baseline=None,
        execute_models=True,
        creation_only=True,
        reviewed_evaluators=None,
        retry_failed=args.retry_failed,
        inference_budget=args.inference_budget,
        execution_seconds=args.execution_seconds,
        model_timeout=args.model_timeout,
        prepared_inputs=prepared,
        archive_intake=True,
        intake_configs=configs,
    )
    with ThreadPoolExecutor(max_workers=args.workers) as workers:
        pending = [
            (row, workers.submit(creation.create_task, ROOT, output, row["task_id"], settings))
            for row in selected
        ]
        try:
            for row, future in pending:
                try:
                    state = future.result()
                    print(
                        json.dumps(
                            {
                                "task_id": row["task_id"],
                                **{name: state[name]["state"] for name in creation.STAGES},
                            }
                        )
                    )
                except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
                    print(
                        json.dumps(
                            {
                                "task_id": row["task_id"],
                                "state": "BLOCKED",
                                "reason": type(exc).__name__,
                            }
                        )
                    )
        except KeyboardInterrupt:
            for _, future in pending:
                future.cancel()
            raise


def report(index, output):
    states = {stage: Counter() for stage in creation.STAGES}
    for row in index["eligible"]:
        record = output / row["task_id"] / "creation-state.json"
        task = factory.read(record) if record.is_file() else {}
        for stage in creation.STAGES:
            states[stage][task.get(stage, {}).get("state", "NOT_RUN")] += 1
    return {
        "eligible": len(index["eligible"]),
        "stages": {stage: dict(counts) for stage, counts in states.items()},
        "output": str(output),
    }


def reconcile(index, offset, output):
    """Record already completed interrupted evaluators without model calls."""
    prepared = INPUTS / f"batch_{offset:04d}"
    if not prepared.is_dir():
        raise ValueError("Selected batch has not been prepared")
    counts = Counter()
    for row in selection(index, offset):
        task_id = row["task_id"]
        task = output / task_id
        record = task / "creation-state.json"
        if not record.is_file():
            counts["NOT_RUN"] += 1
            continue
        with (task / ".creation.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            state = factory.read(record)
            previous = state["evaluator"]
            if previous["state"] != "STARTED":
                counts[previous["state"]] += 1
                continue
            if any(state[stage]["state"] != "PASS" for stage in ("filter", "reference", "judge")):
                counts["UNRESOLVED"] += 1
                continue
            config = factory.read(prepared / "configs" / f"{task_id}.json")
            if (
                state["candidate_sha256"] != factory.recipe_key(config)
                or state["task_id"] != task_id
                or factory.batch.verify_filtered(
                    config, Path(state["filter"]["directory"]) / "step1_filtered"
                )
                != state["filter"]["verdict_sha256"]
            ):
                raise ValueError("Interrupted task input or Filter receipt changed")
            verify_reference(config, state["reference"]["directory"])
            verdict = (
                Path(state["judge"]["directory"])
                / "step3_validated"
                / "logs"
                / f"{task_id}_judge.json"
            )
            if state["judge"]["input_sha256"] != creation.judge_input_fingerprint(
                state["reference"]["directory"], task_id
            ) or state["judge"]["verdict_sha256"] != factory.batch.sha(verdict.read_bytes()):
                raise ValueError("Interrupted task Judge receipt changed")
            recovered = creation.completed_interrupted_evaluator(
                Path(previous["directory"]), task_id
            )
            if recovered is None:
                counts["UNRESOLVED"] += 1
                continue
            state.setdefault("attempt_history", {}).setdefault("evaluator", []).append(
                previous.copy()
            )
            previous.update(
                state="PASS", **recovered, judge_verdict_sha256=state["judge"]["verdict_sha256"]
            )
            factory.atomic_json(record, state)
            counts["RECONCILED"] += 1
    return dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "prepare", "run", "report", "reconcile"))
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--task", help="Run only this eligible task in the selected batch")
    parser.add_argument("--workflow", type=Path, default=ROOT / "external/D3-Gym-creation/workflow")
    parser.add_argument(
        "--archive",
        type=Path,
        default=ARCHIVE,
        help="Path to the immutable curator ZIP (default: data/raw/2025-d3gym-creation.zip)",
    )
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--inference-budget", type=int, default=0)
    parser.add_argument("--judge-budget", type=int, default=0)
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1)
    parser.add_argument("--model-timeout", type=int, choices=range(31, 241), default=120)
    parser.add_argument("--execution-seconds", type=int, choices=range(1, 61), default=40)
    parser.add_argument("--retry-failed", action="store_true")
    parser.add_argument("--external-inference-authorized", action="store_true")
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if args.task and args.action != "run":
        parser.error("--task is only valid with run")
    index = inventory(args.archive.resolve())
    if args.action == "check":
        print(
            json.dumps(
                {
                    "total": index["total"],
                    "counts": index["counts"],
                    "eligible": len(index["eligible"]),
                    "archive_sha256": index["archive_sha256"],
                }
            )
        )
    elif args.action == "prepare":
        print(prepare(index, args.offset, args.archive.resolve()))
    elif args.action == "report":
        print(json.dumps(report(index, args.output.resolve())))
    elif args.action == "reconcile":
        print(json.dumps(reconcile(index, args.offset, args.output.resolve())))
    else:
        run(index, args.offset, args)


if __name__ == "__main__":
    main()

"""Compare trusted native run_and_eval with frozen eval; never run agent code."""

import argparse
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from task95_controls import digest, write_receipt  # noqa: E402

from scientific_notebook_agents.agents.process import run_streamed  # noqa: E402
from scientific_notebook_agents.d3.evaluator import (  # noqa: E402
    TASK95_IMAGE,
    parse_task95_verdict,
)
from scientific_notebook_agents.safety import project_output  # noqa: E402


def compare(native_path, private, output):
    native = json.loads(native_path.read_text())
    positive = next(c for c in native["controls"] if c["control_id"] == "correct_3dp")
    if positive["native"]["evaluation_pass"] is not True:
        raise ValueError("Successful separated positive control required")
    reference = ROOT / "scripts/task95_reference.py"
    if digest(reference) != native["source_hashes"][str(reference.relative_to(ROOT))]:
        raise ValueError("Reference changed since freezing")
    private, output = project_output(private), project_output(output)
    if not private.is_relative_to(ROOT / ".local") or output.exists():
        raise ValueError("Fresh private workspace and receipt required")
    private.mkdir(parents=True, exist_ok=False, mode=0o700)
    wrapper = private / "solution.py"
    wrapper.write_text(
        "import hashlib, json, platform, runpy\n"
        "from pathlib import Path\n"
        "import numpy\n"
        'runpy.run_path("/reviewed/reference.py", run_name="__main__")\n'
        'print("TRUSTED_REFERENCE: " + json.dumps({"python": platform.python_version(), '
        '"numpy": numpy.__version__, "sha256": hashlib.sha256('
        'Path("pred_results/SavePDBtran_pred.pdb").read_bytes()).hexdigest()}))\n'
    )
    wrapper.chmod(0o444)
    run_id = uuid.uuid4().hex
    name = "sna-compat-" + run_id
    result = {
        "schema_version": 1,
        "created_utc": datetime.now(UTC).isoformat(),
        "evidence_type": "TESTED_REAL",
        "execution_role": "TRUSTED_REFERENCE",
        "image": TASK95_IMAGE,
        "agent_run": "NOT_RUN",
        "commands": [],
        "separated_receipt": str(native_path.relative_to(ROOT)),
        "separated_sha256": digest(native_path),
        "reference_sha256": digest(reference),
        "wrapper_sha256": digest(wrapper),
        "script_sha256": digest(Path(__file__)),
        "status": "NOT_RUN",
        "cleanup": "NOT_RUN",
    }

    def call(args, timeout=15):
        row = {"argv": ["docker", *args], "start_utc": datetime.now(UTC).isoformat()}
        result["commands"].append(row)
        start = time.monotonic()
        try:
            response = run_streamed(row["argv"], cwd=ROOT, timeout=timeout)
            row.update(
                returncode=response.returncode, stdout=response.stdout, stderr=response.stderr
            )
            return response.stdout
        except Exception as exc:
            row["error"] = str(exc)
            raise
        finally:
            row["seconds"] = time.monotonic() - start

    attempted = False
    try:
        info = json.loads(
            call(["image", "inspect", "--format", "{{json .RepoDigests}}", TASK95_IMAGE])
        )
        if TASK95_IMAGE not in info:
            raise ValueError("Image mismatch")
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
                "--read-only",
                "--user=65534:65534",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--cpus=1",
                "--memory=2g",
                "--memory-swap=2g",
                "--pids-limit=128",
                "--no-healthcheck",
                "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                "--tmpfs=/task/pred_results:rw,noexec,nosuid,size=1m,mode=1777",
                "--log-driver=local",
                "--log-opt=max-size=1m",
                "--log-opt=max-file=1",
                "--log-opt=compress=false",
                "--mount",
                f"type=bind,src={reference},dst=/reviewed/reference.py,readonly",
                "--mount",
                f"type=bind,src={wrapper},dst=/task/solution.py,readonly",
                TASK95_IMAGE,
                "run_and_eval",
            ]
        )
        call(["start", name])
        exit_text = call(["wait", name], timeout=30).strip()
        state = json.loads(call(["inspect", "--format", "{{json .State}}", name]))
        result["container_state"] = state
        logs = call(["logs", name])
        result["logs"] = logs
        if exit_text != "0" or state["ExitCode"] != 0 or state["Running"] or state["OOMKilled"]:
            raise ValueError("Native trusted reference execution failed")
        lines = [
            line.removeprefix("TRUSTED_REFERENCE: ")
            for line in logs.splitlines()
            if line.startswith("TRUSTED_REFERENCE: ")
        ]
        if len(lines) != 1:
            raise ValueError("Ambiguous reference hash/version record")
        runtime = json.loads(lines[0])
        verdict = parse_task95_verdict(
            "=== Running evaluation ===\n" + logs.split("=== Running evaluation ===\n", 1)[1]
        )
        expected_hash = positive["submission"]["prediction_hashes_sha256"]["SavePDBtran_pred.pdb"]
        result.update(
            runtime=runtime,
            native_verdict=verdict,
            output_hash_matches_frozen=runtime["sha256"] == expected_hash,
            verdict_matches_separated=verdict["passed"] == positive["native"]["evaluation_pass"],
        )
        result["status"] = (
            "PASS"
            if result["output_hash_matches_frozen"] and result["verdict_matches_separated"]
            else "FAILED"
        )
    except Exception as exc:
        result.update(status="FAILED_EXPERIMENT", failure_reason=str(exc))
    finally:
        if attempted:
            try:
                owner = call(
                    ["inspect", "--format", '{{index .Config.Labels "sna.run_id"}}', name]
                ).strip()
                if owner != run_id:
                    raise ValueError("Ownership mismatch")
                call(["rm", "--force", name])
                result["cleanup"] = "REMOVED"
            except Exception as exc:
                result.update(status="BLOCKED", cleanup="FAILED", cleanup_error=str(exc))
        write_receipt(output, result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--private", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    receipt = compare(project_output(args.input), args.private, args.output)
    print(
        json.dumps(
            {
                k: receipt.get(k)
                for k in ["status", "cleanup", "runtime", "native_verdict", "failure_reason"]
            }
        )
    )
    raise SystemExit(0 if receipt["status"] == "PASS" else 2)

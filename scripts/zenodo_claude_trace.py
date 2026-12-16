#!/usr/bin/env python3
"""Forward a D3-Gym Claude CLI call and retain its unparsed stdout privately.

This is invoked only through the creation runner's per-stage PATH. It neither
stores prompts nor changes the response passed back to the pinned workflow.
"""

import fcntl
import json
import os
import subprocess
import sys
from pathlib import Path


def main():
    trace = Path(os.environ["ZENODO_CLAUDE_TRACE"])
    trace.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (trace / ".calls.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        started = sorted(trace.glob("call-*.started"))
        if len(started) >= int(os.environ["ZENODO_CLAUDE_CALL_LIMIT"]):
            print("Claude call ceiling exceeded for this stage", file=sys.stderr)
            return 75
        number = len(started) + 1
        prefix = trace / f"call-{number:02d}"
        prefix.with_suffix(".started").write_text("STARTED\n", encoding="utf-8")
    real_cli = os.environ["ZENODO_REAL_CLAUDE"]
    if Path(real_cli).resolve() == Path(sys.argv[0]).resolve():
        raise ValueError("Claude trace shim cannot call itself")
    result = subprocess.run(
        [real_cli, *sys.argv[1:]],
        input=sys.stdin.buffer.read(),
        capture_output=True,
        check=False,
    )
    prefix.with_suffix(".stdout").write_bytes(result.stdout)
    prefix.with_suffix(".json").write_text(
        json.dumps(
            {
                "exit_code": result.returncode,
                "stdout_bytes": len(result.stdout),
                "stderr_bytes": len(result.stderr),
            }
        )
        + "\n",
        encoding="utf-8",
    )
    sys.stdout.buffer.write(result.stdout)
    sys.stderr.buffer.write(result.stderr)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())

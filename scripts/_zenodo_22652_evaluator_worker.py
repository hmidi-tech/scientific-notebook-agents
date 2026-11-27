"""Trusted entry point for one private Zenodo evaluator control inside Docker."""

import importlib.util
import json
import os
from pathlib import Path


def main() -> None:
    status = dict(
        line.split(":", 1)
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines()
        if ":" in line
    )
    if (
        not os.getuid()
        or not os.getgid()
        or status["NoNewPrivs"].strip() != "1"
        or status["Seccomp"].strip() != "2"
        or any(int(status[key], 16) for key in ("CapEff", "CapPrm", "CapBnd", "CapInh", "CapAmb"))
    ):
        raise RuntimeError("Evaluator process isolation was not enforced")
    spec = importlib.util.spec_from_file_location("candidate_evaluator", "/task/eval_script.py")
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load the candidate evaluator")
    evaluator = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(evaluator)
    result = evaluator.eval()
    if (
        type(result) is not tuple
        or len(result) != 2
        or type(result[0]) is not bool
        or type(result[1]) is not str
        or not result[1].strip()
        or len(result[1].encode("utf-8")) > 2048
    ):
        raise ValueError("Expected eval() to return an actual boolean and a bounded text reason")
    print(json.dumps({"valid": result[0], "reason": result[1]}))


if __name__ == "__main__":
    main()

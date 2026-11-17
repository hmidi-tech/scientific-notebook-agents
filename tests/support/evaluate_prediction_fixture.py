"""Trusted SYNTHETIC evaluator executable, never present in solver inputs."""

import json
import sys
from pathlib import Path

from scientific_notebook_agents.evaluation.numeric import compare_numeric

predicted = json.loads((Path(sys.argv[1]) / "summary.json").read_text(encoding="utf-8"))
reference = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
passed = set(predicted) == set(reference) and all(
    compare_numeric(predicted[key], value).passed for key, value in reference.items()
)
print(json.dumps({"passed": passed, "reason": "SYNTHETIC independent evaluation"}))

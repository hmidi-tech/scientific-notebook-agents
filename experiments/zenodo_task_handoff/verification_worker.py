"""Validate trusted generated programs and negative controls inside Docker."""

import base64
import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CONTROL_RUNNER = """
import contextlib
import io
import json
import runpy
import sys

verdicts = {}
for name, argument in json.loads(sys.argv[1]).items():
    sys.argv = ["eval_script.py"] if argument is None else ["eval_script.py", argument]
    stream = io.StringIO()
    with contextlib.redirect_stdout(stream):
        runpy.run_path("eval_script.py", run_name="__main__")
    verdicts[name] = json.loads(stream.getvalue())["valid"]
print(json.dumps(verdicts))
"""


def recover(inputs):
    if "cases" in inputs:
        results = {}
        for task_id, case in inputs["cases"].items():
            with tempfile.TemporaryDirectory(dir="/tmp") as scratch:
                try:
                    results[task_id] = verify(case, Path(scratch), bundle_controls=True)
                except (OSError, subprocess.SubprocessError, ValueError) as error:
                    results[task_id] = {"status": "VERIFICATION_ERROR",
                                        "reason": type(error).__name__}
        return {"status": "BATCH_CHECKED", "results": results}
    root = Path("/tmp/task")
    root.mkdir()
    return verify(inputs, root)


def verify(inputs, root, *, bundle_controls=False):
    for name, content in inputs["curator_files"].items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            target.write_bytes(base64.b64decode(content["base64"], validate=True))
        else:
            target.write_text(content, encoding="utf-8")

    subprocess.run([sys.executable, "-B", "gold_program.py"], cwd=root, check=True, timeout=10)
    expected = inputs["oracle"]
    actual = json.loads((root / "pred_results/result.json").read_text())
    if not expected or any(not row for row in expected):
        raise ValueError("Empty oracle")
    mutated = copy.deepcopy(expected)
    first_key = next(iter(mutated[0]))
    first_value = mutated[0][first_key]
    mutated[0][first_key] = not first_value if isinstance(first_value, bool) else False
    wrong_number = copy.deepcopy(expected)
    number_row, number_key = next(
        ((i, key) for i, row in enumerate(expected) for key, value in row.items()
         if type(value) is float),
        (0, first_key),
    )
    number = wrong_number[number_row][number_key]
    if type(number) in (int, float):
        wrong_number[number_row][number_key] = number + max(1, round(abs(number)))
    duplicate = json.dumps(expected).replace(
        json.dumps(first_key) + ": ",
        json.dumps(first_key) + ": null, " + json.dumps(first_key) + ": ",
        1,
    )
    nonfinite = copy.deepcopy(expected)
    nonfinite[0][first_key] = float("nan")
    controls = {
        "independent_oracle": (json.dumps(expected), True),
        "incorrect_value": (json.dumps(mutated), False),
        "missing_row": (json.dumps(expected[1:]), False),
        "extra_row": (json.dumps([*expected, expected[0]]), False),
        "invalid_json": ("[", False),
        "nonfinite_json": (json.dumps(nonfinite), False),
        "duplicate_key": (duplicate, False),
        "missing_file": (None, False),
    }
    if type(number) in (int, float):
        controls["incorrect_number"] = (json.dumps(wrong_number), False)
    if len(expected) > 1:
        controls["out_of_order"] = (json.dumps(list(reversed(expected))), False)
    paths = {}
    expected_verdicts = {}
    for name, (content, required) in controls.items():
        path = root / "controls" / f"{name}.json"
        if content is not None:
            path.parent.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8")
        paths[name] = str(path)
        expected_verdicts[name] = required
    paths["generated_reference"] = None
    expected_verdicts["generated_reference"] = True
    command = [sys.executable, "-B"]
    options = {"cwd": root, "capture_output": True, "text": True, "check": True, "timeout": 8}
    if bundle_controls:
        result = subprocess.run([*command, "-c", CONTROL_RUNNER, json.dumps(paths)], **options)
        verdicts = json.loads(result.stdout)
    else:
        verdicts = {}
        for name, path in paths.items():
            args = [] if path is None else [path]
            result = subprocess.run([*command, "eval_script.py", *args], **options)
            verdicts[name] = json.loads(result.stdout)["valid"]
    results = {name: verdicts[name] is required for name, required in expected_verdicts.items()}
    return {"status": "CHECKED", "reference": actual, "controls": results}

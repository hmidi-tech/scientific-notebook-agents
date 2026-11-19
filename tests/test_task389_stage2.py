import json
import subprocess
import sys

import pytest

from scripts import run_track_a2_task389_stage2 as stage2


@pytest.mark.parametrize("valid_output", [True, False], ids=["matching", "wrong-statistic"])
def test_stage2_checks_before_publishing_reference(tmp_path, monkeypatch, valid_output):
    run = tmp_path / "SYNTHETIC_run"
    source = run / "step1_filtered/task_389"
    header = "," + ",".join(stage2.EXPECTED) + "\n"
    inputs = {
        "gold_program.py": "# SYNTHETIC fixture. Never executed.\n",
        "task_instruction.txt": "SYNTHETIC fixture\n",
        stage2.PREVIEW: header,
        stage2.DATA.as_posix(): header + "1,2,4,6,8\n" * 150,
    }
    for relative, text in inputs.items():
        path = source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    hashes = {relative: stage2.digest(source / relative) for relative in inputs}
    monkeypatch.setattr(stage2, "REVIEWED_HASHES", hashes)
    monkeypatch.setattr(sys, "argv", ["stage2", "--run-dir", str(run), "--execute"])
    image_id = "sha256:" + "a" * 64
    prediction = header + "".join(f"{name},2,4,6,8\n" for name in stage2.LABELS[:4])
    prediction += f"var,0,0,0,{0 if valid_output else 1}\nstd,0,0,0,0\n"

    def fake_docker(command, **_kwargs):
        if command[:3] == ["docker", "image", "inspect"]:
            return subprocess.CompletedProcess(command, 0, image_id + "\n", "")
        assert command[:2] == ["docker", "run"]
        assert command[-2:] == [image_id, "gold_program.py"]
        assert command[command.index("--network") + 1] == "none"
        path = run / "step2_isolated_work/task_389" / stage2.OUTPUT
        path.write_text(prediction, encoding="utf-8")
        return subprocess.CompletedProcess(command, 0, "SYNTHETIC Docker output\n", "")

    monkeypatch.setattr(stage2.subprocess, "run", fake_docker)
    if valid_output:
        stage2.main()
    else:
        with pytest.raises(RuntimeError, match="differs from independent calculation"):
            stage2.main()

    receipt_path = run / "step2_isolated_work/logs/execution_summary.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["image_id"] == image_id
    assert receipt["source_sha256"] == hashes
    dest = run / "step2_executed/task_389"
    if valid_output:
        assert receipt["status"] == "SUCCESS"
        for directory in ("pred_results", "gold_results", "benchmark/eval_programs/gold_results"):
            path = dest / directory / stage2.OUTPUT.name
            assert stage2.digest(path) == receipt["gold_output_sha256"]
    else:
        assert receipt["status"] == "FAILED"
        assert not dest.exists()

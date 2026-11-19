import shutil
import subprocess

from scientific_notebook_agents.safety import PROJECT_ROOT


def test_sensitive_and_generated_paths_remain_ignored():
    paths = [
        "data/raw/file.csv",
        "data/processed/file.csv",
        ".env",
        ".env.production",
        ".aws/credentials",
        ".secrets/token.json",
        ".venv/bin/python",
        "envs/ml26-p2/python",
        ".conda/cache/file",
        "__pycache__/module.pyc",
        ".local/d3-lifecycle/receipt.json",
        "external/D3-Gym/README.md",
        "experiments/runs/evaluation.json",
        "experiments/task_95/solver/benchmark/datasets/input.pdb",
        "experiments/task_95/solver/task_instruction.txt",
        "experiments/task_290/solver/input_preview.txt",
        "experiments/task_290/solver/pred_results/prediction.csv",
        "db.sqlite-wal",
    ]
    git = shutil.which("git")
    assert git is not None
    result = subprocess.run(
        [git, "check-ignore", "--no-index", "--stdin"],
        input="\n".join(paths) + "\n",
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0
    assert set(result.stdout.splitlines()) == set(paths)

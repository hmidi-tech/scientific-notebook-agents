"""Exercise the tracked D3-Gym adapter and pinned workflow with a SYNTHETIC CLI."""

import ast
import io
import json
import os
import runpy
import subprocess
import sys
import tarfile
import time
from pathlib import Path

import pytest

from scientific_notebook_agents.safety import PROJECT_ROOT

ENGINE_PATH = "workflow/engine/codex_cli_engine.py"
PATCH = PROJECT_ROOT / "patches/d3_gym/codex_cli_workflow.patch"
D3_PIN = "5c981359b0e1cde597e7f1142bb8ddc7ea0c3cdb"


@pytest.fixture
def engine(tmp_path, monkeypatch):
    subprocess.run(
        ["git", "apply", f"--include={ENGINE_PATH}", str(PATCH)],
        cwd=tmp_path,
        env={**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)},
        check=True,
    )
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    for variable in ("CODEX_CLI_EXECUTABLE", "CODEX_CLI_ALLOW_PERSISTENT_SESSIONS", "CODEX_HOME"):
        monkeypatch.delenv(variable, raising=False)
    return runpy.run_path(str(tmp_path / ENGINE_PATH))["CodexCliEngine"]


def make_cli(path):
    path.write_text(
        f"#!{sys.executable}\n"
        """\
import os
import sys
import time
from pathlib import Path

argv = sys.argv[1:]
legacy = Path(sys.argv[0]).name == "codex-legacy"
assert ("--ephemeral" not in argv) == legacy
if legacy:
    home = Path(os.environ["CODEX_HOME"])
    assert home == home.resolve() and (home / "config.toml").is_file()
assert argv[0] == "exec" and argv[-1] == "-"
assert argv[argv.index("--sandbox") + 1] == "workspace-write"
assert Path.cwd().name == "candidate"
assert sys.stdin.read() == "user:\\nSYNTHETIC prompt"
assert "SYNTHETIC prompt" not in argv
sys.stdout.write("SYNTHETIC stdout noise")
sys.stderr.write("SYNTHETIC secret-shaped diagnostic")
mode = os.environ.get("SYNTHETIC_CODEX_RESULT", "ok")
final = Path(argv[argv.index("--output-last-message") + 1])
assert final.is_absolute() and final.parent.parent == Path.cwd().parent
if mode == "exit":
    sys.exit(7)
if mode == "timeout":
    time.sleep(5)
if mode == "empty":
    final.write_text("  ", encoding="utf-8")
if mode == "invalid_encoding":
    final.write_bytes(bytes([255]))
if mode == "ok":
    final.write_text(" SYNTHETIC final response\\n", encoding="utf-8")
""",
        encoding="utf-8",
    )
    path.chmod(0o700)


def respond(engine, tmp_path, timeout=5):
    candidate = tmp_path / "candidate"
    candidate.mkdir()
    return engine().respond(
        [{"role": "user", "content": [{"type": "text", "text": "SYNTHETIC prompt"}]}],
        sandbox="workspace-write",
        cwd=candidate,
        timeout=timeout,
    )


@pytest.mark.parametrize("legacy", [False, True], ids=["path", "explicit-legacy"])
def test_final_message_and_executable_selection(engine, tmp_path, monkeypatch, legacy):
    executable = tmp_path / ("codex-legacy" if legacy else "codex")
    make_cli(executable)
    if legacy:
        home = tmp_path / "experimental-home"
        home.mkdir()
        (home / "config.toml").touch()
        home_alias = tmp_path / "experimental-home-alias"
        home_alias.symlink_to(home, target_is_directory=True)
        executable_alias = tmp_path / "launcher-alias"
        executable_alias.symlink_to(executable)
        monkeypatch.setenv("CODEX_HOME", str(home_alias))
        monkeypatch.setenv("CODEX_CLI_EXECUTABLE", str(executable_alias))
        monkeypatch.setenv("CODEX_CLI_ALLOW_PERSISTENT_SESSIONS", "1")
    assert respond(engine, tmp_path) == ("SYNTHETIC final response", None, None, None)
    assert not list(tmp_path.glob(".d3-codex-*"))


def test_explicit_cli_requires_config_and_never_falls_back(engine, tmp_path, monkeypatch):
    make_cli(tmp_path / "codex")
    for override in ("", "codex"):
        monkeypatch.setenv("CODEX_CLI_EXECUTABLE", override)
        with pytest.raises(ValueError, match="must be an absolute path"):
            engine().respond("SYNTHETIC")
    monkeypatch.setenv("CODEX_CLI_EXECUTABLE", str(tmp_path / "unavailable"))
    with pytest.raises(ValueError, match="requires CODEX_HOME"):
        engine().respond("SYNTHETIC")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    with pytest.raises(ValueError, match="requires CODEX_HOME"):
        engine().respond("SYNTHETIC")
    (tmp_path / "config.toml").touch()
    with pytest.raises(FileNotFoundError, match="executable is unavailable"):
        engine().respond("SYNTHETIC")


@pytest.mark.parametrize("alias", ["direct", "directory-symlink", "config-symlink"])
def test_persistent_cli_cannot_use_regular_home(engine, tmp_path, monkeypatch, alias):
    home = tmp_path / "SYNTHETIC-home"
    regular = home / ".codex"
    regular.mkdir(parents=True)
    (regular / "config.toml").touch()
    selected = tmp_path / "SYNTHETIC-selected"
    if alias == "directory-symlink":
        selected.symlink_to(regular, target_is_directory=True)
    elif alias == "config-symlink":
        selected.mkdir()
        (selected / "config.toml").symlink_to(regular / "config.toml")
    else:
        selected = regular
    cli = tmp_path / "codex-legacy"
    make_cli(cli)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODEX_HOME", str(selected))
    monkeypatch.setenv("CODEX_CLI_EXECUTABLE", str(cli))
    monkeypatch.setenv("CODEX_CLI_ALLOW_PERSISTENT_SESSIONS", "1")
    with pytest.raises(ValueError, match="regular Codex home"):
        respond(engine, tmp_path)


def test_persistent_cli_requires_explicit_executable(engine, monkeypatch):
    monkeypatch.setenv("CODEX_CLI_ALLOW_PERSISTENT_SESSIONS", "1")
    with pytest.raises(ValueError, match="require an explicit CODEX_CLI_EXECUTABLE"):
        engine().respond("SYNTHETIC")


@pytest.mark.parametrize(
    ("mode", "error"),
    [
        ("exit", "codex exec exited 7"),
        ("missing", "codex exec did not write a UTF-8 final message"),
        ("invalid_encoding", "codex exec did not write a UTF-8 final message"),
        ("empty", "codex exec wrote an empty final message"),
    ],
)
def test_transport_failure_omits_cli_output(engine, tmp_path, monkeypatch, mode, error):
    make_cli(tmp_path / "codex")
    monkeypatch.setenv("SYNTHETIC_CODEX_RESULT", mode)
    with pytest.raises(RuntimeError, match=f"^{error}$"):
        respond(engine, tmp_path)
    assert not list(tmp_path.glob(".d3-codex-*"))


def test_timeout_cleans_up_final_message_directory(engine, tmp_path, monkeypatch):
    make_cli(tmp_path / "codex")
    monkeypatch.setenv("SYNTHETIC_CODEX_RESULT", "timeout")
    with pytest.raises(subprocess.TimeoutExpired):
        respond(engine, tmp_path, timeout=0.2)
    assert not list(tmp_path.glob(".d3-codex-*"))


@pytest.mark.skipif(sys.platform != "linux", reason="Inspect Linux process state through /proc")
def test_timeout_stops_launcher_and_descendant(engine, tmp_path):
    executable = tmp_path / "codex"
    descendant = """\
import os
import signal
import time
from pathlib import Path

def note_term(*_):
    Path("SYNTHETIC-term").touch()

signal.signal(signal.SIGTERM, note_term)
deadline = time.monotonic() + 2
start_time = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]
Path("SYNTHETIC-descendant").write_text(f"{os.getpid()} {deadline} {start_time}")
time.sleep(max(0, deadline - time.monotonic()))
Path("SYNTHETIC-late-side-effect").touch()
"""
    executable.write_text(
        f"#!{sys.executable}\n"
        "import os, subprocess, sys\n"
        "from pathlib import Path\n"
        'start_time = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19]\n'
        'Path("SYNTHETIC-launcher").write_text(f"{os.getpid()} {start_time}")\n'
        f"subprocess.run([sys.executable, '-c', {descendant!r}], check=False)\n",
        encoding="utf-8",
    )
    executable.chmod(0o700)
    with pytest.raises(subprocess.TimeoutExpired):
        respond(engine, tmp_path, timeout=0.75)

    candidate = tmp_path / "candidate"
    launcher_pid, launcher_start = (candidate / "SYNTHETIC-launcher").read_text().split()
    pid, deadline, descendant_start = (candidate / "SYNTHETIC-descendant").read_text().split()

    def process_state(pid, start_time):
        process_stat = Path("/proc") / pid / "stat"
        try:
            fields = process_stat.read_text().rsplit(")", 1)[1].split()
        except (FileNotFoundError, ProcessLookupError):
            return None
        return fields[0] if fields[19] == start_time else None

    observation_deadline = time.monotonic() + 0.4
    while time.monotonic() < observation_deadline:
        # An orphan can briefly remain as a zombie on hosts where PID 1 reaps slowly.
        if process_state(pid, descendant_start) in (None, "Z", "X"):
            break
        time.sleep(0.01)
    else:
        pytest.fail("The SYNTHETIC descendant survived timeout cleanup")
    time.sleep(max(0, float(deadline) + 0.05 - time.monotonic()))
    assert not (candidate / "SYNTHETIC-late-side-effect").exists()
    assert (candidate / "SYNTHETIC-term").is_file()
    assert process_state(launcher_pid, launcher_start) is None
    assert not list(tmp_path.glob(".d3-codex-*"))


@pytest.fixture
def pinned_workflow(tmp_path):
    upstream = PROJECT_ROOT / "external/D3-Gym-codex"
    if not (upstream / ".git").exists():
        pytest.skip("Pinned D3-Gym checkout is required for the offline stage integration")
    git = ["git", "-C", str(upstream)]
    git_env = {
        **os.environ,
        "GIT_ALLOW_PROTOCOL": "",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
    }
    availability = subprocess.run(
        [*git, "cat-file", "-e", f"{D3_PIN}^{{commit}}"],
        env=git_env,
        capture_output=True,
        timeout=10,
    )
    if availability.returncode != 0:
        pytest.skip("Pinned D3-Gym commit is unavailable in the local checkout")
    archive = subprocess.check_output(
        [*git, "archive", D3_PIN, "workflow"], env=git_env, timeout=10
    )
    checkout = tmp_path / "SYNTHETIC-pinned-d3"
    checkout.mkdir()
    with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
        bundle.extractall(checkout, filter="data")
    for options in (["--check"], [], ["--reverse", "--check"]):
        subprocess.run(
            ["git", "apply", *options, str(PATCH)], cwd=checkout, env=git_env, check=True
        )
    return checkout / "workflow"


def test_pinned_creation_stages_route_to_codex_without_litellm(pinned_workflow, tmp_path):
    cli = tmp_path / "SYNTHETIC-codex"
    cli.write_text(
        f"#!{sys.executable}\n"
        r"""
import sys
from pathlib import Path

args = sys.argv[1:]
assert args[0] == "exec" and args[-1] == "-" and "--ephemeral" in args
sandbox = args[args.index("--sandbox") + 1]
prompt = sys.stdin.read()
if "Phase 1: Task Validation" in prompt:
    assert sandbox == "workspace-write" and Path.cwd().name == "task_SYNTHETIC"
    Path("data_preview.txt").write_text("SYNTHETIC preview")
    final = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC"
elif "meticulous evaluator" in prompt:
    assert sandbox == "read-only" and "SYNTHETIC reference" in prompt
    final = '{"valid": true, "reason": "SYNTHETIC judge", "confidence": 1}'
elif "concrete evaluation plan" in prompt:
    assert sandbox == "read-only" and "SYNTHETIC reference" in prompt
    final = "SYNTHETIC plan"
else:
    assert sandbox == "read-only" and "SYNTHETIC plan" in prompt
    final = 'def eval():\n    return True, "SYNTHETIC generated evaluator"\n'
Path(args[args.index("--output-last-message") + 1]).write_text(final)
print("SYNTHETIC ignored stdout")
""",
        encoding="utf-8",
    )
    cli.chmod(0o700)
    home = tmp_path / "SYNTHETIC-home"
    home.mkdir()
    (home / "config.toml").touch()
    (home / "sitecustomize.py").write_text(
        """\
import sys
from pathlib import Path

class BlockExternalImports:
    def find_spec(self, fullname, *_):
        if fullname == "litellm":
            Path(__file__).with_name("SYNTHETIC-litellm-import").touch()
            raise ModuleNotFoundError("SYNTHETIC LiteLLM unavailable", name=fullname)
        if fullname.startswith("engine.") and fullname not in (
            "engine.base_engine", "engine.codex_cli_engine"
        ):
            raise ImportError("SYNTHETIC test allows only the Codex engine")

sys.meta_path.insert(0, BlockExternalImports())
""",
        encoding="utf-8",
    )
    env = {
        "PATH": str(tmp_path),
        "HOME": str(home),
        "PYTHONPATH": str(home),
        "PYTHONDONTWRITEBYTECODE": "1",
        "CODEX_HOME": str(home),
        "CODEX_CLI_EXECUTABLE": str(cli),
    }
    source = tmp_path / "SYNTHETIC-inputs"
    task = source / "task_SYNTHETIC"
    task.mkdir(parents=True)
    (task / "task_instruction.txt").write_text("SYNTHETIC instruction")
    (task / "gold_program.py").write_text("# SYNTHETIC placeholder, never executed")
    output = tmp_path / "SYNTHETIC-run"

    def run_stage(stage, inputs, backend_flag, worker_flag):
        subprocess.run(
            [
                sys.executable,
                "run_d3_creation_workflow.py",
                "--start-from",
                str(stage),
                "--stop-at",
                str(stage),
                "--input-dir",
                str(inputs),
                "--output-dir",
                str(output),
                backend_flag,
                "codex_cli",
                worker_flag,
                "1",
            ],
            cwd=pinned_workflow,
            env=env,
            check=True,
            timeout=15,
        )

    run_stage(1, source, "--filter-backend", "--filter-workers")
    filtered = output / "step1_filtered"
    filtered_task = filtered / task.name
    assert (filtered_task / "data_preview.txt").read_text() == "SYNTHETIC preview"
    for relative in ("pred_results", "benchmark/eval_programs/gold_results"):
        directory = filtered_task / relative
        directory.mkdir(parents=True)
        (directory / "result.txt").write_text("SYNTHETIC reference")

    run_stage(3, filtered, "--judge-engine", "--judge-workers")
    validated = output / "step3_validated"
    judgment = json.loads((validated / "logs/task_SYNTHETIC_judge.json").read_text())
    assert judgment["valid"] is True and judgment["reason"] == "SYNTHETIC judge"
    run_stage(4, validated, "--eval-engine", "--eval-workers")
    final = output / "step4_final"
    evaluator = (final / task.name / "eval_script.py").read_text()
    assert "SYNTHETIC generated evaluator" in evaluator
    ast.parse(evaluator)
    for directory, count in ((validated, 1), (final, 2)):
        receipt = json.loads(next((directory / "logs").glob("cost_*.json")).read_text())
        assert receipt["total_calls"] == count
        assert receipt["total_prompt_tokens"] is None
        assert receipt["total_completion_tokens"] is None
        assert receipt["total_cost_usd"] is None
        for detail in receipt["details"]:
            assert (detail["prompt_tokens"], detail["completion_tokens"], detail["cost"]) == (
                None,
                None,
                None,
            )
    assert not (home / "SYNTHETIC-litellm-import").exists()


def test_cost_receipt_preserves_known_tokens_without_litellm(
    pinned_workflow, tmp_path, monkeypatch
):
    monkeypatch.setitem(sys.modules, "litellm", None)
    tracker_type = runpy.run_path(str(pinned_workflow / "utils/cost_tracking.py"))["CostTracker"]
    tracker = tracker_type("SYNTHETIC-priced-engine")
    assert tracker.track(11, 7, "task_SYNTHETIC") is None
    tracker.save_report(tmp_path)
    receipt = json.loads(next((tmp_path / "logs").glob("cost_*.json")).read_text())
    assert receipt["total_calls"] == 1
    assert receipt["total_prompt_tokens"] == 11
    assert receipt["total_completion_tokens"] == 7
    assert receipt["total_cost_usd"] is None


SYNTHETIC_VALID = "#### dummy_data: 0\n#### has_mock: 0\n#### valid: 1\n#### response: SYNTHETIC"


@pytest.mark.parametrize(
    "reply",
    [
        SYNTHETIC_VALID.replace("dummy_data: 0", "dummy_data: 1"),
        SYNTHETIC_VALID.replace("has_mock: 0", "has_mock: 1"),
        SYNTHETIC_VALID.replace("dummy_data: 0", "dummy_data: 1").replace(
            "has_mock: 0", "has_mock: 1"
        ),
        SYNTHETIC_VALID.replace("dummy_data: 0", "dummy_data: yes"),
        SYNTHETIC_VALID.replace("has_mock: 0", "has_mock: 2"),
        SYNTHETIC_VALID.replace("valid: 1", "valid: true"),
        SYNTHETIC_VALID.replace("valid: 1", "valid: 0"),
        SYNTHETIC_VALID.replace("#### dummy_data: 0\n", ""),
        SYNTHETIC_VALID.replace("#### has_mock: 0\n", ""),
        SYNTHETIC_VALID.replace("#### valid: 1\n", ""),
        SYNTHETIC_VALID.replace("#### response: SYNTHETIC", "#### response: "),
        "#### dummy_data: invalid\n" + SYNTHETIC_VALID,
        SYNTHETIC_VALID + "\n#### valid: 1",
        SYNTHETIC_VALID + "\u2028#### valid: 0",
        SYNTHETIC_VALID + "\v#### valid: 0",
        SYNTHETIC_VALID.replace("dummy_data: 0", "dummy_data: 1").replace("valid: 1", "valid: 0"),
        SYNTHETIC_VALID.replace("has_mock: 0", "has_mock: 1").replace("valid: 1", "valid: 0"),
        SYNTHETIC_VALID.replace("dummy_data: 0", "dummy_data: 1")
        .replace("has_mock: 0", "has_mock: 1")
        .replace("valid: 1", "valid: 0"),
    ],
)
def test_pinned_stage1_rejects_bad_verdict_before_copy(
    pinned_workflow, tmp_path, monkeypatch, reply
):
    stage = runpy.run_path(str(pinned_workflow / "filter_tasks.py"))
    process = stage["process_task"]
    monkeypatch.setitem(process.__globals__, "call_codex_headless", lambda *_a, **_kw: reply)
    task = tmp_path / "task_SYNTHETIC"
    task.mkdir()
    out = tmp_path / "filtered"
    out.mkdir()
    verdict = process(task, out, backend="codex_cli")
    assert verdict["valid"] is False
    assert verdict["error"]
    assert not (out / task.name).exists()

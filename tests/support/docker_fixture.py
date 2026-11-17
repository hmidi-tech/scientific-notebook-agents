"""Docker protocol simulation using one trusted authored evaluator process.

This does not implement an OS sandbox, Docker daemon, model or real D3 task.
It is intentionally confined to tests/the explicitly synthetic lifecycle demo.
"""

import json
import sys
from pathlib import Path

from scientific_notebook_agents.agents.process import BackendError, ProcessOutput, run_streamed
from scientific_notebook_agents.safety import PROJECT_ROOT


class FixtureDocker:
    def __init__(
        self,
        reference: Path,
        *,
        logs_override=None,
        fail_command=None,
        state_exit=0,
        oom=False,
        bad_owner=False,
        malformed_image=False,
    ):
        self.reference = reference
        self.logs_override, self.fail_command = logs_override, fail_command
        self.state_exit, self.oom, self.bad_owner = state_exit, oom, bad_owner
        self.malformed_image = malformed_image
        self.calls, self.removed = [], False
        self.evaluator_pid = None
        self.label, self.name, self.predictions = None, None, None

    def __call__(self, argv, *, cwd, timeout, max_bytes):
        self.calls.append(argv)
        operation = argv[1]
        if operation == self.fail_command:
            raise BackendError("TIMEOUT", "SYNTHETIC injected Docker boundary timeout")
        if operation == "image":
            data = (
                []
                if self.malformed_image
                else [{"Id": "sha256:" + "1" * 64, "RepoDigests": [argv[-1]], "Size": 100}]
            )
            output = json.dumps(data)
        elif operation == "create":
            assert argv[-1] == "eval"
            self.label = argv[argv.index("--label") + 1].split("=", 1)[1]
            self.name = argv[argv.index("--name") + 1]
            mount = argv[argv.index("--mount") + 1]
            self.predictions = Path(mount.split("src=", 1)[1].split(",dst=", 1)[0])
            output = "a" * 64
        elif operation == "start":
            # The evaluator is trusted local fixture code, not downloaded code.
            helper = PROJECT_ROOT / "tests/support/evaluate_prediction_fixture.py"
            # -I deliberately ignores PYTHONPATH; give the trusted helper its src path explicitly.
            launcher = (
                "import runpy,sys; sys.path.insert(0,sys.argv.pop(1)); "
                "runpy.run_path(sys.argv.pop(1),run_name='__main__')"
            )
            response = run_streamed(
                [
                    sys.executable,
                    "-I",
                    "-c",
                    launcher,
                    str(PROJECT_ROOT / "src"),
                    str(helper),
                    str(self.predictions),
                    str(self.reference),
                ],
                cwd=cwd,
                timeout=timeout,
                max_bytes=max_bytes,
            )
            self.logs, self.evaluator_pid = response.stdout, response.pid
            output = self.name
        elif operation == "wait":
            output = str(self.state_exit)
        elif operation == "logs":
            output = (
                self.logs_override if self.logs_override is not None else getattr(self, "logs", "")
            )
        elif operation == "inspect" and ".State" in argv[-2]:
            output = json.dumps(
                {"Running": False, "ExitCode": self.state_exit, "OOMKilled": self.oom}
            )
        elif operation == "inspect":
            output = "wrong-owner" if self.bad_owner else self.label
        elif operation == "rm":
            assert "--force" in argv
            self.removed = True
            output = self.name
        else:
            raise AssertionError(f"Unexpected Docker boundary command: {operation}")
        return ProcessOutput(output + "\n", "", 0)

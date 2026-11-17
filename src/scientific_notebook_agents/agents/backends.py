"""Backend protocol and explicit mock/real boundary."""

import csv
import json
import math
import shutil
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean
from typing import Protocol

from ..d3.isolation import validate_solver_workspace
from .process import BackendError, redact


@dataclass(frozen=True)
class BackendResponse:
    text: str
    backend: str
    model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    stop_reason: str | None = None


class Backend(Protocol):
    def generate(self, prompt: str, *, cwd: Path) -> BackendResponse: ...


@dataclass
class MockBackend:
    response: str = '{"valid":true,"reason":"SYNTHETIC fixture","confidence":1.0}'

    def generate(self, prompt: str, *, cwd: Path) -> BackendResponse:
        if not cwd.is_dir() or not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Existing cwd and nonempty prompt required")
        return BackendResponse(redact(self.response), "mock", "deterministic-fixture")


class DatasetMeanMockBackend:
    """A handwritten CSV mean computation; no learned model, no solver claim."""

    def generate(self, prompt: str, *, cwd: Path) -> BackendResponse:
        validate_solver_workspace(cwd)
        if prompt != (cwd / "task_instruction.txt").read_text(encoding="utf-8"):
            raise ValueError("Only the public instruction is accepted as the mock prompt")
        with (cwd / "datasets" / "numbers.csv").open(newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        values = [float(row["value"]) for row in rows]
        if not values or not all(math.isfinite(v) for v in values):
            raise ValueError("Finite nonempty synthetic data required")
        return BackendResponse(
            json.dumps({"mean": fmean(values), "n": len(values)}, sort_keys=True),
            "mock-csv-mean",
            "handwritten-no-llm",
        )


def parse_analysis_response(text: str) -> dict:
    data = json.loads(text)
    if not isinstance(data, dict) or set(data) != {"mean", "n"}:
        raise ValueError("Expected exactly mean and n")
    if type(data["mean"]) not in (float, int) or not math.isfinite(data["mean"]):
        raise ValueError("mean must be finite")
    if type(data["n"]) is not int or data["n"] < 1:
        raise ValueError("n must be a positive integer")
    return data


class CodexCliBackend:
    """Command planner only: a real launch needs a separately reviewed isolated runner."""

    def plan(self, *, workspace: Path, model: str) -> list[str]:
        validate_solver_workspace(workspace)
        executable = shutil.which("codex")
        if executable is None:
            raise BackendError("MISSING_CLI", "codex unavailable")
        if not model or model.startswith("-"):
            raise ValueError("An explicit model identifier is required")
        # Flags verified against local 0.167.0-alpha.4.1 `codex exec --help`.
        return [
            executable,
            "exec",
            "--ignore-user-config",
            "--ephemeral",
            "--skip-git-repo-check",
            "--sandbox",
            "workspace-write",
            "--cd",
            str(workspace.resolve()),
            "--model",
            model,
            "--json",
            "-",
        ]

    def generate(self, prompt: str, *, cwd: Path) -> BackendResponse:
        raise BackendError(
            "BLOCKED_APPROVAL_ISOLATION",
            "Real agent runs require explicit approval and a verified OS read boundary",
        )


class D3EngineAdapter:
    """Verified LLMEngine.respond tuple contract; tested only against our mock.

    Not injected into upstream. Its CostTracker must be adapted for None token
    counts before integration; CLI sampling parity is not established.
    """

    def __init__(self, backend: Backend, cwd: Path):
        self.backend, self.cwd = backend, cwd

    def respond(self, user_input, temperature, top_p=None, max_tokens=None):
        if not isinstance(self.backend, MockBackend):
            raise BackendError("NOT_IMPLEMENTED", "Only mock engine compatibility is verified")
        chunks = []
        for message in user_input:
            if message.get("role") not in {"system", "user", "assistant"}:
                raise ValueError("Invalid message role")
            content = message.get("content")
            if isinstance(content, list):
                if any(b.get("type") != "text" for b in content):
                    raise ValueError("Multimodal messages are not supported by this adapter")
                content = "\n".join(b["text"] for b in content)
            if not isinstance(content, str):
                raise ValueError("Text messages required")
            chunks.append(f"[{message['role']}]\n{content}")
        result = self.backend.generate("\n".join(chunks), cwd=self.cwd)
        return result.text, result.input_tokens, result.output_tokens, result.stop_reason

"""Bounded local diagnostic transport. Never execute unknown notebook code here."""

import os
import re
import selectors
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path


class BackendError(RuntimeError):
    def __init__(self, category: str, detail: str):
        self.category = category
        super().__init__(f"{category}: {detail}")


def redact(text: str, secrets: tuple[str, ...] = ()) -> str:
    for value in sorted((s for s in secrets if s), key=len, reverse=True):
        text = text.replace(value, "[REDACTED]")
    text = re.sub(
        r"(?i)(authorization\s*:\s*bearer\s+|(?:api[_-]?key|token|password|secret)\s*[=:]\s*)"
        r"[^\s,;\"']+",
        r"\1[REDACTED]",
        text,
    )
    return re.sub(r"\bsk-[A-Za-z0-9_-]+", "[REDACTED]", text)


@dataclass(frozen=True)
class ProcessOutput:
    stdout: str
    stderr: str
    returncode: int
    pid: int | None = None


def run_bounded(
    argv: list[str],
    *,
    cwd: Path,
    timeout: float,
    stdin: str = "",
    secrets: tuple[str, ...] = (),
    max_bytes: int = 131_072,
) -> ProcessOutput:
    """Run trusted finite diagnostics with clean env, process-group timeout, strict UTF-8.

    Captured streams are bounded on return, not during production; callers must only
    use known, finite diagnostics. This transport is not an untrusted-code runner.
    """
    if not argv or not 0 < timeout <= 60 or not 0 < max_bytes <= 1_000_000:
        raise ValueError("Diagnostic timeout must be <=60s with bounded output")
    if not cwd.is_dir():
        raise BackendError("INVALID_CWD", "working directory missing")
    env = {"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"}
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            start_new_session=True,
        )
    except FileNotFoundError as exc:
        raise BackendError("MISSING_CLI", "executable unavailable") from exc
    except OSError as exc:
        raise BackendError("PROCESS_START", "cannot start executable") from exc
    try:
        stdout, stderr = process.communicate(stdin.encode("utf-8"), timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        os.killpg(process.pid, signal.SIGKILL)
        process.communicate()
        raise BackendError("TIMEOUT", f"exceeded {timeout:g}s") from exc
    if len(stdout) > max_bytes or len(stderr) > max_bytes:
        raise BackendError("OUTPUT_LIMIT", "diagnostic output exceeded limit")
    try:
        out = redact(stdout.decode("utf-8"), secrets)
        err = redact(stderr.decode("utf-8"), secrets)
    except UnicodeDecodeError as exc:
        raise BackendError("BAD_UTF8", "invalid UTF-8 in diagnostic output") from exc
    if process.returncode != 0:
        raise BackendError("NONZERO_EXIT", f"rc={process.returncode}; {err[:500]} {out[:500]}")
    return ProcessOutput(out, err, process.returncode)


def run_streamed(
    argv: list[str],
    *,
    cwd: Path,
    timeout: float,
    max_bytes: int = 1_000_000,
) -> ProcessOutput:
    """Capture Docker/fixture commands with a limit enforced while reading pipes.

    Killing a Docker client does NOT stop its container. The container owner must
    perform daemon-side cleanup independently, including after this function fails.
    """
    if not argv or not 0 < timeout <= 300 or not 0 < max_bytes <= 2_000_000:
        raise ValueError("Expected a bounded command (<=300s, <=2 MB per stream)")
    process = None
    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            start_new_session=True,
            env={"PATH": os.defpath, "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8"},
        )
        streams = {"stdout": bytearray(), "stderr": bytearray()}
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ, "stdout")
            selector.register(process.stderr, selectors.EVENT_READ, "stderr")
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise BackendError("TIMEOUT", f"exceeded {timeout:g}s")
                for key, _ in selector.select(min(remaining, 0.1)):
                    chunk = os.read(key.fileobj.fileno(), 65_536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    if len(streams[key.data]) + len(chunk) > max_bytes:
                        raise BackendError("OUTPUT_LIMIT", "captured stream exceeded byte limit")
                    streams[key.data].extend(chunk)
            try:
                process.wait(timeout=max(0.001, deadline - time.monotonic()))
            except subprocess.TimeoutExpired as exc:
                raise BackendError("TIMEOUT", "process did not exit before deadline") from exc
        try:
            out, err = (redact(streams[name].decode("utf-8")) for name in ("stdout", "stderr"))
        except UnicodeDecodeError as exc:
            raise BackendError("BAD_UTF8", "invalid UTF-8 in captured output") from exc
        if process.returncode:
            raise BackendError("NONZERO_EXIT", f"rc={process.returncode}; {err[:500]} {out[:500]}")
        return ProcessOutput(out, err, process.returncode, process.pid)
    except FileNotFoundError as exc:
        raise BackendError("MISSING_CLI", "executable or working directory unavailable") from exc
    except OSError as exc:
        raise BackendError("PROCESS_IO", "cannot start or capture process") from exc
    finally:
        if process is not None:
            # A child can outlive an already-exited parent while keeping a pipe
            # open. Kill the owned process group even when poll() reports exit.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
            for stream in (process.stdout, process.stderr):
                if stream is not None:
                    stream.close()

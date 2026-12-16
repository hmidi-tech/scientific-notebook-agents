"""Local GPU inference worker for the conversion queue (loopback OpenAI-compatible server).

Serves ``<dispatch>/*.json`` in priority (name) order with bounded concurrency and writes one
reply per request to ``<replies>``. A request that already has a reply is skipped, so a
request answered first by another worker is never regenerated. Stops on the STOP file, at
the deadline, or after an idle period. Only a 127.0.0.1 endpoint is accepted.
"""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit


def atomic(path, value):
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(value), encoding="utf-8")
    os.replace(tmp, path)


def complete(endpoint, request, timeout):
    body = json.dumps(
        {
            "model": endpoint["model"],
            "messages": request["messages"],
            "temperature": 0,
            "max_tokens": request.get("max_new_tokens", 1600),
            "stream": False,
        }
    ).encode()
    http = urllib.request.Request(
        endpoint["base_url"].rstrip("/") + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json"},
    )
    started = time.monotonic()
    with urllib.request.urlopen(http, timeout=timeout) as response:  # noqa: S310 - loopback only
        payload = json.loads(response.read())
    usage = payload.get("usage") or {}
    return {
        "text": payload["choices"][0]["message"]["content"],
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "seconds": round(time.monotonic() - started, 2),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", type=Path, required=True)
    parser.add_argument("--dispatch", type=Path, required=True)
    parser.add_argument("--replies", type=Path, required=True)
    parser.add_argument("--stop-file", type=Path, required=True)
    parser.add_argument("--deadline", required=True, help="ISO-8601 with offset")
    parser.add_argument("--timeout", type=float, default=600)
    args = parser.parse_args()
    endpoint = json.loads(args.endpoint.read_text())
    if urlsplit(endpoint["base_url"]).hostname not in {"127.0.0.1", "localhost"}:
        raise SystemExit("Only a loopback inference endpoint is allowed")
    deadline = datetime.fromisoformat(args.deadline).timestamp()
    parallel = max(1, int(endpoint.get("num_parallel", 2)))
    status_path = args.dispatch.parent / "local-worker-status.json"
    stats = {
        "model": endpoint["model"],
        "replies": 0,
        "errors": 0,
        "completion_tokens": 0,
        "started": time.time(),
    }
    inflight = set()

    def serve(path):
        try:
            request = json.loads(path.read_text())
            result = complete(endpoint, request, args.timeout)
            atomic(
                args.replies / path.name,
                {"request": request, "backend": "local-gpu", "model": endpoint["model"], **result},
            )
            stats["replies"] += 1
            stats["completion_tokens"] += result["completion_tokens"] or 0
            path.unlink(missing_ok=True)
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError) as error:
            stats["errors"] += 1
            stats["last_error"] = f"{type(error).__name__}: {str(error)[:200]}"
            time.sleep(5)
        finally:
            inflight.discard(path.name)

    with ThreadPoolExecutor(max_workers=parallel) as pool:
        while time.time() < deadline and not args.stop_file.exists():
            queue = [
                p
                for p in sorted(args.dispatch.glob("*.json"))
                if p.name not in inflight and not (args.replies / p.name).exists()
            ]
            for p in sorted(args.dispatch.glob("*.json")):
                if (args.replies / p.name).exists():
                    p.unlink(missing_ok=True)
            for path in queue[: max(0, parallel - len(inflight))]:
                inflight.add(path.name)
                pool.submit(serve, path)
            stats["inflight"] = len(inflight)
            stats["elapsed_seconds"] = round(time.time() - stats["started"])
            atomic(status_path, stats)
            time.sleep(2)
    stats["status"] = "STOPPED"
    atomic(status_path, stats)


if __name__ == "__main__":
    main()

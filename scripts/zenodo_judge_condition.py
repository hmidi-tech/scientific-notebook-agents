#!/usr/bin/env python3
"""Run the pinned D3-Gym Judge with a versioned prompt or fixed API transport."""

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

RELAXED_VERSION = "zenodo-relaxed-v1"
RELAXED_SYSTEM = (
    "You are a scientific evaluator of a reference output for a data-driven task. "
    "The reference has executed successfully. Accept it when the requested outputs "
    "exist and provide enough substantive evidence to construct a meaningful evaluator. "
    "Reject only for concrete evidence of a missing required result, invalid output, "
    "irreparable inconsistency with the instruction, or an ungradable task. "
    "Dataset previews are excerpts, not complete datasets or outputs. Do not infer "
    "the total output size from a preview. Judge the complete output content and file "
    "manifest supplied separately. Do not assume the reference is correct merely "
    "because it executed. Return exactly one JSON object with exactly three fields: "
    '{"valid": true|false, "reason": "<explanation>", "confidence": <0.0-1.0>}. '
    "Return no prose, reasoning tags, tool-call markup, or multiple verdicts."
)
ENDPOINTS = {
    "openai": "https://api.openai.com/v1/chat/completions",
    "anthropic": "https://api.anthropic.com/v1/messages",
    "codex_cli_chatgpt": "codex-cli-chatgpt",
}
KEYS = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
PROVENANCE_VERSION = "closed-validation-v1"


def closed_verdict(raw):
    """Keep only a strict validation decision, never model-authored prose."""
    project_root = str(Path(__file__).resolve().parents[1])
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from scripts.zenodo_judge_verdict import extract_final_verdict

    try:
        parsed = extract_final_verdict(raw)
        if parsed["format"] != "PLAIN_JSON" or parsed["has_prose"]:
            raise ValueError("INVALID_MODEL_RESPONSE: closed verdict must be JSON only")
        verdict = parsed["verdict"]
        return {
            "valid": verdict["valid"],
            "reason": "Closed validation decision",
            "confidence": verdict["confidence"],
        }, ("PASS" if verdict["valid"] else "REJECT")
    except ValueError:
        return {
            "valid": False,
            "reason": "INVALID_MODEL_RESPONSE: closed verdict is invalid",
            "confidence": 0.0,
        }, "INVALID_RESPONSE"


def parse_relaxed_verdict(raw):
    project_root = str(Path(__file__).resolve().parents[1])
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from scripts.zenodo_judge_verdict import extract_final_verdict

    try:
        if not isinstance(raw, str) or not raw.strip().startswith("{"):
            raise ValueError("INVALID_MODEL_RESPONSE: relaxed verdict must be JSON only")
        extracted = extract_final_verdict(raw)
        if extracted["format"] != "PLAIN_JSON" or extracted["has_prose"]:
            raise ValueError("INVALID_MODEL_RESPONSE: relaxed verdict has extra text")
        verdict = extracted["verdict"]
        return verdict["valid"], verdict["reason"], verdict["confidence"]
    except ValueError as exc:
        return False, str(exc), 0.0


class ClosedEngine:
    """One HTTPS request, no SDK retries or inherited endpoint configuration."""

    def __init__(self, provider, model, trace):
        self.provider = provider
        self.model = model
        self.trace = trace
        self.endpoint = ENDPOINTS[provider]
        self.api_key = os.environ.get(KEYS[provider])
        if not self.api_key:
            raise ValueError(f"Closed Judge needs {KEYS[provider]}")

    def respond(self, messages, temperature=0.1, top_p=0.9, max_tokens=4000):
        system = messages[0]["content"]
        content = messages[1]["content"]
        if any(block.get("type") != "text" for block in content):
            raise ValueError("Closed Judge text transport refuses image attachments")
        user = "\n".join(block["text"] for block in content)
        if self.provider == "openai":
            body = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                "max_completion_tokens": max_tokens,
            }
            headers = {"Authorization": f"Bearer {self.api_key}"}
        else:
            body = {
                "model": self.model,
                "system": system,
                "messages": [{"role": "user", "content": user}],
                "max_tokens": max_tokens,
            }
            headers = {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"}
        payload = json.dumps(body).encode("utf-8")
        request = Request(
            self.endpoint,
            data=payload,
            headers={**headers, "Content-Type": "application/json"},
            method="POST",
        )
        self.trace.mkdir(mode=0o700, parents=True, exist_ok=True)
        marker = self.trace / "call-01.started"
        marker.write_text("STARTED\n", encoding="utf-8")

        class NoRedirect(HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                raise ValueError("Closed Judge endpoint redirected")

        opener = build_opener(ProxyHandler({}), NoRedirect())
        timestamp = datetime.now(UTC).isoformat()
        try:
            with opener.open(request, timeout=110) as response:
                raw = response.read(4_000_001)
        except HTTPError as exc:
            (self.trace / "call-01.json").write_text(
                json.dumps(
                    {
                        "provider": self.provider,
                        "model": self.model,
                        "endpoint_id": self.endpoint,
                        "http_status": exc.code,
                        "timestamp": timestamp,
                        "verdict": "PROVIDER_FAILURE",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            raise RuntimeError(f"closed provider HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            (self.trace / "call-01.json").write_text(
                json.dumps(
                    {
                        "provider": self.provider,
                        "model": self.model,
                        "endpoint_id": self.endpoint,
                        "timestamp": timestamp,
                        "verdict": "PROVIDER_FAILURE",
                    }
                )
                + "\n",
                encoding="utf-8",
            )
            raise RuntimeError("closed provider transport failure") from None
        if len(raw) > 4_000_000:
            raise ValueError("Closed Judge response exceeds size limit")
        try:
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise ValueError("Invalid provider envelope")
            if self.provider == "openai":
                answer = result["choices"][0]["message"]["content"]
                usage = result.get("usage") or {}
                if not isinstance(usage, dict):
                    raise ValueError("Invalid provider usage")
                prompt_tokens = usage.get("prompt_tokens")
                completion_tokens = usage.get("completion_tokens")
            else:
                answer = "\n".join(
                    block["text"] for block in result["content"] if block.get("type") == "text"
                )
                usage = result.get("usage") or {}
                if not isinstance(usage, dict):
                    raise ValueError("Invalid provider usage")
                prompt_tokens = usage.get("input_tokens")
                completion_tokens = usage.get("output_tokens")
            safe_answer, verdict = closed_verdict(answer)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError):
            safe_answer, verdict = closed_verdict("")
            prompt_tokens = completion_tokens = None
            result = {}
        (self.trace / "call-01.json").write_text(
            json.dumps(
                {
                    "provider": self.provider,
                    "model": self.model,
                    "endpoint_id": self.endpoint,
                    "timestamp": timestamp,
                    "verdict": verdict,
                    "input_tokens": prompt_tokens,
                    "output_tokens": completion_tokens,
                    "response_bytes": len(raw),
                }
            )
            + "\n",
            encoding="utf-8",
        )
        return json.dumps(safe_answer), prompt_tokens, completion_tokens, "completed"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workflow", type=Path, required=True)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--mode", choices=("relaxed", "closed"), required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--provider", choices=tuple(ENDPOINTS))
    parser.add_argument("--trace-dir", type=Path)
    parser.add_argument("--task-id")
    parser.add_argument("--reference-sha256")
    parser.add_argument("--codex-timeout", type=int, default=90)
    args = parser.parse_args()
    if args.mode == "closed" and (
        not args.provider or not args.trace_dir or not args.task_id or not args.reference_sha256
    ):
        parser.error("Closed Judge needs provider, trace, task ID and reference fingerprint")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.path.insert(0, str(args.workflow.resolve()))
    import judge_results  # noqa: PLC0415

    if args.mode == "relaxed":
        judge_results.JUDGE_SYSTEM = RELAXED_SYSTEM
        judge_results.parse_judge_response = parse_relaxed_verdict
    else:
        if args.provider == "codex_cli_chatgpt":
            from scripts.zenodo_codex_judge import CodexJudgeEngine

            engine = CodexJudgeEngine(
                args.model,
                args.trace_dir,
                Path(__file__).resolve().parents[1],
                timeout=args.codex_timeout,
            )
        else:
            engine = ClosedEngine(args.provider, args.model, args.trace_dir)
        judge_results.LLMEngine = lambda _selector: engine
    sys.argv = [
        "judge_results.py",
        "--input-dir",
        str(args.input_dir),
        "--output-dir",
        str(args.output_dir),
        "--llm-engine",
        f"claude_cli:{args.model}" if args.mode == "relaxed" else args.model,
        "--max-workers",
        "1",
    ]
    judge_results.main()
    if args.mode == "closed":
        log = args.output_dir / "logs" / f"{args.task_id}_judge.json"
        receipt = json.loads(log.read_text(encoding="utf-8"))
        if receipt.get("task") != args.task_id:
            raise ValueError("Closed Judge task identity differs")
        trace = args.trace_dir / "call-01.json"
        call = json.loads(trace.read_text(encoding="utf-8")) if trace.is_file() else {}
        verdict = call.get("verdict", "PROVIDER_FAILURE")
        safe = {
            "task": args.task_id,
            "valid": verdict == "PASS",
            "reason": (
                "INVALID_MODEL_RESPONSE: closed verdict is invalid"
                if verdict == "INVALID_RESPONSE"
                else "Closed provider failure"
                if verdict == "PROVIDER_FAILURE"
                else "Closed validation decision"
            ),
            "confidence": receipt.get("confidence", 0.0) if verdict in ("PASS", "REJECT") else 0.0,
        }
        log.write_text(json.dumps(safe, sort_keys=True) + "\n", encoding="utf-8")
        provenance = {
            "version": PROVENANCE_VERSION,
            "task_id": args.task_id,
            "judge_model": args.model,
            "judge_provider": args.provider,
            "prompt_version": "d3-original",
            "prompt_sha256": sha256(judge_results.JUDGE_SYSTEM.encode()).hexdigest(),
            "verdict": verdict,
            "timestamp": call.get("timestamp") or datetime.now(UTC).isoformat(),
            "reference_sha256": args.reference_sha256,
            "manual_review_status": "NOT_REVIEWED",
        }
        if args.provider == "codex_cli_chatgpt":
            provenance["cli_version"] = call.get("cli_version")
        (args.output_dir / "validation-provenance.json").write_text(
            json.dumps(provenance, sort_keys=True) + "\n", encoding="utf-8"
        )


if __name__ == "__main__":
    main()

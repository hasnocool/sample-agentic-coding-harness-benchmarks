#!/usr/bin/env python3
# Filename: nvidia_api.py
"""Probe NVIDIA's hosted NIM API before starting a benchmark run.

The probe makes one small Chat Completions request with a required tool call.
It verifies credentials, model access, and the function-calling behavior needed
by agentic coding harnesses. NVIDIA_API_KEY is read from the environment and
is never placed in argv or written to logs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_ENDPOINT = "https://integrate.api.nvidia.com"
DEFAULT_TIMEOUT_SECONDS = 45


class NvidiaApiError(RuntimeError):
    """Raised when the NVIDIA endpoint is unavailable or unsuitable for agents."""


def chat_completions_url(endpoint: str) -> str:
    """Normalize an API base URL to its Chat Completions endpoint."""
    parsed = urllib.parse.urlsplit(endpoint.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise NvidiaApiError("NVIDIA endpoint must be an absolute http:// or https:// URL.")
    if parsed.username or parsed.password:
        raise NvidiaApiError("Do not embed credentials in the NVIDIA endpoint URL.")
    base = endpoint.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/chat/completions"
    return f"{base}/v1/chat/completions"


def probe_model(
    model: str,
    *,
    api_key: str | None = None,
    endpoint: str = DEFAULT_ENDPOINT,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Verify a model can authenticate and return a function/tool call."""
    token = api_key or os.environ.get("NVIDIA_API_KEY")
    if not token:
        raise NvidiaApiError(
            "NVIDIA_API_KEY is missing. Export the key from your NVIDIA Developer account."
        )
    if not model.strip():
        raise NvidiaApiError("A non-empty NVIDIA model ID is required.")

    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": "Call benchmark_probe with value set to 1. Do not answer in prose.",
            }
        ],
        "tools": [
            {
                "type": "function",
                "function": {
                    "name": "benchmark_probe",
                    "description": "Return the supplied integer for API compatibility testing.",
                    "parameters": {
                        "type": "object",
                        "properties": {"value": {"type": "integer"}},
                        "required": ["value"],
                        "additionalProperties": False,
                    },
                },
            }
        ],
        "tool_choice": {
            "type": "function",
            "function": {"name": "benchmark_probe"},
        },
        "max_tokens": 128,
        "temperature": 1,
        "top_p": 0.95,
        "stream": False,
    }
    request = urllib.request.Request(
        chat_completions_url(endpoint),
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
    except urllib.error.HTTPError as exc:
        response_body = exc.read(2048).decode("utf-8", errors="replace")
        if exc.code in (401, 403):
            hint = "The API key is invalid, expired, or not entitled to this endpoint/model."
        elif exc.code == 404:
            hint = "The requested model ID or endpoint was not found."
        elif exc.code == 429:
            hint = "NVIDIA rate limit or account quota was reached; retry after the provider cooldown."
        else:
            hint = f"NVIDIA returned HTTP {exc.code}."
        detail = response_body.strip().replace("\n", " ")[:500]
        raise NvidiaApiError(f"{hint} {detail}".strip()) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise NvidiaApiError(f"Could not reach NVIDIA API: {exc}") from exc

    try:
        result = json.loads(body)
        message = result["choices"][0]["message"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        raise NvidiaApiError("NVIDIA returned an unexpected Chat Completions response.") from exc

    tool_calls = message.get("tool_calls") or []
    if not any(
        call.get("type") == "function"
        and call.get("function", {}).get("name") == "benchmark_probe"
        for call in tool_calls
    ):
        raise NvidiaApiError(
            "The model answered the probe but did not return the required function call. "
            "Agentic tool use is not verified for this model."
        )
    return {
        "model": result.get("model", model),
        "id": result.get("id"),
        "tool_call_verified": True,
    }


def main() -> int:
    """Run the connection and tool-call probe from the command line."""
    parser = argparse.ArgumentParser(
        description="Verify NVIDIA API credentials, model access, and tool calling."
    )
    parser.add_argument("--model", required=True, help="NVIDIA model ID.")
    parser.add_argument(
        "--endpoint",
        default=DEFAULT_ENDPOINT,
        help=f"NVIDIA API base URL (default: {DEFAULT_ENDPOINT}).",
    )
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    args = parser.parse_args()

    try:
        result = probe_model(args.model, endpoint=args.endpoint, timeout=args.timeout)
    except NvidiaApiError as exc:
        print(f"NVIDIA preflight failed: {exc}", file=sys.stderr)
        return 1

    print(
        "NVIDIA API ready: "
        f"model={result['model']} tool_call_verified={result['tool_call_verified']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

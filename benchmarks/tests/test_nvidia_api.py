"""Tests for the NVIDIA hosted API availability and tool-call probe."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest import mock

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(_SCRIPTS_DIR))

from nvidia_api import NvidiaApiError, chat_completions_url, probe_model  # noqa: E402


class _Response:
    def __init__(self, payload: dict[str, object]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self) -> "_Response":
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return self._body


def _tool_response(model: str = "nvidia/test-model") -> dict[str, object]:
    return {
        "id": "probe-1",
        "model": model,
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "type": "function",
                            "function": {
                                "name": "benchmark_probe",
                                "arguments": "{\"value\":1}",
                            },
                        }
                    ],
                }
            }
        ],
    }


class NvidiaEndpointUrlTest(unittest.TestCase):
    def test_base_url_is_normalized(self) -> None:
        self.assertEqual(
            chat_completions_url("https://integrate.api.nvidia.com"),
            "https://integrate.api.nvidia.com/v1/chat/completions",
        )

    def test_v1_suffix_is_not_duplicated(self) -> None:
        self.assertEqual(
            chat_completions_url("https://proxy.example/v1/"),
            "https://proxy.example/v1/chat/completions",
        )

    def test_non_http_url_is_rejected(self) -> None:
        with self.assertRaisesRegex(NvidiaApiError, "absolute http"):
            chat_completions_url("file:///tmp/model")

    def test_credentials_in_url_are_rejected(self) -> None:
        with self.assertRaisesRegex(NvidiaApiError, "Do not embed credentials"):
            chat_completions_url("https://token:secret@example.test")


class NvidiaProbeTest(unittest.TestCase):
    def test_success_requires_function_call_and_returns_model_metadata(self) -> None:
        response = _Response(_tool_response())
        with mock.patch("nvidia_api.urllib.request.urlopen", return_value=response) as call:
            result = probe_model(
                "nvidia/test-model",
                api_key="test-secret",
                endpoint="https://integrate.api.nvidia.com",
            )
        self.assertEqual(result["model"], "nvidia/test-model")
        self.assertTrue(result["tool_call_verified"])
        request = call.call_args.args[0]
        self.assertEqual(
            request.full_url,
            "https://integrate.api.nvidia.com/v1/chat/completions",
        )
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertNotIn("test-secret", repr(request.data))

    def test_missing_key_fails_before_network_access(self) -> None:
        with mock.patch.dict("os.environ", {}, clear=True):
            with mock.patch("nvidia_api.urllib.request.urlopen") as call:
                with self.assertRaisesRegex(NvidiaApiError, "NVIDIA_API_KEY"):
                    probe_model("nvidia/test-model")
        call.assert_not_called()

    def test_text_only_completion_does_not_pass_tool_probe(self) -> None:
        response = _Response(
            {"choices": [{"message": {"role": "assistant", "content": "No tool call."}}]}
        )
        with mock.patch("nvidia_api.urllib.request.urlopen", return_value=response):
            with self.assertRaisesRegex(
                NvidiaApiError, "did not return the required function call"
            ):
                probe_model("nvidia/test-model", api_key="test-secret")


if __name__ == "__main__":
    unittest.main()

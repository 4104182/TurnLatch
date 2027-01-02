"""Regression tests for LOCAL_URL scheme validation and bounded SSE reads in models.generate."""

from __future__ import annotations

import io
import os
import threading
import unittest
from unittest import mock

import models


class _FakeSSEResponse:
    def __init__(self, payload: bytes) -> None:
        self._buf = io.BytesIO(payload)

    def readline(self, size: int = -1) -> bytes:
        return self._buf.readline(size)

    def __enter__(self) -> "_FakeSSEResponse":
        return self

    def __exit__(self, *args: object) -> bool:
        return False


class ModelsSafetyTests(unittest.TestCase):
    def test_local_url_rejects_non_http_scheme(self) -> None:
        cancel = threading.Event()
        with mock.patch.dict(os.environ, {"LOCAL_URL": "file:///etc/passwd"}):
            with self.assertRaises(ValueError):
                list(models.generate("local", [{"role": "user", "content": "hi"}], cancel))

    def test_local_url_rejects_missing_host(self) -> None:
        cancel = threading.Event()
        with mock.patch.dict(os.environ, {"LOCAL_URL": "http:///v1"}):
            with self.assertRaises(ValueError):
                list(models.generate("local", [{"role": "user", "content": "hi"}], cancel))

    def test_sse_rejects_oversized_line(self) -> None:
        cancel = threading.Event()
        oversized = b"data: " + (b"x" * (models.MAX_SSE_LINE_BYTES + 1)) + b"\n"
        with mock.patch.object(models, "urlopen", return_value=_FakeSSEResponse(oversized)):
            with self.assertRaises(ValueError):
                list(models.generate("local", [{"role": "user", "content": "hi"}], cancel))

    def test_sse_streams_valid_lines_until_done(self) -> None:
        cancel = threading.Event()
        body = (
            b'data: {"choices":[{"delta":{"content":"hello "}}]}\n'
            b'data: {"choices":[{"delta":{"content":"world"}}]}\n'
            b'data: [DONE]\n'
        )
        with mock.patch.object(models, "urlopen", return_value=_FakeSSEResponse(body)):
            out = list(models.generate("local", [{"role": "user", "content": "hi"}], cancel))
        self.assertEqual("".join(out), "hello world")


if __name__ == "__main__":
    unittest.main()

"""Security and bounds regression tests for models.py."""
import io
import os
import threading
import unittest
from unittest import mock

import models


class TestModelsUrlAndStreamBounds(unittest.TestCase):
    def test_local_rejects_disallowed_url_schemes_and_missing_host(self):
        for bad_url in ("file:///etc/passwd", "ftp://127.0.0.1:11434/v1", "http://", ""):
            with self.subTest(local_url=bad_url):
                with mock.patch.dict(os.environ, {"LOCAL_URL": bad_url}, clear=False):
                    with mock.patch("models.urlopen") as mocked:
                        with self.assertRaises(ValueError):
                            list(models.generate("local", [{"role": "user", "content": "hi"}], threading.Event()))
                        mocked.assert_not_called()

    def test_cloud_rejects_https_without_host(self):
        env = {"CLOUD_URL": "https://", "CLOUD_API_KEY": "test-key"}
        with mock.patch.dict(os.environ, env, clear=False):
            with mock.patch("models.urlopen") as mocked:
                with self.assertRaises(ValueError):
                    list(models.generate("cloud", [{"role": "user", "content": "hi"}], threading.Event()))
                mocked.assert_not_called()

    def test_generate_rejects_oversized_sse_line(self):
        class _FakeResp:
            def __init__(self, body: bytes):
                self._buf = io.BytesIO(body)

            def readline(self, size=-1):
                return self._buf.readline(size)

            def __iter__(self):
                return self._buf

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        oversized = b"data: " + (b"a" * (models.MAX_SSE_LINE_BYTES + 16)) + b"\n"
        with mock.patch("models.urlopen", return_value=_FakeResp(oversized)):
            with self.assertRaises(ValueError):
                list(models.generate("local", [{"role": "user", "content": "hi"}], threading.Event()))


if __name__ == "__main__":
    unittest.main()

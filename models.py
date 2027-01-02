"""OpenAI-compatible chat completions, including Ollama's local endpoint."""

import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

MAX_SSE_LINE_BYTES = 1024 * 1024


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON constant not allowed: {value}")


def _validate_base_url(base: str, cloud: bool) -> str:
    if not isinstance(base, str) or not base.strip():
        raise ValueError("Model endpoint URL must be a non-empty http(s) URL")
    parsed = urlsplit(base.strip())
    scheme = parsed.scheme.lower()
    if cloud:
        if scheme != "https" or not parsed.netloc:
            raise ValueError("Cloud requires HTTPS")
    elif scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"Unsupported local model URL scheme or missing host: {base!r}")
    return base.strip()


def route(text, history):
    if os.getenv("TURNLATCH_MODE") == "demo":
        return "demo"
    complex_task = len(text.split()) >= 35 or re.search(
        r"\b(compare|design|debug|evaluate|analyse|analyze|prove|architecture)\b",
        text,
        re.I,
    )
    if (
        complex_task
        and os.getenv("ALLOW_CLOUD") == "1"
        and os.getenv("CLOUD_API_KEY")
        and not history
    ):
        return "cloud"
    return "local"


def generate(target, messages, cancel):
    if target == "demo":
        script = "This scripted reply demonstrates cancellation during generation."
        for word in script.split():
            if cancel.wait(0.35):
                return
            yield word + " "
        return
    cloud = target == "cloud"
    base = (
        os.getenv("CLOUD_URL", "https://api.openai.com/v1")
        if cloud
        else os.getenv("LOCAL_URL", "http://127.0.0.1:11434/v1")
    )
    model = (
        os.getenv("CLOUD_MODEL", "gpt-4o-mini")
        if cloud
        else os.getenv("LOCAL_MODEL", "qwen2.5:1.5b")
    )
    headers = {"Content-Type": "application/json"}
    base = _validate_base_url(base, cloud=cloud)
    if cloud:
        headers["Authorization"] = "Bearer " + os.environ["CLOUD_API_KEY"]
    payload = dict(model=model, messages=messages, stream=True, max_tokens=350)
    request = Request(
        base.rstrip("/") + "/chat/completions", json.dumps(payload, allow_nan=False).encode(), headers
    )
    with urlopen(request, timeout=15) as response:
        while True:
            raw = response.readline(MAX_SSE_LINE_BYTES + 1)
            if not raw:
                break
            if len(raw) > MAX_SSE_LINE_BYTES:
                raise ValueError(f"SSE line exceeds maximum allowed size of {MAX_SSE_LINE_BYTES} bytes")
            if cancel.is_set():
                return
            if not raw.startswith(b"data:"):
                continue
            data = raw[5:].strip()
            if data == b"[DONE]":
                return
            choices = json.loads(data, parse_constant=_reject_json_constant)["choices"]
            if choices:
                yield choices[0]["delta"].get("content") or ""
    raise ConnectionError("Incomplete stream")

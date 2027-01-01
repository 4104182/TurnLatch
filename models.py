"""OpenAI-compatible chat completions, including Ollama's local endpoint."""

import json
import os
import re
from urllib.request import Request, urlopen


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON constant not allowed: {value}")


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
    if cloud:
        if not base.startswith("https://"):
            raise ValueError("Cloud requires HTTPS")
        headers["Authorization"] = "Bearer " + os.environ["CLOUD_API_KEY"]
    payload = dict(model=model, messages=messages, stream=True, max_tokens=350)
    request = Request(
        base.rstrip("/") + "/chat/completions", json.dumps(payload, allow_nan=False).encode(), headers
    )
    with urlopen(request, timeout=15) as response:
        for raw in response:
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

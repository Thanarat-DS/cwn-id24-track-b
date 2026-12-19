#!/usr/bin/env python3
"""aiohttp client for the shared streaming SupportTriage API contract."""
from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any

import aiohttp

DEFAULT_URL = "http://127.0.0.1:8080/v1/chat/completions"


async def stream_chat(
    messages: list[dict[str, Any]],
    model: str,
    *,
    url: str = DEFAULT_URL,
    api_key: str | None = None,
    timeout: float = 60.0,
    session: aiohttp.ClientSession | None = None,
) -> dict[str, Any]:
    """Send one streaming completion; return timing, body and proxy metadata.

    `t_first` is set only when a delta contains non-empty text. Any transport,
    timeout, or malformed SSE failure is returned as `stream_broken=True`.
    """
    own_session = session is None
    client = session or aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout))
    t_send = time.time()
    t_first = t_end = None
    chunks: list[str] = []
    logprobs: list[dict[str, Any]] = []
    completion_tokens = None
    status = 0
    request_id = upstream = None
    broken = False
    error = None
    try:
        headers = {"Authorization": f"Bearer {api_key or os.environ.get('AI_API_KEY', 'mock-dev-key')}",
                   "Content-Type": "application/json"}
        payload = {"model": model, "messages": messages, "temperature": 0,
                   "max_tokens": 256, "stream": True,
                   "stream_options": {"include_usage": True},
                   "logprobs": True, "top_logprobs": 1}
        async with client.post(url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
            status = resp.status
            request_id = resp.headers.get("X-Request-Id")
            upstream = resp.headers.get("X-Upstream")
            if status < 200 or status >= 300:
                error = f"HTTP {status}"
                body = await resp.text()
                if body:
                    error += f": {body[:300]}"
                broken = True
            else:
                async for raw_line in resp.content:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line or line.startswith(":") or not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError as exc:
                        broken, error = True, f"invalid SSE JSON: {exc}"
                        break
                    usage = event.get("usage")
                    if isinstance(usage, dict) and usage.get("completion_tokens") is not None:
                        completion_tokens = usage["completion_tokens"]
                    choices = event.get("choices") or []
                    if not choices:
                        continue
                    choice = choices[0]
                    delta = choice.get("delta") or {}
                    content = delta.get("content")
                    if isinstance(content, str) and content:
                        if t_first is None:
                            t_first = time.time()
                        chunks.append(content)
                    lp_content = ((choice.get("logprobs") or {}).get("content") or [])
                    for entry in lp_content:
                        if isinstance(entry, dict) and "token" in entry and "logprob" in entry:
                            logprobs.append({"token": entry["token"], "logprob": float(entry["logprob"])})
                else:
                    broken, error = True, "SSE ended before [DONE]"
    except (asyncio.TimeoutError, aiohttp.ClientError, OSError) as exc:
        broken, error = True, f"{type(exc).__name__}: {exc}"
    finally:
        t_end = time.time()
        if own_session:
            await client.close()
    return {"t_send": t_send, "t_first": t_first, "t_end": t_end,
            "text": "".join(chunks), "logprobs": logprobs,
            "completion_tokens": completion_tokens, "status": status,
            "request_id": request_id, "x_upstream": upstream,
            "stream_broken": broken, "error": error}


def stream_chat_sync(*args: Any, **kwargs: Any) -> dict[str, Any]:
    """Convenience wrapper for synchronous callers such as load generators."""
    return asyncio.run(stream_chat(*args, **kwargs))

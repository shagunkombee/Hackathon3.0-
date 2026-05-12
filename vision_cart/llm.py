import json
from typing import Any

import httpx

from vision_cart.config import OLLAMA_HOST, TEXT_MODEL


async def ollama_chat_json(
    system: str,
    user: str,
    *,
    model: str | None = None,
    timeout: float = 120.0,
) -> dict[str, Any]:
    """Call Ollama /api/chat with JSON format; returns parsed dict."""
    m = model or TEXT_MODEL
    payload = {
        "model": m,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "format": "json",
    }
    async with httpx.AsyncClient(timeout=timeout) as client:
        r = await client.post(f"{OLLAMA_HOST}/api/chat", json=payload)
        r.raise_for_status()
        data = r.json()
    content = data["message"]["content"]
    return json.loads(content)


def ollama_chat_json_sync(
    system: str,
    user: str,
    *,
    model: str | None = None,
    timeout: float = 120.0,
) -> dict[str, Any]:
    m = model or TEXT_MODEL
    payload = {
        "model": m,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "stream": False,
        "format": "json",
    }
    with httpx.Client(timeout=timeout) as client:
        r = client.post(f"{OLLAMA_HOST}/api/chat", json=payload)
        r.raise_for_status()
        data = r.json()
    content = data["message"]["content"]
    return json.loads(content)

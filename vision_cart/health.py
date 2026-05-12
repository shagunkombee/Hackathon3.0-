"""Lightweight checks for optional runtime services."""

from __future__ import annotations

import httpx

from vision_cart.config import OLLAMA_HOST


def ollama_reachable(timeout: float = 2.0) -> bool:
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.get(f"{OLLAMA_HOST.rstrip('/')}/api/tags")
            return r.is_success
    except Exception:
        return False

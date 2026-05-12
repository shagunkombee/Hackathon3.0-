import base64
import io
from pathlib import Path

import httpx
from PIL import Image

from vision_cart.config import OLLAMA_HOST, VISION_MODEL


def image_to_base64(path: Path | str) -> str:
    data = Path(path).read_bytes()
    return base64.b64encode(data).decode("ascii")


async def describe_image_async(image_b64: str, *, prompt: str | None = None) -> str:
    """Vision caption via Ollama (e.g. llava)."""
    p = prompt or (
        "Describe eyewear in this image in detail: frame shape, materials, "
        "lens tint, colors, brand logos if visible. If no glasses, say so."
    )
    payload = {
        "model": VISION_MODEL,
        "prompt": p,
        "images": [image_b64],
        "stream": False,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            ping = await client.get(f"{OLLAMA_HOST.rstrip('/')}/api/tags")
            ping.raise_for_status()
            r = await client.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120.0)
            r.raise_for_status()
            return r.json().get("response", "").strip()
    except Exception:
        return heuristic_caption_from_b64(image_b64)


def _color_name(r: int, g: int, b: int) -> str:
    if r + g + b < 80:
        return "black"
    if r > 200 and g > 200 and b > 200:
        return "light"
    if max(r, g, b) - min(r, g, b) < 35:
        return "grey"
    if r > g + 30 and r > b + 30:
        return "warm/dark"
    if g > r + 20 and g > b + 20:
        return "green-tinted"
    if b > r + 20 and b > g + 20:
        return "blue-tinted"
    if r > 140 and g > 100 and b < 90:
        return "gold/brown"
    return "mixed tones"


def heuristic_caption_from_b64(image_b64: str) -> str:
    """Offline caption when Ollama vision is unavailable — uses palette + layout hints."""
    raw = base64.b64decode(image_b64)
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    small = im.resize((48, 48))
    px = list(small.getdata())
    if not px:
        return "Uploaded image; assume sunglasses or eyeglasses for matching."
    rs = sum(p[0] for p in px) / len(px)
    gs = sum(p[1] for p in px) / len(px)
    bs = sum(p[2] for p in px) / len(px)
    overall = _color_name(int(rs), int(gs), int(bs))
    # center crop average (often frames)
    cw, ch = w // 4, h // 4
    box = (cw, ch, w - cw, h - ch)
    crop = im.crop(box).resize((32, 32))
    cp = list(crop.getdata())
    cr = sum(p[0] for p in cp) / len(cp)
    cg = sum(p[1] for p in cp) / len(cp)
    cb = sum(p[2] for p in cp) / len(cp)
    center_tone = _color_name(int(cr), int(cg), int(cb))
    ar = w / max(h, 1)
    shape_hint = "wide/rectangular crop" if ar > 1.25 else ("tall crop" if ar < 0.8 else "balanced crop")
    return (
        f"Eyewear-focused local analysis (no vision LLM): image size {w}x{h}, {shape_hint}. "
        f"Overall palette {overall}; central region suggests {center_tone} frame or lens tones. "
        f"Treat as non-catalog photo with possible background noise; prefer similar styles in catalog."
    )


def describe_image_sync(image_b64: str, *, prompt: str | None = None) -> str:
    p = prompt or (
        "Describe eyewear in this image in detail: frame shape, materials, "
        "lens tint, colors, brand logos if visible. If no glasses, say so."
    )
    payload = {
        "model": VISION_MODEL,
        "prompt": p,
        "images": [image_b64],
        "stream": False,
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            ping = client.get(f"{OLLAMA_HOST.rstrip('/')}/api/tags")
            ping.raise_for_status()
            r = client.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=120.0)
            r.raise_for_status()
            return r.json().get("response", "").strip()
    except Exception:
        return heuristic_caption_from_b64(image_b64)

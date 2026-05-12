"""Quick sanity check (no Ollama required). Run: python smoke_test.py"""

from __future__ import annotations

import base64
import io

from PIL import Image

from vision_cart.image import heuristic_caption_from_b64
from vision_cart.pipelines import run_image_pipeline, run_nl_pipeline


def _tiny_png_b64() -> str:
    im = Image.new("RGB", (120, 80), (30, 30, 28))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def main() -> None:
    cap = heuristic_caption_from_b64(_tiny_png_b64())
    assert "local analysis" in cap.lower() or "Eyewear" in cap
    r_img = run_image_pipeline(_tiny_png_b64())
    assert r_img.get("matches")

    r_nl = run_nl_pipeline("minimal gold frame glasses")
    assert r_nl.get("matches")
    print("smoke_test OK:", r_nl["matches"][0]["id"])


if __name__ == "__main__":
    main()

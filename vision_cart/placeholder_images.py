"""Reference thumbnails under inputs/reference_product_images/{sunglasses,eyeglasses,accessories}/, then drawn placeholders."""

from __future__ import annotations

import hashlib
import random
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from vision_cart.config import REFERENCE_PRODUCT_IMAGES_DIR, ROOT

_THUMB_DIR = ROOT / ".cache" / "vision_cart_demo_thumbs"
_IMAGE_EXT = frozenset({".png", ".jpg", ".jpeg", ".webp"})


def classify_reference_kind(product: dict[str, Any] | None) -> str:
    """Bucket for imagery: sunglasses | eyeglasses | accessories."""
    if not product:
        return "sunglasses"
    cat = (product.get("category") or "").strip().lower()
    if cat in ("accessories", "accessory"):
        return "accessories"
    if cat == "eyeglasses":
        return "eyeglasses"
    if cat == "sunglasses":
        return "sunglasses"
    blob = " ".join(
        [
            str(product.get("name") or ""),
            str(product.get("search_document") or ""),
            str(product.get("description_plaintext") or ""),
            " ".join(product.get("tags") or []),
        ]
    ).lower()
    acc_hints = (
        "case",
        "chain",
        "strap",
        "pouch",
        "cloth",
        "cleaning",
        "clip",
        "holder",
        "wallet",
        " accessory",
        "accessories",
    )
    if any(h in blob for h in acc_hints):
        return "accessories"
    optical_hints = (
        "eyeglass",
        "optical",
        "prescription",
        "clear lens",
        "reading glass",
        "progressive",
    )
    sun_hints = ("sunglass", "sun glass", "polarized shade", "uv lens")
    if any(h in blob for h in optical_hints):
        return "eyeglasses"
    if any(h in blob for h in sun_hints):
        return "sunglasses"
    if " eyeglass" in blob or blob.startswith("eyeglass"):
        return "eyeglasses"
    return "sunglasses"


def _files_in(dir_path: Path) -> list[Path]:
    if not dir_path.is_dir():
        return []
    return sorted(
        p
        for p in dir_path.iterdir()
        if p.is_file() and p.suffix.lower() in _IMAGE_EXT
    )


def _pool_for_kind(kind: str) -> list[Path]:
    """Primary folder first, then fallbacks; same file never listed twice."""
    base = REFERENCE_PRODUCT_IMAGES_DIR
    sub = {
        "sunglasses": "sunglasses",
        "eyeglasses": "eyeglasses",
        "accessories": "accessories",
    }.get(kind, "sunglasses")

    seen: set[str] = set()
    out: list[Path] = []

    def add_from(d: Path) -> None:
        for f in _files_in(d):
            key = str(f.resolve())
            if key not in seen:
                seen.add(key)
                out.append(f)

    add_from(base / sub)
    if kind == "accessories":
        for d in (base / "eyeglasses", base / "sunglasses"):
            add_from(d)
    elif kind == "eyeglasses":
        for d in (base / "sunglasses",):
            add_from(d)
    else:
        for d in (base / "eyeglasses",):
            add_from(d)
    add_from(base)

    return out


def assign_demo_thumbnails_for_products(
    products: list[dict[str, Any]],
    *,
    seed: str,
) -> list[str]:
    """
    Assign one thumbnail path per product for a ranked batch.

    - Uses HTTPS catalog/media URLs as-is when present.
    - Otherwise picks from reference folders without **reusing the same file**
      within this batch while unused images remain in the category pool (then fallbacks).
    - If the pool is exhausted, uses drawn placeholders (unique per product).
    """
    used: set[str] = set()
    seed_hash = hashlib.sha256(seed.encode("utf-8")).hexdigest()
    result: list[str] = []

    for idx, p in enumerate(products):
        raw = p.get("image_url")
        if isinstance(raw, str):
            u = raw.strip()
            if u.startswith("http://") or u.startswith("https://"):
                result.append(u)
                continue

        kind = classify_reference_kind(p)
        pool = _pool_for_kind(kind)
        available = [x for x in pool if str(x.resolve()) not in used]

        if available:
            rng = random.Random(f"{seed_hash}:{idx}:{p.get('id')}")
            rng.shuffle(available)
            pick_i = int(
                hashlib.sha256(
                    f"{seed_hash}:{p.get('id')}:{idx}".encode("utf-8")
                ).hexdigest(),
                16,
            ) % len(available)
            pick = available[pick_i]
            used.add(str(pick.resolve()))
            result.append(str(pick.resolve()))
        else:
            path = _ensure_drawn_placeholder(
                str(p.get("id", f"row-{idx}")),
                kind,
                salt=idx,
            )
            result.append(str(path.resolve()))

    return result


def _palette_from_seed(seed_hex: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    presets = [
        ((33, 37, 41), (212, 175, 55)),
        ((55, 48, 42), (184, 148, 95)),
        ((72, 72, 78), (190, 190, 198)),
        ((42, 36, 32), (139, 90, 43)),
        ((60, 52, 46), (200, 165, 120)),
    ]
    i = int(seed_hex[:2], 16) % len(presets)
    return presets[i]


def _write_placeholder_png(path: Path, kind: str, product_id: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    seed = hashlib.sha256(f"{kind}:{product_id}".encode("utf-8")).hexdigest()
    frame_rgb, accent_rgb = _palette_from_seed(seed)

    w, h = 320, 320
    bg = (248, 249, 252)
    img = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(img)

    if kind == "accessories":
        draw.rounded_rectangle([72, 100, 248, 220], radius=16, outline=(120, 90, 160), width=5)
        draw.rectangle([88, 118, 232, 200], fill=(245, 240, 255), outline=accent_rgb, width=2)
        label = "Accessories"
        tint_bar = (90, 70, 120)
    else:
        cx = w // 2
        cy = h // 2 - 6
        rx, ry = 52, 46
        gap_half = 54
        left_cx, right_cx = cx - gap_half, cx + gap_half

        if kind == "sunglasses":
            lens_fill = (26, 32, 44)
        else:
            lens_fill = (222, 238, 252)

        arm_y = cy
        draw.line([(16, arm_y), (left_cx - rx + 6, cy - 6)], fill=(180, 184, 192), width=4)
        draw.line([(right_cx + rx - 6, cy - 6), (w - 16, arm_y)], fill=(180, 184, 192), width=4)

        for lx in (left_cx, right_cx):
            draw.ellipse(
                [lx - rx, cy - ry, lx + rx, cy + ry],
                fill=lens_fill,
                outline=frame_rgb,
                width=5,
            )
            draw.ellipse(
                [lx - rx + 8, cy - ry + 7, lx + rx - 8, cy + ry - 7],
                outline=accent_rgb,
                width=2,
            )

        bw, bh = 28, 14
        draw.rounded_rectangle(
            [cx - bw // 2, cy - bh // 2 - 4, cx + bw // 2, cy + bh // 2 - 4],
            radius=6,
            fill=frame_rgb,
            outline=accent_rgb,
            width=2,
        )
        label = "Sunglasses" if kind == "sunglasses" else "Eyeglasses"
        tint_bar = (230, 232, 238) if kind == "eyeglasses" else (45, 48, 58)

    draw.rectangle([0, h - 36, w, h], fill=tint_bar)
    font = ImageFont.load_default()
    if kind == "eyeglasses":
        text_color = (70, 75, 85)
    elif kind == "accessories":
        text_color = (255, 255, 255)
    else:
        text_color = (255, 255, 255)
    tb = draw.textbbox((0, 0), label, font=font)
    tw = tb[2] - tb[0]
    tx = (w - tw) // 2
    draw.text((tx, h - 28), label, fill=text_color, font=font)

    img.save(path, "PNG")


def _ensure_drawn_placeholder(product_id: str, kind: str, salt: int) -> Path:
    digest = hashlib.sha256(f"{product_id}:{kind}:{salt}".encode("utf-8")).hexdigest()[:22]
    fname = f"{digest}_{kind}.png"
    path = _THUMB_DIR / fname
    if not path.exists():
        _write_placeholder_png(path, kind, product_id)
    return path


def demo_product_thumbnail_url(
    product_id: str,
    product: dict[str, Any] | None = None,
) -> str:
    """Single-product helper (Saleor fallback, Streamlit): uses batch assign with one row."""
    row = product if product is not None else {"id": product_id}
    if "id" not in row:
        row = {**row, "id": product_id}
    return assign_demo_thumbnails_for_products([row], seed=f"solo:{product_id}")[0]

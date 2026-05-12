from __future__ import annotations

import secrets
from typing import Any

from rapidfuzz import fuzz

from vision_cart.catalog import product_text_blob
from vision_cart.placeholder_images import assign_demo_thumbnails_for_products
from vision_cart.schemas import ProductFeatures, RankedProduct


def _tok(s: str | None) -> set[str]:
    if not s:
        return set()
    return {t for t in s.lower().replace("-", " ").split() if len(t) > 1}


def score_product(
    feat: ProductFeatures,
    product: dict[str, Any],
    query_blob: str,
) -> tuple[float, list[str]]:
    reasons: list[str] = []
    pb = product_text_blob(product)
    base = fuzz.partial_ratio(query_blob.lower(), pb) / 100.0

    bonus = 0.0
    if feat.brand_hint and feat.brand_hint.lower() in pb:
        bonus += 0.15
        reasons.append("brand match")
    if feat.shape and feat.shape.lower() in pb:
        bonus += 0.12
        reasons.append("shape match")
    if feat.frame_type and feat.frame_type.lower() in pb:
        bonus += 0.08
        reasons.append("frame type")
    for c in (feat.lens_color, feat.frame_color):
        if c and c.lower() in pb:
            bonus += 0.05
            reasons.append(f"color:{c}")
    if feat.product_type != "unknown" and feat.product_type in pb:
        bonus += 0.06
        reasons.append("category")

    for kw in feat.style_keywords:
        if kw and kw.lower() in pb:
            bonus += 0.04
            reasons.append(f"style:{kw}")

    # Token overlap for fuzzy attribute coverage
    q_tokens = _tok(query_blob)
    p_tokens = set(pb.split())
    overlap = len(q_tokens & p_tokens) / max(1, len(q_tokens))
    score = min(1.0, 0.55 * base + 0.25 * overlap + bonus)
    if not reasons:
        reasons.append("text similarity")
    return score, reasons


def humanize_match_reasons(
    base: list[str],
    product: dict[str, Any],
    rank_index: int,
) -> list[str]:
    """Turn generic scorer labels into product-specific lines so rows read differently."""
    brand = (product.get("brand") or "").strip()
    shape = (product.get("shape") or "").strip()
    cat = (product.get("category") or "").strip()
    tags = list(product.get("tags") or [])

    shape_msgs = [
        "{shape} frame geometry matches your search",
        "Lines up with {shape} styling in this SKU",
        "{shape} silhouette consistent with your intent",
    ]
    brand_msgs = [
        "{brand} brand signals line up",
        "Strong overlap with {brand} catalogue cues",
        "{brand} — catalogue affinity",
    ]

    out: list[str] = []
    for r in base:
        rl = r.lower()
        if rl == "shape match":
            if shape:
                out.append(
                    shape_msgs[rank_index % len(shape_msgs)].format(shape=shape.title())
                )
            else:
                out.append("Frame geometry overlaps your search terms")
        elif rl == "brand match":
            if brand:
                out.append(
                    brand_msgs[rank_index % len(brand_msgs)].format(brand=brand)
                )
            else:
                out.append("Brand-related similarity")
        elif rl.startswith("style:"):
            out.append(f"Style hook: {r.split(':', 1)[-1].strip()}")
        elif rl.startswith("color:"):
            out.append(f"Colour tie-in: {r.split(':', 1)[-1].strip()}")
        elif rl == "category" and cat:
            out.append(f"Category match ({cat})")
        else:
            out.append(r.replace("_", " "))

    if cat and not any(cat.lower() in x.lower() for x in out):
        out.append(f"Listed as {cat}")

    if tags and len(out) < 5:
        t = tags[rank_index % len(tags)]
        out.append(f"Tag overlap: {t}")

    seen: set[str] = set()
    deduped: list[str] = []
    for x in out:
        xl = x.lower()
        if xl not in seen:
            seen.add(xl)
            deduped.append(x)
    return deduped[:5]


def rank_catalog(
    feat: ProductFeatures,
    catalog: list[dict[str, Any]],
    caption_or_query: str,
    top_k: int = 8,
) -> list[RankedProduct]:
    blob = " ".join(
        [
            caption_or_query,
            feat.shape or "",
            feat.frame_type or "",
            feat.lens_color or "",
            feat.frame_color or "",
            feat.brand_hint or "",
            " ".join(feat.style_keywords),
            feat.product_type,
        ]
    )
    scored: list[tuple[float, dict[str, Any], list[str]]] = []
    for p in catalog:
        s, reasons = score_product(feat, p, blob)
        scored.append((s, p, reasons))
    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:top_k]
    products = [p for _, p, _ in top]
    thumbs = assign_demo_thumbnails_for_products(
        products,
        seed=blob[:6000] + secrets.token_hex(16),
    )

    out: list[RankedProduct] = []
    for rank_i, ((s, p, reasons), img) in enumerate(zip(top, thumbs)):
        raw_img = p.get("image_url")
        if isinstance(raw_img, str) and raw_img.strip().startswith(
            ("http://", "https://")
        ):
            img = raw_img.strip()
        show_reasons = humanize_match_reasons(reasons, p, rank_i)
        out.append(
            RankedProduct(
                id=str(p["id"]),
                name=p["name"],
                score=round(float(s), 4),
                reasons=show_reasons,
                image_url=img,
                pdp_url=p.get("pdp_url"),
                slug=p.get("slug"),
                category=(p.get("category") or None),
            )
        )
    return out

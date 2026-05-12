from __future__ import annotations

import re
from typing import Any, Callable

from vision_cart.catalog import load_catalog
from vision_cart.image import describe_image_sync
from vision_cart.llm import ollama_chat_json_sync
from vision_cart.ranking import rank_catalog
from vision_cart.schemas import NLIntent, ProductFeatures
from vision_cart.web_search import web_search_summaries

StepCb = Callable[[str, str], None]


def _notify(cb: StepCb | None, phase: str, detail: str) -> None:
    if cb:
        cb(phase, detail)


FEATURE_SYSTEM = """You map eyewear descriptions to a JSON object with keys:
product_type: one of "sunglasses","eyeglasses","unknown"
shape: string or null (aviator, round, square, cat-eye, rectangle, wrap, clubmaster, mask, browline)
frame_type: string or null (metal, acetate, plastic, rimless, combo)
lens_color, frame_color: string or null
brand_hint: string or null
style_keywords: array of short strings (e.g. minimal, oversized, polarized)
confidence_notes: short string
Only output valid JSON, no markdown."""


NL_SYSTEM = """Parse the user's shopping query into JSON with keys:
celebrity: string or null
movie_or_event: string or null
product_type: one of "sunglasses","eyeglasses","unknown"
raw_style: short paraphrase of style intent or null
Only output valid JSON."""


def extract_features_from_text(description: str, cb: StepCb | None = None) -> ProductFeatures:
    _notify(cb, "llm_features", "Structuring product attributes…")
    try:
        raw = ollama_chat_json_sync(
            FEATURE_SYSTEM,
            f"Description:\n{description}\nReturn JSON only.",
        )
        return ProductFeatures.model_validate(raw)
    except Exception:
        _notify(cb, "llm_features", "LLM unavailable; using keyword fallback.")
        return _fallback_features(description)


def _fallback_features(text: str) -> ProductFeatures:
    t = text.lower()
    pt: Any = "unknown"
    if "sun" in t or "shade" in t:
        pt = "sunglasses"
    if "eye glass" in t or "eyeglass" in t or "spectacle" in t:
        pt = "eyeglasses"
    shape = None
    for s in ("aviator", "round", "square", "cat-eye", "rectangle", "wrap", "clubmaster", "mask"):
        if s in t or s.replace("-", " ") in t:
            shape = s
            break
    brand = None
    brands = (
        "ray-ban",
        "oakley",
        "prada",
        "gucci",
        "tom ford",
        "persol",
        "cartier",
        "dior",
        "celine",
        "versace",
    )
    for b in brands:
        if b in t:
            brand = b.title()
            break
    return ProductFeatures(
        product_type=pt,
        shape=shape,
        frame_type="metal" if "metal" in t else ("acetate" if "acetate" in t else None),
        lens_color="green" if "green" in t else None,
        frame_color="gold" if "gold" in t else ("black" if "black" in t else None),
        brand_hint=brand,
        style_keywords=re.findall(r"\b(minimal|oversized|polarized|retro|classic|bold)\b", t),
        confidence_notes="heuristic",
    )


def run_image_pipeline(
    image_b64: str,
    *,
    cb: StepCb | None = None,
    top_k: int = 8,
) -> dict[str, Any]:
    _notify(cb, "vision", "Analyzing your image…")
    caption = describe_image_sync(image_b64)
    if caption.startswith("Eyewear-focused local analysis"):
        _notify(cb, "vision", "Ollama vision unavailable — using local image heuristics.")

    _notify(cb, "features", "Extracting frame shape, colors, brand cues…")
    features = extract_features_from_text(caption, cb)

    _notify(cb, "match", "Matching with catalog…")
    catalog = load_catalog()
    ranked = rank_catalog(features, catalog, caption, top_k=top_k)

    return {
        "mode": "image",
        "caption": caption,
        "features": features.model_dump(),
        "matches": [m.model_dump() for m in ranked],
        "pdp_id": ranked[0].id if ranked else None,
    }


def run_nl_pipeline(
    user_query: str,
    *,
    cb: StepCb | None = None,
    top_k: int = 8,
) -> dict[str, Any]:
    _notify(cb, "intent", "Parsing your request…")
    try:
        raw_intent = ollama_chat_json_sync(
            NL_SYSTEM,
            f"Query:\n{user_query}",
        )
        intent = NLIntent.model_validate(raw_intent)
    except Exception:
        intent = NLIntent(
            celebrity=None,
            movie_or_event=None,
            product_type="unknown",
            raw_style=user_query[:200],
        )

    q_parts = [user_query]
    if intent.celebrity:
        q_parts.append(intent.celebrity)
    if intent.movie_or_event:
        q_parts.append(intent.movie_or_event)
    if intent.raw_style:
        q_parts.append(intent.raw_style)
    search_q = " ".join(q_parts) + " sunglasses eyewear style photos"

    _notify(cb, "web", "Searching the web for references…")
    snippets = web_search_summaries(search_q, max_results=6)
    blob = "\n".join(
        f"{s.get('title')}: {s.get('body')}" for s in snippets if s.get("body")
    )

    combined = f"User query: {user_query}\n\nWeb snippets:\n{blob[:4000]}"
    _notify(cb, "synthesize", "Turning findings into product attributes…")
    features = extract_features_from_text(combined, cb)

    _notify(cb, "match", "Matching with catalog…")
    catalog = load_catalog()
    ranked = rank_catalog(features, catalog, combined, top_k=top_k)

    return {
        "mode": "nl",
        "intent": intent.model_dump(),
        "web_snippets": snippets,
        "features": features.model_dump(),
        "matches": [m.model_dump() for m in ranked],
        "pdp_id": ranked[0].id if ranked else None,
    }

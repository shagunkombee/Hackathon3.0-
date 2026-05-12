"""MCP server: orchestrates image understanding, web search, and catalog tools."""

from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from vision_cart.catalog import load_catalog, product_text_blob
from vision_cart.image import describe_image_sync, image_to_base64
from vision_cart.pipelines import extract_features_from_text, run_image_pipeline, run_nl_pipeline
from vision_cart.ranking import rank_catalog
from vision_cart.schemas import ProductFeatures
from vision_cart.web_search import web_search_summaries

mcp = FastMCP("vision-cart", instructions="Magrabi-style vision + NL product discovery orchestrator.")


@mcp.tool()
def tool_product_search(query_text: str, top_k: int = 8) -> dict[str, Any]:
    """Search the local catalog using a natural language blob; returns ranked product ids."""
    features = extract_features_from_text(query_text)
    cat = load_catalog()
    ranked = rank_catalog(features, cat, query_text, top_k=top_k)
    return {"features": features.model_dump(), "matches": [r.model_dump() for r in ranked]}


@mcp.tool()
def tool_image_understand(image_path: str) -> dict[str, Any]:
    """Describe eyewear in an image file path (server-local path)."""
    b64 = image_to_base64(image_path)
    caption = describe_image_sync(b64)
    features = extract_features_from_text(caption)
    return {"caption": caption, "features": features.model_dump()}


@mcp.tool()
def tool_web_search(query: str, max_results: int = 5) -> dict[str, Any]:
    """DuckDuckGo text search for celebrity/movie/style clues."""
    return {"results": web_search_summaries(query, max_results=max_results)}


@mcp.tool()
def tool_recommendations(seed_product_id: str, top_k: int = 5) -> dict[str, Any]:
    """Simple same-brand or same-shape recommendations."""
    cat = load_catalog()
    seed = next((p for p in cat if p["id"] == seed_product_id), None)
    if not seed:
        return {"error": "product not found", "matches": []}
    blob = product_text_blob(seed)
    feat = ProductFeatures(
        product_type="sunglasses" if seed.get("category") == "sunglasses" else "eyeglasses",
        shape=seed.get("shape"),
        frame_type=seed.get("frame_type"),
        brand_hint=seed.get("brand"),
        style_keywords=list(seed.get("tags") or []),
    )
    ranked = rank_catalog(feat, [p for p in cat if p["id"] != seed_product_id], blob, top_k=top_k)
    return {"matches": [r.model_dump() for r in ranked]}


@mcp.tool()
def orchestrate_image_match(image_base64: str) -> dict[str, Any]:
    """Full Part-1 pipeline: base64 image -> caption -> features -> ranked PDP suggestion."""
    return run_image_pipeline(image_base64)


@mcp.tool()
def orchestrate_nl_match(user_query: str) -> dict[str, Any]:
    """Full Part-2 pipeline: NL -> web hints -> features -> ranked PDP suggestion."""
    return run_nl_pipeline(user_query)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()

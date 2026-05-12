from typing import Literal

from pydantic import BaseModel, Field


class ProductFeatures(BaseModel):
    """Structured eyewear intent for catalog matching."""

    product_type: Literal["sunglasses", "eyeglasses", "unknown"] = "unknown"
    shape: str | None = None
    frame_type: str | None = None
    lens_color: str | None = None
    frame_color: str | None = None
    brand_hint: str | None = None
    style_keywords: list[str] = Field(default_factory=list)
    confidence_notes: str | None = None


class NLIntent(BaseModel):
    celebrity: str | None = None
    movie_or_event: str | None = None
    product_type: Literal["sunglasses", "eyeglasses", "unknown"] = "unknown"
    raw_style: str | None = None


class RankedProduct(BaseModel):
    id: str
    name: str
    score: float
    reasons: list[str]
    image_url: str | None = None
    pdp_url: str | None = None
    slug: str | None = None
    category: str | None = None

"""
Read products from Magrabi Saleor PostgreSQL (magrabi-ecom-services).

Uses the same schema as Django Saleor: product_product, product_productmedia,
product_productvariant, product_brand.

Set MAGRABI_DATABASE_URL (or DATABASE_URL) to enable. See inputs/saleor_product_fetch.sql.
"""

from __future__ import annotations

import logging
import os
from typing import Any
from urllib.parse import quote

from vision_cart.placeholder_images import demo_product_thumbnail_url

logger = logging.getLogger(__name__)

# Aligns with doctorm-storefront routes: /product/[slug]/[variantId]
_FETCH_SQL = """
WITH first_media AS (
  SELECT DISTINCT ON (product_id)
    product_id,
    image,
    external_url
  FROM product_productmedia
  WHERE type = 'IMAGE'
    AND COALESCE(to_remove, FALSE) = FALSE
    AND product_id IS NOT NULL
  ORDER BY product_id, sort_order NULLS LAST, id
),
variant_first AS (
  SELECT DISTINCT ON (product_id)
    product_id,
    id AS variant_id
  FROM product_productvariant
  ORDER BY product_id, id
)
SELECT
  p.id::bigint AS product_pk,
  p.name,
  p.slug,
  COALESCE(p.search_document, '') AS search_document,
  COALESCE(p.description_plaintext, '') AS description_plaintext,
  b.name AS brand_name,
  fm.image AS media_image,
  fm.external_url AS media_external_url,
  COALESCE(p.default_variant_id, vf.variant_id) AS variant_id
FROM product_product p
LEFT JOIN product_brand b ON b.id = p.brand_id
LEFT JOIN first_media fm ON fm.product_id = p.id
LEFT JOIN variant_first vf ON vf.product_id = p.id
WHERE COALESCE(p.default_variant_id, vf.variant_id) IS NOT NULL
ORDER BY p.id
LIMIT %(limit)s;
"""


def _media_public_url(
    media_image: str | None,
    media_external_url: str | None,
    media_base: str,
) -> str | None:
    ext = (media_external_url or "").strip()
    if ext.startswith("http://") or ext.startswith("https://"):
        return ext
    path = (media_image or "").strip()
    if not path:
        return None
    if path.startswith("http://") or path.startswith("https://"):
        return path
    if not media_base:
        return None
    base = media_base.rstrip("/")
    return f"{base}/{quote(path.lstrip('/'), safe='/')}"


def _pdp_url(store_base: str, slug: str, variant_id: int) -> str:
    root = store_base.rstrip("/")
    return f"{root}/product/{slug}/{variant_id}"


def fetch_products_for_catalog(
    *,
    limit: int,
    database_url: str | None = None,
    storefront_base_url: str | None = None,
    media_base_url: str | None = None,
) -> list[dict[str, Any]]:
    """Return catalog rows compatible with vision_cart.ranking + UI."""
    db_url = database_url or os.environ.get(
        "MAGRABI_DATABASE_URL"
    ) or os.environ.get("DATABASE_URL")
    if not db_url:
        raise ValueError("No database URL configured")

    store = storefront_base_url or os.environ.get(
        "STOREFRONT_BASE_URL", "http://localhost:9900"
    )
    media_base = media_base_url or os.environ.get(
        "MAGRABI_MEDIA_BASE_URL", ""
    ).strip()

    try:
        import psycopg2
        import psycopg2.extras
    except ImportError as e:
        raise ImportError(
            "Install PostgreSQL driver: pip install psycopg2-binary"
        ) from e

    out: list[dict[str, Any]] = []
    conn = psycopg2.connect(db_url)
    try:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(_FETCH_SQL, {"limit": limit})
            rows = cur.fetchall()
    finally:
        conn.close()

    for row in rows:
        pk = row["product_pk"]
        slug = row["slug"] or ""
        vid = row["variant_id"]
        brand = (row["brand_name"] or "").strip()
        name = row["name"] or ""
        blob_extra = " ".join(
            filter(
                None,
                [
                    row.get("search_document") or "",
                    (row.get("description_plaintext") or "")[:800],
                ],
            )
        )
        img = _media_public_url(
            row.get("media_image"),
            row.get("media_external_url"),
            media_base,
        )
        sid = str(int(pk))
        if not img:
            img = demo_product_thumbnail_url(
                sid,
                {
                    "name": name,
                    "category": "",
                    "search_document": blob_extra,
                    "description_plaintext": row.get("description_plaintext") or "",
                    "tags": [],
                },
            )
        out.append(
            {
                "id": sid,
                "name": name,
                "slug": slug,
                "brand": brand,
                "category": "",
                "shape": "",
                "frame_type": "",
                "lens_color": "",
                "frame_color": "",
                "gender": "",
                "tags": [],
                "search_document": blob_extra,
                "description_plaintext": row.get("description_plaintext") or "",
                "image_url": img,
                "pdp_url": _pdp_url(store, slug, int(vid)) if slug and vid else None,
            }
        )

    logger.info("Loaded %s products from Saleor database", len(out))
    return out

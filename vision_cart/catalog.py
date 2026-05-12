import json
import logging
import os
from pathlib import Path
from typing import Any

from vision_cart.config import CATALOG_PATH

logger = logging.getLogger(__name__)


def load_catalog(path: Path | None = None) -> list[dict[str, Any]]:
    db_url = os.environ.get("MAGRABI_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if db_url:
        try:
            from vision_cart.saleor_db import fetch_products_for_catalog

            limit = int(os.environ.get("MAGRABI_CATALOG_LIMIT", "5000"))
            return fetch_products_for_catalog(limit=limit)
        except Exception as e:
            logger.warning("Saleor DB catalog failed (%s); using JSON fallback.", e)

    p = path or CATALOG_PATH
    return json.loads(Path(p).read_text(encoding="utf-8"))


def product_text_blob(p: dict[str, Any]) -> str:
    parts = [
        p.get("name", ""),
        p.get("brand", ""),
        p.get("category", ""),
        p.get("shape", ""),
        p.get("frame_type", ""),
        p.get("lens_color", ""),
        p.get("frame_color", ""),
        " ".join(p.get("tags") or []),
        (p.get("search_document") or "")[:1200],
        (p.get("description_plaintext") or "")[:600],
    ]
    return " ".join(x for x in parts if x).lower()

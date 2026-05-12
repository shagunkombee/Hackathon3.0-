import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:
    pass
INPUTS = ROOT / "inputs"
CATALOG_PATH = INPUTS / "catalog.json"
# Demo thumbnails: optional subfolders sunglasses/, eyeglasses/, accessories/ (see placeholder_images.py).
_ref_img = os.environ.get("VISION_CART_REFERENCE_IMAGES")
REFERENCE_PRODUCT_IMAGES_DIR = (
    Path(_ref_img).expanduser().resolve() if _ref_img else INPUTS / "reference_product_images"
)

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
TEXT_MODEL = os.environ.get("VISION_CART_TEXT_MODEL", "llama3.2")
VISION_MODEL = os.environ.get("VISION_CART_VISION_MODEL", "llava")

# Saleor DB + storefront (doctorm-storefront): see inputs/saleor_product_fetch.sql
# MAGRABI_DATABASE_URL — PostgreSQL URL for magrabi-ecom-services
# STOREFRONT_BASE_URL — e.g. NEXT_PUBLIC_BASE_URL from doctorm-storefront
# MAGRABI_MEDIA_BASE_URL — Saleor MEDIA_URL root for relative paths in product_productmedia.image
# MAGRABI_CATALOG_LIMIT — max rows loaded for ranking (default 5000)

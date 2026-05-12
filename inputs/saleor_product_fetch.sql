-- Reference query: Magrabi Saleor (magrabi-ecom-services) product → title, image, PDP variant.
-- PDP pattern matches doctorm-storefront: /product/<slug>/<variantId>
--
-- Env wiring in vision_cart:
--   MAGRABI_DATABASE_URL=postgresql://user:pass@host:5432/dbname
--   STOREFRONT_BASE_URL=https://your-storefront-host
--   MAGRABI_MEDIA_BASE_URL=https://<saleor-media-or-cdn-root>   -- prefix for relative paths in product_productmedia.image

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
  p.id,
  p.name AS title,
  p.slug,
  COALESCE(p.default_variant_id, vf.variant_id) AS variant_id_for_pdp,
  fm.image AS media_relative_path,
  fm.external_url AS media_absolute_url,
  b.name AS brand_name
FROM product_product p
LEFT JOIN product_brand b ON b.id = p.brand_id
LEFT JOIN first_media fm ON fm.product_id = p.id
LEFT JOIN variant_first vf ON vf.product_id = p.id
WHERE COALESCE(p.default_variant_id, vf.variant_id) IS NOT NULL
ORDER BY p.id
LIMIT 100;

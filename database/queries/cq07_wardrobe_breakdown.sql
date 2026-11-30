-- CQ-07: Wardrobe breakdown by category and season (FR-06)     [Can Pazarbaşı]
-- Category/season counts, total value, total wears and share of wardrobe value
-- using ROLLUP. Total value is calculated once in a CTE so subtotals do not double-count.

WITH filtered_items AS (
    SELECT
        ci.item_id,
        ci.category_id,
        ci.season,
        ci.purchase_price,
        COALESCE(u.wear_count, 0) AS wear_count
    FROM clothing_items ci
    LEFT JOIN (
        SELECT item_id, COUNT(*) AS wear_count
        FROM item_usage_logs
        GROUP BY item_id
    ) u
      ON u.item_id = ci.item_id
    WHERE ci.user_id = 2
      -- Optional active-only filter:
      -- AND ci.is_active = TRUE
),
wardrobe_total AS (
    SELECT SUM(purchase_price) AS total_value
    FROM filtered_items
)
SELECT
    CASE
        WHEN GROUPING(c.name) = 1 THEN 'ALL CATEGORIES'
        ELSE c.name
    END AS category,
    CASE
        WHEN GROUPING(c.name) = 1 THEN 'ALL SEASONS'
        WHEN GROUPING(fi.season) = 1 THEN 'Subtotal'
        ELSE fi.season
    END AS season,
    COUNT(fi.item_id)                   AS item_count,
    COALESCE(SUM(fi.purchase_price), 0) AS total_value,
    SUM(fi.wear_count)                  AS total_wears,
    ROUND(
        COALESCE(SUM(fi.purchase_price), 0) * 100.0
        / NULLIF(MAX(wt.total_value), 0),
        2
    ) AS pct_of_wardrobe_value
FROM filtered_items fi
JOIN categories c
  ON c.category_id = fi.category_id
CROSS JOIN wardrobe_total wt
GROUP BY ROLLUP (c.name, fi.season)
ORDER BY GROUPING(c.name), c.name, GROUPING(fi.season), fi.season;

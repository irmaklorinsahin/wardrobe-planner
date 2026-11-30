-- CQ-02: Brand analysis (FR-06)                                [Can Pazarbaşı]
-- Per brand: item count, total spent, total wears, average cost per wear.
-- Pre-aggregates wears per item before joining so prices are never double-counted.

SELECT
    COALESCE(MIN(ci.brand), 'Unbranded') AS brand,
    COUNT(ci.item_id)                    AS item_count,
    COALESCE(SUM(ci.purchase_price), 0)  AS total_spent,
    COALESCE(SUM(u.wear_count), 0)       AS total_wears,
    ROUND(
        AVG(ci.purchase_price / u.wear_count)
            FILTER (WHERE u.wear_count > 0 AND ci.purchase_price IS NOT NULL),
        2
    ) AS avg_cost_per_wear
FROM clothing_items ci
JOIN categories c
  ON c.category_id = ci.category_id
LEFT JOIN (
    SELECT item_id, COUNT(*) AS wear_count
    FROM item_usage_logs
    GROUP BY item_id
) u
  ON u.item_id = ci.item_id
WHERE ci.user_id = 2
  -- Optional category filter:
  -- AND c.name = 'Tops'
GROUP BY COALESCE(LOWER(ci.brand), 'unbranded')
ORDER BY total_spent DESC, brand ASC;

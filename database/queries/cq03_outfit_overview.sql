SELECT
    o.outfit_id,
    o.title,
    COALESCE(oc.name, 'Unclassified') AS occasion,
    COUNT(ci.item_id) AS garment_count,
    COUNT(DISTINCT c.category_id) AS category_count,
    COALESCE(SUM(ci.purchase_price), 0) AS current_value,
    (
        SELECT COUNT(*)
        FROM wear_logs wl
        WHERE wl.outfit_id = o.outfit_id
    ) AS times_worn,
    (
        SELECT MAX(wl.worn_date)
        FROM wear_logs wl
        WHERE wl.outfit_id = o.outfit_id
    ) AS last_worn_date
FROM outfits o
LEFT JOIN outfit_items oi ON oi.outfit_id = o.outfit_id
LEFT JOIN clothing_items ci ON ci.item_id = oi.item_id
LEFT JOIN categories c ON c.category_id = ci.category_id
LEFT JOIN occasions oc ON oc.occasion_id = o.occasion_id
WHERE o.user_id = 2
    -- AND o.occasion_id = 1
GROUP BY o.outfit_id, o.title, oc.name
-- HAVING COUNT(DISTINCT c.category_id) >= 3
ORDER BY times_worn DESC, o.title ASC;
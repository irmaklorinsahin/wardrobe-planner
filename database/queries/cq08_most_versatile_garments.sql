SELECT
    ci.item_id,
    ci.name,
    COUNT(DISTINCT o.outfit_id) AS outfit_count,
    COUNT(DISTINCT oc.occasion_id) AS occasion_count,
    DENSE_RANK() OVER (
        ORDER BY COUNT(DISTINCT o.outfit_id) DESC
    ) AS versatility_rank
FROM outfit_items oi
JOIN outfits o ON o.outfit_id = oi.outfit_id
JOIN clothing_items ci ON ci.item_id = oi.item_id
LEFT JOIN occasions oc ON oc.occasion_id = o.occasion_id
WHERE o.user_id = 2
    AND o.is_saved = TRUE
    AND o.is_archived = FALSE
GROUP BY ci.item_id, ci.name
HAVING COUNT(DISTINCT o.outfit_id) >= 2
ORDER BY versatility_rank, ci.name;
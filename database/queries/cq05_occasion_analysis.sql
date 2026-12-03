/* CQ 05 | occasion analysis | demo user 2 */
WITH current_outfits AS (
    SELECT COALESCE(occasion_id, 0) AS occ_key,
           COUNT(*) AS outfit_count,
           COUNT(*) FILTER (WHERE is_favorite)::numeric / COUNT(*) AS favorite_ratio
    FROM outfits
    WHERE user_id = 2 AND is_saved AND NOT is_archived
    GROUP BY COALESCE(occasion_id, 0)
), historical_wears AS (
    SELECT COALESCE(w.occasion_id, 0) AS occ_key, COUNT(*) AS wears
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = 2
    GROUP BY COALESCE(w.occasion_id, 0)
), outfit_values AS (
    SELECT oi.outfit_id,
           CASE WHEN BOOL_AND(ci.purchase_price IS NOT NULL)
                THEN SUM(ci.purchase_price) END AS outfit_value
    FROM outfit_items oi
    JOIN clothing_items ci USING (item_id)
    JOIN outfits o USING (outfit_id)
    WHERE o.user_id = 2
    GROUP BY oi.outfit_id
), outfit_wears AS (
    SELECT w.outfit_id, COUNT(*) AS wear_count
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = 2
    GROUP BY w.outfit_id
), costs AS (
    SELECT COALESCE(o.occasion_id, 0) AS occ_key,
           AVG(v.outfit_value / NULLIF(w.wear_count, 0)) AS avg_cost_per_wear
    FROM outfits o
    JOIN outfit_values v USING (outfit_id)
    JOIN outfit_wears w USING (outfit_id)
    WHERE o.user_id = 2
    GROUP BY COALESCE(o.occasion_id, 0)
), combined AS (
    SELECT COALESCE(c.occ_key, h.occ_key, k.occ_key) AS occ_key,
           c.outfit_count, c.favorite_ratio, h.wears, k.avg_cost_per_wear
    FROM current_outfits c
    FULL OUTER JOIN historical_wears h ON h.occ_key = c.occ_key
    FULL OUTER JOIN costs k ON k.occ_key = COALESCE(c.occ_key, h.occ_key)
), visible_occasions AS (
    SELECT occasion_id AS occ_key, name, is_active
    FROM occasions WHERE user_id IS NULL OR user_id = 2
    UNION ALL
    SELECT 0, 'Unclassified', NULL::boolean
)
SELECT v.occ_key AS occasion_id, v.name AS occasion,
       v.is_active, COALESCE(c.outfit_count, 0) AS outfit_count,
       ROUND(COALESCE(c.favorite_ratio, 0), 4) AS favorite_ratio,
       COALESCE(c.wears, 0) AS wears,
       ROUND(c.avg_cost_per_wear, 2) AS avg_cost_per_wear,
       RANK() OVER (ORDER BY COALESCE(c.wears, 0) DESC) AS wear_rank
FROM visible_occasions v
LEFT JOIN combined c USING (occ_key)
ORDER BY wear_rank, LOWER(v.name), v.occ_key;

/* CQ 10 | daily history | demo user 2 */
WITH history AS (
    SELECT w.wear_id, o.outfit_id, o.title, o.is_archived,
           w.worn_date, COALESCE(oc.name, 'Unclassified') AS occasion,
           w.notes,
           LAG(w.worn_date) OVER (
               PARTITION BY w.outfit_id ORDER BY w.worn_date
           ) AS previous_worn_date
    FROM wear_logs w
    JOIN outfits o USING (outfit_id)
    LEFT JOIN occasions oc ON oc.occasion_id = w.occasion_id
    WHERE o.user_id = 2
)
SELECT *, worn_date - previous_worn_date AS gap_days
FROM history
ORDER BY worn_date DESC, outfit_id;

/* CQ 10 | monthly summary | compute LAG before grouping by month */
WITH history AS (
    SELECT o.outfit_id, o.title, w.worn_date,
           w.worn_date - LAG(w.worn_date) OVER (
               PARTITION BY w.outfit_id ORDER BY w.worn_date
           ) AS gap_days
    FROM wear_logs w JOIN outfits o USING (outfit_id)
    WHERE o.user_id = 2
)
SELECT outfit_id, title, date_trunc('month', worn_date)::date AS month,
       COUNT(*) AS wears,
       ROUND(AVG(gap_days), 2) AS avg_gap_days,
       MAX(gap_days) AS longest_gap_days
FROM history
GROUP BY outfit_id, title, date_trunc('month', worn_date)::date
ORDER BY month DESC, outfit_id;

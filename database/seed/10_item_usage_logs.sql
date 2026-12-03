/* Generate item usage records from wear logs
   and their corresponding outfit items. */

INSERT INTO item_usage_logs
    (item_id, wear_id, worn_date, is_washed)
SELECT
    oi.item_id,
    w.wear_id,
    w.worn_date,
    CASE
        WHEN w.worn_date < app_today() - 7 THEN TRUE
        ELSE FALSE
    END
FROM wear_logs AS w
JOIN outfit_items AS oi
    ON w.outfit_id = oi.outfit_id;
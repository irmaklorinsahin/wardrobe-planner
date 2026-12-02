/* Wear manifest after a clean init_db
   wear_id  outfit_id  worn_date
      1         1     app_today() minus 36 days
      2         2     app_today() minus 33 days
      3         3     app_today() minus 30 days
      4         4     app_today() minus 27 days
      5         1     app_today() minus 24 days
      6         2     app_today() minus 21 days
      7         3     app_today() minus 18 days
      8         4     app_today() minus 15 days
      9         1     app_today() minus 12 days
     10         2     app_today() minus  9 days
     11         3     app_today() minus  6 days
     12         4     app_today() minus  3 days
     13         6     app_today() minus  1 day

   Outfit 5 is a draft and has no wear records.
   Outfit 6 has a historical wear before archival.
   Each event uses a different date.
*/
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM outfits o
        WHERE o.is_saved AND NOT o.is_archived
          AND (SELECT COUNT(*) FROM outfit_items oi
               WHERE oi.outfit_id = o.outfit_id) >= 2
          AND NOT EXISTS (
              SELECT 1 FROM outfit_items oi
              JOIN clothing_items ci USING (item_id)
              WHERE oi.outfit_id = o.outfit_id
                AND (NOT ci.is_active OR ci.user_id <> o.user_id
                     OR ci.purchase_date > app_today() - 36)
          )
          AND (o.occasion_id IS NULL OR EXISTS (
              SELECT 1 FROM occasions oc WHERE oc.occasion_id = o.occasion_id
                AND oc.is_active AND (oc.user_id IS NULL OR oc.user_id = o.user_id)
          ))
    ) THEN
        RAISE EXCEPTION 'Wear seed needs a saved outfit with at least two eligible garments.';
    END IF;
END $$;

WITH eligible AS (
    SELECT o.outfit_id, o.occasion_id,
           ROW_NUMBER() OVER (ORDER BY o.outfit_id) AS position,
           COUNT(*) OVER () AS total
    FROM outfits o
    WHERE o.is_saved AND NOT o.is_archived
      AND (SELECT COUNT(*) FROM outfit_items oi
           WHERE oi.outfit_id = o.outfit_id) >= 2
      AND NOT EXISTS (
          SELECT 1 FROM outfit_items oi
          JOIN clothing_items ci USING (item_id)
          WHERE oi.outfit_id = o.outfit_id
            AND (NOT ci.is_active OR ci.user_id <> o.user_id
                 OR ci.purchase_date > app_today() - 36)
      )
      AND (o.occasion_id IS NULL OR EXISTS (
          SELECT 1 FROM occasions oc WHERE oc.occasion_id = o.occasion_id
            AND oc.is_active AND (oc.user_id IS NULL OR oc.user_id = o.user_id)
      ))
)
INSERT INTO wear_logs (outfit_id, occasion_id, worn_date, notes)
SELECT e.outfit_id, e.occasion_id, app_today() - (13 - n) * 3,
       'Sample outfit wear ' || n
FROM generate_series(1, 12) AS s(n)
JOIN eligible e ON e.position = 1 + ((n - 1) % e.total)
ORDER BY n
RETURNING wear_id, outfit_id, worn_date;

/* Historical wear before outfit 6 was archived */
INSERT INTO wear_logs (outfit_id, occasion_id, worn_date, notes)
SELECT outfit_id, occasion_id, app_today() - 1,
       'Worn before the outfit was archived'
FROM outfits
WHERE outfit_id = 6
RETURNING wear_id, outfit_id, worn_date;

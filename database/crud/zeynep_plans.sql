BEGIN;

-- CREATE: Schedule an outfit
INSERT INTO wardrobe_plans (outfit_id, planned_date, notes)
SELECT outfit_id, app_today() + 30, 'Weekend outfit'
FROM outfits
WHERE outfit_id = 1
    AND user_id = 2
    AND is_saved = TRUE
    AND is_archived = FALSE;


-- READ: List the user's plans
SELECT p.plan_id, o.title, p.planned_date, p.notes,
    CASE
        WHEN EXISTS (
            SELECT 1
            FROM wear_logs AS w
            WHERE w.outfit_id = p.outfit_id
                AND w.worn_date = p.planned_date
        ) THEN 'Worn'
        WHEN p.planned_date >= app_today() THEN 'Planned'
        ELSE 'Not worn'
    END AS status
FROM wardrobe_plans AS p
JOIN outfits AS o ON p.outfit_id = o.outfit_id
WHERE o.user_id = 2
ORDER BY p.planned_date;


-- UPDATE: Reschedule a plan
UPDATE wardrobe_plans AS p
SET planned_date = app_today() + 31
FROM outfits AS o
WHERE p.outfit_id = o.outfit_id
    AND o.user_id = 2
    AND p.outfit_id = 1
    AND p.planned_date = app_today() + 30;


-- DELETE: Cancel a future plan
DELETE FROM wardrobe_plans AS p
USING outfits AS o
WHERE p.outfit_id = o.outfit_id
    AND o.user_id = 2
    AND p.outfit_id = 1
    AND p.planned_date = app_today() + 31;


-- UPDATE: Mark a garment as washed
UPDATE item_usage_logs AS l
SET is_washed = TRUE
FROM clothing_items AS c
WHERE l.item_id = c.item_id
    AND c.user_id = 3
    AND l.item_id = 6
    AND l.is_washed = FALSE;

ROLLBACK;
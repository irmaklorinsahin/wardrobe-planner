-- Plan IDs after init_db:
-- 1: Everyday Casual, today - 12 (School outfit)
-- 2: Everyday Casual, today - 5  (Daily outfit)
-- 3: Spring Layers, today - 9   (Dinner)
-- 4: Spring Layers, today - 1   (Meeting)
-- 5: Everyday Casual, today     (Casual outfit)
-- 6: Spring Layers, today + 2   (Shopping)
-- 7: Everyday Casual, today + 5 (School)
-- 8: Spring Layers, today + 7   (Weekend plan)

INSERT INTO wardrobe_plans
    (outfit_id, planned_date, notes)
VALUES
    (1, app_today() - 12, 'School outfit'),
    (1, app_today() - 5, 'Daily outfit'),
    (2, app_today() - 9, 'Dinner'),
    (2, app_today() - 1, 'Meeting'),
    (1, app_today(), 'Casual outfit'),
    (2, app_today() + 2, 'Shopping'),
    (1, app_today() + 5, 'School'),
    (2, app_today() + 7, 'Weekend plan');
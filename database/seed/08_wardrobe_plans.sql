INSERT INTO wardrobe_plans
    (outfit_id, planned_date, notes)
VALUES
    (1, app_today() - 10, 'School outfit'),
    (1, app_today() - 5, 'Daily outfit'),
    (2, app_today() - 3, 'Dinner'),
    (2, app_today() - 1, 'Meeting'),
    (1, app_today(), 'Casual outfit'),
    (2, app_today() + 2, 'Shopping'),
    (1, app_today() + 5, 'School'),
    (2, app_today() + 7, 'Weekend plan');
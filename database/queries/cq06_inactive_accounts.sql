-- CQ-06  Inactive account clean-up list                          [Irmak Lorin Şahin]
-- FR-03 (Admin only). Tables: users, user_profiles, clothing_items, outfits.
--
-- Regular users who registered more than 30 days ago and never added a garment
-- or an outfit. These are candidates for an Admin follow-up or for deletion.
-- NOT EXISTS only tests whether such rows exist; no wardrobe content is returned.
-- "Today" is app_today() (Europe/Istanbul), the same as in the rest of the project.

SELECT
    u.username,
    u.email,
    to_char(u.created_at AT TIME ZONE 'Europe/Istanbul', 'YYYY-MM-DD') AS registered_on,
    app_today() - (u.created_at AT TIME ZONE 'Europe/Istanbul')::date   AS account_age_days,
    ( CASE WHEN NULLIF(btrim(p.bio), '') IS NOT NULL THEN 1 ELSE 0 END
    + CASE WHEN p.preferred_style IS NOT NULL         THEN 1 ELSE 0 END
    + CASE WHEN p.top_size        IS NOT NULL         THEN 1 ELSE 0 END
    + CASE WHEN p.shoe_size       IS NOT NULL         THEN 1 ELSE 0 END
    ) * 100 / 4 AS profile_completeness_pct
FROM users u
LEFT JOIN user_profiles p ON p.user_id = u.user_id
WHERE u.role = 'user'
  AND (u.created_at AT TIME ZONE 'Europe/Istanbul')::date < app_today() - 30
  AND NOT EXISTS (SELECT 1 FROM clothing_items ci WHERE ci.user_id = u.user_id)
  AND NOT EXISTS (SELECT 1 FROM outfits o        WHERE o.user_id  = u.user_id)
ORDER BY u.created_at;

-- CQ-01  Monthly registration and profile completeness report   [Irmak Lorin Şahin]
-- FR-03 (Admin only). Tables: users, user_profiles. No wardrobe data is returned.
--
-- Profile completeness = how many of bio, preferred_style, top_size, shoe_size
-- are filled in, divided by 4 (shown as a percentage: 0, 25, 50, 75 or 100).
-- LEFT JOIN keeps an account even if its profile row were missing (it counts as 0%).


-- (a) Per month and role: new accounts, average completeness, running total
SELECT
    to_char(s.month, 'YYYY-MM')                 AS month,
    s.role,
    COUNT(*)                                    AS new_accounts,
    ROUND(AVG(s.completeness_pct), 1)           AS avg_completeness_pct,
    SUM(COUNT(*)) OVER (ORDER BY s.month)       AS cumulative_accounts
FROM (
    SELECT
        u.user_id,
        u.role,
        date_trunc('month', u.created_at AT TIME ZONE 'Europe/Istanbul') AS month,
        ( CASE WHEN NULLIF(btrim(p.bio), '') IS NOT NULL THEN 1 ELSE 0 END
        + CASE WHEN p.preferred_style IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p.top_size        IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p.shoe_size       IS NOT NULL         THEN 1 ELSE 0 END
        ) * 100.0 / 4 AS completeness_pct
    FROM users u
    LEFT JOIN user_profiles p ON p.user_id = u.user_id
) s
GROUP BY s.month, s.role
ORDER BY s.month, s.role;


-- (b) Regular users whose profile completeness is below the average of all regular users
--     (nested subquery computes the average; admins are left out of both sides)
SELECT
    s.username,
    to_char(s.created_at AT TIME ZONE 'Europe/Istanbul', 'YYYY-MM-DD') AS registered_on,
    s.completeness_pct,
    concat_ws(', ',
        CASE WHEN NULLIF(btrim(s.bio), '') IS NULL THEN 'bio' END,
        CASE WHEN s.preferred_style IS NULL         THEN 'preferred_style' END,
        CASE WHEN s.top_size        IS NULL         THEN 'top_size' END,
        CASE WHEN s.shoe_size       IS NULL         THEN 'shoe_size' END
    ) AS missing_fields
FROM (
    SELECT
        u.username, u.created_at,
        p.bio, p.preferred_style, p.top_size, p.shoe_size,
        ( CASE WHEN NULLIF(btrim(p.bio), '') IS NOT NULL THEN 1 ELSE 0 END
        + CASE WHEN p.preferred_style IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p.top_size        IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p.shoe_size       IS NOT NULL         THEN 1 ELSE 0 END
        ) * 100 / 4 AS completeness_pct
    FROM users u
    LEFT JOIN user_profiles p ON p.user_id = u.user_id
    WHERE u.role = 'user'
) s
WHERE s.completeness_pct < (
    SELECT AVG(
        ( CASE WHEN NULLIF(btrim(p2.bio), '') IS NOT NULL THEN 1 ELSE 0 END
        + CASE WHEN p2.preferred_style IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p2.top_size        IS NOT NULL         THEN 1 ELSE 0 END
        + CASE WHEN p2.shoe_size       IS NOT NULL         THEN 1 ELSE 0 END
        ) * 100.0 / 4 )
    FROM users u2
    LEFT JOIN user_profiles p2 ON p2.user_id = u2.user_id
    WHERE u2.role = 'user'
)
ORDER BY s.completeness_pct, s.created_at;

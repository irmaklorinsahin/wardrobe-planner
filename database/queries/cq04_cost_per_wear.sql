/* CQ-04: Cost per wear and underused garments */

WITH params AS (
    SELECT
        2 AS user_id,
        FALSE AS only_underused,
        FALSE AS include_inactive
),

recent_wears AS (
    SELECT
        item_id,
        COUNT(*) AS recent_count
    FROM item_usage_logs
    WHERE worn_date >= app_today() - 90
    GROUP BY item_id
),

lifetime_wears AS (
    SELECT
        item_id,
        COUNT(*) AS lifetime_count,
        MAX(worn_date) AS last_worn
    FROM item_usage_logs
    GROUP BY item_id
)

SELECT
    c.item_id,
    c.name,
    cat.name AS category,
    c.purchase_price,

    COALESCE(r.recent_count, 0) AS recent_wears,
    COALESCE(l.lifetime_count, 0) AS lifetime_wears,

    ROUND(
        c.purchase_price / NULLIF(l.lifetime_count, 0),
        2
    ) AS cost_per_wear,

    l.last_worn,
    app_today() - l.last_worn AS days_since_last_wear,

    CASE
        WHEN c.is_active
            AND COALESCE(r.recent_count, 0) < 2
            AND COALESCE(
                c.purchase_date, c.created_at::date
            ) <= app_today() - 90
        THEN TRUE
        ELSE FALSE
    END AS is_underused

FROM clothing_items AS c

JOIN categories AS cat
    ON c.category_id = cat.category_id

LEFT JOIN recent_wears AS r
    ON c.item_id = r.item_id

LEFT JOIN lifetime_wears AS l
    ON c.item_id = l.item_id

CROSS JOIN params AS prm

WHERE c.user_id = prm.user_id
    AND (
        (prm.only_underused AND c.is_active
            AND COALESCE(r.recent_count, 0) < 2
            AND COALESCE(
                c.purchase_date, c.created_at::date
            ) <= app_today() - 90)
        OR
        (NOT prm.only_underused
            AND (c.is_active OR prm.include_inactive))
    )

ORDER BY cost_per_wear DESC NULLS LAST;
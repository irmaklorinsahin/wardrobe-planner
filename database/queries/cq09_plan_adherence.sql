WITH monthly_plans AS (
    SELECT
        date_trunc('month', p.planned_date)::date AS month,
        COUNT(*) AS total_plans,
        COUNT(*) FILTER (
            WHERE w.wear_id IS NOT NULL
        ) AS completed_plans

    FROM wardrobe_plans AS p

    JOIN outfits AS o
        ON p.outfit_id = o.outfit_id

    LEFT JOIN wear_logs AS w
        ON p.outfit_id = w.outfit_id
        AND p.planned_date = w.worn_date

    WHERE o.user_id = 2
        AND p.planned_date < app_today()

    GROUP BY date_trunc('month', p.planned_date)::date
),

unplanned_wears AS (
    SELECT
        date_trunc('month', w.worn_date)::date AS month,
        COUNT(*) AS unplanned_count

    FROM wear_logs AS w

    JOIN outfits AS o
        ON w.outfit_id = o.outfit_id

    WHERE o.user_id = 2
        AND NOT EXISTS (
            SELECT 1
            FROM wardrobe_plans AS p
            WHERE p.outfit_id = w.outfit_id
                AND p.planned_date = w.worn_date
        )

    GROUP BY date_trunc('month', w.worn_date)::date
)

SELECT
    COALESCE(m.month, u.month) AS month,
    COALESCE(m.total_plans, 0) AS total_plans,
    COALESCE(m.completed_plans, 0) AS completed_plans,

    ROUND(
        100.0 * m.completed_plans
        / NULLIF(m.total_plans, 0),
        2
    ) AS adherence_percentage,

    COALESCE(u.unplanned_count, 0) AS unplanned_wears

FROM monthly_plans AS m

FULL OUTER JOIN unplanned_wears AS u
    ON m.month = u.month

ORDER BY month;
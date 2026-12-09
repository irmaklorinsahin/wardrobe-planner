"""Faker data for wardrobe_plans and item_usage_logs (FR-10, FR-11, FR-12)   [Zeynep Yalçın]

M2 plan (section 7):
  wardrobe_plans   600: random saved outfits on dates from 60 days ago to 30 days
                   ahead; about 400 past plans and 200 future plans
  item_usage_logs  ~6,000 (NFR-05): one row per garment of every wear that Dilem's
                   seed_wear_logs inserted, with the same worn_date and wear_id;
                   older rows washed, the most recent ones unwashed;
                   some garments are never worn (for FR-12 underused garments)

Rules to respect:
  plans: one plan per outfit per day -> check and add to ctx.plan_days
  usage: one row per garment per day and trigger T2 (worn_date not in the future,
         not before the garment's purchase_date). Dilem already checks both when she
         picks the day of a wear and reserves the days in ctx.usage_days, so you can
         insert one row for every garment of every generated wear without checking again.
         common.outfit_garments(ctx.cur, outfit_ids) gives the garments of the outfits.

Order: seed_plans runs before Dilem's seed_wear_logs (she matches about half of the
past plans), seed_usage_logs runs right after it.
"""
from datetime import timedelta

from .common import fetch_rows, insert_many


def seed_plans(ctx):
    """Phase 1: about 600 plans for saved outfits of the generated users."""

    users = {
        user.user_id: user.registered.date()
        for user in ctx.regular_users()
    }

    if not users:
        return {"wardrobe_plans": 0}

    outfits = fetch_rows(ctx.cur, """
        SELECT outfit_id, user_id
        FROM outfits
        WHERE user_id = ANY(%s)
          AND is_saved = TRUE
        ORDER BY outfit_id
    """, (list(users),))

    past_candidates = []
    future_candidates = []

    for outfit_id, user_id in outfits:
        for offset in range(-60, 31):

            planned_date = ctx.today + timedelta(days=offset)

            if planned_date < users[user_id]:
                continue

            if (outfit_id, planned_date) in ctx.plan_days:
                continue

            if planned_date < ctx.today:
                past_candidates.append((outfit_id, planned_date))
            else:
                future_candidates.append((outfit_id, planned_date))

    past_plans = ctx.rng.sample(
        past_candidates,
        min(400, len(past_candidates))
    )

    future_plans = ctx.rng.sample(
        future_candidates,
        min(200, len(future_candidates))
    )

    rows = past_plans + future_plans

    insert_many(
        ctx.cur,
        "wardrobe_plans",
        ("outfit_id", "planned_date"),
        rows
    )

    ctx.plan_days.update(rows)

    return {"wardrobe_plans": len(rows)}


def seed_usage_logs(ctx):
    """Phase 1: one usage row per garment of every generated wear."""

    user_ids = [
        user.user_id
        for user in ctx.regular_users()
    ]

    if not user_ids:
        return {"item_usage_logs": 0}

    wears = fetch_rows(ctx.cur, """
        SELECT
            oi.item_id,
            w.wear_id,
            w.worn_date
        FROM wear_logs AS w
        JOIN outfits AS o
            ON w.outfit_id = o.outfit_id
        JOIN outfit_items AS oi
            ON w.outfit_id = oi.outfit_id
        WHERE o.user_id = ANY(%s)
        ORDER BY w.wear_id, oi.item_id
    """, (user_ids,))

    wash_cutoff = ctx.today - timedelta(days=7)

    rows = [
        (
            item_id,
            wear_id,
            worn_date,
            worn_date < wash_cutoff
        )
        for item_id, wear_id, worn_date in wears
    ]

    insert_many(
        ctx.cur,
        "item_usage_logs",
        ("item_id", "wear_id", "worn_date", "is_washed"),
        rows
    )

    return {"item_usage_logs": len(rows)}

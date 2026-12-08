"""Faker data for occasions and wear_logs (FR-13, FR-14)          [Dilem Başhan]

The 8 global occasions are already in database/seed/ (Casual, Work, Night Out,
Formal, Sport, Travel, Date, Home).

M2 plan (section 7):
  occasions  40 in total: custom ones for about 20 generated users;
             phase 3: ~10% deactivated (is_active = FALSE), only ones already used
  wear_logs  1,500: saved outfits on dates in the last 12 months, occasion copied
             from the outfit; about half of the past plans (~200) get a matching
             wear on the planned day, so 'Worn' and 'Not worn' both appear;
             the rest of the wears are unplanned

Constraints to respect:
  occasions: name not blank; a user's own names are unique ignoring case
             (uq_occasions_user_name_lower), and must not repeat a global name
  wear_logs: one wear per outfit per day -> check and add to ctx.wear_days;
             worn_date not in the future and not before the owner registered
  and, because Zeynep turns every wear into one usage row per garment:
             worn_date not before the purchase_date of any garment of the outfit
             (trigger T2), and none of its garments already worn that day
             -> check ctx.usage_days and add (item_id, worn_date) for every garment.
             common.outfit_garments(ctx.cur, outfit_ids) gives the garments and
             purchase dates of the outfits.

Order: seed_occasions runs before the outfits are created; seed_wear_logs runs
after Zeynep's seed_plans and before her seed_usage_logs (she creates one usage
row per garment of every wear you insert).
"""
from datetime import timedelta

from .common import fetch_rows, fetch_value, insert_many, outfit_garments


def seed_occasions(ctx):
    """Phase 1: custom occasions for about 20 of ctx.regular_users()."""
    users = ctx.regular_users()
    existing = fetch_rows(ctx.cur, "SELECT user_id, LOWER(name) FROM occasions")
    needed = 40 - len(existing)
    if not users or needed <= 0:
        return {"occasions": 0}

    owners = ctx.rng.sample(users, min(20, len(users), needed))
    names_by_owner = {}
    for user_id, name in existing:
        names_by_owner.setdefault(user_id, set()).add(name)
    global_names = names_by_owner.get(None, set())
    themes = ("Book Club", "Brunch", "Campus", "Concert", "Family Dinner",
              "Gallery Visit", "Hiking", "Weekend Market")

    rows = []
    for index in range(needed):
        user_id = owners[index % len(owners)].user_id
        own_names = names_by_owner.setdefault(user_id, set())
        base = ctx.rng.choice(themes)
        name = base
        suffix = 2
        while name.lower() in own_names or name.lower() in global_names:
            name = f"{base} {suffix}"
            suffix += 1
        own_names.add(name.lower())
        description = ctx.fake.sentence(nb_words=6)
        rows.append((user_id, name, description[:255]))

    insert_many(ctx.cur, "occasions", ("user_id", "name", "description"), rows)
    return {"occasions": len(rows)}


def seed_wear_logs(ctx):
    """Fill the wear target, preferring eligible past plans for half their dates."""
    owners = {user.user_id: user for user in ctx.regular_users()}
    outfits = fetch_rows(ctx.cur, """
        SELECT o.outfit_id, o.user_id, o.occasion_id
        FROM outfits o
        WHERE o.user_id = ANY(%s) AND o.is_saved AND NOT o.is_archived
          AND NOT EXISTS (
              SELECT 1 FROM outfit_items oi JOIN clothing_items c USING (item_id)
              WHERE oi.outfit_id = o.outfit_id AND (NOT c.is_active OR c.user_id <> o.user_id)
          )
        ORDER BY o.outfit_id
    """, (list(owners),))
    needed = 1500 - fetch_value(ctx.cur, "SELECT COUNT(*) FROM wear_logs")
    if not outfits or needed <= 0:
        return {"wear_logs": 0}

    oldest = ctx.today - timedelta(days=365)
    garments = outfit_garments(ctx.cur, (outfit_id for outfit_id, _, _ in outfits))
    eligible = {}
    for outfit_id, user_id, occasion_id in outfits:
        items = garments.get(outfit_id, [])
        if len(items) >= 2:
            start = max(oldest, owners[user_id].registered.date(),
                        *(bought for _, bought in items if bought is not None))
            eligible[outfit_id] = (occasion_id, start, [item_id for item_id, _ in items])

    past_plans = sorted((oid, day) for oid, day in ctx.plan_days
                        if oid in eligible and eligible[oid][1] <= day < ctx.today)
    ctx.rng.shuffle(past_plans)
    wear_days, usage_days = set(ctx.wear_days), set(ctx.usage_days)
    rows = []

    def reserve(outfit_id, day):
        occasion_id, _, item_ids = eligible[outfit_id]
        usage = [(item_id, day) for item_id in item_ids]
        if (outfit_id, day) in wear_days or any(key in usage_days for key in usage):
            return
        rows.append((outfit_id, occasion_id, day))
        wear_days.add((outfit_id, day))
        usage_days.update(usage)

    planned_target = min(needed, (len(past_plans) + 1) // 2)
    for outfit_id, day in past_plans:
        if len(rows) >= planned_target:
            break
        reserve(outfit_id, day)

    unplanned = []
    for outfit_id, (_, start, _) in eligible.items():
        for offset in range((ctx.today - start).days + 1):
            day = start + timedelta(days=offset)
            if (outfit_id, day) not in ctx.plan_days:
                unplanned.append((outfit_id, day))
    ctx.rng.shuffle(unplanned)
    for outfit_id, day in unplanned:
        if len(rows) >= needed:
            break
        reserve(outfit_id, day)

    if len(rows) < needed:
        raise ValueError(f"Only {len(rows)} of {needed} needed wears fit the generated outfits and dates.")
    insert_many(ctx.cur, "wear_logs", ("outfit_id", "occasion_id", "worn_date"), rows)
    ctx.wear_days.update(wear_days)
    ctx.usage_days.update(usage_days)
    return {"wear_logs": len(rows)}


def deactivate_occasions(ctx):
    """Phase 3: deactivate about 10% of used custom Faker occasions."""
    owners = [user.user_id for user in ctx.regular_users()]
    used = [occasion_id for (occasion_id,) in fetch_rows(ctx.cur, """
        SELECT occasion_id FROM occasions c
        WHERE c.user_id = ANY(%s) AND c.is_active
          AND (EXISTS (SELECT 1 FROM outfits o WHERE o.occasion_id = c.occasion_id)
               OR EXISTS (SELECT 1 FROM wear_logs w WHERE w.occasion_id = c.occasion_id))
        ORDER BY occasion_id
    """, (owners,))]
    selected = ctx.rng.sample(used, (len(used) + 5) // 10)
    if not selected:
        return {"occasions": 0}
    ctx.cur.execute("UPDATE occasions SET is_active = FALSE WHERE occasion_id = ANY(%s)",
                    (selected,))
    return {"occasions": ctx.cur.rowcount}

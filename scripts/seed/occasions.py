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
from .common import fetch_rows, insert_many   # noqa: F401  (used once the TODOs are done)


def seed_occasions(ctx):
    """Phase 1: custom occasions for about 20 of ctx.regular_users()."""
    # TODO (Dilem)
    return {}


def seed_wear_logs(ctx):
    """Phase 1: about 1,500 wears of saved outfits of the generated users."""
    # TODO (Dilem): remember (outfit_id, worn_date) in ctx.wear_days
    return {}


def deactivate_occasions(ctx):
    """Phase 3: is_active = FALSE for ~10% of the custom occasions that are used."""
    # TODO (Dilem)
    return {}

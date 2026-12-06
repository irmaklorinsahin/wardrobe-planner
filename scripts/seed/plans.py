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
from .common import fetch_rows, insert_many   # noqa: F401  (used once the TODOs are done)


def seed_plans(ctx):
    """Phase 1: about 600 plans for saved outfits of the generated users."""
    # TODO (Zeynep)
    return {}


def seed_usage_logs(ctx):
    """Phase 1: one usage row per garment of every generated wear."""
    # TODO (Zeynep): SELECT the new wears with their outfit garments, then insert_many
    return {}

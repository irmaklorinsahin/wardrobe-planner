"""Shared helpers for the Faker seed (Milestone 2, section 7).

Every seed function receives one Context object (ctx):

    ctx.cur         psycopg2 cursor; all functions share ONE transaction
    ctx.fake        Faker("tr_TR") with a fixed seed, so every run gives the same data
    ctx.rng         random.Random with the same fixed seed (use it instead of random.*)
    ctx.today       app_today() from the database (Europe/Istanbul date)
    ctx.new_users   the generated accounts (filled by users.seed_users), see NewUser
    ctx.plan_days   set of (outfit_id, planned_date) already used   -> uq_plans_outfit_date
    ctx.wear_days   set of (outfit_id, worn_date) already used      -> uq_wear_logs_outfit_date
    ctx.usage_days  set of (item_id, worn_date) already used        -> uq_usage_item_date

Only the generated users (ctx.new_users) get garments, outfits, plans and wears.
The hand-counted demo accounts (user_id 1-6) are left exactly as database/seed/
creates them, so the CRUD and CQ results in the repository stay checkable
(only their garments get a photo file, see items.seed_demo_photos).
"""
import random
from dataclasses import dataclass, field
from datetime import date, datetime

from faker import Faker
from psycopg2 import sql
from psycopg2.extras import execute_values

SEED = 302


@dataclass
class NewUser:
    user_id: int
    role: str                 # 'admin' or 'user'
    registered: datetime      # created_at; nothing of this user should be dated before it


@dataclass
class Context:
    cur: object
    fake: Faker
    rng: random.Random
    today: date
    new_users: list = field(default_factory=list)
    plan_days: set = field(default_factory=set)
    wear_days: set = field(default_factory=set)
    usage_days: set = field(default_factory=set)

    def regular_users(self):
        """Generated accounts with role 'user' (admins have no wardrobe)."""
        return [u for u in self.new_users if u.role == "user"]


def make_context(cur):
    Faker.seed(SEED)
    ctx = Context(cur=cur, fake=Faker("tr_TR"), rng=random.Random(SEED),
                  today=fetch_value(cur, "SELECT app_today()"))
    ctx.plan_days = set(fetch_rows(cur, "SELECT outfit_id, planned_date FROM wardrobe_plans"))
    ctx.wear_days = set(fetch_rows(cur, "SELECT outfit_id, worn_date FROM wear_logs"))
    ctx.usage_days = set(fetch_rows(cur, "SELECT item_id, worn_date FROM item_usage_logs"))
    return ctx


def insert_many(cur, table, columns, rows, returning=None):
    """INSERT all rows with one parameterized statement (psycopg2 execute_values).

    Table and column names are fixed in our code and quoted with sql.Identifier;
    every value goes through a %s parameter. With returning="item_id" the new ids
    are returned in the same order as rows.
    """
    if not rows:
        return []
    query = sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, columns)))
    if returning:
        query += sql.SQL(" RETURNING {}").format(sql.Identifier(returning))
        return [r[0] for r in execute_values(cur, query, rows, page_size=1000, fetch=True)]
    execute_values(cur, query, rows, page_size=1000)
    return []


def outfit_garments(cur, outfit_ids):
    """{outfit_id: [(item_id, purchase_date), ...]} for the given outfits."""
    garments = {}
    for outfit_id, item_id, bought in fetch_rows(cur, """
            SELECT oi.outfit_id, oi.item_id, ci.purchase_date
              FROM outfit_items oi
              JOIN clothing_items ci ON ci.item_id = oi.item_id
             WHERE oi.outfit_id = ANY(%s)""", (list(outfit_ids),)):
        garments.setdefault(outfit_id, []).append((item_id, bought))
    return garments


def fetch_rows(cur, query, params=None):
    cur.execute(query, params)
    return [tuple(r) for r in cur.fetchall()]


def fetch_value(cur, query, params=None):
    cur.execute(query, params)
    return cur.fetchone()[0]

# FiveFits · Personal Wardrobe & Outfit Planner

BBF302E Database Systems term project (Fall 2026).

Users keep a digital wardrobe, build outfits from their own garments, plan them on a calendar,
record when they wear them and track laundry. An admin manages accounts and garment categories.

**Stack:** PostgreSQL · Python / Flask · psycopg2 with raw, parameterized SQL (no ORM) · Jinja2 · Bootstrap 5

## Team

| Member | GitHub | Tables | Complex queries |
|---|---|---|---|
| Irmak Lorin Şahin (team lead) | [@irmaklorinsahin](https://github.com/irmaklorinsahin) | users, user_profiles | CQ-01, CQ-06 |
| Can Pazarbaşı | [@canpazarbasi](https://github.com/canpazarbasi) | categories, clothing_items | CQ-02, CQ-07 |
| Hiranur Karasungur | [@hiranur223](https://github.com/hiranur223) | outfits, outfit_items | CQ-03, CQ-08 |
| Zeynep Yalçın | [@z-yyy](https://github.com/z-yyy) | wardrobe_plans, item_usage_logs | CQ-04, CQ-09 |
| Dilem Başhan | [@bashandilem](https://github.com/bashandilem) | occasions, wear_logs | CQ-05, CQ-10 |

Each member's tasks are tracked in their own GitHub issue (#7–#11). Every change goes through a
branch and a pull request; `main` is protected.

## Quick start

Full first-time instructions (PostgreSQL, `.env`, creating the database): [docs/SETUP.md](docs/SETUP.md).

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # then put your PostgreSQL password in DATABASE_URL
python -m scripts.init_db       # WARNING: drops and rebuilds everything in that database
python run.py                   # http://127.0.0.1:5000
```

The start page shows the database connection and the row count of every table.

## Repository layout

```
app/
  __init__.py        Flask app factory
  config.py          settings read from .env
  db.py              connection per request, query() / execute() helpers (raw SQL)
  routes.py          / (database status page)
  admin.py           /admin: users (role, delete), CQ-01 and CQ-06 reports
  templates/         Jinja2 templates
database/
  schema/            one CREATE TABLE file per table, numbered in foreign-key order
  seed/              sample data, same numbers as schema/
  crud/              INSERT / SELECT / UPDATE / DELETE examples per member (run in pgAdmin)
  queries/           complex queries CQ-01 … CQ-10 (run in pgAdmin)
  README.md          file naming rules and who writes what
scripts/
  init_db.py         rebuilds the database from schema/ and seed/
docs/                setup guide, Milestone 1 and 2 reports, ER diagram
run.py               starts the development server
```

## Database

Ten tables (ER diagram: [docs/er_diagram.png](docs/er_diagram.png)), created in this order by `init_db`:

| # | Table | Purpose |
|---|---|---|
| 00 | `app_today()` | "today" in Europe/Istanbul, used by date rules |
| 01 | users | accounts and roles; trigger **T1** keeps at least one admin |
| 02 | user_profiles | optional 1:1 profile (bio, style, sizes) |
| 03 | categories | global garment categories managed by the admin |
| 04 | occasions | 8 global occasions + each user's own |
| 05 | clothing_items | each user's garments |
| 06 | outfits | user-created outfits (draft / saved / favourite / archived) |
| 07 | outfit_items | which garments form each outfit (M:N) |
| 08 | wardrobe_plans | outfits planned on calendar dates |
| 09 | wear_logs | outfit wear events |
| 10 | item_usage_logs | garment usage per wear, laundry flag; trigger **T2** checks dates |

Integrity rules that must always hold are enforced in the database (PK, FK actions, UNIQUE, CHECK,
two triggers); rules that depend on the logged-in user are checked in Flask inside the same transaction.

## Complex queries

| Query | Purpose | Owner | File |
|---|---|---|---|
| CQ-01 | Monthly registration and profile completeness report | Irmak | `cq01_registration_profile_report.sql` |
| CQ-02 | Brand analysis | Can | `cq02_brand_analysis.sql` |
| CQ-03 | Outfit composition and usage overview | Hiranur | |
| CQ-04 | Cost per wear and underused garments | Zeynep | |
| CQ-05 | Occasion analysis and ranking | Dilem | |
| CQ-06 | Inactive account clean-up list | Irmak | `cq06_inactive_accounts.sql` |
| CQ-07 | Wardrobe breakdown by category and season | Can | `cq07_wardrobe_breakdown.sql` |
| CQ-08 | Most versatile garments | Hiranur | |
| CQ-09 | Plan adherence report | Zeynep | |
| CQ-10 | Outfit wear history and wear gaps | Dilem | |

All files are in `database/queries/`. Open one in pgAdmin's Query Tool and run one statement at a time.

## Milestones

| Milestone | Content | Due |
|---|---|---|
| M1 | Requirements | done |
| M2 | Database design (ER diagram, relational schema) | done |
| TA meeting | Tables, sample data, CRUD and complex queries in SQL | Dec 4 |
| M3 | Flask pages running the SQL, progress report | Dec 11 |
| M4 | Final application and report | Dec 22 |

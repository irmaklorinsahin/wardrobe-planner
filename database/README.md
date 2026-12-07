# database/ — who writes what

Every member writes **their own files** and commits them **with their own GitHub account**.
Nobody edits another member's file, so there are no merge conflicts and the commit
history shows each person's work.

## Folders

| Folder | What goes in it | Run by |
|---|---|---|
| `schema/` | one `CREATE TABLE` file per table (PK, FK, CHECK, UNIQUE, indexes, triggers) | `python -m scripts.init_db` |
| `seed/` | sample data: one `INSERT` file per table, same number as the schema file | `python -m scripts.init_db` |
| `crud/` | one file per member: at least one INSERT, SELECT, UPDATE and DELETE on your tables | by hand in pgAdmin |
| `queries/` | your complex queries from Milestone 2 (CQ-xx) | by hand in pgAdmin |

## File names = foreign-key order

`init_db` runs the files **in name order**, so a table is created after the tables it references.
Use exactly these names:

| # | Table | Owner | References |
|---|---|---|---|
| 00 | `app_today()` function | Irmak | – |
| 01 | users (+ trigger T1, `user_today()` function) | Irmak | – |
| 02 | user_profiles | Irmak | users |
| 03 | categories | Can | – |
| 04 | occasions | Dilem | users |
| 05 | clothing_items | Can | users, categories |
| 06 | outfits | Hiranur | users, occasions |
| 07 | outfit_items | Hiranur | outfits, clothing_items |
| 08 | wardrobe_plans | Zeynep | outfits |
| 09 | wear_logs | Dilem | outfits, occasions |
| 10 | item_usage_logs (+ trigger T2) | Zeynep | clothing_items, wear_logs |

Example for Can: `schema/03_categories.sql`, `schema/05_clothing_items.sql`,
`seed/03_categories.sql`, `seed/05_clothing_items.sql`, `crud/can_items.sql`,
`queries/cq02_brand_analysis.sql`, `queries/cq07_wardrobe_breakdown.sql`.

Look at Irmak's `01_users.sql` / `02_user_profiles.sql` files as the example to follow.

## Rules for sample data (`seed/`)

- After `init_db`, ids start at 1 in insert order. Owners you can use: **user_id 2–6** (1 is the admin).
- If your table references someone else's table, only use ids that their seed file creates
  (e.g. `category_id` 1..N from `seed/03_categories.sql`). Write those ids in a comment at the top
  of your seed file so the next person knows them.
- Data must satisfy every constraint — if `init_db` stops with an error, it prints the file name.
- 5–15 realistic rows per table is enough for the TA meeting.

## How to test your files

```powershell
python -m scripts.init_db
```
**Warning:** this deletes everything in the database named in your `.env` first.

It rebuilds the whole database from all files and prints the row count of each table.
Then open `http://127.0.0.1:5000` (`python run.py`) — your tables appear on the status page.
Run your `crud/` and `queries/` files in pgAdmin (Query Tool): select and run one statement at a time, because F5 on the whole file only shows the last result.

## Workflow: branch → pull request → main

Nobody pushes directly to `main`. For every piece of work:

```powershell
git switch main
git pull
git switch -c yourname/topic        # e.g. dilem/wear_logs
# write your files, then test with: python -m scripts.init_db
git add database
git commit -m "Add wear_logs table and sample data"
git push -u origin yourname/topic
```

Then open a pull request on GitHub and write `Refs #<issue number>` in the description.
Irmak checks that `init_db` runs and merges it with **Create a merge commit** (not squash).

If your table references another table, wait until that table is merged into `main`
before you test and open your pull request. If you already have a branch, get the
new files with `git pull origin main`. Never remove a foreign key to get around it.

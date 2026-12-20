# Final Validation of My FiveFits Contributions

19 December 2026 · `dilem/final-validation` · Based on `origin/main` at commit `520d4b9`.

I completed the final checks for my occasions and wear history features. All 13 tests passed without failures or skips. My two tables reached their planned row counts, and all 20 SQL performance measurements remained below 200 ms.

## PostgreSQL Tests

[Test output](tests.txt) · [Integration tests](../../tests/dilem/test_wear_integration_postgres.py)

I ran the following command against a separate PostgreSQL test database:

```sh
TEST_DATABASE_URL=postgresql:///fivefits_dilem_test_fv219 .venv/bin/python -m unittest discover -s tests/dilem -v
```

The suite completed in 2.212 seconds. It included eight integration tests, three analytics regression tests and two wear regression tests.

In the integration tests, I used the actual `plans.create_usage_logs_for_wear` function and the T2 trigger from the project schema. I verified that recording an outfit wear copied its occasion and created one usage record per garment with the same wear date.

I also checked the following cases:

- Recording the same outfit twice on the same day returned HTTP 409.
- Recording another outfit containing a garment already worn that day returned HTTP 409.
- Two concurrent requests for outfits 1 and 2 resulted in one successful request and one conflict: HTTP 302 and 409. Only one wear and three usage records were added.
- Attempts to record another user's outfit or edit/delete another user's wear returned HTTP 403.
- Draft outfits, archived outfits and outfits containing inactive garments were rejected with HTTP 409.
- Future dates and dates before a garment's purchase were rejected with HTTP 400. Direct usage updates were also rejected by T2 with SQLSTATE `WP409`.
- A user in Kiritimati could record their current date even when it was one day ahead of Istanbul. When necessary, the test fixed only the Istanbul reference date to reproduce this boundary.

For the rollback test, I called the real usage function and then deliberately raised `WP409` after three usage records had been inserted. Both tables returned to their previous contents.

I verified that editing notes preserved the wear date, occasion and usage records. Deleting a wear removed its usage records through `ON DELETE CASCADE`. I also confirmed that recording a planned outfit changed its calendar status from `Planned` to `Worn`.

The two existing wear regression tests use replacement functions. The new integration suite provides the checks with the actual team function and trigger.

## Full Team Seed Validation

[Initialization and seed output](seed.txt) · [Audit SQL](audit.sql) · [Audit results](audit.txt)

I ran the complete team seed in a separate database and compared the actual row counts with the M2 targets.

| Table | M2 target | Actual | Difference |
|---|---:|---:|---:|
| users | 50 | 50 | 0 |
| user_profiles | 50 | 50 | 0 |
| categories | 12 | 12 | 0 |
| occasions | 40 | 40 | 0 |
| clothing_items | 1,000 | 975 | −25 |
| outfits | 300 | 281 | −19 |
| outfit_items | 1,200 | 1,112 | −88 |
| wardrobe_plans | 600 | 600 | 0 |
| wear_logs | 1,500 | 1,500 | 0 |
| item_usage_logs | 6,000 | 6,001 | +1 |

Both tables under my responsibility reached their targets: 40 occasions and 1,500 wear records.

I confirmed that all 13 demo occasions and 13 demo wears were preserved, including every column. The seed added 27 occasions and 1,487 wears. Of the 400 past Faker plans, 200 had a matching outfit wear on the planned date. The demo data had two matches among four past plans.

The generated wear dates ranged from 19 December 2025 to 19 December 2026. My audit found no incorrect occasion snapshots, dates before registration or purchase, future dates, or repeated garment/day combinations.

I compared the expected and actual `(wear_id, item_id, worn_date)` records in both directions using `EXCEPT ALL`. All 1,500 wears were covered, with no missing or extra usage records.

The seed deactivated occasion 33, which belongs to generated regular user 44. This occasion was referenced by one outfit and four wears.

The differences in the other team tables are recorded above for the final report. I did not change their generators to force the counts to match the approximate M2 targets.

## NFR-05 Performance Measurements

[Benchmark script](benchmark.py) · [Parameters, SQL and raw plans](explain.txt)

I measured the queries against the complete seed using an Apple M4 computer with 16 GiB RAM, macOS 15.7.4 and PostgreSQL 19.0 Homebrew. The database time zone was `Europe/Istanbul`.

I ran `ANALYZE` before the measurements and used the application's SQL constants with user IDs passed through psycopg2 parameters.

I included demo user 2 and users 12, 40 and 44, who had the highest wear counts. CQ-02 included all categories. For CQ-04, I used the user's current date with both optional filters disabled.

| User | Garments / outfits / wears | CQ-02 | CQ-04 | CQ-05 | CQ-10 daily | CQ-10 monthly |
|---|---|---:|---:|---:|---:|---:|
| 2, demo | 5 / 2 / 6 | 2.679 | 0.773 | 0.704 | 0.073 | 0.268 |
| 12 | 28 / 10 / 80 | 1.552 | 0.530 | 0.835 | 0.321 | 0.188 |
| 40 | 28 / 10 / 76 | 1.221 | 0.520 | 0.820 | 0.374 | 0.218 |
| 44 | 22 / 10 / 73 | 1.196 | 0.376 | 0.680 | 0.268 | 0.163 |

All values are SQL execution times in milliseconds, reported by `EXPLAIN (ANALYZE, BUFFERS)`. Each value comes from one execution.

All 20 measurements were below the 200 ms target. The highest execution time was 2.679 ms. These results exclude planning time, HTTP processing and page rendering. I did not measure wardrobe filtering or latency under concurrent load in this benchmark.

### Reproducing the Seed Audit and Benchmark

I used `fivefits_dilem_seed_fv219` for the seed checks. I removed both temporary validation databases after completing the work. I did not use or rebuild my personal `wardrobe_planner` database.

The following commands require a separate, disposable database because `init_db` rebuilds its public schema:

```sh
set -e
createdb fivefits_dilem_seed_fv219
export DATABASE_URL=postgresql:///fivefits_dilem_seed_fv219
.venv/bin/python -m scripts.init_db
psql -X -v ON_ERROR_STOP=1 "$DATABASE_URL" -c 'CREATE SCHEMA audit; CREATE TABLE audit.occasions AS TABLE occasions; CREATE TABLE audit.wear_logs AS TABLE wear_logs'
.venv/bin/python -m scripts.seed
psql -X -v ON_ERROR_STOP=1 "$DATABASE_URL" -f docs/dilem/audit.sql -c ANALYZE
PYTHONPATH=. .venv/bin/python docs/dilem/benchmark.py
```

## Routes I Implemented

All paths below use the `/occasions` prefix. The view functions are defined in `app/occasions.py`.

| Path | HTTP | View | FR | Database operation | Status |
|---|---|---|---|---|---|
| / | GET | index | FR-13 | Select global and personal occasions | Implemented |
| /global | GET | global_index | FR-13 | Select global occasions for admins | Implemented |
| /add | GET, POST | add | FR-13 | Validate the name and insert a personal occasion | Implemented |
| /global/add | GET, POST | add_global | FR-13 | Validate the name and insert a global occasion | Implemented |
| /&lt;occasion_id&gt;/edit | GET, POST | edit | FR-13 | Select and update the name and description | Implemented |
| /&lt;occasion_id&gt;/{deactivate,reactivate,delete} | POST | change | FR-13 | Lock the occasion, update its status or delete it | Implemented |
| /analytics | GET | analytics | FR-15 | Run CQ-05 aggregates and ranking | Implemented |
| /wears | GET | wears | FR-14, FR-15 | Select outfits and run CQ-10 daily/monthly queries | Implemented |
| /wears | POST | record_wear | FR-14 | Lock the outfit and insert wear and usage records in one transaction | Implemented |
| /wears/&lt;wear_id&gt;/{notes,delete} | POST | change_wear | FR-14 | Update notes or delete the wear with cascading usage cleanup | Implemented |

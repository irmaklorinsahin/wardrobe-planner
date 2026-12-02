/* Wear manifest after a clean init_db
   wear_id  outfit_id  worn_date
      1         1     app_today() minus 36 days
      2         2     app_today() minus 33 days
      3         3     app_today() minus 30 days
      4         4     app_today() minus 27 days
      5         1     app_today() minus 24 days
      6         2     app_today() minus 21 days
      7         3     app_today() minus 18 days
      8         4     app_today() minus 15 days
      9         1     app_today() minus 12 days
     10         2     app_today() minus  9 days
     11         3     app_today() minus  6 days
     12         4     app_today() minus  3 days
     13         6     app_today() minus  1 day

   Outfit 5 is a draft and has no wear records.
   Outfit 6 has a historical wear before archival.
   Each event uses a different date.
*/

INSERT INTO wear_logs (outfit_id, occasion_id, worn_date, notes)
VALUES
    (1, 1, app_today() - 36, 'Sample outfit wear 1'),
    (2, 9, app_today() - 33, 'Sample outfit wear 2'),
    (3, 2, app_today() - 30, 'Sample outfit wear 3'),
    (4, 3, app_today() - 27, 'Sample outfit wear 4'),
    (1, 1, app_today() - 24, 'Sample outfit wear 5'),
    (2, 9, app_today() - 21, 'Sample outfit wear 6'),
    (3, 2, app_today() - 18, 'Sample outfit wear 7'),
    (4, 3, app_today() - 15, 'Sample outfit wear 8'),
    (1, 1, app_today() - 12, 'Sample outfit wear 9'),
    (2, 9, app_today() - 9, 'Sample outfit wear 10'),
    (3, 2, app_today() - 6, 'Sample outfit wear 11'),
    (4, 3, app_today() - 3, 'Sample outfit wear 12'),
    (6, 6, app_today() - 1, 'Worn before the outfit was archived');

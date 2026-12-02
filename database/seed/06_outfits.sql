-- Uses user IDs 2, 3 and 6 from 01_users.sql.
-- Uses occasion IDs 1, 2, 3, 6, 9 and 13 from 04_occasions.sql.

-- Outfit IDs after init_db
--   1 Everyday Casual  (user 2) items 1, 3, 5     saved, favorite
--   2 Spring Layers    (user 2) items 2, 3, 4     saved
--   3 Office Look      (user 3) items 6, 7, 9     saved, favorite
--   4 Evening Look     (user 3) items 8, 9, 10    saved
--   5 Weekend Casual   (user 6) items 11, 12, 14  draft
--   6 Winter Layers    (user 6) items 12, 13      archived
INSERT INTO outfits
    (user_id, occasion_id, title, description,
     is_saved, is_favorite, is_archived)
VALUES
    (2, 1, 'Everyday Casual', 'Basic tee and jeans',
     TRUE, TRUE, FALSE),
    (2, 9, 'Spring Layers', 'Cardigan and trench coat',
     TRUE, FALSE, FALSE),
    (3, 2, 'Office Look', 'Shirt and tailored pants',
     TRUE, TRUE, FALSE),
    (3, 3, 'Evening Look', 'Black dress and loafers',
     TRUE, FALSE, FALSE),
    (6, 13, 'Weekend Casual', 'Polo shirt and jeans',
     FALSE, FALSE, FALSE),
    (6, 6, 'Winter Layers', 'Jeans and bomber jacket',
     TRUE, FALSE, TRUE);
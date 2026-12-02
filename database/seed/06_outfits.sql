-- Uses user IDs 2, 3 and 6 from 01_users.sql.
-- Uses occasion IDs 1, 2, 3, 6, 9 and 13 from 04_occasions.sql.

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
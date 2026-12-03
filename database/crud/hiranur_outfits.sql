BEGIN;

-- Create an outfit
INSERT INTO outfits (user_id, title, description, is_saved)
VALUES (2, 'Daily Look', 'Simple everyday outfit', TRUE)
RETURNING outfit_id, title, is_saved;

-- Add a clothing item to an outfit
INSERT INTO outfit_items (outfit_id, item_id)
VALUES (1, 2)
RETURNING outfit_id, item_id;

-- List user's outfits
SELECT outfit_id, title, description,
       is_saved, is_favorite, is_archived
FROM outfits
WHERE user_id = 2
ORDER BY outfit_id;

-- List clothing items in an outfit
SELECT o.title, ci.item_id, ci.name, ci.color
FROM outfits o
JOIN outfit_items oi ON o.outfit_id = oi.outfit_id
JOIN clothing_items ci ON oi.item_id = ci.item_id
WHERE o.outfit_id = 1 AND o.user_id = 2;

-- Update outfit details
UPDATE outfits
SET title = 'Updated Spring Look',
    description = 'Cardigan, jeans and trench coat'
WHERE outfit_id = 2 AND user_id = 2
RETURNING outfit_id, title, description;

-- Mark an outfit as favorite
UPDATE outfits
SET is_saved = TRUE,
    is_favorite = TRUE
WHERE outfit_id = 2 AND user_id = 2
RETURNING outfit_id, is_saved, is_favorite;

-- Archive an outfit
UPDATE outfits
SET is_archived = TRUE,
    is_favorite = FALSE
WHERE outfit_id = 2 AND user_id = 2
RETURNING outfit_id, is_archived, is_favorite;

-- Remove a clothing item from an outfit
DELETE FROM outfit_items
WHERE outfit_id = 1 AND item_id = 2
RETURNING outfit_id, item_id;

-- Delete the newly created outfit
DELETE FROM outfits
WHERE user_id = 2 AND title = 'Daily Look'
RETURNING outfit_id, title;

ROLLBACK;

-- Rejected examples, run separately after ROLLBACK

-- Favorite outfit must be saved
INSERT INTO outfits (user_id, title, is_saved, is_favorite)
VALUES (2, 'Invalid Outfit', FALSE, TRUE);

-- Archived outfit cannot be favorite
UPDATE outfits
SET is_archived = TRUE
WHERE outfit_id = 1;

-- Duplicate clothing item in the same outfit
INSERT INTO outfit_items (outfit_id, item_id)
VALUES (1, 1);

-- Invalid clothing item reference
INSERT INTO outfit_items (outfit_id, item_id)
VALUES (1, -1);
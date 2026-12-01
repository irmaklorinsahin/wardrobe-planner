BEGIN;

INSERT INTO clothing_items
    (user_id, category_id, name, color, brand, season, purchase_price, purchase_date)
VALUES
    (2, 7, 'Black Denim Jacket', 'Black', 'Zara', 'Autumn', 2100.00, '2026-09-10')
RETURNING item_id, name, color, brand, season, purchase_price, is_active;

-- List active items with category
SELECT
    ci.item_id,
    ci.name,
    c.name AS category,
    c.slot,
    ci.color,
    COALESCE(ci.brand, 'Unbranded') AS brand,
    ci.season,
    ci.purchase_price,
    ci.is_active
FROM clothing_items ci
JOIN categories c ON c.category_id = ci.category_id
WHERE ci.user_id = 2
  AND ci.is_active = TRUE
ORDER BY c.name, ci.name;

-- filter by brand and season
SELECT
    ci.item_id,
    ci.name,
    c.name AS category,
    ci.brand,
    ci.season,
    ci.purchase_price
FROM clothing_items ci
JOIN categories c ON c.category_id = ci.category_id
WHERE ci.user_id = 2
  AND LOWER(ci.brand) = 'zara'
  AND ci.season IN ('Autumn', 'All Season')
ORDER BY ci.purchase_price DESC;

-- update price and color
UPDATE clothing_items
SET purchase_price = 1350.00,
    color = 'White'
WHERE item_id = 2
  AND user_id = 2
RETURNING item_id, name, color, purchase_price;

-- Archive item
UPDATE clothing_items
SET is_active = FALSE
WHERE item_id = 2
  AND user_id = 2
RETURNING item_id, name, is_active;

-- Delete item without wear history
DELETE FROM clothing_items
WHERE item_id = 15
  AND user_id = 6
RETURNING item_id, name;

-- Delete unused category
DELETE FROM categories
WHERE category_id = 8
RETURNING category_id, name;

ROLLBACK;

-- rejected examples, run separately after ROLLBACK
DELETE FROM categories WHERE category_id = 1;

INSERT INTO clothing_items (user_id, category_id, name, color, season, purchase_price)
VALUES (2, 1, 'Invalid Price Tee', 'Black', 'Summer', -50.00);

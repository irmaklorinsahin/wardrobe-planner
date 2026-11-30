-- CRUD operations for categories and clothing_items            [Can Pazarbaşı]
-- Run statements inside BEGIN..ROLLBACK one by one in pgAdmin (F5) so sample data stays intact.

BEGIN;

-- 1. CREATE: add a new garment for user 2 (FR-05)
INSERT INTO clothing_items
    (user_id, category_id, name, color, brand, season, purchase_price, purchase_date)
VALUES
    (2, 7, 'Black Denim Jacket', 'Black', 'Zara', 'Autumn', 2100.00, '2026-09-10')
RETURNING item_id, name, color, brand, season, purchase_price, is_active;

-- 2. READ: list active wardrobe items with their category and slot (FR-06)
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

-- 3. READ (filtered): filter user 2's wardrobe by brand and season (FR-06)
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

-- 4. UPDATE: edit price and color of the newly added garment (FR-05)
UPDATE clothing_items
SET purchase_price = 1950.00,
    color = 'Navy'
WHERE user_id = 2
  AND name = 'Black Denim Jacket'
RETURNING item_id, name, color, purchase_price;

-- 5. UPDATE (archive): mark the garment as archived instead of deleting (FR-05)
UPDATE clothing_items
SET is_active = FALSE
WHERE user_id = 2
  AND name = 'Black Denim Jacket'
RETURNING item_id, name, is_active;

-- 6. DELETE: remove a garment with no wear history (FR-05)
DELETE FROM clothing_items
WHERE user_id = 2
  AND name = 'Black Denim Jacket'
RETURNING item_id, name;

-- 7. DELETE (admin): remove an unused category (category_id 8 = Suits) (FR-04)
DELETE FROM categories
WHERE category_id = 8
RETURNING category_id, name;

ROLLBACK;

-- ---------------------------------------------------------------------------
-- Rejected examples: run each statement below separately AFTER ROLLBACK.
-- ---------------------------------------------------------------------------

-- Fails with FK violation (NO ACTION): category 1 (Tops) is still used by garments
DELETE FROM categories WHERE category_id = 1;

-- Fails with CHECK violation (chk_clothing_items_price): price cannot be negative
INSERT INTO clothing_items (user_id, category_id, name, color, season, purchase_price)
VALUES (2, 1, 'Invalid Price Tee', 'Black', 'Summer', -50.00);

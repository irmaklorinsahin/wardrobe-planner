-- Sample clothing items                                        [Can Pazarbaşı]
-- Uses user_id 2 (irmak), 3 (hiranur), 6 (can) from seed/01_users.sql
-- and category_id 1..12 from seed/03_categories.sql (8 = Suits stays unused).
-- Fixed item_ids after a fresh build:
--   user 2 (irmak):
--      1 = White Basic Tee       (cat 1 Tops,       active)
--      2 = Cream Knit Cardigan   (cat 3 Knitwear,   active)
--      3 = Blue Straight Jeans   (cat 5 Jeans,      active)
--      4 = Beige Trench Coat     (cat 7 Outerwear,  active)
--      5 = White Sneakers        (cat 10 Footwear,  active)
--   user 3 (hiranur):
--      6 = Light Blue Shirt      (cat 2 Shirts,     active)
--      7 = Black Tailored Pants  (cat 4 Bottoms,    active)
--      8 = Black Midi Dress      (cat 6 Dresses,    active)
--      9 = Black Leather Loafers (cat 10 Footwear,  active)
--     10 = Brown Tote Bag        (cat 11 Bags,      active)
--   user 6 (can):
--     11 = Navy Polo Shirt       (cat 1 Tops,       active)
--     12 = Grey Slim Jeans       (cat 5 Jeans,      active)
--     13 = Black Bomber Jacket   (cat 7 Outerwear,  active)
--     14 = White Running Shoes   (cat 10 Footwear,  active)
--     15 = Red Wool Scarf        (cat 12 Accessories, archived)
INSERT INTO clothing_items
  (user_id, category_id, name, color, brand, season, purchase_price, purchase_date, is_active)
VALUES
  -- user 2 (irmak)
  (2,  1, 'White Basic Tee',       'White', 'Zara',       'All Season',  450.00, '2025-04-12', TRUE),
  (2,  3, 'Cream Knit Cardigan',   'Beige', 'Zara',       'Autumn',     1250.00, '2025-10-05', TRUE),
  (2,  5, 'Blue Straight Jeans',   'Blue',  'Mavi',       'All Season', 1600.00, '2025-03-18', TRUE),
  (2,  7, 'Beige Trench Coat',     'Beige', 'Mango',      'Spring',     3200.00, '2025-02-22', TRUE),
  (2, 10, 'White Sneakers',        'White', 'Nike',       'All Season', 3800.00, '2025-05-10', TRUE),

  -- user 3 (hiranur)
  (3,  2, 'Light Blue Shirt',      'Blue',  'H&M',        'Spring',      890.00, '2025-04-02', TRUE),
  (3,  4, 'Black Tailored Pants',  'Black', 'Mango',      'All Season', 1750.00, '2025-06-14', TRUE),
  (3,  6, 'Black Midi Dress',      'Black', 'Zara',       'Summer',     NULL,    '2025-07-01', TRUE),
  (3, 10, 'Black Leather Loafers', 'Black', NULL,         'Autumn',     2100.00, '2025-09-15', TRUE),
  (3, 11, 'Brown Tote Bag',        'Brown', 'Koton',      'All Season',  950.00, NULL,         TRUE),

  -- user 6 (can)
  (6,  1, 'Navy Polo Shirt',       'Navy',  'LC Waikiki', 'Summer',      520.00, '2025-05-20', TRUE),
  (6,  5, 'Grey Slim Jeans',       'Grey',  'Levi''s',    'All Season', 2400.00, '2025-01-25', TRUE),
  (6,  7, 'Black Bomber Jacket',   'Black', 'Zara',       'Winter',     2950.00, '2025-11-08', TRUE),
  (6, 10, 'White Running Shoes',   'White', 'Adidas',     'All Season', 3400.00, '2025-03-30', TRUE),
  (6, 12, 'Red Wool Scarf',        'Red',   NULL,         'Winter',     NULL,    '2024-12-10', FALSE);

-- Sample global categories                                     [Can Pazarbaşı]
-- Fixed ids after a fresh build:
--    1 = Tops        (Top)
--    2 = Shirts      (Top)
--    3 = Knitwear    (Top)
--    4 = Bottoms     (Bottom)
--    5 = Jeans       (Bottom)
--    6 = Dresses     (Full body)
--    7 = Outerwear   (Outerwear)
--    8 = Suits       (Full body)  -> left unused in seed to demonstrate DELETE
--    9 = Activewear  (Top)
--   10 = Footwear    (Footwear)
--   11 = Bags        (Accessory)
--   12 = Accessories (Accessory)
INSERT INTO categories (name, slot, description) VALUES
  ('Tops',        'Top',       'T-shirts, blouses, and casual tops'),
  ('Shirts',      'Top',       'Button-down and collared shirts'),
  ('Knitwear',    'Top',       'Sweaters, cardigans, and pullovers'),
  ('Bottoms',     'Bottom',    'Trousers, skirts, and shorts'),
  ('Jeans',       'Bottom',    'Denim pants in various cuts'),
  ('Dresses',     'Full body', 'One-piece dresses for casual or formal wear'),
  ('Outerwear',   'Outerwear', 'Coats, jackets, and trench coats'),
  ('Suits',       'Full body', 'Matched blazer and trouser sets'),
  ('Activewear',  'Top',       'Sportswear and workout apparel'),
  ('Footwear',    'Footwear',  'Sneakers, boots, loafers, and heels'),
  ('Bags',        'Accessory', 'Handbags, backpacks, and totes'),
  ('Accessories', 'Accessory', 'Belts, scarves, hats, and jewelry');

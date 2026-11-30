-- 5. clothing_items                                            [Can Pazarbaşı]
-- Garments in each user's personal wardrobe (FR-05, FR-06, FR-11, FR-12).
CREATE TABLE clothing_items (
    item_id         INT GENERATED ALWAYS AS IDENTITY,
    user_id         INT           NOT NULL,
    category_id     INT           NOT NULL,
    name            VARCHAR(100)  NOT NULL,
    color           VARCHAR(20)   NOT NULL,
    brand           VARCHAR(50),
    season          VARCHAR(11)   NOT NULL,
    purchase_price  NUMERIC(10,2),
    purchase_date   DATE,
    image_path      VARCHAR(255),
    is_active       BOOLEAN       NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ   NOT NULL DEFAULT now(),

    CONSTRAINT pk_clothing_items PRIMARY KEY (item_id),
    CONSTRAINT fk_clothing_items_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_clothing_items_category FOREIGN KEY (category_id)
        REFERENCES categories (category_id) ON DELETE NO ACTION,
    CONSTRAINT chk_clothing_items_name CHECK (btrim(name) <> ''),
    CONSTRAINT chk_clothing_items_color CHECK (color IN
        ('Black', 'White', 'Grey', 'Navy', 'Blue', 'Red', 'Green',
         'Yellow', 'Beige', 'Brown', 'Pink', 'Purple', 'Orange', 'Multicolor')),
    CONSTRAINT chk_clothing_items_season CHECK (season IN
        ('Spring', 'Summer', 'Autumn', 'Winter', 'All Season')),
    CONSTRAINT chk_clothing_items_price CHECK (purchase_price >= 0),
    CONSTRAINT uq_clothing_items_image_path UNIQUE (image_path)
);

CREATE INDEX idx_clothing_items_user_category ON clothing_items (user_id, category_id);
CREATE INDEX idx_clothing_items_user_brand_lower ON clothing_items (user_id, LOWER(brand));

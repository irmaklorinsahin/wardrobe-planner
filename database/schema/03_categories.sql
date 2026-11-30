-- 3. categories                                                [Can Pazarbaşı]
-- Global garment categories maintained by the Admin (FR-04, FR-05, FR-06).
CREATE TABLE categories (
    category_id  INT GENERATED ALWAYS AS IDENTITY,
    name         VARCHAR(50)  NOT NULL,
    slot         VARCHAR(12)  NOT NULL,
    description  VARCHAR(255),

    CONSTRAINT pk_categories PRIMARY KEY (category_id),
    CONSTRAINT chk_categories_name CHECK (btrim(name) <> ''),
    CONSTRAINT chk_categories_slot CHECK (slot IN
        ('Top', 'Bottom', 'Full body', 'Outerwear', 'Footwear', 'Accessory'))
);

-- Category names are unique regardless of upper/lower case
CREATE UNIQUE INDEX uq_categories_name_lower ON categories (LOWER(name));

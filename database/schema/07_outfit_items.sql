CREATE TABLE outfit_items (
    outfit_id INT NOT NULL,
    item_id INT NOT NULL,
    added_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_outfit_items PRIMARY KEY (outfit_id, item_id),
    CONSTRAINT fk_outfit_items_outfit FOREIGN KEY (outfit_id)
        REFERENCES outfits (outfit_id) ON DELETE CASCADE,
    CONSTRAINT fk_outfit_items_item FOREIGN KEY (item_id)
        REFERENCES clothing_items (item_id) ON DELETE CASCADE
);

CREATE INDEX idx_outfit_items_item ON outfit_items (item_id);
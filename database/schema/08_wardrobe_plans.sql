CREATE TABLE wardrobe_plans (
    plan_id INT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    outfit_id INT NOT NULL,
    planned_date DATE NOT NULL,
    notes VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    FOREIGN KEY (outfit_id)
        REFERENCES outfits(outfit_id)
        ON DELETE CASCADE,

    UNIQUE (outfit_id, planned_date)
);

CREATE INDEX idx_wardrobe_plans_date
    ON wardrobe_plans(planned_date);
CREATE TABLE wardrobe_plans (
    plan_id INT GENERATED ALWAYS AS IDENTITY,
    outfit_id INT NOT NULL,
    planned_date DATE NOT NULL,
    notes VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_wardrobe_plans
        PRIMARY KEY (plan_id),

    CONSTRAINT fk_plans_outfit
        FOREIGN KEY (outfit_id)
        REFERENCES outfits(outfit_id)
        ON DELETE CASCADE,

    CONSTRAINT uq_plans_outfit_date
        UNIQUE (outfit_id, planned_date)
);

CREATE INDEX idx_wardrobe_plans_date
    ON wardrobe_plans(planned_date);
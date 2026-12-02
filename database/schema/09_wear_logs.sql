/* Wear logs | Dilem Başhan */
CREATE TABLE wear_logs (
    wear_id INT GENERATED ALWAYS AS IDENTITY,
    outfit_id INT NOT NULL,
    occasion_id INT,
    worn_date DATE NOT NULL,
    notes VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_wear_logs PRIMARY KEY (wear_id),
    CONSTRAINT fk_wear_logs_outfit FOREIGN KEY (outfit_id)
        REFERENCES outfits (outfit_id) ON DELETE NO ACTION,
    CONSTRAINT fk_wear_logs_occasion FOREIGN KEY (occasion_id)
        REFERENCES occasions (occasion_id) ON DELETE NO ACTION,
    CONSTRAINT uq_wear_logs_outfit_date UNIQUE (outfit_id, worn_date)
);

CREATE INDEX idx_wear_logs_worn_date ON wear_logs (worn_date);

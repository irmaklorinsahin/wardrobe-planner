CREATE TABLE outfits (
    outfit_id INT GENERATED ALWAYS AS IDENTITY,
    user_id INT NOT NULL,
    occasion_id INT,
    title VARCHAR(100) NOT NULL,
    description VARCHAR(500),
    is_saved BOOLEAN NOT NULL DEFAULT FALSE,
    is_favorite BOOLEAN NOT NULL DEFAULT FALSE,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_outfits PRIMARY KEY (outfit_id),
    CONSTRAINT fk_outfits_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT fk_outfits_occasion FOREIGN KEY (occasion_id)
        REFERENCES occasions (occasion_id) ON DELETE NO ACTION,
    CONSTRAINT chk_outfits_title CHECK (btrim(title) <> ''),
    CONSTRAINT chk_outfits_favorite CHECK (NOT is_favorite OR is_saved),
    CONSTRAINT chk_outfits_archived CHECK (NOT (is_archived AND is_favorite))
);

CREATE INDEX idx_outfits_user_occasion ON outfits (user_id, occasion_id);
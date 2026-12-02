/* Occasions | Dilem Başhan */
CREATE TABLE occasions (
    occasion_id INT GENERATED ALWAYS AS IDENTITY,
    user_id INT,
    name VARCHAR(40) NOT NULL,
    description VARCHAR(255),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_occasions PRIMARY KEY (occasion_id),
    CONSTRAINT fk_occasions_user FOREIGN KEY (user_id)
        REFERENCES users (user_id) ON DELETE CASCADE,
    CONSTRAINT chk_occasions_name CHECK (btrim(name) <> '')
);

CREATE UNIQUE INDEX uq_occasions_global_name_lower
    ON occasions (LOWER(name)) WHERE user_id IS NULL;
CREATE UNIQUE INDEX uq_occasions_user_name_lower
    ON occasions (user_id, LOWER(name)) WHERE user_id IS NOT NULL;

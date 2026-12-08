/* Item usage logs | Zeynep Yalçın */

CREATE TABLE item_usage_logs (
    log_id INT GENERATED ALWAYS AS IDENTITY,
    item_id INT NOT NULL,
    wear_id INT NOT NULL,
    worn_date DATE NOT NULL,
    is_washed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    CONSTRAINT pk_item_usage_logs PRIMARY KEY (log_id),

    CONSTRAINT fk_usage_item FOREIGN KEY (item_id)
        REFERENCES clothing_items(item_id)
        ON DELETE NO ACTION,

    CONSTRAINT fk_usage_wear FOREIGN KEY (wear_id)
        REFERENCES wear_logs(wear_id)
        ON DELETE CASCADE,

    CONSTRAINT uq_usage_item_date
        UNIQUE (item_id, worn_date),

    CONSTRAINT uq_usage_wear_item
        UNIQUE (wear_id, item_id)
);

CREATE INDEX idx_item_usage_logs_wear_id
    ON item_usage_logs(wear_id);

CREATE INDEX idx_item_usage_logs_worn_date
    ON item_usage_logs(worn_date);


/* T2 Trigger */

CREATE OR REPLACE FUNCTION check_usage_date()
RETURNS TRIGGER AS $$
DECLARE
    item_purchase_date DATE;
    item_owner_id INT;
BEGIN
    SELECT purchase_date, user_id
    INTO item_purchase_date, item_owner_id
    FROM clothing_items
    WHERE item_id = NEW.item_id;

    IF NEW.worn_date > user_today(item_owner_id) THEN
        RAISE EXCEPTION 'Wear date cannot be in the future'
            USING ERRCODE = 'WP409';
    END IF;

    IF item_purchase_date IS NOT NULL
       AND NEW.worn_date < item_purchase_date THEN
        RAISE EXCEPTION 'Wear date cannot be before purchase date'
            USING ERRCODE = 'WP409';
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_usage_date_check
BEFORE INSERT OR UPDATE OF worn_date, item_id
ON item_usage_logs
FOR EACH ROW
EXECUTE FUNCTION check_usage_date();
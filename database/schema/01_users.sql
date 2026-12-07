-- 1. users                                                  [Irmak Lorin Şahin]
-- Registered accounts, credentials and roles (FR-01, FR-02, FR-03).
CREATE TABLE users (
    user_id        INT GENERATED ALWAYS AS IDENTITY,
    username       VARCHAR(30)  NOT NULL,
    email          VARCHAR(254) NOT NULL,
    password_hash  VARCHAR(255) NOT NULL,
    role           VARCHAR(10)  NOT NULL DEFAULT 'user',
    timezone       VARCHAR(64)  NOT NULL DEFAULT 'Europe/Istanbul',  -- IANA name, set from the browser at login
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),

    CONSTRAINT pk_users PRIMARY KEY (user_id),
    CONSTRAINT chk_users_username_len CHECK (char_length(btrim(username)) >= 3),
    CONSTRAINT chk_users_email_format CHECK (email LIKE '%_@_%._%'),
    CONSTRAINT chk_users_password_hash CHECK (btrim(password_hash) <> ''),
    CONSTRAINT chk_users_role CHECK (role IN ('admin', 'user')),
    CONSTRAINT chk_users_timezone CHECK (btrim(timezone) <> '')
);
-- Username and e-mail are unique regardless of upper/lower case
CREATE UNIQUE INDEX uq_users_username_lower ON users (LOWER(username));
CREATE UNIQUE INDEX uq_users_email_lower    ON users (LOWER(email));

-- T1 trg_keep_one_admin
-- Reject an UPDATE of role or a DELETE that would leave the system with no admin.
-- The admin rows are locked first so two concurrent demotions cannot both pass.
CREATE OR REPLACE FUNCTION fn_keep_one_admin() RETURNS TRIGGER
LANGUAGE plpgsql AS
$$
DECLARE
    remaining INT;
BEGIN
    IF OLD.role = 'admin' AND (TG_OP = 'DELETE' OR NEW.role <> 'admin') THEN
        PERFORM 1 FROM users WHERE role = 'admin' FOR UPDATE;
        SELECT COUNT(*) INTO remaining
          FROM users
         WHERE role = 'admin' AND user_id <> OLD.user_id;
        IF remaining = 0 THEN
            RAISE EXCEPTION 'The system must keep at least one admin account.'
                USING ERRCODE = 'WP409';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_keep_one_admin
    BEFORE UPDATE OF role OR DELETE ON users
    FOR EACH ROW EXECUTE FUNCTION fn_keep_one_admin();

-- user_today(user_id)
-- "Today" for one user: the current date in that user's own time zone.
-- A user who flies from Istanbul to Tokyo gets Tokyo's date after the next login.
-- Pages use this; app_today() (Istanbul) stays for the seed and the admin reports.
-- Unknown user_id -> falls back to app_today().
CREATE OR REPLACE FUNCTION user_today(p_user_id INT) RETURNS DATE
LANGUAGE sql STABLE AS
$$
    SELECT COALESCE(
        (SELECT (now() AT TIME ZONE u.timezone)::date
           FROM users u
          WHERE u.user_id = p_user_id),
        app_today())
$$;

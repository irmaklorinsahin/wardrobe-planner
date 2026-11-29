-- Shared helper functions                                   [Irmak Lorin Şahin]
-- "Today" always means the current date in Europe/Istanbul (Milestone 2, §6).
CREATE OR REPLACE FUNCTION app_today() RETURNS DATE
LANGUAGE sql STABLE AS
$$ SELECT (now() AT TIME ZONE 'Europe/Istanbul')::date $$;

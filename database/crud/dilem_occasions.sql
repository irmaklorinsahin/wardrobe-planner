/* Occasion CRUD | demo user 5, Dilem
   Run Create through ROLLBACK together. Rows are restored on rollback;
   PostgreSQL's identity sequence can still advance.
*/
BEGIN;

/* Create */
INSERT INTO occasions (user_id, name, description)
VALUES (5, 'Project Demo', 'Occasion for the TA demonstration')
RETURNING occasion_id, name, is_active;

/* List global and own occasions, including inactive rows */
SELECT occasion_id, name, description, is_active,
       CASE WHEN user_id IS NULL THEN 'Global' ELSE 'Custom' END AS scope
FROM occasions
WHERE user_id IS NULL OR user_id = 5
ORDER BY user_id NULLS FIRST, LOWER(name);

/* Rename */
UPDATE occasions
SET name = 'TA Presentation'
WHERE user_id = 5 AND name = 'Project Demo'
RETURNING occasion_id, name;

/* Deactivate */
UPDATE occasions
SET is_active = FALSE
WHERE user_id = 5 AND name = 'TA Presentation'
RETURNING occasion_id, name, is_active;

/* Delete unused */
DELETE FROM occasions
WHERE user_id = 5 AND name = 'TA Presentation'
RETURNING occasion_id, name;

ROLLBACK;

/* Rejected deletion | run this block separately after ROLLBACK.
   Choose the first occasion actually used by an outfit.
   Expected: foreign_key_violation, SQLSTATE 23503.
   If the expected constraint is missing, the exception undoes the DELETE.
*/
DO $$
DECLARE
    used_occasion_id integer;
BEGIN
    SELECT occasion_id INTO used_occasion_id
    FROM outfits
    WHERE occasion_id IS NOT NULL
    ORDER BY outfit_id
    LIMIT 1;

    IF used_occasion_id IS NULL THEN
        RAISE EXCEPTION 'The demo needs an outfit with an occasion.';
    END IF;

    DELETE FROM occasions WHERE occasion_id = used_occasion_id;
    RAISE EXCEPTION 'Expected an outfit foreign key to reject the deletion.';
END
$$;

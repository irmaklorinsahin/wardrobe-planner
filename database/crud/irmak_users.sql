-- CRUD for users and user_profiles                          [Irmak Lorin Şahin]
-- Select and run the statements one by one; ROLLBACK keeps the sample data.

BEGIN;

-- 1. CREATE: account and empty profile in the same transaction (FR-01)
INSERT INTO users (username, email, password_hash)
VALUES ('lorin', 'lorin@fivefits.test', 'demo-hash')
RETURNING user_id, username, role;

INSERT INTO user_profiles (user_id)
SELECT user_id FROM users WHERE username = 'lorin'
RETURNING user_id, bio, preferred_style;

-- 2. READ: account with its profile (FR-02 own account, FR-03 admin list)
SELECT u.user_id, u.username, u.email, u.role,
       p.bio, p.preferred_style, p.top_size, p.shoe_size
  FROM users u
  JOIN user_profiles p ON p.user_id = u.user_id
 WHERE LOWER(u.username) = LOWER('LORIN');

-- 3. UPDATE: the user fills in the profile (FR-02)
UPDATE user_profiles
   SET bio = 'Likes minimal outfits',
       preferred_style = 'Minimal',
       top_size = 'M',
       shoe_size = 38.5,
       updated_at = now()
 WHERE user_id = (SELECT user_id FROM users WHERE username = 'lorin')
RETURNING *;

-- 4. DELETE: the profile is removed by ON DELETE CASCADE (FR-02 own account, FR-03 admin)
DELETE FROM users
 WHERE username = 'lorin'
RETURNING user_id, username;

-- Profiles left without an account, expected 0
SELECT COUNT(*) AS orphan_profiles
  FROM user_profiles p
 WHERE NOT EXISTS (SELECT 1 FROM users u WHERE u.user_id = p.user_id);

ROLLBACK;

-- Rejected examples: run each one separately after ROLLBACK

-- Username already taken, upper/lower case does not matter
INSERT INTO users (username, email, password_hash)
VALUES ('IRMAK', 'other@fivefits.test', 'demo-hash');

-- Trigger T1: the last admin cannot be demoted or deleted.
-- The generated sample data has a second admin, so every other admin is demoted first.
-- The last statement before ROLLBACK must fail with WP409; then run ROLLBACK to undo everything.
BEGIN;
UPDATE users SET role = 'user' WHERE role = 'admin' AND username <> 'admin';
UPDATE users SET role = 'user' WHERE username = 'admin';
ROLLBACK;

BEGIN;
UPDATE users SET role = 'user' WHERE role = 'admin' AND username <> 'admin';
DELETE FROM users WHERE username = 'admin';
ROLLBACK;

-- Shoe size must be between 30 and 50
UPDATE user_profiles SET shoe_size = 60 WHERE user_id = 2;

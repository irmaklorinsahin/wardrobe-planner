-- One profile per user (1:1). Some fields are NULL on purpose: profile
-- completeness differs between users, which CQ-01 reports on.
INSERT INTO user_profiles (user_id, bio, preferred_style, top_size, shoe_size) VALUES
  (1, 'System administrator',NULL, NULL,NULL),
   (2, 'Loves cardigans and jeans', 'Casual', 'M', 38.0),
  (3, 'Likes simple yet elegant outfits', 'Classic', 'S', 38.5),
  (4, NULL, 'Streetwear', 'M', 39.5),
  (5, NULL, 'Minimal', NULL, NULL),
  (6, NULL,NULL, NULL,NULL);

-- Sample accounts                                           [Irmak Lorin Şahin]
-- After a fresh build the ids are fixed, so other seed files can rely on them:
--   user_id 1 = admin (role admin)
--   user_id 2..6 = regular users   ->  use these as owners of your sample rows
-- Passwords (development only):  admin / Admin1234!   everyone else / Demo1234!
INSERT INTO users (username, email, password_hash, role, created_at) VALUES
  ('admin', 'admin@fivefits.test', 'scrypt:32768:8:1$YmzXdJXTt55vnTMp$570f605a10133b42aaab2e8f34680e003a17aa31da62d18acf1812d585e4bbacb0411f64e026b36d595d6454e95334d3321fc75287af104e31ff8745df49958c', 'admin', '2026-09-01 10:00+03'),
  ('irmak',  'irmak@fivefits.test',  'scrypt:32768:8:1$GkKQHWx43bTDPQDp$bb4f25f6e0aa41eb10e95079e0561e011bedd618e0464ddd9eacb12badb74f224cd0794acc6039926e96c43c7f4190e5f05b0a5126a8b219cddc173061cc7ed8', 'user',  '2026-09-12 14:20+03'),
  ('hiranur',  'hiranur@fivefits.test',  'scrypt:32768:8:1$GkKQHWx43bTDPQDp$bb4f25f6e0aa41eb10e95079e0561e011bedd618e0464ddd9eacb12badb74f224cd0794acc6039926e96c43c7f4190e5f05b0a5126a8b219cddc173061cc7ed8', 'user',  '2026-09-28 09:05+03'),
  ('zeynep', 'zeynep@fivefits.test', 'scrypt:32768:8:1$GkKQHWx43bTDPQDp$bb4f25f6e0aa41eb10e95079e0561e011bedd618e0464ddd9eacb12badb74f224cd0794acc6039926e96c43c7f4190e5f05b0a5126a8b219cddc173061cc7ed8', 'user',  '2026-10-03 18:40+03'),
  ('dilem', 'dilem@fivefits.test', 'scrypt:32768:8:1$GkKQHWx43bTDPQDp$bb4f25f6e0aa41eb10e95079e0561e011bedd618e0464ddd9eacb12badb74f224cd0794acc6039926e96c43c7f4190e5f05b0a5126a8b219cddc173061cc7ed8', 'user',  '2026-10-21 11:15+03'),
  ('can',   'can@fivefits.test',   'scrypt:32768:8:1$GkKQHWx43bTDPQDp$bb4f25f6e0aa41eb10e95079e0561e011bedd618e0464ddd9eacb12badb74f224cd0794acc6039926e96c43c7f4190e5f05b0a5126a8b219cddc173061cc7ed8', 'user',  '2026-11-08 20:30+03');

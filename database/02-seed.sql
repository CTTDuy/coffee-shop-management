SET NAMES utf8mb4;
-- Dữ liệu mẫu, toàn bộ là giả. Mật khẩu có trong README, chỉ dùng khi chạy trên máy mình.
INSERT INTO admins (username, password_hash, full_name) VALUES ('admin', '$2y$10$CFL40yczyiPW937EE8YT.uxthTr3NIgqRZaLXsXFFX6I0XXpRcqmO', 'Quản lý quán');
INSERT INTO guests (username, password_hash, first_name, last_name, phone, email) VALUES
  ('khach', '$2y$10$kEc/N5uyuH0NVKGGy76WJ.vLTEGd4OhrnZRRcYAQyVpG5P6pQAHke', 'Nguyễn', 'Văn Mẫu', '0900000000', 'khach@example.com');
INSERT INTO drinks (name, price, image) VALUES
  ('Cappuccino', 40000, 'seed/cappuccino.jpg'),
  ('Espresso', 40000, 'seed/espresso.jpg'),
  ('Cà phê sữa đá', 30000, 'seed/ca-phe-sua-da.jpg'),
  ('Matcha', 55000, 'seed/matcha.jpg'),
  ('Trà đào', 45000, 'seed/tra-dao.jpg'),
  ('Việt quất', 55000, 'seed/viet-quat.jpg');

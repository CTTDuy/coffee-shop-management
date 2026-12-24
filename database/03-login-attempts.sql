-- Mỗi lần thử đăng nhập là một dòng. Dòng cũ hơn 15 phút bị xóa dần.
CREATE TABLE IF NOT EXISTS login_attempts (
  id       BIGINT AUTO_INCREMENT PRIMARY KEY,
  kind     VARCHAR(10)  NOT NULL,
  username VARCHAR(30)  NOT NULL,
  ip       VARCHAR(45)  NOT NULL,
  tried_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX (kind, username, ip, tried_at), INDEX (ip, tried_at), INDEX (tried_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

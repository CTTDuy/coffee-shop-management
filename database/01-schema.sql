SET NAMES utf8mb4;

CREATE TABLE admins (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(30)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name     VARCHAR(60)  NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE guests (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  username      VARCHAR(30)  NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  first_name    VARCHAR(60)  NOT NULL,
  last_name     VARCHAR(60)  NOT NULL,
  phone         VARCHAR(20)  NOT NULL,
  email         VARCHAR(120) NOT NULL,
  created_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE drinks (
  id     INT AUTO_INCREMENT PRIMARY KEY,
  name   VARCHAR(150) NOT NULL UNIQUE,
  price  INT UNSIGNED NOT NULL,
  image  VARCHAR(190) NOT NULL DEFAULT '',
  active TINYINT(1)   NOT NULL DEFAULT 1
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE orders (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  token          CHAR(32)     NOT NULL UNIQUE,
  guest_id       INT          NULL,
  customer_name  VARCHAR(80)  NOT NULL,
  customer_phone VARCHAR(20)  NOT NULL,
  note           VARCHAR(300) NOT NULL DEFAULT '',
  total          BIGINT UNSIGNED NOT NULL,
  status         ENUM('new','making','ready','paid','cancelled') NOT NULL DEFAULT 'new',
  created_at     TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX (status), INDEX (created_at),
  FOREIGN KEY (guest_id) REFERENCES guests(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Giữ tên và giá lúc bán: sau này đổi giá thì đơn cũ không đổi theo.
CREATE TABLE order_items (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  order_id   INT          NOT NULL,
  drink_id   INT          NULL,
  drink_name VARCHAR(150) NOT NULL,
  unit_price INT UNSIGNED NOT NULL,
  quantity   INT UNSIGNED NOT NULL,
  FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
  FOREIGN KEY (drink_id) REFERENCES drinks(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE reservations (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  guest_name VARCHAR(80)  NOT NULL,
  phone      VARCHAR(20)  NOT NULL,
  email      VARCHAR(120) NOT NULL,
  people     INT UNSIGNED NOT NULL,
  day        DATE         NOT NULL,
  time       TIME         NOT NULL,
  message    VARCHAR(300) NOT NULL DEFAULT '',
  created_at TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX (day, time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

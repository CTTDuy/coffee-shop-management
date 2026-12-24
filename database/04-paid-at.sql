-- Lưu lúc quán nhận tiền, để doanh thu tính vào đúng ngày.
ALTER TABLE orders ADD COLUMN IF NOT EXISTS paid_at TIMESTAMP NULL DEFAULT NULL, ADD INDEX IF NOT EXISTS paid_at (paid_at);
-- Đơn cũ không biết trả lúc nào, nên lấy tạm lúc đặt như cách tính trước đây.
UPDATE orders SET paid_at = created_at WHERE status = 'paid' AND paid_at IS NULL;

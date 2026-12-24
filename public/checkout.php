<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

require_post();
$in = ['customer_name' => input('customer_name'), 'customer_phone' => input('customer_phone'), 'note' => input('note')];
$errors = check_person($in['customer_name'], $in['customer_phone']);
if (mb_strlen($in['note']) > 300) { $errors[] = 'Ghi chú dài quá 300 chữ.'; }

// Giá và tên lấy từ CSDL ngay lúc đặt, không tin số nào trình duyệt gửi lên.
$lines = cart_lines();
$total = array_sum(array_column($lines, 'line_total'));
if (!$lines) {
    $errors[] = 'Giỏ đang trống.';
} elseif (count($lines) !== count(cart())) {
    $_SESSION['cart'] = array_column($lines, 'quantity', 'id');
    $errors[] = 'Có món vừa hết nên đã bỏ khỏi giỏ. Bạn xem lại rồi đặt nhé.';
} elseif (input('seen_total') !== '' && input('seen_total') !== (string) $total) {
    $errors[] = 'Giá vừa thay đổi. Bạn xem lại tổng tiền rồi đặt nhé.';
}
if ($errors) {
    $_SESSION['checkout_old'] = $in;
    $_SESSION['checkout_errors'] = $errors;
    redirect('/cart.php');
}

$token = bin2hex(random_bytes(16));
db()->beginTransaction();
try {
    q('INSERT INTO orders (token, guest_id, customer_name, customer_phone, note, total) VALUES (?, ?, ?, ?, ?, ?)',
        [$token, current_guest()['id'] ?? null, $in['customer_name'], $in['customer_phone'], $in['note'], $total]);
    $orderId = db()->lastInsertId();
    foreach ($lines as $l) {
        q('INSERT INTO order_items (order_id, drink_id, drink_name, unit_price, quantity) VALUES (?, ?, ?, ?, ?)',
            [$orderId, $l['id'], $l['name'], $l['price'], $l['quantity']]);
    }
    db()->commit();
} catch (Throwable $t) {
    db()->rollBack();
    throw $t;
}
unset($_SESSION['cart']);
flash('Quán đã nhận đơn của bạn.');
redirect('/order.php?t=' . $token);

<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

require_post();
$action = input('action');
$cart = cart();
if ($action === 'clear') {
    unset($_SESSION['cart']);
    flash('Đã bỏ hết món trong giỏ.');
    redirect('/cart.php');
}
$id = filter_var(input('drink_id'), FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]);
if ($id === false || !in_array($action, ['add', 'update', 'remove'], true)) { fail(400, 'Yêu cầu không đúng.'); }

if ($action === 'remove') {
    unset($cart[$id]);
    $_SESSION['cart'] = $cart;
    redirect('/cart.php');
}
$back = $action === 'add' ? '/#menu' : '/cart.php';
$qty = filter_var(input('quantity'), FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => MAX_QTY]]);
if ($qty === false) {
    flash('Số lượng từ 1 tới ' . MAX_QTY . '.', 'error');
    redirect($back);
}
$drink = q('SELECT name FROM drinks WHERE id = ? AND active = 1', [$id])->fetch();
if (!$drink) {
    flash('Món này không còn bán.', 'error');
    redirect($back);
}
$want = $action === 'add' ? ($cart[$id] ?? 0) + $qty : $qty;
$cart[$id] = min($want, MAX_QTY);
$_SESSION['cart'] = $cart;
if ($want > MAX_QTY) {
    flash('Mỗi món tối đa ' . MAX_QTY . ' phần, nên giỏ dừng ở số đó.', 'error');
} elseif ($action === 'add') {
    flash('Đã thêm ' . $qty . ' ' . $drink['name'] . ' vào giỏ.');
}
redirect($back);

<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

$order = q('SELECT * FROM orders WHERE token = ?', [input('t', $_GET)])->fetch();
if (!$order) { fail(404, 'Không tìm thấy đơn này.'); }
$items = q('SELECT * FROM order_items WHERE order_id = ? ORDER BY id', [$order['id']])->fetchAll();
page_top('Đơn #' . $order['id']);
?>
<main class="wrap narrow">
    <h1>Đơn #<?= $order['id'] ?></h1>
    <p><span class="status status-<?= e($order['status']) ?>"><?= e(ORDER_STATUS[$order['status']]) ?></span></p>
    <p><?= e($order['customer_name']) ?>, đặt lúc <?= date('H:i d/m/Y', strtotime($order['created_at'])) ?></p>
    <?php if ($order['note'] !== ''): ?><p>Ghi chú: <?= e($order['note']) ?></p><?php endif ?>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Món</th><th>Giá</th><th>Số lượng</th><th>Thành tiền</th></tr></thead>
        <tbody>
        <?php foreach ($items as $i): ?>
            <tr><td><?= e($i['drink_name']) ?></td><td><?= money($i['unit_price']) ?></td><td><?= $i['quantity'] ?></td><td><?= money($i['unit_price'] * $i['quantity']) ?></td></tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <p class="total">Tổng cộng <strong><?= money($order['total']) ?></strong></p>
    <p>Trả tiền tại quầy. Lưu lại địa chỉ trang này để xem đơn tới đâu.</p>
</main>
<?php page_bottom();

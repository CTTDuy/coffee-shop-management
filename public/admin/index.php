<?php
declare(strict_types=1);
require dirname(__DIR__, 2) . '/src/bootstrap.php';

$admin = require_admin();
// Kết nối CSDL đã đặt múi giờ +07:00 nên CURDATE() và DATE() là ngày Việt Nam.
$byDay = q("SELECT DATE(created_at) AS day, SUM(total) AS money, COUNT(*) AS orders FROM orders
    WHERE status = 'paid' AND created_at >= CURDATE() - INTERVAL 6 DAY AND created_at < CURDATE() + INTERVAL 1 DAY
    GROUP BY DATE(created_at)")->fetchAll(PDO::FETCH_UNIQUE);
$count = q('SELECT status, COUNT(*) FROM orders GROUP BY status')->fetchAll(PDO::FETCH_KEY_PAIR);
$waiting = 0;
foreach (ORDER_NEXT as $status => $next) { if ($next) { $waiting += (int) ($count[$status] ?? 0); } }

$today = q('SELECT CURDATE()')->fetchColumn();
$days = [];
for ($i = 0; $i < 7; $i++) {
    $d = date('Y-m-d', strtotime("$today -$i day"));
    $days[$d] = ['money' => (int) ($byDay[$d]['money'] ?? 0), 'orders' => (int) ($byDay[$d]['orders'] ?? 0)];
}
page_top('Tổng quan', 'admin');
?>
<main class="wrap">
    <h1>Tổng quan</h1>
    <p>Chào <?= e($admin['full_name']) ?>.</p>
    <div class="stats">
        <div class="stat"><strong><?= money($days[$today]['money']) ?></strong><span>Doanh thu hôm nay</span></div>
        <div class="stat"><strong><?= money(array_sum(array_column($days, 'money'))) ?></strong><span>Doanh thu 7 ngày, tính cả hôm nay</span></div>
        <div class="stat"><strong><?= $waiting ?></strong><span>Đơn đang chờ</span></div>
    </div>
    <p>
        <?php foreach (ORDER_NEXT as $status => $next): if ($next): ?>
            <a class="status status-<?= e($status) ?>" href="/admin/orders.php?status=<?= e($status) ?>"><?= e(ORDER_STATUS[$status]) ?>: <?= (int) ($count[$status] ?? 0) ?></a>
        <?php endif; endforeach ?>
    </p>
    <h2>Từng ngày</h2>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Ngày đặt</th><th>Đơn đã trả</th><th>Doanh thu</th></tr></thead>
        <tbody>
        <?php foreach ($days as $d => $row): ?>
            <tr><td><?= date('d/m/Y', strtotime($d)) ?></td><td><?= $row['orders'] ?></td><td><?= money($row['money']) ?></td></tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
</main>
<?php page_bottom();

<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

$g = current_guest() ?? redirect('/login.php');
$orders = q('SELECT * FROM orders WHERE guest_id = ? ORDER BY id DESC LIMIT 50', [$g['id']])->fetchAll();
page_top('Tài khoản');
?>
<main class="wrap">
    <h1><?= e($g['first_name'] . ' ' . $g['last_name']) ?></h1>
    <p><?= e($g['phone']) ?>, <?= e($g['email']) ?></p>
    <h2>Đơn đã đặt</h2>
    <?php if (!$orders): ?><p>Bạn chưa đặt đơn nào. <a href="/#menu">Xem menu</a></p><?php else: ?>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Đơn</th><th>Lúc</th><th>Tổng tiền</th><th>Trạng thái</th></tr></thead>
        <tbody>
        <?php foreach ($orders as $o): ?>
            <tr><td><a href="/order.php?t=<?= e($o['token']) ?>">#<?= $o['id'] ?></a></td>
                <td><?= date('H:i d/m/Y', strtotime($o['created_at'])) ?></td><td><?= money($o['total']) ?></td>
                <td><span class="status status-<?= e($o['status']) ?>"><?= e(ORDER_STATUS[$o['status']]) ?></span></td></tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <?php endif ?>
</main>
<?php page_bottom();

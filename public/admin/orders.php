<?php
declare(strict_types=1);
require dirname(__DIR__, 2) . '/src/bootstrap.php';

require_admin();
const PER_PAGE = 20;
const ORDER_BUTTON = ['making' => 'Bắt đầu pha', 'ready' => 'Pha xong', 'paid' => 'Đã nhận tiền', 'cancelled' => 'Hủy đơn'];

$filter = input('status', $_GET);
if (!isset(ORDER_STATUS[$filter])) { $filter = ''; }
$page = filter_var(input('page', $_GET), FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]) ?: 1;
$url = fn (string $status, int $page = 1) => '/admin/orders.php?' . http_build_query(array_filter(['status' => $status, 'page' => $page > 1 ? $page : null]));

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_post();
    $id = (int) input('id');
    $to = input('status');
    $now = q('SELECT status FROM orders WHERE id = ?', [$id])->fetchColumn();
    // "from" là trạng thái người bấm đang nhìn thấy trên màn hình.
    $from = input('from') ?: $now;
    if ($now === false) {
        flash('Không tìm thấy đơn này.', 'error');
    } elseif (!isset(ORDER_STATUS[$to])) {
        flash('Trạng thái không đúng.', 'error');
    } elseif ($from !== $now) {
        flash("Đơn #$id vừa được người khác chuyển sang “" . ORDER_STATUS[$now] . '”. Bạn xem lại nhé.', 'error');
    } elseif (!in_array($to, ORDER_NEXT[$now], true)) {
        flash("Đơn #$id đang “" . ORDER_STATUS[$now] . '”, không chuyển sang “' . ORDER_STATUS[$to] . '” được.', 'error');
    } elseif (q('UPDATE orders SET status = ?, paid_at = IF(? = \'paid\', NOW(), NULL) WHERE id = ? AND status = ?', [$to, $to, $id, $now])->rowCount() !== 1) {
        flash("Đơn #$id vừa được người khác chuyển trước. Bạn xem lại nhé.", 'error');
    } else {
        flash("Đơn #$id: " . ORDER_STATUS[$to] . '.');
    }
    redirect($url($filter, $page));
}

$count = q('SELECT status, COUNT(*) FROM orders GROUP BY status')->fetchAll(PDO::FETCH_KEY_PAIR);
$total = $filter === '' ? array_sum($count) : (int) ($count[$filter] ?? 0);
$pages = max(1, (int) ceil($total / PER_PAGE));
$page = min($page, $pages);
// Đơn còn phải làm: cũ nhất lên trước. Còn lại: mới nhất lên trước.
$dir = $filter !== '' && ORDER_NEXT[$filter] ? 'ASC' : 'DESC';
$orders = q('SELECT * FROM orders' . ($filter === '' ? '' : ' WHERE status = ?') . " ORDER BY id $dir LIMIT " . PER_PAGE . ' OFFSET ' . ($page - 1) * PER_PAGE,
    $filter === '' ? [] : [$filter])->fetchAll();
$items = [];
if ($orders) {
    $in = implode(',', array_fill(0, count($orders), '?'));
    foreach (q("SELECT * FROM order_items WHERE order_id IN ($in) ORDER BY id", array_column($orders, 'id')) as $i) { $items[$i['order_id']][] = $i; }
}
page_top('Đơn hàng', 'admin');
?>
<main class="wrap">
    <h1>Đơn hàng</h1>
    <nav class="tabs" aria-label="Lọc theo trạng thái">
        <?php foreach (['' => 'Tất cả'] + ORDER_STATUS as $s => $label): ?>
            <a href="<?= e($url($s)) ?>"<?= $s === $filter ? ' class="on" aria-current="page"' : '' ?>><?= e($label) ?> (<?= $s === '' ? array_sum($count) : (int) ($count[$s] ?? 0) ?>)</a>
        <?php endforeach ?>
    </nav>
    <?php if (!$orders): ?><p>Không có đơn nào ở đây.</p><?php else: ?>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Đơn</th><th>Khách</th><th>Món</th><th>Tổng tiền</th><th>Trạng thái</th><th>Chuyển sang</th></tr></thead>
        <tbody>
        <?php foreach ($orders as $o): ?>
            <tr>
                <td><strong>#<?= $o['id'] ?></strong><br><?= date('H:i d/m/Y', strtotime($o['created_at'])) ?></td>
                <td><?= e($o['customer_name']) ?><br><?= e($o['customer_phone']) ?></td>
                <td><?php foreach ($items[$o['id']] ?? [] as $i): ?><?= $i['quantity'] ?> × <?= e($i['drink_name']) ?><br><?php endforeach ?>
                    <?php if ($o['note'] !== ''): ?><em>Ghi chú: <?= e($o['note']) ?></em><?php endif ?></td>
                <td><?= money($o['total']) ?></td>
                <td><span class="status status-<?= e($o['status']) ?>"><?= e(ORDER_STATUS[$o['status']]) ?></span></td>
                <td><?php foreach (ORDER_NEXT[$o['status']] as $to): ?>
                    <?php if ($to === 'cancelled'): ?><details class="confirm"><summary>Hủy đơn</summary><?php endif ?>
                    <form method="post" action="<?= e($url($filter, $page)) ?>"><?= csrf_field() ?>
                        <input type="hidden" name="id" value="<?= $o['id'] ?>"><input type="hidden" name="from" value="<?= e($o['status']) ?>">
                        <input type="hidden" name="status" value="<?= e($to) ?>">
                        <button class="btn<?= $to === 'cancelled' ? ' danger' : '' ?>"><?= $to === 'cancelled' ? 'Hủy đơn #' . $o['id'] : e(ORDER_BUTTON[$to]) ?></button></form>
                    <?php if ($to === 'cancelled'): ?></details><?php endif ?>
                <?php endforeach ?></td>
            </tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <?php endif ?>
    <?php if ($pages > 1): ?><p class="pages">
        <?php if ($page > 1): ?><a href="<?= e($url($filter, $page - 1)) ?>">Trang trước</a><?php endif ?>
        Trang <?= $page ?> trên <?= $pages ?>
        <?php if ($page < $pages): ?><a href="<?= e($url($filter, $page + 1)) ?>">Trang sau</a><?php endif ?>
    </p><?php endif ?>
</main>
<?php page_bottom();

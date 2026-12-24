<?php
declare(strict_types=1);
require dirname(__DIR__, 2) . '/src/bootstrap.php';

require_admin();
const PER_PAGE = 20;

$find = mb_substr(mb_scrub(input('q', $_GET)), 0, 100);
$page = filter_var(input('page', $_GET), FILTER_VALIDATE_INT, ['options' => ['min_range' => 1]]) ?: 1;
$url = fn (int $page) => '/admin/reservations.php?' . http_build_query(array_filter(['q' => $find, 'page' => $page > 1 ? $page : null], fn ($v) => $v !== null && $v !== ''));

if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_post();
    if (input('action') !== 'delete') { fail(400, 'Yêu cầu không đúng.'); }
    if (q('DELETE FROM reservations WHERE id = ?', [(int) input('id')])->rowCount() === 1) {
        flash('Đã xóa lượt đặt bàn.');
    } else {
        flash('Lượt đặt bàn này đã bị xóa rồi.', 'error');
    }
    redirect($url($page));
}

$where = '';
$params = [];
if ($find !== '') {
    // % và _ trong ô tìm là chữ thường, không phải ký tự đại diện.
    $where = ' WHERE guest_name LIKE ? OR phone LIKE ? OR email LIKE ?';
    $params = array_fill(0, 3, '%' . addcslashes($find, '%_\\') . '%');
}
$total = (int) q("SELECT COUNT(*) FROM reservations$where", $params)->fetchColumn();
$pages = max(1, (int) ceil($total / PER_PAGE));
$page = min($page, $pages);
// Lượt sắp tới lên trước, gần nhất trên cùng; lượt đã qua nằm dưới.
$rows = q("SELECT *, day < CURDATE() AS past FROM reservations$where ORDER BY past, ABS(DATEDIFF(day, CURDATE())), time, id LIMIT " . PER_PAGE . ' OFFSET ' . ($page - 1) * PER_PAGE, $params)->fetchAll();
page_top('Đặt bàn', 'admin');
?>
<main class="wrap">
    <h1>Đặt bàn</h1>
    <form method="get" action="/admin/reservations.php" class="search">
        <label>Tìm theo tên, số điện thoại hoặc email <input name="q" type="search" maxlength="100" value="<?= e($find) ?>"></label>
        <button class="btn">Tìm</button>
        <?php if ($find !== ''): ?><a class="btn quiet" href="/admin/reservations.php">Xem tất cả</a><?php endif ?>
    </form>
    <?php if (!$rows): ?><p><?= $find === '' ? 'Chưa có ai đặt bàn.' : 'Không tìm thấy lượt đặt bàn nào.' ?></p><?php else: ?>
    <p><?= $total ?> lượt đặt bàn</p>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Lúc</th><th>Khách</th><th>Số người</th><th>Lời nhắn</th><th></th></tr></thead>
        <tbody>
        <?php foreach ($rows as $r): ?>
            <tr<?= $r['past'] ? ' class="off"' : '' ?>>
                <td><strong><?= e(substr($r['time'], 0, 5)) ?></strong><br><?= date('d/m/Y', strtotime($r['day'])) ?><?= $r['past'] ? ' (đã qua)' : '' ?></td>
                <td><?= e($r['guest_name']) ?><br><?= e($r['phone']) ?><br><?= e($r['email']) ?></td>
                <td><?= $r['people'] ?> người</td>
                <td><?= e($r['message']) ?></td>
                <td><details class="confirm"><summary aria-label="Xóa lượt của <?= e($r['guest_name']) ?>">Xóa</summary>
                    <form method="post" action="<?= e($url($page)) ?>"><?= csrf_field() ?>
                        <input type="hidden" name="action" value="delete"><input type="hidden" name="id" value="<?= $r['id'] ?>">
                        <button class="btn danger">Xóa hẳn lượt này</button></form></details></td>
            </tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <?php endif ?>
    <?php if ($pages > 1): ?><p class="pages">
        <?php if ($page > 1): ?><a href="<?= e($url($page - 1)) ?>">Trang trước</a><?php endif ?>
        Trang <?= $page ?> trên <?= $pages ?>
        <?php if ($page < $pages): ?><a href="<?= e($url($page + 1)) ?>">Trang sau</a><?php endif ?>
    </p><?php endif ?>
</main>
<?php page_bottom();

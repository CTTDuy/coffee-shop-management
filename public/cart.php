<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

$lines = cart_lines();
$total = array_sum(array_column($lines, 'line_total'));
$g = current_guest();
$old = $_SESSION['checkout_old'] ?? [];
$errors = $_SESSION['checkout_errors'] ?? [];
unset($_SESSION['checkout_old'], $_SESSION['checkout_errors']);
page_top('Giỏ của bạn');
?>
<main class="wrap">
    <h1>Giỏ của bạn</h1>
    <?php if (!$lines): ?>
        <?php show_errors($errors) ?>
        <p>Giỏ đang trống. <a href="/#menu">Xem menu</a></p>
    <?php else: ?>
    <div class="cart">
    <div>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Món</th><th>Giá</th><th>Số lượng</th><th>Thành tiền</th><th></th></tr></thead>
        <tbody>
        <?php foreach ($lines as $l): ?>
            <tr>
                <td><div class="cart-drink"><img src="<?= e(drink_image($l['image'])) ?>" alt="" width="64" height="64"><?= e($l['name']) ?></div></td>
                <td><?= money($l['price']) ?></td>
                <td><form method="post" action="/cart_action.php"><?= csrf_field() ?>
                    <input type="hidden" name="action" value="update"><input type="hidden" name="drink_id" value="<?= $l['id'] ?>">
                    <input type="number" name="quantity" min="1" max="<?= MAX_QTY ?>" value="<?= $l['quantity'] ?>" aria-label="Số lượng <?= e($l['name']) ?>">
                    <button class="btn quiet">Đổi</button></form></td>
                <td><?= money($l['line_total']) ?></td>
                <td><form method="post" action="/cart_action.php"><?= csrf_field() ?>
                    <input type="hidden" name="action" value="remove"><input type="hidden" name="drink_id" value="<?= $l['id'] ?>">
                    <button class="btn quiet" aria-label="Bỏ <?= e($l['name']) ?>">Bỏ</button></form></td>
            </tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <form method="post" action="/cart_action.php"><?= csrf_field() ?><input type="hidden" name="action" value="clear"><button class="btn quiet">Bỏ hết giỏ</button></form>

    </div>
    <section class="panel">
        <p class="total">Tổng cộng <strong><?= money($total) ?></strong></p>
        <p>Bạn trả tiền tại quầy khi nhận món.</p>
        <?php show_errors($errors) ?>
        <form method="post" action="/checkout.php" class="stack">
            <?= csrf_field() ?>
            <input type="hidden" name="seen_total" value="<?= $total ?>">
            <div class="row2">
                <label>Tên người nhận <input name="customer_name" maxlength="80" required value="<?= e($old['customer_name'] ?? ($g ? $g['first_name'] . ' ' . $g['last_name'] : '')) ?>"></label>
                <label>Số điện thoại <input name="customer_phone" type="tel" maxlength="20" required value="<?= e($old['customer_phone'] ?? $g['phone'] ?? '') ?>"></label>
            </div>
            <label>Ghi chú <textarea name="note" maxlength="300" rows="2" placeholder="Ít đá, ít đường…"><?= e($old['note'] ?? '') ?></textarea></label>
            <button class="btn">Đặt món</button>
        </form>
    </section>
    </div>
    <?php endif ?>
</main>
<?php page_bottom();

<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

$drinks = q('SELECT * FROM drinks WHERE active = 1 ORDER BY id')->fetchAll();
$old = $_SESSION['reserve_old'] ?? [];
$errors = $_SESSION['reserve_errors'] ?? [];
unset($_SESSION['reserve_old'], $_SESSION['reserve_errors']);
$g = current_guest();
$val = fn (string $k, string $default = '') => e($old[$k] ?? $default);
page_top('Trang chủ');
?>
<section class="hero">
    <div class="wrap">
        <h1>Chọn món trước, tới quán là có</h1>
        <p>Đặt món ở đây rồi ghé lấy, trả tiền tại quầy. Muốn ngồi lại thì giữ một bàn.</p>
        <p class="actions"><a class="btn" href="#menu">Xem menu</a> <a class="btn quiet" href="#dat-ban">Đặt bàn</a></p>
    </div>
    <img src="/assets/img/nhom-ly.jpg" alt="Cappuccino, cà phê sữa đá, matcha và trà đào trong ly in logo chữ D" width="1400" height="1120">
</section>
<ul class="facts wrap">
    <li><strong>07:00 tới 22:00</strong>Mở cửa mỗi ngày</li>
    <li><strong>Trả tiền tại quầy</strong>Không cần thẻ hay chuyển khoản trước</li>
    <li><strong>Theo dõi đơn</strong>Xem quán pha tới đâu ngay trên trang</li>
</ul>
<main>
<section id="menu" class="wrap">
    <h2>Menu</h2>
    <?php if (!$drinks): ?><p>Hôm nay quán chưa có món nào.</p><?php endif ?>
    <div class="menu-grid">
        <?php foreach ($drinks as $d): ?>
            <article class="drink">
                <img src="<?= e(drink_image($d['image'])) ?>" alt="" width="800" height="600" loading="lazy">
                <h3><?= e($d['name']) ?></h3>
                <p class="price"><?= money($d['price']) ?></p>
                <form method="post" action="/cart_action.php">
                    <?= csrf_field() ?>
                    <input type="hidden" name="action" value="add">
                    <input type="hidden" name="drink_id" value="<?= $d['id'] ?>">
                    <input type="number" name="quantity" value="1" min="1" max="<?= MAX_QTY ?>" aria-label="Số lượng <?= e($d['name']) ?>">
                    <button class="btn">Thêm vào giỏ</button>
                </form>
            </article>
        <?php endforeach ?>
    </div>
</section>
<section id="dat-ban" class="wrap booking">
    <div class="booking-side">
        <h2>Đặt bàn</h2>
        <p>Quán nhận khách từ 07:00 tới 22:00 mỗi ngày.</p>
    </div>
    <div class="booking-form">
    <?php show_errors($errors) ?>
    <form method="post" action="/reserve.php" class="stack">
        <?= csrf_field() ?>
        <div class="row2">
            <label>Tên của bạn <input name="guest_name" maxlength="80" required value="<?= $val('guest_name', $g ? $g['first_name'] . ' ' . $g['last_name'] : '') ?>"></label>
            <label>Số điện thoại <input name="phone" type="tel" maxlength="20" required value="<?= $val('phone', $g['phone'] ?? '') ?>"></label>
        </div>
        <div class="row2">
            <label>Email <input name="email" type="email" maxlength="120" required value="<?= $val('email', $g['email'] ?? '') ?>"></label>
            <label>Số người <input name="people" type="number" min="1" max="50" required value="<?= $val('people', '2') ?>"></label>
        </div>
        <div class="row2">
            <label>Ngày <input name="day" type="date" min="<?= date('Y-m-d') ?>" required value="<?= $val('day') ?>"></label>
            <label>Giờ (07:00 tới 22:00) <input name="time" type="time" min="07:00" max="22:00" required value="<?= $val('time') ?>"></label>
        </div>
        <label>Lời nhắn <textarea name="message" maxlength="300" rows="3"><?= $val('message') ?></textarea></label>
        <button class="btn">Đặt bàn</button>
    </form>
    </div>
</section>
</main>
<?php page_bottom();

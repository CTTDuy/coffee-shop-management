<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

if (current_guest()) { redirect('/account.php'); }
$errors = [];
$in = [];
foreach (['username', 'first_name', 'last_name', 'phone', 'email'] as $k) { $in[$k] = input($k); }
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_post();
    $pass = $_POST['password'] ?? '';
    if (!preg_match('/^[a-z0-9_.]{3,30}$/i', $in['username'])) { $errors[] = 'Tên đăng nhập dài 3 tới 30 ký tự, chỉ gồm chữ không dấu, số, dấu chấm và gạch dưới.'; }
    if (!is_string($pass) || mb_strlen($pass) < 8 || strlen($pass) > 72) { $errors[] = 'Mật khẩu dài từ 8 tới 72 ký tự.'; }
    if ($in['last_name'] === '' || mb_strlen($in['last_name']) > 60) { $errors[] = 'Bạn điền tên nhé (tối đa 60 chữ).'; }
    if ($in['first_name'] === '' || mb_strlen($in['first_name']) > 60) { $errors[] = 'Bạn điền họ và tên lót nhé (tối đa 60 chữ).'; }
    if (!filter_var($in['email'], FILTER_VALIDATE_EMAIL) || mb_strlen($in['email']) > 120) { $errors[] = 'Email chưa đúng.'; }
    $errors = array_merge($errors, check_phone($in['phone']));
    if (!$errors) {
        try {
            q('INSERT INTO guests (username, password_hash, first_name, last_name, phone, email) VALUES (?, ?, ?, ?, ?, ?)',
                [$in['username'], password_hash($pass, PASSWORD_DEFAULT), $in['first_name'], $in['last_name'], $in['phone'], $in['email']]);
            login_as_user('guest', (int) db()->lastInsertId());
            flash('Đã tạo tài khoản. Chào ' . $in['last_name'] . '!');
            redirect('/account.php');
        } catch (PDOException $x) {
            if ($x->getCode() !== '23000') { throw $x; }
            $errors[] = 'Tên đăng nhập này có người dùng rồi.';
        }
    }
}
page_top('Tạo tài khoản');
?>
<main class="wrap narrow">
    <h1>Tạo tài khoản</h1>
    <?php show_errors($errors) ?>
    <form method="post" class="stack">
        <?= csrf_field() ?>
        <label>Tên đăng nhập <input name="username" required maxlength="30" autocomplete="username" value="<?= e($in['username']) ?>"></label>
        <label>Mật khẩu (từ 8 ký tự) <input name="password" type="password" required minlength="8" maxlength="72" autocomplete="new-password"></label>
        <div class="row2">
            <label>Họ và tên lót <input name="first_name" required maxlength="60" value="<?= e($in['first_name']) ?>"></label>
            <label>Tên <input name="last_name" required maxlength="60" value="<?= e($in['last_name']) ?>"></label>
        </div>
        <div class="row2">
            <label>Số điện thoại <input name="phone" type="tel" required maxlength="20" value="<?= e($in['phone']) ?>"></label>
            <label>Email <input name="email" type="email" required maxlength="120" value="<?= e($in['email']) ?>"></label>
        </div>
        <button class="btn">Tạo tài khoản</button>
    </form>
    <p>Đã có tài khoản? <a href="/login.php">Đăng nhập</a></p>
</main>
<?php page_bottom();

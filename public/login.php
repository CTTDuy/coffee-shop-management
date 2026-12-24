<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

if (current_guest()) { redirect('/account.php'); }
$errors = [];
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_post();
    $id = try_login('guest', $errors);
    if ($id !== null) {
        login_as_user('guest', $id);
        redirect('/');
    }
}
page_top('Đăng nhập');
?>
<main class="wrap narrow">
    <h1>Đăng nhập</h1>
    <?php show_errors($errors) ?>
    <form method="post" class="stack">
        <?= csrf_field() ?>
        <label>Tên đăng nhập <input name="username" required autocomplete="username" value="<?= e(input('username')) ?>"></label>
        <label>Mật khẩu <input name="password" type="password" required autocomplete="current-password"></label>
        <button class="btn">Đăng nhập</button>
    </form>
    <p>Chưa có tài khoản? <a href="/register.php">Tạo tài khoản</a></p>
</main>
<?php page_bottom();

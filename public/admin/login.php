<?php
declare(strict_types=1);
require dirname(__DIR__, 2) . '/src/bootstrap.php';

if (current_admin()) { redirect('/admin/'); }
$errors = [];
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    require_post();
    $a = q('SELECT id, password_hash FROM admins WHERE username = ?', [mb_scrub(input('username'))])->fetch();
    if (password_ok($a ?: null)) {
        login_as_user('admin', $a['id']);
        redirect('/admin/');
    }
    $errors[] = 'Sai tên đăng nhập hoặc mật khẩu.';
}
page_top('Đăng nhập quản lý', 'admin');
?>
<main class="wrap narrow">
    <h1>Quản lý quán</h1>
    <?php show_errors($errors) ?>
    <form method="post" class="stack">
        <?= csrf_field() ?>
        <label>Tên đăng nhập <input name="username" required maxlength="30" autocomplete="username" value="<?= e(input('username')) ?>"></label>
        <label>Mật khẩu <input name="password" type="password" required autocomplete="current-password"></label>
        <button class="btn">Đăng nhập</button>
    </form>
</main>
<?php page_bottom();

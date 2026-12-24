<?php
declare(strict_types=1);

function page_top(string $title, string $area = 'guest'): void
{
    header('Content-Type: text/html; charset=utf-8');
    header("Content-Security-Policy: default-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'");
    header('X-Content-Type-Options: nosniff');
    header('Referrer-Policy: same-origin');
    $links = $area === 'admin' ? admin_links() : guest_links();
    ?>
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title><?= e($title) ?> · D Coffee</title>
    <link rel="icon" href="/assets/icon.svg?v=2">
    <link rel="stylesheet" href="/assets/style.css?v=<?= filemtime($_SERVER['DOCUMENT_ROOT'] . '/assets/style.css') ?>">
</head>
<body class="area-<?= e($area) ?>">
<header class="site-head">
    <div class="wrap">
        <a class="brand" href="<?= $area === 'admin' ? '/admin/' : '/' ?>"><img src="/assets/icon.svg?v=2" alt="" width="36" height="36">D Coffee</a>
        <nav class="site-nav">
            <?php foreach ($links as $href => $label): ?>
                <a href="<?= e($href) ?>"<?= $href === strtok($_SERVER['REQUEST_URI'], '?') ? ' aria-current="page"' : '' ?>><?= e($label) ?></a>
            <?php endforeach ?>
            <?php if ($area === 'admin' ? current_admin() : current_guest()): ?>
                <form method="post" action="<?= $area === 'admin' ? '/admin/logout.php' : '/logout.php' ?>"><?= csrf_field() ?><button class="btn quiet">Đăng xuất</button></form>
            <?php endif ?>
        </nav>
    </div>
</header>
<?php
    if ($f = take_flash()) {
        echo '<div class="wrap"><p class="alert ' . e($f[0]) . '" role="status">' . e($f[1]) . '</p></div>';
    }
}

function guest_links(): array
{
    $n = cart_count();
    $links = ['/#menu' => 'Menu', '/#dat-ban' => 'Đặt bàn', '/cart.php' => $n ? "Giỏ ($n)" : 'Giỏ'];
    $g = current_guest();
    return $links + ($g ? ['/account.php' => $g['username']] : ['/login.php' => 'Đăng nhập']);
}

function admin_links(): array
{
    return current_admin() ? [
        '/admin/' => 'Tổng quan', '/admin/orders.php' => 'Đơn hàng', '/admin/menu.php' => 'Menu',
        '/admin/reservations.php' => 'Đặt bàn', '/' => 'Xem trang khách',
    ] : ['/' => 'Xem trang khách'];
}

function page_bottom(): void
{
    ?>
<footer class="site-foot">
    <div class="wrap">
        <p>D Coffee, bài cuối kỳ của CTTD &amp; TTK, 2020. Làm nốt năm 2026.</p>
        <p><a href="/admin/">Quản lý quán</a></p>
    </div>
</footer>
</body>
</html>
<?php
}

/** Báo lỗi của form, in ngay trên form. */
function show_errors(array $errors): void
{
    foreach ($errors as $m) { echo '<p class="alert error" role="alert">' . e($m) . '</p>'; }
}

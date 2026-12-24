<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

require_post();
unset($_SESSION['guest_id'], $_SESSION['cart']);
session_regenerate_id(true);
flash('Đã đăng xuất.');
redirect('/');

<?php
declare(strict_types=1);
require dirname(__DIR__) . '/src/bootstrap.php';

require_post();
$in = [];
foreach (['guest_name', 'phone', 'email', 'people', 'day', 'time', 'message'] as $k) { $in[$k] = input($k); }
$errors = check_person($in['guest_name'], $in['phone']);
if (!filter_var($in['email'], FILTER_VALIDATE_EMAIL) || mb_strlen($in['email']) > 120) { $errors[] = 'Email chưa đúng.'; }
$people = filter_var($in['people'], FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 50]]);
if ($people === false) { $errors[] = 'Số người từ 1 tới 50.'; }
if (mb_strlen($in['message']) > 300) { $errors[] = 'Lời nhắn dài quá 300 chữ.'; }
$at = DateTimeImmutable::createFromFormat('!Y-m-d H:i', $in['day'] . ' ' . $in['time']);
if (!$at || $at->format('Y-m-d H:i') !== $in['day'] . ' ' . $in['time']) {
    $errors[] = 'Ngày hoặc giờ chưa đúng.';
} else {
    if ($in['time'] < '07:00' || $in['time'] > '22:00') { $errors[] = 'Quán nhận khách từ 07:00 tới 22:00.'; }
    if ($at <= new DateTimeImmutable()) { $errors[] = 'Giờ này đã qua rồi, bạn chọn giờ khác nhé.'; }
    if ($at > new DateTimeImmutable('+1 year')) { $errors[] = 'Quán chỉ nhận đặt trước trong vòng một năm.'; }
}
if ($errors) {
    $_SESSION['reserve_old'] = $in;
    $_SESSION['reserve_errors'] = $errors;
    redirect('/#dat-ban');
}
q('INSERT INTO reservations (guest_name, phone, email, people, day, time, message) VALUES (?, ?, ?, ?, ?, ?, ?)',
    [$in['guest_name'], $in['phone'], $in['email'], $people, $in['day'], $in['time'], $in['message']]);
flash('Đã giữ bàn cho ' . $people . ' người lúc ' . $at->format('H:i, d/m/Y') . '.');
redirect('/');

<?php
declare(strict_types=1);
// Mọi trang đều nạp file này đầu tiên: CSDL, phiên đăng nhập, chống giả mạo form, hàm dùng chung.

session_start();

const ORDER_STATUS = [
    'new' => 'Mới', 'making' => 'Đang pha', 'ready' => 'Chờ lấy',
    'paid' => 'Đã thanh toán', 'cancelled' => 'Đã hủy',
];
// Từ trạng thái này được chuyển sang những trạng thái nào.
const ORDER_NEXT = [
    'new' => ['making', 'cancelled'], 'making' => ['ready', 'cancelled'],
    'ready' => ['paid', 'cancelled'], 'paid' => [], 'cancelled' => [],
];
const MAX_QTY = 50;

function db(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $dsn = sprintf('mysql:host=%s;dbname=%s;charset=utf8mb4', getenv('DB_HOST') ?: 'localhost', getenv('DB_NAME') ?: 'coffeeshop');
        $pdo = new PDO($dsn, getenv('DB_USER') ?: 'coffee', getenv('DB_PASS') ?: '', [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_EMULATE_PREPARES => false,
        ]);
        $pdo->exec("SET time_zone = '+07:00'");
    }
    return $pdo;
}

/** Chạy câu lệnh có tham số. Không bao giờ ghép dữ liệu người dùng vào $sql. */
function q(string $sql, array $params = []): PDOStatement
{
    $st = db()->prepare($sql);
    $st->execute($params);
    return $st;
}

function e(mixed $v): string { return htmlspecialchars((string) $v, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8'); }
function money(int $v): string { return number_format($v, 0, ',', '.') . ' đ'; }

function redirect(string $to): never { header("Location: $to", true, 303); exit; }

function fail(int $code, string $message): never
{
    http_response_code($code);
    page_top('Có lỗi');
    echo '<main class="wrap narrow"><h1>Không làm được</h1><p>' . e($message) . '</p><p><a href="/">Về trang chủ</a></p></main>';
    page_bottom();
    exit;
}

function flash(string $message, string $kind = 'ok'): void { $_SESSION['flash'] = [$kind, $message]; }
function take_flash(): ?array { $f = $_SESSION['flash'] ?? null; unset($_SESSION['flash']); return $f; }

/** Lấy một ô chữ của form; mảng hoặc thiếu thì coi là rỗng. */
function input(string $key, ?array $from = null): string
{
    $v = ($from ?? $_POST)[$key] ?? '';
    return is_string($v) ? trim(mb_scrub($v, 'UTF-8')) : '';
}

function csrf_token(): string { return $_SESSION['csrf'] ??= bin2hex(random_bytes(32)); }
function csrf_field(): string { return '<input type="hidden" name="csrf" value="' . csrf_token() . '">'; }

/** Trang chỉ nhận POST thì gọi hàm này đầu tiên. */
function require_post(): void
{
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') { header('Allow: POST'); fail(405, 'Trang này chỉ nhận dữ liệu gửi từ form.'); }
    if (!hash_equals(csrf_token(), input('csrf'))) { fail(403, 'Phiên làm việc đã hết hạn. Hãy tải lại trang rồi thử lại.'); }
}

function login_as_user(string $kind, int $id): void
{
    session_regenerate_id(true);
    $_SESSION[$kind . '_id'] = $id;
    unset($_SESSION['csrf']);
}

function current_guest(): ?array
{
    static $g = false;
    if ($g === false) { $g = isset($_SESSION['guest_id']) ? (q('SELECT * FROM guests WHERE id = ?', [$_SESSION['guest_id']])->fetch() ?: null) : null; }
    return $g;
}

function current_admin(): ?array
{
    static $a = false;
    if ($a === false) { $a = isset($_SESSION['admin_id']) ? (q('SELECT * FROM admins WHERE id = ?', [$_SESSION['admin_id']])->fetch() ?: null) : null; }
    return $a;
}

function require_admin(): array { return current_admin() ?? redirect('/admin/login.php'); }

function drink_image(string $image): string
{
    return $image === '' ? '/assets/img/no-photo.svg' : (str_starts_with($image, 'seed/') ? '/assets/img/' . substr($image, 5) : '/upload/' . rawurlencode($image));
}

/** Giỏ chỉ giữ mã món và số lượng. Tên và giá luôn đọc lại từ CSDL. */
function cart(): array { return $_SESSION['cart'] ?? []; }
function cart_count(): int { return array_sum(cart()); }
function cart_lines(): array
{
    $cart = cart();
    if (!$cart) { return []; }
    $in = implode(',', array_fill(0, count($cart), '?'));
    $rows = q("SELECT * FROM drinks WHERE active = 1 AND id IN ($in) ORDER BY name", array_keys($cart))->fetchAll();
    return array_map(fn ($d) => $d + ['quantity' => $cart[$d['id']], 'line_total' => $cart[$d['id']] * $d['price']], $rows);
}

function check_phone(string $phone): array
{
    return preg_match('/^\+?[0-9 .-]{8,20}$/', $phone) ? [] : ['Số điện thoại chưa đúng.'];
}

function check_person(string $name, string $phone): array
{
    $errors = $name === '' || mb_strlen($name) > 80 ? ['Bạn điền tên nhé (tối đa 80 chữ).'] : [];
    return array_merge($errors, check_phone($phone));
}

/** So mật khẩu vừa gửi với tài khoản tìm được; không có tài khoản vẫn tính để thời gian trả lời như nhau. */
function password_ok(?array $account): bool
{
    static $dummy = '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi';
    $pass = $_POST['password'] ?? '';
    return is_string($pass) && password_verify($pass, $account['password_hash'] ?? $dummy) && $account !== null;
}

require __DIR__ . '/layout.php';

<?php
declare(strict_types=1);
require dirname(__DIR__, 2) . '/src/bootstrap.php';

require_admin();
const UPLOAD_DIR = __DIR__ . '/../upload/';
const MAX_IMAGE = 3 * 1024 * 1024;
const IMAGE_EXT = ['image/jpeg' => 'jpg', 'image/png' => 'png', 'image/webp' => 'webp'];

/** Lưu ảnh vừa gửi lên. Trả về tên file mới, '' nếu không chọn ảnh, null nếu ảnh không dùng được (lý do nằm trong $errors). */
function save_image(array &$errors): ?string
{
    $f = $_FILES['image'] ?? null;
    if ($f === null || $f['error'] === UPLOAD_ERR_NO_FILE) { return ''; }
    if (in_array($f['error'], [UPLOAD_ERR_INI_SIZE, UPLOAD_ERR_FORM_SIZE], true) || (is_int($f['size']) && $f['size'] > MAX_IMAGE)) {
        $errors[] = 'Ảnh nặng quá 3 MB.';
        return null;
    }
    if ($f['error'] !== UPLOAD_ERR_OK) {
        $errors[] = 'Ảnh chưa tải lên được. Bạn thử lại nhé.';
        return null;
    }
    // Xem nội dung file để biết loại ảnh, không tin tên file hay loại do trình duyệt khai.
    $type = (new finfo(FILEINFO_MIME_TYPE))->file($f['tmp_name']);
    $size = @getimagesize($f['tmp_name']);
    if (!isset(IMAGE_EXT[$type]) || !$size || $size['mime'] !== $type || $size[0] < 1 || $size[1] < 1) {
        $errors[] = 'File này không phải ảnh JPG, PNG hay WebP.';
        return null;
    }
    $name = bin2hex(random_bytes(16)) . '.' . IMAGE_EXT[$type];
    if (!move_uploaded_file($f['tmp_name'], UPLOAD_DIR . $name)) {
        $errors[] = 'Không lưu được ảnh vào thư mục upload.';
        return null;
    }
    return $name;
}

/** Chỉ xóa file do save_image() đặt tên. Ảnh mẫu "seed/…" không khớp nên luôn còn. */
function drop_image(string $name): void
{
    if (preg_match('/^[0-9a-f]{32}\.(jpg|png|webp)$/D', $name)) { @unlink(UPLOAD_DIR . $name); }
}

$errors = [];
$form = null;
if ($_SERVER['REQUEST_METHOD'] === 'POST') {
    // Gửi quá post_max_size thì PHP bỏ hết dữ liệu, kể cả mã csrf. Báo đúng lý do thay vì "hết phiên".
    if (!$_POST && (int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > ini_parse_quantity((string) ini_get('post_max_size'))) {
        flash('Ảnh nặng quá 3 MB. Chưa lưu gì cả.', 'error');
        redirect('/admin/menu.php');
    }
    require_post();
    $action = input('action');
    if (!in_array($action, ['add', 'edit', 'hide', 'show', 'delete'], true)) { fail(400, 'Yêu cầu không đúng.'); }
    $id = $action === 'add' ? 0 : (int) input('id');
    $new = '';
    if ($action === 'add' || $action === 'edit') {
        $form = ['id' => $id, 'name' => input('name'), 'price' => input('price')];
        if ($form['name'] === '' || !mb_check_encoding($form['name'], 'UTF-8') || mb_strlen($form['name']) > 150) { $errors[] = 'Tên món dài từ 1 tới 150 chữ.'; }
        if (!preg_match('/^\d{1,8}$/D', $form['price']) || (int) $form['price'] < 1000 || (int) $form['price'] > 10000000) { $errors[] = 'Giá là số nguyên từ 1.000 tới 10.000.000 đồng.'; }
        if (!$errors) { $new = save_image($errors); }
    }
    if (!$errors) {
        $old = '';
        $gone = false;
        $name = '';
        db()->beginTransaction();
        try {
            if ($action === 'add') {
                $name = $form['name'];
                q('INSERT INTO drinks (name, price, image) VALUES (?, ?, ?)', [$name, (int) $form['price'], $new]);
            } else {
                $drink = q('SELECT * FROM drinks WHERE id = ? FOR UPDATE', [$id])->fetch();
                $gone = !$drink;
                $name = $drink['name'] ?? '';
                if ($gone) {
                    // Món không còn: không làm gì, báo ở dưới.
                } elseif ($action === 'edit') {
                    $name = $form['name'];
                    q('UPDATE drinks SET name = ?, price = ?, image = ? WHERE id = ?', [$name, (int) $form['price'], $new ?: $drink['image'], $id]);
                    if ($new !== '') { $old = $drink['image']; }
                } elseif ($action === 'delete') {
                    q('DELETE FROM drinks WHERE id = ?', [$id]);
                    $old = $drink['image'];
                } else {
                    q('UPDATE drinks SET active = ? WHERE id = ?', [$action === 'show' ? 1 : 0, $id]);
                }
            }
            db()->commit();
        } catch (Throwable $t) {
            db()->rollBack();
            drop_image($new);
            if (!$t instanceof PDOException || $t->getCode() !== '23000') { throw $t; }
            $errors[] = 'Đã có món tên này. Chữ hoa, chữ thường và dấu không làm thành tên khác.';
        }
        if (!$errors) {
            drop_image($gone ? $new : $old);
            if ($gone) {
                flash('Món này đã bị xóa rồi.', 'error');
            } else {
                flash(['add' => 'Đã thêm ', 'edit' => 'Đã lưu ', 'hide' => 'Đã ẩn ', 'show' => 'Đã bán lại ', 'delete' => 'Đã xóa '][$action] . $name . '.');
            }
            redirect('/admin/menu.php');
        }
    }
}

if ($form === null && input('edit', $_GET) !== '') {
    $form = q('SELECT id, name, price FROM drinks WHERE id = ?', [(int) input('edit', $_GET)])->fetch() ?: null;
    if (!$form) {
        flash('Không tìm thấy món này.', 'error');
        redirect('/admin/menu.php');
    }
}
$form ??= ['id' => 0, 'name' => '', 'price' => ''];
$editing = $form['id'] > 0;
$drinks = q('SELECT * FROM drinks ORDER BY id')->fetchAll();
page_top('Menu', 'admin');
?>
<main class="wrap">
    <h1>Menu</h1>
    <section class="narrow">
        <h2><?= $editing ? 'Sửa món' : 'Thêm món' ?></h2>
        <?php show_errors($errors) ?>
        <form method="post" action="/admin/menu.php" enctype="multipart/form-data" class="stack">
            <?= csrf_field() ?>
            <input type="hidden" name="action" value="<?= $editing ? 'edit' : 'add' ?>">
            <?php if ($editing): ?><input type="hidden" name="id" value="<?= $form['id'] ?>"><?php endif ?>
            <div class="row2">
                <label>Tên món <input name="name" required maxlength="150" value="<?= e($form['name']) ?>"></label>
                <label>Giá (đồng) <input name="price" type="number" required min="1000" max="10000000" step="1" value="<?= e($form['price']) ?>"></label>
            </div>
            <label>Ảnh JPG, PNG hoặc WebP, tối đa 3 MB<?= $editing ? '. Để trống thì giữ ảnh cũ' : '' ?>
                <input name="image" type="file" accept="image/jpeg,image/png,image/webp"></label>
            <p><button class="btn"><?= $editing ? 'Lưu' : 'Thêm món' ?></button>
                <?php if ($editing): ?><a class="btn quiet" href="/admin/menu.php">Thôi</a><?php endif ?></p>
        </form>
    </section>
    <h2>Các món (<?= count($drinks) ?>)</h2>
    <?php if (!$drinks): ?><p>Chưa có món nào.</p><?php else: ?>
    <div class="table-scroll"><table class="list">
        <thead><tr><th>Ảnh</th><th>Tên món</th><th>Giá</th><th>Trên menu</th><th></th></tr></thead>
        <tbody>
        <?php foreach ($drinks as $d): ?>
            <tr<?= $d['active'] ? '' : ' class="off"' ?>>
                <td><img src="<?= e(drink_image($d['image'])) ?>" alt="" width="80" height="60" loading="lazy"></td>
                <td><?= e($d['name']) ?></td>
                <td><?= money($d['price']) ?></td>
                <td><?= $d['active'] ? 'Đang bán' : 'Đang ẩn' ?></td>
                <td><div class="actions">
                    <a class="btn quiet" href="/admin/menu.php?edit=<?= $d['id'] ?>" aria-label="Sửa <?= e($d['name']) ?>">Sửa</a>
                    <form method="post" action="/admin/menu.php"><?= csrf_field() ?>
                        <input type="hidden" name="action" value="<?= $d['active'] ? 'hide' : 'show' ?>"><input type="hidden" name="id" value="<?= $d['id'] ?>">
                        <button class="btn quiet" aria-label="<?= $d['active'] ? 'Ẩn' : 'Bán lại' ?> <?= e($d['name']) ?>"><?= $d['active'] ? 'Ẩn' : 'Bán lại' ?></button></form>
                    <details class="confirm"><summary aria-label="Xóa <?= e($d['name']) ?>">Xóa</summary>
                        <form method="post" action="/admin/menu.php"><?= csrf_field() ?>
                            <input type="hidden" name="action" value="delete"><input type="hidden" name="id" value="<?= $d['id'] ?>">
                            <button class="btn danger">Xóa hẳn món này</button></form></details>
                </div></td>
            </tr>
        <?php endforeach ?>
        </tbody>
    </table></div>
    <p>Đơn cũ vẫn giữ tên và giá lúc bán, kể cả khi món đã xóa.</p>
    <?php endif ?>
</main>
<?php page_bottom();

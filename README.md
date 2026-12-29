# D Coffee

[![Tests](https://github.com/CTTDuy/coffee-shop-management/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/CTTDuy/coffee-shop-management/actions/workflows/tests.yml?query=branch%3Amain)

*[English below](#english)*

Đây là bài cuối kỳ môn Công nghệ phần mềm năm 2020 của hai sinh viên, CTTD & TTK: một trang web cho quán cà phê.

Hồi đó phần thanh toán chưa xong. Khách bỏ món vào giỏ được, nhưng nút "Check out" bấm vào không có gì xảy ra. Bản này làm nốt phần còn thiếu, và sửa các lỗi của bản cũ.

Hồi đó sai gì, giờ sửa thế nào: xem [So với bản 2020](docs/SO-VOI-BAN-2020.md).

![Trang chủ](docs/trang-chu.png)

![Trang đơn hàng của quán](docs/don-hang.png)

## Làm được gì

Khách:

- Xem menu, bỏ món vào giỏ, đặt món. Không cần tài khoản.
- Xem đơn của mình đang ở bước nào.
- Đặt bàn trước.
- Đăng ký, đăng nhập.

Quán:

- Nhận đơn và chuyển từng bước: mới, đang pha, chờ lấy, đã thanh toán. Đơn chưa thanh toán thì hủy được.
- Thêm, sửa, ẩn, xóa món, kèm ảnh.
- Xem, tìm, xóa đặt bàn.
- Xem doanh thu hôm nay và 7 ngày. Chỉ tính đơn đã thanh toán, vào ngày quán nhận tiền.

Khách trả tiền tại quầy, rồi quán bấm "Đã nhận tiền".

## Chạy thử

Cần có Docker. Mở terminal trong thư mục này rồi gõ:

```bash
docker compose up -d --build
```

Mở <http://127.0.0.1:8430>. Trang của quán ở <http://127.0.0.1:8430/admin/>.

| Tài khoản mẫu | Tên | Mật khẩu |
|---|---|---|
| Quán | `admin` | `demo-admin-2020` |
| Khách | `khach` | `demo-khach-2020` |

**Mật khẩu này ai cũng đọc được, nên chỉ dùng trên máy mình.** Đừng đưa thẳng trang này lên mạng.

Dừng lại, dữ liệu vẫn còn:

```bash
docker compose down
```

Dừng và xóa sạch dữ liệu (đơn hàng, đặt bàn, tài khoản, món đã thêm):

```bash
docker compose down -v
```

Ảnh món bạn tải lên nằm riêng ở `public/upload/`, lệnh trên không xóa. Muốn bỏ thì xóa tay.

## Chạy kiểm tra

Bật trang lên trước, rồi:

```bash
python3 tests/test_app.py
```

Kiểm riêng phần chặn thử mật khẩu (sai năm lần thì phải đợi 15 phút):

```bash
python3 tests/test_login_limit.py
```

Kiểm riêng doanh thu tính theo ngày nhận tiền:

```bash
python3 tests/test_paid_day.py
```

Bài kiểm tra tạo đơn và tài khoản thử trong dữ liệu. Muốn sạch lại thì chạy `docker compose down -v` rồi bật lại. Lệnh này xóa cả dữ liệu bạn đã nhập.

## Trong thư mục có gì

```
public/       các trang khách mở được
  admin/      trang của quán
  assets/     CSS, ảnh và phông chữ
  upload/     ảnh món do quán tải lên
src/          phần dùng chung: kết nối dữ liệu, đăng nhập, khung trang
database/     tạo bảng và dữ liệu mẫu
docker/       cấu hình máy chủ
tests/        bài kiểm tra tự động
docs/         so sánh với bản 2020, nguồn ảnh, ảnh chụp màn hình
```

Viết bằng PHP thuần và MariaDB, không dùng framework.

## Chưa làm

- Những thứ cần có để đưa lên mạng: HTTPS, chỗ đổi mật khẩu, quên mật khẩu.
- Trả tiền bằng thẻ hay ví điện tử.
- Tài khoản riêng cho thu ngân và người pha chế. Hiện cả quán dùng chung một loại tài khoản quản lý.

## Ảnh và phông chữ

Hình món là hình 3D tự dựng, không phải ảnh chụp. Nguồn và giấy phép của từng ảnh: [docs/NGUON-ANH.md](docs/NGUON-ANH.md).

Phông chữ [Bricolage Grotesque](public/assets/fonts/OFL-BricolageGrotesque.txt) và [Be Vietnam Pro](public/assets/fonts/OFL-BeVietnamPro.txt), đều theo giấy phép OFL.

---

## English

This was a 2020 final project for a Software Engineering course, made by two students, CTTD & TTK: a website for a coffee shop.

Checkout was never finished. You could fill a cart, but the "Check out" button did nothing. This version finishes that part and fixes the old version's bugs. The [comparison with the 2020 version](docs/SO-VOI-BAN-2020.md) is in Vietnamese.

The site itself is in Vietnamese too.

### What it does

Customers can:

- browse the menu, fill a cart and order, without an account
- see which step their order has reached
- book a table
- sign up and log in

The shop can:

- move each order along: new, making, ready, paid. Unpaid orders can be cancelled
- add, edit, hide and delete drinks, with photos
- view, search and delete bookings
- see revenue for today and the last 7 days, counting paid orders only, on the day they were paid

Customers pay at the counter, then the shop marks the order as paid.

### Run it

You need Docker. In this folder:

```bash
docker compose up -d --build
```

Open <http://127.0.0.1:8430>. The shop's side is at <http://127.0.0.1:8430/admin/>.

| Sample account | Username | Password |
|---|---|---|
| Shop | `admin` | `demo-admin-2020` |
| Customer | `khach` | `demo-khach-2020` |

**Anyone can read these passwords, so use them only on your own machine.** Don't put this site online as it is.

```bash
docker compose down       # stop, keep the data
docker compose down -v    # stop and delete all data
```

Photos you uploaded stay in `public/upload/`. Delete them by hand if you don't want them.

### Run the tests

With the site running:

```bash
python3 tests/test_app.py
```

To check the login limit on its own (five wrong tries, then a 15-minute wait):

```bash
python3 tests/test_login_limit.py
```

To check that revenue counts on the day an order is paid:

```bash
python3 tests/test_paid_day.py
```

The tests leave sample orders and accounts in the data. To start clean, run `docker compose down -v` and start the site again. This also deletes anything you entered yourself.

### Not done

- What a public site needs: HTTPS, and a way to change or reset a password.
- Card or e-wallet payments.
- Separate accounts for cashiers and baristas. The whole shop shares one kind of admin account.

Built with plain PHP and MariaDB, no framework.

The drink pictures are 3D renders made for this site, not photos. Image sources and licences: [docs/NGUON-ANH.md](docs/NGUON-ANH.md). The fonts, [Bricolage Grotesque](public/assets/fonts/OFL-BricolageGrotesque.txt) and [Be Vietnam Pro](public/assets/fonts/OFL-BeVietnamPro.txt), are under the OFL.

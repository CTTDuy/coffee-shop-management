# So với bản 2020

Mở lại bài cuối kỳ sau sáu năm, đọc từng file, và ghi lại những chỗ sai. Nhiều chỗ bấm thử thì thấy ổn, phải đọc mã mới thấy sai.

Nếu bạn đang làm một bài tương tự, đây là những chỗ nên xem lại trước khi nộp.

| Hồi đó | Bây giờ | Vì sao |
|---|---|---|
| Nút "Check out" không làm gì. Cũng không có bảng nào để lưu đơn. | Đặt món tạo ra một đơn thật, quán nhận và chuyển từng bước tới khi thanh toán. | Giỏ hàng mà không ra được đơn thì quán chẳng bán được gì. |
| Trình duyệt gửi giá món lên, máy chủ tin luôn. | Giỏ chỉ giữ mã món và số lượng. Giá đọc lại từ cơ sở dữ liệu. | Ai cũng sửa được thứ trình duyệt gửi đi. Ly cà phê có thể thành 1 đồng. |
| Mật khẩu lưu nguyên chữ, còn hiện ra ở trang thông tin khách. | Chỉ lưu bản băm, không trang nào hiện mật khẩu. | Lộ dữ liệu một lần là lộ luôn mật khẩu khách hay dùng ở nơi khác. |
| Khách đăng nhập xong thì tên được ghi vào cookie, và trang tin luôn cookie đó. | Máy chủ giữ phiên đăng nhập. | Sửa cookie thành tên người khác là xem được thông tin của họ. |
| Trang đầu của quản lý có khóa. Trang sửa menu và trang đặt bàn phía sau thì không. | Trang quản lý nào cũng kiểm đăng nhập trước. | Biết địa chỉ là vào thẳng được. Khóa cửa trước mà bỏ ngỏ cửa sau. |
| Xóa đặt bàn theo tên khách, bằng một đường link. | Xóa theo mã của từng lượt đặt, bằng form có mã chống giả mạo. | Hai khách trùng tên thì mất cả hai. Link thì chỉ cần mở là xóa. |
| Ghép thẳng chữ người dùng gõ vào câu SQL ở trang đăng nhập và trang đặt bàn. | Câu SQL và dữ liệu luôn gửi riêng. | Gõ khéo một chút là đổi được cả câu lệnh. |
| Chỉ trình duyệt kiểm đuôi file ảnh. Máy chủ nhận mọi thứ. | Máy chủ xem nội dung file, giới hạn 3 MB, tự đặt tên mới. | Bỏ qua trình duyệt là tải được cả file mã lên máy chủ. |

## Lỗi vui nhất

Form đặt bàn lưu số điện thoại vào cột email, và email vào cột điện thoại.

Nhìn trang thì không thấy, vì trang quản lý cũng in hai cột đó ngược nhau. Hai lỗi che cho nhau, nhìn lên màn hình thì đúng hết. Chỉ mở cơ sở dữ liệu ra mới biết.

Nên khi kiểm tra, đừng chỉ nhìn màn hình. Hãy xem cả thứ đã được lưu.

## Ba điều rút ra

1. **Đừng tin thứ trình duyệt gửi lên.** Giá, tên đăng nhập, loại file: máy chủ phải tự kiểm lại. Một nửa số lỗi ở trên là từ đây mà ra.
2. **Thử cả đường không ai đi.** Chưa đăng nhập mà mở thẳng trang quản lý thì sao? Hai khách trùng tên thì sao?
3. **Còn dở thì ghi là còn dở.** Một nút bấm không làm gì khó chịu hơn là không có nút.

## Thứ giữ lại

Các phần chính của trang: menu, giỏ, đặt bàn, trang quản lý. Và dòng tên "CTTD & TTK, 2020". Giao diện thì đã làm lại.

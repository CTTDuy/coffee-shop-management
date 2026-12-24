#!/usr/bin/env python3
"""Kiểm tra giới hạn đăng nhập sai. Chạy trong thư mục dự án, khi trang đang bật.

Cần `docker compose` để dọn bảng login_attempts, vì bài này tự khóa chính mình.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from test_app import ADMIN, RUN, Browser, admin_in, check, failed, guest_in, login, passed

SQL = ["docker", "compose", "exec", "-T", "db", "sh", "-c",
       'mariadb -N -u"$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE"']
GUEST = ("khach", "demo-khach-2020")


def sql(text):
    return subprocess.run(SQL, input=text, capture_output=True, text=True, check=True).stdout.strip()


def tries(name, times, path="/login.php"):
    return [login(Browser(), name, "sai-mat-khau", path).status for _ in range(times)]


def main():
    sql("DELETE FROM login_attempts")
    try:
        for path, (name, password), inside in (("/login.php", GUEST, guest_in), ("/admin/login.php", ADMIN, admin_in)):
            check(f"{path}: năm lần sai đầu vẫn được thử, lần sáu bị chặn", tries(name, 6, path) == [200] * 5 + [429])
            b = Browser()
            check(f"{path}: đang bị chặn thì mật khẩu đúng cũng không vào được",
                  login(b, name, password, path).status == 429 and not inside(b))
        check("Tên khác không bị chặn lây", tries("khac" + RUN, 1) == [200])

        sql("UPDATE login_attempts SET tried_at = NOW() - INTERVAL 16 MINUTE")
        b = Browser()
        login(b, *GUEST)
        check("Hết 15 phút thì đăng nhập lại được", guest_in(b))

        tries(GUEST[0], 4)
        login(Browser(), *GUEST)
        check("Đăng nhập đúng thì đếm lại từ đầu", tries(GUEST[0], 5) == [200] * 5)

        sql("DELETE FROM login_attempts")
        with ThreadPoolExecutor(12) as pool:
            got = list(pool.map(lambda _: tries("cung-luc" + RUN, 1)[0], range(12)))
        check("Mười hai yêu cầu cùng lúc: không quá năm lần được thử", got.count(200) <= 5 and set(got) <= {200, 429}, got)

        sql("DELETE FROM login_attempts")
        got = [tries(f"t{i}{RUN}", 1)[0] for i in range(51)]
        check("Đổi tên liên tục vẫn bị chặn ở lần 51", got == [200] * 50 + [429], got)
    finally:
        sql("DELETE FROM login_attempts")
    print(f"\n{len(passed)} đạt, {len(failed)} hỏng")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

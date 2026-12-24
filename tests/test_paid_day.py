#!/usr/bin/env python3
"""Kiểm tra doanh thu tính theo lúc trả tiền. Chạy trong thư mục dự án, khi trang đang bật.

Cần `docker compose` để lùi ngày đặt của đơn thử trong CSDL.
"""
import subprocess
import sys
from test_app import check, failed, menu, move, need, new_order, order_id, passed, stats

SQL = ["docker", "compose", "exec", "-T", "db", "sh", "-c",
       'mariadb -N -u"$MARIADB_USER" -p"$MARIADB_PASSWORD" "$MARIADB_DATABASE"']


def sql(text):
    return subprocess.run(SQL, input="SET time_zone = '+07:00';" + text, capture_output=True, text=True, check=True).stdout.strip()


def main():
    drink = next(iter(need(menu(), "menu trống").values()))
    today, week, _ = stats()

    name, _ = new_order("hôm qua", [(drink["id"], 1)])
    oid = int(order_id(name))
    sql(f"UPDATE orders SET created_at = NOW() - INTERVAL 1 DAY WHERE id = {oid}")
    for status in ("making", "ready"):
        move(oid, status)
    check("Chưa trả tiền thì chưa có lúc trả, doanh thu đứng yên",
          sql(f"SELECT paid_at IS NULL FROM orders WHERE id = {oid}") == "1" and stats()[0] == today)
    move(oid, "paid")
    check("Đơn đặt hôm qua, trả hôm nay: tính vào hôm nay", stats()[:2] == (today + drink["price"], week + drink["price"]), stats())

    sql(f"UPDATE orders SET created_at = NOW() - INTERVAL 20 DAY, paid_at = NOW() - INTERVAL 1 DAY WHERE id = {oid}")
    check("Trả hôm qua: không tính hôm nay, vẫn tính trong 7 ngày", stats()[:2] == (today, week + drink["price"]), stats())
    sql(f"UPDATE orders SET created_at = NOW(), paid_at = NOW() - INTERVAL 7 DAY WHERE id = {oid}")
    check("Trả đúng 7 ngày trước: ra ngoài khoảng 7 ngày", stats()[:2] == (today, week), stats())

    name, _ = new_order("hủy", [(drink["id"], 1)])
    cancelled = int(order_id(name))
    move(cancelled, "cancelled")
    check("Đơn hủy không có lúc trả tiền", sql(f"SELECT paid_at IS NULL FROM orders WHERE id = {cancelled}") == "1")

    sql(f"DELETE FROM orders WHERE id IN ({oid}, {cancelled})")
    check("Dọn xong thì doanh thu về như cũ", stats()[:2] == (today, week), stats())
    print(f"\n{len(passed)} đạt, {len(failed)} hỏng")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

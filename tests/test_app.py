#!/usr/bin/env python3
"""Kiểm tra trang quán cà phê qua HTTP, như một người dùng thật. Chỉ dùng thư viện chuẩn.

Chạy:   python3 tests/test_app.py
Đổi địa chỉ:   BASE_URL=http://127.0.0.1:9000 python3 tests/test_app.py

Mã thoát: 0 mọi mục đạt; 1 có mục hỏng; 2 không hỏng nhưng có mục không kiểm được.

Dữ liệu thử có đuôi ngẫu nhiên và được dọn khi xong. Trang không có chỗ xóa đơn đã trả
tiền và tài khoản khách, nên mỗi lần chạy để lại vài đơn và một ít tài khoản, và doanh thu
của dữ liệu mẫu tăng theo. Đừng chạy vào một quán đang bán thật.
"""
import base64
import http.client
import os
import re
import secrets
import struct
import sys
import traceback
import zlib
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlencode, urljoin, urlsplit

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8430").rstrip("/")
ADMIN = (os.environ.get("ADMIN_USER", "admin"), os.environ.get("ADMIN_PASS", "demo-admin-2020"))
RUN = "z" + secrets.token_hex(4)
VN = timezone(timedelta(hours=7))
STATUSES = ("new", "making", "ready", "paid", "cancelled")
PHONE = "0900000000"


def day(offset):
    return (datetime.now(VN) + timedelta(days=offset)).strftime("%Y-%m-%d")


# ---------- Ghi kết quả ----------

class Skip(Exception):
    """Thiếu điều kiện đầu vào, nên mục này không kiểm được."""


passed, failed, skipped = [], [], []


def check(name, ok, detail=""):
    (passed if ok else failed).append(name)
    print(f"  {'đạt ' if ok else 'HỎNG'}  {name}" + (f"\n          -> {detail}" if detail and not ok else ""))
    return bool(ok)


def need(value, what):
    if not value:
        raise Skip(what)
    return value


# ---------- Đọc HTML ----------

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Node:
    def __init__(self, tag, attrs=(), parent=None):
        self.tag, self.parent, self.kids = tag, parent, []
        self.attrs = {k: v or "" for k, v in attrs}

    def walk(self):
        yield self
        for kid in self.kids:
            if isinstance(kid, Node):
                yield from kid.walk()

    def all(self, tag=None, cls=None, **attrs):
        return [n for n in self.walk()
                if (tag is None or n.tag == tag)
                and (cls is None or cls in n.attrs.get("class", "").split())
                and all(n.attrs.get(k) == v for k, v in attrs.items())]

    def text(self, values=False):
        """Chữ nhìn thấy; values=True thì tính cả chữ nằm trong ô nhập."""
        if self.tag in ("script", "style"):
            return ""
        parts = [self.attrs.get("value", "")] if values and self.tag == "input" else []
        parts += [k.text(values) if isinstance(k, Node) else k for k in self.kids]
        return " ".join(parts)

    def up(self, *tags):
        node = self
        while node and node.tag not in tags:
            node = node.parent
        return node


class Tree(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.root = self.here = Node("root")
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        node = Node(tag, attrs, self.here)
        self.here.kids.append(node)
        if tag not in VOID:
            self.here = node

    def handle_startendtag(self, tag, attrs):
        self.here.kids.append(Node(tag, attrs, self.here))

    def handle_endtag(self, tag):
        node = self.here.up(tag)
        if node and node.parent:
            self.here = node.parent

    def handle_data(self, data):
        self.here.kids.append(data)


def amounts(text):
    """Mọi con số trong chữ, hiểu 1.234.567 là một số."""
    return [int(n.replace(".", "")) for n in re.findall(r"\d{1,3}(?:\.\d{3})+|\d+", text)]


def fields(form):
    """Các ô mà trình duyệt sẽ gửi khi bấm nút của form."""
    out = {}
    for n in form.walk():
        name, kind = n.attrs.get("name"), n.attrs.get("type", "text")
        if not name or "disabled" in n.attrs:
            continue
        if n.tag == "input" and kind not in ("submit", "file", "image", "button"):
            if kind not in ("checkbox", "radio") or "checked" in n.attrs:
                out[name] = n.attrs.get("value", "")
        elif n.tag == "textarea":
            out[name] = n.text()
        elif n.tag == "select":
            options = n.all("option")
            chosen = [o for o in options if "selected" in o.attrs] or options[:1]
            if chosen:
                out[name] = chosen[0].attrs.get("value", chosen[0].text().strip())
    return out


# ---------- Gọi HTTP ----------

class Page:
    def __init__(self, status, headers, body, path):
        self.status, self.headers, self.body, self.path = status, headers, body, path
        self.html = body.decode("utf-8", "replace")
        self.dom = Tree(self.html).root

    @property
    def location(self):
        return self.headers.get("Location", "")

    @property
    def error(self):
        """Lời báo lỗi trên trang, rỗng nếu không có."""
        return " ".join(n.text().strip() for n in self.dom.all(cls="alert") if "error" in n.attrs["class"].split())

    def __str__(self):
        return f"{self.status} {self.path}" + (f" -> {self.location}" if self.location else "") + \
            (f" [{self.error}]" if self.error else "")


server_errors = {}


class Browser:
    """Một người dùng: có cookie riêng, không tự đi theo chuyển hướng."""

    def __init__(self):
        self.cookies, self.raw_cookies = {}, []

    def send(self, method, path, body=None, ctype=None):
        url = urlsplit(BASE)
        conn_type = http.client.HTTPSConnection if url.scheme == "https" else http.client.HTTPConnection
        conn = conn_type(url.netloc, timeout=20)
        headers = {}
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if ctype:
            headers["Content-Type"] = ctype
        try:
            conn.request(method, url.path + path, body, headers)
            res = conn.getresponse()
            data = res.read()
        finally:
            conn.close()
        for line in res.headers.get_all("Set-Cookie") or []:
            self.raw_cookies.append(line)
            name, _, value = line.split(";")[0].partition("=")
            self.cookies[name.strip()] = value.strip()
        page = Page(res.status, res.headers, data, path)
        if res.status >= 500:
            sample = body.decode("utf-8", "replace")[:160] if isinstance(body, bytes) and method == "POST" else ""
            server_errors.setdefault(f"{method} {path.split('?')[0]}", f"{res.status} {path[:120]} {sample}")
        return page

    def get(self, path):
        return self.send("GET", path)

    def follow(self, page):
        for _ in range(5):
            if not (300 <= page.status < 400 and page.location):
                break
            target = urlsplit(urljoin(BASE + page.path, page.location))
            page = self.get(target.path + ("?" + target.query if target.query else ""))
        return page

    def token(self, path="/login.php"):
        found = self.get(path).dom.all("input", name="csrf")
        return found[0].attrs.get("value", "") if found else ""

    def post(self, path, data=None, files=None, csrf=True, form_page=None):
        """csrf=True: lấy mã đúng của phiên này. Chuỗi: gửi đúng chuỗi đó. None: không gửi."""
        data = dict(data or {})
        if csrf is True:
            # Khách và admin đã đăng nhập có thể không còn thấy form đăng nhập, nên thử nhiều trang.
            for page in filter(None, (form_page, "/", "/login.php", "/cart.php")):
                token = self.token(page)
                if token:
                    break
            data["csrf"] = token
        elif csrf is not None:
            data["csrf"] = csrf
        if files is None:
            return self.send("POST", path, urlencode(data).encode(), "application/x-www-form-urlencoded")
        edge, out = "----thu" + secrets.token_hex(8), b""
        for name, value in data.items():
            out += f'--{edge}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode()
        for name, (filename, mime, content) in files.items():
            out += (f'--{edge}\r\nContent-Disposition: form-data; name="{name}"; filename="{filename}"\r\n'
                    f"Content-Type: {mime}\r\n\r\n").encode() + content + b"\r\n"
        return self.send("POST", path, out + f"--{edge}--\r\n".encode(), f"multipart/form-data; boundary={edge}")

    def submit(self, path, data=None, **kw):
        """Gửi rồi đi theo chuyển hướng tới trang cuối, như trình duyệt."""
        return self.follow(self.post(path, data, **kw))


# ---------- Việc hay làm ----------

def menu(browser=None):
    """Các món trên trang chủ: {tên: {id, price, image}}."""
    out = {}
    for card in (browser or Browser()).get("/").dom.all(cls="drink"):
        ids, title, price = card.all("input", name="drink_id"), card.all("h3"), card.all(cls="price")
        if ids and title and price:
            image = card.all("img")
            out[title[0].text().strip()] = {"id": ids[0].attrs["value"], "price": (amounts(price[0].text()) or [0])[0],
                                            "image": image[0].attrs.get("src", "") if image else ""}
    return out


def add(browser, drink_id, quantity=1, **extra):
    return browser.submit("/cart_action.php", {"action": "add", "drink_id": drink_id, "quantity": quantity, **extra})


def cart(browser):
    """Giỏ: ({mã món: số lượng}, tổng tiền)."""
    dom, lines = browser.get("/cart.php").dom, {}
    for form in dom.all("form"):
        f = fields(form)
        if f.get("action") == "update":
            lines[f["drink_id"]] = int(f["quantity"])
    total = dom.all(cls="total")
    return lines, (amounts(total[0].text()) or [0])[-1] if total else 0


def order_token(page):
    return (parse_qs(urlsplit(page.location).query).get("t") or [""])[0]


def checkout(browser, name, note="", **extra):
    """Đặt món theo đúng form trong giỏ (kể cả ô ẩn). Trả về trang ngay sau khi gửi."""
    forms = [f for f in browser.get("/cart.php").dom.all("form") if "checkout.php" in f.attrs.get("action", "")]
    data = fields(forms[0]) if forms else {"csrf": browser.token()}
    data.update({"customer_name": name, "customer_phone": PHONE, "note": note, **extra})
    return browser.post("/checkout.php", data, csrf=None)


def order_view(token, browser=None):
    """Đơn khách nhìn thấy: (trạng thái, trang)."""
    page = (browser or Browser()).get("/order.php?t=" + quote(token))
    for node in page.dom.all():
        for cls in node.attrs.get("class", "").split():
            if cls.startswith("status-") and cls[7:] in STATUSES:
                return cls[7:], page
    return "", page


def new_order(tag, lines, note=""):
    """Khách mới đặt món. Trả về (tên khách, mã đơn)."""
    b, name = Browser(), f"Khách {tag} {RUN}"
    for drink_id, quantity in lines:
        add(b, drink_id, quantity)
    page = checkout(b, name, note)
    return name, need(order_token(page), f"không đặt được đơn {tag}: {page}")


def booking(name, **over):
    return {"guest_name": name, "phone": PHONE, "email": "khach@example.test", "people": 2,
            "day": day(3), "time": "18:30", "message": "", **over}


def person(username, /, **over):
    return {"username": username, "password": "mat-khau-thu-1", "first_name": "Khách", "last_name": "Thử",
            "phone": PHONE, "email": "khach@example.test", **over}


def login(browser, username, password, path="/login.php"):
    return browser.submit(path, {"username": username, "password": password}, form_page=path)


def guest_in(browser):
    return browser.get("/account.php").status == 200


def admin_in(browser):
    return browser.get("/admin/").status == 200


_admin = None


def admin():
    """Admin dùng chung cho cả lượt; trang admin chưa có thì các mục cần admin thành 'không kiểm được'."""
    global _admin
    if _admin is None:
        b = Browser()
        login(b, *ADMIN, path="/admin/login.php")
        _admin = b if admin_in(b) else False
    return need(_admin, "chưa đăng nhập được trang admin")


def admin_pages(path):
    """Trang danh sách và các trang tiếp theo, nếu có phân trang."""
    todo, seen = [path], set()
    while todo and len(seen) < 40:
        url = todo.pop(0)
        if url in seen:
            continue
        seen.add(url)
        page = admin().get(url)
        yield page
        for a in page.dom.all("a"):
            target = urlsplit(urljoin(BASE + url, a.attrs.get("href", "")))
            link = target.path + "?" + target.query
            if re.search(r"(^|&)page=\d+", target.query) and target.path == urlsplit(url).path and link not in seen:
                todo.append(link)


def rows(path, marker):
    """Dòng trong danh sách admin có chứa marker: {id: chữ trong dòng}."""
    found = {}
    for page in admin_pages(path):
        for form in page.dom.all("form"):
            row_id = fields(form).get("id")
            if not row_id:
                continue
            # Đi lên tới khung lớn nhất vẫn chỉ nói về đúng một id.
            box, node = form, form.parent
            while node and node.tag not in ("tbody", "table", "main", "body", "root"):
                if {n.attrs.get("value") for n in node.all("input", name="id")} - {row_id} or node.all("input", name="q"):
                    break
                box, node = node, node.parent
            if marker in box.text(values=True):
                found[row_id] = box.text(values=True)
    return found


def bookings(marker):
    return rows("/admin/reservations.php?q=" + quote(marker), marker)


def drink_rows(marker):
    return rows("/admin/menu.php", marker)


def order_id(name, status="new"):
    return need(next(iter(rows(f"/admin/orders.php?status={status}", name)), None), f"không thấy đơn của {name} ở trang admin")


def move(oid, status, browser=None):
    b = browser or admin()
    return b.submit("/admin/orders.php", {"id": oid, "status": status}, form_page="/admin/orders.php")


def stats():
    """Số ở trang tổng quan: (doanh thu hôm nay, doanh thu 7 ngày, đơn đang chờ)."""
    boxes = [(n.text().lower(), (amounts(" ".join(s.text() for s in n.all("strong"))) or [None])[0])
             for n in admin().get("/admin/").dom.all(cls="stat")]

    def pick(*words, money=False):
        return next((v for t, v in boxes if all(w in t for w in words) and (not money or re.search(r"\d\s*(đ|₫)", t))), None)
    return pick("hôm nay", money=True), pick("7 ngày", money=True), pick("chờ")


def png(size=8, tail=b""):
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    raw = b"".join(b"\0" + b"\x8b\x5a\x2b" * size for _ in range(size))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"") + tail)


JPG = base64.b64decode(
    "/9j/4AAQSkZJRgABAgAAAQABAAD//gAPTGF2YzYzLjEuMTAyAP/bAEMACD4+ST5JVVVVVVVVZF1kaGhoZGRkZGhoaHBwcIODg3BwcGhocHB8"
    "fIODj5OPh4eDh5OTm5uburqystnZ4P/////EAEwAAQEAAAAAAAAAAAAAAAAAAAAGAQEBAAAAAAAAAAAAAAAAAAAFBhABAAAAAAAAAAAAAAAA"
    "AAAAABEBAAAAAAAAAAAAAAAAAAAAAP/AABEIAAgACAMBIgACEQADEQD/2gAMAwEAAhEDEQA/AI4AUvX/2Q==")
WEBP = base64.b64decode("UklGRiQAAABXRUJQVlA4IBgAAAAwAQCdASoBAAEAAwA0JaQAA3AA/vuUAAA=")
PHP = b"<?php echo 'K'.(6*7); ?>"  # Chạy thật thì ra K42; chỉ là chữ thì không có K42.


def add_drink(tag, price=37123, image=None, name=None, browser=None):
    """Admin thêm món. Trả về (tên, trang sau khi gửi)."""
    name = name if name is not None else f"Món {tag} {RUN}"
    b = browser or admin()
    page = b.submit("/admin/menu.php", {"action": "add", "name": name, "price": price},
                    files={"image": image or ("mon.png", "image/png", png())}, form_page="/admin/menu.php")
    return name, page


def edit_drink(drink_id, name, price):
    # Không chọn ảnh mới: trình duyệt gửi một phần file rỗng.
    return admin().submit("/admin/menu.php", {"action": "edit", "id": drink_id, "name": name, "price": price},
                          files={"image": ("", "application/octet-stream", b"")}, form_page="/admin/menu.php")


def made_drink(tag, price=37123):
    name, page = add_drink(tag, price)
    found = menu().get(name)
    return name, need(found, f"không thêm được món {tag}: {page}")


def runs_markup(page, marker):
    """Thẻ hay thuộc tính sự kiện mang marker, tức là chữ của khách đã thành mã."""
    return [n.tag for n in page.dom.walk()
            if any(k.startswith("on") and marker in v for k, v in n.attrs.items())
            or (n.tag == "script" and any(isinstance(k, str) and marker in k for k in n.kids))]


# ---------- Phần khách ----------

def t_home():
    home = Browser()
    page = home.get("/")
    check("Trang chủ mở được", page.status == 200, page)
    drinks = menu()
    check("Trang chủ có món và giá", drinks and all(d["price"] > 0 for d in drinks.values()), drinks)
    broken = [d["image"] for d in drinks.values()
              if not home.get(urljoin("/", d["image"])).headers.get("Content-Type", "").startswith("image/")]
    check("Ảnh món nào cũng tải được", not broken, broken)
    outside = [v for n in page.dom.walk() for k, v in n.attrs.items()
               if k in ("src", "href") and re.match(r"(https?:)?//", v) and n.tag in ("img", "script", "link", "source")]
    check("Không tải gì từ trang ngoài", not outside, outside)
    cookie = " ".join(home.raw_cookies).lower()
    check("Cookie phiên có HttpOnly và SameSite", "httponly" in cookie and "samesite" in cookie, cookie)
    for path in ("/upload/", "/assets/", "/.env", "/.git/config", "/src/bootstrap.php", "/database/01-schema.sql",
                 "/docker-compose.yml", "/..%2fsrc%2fbootstrap.php"):
        got = Browser().get(path)
        check(f"Không mở được {path}", got.status in (400, 403, 404), got)
    for path in ("/cart_action.php", "/checkout.php", "/reserve.php", "/logout.php"):
        got = Browser().get(path)
        check(f"GET {path} bị trả 405", got.status == 405, got)


def t_account():
    b, user = Browser(), f"kt{RUN}"
    check("Chưa đăng nhập thì không xem được trang tài khoản", not guest_in(b))
    page = b.submit("/register.php", person(user))
    check("Đăng ký được", not page.error and page.status == 200, page)

    b = Browser()
    b.get("/login.php")
    before = dict(b.cookies)
    login(b, user, "mat-khau-thu-1")
    if check("Đăng nhập được bằng tài khoản vừa tạo", guest_in(b)):
        check("Đăng nhập xong thì đổi mã phiên", before != b.cookies, "cookie vẫn như trước khi đăng nhập")
    check("Trang tài khoản không lộ mật khẩu", "mat-khau-thu-1" not in b.get("/account.php").html
          and "$2y$" not in b.get("/account.php").html)
    out = b.post("/logout.php", {}, csrf="sai")
    check("Đăng xuất thiếu mã đúng thì bị 403, vẫn còn đăng nhập", out.status == 403 and guest_in(b), out)
    b.post("/logout.php")
    check("Đăng xuất được", not guest_in(b))

    wrong = Browser()
    page = login(wrong, user, "sai-mat-khau")
    check("Sai mật khẩu thì báo lỗi, không vào được", page.error and not guest_in(wrong), page)

    for label, name in (("trùng", user), ("trùng, khác chữ hoa", user.upper())):
        b = Browser()
        page = b.submit("/register.php", person(name, password="mat-khau-khac-2"))
        check(f"Tên đăng nhập {label} thì báo lỗi", page.error, page)
        old, new = Browser(), Browser()
        login(old, user, "mat-khau-thu-1")
        login(new, user, "mat-khau-khac-2")
        check(f"Tên đăng nhập {label}: tài khoản cũ còn nguyên", guest_in(old) and not guest_in(new))

    bad = [("mật khẩu 7 ký tự", dict(password="1234567")), ("mật khẩu trống", dict(password="")),
           ("tên đăng nhập trống", dict(username="")), ("tên đăng nhập 31 ký tự", dict(username=(RUN + "a" * 31)[:31])),
           ("họ trống", dict(first_name="")), ("tên toàn dấu cách", dict(last_name="   ")),
           ("họ 61 ký tự", dict(first_name="a" * 61)), ("số điện thoại quá dài", dict(phone="0" * 21)),
           ("email sai", dict(email="khong-phai-email")), ("email trống", dict(email=""))]
    for i, (label, over) in enumerate(bad):
        data = person(f"b{i}{RUN}", **over)
        page = Browser().submit("/register.php", data)
        check(f"Đăng ký với {label} thì báo lỗi", page.error, page)
        if data["username"].strip() and data["password"]:
            b = Browser()
            login(b, data["username"], data["password"])
            check(f"Đăng ký với {label} thì không tạo tài khoản", not guest_in(b))


def t_sql_login():
    for path, inside in (("/login.php", guest_in), ("/admin/login.php", admin_in)):
        if Browser().get(path).status != 200:
            skipped.append(path)
            print(f"  ----  Chưa kiểm được {path}: trang chưa mở được")
            continue
        for user, pw in (("' OR '1'='1' -- ", "x"), ("admin' -- ", "x"), ("khach'#", "x"),
                         ("admin", "' OR '1'='1"), ("\\", " OR 1=1 -- ")):
            b = Browser()
            page = login(b, user, pw, path)
            check(f"SQL injection ở {path}: {user!r} / {pw!r} không vào được",
                  page.status < 500 and not inside(b), page)


def t_cart():
    drinks = need(menu(), "trang chủ chưa có món")
    names = list(drinks)
    a, c = drinks[names[0]], drinks[names[1 % len(names)]]
    b = Browser()
    add(b, a["id"], 2)
    add(b, c["id"], 3)
    lines, total = cart(b)
    check("Giỏ đúng số lượng và đúng tổng tiền",
          lines == {a["id"]: 2, c["id"]: 3} and total == 2 * a["price"] + 3 * c["price"], (lines, total))
    add(b, a["id"], 1)
    check("Thêm lại món đã có thì cộng dồn", cart(b)[0].get(a["id"]) == 3, cart(b))
    b.submit("/cart_action.php", {"action": "update", "drink_id": a["id"], "quantity": 5})
    check("Đổi số lượng", cart(b)[0].get(a["id"]) == 5, cart(b))
    for value in ("-3", "abc", "51", "99999999999999999999", "1.5"):
        page = b.submit("/cart_action.php", {"action": "update", "drink_id": a["id"], "quantity": value})
        check(f"Đổi số lượng thành {value} thì báo lỗi, giỏ giữ nguyên",
              page.error and cart(b)[0].get(a["id"]) == 5, (str(page), cart(b)))
    page = b.submit("/cart_action.php", {"action": "update", "drink_id": a["id"], "quantity": 0})
    check("Đổi số lượng thành 0 thì bỏ món hoặc báo lỗi", a["id"] not in cart(b)[0] or
          (page.error and cart(b)[0][a["id"]] == 5), (str(page), cart(b)))
    b.submit("/cart_action.php", {"action": "remove", "drink_id": c["id"]})
    check("Bỏ một món", c["id"] not in cart(b)[0], cart(b))
    add(b, c["id"], 1)
    b.submit("/cart_action.php", {"action": "clear"})
    check("Bỏ hết giỏ", cart(b) == ({}, 0), cart(b))

    for value in ("-1", "0", "abc", "1e3", "1.5", "51", "99999999999999999999"):
        b = Browser()
        page = add(b, a["id"], value)
        check(f"Thêm món với số lượng {value} thì báo lỗi, giỏ vẫn trống",
              page.error and not cart(b)[0], (str(page), cart(b)))
    b = Browser()
    add(b, a["id"], 50)
    check("Thêm đúng 50 thì được", cart(b)[0] == {a["id"]: 50}, cart(b))
    add(b, a["id"], 30)
    check("Cộng dồn không vượt quá 50", cart(b)[0].get(a["id"], 0) <= 50, cart(b))
    for value in ("999999999", "-1", "abc", "1 OR 1=1", ""):
        b = Browser()
        page = add(b, value, 1)
        check(f"Thêm món có mã {value!r} thì không vào giỏ", not cart(b)[0] and page.status < 500, (str(page), cart(b)))
    b = Browser()
    b.submit("/cart_action.php", {"action": "add", "drink_id[]": a["id"], "quantity[]": "1"})
    page = b.submit("/cart_action.php", {"action": "xoa-het", "drink_id": a["id"], "quantity": 1})
    check("Tham số dạng mảng và action lạ không làm hỏng trang",
          page.status < 500 and not cart(b)[0], (str(page), cart(b)))
    check("Giỏ của người này không lẫn sang người khác", not cart(Browser())[0])


def t_checkout():
    drinks = need(menu(), "trang chủ chưa có món")
    d = next(iter(drinks.values()))
    b, name = Browser(), f"Nguyễn Thị Thử {RUN}"
    add(b, d["id"], 2)
    first = checkout(b, name, "Ít đá")
    token = order_token(first)
    need(check("Đặt món được", token, first), "chưa đặt được món")
    status, page = order_view(token, b)
    check("Trang đơn hiện đúng tên, ghi chú, tổng tiền, trạng thái mới",
          page.status == 200 and name in page.dom.text() and "Ít đá" in page.dom.text()
          and 2 * d["price"] in amounts(page.dom.text()) and status == "new", (str(page), status))
    check("Đặt xong thì giỏ trống", not cart(b)[0], cart(b))
    again = checkout(b, name)
    check("Gửi lại form khi giỏ đã trống thì không thành đơn thứ hai", not order_token(again), again)

    half = ("0" if token[0] != "0" else "1") + token[1:]
    for label, query in (("sai một ký tự", "t=" + half), ("trống", "t="), ("số thứ tự 1", "t=1"), ("chữ in hoa", "t=" + token.upper()),
                         ("có dấu nháy", "t=" + quote("' OR '1'='1' -- ")), ("dấu %", "t=" + quote("%")), ("dạng mảng", "t[]=" + token),
                         ("id thay cho mã", "id=1")):
        if query == "t=" + token:
            continue
        got = Browser().follow(Browser().get("/order.php?" + query))
        # Mã viết hoa có thể khớp do MySQL không phân biệt hoa thường; khi đó vẫn là mã của chính đơn này.
        safe = got.status < 500 and (label == "chữ in hoa" or name not in got.dom.text())
        check(f"Xem đơn bằng mã {label}: không lộ đơn", safe, got)
        if label in ("sai một ký tự", "số thứ tự 1"):
            check(f"Xem đơn bằng mã {label}: trả 404", got.status == 404, got)
    check("Mã đơn dài 32 ký tự, không đoán được", re.fullmatch(r"[0-9a-f]{32}", token), token)

    # Giá giả: gửi kèm ở cả hai bước.
    b = Browser()
    add(b, d["id"], 3, price=1, unit_price=1, total=1)
    check("Giá giả lúc thêm vào giỏ không có tác dụng", cart(b)[1] == 3 * d["price"], cart(b))
    fake = checkout(b, f"Giá giả {RUN}", price=1, unit_price=1, total=1, status="paid", token="a" * 32, id=1)
    status, page = order_view(order_token(fake)) if order_token(fake) else ("", fake)
    check("Giá, tổng, trạng thái giả lúc đặt không có tác dụng",
          status == "new" and 3 * d["price"] in amounts(page.dom.text()) and "a" * 32 != order_token(fake), (status, str(page)))

    # seen_total: tổng khách nhìn thấy.
    for value in (d["price"] - 1, 0, -1, "abc", "99999999999999999999"):
        b = Browser()
        add(b, d["id"], 1)
        got = checkout(b, f"Lệch giá {RUN}", seen_total=value)
        after = b.follow(got)
        check(f"seen_total={value} lệch giá thật thì quay lại giỏ và báo, chưa thành đơn",
              not order_token(got) and after.error and cart(b)[0] == {d["id"]: 1}, (str(got), str(after)))
    b = Browser()
    add(b, d["id"], 1)
    got = b.post("/checkout.php", {"customer_name": f"Không ô ẩn {RUN}", "customer_phone": PHONE, "note": ""})
    check("Không gửi seen_total vẫn đặt được", order_token(got), got)

    bad = [("tên trống", dict(customer_name="")), ("tên toàn dấu cách", dict(customer_name="   ")),
           ("tên 81 ký tự", dict(customer_name="ế" * 81)), ("số điện thoại trống", dict(customer_phone="")),
           ("số điện thoại là chữ", dict(customer_phone="không có")), ("số điện thoại 21 số", dict(customer_phone="0" * 21)),
           ("ghi chú 301 ký tự", dict(note="ế" * 301))]
    for label, over in bad:
        b = Browser()
        add(b, d["id"], 1)
        got = checkout(b, **{"name": f"Sai {RUN}", **over})
        after = b.follow(got)
        check(f"Đặt món với {label} thì báo lỗi, giỏ còn nguyên",
              not order_token(got) and after.error and cart(b)[0] == {d["id"]: 1}, (str(got), str(after)))
    b = Browser()
    add(b, d["id"], 1)
    got = checkout(b, (f"{RUN} " + "ế" * 80)[:80], "ế" * 300)
    check("Tên đúng 80 và ghi chú đúng 300 ký tự có dấu thì được", order_token(got), got)

    # Hai khách có tài khoản: đơn người nào người đó thấy.
    users = []
    for tag in ("m", "n"):
        b = Browser()
        b.submit("/register.php", person(tag + RUN))
        login(b, tag + RUN, "mat-khau-thu-1")
        users.append(b)
    need(all(guest_in(u) for u in users), "không đăng nhập được hai khách thử")
    add(users[0], d["id"], 1)
    own = order_token(checkout(users[0], f"Đơn riêng {RUN}"))
    need(own, "khách đã đăng nhập không đặt được món")
    check("Trang tài khoản có đơn của mình", own in users[0].get("/account.php").html)
    check("Trang tài khoản không có đơn của người khác", own not in users[1].get("/account.php").html)


def t_reserve():
    b = Browser()
    page = b.submit("/reserve.php", booking(f"Bàn đúng {RUN}"))
    check("Đặt bàn được", page.status == 200 and not page.error and page.dom.all(cls="ok"), page)
    for label, over in (("1 người lúc 07:00", dict(people=1, time="07:00")), ("50 người lúc 22:00", dict(people=50, time="22:00"))):
        page = Browser().submit("/reserve.php", booking(f"Bàn biên {RUN}", **over))
        check(f"Đặt bàn {label} thì được", page.status == 200 and not page.error, page)
    bad = [("ngày hôm qua", dict(day=day(-1))), ("ngày năm ngoái", dict(day=day(-365))), ("ngày không có thật", dict(day="2027-02-30")),
           ("ngày là chữ", dict(day="abc")), ("ngày trống", dict(day="")), ("0 người", dict(people=0)), ("-1 người", dict(people=-1)),
           ("51 người", dict(people=51)), ("số người là chữ", dict(people="abc")), ("1.5 người", dict(people="1.5")),
           ("số người quá lớn", dict(people="99999999999999999999")), ("06:59", dict(time="06:59")), ("22:01", dict(time="22:01")),
           ("25:00", dict(time="25:00")), ("giờ trống", dict(time="")), ("tên trống", dict(guest_name="")),
           ("tên 81 ký tự", dict(guest_name=(RUN + "ế" * 81)[:81])), ("số điện thoại trống", dict(phone="")),
           ("số điện thoại quá dài", dict(phone="0" * 21)), ("email sai", dict(email="abc")), ("lời nhắn 301 ký tự", dict(message="ế" * 301))]
    for i, (label, over) in enumerate(bad):
        page = Browser().submit("/reserve.php", booking(f"Bàn sai số{i:02d} {RUN}", **over))
        check(f"Đặt bàn với {label} thì báo lỗi", page.error and page.status < 500, page)
    saved = bookings(RUN)
    check("Lượt đặt sai không lọt vào danh sách của admin",
          not [r for r in saved.values() if "Bàn sai" in r or RUN + "ế" in r], list(saved.values()))
    check("Lượt đặt đúng có trong danh sách của admin", len([r for r in saved.values() if "Bàn đúng" in r]) == 1, saved)


def t_csrf():
    other = Browser().token()
    need(other, "form chưa có mã CSRF")
    d = next(iter(need(menu(), "trang chủ chưa có món").values()))
    posts = [("/cart_action.php", {"action": "add", "drink_id": d["id"], "quantity": 1}),
             ("/checkout.php", {"customer_name": f"Csrf {RUN}", "customer_phone": PHONE}),
             ("/reserve.php", booking(f"Csrf {RUN}")), ("/register.php", person(f"c{RUN}")),
             ("/login.php", {"username": "khach", "password": "demo-khach-2020"}), ("/logout.php", {})]
    for path, data in posts:
        for label, token in (("thiếu", None), ("sai", "0" * 64), ("của người khác", other), ("trống", "")):
            b = Browser()
            add(b, d["id"], 2)
            got = b.post(path, data, csrf=token)
            check(f"{path} với mã CSRF {label} thì bị 403, không có gì đổi",
                  got.status == 403 and cart(b)[0] == {d["id"]: 2} and not guest_in(b), got)
        got = Browser().post(path, {**data, "csrf[]": "x"}, csrf=None)
        check(f"{path} với mã CSRF dạng mảng thì bị 403", got.status == 403, got)
    b = Browser()
    login(b, "c" + RUN, "mat-khau-thu-1")
    check("Đăng ký bị chặn CSRF thì không tạo tài khoản", not guest_in(b))
    check("Đặt bàn bị chặn CSRF thì không lưu", not bookings(f"Csrf {RUN}"))


# ---------- Phần admin ----------

def t_admin_login():
    a = admin()
    check("Admin đăng nhập được", admin_in(a))
    revenue, week, waiting = stats()
    check("Tổng quan có doanh thu hôm nay, 7 ngày và số đơn chờ", None not in (revenue, week, waiting), (revenue, week, waiting))
    b = Browser()
    page = login(b, ADMIN[0], "sai-mat-khau", "/admin/login.php")
    check("Admin sai mật khẩu thì báo lỗi", page.error and not admin_in(b), page)
    b = Browser()
    login(b, "khach", "demo-khach-2020", "/admin/login.php")
    check("Tài khoản khách không vào được cửa admin", not admin_in(b))
    b = Browser()
    login(b, *ADMIN)
    check("Tài khoản admin ở cửa khách không mở được trang admin", not admin_in(b))


def t_admin_locked():
    a = admin()
    name, d = made_drink("khóa", 41457)
    victim, token = new_order("khóa", [(d["id"], 1)])
    oid = order_id(victim)
    Browser().submit("/reserve.php", booking(f"Bàn khóa {RUN}"))
    rid = need(next(iter(bookings(f"Bàn khóa {RUN}")), None), "không tạo được lượt đặt bàn để thử")
    guest = Browser()
    login(guest, "khach", "demo-khach-2020")
    need(guest_in(guest), "không đăng nhập được khách mẫu")
    image = {"image": ("x.png", "image/png", png())}
    posts = [("/admin/menu.php", {"action": "add", "name": f"Lén {RUN}", "price": 1000}, image),
             ("/admin/menu.php", {"action": "edit", "id": d["id"], "name": name, "price": 1}, image),
             ("/admin/menu.php", {"action": "hide", "id": d["id"]}, None),
             ("/admin/menu.php", {"action": "delete", "id": d["id"]}, None),
             ("/admin/orders.php", {"id": oid, "status": "making"}, None),
             ("/admin/reservations.php", {"action": "delete", "id": rid}, None)]

    def untouched():
        now = menu()
        return (now.get(name, {}).get("price") == 41457 and f"Lén {RUN}" not in now
                and order_view(token)[0] == "new" and rid in bookings(f"Bàn khóa {RUN}"))

    for who, b in (("Chưa đăng nhập", Browser()), ("Khách", guest)):
        for path in ("/admin/", "/admin/index.php", "/admin/orders.php", "/admin/orders.php?status=new", "/admin/menu.php",
                     "/admin/reservations.php", "/admin/reservations.php?q=" + RUN):
            got = b.get(path)
            check(f"{who}: GET {path} bị đưa về trang đăng nhập admin, không lộ dữ liệu",
                  300 <= got.status < 400 and got.location.endswith("/admin/login.php") and RUN not in got.html, got)
        for path, data, files in posts:
            # Dùng mã CSRF đúng của chính phiên này, để thứ chặn lại phải là quyền admin.
            got = b.post(path, data, files=files)
            check(f"{who}: POST {path} {data.get('action', 'đổi trạng thái')} bị chặn, dữ liệu còn nguyên",
                  (got.status == 403 or (300 <= got.status < 400 and got.location.endswith("/admin/login.php")))
                  and untouched(), got)
    other = Browser().token()
    for path, data, files in posts:
        for label, bad in (("thiếu", None), ("sai", "0" * 64), ("của người khác", other)):
            got = a.post(path, data, files=files, csrf=bad)
            check(f"Admin: POST {path} {data.get('action', 'đổi trạng thái')} với mã CSRF {label} thì bị 403, dữ liệu còn nguyên",
                  got.status == 403 and untouched(), got)


def t_admin_menu():
    a = admin()
    formats = [("png", ("a.png", "image/png", png())), ("jpg", ("a.jpg", "image/jpeg", JPG)), ("webp", ("a.webp", "image/webp", WEBP))]
    for kind, image in formats:
        name, page = add_drink(f"ảnh-{kind}", 37123, image)
        shown = menu().get(name)
        if not check(f"Thêm món có ảnh {kind} thì trang chủ hiện ra đúng giá", shown and shown["price"] == 37123, page):
            continue
        got = Browser().get(urljoin("/", shown["image"]))
        check(f"Ảnh {kind} tải được và là ảnh vừa gửi",
              got.status == 200 and got.headers.get("Content-Type", "").startswith("image/") and "/upload/" in shown["image"], (shown, str(got)))
        check(f"Tên file ảnh {kind} do trang tự đặt", shown["image"].rsplit("/", 1)[-1] != image[0], shown)

    name, d = made_drink("sửa", 40001)
    page = edit_drink(d["id"], name, 45001)
    now = menu().get(name, {})
    check("Đổi giá món thì trang chủ đổi theo", now.get("price") == 45001, page)
    check("Sửa món không chọn ảnh mới thì giữ ảnh cũ", now.get("image") == d["image"], (d, now))
    for price in ("-1", "abc", "", "99999999999"):
        page = edit_drink(d["id"], name, price)
        check(f"Sửa giá thành {price!r} thì báo lỗi, giá giữ nguyên", page.error and menu().get(name, {}).get("price") == 45001, page)
        bad, page = add_drink(f"giá-sai-{price}", price)
        check(f"Thêm món giá {price!r} thì báo lỗi", page.error and not drink_rows(bad), page)
    for label, bad in (("trống", ""), ("151 ký tự", (RUN + "ế" * 151)[:151])):
        _, page = add_drink("", name=bad)
        check(f"Thêm món tên {label} thì báo lỗi", page.error, page)

    for label, twin in (("trùng", name), ("trùng, khác chữ hoa", name.upper())):
        _, page = add_drink("", 1000, name=twin)
        check(f"Thêm món tên {label} thì báo lỗi, món cũ giữ nguyên",
              page.error and menu().get(name, {}).get("price") == 45001, page)
    other, o = made_drink("khác", 30003)
    page = edit_drink(o["id"], name, 30003)
    check("Đổi tên món thành tên đã có thì báo lỗi", page.error and other in menu() and name in menu(), page)

    def act(action, drink_id):
        return a.submit("/admin/menu.php", {"action": action, "id": drink_id}, form_page="/admin/menu.php")

    page = act("hide", o["id"])
    check("Ẩn món thì trang chủ không còn", other not in menu(), page)
    b = Browser()
    add(b, o["id"], 1)
    check("Món đang ẩn không thêm vào giỏ được", not cart(b)[0], cart(b))
    act("show", o["id"])
    check("Hiện lại món thì trang chủ có lại", other in menu())
    act("delete", o["id"])
    check("Xóa món thì mất đúng món đó", not drink_rows(other) and name in menu())
    page = act("delete", "999999999")
    check("Xóa món không có thật không làm hỏng trang", page.status < 500 and name in menu(), page)


def t_admin_upload():
    admin()
    big = png(tail=b"\0" * (3 * 1024 * 1024 + 1000))
    bad = [("file .php", ("x.php", "application/x-php", PHP)), ("file .php đội tên .jpg", ("x.jpg", "image/jpeg", PHP)),
           ("file .php có đầu GIF", ("x.jpg", "image/jpeg", b"GIF89a" + PHP)), ("SVG có script", ("x.svg", "image/svg+xml", b"<svg xmlns='http://www.w3.org/2000/svg'><script>1</script></svg>")),
           ("HTML đội tên .png", ("x.png", "image/png", b"<!DOCTYPE html><script>1</script>")),
           ("file rỗng", ("x.png", "image/png", b"")), ("ảnh hơn 3 MB", ("x.png", "image/png", big))]
    for i, (label, image) in enumerate(bad):
        name, page = add_drink(f"tải-sai-{i}", image=image)
        check(f"Tải {label} thì báo lỗi, không thêm món", page.error and not drink_rows(name), page)
    name, page = add_drink("tải-quá-lớn", image=("x.png", "image/png", png(tail=b"\0" * (5 * 1024 * 1024 + 500000))))
    check("Tải file quá giới hạn của máy chủ (5,5 MB) thì không thêm món, không lỗi 500", page.status < 500 and not drink_rows(name), page)

    # Ảnh thật nhưng giấu mã PHP: được nhận cũng được, miễn không bao giờ chạy.
    for i, filename in enumerate(("anh.php", "anh.php.png", "anh.phtml", "../../anh.png", "anh.png")):
        name, page = add_drink(f"giấu-mã-{i}", image=(filename, "image/png", png(tail=PHP)))
        src = menu().get(name, {}).get("image", "")
        got = Browser().get(urljoin("/", src)) if src else None
        safe = got is None or (b"K42" not in got.body and re.search(r"/upload/[^/]+\.(png|jpe?g|webp)$", src))
        check(f"Ảnh giấu mã PHP tên {filename}: mã không chạy, đuôi file an toàn", safe and page.status < 500, (src, str(page)))


def t_orders_flow():
    a = admin()
    one, d1 = made_drink("tính-tiền-1", 37123)
    two, d2 = made_drink("tính-tiền-2", 41457)
    total = 2 * 37123 + 3 * 41457
    before = stats()
    need(None not in before, "trang tổng quan thiếu số để so")
    name, token = new_order("trả-tiền", [(d1["id"], 2), (d2["id"], 3)])
    check("Đơn có đúng tổng tiền", total in amounts(order_view(token)[1].dom.text()), total)
    check("Có đơn mới thì số đơn chờ tăng 1", stats()[2] == before[2] + 1, (before, stats()))
    oid = order_id(name)

    def jump(status, now):
        page = move(oid, status)
        check(f"Đơn đang {now}: chuyển sang {status or 'trống'!r} bị từ chối", order_view(token)[0] == now and page.error, page)

    for now, wrong, right in (("new", ("ready", "paid", "abc", ""), "making"), ("making", ("new", "paid"), "ready"),
                              ("ready", ("new", "making"), "paid")):
        for status in wrong:
            jump(status, now)
        check(f"Đơn đang {now}: chưa tính vào doanh thu", stats()[:2] == before[:2], (before, stats()))
        page = move(oid, right)
        check(f"Chuyển đơn từ {now} sang {right}", order_view(token)[0] == right, page)
    after = stats()
    check("Trả tiền xong thì doanh thu hôm nay tăng đúng số tiền", after[0] - before[0] == total, (before, after, total))
    check("Trả tiền xong thì doanh thu 7 ngày tăng đúng số tiền", after[1] - before[1] == total, (before, after, total))
    for status in ("cancelled", "new", "ready"):
        jump(status, "paid")
    check("Doanh thu không đổi sau các lần chuyển sai", stats()[:2] == after[:2], (after, stats()))
    check("Lọc theo trạng thái: đơn nằm ở paid, không nằm ở new",
          name in " ".join(p.dom.text() for p in admin_pages("/admin/orders.php?status=paid"))
          and name not in " ".join(p.dom.text() for p in admin_pages("/admin/orders.php?status=new")))

    # Đổi giá rồi xóa món: đơn cũ phải giữ nguyên.
    edit_drink(d1["id"], one, 99999)
    need(menu().get(one, {}).get("price") == 99999, "không đổi được giá để thử đơn cũ")
    seen = amounts(order_view(token)[1].dom.text())
    check("Đổi giá thì đơn cũ giữ giá cũ và tổng cũ", 37123 in seen and total in seen and 99999 not in seen, seen)
    check("Đổi giá thì doanh thu cũ không đổi", stats()[:2] == after[:2], (after, stats()))
    a.submit("/admin/menu.php", {"action": "delete", "id": d2["id"]}, form_page="/admin/menu.php")
    page = order_view(token)[1]
    check("Xóa món thì đơn cũ vẫn còn tên món và tổng tiền", two in page.dom.text() and total in amounts(page.dom.text()), page)

    # Giá đổi trong lúc khách đang có món trong giỏ.
    b = Browser()
    add(b, d1["id"], 1)
    need(cart(b)[1] == 99999, "giỏ chưa có món để thử đổi giá")
    form = next(f for f in b.get("/cart.php").dom.all("form") if "checkout.php" in f.attrs.get("action", ""))
    edit_drink(d1["id"], one, 50001)
    data = {**fields(form), "customer_name": f"Khách đổi giá {RUN}", "customer_phone": PHONE}
    got = b.post("/checkout.php", data, csrf=None)
    after_page = b.follow(got)
    check("Giá đổi khi khách đang xem giỏ thì quay lại giỏ, báo giá đổi, hiện giá mới",
          not order_token(got) and after_page.error and cart(b)[1] == 50001, (str(got), str(after_page), cart(b)))
    check("Xem lại giá mới rồi thì đặt được", order_token(checkout(b, f"Khách đổi giá {RUN}")))

    for stage in ("new", "making", "ready"):
        base = stats()
        who, tok = new_order(f"hủy-{stage}", [(d1["id"], 1)])
        cid = order_id(who)
        for step in ("making", "ready")[:("new", "making", "ready").index(stage)]:
            move(cid, step)
        page = move(cid, "cancelled")
        check(f"Hủy đơn đang {stage}: được, không tính tiền",
              order_view(tok)[0] == "cancelled" and stats()[:2] == base[:2], page)
        page = move(cid, "making")
        check(f"Đơn đã hủy (từ {stage}) không mở lại được", order_view(tok)[0] == "cancelled" and page.error, page)
    page = move("999999999", "making")
    check("Đổi trạng thái đơn không có thật thì báo lỗi, không lỗi 500", page.status in (200, 404) and (page.error or page.status == 404), page)


def t_admin_bookings():
    a = admin()
    twin = f"Trùng Tên {RUN}"
    for phone in ("0900000001", "0900000002"):
        Browser().submit("/reserve.php", booking(twin, phone=phone))
    found = bookings(twin)
    need(check("Hai khách trùng tên thành hai dòng", len(found) == 2, found), "thiếu hai dòng trùng tên")
    first = next(i for i, text in found.items() if "0900000001" in text)
    second = next(i for i in found if i != first)

    def delete(value):
        return a.submit("/admin/reservations.php", {"action": "delete", "id": value}, form_page="/admin/reservations.php")

    page = delete(first)
    left = bookings(twin)
    check("Xóa một khách thì mất đúng dòng đó, người trùng tên còn nguyên",
          list(left) == [second] and "0900000002" in left[second], (str(page), left))

    # Chỉ nhắm vào dòng của lượt thử này, để lỡ có lỗi cũng không xóa dữ liệu khác.
    page = delete(f"0 OR id={second}")
    check("SQL injection ở id khi xóa không xóa được gì", list(bookings(twin)) == [second] and page.status < 500, page)

    for q in ("' OR '1'='1' -- ", "' OR 1=1 #", "khong-co-" + RUN + "' OR guest_name LIKE '%", "\\", "'"):
        got = a.get("/admin/reservations.php?q=" + quote(q))
        check(f"SQL injection ở ô tìm {q!r}: không lòi ra dòng nào",
              got.status == 200 and "0900000002" not in got.dom.text(), got)
    check("Tìm tên có dấu thì ra", bookings(twin))
    for page_no in ("0", "-1", "abc", "99999999999999999999"):
        got = a.get(f"/admin/reservations.php?page={page_no}")
        check(f"Trang số {page_no} không làm hỏng danh sách", got.status in (200, 303, 302, 404), got)
    for query in ("?q[]=x", "?page[]=1"):
        got = a.get("/admin/reservations.php" + query)
        check(f"Danh sách đặt bàn với {query} không lỗi 500", got.status < 500, got)
    for query in ("?status=abc", "?status[]=new", "?status=" + quote("' OR '1'='1")):
        got = a.get("/admin/orders.php" + query)
        check(f"Danh sách đơn với {query} không lỗi 500", got.status < 500, got)


def t_xss_guest():
    d = next(iter(need(menu(), "trang chủ chưa có món").values()))
    for i, make in enumerate((lambda m: f'"><script>{m}</script>', lambda m: f"'\"><img src=x onerror={m}>")):
        mark = f"{RUN}k{i}"
        payload = make(mark)
        b = Browser()
        add(b, d["id"], 1)
        token = order_token(checkout(b, payload, payload))
        if not token:
            check(f"Tên và ghi chú có mã HTML ({i + 1}): không nhận cũng được", True)
        else:
            page = order_view(token)[1]
            check(f"Trang đơn: mã HTML trong tên và ghi chú chỉ là chữ ({i + 1})",
                  not runs_markup(page, mark) and page.dom.text().count(payload) >= 2, runs_markup(page, mark))
        b = Browser()
        add(b, d["id"], 1)
        back = b.follow(checkout(b, payload, payload, customer_phone=""))
        check(f"Giỏ điền lại form sau lỗi: mã HTML chỉ là chữ ({i + 1})", not runs_markup(back, mark), back)
        back = Browser().submit("/reserve.php", booking(payload, message=payload, people=0))
        check(f"Form đặt bàn điền lại sau lỗi: mã HTML chỉ là chữ ({i + 1})", not runs_markup(back, mark), back)
        back = login(Browser(), payload, "x")
        check(f"Form đăng nhập điền lại sau lỗi: mã HTML chỉ là chữ ({i + 1})", not runs_markup(back, mark), back)
        back = Browser().submit("/register.php", person(payload, first_name=payload, last_name=payload, password="1"))
        check(f"Form đăng ký điền lại sau lỗi: mã HTML chỉ là chữ ({i + 1})", not runs_markup(back, mark), back)
        b, user = Browser(), f"x{i}{RUN}"
        b.submit("/register.php", person(user, first_name=payload, last_name=payload))
        login(b, user, "mat-khau-thu-1")
        if guest_in(b):
            check(f"Trang tài khoản: mã HTML trong họ tên chỉ là chữ ({i + 1})",
                  not runs_markup(b.get("/account.php"), mark) and not runs_markup(b.get("/"), mark))
        Browser().submit("/reserve.php", booking(payload, message=payload))


def t_xss_admin():
    a = admin()
    for i in range(2):  # Đơn và lượt đặt bàn đã được t_xss_guest tạo ra.
        mark = f"{RUN}k{i}"
        for label, path in (("đơn", "/admin/orders.php?status=new"), ("đặt bàn", "/admin/reservations.php?q=" + mark)):
            pages = [p for p in admin_pages(path) if mark in p.html]
            need(any(mark in p.dom.text() or runs_markup(p, mark) for p in pages), f"không thấy dữ liệu có mã HTML ở trang {label}")
            check(f"Admin trang {label}: mã HTML của khách chỉ là chữ ({i + 1})", not any(runs_markup(p, mark) for p in pages))
    mark = RUN + "kq"
    got = a.get("/admin/reservations.php?q=" + quote(f'"><script>{mark}</script>'))
    check("Ô tìm kiếm in lại từ khóa thành chữ", not runs_markup(got, mark), got)
    mark = RUN + "km"
    name, page = add_drink("", 1000, name=f'"><script>{mark}</script>')
    check("Tên món có mã HTML chỉ là chữ ở trang chủ và trang admin",
          not any(runs_markup(p, mark) for p in (page, Browser().get("/"), a.get("/admin/menu.php"))))


# ---------- Dọn ----------

def cleanup():
    try:
        a = admin()
    except Skip:
        print("  Chưa vào được trang admin nên chưa dọn: đơn và lượt đặt bàn thử còn trong CSDL, tìm chữ " + RUN)
        return
    for drink_id in drink_rows(RUN):
        a.post("/admin/menu.php", {"action": "delete", "id": drink_id}, form_page="/admin/menu.php")
    for row_id in bookings(RUN):
        a.post("/admin/reservations.php", {"action": "delete", "id": row_id}, form_page="/admin/reservations.php")
    for status in ("new", "making", "ready"):
        for oid in rows(f"/admin/orders.php?status={status}", RUN):
            move(oid, "cancelled")
    left = len(drink_rows(RUN)) + len(bookings(RUN)) + sum(len(rows(f"/admin/orders.php?status={s}", RUN)) for s in STATUSES[:3])
    check("Dọn hết món, lượt đặt bàn và đơn chưa xong của lượt thử", left == 0, f"còn {left} dòng có chữ {RUN}")
    print("  Còn lại trong CSDL: đơn đã trả hoặc đã hủy và tài khoản khách có chữ " + RUN)


SECTIONS = [("Trang chủ và địa chỉ", t_home), ("Tài khoản khách", t_account), ("SQL injection ở đăng nhập", t_sql_login),
            ("Giỏ hàng", t_cart), ("Đặt món và xem đơn", t_checkout), ("Đặt bàn", t_reserve), ("CSRF", t_csrf),
            ("Admin đăng nhập", t_admin_login), ("Khóa trang admin", t_admin_locked), ("Admin: menu", t_admin_menu),
            ("Admin: tải ảnh", t_admin_upload), ("Admin: đơn và doanh thu", t_orders_flow),
            ("Admin: đặt bàn", t_admin_bookings), ("XSS ở trang khách", t_xss_guest), ("XSS ở trang admin", t_xss_admin)]


def main():
    if urlsplit(BASE).hostname not in ("127.0.0.1", "localhost", "::1") and os.environ.get("ALLOW_REMOTE") != "1":
        print(f"Bộ kiểm tra tạo dữ liệu giả nên chỉ chạy trên máy mình. Muốn chạy vào {BASE} thì đặt ALLOW_REMOTE=1.")
        return 1
    try:
        Browser().get("/")
    except OSError as err:
        print(f"Không gọi được {BASE}: {err}. Trang đã chạy chưa?")
        return 1
    print(f"Kiểm tra {BASE}, dữ liệu thử có chữ {RUN}")
    for title, run in SECTIONS + [("Dọn dữ liệu thử", cleanup)]:
        print(f"\n{title}")
        try:
            run()
        except Skip as why:
            skipped.append(title)
            print(f"  ----  Không kiểm được phần còn lại của mục này: {why}")
        except Exception:
            check(f"{title}: bài thử bị ngắt giữa chừng", False, traceback.format_exc(limit=-3))
    print("\nLỗi máy chủ")
    check("Không yêu cầu nào làm máy chủ trả lỗi 5xx", not server_errors,
          "\n             ".join(f"{k}: {v}" for k, v in server_errors.items()))
    print(f"\n{len(passed)} đạt, {len(failed)} hỏng, {len(skipped)} phần không kiểm được")
    for name in failed:
        print(f"  HỎNG  {name}")
    for name in skipped:
        print(f"  ----  {name}")
    return 1 if failed else 2 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())

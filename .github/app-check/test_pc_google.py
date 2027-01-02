# -*- coding: utf-8 -*-
"""02/01 · #169 + #178 — Đăng nhập Google trên app PC (pc-client/bluepc.py):
   nạp lớp Auth thật không mở cửa sổ Tk, giả Supabase qua B.http và giả trình duyệt qua hàm `mo`.
   Chạy:  python .github/app-check/test_pc_google.py [thư mục pc-client]"""
import base64, hashlib, http.client, json, os, re, secrets, shutil, socket, sys, tempfile, threading, time, urllib.parse
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp(prefix="cb_pc_gg_")
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

PC_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client")
sys.path.insert(0, PC_DIR)
SRC = open(os.path.join(PC_DIR, "bluepc.py"), encoding="utf-8").read().replace("\r\n", "\n")
import bluepc as B

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1; print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])


def raw_get(port, path, host=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        c.putrequest("GET", path, skip_host=True)
        c.putheader("Host", host if host is not None else f"127.0.0.1:{port}")
        c.endheaders()
        r = c.getresponse()
        body = r.read()
        hdrs = {k.lower(): v for k, v in r.getheaders()}
        return r.status, hdrs, body
    finally:
        try: c.close()
        except Exception: pass


def port_closed(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.5):
            return False
    except OSError:
        return True


def main():
    _orig_http = B.http
    _orig_lang = B.LANG
    _orig_en = B.EN_UI
    try:
        print("1. Kiểm tĩnh bluepc.py + ảnh chữ G 4 màu")
        ck("show_login có nút Tiếp tục với Google / Continue with Google và dòng kẻ hoặc dùng email",
           "Tiếp tục với Google" in SRC and "Continue with Google" in SRC
           and "hoặc dùng email" in SRC and "or use email" in SRC
           and "Chưa có tài khoản? Đăng ký trên web" in SRC)
        ck("show_login đưa cửa sổ lên trước (deiconify + lift + focus_force) và gắn huỷ khi rời màn",
           "self.root.deiconify(); self.root.lift(); self.root.focus_force()" in SRC
           and "self._stop_google()" in SRC and "self.auth.google_bat()" in SRC)
        g_png = B._google_g_png(18)
        ck("_google_g_png(18) sinh PNG hợp lệ", g_png.startswith(b"\x89PNG\r\n\x1a\n") and len(g_png) > 100, len(g_png))

        print("2. Kiểm google_bat()")
        a = B.Auth()
        calls = []

        def set_http(fn):
            B.http = fn

        def mock_settings(status, payload):
            def _h(method, url, body=None, headers=None, timeout=25):
                calls.append((method, url, body, dict(headers or {})))
                return status, payload
            return _h

        calls.clear()
        set_http(mock_settings(200, b'[{"g":null,"v":127}]'))
        r1 = a.google_bat()
        ck("google_bat: v=127, g=null → True, chỉ gửi apikey (không Authorization)",
           r1 is True and len(calls) == 1
           and "settings?id=eq.1&select=g:data->google_login,v:data->signup_v" in calls[0][1]
           and calls[0][3].get("apikey") == B.KEY and "Authorization" not in calls[0][3], (r1, calls))

        set_http(mock_settings(200, b'[{"g":true,"v":130}]'))
        ck("google_bat: v=130, g=true → True", a.google_bat() is True)

        set_http(mock_settings(200, b'[{"g":false,"v":127}]'))
        ck("google_bat: v=127, g=false → False", a.google_bat() is False)

        set_http(mock_settings(200, b'[{"g":true,"v":126}]'))
        ck("google_bat: v=126, g=true → False", a.google_bat() is False)

        set_http(mock_settings(200, b'[{"g":true,"v":true}]'))
        ck("google_bat: v=bool → False", a.google_bat() is False)

        def net_err(*_a, **_kw):
            raise B.ApiError(0, "Không có kết nối mạng.")
        set_http(net_err)
        ck("google_bat: lỗi mạng → None", a.google_bat() is None)

        set_http(mock_settings(500, b""))
        ck("google_bat: lỗi máy chủ 500 → None", a.google_bat() is None)

        print("3. Kiểm login_google: tham số PKCE, lọc Host/path/code/s, preconnect, lưu phiên, đóng cổng")
        used_codes = set()
        seen_http = []
        valid_code = secrets.token_hex(32)       # 64 ký tự 0-9a-f
        fake_rt = "rt-secret-" + secrets.token_hex(12)
        pkce_store = {}                          # ma -> c (mô phỏng bảng app_vao trên máy chủ)

        def sb_http(method, url, body=None, headers=None, timeout=25):
            seen_http.append((method, url, body, dict(headers or {})))
            path = url.split(B.SB)[-1]
            if method == "POST" and path == "/rest/v1/rpc/app_vao_lay":
                ma = (body or {}).get("p_ma") or ""
                goc = (body or {}).get("p_goc") or ""
                c_calc = base64.urlsafe_b64encode(hashlib.sha256(goc.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
                if ma in used_codes or pkce_store.get(ma) != c_calc:
                    return 200, b'{"loi":"APP_MA_SAI"}'
                used_codes.add(ma)
                return 200, json.dumps({"rt": fake_rt}).encode("utf-8")
            if method == "POST" and path == "/auth/v1/token?grant_type=refresh_token":
                if (body or {}).get("refresh_token") == fake_rt:
                    return 200, json.dumps({
                        "access_token": "tok-gg-1",
                        "refresh_token": "ref-gg-1",
                        "expires_in": 3600,
                        "user": {"id": "uid-gg-1", "email": "gg@example.test"},
                    }).encode("utf-8")
                return 400, b'{"error":"invalid_grant"}'
            return 404, b"{}"

        set_http(sb_http)
        opened_urls = []
        cb_checks = {}

        def fake_browser_full(url):
            opened_urls.append(url)
            u = urllib.parse.urlsplit(url)
            qs = dict(urllib.parse.parse_qsl(u.query))
            port = int(qs["p"])
            c_val = qs["c"]
            s_val = qs["s"]
            pkce_store[valid_code] = c_val

            def drive():
                # 3a. Mở 1 kết nối rỗi (browser preconnect) không gửi gì — máy chủ vẫn không được treo
                idle = socket.create_connection(("127.0.0.1", port), timeout=2)
                try:
                    # 3b. Đường khác → 404
                    cb_checks["other_path"] = raw_get(port, "/other")[0]
                    # 3c. Sai Host → từ chối (403), không đổi mã
                    cb_checks["bad_host"] = raw_get(port, f"/cb?code={valid_code}&s={s_val}", host=f"evil.test:{port}")[0]
                    # 3d. s sai → 404, không đổi mã, vẫn chờ
                    cb_checks["bad_s"] = raw_get(port, f"/cb?code={valid_code}&s=wrong-state-123")[0]
                    # 3e. code sai mẫu (ngắn / chữ hoa) → 404, không nhận
                    cb_checks["bad_code_short"] = raw_get(port, f"/cb?code=abcd&s={s_val}")[0]
                    cb_checks["bad_code_upper"] = raw_get(port, f"/cb?code={'A' * 64}&s={s_val}")[0]
                    time.sleep(0.05)
                    cb_checks["http_before_valid"] = len(seen_http)
                    # 3f. Đúng code + đúng s → 200 HTML sạch có Cache-Control: no-store
                    st, hdrs, body = raw_get(port, f"/cb?code={valid_code}&s={s_val}")
                    cb_checks["ok_status"] = st
                    cb_checks["ok_hdrs"] = hdrs
                    cb_checks["ok_body"] = body.decode("utf-8", "replace")
                finally:
                    try: idle.close()
                    except Exception: pass

            threading.Thread(target=drive, daemon=True).start()
            return True

        seen_http.clear()
        a.login_google(mo=fake_browser_full, cho=10)
        u0 = urllib.parse.urlsplit(opened_urls[0])
        q0 = dict(urllib.parse.parse_qsl(u0.query))
        port0 = int(q0["p"])
        lay_call = next((x for x in seen_http if "/rpc/app_vao_lay" in x[1]), None)
        goc_sent = (lay_call[2] or {}).get("p_goc", "") if lay_call else ""
        c_expected = base64.urlsafe_b64encode(hashlib.sha256(goc_sent.encode("ascii")).digest()).rstrip(b"=").decode("ascii")

        ck("đường mở đúng /google?app=pc&p=...&c=...&s=... và c == base64url(sha256(goc)) không dấu '='",
           u0.path == "/google" and q0.get("app") == "pc" and 1024 <= port0 <= 65535
           and re.fullmatch(r"[A-Za-z0-9_-]{43}", q0.get("c", ""))
           and "=" not in q0.get("c", "") and q0.get("c") == c_expected
           and len(q0.get("s", "")) >= 16, (opened_urls[0], q0))
        ck("đường khác → 404; sai Host → 403; s sai → 404 không đổi mã; code sai mẫu → 404 không nhận",
           cb_checks.get("other_path") == 404
           and cb_checks.get("bad_host") == 403
           and cb_checks.get("bad_s") == 404
           and cb_checks.get("bad_code_short") == 404
           and cb_checks.get("bad_code_upper") == 404
           and cb_checks.get("http_before_valid") == 0, cb_checks)
        ck("trang HTML trả về 200, Cache-Control: no-store, tiếng Việt sạch",
           cb_checks.get("ok_status") == 200
           and "no-store" in cb_checks.get("ok_hdrs", {}).get("cache-control", "")
           and "text/html" in cb_checks.get("ok_hdrs", {}).get("content-type", "")
           and "Đã đăng nhập" in cb_checks.get("ok_body", "")
           and "CloudBlue" in cb_checks.get("ok_body", ""), cb_checks)
        ck("app_vao_lay chỉ gửi apikey (không Authorization) và đúng p_ma/p_goc",
           lay_call is not None and lay_call[3].get("apikey") == B.KEY and "Authorization" not in lay_call[3]
           and lay_call[2].get("p_ma") == valid_code, lay_call)
        ck("lưu phiên thành công (email, uid, gg=True) và cổng 127.0.0.1 đã đóng",
           a.email == "gg@example.test" and a.uid == "uid-gg-1"
           and a.s.get("gg") is True and a._load().get("gg") is True
           and port_closed(port0), (a.s, port0))

        print("4. Kiểm giữ gg=True qua refresh, đổi mật khẩu báo hướng dẫn Google, login() thường bỏ gg")
        def ref_and_pw(method, url, body=None, headers=None, timeout=25):
            path = url.split(B.SB)[-1]
            if path == "/auth/v1/token?grant_type=refresh_token":
                return 200, json.dumps({
                    "access_token": "tok-gg-2",
                    "refresh_token": "ref-gg-2",
                    "expires_in": 3600,
                    "user": {"id": "uid-gg-1", "email": "gg@example.test"},
                }).encode("utf-8")
            if path == "/auth/v1/token?grant_type=password":
                if (body or {}).get("password") == "regular-ok":
                    return 200, json.dumps({
                        "access_token": "tok-pw-1",
                        "refresh_token": "ref-pw-1",
                        "expires_in": 3600,
                        "user": {"id": "uid-pw-1", "email": "pw@example.test"},
                    }).encode("utf-8")
                return 400, b'{"error_description":"Invalid login credentials"}'
            return 404, b"{}"

        set_http(ref_and_pw)
        new_tok = a.token(force=True)
        ck("token(force=True) làm mới phiên vẫn giữ gg=True",
           new_tok == "tok-gg-2" and a.s.get("gg") is True and a._load().get("gg") is True, a.s)

        pw_err_vi = ""
        try: a.change_password("sai", "MatKhauMoi123")
        except B.ApiError as e: pw_err_vi = str(e)
        ck("change_password sai mật khẩu trên tài khoản Google (VI) → thêm câu hướng dẫn đặt mật khẩu trên web",
           "Mật khẩu hiện tại không đúng." in pw_err_vi
           and "Tài khoản vào bằng Google chưa có mật khẩu: mở web cloudblue.vn › Bảo mật › Đặt mật khẩu." in pw_err_vi,
           pw_err_vi)

        B.EN_UI = True; B.LANG = "en"
        pw_err_en = ""
        try: a.change_password("sai", "MatKhauMoi123")
        except B.ApiError as e: pw_err_en = str(e)
        B.EN_UI = _orig_en; B.LANG = _orig_lang
        ck("change_password sai mật khẩu trên tài khoản Google (EN) → có hướng dẫn tiếng Anh",
           "current password is incorrect" in pw_err_en and "cloudblue.vn" in pw_err_en and "Google" in pw_err_en,
           pw_err_en)

        a.login("pw@example.test", "regular-ok")
        pw_err_reg = ""
        try: a.change_password("sai", "MatKhauMoi123")
        except B.ApiError as e: pw_err_reg = str(e)
        ck("login() thường bỏ khoá gg; change_password sai không kèm câu Google",
           not a.s.get("gg") and not a._load().get("gg")
           and "Mật khẩu hiện tại không đúng." in pw_err_reg and "Google" not in pw_err_reg,
           (a.s, pw_err_reg))

        print("5. Kiểm mã dùng lại, huỷ giữa chừng, quá giờ, không mở được trình duyệt, trang HTML tiếng Anh")
        set_http(sb_http)

        # 5a. Mã dùng lại (valid_code đã dùng ở bước 3 → APP_MA_SAI)
        def mo_reuse(url):
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            threading.Thread(target=lambda: raw_get(int(qs["p"]), f"/cb?code={valid_code}&s={qs['s']}"), daemon=True).start()
            return True

        reuse_err = ""
        try: a.login_google(mo=mo_reuse, cho=5)
        except B.ApiError as e: reuse_err = str(e)
        ck("mã dùng lại → báo 'Lượt đăng nhập đã hết hạn. Bấm lại giúp mình.'",
           reuse_err == "Lượt đăng nhập đã hết hạn. Bấm lại giúp mình.", reuse_err)

        # 5b. Huỷ giữa chừng → thoát < 2 giây & đóng cổng
        stop_ev = threading.Event()
        cancel_port = [0]

        def mo_cancel(url):
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            cancel_port[0] = int(qs["p"])
            threading.Timer(0.15, stop_ev.set).start()
            return True

        t0 = time.monotonic()
        cancel_err = None
        try: a.login_google(mo=mo_cancel, cho=30, dung=stop_ev)
        except B.ApiError as e: cancel_err = e
        dt_cancel = time.monotonic() - t0
        ck("huỷ giữa chừng → ném ApiError, thoát < 2 giây, cổng đã đóng",
           cancel_err is not None and dt_cancel < 2.0 and port_closed(cancel_port[0]),
           (cancel_err, round(dt_cancel, 3), cancel_port[0]))

        # 5c. Quá giờ → báo đúng câu & đóng cổng
        to_port = [0]

        def mo_timeout(url):
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            to_port[0] = int(qs["p"])
            return True

        to_err = ""
        try: a.login_google(mo=mo_timeout, cho=0.25)
        except B.ApiError as e: to_err = str(e)
        ck("quá giờ → báo 'Chưa thấy bạn chọn Gmail. Bấm lại giúp mình.' và cổng đã đóng",
           to_err == "Chưa thấy bạn chọn Gmail. Bấm lại giúp mình." and port_closed(to_port[0]),
           (to_err, to_port[0]))

        # 5d. Không mở được trình duyệt (mo trả False) → ném ApiError và đóng cổng
        fail_port = [0]

        def mo_fail(url):
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            fail_port[0] = int(qs["p"])
            return False

        open_err = ""
        try: a.login_google(mo=mo_fail, cho=5)
        except B.ApiError as e: open_err = str(e)
        ck("không mở được trình duyệt → ném ApiError dễ hiểu và đóng cổng",
           "trình duyệt" in open_err and port_closed(fail_port[0]), (open_err, fail_port[0]))

        # 5e. Trang HTML trả về theo LANG = "en"
        en_body = [""]
        en_code = secrets.token_hex(32)
        B.LANG = "en"; B.EN_UI = True

        def mo_en(url):
            qs = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
            pkce_store[en_code] = qs["c"]
            def go():
                _, _, body = raw_get(int(qs["p"]), f"/cb?code={en_code}&s={qs['s']}")
                en_body[0] = body.decode("utf-8", "replace")
            threading.Thread(target=go, daemon=True).start()
            return True

        a.login_google(mo=mo_en, cho=5)
        B.LANG = _orig_lang; B.EN_UI = _orig_en
        ck("LANG='en' → trang HTML trả về tiếng Anh",
           'lang="en"' in en_body[0] and "Signed in" in en_body[0] and "CloudBlue" in en_body[0], en_body[0])

        print("6. Kiểm không rò bí mật (goc / code / rt / s) trong log.txt")
        log_txt = open(B.LOGF, encoding="utf-8").read() if os.path.isfile(B.LOGF) else ""
        leaks = [lbl for lbl, val in (("goc", goc_sent), ("code", valid_code), ("en_code", en_code), ("rt", fake_rt), ("s", q0.get("s", "")))
                 if val and val in log_txt]
        ck("không có goc / code / rt / s trong log.txt", not leaks, (leaks, log_txt[:300]))
    finally:
        B.http = _orig_http
        B.LANG = _orig_lang
        B.EN_UI = _orig_en
        shutil.rmtree(_tmp, ignore_errors=True)

    print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
    sys.exit(0 if OK[0] == OK[1] else 1)


if __name__ == "__main__":
    main()

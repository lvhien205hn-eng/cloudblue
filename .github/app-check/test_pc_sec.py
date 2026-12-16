# -*- coding: utf-8 -*-
"""13/12a · #131 — Bảo mật tài khoản trên app PC (pc-client/bluepc.py): kiểm tĩnh + chạy thật Auth với http giả.
   Chạy không cần màn hình / mạng:  python .github/app-check/test_pc_sec.py [thư mục pc-client]"""
import json, os, sys, tempfile, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp()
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


print("1. Kiểm tĩnh bluepc.py")
ck("có SecurityDlg, MfaDlg, ua_label", all(x in SRC for x in ("class SecurityDlg(Dlg):", "class MfaDlg(Dlg):", "def ua_label(")))
ck("menu ⋯ có 'Bảo mật tài khoản…' đứng trước 'Giao diện…'",
   "Bảo mật tài khoản…" in SRC and SRC.index("Bảo mật tài khoản…") < SRC.index("Giao diện…"))
ck("SecurityDlg nhánh admin có 🛡 bảo vệ + read_only=True, không có ô đổi mật khẩu ở nhánh admin",
   "Tài khoản quản trị được bảo vệ" in SRC and "self._paint_sessions(sess, serr, read_only=True)" in SRC)
ck("_sec_check bỏ qua admin (role == 'admin') và gắn <FocusIn> + 60000ms",
   'prof.get("role") == "admin"' in SRC and "<FocusIn>" in SRC and "self.root.after(60000, self._sec_tick)" in SRC)
ck("Launcher.logout gọi logout_server trước auth.logout()",
   "self.auth.logout_server" in SRC and SRC.index("self.auth.logout_server") < SRC.index("self.auth.logout(); self.show_login()"))

print("2. Chạy thật Auth với http giả")
_orig_http = B.http
try:
    a = B.Auth()
    a._save({"access_token": "tok-cur", "refresh_token": "ref-1", "expires_in": 3600,
             "user": {"id": "u-1", "email": "khach@cb.test"}})
    calls = []
    plan = {}

    def fake_http(method, url, body=None, headers=None, timeout=25):
        calls.append((method, url, body, dict(headers or {}), timeout))
        key = (method, url.split(B.SB)[-1])
        h = plan.get(key)
        if callable(h): return h(method, url, body, headers, timeout)
        if isinstance(h, Exception): raise h
        return h or (200, b"{}")

    B.http = fake_http

    # 2a. change_password — sai mật khẩu hiện tại (400)
    calls.clear(); plan.clear()
    plan[("POST", "/auth/v1/token?grant_type=password")] = (400, b'{"error_description":"Invalid login credentials"}')
    err_msg = ""
    try: a.change_password("sai", "MatKhauMoi123")
    except B.ApiError as e: err_msg = str(e)
    ck("change_password sai mật khẩu (400) → báo 'Mật khẩu hiện tại không đúng.', KHÔNG gọi PUT /auth/v1/user",
       "Mật khẩu hiện tại không đúng" in err_msg and not any(c[0] == "PUT" for c in calls), (err_msg, calls))

    # 2b. change_password — đúng mật khẩu → token → logout tạm → PUT user → logout others → pw_changed
    calls.clear(); plan.clear()
    plan[("POST", "/auth/v1/token?grant_type=password")] = (200, b'{"access_token":"tok-tmp"}')
    plan[("POST", "/auth/v1/logout?scope=local")] = (204, b"")
    plan[("PUT", "/auth/v1/user")] = (200, b'{"id":"u-1"}')
    plan[("POST", "/auth/v1/logout?scope=others")] = (204, b"")
    plan[("POST", "/rest/v1/rpc/pw_changed")] = (200, b'{"ok":true}')
    a.change_password("dung1234", "MatKhauMoi123")
    seq = [(c[0], c[1].split(B.SB)[-1]) for c in calls]
    ck("change_password đúng → gọi đủ token → logout tạm (tok-tmp) → PUT user → logout others → pw_changed",
       seq == [("POST", "/auth/v1/token?grant_type=password"),
               ("POST", "/auth/v1/logout?scope=local"),
               ("PUT", "/auth/v1/user"),
               ("POST", "/auth/v1/logout?scope=others"),
               ("POST", "/rest/v1/rpc/pw_changed")]
       and calls[1][3].get("Authorization") == "Bearer tok-tmp"
       and calls[2][2] == {"password": "MatKhauMoi123"}, (seq, calls))

    # 2c. session_ok — true / false / 404 (nghỉ 30 phút) / lỗi mạng
    calls.clear(); plan.clear(); a._sec_off = 0.0
    plan[("POST", "/rest/v1/rpc/my_session_ok")] = (200, b"true")
    ck("session_ok: true → 1", a.session_ok() == 1)
    plan[("POST", "/rest/v1/rpc/my_session_ok")] = (200, b"false")
    ck("session_ok: false → 0", a.session_ok() == 0)
    plan[("POST", "/rest/v1/rpc/my_session_ok")] = B.ApiError(0, "Không có kết nối mạng.")
    ck("session_ok: lỗi mạng → -1 (không văng oan)", a.session_ok() == -1)
    calls.clear()
    plan[("POST", "/rest/v1/rpc/my_session_ok")] = (404, b'{"code":"PGRST202","message":"Could not find the function public.my_session_ok"}')
    r404 = a.session_ok()
    r_skip = a.session_ok()
    ck("session_ok: 404 → -1 và nghỉ 30 phút (lần sau không gọi http)",
       r404 == -1 and r_skip == -1 and a._sec_off > time.time() + 1700 and len(calls) == 1, (r404, r_skip, len(calls)))

    # 2d. mfa_verify — lưu phiên mới
    calls.clear(); plan.clear()
    plan[("POST", "/auth/v1/factors/fac-1/challenge")] = (200, b'{"id":"ch-1"}')
    plan[("POST", "/auth/v1/factors/fac-1/verify")] = (200, b'{"access_token":"tok-aal2","refresh_token":"ref-2","expires_in":3600,"user":{"id":"u-1","email":"khach@cb.test"}}')
    a.mfa_verify("fac-1", "123456")
    saved = a._load()
    raw_disk = json.load(open(B.SESS, encoding="utf-8"))
    enc_ok = (raw_disk.get("enc") == "dpapi" and "tok-aal2" not in json.dumps(raw_disk)) if os.name == "nt" else True
    ck("mfa_verify thành công → gọi challenge + verify và lưu phiên mới (tok-aal2, mã hoá DPAPI trên Windows)",
       saved.get("access") == "tok-aal2" and saved.get("refresh") == "ref-2" and enc_ok
       and calls[1][2] == {"challenge_id": "ch-1", "code": "123456"}, (saved, raw_disk, calls))

    # 2e. mfa_verify mã sai (422)
    plan[("POST", "/auth/v1/factors/fac-1/verify")] = (422, b'{"message":"Invalid TOTP"}')
    mfa_err = ""
    try: a.mfa_verify("fac-1", "000000")
    except B.ApiError as e: mfa_err = str(e)
    ck("mfa_verify mã sai (422) → báo lỗi Google Authenticator", "Google Authenticator" in mfa_err, mfa_err)

    # 2f. ua_label
    ck("ua_label: App Android · App PC · Chrome Windows · Safari iPhone · rỗng",
       B.ua_label("BlueRobloxApp/2.8") == "📱 App Android 2.8"
       and B.ua_label("BlueRobloxPC/1.9") == "💻 App máy tính 1.9"
       and B.ua_label("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/130.0.0.0 Safari/537.36") == "💻 Chrome · Windows"
       and B.ua_label("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile/15E148 Safari/604.1") == "📱 Safari · iPhone"
       and B.ua_label("") == "Thiết bị không rõ")
finally:
    B.http = _orig_http

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

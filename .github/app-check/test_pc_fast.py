# -*- coding: utf-8 -*-
"""Gói L (#30) · App PC siêu nhanh: kiểm bể giữ kết nối http(), Auth.token() đường nhanh, Launcher.refresh() song song + vẽ sớm.
   Chạy:  python test_pc_fast.py <thư mục pc-client>"""
import gzip, http.server, inspect, json, os, shutil, socket, sys, tempfile, threading, time, urllib.parse, urllib.request
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp(prefix="cb_fast_")
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import bluepc as B

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])


# ---------------- Máy chủ HTTP/1.1 giả trên 127.0.0.1 ----------------
class FakeServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self):
        self.mu = threading.Lock()
        self.conns = 0
        self.reqs = {}
        self.last_headers = {}
        super().__init__(("127.0.0.1", 0), FakeHandler)

    def reset_counts(self):
        with self.mu:
            self.conns = 0
            self.reqs.clear()
            self.last_headers = {}

    def bump_req(self, path, headers):
        with self.mu:
            self.reqs[path] = self.reqs.get(path, 0) + 1
            self.last_headers = {k.lower(): v for k, v in headers.items()}


class FakeHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *a):
        pass

    def setup(self):
        with self.server.mu:
            self.server.conns += 1
        super().setup()

    def _send(self, code, body, extra_hdr=None):
        self.send_response(code)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra_hdr or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if body:
            self.wfile.write(body)
        self.wfile.flush()

    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        p = u.path
        self.server.bump_req(p, self.headers)
        if p == "/ok":
            self._send(200, b'{"ok":true,"v":1}', {"Content-Type": "application/json"})
        elif p == "/gz":
            raw = gzip.compress(b'{"gz":"cloudblue-ok"}')
            self._send(200, raw, {"Content-Type": "application/json", "Content-Encoding": "gzip"})
        elif p == "/close":
            # Đóng kết nối ngay sau khi trả lời mà KHÔNG gửi tiêu đề Connection: close
            self._send(200, b'{"closing":true}', {"Content-Type": "application/json"})
            self.close_connection = True
        elif p == "/r302":
            self._send(302, b"", {"Location": "/ok"})
        elif p == "/e500":
            self._send(500, b'{"error":"server_boom"}', {"Content-Type": "application/json"})
        elif p == "/slow":
            qs = urllib.parse.parse_qs(u.query)
            ms = int((qs.get("ms") or ["20"])[0])
            time.sleep(ms / 1000.0)
            self._send(200, b'{"slow":true}', {"Content-Type": "application/json"})
        else:
            self._send(404, b'{"error":"not_found"}')

    def do_POST(self):
        u = urllib.parse.urlsplit(self.path)
        p = u.path
        self.server.bump_req(p, self.headers)
        n = int(self.headers.get("Content-Length") or "0")
        body = self.rfile.read(n) if n > 0 else b""
        if p == "/post":
            self._send(200, body, {"Content-Type": "application/json"})
        else:
            self._send(404, b'{"error":"not_found"}')


def run_group_a(srv, base):
    print("Nhóm A · Bể giữ kết nối http()")
    host_key = ("http", "127.0.0.1", srv.server_address[1])

    # A1. 5 GET /ok liên tiếp → 1 kết nối, reuse tăng 4
    B.http_pool_reset()
    srv.reset_counts()
    r0 = B.HP_STAT["reuse"]
    res_a1 = [B.http("GET", base + "/ok") for _ in range(5)]
    ck("A1 · 5 GET /ok liên tiếp: đúng 1 kết nối, reuse tăng 4",
       all(s == 200 and b == b'{"ok":true,"v":1}' for s, b in res_a1)
       and srv.conns == 1 and B.HP_STAT["reuse"] - r0 == 4,
       (srv.conns, B.HP_STAT["reuse"] - r0, res_a1))

    # A2. GET /gz → giải nén đúng
    st, raw = B.http("GET", base + "/gz")
    ck("A2 · GET /gz: tự giải nén gzip đúng thân JSON",
       st == 200 and raw == b'{"gz":"cloudblue-ok"}', (st, raw))

    # A3. GET /close rồi GET /ok → vẫn 200, không văng lỗi
    B.http_pool_reset()
    st1, _ = B.http("GET", base + "/close")
    time.sleep(0.05)
    try:
        st2, raw2 = B.http("GET", base + "/ok")
        a3_err = None
    except Exception as ex:
        st2, raw2, a3_err = 0, b"", repr(ex)
    ck("A3 · GET /close (không gửi Connection: close) rồi GET /ok → 200, không lỗi",
       a3_err is None and st1 == 200 and st2 == 200 and raw2 == b'{"ok":true,"v":1}',
       (st1, st2, raw2, a3_err))

    # A4. POST không bao giờ gửi 2 lần
    B.http_pool_reset()
    srv.reset_counts()
    st_p, raw_p = B.http("POST", base + "/post", {"k": "v1"})
    ck("A4a · POST /post bình thường: trả đúng thân, máy chủ nhận đúng 1 lần",
       st_p == 200 and json.loads(raw_p) == {"k": "v1"} and srv.reqs.get("/post", 0) == 1,
       (st_p, raw_p, srv.reqs))

    orig_alive = B._hp_alive
    try:
        # Dựng kết nối chết mà _hp_alive không phát hiện → POST ra ApiError(0) và máy chủ nhận <= 1 lần
        B.http_pool_reset()
        srv.reset_counts()
        B.http("GET", base + "/close")
        time.sleep(0.05)
        B._hp_alive = lambda c: True
        post_err = None
        try:
            B.http("POST", base + "/post", {"pay": 1})
        except B.ApiError as e:
            post_err = e
        post_cnt = srv.reqs.get("/post", 0)

        # Cùng tình huống với GET → tự thử lại đúng 1 lần, ra 200, retry tăng 1
        B.http_pool_reset()
        B.http("GET", base + "/close")
        time.sleep(0.05)
        rt0 = B.HP_STAT["retry"]
        st_g, raw_g = B.http("GET", base + "/ok")
        rt_diff = B.HP_STAT["retry"] - rt0
    finally:
        B._hp_alive = orig_alive
    ck("A4b · kết nối rảnh chết bị lọt: POST ra ApiError(0) & nhận <= 1 lần; GET thử lại đúng 1 lần ra 200",
       isinstance(post_err, B.ApiError) and post_err.code == 0 and post_cnt <= 1
       and st_g == 200 and raw_g == b'{"ok":true,"v":1}' and rt_diff == 1,
       (post_err, post_cnt, st_g, rt_diff))

    # A5. HP_IDLE_POST = 0.2: GET, ngủ 0.5s, POST → kết nối mới; GET kế tiếp dùng lại
    orig_idle_post = B.HP_IDLE_POST
    try:
        B.HP_IDLE_POST = 0.2
        B.http_pool_reset()
        srv.reset_counts()
        B.http("GET", base + "/ok")
        c_after_get = srv.conns
        time.sleep(0.5)
        st_p2, _ = B.http("POST", base + "/post", {"x": 2})
        c_after_post = srv.conns
        r_before = B.HP_STAT["reuse"]
        st_g2, _ = B.http("GET", base + "/ok")
        c_after_get2 = srv.conns
        r_after = B.HP_STAT["reuse"]
    finally:
        B.HP_IDLE_POST = orig_idle_post
    ck("A5 · HP_IDLE_POST=0.2: ngủ 0.5s → POST mở kết nối mới; GET kế dùng lại kết nối",
       st_p2 == 200 and st_g2 == 200 and c_after_get == 1 and c_after_post == 2
       and c_after_get2 == 2 and r_after - r_before == 1,
       (c_after_get, c_after_post, c_after_get2, r_after - r_before))

    # A6. 16 luồng × 5 GET /slow?ms=20 cùng lúc → 80 đúng, 0 lỗi, rảnh <= HP_MAX_IDLE
    B.http_pool_reset()
    results = []
    errs = []
    mu = threading.Lock()
    def worker():
        for _ in range(5):
            try:
                s, b = B.http("GET", base + "/slow?ms=20")
                with mu: results.append((s, b))
            except Exception as ex:
                with mu: errs.append(repr(ex))
    ths = [threading.Thread(target=worker) for _ in range(16)]
    for t in ths: t.start()
    for t in ths: t.join(timeout=15)
    with B._HP_LOCK:
        idle_n = len(B._HP_IDLE.get(host_key, []))
    ck("A6 · 16 luồng × 5 GET /slow?ms=20: 80 câu trả lời đúng, 0 lỗi, rảnh <= HP_MAX_IDLE",
       len(errs) == 0 and len(results) == 80
       and all(s == 200 and b == b'{"slow":true}' for s, b in results)
       and idle_n <= B.HP_MAX_IDLE,
       (len(results), len(errs), idle_n, B.HP_MAX_IDLE))

    # A7. GET /r302 → ra thân của /ok
    st_r, raw_r = B.http("GET", base + "/r302")
    ck("A7 · GET /r302 tự theo chuyển hướng ra thân /ok",
       st_r == 200 and raw_r == b'{"ok":true,"v":1}', (st_r, raw_r))

    # A8. GET /e500 → trả (500, thân), không văng lỗi
    try:
        st_5, raw_5 = B.http("GET", base + "/e500")
        a8_err = None
    except Exception as ex:
        st_5, raw_5, a8_err = 0, b"", repr(ex)
    ck("A8 · GET /e500 trả (500, thân) không văng lỗi",
       a8_err is None and st_5 == 500 and raw_5 == b'{"error":"server_boom"}',
       (st_5, raw_5, a8_err))

    # A9. CB_HTTP_POOL=0 → đi đường cũ (old tăng)
    old_env = os.environ.get("CB_HTTP_POOL")
    try:
        os.environ["CB_HTTP_POOL"] = "0"
        o0 = B.HP_STAT["old"]
        st_o, raw_o = B.http("GET", base + "/ok")
        o_diff = B.HP_STAT["old"] - o0
    finally:
        if old_env is None: os.environ.pop("CB_HTTP_POOL", None)
        else: os.environ["CB_HTTP_POOL"] = old_env
    ck("A9 · CB_HTTP_POOL=0 đi đường cũ (HP_STAT['old'] tăng)",
       st_o == 200 and raw_o == b'{"ok":true,"v":1}' and o_diff == 1, (st_o, o_diff))

    # A10. Cổng không ai nghe → ApiError(0, "Không có kết nối mạng.")
    s_tmp = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s_tmp.bind(("127.0.0.1", 0))
    dead_port = s_tmp.getsockname()[1]
    s_tmp.close()
    e10 = None
    try:
        B.http("GET", f"http://127.0.0.1:{dead_port}/ok", timeout=2)
    except B.ApiError as ex:
        e10 = ex
    ck("A10 · Cổng không ai nghe → ApiError mã 0, chữ 'Không có kết nối mạng.'",
       isinstance(e10, B.ApiError) and e10.code == 0 and str(e10) == "Không có kết nối mạng.",
       repr(e10))

    # A11. Tiêu đề gửi đi: dict → application/json; bytes không có CT → application/x-www-form-urlencoded; không gửi x-cb-dev cho 127.0.0.1; User-Agent BlueRobloxPC/
    orig_dev, orig_sb = B.DEV_ID, B.SB
    try:
        B.DEV_ID = "dev-test-123"
        B.http("POST", base + "/post", {"hello": 1})
        h_local = dict(srv.last_headers)
        B.http("POST", base + "/post", b"a=1&b=2")
        h_form = dict(srv.last_headers)
        # Kiểm thêm: khi URL bắt đầu bằng B.SB thì mới gửi x-cb-dev
        B.SB = base
        B.http("GET", base + "/ok")
        h_sb = dict(srv.last_headers)
    finally:
        B.DEV_ID, B.SB = orig_dev, orig_sb
    ck("A11 · Tiêu đề: dict → json, bytes → form-urlencoded, 127.0.0.1 không có x-cb-dev (chỉ có với B.SB), UA BlueRobloxPC/",
       h_local.get("content-type") == "application/json"
       and h_form.get("content-type") == "application/x-www-form-urlencoded"
       and "x-cb-dev" not in h_local
       and str(h_local.get("user-agent", "")).startswith("BlueRobloxPC/")
       and h_sb.get("x-cb-dev") == "dev-test-123",
       (h_local, h_form, h_sb))

    # A12. Proxy hệ thống → _hp_use False; proxy_bypass True → True
    orig_gp, orig_pb = urllib.request.getproxies, urllib.request.proxy_bypass
    try:
        urllib.request.getproxies = lambda: {"http": "http://127.0.0.1:8888"}
        urllib.request.proxy_bypass = lambda h: False
        B._HP_PROXY.update(t=0.0, v=None, by={})
        use_proxy = B._hp_use("http://example.invalid/")

        urllib.request.proxy_bypass = lambda h: True
        B._HP_PROXY.update(t=0.0, v=None, by={})
        use_bypass = B._hp_use("http://example.invalid/")
    finally:
        urllib.request.getproxies, urllib.request.proxy_bypass = orig_gp, orig_pb
        B._HP_PROXY.update(t=0.0, v=None, by={})
    ck("A12 · Proxy hệ thống → _hp_use False; proxy_bypass True → True",
       use_proxy is False and use_bypass is True, (use_proxy, use_bypass))


def run_group_b():
    print("Nhóm B · Auth.token() đường nhanh & khoá đồng thời")
    orig_fl = B.FileLock
    orig_http = B.http
    fl_cnt = [0]
    http_cnt = [0]

    class CountingLock(orig_fl):
        def __enter__(self):
            fl_cnt[0] += 1
            return super().__enter__()

    def fake_http_fail(*a, **kw):
        http_cnt[0] += 1
        raise AssertionError("Không được gọi http ở đường nhanh")

    try:
        # B1. Phiên còn hạn, gọi token() 200 lần → 0 FileLock, 0 http
        a = B.Auth()
        a._save({"access_token": "tok-1", "refresh_token": "ref-1", "expires_in": 3600,
                 "user": {"id": "uid-1", "email": "u@example.invalid"}})
        B.FileLock = CountingLock
        B.http = fake_http_fail
        fl_cnt[0] = 0; http_cnt[0] = 0
        toks = [a.token() for _ in range(200)]
        ck("B1 · Phiên còn hạn gọi token() 200 lần: 0 lần FileLock, 0 lần http",
           all(t == "tok-1" for t in toks) and fl_cnt[0] == 0 and http_cnt[0] == 0,
           (len(set(toks)), fl_cnt[0], http_cnt[0]))

        # B2. Cửa sổ khác ghi lại tệp phiên (nội dung + mtime đổi) → đọc lại trả mã MỚI
        a2 = B.Auth()
        a2._save({"access_token": "tok-2-new-window", "refresh_token": "ref-2", "expires_in": 3600,
                  "user": {"id": "uid-1", "email": "u@example.invalid"}})
        st_f = os.stat(B.SESS)
        os.utime(B.SESS, ns=(st_f.st_atime_ns, st_f.st_mtime_ns + 2_000_000_000))
        fl_before = fl_cnt[0]
        t_new = a.token()
        ck("B2 · Cửa sổ khác đổi tệp phiên → lần gọi kế đọc lại và trả mã MỚI",
           t_new == "tok-2-new-window" and fl_cnt[0] > fl_before and http_cnt[0] == 0,
           (t_new, fl_cnt[0] - fl_before, http_cnt[0]))

        # B3. Tệp phiên bị xoá → ApiError 401
        os.remove(B.SESS)
        e3 = None
        try:
            a.token()
        except B.ApiError as ex:
            e3 = ex
        ck("B3 · Tệp phiên bị xoá → ApiError 401",
           isinstance(e3, B.ApiError) and e3.code == 401, repr(e3))

        # B4. token(force=True) → đường chậm, gọi làm mới, lưu mã mới; lần sau lại đi đường nhanh
        a._save({"access_token": "tok-old", "refresh_token": "ref-old", "expires_in": 3600,
                 "user": {"id": "uid-1", "email": "u@example.invalid"}})
        def fake_refresh(method, url, body=None, headers=None, timeout=25):
            http_cnt[0] += 1
            return 200, json.dumps({"access_token": "tok-forced", "refresh_token": "ref-forced", "expires_in": 3600}).encode()
        B.http = fake_refresh
        fl_cnt[0] = 0; http_cnt[0] = 0
        t_f = a.token(force=True)
        fl_after_force, http_after_force = fl_cnt[0], http_cnt[0]
        t_fast = a.token()
        ck("B4 · token(force=True) làm mới qua đường chậm, lưu mã mới; lần sau lại đi đường nhanh",
           t_f == "tok-forced" and fl_after_force == 1 and http_after_force == 1
           and t_fast == "tok-forced" and fl_cnt[0] == 1 and http_cnt[0] == 1,
           (t_f, t_fast, fl_after_force, http_after_force, fl_cnt[0], http_cnt[0]))

        # B5. Phiên hết hạn + 8 luồng gọi token() cùng lúc → làm mới ĐÚNG 1 lần, 8 luồng nhận cùng 1 mã
        a._save({"access_token": "tok-expired", "refresh_token": "ref-exp", "expires_in": 10,
                 "user": {"id": "uid-1", "email": "u@example.invalid"}})
        http_cnt[0] = 0
        def fake_refresh_slow(method, url, body=None, headers=None, timeout=25):
            http_cnt[0] += 1
            time.sleep(0.08)
            return 200, json.dumps({"access_token": "tok-shared-8", "refresh_token": "ref-shared-8", "expires_in": 3600}).encode()
        B.http = fake_refresh_slow
        bar = threading.Barrier(8)
        got8 = []
        err8 = []
        mu8 = threading.Lock()
        def w8():
            try:
                bar.wait(timeout=5)
                t = a.token()
                with mu8: got8.append(t)
            except Exception as ex:
                with mu8: err8.append(repr(ex))
        ths = [threading.Thread(target=w8) for _ in range(8)]
        for th in ths: th.start()
        for th in ths: th.join(timeout=10)
        ck("B5 · Phiên hết hạn + 8 luồng đồng thời: làm mới ĐÚNG 1 lần, 8 luồng nhận cùng 1 mã",
           len(err8) == 0 and http_cnt[0] == 1 and got8 == ["tok-shared-8"] * 8,
           (http_cnt[0], got8, err8))

        # B6. Làm mới bị từ chối (400) → ApiError 401 và phiên bị xoá
        a._save({"access_token": "tok-exp2", "refresh_token": "ref-bad", "expires_in": 10,
                 "user": {"id": "uid-1", "email": "u@example.invalid"}})
        B.http = lambda *a, **kw: (400, b'{"error":"invalid_grant"}')
        e6 = None
        try:
            a.token()
        except B.ApiError as ex:
            e6 = ex
        ck("B6 · Làm mới bị từ chối (400) → ApiError 401 và tệp phiên bị xoá",
           isinstance(e6, B.ApiError) and e6.code == 401 and not os.path.exists(B.SESS) and not a.s,
           (repr(e6), os.path.exists(B.SESS), a.s))
    finally:
        B.FileLock = orig_fl
        B.http = orig_http


# ---------------- Đối tượng giả cho Nhóm C (Launcher.refresh) ----------------
def _reset_caches():
    B.BLUE["t"] = 0.0; B.BLUE["info"] = None
    B.WHEEL["t"] = 0.0; B.WHEEL["st"] = None
    B.OFFERS["t"] = 0.0; B.OFFERS["pub"] = None; B.OFFERS["my"] = None
    B.OUTDATED["min"] = ""; B.OUTDATED["v"] = False


class FakeWidget:
    def __init__(self):
        self.text = ""
        self.exists = True
    def winfo_exists(self): return self.exists
    def config(self, **kw):
        if "text" in kw: self.text = kw["text"]


class FakeLauncher:
    def __init__(self, auth, shop):
        self.auth = auth
        self.shop = shop
        self.msg = FakeWidget()
        self.bal = FakeWidget()
        self.prof = None
        self.vps_last = None
        self.vm_last = None
        self.vm_pcs = set()
        self._ui_mu = threading.Lock()
        self.events = []
        self.renders = []
        self.vps_paints = []
        self.vm_paints = []
        self.logins = []
        self.outdated = 0
        self.done_ev = threading.Event()
        self.fail_ev = threading.Event()
        self.t0 = time.perf_counter()

    def _rec(self, name, val=None):
        self.events.append((name, time.perf_counter() - self.t0, val))

    def ui(self, fn):
        with self._ui_mu:
            fn()

    def render(self, rows):
        self._rec("render", rows)
        self.renders.append((time.perf_counter() - self.t0, rows))

    def _paint_vps(self, vps):
        self._rec("_paint_vps", vps)
        self.vps_paints.append(vps)

    def _paint_vm(self, vm):
        self._rec("_paint_vm", vm)
        self.vm_paints.append(vm)

    def _paint_update(self): self._rec("_paint_update")
    def _paint_blue(self): self._rec("_paint_blue")
    def _paint_wheel(self): self._rec("_paint_wheel")
    def _paint_offers(self): self._rec("_paint_offers")
    def _paint_promo(self): self._rec("_paint_promo")
    def _paint_site(self): self._rec("_paint_site")
    def _auto_update(self):
        self._rec("_auto_update")
        self.done_ev.set()
    def _admin_mfa_check(self): self._rec("_admin_mfa_check")

    def show_login(self, m):
        self._rec("show_login", m)
        self.logins.append(m)
        self.fail_ev.set()

    def _show_outdated(self):
        self._rec("_show_outdated")
        self.outdated += 1
        self.fail_ev.set()


def run_group_c():
    print("Nhóm C · Launcher.refresh() song song + vẽ sớm + luật lỗi")

    # C1. Song song: mỗi lượt giả ngủ 0.12s → render đầu < 0.5s, vẽ đủ < 0.8s
    _reset_caches()
    class AuthC1:
        def token(self): return "tok"
        def phones(self): time.sleep(0.12); return [{"id": "p1"}]
        def rpc(self, fn, args=None):
            time.sleep(0.12)
            if fn == "pc_my_vps": return {"items": []}
            if fn == "vm_my": return {"items": []}
            if fn == "blue_info": return {"on": True, "blue": 10}
            if fn == "wheel_status": return {"state": "off"}
            if fn == "promo_public": return {"ok": True}
            if fn == "promo_my": return {"items": []}
            return {}
    class ShopC1:
        def site(self): time.sleep(0.12); return {"min_app_pc": ""}
        def profile(self): time.sleep(0.12); return {"balance": 50000}
    g1 = FakeLauncher(AuthC1(), ShopC1())
    g1.t0 = time.perf_counter()
    B.Launcher.refresh(g1, False)
    ok_done = g1.done_ev.wait(timeout=3.0)
    t_first = g1.renders[0][0] if g1.renders else 99.0
    t_full = next((t for n, t, _ in g1.events if n == "_auto_update"), 99.0)
    ck("C1 · Song song (mỗi lượt ngủ 0.12s): render đầu < 0.5s, vẽ đủ < 0.8s",
       ok_done and t_first < 0.5 and t_full < 0.8,
       f"first={t_first:.3f}s full={t_full:.3f}s")

    # C2. Vẽ sớm: Blue/vòng quay/ưu đãi/site ngủ 0.6s → render trước khi chúng xong; lượt cuối gọi đủ 7 hàm _paint_*
    _reset_caches()
    slow_done = {}
    class AuthC2:
        def token(self): return "tok"
        def phones(self): time.sleep(0.02); return [{"id": "p2"}]
        def rpc(self, fn, args=None):
            if fn in ("pc_my_vps", "vm_my"): time.sleep(0.02); return {"items": []}
            if fn in ("blue_info", "wheel_status", "promo_public"):
                time.sleep(0.6)
                slow_done[fn] = time.perf_counter() - g2.t0
                return {"on": False} if fn == "blue_info" else {}
            if fn == "promo_my": return {}
            return {}
    class ShopC2:
        def site(self):
            time.sleep(0.6)
            slow_done["site"] = time.perf_counter() - g2.t0
            return {}
        def profile(self): time.sleep(0.02); return {"balance": 1000}
    g2 = FakeLauncher(AuthC2(), ShopC2())
    g2.t0 = time.perf_counter()
    B.Launcher.refresh(g2, False)
    ok_done2 = g2.done_ev.wait(timeout=3.0)
    t_first2 = g2.renders[0][0] if g2.renders else 99.0
    min_slow = min(slow_done.values()) if slow_done else 0.0
    painted = {n for n, _, _ in g2.events}
    need7 = {"_paint_update", "_paint_blue", "_paint_wheel", "_paint_offers", "_paint_promo", "_paint_site", "_auto_update"}
    ck("C2 · Vẽ sớm trước khi Blue/vòng quay/ưu đãi/site xong; lượt cuối gọi đủ 7 hàm _paint_*",
       ok_done2 and len(g2.renders) >= 2 and t_first2 < min_slow and need7 <= painted,
       f"first={t_first2:.3f}s min_slow={min_slow:.3f}s renders={len(g2.renders)} missing={need7 - painted}")

    # Hàm tiện ích chờ refresh khi không chắc có done_ev hay fail_ev
    def wait_threads():
        time.sleep(0.15)

    # C3a. phones văng ApiError(401) → show_login đúng 1 lần, không render
    _reset_caches()
    class Auth3a:
        def token(self): return "tok"
        def phones(self): raise B.ApiError(401, "Het phien")
        def rpc(self, fn, args=None): return {}
    class Shop3a:
        def site(self): return {}
        def profile(self): return {"balance": 0}
    g3a = FakeLauncher(Auth3a(), Shop3a())
    B.Launcher.refresh(g3a, False)
    g3a.fail_ev.wait(timeout=2.0); wait_threads()
    ck("C3a · phones văng ApiError(401) → show_login đúng 1 lần, không render",
       len(g3a.logins) == 1 and len(g3a.renders) == 0, (g3a.logins, g3a.renders))

    # C3b. phones văng ApiError(0): quiet=False → msg có chữ lỗi; quiet=True → không gì cả
    _reset_caches()
    class Auth3b(Auth3a):
        def phones(self): raise B.ApiError(0, "Loi mang thu")
    g3b1 = FakeLauncher(Auth3b(), Shop3a())
    B.Launcher.refresh(g3b1, quiet=False)
    wait_threads()
    _reset_caches()
    g3b2 = FakeLauncher(Auth3b(), Shop3a())
    B.Launcher.refresh(g3b2, quiet=True)
    wait_threads()
    ck("C3b · phones ApiError(0): quiet=False ghi vào msg; quiet=True không ghi msg, không render",
       g3b1.msg.text == "Loi mang thu" and len(g3b1.renders) == 0
       and g3b2.msg.text == "" and len(g3b2.renders) == 0 and len(g3b2.logins) == 0,
       (g3b1.msg.text, g3b2.msg.text, g3b1.renders, g3b2.renders))

    # C3c. must_update() True + phones lỗi → _show_outdated
    _reset_caches()
    orig_mu = B.must_update
    try:
        B.must_update = lambda: True
        g3c = FakeLauncher(Auth3b(), Shop3a())
        B.Launcher.refresh(g3c, quiet=False)
        g3c.fail_ev.wait(timeout=2.0); wait_threads()
    finally:
        B.must_update = orig_mu
    ck("C3c · must_update() True + phones lỗi → gọi _show_outdated",
       g3c.outdated == 1 and len(g3c.renders) == 0, (g3c.outdated, g3c.renders))

    # C3d. pc_my_vps lỗi → vẫn vẽ với vps = None
    _reset_caches()
    class Auth3d:
        def token(self): return "tok"
        def phones(self): return [{"id": "p3d"}]
        def rpc(self, fn, args=None):
            if fn == "pc_my_vps": raise RuntimeError("vps fail")
            return {}
    g3d = FakeLauncher(Auth3d(), Shop3a())
    g3d.vps_last = {"old": 1}
    B.Launcher.refresh(g3d, False)
    g3d.done_ev.wait(timeout=2.0)
    ck("C3d · pc_my_vps lỗi → vẫn vẽ với vps = None",
       len(g3d.renders) >= 1 and g3d.vps_last is None and g3d.vps_paints[-1] is None,
       (g3d.vps_last, g3d.vps_paints))

    # C3e. vm_my lỗi mạng → giữ vm_last cũ; lỗi vm_missing → None
    _reset_caches()
    class Auth3eNet:
        def token(self): return "tok"
        def phones(self): return []
        def rpc(self, fn, args=None):
            if fn == "vm_my": raise B.ApiError(0, "Không có kết nối mạng.")
            return {}
    g3e1 = FakeLauncher(Auth3eNet(), Shop3a())
    g3e1.vm_last = {"items": [{"id": "keep-vm"}]}
    B.Launcher.refresh(g3e1, False)
    g3e1.done_ev.wait(timeout=2.0)

    _reset_caches()
    class Auth3eMiss(Auth3eNet):
        def rpc(self, fn, args=None):
            if fn == "vm_my": raise B.ApiError(404, "Could not find the function public.vm_my (PGRST202)")
            return {}
    g3e2 = FakeLauncher(Auth3eMiss(), Shop3a())
    g3e2.vm_last = {"items": [{"id": "drop-vm"}]}
    B.Launcher.refresh(g3e2, False)
    g3e2.done_ev.wait(timeout=2.0)
    ck("C3e · vm_my lỗi mạng giữ vm_last cũ; lỗi vm_missing đặt vm_last = None",
       g3e1.vm_last == {"items": [{"id": "keep-vm"}]} and g3e2.vm_last is None,
       (g3e1.vm_last, g3e2.vm_last))

    # C3f. profile văng 401 → show_login; lỗi khác → vẫn vẽ và prof cũ giữ nguyên
    _reset_caches()
    class AuthOk:
        def token(self): return "tok"
        def phones(self): return [{"id": "p3f"}]
        def rpc(self, fn, args=None): return {}
    class ShopProf401:
        def site(self): return {}
        def profile(self): raise B.ApiError(401, "Het phien prof")
    g3f1 = FakeLauncher(AuthOk(), ShopProf401())
    B.Launcher.refresh(g3f1, False)
    g3f1.fail_ev.wait(timeout=2.0); wait_threads()

    _reset_caches()
    class ShopProf500:
        def site(self): return {}
        def profile(self): raise B.ApiError(500, "Loi tam")
    g3f2 = FakeLauncher(AuthOk(), ShopProf500())
    g3f2.prof = {"balance": 99999}
    B.Launcher.refresh(g3f2, False)
    g3f2.done_ev.wait(timeout=2.0)
    ck("C3f · profile 401 → show_login & không render; lỗi khác → vẫn vẽ và giữ prof cũ",
       len(g3f1.logins) == 1 and len(g3f1.renders) == 0
       and len(g3f2.renders) >= 1 and g3f2.prof == {"balance": 99999},
       (g3f1.logins, g3f1.renders, g3f2.prof))

    # C3g. blue_info văng 401 → show_login
    _reset_caches()
    class AuthBlue401:
        def token(self): return "tok"
        def phones(self): return []
        def rpc(self, fn, args=None):
            if fn == "blue_info": raise B.ApiError(401, "Het phien blue")
            return {}
    g3g = FakeLauncher(AuthBlue401(), Shop3a())
    B.Launcher.refresh(g3g, False)
    g3g.fail_ev.wait(timeout=2.0); wait_threads()
    ck("C3g · blue_info văng 401 → gọi show_login",
       len(g3g.logins) == 1, g3g.logins)

    # C3h. auth không có token → vẫn chạy; token() văng 401 → show_login ngay và KHÔNG gọi lượt đọc nào khác
    _reset_caches()
    class AuthNoTok:
        def phones(self): return [{"id": "notok"}]
        def rpc(self, fn, args=None): return {}
    g3h1 = FakeLauncher(AuthNoTok(), Shop3a())
    B.Launcher.refresh(g3h1, False)
    ok_h1 = g3h1.done_ev.wait(timeout=2.0)

    _reset_caches()
    other_calls = []
    class AuthTok401:
        def token(self): raise B.ApiError(401, "Het han")
        def phones(self): other_calls.append("phones"); return []
        def rpc(self, fn, args=None): other_calls.append("rpc:" + fn); return {}
    class ShopTrack:
        def site(self): other_calls.append("site"); return {}
        def profile(self): other_calls.append("profile"); return {}
    g3h2 = FakeLauncher(AuthTok401(), ShopTrack())
    B.Launcher.refresh(g3h2, False)
    g3h2.fail_ev.wait(timeout=2.0); wait_threads()
    ck("C3h · auth không có token vẫn chạy; token() văng 401 → show_login ngay, 0 lượt đọc khác",
       ok_h1 and len(g3h1.renders) >= 1 and len(g3h2.logins) == 1 and other_calls == [],
       (ok_h1, g3h2.logins, other_calls))

    # C4. Hai lần refresh() liên tiếp, lượt 1 chậm hơn lượt 2 → lượt 1 KHÔNG đè lên lượt 2
    _reset_caches()
    call_idx = [0]
    mu_c4 = threading.Lock()
    class AuthC4:
        def token(self): return "tok"
        def phones(self):
            with mu_c4:
                call_idx[0] += 1
                n = call_idx[0]
            if n == 1:
                time.sleep(0.28)
                return [{"id": "old-gen-1"}]
            time.sleep(0.02)
            return [{"id": "new-gen-2"}]
        def rpc(self, fn, args=None): return {}
    g4 = FakeLauncher(AuthC4(), Shop3a())
    B.Launcher.refresh(g4, False)
    time.sleep(0.04)
    B.Launcher.refresh(g4, False)
    time.sleep(0.45)
    last_rows = g4.renders[-1][1] if g4.renders else None
    ck("C4 · 2 lần refresh() liên tiếp (lượt 1 chậm hơn lượt 2): lượt 1 KHÔNG đè lượt 2",
       last_rows == [{"id": "new-gen-2"}], g4.renders)

    # C5. Kiểm tĩnh mã nguồn Launcher.refresh
    src = inspect.getsource(B.Launcher.refresh)
    s1 = 'if any(isinstance(r, dict) and r.get("real_device") for r in rows or []): real_catalog(self)'
    s2 = 'vm = self.auth.rpc("vm_my", {})'
    s3 = 'self._paint_vm(vm)'
    i_site = src.find("self.shop.site()")
    i_upd = src.find("fetch_update_info(")
    ck("C5 · Kiểm tĩnh Launcher.refresh: đủ 3 chuỗi ghim, có threading.Thread, site() trước fetch_update_info(",
       s1 in src and s2 in src and s3 in src and "threading.Thread" in src and 0 <= i_site < i_upd,
       (s1 in src, s2 in src, s3 in src, "threading.Thread" in src, i_site, i_upd))


def main():
    srv = FakeServer()
    th = threading.Thread(target=srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        run_group_a(srv, base)
        run_group_b()
        run_group_c()
    finally:
        B.http_pool_reset()
        srv.shutdown()
        srv.server_close()
        shutil.rmtree(_tmp, ignore_errors=True)

    ok_n = OK[0]
    fail_n = OK[1] - OK[0]
    print(f"\n{ok_n} đạt / {fail_n} trượt")
    sys.exit(0 if fail_n == 0 else 1)


if __name__ == "__main__":
    main()

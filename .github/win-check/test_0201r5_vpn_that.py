# -*- coding: utf-8 -*-
"""02/01r5 · #173 — Kiểm thử « Thay đổi IP máy » cho ĐIỆN THOẠI THẬT (BlueReal):
   realtools.py · real_api.py · real_daemon.py · real_stream.py · sua-may-that.py.
   Dùng cbvpnctl giả + điện thoại giả (không cần mạng / điện thoại thật).
   Chạy: python .github/win-check/test_0201r5_vpn_that.py"""
import http.client
import importlib.util
import json
import os
import socket
import sys
import tempfile
import threading
import time
import types
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.join(ROOT, "windows") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "windows"))

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:900], flush=True)


def load(name, relpath):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, relpath))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


# ---------------------------------------------------------------------------
# 1. cbvpnctl giả theo đúng hợp đồng chung.txt
# ---------------------------------------------------------------------------
def tra_khi_tat(luu=None, nuoc=True):
    """02/01r6: cbvpn chưa chạy thì cbvpnctl.trang THẬT vẫn trả ok=True. Bản giả cũ trả ok=False nên che mất lỗi « máy thật không tự bật được công cụ »
       → dùng luôn hàm thật (chỉ thay đường hỏi tiến trình)."""
    import importlib.util as _iu
    sp = _iu.spec_from_file_location("cbvpnctl_that", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "windows", "cbvpnctl.py"))
    m = _iu.module_from_spec(sp); sp.loader.exec_module(m)
    m.goi = lambda *a, **k: {"ok": False, "ma": "tat", "loi": "chưa chạy"}
    return m.trang("", "may", luu=luu, nuoc=nuoc)


class FakeCbVpnCtl:
    VPN_VER = "02.01b"
    VPN_CTL = "02/01r8"
    CONG_SOCKS = 12099
    CONG_API = 12098

    def __init__(self):
        self.reset()

    def reset(self):
        self.running = True
        self.san_sang_calls = []
        self.goi_calls = []
        self.canh_calls = []
        self.bo_calls = []
        self.mo_calls = []
        self.mays = {}
        self.mk_seq = 0
        self.nuoc_ds = [
            {"cc": "JP", "loai": "nhanh", "vpn": 3, "tor": 1, "ms": 85, "mbps": 40},
            {"cc": "KR", "loai": "nhanh", "vpn": 2, "tor": 1, "ms": 95, "mbps": 35},
        ]

    def mk_moi(self):
        self.mk_seq += 1
        return f"FakeSecretPassKey0000{self.mk_seq:03d}"

    def px_cho(self, ten, mk, host):
        return {"kind": "socks5", "host": host, "port": 12099, "user": ten, "pass": mk, "vpn": True}

    def ten_nuoc(self, cc):
        return {"JP": "Nhật Bản", "KR": "Hàn Quốc", "US": "Mỹ"}.get(str(cc).upper(), str(cc))

    def san_sang(self, home, lan_ip=None, cho=60):
        self.san_sang_calls.append((home, lan_ip))
        self.running = True
        return True, "ok"

    def goi(self, home, method, path, body=None, timeout=50):
        self.goi_calls.append((method, path, body))
        if not self.running:
            return {"ok": False, "ma": "tat", "loi": "Công cụ đổi IP đang khởi động lại, thử lại sau vài giây."}
        if method == "GET" and path.startswith("/may?ten="):
            ten = path.split("ten=", 1)[1]
            m = self.mays.get(ten)
            return {"ok": True, "may": dict(m) if m else {"on": False, "trang": "tat"}}
        if method == "POST" and path == "/dat":
            ten = body["may"]
            m = {
                "ten": ten, "on": True, "cc": body["cc"], "ip": "198.51.100.10",
                "loai": "vpn", "ms": 85, "tu": int(time.time()), "trang": "dang",
                "loi": "", "xoay": body.get("xoay", "giu"), "phut": body.get("phut", 30),
                "ngat": bool(body.get("ngat")), "ke": 0, "dem": 1,
            }
            self.mays[ten] = m
            return {"ok": True, "may": dict(m)}
        if method == "POST" and path == "/doi":
            ten = body["may"]
            m = self.mays.get(ten)
            if not m:
                return {"ok": False, "ma": "khong_may", "loi": "Máy chưa bật đổi IP."}
            m["ip"] = "198.51.100.22"
            m["ms"] = 72
            m["dem"] = m.get("dem", 1) + 1
            return {"ok": True, "may": dict(m)}
        if method == "POST" and path == "/cai":
            ten = body["may"]
            m = self.mays.get(ten)
            if not m:
                return {"ok": False, "ma": "khong_may", "loi": "Máy chưa bật đổi IP."}
            m["xoay"] = body["xoay"]
            m["phut"] = body["phut"]
            m["ngat"] = bool(body["ngat"])
            return {"ok": True, "may": dict(m)}
        if method == "POST" and path == "/bo":
            self.mays.pop(body["may"], None)
            return {"ok": True}
        return {"ok": False, "ma": "sai_yc", "loi": "Sai yêu cầu"}

    def trang(self, home, ten, luu=None, nuoc=True):
        if not self.running:
            return tra_khi_tat(luu, nuoc)
        m = self.mays.get(ten)
        res = {
            "ok": True, "on": bool(m), "cc": (m or {}).get("cc", ""),
            "ip": (m or {}).get("ip", ""), "loai": (m or {}).get("loai", ""),
            "ms": (m or {}).get("ms", 0), "tu": (m or {}).get("tu", 0),
            "trang": (m or {}).get("trang", "tat"), "loi": "",
            "xoay": (m or luu or {}).get("xoay", "giu"),
            "phut": (m or luu or {}).get("phut", 30),
            "ngat": bool((m or luu or {}).get("ngat", False)), "ke": 0,
        }
        if nuoc:
            res["nuoc"] = list(self.nuoc_ds)
        return res

    def canh(self, home, can, lan_ip=None):
        self.canh_calls.append((can, lan_ip))

    def bo(self, home, ten):
        self.bo_calls.append(ten)
        self.mays.pop(ten, None)

    def mo(self, home, ten):
        self.mo_calls.append(ten)


# ---------------------------------------------------------------------------
# 2. Kiểm tra realtools.py: lan_ip_cho, real_vpn_get/set, ngat -> failover: false
# ---------------------------------------------------------------------------
print("== 1) realtools.py ==", flush=True)
rt = load("rt_vpn_test", "windows/realtools.py")

# lan_ip_cho: mock socket UDP getsockname
_orig_sock = socket.socket


class _FakeUdpSock:
    def __init__(self, *a, **kw):
        self.dst = None

    def connect(self, addr):
        self.dst = addr

    def getsockname(self):
        return ("192.0.2.5", 54321)

    def close(self):
        pass


socket.socket = _FakeUdpSock
try:
    sh_ip = lambda cmd, t=15: "2: lo    inet 127.0.0.1/8 scope host lo\n5: eth0    inet 192.0.2.88/24 brd 192.0.2.255 scope global eth0\n"
    ck("lan_ip_cho trả IP máy chủ qua UDP connect", rt.lan_ip_cho(sh_ip) == "192.0.2.5")
    ck("lan_ip_cho trả '' khi điện thoại không có eth0/wlan0", rt.lan_ip_cho(lambda c, t=15: "1: lo inet 127.0.0.1/8\n") == "")
finally:
    socket.socket = _orig_sock

# real_vpn_get / set / all
tmp_home = tempfile.mkdtemp(prefix="cb_vpn_real_")
os.makedirs(os.path.join(tmp_home, "logs"), exist_ok=True)
vpn_f = os.path.join(tmp_home, "logs", "real-vpn.json")
ck("real_vpn_get trống → None", rt.real_vpn_get(vpn_f, "SER001") is None)
rt.real_vpn_set(vpn_f, "SER001", {"cc": "JP", "xoay": "giu", "phut": 30, "ngat": True, "mk": "abc12345", "proxy_khach": None})
ck("real_vpn_get đọc đúng dữ liệu đã lưu", (rt.real_vpn_get(vpn_f, "SER001") or {}).get("cc") == "JP")
ck("real_vpn_all có SER001", "SER001" in rt.real_vpn_all(vpn_f))
rt.real_vpn_set(vpn_f, "SER001", None)
ck("real_vpn_set(None) xoá sạch", rt.real_vpn_get(vpn_f, "SER001") is None)

# 02/01r7 · #181: real_px_apply không bao giờ ghi "failover": False, kể cả bản lưu cũ còn ngat=True
captured_confs = []
fake_bin = os.path.join(tmp_home, "cbproxy-arm64")
open(fake_bin, "wb").write(b"fakebin")


def fake_push(src, dst, t=120):
    if dst.endswith("/conf.json"):
        captured_confs.append(json.load(open(src, encoding="utf-8")))


def fake_sh_apply(cmd, t=20):
    if "su -c id" in cmd:
        return "uid=0(root)"
    if "cbproxy up" in cmd:
        return '{"ok":true,"state":{"mode":"proxy","ip":"198.51.100.10","ms":50}}\nPX_END'
    return "OK"


ok1, _, _ = rt.real_px_apply(
    fake_sh_apply, fake_push,
    {"kind": "socks5", "host": "192.0.2.5", "port": 12099, "user": "SER001", "pass": "pw", "vpn": True, "ngat": True},
    tmp_home, bin_path=fake_bin, bin_md5="00000000000000000000000000000000",
)
ck("real_px_apply(bản cũ ngat=True) không ghi failover=False", ok1 and "failover" not in captured_confs[-1], captured_confs[-1])

ok2, _, _ = rt.real_px_apply(
    fake_sh_apply, fake_push,
    {"kind": "socks5", "host": "192.0.2.5", "port": 12099, "user": "SER001", "pass": "pw", "vpn": True, "ngat": False},
    tmp_home, bin_path=fake_bin, bin_md5="00000000000000000000000000000000",
)
ck("real_px_apply(ngat=False) không đặt failover=False", ok2 and "failover" not in captured_confs[-1], captured_confs[-1])


# ---------------------------------------------------------------------------
# 3. Kiểm tra realphone/real_api.py (HTTP thật ở cổng ngẫu nhiên)
# ---------------------------------------------------------------------------
print("== 2) real_api.py ==", flush=True)
open(os.path.join(tmp_home, "cloudphone.conf"), "w").write(
    "SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-r\n"
)
os.environ["HOME"] = tmp_home
os.environ["CB_HOME"] = tmp_home
os.environ["USERPROFILE"] = tmp_home

cp = load("real_api_vpn_test", "realphone/real_api.py")
fake_vpn = FakeCbVpnCtl()
cp.cbvpnctl = fake_vpn
cp.HOME = tmp_home
cp.REAL_PROXY_F = os.path.join(tmp_home, "logs", "real-proxy.json")
cp.REAL_VPN_F = os.path.join(tmp_home, "logs", "real-vpn.json")
cp._vpn_fw_done = True  # không gọi netsh trong test

OWNER = "33333333-3333-4333-8333-333333333333"
SHARED = "66666666-6666-4666-8666-666666666666"
REAL_PID = "aaaaaaaa-0000-4000-8000-000000000001"
DEV_ID = "dddddddd-0000-4000-8000-000000000001"
SERIAL = "TESTSER0001"

SETTINGS_DATA = {}


def fake_sb_get(path, token=None):
    if path.startswith("/rest/v1/settings?id=eq.1"):
        return [{"data": dict(SETTINGS_DATA)}]
    if path.startswith("/rest/v1/cloud_phones?id=eq."):
        return [{
            "id": REAL_PID, "user_id": OWNER, "name": "S9 Test", "ram": 6, "cpu": 8,
            "status": "active", "node": "win-r", "container": "real_test",
            "port": None, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False,
            "real_device": DEV_ID,
        }]
    if path.startswith("/rest/v1/real_devices?id=eq."):
        return [{"serial": SERIAL, "node": "win-r", "info": {}}]
    if path.startswith("/rest/v1/cloud_phone_shares?"):
        return [{"id": "sh1"}] if SHARED in path else []
    return []


cp.sb_get = fake_sb_get
cp.whoami = lambda tok: {"uid": tok, "admin": False} if tok in (OWNER, SHARED) else None
cp.share_users = lambda pid: {SHARED} if pid == REAL_PID else set()
cp.maint = lambda: {}
cp.log = lambda *a: None
cp.shell = lambda port, cmd, t=20: types.SimpleNamespace(returncode=0, stdout="", stderr="")
cp.adb = lambda port, args, timeout=20: types.SimpleNamespace(returncode=0, stdout="", stderr="")

# Mock realtools functions used by real_api
apply_calls = []
px_alive = [False]
sh_calls = []
lan_calls = []
cp.shell = lambda port, cmd, t=20: (sh_calls.append(cmd), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1]
cp.realtools.lan_ip_cho = lambda sh: (lan_calls.append(1), "192.0.2.5")[1]
cp.realtools.real_px_state = lambda sh: {"alive": px_alive[0], "mode": "proxy" if px_alive[0] else "dead"}


def mock_px_apply(sh, push_fn, px, home, cfg=None, **kw):
    apply_calls.append(px)
    px_alive[0] = bool(px)
    return True, ("Đã BẬT proxy" if px else "Đã TẮT proxy"), {"mode": "proxy" if px else "off"}


cp.realtools.real_px_apply = mock_px_apply

srv = cp.ThreadingHTTPServer(("127.0.0.1", 0), cp.H)
port_http = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()


def req(method, path, uid=OWNER, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Authorization": f"Bearer {uid}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    r = urllib.request.Request(f"http://127.0.0.1:{port_http}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))


def wait_job(jid, uid=OWNER):
    for _ in range(100):
        st, j = req("GET", f"/cpapi/job?id={jid}", uid=uid)
        if j.get("state") in ("done", "error"):
            return {"ok": j.get("state") == "done", "state": j.get("state"), "msg": j.get("msg", "")}
        time.sleep(0.03)
    return {"ok": False, "state": "timeout", "msg": ""}


# 3a. Shared user -> 403
st, j = req("GET", f"/cpapi/{REAL_PID}/vpn", uid=SHARED)
ck("Người được chia sẻ GET /vpn → 403", st == 403, (st, j))
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", uid=SHARED, body={"do": "dat", "cc": "JP"})
ck("Người được chia sẻ POST /vpn → 403", st == 403, (st, j))

# 3b. GET when process not running -> dang_bat=True + background san_sang (giãn ≥ 15s)
fake_vpn.running = False
lan_calls.clear()
sh_calls.clear()
cp._vpn_boot_t = 0.0
st, j = req("GET", f"/cpapi/{REAL_PID}/vpn")
ck("GET /vpn khi tiến trình tắt → dang_bat=True, nuoc=[]", st == 200 and j.get("dang_bat") is True and j.get("trang") == "tat" and j.get("nuoc") == [], j)
time.sleep(0.15)
ck("GET /vpn khi tắt đã kích san_sang ngầm", len(fake_vpn.san_sang_calls) >= 1, fake_vpn.san_sang_calls)
# Hỏi thêm 3 lần ngay trong < 15s → lan_ip_cho không bị gọi thêm
for _ in range(3):
    req("GET", f"/cpapi/{REAL_PID}/vpn")
time.sleep(0.1)
ck("GET /vpn khi tắt giãn ≥ 15s: lan_ip_cho chỉ gọi đúng 1 lần", len(lan_calls) == 1, lan_calls)
# 3b1. 02/01r6: máy ĐANG bật đổi IP mà cbvpn vừa chết / máy chủ vừa khởi động lại → vẫn báo đúng nước, « đang nối » + tự bật lại
fake_vpn.running = False
cp._vpn_boot_t = 0.0
_luu0 = cp.realtools.real_vpn_get
cp.realtools.real_vpn_get = lambda *a, **k: {"cc": "JP", "xoay": "phien", "phut": 30, "ngat": False}
n_ss = len(fake_vpn.san_sang_calls)
try:
    st, j = req("GET", f"/cpapi/{REAL_PID}/vpn?nuoc=0")
    time.sleep(0.15)
finally:
    cp.realtools.real_vpn_get = _luu0
ck("GET /vpn khi máy đang bật mà cbvpn vừa chết → on, đúng nước, trang=noi, dang_bat, tự bật lại",
   st == 200 and j.get("on") is True and j.get("cc") == "JP" and j.get("trang") == "noi" and j.get("dang_bat") is True and j.get("bat") is True
   and len(fake_vpn.san_sang_calls) == n_ss + 1, (j, len(fake_vpn.san_sang_calls) - n_ss))

# 3b2. GET khi tiến trình đang chạy (5 lần liên tiếp) KHÔNG gọi adb / sh / lan_ip_cho
fake_vpn.running = True
lan_calls.clear()
sh_calls.clear()
for _ in range(5):
    st, j = req("GET", f"/cpapi/{REAL_PID}/vpn")
ck("GET /vpn khi đang chạy 5 lần liên tiếp → 0 lệnh sh/adb và 0 lan_ip_cho",
   st == 200 and len(sh_calls) == 0 and len(lan_calls) == 0, (len(sh_calls), len(lan_calls)))

# 3c. ?nuoc=0 & settings.data.vpn.on === false -> bat=False, dat/doi/cai -> 403, tat -> 200
fake_vpn.running = True
SETTINGS_DATA["vpn"] = {"on": False}
cp._vpn_cfg_cache["t"] = 0.0
st, j = req("GET", f"/cpapi/{REAL_PID}/vpn?nuoc=0")
ck("GET /vpn?nuoc=0 không kèm nuoc và bat=False", st == 200 and "nuoc" not in j and j.get("bat") is False, j)
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "dat", "cc": "JP"})
ck("settings tắt → POST dat bị 403", st == 403, (st, j))
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "doi"})
ck("settings tắt → POST doi bị 403", st == 403, (st, j))
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "cai", "xoay": "giu", "phut": 30, "ngat": False})
ck("settings tắt → POST cai bị 403", st == 403, (st, j))
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "tat"})
jr_off = wait_job(j["job"]) if st == 200 and "job" in j else {}
ck("settings tắt → POST tat VẪN được phép và chạy xong", st == 200 and jr_off.get("ok"), (st, j, jr_off))
for thu_c, mong in (([REAL_PID[:8]], True), (["bbbbbbbb"], False), (["aaaa"], False)):
    SETTINGS_DATA["vpn"] = {"on": False, "thu": thu_c}; cp._vpn_cfg_cache["t"] = 0.0
    st, j = req("GET", f"/cpapi/{REAL_PID}/vpn?nuoc=0")
    ck(f"máy thử {thu_c!r} → bat={mong}", st == 200 and j.get("bat") is mong, j)
SETTINGS_DATA.clear()
cp._vpn_cfg_cache["t"] = 0.0

# 3d. Customer proxy stashed on dat, restored on tat
cust_px = {"kind": "socks5", "host": "198.51.100.77", "port": 1080, "user": "u1", "pass": "p1"}
cp.realtools.real_px_store_set(cp.REAL_PROXY_F, SERIAL, cust_px)
apply_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "dat", "cc": "JP", "xoay": "phut", "phut": 15, "ngat": True})
ck("POST /vpn dat trả job", st == 200 and "job" in j, (st, j))
jr = wait_job(j["job"])
ck("Job dat xong với câu báo tiếng Việt đúng nước & ms", jr.get("ok") and "Nhật Bản" in jr.get("msg", "") and "85 ms" in jr.get("msg", ""), jr)
ck("dat với ngat=True của app cũ → đẩy cbproxy không ngắt mạng", len(apply_calls) == 1 and not apply_calls[-1].get("ngat") and apply_calls[-1].get("vpn") is True, apply_calls)
saved_vpn = cp.realtools.real_vpn_get(cp.REAL_VPN_F, SERIAL)
ck("dat cất proxy_khach vào real-vpn.json", saved_vpn and saved_vpn.get("proxy_khach") == cust_px, saved_vpn)

# 3e. Calling dat again with same settings while cbproxy alive -> does NOT push again
apply_calls.clear()
px_alive[0] = True
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "dat", "cc": "KR", "xoay": "phut", "phut": 15, "ngat": True})
jr = wait_job(j["job"])
ck("dat đổi nước khi cbproxy đang đúng → KHÔNG đẩy lại real_px_apply", jr.get("ok") and len(apply_calls) == 0, (jr, apply_calls))

# 3f. doi only calls /doi
apply_calls.clear()
fake_vpn.goi_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "doi"})
jr = wait_job(j["job"])
ck("doi chỉ gọi /doi và không đẩy lại cbproxy", jr.get("ok") and any(p == "/doi" for _, p, _ in fake_vpn.goi_calls) and len(apply_calls) == 0, (jr, fake_vpn.goi_calls))

# 3g. cai trả 200 ngay; máy còn giữ ngat=True của bản cũ → gỡ và đẩy lại cbproxy
_cu_v = dict(cp.realtools.real_vpn_get(cp.REAL_VPN_F, SERIAL), ngat=True)
cp.realtools.real_vpn_set(cp.REAL_VPN_F, SERIAL, _cu_v)
cp.realtools.real_px_store_set(cp.REAL_PROXY_F, SERIAL, dict(cp.realtools.real_px_store_get(cp.REAL_PROXY_F, SERIAL), ngat=True))
apply_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "cai", "xoay": "phien", "phut": 30, "ngat": False})
ck("cai trả 200 ngay, gỡ ngat của bản cũ và đẩy lại", st == 200 and j.get("xoay") == "phien" and len(apply_calls) == 1 and apply_calls[-1].get("ngat") is False
   and cp.realtools.real_vpn_get(cp.REAL_VPN_F, SERIAL).get("ngat") is False, (st, j, apply_calls))
apply_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "cai", "xoay": "phien", "phut": 30, "ngat": True})
ck("cai với ngat=True của app cũ → bỏ qua, không đẩy lại", st == 200 and j.get("ngat") is False and len(apply_calls) == 0, (st, j, apply_calls))

# 3h. act == "proxy" interaction while VPN is on
st, j = req("GET", f"/cpapi/{REAL_PID}/proxy")
ck("GET /proxy khi đang dùng VPN → set=False, vpn=True, không lộ host/user",
   st == 200 and j.get("set") is False and j.get("vpn") is True and j.get("host") == "" and j.get("user") == "", j)
st, j = req("POST", f"/cpapi/{REAL_PID}/proxy", body={"do": "off"})
ck("POST /proxy off khi đang dùng VPN → 400 đúng câu báo",
   st == 400 and "Thay đổi IP máy" in j.get("error", ""), (st, j))

# 3i. tat restores customer proxy
apply_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "tat"})
jr = wait_job(j["job"])
ck("tat khôi phục proxy_khach và xoá real-vpn.json",
   jr.get("ok") and cp.realtools.real_vpn_get(cp.REAL_VPN_F, SERIAL) is None
   and cp.realtools.real_px_store_get(cp.REAL_PROXY_F, SERIAL) == cust_px
   and len(apply_calls) == 1 and apply_calls[-1] == cust_px, (jr, apply_calls))

# 3j. proxy set when VPN is active turns off VPN first
st, j = req("POST", f"/cpapi/{REAL_PID}/vpn", body={"do": "dat", "cc": "JP", "xoay": "giu", "phut": 30, "ngat": False})
wait_job(j["job"])
fake_vpn.bo_calls.clear()
st, j = req("POST", f"/cpapi/{REAL_PID}/proxy", body={"do": "set", "url": "198.51.100.88:1080:u2:p2", "kind": "socks5"})
jr = wait_job(j["job"])
ck("POST /proxy set khi đang dùng VPN → tắt VPN trước rồi đặt proxy mới",
   jr.get("ok") and SERIAL in fake_vpn.bo_calls and cp.realtools.real_vpn_get(cp.REAL_VPN_F, SERIAL) is None, (jr, fake_vpn.bo_calls))

srv.shutdown()


# ---------------------------------------------------------------------------
# 4. Kiểm tra realphone/real_daemon.py: vòng canh + wipe
# ---------------------------------------------------------------------------
print("== 3) real_daemon.py ==", flush=True)
dm = load("real_daemon_vpn_test", "realphone/real_daemon.py")
dm.HOME = tmp_home
dm.REAL_PROXY_F = os.path.join(tmp_home, "logs", "real-proxy.json")
dm.REAL_VPN_F = os.path.join(tmp_home, "logs", "real-vpn.json")
dm.cbvpnctl = fake_vpn
fake_vpn.reset()

# Setup: SER_VPN has VPN saved, SER_PX has customer's own proxy saved
SER_VPN = "SER_VPN_01"
SER_PX = "SER_PX_02"
mk_v = fake_vpn.mk_moi()
px_v = dict(fake_vpn.px_cho(SER_VPN, mk_v, "192.0.2.5"), ngat=True)
px_c = {"kind": "socks5", "host": "198.51.100.99", "port": 1080, "user": "cu", "pass": "cp"}
rt.real_vpn_set(dm.REAL_VPN_F, SER_VPN, {"cc": "JP", "xoay": "giu", "phut": 30, "ngat": True, "mk": mk_v, "proxy_khach": None})
rt.real_px_store_set(dm.REAL_PROXY_F, SER_VPN, px_v)
rt.real_px_store_set(dm.REAL_PROXY_F, SER_PX, px_c)

# Patch realtools inside sys.modules so real_daemon's `import realtools as _rt` uses our mock
dm_applied = []
dm_lan = ["192.0.2.5"]
dm_alive = {SER_VPN: False, SER_PX: False}

import realtools as _real_rt
_orig_lan = _real_rt.lan_ip_cho
_orig_stt = _real_rt.real_px_state
_orig_app = _real_rt.real_px_apply

_real_rt.lan_ip_cho = lambda sh: dm_lan[0]
_real_rt.real_px_state = lambda sh: {"alive": dm_alive.get(sh("__sr__"), False), "mode": "proxy"}
_real_rt.real_px_apply = lambda sh, push, px, home, cfg=None: (dm_applied.append((sh("__sr__"), px)), (True, "ok", {}))[1]
dm.real_adb = lambda sr, *args, timeout=20: (0, sr if args == ("shell", "__sr__") else "", "")
dm._rl["vpn_re_t"] = {}
dm._rl["busy"] = {}

try:
    seen_devs = {SER_VPN: {"state": "device"}, SER_PX: {"state": "device"}}
    dm.real_vpn_watch_tick(seen=seen_devs, now=1000.0)
    ck("vòng canh gọi cbvpnctl.canh(can=True, lan_ip)", fake_vpn.canh_calls == [(True, "192.0.2.5")], fake_vpn.canh_calls)
    ck("vòng canh gọi POST /dat khi cbvpn chưa có máy (bản lưu cũ ngat=True → gửi false)",
       any(p == "/dat" and b["may"] == SER_VPN and b.get("ngat") is False for _, p, b in fake_vpn.goi_calls), fake_vpn.goi_calls)
    ck("vòng canh bật lại cả máy VPN lẫn máy proxy riêng sau khởi động lại",
       {s for s, _ in dm_applied} == {SER_VPN, SER_PX}, dm_applied)

    # Rate limit: calling again 60s later (< 180s) should NOT re-apply
    dm_applied.clear()
    dm.real_vpn_watch_tick(seen=seen_devs, now=1060.0)
    ck("vòng canh giãn ≥ 3 phút / máy / lần", len(dm_applied) == 0, dm_applied)

    # LAN IP changed after 200s -> updates saved px and re-applies even if alive
    dm_alive[SER_VPN] = True
    dm_alive[SER_PX] = True
    dm_lan[0] = "192.0.2.9"
    dm_applied.clear()
    dm.real_vpn_watch_tick(seen=seen_devs, now=1200.0)
    ck("vòng canh đổi IP LAN → ghi lại px + áp lại cho máy VPN",
       len(dm_applied) == 1 and dm_applied[0][0] == SER_VPN and dm_applied[0][1]["host"] == "192.0.2.9"
       and _real_rt.real_px_store_get(dm.REAL_PROXY_F, SER_VPN)["host"] == "192.0.2.9", dm_applied)

    # real_vpn_watch_tick khi cbvpnctl chưa có mã ghim → không làm gì, không ghi log
    import io as _io
    rt.real_vpn_set(dm.REAL_VPN_F, SER_VPN, {"cc": "JP", "xoay": "giu", "phut": 30, "ngat": True, "mk": mk_v, "proxy_khach": None})
    dm._rl["vpn_re_t"] = {}
    dm_applied.clear()
    fake_vpn.canh_calls.clear()
    fake_vpn.goi_calls.clear()
    unpinned_vpn = types.SimpleNamespace(
        CBVPN_FILE=("cbvpn.exe", ""),
        CBTOR_FILE=("cbtor.zip", ""),
        da_phat_hanh=lambda: False,
        canh=lambda *a, **kw: fake_vpn.canh_calls.append(a),
        goi=lambda *a, **kw: (fake_vpn.goi_calls.append(a), {"ok": False})[1],
        px_cho=fake_vpn.px_cho,
    )
    dm.cbvpnctl = unpinned_vpn
    buf_log = _io.StringIO()
    _old_out = sys.stdout
    sys.stdout = buf_log
    try:
        dm.real_vpn_watch_tick(seen={SER_VPN: {"state": "device"}}, now=2000.0)
    finally:
        sys.stdout = _old_out
        dm.cbvpnctl = fake_vpn
    ck("vòng canh khi cbvpnctl chưa có mã ghim → không gọi canh/goi/apply và không ghi log",
       len(fake_vpn.canh_calls) == 0 and len(fake_vpn.goi_calls) == 0 and len(dm_applied) == 0 and buf_log.getvalue() == "",
       (fake_vpn.canh_calls, fake_vpn.goi_calls, dm_applied, buf_log.getvalue()))

    # real_do_wipe clears real-vpn.json, real-proxy.json, and calls cbvpnctl.bo (even when offline)
    fake_vpn.bo_calls.clear()
    dm.real_list = lambda fresh=False: {}
    dm._rbase_set = lambda *a, **kw: None
    dm._real_set = lambda *a, **kw: None
    dm.real_do_wipe({"id": "dev-1", "serial": SER_VPN, "label": "Test", "phone_id": None})
    ck("real_do_wipe xoá sạch real-vpn.json, real-proxy.json và gọi cbvpnctl.bo",
       _real_rt.real_vpn_get(dm.REAL_VPN_F, SER_VPN) is None
       and _real_rt.real_px_store_get(dm.REAL_PROXY_F, SER_VPN) is None
       and SER_VPN in fake_vpn.bo_calls, fake_vpn.bo_calls)
finally:
    _real_rt.lan_ip_cho = _orig_lan
    _real_rt.real_px_state = _orig_stt
    _real_rt.real_px_apply = _orig_app


# ---------------------------------------------------------------------------
# 5. Kiểm tra realphone/real_stream.py: mo() chỉ gọi khi phiên mới
# ---------------------------------------------------------------------------
print("== 4) real_stream.py ==", flush=True)
st_mod = load("real_stream_vpn_test", "realphone/real_stream.py")
st_mod.cbvpnctl = fake_vpn
fake_vpn.mo_calls.clear()
st_mod._VPN_SEEN.clear()
st_mod._SEEN_REAL.clear()

ph_real = {"real": True, "real_serial": "SER_STREAM_1"}
# Preview -> must NOT call mo()
ck("ô xem trước (is_preview=True) không gọi mo()",
   st_mod._vpn_mo_if_new(ph_real, "SER_STREAM_1", True, False, now=1000.0) is False)
# First real open -> calls mo()
ck("phiên mới lần đầu gọi mo()",
   st_mod._vpn_mo_if_new(ph_real, "SER_STREAM_1", False, False, now=1000.0) is True)
time.sleep(0.1)
ck("cbvpnctl.mo đã nhận đúng serial", fake_vpn.mo_calls == ["SER_STREAM_1"], fake_vpn.mo_calls)
# Reopen within 30s -> must NOT call mo()
ck("mở lại trong < 60 giây không gọi mo()",
   st_mod._vpn_mo_if_new(ph_real, "SER_STREAM_1", False, False, now=1030.0) is False)
# Active old session -> must NOT call mo() even after 100s
ck("đang có phiên hoạt động (had_active_old=True) không gọi mo()",
   st_mod._vpn_mo_if_new(ph_real, "SER_STREAM_1", False, True, now=1200.0) is False)
# Reopen after >= 60s -> calls mo()
ck("mở lại sau ≥ 60 giây không ai xem → gọi mo()",
   st_mod._vpn_mo_if_new(ph_real, "SER_STREAM_1", False, False, now=1300.0) is True)
time.sleep(0.1)
ck("cbvpnctl.mo được gọi đúng 2 lần", len(fake_vpn.mo_calls) == 2, fake_vpn.mo_calls)

# 02/01r6 — đi qua đúng Session.run() thật (dừng ngay sau đoạn mở phiên): trước đây mark_seen chạy trước nên « Mỗi lần mở máy » không bao giờ đổi IP
import asyncio
import tempfile


def mo_phien(lop, sr, cu=None):
    """Chạy phần đầu của run() như lúc khách mở máy; trả về True nếu có báo cbvpnctl.mo."""
    class _Dung(Exception):
        pass

    def _dung(*a, **k):
        raise _Dung()
    ss = lop.__new__(lop)
    ss.pid = "rd_" + sr; ss.phone = {"real": True, "real_serial": sr, "port": 0}; ss.serial = sr; ss.is_preview = False
    ss.closed = False; ss.t_hello = time.time(); ss.link = types.SimpleNamespace(kind="ws", send_nowait=lambda *a: None)
    ss.os = "win"; ss.hello = {}; ss.me = {"uid": "u" * 8}; ss.name = sr
    st_mod.SESSIONS.pop(ss.pid, None)
    if cu is not None:
        st_mod.SESSIONS[ss.pid] = cu
    n0 = len(fake_vpn.mo_calls); giu = st_mod.route_note; st_mod.route_note = _dung
    try:
        asyncio.run(ss.run())
    except _Dung:
        pass
    finally:
        st_mod.route_note = giu; st_mod.SESSIONS.pop(ss.pid, None)
    time.sleep(0.1)
    return len(fake_vpn.mo_calls) > n0


_lop = [c for c in vars(st_mod).values() if isinstance(c, type) and "run" in vars(c) and "_awake_keep" in vars(c)][0]
_tm = tempfile.mkdtemp(prefix="cbvpn_xem_"); _vf0, _st0 = st_mod.VIEW_F, st_mod.SELFTEST
st_mod.VIEW_F = os.path.join(_tm, "viewers.json"); st_mod.SELFTEST = False
try:
    st_mod._VPN_SEEN.clear(); st_mod._SEEN_REAL.clear()
    ck("run() thật: mở máy lần đầu → có báo cbvpn", mo_phien(_lop, "SER_RUN") is True, fake_vpn.mo_calls)
    ck("run() thật: mở lại ngay → không báo", mo_phien(_lop, "SER_RUN") is False, fake_vpn.mo_calls)
    st_mod._VPN_SEEN["SER_RUN"] = st_mod._SEEN_REAL["SER_RUN"] = time.time() - 75
    ck("run() thật: 75 giây không ai xem rồi mở lại → có báo (lỗi cũ: không bao giờ báo)", mo_phien(_lop, "SER_RUN") is True, fake_vpn.mo_calls)
    st_mod.write_seen(); st_mod._VPN_SEEN.clear(); st_mod._SEEN_REAL.clear()          # dịch vụ phát hình bật lại: bộ nhớ trống, chỉ còn file

    async def _mot_vong():
        giu = asyncio.sleep

        async def _ngu(_s):
            raise asyncio.CancelledError()
        st_mod.asyncio.sleep = _ngu
        try:
            await st_mod.seen_loop()
        except asyncio.CancelledError:
            pass
        finally:
            st_mod.asyncio.sleep = giu
    asyncio.run(_mot_vong())
    ck("dịch vụ vừa bật lại, khách tự nối lại → KHÔNG tính là lần mở mới", mo_phien(_lop, "SER_RUN") is False, (fake_vpn.mo_calls, dict(st_mod._SEEN_REAL)))
finally:
    st_mod.VIEW_F, st_mod.SELFTEST = _vf0, _st0


# ---------------------------------------------------------------------------
# 6. Kiểm tra realphone/sua-may-that.py
# ---------------------------------------------------------------------------
print("== 5) sua-may-that.py ==", flush=True)
smt_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
ck('sua-may-that.py có ("windows/cbvpnctl.py", "cbvpnctl.py", \'VPN_CTL = "02/01r8"\', None) trong FILES',
   '("windows/cbvpnctl.py", "cbvpnctl.py", \'VPN_CTL = "02/01r8"\', None)' in smt_src)
ck('sua-may-that.py có "cbvpnctl.py": "cpapi.py" trong NEW_WITH',
   '"cbvpnctl.py": "cpapi.py"' in smt_src)

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} ĐẠT", flush=True)
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""21/12r7 · #45 + #46 (chỉ máy thật, KHÔNG đụng Cloud Phone):
   1. realphone/vnrelay.py: nối thẳng LAN tới trạm nhà cùng modem (same=True, stat.lan RFC1918, stat.t < 900s,
      TCP frps + HTTPS /cb-ok ĐÚNG chứng chỉ tên miền); RELAY_WSS/DIRECT/UDP giữ tên miền / IP công khai;
      chứng chỉ LAN sai -> không ghi toml; giữ LAN không khởi động lại frpc mỗi lượt; IP LAN đổi -> ghi lại toml;
      --probe-home in 'qua LAN ✓/✗' + seen.ok.
   2. windows/realphone.py + realphone/real_block.py: nhận app nhà máy bị CH Play cập nhật sang base.apk
      theo firstInstallTime 2008/2009 (giữ app khách 2026, SAI 2022, đọc lỗi không ẩn, chịu \\r, nhớ kết quả,
      1 lệnh dumpsys gộp); real_block.keep_and_reenable_apps không bật lại app nhà máy đã ẩn.
   3. Bảo trì riêng Máy thật (settings.data.real_maint / real_maint_msg / real_maint_off_at):
      real_daemon.maint_state + real_expiry (không thu hồi máy hết hạn khi bảo trì, tính grace sau real_maint_off_at),
      real_api.maint / maint_text, real_stream.maint (khách bị chặn, admin không, đọc lỗi giữ giá trị cũ).
   4. windows/realtools.py real_selftest_run(deep=True) thêm net / apps_clean / home (mặc định deep=False giữ 22 mục).
   5. VER '21/12r7', cb-gen 2026122107, realphone/sua-may-that.py trỏ realphone/vnrelay.py, cô lập Cloud Phone.

   Chỉ dùng IP TEST-NET (203.0.113.x / 198.51.100.x) và LAN giả (192.168.1.x). Không gọi adb / máy chủ thật."""
import ast
import contextlib
import datetime
import importlib.util
import io
import json
import os
import re
import shutil
import ssl
import sys
import tempfile
import time as _tm
import types
import urllib.request

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


def load_mod(name, rel_path, env_patch=None):
    p = os.path.join(ROOT, rel_path)
    old = {}
    if env_patch:
        for k, v in env_patch.items():
            old[k] = os.environ.get(k)
            os.environ[k] = v
    try:
        spec = importlib.util.spec_from_file_location(name, p)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m
    finally:
        if env_patch:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


def quiet_run(fn, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = fn(*a, **k)
    return res, buf.getvalue()


# ============================================================================
# 1. realphone/vnrelay.py — Nối thẳng LAN tới trạm nhà cùng modem (#46)
# ============================================================================
print("1. realphone/vnrelay.py — nối thẳng LAN tới trạm nhà")

PUB_H1 = "198.51.100.46"
LAN_H1 = "192.168.1.50"
LAN_H1_NEW = "192.168.1.88"
HOST_H1 = "h1.example.net"
TOK_H1 = "TestHomeTok_2112r7_Secret"
NOW_T = 1797800000


class FakeHomeWorld:
    def __init__(self, same=True, pub_up=False, lan_tcp=True, lan_https=True, stat_lan=LAN_H1, stat_age=60):
        self.td = tempfile.mkdtemp(prefix="vnr_2112r7_")
        self.m = load_mod("real_vnrelay_t", "realphone/vnrelay.py", {"CB_HOME": self.td})
        m = self.m
        m.WIN = True
        m.ONLY_CHECK = False
        m.PROBE_HOME = False
        self.now = [NOW_T]
        self.same = same
        self.pub_up = pub_up
        self.lan_tcp = lan_tcp
        self.lan_https = lan_https
        self.running = False
        self.task = False
        self.starts = 0
        self.stops = 0
        self.probe_calls = []
        self.rtt_calls = []
        self.speed_calls = []
        self.https_calls = []
        self.rows = [{
            "id": 2, "enabled": True, "kind": "home", "prio": 10, "nodes": None,
            "host": HOST_H1, "wss_path": "/v2/stream",
            "addr": PUB_H1, "direct_host": PUB_H1, "port": 7000,
            "ws_base": 18000, "tls_base": 19000, "https_port": None,
            "token": TOK_H1, "frp_ver": "0.72.0", "frp_sha": "a" * 64,
            "stat": {"lan": stat_lan, "t": self.now[0] - stat_age, "turn": True, "upnp": {"ok": True}},
        }]
        with open(m.CONF_F, "w", encoding="utf-8") as f:
            f.write(
                "NODE_ID=win93\n"
                "SUPABASE_URL=https://db.example.invalid\n"
                "SUPABASE_SERVICE_KEY=test-svc-key\n"
                "STREAM_WS_PORT=8020\n"
                "STREAM_PORT=8189\n"
            )
        m.time = types.SimpleNamespace(
            time=lambda: float(self.now[0]),
            sleep=lambda s: None,
            perf_counter=_tm.perf_counter,
            monotonic=_tm.monotonic,
            gmtime=_tm.gmtime,
            strftime=_tm.strftime,
        )
        m.is_admin = lambda: True
        m.frpc_ver = lambda: "0.72.0"
        m.task_exists = lambda: self.task
        m.task_create = self._task_create
        m.frpc_running = lambda: self.running
        m.frpc_start = self._start
        m.frpc_stop = self._stop
        m.sb = self._sb
        m.my_pub_ip = lambda *a, **k: (PUB_H1 if self.same is True else "203.0.113.99" if self.same is False else None)
        m.tcp_rtt = self._tcp_rtt
        m.https_ok = self._https_ok
        m.probe = self._probe
        m.loop_speed = self._loop_speed
        m.stun_probe = lambda h, *a, **k: (5.0 if h in (LAN_H1, LAN_H1_NEW) and self.lan_tcp else None)
        m.udp_fwd = lambda *a, **k: "unknown"

    def _task_create(self):
        self.task = True
        return True

    def _start(self):
        self.starts += 1
        self.running = True

    def _stop(self):
        self.stops += 1
        self.running = False

    def _sb(self, c, method, q, body=None, prefer=None):
        if q.startswith("cloud_relay"):
            return 200, [dict(r, stat=dict(r["stat"]) if isinstance(r.get("stat"), dict) else r.get("stat")) for r in self.rows]
        if q.startswith("cloud_nodes"):
            return 200, []
        return 200, []

    def _tcp_rtt(self, addr, port, tries=3, t=4, conn=None):
        self.rtt_calls.append((str(addr), int(port)))
        a = str(addr)
        if a == PUB_H1:
            return 8.0 if self.pub_up else None
        if a in (LAN_H1, LAN_H1_NEW):
            return 1.2 if self.lan_tcp else None
        return None

    def _https_ok(self, addr, host, port=443, t=6, conn=None, ctx=None):
        self.https_calls.append((str(addr), str(host), int(port)))
        a = str(addr)
        if a == PUB_H1:
            return bool(self.pub_up)
        if a in (LAN_H1, LAN_H1_NEW):
            return bool(self.lan_https and host == HOST_H1)
        return False

    def _probe(self, host, n, path="/v2/stream", t=8, via_addr=None, **kw):
        self.probe_calls.append((host, n, path, via_addr))
        if not self.running:
            return False
        if via_addr in (LAN_H1, LAN_H1_NEW):
            return bool(self.lan_tcp and self.lan_https)
        return bool(self.pub_up)

    def _loop_speed(self, host, n, tok, kb=2048, t=20, opener=None, via_addr=None, **kw):
        self.speed_calls.append((host, n, via_addr))
        if via_addr in (LAN_H1, LAN_H1_NEW):
            return 120.5
        return 50.0 if self.pub_up else None

    def cleanup(self):
        shutil.rmtree(self.td, ignore_errors=True)


w0 = FakeHomeWorld()
try:
    VN = w0.m
    ck("1a. lan_ipv4 nhận RFC1918 và chặn IP công khai / loopback / link-local / CGNAT / rác",
       VN.lan_ipv4("192.168.1.50") and VN.lan_ipv4("10.0.0.2") and VN.lan_ipv4("172.16.5.9")
       and not VN.lan_ipv4(PUB_H1) and not VN.lan_ipv4("127.0.0.1") and not VN.lan_ipv4("169.254.1.2")
       and not VN.lan_ipv4("100.64.0.1") and not VN.lan_ipv4("") and not VN.lan_ipv4("192.168.1.50:7000"))

    r_base = dict(w0.rows[0])
    ck("1b. home_lan_ip: nhận stat.lan khi kind=home & stat.t < 900s; từ chối cũ ≥ 900s / kind=vps / IP công khai",
       VN.home_lan_ip(r_base, NOW_T) == LAN_H1
       and VN.home_lan_ip(dict(r_base, stat={"lan": LAN_H1, "t": NOW_T - 900}), NOW_T) == ""
       and VN.home_lan_ip(dict(r_base, kind="vps"), NOW_T) == ""
       and VN.home_lan_ip(dict(r_base, stat={"lan": PUB_H1, "t": NOW_T - 10}), NOW_T) == "")

    rev_orig = VN.rrev(r_base)
    res1, out1 = quiet_run(VN.step)
    toml1 = VN.toml_read(open(VN.TOML, encoding="utf-8").read()) if os.path.isfile(VN.TOML) else {}
    conf1 = VN.conf()
    ck("1c. same=True + công khai hỏng + LAN TCP/HTTPS đạt → frpc.toml dùng IP LAN, st=on, rrev giữ nguyên",
       res1.get("st") == "on" and toml1.get("addr") == LAN_H1 and res1.get("rev") == rev_orig
       and res1.get("rtt") == 1.2 and res1.get("mbps") == 120.5, (res1, toml1))
    ck("1d. RELAY_WSS / RELAY_DIRECT / RELAY_UDP gửi khách TUYỆT ĐỐI không chứa IP LAN",
       conf1.get("RELAY_WSS") == f"wss://{HOST_H1}/n93/v2/stream"
       and conf1.get("RELAY_DIRECT") == f"{PUB_H1}:19093"
       and conf1.get("RELAY_UDP") == f"{PUB_H1}:19093"
       and all(LAN_H1 not in (conf1.get(k) or "") for k in ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP")),
       {k: conf1.get(k) for k in ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP")})
    ck("1e. probe & net_measure/loop_speed đi qua LAN + seen.ok=True",
       any(x[3] == LAN_H1 for x in w0.probe_calls)
       and any(x[2] == LAN_H1 for x in w0.speed_calls)
       and (res1.get("seen") or {}).get("2", {}).get("ok") is True,
       (w0.probe_calls, w0.speed_calls, res1.get("seen")))

    # Lượt 2: đang đi LAN mà LAN còn sống → giữ nguyên, KHÔNG khởi động lại frpc
    w0.now[0] += 120
    starts_before, stops_before = w0.starts, w0.stops
    res2, _ = quiet_run(VN.step)
    ck("1f. Đang đi LAN mà LAN còn sống → giữ nguyên, không bật lại frpc mỗi lượt",
       res2.get("st") == "on" and w0.starts == starts_before and w0.stops == stops_before,
       (res2, w0.starts, starts_before))

    # Lượt 3: IP LAN của trạm đổi → tự ghi lại frpc.toml
    w0.now[0] += 120
    w0.rows[0]["stat"]["lan"] = LAN_H1_NEW
    w0.rows[0]["stat"]["t"] = w0.now[0] - 10
    res3, _ = quiet_run(VN.step)
    toml3 = VN.toml_read(open(VN.TOML, encoding="utf-8").read())
    ck("1g. IP LAN trạm đổi → tự ghi lại frpc.toml sang IP LAN mới và khởi động lại frpc",
       res3.get("st") == "on" and toml3.get("addr") == LAN_H1_NEW and w0.starts == starts_before + 1,
       (res3, toml3, w0.starts))
finally:
    w0.cleanup()

# 1h. Chứng chỉ LAN sai → KHÔNG ghi frpc.toml, báo lỗi rõ
w_badcert = FakeHomeWorld(same=True, pub_up=False, lan_tcp=True, lan_https=False)
try:
    res_bc, out_bc = quiet_run(w_badcert.m.step)
    ck("1h. Chứng chỉ LAN sai → KHÔNG ghi frpc.toml, không bật frpc, báo rõ cùng IP không thấy trong LAN",
       res_bc.get("st") == "err" and not os.path.isfile(w_badcert.m.TOML) and w_badcert.starts == 0
       and "cùng IP với trạm nhưng không thấy trạm trong LAN" in (res_bc.get("msg") or ""),
       (res_bc, os.path.isfile(w_badcert.m.TOML), w_badcert.starts))
finally:
    w_badcert.cleanup()

# 1i. stat.t quá cũ (>= 900s) → không dùng LAN, không ghi toml
w_stale = FakeHomeWorld(same=True, pub_up=False, lan_tcp=True, lan_https=True, stat_age=950)
try:
    res_st, _ = quiet_run(w_stale.m.step)
    ck("1i. stat.t cũ ≥ 900s → không dùng LAN, không ghi frpc.toml",
       res_st.get("st") == "err" and not os.path.isfile(w_stale.m.TOML)
       and not any(a == LAN_H1 for a, _ in w_stale.rtt_calls),
       (res_st, w_stale.rtt_calls))
finally:
    w_stale.cleanup()

# 1j. same=False → tuyệt đối không thử LAN dù stat.lan mới
w_diff = FakeHomeWorld(same=False, pub_up=False, lan_tcp=True, lan_https=True, stat_age=10)
try:
    res_df, _ = quiet_run(w_diff.m.step)
    ck("1j. same=False → không thử IP LAN dù stat.lan mới",
       not any(a == LAN_H1 for a, _ in w_diff.rtt_calls)
       and (not os.path.isfile(w_diff.m.TOML) or w_diff.m.toml_read(open(w_diff.m.TOML, encoding="utf-8").read()).get("addr") != LAN_H1),
       (res_df, w_diff.rtt_calls))
finally:
    w_diff.cleanup()

# 1k. --probe-home: qua LAN ✓ và qua LAN ✗ + kiểm tra real probe(via_addr=...) gửi đúng SNI/Host + TCP LAN
w_ph = FakeHomeWorld(same=True, pub_up=False, lan_tcp=True, lan_https=True)
try:
    _, ph_out = quiet_run(w_ph.m.probe_home)
    cb_line = [ln for ln in ph_out.splitlines() if ln.startswith("CBPROBE ")][-1]
    cb_j = json.loads(cb_line.split(" ", 1)[1])
    st_ph = w_ph.m.state_read()
    ck("1k. --probe-home khi LAN đạt: in 'qua LAN ✓', CBPROBE.lan=True, seen.ok=True, không lộ IP",
       "qua LAN ✓" in ph_out and cb_j.get("2", {}).get("lan") is True
       and (st_ph.get("seen") or {}).get("2", {}).get("ok") is True
       and LAN_H1 not in cb_line and PUB_H1 not in cb_line,
       (ph_out, cb_j, st_ph))

    w_ph.lan_https = False
    _, ph_out2 = quiet_run(w_ph.m.probe_home)
    cb_line2 = [ln for ln in ph_out2.splitlines() if ln.startswith("CBPROBE ")][-1]
    cb_j2 = json.loads(cb_line2.split(" ", 1)[1])
    ck("1l. --probe-home khi LAN sai chứng chỉ: in 'qua LAN ✗', CBPROBE.lan=False, seen.ok=False",
       "qua LAN ✗" in ph_out2 and cb_j2.get("2", {}).get("lan") is False
       and (w_ph.m.state_read().get("seen") or {}).get("2", {}).get("ok") is False,
       (ph_out2, cb_j2))
finally:
    w_ph.cleanup()

# 1m. Kiểm hàm probe() thật với via_addr + socket/ctx giả lập (đảm bảo TCP tới IP LAN, SNI = tên miền, Host = tên miền)
VN_REAL = load_mod("real_vnrelay_real_t", "realphone/vnrelay.py")
tls_seen = {}


class FakeSock:
    def __init__(self, resp):
        self.resp = resp
        self.sent = b""
        self.closed = False

    def sendall(self, data):
        self.sent += data

    def send(self, data):
        self.sent += data
        return len(data)

    def makefile(self, mode, *a, **k):
        return io.BytesIO(self.resp)

    def settimeout(self, t):
        pass

    def close(self):
        self.closed = True


class FakeCtx:
    def __init__(self, resp, fail_cert=False):
        self.resp = resp
        self.fail_cert = fail_cert

    def wrap_socket(self, raw, server_hostname=None):
        tls_seen["sni"] = server_hostname
        if self.fail_cert:
            raise ssl.SSLCertVerificationError("hostname mismatch")
        fs = FakeSock(self.resp)
        tls_seen["sock"] = fs
        return fs


def fake_conn(addr_port, timeout=8):
    tls_seen["tcp"] = addr_port
    return FakeSock(b"")


ok_real_p = VN_REAL.probe(
    f"{HOST_H1}:8443", 93, "/v2/stream", via_addr=LAN_H1, conn=fake_conn,
    ctx=FakeCtx(b"HTTP/1.1 200 OK\r\nContent-Length: 17\r\n\r\nBlueRoblox stream"),
)
bad_real_p = VN_REAL.probe(
    f"{HOST_H1}:8443", 93, "/v2/stream", via_addr=LAN_H1, conn=fake_conn,
    ctx=FakeCtx(b"", fail_cert=True),
)
ck("1m. probe(via_addr=LAN) thật: TCP nối IP LAN:8443, SNI = tên miền trần, Host đúng, sai chứng chỉ → False",
   ok_real_p is True and bad_real_p is False
   and tls_seen.get("tcp") == (LAN_H1, 8443)
   and tls_seen.get("sni") == HOST_H1
   and (f"Host: {HOST_H1}:8443\r\n").encode() in tls_seen["sock"].sent,
   tls_seen)


# ============================================================================
# 2. windows/realphone.py + realphone/real_block.py — App nhà máy base.apk (#45a)
# ============================================================================
print("2. windows/realphone.py + realphone/real_block.py — ẩn app nhà máy base.apk")
import realphone as rp
import real_block as rb

ck("2a. is_factory_first_install: 2008/2009 → True; 2022 (SAI) & 2026 (khách) & lỗi → False (chịu \\r)",
   rp.is_factory_first_install("  firstInstallTime=2008-12-31 22:00:00\r\n") is True
   and rp.is_factory_first_install("  firstInstallTime=2009-01-01 07:00:00\r") is True
   and rp.is_factory_first_install("  firstInstallTime=2022-07-21 10:11:12\r\n") is False
   and rp.is_factory_first_install("  firstInstallTime=2026-12-20 08:00:00\r\n") is False
   and rp.is_factory_first_install("") is False
   and rp.is_factory_first_install(None) is False
   and rp.is_factory_first_install("Error: closed") is False)

multi_dump = (
    "Packages:\r\n"
    "  Package [com.customer.game] (1111):\r\n"
    "    firstInstallTime=2026-12-20 09:00:00\r\n"
    "  Package [com.sec.android.app.voicenote] (2222):\r\n"
    "    firstInstallTime=2008-12-31 22:00:00\r\n"
    "  Package [com.aefyr.sai] (3333):\r\n"
    "    firstInstallTime=2022-07-21 15:00:00\r\n"
    "Hidden system packages:\r\n"
    "  Package [com.customer.game] (9999):\r\n"
    "    firstInstallTime=2008-12-31 22:00:00\r\n"
)
ck("2b. Lấy đúng khối Package [<gói>], bỏ qua Hidden system packages",
   rp.is_factory_first_install(multi_dump, "com.sec.android.app.voicenote") is True
   and rp.is_factory_first_install(multi_dump, "com.customer.game") is False
   and rp.is_factory_first_install(multi_dump, "com.aefyr.sai") is False
   and rp.is_factory_first_install(multi_dump, "com.missing.app") is False)


class FakeBoard2112:
    def __init__(self, dumpsys_ok=True):
        self.dumpsys_ok = dumpsys_ok
        self.dumpsys_calls = 0
        self.cmds = []
        self.off = set()
        self.ic = set()
        self.launch = [
            "com.android.vending/.AssetBrowserActivity",
            "com.android.chrome/com.google.android.apps.chrome.Main",
            "vn.cloudblue.launcher/.Home",
            "com.sec.android.app.voicenote/.main.VNMainActivity",
            "com.google.android.apps.photos/.home.HomeActivity",
            "com.aefyr.sai/.ui.activities.MainActivity",
            "com.customer.game/.MainActivity",
            "com.unreadable.app/.MainActivity",
        ]
        self.third_f = "\r\n".join([
            "package:/data/app/com.sec.android.app.voicenote-AbCd==/base.apk=com.sec.android.app.voicenote",
            "package:/data/app/~~xyz==/com.google.android.apps.photos-EfGh==/base.apk=com.google.android.apps.photos",
            "package:/data/app/com.aefyr.sai-1/base.apk=com.aefyr.sai",
            "package:/data/app/com.customer.game-Zz==/base.apk=com.customer.game",
            "package:/data/app/com.unreadable.app-Qq==/base.apk=com.unreadable.app",
            "package:/data/app/vn.cloudblue.launcher-1/base.apk=vn.cloudblue.launcher",
        ]) + "\r\n"
        self.third = [
            "com.sec.android.app.voicenote",
            "com.google.android.apps.photos",
            "com.aefyr.sai",
            "com.customer.game",
            "com.unreadable.app",
            "vn.cloudblue.launcher",
        ]
        self.dump_out = (
            "  Package [com.sec.android.app.voicenote] (a1):\r\n"
            "    firstInstallTime=2008-12-31 22:00:00\r\n"
            "  Package [com.google.android.apps.photos] (a2):\r\n"
            "    firstInstallTime=2009-01-01 07:00:00\r\n"
            "  Package [com.aefyr.sai] (a3):\r\n"
            "    firstInstallTime=2022-07-21 11:00:00\r\n"
            "  Package [com.customer.game] (a4):\r\n"
            "    firstInstallTime=2026-12-20 12:00:00\r\n"
        )

    def visible(self):
        return [c for c in self.launch if c.split("/")[0] not in self.off and c not in self.ic]

    def __call__(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if cmd == "su -c id":
            return 0, "uid=0(root)\r\n"
        if cmd.startswith("cmd package query-activities"):
            return 0, "\r\n".join("  " + x for x in self.visible()) + "\r\n"
        if cmd.startswith("pm list packages -3 -f"):
            return 0, self.third_f
        if cmd.startswith("pm list packages -3"):
            return 0, "\r\n".join("package:" + p for p in self.third) + "\r\n"
        if cmd.startswith("pm list packages -d"):
            return 0, "\r\n".join("package:" + p for p in sorted(self.off)) + "\r\n"
        if cmd == "pm list packages":
            all_p = sorted(set(self.third) | {"com.android.vending", "com.android.chrome"})
            return 0, "\r\n".join("package:" + p for p in all_p) + "\r\n"
        if "dumpsys package" in cmd:
            self.dumpsys_calls += 1
            return (0, self.dump_out) if self.dumpsys_ok else (1, "error: device offline\r\n")
        m = re.match(r"pm disable-user --user 0 (\S+)$", cmd)
        if m:
            self.off.add(m.group(1))
            return 0, "new state: disabled-user\r\n"
        m = re.match(r"su -c 'pm disable (\S+)'$", cmd)
        if m:
            self.ic.add(m.group(1).replace("\\$", "$"))
            return 0, "Component new state: disabled\r\n"
        m = re.match(r"pm enable (?:--user 0 )?(\S+)", cmd)
        if m:
            self.off.discard(m.group(1))
            return 0, "new state: enabled\r\n"
        return 0, ""


rp._FACTORY_CACHE.clear()
bo = FakeBoard2112(dumpsys_ok=True)
dv = rp.Dev(bo, model="SM-G965N", log=lambda *a: None, serial="SER_TEST_01")
h_res = dv.hide_extra_apps()
ck("2c. voicenote (2008) & photos (2009) bị ẩn bằng pm disable-user; game khách (2026) + SAI (2022) + không đọc được ĐƯỢC GIỮ",
   {"com.sec.android.app.voicenote", "com.google.android.apps.photos"} == set(h_res["disabled"])
   and "com.customer.game" not in bo.off
   and "com.aefyr.sai" not in bo.off
   and "com.unreadable.app" not in bo.off
   and not any("uninstall" in c for c in bo.cmds),
   (h_res, bo.off))

# Nhớ kết quả theo máy: chỉ gọi 1 lệnh dumpsys khi chạy extra_visible_apps + hide_icons (chỉ com.unreadable.app chưa có cache)
bo2 = FakeBoard2112(dumpsys_ok=True)
bo2.third.remove("com.unreadable.app")
bo2.third_f = "\r\n".join(l for l in bo2.third_f.splitlines() if "com.unreadable.app" not in l)
bo2.launch = [l for l in bo2.launch if "com.unreadable.app" not in l]
rp._FACTORY_CACHE.clear()
dv2 = rp.Dev(bo2, model="SM-G965N", log=lambda *a: None, serial="SER_TEST_02")
dv2.hide_extra_apps()
dv2.extra_visible_apps()
ck("2d. Gộp nhiều gói vào 1 lệnh dumpsys + nhớ kết quả theo máy (chạy lại không gọi dumpsys thêm)",
   bo2.dumpsys_calls == 1, bo2.dumpsys_calls)

# Đọc dumpsys lỗi → không ẩn app base.apk nào
rp._FACTORY_CACHE.clear()
bo_err = FakeBoard2112(dumpsys_ok=False)
dv_err = rp.Dev(bo_err, model="SM-G965N", log=lambda *a: None, serial="SER_TEST_03")
h_err = dv_err.hide_extra_apps()
ck("2e. Đọc dumpsys lỗi → coi là app khách, KHÔNG ẩn voicenote / game nào",
   h_err["disabled"] == [] and not bo_err.off, (h_err, bo_err.off))

# real_block.keep_and_reenable_apps: không bật lại voicenote (2008), nhưng bật lại game khách (2026) bị tắt nhầm
rp._FACTORY_CACHE.clear()
bo.off.add("com.customer.game")
rb_res = rb.keep_and_reenable_apps(
    bo, serial="SER_TEST_04", baseline_obj={"user_pkgs": []}, state_path="", cfg={"on": False}, enable_disabled=True
)
ck("2f. real_block.keep_and_reenable_apps: chỉ bật lại game khách 2026, GIỮ ẨN voicenote 2008 & photos 2009",
   rb_res["enabled"] == ["com.customer.game"]
   and "com.sec.android.app.voicenote" in bo.off
   and "com.google.android.apps.photos" in bo.off,
   (rb_res["enabled"], bo.off))


# ============================================================================
# 3. Bảo trì riêng Máy thật (real_daemon, real_api, real_stream)
# ============================================================================
print("3. Bảo trì riêng Máy thật (real_daemon / real_api / real_stream)")

# 3a. real_daemon.maint_state + real_expiry
rd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
seg_m = rd_src[rd_src.index("# ---------------- Bảo trì ----------------"):rd_src.index("# ---------------- Báo cáo tài nguyên")]
seg_re = rd_src[rd_src.index("def real_expiry(row):"):rd_src.index("# ---------- 05/12 · 📱 VÒNG ĐỜI MÁY THẬT")]
tz_utc = datetime.timezone.utc
t_now_dt = datetime.datetime(2026, 12, 21, 10, 0, 0, tzinfo=tz_utc)
sb_state = {"pr": {"maintenance": False, "maint_off_at": None}, "site": {"real_maint": True, "real_maint_msg": "Nâng cấp box"}, "err": False}
fin_calls, patch_calls = [], []


def fake_sb_rd(method, path, body=None, extra=None):
    if sb_state["err"]:
        raise OSError("net down")
    if path.startswith("cloudphone_pricing"):
        return [dict(sb_state["pr"])]
    if path.startswith("settings"):
        return [{"data": dict(sb_state["site"])}]
    return []


def parse_dt_t(s):
    if not s:
        return None
    return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00"))


ns_rd = {
    "time": types.SimpleNamespace(time=lambda: 1000.0),
    "datetime": datetime,
    "sb": fake_sb_rd,
    "parse_dt": parse_dt_t,
    "now": lambda: t_now_dt,
    "GRACE_MIN": 30,
    "real_finish": lambda row, msg: fin_calls.append((row["id"], msg)),
    "patch": lambda pid, body: patch_calls.append((pid, body)),
    "print": lambda *a, **k: None,
}
exec(seg_m + "\n" + seg_re, ns_rd)

m1 = ns_rd["maint_state"]()
ck("3a. real_daemon.maint_state: real_maint=True → on=True", m1["on"] is True and m1["real_on"] is True, m1)

# Máy hết hạn + máy thử hết hạn trong lúc bảo trì → KHÔNG bị thu hồi / tạm dừng
expired_row = {"id": "p-exp-1", "status": "active", "expires_at": "2026-12-21T08:00:00+00:00"}
trial_row = {"id": "p-tri-1", "status": "active", "real_test": True, "expires_at": "2026-12-21T09:50:00+00:00"}
ns_rd["real_expiry"](expired_row)
ns_rd["real_expiry"](trial_row)
ck("3b. Máy hết hạn (thường + thử) trong lúc real_maint=True KHÔNG bị thu hồi hay tạm dừng",
   not fin_calls and not patch_calls, (fin_calls, patch_calls))

# String "true" / "false" + real_maint_off_at
ns_rd["_maint"]["t"] = 0
sb_state["site"] = {"real_maint": "true"}
ck("3c. real_daemon.maint_state chấp nhận chuỗi 'true'", ns_rd["maint_state"]()["on"] is True)

ns_rd["_maint"]["t"] = 0
sb_state["site"] = {"real_maint": "false", "real_maint_off_at": "2026-12-21T09:50:00+00:00"}
m_off = ns_rd["maint_state"]()
ck("3d. real_daemon.maint_state: chuỗi 'false' → on=False và off_at lấy real_maint_off_at",
   m_off["on"] is False and m_off["off_at"] == datetime.datetime(2026, 12, 21, 9, 50, 0, tzinfo=tz_utc), m_off)

# Hết hạn lúc bảo trì (08:00), vừa tắt bảo trì lúc 09:50 (mới 10 phút < GRACE_MIN=30) → chưa bị thu hồi (chỉ tạm dừng chờ gia hạn)
fin_calls.clear(); patch_calls.clear()
ns_rd["real_expiry"](expired_row)
ck("3e. Vừa tắt bảo trì < 30 phút (real_maint_off_at) → chưa thu hồi ngay, chỉ chờ gia hạn",
   not fin_calls and len(patch_calls) == 1 and patch_calls[0][1]["status"] == "expired", (fin_calls, patch_calls))

# Đọc lỗi → giữ giá trị cũ
ns_rd["_maint"].update(t=0, on=True, real_on=True)
sb_state["err"] = True
ck("3f. real_daemon.maint_state đọc lỗi → giữ nguyên trạng thái bảo trì cũ",
   ns_rd["maint_state"]()["on"] is True)

# 3g. real_api.maint / maint_text
ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
seg_ra = ra_src[ra_src.index("REAL_MAINT_MSG ="):ra_src.index("_ucache, _pcache = {}, {}")]
ra_clk = [1000.0]
ra_srv = {"base": {"maint": False}, "site": {"real_maint": True, "real_maint_msg": ""}, "site_err": False}


class _FakeResp:
    def __init__(self, obj):
        self._b = json.dumps(obj).encode("utf-8")

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def fake_urlopen_ra(req, timeout=10):
    return _FakeResp(ra_srv["base"])


def fake_sb_get_ra(path, token=None):
    if ra_srv["site_err"]:
        raise OSError("settings err")
    return [{"data": dict(ra_srv["site"])}]


ns_ra = {
    "time": types.SimpleNamespace(time=lambda: ra_clk[0]),
    "json": json,
    "urllib": types.SimpleNamespace(request=types.SimpleNamespace(Request=urllib.request.Request, urlopen=fake_urlopen_ra)),
    "SB": "https://db.example.invalid",
    "KEY": "k",
    "sb_get": fake_sb_get_ra,
}
exec(seg_ra, ns_ra)

ma1 = ns_ra["maint"]()
ck("3g. real_api.maint/maint_text: real_maint=True không lời nhắn → dùng câu mặc định đúng chuẩn",
   ma1["maint"] is True and ma1["real_maint"] is True
   and ns_ra["maint_text"]() == "Máy thật đang bảo trì, máy và dữ liệu của bạn vẫn giữ nguyên",
   (ma1, ns_ra["maint_text"]()))

# Cache 20s + đọc lỗi giữ giá trị cũ
ra_clk[0] += 5
ra_srv["site"] = {"real_maint": False}
ck("3h. real_api.maint nhớ kết quả trong 20 giây", ns_ra["maint"]()["maint"] is True)
ra_clk[0] += 25
ra_srv["site_err"] = True
ck("3i. real_api.maint đọc settings lỗi → giữ giá trị cũ (maint=True)", ns_ra["maint"]()["maint"] is True)
ra_clk[0] += 25
ra_srv["site_err"] = False
ra_srv["site"] = {"real_maint": "true", "real_maint_msg": "Bảo trì đến 15h"}
ck("3j. real_api.maint_text: lời nhắn riêng + real_maint='true'",
   ns_ra["maint"]()["maint"] is True and ns_ra["maint_text"]() == "Bảo trì đến 15h", ns_ra["maint_text"]())
ck("3k. real_api chặn khách (admin=False) nhưng KHÔNG chặn admin (admin=True)",
   "under = bool(maint().get(\"maint\")) and not me[\"admin\"]" in ra_src
   and "if under and parts[1] != \"info\": return self.send_json(503" in ra_src)

# 3l. real_stream.maint
rs_src = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read()
seg_rs1 = rs_src[rs_src.index("_ucache, _mcache ="):rs_src.index("def _jwt_sid(")]
seg_rs2 = rs_src[rs_src.index("def maint():"):rs_src.index("def shared_with(")]
rs_clk = [2000.0]
rs_srv = {"base": {"maint": False}, "site": {"real_maint": True, "real_maint_msg": ""}, "err": False}


def fake_sb_rs(method, path, body=None, token=None):
    if "cloudphone_status" in path:
        return dict(rs_srv["base"])
    if rs_srv["err"]:
        raise OSError("err")
    return [{"data": dict(rs_srv["site"])}]


ns_rs = {"time": types.SimpleNamespace(time=lambda: rs_clk[0]), "sb": fake_sb_rs}
exec(seg_rs1 + "\n" + seg_rs2, ns_rs)
ms1 = ns_rs["maint"]()
ck("3l. real_stream.maint: real_maint=True → maint=True + câu mặc định; admin không bị chặn ở auth()",
   ms1.get("maint") is True
   and ms1.get("maint_msg") == "Máy thật đang bảo trì, máy và dữ liệu của bạn vẫn giữ nguyên"
   and 'if (maint().get("maint")) and not me["admin"]: raise Deny("MAINT"' in rs_src,
   ms1)
rs_clk[0] += 25
rs_srv["err"] = True
ck("3m. real_stream.maint đọc settings lỗi → giữ giá trị cũ", ns_rs["maint"]().get("maint") is True)
rs_clk[0] += 25
rs_srv["err"] = False
rs_srv["site"] = {"real_maint": "false"}
ck("3n. real_stream.maint: real_maint='false' → maint=False", ns_rs["maint"]().get("maint") is False)


# ============================================================================
# 4. windows/realtools.py — real_selftest_run thêm net / apps_clean / home
# ============================================================================
print("4. windows/realtools.py — real_selftest_run(deep=True): net / apps_clean / home")
import realtools as rt


def make_st_sh(net_out="NET_IP=1 NET_DNS=1", home_out="vn.cloudblue.launcher/.Home", extra_bloat=False):
    rot = ["0"]
    sz = ["Physical size: 1080x2220"]

    def sh(cmd, t=25):
        if "getprop sys.boot_completed" in cmd:
            return "1"
        if "getprop ro.build.version.sdk" in cmd:
            return "30"
        if "NET_IP=" in cmd:
            return net_out + "\r\n"
        if "android.intent.category.HOME" in cmd:
            return f"priority=0\r\n{home_out}\r\n"
        if "cmd package query-activities" in cmd:
            acts = [
                "  com.android.vending/.AssetBrowserActivity",
                "  com.android.chrome/com.google.android.apps.chrome.Main",
                "  vn.cloudblue.launcher/.Home",
                "  com.customer.game/.Main",
            ]
            if extra_bloat:
                acts.append("  com.sec.android.app.voicenote/.Main")
            return "\r\n".join(acts) + "\r\n"
        if cmd.startswith("pm list packages -3 -f"):
            lines = [
                "package:/data/app/com.customer.game-1/base.apk=com.customer.game",
                "package:/data/app/vn.cloudblue.launcher-1/base.apk=vn.cloudblue.launcher",
            ]
            if extra_bloat:
                lines.append("package:/data/app/com.sec.android.app.voicenote-1/base.apk=com.sec.android.app.voicenote")
            return "\r\n".join(lines) + "\r\n"
        if cmd.startswith("pm list packages -3"):
            pkgs = ["package:com.customer.game", "package:vn.cloudblue.launcher"]
            if extra_bloat:
                pkgs.append("package:com.sec.android.app.voicenote")
            return "\r\n".join(pkgs) + "\r\n"
        if cmd.startswith("pm list packages -d"):
            return ""
        if cmd.startswith("pm list packages"):
            return "package:com.android.vending\npackage:com.android.chrome\npackage:vn.cloudblue.launcher\npackage:com.customer.game\n" + (
                "package:com.sec.android.app.voicenote\n" if extra_bloat else ""
            )
        if "dumpsys package" in cmd:
            return (
                "  Package [com.customer.game] (1):\r\n    firstInstallTime=2026-12-20 10:00:00\r\n"
                "  Package [com.sec.android.app.voicenote] (2):\r\n    firstInstallTime=2008-12-31 22:00:00\r\n"
            )
        if "user_rotation 1" in cmd:
            rot[0] = "1"; return ""
        if "user_rotation 0" in cmd:
            rot[0] = "0"; return ""
        if "settings get system user_rotation" in cmd:
            return rot[0]
        if "wm density 420" in cmd:
            return ""
        if "wm density" in cmd:
            return "Physical density: 420"
        if "wm size 720x1280" in cmd:
            sz[0] = "Physical size: 1080x2220\nOverride size: 720x1280"; return ""
        if "wm size reset" in cmd:
            sz[0] = "Physical size: 1080x2220"; return ""
        if "wm size" in cmd:
            return sz[0]
        if "pm list users" in cmd:
            return "Users:\n\tUserInfo{0:Owner:13} running"
        if "logcat" in cmd:
            return "12-21 line1\n12-21 line2"
        if "dumpsys window displays" in cmd:
            return "WINDOW MANAGER DISPLAY CONTENTS"
        if "dumpsys webviewupdate" in cmd:
            return "Current WebView package (name, version): (com.google.android.webview, 159.0.8154.107)\r\n"
        if "URL_OK" in cmd:
            return "URL_OK"
        if "L_OK" in cmd:
            return "L_OK"
        if "CLEAR_OK" in cmd:
            return "CLEAR_OK"
        if "UP_OK" in cmd:
            return "UP_OK"
        if "MAC_OK" in cmd:
            return "MAC_OK"
        if "TXT_OK" in cmd:
            return "TXT_OK"
        return ""

    def adb(args, t=20):
        if args and args[0] == "get-state":
            return "device"
        if args and args[0] == "exec-out":
            return b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
        return ""

    return sh, adb


rp._FACTORY_CACHE.clear()
sh_ok, adb_ok = make_st_sh()
res_def = rt.real_selftest_run(sh_ok, adb_ok, serial="ST01")
ck("4a. real_selftest_run mặc định (deep=False) giữ đúng 22 mục, không đổi hành vi cũ",
   res_def["total"] == 22 and res_def["passed"] == 22, (res_def["passed"], res_def["total"]))

res_deep = rt.real_selftest_run(sh_ok, adb_ok, serial="ST02", deep=True)
by_name = {r["tool"]: r for r in res_deep["results"]}
ck("4b. real_selftest_run(deep=True) đạt đủ gồm net + apps_clean + home",
   res_deep["total"] >= 25 and res_deep["passed"] == res_deep["total"]
   and all(by_name[k]["ok"] for k in ("net", "apps_clean", "home")),
   (res_deep["passed"], res_deep["total"], [r for r in res_deep["results"] if not r["ok"]]))

rp._FACTORY_CACHE.clear()
sh_bad, adb_bad = make_st_sh(
    net_out="NET_IP=1 NET_DNS=0",
    home_out="com.sec.android.app.launcher/.activities.LauncherActivity",
    extra_bloat=True,
)
res_bad = rt.real_selftest_run(sh_bad, adb_bad, serial="ST03", deep=True)
bn = {r["tool"]: r for r in res_bad["results"]}
ck("4c. deep=True phát hiện đủ lỗi: net (DNS), apps_clean (ghi tên voicenote), home (không phải CloudBlue Home)",
   not bn["net"]["ok"] and "DNS" in bn["net"]["msg"]
   and not bn["apps_clean"]["ok"] and "com.sec.android.app.voicenote" in bn["apps_clean"]["msg"]
   and not bn["home"]["ok"] and "CloudBlue Home" in bn["home"]["msg"],
   (bn["net"], bn["apps_clean"], bn["home"]))
ck("4d. real_api.py truyền deep= ở admin/real-selftest",
   "realtools.real_selftest_run(sh_r, _adb_st, reboot=bool(b.get(\"reboot\")), serial=sr_req, deep=" in ra_src)


# ============================================================================
# 5. Phiên bản 21/12r7 + cb-gen 2026122107 + cô lập Cloud Phone
# ============================================================================
print("5. Phiên bản 21/12r7 · cb-gen 2026122107 · cô lập Cloud Phone")
sua = load_mod("sua_may_that_r7", "realphone/sua-may-that.py")
sua_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
vnr_real_src = open(os.path.join(ROOT, "realphone", "vnrelay.py"), encoding="utf-8").read()
vnr_win_src = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()

ck("5a. sua-may-that.py VER in ('21/12r7','21/12r8','21/12r9'), cb-gen>=2026122107, có dòng nhật ký 21/12r7",
   sua.VER in ("21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1") and sua.gen_of(sua_src.encode()) >= 2026122107 and "#        21/12r7 — " in sua_src,
   (sua.VER, sua.gen_of(sua_src.encode())))
ck("5b. sua-may-that.py FILES trỏ realphone/vnrelay.py (VNRELAY_VER 21/12r7) & mọi dấu MUST khớp 100%",
   ("realphone/vnrelay.py", "vnrelay.py", 'VNRELAY_VER = "21/12r7"', None) in sua.FILES
   and all(mk in vnr_real_src for mk in sua.MUST["vnrelay.py"])
   and all(mk in open(os.path.join(ROOT, "windows", "realphone.py"), encoding="utf-8").read() for mk in sua.MUST["realphone.py"]))
ck("5c. cb-gen >= 2026122107 ở mọi tệp máy thật vừa sửa (gồm realadbwd.py & real_daemon.py)",
   all(
       sua.gen_of(open(os.path.join(ROOT, rel), "rb").read()) >= 2026122107
       for rel in (
           "realphone/sua-may-that.py", "realphone/real_daemon.py", "realphone/realadbwd.py",
           "realphone/vnrelay.py", "realphone/real_api.py", "realphone/real_stream.py",
           "realphone/real_block.py", "windows/realphone.py", "windows/realtools.py",
       )
   ))
ck("5d. Cô lập Cloud Phone: windows/vnrelay.py vẫn là bản 06/12e (không bị đụng)",
   'VNRELAY_VER = "06/12e"' in vnr_win_src and "def lan_ipv4(" not in vnr_win_src)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

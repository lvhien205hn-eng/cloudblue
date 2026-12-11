# -*- coding: utf-8 -*-
"""11/12i · #93/#94 TRUNG CHUYỂN NHÀ trên Windows — test windows/homerelay.py + đối chiếu vpsrelay/vnrelay + web admin.
   Không đụng hệ thống thật (không ghi Supabase, không gọi Cloudflare, không tạo luật tường lửa / tác vụ, không chạm C:\\blue).
   Chỉ dùng IP TEST-NET (203.0.113.x / 198.51.100.x / 192.0.2.x).
   python3 .github/win-check/test_1112i_homerelay.py"""
import ast
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def quiet(fn, *a, **k):
    buf = io.StringIO()
    r = e = None
    with contextlib.redirect_stdout(buf):
        try:
            r = fn(*a, **k)
        except Exception as x:
            e = x
    return r, e, buf.getvalue()


def load_mod(name, rel_path):
    p = os.path.join(ROOT, rel_path)
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


home = tempfile.mkdtemp(prefix="hr1112i-")
os.environ["CB_HOME"] = home
HR = load_mod("homerelay_t", "windows/homerelay.py")
VPS = load_mod("vpsrelay_t", "windows/vpsrelay.py")
VN = load_mod("vnrelay_t", "windows/vnrelay.py")
HR.set_home(home)

PL = {"port": 7000, "ws_base": 18000, "tls_base": 19000, "wss_path": "/v2/stream", "frp_ver": "0.72.0", "frp_sha": "a" * 64}
TOK = "TestTok_" + "Xy9z" * 10
IP1 = "203.0.113.11"
IP2 = "198.51.100.22"
LAN = "192.0.2.90"
SB_KEY = "sb-service-secret-test-only"
CF_TOK = "cf-dns-secret-test-only"

print("1. Cú pháp + ghim mã kiểm + turn_key khớp vnrelay/vpsrelay")
hr_src = open(os.path.join(ROOT, "windows/homerelay.py"), encoding="utf-8").read()
ast.parse(hr_src)
_g = re.search(r"cb-gen:\s*(\d{10})", hr_src)
ck("homerelay.py phân tích AST sạch + có cb-gen ≥ 2026121103",
   bool(_g) and int(_g.group(1)) >= 2026121103)
ck("turn_key khớp hệt vnrelay và vpsrelay",
   HR.turn_key(TOK) == VN.turn_key(TOK) == VPS.turn_key(TOK) and len(HR.turn_key(TOK)) == 40)
cbturn_exe = os.path.join(ROOT, "windows/cbturn.exe")
ck("CBTURN_SHA256 khớp windows/cbturn.exe trên đĩa",
   os.path.isfile(cbturn_exe) and HR.hash_file(cbturn_exe, "sha256") == HR.CBTURN_SHA256,
   (os.path.isfile(cbturn_exe), HR.CBTURN_SHA256))
ck("CADDY_VER là chuỗi phiên bản hợp lệ",
   bool(re.fullmatch(r"\d+\.\d+\.\d+", HR.CADDY_VER)), HR.CADDY_VER)

print("2. frps.toml khớp vpsrelay.bootstrap() (trừ webServer và đường dẫn log Windows)")
sh_vps = VPS.bootstrap(dict(PL, cur_host="r1.example.net", has_row=True), "h1.cloudblue.vn", TOK, 22, pub_ip=IP1)
m_frps = re.search(r"cat > /etc/frp/frps\.toml <<'CB_EOF'\n(.*?)\nCB_EOF", sh_vps, re.S)
vps_frps_lines = [ln.strip() for ln in (m_frps.group(1) if m_frps else "").splitlines() if ln.strip()]
hr_toml = HR.make_frps_toml(PL, TOK, os.path.join(HR.HR, "frps.log"), "cb", "WebPass123")
hr_frps_lines = [ln.strip() for ln in hr_toml.splitlines() if ln.strip()]
hr_core = [ln for ln in hr_frps_lines if not ln.startswith("webServer.")]
# So sánh từng dòng (log.to đổi đường dẫn sang Windows dạng dấu '/')
vps_norm = [re.sub(r'^log\.to = .*$', 'log.to = <LOG>', ln) for ln in vps_frps_lines]
hr_norm = [re.sub(r'^log\.to = .*$', 'log.to = <LOG>', ln) for ln in hr_core]
ck("phần frps cốt lõi khớp từng dòng với vpsrelay.bootstrap()",
   vps_norm == hr_norm and len(vps_norm) == 7, (vps_norm, hr_norm))
ck("frps.toml có webServer chỉ nghe 127.0.0.1:7500 + user/password",
   'webServer.addr = "127.0.0.1"' in hr_toml and "webServer.port = 7500" in hr_toml
   and 'webServer.user = "cb"' in hr_toml and 'webServer.password = "WebPass123"' in hr_toml)

print("3. Caddyfile: 99 handle_path, /cb-ok, 404, biến thể https_port, không email")
cad443 = HR.make_caddyfile("h1.cloudblue.vn", 18000, r"C:\blue\homerelay\caddy-data", 80, 443)
ck("Caddyfile (443): khối chung admin off, storage file_system dấu '/', cổng 80/443, không email",
   "\tadmin off\n" in cad443
   and "\tstorage file_system C:/blue/homerelay/caddy-data\n" in cad443
   and "\thttp_port 80\n" in cad443 and "\thttps_port 443\n" in cad443
   and "email" not in cad443.lower(), cad443[:300])
ck("Caddyfile (443): site trần h1.cloudblue.vn, /cb-ok, đủ 99 handle_path (/n1..n99 → 18001..18099), 404",
   "\nh1.cloudblue.vn {\n" in cad443
   and cad443.count("handle_path /n") == 99
   and "\thandle /cb-ok {\n\t\trespond \"ok\" 200\n\t}\n" in cad443
   and "\thandle_path /n1/* {\n\t\treverse_proxy 127.0.0.1:18001\n\t}\n" in cad443
   and "\thandle_path /n99/* {\n\t\treverse_proxy 127.0.0.1:18099\n\t}\n" in cad443
   and "\thandle {\n\t\trespond 404\n\t}\n}" in cad443)
cad8443 = HR.make_caddyfile("h1.cloudblue.vn", 18000, r"C:\blue\homerelay\caddy-data", 8080, 8443)
ck("Caddyfile (8443): site h1.cloudblue.vn:8443 + http_port 8080 + https_port 8443",
   "\nh1.cloudblue.vn:8443 {\n" in cad8443 and "\thttp_port 8080\n" in cad8443 and "\thttps_port 8443\n" in cad8443
   and cad8443.count("handle_path /n") == 99)

print("4. Danh sách lệnh tường lửa netsh đúng và đủ (KHÔNG mở 18001-18099 hay 7500 · có luật CHẶN 2 dải đó)")
cfg_def = HR.cfg_of({"MAY_CHINH": "1"})
cmds = HR.firewall_cmds(r"C:\blue\homerelay", PL, cfg_def)
adds_all = [c for c in cmds if "add" in c]
adds = [c for c in adds_all if "action=allow" in c]
blocks = [c for c in adds_all if "action=block" in c]
dels = [c for c in cmds if "delete" in c]
all_s = "\n".join(" ".join(c) for c in adds)
ck("đúng 7 cặp delete+add (5 cho phép + 2 chặn), mọi tên bắt đầu bằng 'CloudBlue HomeRelay', chiều vào, profile=any · luật cho phép gắn đúng chương trình",
   len(adds) == 5 and len(blocks) == 2 and len(adds_all) == 7 and len(dels) == 7
   and all(any(x.startswith("name=CloudBlue HomeRelay") for x in c) for c in adds_all + dels)
   and all("dir=in" in c and "profile=any" in c for c in adds_all)
   and all(any(x.startswith("program=") for x in c) for c in adds))
ck("luật CHẶN chiều vào TCP + UDP cho 18001-18099 và 7500 (mọi chương trình — không gắn program=); uninstall gỡ cả 2",
   sorted(next(x for x in c if x.startswith("protocol=")) for c in blocks) == ["protocol=TCP", "protocol=UDP"]
   and all("localport=18001-18099,7500" in c and not any(x.startswith("program=") for x in c) for c in blocks)
   and {x for c in HR.firewall_delete_cmds(r"C:\blue\homerelay", dict(HR.DEF), cfg_def) for x in c if x.startswith("name=")}
   == {x for c in dels for x in c if x.startswith("name=")}, blocks)
ck("mở đúng các cổng cho phép (7000/TCP, 19001-19099 TCP+UDP, 80+443 TCP, 3478+40000-40127 UDP — 11/12j: dải TURN mặc định 128 cổng)",
   any("protocol=TCP" in c and "localport=7000" in c and "frps.exe" in " ".join(c) for c in adds)
   and any("protocol=TCP" in c and "localport=19001-19099" in c and "frps.exe" in " ".join(c) for c in adds)
   and any("protocol=UDP" in c and "localport=19001-19099" in c and "frps.exe" in " ".join(c) for c in adds)
   and any("protocol=TCP" in c and "localport=80,443" in c and "caddy.exe" in " ".join(c) for c in adds)
   and any("protocol=UDP" in c and "localport=3478,40000-40127" in c and "cbturn.exe" in " ".join(c) for c in adds))
ck("TUYỆT ĐỐI không có luật CHO PHÉP nào mở 18001-18099 hay 7500",
   "18001" not in all_s and "18099" not in all_s and "7500" not in all_s, all_s)
ck("ghi chú trong code: Windows Firewall không lọc loopback → Caddy → 127.0.0.1 không bị luật chặn ảnh hưởng",
   "KHÔNG lọc lưu lượng loopback" in hr_src.split("def firewall_block_rules")[1][:900])
_c_nb = HR.firewall_cmds(r"C:\blue\homerelay", PL, HR.cfg_of({"MAY_CHINH": "1", "HOME_FW_BLOCK": "0"}))
ck("HOME_FW_BLOCK=0 (lối thoát) → vẫn GỠ 2 luật chặn cũ nhưng không đặt lại · 5 luật cho phép giữ nguyên",
   not any("action=block" in c for c in _c_nb) and sum("delete" in c for c in _c_nb) == 7 and sum("action=allow" in c for c in _c_nb) == 5
   and cfg_def["fw_block"] is True, _c_nb[-4:])

print("5. Từ chối trên máy chủ thường (RELAY_AUTO != 0 và không có MAY_CHINH=1)")
def err_of(fn, *a, **k):
    _, e, _ = quiet(fn, *a, **k)
    return str(e or "")

ck("máy chủ thường (mặc định RELAY_AUTO=1, không MAY_CHINH) → từ chối",
   "máy chủ thường" in err_of(HR.guard_write, {"NODE_ID": "sv1"}))
ck("máy chủ thường có RELAY_AUTO=1 tường minh → từ chối",
   "máy chủ thường" in err_of(HR.guard_write, {"RELAY_AUTO": "1"}))
ck("máy chủ thường nhưng có --force → cho phép",
   err_of(HR.guard_write, {"RELAY_AUTO": "1"}, force=True) == "")
ck("máy chính MAY_CHINH=1 → cho phép dù RELAY_AUTO=1",
   err_of(HR.guard_write, {"MAY_CHINH": "1", "RELAY_AUTO": "1"}) == "")
ck("RELAY_AUTO=0 → cho phép",
   err_of(HR.guard_write, {"RELAY_AUTO": "0"}) == "")
ck("cmd_on / cmd_off / cmd_setup / cmd_uninstall đều từ chối trên máy chủ thường",
   all("máy chủ thường" in err_of(fn, {"NODE_ID": "sv2"}) for fn in (HR.cmd_setup, HR.cmd_on, HR.cmd_off, HR.cmd_uninstall)))

print("6. Đổi IP → PATCH dòng + bật lại cbturn + DNS (có/không CF_DNS_TOKEN) + log che IP")
sb_calls = []
cf_calls = []
restarted = []

orig_sb, orig_cf, orig_det = HR.sb, HR.cf, HR.detect_public_ip
try:
    cur_ip_box = [IP2]
    HR.detect_public_ip = lambda: cur_ip_box[0]

    def fake_sb(c, method, q, body=None, prefer=None):
        sb_calls.append((method, q, body))
        if method == "GET" and "select=addr" in q:
            return 200, [{"addr": IP1}], ""
        return 204, None, ""

    def fake_cf(c, method, path, body=None):
        cf_calls.append((method, path, body))
        if path.startswith("/zones?"):
            return {"success": True, "result": [{"id": "z1", "name": "cloudblue.vn"}]}
        if method == "GET":
            return {"success": True, "result": [{"id": "rec1", "name": "h1.cloudblue.vn", "content": IP1, "ttl": 60, "proxied": False}]}
        return {"success": True, "result": {"id": "rec1"}}

    HR.sb = fake_sb
    HR.cf = fake_cf

    # Trường hợp A: CÓ CF_DNS_TOKEN
    c_tok = {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY, "CF_DNS_TOKEN": CF_TOK}
    st_a = {}
    (new_ip, changed), err, out = quiet(HR.ip_sync_step, c_tok, HR.cfg_of(c_tok), st_a, IP1, lambda ip: restarted.append(ip), 1700000000)
    patch_calls = [x for x in sb_calls if x[0] == "PATCH"]
    cf_patch = [x for x in cf_calls if x[0] == "PATCH"]
    log_txt = open(HR.LOG_F, encoding="utf-8").read() if os.path.isfile(HR.LOG_F) else ""
    ck("đổi IP có CF_DNS_TOKEN: PATCH cloud_relay {addr, direct_host}, bật lại cbturn, PATCH DNS (ttl 60, proxied False)",
       err is None and changed is True and new_ip == IP2
       and len(patch_calls) == 1 and patch_calls[0][2] == {"addr": IP2, "direct_host": IP2}
       and restarted == [IP2]
       and len(cf_patch) == 1 and cf_patch[0][2] == {"type": "A", "name": "h1.cloudblue.vn", "content": IP2, "ttl": 60, "proxied": False},
       (patch_calls, restarted, cf_patch))
    ck("log + stdout khi đổi IP đã che IP (198.51.x.x) và KHÔNG chứa IP thật hay token",
       "198.51.x.x" in (out + log_txt) and IP2 not in (out + log_txt) and IP1 not in (out + log_txt)
       and CF_TOK not in (out + log_txt) and SB_KEY not in (out + log_txt), out)

    # Trường hợp B: KHÔNG có CF_DNS_TOKEN → không gọi Cloudflare
    sb_calls.clear()
    cf_calls.clear()
    restarted.clear()
    c_notok = {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY}
    st_b = {}
    (new_ip2, changed2), err2, out2 = quiet(HR.ip_sync_step, c_notok, HR.cfg_of(c_notok), st_b, IP1, lambda ip: restarted.append(ip), 1700000100)
    ck("đổi IP KHÔNG có CF_DNS_TOKEN: vẫn PATCH dòng + bật lại cbturn, KHÔNG gọi DNS",
       err2 is None and changed2 is True and new_ip2 == IP2 and restarted == [IP2] and len(cf_calls) == 0,
       (restarted, cf_calls))
finally:
    HR.sb, HR.cf, HR.detect_public_ip = orig_sb, orig_cf, orig_det

print("7. Setup upsert (enabled False, kind home, prio 10), không lộ token, thiếu v96 dừng đúng câu báo")
def make_zip(fname, content):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(fname, content)
    return buf.getvalue()

frp_zip = make_zip("frp_0.72.0_windows_amd64/frps.exe", b"FAKE-FRPS")
cad_zip = make_zip("caddy.exe", b"FAKE-CADDY")
frp_sum = "%s  frp_0.72.0_windows_amd64.zip\n" % hashlib.sha256(frp_zip).hexdigest()
cad_sum = "%s  caddy_%s_windows_amd64.zip\n" % (hashlib.sha512(cad_zip).hexdigest(), HR.CADDY_VER)

orig_attrs = {k: getattr(HR, k) for k in ("sb", "http_get", "run2", "task_create", "is_admin", "detect_public_ip", "detect_lan_ip", "lock_secret_acl", "cf",
                                          "upnp_wan_ip")}
try:
    home2 = tempfile.mkdtemp(prefix="hr1112i-setup-")
    HR.set_home(home2)
    HR.is_admin = lambda: True
    HR.task_create = lambda script_path=None: True
    HR.lock_secret_acl = lambda p: True
    HR.detect_public_ip = lambda: IP1
    HR.detect_lan_ip = lambda: LAN
    HR.upnp_wan_ip = lambda *a, **k: None
    HR.cf = lambda *a, **k: {"success": True, "result": []}

    def fake_http(url, *a, **k):
        if "frp_sha256_checksums" in url:
            return frp_sum.encode()
        if "frp_0.72.0_windows_amd64.zip" in url:
            return frp_zip
        if "checksums.txt" in url:
            return cad_sum.encode()
        if "caddy_" in url:
            return cad_zip
        return None

    HR.http_get = fake_http
    run2_calls = []

    def fake_run2(cmd, t=30):
        run2_calls.append(cmd)
        return 0, "valid"

    HR.run2 = fake_run2

    posted = []
    def sb_ok(c, method, q, body=None, prefer=None):
        if method == "GET" and "id=eq.1" in q:
            return 200, [dict(PL, id=1)], ""
        if method == "GET" and "id=eq.2" in q:
            return 200, [], ""
        if method == "POST" and q == "cloud_relay":
            posted.append(body)
            return 201, None, ""
        return 200, [], ""

    HR.sb = sb_ok
    c_setup = {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY}
    # Đảm bảo ensure_cbturn tìm thấy windows/cbturn.exe trong repo
    orig_ec = HR.ensure_cbturn
    HR.ensure_cbturn = lambda c=None, hr_dir=None, local_cands=None: orig_ec(c, hr_dir, [cbturn_exe])
    try:
        rc, err, out = quiet(HR.cmd_setup, c_setup)
    finally:
        HR.ensure_cbturn = orig_ec

    p0 = posted[0] if posted else {}
    tok_gen = p0.get("token") or ""
    ck("setup ghi POST cloud_relay đúng chuẩn (id=2, enabled=False, kind='home', prio=10, label='Nhà FPT', nodes=None, https_port=None)",
       err is None and rc == 0 and len(posted) == 1
       and p0.get("id") == 2 and p0.get("enabled") is False and p0.get("kind") == "home"
       and p0.get("prio") == 10 and p0.get("label") == "Nhà FPT" and p0.get("nodes") is None
       and p0.get("https_port") is None and p0.get("addr") == IP1 and p0.get("direct_host") == IP1
       and p0.get("frp_ver") == "0.72.0" and p0.get("port") == 7000 and len(tok_gen) >= 32,
       (err, p0))
    ck("stdout của setup KHÔNG lộ token, turn_key, SUPABASE_SERVICE_KEY hay IP nhà đầy đủ",
       tok_gen not in out and HR.turn_key(tok_gen) not in out and SB_KEY not in out and IP1 not in out
       and "203.0.x.x" in out and "BẢNG MỞ CỔNG MODEM" in out and LAN in out, out)
    ck("turn.secret được ghi đúng turn_key(token)",
       open(os.path.join(HR.HR, "turn.secret"), encoding="utf-8").read().strip() == HR.turn_key(tok_gen))
    ck("caddy validate được gọi khi setup",
       any("validate" in c and "--adapter" in c for c in run2_calls))

    # Thiếu SQL v96 → dừng đúng câu báo "chạy SQL v96 trước"
    def sb_nov96(c, method, q, body=None, prefer=None):
        if method == "GET" and "id=eq.1" in q:
            return 200, [dict(PL, id=1)], ""
        if method == "GET" and "id=eq.2" in q:
            return 200, [], ""
        if method in ("POST", "PATCH"):
            return 400, None, '{"code":"PGRST204","message":"Could not find the \'kind\' column of \'cloud_relay\' in the schema cache"}'
        return 200, [], ""

    HR.sb = sb_nov96
    orig_ec2 = HR.ensure_cbturn
    HR.ensure_cbturn = lambda c=None, hr_dir=None, local_cands=None: orig_ec2(c, hr_dir, [cbturn_exe])
    try:
        _, err_v96, _ = quiet(HR.cmd_setup, c_setup)
    finally:
        HR.ensure_cbturn = orig_ec2
    ck("thiếu SQL v96 → dừng đúng câu báo 'chạy SQL v96 trước'",
       isinstance(err_v96, HR.Stop) and "chạy SQL v96 trước" in str(err_v96), err_v96)
finally:
    for k, v in orig_attrs.items():
        setattr(HR, k, v)

print("8. HOME_RELAY=0 + stat không chứa IP + lệnh on/off")
orig_p = HR.subprocess.Popen
started_procs = []
try:
    HR.set_home(tempfile.mkdtemp(prefix="hr1112i-off-"))
    HR.subprocess.Popen = lambda *a, **k: started_procs.append(a)
    rc_off, err_off, _ = quiet(HR.cmd_run, {"MAY_CHINH": "1", "HOME_RELAY": "0"}, False, True)
    ck("HOME_RELAY=0 → không bật tiến trình con nào và thoát êm trong chế độ once",
       err_off is None and rc_off == 0 and len(started_procs) == 0, (rc_off, err_off, started_procs))
finally:
    HR.subprocess.Popen = orig_p

# Kiểm stat không chứa IP
st_patch = []
orig_h = {k: getattr(HR, k) for k in ("tcp_open", "check_caddy_local", "stun_probe", "frps_gb_day", "sb")}
try:
    HR.tcp_open = lambda *a, **k: True
    HR.check_caddy_local = lambda *a, **k: (True, 85.0)
    HR.stun_probe = lambda *a, **k: 1.2
    HR.frps_gb_day = lambda *a, **k: 12.5
    HR.sb = lambda c, m, q, body=None, prefer=None: (st_patch.append((m, q, body)) or (204, None, ""))
    stat = HR.health_step({"MAY_CHINH": "1"}, cfg_def, PL, {"ip_changed_t": 1700000000}, now=1700000500)
    stat_s = json.dumps({k: v for k, v in stat.items() if k not in ("lan", "lan_want")})   # 11/12j: IP LAN (10/172.16/192.168) được phép
    st_patch = [x for x in st_patch if x[0] == "PATCH"]                                     # 11/12j: health_step đọc stat trên web trước (GET)
    ck("stat ghi lên cloud_relay đủ trường, ok=True, KHÔNG chứa IP hay mã",
       stat["ok"] is True and stat["frps"] and stat["caddy"] and stat["turn"]
       and stat["cert_days"] == 85.0 and stat["gb_day"] == 12.5 and stat["ver"] == HR.HOMERELAY_VER
       and not re.search(HR.IP4_RX, stat_s) and len(st_patch) == 1 and "stat" in st_patch[0][2],
       (stat, st_patch))
finally:
    for k, v in orig_h.items():
        setattr(HR, k, v)

# Lệnh on / off
on_calls = []
orig_sb2 = HR.sb
try:
    HR.sb = lambda c, m, q, body=None, prefer=None: (on_calls.append((m, q, body)) or (204, None, ""))
    _, e1, _ = quiet(HR.cmd_on, {"MAY_CHINH": "1"}, nodes="23,54", prio="15")
    _, e2, _ = quiet(HR.cmd_on, {"MAY_CHINH": "1"})
    _, e3, _ = quiet(HR.cmd_off, {"MAY_CHINH": "1"})
    _, e_bad, _ = quiet(HR.cmd_on, {"MAY_CHINH": "1"}, nodes="abc")
    ck("on --nodes 23,54 --prio 15 / on (tất cả → nodes None) / off / từ chối --nodes sai",
       e1 is None and e2 is None and e3 is None and isinstance(e_bad, HR.Stop)
       and on_calls[0][2] == {"enabled": True, "nodes": "23,54", "prio": 15}
       and on_calls[1][2] == {"enabled": True, "nodes": None}
       and on_calls[2][2] == {"enabled": False},
       (e1, e2, e3, e_bad, on_calls))
finally:
    HR.sb = orig_sb2

print("9. Kiểm tĩnh blueroblox-site/index.html (bảng Các trung chuyển) & SQL v96")
idx = open(os.path.join(ROOT, "blueroblox-site/index.html"), encoding="utf-8").read()
_rlm = idx.split("function rlMultiDraw")[1].split("\nfunction ")[0]
ck("index.html có bảng Các trung chuyển (#rl-multi, thẻ #rl-card ở tab 🛰) dùng admin_relay_list / admin_relay_set2, ẩn khi chưa có v96, đếm relay.rid",
   'id="rl-multi"' in idx and 'id="rl-card"' in idx and 'sb.rpc("admin_relay_list")' in idx and 'sb.rpc("admin_relay_set2"' in idx
   and "const hide = !Array.isArray(RL_LIST) || !RL_LIST.length;" in _rlm and "card.hidden = hide" in _rlm and "r.rid" in idx
   and not any(x in _rlm for x in ("r.token", "r.addr", "r.direct_host")))

print("10. Sửa khi soát: lỗi web không chép dòng (mã / IP) · che IP · run đọc lại conf · dọn đúng exe của mình · setup bật tác vụ · on khi chưa có dòng")
import urllib.error
_body = json.dumps({"code": "23514", "hint": None,
                    "details": "Failing row contains (2, t, h1.cloudblue.vn, /v2/stream, %s, 7000, %s, %s, 18000)" % (IP1, IP1, TOK),
                    "message": 'new row for relation "cloud_relay" violates check constraint "cloud_relay_prio_chk"'}).encode()
_orig_uo = HR.urllib.request.urlopen
try:
    def _uo_400(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(_body))
    HR.urllib.request.urlopen = _uo_400
    code_e, _, err_e = HR.sb({"SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY}, "PATCH", "cloud_relay?id=eq.2", {"addr": IP1})

    def _uo_raw(req, timeout=None):
        raise urllib.error.HTTPError(req.full_url, 400, "Bad Request", {}, io.BytesIO(b"Failing row contains (2, " + IP1.encode() + b", " + TOK.encode() + b")"))
    HR.urllib.request.urlopen = _uo_raw
    code_r, _, err_r = HR.sb({"SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY}, "PATCH", "cloud_relay?id=eq.2", {"addr": IP1})
finally:
    HR.urllib.request.urlopen = _orig_uo
ck("sb(): lỗi PostgREST chỉ giữ code · message (BỎ 'details' — Postgres chép nguyên dòng có mã FRP + IP nhà)",
   code_e == 400 and "23514" in err_e and "cloud_relay_prio_chk" in err_e and TOK not in err_e and IP1 not in err_e and "Failing row" not in err_e, err_e)
ck("sb(): lỗi không phải JSON mà có 'Failing row' → chỉ còn 'HTTP 400'", code_r == 400 and err_r == "HTTP 400", err_r)
ck("clean() che mọi IPv4 (cả cuối câu), giữ nguyên số phiên bản 2.11.9 / 0.72.0",
   HR.clean("IP %s." % IP1) == "IP 203.0.x.x." and HR.clean("caddy 2.11.9 · frp 0.72.0") == "caddy 2.11.9 · frp 0.72.0")
_orig_chk = HR.cmd_check
try:
    HR.cmd_check = lambda c=None: (_ for _ in ()).throw(HR.Stop("không nối được %s:7000" % IP2))
    rc_m, _, out_m = quiet(HR.main, ["check"])
finally:
    HR.cmd_check = _orig_chk
ck("main(): lời báo lỗi in ra đã che IP", rc_m == 2 and IP2 not in out_m and "198.51.x.x" in out_m, out_m)
ck("cbturn chỉ nhận đường dẫn file khoá (-secret-file), khoá TURN không nằm trên dòng lệnh",
   "-secret-file" in HR.cbturn_cmd(r"C:\blue\homerelay", IP1, cfg_def) and HR.turn_key(TOK) not in " ".join(HR.cbturn_cmd(r"C:\blue\homerelay", IP1, cfg_def)))


class _Proc:
    def __init__(self, *a, **k):
        self.pid, self.done = 40000 + len(_procs), None

    def poll(self):
        return self.done

    def terminate(self):
        self.done = 0

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.done = -9


_procs, _sleeps, _swept = [], [], []
home3 = tempfile.mkdtemp(prefix="hr1112i-run-")
HR.set_home(home3)
_conf_p = os.path.join(home3, "cloudphone.conf")
with open(_conf_p, "w", encoding="utf-8") as f:
    f.write("MAY_CHINH=1\nHOME_RELAY=1\n")


def _sleep(s):
    _sleeps.append(s)
    if len(_sleeps) == 1:
        with open(_conf_p, "w", encoding="utf-8") as f:
            f.write("MAY_CHINH=1\nHOME_RELAY=0\n")
    else:
        raise KeyboardInterrupt


_saved = {k: getattr(HR, k) for k in ("detect_public_ip", "sb", "ip_sync_step", "health_step", "stop_own_exes", "upnp_step")}
_orig_popen, _orig_sleep = HR.subprocess.Popen, HR.time.sleep
try:
    HR.subprocess.Popen = lambda *a, **k: (_procs.append(_Proc()) or _procs[-1])
    HR.time.sleep = _sleep
    HR.detect_public_ip = lambda: IP1
    HR.sb = lambda *a, **k: (200, [dict(PL, id=1)], "")
    HR.ip_sync_step = lambda c, cfg, st, last_ip, restart_cbturn_fn=None, now=None: (last_ip, False)
    HR.health_step = lambda *a, **k: {}
    HR.upnp_step = lambda *a, **k: {}                  # 11/12j: TUYỆT ĐỐI không đụng modem thật của máy chạy bài thử
    HR.stop_own_exes = lambda *a, **k: _swept.append(1)
    rc_run, err_run, out_run = quiet(HR.cmd_run, None, False, False)
finally:
    HR.subprocess.Popen, HR.time.sleep = _orig_popen, _orig_sleep
    for k, v in _saved.items():
        setattr(HR, k, v)
ck("run thật (c=None) đọc lại cloudphone.conf mỗi vòng: bật 3 con → sửa HOME_RELAY=0 → dừng cả 3, không cần bật lại tác vụ; dọn exe sót 1 lần trước khi bật",
   err_run is None and rc_run == 0 and len(_procs) == 3 and all(p.done is not None for p in _procs)
   and "HOME_RELAY=0" in out_run and _sleeps[:2] == [5, 60] and _swept == [1], (rc_run, err_run, len(_procs), _sleeps, _swept, out_run[-300:]))

_caps = []
_saved = {k: getattr(HR, k) for k in ("WIN", "ps", "run2", "sb")}
try:
    HR.WIN = True
    HR.ps = lambda script, t=90: (_caps.append(script) or (0, ""))
    HR.run2 = lambda cmd, t=30: (_caps.append(" ".join(cmd)) or (0, ""))
    HR.sb = lambda *a, **k: (204, None, "")
    HR.set_home(tempfile.mkdtemp(prefix="hr1112i-un-"))
    HR.stop_own_exes()
    _s = _caps[-1] if _caps else ""
    ck("stop_own_exes chỉ nhắm ĐÚNG HR\\frps.exe / caddy.exe / cbturn.exe (khớp nguyên đường dẫn, không theo tiền tố thư mục)",
       all(("'%s'" % p) in _s for p in HR.own_exes()) and "($w -contains $_.ExecutablePath)" in _s and "StartsWith" not in _s, _s)
    _caps.clear()
    _, e_un, _ = quiet(HR.cmd_uninstall, {"MAY_CHINH": "1"})
    _j = "\n".join(_caps)
    ck("uninstall: xoá tác vụ · dừng đúng 3 exe của homerelay · xoá 7 luật tường lửa (5 cho phép + 2 chặn cổng nội bộ)",
       e_un is None and "schtasks /Delete /TN %s /F" % HR.TASK in _j and "($w -contains $_.ExecutablePath)" in _j and "StartsWith" not in _j
       and _j.count("netsh advfirewall firewall delete rule") == 7 and "name=CloudBlue HomeRelay block internal UDP" in _j, _j)
    _caps.clear()
    ok_tr = HR.task_restart()
    ck("cuối setup (task_restart): /End → dừng 3 exe sót → /Run (dịch vụ chạy ngay, setup chạy lại cũng áp cấu hình mới)",
       ok_tr and len(_caps) == 3 and _caps[0].startswith("schtasks /End") and "-contains" in _caps[1] and _caps[2] == "schtasks /Run /TN " + HR.TASK, _caps)
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)

_on_q = []
_orig_sb3 = HR.sb
try:
    HR.sb = lambda c, m, q, body=None, prefer=None: (_on_q.append((m, q, prefer)) or (200, [], ""))
    _, e_miss, _ = quiet(HR.cmd_on, {"MAY_CHINH": "1"})
finally:
    HR.sb = _orig_sb3
ck("on khi CHƯA có dòng id=2 (PATCH trả []) → dừng, nhắc chạy setup (không báo BẬT oan); PATCH chỉ xin lại cột id (không kéo mã / IP về)",
   isinstance(e_miss, HR.Stop) and "setup" in str(e_miss) and _on_q and "select=id" in _on_q[-1][1] and _on_q[-1][2] == "return=representation", (e_miss, _on_q))

print("11. IP nhà CHỈ lấy từ HTTPS (1.1.1.1 → 1.0.0.1, kiểm chứng chỉ) · UPnP chỉ để chẩn đoán CGNAT / NAT 2 lớp")
import ssl
import urllib.request
SPOOF = "192.0.2.66"                                   # máy lạ trong mạng nhà trả lời UPnP bằng IP này


class _Resp:
    def __init__(self, b):
        self.b = b

    def read(self, n=-1):
        return self.b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


_seen = []


def _uo_trace(plan):
    def f(req, timeout=None, context=None):
        _seen.append((req.full_url, context, timeout))
        v = plan.get(req.full_url)
        if isinstance(v, Exception):
            raise v
        if v is None:
            raise urllib.error.URLError("không có mạng (giả)")
        return _Resp(("fl=1\nh=1.1.1.1\nip=%s\nts=1\nvisit_scheme=https\n" % v).encode())
    return f


U1, U2 = HR.CF_TRACE_URLS
_orig_uo = HR.urllib.request.urlopen
try:
    HR.urllib.request.urlopen = _uo_trace({U1: IP2})
    ip_a = HR.cf_trace_ip()
    ctx_a = _seen[-1][1] if _seen else None
    _seen.clear()
    HR.urllib.request.urlopen = _uo_trace({U1: urllib.error.URLError("hết giờ"), U2: IP2})
    ip_b = HR.cf_trace_ip()
    urls_b = [x[0] for x in _seen]
    _seen.clear()
    HR.urllib.request.urlopen = _uo_trace({U1: ssl.SSLCertVerificationError("IP address mismatch"), U2: ssl.SSLCertVerificationError("x")})
    ip_c = HR.cf_trace_ip()
    HR.urllib.request.urlopen = _uo_trace({U1: "10.1.2.3", U2: "100.64.3.4"})
    ip_d = HR.cf_trace_ip()
finally:
    HR.urllib.request.urlopen = _orig_uo
ck("cf_trace_ip: hỏi https://1.1.1.1/cdn-cgi/trace · ssl mặc định (CERT_REQUIRED + check_hostname → chứng chỉ phải ghi IP 1.1.1.1 trong SAN) → IP dòng ip=",
   U1 == "https://1.1.1.1/cdn-cgi/trace" and U2 == "https://1.0.0.1/cdn-cgi/trace" and ip_a == IP2 and isinstance(ctx_a, ssl.SSLContext)
   and ctx_a.verify_mode == ssl.CERT_REQUIRED and ctx_a.check_hostname is True, (ip_a, ctx_a))
ck("1.1.1.1 hỏng → hỏi https://1.0.0.1 · chứng chỉ sai cả 2 → None · trả IP nội bộ / CGNAT → None (không bao giờ ghi IP đó)",
   ip_b == IP2 and urls_b == [U1, U2] and ip_c is None and ip_d is None, (ip_b, urls_b, ip_c, ip_d))

_up_calls = []
_saved = {k: getattr(HR, k) for k in ("cf_trace_ip", "upnp_wan_ip", "sb", "dns_sync")}
try:
    HR.upnp_wan_ip = lambda *a, **k: (_up_calls.append(1) or SPOOF)
    HR.cf_trace_ip = lambda *a, **k: IP2
    ck("detect_public_ip() = IP HTTPS · KHÔNG hỏi UPnP", HR.detect_public_ip() == IP2 and not _up_calls, _up_calls)
    _pp = []
    HR.sb = lambda c, m, q, body=None, prefer=None: (_pp.append((m, q, body)) or ((200, [{"addr": IP1}], "") if m == "GET" else (204, None, "")))
    HR.dns_sync = lambda *a, **k: (True, "x")
    c11 = {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY}
    st11 = {}
    (ip11, ch11), e11, out11 = quiet(HR.ip_sync_step, c11, HR.cfg_of(c11), st11, IP1, None, 1700000000)
    ck("UPnP trả IP KHÁC (máy lạ giả modem) → IP ghi lên cloud_relay vẫn là IP HTTPS; IP giả không đi đâu",
       e11 is None and ch11 is True and ip11 == IP2 and [x[2] for x in _pp if x[0] == "PATCH"] == [{"addr": IP2, "direct_host": IP2}]
       and SPOOF not in json.dumps(_pp) and not _up_calls, (_pp, _up_calls))
    _pp.clear()
    HR.cf_trace_ip = lambda *a, **k: None
    (ip12, ch12), e12, _ = quiet(HR.ip_sync_step, c11, HR.cfg_of(c11), {}, IP1, None, 1700000060)
    ck("HTTPS hỏng (cả 1.1.1.1 lẫn 1.0.0.1) mà UPnP vẫn trả IP → GIỮ IP cũ, không ghi gì (không PATCH, không bật lại cbturn)",
       e12 is None and (ip12, ch12) == (IP1, False) and not [x for x in _pp if x[0] == "PATCH"] and not _up_calls, (ip12, ch12, _pp))
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)

nd = [HR.nat_diag(IP2, IP2), HR.nat_diag(IP2, "100.64.7.8"), HR.nat_diag(IP2, "192.168.1.1"), HR.nat_diag(IP2, SPOOF), HR.nat_diag(IP2, None), HR.nat_diag(None, IP2)]
ck("nat_diag: khớp → False · CGNAT (100.64/10) / NAT 2 lớp (IP nội bộ) / IP công khai khác → True kèm lời 'có thể CGNAT / NAT 2 lớp' · thiếu 1 phía → None · lời không chứa IP",
   [x[0] for x in nd] == [False, True, True, True, None, None] and "CGNAT — nhà mạng" in nd[1][1] and "modem nằm sau" in nd[2][1]
   and all("có thể CGNAT / NAT 2 lớp" in x[1] for x in nd[1:4]) and not any(re.search(HR.IP4_RX, x[1]) for x in nd), nd)

_saved = {k: getattr(HR, k) for k in ("tcp_open", "check_caddy_local", "stun_probe", "frps_gb_day", "sb", "upnp_wan_ip", "detect_public_ip", "detect_lan_ip", "WIN",
                                      "dns_check")}
_orig_gai = HR.socket.getaddrinfo
try:
    HR.WIN = False                                     # không đọc tường lửa / tác vụ thật của máy chạy bài thử
    HR.dns_check = lambda *a, **k: None                # 11/12j: không hỏi DoH thật
    HR.detect_lan_ip = lambda: LAN                     # 11/12j: không đọc IP LAN thật của máy chạy bài thử
    HR.tcp_open = lambda *a, **k: True
    HR.check_caddy_local = lambda *a, **k: (True, 60.0)
    HR.stun_probe = lambda *a, **k: 1.0
    HR.frps_gb_day = lambda *a, **k: 1.5
    HR.sb = lambda c, m, q, body=None, prefer=None: (200, [dict(PL, id=1)], "") if "id=eq.1" in q else (204, None, "")
    _up_calls.clear()
    HR.upnp_wan_ip = lambda *a, **k: (_up_calls.append(1) or "100.64.7.8")
    st13 = {}
    s1 = HR.health_step({"MAY_CHINH": "1"}, cfg_def, PL, st13, now=1700001000, pub_ip=IP2)
    s2 = HR.health_step({"MAY_CHINH": "1"}, cfg_def, PL, st13, now=1700001300, pub_ip=IP2)
    s3 = HR.health_step({"MAY_CHINH": "1"}, cfg_def, PL, st13, now=1700001000 + HR.NAT_EVERY, pub_ip=IP2)
    ck("stat.nat_warn = True khi IP WAN modem lệch IP HTTPS · hỏi UPnP tối đa 1 lần / 30 phút · stat không chứa IP",
       s1["nat_warn"] is True and s2["nat_warn"] is True and len(_up_calls) == 2 and s3["nat_warn"] is True
       and not re.search(HR.IP4_RX, json.dumps([s1, s2, s3])) and not re.search(HR.IP4_RX, json.dumps(st13)), (s1, _up_calls, st13))
    HR.detect_public_ip = lambda: IP2
    HR.detect_lan_ip = lambda: LAN
    HR.socket.getaddrinfo = lambda *a, **k: [(2, 1, 6, "", (IP2, 0))]
    rc14, e14, out14 = quiet(HR.cmd_check, {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY})
    ck("check: in dòng ⚠ NAT 'có thể CGNAT / NAT 2 lớp' khi lệch · IP nhà / IP WAN modem đều đã che",
       e14 is None and "⚠ NAT:" in out14 and "có thể CGNAT / NAT 2 lớp" in out14 and IP2 not in out14 and "100.64.7.8" not in out14
       and "IP nhà (HTTPS Cloudflare): 198.51.x.x" in out14, out14[-900:])
finally:
    HR.socket.getaddrinfo = _orig_gai
    for k, v in _saved.items():
        setattr(HR, k, v)


def run_setup(sb_fn, win=False, http_fn=None, prep=None, ps_out=""):
    """cmd_setup với web / GitHub / Windows giả (như mục 7) → (rc, lỗi, stdout, lệnh run2 + ps + tải theo thứ tự, thư mục gốc giả).
       prep(home) chạy trước setup (VD cài sẵn exe / sổ mã kiểm giả) · ps_out = PowerShell giả trả (VD SID chủ thư mục)."""
    keys = ("sb", "http_get", "run2", "ps", "task_create", "is_admin", "detect_public_ip", "detect_lan_ip", "lock_secret_acl", "cf", "upnp_wan_ip",
            "ensure_cbturn", "WIN")
    saved = {k: getattr(HR, k) for k in keys}
    calls = []
    home_s = tempfile.mkdtemp(prefix="hr1112i-setup2-")
    try:
        HR.set_home(home_s)
        if prep:
            prep(home_s)
        HR.WIN = win
        HR.sb = sb_fn
        HR.http_get = lambda url, *a, **k: (calls.append("GET " + url) or (http_fn or fake_http)(url, *a, **k))
        HR.run2 = lambda cmd, t=30: (calls.append(" ".join(str(x) for x in cmd)) or (0, "valid"))
        HR.ps = lambda script, t=90: (calls.append("PS " + script) or (0, ps_out))
        HR.task_create = lambda script_path=None: True
        HR.is_admin = lambda: True
        HR.detect_public_ip = lambda: IP1
        HR.detect_lan_ip = lambda: LAN
        HR.lock_secret_acl = lambda p: True
        HR.cf = lambda *a, **k: {"success": True, "result": []}
        HR.upnp_wan_ip = lambda *a, **k: None
        HR.ensure_cbturn = lambda c=None, hr_dir=None, local_cands=None: saved["ensure_cbturn"](c, hr_dir, [cbturn_exe])
        rc_, err_, out_ = quiet(HR.cmd_setup, {"MAY_CHINH": "1", "SUPABASE_URL": "https://ex.invalid", "SUPABASE_SERVICE_KEY": SB_KEY})
        return rc_, err_, out_, calls, home_s
    finally:
        for k, v in saved.items():
            setattr(HR, k, v)


print("12. setup chạy lại: dòng id=2 đã có → chỉ PATCH trường kỹ thuật, GIỮ NGUYÊN enabled / prio / nodes / label admin đã đặt")
EXIST = dict(PL, id=2, enabled=True, kind="home", prio=5, nodes="23", label="Nhà mới", host="h1.cloudblue.vn", addr=IP2, direct_host=IP2, token=TOK, stat={"ok": True})
_wrote = []


def sb_exist(c, method, q, body=None, prefer=None):
    if method == "GET" and "id=eq.1" in q:
        return 200, [dict(PL, id=1)], ""
    if method == "GET" and "id=eq.2" in q:
        return 200, [dict(EXIST)], ""
    if method in ("PATCH", "POST"):
        _wrote.append((method, q, body))
        return 204, None, ""
    return 200, [], ""


rc12, e12, out12, _, _ = run_setup(sb_exist)
pb12 = _wrote[0][2] if _wrote else {}
ck("PATCH cloud_relay?id=eq.2 (không POST) · KHÔNG gửi enabled / prio / nodes / label · vẫn ghi addr mới, mã cũ, kind home, host, frp_ver",
   e12 is None and rc12 == 0 and [x[:2] for x in _wrote] == [("PATCH", "cloud_relay?id=eq.2")] and not (set(HR.ADMIN_KEYS) & set(pb12))
   and set(HR.ADMIN_KEYS) == {"enabled", "prio", "nodes", "label"} and pb12.get("addr") == IP1 and pb12.get("direct_host") == IP1
   and pb12.get("token") == TOK and pb12.get("kind") == "home" and pb12.get("host") == "h1.cloudblue.vn" and pb12.get("frp_ver") == "0.72.0", (e12, _wrote))
ck("câu báo setup chạy lại: 'đã có — chỉ cập nhật trường kỹ thuật' · 'giữ nguyên Bật/Tắt … (đang BẬT)' · không lộ mã / IP",
   "đã có — chỉ cập nhật trường kỹ thuật" in out12 and "giữ nguyên Bật/Tắt" in out12 and "(đang BẬT)" in out12
   and TOK not in out12 and IP1 not in out12 and IP2 not in out12, out12[-700:])
p_new = HR.build_upsert_payload(PL, cfg_def, IP1, TOK)
ck("tạo lần đầu vẫn đủ: enabled=False · prio 10 · nodes None · label 'Nhà FPT' (mục 7 thử qua cmd_setup → POST)",
   p_new.get("enabled") is False and p_new.get("prio") == 10 and "nodes" in p_new and p_new["nodes"] is None and p_new.get("label") == "Nhà FPT", p_new)

print("13. Khoá quyền thư mục (icacls) · frps / caddy chỉ dùng lại khi khớp mã kiểm ghi lúc tải (không tin chuỗi -v)")
d13 = tempfile.mkdtemp(prefix="hr1112i-pin-")
_dl, _r2c = [], []
_saved = {k: getattr(HR, k) for k in ("http_get", "run2", "ps", "WIN")}
try:
    HR.http_get = lambda url, *a, **k: (_dl.append(url.rsplit("/", 1)[-1]) or fake_http(url, *a, **k))
    HR.run2 = lambda cmd, t=30: (_r2c.append(cmd) or (0, "frps version 0.72.0 · v2.11.9"))
    f1 = HR.ensure_frps("0.72.0", d13); n1 = len(_dl); pin1 = HR.pin_read(d13)
    HR.ensure_frps("0.72.0", d13); n2 = len(_dl)
    open(f1, "wb").write(b"EXE-GIA-van-in-dung-0.72.0")
    HR.ensure_frps("0.72.0", d13); n3 = len(_dl); body3 = open(f1, "rb").read()
    HR.pin_write(d13, "frps.exe", "0.71.0", pin1["frps.exe"]["sha256"])
    HR.ensure_frps("0.72.0", d13); n4 = len(_dl)
    HR.pin_clear(d13)
    HR.ensure_frps("0.72.0", d13); n5 = len(_dl)
    k1 = HR.ensure_caddy(HR.CADDY_VER, d13); m1 = len(_dl)
    HR.ensure_caddy(HR.CADDY_VER, d13); m2 = len(_dl)
    open(k1, "wb").write(b"CADDY-GIA")
    HR.ensure_caddy(HR.CADDY_VER, d13); m3 = len(_dl); body_c = open(k1, "rb").read()
    open(f1, "wb").write(b"EXE-GIA-2")
    HR.http_get = lambda url, *a, **k: (("0" * 64 + "  frp_0.72.0_windows_amd64.zip\n").encode() if "checksums" in url else fake_http(url, *a, **k))
    _, e_bad, _ = quiet(HR.ensure_frps, "0.72.0", d13)
    body_bad = open(f1, "rb").read()
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
ck("frps: lần đầu tải zip + mã kiểm chính thức → ghi sổ {ver, sha256 của frps.exe} · lần sau khớp sổ → KHÔNG tải · không bao giờ chạy `frps -v`",
   n1 == 2 and n2 == 2 and pin1.get("frps.exe") == {"ver": "0.72.0", "sha256": hashlib.sha256(b"FAKE-FRPS").hexdigest()} and not _r2c, (n1, n2, pin1, _r2c))
ck("exe bị thay (dù in đúng phiên bản) → tải lại + kiểm lại, trả bản thật · sổ ghi phiên bản khác / mất sổ (bản cài cũ) → tải lại",
   n3 == 4 and body3 == b"FAKE-FRPS" and n4 == 6 and n5 == 8, (n3, body3, n4, n5))
ck("caddy y hệt: tải → dùng lại → bị thay thì tải lại · mã kiểm GitHub lệch → dừng, KHÔNG thay exe, không ghi sổ",
   m1 == n5 + 2 and m2 == m1 and m3 == m1 + 2 and body_c == b"FAKE-CADDY" and isinstance(e_bad, HR.Stop) and "không khớp" in str(e_bad)
   and body_bad == b"EXE-GIA-2" and HR.pin_read(d13)["frps.exe"]["sha256"] == hashlib.sha256(b"FAKE-FRPS").hexdigest(), (m1, m2, m3, e_bad))

HRD, DATA = r"C:\blue\homerelay", r"C:\blue\homerelay\caddy-data"
_ic, _rc = [], {"v": 0}
_saved = {k: getattr(HR, k) for k in ("run2", "ps", "WIN")}
try:
    HR.WIN = True
    HR.run2 = lambda cmd, t=30: (_ic.append(list(cmd)) or (_rc["v"] if "/inheritance:r" in cmd else 0, ""))
    ok_acl = HR.lock_dir_acl(HRD, DATA)
    _rc["v"] = 5
    bad_acl = HR.lock_dir_acl(HRD, DATA)
    HR.ps = lambda script, t=90: (0, "S-1-5-21-1111-2222-3333-1001\r\n")
    own_user = HR.hr_locked_before(home)
    HR.ps = lambda script, t=90: (0, "S-1-5-32-544\r\n")
    own_adm = HR.hr_locked_before(home)
    own_none = HR.hr_locked_before(os.path.join(home, "khong-co"))
    HR.WIN = False
    _n_ic = len(_ic)
    ok_nowin = HR.lock_dir_acl(HRD, DATA)
finally:
    for k, v in _saved.items():
        setattr(HR, k, v)
ck("icacls HR: chủ = Administrators · bỏ thừa kế · SYSTEM + Administrators toàn quyền · Users chỉ đọc + chạy (RX) · gỡ Authenticated Users / Everyone",
   ok_acl is True and _ic[0] == ["icacls", HRD, "/setowner", "*S-1-5-32-544", "/T", "/C", "/Q"]
   and ["icacls", HRD, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX"] in _ic
   and ["icacls", HRD, "/remove:g", "*S-1-5-11", "*S-1-1-0"] in _ic, _ic[:5])
ck("icacls caddy-data (khoá riêng TLS): CHỈ SYSTEM + Administrators, gỡ cả Users · không lệnh nào ghép /T với /inheritance:r",
   ["icacls", DATA, "/inheritance:r", "/grant:r", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-544:(OI)(CI)F"] in _ic
   and ["icacls", DATA, "/remove:g", "*S-1-5-32-545", "*S-1-5-11", "*S-1-1-0"] in _ic
   and not any("/inheritance:r" in c and "/T" in c for c in _ic), _ic[:5])
ck("icacls lỗi → lock_dir_acl False (setup báo ⚠) · không phải Windows → không chạy gì · chủ thư mục là người dùng thường / chưa có thư mục → chưa từng khoá",
   bad_acl is False and ok_nowin is True and len(_ic) == _n_ic and own_user is False and own_adm is True and own_none is False,
   (bad_acl, own_user, own_adm, own_none))


def _plant(h):
    os.makedirs(os.path.join(h, "homerelay"), exist_ok=True)
    open(os.path.join(h, "homerelay", "frps.exe"), "wb").write(b"EXE-CAI-SAN")
    HR.pin_write(os.path.join(h, "homerelay"), "frps.exe", "0.72.0", hashlib.sha256(b"EXE-CAI-SAN").hexdigest())


def sb_new(c, method, q, body=None, prefer=None):
    if method == "GET" and "id=eq.1" in q:
        return 200, [dict(PL, id=1)], ""
    if method == "GET" and "id=eq.2" in q:
        return 200, [], ""
    return 201, None, ""


rc13, e13, out13, calls13, home13 = run_setup(sb_new, win=True, prep=_plant, ps_out="S-1-5-21-1111-2222-3333-1001")
i_acl = next((i for i, x in enumerate(calls13) if x.startswith("icacls") and "/inheritance:r" in x), 10 ** 6)
i_dl = next((i for i, x in enumerate(calls13) if x.startswith("GET ") and "frp_0.72.0_windows_amd64.zip" in x), -1)
hr13 = os.path.join(home13, "homerelay")
ck("setup (Windows): khoá quyền HR + caddy-data TRƯỚC khi tải exe · thư mục có sẵn do người dùng thường tạo (exe + sổ mã kiểm giả) → bỏ sổ, tải lại, thay exe thật",
   e13 is None and rc13 == 0 and 0 <= i_acl < i_dl and open(os.path.join(hr13, "frps.exe"), "rb").read() == b"FAKE-FRPS"
   and HR.pin_read(hr13)["frps.exe"]["sha256"] == hashlib.sha256(b"FAKE-FRPS").hexdigest()
   and any(x.startswith("icacls " + os.path.join(hr13, "caddy-data") + " /inheritance:r") for x in calls13), (e13, i_acl, i_dl, calls13[:8]))

print("14. Việc nhỏ: bỏ import thừa · ô máy chủ chuẩn hoá '23, 54' / '23 54' · VPS #1 không giới hạn máy chủ (web)")
hr_src = open(os.path.join(ROOT, "windows/homerelay.py"), encoding="utf-8").read()
ck("homerelay.py không còn import datetime (không dùng)", "datetime" not in hr_src)
_pn = [HR._parse_nodes_arg(x) for x in ("23,54", "23, 54", "23 54", " 23 ;54 ;23 ", "", None, "7")]
_pe = [err_of(HR._parse_nodes_arg, x) for x in ("abc", "123", "23,,x")]
ck("--nodes: '23, 54' / '23 54' / '23;54;23' → '23,54' (bỏ trùng) · trống → None (mọi máy chủ) · chữ / 3 chữ số → từ chối",
   _pn == ["23,54", "23,54", "23,54", "23,54", None, None, "7"] and all("--nodes không hợp lệ" in x for x in _pe), (_pn, _pe))
idx = open(os.path.join(ROOT, "blueroblox-site/index.html"), encoding="utf-8").read()
ck("web: ô Máy chủ áp dụng qua rlNormNodes (chuẩn hoá '23, 54' / '23 54') · VPS #1 khoá ô (dự phòng chung) · báo lỗi RELAY_R1_ALL dễ hiểu",
   "function rlNormNodes(raw)" in idx and r"split(/[\s,;]+/)" in idx and "tất cả (dự phòng chung)" in idx and "/RELAY_R1_ALL/.test(em)" in idx)

print(f"\nTổng kết test_1112i_homerelay: {OK}/{OK + FAIL} đạt")
sys.exit(0 if FAIL == 0 else 1)

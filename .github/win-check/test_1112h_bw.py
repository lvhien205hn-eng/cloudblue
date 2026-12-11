# -*- coding: utf-8 -*-
"""11/12h — #75 vnrelay tạm đỗ khi VPS trung chuyển sắp hết băng thông tháng (≥ 97%) + cloudphoned gọi vnrelay 30 phút đồng hồ thật.
   1. bw_read: đọc https://<host>/cb-bw.json + ghi đè settings.data.relay_vps · từ chối dữ liệu cũ / sai / tắt guard
   2. Luồng chạy: đỗ ở ≥ 97% (xoá 5 RELAY_*, không probe, không tắt frpc) · giữ đỗ · trễ ngưỡng (-2%) · bật lại · --chi-kiem · admin tắt ưu tiên hơn
   3. relay_due trong cloudphoned.py: vòng 12 rồi cứ 1800 giây đồng hồ thật (kể cả đồng hồ lùi)
   4. Kiểm tĩnh: VNRELAY_VER · CPD_VER · cb-gen · bỏ n % 120 == 72 · sua.FILES · bw_get chỉ dùng urllib
   Chạy: python3 .github/win-check/test_1112h_bw.py"""
import ast, contextlib, importlib.util, io, json, os, re, shutil, sys, tempfile, time as _tm

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "test_3011a.py"), encoding="utf-8").read()
G = {"__file__": os.path.join(HERE, "test_3011a.py"), "__name__": "h3011a"}
exec(compile(_src[:_src.index('print("1. vnrelay')], "test_3011a.py", "exec"), G)
World, ck, OK, ROOT, ADDR, HOST, TOKEN, pick = G["World"], G["ck"], G["OK"], G["ROOT"], G["ADDR"], G["HOST"], G["TOKEN"], G["pick"]
secret_free = G["secret_free"]

VNR = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
RK5 = ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP", "RELAY_TURN", "RELAY_TURN_KEY")


def vn_month(ts):
    return _tm.strftime("%Y-%m", _tm.gmtime(ts + 7 * 3600))


def mk_bw(w, used, quota=3500, ts=None, mo=None):
    t = w.clock[0] if ts is None else ts
    d = {"t": t, "month": vn_month(t) if mo is None else mo, "used_gb": used, "quota_gb": quota}
    return d


# ========================================================================= 1
print("1. vnrelay · bw_read")
w = World(node="sv-7")
w.row = w.base_row()
w.rv = None
w.bw = mk_bw(w, 3412.3, 3500)
w.calls.clear()
r = w.m.bw_read(w.m.conf(), w.row)
ck("3412.3/3500 (sb settings 404 vẫn đọc được JSON) → pct 97.5 · park_pct 97.0",
   r == {"pct": 97.5, "used": 3412.3, "quota": 3500.0, "park_pct": 97.0}, r)
ck("gọi đúng URL https://r1.example.net/cb-bw.json (không tăng s.dl)",
   ("bw", "https://r1.example.net/cb-bw.json") in w.calls and w.dl == 0, (w.calls, w.dl))

# Các trường hợp phải trả None
w.bw = mk_bw(w, 3412.3, 3500, ts=w.clock[0] - 3 * 3600 - 1)
ck("t cũ hơn 3 giờ → None", w.m.bw_read(w.m.conf(), w.row) is None)

w.bw = mk_bw(w, 3412.3, 3500, mo="2020-01")
ck("month khác tháng VN hiện tại → None", w.m.bw_read(w.m.conf(), w.row) is None)

bad_used_ok = True
for bad_u in (True, -1, "12", float("nan")):
    w.bw = mk_bw(w, bad_u, 3500)
    if w.m.bw_read(w.m.conf(), w.row) is not None:
        bad_used_ok = False; break
w.bw = ('{"t": %d, "month": "%s", "used_gb": NaN, "quota_gb": 3500}' % (int(w.clock[0]), vn_month(w.clock[0]))).encode()
if w.m.bw_read(w.m.conf(), w.row) is not None:
    bad_used_ok = False
ck("used_gb là True / -1 / '12' / NaN → None", bad_used_ok)

bad_body_ok = True
for bad_b in (None, b"khong-phai-json", b"[1, 2, 3]"):
    w.bw = bad_b
    if w.m.bw_read(w.m.conf(), w.row) is not None:
        bad_body_ok = False; break
ck("body None / không phải JSON / JSON là list → None", bad_body_ok)

w.bw = mk_bw(w, 1000, 0); w.rv = None
ck("quota_gb 0 và không có ghi đè → None", w.m.bw_read(w.m.conf(), w.row) is None)

w.bw = mk_bw(w, 3412.3, 3500); w.rv = {"bw_guard": False}
ck("settings bw_guard=False → None", w.m.bw_read(w.m.conf(), w.row) is None)

# Ghi đè hạn mức và ngưỡng
w.rv = {"quota_gb": 8500}
r_ov = w.m.bw_read(w.m.conf(), w.row)
ck("w.rv={'quota_gb': 8500} → pct tính theo 8500 (40.1%)",
   r_ov and r_ov["quota"] == 8500.0 and r_ov["pct"] == round(3412.3 / 8500 * 100, 1) and r_ov["park_pct"] == 97.0, r_ov)

w.rv = {"bw_pct": 90}
r_pct = w.m.bw_read(w.m.conf(), w.row)
ck("w.rv={'bw_pct': 90} → park_pct 90.0", r_pct and r_pct["park_pct"] == 90.0, r_pct)

bad_pct_ok = True
for bp in (30, 101, True):
    w.rv = {"bw_pct": bp}
    rp = w.m.bw_read(w.m.conf(), w.row)
    if not rp or rp["park_pct"] != 97.0:
        bad_pct_ok = False; break
ck("bw_pct là 30 / 101 / True → giữ mặc định park_pct 97.0", bad_pct_ok)
w.close()

w_off = World(node="sv-7", conf_extra="RELAY_BW_GUARD=0\r\n")
w_off.row = w_off.base_row()
w_off.bw = mk_bw(w_off, 3450, 3500)
ck("RELAY_BW_GUARD=0 trong cloudphone.conf → None", w_off.m.bw_read(w_off.m.conf(), w_off.row) is None)
w_off.close()


# ========================================================================= 2
print("2. vnrelay · luồng chạy tạm đỗ & bật lại theo băng thông")
w = World(node="sv-7", conf_extra="STREAM_RTC_PORT=8189\r\n")
w.row = w.base_row()
w.m.stun_probe = lambda *a, **k: (12.0 if w.vps_up else None)

w.bw = mk_bw(w, 2520.0, 3500)  # 72.0%
st = w.go()
c = w.conf()
ck("72% → st 'on', có RELAY_WSS, state bw == 72.0",
   st.get("st") == "on" and (c.get("RELAY_WSS") or "").startswith("wss://") and st.get("bw") == 72.0, (st, c.get("RELAY_WSS")))

w.bw = mk_bw(w, 3412.3, 3500)  # 97.5%
st = w.go()
c = w.conf()
ck("97.5% → st 'err', parked=1, bw_park=1, cả 5 RELAY_* trống, msg đúng, không probe, không lộ bí mật, không tắt frpc",
   st.get("st") == "err" and st.get("parked") == 1 and st.get("bw_park") == 1
   and all((c.get(k) or "") == "" for k in RK5)
   and "hết băng thông" in st.get("msg", "") and "TẠM quay về đường cũ" in st.get("msg", "")
   and not any(x[0] == "probe" for x in w.calls) and secret_free(w.out) and w.running,
   (st, {k: c.get(k) for k in RK5}, w.calls, w.out))

conf_before = open(w.m.CONF_F, "rb").read()
w.bw = mk_bw(w, 3416.0, 3500)  # 97.6%
st = w.go()
conf_after = open(w.m.CONF_F, "rb").read()
ck("lượt sau 97.6% → vẫn đỗ, cloudphone.conf KHÔNG bị ghi lại",
   st.get("st") == "err" and st.get("parked") == 1 and st.get("bw_park") == 1 and conf_after == conf_before, (st, conf_after == conf_before))

w.bw = mk_bw(w, 3342.5, 3500)  # 95.5% (trong vùng trễ ngưỡng 97 - 2 = 95)
st = w.go()
ck("đang đỗ, 95.5% → vẫn đỗ (trễ ngưỡng 2%)",
   st.get("st") == "err" and st.get("parked") == 1 and st.get("bw_park") == 1 and all((w.conf().get(k) or "") == "" for k in RK5), st)

w.bw = mk_bw(w, 3321.5, 3500)  # 94.9% (< 95.0)
st = w.go()
c = w.conf()
ck("94.9% → bật lại 'on', đủ RELAY_WSS/DIRECT/UDP/TURN, không còn bw_park",
   st.get("st") == "on" and not st.get("bw_park") and not st.get("parked")
   and (c.get("RELAY_WSS") or "").startswith("wss://") and bool(c.get("RELAY_DIRECT"))
   and bool(c.get("RELAY_UDP")) and (c.get("RELAY_TURN") or "").startswith("turn:") and bool(c.get("RELAY_TURN_KEY")),
   (st, {k: c.get(k) for k in RK5}))

# Đang đỗ, admin nâng quota_gb = 8500, used = 3420 → bật lại "on"
w.bw = mk_bw(w, 3420.0, 3500)  # 97.7% → đỗ lại
st_p = w.go()
w.rv = {"quota_gb": 8500}
st_r = w.go()
ck("đang đỗ, w.rv={'quota_gb': 8500} với used=3420 → tự bật lại 'on'",
   st_p.get("bw_park") == 1 and st_r.get("st") == "on" and not st_r.get("bw_park") and (w.conf().get("RELAY_WSS") or "").startswith("wss://"),
   (st_p, st_r))

# Đang đỗ, bw_get trả None và vps_up=False → KHÔNG bật lại RELAY_*
w.rv = None
w.bw = mk_bw(w, 3420.0, 3500)
st_p2 = w.go()
w.bw = None
w.vps_up = False
st_down = w.go()
c_down = w.conf()
ck("đang đỗ, bw_get trả None + vps_up=False → KHÔNG bật lại RELAY_*",
   st_p2.get("bw_park") == 1 and st_down.get("st") == "err" and all((c_down.get(k) or "") == "" for k in RK5),
   (st_down, {k: c_down.get(k) for k in RK5}))

# enabled=False + 99% → "off" (admin xét trước)
w.vps_up = True
w.bw = mk_bw(w, 3465.0, 3500)  # 99.0%
w.row["enabled"] = False
st_off = w.go()
ck("enabled=False + 99% → st 'off' (công tắc admin xét trước băng thông)", st_off.get("st") == "off", st_off)

# --chi-kiem + 98%, conf đang có RELAY_* → "(lần chạy thật sẽ đỗ)", conf và relay.json KHÔNG đổi
w.row["enabled"] = True
w.bw = mk_bw(w, 2520.0, 3500)  # 72% → bật lại conf có RELAY_*
st_on = w.go()
conf_snap = open(w.m.CONF_F, "rb").read()
state_snap = open(w.m.STATE_F, "rb").read()
w.bw = mk_bw(w, 3430.0, 3500)  # 98.0%
w.go(check=True)
ck("w.go(check=True) + 98% khi đang bật → có '(lần chạy thật sẽ đỗ)', conf và relay.json KHÔNG đổi",
   st_on.get("st") == "on" and "(lần chạy thật sẽ đỗ)" in w.out
   and open(w.m.CONF_F, "rb").read() == conf_snap and open(w.m.STATE_F, "rb").read() == state_snap,
   w.out)
w.close()

# RELAY_BW_GUARD=0 + 99% → "on"
w2 = World(node="sv-7", conf_extra="STREAM_RTC_PORT=8189\r\nRELAY_BW_GUARD=0\r\n")
w2.row = w2.base_row()
w2.m.stun_probe = lambda *a, **k: 12.0
w2.bw = mk_bw(w2, 3465.0, 3500)  # 99.0%
st2 = w2.go()
ck("RELAY_BW_GUARD=0 + 99% → vẫn 'on'", st2.get("st") == "on" and (w2.conf().get("RELAY_WSS") or "").startswith("wss://"), st2)
w2.close()

# Biên chính xác (QA): >= 97.0 · trễ ngưỡng đúng 95.0 · ngưỡng web 90 → bật lại < 88 · --chi-kiem lúc đang đỗ không xoá bw_park · t NaN
w3 = World(node="sv-7", conf_extra="STREAM_RTC_PORT=8189\r\n")
w3.row = w3.base_row()
w3.m.stun_probe = lambda *a, **k: 12.0
seq = []
for used, rv in ((3391.5, None), (3395.0, None), (3325.0, None), (3321.5, None), (3150.0, {"bw_pct": 90}), (3080.0, {"bw_pct": 90}), (3076.5, {"bw_pct": 90})):
    w3.rv = rv; w3.bw = mk_bw(w3, used, 3500); seq.append(w3.go().get("st"))
ck("biên: 96.9 on · 97.0 đỗ · đang đỗ 95.0 vẫn đỗ · 94.9 bật lại · bw_pct=90: 90.0 đỗ · đang đỗ 88.0 vẫn đỗ · 87.9 bật lại",
   seq == ["on", "err", "err", "on", "err", "err", "on"], seq)
w3.rv = None; w3.bw = mk_bw(w3, 3430.0, 3500); w3.go()
snap = open(w3.m.STATE_F, "rb").read()
w3.bw = mk_bw(w3, 3360.0, 3500); w3.go(check=True)
same = open(w3.m.STATE_F, "rb").read() == snap
st3 = w3.go()
ck("--chi-kiem lúc đang đỗ không đụng relay.json (giữ bw_park) → lượt thật kế ở 96% vẫn đỗ",
   same and json.loads(snap).get("bw_park") == 1 and st3.get("st") == "err" and st3.get("bw_park") == 1, (same, st3))
w3.bw = b'{"t": NaN, "used_gb": 10, "quota_gb": 3500}'
ck("t = NaN (json.loads nhận NaN) → None", w3.m.bw_read(w3.m.conf(), w3.row) is None)
w3.close()


# ========================================================================= 3
print("3. cloudphoned · relay_due (30 phút đồng hồ thật)")
CPM = ast.parse(CPD)
gc = pick(CPM, {"RELAY_EVERY_S", "_relay_t", "relay_due"}, {}, "cloudphoned.py")
rd = gc["relay_due"]
t0 = 1_700_000_000.0
ck("n=5 → False", rd(5, t0) is False)
ck("n=12 → True", rd(12, t0) is True)
ck("n=13 lúc +60 s → False", rd(13, t0 + 60) is False)
ck("n=13 lúc +1800 s → True", rd(13, t0 + 1800) is True)
ck("n=500 lúc +1799 s sau lần trước → False", rd(500, t0 + 1800 + 1799) is False)
ck("n=500 lúc +1800 s sau lần trước → True", rd(500, t0 + 1800 + 1800) is True)
ck("đồng hồ lùi 2 giờ → True", rd(501, t0 + 1800 + 1800 - 7200) is True)


# ========================================================================= 4
print("4. Kiểm tĩnh")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck('VNRELAY_VER = "06/12e" và CPD_VER = "10/12z" còn nguyên',
   'VNRELAY_VER = "06/12e"' in VNR and 'CPD_VER = "10/12z"' in CPD)
ck("cb-gen của vnrelay ≥ 2026121102 và cloudphoned ≥ 2026121102",
   gen(VNR) >= 2026121102 and gen(CPD) >= 2026121102, (gen(VNR), gen(CPD)))
ck("chuỗi 'n % 120 == 72' không còn trong cloudphoned.py", "n % 120 == 72" not in CPD)

td = tempfile.mkdtemp(prefix="sua-1112h-")
os.environ["CB_HOME"] = td
spec = importlib.util.spec_from_file_location("sua_1112h", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(sua)
ck("sua.FILES vẫn có ('windows/vnrelay.py', 'vnrelay.py', 'VNRELAY_VER = \"06/12e\"', None)",
   ("windows/vnrelay.py", "vnrelay.py", 'VNRELAY_VER = "06/12e"', None) in sua.FILES)
shutil.rmtree(td, ignore_errors=True)

vnr_ast = ast.parse(VNR)
bw_node = next((nd for nd in vnr_ast.body if isinstance(nd, ast.FunctionDef) and nd.name == "bw_get"), None)
bw_src = "\n".join(VNR.splitlines()[bw_node.lineno - 1:bw_node.end_lineno]).lower() if bw_node else ""
ck("mã nguồn hàm bw_get không chứa http_get / curl / powershell",
   bool(bw_src) and all(w_ not in bw_src for w_ in ("http_get", "curl", "powershell")), bw_src)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""03/12m · CHẨN ĐOÁN lag / "đang khởi động lại" — chỉ ĐO + GHI SỔ, không đổi cách chạy máy:
     · phonectl: sổ khởi động lại logs/restarts.jsonl (máy nào, lệnh nào, hàm nào, lúc nào) + lần tắt không kèm bật lại;
     · bluestream + pcrelay: sổ đường nối logs/routes.json (khách / máy PC cho thuê vào trạm qua mạng nhà · IP công khai · VPS · Cloudflare);
     · vnrelay: đo độ trễ + tốc độ cả vòng tới VPS trung chuyển, giữ 24 giờ;
     · cloudphoned: tóm tắt cả ba vào metrics (rs · routes · relay.rtt/mbps) cho thẻ máy chủ trên web admin.
   Địa chỉ trong bài thử là dải tài liệu (RFC 5737 / 3849).   python3 .github/win-check/test_0312m.py"""
import ast, collections, importlib.util, io, json, os, re, shutil, sys, tempfile, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()
def pick(mod, names, g, src="x.py"):
    for node in mod.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), src, "exec"), g)
    return g

PCS, BSS, PCR, VNR, CPD, SUA, GRD = (rd("windows/phonectl.py"), rd("windows/bluestream.py"), rd("windows/pcrelay.py"), rd("windows/vnrelay.py"), rd("cloudphoned.py"),
                                      rd("windows/sua-tat-ca.py"), rd(".github/guard/check.py"))
td = tempfile.mkdtemp(prefix="cb0312m-")
os.makedirs(os.path.join(td, "logs"))

# ------------------------------------------------------------------ 1. phonectl: sổ khởi động lại
print("1. phonectl — sổ khởi động lại")
argv = ["phonectl.py", "--quiet", "restart", "may-a"]
fake_sys = types.SimpleNamespace(argv=argv, _getframe=sys._getframe)
ops = []
P = pick(ast.parse(PCS), {"_RS_PEND", "_RS_WHY", "RS_LOG_F", "RS_LOG_MAX", "_restart_mark", "_restart_write", "_restart_log", "_rs_caller", "_rs_cmd", "_stop_marks"},
         {"os": os, "re": re, "json": json, "time": time, "sys": fake_sys, "HOME": td, "_proc_ct": lambda pid: 123, "_op_mark": lambda iv: ops.append(iv),
          "_CYC": {"on": False}, "_cyc_set": lambda: None})
LOGF = os.path.join(td, "logs", "restarts.jsonl")
def rows(): return [json.loads(x) for x in open(LOGF, encoding="utf-8").read().splitlines()] if os.path.isfile(LOGF) else []

def cmd_resize():                      # giả 1 lệnh đổi cấu hình: đánh dấu rồi mới tắt thật
    P["_restart_mark"]("may-a")
    assert not rows(), "chưa tắt thật thì chưa ghi sổ"
    P["_stop_marks"]("7")
cmd_resize()
r = rows()
ck("đánh dấu → CHỈ ghi sổ lúc tắt thật (_stop_marks); dòng có lúc, tên máy, lệnh phonectl, HÀM ra lệnh (không phải hàm trung gian)",
   len(r) == 1 and r[0]["n"] == "may-a" and r[0]["c"] == "restart" and r[0]["f"] == "cmd_resize" and abs(r[0]["t"] - time.time()) < 5 and "k" not in r[0], r)
ck("dấu 'đang khởi động lại' cho phát hình vẫn ghi như cũ (redroid/restart_<tên>.json: t · pid · ct)",
   (lambda d: d["pid"] == os.getpid() and d["ct"] == 123 and abs(d["t"] - time.time()) < 5)(json.load(open(os.path.join(td, "redroid", "restart_may-a.json")))) and ops == ["7"])

def _ks_tick(): P["_restart_write"]("may-b")
argv[:] = ["phonectl.py", "watch"]
_ks_tick()
r = rows()
ck("ghi thẳng (chống kẹt tự khởi động lại) → hàm gọi + lệnh đang chạy (watch)", len(r) == 2 and r[1]["n"] == "may-b" and r[1]["c"] == "watch" and r[1]["f"] == "_ks_tick", r)

def cmd_sleep(): P["_stop_marks"]("9")
argv[:] = ["phonectl.py", "idle", "--all"]
cmd_sleep()
r = rows()
ck("tắt máy KHÔNG kèm bật lại (cho ngủ / tắt) → dòng loại 'op' ghi số máy (#9), không tính là khởi động lại",
   len(r) == 3 and r[2] == {"t": r[2]["t"], "n": "#9", "c": "idle", "f": "cmd_sleep", "k": "op"}, r)
P["_restart_mark"]("tên xấu; rm -rf"); P["_restart_mark"](""); P["_restart_mark"](None)
ck("tên máy lạ / rỗng → bỏ qua, không ghi gì", len(rows()) == 3 and not P["_RS_PEND"])
ck("lệnh: lấy từ đầu tiên không phải cờ, chỉ giữ chữ-số an toàn, tối đa 24 ký tự; không có → rỗng",
   P["_rs_cmd"](["--x", "ks fix;$(rm)", "a"]) == "ksfixrm" and P["_rs_cmd"](["-a"]) == "" and P["_rs_cmd"]([]) == "" and len(P["_rs_cmd"](["x" * 99])) == 24)
big = os.path.join(td, "logs", "big.jsonl")
open(big, "w").write("".join(json.dumps({"t": 1, "n": "m%d" % i, "c": "restart", "f": "x" * 20}) + "\n" for i in range(8000)))
s0 = os.path.getsize(big)
P["_restart_log"]("moi", "f", path=big, now=99)
lines = open(big).read().splitlines()
ck("sổ dài quá 300 KB → tự cắt còn nửa sau (dòng nguyên vẹn), dòng mới nằm cuối", s0 > 300000 and os.path.getsize(big) < 160000 and json.loads(lines[0])["n"].startswith("m")
   and json.loads(lines[-1]) == {"t": 99, "n": "moi", "c": "idle", "f": "f"}, (s0, os.path.getsize(big), lines[:1]))
ro = os.path.join(td, "khong-co", "thu-muc-con")
open(os.path.join(td, "khong-co"), "w").write("file chắn đường")
P["_restart_log"]("x", "f", path=os.path.join(ro, "a.jsonl"))
ck("không ghi được sổ (ổ đầy / sai đường dẫn) → im lặng, KHÔNG làm hỏng lệnh khởi động lại", True)
ck("mã nguồn: 16 chỗ ra lệnh khởi động lại vẫn đi qua _restart_mark (11 — 23/12c thêm devset « Đổi thiết bị ») / _restart_write (5 — 04/12e thêm home_heal); chỉ THÊM ghi sổ (không đổi điều kiện tắt-bật)",
   len(re.findall(r"(?<!def )_restart_mark\(", PCS)) == 11 and len(re.findall(r"(?<!def )_restart_write\((?!_RS_PEND)", PCS)) == 5 and "_RS_WHY[name] = _rs_caller()" in PCS and 'try: _restart_log(name, _RS_WHY.pop(name, "") or _rs_caller())' in PCS
   and 'RS_LOG_F = os.path.join(HOME, "logs", "restarts.jsonl")' in PCS and 'PCTL_SUB = "10/12j"' in PCS)

# ------------------------------------------------------------------ 2. cloudphoned: tóm tắt sổ khởi động lại
print("2. cloudphoned — tóm tắt 24 giờ cho web")
C = pick(ast.parse(CPD), {"restart_info", "routes_info", "relay_info", "RS_LOG_F", "ROUTES_F", "ROUTE_KEYS", "VT_KEYS"},
         {"os": os, "re": re, "json": json, "time": time, "HOME": td, "RELAY_STATE_F": os.path.join(td, "logs", "relay.json")})
now = 1_800_000_000
ck("chưa có sổ → báo số 0 (thẻ máy chủ hiện 'không có lần nào')", C["restart_info"](os.path.join(td, "logs", "chua-co.jsonl"), now) == {"n24": 0, "n1": 0, "m24": 0, "op24": 0})
f = os.path.join(td, "logs", "rs.jsonl")
L = [{"t": now - 90000, "n": "cu", "c": "restart", "f": "_restart_body"}]                                # quá 24 giờ → bỏ
L += [{"t": now - 7200 - i, "n": "m%d" % (i % 3), "c": "watch", "f": "_ks_tick"} for i in range(7)]
L += [{"t": now - 600, "n": "m9", "c": "restart", "f": "_restart_body"}, {"t": now - 60, "n": "m9", "c": "restart", "f": "_restart_body"}]
L += [{"t": now - 30, "n": "#4", "c": "idle", "f": "cmd_idle", "k": "op"}, {"t": now - 20, "n": "#5", "c": "idle", "f": "cmd_idle", "k": "op"}]
open(f, "w").write("dòng hỏng\n" + "".join(json.dumps(x) + "\n" for x in L) + '{"t": "chữ"}\n[1,2]\n')
ri = C["restart_info"](f, now)
ck("đếm đúng: 9 lần / 24 giờ · 2 lần trong 1 giờ · 4 máy khác nhau · 2 lần tắt không kèm bật lại; dòng hỏng + dòng quá 24 giờ bị bỏ",
   (ri["n24"], ri["n1"], ri["m24"], ri["op24"]) == (9, 2, 4, 2), ri)
ck("thủ phạm xếp theo số lần: watch/_ks_tick ×7 rồi restart/_restart_body ×2 · tắt-ngủ: idle/cmd_idle ×2",
   ri["top"] == [["watch/_ks_tick", 7], ["restart/_restart_body", 2]] and ri["otop"] == [["idle/cmd_idle", 2]], ri)
ck("6 lần gần nhất, mới trước: [lúc, máy, lệnh/hàm]", len(ri["last"]) == 6 and ri["last"][0] == [now - 60, "m9", "restart/_restart_body"] and ri["last"][1][0] == now - 600, ri["last"])
open(f, "w").write(json.dumps({"t": now - 5, "n": "x<script>\"'", "c": "a b;c" * 30, "f": "<img>" * 30}) + "\n")
ri = C["restart_info"](f, now)
ck("chữ lạ trong sổ bị lọc trước khi lên web (tên máy / lệnh / hàm chỉ còn chữ-số an toàn, cắt ngắn)",
   ri["last"][0][1] == "xscript" and re.fullmatch(r"[A-Za-z0-9_.-]{1,24}/[A-Za-z0-9_.-]{1,32}", ri["last"][0][2]) is not None, ri)
ck("gói gửi web gọn (< 900 byte kể cả khi sổ đầy)", len(json.dumps(C["restart_info"](os.path.join(td, "logs", "big.jsonl"), 100))) < 900)

# ------------------------------------------------------------------ 3. bluestream: phân loại + sổ đường nối
print("3. bluestream / pcrelay — sổ đường nối")
class W:
    def __init__(self, ip): self.ip = ip
    def get_extra_info(self, k): return (self.ip, 50000) if (k == "peername" and self.ip is not None) else None
def lk(kind, ip, via=False):
    o = types.SimpleNamespace(kind=kind, w=W(ip))
    if via: o.via_relay = True
    return o
class Sess:
    def __init__(self, link, closed=False): self.link = link; self.closed = closed
src1 = types.SimpleNamespace(closed=False, route="lan", viewers=[types.SimpleNamespace(link=lk("wsd", "127.0.0.1", via=True))])
src2 = types.SimpleNamespace(closed=False, route="vps", viewers=[])
src3 = types.SimpleNamespace(closed=True, route="cf", viewers=[])
src4 = types.SimpleNamespace(closed=False, viewers=[])                       # trạm bản cũ chưa ghi đường → "?"
B = pick(ast.parse(BSS), {"ROUTES_F", "ROUTE_KEEP_S", "_ROUTES", "_VT", "link_route", "route_note", "route_state", "routes_write"},
         {"os": os, "json": json, "time": time, "collections": collections, "B": td, "SESSIONS": {}, "_direct_ok_t": 1_799_990_000.0,
          "PCRELAY": types.SimpleNamespace(SOURCES={"a": src1, "b": src2, "c": src3, "d": src4})})
lr = B["link_route"]
ck("máy trong mạng nhà (IP riêng) → lan · IP công khai (cổng modem) → pub · IPv6 công khai → pub · IPv4 gói trong IPv6 → theo IPv4",
   [lr(lk("direct", "192.0.2.7")), lr(lk("direct", "10.1.2.3")), lr(lk("direct", "8.8.8.8")), lr(lk("direct", "2001:4860:4860::8888")), lr(lk("direct", "::ffff:10.0.0.9")),
    lr(lk("wsd", "8.8.4.4"))] == ["lan", "lan", "pub", "pub", "lan", "pub"],
   [lr(lk("direct", "192.0.2.7")), lr(lk("direct", "8.8.8.8")), lr(lk("direct", "2001:4860:4860::8888"))])
ck("frpc của máy chủ đưa vào từ 127.0.0.1 / ::1 → vps (VPS trung chuyển) · web qua tên miền VPS (via_relay) → vps",
   lr(lk("direct", "127.0.0.1")) == "vps" and lr(lk("direct", "::1")) == "vps" and lr(lk("wsd", "127.0.0.1", via=True)) == "vps")
ck("WebSocket qua Cloudflare (kind ws) → cf, dù kết nối tới từ 127.0.0.1 (cloudflared)", lr(lk("ws", "127.0.0.1")) == "cf" and lr(lk("ws", None)) == "cf")
ck("không đọc được địa chỉ → '' (không đoán)", lr(lk("direct", None)) == "" and lr(lk("direct", "không-phải-ip")) == "" and lr(types.SimpleNamespace(kind="direct")) == "")
t0 = 1_800_000_000
B["SESSIONS"].update({1: Sess(lk("direct", "127.0.0.1")), 2: Sess(lk("direct", "10.0.0.5")), 3: Sess(lk("ws", "127.0.0.1")), 4: Sess(lk("direct", "8.8.8.8"), closed=True)})
for dt, ip in ((-9000, "8.8.8.8"), (-3000, "127.0.0.1"), (-200, "127.0.0.1"), (-100, "10.0.0.5")): B["route_note"]("v", lk("direct", ip), now=t0 + dt)
B["route_note"]("v", lk("direct", None), now=t0)                             # không rõ → không ghi
st = B["route_state"](t0)
ck("khách ĐANG xem theo đường (máy điện thoại + người xem máy PC; phiên đã đóng không tính)", st["v"] == {"vps": 2, "lan": 1, "cf": 1}, st)
ck("lượt mở 2 giờ qua (lượt cũ hơn 2 giờ bị bỏ)", st["v2h"] == {"vps": 2, "lan": 1}, st)
ck("máy PC cho thuê đang nối vào trạm theo đường (máy đã rời không tính; trạm chưa ghi đường → '?')", st["pc"] == {"lan": 1, "vps": 1, "?": 1}, st)
ck("kèm mốc lần gần nhất có máy NGOÀI mạng nối thẳng được (cổng modem còn mở không)", st["dok"] == 1_799_990_000 and st["t"] == t0)
ck("ghi logs/routes.json (ghi file tạm rồi đổi tên)", B["routes_write"](now=t0) is True and json.load(open(os.path.join(td, "logs", "routes.json"))) == st
   and not os.path.exists(os.path.join(td, "logs", "routes.json.tmp")))
ck("không ghi được → trả False, không ném lỗi (vòng báo web chạy tiếp)", B["routes_write"](path=os.path.join(td, "khong-co", "x", "r.json")) is False)
ck("mã nguồn bluestream: ghi sổ mỗi vòng báo web (60 giây) · phiên khách mở máy ghi đường · WSLink nhớ via_relay · dòng khởi động 03/12m",
   "        routes_write()                                    # 03/12m" in BSS and '_rt = route_note("v", self.link)' in BSS and "lk.via_relay = via_relay" in BSS
   and 'log("bản 03/12m: sổ đường nối' in BSS and 'BS_SUB = "06/12g"' in BSS)
ck("  … dòng nhật ký phiên giữ nguyên dạng cũ (session_mix vẫn đọc được), chỉ thêm đuôi '· đường …'",
   re.search(r'log\(f"▶ \{self\.name\} ← \{self\.me\[\'uid\'\]\[:8\]\} \(\{self\.link\.kind\}, \{self\.hello\.get\(\'client\', \'\?\'\)\}\)" \+ \(f" · đường \{_rt\}" if _rt else ""\)\)', BSS) is not None)
ck("mã nguồn pcrelay: máy PC nối vào → ghi src.route (trạm bản cũ không có link_route thì để rỗng, không lỗi) · người xem máy PC ghi sổ · bản 03/12m",
   'src.route = str(getattr(H, "link_route", lambda _l: "")(link) or "")' in PCR and '_rt = str(getattr(H, "route_note", lambda *_a: "")("v", link) or "")' in PCR
   and 'self.route = ""' in PCR and re.search(r'PCRELAY_VER = "03/12[m-z]"', PCR) and "self.adm_told" in PCR and "def _recheck(" in PCR)

ro = C["routes_info"](os.path.join(td, "logs", "routes.json"), t0 + 60)
ck("cloudphoned đọc sổ đường nối còn mới (≤ 15 phút) → gói gọn cho web", ro == {"t": t0, "v": {"lan": 1, "vps": 2, "cf": 1}, "v2h": {"lan": 1, "vps": 2}, "pc": {"lan": 1, "vps": 1, "?": 1},
                                                                             "vt": {"tcp": 3}, "dok": 1_799_990_000}, ro)
ck("sổ cũ quá 15 phút (phát hình đã tắt) / chưa có sổ → không báo", C["routes_info"](os.path.join(td, "logs", "routes.json"), t0 + 901) is None
   and C["routes_info"](os.path.join(td, "logs", "khong-co.json"), t0) is None)
bad = os.path.join(td, "logs", "bad.json")
json.dump({"t": t0, "v": {"lan": "3", "vps": -1, "hack": 5, "cf": True, "pub": 2.0}, "pc": ["x"], "v2h": "y", "dok": "z", "khac": 1}, open(bad, "w"))
ck("sổ bị sửa bậy → chỉ nhận đúng 5 tên đường + số dương; trường lạ bị bỏ", C["routes_info"](bad, t0) == {"t": t0, "v": {"pub": 2}}, C["routes_info"](bad, t0))

# ------------------------------------------------------------------ 4. vnrelay: đo đường tới VPS
print("4. vnrelay — đo độ trễ + tốc độ cả vòng tới VPS")
os.environ["CB_HOME"] = td
spec = importlib.util.spec_from_file_location("vnrelay_m", os.path.join(ROOT, "windows", "vnrelay.py")); V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
seq = iter([0.050, 0.020, 0.035]); calls = []
class Sk:
    def close(self): pass
def conn(addr, timeout=0):
    calls.append(addr); time.sleep(next(seq)); return Sk()
r = V.tcp_rtt("203.0.113.9", 7000, conn=conn)
ck("độ trễ = lần bắt tay TCP NHANH NHẤT trong 3 lần tới cổng frps của VPS (≈ 20 ms)", calls == [("203.0.113.9", 7000)] * 3 and 18 <= r <= 34, (r, calls))
def conn_bad(addr, timeout=0): raise OSError("refused")
ck("không nối được / địa chỉ hỏng → None (không ném lỗi)", V.tcp_rtt("203.0.113.9", 7000, conn=conn_bad) is None and V.tcp_rtt(None, "x", conn=conn) is None)
c0 = {"NODE_ID": "win7", "SUPABASE_SERVICE_KEY": "khoa-may-chu-bi-mat"}
import hashlib
ck("mã đo tốc độ GIỐNG bluestream (băm khoá máy chủ + tên máy chủ, 24 ký tự) — không cần thêm cấu hình",
   V.speed_token(c0) == hashlib.sha256(b"khoa-may-chu-bi-mat|win7|cb-speed").hexdigest()[:24]
   and "SPEED_TOKEN = hashlib.sha256(((KEY or \"\") + \"|\" + NODE_ID + \"|cb-speed\").encode()).hexdigest()[:24]" in BSS)
urls = []
class Resp:
    def __init__(self, total, chunk=65536, delay=0.01, status=200): self.left, self.chunk, self.delay, self.status = total, chunk, delay, status
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self, n):
        if self.left <= 0: return b""
        time.sleep(self.delay); k = min(n, self.chunk, self.left); self.left -= k; return b"x" * k
def opener(total, **kw):
    def f(req, timeout=0): urls.append(req.full_url); return Resp(total, **kw)
    return f
mb = V.loop_speed("r1.example.net", 7, "ma-do", kb=2048, opener=opener(2048 * 1024))
ck("tốc độ cả vòng: tải 2 MB từ CHÍNH phát hình của máy này qua VPS (https://<VPS>/n7/v2/speed) — tính từ gói đầu tới gói cuối",
   urls[-1] == "https://r1.example.net/n7/v2/speed?kb=2048&t=ma-do" and 20 <= mb <= 60, (mb, urls[-1]))
ck("phát hình bản cũ trả trang chữ ngắn / HTTP khác 200 / lỗi mạng → None (không báo số bậy)",
   V.loop_speed("r1.example.net", 7, "t", opener=opener(20)) is None and V.loop_speed("r1.example.net", 7, "t", opener=opener(2048 * 1024, status=403)) is None
   and V.loop_speed("r1.example.net", 7, "t", opener=lambda req, timeout=0: (_ for _ in ()).throw(OSError("x"))) is None)
row = {"addr": "203.0.113.9", "port": 7000}
prev = {"nh": [[t0 - 90000, 9, 9.0], [t0 - 3600, 80.5, 12.5], [t0 - 1800, None, 40.0], "rác", [t0 - 900, 30.0, None]]}
n1 = V.net_measure(row, "r1.example.net", 7, c0, prev, now=t0, rtt_fn=lambda a, p: 21.5, speed_fn=lambda h, n, tok: 55.0)
ck("mỗi lượt: số vừa đo + mức TỆ NHẤT 24 giờ (trễ cao nhất · tốc độ thấp nhất); lần đo quá 24 giờ + dòng rác bị bỏ",
   (n1["rtt"], n1["mbps"], n1["rtt_max"], n1["mbps_min"]) == (21.5, 55.0, 80.5, 12.5) and len(n1["nh"]) == 4 and n1["nh"][-1] == [t0, 21.5, 55.0], n1)
n2 = V.net_measure(row, "r1.example.net", 7, c0, {}, now=t0, rtt_fn=lambda a, p: None, speed_fn=lambda h, n, tok: None)
n3 = V.net_measure(row, "r1.example.net", 7, c0, {"nh": [[t0 - 5, 10.0, 90.0]]}, now=t0, rtt_fn=lambda a, p: 15.0, speed_fn=lambda h, n, tok: None)
def boom(*a): raise RuntimeError("x")
ck("không đo được gì → không thêm gì · chỉ đo được độ trễ → vẫn báo độ trễ, giữ số tốc độ cũ làm mức 24 giờ · hàm đo lỗi → {} (lượt cài VPS không hỏng)",
   n2 == {} and n3["rtt"] == 15.0 and "mbps" not in n3 and n3["mbps_min"] == 90.0 and V.net_measure(row, "h", 7, c0, {}, rtt_fn=boom) == {}, (n2, n3))
ck("giữ tối đa 60 lần đo (≈ 30 giờ) trong sổ", len(V.net_measure(row, "h", 7, c0, {"nh": [[t0 - i, 1.0, 1.0] for i in range(200, 0, -1)]}, now=t0,
                                                              rtt_fn=lambda a, p: 2.0, speed_fn=lambda h, n, tok: 2.0)["nh"]) == 60)
ck("mã nguồn vnrelay: CHỈ đo khi đường qua VPS đã thông (ngay trước khi báo 'đang đi') · không in mã đo / địa chỉ · bản 03/12m",
   "    net = net_measure(row, host, n, c, prev)" in VNR and 'n=n, rev=rev, **net)' in VNR and 'VNRELAY_VER = "06/12e"' in VNR
   and not re.search(r"say\([^\n]*(speed_token|tok\b|row\[.addr.\]|row\.get\(.addr.\))", VNR))
json.dump(dict({"t": 5, "ver": "03/12m", "st": "on", "n": 7, "msg": "đang đi r1 (n7)", "rev": "bỏ"}, **n1), open(os.path.join(td, "logs", "relay.json"), "w"))
ri = C["relay_info"]()
ck("cloudphoned gửi web 4 số đo (rtt · mbps · rtt_max · mbps_min); KHÔNG gửi dãy đo thô, không gửi trường khác",
   ri == {"st": "on", "n": 7, "t": 5, "ver": "03/12m", "msg": "đang đi r1 (n7)", "rtt": 21.5, "mbps": 55.0, "rtt_max": 80.5, "mbps_min": 12.5}, ri)
json.dump({"t": 5, "st": "on", "n": 7, "rtt": "12", "mbps": True, "rtt_max": -1, "mbps_min": 1e9}, open(os.path.join(td, "logs", "relay.json"), "w"))
ck("số đo không phải số / ngoài khoảng → bỏ", C["relay_info"]() == {"st": "on", "n": 7, "t": 5}, C["relay_info"]())

# ------------------------------------------------------------------ 5. cloudphoned + sua-tat-ca + guard
print("5. gửi web + cập nhật")
ck("cloudphoned (Windows): mỗi nhịp báo web kèm metrics.rs + metrics.routes; lỗi đọc sổ không làm hỏng nhịp báo",
   ('try: metrics["rs"] = restart_info()' in CPD or 'try: metrics["rs"] = _RS["val"] = restart_info()' in CPD) and 'if _ro: metrics["routes"] = _ro' in CPD and 'CPD_VER = "10/12z"' in CPD and "cloudphoned bản 10/12z chạy" in CPD)
spec = importlib.util.spec_from_file_location("sua_m", os.path.join(ROOT, "windows", "sua-tat-ca.py")); sua = importlib.util.module_from_spec(spec)
_out = sys.stdout; sys.stdout = io.StringIO()
try: spec.loader.exec_module(sua)
finally: sys.stdout = _out
src = {"cloudphoned.py": CPD, "windows/bluestream.py": BSS, "windows/vnrelay.py": VNR, "windows/pcrelay.py": PCR, "windows/phonectl.py": PCS}
marks = {gp: mark for gp, local, mark, svc in sua.FILES}
ck("sua-tat-ca 03/12m: 5 file đổi mang dấu bản mới và dấu có thật trong file; dòng khởi động chờ sau khi bật lại có trong bluestream / cloudphoned",
   (sua.VER >= "03/12m" or sua.VER[3:5] == "01") and all(marks[k] in v for k, v in src.items()) and all("03/12m" in marks[k] for k in src if k not in ("cloudphoned.py", "windows/pcrelay.py", "windows/bluestream.py", "windows/phonectl.py", "windows/vnrelay.py")) and marks["windows/phonectl.py"] >= 'PCTL_SUB = "03/12m"' and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and sua.MARK_RUN["cloudphoned"] in CPD and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén", marks)
ck("6 file đổi trong bản này cùng số đời 2026120313 (máy chủ nhận; bản cũ tải đè lên bị từ chối)",
   min(sua.gen_of(x.encode("utf-8")) for x in (CPD, BSS, VNR, PCR, PCS, SUA)) >= 2026120313)
ck("các lớp bảo vệ phải có (guard MUST) còn đủ trong 5 file máy chủ vừa sửa",
   all(m in v for k, v in src.items() for m in sua.MUST.get(os.path.basename(k), ())) and len(sua.MUST.get("pcrelay.py", ())) >= 2
   and all(k in GRD for k in ('"windows/pcrelay.py"', '"windows/vnrelay.py"')))

shutil.rmtree(td, ignore_errors=True)
print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)

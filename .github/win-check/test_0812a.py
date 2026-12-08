#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""08/12a — 🕒 TỰ CỨU ĐỒNG HỒ SAI NHIỀU NĂM (máy chủ 228 nhảy 2031 → mọi HTTPS lỗi 'certificate has expired').
Chạy trên Linux/Windows CI (HTTP / subprocess / os.name giả):
  1. clock_pick (hàm thuần): cụm lớn nhất ±tol (≥ 2 phần tử), hoà chọn cụm gọn hơn rồi nhỏ hơn (ổn định)
  2. is_clock_cert_err (hàm thuần): 'certificate has expired' / 'certificate is not yet valid' (kể cả .reason) vs lỗi khác
  3. http_now: opener không chuyển hướng HTTPS, đọc Date cả từ 2xx và HTTPError 3xx, đủ 2 nguồn / thiếu 1 nguồn
  4. clock_rescue (cloudphoned + sua-tat-ca + panel): Windows lệch 3 năm → w32tm → Set-Date; w32tm sửa được → thôi Set-Date;
     lệch 10s → không gọi lệnh; gọi 2 lần trong min_gap → bỏ qua trừ force; không phải Windows → bỏ qua; ghi json nguyên tử
  5. Điểm gọi + hành vi: cloudphoned sb() bắt lỗi chứng chỉ → luồng nền có lock chống chạy trùng + raise lại e · khởi động;
     sua-tat-ca gọi clock_rescue trước urlopen đầu tiên; panel fast_dns thử lại 1 lần + gợi ý khi vẫn lỗi · nút Cập nhật không chặn UI
  6. Phát hành 08/12a: ast.parse 3 file · cb-gen ≥ 2026120801 · CPD_VER / VER / PANEL_SUB / FILES / MARK_RUN / MUST khớp guard
"""
import ast, contextlib, datetime as _dt, email.utils, importlib.util, io, json, os, re, shutil, sys, tempfile, threading, time as _tm, types, urllib.error, urllib.request

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPD_P = os.path.join(ROOT, "cloudphoned.py")
SUA_P = os.path.join(ROOT, "windows", "sua-tat-ca.py")
PAN_P = os.path.join(ROOT, "windows", "panel.py")
CPD = open(CPD_P, encoding="utf-8").read()
SUA = open(SUA_P, encoding="utf-8").read()
PAN = open(PAN_P, encoding="utf-8").read()
CPM, SUM, PAM = ast.parse(CPD), ast.parse(SUA), ast.parse(PAN)

OK = FAIL = 0
def ck(name, cond, info=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✓ {name}", flush=True)
    else: FAIL += 1; print(f"  ✗ {name}" + (f" — {str(info)[:1200]}" if info != "" else ""), flush=True)

def pick(mod, names, ns, fname="x.py"):
    want = set(names)
    for node in mod.body:
        nm = None
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)): nm = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name): nm = node.targets[0].id
        if nm in want:
            exec(compile(ast.Module(body=[node], type_ignores=[]), fname, "exec"), ns)
    return ns

def quiet(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = f(*a, **k)
    return r, buf.getvalue()

def load_mod(name, rel):
    td = tempfile.mkdtemp(prefix=f"t0812a_{name}_")
    os.environ["CB_HOME"] = td
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
    shutil.rmtree(td, ignore_errors=True)
    return m

# ========================================================================= 1. clock_pick
print("1. clock_pick — hàm thuần (cả 3 file)")
T0 = 1_796_700_000.0
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    ns = pick(mod, ("CLOCK_HTTP_SRC", "clock_pick"), {}, fn)
    cp = ns["clock_pick"]
    r1 = cp([T0, T0 + 5, T0 + 30])
    r2 = cp([T0])
    r3 = cp([T0, T0 + 1000])
    # Hoà cỡ 2: [T0, T0+3] (rộng 3) vs [T0+9999, T0+10001] (rộng 2) → luôn chọn nhóm gọn hơn [T0+9999, T0+10001] (trung vị T0+10000), bất kể thứ tự vào
    r4a = cp([T0, T0 + 3, T0 + 9999, T0 + 10001])
    r4b = cp([T0 + 10001, T0 + 3, T0 + 9999, T0])
    # Hoà cả cỡ lẫn độ rộng: [T0, T0+2] vs [T0+9999, T0+10001] → luôn chọn nhóm nhỏ hơn (T0+1)
    r5a = cp([T0, T0 + 2, T0 + 9999, T0 + 10001])
    r5b = cp([T0 + 10001, T0 + 9999, T0 + 2, T0])
    ck(f"{lbl}: clock_pick chuẩn (3 mẫu ≈ t+5 · 1 mẫu None · lệch xa None · hoà ổn định) + đủ 4 nguồn HTTP thường",
       abs(r1 - (T0 + 5)) < 1e-6 and r2 is None and r3 is None and abs(r4a - (T0 + 10000)) < 1e-6 and r4a == r4b
       and abs(r5a - (T0 + 1)) < 1e-6 and r5a == r5b and len(ns["CLOCK_HTTP_SRC"]) == 4
       and all(u.startswith("http://") for u in ns["CLOCK_HTTP_SRC"]),
       (r1, r2, r3, r4a, r4b, r5a, r5b))

# ========================================================================= 2. is_clock_cert_err
print("2. is_clock_cert_err — nhận diện lỗi chứng chỉ do đồng hồ sai")
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    ice = pick(mod, ("is_clock_cert_err",), {}, fn)["is_clock_cert_err"]
    e_exp = "<urlopen error [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: certificate has expired (_ssl.c:1010)>"
    e_nyv = "SSL: CERTIFICATE_VERIFY_FAILED certificate verify failed: certificate is not yet valid (_ssl.c:1010)"
    e_rea = urllib.error.URLError(Exception("CERTIFICATE HAS EXPIRED"))
    e_tmo = urllib.error.URLError("timed out")
    ck(f"{lbl}: expired → True · not yet valid → True · .reason hoa → True · timed out → False",
       ice(e_exp) is True and ice(e_nyv) is True and ice(e_rea) is True and ice("timed out") is False and ice(e_tmo) is False)

# ========================================================================= 3. http_now
print("3. http_now — lấy giờ qua HTTP thường (không chuyển hướng HTTPS)")
class _FakeResp:
    def __init__(self, headers): self.headers = headers
    def __enter__(self): return self
    def __exit__(self, *a): return False

class _FakeOpener:
    def __init__(self, plan):
        self.plan = plan
        self.seen = []
    def open(self, req, timeout=6):
        u = req.full_url if hasattr(req, "full_url") else str(req)
        self.seen.append((u, timeout))
        act = self.plan.get(u)
        if isinstance(act, Exception): raise act
        return _FakeResp(act or {})

def make_http_ns(mod, fn, opener_box, now_fn):
    fake_ur = types.SimpleNamespace(
        HTTPRedirectHandler=urllib.request.HTTPRedirectHandler,
        Request=urllib.request.Request,
        build_opener=lambda *handlers: opener_box.setdefault("handlers", handlers) and opener_box["op"] or opener_box["op"],
    )
    fake_urllib = types.SimpleNamespace(request=fake_ur, error=urllib.error)
    ns = {"urllib": fake_urllib, "time": types.SimpleNamespace(time=now_fn)}
    pick(mod, ("CLOCK_HTTP_SRC", "clock_pick", "http_now"), ns, fn)
    return ns

FIXED_T = 1_796_700_123.0
FIXED_HDR = email.utils.formatdate(FIXED_T, usegmt=True)
SRCS2 = ("http://src1.test/a", "http://src2.test/b")
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    # 1 nguồn 200 + 1 nguồn 301 HTTPError (đều có Date cố định) → ra đúng epoch ±2s, không chuyển hướng
    err301 = urllib.error.HTTPError(SRCS2[1], 301, "Moved", {"Date": FIXED_HDR, "Location": "https://src2.test/b"}, None)
    box = {"op": _FakeOpener({SRCS2[0]: {"Date": FIXED_HDR}, SRCS2[1]: err301})}
    ns = make_http_ns(mod, fn, box, lambda: 1_900_000_000.0)
    got = ns["http_now"](srcs=SRCS2, timeout=4)
    # Kiểm HTTPRedirectHandler trả None (không theo chuyển hướng)
    h0 = box["handlers"][0]
    no_redir_ok = isinstance(h0, urllib.request.HTTPRedirectHandler) and h0.redirect_request(None, None, 301, "", {}, "https://x") is None
    ck(f"{lbl}: 2 nguồn (200 + 301 HTTPError) → đúng epoch (±2s) · không theo chuyển hướng HTTPS",
       got is not None and abs(got - FIXED_T) <= 2.0 and no_redir_ok, (got, FIXED_T, no_redir_ok))
    # 1 nguồn lỗi + 1 nguồn ok → None
    box2 = {"op": _FakeOpener({SRCS2[0]: OSError("network unreachable"), SRCS2[1]: {"Date": FIXED_HDR}})}
    ns2 = make_http_ns(mod, fn, box2, lambda: 1_900_000_000.0)
    got2 = ns2["http_now"](srcs=SRCS2, timeout=4)
    ck(f"{lbl}: 1 nguồn lỗi + 1 nguồn ok → None (cần ≥ 2 nguồn khớp)", got2 is None, got2)

# ========================================================================= 4. clock_rescue
print("4. clock_rescue — Windows lệch 3 năm → w32tm → Set-Date · lệch nhỏ · min_gap · force · Linux")
TMP = tempfile.mkdtemp(prefix="t0812a_")
def make_rescue_ns(mod, fn, sub_dir, os_name="nt"):
    td = os.path.join(TMP, sub_dir); os.makedirs(td, exist_ok=True)
    clk = {"now": 1_796_700_000.0, "mono": 100.0, "real": 1_796_700_000.0 + 3 * 365 * 86400, "http_calls": 0, "cmds": [], "fix_on": ""}
    def f_time(): return clk["now"]
    def f_mono(): return clk["mono"]
    def f_sleep(s): clk["now"] += s; clk["mono"] += s
    def f_http():
        clk["http_calls"] += 1
        return clk["real"]
    def f_run(cmd, **kw):
        clk["cmds"].append(list(cmd))
        if clk["fix_on"] == "w32tm" and len(cmd) >= 2 and cmd[0] == "w32tm" and "/resync" in cmd:
            clk["now"] = clk["real"]
        elif clk["fix_on"] == "set-date" and cmd[0] == "powershell" and "Set-Date" in cmd[-1]:
            clk["now"] = clk["real"]
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")
    fake_os = types.SimpleNamespace(name=os_name, path=os.path, makedirs=os.makedirs, replace=os.replace)
    ns = {
        "os": fake_os, "json": json,
        "time": types.SimpleNamespace(time=f_time, monotonic=f_mono, sleep=f_sleep),
        "subprocess": types.SimpleNamespace(run=f_run),
        "HOME": td, "LOGS": os.path.join(td, "logs"), "_CLOCK_NEED": {"off": None},
    }
    pick(mod, ("clock_rescue",), ns, fn)
    ns["http_now"] = f_http
    return ns, clk, os.path.join(td, "logs", "clock-rescue.json")

# 4a. Lệch 3 năm → w32tm không sửa được → gọi Set-Date (cả 3 file)
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    ns, clk, sf = make_rescue_ns(mod, fn, f"setdate_{lbl}")
    clk["fix_on"] = "set-date"
    ok, out = quiet(ns["clock_rescue"], "thử 3 năm")
    st = json.load(open(sf, encoding="utf-8"))
    has_w32 = any(c[:2] == ["w32tm", "/resync"] for c in clk["cmds"])
    has_sc = ["sc", "config", "w32time", "start=", "auto"] in clk["cmds"]
    ps_cmds = [c for c in clk["cmds"] if c and c[0] == "powershell"]
    has_sd = bool(ps_cmds) and "Set-Date -Date ([DateTimeOffset]::FromUnixTimeMilliseconds(" in ps_cmds[-1][-1]
    ck(f"{lbl}: lệch 3 năm → gọi sc/net/w32tm rồi Set-Date · trả True · ghi clock-rescue.json · in [🕒 cứu đồng hồ]",
       ok is True and has_sc and has_w32 and has_sd and st["method"] == "set-date" and st["ok"] is True
       and "[🕒 cứu đồng hồ]" in out and not os.path.exists(sf + ".tmp"), (ok, clk["cmds"], st, out))

# 4b. w32tm sửa được ngay → KHÔNG gọi Set-Date
ns, clk, sf = make_rescue_ns(CPM, "cloudphoned.py", "w32_ok")
clk["fix_on"] = "w32tm"
ok, out = quiet(ns["clock_rescue"], "w32tm ok")
st = json.load(open(sf, encoding="utf-8"))
ck("w32tm sửa được (đo lại lệch < 300s) → KHÔNG gọi Set-Date · method='w32tm' · ok=True",
   ok is True and not any(c and c[0] == "powershell" for c in clk["cmds"]) and st["method"] == "w32tm" and st["ok"] is True and "[🕒 cứu đồng hồ]" in out,
   (ok, clk["cmds"], st, out))

# 4c. Lệch nhỏ (10 s) → không gọi lệnh nào
ns, clk, sf = make_rescue_ns(CPM, "cloudphoned.py", "small_off")
clk["real"] = clk["now"] + 10.0
ok, out = quiet(ns["clock_rescue"], "lệch nhỏ")
st = json.load(open(sf, encoding="utf-8"))
ck("lệch nhỏ (10 giây < 300) → không gọi lệnh nào · trả True · method='none'",
   ok is True and clk["cmds"] == [] and st["method"] == "none" and st["ok"] is True, (ok, clk["cmds"], st))

# 4d. Gọi 2 lần liền trong min_gap → lần 2 bỏ qua (trừ force=True)
ns, clk, sf = make_rescue_ns(CPM, "cloudphoned.py", "gap_test")
clk["fix_on"] = ""
ok1, _ = quiet(ns["clock_rescue"], "lần 1", min_gap=600)
n_http1, n_cmd1 = clk["http_calls"], len(clk["cmds"])
clk["now"] += 30  # vẫn trong 600s
ok2, _ = quiet(ns["clock_rescue"], "lần 2", min_gap=600)
n_http2, n_cmd2 = clk["http_calls"], len(clk["cmds"])
ok3, _ = quiet(ns["clock_rescue"], "lần 3 force", min_gap=600, force=True)
n_http3, n_cmd3 = clk["http_calls"], len(clk["cmds"])
ck("gọi 2 lần liền trong min_gap → lần 2 bỏ qua hẳn (0 HTTP, 0 lệnh) · force=True thì chạy lại",
   ok1 is False and ok2 is False and n_http2 == n_http1 and n_cmd2 == n_cmd1 and n_http3 > n_http2 and n_cmd3 > n_cmd2,
   (ok1, ok2, ok3, n_http1, n_http2, n_http3, n_cmd1, n_cmd2, n_cmd3))

# 4e. http_now trả None → ghi log "không lấy được giờ qua HTTP", trả False, không gọi lệnh
ns, clk, sf = make_rescue_ns(CPM, "cloudphoned.py", "http_none")
clk["real"] = None
ok, out = quiet(ns["clock_rescue"], "mất mạng")
ck("http_now trả None → in 'không lấy được giờ qua HTTP' · trả False · không gọi lệnh",
   ok is False and clk["cmds"] == [] and "không lấy được giờ qua HTTP" in out, (ok, clk["cmds"], out))

# 4f. Không phải Windows (os.name='posix') → bỏ qua ngay
ns, clk, sf = make_rescue_ns(CPM, "cloudphoned.py", "posix", os_name="posix")
ok, out = quiet(ns["clock_rescue"], "linux", force=True)
ck("os.name != 'nt' → bỏ qua ngay (0 HTTP, 0 lệnh) · trả False", ok is False and clk["http_calls"] == 0 and clk["cmds"] == [], (ok, clk))

# 4g. Đồng hồ đã được chỉnh LÙI (lần cứu trước ghi 'at' lúc còn 2031) → now - at < 0 → KHÔNG bị chặn bởi min_gap
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    ns, clk, sf = make_rescue_ns(mod, fn, f"back_{lbl}")
    os.makedirs(os.path.dirname(sf), exist_ok=True)
    json.dump({"at": clk["now"] + 5 * 365 * 86400, "why": "cũ", "off": 1.6e8, "method": "set-date", "ok": True}, open(sf, "w", encoding="utf-8"))
    clk["real"] = clk["now"] + 10.0
    ok, _ = quiet(ns["clock_rescue"], "sau khi lùi giờ", min_gap=600)
    ck(f"{lbl}: 'at' cũ nằm ở TƯƠNG LAI (giờ vừa chỉnh lùi) → vẫn chạy đo lại (không kẹt min_gap)", ok is True and clk["http_calls"] == 1, (ok, clk["http_calls"]))
    # file hỏng → coi như chưa chạy
    open(sf, "w", encoding="utf-8").write("{hỏng")
    ok, _ = quiet(ns["clock_rescue"], "file hỏng", min_gap=600)
    ck(f"{lbl}: clock-rescue.json hỏng → coi như chưa chạy, không lỗi", ok is True and clk["http_calls"] == 2, (ok, clk["http_calls"]))

# 4h. Mọi lệnh chạy ẩn cửa sổ (CREATE_NO_WINDOW) — bảng chạy bằng pythonw, không nháy cửa sổ đen
for lbl, mod, fn in (("cloudphoned", CPM, "cloudphoned.py"), ("sua-tat-ca", SUM, "sua-tat-ca.py"), ("panel", PAM, "panel.py")):
    ns, clk, sf = make_rescue_ns(mod, fn, f"nowin_{lbl}")
    kws = []
    _r = ns["subprocess"].run
    ns["subprocess"] = types.SimpleNamespace(run=lambda cmd, **kw: (kws.append(kw), _r(cmd, **kw))[1])
    quiet(ns["clock_rescue"], "ẩn cửa sổ")
    ck(f"{lbl}: mọi lệnh sc/net/w32tm/powershell có timeout=60 + creationflags=CREATE_NO_WINDOW",
       kws and all(k.get("timeout") == 60 and k.get("creationflags") == 0x08000000 for k in kws), kws)

# 4i. panel KHÔNG có quyền Admin → không chạy lệnh nào, nhớ độ lệch; clock_fix_ps chèn Set-Date -Adjust tương đối
ns, clk, sf = make_rescue_ns(PAM, "panel.py", "panel_noadmin")
ns["is_admin"] = lambda: False
ok, out = quiet(ns["clock_rescue"], "bảng quyền thường", force=True)
st = json.load(open(sf, encoding="utf-8"))
off_need = ns["_CLOCK_NEED"]["off"]
ck("panel quyền thường + lệch 3 năm → 0 lệnh · trả False · method='need-admin' · nhớ độ lệch",
   ok is False and clk["cmds"] == [] and st["method"] == "need-admin" and off_need is not None and abs(off_need + 3 * 365 * 86400) < 1, (ok, clk["cmds"], st, off_need))
nsf = {}
pick(PAM, ("clock_fix_ps",), nsf, "panel.py")
line = nsf["clock_fix_ps"](off_need)
ck("panel clock_fix_ps(−3 năm) → 'Set-Date -Adjust' +94608000000 ms trong try/catch · lệch nhỏ / None → ''",
   "Set-Date -Adjust ([TimeSpan]::FromMilliseconds(94608000000))" in line and line.startswith("try {")
   and nsf["clock_fix_ps"](10) == "" and nsf["clock_fix_ps"](None) == "", line)
ck("panel: nút Cập nhật + A→Z chèn clock_fix_ps vào lệnh Admin khi bảng không có quyền Admin",
   PAN.count("run_admin(pre + _setup_ps_cmd(), log)") == 2 and PAN.count("pre = clock_fix_ps(_CLOCK_NEED.get(\"off\"))") == 2, "")

# ========================================================================= 5. Điểm gọi & hành vi trong 3 file
print("5. Điểm gọi trong cloudphoned.py · sua-tat-ca.py · panel.py")

# 5a. cloudphoned.py: sb() có is_clock_cert_err, chạy thread daemon có lock chống chạy trùng, và raise lại e
sb_src = CPD[CPD.index("def sb("):CPD.index("def get_pending(")]
main_src = CPD[CPD.index('if __name__ == "__main__":'):]
ck("cloudphoned.py: sb() có is_clock_cert_err · khởi động gọi clock_rescue('khởi động') trước adopt_old / _hb_loop",
   "is_clock_cert_err(e)" in sb_src and "_clock_rescue_bg(" in sb_src
   and 'clock_rescue("khởi động")' in main_src and main_src.index('clock_rescue("khởi động")') < main_src.index("adopt_old()"),
   sb_src[:300])

# Thử chạy thật sb() + _clock_rescue_bg() với lock
ev_enter, ev_go = threading.Event(), threading.Event()
bg_calls = []
def fake_rescue_slow(why):
    bg_calls.append(why)
    ev_enter.set()
    ev_go.wait(2)
fake_ur_err = types.SimpleNamespace(
    Request=urllib.request.Request,
    urlopen=lambda req, timeout=30: (_ for _ in ()).throw(urllib.error.URLError("SSL: certificate has expired")),
)
sb_ns = {
    "SB": "https://example.supabase.co", "H": {}, "json": json, "time": _tm, "threading": threading,
    "os": types.SimpleNamespace(name="nt"),
    "urllib": types.SimpleNamespace(request=fake_ur_err, error=urllib.error),
    "_CLK_RESCUE_LOCK": threading.Lock(), "clock_rescue": fake_rescue_slow,
    "_clk_sample": lambda *a: None, "_loop_t": [0.0],
}
pick(CPM, ("is_clock_cert_err", "_clock_rescue_bg", "sb"), sb_ns, "cloudphoned.py")
raised = []
for _ in range(3):
    try: sb_ns["sb"]("GET", "cloud_nodes")
    except Exception as e: raised.append(str(e))
    ev_enter.wait(1)
ev_go.set(); _tm.sleep(0.05)
ck("cloudphoned sb(): lỗi chứng chỉ → raise lại e · mở 1 luồng nền (Lock non-blocking chặn chạy 2 luồng cùng lúc)",
   len(raised) == 3 and all("certificate has expired" in x for x in raised) and bg_calls == ["sb: lỗi chứng chỉ do giờ"],
   (raised, bg_calls))

# 5b. sua-tat-ca.py: main() gọi clock_rescue("cập nhật", force=True) trước update_files() và định nghĩa trước urlopen đầu tiên
sua_main = SUA[SUA.index("def main():"):]
ck("sua-tat-ca.py: gọi clock_rescue('cập nhật', force=True) ở đầu main(), TRƯỚC update_files() / urlopen đầu tiên",
   'clock_rescue("cập nhật", force=True)' in sua_main
   and sua_main.index('clock_rescue("cập nhật", force=True)') < sua_main.index("update_files()")
   and SUA.index("def clock_rescue(") < SUA.index("urllib.request.urlopen("))

# 5c. panel.py: fast_dns thử lại 1 lần khi cứu được đồng hồ + gợi ý khi vẫn lỗi; install/_auto gọi clock_rescue("bảng cập nhật")
pan_fd = PAN[PAN.index("def fast_dns("):PAN.index("def _lan_ip(")]
pan_ins = PAN[PAN.index("def install("):PAN.index("def choose_emu(")]
ck("panel.py: fast_dns có is_clock_cert_err + clock_rescue + thử lại + gợi ý · install() gọi clock_rescue('bảng cập nhật') trong luồng nền",
   "is_clock_cert_err(e)" in pan_fd and 'clock_rescue("đường thẳng", force=True)' in pan_fd
   and "(đồng hồ máy chủ sai? vào Cài đặt › Thời gian › Đồng bộ ngay)" in pan_fd
   and 'clock_rescue("bảng cập nhật", force=True)' in pan_ins and "threading.Thread(" in pan_ins)

# Thử chạy thật method App.fast_dns trên đối tượng giả
app_cls = next(n for n in PAM.body if isinstance(n, ast.ClassDef) and n.name == "App")
fd_node = next(n for n in app_cls.body if isinstance(n, ast.FunctionDef) and n.name == "fast_dns")
fd_calls = {"url": 0, "rescue": 0, "rescue_ok": True, "cf": []}
def fake_ip_open(u, timeout=10):
    fd_calls["url"] += 1
    if fd_calls["url"] == 1:
        raise urllib.error.URLError("SSL: certificate has expired")
    return types.SimpleNamespace(read=lambda: b"1.2.3.4")
fd_ns = {
    "conf": lambda: {"CF_DNS_TOKEN": "tok"}, "ZONE": "cloudblue.vn", "FAST_HOST": "fast.cloudblue.vn",
    "urllib": types.SimpleNamespace(request=types.SimpleNamespace(urlopen=fake_ip_open), error=urllib.error),
    "clock_rescue": lambda why="", force=False: fd_calls.__setitem__("rescue", fd_calls["rescue"] + 1) or fd_calls["rescue_ok"],
}
pick(PAM, ("is_clock_cert_err",), fd_ns, "panel.py")
exec(compile(ast.Module(body=[fd_node], type_ignores=[]), "panel.py", "exec"), fd_ns)

class _FakeApp:
    def __init__(self): self.msgs = []
    def say(self, tab, msg): self.msgs.append((tab, msg))
    def _cf(self, m, p, tok, body=None):
        fd_calls["cf"].append((m, p))
        if p.startswith("/zones?"): return {"result": [{"id": "z1"}]}
        return {"result": [{"id": "r1", "content": "1.2.3.4"}]}

a1 = _FakeApp()
res1 = fd_ns["fast_dns"](a1, "tok")
ck("panel fast_dns: lần 1 lỗi chứng chỉ → clock_rescue('đường thẳng', force=True) trả True → thử lại 1 lần và thành công",
   res1 is True and fd_calls["url"] == 2 and fd_calls["rescue"] == 1 and any("đã trỏ đúng IP 1.2.3.4" in m for _, m in a1.msgs),
   (res1, fd_calls, a1.msgs))

# Vẫn lỗi sau khi cứu → chỉ thử lại đúng 1 lần rồi báo lỗi kèm gợi ý
fd_calls.update(url=0, rescue=0, rescue_ok=True)
fd_ns["urllib"] = types.SimpleNamespace(
    request=types.SimpleNamespace(urlopen=lambda u, timeout=10: (fd_calls.__setitem__("url", fd_calls["url"] + 1), (_ for _ in ()).throw(urllib.error.URLError("SSL: certificate is not yet valid")))),
    error=urllib.error,
)
a2 = _FakeApp()
res2 = fd_ns["fast_dns"](a2, "tok")
ck("panel fast_dns: thử lại vẫn lỗi chứng chỉ → không lặp vô hạn (tối đa 2 lần) · giữ câu lỗi cũ + thêm gợi ý chỉnh giờ",
   res2 is False and fd_calls["url"] == 2 and fd_calls["rescue"] == 1
   and any("✗ Cập nhật tên miền đường thẳng lỗi:" in m and "(đồng hồ máy chủ sai? vào Cài đặt › Thời gian › Đồng bộ ngay)" in m for _, m in a2.msgs),
   (res2, fd_calls, a2.msgs))

# ========================================================================= 6. Phát hành 08/12a + ast + guard
print("6. Phát hành 08/12a — ast · cb-gen · CPD_VER / VER / PANEL_SUB · FILES · MARK_RUN · MUST khớp guard")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
sua = load_mod("sua_0812a", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0812a", os.path.join(".github", "guard", "check.py"))
ck("ast.parse 3 file (cloudphoned.py · sua-tat-ca.py · panel.py) đạt · cb-gen ≥ 2026120801",
   bool(CPM and SUM and PAM) and gen(CPD) >= 2026120801 and gen(SUA) >= 2026120801 and gen(PAN) >= 2026120801)
ck("cloudphoned CPD_VER 08/12a · dòng khởi động 08/12a · chú thích 08/12a",
   'CPD_VER = "08/12a"' in CPD and 'print(f"cloudphoned bản 08/12a chạy' in CPD and "# 08/12a · cứu đồng hồ:" in CPD)
ck("panel PANEL_SUB 08/12a · sua-tat-ca VER 08/12a · FILES · MARK_RUN · MUST khớp guard",
   'PANEL_SUB = "08/12a"' in PAN and sua.VER == "08/12a"
   and ("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 08/12a", "cloudphoned") in sua.FILES
   and ("windows/panel.py", "panel.py", 'PANEL_SUB = "08/12a"', "panel") in sua.FILES
   and sua.MARK_RUN["cloudphoned"] == "cloudphoned bản 08/12a"
   and "def clock_rescue(" in sua.MUST["cloudphoned.py"] and "def clock_rescue(" in sua.MUST["panel.py"]
   and tuple(sua.MUST["cloudphoned.py"]) == tuple(grd.MUST["cloudphoned.py"])
   and tuple(sua.MUST["panel.py"]) == tuple(grd.MUST["windows/panel.py"])
   and "def clock_rescue(" in grd.MUST["windows/sua-tat-ca.py"])

shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{OK}/{OK + FAIL} đạt", flush=True)
sys.exit(1 if FAIL else 0)

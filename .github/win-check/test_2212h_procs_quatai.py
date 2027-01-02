# -*- coding: utf-8 -*-
"""22/12h · máy chủ QUÁ TẢI báo oan « nhận đơn / phát hình: 0 bản » (win7 22/12, CPU 89–100 %).

Get-CimInstance quá 60 giây → procs() ra danh sách rỗng → sua-tat-ca hiểu là « KHÔNG chạy » dù nhịp báo vẫn đều + cổng phát hình vẫn mở,
và có lúc tự bật THÊM 1 bản dịch vụ (chạy 2 bản nhận đơn). Nay: PowerShell quá giờ / lỗi = « không đếm được » (.fail = True).
Kiểm cả sua-tat-ca.py (cloud phone) lẫn realphone/sua-may-that.py (máy thật) — hai file dùng chung đoạn này.
"""
import contextlib, importlib.util, io, os, re, shutil, sys, tempfile, time
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def load(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    with contextlib.redirect_stdout(io.StringIO()):
        sp.loader.exec_module(m)
    return m


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


class _Clock:
    def __init__(self): self.t = time.time()
    def time(self): return self.t
    def sleep(self, d): self.t += d
    def strftime(self, *a): return time.strftime(*a)


def unknown_list(sua):
    r = sua._Procs(); r.fail = True; return r


def run_restart(sua, state, changed=(), unknown_after_kill=False, log_after_kill_at=None, mark_at=None, unknown_svcs=()):
    """state: {svc: 'old' | 'dead' | 'new'} · unknown_svcs: dịch vụ mà PowerShell luôn quá giờ (đọc không được) ·
       unknown_after_kill: sau khi tắt bản cũ, đọc danh sách luôn quá giờ · log_after_kill_at: giây sau lúc tắt thì nhật ký có dòng mới
       (bảng đã bật lại) · mark_at: giây sau lúc tắt thì có dòng khởi động bản mới (MARK_RUN)."""
    td = tempfile.mkdtemp(prefix="cb_2212h_")
    os.makedirs(os.path.join(td, "logs"), exist_ok=True)
    for f in ("cloudphoned.py", "bluestream.py", "cpapi.py", "run.py"):
        open(os.path.join(td, f), "w").write("#\n")
    clk = _Clock(); ev = []; alive = {k: (v != "dead") for k, v in state.items()}; killed_at = {}; started = {}
    py = r"C:\Py\python.exe"
    PID = {"cloudphoned": 101, "bluestream": 102, "cpapi": 103}

    def procs(rx):
        for svc in state:
            if svc + r"\.py" in rx:
                if svc in unknown_svcs: return unknown_list(sua)
                if svc in started: return [(9000, 1)]
                if svc in killed_at and unknown_after_kill: return unknown_list(sua)
                if alive[svc]: return [(PID[svc], 99999 if state[svc] == "old" else 1)]
                return []
        return []

    def ps(script, t=90):
        for svc in state:
            if svc + r"\.py" in script and alive[svc]:
                return f'"{py}" -u run.py {svc}.py' if svc != "bluestream" else f'"{py}" -u bluestream.py'
        if "(cloudphoned|bluestream|cpapi)" in script:
            return "\n".join(f'"{py}" -u run.py {k}.py' for k in state if alive[k])
        return ""

    def kill(pid):
        for svc in state:
            if alive[svc] and pid == PID[svc]: alive[svc] = False; killed_at[svc] = clk.t; ev.append(("kill", svc)); break

    sizes = {}

    def log_size(svc):
        return sizes.get(svc, 0)

    def log_new(svc, since):
        out = ""
        k = killed_at.get(svc)
        if k is not None and log_after_kill_at is not None and clk.t - k >= log_after_kill_at: out += "12:00:00 dòng mới của bản vừa bật\n"
        if k is not None and mark_at is not None and clk.t - k >= mark_at: out += sua.MARK_RUN[svc] + "\n"
        t0 = started.get(svc)
        if t0 is not None and clk.t - t0 >= 3: out += sua.MARK_RUN[svc] + "\n"
        return out

    class _Popen:
        def __init__(self, cmd, **kw):
            svc = next(k for k in state if (k + ".py") in " ".join(cmd))
            started[svc] = clk.t; ev.append(("start", svc)); self.pid = 9000

    says = []
    keys = ("procs", "ps", "kill", "log_size", "log_new", "time", "say", "wait_not_creating", "wait_no_cycles", "B", "LOGS", "ONLY_CHECK")
    saved = {k: getattr(sua, k) for k in keys}
    try:
        sua.procs, sua.ps, sua.kill, sua.log_new, sua.log_size = procs, ps, kill, log_new, log_size
        sua.time = clk; sua.say = lambda *a: says.append(" ".join(str(x) for x in a))
        sua.wait_not_creating = lambda *a, **k: True; sua.wait_no_cycles = lambda *a, **k: True
        sua.B, sua.LOGS, sua.ONLY_CHECK = td, os.path.join(td, "logs"), False
        with mock.patch.object(sua.subprocess, "Popen", _Popen), \
             mock.patch.object(sua.os.path, "isfile", side_effect=lambda q: q == py or os.path.exists(q)):
            probs = sua.restart_services(set(changed) or {k for k, v in state.items() if v == "old"})
        return ev, probs, says
    finally:
        for k, v in saved.items(): setattr(sua, k, v)
        shutil.rmtree(td, ignore_errors=True)


def run_ensure(sua, listen, pc, pb, after_listen=None):
    """listen: kết quả listening() lần đầu · pc / pb: kết quả procs cloudphoned / bluestream lần đầu."""
    clk = _Clock(); says = []; ev = []; calls = {"listen": 0}
    launched = {"v": False}

    def listening(ports):
        calls["listen"] += 1
        if launched["v"]: return set(ports) if after_listen is None else after_listen
        return listen

    def procs(rx):
        if launched["v"]: return [(1, 1)]
        return pc if "cloudphoned" in rx else pb if "bluestream" in rx else []

    class _Popen:
        def __init__(self, cmd, **kw):
            ev.append(("start", " ".join(cmd))); launched["v"] = True; self.pid = 1

    keys = ("listening", "procs", "panel_procs", "kill", "time", "say", "ONLY_CHECK")
    saved = {k: getattr(sua, k) for k in keys}
    try:
        sua.listening, sua.procs = listening, procs
        sua.panel_procs = lambda: []; sua.kill = lambda pid: ev.append(("kill", pid))
        sua.time = clk; sua.say = lambda *a: says.append(" ".join(str(x) for x in a)); sua.ONLY_CHECK = False
        with mock.patch.object(sua.subprocess, "Popen", _Popen):
            r = sua.ensure_running({"STREAM_PORT": "8195"})
        return r, ev, says
    finally:
        for k, v in saved.items(): setattr(sua, k, v)


MODS = [("sua-tat-ca (cloud phone)", load("sua_2212h", "windows", "sua-tat-ca.py")),
        ("sua-may-that (máy thật)", load("smt_2212h", "realphone", "sua-may-that.py"))]

for label, sua in MODS:
    print(f"\n=== {label} ===")
    # ---------------------------------------------------------------- 1. procs(): đọc được / không đọc được
    print("1. procs(): PowerShell quá giờ / lỗi → .fail (không phải « không chạy »)")
    seen = []
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: (seen.append(s) or "123 45\r\n456 7\r\nCB_PS_OK\r\n")):
        r = sua.procs(r"cloudphoned\.py\W*$")
    ck("đọc được 2 tiến trình → [(123, 45), (456, 7)], fail = False", list(r) == [(123, 45), (456, 7)] and r.fail is False and not sua.procs_unknown(r), (list(r), r.fail))
    ck("lệnh PowerShell: Get-CimInstance -ErrorAction Stop trong try/catch (lỗi WMI → exit 3) + dòng CB_PS_OK cuối",
       seen and "Get-CimInstance Win32_Process -ErrorAction Stop" in seen[0] and "catch { exit 3 }" in seen[0] and seen[0].rstrip().endswith("'CB_PS_OK'")
       and "cloudphoned\\.py\\W*$" in seen[0], seen[:1])
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: "CB_PS_OK\r\n"):
        r = sua.procs(r"cloudphoned\.py\W*$")
    ck("đọc được, không có tiến trình nào → [] + fail = False (đúng là KHÔNG chạy)", list(r) == [] and r.fail is False and not sua.procs_unknown(r))
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: ""):
        r = sua.procs(r"cloudphoned\.py\W*$")
    ck("PowerShell quá giờ (run() trả '') → [] + fail = True → procs_unknown", list(r) == [] and r.fail is True and sua.procs_unknown(r))
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: "123 45\r\n"):
        r = sua.procs(r"cloudphoned\.py\W*$")
    ck("đọc dở (thiếu CB_PS_OK) mà đã thấy tiến trình → vẫn là ĐANG CHẠY (procs_unknown = False)", list(r) == [(123, 45)] and not sua.procs_unknown(r))
    ck("procs_unknown với danh sách thường (bài test cũ giả lập) → False (giữ cách cũ)", sua.procs_unknown([]) is False and sua.procs_unknown([(1, 2)]) is False)
    ck("_Procs vẫn là list (len / for / if như cũ)", isinstance(sua._Procs(), list) and not sua._Procs() and len(sua._Procs([(1, 2)])) == 1)

    # ---------------------------------------------------------------- 2. restart_services: dịch vụ chưa đụng + không đọc được
    print("2. bật lại dịch vụ: không đọc được danh sách → để nguyên, KHÔNG bật thêm bản")
    ev, probs, says = run_restart(sua, {"cloudphoned": "new", "bluestream": "new", "cpapi": "new"}, changed={"x"}, unknown_svcs=("cloudphoned",))
    ck("cloudphoned không đọc được (bluestream + cpapi vẫn chạy) → KHÔNG tắt, KHÔNG tự bật, không báo lỗi (đúng cảnh win7 22/12)",
       not [e for e in ev if e[0] in ("start", "kill")] and not probs and any("không đọc được danh sách tiến trình" in x for x in says), (ev, probs, says[-3:]))
    ev, probs, says = run_restart(sua, {"cloudphoned": "new", "bluestream": "new", "cpapi": "new"}, changed={"cloudphoned"}, unknown_svcs=("cloudphoned",))
    ck("file cloudphoned vừa thay mà không đọc được → để nguyên + báo « chưa chạy bản mới (máy chủ quá tải) »",
       not [e for e in ev if e[0] in ("start", "kill")] and any("chưa chạy bản mới (máy chủ quá tải)" in p for p in probs), (ev, probs))
    ev, probs, says = run_restart(sua, {"cloudphoned": "dead", "bluestream": "new", "cpapi": "new"})
    ck("(như 05/12d) cloudphoned ĐỌC ĐƯỢC là đã chết, dịch vụ khác chạy → vẫn tự bật ngay",
       [e for e in ev if e[0] == "start"] == [("start", "cloudphoned")] and not probs, (ev, probs, says[-3:]))
    ev, probs, says = run_restart(sua, {"cloudphoned": "old", "bluestream": "new", "cpapi": "new"})
    ck("(như 05/12d) tắt bản cũ, bảng không bật lại, đọc được là không chạy → 45 giây sau tự bật",
       ev[0] == ("kill", "cloudphoned") and [e for e in ev if e[0] == "start"] == [("start", "cloudphoned")] and not probs, (ev, probs))

    # ---------------------------------------------------------------- 3. vừa tắt bản cũ + không đọc được
    print("3. vừa tắt bản cũ mà không đọc được danh sách → dựa vào nhật ký dịch vụ")
    ev, probs, says = run_restart(sua, {"cloudphoned": "old", "bluestream": "new", "cpapi": "new"}, unknown_after_kill=True, log_after_kill_at=20, mark_at=70)
    ck("nhật ký có dòng mới sau lúc tắt (bảng đã bật lại, bản mới khởi động chậm) → KHÔNG tự bật thêm, chờ thấy dòng khởi động",
       ("kill", "cloudphoned") in ev and not [e for e in ev if e[0] == "start"] and not probs
       and any("bản mới đã chạy" in x for x in says), (ev, probs, says[-3:]))
    ev, probs, says = run_restart(sua, {"cloudphoned": "old", "bluestream": "new", "cpapi": "new"}, unknown_after_kill=True)
    ck("nhật ký im lặng 45 giây (bảng tắt / treo) → vẫn tự bật (như 05/12d) dù không đọc được danh sách",
       ("kill", "cloudphoned") in ev and [e for e in ev if e[0] == "start"] == [("start", "cloudphoned")] and not probs
       and any("tự bật: pid" in x for x in says), (ev, probs, says[-4:]))

    # ---------------------------------------------------------------- 4. svc_start_direct
    print("4. svc_start_direct: không đọc được → không bật thêm (trừ khi chính mình vừa tắt)")
    st = []
    class _P:
        def __init__(self, cmd, **kw): st.append(cmd); self.pid = 77
    td = tempfile.mkdtemp(prefix="cb_2212h_sd_")
    saved = {k: getattr(sua, k) for k in ("procs", "ps", "B", "LOGS")}
    try:
        sua.procs = lambda rx: unknown_list(sua); sua.ps = lambda s, t=90: ""; sua.B, sua.LOGS = td, os.path.join(td, "logs")
        with mock.patch.object(sua.subprocess, "Popen", _P):
            r1 = sua.svc_start_direct("cloudphoned")
            r2 = sua.svc_start_direct("cloudphoned", killed=True)
    finally:
        for k, v in saved.items(): setattr(sua, k, v)
        shutil.rmtree(td, ignore_errors=True)
    ck("killed=False + không đọc được → « KHÔNG tự bật … tránh chạy 2 bản », không Popen", r1.startswith("KHÔNG tự bật") and len(st) == 1, (r1, st))
    ck("killed=True + không đọc được → vẫn bật (pid …)", r2 == "pid 77" and len(st) == 1, (r2, st))

    # ---------------------------------------------------------------- 5. ensure_running
    print("5. bước 3 (mở lại bảng): netstat + PowerShell cùng quá giờ → để nguyên")
    r, ev, says = run_ensure(sua, None, unknown_list(sua), unknown_list(sua))
    ck("netstat quá giờ + không đọc được tiến trình → KHÔNG tắt / mở lại bảng, nói rõ « không kiểm được »",
       r is None and not ev and any("không kiểm được dịch vụ" in x for x in says), (r, ev, says))
    r, ev, says = run_ensure(sua, {8000}, unknown_list(sua), unknown_list(sua))
    ck("cổng phát hình đang mở → coi là đang chạy (như cũ)", r is None and not ev, (r, ev))
    r, ev, says = run_ensure(sua, set(), unknown_list(sua), unknown_list(sua))
    ck("netstat ĐỌC ĐƯỢC là mọi cổng đóng (dịch vụ chết thật) → vẫn mở lại bảng tự bật A→Z",
       r == "LAUNCHED" and any("panel.py" in e[1] for e in ev if e[0] == "start"), (r, ev, says[-2:]))
    r, ev, says = run_ensure(sua, None, [], [])
    ck("netstat quá giờ nhưng đọc được là không có tiến trình nào → mở lại bảng (như cũ)", r == "LAUNCHED", (r, ev, says[-2:]))

# ---------------------------------------------------------------- 6. bước kiểm (4/6) + đồng bộ 2 file
print("\n=== chung ===")
SUA = rd("windows", "sua-tat-ca.py"); SMT = rd("realphone", "sua-may-that.py")
for label, src in (("sua-tat-ca", SUA), ("sua-may-that", SMT)):
    m = re.search(r'    for svc in \("cloudphoned", "bluestream"\):\n        pr = procs\(SVC_RX\[svc\]\); n = len\(pr\)\n        if procs_unknown\(pr\):[^\n]*\n'
                  r'            say\(f"   \? \{SVC_VN\[svc\]\}: không đếm được tiến trình[^\n]*; continue\n', src)
    ck(f"{label}: bước kiểm — không đọc được → « ? không đếm được » + continue (không báo « 0 bản »)", bool(m))
def body(src, start, stop):
    i = src.index(start); return src[i:src.index(stop, i)]
for a, b in (("class _Procs(list):", "def py_cmdlines():"), ("def svc_start_direct(", "    cmd = [svc_python(saved)]"),
             ("def ensure_running(c):", "    pans = panel_procs()")):
    ck(f"hai file giống hệt đoạn « {a} »", body(SUA, a, b) == body(SMT, a, b))
rs = lambda s: body(s, "def restart_services(", "# ------------------------------------------------------------------ 3.")
ck("hai file giống hệt các dòng 22/12h trong restart_services",
   [l for l in rs(SUA).splitlines() if "22/12h" in l or "since_k" in l or "procs_unknown" in l]
   == [l for l in rs(SMT).splitlines() if "22/12h" in l or "since_k" in l or "procs_unknown" in l]
   and sum("procs_unknown" in l for l in rs(SUA).splitlines()) == 2)

# ---------------------------------------------------------------- 7. phát hành
print("7. phát hành 22/12h / 22/12r6")
sua, smt = MODS[0][1], MODS[1][1]
ck('sua-tat-ca VER ≥ "22/12h" + nhật ký 22/12h', bool(re.fullmatch(r"22/12[h-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+", sua.VER)) and "#        22/12h — 🩺 MÁY CHỦ QUÁ TẢI BÁO OAN" in SUA)
ck('sua-may-that VER ≥ "22/12r6" + nhật ký 22/12r6', bool(re.fullmatch(r"(?:22/12r([6-9]|\d\d)|23/12r\d+|26/12r\d+)", smt.VER)) and "#        22/12r6 — 🩺 máy chủ quá tải" in SMT)
g1 = int(re.search(r"cb-gen: (\d+)", SUA).group(1)); g2 = int(re.search(r"cb-gen: (\d+)", SMT).group(1))
ck("cb-gen tăng (sua-tat-ca ≥ 2026122208 · sua-may-that ≥ 2026122206)", g1 >= 2026122208 and g2 >= 2026122206, (g1, g2))
grd = load("guard_2212h", ".github", "guard", "check.py")
ck("guard: cả 2 file phải có « def procs_unknown( »",
   "def procs_unknown(" in grd.MUST["windows/sua-tat-ca.py"] and "def procs_unknown(" in grd.MUST["realphone/sua-may-that.py"])
ck("giữ #205 (bluestream: sess.last_rx = time.time() + 15 giây)",
   "sess.last_rx = time.time()" in rd("windows", "bluestream.py") and "if time.time() - self.last_rx <= 15:" in rd("windows", "bluestream.py"))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

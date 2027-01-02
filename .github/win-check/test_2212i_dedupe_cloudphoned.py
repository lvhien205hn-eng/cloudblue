# -*- coding: utf-8 -*-
"""22/12i · dọn bản nhận đơn (cloudphoned) THỪA — win7 22/12 có 5 bản cùng chạy.

cloudphoned không giữ cổng nên bản thừa không tự thoát; bản nào cũng nhận đơn + chạy lệnh phonectl / adb riêng → máy chủ càng quá tải.
Bước kiểm thấy > 1 bản → tắt bản thừa, GIỮ bản do bảng CloudBlue quản (cha là panel.py / BlueRobloxServer.exe); bảng không quản bản nào
→ giữ bản mới nhất; ≥ 2 bản do bảng quản (nhiều bảng) → không tắt, chỉ báo. Đang tạo máy → chờ xong. --chi-kiem / MAY_CHINH: không tắt gì.
Kiểm cả sua-tat-ca.py lẫn realphone/sua-may-that.py.
"""
import contextlib, importlib.util, io, os, re, sys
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


PANEL = r"pythonw.exe C:\Py\pythonw.exe C:\blue\panel.py --auto"
EXE = r"BlueRobloxServer.exe C:\blue\BlueRobloxServer.exe"


class Box:
    """Máy chủ giả: danh sách (pid, tuổi, cha, dòng lệnh cha) · kill() xoá khỏi danh sách (trừ pid 'cứng đầu')."""
    def __init__(self, rows, stubborn=(), creating="none", fail_reads=()):
        self.rows = list(rows); self.killed = []; self.stubborn = set(stubborn); self.creating = creating
        self.reads = 0; self.fail_reads = set(fail_reads); self.calls = []; self.sua = None

    def tree(self, rx, busy_rx=None, t=60):
        self.reads += 1; self.calls.append((busy_rx, t))
        if self.reads in self.fail_reads: return None
        r = self.sua._Procs(self.rows); r.busy = [555] if (busy_rx and self.creating == "busy") else []
        return r

    def kill(self, pid):
        self.killed.append(pid)
        if pid not in self.stubborn: self.rows = [r for r in self.rows if r[0] != pid]

def dedupe(sua, box):
    box.sua = sua
    with mock.patch.object(sua, "svc_tree", side_effect=box.tree), mock.patch.object(sua, "kill", side_effect=box.kill), \
         mock.patch.object(sua, "procs", side_effect=AssertionError("không gọi procs riêng — đọc 1 lần bằng svc_tree")), \
         mock.patch.object(sua, "wait_not_creating", side_effect=AssertionError("không được chờ")):
        return sua.dedupe_cloudphoned()


MODS = [("sua-tat-ca (cloud phone)", load("sua_2212i", "windows", "sua-tat-ca.py")),
        ("sua-may-that (máy thật)", load("smt_2212i", "realphone", "sua-may-that.py"))]

for label, sua in MODS:
    print(f"\n=== {label} ===")
    # ---------------------------------------------------------------- 1. svc_tree: đọc dòng PowerShell
    print("1. svc_tree(): pid | tuổi | cha | dòng lệnh cha · thiếu CB_PS_OK → None")
    seen = []
    out = ("BUSY 777\r\n4001|7200|3000|pythonw.exe C:\\Py\\pythonw.exe C:\\blue\\panel.py --auto\r\n4002|3600|9999|\r\n"
           "4003|60|0|\r\nrác\r\nCB_PS_OK\r\n")
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: (seen.append((s, t)) or out)):
        r = sua.svc_tree(sua.SVC_RX["cloudphoned"], sua.CREATE_RX, 120)
    ck("đọc 3 dòng (bỏ dòng rác) đúng pid / tuổi / cha / dòng lệnh cha + .busy = [777]",
       list(r) == [(4001, 7200, 3000, r"pythonw.exe C:\Py\pythonw.exe C:\blue\panel.py --auto"), (4002, 3600, 9999, ""), (4003, 60, 0, "")]
       and r.busy == [777], (list(r), getattr(r, "busy", None)))
    s0, t0 = seen[0] if seen else ("", 0)
    ck("PowerShell: chỉ hỏi WMI tiến trình python (lọc WQL), -ErrorAction Stop trong try/catch, hỏi riêng từng cha (lỗi → exit 4), "
       "cha chỉ tính khi bật TRƯỚC con, dòng BUSY theo CREATE_RX, cuối có CB_PS_OK, chờ đúng 120 giây",
       "Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" -ErrorAction Stop" in s0 and "catch { exit 3 }" in s0
       and "('ProcessId=' + $_.ParentProcessId) -ErrorAction Stop } catch { exit 4 }" in s0 and "$pp.CreationDate -le $_.CreationDate" in s0
       and "'BUSY ' + $_.ProcessId" in s0 and sua.CREATE_RX.replace("'", "''") in s0 and s0.rstrip().endswith("'CB_PS_OK'")
       and "cloudphoned\\.py\\W*$" in s0 and "@RX@" not in s0 and "@BUSY@" not in s0 and t0 == 120, (s0[:400], t0))
    seen.clear()
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: (seen.append((s, t)) or "CB_PS_OK")):
        r = sua.svc_tree(sua.SVC_RX["cloudphoned"])
    ck("không có busy_rx → không có dòng BUSY trong lệnh, .busy = [], chờ 60 giây",
       list(r) == [] and r.busy == [] and "BUSY" not in seen[0][0] and seen[0][1] == 60, (seen[0][0][:200], seen[0][1]))
    with mock.patch.object(sua, "ps", side_effect=lambda s, t=90: "4001|7200|3000|x\r\n"):
        r = sua.svc_tree(sua.SVC_RX["cloudphoned"])
    ck("thiếu CB_PS_OK (quá giờ / lỗi) → None (không đoán)", r is None, r)
    ck("PANEL_RX nhận panel.py / panel.pyw / BlueRobloxServer.exe, không nhận cloudphoned / cmd",
       all(sua.PANEL_RX.search(x) for x in (PANEL, EXE, r"pythonw.exe C:\blue\panel.pyw")) and not any(
           sua.PANEL_RX.search(x) for x in ("", r"python.exe C:\Py\python.exe -u run.py cloudphoned.py", r"cmd.exe /c start", "panelx.py")))

    # ---------------------------------------------------------------- 2. dedupe_cloudphoned
    print("2. dedupe_cloudphoned()")
    b = Box([(11, 9000, 5, PANEL)])
    ck("1 bản → không làm gì, không tắt", dedupe(sua, b) == "" and not b.killed and b.reads == 1, (b.killed, b.reads))
    rows = [(11, 9000, 5, ""), (12, 7000, 6, ""), (13, 5000, 1, PANEL), (14, 3000, 7, ""), (15, 100, 8, "")]
    b = Box(rows)
    m = dedupe(sua, b)
    ck("win7: 5 bản, 1 bản do bảng quản → tắt 4 bản thừa, GIỮ bản của bảng (pid 13)",
       sorted(b.killed) == [11, 12, 14, 15] and [r[0] for r in b.rows] == [13] and m.startswith("✓ đã tắt 4/4") and "giữ pid 13 (do bảng CloudBlue quản)" in m, (b.killed, m))
    ck("đọc 1 lần (kèm lệnh tạo / nâng máy, chờ DEDUPE_PS_S = 120 giây) trước khi tắt + 1 lần sau khi tắt",
       sua.DEDUPE_PS_S == 120 and b.calls == [(sua.CREATE_RX, 120), (None, 120)], b.calls)
    b = Box([(21, 9000, 5, ""), (22, 50, 6, ""), (23, 4000, 7, "")])
    m = dedupe(sua, b)
    ck("không bản nào do bảng quản (bảng đã tắt) → giữ bản MỚI nhất (tuổi nhỏ nhất, pid 22)",
       sorted(b.killed) == [21, 23] and [r[0] for r in b.rows] == [22] and "giữ pid 22 (mới nhất" in m, (b.killed, m))
    b = Box([(31, 9000, 5, PANEL), (32, 800, 6, EXE), (33, 50, 7, "")])
    m = dedupe(sua, b)
    ck("(22/12k · win7) 2 bản do 2 bảng quản + 1 bản mồ côi → CHỈ tắt bản mồ côi, giữ 2 bản của bảng, báo đóng bớt bảng / khởi động lại",
       b.killed == [33] and sorted(r[0] for r in b.rows) == [31, 32] and m.startswith("⚠ đã tắt 1/1 bản nhận đơn thừa (pid 33)")
       and "còn 2 bản do 2 bảng CloudBlue cùng quản (pid 31, 32) — KHÔNG tự tắt" in m, (b.killed, m))
    b = Box([(34, 9000, 5, PANEL), (35, 800, 6, EXE)])
    m = dedupe(sua, b)
    ck("2 bản đều do bảng quản, không bản mồ côi → không tắt gì, chỉ báo", not b.killed and m.startswith("⚠ 2 bản do 2 bảng CloudBlue cùng quản"), (b.killed, m))
    b = Box([(36, 9000, 5, PANEL), (37, 800, 6, PANEL), (38, 60, 7, ""), (39, 30, 8, ""), (40, 20, 9, "")])
    m = dedupe(sua, b)
    ck("đúng cảnh win7: 5 bản = 2 bảng + 3 mồ côi → tắt 3 mồ côi, còn 2", sorted(b.killed) == [38, 39, 40] and sorted(r[0] for r in b.rows) == [36, 37]
       and m.startswith("⚠ đã tắt 3/3"), (b.killed, m))
    b = Box([(41, 9000, 5, PANEL), (42, 50, 6, "")], fail_reads={1})
    m = dedupe(sua, b)
    ck("không đọc được lần đầu → thử lại 1 lần, được thì dọn như thường", b.killed == [42] and b.reads == 3 and m.startswith("✓ đã tắt 1/1"), (b.killed, b.reads, m))
    b = Box([(43, 9000, 5, PANEL), (44, 50, 6, "")], fail_reads={1, 2})
    m = dedupe(sua, b)
    ck("không đọc được cả 2 lần → không tắt gì, báo « lượt sau dọn »", not b.killed and b.reads == 2 and m.startswith("? không đọc được"), (b.killed, m))
    b = Box([(61, 9000, 5, PANEL), (62, 50, 6, "")], creating="busy")
    m = dedupe(sua, b)
    ck("đang tạo / nâng máy khách → không tắt gì, lượt sau dọn (bản thừa có thể đang giữ đơn đó)",
       not b.killed and m.startswith("⚠ đang tạo / nâng máy khách") and "lượt sau dọn" in m, (b.killed, m))
    b = Box([(81, 9000, 5, PANEL), (82, 50, 6, ""), (83, 40, 6, "")], stubborn={83})
    m = dedupe(sua, b)
    ck("1 bản không tắt được → ⚠ + nói rõ pid chưa tắt được", m.startswith("⚠ đã tắt 1/2") and "chưa tắt được pid 83" in m, m)

    # ---------------------------------------------------------------- 3. bước kiểm (4/6) gọi dọn đúng lúc
    print("3. bước kiểm: > 1 bản nhận đơn → dọn rồi đếm lại")
    src = rd(*(("windows", "sua-tat-ca.py") if sua is MODS[0][1] else ("realphone", "sua-may-that.py")))
    i = src.index('    for svc in ("cloudphoned", "bluestream"):\n        pr = procs(SVC_RX[svc]); n = len(pr)')
    j = src.index("    return probs", i)
    loop_src = "def _loop(c):\n    probs = []\n" + src[i:j] + "    return probs\n"

    def run_loop(counts, only_check=False, chinh=False, after=None):
        says, calls = [], []
        state = {"cloudphoned": counts[0], "bluestream": counts[1]}

        def procs(rx):
            k = "cloudphoned" if "cloudphoned" in rx else "bluestream"
            return [(1000 + x, 10) for x in range(state[k])]

        def dd():
            calls.append(1)
            if after is not None: state["cloudphoned"] = after
            return "✓ đã tắt 4/4 bản nhận đơn thừa (pid …) — giữ pid 13 (do bảng CloudBlue quản)"
        ns = {"procs": procs, "procs_unknown": sua.procs_unknown, "SVC_RX": sua.SVC_RX, "SVC_VN": sua.SVC_VN, "ONLY_CHECK": only_check,
              "may_chinh": lambda c=None: chinh, "dedupe_cloudphoned": dd, "say": lambda *a: says.append(" ".join(map(str, a)))}
        exec(loop_src, ns)
        return ns["_loop"]({}), says, calls

    probs, says, calls = run_loop((5, 1), after=1)
    ck("5 bản → gọi dọn 1 lần → đếm lại 1 → « ✓ đang chạy », không báo lỗi",
       calls == [1] and not probs and any("5 bản cùng chạy (nên chỉ 1) → dọn bản thừa" in x for x in says)
       and any("✓ nhận đơn" in x and "đang chạy" in x for x in says), (probs, says))
    probs, says, calls = run_loop((5, 1), only_check=True)
    ck("lệnh kiểm (--chi-kiem) → KHÔNG dọn, chỉ báo « 5 bản »", not calls and any("5 bản" in p for p in probs), (probs, calls))
    probs, says, calls = run_loop((5, 1), chinh=True)
    ck("máy chính (MAY_CHINH) → KHÔNG dọn", not calls and any("5 bản" in p for p in probs), (probs, calls))
    probs, says, calls = run_loop((1, 2))
    ck("chỉ dọn nhận đơn: phát hình 2 bản → không gọi dọn, vẫn báo", not calls and any("phát hình" in p and "2 bản" in p for p in probs), (probs, calls))
    probs, says, calls = run_loop((3, 1), after=3)
    ck("dọn không hết (vẫn 3 bản) → vẫn báo « 3 bản » để admin thấy", calls == [1] and any("3 bản" in p for p in probs), (probs, says))

# ---------------------------------------------------------------- 4. đồng bộ 2 file + phát hành
print("\n=== chung ===")
SUA = rd("windows", "sua-tat-ca.py"); SMT = rd("realphone", "sua-may-that.py")
def body(src, a, b):
    i = src.index(a); return src[i:src.index(b, i)]
ck("hai file giống hệt PANEL_RX + DEDUPE_PS_S + SVC_TREE_PS + svc_tree + dedupe_cloudphoned", body(SUA, "PANEL_RX = re.compile", "def panel_procs():") == body(SMT, "PANEL_RX = re.compile", "def panel_procs():"))
ck("hai file giống hệt đoạn gọi dọn ở bước kiểm",
   body(SUA, "        if svc == \"cloudphoned\" and n > 1", "        say(f\"   {'✓'") == body(SMT, "        if svc == \"cloudphoned\" and n > 1", "        say(f\"   {'✓'"))
sua, smt = MODS[0][1], MODS[1][1]
ck('sua-tat-ca VER ≥ "22/12i" + nhật ký 22/12i + 22/12j + 22/12k', bool(re.fullmatch(r"22/12[i-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+", sua.VER)) and "#        22/12j — 🧹" in SUA and "#        22/12k — 🧹" in SUA and "#        22/12i — 🧹 DỌN BẢN NHẬN ĐƠN THỪA" in SUA, sua.VER)
ck('sua-may-that VER ≥ "22/12r7" + nhật ký 22/12r7 + 22/12r8 + 22/12r9', bool(re.fullmatch(r"(?:22/12r([7-9]|\d\d)|23/12r\d+|26/12r\d+)", smt.VER)) and "#        22/12r8 — 🧹" in SMT and "#        22/12r9 — 🧹" in SMT and "#        22/12r7 — 🧹 dọn bản nhận đơn" in SMT, smt.VER)
g1 = int(re.search(r"cb-gen: (\d+)", SUA).group(1)); g2 = int(re.search(r"cb-gen: (\d+)", SMT).group(1))
ck("cb-gen tăng (sua-tat-ca ≥ 2026122211 · sua-may-that ≥ 2026122209)", g1 >= 2026122211 and g2 >= 2026122209, (g1, g2))
grd = load("guard_2212i", ".github", "guard", "check.py")
ck("guard: cả 2 file phải có « def dedupe_cloudphoned( »",
   "def dedupe_cloudphoned(" in grd.MUST["windows/sua-tat-ca.py"] and "def dedupe_cloudphoned(" in grd.MUST["realphone/sua-may-that.py"])
ck("kill() vẫn KHÔNG dùng /T (giữ lệnh con / giả lập)", 'def kill(pid): return run(["taskkill", "/PID", str(pid), "/F"], 30)' in SUA
   and 'def kill(pid): return run(["taskkill", "/PID", str(pid), "/F"], 30)' in SMT)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

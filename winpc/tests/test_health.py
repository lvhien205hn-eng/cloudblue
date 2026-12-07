# -*- coding: utf-8 -*-
"""07.12c · 🩺 sức khoẻ máy (pcagent hl_parse / hl_gpu_parse / Agent.hl_*): đọc nhật ký sập, GPU, RAM — chỉ đọc.
   python winpc/tests/test_health.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "lib")); sys.path.insert(0, os.path.join(HERE, "..", "agent")); sys.path.insert(0, HERE)
import pcagent as A
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓ " + name)
    else: FAIL += 1; print("  ✗ " + name + ("  → " + repr(extra)[:400] if extra != "" else ""))


NOW = 1796614400
print("1. hl_parse — nhật ký sập")
txt = "\n".join([
    "BOOT=%d" % (NOW - 35),
    "EV=%d|41|278|The system has rebooted without cleanly shutting down first. BugcheckCode 278" % (NOW - 60),
    "EV=%d|6008|10:31:20 AM|The previous system shutdown at 10:31:20 AM was unexpected." % (NOW - 50),
    "EV=%d|1001|0x00000116 (0xffff, 0x1)|The computer has rebooted from a bugcheck.  The bugcheck was: 0x00000116 (0xffffa50c, 0x1)." % (NOW - 30),
    "EV=%d|41|0|The system has rebooted without cleanly shutting down first." % (NOW - 7 * 3600),
    "EV=%d|1074|C:\\Windows\\system32\\shutdown.exe (HOST)|The process C:\\Windows\\system32\\shutdown.exe (HOST) has initiated the restart of computer" % (NOW - 3 * 3600),
    "EV=%d|1074|x|The process C:\\Windows\\servicing\\TrustedInstaller.exe (HOST) has initiated the restart" % (NOW - 30 * 3600),
    "EV=%d|41|0|old" % (NOW - 50 * 3600),
    "EV=%d|41|0|qua 3 ngay → bo" % (NOW - 80 * 3600),
    "EV=rac|41|0|x", "WHEA=12", "NV=3", "NVT=%d" % (NOW - 600), "DMP=1", "RAM=16,16,16,16,16,16,16", "SLOTS=8", "linh tinh",
])
r = A.hl_parse(txt, NOW)
ck("41 + 6008 + 1001 của cùng 1 lần sập (≤ 120 giây) gộp 1 · lấy mã màn xanh 0x116 · 24h = 2 lần, 3 ngày = 3 lần (bỏ sự kiện > 72 giờ)",
   r["n24"] == 2 and r["n72"] == 3 and r["codes"] == ["0x00000116"] and NOW - 60 <= r["last"] <= NOW - 30, r)
ck("treo cứng / mất điện (41 không mã) đếm riêng = 2 · BOOT", r["hang"] == 2 and r["boot"] == NOW - 35, r)
ck("1074 → ai khởi động lại (mới nhất trước): shutdown.exe, TrustedInstaller.exe", r["rs"] == [[NOW - 3 * 3600, "shutdown.exe"], [NOW - 30 * 3600, "TrustedInstaller.exe"]], r["rs"])
ck("WHEA / NV / NVT / DMP / RAM / SLOTS", r["whea"] == 12 and r["nv"] == 3 and r["nvt"] == NOW - 600 and r["dmp"] == 1 and r["ram"] == [16] * 7 and r["slots"] == 8, r)
e = A.hl_parse("", NOW)
ck("đầu ra rỗng (PowerShell lỗi) → 0 lần, không ném lỗi", e["n24"] == 0 and e["n72"] == 0 and e["codes"] == [] and e["last"] is None, e)
r41 = A.hl_parse("EV=%d|41|0x0000009c|x" % (NOW - 100), NOW)
ck("41 có BugcheckCode dạng 0x… → mã 0x9c", r41["codes"] == ["0x0000009c"] and r41["hang"] == 0, r41)

print("2. hl_gpu_parse — nvidia-smi")
g = A.hl_gpu_parse("83, 97, 176.52, 180.00\n61, [N/A], [N/A], [N/A]\n\nrac")
ck("2 card: [83, 97, 177, 180] và [61, None, None, None] · dòng rác bỏ", g == [[83, 97, 177, 180], [61, None, None, None]], g)
ck("rỗng → []", A.hl_gpu_parse("") == [])


class Fake:
    pass


print("3. Agent.hl_* — giữ nhiệt cao nhất 1 giờ, info.health")
ag = A.Agent.__new__(A.Agent)
ag.hl_res = None; ag.hl_at = 0.0; ag.hl_gpu = None; ag.hl_gt = 0.0; ag.hl_tmax = []; ag.hl_smi = None
ck("chưa đo gì → info.health None", ag.hl_info(NOW) is None)
ag.hl_gpu_tick(NOW - 4000, [[95, 99, 180, 180]])                     # quá 1 giờ → không tính
ag.hl_gpu_tick(NOW - 1200, [[91, 99, 180, 180], [60, 10, 40, 120]])
ag.hl_gpu_tick(NOW - 10, [[74, 80, 150, 180], [58, 5, 30, 120]])
ag.hl_scan_tick(NOW - 100, r)
h = ag.hl_info(NOW)
ck("info.health: c = kết quả đọc nhật ký · g = lần đo mới nhất · tmax = 91 (bỏ lần 95°C quá 1 giờ)",
   h["c"] is r and h["g"] == [[74, 80, 150, 180], [58, 5, 30, 120]] and h["tmax"] == 91, h)
h2 = ag.hl_info(NOW + 4000)
ck("kết quả cũ (nhật ký > 1 giờ, GPU > 5 phút) → không báo", h2 is None, h2)
ck("không có nvidia-smi → hl_gpu_tick bỏ qua, không lỗi", A.hl_gpu_sample("") is None)

print("4. HL_PS — PowerShell 5.0 / Windows 1511: không dùng cú pháp mới")
ck("không dùng ?? / ?. / -Parallel / ternary; có exit 0", all(x not in A.HL_PS for x in (" ?? ", "?.", "-Parallel", " ? ")) and A.HL_PS.rstrip().endswith("exit 0"))
if os.name == "nt" and "--that" in sys.argv:
    real = A.hl_scan()
    print("   máy này:", {k: real.get(k) for k in ("n24", "n72", "codes", "hang", "whea", "nv", "dmp", "ram", "slots", "boot")}, "rs:", real.get("rs"))
    ck("chạy thật trên Windows: có BOOT + RAM", bool(real.get("boot")) and bool(real.get("ram")), real)
    smi = A.hl_smi_path(); print("   nvidia-smi:", smi or "(không có)", A.hl_gpu_sample(smi) if smi else "")

print("\nKẾT QUẢ: %d đạt · %d lỗi" % (OK, FAIL))
sys.exit(1 if FAIL else 0)

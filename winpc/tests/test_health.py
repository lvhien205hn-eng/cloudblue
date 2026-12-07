# -*- coding: utf-8 -*-
"""07.12c · 🩺 sức khoẻ máy (pcagent hl_parse / hl_gpu_parse / Agent.hl_*): đọc nhật ký sập, GPU, RAM — chỉ đọc.
   python winpc/tests/test_health.py"""
import os, struct, sys, uuid
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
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

rv = A.hl_parse("\n".join([r"VGA=NVIDIA GeForce GTX 1080|27.21.14.6677|PCI\VEN_10DE&DEV_1B80&SUBSYS_1|0|20210610",
                            r"VGA=Microsoft Basic Display Adapter|10.0.10586.0|PCI\VEN_10DE&DEV_1C03&SUBSYS_2|0|",
                            r"VGA=Parsec Virtual Display Adapter|0.45.0.0|ROOT\DISPLAY\0000|0|20240125",
                            r"VGA=GTX 1060|21.21.13.7654|PCI\VEN_10DE&DEV_1C03|43|rac"]), NOW)
ck("07.12d VGA: tên · bản NVIDIA đổi về 466.77 / 376.54 · 10DE:1B80 · mã lỗi 43 · màn hình ảo không có mã hãng",
   rv["vga"] == [["NVIDIA GeForce GTX 1080", "466.77", "10DE:1B80", 0, "20210610"], ["Microsoft Basic Display Adapter", "10.0.10586.0", "10DE:1C03", 0, ""],
                 ["Parsec Virtual Display Adapter", "0.45.0.0", "", 0, "20240125"], ["GTX 1060", "376.54", "10DE:1C03", 43, "rac"]], rv.get("vga"))
ck("hl_drv_ver: 32.0.15.8278 → 582.78 · hãng khác giữ nguyên", A.hl_drv_ver("32.0.15.8278", "10de") == "582.78" and A.hl_drv_ver("31.0.101.2125", "8086") == "31.0.101.2125")
ck("HL_PS có đọc Win32_VideoController", "Win32_VideoController" in A.HL_PS)

rw = A.hl_parse("\n".join(["WH=19|Processor Core|Corrected Machine Check|Cache Hierarchy Error|66|"] * 5
                           + ["WH=18|Processor Core|Machine Check Exception|Bus/Interconnect Error|0|",
                              r"WH=17|PCI Express Root Port|Advanced Error Reporting (PCI Express)|||PCI\VEN_8086&DEV_6F08&SUBSYS_0", "WH=rac"]), NOW)
w = rw.get("wh") or {}
ck("07.12e WHEA chi tiết: 8 dòng · 1 lỗi NẶNG (18) · nhóm nhiều nhất 5× CPU cache · CPU 2 (APIC 66 ≥ 64) 5 lỗi, CPU 1 1 lỗi · khe PCIe 8086:6F08",
   w.get("n") == 8 and w.get("fatal") == 1 and w["top"][0] == [5, 19, "Processor Core", "Cache Hierarchy Error"] and w["cpu"] == [1, 5]
   and w["apic"][0] == [66, 5] and w["dev"] == [["8086:6F08", 1]], w)
ck("không có dòng WH → không có khoá wh", "wh" not in A.hl_parse("WHEA=0", NOW))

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

print("3b. 07.12d · 🛠 chỉnh ổn định VPS GPU (TDR + tắt ASPM khe PCIe) — registry / powercfg GIẢ")
Q_ON = "  Possible Setting Index: 002\n    Current AC Power Setting Index: 0x00000001\n    Current DC Power Setting Index: 0x00000002\n"
Q_OFF = "    Chỉ số cài đặt nguồn AC hiện tại: 0x00000000\n    Chỉ số cài đặt nguồn DC hiện tại: 0x00000000\n"
ck("tune_hex_idx: tiếng Anh / tiếng Việt / rỗng", A.tune_hex_idx(Q_ON) == (1, 2) and A.tune_hex_idx(Q_OFF) == (0, 0) and A.tune_hex_idx("") == (None, None))


class FakeRun:
    def __init__(self): self.calls = []; self.aspm = (1, 2)
    def __call__(self, argv, **kw):
        self.calls.append(argv[1:])
        if argv[1] == "/setacvalueindex": self.aspm = (int(argv[-1]), self.aspm[1])
        if argv[1] == "/setdcvalueindex": self.aspm = (self.aspm[0], int(argv[-1]))
        o = Fake(); o.stdout = "Current AC Power Setting Index: 0x%08x\nCurrent DC Power Setting Index: 0x%08x\n" % self.aspm; return o


GD, AU, WU = A.TUNE_GD_KEY, A.TUNE_AU_KEY, A.TUNE_WU_KEY
regd = {(GD, "TdrDelay"): 3, (AU, "AUOptions"): 4}
reg1 = (lambda k, n: regd.get((k, n)), lambda k, n, v: regd.__setitem__((k, n), v))
fr = FakeRun()
t1 = A.tune_apply(run=fr, reg=reg1)
ck("lần 1: TdrDelay 3→10, TdrDdiDelay (chưa có)→20, ASPM 1/2→0/0 + setactive",
   regd[(GD, "TdrDelay")] == 10 and regd[(GD, "TdrDdiDelay")] == 20 and t1["tdr"] == [10, 20]
   and t1["aspm"] == [0, 0] and ["/setactive", "SCHEME_CURRENT"] in fr.calls, (regd, t1, fr.calls))
ck("07.12f Windows Update: AUOptions 4 (tự cài) → 2 (chỉ báo), NoAutoRebootWithLoggedOnUsers → 1, ExcludeWUDriversInQualityUpdate → 1 · 6 thay đổi",
   t1["wu"] == [2, 1, 1] and regd[(AU, "AUOptions")] == 2 and regd[(AU, "NoAutoRebootWithLoggedOnUsers")] == 1
   and regd[(WU, "ExcludeWUDriversInQualityUpdate")] == 1 and len(t1["chg"]) == 6, (regd, t1))
fr2 = FakeRun(); fr2.aspm = (0, 0)
regd2 = {(GD, "TdrDelay"): 30, (GD, "TdrDdiDelay"): 20, (AU, "AUOptions"): 2, (AU, "NoAutoRebootWithLoggedOnUsers"): 1, (WU, "ExcludeWUDriversInQualityUpdate"): 1}
t2 = A.tune_apply(run=fr2, reg=(lambda k, n: regd2.get((k, n)), lambda k, n, v: regd2.__setitem__((k, n), v)))
ck("đã đúng (TdrDelay 30 ≥ 10 giữ nguyên, WU đúng, ASPM 0) → không đổi gì, chỉ hỏi",
   t2["chg"] == [] and regd2[(GD, "TdrDelay")] == 30 and all(c[0] == "/query" for c in fr2.calls), (t2, fr2.calls))
import tempfile
tmpd = tempfile.mkdtemp(prefix="cbtune-")
ag2 = A.Agent.__new__(A.Agent)
ag2.cfg = {}; ag2.last_manifest = {}; ag2.hl_res = {"vga": [["GTX 1080", "466.77", "10DE:1B80", 0, ""]], "boot": 1000}; ag2.hl_smi = ""; ag2.tune_res = None
ag2.hl_at = 0.0; ag2.hl_gpu = None; ag2.hl_gt = 0.0; ag2.hl_tmax = []
ag2.base = tmpd; ag2.logs_ = []; ag2._log = ag2.logs_.append


class S_:
    def exists(self, p): return os.path.exists(p)
    def now(self): return 5000
    def read_text(self, p):
        with open(p, encoding="utf-8") as f: return f.read()
    def write_text(self, p, t):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f: f.write(t)


ag2.s = S_()
os.makedirs(os.path.join(tmpd, "logs"), exist_ok=True)
r1 = ag2.tune_tick(srv_paths=(), apply=lambda log: {"tdr": [10, 20], "aspm": [0, 0], "chg": ["TdrDelay None→10"]}, boot=1000)
ck("Agent.tune_tick: card NVIDIA (theo VGA) → chỉnh · vừa đổi TDR, máy khởi động trước lúc đổi → rb=1 (chờ khởi động lại)", r1 == {"tdr": [10, 20], "aspm": [0, 0], "rb": 1}, r1)
r2 = ag2.tune_tick(srv_paths=(), apply=lambda log: {"tdr": [10, 20], "aspm": [0, 0], "chg": []}, boot=6000)
ck("sau khi máy khởi động lại (boot > lúc đổi) → hết rb", r2 == {"tdr": [10, 20], "aspm": [0, 0]}, r2)
ck("info.health có tune", ag2.hl_info(NOW) == {"tune": r2} or (ag2.hl_info(NOW) or {}).get("tune") == r2, ag2.hl_info(NOW))
ag2.last_manifest = {"pc_tune": False}
ck("admin tắt (bản kê pc_tune=false) → skip off, không gọi chỉnh", ag2.tune_tick(srv_paths=(), apply=lambda log: 1 / 0) == {"skip": "off"})
ag2.last_manifest = {}; ag2.hl_res = {"vga": [["Microsoft Hyper-V Video", "10.0", "1414:5353", 0, ""]]}
ck("không có card NVIDIA → skip nonv", ag2.tune_tick(srv_paths=(), apply=lambda log: 1 / 0) == {"skip": "nonv"})
ag2.hl_res = {"vga": [["GTX 1080", "466.77", "10DE:1B80", 0, ""]]}
ck("máy chủ cloud phone (có phonectl.py) → skip srv", ag2.tune_want(srv_paths=(os.path.join(tmpd, "logs"),)) == "srv")
os.makedirs(os.path.join(tmpd, "vm"), exist_ok=True); open(os.path.join(tmpd, "vm", "maymau.done"), "w").close()
ck("VPS ảo hoá (vm/maymau.done) → skip vm", ag2.tune_want(srv_paths=()) == "vm")

print("3c. 07.12g · 🔧 tự sửa driver VGA (card NVIDIA mã 32)")
ck("vh_parse: Start 4→3, sau khi sửa card về 0 → ok · vẫn 32 → không ok · không có card lỗi → n 0",
   A.vh_parse("N=1\nSTART=4\nSET=3\nAFTER=0") == {"n": 1, "start": 4, "set": 3, "after": [0], "ok": True}
   and A.vh_parse("N=1\nSTART=3\nAFTER=32")["ok"] is False and A.vh_parse("N=0\n") == {"n": 0})
ck("VH_PS chỉ đụng card NVIDIA mã 32 + dịch vụ nvlddmkm, không khởi động lại máy",
   "ConfigManagerErrorCode -eq 32" in A.VH_PS and "nvlddmkm" in A.VH_PS and "Restart-Computer" not in A.VH_PS and "shutdown" not in A.VH_PS.lower())
os.remove(os.path.join(tmpd, "vm", "maymau.done"))                 # bỏ dấu VPS ảo hoá của bài trên
ag2.last_manifest = {}; ag2.vh_res = None; ag2.vh_at = 0.0
ag2.hl_res = {"vga": [["NVIDIA GeForce GTX 1080", "560.94", "10DE:1B80", 32, "20240814"]]}
calls = []
v1 = ag2.vh_tick(run=lambda: calls.append(1) or {"n": 1, "start": 4, "set": 3, "after": [0], "ok": True}, now=NOW, srv_paths=())
ck("card 10DE mã 32 → chạy sửa 1 lần, ghi t · info.health.vh", calls == [1] and v1["ok"] and v1["t"] == NOW and (ag2.hl_info(NOW) or {}).get("vh") == v1, (calls, v1))
ck("trong 6 giờ không sửa lại", ag2.vh_tick(run=lambda: calls.append(2) or {}, now=NOW + 3600, srv_paths=()) is None and calls == [1])
ag2.vh_at = 0.0; ag2.hl_res = {"vga": [["NVIDIA GeForce GTX 1080", "560.94", "10DE:1B80", 0, ""], ["Parsec Virtual Display Adapter", "0.45", "", 32, ""]]}
ck("card NVIDIA chạy tốt (màn hình ảo lỗi 32 không tính) → không sửa", ag2.vh_tick(run=lambda: 1 / 0, now=NOW, srv_paths=()) is None)
ag2.hl_res = {"vga": [["NVIDIA GeForce GTX 1080", "560.94", "10DE:1B80", 32, ""]]}; ag2.last_manifest = {"pc_tune": False}
ck("admin tắt (pc_tune=false) → không sửa", ag2.vh_tick(run=lambda: 1 / 0, now=NOW, srv_paths=()) is None)
ag2.last_manifest = {}

print("3d. 07.12h · 🧠 RAM hỏng khe nào (SRAT + CPER/MCA) + tự loại trang RAM lỗi (PFA) — dữ liệu & registry GIẢ")


def _mk_srat():
    hdr = b"SRAT" + b"\x00" * 44
    body = bytearray()
    for a in range(0, 4):                                           # node 0: APIC 0..3
        body += struct.pack("<BBBBIIBBBB", 0, 16, 0, a, 1, 0, 0, 0, 0, 0)
    for a in range(32, 36):                                         # node 1: APIC 32..35
        body += struct.pack("<BBBBIIBBBB", 0, 16, 1, a, 1, 0, 0, 0, 0, 0)
    body += struct.pack("<BBBBIIBBBB", 0, 16, 1, 99, 0, 0, 0, 0, 0, 0)  # flags bit0 = 0 → bỏ
    body += struct.pack("<BBHIQQIIQ", 1, 40, 0, 0, 0, 64 << 30, 0, 1, 0)            # node 0: 0–64 GB
    body += struct.pack("<BBHIQQIIQ", 1, 40, 1, 0, 64 << 30, 48 << 30, 0, 1, 0)     # node 1: 64–112 GB
    body += struct.pack("<BBHIQQIIQ", 1, 40, 1, 0, 112 << 30, 16 << 30, 0, 0, 0)    # flags=0 → bỏ
    return hdr + bytes(body)


def _mk_cper_mca(bank, status, addr, apic):
    sec = bytearray(72)
    struct.pack_into("<I", sec, 36, bank)
    struct.pack_into("<Q", sec, 40, status)
    struct.pack_into("<Q", sec, 48, addr)
    struct.pack_into("<I", sec, 68, apic)
    hdr = bytearray(128)
    hdr[0:4] = b"CPER"
    struct.pack_into("<H", hdr, 10, 1)
    desc = bytearray(72)
    struct.pack_into("<II", desc, 0, 200, len(sec))
    desc[16:32] = uuid.UUID(A.CPER_XPF_MCA).bytes_le
    return bytes(hdr + desc + sec)


def _mk_cper_mem(valid, phys, node=0, card=0, mod=0):
    sec = bytearray(40)
    struct.pack_into("<Q", sec, 0, valid)
    struct.pack_into("<Q", sec, 16, phys)
    struct.pack_into("<HHH", sec, 32, node, card, mod)
    hdr = bytearray(128)
    hdr[0:4] = b"CPER"
    struct.pack_into("<H", hdr, 10, 1)
    desc = bytearray(72)
    struct.pack_into("<II", desc, 0, 200, len(sec))
    desc[16:32] = uuid.UUID(A.CPER_PLAT_MEM).bytes_le
    return bytes(hdr + desc + sec)


sr = A.srat_parse(_mk_srat())
ck("srat_parse: 2 node, APIC 0..3→0, 32..35→1 (bỏ flags=0), RAM 0–64 GB + 64–112 GB → gb [64, 48]",
   sr["apic"] == {0: 0, 1: 0, 2: 0, 3: 0, 32: 1, 33: 1, 34: 1, 35: 1}
   and sr["mem"] == [[0, 0, 64 << 30], [1, 64 << 30, 48 << 30]] and sr["gb"] == [64, 48], sr)
ck("srat_parse rỗng / ngắn → kết quả rỗng không lỗi", A.srat_parse(b"") == {"apic": {}, "mem": [], "gb": []} and A.srat_parse(b"SRAT") == {"apic": {}, "mem": [], "gb": []})

cper_g = _mk_cper_mca(9, (1 << 58) | 0x0092, 0x1010000000, 33)
cper_u2 = _mk_cper_mca(9, 0x009F, 0, 33)
cper_u1 = _mk_cper_mca(9, 0x009F, 0, 1)
cper_pa = _mk_cper_mem(1 << 1, (64 << 30) + 0x200000)                # chỉ có PhysAddr (64 GB + 2 MB → node 1 = CPU 2)
m1 = A.hl_memslot([{"id": 19, "ts": NOW, "f": {}, "raw": cper_g}, {"id": 18, "ts": NOW, "f": {}, "raw": cper_g}], sr)
ck("hl_memslot CPER XPF MCA: mcacod 0x0092 + ApicId 33 → khe G (CPU 2, kênh 2), bank 9, fatal 1, 1 PFN",
   m1["sl"] == [["G", 1, 2, 2, 9]] and m1["un"] == 0 and m1["n"] == 2 and m1["fatal"] == 1 and m1["pg"] == 1, m1)
m2 = A.hl_memslot([{"id": 19, "ts": NOW, "f": {}, "raw": cper_u2}, {"id": 19, "ts": NOW, "f": {}, "raw": cper_u1}], sr)
ck("hl_memslot CPER mcacod 0x009F → kênh không rõ → CPU2? / CPU1? theo APIC",
   ["CPU2?", 1, -1, 1, 9] in m2["sl"] and ["CPU1?", 0, -1, 1, 9] in m2["sl"] and m2["un"] == 2, m2)
m3 = A.hl_memslot([{"id": 19, "ts": NOW, "f": {"MCABank": "10", "MciStat": "0x8400000000000091", "ApicId": "2", "MciAddr": "0x200000"}, "raw": b""}], sr)
ck("hl_memslot trường đặt tên (không RawData): mcacod 0x0091 + ApicId 2 → khe B (CPU 1, kênh 1), bank 10, 1 PFN",
   m3["sl"] == [["B", 0, 1, 1, 10]] and m3["un"] == 0 and m3["pg"] == 1, m3)
m4 = A.hl_memslot([{"id": 47, "ts": NOW, "f": {}, "raw": cper_pa},
                   {"id": 47, "ts": NOW, "f": {"PhysicalAddress": hex((80 << 30) + 0x4000), "Channel": "3"}, "raw": b""}], sr)
ck("hl_memslot chỉ có địa chỉ vật lý → CPU tra theo dải SRAT (64–112 GB → CPU 2 · kênh 3 → H, không kênh → CPU2?)",
   ["H", 1, 3, 1, -1] in m4["sl"] and ["CPU2?", 1, -1, 1, -1] in m4["sl"] and m4["pg"] == 2, m4)

m5 = A.hl_memslot([{"id": 19, "ts": NOW, "f": {}, "raw": _mk_cper_mca(1, (1 << 58) | 0x0150, 0x5000000, 33)},
                   {"id": 18, "ts": NOW, "f": {"MciStat": "0x0E0B", "ApicId": "33"}, "raw": b""}], sr)
ck("hl_memslot lỗi cache / đường nối CPU (mcacod 0x0150 / 0x0E0B) → KHÔNG đổ oan cho RAM (sl rỗng, n 0, oth 2, fatal 0)",
   m5["sl"] == [] and m5["n"] == 0 and m5["oth"] == 2 and m5["fatal"] == 0 and m5["pg"] == 0, m5)

rx = A.hl_parse("WX=19|%d||%s\nBADPG=12\n" % (NOW, cper_g.hex()), NOW, srat=sr)
ck("hl_parse với WX= + BADPG=12 + srat → bp=12, mem.sl có khe G, mem.gb=[64, 48]",
   rx.get("bp") == 12 and rx.get("mem", {}).get("sl") == [["G", 1, 2, 1, 9]] and rx["mem"].get("gb") == [64, 48], rx)
rx_gb = A.hl_parse("WHEA=0\n", NOW, srat=sr)
ck("hl_parse không có WX nhưng SRAT ≥ 2 node → mem={gb: [64, 48]}", rx_gb.get("mem") == {"gb": [64, 48]}, rx_gb)

RK = A.RG_KEY
rreg = {(RK, "MemPfaThreshold"): 16, (RK, "MemPersistOffline"): 0}
r1a = A.ram_apply(reg=(lambda k, n: rreg.get((k, n)), lambda k, n, v: rreg.__setitem__((k, n), v)))
ck("ram_apply reg giả: MemPfaThreshold 16→4, MemPersistOffline 0→1, MemPfaDisable/DisableOffline→0",
   rreg[(RK, "MemPfaThreshold")] == 4 and rreg[(RK, "MemPersistOffline")] == 1 and rreg[(RK, "MemPfaDisable")] == 0
   and rreg[(RK, "DisableOffline")] == 0 and r1a["pol"] == [1, 4] and len(r1a["chg"]) == 4, (rreg, r1a))
rreg2 = {(RK, "MemPfaThreshold"): 2, (RK, "MemPersistOffline"): 1, (RK, "MemPfaDisable"): 0, (RK, "DisableOffline"): 0}
r2a = A.ram_apply(reg=(lambda k, n: rreg2.get((k, n)), lambda k, n, v: rreg2.__setitem__((k, n), v)))
ck("ram_apply reg giả: MemPfaThreshold 2 ≤ 4 → giữ nguyên 2, không đổi gì",
   rreg2[(RK, "MemPfaThreshold")] == 2 and r2a["pol"] == [1, 2] and r2a["chg"] == [], (rreg2, r2a))
rreg3 = {}
r3a = A.ram_apply(reg=(lambda k, n: rreg3.get((k, n)), lambda k, n, v: rreg3.__setitem__((k, n), v)))
ck("ram_apply reg giả: chưa có MemPfaThreshold → đặt 4", rreg3[(RK, "MemPfaThreshold")] == 4 and r3a["pol"] == [1, 4], (rreg3, r3a))

ag2.ram_res = None; ag2.last_manifest = {}; ag2.hl_res = {"boot": 1000}
ck("ram_tick: không có lỗi RAM → trả None, ram_res vẫn None",
   ag2.ram_tick(srv_paths=(), apply=lambda log: 1 / 0) is None and ag2.ram_res is None)
ag2.hl_res = {"boot": 1000, "vga": [["Basic", "10.0", "1414:5353", 0, ""]], "mem": {"n": 2, "sl": [["G", 1, 2, 2, 9]]}}
rt1 = ag2.ram_tick(srv_paths=(), apply=lambda log: {"pol": [1, 4], "chg": ["MemPersistOffline 0→1"]}, boot=1000)
ck("ram_tick: có lỗi RAM (không cần card NVIDIA) → bật PFA · boot < t → rb=1 · hl_info có ram",
   rt1 == {"pol": [1, 4], "rb": 1} and (ag2.hl_info(NOW) or {}).get("ram") == rt1, (rt1, ag2.hl_info(NOW)))
rt2 = ag2.ram_tick(srv_paths=(), apply=lambda log: {"pol": [1, 4], "chg": []}, boot=6000)
ck("ram_tick: sau khởi động lại (boot > t) → hết rb", rt2 == {"pol": [1, 4]}, rt2)
ag2.ram_res = None; ag2.hl_res = {"wh": {"top": [[5, 47, "Memory", ""]]}}
ag2.last_manifest = {"pc_tune": False}
ck("ram_tick: admin tắt (pc_tune=false) → skip off", ag2.ram_tick(srv_paths=(), apply=lambda log: 1 / 0) == {"skip": "off"})
ag2.last_manifest = {}; ag2.ram_res = None
ck("ram_tick: máy chủ cloud phone → skip srv", ag2.ram_tick(srv_paths=(os.path.join(tmpd, "logs"),), apply=lambda log: 1 / 0) == {"skip": "srv"})
open(os.path.join(tmpd, "vm", "maymau.done"), "w").close(); ag2.ram_res = None
ck("ram_tick: VPS ảo hoá → skip vm", ag2.ram_tick(srv_paths=(), apply=lambda log: 1 / 0) == {"skip": "vm"})
os.remove(os.path.join(tmpd, "vm", "maymau.done"))

print("4. HL_PS — PowerShell 5.0 / Windows 1511: không dùng cú pháp mới")
ck("không dùng ?? / ?. / && / -AsHashtable / -Parallel / ternary; có WX=, BADPG=, exit 0",
   all(x not in A.HL_PS for x in (" ?? ", "?.", "&&", "-AsHashtable", "-Parallel", " ? "))
   and "WX=" in A.HL_PS and "BADPG=" in A.HL_PS and A.HL_PS.rstrip().endswith("exit 0"))
if os.name == "nt" and "--that" in sys.argv:
    real = A.hl_scan()
    print("   máy này:", {k: real.get(k) for k in ("n24", "n72", "codes", "hang", "whea", "nv", "dmp", "ram", "slots", "boot")}, "rs:", real.get("rs"))
    ck("chạy thật trên Windows: có BOOT + RAM", bool(real.get("boot")) and bool(real.get("ram")), real)
    smi = A.hl_smi_path(); print("   nvidia-smi:", smi or "(không có)", A.hl_gpu_sample(smi) if smi else "")

print("\nKẾT QUẢ: %d đạt · %d lỗi" % (OK, FAIL))
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""14/12i · #156 #157 · Sửa triệt để cập nhật máy thật (Win10 1511 / win93) + tích hợp 🛡 Ẩn root & Play Integrity
vào công cụ + bấm Cập nhật xong tự chạy A→Z xử lý toàn bộ.

Kiểm:
  1. #156: panel.py tải setup.ps1 vào .tmp an toàn (không xoá mất file cũ, không gọi curl.exe trần, tự bật lại dịch vụ khi tải lỗi)
           · sua-tat-ca.py tự mở lại bảng panel.py cũ trên máy chủ máy thật (EMU=none) + đồng bộ setup.ps1
           · setup.ps1 tải đủ sua-tat-ca.py & vpsrelay.py · bang-may-that.pyw UPDATE_FILES có panel.py & setup.ps1.
  2. #157: realphone.Dev.setup_integrity tránh cài lại PlayIntegrityFork thừa khi đã cài (tránh đòi reboot lặp)
           · realtools.real_az_all chạy A→Z cho máy rảnh (cài guard + 🛡 Ẩn root/PIF + clear GMS + auto reboot),
             máy đang thuê (chạy an toàn nền, không clear GMS, không reboot), máy chưa root (bỏ qua sạch)
           · panel.py, bang-may-that.pyw, cai-may-that.pyw, sua-tat-ca.py đều tích hợp 🛡 Ẩn root & tự chạy A→Z sau cập nhật.
"""
import ast, importlib.util, io, os, re, shutil, subprocess, sys, tempfile, time, zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


# ============================================================== 1. #156: Sửa triệt để cập nhật máy thật (win93 / Win10 1511)
print("1. #156 — Sửa triệt để cập nhật máy thật (panel.py · sua-tat-ca.py · bang-may-that.pyw · setup.ps1)")
pan_src = rd("realphone", "real_panel.py")
bmt_src = rd("windows", "bang-may-that.pyw")
cmt_src = rd("windows", "cai-may-that.pyw")
sua_src = rd("realphone", "sua-may-that.py")
stp_src = rd("windows", "setup.ps1")

for rel, src in (("panel.py", pan_src), ("bang-may-that.pyw", bmt_src), ("cai-may-that.pyw", cmt_src),
                 ("sua-tat-ca.py", sua_src), ("realphone.py", rd("windows", "realphone.py")),
                 ("realtools.py", rd("windows", "realtools.py"))):
    try:
        ast.parse(src, rel)
        ck(f"AST hợp lệ: {rel}", True)
    except SyntaxError as e:
        ck(f"AST hợp lệ: {rel}", False, e)

pan_mod = load_mod("panel_1412i", "realphone", "real_panel.py")
ps_txt = pan_mod._setup_ps_cmd()
ck("panel._setup_ps_cmd tải vào setup.ps1.tmp trước khi Move-Item (không xoá mất setup.ps1 cũ khi lỗi mạng)",
   "setup.ps1.tmp" in ps_txt and "Move-Item -Force $tmp C:\\blue\\setup.ps1" in ps_txt
   and "Copy-Item -Force C:\\blue\\setup.ps1.bak C:\\blue\\setup.ps1" in ps_txt)
ck("panel.install có phục hồi self.start_all() nếu tải setup.ps1 lỗi (không để máy chủ chết HTTP 502)",
   "dl_err" in pan_src and "self.start_all()" in pan_src.split("def install(self):", 1)[1].split("def choose_emu", 1)[0])
ck("panel.install tự nối vào _relaunch_post_update / self.auto(skip_install=True) sau khi cập nhật xong",
   "_relaunch_post_update" in pan_src and "self.auto(skip_install=True)" in pan_src and "--post-update" in pan_src)

ps_bin = shutil.which("powershell.exe") or shutil.which("powershell")
if ps_bin:
    td = tempfile.mkdtemp(prefix="cbps1412i_")
    gen_ps1 = os.path.join(td, "setup_job.ps1")
    open(gen_ps1, "w", encoding="utf-8-sig").write(ps_txt)
    for cf in (gen_ps1, os.path.join(ROOT, "windows", "setup.ps1")):
        cmd = f"$e=$null; [System.Management.Automation.Language.Parser]::ParseFile('{cf}', [ref]$null, [ref]$e) | Out-Null; if ($e.Count) {{ $e | ForEach-Object {{ $_.Message }}; exit 1 }}"
        r_ps = subprocess.run([ps_bin, "-NoProfile", "-Command", cmd], capture_output=True, text=True, timeout=20)
        ck(f"PowerShell parser hợp lệ: {os.path.basename(cf)}", r_ps.returncode == 0, r_ps.stdout + r_ps.stderr)

ck("setup.ps1 tải đủ sua-tat-ca.py và vpsrelay.py",
   '"sua-tat-ca.py"' in stp_src and '"vpsrelay.py"' in stp_src)
ck("bang-may-that.pyw UPDATE_FILES gồm cả panel.py và setup.ps1",
   '("realphone/real_panel.py", "panel.py")' in bmt_src and '("windows/setup.ps1", "setup.ps1")' in bmt_src)

sua = load_mod("sua_1412i", "realphone", "sua-may-that.py")
ck("sua-tat-ca VER >= '14/12i' & cb-gen >= 2026121408",
   sua.VER in ("14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12r1", "17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1") and sua.gen_of(sua_src.encode()) >= 2026121408)
ck("sua-tat-ca đồng bộ setup.ps1 trong update_files",
   'gh_get("windows/setup.ps1")' in sua_src)
ck("sua-tat-ca có restart_panel_if_old & real_az_step cho máy chủ máy thật (EMU=none)",
   hasattr(sua, "restart_panel_if_old") and hasattr(sua, "real_az_step")
   and "restart_panel_if_old(c, changed)" in sua_src and "real_az_step(c)" in sua_src)

# Kiểm tra logic restart_panel_if_old với giả lập (không tắt tiến trình thật)
killed, spawned = [], []
_orig_os_name = sua.os.name
_orig_procs = sua.procs
_orig_kill = sua.kill
_orig_run = sua.run
_orig_sleep = sua.time.sleep
_orig_b = sua.B
try:
    td_sua = tempfile.mkdtemp(prefix="cbsua1412i_")
    open(os.path.join(td_sua, "panel.py"), "w", encoding="utf-8").write("# panel\n")
    sua.B = td_sua
    sua.os.name = "nt"
    sua.time.sleep = lambda _s: None
    sua.kill = lambda pid: killed.append(pid)
    sua.run = lambda cmd, t=20: "BlueRoblox" if "/query" in cmd else "SUCCESS"
    # Ca A: máy chủ giả lập có dịch vụ đang chạy → KHÔNG tự giết panel.py đang mở
    sua.procs = lambda rx: [(4321, 9999)] if "panel" in rx else [(1111, 500)]
    r_emu = sua.restart_panel_if_old({"EMU": "mumu"}, ["panel"])
    ck("restart_panel_if_old: máy chủ giả lập đang có dịch vụ → KHÔNG giết panel.py",
       r_emu is False and killed == [])
    # Ca B: máy chủ máy thật (EMU=none) + panel.py chạy bản cũ → giết bản cũ & mở lại bản mới
    calls_n = [0]
    def _fake_procs(rx):
        if "panel" in rx:
            calls_n[0] += 1
            return [(4321, 9999)] if calls_n[0] == 1 else [(8888, 1)]
        return [(1111, 500)]
    sua.procs = _fake_procs
    r_real = sua.restart_panel_if_old({"EMU": "none"}, ["panel"])
    ck("restart_panel_if_old: máy chủ máy thật (EMU=none) có panel cũ → tự tắt bản cũ & mở bản mới",
       r_real is True and killed == [4321], (r_real, killed))
finally:
    sua.os.name = _orig_os_name
    sua.procs = _orig_procs
    sua.kill = _orig_kill
    sua.run = _orig_run
    sua.time.sleep = _orig_sleep
    sua.B = _orig_b


# ============================================================== 2. #157: Ẩn root & Play Integrity + tự chạy A→Z
print("\n2. #157 — realphone.setup_integrity · realtools.real_az_all · panel/bang-may-that/cai-may-that A→Z")
rp = load_mod("realphone_1412i", "windows", "realphone.py")
rt = load_mod("realtools_1412i", "windows", "realtools.py")

# Tạo file PlayIntegrityFork.zip giả hợp lệ
td_pif = tempfile.mkdtemp(prefix="cbpif1412i_")
os.makedirs(os.path.join(td_pif, "kho-app"), exist_ok=True)
pif_path = os.path.join(td_pif, "kho-app", "PlayIntegrityFork.zip")
with zipfile.ZipFile(pif_path, "w") as zf:
    zf.writestr("module.prop", "id=playintegrityfix\nname=Play Integrity Fork\nversion=v19\n")
    zf.writestr("autopif4.sh", "#!/system/bin/sh\necho ok\n")

# Ca 1: setup_integrity khi Zygisk + PlayIntegrityFork ĐÃ cài sẵn → KHÔNG cài lại module, needs_reboot=False
pushed_1 = []
def _sh_already(cmd, timeout=30):
    if "su -c id" in cmd:
        return 0, "uid=0(root)"
    if "echo ZYGISK=" in cmd:
        return 0, "ZYGISK=1\nDENYLIST=1\nPIF=1\nPIF_VER=v19\nPIF_FP=1\nPROPS_SH=1\nVB=green\nWB=0"
    if "pm list packages -U -3" in cmd:
        return 0, "package:com.game.test uid:10201\npackage:com.termux uid:10202"
    if "SELECT uid FROM policies" in cmd:
        return 0, "uid=10202"
    if "AUTOPIF_DONE" in cmd:
        return 0, "AUTOPIF_DONE"
    if "cb_integrity.sh" in cmd:
        return 0, "INT_PROPS_OK"
    return 0, ""

d1 = rp.Dev(_sh_already, model="SM-G973F", log=lambda *a: None)
res1 = d1.setup_integrity(pif_zip=pif_path, push_fn=lambda s, d, t=90: pushed_1.append((s, d)), run_autopif=True, clear_gms=False)
ck("setup_integrity: PIFork & Zygisk đã cài sẵn → không push lại zip thừa & needs_reboot=False",
   res1["ok"] is True and res1["pif"] is True and res1["needs_reboot"] is False and len(pushed_1) == 0, (res1, pushed_1))

# Ca 2: realtools.real_az_all với 3 máy thật: 1 máy rảnh đã root (chưa có Zygisk/PIF), 1 máy đang thuê đã root, 1 máy chưa root
adb_calls = []
def _fake_adb_run(args, timeout=30):
    adb_calls.append(list(args))
    if args == ["devices", "-l"]:
        return 0, (
            "List of devices attached\n"
            "R58IDLE001             device product:beyond1lte model:SM_G973F\n"
            "R58RENT002             device product:beyond1lte model:SM_G973F\n"
            "R58NOROOT3             device product:starlte model:SM_G960F\n"
            "127.0.0.1:21503        device model:MuMu\n"
        )
    if len(args) >= 3 and args[0] == "-s":
        tgt, verb = args[1], args[2]
        if verb == "push":
            return 0, "1 file pushed"
        if verb == "reboot":
            return 0, ""
        if verb == "shell":
            cmd = args[3]
            if tgt == "R58NOROOT3":
                return 1, "not found"
            if "su -c id" in cmd:
                return 0, "uid=0(root)"
            if "GUARD_OK" in cmd:
                return 0, "cbguard 14.12e\nGUARD_OK\nPCT=100"
            if "echo ZYGISK=" in cmd:
                return 0, "ZYGISK=0\nDENYLIST=0\nPIF=0\nPIF_FP=0\nPROPS_SH=0\nVB=orange\nWB=1"
            if "magisk --install-module" in cmd:
                return 0, "PlayIntegrityFork installed! Reboot required"
            if "pm list packages -U -3" in cmd:
                return 0, "package:com.roblox.client uid:10301"
            if "SELECT uid FROM policies" in cmd:
                return 0, ""
            if "AUTOPIF_DONE" in cmd:
                return 0, "AUTOPIF_DONE"
            if "cb_integrity.sh" in cmd:
                return 0, "INT_PROPS_OK"
            return 0, "OK"
    return 0, ""

logs_az = []
az_out = rt.real_az_all(
    td_pif,
    adb="adb.exe",
    cfg={},
    log=logs_az.append,
    include_pif=True,
    reboot_idle=True,
    scan_lan=False,
    rented_serials={"R58RENT002"},
    _adb_run=_fake_adb_run,
    _reallan=False,
)
ck("real_az_all: bỏ qua giả lập 127.0.0.1, đếm đúng 3 máy thật online · 2 máy root · 2 ẩn root OK",
   az_out["ok"] is True and az_out["total"] == 3 and az_out["rooted"] == 2 and az_out["integrity_ok"] == 2, az_out)
ck("real_az_all: máy rảnh (R58IDLE001) vừa bật Zygisk/PIF → tự reboot & clear GMS",
   az_out["rebooted"] == ["R58IDLE001"]
   and any(c[:3] == ["-s", "R58IDLE001", "reboot"] for c in adb_calls)
   and any(c[:3] == ["-s", "R58IDLE001", "shell"] and "pm clear com.google.android.gms" in c[3] for c in adb_calls), az_out)
ck("real_az_all: máy đang có khách thuê (R58RENT002) → KHÔNG reboot & KHÔNG clear GMS (giữ phiên khách)",
   az_out["skipped_rented"] == ["R58RENT002"]
   and not any(c[:3] == ["-s", "R58RENT002", "reboot"] for c in adb_calls)
   and not any(c[:3] == ["-s", "R58RENT002", "shell"] and "pm clear com.google.android.gms" in c[3] for c in adb_calls), az_out)

# Kiểm UI công cụ
ck("panel.py có nút 🛡 Ẩn root / Play Integrity & bước 5/6 EMU=none chạy _run_real_az",
   "🛡 Ẩn root / Play Integrity" in pan_src and "self._run_real_az(" in pan_src)
ck("bang-may-that.pyw có nút 🛡 Ẩn root & Play Integrity, 🔄 Cập nhật & A→Z, _run_post_update_az & release_single_instance",
   "🛡 Ẩn root & Play Integrity" in bmt_src and "🔄 Cập nhật & A→Z" in bmt_src
   and "def _run_post_update_az(" in bmt_src and "def release_single_instance(" in bmt_src)
# 18/12 #294: chủ shop yêu cầu ROOT CÔNG KHAI cho máy thuê → Tự làm hết KHÔNG còn tự cài ẩn root / Play Integrity
# (nút 🛡 vẫn giữ để bấm tay). Đảo điều kiện kiểm cho đúng yêu cầu mới.
ck("cai-may-that.pyw Tự làm hết KHÔNG tự chạy 🛡 Ẩn root & Play Integrity (root công khai); nút 🛡 vẫn còn",
   "self.act_integrity(ask=False)" not in cmt_src and "def act_integrity" in cmt_src)

# Mọi dấu bản & MUST trong sua-tat-ca đều khớp
miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, *gp.split("/")), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("sua-tat-ca FILES mark & MUST 14/12i khớp 100% mọi file", len(miss) == 0, miss)

print(f"\nKết quả test_1412i_realaz: {OK} đạt · {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)

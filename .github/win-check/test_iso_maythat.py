# -*- coding: utf-8 -*-
"""05/12 · Bộ thử Phần A (ISO máy chủ máy thật):
   1. Hàm thuần repo_raw / raw_candidates ở sua-tat-ca, cloudphoned, cpapi, panel, realtools:
      nhánh hợp lệ · nhánh bậy → main · bỏ trùng khi main.
   2. Đọc tĩnh winpc/maychu/may-chu-iso.ps1: regex BRANCH, $RAWB tính trước Update-Self,
      Get-Raw quay về main, robocopy /MOVE, pnputil /subdirs /install,
      Set-KV ROMTOOL_DIR chỉ khi trống, chỉ chạy khi EMU=none.
   3. Đọc tĩnh windows/setup.ps1: đọc CB_REPO_RAW + ?ref= + giữ query + quay về main.
   4. cloudphoned REAL_AUTO_READY: mặc định tắt · bật + đạt → ready · chưa đạt → ghi note.
   5. Nếu có pwsh (hoặc powershell trên Windows): nạp may-chu-iso.ps1 -Lib và thử Get-Raw với mạng giả.
   Chạy: python3 .github/win-check/test_iso_maythat.py"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:800], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


home = tempfile.mkdtemp(prefix="cb_iso_mt_")
open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8").write(
    "SUPABASE_URL=http://127.0.0.1:9\n"
    "SUPABASE_SERVICE_KEY=service_role_dummy_key_000000000000000000\n"
    "PUBLIC_BASE=https://phone.test\n"
    "NODE_ID=win99\n"
    "EMU=none\n"
    "REAL=1\n"
)
os.environ["HOME"] = home
os.environ["CB_HOME"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
os.makedirs(os.path.join(home, "redroid"), exist_ok=True)

MAIN_BASE = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
BR_BASE = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/may-chu-may-that"

print("1. Hàm thuần repo_raw / raw_candidates")
sua = load("sua_iso_t", "windows/sua-tat-ca.py")
cpd = load("cpd_iso_t", "realphone/real_daemon.py")
cp = load("cp_iso_t", "cpapi.py")
rt = load("rt_iso_t", "windows/realtools.py")
# panel.py import tkinter — trên Linux CI không có tkinter thì kiểm bằng trích mã / fallback
try:
    pan = load("pan_iso_t", "windows/panel.py")
except Exception:
    pan = None

mods = [("sua-tat-ca", sua), ("cloudphoned", cpd), ("cpapi", cp), ("realtools", rt)]
if pan is not None:
    mods.append(("panel", pan))

for label, mod in mods:
    ck(f"{label}: nhánh hợp lệ giữ nguyên (bỏ '/' cuối)", mod.repo_raw({"REPO_RAW": BR_BASE + "/"}) == BR_BASE)
    ck(f"{label}: cấu hình trống → main", mod.repo_raw({}) == MAIN_BASE and mod.repo_raw(None) == MAIN_BASE)
    bads = [
        "https://evil.example/lvhien205hn-eng/cloudblue/main",
        "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/../secret",
        "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/bad branch",
        "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/-badstart",
        "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/" + "a" * 65,
    ]
    ck(f"{label}: nhánh bậy → quay về main", all(mod.repo_raw({"REPO_RAW": b}) == MAIN_BASE for b in bads), bads)
    c_br = mod.raw_candidates(BR_BASE, "windows/setup.ps1")
    ck(
        f"{label}: raw_candidates nhánh khác main → [nhánh, main]",
        c_br == [BR_BASE + "/windows/setup.ps1", MAIN_BASE + "/windows/setup.ps1"],
        c_br,
    )
    c_main = mod.raw_candidates(MAIN_BASE, "/windows/setup.ps1")
    ck(
        f"{label}: raw_candidates khi main → bỏ trùng [main]",
        c_main == [MAIN_BASE + "/windows/setup.ps1"],
        c_main,
    )

ck(
    "sua-tat-ca sha_of(text, branch): đọc đúng SHA của nhánh riêng",
    sua.sha_of(
        "0043" + "a" * 40 + " refs/heads/main\n004f" + "b" * 40 + " refs/heads/may-chu-may-that\n",
        "may-chu-may-that",
    )
    == "b" * 40,
)
ck(
    "cpapi APP_SRC (link tải app cho khách) vẫn giữ main",
    any(u.startswith(MAIN_BASE + "/blueroblox-site/download") for u in cp.APP_SRC),
    cp.APP_SRC,
)

print("2. Đọc tĩnh winpc/maychu/may-chu-iso.ps1")
iso_path = os.path.join(ROOT, "winpc", "maychu", "may-chu-iso.ps1")
iso_bytes = open(iso_path, "rb").read()
iso_txt = iso_bytes.decode("utf-8")
ck("may-chu-iso.ps1 thuần ASCII (PowerShell 5.1 không vỡ mã)", all(b < 128 for b in iso_bytes))
ck("regex BRANCH ^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$", "^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$" in iso_txt)
idx_rawb = iso_txt.find("$script:RAWB = Get-RawBase")
idx_upd = iso_txt.find("Update-Self $PSCommandPath")
ck("$RAWB tính TRƯỚC bước tự cập nhật (Update-Self)", 0 < idx_rawb < idx_upd, (idx_rawb, idx_upd))
ck("có hàm Get-Raw và quay về $RAW_MAIN khi nhánh lỗi", "function Get-Raw" in iso_txt and "$RAW_MAIN" in iso_txt)
ck("không còn gọi thẳng Get-Url ($RAWB + ...) nào ngoài Get-Raw", iso_txt.count("Get-Url ($RAWB") == 1)
ck("truyền $env:CB_REPO_RAW = $RAWB cho setup.ps1", "$env:CB_REPO_RAW = $RAWB" in iso_txt)
ck("ghi REPO_RAW khi nhánh ≠ main", "Set-KV $confPath 'REPO_RAW' $RAWB" in iso_txt)
ck("robocopy ROM Tool dùng /MOVE và mã < 8", "robocopy.exe $rtSrc $rtDst /E /MOVE" in iso_txt and "$LASTEXITCODE -lt 8" in iso_txt)
ck("pnputil cài driver Samsung có /subdirs /install và kiểm 0/3010/259", "/subdirs /install" in iso_txt and "0, 3010, 259" in iso_txt)
ck(
    "Set-KV ROMTOOL_DIR / ROM_REPO chỉ khi trống",
    "-not (\"\" + $curC['ROMTOOL_DIR']).Trim()" in iso_txt and "-not (\"\" + $curC['ROM_REPO']).Trim()" in iso_txt,
)
ck("ROM Tool + driver Samsung chỉ chạy khi EMU=none ($em.kind -eq 'none')", "if ($em.kind -eq 'none') {\n    Step '4b/11" in iso_txt.replace("\r\n", "\n"))
ck("chép REAL_AUTO_READY / AUTO_ROOT / REAL_ROOT_APPS", "'REAL_AUTO_READY', 'AUTO_ROOT', 'REAL_ROOT_APPS'" in iso_txt)
ck("tạo lối tắt CloudBlue ROM Tool.lnk", "CloudBlue ROM Tool.lnk" in iso_txt and "Chay-ROMTool.bat" in iso_txt)

print("3. Đọc tĩnh windows/setup.ps1 + windows/capnhat-ngu.ps1")
setup_txt = open(os.path.join(ROOT, "windows", "setup.ps1"), encoding="utf-8-sig").read()
ck("setup.ps1 đọc $env:CB_REPO_RAW theo regex hợp lệ", "$env:CB_REPO_RAW" in setup_txt and "[A-Za-z0-9][A-Za-z0-9._-]{0,60}" in setup_txt)
ck("setup.ps1 đổi raw → api.github.com có ?ref=$br và giữ query sẵn có ($origQ)", "contents/${pathPart}?ref=$br" in setup_txt and "$origQ" in setup_txt)
# 05/12 (Claude): PowerShell 5.1 coi "?" là chữ của tên biến → "$pathPart?ref=" thành biến rỗng "pathPart?ref" (URL ra "contents/=main")
ck("setup.ps1 KHÔNG còn dạng \"$biến?…\" trong chuỗi (PowerShell nuốt dấu ? vào tên biến)",
   not re.search(r'"[^"\n]*\$[A-Za-z_][A-Za-z0-9_]*\?[^"\n]*"', setup_txt))
ck("setup.ps1 quay về main khi nhánh hỏng", '@($br0, "main")' in setup_txt)
ck("setup.ps1 giữ REPO_RAW khi ghi cloudphone.conf", "REPO_RAW=$RAW" in setup_txt)
cap_bytes = open(os.path.join(ROOT, "windows", "capnhat-ngu.ps1"), "rb").read()
cap_txt = cap_bytes.decode("utf-8")
ck("capnhat-ngu.ps1 thuần ASCII + đọc REPO_RAW + ?ref=$b", all(b < 128 for b in cap_bytes) and "REPO_RAW" in cap_txt and "?ref=$b" in cap_txt)

print("4. cloudphoned REAL_AUTO_READY")
ck("mặc định REAL_AUTO_READY bật (True khi không khai báo)", cpd.REAL_AUTO_READY is True)

# Chuẩn bị giả lập cho real_do_prep
PATCHES = []
NOTIFS = []
cpd._real_set = lambda did, body, cond="": PATCHES.append((did, dict(body), cond))
cpd.notify = lambda msg: NOTIFS.append(msg)
cpd._real_root = lambda sr, dev: True


class _FakeDev:
    def __init__(self, rooted=True, verify_ok=True, issues=(), model="SM-G973F"):
        self._rooted = rooted
        self._vok = verify_ok
        self._issues = list(issues)
        self._model = model
        self.slept = False

    def has_root(self):
        return self._rooted

    def prep(self, launcher_apk=None, files_apk=None):
        return {
            "disabled": ["com.sec.android.app.sbrowser"],
            "home": "vn.cloudblue.launcher/.Home",
            "baseline": {"user_pkgs": ["vn.cloudblue.launcher"], "model": self._model},
        }

    def verify(self, baseline, keep=()):
        return {"ok": self._vok and not self._issues, "issues": list(self._issues)}

    def sleep(self):
        self.slept = True
        return True


# 4a: REAL_AUTO_READY=False → KHÔNG tự chuyển sang ready
PATCHES.clear(); NOTIFS.clear()
cpd.REAL_AUTO_READY = False
cpd.real_devobj = lambda sr, model="": _FakeDev(rooted=True, verify_ok=True)
cpd.real_do_prep({"id": "dev-1", "label": "S10-01", "status": "new", "phone_id": None}, "R58MTEST1")
ck("REAL_AUTO_READY=False: chuẩn bị xong KHÔNG tự chuyển ready", not PATCHES and not NOTIFS, (PATCHES, NOTIFS))

# 4b: REAL_AUTO_READY=True + rooted + verify đạt → chuyển ready + notify ✅
PATCHES.clear(); NOTIFS.clear()
cpd.REAL_AUTO_READY = True
cpd.real_devobj = lambda sr, model="": _FakeDev(rooted=True, verify_ok=True)
cpd.real_do_prep({"id": "dev-2", "label": "S10-02", "status": "new", "phone_id": None}, "R58MTEST2")
ck(
    "REAL_AUTO_READY=True + đạt → PATCH status=ready, note=None + notify ✅",
    len(PATCHES) == 1
    and PATCHES[0][0] == "dev-2"
    and PATCHES[0][1] == {"status": "ready", "note": None}
    and "&status=eq.new&phone_id=is.null" in PATCHES[0][2]
    and any("✅" in n and "Sẵn sàng" in n for n in NOTIFS),
    (PATCHES, NOTIFS),
)

# 4c: REAL_AUTO_READY=True + máy hỗ trợ root nhưng CHƯA root → giữ new + ghi note
PATCHES.clear(); NOTIFS.clear()
cpd.real_devobj = lambda sr, model="": _FakeDev(rooted=False, verify_ok=True, model="SM-G973F")
cpd.real_do_prep({"id": "dev-3", "label": "S10-03", "status": "new", "phone_id": None}, "R58MTEST3")
ck(
    "REAL_AUTO_READY=True + chưa root (S10) → giữ new + ghi lý do vào note",
    len(PATCHES) == 1
    and "status" not in PATCHES[0][1]
    and "chưa có root" in str(PATCHES[0][1].get("note") or ""),
    PATCHES,
)

# 4d: REAL_AUTO_READY=True + verify có issue → giữ new + ghi note
PATCHES.clear(); NOTIFS.clear()
cpd.real_devobj = lambda sr, model="": _FakeDev(rooted=True, verify_ok=False, issues=["còn 1 tài khoản trên máy"])
cpd.real_do_prep({"id": "dev-4", "label": "S10-04", "status": "new", "phone_id": None}, "R58MTEST4")
ck(
    "REAL_AUTO_READY=True + verify hỏng → giữ new + ghi lý do vào note",
    len(PATCHES) == 1
    and "status" not in PATCHES[0][1]
    and "1 tài khoản" in str(PATCHES[0][1].get("note") or ""),
    PATCHES,
)

print("5. Nạp may-chu-iso.ps1 -Lib + thử Get-Raw bằng mạng giả (PowerShell)")
ps_exe = shutil.which("pwsh") or (shutil.which("powershell") if os.name == "nt" else None)
if ps_exe:
    dst_f = os.path.join(home, "raw_out.txt").replace("'", "''")
    iso_ps = iso_path.replace("'", "''")
    script = f"""
$ErrorActionPreference = 'Stop'
. '{iso_ps}' -Lib
$b1 = Get-Branch 'may-chu-may-that'
$b2 = Get-Branch '../bad'
$b3 = Get-Branch ''
if ($b1 -ne 'may-chu-may-that' -or $b2 -ne 'main' -or $b3 -ne 'main') {{ throw "Get-Branch sai: $b1 $b2 $b3" }}
$script:BRANCH = 'may-chu-may-that'
$script:RAWB = Get-RawBase $script:BRANCH
$script:TRIED = @()
function Get-Url([string]$url, [string]$dst) {{
  $script:TRIED += $url
  if ($url -like '*/main/*') {{ Set-Content -LiteralPath $dst -Value 'OK-MAIN'; return $true }}
  return $false
}}
$ok = Get-Raw 'windows/setup.ps1' '{dst_f}'
if (-not $ok) {{ throw 'Get-Raw fallback failed' }}
if ($script:TRIED.Count -ne 2) {{ throw ('Expected 2 tries, got ' + $script:TRIED.Count) }}
if (-not ($script:TRIED[0] -like '*/may-chu-may-that/windows/setup.ps1*')) {{ throw ('First try wrong: ' + $script:TRIED[0]) }}
if (-not ($script:TRIED[1] -like '*/main/windows/setup.ps1*')) {{ throw ('Second try wrong: ' + $script:TRIED[1]) }}
Write-Output 'PS_LIB_OK'
"""
    r = subprocess.run([ps_exe, "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, text=True, timeout=30)
    ck("may-chu-iso.ps1 -Lib: Get-Branch + Get-Raw quay về main khi nhánh lỗi", r.returncode == 0 and "PS_LIB_OK" in r.stdout, (r.returncode, r.stdout, r.stderr))
else:
    print("  (bỏ qua bước 5: không có pwsh trên máy này)")

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""Bộ kiểm thử thuần cho chế độ EMU=none (chỉ máy thật) và MAY_CHINH=1 (máy tính cá nhân).
Chạy: python .github/win-check/test_emu_none.py
KHÔNG chạy setup.ps1 / panel / adb / cloudflared thật — chỉ nạp mô-đun với conf tạm + mock subprocess."""
import importlib.util
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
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
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:500])


def rd(rel):
    return open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8").read()


def load_mod(rel, mod_name, env=None, home_dir=None, pre_patch=None):
    """Nạp file Python ở chế độ cô lập với thư mục HOME/BLUE_HOME tạm và subprocess bị chặn."""
    path = os.path.join(ROOT, *rel.split("/"))
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    old_env = dict(os.environ)
    if env:
        os.environ.update(env)
    try:
        if pre_patch:
            with pre_patch():
                spec.loader.exec_module(mod)
        else:
            spec.loader.exec_module(mod)
    finally:
        os.environ.clear()
        os.environ.update(old_env)
    return mod


def make_conf_dir(text):
    d = tempfile.mkdtemp(prefix="cb_emutest_")
    os.makedirs(os.path.join(d, "redroid"), exist_ok=True)
    os.makedirs(os.path.join(d, "logs"), exist_ok=True)
    with open(os.path.join(d, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write(text)
    return d


# ===================================================================== 1. phonectl.py
print("== 1. windows/phonectl.py (EMU=none & MAY_CHINH=1)")
with tempfile.TemporaryDirectory() as td:
    os.makedirs(os.path.join(td, "redroid"), exist_ok=True)
    with open(os.path.join(td, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("NODE_ID=win99\nEMU=none\nANDROIDS=-\nPOOL_SIZE=0\nREAL=1\n")
    calls = []
    def fake_popen(*a, **kw):
        calls.append(("Popen", a, kw))
        raise AssertionError(f"KHÔNG được gọi tiến trình giả lập: {a}")
    def fake_run(*a, **kw):
        calls.append(("run", a, kw))
        raise AssertionError(f"KHÔNG được gọi lệnh ngoài: {a}")

    with mock.patch.object(subprocess, "Popen", side_effect=fake_popen), \
         mock.patch.object(subprocess, "run", side_effect=fake_run):
        pc = load_mod("windows/phonectl.py", "cb_test_phonectl_none", env={"BLUE_HOME": td})
        ck("EMU=none → EMU=='none', ANDROIDS==['-'], DEF_ANDROID=='-', không dò giả lập",
           pc.EMU == "none" and pc.ANDROIDS == ["-"] and pc.DEF_ANDROID == "-" and pc.MEMU == "" and pc.MUMU == "" and pc.LD == "",
           (pc.EMU, pc.ANDROIDS, pc.DEF_ANDROID, pc.MEMU, pc.MUMU, pc.LD))
        ck("EMU=none → emu_none()==True, HOST_MUTE==False",
           pc.emu_none() is True and pc.HOST_MUTE is False)
        r_memuc = pc.memuc("listvms")
        ck("memuc() trả mã lỗi ngay, không gọi subprocess", r_memuc.returncode == 1 and "không có giả lập" in r_memuc.stderr and not calls, (r_memuc, calls))
        ck("vms() trả {} ngay, không gọi subprocess", pc.vms() == {} and not calls)
        ck("_host_mute(force=True) trả 'skip', không gọi PowerShell tắt tiếng", pc._host_mute(force=True) == "skip" and not calls)

        buf = io.StringIO()
        with redirect_stdout(buf):
            pc.cmd_engine(None)
        eng = json.loads(buf.getvalue().strip())
        ck("cmd_engine trả JSON emu=none, androids=[], default='-', found=False",
           eng == {"emu": "none", "androids": [], "default": "-", "found": False, "missing_tpl": []}, eng)

        for sub in (["create", "cp_1"], ["start", "cp_1"], ["stop", "cp_1"], ["list"], ["hide"],
                    ["mktpl", "12"], ["connect-all"], ["bootall"], ["heal"], ["pool"], ["tattieng"]):
            b2 = io.StringIO(); rc = 0
            with mock.patch.object(sys, "argv", ["phonectl.py"] + sub), redirect_stdout(b2):
                try: pc.main()
                except SystemExit as e: rc = e.code
            out_s = b2.getvalue().strip()
            want_rc = 0 if sub[0] in ("list", "connect-all") else 3      # 05/12: lệnh ghi bị chặn phải báo lỗi (mã 3), lệnh chỉ đọc mã 0
            ck(f"phonectl {' '.join(sub)} → trả ngay 'không có giả lập' (mã {want_rc}), không gọi subprocess",
               "không có giả lập" in out_s and not calls and rc == want_rc, (out_s, calls, rc))

with tempfile.TemporaryDirectory() as td2:
    os.makedirs(os.path.join(td2, "redroid"), exist_ok=True)
    with open(os.path.join(td2, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("NODE_ID=win99\nMAY_CHINH=1\n")
    with mock.patch.object(subprocess, "Popen", side_effect=AssertionError("no subprocess")), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("no subprocess")):
        pc2 = load_mod("windows/phonectl.py", "cb_test_phonectl_mc", env={"BLUE_HOME": td2})
        ck("MAY_CHINH=1 luôn kéo theo EMU=none và HOST_MUTE=False",
           pc2.may_chinh() is True and pc2.emu_none() is True and pc2.EMU == "none" and pc2.HOST_MUTE is False)


# ===================================================================== 2. cloudphoned.py
print("\n== 2. cloudphoned.py (EMU=none & MAY_CHINH=1)")
with tempfile.TemporaryDirectory() as td:
    os.makedirs(os.path.join(td, "redroid"), exist_ok=True)
    with open(os.path.join(td, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("SUPABASE_URL=https://x.supabase.co\nSUPABASE_SERVICE_KEY=sb_secret_" + "a" * 35 + "\nPUBLIC_BASE=https://phone99.cloudblue.vn\nNODE_ID=win99\nEMU=none\nMAY_CHINH=1\nREAL=1\n")
    cp_calls = []
    def cp_no_sub(*a, **kw):
        cp_calls.append(a)
        raise AssertionError(f"KHÔNG được gọi subprocess: {a}")
    with mock.patch.object(os.path, "expanduser", side_effect=lambda p: p.replace("~", td, 1) if p.startswith("~") else p), \
         mock.patch.object(subprocess, "run", side_effect=cp_no_sub), \
         mock.patch.object(subprocess, "Popen", side_effect=cp_no_sub):
        cpd = load_mod("cloudphoned.py", "cb_test_cloudphoned_none")
        ck("cloudphoned đọc đúng EMU_NONE=True, MAY_CHINH=True, CLOCK_FIX=False, FOLLOW_ON=False",
           cpd.emu_none() is True and cpd.may_chinh() is True and cpd.CLOCK_FIX is False and cpd.FOLLOW_ON is False
           and cpd.GF_ON is False and cpd.IDLE_ON is False and cpd.MV_ON is False)
        cpd._engine_read()
        ck("_engine_read() đặt emu='none', androids=[], none=True mà không gọi phonectl",
           cpd._eng["emu"] == "none" and cpd._eng["androids"] == [] and cpd._eng["none"] is True and not cp_calls, (cpd._eng, cp_calls))
        ck("android_ok() trả False cho mọi đơn máy ảo",
           cpd.android_ok({"android": "12"}) is False and cpd.android_ok({"android": "9"}) is False and cpd.android_ok({}) is False)
        ck("claim() GIỮ đơn máy thật đúng node này",
           cpd.claim({"node": "win99", "real_device": "dev-abc"}) is True)
        ck("claim() TỪ CHỐI đơn máy ảo (kể cả admin chọn đúng node hay chưa chọn node)",
           cpd.claim({"node": "win99", "android": "12"}) is False and cpd.claim({"android": "12"}) is False)
        ck("mặc định (conf không có EMU=none / MAY_CHINH): emu_none()==False, may_chinh()==False",
           cpd.emu_none({"EMU": "mumu"}) is False and cpd.may_chinh({"EMU": "mumu"}) is False)


# ===================================================================== 3. windows/baomat.py
print("\n== 3. windows/baomat.py (EMU=none & MAY_CHINH=1)")
bm = load_mod("windows/baomat.py", "cb_test_baomat")
bm_calls = []
with mock.patch.object(bm, "CONF", {"EMU": "none", "NODE_ID": "win99"}), \
     mock.patch.object(bm, "log", return_value=None), \
     mock.patch.object(subprocess, "Popen", side_effect=lambda *a, **kw: bm_calls.append(a)), \
     mock.patch.object(subprocess, "run", side_effect=lambda *a, **kw: bm_calls.append(a)):
    ck("EMU=none → emu_kind()=='none', _mumu_dir()=='', _ld_dir()==''",
       bm.emu_none() is True and bm.emu_kind() == "none" and bm._mumu_dir() == "" and bm._ld_dir() == "")
    ck("EMU=none → share_dirs/vmm_exes/fw_apply/gpu_prefs/net_protect đều bỏ qua, không gọi lệnh ngoài",
       bm.share_dirs() == [] and bm.vmm_exes() == [] and bm.fw_apply() == (0, 0, "")
       and bm.gpu_prefs() == (0, 0) and bm.net_protect()["ws"] == "skip" and not bm_calls)
    ck("EMU=none → start_guard() & guard() & cmd_check() & cmd_khoidonglai() bỏ qua sạch",
       "bỏ qua" in bm.start_guard() and bm.guard() is None and bm.cmd_check() is None and bm.cmd_khoidonglai() is None and not bm_calls)

with mock.patch.object(bm, "CONF", {"MAY_CHINH": "1", "EMU": "mumu"}):
    ck("MAY_CHINH=1 luôn áp dụng emu_none() và không dò MuMu",
       bm.may_chinh() is True and bm.emu_none() is True and bm._mumu_dir() == "" and bm.emu_kind() == "none")


# ===================================================================== 4. windows/panel.py
print("\n== 4. windows/panel.py (EMU=none & MAY_CHINH=1)")
with mock.patch.object(os, "makedirs", return_value=None):
    pn = load_mod("windows/panel.py", "cb_test_panel")
ck("EMUS có lựa chọn 'none' ('Không giả lập (chỉ máy thật)')",
   "none" in pn.EMUS and "Không giả lập" in pn.EMUS["none"][0] and pn.EMUS["none"][1] == "-")
ck("find_mumu / find_emu với EMU=none không dò MuMu và trả đèn xanh 'none'",
   pn.find_mumu({"EMU": "none"}) == "" and pn.find_emu({"EMU": "none"}) == ("none", "Không giả lập (chỉ máy thật)")
   and pn.find_emu({"MAY_CHINH": "1"}) == ("none", "Không giả lập (chỉ máy thật)"))

killed = []
fake_netstat = subprocess.CompletedProcess([], 0, "  TCP    0.0.0.0:8010    0.0.0.0:0    LISTENING    43210\n", "")
with mock.patch.object(pn, "conf", return_value={"MAY_CHINH": "1", "EMU": "none"}), \
     mock.patch.object(subprocess, "run", return_value=fake_netstat), \
     mock.patch.object(pn, "kill_tree", side_effect=lambda pid: killed.append(pid)):
    res_fp = pn.free_port(8010)
    ck("free_port() khi MAY_CHINH=1 chỉ báo cổng bận (<0), KHÔNG kill tiến trình",
       res_fp == -1 and killed == [], (res_fp, killed))

admin_calls = []
dummy_app = pn.App.__new__(pn.App)
dummy_msgs = []
dummy_app.say = lambda tab, msg: dummy_msgs.append((tab, msg))
with mock.patch.object(pn, "conf", return_value={"MAY_CHINH": "1", "EMU": "none"}), \
     mock.patch.object(pn, "run_admin", side_effect=lambda *a, **kw: admin_calls.append(a)), \
     mock.patch.object(pn.messagebox, "showinfo", return_value="ok"):
    dummy_app.autologon()
    dummy_app.optimize()
    ck("autologon() & optimize() khi MAY_CHINH=1 bỏ qua, KHÔNG gọi run_admin",
       admin_calls == [] and len(dummy_msgs) == 2, (admin_calls, dummy_msgs))

# _heal khi EMU=none: không gọi phonectl connect-all/bootall/heal/pool hay memuc
heal_cmds = []
dummy_app.booting = False
dummy_app.lights = {}
dummy_app.state = {}
dummy_app._fails = {}
dummy_app.svcs = {k: mock.Mock(want=True, alive=mock.Mock(return_value=True)) for k in pn.SERVICES}
with mock.patch.object(pn, "runq", side_effect=lambda *a, **kw: heal_cmds.append(a) or ""), \
     mock.patch.object(pn, "port_open", return_value=True), \
     mock.patch.object(pn, "adb_pid", return_value="999"), \
     mock.patch.object(subprocess, "run", return_value=subprocess.CompletedProcess([], 0, "", "")):
    for tick_n in (5, 7, 10, 22):
        dummy_app._heal(tick_n, {"EMU": "none"})
    ck("_heal() khi EMU=none không chạy việc giả lập (connect-all / bootall / heal / pool / memuc)",
       heal_cmds == [], heal_cmds)


# ===================================================================== 5. windows/sua-tat-ca.py
print("\n== 5. windows/sua-tat-ca.py (EMU=none & MAY_CHINH=1 & TU_CAP_NHAT=0)")
sa = load_mod("windows/sua-tat-ca.py", "cb_test_suatatca")
conf_mc = "NODE_ID=win99\nEMU=none\nMAY_CHINH=1\nTU_CAP_NHAT=0\nHOST_MUTE=0\nCLOCK_FIX=0\nMUMU_MAIN_FIX=0\n"
lines_mc, on_mc, kept_mc, _ = sa.feat_plan(conf_mc, "05/12 12:00")
ck("feat_plan() khi MAY_CHINH=1 KHÔNG bật lại bất kỳ khoá nào đang tắt",
   on_mc == [] and set(kept_mc) >= {"TU_CAP_NHAT", "HOST_MUTE", "CLOCK_FIX", "MUMU_MAIN_FIX"} and "\n".join(lines_mc) == conf_mc.strip(),
   (on_mc, kept_mc))

conf_normal = "NODE_ID=win8\nEMU=mumu\nHOST_MUTE=0\nCLOCK_FIX=0\n"
_, on_norm, _, _ = sa.feat_plan(conf_normal, "05/12 12:00")
ck("feat_plan() mặc định (không MAY_CHINH) vẫn bật lại khoá bị tắt như cũ",
   set(on_norm) == {"HOST_MUTE", "CLOCK_FIX"}, on_norm)

sa_calls = []
with mock.patch.object(sa, "gh_get", side_effect=lambda *a, **kw: sa_calls.append(("gh", a))), \
     mock.patch.object(sa, "pctl", side_effect=lambda *a, **kw: sa_calls.append(("pctl", a))), \
     mock.patch.object(sa, "ps", side_effect=lambda *a, **kw: sa_calls.append(("ps", a))):
    ch2, pr2 = sa.update_files({"MAY_CHINH": "1"})
    ck("update_files() bỏ qua khi MAY_CHINH=1 (không gọi GitHub)",
       ch2 == [] and pr2 == [] and not sa_calls, sa_calls)
    # 05/12 (soát lỗi): TU_CAP_NHAT=0 chỉ tắt TỰ theo bản mới — cập nhật tay (lệnh A / nút web) vẫn hỏi GitHub như trước
    sa.update_files({"TU_CAP_NHAT": "0"})
    ck("update_files() khi TU_CAP_NHAT=0 (không MAY_CHINH) vẫn cập nhật tay như trước",
       any(c[0] == "gh" for c in sa_calls), sa_calls)
    sa_calls.clear()
    ck("ld_fix / mumu_tpl / mute_host / iso_tune / emu_roots bỏ qua sạch khi EMU=none / MAY_CHINH=1",
       sa.ld_fix({"EMU": "none"}, []) == [] and sa.mumu_tpl({"EMU": "none"}) == []
       and sa.mute_host({"MAY_CHINH": "1"}) == "" and sa.iso_tune({"MAY_CHINH": "1"}) == []
       and sa.emu_roots({"EMU": "none"}) == [] and not sa_calls, sa_calls)


# ===================================================================== 6. windows/bluestream.py
print("\n== 6. windows/bluestream.py (EMU=none & MAY_CHINH=1)")
with mock.patch.object(os, "makedirs", return_value=None):
    bs = load_mod("windows/bluestream.py", "cb_test_bluestream")
with mock.patch.object(bs, "C", {"EMU": "none", "MAY_CHINH": "1"}), \
     mock.patch.object(bs, "_VMODE", {"v": None}), \
     mock.patch.object(bs, "WIN", True), \
     mock.patch.object(bs, "SELFTEST", False):
    ck("EMU=none → video_mode() trả 'scrcpy', không quay cửa sổ giả lập",
       bs.video_mode() == "scrcpy")
    raised = False
    try:
        bs.make_source("cp_1")
    except RuntimeError:
        raised = True
    ck("EMU=none → make_source() chặn quay cửa sổ giả lập", raised)
    with mock.patch.object(bs, "upnp_open", side_effect=AssertionError("KHÔNG được gọi UPnP")):
        bs.upnp_loop()
    ck("MAY_CHINH=1 → upnp_loop() thoát ngay, không gọi UPnP", True)

# 05/12: Samsung thật (S10 Android 12) sập "stack corruption detected" khi đối số scrcpy ≥ ~260 byte → lệnh rút gọn cho máy thật
_lens = []
for _a in ((0x7FFFFFFF, 2560, 120, 20000, 0.333333), (0x7FFFFFFF, 1920, 60, 20000, 0.5), (0x7FFFFFFF, 1280, 60, 20000, 1.0), (1, 720, 30, 300, 2.0)):
    _c = bs.scrcpy_short_cmd(bs.JAR_DEV, *_a)
    _lens.append(len(_c.split(" ", 1)[1]))
ck("scrcpy máy thật: đối số ≤ 255 byte ở mọi mức (xấu nhất: scid 8 số, 2560, 120 FPS, 20 Mbps, khung khoá lẻ)",
   max(_lens) <= bs.SCRCPY_ARGS_MAX == 255, _lens)
_c = bs.scrcpy_short_cmd(bs.JAR_DEV, 0x1234, 1280, 30, 1500, 1.0)
ck("scrcpy máy thật: giữ cleanup=false (không thì server tự xoá jar), tắt audio / control, đúng jar + bản 2.4",
   all(x in _c for x in ("cleanup=false", "audio=false", "control=false", "tunnel_forward=true", "send_device_meta=false",
                          "CLASSPATH=" + bs.JAR_DEV + " ", "com.genymobile.scrcpy.Server 2.4", "scid=00001234", "video_codec_options=i-frame-interval=1")), _c)
ck("chỉ máy thật cắm USB dùng lệnh rút gọn — máy ảo (127.0.0.1:… / emulator-… / localhost:…) giữ lệnh cũ",
   bs.scrcpy_short_args("R58M24VYL5W") and not any(bs.scrcpy_short_args(x) for x in ("127.0.0.1:16384", "emulator-5554", "localhost:5555", "", None)))


# ===================================================================== 7. Kiểm tĩnh .ps1, .bat, .md
print("\n== 7. Kiểm tĩnh .ps1 / .bat / .md")
setup_s = rd("windows/setup.ps1")
ck("setup.ps1 có tham số -KhongGiaLap và -MayChinh",
   "[switch]$KhongGiaLap" in setup_s and "[switch]$MayChinh" in setup_s)
ck("setup.ps1 bọc DNS, múi giờ/đồng hồ, Hyper-V, FindEmu, Python venv, ADB registry, thay adb, Startup",
   all(tok in setup_s for tok in (
       "$IS_MAY_CHINH", "$NO_EMU", "Set-DnsClientServerAddress",
       "-m venv \"$B\\venv\"", "ADB_LOCAL_TRANSPORT_MAX_PORT",
       "EMU=none`nANDROIDS=-`nCAPTURE=scrcpy`nREAL=1",
       "MAY_CHINH=1`nTU_CAP_NHAT=0", "BlueRoblox Stream TCP",
       "if ($CONFOK -and -not $IS_MAY_CHINH)"
   )))
# Khẳng định các khối nhạy cảm nằm sau nhánh điều kiện $IS_MAY_CHINH / $NO_EMU
ck("setup.ps1: DNS & tzutil & Hyper-V được bọc bởi $IS_MAY_CHINH / $NO_EMU",
   re.search(r"if \(\$IS_MAY_CHINH\).*?else \{[^\n]*Set-DnsClientServerAddress", setup_s, re.S)
   and re.search(r"if \(\$IS_MAY_CHINH\).*?else \{.*?tzutil /s", setup_s, re.S)
   and re.search(r"if \(-not \$IS_MAY_CHINH -and -not \$NO_EMU\).*?Disable-WindowsOptionalFeature", setup_s, re.S))

mci_s = rd("winpc/maychu/may-chu-iso.ps1")
ck("may-chu-iso.ps1: hỗ trợ EMU=none, bỏ bước 3/6/9/Defender giả lập, Write-MumuConf kiểm none, tải maythat.py",
   all(tok in mci_s for tok in (
       "$ekCfg -eq 'none'", "-KhongGiaLap", "windows/maythat.py",
       "$isoEmu -eq 'none'", "if ($em.kind -ne 'none')",
       "$isNone = ((\"\" + $emuKind).Trim().ToLower() -eq 'none')"
   )))

tao_s = rd("winpc/tao-iso.ps1")
ck("tao-iso.ps1: chấp nhận -GiaLap none, Get-EmuDrop chặn khi none, tên ISO CloudBlue-MayChu-MayThat.iso",
   all(tok in tao_s for tok in (
       'elseif ($glName -eq "none") { $outName = "\\CloudBlue-MayChu-MayThat.iso" }',
       'if (($Mc.emu -ne "ld") -and ($Mc.emu -ne "none"))',
       'if ($Mc.emu -eq "none")',
       'che do khong gia lap (EMU=none)'
   )))

mm_s = rd("windows/may-moi.ps1")
ck("may-moi.ps1: có -KhongGiaLap / -MayChinh, tôn trọng EMU=none, không tự nhận MuMu ở D:\\",
   "[switch]$KhongGiaLap" in mm_s and "$noEmu" in mm_s and "if (-not $noEmu)" in mm_s)

chay_b = open(os.path.join(ROOT, "windows", "chay-may-that.bat"), "rb").read()
dung_b = open(os.path.join(ROOT, "windows", "dung-may-that.bat"), "rb").read()
chay_s, dung_s = chay_b.decode("ascii"), dung_b.decode("ascii")
ck("chay-may-that.bat: ASCII + CRLF, CB_HOME=C:\\blue, ADB_LOCAL_TRANSPORT_MAX_PORT=5553, venv, bật 3 dịch vụ",
   b"\r\n" in chay_b and not re.search(rb"(?<!\r)\n", chay_b)
   and "CB_HOME=C:\\blue" in chay_s and "ADB_LOCAL_TRANSPORT_MAX_PORT=5553" in chay_s
   and "venv\\Scripts\\python.exe" in chay_s
   and all(x in chay_s for x in ("CB-MayThat-cpapi", "CB-MayThat-cloudphoned", "CB-MayThat-bluestream", "cpapi.py", "cloudphoned.py", "bluestream.py")))
ck("dung-may-that.bat: ASCII + CRLF, chỉ tắt đúng 3 cửa sổ/tiến trình của C:\\blue, KHÔNG kill python/adb khác",
   b"\r\n" in dung_b and not re.search(rb"(?<!\r)\n", dung_b)
   and "CB-MayThat-cpapi" in dung_s and "CB-MayThat-cloudphoned" in dung_s and "CB-MayThat-bluestream" in dung_s
   and "/IM python" not in dung_s.upper() and "adb" not in dung_s.lower().split("rem ")[0])

guide_s = rd("windows/HUONG-DAN-MAY-CHU-MAY-THAT.md")
ck("HUONG-DAN-MAY-CHU-MAY-THAT.md đủ 4 mục bằng tiếng Việt có dấu",
   all(x in guide_s for x in ("MAY_CHINH", "-GiaLap none", "CloudBlue-MayChu-MayThat.iso", "Gỡ lỗi USB", "KHÔNG")))

print(f"\nKẾT QUẢ test_emu_none: {OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

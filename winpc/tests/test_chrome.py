# -*- coding: utf-8 -*-
"""Thử tự cài Google Chrome cho VPS ảo hoá (pcagent.py + cbagent.py) KHÔNG cần Postgres / mạng / msiexec / apt.
   Chạy mọi máy (Windows + Linux):  python winpc/tests/test_chrome.py"""
import json, os, shutil, subprocess, sys, tempfile, threading, time, types

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.dirname(HERE)
for p in (HERE, os.path.join(WINPC, "lib"), os.path.join(WINPC, "agent"), os.path.join(WINPC, "linux")):
    if p not in sys.path: sys.path.insert(0, p)

import cbcore as C                                    # noqa: E402
import pcagent                                        # noqa: E402
from cbsys import GPT_DATA, GPT_ESP                   # noqa: E402
from fakesys import FakeSys                           # noqa: E402

if "fcntl" not in sys.modules:
    try: import fcntl                                 # noqa: F401
    except ImportError:
        _fc = types.ModuleType("fcntl")
        _fc.LOCK_EX = 2; _fc.LOCK_NB = 4; _fc.LOCK_UN = 8
        _fc.flock = lambda fd, op: None
        sys.modules["fcntl"] = _fc
import cbagent                                        # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:500])


def join_chrome():
    for t in threading.enumerate():
        if t.name == "chrome-heal": t.join(10)


class DummyHost:
    def __init__(self, ver="10.0.14393.0", user="vps"):
        self._ver, self.user = ver, user
    def hostname(self): return "VPS-TEST"
    def os_ver(self): return self._ver
    def lan_ip(self): return "10.0.0.2"


def mk_win_fs(marker=None):
    fs = FakeSys("uefi")
    d = fs.disk(0, 80, ssd=True, style="gpt")
    d.add(260, GPT_ESP, "FAT32")
    d.add(0, GPT_DATA, "NTFS", "Windows", "C", files={"windows\\system32\\config\\system": b"x", "cloudbluepc\\cb.json": "{}"})
    if marker:
        d.slots[1].vol.put("cloudbluepc\\" + marker, "ok")
    return fs


print("1. Hàm thuần (pcagent): is_vps_vm · chrome_installer_for · chrome_state")
ck("is_vps_vm: vm\\maymau.ps1 và vm\\maymau.done (hoa/thường, / hoặc \\) → True; PC thật / rỗng → False",
   pcagent.is_vps_vm([r"C:\CloudBluePC\vm\maymau.ps1"]) is True
   and pcagent.is_vps_vm([r"C:\CloudBluePC\VM\MAYMAU.DONE"]) is True
   and pcagent.is_vps_vm(["vm/maymau.ps1"]) is True
   and pcagent.is_vps_vm(["vm/maymau.done"]) is True
   and pcagent.is_vps_vm([r"C:\CloudBluePC\cb.json", r"C:\CloudBluePC\agent\pcagent.py"]) is False
   and pcagent.is_vps_vm([]) is False and pcagent.is_vps_vm(None) is False)

p16 = pcagent.chrome_installer_for(14393)
p22 = pcagent.chrome_installer_for(20348)
p10 = pcagent.chrome_installer_for("10.0.10240.0")
p12 = pcagent.chrome_installer_for(9600)
p12s = pcagent.chrome_installer_for("6.3.9600.17031")
ck("chrome_installer_for: build >= 10240 → MSI; 9600 (2012 R2) → chrome_installer.exe + ghi chú Chrome 109; sai/0 → None",
   p16["kind"] == "msi" and p16["url"] == pcagent.CHROME_URL_MSI and p16["note"] == ""
   and p22["kind"] == "msi" and p10["kind"] == "msi"
   and p12["kind"] == "exe" and p12["url"] == pcagent.CHROME_URL_2012 and "Chrome 109" in p12["note"]
   and p12s["kind"] == "exe"
   and "release2/chrome/" in pcagent.CHROME_URL_2012 and pcagent.CHROME_URL_2012.endswith("/109.0.5414.168_chrome_installer.exe")   # 07.12b: KHÔNG dùng link latest (ChromeSetup đòi Win10)
   and p12["sha256"] == pcagent.CHROME_SHA_2012 and len(pcagent.CHROME_SHA_2012) == 64 and "--system-level" in p12["args"]
   and "sha256" not in p16 and "args" not in p16
   and pcagent.chrome_installer_for(0) is None and pcagent.chrome_installer_for(False) is None
   and pcagent.chrome_installer_for("") is None and pcagent.chrome_installer_for("abc") is None,
   (p16, p12))

ck("chrome_state: mọi nhánh (install / present / done kể cả khi khách gỡ / give_up sau 5 lần / JSON lỗi)",
   pcagent.chrome_state(None, False) == "install"
   and pcagent.chrome_state(None, True) == "present"
   and pcagent.chrome_state({"ok": True, "ver": "131.0.0.1", "tries": 1}, True) == "done"
   and pcagent.chrome_state({"ok": True, "ver": "131.0.0.1", "tries": 1}, False) == "done"
   and pcagent.chrome_state('{"ok": true}', False) == "done"
   and pcagent.chrome_state({"ok": False, "tries": 1}, False) == "install"
   and pcagent.chrome_state({"ok": False, "tries": 4}, False) == "install"
   and pcagent.chrome_state({"ok": False, "tries": 5}, False) == "give_up"
   and pcagent.chrome_state({"ok": False, "tries": 6}, False) == "give_up"
   and pcagent.chrome_state({"ok": False, "tries": 5}, True) == "present"
   and pcagent.chrome_state("{hong", False) == "install")

print("2. Chuỗi tải + kiểm + cài (pcagent.chrome_install_win, dùng mock — không chạy msiexec thật)")
tmp = tempfile.mkdtemp(prefix="cbchrome_")
try:
    fake_app = os.path.join(tmp, "Chrome", "Application")
    os.makedirs(os.path.join(fake_app, "131.0.6778.86"))
    fake_exe = os.path.join(fake_app, "chrome.exe")
    open(fake_exe, "wb").write(b"MZ")

    # 2a. MSI thành công (Server 2016 build 14393 — không ghim sha256 → VẪN gọi verify_sig)
    seen_msi = {}; sig_msi = []
    def dl_big(url, dst):
        seen_msi["url"] = url
        with open(dst, "wb") as f: f.write(b"0" * (pcagent.CHROME_MIN_BYTES + 4096))
    def run_msi(argv, timeout):
        seen_msi["argv"] = argv; seen_msi["timeout"] = timeout
        return 0, ""
    pol_called = []
    ok, ver, err = pcagent.chrome_install_win(
        14393, download=dl_big, verify_sig=lambda p: sig_msi.append(p) or (True, "OK"),
        run_inst=run_msi, check_exists=lambda: fake_exe, set_policies=lambda: pol_called.append(1))
    ck("build 14393: tải MSI không ghim sha → VẪN gọi verify_sig Google, gọi msiexec /i <msi> /qn /norestart (timeout 1200s), đặt chính sách, đọc bản Chrome",
       ok is True and ver == "131.0.6778.86" and err == "" and len(sig_msi) == 1
       and seen_msi["url"] == pcagent.CHROME_URL_MSI
       and seen_msi["argv"][0] == "msiexec.exe" and "/qn" in seen_msi["argv"] and "/norestart" in seen_msi["argv"]
       and seen_msi["timeout"] == 1200 and pol_called == [1], (ok, ver, err, seen_msi, sig_msi))

    # 2b. Server 2012 R2 (build 9600) — 11.12a: bộ cài offline Chrome 109 ghim sha256 → sha khớp thì KHÔNG gọi verify_sig + ghi log bỏ qua
    import hashlib
    body12 = b"1" * (pcagent.CHROME_MIN_BYTES + 10)
    def dl12(u, d):
        seen_12["url"] = u
        with open(d, "wb") as f: f.write(body12)
    sha0 = pcagent.CHROME_SHA_2012
    try:
        pcagent.CHROME_SHA_2012 = hashlib.sha256(body12).hexdigest()           # bộ thử: file giả → sha256 của chính nó
        seen_12 = {}; logs_12 = []; sig_12 = []
        ok12, ver12, err12 = pcagent.chrome_install_win(
            9600, log=logs_12.append, download=dl12, verify_sig=lambda p: sig_12.append(p) or (False, "KHONG_DUOC_GOI"),
            run_inst=lambda a, t: seen_12.update(argv=a) or (0, ""),
            check_exists=lambda: fake_exe, set_policies=lambda: None)
    finally:
        pcagent.CHROME_SHA_2012 = sha0
    ck("build 9600 (2012 R2): đúng sha256 → KHÔNG gọi verify_sig, ghi log bỏ qua Authenticode, chạy --system-level",
       ok12 is True and not sig_12 and seen_12["url"] == pcagent.CHROME_URL_2012 and seen_12["argv"][1:] == list(pcagent.CHROME_ARGS_2012)
       and seen_12["argv"][1] == "--system-level" and any("2012 R2: Chrome 109" in m for m in logs_12)
       and any("Authenticode" in m and "sha256" in m for m in logs_12), (ok12, err12, seen_12, sig_12, logs_12))
    seen_12 = {}; ran_12 = []
    ok12b, _, err12b = pcagent.chrome_install_win(                             # sha256 thật ≠ file giả → từ chối, KHÔNG chạy, KHÔNG kiểm chữ ký
        9600, download=dl12, verify_sig=lambda p: ran_12.append("sig") or (True, "OK"),
        run_inst=lambda a, t: ran_12.append("run") or (0, ""), check_exists=lambda: "")
    ck("2012 R2: file tải về sai sha256 → từ chối, KHÔNG chạy bộ cài", ok12b is False and "sha256" in err12b and not ran_12, (ok12b, err12b, ran_12))

    # 2c. File <= 1 MB → chặn, không kiểm chữ ký, không chạy bộ cài
    ran_bad = []
    ok_sm, _, err_sm = pcagent.chrome_install_win(
        14393, download=lambda u, d: open(d, "wb").write(b"nho"),
        verify_sig=lambda p: ran_bad.append("sig") or (True, "OK"),
        run_inst=lambda a, t: ran_bad.append("run") or (0, ""),
        check_exists=lambda: "")
    ck("file tải về <= 1 MB → từ chối, KHÔNG chạy bộ cài", not ok_sm and "nho" in err_sm and not ran_bad, (ok_sm, err_sm, ran_bad))

    # 2d. Chữ ký Authenticode sai → chặn, không chạy bộ cài
    ok_sg, _, err_sg = pcagent.chrome_install_win(
        14393, download=dl_big, verify_sig=lambda p: (False, "BAD:NotSigned"),
        run_inst=lambda a, t: ran_bad.append("run") or (0, ""),
        check_exists=lambda: "")
    ck("chữ ký không hợp lệ → từ chối, KHÔNG chạy bộ cài", not ok_sg and "Authenticode" in err_sg and not ran_bad, (ok_sg, err_sg, ran_bad))

    # 2e. 11.12a · chrome_verify_sig hết giờ (TimeoutExpired) → trả (False, "TIMEOUT …") và dùng SIG_TIMEOUT_S = 180
    run0_sig = pcagent.subprocess.run
    seen_to = []
    def fake_sig_timeout(argv, **kw):
        seen_to.append(kw.get("timeout"))
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"))
    try:
        pcagent.subprocess.run = fake_sig_timeout
        ok_to, det_to = pcagent.chrome_verify_sig(fake_exe)
    finally:
        pcagent.subprocess.run = run0_sig
    ck("11.12a chrome_verify_sig: timeout=SIG_TIMEOUT_S (180s) và TimeoutExpired → (False, 'TIMEOUT …')",
       pcagent.SIG_TIMEOUT_S == 180 and seen_to == [180] and ok_to is False and det_to.startswith("TIMEOUT"),
       (pcagent.SIG_TIMEOUT_S, seen_to, ok_to, det_to))

    print("3. Luồng Agent Windows (pcagent.Agent.chrome_heal)")
    # 3a. PC thật (không có dấu VPS) → không làm gì
    fs_pc = mk_win_fs(marker=None); calls = []
    ag_pc = pcagent.Agent(fs_pc, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_pc = ag_pc.chrome_heal(installer=lambda b: calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("PC thật / VPS GPU → not_vm, không cài, không ghi chrome.done",
       r_pc == "not_vm" and not calls and not fs_pc.exists("C:\\CloudBluePC\\logs\\chrome.done"), (r_pc, calls))

    # 3b. VPS đã có Chrome → không làm gì, ghi chrome.done; khách gỡ sau đó → không cài lại
    fs_hv = mk_win_fs(marker="vm\\maymau.ps1")
    ag_hv = pcagent.Agent(fs_hv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_hv = ag_hv.chrome_heal(installer=lambda b: calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: fake_exe)
    d_hv = C.load_json(fs_hv, "C:\\CloudBluePC\\logs\\chrome.done")
    ag_hv2 = pcagent.Agent(fs_hv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_hv2 = ag_hv2.chrome_heal(installer=lambda b: calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("VPS đã có Chrome → present, không tải/cài, ghi chrome.done; khách gỡ → done (không cài lại)",
       r_hv == "present" and d_hv and d_hv.get("ok") is True and d_hv.get("ver") == "131.0.6778.86" and r_hv2 == "done" and not calls,
       (r_hv, d_hv, r_hv2, calls))

    # 3c. VPS chưa có Chrome → cài nền 1 lần; khách gỡ sau đó → không cài lại
    fs_vm = mk_win_fs(marker="vm\\maymau.done")
    ag_vm = pcagent.Agent(fs_vm, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_vm = ag_vm.chrome_heal(installer=lambda b: calls.append(b) or (True, "131.0.6778.86", ""), exists_fn=lambda: "")
    join_chrome()
    d_vm = C.load_json(fs_vm, "C:\\CloudBluePC\\logs\\chrome.done")
    ag_vm2 = pcagent.Agent(fs_vm, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_vm2 = ag_vm2.chrome_heal(installer=lambda b: calls.append(b) or (True, "131.0.6778.86", ""), exists_fn=lambda: "")
    ck("VPS chưa có Chrome → cài nền 1 lần, ghi chrome.done (ok, ver, tries=1, ts); khách gỡ → done",
       r_vm == "start" and len(calls) == 1 and d_vm and d_vm["ok"] is True and d_vm["tries"] == 1 and r_vm2 == "done",
       (r_vm, d_vm, r_vm2, calls))

    # 3d. Thất bại 5 lần qua 5 lần khởi động → lần 6 thôi
    fs_fl = mk_win_fs(marker="vm\\maymau.done"); fl_calls = []
    for _ in range(5):
        ag_fl = pcagent.Agent(fs_fl, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        rf = ag_fl.chrome_heal(installer=lambda b: fl_calls.append(b) or (False, "", "loi mang"), exists_fn=lambda: "")
        join_chrome()
        assert rf == "start"
    d_fl = C.load_json(fs_fl, "C:\\CloudBluePC\\logs\\chrome.done")
    ag_fl6 = pcagent.Agent(fs_fl, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    rf6 = ag_fl6.chrome_heal(installer=lambda b: fl_calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("thất bại 5 lần qua 5 lần khởi động → tries=5; lần 6 give_up không thử nữa",
       len(fl_calls) == 5 and d_fl and d_fl["ok"] is False and d_fl["tries"] == 5 and rf6 == "give_up",
       (len(fl_calls), d_fl, rf6))

    # 3e. 11.12a · đã "thôi" ở bản agent CŨ (chrome.done không có "agent" / khác AGENT_VER) → bản mới thử lại đủ 5 lần rồi mới thôi
    fs_old = mk_win_fs(marker="vm\\maymau.done"); old_calls = []
    C.save_json(fs_old, "C:\\CloudBluePC\\logs\\chrome.done", {"ok": False, "ver": "", "tries": 3, "ts": 1, "err": "loi cu"})
    for _ in range(5):
        ag_o = pcagent.Agent(fs_old, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        ro = ag_o.chrome_heal(installer=lambda b: old_calls.append(b) or (False, "", "van loi"), exists_fn=lambda: "")
        join_chrome()
        assert ro == "start", ro
    d_o = C.load_json(fs_old, "C:\\CloudBluePC\\logs\\chrome.done")
    ag_o6 = pcagent.Agent(fs_old, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    ro6 = ag_o6.chrome_heal(installer=lambda b: old_calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("đã thôi ở bản agent cũ → bản 11.12a thử lại 5 lần (ghi agent=11.12a) rồi mới thôi",
       len(old_calls) == 5 and d_o["tries"] == 5 and d_o.get("agent") == pcagent.AGENT_VER and d_o.get("err") == "van loi" and ro6 == "give_up",
       (len(old_calls), d_o, ro6))
    fs_ok = mk_win_fs(marker="vm\\maymau.done"); ok_calls = []
    C.save_json(fs_ok, "C:\\CloudBluePC\\logs\\chrome.done", {"ok": True, "ver": "131.0.0.1", "tries": 1, "ts": 1})
    ag_ok = pcagent.Agent(fs_ok, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    rk = ag_ok.chrome_heal(installer=lambda b: ok_calls.append(b) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("đã cài xong ở bản cũ (khách gỡ sau đó) → bản mới vẫn KHÔNG cài lại", rk == "done" and not ok_calls, (rk, ok_calls))

    # 3f. 11.12a · Bậc thử lại 600 / 1800 / 3600 / 7200 + tối đa 5 lần trong cùng 1 lần chạy agent
    fs_bk = mk_win_fs(marker="vm\\maymau.done"); bk_calls = []
    ag_bk = pcagent.Agent(fs_bk, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    r_b = ag_bk.chrome_heal(installer=lambda b: bk_calls.append(1) or (False, "", "tam loi"), exists_fn=lambda: "")
    join_chrome()
    steps_ok = (r_b == "start" and len(bk_calls) == 1)
    for idx, step in enumerate((600, 1800, 3600, 7200), start=2):
        fs_bk.clock += step - 1
        r_early = ag_bk.chrome_heal(installer=lambda b: bk_calls.append(99) or (False, "", "som"), exists_fn=lambda: "")
        fs_bk.clock += 1
        r_due = ag_bk.chrome_heal(installer=lambda b: bk_calls.append(idx) or (False, "", "tam loi"), exists_fn=lambda: "")
        join_chrome()
        steps_ok = steps_ok and (r_early == "fail" and r_due == "start" and len(bk_calls) == idx)
    fs_bk.clock += 20000
    r_end = ag_bk.chrome_heal(installer=lambda b: bk_calls.append(99) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    ck("11.12a chrome_heal: thử lại theo bậc 600 / 1800 / 3600 / 7200 giây (tối đa 5 lần), lần 5 lỗi thì thôi",
       pcagent.RETRY_STEPS_S == (600, 1800, 3600, 7200) and pcagent.CHROME_MAX_TRIES == 5
       and steps_ok and len(bk_calls) == 5 and r_end == "fail" and ag_bk.chrome_retry_at is None,
       (steps_ok, bk_calls, r_end, ag_bk.chrome_retry_at))

    # 3g. 11.12a · not_vm hẹn xét lại sau 300 giây → khi xuất hiện dấu VPS thì bắt đầu cài
    fs_nv = mk_win_fs(marker=None); nv_calls = []
    ag_nv = pcagent.Agent(fs_nv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    rn1 = ag_nv.chrome_heal(installer=lambda b: nv_calls.append(1) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    fs_nv.write_text("C:\\CloudBluePC\\vm\\maymau.done", "ok")
    fs_nv.clock += 299
    rn2 = ag_nv.chrome_heal(installer=lambda b: nv_calls.append(2) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    fs_nv.clock += 1
    rn3 = ag_nv.chrome_heal(installer=lambda b: nv_calls.append(3) or (True, "131.0.0.0", ""), exists_fn=lambda: "")
    join_chrome()
    ck("11.12a chrome_heal: not_vm chưa đủ 300s chưa xét lại; đủ 300s thấy dấu VPS → bắt đầu cài",
       rn1 == "not_vm" and rn2 == "not_vm" and rn3 == "start" and nv_calls == [3] and ag_nv.chrome_status == "ok",
       (rn1, rn2, rn3, nv_calls, ag_nv.chrome_status))

    # 3h. 11.12a · Cài lần lượt qua khoá dùng chung: 3 bộ cài giả có sleep không bao giờ chạy chồng nhau, không chặn vòng chính
    fs_sr = mk_win_fs(marker="vm\\maymau.done")
    ag_sr = pcagent.Agent(fs_sr, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
    win0_sr = pcagent.WIN
    pcagent.WIN = True
    try:
        mu = threading.Lock(); active = [0]; max_active = [0]; trace = []
        started1 = threading.Event(); saw_busy = []
        def mk_slow(name, ret):
            def fn(*a):
                with mu:
                    active[0] += 1
                    if active[0] > max_active[0]: max_active[0] = active[0]
                    trace.append((name, "in"))
                started1.set()
                time.sleep(0.12)
                with mu:
                    trace.append((name, "out"))
                    active[0] -= 1
                return ret
            return fn
        t0 = time.monotonic()
        rs_c = ag_sr.chrome_heal(installer=mk_slow("chrome", (True, "131.0.0.0", "")), exists_fn=lambda: "")
        rs_w = ag_sr.winrar_heal(installer=mk_slow("winrar", (True, "7.23", "")), exists_fn=lambda: "", srv_paths=())
        rs_g = ag_sr.gamejava_heal(installer=mk_slow("gamejava", (True, "1.1", "")), exists_fn=lambda: "")
        dt_call = time.monotonic() - t0
        started1.wait(2.0)
        busy_cnt = sum(s == "busy" for s in (ag_sr.chrome_status, ag_sr.winrar_status, ag_sr.gamejava_status))
        saw_busy.append(busy_cnt)
        for t in threading.enumerate():
            if t.name in ("chrome-heal", "winrar-heal", "gamejava-heal"): t.join(10)
    finally:
        pcagent.WIN = win0_sr
    paired = len(trace) == 6 and all(trace[i][0] == trace[i + 1][0] and trace[i][1] == "in" and trace[i + 1][1] == "out" for i in (0, 2, 4))
    ck("11.12a khoá cài lần lượt: 3 bộ cài có sleep không chạy chồng nhau (max_active=1), chờ khoá vẫn busy, không chặn luồng chính",
       rs_c == "start" and rs_w == "start" and rs_g == "start" and dt_call < 0.1
       and max_active[0] == 1 and paired and saw_busy[0] >= 2
       and ag_sr.chrome_status == "ok" and ag_sr.winrar_status == "ok" and ag_sr.gamejava_status == "ok",
       (rs_c, rs_w, rs_g, dt_call, max_active, trace, saw_busy, ag_sr.chrome_status, ag_sr.winrar_status, ag_sr.gamejava_status))

    print("4. Luồng Agent Linux (cbagent.chrome_install + LinuxAgent.chrome_heal, mock sh)")
    _vm0, _kr0, _ls0, _sh0, _wh0 = cbagent.VM_MARK, cbagent.CHROME_KEYRING, cbagent.CHROME_LIST, cbagent.sh, cbagent.shutil.which
    try:
        # 4a. chrome_install với sh giả (không chạy apt thật)
        cbagent.CHROME_KEYRING = os.path.join(tmp, "keyrings", "google-chrome.gpg")
        cbagent.CHROME_LIST = os.path.join(tmp, "sources.list.d", "google-chrome.list")
        sh_cmds = []; have_gc = [False]
        def fake_sh(argv, timeout=60, input=None):
            a = [str(x) for x in argv]; sh_cmds.append(a)
            if a[0] == "curl": open(a[-1], "wb").write(b"PUBKEY"); return 0, ""
            if a[0] == "gpg": open(cbagent.CHROME_KEYRING, "wb").write(b"GPG"); return 0, ""
            if "google-chrome-stable" in a: have_gc[0] = True; return 0, ""
            if a[:2] == ["google-chrome", "--version"]: return 0, "Google Chrome 131.0.6778.85"
            return 0, ""
        cbagent.sh = fake_sh
        cbagent.shutil.which = lambda n: ("/usr/bin/" + n) if (n == "gpg" or (n == "google-chrome" and have_gc[0])) else None
        ok_l, ver_l = cbagent.chrome_install(user="")
        repo_txt = open(cbagent.CHROME_LIST, encoding="utf-8").read()
        ck("chrome_install (Linux): curl khoá → gpg --dearmor → ghi nguồn APT → apt-get update + install google-chrome-stable",
           ok_l is True and ver_l == "131.0.6778.85"
           and any(c[0] == "curl" and cbagent.CHROME_KEY_URL in c for c in sh_cmds)
           and any(c[:2] == ["gpg", "--dearmor"] for c in sh_cmds)
           and "https://dl.google.com/linux/chrome/deb/ stable main" in repo_txt
           and any("google-chrome-stable" in c for c in sh_cmds), (ok_l, ver_l, sh_cmds))

        # 4b. Không phải VPS (CachyOS, không có VM_MARK) → không làm gì
        cbagent.VM_MARK = os.path.join(tmp, "khong-co-vm")
        bl_nv = os.path.join(tmp, "opt_nv"); os.makedirs(bl_nv)
        lcalls = []
        al_nv = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_nv, lambda m: None, rec=object())
        rl_nv = al_nv.chrome_heal(installer=lambda: lcalls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
        ck("Linux không có VM_MARK (CachyOS) → not_vm, không làm gì",
           rl_nv == "not_vm" and not lcalls and not os.path.exists(os.path.join(bl_nv, "logs", "chrome.done")), (rl_nv, lcalls))

        # 4c. VPS Linux có VM_MARK: đã có Chrome → không cài; khách gỡ → không cài lại
        cbagent.VM_MARK = os.path.join(tmp, "cloudblue-vm"); open(cbagent.VM_MARK, "w").write("1\n")
        bl_hv = os.path.join(tmp, "opt_hv"); os.makedirs(bl_hv)
        al_hv = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_hv, lambda m: None, rec=object())
        rl_hv = al_hv.chrome_heal(installer=lambda: lcalls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: True)
        al_hv2 = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_hv, lambda m: None, rec=object())
        rl_hv2 = al_hv2.chrome_heal(installer=lambda: lcalls.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
        ck("VPS Linux đã có Chrome → present, không cài; khách gỡ → done",
           rl_hv == "present" and rl_hv2 == "done" and not lcalls, (rl_hv, rl_hv2, lcalls))

        # 4d. VPS Linux chưa có Chrome → cài nền 1 lần; khách gỡ → không cài lại
        bl_ok = os.path.join(tmp, "opt_ok"); os.makedirs(bl_ok)
        al_ok = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_ok, lambda m: None, rec=object())
        rl_ok = al_ok.chrome_heal(installer=lambda: lcalls.append("l") or (True, "131.0.6778.85"), exists_fn=lambda: False)
        join_chrome()
        dl_ok = json.load(open(os.path.join(bl_ok, "logs", "chrome.done")))
        al_ok2 = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_ok, lambda m: None, rec=object())
        rl_ok2 = al_ok2.chrome_heal(installer=lambda: lcalls.append("l") or (True, "131.0.6778.85"), exists_fn=lambda: False)
        ck("VPS Linux chưa có Chrome → cài nền 1 lần, ghi logs/chrome.done; khách gỡ → done",
           rl_ok == "start" and lcalls == ["l"] and dl_ok["ok"] is True and dl_ok["tries"] == 1 and rl_ok2 == "done",
           (rl_ok, dl_ok, rl_ok2, lcalls))

        # 4e. VPS Linux lỗi 5 lần → lần 6 give_up
        bl_fl = os.path.join(tmp, "opt_fl"); os.makedirs(bl_fl)
        lfl = []
        for _ in range(5):
            al_fl = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_fl, lambda m: None, rec=object())
            rf = al_fl.chrome_heal(installer=lambda: lfl.append(1) or (False, "apt loi"), exists_fn=lambda: False)
            join_chrome()
            assert rf == "start"
        al_fl6 = cbagent.LinuxAgent(cbagent.LinuxSys(), DummyHost(), None, bl_fl, lambda m: None, rec=object())
        rf6 = al_fl6.chrome_heal(installer=lambda: lfl.append(1) or (True, "131.0.0.0"), exists_fn=lambda: False)
        ck("VPS Linux lỗi 5 lần → tries=5; lần 6 give_up không thử nữa",
           len(lfl) == 5 and json.load(open(os.path.join(bl_fl, "logs", "chrome.done")))["tries"] == 5 and rf6 == "give_up",
           (len(lfl), rf6))
    finally:
        cbagent.VM_MARK, cbagent.CHROME_KEYRING, cbagent.CHROME_LIST, cbagent.sh, cbagent.shutil.which = _vm0, _kr0, _ls0, _sh0, _wh0
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

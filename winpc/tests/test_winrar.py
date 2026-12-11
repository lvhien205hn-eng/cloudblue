# -*- coding: utf-8 -*-
"""Thử tự cài WinRAR cho mọi máy Windows khách thuê (pcagent.py) KHÔNG cần Postgres / mạng / bộ cài thật.
   Chạy mọi máy (Windows + Linux):  python winpc/tests/test_winrar.py"""
import hashlib, os, shutil, subprocess, sys, tempfile, threading, types

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
WINPC = os.path.dirname(HERE)
for p in (HERE, os.path.join(WINPC, "lib"), os.path.join(WINPC, "agent")):
    if p not in sys.path: sys.path.insert(0, p)

import cbcore as C                                    # noqa: E402
import pcagent                                        # noqa: E402
from cbsys import GPT_DATA, GPT_ESP                   # noqa: E402
from fakesys import FakeSys                           # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:500])


def join_winrar():
    for t in threading.enumerate():
        if t.name == "winrar-heal": t.join(10)


class DummyHost:
    def __init__(self, ver="10.0.19045.3803", user="user"):
        self._ver, self.user = ver, user
    def hostname(self): return "PC-TEST"
    def os_ver(self): return self._ver
    def os_name(self): return "Windows 10 Pro"
    def cpu(self): return ("Xeon", 8)
    def ram_gb(self): return 16.0
    def gpus(self): return []
    def lan_ip(self): return "10.0.0.2"
    def uptime(self): return 100
    def smbios(self): return {}
    def drivers(self): return None


def mk_win_fs(marker=None, extra_files=None):
    fs = FakeSys("uefi")
    d = fs.disk(0, 80, ssd=True, style="gpt")
    d.add(260, GPT_ESP, "FAT32")
    files = {"windows\\system32\\config\\system": b"x", "cloudbluepc\\cb.json": "{}"}
    if extra_files:
        files.update(extra_files)
    d.add(0, GPT_DATA, "NTFS", "Windows", "C", files=files)
    if marker:
        d.slots[1].vol.put("cloudbluepc\\" + marker, "ok")
    return fs


print("1. Hàm thuần (pcagent): winrar_state · winrar_exe_path · chrome_verify_sig")
ck("winrar_state: đủ 4 nhánh (install / present / done kể cả khi khách gỡ / give_up sau 5 lần / JSON lỗi)",
   pcagent.winrar_state(None, False) == "install"
   and pcagent.winrar_state(None, True) == "present"
   and pcagent.winrar_state({"ok": True, "ver": "7.23", "tries": 1}, True) == "done"
   and pcagent.winrar_state({"ok": True, "ver": "7.23", "tries": 1}, False) == "done"
   and pcagent.winrar_state('{"ok": true}', False) == "done"
   and pcagent.winrar_state({"ok": False, "tries": 1}, False) == "install"
   and pcagent.winrar_state({"ok": False, "tries": 4}, False) == "install"
   and pcagent.winrar_state({"ok": False, "tries": 5}, False) == "give_up"
   and pcagent.winrar_state({"ok": False, "tries": 6}, False) == "give_up"
   and pcagent.winrar_state({"ok": False, "tries": 5}, True) == "present"
   and pcagent.winrar_state("{hong", False) == "install")

tmp = tempfile.mkdtemp(prefix="cbwinrar_")
try:
    fake_rar = os.path.join(tmp, "WinRAR.exe")
    open(fake_rar, "wb").write(b"MZ")
    ck("winrar_exe_path: tìm thấy file tồn tại; không có → rỗng",
       pcagent.winrar_exe_path((os.path.join(tmp, "khongco.exe"), fake_rar)) == fake_rar
       and pcagent.winrar_exe_path((os.path.join(tmp, "khongco.exe"),)) == "")

    # Kiểm chrome_verify_sig truyền signer qua biến môi trường CB_SIG_WHO (KHÔNG nối thẳng vào lệnh PowerShell)
    run0 = pcagent.subprocess.run
    seen_sig = []

    def fake_sub_run(argv, **kw):
        seen_sig.append((argv, kw.get("env") or {}, kw.get("timeout")))
        out = b"OK\r\n" if (kw.get("env") or {}).get("CB_SIG_WHO") in ("Google", pcagent.WINRAR_SIGNER) else b"BAD:UnknownError\r\n"
        return types.SimpleNamespace(returncode=0, stdout=out, stderr=b"")

    try:
        pcagent.subprocess.run = fake_sub_run
        ok_g, det_g = pcagent.chrome_verify_sig(fake_rar)
        ok_w, det_w = pcagent.chrome_verify_sig(fake_rar, pcagent.WINRAR_SIGNER)
        ok_e, det_e = pcagent.chrome_verify_sig(fake_rar, "")
    finally:
        pcagent.subprocess.run = run0
    cmd_g, env_g, to_g = seen_sig[0]
    cmd_w, env_w, to_w = seen_sig[1]
    ps_str_g = cmd_g[-1]
    ps_str_w = cmd_w[-1]
    ck("chrome_verify_sig: truyền signer qua biến môi trường CB_SIG_WHO (Google mặc định & win.rar GmbH), timeout=180s, không nối chuỗi vào lệnh PS",
       ok_g is True and det_g == "OK" and env_g.get("CB_SIG_WHO") == "Google" and env_g.get("CB_SIG_PATH") == fake_rar and to_g == pcagent.SIG_TIMEOUT_S == 180
       and ok_w is True and det_w == "OK" and env_w.get("CB_SIG_WHO") == pcagent.WINRAR_SIGNER and to_w == 180
       and "CB_SIG_WHO" in ps_str_g and "Google" not in ps_str_g
       and "CB_SIG_WHO" in ps_str_w and pcagent.WINRAR_SIGNER not in ps_str_w
       and ok_e is False and len(seen_sig) == 2,
       (ok_g, det_g, ok_w, det_w, ok_e, len(seen_sig), to_g, to_w))

    try:
        pcagent.subprocess.run = lambda argv, **kw: (_ for _ in ()).throw(subprocess.TimeoutExpired(argv, kw.get("timeout")))
        ok_to, det_to = pcagent.chrome_verify_sig(fake_rar, pcagent.WINRAR_SIGNER)
    finally:
        pcagent.subprocess.run = run0
    ck("11.12a chrome_verify_sig: hết giờ (TimeoutExpired) → (False, 'TIMEOUT …')",
       ok_to is False and det_to.startswith("TIMEOUT"), (ok_to, det_to))

    print("2. Chuỗi tải + kiểm + cài (pcagent.winrar_install_win, dùng mock)")
    body_ok = b"W" * (pcagent.WINRAR_MIN_BYTES + 4096)
    sha_ok = hashlib.sha256(body_ok).hexdigest()
    dst_expected = os.path.join(tempfile.gettempdir(), pcagent.WINRAR_FILE)

    def dl_ok(u, d):
        seen_ok["url"] = u
        with open(d, "wb") as f: f.write(body_ok)

    sha0 = pcagent.WINRAR_SHA
    try:
        pcagent.WINRAR_SHA = sha_ok

        # 2a. Thành công — 11.12a: sha256 cố định đã khớp → KHÔNG gọi verify_sig, ghi log bỏ qua Authenticode
        seen_ok = {}; logs_ok = []; sig_ok = []
        ok, ver, err = pcagent.winrar_install_win(
            log=logs_ok.append, download=dl_ok, verify_sig=lambda p: sig_ok.append(p) or (False, "KHONG_DUOC_GOI"),
            run_inst=lambda a, t: seen_ok.update(argv=a, timeout=t) or (0, ""),
            check_exists=lambda: fake_rar)
        ck("winrar_install_win: ok → tải đúng URL, đúng sha256 thì KHÔNG gọi verify_sig + ghi log bỏ qua, chạy /S (timeout 600s), trả (True, '7.23', ''), xoá file tạm",
           ok is True and ver == "7.23" and err == "" and not sig_ok
           and seen_ok["url"] == pcagent.WINRAR_URL
           and seen_ok["argv"][1:] == ["/S"] and seen_ok["timeout"] == pcagent.WINRAR_TIMEOUT_S
           and any("WinRAR: đang tải" in m for m in logs_ok)
           and any("Authenticode" in m and "sha256" in m for m in logs_ok)
           and not os.path.exists(dst_expected),
           (ok, ver, err, seen_ok, sig_ok, logs_ok))

        # 2b. File nhỏ (<= 1 MB)
        ran_sm = []
        ok_sm, ver_sm, err_sm = pcagent.winrar_install_win(
            download=lambda u, d: open(d, "wb").write(b"nho"),
            verify_sig=lambda p: ran_sm.append("sig") or (True, "OK"),
            run_inst=lambda a, t: ran_sm.append("run") or (0, ""),
            check_exists=lambda: fake_rar)
        ck("file tải về <= 1 MB → từ chối, không kiểm chữ ký / không chạy, xoá file tạm",
           ok_sm is False and ver_sm == "" and "nho" in err_sm and not ran_sm and not os.path.exists(dst_expected),
           (ok_sm, ver_sm, err_sm, ran_sm))

        # 2c. Sai sha256
        ran_sh = []
        ok_sh, ver_sh, err_sh = pcagent.winrar_install_win(
            download=lambda u, d: open(d, "wb").write(b"X" * (pcagent.WINRAR_MIN_BYTES + 128)),
            verify_sig=lambda p: ran_sh.append("sig") or (True, "OK"),
            run_inst=lambda a, t: ran_sh.append("run") or (0, ""),
            check_exists=lambda: fake_rar)
        ck("sai sha256 → từ chối, không kiểm chữ ký / không chạy, xoá file tạm",
           ok_sh is False and ver_sh == "" and "sha256" in err_sh and not ran_sh and not os.path.exists(dst_expected),
           (ok_sh, ver_sh, err_sh, ran_sh))

        # 2d. 11.12a: sha256 cố định đã khớp → bỏ qua verify_sig (dù verify_sig giả trả False vẫn cài bình thường)
        ran_sg = []; sig_sg = []
        ok_sg, ver_sg, err_sg = pcagent.winrar_install_win(
            download=dl_ok, verify_sig=lambda p: sig_sg.append(p) or (False, "BAD:NotSigned"),
            run_inst=lambda a, t: ran_sg.append("run") or (0, ""),
            check_exists=lambda: fake_rar)
        ck("11.12a sha256 khớp → không gọi verify_sig, vẫn cài thành công và xoá file tạm",
           ok_sg is True and ver_sg == "7.23" and err_sg == "" and not sig_sg and ran_sg == ["run"] and not os.path.exists(dst_expected),
           (ok_sg, ver_sg, err_sg, sig_sg, ran_sg))

        # 2e. Bộ cài chạy xong (rc=0) nhưng không thấy WinRAR.exe
        ok_ne, ver_ne, err_ne = pcagent.winrar_install_win(
            download=dl_ok, verify_sig=lambda p: (True, "OK"),
            run_inst=lambda a, t: (0, ""), check_exists=lambda: "")
        ck("bộ cài chạy xong (mã 0) nhưng không có WinRAR.exe → trả False",
           ok_ne is False and ver_ne == "" and "WinRAR.exe" in err_ne and not os.path.exists(dst_expected),
           (ok_ne, ver_ne, err_ne))

        # 2f. Mã thoát != 0
        ok_rc, ver_rc, err_rc = pcagent.winrar_install_win(
            download=dl_ok, verify_sig=lambda p: (True, "OK"),
            run_inst=lambda a, t: (5, "access denied"), check_exists=lambda: fake_rar)
        ck("bộ cài thoát mã != 0 → trả False (dù check_exists có trả đường dẫn)",
           ok_rc is False and ver_rc == "" and "5" in err_rc and not os.path.exists(dst_expected),
           (ok_rc, ver_rc, err_rc))

        # 2g. Ném lỗi bên trong → không văng exception, trả (False, "", err)
        def dl_boom(u, d):
            open(d, "wb").write(b"partial")
            raise RuntimeError("mat mang giua chung")
        ok_ex, ver_ex, err_ex = pcagent.winrar_install_win(
            download=dl_boom, verify_sig=lambda p: (True, "OK"),
            run_inst=lambda a, t: (0, ""), check_exists=lambda: fake_rar)
        ck("ném lỗi bên trong → không văng lỗi, trả (False, '', err) và xoá file tạm",
           ok_ex is False and ver_ex == "" and "RuntimeError" in err_ex and "mat mang" in err_ex and not os.path.exists(dst_expected),
           (ok_ex, ver_ex, err_ex))
    finally:
        pcagent.WINRAR_SHA = sha0

    print("3. Luồng Agent Windows (pcagent.Agent.winrar_heal + winrar_info)")
    win0 = pcagent.WIN
    try:
        # 3a. Không phải Windows (not WIN) → skip
        pcagent.WIN = False
        fs_nw = mk_win_fs(); nw_calls = []
        ag_nw = pcagent.Agent(fs_nw, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_nw = ag_nw.winrar_heal(installer=lambda: nw_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("không phải Windows (not WIN) → skip, không cài, winrar_info là None",
           r_nw == "skip" and not nw_calls and ag_nw.winrar_info() is None and not fs_nw.exists("C:\\CloudBluePC\\logs\\winrar.done"),
           (r_nw, nw_calls, ag_nw.winrar_info()))

        pcagent.WIN = True

        # 3b. Máy chủ cloud phone (có file trong CF_SRV) → skip
        fs_srv = mk_win_fs(extra_files={"blue\\phonectl.py": b"# srv"}); srv_calls = []
        ag_srv = pcagent.Agent(fs_srv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_srv = ag_srv.winrar_heal(installer=lambda: srv_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "")
        fs_srv2 = mk_win_fs(extra_files={"blue\\cloudphoned.py": b"# srv"})
        ag_srv2 = pcagent.Agent(fs_srv2, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_srv2 = ag_srv2.winrar_heal(installer=lambda: srv_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "")
        ck("máy chủ cloud phone (CF_SRV: phonectl.py / cloudphoned.py) → skip, không cài, không ghi winrar.done, winrar_info là None",
           r_srv == "skip" and r_srv2 == "skip" and not srv_calls
           and ag_srv.winrar_info() is None and not fs_srv.exists("C:\\CloudBluePC\\logs\\winrar.done"),
           (r_srv, r_srv2, srv_calls))

        # 3c. Đã có sẵn WinRAR.exe → present + ghi winrar.done (ok, had=True); khách gỡ sau đó → done (không cài lại)
        fs_hv = mk_win_fs(); hv_calls = []
        ag_hv = pcagent.Agent(fs_hv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_hv = ag_hv.winrar_heal(installer=lambda: hv_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: fake_rar, srv_paths=())
        d_hv = C.load_json(fs_hv, "C:\\CloudBluePC\\logs\\winrar.done")
        ag_hv2 = pcagent.Agent(fs_hv, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_hv2 = ag_hv2.winrar_heal(installer=lambda: hv_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("đã có WinRAR.exe → present, ghi winrar.done (ok=True, had=True), không cài; khách gỡ → done (không cài lại)",
           r_hv == "present" and d_hv and d_hv.get("ok") is True and d_hv.get("had") is True
           and ag_hv.winrar_info() == {"s": "present"} and r_hv2 == "done" and not hv_calls,
           (r_hv, d_hv, ag_hv.winrar_info(), r_hv2, hv_calls))

        # 3d. Máy KHÔNG phải VPS ảo hoá (PC thật / VPS GPU, không có vm\maymau.*) vẫn cài (khác Chrome)
        fs_pc = mk_win_fs(marker=None); pc_calls = []; pc_logs = []
        ag_pc = pcagent.Agent(fs_pc, DummyHost(), None, "C:\\CloudBluePC", pc_logs.append)
        r_ch = ag_pc.chrome_heal(installer=lambda b: (True, "131.0.0.0", ""), exists_fn=lambda: "")
        r_wr = ag_pc.winrar_heal(installer=lambda: pc_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        join_winrar()
        d_pc = C.load_json(fs_pc, "C:\\CloudBluePC\\logs\\winrar.done")
        inf_pc = ag_pc.info()
        ag_pc2 = pcagent.Agent(fs_pc, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r_wr2 = ag_pc2.winrar_heal(installer=lambda: pc_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("máy KHÔNG phải VPS ảo hoá: Chrome not_vm nhưng WinRAR vẫn cài (7.23), ghi winrar.done + info['winrar']; khách gỡ → done",
           r_ch == "not_vm" and r_wr == "start" and len(pc_calls) == 1
           and d_pc and d_pc["ok"] is True and d_pc["ver"] == "7.23" and d_pc["tries"] == 1 and d_pc.get("agent") == pcagent.AGENT_VER
           and any("WinRAR: đã cài xong (7.23, lần 1)" in m for m in pc_logs)
           and inf_pc.get("winrar") == {"s": "ok", "v": "7.23", "n": 1} and "chrome" not in inf_pc
           and r_wr2 == "done",
           (r_ch, r_wr, d_pc, inf_pc.get("winrar"), r_wr2, pc_logs))

        # 3e. Thất bại 5 lần qua 5 lần khởi động → lần 6 give_up
        fs_fl = mk_win_fs(); fl_calls = []; fl_logs = []
        for _ in range(5):
            ag_fl = pcagent.Agent(fs_fl, DummyHost(), None, "C:\\CloudBluePC", fl_logs.append)
            rf = ag_fl.winrar_heal(installer=lambda: fl_calls.append(1) or (False, "", "loi mang"), exists_fn=lambda: "", srv_paths=())
            join_winrar()
            assert rf == "start", rf
        d_fl = C.load_json(fs_fl, "C:\\CloudBluePC\\logs\\winrar.done")
        ag_fl6 = pcagent.Agent(fs_fl, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        rf6 = ag_fl6.winrar_heal(installer=lambda: fl_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("thất bại 5 lần → tries=5, log đủ lần N/5; lần 6 give_up không thử nữa",
           len(fl_calls) == 5 and d_fl and d_fl["ok"] is False and d_fl["tries"] == 5 and rf6 == "give_up"
           and any("WinRAR: chưa cài được (lần 1/5): loi mang" in m for m in fl_logs)
           and any("WinRAR: chưa cài được (lần 5/5): loi mang" in m for m in fl_logs)
           and ag_fl6.winrar_info() == {"s": "give_up", "n": 5, "e": "loi mang"},
           (len(fl_calls), d_fl, rf6, ag_fl6.winrar_info()))

        # 3f. 11.12a · Lỗi → thử lại theo bậc 600 / 1800 / 3600 / 7200 giây (tối đa 5 lần) ngay trong cùng lần chạy agent
        fs_rt = mk_win_fs(); rt_calls = []
        ag_rt = pcagent.Agent(fs_rt, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        r1 = ag_rt.winrar_heal(installer=lambda: rt_calls.append(1) or (False, "", "tam mat mang"), exists_fn=lambda: "", srv_paths=())
        join_winrar()
        steps_ok = (r1 == "start" and rt_calls == [1])
        for idx, step in enumerate((600, 1800, 3600, 7200), start=2):
            fs_rt.clock += step - 1
            re_ = ag_rt.winrar_heal(installer=lambda: rt_calls.append(99) or (False, "", "som"), exists_fn=lambda: "", srv_paths=())
            fs_rt.clock += 1
            want_ok = (idx == 5)
            rd_ = ag_rt.winrar_heal(installer=(lambda ok_=want_ok, k=idx: rt_calls.append(k) or ((True, "7.23", "") if ok_ else (False, "", "tam mat mang"))),
                                    exists_fn=lambda: "", srv_paths=())
            join_winrar()
            steps_ok = steps_ok and (re_ == "fail" and rd_ == "start" and len(rt_calls) == idx)
        d_rt = C.load_json(fs_rt, "C:\\CloudBluePC\\logs\\winrar.done")
        ck("11.12a cài lỗi → thử lại đúng bậc 600 / 1800 / 3600 / 7200s, lần 5 cài thành công",
           steps_ok and rt_calls == [1, 2, 3, 4, 5] and d_rt and d_rt["ok"] is True and d_rt["tries"] == 5 and ag_rt.winrar_status == "ok",
           (steps_ok, rt_calls, d_rt, ag_rt.winrar_status))

        # 3g. Agent cũ ghi lỗi (kể cả đã tries=3) → reset tries, bản mới thử đủ 5 lần rồi mới thôi
        fs_old = mk_win_fs(); old_calls = []
        C.save_json(fs_old, "C:\\CloudBluePC\\logs\\winrar.done", {"ok": False, "ver": "", "tries": 3, "ts": 1, "err": "loi cu", "agent": "07.12h"})
        for _ in range(5):
            ag_o = pcagent.Agent(fs_old, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
            ro = ag_o.winrar_heal(installer=lambda: old_calls.append(1) or (False, "", "van loi"), exists_fn=lambda: "", srv_paths=())
            join_winrar()
            assert ro == "start", ro
        d_o = C.load_json(fs_old, "C:\\CloudBluePC\\logs\\winrar.done")
        ag_o6 = pcagent.Agent(fs_old, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        ro6 = ag_o6.winrar_heal(installer=lambda: old_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("agent cũ ghi lỗi (tries=3) → bản mới reset tries, thử lại đủ 5 lần (ghi agent mới) rồi mới give_up",
           len(old_calls) == 5 and d_o["tries"] == 5 and d_o.get("agent") == pcagent.AGENT_VER and d_o.get("err") == "van loi" and ro6 == "give_up",
           (len(old_calls), d_o, ro6))

        # 3h. Agent cũ đã cài ok (khách gỡ sau đó) → bản mới vẫn KHÔNG cài lại
        fs_ok = mk_win_fs(); ok_calls = []
        C.save_json(fs_ok, "C:\\CloudBluePC\\logs\\winrar.done", {"ok": True, "ver": "7.23", "tries": 1, "ts": 1, "agent": "07.12h"})
        ag_ok = pcagent.Agent(fs_ok, DummyHost(), None, "C:\\CloudBluePC", lambda m: None)
        rk = ag_ok.winrar_heal(installer=lambda: ok_calls.append(1) or (True, "7.23", ""), exists_fn=lambda: "", srv_paths=())
        ck("đã cài xong ở bản cũ (khách gỡ sau đó) → bản mới vẫn done, KHÔNG cài lại",
           rk == "done" and not ok_calls, (rk, ok_calls))
    finally:
        pcagent.WIN = win0
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

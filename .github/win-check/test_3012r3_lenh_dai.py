# -*- coding: utf-8 -*-
"""30/12r3 · #132: Windows chỉ nhận dòng lệnh ≤ 32.767 ký tự.
  Sự cố: cbkeep.sh nằm trong TUNE / PERM_SH → từ cbkeep v3 (28/12) TUNE dài 34.047 → Windows từ chối cả lệnh, điện thoại đám mây bật lên không được tối ưu;
  cbkeep v5 mã hoá 33.444 ký tự → máy thật không nhận được bản mới.
  Bài này canh: (a) mọi lệnh gửi vào máy đều ngắn · (b) gửi từng khúc ghép lại đúng từng byte, hỏng 1 khúc thì giữ bản cũ · (c) máy đang chạy thiếu tối ưu được làm bù 1 lần
  · (d) lệnh quá dài phải in cảnh báo · (e) máy thật: install_keep / cbguard."""
import base64, importlib.util, io, os, re, shutil, subprocess, sys, tempfile, contextlib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
def ck(ten, dung, them=""):
    OK[1] += 1; OK[0] += bool(dung)
    print(("  ✓ " if dung else "  ✗ ") + ten + ("" if dung else f" → {str(them)[:400]}"), flush=True)
def nap(ten, *p):
    sp = importlib.util.spec_from_file_location(ten, os.path.join(ROOT, *p)); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m
def tim_sh():
    for c in (shutil.which("sh"), r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe", "/bin/sh"):
        if c and os.path.isfile(c): return c
MAX = 32000                                                    # chừa lề so với 32.767
ADB = r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0\nx_main\adb.exe"
dai = lambda cmd, sr="192.168.100.100:5555": len(subprocess.list2cmdline([ADB, "-s", sr, "shell", cmd]))

nha = tempfile.mkdtemp(prefix="cb_3012r3_"); cu = os.environ.get("BLUE_HOME"); os.environ["BLUE_HOME"] = nha
try:
    argv, sys.argv = sys.argv, ["phonectl.py"]
    pc = nap("phonectl_3012r3", "windows", "phonectl.py"); rp = nap("realphone_3012r3", "windows", "realphone.py"); sys.argv = argv
    SH = tim_sh(); D = "/data/local/tmp"

    print("a. Độ dài lệnh")
    ck("TUNE + PERM_SH ngắn (≤ 20.000 ký tự, tính cả đường dẫn adb)", dai(pc.TUNE) <= 20000 and dai(pc.PERM_SH) <= 20000, (dai(pc.TUNE), dai(pc.PERM_SH)))
    ck("KEEP_UP_SH / KEEP_OFF_SH không còn nhúng cả file cbkeep.sh", len(pc.KEEP_UP_SH) < 2000 and len(pc.KEEP_OFF_SH) < 2000, (len(pc.KEEP_UP_SH), len(pc.KEEP_OFF_SH)))
    lenh = pc.keep_put_cmds()
    ck(f"keep_put: {len(lenh)} lệnh, lệnh nào cũng ≤ ADB_CMD_MAX", all(dai(x) <= pc.ADB_CMD_MAX for x in lenh) and pc.ADB_CMD_MAX <= MAX, [dai(x) for x in lenh])

    print("b. Ghép file trong máy (sh thật)")
    if not SH: print("  BỎ QUA — máy không có sh")
    else:
        class May:
            """« điện thoại » giả: /data/local/tmp = thư mục tạm, setsid chỉ ghi lại."""
            def __init__(s): s.d = tempfile.mkdtemp(prefix="cb_may_").replace("\\", "/"); s.boot = "boot-1"; open(s.d + "/boot_id", "w", newline="\n").write("boot-1\n")
            def sh(s, cmd):
                cmd = cmd.replace(D, s.d).replace("/proc/sys/kernel/random/boot_id", s.d + "/boot_id")
                f = s.d + "/_lenh.sh"; open(f, "w", encoding="utf-8", newline="\n").write('setsid() { echo "SETSID $*" >> ' + s.d + '/_setsid.log; }\n' + cmd + "\n")
                r = subprocess.run([SH, f], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60); return r.returncode, r.stdout + r.stderr
            def doc(s, t):
                try: return open(s.d + "/" + t, "rb").read()
                except OSError: return None
            def dong(s): shutil.rmtree(s.d, ignore_errors=True)
        goc = pc.CBKEEP_SH.encode("utf-8")
        m = May(); rc, o = m.sh(pc.KEEP_UP_SH)
        ck("máy chưa có cbkeep → in CBKEEP_NEED, chưa bật gì", "CBKEEP_NEED" in o and m.doc("_setsid.log") is None, o)
        o = "".join(m.sh(x)[1] for x in lenh)
        ck("gửi từng khúc → file ghép đúng từng byte, bật lại 1 lần, dọn file tạm", "CBKEEP_OK" in o and m.doc("cbkeep.sh") == goc
           and (m.doc("_setsid.log") or b"").count(b"SETSID") == 1 and m.doc(".cbk_up.b64") is None and m.doc("cbkeep.sh.new") is None, (o, len(m.doc("cbkeep.sh") or b"")))
        rc, o = m.sh(pc.KEEP_UP_SH); ck("đúng bản rồi → không đòi gửi nữa", "CBKEEP_NEED" not in o, o)
        open(m.d + "/.cbkeep_off", "w").write("1\n"); rc, o = m.sh(pc.KEEP_UP_SH); ck("máy đặt tay .cbkeep_off → không đòi, không bật", "CBKEEP_NEED" not in o, o); m.dong()
        m = May(); open(m.d + "/cbkeep.sh", "w", newline="\n").write("#!/system/bin/sh\nCBKEEP_V=3\n")
        o = "".join(m.sh(x)[1] for i, x in enumerate(lenh) if i != 1)
        ck("mất 1 khúc giữa đường → CBKEEP_BAD, bản cũ còn nguyên", "CBKEEP_BAD" in o and "CBKEEP_OK" not in o and m.doc("cbkeep.sh") == b"#!/system/bin/sh\nCBKEEP_V=3\n" and m.doc("cbkeep.sh.new") is None, o)
        rc, o = m.sh(pc.KEEP_UP_SH); ck("bản cũ → vẫn được bật canh tiếp + đòi bản mới", "CBKEEP_NEED" in o and b"SETSID" in (m.doc("_setsid.log") or b""), o); m.dong()

        print("c. Tối ưu bù máy bật lúc TUNE còn bị từ chối")
        m = May(); rc, o = m.sh(pc.TUNE_ASK_SH); ck("chưa có dấu của lần bật này → CB_TUNE_NEED", "CB_TUNE_NEED" in o, o)
        m.sh(pc.TUNED_SH); rc, o = m.sh(pc.TUNE_ASK_SH); ck("tối ưu xong (TUNED_SH ghi boot_id) → thôi hỏi", "CB_TUNE_NEED" not in o, o)
        open(m.d + "/boot_id", "w", newline="\n").write("boot-2\n"); rc, o = m.sh(pc.TUNE_ASK_SH); ck("máy khởi động lại → hỏi lại", "CB_TUNE_NEED" in o, o)
        m.sh("date +%s > /data/local/tmp/.cb_tune_ask"); rc, o = m.sh(pc.TUNE_ASK_SH); ck("vừa thử trong 1 giờ → không hỏi dồn", "CB_TUNE_NEED" not in o, o)
        os.remove(m.d + "/boot_id"); os.remove(m.d + "/.cb_tune_ask"); rc, o = m.sh(pc.TUNE_ASK_SH); ck("không đọc được boot_id → không hỏi", "CB_TUNE_NEED" not in o, o); m.dong()
    ck("làm bù trên máy đang mở không đổi cỡ chữ (app khỏi vẽ lại), mọi lệnh khác giữ nguyên", "font_scale" in pc.TUNE and "font_scale" not in pc.TUNE_LIVE and 120 < len(pc.TUNE) - len(pc.TUNE_LIVE) < 260
       and all(x in pc.TUNE_LIVE for x in ("fw.max_users 8", "deviceidle disable", "enable_freeform_support 1", "am start-user", "chmod 666 /dev/tun", pc.TUNED_SH)), len(pc.TUNE) - len(pc.TUNE_LIVE))
    ck("TUNE ghi dấu, PERM_SH hỏi dấu", pc.TUNED_SH in pc.TUNE and pc.TUNE_ASK_SH in pc.PERM_SH and pc.TUNE_ASK_SH not in pc.TUNE)

    goi = []
    def adb_gia(tra):
        def f(*a, timeout=60):
            c = a[-1]; goi.append(c); return subprocess.CompletedProcess(a, 0, tra(c), "")
        return f
    adb_goc = pc.adb; pc._HEAL_T0 = __import__("time").time()
    kq = lambda c: ("CB_TUNE_NEED\nCBKEEP_NEED\n" if c == pc.PERM_SH else "CBKEEP_NEED\n" if pc.TUNE in c or pc.TUNE_LIVE in c else "CBKEEP_OK\n" if "echo CBKEEP_OK" in c else "")
    pc.adb = adb_gia(kq)
    with contextlib.redirect_stdout(io.StringIO()): pc.grant_perms("may1", 16384)
    ck("grant_perms: PERM_SH → TUNE bù (ghi mốc giờ trước) → gửi cbkeep 1 lần", goi[0] == pc.PERM_SH and goi[1].startswith("date +%s > /data/local/tmp/.cb_tune_ask; ") and goi[1].endswith(pc.TUNE_LIVE)
       and len(goi) == 2 + len(lenh) and "echo CBKEEP_OK" in goi[-1], [x[:60] for x in goi])
    goi.clear()
    with contextlib.redirect_stdout(io.StringIO()): pc.grant_perms("may1", 16384, heal=False)
    ck("heal=False (đường vừa bật máy, sắp chạy tune) → không TUNE 2 lần", not any(pc.TUNE in x or pc.TUNE_LIVE in x for x in goi), [x[:60] for x in goi])
    goi.clear(); pc.adb = adb_gia(lambda c: ""); pc.grant_perms("may1", 16384); ck("máy đủ rồi → đúng 1 lệnh như trước", goi == [pc.PERM_SH], [x[:60] for x in goi])
    goi.clear(); pc._HEAL_T0 -= 200; pc.adb = adb_gia(kq)
    with contextlib.redirect_stdout(io.StringIO()): pc.grant_perms("may1", 16384)
    ck("lượt perms đã chạy quá 150 giây → để lượt sau mới tối ưu bù (không quá 300 giây)", not any(pc.TUNE in x or pc.TUNE_LIVE in x for x in goi), [x[:60] for x in goi]); pc._HEAL_T0 += 200
    goi.clear(); pc.android_ready = lambda *a, **k: True
    pc.adb = adb_gia(lambda c: "0.5\nLITE\n" if "animator_duration_scale; [" in c else kq(c))
    ck("tune(): TUNE → gửi cbkeep nếu máy đòi → kiểm đã ăn", pc.tune("may1", 16384) is True and goi[0] == pc.TUNE and "echo CBKEEP_OK" in goi[len(lenh)] and len(goi) == len(lenh) + 2, [x[:60] for x in goi])
    pc.adb = adb_gia(lambda c: ""); b = io.StringIO()
    with contextlib.redirect_stdout(b): hong = pc.keep_put(16384)
    ck("gửi hỏng → trả False + in lý do", hong is False and "chưa gửi được cbkeep.sh" in b.getvalue(), b.getvalue()); pc.adb = adb_goc

    print("d. Lệnh quá dài thì phải thấy")
    if os.name == "nt":
        b = io.StringIO()
        with contextlib.redirect_stdout(b): r = pc.run(["cmd", "/c", "rem", "x" * 40000])
        ck("run() gặp lệnh > 32.767 ký tự → mã 127 + in « LỆNH QUÁ DÀI »", r.returncode == 127 and "LỆNH QUÁ DÀI" in b.getvalue(), (r.returncode, b.getvalue()))
        ck("lệnh TUNE thật nay Windows chạy được (chạy « cmd /c rem » cùng độ dài)", pc.run(["cmd", "/c", "rem", "x" * 7000]).returncode in (0, 1))
    else: print("  BỎ QUA — chỉ có ở Windows")

    print("e. Máy thật")
    gui, may = [], None
    def sh_that(cmd, timeout=30):
        gui.append(cmd)
        if cmd == "su -c id": return 0, "uid=0(root)"
        g = re.fullmatch(r"su -c '(.*)'", cmd, re.S)
        if not g: return 0, ""
        if not may: return 0, "UP_OK KW_OK GW_OK KR_OK GR_OK"
        return may.sh(g[1].replace("/data/adb/service.d", may.d + "/svc"))
    if SH:
        may = May(); os.makedirs(may.d + "/svc", exist_ok=True); dev = rp.Dev(sh_that, install=None, model="SM-G965F", log=lambda *a: None)
        ck("install_keep: máy nhận đủ từng byte cbkeep.sh + trình khởi động", dev.install_keep() is True and may.doc("cbkeep.sh") == rp.CBKEEP_SH.encode("utf-8")
           and may.doc("svc/cbkeep.sh") == rp._KEEP_BOOT_SH.encode("utf-8"), (len(may.doc("cbkeep.sh") or b""), gui[-1][:120]))
        ck("bật bằng setsid, không sót file tạm", b"SETSID" in (may.doc("_setsid.log") or b"") and not [f for f in os.listdir(may.d) if f.startswith(".cbup_")], os.listdir(may.d))
        ck("mọi lệnh gửi máy thật ≤ 32.000 ký tự", max(dai(c) for c in gui) <= MAX, sorted(dai(c) for c in gui)[-3:])
        may.dong(); may = May(); os.makedirs(may.d + "/svc", exist_ok=True); open(may.d + "/cbkeep.sh", "w", newline="\n").write("CBKEEP_V=4\n"); n = [0]
        def sh_rot(cmd, timeout=30):
            if "echo UP_OK" in cmd:
                n[0] += 1
                if n[0] == 2: return 1, "error: device offline"
            return sh_that(cmd, timeout)
        ck("rớt adb giữa chừng → trả False, bản cũ còn nguyên, xoá file tạm", rp.Dev(sh_rot, install=None, model="SM-G965F", log=lambda *a: None).install_keep() is False
           and may.doc("cbkeep.sh") == b"CBKEEP_V=4\n" and not [f for f in os.listdir(may.d) if f.startswith(".cbup_")], os.listdir(may.d)); may.dong(); may = None
    gui.clear(); dev = rp.Dev(sh_that, install=None, model="SM-G965F", log=lambda *a: None); dev.guard_status = lambda: {"alive": False, "ver": "", "pct": 0, "nb": 0}
    rp.time = type("T", (), {"sleep": staticmethod(lambda *_: None), "time": staticmethod(__import__("time").time)})
    dev.install_guard(perf_pct=90, model="SM-G965F"); dev.install_keep(); dev.remove_guard()
    ck("cbguard + cbkeep + gỡ cbguard: mọi lệnh ≤ 32.000 ký tự", max(dai(c) for c in gui) <= MAX, sorted(dai(c) for c in gui)[-3:])
    ck("kịch bản ngắn vẫn đi 1 lệnh như cũ, dài mới chia khúc", dev._b64_in("QUJD") == "echo QUJD" and dev._b64_in("A" * 31001).startswith("{ cat ") and rp.B64_ONE_MAX <= 31000)
finally:
    os.environ.pop("BLUE_HOME", None) if cu is None else os.environ.__setitem__("BLUE_HOME", cu); shutil.rmtree(nha, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

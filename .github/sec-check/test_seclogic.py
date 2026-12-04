# -*- coding: utf-8 -*-
"""04/12 — kiểm logic "app chặn chụp màn không còn đen" của windows/bluestream.py (không cần máy Android):
     python3 .github/sec-check/test_seclogic.py
   1. chọn cách theo Android: 9 → không đụng · có su (MuMu 12) → uid 1000 qua su · daemon cpsu đang chạy / adb đã root → lệnh thường
      · 04/12b: không su (MuMu 15 / KernelSU) → adb root 1 lần bật daemon cpsu (thoát nhóm tiến trình adbd) → adb unroot → lệnh thường
      · adb root bị từ chối → như cũ (báo 1 lần) · máy khởi động lại (daemon mất) → bật lại daemon
   2. lệnh chạy: bản cbsec + cpsu-su 1000 bọc trong đúng cách root của máy; không có dấu nháy lạ
   3. cách mới không ra hình → chạy lại NGAY bằng cách cũ + máy đó dùng cách cũ 1 giờ; dọn tiến trình bằng chính uid 1000
   4. dòng "CBSEC off" từ máy → máy đó về cách cũ; "CBSEC on" ghi nhật ký + đếm lên web
   5. bật lại nhanh giữa phiên giữ đúng cách đang chạy; STREAM_SECURE=0 tắt hẳn; STREAM_SECURE_ADBROOT=0 không adb root; md5 ghim
   6. tóm tắt gửi web (cloud_nodes.stream.sec)"""
import importlib.util, io, os, re, sys, time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
spec = importlib.util.spec_from_file_location("bluestream", os.path.join(ROOT, "windows", "bluestream.py"))
bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:400])


class Dev:
    """Máy Android giả: trả lời các lệnh adb mà sec_plan / sec_daemon_up / ScrcpyVideo gọi.
       su: các kiểu su có cho adb ("su -c" · "su 0 sh -c") · adbroot: "adb root" được · rooted: adbd đang là root · daemon: daemon cpsu đang chạy."""
    def __init__(self, sdk, su=(), adbroot=False, rooted=False, daemon=False):
        self.sdk, self.su, self.adbroot, self.rooted, self.daemon, self.cmds = sdk, su, adbroot, rooted, daemon, []

    def run_plain(self, c):
        """Lệnh chạy bằng uid của adbd (shell, hoặc root nếu adbd root)."""
        if c == "id -u": return 0, "0\n" if self.rooted else "2000\n"
        if c.startswith(bs.SU_DEV + " 1000 -c "):                      # cpsu-su: đã root → tự đổi uid · không → hỏi daemon
            if self.rooted or self.daemon: return 0, "1000\n" if '"id -u"' in c else ""
            return 1, "su: root chưa bật / daemon không chạy\n"
        if "cpsu daemon --dir" in c:
            if not self.rooted: return 1, "mkdir: Permission denied\n"
            self.daemon = True; return 0, "RUNNING pid=4242 version=2.0:CPSU selinux=Permissive\n"
        return 0, ""

    def shell(self, c):
        self.cmds.append(c)
        return self._do(c)

    def _do(self, c):
        if c.startswith("getprop ro.build.version.sdk"): return 0, f"{self.sdk}\n"
        if c.startswith("chmod 755 "): return self._do(c.split("; ", 1)[1])
        m = re.match(r"^(su -c|su 0 sh -c) '(.*)'$", c)
        if m:
            if m.group(1) not in self.su: return 127, "/system/bin/sh: su: inaccessible or not found\n"
            c2 = m.group(2)
            if c2 == "id -u": return 0, "0\n"
            if c2.startswith(bs.SU_DEV + " 1000 -c "): return 0, "1000\n" if '"id -u"' in c2 else ""
            return 0, ""
        return self.run_plain(c)


DEVS = {}


def fake_adb(serial, *args, timeout=20):
    d = DEVS.get(serial)
    if d is None: return 1, "", "device not found"
    if args[:1] == ("shell",) and len(args) == 2:
        code, out = d.shell(args[1]); return code, out, ""
    d.cmds.append(" ".join(args))
    if args[:1] == ("get-state",): return 0, "device\n", ""
    if args[:1] == ("forward",): return 1, "", "error: cannot bind"
    if args == ("root",):
        if not d.adbroot: return 1, "", "adbd cannot run as root in production builds\n"
        d.rooted = True; return 0, "restarting adbd as root\n", ""
    if args == ("unroot",): d.rooted = False; return 0, "restarting adbd as non root\n", ""
    return 0, "", ""


PUSHED = []
bs.adb = fake_adb
bs.adb_connect = lambda s: None
bs._push_pinned = lambda serial, fp, dev, what: PUSHED.append((serial, dev, what))
bs.ensure_sec_files = lambda wait=True: True
bs.ensure_jar = lambda: True
bs.push_jar = lambda s: None
LOGS = []
bs.log = lambda *a: LOGS.append(" ".join(str(x) for x in a))
_real_sleep = bs.time.sleep
bs.time.sleep = lambda s: None                                      # adb root / unroot chờ 2 giây — test không cần chờ


def reset():
    bs._SEC.clear(); bs._SEC_BAD.clear(); bs._SEC_SAID.clear(); bs._SEC_DMN.clear(); bs._SEC_ST.clear(); PUSHED.clear(); LOGS.clear()


def adb_verbs(d): return [c for c in d.cmds if c in ("root", "unroot")]


print("1. chọn cách theo Android / root")
reset()
DEVS.update({"a9": Dev(28, su=("su -c",)), "a12": Dev(31, su=("su -c",)), "a12aosp": Dev(31, su=("su 0 sh -c",)),
             "a12rooted": Dev(31, rooted=True), "a12dmn": Dev(32, daemon=True), "a15": Dev(35, adbroot=True),
             "a15no": Dev(35), "a12no": Dev(31)})
ck("md5 ghim scrcpy-server-cbsec đủ 32 ký tự hex", bool(re.fullmatch(r"[0-9a-f]{32}", bs.SEC_FILE[1])), bs.SEC_FILE)
pc = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
ck("cpsu-su + daemon cpsu: cùng md5 với phonectl", bs.SU_FILE[1] in pc and bs.CPSU_FILE[1] in pc)
ck("daemon cpsu dùng chung thư mục với Root theo app (phonectl CPSU_DEV)", f'CPSU_DEV = "{bs.CPSU_DIR_DEV}"' in pc)
ck("máy chủ tải đủ 3 file (cbsec, cpsu-su, cpsu)", set(f[0] for f in bs.SEC_FILES) == {"scrcpy-server-cbsec", "cpsu-su-x86_64", "cpsu-x86_64"})
ck("Android 9 → không đụng (đã có màn ảo bảo mật)", bs.sec_plan("a9") is None and not any("su" in c for c in DEVS["a9"].cmds), DEVS["a9"].cmds)
ck("Android 12 + su -c (MuMu 12) → uid 1000 qua 'su -c'", bs.sec_plan("a12") == "su -c", bs._SEC.get("a12"))
ck("… đã chép bản cbsec + cpsu-su vào máy, không adb root", {(d, w) for s, d, w in PUSHED if s == "a12"} == {(bs.SEC_DEV, "scrcpy-cbsec"), (bs.SU_DEV, "cpsu-su")}
   and not adb_verbs(DEVS["a12"]), (PUSHED, DEVS["a12"].cmds))
ck("Android 12 + su AOSP → 'su 0 sh -c'", bs.sec_plan("a12aosp") == "su 0 sh -c", bs._SEC.get("a12aosp"))
ck("adb đã là root → '' (lệnh thường)", bs.sec_plan("a12rooted") == "", bs._SEC.get("a12rooted"))
ck("daemon cpsu đang chạy (khách bật Root theo app) → '' và KHÔNG adb root", bs.sec_plan("a12dmn") == "" and not adb_verbs(DEVS["a12dmn"]), DEVS["a12dmn"].cmds)
r = bs.sec_plan("a15")
ck("Android 15 (KernelSU, không su) → adb root bật daemon cpsu → '' (lệnh thường)", r == "" and DEVS["a15"].daemon, (r, DEVS["a15"].cmds))
ck("… adb root rồi adb unroot đúng 1 lần, adbd trả về không root", adb_verbs(DEVS["a15"]) == ["root", "unroot"] and not DEVS["a15"].rooted, DEVS["a15"].cmds)
dc = [c for c in DEVS["a15"].cmds if "cpsu daemon --dir" in c]
ck("… daemon thoát nhóm tiến trình adbd (cgroup.procs) + đúng thư mục Root theo app", len(dc) == 1 and "/sys/fs/cgroup/cgroup.procs" in dc[0]
   and "echo $$ >" in dc[0] and f"D={bs.CPSU_DIR_DEV};" in dc[0] and "cpsu install" not in dc[0], dc)
ck("… chép file daemon cpsu (md5 ghim) vào máy", ("a15", bs.CPSU_TMP, "cpsu") in PUSHED, PUSHED)
ck("… nhật ký ghi rõ vừa bật daemon cpsu", any("vừa bật daemon cpsu" in x for x in LOGS), LOGS[-2:])
r = bs.sec_plan("a15no"); n0 = len([x for x in LOGS if "không chạy được uid 1000" in x])
ck("Android 15 adb root bị từ chối → như cũ (None) + báo nhật ký 1 lần, không unroot", r is None and n0 == 1 and adb_verbs(DEVS["a15no"]) == ["root"],
   (LOGS[-2:], DEVS["a15no"].cmds))
bs._SEC.pop("a15no", None); bs.sec_plan("a15no")
ck("… hỏi lại: không báo nữa, không thử adb root lại trong 30 phút", len([x for x in LOGS if "không chạy được uid 1000" in x]) == 1
   and DEVS["a15no"].cmds.count("root") == 1, DEVS["a15no"].cmds)
r = bs.sec_plan("a12no")
ck("Android 12 không su, không adb root → như cũ (None)", r is None, bs._SEC.get("a12no"))
c0 = len(DEVS["a12"].cmds); bs.sec_plan("a12")
ck("hỏi lại trong 30 phút → dùng kết quả đã nhớ, chỉ 1 lệnh kiểm uid 1000", len(DEVS["a12"].cmds) == c0 + 1 and "id -u" in DEVS["a12"].cmds[-1], DEVS["a12"].cmds[c0:])
c0 = len(DEVS["a15"].cmds); r = bs.sec_plan("a15")
ck("Android 15 hỏi lại khi daemon còn chạy → '' không adb root nữa", r == "" and "root" not in DEVS["a15"].cmds[c0:], DEVS["a15"].cmds[c0:])
DEVS["a15"].daemon = False; bs._SEC_DMN["a15"] = (time.time() - 120, True)          # máy khởi động lại (daemon mất) 2 phút sau lần bật trước
c0 = len(DEVS["a15"].cmds); r = bs.sec_plan("a15")
ck("máy 15 khởi động lại (daemon mất) → tự bật lại daemon bằng adb root", r == "" and DEVS["a15"].daemon and DEVS["a15"].cmds[c0:].count("root") == 1,
   DEVS["a15"].cmds[c0:])
DEVS["a15"].daemon = False; c0 = len(DEVS["a15"].cmds); r = bs.sec_plan("a15")
ck("… khởi động lại liên tục: trong 1 phút không adb root lần nữa (như cũ lần này)", r is None and "root" not in DEVS["a15"].cmds[c0:], DEVS["a15"].cmds[c0:])

DEVS["a12hang"] = Dev(31, su=("su -c",)); _sh = DEVS["a12hang"].shell
def _hang(c, _sh=_sh):
    if c.startswith("chmod 755 ") and " su -c " in f" {c.split('; ', 1)[1][:6]} ": return -1, ""   # su treo (đợi bấm cho phép) → adb() quá giờ -1
    return _sh(c)
DEVS["a12hang"].shell = _hang
r = bs.sec_plan("a12hang")
ck("su treo → thôi su ngay (không thử 'su 0 sh -c'), không treo khách", r is None and not any("su 0 sh -c" in c for c in DEVS["a12hang"].cmds), DEVS["a12hang"].cmds)
_ens = bs.ensure_sec_files; CALLS = []
bs.ensure_sec_files = lambda wait=True: (CALLS.append(wait), False)[1]
bs._SEC.pop("a12", None); r = bs.sec_plan("a12")
ck("file chưa tải xong → KHÔNG chờ (wait=False), lần này như cũ, ~1 phút sau hỏi lại", r is None and CALLS == [False]
   and bs._SEC["a12"]["t"] < time.time() - bs.SEC_RECHECK_S + 61, (CALLS, bs._SEC.get("a12")))
bs.ensure_sec_files = _ens; bs._SEC.pop("a12", None); bs.sec_plan("a12")
ck("khoá riêng từng máy (máy này đang hỏi không chặn máy khác)", "a12" in bs._SEC_LOCKS and "a15" in bs._SEC_LOCKS and bs._SEC_LOCKS["a12"] is not bs._SEC_LOCKS["a15"])

print("2. lệnh chạy")
w = bs.sec_wrap("su -c", "CLASSPATH=/x app_process / a b=c")
ck("su -c '<cpsu-su> 1000 -c \"…\"'", w == f"su -c '{bs.SU_DEV} 1000 -c \"CLASSPATH=/x app_process / a b=c\"'", w)
ck("'' (daemon cpsu / adb root) → không bọc su", bs.sec_wrap("", "X") == f'{bs.SU_DEV} 1000 -c "X"')


class FakeProc:
    def __init__(self, cmd): self.cmd = cmd; self.stdout = io.BytesIO(b""); self.killed = False
    def poll(self): return 1
    def kill(self): self.killed = True


POPEN = []
_real_popen = bs.subprocess.Popen
bs.subprocess.Popen = lambda args, **kw: (POPEN.append(args), FakeProc(args))[1]
_real_thread = bs.threading.Thread


class SyncThread:                                        # chạy luôn (để đếm lệnh dọn tiến trình)
    def __init__(self, target=None, args=(), kwargs=None, daemon=None): self.t, self.a, self.k = target, args, kwargs or {}
    def start(self):
        try: self.t(*self.a, **self.k)
        except Exception: pass


bs.threading.Thread = SyncThread
reset(); DEVS["a12"].cmds.clear()
sv = bs.ScrcpyVideo("a12", 1280, 30, 3000, lambda *a: None, iframe=1.0)
err = None
try: sv.start()
except Exception as e: err = e
cmds = [a[-1] for a in POPEN]
ck("lần 1: bản cbsec chạy bằng uid 1000 qua su -c", len(cmds) >= 1 and cmds[0].startswith(f"su -c '{bs.SU_DEV} 1000 -c \"CLASSPATH={bs.SEC_DEV} app_process")
   and cmds[0].endswith("i-frame-interval=1\"'"), cmds[:1])
ck("… lệnh bên trong không có dấu nháy (bọc 2 lớp an toàn)", "'" not in cmds[0][len("su -c '"):-1] and cmds[0].count('"') == 2, cmds[:1])

print("3. cách mới không ra hình → cách cũ ngay")
ck("lần 2 (cùng start): scrcpy gốc, không su", len(cmds) == 2 and cmds[1].startswith(f"CLASSPATH={bs.JAR_DEV} app_process"), cmds)
ck("máy đánh dấu dùng cách cũ ~1 giờ", time.time() + 50 * 60 < bs._SEC_BAD.get("a12", 0) <= time.time() + 3600 + 5, bs._SEC_BAD)
ck("dọn tiến trình uid 1000 bằng chính uid 1000 (su -c '<cpsu-su> 1000 -c \"pkill -f scid=…\"')",
   any(c.startswith(f"su -c '{bs.SU_DEV} 1000 -c \"pkill -f scid=") for c in DEVS["a12"].cmds), DEVS["a12"].cmds)
ck("lỗi cuối cùng vẫn báo ra (forward lỗi như cũ)", err is not None and "forward" in str(err), err)
ck("trong 1 giờ: sec_plan → None (cách cũ)", bs.sec_plan("a12") is None)
POPEN.clear(); reset(); DEVS["a15"].daemon = True
sv = bs.ScrcpyVideo("a15", 1280, 30, 3000, lambda *a: None, iframe=1.0)
try: sv.start()
except Exception: pass
cmds = [a[-1] for a in POPEN]
ck("Android 15: bản cbsec chạy bằng lệnh thường '<cpsu-su> 1000 -c \"…\"' (daemon cpsu)", cmds and cmds[0].startswith(f"{bs.SU_DEV} 1000 -c \"CLASSPATH={bs.SEC_DEV} app_process"), cmds[:1])
ck("… dọn tiến trình: '<cpsu-su> 1000 -c \"pkill -f scid=…\"'", any(c.startswith(f"{bs.SU_DEV} 1000 -c \"pkill -f scid=") for c in DEVS["a15"].cmds), DEVS["a15"].cmds[-6:])

print("4. dòng CBSEC từ máy")
reset(); bs.sec_plan("a12")
sv = bs.ScrcpyVideo("a12", 1280, 30, 3000, lambda *a: None); sv.sec = "su -c"
p = FakeProc("x"); p.stdout = io.BytesIO(b"[server] WARN: CBSEC on api=DisplayControl uid=1000 sdk=35\n")
sv._srvlog(p)
ck("CBSEC on → ghi '✓ màn ảo BẢO MẬT', không đánh dấu lỗi", any("màn ảo BẢO MẬT đang chạy" in x for x in LOGS) and "a12" not in bs._SEC_BAD, LOGS[-2:])
ck("… đếm 'on' để báo web", bs._SEC_ST.get("a12", (0, ""))[1] == "on", bs._SEC_ST)
ck("… không ghi dòng thô của scrcpy (đỡ rác nhật ký mỗi lần bật lại)", not any("[scrcpy hình" in x and "CBSEC" in x for x in LOGS))
p = FakeProc("x"); p.stdout = io.BytesIO(b"[server] WARN: CBSEC off DisplayControl=null uid=0 sdk=35\n")
sv._srvlog(p)
ck("CBSEC off → máy về cách cũ + đếm 'bad'", bs._SEC_BAD.get("a12", 0) > time.time() and bs._SEC_ST["a12"][1] == "bad", bs._SEC_BAD)

print("5. bật lại nhanh · tắt")
reset(); bs.sec_plan("a12"); bs._SEC["a12"]["t"] = time.time() - 99999       # đã quá 30 phút giữa phiên
ck("bật lại nhanh giữa phiên (probe=False) → giữ cách đang chạy dù đã quá 30 phút", bs.sec_plan("a12", probe=False) == "su -c")
ck("máy chưa hỏi lần nào + bật lại nhanh → cách cũ, không gọi adb", bs.sec_plan("chua-hoi", probe=False) is None)
old = bs.SEC_ON; bs.SEC_ON = False
ck("STREAM_SECURE=0 → tắt hẳn", bs.sec_plan("a12") is None and bs.sec_plan("a15") is None)
bs.SEC_ON = old
reset(); DEVS["a15x"] = Dev(35, adbroot=True); old = bs.SEC_ADBROOT; bs.SEC_ADBROOT = False
r = bs.sec_plan("a15x")
ck("STREAM_SECURE_ADBROOT=0 → không adb root (như cũ)", r is None and not adb_verbs(DEVS["a15x"]), DEVS["a15x"].cmds)
bs.SEC_ADBROOT = old
sv = bs.ScrcpyVideo("a9", 960, 30, 2000, lambda *a: None, kind="cbv")
ck("cbvideo (Android 9) không dùng cách này", sv.sec is None)

print("6. báo web (cloud_nodes.stream.sec)")
reset()
ck("chưa có máy nào → không gửi", bs.sec_summary() is None)
now = time.time()
bs._SEC_ST.update({"m1": (now, "on"), "m2": (now - 60, "on"), "m3": (now, "noroot"), "m4": (now, "bad"), "m5": (now - 7 * 3600, "noroot")})
s = bs.sec_summary(now)
ck("đếm máy đang chạy màn ảo bảo mật / còn cách cũ + lý do (bỏ máy > 6 giờ không mở)", s == {"on": 2, "old": 2, "w": {"bad": 1, "noroot": 1}}, s)
src = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read()
ck("vòng báo đường nối gửi kèm stream['sec']", 'stream["sec"] = sec' in src and "sec = sec_summary()" in src)

bs.subprocess.Popen = _real_popen; bs.threading.Thread = _real_thread; bs.time.sleep = _real_sleep
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

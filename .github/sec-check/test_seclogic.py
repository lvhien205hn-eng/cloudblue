# -*- coding: utf-8 -*-
"""04/12 — kiểm logic "app chặn chụp màn không còn đen" của windows/bluestream.py (không cần máy Android):
     python3 .github/sec-check/test_seclogic.py
   1. chọn cách theo Android: 9 → không đụng · 12 có root → uid 1000 · 12 không root → như cũ (báo 1 lần) · 15 → disable_secure_windows
   2. lệnh chạy: bản cbsec + cpsu-su 1000 bọc trong đúng cách root của máy; không có dấu nháy lạ
   3. cách mới không ra hình → chạy lại NGAY bằng cách cũ + máy đó dùng cách cũ 6 giờ; dọn tiến trình bằng root
   4. dòng "CBSEC off" từ máy → máy đó về cách cũ; "CBSEC on" chỉ ghi nhật ký
   5. bật lại nhanh giữa phiên giữ đúng cách đang chạy; STREAM_SECURE=0 tắt hẳn; md5 ghim đủ 32 ký tự"""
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
    """Máy Android giả: trả lời các lệnh adb shell mà sec_plan / ScrcpyVideo gọi."""
    def __init__(self, sdk, roots=(), dbg="1", dsw="null"):
        self.sdk, self.roots, self.dbg, self.dsw, self.cmds = sdk, roots, dbg, dsw, []

    def shell(self, c):
        self.cmds.append(c)
        if c.startswith("getprop ro.build.version.sdk"): return 0, f"{self.sdk}\n{self.dbg}\n{self.dsw}\n"
        if c.startswith("settings put secure disable_secure_windows 1"): self.dsw = "1"; return 0, ""
        if c in ("id -u",): return 0, "0\n" if "" in self.roots else "2000\n"
        m = re.match(r"^(su -c|su 0 sh -c) '(.*)'$", c)
        if m:
            if m.group(1) not in self.roots: return 1, ""
            c2 = m.group(2)
        elif c.startswith("chmod 755 "):
            c2 = c.split("; ", 1)[1]
            return self.shell(c2)
        elif "" in self.roots: c2 = c
        else: return 0, "2000\n"
        if c2 == "id -u": return 0, "0\n"
        if c2.startswith(bs.SU_DEV + " 1000 -c "): return 0, "1000\n"
        if c2.startswith("pkill"): return 0, ""
        return 0, ""


DEVS = {}


def fake_adb(serial, *args, timeout=20):
    d = DEVS.get(serial)
    if d is None: return 1, "", "device not found"
    if args[:1] == ("shell",) and len(args) == 2:
        code, out = d.shell(args[1]); return code, out, ""
    if args[:1] == ("get-state",): return 0, "device\n", ""
    if args[:1] == ("forward",): return 1, "", "error: cannot bind"
    d.cmds.append(" ".join(args)); return 0, "", ""


PUSHED = []
bs.adb = fake_adb
bs.adb_connect = lambda s: None
bs._push_pinned = lambda serial, fp, dev, what: PUSHED.append((serial, dev, what))
bs.ensure_sec_files = lambda wait=True: True
bs.ensure_jar = lambda: True
bs.push_jar = lambda s: None
LOGS = []
bs.log = lambda *a: LOGS.append(" ".join(str(x) for x in a))


def reset():
    bs._SEC.clear(); bs._SEC_BAD.clear(); bs._SEC_SAID.clear(); PUSHED.clear(); LOGS.clear()


print("1. chọn cách theo Android")
reset()
DEVS.update({"a9": Dev(28, ("su -c",)), "a12": Dev(31, ("su -c",)), "a12aosp": Dev(31, ("su 0 sh -c",)), "a12adbroot": Dev(31, ("",)),
             "a12no": Dev(31, ()), "a15": Dev(35, ()), "a15set": Dev(35, (), dsw="1"), "a15nodbg": Dev(35, (), dbg="0")})
ck("md5 ghim scrcpy-server-cbsec đủ 32 ký tự hex", bool(re.fullmatch(r"[0-9a-f]{32}", bs.SEC_FILE[1])), bs.SEC_FILE)
ck("cpsu-su: cùng md5 với phonectl", bs.SU_FILE[1] in open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read())
ck("Android 9 → không đụng (đã có màn ảo bảo mật)", bs.sec_plan("a9") is None and not any("su" in c for c in DEVS["a9"].cmds), DEVS["a9"].cmds)
ck("Android 12 + su -c (MuMu) → chạy bằng uid 1000 qua 'su -c'", bs.sec_plan("a12") == "su -c", bs._SEC.get("a12"))
ck("… đã chép bản cbsec + cpsu-su vào máy", {(d, w) for s, d, w in PUSHED if s == "a12"} == {(bs.SEC_DEV, "scrcpy-cbsec"), (bs.SU_DEV, "cpsu-su")}, PUSHED)
ck("Android 12 + su AOSP → 'su 0 sh -c'", bs.sec_plan("a12aosp") == "su 0 sh -c", bs._SEC.get("a12aosp"))
ck("Android 12 + adb root → '' (chạy thẳng)", bs.sec_plan("a12adbroot") == "", bs._SEC.get("a12adbroot"))
r = bs.sec_plan("a12no"); n0 = len([x for x in LOGS if "không cho máy chủ quyền root" in x])
ck("Android 12 không root → như cũ (None) + báo nhật ký", r is None and n0 == 1, LOGS[-3:])
bs._SEC.pop("a12no", None); bs.sec_plan("a12no")
ck("… báo 1 lần / 6 giờ (hỏi lại không báo nữa)", len([x for x in LOGS if "không cho máy chủ quyền root" in x]) == 1)
ck("Android 15 → bật disable_secure_windows, scrcpy gốc (None)", bs.sec_plan("a15") is None and DEVS["a15"].dsw == "1"
   and "settings put secure disable_secure_windows 1" in DEVS["a15"].cmds, DEVS["a15"].cmds)
ck("… không gọi su / không chép file", not any("su" in c.split()[0] for c in DEVS["a15"].cmds) and not any(s == "a15" for s, _, _ in PUSHED))
ck("Android 15 đã bật sẵn → không ghi lại", bs.sec_plan("a15set") is None and not any(c.startswith("settings put") for c in DEVS["a15set"].cmds))
bs.sec_plan("a15nodbg")
ck("Android 15 không debuggable → vẫn bật + báo có thể bị bỏ qua", any("KHÔNG debuggable" in x for x in LOGS), LOGS[-2:])
c0 = len(DEVS["a12"].cmds); bs.sec_plan("a12")
ck("hỏi lại trong 30 phút → dùng kết quả đã nhớ, không gọi adb", len(DEVS["a12"].cmds) == c0)

DEVS["a12hang"] = Dev(31, ("su -c",)); _sh = DEVS["a12hang"].shell
def _hang(c, _sh=_sh):
    if c.startswith("su "): return -1, ""                               # su treo (đợi bấm cho phép) → adb() quá giờ trả -1
    return _sh(c)
DEVS["a12hang"].shell = _hang
t0 = len(DEVS["a12hang"].cmds); r = bs.sec_plan("a12hang")
ck("su treo → thôi ngay ở cách đầu (không thử tiếp 2 cách kia), như cũ", r is None and sum(1 for c in DEVS["a12hang"].cmds if "id -u" in c) == 0, DEVS["a12hang"].cmds)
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
ck("adb root → không bọc su", bs.sec_wrap("", "X") == f'{bs.SU_DEV} 1000 -c "X"')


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
ck("máy đánh dấu dùng cách cũ 6 giờ", bs._SEC_BAD.get("a12", 0) > time.time() + 5 * 3600, bs._SEC_BAD)
ck("dọn tiến trình uid 1000 bằng root (su -c 'pkill -f scid=…')", any(c.startswith("su -c 'pkill -f scid=") for c in DEVS["a12"].cmds), DEVS["a12"].cmds)
ck("lỗi cuối cùng vẫn báo ra (forward lỗi như cũ)", err is not None and "forward" in str(err), err)
ck("trong 6 giờ: sec_plan → None (cách cũ)", bs.sec_plan("a12") is None)

print("4. dòng CBSEC từ máy")
reset(); bs.sec_plan("a12")
sv = bs.ScrcpyVideo("a12", 1280, 30, 3000, lambda *a: None); sv.sec = "su -c"
p = FakeProc("x"); p.stdout = io.BytesIO(b"[server] WARN: CBSEC on api=SurfaceControl uid=1000 sdk=31\n")
sv._srvlog(p)
ck("CBSEC on → ghi '✓ màn ảo BẢO MẬT', không đánh dấu lỗi", any("màn ảo BẢO MẬT đang chạy" in x for x in LOGS) and "a12" not in bs._SEC_BAD, LOGS[-2:])
ck("… không ghi dòng thô của scrcpy (đỡ rác nhật ký mỗi lần bật lại)", not any("[scrcpy hình" in x and "CBSEC" in x for x in LOGS))
p = FakeProc("x"); p.stdout = io.BytesIO(b"[server] WARN: CBSEC off SurfaceControl=null uid=0 sdk=31\n")
sv._srvlog(p)
ck("CBSEC off → máy về cách cũ 6 giờ", bs._SEC_BAD.get("a12", 0) > time.time(), bs._SEC_BAD)

print("5. bật lại nhanh · tắt")
reset(); bs.sec_plan("a12"); bs._SEC["a12"]["t"] = time.time() - 99999       # đã quá 30 phút giữa phiên
ck("bật lại nhanh giữa phiên (probe=False) → giữ cách đang chạy dù đã quá 30 phút", bs.sec_plan("a12", probe=False) == "su -c")
ck("máy chưa hỏi lần nào + bật lại nhanh → cách cũ, không gọi adb", bs.sec_plan("chua-hoi", probe=False) is None)
old = bs.SEC_ON; bs.SEC_ON = False
ck("STREAM_SECURE=0 → tắt hẳn", bs.sec_plan("a12") is None and bs.sec_plan("a15") is None)
bs.SEC_ON = old
sv = bs.ScrcpyVideo("a9", 960, 30, 2000, lambda *a: None, kind="cbv")
ck("cbvideo (Android 9) không dùng cách này", sv.sec is None)

bs.subprocess.Popen = _real_popen; bs.threading.Thread = _real_thread
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

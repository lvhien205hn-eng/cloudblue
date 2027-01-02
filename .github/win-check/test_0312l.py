# -*- coding: utf-8 -*-
"""03/12l · 📱 MÁY THẬT + BOX PHONE — windows/maythat.py (kiểm / chuẩn bị mọi máy đang cắm, Android 10 · 12 · 15) + cpapi admin/real-check
   + vá chữ Việt qua pipe của vpsrelay.py. Không có điện thoại thật ở đây: adb giả trả đúng dạng chữ của adb thật.
   python3 .github/win-check/test_0312l.py"""
import ast, contextlib, importlib.util, io, json, os, re, subprocess, sys, tempfile, threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()
def quiet(fn, *a, **k):
    buf = io.StringIO(); r = e = None
    with contextlib.redirect_stdout(buf):
        try: r = fn(*a, **k)
        except Exception as x: e = x
    return r, e, buf.getvalue()

home = tempfile.mkdtemp(prefix="mt0312l-"); os.environ["CB_HOME"] = home
spec = importlib.util.spec_from_file_location("maythat_t", os.path.join(ROOT, "windows", "maythat.py")); M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
MT, CPA, CPD, SUA, GRD, VPS = rd("windows/maythat.py"), rd("cpapi.py"), rd("cloudphoned.py"), rd("windows/sua-tat-ca.py"), rd(".github/guard/check.py"), rd("windows/vpsrelay.py")

def probe(rel, sdk, model="SM-G973F", brand="samsung", mem=7654321, cpu=8, bat=85, temp=310, stay=0, tout=30000, adbt="null", setup=1, lock="false", secure="false",
          free=52428800, size="1440x3040"):
    return ("@@rel=%s\n@@sdk=%s\n@@model=%s\n@@brand=%s\n@@abi=arm64-v8a\n@@size=Physical size: %s\n@@bat=level: %s\n@@temp=temperature: %s\n@@stay=%s\n@@tout=%s\n"
            "@@adbt=%s\n@@setup=%s\n@@lock=%s\n@@kg=KeyguardServiceDelegate showing=false showingAndNotOccluded=false inputRestricted=false occluded=false secure=%s dreaming=false\n"
            "@@mem=MemTotal: %s kB\n@@cpu=%s\n@@free=/dev/block/dm-8 115000000 60000000 %s 55%% /data\n@@end\n") % (rel, sdk, model, brand, size, bat, temp, stay, tout, adbt, setup, lock, secure, mem, cpu, free)

print("1. đọc 'adb devices -l'")
ADB_L = """* daemon not running; starting now at tcp:5037
* daemon started successfully
List of devices attached
R58M10AAA              device product:beyond1 model:SM_G973F device:beyond1 transport_id:3
R58M10BBB              unauthorized transport_id:4
R58M10CCC              offline transport_id:5
0123456789ABCDEF       device product:box model:BOX_A12 device:box transport_id:6
0123456789ABCDEF       device product:box model:BOX_A12 device:box transport_id:7
127.0.0.1:16384        device product:mumu model:MuMu device:x transport_id:1
emulator-5554          device product:sdk model:sdk device:x transport_id:2
R58M10DDD              no permissions (user in plugdev group; are your udev rules wrong?); see [http://developer.android.com/tools/device.html] transport_id:8
"""
dv = M.list_devs(ADB_L)
ck("chỉ lấy điện thoại thật (bỏ máy ảo 127.0.0.1 / emulator-), đủ trạng thái: đã nối · chưa cho phép · offline · không có quyền; tên mẫu đọc từ adb",
   [(d["serial"], d["state"]) for d in dv] == [("R58M10AAA", "device"), ("R58M10BBB", "unauthorized"), ("R58M10CCC", "offline"), ("0123456789ABCDEF", "device"),
                                               ("0123456789ABCDEF", "device"), ("R58M10DDD", "no permissions")] and dv[0]["model"] == "SM G973F" and dv[0]["tid"] == "3", dv)
ck("box ROM chưa đổi serial: phát hiện số máy TRÙNG", M.dup_serials(dv) == ["0123456789ABCDEF"] and M.dup_serials(dv[:3]) == [])
ck("adb trả rỗng / chữ lạ → không máy nào, không lỗi", M.list_devs("") == [] and M.list_devs(None) == [] and M.list_devs("List of devices attached\n\n") == [])

print("2. đọc thông tin máy — Android 10 · 12 · 15")
a10, a12, a15 = M.parse_probe(probe("10", 29, mem=3800000)), M.parse_probe(probe("12", 31)), M.parse_probe(probe("15", 35, model="SM-A156E", mem=5800000))
ck("Android 10 (SDK 29) · 12 (SDK 31) · 15 (SDK 35) nhận đúng bản; RAM làm tròn theo số ghi trên hộp (3,6 → 4 · 7,3 → 8 · 5,5 → 6); số nhân, màn hình, pin, nhiệt độ",
   (a10["android"], a12["android"], a15["android"]) == ("10", "12", "15") and (a10["ram"], a12["ram"], a15["ram"]) == (4, 8, 6) and a12["cpu"] == 8
   and a12["size"] == "1440x3040" and a12["bat"] == 85 and a12["temp"] == 31 and a12["free"] == 50.0 and a15["model"] == "SM-A156E", (a10, a15))
ck("Android 12L (SDK 32) vẫn tính là 12; bản lạ (SDK 99) lấy theo số bản máy báo; máy không trả lời → None",
   M.parse_probe(probe("12", 32))["android"] == "12" and M.parse_probe(probe("17", 99))["android"] == "17" and M.parse_probe("error: device offline") is None and M.parse_probe("") is None)
ck("khoá màn hình: 'secure=true' = có mật khẩu / PIN; locksettings false = còn khoá vuốt; chưa qua cài đặt ban đầu (0)",
   M.parse_probe(probe("12", 31, secure="true"))["secure"] is True and a12["secure"] is False and a12["lock_off"] is False
   and M.parse_probe(probe("12", 31, lock="true"))["lock_off"] is True and M.parse_probe(probe("12", 31, setup=0))["setup"] is False and a12["setup"] is True)

print("3. việc phải làm tay / việc tự chỉnh")
P = lambda **o: M.plan_of(M.parse_probe(probe(**o)))
p12, p10, p15 = P(rel="12", sdk=31), P(rel="10", sdk=29), P(rel="15", sdk=35, lock="true", adbt="0")
fx = lambda p: [c for _, c in p["fix"]]
ck("Android 12: tự tắt khoá vuốt + tự đặt 'không thu hồi quyền gỡ lỗi USB sau 7 ngày'; Android 10 không có mục 7 ngày; máy đã chỉnh rồi → không còn gì",
   fx(p12) == ["locksettings set-disabled true", "settings put global adb_allowed_connection_time 0"] and fx(p10) == ["locksettings set-disabled true"]
   and fx(p15) == [] and not p15["bad"] and not p12["bad"])
ck("máy đặt mật khẩu / PIN → việc PHẢI làm tay (không tự gỡ mật khẩu của máy), không thử tắt khoá vuốt", "KHÔNG" in " ".join(P(rel="12", sdk=31, secure="true")["bad"])
   and "locksettings set-disabled true" not in fx(P(rel="12", sdk=31, secure="true")))
ck("chưa qua cài đặt ban đầu → phải làm tay · Android 6 quá cũ → không dùng · Android 9 / 16: cảnh báo chưa thử, vẫn cho dùng",
   P(rel="12", sdk=31, setup=0)["bad"] and P(rel="6.0", sdk=23)["bad"] and not P(rel="9", sdk=28)["bad"] and P(rel="9", sdk=28)["warn"] and P(rel="16", sdk=36)["warn"] and not P(rel="16", sdk=36)["bad"])
ck("pin yếu / pin nóng / bộ nhớ đầy → cảnh báo (không chặn)", len(P(rel="12", sdk=31, bat=9, temp=470, free=900000)["warn"]) == 3 and not P(rel="12", sdk=31, bat=9)["bad"])
ck("công cụ KHÔNG bật 'màn hình luôn sáng' cho máy đang nằm kho (tránh lưu ảnh màn hình / nóng máy — chỉ bật lúc giao cho khách)",
   not any("stayon" in c for c in fx(p12)) and "svc power stayon" not in MT.split("def plan_of")[1].split("STATE_HELP")[0])

print("4. BOX 40 máy: kiểm song song, chỉnh đúng máy, không đụng máy đang có khách")
PNG = b"\x89PNG\r\n\x1a\n" + b"x" * 5000
class Box:
    def __init__(s):
        s.calls = []; s.lock = threading.Lock(); s.devs = {}; s.maxpar = 0; s.par = 0
        for i in range(40):
            v = (("10", 29), ("12", 31), ("15", 35))[i % 3]
            s.devs["BOX%04d" % i] = dict(rel=v[0], sdk=v[1], model="BOX-A" + v[0])
        s.devs["BOX0005"].update(secure="true"); s.devs["BOX0007"]["state"] = "unauthorized"; s.devs["BOX0008"]["state"] = "offline"
    def text(s):
        return "List of devices attached\n" + "".join("%s %s product:b model:%s transport_id:%d\n" % (k, d.get("state", "device"), d["model"].replace("-", "_"), n)
                                                      for n, (k, d) in enumerate(s.devs.items())) + "127.0.0.1:16384 device model:MuMu\n"
    def run(s, args, timeout=20, binary=False):
        with s.lock: s.calls.append(list(args[1:])); s.par += 1; s.maxpar = max(s.maxpar, s.par)
        try:
            import time; time.sleep(0.01)
            if args[1:3] == ["devices", "-l"]: return 0, s.text()
            sr = args[2]; d = s.devs[sr]
            if args[3] == "exec-out": return 0, PNG
            if args[4] == M.PROBE: return 0, probe(**{k: v for k, v in d.items() if k != "state"})
            if args[4].startswith("locksettings set-disabled"): d["lock"] = "true"
            if args[4].startswith("settings put global adb_allowed"): d["adbt"] = "0"
            return 0, ""
        finally:
            with s.lock: s.par -= 1
KHO = {"BOX0001": {"label": "A12 #01", "status": "rented", "mname": "Box A12", "mandroid": "12"}, "BOX0002": {"label": "A12 #02", "status": "ready", "mname": "Box A12", "mandroid": "12"}}
M.kho_of = lambda c: (KHO, True)
bx = Box(); (res, err, out) = quiet(M.check_all, "adb", True, None, True, {}, bx.run)
rows, dups, summ, kho_ok = res if res else ([], [], "", False)
by = {r["s"]: r for r in rows}
ck("40 máy: kiểm hết, chạy SONG SONG (không lần lượt từng máy), in tiến độ CB_STEP k/40 cho web",
   err is None and len(rows) == 40 and bx.maxpar >= 4 and out.count("CB_STEP ") == 40 and "CB_STEP 40/40" in out, (err, len(rows), bx.maxpar))
ck("tóm tắt: 37 sẵn sàng · 1 cần làm tay (máy đặt PIN) · 2 chưa nối được; đếm theo bản Android 10 / 12 / 15",
   "40 máy đang cắm: 37 sẵn sàng" in summ and "1 cần làm tay" in summ and "2 chưa nối được" in summ and "Android 10: 14 máy · Android 12: 12 máy · Android 15: 12 máy" in summ, summ)
sh = lambda sr: [c[3] for c in bx.calls if c[:2] == ["-s", sr] and c[2] == "shell" and c[3] != M.PROBE]
ck("máy Android 12 chưa chỉnh → đã tắt khoá vuốt + đặt không thu hồi quyền USB; ghi 'vừa chỉnh'; thử lấy hình được",
   sh("BOX0004") == ["locksettings set-disabled true", "settings put global adb_allowed_connection_time 0"] and len(by["BOX0004"]["did"]) == 2 and by["BOX0004"]["shot"] is True and by["BOX0004"]["ok"])
ck("máy ĐANG CÓ KHÁCH THUÊ: chỉ đọc thông tin — không chạy lệnh chỉnh nào, không lấy hình màn hình của khách",
   sh("BOX0001") == [] and not [c for c in bx.calls if c[:2] == ["-s", "BOX0001"] and c[2] == "exec-out"] and "shot" not in by["BOX0001"] and by["BOX0001"]["ok"]
   and any("đang có khách" in w for w in by["BOX0001"]["warn"]))
ck("máy đặt PIN: không ok, có việc làm tay, không lấy hình; máy chưa cho phép / offline: hướng dẫn đúng việc, không gửi lệnh nào vào máy",
   not by["BOX0005"]["ok"] and by["BOX0005"]["bad"] and "shot" not in by["BOX0005"] and "CHƯA CHO PHÉP" in by["BOX0007"]["bad"][0] and "OFFLINE" in by["BOX0008"]["bad"][0]
   and not [c for c in bx.calls if c[:2] in (["-s", "BOX0007"], ["-s", "BOX0008"])])
allowed = lambda c: c == ["devices", "-l"] or (c[2] == "exec-out" and c[3:] == ["screencap", "-p"]) or (c[2] == "shell" and c[3] in (M.PROBE, "locksettings set-disabled true", "settings put global adb_allowed_connection_time 0"))
ck("mọi lệnh gửi vào máy đều nằm trong danh sách cho phép (đọc thông tin · 2 lệnh chỉnh · chụp thử) — không xoá, không gỡ, không cài gì",
   all(allowed(c) for c in bx.calls), [c for c in bx.calls if not allowed(c)][:3])
ck("đối chiếu kho: máy ở kho ghi mẫu Android 12 nhưng máy chạy Android 15 → cảnh báo đổi mẫu; máy đúng mẫu thì không",
   any("đổi mẫu" in w for w in by["BOX0002"]["warn"]) and by["BOX0002"]["a"] == "15" and by["BOX0001"]["a"] == "12" and not any("đổi mẫu" in w for w in by["BOX0001"]["warn"]))
bx2 = Box(); (res2, err2, out2) = quiet(M.check_all, "adb", False, None, False, {}, bx2.run)
ck("CHỈ KIỂM: không chạy lệnh chỉnh nào trên bất kỳ máy nào, vẫn báo việc chưa chỉnh",
   err2 is None and not [c for c in bx2.calls if len(c) > 3 and c[2] == "shell" and c[3] != M.PROBE] and any("chưa chỉnh" in w for w in {r["s"]: r for r in res2[0]}["BOX0004"]["warn"]))
bx3 = Box(); (res3, _, _) = quiet(M.check_all, "adb", True, "BOX0003", False, {}, bx3.run)
ck("--may <số máy>: chỉ kiểm đúng 1 máy đó", len(res3[0]) == 1 and res3[0][0]["s"] == "BOX0003" and {c[1] for c in bx3.calls if c[0] == "-s"} == {"BOX0003"})
bx4 = Box(); bx4.text = lambda: ADB_L
bx4.devs = {"R58M10AAA": dict(rel="12", sdk=31)}
(res4, err4, _) = quiet(M.check_all, "adb", True, None, False, {}, bx4.run)
d4 = {r["s"]: r for r in res4[0]}
ck("số máy TRÙNG: báo rõ 2 máy cùng số, KHÔNG gửi lệnh nào vào các máy đó (adb không biết gửi cho máy nào)",
   err4 is None and d4["0123456789ABCDEF"]["st"] == "dup" and "TRÙNG" in d4["0123456789ABCDEF"]["bad"][0] and "2 máy" in d4["0123456789ABCDEF"]["bad"][0]
   and not [c for c in bx4.calls if c[:2] == ["-s", "0123456789ABCDEF"]] and "TRÙNG" in res4[2])

print("5. bản in cho người đọc + bản gọn cho web")
(_, _, rep) = quiet(M.report, rows, dups, summ, True, True)
ck("mỗi máy 1 dòng (box 40 máy vẫn đọc được), máy lỗi lên đầu, có CHI TIẾT việc phải làm + TÓM TẮT + nhắc thêm máy sẵn sàng chưa ở kho",
   rep.count("\n ✓ BOX") + rep.count("\n ⚠ BOX") + rep.count("\n ✗ BOX") == 40 and rep.index("BOX0005") < rep.index("BOX0000") and "CHI TIẾT" in rep and "TÓM TẮT: 40 máy" in rep
   and "CHƯA Ở KHO" in rep and "Thêm tất cả" in rep and "CÁCH NỐI MÁY" in rep, rep[:500])
M.usb_hint = lambda: ["Windows đang thấy 3 thiết bị giống điện thoại cắm vào máy này nhưng adb chưa nhận máy nào."]
(_, _, rep0) = quiet(M.report, [], [], "", True, True)
ck("không thấy máy nào → nói rõ + gợi ý của Windows + hướng dẫn bật Gỡ lỗi USB (Android 10 · 12 · 15, Samsung / Xiaomi / OPPO, box phone, driver)",
   "Chưa thấy điện thoại nào" in rep0 and "Windows đang thấy 3" in rep0 and all(x in rep0 for x in ("Gỡ lỗi USB", "Số bản dựng", "Xiaomi", "BOX PHONE", "driver", "Android 12 · 15")), rep0[:300])
cp_ = M.compact(rows)
ck("bản gọn cho web: mỗi số máy → bản Android, sẵn sàng hay không, số việc phải làm tay (không kèm chữ dài)",
   cp_["BOX0004"] == {"a": "12", "ok": True, "n": 0, "m": "BOX-A12", "ram": 8, "cpu": 8} and cp_["BOX0005"]["ok"] is False and cp_["BOX0005"]["n"] == 1 and cp_["BOX0007"]["a"] is None
   and len(json.dumps(cp_)) < 40 * 90)

print("6. chạy thật (không có adb / không có máy) + chữ Việt qua pipe")
env = dict(os.environ, CB_HOME=home, PATH="/nonexistent", PYTHONIOENCODING="ascii"); env.pop("PYTHONUTF8", None)
py = sys.executable
r1 = subprocess.run([py, os.path.join(ROOT, "windows", "maythat.py"), "--web", "--chi-kiem"], capture_output=True, timeout=60, env=env, cwd=tempfile.gettempdir())
o1 = r1.stdout.decode("utf-8", "replace")
ck("KHÓI maythat: máy chủ chưa có adb → 'CB_ERR Không tìm thấy adb…', thoát 2, không Traceback — kể cả khi pipe KHÔNG phải UTF-8 (như cpapi trên Windows)",
   r1.returncode == 2 and o1.startswith("CB_ERR Không tìm thấy adb") and b"Traceback" not in r1.stdout + r1.stderr, (r1.returncode, o1[:200], r1.stderr[-300:]))
r2 = subprocess.run([py, os.path.join(ROOT, "windows", "vpsrelay.py")], input=b"{}\n", capture_output=True, timeout=60, env=env, cwd=tempfile.gettempdir())
o2 = r2.stdout.decode("utf-8", "replace")
ck("VÁ 03/12k: vpsrelay.py in chữ Việt qua pipe không phải UTF-8 → vẫn ra 'CB_ERR Địa chỉ VPS…' (bản 03/12k văng UnicodeEncodeError ở đây)",
   r2.returncode == 2 and "CB_ERR Địa chỉ VPS phải là IPv4" in o2 and b"Traceback" not in r2.stdout + r2.stderr and b"UnicodeEncodeError" not in r2.stderr, (r2.returncode, o2[:200], r2.stderr[-300:]))
fake_bin = tempfile.mkdtemp(prefix="adbfake-"); pt = os.path.join(home, "platform-tools"); os.makedirs(pt, exist_ok=True)
adbf = os.path.join(pt, "adb"); open(adbf, "w").write("#!/bin/sh\nif [ \"$1\" = devices ]; then echo 'List of devices attached'; echo 'R58M10BBB unauthorized transport_id:4'; fi\n"); os.chmod(adbf, 0o755)
r3 = subprocess.run([py, os.path.join(ROOT, "windows", "maythat.py"), "--web"], capture_output=True, timeout=60, env=dict(env, PATH=os.environ["PATH"]), cwd=tempfile.gettempdir())
o3 = r3.stdout.decode("utf-8", "replace")
js = next((json.loads(l[8:]) for l in o3.splitlines() if l.startswith("CB_JSON ")), None)
ck("KHÓI maythat --web với adb (giả) có 1 máy chưa cho phép: CB_STEP → bản in → CB_JSON → CB_DONE, thoát 0; ghi kết quả ra logs/maythat.txt",
   r3.returncode == 0 and "CB_STEP 1/1" in o3 and js == {"R58M10BBB": {"a": None, "ok": False, "n": 1, "m": "", "ram": None, "cpu": None}} and "CB_DONE 1 máy đang cắm: 0 sẵn sàng" in o3
   and "CHƯA CHO PHÉP" in o3 and os.path.isfile(os.path.join(home, "logs", "maythat.txt")), (r3.returncode, o3[-400:], r3.stderr[-200:]))
r4 = subprocess.run([py, os.path.join(ROOT, "windows", "maythat.py"), "--may", "a b;c"], capture_output=True, timeout=60, env=dict(env, PATH=os.environ["PATH"]))
ck("số máy có ký tự lạ → từ chối, không chạy adb", r4.returncode == 2 and "không hợp lệ" in r4.stdout.decode("utf-8", "replace"))

print("7. cpapi admin/real-check")
def pick(src, names, g):
    tree = ast.parse(src); keep = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
                                   or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=keep, type_ignores=[]), "cpapi.py", "exec"), g); return g
JOBS = {"j1": {"msg": "", "state": "running"}}
C = pick(CPA, {"real_check_args", "real_check_run", "relay_add_run", "TOOL_ENV"}, {"json": json, "os": os, "sys": sys, "re": re, "subprocess": subprocess, "HOME": home, "IS_WIN": False, "JOBS": JOBS})
ck("web gửi {} → CHỈ KIỂM (mặc định không đổi gì trên máy); {fix: true} mới chỉnh; fix không phải đúng true → vẫn chỉ kiểm; số máy lạ → từ chối",
   C["real_check_args"]({}) == ["--web", "--chi-kiem"] and C["real_check_args"]({"fix": True}) == ["--web"] and C["real_check_args"]({"fix": "true"}) == ["--web", "--chi-kiem"]
   and C["real_check_args"]({"fix": True, "serial": "R58M10AAA"}) == ["--web", "--may", "R58M10AAA"] and isinstance(C["real_check_args"]({"serial": "a;rm -rf"}), str)
   and isinstance(C["real_check_args"]({"serial": 5}), str) and C["real_check_args"](None) == ["--web", "--chi-kiem"])
class FakeP:
    def __init__(s, lines, rc): s.stdout = [l.encode("utf-8") + b"\n" for l in lines]; s.rc = rc
    def wait(s, timeout=None): return s.rc
P_ = {}
def popen_ok(args, **kw):
    P_["args"] = args; P_["kw"] = kw
    return FakeP(["CB_STEP 1/2 đã kiểm BOX0000", "CB_STEP 2/2 đã kiểm BOX0001", "📱 MÁY THẬT ĐANG CẮM", " ✓ BOX0000 …", "", "TÓM TẮT: 2 máy",
                  'CB_JSON {"BOX0000":{"a":"12","ok":true,"n":0}}', "CB_DONE 2 máy đang cắm: 2 sẵn sàng — Android 12: 2 máy"], 0)
msg = C["real_check_run"]("j1", ["--web"], popen_ok)
ck("real_check_run: chạy maythat.py với đúng tham số, môi trường UTF-8; tiến độ → msg + done/total; CB_JSON → data; bản in → out (không lẫn dòng CB_); xong trả lời tóm tắt",
   P_["args"][-2:] == [os.path.join(home, "maythat.py"), "--web"] and P_["kw"]["env"].get("PYTHONIOENCODING") == "utf-8" and P_["kw"]["env"].get("PYTHONUTF8") == "1"
   and (JOBS["j1"]["done"], JOBS["j1"]["total"]) == (2, 2) and JOBS["j1"]["data"] == {"BOX0000": {"a": "12", "ok": True, "n": 0}} and "CB_" not in JOBS["j1"]["out"]
   and "TÓM TẮT: 2 máy" in JOBS["j1"]["out"] and msg.startswith("2 máy đang cắm: 2 sẵn sàng"), (P_.get("args"), JOBS))
try: C["real_check_run"]("j1", ["--web"], lambda a, **k: FakeP(["CB_ERR Không tìm thấy adb trên máy chủ này"], 2)); em = ""
except RuntimeError as e: em = str(e)
ck("maythat báo lỗi → việc trên web báo đúng lời đó", em.startswith("Không tìm thấy adb"), em)
ck("đường admin/real-check: nằm trong khối chỉ-admin, cần file maythat.py, 1 lượt / máy chủ / lúc; trạng thái việc trả thêm 'data'; công cụ thay VPS cũng chạy với môi trường UTF-8",
   'if act == "real-check" and self.command == "POST":' in CPA and CPA.index('if parts and parts[0] == "admin":') < CPA.index('if act == "real-check"')
   and '"done", "total", "fails", "out", "data") if k in j' in CPA and "_REALJOB" in CPA and CPA.count("env=TOOL_ENV") == 2)

print("8. cài file mới + lớp bảo vệ + máy chủ")
spec2 = importlib.util.spec_from_file_location("sua_l", os.path.join(ROOT, "windows", "sua-tat-ca.py")); sua = importlib.util.module_from_spec(spec2)
with contextlib.redirect_stdout(io.StringIO()): spec2.loader.exec_module(sua)
ck("sua-tat-ca 03/12l tải maythat.py (file MỚI, cài kèm cpapi) + vpsrelay bản vá; dấu bản có thật trong file; lớp bảo vệ ở CẢ sua-tat-ca lẫn guard",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and ("windows/maythat.py", "maythat.py", 'MAYTHAT_VER = "03/12l"', None) in sua.FILES and ("windows/vpsrelay.py", "vpsrelay.py", 'VPSRELAY_VER = "03/12l"', None) in sua.FILES
   and 'MAYTHAT_VER = "03/12l"' in MT and 'VPSRELAY_VER = "03/12l"' in VPS and sua.NEW_WITH.get("maythat.py") == "cpapi.py"
   and sua.MUST["maythat.py"] == ("def check_all(", "def plan_of(", "def list_devs(") and all(m in MT for m in sua.MUST["maythat.py"])
   and '"windows/maythat.py": ("def check_all(", "def plan_of(", "def list_devs("),' in GRD)
ck("các file đổi trong bản này có số đời ≥ 2026120312 (máy chủ nhận, bản cũ tải đè bị từ chối)",
   sua.gen_of(MT.encode("utf-8")) >= 2026120312 and sua.gen_of(VPS.encode("utf-8")) >= 2026120312 and sua.gen_of(CPA.encode("utf-8")) >= 2026120312 and min(sua.gen_of(x.encode("utf-8")) for x in (CPD, SUA, rd("windows/phonectl.py"))) >= 2026120312)
ck("cloudphoned: lúc giao máy thật cũng đặt 'không thu hồi quyền gỡ lỗi USB sau 7 ngày' (Android 11+), các bước giao cũ còn nguyên",
   '("shell", "settings put global adb_allowed_connection_time 0")' in CPD and '("shell", "svc power stayon usb")' in CPD and '("shell", "wm dismiss-keyguard")' in CPD)
ck("maythat không tải / cài gì về máy chủ, không xoá gì trên điện thoại, chỉ ĐỌC bảng trên web",
   not re.search(r"\b(uninstall|pm clear|rm -rf|wipe|factory|reboot|install)\b", MT.split("def check_one")[1].split("def line_of")[0]) and "method=" not in MT and "urlretrieve" not in MT)

print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)

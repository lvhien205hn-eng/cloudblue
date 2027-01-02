# -*- coding: utf-8 -*-
"""06/12j — FPS THEO MÀN HÌNH MÁY, KHÔNG KHOÁ (chủ shop 06/12 19:42: "cho lên fps 60 và cũng có thể lên 120 nữa tùy máy, đừng khóa fps").
   Trước: máy thật màn 60 Hz nhưng khách chỉ nhận 30 khung/giây — đơn thuê máy thật ghi fps = 30 (SQL v88 đã đổi thành 60) và
   bluestream không phát vượt FPS ghi ở máy; web Safari / iPhone còn tự khoá 30.
   1. bluestream: real_hz_parse / real_hz — đọc tần số quét cao nhất của màn máy thật (dumpsys display), kẹp 30…120, nhớ 6 giờ
   2. bluestream _dims: máy thật → trần = màn máy (khách TỰ hạ < 60 trong hộp Màn hình thì giữ) · máy ảo vẫn theo FPS gói ·
      PRESETS Cân bằng / Nét trần 120 · mạng yếu vẫn tự hạ (AUTO_TIERS)
   3. web play.html web-3.37: đo màn khách (requestAnimationFrame) → xin 60 / 90 / 120 · Safari hết khoá 30 (giải mã không kịp → tự về 30)
   4. app Android: xin số khung theo màn điện thoại (Display modes) · app PC: theo màn PC (VREFRESH)
   5. Phát hành: sua-tat-ca VER 06/12j · cb-gen · MUST + guard có real_hz
"""
import ast, importlib.util, io, json, os, re, shutil, subprocess, sys, types
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")
BSS = rd("windows", "bluestream.py")
BSM = ast.parse(BSS)
def pick(names, g, src=BSS, mod=BSM):
    body = [n for n in mod.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=body, type_ignores=[]), "x.py", "exec"), g)
    return g
def method(cls, name):
    c = next(n for n in BSM.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(BSS, f)

# ========================================================================= 1
print("1. bluestream: đọc tần số màn hình máy thật")
T = [1000.0]
CALLS = []
OUT = {"v": ""}
def fake_adb(serial, *args, timeout=20):
    CALLS.append((serial, args))
    if OUT["v"] is None: raise RuntimeError("adb gone")
    return 0, OUT["v"], ""
LOGS = []
g1 = pick({"real_hz_parse", "real_hz", "REAL_HZ_MAX", "_REAL_HZ"},
          {"re": re, "time": types.SimpleNamespace(time=lambda: T[0]), "adb": fake_adb, "log": LOGS.append})
parse, real_hz = g1["real_hz_parse"], g1["real_hz"]
S10 = ("Display Devices: size=1\n  DisplayDeviceInfo{\"Built-in Screen\": uniqueId=\"local:0\", 1440 x 3040, modeId 1, defaultModeId 1, "
       "supportedModes [{id=1, width=1440, height=3040, fps=60.0}, {id=2, width=1080, height=2280, fps=60.0}], refreshRate 60.0\n"
       "    mDefaultRefreshRate=60\n")
P120 = ("supportedModes [{id=1, width=1080, height=2400, fps=60.000004, alternativeRefreshRates=[120.00001]}, "
        "{id=2, width=1080, height=2400, fps=120.00001, alternativeRefreshRates=[60.000004]}]\n  mActiveRefreshRate 60.0\n")
MUMU = "mode fps=15.000001 ...\n DisplayModeRecord{mMode={id=1, width=1080, height=1920, fps=60.000004}}\n"
ck("S10 (chỉ 60 Hz) → 60", parse(S10) == 60, parse(S10))
ck("màn 120 Hz (đang chạy 60) → 120 = cao NHẤT màn hỗ trợ", parse(P120) == 120, parse(P120))
ck("màn 90 Hz (\"refreshRate 90.0\") → 90", parse("x refreshRate 90.0 y") == 90 and parse("refreshRate: 90") == 90)
ck("MuMu (fps=15 + fps=60) → 60 (đo thật trên MuMu 06/12)", parse(MUMU) == 60, parse(MUMU))
ck("không có số / số vô lý (fps=5, fps=999) / None → 0", parse("") == 0 and parse(None) == 0 and parse("fps=5 fps=999 mDefaultRefreshRate=60") == 0)
OUT["v"] = S10; CALLS.clear(); T[0] = 1000.0
ck("real_hz: đo 1 lần bằng adb dumpsys display → 60 + ghi nhật ký", real_hz("R58") == 60 and len(CALLS) == 1
   and "dumpsys display" in " ".join(CALLS[0][1]) and any("màn hình máy thật 60 Hz" in x for x in LOGS), (CALLS, LOGS))
T[0] += 5 * 3600; OUT["v"] = P120
ck("nhớ 6 giờ: 5 giờ sau không hỏi adb lại", real_hz("R58") == 60 and len(CALLS) == 1, CALLS)
T[0] += 3600 + 1
ck("quá 6 giờ → đo lại (máy đổi màn / cập nhật) → 120", real_hz("R58") == 120 and len(CALLS) == 2, CALLS)
OUT["v"] = "fps=144.0"; T[0] += 7 * 3600
ck("màn 144 Hz → kẹp 120 (REAL_HZ_MAX)", real_hz("R58") == 120 and g1["REAL_HZ_MAX"] == 120)
OUT["v"] = "fps=24.0"; T[0] += 7 * 3600
ck("màn 24 Hz (lạ) → nâng 30", real_hz("R58") == 30)
OUT["v"] = None; CALLS.clear()
ck("adb lỗi → 0 (dùng FPS ghi ở máy như cũ) · máy khác không dính cache máy kia", real_hz("XYZ") == 0 and len(CALLS) == 1)
OUT["v"] = S10; T[0] += 300
ck("đo hỏng → 10 phút sau mới đo lại (không hỏi adb mỗi lần mở hình)", real_hz("XYZ") == 0 and len(CALLS) == 1, CALLS)
T[0] += 301
ck("… quá 10 phút → đo lại được 60", real_hz("XYZ") == 60 and len(CALLS) == 2, CALLS)
SV = method("Session", "_start_video_scrcpy")
ck("_start_video_scrcpy: chỉ máy thật mới đo (1 lần / phiên) · đo TRƯỚC _dims · chạy trong luồng nền (to_thread)",
   'if (self.phone or {}).get("real") and not int(getattr(self, "real_hz", 0) or 0):' in SV
   and SV.index("self.real_hz = real_hz(self.serial)") < SV.index("ow, oh, fps, kbps = self._dims()")
   and "await asyncio.to_thread(self._start_video" in BSS)

# ========================================================================= 2
print("2. bluestream _dims: số khung = nhỏ nhất của (mức · app xin · máy · mạng)")
g2 = pick({"PRESETS", "AUTO_TIERS"}, {})
PRE, TIERS = g2["PRESETS"], g2["AUTO_TIERS"]
ck("PRESETS: Cân bằng / Nét trần 120 · Tiết kiệm vẫn 30 · cỡ hình + kbps như cũ",
   PRE in ({"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 6000)}, {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000)},
           {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000), "uhd": (1920, 120, 12000)},
           {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000), "uhd": (1920, 120, 12000), "2k": (2560, 120, 12000)}), PRE)      # 12/12h: thêm Siêu nét · 12/12i: + Nét 2K
ck("AUTO_TIERS (mạng yếu tự hạ) giữ nguyên", TIERS == ((300, 480, 15), (450, 640, 20), (800, 854, 24), (1300, 1024, 30), (2000, 1280, 30)), TIERS)
g2.update({"A9_MAXH": 960, "RTC_AUTO_KBPS": 6000, "A9_HD_KBPS": 6000, "REAL_HD_MAXH": 1920})
exec(compile("class S:\n    " + method("Session", "_dims"), "dims.py", "exec"), g2)
def dims(phone, real_hz=0, fps_req=0, q="bal", cur_q="bal", kbps_cur=None, fps_over=1.0):
    o = g2["S"](); o.__dict__.update(dict(cur_q=cur_q, q=q, a9=False, maxh_req=0, fps_req=fps_req, phone=phone, kbps_req=0, rtc_on=False,
                                         kbps_cur=kbps_cur, fps_over=fps_over, src=types.SimpleNamespace(cw=1080, ch=2280)))
    if real_hz: o.real_hz = real_hz
    return o._dims()[2]
RP = lambda f: {"real": True, "fps": f}
ck("máy thật 60 Hz · đơn 60 (SQL v88) · app xin 120 → 60", dims(RP(60), 60, 120) == 60)
ck("máy thật 60 Hz · đơn CŨ ghi 30 nhưng đo màn được → vẫn 30 (khách đã chọn < 60 thì giữ)", dims(RP(30), 60, 60) == 30)
ck("máy thật 120 Hz · đơn 60 · app xin 120 · mạng khoẻ (Cân bằng 3000 kbps) → 120", dims(RP(60), 120, 120) == 120)
ck("máy thật 120 Hz · app trên màn 60 Hz xin 60 → 60 (không phí đường truyền)", dims(RP(60), 120, 60) == 60)
ck("máy thật 90 Hz · app 120 → 90", dims(RP(60), 90, 120) == 90)
ck("máy thật 120 Hz · khách tự hạ 45 trong hộp Màn hình → 45", dims(RP(45), 120, 120) == 45)
ck("máy thật chưa đo được màn (adb lỗi) → theo FPS ghi ở máy như cũ (60)", dims(RP(60), 0, 120) == 60)
ck("app PC cũ / Android không gửi fps (fps_req 0) · máy thật 120 Hz → trần mức 120", dims(RP(60), 120, 0) == 120)
ck("máy ảo gói 60 · app xin 120 → 60 (không vượt FPS gói)", dims({"fps": 60}, 0, 120) == 60)
ck("máy ảo gói 30 / 45 → 30 / 45 (không đổi)", dims({"fps": 30}, 0, 120) == 30 and dims({"fps": 45}, 0, 60) == 45)
ck("máy ảo có real_hz lạc (không phải máy thật) → vẫn theo gói", dims({"fps": 30}, 120, 120) == 30)
ck("mức Tiết kiệm → 30 (cả máy thật 120 Hz)", dims(RP(60), 120, 120, q="eco", cur_q="eco") == 30)
ck("Tự động · mạng yếu 1000 kbps → 30 · 600 kbps → 15–20 (4G yếu vẫn tự hạ cho mượt)",
   dims(RP(60), 120, 120, q="auto", kbps_cur=1000) == 30 and dims(RP(60), 120, 120, q="auto", kbps_cur=600) <= 20)
ck("Tự động · mạng khoẻ 3000 kbps → 120 · 1900 kbps → 30 (bậc 2000)",
   dims(RP(60), 120, 120, q="auto", kbps_cur=3000) == 120 and dims(RP(60), 120, 120, q="auto", kbps_cur=1900) == 30)
ck("_decl (khai số khung cho scrcpy máy ảo) KHÔNG áp cho máy thật (như cũ)",
   '(getattr(self, "phone", None) or {}).get("real"): return 0' in method("Session", "_decl"))
ck("máy chủ nhận fps của app ở HELLO + QUALITY (fps_req)",
   'self.fps_req = int(hello.get("fps") or 0)' in BSS and 'self.fps_req = int(j.get("fps") or self.fps_req or 0)' in BSS)

# ========================================================================= 3
print("3. web play.html web-3.37")
PH = rd("blueroblox-site", "play.html")
ck("VER web-3.37", re.search(r'^const VER = "web-3\.(\d+)";', PH, re.M) and int(re.search(r'^const VER = "web-3\.(\d+)";', PH, re.M).group(1)) >= 37)
ck("HELLO xin fps: fpsWant() · khôi phục phiên QUALITY: fps30/sw → 30, không thì fpsWant()",
   ("client: \"web\", ver: VER, q: PREVIEW ? \"eco\" : P.q, fps: fpsWant()," in PH
    or "client: \"web\", ver: VER, ...(PREVIEW ? { q: \"eco\" } : qWire(P.q)), fps: fpsWant()," in PH)      # 12/12h: Siêu nét điện thoại = {q:"hd", uhd:1}
   and "sendJSON(T.QUALITY, { q: P.q, fps: P.fps30 || P.sw ? 30 : fpsWant() });" in PH)
ck("Safari / iPhone HẾT khoá 30 (không còn IS_WEBKIT trong số khung xin) · decOver tự về 30 cho mọi trình duyệt",
   "IS_WEBKIT || P.fps30" not in PH and "P.fps30 && !IS_WEBKIT" not in PH
   and "if (P.ovl.length < 3 || P.fps30 || (P.wfps || 60) <= 30) return;" in PH and "if (P.fps30) o.fps = 30;" in PH)
ck("đo màn ngay lúc tải trang (trừ ô xem trước) · P.hz mặc định 60",
   "if (!PREVIEW) hzMeasure();" in PH and PH.index("function hzMeasure()") < PH.index("if (!PREVIEW) hzMeasure();")
   and PH.index("const P = {") < PH.index("if (!PREVIEW) hzMeasure();") and re.search(r"^\s+hz: 60,", PH, re.M))
def jsfn(name):
    i = PH.index("function " + name + "(")
    j = PH.index("\n}\n", i) + 2 if PH[i:PH.index("\n", i)].rstrip().endswith("{") else PH.index("\n", i)
    return PH[i:j]
NODE = shutil.which("node")
if NODE:
    js = ("let P = {hz: 60}, PREVIEW = false, TILE = false, T_FPS = 0, q = [];\n"
          "function requestAnimationFrame(cb) { q.push(cb); return q.length; }\n"
          + jsfn("hzOf") + "\n" + jsfn("hzMeasure") + "\n" + jsfn("fpsWant") + "\n"
          "function run(gap) { P = {hz: 60}; q = []; hzMeasure(); let t = 500, n = 0; while (q.length && n < 500) { const cb = q.shift(); t += gap(n); cb(t); n++; } return [P.hz, n]; }\n"
          "const o = {};\n"
          "o.r120 = run(() => 8.333); o.r60 = run(() => 16.667); o.r90 = run(() => 11.111); o.r144 = run(() => 6.944); o.r30 = run(() => 33.33);\n"
          "o.r120j = run(n => n % 5 === 0 ? 33.3 : 8.333);\n"
          "o.rbg = run(() => 1000);\n"
          "const w = (p, pv, tl, tf) => { P = p; PREVIEW = pv; TILE = tl; T_FPS = tf; return fpsWant(); };\n"
          "o.w = [w({hz: 120}, false, false, 0), w({hz: 60}, false, false, 0), w({hz: 90}, false, false, 0), w({hz: 240}, false, false, 0), w({hz: 0}, false, false, 0),\n"
          "       w({hz: 120, fps30: true}, false, false, 0), w({hz: 120, sw: true}, false, false, 0), w({hz: 120}, false, true, 24), w({hz: 120}, true, true, 24)];\n"
          "console.log(JSON.stringify(o));\n")
    r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=60)
    try: o = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception: o = {}
    ck("node: đo màn 120 / 60 / 90 / 144 Hz → 120 / 60 / 90 / 120 (đủ 40 nhịp rồi dừng)",
       o.get("r120") == [120, 40] and o.get("r60") == [60, 40] and o.get("r90") == [90, 40] and o.get("r144") == [120, 40], (o, r.stderr[-400:]))
    ck("node: màn 120 Hz mà trang đang tải giật 1/5 nhịp → vẫn 120 (lấy trung vị) · màn 30 Hz → 60 (sàn)",
       o.get("r120j") == [120, 40] and o.get("r30") == [60, 40], o)
    ck("node: tab chạy nền (1 nhịp / giây) → không đo được → giữ 60", o.get("rbg") == [60, 40], o)
    ck("node: fpsWant 120 / 60 / 90 / (240 → 120) / (0 → 60) · fps30 / giải mã phần mềm → 30 · ô nhỏ → T_FPS · xem trước → 10",
       o.get("w") == [120, 60, 90, 120, 60, 30, 30, 24, 10], o)
else:
    print("  – bỏ qua phần chạy JS (máy không có node)")

# ========================================================================= 4
print("4. app Android + app PC: xin số khung theo màn hình thiết bị")
SC = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")
CA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
ck("StreamClient.uiHz (mặc định 60) · sendLimit xin max(60, min(120, uiHz)) · ô nhỏ vẫn tileFps",
   "static volatile int uiHz = 60;" in SC and '.put("fps", tileFps > 0 ? tileFps : Math.max(60, Math.min(120, uiHz)))' in SC)
i = CA.index("protected void onCreate(Bundle b) {"); OC = CA[i:i + 900]
ck("ControlActivity.onCreate: đọc Display (getRefreshRate + getSupportedModes khi API ≥ 23) → 60 / 90 / 120 · lỗi → giữ 60",
   "dp.getRefreshRate();" in OC and "android.os.Build.VERSION.SDK_INT >= 23" in OC and "dp.getSupportedModes()" in OC
   and "StreamClient.uiHz = hz >= 105f ? 120 : hz >= 80f ? 90 : 60;" in OC and "catch (Throwable ignored)" in OC
   and OC.index("StreamClient.uiHz") < OC.index("Ui.init(this);"))
PCS = rd("pc-client", "bluepc.py"); PCM = ast.parse(PCS)
g4 = pick({"hz_bucket", "disp_hz", "_DISP_HZ"}, {"os": os}, PCS, PCM)
hb = g4["hz_bucket"]
ck("app PC hz_bucket: 0 / 59,94 / 60 / 75 / 90 / 120 / 144 / lỗi → 60 / 60 / 60 / 60 / 90 / 120 / 120 / 60",
   [hb(x) for x in (0, 59.94, 60, 75, 90, 120, 144, "x")] == [60, 60, 60, 60, 90, 120, 120, 60])
v = g4["disp_hz"]()
ck(f"app PC disp_hz() chạy được trên máy này ({v}) · nhớ 1 lần", v in (60, 90, 120) and g4["disp_hz"]() == v and len(g4["_DISP_HZ"]) == 1)
ck("cửa sổ điện thoại gửi fps = màn PC (xem PC từ xa: không gửi, vẫn fpsx) · HELLO có fps khi có số",
   "fps=None if self.pc else disp_hz()," in PCS and 'if self.fps: hello["fps"] = int(self.fps)' in rd("pc-client", "brstream.py"))

# ========================================================================= 5
print("5. Phát hành")
def load_mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); mm = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(mm)
    finally: sys.stdout = _o
    return mm
gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
sua = load_mod("sua_0612j", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612j", os.path.join(".github", "guard", "check.py"))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 06/12j · cb-gen ≥ 2026120609 · lịch sử 06/12j", sua.VER in ("06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120609 and "#        06/12j —" in SUA)
ck("bluestream cb-gen ≥ 2026120609 · dấu FILES (BS_SUB 06/12g) + MARK_RUN khớp",
   gen(BSS) >= 2026120609 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and 'log("' + sua.MARK_RUN["bluestream"] in BSS)
ck("MUST bluestream có real_hz (+ cbv_b_strike cũ) · sua-tat-ca và guard GIỐNG HỆT · mọi dấu có trong file",
   "def real_hz(" in sua.MUST["bluestream.py"] and "def cbv_b_strike(" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]) and all(x in BSS for x in sua.MUST["bluestream.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

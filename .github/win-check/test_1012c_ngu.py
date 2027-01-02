# -*- coding: utf-8 -*-
"""10/12c — 💤 TẮT NGỦ ĐÔNG + XOÁ MÁY KHÔNG AI DÙNG + 🖼 ẢNH NỀN MỌI MÁY (chủ shop 10/12 08:44–09:35):
   "tắt ngủ đông, máy không được ngủ" · "máy nào quá 7–10 ngày không dùng (không bấm chạm / không chuyển động) xoá vĩnh viễn cho đỡ đầy"
   · "máy đã mốc không dùng xoá luôn, không cần đánh thức" · "nền áp dụng all máy". Thử bằng đồ giả:
   1. phonectl idle --khong-ngu: không cho máy nào ngủ, không đánh thức máy đang ngủ, ghi mốc "use" (không lùi theo lúc Android bật)
   2. phonectl _idle_load(keep_use): file cũ quá 2 giờ vẫn giữ mốc "use"
   3. cloudphoned: ngu_on (mặc định TẮT) · idle_job truyền --khong-ngu · idle_purge xoá máy ĐANG CHẠY không ai dùng ≥ N ngày (chỉ khi lượt đo
      gần nhất chắc chắn đứng yên) · máy ngủ cũ vẫn xoá như trước · idle_since chỉ ghi khi ≥ 1 ngày
   4. ảnh nền: set_wallpaper(gentle) không bao giờ khởi động lại giao diện · cloudphoned 6 giờ / lần · máy thật đang thuê 1 lần
   5. phát hành 10/12c
   Chạy: python3 .github/win-check/test_1012c_ngu.py"""
import ast, contextlib, datetime as _dt, io, json, os, re, subprocess as _sp, sys, tempfile, time as _tm, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def quiet(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = f(*a, **k)
    return r, buf.getvalue()


CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
PCS = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GRD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()
CPM, PCM = ast.parse(CPD), ast.parse(PCS)


def pick(mod, names, g, src="x.py"):
    for node in mod.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), src, "exec"), g)
    return g


tmp = tempfile.mkdtemp(prefix="t1012c_")
T0 = _tm.time(); H = 3600.0; DAY = 86400.0

# ============================================================== 1. phonectl idle --khong-ngu
print("1. phonectl idle --khong-ngu: không cho ngủ · không đánh thức · mốc 'use'")
IDLE_F = os.path.join(tmp, "redroid", "idle.json")
SLEPT, WOKE = [], []
PH = [{"name": "cp_busy", "port": 1, "expires": "2099-01-01T00:00:00+00:00"},
      {"name": "cp_idle", "port": 2, "expires": "2099-01-01T00:00:00+00:00"},
      {"name": "cp_soft", "port": 3, "expires": "2099-01-01T00:00:00+00:00"},
      {"name": "cp_boot", "port": 4, "expires": "2099-01-01T00:00:00+00:00"},
      {"name": "cp_off", "port": 5, "expires": "2099-01-01T00:00:00+00:00"},                     # đang tắt / bật lại → không đo lượt này
      {"name": "cp_zz", "port": 6, "expires": "2099-01-01T00:00:00+00:00", "hold": True, "sleep": int(T0 - 3 * DAY)}]   # ngủ từ trước
KIND = {"cp_busy": ("busy", "đang mở com.roblox.client", 0.0, None), "cp_idle": ("idle", "màn hình chính · CPU 1%", 5 * DAY, 30 * DAY),
        "cp_soft": ("soft", "không đọc được màn trước", 5 * DAY, None), "cp_boot": ("idle", "màn hình chính · CPU 2%", 9 * DAY, 600.0)}
G = {"time": _tm, "json": json, "os": os, "IDLE_F": IDLE_F, "IDLE_GAP_S": 7200, "IDLE_MIN": 30.0, "IDLE_H": 18.0, "IDLE_CPU": 10.0,
     "IDLE_SKIP": set(), "IDLE_BATCH": 3, "load": lambda: {"phones": [dict(p) for p in PH]}, "vms_sure": lambda: {"x": 1},
     "is_running": lambda nm, p, v: nm in KIND, "parse_dt": lambda s: _dt.datetime.fromisoformat(s),
     "now": lambda: _dt.datetime.now(_dt.timezone.utc), "_viewers": lambda: (True, {}),
     "_idle_kind": lambda p, seen, t: KIND[p["name"]],
     "_sleep_one": lambda p, why="", **k: (SLEPT.append(p["name"]), (True, why))[1],
     "_wake_one": lambda p, boot=False: (WOKE.append(p["name"]), (True, "WAKE_OK"))[1],
     "_asleep": lambda p: bool(p and p.get("sleep") and p.get("hold")), "_dur": lambda s: f"{int(s)}s",
     "_cpu_pct": lambda dt=1.0: 5.0, "BOOT_CPU": 90.0}
pick(PCM, ("_idle_load", "_idle_save", "cmd_idle", "_ngu_off"), G, "phonectl.py")
os.makedirs(os.path.dirname(IDLE_F), exist_ok=True)
OLD = {"cp_idle": {"act": T0 - 20 * H, "since": T0 - 2 * H, "use": T0 - 6 * DAY},      # đã có mốc use 6 ngày trước
       "cp_soft": {"act": T0 - 3 * DAY},                                                 # bản cũ chưa có "use" → lấy act
       "cp_boot": {"act": T0 - 600, "use": T0 - 8 * DAY},                                # máy vừa bật lại: act lùi theo uptime, use KHÔNG lùi
       "cp_off": {"use": T0 - 4 * DAY, "act": T0 - 1 * DAY},
       "cp_gone": {"use": T0 - 9 * DAY}}                                                 # máy đã xoá khỏi máy chủ → bỏ
json.dump(OLD, open(IDLE_F, "w"))
A = types.SimpleNamespace(min=None, gio=None, dry=False, verbose=False, khong_ngu=True)
_, out = quiet(G["cmd_idle"], A)
NEW = json.load(open(IDLE_F))
ck("không cho máy nào ngủ (cp_idle đứng yên 6 ngày, không ai mở 5 ngày)", SLEPT == [], (SLEPT, out))
ck("09:35 'không cần đánh thức': máy đang ngủ sẵn (cp_zz) KHÔNG bị đánh thức", WOKE == [] and "cp_zz" not in NEW, (WOKE, NEW.get("cp_zz")))
ck("máy có việc → use = bây giờ, k = busy", abs(NEW["cp_busy"]["use"] - T0) < 120 and NEW["cp_busy"]["k"] == "busy", NEW.get("cp_busy"))
ck("máy đứng yên → giữ mốc use cũ (6 ngày trước), k = idle", abs(NEW["cp_idle"]["use"] - (T0 - 6 * DAY)) < 1 and NEW["cp_idle"]["k"] == "idle", NEW.get("cp_idle"))
ck("bản cũ chưa có use → lấy mốc act (3 ngày trước) · k = soft", abs(NEW["cp_soft"]["use"] - (T0 - 3 * DAY)) < 1 and NEW["cp_soft"]["k"] == "soft", NEW.get("cp_soft"))
ck("máy vừa bật lại (Android chạy 10 phút): act lùi theo lúc bật, use KHÔNG lùi (8 ngày trước) — máy chủ tự bật ≠ khách dùng",
   abs(NEW["cp_boot"]["use"] - (T0 - 8 * DAY)) < 1 and NEW["cp_boot"]["act"] >= T0 - 700, NEW.get("cp_boot"))
ck("máy lượt này không đo (đang tắt / bật lại) → giữ riêng mốc use · máy không còn trên máy chủ → bỏ",
   NEW.get("cp_off") == {"use": T0 - 4 * DAY} and "cp_gone" not in NEW, (NEW.get("cp_off"), "cp_gone" in NEW))
ck("ghi _ngu = 0 (web tắt ngủ) · in IDLE_OK báo NGỦ ĐÔNG TẮT + 1 máy ngủ từ trước để nguyên",
   NEW.get("_ngu") == 0 and "NGỦ ĐÔNG TẮT" in out and "1 máy ngủ từ trước để nguyên" in out, out[-300:])
ck("_ngu_off() đọc đúng (serverinfo báo idle_h = 0, sua-tat-ca in 'TẮT (10/12c — web tắt ngủ đông)')", G["_ngu_off"]() is True)

# bật ngủ (web idle_sleep = true) → hành vi cũ: máy đủ điều kiện được cho ngủ
SLEPT.clear(); json.dump({"cp_idle": {"act": T0 - 20 * H, "since": T0 - 2 * H, "use": T0 - 6 * DAY}}, open(IDLE_F, "w"))
A2 = types.SimpleNamespace(min=None, gio=None, dry=False, verbose=False, khong_ngu=False)
_, out2 = quiet(G["cmd_idle"], A2)
ck("không có --khong-ngu (web bật lại ngủ) → như cũ: máy rảnh đủ 18 giờ được cho ngủ", "cp_idle" in SLEPT and WOKE == [] and json.load(open(IDLE_F)).get("_ngu") == 1,
   (SLEPT, out2[-200:]))

# 2. _idle_load giữ mốc use khi file cũ
print("\n2. idle.json cũ quá 2 giờ (máy chủ tắt lâu) → vẫn giữ mốc 'use'")
json.dump({"cp_a": {"act": T0 - 50 * H, "since": T0 - 49 * H, "use": T0 - 5 * DAY}, "cp_b": {"act": T0 - 50 * H}, "_ngu": 0}, open(IDLE_F, "w"))
os.utime(IDLE_F, (T0 - 5 * H, T0 - 5 * H))
ck("keep_use=False (như cũ) → {} (tính lại từ đầu)", G["_idle_load"]() == {})
ck("keep_use=True → chỉ giữ mốc use", G["_idle_load"](keep_use=True) == {"cp_a": {"use": T0 - 5 * DAY}}, G["_idle_load"](keep_use=True))
ck("cmd_idle đọc bằng keep_use=True", "old = _idle_load(keep_use=True)" in PCS)
ck("parser: idle --khong-ngu", 'il.add_argument("--khong-ngu", action="store_true")' in PCS)

# ============================================================== 3. cloudphoned
print("\n3. cloudphoned: mặc định tắt ngủ · xoá máy đang chạy không ai dùng ≥ N ngày")
CALLS, NOTE = [], []
STATE = {"rows": [], "purge": True, "site": {}}


def fsb(method, path, body=None, extra=None):
    CALLS.append((method, path, body))
    if path.startswith("settings?"): return [{"data": STATE["site"]}]
    if path.startswith("cloud_phones?node=eq."): return STATE["rows"]
    if path == "rpc/cp_purge_idle": return STATE["purge"]
    if path == "rpc/cp_idle_sync": return len(body["p_rows"])
    return None


import urllib.error as _ue, urllib.parse
PJ = os.path.join(tmp, "redroid", "phones.json")
G7 = {"time": _tm, "datetime": _dt, "json": json, "os": os, "re": re, "urllib": __import__("urllib"), "sb": fsb, "notify": NOTE.append,
      "NODE_ID": "win54", "WIN": True, "IDLE_ON": True, "IDLE_H_CFG": 18.0, "PHONES_JSON": PJ, "CFG": {},
      "DOWN_F": os.path.join(tmp, "logs", "cpd_down.json"),
      "_clean": {"next": 0.0, "idle_next": 0.0, "site": {}, "site_t": 0.0, "down": [], "alive_t": 0.0, "said": {}},
      "_CLK": {"off": 0.0, "s": [], "fix_t": 0.0, "set_t": 0.0, "said": 0.0, "last": ""}}
G7["urllib"].error = _ue
pick(CPM, ("_site_data", "idle_purge_days", "_down_load", "_down_overlap", "idle_purge", "clock_off", "parse_dt", "ngu_on", "_idle_use", "IDLE_USE_F"),
     G7, "cloudphoned.py")
ck("IDLE_USE_F = redroid/idle.json cạnh phones.json (cùng file phonectl ghi)", G7["IDLE_USE_F"] == os.path.join(os.path.dirname(PJ), "idle.json"), G7["IDLE_USE_F"])
ck("ngu_on(): web chưa đặt → TẮT (chủ 10/12: máy không được ngủ)", G7["ngu_on"]() is False)
G7["_clean"]["site_t"] = 0.0; STATE["site"] = {"idle_sleep": True}
ck("web settings.data.idle_sleep = true → bật lại", G7["ngu_on"]() is True)
G7["CFG"]["IDLE_SLEEP"] = "0"
ck("cloudphone.conf IDLE_SLEEP=0 thắng web", G7["ngu_on"]() is False)
G7["CFG"].pop("IDLE_SLEEP"); G7["_clean"]["site_t"] = 0.0; STATE["site"] = {}

# idle_job truyền --khong-ngu
RUNS = []
class _R:
    def __init__(self, out, rc=0): self.stdout, self.stderr, self.returncode = out, "", rc
G8 = {"time": _tm, "subprocess": types.SimpleNamespace(run=lambda c, **k: (RUNS.append(c), _R("IDLE_OK 3 máy đang chạy · NGỦ ĐÔNG TẮT"))[1]),
      "PHONECTL": "phonectl.py", "_idle": {"th": None, "old": 0.0, "skip": 0.0}, "ngu_on": lambda: False}
pick(CPM, ("idle_job",), G8, "cloudphoned.py")
_, o8 = quiet(G8["idle_job"])
ck("idle_job: ngủ tắt → phonectl idle --khong-ngu", RUNS and RUNS[-1][-2:] == ["idle", "--khong-ngu"], RUNS)
G8["ngu_on"] = lambda: True; quiet(G8["idle_job"])
ck("idle_job: web bật ngủ → phonectl idle (như cũ)", RUNS[-1][-1] == "idle", RUNS[-1])
G8["ngu_on"] = lambda: False
G8["subprocess"] = types.SimpleNamespace(run=lambda c, **k: _R("usage: ... error: unrecognized arguments: --khong-ngu", 2))
_, o9 = quiet(G8["idle_job"])
ck("phonectl cũ chưa biết --khong-ngu → KHÔNG chạy lệnh cũ (sẽ cho máy ngủ), báo cần lệnh A", "chưa biết tắt ngủ đông" in o9, o9)

# idle_purge
now_t = _tm.time()
phones = [{"name": "cp_run9"}, {"name": "cp_run8soft"}, {"name": "cp_run5"}, {"name": "cp_busy"}, {"name": "cp_zz9", "sleep": int(now_t - 9 * DAY + 18 * H), "hold": True},
          {"name": "cp_expired", "hold": True}, {"name": "cp_run20h"}]
os.makedirs(os.path.dirname(PJ), exist_ok=True); json.dump({"phones": phones}, open(PJ, "w"))
IDL = {"cp_run9": {"use": now_t - 9 * DAY, "k": "idle"}, "cp_run8soft": {"use": now_t - 8 * DAY, "k": "soft"}, "cp_run5": {"use": now_t - 5 * DAY, "k": "idle"},
       "cp_busy": {"use": now_t, "k": "busy"}, "cp_expired": {"use": now_t - 30 * DAY, "k": "idle"}, "cp_run20h": {"use": now_t - 20 * H, "k": "idle"}, "_ngu": 0}
json.dump(IDL, open(G7["IDLE_USE_F"], "w"))
STATE["rows"] = [{"id": i, "name": "Máy " + i, "container": c, "status": "active", "idle_since": None}
                 for i, c in (("R9", "cp_run9"), ("S8", "cp_run8soft"), ("R5", "cp_run5"), ("B", "cp_busy"), ("Z9", "cp_zz9"), ("X", "cp_expired"), ("H", "cp_run20h"))]
CALLS.clear(); NOTE.clear(); G7["_clean"]["idle_next"] = 0.0
_, out = quiet(G7["idle_purge"])
pur = sorted(b["p_id"] for m, p, b in CALLS if p == "rpc/cp_purge_idle")
ck("xoá: máy ĐANG CHẠY ở màn hình chính 9 ngày không ai dùng (R9) + máy ngủ cũ 9 ngày (Z9) — 09:35 'đã mốc không dùng xoá luôn'", pur == ["R9", "Z9"], (pur, out))
ck("KHÔNG xoá: lượt đo gần nhất không chắc (soft, 8 ngày) · mới 5 ngày · đang dùng · máy tạm dừng (hết hạn / admin khoá — không phải ngủ)",
   not {"S8", "R5", "B", "X"} & set(pur), pur)
ck("báo admin: xoá vĩnh viễn, không hoàn tiền · dòng nhật ký ghi rõ 'màn hình chính không ai mở / chạm'",
   NOTE and "không hoàn tiền" in NOTE[0] and "màn hình chính không ai mở / chạm" in out, (NOTE, out[-400:]))
sync = next((b for m, p, b in CALLS if p == "rpc/cp_idle_sync"), {"p_rows": []}); ids = {x["id"]: x["idle_since"] for x in sync["p_rows"]}
ck("idle_since lên web (thẻ máy của khách báo trước 3 ngày): máy đang chạy ≥ 1 ngày được ghi (R5, S8) · dưới 1 ngày / đang dùng → không ghi",
   ids.get("R5") and ids.get("S8") and "H" not in ids and "B" not in ids, ids)
r5 = _dt.datetime.fromisoformat(ids["R5"]); fresh = _dt.datetime.now(_dt.timezone.utc)
ck("idle_since = lúc cuối được dùng (R5 ≈ 5 ngày trước)", abs((fresh - r5).total_seconds() - 5 * DAY) < 300, r5)
# máy chủ tắt 3 ngày giữa chừng → không tính
G7["_clean"].update(down=[[now_t - 6 * DAY, now_t - 3 * DAY]], idle_next=0.0); STATE["rows"] = [r for r in STATE["rows"] if r["id"] in ("R9",)]
CALLS.clear(); NOTE.clear(); quiet(G7["idle_purge"])
pur = [b["p_id"] for m, p, b in CALLS if p == "rpc/cp_purge_idle"]
ck("máy chủ TẮT 3 ngày trong khoảng đó → R9 chỉ tính 6 ngày → chưa xoá", pur == [], pur)
# idle.json cũ (phonectl không đo được) → không xoá máy đang chạy
G7["_clean"].update(down=[], idle_next=0.0); os.utime(G7["IDLE_USE_F"], (now_t - 2 * H, now_t - 2 * H))
CALLS.clear(); quiet(G7["idle_purge"])
ck("idle.json quá 30 phút chưa ghi (phonectl không đo) → không xoá máy đang chạy nào", not any(p == "rpc/cp_purge_idle" for m, p, b in CALLS), CALLS)
ck("_idle_use bỏ khoá _ngu + mục hỏng", G7["_idle_use"](G7["IDLE_USE_F"], now_t - 2 * H).get("_ngu") is None)

# ============================================================== 4. ảnh nền
print("\n4. ảnh nền mọi máy: không khởi động lại giao diện máy nào")
ADB = []
def fadb(*a, **k):
    cmd = " ".join(str(x) for x in a); ADB.append(cmd)
    if "getprop ro.build.version.sdk" in cmd: return types.SimpleNamespace(stdout=GW["sdk"], stderr="", returncode=0)
    if "su -c 'D=" in cmd: return types.SimpleNamespace(stdout="WP_OK" if GW["su"] else "", stderr="", returncode=0)
    return types.SimpleNamespace(stdout="", stderr="", returncode=0)
WPF = os.path.join(tmp, "wp.png"); open(WPF, "wb").write(b"png")
GW = {"sdk": "28", "su": True, "os": os, "time": types.SimpleNamespace(sleep=lambda s: None, time=_tm.time), "CONF": {}, "WP": WPF, "adb": fadb,
      "wp_ver": lambda: "v1", "android_ready": lambda port, t: True, "_wp_by_app": lambda *a: None, "_ss_pid": lambda port: 1, "EMU": "mumu", "_fw_wait": lambda *a, **k: True, "booted": lambda p: True, "_boot_wait_ui": lambda *a, **k: True}
pick(PCM, ("set_wallpaper",), GW, "phonectl.py")
r, o = quiet(GW["set_wallpaper"], "cp_a", 5555, gentle=True)
ck("Android 9 chưa có ảnh (gentle) → chỉ chép sẵn, KHÔNG 'stop; start' giao diện", r is True and not any("stop; sleep 2; start" in c for c in ADB), ADB[-3:])
ADB.clear(); GW["su"] = False
r, o = quiet(GW["set_wallpaper"], "cp_a", 5555, gentle=True)
ck("su lỗi (gentle) → bỏ qua, không khởi động lại, không cài app lại", r is False and not any("stop; sleep 2; start" in c for c in ADB), ADB)
ADB.clear(); GW["su"] = True
r, o = quiet(GW["set_wallpaper"], "cp_a", 5555)
ck("không gentle (lúc máy BẬT như cũ) → vẫn khởi động lại giao diện để hiện ngay", any("stop; sleep 2; start" in c for c in ADB), ADB)
ck("phonectl wallpaper --nhe · bỏ máy tạm dừng · in WP_ALL", 'wp.add_argument("--nhe", action="store_true")' in PCS
   and "set_wallpaper(p[\"name\"], p[\"port\"], force=a.force, gentle=a.nhe)" in PCS and 'print(f"WP_ALL {n} máy vừa đặt ảnh nền" if a.nhe else "Xong.")' in PCS)

PC = []
GP = {"time": _tm, "re": re, "WP_ALL_S": 21600.0, "_wpall": {"t": _tm.time() - 21600 - 1},
      "phonectl": lambda a, timeout=None: (PC.append((a, timeout)), types.SimpleNamespace(stdout="WP_ALL 4 máy vừa đặt ảnh nền", stderr=""))[1]}
pick(CPM, ("_bg_wp_all",), GP, "cloudphoned.py")
_, o = quiet(GP["_bg_wp_all"])
ck("cloudphoned tới lượt → phonectl wallpaper --all --nhe (giờ tối đa 1 giờ) · in số máy", PC == [(["wallpaper", "--all", "--nhe"], 3600)] and "4 máy" in o, (PC, o))
PC.clear(); quiet(GP["_bg_wp_all"])
ck("gọi lại ngay → chưa tới lượt (6 giờ / lần)", PC == [], PC)
ck("lần đầu ~10 phút sau khi bật · vòng chính ~5 phút xem lượt (bg_job wpall) · WP_ALL_S=0 tắt",
   '_wpall = {"t": time.time() - WP_ALL_S + 600}' in CPD and 'bg_job("wpall", _bg_wp_all)' in CPD and 'if WP_ALL_S <= 0 or' in CPD)

BG = os.path.join(tmp, "logs", "anh-nen-may-thue.json")
CFGC = []
class DV:
    def lock_home(self): return True
    def launcher_cfg(self): CFGC.append(1)
GR = {"time": _tm, "json": json, "os": os, "REAL_BG_S": 21600.0, "REAL_BG_ONCE_F": BG, "_rl": {}, "real_devobj": lambda sr: DV()}
pick(CPM, ("real_bg_due", "_real_bg_once_load", "real_bg_once_due", "real_bg_once_mark", "_real_home_lock"), GR, "cloudphoned.py")
quiet(GR["_real_home_lock"], "S10A", False, rented=True)
ck("máy thật ĐANG THUÊ lần đầu → đặt ảnh nền CloudBlue + ghi sổ", CFGC == [1] and "S10A" in json.load(open(BG)), CFGC)
GR["_rl"] = {}; quiet(GR["_real_home_lock"], "S10A", False, rented=True)
ck("lần sau (cả khi dịch vụ bật lại — đọc sổ) → không đặt lại (khách tự đổi thì giữ)", CFGC == [1], CFGC)
quiet(GR["_real_home_lock"], "S9B", True)
ck("máy trong kho → như cũ (6 giờ / lần)", CFGC == [1, 1], CFGC)
ck("vòng máy thật truyền rented=not bg", '_real_home_lock(sr, bg, rented=not bg)' in CPD)

# ============================================================== 4b. khởi động lại máy chủ khi giả lập treo (win5 10/12)
print("\n4b. rebootserver: giả lập treo vẫn khởi động lại được")
import threading as _th
RB = {"hold": 0, "soft": 0, "shut": []}
HANG = _th.Event()
def _rh_hang(): RB["hold"] += 1; HANG.wait(30); return [], 0
def _rh_ok(): RB["hold"] += 1; return ["cp_a", "cp_b"], 2
def _soft_ok(wait=90, quiet=False): RB["soft"] += 1; return 2, 0
class _R:
    returncode = 0; stdout = ""; stderr = ""
def _run(cmd, t=None): RB["shut"].append(cmd); return _R()
GB = {"os": types.SimpleNamespace(name="nt"), "sys": sys, "time": _tm, "run": _run, "_autologon": lambda: True,
      "_reboot_release": lambda force=False: None, "_soft_off_all": _soft_ok, "_reboot_hold": _rh_hang}
pick(PCM, {"_prep_off", "cmd_rebootserver", "_shutdown_server"}, GB, "phonectl.py")
A = types.SimpleNamespace(wait=120, delay=15, anyway=False)
t0 = _tm.time(); r, out = quiet(GB["_prep_off"], A, budget=0.5)
ck("giả lập treo → _prep_off bỏ qua sau hạn giờ (không kẹt)", r == (-1, -1) and _tm.time() - t0 < 5 and "treo" in out, (r, out))
GB["_prep_off"] = (lambda f: (lambda a, budget=None: f(a, budget=0.5)))(GB["_prep_off"])
RB["shut"].clear(); _, out = quiet(GB["cmd_rebootserver"], A)
ck("giả lập treo → vẫn chạy shutdown /r /f + REBOOT_OK", RB["shut"] and RB["shut"][0][:3] == ["shutdown", "/r", "/f"] and "REBOOT_OK" in out
   and "còn -1" not in out, (RB["shut"], out))
RB["shut"].clear(); _, out = quiet(GB["_shutdown_server"], A)
ck("tắt hẳn máy chủ cũng không kẹt (shutdown /s)", RB["shut"] and RB["shut"][0][:3] == ["shutdown", "/s", "/f"] and "SHUTDOWN_OK" in out, (RB["shut"], out))
HANG.set()
GB["_reboot_hold"] = _rh_ok; RB["shut"].clear()
pick(PCM, {"_prep_off"}, GB, "phonectl.py")
r, out = quiet(GB["_prep_off"], A)
ck("giả lập bình thường → giữ + tắt êm như cũ", r == (2, 0) and RB["soft"] >= 1 and "1/3 Tắt êm 2 máy" in out, (r, out))
_, out = quiet(GB["cmd_rebootserver"], A)
ck("bình thường → '✓ đã tắt hết' + REBOOT_OK 2 máy", "✓ đã tắt hết" in out and "REBOOT_OK" in out and "· 2 máy khách" in out, out)
def _rh_err(): raise RuntimeError("đợi khoá quá lâu")
GB["_reboot_hold"] = _rh_err; RB["shut"].clear()
_, out = quiet(GB["cmd_rebootserver"], A)
ck("_reboot_hold lỗi (khoá memuc) → vẫn khởi động lại", RB["shut"] and "REBOOT_OK" in out and "bước tắt êm lỗi" in out, out)
ck("không còn f-string lồng nháy kép (Python < 3.12 trên máy chủ cũ)", "or 'các'}" in PCS and 'or "các"}' not in PCS)

# ============================================================== 5. phát hành
print("\n5. phát hành 10/12c")
def gen(s):
    m = re.search(r"cb-gen:\s*(\d+)", s); return int(m.group(1)) if m else 0
ck("cloudphoned CPD_VER 10/12c · cb-gen ≥ 2026121003 · dòng khởi động", 'CPD_VER = "10/12z"' in CPD and gen(CPD) >= 2026121003 and 'print(f"cloudphoned bản 10/12z chạy' in CPD)
ck("phonectl PCTL_SUB 10/12c · cb-gen ≥ 2026121003", re.search(r'^PCTL_SUB = "10/12[efj]"', PCS, re.M) and gen(PCS) >= 2026121003)
ck("sua-tat-ca VER 10/12c · cb-gen ≥ 2026121003 · lịch sử", re.search(r'^VER = "(10/12[c-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA, re.M) and gen(SUA) >= 2026121003 and "#        10/12c — 💤 TẮT NGỦ ĐÔNG" in SUA)
ck("sua-tat-ca FILES + MARK_RUN khớp dấu bản thật", '("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned")' in SUA
   and '''("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)''' in SUA and 'MARK_RUN = {"cloudphoned": "cloudphoned bản 10/12z"' in SUA)
ck("MUST (sua-tat-ca + guard): _idle_use + _bg_wp_all + _ngu_off",
   SUA.count('"def _bg_quyen(", "def _idle_use(", "def _bg_wp_all(")') == 1 and GRD.count('"def _bg_quyen(", "def _idle_use(", "def _bg_wp_all(")') == 1
   and SUA.count('"def dup_due(", "def _ngu_off("') == 1 and GRD.count('"def dup_due(", "def _ngu_off("') == 1)
ck("không lộ khoá bí mật trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", CPD + PCS))

print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)

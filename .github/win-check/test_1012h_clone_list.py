# -*- coding: utf-8 -*-
"""10/12h — khách (máy bd7fdbc1…, MuMu Android 12) bấm Clone 1 bản → job "✅ Đã có 1 bản clone!" → web mở lại Clone tab ngay
   → GET /apps trả [] → "Chưa có app nào", không có nút ▶ Mở. Vài phút sau đọc lại thì bình thường (7 app, counts {game: 1}).
   Nguyên nhân: ngay sau `am start-user <hồ sơ clone>`, `pm list packages -3` / `pm list users` qua adb trả RỖNG / lỗi thoáng qua.
   Thử bằng shell giả (không cần máy Android):
   1. pm_pkgs3 / apps_get: lần 1 rỗng, lần 2 có → đủ danh sách · 3 lần "error: closed" → 503 "Máy đang bận" · rỗng sạch → {"apps": []}
   2. pm_clone_users / clone_counts: `pm list users` lần đầu rỗng → đọc lại, đếm đúng · không đọc được → 503
   3. clone_wait_ready (job clone): chờ tới khi có dòng package: + "Users:" (tối đa 10 lần × 1 s)
   4. nguồn: handler dùng các hàm mới · open/remove không đổi · phát hành 10/12h
   Chạy: python3 .github/win-check/test_1012h_clone_list.py"""
import importlib.util, os, re, sys, tempfile, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


home = tempfile.mkdtemp(prefix="cb_1012h_")
open(os.path.join(home, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
os.environ["HOME"] = home; os.environ["CB_HOME"] = home; os.environ["USERPROFILE"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
cp = load("cpapi_1012h", "cpapi.py")
SRC = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()

# ---- đồ giả: shell trả lần lượt theo kịch bản từng lệnh; time.sleep không ngủ thật (ghi lại số giây)
SLEEPS = []
time.sleep = lambda s: SLEEPS.append(s)
CALLS = []


def fake(script):
    """script: {lệnh: [đầu ra lần 1, lần 2, …]} — hết danh sách thì lặp lại đầu ra cuối."""
    pos = {}
    def sh(port, cmd, timeout=60):
        CALLS.append(cmd)
        outs = script.get(cmd)
        if outs is None: raise AssertionError("lệnh lạ: " + cmd)
        i = pos.get(cmd, 0); pos[cmd] = i + 1
        return types.SimpleNamespace(stdout=outs[min(i, len(outs) - 1)].encode(), stderr=b"")
    cp.shell = sh
    CALLS.clear(); SLEEPS.clear()


PK = "pm list packages -3"
PKGS = "package:vn.nghichthientienlo.app\npackage:com.roblox.client\npackage:" + cp.BR_PKG + "\npackage:com.android.chrome\n"
USERS = ("Users:\n\tUserInfo{0:Owner:c13} running\n\tUserInfo{10:CloneTab:1030} running\n")
BUSY = "Máy đang bận"

# ============================================================== 1. /apps
print("1. /apps — đọc lại khi Android bận")
fake({PK: ["", PKGS]})
code, j = cp.apps_get("p1")
ck("lần 1 rỗng, lần 2 có → 200, đủ 3 app (bỏ BR_PKG), xếp thứ tự",
   code == 200 and j == {"apps": ["com.android.chrome", "com.roblox.client", "vn.nghichthientienlo.app"]}, (code, j))
ck("… đọc đúng 2 lần, nghỉ 2 s giữa", CALLS == [PK, PK] and SLEEPS == [2], (CALLS, SLEEPS))

fake({PK: ["error: closed"]})
code, j = cp.apps_get("p1")
ck("3 lần 'error: closed' → 503 có chữ 'Máy đang bận'", code == 503 and BUSY in j.get("error", ""), (code, j))
ck("… đọc đúng 3 lần (nghỉ 2 s × 2)", CALLS == [PK] * 3 and SLEEPS == [2, 2], (CALLS, SLEEPS))
for bad in ("error: device offline", "Exception occurred while executing 'list':\njava.lang.NullPointerException",
            "Failure calling service package: Broken pipe (32)"):
    fake({PK: [bad]})
    code, j = cp.apps_get("p1")
    ck(f"{bad[:40]!r} ×3 → 503", code == 503 and j.get("error") == cp.PM_BUSY, (code, j))

fake({PK: ["", "  \n", ""]})
code, j = cp.apps_get("p1")
ck("rỗng sạch 3 lần → 200 {'apps': []} (máy thật chưa cài app nào)", code == 200 and j == {"apps": []} and len(CALLS) == 3, (code, j, CALLS))

fake({PK: ["package:" + cp.BR_PKG + "\n"]})
code, j = cp.apps_get("p1")
ck("chỉ có BR_PKG → 200 {'apps': []}, đọc 1 lần (có dòng package: là đủ)", code == 200 and j == {"apps": []} and len(CALLS) == 1, (code, j, CALLS))

fake({PK: ["error: closed", "error: closed", PKGS]})
code, j = cp.apps_get("p1")
ck("2 lần lỗi, lần 3 có → 200 đủ danh sách", code == 200 and len(j.get("apps", [])) == 3, (code, j))

fake({"pm list packages -3 --user 10": ["", PKGS]})
pk, raw = cp.pm_pkgs3("p1", "10", tries=2)
ck("pm_pkgs3 có user → 'pm list packages -3 --user 10', lần 2 có", len(pk) == 4 and CALLS == ["pm list packages -3 --user 10"] * 2, (pk, CALLS))
try: cp.pm_pkgs3("p1", "10; reboot"); inj = False
except ValueError: inj = True
ck("user không phải số → ValueError (không chèn lệnh vào shell)", inj)

# ============================================================== 2. /clone GET
print("2. /clone GET — pm list users / packages theo hồ sơ")
P10 = "pm list packages -3 --user 10"
fake({"pm list users": ["", USERS], P10: ["package:vn.nghichthientienlo.app\npackage:" + cp.BR_PKG + "\n"]})
code, j = cp.clone_counts("p1")
ck("pm list users lần 1 rỗng → đọc lại, đếm đúng {game: 1}",
   code == 200 and j["counts"] == {"vn.nghichthientienlo.app": 1} and j["cloned"] == ["vn.nghichthientienlo.app"] and j["profile"] == "10", (code, j))
ck("… pm list users đọc 2 lần", CALLS.count("pm list users") == 2, CALLS)

fake({"pm list users": ["Users:\n\tUserInfo{0:Owner:c13} running\n\tUserInfo{10:CloneTab:1030} running\n\tUserInfo{11:CloneTab2:1030}\n"],
      P10: ["", "package:com.roblox.client\n"], "pm list packages -3 --user 11": ["package:com.roblox.client\n"]})
code, j = cp.clone_counts("p1")
ck("2 hồ sơ, hồ sơ 10 lần đầu rỗng (đang khởi động) → vẫn đếm roblox = 2", code == 200 and j["counts"] == {"com.roblox.client": 2}, (code, j))
ck("… hồ sơ đọc lại tối đa 2 lần", CALLS.count(P10) == 2, CALLS)

fake({"pm list users": ["error: closed"]})
code, j = cp.clone_counts("p1")
ck("pm list users 3 lần không có 'Users:' → 503 'Máy đang bận'", code == 503 and BUSY in j["error"] and CALLS.count("pm list users") == 3, (code, j, CALLS))

fake({"pm list users": ["Users:\n\tUserInfo{0:Owner:c13} running\n"]})
code, j = cp.clone_counts("p1")
ck("máy chưa có hồ sơ CloneTab → 200 counts {} profile None (không đọc packages)",
   code == 200 and j == {"profile": None, "cloned": [], "counts": {}} and CALLS == ["pm list users"], (code, j, CALLS))

fake({"pm list users": [USERS], P10: ["error: device offline"]})
code, j = cp.clone_counts("p1")
ck("có hồ sơ nhưng pm list packages lỗi 2 lần, chưa đếm được gì → 503 (không báo nhầm 'chưa clone')", code == 503 and BUSY in j["error"], (code, j))

fake({"pm list users": [USERS], P10: [""]})
code, j = cp.clone_counts("p1")
ck("hồ sơ rỗng sạch (chưa cài app) → 200 counts {}", code == 200 and j["counts"] == {} and j["profile"] == "10", (code, j))

# ============================================================== 3. job clone chờ sẵn sàng
print("3. clone_wait_ready — job clone chờ danh sách có package")
W = "pm list packages -3 2>&1; pm list users 2>&1"
fake({W: ["", "error: closed", "package:com.roblox.client\n", "package:com.roblox.client\n" + USERS]})
ck("chờ tới lần 4 (có package: + Users:) → True, nghỉ 1 s × 3", cp.clone_wait_ready("p1") is True and len(CALLS) == 4 and SLEEPS == [1, 1, 1], (CALLS, SLEEPS))
fake({W: ["error: closed"]})
ck("không bao giờ sẵn sàng → False sau đúng 10 lần (≈ 9 s)", cp.clone_wait_ready("p1") is False and len(CALLS) == 10 and sum(SLEEPS) == 9, (len(CALLS), SLEEPS))
fake({W: ["package:a.b\n" + USERS]})
ck("sẵn sàng ngay → True, không nghỉ", cp.clone_wait_ready("p1") is True and len(CALLS) == 1 and SLEEPS == [], (CALLS, SLEEPS))

# ============================================================== 4. nguồn cpapi.py
print("4. nguồn cpapi.py")
i0 = SRC.find('if act == "clone":'); i1 = SRC.find('if act == "home":', i0)
CL = SRC[i0:i1] if 0 < i0 < i1 else ""
ck("tìm thấy nhánh clone", len(CL) > 500, (i0, i1))
g0 = CL.find('if self.command == "GET":'); g1 = CL.find("b = self.jbody()", g0)
GET = CL[g0:g1]
ck("GET dùng clone_counts, 503 trả thẳng, max = clone_cap (10/12p), icon MEmu giữ",
   "code, j = clone_counts(port)" in GET and "if code != 200: return self.send_json(code, j)" in GET
   and "dict(j, max=clone_cap(port)" in GET and "clone_icons" in GET)
w0 = CL.find("def work(j):"); WORK = CL[w0:]
iw = WORK.find("clone_wait_ready(port)"); ir = WORK.find("✅ Đã có")
ck("job clone gọi clone_wait_ready TRƯỚC mọi câu '✅ Đã có …'", 0 < iw < ir, (iw, ir))
ck("nhánh open / remove không đổi (vẫn dùng LU + pm list packages --user)",
   'for l in out(shell(port, LU, 20)).splitlines():' in CL and 'f"pm list packages --user {u} {q}"' in CL
   and 'f"pm uninstall --user {l.split()[1]} {shlex.quote(pkg)}"' in CL)
a0 = SRC.find('if act == "apps":')
ck("/apps → self.send_json(*apps_get(port))", "return self.send_json(*apps_get(port))" in SRC[a0:a0 + 300])
ck("không còn đọc /apps 1 lần kiểu cũ", 'r = shell(port, "pm list packages -3", 30)' not in SRC)
ck("các hàm 10/12h ở cấp module", all(re.search(rf"^def {f}\(", SRC, re.M) for f in ("pm_pkgs3", "pm_clone_users", "apps_get", "clone_counts", "clone_wait_ready")))
ck("PM_BUSY đúng câu", cp.PM_BUSY == "Máy đang bận (vừa tạo bản clone hoặc đang khởi động) — đợi vài giây rồi mở lại.")

# ============================================================== 5. phát hành 10/12h
print("5. phát hành 10/12h")
gen = lambda s: int(re.match(r"# cb-gen: (\d+)", s.splitlines()[1]).group(1))
ck('CPAPI_VER = "10/12j" + chú thích', cp.CPAPI_VER == "10/12j" and "\n# 10/12h: " in SRC, cp.CPAPI_VER)
ck("dòng khởi động 'cpapi bản 10/12j chạy ở'", "cpapi bản 10/12j chạy ở" in SRC and "cpapi bản 10/12f chạy ở" not in SRC)
ck("cpapi cb-gen ≥ 2026121008", gen(SRC) >= 2026121008, SRC.splitlines()[1][:40])
ck("sua-tat-ca VER 10/12h · cb-gen ≥ 2026121008 · lịch sử 10/12h ngay trên 10/12g",
   re.search(r'^VER = "(10/12[hij]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and gen(SUA) >= 2026121008
   and "#        10/12h — Clone tab: vừa clone xong không còn báo 'Chưa có app nào' (cpapi 10/12h đọc lại khi Android đang bận)\n#        10/12g — " in SUA)
ck("sua-tat-ca FILES + MARK_RUN ghim 'cpapi bản 10/12j'",
   '("cpapi.py", "cpapi.py", "cpapi bản 10/12j", "cpapi")' in SUA and '"cpapi": "cpapi bản 10/12j"' in SUA)
ck("MUST cpapi còn đủ", all(SRC.count(m) == 1 for m in ("def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(")))
ck("không lộ khoá bí mật trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", SRC[SRC.find("# 10/12h ·"):SRC.find("def clone_wait_ready(") + 900]))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""10/12j — Clone tab máy ít RAM + CloudBlue Home 2 chỉ cho máy mới + Chrome MuMu + máy thật mới nhận Home mới nhất.
   Gốc lỗi (khách MuMu A12 4GB): game 3D chạy ở người dùng chính + bấm ▶ Mở bản clone → Android hết RAM, giết cả bộ phát hình → mất hình.
   Kiểm (không cần máy Android / mạng):
   1. cpapi.clone_mem_plan · top_is · home2_on · clone_app_name (hàm thuần)
   2. cpapi nhánh mở bản clone: 409 need_close / close_main / am kill-all / chờ đứng trước / câu "đang tải" · job clone: câu ⚠ RAM + Home 2
   3. phonectl lch_gen / lch_may_upgrade / lch_srv_ver + điều kiện cài trong set_launcher
   4. BROWSERS có com.android.chromium (cả 2 phonectl) · TUNE bật hồ sơ clone chỉ khi ≥ 5.5 GB (chạy thật trong sh nếu có)
   5. máy thật: cloudphoned lch_pick / lch_fetch + realphone launcher_pick / launcher_fetch (json khớp sha → dùng; lệch → giữ file cũ)
   6. phát hành 10/12j
   Chạy: python .github/win-check/test_1012j_home2_clone.py"""
import ast, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, time, types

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


def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def pick(src, names, g):
    """Chạy riêng các hàm / biến cấp module có tên trong `names` (theo thứ tự trong file)."""
    for node in ast.parse(src).body:
        nm = getattr(node, "name", None)
        if isinstance(node, ast.Assign): nm = next((getattr(t, "id", None) for t in node.targets if getattr(t, "id", None) in names), None)
        if nm in names: exec(compile(ast.Module(body=[node], type_ignores=[]), "x.py", "exec"), g)
    return g


home = tempfile.mkdtemp(prefix="cb_1012j_")
open(os.path.join(home, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
os.environ["HOME"] = home; os.environ["CB_HOME"] = home; os.environ["USERPROFILE"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
cp = load("cpapi_1012j", "cpapi.py")
SRC = rd("cpapi.py"); PCS = rd("windows", "phonectl.py"); PCL = rd("phonectl.py"); SUA = rd("windows", "sua-tat-ca.py")
CPD = rd("cloudphoned.py"); RPS = rd("windows", "realphone.py"); CMT = rd("windows", "cai-may-that.pyw"); GRD = rd(".github", "guard", "check.py")

MI4 = "MemTotal:        4028340 kB\nMemFree:          120000 kB\nMemAvailable:     921600 kB\nCached:           500000 kB\n"
MI8 = "MemTotal:        8156340 kB\nMemFree:          120000 kB\nMemAvailable:     921600 kB\n"

# ============================================================== 1. hàm thuần cpapi
print("1. cpapi — hàm thuần")
need, av, tg = cp.clone_mem_plan(MI4, True)
ck("4 GB + game chạy + trống 900 MB → need_close", need is True and av == 900 and 3.5 < tg < 4.0, (need, av, tg))
ck("8 GB + game chạy + trống 900 MB → không", cp.clone_mem_plan(MI8, True)[0] is False, cp.clone_mem_plan(MI8, True))
ck("4 GB mà bản chính KHÔNG chạy → không", cp.clone_mem_plan(MI4, False)[0] is False)
ck("4 GB + game chạy + trống 2000 MB → không", cp.clone_mem_plan(MI4.replace("921600", "2048000"), True)[0] is False)
ck("không đọc được meminfo → (False, 0, 0.0)", cp.clone_mem_plan("", True) == (False, 0, 0.0) and cp.clone_mem_plan(None, True) == (False, 0, 0.0))
ck("máy cũ không có MemAvailable → MemFree + Cached", cp.clone_mem_plan("MemTotal: 4028340 kB\nMemFree: 300000 kB\nCached: 400000 kB\n", True)[1] == 683)
T10 = "  topResumedActivity=ActivityRecord{9c1d u10 com.roblox.client/.startup.ActivitySplash t35}\n"
ck("top_is đúng user + gói → True", cp.top_is(T10, 10, "com.roblox.client") and cp.top_is(T10, "10", "com.roblox.client"))
ck("top_is sai user (u0 / u1) → False", not cp.top_is(T10, 0, "com.roblox.client") and not cp.top_is(T10, 1, "com.roblox.client"))
ck("top_is sai gói → False (kể cả gói có tiền tố giống)", not cp.top_is(T10, 10, "com.roblox") and not cp.top_is(T10, 10, "com.roblox.clientx"))
ck("top_is mResumedActivity (Android 9) + rỗng", cp.top_is("mResumedActivity: ActivityRecord{1 u11 a.b/.M t2}", 11, "a.b") and not cp.top_is("", 10, "a.b"))
ck("home2_on: .cb_home_v 2.x / versionName=2.x → True; 1.x / sha → False",
   cp.home2_on("2.31\n") and cp.home2_on("2ace402389bf\n    versionName=2.40") and not cp.home2_on("1.26\n2ace402389bf\n    versionName=1.26") and not cp.home2_on(""))
ck("clone_app_name: Roblox / phần cuối gói", cp.clone_app_name("com.roblox.client") == "Roblox" and cp.clone_app_name("vn.nghichthientienlo.app") == "Nghichthientienlo")

# ============================================================== 2. nguồn cpapi
print("2. cpapi — nhánh mở / tạo bản clone")
i0 = SRC.find('if act == "clone":'); i1 = SRC.find('if act == "home":', i0)
CL = SRC[i0:i1]
o0 = CL.find('if b.get("open"):'); o1 = CL.find("memu_cap = None", o0)
OPEN = CL[o0:o1]
ck("tìm thấy nhánh open", len(OPEN) > 800, (o0, o1))
ck("chỉ máy ảo không MEmu, không máy thật mới đọc RAM", 'if not is_memu(port) and not p.get("real_device") and not isinstance(port, RealSerial):' in OPEN)
ck("đọc /proc/meminfo + bản chính ở user 0 (ps -A -o USER,NAME)", "/proc/meminfo" in OPEN and "ps -A -o USER,NAME" in OPEN and "^u0_" in OPEN and "clone_mem_plan(mo, main_on)" in OPEN)
ck("409 need_close + main_pkg + câu Nâng cấp RAM 6GB+",
   "self.send_json(409, {" in OPEN and '"need_close": True, "main_pkg": pkg' in OPEN and "Nâng cấp RAM lên 6GB+" in OPEN
   and "không đủ RAM chạy 2 bản game cùng lúc (còn trống ~{avail} MB)" in OPEN and 'not b.get("close_main")' in OPEN)
ck("close_main → am force-stop --user 0", 'b.get("close_main")' in OPEN and 'f"am force-stop --user 0 {q}"' in OPEN)
ck("máy < 5.5 GB KHÔNG am kill-all (22/12: giết oan game nền)", "am kill-all" not in OPEN)
ck("chờ bản clone đứng trên cùng → gửi lại am start trơn → câu 'đang tải'",
   "clone_top_wait(port, u, pkg, 6)" in OPEN and 'f"am start --user {u} -n {qc} 2>&1", 40' in OPEN
   and "app đang tải, chờ 10–20 giây " in OPEN and "(vẫn không thấy thì bấm ▶ Mở lại)." in OPEN and 'log("clone open chưa thấy đứng trước", pkg, u)' in OPEN)
ck("giữ chuỗi 4 kiểu thử + am_err_vi 10/12f", OPEN.count("am start") >= 5 and "am_err_vi(am_err(o))" in OPEN and 'f"Đã mở bản clone {i} của {pkg}."' in OPEN)
ck("TOP_SH đọc topResumedActivity|mResumedActivity", "topResumedActivity|mResumedActivity" in cp.TOP_SH and "-m3" in cp.TOP_SH)
W = CL[CL.find("def work(j):"):]
ck("job clone: máy ảo không MEmu vượt sức RAM → câu ⚠ (10/12p clone_warn)", "warn = clone_warn(ram, done)" in W)
ck("job clone: CloudBlue Home 2 → câu biểu tượng viền màu", "home2_on(hv)" in W and "biểu tượng viền màu '{nm} · Clone 1'" in W and "(hoặc ▶ Mở trong Clone tab)." in W)
ck("MEmu giữ như cũ (câu cá voi trước)", W.find("biểu tượng cá voi") < W.find("home2_on(hv)"))

# chạy thử nhánh open bằng shell giả: dựng handler tối thiểu
SLEEPS = []; cp.time.sleep = lambda s: SLEEPS.append(s)
def fake_top(seq):
    it = iter(seq)
    def sh(port, cmd, timeout=60): return types.SimpleNamespace(stdout=next(it, seq[-1]).encode(), stderr=b"")
    cp.shell = sh
fake_top(["", "", T10])
ck("clone_top_wait: thấy ở lần 3 → True, nghỉ 1 s × 2", cp.clone_top_wait("p", 10, "com.roblox.client", 6) is True and SLEEPS == [1, 1], SLEEPS)
SLEEPS.clear(); fake_top([""])
ck("clone_top_wait: không thấy → False sau 6 lần (nghỉ 5 s)", cp.clone_top_wait("p", 10, "com.roblox.client", 6) is False and sum(SLEEPS) == 5, SLEEPS)

# ============================================================== 3. phonectl luật Home 2 chỉ cho máy mới
print("3. phonectl — CloudBlue Home 2 chỉ cho máy mới")
G = pick(PCS, {"lch_gen", "lch_may_upgrade", "lch_srv_ver", "BROWSERS", "CLONE_BOOT_SH"}, {"re": re})
ck("lch_gen: '2.31' → 2 · '1.26' → 1 · '' / sha / None → 1",
   G["lch_gen"]("2.31") == 2 and G["lch_gen"]("1.26") == 1 and G["lch_gen"]("") == 1 and G["lch_gen"]("123456789012") == 1 and G["lch_gen"](None) == 1)
ck('lch_may_upgrade("1.26", "2.31", False) → False (máy cũ giữ 1.x)', G["lch_may_upgrade"]("1.26", "2.31", False) is False)
ck('lch_may_upgrade("", "2.31", False) → True (máy chưa có)', G["lch_may_upgrade"]("", "2.31", False) is True)
ck('lch_may_upgrade("2.30", "2.31", False) → True', G["lch_may_upgrade"]("2.30", "2.31", False) is True)
ck('lch_may_upgrade("1.26", "2.31", True) → True (force)', G["lch_may_upgrade"]("1.26", "2.31", True) is True)
ck('lch_may_upgrade("1.25", "1.26", False) → True (cùng đời vẫn cập nhật)', G["lch_may_upgrade"]("1.25", "1.26", False) is True)
ck("lch_srv_ver: gen 2 + ver '1.31' → '2.31' · không gen → ver",
   G["lch_srv_ver"]({"ver": "1.31", "code": 31, "gen": 2}) == "2.31" and G["lch_srv_ver"]({"ver": "2.31", "gen": 2}) == "2.31"
   and G["lch_srv_ver"]({"ver": "1.26"}) == "1.26" and G["lch_srv_ver"](None) == "")
s0 = PCS.find("def set_launcher("); SL = PCS[s0:PCS.find("\ndef ", s0 + 10)]
ck("set_launcher: điều kiện cài có lch_may_upgrade (mark rỗng → ''), máy cứu kẹt cho qua luật đời",
   "if force or not have or (mark != ver and (upgrade or not mark) and lch_may_upgrade(_lch_dev_ver(s_) if mark else \"\", sv, healed)):" in SL
   and "upgrade = healed = True" in SL)
ck("set_launcher ghi bản vào .cb_home_v · unset xoá", "LCH_VER_F" in SL and 'f"rm -f /data/local/tmp/.cb_home /data/local/tmp/.cb_home_old {LCH_VER_F}"' in PCS)
ck("PCTL_SUB 10/12j + chú thích đầu chuỗi", re.search(r'^PCTL_SUB = "10/12j"\s+# 10/12j: ', PCS, re.M))

# ============================================================== 4. BROWSERS + TUNE
print("4. Chrome MuMu + TUNE bật hồ sơ clone")
GL = pick(PCL, {"BROWSERS"}, {})
ck("BROWSERS (windows/phonectl) có com.android.chromium", "com.android.chromium" in G["BROWSERS"].split())
ck("BROWSERS (phonectl gốc) có com.android.chromium", "com.android.chromium" in GL["BROWSERS"].split())
BS = G["CLONE_BOOT_SH"]
ck("CLONE_BOOT_SH: MemTotal ≥ 5767168 kB → am start-user từng CloneTab (nền)",
   "/proc/meminfo" in BS and "-ge 5767168" in BS and "CloneTab[0-9]*" in BS and "am start-user $u >/dev/null 2>&1 &" in BS)
ck("TUNE chứa CLONE_BOOT_SH, vẫn kết thúc bằng chmod 666 /dev/tun", "+ CLONE_BOOT_SH +" in PCS and PCS.find("+ CLONE_BOOT_SH + \"; chmod 666 /dev/tun\")") > 0)
sh = shutil.which("sh") or shutil.which("bash")
if sh:
    for kb, want in (("8156340", ["start-user 10", "start-user 11"]), ("4028340", [])):
        d = tempfile.mkdtemp(prefix="cb_tune_")
        open(os.path.join(d, "pm"), "w", newline="\n").write("#!/bin/sh\nprintf 'Users:\\n\\tUserInfo{0:Owner:c13} running\\n\\tUserInfo{10:CloneTab:1030} running\\n\\tUserInfo{11:CloneTab2:1030}\\n'\n")
        open(os.path.join(d, "am"), "w", newline="\n").write(f"#!/bin/sh\necho \"$@\" >> '{d}/am.log'\n".replace("\\", "/"))
        mi = os.path.join(d, "meminfo"); open(mi, "w", newline="\n").write(f"MemTotal:        {kb} kB\nMemFree: 1 kB\n")
        for f in ("pm", "am"): os.chmod(os.path.join(d, f), 0o755)
        script = BS.replace("/proc/meminfo", mi.replace("\\", "/")) + "; wait"
        env = dict(os.environ, PATH=d + os.pathsep + os.environ.get("PATH", ""))
        r = subprocess.run([sh, "-c", script], capture_output=True, text=True, env=env, timeout=30)
        got = open(os.path.join(d, "am.log")).read().split("\n") if os.path.isfile(os.path.join(d, "am.log")) else []
        got = sorted(x.strip() for x in got if x.strip())
        ck(f"sh thật: MemTotal {kb} kB → {want or 'không bật hồ sơ nào'}", got == want and r.returncode == 0, (got, r.returncode, r.stderr[-300:]))
        shutil.rmtree(d, ignore_errors=True)
else:
    print("  (bỏ qua chạy sh thật — máy không có sh)")

# ============================================================== 5. máy thật: chọn / tải file launcher
print("5. máy thật — CloudBlue Home mới nhất")
APK1 = b"PK" + b"1" * 30000; APK2 = b"PK" + b"2" * 40000
J = lambda apk, ver, code, gen=None: json.dumps(dict({"ver": ver, "code": code, "sha256": hashlib.sha256(apk).hexdigest(), "size": len(apk),
                                                     "pkg": "vn.cloudblue.launcher"}, **({"gen": gen} if gen else {}))).encode()
GC = pick(CPD, {"LCH_PKG_REAL", "lch_meta_ok", "_lch_rank", "lch_pick", "lch_fetch"}, {"os": os, "re": re, "json": json, "hashlib": hashlib, "print": lambda *a, **k: None})
rp = load("realphone_1012j", os.path.join("windows", "realphone.py"))
for tag, PICK, FETCH in (("cloudphoned", GC["lch_pick"], lambda dirs, get: GC["lch_fetch"](dirs, get)[2]),
                         ("realphone", rp.launcher_pick, lambda dirs, get: rp.launcher_fetch(dirs, get)["wrote"])):
    base = tempfile.mkdtemp(prefix="cb_lch_")
    A, Bd = os.path.join(base, "redroid"), os.path.join(base, "home")
    for d in (A, Bd): os.makedirs(d)
    def put(d, apk, js):
        if apk is not None: open(os.path.join(d, "cblauncher.apk"), "wb").write(apk)
        if js is not None: open(os.path.join(d, "cblauncher.json"), "wb").write(js)
    put(A, APK1, J(APK1, "1.22", 22)); put(Bd, APK2, J(APK2, "2.31", 31, 2))
    ck(f"[{tag}] 2 cặp khớp sha → chọn bản cao nhất (2.31)", PICK([A, Bd]) == os.path.join(Bd, "cblauncher.apk"), PICK([A, Bd]))
    put(Bd, APK1, None)                                       # json 2.31 nhưng apk là bản khác → lệch sha
    ck(f"[{tag}] cặp lệch sha → không dùng, giữ cặp cũ khớp", PICK([A, Bd]) == os.path.join(A, "cblauncher.apk"), PICK([A, Bd]))
    os.remove(os.path.join(A, "cblauncher.json"))
    ck(f"[{tag}] không cặp nào khớp → APK cũ đặt tay (không có json)", PICK([A, Bd]) == os.path.join(A, "cblauncher.apk"), PICK([A, Bd]))
    os.remove(os.path.join(A, "cblauncher.apk"))
    ck(f"[{tag}] chỉ còn APK lệch sha → None", PICK([A, Bd]) is None, PICK([A, Bd]))
    # tải: GitHub trả bản 2.31 khớp sha → ghi cả 2 thư mục
    GH = {"cblauncher.json": J(APK2, "2.31", 31, 2), "cblauncher.apk": APK2}
    wrote = FETCH([A, Bd], lambda fn: GH.get(fn))
    ok_files = all(open(os.path.join(d, "cblauncher.apk"), "rb").read() == APK2 for d in (A, Bd))
    ck(f"[{tag}] tải khớp sha → ghi CẢ 2 thư mục, không sót .tmp", sorted(wrote) == sorted([A, Bd]) and ok_files
       and not any(f.endswith(".tmp") for d in (A, Bd) for f in os.listdir(d)), wrote)
    ck(f"[{tag}] đã là bản mới → không ghi lại", FETCH([A, Bd], lambda fn: GH.get(fn)) == [])
    BAD = {"cblauncher.json": J(APK1, "2.40", 40, 2), "cblauncher.apk": APK2}     # apk tải về lệch sha của json
    ck(f"[{tag}] APK tải về lệch sha → không ghi, giữ file cũ", FETCH([A, Bd], lambda fn: BAD.get(fn)) == []
       and open(os.path.join(A, "cblauncher.apk"), "rb").read() == APK2 and json.load(open(os.path.join(A, "cblauncher.json")))["ver"] == "2.31")
    ck(f"[{tag}] GitHub không trả json → không ghi", FETCH([A, Bd], lambda fn: None) == [])
    shutil.rmtree(base, ignore_errors=True)
ck("realphone.launcher_due: chưa có file → True", rp.launcher_due(os.path.join(home, "khong-co.json")) is True)
jf = os.path.join(home, "x.json"); open(jf, "w").write("{}")
ck("realphone.launcher_due: file vừa ghi → False · 21 phút sau → True", rp.launcher_due(jf) is False and rp.launcher_due(jf, now=time.time() + 1260) is True)
ck("cloudphoned: REAL_LAUNCHER_APK tính 1 lần đã bỏ → real_launcher_apk() mỗi lần dùng",
   "REAL_LAUNCHER_APK" not in CPD and CPD.count("dev.prep(launcher_apk=real_launcher_apk())") == 2)
ck("cloudphoned: real_launcher_sync trong vòng máy thật (≤ 20 phút, luồng nền), ghi HOME\\redroid + HOME",
   "real_launcher_sync()" in CPD[CPD.find("def _real_loop("):CPD.find("def real_prepare(")] and "REAL_LAUNCHER_SYNC_S = 1200" in CPD
   and "lch_fetch(real_launcher_dirs()[:2])" in CPD and 'return (os.path.join(HOME, "redroid"), HOME,' in CPD and "threading.Thread(target=go, daemon=True)" in CPD)
ck("cai-may-that: tải nền lúc mở + chọn file bằng launcher_pick",
   "launcher_refresh_bg()" in CMT and "threading.Thread(target=go, daemon=True).start()" in CMT and "launcher_pick(LAUNCHER_DIRS)" in CMT
   and "LAUNCHER_APK if os.path.isfile(LAUNCHER_APK) else None" in CMT and CMT.count("launcher_apk()") >= 4)
ck("realphone: luật cài chỉ khi máy CHƯA có launcher giữ nguyên", "if LAUNCHER_PKG not in all_pkgs and launcher_apk and self.install:" in RPS)

# ============================================================== 6. phát hành 10/12j
print("6. phát hành 10/12j")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck('CPAPI_VER = "10/12j" + chú thích · dòng khởi động', cp.CPAPI_VER == "10/12j" and "\n# 10/12j: " in SRC and "cpapi bản 10/12j chạy ở" in SRC and "cpapi bản 10/12h chạy ở" not in SRC)
ck("cb-gen: cpapi / sua-tat-ca ≥ 2026121010 · phonectl / cloudphoned tăng", gen(SRC) >= 2026121010 and gen(SUA) >= 2026121010 and gen(PCS) >= 2026121010 and gen(CPD) >= 2026121010)
ck("sua-tat-ca VER 10/12j · FILES + MARK_RUN · lịch sử", re.search(r'^VER = "(10/12j|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"$', SUA, re.M) and '("cpapi.py", "cpapi.py", "cpapi bản 10/12j", "cpapi")' in SUA
   and '"cpapi": "cpapi bản 10/12j"' in SUA and """("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)""" in SUA and "#        10/12j — " in SUA)
ck("MUST cpapi còn đủ", all(SRC.count(m) == 1 for m in ("def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(")))
new = SRC[SRC.find("# 10/12j ·"):SRC.find("def home2_on(") + 600] + PCS[PCS.find("# 10/12j · CloudBlue Home 2"):PCS.find("def set_launcher(")] + CPD[CPD.find("# 10/12j · file CloudBlue Home"):CPD.find("REAL_MODEL_MAP")]
ck("không lộ khoá bí mật / IP / email trong mã mới", len(new) > 2000 and not re.search(r"sb_secret_|sbp_[A-Za-z0-9]{20,}|\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b|@gmail", new))

shutil.rmtree(home, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

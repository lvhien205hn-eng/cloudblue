# -*- coding: utf-8 -*-
"""29/12r1 · #129 (chỉ máy thật, KHÔNG đụng Cloud Phone) — 🧬 Clone tab trên bo Samsung đã root.
Khách bấm bản clone chỉ thấy « Bản clone đang khởi động » mãi: Knox chặn KHỞI ĐỘNG hồ sơ « Công việc » thường trên bo đã mở khoá.
Kiểm (không cần điện thoại — script sh chạy thật bằng sh của máy này với pm / am / su / service / getprop GIẢ, hồ sơ giả nằm trong thư mục tạm):
  1. hàm thuần: script / command / parse / cap / need_fix
  2. script `fix`: hồ sơ kiểu cũ chưa chạy → làm lại kiểu mới đủ app · đã có dữ liệu → giữ nguyên mã + dữ liệu, chỉ bật · mọi thứ đang chạy → không đụng
  3. script `make`: tạo 1 → 3 bản kiểu mới, không kéo app đã tắt, gọi lại không tạo thừa · chưa cài app → NOPKG · cách mới hỏng → về cách cũ + vẫn chạy
  4. script `drop`: gỡ app, hồ sơ trống bị xoá, hồ sơ còn app khác ở lại
  5. khoá: 2 việc cùng lúc → CBC_BUSY · khoá cũ quá 6 phút → tự bỏ
  6. real_api: max = 3, ẩn đồ nghề Box, mở bản clone chữa trước khi mở, tạo / bỏ đi đường mới, máy khác loại đi đường cũ
  7. real_daemon.real_clone_heal: không có clone → 1 lệnh đọc · hỏng → chữa · khách đang xem → dời tối đa 2 lượt · lỗi → nghỉ 1 giờ
  8. nguồn: sua-may-that 29/12r1 có tệp mới, đúng dịch vụ, lớp bảo vệ
Chạy: python .github/win-check/test_2912r1_clone.py"""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ĐẠT:", name, flush=True)
    else: print("  LỖI:", name, "→", str(extra)[:1500], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f: return f.read()


RC = load("realclone", "realphone/realclone.py")
sys.modules["realclone"] = RC
G = "com.roblox.client.vnggames"

print("1. Hàm thuần")
s = RC.script("make", 9, G)
ck("make: kẹp tối đa 3 bản, có cờ 536870944, hết chỗ trống __", "N=3;" in s and "i32 536870944 " in s and "__" not in s, re.findall(r"__\w+__", s))
ck("không có dòng CRLF", "\r" not in s)
for bad in (("rm", 1, G), ("make", 1, ""), ("make", 1, "a; reboot"), ("drop", 1, "$(id)")):
    try: RC.script(*bad); ck(f"từ chối {bad}", False)
    except ValueError: ck(f"từ chối {bad[0]} {bad[2]!r}", True)
c = RC.command("make", 3, G)
ck("lệnh gửi máy: qua base64, 1 cặp nháy đơn, dưới 20.000 ký tự", c.startswith("su -c '") and c.count("'") == 2 and len(c) < 20000, len(c))
p = RC.parse("CBC_BEGIN\r\nMADE 15 CloneTab\r\nREDO 14 15 CloneTab\r\nDONE 2\r\nUSER 15 CloneTab 60000020 1\r\nUSER 16 CloneTab2 40000030 0\r\nWHY user 16: lỗi\r\nCBC_END\r\n")
ck("parse đủ trường", p["end"] and not p["ok"] and p["done"] == 2 and p["redo"] == 1 and p["made"] == 1 and p["why"] == "user 16: lỗi"
   and p["users"][0] == {"u": 15, "name": "CloneTab", "flags": 0x60000020, "run": True, "new": True, "init": False}
   and p["users"][1]["new"] is False and p["users"][1]["init"] is True, p)
ck("parse: mất kết nối giữa chừng → không ok", RC.parse("CBC_BEGIN\nMADE 15 CloneTab")["ok"] is False and RC.parse(None)["ok"] is False)
ck("parse: bận", RC.parse("CBC_BEGIN\nCBC_BUSY\n")["busy"] is True)
ck("cap", RC.cap("CB_CLONE_OK\n") == 3 and RC.cap("") == 0 and RC.cap("error: closed") == 0)
U0 = "\tUserInfo{0:Chủ sở hữu:13} running\n"
ck("need_fix: không có clone / đang chạy → không", not RC.need_fix(U0 + "CBC_L") and not RC.need_fix("\tUserInfo{11:CloneTab:60000030} running\nCBC_L"))
ck("need_fix: có hồ sơ chưa chạy → có", RC.need_fix("\tUserInfo{11:CloneTab:60000030} running\n\tUserInfo{12:CloneTab2:40000020}\r\nCBC_L"))
ck("need_fix: đọc hỏng / thiếu dấu cuối → không", not RC.need_fix("\tUserInfo{12:CloneTab2:40000020}") and not RC.need_fix(None))

# ================================================================ máy giả
SH = shutil.which("sh") or shutil.which("bash")
if os.name == "nt" and not SH:
    for c_ in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe"):
        if os.path.isfile(c_): SH = c_; break

FAKE = r'''#!/usr/bin/env python3
# máy giả: trạng thái ở $CBF/st.json — users: {id: {name, flags, run, pkgs: []}}
import json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", newline="\n")
F = os.environ["CBF"]; P = os.path.join(F, "st.json")
st = json.load(open(P, encoding="utf-8")); a = sys.argv[1:]; me = a.pop(0); root = os.environ.get("CBF_UID", "0") == "0"
def save(): json.dump(st, open(P, "w", encoding="utf-8"))
def log(x): open(os.path.join(F, "log.txt"), "a", encoding="utf-8").write(x + "\n")
log(("root " if root else "shell ") + me + " " + " ".join(a))
U = st["users"]; prop = st["prop"]
def knox(): prop["persist.sys.knox.userinfo"] = ":".join(f"{i},{u['flags'] & 0xffffffff}" for i, u in sorted(U.items(), key=lambda x: int(x[0])) if i != "0" and u["flags"] & 0x20 and not u["flags"] & 0x20000000)
def new(name, flags, skip=()):
    i = str(st["next"]); st["next"] += 1
    U[i] = {"name": name, "flags": flags | 0x40000000, "run": False, "pkgs": [], "sys": [x for x in st["sys"] if x not in skip]}; knox(); save(); return i
def opt(k, d=None):
    if k in a:
        j = a.index(k); v = a[j + 1]; del a[j:j + 2]; return v
    return d
if me == "getprop": print(prop.get(a[0], ""))
elif me == "setprop": prop[a[0]] = a[1] if len(a) > 1 else ""; save()
elif me == "settings": log("settings");
elif me == "service":
    if st.get("svc_bad"): print("Result: Parcel(00000000 00000000   '........')"); sys.exit(0)
    assert a[:3] == ["call", "user", "4"] and root, "service call sai / không phải root"
    v = a[3:]; assert v[0] == "s16" and v[2] == "i32" and v[4:6] == ["i32", "0"] and v[6] == "i32", v
    n = int(v[7]); rest = v[8:]; assert len(rest) == 2 * n and all(x == "s16" for x in rest[::2]), (n, len(rest))
    if any(u["flags"] & 0x20 and not u["flags"] & 0x20000000 for i, u in U.items() if i != "0"): print("Result: Parcel(null)"); sys.exit(0)
    new(v[1], int(v[3]), rest[1::2]); print("Result: Parcel(  0x00000000: 00000000 00000001 '........')")
elif me == "am":
    if a[0] == "get-started-user-state":
        u = U.get(a[1]); print("RUNNING_UNLOCKED" if u and u["run"] else f"User is not started: {a[1]}")
    elif a[0] == "start-user":
        i = a[-1]; u = U.get(i)
        block = [x.split(",")[0] for x in prop.get("persist.sys.knox.userinfo", "").split(":") if x]
        if not u or i in block or st.get("start_bad"): print("Error: could not start user"); sys.exit(0)
        u["run"] = True; u["flags"] |= 0x10; save(); print("Success: user started")
elif me == "pm":
    k = a.pop(0)
    if k == "list" and a[0] == "users":
        print("Users:"); [print("\tUserInfo{%s:%s:%x}%s" % (i, u["name"], u["flags"], " running" if u["run"] else "")) for i, u in U.items()]
    elif k == "list":
        a.pop(0); us = opt("--user", "0"); d = "-d" in a; t = "-3" in a; f = [x for x in a if not x.startswith("-")]
        u = U.get(us)
        if not u: print("Error: no user"); sys.exit(1)
        L = st["off"] if d and us == "0" else [] if d else u["pkgs"] if t else u["pkgs"] + u["sys"]
        [print("package:" + x) for x in L if not f or f[0] in x]
    elif k == "path":
        if a[0] in U["0"]["pkgs"]: print("package:/data/app/x/base.apk")
        else: sys.exit(1)
    elif k == "install-existing":
        us = opt("--user"); u = U[us]
        if root: print(f"Package {a[0]} installed for user: {us}"); sys.exit(0)          # y như máy thật: root nói xong mà không cài
        if a[0] not in u["pkgs"]: u["pkgs"].append(a[0]); save()
        print(f"Package {a[0]} installed for user: {us}")
    elif k == "uninstall":
        us = opt("--user"); u = U[us]
        if root: print("Failure [DELETE_FAILED_USER_RESTRICTED]"); sys.exit(1)
        if a[0] in u["pkgs"]: u["pkgs"].remove(a[0]); save(); print("Success")
        else: print(f"Failure [not installed for {us}]")
    elif k == "create-user":
        old = [1 for i, u in U.items() if i != "0" and u["flags"] & 0x20 and not u["flags"] & 0x20000000]
        if old: print("Error: couldn't create User."); sys.exit(1)
        print("Success: created user id " + new(a[-1], 0x20))
    elif k == "remove-user":
        U.pop(a[0], None); knox(); save(); print("Success: removed user")
elif me == "dumpsys":
    if a and a[0] == "content":
        us = sorted(U.items(), key=lambda x: int(x[0]))
        print("Data connected: true")
        print("Auto sync: " + " ".join(f"u{i}=true" for i, _ in us) + " ")
        print("Accounts: %d" % sum(int(u.get("acc", 0)) for _, u in us))
        print("Now: 50195312 (2027-01-02 08:32:57)")
        print("Sync Status")
        for i, u in us:
            for k_ in range(int(u.get("acc", 0))):
                print("Account a%d u%s com.google" % (k_, i))
                print("=======================================================================")
    elif a and a[0] == "account":
        for i, u in sorted(U.items(), key=lambda x: int(x[0])):
            print("User UserInfo{%s:%s:%x}:" % (i, u["name"], u["flags"]))
            print("  Active Sessions: 0")
    elif a and a[0] == "activity":
        if st.get("front") is not None:
            print(f" ResumedActivity:ActivityRecord{{abc u{st['front']} com.android.chrome/.Main t5}}")
elif me == "su":
    uid = "0"
    if a and a[0].isdigit(): uid = a.pop(0)
    assert a[0] == "-c"; import subprocess
    sys.exit(subprocess.run([os.environ["CBF_SH"], "-c", a[1]], env=dict(os.environ, CBF_UID=uid)).returncode)
'''


class May:
    """1 máy giả."""
    def __init__(self, users=None, **kw):
        self.d = tempfile.mkdtemp(prefix="cb129_"); self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        os.makedirs(os.path.join(self.d, "r", "data", "local", "tmp")); os.makedirs(os.path.join(self.d, "r", "data", "user"))
        self.st = {"next": 10, "prop": {"ro.build.version.sdk": "29", "ro.build.version.sem": "2903"}, "off": ["com.facebook.katana", "com.google.android.apps.maps", "com.google.android.gms"],
                   "sys": ["com.google.android.gms", "com.android.vending", "com.facebook.katana", "com.google.android.apps.maps", "flipboard.boxer.app", "com.android.settings"],
                   "users": {"0": {"name": "Chủ sở hữu", "flags": 0x13, "run": True, "pkgs": [G, "online.game.app"], "sys": []}}}
        self.st.update(kw); self.st["users"].update(users or {})
        old = [f"{i},1073741856" for i, u in self.st["users"].items() if i != "0" and not u["flags"] & 0x20000000]
        if old and "knox" not in kw: self.st["prop"]["persist.sys.knox.userinfo"] = ":".join(old)
        self.save()
        with open(os.path.join(self.d, "fake.py"), "w", encoding="utf-8", newline="\n") as f: f.write(FAKE)
        for n in ("pm", "am", "su", "service", "getprop", "setprop", "settings", "dumpsys"):
            with open(os.path.join(self.bin, n), "w", encoding="utf-8", newline="\n") as f:
                f.write(f'#!/bin/sh\nexec "{sys.executable.replace(os.sep, "/")}" -I "{self.d.replace(os.sep, "/")}/fake.py" {n} "$@"\n')
            os.chmod(os.path.join(self.bin, n), 0o755)

    def save(self):
        with open(os.path.join(self.d, "st.json"), "w", encoding="utf-8") as f: json.dump(self.st, f)

    def load(self):
        with open(os.path.join(self.d, "st.json"), encoding="utf-8") as f: self.st = json.load(f)
        return self.st

    def log(self):
        try:
            with open(os.path.join(self.d, "log.txt"), encoding="utf-8") as f: return f.read()
        except OSError: return ""

    def run(self, *a):
        src = os.path.join(self.d, "s.sh")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(RC.script(*a).replace("sleep 1;", "sleep 0.05;").replace("sleep 1\n", "sleep 0.05\n").replace("sleep 2;", "sleep 0.05;"))
        env = dict(os.environ, CBF=self.d, CBF_SH=SH, CBC_ROOT=self.d.replace(os.sep, "/") + "/r", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", MSYS_NO_PATHCONV="1", MSYS2_ARG_CONV_EXCL="*")
        pre = f'PATH="$(cygpath -u "{self.bin}" 2>/dev/null || echo "{self.bin}"):$PATH"; export PATH; exec "{SH.replace(os.sep, "/")}" "{src.replace(os.sep, "/")}"'
        r = subprocess.run([SH, "-c", pre], env=env, capture_output=True, timeout=180)
        self.raw = (r.stdout + r.stderr).decode("utf-8", "replace"); self.load()
        return RC.parse(self.raw)

    def lk(self): return os.path.join(self.d, "r", "data", "local", "tmp", ".cbclone.lk")
    def xoa(self): shutil.rmtree(self.d, ignore_errors=True)


def hs(name, flags, run=False, pkgs=(G,)): return {"name": name, "flags": flags, "run": run, "pkgs": list(pkgs), "sys": []}


if not SH: ck("có sh để chạy script", False, "không tìm thấy sh / bash")
else:
    KQ = {}
    def chay(ten, fn):
        try: fn()
        except Exception as e: KQ[ten] = e
    def c_fix_moi():
        m = May({"10": hs("CloneTab", 0x40000020, pkgs=(G, "online.game.app"))}, next=11); r = m.run("fix"); KQ["fix_moi"] = (m, r)
    def c_fix_cu():
        m = May({"10": hs("CloneTab", 0x40000030)}, next=11); r = m.run("fix"); KQ["fix_cu"] = (m, r)
    def c_fix_dl():
        m = May({"10": hs("CloneTab", 0x40000020)}, next=11); q = os.path.join(m.d, "r", "data", "user", "10", G, "files"); os.makedirs(q); open(os.path.join(q, "acc.db"), "w").write("x")
        r = m.run("fix"); KQ["fix_dl"] = (m, r)
    def c_yen():
        m = May({"11": hs("CloneTab", 0x60000030, True)}, next=12); r = m.run("fix"); KQ["yen"] = (m, r)
    def c_make():
        m = May(); r1 = m.run("make", 1, G); r3 = m.run("make", 3, G); lg = m.log(); r3b = m.run("make", 3, G); KQ["make"] = (m, r1, r3, r3b, lg)
    def c_nopkg():
        m = May(); r = m.run("make", 1, "com.chua.cai"); KQ["nopkg"] = (m, r)
    def c_duphong():
        m = May(svc_bad=True); r = m.run("make", 2, G); KQ["duphong"] = (m, r)
    def c_sdk31():
        m = May(); m.st["prop"]["ro.build.version.sdk"] = "31"; m.save(); r = m.run("make", 1, G); KQ["sdk31"] = (m, r)
    def c_drop():
        m = May({"11": hs("CloneTab", 0x60000030, True, (G, "online.game.app")), "12": hs("CloneTab2", 0x60000030, True)}, next=13); r = m.run("drop", 1, G); KQ["drop"] = (m, r)
    def c_khoa():
        m = May({"10": hs("CloneTab", 0x40000030)}, next=11); os.makedirs(m.lk()); open(os.path.join(m.lk(), "t"), "w").write(str(int(time.time())))
        r = m.run("fix"); con = os.path.isdir(m.lk()); open(os.path.join(m.lk(), "t"), "w").write(str(int(time.time()) - 1000)); r2 = m.run("fix"); KQ["khoa"] = (m, r, con, r2)
    def c_hong():
        m = May({"11": hs("CloneTab", 0x60000030)}, next=12, start_bad=True); r = m.run("fix"); KQ["hong"] = (m, r)
    th = [threading.Thread(target=chay, args=(f.__name__, f)) for f in (c_fix_moi, c_fix_cu, c_fix_dl, c_yen, c_make, c_nopkg, c_duphong, c_sdk31, c_drop, c_khoa, c_hong)]
    for t in th: t.start()
    for t in th: t.join()
    for k, v in KQ.items():
        if isinstance(v, Exception): ck("chạy script " + k, False, repr(v))

    print("2. fix")
    m, r = KQ["fix_moi"]; u = m.st["users"]
    ck("kiểu cũ chưa chạy → bỏ hồ sơ 10, làm hồ sơ kiểu mới tên y cũ, đang chạy", r["ok"] and r["redo"] == 1 and "10" not in u and [x["name"] for x in r["users"]] == ["CloneTab"] and r["users"][0]["new"] and r["users"][0]["run"], m.raw)
    nu = str(r["users"][0]["u"]) if r["users"] else "0"
    ck("… đủ cả 2 app khách đã clone", sorted(u.get(nu, {}).get("pkgs", [])) == sorted([G, "online.game.app"]), u.get(nu))
    ck("… không kéo app shop đã tắt, vẫn giữ Play / dịch vụ Google", not {"com.facebook.katana", "com.google.android.apps.maps", "flipboard.boxer.app"} & set(u[nu]["sys"]) and {"com.google.android.gms", "com.android.vending"} <= set(u[nu]["sys"]), u[nu])
    m, r = KQ["fix_cu"]
    ck("kiểu cũ đã từng chạy → giữ đúng hồ sơ 10 + app, chỉ bật", r["ok"] and r["fixed"] == 1 and r["redo"] == 0 and m.st["users"]["10"]["run"] and m.st["users"]["10"]["pkgs"] == [G] and "remove-user" not in m.log(), m.raw)
    m, r = KQ["fix_dl"]
    ck("chưa có dấu đã chạy nhưng có tệp dữ liệu → cũng giữ nguyên", r["ok"] and r["fixed"] == 1 and "10" in m.st["users"] and "remove-user" not in m.log(), m.raw)
    m, r = KQ["yen"]
    ck("đang chạy tốt → không đụng gì (không tạo / xoá / bật)", r["ok"] and r["redo"] == r["fixed"] == r["made"] == 0 and not re.search(r"remove-user|start-user|service call|create-user|setprop", m.log()), m.log())
    m, r = KQ["hong"]
    ck("bật không nổi → không ok, có lý do, không xoá hồ sơ", not r["ok"] and r["end"] and "11" in m.st["users"] and "could not start" in r["why"], (r, m.raw))

    print("3. make")
    m, r1, r3, r3b, lg = KQ["make"]; u = m.st["users"]
    ck("bản đầu", r1["ok"] and r1["done"] == 1 and [x["name"] for x in r1["users"]] == ["CloneTab"], r1)
    ck("thêm cho đủ 3 bản, cả 3 kiểu mới + đang chạy + có app", r3["ok"] and r3["done"] == 3 and [x["name"] for x in r3["users"]] == ["CloneTab", "CloneTab2", "CloneTab3"] and all(x["new"] and x["run"] for x in r3["users"]) and all(G in u[str(x["u"])]["pkgs"] for x in r3["users"]), (r3, m.raw))
    ck("bấm lại lần nữa → không tạo thừa", r3b["ok"] and r3b["done"] == 3 and r3b["made"] == 0 and len(r3b["users"]) == 3, r3b)
    ck("người dùng 0 còn nguyên app", u["0"]["pkgs"] == [G, "online.game.app"], u["0"])
    ck("không để danh sách Knox chứa hồ sơ clone", not m.st["prop"].get("persist.sys.knox.userinfo"), m.st["prop"])
    m, r = KQ["nopkg"]; ck("chưa cài app → NOPKG, không tạo hồ sơ", r["nopkg"] and r["end"] and list(m.st["users"]) == ["0"], m.raw)
    m, r = KQ["duphong"]
    ck("cách mới bị từ chối → về cách thường, gỡ chặn Knox, vẫn được 1 bản chạy", r["done"] == 1 and r["limit"] == 2 and len(r["users"]) == 1 and r["users"][0]["run"] and not r["users"][0]["new"], m.raw)
    m, r = KQ["sdk31"]
    ck("Android 12 → không gọi lệnh dành riêng Android 9 / 10", r["done"] == 1 and "service call" not in m.log(), m.log()[-600:])

    print("4. drop · 5. khoá")
    m, r = KQ["drop"]
    ck("gỡ app: hồ sơ trống bị xoá, hồ sơ còn app khác ở lại và vẫn chạy", r["ok"] and r["gone"] == 1 and "12" not in m.st["users"] and m.st["users"]["11"]["pkgs"] == ["online.game.app"] and m.st["users"]["11"]["run"], m.raw)
    m, r, con, r2 = KQ["khoa"]
    ck("đang có việc khác → CBC_BUSY, không đụng khoá của người ta", r["busy"] and not r["end"] and con, r)
    ck("khoá cũ 1000 giây → tự bỏ, làm tiếp, xong thì trả khoá", r2["ok"] and r2["fixed"] == 1 and not os.path.isdir(m.lk()), (r2, m.raw))
    for v in KQ.values():
        if isinstance(v, tuple): v[0].xoa()

print("6. real_api")
home = tempfile.mkdtemp(prefix="cb_2912_"); os.makedirs(os.path.join(home, "logs"), exist_ok=True)
with open(os.path.join(home, "cloudphone.conf"), "w") as f: f.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\nEMU=none\n")
_env = {k: os.environ.get(k) for k in ("HOME", "CB_HOME", "USERPROFILE")}
os.environ.update(HOME=home, CB_HOME=home, USERPROFILE=home)
A = load("real_api_2912", "realphone/real_api.py")
A.realclone = RC
SR = A.RealSerial("192.0.2.9:5555")
LOG = []; TT = {"users": U0, "cap": "CB_CLONE_OK", "ret": "CBC_BEGIN\nCBC_END\n", "p3": "package:" + G + "\npackage:com.tqz.appinf\npackage:vn.cloudblue.xoay\npackage:com.sec.android.easyMover\npackage:online.game.app\n"}


def sh_gia(port, cmd, timeout=60):
    LOG.append(cmd)
    if cmd == RC.CAP_SH: o = TT["cap"]
    elif cmd in (RC.IDLE_SH, RC.IDLE2_SH): o = "\n".join(l for l in TT["users"].splitlines() if "CloneTab" in l) + "\nCBC_L"
    elif cmd.startswith("su -c 'sh -c"): o = TT["ret"](cmd) if callable(TT["ret"]) else TT["ret"]
    elif cmd == "pm list users": o = "Users:\n" + TT["users"]
    elif cmd == "pm list packages -3": o = TT["p3"]
    elif cmd.startswith("pm list packages -3 --user"): o = "package:" + G + "\n"
    elif "ro.build.version.sdk" in cmd: o = "29"
    else: o = ""
    return types.SimpleNamespace(stdout=o.encode(), stderr=b"", returncode=0)


A.shell = sh_gia
ck("máy thật Samsung đã root → tối đa 3 bản", A.clone_cap(SR) == 3)
A._rcl["cap"].clear(); TT["cap"] = ""; ck("máy thật chưa root → 1 bản như cũ (Android 10)", A.clone_cap(SR) == 1)
ck("máy ảo không đi đường mới", A.real_clone_cap("127.0.0.1:5555") == 0)
A._rcl["cap"].clear(); TT["cap"] = "CB_CLONE_OK"
code, j = A.apps_get(SR); ck("danh sách app máy thật không còn đồ nghề của Box", code == 200 and j["apps"] == [G, "online.game.app"], j)
code, j = A.apps_get("emu-1"); ck("… máy ảo giữ danh sách như cũ", "com.sec.android.easyMover" in j["apps"], j)
LOG.clear(); ck("mọi hồ sơ đang chạy → không gửi lệnh chữa", A.real_clone_wake(SR) is False and not any(x.startswith("su -c 'sh -c") for x in LOG))
TT["users"] = U0 + "\tUserInfo{10:CloneTab:40000020}\n"; LOG.clear()
ck("hồ sơ chưa chạy → chữa đúng 1 lần", A.real_clone_wake(SR, wait=5) is True and sum(x.startswith("su -c 'sh -c") for x in LOG) == 1, LOG)
lk = A._rcl["per"][str(SR)]; lk.acquire(); ck("đang bận việc clone khác → None, không đứng chờ", A.real_clone_do(SR, "fix") is None); lk.release()
TT["ret"] = "CBC_BEGIN\nCBC_BUSY\n"; ck("dịch vụ kia đang làm → None", A.real_clone_do(SR, "make", 1, G) is None)
src = rd("realphone/real_api.py")
i0 = src.index('if act == "clone":'); blk = src[i0:src.index('if act == "home":', i0)]
ck("mở: chữa trước khi đọc danh sách hồ sơ", blk.index("real_clone_wake(port, wait=60)") < blk.index("Chưa có bản clone này"))
ck("tạo: máy thật đi work_real, máy khác đi đường cũ", "if rcap: return work_real(j, rcap)" in blk and blk.index("def work_real(") < blk.index("def work(j):") and "pm create-user --profileOf 0 --managed $NM" in blk)
ck("bỏ: gỡ + dọn hồ sơ trống, bận thì báo", 'real_clone_do(port, "drop", 1, pkg, wait=20)' in blk and "REAL_CLONE_BUSY" in blk)
ck("câu báo không nói số RAM của máy thật", not re.search(r"\dGB", blk[blk.index("def work_real("):blk.index("def work(j):")]))
for k, v in _env.items():
    if v is None: os.environ.pop(k, None)
    else: os.environ[k] = v
shutil.rmtree(home, ignore_errors=True)

print("7. real_clone_heal")
D = rd("realphone/real_daemon.py")
fn = D[D.index("def real_clone_heal("):D.index("def real_guard_job(")]
ck("vòng kiểm 10 phút gọi phần tự chữa", "    real_clone_heal(d, sr)\n    return ok" in D.replace("\r\n", "\n"))
GOI = []; X = {"u": "", "cap": "CB_CLONE_OK", "ret": "CBC_BEGIN\nREDO 10 11 CloneTab\nUSER 11 CloneTab 60000030 1\nCBC_END", "xem": False}


def adb_gia(sr, *a, timeout=20):
    GOI.append(a[1]); c = a[1]
    if X.get("no"): raise RuntimeError("mất kết nối")
    return 0, (X["u"] + "\nCBC_L" if c in (RC.IDLE_SH, RC.IDLE2_SH) else X["cap"] if c == RC.CAP_SH else X["ret"]), ""


ns = {"_rl": {}, "time": time, "REAL_CLONE": True, "real_adb": adb_gia, "_real_viewed": lambda sr, g=300: X["xem"], "real_short": lambda s: s[-4:]}
exec(compile(fn, "heal", "exec"), ns); heal = ns["real_clone_heal"]
ck("không có clone → đúng 1 lệnh đọc", heal({}, "s1") is None and len(GOI) == 1, GOI)
X["u"] = "\tUserInfo{10:CloneTab:40000020}"; GOI.clear(); r = heal({}, "s1")
ck("có clone chưa chạy → chữa", r and r["ok"] and r["redo"] == 1 and len(GOI) == 3, (r, len(GOI)))
X["xem"] = True; GOI.clear(); a1, a2, a3 = heal({}, "s1"), heal({}, "s1"), heal({}, "s1")
ck("khách đang dùng → dời đúng 2 lượt rồi vẫn chữa", a1 is None and a2 is None and a3 and a3["ok"], (a1, a2, a3)); X["xem"] = False
X["ret"] = "CBC_BEGIN\nWHY user 10: Error\nUSER 10 CloneTab 40000020 0\nCBC_END"; r = heal({}, "s2"); GOI.clear()
ck("chữa không xong → 1 giờ sau mới thử lại (không lặp mỗi 10 phút)", r and not r["ok"] and heal({}, "s2") is None and not GOI)
X["cap"] = ""; GOI.clear(); ck("máy khác loại → bỏ qua 6 giờ", heal({}, "s3") is None and heal({}, "s3") is None and len(GOI) == 2, GOI)
X["no"] = True; ck("adb ném lỗi → không vỡ vòng", heal({}, "s4") is None)
ns["REAL_CLONE"] = False; GOI.clear(); ck("REAL_CLONE=0 → tắt hẳn", heal({}, "s5") is None and not GOI)

print("8. Bộ cập nhật")
sua = load("sua_mt_2912", "realphone/sua-may-that.py")
row = [f for f in sua.FILES if f[1] == "realclone.py"]
ck("FILES có realclone.py đúng dấu bản", len(row) == 1 and row[0][0] == "realphone/realclone.py" and row[0][2] in rd("realphone/realclone.py"), row)
ck("đổi file → bật lại cả nhận đơn + công cụ máy", set(sua.svcs_for_file("realclone.py", "cloudphoned")) == {"cloudphoned", "cpapi"})
ck("máy chủ chưa có file vẫn được cài", sua.NEW_WITH.get("realclone.py") == "realphone.py")
for f in ("cpapi.py", "cloudphoned.py", "realclone.py"):
    gp = [x[0] for x in sua.FILES if x[1] == f][0]; t = rd(gp)
    ck(f"{f}: đủ lớp bảo vệ + số đời mới", all(m_ in t for m_ in sua.MUST[f]) and sua.gen_of(t.encode()) >= 2026122901, [m_ for m_ in sua.MUST[f] if m_ not in t])
ck("VER 29/12r1 trở lên", sua.VER == "29/12r1" or sua.VER > "29/12r1" or sua.VER[3:5] == "01", sua.VER)
CP = rd("cpapi.py"); ck("Cloud Phone không bị đụng", "realclone" not in CP and "real_clone" not in CP and "realclone" not in rd("windows/phonectl.py"))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

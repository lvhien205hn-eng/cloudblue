# -*- coding: utf-8 -*-
"""02/01r2 · #167 (chỉ máy thật, KHÔNG đụng Cloud Phone) — 🧬 Tự bỏ hồ sơ CloneTab rỗng chắc chắn + Xoá hết bản clone.
Khách clone game rồi gỡ game đó → hồ sơ CloneTab* vẫn nằm lại rỗng (màn chính bày Chrome / CH Play mang số clone, tốn RAM).
Kiểm (script sh chạy thật bằng sh với pm / am / su / service / getprop / dumpsys GIẢ, chạy song song < 60 giây):
  a. clean: 3 hồ sơ rỗng đang chạy → bỏ cả 3 (gone=3), người dùng 0 còn nguyên
  b. clean: hồ sơ còn app khách → ở lại, không gọi remove-user
  c. clean: hồ sơ rỗng nhưng có 1 tài khoản → KEEP, ở lại · dumpsys account không đọc được → KEEP
  d. clean: pm trả chữ lạ hoặc rỗng cả danh sách app hệ thống → không xoá
  e. clean: lần đọc 1 rỗng, lần 2 có app (pm bận thoáng qua) → không xoá
  f. clean: danh sách rỗng nhưng còn tệp trong data/user/<mã>/<gói khách> → không xoá
  g. clean: app của hồ sơ đang đứng trên cùng → KEEP
  h. fix: hồ sơ rỗng kiểu cũ chưa chạy → bị bỏ, KHÔNG làm lại (redo=0, made=0); hồ sơ có app vẫn chữa như trước
  i. make: cài app vào hồ sơ thứ 2 thất bại → hồ sơ đó bị bỏ, hồ sơ 1 còn · make khi có sẵn 1 hồ sơ rỗng → dùng lại (không tạo thừa)
  j. dropall → bỏ hết kể cả hồ sơ có app · drop như cũ
  k. hàm thuần: empties(), need_fix() không đổi, parse keep, script("clean"/"dropall") không cần pkg, WAIT=0 cho clean
  l. IDLE2_SH chạy thật bằng sh với pm giả: 2 hồ sơ (1 có app, 1 rỗng) → empties đúng · không có clone → chỉ 1 lần gọi pm
  m. real_api: uninstall máy thật → gửi clean khi có hồ sơ rỗng, không gửi khi không có · GET clone có rmall · POST remove_all · real_clone_wake(rong=False) không đọc IDLE2_SH
  n. real_clone_heal: chỉ rỗng + khách đang xem → vẫn dọn ngay bằng clean · có KEEP → 6 giờ sau mới thử lại · có hồ sơ chưa chạy + khách đang xem → vẫn dời như cũ
Chạy: python .github/win-check/test_0201r2_clone_rong.py"""
import base64, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, types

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


def decode_cmd(cmd):
    m = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", str(cmd or ""))
    return base64.b64decode(m.group(1)).decode("utf-8", "replace") if m else ""


RC = load("realclone_0201r2", "realphone/realclone.py")
sys.modules["realclone"] = RC
G = "com.roblox.client.vnggames"
G2 = "online.game.app"
U0 = "\tUserInfo{0:Chủ sở hữu:13} running\n"

print("k. Hàm thuần")
ck("REALCLONE_VER == 02.01v3 & DOS đủ 6 việc", RC.REALCLONE_VER == "02.01v3" and set(RC.DOS) == {"fix", "make", "drop", "list", "clean", "dropall"}, (RC.REALCLONE_VER, RC.DOS))
sc_clean = RC.script("clean")
sc_da = RC.script("dropall")
ck("script('clean') không cần pkg, WAIT=0", "DO=clean;" in sc_clean and "[ $w -ge 0 ]" in sc_clean and "__" not in sc_clean)
ck("script('dropall') không cần pkg, WAIT=150", "DO=dropall;" in sc_da and "[ $w -ge 150 ]" in sc_da and "__" not in sc_da)
ck("parse đếm KEEP (kèm và không kèm lý do)", RC.parse("CBC_BEGIN\nKEEP 10 tk\nKEEP 11 xem\nKEEP 12\nGONE 13\nCBC_END\n") == {
    "ok": True, "end": True, "busy": False, "users": [], "done": 0, "limit": 0, "nopkg": False,
    "made": 0, "redo": 0, "fixed": 0, "gone": 1, "keep": 3, "why": "",
})
ck("empties(): đúng mã có CBC_N <mã> 0", RC.empties("\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 2\nCBC_N 11 0\nCBC_N 12 0\nCBC_L\n") == [11, 12])
ck("empties(): thiếu CBC_L / rỗng / lỗi → []", RC.empties("CBC_N 11 0\n") == [] and RC.empties(None) == [] and RC.empties("CBC_N 11 1\nCBC_L") == [])
ck("need_fix() không đổi (tương thích cả IDLE_SH và IDLE2_SH)",
   not RC.need_fix(U0 + "CBC_L")
   and not RC.need_fix("\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 0\nCBC_L")
   and RC.need_fix("\tUserInfo{10:CloneTab:40000020}\nCBC_N 10 0\nCBC_L")
   and not RC.need_fix("\tUserInfo{10:CloneTab:40000020}"))

# ================================================================ máy giả (kèm dumpsys account / activity)
SH = shutil.which("sh") or shutil.which("bash")
if os.name == "nt" and not SH:
    for c_ in (r"C:\Program Files\Git\bin\sh.exe", r"C:\Program Files\Git\usr\bin\sh.exe"):
        if os.path.isfile(c_): SH = c_; break

FAKE = r'''#!/usr/bin/env python3
# máy giả #167: trạng thái ở $CBF/st.json
import json, os, sys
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
    U[i] = {"name": name, "flags": flags | 0x40000000, "run": False, "pkgs": [], "sys": [x for x in st["sys"] if x not in skip], "acc": 0}; knox(); save(); return i
def opt(k, d=None):
    if k in a:
        j = a.index(k); v = a[j + 1]; del a[j:j + 2]; return v
    return d
if me == "getprop": print(prop.get(a[0], ""))
elif me == "setprop": prop[a[0]] = a[1] if len(a) > 1 else ""; save()
elif me == "settings": pass
elif me == "dumpsys":
    if a and a[0] == "content":
        nl = "\r\n" if st.get("crlf") else "\n"
        def w(s=""): sys.stdout.write(s + nl)
        if st.get("acc_bad"): w("Can't find service: content"); sys.exit(0)
        us = sorted(U.items(), key=lambda x: int(x[0]))
        w("Data connected: true")
        w("Auto sync: " + " ".join(f"u{i}=true" for i, _ in us) + " ")
        if st.get("acc_lech"):
            w("Accounts: 2")
            w("Now: 50195312 (2027-01-02 08:32:57)")
            w("Sync Status")
            sys.exit(0)
        tot = sum(int(u.get("acc", 0)) for _, u in us)
        w("Accounts: %d" % tot)
        w("Now: 50195312 (2027-01-02 08:32:57)")
        w("Sync Status")
        for i, u in us:
            for k_ in range(int(u.get("acc", 0))):
                w("Account a%d u%s com.google" % (k_, i))
                w("=======================================================================")
    elif a and a[0] == "account":
        for i, u in sorted(U.items(), key=lambda x: int(x[0])):
            print("User UserInfo{%s:%s:%x}:" % (i, u["name"], u["flags"]))
            print("  ")
            print("  AccountId, Action_Type, timestamp, UID, TableName, Key")
            print("  Accounts History")
            print("  -1,action_called_account_remove,2027-01-02 00:20:41,10180,accounts,0")
            if int(u.get("acc", 0)) > 0:
                print("  1,action_account_add,2027-01-02 08:36:26,10257,accounts,1")
            print("  ")
            print("  Active Sessions: 0")
            print("  ")
            print("  RegisteredServicesCache: 2 services")
    elif a and a[0] == "activity":
        if st.get("front") is not None:
            print(f" ResumedActivity:ActivityRecord{{abc u{st['front']} com.android.chrome/.Main t5}}")
            print(f"  ResumedActivity: ActivityRecord{{abc u{st['front']} com.android.chrome/.Main t5}}")
elif me == "service":
    if st.get("svc_bad"): print("Result: Parcel(00000000 00000000   '........')"); sys.exit(0)
    v = a[3:]; n = int(v[7]); rest = v[8:]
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
        if t and us != "0" and st.get("pm_weird"):
            print(st["pm_weird"]); sys.exit(0)
        if t and us != "0" and str(us) in (st.get("flap") or {}):
            cnt = int(st.setdefault("flap_n", {}).get(str(us), 0)) + 1
            st["flap_n"][str(us)] = cnt; save()
            if cnt == 1: sys.exit(0)                  # lần đọc 1 rỗng, lần 2 mới có app
            L = list(st["flap"][str(us)])
        else:
            L = st["off"] if d and us == "0" else [] if d else u["pkgs"] if t else ([] if st.get("sys_empty") else u["pkgs"] + u["sys"])
        [print("package:" + x) for x in L if not f or f[0] in x]
    elif k == "path":
        if a[0] in U["0"]["pkgs"]: print("package:/data/app/x/base.apk")
        else: sys.exit(1)
    elif k == "install-existing":
        us = opt("--user"); u = U[us]
        if root: print(f"Package {a[0]} installed for user: {us}"); sys.exit(0)
        if str(us) in (st.get("fail_inst") or []):
            print(f"Failure [INSTALL_FAILED_USER_RESTRICTED for {us}]"); sys.exit(1)
        if a[0] not in u["pkgs"]: u["pkgs"].append(a[0]); save()
        print(f"Package {a[0]} installed for user: {us}")
    elif k == "uninstall":
        us = opt("--user"); u = U[us]
        if root: print("Failure [DELETE_FAILED_USER_RESTRICTED]"); sys.exit(1)
        if a[0] in u["pkgs"]: u["pkgs"].remove(a[0]); save(); print("Success")
        else: print(f"Failure [not installed for {us}]")
    elif k == "create-user":
        print("Success: created user id " + new(a[-1], 0x20))
    elif k == "remove-user":
        U.pop(a[0], None); knox(); save(); print("Success: removed user")
elif me == "su":
    uid = "0"
    if a and a[0].isdigit(): uid = a.pop(0)
    assert a[0] == "-c"; import subprocess
    sys.exit(subprocess.run([os.environ["CBF_SH"], "-c", a[1]], env=dict(os.environ, CBF_UID=uid)).returncode)
'''


def hs(name, flags=0x60000030, run=True, pkgs=(), acc=0):
    return {"name": name, "flags": flags, "run": run, "pkgs": list(pkgs), "sys": ["com.android.chrome", "com.android.vending"], "acc": acc}


class May:
    def __init__(self, users=None, **kw):
        self.d = tempfile.mkdtemp(prefix="cb167_"); self.bin = os.path.join(self.d, "bin"); os.makedirs(self.bin)
        os.makedirs(os.path.join(self.d, "r", "data", "local", "tmp")); os.makedirs(os.path.join(self.d, "r", "data", "user"))
        self.st = {"next": 10, "prop": {"ro.build.version.sdk": "29", "ro.build.version.sem": "2903"}, "off": ["com.facebook.katana"],
                   "sys": ["com.google.android.gms", "com.android.vending", "com.android.chrome", "com.android.settings"],
                   "users": {"0": {"name": "Chủ sở hữu", "flags": 0x13, "run": True, "pkgs": [G, G2], "sys": ["com.android.settings"], "acc": 1}}}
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

    def sh_run(self, body):
        src = os.path.join(self.d, "s.sh")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(body.replace("sleep 1;", "sleep 0.05;").replace("sleep 1\n", "sleep 0.05\n").replace("sleep 2;", "sleep 0.05;"))
        env = dict(os.environ, CBF=self.d, CBF_SH=SH, CBC_ROOT=self.d.replace(os.sep, "/") + "/r", PYTHONUTF8="1", PYTHONIOENCODING="utf-8", MSYS_NO_PATHCONV="1", MSYS2_ARG_CONV_EXCL="*")
        pre = f'PATH="$(cygpath -u "{self.bin}" 2>/dev/null || echo "{self.bin}"):$PATH"; export PATH; exec "{SH.replace(os.sep, "/")}" "{src.replace(os.sep, "/")}"'
        r = subprocess.run([SH, "-c", pre], env=env, capture_output=True, timeout=120)
        self.raw = (r.stdout + r.stderr).decode("utf-8", "replace"); self.load()
        return self.raw

    def run(self, *a):
        return RC.parse(self.sh_run(RC.script(*a)))

    def xoa(self): shutil.rmtree(self.d, ignore_errors=True)


if not SH:
    ck("có sh để chạy script", False, "không tìm thấy sh / bash")
else:
    KQ = {}
    def chay(ten, fn):
        try: fn()
        except Exception as e: KQ[ten] = e

    def c_a():
        m = May({"10": hs("CloneTab"), "11": hs("CloneTab2"), "12": hs("CloneTab3")}, next=13)
        KQ["a"] = (m, m.run("clean"))

    def c_b():
        m = May({"10": hs("CloneTab", pkgs=(G,))}, next=11)
        KQ["b"] = (m, m.run("clean"))

    def c_c1():
        m = May({"10": hs("CloneTab", acc=1)}, next=11)
        KQ["c1"] = (m, m.run("clean"))

    def c_c2():
        m = May({"10": hs("CloneTab")}, next=11, acc_bad=True)
        KQ["c2"] = (m, m.run("clean"))

    def c_c3():
        m = May({"10": hs("CloneTab")}, next=11)
        m.st["users"]["0"]["acc"] = 2; m.save()
        KQ["c3"] = (m, m.run("clean"))

    def c_c4():
        m = May({"10": hs("CloneTab")}, next=11, acc_lech=True)
        KQ["c4"] = (m, m.run("clean"))

    def c_c5():
        m = May({"10": hs("CloneTab", acc=0), "11": hs("CloneTab2", acc=1), "110": hs("CloneTab3", acc=1)}, next=111)
        KQ["c5"] = (m, m.run("clean"))

    def c_c6():
        m = May({"10": hs("CloneTab")}, next=11, crlf=True)
        m.st["users"]["0"]["acc"] = 2; m.save()
        KQ["c6"] = (m, m.run("clean"))

    def c_d1():
        m = May({"10": hs("CloneTab")}, next=11, pm_weird="cmd: Can't find service: package")
        KQ["d1"] = (m, m.run("clean"))

    def c_d2():
        m = May({"10": hs("CloneTab")}, next=11, sys_empty=True)
        KQ["d2"] = (m, m.run("clean"))

    def c_e():
        m = May({"10": hs("CloneTab")}, next=11, flap={"10": [G]})
        KQ["e"] = (m, m.run("clean"))

    def c_f():
        m = May({"10": hs("CloneTab")}, next=11)
        p = os.path.join(m.d, "r", "data", "user", "10", G, "files"); os.makedirs(p)
        open(os.path.join(p, "save.dat"), "w").write("1")
        KQ["f"] = (m, m.run("clean"))

    def c_g():
        m = May({"10": hs("CloneTab")}, next=11, front=10)
        KQ["g"] = (m, m.run("clean"))

    def c_h():
        m = May({"10": hs("CloneTab", 0x40000020, run=False, pkgs=()), "11": hs("CloneTab2", 0x40000020, run=False, pkgs=(G,))}, next=12)
        KQ["h"] = (m, m.run("fix"))

    def c_i1():
        m = May(fail_inst=["11"])
        KQ["i1"] = (m, m.run("make", 2, G))

    def c_i2():
        m = May({"10": hs("CloneTab", 0x60000030, run=True, pkgs=())}, next=11)
        KQ["i2"] = (m, m.run("make", 1, G))

    def c_j1():
        m = May({"10": hs("CloneTab", pkgs=(G,)), "11": hs("CloneTab2", pkgs=())}, next=12)
        KQ["j1"] = (m, m.run("dropall"))

    def c_j2():
        m = May({"10": hs("CloneTab", pkgs=(G, G2)), "11": hs("CloneTab2", pkgs=(G,))}, next=12)
        KQ["j2"] = (m, m.run("drop", 1, G))

    def c_l1():
        m = May({"10": hs("CloneTab", pkgs=(G,)), "11": hs("CloneTab2", pkgs=())}, next=12)
        KQ["l1"] = (m, m.sh_run(RC.IDLE2_SH))

    def c_l2():
        m = May()
        KQ["l2"] = (m, m.sh_run(RC.IDLE2_SH))

    fns = (c_a, c_b, c_c1, c_c2, c_c3, c_c4, c_c5, c_c6, c_d1, c_d2, c_e, c_f, c_g, c_h, c_i1, c_i2, c_j1, c_j2, c_l1, c_l2)
    ths = [threading.Thread(target=chay, args=(f.__name__, f)) for f in fns]
    for t in ths: t.start()
    for t in ths: t.join()
    for k, v in KQ.items():
        if isinstance(v, Exception): ck("chạy " + k, False, repr(v))

    print("a-g. clean")
    m, r = KQ["a"]
    ck("a. 3 hồ sơ rỗng đang chạy → bỏ cả 3 (gone=3), user 0 còn nguyên", r["ok"] and r["gone"] == 3 and list(m.st["users"]) == ["0"] and m.st["users"]["0"]["pkgs"] == [G, G2], (r, m.raw))
    m, r = KQ["b"]
    ck("b. hồ sơ còn app khách → ở lại, không gọi remove-user", r["ok"] and r["gone"] == 0 and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.log()))
    m, r = KQ["c1"]
    ck("c1. hồ sơ rỗng có 1 tài khoản → KEEP lý do tk, ở lại", r["ok"] and r["keep"] == 1 and r["gone"] == 0 and "KEEP 10 tk" in m.raw and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["c2"]
    ck("c2. dumpsys content không đọc được → KEEP lý do tk, ở lại", r["ok"] and r["keep"] == 1 and r["gone"] == 0 and "KEEP 10 tk" in m.raw and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["c3"]
    ck("c3. chỉ máy chính (u0) có 2 tài khoản, hồ sơ 10 rỗng → vẫn GONE 10", r["ok"] and r["gone"] == 1 and r["keep"] == 0 and "10" not in m.st["users"], (r, m.raw))
    m, r = KQ["c4"]
    ck("c4. tổng nói 2 mà không có dòng Account nào (acc_lech) → KEEP lý do tk", r["ok"] and r["keep"] == 1 and r["gone"] == 0 and "KEEP 10 tk" in m.raw and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["c5"]
    ck("c5. tài khoản u110/u11 không nhầm với u10 → bỏ 10, giữ 11 và 110", r["ok"] and r["gone"] == 1 and r["keep"] == 2 and "10" not in m.st["users"] and "11" in m.st["users"] and "110" in m.st["users"] and "KEEP 11 tk" in m.raw and "KEEP 110 tk" in m.raw, (r, m.raw))
    m, r = KQ["c6"]
    ck("c6. đầu ra dumpsys content có \\r\\n → vẫn đúng như c3 (GONE 10)", r["ok"] and r["gone"] == 1 and r["keep"] == 0 and "10" not in m.st["users"], (r, m.raw))
    m, r = KQ["d1"]
    ck("d1. pm trả chữ lạ → không xoá", r["ok"] and r["gone"] == 0 and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["d2"]
    ck("d2. rỗng cả danh sách app hệ thống → không xoá", r["ok"] and r["gone"] == 0 and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["e"]
    ck("e. lần đọc 1 rỗng, lần 2 có app → không xoá", r["ok"] and r["gone"] == 0 and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["f"]
    ck("f. còn tệp trong data/user/10/<gói khách> → không xoá", r["ok"] and r["gone"] == 0 and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))
    m, r = KQ["g"]
    ck("g. app của hồ sơ đang đứng trên cùng → KEEP lý do xem, ở lại", r["ok"] and r["keep"] == 1 and r["gone"] == 0 and "KEEP 10 xem" in m.raw and "10" in m.st["users"] and "remove-user" not in m.log(), (r, m.raw))

    print("h-j. fix · make · dropall · drop")
    m, r = KQ["h"]
    ck("h. fix: hồ sơ rỗng kiểu cũ bị bỏ (không làm lại), hồ sơ có app vẫn chữa như trước",
       r["ok"] and r["gone"] == 1 and r["redo"] == 1 and r["made"] == 1 and "10" not in m.st["users"]
       and len(r["users"]) == 1 and r["users"][0]["name"] == "CloneTab2" and r["users"][0]["new"] and r["users"][0]["run"], (r, m.raw))
    # thêm kiểm riêng: chỉ có 1 hồ sơ rỗng kiểu cũ → redo=0, made=0
    m_h0 = May({"10": hs("CloneTab", 0x40000020, run=False, pkgs=())}, next=11); r_h0 = m_h0.run("fix")
    ck("h2. fix chỉ có hồ sơ rỗng kiểu cũ → gone=1, redo=0, made=0", r_h0["ok"] and r_h0["gone"] == 1 and r_h0["redo"] == 0 and r_h0["made"] == 0 and list(m_h0.st["users"]) == ["0"], (r_h0, m_h0.raw))
    m_h0.xoa()

    m, r = KQ["i1"]
    ck("i1. make: cài hồ sơ 2 thất bại → hồ sơ 2 bị bỏ, hồ sơ 1 còn", r["ok"] and r["done"] == 1 and r["gone"] == 1 and "11" not in m.st["users"] and "10" in m.st["users"] and G in m.st["users"]["10"]["pkgs"], (r, m.raw))
    m, r = KQ["i2"]
    ck("i2. make khi có sẵn 1 hồ sơ rỗng → dùng lại, không tạo thừa", r["ok"] and r["done"] == 1 and r["made"] == 0 and r["gone"] == 0 and list(m.st["users"]) == ["0", "10"] and G in m.st["users"]["10"]["pkgs"], (r, m.raw))
    m, r = KQ["j1"]
    ck("j1. dropall → bỏ hết kể cả hồ sơ có app, giữ user 0", r["ok"] and r["gone"] == 2 and list(m.st["users"]) == ["0"], (r, m.raw))
    m, r = KQ["j2"]
    ck("j2. drop như cũ: hồ sơ trống bị xoá, hồ sơ còn app khác ở lại", r["ok"] and r["gone"] == 1 and "11" not in m.st["users"] and m.st["users"]["10"]["pkgs"] == [G2], (r, m.raw))

    print("l. IDLE2_SH chạy thật bằng sh")
    m, raw = KQ["l1"]
    ck("l1. 2 hồ sơ (1 có app, 1 rỗng) → empties=[11] và need_fix=False", RC.empties(raw) == [11] and not RC.need_fix(raw), raw)
    m, raw = KQ["l2"]
    pm_calls = [l for l in m.log().splitlines() if " pm " in l]
    ck("l2. không có clone → chỉ 1 lần gọi pm", RC.empties(raw) == [] and len(pm_calls) == 1, (raw, pm_calls))

    for v in KQ.values():
        if isinstance(v, tuple): v[0].xoa()

print("m. real_api")
home = tempfile.mkdtemp(prefix="cb_167_api_"); os.makedirs(os.path.join(home, "logs"), exist_ok=True)
with open(os.path.join(home, "cloudphone.conf"), "w") as f:
    f.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\nEMU=none\n")
_env = {k: os.environ.get(k) for k in ("HOME", "CB_HOME", "USERPROFILE")}
os.environ.update(HOME=home, CB_HOME=home, USERPROFILE=home)
A = load("real_api_0201r2", "realphone/real_api.py")
A.realclone = RC
SR = A.RealSerial("192.0.2.10:5555")
LOG = []
TT = {"cap": "CB_CLONE_OK", "idle": "\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 0\nCBC_L\n", "ret": "CBC_BEGIN\nGONE 10\nCBC_END\n"}


def sh_gia(port, cmd, timeout=60):
    LOG.append(cmd)
    if cmd == RC.CAP_SH: o = TT["cap"]
    elif cmd in (RC.IDLE_SH, RC.IDLE2_SH): o = TT["idle"]
    elif cmd.startswith("su -c 'sh -c"): o = TT["ret"]
    else: o = ""
    return types.SimpleNamespace(stdout=o.encode(), stderr=b"", returncode=0)


A.shell = sh_gia
A.adb = lambda port, args, timeout=60: types.SimpleNamespace(stdout=b"Success\n", stderr=b"", returncode=0)
A.whoami = lambda tok: {"uid": "u1", "admin": False}
A.maint = lambda: {"maint": False}
A.clone_counts = lambda port: (200, {"profile": True, "counts": {}})


def call_api(method, act, port, body=None):
    A.phone_of = lambda me, pid: {"id": pid, "status": "active", "port": port, "real_device": "rd1" if isinstance(port, A.RealSerial) else None, "ram": 0 if isinstance(port, A.RealSerial) else 6, "container": "c1"}
    res = {}
    h = object.__new__(A.H)
    h.command = method
    h.path = f"/cpapi/11111111-1111-1111-1111-111111111111/{act}"
    h.headers = {"Authorization": "Bearer tok"}
    h.jbody = lambda: dict(body or {})
    h.send_json = lambda code, obj: res.update(code=code, obj=obj)
    h.api()
    return res["code"], res["obj"]


# m1. real_clone_wake(rong=False) không đọc IDLE2_SH; rong=True đọc IDLE2_SH và chạy fix khi chỉ có hồ sơ rỗng
LOG.clear()
w_f = A.real_clone_wake(SR, wait=5, rong=False)
ck("m1. real_clone_wake(rong=False) chỉ đọc IDLE_SH, không đọc IDLE2_SH, không chạy fix khi chỉ rỗng",
   w_f is False and RC.IDLE_SH in LOG and RC.IDLE2_SH not in LOG and not any(x.startswith("su -c 'sh -c") for x in LOG), LOG)
LOG.clear()
w_t = A.real_clone_wake(SR, wait=5, rong=True)
ck("m2. real_clone_wake(rong=True) đọc IDLE2_SH và chữa khi có hồ sơ rỗng",
   w_t is True and RC.IDLE2_SH in LOG and any("DO=fix;" in decode_cmd(x) for x in LOG), LOG)

# m3. uninstall trên máy thật → gửi clean khi có hồ sơ rỗng, không gửi khi không có
LOG.clear(); TT["idle"] = "\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 0\nCBC_L\n"
c_u, j_u = call_api("POST", "uninstall", SR, {"pkg": G})
t0 = time.time()
while time.time() - t0 < 2.0 and not any("DO=clean;" in decode_cmd(x) for x in LOG):
    time.sleep(0.02)
ck("m3. uninstall máy thật có hồ sơ rỗng → trả 200 và nền gửi lệnh clean", c_u == 200 and any("DO=clean;" in decode_cmd(x) for x in LOG), (c_u, LOG))

LOG.clear(); TT["idle"] = "\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 1\nCBC_L\n"
c_u2, _ = call_api("POST", "uninstall", SR, {"pkg": G})
t0 = time.time()
while time.time() - t0 < 1.0 and RC.IDLE2_SH not in LOG:
    time.sleep(0.02)
time.sleep(0.05)
ck("m4. uninstall máy thật không có hồ sơ rỗng → không gửi lệnh clean", c_u2 == 200 and RC.IDLE2_SH in LOG and not any(x.startswith("su -c 'sh -c") for x in LOG), LOG)

# m5. GET clone có rmall trên máy thật real_clone_cap > 0, không có trên máy khác
LOG.clear()
c_g1, j_g1 = call_api("GET", "clone", SR)
c_g2, j_g2 = call_api("GET", "clone", 5555)
ck("m5. GET clone có rmall=True trên máy thật hỗ trợ, máy khác không có khoá rmall", c_g1 == 200 and j_g1.get("rmall") is True and c_g2 == 200 and "rmall" not in j_g2, (j_g1, j_g2))

# m6. POST clone remove_all (không cần pkg)
LOG.clear(); TT["ret"] = "CBC_BEGIN\nGONE 10\nCBC_END\n"
c_ra, j_ra = call_api("POST", "clone", SR, {"remove_all": True})
ck("m6. POST remove_all → 200 + gọi dropall (không cần pkg)", c_ra == 200 and j_ra.get("ok") and any("DO=dropall;" in decode_cmd(x) for x in LOG), (c_ra, j_ra))
TT["ret"] = "CBC_BEGIN\nCBC_BUSY\n"
c_rb, j_rb = call_api("POST", "clone", SR, {"remove_all": True})
ck("m7. POST remove_all khi bận → 409 REAL_CLONE_BUSY", c_rb == 409 and j_rb.get("error") == A.REAL_CLONE_BUSY, (c_rb, j_rb))
TT["ret"] = "CBC_BEGIN\n"
c_re, j_re = call_api("POST", "clone", SR, {"remove_all": True})
ck("m8. POST remove_all chưa xong → 500", c_re == 500 and "Chưa xoá được" in j_re.get("error", ""), (c_re, j_re))
c_ru, j_ru = call_api("POST", "clone", "127.0.0.1:5555", {"remove_all": True})
ck("m9. POST remove_all trên máy không hỗ trợ → 400", c_ru == 400 and "chưa hỗ trợ" in j_ru.get("error", ""), (c_ru, j_ru))

for k, v in _env.items():
    if v is None: os.environ.pop(k, None)
    else: os.environ[k] = v
shutil.rmtree(home, ignore_errors=True)

print("n. real_clone_heal")
D = rd("realphone/real_daemon.py")
fn = D[D.index("def real_clone_heal("):D.index("def real_guard_job(")]
GOI = []; T_NOW = [100000.0]
X = {"u": "\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 0", "cap": "CB_CLONE_OK", "ret": "CBC_BEGIN\nGONE 10\nCBC_END", "xem": True}


def adb_gia(sr, *a, timeout=20):
    GOI.append(a[1]); c = a[1]
    return 0, (X["u"] + "\nCBC_L" if c in (RC.IDLE_SH, RC.IDLE2_SH) else X["cap"] if c == RC.CAP_SH else X["ret"]), ""


ns = {"_rl": {}, "time": types.SimpleNamespace(time=lambda: T_NOW[0]), "REAL_CLONE": True, "real_adb": adb_gia, "_real_viewed": lambda sr, g=300: X["xem"], "real_short": lambda s: s[-4:]}
exec(compile(fn, "heal", "exec"), ns); heal = ns["real_clone_heal"]

GOI.clear()
r1 = heal({}, "s1")
ck("n1. chỉ rỗng + khách đang xem → vẫn dọn ngay bằng clean", r1 and r1["ok"] and r1["gone"] == 1 and any("DO=clean;" in decode_cmd(x) for x in GOI), (r1, GOI))

X["ret"] = "CBC_BEGIN\nKEEP 10\nUSER 10 CloneTab 60000030 1\nCBC_END"
GOI.clear(); r2 = heal({}, "s2")
GOI.clear(); r2b = heal({}, "s2")
T_NOW[0] += 6 * 3600 + 1
GOI.clear(); r2c = heal({}, "s2")
ck("n2. có KEEP → 6 giờ sau mới thử lại",
   r2 and r2["keep"] == 1 and r2b is None and r2c and r2c["keep"] == 1 and any("DO=clean;" in decode_cmd(x) for x in GOI), (r2, r2b, r2c))

X["u"] = "\tUserInfo{10:CloneTab:40000020}\nCBC_N 10 1"
X["ret"] = "CBC_BEGIN\nREDO 10 11 CloneTab\nUSER 11 CloneTab 60000030 1\nCBC_END"
GOI.clear(); d1, d2, d3 = heal({}, "s3"), heal({}, "s3"), heal({}, "s3")
ck("n3. có hồ sơ chưa chạy + khách đang xem → vẫn dời 2 lượt rồi mới chữa bằng fix",
   d1 is None and d2 is None and d3 and d3["ok"] and any("DO=fix;" in decode_cmd(x) for x in GOI), (d1, d2, d3))

X["u"] = "\tUserInfo{10:CloneTab:60000030} running\nCBC_N 10 0"
X["ret"] = "CBC_BEGIN\nUSER 10 CloneTab 60000030 1\nCBC_END"
GOI.clear(); r4a = heal({}, "s4")
T_NOW[0] += 600
GOI.clear(); r4b = heal({}, "s4"); g4b = list(GOI)
T_NOW[0] += 6 * 3600
GOI.clear(); r4c = heal({}, "s4")
ck("n4. không app nhưng còn tệp dữ liệu (gone=0) → lượt 2 (10 phút sau) không gọi clean, quá 6 giờ mới thử lại",
   r4a and r4a["ok"] and r4a["gone"] == 0 and r4a["keep"] == 0
   and r4b is None and not any("DO=clean;" in decode_cmd(x) for x in g4b)
   and r4c and r4c["ok"] and any("DO=clean;" in decode_cmd(x) for x in GOI), (r4a, r4b, g4b, r4c, GOI))

print("o. sua-may-that.py & không đụng Cloud Phone")
sua = load("sua_mt_0201r2", "realphone/sua-may-that.py")
ck("o1. VER in (02/01r2, 02/01r3) & cb-gen >= 2027010202",
   sua.VER in ("02/01r2", "02/01r3", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "03/01r1")
   and all(sua.gen_of(open(os.path.join(ROOT, p), "rb").read()) >= 2027010202
           for p in ("realphone/realclone.py", "realphone/real_api.py", "realphone/real_daemon.py", "realphone/sua-may-that.py")),
   sua.VER)
ck("o2. MUST đủ dấu #167",
   all(x in sua.MUST["realclone.py"] for x in ("def empties(", "sweep() {"))
   and "def real_clone_sweep(" in sua.MUST["cpapi.py"])
ck("o3. FILES realclone đúng 02.01v3", any(f[1] == "realclone.py" and f[2] == 'REALCLONE_VER = "02.01v3"' for f in sua.FILES))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

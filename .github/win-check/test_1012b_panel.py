# -*- coding: utf-8 -*-
"""10/12b — bảng CloudBlue mở bằng QUYỀN THƯỜNG → tự chuyển sang bảng Admin (tác vụ BlueRoblox quyền cao nhất).

   10/12 win6: bảng mở bằng bấm đúp (quyền thường) trong khi trình phát hình cũ chạy Admin còn giữ cổng 8194 → bảng không tắt được
   (bluestream mới bật lại hỏng mỗi 15 giây), cloudphoned con của bảng cũng quyền thường → VPS trung chuyển "cần quyền Admin",
   tự cập nhật hỏng, MuMu lẫn quyền không tự sửa được. Nay bảng quyền thường nhả khoá 1 bảng → schtasks /run BlueRoblox (không hỏi UAC)
   → thấy bảng mới thì thoát; tác vụ không lên → lấy lại khoá chạy như cũ.
"""
import ast, json, os, re, sys, tempfile, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])
def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")
PAN = rd("windows", "panel.py")
PM = ast.parse(PAN)
def fn(name):
    f = next(n for n in PM.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(PAN, f)
def const(name):
    for n in PM.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return ast.get_source_segment(PAN, n)
    raise KeyError(name)

print("1. handoff_admin")
TMP = tempfile.mkdtemp()
class Lock:
    def __init__(self): self.closed = False
    def close(self): self.closed = True
class R:
    def __init__(self, rc, out=b"", err=b""): self.returncode, self.stdout, self.stderr = rc, out, err
XML_HI = ('<?xml version="1.0" encoding="UTF-16"?><Task><Principals><Principal><RunLevel>HighestAvailable</RunLevel>'
          '</Principal></Principals></Task>').encode("utf-16")
XML_LO = '<?xml version="1.0"?><Task><Principals><Principal><RunLevel>LeastPrivilege</RunLevel></Principal></Principals></Task>'.encode("utf-16")

def env(admin=False, mc=False, xml=XML_HI, qrc=0, qerr=b"", run_rc=0, succ_after=1, mark=None, noelev=""):
    calls = []
    st = {"n": 0}
    def run(cmd, **kw):
        calls.append(cmd)
        if cmd[:2] == ["schtasks", "/query"]: return R(qrc, xml if qrc == 0 else b"", qerr)
        if cmd[:2] == ["schtasks", "/run"]: return R(run_rc)
        return R(1)
    def cmd_pids(rx):
        st["n"] += 1
        return [4242] if succ_after is not None and st["n"] >= succ_after else []
    T = [1000.0]
    def sleep(s): T[0] += s
    g = {"os": types.SimpleNamespace(name="nt", getpid=lambda: 77, environ={"CB_NO_ELEVATE": noelev}, path=os.path),
         "json": json, "subprocess": types.SimpleNamespace(run=run), "NOWIN": 0,
         "time": types.SimpleNamespace(time=lambda: T[0], sleep=sleep),
         "is_admin": lambda: admin, "may_chinh": lambda: mc, "cmd_pids": cmd_pids, "LOGS": TMP}
    exec(compile(const("ELEV_MARK"), "c", "exec"), g)
    exec(compile(const("TASK_NAME"), "c", "exec"), g)
    if os.path.exists(g["ELEV_MARK"]): os.remove(g["ELEV_MARK"])
    if mark is not None:
        with open(g["ELEV_MARK"], "w", encoding="utf-8") as fh: json.dump({"t": mark}, fh)
    exec(compile(fn("_task_highest"), "f", "exec"), g)
    exec(compile(fn("handoff_admin"), "f", "exec"), g)
    return g, calls

g, calls = env()
lk = Lock(); r = g["handoff_admin"](lk)
ck("quyền thường + tác vụ quyền cao nhất + bảng mới lên → True (bản này thoát)", r is True, (r, calls))
ck("… nhả khoá 1 bảng TRƯỚC khi chạy tác vụ (bảng Admin giữ được khoá)", lk.closed)
ck("… chạy đúng schtasks /run /tn BlueRoblox", ["schtasks", "/run", "/tn", "BlueRoblox"] in calls, calls)
ck("… ghi dấu lần chuyển (logs/bang-nang-quyen.json)", os.path.isfile(g["ELEV_MARK"]) and json.load(open(g["ELEV_MARK"]))["t"] == 1000.0)

g, calls = env(admin=True); lk = Lock()
ck("đã Admin → không làm gì (giữ khoá, không gọi schtasks)", g["handoff_admin"](lk) is False and not lk.closed and not calls, calls)
g, calls = env(mc=True); lk = Lock()
ck("máy chính (MAY_CHINH=1) → không làm gì", g["handoff_admin"](lk) is False and not lk.closed and not calls)
g, calls = env(noelev="1"); lk = Lock()
ck("CB_NO_ELEVATE=1 → không làm gì", g["handoff_admin"](lk) is False and not lk.closed and not calls)
g, calls = env(mark=1000.0 - 60); lk = Lock()
ck("vừa chuyển < 2 phút mà vẫn quyền thường (tác vụ không chạy Admin) → không chuyển nữa (không vòng lặp)",
   g["handoff_admin"](lk) is False and not lk.closed and not calls, calls)
g, calls = env(mark=1000.0 - 600); lk = Lock()
ck("dấu cũ (> 2 phút) → vẫn chuyển", g["handoff_admin"](lk) is True and lk.closed)
g, calls = env(xml=XML_LO); lk = Lock()
ck("tác vụ BlueRoblox chạy quyền thường → không chuyển (giữ khoá)", g["handoff_admin"](lk) is False and not lk.closed
   and not any(c[:2] == ["schtasks", "/run"] for c in calls), calls)
g, calls = env(qrc=1, qerr=b"ERROR: The system cannot find the file specified."); lk = Lock()
ck("chưa có tác vụ BlueRoblox → không chuyển", g["handoff_admin"](lk) is False and not lk.closed)
g, calls = env(qrc=1, qerr=b"ERROR: Access is denied."); lk = Lock()
ck("không đọc được tác vụ (bị từ chối) → vẫn thử chạy tác vụ (cách mở Admin không hỏi UAC)", g["handoff_admin"](lk) is True
   and any(c[:2] == ["schtasks", "/run"] for c in calls))
g, calls = env(run_rc=1); lk = Lock()
ck("schtasks /run lỗi → False, khoá đã nhả (bản này tự lấy lại khoá)", g["handoff_admin"](lk) is False and lk.closed)
g, calls = env(succ_after=None); lk = Lock()
ck("tác vụ chạy mà 25 giây không thấy bảng mới → False (chạy tiếp như cũ)", g["handoff_admin"](lk) is False and lk.closed)
g, _ = env()
ck("_task_highest đọc XML UTF-16: cao nhất → True · thường → False",
   g["_task_highest"]() is True and env(xml=XML_LO)[0]["_task_highest"]() is False)

print("2. nối vào lúc mở bảng")
M = PAN[PAN.index('if __name__ == "__main__":'):]
i_bind = M.index('_lock.bind(("127.0.0.1", 47123))'); i_h = M.index("if handoff_admin(_lock): sys.exit(0)"); i_app = M.index("App(auto=")
ck("khoá 1 bảng → handoff_admin → App (đúng thứ tự)", i_bind < i_h < i_app)
ck("không chuyển được mà khoá đã nhả → lấy lại khoá; bảng mới lên muộn giữ khoá → thoát",
   "if _lock.fileno() == -1:" in M and "except OSError: sys.exit(0)" in M[i_h:i_app])
ck("bảng mới phát hiện bằng tiến trình panel.py khác (không thử bind khoá — tránh giành khoá của bảng Admin đang lên)",
   'cmd_pids(r"panel\\.py")' in fn("handoff_admin") and "bind(" not in fn("handoff_admin"))
ck("tác vụ BlueRoblox do bảng tạo: Interactive + Highest (chạy trong phiên đang đăng nhập, hiện cửa sổ)",
   "-LogonType Interactive -RunLevel Highest" in PAN and "Register-ScheduledTask -TaskName 'BlueRoblox'" in PAN)

print("3. phát hành")
m = re.search(r"# cb-gen: (\d+)", PAN)
ck("panel.py cb-gen ≥ 2026121002 (máy chủ cài bản mới)", m and int(m.group(1)) >= 2026121002, m and m.group(1))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca vẫn cài panel.py (dấu PANEL_SUB có trong file)", '("windows/panel.py", "panel.py", \'PANEL_SUB = "30/11e"\', "panel")' in SUA
   and 'PANEL_SUB = "30/11e"' in PAN)
ck("sua-tat-ca: MUST của panel.py có handoff_admin", re.search(r'"panel\.py": \([^)]*"def handoff_admin\("', SUA))
ck("guard check.py: MUST của panel.py có handoff_admin", re.search(r'"windows/panel\.py": \([^)]*"def handoff_admin\("', rd(".github", "guard", "check.py")))

print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)

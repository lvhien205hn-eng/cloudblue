# -*- coding: utf-8 -*-
"""05/12 · app PC › Công cụ › thẻ Root: nút "⌨ Root cho Termux (1 chạm)" (giống web play.html + app Android).
   Chưa có Termux → POST store {id:termux} → chờ job → đọc lại rootcfg → POST rootcfg {on:true, apps:+termux (+api/boot/widget đã cài)}.
   Lỗi 403 (chủ shop tạm chặn root máy thật) → báo lỗi, mở khoá nút. Máy Magisk (máy thật) không hiện cảnh báo SELinux.
   Chạy không cần màn hình:  python test_pc_termux.py <thư mục pc-client>"""
import json, os, sys, tempfile, threading
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
d = tempfile.mkdtemp(); os.environ["APPDATA"] = d; os.environ["HOME"] = d
os.makedirs(os.path.join(d, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(d, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f: json.dump({"lang": "vi"}, _f)
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import bluepc as B
import bluepc_en as EN

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:500])

class Thr:                                   # chạy luồng nền ngay (đồng bộ) để kiểm thứ tự
    def __init__(self, target=None, daemon=None): self.t = target
    def start(self): self.t()
B.threading = type("T", (), {"Thread": Thr, "Lock": threading.Lock})

class Btn:
    def __init__(self): self.state = "disabled"
    def config(self, **k): self.state = k.get("state", self.state)

class CP:
    def __init__(self, cfg, fail=None):
        self.cfg = cfg; self.calls = []; self.fail = fail
    def json(self, method, path, body=None, timeout=0):
        self.calls.append((method, path, body))
        if self.fail and path == self.fail[0] and method == self.fail[1]: raise B.ApiError(403, self.fail[2])
        if path == "store": self.cfg["installed"] = list(self.cfg.get("installed") or []) + ["com.termux"]; return {"job": "j1"}
        if path == "rootcfg" and method == "GET": return dict(self.cfg)
        if path == "rootcfg" and method == "POST": return {"job": "j2"}
        raise AssertionError(path)
    def wait_job(self, jid, on_msg=None): self.calls.append(("WAIT", jid, None)); return "Xong."

class AppStub:
    def ui(self, fn): fn()

def mk(cfg, fail=None):
    o = B.ToolsDlg.__new__(B.ToolsDlg)
    o.app = AppStub(); o.cp = CP(cfg, fail); o.rt_cfg = dict(cfg); o.jobs_on = set(); o.rt_msg = object(); o.rt_tx = Btn()
    o.said = []; o.say = lambda lbl, t, col=None: o.said.append(t); o.reloaded = []; o.load_root = lambda: o.reloaded.append(1)
    return o

print("1. chưa có Termux → cài qua Kho app rồi bật root")
o = mk({"on": False, "apps": ["com.roblox.client"], "installed": ["com.termux.api", "com.roblox.client"], "su": "magisk", "online": True})
o.termux_root()
seq = [(m, p) for m, p, _ in o.cp.calls]
ck("thứ tự: POST store → chờ job → GET rootcfg → POST rootcfg → chờ job",
   seq == [("POST", "store"), ("WAIT", "j1"), ("GET", "rootcfg"), ("POST", "rootcfg"), ("WAIT", "j2")], seq)
ck("store gửi đúng {id: termux}", o.cp.calls[0][2] == {"id": "termux"}, o.cp.calls[0])
body = o.cp.calls[3][2]
ck("rootcfg bật + giữ app cũ + com.termux + Termux:API đã cài (không thêm Boot/Widget chưa cài)",
   body == {"on": True, "apps": ["com.roblox.client", "com.termux", "com.termux.api"]}, body)
ck("báo ✅ + đọc lại thẻ Root + mở khoá nút", o.said[-1].startswith("✅ Termux đã có root") and o.reloaded and o.rt_tx.state == "normal"
   and not o.jobs_on, (o.said, o.rt_tx.state))

print("2. đã có Termux → không cài lại")
o = mk({"on": True, "apps": ["com.termux"], "installed": ["com.termux", "com.termux.widget"], "su": "magisk", "online": True})
o.termux_root()
seq = [(m, p) for m, p, _ in o.cp.calls]
ck("bỏ qua store · chỉ POST rootcfg", seq == [("POST", "rootcfg"), ("WAIT", "j2")], seq)
ck("apps không trùng + thêm Termux:Widget đã cài", o.cp.calls[0][2]["apps"] == ["com.termux", "com.termux.widget"], o.cp.calls[0][2])

print("3. 403 máy thật (chủ shop tạm chặn) → báo lỗi, mở khoá nút")
o = mk({"on": False, "apps": [], "installed": ["com.termux"], "su": "magisk", "online": True},
       fail=("rootcfg", "POST", "Máy thật: chủ shop đang tạm chặn quyền root cho khách — liên hệ CloudBlue để được mở."))
o.termux_root()
ck("hiện lời 403 · không báo ✅ · nút mở lại", o.said[-1].startswith("✗") and "tạm chặn" in o.said[-1] and not o.reloaded
   and o.rt_tx.state == "normal" and not o.jobs_on, (o.said, o.rt_tx.state))

print("4. chưa đọc được cấu hình / đang chạy việc khác → không làm gì")
o = mk({"on": False}); o.rt_cfg = None; o.termux_root()
ck("rt_cfg None → không gọi máy chủ", not o.cp.calls)
o = mk({"on": False}); o.jobs_on.add(o.rt_msg); o.termux_root()
ck("đang có việc → không gọi máy chủ", not o.cp.calls)

print("5. mã nguồn + bản dịch")
SRC = open(B.__file__, encoding="utf-8").read()
ck("thẻ Root có nút ⌨ Root cho Termux + rootfill mở khoá nút", '"⌨ Root cho Termux (1 chạm)", self.termux_root' in SRC
   and 'self.rt_tx.config(state="normal")' in SRC)
ck("cảnh báo SELinux bỏ qua khi su = magisk (máy thật)", 'j.get("selinux") == "Enforcing" and j.get("su") != "magisk"' in SRC)
for s in ("⌨ Root cho Termux (1 chạm)", "Đang làm Root cho Termux…", "Đang cài Termux (tải từ GitHub chính chủ)…",
          "Đang bật root cho Termux…", "✅ Termux đã có root — mở Termux gõ: su",
          "Tự cài Termux nếu máy chưa có → bật root → cho Termux (và Termux:API / Boot / Widget nếu đã cài) dùng lệnh su.",
          "🔓 Root toàn máy (1 chạm)", "  Mọi app được dùng root (tự đồng ý)", "Đang bật root toàn máy…",
          "Bấm Lưu để bật root toàn máy.", "Đang bật toàn máy — mọi app được dùng su",
          "✅ Đã bật root toàn máy — mọi app xin root được tự đồng ý (kể cả app cài sau)."):
    ck(f"có bản tiếng Anh: {s[:40]}", not EN.has_vi(EN.tr(s)), EN.tr(s))

print("6. 05/12 · F: Root toàn máy (1 chạm) — chỉ chạy khi GET rootcfg có khoá 'all'")
o = mk({"on": False, "all": False, "apps": [], "installed": ["com.termux"], "su": "magisk", "online": True})
o.rt_all_btn = Btn()
o.root_all()
seq = [(m, p) for m, p, _ in o.cp.calls]
ck("root_all() gửi POST rootcfg {on:true, all:true, apps:[]} → chờ job → báo ✅ + đọc lại",
   seq == [("POST", "rootcfg"), ("WAIT", "j2")]
   and o.cp.calls[0][2] == {"on": True, "all": True, "apps": []}
   and o.said[-1].startswith("✅ Đã bật root toàn máy") and o.reloaded
   and o.rt_all_btn.state == "normal" and o.rt_tx.state == "normal" and not o.jobs_on, (o.cp.calls, o.said, o.rt_all_btn.state))

o = mk({"on": False, "apps": [], "installed": ["com.termux"], "su": True, "online": True})
o.rt_all_btn = Btn()
o.root_all()
ck("máy ảo (không có khoá 'all') → root_all() không gọi máy chủ", not o.cp.calls)

o = mk({"on": False, "all": False, "apps": [], "installed": ["com.termux"], "su": "magisk", "online": True},
       fail=("rootcfg", "POST", "Máy thật: chủ shop đang tạm chặn quyền root cho khách — liên hệ CloudBlue để được mở."))
o.rt_all_btn = Btn()
o.root_all()
ck("root_all() bị 403 → báo lỗi, mở khoá nút", o.said[-1].startswith("✗") and "tạm chặn" in o.said[-1]
   and not o.reloaded and o.rt_all_btn.state == "normal" and not o.jobs_on, (o.said, o.rt_all_btn.state))

class _Var:
    def __init__(self, v): self.v = v
    def get(self): return self.v
o = mk({"on": False, "all": False, "apps": [], "installed": ["com.termux"], "su": "magisk", "online": True})
o.rt_on = _Var(True); o.rt_all = _Var(True); o.rt_vars = [("com.termux", _Var(False))]; o.win = None
o.save_root()
ck("save_root() khi tick 'Mọi app được dùng root' gửi {on:true, apps:[], all:true} không hỏi xác nhận trống app",
   o.cp.calls and o.cp.calls[0][2] == {"on": True, "apps": [], "all": True}, o.cp.calls)

ck("mã nguồn PC có nút 🔓 Root toàn máy (1 chạm) + ô chọn chỉ hiện khi 'all' in j",
   '"🔓 Root toàn máy (1 chạm)", self.root_all' in SRC
   and '"  Mọi app được dùng root (tự đồng ý)"' in SRC
   and 'has_all = "all" in j' in SRC)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

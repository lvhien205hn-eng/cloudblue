# -*- coding: utf-8 -*-
# bang-may-that.pyw — 08/12a · BẢNG MÁY CHỦ MÁY THẬT trên máy tính cá nhân (MAY_CHINH=1, EMU=none — ví dụ win90).
#   • Gộp 3 tab trong 1 cửa sổ: 🖥 Máy chủ & dịch vụ · 📱 Nhận diện & Cài máy (nhúng cai-may-that) · 💿 ROM & Root
#   • Bật / tắt / bật lại 3 dịch vụ (cpapi · cloudphoned · bluestream) + đường hầm Cloudflare, nhật ký ghi tiếp vào logs/<dịch vụ>.log
#   • Tự canh: dịch vụ nào chết thì tự bật lại (khi bảng đang mở, kể cả lúc thu nhỏ)
#   • Tự bật khi mở máy: lối tắt trong thư mục Startup của Windows (đăng nhập là bảng tự mở + tự bật dịch vụ)
#   • Máy thật cắm vào máy chủ này: CHỈ ADMIN THỬ (công tắc "Đang cho thuê máy thật" — settings.real_on, như web admin › 📱 Máy thật)
#   • Không tắt python / adb nào khác ngoài 3 dịch vụ của thư mục này. Không bao giờ in khoá bí mật.
import ctypes, importlib.machinery, importlib.util, json, os, re, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
import tkinter as tk
from tkinter import messagebox, ttk

VER = "08/12a"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(B, "logs")
STATE_F = os.path.join(LOGS, "bang-may-that.json")
ADB = os.path.join(B, "platform-tools", "adb.exe")
_vpy = os.path.join(B, "venv", "Scripts", "python.exe")
PY = _vpy if os.path.isfile(_vpy) else (os.path.join(os.path.dirname(sys.executable), "python.exe") if sys.executable.lower().endswith("pythonw.exe") else sys.executable)
PYW = os.path.join(os.path.dirname(PY), "pythonw.exe")
NOWIN = 0x08000000
STARTUP_LNK = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup", "CloudBlue May That.lnk")
DESKTOP_LNK_NAME = "CloudBlue Máy Thật.lnk"
# tên · tham số · mẫu khớp dòng lệnh · tên hiện · tệp nhật ký
SVCS = [
    ("cpapi", ["run.py", "cpapi.py"], r"run\.py\W+cpapi\.py\W*$", "Công cụ máy (cpapi)", "cpapi.log"),
    ("cloudphoned", ["run.py", "cloudphoned.py"], r"run\.py\W+cloudphoned\.py\W*$", "Nhận đơn + kho máy thật (cloudphoned)", "cloudphoned.log"),
    ("bluestream", ["bluestream.py"], r"bluestream\.py\W*$", "Phát hình cho khách (bluestream)", "bluestream.log"),
]
# 06/12: đường hầm Cloudflare (phoneNN / streamNN) chạy tay bằng cloudflared.exe + tệp khoá — tắt máy là mất, không ai bật lại → bảng lo luôn
#        (máy đã cài cloudflared thành dịch vụ Windows thì Windows tự lo → bỏ qua)
CF_EXE = os.path.join(B, "cloudflared.exe")
CF_TOKEN = next((x for x in (os.path.join(B, "iso", "cf-tunnel.token"), os.path.join(B, "cf-tunnel.token")) if os.path.isfile(x)), "")


def _cf_service():
    try: return subprocess.run(["sc", "query", "cloudflared"], capture_output=True, creationflags=0x08000000, timeout=15).returncode == 0
    except Exception: return False


if os.path.isfile(CF_EXE) and CF_TOKEN and not _cf_service():
    SVCS.append(("cloudflared", None, r"cloudflared(\.exe)?\W.*\btunnel\b.*\brun\b", "Đường hầm Cloudflare (khách vào máy chủ)", "cloudflared.log"))
ST_VN = {"new": "🆕 Mới (chưa bán)", "ready": "✅ Sẵn sàng", "rented": "👤 Đang thuê", "maint": "🛠 Bảo trì", "off": "🚫 Tắt"}
BG, CARD, FG, MUTED, BLUE, OK, BAD, WARN = "#0b1220", "#131d33", "#e6edf7", "#8aa0c0", "#3b82f6", "#22c55e", "#ef4444", "#f59e0b"


def conf():
    d = {}
    try:
        with open(os.path.join(B, "cloudphone.conf"), encoding="utf-8-sig") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1); d[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return d


def state_load():
    try:
        with open(STATE_F, encoding="utf-8") as f:
            s = json.load(f)
            return s if isinstance(s, dict) else {}
    except Exception:
        return {}


def state_save(s):
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(STATE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(s, f)
        os.replace(STATE_F + ".tmp", STATE_F)
    except Exception:
        pass


def ps(script, t=40):
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], capture_output=True, timeout=t, creationflags=NOWIN)
        return (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return ""


def svc_procs():
    """{tên dịch vụ: [pid…]} — chỉ các python* chạy file trong thư mục B (venv tạo thêm 1 tiến trình con cùng dòng lệnh → gom cả 2)."""
    home = re.escape(B).replace("'", "''")
    out = ps("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-CimInstance Win32_Process | Where-Object { ($_.Name -like 'python*' -or $_.Name -eq 'cloudflared.exe') -and $_.CommandLine -match '%s' } | "
             "ForEach-Object { '{0}|{1}|{2}' -f $_.ProcessId, ([int]((Get-Date) - $_.CreationDate).TotalSeconds), $_.CommandLine }" % home)
    res = {n: [] for n, *_ in SVCS}
    for ln in out.splitlines():
        p = ln.split("|", 2)
        if len(p) != 3 or not p[0].strip().isdigit(): continue
        for n, _a, rx, *_ in SVCS:
            if re.search(rx, p[2].strip()):
                res[n].append((int(p[0]), int(p[1]) if p[1].strip().lstrip("-").isdigit() else 0)); break
    return res


def port_listening(port):
    out = ps(f"(Get-NetTCPConnection -State Listen -LocalPort {int(port)} -ErrorAction SilentlyContinue | Measure-Object).Count", 20)
    return out.strip().isdigit() and int(out.strip()) > 0


def svc_env():
    e = dict(os.environ, CB_HOME=B, BLUE_HOME=B, ADB_LOCAL_TRANSPORT_MAX_PORT="5553", PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")
    e["PATH"] = os.path.join(B, "platform-tools") + os.pathsep + e.get("PATH", "")
    return e


def svc_start(name):
    """Bật 1 dịch vụ TÁCH RỜI khỏi bảng (đóng bảng dịch vụ vẫn chạy) — nhật ký ghi tiếp vào logs/<tệp>."""
    _n, args, _rx, _vn, logf = next(s for s in SVCS if s[0] == name)
    os.makedirs(LOGS, exist_ok=True)
    if args is None:                                                   # cloudflared tự ghi nhật ký (--logfile) → không chép thêm stdout
        cmd, env, lf = [CF_EXE, "tunnel", "--no-autoupdate", "--logfile", os.path.join(LOGS, logf), "run", "--token-file", CF_TOKEN], None, subprocess.DEVNULL
    else:
        cmd, env, lf = [PY, "-u", os.path.join(B, args[0])] + args[1:], svc_env(), open(os.path.join(LOGS, logf), "ab")
    try:
        if lf is not subprocess.DEVNULL:
            lf.write(("\n" + time.strftime("%d/%m %H:%M:%S") + f" ==== bảng máy thật {VER}: bật {name} ====\n").encode("utf-8")); lf.flush()
        base = 0x00000008 | 0x00000200 | 0x00008000                    # tách rời · nhóm riêng · ưu tiên trên mức thường (như bảng CloudBlue)
        for fl in (base | 0x01000000, base):                           # thử thoát Job của tiến trình cha trước
            try:
                # đường dẫn tuyệt đối (như chay-may-that.bat): tiến trình con của venv cũng mang C:\blue trong dòng lệnh → nhận ra + tắt đúng
                p = subprocess.Popen(cmd, cwd=B, env=env, stdout=lf, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, close_fds=True, creationflags=fl)
                return p.pid
            except OSError:
                continue
        return None
    finally:
        if lf is not subprocess.DEVNULL: lf.close()


def svc_kill(pids):
    for pid in pids:
        try: subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=20, creationflags=NOWIN)
        except Exception: pass


def adb_ensure():
    if not os.path.isfile(ADB): return
    if port_listening(5037): return                                   # adb đang chạy sẵn → dùng luôn, KHÔNG tắt adb của máy
    try: subprocess.run([ADB, "start-server"], capture_output=True, timeout=30, creationflags=NOWIN, env=svc_env(), cwd=B)
    except Exception: pass


def adb_devices():
    if not os.path.isfile(ADB): return {}
    try:
        r = subprocess.run([ADB, "devices", "-l"], capture_output=True, timeout=15, creationflags=NOWIN, env=svc_env(), cwd=B)
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return {}
    d = {}
    for ln in out.splitlines()[1:]:
        q = ln.split()
        if len(q) >= 2 and ":" not in q[0]:                            # bỏ máy ảo / kết nối mạng (127.0.0.1:…)
            m = re.search(r"model:(\S+)", ln)
            d[q[0]] = {"state": q[1], "model": (m.group(1) if m else "").replace("_", " ")}
    return d


# ---------------------------------------------------------------- Supabase (khoá dịch vụ trong cloudphone.conf — KHÔNG in ra)
class Db:
    def __init__(self, c):
        self.url = (c.get("SUPABASE_URL") or "").rstrip("/"); self.key = c.get("SUPABASE_SERVICE_KEY") or ""
        self.node = c.get("NODE_ID") or ""

    def ok(self): return bool(self.url and self.key)

    def req(self, method, path, body=None, extra=None):
        h = {"apikey": self.key, "Authorization": "Bearer " + self.key, "Content-Type": "application/json"}
        if extra: h.update(extra)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        rq = urllib.request.Request(self.url + "/rest/v1/" + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(rq, timeout=15) as r:
                t = r.read().decode("utf-8", "replace")
                return json.loads(t) if t.strip() else None
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"máy chủ dữ liệu trả lỗi {e.code}") from None
        except Exception as e:
            raise RuntimeError("không nối được máy chủ dữ liệu (" + type(e).__name__ + ")") from None

    def settings(self):
        r = self.req("GET", "settings?id=eq.1&select=data")
        return (r[0].get("data") if r and isinstance(r[0].get("data"), dict) else {}) if r else {}

    def set_real_on(self, on):
        cur = self.settings()                                         # đọc mới nhất rồi chỉ đổi 1 khoá (như web saveSettings)
        cur = dict(cur); cur["real_on"] = "true" if on else "false"
        self.req("PATCH", "settings?id=eq.1", {"data": cur}, {"Prefer": "return=minimal"})
        return str(self.settings().get("real_on")) == cur["real_on"]

    def devices(self):
        q = urllib.parse.quote(self.node, safe="")
        rows = self.req("GET", f"real_devices?node=eq.{q}&select=id,label,serial,status,phone_id,last_seen,note&order=label") or []
        for d in rows:
            d["who"] = ""
            if d.get("phone_id"):
                try:
                    ph = self.req("GET", f"cloud_phones?id=eq.{d['phone_id']}&select=user_id,expires_at") or []
                    if ph:
                        pr = self.req("GET", f"profiles?id=eq.{ph[0]['user_id']}&select=role") or []
                        d["who"] = "admin" if pr and pr[0].get("role") == "admin" else "KHÁCH"
                        d["exp"] = ph[0].get("expires_at") or ""
                except Exception:
                    d["who"] = "?"
        return rows

    def node_seen(self):
        q = urllib.parse.quote(self.node, safe="")
        r = self.req("GET", f"cloud_nodes?id=eq.{q}&select=updated_at") or []
        return r[0].get("updated_at") if r else None


def pub_probe(base):
    """(ok, chữ) — gọi thử https://phoneNN…/cpapi/x như khách: 401/403/404 = cpapi trả lời qua đường hầm; 530 = đường hầm chưa nối; 502 = cpapi tắt."""
    if not base.startswith("http"): return None
    host = urllib.parse.urlparse(base).hostname or base
    try:
        with urllib.request.urlopen(urllib.request.Request(base.rstrip("/") + "/cpapi/x", headers={"User-Agent": "cb-bang"}), timeout=12) as r:
            code = r.status
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:
        return (False, f"✗ khách KHÔNG vào được {host} ({type(e).__name__})")
    if code in (200, 401, 403, 404): return (True, f"✓ khách vào được {host}")
    why = {530: "đường hầm Cloudflare chưa nối", 502: "cpapi chưa chạy", 1033: "đường hầm Cloudflare chưa nối"}.get(code, f"mã {code}")
    return (False, f"✗ khách KHÔNG vào được {host} — {why}")


def local_time(iso):
    """Giờ Supabase (UTC) → giờ máy này: '2026-12-12T12:59:00+00:00' → '12/12 19:59'."""
    try:
        from datetime import datetime
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00")).astimezone().strftime("%d/%m %H:%M")
    except Exception:
        return str(iso)[5:16].replace("T", " ")


def ago(iso):
    if not iso: return "chưa từng"
    try:
        from datetime import datetime, timezone
        t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        s = max(0, int((datetime.now(timezone.utc) - t).total_seconds()))
    except Exception:
        return iso
    return f"{s} giây trước" if s < 90 else f"{s // 60} phút trước" if s < 5400 else f"{s // 3600} giờ trước"


def make_lnk(path, args, desc, minimized=False):
    # WScript.Shell không lưu được tên tệp có dấu (Máy Thật) → lưu tên không dấu rồi đổi tên bằng Python
    tmp = os.path.join(os.path.dirname(path), "cb-lnk-tmp-%d.lnk" % os.getpid())
    s = ("$w = New-Object -ComObject WScript.Shell; $l = $w.CreateShortcut('%s'); $l.TargetPath = '%s'; $l.Arguments = '%s'; "
         "$l.WorkingDirectory = '%s'; $l.Description = '%s'; %s$l.Save()") % (
        tmp.replace("'", "''"), PYW.replace("'", "''"), args.replace("'", "''"), B.replace("'", "''"), desc.replace("'", "''"),
        "$l.WindowStyle = 7; " if minimized else "")
    ps(s, 30)
    try:
        if os.path.isfile(tmp): os.replace(tmp, path)
    except OSError:
        pass
    return os.path.isfile(path)


def load_caimay_module():
    """Nạp cai-may-that.pyw cùng thư mục bằng importlib (tên tệp có dấu gạch)."""
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, "cai-may-that.pyw")
    if not os.path.isfile(path):
        path = os.path.join(B, "cai-may-that.pyw")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Không tìm thấy {path}")
    spec = importlib.util.spec_from_file_location(
        "cb_cai_may_that",
        path,
        loader=importlib.machinery.SourceFileLoader("cb_cai_may_that", path),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def romtool_entry(cfg, finder=None):
    """Đọc ROMTOOL_DIR trong cloudphone.conf → (romtool_dir, đường dẫn romtool.py/pyw) hoặc ('', '')."""
    rt_dir = (cfg.get("ROMTOOL_DIR") or "").strip() if isinstance(cfg, dict) else ""
    if (not rt_dir or not os.path.isdir(rt_dir)) and finder:
        try: rt_dir = finder(cfg) or ""                      # cai-may-that.find_romtool_dir: thêm các chỗ quen thuộc (Desktop\…)
        except Exception: rt_dir = ""
    if not rt_dir or not os.path.isdir(rt_dir):
        return "", ""
    for fname in ("Chay-ROMTool.bat", "romtool.pyw", "romtool.py"):    # ưu tiên .bat: tự chọn Python 3.12 + pylib đóng gói của ROM Tool
        p = os.path.join(rt_dir, fname)
        if os.path.isfile(p):
            return rt_dir, p
    return rt_dir, ""


# ---------------------------------------------------------------- giao diện
class App:
    def __init__(self, auto=False, start_min=False):
        self.c = conf(); self.db = Db(self.c); self.st = state_load()
        self.st.setdefault("want", True)
        self.procs = {n: [] for n, *_ in SVCS}; self.dead_since = {}; self.busy = False; self.last_db = 0.0; self.rlock = threading.Lock()
        self.caimay = None; self.caimay_err = ""; self.caimay_mod = None
        self.r = r = tk.Tk(); r.title(f"CloudBlue — Máy chủ máy thật {self.db.node or ''} (máy này)"); r.geometry("1320x880"); r.configure(bg=BG)
        r.minsize(920, 620); r.protocol("WM_DELETE_WINDOW", self.on_close)
        st = ttk.Style(); st.theme_use("clam")
        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=26, borderwidth=0)
        st.configure("Treeview.Heading", background="#1e2a44", foreground=FG)
        st.configure("TNotebook", background=BG, borderwidth=0)
        st.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(14, 7), font=("Segoe UI", 10, "bold"))
        st.map("TNotebook.Tab", background=[("selected", "#1e3a5f")], foreground=[("selected", FG)])

        self.nb = ttk.Notebook(r)
        self.nb.pack(fill="both", expand=True, padx=6, pady=(6, 6))
        self.tab_srv = tk.Frame(self.nb, bg=BG)
        self.tab_cai = tk.Frame(self.nb, bg=BG)
        self.tab_rom = tk.Frame(self.nb, bg=BG)
        self.nb.add(self.tab_srv, text="🖥 Máy chủ & dịch vụ")
        self.nb.add(self.tab_cai, text="📱 Nhận diện & Cài máy")
        self.nb.add(self.tab_rom, text="💿 ROM & Root")

        # -------- Tab 1: Máy chủ & dịch vụ (giữ nguyên 100% giao diện & giám sát) --------
        t1 = self.tab_srv
        top = tk.Frame(t1, bg=BG); top.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(top, text="🐋 CloudBlue · máy chủ MÁY THẬT", fg=BLUE, bg=BG, font=("Segoe UI", 17, "bold")).pack(side="left")
        tk.Label(top, text=f"  {self.db.node or '?'} · {self.c.get('PUBLIC_BASE', '')} · bảng {VER}", fg=MUTED, bg=BG, font=("Segoe UI", 10)).pack(side="left", pady=(6, 0))
        # dải "chỉ admin thử"
        self.ban = tk.Frame(t1, bg=CARD); self.ban.pack(fill="x", padx=14, pady=6)
        self.ban_lbl = tk.Label(self.ban, text="🔒 Đang đọc chế độ cho thuê…", fg=FG, bg=CARD, font=("Segoe UI", 12, "bold"), anchor="w", justify="left")
        self.ban_lbl.pack(side="left", padx=12, pady=10, fill="x", expand=True)
        self.ban_btn = tk.Button(self.ban, text="…", command=self.toggle_sale, bg="#1e2a44", fg=FG, relief="flat", padx=12, pady=6, font=("Segoe UI", 10, "bold"))
        self.ban_btn.pack(side="right", padx=12)
        # nút
        bar = tk.Frame(t1, bg=BG); bar.pack(fill="x", padx=14, pady=4)
        def btn(t, cmd, col=BLUE):
            b = tk.Button(bar, text=t, command=cmd, bg=col, fg="white", relief="flat", padx=14, pady=7, font=("Segoe UI", 10, "bold"), activebackground=col)
            b.pack(side="left", padx=(0, 8)); return b
        btn("▶ Bật tất cả", lambda: self.run_bg(self.start_all), OK)
        btn("■ Tắt tất cả", self.stop_all_ask, BAD)
        btn("↻ Bật lại", lambda: self.run_bg(self.restart_all), "#6366f1")
        btn("🧰 Nhận diện & Cài máy", lambda: self.nb.select(self.tab_cai), "#0ea5e9")
        btn("📂 Thư mục nhật ký", lambda: os.startfile(LOGS) if os.path.isdir(LOGS) else None, "#334155")
        btn("🌐 Trang admin", lambda: webbrowser.open("https://cloudblue.vn/"), "#334155")
        self.v_auto = tk.BooleanVar(value=os.path.isfile(STARTUP_LNK))
        tk.Checkbutton(bar, text="Tự bật khi mở máy", variable=self.v_auto, command=self.toggle_autostart, bg=BG, fg=FG, selectcolor=CARD,
                       activebackground=BG, activeforeground=FG, font=("Segoe UI", 10)).pack(side="right")
        # dịch vụ
        f1 = tk.LabelFrame(t1, text=" Dịch vụ ", bg=BG, fg=MUTED, font=("Segoe UI", 10)); f1.pack(fill="x", padx=14, pady=6)
        self.svc_lbl = {}
        for n, _a, _rx, vn, _l in SVCS:
            row = tk.Frame(f1, bg=BG); row.pack(fill="x", padx=8, pady=2)
            tk.Label(row, text=vn, fg=FG, bg=BG, width=38, anchor="w", font=("Segoe UI", 10)).pack(side="left")
            self.svc_lbl[n] = tk.Label(row, text="…", fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 10, "bold")); self.svc_lbl[n].pack(side="left")
        self.web_lbl = tk.Label(f1, text="", fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 9)); self.web_lbl.pack(fill="x", padx=8, pady=(2, 6))
        # máy thật
        f2 = tk.LabelFrame(t1, text=" Điện thoại thật cắm vào máy này ", bg=BG, fg=MUTED, font=("Segoe UI", 10)); f2.pack(fill="both", expand=True, padx=14, pady=6)
        cols = ("may", "serial", "usb", "kho", "ai")
        self.tv = ttk.Treeview(f2, columns=cols, show="headings", height=5)
        for c_, t_, w_ in (("may", "Máy", 230), ("serial", "Serial", 140), ("usb", "Cáp USB", 150), ("kho", "Trong kho", 160), ("ai", "Ai đang dùng", 220)):
            self.tv.heading(c_, text=t_); self.tv.column(c_, width=w_, anchor="w")
        self.tv.pack(fill="both", expand=True, padx=8, pady=6)
        # nhật ký bảng
        f3 = tk.LabelFrame(t1, text=" Bảng ghi ", bg=BG, fg=MUTED, font=("Segoe UI", 10)); f3.pack(fill="x", padx=14, pady=(0, 12))
        self.log = tk.Text(f3, height=7, bg=CARD, fg=FG, relief="flat", font=("Consolas", 9), wrap="word"); self.log.pack(fill="x", padx=8, pady=6)

        # -------- Tab 2: Nhận diện & Cài máy (nhúng cai-may-that.pyw bằng importlib) --------
        try:
            cm_mod = self.caimay_mod = load_caimay_module()
            # chống chạy trùng: cửa sổ cai-may-that riêng đang mở thì KHÔNG nhúng (2 vòng tự làm = root / chuẩn bị 2 lần)
            if hasattr(cm_mod, "single_instance") and not cm_mod.single_instance():
                raise RuntimeError("Công cụ Nhận diện & Cài máy đang mở ở cửa sổ riêng — đóng cửa sổ đó rồi mở lại bảng này.")
            self.caimay = cm_mod.App(self.tab_cai, embedded=True)
        except Exception as e:
            self.caimay = None
            self.caimay_err = str(e)
            err_box = tk.Frame(self.tab_cai, bg=CARD, padx=20, pady=20)
            err_box.pack(fill="x", padx=20, pady=24)
            tk.Label(err_box, text="⚠ Không tải được công cụ Nhận diện & Cài máy (cai-may-that.pyw)", fg=BAD, bg=CARD, font=("Segoe UI", 12, "bold"), anchor="w").pack(fill="x")
            tk.Label(err_box, text=str(e), fg=FG, bg=CARD, font=("Consolas", 10), anchor="w", justify="left", wraplength=820).pack(fill="x", pady=(8, 0))
            tk.Label(err_box, text="Bảng giám sát dịch vụ ở tab « 🖥 Máy chủ & dịch vụ » vẫn chạy bình thường.", fg=MUTED, bg=CARD, font=("Segoe UI", 10), anchor="w").pack(fill="x", pady=(8, 0))

        # -------- Tab 3: ROM & Root --------
        self._build_rom_tab()

        self.say(f"Bảng máy thật {VER} · thư mục {B} · python {PY}")
        if self.caimay_err: self.say(f"⚠ Không nhúng được cai-may-that.pyw: {self.caimay_err}")
        if not self.db.ok(): self.say("⚠ cloudphone.conf thiếu SUPABASE_URL / khoá dịch vụ — không đọc được kho máy và chế độ cho thuê")
        if auto:
            if self.st.get("want", True):
                self.say("Mở máy → tự bật dịch vụ…"); self.run_bg(self.start_all)
            else:
                self.say("Lần trước bạn bấm ■ Tắt tất cả → giữ TẮT (bấm ▶ Bật tất cả để bật)")
        if start_min: r.after(800, r.iconify)
        r.after(300, self.tick)

    def _build_rom_tab(self):
        t3 = self.tab_rom
        hdr = tk.Frame(t3, bg=BG); hdr.pack(fill="x", padx=14, pady=(14, 6))
        tk.Label(hdr, text="💿 ROM gốc & Root (ROM Tool)", fg=BLUE, bg=BG, font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(hdr, text="  Quản lý kho ROM gốc Samsung và mở ROM Tool ngay trong bảng này", fg=MUTED, bg=BG, font=("Segoe UI", 10)).pack(side="left", pady=(5, 0))

        f_rom = tk.LabelFrame(t3, text=" Kho ROM gốc (dùng theo máy đang chọn ở tab 📱 Nhận diện & Cài máy) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_rom.pack(fill="x", padx=14, pady=8)
        rbar = tk.Frame(f_rom, bg=BG); rbar.pack(fill="x", padx=10, pady=10)
        cm = self.caimay
        def rbtn(parent, text, cmd, col, enabled=True):
            b = tk.Button(
                parent, text=text, command=cmd, bg=(col if enabled else "#334155"), fg="white",
                disabledforeground="#94a3b8", relief="flat", padx=14, pady=8,
                font=("Segoe UI", 10, "bold"), activebackground=col,
                state=("normal" if enabled else "disabled"),
            )
            b.pack(side="left", padx=(0, 10))
            return b
        rbtn(rbar, "🌐 Mở trang tải ROM", (cm.act_rom_page if cm else lambda: None), "#7c3aed", enabled=bool(cm))
        rbtn(rbar, "📥 Nhập ROM đã tải", (cm.act_rom_import if cm else lambda: None), "#0891b2", enabled=bool(cm))
        rbtn(rbar, "📂 Mở kho ROM", (cm.act_rom_dir if cm else lambda: None), "#475569", enabled=bool(cm))
        rbtn(rbar, "📱 Chọn máy ở tab 2", lambda: self.nb.select(self.tab_cai), "#1e2a44", enabled=True)
        if not cm:
            tk.Label(f_rom, text="⚠ Chưa nạp được cai-may-that.pyw nên các nút tải / nhập / mở kho ROM đang tạm khoá.", fg=WARN, bg=BG, anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=10, pady=(0, 8))
        else:
            repo = cm._rom_repo() or "(chưa thiết lập ROM_REPO / ROMTOOL_DIR)"
            tk.Label(f_rom, text=f"Thư mục kho ROM: {repo}", fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 9)).pack(fill="x", padx=10, pady=(0, 8))

        f_rt = tk.LabelFrame(t3, text=" CloudBlue ROM Tool (Odin / Magisk) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_rt.pack(fill="x", padx=14, pady=8)
        rt_dir, rt_script = romtool_entry(self.c, getattr(self.caimay_mod, "find_romtool_dir", None))
        rt_ok = bool(rt_dir and rt_script)
        rtbar = tk.Frame(f_rt, bg=BG); rtbar.pack(fill="x", padx=10, pady=(10, 6))
        self.btn_romtool = rbtn(rtbar, "💿 Mở ROM Tool", self.open_romtool, "#dc2626", enabled=rt_ok)
        if rt_ok:
            rt_note = f"✓ Đã cấu hình ROMTOOL_DIR: {rt_dir} "
            rt_col = OK
        else:
            rt_note = ("⚠ Chưa có ROMTOOL_DIR hợp lệ trong cloudphone.conf (chứa romtool.py). "
                       "Thêm dòng ROMTOOL_DIR=<thư mục CloudBlue-ROM-Magisk-Tool> vào cloudphone.conf rồi mở lại bảng để bật nút « Mở ROM Tool ».")
            rt_col = WARN
        tk.Label(f_rt, text=rt_note, fg=rt_col, bg=BG, anchor="w", justify="left", wraplength=900, font=("Segoe UI", 9)).pack(fill="x", padx=10, pady=(0, 10))

        f_help = tk.LabelFrame(t3, text=" Hướng dẫn nhanh ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_help.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        guide = (
            "1. Chuyển sang tab « 📱 Nhận diện & Cài máy », chọn điện thoại Samsung đang cắm USB.\n"
            "2. Nếu máy thiếu ROM gốc: bấm « 🌐 Mở trang tải ROM » để tải file .zip vào thư mục Downloads, "
            "sau đó bấm « 📥 Nhập ROM đã tải » (hoặc bấm « 🛠 Tự làm hết việc còn thiếu » ở tab 2).\n"
            "3. Để root tự động ngầm: dùng nút « 🔓 Root + Magisk » ở tab 2. Cần mở giao diện đầy đủ của ROM Tool thì bấm « 💿 Mở ROM Tool » ở trên."
        )
        tk.Label(f_help, text=guide, fg=FG, bg=CARD, anchor="nw", justify="left", wraplength=900, font=("Segoe UI", 10), padx=14, pady=12).pack(fill="both", expand=True, padx=10, pady=10)

    def open_romtool(self):
        rt_dir, rt_script = romtool_entry(self.c, getattr(self.caimay_mod, "find_romtool_dir", None))
        if not rt_dir or not rt_script:
            messagebox.showwarning("Chưa có ROM Tool", "Chưa có ROMTOOL_DIR hợp lệ (chứa romtool.py) trong cloudphone.conf.")
            return
        exe = PYW if os.path.isfile(PYW) else PY
        try:
            if rt_script.lower().endswith(".bat"):
                os.startfile(rt_script)              # ROM Tool chạy trong cửa sổ dòng lệnh riêng của nó (cần thấy tiến độ nạp ROM)
                self.say(f"💿 Đã mở ROM Tool ({rt_dir})")
                return
            subprocess.Popen(
                [exe, "-X", "utf8", rt_script],
                cwd=rt_dir,
                env=svc_env(),
                stdin=subprocess.DEVNULL,
                creationflags=NOWIN,
            )
            self.say(f"💿 Đã mở ROM Tool ({rt_dir})")
        except Exception as e:
            self.say(f"✗ Không mở được ROM Tool: {e}")
            messagebox.showerror("Không mở được ROM Tool", str(e))

    # ---- tiện ích
    def say(self, t):
        def _w():
            self.log.insert("end", time.strftime("%H:%M:%S ") + t + "\n"); self.log.see("end")
            if int(self.log.index("end-1c").split(".")[0]) > 400: self.log.delete("1.0", "100.0")
        try: self.r.after(0, _w)
        except Exception: pass

    def run_bg(self, fn):
        if self.busy: self.say("… đang làm việc trước, chờ chút"); return
        self.busy = True
        def w():
            try: fn()
            except Exception as e: self.say(f"✗ lỗi: {e}")
            finally: self.busy = False; self.r.after(0, self.refresh_now)
        threading.Thread(target=w, daemon=True).start()

    # ---- dịch vụ
    def start_all(self):
        self.st["want"] = True; state_save(self.st)
        adb_ensure()
        pr = svc_procs()
        for n, *_ in SVCS:
            if pr.get(n):
                self.say(f"= {n} đang chạy (pid {pr[n][0][0]})"); continue
            pid = svc_start(n)
            self.say(f"▶ đã bật {n} (pid {pid})" if pid else f"✗ không bật được {n}")
            time.sleep(2)

    def stop_all(self, keep_want=False):
        if not keep_want: self.st["want"] = False; state_save(self.st)
        pr = svc_procs()
        for n, *_ in reversed(SVCS):
            if pr.get(n):
                svc_kill([p for p, _ in pr[n]]); self.say(f"■ đã tắt {n}")

    def stop_all_ask(self):
        if messagebox.askyesno("Tắt máy chủ máy thật", "Tắt cả 3 dịch vụ?\n\nKhách / admin đang xem máy thật sẽ bị ngắt. Bảng sẽ KHÔNG tự bật lại cho tới khi bạn bấm ▶ Bật tất cả."):
            self.run_bg(self.stop_all)

    def restart_all(self):
        self.stop_all(keep_want=True); time.sleep(3); self.start_all()

    # ---- công tắc bán / chỉ admin
    def toggle_sale(self):
        if not self.db.ok(): return
        on_now = getattr(self, "real_on", None)
        if on_now is None: return
        if on_now:
            msg = "Chuyển sang CHỈ ADMIN THỬ?\n\nKhách sẽ KHÔNG thuê được máy thật (sản phẩm BlueReal ẩn ở web + app). Admin vẫn thuê thử được.\nMáy đang cho thuê vẫn chạy tới hết hạn."
        else:
            msg = "MỞ BÁN máy thật cho KHÁCH?\n\nMáy ở trạng thái ✅ Sẵn sàng trong kho sẽ được khách thuê.\n(Bạn đã dặn máy cắm ở đây chỉ để admin thử — chắc chắn mở bán?)"
        if not messagebox.askyesno("Chế độ cho thuê máy thật", msg): return
        def w():
            ok = self.db.set_real_on(not on_now)
            self.say(("✓ đã chuyển: " + ("MỞ BÁN cho khách" if not on_now else "CHỈ ADMIN THỬ")) if ok else "✗ lưu chưa được — thử lại")
            self.last_db = 0
        self.run_bg(w)

    def toggle_autostart(self):
        if self.v_auto.get():
            ok = make_lnk(STARTUP_LNK, f'"{os.path.abspath(__file__)}" --auto --min', "CloudBlue máy chủ máy thật — tự bật khi đăng nhập", True)
            self.say("✓ đã bật: mở máy → bảng tự mở + tự bật dịch vụ" if ok else "✗ chưa tạo được lối tắt Startup")
            self.v_auto.set(ok)
        else:
            try: os.remove(STARTUP_LNK)
            except OSError: pass
            self.say("đã tắt tự bật khi mở máy")

    # ---- làm mới
    def tick(self):
        if not self.busy: threading.Thread(target=self.refresh, daemon=True).start()
        self.r.after(10000, self.tick)

    def refresh_now(self):
        threading.Thread(target=self.refresh, daemon=True).start()

    def refresh(self):
        if not self.rlock.acquire(blocking=False): return               # lượt trước chưa xong → bỏ lượt này
        try: self._refresh()
        finally: self.rlock.release()

    def _refresh(self):
        pr = svc_procs(); self.procs = pr
        now = time.time()
        for n, *_ in SVCS:                                             # tự canh: chết ≥ 20 giây mà đang muốn bật → bật lại
            if pr.get(n): self.dead_since.pop(n, None); continue
            self.dead_since.setdefault(n, now)
            if self.st.get("want", True) and not self.busy and now - self.dead_since[n] >= 20:
                self.dead_since[n] = now
                self.say(f"⚠ {n} không chạy → tự bật lại")
                self.r.after(0, lambda: self.run_bg(self.start_all))     # qua run_bg: không bật trùng khi đang bấm nút
        devs = adb_devices()
        rows, seen, real_on, err = [], None, getattr(self, "real_on", None), ""
        if self.db.ok() and now - self.last_db >= 20:
            try:
                real_on = str(self.db.settings().get("real_on", "true")).lower() != "false"
                rows = self.db.devices(); seen = self.db.node_seen(); self.last_db = now
                self.cache = (rows, seen)
            except Exception as e:
                err = str(e)
        elif hasattr(self, "cache"):
            rows, seen = self.cache
        if now - getattr(self, "last_pub", 0) >= 60:                    # khách vào được máy chủ không (đi qua đường hầm Cloudflare)
            self.last_pub = now; self.pub = pub_probe(self.c.get("PUBLIC_BASE", ""))
        self.r.after(0, lambda: self.paint(pr, devs, rows, seen, real_on, err))

    def paint(self, pr, devs, rows, seen, real_on, err):
        for n, *_ in SVCS:
            p = pr.get(n) or []
            if p:
                up = max(a for _, a in p)
                self.svc_lbl[n].config(text=f"● đang chạy · {up // 3600} giờ {up % 3600 // 60} phút · pid {p[0][0]}", fg=OK)
            else:
                self.svc_lbl[n].config(text="○ TẮT" + (" — tự bật lại sau ≤ 20 giây" if self.st.get("want", True) else " (bạn đã tắt)"), fg=BAD)
        if seen is not None or err or getattr(self, "pub", None):
            t = ("Web thấy máy chủ này báo về: " + ago(seen)) if not err else "⚠ " + err
            pb = getattr(self, "pub", None)
            self.web_lbl.config(text=t + ("   ·   " + pb[1] if pb else ""), fg=(BAD if (pb and not pb[0]) or err else MUTED))
        if real_on is not None:
            self.real_on = real_on
            if real_on:
                self.ban.config(bg="#3b1111"); self.ban_lbl.config(bg="#3b1111", fg="#fecaca",
                    text="⚠ ĐANG MỞ BÁN máy thật cho KHÁCH — máy ✅ Sẵn sàng cắm ở đây khách thuê được")
                self.ban_btn.config(text="🔒 Chuyển sang CHỈ ADMIN THỬ", bg=OK, fg="white")
            else:
                self.ban.config(bg="#0f2e1c"); self.ban_lbl.config(bg="#0f2e1c", fg="#bbf7d0",
                    text="🔒 Máy thật cắm ở đây: CHỈ ADMIN THỬ — khách KHÔNG thuê được (BlueReal ẩn ở web + app)")
                self.ban_btn.config(text="Mở bán cho khách…", bg="#1e2a44", fg=FG)
        self.tv.delete(*self.tv.get_children())
        by_sr = {d.get("serial"): d for d in rows if d.get("serial")}
        for sr in sorted(set(devs) | set(by_sr)):
            d = by_sr.get(sr) or {}; a = devs.get(sr) or {}
            usb = ("✓ đã cắm" if a.get("state") == "device" else "⚠ " + a.get("state", "")) if a else "✗ không thấy"
            if a.get("state") == "unauthorized": usb = "⚠ bấm 'Cho phép' trên ĐT"
            kho = ST_VN.get(d.get("status"), d.get("status") or "chưa vào kho")
            who = (("admin thử" if d.get("who") == "admin" else "⚠ KHÁCH" if d.get("who") == "KHÁCH" else d.get("who") or "")
                   + (" · hết " + local_time(d["exp"]) if d.get("exp") else "")) if d.get("phone_id") else "—"
            self.tv.insert("", "end", values=(d.get("label") or a.get("model") or "?", sr[-8:], usb, kho, who))

    def on_close(self):
        extra = "\n⚠ Tab Nhận diện & Cài máy đang có thao tác chạy (Root / Chuẩn bị / Kiểm)." if (self.caimay and getattr(self.caimay, "working", False)) else ""
        a = messagebox.askyesnocancel("Đóng bảng", "Thu nhỏ bảng xuống thanh tác vụ?" + extra + "\n\nCó = thu nhỏ (bảng vẫn tự canh dịch vụ)\nKhông = thoát bảng (dịch vụ VẪN chạy, không ai tự canh)\nHuỷ = ở lại")
        if a is None: return
        if a: self.r.iconify()
        else: self.r.destroy()


def single_instance():
    try:
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "CloudBlueBangMayThat")
        return not (h and ctypes.windll.kernel32.GetLastError() == 183)
    except Exception:
        return True


def install_shortcuts():
    """--lap-dat: lối tắt ngoài Desktop (bấm là mở bảng + bật dịch vụ) + tự bật khi đăng nhập Windows."""
    desk = ps("[Environment]::GetFolderPath('Desktop')", 20).strip() or os.path.join(os.environ.get("USERPROFILE", ""), "Desktop")
    me = os.path.abspath(__file__)
    a = make_lnk(os.path.join(desk, DESKTOP_LNK_NAME), f'"{me}" --auto', "CloudBlue — bảng máy chủ máy thật (bật / tắt / xem)")
    b = make_lnk(STARTUP_LNK, f'"{me}" --auto --min', "CloudBlue máy chủ máy thật — tự bật khi đăng nhập", True)
    return a, b


if __name__ == "__main__":
    if "--lap-dat" in sys.argv:
        print(install_shortcuts()); sys.exit(0)
    if not single_instance():
        try:
            r = tk.Tk(); r.withdraw(); messagebox.showinfo("CloudBlue", "Bảng máy thật đang mở rồi (xem thanh tác vụ).")
        except Exception: pass
        sys.exit(0)
    App(auto="--auto" in sys.argv, start_min="--min" in sys.argv).r.mainloop()

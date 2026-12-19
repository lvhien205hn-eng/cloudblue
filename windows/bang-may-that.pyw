# -*- coding: utf-8 -*-
# cb-gen: 2026121902
# bang-may-that.pyw — 08/12a · 14/12d · BẢNG MÁY CHỦ MÁY THẬT trên máy tính cá nhân (MAY_CHINH=1, EMU=none — ví dụ win90) + tích hợp Box P30 LAN.
#   • Gộp 4 tab trong 1 cửa sổ: 🖥 Máy chủ & dịch vụ · 📱 Nhận diện & Cài máy (nhúng cai-may-that) · 💿 ROM & Root · 🌐 Box P30 LAN
#   • Bật / tắt / bật lại 3 dịch vụ (cpapi · cloudphoned · bluestream) + đường hầm Cloudflare, nhật ký ghi tiếp vào logs/<dịch vụ>.log
#   • Tự canh: dịch vụ nào chết thì tự bật lại (khi bảng đang mở, kể cả lúc thu nhỏ)
#   • Tự bật khi mở máy: lối tắt trong thư mục Startup của Windows (đăng nhập là bảng tự mở + tự bật dịch vụ)
#   • Máy thật cắm vào máy chủ này: CHỈ ADMIN THỬ (công tắc "Đang cho thuê máy thật" — settings.real_on, như web admin › 📱 Máy thật)
#   • Không tắt python / adb nào khác ngoài 3 dịch vụ của thư mục này. Không bao giờ in khoá bí mật.
import ast, ctypes, importlib.machinery, importlib.util, json, os, re, shutil, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, webbrowser
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

VER = "19/12r2"
LAN_VER = "17/12r1"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
if B not in sys.path:
    sys.path.insert(0, B)
LOGS = os.path.join(B, "logs")
STATE_F = os.path.join(LOGS, "bang-may-that.json")
LAN_MAP_F = os.path.join(LOGS, "real-lan-map.json")
ADB = os.path.join(B, "platform-tools", "adb.exe")
try:
    import reallan
except Exception:
    reallan = None
try:
    import realtools as _rt_stock
except Exception:
    _rt_stock = None
_EMU_PREFIXES = ("127.0.0.1:", "localhost:", "[::1]:", "emulator-", "0.0.0.0:")
UPDATE_FILES = (
    ("windows/reallan.py", "reallan.py"),
    ("windows/realphone.py", "realphone.py"),
    ("windows/realtools.py", "realtools.py"),
    ("windows/maythat.py", "maythat.py"),
    ("windows/cai-may-that.pyw", "cai-may-that.pyw"),
    ("windows/bang-may-that.pyw", "bang-may-that.pyw"),
    ("realphone/real_panel.py", "panel.py"),
    ("windows/setup.ps1", "setup.ps1"),
    ("realphone/real_daemon.py", "cloudphoned.py"),
    ("realphone/real_api.py", "cpapi.py"),
    ("realphone/real_stream.py", "bluestream.py"),
    ("realphone/real_block.py", "real_block.py"),
    ("realphone/realvsync.py", "realvsync.py"),
    ("realphone/sua-may-that.py", "sua-may-that.py"),
)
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
    """Đọc danh sách điện thoại thật đang nối (cả USB và Box P30 LAN; bỏ giả lập cục bộ)."""
    if not os.path.isfile(ADB): return {}
    if reallan is not None:
        try:
            u = reallan.list_unified(adb_exe=ADB, home=B, cfg=conf(), map_path=LAN_MAP_F)
            return {
                sr: {
                    "state": v["state"],
                    "model": (v.get("model") or "").replace("_", " "),
                    "via": v.get("via") or "usb",
                    "target": v.get("target") or sr,
                    "ip": v.get("ip") or "",
                    "port": v.get("port") or 0,
                    "mac": v.get("mac") or "",
                }
                for sr, v in u.items()
            }
        except Exception:
            pass
    try:
        r = subprocess.run([ADB, "devices", "-l"], capture_output=True, timeout=15, creationflags=NOWIN, env=svc_env(), cwd=B)
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return {}
    d = {}
    for ln in out.splitlines()[1:]:
        q = ln.split()
        if len(q) >= 2 and not q[0].lower().startswith(_EMU_PREFIXES):  # bỏ máy ảo cục bộ (127.0.0.1:… / emulator-…), GIỮ Box P30 LAN
            m = re.search(r"model:(\S+)", ln)
            via = "lan" if ":" in q[0] else "usb"
            d[q[0]] = {"state": q[1], "model": (m.group(1) if m else "").replace("_", " "), "via": via, "target": q[0], "ip": q[0].split(":")[0] if via == "lan" else "", "port": 5555 if via == "lan" else 0, "mac": ""}
    return d


_USB_SAM = {"t": 0.0, "v": {}}


def parse_usb_samsung(lines):
    """19/12 · #352: hàm thuần — « InstanceId|Status » → {serial thường: 'android' | 'download'} cho bo Samsung đang cắm USB
    (kể cả bo tắt Gỡ lỗi USB, adb không thấy). Download mode không có serial thật (instance có '&')."""
    out = {}
    for ln in lines or []:
        did = str(ln or "").split("|")[0].strip()
        m = re.match(r"(?i)^USB\\VID_04E8&PID_([0-9A-F]{4})\\(.+)$", did)
        if not m: continue
        pid, inst = m.group(1).upper(), m.group(2)
        if pid == "685D" and "&" in inst: out[inst.lower()] = "download"
        elif "&" not in inst: out[inst.lower()] = "android"
    return out


def usb_samsung():
    """Bo Samsung Windows đang thấy qua USB (đọc tối đa 15 giây/lần, chỉ đọc). Lỗi → giữ kết quả cũ."""
    if time.time() - _USB_SAM["t"] < 15: return _USB_SAM["v"]
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command",
                            "Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like 'USB\\VID_04E8*' }"
                            " | ForEach-Object { $_.InstanceId + '|' + $_.Status }"],
                           capture_output=True, timeout=25, creationflags=NOWIN)
        _USB_SAM["v"] = parse_usb_samsung((r.stdout or b"").decode("utf-8", "replace").splitlines())
    except Exception: pass
    _USB_SAM["t"] = time.time()
    return _USB_SAM["v"]


def real_short(sr):
    """19/12 #388 · Hàm thuần: đuôi tên máy. Samsung S9 nào cũng kết thúc « …7ece » (5 ký tự cuối trùng nhau) → lấy 6 ký tự đầu."""
    sr = str(sr or "")
    return sr[:6] if re.fullmatch(r"[0-9a-f]{12}7ece", sr) else sr[-5:]

def kho_text(d, a, auto_add=True):
    """Hàm thuần · #388: cột « Trong kho »."""
    if d.get("status"): return ST_VN.get(d["status"], d["status"])
    if a.get("state") != "device": return "—"
    return "⏳ Đang tự thêm…" if auto_add else "🧰 Chỉ cài, chưa lên web"


def khe_text(bi, a):
    """Hàm thuần · #388: cột « Khe » — khe chỉ đoán theo thứ tự (máy USB chưa dò khe) thì không ghi số, khỏi tưởng sai khe."""
    if not bi.get("slot") or (bi.get("src") == "ip" and a.get("via") != "lan"): return "—"
    return f"{bi.get('box_name') or 'Box'} #{bi['slot']}" + ("" if bi.get("slot_state") == "ok" else " ⚠")


def bench_list(devs, rows):
    """Hàm thuần · #388: máy đang cắm, đã cho phép gỡ lỗi, mẫu bán được mà chưa có trong kho → [(serial, model_id, tên)]."""
    have, out = {d.get("serial") for d in rows or ()}, []
    for sr, a in sorted((devs or {}).items()):
        m = str((a or {}).get("model") or "").upper().replace("_", "-")
        mid = next((i for k, i in (("G97", "s10"), ("G96", "s9"), ("G93", "s7")) if k in m), "")
        if mid and sr not in have and a.get("state") == "device" and ":" not in sr: out.append((sr, mid, f"Galaxy {mid.upper()} · {real_short(sr)}"))
    return out


def no_adb_text(serial, usb_map):
    """Hàm thuần: câu ở cột kết nối cho máy adb KHÔNG thấy."""
    st = (usb_map or {}).get(str(serial or "").lower())
    if st == "android": return "🔌 Đã cắm USB — chưa bật Gỡ lỗi USB"
    if st == "download": return "⚠ Đang ở Download mode"
    return "✗ chưa cắm"


def fetch_github_file(rel_path: str, cfg: dict = None) -> bytes:
    """Tải 1 tệp mã nguồn mới nhất từ GitHub (ưu tiên API contents?ref=main, dự phòng raw.githubusercontent)."""
    c = cfg if isinstance(cfg, dict) else {}
    raw_base = (c.get("REPO_RAW") or "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main").rstrip("/")
    urls = [
        (f"https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/{rel_path}?ref=main",
         {"Accept": "application/vnd.github.raw", "User-Agent": "CloudBlue-MayThat"}),
        (f"{raw_base}/{rel_path}?t={int(time.time())}",
         {"Cache-Control": "no-cache", "User-Agent": "CloudBlue-MayThat"}),
    ]
    last_err = None
    for url, hdr in urls:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=30) as r:
                data = r.read()
                if data:
                    return data
        except Exception as e:
            last_err = e
    raise RuntimeError(f"không tải được {rel_path}: {last_err}")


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
        rows = self.req("GET", f"real_devices?node=eq.{q}&select=id,label,serial,status,phone_id,last_seen,note,info&order=label") or []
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

    def add_device(self, sr, mid, label):
        """#388: thêm máy vào kho ở trạng thái Mới — cloudphoned tự chuẩn bị rồi chuyển Sẵn sàng. Trả câu báo."""
        old = self.req("GET", f"real_devices?serial=eq.{urllib.parse.quote(sr, safe='')}&select=node") or []
        if old: return f"{label}: đã có trong kho của máy chủ {old[0].get('node')}"
        self.req("POST", "real_devices", {"model_id": mid, "label": label, "node": self.node, "serial": sr, "status": "new",
                                          "note": "Đưa lên web từ bảng máy chủ — đang tự chuẩn bị"}, {"Prefer": "return=minimal"})
        return f"{label}: đã đưa lên web, đang tự chuẩn bị (khoảng 3–5 phút thì Sẵn sàng)"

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


def _parse_dev_info_dict(raw):
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def summarize_stock_rom_needed(records):
    """Chỉ đọc: đếm và liệt kê các bo cần nạp lại ROM gốc (cert=no hoặc spoofed_rom hoặc bootloader chưa khoá)."""
    needed = []
    for rec in (records or ()):
        if not isinstance(rec, dict):
            continue
        db_row = rec.get("db") if isinstance(rec.get("db"), dict) else {}
        inf = _parse_dev_info_dict(rec.get("info") if rec.get("info") is not None else db_row.get("info"))
        sugg = rec.get("suggest") if isinstance(rec.get("suggest"), dict) else (
            rec.get("stock_fw") if isinstance(rec.get("stock_fw"), dict) else (
                inf.get("stock_fw") if isinstance(inf.get("stock_fw"), dict) else {}
            )
        )
        raw_cert = rec.get("cert") if rec.get("cert") is not None else inf.get("cert")
        cert_obj = raw_cert if isinstance(raw_cert, dict) else {}
        cert_val = str(cert_obj.get("cert") if cert_obj else (raw_cert if isinstance(raw_cert, str) else "")).strip().lower()
        cert_why = str(cert_obj.get("why") or "").strip()
        spoofed = bool(rec.get("spoofed_rom") or cert_obj.get("spoofed_rom") or inf.get("spoofed_rom"))
        bl_unlocked = any(
            obj.get(k) is False
            for obj in (rec, inf, cert_obj, sugg, rec.get("flash") if isinstance(rec.get("flash"), dict) else {})
            if isinstance(obj, dict)
            for k in ("bootloader_relocked", "relocked", "bootloader_locked")
        ) or bool(
            cert_why
            and re.search(
                r"bootloader\s*(đã\s*mở\s*khoá|chưa\s*khoá|unlocked)|verifiedbootstate\s*=\s*(orange|red|yellow)|chưa\s*khoá\s*—\s*chưa\s*qua",
                cert_why,
                re.I,
            )
        )
        if not (cert_val == "no" or spoofed or bl_unlocked or rec.get("needs_rom") or rec.get("needs_stock_rom")):
            continue
        serial = str(rec.get("serial") or db_row.get("serial") or "").strip()
        label = str(rec.get("label") or db_row.get("label") or rec.get("display") or serial or "?").strip()
        model = str(sugg.get("model") or rec.get("model") or "Chưa rõ").strip()
        csc = str(sugg.get("csc_goi_y") or sugg.get("csc") or rec.get("csc_goi_y") or rec.get("csc") or "—").strip()
        reasons = []
        if bl_unlocked:
            reasons.append("chờ khoá bootloader")
        if spoofed:
            reasons.append("ROM giả/spoof")
        if cert_val == "no" and not reasons:
            reasons.append("cert=no")
        elif cert_val == "no" and "cert=no" not in reasons:
            reasons.append("cert=no")
        reason_txt = ", ".join(reasons) if reasons else "cần nạp lại ROM gốc"
        needed.append({
            "serial": serial,
            "label": label,
            "model": model,
            "csc": csc,
            "cert": cert_val,
            "spoofed_rom": spoofed,
            "bootloader_unlocked": bl_unlocked,
            "reason": reason_txt,
        })
    cnt = len(needed)
    headline = f"⚠ {cnt} bo cần nạp lại ROM gốc" if cnt > 0 else "✅ Chưa phát hiện bo nào cần nạp lại ROM gốc"
    lines = [
        f"• {x['label']} ({x['serial'] or '?'}) → {x['model']} · CSC {x['csc']} [{x['reason']}]"
        for x in needed
    ]
    return {"count": cnt, "headline": headline, "items": needed, "lines": lines}


# ---------------------------------------------------------------- giao diện
class App:
    def __init__(self, auto=False, start_min=False, post_update=False):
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
        self.tab_lan = tk.Frame(self.nb, bg=BG)
        self.nb.add(self.tab_srv, text="🖥 Máy chủ & dịch vụ")
        self.nb.add(self.tab_cai, text="📱 Nhận diện & Cài máy")
        self.nb.add(self.tab_rom, text="💿 ROM & Root")
        self.nb.add(self.tab_lan, text="🌐 Box P30 LAN")

        # -------- Tab 1: Máy chủ & dịch vụ (giữ nguyên 100% giao diện & giám sát) --------
        t1 = self.tab_srv
        top = tk.Frame(t1, bg=BG); top.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(top, text="🐋 CloudBlue · máy chủ MÁY THẬT", fg=BLUE, bg=BG, font=("Segoe UI", 17, "bold")).pack(side="left")
        tk.Label(top, text=f"  {self.db.node or '?'} · {self.c.get('PUBLIC_BASE', '')} · bảng {VER} · Box P30 LAN {LAN_VER}", fg=MUTED, bg=BG, font=("Segoe UI", 10)).pack(side="left", pady=(6, 0))
        # dải "chỉ admin thử"
        self.ban = tk.Frame(t1, bg=CARD); self.ban.pack(fill="x", padx=14, pady=6)
        self.ban_lbl = tk.Label(self.ban, text="🔒 Đang đọc chế độ cho thuê…", fg=FG, bg=CARD, font=("Segoe UI", 12, "bold"), anchor="w", justify="left")
        self.ban_lbl.pack(side="left", padx=12, pady=10, fill="x", expand=True)
        self.ban_btn = tk.Button(self.ban, text="…", command=self.toggle_sale, bg="#1e2a44", fg=FG, relief="flat", padx=12, pady=6, font=("Segoe UI", 10, "bold"))
        self.ban_btn.pack(side="right", padx=12)
        # nút
        bar = tk.Frame(t1, bg=BG); bar.pack(fill="x", padx=14, pady=4)
        def btn(t, cmd, col=BLUE):
            b = tk.Button(bar, text=t, command=cmd, bg=col, fg="white", relief="flat", padx=12, pady=7, font=("Segoe UI", 10, "bold"), activebackground=col)
            b.pack(side="left", padx=(0, 6)); return b
        btn("▶ Bật tất cả", lambda: self.run_bg(self.start_all), OK)
        btn("■ Tắt tất cả", self.stop_all_ask, BAD)
        btn("↻ Bật lại", lambda: self.run_bg(self.restart_all), "#6366f1")
        btn("🧰 Nhận diện & Cài máy", lambda: self.nb.select(self.tab_cai), "#0ea5e9")
        btn("🌐 Box P30 LAN", lambda: self.nb.select(self.tab_lan), "#0891b2")
        btn("🛡 Ẩn root & Play Integrity", self.act_integrity_all, "#2563eb")
        btn("💿 ROM gốc cần nạp", self.act_show_stock_fw, "#0f766e")
        btn("🔄 Cập nhật & A→Z", self.act_update_software, "#d97706")
        btn("📂 Nhật ký", lambda: os.startfile(LOGS) if os.path.isdir(LOGS) else None, "#334155")
        btn("🌍 Admin", lambda: webbrowser.open("https://cloudblue.vn/"), "#334155")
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
        f2 = tk.LabelFrame(t1, text=" Điện thoại thật đang nối vào máy này (USB & Box P30 LAN) ", bg=BG, fg=MUTED, font=("Segoe UI", 10)); f2.pack(fill="both", expand=True, padx=14, pady=6)
        self.box_sum_lbl = tk.Label(f2, text="Box: đang đọc cấu hình khe…", fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 9, "bold"))
        self.box_sum_lbl.pack(fill="x", padx=8, pady=(4, 0))
        self.bench_row = tk.Frame(f2, bg=BG)                             # #388: chỉ hiện khi có máy cắm ở đây mà chưa lên web
        self.bench_lbl = tk.Label(self.bench_row, text="", fg=BLUE, bg=BG, anchor="w", justify="left", font=("Segoe UI", 9, "bold"))
        self.bench_lbl.pack(side="left", fill="x", expand=True)
        tk.Button(self.bench_row, text="⬆ Đưa lên web", command=self.act_bench_publish, bg=BLUE, fg="white", relief="flat", padx=12,
                  font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="right")
        self.stock_need_lbl = tk.Label(f2, text="💿 ROM gốc: đang kiểm tra…", fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 9, "bold"))
        self.stock_need_lbl.pack(fill="x", padx=8, pady=(2, 0))
        cols = ("khe", "may", "serial", "rom_goc", "usb", "kho", "ai")
        self.tv = ttk.Treeview(f2, columns=cols, show="headings", height=5)
        for c_, t_, w_ in (("khe", "Khe", 85), ("may", "Máy", 170), ("serial", "Serial", 125), ("rom_goc", "ROM gốc cần nạp", 185), ("usb", "Kết nối (USB / LAN)", 180), ("kho", "Trong kho", 175), ("ai", "Ai đang dùng", 175)):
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

        # -------- Tab 4: Box P30 LAN (14/12d) --------
        self._build_lan_tab()

        self.say(f"Bảng máy thật {VER} · thư mục {B} · python {PY}")
        if self.caimay_err: self.say(f"⚠ Không nhúng được cai-may-that.pyw: {self.caimay_err}")
        if not self.db.ok(): self.say("⚠ cloudphone.conf thiếu SUPABASE_URL / khoá dịch vụ — không đọc được kho máy và chế độ cho thuê")
        if post_update:
            self.say("♻ Bảng Máy Thật bản mới đã mở → tự động chạy tiếp A→Z (dịch vụ + Box P30 LAN + 🛡 Ẩn root & Play Integrity)…")
            self.r.after(800, lambda: self.run_bg(lambda: self._run_post_update_az(relaunch_done=True)))
        elif auto:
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
        self.rom_need_box = tk.Frame(f_rom, bg="#0f2e1c", padx=10, pady=8)
        self.rom_need_box.pack(fill="x", padx=10, pady=(10, 4))
        self.rom_need_lbl = tk.Label(
            self.rom_need_box, text="✅ Chưa phát hiện bo nào cần nạp lại ROM gốc",
            fg="#bbf7d0", bg="#0f2e1c", anchor="w", font=("Segoe UI", 10, "bold"),
        )
        self.rom_need_lbl.pack(fill="x")
        self.rom_need_list = tk.Label(
            self.rom_need_box, text="Chỉ hiển thị trạng thái (mỗi lần nạp đúng 1 bo RẢNH, bắt buộc khoá bootloader, KHÔNG root).",
            fg="#cbd5e1", bg="#0f2e1c", anchor="w", justify="left", wraplength=920, font=("Consolas", 9),
        )
        self.rom_need_list.pack(fill="x", pady=(3, 0))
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
        rbtn(rbar, "♻ Khôi phục ROM gốc (1 bo rảnh, KHÔNG root)", (cm.act_stock_restore if (cm and hasattr(cm, "act_stock_restore")) else lambda: None), "#059669", enabled=bool(cm and hasattr(cm, "act_stock_restore")))
        rbtn(rbar, "💿 ROM gốc cần nạp", self.act_show_stock_fw, "#0f766e", enabled=True)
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

    # ---- Tab 4: Box P30 LAN (14/12d)
    def _build_lan_tab(self):
        t4 = self.tab_lan
        hdr = tk.Frame(t4, bg=BG); hdr.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(hdr, text="🌐 Tích hợp LAN cho Box Phone Farm P30 (OTG / Ethernet · ADB TCP)", fg=BLUE, bg=BG, font=("Segoe UI", 15, "bold")).pack(side="left")
        tk.Label(hdr, text=f"  bản {LAN_VER}", fg=MUTED, bg=BG, font=("Segoe UI", 10)).pack(side="left", pady=(4, 0))

        # Thanh chẩn đoán mạng & COM CH340 của Box P30
        f_net = tk.LabelFrame(t4, text=" Mạng LAN máy chủ & cổng điều khiển Box P30 ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_net.pack(fill="x", padx=14, pady=5)
        self.lan_net_lbl = tk.Label(f_net, text="Đang đọc card mạng LAN & cổng COM Box P30…", fg=FG, bg=CARD, anchor="w", justify="left", font=("Consolas", 9), padx=10, pady=8)
        self.lan_net_lbl.pack(fill="x", padx=8, pady=6)

        # Cấu hình quét LAN (cloudphone.conf)
        lc = reallan.lan_cfg(self.c) if reallan is not None else {"on": True, "subnets": [], "hosts": [], "ports": [5555], "prefer_lan": False}
        f_cfg = tk.LabelFrame(t4, text=" Cấu hình tự quét & kết nối Box P30 LAN (lưu vào cloudphone.conf) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_cfg.pack(fill="x", padx=14, pady=5)

        r1 = tk.Frame(f_cfg, bg=BG); r1.pack(fill="x", padx=10, pady=(6, 4))
        self.v_lan_on = tk.BooleanVar(value=bool(lc["on"]))
        self.v_lan_pref = tk.BooleanVar(value=bool(lc["prefer_lan"]))
        tk.Checkbutton(r1, text="Tự động quét & giữ kết nối Box P30 LAN (REAL_LAN=1)", variable=self.v_lan_on, bg=BG, fg=FG, selectcolor=CARD,
                       activebackground=BG, activeforeground=FG, font=("Segoe UI", 10, "bold")).pack(side="left", padx=(0, 18))
        tk.Checkbutton(r1, text="Ưu tiên đường LAN khi máy nối cả USB + LAN (REAL_LAN_PREFER=1)", variable=self.v_lan_pref, bg=BG, fg=FG, selectcolor=CARD,
                       activebackground=BG, activeforeground=FG, font=("Segoe UI", 9)).pack(side="left")

        r2 = tk.Frame(f_cfg, bg=BG); r2.pack(fill="x", padx=10, pady=3)
        tk.Label(r2, text="Dải mạng / IP Box P30 (trống = tự dò LAN):", fg=MUTED, bg=BG, width=36, anchor="w", font=("Segoe UI", 9)).pack(side="left")
        self.e_lan_sub = tk.Entry(r2, bg=CARD, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 10))
        self.e_lan_sub.insert(0, ", ".join(lc["subnets"]))
        self.e_lan_sub.pack(side="left", fill="x", expand=True, padx=(0, 12), ipady=4)
        tk.Label(r2, text="Cổng ADB:", fg=MUTED, bg=BG, font=("Segoe UI", 9)).pack(side="left")
        self.e_lan_ports = tk.Entry(r2, bg=CARD, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 10), width=14)
        self.e_lan_ports.insert(0, ",".join(str(p) for p in lc["ports"]))
        self.e_lan_ports.pack(side="left", padx=(6, 0), ipady=4)

        r3 = tk.Frame(f_cfg, bg=BG); r3.pack(fill="x", padx=10, pady=(3, 6))
        tk.Label(r3, text="IP cố định thêm (vd 192.168.1.101, ...):", fg=MUTED, bg=BG, width=36, anchor="w", font=("Segoe UI", 9)).pack(side="left")
        self.e_lan_hosts = tk.Entry(r3, bg=CARD, fg=FG, insertbackground=FG, relief="flat", font=("Consolas", 10))
        self.e_lan_hosts.insert(0, ", ".join(lc["hosts"]))
        self.e_lan_hosts.pack(side="left", fill="x", expand=True, ipady=4)

        bbar = tk.Frame(f_cfg, bg=BG); bbar.pack(fill="x", padx=10, pady=(2, 8))
        def lbtn(text, cmd, col):
            b = tk.Button(bbar, text=text, command=cmd, bg=col, fg="white", relief="flat", padx=12, pady=6, font=("Segoe UI", 9, "bold"), activebackground=col)
            b.pack(side="left", padx=(0, 8)); return b
        lbtn("🔍 Quét Box P30 LAN ngay", self.act_lan_scan, OK)
        lbtn("⚡ Bật ADB LAN (5555) cho máy USB", self.act_lan_enable_usb, BLUE)
        lbtn("➕ Nối 1 IP thủ công", self.act_lan_add_ip, "#0891b2")
        lbtn("🧹 Ngắt LAN offline", self.act_lan_clean_offline, "#475569")
        lbtn("💾 Lưu cấu hình LAN", self.act_lan_save, "#7c3aed")

        self.lan_status_lbl = tk.Label(f_cfg, text="Sẵn sàng — cắm dây mạng LAN Box P30 chung Router với máy chủ rồi bấm « 🔍 Quét Box P30 LAN ngay ».",
                                       fg=MUTED, bg=BG, anchor="w", font=("Segoe UI", 9))
        self.lan_status_lbl.pack(fill="x", padx=10, pady=(0, 6))

        # Bảng thiết bị Box P30 (USB & LAN)
        f_lt = tk.LabelFrame(t4, text=" Danh sách máy Box P30 (ánh xạ tự động Serial gốc ↔ IP LAN — đổi IP DHCP không mất đơn) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_lt.pack(fill="both", expand=True, padx=14, pady=5)
        lcols = ("sr", "model", "via", "ip", "mac", "st")
        self.lan_tv = ttk.Treeview(f_lt, columns=lcols, show="headings", height=7)
        for cid, title, w in (("sr", "Serial gốc (kho)", 175), ("model", "Mẫu máy", 150), ("via", "Đường nối", 130),
                              ("ip", "Địa chỉ LAN (IP:Port)", 175), ("mac", "MAC (eth0)", 135), ("st", "Trạng thái", 140)):
            self.lan_tv.heading(cid, text=title); self.lan_tv.column(cid, width=w, anchor="w")
        self.lan_tv.pack(fill="both", expand=True, padx=8, pady=6)

        # Hướng dẫn nhanh Box P30
        f_h = tk.LabelFrame(t4, text=" Hướng dẫn nhanh Box P30 (USB ↔ OTG/LAN) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_h.pack(fill="x", padx=14, pady=(2, 10))
        guide = (
            "1. Cắm dây mạng LAN của Box P30 vào CÙNG Router / Switch với máy tính chủ này (cùng lớp mạng, vd 192.168.1.x).\n"
            "2. Nếu máy trong Box P30 chưa mở sẵn cổng ADB 5555: để Box ở chế độ USB → bấm « ⚡ Bật ADB LAN (5555) cho máy USB » (máy đã root Magisk sẽ tự lưu qua mọi lần khởi động lại nhờ cbguard 14.12d).\n"
            "3. Chuyển Box P30 sang chế độ OTG / LAN (nút chuyển trên box hoặc phần mềm điều khiển mạch box) → bấm « 🔍 Quét Box P30 LAN ngay ». CloudBlue tự nối và giữ nguyên 1 serial gốc kể cả khi đổi IP DHCP."
        )
        tk.Label(f_h, text=guide, fg=FG, bg=CARD, anchor="w", justify="left", wraplength=1180, font=("Segoe UI", 9), padx=10, pady=8).pack(fill="x", padx=8, pady=6)

        threading.Thread(target=self._refresh_lan_diag, daemon=True).start()

    def _refresh_lan_diag(self):
        if reallan is None:
            self.r.after(0, lambda: self.lan_net_lbl.config(text="⚠ Thiếu tệp reallan.py — bấm « 🔄 Cập nhật » ở tab 1 để tải bản mới.", fg=BAD))
            return
        ads = reallan.detect_local_adapters()
        coms = reallan.detect_p30_serial_ports()
        ad_txt = "  |  ".join(f"{a['name']}: {a['ip']} (dải {a['cidr']})" for a in ads) if ads else "(chưa nhận card mạng LAN nội bộ)"
        com_txt = ", ".join(coms) if coms else "không thấy (nếu dùng nút cứng trên Box P30 để chuyển USB ↔ LAN thì không cần cáp COM)"
        txt = f"Card mạng LAN: {ad_txt}\nCổng COM Box P30 (CH340): {com_txt}"
        self.r.after(0, lambda t=txt: self.lan_net_lbl.config(text=t, fg=FG))

    def _lan_form_updates(self):
        return {
            "REAL_LAN": "1" if self.v_lan_on.get() else "0",
            "REAL_LAN_PREFER": "1" if self.v_lan_pref.get() else "0",
            "REAL_LAN_SUBNETS": self.e_lan_sub.get().strip(),
            "REAL_LAN_HOSTS": self.e_lan_hosts.get().strip(),
            "REAL_LAN_PORTS": self.e_lan_ports.get().strip() or "5555",
        }

    def act_lan_save(self):
        if reallan is None:
            messagebox.showerror("Thiếu reallan.py", "Chưa có tệp reallan.py trong thư mục máy chủ."); return
        upd = self._lan_form_updates()
        ok = reallan.save_lan_conf(os.path.join(B, "cloudphone.conf"), upd)
        if ok:
            self.c = conf()
            self.lan_status_lbl.config(text="✓ Đã lưu cấu hình Box P30 LAN vào cloudphone.conf (bấm ↻ Bật lại ở tab 1 để cloudphoned áp dụng ngay).", fg=OK)
            self.say("💾 Đã lưu cấu hình Box P30 LAN vào cloudphone.conf")
        else:
            self.lan_status_lbl.config(text="✗ Chưa ghi được cloudphone.conf.", fg=BAD)

    def act_lan_scan(self):
        if reallan is None:
            messagebox.showerror("Thiếu reallan.py", "Chưa có tệp reallan.py."); return
        upd = self._lan_form_updates()
        cfg_tmp = dict(self.c); cfg_tmp.update(upd)
        self.lan_status_lbl.config(text="⏳ Đang quét dải mạng LAN tìm Box P30 (mở cổng ADB 5555)…", fg=WARN)

        def w():
            adb_ensure()
            res = reallan.scan_and_connect(cfg=cfg_tmp, adb_exe=ADB, home=B, full=True, log=self.say)
            devs = adb_devices()
            n_lan = sum(1 for v in devs.values() if v.get("via") in ("lan", "usb+lan"))
            msg = (f"✓ Đã quét {res['scanned']} địa chỉ · mở cổng ADB: {len(res['open'])} · "
                   f"nối mới: {len(res['connected'])} · tổng máy LAN đang thấy: {n_lan}")
            self.say("🌐 Box P30 LAN: " + msg)
            self.r.after(0, lambda m=msg: self.lan_status_lbl.config(text=m, fg=OK if (res["open"] or n_lan) else WARN))
            self._refresh_lan_diag()
        self.run_bg(w)

    def act_lan_enable_usb(self):
        if reallan is None:
            messagebox.showerror("Thiếu reallan.py", "Chưa có tệp reallan.py."); return
        ports = reallan.lan_cfg(dict(self.c, **self._lan_form_updates()))["ports"]
        port = ports[0] if ports else 5555
        if not messagebox.askyesno(
            "Bật ADB LAN cho máy đang cắm USB",
            f"Bật cổng ADB TCP {port} (và lưu bền vững qua khởi động lại cho máy đã root Magisk) cho TẤT CẢ điện thoại đang cắm USB?\n\n"
            "Sau bước này, bạn chỉ cần chuyển Box P30 sang chế độ OTG / LAN rồi bấm « 🔍 Quét Box P30 LAN ngay ».",
        ):
            return
        self.lan_status_lbl.config(text=f"⏳ Đang bật ADB LAN cổng {port} cho các máy đang cắm USB…", fg=WARN)

        def w():
            devs = adb_devices()
            usb_list = [(sr, v) for sr, v in devs.items() if v.get("state") == "device" and v.get("via") in ("usb", "usb+lan")]
            if not usb_list:
                self.r.after(0, lambda: self.lan_status_lbl.config(text="⚠ Không thấy máy USB nào ở trạng thái device.", fg=WARN))
                return
            ok_n = 0
            for sr, v in usb_list:
                r = reallan.enable_phone_lan_adb(v.get("target") or sr, port=port, adb_exe=ADB, home=B)
                if r.get("ok"): ok_n += 1
                self.say(f"⚡ {sr}: {r.get('msg')}")
            msg = f"✓ Đã bật ADB LAN ({port}) cho {ok_n}/{len(usb_list)} máy USB — giờ có thể chuyển Box P30 sang chế độ LAN/OTG."
            self.r.after(0, lambda m=msg: self.lan_status_lbl.config(text=m, fg=OK if ok_n else BAD))
        self.run_bg(w)

    def act_lan_add_ip(self):
        if reallan is None:
            messagebox.showerror("Thiếu reallan.py", "Chưa có tệp reallan.py."); return
        raw = simpledialog.askstring("Nối máy Box P30 theo IP", "Nhập IP hoặc IP:cổng (vd 192.168.1.50 hoặc 192.168.1.50:5555):", parent=self.r)
        if not raw or not raw.strip():
            return
        val = raw.strip()
        if ":" not in val:
            ports = reallan.lan_cfg(self.c)["ports"]
            val = f"{val}:{ports[0] if ports else 5555}"
        if not reallan.is_lan_target(val):
            messagebox.showerror("Sai địa chỉ IP", f"Địa chỉ « {val} » không phải IP LAN hợp lệ."); return
        cur = [x.strip() for x in re.split(r"[,;\n]+", self.e_lan_hosts.get()) if x.strip()]
        if val not in cur:
            cur.append(val)
            self.e_lan_hosts.delete(0, "end"); self.e_lan_hosts.insert(0, ", ".join(cur))
        self.act_lan_save()
        self.lan_status_lbl.config(text=f"⏳ Đang nối tới {val}…", fg=WARN)

        def w():
            adb_ensure()
            res = reallan.scan_and_connect(cfg=dict(self.c, REAL_LAN_HOSTS=val), adb_exe=ADB, home=B, full=False, log=self.say)
            ok = val in res["connected"] or val in res["already"]
            msg = f"✓ Đã nối {val}" if ok else f"✗ Không nối được {val} (kiểm tra máy cùng mạng LAN và mở cổng ADB)"
            self.say("🌐 " + msg)
            self.r.after(0, lambda m=msg, k=ok: self.lan_status_lbl.config(text=m, fg=OK if k else BAD))
        self.run_bg(w)

    def act_lan_clean_offline(self):
        def w():
            if not os.path.isfile(ADB): return
            r = subprocess.run([ADB, "devices"], capture_output=True, timeout=15, creationflags=NOWIN, env=svc_env(), cwd=B)
            out = (r.stdout or b"").decode("utf-8", "replace")
            dropped = []
            for ln in out.splitlines()[1:]:
                p = ln.split()
                if len(p) >= 2 and p[1] == "offline" and ":" in p[0] and not p[0].lower().startswith(_EMU_PREFIXES):
                    subprocess.run([ADB, "disconnect", p[0]], capture_output=True, timeout=8, creationflags=NOWIN, env=svc_env(), cwd=B)
                    dropped.append(p[0])
            msg = f"🧹 Đã ngắt {len(dropped)} kết nối LAN offline." if dropped else "✓ Không có máy LAN nào bị offline."
            self.say(msg)
            self.r.after(0, lambda m=msg: self.lan_status_lbl.config(text=m, fg=OK))
        self.run_bg(w)

    def _run_real_az(self, reboot_idle=True):
        """14/12i · #157 · Tự chạy A→Z máy thật (Box P30 LAN + cbguard + 🛡 Ẩn root & Play Integrity) cho toàn bộ máy thật đang nối."""
        import importlib
        try:
            import realtools as _rt
            _rt = importlib.reload(_rt)
        except Exception as e:
            self.say(f"✗ Không nạp được realtools.py: {e}")
            return {"ok": False, "msg": str(e)}
        return _rt.real_az_all(
            B,
            adb=ADB,
            cfg=conf(),
            log=self.say,
            include_pif=True,
            reboot_idle=reboot_idle,
        )

    def _run_post_update_az(self, changed=None, bak_dir="", relaunch_done=False):
        """14/12i · #157 · Chạy tiếp trọn bộ A→Z sau khi cập nhật: bật/khởi động lại 3 dịch vụ → quét Box P30 LAN → cbguard + 🛡 Ẩn root & Play Integrity."""
        self.c = conf()
        self.say("🚀 [A→Z 1/3] Khởi động lại dịch vụ CloudBlue với bản mới nhất…")
        self.restart_all()
        time.sleep(2)
        self.say("🚀 [A→Z 2/3] Quét Box P30 LAN & tự xử lý cbguard + 🛡 Ẩn root & Play Integrity cho toàn bộ máy thật…")
        az = self._run_real_az(reboot_idle=True)
        self.say("🚀 [A→Z 3/3] Hoàn tất kiểm tra & đồng bộ trạng thái bảng.")
        self.last_db = 0
        summary = (
            (f"Đã cập nhật {len(changed)} tệp:\n• " + "\n• ".join(changed) + (f"\n(Bản cũ: {bak_dir})\n\n" if bak_dir else "\n\n") if changed else
             ("Bảng bản mới đã khởi chạy lại và hoàn tất A→Z!\n\n" if relaunch_done else "Phần mềm đã ở bản mới nhất — đã tự chạy xong A→Z!\n\n"))
            + az.get("msg", "")
        )
        self.r.after(0, lambda n=summary: messagebox.showinfo("Cập nhật & A→Z xong", n))

    def _relaunch_post_update(self):
        """14/12i · Tự đóng bản cũ & mở bản mới kèm --post-update để chạy tiếp A→Z trong code mới."""
        exe = PYW if os.path.isfile(PYW) else PY
        release_single_instance()
        try:
            subprocess.Popen(
                [exe, os.path.abspath(__file__), "--post-update"],
                cwd=B, env=svc_env(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True, creationflags=(0x00000008 | 0x00000200),
            )
            self.r.after(200, lambda: (self.r.destroy(), os._exit(0)))
            return True
        except Exception as e:
            self.say(f"⚠ Không tự mở lại bảng mới ({e}) — tiếp tục chạy A→Z ngay trong bảng hiện tại…")
            return False

    def _stock_fw_for_row(self, d, a):
        """Chỉ đọc: suy ra kết quả suggest_stock_firmware cho 1 bo (từ info.stock_fw hoặc info/adb)."""
        inf = {}
        raw_i = (d or {}).get("info")
        if isinstance(raw_i, dict):
            inf = raw_i
        elif isinstance(raw_i, str) and raw_i.strip():
            try:
                parsed = json.loads(raw_i)
                if isinstance(parsed, dict):
                    inf = parsed
            except Exception:
                inf = {}
        if isinstance(inf.get("stock_fw"), dict) and inf["stock_fw"].get("model"):
            return inf["stock_fw"]
        if _rt_stock is not None and hasattr(_rt_stock, "suggest_stock_firmware"):
            return _rt_stock.suggest_stock_firmware({
                "hw_board": inf.get("hw_board") or "",
                "chip_family": inf.get("chip_family") or "",
                "real_hw_model": inf.get("real_hw_model") or "",
                "bootloader": inf.get("hw_bootloader") or "",
                "model": inf.get("model") or (a or {}).get("model") or "",
            })
        return {"model": "", "csc_goi_y": "XXV", "android_max": "", "nguon_tai": [], "display": "—"}

    def _update_stock_need_ui(self):
        summary = summarize_stock_rom_needed(getattr(self, "_last_stock_records", None) or [])
        cnt = summary["count"]
        if hasattr(self, "stock_need_lbl"):
            if cnt > 0:
                self.stock_need_lbl.config(
                    text=f"{summary['headline']} — mở tab 💿 ROM & Root để xem danh sách & nạp từng bo RẢNH (KHÔNG root)",
                    fg=WARN,
                )
            else:
                self.stock_need_lbl.config(text=summary["headline"], fg=OK)
        if hasattr(self, "rom_need_box") and hasattr(self, "rom_need_lbl") and hasattr(self, "rom_need_list"):
            if cnt > 0:
                self.rom_need_box.config(bg="#451a03")
                self.rom_need_lbl.config(
                    text=f"{summary['headline']} (chọn đúng 1 bo RẢNH ở tab 2 rồi bấm ♻ Khôi phục ROM gốc, KHÔNG root)",
                    fg="#fde68a", bg="#451a03",
                )
                shown = summary["lines"][:12]
                if len(summary["lines"]) > 12:
                    shown.append(f"… và {len(summary['lines']) - 12} bo khác (bấm « 💿 ROM gốc cần nạp » để xem đủ).")
                self.rom_need_list.config(text="\n".join(shown), fg="#fef3c7", bg="#451a03")
            else:
                self.rom_need_box.config(bg="#0f2e1c")
                self.rom_need_lbl.config(text=summary["headline"], fg="#bbf7d0", bg="#0f2e1c")
                self.rom_need_list.config(
                    text="Chỉ hiển thị trạng thái (mỗi lần nạp đúng 1 bo RẢNH, bắt buộc khoá bootloader, KHÔNG root).",
                    fg="#cbd5e1", bg="#0f2e1c",
                )

    def act_show_stock_fw(self):
        """Admin [máy thật]: CHỈ HIỆN bảng gợi ý ROM gốc cần nạp cho từng bo (KHÔNG tự tải / KHÔNG tự chạy)."""
        rows = getattr(self, "_last_stock_rows", None) or []
        if not rows:
            messagebox.showinfo("💿 ROM gốc cần nạp", "Chưa có dữ liệu bo nào. Chờ bảng quét xong rồi bấm lại (chỉ hiển thị, không tự chạy).")
            return
        summary = summarize_stock_rom_needed(getattr(self, "_last_stock_records", None) or [])
        lines = [
            f"{summary['headline']}",
            "GỢI Ý ROM GỐC CẦN NẠP THEO TỪNG BO (CHỈ HIỆN — KHÔNG TỰ CHẠY):",
            "⚠ KHÔNG tráo chéo bản F (VN/Quốc tế · CSC XXV) ↔ bản N (Hàn Quốc · CSC KOO).",
            "⚠ Luôn ưu tiên đối chiếu dòng PRODUCT NAME trên màn hình Download Mode.",
            "",
        ]
        if summary["count"] > 0:
            lines.append("DANH SÁCH BO CẦN NẠP LẠI ROM GỐC:")
            lines.extend(summary["lines"][:20])
            lines.append("")
        lines.append("TẤT CẢ BO ĐANG THEO DÕI:")
        for khe, lbl, sr, sugg in rows:
            lines.append(
                f"• [{khe}] {lbl} ({sr}) → {sugg.get('display') or 'Chưa rõ'} "
                f"[CSC: {sugg.get('csc_goi_y') or '?'} · {sugg.get('android_max') or '?'} · nguồn: {sugg.get('source') or '?'}]"
            )
        messagebox.showinfo("💿 ROM gốc cần nạp (chỉ hiển thị)", "\n".join(lines[:40]))

    def act_integrity_all(self):
        if not messagebox.askyesno(
            "🛡 Ẩn root & Play Integrity (tất cả máy thật)",
            "Tự động quét USB + Box P30 LAN và chạy trọn bộ cho TẤT CẢ điện thoại thật đã root:\n"
            "• Cập nhật cbguard + che bootloader/Knox (resetprop)\n"
            "• Bật Magisk Zygisk + Enforce DenyList cho mọi app/game chưa cấp root\n"
            "• Cài / làm mới PlayIntegrityFork & vân tay Play Integrity\n"
            "• Máy đang có khách thuê được giữ nguyên phiên (không khởi động lại).\n\nBắt đầu ngay?",
        ):
            return
        def w():
            az = self._run_real_az(reboot_idle=True)
            self.r.after(0, lambda m=az.get("msg", "Xong"): messagebox.showinfo("🛡 Ẩn root & Play Integrity", m))
        self.run_bg(w)

    def act_update_software(self):
        if not messagebox.askyesno(
            "Cập nhật & Tự chạy A→Z (CloudBlue Máy Thật)",
            "Tải bản mới nhất từ GitHub (gồm realphone, realtools, reallan, panel, setup.ps1, cloudphoned, cpapi, bluestream, bảng máy thật), "
            "sao lưu bản cũ vào logs rồi TỰ ĐỘNG chạy A→Z:\n"
            "• Khởi động lại dịch vụ\n"
            "• Tự quét Box P30 LAN + cập nhật cbguard\n"
            "• Tự xử lý 🛡 Ẩn root & Play Integrity cho toàn bộ máy thật đang cắm?",
        ):
            return

        def w():
            ts = time.strftime("%Y%m%d-%H%M%S")
            bak_dir = os.path.join(LOGS, f"backup-update-{ts}")
            os.makedirs(bak_dir, exist_ok=True)
            changed = []
            self_changed = False
            self.say("🔄 Đang tải bản mới nhất từ GitHub…")
            for rel, local in UPDATE_FILES:
                try:
                    data = fetch_github_file(rel, self.c)
                    if local.endswith((".py", ".pyw")):
                        ast.parse(data.decode("utf-8-sig"))
                    elif local.endswith(".ps1") and len(data) < 5000:
                        raise ValueError("setup.ps1 tải về quá ngắn")
                    dst = os.path.join(B, local)
                    old = open(dst, "rb").read() if os.path.isfile(dst) else None
                    if old == data:
                        continue
                    if old is not None:
                        shutil.copy2(dst, os.path.join(bak_dir, local))
                    tmp = dst + f".tmp.{os.getpid()}"
                    with open(tmp, "wb") as f:
                        f.write(data)
                    os.replace(tmp, dst)
                    changed.append(local)
                    if local == "bang-may-that.pyw":
                        self_changed = True
                    self.say(f"  ✓ đã cập nhật {local} ({len(data):,} byte)")
                except Exception as e:
                    self.say(f"  ✗ lỗi tải {local}: {e}")
            if self_changed:
                self.say(f"✓ Đã cập nhật {len(changed)} tệp (gồm bang-may-that.pyw) → tự mở lại bảng bản mới để chạy tiếp A→Z…")
                if self._relaunch_post_update():
                    return
            if changed:
                self.say(f"✓ Đã cập nhật {len(changed)} tệp (bản cũ lưu ở {bak_dir}) → bắt đầu tự chạy A→Z…")
            else:
                self.say("✓ Phần mềm đã đang ở bản mới nhất → tự chạy A→Z (dịch vụ + Box P30 LAN + 🛡 Ẩn root & Play Integrity)…")
            self._run_post_update_az(changed=changed, bak_dir=bak_dir)
        self.run_bg(w)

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

    def act_bench_publish(self):
        todo = list(getattr(self, "bench", None) or [])
        if not todo: return
        warn = "\n\n⚠ Đang MỞ BÁN: máy Sẵn sàng thì khách thuê được ngay. Đừng rút box khi có khách." if getattr(self, "real_on", None) else ""
        if not messagebox.askokcancel("Đưa lên web", "Đưa các máy này lên web ngay ở máy tính này?\n\n" + "\n".join("  • " + x[2] for x in todo[:24])
                                      + "\n\nNếu bạn sắp cắm box sang máy chủ 93 thì không cần bấm, sang đó tự lên." + warn, parent=self.r): return
        def go():
            for sr, mid, lb in todo: self.say("⬆ " + self.db.add_device(sr, mid, lb))
            self.last_db = 0
        self.run_bg(go)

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
        devs = adb_devices(); self.usb_sam = usb_samsung()
        rows, seen, real_on, real_boxes, err = [], None, getattr(self, "real_on", None), getattr(self, "real_boxes", []), ""
        if self.db.ok() and now - self.last_db >= 20:
            try:
                st_d = self.db.settings()
                real_on = str(st_d.get("real_on", "true")).lower() != "false"
                real_boxes = st_d.get("real_boxes") if isinstance(st_d.get("real_boxes"), list) else []
                self.real_boxes = real_boxes
                rows = self.db.devices(); seen = self.db.node_seen(); self.last_db = now
                self.cache = (rows, seen)
            except Exception as e:
                err = str(e)
        elif hasattr(self, "cache"):
            rows, seen = self.cache
        if now - getattr(self, "last_pub", 0) >= 60:                    # khách vào được máy chủ không (đi qua đường hầm Cloudflare)
            self.last_pub = now; self.pub = pub_probe(self.c.get("PUBLIC_BASE", ""))
        self.r.after(0, lambda: self.paint(pr, devs, rows, seen, real_on, err, real_boxes))

    def paint(self, pr, devs, rows, seen, real_on, err, real_boxes=None):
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
        box_by_sr = {}
        box_sum_txt = ""
        if reallan is not None and hasattr(reallan, "resolve_box_slots"):
            try:
                bres = reallan.resolve_box_slots(boxes_cfg=real_boxes or [], seen_devs=devs, db_devs=rows, node_id=self.db.node or "")
                box_by_sr = bres.get("by_serial") or {}
                box_sum_txt = "   |   ".join(b.get("summary") or "" for b in (bres.get("boxes") or ()) if b.get("summary"))
            except Exception:
                pass
        if hasattr(self, "box_sum_lbl"):
            self.box_sum_lbl.config(
                text=(box_sum_txt or f"Đang thấy {len(devs)} máy thật"),
                fg=(WARN if "thiếu khe" in box_sum_txt else OK if "✅" in box_sum_txt else MUTED),
            )
        auto_add = str(self.c.get("REAL_AUTO_ADD", "1")).strip() != "0"
        self.bench = bench_list(devs, rows) if not err and self.db.ok() and hasattr(self, "cache") and not auto_add else []
        if not (real_boxes or []) and not any(a.get("via") in ("lan", "usb+lan") for a in devs.values()):   # chưa khai box, không máy LAN → đừng đếm « 0/20 thiếu khe »
            self.box_sum_lbl.config(text=f"Đang cắm USB: {len(devs)} máy", fg=OK if devs else MUTED)
        if self.bench:
            self.bench_lbl.config(text=f"✓ {len(self.bench)} máy nối tốt nhưng chưa lên web vì máy tính này chỉ để cài. Cắm box sang máy chủ 93 là tự lên.")
            if not self.bench_row.winfo_ismapped(): self.bench_row.pack(fill="x", padx=8, pady=(4, 0), after=self.box_sum_lbl)
        else: self.bench_row.pack_forget()
        self._last_stock_rows = []
        self._last_stock_records = []
        usb_sam = getattr(self, "usb_sam", None) or {}
        known = {s.lower() for s in set(devs) | set(by_sr)}
        usb_new = {(k if v == "android" else "download-mode " + k) for k, v in usb_sam.items() if k not in known}   # #352: cắm USB mà adb chưa thấy
        for sr in sorted(set(devs) | set(by_sr) | usb_new, key=lambda s: ((box_by_sr.get(s) or {}).get("slot") or 9999, s)):
            d = by_sr.get(sr) or {}; a = devs.get(sr) or {}
            via = a.get("via") or "usb"
            if a:
                if a.get("state") == "device":
                    if via == "lan":
                        usb = f"🌐 LAN {a.get('ip') or a.get('target')}"
                    elif via == "usb+lan":
                        usb = f"🔌+🌐 USB+LAN {a.get('ip')}"
                    else:
                        usb = "🔌 USB · đã cắm"
                elif a.get("state") == "unauthorized":
                    usb = "⚠ bấm 'Cho phép' trên ĐT"
                else:
                    usb = ("🌐 " if via == "lan" else "⚠ ") + a.get("state", "")
            else:
                usb = "⚠ Đang ở Download mode" if sr.startswith("download-mode ") else no_adb_text(sr, usb_sam)
            kho = kho_text(d, a, auto_add)
            who = (("admin thử" if d.get("who") == "admin" else "⚠ KHÁCH" if d.get("who") == "KHÁCH" else d.get("who") or "")
                   + (" · hết " + local_time(d["exp"]) if d.get("exp") else "")) if d.get("phone_id") else "—"
            sr_disp = "—" if sr.startswith("download-mode ") else sr if len(sr) <= 14 else sr[-10:]
            bi = box_by_sr.get(sr) or {}
            khe_disp = khe_text(bi, a)
            sugg = self._stock_fw_for_row(d, a)
            rom_goc_disp = sugg.get("display") or "—"
            lbl_disp = d.get("label") or a.get("model") or "?"
            if sr not in usb_new: self._last_stock_rows.append((khe_disp, lbl_disp, sr_disp, sugg))
            if sr not in usb_new: self._last_stock_records.append({"serial": sr, "label": lbl_disp, "info": d.get("info"), "suggest": sugg})
            self.tv.insert("", "end", values=(khe_disp, lbl_disp, sr_disp, rom_goc_disp, usb, kho, who))
        self._update_stock_need_ui()
        # Cập nhật bảng Tab 4 (Box P30 LAN)
        if hasattr(self, "lan_tv"):
            self.lan_tv.delete(*self.lan_tv.get_children())
            for sr, a in sorted(devs.items()):
                via = a.get("via") or "usb"
                via_txt = "🌐 Box P30 LAN" if via == "lan" else ("🔌+🌐 USB + LAN" if via == "usb+lan" else "🔌 USB")
                addr = (a.get("target") if via in ("lan", "usb+lan") and ":" in str(a.get("target") or "")
                        else (f"{a['ip']}:{a.get('port') or 5555}" if a.get("ip") else "—"))
                mac_raw = a.get("mac") or ""
                mac_fmt = ":".join(mac_raw[i:i+2] for i in range(0, 12, 2)) if len(mac_raw) == 12 else "—"
                st_txt = "✓ Sẵn sàng" if a.get("state") == "device" else f"⚠ {a.get('state') or '?'}"
                self.lan_tv.insert("", "end", values=(sr, a.get("model") or "?", via_txt, addr, mac_fmt, st_txt))

    def on_close(self):
        extra = "\n⚠ Tab Nhận diện & Cài máy đang có thao tác chạy (Root / Chuẩn bị / Kiểm)." if (self.caimay and getattr(self.caimay, "working", False)) else ""
        a = messagebox.askyesnocancel("Đóng bảng", "Thu nhỏ bảng xuống thanh tác vụ?" + extra + "\n\nCó = thu nhỏ (bảng vẫn tự canh dịch vụ)\nKhông = thoát bảng (dịch vụ VẪN chạy, không ai tự canh)\nHuỷ = ở lại")
        if a is None: return
        if a: self.r.iconify()
        else: self.r.destroy()


_MUTEX_H = None


def single_instance():
    global _MUTEX_H
    try:
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "CloudBlueBangMayThat")
        if h and ctypes.windll.kernel32.GetLastError() == 183:
            ctypes.windll.kernel32.CloseHandle(h)
            return False
        _MUTEX_H = h
        return True
    except Exception:
        return True


def release_single_instance():
    global _MUTEX_H
    try:
        if _MUTEX_H:
            ctypes.windll.kernel32.CloseHandle(_MUTEX_H)
            _MUTEX_H = None
    except Exception:
        pass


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
    _post_upd = "--post-update" in sys.argv
    _got = False
    for _ in range(16 if _post_upd else 1):
        if single_instance():
            _got = True; break
        if _post_upd:
            time.sleep(0.5)
    if not _got:
        if not _post_upd:
            try:
                r = tk.Tk(); r.withdraw(); messagebox.showinfo("CloudBlue", "Bảng máy thật đang mở rồi (xem thanh tác vụ).")
            except Exception: pass
        sys.exit(0)
    App(auto="--auto" in sys.argv, start_min="--min" in sys.argv, post_update=_post_upd).r.mainloop()

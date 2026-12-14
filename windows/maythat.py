# -*- coding: utf-8 -*-
# cb-gen: 2026121502
# =====================================================================================================
#  maythat.py — 📱 KẾT NỐI · KIỂM · CHUẨN BỊ ĐIỆN THOẠI THẬT / BOX PHONE (BlueReal) — CloudBlue 03/12l
#
#  Điện thoại thật (hoặc cả box phone 20 / 40 / 100 máy) cắm USB vào máy chủ Windows này. Công cụ làm CÙNG LÚC cho mọi máy đang cắm:
#    1. Đọc "adb devices": máy nào đã nối, máy nào chưa bấm Cho phép, máy nào offline, máy trùng số máy (box ROM chưa đổi serial).
#    2. Từng máy: bản Android (đã thử 10 · 12 · 15), mẫu máy, RAM, số nhân, màn hình, pin, khoá màn hình, đã qua cài đặt ban đầu chưa.
#    3. CHUẨN BỊ (tự chỉnh phần chỉnh được): tắt màn hình khoá kiểu vuốt · Android 11+ không tự thu hồi quyền gỡ lỗi USB sau 7 ngày.
#       Máy đang có khách thuê: CHỈ KIỂM, không đụng gì.
#    4. Thử lấy 1 hình màn hình (= đường điều khiển từ xa chạy được). Hình chỉ để kiểm, không lưu, không gửi đi đâu.
#    5. Đối chiếu kho trên web: máy đã ở kho chưa, mẫu trong kho có đúng bản Android của máy không.
#  Thêm máy vào kho + đặt giá: web Admin › 📱 Máy thật (có nút "Thêm tất cả").
#
#  Chạy tay trên máy chủ (PowerShell):
#      & "C:\Program Files\Python312\python.exe" C:\blue\maythat.py              kiểm + chuẩn bị mọi máy đang cắm
#      ... maythat.py --chi-kiem          chỉ kiểm, KHÔNG đổi gì trên máy
#      ... maythat.py --theo-doi          đứng chờ: cắm máy nào kiểm máy đó (Ctrl+C để dừng)
#      ... maythat.py --may <số máy>      chỉ 1 máy            ·  --huong-dan   in cách bật Gỡ lỗi USB
#  Web gọi qua cpapi (admin/real-check):  maythat.py --web [--chi-kiem]   → dòng CB_STEP / CB_JSON / CB_DONE.
#  Kết quả lần chạy gần nhất: C:\blue\logs\maythat.txt
# =====================================================================================================
import os, sys, re, json, time, shutil, subprocess
import urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor

MAYTHAT_VER = "03/12l"
WIN = os.name == "nt"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
CONF_F = os.path.join(B, "cloudphone.conf")
OUT_F = os.path.join(B, "logs", "maythat.txt")
NW = 0x08000000 if WIN else 0
UA = "cloudblue-maythat"
SERIAL_RX = r"[A-Za-z0-9._:-]{3,64}"
EMU = ("127.0.0.1:", "emulator-", "localhost:", "[::1]:")      # máy ảo của giả lập — không phải máy thật
ANDROID = {24: "7", 25: "7.1", 26: "8", 27: "8.1", 28: "9", 29: "10", 30: "11", 31: "12", 32: "12", 33: "13", 34: "14", 35: "15", 36: "16"}
TESTED = "10 · 12 · 15"
WORKERS = 8                                                    # số máy kiểm cùng lúc (box 100 máy ≈ 30–60 giây)
ENV = dict(os.environ, ADB_LOCAL_TRANSPORT_MAX_PORT="5553")     # như các dịch vụ CloudBlue: nếu chính công cụ này khởi động adb server thì server không tự dò cổng giả lập
_LOG = []

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)   # Windows: chữ Việt qua pipe / cửa sổ lệnh không văng lỗi
except Exception: pass


def say(*a):
    s = " ".join(str(x) for x in a); _LOG.append(s)
    print(s, flush=True)


def conf():
    c = {}
    try: raw = open(CONF_F, "rb").read().decode("utf-8", "replace")
    except OSError: return c
    for ln in raw.splitlines():
        ln = ln.lstrip("\ufeff")
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1); c[k.strip()] = v.strip()
    return c


def sb_get(c, q):
    """Đọc bảng trên web bằng khoá máy chủ → danh sách, hoặc None (chưa có khoá / không nối được). Chỉ ĐỌC."""
    url, key = (c.get("SUPABASE_URL") or "").rstrip("/"), c.get("SUPABASE_SERVICE_KEY") or ""
    if not url or not key: return None
    try:
        req = urllib.request.Request(url + "/rest/v1/" + q, headers={"apikey": key, "Authorization": "Bearer " + key, "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8", "replace") or "[]")
            return d if isinstance(d, list) else None
    except Exception:
        return None


def adb_exe():
    for p in (os.path.join(B, "platform-tools", "adb.exe" if WIN else "adb"), shutil.which("adb") or ""):
        if p and os.path.isfile(p): return p
    return ""


def run(args, timeout=20, binary=False):
    """→ (mã thoát, chữ in ra | bytes). Quá giờ = 124, không chạy được = 127."""
    try:
        r = subprocess.run(args, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL, creationflags=NW, env=ENV)
        out = r.stdout or b""
        return r.returncode, (out if binary else (out + (r.stderr or b"")).decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        return 124, (b"" if binary else "quá giờ")
    except OSError as e:
        return 127, (b"" if binary else str(e))


def list_devs(text):
    """Chữ của 'adb devices -l' → [{serial, state, model, tid}] — CHỈ điện thoại thật (bỏ máy ảo của giả lập)."""
    res = []
    for ln in (text or "").splitlines():
        p = ln.split()
        if len(p) < 2 or ln.startswith(("List ", "* ", "adb ")): continue
        sr, st = p[0], p[1]
        if st == "no" and len(p) > 2 and p[2].startswith("permissions"): st = "no permissions"
        if sr.startswith(EMU) or not re.fullmatch(SERIAL_RX, sr): continue
        get = lambda k: next((x.split(":", 1)[1] for x in p[2:] if x.startswith(k + ":")), "")
        res.append({"serial": sr, "state": st, "model": get("model").replace("_", " ")[:40], "tid": get("transport_id")[:8]})
    return res


def dup_serials(devs):
    """Số máy xuất hiện ≥ 2 lần (box ROM chưa đổi serial) — adb không phân biệt được từng máy."""
    seen, dup = set(), set()
    for d in devs:
        (dup if d["serial"] in seen else seen).add(d["serial"])
    return sorted(dup)


# 1 lệnh adb shell cho mỗi máy (không dùng dấu nháy → qua Windows không bị vỡ). Mỗi dòng "@@khoá=giá trị".
PROBE = ("echo @@rel=$(getprop ro.build.version.release); echo @@sdk=$(getprop ro.build.version.sdk); echo @@model=$(getprop ro.product.model); "
         "echo @@brand=$(getprop ro.product.manufacturer); echo @@abi=$(getprop ro.product.cpu.abi); echo @@size=$(wm size | tail -1); "
         "echo @@bat=$(dumpsys battery | grep -m1 level); echo @@temp=$(dumpsys battery | grep -m1 temperature); "
         "echo @@stay=$(settings get global stay_on_while_plugged_in); echo @@tout=$(settings get system screen_off_timeout); "
         "echo @@adbt=$(settings get global adb_allowed_connection_time); echo @@setup=$(settings get secure user_setup_complete); "
         "echo @@lock=$(locksettings get-disabled 2>&1 | tail -1); echo @@kg=$(dumpsys window 2>/dev/null | grep -A8 KeyguardServiceDelegate); "
         "echo @@mem=$(grep -m1 MemTotal /proc/meminfo); echo @@cpu=$(ls -d /sys/devices/system/cpu/cpu[0-9]* 2>/dev/null | wc -l); "
         "echo @@free=$(df -k /data 2>/dev/null | tail -1); echo @@end")


def ram_gb(kb):
    """MemTotal (kB) → số GB ghi trên hộp máy (5,6 → 6 · 7,4 → 8 · 11,3 → 12)."""
    if not kb: return 0
    g = kb / 1048576.0
    return next((x for x in (1, 2, 3, 4, 6, 8, 12, 16, 24, 32) if x >= g - 0.05), int(round(g)))


def parse_probe(text):
    """Chữ in ra của PROBE → dict thông tin máy, hoặc None (máy không trả lời)."""
    kv = {}
    for ln in (text or "").splitlines():
        m = re.match(r"\s*@@([a-z]+)=?(.*)$", ln)
        if m: kv[m.group(1)] = m.group(2).strip()
    if "sdk" not in kv: return None
    def num(k, d=None):
        m = re.search(r"-?\d+", kv.get(k) or ""); return int(m.group(0)) if m else d
    i = {"rel": kv.get("rel", "")[:12], "sdk": num("sdk", 0), "model": kv.get("model", "")[:40], "brand": kv.get("brand", "")[:24], "abi": kv.get("abi", "")[:20]}
    i["android"] = ANDROID.get(i["sdk"]) or (i["rel"].split(".")[0] if i["rel"] else "?")
    m = re.search(r"(\d{3,5})x(\d{3,5})", kv.get("size", "")); i["size"] = f"{m.group(1)}x{m.group(2)}" if m else ""
    i["bat"] = num("bat"); t = num("temp"); i["temp"] = int(round(t / 10.0)) if t is not None else None
    i["stay"] = num("stay", 0); i["tout"] = num("tout"); i["adbt"] = num("adbt")            # adbt None = chưa đặt → Android tự thu hồi sau 7 ngày
    i["setup"] = kv.get("setup", "").strip() != "0"                                          # chỉ "0" mới là chưa xong (không đọc được → coi như xong)
    lk = kv.get("lock", "").strip().lower(); i["lock_off"] = True if lk == "true" else False if lk == "false" else None
    kg = kv.get("kg", "")
    m = re.search(r"\bsecure=(true|false)", kg); i["secure"] = (m.group(1) == "true") if m else None
    i["ram"] = ram_gb(num("mem", 0)); i["cpu"] = num("cpu", 0)
    f = kv.get("free", "").split(); i["free"] = round(int(f[3]) / 1048576.0, 1) if len(f) >= 4 and f[3].isdigit() else None
    return i


def plan_of(i):
    """Thông tin máy → {"bad": việc PHẢI làm tay trên máy, "warn": nên xem, "fix": [(tên việc, lệnh shell)] công cụ tự chỉnh được}."""
    bad, warn, fix = [], [], []
    sdk = i.get("sdk") or 0
    if sdk and sdk < 24: bad.append("Android %s quá cũ — cần Android 7 trở lên (đã thử: %s)." % (i.get("rel") or "?", TESTED))
    elif sdk and sdk < 29: warn.append("Android %s: chưa thử bản này (đã thử %s) — thường vẫn chạy." % (i.get("android"), TESTED))
    elif sdk > 35: warn.append("Android %s mới hơn 15 — chưa thử." % i.get("android"))
    if not i.get("setup", True): bad.append("Máy chưa qua màn hình cài đặt ban đầu — bấm cho xong trên máy (bỏ qua tài khoản Google cũng được).")
    if i.get("secure"): bad.append("Máy đang đặt mật khẩu / mã PIN / hình vẽ — Cài đặt › Bảo mật › Khoá màn hình › chọn KHÔNG (khách không mở được máy có khoá).")
    elif i.get("lock_off") is False: fix.append(("tắt màn hình khoá kiểu vuốt", "locksettings set-disabled true"))
    if sdk >= 30 and i.get("adbt") != 0: fix.append(("không tự thu hồi quyền gỡ lỗi USB sau 7 ngày", "settings put global adb_allowed_connection_time 0"))
    if i.get("bat") is not None and i["bat"] < 20: warn.append("Pin %d%% — kiểm cáp / cổng sạc (cổng USB yếu không đủ sạc)." % i["bat"])
    if (i.get("temp") or 0) >= 45: warn.append("Pin nóng %d°C — cho máy thoáng hơn." % i["temp"])
    if i.get("free") is not None and i["free"] < 2: warn.append("Bộ nhớ trong còn %.1f GB — dọn bớt / khôi phục cài đặt gốc." % i["free"])
    return {"bad": bad, "warn": warn, "fix": fix}


STATE_HELP = {
    "unauthorized": "CHƯA CHO PHÉP máy chủ này — mở sáng màn hình máy → hộp \"Cho phép gỡ lỗi USB?\" → tick \"Luôn cho phép từ máy tính này\" → Cho phép. "
                    "Không thấy hộp: rút cáp cắm lại, hoặc Tuỳ chọn nhà phát triển › Thu hồi uỷ quyền gỡ lỗi USB rồi cắm lại. "
                    "Box không có màn hình: bấm qua phần mềm / cổng HDMI của hãng box (ROM box thường đã tắt bước này).",
    "authorizing": "đang chờ bấm Cho phép trên máy.",
    "offline": "OFFLINE — rút cáp cắm lại (vẫn vậy: đổi cáp / cổng USB, hoặc tắt bật lại Gỡ lỗi USB; box: tắt bật nguồn khay đó).",
    "no permissions": "máy chủ không có quyền với cổng USB này — rút cắm lại, chọn chế độ USB \"Truyền tệp\".",
    "recovery": "máy đang ở chế độ khôi phục — khởi động lại vào Android.",
    "sideload": "máy đang ở chế độ nạp ROM — khởi động lại vào Android.",
    "bootloader": "máy đang ở bootloader — khởi động lại vào Android.",
}

HOWTO = """CÁCH NỐI MÁY (làm 1 lần cho mỗi máy · Android 10 · 12 · 15 giống nhau, khác vài chữ)
  1. Cài đặt › Giới thiệu điện thoại (Samsung: › Thông tin phần mềm) › bấm 7 lần vào "Số bản dựng" (Xiaomi: "Phiên bản MIUI / HyperOS").
  2. Cài đặt › Hệ thống › Tuỳ chọn nhà phát triển (Samsung / Xiaomi: nằm ngay trong Cài đặt / Cài đặt bổ sung) › bật "Gỡ lỗi USB".
       · Android 12 · 15: có thêm "Tắt thời gian chờ uỷ quyền adb" — công cụ này tự bật giúp sau khi nối được.
       · Xiaomi / Redmi / POCO: bật thêm "Gỡ lỗi USB (Cài đặt bảo mật)" và "Cài đặt qua USB".
       · OPPO / realme / vivo: chế độ USB chọn "Truyền tệp" (không để "Chỉ sạc").
  3. Bỏ khoá màn hình: Cài đặt › Bảo mật › Khoá màn hình › Không.
  4. Cắm cáp USB có dây dữ liệu (không phải cáp chỉ sạc) vào máy chủ → trên máy tick "Luôn cho phép từ máy tính này" → Cho phép.
  BOX PHONE: cắm nguồn box + 1 cáp USB của box (hoặc hub của từng khay) vào máy chủ — mọi máy trong box hiện cùng lúc. Nên dùng hub USB có nguồn
       riêng; mỗi cổng USB 3.0 của máy chủ không nên gánh quá ~30 máy. ROM box thường đã bật sẵn Gỡ lỗi USB.
  BOX P30 (USB + LAN / OTG): cắm dây mạng LAN từ Box P30 vào cùng Router/Switch với máy chủ, chuyển box sang chế độ OTG/LAN (cổng ADB 5555).
       Chạy "maythat.py --lan" hoặc mở tab "🌐 Box P30 LAN" trong Bảng Máy Thật để tự quét dải IP và nối toàn bộ máy trong box.
  Windows không thấy máy nào: mở Device Manager — có dòng dấu ! vàng (ADB Interface / tên máy) → cài driver USB của hãng (tải ở trang chính hãng)."""


def usb_hint():
    """Windows: có thiết bị giống điện thoại đang cắm mà adb không thấy? → vài dòng gợi ý (đoán theo tên thiết bị, không chắc 100%)."""
    if not WIN: return []
    ps = ("Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.FriendlyName -match "
          "'Android|ADB|MTP|Galaxy|SAMSUNG Mobile|Xiaomi|Redmi|OPPO|vivo|Pixel' } | ForEach-Object { $_.Status + '|' + $_.Class + '|' + $_.FriendlyName }")
    rc, out = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], timeout=25)
    rows = [x.split("|", 2) for x in (out or "").splitlines() if x.count("|") >= 2] if rc == 0 else []
    if not rows: return []
    badd = [r[2].strip()[:50] for r in rows if r[0].strip().upper() != "OK"]
    res = ["Windows đang thấy %d thiết bị giống điện thoại cắm vào máy này nhưng adb chưa nhận máy nào." % len(rows)]
    if badd: res.append("Thiếu driver: " + " · ".join(badd[:4]) + " → cài driver USB của hãng.")
    else: res.append("Thường là máy CHƯA BẬT Gỡ lỗi USB (xem hướng dẫn dưới) hoặc đang ở chế độ \"Chỉ sạc\".")
    return res


def kho_of(c):
    """Kho máy thật của máy chủ này trên web → ({số máy: {label, status, android của mẫu, tên mẫu}}, đọc được không)."""
    node = c.get("NODE_ID") or ""
    if not node: return {}, False
    dv = sb_get(c, "real_devices?node=eq.%s&select=serial,label,status,model_id" % urllib.parse.quote(node, safe=""))
    if dv is None: return {}, False
    ms = {m.get("id"): m for m in (sb_get(c, "real_models?select=id,name,android") or [])}
    res = {}
    for d in dv:
        m = ms.get(d.get("model_id")) or {}
        if d.get("serial"): res[d["serial"]] = {"label": str(d.get("label") or "")[:40], "status": d.get("status"), "mname": str(m.get("name") or "")[:40], "mandroid": str(m.get("android") or "").strip()}
    return res, True


KHO_ST = {"ready": "sẵn sàng", "rented": "đang cho thuê", "maint": "cần reset / bảo trì", "off": "tắt"}


def check_one(adb, d, k, apply, runner=None):
    """Kiểm (và chuẩn bị nếu apply) 1 máy → dict kết quả. k = dòng kho của máy (hoặc None). Máy đang cho thuê: chỉ kiểm."""
    r_ = runner or run
    sr = d["serial"]; res = {"s": sr, "st": d["state"], "m": d.get("model") or "", "ok": False, "bad": [], "warn": [], "did": [], "kho": (k or {}).get("label") or None,
                             "kst": (k or {}).get("status")}
    if d["state"] != "device":
        res["bad"].append(STATE_HELP.get(d["state"], "trạng thái adb lạ: %s — rút cáp cắm lại." % d["state"])); return res
    rc, out = r_([adb, "-s", sr, "shell", PROBE], 40)
    i = parse_probe(out)
    if not i:
        res["bad"].append("máy không trả lời lệnh (mã %s) — rút cáp cắm lại." % rc); return res
    res.update(a=i["android"], sdk=i["sdk"], m=i["model"] or res["m"], brand=i["brand"], ram=i["ram"], cpu=i["cpu"], size=i["size"], bat=i["bat"], temp=i["temp"])
    pl = plan_of(i); rented = (k or {}).get("status") == "rented"
    res["bad"] += pl["bad"]; res["warn"] += pl["warn"]
    if pl["fix"] and apply and not rented:
        for name, cmd in pl["fix"]:
            rc2, o2 = r_([adb, "-s", sr, "shell", cmd], 20)
            if rc2 == 0 and "rror" not in (o2 or "") and "xception" not in (o2 or ""): res["did"].append(name)
            else: res["warn"].append("chưa chỉnh được: %s — chỉnh tay trên máy." % name)
    elif pl["fix"]:
        res["warn"] += ["chưa chỉnh: %s%s" % (n, " (máy đang có khách — không đụng)" if rented else "") for n, _ in pl["fix"]]
    if k and k.get("mandroid") and str(i["android"]) != k["mandroid"].split(".")[0]:
        res["warn"].append("Trong kho máy này gắn mẫu \"%s\" (Android %s) nhưng máy đang chạy Android %s — đổi mẫu cho đúng." % (k.get("mname") or "?", k["mandroid"], i["android"]))
    if not rented and not pl["bad"]:                              # thử đường lấy hình (không lưu, không gửi đi)
        rc3, png = r_([adb, "-s", sr, "exec-out", "screencap", "-p"], 30, True)
        res["shot"] = bool(isinstance(png, (bytes, bytearray)) and png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 2000)
        if not res["shot"]: res["warn"].append("chưa lấy được hình màn hình — thử lại sau khi mở sáng màn hình máy.")
    res["ok"] = not res["bad"]
    return res


def line_of(r):
    """1 dòng gọn cho mỗi máy (box 100 máy vẫn đọc được)."""
    mark = "✓" if r["ok"] and not r["warn"] else "⚠" if r["ok"] else "✗"
    if r["st"] != "device": return f" ✗ {r['s']:<18} {r['m'] or '?':<16} {r['bad'][0].split(' — ')[0]}"
    kho = ("kho: %s (%s)" % (r["kho"], KHO_ST.get(r.get("kst"), r.get("kst") or "?"))) if r.get("kho") else "chưa ở kho"
    bat = "" if r.get("bat") is None else " 🔋%d%%" % r["bat"]
    return f" {mark} {r['s']:<18} {(r['m'] or '?')[:16]:<16} Android {str(r.get('a') or '?'):<3} {r.get('ram') or '?'}GB/{r.get('cpu') or '?'} nhân{bat} · {kho}"


def summary(rows, dups):
    n = len(rows); ok = sum(1 for r in rows if r["ok"]); wait = sum(1 for r in rows if r["st"] != "device")
    by = {}
    for r in rows:
        if r.get("a"): by[r["a"]] = by.get(r["a"], 0) + 1
    def vkey(x):
        m = re.match(r"\d+", str(x)); return int(m.group(0)) if m else 999
    vs = " · ".join("Android %s: %d máy" % (a, by[a]) for a in sorted(by, key=vkey))
    s = "%d máy đang cắm: %d sẵn sàng" % (n, ok)
    if n - ok - wait: s += " · %d cần làm tay trên máy" % (n - ok - wait)
    if wait: s += " · %d chưa nối được (chưa cho phép / offline)" % wait
    if dups: s += " · ⚠ %d số máy bị TRÙNG" % len(dups)
    return s + (" — " + vs if vs else "")


def check_all(adb, apply, only=None, web=False, c=None, runner=None):
    """Kiểm mọi máy đang cắm, chạy song song. → (danh sách kết quả, số máy trùng, lời tóm tắt)."""
    r_ = runner or run
    rc, out = r_([adb, "devices", "-l"], 30)
    devs = list_devs(out); dups = dup_serials(devs)
    if rc != 0 and not devs: raise ValueError("adb không chạy được (mã %s) — thử lại sau 1 phút; vẫn vậy thì bấm Cập nhật máy chủ." % rc)
    if only: devs = [d for d in devs if d["serial"] == only]
    uniq = [d for d in devs if d["serial"] not in dups]
    kho, kho_ok = kho_of(c if c is not None else conf())
    done = [0]
    def one(d):
        try: r = check_one(adb, d, kho.get(d["serial"]), apply, runner)
        except Exception as e: r = {"s": d["serial"], "st": d["state"], "m": d.get("model") or "", "ok": False, "bad": ["lỗi khi kiểm: %s" % type(e).__name__], "warn": [], "did": []}
        done[0] += 1
        if web: say("CB_STEP %d/%d đã kiểm %s" % (done[0], len(uniq), d["serial"]))
        return r
    with ThreadPoolExecutor(max_workers=WORKERS) as ex: rows = list(ex.map(one, uniq))
    for sr in dups:
        rows.append({"s": sr, "st": "dup", "m": "", "ok": False, "warn": [], "did": [],
                     "bad": ["TRÙNG SỐ MÁY: %d máy cùng số \"%s\" — adb không phân biệt được. Box / ROM này cần đổi serial cho từng máy (hỏi nơi bán box) rồi cắm lại."
                             % (sum(1 for d in devs if d["serial"] == sr), sr)]})
    return rows, dups, summary(rows, dups), kho_ok


def report(rows, dups, summ, kho_ok, apply):
    say("📱 MÁY THẬT ĐANG CẮM VÀO MÁY CHỦ NÀY — " + time.strftime("%d/%m %H:%M") + ("" if apply else " · CHỈ KIỂM (không đổi gì)"))
    if not rows:
        say("  Chưa thấy điện thoại nào (adb devices trống).")
        for h in usb_hint(): say("  ⚠ " + h)
        say(""); say(HOWTO); return
    for r in sorted(rows, key=lambda r: (r["ok"], r["s"])):
        if r["st"] == "dup": continue
        say(line_of(r))
    prob = [r for r in rows if r["bad"] or r["warn"] or r["did"]]
    if prob: say(""); say("CHI TIẾT")
    for r in prob:
        say("  %s%s" % (r["s"], " · " + r["kho"] if r.get("kho") else ""))
        for x in r["bad"]: say("     ✗ " + x)
        for x in r["warn"]: say("     ⚠ " + x)
        if r["did"]: say("     🛠 vừa chỉnh: " + " · ".join(r["did"]))
    say(""); say("TÓM TẮT: " + summ)
    new = sum(1 for r in rows if r["ok"] and not r.get("kho"))
    if not kho_ok: say("  (chưa đọc được kho trên web — không biết máy nào đã ở kho)")
    elif new: say("  → %d máy sẵn sàng CHƯA Ở KHO: web Admin › 📱 Máy thật › \"Máy đang cắm\" › ➕ Thêm tất cả." % new)
    if any(r["st"] in ("unauthorized", "offline") for r in rows): say(""); say(HOWTO)


def compact(rows):
    """Bản gọn cho web: {số máy: {a, ok, n (số việc phải làm tay), m, ram, cpu}}."""
    return {r["s"]: {"a": r.get("a"), "ok": bool(r["ok"]), "n": len(r["bad"]), "m": r.get("m") or "", "ram": r.get("ram"), "cpu": r.get("cpu")} for r in rows if r["st"] != "dup"}


def watch(adb, apply):
    say("Đứng chờ máy mới cắm (Ctrl+C để dừng)…"); known = {}
    try:
        while True:
            rc, out = run([adb, "devices", "-l"], 30)
            cur = {d["serial"]: d for d in list_devs(out)}
            for sr, d in cur.items():
                if known.get(sr) == d["state"]: continue
                known[sr] = d["state"]
                r = check_one(adb, d, None, apply)
                say(line_of(r))
                for x in r["bad"]: say("     ✗ " + x)
                for x in r["warn"]: say("     ⚠ " + x)
                if r["did"]: say("     🛠 vừa chỉnh: " + " · ".join(r["did"]))
            for sr in [s for s in known if s not in cur]:
                known.pop(sr); say(f" · {sr} đã rút")
            time.sleep(3)
    except KeyboardInterrupt:
        say("Đã dừng.")


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    web, apply = "--web" in a, "--chi-kiem" not in a
    only = a[a.index("--may") + 1] if "--may" in a and a.index("--may") + 1 < len(a) else None
    try:
        if "--huong-dan" in a: say(HOWTO); return 0
        if only and not re.fullmatch(SERIAL_RX, only): raise ValueError("Số máy không hợp lệ.")
        adb = adb_exe()
        if not adb: raise ValueError("Không tìm thấy adb trên máy chủ này (C:\\blue\\platform-tools) — chạy Cập nhật máy chủ / lệnh A trước.")
        if "--lan" in a or not web:
            try:
                if B not in sys.path: sys.path.insert(0, B)
                import reallan as _rl
                _c_mt = conf()
                if "--lan" in a or _rl.lan_cfg(_c_mt).get("on"):
                    _rl.scan_and_connect(cfg=_c_mt, adb_exe=adb, home=B, full=True, log=say if "--lan" in a else None)
            except Exception:
                pass
        if "--theo-doi" in a: watch(adb, apply); return 0
        rows, dups, summ, kho_ok = check_all(adb, apply, only, web)
        if "--json" in a:
            print(json.dumps({"ver": MAYTHAT_VER, "rows": rows, "summary": summ}, ensure_ascii=False)); return 0
        report(rows, dups, summ, kho_ok, apply)
        try:
            os.makedirs(os.path.dirname(OUT_F), exist_ok=True)
            with open(OUT_F, "w", encoding="utf-8") as h: h.write("\n".join(_LOG) + "\n")
        except OSError: pass
        if web:
            say("CB_JSON " + json.dumps(compact(rows), ensure_ascii=False, separators=(",", ":")))
            say("CB_DONE " + summ)
        return 0
    except ValueError as e:
        say(("CB_ERR " if web else "✗ ") + str(e)); return 2
    except Exception as e:
        say(("CB_ERR " if web else "✗ ") + "lỗi không ngờ: %s" % type(e).__name__); return 3


if __name__ == "__main__":
    sys.exit(main())

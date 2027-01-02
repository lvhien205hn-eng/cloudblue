#!/usr/bin/env python3
# cb-gen: 2027010208 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# cpapi.py — CỔNG BẢO VỆ + API điều khiển điện thoại đám mây.
#  • Đứng TRƯỚC ws-scrcpy (cổng 8000): khách chỉ mở được máy CỦA MÌNH, admin mở được tất cả.
#  • API /cpapi/...: phím Home/Back/Đa nhiệm/âm lượng, tải file & APK lên, cài từ link,
#    chụp màn hình, mở link, quản lý ứng dụng, khởi động lại máy.
# Cloudflare tunnel: phone.cloudblue.vn → http://localhost:8010   (KHÔNG trỏ thẳng 8000 nữa)
# Cấu hình đọc chung ~/cloudphone.conf (SUPABASE_URL, SUPABASE_SERVICE_KEY, PUBLIC_BASE).
import base64, concurrent.futures, gzip, struct, zlib, hashlib, hmac, http.client, ipaddress, json, os, re, secrets, shlex, shutil, socket
import subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request, zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
SHOTS = {}          # (cổng, cỡ) → (lúc chụp, ảnh, loại) — ảnh màn hình nhỏ cho danh sách máy
LIVE = {}           # cổng → số người ĐANG điều khiển/xem trực tiếp (luồng hình) — máy đó KHÔNG chụp ảnh nhỏ để luồng hình không bị giật
import threading as _th
SHOT_SEM = _th.Semaphore(2)   # cả máy chủ chỉ chụp 2 ảnh cùng lúc — tránh dồn ảnh thô (~3.7MB/ảnh) làm nghẽn adb của mọi máy

HOME = os.path.expanduser("~")
CONF = os.path.join(HOME, "cloudphone.conf")
LISTEN = ("127.0.0.1", 8010)
UPSTREAM = ("127.0.0.1", 8000)          # ws-scrcpy
WSNAME = "wsscrcpy"
UP_DIR = os.path.join(HOME, "redroid", "_uploads")
SECRET_FILE = os.path.join(HOME, ".cpapi_secret")
COOKIE = "cpauth"
COOKIE_TTL = 12 * 3600
REAUTH_S = 20                     # phiên xem đang mở: kiểm lại quyền mỗi 20 giây
MAX_CHUNK = 60 * 1024 * 1024            # Cloudflare giới hạn 100MB/lần gửi → chia nhỏ
MAX_FILE = 4 * 1024 ** 3                # tối đa 4GB / file
KEYS = {3: "Home", 4: "Back", 66: "Enter", 67: "Xoá", 187: "Đa nhiệm", 24: "Tăng âm", 25: "Giảm âm", 164: "Tắt tiếng",
        26: "Nguồn", 82: "Menu", 279: "Dán", 278: "Copy", 277: "Cắt", 224: "Đánh thức", 223: "Ngủ", 220: "Giảm sáng", 221: "Tăng sáng"}
UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
PKG = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$")


def load_conf():
    c = {}
    try:
        for line in open(CONF, encoding="utf-8-sig", errors="replace"):      # 30/11e: file lưu có dấu BOM không còn làm mất khoá đầu tiên
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); c[k.strip()] = v.strip()
    except FileNotFoundError:
        print("THIẾU file cấu hình:", CONF); sys.exit(1)
    for k in ("SUPABASE_URL", "SUPABASE_SERVICE_KEY", "PUBLIC_BASE"):
        if not c.get(k): print("THIẾU", k, "trong", CONF); sys.exit(1)
    return c


CFG = load_conf()
SB = CFG["SUPABASE_URL"].rstrip("/")
KEY = CFG["SUPABASE_SERVICE_KEY"]
PUBLIC_HOST = urllib.parse.urlparse(CFG["PUBLIC_BASE"]).netloc or "phone.cloudblue.vn"
SELF_ORIGIN = "https://" + PUBLIC_HOST
# Đường thẳng (không qua Cloudflare): FAST_BASE=https://fast.blueroblox.shop:8443 trong ~/cloudphone.conf (do fast-route.sh ghi)
FAST_ORIGIN = (CFG.get("FAST_BASE") or "").strip().rstrip("/")
MAY_CHINH = str(CFG.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")   # 05/12: node chạy trên máy tính cá nhân của chủ shop
NODE_ID = CFG.get("NODE_ID") or socket.gethostname()      # nhiều server: mỗi server chỉ phục vụ máy của mình
PRIMARY = CFG.get("PRIMARY", "1") == "1"
def on_node(p):
    n = (p or {}).get("node")
    return n == NODE_ID or (not n and PRIMARY)
SELF_ORIGINS = {SELF_ORIGIN} | ({FAST_ORIGIN} if FAST_ORIGIN else set())
# Trang web được gọi cpapi: tên miền mới cloudblue.vn + tên miền cũ (vẫn chạy khi được mở lại) + CPAPI_ORIGINS trong cloudphone.conf
ORIGINS = {"https://cloudblue.vn", "https://www.cloudblue.vn", "https://blueroblox.shop", "https://www.blueroblox.shop"} | \
          {o.strip().rstrip("/") for o in CFG.get("CPAPI_ORIGINS", "").split(",") if o.strip()}


def load_secret():
    try:
        s = open(SECRET_FILE, "rb").read().strip()
        if len(s) >= 32: return s
    except FileNotFoundError:
        pass
    s = secrets.token_hex(32).encode()
    fd = os.open(SECRET_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    os.write(fd, s); os.close(fd)
    return s


SECRET = load_secret()
os.makedirs(UP_DIR, exist_ok=True)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------- Supabase ----------------
def sb_get(path, token=None):
    req = urllib.request.Request(SB + path, headers={"apikey": KEY, "Authorization": "Bearer " + (token or KEY)})
    with urllib.request.urlopen(req, timeout=15) as r:
        t = r.read().decode()
        return json.loads(t) if t else None


def sb_patch(path, body):
    req = urllib.request.Request(SB + path, data=json.dumps(body).encode(), method="PATCH",
                                 headers={"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json", "Prefer": "return=minimal"})
    with urllib.request.urlopen(req, timeout=15) as r: r.read()


def cf_turn_probe(turn_id, turn_token):
    """14/12c: kiểm thử nhanh mã Cloudflare Realtime TURN (1.1.1.1 Anycast) → (ok, ms, urls_or_err). Không bao giờ trả/log token."""
    tid = str(turn_id or "").strip()
    tok = str(turn_token or "").strip()
    if not tid or not tok:
        return False, 0, "Thiếu TURN Token ID hoặc API Token."
    if re.search(r"[\s\"'<>\\]", tid) or re.search(r"[\s\"'<>\\]", tok) or len(tid) > 128 or len(tok) > 256:
        return False, 0, "TURN Token ID hoặc API Token chứa ký tự không hợp lệ."
    url = f"https://rtc.live.cloudflare.com/v1/turn/keys/{urllib.parse.quote(tid, safe='')}/credentials/generate-ice-servers"
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"ttl": 300}).encode("utf-8"),
            headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": "CloudBlue/14.12c"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
        ms = int(round((time.perf_counter() - t0) * 1000))
        raw = j.get("iceServers") if isinstance(j, dict) else None
        if isinstance(raw, dict): raw = [raw]
        urls = []
        for it in (raw or []):
            u = it.get("urls") if isinstance(it, dict) else None
            if isinstance(u, str): urls.append(u)
            elif isinstance(u, list): urls.extend(str(x) for x in u if isinstance(x, str))
        if not urls:
            return False, ms, "Cloudflare trả về danh sách ICE rỗng."
        return True, ms, urls[:6]
    except urllib.error.HTTPError as e:
        return False, int(round((time.perf_counter() - t0) * 1000)), f"Cloudflare từ chối (HTTP {e.code}) — kiểm tra lại TURN Token ID và API Token."
    except Exception as e:
        return False, int(round((time.perf_counter() - t0) * 1000)), f"Không nối được tới Cloudflare ({type(e).__name__})."


def cf_turn_admin_handle(body):
    """14/12c: lưu / kiểm / xoá cấu hình 1.1.1.1 (Cloudflare Realtime TURN). Khoá bí mật lưu ở bảng cloud_relay (id=99, RLS chặn khách),
       còn settings.data.cf_turn chỉ lưu siêu dữ liệu không nhạy cảm (enabled, mode, quota_gb, park_pct, offset_gb, has_key, id_hint)."""
    b = body if isinstance(body, dict) else {}
    act = str(b.get("action") or "save").strip().lower()
    hdr = {"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json"}
    cur_row = None
    try:
        rs = sb_get("/rest/v1/cloud_relay?id=eq.99&select=id,addr,token,host")
        if rs and isinstance(rs, list) and rs[0].get("host") == "cf-turn.cloudblue.invalid":
            cur_row = rs[0]
    except Exception:
        cur_row = None
    if act == "test":
        tid = str(b.get("turn_id") or "").strip() or (str(cur_row.get("addr") or "").strip() if cur_row else "")
        tok = str(b.get("turn_token") or "").strip() or (str(cur_row.get("token") or "").strip() if cur_row else "")
        ok, ms, info = cf_turn_probe(tid, tok)
        if not ok:
            return 400, {"ok": False, "ms": ms, "error": info}
        return 200, {"ok": True, "ms": ms, "count": len(info), "urls": info}
    st_rows = sb_get("/rest/v1/settings?id=eq.1&select=data")
    st_data = dict((st_rows[0].get("data") if st_rows and isinstance(st_rows[0], dict) else None) or {})
    prev_cf = dict(st_data.get("cf_turn") if isinstance(st_data.get("cf_turn"), dict) else {})
    if act == "clear":
        req = urllib.request.Request(SB + "/rest/v1/cloud_relay?id=eq.99&host=eq.cf-turn.cloudblue.invalid", headers=hdr, method="DELETE")
        try:
            with urllib.request.urlopen(req, timeout=15) as r: r.read()
        except Exception:
            pass
        prev_cf.update(enabled=False, has_key=False, id_hint="", updated_at=int(time.time()))
        st_data["cf_turn"] = prev_cf
        sb_patch("/rest/v1/settings?id=eq.1", {"data": st_data})
        return 200, {"ok": True, "cf_turn": prev_cf}
    if act != "save":
        return 400, {"error": "Hành động không hợp lệ."}
    tid_in = str(b.get("turn_id") or "").strip()
    tok_in = str(b.get("turn_token") or "").strip()
    test_ms = None
    if tid_in or tok_in:
        if not (tid_in and tok_in):
            return 400, {"error": "Cần nhập đủ cả TURN Token ID và API Token khi đổi mã mới."}
        if not b.get("skip_test"):
            ok, ms, info = cf_turn_probe(tid_in, tok_in)
            if not ok:
                return 400, {"ok": False, "error": info}
            test_ms = ms
        row = {
            "id": 99, "enabled": False, "kind": "vps", "prio": 1000,
            "host": "cf-turn.cloudblue.invalid", "wss_path": "/cf-turn",
            "addr": tid_in, "direct_host": "turn.live.cloudflare.com",
            "port": 443, "token": tok_in, "ws_base": 18000, "tls_base": 19000,
            "label": "Cloudflare 1.1.1.1",
        }
        req = urllib.request.Request(
            SB + "/rest/v1/cloud_relay?on_conflict=id",
            data=json.dumps(row).encode("utf-8"),
            headers=dict(hdr, Prefer="resolution=merge-duplicates,return=minimal"),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as r:
            r.read()
        has_key = True
        id_hint = (tid_in[:4] + "…" + tid_in[-4:]) if len(tid_in) >= 10 else (tid_in[:2] + "…")
    else:
        has_key = bool(cur_row and cur_row.get("addr") and cur_row.get("token"))
        a0 = str(cur_row.get("addr") or "") if cur_row else ""
        id_hint = (a0[:4] + "…" + a0[-4:]) if len(a0) >= 10 else prev_cf.get("id_hint", "")
    mode = "all" if str(b.get("mode") or prev_cf.get("mode") or "cell") == "all" else "cell"
    try: quota_gb = max(10, min(100000, int(round(float(b.get("quota_gb", prev_cf.get("quota_gb", 1000)))))))
    except (TypeError, ValueError): quota_gb = 1000
    try: park_pct = max(50, min(100, int(round(float(b.get("park_pct", prev_cf.get("park_pct", 95)))))))
    except (TypeError, ValueError): park_pct = 95
    try: offset_gb = max(0.0, min(100000.0, round(float(b.get("offset_gb", prev_cf.get("offset_gb", 0))), 2)))
    except (TypeError, ValueError): offset_gb = 0.0
    mo_now = time.strftime("%Y-%m", time.gmtime(time.time() + 7 * 3600))
    offset_month = str(b.get("offset_month") or mo_now)[:7]
    enabled = bool(b.get("enabled", prev_cf.get("enabled", False))) and has_key
    meta = {
        "enabled": enabled, "mode": mode, "quota_gb": quota_gb, "park_pct": park_pct,
        "offset_gb": offset_gb, "offset_month": offset_month,
        "has_key": has_key, "id_hint": id_hint, "updated_at": int(time.time()),
    }
    st_data["cf_turn"] = meta
    sb_patch("/rest/v1/settings?id=eq.1", {"data": st_data})
    return 200, {"ok": True, "cf_turn": meta, "test_ms": test_ms}


def fps_limits():
    try:
        p = (sb_get("/rest/v1/cloudphone_pricing?id=eq.1&select=min_fps,max_fps") or [{}])[0]
        return int(p.get("min_fps") or 10), int(p.get("max_fps") or 120)
    except Exception:
        return 10, 120


REAL_MAINT_MSG = "Máy thật đang bảo trì, máy và dữ liệu của bạn vẫn giữ nguyên"


def _mbool(v):
    if isinstance(v, bool): return v
    if isinstance(v, str): return v.strip().lower() in ("true", "1", "yes", "on")
    return bool(v)


_mcache = {"t": 0, "v": {"maint": False}, "base": {"maint": False}, "real": {"maint": False, "msg": ""}}
def maint():
    """Trạng thái bảo trì (toàn web / cloudphone_status HOẶC riêng máy thật settings.data.real_maint; đọc lại mỗi 20 giây, đọc lỗi giữ giá trị cũ)."""
    if time.time() - _mcache["t"] > 20:
        try:
            req = urllib.request.Request(SB + "/rest/v1/rpc/cloudphone_status", data=b"{}", method="POST",
                                         headers={"apikey": KEY, "Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=10) as r:
                b = json.loads(r.read().decode() or "{}")
                if isinstance(b, dict): _mcache["base"] = b
        except Exception:
            pass
        try:
            rows = sb_get("/rest/v1/settings?id=eq.1&select=data")
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                sd = rows[0].get("data")
                if isinstance(sd, dict):
                    _mcache["real"] = {
                        "maint": _mbool(sd.get("real_maint")),
                        "msg": str(sd.get("real_maint_msg") or "").strip()[:200],
                    }
        except Exception:
            pass
        base = dict(_mcache["base"]) if isinstance(_mcache.get("base"), dict) else {}
        rm = _mcache.get("real") if isinstance(_mcache.get("real"), dict) else {}
        g_on = _mbool(base.get("maint"))
        r_on = _mbool(rm.get("maint"))
        v = dict(base)
        v["maint"] = g_on or r_on
        v["real_maint"] = r_on
        v["real_maint_msg"] = str(rm.get("msg") or "").strip()[:200]
        if r_on and not g_on:
            v["maint_msg"] = v["real_maint_msg"] or REAL_MAINT_MSG
        _mcache["v"] = v
        _mcache["t"] = time.time()
    return _mcache["v"]


def maint_text():
    m = maint()
    if m.get("real_maint") and not _mbool((_mcache.get("base") or {}).get("maint")):
        return m.get("real_maint_msg") or REAL_MAINT_MSG
    return "Hệ thống đang bảo trì" + (": " + m["maint_msg"] if m.get("maint_msg") else "") + ". Vui lòng quay lại sau."


_ucache, _pcache = {}, {}
_busy = set()          # máy đang khởi động lại / đổi cấu hình
_rootbusy = set()      # máy đang lưu cấu hình root theo app (1 việc / máy)
_pxbusy = set()        # máy đang áp dụng 🌐 proxy riêng (1 việc / máy)
_REBOOT = {"t": 0}     # lúc admin bấm khởi động lại CẢ máy chủ (chặn bấm 2 lần)
_DONSACH = {"t": 0}   # admin đang bấm 🧹 dọn máy cũ trên máy chủ này (chặn bấm chồng)
IS_WIN = os.name == "nt"


def whoami(token):
    """Kiểm tra token đăng nhập của khách (do Supabase cấp) → {uid, admin}."""
    if not token or len(token) > 4096: return None
    now = time.time(); c = _ucache.get(token)
    if c and c[1] > now: return c[0]
    try:
        u = sb_get("/auth/v1/user", token)
    except Exception:
        return None
    uid = u.get("id") if isinstance(u, dict) else None
    if not uid or not UUID.match(uid): return None
    try:
        rows = sb_get(f"/rest/v1/profiles?id=eq.{uid}&select=role,locked") or []
        p = rows[0] if rows else {}
    except Exception:
        p = {}
    if p.get("locked"): return None
    adm = False
    if p.get("role") == "admin":            # 13/12a · #131: quyền admin = hàm SQL is_admin() của CHÍNH phiên này (đã nhập mã 6 số) — như bluestream
        try:
            req = urllib.request.Request(SB + "/rest/v1/rpc/is_admin", data=b"{}", method="POST",
                                         headers={"apikey": KEY, "Authorization": "Bearer " + token, "Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=15) as r: adm = json.loads(r.read().decode() or "null") is True
        except Exception:
            adm = False                     # hỏi không được → không cho quyền admin (chặn chứ không mở)
    me = {"uid": uid, "admin": adm}
    if len(_ucache) > 5000: _ucache.clear()
    _ucache[token] = (me, now + 60)         # 13/12a · #131: 300 → 60 giây (phiên bị đăng xuất hết dùng cpapi nhanh hơn)
    return me


def is_locked(p):
    if not p.get("locked"): return False
    u = p.get("locked_until")
    if not u: return True
    try:
        return datetime_parse(u) > time.time()
    except Exception:
        return True


def datetime_parse(s):
    import datetime as _dt
    return _dt.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()


def lock_text(p):
    u = p.get("locked_until")
    when = ""
    if u:
        import datetime as _dt
        vn = _dt.timezone(_dt.timedelta(hours=7))          # giờ Việt Nam (server chạy giờ UTC)
        when = " đến " + _dt.datetime.fromtimestamp(datetime_parse(u), vn).strftime("%H:%M %d/%m/%Y")
    return "Máy đang bị khoá" + (when or " vĩnh viễn") + (": " + p["lock_reason"] if p.get("lock_reason") else "") + ". Liên hệ hỗ trợ nếu cần."


_scache = {}
def share_users(pid):
    """Người đang được chủ máy chia sẻ quyền điều khiển (bảng cloud_phone_shares, SQL v9). Chưa chạy v9 → rỗng."""
    now = time.time(); c = _scache.get(pid)
    if c and c[1] > now: return c[0]
    try:
        rows = sb_get(f"/rest/v1/cloud_phone_shares?phone_id=eq.{pid}&kind=eq.share&revoked=is.false&grantee_id=not.is.null"
                      f"&select=grantee_id,expires_at") or []
        users = {r["grantee_id"] for r in rows if not r.get("expires_at") or datetime_parse(r["expires_at"]) > now}
    except Exception:
        users = set()
    if len(_scache) > 5000: _scache.clear()
    _scache[pid] = (users, now + 20)
    return users


# 30/11e · 🪪 CHỈ ĐỤNG MÁY NẰM TRÊN CHÍNH MÁY CHỦ NÀY. 30/11 một máy chủ bị ghi nhầm NODE_ID của máy chủ khác → khách của máy chủ kia được coi là
# "máy của tôi" rồi mọi lệnh adb đi THEO SỐ CỔNG ghi trên web — cổng đó ở đây là máy của KHÁCH KHÁC (MuMu còn nghe cả cổng 5555 + 2n như
# LDPlayer). Từ nay tên máy (container) phải có trong danh sách máy của máy chủ này (redroid/phones.json) và cổng lấy theo danh sách đó.
PHONES_FILE = os.path.join(HOME, "redroid", "phones.json")
_lph = {"key": None, "v": None}


def local_phones():
    """{tên máy: dòng phones.json} của máy chủ này. Chưa có file → {} · đọc lỗi (file đang được thay) → thử lại ngắn → None (= chưa biết)."""
    for i in range(3):
        try:
            st = os.stat(PHONES_FILE); key = (st.st_mtime_ns, st.st_size)
            if _lph["key"] == key and _lph["v"] is not None: return _lph["v"]
            with open(PHONES_FILE, encoding="utf-8-sig") as f: d = json.load(f)
            v = {x["name"]: x for x in (d.get("phones") or []) if isinstance(x, dict) and x.get("name")}
            _lph["key"], _lph["v"] = key, v
            return v
        except FileNotFoundError: return {}
        except Exception:
            if i < 2: time.sleep(0.15)
    return None


def local_row(r):
    """Dòng web r có đúng là máy đang nằm trên máy chủ này không → chính dòng đó (cổng sửa theo máy chủ) · không → None."""
    rec = (local_phones() or {}).get(str((r or {}).get("container") or ""))
    if not rec: return None
    if rec.get("port") and str(rec["port"]) != str(r.get("port") or ""): r["port"] = rec["port"]
    return r


def phone_of(me, pid):
    # 14/12n · #171/#172: Admin vào điều khiển trực tiếp BẤT KỲ máy thật nào trong kho (rd_<uuid> / rd:<uuid>) — KHÔNG đụng luồng CloudPhone!
    m_rd = re.fullmatch(r"rd[_:]([0-9a-fA-F-]{36})", str(pid or ""))
    if m_rd:
        if not me.get("admin"): return None
        rid = m_rd.group(1)
        try: d = (sb_get(f"/rest/v1/real_devices?id=eq.{rid}&select=id,label,serial,node,status,phone_id,model_id,info") or [None])[0]
        except Exception: d = None
        if not d or d.get("node") != NODE_ID or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", str(d.get("serial") or "")):
            return None
        _rinfo_set(d["serial"], d.get("info"))
        return {
            "id": str(pid), "name": (d.get("label") or d["serial"]) + " (Admin)",
            "node": NODE_ID, "status": "active", "ram": 0, "cpu": 0, "res": "", "fps": 60,
            "real_device": rid, "port": RealSerial(d["serial"]), "container": "real_" + rid[:8],
            "admin_direct": True, "rd_status": d.get("status"),
        }
    if not UUID.match(pid or ""): return None
    rows = sb_get(f"/rest/v1/cloud_phones?id=eq.{pid}&select=*") or []
    if not rows: return None
    p = rows[0]
    if not me["admin"] and p.get("user_id") != me["uid"] and me["uid"] not in share_users(pid): return None
    if not on_node(p): return None                  # máy nằm ở server khác (cổng trùng số) → không được đụng vào máy ở đây
    if p.get("real_device"): p["port"] = real_serial(p); return p      # 28/11e · SQL v70: 📱 máy THẬT → adb theo số máy USB (không có cổng máy ảo)
    if not local_row(p):                            # 30/11e: tên máy không có trên máy chủ này
        if p.get("status") == "active": return None #   máy đang chạy ở NƠI KHÁC → "không tìm thấy" (không vào theo số cổng)
        p["port"] = None                            #   máy chưa chạy (đang tạo / tạm dừng…): vẫn xem được thông tin, không có cổng để đụng
    return p


# ---------------- 28/11e · 📱 BLUEREAL: điện thoại THẬT cắm USB vào máy chủ này (SQL v70 — cloud_phones.real_device → real_devices) ----------------
class RealSerial(str):
    """Số máy USB (serial adb) của điện thoại thật — dùng thay cho cổng máy ảo ở mọi chỗ gọi adb(port, …) / shell(port, …)."""


# 05/12 · B1: mở đủ công cụ cloud phone cho máy thật (chỉ chặn gfx — GPU thật không có chế độ hình)
try:
    for _rtd in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_rtd, "realtools.py")) and _rtd not in sys.path:
            sys.path.insert(0, _rtd)
    import realtools
except Exception as _rte:
    realtools = None
try:
    for _vpd in (HOME, os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_vpd, "cbvpnctl.py")) and _vpd not in sys.path:
            sys.path.insert(0, _vpd)
    import cbvpnctl
except Exception:
    cbvpnctl = None
_vpnds_cache = {"t": 0.0, "raw": None, "gz": None}   # 02/01r7 · #180: nhớ đệm /cpapi/vpnds 60 giây
_vpnds_lock = threading.Lock()
try:
    for _rld in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_rld, "reallan.py")) and _rld not in sys.path:
            sys.path.insert(0, _rld)
    import reallan
except Exception:
    reallan = None
try:
    for _rnd in (os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "realphone")):
        if os.path.isfile(os.path.join(_rnd, "realnet.py")) and _rnd not in sys.path:
            sys.path.insert(0, _rnd)
    import realnet
except Exception:
    realnet = None
_REALNET_LOCK = threading.Lock()
try:
    for _rbd in (os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "realphone")):
        if os.path.isfile(os.path.join(_rbd, "real_block.py")) and _rbd not in sys.path:
            sys.path.insert(0, _rbd)
    import real_block
except Exception:
    real_block = None
try:                                                # 29/12r1 · #129: 🧬 clone cho máy thật Samsung đã root (Knox chặn hồ sơ Công việc kiểu thường)
    for _rcd in (os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(os.path.abspath(__file__)), "realphone")):
        if os.path.isfile(os.path.join(_rcd, "realclone.py")) and _rcd not in sys.path:
            sys.path.insert(0, _rcd)
    import realclone
except Exception:
    realclone = None
try:
    for _rpd in (os.path.join(os.path.dirname(os.path.abspath(__file__)), "windows"), os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "windows"), os.path.dirname(os.path.abspath(__file__))):
        if os.path.isfile(os.path.join(_rpd, "realphone.py")) and _rpd not in sys.path:
            sys.path.insert(0, _rpd)
    import realphone
except Exception:
    realphone = None


_rblk_cache = {"t": 0.0, "v": None}
_rblk_lock = threading.Lock()
REAL_BLOCK_LOG_F = os.path.join(HOME, "logs", "real-block.jsonl")
REAL_BLOCK_STATE_F = os.path.join(HOME, "logs", "real-block-state.json")
REAL_BASE_F = os.path.join(HOME, "logs", "real-baseline.json")
REAL_SH_LOG_F = os.path.join(HOME, "logs", "real-sh.log")


def real_block_cfg(force=False):
    """17/12r1 · C1: Đọc settings.data.real_block (đệm 60 giây; chưa đặt = bật cả 3 nhóm, mode='all')."""
    _rbm = globals().get("real_block")
    with _rblk_lock:
        now_t = time.time()
        if not force and _rblk_cache["v"] is not None and now_t - _rblk_cache["t"] < 60:
            return _rblk_cache["v"]
        raw = None
        try:
            rows = sb_get("/rest/v1/settings?id=eq.1&select=data") or []
            data = (rows[0].get("data") if rows and isinstance(rows[0], dict) else None) or {}
            if isinstance(data, dict):
                raw = data.get("real_block")
        except Exception:
            if _rblk_cache["v"] is not None:
                _rblk_cache["t"] = now_t
                return _rblk_cache["v"]
        val = _rbm.normalize_cfg(raw) if _rbm else {"on": True, "mode": "all", "devices": [], "cats": {"shop": True, "social": True, "gamble": True}, "extra": [], "allow": [], "dns": ""}
        _rblk_cache["v"] = val
        _rblk_cache["t"] = now_t
        return val


def _real_block_post_install_scan(port):
    """17/12r1 · C1 Lớp 2: quét ngay sau mỗi lần cài trên máy thật (chạy nền, chỉ khi máy nằm trong phạm vi áp dụng)."""
    _rbm = globals().get("real_block")
    if not isinstance(port, RealSerial) or _rbm is None:
        return
    def _go():
        try:
            sr = str(port)
            cfg = real_block_cfg()
            if not _rbm.applies_to_device(cfg, sr):
                return
            base_pkgs = _rbm.load_baseline_pkgs(REAL_BASE_F, sr)
            sh_b = lambda c, t=25: (0, out(shell(port, c, t)))
            _rbm.scan_and_remove(
                sh_b, cfg=cfg, log_path=REAL_BLOCK_LOG_F, serial=sr, label=sr,
                state_path=REAL_BLOCK_STATE_F, baseline_pkgs=base_pkgs,
            )
        except Exception:
            pass
    threading.Thread(target=_go, daemon=True).start()


def _real_dev_by_serial(sr):
    """Đọc dòng real_devices theo serial trên máy chủ này (để kiểm trạng thái đang thuê cho blink/selftest/probe/sh)."""
    try:
        q = f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&serial=eq.{urllib.parse.quote(str(sr), safe='')}&select=id,serial,label,status,phone_id,info"
        rows = sb_get(q) or []
        return rows[0] if rows else None
    except Exception:
        return None


def _real_is_rented(sr):
    """True nếu máy thật này đang có khách thuê (chặn blink / selftest / probe / real-sh / real-keep-apps / real-stock-restore)."""
    d = _real_dev_by_serial(sr)
    if not d:
        return False
    return bool(d.get("phone_id") or d.get("status") == "rented")


def real_stock_suggest_one(sr, product_name="", sh_fn=None, dev_get_fn=None):
    """18/12 · Chỉ đọc: gợi ý ROM gốc cần nạp cho 1 bo (KHÔNG tải, KHÔNG nạp, KHÔNG tự chạy)."""
    if not realtools or not hasattr(realtools, "suggest_stock_firmware"):
        return 409, {"ok": False, "error": "Máy chủ chưa có realtools.py hỗ trợ gợi ý ROM gốc."}
    sr = str(sr or "").strip()
    if not sr or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr):
        return 400, {"ok": False, "error": "Thiếu serial máy thật hợp lệ."}
    dev_row = dev_get_fn(sr) if callable(dev_get_fn) else _real_dev_by_serial(sr)
    info_obj = {}
    if isinstance(dev_row, dict):
        raw_inf = dev_row.get("info")
        if isinstance(raw_inf, dict):
            info_obj = dict(raw_inf)
        elif isinstance(raw_inf, str) and raw_inf.strip():
            try:
                parsed = json.loads(raw_inf)
                if isinstance(parsed, dict):
                    info_obj = parsed
            except Exception:
                info_obj = {}
    if sh_fn is not None:
        probe = realtools._read_stock_probe_info(sh_fn, product_name=product_name)
        info_obj.update({k: v for k, v in probe.items() if v})
    elif product_name:
        info_obj["product_name"] = str(product_name).strip()
    sugg = realtools.suggest_stock_firmware(info_obj)
    return 200, {
        "ok": True,
        "serial": sr,
        "label": (dev_row or {}).get("label") or "",
        "status": (dev_row or {}).get("status") or "",
        "rented": bool((dev_row or {}).get("phone_id") or (dev_row or {}).get("status") == "rented"),
        "suggest": sugg,
    }


def real_stock_restore_api(
    sr,
    *,
    confirm=False,
    rom_path="",
    download_fus=False,
    product_name="",
    csc="",
    imei="",
    is_rented_fn=None,
    sh_fn=None,
    install_fn=None,
    adb_fn=None,
    enable_lan_fn=None,
    fus_download_fn=None,
    flash_fn=None,
    dev_get_fn=None,
    sb_patch_fn=None,
    romtool_dir="",
    repo_dir="",
    launcher_apk="",
    dry_run=False,
    check_md5=True,
    online_only=False,
):
    """18/12 · Khôi phục ROM gốc + khoá bootloader + thiết lập lại máy thật (TUYỆT ĐỐI KHÔNG ROOT) cho đúng 1 bo RẢNH."""
    if not realtools or not hasattr(realtools, "real_stock_restore_one"):
        return 409, {"ok": False, "error": "Máy chủ chưa có realtools.py hỗ trợ Khôi phục ROM gốc."}
    chk_rent = is_rented_fn if callable(is_rented_fn) else _real_is_rented
    get_dev = dev_get_fn if callable(dev_get_fn) else _real_dev_by_serial
    patch_fn = sb_patch_fn if callable(sb_patch_fn) else globals().get("sb_patch")

    if sh_fn is None:
        tgt_p = RealSerial(sr)
        def _sh(c, t=30):
            r = shell(tgt_p, c, t)
            return getattr(r, "returncode", 0), out(r)
        sh_use = _sh
    else:
        sh_use = sh_fn

    if install_fn is None:
        tgt_p = RealSerial(sr)
        def _inst(apk_path):
            r = adb(tgt_p, ["install", "-r", "--user", "0", apk_path], 120)
            return getattr(r, "returncode", 0), out(r)
        inst_use = _inst
    else:
        inst_use = install_fn

    if adb_fn is None:
        tgt_p = RealSerial(sr)
        def _adb(args, t=20):
            r = adb(tgt_p, args, t)
            return getattr(r, "returncode", 0), out(r)
        adb_use = _adb
    else:
        adb_use = adb_fn

    if enable_lan_fn is None and reallan is not None and hasattr(reallan, "enable_phone_lan_adb"):
        def _en_lan(s):
            return reallan.enable_phone_lan_adb(s, home=HOME, port=5555)
        lan_use = _en_lan
    else:
        lan_use = enable_lan_fn

    def _update_cert(s, cert_obj):
        row = get_dev(s)
        if not isinstance(row, dict) or not row.get("id"):
            return
        old_inf = row.get("info")
        if isinstance(old_inf, str) and old_inf.strip():
            try:
                base = json.loads(old_inf)
                if not isinstance(base, dict):
                    base = {}
            except Exception:
                base = {}
        elif isinstance(old_inf, dict):
            base = dict(old_inf)
        else:
            base = {}
        c_rec = dict(cert_obj) if isinstance(cert_obj, dict) else {"cert": "unk", "why": ""}
        c_rec["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        base["cert"] = c_rec
        info_s = json.dumps(base, ensure_ascii=False)
        if callable(patch_fn):
            patch_fn(f"/rest/v1/real_devices?id=eq.{urllib.parse.quote(str(row['id']), safe='')}", {"info": info_s})
        _rinfo_set_fn = globals().get("_rinfo_set")
        if callable(_rinfo_set_fn):
            try:
                _rinfo_set_fn(s, base)
            except Exception:
                pass

    rt_dir = romtool_dir or (CFG.get("ROMTOOL_DIR") or "").strip() if "CFG" in globals() else romtool_dir
    if not rt_dir:
        for cand in (
            os.path.join(HOME, "romtool") if "HOME" in globals() else "",
            r"C:\blue\romtool",
            r"C:\blue\CloudBlue-ROM-Magisk-Tool",
        ):
            if cand and os.path.isfile(os.path.join(cand, "romtool.py")):
                rt_dir = cand
                break
    lp_apk = launcher_apk
    if not lp_apk and "HOME" in globals():
        for c_apk in (os.path.join(HOME, "redroid", "cblauncher.apk"), os.path.join(HOME, "cblauncher.apk")):
            if os.path.isfile(c_apk):
                lp_apk = c_apk
                break

    busy_f = globals().get("REAL_BUSY_F")
    return realtools.real_stock_restore_one(
        sr,
        is_rented_fn=chk_rent,
        confirm=bool(confirm),
        rom_path=rom_path,
        download_fus=bool(download_fus),
        product_name=product_name,
        csc=csc,
        imei=imei,
        romtool_dir=rt_dir,
        repo_dir=repo_dir,
        launcher_apk=lp_apk,
        sh_fn=sh_use,
        install_fn=inst_use,
        adb_fn=adb_use,
        enable_lan_fn=lan_use,
        fus_download_fn=fus_download_fn,
        flash_fn=flash_fn,
        cert_update_fn=_update_cert,
        busy_set_fn=(lambda s, w: realtools.real_busy_set(busy_f, s, w, ttl=3600)) if busy_f else None,
        busy_clear_fn=(lambda s: realtools.real_busy_clear(busy_f, s)) if busy_f else None,
        dry_run=dry_run,
        check_md5=check_md5,
        require_relock=(not bool(online_only)),
    )


def real_keep_apps_one(sr, is_rented_fn=None, sh_fn=None, baseline_path=None, state_path=None, cfg=None):
    """17/12r2 · #210: Giữ app cài sẵn hiện có vào baseline + bật lại app `-3` bị tắt (không trong sổ chặn).
    Từ chối (status=409) nếu máy đang cho thuê."""
    sr = str(sr or "").strip()
    if not sr or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr):
        return 400, {"ok": False, "error": "Thiếu serial máy thật hợp lệ."}
    _rbm = globals().get("real_block")
    if _rbm is None or not hasattr(_rbm, "keep_and_reenable_apps"):
        return 409, {"ok": False, "error": "Máy chủ chưa có real_block.py 17/12r2 — bấm Cập nhật máy chủ trước."}
    chk_rent = is_rented_fn if callable(is_rented_fn) else _real_is_rented
    if chk_rent(sr):
        return 409, {"ok": False, "error": "Máy đang có khách thuê — chỉ giữ app cài sẵn trên máy CHƯA cho thuê."}
    bpath = baseline_path if baseline_path is not None else REAL_BASE_F
    spath = state_path if state_path is not None else REAL_BLOCK_STATE_F
    rcfg = cfg if cfg is not None else real_block_cfg()
    cur_rec = _rbm.read_baseline_record(bpath, sr)
    if sh_fn is None:
        tgt_p = RealSerial(sr)
        def _sh(c, t=25):
            r = shell(tgt_p, c, t)
            return getattr(r, "returncode", 0), out(r)
        sh_use = _sh
    else:
        sh_use = sh_fn
    res = _rbm.keep_and_reenable_apps(
        sh_use, serial=sr, baseline_obj=cur_rec.get("baseline"),
        state_path=spath, cfg=rcfg, enable_disabled=True,
    )
    if not res.get("ok"):
        return 502, {"ok": False, "serial": sr, "error": f"Không đọc được danh sách app trên máy {sr} ({res.get('error') or 'adb'})."}
    _rbm.update_baseline_file(bpath, sr, baseline=res["baseline"], fix_ver=getattr(_rbm, "REAL_KEEP_FIX_VER", "17.12r2"))
    kept = res.get("kept") or []
    added = res.get("added") or []
    enabled = res.get("enabled") or []
    skipped = res.get("skipped_blocked") or []
    failed = res.get("failed") or []
    return 200, {
        "ok": True,
        "serial": sr,
        "kept": kept,
        "added": added,
        "enabled": enabled,
        "skipped_blocked": skipped,
        "failed": failed,
        "msg": f"📌 Đã giữ {len(kept)} app (+{len(added)} mới vào baseline), bật lại {len(enabled)} app bị tắt"
               + (f", giữ nguyên chặn {len(skipped)} app" if skipped else "") + ".",
    }


def real_gsf_clean_one(sr, is_rented_fn=None, sh_fn=None, dev_get_fn=None, sb_patch_fn=None, force=False):
    """#245/#253: Làm mới CH Play cho máy thật (CHỈ admin; mặc định chặn máy đang thuê, force=True khi admin tự xác nhận).
    Chạy `pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf`
    (KHÔNG pm clear GMS/GSF, KHÔNG gọi real_integrity_apply, KHÔNG cài PIF) → đọc lại GSF, trả `(status, {ok, gsf})`."""
    sr = str(sr or "").strip()
    if not sr or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr):
        return 400, {"ok": False, "error": "Thiếu serial máy thật hợp lệ."}
    if not force:
        chk_rent = is_rented_fn if callable(is_rented_fn) else _real_is_rented
        if chk_rent(sr):
            return 409, {"ok": False, "error": "Máy đang có khách thuê — chỉ làm mới CH Play cho máy đang rảnh."}
    if sh_fn is None:
        tgt_p = RealSerial(sr)
        def _sh(c, t=30):
            return out(shell(tgt_p, c, t))
        sh_use = _sh
    else:
        def _sh(c, t=30):
            r = sh_fn(c, t)
            if isinstance(r, tuple):
                return str(r[1] if len(r) > 1 else "")
            return str(r or "")
        sh_use = _sh
    sh_use("pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf", 40)
    _rp_fn = getattr(globals().get("realphone"), "read_gsf", None)
    if callable(_rp_fn):
        gsf_val = _rp_fn(sh_use)
    else:
        _ob = sh_use("am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf", 20)
        _mb = re.search(r'result=1,\s*data="(\d{6,25})"', _ob or "")
        if _mb:
            gsf_val = _mb.group(1)
        else:
            _oq = sh_use("content query --uri content://com.google.android.gsf.gservices --where \"name='android_id'\"", 20)
            _mq = re.search(r"value=(\d{6,25})", _oq or "")
            gsf_val = _mq.group(1) if _mq else ""
    if gsf_val:
        try:
            _dev_get = dev_get_fn or _real_dev_by_serial
            _patch = sb_patch_fn or sb_patch
            d_rd = _dev_get(sr)
            if isinstance(d_rd, dict) and d_rd.get("id"):
                info_obj = _real_parse_info(d_rd.get("info"))
                info_obj["gsf"] = gsf_val
                info_obj["gsf_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                info_s = json.dumps(info_obj, ensure_ascii=False)
                _rinfo_set(sr, info_s)
                _patch(f"/rest/v1/real_devices?id=eq.{d_rd['id']}", {"info": info_s})
        except Exception:
            pass
    return 200, {"ok": True, "gsf": gsf_val}


def _real_read_gsf(sh_fn):
    """#245/#247: Đọc mã GSF phía máy thật qua realphone.read_gsf (broadcast vn.cloudblue.gsfid rồi dự phòng content query)."""
    _rp = globals().get("realphone")
    if _rp is not None and hasattr(_rp, "read_gsf"):
        return _rp.read_gsf(sh_fn)
    o_b = sh_fn("am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf", 20)
    if isinstance(o_b, tuple):
        o_b = str(o_b[1] if len(o_b) > 1 else "")
    m_b = re.search(r'result=1,\s*data="(\d{6,25})"', str(o_b or ""))
    if m_b:
        return m_b.group(1)
    o_q = sh_fn("content query --uri content://com.google.android.gsf.gservices --where \"name='android_id'\"", 20)
    if isinstance(o_q, tuple):
        o_q = str(o_q[1] if len(o_q) > 1 else "")
    m_q = re.search(r"value=(\d{6,25})", str(o_q or ""))
    return m_q.group(1) if m_q else ""


def real_gfix_one(sh_fn):
    """#245/#247: Act `gfix` cho máy thật — làm mới CH Play mà KHÔNG cài PIF, KHÔNG xoá GSF/GMS."""
    r = sh_fn("pm clear com.android.vending; am force-stop com.google.android.gms; am force-stop com.google.android.gsf", 40)
    txt = str(r[1] if isinstance(r, tuple) and len(r) > 1 else (r or ""))
    return {"ok": True, "out": txt[-200:]}


_rinfo_cache = {}


def _rinfo_set(sr, info):
    if sr and info:
        if len(_rinfo_cache) > 500: _rinfo_cache.clear()
        _rinfo_cache[str(sr)] = info


def _rinfo_cert(sr):
    """17/12r3 · #212: Trích object cert từ real_devices.info đã đệm (_rinfo_cache)."""
    info = _rinfo_cache.get(str(sr or ""))
    if not info: return None
    try:
        d = json.loads(info) if isinstance(info, str) else info
        c = d.get("cert") if isinstance(d, dict) else None
        return c if isinstance(c, dict) else None
    except Exception:
        return None


def _real_top_pkg(port):
    """17/12r3 · #212: Đọc tên gói app đang mở trên cùng của máy thật (chỉ đọc, để play.html nhắc game cần chứng nhận)."""
    try:
        o = out(shell(port, "dumpsys window 2>/dev/null | grep -m2 -E 'mCurrentFocus|mFocusedApp'", 8))
        m = re.search(r"\b([A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+)/", o or "")
        return m.group(1) if m else ""
    except Exception:
        return ""


def _real_adb_connect(lan_target, timeout=10):
    """17/12r4 · #214: Gọi `adb connect <ip:port>` qua cùng đường dẫn `adb()` (hỗ trợ cả Docker lẫn winshim)."""
    tgt = str(lan_target or "").strip()
    if not tgt or ":" not in tgt:
        return False, "not-lan"
    r = subprocess.run(["docker", "exec", WSNAME, "adb", "connect", tgt], capture_output=True, timeout=timeout)
    o = out(r)
    low = o.lower()
    ok = r.returncode == 0 and ("connected to" in low or "already connected" in low) and "cannot" not in low and "failed" not in low
    return ok, o


def _real_parse_info(raw_info):
    if isinstance(raw_info, dict):
        return dict(raw_info)
    if isinstance(raw_info, str) and raw_info.strip():
        try:
            obj = json.loads(raw_info)
            if isinstance(obj, dict):
                return dict(obj)
        except Exception:
            pass
    return {}


def _real_box_slot_str(info_obj):
    """17/12r4 · #214: Định dạng chuỗi 'Box X · khe N' từ `real_devices.info`."""
    d = _real_parse_info(info_obj)
    bx_raw = str(d.get("box_name") or d.get("box") or "").strip()
    if bx_raw:
        m = re.fullmatch(r"(?i)box\s*(\d+)", bx_raw)
        bx_str = f"Box {m.group(1)}" if m else (bx_raw if bx_raw.lower().startswith("box") else f"Box {bx_raw}")
    else:
        bx_str = "Box ?"
    sl = d.get("slot")
    sl_str = f"khe {sl}" if (sl is not None and str(sl).strip() != "") else "khe ?"
    return f"{bx_str} · {sl_str}"


# 17/12r4 · #217: "làm mới" máy thật = đóng mọi app khách (giữ dữ liệu) + dọn tiến trình nền + về màn chính, KHÔNG tắt nguồn
REAL_SOFT_RESTART_SH = (
    "for p in $(pm list packages -3 2>/dev/null | sed 's/^package://'); do "
    "case \"$p\" in vn.cloudblue.*) ;; *) am force-stop \"$p\" 2>/dev/null;; esac; done; "
    "am kill-all 2>/dev/null; input keyevent 3; svc power stayon usb; input keyevent 224; wm dismiss-keyguard; echo @@soft=ok"
)
REAL_SOFT_RESTART_MSG = ("Đã làm mới máy: đóng toàn bộ ứng dụng (dữ liệu giữ nguyên) và về màn hình chính. "
                         "Máy thật loại này không tắt nguồn từ xa để tránh mất kết nối.")


def real_reboot_run(
    port,
    jid=None,
    jobs_map=None,
    adb_fn=None,
    shell_fn=None,
    connect_fn=None,
    dev_get_fn=None,
    sb_patch_fn=None,
    sleep_fn=None,
    target_fn=None,
    log_fn=None,
    wait_s=None,
    poll_s=None,
    force_hard=False,
):
    """17/12r4 · #214/#217: Khởi động lại an toàn cho máy thật (đặc biệt bo Box P30 chỉ nối LAN):
      - Trước reboot (via=lan): thử `setprop persist.adb.tcp.port 5555` (và cờ `/data/adb/cb_lan_adb` nếu có root) rồi đọc lại,
        ghi vào `real_devices.info.adb_persist` ('ok'/'no').
      - Sau reboot: trong thời gian chờ (`REAL_REBOOT_WAIT`), cứ 5s chạy `adb connect <ip:port>` rồi mới `get-state`.
      - Quá `REAL_REBOOT_WAIT` mà không lên trên LAN:
        + Báo rõ: 'Máy thật không lên lại trên LAN sau khi khởi động — cần rút/cắm lại bo (Box X · khe N)'.
        + Máy KHÔNG có khách thuê → đặt `real_devices.status = 'maint'`.
        + Máy ĐANG có khách thuê → KHÔNG đổi `status`, chỉ ghi `info.need_replug=true` + thời điểm.
        + In log cảnh báo cho admin.
      - #217: bo LAN mà KHÔNG giữ được cổng ADB qua khởi động (persist.adb.tcp.port trống → tắt nguồn là mất LAN
        vĩnh viễn tới khi cắm USB) → KHÔNG tắt nguồn, chỉ LÀM MỚI máy (đóng mọi app khách, giữ dữ liệu, về màn chính).
        Admin bấm ÉP khởi động lại (`force_hard=True`) mới tắt nguồn thật.
    """
    _adb = adb_fn or adb
    _sh = shell_fn or shell
    _conn = connect_fn or _real_adb_connect
    _dev_get = dev_get_fn or _real_dev_by_serial
    _patch = sb_patch_fn or sb_patch
    _sleep = sleep_fn or time.sleep
    _tgt_fn = target_fn or _real_adb_target
    _log = log_fn or log
    _wait = REAL_REBOOT_WAIT if wait_s is None else float(wait_s)
    _poll = REAL_REBOOT_POLL if poll_s is None else float(poll_s)
    _jobs = JOBS if jobs_map is None else jobs_map

    def _set_msg(m):
        if jid is not None and isinstance(_jobs, dict) and jid in _jobs:
            _jobs[jid]["msg"] = m

    def _out(r):
        if isinstance(r, str):
            return r.strip()
        if isinstance(r, tuple):
            return str(r[1] if len(r) > 1 else "").strip()
        return out(r)

    def _rc(r):
        if isinstance(r, tuple):
            return int(r[0])
        return int(getattr(r, "returncode", 0))

    sr = str(port)
    _set_msg("Đang khởi động lại điện thoại thật…")
    d_rd = None
    try:
        d_rd = _dev_get(sr)
    except Exception:
        d_rd = None
    info_obj = _real_parse_info((d_rd or {}).get("info") if isinstance(d_rd, dict) else _rinfo_cache.get(sr))
    rd_id = (d_rd or {}).get("id") if isinstance(d_rd, dict) else None
    rd_label = ((d_rd or {}).get("label") if isinstance(d_rd, dict) else None) or sr

    tgt = str(_tgt_fn(port) or "").strip()
    _rlm = globals().get("reallan")
    is_lan_tgt = bool(_rlm.is_lan_target(tgt)) if (_rlm is not None and hasattr(_rlm, "is_lan_target")) else bool(
        re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}", tgt) and not tgt.startswith(("127.", "0."))
    )
    lan_target = tgt if is_lan_tgt else ""
    if not lan_target and str(info_obj.get("via") or "").lower() == "lan":
        ip_i = str(info_obj.get("lan_ip") or info_obj.get("eth0") or "").strip()
        if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", ip_i) and not ip_i.startswith(("127.", "0.")):
            try:
                pt_i = int(info_obj.get("adb_tcp_port") or 5555)
            except Exception:
                pt_i = 5555
            lan_target = f"{ip_i}:{pt_i if 1 <= pt_i <= 65535 else 5555}"
            is_lan_tgt = True
    lan_port = 5555
    if lan_target and ":" in lan_target:
        try:
            lan_port = int(lan_target.rsplit(":", 1)[1])
        except ValueError:
            lan_port = 5555

    # 1. Trước khi reboot máy via=lan: thử setprop persist.adb.tcp.port 5555 rồi đọc lại → ghi info.adb_persist
    if is_lan_tgt:
        persist_st = "no"
        try:
            if _rlm is not None and hasattr(_rlm, "try_persist_lan_adb"):
                pr = _rlm.try_persist_lan_adb(lambda c, t=12: _out(_sh(port, c, t)), port=lan_port)
                persist_st = "ok" if pr.get("persist") else "no"
            else:
                o_p = _out(_sh(
                    port,
                    f"setprop persist.adb.tcp.port {lan_port} 2>/dev/null; getprop persist.adb.tcp.port 2>/dev/null",
                    10,
                ))
                persist_st = "ok" if str(lan_port) in o_p else "no"
        except Exception:
            persist_st = "no"
        info_obj["adb_persist"] = persist_st
        info_obj["adb_persist_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        info_s = json.dumps(info_obj, ensure_ascii=False)
        _rinfo_set(sr, info_s)
        if rd_id:
            try:
                _patch(f"/rest/v1/real_devices?id=eq.{rd_id}", {"info": info_s})
            except Exception:
                pass
        if persist_st != "ok" and not force_hard:
            _set_msg("Đang làm mới máy (đóng ứng dụng, giữ nguyên dữ liệu)…")
            _sh(port, REAL_SOFT_RESTART_SH, 60)
            _log(f"[máy thật] {rd_label} ({sr}): bo LAN chưa giữ cổng ADB qua khởi động → LÀM MỚI thay vì tắt nguồn (#217)")
            return REAL_SOFT_RESTART_MSG

    # 05/12: S10 chỉ có root (Magisk) khi khởi động qua recovery → "reboot recovery" (khởi động thường là mất root)
    mdl = _out(_sh(port, "getprop ro.product.model", 10))
    via_rec = bool(re.match(r"^(?:SM-)?G97[0357]", mdl, re.I))
    _obl = getattr(globals().get("realphone"), "oem_reboot_block", None)   # 19/12r7 · #399
    _omsg = _obl(lambda c: _out(_sh(port, c, 15))) if _obl else ""
    if _omsg: raise RuntimeError(_omsg)
    r = _adb(port, ["reboot", "recovery"] if via_rec else ["reboot"], timeout=30)
    if _rc(r):
        raise RuntimeError("Không khởi động lại được: " + _out(r)[-200:])

    _set_msg("Đang chờ điện thoại khởi động xong (tối đa 3 phút)…")
    t0 = time.time()
    booted = False
    while time.time() - t0 < _wait:
        _sleep(_poll)
        if is_lan_tgt and lan_target:
            try:
                _conn(lan_target)
            except Exception:
                pass
        if _out(_adb(port, ["get-state"], 10)) == "device":
            if _out(_sh(port, "getprop sys.boot_completed", 10)) == "1":
                booted = True
                break

    if booted:
        # máy đang thuê: giữ màn hình thức, KHÔNG cho ngủ lại
        for c_ in ("svc power stayon usb", "input keyevent 224", "wm dismiss-keyguard"):
            _sh(port, c_, 10)
        if info_obj.get("need_replug"):
            info_obj.pop("need_replug", None)
            info_obj.pop("need_replug_at", None)
            info_s = json.dumps(info_obj, ensure_ascii=False)
            _rinfo_set(sr, info_s)
            if rd_id:
                try:
                    _patch(f"/rest/v1/real_devices?id=eq.{rd_id}", {"info": info_s})
                except Exception:
                    pass
        return "Máy thật đã khởi động lại xong."

    if is_lan_tgt:
        box_slot = _real_box_slot_str(info_obj)
        msg = f"Máy thật không lên lại trên LAN sau khi khởi động — cần rút/cắm lại bo ({box_slot})"
        # Kiểm tra máy có đang có khách thuê hay không
        try:
            d_now = _dev_get(sr)
            if isinstance(d_now, dict):
                d_rd = d_now
                rd_id = d_now.get("id") or rd_id
        except Exception:
            pass
        is_rented = bool(isinstance(d_rd, dict) and (d_rd.get("phone_id") or d_rd.get("status") == "rented"))
        info_obj["need_replug"] = True
        info_obj["need_replug_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        info_s = json.dumps(info_obj, ensure_ascii=False)
        _rinfo_set(sr, info_s)
        if rd_id:
            patch_body = {"info": info_s}
            if not is_rented:
                patch_body["status"] = "maint"
                patch_body["note"] = msg[:300]
            try:
                _patch(f"/rest/v1/real_devices?id=eq.{rd_id}", patch_body)
            except Exception as e:
                _log(f"[máy thật] ⚠️ lỗi cập nhật real_devices sau reboot LAN {sr}: {e}")
        _log(
            f"[máy thật] ⚠️ CẢNH BÁO ADMIN — {rd_label} ({sr}): {msg}"
            + (" [máy đang có khách thuê — giữ nguyên status, đặt info.need_replug=true]" if is_rented else " [đã chuyển status=maint]")
        )
        return msg

    return "Máy thật đã khởi động lại, đang kết nối lại…"


def _real_adb_target(port):
    """15/12r2: ánh xạ serial máy thật sang địa chỉ ADB LAN (`ip:5555`) qua logs/real-lan-map.json, có dự phòng từ real_devices.info (via=lan, lan_ip/eth0)."""
    sr = str(port or "").strip()
    if not sr or ":" in sr:
        return sr
    map_f = os.path.join(HOME, "logs", "real-lan-map.json")
    has_rec = False
    _rlm = globals().get("reallan")
    if _rlm is not None:
        try:
            mapped = _rlm.resolve_target(sr, map_f)
            if hasattr(_rlm, "device_info_from_map"):
                has_rec = bool(_rlm.device_info_from_map(sr, map_f))
            if mapped and mapped != sr:
                return mapped
        except Exception:
            pass
    if not has_rec:
        info = _rinfo_cache.get(sr)
        if info:
            try:
                dinfo = json.loads(info) if isinstance(info, str) else info
                if isinstance(dinfo, dict) and str(dinfo.get("via") or "").lower() == "lan":
                    ip = str(dinfo.get("lan_ip") or dinfo.get("eth0") or "").strip()
                    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", ip) and not ip.startswith(("127.", "0.")):
                        try: pt = int(dinfo.get("adb_tcp_port") or 5555)
                        except Exception: pt = 5555
                        if not (1 <= pt <= 65535): pt = 5555
                        return f"{ip}:{pt}"
            except Exception:
                pass
    return sr

REAL_ROOT_APPS = str(CFG.get("REAL_ROOT_APPS", "0")).strip().lower() in ("1", "true", "yes", "on")   # 05/12: =1 ép luôn cho khách bật root (bỏ qua công tắc web)
_real_root_cache = {"t": 0.0, "v": True}
_real_root_lock = threading.Lock()
REAL_ROOT_CACHE_S = 60
_REAL_ROOT_OFF = ("false", "0", "off", "no")


def real_root_apps_on():
    """05/12 · Khách có được bật 🔓 Root cho app (Termux…) trên máy thật không.
    MẶC ĐỊNH CÓ (chủ shop chốt: khách được toàn quyền bật root). Chỉ chặn khi admin tắt rõ trên web
    (settings.real_root_apps = false / "false" / 0 / "off"). REAL_ROOT_APPS=1 (cloudphone.conf) ép luôn cho phép.
    Cache 60 giây, lỗi mạng giữ giá trị cũ."""
    if REAL_ROOT_APPS:
        return True
    with _real_root_lock:
        now = time.time()
        if now - _real_root_cache["t"] < REAL_ROOT_CACHE_S:
            return _real_root_cache["v"]
        try:
            rows = sb_get("/rest/v1/settings?id=eq.1&select=data") or []
            data = (rows[0].get("data") if rows and isinstance(rows[0], dict) else None) or {}
            raw = data.get("real_root_apps") if isinstance(data, dict) else None
            if raw is None or raw == "":
                val = True                       # chưa đặt → cho phép
            elif isinstance(raw, bool):
                val = raw
            elif isinstance(raw, (int, float)):
                val = raw != 0
            else:
                val = str(raw).strip().lower() not in _REAL_ROOT_OFF
            _real_root_cache["v"] = val
            _real_root_cache["t"] = time.time()
        except Exception:
            _real_root_cache["t"] = time.time()
        return _real_root_cache["v"]
REAL_BUSY_F = os.path.join(HOME, "logs", "real-busy.json")
REAL_REQ_F = os.path.join(HOME, "logs", "real-req.json")     # 08/12: nút điều khiển máy thật trên web → cloudphoned làm
REAL_FPS_F = os.path.join(HOME, "logs", "real-fps.json")
REAL_PROXY_F = os.path.join(HOME, "logs", "real-proxy.json")
REAL_VPN_F = os.path.join(HOME, "logs", "real-vpn.json")
REAL_ROOTALL_F = os.path.join(HOME, "logs", "real-rootall.json")
_vpn_cfg_lock = threading.Lock()
_vpn_cfg_cache = {"v": True, "t": 0.0, "thu": ()}
_vpn_fw_lock = threading.Lock()
_vpn_fw_done = False
_vpn_boot_lock = threading.Lock()
_vpn_boot_t = 0.0


def vpn_cfg_on(pid="", force=False):
    """02/01r5 · #173: công cụ Thay đổi IP máy có bật không. settings.data.vpn = {"on": false, "thu": ["8 ký tự đầu mã máy", …]}:
    on = false là tắt với khách; máy thử trong "thu" vẫn dùng được."""
    return _vpn_cfg_doc(force) or bool(pid and str(pid).lower().startswith(_vpn_cfg_cache["thu"]))


def _vpn_cfg_doc(force=False):
    """Đọc settings.data.vpn.on (đệm 60 giây; chỉ tắt khi === false)."""
    with _vpn_cfg_lock:
        now_t = time.time()
        if not force and _vpn_cfg_cache["t"] > 0 and now_t - _vpn_cfg_cache["t"] < 60:
            return _vpn_cfg_cache["v"]
        val = True
        try:
            rows = sb_get("/rest/v1/settings?id=eq.1&select=data") or []
            data = (rows[0].get("data") if rows and isinstance(rows[0], dict) else None) or {}
            v = data.get("vpn") if isinstance(data, dict) else None
            ds = v.get("thu") if isinstance(v, dict) else None
            _vpn_cfg_cache["thu"] = tuple(str(x).strip().lower() for x in ds if len(str(x).strip()) >= 8)[:50] if isinstance(ds, list) else ()
            if isinstance(v, dict) and v.get("on") is False:
                val = False
        except Exception:
            if _vpn_cfg_cache["t"] > 0:
                _vpn_cfg_cache["t"] = now_t
                return _vpn_cfg_cache["v"]
        _vpn_cfg_cache["v"] = val
        _vpn_cfg_cache["t"] = now_t
        return val


def _vpn_fw_allow(home):
    """02/01r5 · #173: Mở tường lửa Windows cho cbvpn.exe nghe cổng SOCKS5 trên mạng nhà (có rồi thì thôi)."""
    global _vpn_fw_done
    if not IS_WIN:
        return
    with _vpn_fw_lock:
        if _vpn_fw_done:
            return
        _vpn_fw_done = True
    nm = "CloudBlue cbvpn LAN"
    nw = 0x08000000 if IS_WIN else 0
    exe = os.path.abspath(os.path.join(home, "vpn", "cbvpn.exe"))
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", f"name={nm}", "verbose"],
                           capture_output=True, creationflags=nw, timeout=20)
        if r.returncode == 0:
            if exe.lower().encode("mbcs" if IS_WIN else "utf-8", "replace") in (r.stdout or b"").lower():
                return
            # 02/01r8: luật cũ trỏ sai file (tạo lúc cbvpn.exe chưa tải xong) → xoá, tạo lại
            subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={nm}"],
                           capture_output=True, creationflags=nw, timeout=20)
        cong = str(getattr(cbvpnctl, "CONG_SOCKS", 12099) or 12099)
        subprocess.run(
            ["netsh", "advfirewall", "firewall", "add", "rule", f"name={nm}", "dir=in", "action=allow",
             f"program={exe}", "protocol=TCP", f"localport={cong}", "remoteip=localsubnet", "profile=any"],
            capture_output=True, creationflags=nw, timeout=20,
        )
    except Exception:
        pass
REAL_REBOOT_WAIT = 180
REAL_REBOOT_POLL = 5
REAL_REBOOT_GAP = 300          # 05/12 15:01: khách khởi động lại máy thật tối đa 1 lần / 5 phút (chống phá) — admin không giới hạn
_real_reboot_t = {}

REAL_ACTS = (
    "info", "key", "ime", "text", "url", "shot", "apps", "launch", "stop", "uninstall", "clear",
    "upload", "fromurl", "play", "home", "macro",
    "rotate", "density", "gsf", "gsfclean", "gfix", "pif", "clog", "store", "gps", "clone", "win", "display", "root", "rootcfg", "rootall", "proxy", "vpn", "reboot",
)
_rcache = {}


def real_serial(p):
    """Số máy USB của đơn máy thật — CHỈ khi máy đó đang gắn với máy chủ NÀY (real_devices.node). Nhớ 30 giây. Không có → None."""
    rid = str(p.get("real_device") or "")
    if not UUID.match(rid): return None
    now = time.time(); c = _rcache.get(rid)
    if c and c[1] > now: return c[0]
    sr = None
    try:
        d = (sb_get(f"/rest/v1/real_devices?id=eq.{rid}&select=serial,node,info") or [None])[0] or {}
        if d.get("node") == NODE_ID and re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", str(d.get("serial") or "")):
            sr = RealSerial(d["serial"])
            _rinfo_set(d["serial"], d.get("info"))
    except Exception:
        return c[0] if c else None                   # lỗi mạng → dùng số máy nhớ lần trước (nếu có)
    if len(_rcache) > 500: _rcache.clear()
    _rcache[rid] = (sr, now + 30)
    return sr


def port_key(port):
    """Khoá các bảng nhớ theo máy: cổng máy ảo (số) hoặc số máy USB của máy thật."""
    return port if isinstance(port, RealSerial) else int(port)


def is_memu(port):
    """Máy MEmu cũ trên Windows (cổng ≥ 21500) — máy thật thì không."""
    return not isinstance(port, RealSerial) and int(port) >= 21500


def port_owners(port):
    now = time.time(); c = _pcache.get(port)
    if c and c[1] > now: return c[0]
    rows = [r for r in (sb_get(f"/rest/v1/cloud_phones?port=eq.{int(port)}&status=eq.active&locked=is.false&select=id,user_id,node,container,port") or [])
            if on_node(r) and local_row(r) and str(r.get("port")) == str(int(port))]      # 30/11e: máy phải nằm trên máy chủ này, đúng cổng này
    owners = {r["user_id"] for r in rows}
    for r in rows: owners |= share_users(r["id"])          # người được chia sẻ cũng xem/điều khiển được
    _pcache[port] = (owners, now + 20)
    return owners


# ---------------- Cookie ký HMAC (cho trình điều khiển) ----------------
def _mac(raw):
    return hmac.new(SECRET, raw.encode(), hashlib.sha256).hexdigest()[:40]


def sign(d):
    raw = base64.urlsafe_b64encode(json.dumps(d, separators=(",", ":")).encode()).decode().rstrip("=")
    return raw + "." + _mac(raw)


def verify(v):
    try:
        raw, mac = v.rsplit(".", 1)
        if not hmac.compare_digest(mac, _mac(raw)): return None
        d = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
        return d if d.get("exp", 0) > time.time() else None
    except Exception:
        return None


# ---------------- ADB ----------------

# =====================================================================================================
# 30/11c · ⚡ TỰ ĐỘNG CLICK CHẠY NGẦM 24/7 TRÊN MÁY CHỦ (/cpapi/<id>/macro)
# Khách thoát app / đóng web / tắt điện thoại máy vẫn tự bấm đều tới khi khách bấm Dừng hoặc hết lượt.
# =====================================================================================================
_MACRO_LOCK = threading.Lock()
_MACRO_JOBS = {}   # phone_id -> {"run_id": int, "stop": bool, "paused": bool, "loop": int, "name": str, "t0": float}

def _macro_compile(ev):
    """Đổi chuỗi sự kiện [t_ms, act, ptr, nx, ny] thành các bước tap / swipe gọn cho adb input."""
    if not isinstance(ev, list): return []
    downs = {}
    steps = []
    for item in ev[:2000]:
        if not isinstance(item, (list, tuple)) or len(item) < 5: continue
        try: t_ms, act, ptr = int(_num(item[0], 0, 36e5, -1)), int(_num(item[1], -1, 9, -1)), int(_num(item[2], 0, 9, 0))
        except (TypeError, ValueError, OverflowError): continue
        if t_ms < 0 or act not in (0, 1, 2, 3): continue          # 03/12a: bước sai dạng → bỏ (trước đây làm lỗi cả yêu cầu)
        nx, ny = _num(item[3], 0.0, 1.0, 0.5), _num(item[4], 0.0, 1.0, 0.5)
        if act == 0:
            downs[ptr] = (t_ms, nx, ny)
        elif act in (1, 3):
            st = downs.pop(ptr, None)
            if not st: continue
            t0, x0, y0 = st
            dur = max(0, t_ms - t0)
            dist = ((nx - x0) ** 2 + (ny - y0) ** 2) ** 0.5
            if dist < 0.025 and dur < 350:
                steps.append((t0, "tap", x0, y0, x0, y0, 0))
            else:
                steps.append((t0, "swipe", x0, y0, nx, ny, max(60, min(5000, dur))))
    for ptr, (t0, x0, y0) in downs.items():
        steps.append((t0, "tap", x0, y0, x0, y0, 0))
    steps.sort(key=lambda x: x[0])
    return steps

def _macro_wake_real(port):
    """15/12r2 · Giữ máy thật luôn sáng màn hình, mở khoá keyguard & đánh dấu bận macro để real_daemon không cho máy ngủ khi khách thoát app."""
    if not isinstance(port, RealSerial):
        return
    try:
        shell(port, "svc power stayon true; dumpsys power 2>/dev/null | grep -q 'mWakefulness=Awake' || (input keyevent 224; wm dismiss-keyguard); true", 12)
    except Exception:
        pass
    try:
        if realtools:
            realtools.real_busy_set(REAL_BUSY_F, str(port), "macro", ttl=120)
    except Exception:
        pass


def _macro_clear_busy_real(port):
    """15/12r2 · Gỡ cờ bận macro của máy thật khi đã dừng hẳn và không còn kịch bản nào khác chạy trên cùng serial."""
    if not isinstance(port, RealSerial) or not realtools:
        return
    sr = str(port)
    with _MACRO_LOCK:
        still = any((not j.get("stop")) and str(j.get("port") or "") == sr for j in _MACRO_JOBS.values())
    if not still:
        try:
            realtools.real_busy_clear(REAL_BUSY_F, sr)
        except Exception:
            pass


def _macro_input(port, cmd, timeout=10):
    """15/12r2 · Gửi lệnh input tap/swipe trên máy thật: nếu ROM chặn quyền INJECT_EVENTS từ shell → tự thử lại qua su -c."""
    r = shell(port, cmd, timeout)
    if isinstance(port, RealSerial):
        o = out(r)
        if r.returncode != 0 or any(k in o for k in ("SecurityException", "INJECT_EVENTS", "Permission Denial")):
            r2 = shell(port, f"su -c {shlex.quote(cmd)}", timeout)
            if r2.returncode == 0:
                return r2
    return r


def _macro_screen_wh(port):
    """Đọc chính xác kích thước màn hình thực tế (đã xoay ngang/dọc) trên Android 9, 10, 12 và 15 (tối ưu riêng cho máy thật)."""
    is_real = isinstance(port, RealSerial)
    def _from_dumpsys():
        o = out(shell(port, "dumpsys window displays | grep -E 'cur=|mCurrentRotation|DisplayFrames' | head -n 12 ; wm size"
                      + ("" if is_real else " ; dumpsys input | grep -m1 SurfaceOrientation"), 8))
        rot = None
        if re.search(r"mCurrentRotation=ROTATION_(90|270)|ROTATION_(90|270)", o): rot = 1
        elif re.search(r"mCurrentRotation=ROTATION_(0|180)|ROTATION_(0|180)", o): rot = 0
        elif not is_real:
            mr = re.search(r"SurfaceOrientation:\s*(\d)", o)
            if mr: rot = int(mr.group(1))
        m = re.search(r"cur=(\d+)x(\d+)", o)
        if m:
            w, h = int(m.group(1)), int(m.group(2))
            if w >= 200 and h >= 200:
                if rot in (1, 3) and w < h: w, h = h, w
                elif rot in (0, 2) and w > h: w, h = h, w
                return w, h
        m_df = re.search(r"DisplayFrames[^\n]*?w=(\d+)\s+h=(\d+)", o)
        if m_df:
            w, h = int(m_df.group(1)), int(m_df.group(2))
            if w >= 200 and h >= 200:
                if rot in (1, 3) and w < h: w, h = h, w
                elif rot in (0, 2) and w > h: w, h = h, w
                return w, h
        m2 = re.findall(r"(?:Override|Physical) size:\s*(\d+)x(\d+)", o)
        if m2:
            w, h = int(m2[-1][0]), int(m2[-1][1])
            if rot in (1, 3) and w < h: w, h = h, w
            elif rot in (0, 2) and w > h: w, h = h, w
            return w, h
        return None
    def _from_screencap():
        r0 = adb(port, ["exec-out", "sh", "-c", "screencap | head -c 16"], 6)
        raw16 = r0.stdout or b""
        if len(raw16) >= 8:
            fw = int.from_bytes(raw16[0:4], "little")
            fh = int.from_bytes(raw16[4:8], "little")
            if 200 <= fw <= 4096 and 200 <= fh <= 4096:
                return fw, fh
        return None
    if is_real:
        # 15/12r2 · Máy thật (Samsung / Box P30 LAN): dumpsys window displays nhanh (~40ms), không bị SIGPIPE/FLAG_SECURE
        try:
            res = _from_dumpsys()
            if res: return res
        except Exception:
            pass
        try:
            res = _from_screencap()
            if res: return res
        except Exception:
            pass
        return 1080, 2220
    try:
        res = _from_screencap()
        if res: return res
    except Exception:
        pass
    try:
        res = _from_dumpsys()
        if res: return res
    except Exception:
        pass
    return 720, 1280

try: MACRO_MAX = max(1, int(CFG.get("MACRO_MAX", "30") or 30))            # 30/11e: số kịch bản chạy ngầm cùng lúc trên 1 máy chủ
except ValueError: MACRO_MAX = 30
try: MACRO_WATCH_S = max(0.5, float(CFG.get("MACRO_WATCH_S", "1") or 1))  # canh hình: 2 lần chụp màn cách nhau ÍT NHẤT ngần này giây (mỗi lần chụp ~4 MB qua adb)
except ValueError: MACRO_WATCH_S = 1.0
MACRO_G_MAX, MACRO_RULES_MAX, MACRO_SUB_MAX = 16, 40, 60                 # 03/12a: lưới mẫu tối đa 16×16 · tối đa 40 hình canh · 60 kịch bản kèm theo


def _num(v, lo, hi, d):
    """Số trong [lo, hi]. Không phải số / NaN → d. Mọi con số khách gửi lên cho ⚡ tự động click đều đi qua đây."""
    try: x = float(v)
    except (TypeError, ValueError): return d
    return d if x != x else max(lo, min(hi, x))


def _macro_rule(r):
    """03/12a · lọc 1 luật canh hình khách gửi (web / app / file kịch bản nhập từ người khác): số nào cũng kẹp trong khoảng, mẫu ảnh phải đúng cỡ lưới
       (≤ 16×16) — luật sai dạng không làm máy chủ tính toán nặng / lỗi giữa chừng. Sai → None."""
    if not isinstance(r, dict) or r.get("on") is False: return None
    o = {"id": str(r.get("id") or "")[:64], "nx": _num(r.get("nx"), 0, 1, 0.5), "ny": _num(r.get("ny"), 0, 1, 0.5),
         "nw": _num(r.get("nw"), 0.03, 0.45, 0.07), "nh": _num(r.get("nh"), 0.03, 0.45, 0.07),
         "cond": str(r.get("cond") or "match")[:12], "zone": str(r.get("zone") or "near")[:8], "act": str(r.get("act") or "click_found")[:80],
         "sim": _num(r.get("sim"), 50, 99, 82), "tol": _num(r.get("tol"), 8, 90, 28), "cool": _num(r.get("cool"), 0.5, 300, 2.5)}
    if r.get("tx") is not None: o["tx"] = _num(r.get("tx"), 0, 1, o["nx"])
    if r.get("ty") is not None: o["ty"] = _num(r.get("ty"), 0, 1, o["ny"])
    tpl, rgb = r.get("tpl"), r.get("rgb")
    try:
        if isinstance(tpl, list) and 48 <= len(tpl) <= MACRO_G_MAX * MACRO_G_MAX * 3:
            g = int(round((len(tpl) / 3.0) ** 0.5))
            if g * g * 3 == len(tpl) and 4 <= g <= MACRO_G_MAX: o["tpl"], o["g"] = [max(0, min(255, int(x))) for x in tpl], g
        if isinstance(rgb, list) and len(rgb) == 147: o["rgb"] = [max(0, min(255, int(x))) for x in rgb]
    except (TypeError, ValueError):
        return None
    return o if (o.get("tpl") or o.get("rgb")) else None


def _macro_alive(pid, port):
    """30/11e · 15/12r2: máy còn là ĐÚNG máy lúc bấm chạy không (cả đơn thuê cloud_phones lẫn Admin mở trực tiếp máy thật rd_<uuid>)?"""
    m_rd = re.fullmatch(r"rd[_:]([0-9a-fA-F-]{36})", str(pid or ""))
    if m_rd:
        try: d = (sb_get(f"/rest/v1/real_devices?id=eq.{m_rd.group(1)}&select=id,node,serial") or [None])[0]
        except Exception: return True
        return bool(d and d.get("node") == NODE_ID and isinstance(port, RealSerial) and str(d.get("serial") or "") == str(port))
    try: rows = sb_get(f"/rest/v1/cloud_phones?id=eq.{pid}&select=id,status,node,container,port,locked,locked_until,real_device")
    except Exception: return True
    p = (rows or [None])[0]
    if not p or p.get("status") != "active" or not on_node(p) or is_locked(p): return False
    if p.get("real_device"):                        # 05/12: máy THẬT — còn đúng điện thoại đó (số máy USB) gắn với máy chủ này
        return isinstance(port, RealSerial) and real_serial(p) == str(port)
    if isinstance(port, RealSerial): return False
    return bool(local_row(p)) and str(p.get("port")) == str(port)


def _macro_still(job):
    """Hỏi lại _macro_alive tối đa 30 giây / lần. Không còn đúng máy → dừng việc."""
    t = time.monotonic()
    if t - job.get("chk", 0.0) < 30: return True
    job["chk"] = t
    if job.get("pid") and not _macro_alive(job["pid"], job.get("port")):
        job["stop"] = True; log("macro dừng:", job.get("pid"), "— máy không còn chạy ở cổng", job.get("port"), "trên máy chủ này"); return False
    return True


def _macro_sleep(job, sec):
    end = time.monotonic() + max(0.0, sec)
    while True:
        if job["stop"] or not _macro_still(job): return False
        if time.monotonic() >= end: return True
        if job["paused"]:
            rem = end - time.monotonic()
            while job["paused"] and not job["stop"]:
                time.sleep(0.1)
                if not _macro_still(job): return False
            end = time.monotonic() + rem
        else:
            time.sleep(min(0.05, max(0.01, end - time.monotonic())))

def _macro_parse_raw(raw):
    """Giải mã raw screencap RGBA (hỗ trợ cả header 12 byte Android 9 và 16 byte Android 12/15)."""
    if not raw or len(raw) < 20: return None
    W = int.from_bytes(raw[0:4], "little")
    H = int.from_bytes(raw[4:8], "little")
    n = W * H * 4
    if not (8 <= W <= 4096 and 8 <= H <= 4096 and len(raw) >= n + 12): return None
    return W, H, memoryview(raw)[len(raw) - n:]

def _macro_sample_grid(buf, W, H, nx, ny, nw=0.07, nh=0.07, G=10):
    """Lấy mẫu lưới GxG RGB theo tỉ lệ % màn hình (không phụ thuộc pixel giữa Android 9 / 12 / 15)."""
    m = float(min(W, H))
    half_x = max(4.0, max(0.03, min(0.35, float(nw))) * m * 0.5)
    half_y = max(4.0, max(0.03, min(0.35, float(nh))) * m * 0.5)
    cx = max(half_x, min(W - 1 - half_x, max(0.0, min(1.0, float(nx))) * W))
    cy = max(half_y, min(H - 1 - half_y, max(0.0, min(1.0, float(ny))) * H))
    step_x = (2.0 * half_x) / max(1, G - 1)
    step_y = (2.0 * half_y) / max(1, G - 1)
    xs = [max(0, min(W - 1, int(round(cx - half_x + ix * step_x)))) for ix in range(G)]
    ys = [max(0, min(H - 1, int(round(cy - half_y + iy * step_y)))) for iy in range(G)]
    rgb = []
    sr = sg = sb = 0
    for y in ys:
        row = y * W * 4
        for x in xs:
            o = row + x * 4
            r_, g_, b_ = buf[o], buf[o + 1], buf[o + 2]
            rgb.extend((r_, g_, b_))
            sr += r_; sg += g_; sb += b_
    cnt = G * G
    return rgb, [sr // cnt, sg // cnt, sb // cnt]

def _macro_sim(a, b):
    if not a or not b or len(a) != len(b): return 0.0
    diff = sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))
    return max(0.0, min(100.0, (1.0 - diff / 255.0) * 100.0))

def _macro_find_tpl(buf, W, H, ref_rgb, nx, ny, nw=0.07, nh=0.07, G=10, zone="near"):
    """Tìm hình mẫu kiểu CloudBlueClick (2 tầng nhanh ~5–10ms, khớp xuyên Android 9/12/15)."""
    if not ref_rgb or len(ref_rgb) != G * G * 3:
        return 0.0, nx, ny
    if zone == "exact":
        cur, _ = _macro_sample_grid(buf, W, H, nx, ny, nw, nh, G)
        return _macro_sim(cur, ref_rgb), nx, ny
    c_idx = [1, 4, 6, 8] if G == 10 else [0, max(1, G // 3), max(2, (2 * G) // 3), G - 1]
    ref_c = []
    for iy in c_idx:
        for ix in c_idx:
            k = (iy * G + ix) * 3
            ref_c.extend((ref_rgb[k], ref_rgb[k + 1], ref_rgb[k + 2]))
    m = float(min(W, H))
    half_x = max(4.0, max(0.03, min(0.35, float(nw))) * m * 0.5)
    half_y = max(4.0, max(0.03, min(0.35, float(nh))) * m * 0.5)
    step_x = (2.0 * half_x) / max(1, G - 1)
    step_y = (2.0 * half_y) / max(1, G - 1)
    offs_x = [int(round(-half_x + ix * step_x)) for ix in c_idx]
    offs_y = [int(round(-half_y + iy * step_y)) for iy in c_idx]
    if zone == "full":
        x0, x1 = int(half_x) + 1, W - int(half_x) - 2
        y0, y1 = int(half_y) + 1, H - int(half_y) - 2
        stride = max(8, int(m * 0.025))
    else:
        rad_x, rad_y = int(W * 0.22), int(H * 0.22)
        cx0, cy0 = int(nx * W), int(ny * H)
        x0, x1 = max(int(half_x) + 1, cx0 - rad_x), min(W - int(half_x) - 2, cx0 + rad_x)
        y0, y1 = max(int(half_y) + 1, cy0 - rad_y), min(H - int(half_y) - 2, cy0 + rad_y)
        stride = max(6, int(m * 0.018))
    cands = []
    for cy in range(y0, y1 + 1, stride):
        y_rows = [(cy + dy) * W * 4 for dy in offs_y]
        for cx in range(x0, x1 + 1, stride):
            tot = 0
            k = 0
            for yr in y_rows:
                for dx in offs_x:
                    o = yr + (cx + dx) * 4
                    tot += abs(buf[o] - ref_c[k]) + abs(buf[o + 1] - ref_c[k + 1]) + abs(buf[o + 2] - ref_c[k + 2])
                    k += 3
            cands.append((tot, cx, cy))
    if not cands:
        cur, _ = _macro_sample_grid(buf, W, H, nx, ny, nw, nh, G)
        return _macro_sim(cur, ref_rgb), nx, ny
    cands.sort(key=lambda t: t[0])
    best_sim, best_x, best_y = -1.0, int(nx * W), int(ny * H)
    fine_step = max(2, stride // 3)
    seen = set()
    for _, bcx, bcy in cands[:4]:
        for dy in (-fine_step, 0, fine_step):
            for dx in (-fine_step, 0, fine_step):
                fx = max(int(half_x) + 1, min(W - int(half_x) - 2, bcx + dx))
                fy = max(int(half_y) + 1, min(H - int(half_y) - 2, bcy + dy))
                if (fx, fy) in seen: continue
                seen.add((fx, fy))
                cur, _ = _macro_sample_grid(buf, W, H, fx / float(W), fy / float(H), nw, nh, G)
                s = _macro_sim(cur, ref_rgb)
                if s > best_sim:
                    best_sim, best_x, best_y = s, fx, fy
    return best_sim, best_x / float(W), best_y / float(H)

def _macro_crop_png_b64(buf, W, H, nx, ny, nw=0.09, nh=0.07, tw=48, th=48):
    """Cắt ảnh nhỏ PNG 48x48 thuần Python (base64) để khách nhìn rõ nút vừa chọn trên Web/Android/PC."""
    try:
        m = float(min(W, H))
        half_x = max(6.0, max(0.03, min(0.45, float(nw))) * m * 0.5)
        half_y = max(6.0, max(0.03, min(0.45, float(nh))) * m * 0.5)
        cx = max(half_x, min(W - 1 - half_x, max(0.0, min(1.0, float(nx))) * W))
        cy = max(half_y, min(H - 1 - half_y, max(0.0, min(1.0, float(ny))) * H))
        x0, y0 = cx - half_x, cy - half_y
        sx, sy = (2.0 * half_x) / max(1, tw - 1), (2.0 * half_y) / max(1, th - 1)
        xs = [max(0, min(W - 1, int(round(x0 + i * sx)))) for i in range(tw)]
        ys = [max(0, min(H - 1, int(round(y0 + j * sy)))) for j in range(th)]
        raw_rows = bytearray()
        for y in ys:
            raw_rows.append(0)
            row = y * W * 4
            for x in xs:
                o = row + x * 4
                raw_rows.extend((buf[o], buf[o + 1], buf[o + 2]))
        def _ch(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        png = (b"\x89PNG\r\n\x1a\n"
               + _ch(b"IHDR", struct.pack(">IIBBBBB", tw, th, 8, 2, 0, 0, 0))
               + _ch(b"IDAT", zlib.compress(bytes(raw_rows), 6))
               + _ch(b"IEND", b""))
        return base64.b64encode(png).decode("ascii")
    except Exception:
        return ""

def _macro_patch_from_raw(raw, nx, ny):
    """Tách mẫu vùng ảnh 7x7 RGB tại toạ độ chuẩn hoá (nx, ny) từ raw screencap RGBA (tương thích v5)."""
    parsed = _macro_parse_raw(raw)
    if not parsed: return None
    W, H, buf = parsed
    cx = max(3, min(W - 4, int(round(max(0.0, min(1.0, nx)) * W))))
    cy = max(3, min(H - 4, int(round(max(0.0, min(1.0, ny)) * H))))
    rgb = []
    sr = sg = sb = 0
    for dy in range(-3, 4):
        row = (cy + dy) * W * 4
        for dx in range(-3, 4):
            o = row + (cx + dx) * 4
            r_, g_, b_ = buf[o], buf[o + 1], buf[o + 2]
            rgb.extend((r_, g_, b_))
            sr += r_; sg += g_; sb += b_
    return W, H, rgb, [sr // 49, sg // 49, sb // 49]

def _macro_patch_diff(a, b):
    if not a or not b or len(a) != len(b): return 999.0
    return sum(abs(x - y) for x, y in zip(a, b)) / float(len(a))

def _macro_grab_raw(port):
    r = adb(port, ["exec-out", "screencap"], 15)
    raw = (r.stdout or b"") if not r.returncode else b""
    if raw and _macro_parse_raw(raw):
        return raw
    if isinstance(port, RealSerial):
        try:
            import io
            from PIL import Image
            r2 = adb(port, ["exec-out", "screencap", "-p"], 18)
            png = (r2.stdout or b"") if not r2.returncode else b""
            if png.startswith(b"\x89PNG"):
                im = Image.open(io.BytesIO(png)).convert("RGBA")
                w, h = im.size
                return struct.pack("<IIII", w, h, 1, 0) + im.tobytes()
        except Exception:
            pass
    return raw

def _macro_watch_worker(pid, port, job, rules, macros_map, cfg=None):
    cfg = cfg if isinstance(cfg, dict) else {}
    mode = str(cfg.get("mode") or "forever")
    cnt_max = int(_num(cfg.get("count") or 100, 1, 10 ** 7, 100))
    mins_max = int(_num(cfg.get("mins") or 60, 1, 60 * 24 * 60, 60))
    interval = _num(cfg.get("interval") or 1.0, MACRO_WATCH_S, 60.0, max(1.0, MACRO_WATCH_S))     # 03/12a: không chụp màn dày hơn mức sàn của máy chủ
    miss_act = str(cfg.get("miss_act") or "wait")[:80]
    start_wall = time.monotonic()
    cool = {}
    last_wake = 0.0
    try:
        while not job["stop"]:
            if job["paused"]:
                time.sleep(0.25)
                if not _macro_still(job): return
                continue
            now_w = time.monotonic()
            if isinstance(port, RealSerial) and (now_w - last_wake >= 45.0):
                _macro_wake_real(port)
                last_wake = now_w
            raw = _macro_grab_raw(port)
            parsed = _macro_parse_raw(raw) if raw else None
            if not parsed:
                if not _macro_sleep(job, 1.5): return
                continue
            W, H, buf = parsed
            now = time.monotonic()
            matched_any = False
            for r in rules:
                if job["stop"] or job["paused"]: break
                if r.get("on") is False: continue
                rid = str(r.get("id") or "")
                if now < cool.get(rid, 0.0): continue
                nx, ny = float(r.get("nx") or 0.5), float(r.get("ny") or 0.5)
                cond = str(r.get("cond") or "match")
                hit = False
                fnx, fny = nx, ny
                tpl = r.get("tpl")
                if isinstance(tpl, list) and len(tpl) >= 48:
                    G = int(r.get("g") or round((len(tpl) / 3.0) ** 0.5))
                    nw = float(r.get("nw") or 0.07)
                    nh = float(r.get("nh") or 0.07)
                    zone = str(r.get("zone") or "near")
                    min_sim = max(50.0, min(99.0, float(r.get("sim") or 82.0)))
                    sim, fnx, fny = _macro_find_tpl(buf, W, H, tpl, nx, ny, nw, nh, G, zone)
                    if cond in ("absent", "change"):
                        hit = (sim < min_sim)
                    else:
                        hit = (sim >= min_sim)
                else:
                    res = _macro_patch_from_raw(raw, nx, ny)
                    if not res: continue
                    _, _, cur_rgb, _ = res
                    ref_rgb = r.get("rgb") or []
                    tol = max(8.0, min(90.0, float(r.get("tol") or 28)))
                    diff = _macro_patch_diff(cur_rgb, ref_rgb)
                    hit = (diff > tol) if cond in ("change", "absent") else (diff <= tol)
                if hit:
                    matched_any = True
                    cool_s = max(0.5, min(300.0, float(r.get("cool") or 2.5)))
                    cool[rid] = now + cool_s
                    job["loop"] += 1
                    act = str(r.get("act") or "click_found")
                    if act in ("click_found", "click", "click_xy"):
                        if act == "click_found":
                            tx, ty = fnx, fny
                        elif act == "click_xy":
                            tx = float(r.get("tx") if r.get("tx") is not None else nx)
                            ty = float(r.get("ty") if r.get("ty") is not None else ny)
                        else:
                            tx, ty = nx, ny
                        px = max(0, min(W - 1, int(round(tx * W))))
                        py = max(0, min(H - 1, int(round(ty * H))))
                        _macro_input(port, f"input tap {px} {py}", 8)
                    elif act.startswith("macro:"):
                        steps = macros_map.get(act[6:]) or []
                        if steps:
                            w, h = W, H
                            prev_t = 0
                            for t0, kind, x0, y0, x1, y1, dur in steps:
                                if not _macro_sleep(job, max(0.0, (t0 - prev_t) / 1000.0)): return
                                prev_t = t0
                                px0, py0 = max(0, min(w - 1, int(round(x0 * w)))), max(0, min(h - 1, int(round(y0 * h))))
                                if kind == "tap": _macro_input(port, f"input tap {px0} {py0}", 8)
                                else:
                                    px1, py1 = max(0, min(w - 1, int(round(x1 * w)))), max(0, min(h - 1, int(round(y1 * h))))
                                    _macro_input(port, f"input swipe {px0} {py0} {px1} {py1} {max(50, dur)}", 12)
                    break
            if not matched_any and miss_act.startswith("macro:") and now >= cool.get("__miss__", 0.0):
                steps = macros_map.get(miss_act[6:]) or []
                if steps:
                    cool["__miss__"] = now + interval
                    job["loop"] += 1
                    w, h = W, H
                    prev_t = 0
                    for t0, kind, x0, y0, x1, y1, dur in steps:
                        if not _macro_sleep(job, max(0.0, (t0 - prev_t) / 1000.0)): return
                        prev_t = t0
                        px0, py0 = max(0, min(w - 1, int(round(x0 * w)))), max(0, min(h - 1, int(round(y0 * h))))
                        if kind == "tap": _macro_input(port, f"input tap {px0} {py0}", 8)
                        else:
                            px1, py1 = max(0, min(w - 1, int(round(x1 * w)))), max(0, min(h - 1, int(round(y1 * h))))
                            _macro_input(port, f"input swipe {px0} {py0} {px1} {py1} {max(50, dur)}", 12)
            if (mode == "count" and job["loop"] >= cnt_max) or (mode == "time" and (time.monotonic() - start_wall) >= mins_max * 60.0):
                break
            if not _macro_sleep(job, interval): return
    except Exception as e:
        log("macro watch err:", pid, e)
    finally:
        with _MACRO_LOCK:
            if _MACRO_JOBS.get(pid) is job:
                _MACRO_JOBS.pop(pid, None)
        _macro_clear_busy_real(port)

def _macro_map_axis(n, s_len, d_len, s_ref, d_ref):
    """Ánh xạ tọa độ chuẩn hoá khi tỉ lệ màn hình khác nhau (vd Android 12 16:9 ↔ Android 15 20:9)."""
    scale = float(d_ref) / max(1.0, float(s_ref))
    px_src = float(n) * float(s_len)
    if n <= 0.22:
        px = px_src * scale
    elif n >= 0.78:
        px = float(d_len) - (float(s_len) - px_src) * scale
    else:
        px = float(d_len) * 0.5 + (px_src - float(s_len) * 0.5) * scale
    return max(0, min(int(d_len) - 1, int(round(px))))

def _macro_map_xy(nx, ny, sw, sh, dw, dh):
    """Chuyển toạ độ (nx, ny) từ màn gốc (sw×sh) sang màn đích (dw×dh) khớp xuyên Android 9/10/12/15."""
    nx = max(0.0, min(1.0, float(nx)))
    ny = max(0.0, min(1.0, float(ny)))
    if not sw or not sh or sw < 100 or sh < 100:
        return max(0, min(dw - 1, int(round(nx * dw)))), max(0, min(dh - 1, int(round(ny * dh))))
    # Chỉ áp dụng bù tỉ lệ khi cùng hướng màn hình (cùng ngang hoặc cùng dọc) nhưng khác tỉ lệ khung hình (>4%)
    same_orient = (sw >= sh) == (dw >= dh)
    sar, dar = float(sw) / float(sh), float(dw) / float(dh)
    if (not same_orient) or abs(sar - dar) < 0.04:
        return max(0, min(dw - 1, int(round(nx * dw)))), max(0, min(dh - 1, int(round(ny * dh))))
    if dar > sar:
        # Màn đích rộng hơn (vd 20:9 ngang so với 16:9 ngang): chiều cao giữ tỉ lệ chuẩn, chiều ngang neo mép/giữa
        px = _macro_map_axis(nx, sw, dw, sh, dh)
        py = max(0, min(dh - 1, int(round(ny * dh))))
    else:
        # Màn đích cao hơn (vd 20:9 dọc so với 16:9 dọc): chiều ngang giữ tỉ lệ chuẩn, chiều cao neo mép/giữa
        px = max(0, min(dw - 1, int(round(nx * dw))))
        py = _macro_map_axis(ny, sh, dh, sw, dw)
    return px, py

def _macro_worker(pid, port, job, steps, cfg):
    mode = str(cfg.get("mode") or "count")
    cnt_max = int(_num(cfg.get("count") or 1, 1, 10 ** 7, 1))
    mins_max = int(_num(cfg.get("mins") or 30, 1, 60 * 24 * 60, 30))
    gap = _num(cfg.get("gap") if cfg.get("gap") is not None else 1.0, 0.1, 3600.0, 1.0)
    spd = _num(cfg.get("speed") or 1.0, 0.25, 5.0, 1.0)
    start_wall = time.monotonic()
    last_wake = 0.0
    last_wh_t = 0.0
    w, h = (1080, 2220) if isinstance(port, RealSerial) else (720, 1280)
    try:
        while not job["stop"]:
            now_m = time.monotonic()
            if isinstance(port, RealSerial) and (now_m - last_wake >= 45.0):
                _macro_wake_real(port)
                last_wake = now_m
            if (now_m - last_wh_t >= 4.0) or last_wh_t == 0.0:
                w, h = _macro_screen_wh(port)
                last_wh_t = now_m
            sw, sh = int(_num(cfg.get("src_w") or 0, 0, 8192, 0)), int(_num(cfg.get("src_h") or 0, 0, 8192, 0))
            prev_t = 0
            for t0, kind, x0, y0, x1, y1, dur in steps:
                wait = max(0.0, (t0 - prev_t) / 1000.0 / spd)
                prev_t = t0
                if not _macro_sleep(job, wait): return
                px0, py0 = _macro_map_xy(x0, y0, sw, sh, w, h)
                if kind == "tap":
                    _macro_input(port, f"input tap {px0} {py0}", 8)
                else:
                    px1, py1 = _macro_map_xy(x1, y1, sw, sh, w, h)
                    d_ms = max(50, int(round(dur / spd)))
                    _macro_input(port, f"input swipe {px0} {py0} {px1} {py1} {d_ms}", 12)
            done_cnt = (mode == "count" and job["loop"] >= cnt_max)
            done_time = (mode == "time" and (time.monotonic() - start_wall) >= mins_max * 60.0)
            if done_cnt or done_time:
                break
            job["loop"] += 1
            if not _macro_sleep(job, gap): return
    except Exception as e:
        log("macro worker err:", pid, e)
    finally:
        with _MACRO_LOCK:
            if _MACRO_JOBS.get(pid) is job:
                _MACRO_JOBS.pop(pid, None)
        _macro_clear_busy_real(port)

def adb(port, args, timeout=60):
    real = isinstance(port, RealSerial)              # 28/11e: 📱 máy thật cắm USB / 14/12d+15/12r2: Box P30 LAN → số máy (tự ánh xạ IP:5555)
    serial = _real_adb_target(port) if real else f"127.0.0.1:{int(port)}"
    cmd = ["docker", "exec", WSNAME, "adb", "-s", serial] + args
    r = subprocess.run(cmd, capture_output=True, timeout=timeout)
    err = (r.stderr or b"").decode(errors="ignore").lower()
    if r.returncode != 0 and any(k in err for k in ("not found", "offline", "closed", "protocol fault")):
        serial2 = _real_adb_target(port) if real else serial
        if (not real) or (":" in serial2):
            subprocess.run(["docker", "exec", WSNAME, "adb", "connect", serial2], capture_output=True, timeout=15)
            cmd2 = ["docker", "exec", WSNAME, "adb", "-s", serial2] + args
            r = subprocess.run(cmd2, capture_output=True, timeout=timeout)
    return r


def shell(port, cmd, timeout=60):
    return adb(port, ["shell", cmd], timeout)


# Đầu lệnh shell: Android 10+ → biến $W = "--windowingMode 1 --display 0" (mở app TOÀN MÀN, không thành cửa sổ nổi, và luôn ở MÀN CHÍNH:
# Android 14/15 mỗi luồng hình scrcpy là 1 màn ảo — mở bằng lệnh có thể rơi lên màn ảo, khách không thấy); Android cũ → $W rỗng
FULLSCREEN_SH = "W=; [ \"$(getprop ro.build.version.sdk)\" -ge 29 ] 2>/dev/null && W='--windowingMode 1 --display 0'; "
# Mở link / trang Play: chỉ thêm "--display 0" (Android 10+), không ép toàn màn
MAIN_SH = "D=; [ \"$(getprop ro.build.version.sdk)\" -ge 29 ] 2>/dev/null && D='--display 0'; "
# Mở app y như bấm biểu tượng trên màn hình chính (MAIN + LAUNCHER + NEW_TASK|RESET_TASK_IF_NEEDED): app đang chạy → chỉ đưa lên trước,
# KHÔNG mở thêm 1 màn khởi động nữa (am start -n trơn sẽ chồng thêm màn mở đầu lên app đang chạy)
AS_ICON = "-a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000"


def out(r):
    return ((r.stdout or b"") + (r.stderr or b"")).decode(errors="ignore").strip()


# 10/12f · chữ am / pm / cmd trả về khi lỗi thường là CẢ ĐOẠN stack trace Java ("\tat …onTransact(ActivityManagerService.java:2534) …
# android.os.Binder.execTransactInternal…") — trước đây cpapi cắt đuôi 160 ký tự đưa thẳng cho khách → khách chỉ thấy stack vô nghĩa.
# am_err rút đúng 1 DÒNG LÝ DO (VD "SecurityException: Permission Denial: starting Intent …" / "Error: Activity class {…} does not exist.")
_AM_SKIP = re.compile(r"^(?:\s+at\s|at\s+[\w$.]+\(|Exception occurred while executing|Starting: Intent|Warning: Activity not started|Status: |Activity: |\.\.\.\s*\d+\s+more)")
_AM_EXC = re.compile(r"^(?:Caused by:\s*)?(?:[a-z_][\w$]*\.)*([A-Z][\w$]*(?:Exception|Error))(?::\s*(.*))?$")
_AM_ERRTYPE = re.compile(r"^Error type \d+$")
_AM_BAD = ("\tat ", "Binder.java", "onTransact(")


def am_err(o, n=140):
    """Dòng lý do đầu tiên trong chữ am/pm/cmd trả về (bỏ dòng stack "at …", bỏ tiền tố gói java.lang. / android.os. …), ≤ n ký tự; không có → ""."""
    hit = errtype = ""
    for raw in str(o or "").replace("\r", "").split("\n"):
        if not raw.strip() or _AM_SKIP.match(raw): continue
        s = raw.strip()
        if _AM_ERRTYPE.match(s):                       # "Error type 3" — chỉ dùng khi không có dòng "Error: …" rõ hơn ngay sau
            errtype = errtype or s; continue
        if s.startswith("Error:") or s.startswith("Error "):
            hit = s; break
        m = _AM_EXC.match(s)
        if m:
            hit = m.group(1) + (": " + m.group(2).strip() if m.group(2) and m.group(2).strip() else ""); break
    hit = re.sub(r"\s+", " ", hit or errtype).strip()
    if any(b in hit for b in _AM_BAD): return ""     # không bao giờ để lọt stack ra cho khách
    return hit[:n].rstrip()


def am_short(o, n=140):
    """am_err, không có thì dòng cuối (không phải dòng stack) — để ghép vào câu báo lỗi cho khách."""
    r = am_err(o, n)
    if r: return r
    ls = [l.strip() for l in str(o or "").replace("\r", "").split("\n") if l.strip() and not _AM_SKIP.match(l)]
    ls = [l for l in ls if not any(b in l for b in _AM_BAD)]
    return ls[-1][:n] if ls else ""


def am_err_vi(reason):
    """Câu tiếng Việt ngắn cho khách từ dòng lý do am_err (đã ≤140, không stack); luôn kèm "(lý do)" nếu có."""
    r = str(reason or "")
    lo = r.lower()
    if any(k in lo for k in ("is not running", "stopped", "locked", "not unlocked")):
        vi = "bản clone chưa chạy xong — chờ 10 giây rồi bấm Mở lại"
    elif "permission denial" in lo:
        vi = "Android chặn mở bản clone"
    elif any(k in lo for k in ("does not exist", "unable to resolve", "no activity")):
        vi = "app trong bản clone chưa sẵn sàng — bấm Clone lại"
    else:
        vi = "Android báo lỗi"
    return vi + (f" ({r})" if r else "")


# 10/12h · khách Android 12 (MuMu): ngay sau `am start-user <hồ sơ clone>`, `pm list packages -3` / `pm list users` qua adb trả RỖNG
# hoặc chữ lỗi thoáng qua ("error: closed" / "device offline" / pm đang bận) → trước đây cpapi coi là "chưa có app nào" / "chưa clone".
# Giờ: rỗng thì đọc lại; vẫn rỗng mà có chữ lạ → 503 PM_BUSY (client hiện câu này, khách mở lại sau vài giây).
PM_BUSY = "Máy đang bận (vừa tạo bản clone hoặc đang khởi động) — đợi vài giây rồi mở lại."


def pm_pkgs3(port, user=None, tries=3):
    """(danh sách gói bên thứ 3, đầu ra thô lần đọc cuối). Không có dòng `package:` → đợi 2 s đọc lại, tối đa `tries` lần."""
    cmd = "pm list packages -3" + (f" --user {int(user)}" if user is not None else "")
    raw = ""
    for k in range(max(1, tries)):
        if k: time.sleep(2)
        raw = out(shell(port, cmd, 30))
        pk = [l.split(":", 1)[1].strip() for l in raw.splitlines() if l.startswith("package:")]
        if pk: return pk, raw
    return [], raw


def pm_clone_users(port, tries=3):
    """[[tên hồ sơ CloneTab…, id], …] từ `pm list users`; đầu ra không có "Users:" (adb/pm đang bận) → đọc lại sau 2 s; vẫn không → None."""
    for k in range(max(1, tries)):
        if k: time.sleep(2)
        o = out(shell(port, "pm list users", 20))
        if "Users:" in o:
            return [[nm, u] for u, nm in re.findall(r"UserInfo\{(\d+):(CloneTab\d*):", o)]
    return None


REAL_APPS_HIDE = {"com.tqz.appinf", "vn.cloudblue.xoay", "com.samsung.android.multistar", "com.sec.android.app.kidshome", "com.sec.android.easyMover"}


def apps_get(port):
    """GET /apps → (mã, json). Rỗng sạch → {"apps": []}; rỗng mà có chữ (lỗi adb / Exception / Failure …) → 503 PM_BUSY."""
    pk, raw = pm_pkgs3(port)
    if not pk and raw.strip():
        log("apps: pm bận", port, raw[-300:].replace("\n", " | "))
        return 503, {"error": PM_BUSY}
    off = set(l.split(":", 1)[1].strip() for l in out(shell(port, "pm list packages -3 -d", 30)).splitlines() if l.startswith("package:"))
    hide = off | getattr(realtools, "_ROOT_LIST_HIDE", set()) | getattr(realtools, "_ROOTALL_SKIP", set())      # 20/12r1: app đã ẩn + công cụ shop → không bày cho khách
    if isinstance(port, RealSerial): hide |= REAL_APPS_HIDE                    # 29/12r1 · #129: đồ nghề của Box + app phụ của Samsung
    return 200, {"apps": sorted(k for k in pk if k != BR_PKG and k not in hide)}


def clone_counts(port):
    """GET /clone → (mã, json) {profile, cloned, counts} (chưa có max). Không đọc được `pm list users` → 503 PM_BUSY."""
    rows = pm_clone_users(port)
    if rows is None:
        log("clone: pm list users bận", port)
        return 503, {"error": PM_BUSY}
    cnt, busy = {}, False
    for nm, u in rows:
        pk, raw = pm_pkgs3(port, u, tries=2)
        if not pk and raw.strip(): busy = True
        for k in pk:
            if k != BR_PKG: cnt[k] = cnt.get(k, 0) + 1
    if busy and not cnt:                           # có hồ sơ mà đọc không ra gì → đừng báo "chưa clone"
        log("clone: pm list packages bận", port)
        return 503, {"error": PM_BUSY}
    return 200, {"profile": rows[0][1] if rows else None, "cloned": sorted(cnt), "counts": cnt}


def clone_wait_ready(port, tries=10):
    """Job clone xong → chờ Android đọc lại được danh sách app (user 0) + danh sách hồ sơ, tối đa `tries` lần × 1 s. True = sẵn sàng."""
    for k in range(max(1, tries)):
        if k: time.sleep(1)
        o = out(shell(port, "pm list packages -3 2>&1; pm list users 2>&1", 30))
        if any(l.startswith("package:") for l in o.splitlines()) and "Users:" in o: return True
    return False


# 10/12j · khách MuMu A12 4GB: game 3D chạy ở người dùng chính + bấm ▶ Mở bản clone → Android hết RAM, tự giết tiến trình (cả bộ phát hình)
#   → "app ngắt kết nối", bật lại hình 2 lần đều hỏng. Chuỗi lệnh mở clone vẫn đúng (MuMu A15: app clone đứng trên cùng, có hình).
#   Giờ: máy ảo < 5.5 GB mà bản chính đang chạy và RAM trống < 1500 MB → hỏi khách tắt bản chính (409 need_close) thay vì mở cho văng.
CLONE_LOW_GB = 5.5               # dưới mức này = máy chỉ đủ chạy 1 bản game mỗi lúc
CLONE_MIN_FREE_MB = 1500         # RAM trống tối thiểu để mở thêm bản clone khi bản chính đang chạy


def clone_mem_plan(meminfo_text, main_running):
    """Hàm thuần: nội dung /proc/meminfo + bản chính có đang chạy không → (cần tắt bản chính?, MB trống, GB tổng).
       Không đọc được MemTotal → (False, 0, 0.0) (không chặn)."""
    kv = {k: int(v) for k, v in re.findall(r"^(MemTotal|MemAvailable|MemFree|Cached):\s*(\d+)\s*kB", str(meminfo_text or ""), re.M)}
    tot = kv.get("MemTotal", 0)
    if tot <= 0: return False, 0, 0.0
    av = kv.get("MemAvailable", kv.get("MemFree", 0) + kv.get("Cached", 0))
    avail_mb, total_gb = av // 1024, round(tot / 1048576.0, 2)
    return bool(total_gb < CLONE_LOW_GB and main_running and avail_mb < CLONE_MIN_FREE_MB), avail_mb, total_gb


def top_is(text, u, pkg):
    """Hàm thuần: dòng dumpsys activity (topResumedActivity / mResumedActivity …) có app `pkg` của người dùng `u` đứng trên cùng không."""
    return bool(re.search(r"(?<![\w])u" + re.escape(str(u)) + r" " + re.escape(str(pkg)) + r"/", str(text or "")))


TOP_SH = "dumpsys activity activities 2>/dev/null | grep -m3 -E 'topResumedActivity|mResumedActivity|ResumedActivity'"


CLONE_GB_EACH = 2.5             # 10/12p · mỗi bản game chạy song song cần ~2.5GB (Android + bản chính ~3GB)


def clone_safe(ram):
    """10/12p · số bản clone chạy CÙNG LÚC với bản chính mà máy {ram}GB còn chịu nổi (0 = chỉ đủ 1 bản game mỗi lúc)."""
    try: ram = float(ram or 0)
    except (TypeError, ValueError): return 0
    return max(0, int((ram - 3) // CLONE_GB_EACH)) if ram > 0 else 0


def clone_warn(ram, n):
    """10/12p · câu báo trước khi có/định tạo n bản clone vượt sức RAM ('' = an toàn / không rõ RAM)."""
    try: ram = float(ram or 0)
    except (TypeError, ValueError): return ""
    sf = clone_safe(ram)
    if ram <= 0 or n <= sf: return ""
    return (f" ⚠ Máy {ram:g}GB chỉ chạy mượt ~{sf + 1} bản game cùng lúc (bản chính + {sf} bản clone). "
            f"Mở chạy cùng lúc nhiều hơn → máy có thể đứng, văng game hoặc tự khởi động lại (Nâng cấp RAM để chạy nhiều bản).")


# ---------------- 29/12r1 · #129 · CLONE TRÊN MÁY THẬT (realclone.py) ----------------
# Bo Samsung đã mở khoá: Knox chặn khởi động hồ sơ « Công việc » thường → bản clone tạo được mà bấm mãi « đang khởi động ».
_rcl = {"cap": {}, "lk": threading.Lock(), "per": {}}
REAL_CLONE_BUSY = "Máy đang tạo / sửa bản clone — đợi khoảng 1 phút rồi bấm lại."


def real_clone_cap(port):
    """Số bản clone tối đa của máy thật này theo realclone (0 = không thuộc loại đó → đi đường cũ). Nhớ 10 phút."""
    if realclone is None or not isinstance(port, RealSerial): return 0
    sr = str(port); t, v = _rcl["cap"].get(sr, (0, 0))
    if v and time.time() - t < 600: return v
    try: v = realclone.cap(out(shell(port, realclone.CAP_SH, 20)))
    except Exception: v = 0
    if v: _rcl["cap"][sr] = (time.time(), v)
    return v


def real_clone_do(port, do, n=1, pkg="", wait=0):
    """1 việc clone trên máy thật; mỗi máy 1 việc một lúc. None = đang bận việc clone khác."""
    with _rcl["lk"]: lk = _rcl["per"].setdefault(str(port), threading.Lock())
    if not lk.acquire(timeout=max(0, wait)) if wait else not lk.acquire(False): return None
    try:
        r = realclone.run(lambda c, t: (0, out(shell(port, c, t))), do, n, pkg)
        if do != "list": log("clone máy thật", do, n, pkg, port, json.dumps(r, ensure_ascii=False)[:600])
        return None if r["busy"] else r
    finally: lk.release()


def real_clone_wake(port, wait=0, rong=False):
    """Có hồ sơ clone chưa chạy (hoặc rỗng khi rong=True) → chữa (bỏ hồ sơ rỗng chắc chắn; kiểu cũ chưa có dữ liệu thì làm lại, có dữ liệu thì giữ + bật). True = đã chạy lượt chữa."""
    if not real_clone_cap(port): return False
    ish = getattr(realclone, "IDLE2_SH", realclone.IDLE_SH) if rong else realclone.IDLE_SH
    t = out(shell(port, ish, 20))
    emp = getattr(realclone, "empties", None)
    if not (realclone.need_fix(t) or (rong and callable(emp) and emp(t))): return False
    return real_clone_do(port, "fix", wait=wait) is not None


def real_clone_sweep(port):
    """02/01r2 · #167: sau khi gỡ app trên máy thật → bỏ các hồ sơ CloneTab rỗng chắc chắn. Không bao giờ ném lỗi."""
    try:
        if not real_clone_cap(port): return False
        ish = getattr(realclone, "IDLE2_SH", None)
        emp = getattr(realclone, "empties", None)
        if not ish or not callable(emp): return False
        if not emp(out(shell(port, ish, 20))): return False
        return real_clone_do(port, "clean", wait=60) is not None
    except Exception as e:
        log("clone dọn rỗng lỗi", port, e)
        return False


def clone_cap(port):
    """10/12p · số bản clone tối đa Android trong máy cho tạo: Android 12 (sdk 31–32) chỉ 1 hồ sơ managed + 1 hồ sơ CLONE = 2
    (trừ máy có gói chỉnh BlueRobloxMultiClone), Android 11 trở xuống 1, còn lại CLONE_MAX."""
    rc = real_clone_cap(port)
    if rc: return rc                                       # 29/12r1 · #129: máy thật Samsung Android 9 / 10 đã root → 3 bản
    o = out(shell(port, "getprop ro.build.version.sdk; [ -f /system/overlay/BlueRobloxMultiClone.apk ] && echo MC", 15)).split()
    if "MC" in o: return CLONE_MAX
    try: sdk = int(o[0]) if o else 0
    except ValueError: sdk = 0
    if sdk <= 0: return CLONE_MAX
    if sdk < 31: return 1
    return 2 if sdk < 33 else CLONE_MAX


def clone_gk(cont):
    """10/12o · trước khi bật hồ sơ clone: phonectl gkfix (MuMu Android 12 thiếu gatekeeper → bật hồ sơ là system_server sập, máy tự
       khởi động lại). Máy khác phonectl bỏ qua ngay. Không bao giờ ném lỗi."""
    if not cont or str(cont).startswith("cloudgpu"): return
    try: subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "gkfix", str(cont)], capture_output=True, timeout=90)
    except Exception as e: log("clone gkfix lỗi", cont, e)


def clone_top_wait(port, u, pkg, tries=6):
    """Đọc app đứng trên cùng tối đa `tries` lần × ~1 s → True khi thấy bản clone (u{u} {pkg}/)."""
    for k in range(max(1, tries)):
        if k: time.sleep(1)
        if top_is(out(shell(port, TOP_SH, 20)), u, pkg): return True
    return False


def clone_app_name(pkg):
    """Tên gọi ngắn của app cho câu báo (Roblox / app trong kho / phần cuối tên gói)."""
    pkg = str(pkg or "")
    if pkg.startswith("com.roblox.client"): return "Roblox"
    for a in globals().get("KHO_APPS") or ():
        if a.get("pkg") == pkg: return a.get("name") or pkg
    parts = [x for x in pkg.split(".") if x and x.lower() not in ("com", "vn", "net", "org", "app", "android", "client", "mobile", "game", "games", "global", "gp")]
    return parts[-1].capitalize() if parts else pkg


def home2_on(text):
    """Hàm thuần: chữ đọc từ máy (.cb_home_v / .cb_home / dumpsys versionName của CloudBlue Home) → máy đang dùng CloudBlue Home 2.x."""
    for l in str(text or "").splitlines():
        l = l.strip()
        if l.startswith("2.") or re.search(r"versionName=2\.", l): return True
    return False


# ---------------- 23/11f · QUẢN LÝ MÁY CHỦ TỪ WEB (admin): bản đang chạy · cập nhật · các nút của bảng CloudBlue ----------------
# Web admin (thẻ máy chủ → 🛠 Quản lý) gọi /cpapi/admin/node của ĐÚNG máy chủ đó:
#   GET  → bản đang chạy (sổ logs/cap-nhat.json do sua-tat-ca.py ghi), đang cập nhật không, mấy chục dòng cuối của lượt cập nhật gần nhất
#   POST {do: "update"} → tải sua-tat-ca.py mới nhất từ GitHub rồi chạy `--tu-dong` TÁCH RỜI (nó sẽ tắt + bật lại chính cpapi) — y như lệnh A
#   POST {do: <việc>}   → chỉ các việc ghi sẵn trong NODE_ACTS (không nhận lệnh tự gõ); việc mất dữ liệu / tắt máy phải gõ đúng mã máy chủ.
# Các nút cần khoá bí mật (Supabase, Cloudflare, mật khẩu Windows) KHÔNG có ở đây — chỉ làm tại bảng CloudBlue trên máy chủ.
CPAPI_VER = "10/12j"
# 02/01r2: #167 tự bỏ hồ sơ CloneTab rỗng sau khi gỡ app / lúc mở Clone tab + nút Xoá hết bản clone (remove_all / rmall)
# 10/12j: Clone tab máy ít RAM — mở bản clone khi bản chính đang chạy mà RAM trống < 1500 MB → hỏi tắt bản chính (409 need_close); chờ bản clone đứng trên cùng
# 10/12h: Clone tab vừa clone xong — pm đọc lại khi Android bận (không còn "Chưa có app nào")
# 10/12f: mở bản clone thử nhiều kiểu + lỗi gọn 1 dòng (khách Android 12 thấy stack trace)
CPAPI_CAPS = ("turn", "rtclog", "relaycheck")   # 10/12ac: khai báo khả năng của cpapi để web biết an toàn trước khi gọi (cài TURN / đọc log UDP) · 11/12j: dò trạm nhà
NODE_STATE_F = os.path.join(HOME, "logs", "cap-nhat.json")
NODE_LOG_F = os.path.join(HOME, "logs", "cap-nhat.log")
SUA_FILE = os.path.join(HOME, "sua-may-that.py")
_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")

def repo_raw(cfg=None):
    """05/12 · nguồn tải theo nhánh (REPO_RAW trong cloudphone.conf); sai hoặc trống → main."""
    v = (cfg.get("REPO_RAW") if isinstance(cfg, dict) else cfg) or ""
    v = str(v).strip().rstrip("/")
    return v if _REPO_RAW_RX.fullmatch(v) else _REPO_RAW_MAIN

def raw_candidates(base, path):
    """05/12 · danh sách URL raw [nhánh, main] (bỏ trùng khi base là main)."""
    b = repo_raw(base)
    p = str(path or "").lstrip("/")
    urls = [f"{b}/{p}"]
    m = f"{_REPO_RAW_MAIN}/{p}"
    if m not in urls:
        urls.append(m)
    return urls

def _sua_urls(cfg=None):
    base = repo_raw(CFG if cfg is None else cfg)
    res = []
    for ru in raw_candidates(base, "realphone/sua-may-that.py"):
        m = _REPO_RAW_RX.match(ru.rsplit("/realphone/", 1)[0])
        br = m.group(1) if m else "main"
        res.append((f"https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/realphone/sua-may-that.py?ref={br}", {"Accept": "application/vnd.github.raw"}))
        res.append((ru, {}))
    return tuple(res)

SUA_URLS = (("https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/realphone/sua-may-that.py?ref=main", {"Accept": "application/vnd.github.raw"}),
            ("https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/realphone/sua-may-that.py", {}))
_NODEJOB = {"t": 0, "do": ""}  # việc quản lý máy chủ đang chạy (1 việc / lúc)
# việc: (tên hiện cho admin, lệnh — chạy bằng python của máy chủ trong thư mục CloudBlue, số giây tối đa, phải gõ mã máy chủ?)
NODE_ACTS = {
    "list": ("Danh sách máy", ["phonectl.py", "list"], 180, False),
    "diag": ("Chẩn đoán máy kẹt khởi động (chỉ đọc · 04/12c)", ["phonectl.py", "diag"], 900, False),   # 04/12c: màn đen Android 15, khởi động lại vẫn không lên
    "mumulock": ("Xem khoá MuMu + lệnh MuMu treo (chỉ đọc · 10/12t)", ["phonectl.py", "mumulock"], 120, False),
    "mumufix": ("Gỡ MuMu treo: tắt lệnh treo, gỡ khoá, mở lại MuMuNxMain — máy khách KHÔNG tắt (10/12t)", ["phonectl.py", "mumulock", "--fix"], 300, False),
    "wallpaper": ("Đặt ảnh nền CloudBlue cho các máy đang chạy (máy chưa có)", ["phonectl.py", "wallpaper", "--all"], 1800, False),
    "hide": ("Cho cửa sổ giả lập chạy ngầm", ["phonectl.py", "hide"], 300, False),
    "test": ("Tạo máy thử test1 (4GB RAM · 4 nhân)", ["phonectl.py", "create", "test1", "--ram", "4", "--cpu", "4"], 1800, False),
    "remake-list": ("Máy khách cần làm mới", ["run.py", "remake.py", "list"], 600, False),
    "remake": ("Làm mới máy khách (tạo lại — app / dữ liệu cũ MẤT)", ["run.py", "remake.py", "all"], 7200, True),
    "cleanup": ("Dọn giả lập thừa (xoá giả lập không thuộc danh sách CloudBlue)", ["phonectl.py", "cleanup"], 1800, True),
    "relaycheck": ("Dò trạm trung chuyển nhà từ máy chủ này (chỉ đọc · 11/12j)", ["vnrelay.py", "--probe-home"], 120, False),   # 11/12j: nút 🔎 Kiểm tra lại
}
NODE_OPTIMIZE_PS = r"""
powercfg -duplicatescheme e9a42b02-d5df-448d-aa00-03f14749eb61 2>$null | Out-Null
$u = (powercfg -list | Select-String 'Ultimate|Hiệu năng tối đa' | Select-Object -First 1)
if ($u) { powercfg -setactive (($u -split '\s+')[3]) } else { powercfg -setactive SCHEME_MIN }
powercfg /change standby-timeout-ac 0; powercfg /change hibernate-timeout-ac 0; powercfg /change monitor-timeout-ac 0; powercfg /hibernate off
Write-Host '[OK] Che do hieu nang cao, khong ngu'
$M = @('C:\blue', 'C:\Program Files\Microvirt', 'D:\Program Files\Microvirt', 'C:\Program Files\Netease', 'D:\Program Files\Netease', 'C:\Program Files\MuMuPlayerGlobal-12.0', 'D:\Program Files\MuMuPlayerGlobal-12.0', 'C:\LDPlayer', 'D:\LDPlayer', 'C:\leidian', 'D:\leidian') | Where-Object { Test-Path $_ }
if (Get-Command Add-MpPreference -ErrorAction SilentlyContinue) {
  foreach ($d in $M) { Add-MpPreference -ExclusionPath $d -ErrorAction SilentlyContinue }
  foreach ($x in 'MEmuHeadless.exe','MEmu.exe','MEmuConsole.exe','memuc.exe','MuMuVMMHeadless.exe','MuMuNxDevice.exe','MuMuNxMain.exe','MuMuVMMSVC.exe','MuMuPlayer.exe','dnplayer.exe','Ld9BoxHeadless.exe','adb.exe','node.exe') { Add-MpPreference -ExclusionProcess $x -ErrorAction SilentlyContinue }
  Write-Host '[OK] Defender bo qua thu muc gia lap + CloudBlue'
} else { Write-Host '[--] May khong co Windows Defender - bo qua (binh thuong voi Windows ban rut gon)' }
reg add HKCU\System\GameConfigStore /v GameDVR_Enabled /t REG_DWORD /d 0 /f | Out-Null
reg add HKLM\SOFTWARE\Policies\Microsoft\Windows\GameDVR /v AllowGameDVR /t REG_DWORD /d 0 /f | Out-Null
Write-Host '[OK] Tat Xbox Game DVR'
sc.exe config w32time start= auto 2>$null | Out-Null
net start w32time 2>$null | Out-Null
w32tm /config /manualpeerlist:"time.windows.com,0x9 time.google.com,0x9 pool.ntp.org,0x9" /syncfromflags:manual /update 2>$null | Out-Null
w32tm /resync /force 2>$null | Out-Null
Write-Host '[OK] Dong bo gio Windows (dong ho lech -> web bao may chu mat ket noi nham)'
foreach ($k in 'HKLM:\SOFTWARE\Microsoft\.NETFramework\v4.0.30319', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\.NETFramework\v4.0.30319') {
  if (Test-Path $k) { Set-ItemProperty -Path $k -Name SchUseStrongCrypto -Value 1 -Type DWord -ErrorAction SilentlyContinue; Set-ItemProperty -Path $k -Name SystemDefaultTlsVersions -Value 1 -Type DWord -ErrorAction SilentlyContinue }
}
Write-Host '[OK] PowerShell / .NET dung TLS 1.2 (Windows cu het loi SSL/TLS)'
"""


def node_state():
    try:
        d = json.load(open(NODE_STATE_F, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def node_updating(st=None):
    """Đang có lượt cập nhật chạy dở (sổ ghi "running" dưới 30 phút)."""
    r = (node_state() if st is None else st).get("running") or {}
    try: return bool(r) and time.time() - float(r.get("start") or 0) < 1800
    except (TypeError, ValueError): return False


def node_tail(path, n=60, nb=60000):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2); z = fh.tell(); fh.seek(max(0, z - nb))
            return "\n".join(fh.read().decode("utf-8", "replace").splitlines()[-n:])
    except Exception:
        return ""


# ---------- 10/12ac · IPv4 VPS trung chuyển đang dùng (đọc lại cloudphone.conf) + đọc đuôi nhật ký đường UDP (chỉ admin) ----------
_RHIP = {}   # 10/12ac: nhớ kết quả phân giải RELAY_DIRECT 60 giây — {p, h, t, ip}
_RHIP_HOST_RX = re.compile(r"^[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?$")


def _conf_read(path=None):
    """10/12ac: đọc cloudphone.conf (giống load_conf nhưng không sys.exit; lỗi → {})."""
    c = {}
    try:
        with open(path or CONF, encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1); c[k.strip()] = v.strip()
    except Exception:
        return {}
    return c


def _rhip_first_v4(res):
    """10/12ac: lấy IPv4 hợp lệ đầu tiên từ kết quả socket.getaddrinfo (hoặc chuỗi/list IP)."""
    if isinstance(res, str):
        try: return str(ipaddress.IPv4Address(res.strip()))
        except Exception: return ""
    if isinstance(res, (list, tuple)):
        for it in res:
            cand = it[4][0] if isinstance(it, (list, tuple)) and len(it) >= 5 and isinstance(it[4], (list, tuple)) and it[4] else it
            if isinstance(cand, str):
                try: return str(ipaddress.IPv4Address(cand.strip()))
                except Exception: pass
    return ""


def relay_host_ip(path=None, now=None, resolve=None):
    """10/12ac: đọc lại RELAY_DIRECT từ cloudphone.conf → IPv4 VPS đang dùng (hoặc ''). Nhớ 60 giây trong _RHIP, không bao giờ ném lỗi."""
    try:
        p = path or CONF
        t = time.time() if now is None else float(now)
        raw = str(_conf_read(p).get("RELAY_DIRECT") or "").strip()
        m = re.fullmatch(r"([^:\[\]\s]+):(\d{1,5})", raw)              # 10/12ac: vnrelay ghi "IP-hoặc-tên-miền:cổng" (vd 203.0.113.10:19007) → bỏ cổng
        if m:
            if not 1 <= int(m.group(2)) <= 65535:                          # cổng sai (> 65535) → cả dòng không hợp lệ, không đoán
                _RHIP.update(p=p, h=raw, t=t, ip="")
                return ""
            raw = m.group(1)
        if not raw:
            _RHIP.update(p=p, h="", t=t, ip="")
            return ""
        try:
            ip = str(ipaddress.IPv4Address(raw))
            _RHIP.update(p=p, h=raw, t=t, ip=ip)
            return ip
        except Exception:
            pass
        h = raw.lower()
        if len(h) > 253 or ".." in h or not _RHIP_HOST_RX.fullmatch(h) or re.fullmatch(r"[0-9.]+", h):   # toàn số mà không phải IPv4 chuẩn (999.1.1.1, 1.2.3) → không đưa DNS
            _RHIP.update(p=p, h=raw, t=t, ip="")
            return ""
        if _RHIP.get("p") == p and _RHIP.get("h") == raw:
            dt = t - float(_RHIP.get("t", -1e18))
            if 0.0 <= dt < 60.0:
                return str(_RHIP.get("ip") or "")
        fn = resolve or (lambda host: socket.getaddrinfo(host, None, socket.AF_INET))
        ip = ""
        ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = ex.submit(fn, h)
            ip = _rhip_first_v4(fut.result(timeout=2.0))
        except Exception:
            ip = ""
        finally:
            ex.shutdown(wait=False)
        _RHIP.update(p=p, h=raw, t=t, ip=ip)
        return ip
    except Exception:
        return ""


RTCLOG_MAX_BYTES = 6 * 1024 * 1024    # 10/12ac: chỉ đọc tối đa 6 MB đuôi file nhật ký phát hình
RTCLOG_MAX_BODY = 600 * 1024          # 10/12ac: thân JSON trả về tối đa 600 KB
RTCLOG_KEEP = ("đường UDP", "hình về đường TCP", "hình đi đường UDP", "GCC báo nghẽn", "→ giữ trần", "TURN", "cbrtc")
RTCLOG_DROP = ("relay_turn_key", "key=", "token", "password", "pass=")
RTCLOG_SUM_PAT = (
    ("cut", "→ hạ ngay"),            # _rtc_fast (dòng R_CONG cũng có "→ hạ ngay" nhưng chỉ tính vào cong — cùng nghĩa với vt2h.cut / vt2h.cong)
    ("up", "→ tăng"),
    ("cong", "GCC báo nghẽn"),
    ("fall", "hình về đường TCP"),
    ("on", "hình đi đường UDP ✓"),
    ("hold", "→ giữ trần"),          # dòng BẮT ĐẦU giữ trần của bluestream 10/12ac — không khớp dòng cũ _rate_load "… không giữ trần cũ"
)
_RTCLOG_TURN_RX = re.compile(r"(?i)\bturns?:[^\s,;\"'\]\)]+")
_RTCLOG_DOM_RX = re.compile(r"(?i)(?:[a-z0-9-]+\.)+(?:cloudblue\.vn|blueroblox\.shop|trycloudflare\.com)(?::\d{1,5})?")
_RTCLOG_V6B_RX = re.compile(r"\[([0-9a-fA-F:.]{2,45}(?:%\w+)?)\](?::\d{1,5})?")
_RTCLOG_V6_RX = re.compile(r"(?<![0-9a-fA-F.])((?:[0-9a-fA-F]{0,4}:){2,7}(?:(?:\d{1,3}\.){3}\d{1,3}|[0-9a-fA-F]{0,4})(?:%\w+)?)(?::\d{1,5}(?![0-9]))?(?![0-9a-fA-F:])")   # đuôi IPv4 thử TRƯỚC + nuốt cổng (::ffff:203.0.113.5[:443] không lọt ".0.113.5")
_RTCLOG_V4_RX = re.compile(r"(?<![0-9.])((?:\d{1,3}\.){3}\d{1,3})(?::\d{1,5})?(?![0-9.])")


def _rtclog_sub_v6(m):
    try:
        ipaddress.IPv6Address(m.group(1).split("%", 1)[0])
        return "x:x"
    except Exception:
        return m.group(0)


def _rtclog_sub_v4(m):
    try:
        ipaddress.IPv4Address(m.group(1))
        return "x.x.x.x"
    except Exception:
        return m.group(0)


def rtclog_parse(text, n=400):
    """10/12ac: lọc dòng đường UDP, bỏ dòng chứa bí mật, che IP/tên miền/TURN, cắt ≤ 300 ký tự, trả (n dòng cuối, sum trên toàn bộ dòng lọc)."""
    s = {k: 0 for k, _ in RTCLOG_SUM_PAT}
    kept = []
    for raw in str(text or "").splitlines():
        if not any(k in raw for k in RTCLOG_KEEP):
            continue
        low = raw.lower()
        if any(d in low for d in RTCLOG_DROP):
            continue
        for k, pat in RTCLOG_SUM_PAT:
            if pat in raw and not (k == "cut" and "GCC báo nghẽn" in raw):
                s[k] += 1
        ln = _RTCLOG_TURN_RX.sub("turn:<host>", raw)
        ln = _RTCLOG_DOM_RX.sub("<host>", ln)
        ln = _RTCLOG_V6B_RX.sub(_rtclog_sub_v6, ln)
        ln = _RTCLOG_V6_RX.sub(_rtclog_sub_v6, ln)
        ln = _RTCLOG_V4_RX.sub(_rtclog_sub_v4, ln)
        kept.append(ln[:300])
    try: lim = max(0, int(n))
    except (TypeError, ValueError): lim = 400
    return (kept[-lim:] if lim > 0 else []), s


def rtclog_read(home=None, n=400):
    """10/12ac: đọc đuôi tối đa 6 MB của logs/phat-hinh.log (hoặc logs/bluestream.log) → dict trả về cho GET admin/rtclog."""
    base = home or HOME
    zero = {k: 0 for k, _ in RTCLOG_SUM_PAT}
    cands = (os.path.join(base, "logs", "phat-hinh.log"), os.path.join(base, "logs", "bluestream.log"))

    def _mt(p):
        try: return os.path.getmtime(p)
        except OSError: return -1.0
    have = [p for p in cands if os.path.isfile(p)]
    path = max(have, key=_mt) if have else ""   # có cả 2 → file ghi gần nhất (bằng nhau → phat-hinh.log); win90 chỉ có bluestream.log
    if not path:
        return {"node": NODE_ID, "file": "", "lines": [], "sum": zero, "error": "Chưa có nhật ký phát hình."}
    fname = os.path.basename(path)
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2); sz = fh.tell()
            start = max(0, sz - RTCLOG_MAX_BYTES)
            fh.seek(start)
            raw = fh.read(RTCLOG_MAX_BYTES)
        if start > 0:
            nl = raw.find(b"\n")
            raw = raw[nl + 1:] if nl >= 0 else b""
        text = raw.decode("utf-8", "replace")
    except Exception:
        return {"node": NODE_ID, "file": fname, "lines": [], "sum": zero, "error": "Không đọc được nhật ký phát hình."}
    lines, s = rtclog_parse(text, n)
    resp = {"node": NODE_ID, "file": fname, "lines": lines, "sum": s}
    while lines and len(json.dumps(resp, ensure_ascii=False).encode()) > RTCLOG_MAX_BODY:
        lines = lines[max(1, len(lines) // 8):]
        resp["lines"] = lines
    return resp


def sua_fetch(get=None):
    """Tải sua-tat-ca.py mới nhất từ GitHub (như lệnh A) → (nội dung, bản). Không tải được / file lạ → báo lỗi, KHÔNG chạy gì."""
    def _get(url, h):
        req = urllib.request.Request(url, headers=dict({"User-Agent": "cloudblue-sua-may-that", "Cache-Control": "no-cache"}, **h))
        with urllib.request.urlopen(req, timeout=60) as r: return r.read()
    for url, h in (_sua_urls(CFG) if "_sua_urls" in globals() and "CFG" in globals() else SUA_URLS):
        try: data = (get or _get)(url, h)
        except Exception: continue
        m = re.search(rb'^VER = "([0-9a-z/]{3,12})"', data or b"", re.M)
        if data and len(data) > 20000 and b"cloudblue-sua-may-that" in data and m:
            try: compile(data.decode("utf-8"), "sua-may-that.py", "exec")
            except Exception: continue
            return data, m.group(1).decode()
    raise RuntimeError("Chưa tải được bản cập nhật từ GitHub — thử lại sau 1 phút.")


def node_update_start(data=None, spawn=None):
    """Chạy lượt cập nhật trên máy chủ này, TÁCH RỜI khỏi cpapi (lượt đó tắt rồi bật lại chính cpapi). Trả bản sẽ cài."""
    if node_updating(): raise RuntimeError("Máy chủ này đang cập nhật rồi — chờ vài phút rồi xem lại.")
    ver = None
    if data is None: data, ver = sua_fetch()
    with open(SUA_FILE + ".new", "wb") as f: f.write(data)
    os.replace(SUA_FILE + ".new", SUA_FILE)
    os.makedirs(os.path.dirname(NODE_LOG_F), exist_ok=True)
    cmd = [sys.executable, "-u", SUA_FILE, "--tu-dong"]
    if spawn: spawn(cmd); return ver
    lf = open(NODE_LOG_F, "wb")
    try:
        kw = {"creationflags": 0x08000000 | 0x00000200} if IS_WIN else {"start_new_session": True}     # không cửa sổ + nhóm tiến trình riêng
        subprocess.Popen(cmd, cwd=HOME, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, **kw)
    finally:
        lf.close()
    return ver


def node_run(key, say=None):
    """Chạy 1 việc trong NODE_ACTS → chữ in ra (tối đa 12000 ký tự cuối). Lỗi chạy → ném RuntimeError kèm mấy dòng cuối."""
    title, cmd, tmo, _ = NODE_ACTS[key]
    r = subprocess.run([sys.executable] + [os.path.join(HOME, cmd[0])] + cmd[1:], cwd=HOME, capture_output=True, timeout=tmo, stdin=subprocess.DEVNULL)
    o = out(r)
    if r.returncode not in (0, None) and not o.strip(): raise RuntimeError(f"{title}: lệnh trả mã {r.returncode}, không in gì.")
    return o[-12000:]


# ---------------- Việc chạy nền (cài APK, tải link, khởi động lại) ----------------
JOBS, JLOCK = {}, threading.Lock()
VIEWERS, VLOCK = {}, threading.Lock()      # cổng máy → nơi đang xem (mã trang cpv)


PCTL_LONG = 2400        # 16/11e: giây tối đa cho lệnh tắt → bật lại 1 máy (phonectl chờ lượt bật / chờ nhân bản máy khác xong khi máy chủ bận)


# ---------- 03/12k · 🛰 THAY VPS TRUNG CHUYỂN BẰNG SSH (web admin › 🛠 Quản lý › 🛰 › "Thay VPS") ----------
# cpapi chỉ CHUYỂN thứ admin nhập cho vpsrelay.py qua STDIN (mật khẩu SSH không nằm trên dòng lệnh, không ghi nhật ký, không lưu ở đâu) rồi đưa các
# dòng tiến độ của nó (đã bỏ mọi chuỗi bí mật) về web. Kiểm dạng kỹ + mọi việc trên VPS nằm ở vpsrelay.py.
TOOL_ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", PYTHONUNBUFFERED="1")   # 03/12l: công cụ con in chữ Việt qua pipe (Windows mặc định cp125x → văng lỗi)


def real_check_args(b):
    """Hàm thuần: thân yêu cầu của web → tham số cho maythat.py (list), hoặc lời báo lỗi (chuỗi). Mặc định CHỈ KIỂM; fix = true mới chỉnh máy."""
    b = b if isinstance(b, dict) else {}
    a = ["--web"] + ([] if b.get("fix") is True else ["--chi-kiem"])
    sr = b.get("serial")
    if sr not in (None, ""):
        if not isinstance(sr, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr): return "Số máy không hợp lệ."
        a += ["--may", sr]
    return a


def real_check_run(j, args, popen=None):
    """03/12l · 📱 chạy maythat.py (kiểm / chuẩn bị mọi điện thoại thật đang cắm): CB_STEP k/N → msg + done/total · CB_JSON → data (bản gọn cho web) ·
       các dòng còn lại → out. Lỗi → RuntimeError(lời báo của maythat)."""
    p = (popen or subprocess.Popen)([sys.executable, "-u", os.path.join(HOME, "maythat.py")] + list(args), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, cwd=HOME, creationflags=0x08000000 if IS_WIN else 0, env=TOOL_ENV)
    buf, err, done = [], "", ""
    for raw in p.stdout:
        ln = raw.decode("utf-8", "replace").rstrip()
        if not ln: buf.append(""); continue
        if ln.startswith("CB_STEP "):
            JOBS[j]["msg"] = ln[8:][:200]; m = re.match(r"(\d+)/(\d+)", ln[8:])
            if m: JOBS[j]["done"], JOBS[j]["total"] = int(m.group(1)), int(m.group(2))
        elif ln.startswith("CB_JSON "):
            try: d = json.loads(ln[8:])
            except ValueError: d = None
            if isinstance(d, dict): JOBS[j]["data"] = d
        elif ln.startswith("CB_ERR "): err = ln[7:][:380]
        elif ln.startswith("CB_DONE "): done = ln[8:][:380]
        else: buf.append(ln[:300]); JOBS[j]["out"] = "\n".join(buf)[-20000:]
    rc = p.wait(timeout=900)
    if rc or err or not done: raise RuntimeError(err or "Chưa kiểm được (mã %s)." % rc)
    return done


def relay_add_params(b):
    """Hàm thuần: thân yêu cầu của web → 1 dòng JSON cho vpsrelay.py · chuỗi (không phải JSON) = lời báo lỗi cho admin."""
    b = b if isinstance(b, dict) else {}
    if b.get("back") is True: return json.dumps({"do": "back"})          # ↩ quay lại VPS trước — không cần SSH / mật khẩu
    host, pw = str(b.get("host") or "").strip(), b.get("pass")
    if not host or len(host) > 255: return "Chưa nhập địa chỉ VPS."
    if not isinstance(pw, str) or not pw or len(pw) > 200 or "\n" in pw or "\r" in pw: return "Chưa nhập mật khẩu SSH (1 dòng, tối đa 200 ký tự)."
    try: port = int(str(b.get("port") or 22).strip())
    except ValueError: return "Cổng SSH phải là số."
    user = str(b.get("user") or "root").strip()[:32]
    if b.get("turn") is True:
        return json.dumps({"do": "turn", "host": host, "port": port, "user": user, "pass": pw}, ensure_ascii=False)
    return json.dumps({"host": host, "port": port, "user": user, "pass": pw, "domain": str(b.get("domain") or "").strip()[:255]}, ensure_ascii=False)


def relay_add_run(j, line, popen=None):
    """Chạy vpsrelay.py, đưa tiến độ vào JOBS[j] (msg = bước đang làm, out = các dòng đã in). Lỗi → RuntimeError(lời báo của vpsrelay)."""
    p = (popen or subprocess.Popen)([sys.executable, "-u", os.path.join(HOME, "vpsrelay.py")], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    cwd=HOME, creationflags=0x08000000 if IS_WIN else 0, env=TOOL_ENV)
    p.stdin.write((line + "\n").encode("utf-8")); p.stdin.close()
    buf, err, done = [], "", ""
    for raw in p.stdout:
        ln = raw.decode("utf-8", "replace").rstrip()
        if not ln: continue
        buf.append(ln[:300]); JOBS[j]["out"] = "\n".join(buf)[-6000:]
        if ln.startswith("CB_STEP "): JOBS[j]["msg"] = ln[8:][:200]
        elif ln.startswith("CB_ERR "): err = ln[7:][:380]
        elif ln.startswith("CB_DONE "): done = ln[8:][:380]
    rc = p.wait(timeout=1800)
    if rc or err or not done: raise RuntimeError(err or "Chưa xong (mã %s) — xem khung bên dưới." % rc)
    return done


_REALJOB = {"t": 0}              # 03/12l: 1 lượt kiểm máy thật / máy chủ / lúc


def new_job(owner, title):
    jid = secrets.token_hex(8)
    with JLOCK:
        for k in [k for k, v in JOBS.items() if time.time() - v["t"] > 3600]: JOBS.pop(k, None)
        JOBS[jid] = {"owner": owner, "state": "running", "title": title, "msg": "Đang xử lý…", "t": time.time()}
    return jid


def run_job(jid, fn):
    def go():
        try:
            JOBS[jid].update(state="done", msg=fn(jid))
        except Exception as e:
            JOBS[jid].update(state="error", msg=str(e)[:400])
            log("job lỗi:", e)
    threading.Thread(target=go, daemon=True).start()



# ---------- Biểu tượng "Clone 1/2/3/4" trên màn hình chính máy MEmu (màn hình chính MEmu không có tab Công việc) ----------
BR_PKG = "shop.blueroblox.app"
# Nơi tải app Android: web trước, web hỏng (tên miền bị khoá…) thì lấy thẳng file trên GitHub
APP_SRC = [b.rstrip("/") for b in (CFG.get("APP_DOWNLOAD") or "https://cloudblue.vn/download").split(",") if b.strip()] + \
          ["https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/blueroblox-site/download"]
def clone_icons(port):
    """Cài app BlueRoblox (có ô mở clone) vào máy — CHỈ cho người dùng chính, rồi bật đúng số biểu tượng Clone N + làm mới màn hình chính."""
    try:
        apk = os.path.join(HOME, "blueroblox-cloud.apk")
        vc = re.search(r"versionCode=(\d+)", out(shell(port, f"dumpsys package {BR_PKG} | grep -m1 versionCode", 20)))
        latest, src = 24, APP_SRC[-1]
        for b in APP_SRC:      # bản app mới nhất (cài lại nếu máy đang có bản cũ hơn → luôn có đủ biểu tượng Clone)
            try:
                latest = int(json.loads(urllib.request.urlopen(b + "/app.json?t=" + str(int(time.time())), timeout=15).read()).get("code") or 0); src = b; break
            except Exception: pass
        has = bool(vc and int(vc.group(1)) >= max(latest, 21))
        if not has:
            got = False
            for b in [src] + [x for x in APP_SRC if x != src]:
                try:
                    urllib.request.urlretrieve(b + "/blueroblox-cloud.apk?t=" + str(int(time.time())), apk + ".part"); got = True; break
                except Exception as e: log("tải app BlueRoblox lỗi:", b, e)
            if not got: raise RuntimeError("không tải được app BlueRoblox (web + GitHub)")
            os.replace(apk + ".part", apk)
            adb(port, ["install", "-r", "--user", "0", apk], timeout=300)
            shell(port, f"pm disable {BR_PKG}/.LoginActivity >/dev/null 2>&1 || su -c 'pm disable {BR_PKG}/.LoginActivity' >/dev/null 2>&1", 20)
        # 07/12: app mới có thêm biểu tượng .HomeNoel (logo Noel theo công tắc, mặc định tắt) → máy cloud luôn ẩn (chạy mỗi lần, không chỉ lúc cài)
        shell(port, f"pm disable {BR_PKG}/.HomeNoel >/dev/null 2>&1 || su -c 'pm disable {BR_PKG}/.HomeNoel' >/dev/null 2>&1", 20)
        LU = "pm list users | sed -n 's/.*UserInfo{\\([0-9]*\\):CloneTab[0-9]*:.*/\\1/p'"
        n = 0
        for u in out(shell(port, LU, 20)).split():
            shell(port, f"pm uninstall --user {u} {BR_PKG} >/dev/null 2>&1", 30)          # app BlueRoblox không nằm trong bản clone
            if any(l.startswith("package:") and l.split(":", 1)[1].strip() != BR_PKG
                   for l in out(shell(port, f"pm list packages -3 --user {u}", 20)).splitlines()): n += 1
        cmds = "; ".join(f"pm {'enable' if i <= n else 'disable'} {BR_PKG}/.Clone{i} >/dev/null 2>&1 || su -c 'pm {'enable' if i <= n else 'disable'} {BR_PKG}/.Clone{i}' >/dev/null 2>&1" for i in range(1, 5))
        # màn hình chính MEmu chỉ quét app lúc mở → khởi động lại màn hình chính để hiện biểu tượng mới
        shell(port, cmds + "; L=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME | tail -n 1 | cut -d/ -f1); "
                    "[ -n \"$L\" ] && am force-stop $L; " + MAIN_SH + "am start $D -a android.intent.action.MAIN -c android.intent.category.HOME >/dev/null 2>&1", 40)
        return n
    except Exception as e:
        log("clone_icons lỗi:", repr(e)); return -1

def safe_name(n):
    n = os.path.basename((n or "").replace("\\", "/")).strip()
    n = re.sub(r"[^\w.\-() \[\]+]", "_", n)[:120].strip(" .")
    return n or ("file_" + secrets.token_hex(3))


INSTALL_ERR = [   # lỗi cài APK thường gặp → lời báo dễ hiểu
    ("OLDER_SDK", "App này cần bản Android mới hơn máy của bạn — chọn máy Android mới hơn, hoặc tìm bản cũ hơn của app."),
    ("NO_MATCHING_ABIS", "File APK này không hợp với máy (sai loại chip). Hãy tải bản \"universal\" hoặc bản arm64/x86_64 của app."),
    ("INSUFFICIENT_STORAGE", "Máy hết bộ nhớ — gỡ bớt app hoặc xoá file trong Download rồi thử lại."),
    ("UPDATE_INCOMPATIBLE", "Máy đã có app này nhưng khác chữ ký (bản mod / bản khác nguồn). Gỡ app cũ trong \"Ứng dụng\" rồi cài lại."),
    ("VERSION_DOWNGRADE", "Máy đang có bản MỚI hơn file này. Gỡ app cũ trước nếu muốn cài bản cũ."),
    ("INVALID_APK", "File APK bị hỏng hoặc tải chưa hết — tải lại file rồi thử lại."),
    ("NOT_APK", "File APK bị hỏng hoặc tải chưa hết — tải lại file rồi thử lại."),
    ("MISSING_SPLIT", "App này phải cài kèm các phần khác — dùng file .apks / .xapk đầy đủ thay vì chỉ 1 file .apk."),
    ("DUPLICATE_PERMISSION", "App này trùng quyền với 1 app đã cài (thường là bản mod/bản sao). Gỡ app kia rồi thử lại."),
    ("TEST_ONLY", "File này là bản thử nghiệm (test-only), Android không cho cài."),
]
def install_err(o):
    for k, msg in INSTALL_ERR:
        if k in o: return msg
    return "Cài APK lỗi: " + o[-300:]

# ---------- MÁY THỬ GPU (Android Emulator chạy bằng GTX 1080, tạo bằng ~/gpu-phone-test.sh) ----------
GPU_SCRIPT = os.path.join(HOME, "gpu-phone-test.sh")
GPU_PORT = 5601               # adb của máy thử (console 5600)
GPU_IMGS = {"9": "system-images;android-28;google_apis_playstore;x86", "10": "system-images;android-29;google_apis_playstore;x86",
            "11": "system-images;android-30;google_apis_playstore;x86_64", "12": "system-images;android-31;google_apis_playstore;x86_64"}

def gpu_adb(cmd, timeout=20):
    e = dict(os.environ); e["ANDROID_ADB_SERVER_PORT"] = "5038"
    r = subprocess.run([os.path.join(HOME, "android-sdk", "platform-tools", "adb"), "-s", "emulator-5600", "shell", cmd],
                       capture_output=True, text=True, timeout=timeout, env=e)
    return (r.stdout or "") if r.returncode == 0 else ""

def gpu_status():
    d = {"installed": os.path.isfile(GPU_SCRIPT) and os.path.isdir(os.path.join(HOME, "android-sdk", "emulator")), "running": False}
    pr = subprocess.run(["pgrep", "-f", "-o", "--", "-avd gputest"], capture_output=True, text=True)
    pid = (pr.stdout or "").strip()
    d["running"] = bool(pid)
    if pid:
        try:
            ps = subprocess.run(["ps", "-o", "%cpu=,rss=", "-p", pid], capture_output=True, text=True).stdout.split()
            d["cpu"] = float(ps[0]); d["ram_gb"] = round(int(ps[1]) / 1048576, 1)
        except Exception: pass
        try:
            ls = [l.strip() for l in gpu_adb("getprop sys.boot_completed; getprop ro.build.version.release; getprop ro.product.cpu.abilist; dumpsys SurfaceFlinger | grep -m1 GLES:").splitlines()]
            if ls and ls[0] not in ("0", "1", ""): ls = []        # máy chưa sẵn sàng / adb báo lỗi → bỏ qua
            d["booted"] = bool(ls and ls[0] == "1")
            if len(ls) > 1: d["android"] = ls[1]
            if len(ls) > 2: d["abi"] = ls[2]
            if len(ls) > 3: d["gles"] = ls[3].replace("GLES:", "").strip()
        except Exception: pass
    try:
        g = subprocess.run(["nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=10).stdout.strip().split(",")
        d["gpu"] = {"name": g[0].strip(), "util": int(g[1]), "mem": int(g[2]), "total": int(g[3])}
    except Exception: pass
    gl = (d.get("gles") or "").lower()
    d["on_gpu"] = "nvidia" in gl or "geforce" in gl
    d["stream_url"] = stream_url_of(GPU_PORT) if d.get("booted") else None
    return d

def stream_url_of(port):
    q = urllib.parse.quote; base = "https://" + PUBLIC_HOST; udid = f"127.0.0.1:{port}"
    ws = base.replace("https://", "wss://") + "/?action=proxy-adb&remote=" + q("tcp:8886", safe="") + "&udid=" + q(udid, safe="")
    # máy GPU (máy ảo Google): dùng trình phát tinyh264 (giải mã bằng JS/WASM) — webcodecs của Chrome có thể từ chối loại hình máy GPU gửi ra
    return f"{base}/#!action=stream&udid={q(udid, safe='')}&player=tinyh264&ws={q(ws, safe='')}"

def gpu_run(args, env=None, timeout=1800):
    e = dict(os.environ); e.update(env or {})
    r = subprocess.run(["bash", GPU_SCRIPT] + args, capture_output=True, text=True, timeout=timeout, env=e, stdin=subprocess.DEVNULL)
    txt = re.sub(r"\x1b\[[0-9;]*m", "", (r.stdout or "") + (r.stderr or ""))
    return r.returncode, txt

def sniff_apk(path):
    """File không có đuôi nhưng thật ra là APK / gói APK → trả về đuôi đúng."""
    import zipfile
    try:
        with zipfile.ZipFile(path) as z:
            ns = z.namelist()
            if "AndroidManifest.xml" in ns: return "apk"
            if any(n.lower().endswith(".apk") for n in ns): return "xapk" if "manifest.json" in ns else "apks"
    except Exception: pass
    return ""

def deliver(port, path, name, jid=None):
    """File đã nằm trên server → đưa vào máy: APK / gói APK (.apks .xapk .apkm) thì cài, file khác vào thư mục Download."""
    ext = name.lower().rsplit(".", 1)[-1] if "." in name else ""
    ext = re.sub(r"[^a-z0-9]", "", ext)[:10]
    if ext not in ("apk", "apks", "xapk", "apkm"):
        e2 = sniff_apk(path)
        if e2 and ext in ("", "bin", "zip", "tmp", "download"): name = (name.rsplit(".", 1)[0] if ext else name) + "." + e2; ext = e2
    tmp = "/tmp/cpup_" + secrets.token_hex(6) + ("." + ext if ext else "")   # adb install bắt buộc tên file đuôi .apk
    try:
        if isinstance(port, RealSerial):                      # 05/12 · 15/12r2: máy thật cài / đẩy thẳng từ máy chủ, không dùng docker
            if ext in ("apk", "apks", "xapk", "apkm"):
                _rbm = globals().get("real_block")
                if _rbm is not None:
                    _rbc = real_block_cfg()
                    if _rbm.applies_to_device(_rbc, str(port)):
                        blk, _cat, bmsg, _bpkg = _rbm.inspect_apk_file(path, name, _rbc)
                        if blk:
                            raise RuntimeError(bmsg)
                if jid: JOBS[jid]["msg"] = "Đang cài ứng dụng…"
                if realtools:
                    o = realtools.install_pkg_direct(lambda args, timeout=1200: out(adb(port, args, timeout=timeout)), path, name, UP_DIR, timeout=1200)
                elif ext == "apk":
                    o = out(adb(port, ["install", "-r", "-g", path], timeout=1200))
                else:
                    raise RuntimeError("Thiếu realtools.py để giải nén gói " + ext)
                if "Success" not in o: raise RuntimeError(install_err(o))
                obb = push_obb(port, path, jid) if ext in ("apks", "xapk", "apkm") else 0
                _real_block_post_install_scan(port)
                return f"Đã cài xong {name}" + (f" (kèm {obb} file dữ liệu game)" if obb else "")
            if jid: JOBS[jid]["msg"] = "Đang chép vào máy…"
            dest = "/sdcard/Download/" + name
            r = push_sd(port, path, dest, timeout=1200)
            if not pushed_ok(r):
                if "No space" in out(r): raise RuntimeError("Máy hết bộ nhớ — xoá bớt file / gỡ bớt app rồi thử lại.")
                raise RuntimeError("Không chép được file vào máy: " + out(r)[-200:])
            shell(port, "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d " + shlex.quote("file://" + dest), 30)
            return f"Đã lưu vào thư mục Download: {name}"
        if ext in ("apks", "xapk", "apkm"):              # gói nhiều phần (game tải từ APKPure… hay dùng .xapk)
            if jid: JOBS[jid]["msg"] = "Đang giải nén gói ứng dụng…"
            files, dst = stage_pkg(path, name)
            try:
                if jid: JOBS[jid]["msg"] = "Đang cài ứng dụng…"
                args = (["install", "-r", "-g", files[0]] if len(files) == 1 else ["install-multiple", "-r", "-g"] + files)
                o = out(adb(port, args, timeout=1200))
                if "Success" not in o: raise RuntimeError(install_err(o))
            finally:
                subprocess.run(["docker", "exec", WSNAME, "rm", "-rf", dst], capture_output=True, timeout=60)
            obb = push_obb(port, path, jid)
            return f"Đã cài xong {name}" + (f" (kèm {obb} file dữ liệu game)" if obb else "")
        if jid: JOBS[jid]["msg"] = "Đang chép vào máy…"
        r = subprocess.run(["docker", "cp", path, f"{WSNAME}:{tmp}"], capture_output=True, timeout=900)
        if r.returncode: raise RuntimeError("Không chép được file: " + out(r)[-200:])
        if ext == "apk":
            if jid: JOBS[jid]["msg"] = "Đang cài ứng dụng…"
            r = adb(port, ["install", "-r", "-g", tmp], timeout=1200)
            o = out(r)
            if "Success" not in o: raise RuntimeError(install_err(o))
            return f"Đã cài xong {name}"
        dest = "/sdcard/Download/" + name
        r = push_sd(port, tmp, dest, timeout=1200)
        if not pushed_ok(r):
            if "No space" in out(r): raise RuntimeError("Máy hết bộ nhớ — xoá bớt file / gỡ bớt app rồi thử lại.")
            raise RuntimeError("Không chép được file vào máy: " + out(r)[-200:])
        shell(port, "am broadcast -a android.intent.action.MEDIA_SCANNER_SCAN_FILE -d " + shlex.quote("file://" + dest), 30)
        return f"Đã lưu vào thư mục Download: {name}"
    finally:
        if not isinstance(port, RealSerial):
            subprocess.run(["docker", "exec", WSNAME, "rm", "-f", tmp], capture_output=True, timeout=60)
        try: os.remove(path)
        except OSError: pass

def push_sd(port, src, dest, timeout=1800):
    """Chép file (đang nằm trong ws-scrcpy) vào bộ nhớ máy /sdcard/…
    adb push thẳng vào /sdcard lỗi trên Android 9/10 ("remote fchown failed") → chép vào /data/local/tmp rồi cp sang."""
    tmp = "/data/local/tmp/.cpin_" + secrets.token_hex(5)
    r = adb(port, ["push", src, tmp], timeout=timeout)
    if r.returncode: return r
    d = shlex.quote(dest)
    return adb(port, ["shell", f"mkdir -p {shlex.quote(os.path.dirname(dest))}; cp {tmp} {d} && echo CPOK; rm -f {tmp}"], timeout=timeout)

def pushed_ok(r):
    return r.returncode == 0 and "CPOK" in out(r)

def push_obb(port, path, jid=None):
    """Gói .xapk có dữ liệu game (Android/obb/…) → chép vào /sdcard/Android/obb của máy. Trả về số file đã chép."""
    import zipfile, tempfile
    try:
        with zipfile.ZipFile(path) as z:
            obbs = [n for n in z.namelist() if re.match(r"^Android/obb/[\w.]+/[^/]+\.obb$", n)]
            if not obbs: return 0
            d = tempfile.mkdtemp(prefix="obb_", dir=UP_DIR)
            try:
                n = 0
                for f in obbs:
                    if jid: JOBS[jid]["msg"] = f"Đang chép dữ liệu game {n + 1}/{len(obbs)}…"
                    z.extract(f, d); local_obb = os.path.join(d, f)
                    if isinstance(port, RealSerial):
                        r = push_sd(port, local_obb, "/sdcard/" + f, timeout=1800)
                    else:
                        tag = "/tmp/obb_" + secrets.token_hex(5)
                        subprocess.run(["docker", "cp", local_obb, f"{WSNAME}:{tag}"], capture_output=True, timeout=1200)
                        r = push_sd(port, tag, "/sdcard/" + f, timeout=1800)
                        subprocess.run(["docker", "exec", WSNAME, "rm", "-f", tag], capture_output=True, timeout=60)
                    os.remove(local_obb); n += 1 if pushed_ok(r) else 0
                return n
            finally: shutil.rmtree(d, ignore_errors=True)
    except zipfile.BadZipFile:
        return 0


# ---------------- 🗗 TAB CỬA SỔ NHỎ (23/11): app đang mở → cửa sổ nhỏ NGAY TRÊN MÀN HÌNH MÁY (như Redfinger) ----------------
# Khách mở Roblox (hoặc bản clone) → "Thu nhỏ tab" → app thành cửa sổ nổi (vẫn chạy, vẫn bấm / điều khiển được) → mở tab khác → thu nhỏ
# tiếp… Kéo thanh trên cùng của cửa sổ để dời, kéo mép để đổi cỡ (Android tự lo). "Sắp xếp tab" xếp mọi cửa sổ thành lưới, "Phóng to tab"
# trả cửa sổ trên cùng về toàn màn. Dùng cửa sổ nổi (freeform) của Android: phonectl đặt enable_freeform_support + force_resizable_activities
# mỗi lần máy bật (Android 11+ nhận ngay, Android 9/10 nhận sau 1 lần khởi động lại).
# 23/11b · GAME VỪA KHUNG: game "cũ" dựng khung 1 lần theo cỡ lúc mở → cửa sổ nhỏ bị TRÀN VIỀN nếu Android ép game đổi cỡ.
#   Android 12L+ (WIN_SCM_SDK, máy ảo thật 32/33/34/35 đều thu được): KHÔNG ép đổi cỡ + cho app không đổi cỡ vào cửa sổ → Android THU NHỎ CẢ
#   HÌNH game vừa cửa sổ (size compat, viền đen) — game mở sau khi đặt là tự vừa, game đang chạy từ trước thì Mở lại vừa khung 1 lần.
#   Android 10–12 không thu hình được → 🖼 Mở lại vừa khung (do=refit): mở lại game NGAY TRONG cửa sổ (giữ chỗ + cỡ) → game vẽ đúng cỡ cửa
#   sổ (game khởi động lại; cửa sổ cao thêm 42 dp bằng thanh tiêu đề). Android 9: game ép ngang làm màn xoay theo → không mở lại vừa khung
#   được (báo rõ, không tắt game).
#   Tab nhỏ đưa lên lại bằng `am task focus` (chỉ đưa lên, không gửi lệnh mở → app không nhận lệnh lạ / không mở thêm màn).
# 23/11c · KHÁCH TỰ CHỈNH CỠ + MÀN NGANG RỘNG (khách clone nhiều tab): do=grow / shrink — cửa sổ trên cùng to / nhỏ hơn 25 % (giữ tỉ lệ, trong
#   màn, không nhỏ hơn 220 dp) vì kéo mép cửa sổ qua luồng hình khó trúng. do=wide — độ rộng nhỏ nhất ≥ 600 dp + khoá ngang: màn chính Android
#   nằm ngang như máy tính bảng, chữ nhỏ lại → xếp được nhiều tab clone; do=narrow — trả mật độ TRƯỚC KHI bật (nhớ trong cài đặt Android
#   cb_win_prev_density) + khoá dọc. Cả hai xếp lại các tab. Đổi mật độ xong mới khoá xoay + đọc lại khoá (Android 15 tự trả khoá — win_rot_lock).
# 23/11d · GAME VỪA KHUNG THẬT + XOAY MÀN THẬT — đo trên máy MuMu Android 12 THẬT (sdk 32, 720x1280 @ 320):
#   · MuMu KHÔNG thu nhỏ hình game kiểu size compat (Android báo tỉ lệ 0.56 mà hình vẫn to → tràn viền); game cũ (targetSdk < 24) Android coi là
#     "đổi cỡ được" nên chỉ cắt cửa sổ; giao diện game đặt theo dp → cửa sổ 360 × 220 dp không bao giờ chứa nổi.
#   · Cách chắc trên mọi máy: MỞ LẠI app NGAY TRONG tab của nó SAU KHI cửa sổ đã đúng chỗ + cỡ (win_recreate: về màn chính → am kill — tắt
#     tiến trình, Android GIỮ tab + khung — → mở lại sạch vào đúng tab) → game dựng hình theo đúng cỡ cửa sổ. Tự làm cho app "kiểu cũ"
#     (khai báo không đổi cỡ / targetSdk < 24 — win_kinds đọc resizeMode) khi Thu nhỏ tab · Sắp xếp tab (ô đổi cỡ) · Phóng to tab · Màn ngang
#     rộng. App đổi cỡ thật (Roblox…) KHÔNG bị mở lại; 🖼 Vừa khung mở lại app trên cùng theo cỡ đang có (cửa sổ nhỏ hoặc toàn màn).
#   · Lần đầu thu nhỏ app kiểu cũ trên màn < 600 dp (chưa có tab nhỏ nào): tự bật màn rộng 600 dp TRƯỚC khi mở lại (nhớ mật độ cũ + dấu ":a"
#     = tự bật); phóng to tab nhỏ cuối cùng → tự trả mật độ cũ. Khách tự bấm Màn ngang rộng thì không tự trả.
#   · MuMu bỏ qua khoá xoay (mSupportAutoRotation=false; wm fixed-to-user-rotation cũng không xoay) — màn chỉ xoay khi CÓ CỬA SỔ yêu cầu hướng
#     → app trợ giúp vn.cloudblue.xoay (ROT_*, cài từ chính file này) đặt 1 cửa sổ phủ 1×1 trong suốt yêu cầu màn NGANG → cả màn chính nằm ngang.
#   · Kiểu "không ép đổi cỡ để Android thu nhỏ cả hình" (size compat, bản 23/11b–c đặt cho Android 12L+) — đo 2 máy MuMu thật:
#     Android 12 (sdk 32): cửa sổ kiểu đó bị vẽ LỆCH lên góc trên trái màn (khung tab một nơi, hình một nẻo), không thu hình → khách thấy
#       "game không vừa khung" → BỎ: Android ≤ 12L ÉP MỌI APP đổi cỡ được (force_resizable_activities=1, Android 11+ nhận ngay) + mở lại app
#       kiểu cũ ngay trong tab — đo máy thật: đúng chỗ, đúng cỡ.
#     Android 15 (sdk 35): thu hình ĐÚNG chỗ, đúng cỡ, kéo cửa sổ hình đi theo, game KHÔNG phải mở lại → GIỮ cho Android 13+ (WIN_SCM_SDK = 33):
#       app khai báo không đổi cỡ thì để Android thu hình (không tự mở lại — khách muốn nét hơn thì bấm 🖼 Vừa khung); chỉ app targetSdk < 24
#       (Android coi là đổi cỡ được, không thu hình) mới tự mở lại.
#   · Android 10–12L: thanh tiêu đề cửa sổ do CHÍNH APP vẽ; lần dựng hình ĐẦU app thấy cả cửa sổ, vài mili giây sau mới trừ thanh (42 dp) —
#     trước khi game kịp khởi động bộ vẽ, nên mở lại THẲNG đúng cỡ là game dựng đúng. (Đã thử mẹo "mở lúc cửa sổ thấp hơn 1 thanh rồi kéo về đủ
#     cỡ": tạo thêm 1 lần đổi cỡ MUỘN — đúng thứ game kiểu cũ không chịu được — và làm cửa sổ lệch ô khi Sắp xếp → không dùng.)
#     Giới hạn của Android 11–12L (không sửa từ ngoài được): với app TOÀN MÀN (game), thanh tiêu đề nằm ĐÈ lên mép trên của hình (42 dp) và
#     để 1 dải trống cùng cỡ ở đáy cửa sổ. Kiểu cửa sổ không thanh tiêu đề (multi-window) hình đẹp nhưng NUỐT mọi cú chạm ngoài cửa sổ → không dùng.
#   · `am kill` không ăn (máy ảo Android 12L: 10 giây vẫn sống dù màn đã dừng) → tắt thẳng tiến trình (kill -9, y như am kill làm) — tab vẫn giữ.
# 23/11e · CỬA SỔ NHỎ NẰM ĐÚNG CHỖ (Android 12+) — đo trên máy MuMu Android 12 THẬT sau bản 23/11d: tab thứ 2 bị vẽ ĐÈ lên tab đầu (hình nằm
#   ở góc trên trái màn trong khi Android ghi khung tab ở ô dưới), kéo thanh tiêu đề thì khung đổi mà hình đứng yên, bấm trượt.
#   · Gốc: từ Android 12, bên ĐẶT CHỖ hình của cửa sổ nổi là GIAO DIỆN HỆ THỐNG (SystemUI · WM Shell, FreeformTaskListener) chứ không phải lõi
#     Android. Phần đó chỉ được bật nếu enable_freeform_support = 1 NGAY LÚC giao diện hệ thống khởi động. Máy bật cài đặt đó sau (lần Thu nhỏ
#     tab đầu tiên, hoặc phonectl TUNE sau khi máy đã mở) → lõi Android nhận cửa sổ nổi ngay nhưng không ai đặt chỗ hình: hình đứng nguyên chỗ
#     cũ (chỗ lúc còn toàn màn) cho tới lần khởi động lại máy kế tiếp. (Bản 23/11d tưởng do kiểu size compat — thật ra là lỗi này.)
#   · Sửa: BẬT LẠI GIAO DIỆN HỆ THỐNG 1 lần (tắt tiến trình com.android.systemui, Android tự bật lại sau ~5 giây; app / game KHÔNG tắt, chỉ
#     thanh trạng thái + ảnh nền chớp) — đo máy thật: các tab về đúng ô ngay, kéo thanh tiêu đề hình chạy theo.
#       – máy chưa bật cửa sổ nổi (win_run vừa bật) → bật lại luôn trước khi thu nhỏ;
#       – máy đã bật sẵn → sau khi đặt chỗ, ĐỌC CHỖ THẬT của hình (dumpsys input: khung nhận chạm = nơi hình được vẽ) — lệch khỏi khung tab
#         thì mới bật lại (mỗi lần mở máy tối đa 1 lần — WIN_UI_KEY), máy đúng sẵn thì không đụng gì.
#   · Máy ảo thật (GitHub): Android 12 (sdk 31) lõi Android vẫn tự đặt chỗ → không lỗi; Android 12L (sdk 32 = máy MuMu "Android 12") lỗi y như máy
#     thật; Android 13+ (sdk 35 = máy MuMu Android 15) lõi đặt chỗ đúng nhưng THANH TIÊU ĐỀ của cửa sổ là do giao diện hệ thống vẽ → nó chạy
#     từ trước thì cửa sổ nhỏ KHÔNG CÓ thanh tiêu đề (không kéo, không đóng / phóng to được). Nhận biết: bộ vẽ màn hình có lớp hình của tab
#     ("Task=N#…") mà không có lớp "Decor container of Task=N" / "Caption … of Task=N" → cũng bật lại giao diện hệ thống 1 lần.
#     Android 14 / 15 in tên lớp hình kiểu "RequestedLayerState{Decor container of Task=16#1385 …}" → đọc bằng tìm trong dòng (WIN_DECOR_RX).
#     Đo máy ảo Android 15: giao diện hệ thống vừa bật lại thì dựng NGAY đủ lớp thanh tiêu đề cho cửa sổ đang có nhưng thanh CHƯA hiện, app chưa
#     được chừa chỗ (app vẫn thấy cả cửa sổ) — tới khi tab bị che rồi được đưa lên lại. Tên lớp hình không phân biệt được 2 trạng thái đó →
#     vừa bật lại xong thì LUÔN về màn chính rồi đưa các cửa sổ nổi lên lại đúng thứ tự + chỗ cũ (win_refront; app không tắt, không dựng lại).
#     Lần mở máy này đã bật lại rồi mà tab vẫn thiếu lớp thanh tiêu đề → dời 1 px rồi trả lại (win_nudge), vẫn thiếu → win_refront. Tab đang bị
#     app toàn màn che thì Android không vẽ thanh tiêu đề → không xét. Máy không bao giờ vẽ → nhớ 30 phút, không thử lại mỗi lần bấm.
#   · Vừa HẠ MẬT ĐỘ (máy tự bật màn rộng lúc thu nhỏ game kiểu cũ): thanh trạng thái chưa kịp dựng lại, Android đẩy cửa sổ xuống dưới thanh CŨ
#     và nhớ khung đã yêu cầu — đặt lại y hệt thì bị bỏ qua (máy ảo 12L: lệch 22 px, 8 giây sau vẫn lệch) → win_put: dời 1 px rồi đặt lại tới
#     khi khung thật = khung muốn (≤ 7 lượt).
WIN_FREEFORM, WIN_FULLSCREEN = 5, 1
WIN_UI_SDK = 31                   # từ Android 12: giao diện hệ thống đặt chỗ hình của cửa sổ nổi
WIN_UI_KEY = "cb_win_ui"          # cài đặt Android (global): mã lần mở máy (boot_id) mà máy chủ đã bật lại giao diện hệ thống
WIN_UI_PID_SH = "pidof com.android.systemui 2>/dev/null"
WIN_UI_KILL_SH = ("B=$(cat /proc/sys/kernel/random/boot_id 2>/dev/null); P=$(pidof com.android.systemui 2>/dev/null); "
                  "if [ @F@ != 1 ] && [ -n \"$B\" ] && [ \"$(settings get global " + WIN_UI_KEY + " 2>/dev/null)\" = \"$B\" ]; then echo '#done'; "
                  "elif [ -z \"$P\" ]; then echo '#none'; "
                  "else settings put global " + WIN_UI_KEY + " \"${B:-0}\"; "
                  "kill $P 2>/dev/null || su -c \"kill $P\" 2>/dev/null || su 0 kill $P 2>/dev/null || am force-stop com.android.systemui 2>/dev/null; "
                  "echo \"#kill $P\"; fi")
WIN_FRAME_SH = "dumpsys input 2>/dev/null | grep -E \"name='?[0-9a-f]+ ({p})/\""
WIN_FRAME_RX = re.compile(r"name='?[0-9a-f]+ ([A-Za-z0-9._]+)/.*?\bframe=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]")
WIN_DECOR_SDK = 33                # từ Android 13: thanh tiêu đề cửa sổ nổi do giao diện hệ thống vẽ (lớp hình "Decor container of Task=N")
WIN_DECOR_SH = "dumpsys SurfaceFlinger --list 2>/dev/null | grep -E 'Task=[0-9]+'"
WIN_DECOR_RX = re.compile(r"(?:(Decor container|Caption container|Caption) of )?(?<![A-Za-z])Task=(\d+)(?!\d)")   # dạng Android 13: "Task=16#0" ·
                                  # Android 14 / 15 (đo máy ảo 35): "RequestedLayerState{Decor container of Task=16#1385 parentId=1343 z=20000}"
WIN_SCM_SDK = 33                  # từ bản Android này: Android thu nhỏ CẢ HÌNH app không đổi cỡ (size compat) — máy MuMu Android 15 thật: đúng chỗ, không phải
                                  # mở lại app. Android 12L trở xuống: ép đổi cỡ + mở lại app kiểu cũ (máy MuMu Android 12 thật vẽ kiểu size compat lệch chỗ)
WIN_SCM_KEEP = True               # Android 13+: app khai báo không đổi cỡ → để Android thu hình, KHÔNG tự mở lại (bộ thử đặt False để thử đường mở lại)
WIN_KILL9_SH = "kill -9 {p} 2>/dev/null || su -c 'kill -9 {p}' 2>/dev/null"      # `am kill` không ăn → tắt thẳng tiến trình (adb thường không đủ quyền → su)
WIN_REFIT_SDK = 29                # Android 9: game ép ngang làm màn xoay khi mở lại → cửa sổ lệch, không vừa khung
WIN_CAP_DP = 42                   # thanh tiêu đề cửa sổ nổi cao 42 dp (nút 32 dp + lề 5 dp trên dưới) — đo máy ảo 31 / 35 + máy MuMu Android 12 thật
WIN_STACK_RX = re.compile(r"^\s*(?:Stack|RootTask) id=(-?\d+) bounds=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\] displayId=(-?\d+)")
WIN_TASK_RX = re.compile(r"^\s*taskId=(\d+): (\S+) bounds=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\] userId=(\d+) visible=(\w+)")
WIN_OLD = {0: ("fullscreen", "home"), 1: ("fullscreen", "standard"), 2: ("freeform", "standard"), 3: ("split-screen-primary", "standard"), 4: ("pinned", "standard")}
WIN_STATE_SH = ("getprop ro.build.version.sdk; echo '#S'; am stack list 2>&1; echo '#D'; dumpsys window displays 2>/dev/null | grep -E 'mDisplayId=|cur=[0-9]'; "
                "echo '#W'; wm density 2>/dev/null; echo '#F'; settings get global enable_freeform_support 2>/dev/null; "
                "echo '#R'; settings get global force_resizable_activities 2>/dev/null; settings get global enable_non_resizable_multi_window 2>/dev/null")
WIN_NAMES = {"com.roblox.client": "Roblox"}
WIN_LOCKS, WIN_LOCKS_L = {}, threading.Lock()
WIN_MEMO, WIN_MEMO_OFF = {}, 1800  # {cổng adb của máy: dict nhớ tạm của win_ui_fix} · máy không vẽ thanh tiêu đề: nghỉ thử 30 phút


def win_tasks(text, sdk=99):
    """`am stack list` (Android 9: "Stack id=…", Android 11+: "RootTask id=…") → các tab theo thứ tự TRÊN CÙNG → DƯỚI CÙNG:
       {id, comp, pkg, user, vis, b=(trái, trên, phải, dưới), mode, type, disp, sb=khung của khối}. Trong 1 khối Android in tab dưới trước."""
    res, blk = [], None
    def flush():
        if blk: res.extend(reversed(blk["t"]))
    for line in (text or "").splitlines():
        m = WIN_STACK_RX.match(line)
        if m:
            flush()
            sid = int(m.group(1))
            blk = {"sid": sid, "disp": int(m.group(6)), "sb": tuple(int(m.group(i)) for i in range(2, 6)), "mode": "", "type": "", "t": []}
            if sdk < 28 and sid in WIN_OLD: blk["mode"], blk["type"] = WIN_OLD[sid]        # Android 7/8: chế độ theo số khối
            continue
        if blk is None: continue
        if not blk["mode"]:
            x = re.search(r"\bmWindowingMode=([\w-]+)", line)
            if x: blk["mode"] = x.group(1)
        if not blk["type"]:
            x = re.search(r"\bmActivityType=([\w-]+)", line)
            if x: blk["type"] = x.group(1)
        x = WIN_TASK_RX.match(line)
        if x:
            comp = x.group(2)
            blk["t"].append({"id": int(x.group(1)), "comp": comp, "pkg": comp.split("/")[0], "user": int(x.group(7)), "vis": x.group(8) == "true",
                             "b": tuple(int(x.group(i)) for i in range(3, 7)), "_k": blk})
    flush()
    for t in res:
        k = t.pop("_k"); t.update(mode=k["mode"], type=k["type"], disp=k["disp"], sb=k["sb"], sid=k["sid"])
    return res


def win_geo(dsec, wsec, tasks):
    """Cỡ màn máy lúc này (đã tính xoay ngang / dọc) + chừa thanh trạng thái (trên) / thanh điều hướng (dưới hoặc phải) + cao thanh tiêu đề cửa sổ."""
    W = H = AW = AH = 0; cur = None
    for line in (dsec or "").splitlines():
        m = re.search(r"mDisplayId=(\d+)", line)
        if m: cur = int(m.group(1))
        if cur == 0 and not W:
            c = re.search(r"\bcur=(\d+)x(\d+)", line)
            if c:
                W, H = int(c.group(1)), int(c.group(2))
                a = re.search(r"\bapp=(\d+)x(\d+)", line)
                if a: AW, AH = int(a.group(1)), int(a.group(2))
    if not W:                                                  # dự phòng: khung khối toàn màn (màn chính / app toàn màn) trên màn 0
        for t in tasks:
            l, tp, r, b = t["sb"]
            if t["disp"] == 0 and t["mode"] == "fullscreen" and r - l > 0 and b - tp > 0: W, H = r - l, b - tp; break
    d = re.search(r"Override density:\s*(\d+)", wsec or "") or re.search(r"Physical density:\s*(\d+)", wsec or "")
    dpi = int(d.group(1)) if d else 320
    dp = lambda v: int(round(v * dpi / 160.0))
    W, H = W or 720, H or 1280
    bottom = H - AH if (AH and AH < H and (not AW or AW >= W)) else 0
    right = W - AW if (AW and AW < W and (not AH or AH >= H)) else 0
    # Android không cho cửa sổ nổi nhỏ hơn 220 dp mỗi chiều (default_minimal_size_resizable_task) → tính trước để các ô không đè nhau ngoài ý muốn
    return {"w": W, "h": H, "top": dp(24), "bottom": max(0, bottom), "right": max(0, right), "cap": dp(WIN_CAP_DP), "dpi": dpi, "min": dp(220)}


def win_grid(g, n):
    """Xếp n cửa sổ trong vùng dùng được (tránh thanh trạng thái / điều hướng). Thử mọi số cột: cửa sổ = ô lưới nhưng không nhỏ hơn mức tối thiểu
       của Android (220 dp) — ô nhỏ hơn thì cửa sổ to hơn ô và xếp CHỒNG một phần, dàn đều tới mép (thanh tiêu đề mỗi cửa sổ vẫn lộ ra để bấm).
       Chọn cách cho hình 16:9 (game ngang) trong cửa sổ to nhất, trừ phần bị cửa sổ khác đè. Trả [(trái, trên, phải, dưới)…]."""
    n = max(1, n); AW, AH = g["w"] - g["right"], g["h"] - g["top"] - g["bottom"]; mn = g.get("min", 0)
    best = None
    for cols in range(1, n + 1):
        rows = -(-n // cols); cw, ch = AW // cols, AH // rows
        ww, wh = min(AW, max(cw, mn)), min(AH, max(ch, mn))
        vis = (min(cw, ww) * min(ch, wh)) / float(ww * wh)
        w16 = min(ww, max(1, wh - g["cap"]) * 16 // 9); sc = w16 * (w16 * 9 // 16) * vis * vis
        if best is None or sc > best[0]: best = (sc, cols, rows, ww, wh)
    _, cols, rows, ww, wh = best
    sx = (AW - ww) / float(cols - 1) if cols > 1 else 0; sy = (AH - wh) / float(rows - 1) if rows > 1 else 0
    out_ = []
    for i in range(n):
        r, c = divmod(i, cols); x, y = int(round(c * sx)), g["top"] + int(round(r * sy))
        out_.append((x, y, x + ww, y + wh))
    return out_


def win_overlap(cells):
    return any(_ovl(a, b) for i, a in enumerate(cells) for b in cells[i + 1:])


def _ovl(a, b): return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
def _area(a): return max(0, a[2] - a[0]) * max(0, a[3] - a[1])


def win_slot(g, others):
    """Chỗ cho cửa sổ vừa thu nhỏ: ô (của cách xếp 3 tab, hoặc đủ cho số cửa sổ đang có) ít đè lên cửa sổ khách đã kéo nhất — ô trống thì
       lấy ô trống đầu tiên. KHÔNG dời cửa sổ cũ. (23/11d: lưới 3 thay lưới 4 — cửa sổ đầu to hơn: game mở lại theo đúng cỡ cửa sổ nên cửa
       sổ bé thì hình game bé; màn dọc xếp được 3 tab, màn ngang rộng 4 tab không đè nhau.)"""
    k = len(others); best = None
    for n in sorted({max(3, k + 1), k + 3}):
        for c in win_grid(g, n):
            ov = sum(_ovl(c, o) for o in others)
            if best is None or ov < best[0]: best = (ov, c)
            if ov == 0: return c
    return best[1]


def win_shape(g, c, fixed):
    """23/11d · Cửa sổ cho game KIỂU CŨ (mở lại theo đúng cỡ cửa sổ → cửa sổ méo thì hình game méo): to nhất trong ô c mà PHẦN HÌNH (cửa sổ trừ
       thanh tiêu đề) đúng tỉ lệ 16:9 (game ép ngang) / 9:16 (ép dọc), nằm ở góc trên trái của ô, không nhỏ hơn mức Android cho. App không
       ép hướng → nguyên ô."""
    if fixed not in ("land", "port"): return tuple(c)
    w, h, cap, mn = c[2] - c[0], c[3] - c[1], g["cap"], g.get("min", 0)
    if fixed == "land": cw = min(w, max(1, h - cap) * 16 // 9); ch = cw * 9 // 16
    else: ch = min(max(1, h - cap), w * 16 // 9); cw = ch * 9 // 16
    nw, nh = min(w, max(mn, cw)), min(h, max(mn, ch + cap))
    return (c[0], c[1], c[0] + nw, c[1] + nh)


def win_split(g, fixed=("", "")):
    """23/12h (#14) · ◫ Chia đôi màn hình: xếp 2 app thành 2 nửa kín vùng dùng được (màn dọc: trên / dưới · màn ngang: trái / phải).
       App ép hướng ("land" / "port") giữ đúng tỉ lệ qua win_shape, app kia lấy hết phần còn lại. Không ô nào ra ngoài win_area."""
    x0, y0, x1, y1 = win_area(g)
    AW, AH = max(1, x1 - x0), max(1, y1 - y0)
    mn = g.get("min", 0)
    vert = AH >= AW
    f0 = fixed[0] if len(fixed) > 0 and fixed[0] in ("land", "port") else ""
    f1 = fixed[1] if len(fixed) > 1 and fixed[1] in ("land", "port") else ""
    half = max(mn, (AH if vert else AW) // 2)
    if vert:
        half = min(AH, half)
        h1 = (x0, y0, x1, y0 + half)
        h2 = (x0, max(y0, y1 - half), x1, y1) if (y0 + half > y1 - mn and half == mn) else (x0, y0 + half, x1, y1)
        if not f0 and not f1:
            r1, r2 = h1, h2
        elif f0:
            r1 = win_shape(g, h1, f0)
            rem = (x0, min(r1[3], max(y0, y1 - mn)), x1, y1)
            r2 = win_shape(g, rem, f1) if f1 else rem
        else:
            s2 = win_shape(g, h2, f1)
            w2, ht2 = s2[2] - s2[0], s2[3] - s2[1]
            r2 = (x0, max(y0, y1 - ht2), min(x1, x0 + w2), y1)
            r1 = (x0, y0, x1, min(y1, max(y0 + min(AH, mn), r2[1])))
    else:
        half = min(AW, half)
        h1 = (x0, y0, x0 + half, y1)
        h2 = (max(x0, x1 - half), y0, x1, y1) if (x0 + half > x1 - mn and half == mn) else (x0 + half, y0, x1, y1)
        if not f0 and not f1:
            r1, r2 = h1, h2
        elif f0:
            r1 = win_shape(g, h1, f0)
            rem = (min(r1[2], max(x0, x1 - mn)), y0, x1, y1)
            r2 = win_shape(g, rem, f1) if f1 else rem
        else:
            s2 = win_shape(g, h2, f1)
            w2, ht2 = s2[2] - s2[0], s2[3] - s2[1]
            r2 = (max(x0, x1 - w2), y0, x1, min(y1, y0 + ht2))
            r1 = (x0, y0, min(x1, max(x0 + min(AW, mn), r2[0])), y1)
    return [(int(r[0]), int(r[1]), int(r[2]), int(r[3])) for r in (r1, r2)]


WIN_STEP = 1.25                   # 23/11c: Cửa sổ to hơn / nhỏ hơn — mỗi lần bấm to / nhỏ đi 25 %
WIN_WIDE_SW = 600                 # 23/11c: 🖥 Màn ngang rộng — độ rộng nhỏ nhất 600 dp (màn chính Android xoay ngang được như máy tính bảng)
WIN_SCREEN_SH = "wm size; wm density"
WIN_ROT_SH = "settings get system user_rotation 2>/dev/null"
WIN_PREV_KEY = "cb_win_prev_density"   # cài đặt Android (global): "<mật độ trước khi bật Màn ngang rộng>:<cạnh ngắn>[:a]" → Màn dọc như cũ trả ĐÚNG mật độ đó (":a" = máy tự bật lúc Thu nhỏ tab)
WIN_KIND_SH = "dumpsys activity activities 2>/dev/null | grep -E 'Hist +#[0-9]+: ActivityRecord|[oO]rientation=|resizeMode='"
WIN_KIND_RX = re.compile(r"Hist\s+#(\d+): ActivityRecord\{\S+ u(\d+) (\S+) t(\d+)\}")
WIN_FRESH = "-a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10008000"      # NEW_TASK | CLEAR_TASK: mở lại SẠCH vào đúng tab đang có
WIN_PS_SH = "ps -A -o USER,PID,NAME 2>/dev/null | grep -F ' {p}'"
WIN_AUTOROT_SH = "dumpsys window displays 2>/dev/null | grep -m1 mSupportAutoRotation"
WIN_KILL_TRIES = 12               # số lần thử `am kill` (mỗi lần ~0,8 giây) trước khi coi là app không tắt nền được


def win_kinds(sh, scm=False):
    """{số tab: {"old": app KIỂU CŨ?, "fixed": app ép hướng màn — "land" (ngang) | "port" (dọc) | ""}} theo màn GỐC của mỗi tab (dumpsys
       activity). App kiểu cũ = khai báo không đổi cỡ (UNRESIZEABLE) hoặc targetSdk < 24 (FORCE_RESIZABLE_* — Android "coi như đổi cỡ được")
       → phải MỞ LẠI trong cửa sổ mới vẽ vừa. scm=True (Android 13+ đang để Android thu nhỏ cả hình): app UNRESIZEABLE được Android thu hình
       vừa cửa sổ → KHÔNG tính là kiểu cũ (không tự mở lại) nhưng có thêm "scm": True (23/11e: cửa sổ vẫn phải đúng tỉ lệ hình game — win_shape —
       không thì Android chừa dải ĐEN quanh hình). App khai báo đổi cỡ được (RESIZEABLE…: Roblox, app thường) tự vẽ lại theo cỡ mới. Tab không
       đọc được → không có trong kết quả. Hướng: Android 12 ghi "mOrientation=SCREEN_ORIENTATION_LANDSCAPE", bản cũ ghi số (0 / 6 / 8 / 11 = ngang),
       Android 14+ đổi tên dòng (overrideOrientation= / requestedOrientation=) → nhận mọi dòng "…rientation=" nằm giữa dòng Hist và resizeMode."""
    best, cur = {}, None
    for line in (sh(WIN_KIND_SH, 25) or "").splitlines():
        m = WIN_KIND_RX.search(line)
        if m: cur = [int(m.group(4)), int(m.group(1)), ""]; continue
        if cur is None: continue
        for v in re.findall(r"[A-Za-z]*[oO]rientation=(\S+)", line):
            f = "land" if ("LANDSCAPE" in v or v in ("0", "6", "8", "11")) else "port" if ("PORTRAIT" in v or v in ("1", "7", "9", "12")) else ""
            if f and not cur[2]: cur[2] = f
        m = re.search(r"\bresizeMode=(?:RESIZE_MODE_)?(\w+)", line)
        if m:
            tid, hist, fixed = cur; cur = None; v = m.group(1)
            old = True if v.startswith("FORCE_RESIZ") else (not scm) if v.startswith("UNRESIZ") else False if v.startswith("RESIZ") else None
            if old is not None and (tid not in best or hist < best[tid][0]):
                best[tid] = (hist, dict({"old": old, "fixed": fixed}, **({"scm": True} if scm and v.startswith("UNRESIZ") else {})))
    return {k: v[1] for k, v in best.items()}


def win_pids(sh, pkg, user):
    """pid tiến trình CHÍNH của app (đúng người dùng: bản clone chạy ở người dùng khác, cùng tên gói)."""
    o = sh(WIN_PS_SH.format(p=pkg), 15) or ""
    return [int(m.group(1)) for m in re.finditer(rf"(?m)^\s*u{int(user)}_a\d+\s+(\d+)\s+{re.escape(pkg)}\s*$", o)]


def win_wide_on(sh, c, auto=False):
    """Đặt mật độ cho màn RỘNG ≥ 600 dp, nhớ mật độ cũ (để trả lại). c = win_screen. Máy đã rộng sẵn → không đụng. Trả True nếu vừa đổi mật độ."""
    short = min(c["w"], c["h"]); dens = max(72, min(640, short * 160 // WIN_WIDE_SW))    # làm tròn XUỐNG → luôn ≥ 600 dp (làm tròn gần nhất: màn 640 ra 599 dp)
    if c["density"] <= dens: return False                       # máy đã đặt rộng hơn 600 dp → giữ nguyên mật độ khách chọn
    sh(f"settings put global {WIN_PREV_KEY} {c['density']}:{short}{':a' if auto else ''}; wm density {dens}", 20)
    return True


def win_wide_off(sh, c, only_auto=False):
    """Trả mật độ đã nhớ lúc bật màn rộng + xoá dấu nhớ. Chưa từng bật → không đụng mật độ khách tự chọn ở 📐. only_auto: chỉ trả khi màn
       rộng do MÁY tự bật (dấu ":a"). Trả True nếu vừa đổi mật độ."""
    m = re.match(r"(\d+):(\d+)(:a)?$", (sh(f"settings get global {WIN_PREV_KEY} 2>/dev/null", 10) or "").strip())
    if not m or (only_auto and not m.group(3)): return False
    dens = int(m.group(1)); dc = f"settings delete global {WIN_PREV_KEY} >/dev/null 2>&1; true"
    ch = int(m.group(2)) == min(c["w"], c["h"]) and 72 <= dens <= 640 and dens != c["density"]      # máy đổi độ phân giải sau đó → mật độ cũ hết đúng
    if ch: dc = ("wm density reset" if dens == c["physical"] and not c["size_override"] else f"wm density {dens}") + "; " + dc
    sh(dc, 20)
    return ch


def win_scale(g, b, f):
    """Cửa sổ to hơn (f > 1) / nhỏ hơn (f < 1): mỗi chiều to / nhỏ theo f, kẹp trong [cỡ nhỏ nhất Android cho (220 dp), vùng dùng được của
       màn] — chiều nào chạm mức thì đứng ở mức đó, chiều kia vẫn đổi tiếp. Giữ góc trên trái rồi dời vào màn nếu lòi ra."""
    a = win_area(g); w, h = b[2] - b[0], b[3] - b[1]
    if w <= 0 or h <= 0: return tuple(b)
    aw, ah = a[2] - a[0], a[3] - a[1]; mn = g.get("min", 0)
    nw = max(min(mn, aw), min(aw, int(round(w * f)))); nh = max(min(mn, ah), min(ah, int(round(h * f))))
    return win_fit(g, (b[0], b[1], b[0] + nw, b[1] + nh))


def win_screen(sh):
    """Cỡ màn + mật độ (như ô 📐 Độ rộng nhỏ nhất): {w, h, density, default, size_override, sw}. default = mật độ khi "Trả về mặc định"
       (máy đã đổi độ phân giải bằng phonectl liveres → mật độ theo cỡ mới, KHÔNG phải mật độ lúc tạo máy). Không đọc được → None."""
    o = sh(WIN_SCREEN_SH, 15) or ""
    size = {k: (int(a), int(b)) for k, a, b in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", o)}
    den = {k: int(v) for k, v in re.findall(r"(Physical|Override) density:\s*(\d+)", o)}
    w, h = size.get("Override") or size.get("Physical") or (0, 0)
    pd = den.get("Physical") or 0; d = den.get("Override") or pd; short = min(w, h)
    if not d or not short: return None
    dd = max(160, min(640, round(short / 2.25))) if "Override" in size else pd
    return {"w": w, "h": h, "density": d, "physical": pd, "default": dd, "size_override": "Override" in size, "sw": short * 160 // d}


def win_rot_lock(sh, rot, sleep=time.sleep, tries=12, limit=7.0):
    """Khoá hướng màn (0 dọc · 1 ngang) rồi chờ màn xoay xong. Vừa đổi mật độ thì giao diện hệ thống của Android dựng lại thanh điều hướng và
       có bản (Android 15 thật) TỰ đặt khoá xoay về hướng màn ĐANG hiện → mất khoá vừa đặt, màn chính không bao giờ xoay → đọc lại khoá mỗi
       nhịp, bị trả thì khoá lại (tối đa 3 lần). Đúng hướng 2 nhịp liền mới coi là xong. Trả (trạng thái máy, màn đã đúng hướng chưa)."""
    cmd = (f"settings put system accelerometer_rotation 0; settings put system user_rotation {rot}; "
           f"wm user-rotation lock {rot} >/dev/null 2>&1; true")
    ok = lambda s: bool(s) and s["ok"] and (s["geo"]["w"] > s["geo"]["h"]) == (rot == 1)
    sh(cmd, 20); st, good, again, t0 = None, 0, 0, time.time()
    for _ in range(tries):
        sleep(0.5); st = win_state(sh)
        v = (sh(WIN_ROT_SH, 10) or "").strip()
        if v in ("0", "1", "2", "3") and v != str(rot) and again < 3:
            again += 1; good = 0; sh(cmd, 20); continue
        good = good + 1 if ok(st) else 0
        if good >= 2 or time.time() - t0 > limit: break
    return st, ok(st)


def win_rbx(t):
    """28/12 · #100 — game họ Roblox (Roblox, Roblox VNG, bản nhân bằng App Cloner: tên gói lạ nhưng màn com.roblox.client.*): KHÔNG BAO GIỜ
       tự tắt-mở lại tab (win_recreate) khi thu nhỏ / xếp / chia đôi / phóng to và không mời 🖼 Vừa khung — mở lại = mất ván, khách tưởng « văng tab ».
       Khách vẫn tự bấm Mở lại vừa khung được (web hỏi xác nhận trước)."""
    p = str(t.get("pkg") or ""); c = str(t.get("comp") or "")
    cls = c.split("/", 1)[1] if "/" in c else ""
    return p.startswith("com.roblox.") or cls.startswith("com.roblox.")


def win_name(t):
    n = WIN_NAMES.get(t["pkg"]) or t["pkg"].split(".")[-1][:24]
    return n + (" (bản clone)" if t.get("user") else "")


def win_launch(sh, t, mode, sdk, task=False):
    """Mở lại đúng tab đó (như bấm biểu tượng: chỉ đưa lên, không mở màn mới) ở chế độ cửa sổ nhỏ / toàn màn, trên màn chính (màn 0).
       task=True: chỉ thẳng SỐ TAB (--task, như bấm tab trong màn Gần đây) — Android 10/11 chỉ đổi chế độ tab đang chạy theo đường này."""
    wm = f"--windowingMode {mode} " if sdk >= 28 else f"--stack {2 if mode == WIN_FREEFORM else 1} "
    tk = f"--task {int(t['id'])} " if task else ""
    return sh(f"am start --user {int(t['user'])} {'--display 0 ' if sdk >= 29 else ''}{tk}{wm}{AS_ICON} -n {shlex.quote(t['comp'])} 2>&1", 25)


def win_ways(sdk):
    """Thứ tự cách đổi chế độ 1 tab ĐANG CHẠY (app không khởi động lại): Android 12+ mở lại tab là đổi; Android 10/11 mở lại thường chỉ đưa
       tab lên (không đổi) → chỉ thẳng số tab; Android 7–9 mở lại thường được với app đổi cỡ được (game: chuyển khối, xem win_move_p)."""
    if sdk >= 31: return (False, True)
    if sdk >= 29: return (True,)
    return (False,)


def win_state(sh):
    o = sh(WIN_STATE_SH, 25)
    sec, k = {"": []}, ""
    for line in o.splitlines():
        if line.strip() in ("#S", "#D", "#W", "#F", "#R"): k = line.strip()[1]; sec[k] = []; continue
        sec.setdefault(k, []).append(line)
    j = lambda x: "\n".join(sec.get(x) or [])
    try: sdk = int((sec[""] or ["0"])[0].strip() or 0)
    except ValueError: sdk = 0
    tasks = win_tasks(j("S"), sdk)
    r = [x.strip() for x in (sec.get("R") or []) if x.strip()] + ["", ""]
    return {"sdk": sdk, "tasks": tasks, "geo": win_geo(j("D"), j("W"), tasks), "free": j("F").strip() == "1",
            "force": r[0], "nonres": r[1], "ok": bool(tasks) or bool(WIN_STACK_RX.search(j("S")))}


def win_conf_sh(sdk):
    """Cài đặt cửa sổ nổi theo bản Android (như phonectl TUNE). Android 13+ (WIN_SCM_SDK): không ép đổi cỡ + cho app không đổi cỡ vào cửa sổ →
       Android thu nhỏ CẢ HÌNH app đó vừa cửa sổ (máy MuMu Android 15 thật: đúng chỗ, app không phải mở lại). Android 12L trở xuống: ÉP MỌI
       APP đổi cỡ được — 23/11d: máy MuMu Android 12 thật vẽ cửa sổ kiểu size compat lệch lên góc trên trái màn (bản 23/11b–c đặt cho 12L)."""
    if sdk >= WIN_SCM_SDK:
        return ("settings put global enable_freeform_support 1; settings put global enable_sizecompat_freeform 1; "
                "settings put global force_resizable_activities 0; settings put global enable_non_resizable_multi_window 1")
    return "settings put global enable_freeform_support 1; settings put global force_resizable_activities 1"


def win_conf_ok(st):
    if not st["free"]: return False
    if st["sdk"] >= WIN_SCM_SDK: return st.get("force") == "0" and st.get("nonres") == "1"
    return st.get("force") == "1"


def win_front(sh, t, sdk):
    """Đưa tab nhỏ (đã là cửa sổ nổi) lên trên cùng: `am task focus` chỉ đưa tab lên — KHÔNG gửi lệnh mở cho app (game không nhận lệnh lạ,
       không bao giờ mở thêm màn mới). Android cũ / lệnh không nhận → mở lại như bấm biểu tượng (cách cũ)."""
    if sdk >= 28:
        o = sh(f"am task focus {int(t['id'])} 2>&1", 15)
        if not re.search(r"(?i)unknown|error|exception|usage|not found|invalid", o or ""): return True
    win_launch(sh, t, WIN_FREEFORM, sdk)
    return False


def win_std(st, mode):
    return [t for t in st["tasks"] if t["disp"] == 0 and t["type"] in ("standard", "") and t["mode"] == mode]


def win_wait(sh, tid, mode, sdk, tries=8):
    for _ in range(tries):
        time.sleep(0.5)
        t = next((x for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["id"] == tid), None)
        if t and t["mode"] == mode: return t
    return None


def win_settle(sh, sleep=time.sleep, tries=4):
    """Đọc lại máy sau khi đổi: app ÉP NGANG vừa thành cửa sổ / vừa về màn chính → màn xoay về hướng của màn chính sau giây lát (Android 9
       xoay luôn chỗ các cửa sổ nổi theo màn). Phải tính / trả chỗ cửa sổ theo hướng MỚI (theo hướng cũ → cửa sổ lệch / ra ngoài màn)."""
    key = lambda s: (s["geo"]["w"], s["geo"]["h"], tuple((t["id"], t["b"]) for t in win_std(s, "freeform")))
    sleep(0.6); st = win_state(sh)
    for _ in range(tries):
        sleep(0.4); st2 = win_state(sh)
        if key(st2) == key(st): return st2
        st = st2
    return st


def win_turned(sh, st, sleep=time.sleep, n=3):
    """Màn còn NGANG sau khi đổi: có máy xoay về dọc (theo màn chính) chậm vài giây → chờ thêm chút; xoay thật thì trả trạng thái mới để
       tính lại chỗ cửa sổ theo hướng mới (tính theo hướng cũ → cửa sổ ra ngoài màn). Màn dọc / vẫn ngang → None."""
    if st["geo"]["w"] <= st["geo"]["h"]: return None
    for _ in range(n):
        sleep(0.5); s = win_state(sh)
        if (s["geo"]["w"], s["geo"]["h"]) != (st["geo"]["w"], st["geo"]["h"]): return win_settle(sh, sleep)
    return None


def win_area(g):
    return (0, g["top"], g["w"] - g["right"], g["h"] - g["bottom"])


def win_fit(g, b):
    """Dời cửa sổ (giữ cỡ) vào vùng dùng được của màn. Android 10/11: game ngang toàn màn làm màn xoay → cửa sổ sát mép bị đẩy xuống dưới
       thanh trạng thái → xoay về dọc thì lệch ra ngoài mép trái (VD -48), mà am task resize không nhận số âm."""
    a = win_area(g); w, h = b[2] - b[0], b[3] - b[1]
    x = max(a[0], min(b[0], a[2] - w)); y = max(a[1], min(b[1], a[3] - h))
    return (x, y, x + w, y + h)


def win_move_p(sh, t, sdk, sleep=time.sleep):
    """Android 7–10: app khai báo KHÔNG đổi cỡ (nhiều game) không mở thẳng vào cửa sổ nổi được (Android 9 chỉ xét khai báo của app, bỏ qua
       force_resizable; Android 10 không đổi chế độ tab đang chạy) → chuyển NGUYÊN TAB sang khối cửa sổ nổi (am stack move-task, app không
       khởi động lại). Chưa có khối cửa sổ nổi → mở tạm Cài đặt ở cửa sổ nổi để Android tạo khối, chuyển xong thì đóng Cài đặt.
       30/12r4 · #133 · Android 10: chỉ app TRÊN CÙNG của mỗi khối được chạy → chuyển vào khối của tab nhỏ khác là 2 tab thay nhau ĐỨNG HÌNH.
       Nay mỗi tab 1 khối riêng (realtools.win_tach_move), không bao giờ dùng chung khối có sẵn."""
    if sdk == 29 and hasattr(realtools, "win_tach_move"):
        now = next((x for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["id"] == t["id"]), None)
        if now and now["mode"] == "freeform": return now       # máy bận: lệnh thu nhỏ trước đó vừa ăn muộn → tab đã có khối riêng
        if t["pkg"] != realtools.WIN_TACH_APP: realtools.win_tach_move(sh, [t["id"]])
        return win_wait(sh, t["id"], "freeform", sdk, tries=6)
    free = lambda: next((x["sid"] for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["mode"] == "freeform" and x["disp"] == 0), None)
    sid, helper = free(), False
    if sid is None:
        wm = f"--windowingMode {WIN_FREEFORM}" if sdk >= 28 else "--stack 2"
        sh(f"am start {wm} -a android.settings.SETTINGS 2>&1", 20); sleep(1.0); helper = True
        sid = free()
    if sid is None: return None
    sh(f"am stack move-task {int(t['id'])} {int(sid)} true 2>&1", 15)
    if helper: sh("am force-stop com.android.settings", 15)
    return win_wait(sh, t["id"], "freeform", sdk, tries=6)


def win_own(sh):
    """30/12r4 · #133: sau mỗi việc xếp tab trên máy thật Android 10 — còn 2 tab chung 1 khối thì tách ra (tab chung khối thay nhau đứng hình)."""
    if not hasattr(realtools, "win_tach"): return None
    try:
        r = realtools.win_tach(sh)
        if r: log("tách tab chung ngăn", r)
        return r
    except Exception as e:
        log("tách tab chung ngăn lỗi", str(e)[:200]); return None


def win_to(sh, t, mode, sdk, sleep=time.sleep, back=None):
    """Đổi tab t sang cửa sổ nổi / toàn màn, app vẫn chạy (game không thoát). Thử lần lượt các cách hợp bản Android (win_ways); thu nhỏ trên
       Android 7–10 còn cách chuyển nguyên tab sang khối cửa sổ nổi. Android 9–11 chỉ đổi được tab KHÔNG ở trên cùng mà lần thử hỏng vẫn đưa
       t lên trên cùng → back() (về màn chính + đưa các cửa sổ khác lên lại) trước mỗi lần thử sau. Trả tab sau khi đổi, hoặc None."""
    name, n = ("freeform" if mode == WIN_FREEFORM else "fullscreen"), [0]

    def go(task):
        if n[0] and back and sdk < 31: back()
        n[0] += 1
        win_launch(sh, t, mode, sdk, task)
        return win_wait(sh, t["id"], name, sdk, tries=6)
    for task in win_ways(sdk):
        d = go(task)
        if d: return d
    if mode == WIN_FREEFORM and sdk < 30:
        d = win_move_p(sh, t, sdk, sleep)
        if d: return d
    return go(True) if sdk < 29 else None                       # Android 7–9: cuối cùng thử chỉ thẳng số tab



def win_frames(sh, pkgs):
    """{tên gói: [khung THẬT trên màn của các cửa sổ ĐANG HIỆN của app đó]} — đọc ở dumpsys input: khung Android nhận chạm = nơi hình đang
       được vẽ (Android 12+ lấy từ bộ vẽ màn hình, không phải từ sổ ghi khung tab). Máy không cho đọc / không có cửa sổ → không có trong kết quả."""
    pk = sorted({p for p in pkgs if re.fullmatch(r"[A-Za-z0-9._]+", p or "")})
    if not pk: return {}
    res = {}
    for line in (sh(WIN_FRAME_SH.format(p="|".join(x.replace(".", "\\.") for x in pk)), 20) or "").splitlines():
        if "visible=false" in line or "NOT_VISIBLE" in line: continue
        m = WIN_FRAME_RX.search(line)
        if m: res.setdefault(m.group(1), []).append(tuple(int(v) for v in m.groups()[1:]))
    return res


def win_seen(sh, tabs, sleep=time.sleep, tries=5):
    """Hình của các tab đã nằm ĐÚNG khung chưa. tabs = [(tab, khung)…]. True: mọi tab đọc được đều đúng chỗ · False: có tab mà hình nằm ngoài
       khung của nó (chờ ~2 giây vẫn vậy) · None: máy không cho đọc tab nào → không kết luận. "Đúng chỗ" = góc trên trái của hình nằm trong
       khung tab (app được Android thu hình / chừa viền thì hình nằm lọt trong khung, không tính là lệch)."""
    ok = lambda f, b: b[0] - 4 <= f[0] < b[2] and b[1] - 4 <= f[1] < b[3]
    seen = None
    for i in range(tries):
        fr = win_frames(sh, [t["pkg"] for t, _ in tabs]); bad = False; seen = None
        for t, b in tabs:
            f = fr.get(t["pkg"])
            if not f: continue
            seen = True
            if not any(ok(x, b) for x in f): bad = True
        if seen and not bad: return True
        if i < tries - 1: sleep(0.4)
    return False if seen else None


def win_decor(sh, tabs, sleep=time.sleep, tries=5):
    """Android 13+: các tab (cửa sổ nổi) đã có THANH TIÊU ĐỀ do giao diện hệ thống vẽ chưa — đọc tên lớp hình ở bộ vẽ màn hình
       (dumpsys SurfaceFlinger --list): "Task=N#…" là hình của tab, "Decor container of Task=N" / "Caption … of Task=N" là thanh tiêu đề.
       True: có tab đã có thanh tiêu đề (giao diện hệ thống đang lo cửa sổ nổi) · False: thấy hình của tab mà KHÔNG tab nào có thanh tiêu đề
       (chờ ~2 giây vẫn vậy) · None: máy không cho đọc / không thấy hình của tab nào → không kết luận."""
    ids = {int(t["id"]) for t, _ in tabs}; seen = None
    for i in range(tries):
        have, dec = win_decor_ids(sh, ids)
        if dec: return True
        seen = bool(have)
        if i < tries - 1: sleep(0.4)
    return False if seen else None


def win_decor_ids(sh, ids):
    """(các tab thấy hình, các tab đã có thanh tiêu đề) trong số ids — theo tên lớp hình của bộ vẽ màn hình."""
    have, dec = set(), set()
    for line in (sh(WIN_DECOR_SH, 20) or "").splitlines():
        for m in WIN_DECOR_RX.finditer(line):
            if int(m.group(2)) in ids: (dec if m.group(1) else have).add(int(m.group(2)))
    return have, dec


def win_nudge(sh, tabs):
    """Dời từng tab 1 px rồi trả lại đúng khung (chỉ đổi CHỖ, không đổi cỡ → app không bị dựng lại). Dùng khi: · Android 13+ vừa bật lại giao
       diện hệ thống — nó chỉ vẽ thanh tiêu đề cho tab lúc tab "đổi" (mở / lên trên / đổi khung) · Android nhớ khung đã YÊU CẦU, yêu cầu lại đúng
       khung đó thì bỏ qua → muốn Android tính lại chỗ thì phải yêu cầu 1 khung khác trước. tabs = [(tab, khung)…]."""
    for t, b in tabs:
        i = int(t["id"])
        sh(f"am task resize {i} {b[0]} {b[1] + 1} {b[2]} {b[3] + 1} 2>&1", 15)
        sh(f"am task resize {i} {b[0]} {b[1]} {b[2]} {b[3]} 2>&1", 15)


def win_put(sh, tabs, sdk, sleep=time.sleep, tries=7):
    """Các tab (b = khung MUỐN) đã nằm ĐÚNG khung chưa — chưa thì dời 1 px rồi đặt lại, tới khi đúng (tối đa ~5 giây). Việc này cần ngay sau khi
       ĐỔI MẬT ĐỘ (đo máy ảo Android 12L): thanh trạng thái chưa kịp dựng lại theo mật độ mới, Android đẩy cửa sổ xuống dưới thanh CŨ (cao hơn)
       rồi giữ luôn chỗ lệch đó — đặt lại đúng khung cũ thì Android bỏ qua vì "đã yêu cầu rồi". Chỉ sửa khi khung thật lệch CHỖ mà đúng CỠ."""
    size = lambda b: (b[2] - b[0], b[3] - b[1])
    for i in range(tries):
        now = {x["id"]: tuple(x["b"]) for x in win_tasks(sh("am stack list 2>&1", 15), sdk)}
        off = [(t, tuple(t["b"])) for t in tabs if t["id"] in now and now[t["id"]] != tuple(t["b"]) and size(now[t["id"]]) == size(t["b"])]
        if not off: return True
        if i: sleep(0.6)
        win_nudge(sh, off)
    return False


def win_ui_restart(sh, sleep=time.sleep, force=False):
    """Bật lại GIAO DIỆN HỆ THỐNG (SystemUI) của máy: tắt tiến trình, Android tự bật lại sau vài giây — app / game đang chạy KHÔNG tắt, chỉ thanh
       trạng thái + ảnh nền chớp. Mỗi lần mở máy tối đa 1 lần (WIN_UI_KEY nhớ mã lần mở máy) trừ khi force. Trả True: đã bật lại + đã lên ·
       None: lần mở máy này đã bật lại rồi (không làm nữa) · False: máy không có / không bật lại được."""
    o = sh(WIN_UI_KILL_SH.replace("@F@", "1" if force else "0"), 25) or ""
    m = re.search(r"#kill((?: \d+)+)", o)
    if not m: return None if "#done" in o else False
    old = set(m.group(1).split())
    for i in range(40):                                         # tới ~20 giây
        sleep(0.5); now = (sh(WIN_UI_PID_SH, 10) or "").split()
        if now and all(x.isdigit() for x in now) and not (set(now) & old): break
        if i in (14, 28) and not now: sh("am startservice --user 0 -n com.android.systemui/.SystemUIService >/dev/null 2>&1", 15)
    else: return False
    sleep(2.0)                                                  # giao diện hệ thống đăng ký lại với Android + nhận danh sách tab
    return True


def win_refront(sh, sdk, sleep=time.sleep):
    """Về màn chính rồi đưa MỌI cửa sổ nổi đang hiện lên lại từ dưới lên — đúng thứ tự + đúng chỗ cũ (app không tắt, không dựng lại).
       Android 13+ (đo máy ảo Android 15): giao diện hệ thống vừa bật lại thì dựng khung thanh tiêu đề cho cửa sổ đang có nhưng CHƯA hiện /
       chưa chừa chỗ cho app; tab bị che rồi được đưa lên lại thì thanh tiêu đề mới hiện đủ. Trả số cửa sổ đã đưa lên."""
    ws = [x for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["disp"] == 0 and x["mode"] == "freeform" and x["type"] in ("standard", "") and x["vis"]]
    if not ws: return 0
    sh("input keyevent 3", 10); sleep(0.8)
    for w in reversed(ws):
        win_front(sh, w, sdk); sh(f"am task resize {int(w['id'])} {w['b'][0]} {w['b'][1]} {w['b'][2]} {w['b'][3]} 2>&1", 15)
    sleep(0.6)
    return len(ws)


def win_ui_fix(sh, sdk, tabs, sleep=time.sleep, tries=5, memo=None):
    """23/11e · Android 12+: giao diện hệ thống chạy từ trước khi máy bật cửa sổ nổi → Android 12L: hình của tab không nằm ở khung tab ·
       Android 13+: cửa sổ không có thanh tiêu đề → bật lại giao diện hệ thống 1 lần (mỗi lần mở máy) rồi chờ nó nhận lại các cửa sổ. Android 13+
       vừa bật lại xong còn phải đưa các cửa sổ nổi lên lại (win_refront) thì thanh tiêu đề mới hiện đủ. Lần mở máy này đã bật lại rồi mà tab
       vẫn thiếu lớp thanh tiêu đề → dời tab 1 px rồi trả lại; vẫn thiếu → đưa các cửa sổ lên lại.
       Trả True nếu vừa bật lại. tries: số lần đọc trước khi kết luận lệch (giao diện hệ thống vừa được bật lại trong chính lượt này thì chờ lâu
       hơn — nó còn đang nhận lại danh sách tab). memo: dict của máy này (cpapi giữ trong bộ nhớ) — máy mà bật lại + 2 cách trên rồi VẪN không
       có thanh tiêu đề (bản Android không vẽ) thì ghi giờ vào "off": 30 phút tới các lượt sau không chờ / không dời nữa."""
    tabs = [(t, tuple(b)) for t, b in tabs if t and b]
    if sdk < WIN_UI_SDK or not tabs: return False
    if sdk < WIN_DECOR_SDK:                                     # Android 12 / 12L: hình lệch khung
        if win_seen(sh, tabs, sleep, tries) is not False or not win_ui_restart(sh, sleep): return False
        win_seen(sh, tabs, sleep, tries=25)                     # chờ giao diện hệ thống nhận lại + đặt chỗ các cửa sổ (tới ~10 giây)
        return True
    if memo is not None and time.time() - (memo.get("off") or 0) < WIN_MEMO_OFF: return False       # Android 13+: thiếu thanh tiêu đề
    if win_decor(sh, tabs, sleep, tries) is not False: return False
    vis = {x["id"] for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["vis"] and x["mode"] == "freeform"}
    tabs = [(t, b) for t, b in tabs if t["id"] in vis]          # tab đang bị app toàn màn che thì Android không vẽ thanh tiêu đề cho nó → không xét
    if not tabs or win_decor(sh, tabs, sleep, 2) is not False: return False
    r = win_ui_restart(sh, sleep)
    if r is False: return False
    ids = {int(t["id"]) for t, _ in tabs}
    def lacks():                                                # các tab thấy hình mà chưa có lớp thanh tiêu đề
        have, dec = win_decor_ids(sh, ids)
        return [(t, b) for t, b in tabs if int(t["id"]) in have and int(t["id"]) not in dec]
    def wait(n):                                                # chờ lớp thanh tiêu đề của các tab hiện ra (n × 0,4 giây); True nếu đủ
        for _i in range(n):
            if not lacks(): return True
            sleep(0.4)
        return False
    if r:                                                       # VỪA bật lại: chờ nó dựng lại khung thanh tiêu đề (tới ~8 giây) rồi đưa các cửa sổ lên lại
        wait(20); win_refront(sh, sdk, sleep)
        if not wait(12) and memo is not None: memo["off"] = time.time()
        return True
    todo = lacks()                                              # đã bật lại từ trước (lần mở máy này) mà tab vẫn thiếu lớp thanh tiêu đề
    if todo:
        win_nudge(sh, todo)                                     # cách 1: dời 1 px rồi trả lại (tab "đổi khung")
        if not wait(12):
            win_refront(sh, sdk, sleep)                         # cách 2: về màn chính rồi đưa các cửa sổ nổi lên lại
            if not wait(12) and memo is not None: memo["off"] = time.time()   # vẫn không có → máy này không vẽ thanh tiêu đề: nghỉ 30 phút
    return False


WIN_KEEP_SH = ("cmd deviceidle whitelist +{p} >/dev/null 2>&1; am set-standby-bucket --user {u} {p} active >/dev/null 2>&1; "
               "cmd appops set --user {u} {p} RUN_ANY_IN_BACKGROUND allow >/dev/null 2>&1; cmd appops set --user {u} {p} RUN_IN_BACKGROUND allow >/dev/null 2>&1; "
               "am set-inactive --user {u} {p} false >/dev/null 2>&1")


def win_keep(sh, tabs):
    """Tab nhỏ CHẠY NỀN ỔN ĐỊNH: khách mở app khác đè lên thì tab nhỏ nằm dưới (Android dừng vẽ) — app của tab không bị Android xếp vào nhóm
       hạn chế / tiết kiệm pin / cắt chạy nền (miễn tối ưu pin, nhóm "đang dùng"). Áp cho từng app (cả bản clone) mỗi lần thu nhỏ / sắp xếp."""
    cmds = [WIN_KEEP_SH.format(p=p, u=u) for p, u in sorted({(t["pkg"], int(t["user"])) for t in tabs}) if re.fullmatch(r"[A-Za-z0-9._]+", p)]
    if cmds: sh("; ".join(cmds), 30)


def win_recreate(sh, tabs, sdk, sleep=time.sleep, order=(), mode=WIN_FREEFORM, mid=None):
    """23/11d · MỞ LẠI app của các tab NGAY TRONG tab của nó (giữ chỗ + cỡ cửa sổ) → app dựng hình theo đúng cỡ đang có (đo trên MuMu thật:
       tab giữ nguyên số + khung, game hiện đủ trong cửa sổ). Về màn chính (`am kill` chỉ tắt được app nền) → `am kill` từng app (tắt tiến
       trình; Android GIỮ tab + khung) → mid(các tab đã tắt): việc làm lúc app đã tắt (đổi mật độ…), trả {số tab: khung mới} nếu cần đổi chỗ
       → đưa các cửa sổ lên lại TỪ DƯỚI LÊN (thứ tự trên → dưới như cũ): tab đã tắt thì đặt khung rồi mở SẠCH vào đúng tab (CLEAR_TASK),
       tab khác / tab không tắt được thì chỉ đưa lên đúng chỗ cũ.
       tabs: các tab cần mở lại · order: MỌI cửa sổ nổi theo thứ tự trên → dưới (tab cần mở lại không có trong đó → lên trên cùng) · mode: cửa
       sổ nổi / toàn màn. Trả {số tab cũ: tab sau khi mở lại} — tab không có trong kết quả = app KHÔNG tắt nền được (đang giữ dịch vụ chạy
       nổi…, app đó chưa bị đụng) hoặc chưa lên lại."""
    okn = lambda t: bool(re.fullmatch(r"[A-Za-z0-9._]+", t["pkg"]) and re.fullmatch(r"[A-Za-z0-9._]+/[A-Za-z0-9._$]+", t["comp"]))
    tabs = [t for t in tabs if okn(t)]
    if not tabs: return {}
    resize = lambda t, r: sh(f"am task resize {int(t['id'])} {r[0]} {r[1]} {r[2]} {r[3]} 2>&1", 15)
    sh("input keyevent 3", 10); sleep(0.8)
    alive, stuck = list(tabs), []
    for i in range(WIN_KILL_TRIES):                             # `am kill` chỉ tắt được khi màn của app đã DỪNG hẳn — máy nhanh ~1 giây sau khi về màn
        sh("; ".join(f"am kill --user {int(t['user'])} {t['pkg']}" for t in alive) + " 2>&1", 20); sleep(0.3)      # chính, máy chậm tới ~10 giây
        alive = [t for t in alive if win_pids(sh, t["pkg"], t["user"])]
        if i == 2:                                              # app đang giữ dịch vụ chạy nổi (nhạc, tải…) thì không bao giờ tắt nền được → thôi chờ app đó
            fg = [t for t in alive if "isForeground=true" in (sh(f"dumpsys activity services {t['pkg']} 2>/dev/null | grep -m1 isForeground=true", 20) or "")]
            stuck += fg; alive = [t for t in alive if not any(t is x for x in fg)]
        if not alive: break
        sleep(0.5)
    if alive:                                                   # màn của app đã dừng ~10 giây mà `am kill` vẫn không ăn (máy ảo Android 12L) → tắt thẳng
        for t in alive:                                         # tiến trình, y như am kill làm; Android vẫn giữ tab + khung vì màn đã lưu trạng thái
            pids = win_pids(sh, t["pkg"], t["user"])
            if pids: sh(WIN_KILL9_SH.format(p=" ".join(str(int(x)) for x in pids)), 15)
        sleep(0.6); alive = [t for t in alive if win_pids(sh, t["pkg"], t["user"])]
    live = {t["id"] for t in alive + stuck}
    dead = [t for t in tabs if t["id"] not in live]
    moved = (mid(dead) if (mid and dead) else None) or {}
    order = list(order); extra = [t for t in tabs if t["id"] not in {w["id"] for w in order}]; busy = False
    for w in list(reversed(order)) + list(reversed(extra)):     # từ dưới lên: cái đưa lên sau nằm trên
        t = next((x for x in tabs if x["id"] == w["id"]), None)
        if t is not None and t["id"] not in live:               # app đã tắt → đặt khung (tab vẫn còn) rồi mở lại sạch vào đúng tab
            if mode == WIN_FREEFORM: resize(t, tuple(moved.get(t["id"]) or t["b"]))
            if busy: sleep(0.6); busy = False                   # vừa đưa cửa sổ khác lên → chờ giao diện hệ thống xử lý xong rồi mới mở app (Android 13+ vẽ
            sh(f"am start --user {int(t['user'])} --display 0 --windowingMode {mode} {WIN_FRESH} -n {shlex.quote(t['comp'])} 2>&1", 25)      # thanh tiêu đề ở đó)
        elif t is not None and mode != WIN_FREEFORM: win_launch(sh, t, mode, sdk)      # không tắt được → đưa lên lại như cũ
        else: win_front(sh, w, sdk); resize(w, w["b"]); busy = True
    res = {}
    for _ in range(14):
        if len(res) == len(dead): break
        sleep(0.5); now = win_tasks(sh("am stack list 2>&1", 15), sdk)
        for t in dead:
            if t["id"] in res: continue
            d = next((x for x in now if x["comp"] == t["comp"] and x["user"] == t["user"] and x["disp"] == 0), None)
            if d and win_pids(sh, t["pkg"], t["user"]): res[t["id"]] = d
    if mode == WIN_FREEFORM:
        for t in dead:
            d = res.get(t["id"])
            if not d: continue
            b = tuple(moved.get(t["id"]) or t["b"])
            if d["mode"] != "freeform": d = win_to(sh, d, WIN_FREEFORM, sdk, sleep)       # hiếm: Android mở lại thành toàn màn → đưa về cửa sổ
            if not d: res.pop(t["id"]); continue
            if tuple(d["b"]) != b: resize(d, b)
            res[t["id"]] = dict(d, b=b)
        hot = [res[t["id"]] for t in dead if t["id"] in res and moved.get(t["id"])]
        if hot: win_put(sh, hot, sdk, sleep)                    # 23/11e: mid vừa đổi mật độ → Android còn tính theo thanh trạng thái cũ, đẩy cửa sổ lệch → đặt lại tới khi đúng
    return res


# ---- 23/11d · XOAY MÀN THẬT: app trợ giúp đặt 1 cửa sổ phủ 1×1 trong suốt YÊU CẦU màn ngang (máy MuMu bỏ qua khoá xoay của Android) ----
ROT_PKG, ROT_SVC, ROT_VER = "vn.cloudblue.xoay", "vn.cloudblue.xoay/.Svc", 1
ROT_APK_FILE = os.path.join(HOME, "cbxoay.apk")
ROT_APK_B64 = (                  # cbxoay.apk 12701 byte · sha256 9d94259381a5b035… — dựng bằng .github/win-check/mkapk.sh (lượt CI #37), đã thử trên máy ảo 9 / 12 / 12L / 15 + máy MuMu Android 12 thật
    "UEsDBAAAAAAIAAAAIQCN/XsYYwMAAOAJAAATAAAAQW5kcm9pZE1hbmlmZXN0LnhtbJWUOVNUQRDH+/F22eW+b1SUo0qrWNSIMlIOLao4LEDERFxABDl2i32gZoQGBpaRoWVoGRhYfggDQyMDQ7+F/qbfPHZ47lrrm/q/menp/nfP0e1LWn7W"
    "iHjSL0FSZEiK30dn3Ah6wXUwBVbBMXgNPoBv4JfR81gHi+Ah2AYvwRvwHnwGUgUPOAHfwYgvchO8BV/AV/ADNCfgAqvgKXgF3oGk7ElW1uUxvUhCDpjtMxOplTz9IbMdKdB2JMeqSEq20SnIJPNN1Uzzf452Du2A8SayBrU7kCVmu7KiTEWO"
    "OvbrSopc8ZX503ia4c6y8oRZUJY3yz72mD2TCcYb6BwRmUgL4xxMeXT3sCpt31OBVhRr8aSSksFbjhboGWawO4ZJxJdrzK7qnU9qXEfYTjA6wnKAm8/B8kI1p2QaTyLVGnfgnHeWfpMIcsjM2Q7FJBk96UBjCpi59iayBdqyrBHBgszJXZnF"
    "0zIwb6/rL65St55B957aigxXaHEbb4t4ucN/Aet5ONY4mWnmKzJDNNOwXa6QzTAZixlsp+H5965GKmRdkgfAWM3BdEs5FpX1Pp5MxAuMwneVp+1hucG4eDtXyIaAlpcbMkYrsL6Nr33NkcxfcYTva0z5dukP0S3o/OwdN5y501HZ0hcZ6C5M"
    "xu2rxQ5yYx/oO8nbF5/VHBHp1ohNtFuam/uc2pHybJZ50/9jU8zMtO5iA+zY7DXRFHR0rCdmtJrgKWi0o2UqS9rRKGjmmbw91pvaOM2edZs9GWpOlD3UPy8t42Jqr+f5oBrUg2bTV3leH+gHeXACDpOeVwCCRndYRuU3X6tWAebIPzly8/Ux"
    "bqelbB3v0WwN19MUKM/KUrbGI/MbrazW0Ru2sjqtaqFes13vpx+0skErOxezNePzMVsT76yNK4r3ko23yok36XB1W1nakRle355JnMv4GNdaVZRftD48x4endSWMrcvhi9tFfIkK+DosX4fDlyjDl6yAr9PydTp8yRJ8j5w7Nl+35fMdPtHX"
    "HfI1WZlfPNNW0xtZjSMThz/l8A+U4Pe0HoT8DdH7VL1Q1m5liZjPaF9x/uitpB35hRJvxfittz7qy/gwXEPO3szXa7miL7oXV6elzL20WX9tzr3E7UrJex15fF+RPH6Pfiz3oxz3ytSEP1BLAwQAAAAAAAAAACEAC1A2EygAAAAoAAAADgAI"
    "AHJlc291cmNlcy5hcnNjNdkEAAQAAAACAAwAKAAAAAAAAAABABwAHAAAAAAAAAAAAAAAAAEAABwAAAAAAAAAUEsDBBQAAAAIAOQ7d11Vm7SvQwkAACQRAAALABwAY2xhc3Nlcy5kZXhVVAkAA7vrA2u76wNrdXgLAAEE6QMAAATpAwAAfZhd"
    "cBtXFcfPXa1lSZatL3/KaSwrbuImceSvOJbllsSJk6pRPrCME7ukzVpaO9tKu+pq5cjTIVPgIRTK1wAlM3QgPHQo05cMFOgMPHSAzjAMDxkYZgIvbXlg8lTyEDp9oDP8790rR4nT7vjnc+65H3vuOeeupC3q9cDoxCFa/fD88r9O2b//yzsL"
    "//1B+df1K4/Hcy9/svPCUISoQkT1pckoyaseJlol1/4I+JgRDUKWFKIW3vYQHYBMqEQw0XdgXGwjugk5HiCaAfPgLMiDZfAM0IAODGCCKrgMfgR+A/4JPgGdWCsNVkANfBv8FrwP/geiQaLdIANWwTfBm+BdcAv8B3jaiXrAOMgBHVTAJvgq"
    "+Br4BvgeuAZeAz8FPwNvgl+Bt8HvwLvgJrgF3gP/Bh+Cj0CkA/6COEiC3WAWnADngAFsUAMvgpfBK+C74FXwY/Bz8Bb4I/gz+Dv4ANwFaoioCwyCFEiDp8AqqICXwNfB98EPwU/A6wApIoSB4CJhGYKJkFZCuoknOgY6QRfoBj2gF/SBOOgH"
    "O2T+d4IBnm9y6yAJdoEh8CjYC8aBKuvnFb9bJ/y6Br0VEiVE16H7pP4G9Dap34DuJbeW+MXH8DlvS3tA2gMSvib+xPx35JrtcrxP7udPcm5P05o90h6Q+jU5nu/7ZpPOx+yVMeDXPqnfgn2/1G9DH5H6nSb9Y797Nvqlww3d16SHA/fG9zbZ"
    "E032N5rW5P6kpD6MMaNS53Ebl3ni14TU+V547vfIfB+TckHktoceEzJEz4j4d4m5TOycyxaaFtJDeSkXhVTpC0IqtES8vh4R41VUUYZ4viOizWWOeOwjMu5+Oiykl5alXCGePzczfmRuToRqgGaE9NFZkdtWelzIDjpCvIYZzUo5T7yeXb8j"
    "FJWyn84Rr+04TQrZR58XeU7QEyKvrj+9mDklZFjKIF0gXvdufx+q55SIj9uOI6KHZPtzQrr7icOzo0IG6KTsz5F7dk4LGaPzQu6kp2X/F8k9X4zc2iSp8+tYmOT9XFvj/AxLuYB+J8z7mOif9rvnrRJuE1FpQUY8PEaybuLqRcTAHA3Cy6Aa"
    "pycpzrJkj3aSyoKqmdiBqAbUadWDuUnVj13GqTIaQuwuYnaMIYphL5mJdswf9pqJDi6Vdg9/lvDMt3M/WNc+RZ7a4373/EZZhKnwjD9/TsLGaymuwBePObqbEp6gEvc8SdOsFWuHaYyCbFiJsjTzbfk3zoLMDsewWlCxR6O8rdjhCNpmmD9t"
    "zMQQcreIu0SjaRZAez9ybIb5rqODIRZSGjFa3oqRX8QoiDW84AKa3xKxfhaz9yCDQWplAyxKi9dVeBwU0k70YxXsGXF8Gu04HScetxsUwB7SlFbC2NkZYfsFbGkFe2jL0guJbvqliGqELiIksRbEcqGFYspHrcOemPK3VrYn5pum6D+iXdHu"
    "DW8vfIwpE7Q8xxrr03tI9PJh7DjRh4wkUbOVRA9dR3zixFTuTRKVWwnzTMTZUxg3gJgEhbxBwTYznEB9BttcX4b72qm1rXnGwaYZOx+Y0SW8bxc1yMSZ7YeHCuuKsa4a4sdETGt+97nSqJZodDLMa+iEiGgLVh7AuCTzUNwzJqqxcriVjuwy"
    "Ez7cN4lVKqOMzqrDXqEn8G2BOtkp8jEz4eWesbiH718VNRL37IbuEbqZaMGnkBnm1Qb/R/fhM6hD1L4CvuJ3z9BigmeycyvHivAIGR50MxtuZBbjLDyQFayh3qvrqA/tAG7Rcadev0PdDM0+XtMd9devvjU7+1dM7aAUzK9+wHpDI6wzcvLq"
    "7ArrD7G+EHeofvUPKwbrDtXx1OiAnCX3M9kvz7Mink09W+efy5iUO6T0b41z2w3Z3fR8oKb1SETAvQ+XPmnnz2BXdkrp3jck+0OIhkeszz3wzhqm4TxB/jnLcg48p21o5D9asmrFuVJNJxxSNZvLZsmTzeWI5UjJZUGOPDko+MctK5TMaWbR"
    "toxiSqtUUqctx1gzCppjWObQXM0oFXU7Q/FPHZOhwU/tO3pJM0299FlDTmmmts7v0HXfkLxubxgFPUO7tswFy3R000nN2ZZWLGhVZ0Ev6MYGnzuwbdBRq1yxTGintTJW6XvIAMi6k6HebV1ZITK0d1tP/pJm68Wztr6m27pZ0KtD80XDseyH"
    "ubltbHMQrWpKhHZoaX4hnz1zOkOdzX3ZOcMUYY9uWWuOUUrlrPUMxbZsG4Z+ObWEfxl6dLvxhG3VKkM5bdOqOWc1WyvDg8fuH3YOt7EuyxQ8MHTHZwzlUePFlipp5noKWbbz+gs1vssMRZp7Slq1ylN7zzRfL+gVt26iTeYzq8/pBed+W96x"
    "DXOdJ+9B21ZZ9uY2zFSBF/wqCj5Vt7TNFD8KGep5SE9+o5AhP/aQMNexGLXmj518Nnt6kXzocU+PZ/HICWJL5F3K8os8S1kckiUcmSWcFnWJHxxlaYV857FgoqyZxFZIWclRq1Ys8qiTXyozCfKiknWzSC2QpU1qWeVuk7ewyr2BtMplw6G+"
    "gq1rjv6Qc0NMJ1VHhZEX4dVKVVLW1qlzXXe2FRf5uVUEhzq21Pm6Y2sU5u3NqqOX5ami1nVb2zCcTWIGqYhrkYJm0+2JWeSx1tbwz8QuLJOXI/kt85hedWxrk6vy8FGHZeYdzXZw4Mp8IbVi2Q75K7WGNwFbL1sbuohNpIq96uYZ28AJcW/V"
    "UdWdo+6RWcR5pFBT23BKOgVgOGOuW3ytIPR8WSuVsjhl5EPLHROqcheOW7a+jqKHF90PGBobDwp7o9VRdaxK0ywfb+f10hr5HEu6zzbIe1nUPqkiba+xK1eOTb+YXNUKzyO5yZlkUa8n9yeRzYpREpsaKVtFXXSs1tbRdUmrjhQu6YXnq7Vy"
    "NTmzhkzq+5NlwxzRKkZyZnxyf7J6SRsZw5TR6UltOj02PqXpowfTU4WD6fTY5ERx7eAhberg5NTklLY2Pj0xNoFV8eSr4maYlD4wfmBypKhvJL/EP03Y4JdfUm+2JdntNsZYi6dXpV2w3G0fwq9ZRjfDHvZ+kLHbEcbuBllPWvzmbP5+y2Xj"
    "nYJC994r8M+dxrsFle69X+Cy8Y6h8duQv2dgCfdzjb9r8EidfxdmYffzk//2VBLuvfi7CP6jlc/l369bEq4f/Hs0hV2dv+v4P1BLAwQUAAAICADkO3ddCcCHhCoBAACcAQAADQAAAE1FVEEtSU5GL0suU0ZlzktvgkAUBeA9Cf+BZRs7ykNQ"
    "SFwgFrAErFJBl1NmgGnl0RlU4NfXGJs2dXdzcvKdG5KshM2RYhBhykhVGoI0FHnOohg2GIF5dw2EB7NEtCLokedC1wSyqoEFyTBrgA9Lkl4OQ7Dp+2bdBz7xlHGALA3tJuNEO+c69ch5FLKwQ40dHvzyYznjuR24kcB89UB4+QMjQ5CfBIXn"
    "eC6ABTaEW+NnYtgWh//7hvB8VHOCHSIvp053crysrediOYm7/aCTmx3aUy9X3WpRiPvZL50cIGOYDRFu78kBCzQ/tV1ffabFkr19pUG/UCIoR/CF6HLcSSFZ9Wpd29M/JMWsOtLkgkLKkns1Xk4o1Ksm01FtbZRoLQ1y57TapiMyF6u2N1PJ"
    "jT/9qbUdX9VvUEsDBBQAAAgIAOQ7d104dJnREAQAAFYEAAAOAAAATUVUQS1JTkYvSy5SU0EzaGIJYuPUavNo+87LyM60oInF2aCJxZ6JkdGQ34CXjTOhzYMxlZmFiZGVwYAboZBxQRPTGYMmphMGTYwbFjAzMTIxcTJ0l5y7nLkl+QlIH1Qh"
    "IzdQn5ChgAEfG3MoC7Mwe3lmXklqcYmBnDivkZmhoZGxgbmxgal5FJBraWBhaAnlYtXTxKiEbDTQScxNjPwMQHEupiZGRoYPU3kiNLJDVGN2vSubeN9xUVV2h43LHr1tYufmnFonHbM1JYFvRojZccP5U69d+8J93kTl4SO7wt2vq77Ma31r"
    "dShBvGCCQPI9lgrlP38Sj3E+8Mi86LU4aeYmQ2eeZu31x6WbLRati3E+Fat8INNx8nOT1HixKYV9DBvfyPm94dPsCPksKqt5V+3BrkRLqedPNtaebrh0df2MQwrPv14skf34bgLP86P3jA5s/Ngot4/BrkziocMCvwmv7CI/Jgh3bjT3SdrW"
    "/cgvp2LCNj/vhN5Nj1Z/mWv1nPVSQ+sDM6fkgJWMEwVubTpw8O4qMZGk749PZfKfizlfvOFGvEjqjmQ+RpnGI9tnRcx6c/8lEzMjA+NiRQN5A1lgyMnysYixiHDVTP4dwrcgJZq7srpl8vnMnW+VjqPFDzMo7O5NeiPj2fq3zWN1NHdb3qv/"
    "LSFTf3mfPv96Z+0VlzX/JyS8bpI5vLLgwoJFLWHC4ad+HJcwOLlfXPDzj2ynh5N1eb9kzjjA73lip1v1Dpk1OdVdaVJac2XmfHykaNC6pWiS7vcF0cHizwuFkw4/bddnKVXviT32Z6IQp/4d9+rnIReS+o2tlCddf+1202yF4EvXud+k3SqW"
    "rev+Z74rw6D3+vSTtgLNGRKZ803W7si0XBvs/CQyOkL6mcsP5qnpmS4/8j+cdTuo/jhC7FNu1b4NE3q/JlyI3V/38IBN3TH1gGCNCHlhxq/qpzN6710STj178pWRxObk96WndKwL7z3euSd7zxv1vxcC11f0lhs2MXoBE5IbMOEDww9L6kNL"
    "38j5AjVNsjQxMix7fOjkc6Gb5zKVXC/w7lnlZHXl6oq/1c07K3dtWMHM9thk6dqp5+s4K9mfRHvq/49an5S79v6T0pTNsi9/7mtbWbztpj2fSvLeVQs55uhO5In2zBbqcb6hu1/1n58+R5evPO+WR/4Gh565pCfUaBzkq2zc6bxi+87XLULl"
    "y7693KH6TeQUm8sjmVchP2bOk9+07naVmc/jY9sWG2o9+8tc3/tgkbdeZtPBVbG3a6RLtzw/JvHNOZWzbe7BtScbF5cUbjRbJ708lP/OlrbZe7hc7nsG3azeUOv/5Gu2j+asfw8Ka+Yy+T6b+fFy60em0zP186qzguJ02q/NfDXdaM7Ls4UF"
    "d9XaXSvuWLLmrPgNAFBLAwQUAAAICADkO3ddOLHwY9sAAAAdAQAAFAAAAE1FVEEtSU5GL01BTklGRVNULk1GZc5La4NAGIXhveB/cF80JpBUhSycWmviJXEytJDdVEczHS/tfNqM+fUNtNBAtoeXh5PSjlcMBvOVSeB95xlzy9Y1XctoyzzD"
    "70rZ8zL9qyzVNrp2iHxzsVyZAa+vm2fgLXaG5EHV6EgkBNh1XILVqSTnaEfHt+zsz77tCZyvqV7/00VDARhYJVP3ZDbGohHNJlH8WD6/f/ofEu0rmRNo5z2tRB0scnTKwxkSN6Rk0I+yuKJUQnGvRqt9EuM4zDaPCC5TuLyEbrvFXRG5kShI"
    "kz45Q3qw2Uv6e/QHAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD4DwAAAAAAAGIFAAAAAAAAGocJcVoFAABWBQAAGAMAACwAAAAoAAAAAwEA"
    "ACAAAACEb9YtLd2oCBfWPcYtjNMK1/omdfENAFpQZhpa/06Z8dACAADMAgAAMIICyDCCAbCgAwIBAgIJAIt0ztNptGPkMA0GCSqGSIb3DQEBCwUAMBIxEDAOBgNVBAMTB3dpbnRlc3QwHhcNMjYxMTIzMDczMDU3WhcNMjkwODE5MDczMDU3"
    "WjASMRAwDgYDVQQDEwd3aW50ZXN0MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA8JUMWChrVCVcuu52kd9BonpriDxEvC62Fs6cyq4bXLVkYA6YVDbHMZ+V1tb0C880JOHiPnG763r0noXtOsJgF3CQEGPeBHgj/PxhxgngSGnR"
    "SqNimbIxQwyDK6/HG4M4oq5cQ8pdI8BpQZPnNGVfFpRxjgCx7B5O7A4piFTzFR0p3SbgumE5GufksX3LgNLVr5jCIOf10XQd8e6QDOfF3jLAsfGBHr4APnYY4UCgTpDqPlnxYBOJsTdMYraL4k5seJC2TktgjbLiq/SdOucF0oCF4DZCY1Cp"
    "AZEQ2rLAwd2qFhRi9+PKaQ/OXM9zsNhfFGW4Yw4BHIHEt5pYmuzf6QIDAQABoyEwHzAdBgNVHQ4EFgQUCnyT+1QOoGRbC3l7hJPPabntIscwDQYJKoZIhvcNAQELBQADggEBAN6S7BxJhf2GSKtbC4Zu6v+EVJX6S8vP67l91ESs/5Bg64Ic"
    "w6lw0KCihFYTV8r4xxgwyb8XEfP4a0Lhky0N9GmYwA9JyLlGe7gcrGx7imYaKp0cnPHiITCFtHKSLfegW1MX53ETYsPlhy8EdSeMXcb8kRIJL9xHe+dU0GKPMzojktfrRtk2qBHpRZ32G0Z4pq6L/je6aDCN15fJPRCDaBhpnzStuGk5rVND"
    "5FlbWBvmRPgDlWdpRPhv8M1GwSfjWBbybXq+sJCN9WDQXb9+4cA8fsYnUFMoWB8TAfUny2iN3tITZc3J6jIYs2PvdcosO3He47m8a7zsJ/3QUa94jXcMAAAACAAAAA3w774DAAAAAAAAAAwBAAAIAQAAAwEAAAABAADfGXYnC53XqVYYhUuF"
    "PB53j7349+OBoNqHEckTDStQYqTWxcisYnx54+XehNK/9tBdpxBypxUH4Ed3Dx93M4i4H4h1ShQvHFWGMBWIT7BGJ5KXmvg2phtUx9vROoO3Un1gRz1woweq20XT1myzPDEws7E2bfb0lPCXFxDo0yrtv6cQAiJv30brzuZnaKpV2B7oxPLE"
    "vK53oHUE4Ym8ecdmqmFaaAM9ZrEhVO69I1kDLWhJM50YvR8BHKBVcNqOOHF27laqnDv8YnzFXaDMrossXKxo6BP/IoBIwWk0NEc8/xDLCrfsBFen5L2u/Vh5NqRzIZJeasH6+CcsL+Wa+tdTJgEAADCCASIwDQYJKoZIhvcNAQEBBQADggEP"
    "ADCCAQoCggEBAPCVDFgoa1QlXLrudpHfQaJ6a4g8RLwuthbOnMquG1y1ZGAOmFQ2xzGfldbW9AvPNCTh4j5xu+t69J6F7TrCYBdwkBBj3gR4I/z8YcYJ4Ehp0UqjYpmyMUMMgyuvxxuDOKKuXEPKXSPAaUGT5zRlXxaUcY4AseweTuwOKYhU"
    "8xUdKd0m4LphORrn5LF9y4DS1a+YwiDn9dF0HfHukAznxd4ywLHxgR6+AD52GOFAoE6Q6j5Z8WATibE3TGK2i+JObHiQtk5LYI2y4qv0nTrnBdKAheA2QmNQqQGRENqywMHdqhYUYvfjymkPzlzPc7DYXxRluGMOARyBxLeaWJrs3+kCAwEA"
    "AWIFAAAAAAAAwGhT8FoFAABWBQAAEAMAACwAAAAoAAAAAwEAACAAAACEb9YtLd2oCBfWPcYtjNMK1/omdfENAFpQZhpa/06Z8dACAADMAgAAMIICyDCCAbCgAwIBAgIJAIt0ztNptGPkMA0GCSqGSIb3DQEBCwUAMBIxEDAOBgNVBAMTB3dp"
    "bnRlc3QwHhcNMjYxMTIzMDczMDU3WhcNMjkwODE5MDczMDU3WjASMRAwDgYDVQQDEwd3aW50ZXN0MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA8JUMWChrVCVcuu52kd9BonpriDxEvC62Fs6cyq4bXLVkYA6YVDbHMZ+V1tb0"
    "C880JOHiPnG763r0noXtOsJgF3CQEGPeBHgj/PxhxgngSGnRSqNimbIxQwyDK6/HG4M4oq5cQ8pdI8BpQZPnNGVfFpRxjgCx7B5O7A4piFTzFR0p3SbgumE5GufksX3LgNLVr5jCIOf10XQd8e6QDOfF3jLAsfGBHr4APnYY4UCgTpDqPlnx"
    "YBOJsTdMYraL4k5seJC2TktgjbLiq/SdOucF0oCF4DZCY1CpAZEQ2rLAwd2qFhRi9+PKaQ/OXM9zsNhfFGW4Yw4BHIHEt5pYmuzf6QIDAQABoyEwHzAdBgNVHQ4EFgQUCnyT+1QOoGRbC3l7hJPPabntIscwDQYJKoZIhvcNAQELBQADggEB"
    "AN6S7BxJhf2GSKtbC4Zu6v+EVJX6S8vP67l91ESs/5Bg64Icw6lw0KCihFYTV8r4xxgwyb8XEfP4a0Lhky0N9GmYwA9JyLlGe7gcrGx7imYaKp0cnPHiITCFtHKSLfegW1MX53ETYsPlhy8EdSeMXcb8kRIJL9xHe+dU0GKPMzojktfrRtk2"
    "qBHpRZ32G0Z4pq6L/je6aDCN15fJPRCDaBhpnzStuGk5rVND5FlbWBvmRPgDlWdpRPhv8M1GwSfjWBbybXq+sJCN9WDQXb9+4cA8fsYnUFMoWB8TAfUny2iN3tITZc3J6jIYs2PvdcosO3He47m8a7zsJ/3QUa94jXcYAAAA////fwAAAAAY"
    "AAAA////fwwBAAAIAQAAAwEAAAABAAA5EpoJLAweQYFFAFgHcmg+jl+57wkL5lT56+UrfOpC5scxLGpulHQHt/dqHOcXXvigizeO9qdSZPO6Ny3pu09nuhSnaML8fqVn+OljZYwMiNdOgrLd0o04FcYmsPhBjjYBoe9JvIHOzCRvOMJmMAEf"
    "udPPhpFNnzaj4mR9bFKjENwuxaPNUWFxwLOZM3anPqoaGMGEQsJgR7pyGu9jJWrKdATNnTMZjCNJz1ZExkyc/tuFOcAV7XCay3X3RA+M+/jKqFH4QE42AOn5nOgQhIoCwnW7444N9lnRETK7uhXk6JMqkIWFEeVjpecNiNTyqzCS4oF5a/1F"
    "t/0C22i0qSw2JgEAADCCASIwDQYJKoZIhvcNAQEBBQADggEPADCCAQoCggEBAPCVDFgoa1QlXLrudpHfQaJ6a4g8RLwuthbOnMquG1y1ZGAOmFQ2xzGfldbW9AvPNCTh4j5xu+t69J6F7TrCYBdwkBBj3gR4I/z8YcYJ4Ehp0UqjYpmyMUMM"
    "gyuvxxuDOKKuXEPKXSPAaUGT5zRlXxaUcY4AseweTuwOKYhU8xUdKd0m4LphORrn5LF9y4DS1a+YwiDn9dF0HfHukAznxd4ywLHxgR6+AD52GOFAoE6Q6j5Z8WATibE3TGK2i+JObHiQtk5LYI2y4qv0nTrnBdKAheA2QmNQqQGRENqywMHd"
    "qhYUYvfjymkPzlzPc7DYXxRluGMOARyBxLeaWJrs3+kCAwEAAQQFAAAAAAAAd2VyQgAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
    "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA+A8AAAAAAABBUEsgU2lnIEJsb2Nr"
    "IDQyUEsBAgAAAAAAAAgAAAAhAI39exhjAwAA4AkAABMAAAAAAAAAAAAAAAAAAAAAAEFuZHJvaWRNYW5pZmVzdC54bWxQSwECAAAAAAAAAAAAACEAC1A2EygAAAAoAAAADgAAAAAAAAAAAAAAAACUAwAAcmVzb3VyY2VzLmFyc2NQSwECHgMU"
    "AAAACADkO3ddVZu0r0MJAAAkEQAACwAYAAAAAAAAAAAApIHwAwAAY2xhc3Nlcy5kZXhVVAUAA7vrA2t1eAsAAQTpAwAABOkDAABQSwECFAAUAAAICADkO3ddCcCHhCoBAACcAQAADQAAAAAAAAAAAAAAAAB4DQAATUVUQS1JTkYvSy5TRlBL"
    "AQIUABQAAAgIAOQ7d104dJnREAQAAFYEAAAOAAAAAAAAAAAAAAAAAM0OAABNRVRBLUlORi9LLlJTQVBLAQIUABQAAAgIAOQ7d104sfBj2wAAAB0BAAAUAAAAAAAAAAAAAAAAAAkTAABNRVRBLUlORi9NQU5JRkVTVC5NRlBLBQYAAAAABgAG"
    "AIcBAAAAMAAAAAA="
)


def rot_apk():
    """Đường dẫn file app trợ giúp trên máy chủ (ghi ra từ ROT_APK_B64 nếu chưa có / khác bản). Không có → None."""
    if ROT_APK_B64:
        try:
            data = base64.b64decode(ROT_APK_B64)
            if not os.path.isfile(ROT_APK_FILE) or open(ROT_APK_FILE, "rb").read() != data:
                with open(ROT_APK_FILE + ".part", "wb") as f: f.write(data)
                os.replace(ROT_APK_FILE + ".part", ROT_APK_FILE)
        except Exception as e:
            log("ghi file app xoay màn lỗi:", e); return None
    return ROT_APK_FILE if os.path.isfile(ROT_APK_FILE) else None


def rot_install(port):
    """Cài app trợ giúp xoay màn vào máy (người dùng chính; khác chữ ký với bản cũ → gỡ rồi cài lại). Trả True nếu cài được."""
    apk = rot_apk()
    if not apk: return False
    if isinstance(port, RealSerial):                          # 05/12: cbxoay.apk là Java thuần (chạy được trên ARM) — cài thẳng bằng adb install
        try:
            o = out(adb(port, ["install", "-r", "--user", "0", apk], timeout=180))
            if "Success" not in o and "UPDATE_INCOMPATIBLE" in o:
                shell(port, f"pm uninstall {ROT_PKG}", 60); o = out(adb(port, ["install", "-r", "--user", "0", apk], timeout=180))
            if "Success" not in o: log("cài app xoay màn lỗi:", o[-200:])
            return "Success" in o
        except Exception as e:
            log("cài app xoay màn lỗi:", e); return False
    tmp = "/tmp/cbxoay_" + secrets.token_hex(4) + ".apk"
    try:
        r = subprocess.run(["docker", "cp", apk, f"{WSNAME}:{tmp}"], capture_output=True, timeout=120)
        if r.returncode: log("chép app xoay màn lỗi:", out(r)[-200:]); return False
        o = out(adb(port, ["install", "-r", "--user", "0", tmp], timeout=180))
        if "Success" not in o and "UPDATE_INCOMPATIBLE" in o:
            shell(port, f"pm uninstall {ROT_PKG}", 60); o = out(adb(port, ["install", "-r", "--user", "0", tmp], timeout=180))
        if "Success" not in o: log("cài app xoay màn lỗi:", o[-200:])
        return "Success" in o
    except Exception as e:
        log("cài app xoay màn lỗi:", e); return False
    finally:
        try: subprocess.run(["docker", "exec", WSNAME, "rm", "-f", tmp], capture_output=True, timeout=30)
        except Exception: pass


def rot_helper(sh, inst, land):
    """Cửa sổ phủ yêu cầu màn NGANG của app trợ giúp: bật (chưa có / bản cũ → inst() cài, trả True khi cài xong) hoặc tắt. Trả True nếu
       lệnh được máy nhận."""
    if not land:
        if "package:" in (sh(f"pm path {ROT_PKG} 2>/dev/null", 15) or ""): sh(f"am force-stop {ROT_PKG}", 15)
        return True
    v = re.search(r"versionCode=(\d+)", sh(f"dumpsys package {ROT_PKG} 2>/dev/null | grep -m1 versionCode", 20) or "")
    if (not v or int(v.group(1)) < ROT_VER) and not (inst and inst()): return False
    # `cmd appops` (máy MuMu không có lệnh `appops` rời — đo trên máy thật: "appops: inaccessible or not found")
    o = sh(f"cmd appops set {ROT_PKG} SYSTEM_ALERT_WINDOW allow >/dev/null 2>&1; am start-foreground-service --user 0 -n {ROT_SVC} --es o land 2>&1", 25) or ""
    return not re.search(r"(?i)error|exception|not found|unable|denied", o)


def win_rot(sh, rot, sleep=time.sleep, inst=None, tries=12, limit=7.0):
    """XOAY MÀN: rot 1 = NGANG · 0 = DỌC. Khoá xoay của Android trước (win_rot_lock); màn vẫn chưa ngang (MuMu bỏ qua khoá xoay — không chờ;
       màn chính kiểu điện thoại không chịu nằm ngang) → bật cửa sổ phủ yêu cầu màn ngang (rot_helper). Về dọc: tắt cửa sổ phủ trước.
       Trả (trạng thái máy, màn đã đúng hướng chưa)."""
    if not rot: rot_helper(sh, None, False)
    auto = "=false" not in (sh(WIN_AUTOROT_SH, 15) or "")
    st, good = win_rot_lock(sh, rot, sleep, tries if (auto or not rot) else 2, limit)
    if rot and not good and rot_helper(sh, inst, True):
        for _ in range(12):
            sleep(0.5); st = win_state(sh)
            if st["ok"] and st["geo"]["w"] > st["geo"]["h"]: good = True; break
        if good: st = win_settle(sh, sleep)
    return st, good


WIN_REFIT_SH = ("C={c}; U={u}; am start --user $U {d}--windowingMode 5 " + AS_ICON + " -n $C >/dev/null 2>&1; i=0; "
                "while [ $i -lt 60 ]; do id=$(am stack list 2>/dev/null | grep -F \": $C \" | grep -F \"userId=$U \" | head -n 1 | sed 's/.*taskId=\\([0-9]*\\):.*/\\1/'); "
                "if [ -n \"$id\" ]; then {mv}r=$(am task resize $id {b} 2>&1); case \"$r\" in *xception*|*rror*|*llowed*|*nvalid*) ;; *) echo \"REFIT $id $i\"; break;; esac; fi; "
                "i=$((i+1)); sleep 0.05; done")
WIN_DRAWN_SH = "dumpsys gfxinfo {p} 2>/dev/null | grep -m1 'Total frames rendered'"


def win_refit(sh, t, sdk, sleep=time.sleep, dpi=320, geo=None):
    """🖼 Mở lại vừa khung: tắt app của tab rồi mở lại để game dựng khung theo cửa sổ. Game KHỞI ĐỘNG LẠI. Trả tab sau khi mở lại (cửa sổ
       nổi), hoặc None.
       · Android 12L+ (WIN_SCM_SDK): mở lại TOÀN MÀN như bấm biểu tượng (chờ game vẽ khung đầu) rồi đưa vào cửa sổ cũ y như Thu nhỏ tab → Android
         thu nhỏ CẢ HÌNH game vừa cửa sổ (máy ảo 32–35: mở thẳng vào cửa sổ thì có bản dựng khung sai cỡ).
       · Android 10–12: mở lại NGAY VÀO cửa sổ, vòng lặp TRÊN MÁY đặt đúng chỗ + cỡ ngay khi thấy tab (không chờ qua mạng). Lần vẽ đầu cửa sổ CHƯA
         có thanh tiêu đề (42 dp) → game dựng khung bằng cả cửa sổ, rồi thanh tiêu đề chiếm 42 dp → chờ game vẽ khung đầu (gfxinfo) rồi KÉO CỬA SỔ
         CAO THÊM 42 dp → phần game hiện = đúng khung game (không mất phần dưới).
       · Android 9 (win_run không gọi tới): vừa thấy tab là chuyển nguyên tab vào khối cửa sổ nổi (giữ khối bằng Cài đặt nếu là cửa sổ duy nhất)."""
    b, u, pkg, comp = tuple(t["b"]), int(t["user"]), t["pkg"], t["comp"]
    if not re.fullmatch(r"[A-Za-z0-9._]+", pkg) or not re.fullmatch(r"[A-Za-z0-9._]+/[A-Za-z0-9._$]+", comp): return None
    find = lambda: next((x for x in win_tasks(sh("am stack list 2>&1", 15), sdk) if x["comp"] == comp and x["user"] == u and x["disp"] == 0), None)
    resize = lambda d, r=b: sh(f"am task resize {int(d['id'])} {r[0]} {r[1]} {r[2]} {r[3]} 2>&1", 15)
    if sdk >= WIN_SCM_SDK:
        others = [w for w in win_tasks(sh("am stack list 2>&1", 15), sdk)
                  if w["mode"] == "freeform" and w["disp"] == 0 and w["vis"] and w["id"] != t["id"] and w["type"] in ("standard", "")]
        sh(f"am force-stop --user {u} {pkg} 2>&1", 15); sleep(0.4)
        sh(f"timeout 25 am start -W --user {u} --display 0 --windowingMode {WIN_FULLSCREEN} {AS_ICON} -n {shlex.quote(comp)} 2>&1", 40); sleep(1.0)
        d = find()
        if not d: return None
        port = bool(geo) and geo["w"] <= geo["h"]
        if port:                                                    # game ép ngang: chờ màn xoay ngang XONG rồi mới thu vào cửa sổ — máy ảo 33–35
            for _ in range(8):                                      # thu lúc màn đang xoay dở thì màn xoay ngang MUỘN rồi kẹt ngang (cửa sổ lệch)
                g = win_state(sh)["geo"]
                if g["w"] > g["h"]: break
                sleep(0.5)
            sleep(0.5)

        def up():                                               # như Thu nhỏ tab: đưa các cửa sổ khác lên lại đúng chỗ
            for w in reversed(others): win_front(sh, w, sdk); resize(w, w["b"])
        up()
        if d["mode"] != "freeform": d = win_to(sh, d, WIN_FREEFORM, sdk, sleep)
        if not d: return None
        resize(d); st2 = win_settle(sh, sleep)                     # màn xoay về dọc sau khi game ngang thành cửa sổ → đặt lại đúng chỗ
        if port and st2["geo"]["w"] > st2["geo"]["h"] and not win_turned(sh, st2, sleep, n=6):
            # vẫn kẹt ngang → về màn chính (màn xoay về dọc) rồi đưa các cửa sổ lên lại: cửa sổ khác giữ đúng chỗ, game lên trên cùng ở chỗ cũ
            sh("input keyevent 3", 10)
            for _ in range(10):
                sleep(0.5); g = win_state(sh)["geo"]
                if g["w"] <= g["h"]: break
            up(); win_front(sh, d, sdk)
        resize(d); win_settle(sh, sleep); resize(d)
        return dict(d, b=b)
    mv, helper = "", False
    if sdk < 29:
        if not [w for w in win_tasks(sh("am stack list 2>&1", 15), sdk) if w["mode"] == "freeform" and w["disp"] == 0 and w["id"] != t["id"]]:
            sh(f"am start --windowingMode {WIN_FREEFORM} -a android.settings.SETTINGS 2>&1", 20); sleep(1.0); helper = True
        sid = next((w["sid"] for w in win_tasks(sh("am stack list 2>&1", 15), sdk) if w["mode"] == "freeform" and w["disp"] == 0 and w["id"] != t["id"]), None)
        if sid is not None: mv = f"am stack move-task $id {int(sid)} true >/dev/null 2>&1; "
    sh(f"am force-stop --user {u} {pkg} 2>&1", 15); sleep(0.4)
    o = sh(WIN_REFIT_SH.format(c=shlex.quote(comp), u=u, d="--display 0 " if sdk >= 29 else "", mv=mv, b=" ".join(str(int(v)) for v in b)), 40)
    try:
        for _ in range(6):
            sleep(0.5)
            d = find()
            if d and d["mode"] == "freeform":
                if d["b"] != b: resize(d)
                if sdk >= 29:                                      # chờ game vẽ khung đầu (tối đa ~10 giây) rồi kéo cửa sổ cao thêm bằng thanh tiêu đề
                    for _ in range(20):
                        m = re.search(r"Total frames rendered:\s*(\d+)", sh(WIN_DRAWN_SH.format(p=pkg), 15) or "")
                        if m and int(m.group(1)) > 0: break
                        sleep(0.5)
                    sleep(0.5)
                    cap = int(round(WIN_CAP_DP * dpi / 160.0))
                    a = win_area(geo) if geo else (0, 0, 10 ** 5, 10 ** 5)
                    nb = (b[0], b[1], b[2], b[3] + cap) if b[3] + cap <= a[3] else (b[0], max(a[1], b[1] - cap), b[2], b[3]) \
                        if b[1] - cap >= a[1] else (b[0], b[1], b[2], min(a[3], b[3] + cap))
                    if nb[3] - nb[1] > b[3] - b[1]: resize(d, nb); return dict(d, b=nb)
                return dict(d, b=b)
            if d and d["mode"] == "fullscreen" and "REFIT" not in (o or ""):         # vẫn toàn màn → chuyển sang cửa sổ như Thu nhỏ tab + đặt cỡ
                if sdk < 31: sh("input keyevent 3", 10); sleep(0.5)
                d2 = win_to(sh, d, WIN_FREEFORM, sdk, sleep)
                if d2: resize(d2); return dict(d2, b=b)
                return None
        return None
    finally:
        if helper: sh("am force-stop com.android.settings", 15)


def dens_default(txt):
    """Hàm thuần: dòng "CBD=<số>" (cài đặt Android cb_dpi_default) → mật độ mặc định riêng của máy (120–640) · 0 = không có."""
    m = re.search(r"^CBD=(\d{2,3})\s*$", txt or "", re.M)
    return int(m.group(1)) if m and 120 <= int(m.group(1)) <= 640 else 0


def parse_font_scale(txt):
    """14/12e · Hàm thuần: đọc FS=<số> từ `settings get system font_scale` → float (mặc định 1.0)."""
    m = re.search(r"^FS=(\d+(?:\.\d+)?)\s*$", txt or "", re.M)
    if not m:
        return 1.0
    try:
        v = float(m.group(1))
        return round(v, 2) if 0.5 <= v <= 3.0 else 1.0
    except ValueError:
        return 1.0


def parse_webview_info(out):
    """14/12e · Hàm thuần: đọc `dumpsys webviewupdate` → gói WebView hiện tại + danh sách gói hợp lệ."""
    s = out or ""
    cur_pkg = cur_ver = ""
    cur_major = 0
    m = re.search(r"Current WebView package\s*\([^)]*\):\s*\(([^,\s]+)\s*,\s*([^)]+)\)", s)
    if m:
        cur_pkg = m.group(1).strip()
        cur_ver = m.group(2).strip()
        mm = re.match(r"(\d+)", cur_ver)
        if mm:
            cur_major = int(mm.group(1))
    valid = []
    for pkg, ver, code in re.findall(
        r"Valid package\s+([A-Za-z0-9_.]+)\s+\(versionName:\s*([^,\s)]+),\s*versionCode:\s*(\d+)", s
    ):
        mm = re.match(r"(\d+)", ver)
        maj = int(mm.group(1)) if mm else 0
        valid.append((pkg, ver, maj, int(code)))
    best = ""
    if valid:
        pref = {"com.google.android.webview": 2, "com.android.chrome": 1}
        top = max(valid, key=lambda x: (x[2], pref.get(x[0], 0), x[3]))
        if top[0] != cur_pkg and (top[2] > cur_major or (top[2] == cur_major and pref.get(top[0], 0) > pref.get(cur_pkg, 0))):
            best = top[0]
    return {
        "pkg": cur_pkg,
        "ver": cur_ver,
        "major": cur_major,
        "old": bool(0 < cur_major < 115),
        "best": best,
    }


def density_default_fix(short, pd, has_size_override, cbd, home_sw=450):
    """14/12e · Hàm thuần: tính mật độ mặc định chuẩn. Nếu máy đã nâng cỡ (vd 2K 1440x2560) mà cb_dpi_default
    vẫn giữ mức cũ của 720p (vd 256 → sw=900 dp lệch quá xa) → tính lại theo home_sw (512 dpi)."""
    dd = max(160, min(640, round(short / 2.25))) if (has_size_override and short) else pd
    if cbd and short:
        sw_cbd = round(short * 160 / cbd)
        if has_size_override and (sw_cbd > 650 or sw_cbd < 280):
            return max(120, min(640, round(short * 160 / (home_sw or 450)))), True
        return cbd, False
    return dd, False


HOME_PKG = "vn.cloudblue.launcher"
def home_cmd(do, lang=""):
    """Hàm thuần (bộ thử gọi thẳng): việc web nhờ cho màn hình chính CloudBlue → lệnh gửi vào máy · None = yêu cầu sai.
       Ngôn ngữ đi bằng broadcast (KHÔNG kéo màn chính lên trước, khách đang mở app không bị gián đoạn); to / nhỏ hơn thì mở màn chính cho khách thấy."""
    if do == "lang" and lang in ("vi", "en"):
        return "am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang " + lang + " >/dev/null 2>&1"
    if do in ("bigger", "smaller"):
        return f"am start -n {HOME_PKG}/.Home --ei cb_scale_step {1 if do == 'bigger' else -1} >/dev/null 2>&1"
    return None


def win_run(sh, do, sleep=time.sleep, inst=None, memo=None):
    """Việc của nút 🗗 Thu nhỏ tab (mini) · ◫ Chia đôi màn hình (split) · ⊞ Sắp xếp tab (tile) · ⛶ Phóng to tab (full) · 🖼 Vừa khung (refit) · Cửa sổ to / nhỏ hơn (grow /
       shrink) · 🖥 Màn ngang rộng / Màn dọc như cũ (wide / narrow) · danh sách (list). sh(lệnh, giây) → chữ in ra; inst() cài app trợ giúp
       xoay màn vào máy (trả True khi cài xong). Trả (mã HTTP, dict)."""
    st = win_state(sh); sdk = st["sdk"]
    if sdk and sdk < 24: return 409, {"error": "Android của máy này quá cũ, chưa có cửa sổ nhỏ."}
    if not st["ok"]: return 409, {"error": "Android của máy này chưa đọc được danh sách tab — thử lại sau giây lát."}
    wins = win_std(st, "freeform")
    if do == "list":
        return 200, {"n": len(wins), "sdk": sdk, "free": st["free"], "screen": [st["geo"]["w"], st["geo"]["h"]],
                     "tabs": [{"id": t["id"], "pkg": t["pkg"], "user": t["user"], "b": list(t["b"]), "vis": t["vis"], "sid": t["sid"]} for t in wins]}
    ui_new = False
    if not win_conf_ok(st):
        sh(win_conf_sh(sdk), 15)                                       # đặt đúng kiểu của bản Android (≤ 12L: ép đổi cỡ · 13+: Android thu nhỏ hình)
        if sdk >= WIN_UI_SDK and not st["free"]: ui_new = win_ui_restart(sh, sleep, force=True)   # 23/11e: máy VỪA bật cửa sổ nổi → giao diện hệ
                                                                       # thống đang chạy chưa biết đặt chỗ cửa sổ → bật lại 1 lần (app không tắt)
    fixui = lambda tabs: win_ui_fix(sh, sdk, tabs, sleep, 25 if ui_new else 5, memo)      # hình của tab chưa về đúng khung (Android 12+) → bật lại giao diện hệ thống 1 lần
    home = lambda: (sh("input keyevent 3", 10), sleep(0.5))
    resize = lambda t, b: sh(f"am task resize {int(t['id'])} {b[0]} {b[1]} {b[2]} {b[3]} 2>&1", 15)
    big = lambda g, b: _area(b) >= 0.85 * _area(win_area(g))          # cửa sổ đã phóng to gần hết màn
    kinds0 = lambda: win_kinds(sh, sdk >= WIN_SCM_SDK and WIN_SCM_KEEP) if sdk >= WIN_REFIT_SDK else {}     # 23/11d: Android 10+ mở lại app kiểu cũ ngay trong tab
    rbx = {t["id"] for t in st["tasks"] if win_rbx(t)}

    def kinds():                                                       # 28/12 · #100: game Roblox KHÔNG tính là kiểu cũ → không tự mở lại tab
        kd = kinds0()
        for i in rbx & set(kd): kd[i] = dict(kd[i], old=False, rbx=True)
        return kd
    size = lambda b: (b[2] - b[0], b[3] - b[1])
    shp = lambda k: bool(k) and bool(k["old"] or k.get("scm"))         # 23/11e: cửa sổ theo tỉ lệ hình game (16:9 / 9:16) — app kiểu cũ (mở lại theo cỡ cửa sổ)
                                                                       # và app được Android thu hình (cửa sổ khác tỉ lệ → dải đen; đo máy MuMu Android 15 thật)
    ask = lambda k: "ask" if k and not k.get("rbx") and (k["old"] or k["fixed"]) else None  # game (ép hướng / kiểu cũ) → web hiện nút 🖼 Vừa khung ngay trong thông báo
    if do == "mini":
        full = [t for t in win_std(st, "fullscreen") if t["vis"]]
        grown = [w for w in wins if w["vis"] and big(st["geo"], w["b"])]
        if not full and not grown:
            return 409, {"error": "Các tab đang là cửa sổ nhỏ rồi — mở thêm tab khác (VD bản clone) rồi bấm Thu nhỏ tab."
                         if wins else "Chưa có app nào đang mở toàn màn — mở app (VD game) rồi bấm Thu nhỏ tab."}
        if full:
            t = full[0]; done = None
            for attempt in (0, 1):
                cur, fit = st, sdk < 31 or attempt
                if fit:                                         # Android 9–11: app đang ở trên cùng thì không đổi chế độ được → về màn chính trước
                    home(); cur = win_settle(sh, sleep)         # màn xoay về hướng màn chính (Android 9 xoay theo cả chỗ cửa sổ) → đọc lại chỗ
                olds = [dict(w, b=win_fit(cur["geo"], w["b"])) if fit else w for w in win_std(cur, "freeform") if w["id"] != t["id"]]

                def up(ws=olds):                                # cửa sổ thu nhỏ trước bị màn chính che → đưa lên lại, giữ đúng chỗ khách đã kéo
                    for w in reversed(ws): win_front(sh, w, sdk); resize(w, w["b"])
                up()
                done = win_to(sh, t, WIN_FREEFORM, sdk, sleep, back=lambda: (home(), win_settle(sh, sleep), up()))
                if done or sdk < 31: break
            if not done:
                return 409, {"error": "Máy chưa bật được cửa sổ nhỏ — bấm ⚡ Khởi động lại máy 1 lần rồi thử lại.", "reboot": True}
        else:
            t = grown[0]; win_launch(sh, t, WIN_FREEFORM, sdk)          # cửa sổ đã phóng to hết màn → thu lại
        st2 = win_settle(sh, sleep)
        k = kinds().get(t["id"])
        for _ in range(2):
            others = [w["b"] for w in win_std(st2, "freeform") if w["id"] != t["id"]]
            geo = st2["geo"]; slot = win_slot(geo, others)
            if k and not k["fixed"] and full and st["geo"]["w"] > st["geo"]["h"] and geo["w"] < geo["h"]:
                k = dict(k, fixed="land")                       # máy không ghi hướng của app: app toàn màn làm màn NGANG, thành cửa sổ thì màn về dọc → app ép ngang
            if shp(k): slot = win_shape(geo, slot, k["fixed"])             # 23/11d: game kiểu cũ → phần hình đúng tỉ lệ game (16:9 / 9:16); game cũ ép
            resize(t, slot)                                     # ngang (FORCE_RESIZABLE_LANDSCAPE_ONLY) Android còn KHÔNG cho đặt khung dọc
            st2 = win_turned(sh, st2, sleep)                    # màn xoay muộn → tính lại chỗ theo hướng mới
            if not st2: break
        n = len(others) + 1
        fixui([(t, slot)])                                      # 23/11e (trước khi mở lại app kiểu cũ: app mở lại trong cửa sổ đã đúng chỗ)
        fit, sw = None, None
        if k and k["old"]:                                      # 23/11d: app kiểu cũ → mở lại NGAY TRONG cửa sổ (đã đúng chỗ + cỡ) → game vẽ vừa cửa sổ
            order = [dict(w, b=slot) if w["id"] == t["id"] else w for w in win_std(win_state(sh), "freeform")]
            alone = not [w for w in order if w["id"] != t["id"]]; box = {}

            def mid(dead):                                      # app đã tắt, chưa có tab nhỏ nào khác, màn < 600 dp → bật màn rộng TRƯỚC khi mở lại
                c = win_screen(sh)                              # (cửa sổ ít dp quá thì giao diện game không bao giờ vừa); không đụng app nào đang chạy
                if not alone or not c or not win_wide_on(sh, c, auto=True): return None
                sleep(1.5); s3 = win_settle(sh, sleep); box["sw"] = (win_screen(sh) or c)["sw"]
                return {t["id"]: win_shape(s3["geo"], win_slot(s3["geo"], []), k["fixed"])}
            got = win_recreate(sh, [dict(t, b=slot)], sdk, sleep, order, WIN_FREEFORM, mid).get(t["id"])
            if got: slot, fit, sw = tuple(got["b"]), "ok", box.get("sw")
            else: fit = "ask"                                   # app không tắt nền được → để nguyên, khách bấm Vừa khung nếu hình chưa vừa
        elif k: fit = ask(k)
        win_keep(sh, [t])
        msg = f"Đã thu nhỏ {win_name(t)} ({n} tab nhỏ). Kéo thanh trên cùng để dời, kéo mép để đổi cỡ."
        if fit == "ok":
            msg = f"Đã thu nhỏ {win_name(t)} ({n} tab nhỏ) — game đã mở lại để vẽ vừa cửa sổ." \
                  + (f" Máy chuyển sang màn rộng {sw} dp cho tab đủ chỗ — bấm Màn dọc như cũ để trả lại." if sw else "")
        return 200, {"ok": True, "n": n, "id": t["id"], "b": list(slot), "fit": fit, "sw": sw, "msg": msg}
    if do == "tile":
        if not wins: return 409, {"error": "Chưa có tab nhỏ nào — mở app rồi bấm Thu nhỏ tab trước."}
        if [t for t in win_std(st, "fullscreen") if t["vis"]]: home()          # app toàn màn (ép ngang) đang che → về màn chính để xếp theo hướng màn chính
        before = {w["id"]: size(w["b"]) for w in wins}
        kd = kinds()
        st2 = win_settle(sh, sleep)
        for k in range(2):
            wins = sorted(win_std(st2, "freeform"), key=lambda t: t["id"])  # thứ tự cố định: tab thu nhỏ trước nằm trước
            cells = win_grid(st2["geo"], len(wins)); cell = {}
            for w, c in zip(wins, cells):
                if not k and (not w["vis"] or sdk >= 31): win_front(sh, w, sdk)  # đưa lên trên (cửa sổ bị màn chính che cũng hiện lại)
                kw = kd.get(w["id"])                             # 23/11d: game kiểu cũ → cửa sổ đúng tỉ lệ hình game trong ô (win_shape)
                cell[w["id"]] = win_shape(st2["geo"], c, kw["fixed"]) if shp(kw) else c
                resize(w, cell[w["id"]])
            st2 = win_turned(sh, st2, sleep)                    # màn xoay muộn → xếp lại theo hướng mới
            if not st2: break
        fixui([(w, cell[w["id"]]) for w in wins if w["id"] in cell])     # 23/11e
        redo = [dict(w, b=cell[w["id"]]) for w in wins if kd.get(w["id"], {}).get("old")
                and (w["id"] not in before or max(abs(a - b) for a, b in zip(before[w["id"]], size(cell[w["id"]]))) > 8)]
        nre = 0
        if redo:                                                # 23/11d: app kiểu cũ có ô ĐỔI CỠ → mở lại ngay trong ô mới (không thì hình tràn / hụt ô)
            order = [dict(w, b=cell.get(w["id"], w["b"])) for w in win_std(win_state(sh), "freeform")]
            nre = len(win_recreate(sh, redo, sdk, sleep, order, WIN_FREEFORM))
        win_keep(sh, wins)
        cols = len({c[0] for c in cells}); rows = len({c[1] for c in cells})
        tip = " Màn nhỏ nên tab chồng nhau — tăng 📐 Độ rộng nhỏ nhất (VD 600 dp) để tab không đè nhau." if win_overlap(cells) else ""
        note = f" {nre} game đã mở lại để vẽ vừa ô mới." if nre else ""
        return 200, {"ok": True, "n": len(wins), "re": nre, "msg": f"Đã xếp {len(wins)} tab nhỏ ({cols} cột × {rows} hàng).{note}{tip}"}
    if do == "split":                                           # 23/12h (#14) · ◫ Chia đôi màn hình: 2 app trên cùng thành 2 nửa kín màn
        apps = [t for t in st["tasks"] if t["disp"] == 0 and t["type"] in ("standard", "") and t["mode"] in ("fullscreen", "freeform")]
        if len(apps) < 2:
            return 409, {"error": "Cần mở ít nhất 2 app rồi mới chia đôi được — mở thêm app thứ hai rồi bấm lại."}
        top = apps[0]
        rest = [t for t in apps[1:] if not top["pkg"] or (t["pkg"], t["user"]) != (top["pkg"], top["user"])] or apps[1:]
        pair = [top, rest[0]]                                   # app 2 = app KHÁC gần nhất (tab trùng app do Android tự tách không tính; bản clone = user khác → vẫn là app khác); chỉ có các tab cùng 1 app thì vẫn chia 2 tab trên cùng
        before = {t["id"]: (t["mode"], size(t["b"])) for t in pair}
        fs_pair = [t for t in pair if t["mode"] == "fullscreen"]
        if fs_pair:
            home(); win_settle(sh, sleep)
            conv, bad = [], []
            for t in reversed(fs_pair):                         # dưới trước, trên sau — thử HẾT rồi mới kết luận (1 app không chuyển được chưa chắc là do máy)
                (conv if win_to(sh, t, WIN_FREEFORM, sdk, sleep, back=lambda: (home(), win_settle(sh, sleep))) else bad).append(t)
            if bad:
                for u in conv:                                  # trả app đã chuyển về toàn màn như trước khi bấm (làm hết sức)
                    if sdk < 31: home()
                    if not win_to(sh, u, WIN_FULLSCREEN, sdk, sleep, back=home):
                        resize(u, win_area(win_settle(sh, sleep)["geo"]))        # Android 12+ không về toàn màn được → phóng cửa sổ to hết màn (như ⛶ Phóng to tab)
                if sdk >= 28: sh(f"am task focus {int(top['id'])} 2>&1", 15)     # app khách đang xem lên trước lại
                if (not conv and not wins) or not win_conf_ok(st):   # không app nào thành cửa sổ + máy chưa có tab nhỏ nào, HOẶC cài đặt cửa sổ của máy vừa mới được bật ở chính lần bấm này (Android 9–11 / bo máy thật: có hiệu lực đủ sau khi khởi động lại) → đúng câu của mini
                    return 409, {"error": "Máy chưa bật được cửa sổ nhỏ — bấm ⚡ Khởi động lại máy 1 lần rồi thử lại.", "reboot": True}
                return 409, {"error": f"Chưa chia đôi được — {win_name(bad[-1])} không thu nhỏ thành cửa sổ được. Hãy chia đôi với app khác."}
        kd = kinds(); st2 = win_settle(sh, sleep)
        ids = [t["id"] for t in pair]
        for k in range(2):
            by_id = {w["id"]: w for w in win_std(st2, "freeform")}
            if any(i not in by_id for i in ids):
                return 409, {"error": "Chưa chia đôi được — 1 trong 2 app vừa đóng. Mở lại app rồi bấm Chia đôi màn hình."}
            p2 = [by_id[ids[0]], by_id[ids[1]]]
            geo = st2["geo"]
            f0_k = kd.get(ids[0])
            if f0_k and not f0_k["fixed"] and before[ids[0]][0] == "fullscreen" and pair[0]["vis"] and st["geo"]["w"] > st["geo"]["h"] and geo["w"] < geo["h"]:
                f0_k = dict(f0_k, fixed="land"); kd[ids[0]] = f0_k
            fx = [kd[i]["fixed"] if shp(kd.get(i)) else "" for i in ids]
            cells = win_split(geo, fx)
            for w, c in ((p2[1], cells[1]), (p2[0], cells[0])):
                if not k and (not w["vis"] or sdk >= 31): win_front(sh, w, sdk)
                resize(w, c)
            st2 = win_turned(sh, st2, sleep)
            if not st2: break
        fixui([(p2[0], cells[0]), (p2[1], cells[1])])
        redo = [dict(w, b=c) for w, c in zip(p2, cells) if kd.get(w["id"], {}).get("old")
                and (before[w["id"]][0] == "fullscreen" or max(abs(a - b) for a, b in zip(before[w["id"]][1], size(c))) > 8)]
        nre, redone = 0, set()
        if redo:
            cell_map = {p2[0]["id"]: cells[0], p2[1]["id"]: cells[1]}
            order = [dict(w, b=cell_map.get(w["id"], w["b"])) for w in win_std(win_state(sh), "freeform")]
            got = win_recreate(sh, redo, sdk, sleep, order, WIN_FREEFORM)
            redone = set(got.keys()); nre = len(redone)
        win_keep(sh, p2)
        fit = "ask" if any(ask(kd.get(w["id"])) and w["id"] not in redone for w in p2) else None
        a_area = win_area(geo)
        vert = (a_area[3] - a_area[1]) >= (a_area[2] - a_area[0])
        p1_lbl, p2_lbl = ("trên", "dưới") if vert else ("trái", "phải")
        note = f" {nre} game đã mở lại để vẽ vừa ô mới." if nre else ""
        tip = " Màn nhỏ nên tab chồng nhau — tăng 📐 Độ rộng nhỏ nhất (VD 600 dp) để tab không đè nhau." if win_overlap(cells) else ""
        msg = f"Đã chia đôi màn hình: {win_name(p2[0])} ({p1_lbl}) · {win_name(p2[1])} ({p2_lbl}). Bấm ⛶ Phóng to tab để đưa app đang chọn về toàn màn.{note}{tip}"
        return 200, {"ok": True, "n": 2, "ids": [p2[0]["id"], p2[1]["id"]], "b": [list(cells[0]), list(cells[1])], "re": nre, "fit": fit, "msg": msg}
    if do == "full":
        vis = [t for t in wins if t["vis"]]
        if not vis: return 409, {"error": "Chưa có tab nhỏ nào đang hiện trên màn hình."}
        t = vis[0]                                              # cửa sổ trên cùng = cửa sổ khách vừa bấm vào
        k = kinds().get(t["id"])
        if sdk < 31: home()                                      # Android 9–11: app đang ở trên cùng thì không đổi chế độ được → về màn chính trước
        if win_to(sh, t, WIN_FULLSCREEN, sdk, sleep, back=home):
            note = ""
            if k and k["old"]:                                  # 23/11d: app kiểu cũ đã dựng hình theo cỡ CỬA SỔ → mở lại để vẽ đủ toàn màn
                last = len(wins) == 1; box = {}

                def mid(dead):                                  # tab nhỏ cuối cùng + màn rộng do MÁY tự bật lúc thu nhỏ → trả mật độ cũ (app đang tắt)
                    c = win_screen(sh)
                    if last and c and win_wide_off(sh, c, only_auto=True):
                        sleep(1.5); win_settle(sh, sleep); box["sw"] = (win_screen(sh) or c)["sw"]
                    return None
                got = win_recreate(sh, [t], sdk, sleep, (), WIN_FULLSCREEN, mid).get(t["id"])
                note = (" Game đã mở lại để vẽ đủ toàn màn." if got else " Hình chưa đủ màn thì bấm Vừa khung.") \
                       + (f" Máy đã về mật độ cũ ({box['sw']} dp)." if box.get("sw") else "")
            return 200, {"ok": True, "n": len(wins) - 1, "msg": f"Đã phóng to {win_name(t)} ra toàn màn.{note}"}
        # Android 12+: lệnh không đưa cửa sổ về toàn màn được → phóng cửa sổ to hết màn (vẫn là cửa sổ; nút ▭ trên thanh tiêu đề = toàn màn thật)
        win_launch(sh, t, WIN_FREEFORM, sdk); st2 = win_settle(sh, sleep); area = win_area(st2["geo"])
        if shp(k): area = win_shape(st2["geo"], area, k["fixed"])               # game kiểu cũ / được thu hình: to hết bề ngang, phần hình đúng tỉ lệ game
        resize(t, area); fixui([(t, area)])
        if k and k["old"]:
            order = [dict(w, b=area) if w["id"] == t["id"] else w for w in win_std(win_state(sh), "freeform")]
            win_recreate(sh, [dict(t, b=area)], sdk, sleep, order, WIN_FREEFORM)
        return 200, {"ok": True, "n": len(wins), "msg": f"Đã phóng to {win_name(t)} hết màn. Muốn toàn màn như cũ: bấm nút ▭ trên thanh tiêu đề cửa sổ."}
    if do in ("grow", "shrink"):                                # 23/11c: khách tự cho cửa sổ to / nhỏ (kéo mép qua luồng hình khó trúng)
        vis = [t for t in wins if t["vis"]]
        if not vis: return 409, {"error": "Chưa có tab nhỏ nào đang hiện — thu nhỏ app (VD game) trước rồi bấm Cửa sổ to hơn / nhỏ hơn."}
        t = vis[0]                                              # cửa sổ trên cùng = cửa sổ khách vừa bấm vào
        nb = win_scale(st["geo"], t["b"], WIN_STEP if do == "grow" else 1 / WIN_STEP)
        ow, oh = t["b"][2] - t["b"][0], t["b"][3] - t["b"][1]
        if abs((nb[2] - nb[0]) - ow) < 8 and abs((nb[3] - nb[1]) - oh) < 8:
            return 409, {"error": "Cửa sổ đã to nhất rồi (hết màn) — muốn to nữa bấm Phóng to tab." if do == "grow"
                         else "Cửa sổ đã nhỏ nhất rồi (Android không cho nhỏ hơn) — muốn xếp nhiều tab hơn bấm 🖥 Màn ngang rộng."}
        resize(t, nb); fixui([(t, nb)]); win_keep(sh, [t])
        return 200, {"ok": True, "id": t["id"], "b": list(nb), "fit": ask(kinds().get(t["id"])),      # game: chỉnh cỡ xong bấm Vừa khung 1 lần
                     "msg": f"Cửa sổ {win_name(t)} đã {'to' if do == 'grow' else 'nhỏ'} hơn ({nb[2] - nb[0]}×{nb[3] - nb[1]}). Bấm tiếp để {'to' if do == 'grow' else 'nhỏ'} nữa."}
    if do in ("wide", "narrow"):                                # 23/11c: 🖥 màn NGANG RỘNG (độ rộng nhỏ nhất ≥ 600 dp + màn ngang) → màn chính nằm ngang
        wide = do == "wide"; rot = 1 if wide else 0             # như máy tính bảng, chứa nhiều tab clone; Màn dọc như cũ = trả mật độ TRƯỚC ĐÓ + màn dọc
        c = win_screen(sh)
        if not c: return 409, {"error": "Chưa đọc được màn hình máy — thử lại sau giây lát."}
        if wide:
            ch = win_wide_on(sh, c)
            if not ch:                                          # màn đã rộng sẵn (VD máy tự bật lúc thu nhỏ) mà khách tự bấm → bỏ dấu "tự bật":
                v = (sh(f"settings get global {WIN_PREV_KEY} 2>/dev/null", 10) or "").strip()      # phóng to tab cuối không tự trả mật độ nữa
                if re.match(r"\d+:\d+:a$", v): sh(f"settings put global {WIN_PREV_KEY} {v[:-2]}", 10)
        else:
            ch = win_wide_off(sh, c)
        if ch: sleep(1.5)                                       # giao diện hệ thống + màn chính dựng lại theo mật độ mới rồi mới xoay
        st2, turned = win_rot(sh, rot, sleep, inst)
        n = len(win_std(st2, "freeform"))

        def tile():                                             # xếp lại theo màn mới (app kiểu cũ có ô đổi cỡ được mở lại ngay trong ô)
            code, j = win_run(sh, "tile", sleep, inst, memo)
            return " " + j.get("msg", "") if code == 200 else ""
        tip = tile() if n else ""
        v = (sh(WIN_ROT_SH, 10) or "").strip()
        if v in ("0", "1", "2", "3") and v != str(rot):             # máy chậm: giao diện hệ thống dựng lại MUỘN rồi trả khoá xoay → khoá lại + xếp lại
            st2, turned = win_rot_lock(sh, rot, sleep, 8, 4.5)
            if n: tip = tile() or tip
        c2 = win_screen(sh) or c
        if wide:
            msg = (f"Đã bật màn NGANG RỘNG ({c2['sw']} dp) — màn chính nằm ngang, chứa được nhiều tab hơn." if turned
                   else f"Đã đặt màn rộng ({c2['sw']} dp) + khoá ngang — màn chính của máy này không xoay ngang, app / game ngang vẫn hiện ngang.")
            k = tip.find(" Màn nhỏ nên")                            # đã rộng ≥ 600 dp mà vẫn chồng → gợi ý mức cao hơn (không nhắc lại 600 dp)
            if k >= 0: tip = tip[:k] + f" Nhiều tab nên vẫn chồng nhau một phần — tăng 📐 Độ rộng nhỏ nhất (VD {min(1600, (c2['sw'] // 200 + 1) * 200)} dp) để chứa thêm."
        else:
            msg = f"Đã trả màn DỌC như cũ ({c2['sw']} dp)."
        return 200, {"ok": True, "wide": wide, "sw": c2["sw"], "turned": turned, "n": n, "msg": msg + tip}
    if do == "refit":                                           # 🖼 Vừa khung: mở lại app trên cùng theo đúng cỡ đang có (cửa sổ nhỏ, hoặc app toàn màn)
        vis = [t for t in wins if t["vis"]]
        fulls = [t for t in win_std(st, "fullscreen") if t["vis"]]
        if not vis and not fulls:
            return 409, {"error": "Chưa có tab nhỏ nào đang hiện — thu nhỏ app (VD game) trước rồi bấm Mở lại vừa khung."}
        if sdk < WIN_REFIT_SDK:
            return 409, {"error": "Máy Android 9 chưa mở lại vừa khung được (Android 9 xoay màn theo game nên cửa sổ bị lệch) — game vẫn chạy, "
                                  "chưa tắt gì. Bấm Phóng to tab để chơi toàn màn, hoặc dùng máy Android 12 / 15 (game tự vừa khung)."}
        if not vis:                                             # không có tab nhỏ đang hiện → app toàn màn trên cùng (VD vừa bấm ▭ trên thanh tiêu đề)
            t = fulls[0]
            got = win_recreate(sh, [t], sdk, sleep, (), WIN_FULLSCREEN).get(t["id"])
            if not got: return 409, {"error": f"Chưa mở lại được {win_name(t)} — tắt app rồi mở lại từ màn chính."}
            return 200, {"ok": True, "id": got["id"], "msg": f"Đã mở lại {win_name(t)} toàn màn — game vẽ đủ màn (game vừa khởi động lại, vào lại trận nếu cần)."}
        t = vis[0]                                              # cửa sổ trên cùng = cửa sổ khách vừa bấm vào
        d = win_recreate(sh, [t], sdk, sleep, wins, WIN_FREEFORM).get(t["id"]) \
            or win_refit(sh, t, sdk, sleep, st["geo"].get("dpi") or 320, st["geo"])      # app không tắt nền được → cách cũ: tắt hẳn rồi mở lại vào cửa sổ
        if not d: return 409, {"error": f"Chưa mở lại được {win_name(t)} trong cửa sổ — thử lại, hoặc mở app rồi bấm Thu nhỏ tab."}
        win_keep(sh, [d]); fixui([(d, d["b"])])
        c = win_screen(sh)
        tip = " Hình vẫn bị cắt thì bấm Màn ngang rộng cho cửa sổ đủ chỗ." if c and c["sw"] < WIN_WIDE_SW else ""
        return 200, {"ok": True, "id": d["id"], "b": list(d["b"]),
                     "msg": f"Đã mở lại {win_name(t)} ngay trong cửa sổ — game vẽ vừa khung (game vừa khởi động lại, vào lại trận nếu cần).{tip}"}
    return 400, {"error": "Thiếu việc cần làm (thu nhỏ / sắp xếp / phóng to / mở lại vừa khung / to hơn / nhỏ hơn / màn ngang rộng)."}


# ---------------- Admin: cài 1 APK vào nhiều máy cùng lúc ----------------
APK_EXT = (".apk", ".apks", ".apkm", ".xapk")
ADMIN_FILES = {}          # mã file → (đường dẫn, tên)
CLONE_MAX = 6             # 10/12p · tối đa số bản clone / app / máy (Android 12 MuMu chỉ 2: 1 hồ sơ "managed" + 1 hồ sơ "CLONE" — xem clone_cap)


def apk_min_sdk(path):
    """Đọc minSdkVersion (bản Android thấp nhất app cần) từ file .apk / gói .apks. Không đọc được → 0 (coi như cài được)."""
    import zipfile, struct
    try:
        with zipfile.ZipFile(path) as z:
            data = None
            if "AndroidManifest.xml" in z.namelist(): data = z.read("AndroidManifest.xml")
            else:
                ns = [n for n in z.namelist() if n.lower().endswith(".apk") and "/" not in n.strip("/")]
                ns.sort(key=lambda n: (0 if n.lower() in ("base.apk",) else 1 if "split" not in n.lower() else 2, n))
                if ns:
                    import io
                    with zipfile.ZipFile(io.BytesIO(z.read(ns[0]))) as b: data = b.read("AndroidManifest.xml")
        if not data: return 0
        strs, resmap, off = [], [], 8
        while off + 8 <= len(data):
            typ, hsz, sz = struct.unpack_from("<HHI", data, off)
            if sz < 8: break
            if typ == 0x0001:                                  # bảng chữ
                cnt, _, flags, sstart = struct.unpack_from("<IIII", data, off + 8)
                utf8 = flags & 0x100
                for i in range(cnt):
                    p = off + struct.unpack_from("<I", data, off + hsz + i * 4)[0] + sstart
                    if utf8:
                        n = data[p]; p += 2 if n & 0x80 else 1
                        n = data[p]; q = p + (2 if n & 0x80 else 1)
                        if n & 0x80: n = ((n & 0x7f) << 8) | data[p + 1]
                        strs.append(data[q:q + n].decode("utf-8", "replace"))
                    else:
                        n = struct.unpack_from("<H", data, p)[0]
                        strs.append(data[p + 2:p + 2 + n * 2].decode("utf-16le", "replace"))
            elif typ == 0x0180:
                resmap = list(struct.unpack_from("<%dI" % ((sz - 8) // 4), data, off + 8))
            elif typ == 0x0102:                                # thẻ mở
                name = struct.unpack_from("<I", data, off + 20)[0]
                if 0 <= name < len(strs) and strs[name] == "uses-sdk":
                    astart, asize, acnt = struct.unpack_from("<HHH", data, off + 24)
                    for i in range(acnt):
                        a = off + 16 + astart + i * asize
                        an = struct.unpack_from("<I", data, a + 4)[0]
                        dtype, val = data[a + 15], struct.unpack_from("<I", data, a + 16)[0]
                        if (an < len(resmap) and resmap[an] == 0x0101020c) or (an < len(strs) and strs[an] == "minSdkVersion"):
                            return val if dtype in (0x10, 0x11) else int(strs[val]) if dtype == 0x03 and strs[val].isdigit() else 0
                    return 1
            off += sz
    except Exception:
        return 0
    return 0

_MINSDK = {}
def min_sdk(path):
    k = (path, os.path.getmtime(path))
    if k not in _MINSDK: _MINSDK[k] = apk_min_sdk(path)
    return _MINSDK[k]

def for_sdk(fname, path, sdk):
    """App trong kho có chạy được trên máy SDK này không. File tên có '-sdkNN-' (lấy riêng cho Android cũ) chỉ dành cho đúng máy SDK đó;
    file thường bị ẩn trên máy cũ nếu cần Android mới hơn, và nhường chỗ cho bản '-sdkNN-' cùng tên nếu có."""
    if not sdk: return True
    m = re.search(r"-sdk(\d+)-", fname)
    if m: return int(m.group(1)) == sdk
    return min_sdk(path) <= sdk

# ---------- 🛍 KHO APP: app hay dùng (Termux, MT Manager, ZArchiver…) — máy chủ tự tải TỪ TRANG CHÍNH CHỦ, lưu ở ~/kho-app, khách cài 1 chạm ----------
# KHÔNG lấy ở trang mirror. Mỗi app: nguồn chính chủ + tên gói phải khớp (file tải về mà tên gói khác → bỏ, không cài).
# Tải lần đầu (vài giây – 1 phút), máy sau cài ngay từ bản đã lưu; 12 giờ xem lại nguồn 1 lần để lấy bản mới. Admin vẫn bỏ thêm app riêng vào ~/apk-cai-san.
KHO_APPS = [
    {"id": "termux", "name": "Termux", "pkg": "com.termux", "icon": "⌨️",
     "desc": "Dòng lệnh Linux: pkg, python, git, ssh… (dùng chung với Root)", "desc_en": "Linux terminal: pkg, python, git, ssh…",
     "src": "github", "repo": "termux/termux-app", "asset": r"^termux-app_v[\w.\-]+\+(?:apt-android-7-)?github-debug_({abi})\.apk$", "sums": r"sha256sums$",
     "home": "https://github.com/termux/termux-app"},
    {"id": "mt", "name": "MT Manager", "pkg": "bin.mt.plus", "icon": "🗂️",
     "desc": "Quản lý file 2 cửa sổ, sửa file, giải nén, xem APK", "desc_en": "Dual-pane file manager, editor, archives",
     "src": "page", "page": "https://mt.cc/download/", "link": r"https://pan\.mt2\.cn/apk/(\d+)(?![\w/])", "home": "https://mt.cc"},
    {"id": "zarchiver", "name": "ZArchiver", "pkg": "ru.zdevs.zarchiver", "icon": "🗜️",
     "desc": "Giải nén / nén zip, rar, 7z, cài file .xapk / .apks", "desc_en": "Extract / create zip, rar, 7z; install .xapk / .apks",
     "src": "page", "page": "https://zdevs.ru/en/za/apk.html", "link": r"(?:https://zdevs\.ru)?/files/za/ZArchiver_(\d+(?:_\d+)*)_({abi})_release\.apk",   # 10/12z: trang đổi sang link tương đối
     "home": "https://zdevs.ru"},
]
KHO_ABI_ALIAS = {"x86_64": ["x86_64"], "x86": ["x86"], "arm64-v8a": ["arm64-v8a", "arm64"], "armeabi-v7a": ["armeabi-v7a", "armeabi"]}
KHO_MAX = 300 * 1024 * 1024
KHO_RECHECK = 12 * 3600
_KHO_LOCK = {a["id"]: threading.Lock() for a in KHO_APPS}

def kho_dir():
    d = os.path.join(HOME, "kho-app"); os.makedirs(d, exist_ok=True); return d

def _kho_get(url, accept=None, limit=4 * 1024 * 1024):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CloudBlue-Kho", **({"Accept": accept} if accept else {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        if not r.geturl().lower().startswith("https://"): raise RuntimeError("nguồn chuyển sang http không an toàn")
        return r.read(limit + 1)[:limit]

def _kho_abis(port):
    """Loại chip máy hỗ trợ, theo thứ tự ưu tiên (x86_64 trước — chạy thẳng, không qua dịch ARM)."""
    l = out(shell(port, "getprop ro.product.cpu.abilist", 15)).strip() or out(shell(port, "getprop ro.product.cpu.abi", 15)).strip()
    abis = [x.strip() for x in l.split(",") if x.strip()] or ["x86_64", "x86", "arm64-v8a"]
    return abis + ["universal"]

def _kho_resolve(app, abis):
    """Tìm bản mới nhất ở nguồn chính chủ cho đúng loại chip → (phiên bản, link tải, sha256 hoặc '', loại chip)."""
    if app["src"] == "github":
        j = json.loads(_kho_get(f"https://api.github.com/repos/{app['repo']}/releases/latest", "application/vnd.github+json").decode())
        assets = j.get("assets") or []
        for abi in abis:
            for a in assets:
                if re.match(app["asset"].replace("{abi}", re.escape(abi)), a.get("name") or ""):
                    sha = (a.get("digest") or "").split("sha256:", 1)[-1] if str(a.get("digest") or "").startswith("sha256:") else ""
                    for sm in ([] if sha else [x for x in assets if re.search(app.get("sums") or "^$", x.get("name") or "")]):
                        for ln in _kho_get(sm["browser_download_url"]).decode(errors="ignore").splitlines():   # file tổng sha256 đi kèm bản phát hành
                            if ln.strip().endswith(a["name"]): sha = ln.split()[0].lower(); break
                        if sha: break
                    return str(j.get("tag_name") or "?"), a["browser_download_url"], sha, abi
        raise RuntimeError("bản phát hành mới nhất không có file hợp loại chip máy")
    html = _kho_get(app["page"]).decode(errors="ignore")
    if app["id"] == "mt":
        m = re.search(app["link"], html)
        if not m: raise RuntimeError("trang tải không còn link như cũ")
        return m.group(1), m.group(0), "", "universal"
    found = {}
    for m in re.finditer(app["link"].replace("{abi}", r"[\w\-]+"), html):
        ver = tuple(int(x) for x in m.group(1).split("_")); abi = m.group(2)
        if ver > found.get(abi, ((), ""))[0]: found[abi] = (ver, urllib.parse.urljoin(app["page"], m.group(0)))   # link tương đối → đủ https://…
    for abi in abis:
        for a2, alias in KHO_ABI_ALIAS.items():
            if abi in alias and a2 in found: return ".".join(map(str, found[a2][0])), found[a2][1], "", a2
    raise RuntimeError("trang tải không có bản hợp loại chip máy")

def apk_package(path):
    """Tên gói (package) trong AndroidManifest.xml của file .apk · không đọc được → ''."""
    import zipfile, struct
    try:
        with zipfile.ZipFile(path) as z: data = z.read("AndroidManifest.xml")
        strs, off = [], 8
        while off + 8 <= len(data):
            typ, hsz, sz = struct.unpack_from("<HHI", data, off)
            if sz < 8: break
            if typ == 0x0001:
                cnt, _, flags, sstart = struct.unpack_from("<IIII", data, off + 8)
                utf8 = flags & 0x100
                for i in range(cnt):
                    p_ = off + struct.unpack_from("<I", data, off + hsz + i * 4)[0] + sstart
                    if utf8:
                        n = data[p_]; p_ += 2 if n & 0x80 else 1
                        n = data[p_]; q = p_ + (2 if n & 0x80 else 1)
                        if n & 0x80: n = ((n & 0x7f) << 8) | data[p_ + 1]
                        strs.append(data[q:q + n].decode("utf-8", "replace"))
                    else:
                        n = struct.unpack_from("<H", data, p_)[0]
                        strs.append(data[p_ + 2:p_ + 2 + n * 2].decode("utf-16le", "replace"))
            elif typ == 0x0102:
                name = struct.unpack_from("<I", data, off + 20)[0]
                if 0 <= name < len(strs) and strs[name] == "manifest":
                    astart, asize, acnt = struct.unpack_from("<HHH", data, off + 24)
                    for i in range(acnt):
                        a = off + 16 + astart + i * asize
                        an, raw = struct.unpack_from("<II", data, a + 4)
                        if an < len(strs) and strs[an] == "package":
                            if raw < len(strs): return strs[raw]
                            dtype, val = data[a + 15], struct.unpack_from("<I", data, a + 16)[0]
                            return strs[val] if dtype == 0x03 and val < len(strs) else ""
                    return ""
            off += sz
    except Exception:
        return ""
    return ""

def kho_meta(app_id):
    try: return json.load(open(os.path.join(kho_dir(), app_id + ".json"), encoding="utf-8"))
    except Exception: return {}

def kho_fetch(app, abis, say=None):
    """Bản đã lưu còn mới (≤ 12 giờ, đúng loại chip) → dùng luôn; không thì hỏi nguồn chính chủ, có bản mới thì tải về + kiểm tra.
       Nguồn lỗi mà đã có bản lưu → dùng bản lưu. Trả đường dẫn file .apk."""
    d = kho_dir()
    with _KHO_LOCK[app["id"]]:
        m = kho_meta(app["id"]); fp = os.path.join(d, m.get("file") or "_")
        have = bool(m.get("file")) and os.path.isfile(fp) and (m.get("abi") in abis)
        if have and time.time() - float(m.get("checked") or 0) < KHO_RECHECK: return fp
        try:
            ver, url, sha, abi = _kho_resolve(app, abis)
        except Exception as e:
            if have: return fp
            raise RuntimeError(f"Không lấy được {app['name']} từ trang chính chủ ({e}). Thử lại sau ít phút.")
        if have and m.get("ver") == ver and m.get("abi") == abi:
            m["checked"] = time.time(); json.dump(m, open(os.path.join(d, app["id"] + ".json"), "w", encoding="utf-8")); return fp
        if say: say(f"Đang tải {app['name']} {ver} từ trang chính chủ (lần đầu ~vài chục giây)…")
        fn = f"{app['id']}-{re.sub(r'[^0-9A-Za-z.]+', '_', ver)}-{abi}.apk"; tmp = os.path.join(d, fn + ".part")
        h = hashlib.sha256(); n = 0
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) CloudBlue-Kho"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
            if not r.geturl().lower().startswith("https://"): raise RuntimeError("nguồn chuyển sang http không an toàn — không tải")
            while True:
                b = r.read(1 << 20)
                if not b: break
                n += len(b)
                if n > KHO_MAX: raise RuntimeError("file quá lớn, không giống app")
                h.update(b); f.write(b)
        try:
            if sha and h.hexdigest() != sha.lower(): raise RuntimeError("file tải về sai mã kiểm tra sha256 — không cài")
            pk = apk_package(tmp)
            if pk != app["pkg"]: raise RuntimeError(f"file tải về không phải {app['name']} (gói {pk or '?'}) — không cài")
            os.replace(tmp, os.path.join(d, fn))
        finally:
            if os.path.exists(tmp): os.remove(tmp)
        old = m.get("file")
        json.dump({"file": fn, "ver": ver, "abi": abi, "sha256": h.hexdigest(), "size": n, "url": url, "checked": time.time()},
                  open(os.path.join(d, app["id"] + ".json"), "w", encoding="utf-8"))
        if old and old != fn:
            try: os.remove(os.path.join(d, old))
            except OSError: pass
        log(f"kho: tải {app['name']} {ver} ({abi}, {n // 1024} KB, sha256 {h.hexdigest()[:16]}…) từ {url}")
        return os.path.join(d, fn)

def _play_open(port, pkg):
    """31/12r1 · #142: mở trang gói trên CH Play (dùng chung cho /play và Kho game máy thật)."""
    # 29/12 · #131: máy có TapTap / kho khác cũng nhận link market:// → Android hỏi « Mở bằng » → chỉ đích danh CH Play; CH Play không có / đang tắt → mở như cũ
    return shell(port, MAIN_SH + "V='-a android.intent.action.VIEW -d market://details?id=" + pkg + "'; case \"$(am start $D -p com.android.vending $V 2>&1)\" in "
                       "*rror*|*nable*to*resolve*) am start $D $V ;; esac", 20)

def _play_read(port, tries=5):
    """31/12r3 · #143: đọc màn hình trang chi tiết CH Play qua uiautomator dump rồi dịch bằng realtools.play_say.
    Máy đang ở màn ngang thì từ lượt thứ 2 trở đi tự vuốt nhẹ 1 lần (realtools.play_swipe) để đọc câu báo nằm dưới mép màn;
    sau khi vuốt không nhận 'ok' / 'have' (tránh đọc nhầm nút của thiết bị khác)."""
    if not realtools: return ""
    keo = False
    for i in range(tries):
        time.sleep(1.6 if i else 2.6)                         # lần đầu chờ lâu hơn: trang game mở trước đó còn trên màn thì đọc nhầm
        try:
            o = out(shell(port, "U=/data/local/tmp/cbplay.xml; rm -f $U; uiautomator dump $U >/dev/null 2>&1; cat $U 2>/dev/null; rm -f $U", 20))
            s = realtools.play_say(o)
            if s and (not keo or s not in ("ok", "have")): return s
            if not keo and i >= 1:
                v = realtools.play_swipe(o)
                if v:
                    keo = True
                    shell(port, "input swipe %d %d %d %d 700" % v, 10)
        except Exception:
            pass
    return ""

def pre_dir():
    import glob
    for d in [os.path.join(os.path.dirname(os.path.abspath(__file__)), "apk-cai-san"), os.path.join(HOME, "apk-cai-san")] + sorted(glob.glob("/home/*/apk-cai-san")):
        if os.path.isdir(d): return d
    d = os.path.join(HOME, "apk-cai-san"); os.makedirs(d, exist_ok=True); return d


def stage_pkg(path, name):
    """Chép gói vào container điều khiển 1 lần → trả về danh sách file .apk bên trong (để cài cho nhiều máy)."""
    import zipfile, tempfile
    tag = secrets.token_hex(5)
    if name.lower().endswith(".apk"):
        dst = f"/tmp/bulk_{tag}.apk"
        r = subprocess.run(["docker", "cp", path, f"{WSNAME}:{dst}"], capture_output=True, timeout=900)
        if r.returncode: raise RuntimeError("Không chép được file: " + out(r)[-200:])
        return [dst], dst
    d = tempfile.mkdtemp(prefix="bulk_", dir=UP_DIR)
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".apk") and "/" not in n.strip("/")]
            if not names: raise RuntimeError("Gói không có file .apk bên trong.")
            for n in names: z.extract(n, d)
        dst = f"/tmp/bulk_{tag}"
        r = subprocess.run(["docker", "cp", d, f"{WSNAME}:{dst}"], capture_output=True, timeout=900)
        if r.returncode: raise RuntimeError("Không chép được file: " + out(r)[-200:])
        return [f"{dst}/{n}" for n in names], dst
    except zipfile.BadZipFile:
        raise RuntimeError("File gói hỏng hoặc bị mã hoá.")
    finally:
        shutil.rmtree(d, ignore_errors=True)


def bulk_install(jid, fid, ids, every, keep):
    path, name = ADMIN_FILES.get(fid, (None, None))
    if not path or not os.path.exists(path): raise RuntimeError("File đã hết hạn, tải lên lại.")
    q = "cloud_phones?status=eq.active&select=id,name,port,container,node" + ("" if every else "&id=in.(" + ",".join(ids) + ")")
    rows = [r for r in (sb_get("/rest/v1/" + q) or []) if r.get("port") and on_node(r) and local_row(r)]     # 30/11e: chỉ máy nằm trên máy chủ này
    if not rows:
        if keep: shutil.copy(path, os.path.join(pre_dir(), name))
        return "Server này chưa có máy nào cần cài" + (" · đã lưu cài sẵn cho máy mới" if keep else "")
    if keep:
        shutil.copy(path, os.path.join(pre_dir(), name)); JOBS[jid]["msg"] = "Đã thêm vào app cài sẵn cho máy mới…"
    files, dst = stage_pkg(path, name)
    ok, bad, lock = [], [], threading.Lock()
    def one(r):
        args = (["install", "-r", "-g", files[0]] if len(files) == 1 else ["install-multiple", "-r", "-g"] + files)
        try:
            res = adb(r["port"], args, timeout=900); o = out(res)
            good = "Success" in o
        except Exception as e:
            good, o = False, str(e)
        if good and keep:                                    # đánh dấu "đã cài sẵn" (qua adb: chạy được cả máy thường lẫn máy GPU)
            try: adb(r["port"], ["shell", "touch /data/local/tmp/.cp_pre_" + re.sub(r"[^\w.-]", "_", name)], timeout=60)
            except Exception: pass
        with lock:
            (ok if good else bad).append(r["name"] if good else f"{r['name']}: {install_err(o)[:140]}")
            JOBS[jid]["msg"] = f"Đang cài {len(ok) + len(bad)}/{len(rows)} máy… (lỗi {len(bad)})"
            JOBS[jid]["done"], JOBS[jid]["total"] = len(ok) + len(bad), len(rows)
    try:
        ths = []
        for r in rows:                                        # cài song song tối đa 4 máy
            while sum(t.is_alive() for t in ths) >= 4: time.sleep(0.3)
            t = threading.Thread(target=one, args=(r,), daemon=True); t.start(); ths.append(t)
        for t in ths: t.join()
    finally:
        subprocess.run(["docker", "exec", WSNAME, "rm", "-rf", dst], capture_output=True, timeout=60)
    JOBS[jid]["fails"] = bad[:50]
    return f"Đã cài {name} cho {len(ok)}/{len(rows)} máy" + (f" · lỗi {len(bad)} máy" if bad else "") + (" · máy mới tạo sẽ tự có" if keep else "")

def public_host(host):
    try:
        infos = socket.getaddrinfo(host, None)
    except Exception:
        return False
    return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlparse(newurl)
        if u.scheme not in ("http", "https") or not public_host(u.hostname or ""):
            raise urllib.error.URLError("Link chuyển hướng tới địa chỉ không hợp lệ")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def direct_link(url):
    """Đổi link trang chia sẻ thành link tải thẳng (Google Drive, Dropbox)."""
    m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:[^#]*&)?id=)([\w-]{20,})", url)
    if m: return "https://drive.usercontent.google.com/download?id=" + m.group(1) + "&export=download&confirm=t"
    if re.match(r"^https?://(www\.)?dropbox\.com/", url): return re.sub(r"([?&])dl=0", r"\1dl=1", url) if "dl=0" in url else url + ("&" if "?" in url else "?") + "dl=1"
    return url

def download(url, jid, _hop=0):
    url = direct_link(url)
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname or not public_host(u.hostname):
        raise RuntimeError("Link không hợp lệ (chỉ nhận link http/https công khai).")
    opener = urllib.request.build_opener(SafeRedirect)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 11) CloudPhone"})
    with opener.open(req, timeout=60) as r:
        total = int(r.headers.get("Content-Length") or 0)
        if total > MAX_FILE: raise RuntimeError("File quá lớn (tối đa 4GB).")
        cd = r.headers.get("Content-Disposition") or ""
        m = re.search(r"filename\*?=(?:UTF-8'')?\"?([^\";]+)", cd)
        name = safe_name(urllib.parse.unquote(m.group(1)) if m else urllib.parse.unquote(os.path.basename(urllib.parse.urlparse(r.geturl()).path)))
        if "android.package-archive" in (r.headers.get("Content-Type") or "") and not name.lower().endswith(".apk"):
            name += ".apk"
        if "text/html" in (r.headers.get("Content-Type") or ""):      # link trang web chứ không phải file
            page = r.read(3 * 1024 * 1024).decode("utf-8", "replace")
            m2 = re.search(r'href="(https?://download[^"]*\.mediafire\.com/[^"]+)"', page) or re.search(r'id="downloadButton"[^>]*href="(https?://[^"]+)"', page)
            if m2 and _hop < 2: return download(m2.group(1).replace("&amp;", "&"), jid, _hop + 1)
            if "drive.usercontent.google.com" in url or "accounts.google.com" in r.geturl():
                raise RuntimeError("Không tải được từ Google Drive — hãy chia sẻ file ở chế độ \"Bất kỳ ai có đường liên kết\".")
            raise RuntimeError("Link này là TRANG WEB, không phải link tải file. Mở link trên máy tính, bấm nút Tải xuống, rồi copy link tải thật (thường kết thúc bằng .apk) dán vào đây — hoặc tải file về rồi dùng nút \"Tải file / APK\".")
        path = os.path.join(UP_DIR, "dl_" + secrets.token_hex(6))
        # 10/12q · file lớn + máy chủ nguồn cho tải theo đoạn → tải song song nhiều kết nối (Drive / MediaFire / CDN giới hạn tốc độ MỖI kết nối)
        final = r.geturl()
        if total >= DL_SPLIT_MIN and DL_CONNS > 1 and "bytes" in (r.headers.get("Accept-Ranges") or "bytes").lower():
            try:
                r.close()
                pdl(opener, final, path, total, jid, name)
                return path, name
            except Exception as e:
                log("tải song song lỗi → tải 1 kết nối", str(e)[:200])
                try: os.remove(path)
                except OSError: pass
                return download_one(opener, final, path, name, jid)
        got, t_dl = 0, time.time()
        with open(path, "wb") as f:
            while True:
                b = r.read(1024 * 1024)
                if not b: break
                got += len(b)
                if got > MAX_FILE: f.close(); os.remove(path); raise RuntimeError("File quá lớn (tối đa 4GB).")
                f.write(b)
                _dl_msg(jid, got, total, t_dl)
    return path, name


DL_CONNS = 8                         # 10/12q · số kết nối tải song song (cài từ link)
DL_SPLIT_MIN = 8 * 1024 * 1024       # file từ 8MB trở lên mới chia đoạn
DL_SEG = 8 * 1024 * 1024             # mỗi đoạn 8MB (kết nối nhanh lấy thêm đoạn → không bị 1 kết nối chậm kéo cả file)


class _NotRanged(Exception):
    pass


def _dl_msg(jid, got, total, t0):
    if not jid or jid not in JOBS: return
    sp = got / max(0.5, time.time() - t0) / 1048576
    JOBS[jid]["msg"] = f"Đang tải về server… {got // 1048576}MB" + (f"/{total // 1048576}MB" if total else "") + (f" · {sp:.1f} MB/s" if sp >= 0.1 else "")


def pdl(opener, url, path, total, jid=None, name="", conns=None):
    """10/12q · tải 1 file bằng nhiều kết nối (HTTP Range), mỗi kết nối lấy lần lượt các đoạn DL_SEG; rớt mạng thì tải tiếp
    đúng chỗ (3 lần / đoạn). Nguồn không trả 206 đúng đoạn → _NotRanged (gọi lại bản 1 kết nối)."""
    conns = max(1, min(16, int(conns or DL_CONNS)))
    with open(path, "wb") as f: f.truncate(total)
    segs = [(a, min(total, a + DL_SEG) - 1) for a in range(0, total, DL_SEG)]
    lock, st = threading.Lock(), {"got": 0, "i": 0, "err": None}
    t0 = time.time()
    def worker():
        try:
            with open(path, "r+b") as fh:
                while True:
                    with lock:
                        if st["err"] or st["i"] >= len(segs): return
                        a, b = segs[st["i"]]; st["i"] += 1
                    pos, tries = a, 0
                    while pos <= b:
                        try:
                            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 11) CloudPhone", "Range": f"bytes={pos}-{b}"})
                            with opener.open(req, timeout=60) as rr:
                                cr = rr.headers.get("Content-Range") or ""
                                if rr.status != 206 or not cr.startswith(f"bytes {pos}-"): raise _NotRanged(f"{rr.status} {cr[:60]}")
                                fh.seek(pos)
                                while pos <= b:
                                    blk = rr.read(min(1024 * 1024, b - pos + 1))
                                    if not blk: break
                                    fh.write(blk); pos += len(blk)
                                    with lock: st["got"] += len(blk)
                            if pos <= b: raise IOError("mất kết nối giữa đoạn")
                        except _NotRanged: raise
                        except Exception:
                            tries += 1
                            if tries > 3 or st["err"]: raise
                            time.sleep(1.5 * tries)
        except Exception as e:
            with lock: st["err"] = st["err"] or e
    th = [threading.Thread(target=worker, daemon=True) for _ in range(min(conns, len(segs)))]
    for t in th: t.start()
    while any(t.is_alive() for t in th):
        for t in th: t.join(1.0)
        _dl_msg(jid, st["got"], total, t0)
    if st["err"]: raise st["err"]
    if st["got"] < total or os.path.getsize(path) != total: raise IOError(f"thiếu dữ liệu {st['got']}/{total}")
    return time.time() - t0


def download_one(opener, url, path, name, jid=None):
    """Tải 1 kết nối (nguồn không cho chia đoạn) — giữ như cũ + hiện tốc độ."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Linux; Android 11) CloudPhone"})
    got, t0 = 0, time.time()
    with opener.open(req, timeout=60) as r, open(path, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            b = r.read(1024 * 1024)
            if not b: break
            got += len(b)
            if got > MAX_FILE: f.close(); os.remove(path); raise RuntimeError("File quá lớn (tối đa 4GB).")
            f.write(b); _dl_msg(jid, got, total, t0)
    return path, name


def dl_bench(mb=200, conns=8, url=""):
    """10/12q · CHỈ ADMIN: đo tốc độ tải của MÁY CHỦ — 1 kết nối vs `conns` kết nối (Cloudflare speed, hoặc link riêng có Range)."""
    opener = urllib.request.build_opener(SafeRedirect)
    n = int(mb) * 1048576; res = {}
    for k in (1, conns):
        t0, got = time.time(), [0]
        def one(nb, off):
            u = url or f"https://speed.cloudflare.com/__down?bytes={nb}"
            h = {"User-Agent": "Mozilla/5.0 CloudPhone"}
            if url: h["Range"] = f"bytes={off}-{off + nb - 1}"
            try:
                with opener.open(urllib.request.Request(u, headers=h), timeout=60) as r:
                    while True:
                        b = r.read(1024 * 1024)
                        if not b: break
                        got[0] += len(b)
                        if time.time() - t0 > 60: break
            except Exception as e: res.setdefault("err", str(e)[:160])
        part = n // k
        th = [threading.Thread(target=one, args=(part, i * part), daemon=True) for i in range(k)]
        for t in th: t.start()
        for t in th: t.join(70)
        dt = max(0.01, time.time() - t0)
        res[f"c{k}"] = {"MB": round(got[0] / 1048576, 1), "s": round(dt, 1), "MBps": round(got[0] / dt / 1048576, 2)}
    return res


def wait_ready(container, port):
    t0 = time.time()
    while time.time() - t0 < 300:             # hỏi qua adb → dùng được cho cả máy thường (redroid) lẫn máy GPU
        try:
            subprocess.run(["docker", "exec", WSNAME, "adb", "connect", f"127.0.0.1:{port}"], capture_output=True, timeout=20)
            r = adb(port, ["shell", "getprop", "sys.boot_completed"], 20)
            if (r.stdout or b"").strip() == b"1": break
        except Exception: pass
        time.sleep(5)
    for _ in range(6):
        subprocess.run(["docker", "exec", WSNAME, "adb", "connect", f"127.0.0.1:{port}"], capture_output=True, timeout=20)
        r = adb(port, ["get-state"], 20)
        if (r.stdout or b"").strip() == b"device": return True
        time.sleep(4)
    return False


# Đoạn chèn vào trang ws-scrcpy: hình khít khung + độ nét/FPS + báo trạng thái + nhận lệnh phím
INJECT_JS = '/* Chèn vào trang ws-scrcpy (qua cpapi): hình khít khung, độ nét/FPS theo máy, báo trạng thái, nhận lệnh phím từ trang blueroblox. */\n(function () {\n  "use strict";\n  var PARENTS = ["https://blueroblox.shop", "https://www.blueroblox.shop"];\n  var H = new URLSearchParams(location.hash.replace(/^#!?/, ""));\n  if (H.get("action") !== "stream") return;\n  var Q = H.get("cpq") || "bal";\n  var FPS = Math.max(10, Math.min(120, +H.get("cpfps") || 30));\n  var RW = +H.get("cpw") || 720, RH = +H.get("cph") || 1280;\n  //            cạnh dài tối đa, bitrate, FPS tối đa\n  // Máy ảo nén video bằng CPU → hình càng to / FPS càng cao càng trễ. Mặc định (bal) ưu tiên ÍT TRỄ như UgPhone.\n  var CO;   // tuỳ chọn bộ nén (LDPlayer: ưu tiên thời gian thực → ít trễ)\n  var PRE = { eco: [720, 1200000, 24], bal: [960, 2500000, 30], hd: [1280, 5000000, 60] }[Q] || [960, 2500000, 30];\n  // Máy MEmu (Windows, cổng 21503+): Siêu nét = 1280 · 4 Mbps · 30 FPS (MEmu nén hình bằng CPU: 60 FPS/8 Mbps làm bộ nén không theo kịp → giật); Tiết kiệm / Ít trễ gửi hình nhỏ cho mượt\n  if (/127\\.0\\.0\\.1:2\\d{4}$/.test(H.get("udid") || "")) PRE = Q === "hd" ? [1280, 4000000, 30] : [Math.min(PRE[0], 720), Math.min(PRE[1], 1800000), Math.min(PRE[2], 30)];\n  // Máy LDPlayer (cổng 5555+): 60 FPS · 2 Mbps (nhiều khung nhỏ → hình bám theo tay nhanh hơn; 3,5 Mbps làm nghẽn) + bộ nén ưu tiên thời gian thực\n  else if (/127\\.0\\.0\\.1:5[5-9]\\d\\d$/.test(H.get("udid") || "")) { PRE = Q === "hd" ? [1280, 4000000, 30] : [Math.min(PRE[0], 720), Math.min(PRE[1], 1800000), Math.min(PRE[2], 30)]; FPS = 120; }   /* LDPlayer: dùng Y HỆT mức của MEmu (720 · 1,8 Mbps · 30) — mức MEmu chạy mượt */\n  var M = Math.min(PRE[0], Math.max(RW, RH)); M -= M % 8;\n  var F = Math.min(FPS, PRE[2]);\n  var VS = JSON.stringify({ bitrate: PRE[1], maxFps: F, frameRate: F, iFrameInterval: 2, codecOptions: CO, bounds: { width: M, height: M },\n    maxSize: M, sendFrameMeta: false, lockedVideoOrientation: -1, displayId: 0, crop: null });\n  var KEY = /^\\w+:127\\.0\\.0\\.1:\\d+/;\n  try {   // cài đặt hình do trang blueroblox quyết định (ws-scrcpy mặc định chỉ 480px · 24 FPS · 0.5 Mbps)\n    var gi = Storage.prototype.getItem, si = Storage.prototype.setItem;\n    Storage.prototype.getItem = function (k) { if (typeof k === "string" && KEY.test(k)) return /:fit$/.test(k) ? "false" : VS; return gi.apply(this, arguments); };\n    Storage.prototype.setItem = function (k) { if (typeof k === "string" && KEY.test(k)) return; return si.apply(this, arguments); };\n  } catch (e) {}\n  if (H.get("cpraw") === "1") {          // chế độ gốc (vẫn giữ độ nét đã chọn — ws-scrcpy gốc chỉ 480px, rất mờ): chỉ báo "trang đã tải xong", không đụng gì vào ws-scrcpy\n    if (parent !== window) for (var j = 0; j < PARENTS.length; j++) { try { parent.postMessage({ cp: 1, n: H.get("cpn") || "", t: "boot", raw: 1 }, PARENTS[j]); } catch (e) {} }\n    return;\n  }\n\n  document.documentElement.classList.add("cp-embed");\n  var SID = H.get("cpn") || "";\n  function post(m) {\n    m.cp = 1; m.n = SID;\n    try { if (window.BRApp && BRApp.onEvent) BRApp.onEvent(JSON.stringify(m)); } catch (e) {}   // app Android BlueRoblox\n    if (parent === window) return;\n    for (var i = 0; i < PARENTS.length; i++) { try { parent.postMessage(m, PARENTS[i]); } catch (e) {} }\n  }\n\n  // Theo dõi luồng hình: có dữ liệu → báo "ok"; rớt → báo "closed" để trang ngoài tự nối lại\n  var NWS = window.WebSocket, bytes = 0, last = 0, okSent = false;\n  function W(url, proto) {\n    var ws = arguments.length > 1 ? new NWS(url, proto) : new NWS(url);\n    if (/action=proxy-adb/.test(String(url))) {\n      ws.addEventListener("open", function () { post({ t: "open" }); });\n      ws.addEventListener("message", function (e) {\n        var d = e.data; bytes += (d && (d.byteLength || d.size || d.length)) || 0;\n        if (!okSent && bytes > 30000) { okSent = true; post({ t: "ok" }); }\n      });\n      ws.addEventListener("close", function (e) { post({ t: "closed", code: e.code, ok: okSent }); });\n    }\n    return ws;\n  }\n  W.prototype = NWS.prototype; W.CONNECTING = 0; W.OPEN = 1; W.CLOSING = 2; W.CLOSED = 3;\n  window.WebSocket = W;\n  setInterval(function () { var kb = (bytes - last) * 8 / 2000; last = bytes; post({ t: "stat", kbps: Math.round(kb) }); }, 2000);\n\n  // Hình luôn khít khung, đúng tỉ lệ (không viền đen thừa → chạm chính xác)\n  var lw = 0, lh = 0;\n  function layout() {\n    var v = document.querySelector(".video"), c = document.querySelector(".touch-layer");\n    if (!v || !c || !c.width || !c.height) return;\n    if (!okSent) return;          // chưa có hình thật → canvas còn kích thước mặc định (300x150), đừng báo sai khung\n    var W0 = innerWidth, H0 = innerHeight, r = c.width / c.height, w = W0, h = w / r;\n    if (h > H0) { h = H0; w = h * r; }\n    var L = Math.round((W0 - w) / 2) + "px", T = Math.round((H0 - h) / 2) + "px", WW = Math.round(w) + "px", HH = Math.round(h) + "px";\n    if (v.style.width !== WW || v.style.height !== HH || v.style.left !== L || v.style.top !== T) {\n      var st = { position: "fixed", left: L, top: T, width: WW, height: HH, margin: "0", flex: "none" };\n      for (var k in st) v.style.setProperty(k, st[k], "important");\n    }\n    if (c.width !== lw || c.height !== lh) { lw = c.width; lh = c.height; post({ t: "size", w: lw, h: lh }); }\n  }\n  setInterval(layout, 300); addEventListener("resize", layout);\n\n  // Bộ nhớ copy (clipboard) giữa máy ảo và máy khách — dùng ô "clipboard" có sẵn của ws-scrcpy (đã ẩn)\n  function clipEls() {\n    var m = document.querySelector(".more-box"); if (!m) return null;\n    var ta = m.querySelector("textarea"), bs = m.querySelectorAll("button"), set = null, get = null;\n    for (var i = 0; i < bs.length; i++) {\n      var t = (bs[i].textContent || "").trim().toLowerCase();\n      if (t === "set clipboard") set = bs[i]; else if (t === "get clipboard") get = bs[i];\n    }\n    return ta && set ? { ta: ta, set: set, get: get } : null;\n  }\n  var lastClip = null, clipCap = false;\n  setInterval(function () {\n    var e = clipEls(); if (!e) return;\n    if (!clipCap) { clipCap = true; lastClip = e.ta.value; post({ t: "clipcap" }); return; }\n    var v = e.ta.value;\n    if (v !== lastClip) { lastClip = v; if (v) post({ t: "clip", text: v }); }   // máy ảo vừa copy chữ → gửi ra ngoài\n  }, 400);\n  function clipSet(text) {\n    var e = clipEls(); if (!e) return false;\n    lastClip = String(text); e.ta.value = lastClip; e.set.click(); return true;\n  }\n  function clipGet() {\n    var e = clipEls(); if (!e || !e.get) return false;\n    lastClip = ""; e.ta.value = ""; e.get.click(); return true;\n  }\n  window.__cp = { clipSet: clipSet, clipGet: clipGet, clipCap: function () { return !!clipEls(); } };\n  // Ctrl+V khi đang bấm vào màn hình máy: dán chữ của máy khách (có dấu) thay vì bộ nhớ copy cũ của máy ảo\n  addEventListener("keydown", function (e) {\n    if ((e.ctrlKey || e.metaKey) && (e.key === "v" || e.key === "V") && clipEls()) e.stopImmediatePropagation();\n  }, true);\n  document.addEventListener("paste", function (e) {\n    var t = e.clipboardData && e.clipboardData.getData("text/plain");\n    if (!t || !clipSet(t)) return;\n    e.preventDefault();\n    setTimeout(function () { post({ t: "pasteKey" }); }, 200);\n  }, true);\n\n  // Lệnh từ trang blueroblox: bấm phím qua đường hình (tức thì)\n  var TITLES = { back: "Back", home: "Home", recents: "Overview", volup: "Volume up", voldown: "Volume down", power: "Power" };\n  addEventListener("message", function (e) {\n    if (PARENTS.indexOf(e.origin) < 0 || !e.data || !e.data.cpcmd) return;\n    var d = e.data;\n    if (d.cpcmd === "key") {\n      var b = document.querySelector(\'button[title="\' + TITLES[d.key] + \'"]\');\n      if (!b) return post({ t: "nokey", key: d.key, id: d.id });\n      b.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));\n      setTimeout(function () { b.dispatchEvent(new MouseEvent("mouseup", { bubbles: true })); }, 50);\n      post({ t: "keyok", id: d.id });\n    } else if (d.cpcmd === "clipset") {\n      post({ t: "clipset", id: d.id, ok: clipSet(d.text || "") });\n    } else if (d.cpcmd === "clipget") {\n      post({ t: "clipget", id: d.id, ok: clipGet() });\n    }\n  });\n  // Bàn phím máy tính: tự bật "Capture keyboard" của ws-scrcpy (khách gõ phím thật, khỏi bấm bàn phím ảo)\n  //   + bấm vào màn hình máy là khung hình nhận phím ngay\n  var kbTry = 0, kbT = setInterval(function () {\n    var cb = document.querySelector(\'input[id^="input_capture_keyboard_"]\');\n    if (cb) { if (!cb.checked) cb.click(); if (cb.checked) { clearInterval(kbT); post({ t: "kb" }); } }\n    if (++kbTry > 120) clearInterval(kbT);\n  }, 500);\n  function grab() { try { window.focus(); if (document.activeElement && document.activeElement !== document.body && !/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) document.activeElement.blur(); } catch (e) {} }\n  addEventListener("mousedown", grab, true); addEventListener("touchstart", grab, true);\n  // ===== Thao tác nâng cao (giống LDPlayer / Multi): ĐỒNG BỘ nhiều máy · GHI MACRO · GÁN PHÍM CHƠI GAME =====\n  var REC = false, SYNC = false, KMEDIT = false, KM = null, lastMv = 0;\n  function layer() { return document.querySelector(".touch-layer"); }\n  function relp(cx, cy) { var c = layer(); if (!c) return null; var r = c.getBoundingClientRect(); if (!r.width || !r.height) return null; return { x: (cx - r.left) / r.width, y: (cy - r.top) / r.height }; }\n  function capture(e) {                     // thao tác THẬT của người dùng → báo trang ngoài (để đồng bộ / ghi macro / chọn vị trí phím)\n    if (!e.isTrusted || !(REC || SYNC || KMEDIT)) return;\n    var c = layer(); if (!c || e.target !== c) return;\n    var p, k;\n    if (e.type.indexOf("touch") === 0) { var t = e.changedTouches[0]; if (!t) return; p = relp(t.clientX, t.clientY); k = { touchstart: "down", touchmove: "move", touchend: "up", touchcancel: "up" }[e.type]; }\n    else { if (e.type === "mousemove" && !(e.buttons & 1)) return; p = relp(e.clientX, e.clientY); k = { mousedown: "down", mousemove: "move", mouseup: "up" }[e.type]; }\n    if (!p || !k) return;\n    if (KMEDIT) { if (k === "down") post({ t: "kmpick", x: p.x, y: p.y }); e.preventDefault(); e.stopImmediatePropagation(); return; }\n    if (k === "move") { var now = Date.now(); if (now - lastMv < 30) return; lastMv = now; }\n    post({ t: "in", k: k, x: p.x, y: p.y, id: 0 });\n  }\n  ["mousedown", "mousemove", "mouseup", "touchstart", "touchmove", "touchend", "touchcancel"].forEach(function (n) { addEventListener(n, capture, true); });\n  var TT = {};\n  function fire(k, x, y, id) {              // tạo thao tác chạm giả (nhiều ngón) đúng vị trí tương đối trên màn hình máy\n    var c = layer(); if (!c) return; var r = c.getBoundingClientRect(); var cx = r.left + x * r.width, cy = r.top + y * r.height; id = id || 0;\n    if (window.TouchEvent && window.Touch) {\n      try {\n        var t = new Touch({ identifier: id + 1, target: c, clientX: cx, clientY: cy, pageX: cx, pageY: cy, screenX: cx, screenY: cy, radiusX: 2, radiusY: 2, force: 1 });\n        if (k === "up") delete TT[id]; else TT[id] = t;\n        var all = Object.keys(TT).map(function (i) { return TT[i]; });\n        c.dispatchEvent(new TouchEvent({ down: "touchstart", move: "touchmove", up: "touchend" }[k], { touches: all, targetTouches: all, changedTouches: [t], bubbles: true, cancelable: true }));\n        return;\n      } catch (er) {}\n    }\n    c.dispatchEvent(new MouseEvent({ down: "mousedown", move: "mousemove", up: "mouseup" }[k], { clientX: cx, clientY: cy, bubbles: true, cancelable: true, button: 0, buttons: k === "up" ? 0 : 1 }));\n  }\n  // Gán phím: KM = { "KeyJ": {x,y}, ..., __joy: {x,y,r, keys:{KeyW:[0,-1],...}} }\n  var held = {}, slot = {}, joyOn = false;\n  function joyUpdate() {\n    var j = KM && KM.__joy; if (!j) return; var dx = 0, dy = 0;\n    for (var kk in j.keys) if (held[kk]) { dx += j.keys[kk][0]; dy += j.keys[kk][1]; }\n    if (!dx && !dy) { if (joyOn) { fire("up", j.x, j.y, 9); joyOn = false; } return; }\n    var c = layer(), ar = 1; if (c) { var r = c.getBoundingClientRect(); ar = r.width / (r.height || 1); }\n    var l = Math.sqrt(dx * dx + dy * dy), tx = j.x + dx / l * j.r, ty = j.y + dy / l * j.r * ar;\n    if (!joyOn) { fire("down", j.x, j.y, 9); joyOn = true; }\n    fire("move", tx, ty, 9);\n  }\n  addEventListener("keydown", function (e) {\n    if (!KM) return; var j = KM.__joy, m = KM[e.code];\n    if (!(m || (j && j.keys[e.code]))) return;\n    e.preventDefault(); e.stopImmediatePropagation(); if (e.repeat) return;\n    if (j && j.keys[e.code]) { held[e.code] = true; joyUpdate(); return; }\n    var id = 1; while (Object.keys(slot).some(function (s) { return slot[s] === id; })) id++;\n    slot[e.code] = id; fire("down", m.x, m.y, id);\n  }, true);\n  addEventListener("keyup", function (e) {\n    if (!KM) return; var j = KM.__joy, m = KM[e.code];\n    if (!(m || (j && j.keys[e.code]))) return;\n    e.preventDefault(); e.stopImmediatePropagation();\n    if (j && j.keys[e.code]) { held[e.code] = false; joyUpdate(); return; }\n    if (slot[e.code]) { fire("up", m.x, m.y, slot[e.code]); delete slot[e.code]; }\n  }, true);\n  addEventListener("blur", function () { held = {}; joyUpdate(); for (var s in slot) { var m = KM && KM[s]; if (m) fire("up", m.x, m.y, slot[s]); } slot = {}; });\n  addEventListener("message", function (e) {\n    if (PARENTS.indexOf(e.origin) < 0 || !e.data || !e.data.cpcmd) return;\n    var d = e.data;\n    if (d.cpcmd === "in") fire(d.k, +d.x, +d.y, +d.id || 0);\n    else if (d.cpcmd === "sync") SYNC = !!d.on;\n    else if (d.cpcmd === "rec") REC = !!d.on;\n    else if (d.cpcmd === "kmedit") KMEDIT = !!d.on;\n    else if (d.cpcmd === "km") { KM = d.map && Object.keys(d.map).length ? d.map : null; held = {}; slot = {}; }\n  });\n  post({ t: "boot" });\n})();\n'.encode()
# Trang ngoài được nhận/gửi tin với khung hình = đúng các tên miền web ở ORIGINS (gồm CPAPI_ORIGINS trong cloudphone.conf)
INJECT_JS = INJECT_JS.replace(b'var PARENTS = ["https://blueroblox.shop", "https://www.blueroblox.shop"];',
                              ("var PARENTS = " + json.dumps(sorted(ORIGINS)) + ";").encode())
INJECT_CSS = 'html.cp-embed,html.cp-embed body{margin:0!important;padding:0!important;width:100%!important;height:100%!important;overflow:hidden!important;background:#000!important}html.cp-embed .control-buttons-list,html.cp-embed .more-box{display:none!important}html.cp-embed .device-view{position:fixed!important;inset:0!important;width:100vw!important;height:100vh!important;background:#000!important}html.cp-embed .video{position:relative;flex:1 1 auto;min-width:0;min-height:0;width:100%;height:100%;background:#000}html.cp-embed .video-layer,html.cp-embed .touch-layer{position:absolute!important;left:0!important;top:0!important;width:100%!important;height:100%!important;max-width:none!important;max-height:none!important;object-fit:contain!important}'
INJECT_TAG = ("<style>" + INJECT_CSS + "</style><script src=\"/__cp/inject.js?v=11\"></script>").encode()

HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade"}


# ---------------- 27/11n · 🚚 CHUYỂN MÁY KHÁCH SANG MÁY CHỦ KHÁC: máy chủ MỚI tải ổ dữ liệu của máy đang chuyển ----------------
# phonectl moveout (máy chủ cũ) tắt máy + ghi dấu redroid/move/out_<tên>.json {job, token, stage: "serving", files: [{n, path, size, sha256}]}.
# Máy chủ mới gọi GET /cpapi/move/<mã việc>/<tên file>?off=<vị trí>&z=<1 = nén> kèm X-CB-Move: <mã tải> (mã riêng từng lượt, chỉ máy chủ
# đọc được trong cp_moves) — đi thẳng cổng TLS của bluestream (LAN / IP công khai, máy chủ mới ghim chứng chỉ) hoặc qua Cloudflare.
# Không đúng mã / không có lượt chuyển → 404 như không có gì. Chỉ đọc file có tên trong dấu — không đọc được file nào khác.
MOVE_DIR = os.path.join(HOME, "redroid", "move")
MOVE_FILES = ("data.vdi", "vm.ldbk", "rec.json")


def move_mark(jid):
    """Dấu chuyển máy (của máy chủ này) có mã việc jid → dict / None."""
    try: names = [x for x in os.listdir(MOVE_DIR) if x.startswith("out_") and x.endswith(".json")]
    except OSError: return None
    for x in names:
        try:
            with open(os.path.join(MOVE_DIR, x), encoding="utf-8") as f: d = json.load(f)
            if isinstance(d, dict) and d.get("job") == jid: return d
        except (OSError, ValueError): continue
    return None


def _box_text_fix(s):
    """17/12r12 · Thay chuỗi cũ về nút trên box (từ windows/reallan.py) → hướng dẫn bấm ĐÚP thật nhanh nút nguồn (box chỉ có 1 nút; KHÔNG bấm 1 lần, KHÔNG giữ lâu) đệ quy trên chuỗi/dict/list."""
    old = "nút nguồn" + "/OTG"
    new = "nút nguồn (đây là nút OTG — box chỉ có 1 nút; bấm ĐÚP thật nhanh 2 lần liền, KHÔNG bấm 1 lần, KHÔNG giữ lâu)"
    if isinstance(s, str):
        return s.replace(old, new) if old in s else s
    if isinstance(s, dict):
        return {k: _box_text_fix(v) for k, v in s.items()}
    if isinstance(s, list):
        return [_box_text_fix(x) for x in s]
    if isinstance(s, tuple):
        return tuple(_box_text_fix(x) for x in s)
    return s


_RELABEL_PAT = re.compile(r"^(.*?)\s*#\s*\d{1,3}$")


def relabel_plan(items, labels=None):
    """17/12r13 · #235 (hàm thuần): Tính danh sách đổi tên máy theo khe thật USB.
    - Tiền tố = tiền tố phổ biến nhất trong các label dạng `^(.*?)\\s*#\\s*\\d{1,3}$` của box; không có thì 'Máy'.
    - Chỉ đổi máy có label trống, label == serial, hoặc khớp mẫu trên. Label tuỳ ý khác → skipped.
    """
    lbl_map = labels if isinstance(labels, dict) else {}
    entries = []
    prefix_cnt = {}
    for it in (items or ()):
        if not isinstance(it, dict):
            continue
        sr = str(it.get("serial") or "").strip()
        try:
            sl = int(it.get("slot") or 0)
        except (TypeError, ValueError):
            sl = 0
        if not sr or sl < 1:
            continue
        cur = str(lbl_map[sr] if sr in lbl_map else (it.get("label") or "")).strip()
        entries.append((sl, sr, cur))
        m = _RELABEL_PAT.match(cur)
        if m:
            pfx = m.group(1).strip()
            if pfx:
                prefix_cnt[pfx] = prefix_cnt.get(pfx, 0) + 1

    if prefix_cnt:
        prefix = sorted(prefix_cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    else:
        prefix = "Máy"

    changes = []
    skipped = []
    for sl, sr, cur in entries:
        new_lb = f"{prefix} #{sl:02d}"
        eligible = (not cur) or (cur.lower() == sr.lower()) or bool(_RELABEL_PAT.match(cur))
        if not eligible:
            skipped.append({"serial": sr, "old": cur, "slot": sl})
            continue
        if cur != new_lb:
            changes.append({"serial": sr, "old": cur, "new": new_lb, "slot": sl})
    return {"prefix": prefix, "changes": changes, "skipped": skipped}


def real_box_relabel(body, reallan_mod=None, sb_get_fn=None, sb_patch_fn=None, home=None, node_id=None):
    """17/12r13 · #235: POST /cpapi/admin/real-box-relabel — đặt lại tên máy trong kho theo khe thật USB."""
    _rlm = reallan_mod if reallan_mod is not None else globals().get("reallan")
    _sbg = sb_get_fn or sb_get
    _sbp = sb_patch_fn or sb_patch
    _home = home or HOME
    _nid = node_id if node_id is not None else NODE_ID
    if not _rlm or not hasattr(_rlm, "resolve_box_slots") or not hasattr(_rlm, "load_usb_topo"):
        return 409, {"error": "Máy chủ chưa có reallan.py 17/12r13 — bấm Cập nhật máy chủ trước."}
    b = body if isinstance(body, dict) else {}
    box_id = str(b.get("box") or "box1").strip()
    dry = bool(b.get("dry", True))
    try:
        st_rows = _sbg("/rest/v1/settings?id=eq.1&select=data") or []
        st_d = (st_rows[0].get("data") if st_rows and isinstance(st_rows[0], dict) else None) or {}
        boxes_cfg = st_d.get("real_boxes") if isinstance(st_d, dict) and isinstance(st_d.get("real_boxes"), list) else []
    except Exception:
        boxes_cfg = []
    try:
        db_devs = _sbg(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(str(_nid), safe='')}&select=id,serial,label,status,phone_id,battery") or []
    except Exception as e:
        return 502, {"error": f"Không đọc được danh sách máy thật: {e}"}
    _lan_rx = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}$")
    db_real = [
        d for d in (db_devs if isinstance(db_devs, list) else [])
        if isinstance(d, dict) and d.get("serial") and not _lan_rx.match(str(d.get("serial") or "").strip())
    ]
    db_by_sr = {str(d.get("serial") or "").strip(): d for d in db_real}
    tp_path = _rlm.default_usb_topo_path(_home)
    usb_topo = _rlm.load_usb_topo(tp_path)
    if hasattr(_rlm, "collect_usb_topo") and db_by_sr:
        try:
            fresh_tp = _rlm.collect_usb_topo(sorted(db_by_sr.keys()))
            if fresh_tp:
                usb_topo = _rlm.merge_usb_topo(usb_topo, fresh_tp)
                _rlm.save_usb_topo(tp_path, usb_topo)
        except Exception:
            pass
    usb_calib = None
    if hasattr(_rlm, "load_usb_calib") and hasattr(_rlm, "default_usb_calib_path"):
        try:
            usb_calib = _rlm.load_usb_calib(_rlm.default_usb_calib_path(_home))
        except Exception:
            usb_calib = None
    bres = _rlm.resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs={}, db_devs=db_real, node_id=str(_nid), usb_topo=usb_topo, usb_calib=usb_calib)
    boxes = bres.get("boxes") or []
    target_box = next((x for x in boxes if x.get("id") == box_id or x.get("name") == box_id), None)
    if target_box is None and len(boxes) == 1:
        target_box = boxes[0]
    if target_box is None:
        return 404, {"error": f"Không tìm thấy box '{box_id}'."}
    usb_info = target_box.get("usb") if isinstance(target_box.get("usb"), dict) else {}
    items = target_box.get("items") or []
    non_empty = [it for it in items if isinstance(it, dict) and it.get("serial")]
    all_usb = bool(non_empty) and all(it.get("src") == "usb" for it in non_empty)
    n_slots = int(target_box.get("slots") or 20)
    n_calib = int(usb_info.get("calib") if "calib" in usb_info else (target_box.get("src_usb") or 0))
    if not (usb_info.get("complete") is True and all_usb):
        return 409, {
            "error": f"Chưa hiệu chỉnh đủ vị trí thật qua cổng USB ({n_calib}/{n_slots}) — bấm 🎯 Dò số khe bằng đèn trong Kiểm box rồi thử lại."
        }
    labels_map = {sr: str(d.get("label") or "") for sr, d in db_by_sr.items()}
    plan = relabel_plan(items, labels_map)
    if dry:
        return 200, {
            "ok": True,
            "dry": True,
            "box": target_box.get("id") or box_id,
            "prefix": plan["prefix"],
            "changes": plan["changes"],
            "skipped": plan["skipped"],
        }
    ts_str = time.strftime("%Y%m%d-%H%M%S")
    bak_name = f"real-relabel-{ts_str}.json"
    bak_path = os.path.join(_home, "logs", bak_name)
    bak_payload = {
        "t": int(time.time()),
        "node": str(_nid),
        "box": target_box.get("id") or box_id,
        "prefix": plan["prefix"],
        "devices": [{"id": d.get("id"), "serial": d.get("serial"), "label": d.get("label") or ""} for d in db_real],
        "changes": plan["changes"],
        "skipped": plan["skipped"],
    }
    try:
        os.makedirs(os.path.dirname(os.path.abspath(bak_path)), exist_ok=True)
        tmp_p = bak_path + f".tmp.{os.getpid()}"
        with open(tmp_p, "w", encoding="utf-8") as fh:
            json.dump(bak_payload, fh, ensure_ascii=False, indent=2)
            fh.flush()
        os.replace(tmp_p, bak_path)
    except OSError as e:
        return 500, {"error": f"Không ghi được sao lưu trước khi đổi tên: {e}"}
    changed = []
    failed = []
    for ch in plan["changes"]:
        dev_row = db_by_sr.get(ch["serial"]) or {}
        dev_id = dev_row.get("id")
        if not dev_id:
            continue
        try:        # review r13: 1 máy lỗi ghi không làm dừng giữa chừng — báo rõ máy nào chưa đổi
            _sbp(f"/rest/v1/real_devices?id=eq.{urllib.parse.quote(str(dev_id), safe='')}", {"label": ch["new"]})
            changed.append(ch)
        except Exception as e:
            failed.append(dict(ch, error=str(e)[:160]))
    return 200, {
        "ok": not failed,
        "changed": changed,
        "failed": failed,
        "skipped": plan["skipped"],
        "backup": bak_name,
        "prefix": plan["prefix"],
    }


_LOCATE_LOCK = threading.Lock()
_LOCATE_BUSY = set()


def calib_validate(mp, n_slots=20):
    """17/12r14 (hàm thuần): Kiểm tra map hiệu chỉnh `{key: slot}`:
    - Mỗi slot là số nguyên trong 1..n_slots (không nhận bool / chuỗi lỗi / ngoài phạm vi).
    - Không trùng số khe giữa các mục.
    Trả về `(ok: bool, clean_map: dict, error: str)`.
    """
    try:
        n_sl = max(1, min(100, int(n_slots or 20)))
    except (TypeError, ValueError):
        n_sl = 20
    if not isinstance(mp, dict):
        return False, {}, "Dữ liệu bảng hiệu chỉnh (map) không hợp lệ."
    clean = {}
    seen_slots = {}
    for k_raw, v_raw in mp.items():
        ks = str(k_raw or "").strip()
        if not ks:
            continue
        if isinstance(v_raw, bool) or v_raw is None:
            return False, {}, f"Số khe không hợp lệ cho '{ks}' (phải là số nguyên 1..{n_sl})."
        s_val = str(v_raw).strip()
        if not s_val or not re.fullmatch(r"-?\d+", s_val):
            return False, {}, f"Số khe không hợp lệ '{v_raw}' cho '{ks}' (phải là số nguyên 1..{n_sl})."
        sl = int(s_val)
        if not (1 <= sl <= n_sl):
            return False, {}, f"Số khe #{sl} cho '{ks}' nằm ngoài phạm vi 1..{n_sl}."
        if sl in seen_slots:
            return False, {}, f"Trùng số khe #{sl} (giữa '{seen_slots[sl]}' và '{ks}')."
        seen_slots[sl] = ks
        clean[ks] = sl
    return True, clean, ""


def real_box_locate(body, is_rented_fn=None, shell_fn=None, adb_fn=None, usb_check_fn=None,
                    realtools_mod=None, reallan_mod=None, home=None):
    """17/12r14: POST /cpapi/admin/real-box-locate — nháy sáng/tắt màn hình hoặc khởi động lại qua USB để dò khe thật trên box."""
    b = body if isinstance(body, dict) else {}
    sr = str(b.get("serial") or "").strip()
    if not sr or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr):
        return 400, {"error": "Thiếu serial máy thật hợp lệ."}
    mode = str(b.get("mode") or "screen").strip().lower()
    if mode not in ("screen", "reboot"):
        return 400, {"error": "Chế độ dò khe không hợp lệ (chỉ hỗ trợ 'screen' hoặc 'reboot')."}
    chk_rent = is_rented_fn if callable(is_rented_fn) else _real_is_rented
    if chk_rent(sr):
        return 409, {"error": "Máy đang có khách thuê"}
    tail = ("…" + sr[-6:]) if len(sr) > 6 else sr
    _rt = realtools_mod if realtools_mod is not None else globals().get("realtools")
    _rlm = reallan_mod if reallan_mod is not None else globals().get("reallan")
    _home = home or globals().get("HOME") or ""

    if mode == "screen":
        if not _rt or not hasattr(_rt, "real_locate_run"):
            return 409, {"error": "Máy chủ chưa có realtools.py 17/12r14 — bấm Cập nhật máy chủ trước."}
        try:
            secs = max(5, min(40, int(b.get("secs") or 20)))
        except (TypeError, ValueError):
            secs = 20
        loc_lock = globals().get("_LOCATE_LOCK")
        loc_busy = globals().get("_LOCATE_BUSY")
        if loc_lock is None:
            loc_lock = threading.Lock()
            globals()["_LOCATE_LOCK"] = loc_lock
        if loc_busy is None:
            loc_busy = set()
            globals()["_LOCATE_BUSY"] = loc_busy
        with loc_lock:
            if sr in loc_busy:
                return 409, {"error": f"Đèn khe của máy {tail} đang nhấp nháy — chờ xong rồi bấm lại."}
            loc_busy.add(sr)

        def _worker():
            try:
                if callable(shell_fn):
                    sh_r = shell_fn
                else:
                    tgt_b = RealSerial(sr)
                    sh_r = lambda c, t=15: out(shell(tgt_b, c, t))
                _rt.real_locate_run(sh_r, secs=secs)
            except Exception as e_loc:
                try:
                    log("real-box-locate lỗi:", sr, e_loc)
                except Exception:
                    pass
            finally:
                with loc_lock:
                    loc_busy.discard(sr)

        threading.Thread(target=_worker, daemon=True).start()
        return 200, {
            "ok": True,
            "secs": secs,
            "msg": f"Đèn khe của máy {tail} sẽ nhấp nháy ~{secs} giây — nhìn box xem khe nào nhấp nháy",
        }

    # mode == "reboot": chỉ cho khi bo đang thấy qua USB (không phải ip:port)
    _lan_rx = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}$")
    if _lan_rx.match(sr):
        return 409, {"error": "Chỉ dùng khi box đang ở chế độ USB (bo khởi động lại sẽ được máy chủ tự mở lại LAN)"}
    is_usb = False
    if callable(usb_check_fn):
        is_usb = bool(usb_check_fn(sr))
    elif _rlm is not None and hasattr(_rlm, "list_unified"):
        try:
            devs = _rlm.list_unified(home=_home) or {}
            rec = devs.get(sr)
            is_usb = bool(rec and rec.get("state") == "device" and rec.get("via") in ("usb", "usb+lan"))
        except Exception:
            is_usb = False
    else:
        try:
            tgt = _real_adb_target(sr)
            is_usb = bool(tgt and not _lan_rx.match(tgt))
        except Exception:
            is_usb = False
    if not is_usb:
        return 409, {"error": "Chỉ dùng khi box đang ở chế độ USB (bo khởi động lại sẽ được máy chủ tự mở lại LAN)"}

    try:
        if callable(adb_fn):
            adb_fn(["-s", sr, "reboot"], 15)
        elif _rlm is not None and hasattr(_rlm, "default_adb_exe") and hasattr(_rlm, "_default_adb_run"):
            _rlm._default_adb_run(_rlm.default_adb_exe(_home), _home)(["-s", sr, "reboot"], 15)
        else:
            subprocess.run(["docker", "exec", WSNAME, "adb", "-s", sr, "reboot"], capture_output=True, timeout=15)
    except Exception as e_rb:
        return 500, {"error": f"Không gửi được lệnh khởi động lại USB cho {tail}: {e_rb}"}
    return 200, {
        "ok": True,
        "msg": f"Đã gửi lệnh khởi động lại USB cho máy {tail} — nhìn đèn khe chuyển đỏ/cam lúc bo khởi động",
    }


def real_box_calib(method, body=None, query=None, reallan_mod=None, sb_get_fn=None,
                   home=None, node_id=None, seen_devs=None, collect_topo=True):
    """17/12r14: GET/POST /cpapi/admin/real-box-calib — đọc và lưu bảng hiệu chỉnh số khe thật của Box P30."""
    _rlm = reallan_mod if reallan_mod is not None else globals().get("reallan")
    _sbg = sb_get_fn or sb_get
    _home = home or HOME
    _nid = node_id if node_id is not None else NODE_ID
    need_attrs = ("load_usb_topo", "default_usb_topo_path", "load_usb_calib", "save_usb_calib",
                  "default_usb_calib_path", "usb_suffix", "usb_slots_from_calib", "usb_calib_infer", "usb_path_key")
    if not _rlm or not all(hasattr(_rlm, a) for a in need_attrs):
        return 409, {"error": "Máy chủ chưa có reallan.py 17/12r14 — bấm Cập nhật máy chủ trước."}

    m_up = str(method or "GET").strip().upper()
    b = body if isinstance(body, dict) else {}
    q = query if isinstance(query, dict) else {}
    box_id = str((b.get("box") if m_up == "POST" else q.get("box")) or "box1").strip()[:40] or "box1"

    try:
        st_rows = _sbg("/rest/v1/settings?id=eq.1&select=data") or []
        st_d = (st_rows[0].get("data") if st_rows and isinstance(st_rows[0], dict) else None) or {}
        boxes_cfg = st_d.get("real_boxes") if isinstance(st_d, dict) and isinstance(st_d.get("real_boxes"), list) else []
    except Exception:
        boxes_cfg = []
    n_slots = 20
    for bx in boxes_cfg:
        if isinstance(bx, dict) and (bx.get("id") == box_id or bx.get("name") == box_id):
            try:
                n_slots = max(1, min(100, int(bx.get("slots") or 20)))
            except (TypeError, ValueError):
                n_slots = 20
            break

    try:
        db_devs = _sbg(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(str(_nid), safe='')}&select=id,serial,label,status,phone_id,battery") or []
    except Exception as e:
        return 502, {"error": f"Không đọc được danh sách máy thật: {e}"}
    _lan_rx = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}$")
    db_real = [
        d for d in (db_devs if isinstance(db_devs, list) else [])
        if isinstance(d, dict) and d.get("serial") and not _lan_rx.match(str(d.get("serial") or "").strip())
    ]
    db_by_sr = {str(d.get("serial") or "").strip(): d for d in db_real}

    tp_path = _rlm.default_usb_topo_path(_home)
    usb_topo = _rlm.load_usb_topo(tp_path)
    if collect_topo and hasattr(_rlm, "collect_usb_topo") and db_by_sr:
        try:
            fresh_tp = _rlm.collect_usb_topo(sorted(db_by_sr.keys()))
            if fresh_tp:
                usb_topo = _rlm.merge_usb_topo(usb_topo, fresh_tp)
                _rlm.save_usb_topo(tp_path, usb_topo)
        except Exception:
            pass

    calib_path = _rlm.default_usb_calib_path(_home)
    calib = _rlm.load_usb_calib(calib_path)
    boxes_d = dict(calib.get("boxes") or {})
    calib_box = boxes_d.get(box_id) if isinstance(boxes_d.get(box_id), dict) else {}

    def _sr_path(sr):
        by_sr_t = usb_topo.get("by_sr") if isinstance(usb_topo, dict) and isinstance(usb_topo.get("by_sr"), dict) else {}
        p = str(by_sr_t.get(sr) or "").strip()
        if p:
            return p
        by_path_t = usb_topo.get("by_path") if isinstance(usb_topo, dict) and isinstance(usb_topo.get("by_path"), dict) else {}
        for bp, rec in by_path_t.items():
            if isinstance(rec, dict) and rec.get("sr") == sr and isinstance(bp, str) and bp.strip():
                return bp.strip()
        return ""

    if m_up == "GET":
        if seen_devs is not None:
            seen = dict(seen_devs)
        elif hasattr(_rlm, "list_unified"):
            try:
                seen = _rlm.list_unified(home=_home) or {}
            except Exception:
                seen = {}
        else:
            seen = {}
        all_srs = sorted({s for s in (set(db_by_sr.keys()) | set(seen.keys())) if s and not _lan_rx.match(s)})
        ucal = _rlm.usb_slots_from_calib(usb_topo, calib_box, all_srs, n_slots=n_slots)
        host = str(ucal.get("host") or "")
        calib_by_sr = ucal.get("by_sr") or {}
        infer_by_sr = _rlm.usb_calib_infer(usb_topo, calib_by_sr, all_srs, n_slots=n_slots) if calib_by_sr else {}

        pos_rows = []
        for sr in all_srs:
            p = _sr_path(sr)
            h_use = host or (_rlm.usb_host_prefix(p) if (p and hasattr(_rlm, "usb_host_prefix")) else "")
            suf = _rlm.usb_suffix(p, h_use) if (p and h_use) else ""
            d_row = db_by_sr.get(sr) or {}
            sv = seen.get(sr) or {}
            pos_rows.append((0 if p else 1, _rlm.usb_path_key(p) if p else (), p, sr, {
                "serial": sr,
                "label": str(d_row.get("label") or sv.get("model") or ""),
                "rented": bool(d_row.get("phone_id") or d_row.get("status") == "rented"),
                "online": bool(sv and sv.get("state") == "device"),
                "usb": bool(sv and sv.get("state") == "device" and sv.get("via") in ("usb", "usb+lan")),
                "path": p,
                "suffix": suf,
                "slot_calib": calib_by_sr.get(sr),
                "slot_infer": infer_by_sr.get(sr),
            }))
        pos_rows.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
        return 200, {
            "ok": True,
            "box": box_id,
            "n_slots": n_slots,
            "host": host,
            "t_calib": int(calib_box.get("t") or 0),
            "positions": [x[4] for x in pos_rows],
        }

    # POST
    def _backup_calib():
        if os.path.isfile(calib_path):
            ts_s = time.strftime("%Y%m%d-%H%M%S")
            bak_p = os.path.join(_home, "logs", f"real-usb-calib-{ts_s}.json")
            os.makedirs(os.path.dirname(os.path.abspath(bak_p)), exist_ok=True)
            with open(calib_path, "rb") as rf:
                raw_b = rf.read()
            tmp_b = bak_p + f".tmp.{os.getpid()}"
            with open(tmp_b, "wb") as wf:
                wf.write(raw_b)
                wf.flush()
            os.replace(tmp_b, bak_p)

    if b.get("clear") is True:
        try:
            _backup_calib()
        except OSError as e:
            return 500, {"error": f"Không sao lưu được bảng hiệu chỉnh cũ: {e}"}
        boxes_d.pop(box_id, None)
        if not _rlm.save_usb_calib(calib_path, {"v": 1, "boxes": boxes_d}):
            return 500, {"error": "Không ghi được file hiệu chỉnh khe USB."}
        return 200, {"ok": True, "saved": 0, "skipped": []}

    raw_map = b.get("map")
    ok_v, clean_map, err_v = calib_validate(raw_map, n_slots=n_slots)
    if not ok_v:
        return 400, {"error": err_v}

    all_srs = sorted(set(db_by_sr.keys()) | set(clean_map.keys()))
    ucal = _rlm.usb_slots_from_calib(usb_topo, calib_box, all_srs, n_slots=n_slots)
    host = str(ucal.get("host") or "")

    new_slots = set(clean_map.values())
    # review r14: số khe chủ shop vừa gõ thắng bản cũ — bỏ suffix cũ đang giữ cùng số khe (sửa lại 1 khe không bị báo "trùng")
    merged = {k: v for k, v in dict(calib_box.get("by_suffix") or {}).items() if v not in new_slots}
    skipped = []
    for sr, sl in clean_map.items():
        p = _sr_path(sr)
        h_use = host or (_rlm.usb_host_prefix(p) if (p and hasattr(_rlm, "usb_host_prefix")) else "")
        suf = _rlm.usb_suffix(p, h_use) if (p and h_use) else ""
        if not suf:
            skipped.append(sr)
            continue
        merged[suf] = sl

    ok_m, clean_merged, err_m = calib_validate(merged, n_slots=n_slots)
    if not ok_m:
        return 400, {"error": err_m}

    try:
        _backup_calib()
    except OSError as e:
        return 500, {"error": f"Không sao lưu được bảng hiệu chỉnh cũ: {e}"}
    boxes_d[box_id] = {"by_suffix": clean_merged, "t": int(time.time())}
    if not _rlm.save_usb_calib(calib_path, {"v": 1, "boxes": boxes_d}):
        return 500, {"error": "Không ghi được file hiệu chỉnh khe USB."}
    return 200, {"ok": True, "saved": len(clean_merged), "skipped": skipped}


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 120
    server_version = "cpapi"

    def log_message(self, fmt, *args):
        pass

    # ---------- tiện ích ----------
    def cors(self):
        o = self.headers.get("Origin", "")
        if o in ORIGINS:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")

    def send_json(self, code, obj, extra=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or []): self.send_header(k, v)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def deny(self, code, msg):
        b = msg.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(b)
        self.close_connection = True

    def body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit: raise ValueError("Dữ liệu quá lớn")
        return self.rfile.read(n) if n else b""

    def jbody(self):
        try:
            return json.loads(self.body(65536) or b"{}")
        except Exception:
            return {}

    def cookie_auth(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE: return verify(v)
        return None

    # ---------- định tuyến ----------
    def do_OPTIONS(self):
        if self.path.startswith("/cpapi/"):
            self.send_response(204)
            self.cors()
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self.proxy()

    def do_GET(self):
        if self.path.startswith("/__cp/inject.js"):
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(INJECT_JS)))
            self.end_headers()
            return self.wfile.write(INJECT_JS)
        self.api() if self.path.startswith("/cpapi/") else self.proxy()

    def do_HEAD(self):
        self.proxy()

    def do_POST(self):
        self.api() if self.path.startswith("/cpapi/") else self.proxy()

    def move_get(self, parts, q):
        """27/11n · gửi file của máy đang chuyển cho máy chủ mới (xem MOVE_DIR ở trên). Tải tiếp từ vị trí off; z=1 → nén zlib (đường mạng ngoài)."""
        if self.command != "GET" or len(parts) != 3 or not UUID.match(parts[1]) or parts[2] not in MOVE_FILES:
            return self.send_json(404, {"error": "Không có."})
        mk = move_mark(parts[1]); tok = (self.headers.get("X-CB-Move") or "").strip()
        if not mk or mk.get("stage") != "serving" or not tok or not hmac.compare_digest(tok.encode(), str(mk.get("token") or "").encode()):
            return self.send_json(404, {"error": "Không có."})
        f = next((x for x in (mk.get("files") or []) if isinstance(x, dict) and x.get("n") == parts[2]), None)
        path = str((f or {}).get("path") or "")
        if not f or not os.path.isfile(path): return self.send_json(404, {"error": "Không có."})
        size = os.path.getsize(path)
        if size != int(f.get("size") or -1): return self.send_json(409, {"error": "File đã thay đổi — lượt chuyển phải làm lại."})
        try: off = int(q.get("off") or 0)
        except ValueError: off = -1
        if off < 0 or off > size: return self.send_json(416, {"error": "Vị trí tải không hợp lệ."})
        z = q.get("z") == "1"
        self.send_response(200)
        self.send_header("Content-Type", "application/octet-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-CB-Size", str(size)); self.send_header("X-CB-Off", str(off))
        if z:
            self.send_header("X-CB-Z", "1"); self.send_header("Connection", "close"); self.close_connection = True
        else:
            self.send_header("Content-Length", str(size - off))
        self.end_headers()
        co = zlib.compressobj(1) if z else None; sent = 0; t0 = time.time()
        with open(path, "rb") as fh:
            fh.seek(off)
            while True:
                b = fh.read(1 << 20)
                if not b: break
                sent += len(b)
                if co: b = co.compress(b)
                if b: self.wfile.write(b)
            if co: self.wfile.write(co.flush())
        try: self.wfile.flush()
        except Exception: pass
        log(f"chuyển máy: đã gửi {parts[2]} của {mk.get('name')} từ {off} ({sent // 1048576} MB, {time.time() - t0:.0f}s{', nén' if z else ''})")

    def vpnds_get(self):
        """02/01r7 · #180: GET /cpapi/vpnds — chia sẻ danh sách IP VPN giữa các máy chủ (ký HMAC-SHA256, đệm 60 giây, hỗ trợ gzip)."""
        if self.command != "GET":
            return self.send_json(405, {"error": "Chỉ GET."})
        _vpn = globals().get("cbvpnctl")
        if _vpn is None or not hasattr(_vpn, "kiem_vpnds"):
            return self.send_json(503, {"error": "Dịch vụ đổi IP chưa sẵn sàng."})
        t_hdr = self.headers.get("X-Cb-T") or ""
        k_hdr = self.headers.get("X-Cb-K") or ""
        if not _vpn.kiem_vpnds(KEY, t_hdr, k_hdr):
            return self.send_json(403, {"error": "Không được phép."})
        with _vpnds_lock:
            now = time.time()
            raw, gz = _vpnds_cache["raw"], _vpnds_cache["gz"]
            if raw is None or (now - _vpnds_cache["t"]) >= 60:
                res = _vpn.goi(HOME, "GET", "/ds", timeout=10)
                if not isinstance(res, dict) or not res.get("ok"):
                    return self.send_json(503, {"error": "Dịch vụ đổi IP chưa chạy."})
                raw = json.dumps(res, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                gz = gzip.compress(raw, compresslevel=6)
                _vpnds_cache["raw"] = raw
                _vpnds_cache["gz"] = gz
                _vpnds_cache["t"] = now
        use_gz = "gzip" in (self.headers.get("Accept-Encoding") or "").lower()
        body = gz if use_gz else raw
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Vary", "Accept-Encoding")
        if use_gz:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    # ---------- API ----------
    def api(self):
        try:
            self._api()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except subprocess.TimeoutExpired:
            self.send_json(504, {"error": "Máy phản hồi quá lâu, thử lại."})
        except Exception as e:
            log("API lỗi:", repr(e))
            self.send_json(500, {"error": "Lỗi máy chủ: " + str(e)[:200]})

    def _api(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        parts = [p for p in u.path.split("/") if p][1:]
        if self.headers.get("Origin") and self.headers.get("Origin") not in ORIGINS:
            return self.send_json(403, {"error": "Nguồn không được phép."})
        if parts[:1] == ["move"]:                                 # 27/11n · máy chủ khác tải ổ dữ liệu máy đang chuyển (mã riêng từng lượt, không qua đăng nhập)
            return self.move_get(parts, q)
        if parts == ["vpnds"]:                                    # 02/01r7 · #180: chia sẻ danh sách VPN giữa các máy chủ (ký HMAC, không qua đăng nhập khách)
            return self.vpnds_get()
        tok = (self.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
        me = whoami(tok)
        if not me: return self.send_json(401, {"error": "Phiên đăng nhập hết hạn — tải lại trang và đăng nhập lại."})

        if parts == ["session"] and self.command == "POST":
            val = sign({"u": me["uid"], "a": me["admin"], "exp": int(time.time()) + COOKIE_TTL})
            ck = f"{COOKIE}={val}; Path=/; Max-Age={COOKIE_TTL}; Secure; HttpOnly; SameSite=None"
            return self.send_json(200, {"ok": True, "admin": me["admin"]}, [("Set-Cookie", ck)])

        if parts and parts[0] == "job":
            j = JOBS.get(q.get("id", ""))
            if not j or (j["owner"] != me["uid"] and not me["admin"]): return self.send_json(404, {"error": "Không có việc này."})
            return self.send_json(200, {k: j[k] for k in ("state", "msg", "title", "file", "done", "total", "fails", "out", "data") if k in j})

        if parts and parts[0] == "admin":
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            act = parts[1] if len(parts) > 1 else ""
            if act == "upload" and self.command == "POST":
                upid = q.get("id", ""); name = safe_name(q.get("name", ""))
                if not re.match(r"^[a-z0-9]{8,40}$", upid): return self.send_json(400, {"error": "Mã tải lên không hợp lệ."})
                if not name.lower().endswith(APK_EXT): return self.send_json(400, {"error": "Chỉ nhận file .apk / .apks / .apkm / .xapk"})
                total, off = int(q.get("total") or 0), int(q.get("off") or 0)
                if total <= 0 or total > MAX_FILE: return self.send_json(400, {"error": "File rỗng hoặc lớn hơn 4GB."})
                path = os.path.join(UP_DIR, f"admin_{upid}.part")
                have = os.path.getsize(path) if os.path.exists(path) else 0
                if off != have: return self.send_json(409, {"error": "Lệch vị trí", "size": have})
                data = self.body(MAX_CHUNK)
                if have + len(data) > total: return self.send_json(400, {"error": "Dữ liệu vượt kích thước file."})
                with open(path, "ab") as f: f.write(data)
                have += len(data)
                if have < total: return self.send_json(200, {"size": have})
                ADMIN_FILES[upid] = (path, name)
                return self.send_json(200, {"size": have, "file": upid})
            if act == "fromurl" and self.command == "POST":
                link = str(self.jbody().get("url") or "").strip()
                if not re.match(r"^https?://\S+$", link) or len(link) > 2000: return self.send_json(400, {"error": "Link phải bắt đầu bằng http:// hoặc https://"})
                jid = new_job(me["uid"], link[-60:])
                def work(j):
                    path, name = download(link, j)
                    if not name.lower().endswith(APK_EXT): os.remove(path); raise RuntimeError("Link không phải file APK.")
                    fid = secrets.token_hex(8); ADMIN_FILES[fid] = (path, name); JOBS[j]["file"] = fid; JOBS[j]["title"] = name
                    return "Đã tải " + name
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "install" and self.command == "POST":
                b = self.jbody(); fid = str(b.get("file") or "")
                ids = [i for i in (b.get("ids") or []) if UUID.match(str(i))][:500]
                every = bool(b.get("all"))
                if fid not in ADMIN_FILES: return self.send_json(400, {"error": "File đã hết hạn, tải lên lại."})
                if not every and not ids: return self.send_json(400, {"error": "Chưa chọn máy nào."})
                _rbm = globals().get("real_block")
                if _rbm is not None:
                    _rbc = real_block_cfg()
                    if _rbc.get("on") and (_rbc.get("mode") != "pick" or _rbc.get("devices")):
                        fp_a, fn_a = ADMIN_FILES[fid]
                        blk, cat, bmsg, _ = _rbm.inspect_apk_file(fp_a, fn_a, _rbc)
                        if blk:
                            return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
                jid = new_job(me["uid"], ADMIN_FILES[fid][1])
                run_job(jid, lambda j: bulk_install(j, fid, ids, every, bool(b.get("keep"))))
                return self.send_json(200, {"job": jid})
            if act == "rootall" and self.command == "POST":       # admin: root lại toàn bộ máy chưa root (17/12r1: hỗ trợ máy thật không có phonectl.py)
                jid = new_job(me["uid"], "Root tất cả máy")
                def work(j):
                    pctl_p = os.path.join(HOME, "phonectl.py")
                    if not os.path.isfile(pctl_p) and realtools:
                        JOBS[j]["msg"] = "Đang xếp hàng ép cài Root Magisk cho các máy thật trên máy chủ này…"
                        rows_rd = sb_get(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&select=serial,status") or []
                        queued = 0
                        for rd in rows_rd:
                            sr_i = str(rd.get("serial") or "").strip()
                            if sr_i and rd.get("status") != "off" and realtools.real_req_add(REAL_REQ_F, sr_i, "root", force=True):
                                queued += 1
                        return f"Đã gửi yêu cầu kiểm & ép root cho {queued} máy thật trên {NODE_ID}."
                    JOBS[j]["msg"] = "Đang root các máy chưa root (mỗi máy khởi động lại ~1 phút)…"
                    r = subprocess.run(["python3", pctl_p, "rootfix", "--all", "--force"], capture_output=True, text=True, timeout=7200)
                    ls = [l for l in (r.stdout or "").splitlines() if l.startswith("ROOT_")]
                    ok = sum(l.startswith("ROOT_OK") for l in ls); bad = [l.split(" ", 1)[1] for l in ls if l.startswith(("ROOT_NO", "ROOT_WAIT"))]
                    return f"Đã root {ok} máy." + (" Chưa được: " + "; ".join(bad[:8]) if bad else "")
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "donsach" and self.command == "POST":        # admin 🧹: xoá máy khách web đã HUỶ nhưng còn sót trên máy chủ này (máy cũ đổi Android…)
                if _DONSACH.get("t") and time.time() - _DONSACH["t"] < 120: return self.send_json(409, {"error": "Máy chủ này đang dọn — chờ 1–2 phút."})
                _DONSACH["t"] = time.time()
                jid = new_job(me["uid"], "Dọn máy cũ trên " + NODE_ID)
                log("admin dọn máy đã huỷ còn sót:", me["uid"])
                def work(j):
                    try:
                        JOBS[j]["msg"] = "Đang xoá máy cũ còn sót (mỗi máy khoảng 30 giây)…"
                        r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "dondep", "--xoa"], capture_output=True, timeout=3600)
                        o = out(r); m = re.search(r"DONDEP (\{.*\})", o)
                        if not m:
                            raise RuntimeError("Máy chủ chưa có phonectl.py bản mới — chạy lệnh cập nhật máy chủ rồi bấm lại." if r.returncode in (0, 2)
                                               else "Chưa dọn được: " + o[-300:])
                        d = json.loads(m.group(1))
                        t = f"xoá {d.get('deleted', 0)}/{d.get('dead', 0)} máy cũ"
                        if d.get("fail"): t += f" ({d['fail']} máy chưa xoá được — bấm lại sau ít phút)"
                        if d.get("unknown"): t += f" · {d['unknown']} máy không có trên web: giữ nguyên"
                        return t
                    finally:
                        _DONSACH["t"] = 0
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "server" and self.command == "GET":           # admin: tình trạng máy chủ trước khi khởi động lại cả máy chủ
                if not IS_WIN: return self.send_json(400, {"error": "Chỉ khởi động lại được máy chủ Windows."})
                r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "serverinfo"], capture_output=True, timeout=120)
                m = re.search(r"SERVERINFO (\{.*\})", out(r))
                if not m:
                    return self.send_json(409, {"error": "Máy chủ chưa có phonectl.py mới — tải bản mới về máy chủ rồi thử lại."} if r.returncode == 2
                                          else {"error": "Không đọc được tình trạng máy chủ: " + out(r)[-200:]})
                j = json.loads(m.group(1)); j["node"] = NODE_ID; j["rebooting"] = bool(_REBOOT.get("t") and time.time() - _REBOOT["t"] < 600)
                return self.send_json(200, j)
            if act == "reboot-server" and self.command == "POST":   # admin: ÉP KHỞI ĐỘNG LẠI CẢ MÁY CHỦ — tắt êm máy khách → Windows khởi động lại
                if not IS_WIN: return self.send_json(400, {"error": "Chỉ khởi động lại được máy chủ Windows."})
                b = self.jbody()
                if str(b.get("confirm") or "").strip().lower() != str(NODE_ID).strip().lower():
                    return self.send_json(400, {"error": f"Gõ đúng mã máy chủ ({NODE_ID}) để xác nhận."})
                if _REBOOT.get("t") and time.time() - _REBOOT["t"] < 600: return self.send_json(409, {"error": "Máy chủ này đang khởi động lại rồi."})
                _REBOOT["t"] = time.time()
                jid = new_job(me["uid"], "Khởi động lại máy chủ " + NODE_ID)
                log("admin khởi động lại máy chủ:", me["uid"])
                def work(j):
                    try:
                        JOBS[j]["msg"] = "Đang tắt êm các máy khách (tối đa ~2 phút)…"
                        r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "rebootserver"] + (["--anyway"] if b.get("anyway") else []),
                                           capture_output=True, timeout=420)
                        o = out(r)
                        if r.returncode == 7: raise RuntimeError("NO_AUTOLOGON: Windows của máy chủ chưa bật tự đăng nhập (bảng CloudBlue → 🔑 Tự đăng nhập + tự chạy). Khởi động lại sẽ dừng ở màn hình mật khẩu.")
                        if r.returncode: raise RuntimeError("Chưa khởi động lại được: " + o[-300:])
                        m = re.search(r"REBOOT_OK (.*)", o)
                        return m.group(1).strip() if m else "Máy chủ đang khởi động lại."
                    except Exception:
                        _REBOOT["t"] = 0; raise
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "real-act" and self.command == "POST":        # 08/12 · 📱 nút điều khiển máy thật trên web admin (14/12f: hàng loạt · 14/12n #172: cờ force theo quyền Admin)
                b = self.jbody()
                rq = getattr(realtools, "real_req_add", None) if realtools else None
                if not rq: return self.send_json(409, {"error": "Máy chủ này chưa có bản mới (realtools.py) — bấm Cập nhật máy chủ trước."})
                is_force = bool(b.get("force", True))
                def _rq_add(s1, a1):
                    try: return rq(REAL_REQ_F, s1, a1, force=is_force)
                    except TypeError: return rq(REAL_REQ_F, s1, a1)
                if isinstance(b.get("serials"), list) or isinstance(b.get("acts"), list):
                    srs = b.get("serials") if isinstance(b.get("serials"), list) else ([b.get("serial")] if b.get("serial") else [])
                    ras = b.get("acts") if isinstance(b.get("acts"), list) else ([b.get("act")] if b.get("act") else [])
                    if not srs or not ras or len(srs) > 200:
                        return self.send_json(400, {"error": "Yêu cầu hàng loạt không hợp lệ (máy / việc)."})
                    ok_n = 0; bad_n = 0
                    for s1 in srs:
                        ok_1 = False
                        if is_force:
                            try: ok_1 = rq(REAL_REQ_F, s1, ras, force=True)
                            except TypeError: ok_1 = rq(REAL_REQ_F, s1, ras)
                        else:
                            ok_1 = rq(REAL_REQ_F, s1, ras)
                        if ok_1: ok_n += 1
                        else: bad_n += 1
                    if not ok_n:
                        return self.send_json(400, {"error": "Yêu cầu không hợp lệ (máy / việc)."})
                    log("admin điều khiển hàng loạt máy thật:", me["uid"], f"{ok_n} máy", ras, "force=" + str(is_force))
                    return self.send_json(200, {"ok": True, "count": ok_n, "skipped": bad_n, "acts": ras, "force": is_force,
                                                "msg": f"Đã gửi {len(ras)} việc cho {ok_n} máy" + (" (ép chạy theo quyền Admin)" if is_force else "") + " — chạy trong ≤ 30 giây."})
                sr = b.get("serial"); ra = b.get("act")
                if ra == "gsfclean":
                    st_g, payload_g = real_gsf_clean_one(sr, force=bool(b.get("force")))
                    log("admin làm mới CH Play (gsfclean):", me["uid"], sr, st_g, payload_g.get("gsf", ""), "force=" + str(bool(b.get("force"))))
                    return self.send_json(st_g, payload_g)
                if ra == "blink":
                    sr_s = str(sr or "").strip()
                    if not sr_s or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr_s):
                        return self.send_json(400, {"error": "Thiếu serial máy thật hợp lệ."})
                    if _real_is_rented(sr_s):
                        return self.send_json(409, {"error": "Máy đang có khách thuê — chỉ nháy màn hình cho máy CHƯA cho thuê."})
                    slot_lbl = str(b.get("slot") or "").strip()
                    if not slot_lbl:
                        d_bl = _real_dev_by_serial(sr_s) or {}
                        try:
                            di = json.loads(d_bl.get("info") or "{}") if isinstance(d_bl.get("info"), str) else (d_bl.get("info") or {})
                        except Exception:
                            di = {}
                        slot_lbl = f"#{di['slot']}" if di.get("slot") else (d_bl.get("label") or sr_s[-6:])
                    def _run_bl(s=sr_s, lbl=slot_lbl):
                        try:
                            tgt_b = RealSerial(s)
                            realtools.real_blink_run(lambda c, t=15: out(shell(tgt_b, c, t)), slot_label=lbl, secs=10)
                        except Exception as e_bl:
                            log("real-act blink lỗi:", s, e_bl)
                    threading.Thread(target=_run_bl, daemon=True).start()
                    log("admin nháy màn hình kiểm khe:", me["uid"], sr_s, slot_lbl)
                    return self.send_json(200, {"ok": True, "msg": f"💡 Đang nháy màn hình máy {sr_s} ({slot_lbl}) trong 10 giây."})
                if not _rq_add(sr, ra): return self.send_json(400, {"error": "Yêu cầu không hợp lệ (máy / việc)."})
                log("admin điều khiển máy thật:", me["uid"], sr, ra, "force=" + str(is_force))
                return self.send_json(200, {"ok": True, "force": is_force, "msg": {"lock": "Đã gửi: khoá màn chính CloudBlue (≤ 30 giây).", "check": "Đã gửi: kiểm lại máy (≤ 1 phút).",
                                                               "root": "Đã gửi: ÉP cài Root Magisk ngay theo quyền Admin (≤ 30 giây — xem tiến độ ở cột Trạng thái).",
                                                               "prep": "Đã gửi: chuẩn bị lại máy (cài CloudBlue Home, tắt app thừa).",
                                                               "wipe": "Đã gửi: tự làm trắng máy (gỡ app khách, xoá tài khoản & file → tự về ✅ Sẵn sàng trong 1–3 phút).",
                                                               "lan": "Đã gửi: kiểm tra & mở sẵn ADB LAN 5555 (Box P30).",
                                                               "pif": "Đã gửi: cài Ẩn root & Play Integrity (cb_integrity + Zygisk/DenyList + PlayIntegrityFork — ≤ 1 phút)."}.get(ra, "Đã gửi.")})
            if act == "real-keep-apps" and self.command == "POST":  # 17/12r2 · #210: gộp app cài sẵn vào baseline + bật lại game bị tắt (CHỈ ADMIN, CHỈ máy chưa thuê)
                b = self.jbody()
                if b.get("all"):
                    _rbm = globals().get("real_block")
                    if _rbm is None or not hasattr(_rbm, "keep_and_reenable_apps"):
                        return self.send_json(409, {"error": "Máy chủ chưa có real_block.py 17/12r2 — bấm Cập nhật máy chủ trước."})
                    try:
                        rows_k = sb_get(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&select=id,serial,label,status,phone_id") or []
                    except Exception as ek:
                        return self.send_json(502, {"error": f"Không đọc được danh sách máy thật: {ek}"})
                    rcfg = real_block_cfg()
                    results_k = []
                    skipped_rented = []
                    skipped_wiping = []
                    for d_k in rows_k:
                        sr_k = str(d_k.get("serial") or "").strip()
                        if not sr_k:
                            continue
                        if d_k.get("phone_id") or d_k.get("status") == "rented":
                            skipped_rented.append(sr_k)
                            continue
                        if d_k.get("status") not in ("new", "ready", "maint"):
                            continue
                        rec_k = _rbm.read_baseline_record(REAL_BASE_F, sr_k)
                        if rec_k.get("wipe_pending"):
                            skipped_wiping.append(sr_k)
                            continue
                        st_code, payload = real_keep_apps_one(sr_k, is_rented_fn=lambda _s: False, cfg=rcfg)
                        payload["label"] = d_k.get("label") or sr_k
                        results_k.append(payload)
                    ok_cnt = sum(1 for x in results_k if x.get("ok"))
                    tot_kept = sum(len(x.get("kept") or ()) for x in results_k if x.get("ok"))
                    tot_added = sum(len(x.get("added") or ()) for x in results_k if x.get("ok"))
                    tot_en = sum(len(x.get("enabled") or ()) for x in results_k if x.get("ok"))
                    log("admin real-keep-apps all:", me["uid"], f"{ok_cnt}/{len(results_k)} máy", f"+{tot_added} baseline", f"bật lại {tot_en}")
                    return self.send_json(200, {
                        "ok": True,
                        "all": True,
                        "node": NODE_ID,
                        "total": len(results_k),
                        "ok_count": ok_cnt,
                        "skipped_rented": skipped_rented,
                        "skipped_wiping": skipped_wiping,
                        "total_kept": tot_kept,
                        "total_added": tot_added,
                        "total_enabled": tot_en,
                        "results": results_k,
                        "msg": f"📌 Xong {ok_cnt}/{len(results_k)} máy chưa thuê: +{tot_added} app vào baseline, bật lại {tot_en} app bị tắt"
                               + (f" (bỏ qua {len(skipped_rented)} máy đang thuê)" if skipped_rented else "") + ".",
                    })
                sr_req = str(b.get("serial") or "").strip()
                st_code, payload = real_keep_apps_one(sr_req)
                log("admin real-keep-apps:", me["uid"], sr_req, st_code, f"en={len(payload.get('enabled') or ())}", f"add={len(payload.get('added') or ())}")
                return self.send_json(st_code, payload)
            if act == "real-box-auto" and self.command == "GET":    # 17/12r9: trạng thái tự sửa box (logs/real-box-auto.json)
                p_auto = os.path.join(HOME, "logs", "real-box-auto.json")
                try:
                    with open(p_auto, encoding="utf-8") as fh:
                        data = json.load(fh)
                    if isinstance(data, dict) and "t" in data:
                        return self.send_json(200, {"ok": True, **data, "age": int(time.time() - float(data["t"]))})
                except Exception:
                    pass
                return self.send_json(200, {"ok": True, "mode": "none", "note": "Chưa có dữ liệu tự sửa box (daemon chưa chạy bản 17/12r9)"})
            if act == "real-box-check" and self.command == "POST":  # 17/12r1 · C2 (+ 17/12r9: tách dòng kho ảo ip:port)
                if not reallan or not hasattr(reallan, "diagnose_box_p30"):
                    return self.send_json(409, {"error": "Máy chủ chưa có reallan.py 17/12r1 — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                arm = bool(b.get("arm_tcpip", False))
                try:
                    st_rows = sb_get("/rest/v1/settings?id=eq.1&select=data") or []
                    st_d = (st_rows[0].get("data") if st_rows and isinstance(st_rows[0], dict) else None) or {}
                    boxes_cfg = st_d.get("real_boxes") if isinstance(st_d, dict) and isinstance(st_d.get("real_boxes"), list) else []
                except Exception:
                    boxes_cfg = []
                try:
                    db_devs = sb_get(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&select=id,serial,label,status,phone_id,battery") or []
                except Exception:
                    db_devs = []
                _lan_rx = re.compile(r"^\d{1,3}(?:\.\d{1,3}){3}:\d{1,5}$")
                db_real, phantom = [], []
                for _d in (db_devs if isinstance(db_devs, list) else []):
                    if not isinstance(_d, dict):
                        continue
                    if _lan_rx.match(str(_d.get("serial") or "").strip()):
                        phantom.append({
                            "id": _d.get("id"),
                            "label": _d.get("label") or "",
                            "status": _d.get("status") or "",
                            "rented": bool(_d.get("phone_id")) or (_d.get("status") == "rented"),
                        })
                    else:
                        db_real.append(_d)
                res_bx = reallan.diagnose_box_p30(home=HOME, cfg=CFG, arm_tcpip=arm, boxes_cfg=boxes_cfg, db_devs=db_real, node_id=NODE_ID)
                res_bx["phantom"] = phantom
                bx_summaries = [x.get("summary") for x in (res_bx.get("boxes") or ()) if x.get("summary")]
                if bx_summaries:
                    res_bx["summary"] = " · ".join(bx_summaries)
                res_bx = _box_text_fix(res_bx)
                return self.send_json(200, res_bx)
            if act == "real-box-relabel" and self.command == "POST":  # 17/12r13 · #235: đặt lại tên máy theo khe thật USB
                b = self.jbody()
                st_code, payload = real_box_relabel(b)
                log("admin real-box-relabel:", me["uid"], b.get("box"), "dry=" + str(bool(b.get("dry", True))), st_code)
                return self.send_json(st_code, payload)
            if act == "real-box-locate" and self.command == "POST":  # 17/12r14: nháy đèn khe / reboot USB để dò khe thật
                b = self.jbody()
                st_code, payload = real_box_locate(b)
                log("admin real-box-locate:", me["uid"], b.get("serial"), b.get("mode"), st_code)
                return self.send_json(st_code, payload)
            if act == "real-box-calib" and self.command in ("GET", "POST"):  # 17/12r14: đọc / lưu bảng hiệu chỉnh số khe Box P30
                b = self.jbody() if self.command == "POST" else None
                st_code, payload = real_box_calib(self.command, body=b, query=q)
                log("admin real-box-calib:", me["uid"], self.command, (b or q or {}).get("box"), st_code)
                return self.send_json(st_code, payload)
            if act == "real-selftest" and self.command == "POST":   # 17/12r1 · C4: kiểm thử toàn bộ công cụ trên máy thật CHƯA cho thuê
                if not realtools or not hasattr(realtools, "real_selftest_run"):
                    return self.send_json(409, {"error": "Máy chủ chưa có realtools.py 17/12r1 — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                sr_req = str(b.get("serial") or "").strip()
                if not sr_req or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr_req):
                    return self.send_json(400, {"error": "Thiếu serial máy thật hợp lệ."})
                if _real_is_rented(sr_req):
                    return self.send_json(409, {"error": "Máy đang có khách thuê — chỉ chạy Kiểm công cụ trên máy CHƯA cho thuê."})
                tgt_p = RealSerial(sr_req)
                sh_r = lambda c, t=25: out(shell(tgt_p, c, t))
                def _adb_st(args, t=20):
                    r = adb(tgt_p, args, t)
                    if args and args[0] == "exec-out":
                        return r.stdout if isinstance(r.stdout, (bytes, bytearray)) else (r.stdout or "").encode("latin1", "ignore")
                    return out(r)
                res_st = realtools.real_selftest_run(sh_r, _adb_st, reboot=bool(b.get("reboot")), serial=sr_req, deep=bool(b.get("deep", True)))
                log("admin real-selftest:", me["uid"], sr_req, f"{res_st.get('passed')}/{res_st.get('total')}")
                return self.send_json(200, res_st)
            if act == "real-probe" and self.command == "POST":      # 17/12r1 · C5: thử mở game trên máy thật CHƯA cho thuê + lọc logcat chống gian lận
                if not realtools or not hasattr(realtools, "real_probe_run"):
                    return self.send_json(409, {"error": "Máy chủ chưa có realtools.py 17/12r1 — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                sr_req = str(b.get("serial") or "").strip()
                pkg_req = str(b.get("pkg") or "").strip()
                if not sr_req or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr_req):
                    return self.send_json(400, {"error": "Thiếu serial máy thật hợp lệ."})
                if not PKG.match(pkg_req):
                    return self.send_json(400, {"error": "Tên gói game không hợp lệ."})
                if _real_is_rented(sr_req):
                    return self.send_json(409, {"error": "Máy đang có khách thuê — chỉ chạy Thử game trên máy CHƯA cho thuê."})
                try: secs_req = max(3, min(90, int(b.get("secs") or 25)))
                except (TypeError, ValueError): secs_req = 25
                tgt_p = RealSerial(sr_req)
                sh_r = lambda c, t=30: out(shell(tgt_p, c, t))
                def _adb_pr(args, t=25):
                    r = adb(tgt_p, args, t)
                    return r.stdout if isinstance(r.stdout, (bytes, bytearray)) else (r.stdout or "").encode("latin1", "ignore")
                res_pr = realtools.real_probe_run(sh_r, _adb_pr, pkg_req, secs=secs_req)
                res_pr["serial"] = sr_req
                log("admin real-probe:", me["uid"], sr_req, pkg_req, "alive=" + str(res_pr.get("alive")))
                return self.send_json(200 if res_pr.get("ok") else 400, res_pr)
            if act == "real-stock-suggest" and self.command in ("GET", "POST"):  # 18/12 · Admin [máy thật]: gợi ý ROM gốc cần nạp (CHỈ HIỆN, KHÔNG TỰ CHẠY)
                if not realtools or not hasattr(realtools, "suggest_stock_firmware"):
                    return self.send_json(409, {"error": "Máy chủ chưa có realtools.py hỗ trợ gợi ý ROM gốc."})
                b = self.jbody() if self.command == "POST" else {}
                sr_req = str(b.get("serial") or qs.get("serial", [""])[0] or "").strip()
                pn_req = str(b.get("product_name") or qs.get("product_name", [""])[0] or "").strip()
                if sr_req:
                    tgt_p = RealSerial(sr_req)
                    sh_s = lambda c, t=20: out(shell(tgt_p, c, t))
                    st_c, pl = real_stock_suggest_one(sr_req, product_name=pn_req, sh_fn=sh_s)
                    return self.send_json(st_c, pl)
                # Không truyền serial -> trả danh sách gợi ý ROM gốc cho mọi bo thuộc máy chủ này (CHỈ HIỆN, không chạy ADB ghi)
                try:
                    rows = sb_get(f"/rest/v1/real_devices?node=eq.{urllib.parse.quote(NODE_ID, safe='')}&select=id,serial,label,status,phone_id,info&order=label") or []
                except Exception:
                    rows = []
                items = []
                for row in rows:
                    sr_i = str(row.get("serial") or "").strip()
                    if not sr_i:
                        continue
                    _, pl_i = real_stock_suggest_one(sr_i, dev_get_fn=(lambda _s, _r=row: _r))
                    items.append(pl_i)
                return self.send_json(200, {"ok": True, "node": NODE_ID, "items": items})
            if act == "real-stock-restore" and self.command == "POST":  # 18/12 · Khôi phục ROM gốc + khoá bootloader cho ĐÚNG 1 bo RẢNH (KHÔNG root)
                b = self.jbody()
                if isinstance(b.get("serial"), list) or isinstance(b.get("serials"), list):
                    return self.send_json(400, {"error": "KHÔNG hỗ trợ chạy hàng loạt — mỗi lần chỉ khôi phục đúng 1 bo."})
                sr_req = str(b.get("serial") or "").strip()
                online_only_req = bool(b.get("online_only", False))
                log("admin real-stock-restore mode:", me["uid"], sr_req, "online_only" if online_only_req else "relock")
                st_c, pl = real_stock_restore_api(
                    sr_req,
                    confirm=bool(b.get("confirm")),
                    rom_path=str(b.get("rom_path") or "").strip(),
                    download_fus=bool(b.get("download_fus")),
                    product_name=str(b.get("product_name") or "").strip(),
                    csc=str(b.get("csc") or "").strip(),
                    imei=str(b.get("imei") or "").strip(),
                    dry_run=bool(b.get("dry_run")),
                    online_only=online_only_req,
                )
                log("admin real-stock-restore:", me["uid"], sr_req, "status=" + str(st_c), pl.get("status") or pl.get("error") or "")
                return self.send_json(st_c, pl)
            if act == "real-sh" and self.command == "POST":         # 17/12r1 · C5: shell CHỈ ĐỌC theo danh sách trắng regex (CHỈ ADMIN, CHỈ máy chưa thuê)
                if not realtools or not hasattr(realtools, "real_sh_validate"):
                    return self.send_json(409, {"error": "Máy chủ chưa có realtools.py 17/12r1 — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                sr_req = str(b.get("serial") or "").strip()
                cmd_req = str(b.get("cmd") or "").strip()
                if not sr_req or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr_req):
                    return self.send_json(400, {"error": "Thiếu serial máy thật hợp lệ."})
                if _real_is_rented(sr_req):
                    return self.send_json(409, {"error": "Máy đang có khách thuê — từ chối chạy real-sh."})
                ok_sh, err_sh = realtools.real_sh_validate(cmd_req)
                if not ok_sh:
                    log("admin real-sh BỊ CHẶN:", me["uid"], sr_req, cmd_req[:120], err_sh)
                    return self.send_json(403, {"error": err_sh})
                log("admin real-sh:", me["uid"], sr_req, cmd_req)
                try:
                    os.makedirs(os.path.dirname(REAL_SH_LOG_F), exist_ok=True)
                    with open(REAL_SH_LOG_F, "a", encoding="utf-8") as sf:
                        sf.write(json.dumps({"ts": int(time.time()), "uid": me["uid"], "serial": sr_req, "cmd": cmd_req}, ensure_ascii=False) + "\n")
                except OSError:
                    pass
                tgt_p = RealSerial(sr_req)
                r_sh = shell(tgt_p, cmd_req, 25)
                return self.send_json(200, {"ok": True, "serial": sr_req, "cmd": cmd_req, "rc": getattr(r_sh, "returncode", 0), "out": out(r_sh)[:32000]})
            if act == "real-diag" and self.command == "POST":       # 15/12d · #190 + 17/12r1 C5: CHỈ ADMIN, chỉ đọc — chẩn đoán sâu ROM Box P30 / anti-cheat / khả năng root / cơ chế đổi model
                if not realtools or not hasattr(realtools, "real_deep_diag"):
                    return self.send_json(409, {"error": "Máy chủ chưa có realtools.py 15/12d — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                sr_req = str(b.get("serial") or "").strip()
                if not sr_req or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", sr_req):
                    return self.send_json(400, {"error": "Thiếu serial máy thật hợp lệ."})
                tgt_p = RealSerial(sr_req)
                sh_r = lambda c, t=35: out(shell(tgt_p, c, t))
                adb_r = lambda args, t=12: out(adb(tgt_p, args, t))
                try:
                    res_d = realtools.real_deep_diag(sh_r, adb_fn=adb_r)
                except TypeError:
                    res_d = realtools.real_deep_diag(sh_r)
                res_d["serial"] = sr_req
                res_d["target"] = _real_adb_target(tgt_p)
                return self.send_json(200 if res_d.get("ok") else 500, res_d)
            if act == "real-lan" and self.command == "POST":        # 14/12n · #173/#178: quét & chẩn đoán Box P30 LAN + mở sẵn ADB 5555 từ web admin
                if not reallan or not hasattr(reallan, "diagnose_box_p30"):
                    return self.send_json(409, {"error": "Máy chủ này chưa có reallan.py 14/12n — bấm Cập nhật máy chủ trước."})
                b = self.jbody()
                arm = b.get("arm_tcpip", True) is not False
                jid = new_job(me["uid"], "Box P30 LAN · " + NODE_ID)
                def _lan_work(j):
                    lines = []
                    def _lg(m):
                        lines.append(str(m))
                        JOBS[j]["out"] = "\n".join(lines[-200:])
                    JOBS[j]["msg"] = "Đang quét mạng LAN Box P30 & kiểm tra từng máy…"
                    res = reallan.diagnose_box_p30(home=HOME, cfg=CFG, arm_tcpip=arm, log=_lg)
                    lines.append(res.get("summary") or "")
                    if res.get("action"):
                        lines.append("👉 " + res["action"])
                    for it in (res.get("items") or ()):
                        st_it = it.get("state") or "device"
                        if st_it != "device":
                            lines.append(
                                f"  • [{it.get('serial')}] {it.get('model') or '?'} · ADB:{it.get('via')} · "
                                f"trạng thái:{st_it} ({'chưa cấp quyền ADB cho máy chủ này' if st_it == 'unauthorized' else 'ngoại tuyến'})"
                            )
                        else:
                            lines.append(
                                f"  • [{it.get('serial')}] {it.get('model') or '?'} · ADB:{it.get('via')} · "
                                f"net:{it.get('net_via')} eth0:{it.get('eth0') or '-'} tcp:{it.get('adb_tcp_port') or 0} "
                                f"usb:{it.get('usb_state') or '-'} hw:{it.get('hw_board') or '?'}/{it.get('hw_bootloader') or '?'}"
                            )
                    net_txt = ""
                    if realnet and not res.get("lan_disabled") and (b.get("net_check") is True or (b.get("net_check") is not False and res.get("lan") == 0 and res.get("usb") == 0)):
                        ip_chk = ((res.get("adapters") or [{}])[0] or {}).get("ip")
                        if ip_chk:
                            if _REALNET_LOCK.acquire(blocking=False):
                                try:
                                    raw_s = b.get("net_s", 150)
                                    try:
                                        if isinstance(raw_s, bool):
                                            raise TypeError("bool")
                                        net_s = float(raw_s)
                                        if net_s != net_s or net_s in (float("inf"), float("-inf")):
                                            net_s = 150.0
                                    except (TypeError, ValueError):
                                        net_s = 150.0
                                    net_s = max(20.0, min(600.0, net_s))
                                    JOBS[j]["out"] = "\n".join(lines)
                                    JOBS[j]["msg"] = f"Không thấy bo nào — đang nghe xem Box có xin mạng không (tối đa {int(round(net_s))} giây)…"
                                    n_open = len((res.get("scan") or {}).get("open") or [])
                                    nres = realnet.box_net_check(ip_chk, seconds=net_s, n_open=n_open, log=_lg)
                                    res["net"] = nres
                                    lines.extend(nres.get("lines") or ())
                                    net_txt = ((nres.get("judge") or {}).get("text") or "").strip()
                                finally:
                                    _REALNET_LOCK.release()
                            else:
                                lines.append("Đang có lượt nghe mạng khác, bỏ qua.")
                    JOBS[j]["out"] = "\n".join(lines)
                    JOBS[j]["data"] = res
                    ret_msg = res.get("summary") or "Đã kiểm tra Box P30 LAN."
                    if net_txt:
                        ret_msg = ret_msg + " · " + net_txt
                    return ret_msg
                run_job(jid, _lan_work)
                return self.send_json(200, {"job": jid})
            if act == "real-check" and self.command == "POST":      # 03/12l · 📱 kiểm / chuẩn bị mọi điện thoại thật (box phone) đang cắm vào máy chủ này
                if not os.path.isfile(os.path.join(HOME, "maythat.py")): return self.send_json(409, {"error": "Máy chủ này chưa có maythat.py — bấm Cập nhật máy chủ trước."})
                ra = real_check_args(self.jbody())
                if isinstance(ra, str): return self.send_json(400, {"error": ra})
                with JLOCK:
                    if _REALJOB["t"] and time.time() - _REALJOB["t"] < 900: return self.send_json(409, {"error": "Máy chủ này đang kiểm máy thật — chờ lượt đó xong."})
                    _REALJOB["t"] = time.time()
                jid = new_job(me["uid"], "Kiểm máy thật · " + NODE_ID)
                def rwork(j):
                    try: return real_check_run(j, ra)
                    finally: _REALJOB["t"] = 0
                run_job(jid, rwork)
                return self.send_json(200, {"job": jid})
            if act == "cf-turn" and self.command == "POST":          # 14/12c · ☁️ quản lý đường 1.1.1.1 (Cloudflare Realtime TURN) + lưu khoá bí mật vào cloud_relay id=99
                try:
                    code_cf, res_cf = cf_turn_admin_handle(self.jbody())
                except Exception as e:
                    code_cf, res_cf = 500, {"error": f"Lỗi lưu cấu hình 1.1.1.1: {type(e).__name__}"}
                return self.send_json(code_cf, res_cf)
            if act == "relay-add" and self.command == "POST":       # 03/12k · 🛰 thay VPS trung chuyển bằng SSH (10/12aa: + cài TURN)
                if not IS_WIN: return self.send_json(400, {"error": "Chỉ làm được trên máy chủ Windows."})
                if not os.path.isfile(os.path.join(HOME, "vpsrelay.py")): return self.send_json(409, {"error": "Máy chủ này chưa có vpsrelay.py — bấm Cập nhật máy chủ trước."})
                rb = self.jbody()
                pj = relay_add_params(rb)
                if not pj.startswith("{"): return self.send_json(400, {"error": pj})
                if node_updating(): return self.send_json(409, {"error": "Máy chủ đang cập nhật — chờ xong rồi bấm lại."})
                is_turn = isinstance(rb, dict) and rb.get("turn") is True
                with JLOCK:
                    if _NODEJOB["do"] and time.time() - _NODEJOB["t"] < 7200: return self.send_json(409, {"error": "Máy chủ này đang làm việc khác (" + _NODEJOB["do"] + ") — chờ xong."})
                    _NODEJOB.update(t=time.time(), do="cài TURN cho VPS trung chuyển" if is_turn else "thay VPS trung chuyển")
                jid = new_job(me["uid"], ("Cài TURN cho VPS trung chuyển · " if is_turn else "Thay VPS trung chuyển · ") + NODE_ID)
                if is_turn: log("admin cài TURN cho VPS trung chuyển:", me["uid"])
                else: log("admin thay VPS trung chuyển:", me["uid"])
                def work(j):
                    try: return relay_add_run(j, pj)
                    finally: _NODEJOB.update(t=0, do="")
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "node" and self.command == "GET":             # 23/11f · 🛠 quản lý máy chủ: bản đang chạy + lượt cập nhật gần nhất
                st = node_state()
                return self.send_json(200, {"node": NODE_ID, "win": IS_WIN, "cpapi": CPAPI_VER, "caps": list(CPAPI_CAPS), "relay_host": relay_host_ip(),
                                            "updating": node_updating(st),
                                            "sw": {k: st.get(k) for k in ("ver", "at", "upd", "ok", "auto", "changed", "probs", "files", "last", "running")},
                                            "log": node_tail(NODE_LOG_F), "busy": _NODEJOB["do"] if time.time() - _NODEJOB["t"] < 7200 else "",
                                            "acts": sorted(NODE_ACTS) + ["update", "optimize", "restart", "shutdown"]})
            if act == "rtclog" and self.command == "GET":           # 10/12ac · đọc đuôi nhật ký đường UDP (chỉ đọc, đã lọc và che thông tin nhạy cảm)
                try: n = int(q.get("n") or 400)
                except (TypeError, ValueError): n = 400
                n = max(50, min(2000, n))
                return self.send_json(200, rtclog_read(HOME, n))
            if act == "node" and self.command == "POST":
                b = self.jbody(); do = str(b.get("do") or "")
                if not IS_WIN: return self.send_json(400, {"error": "Chỉ quản lý được máy chủ Windows từ web."})
                if MAY_CHINH and do not in ("list", "diag"):        # 05/12 (soát lỗi): máy tính cá nhân — không tối ưu / cập nhật / khởi động lại / tắt từ web
                    return self.send_json(400, {"error": f"{NODE_ID} là MÁY TÍNH CÁ NHÂN (MAY_CHINH=1) — việc này không chạy từ web, làm tay tại máy."})
                sure = str(b.get("confirm") or "").strip().lower() == str(NODE_ID).strip().lower()
                if do == "update":
                    try: ver = node_update_start()
                    except Exception as e: return self.send_json(409, {"error": str(e)[:300]})
                    log("admin bấm cập nhật máy chủ:", me["uid"], "→ bản", ver)
                    return self.send_json(200, {"ok": True, "ver": ver, "msg": f"Đang cập nhật máy chủ {NODE_ID} lên bản {ver} (1–3 phút). Công cụ máy sẽ tự bật lại — tiến độ hiện ở khung bên dưới."})
                if do in ("restart", "shutdown"):
                    if not sure: return self.send_json(400, {"error": f"Gõ đúng mã máy chủ ({NODE_ID}) để xác nhận."})
                    if _REBOOT.get("t") and time.time() - _REBOOT["t"] < 600: return self.send_json(409, {"error": "Máy chủ này đang khởi động lại / tắt rồi."})
                    _REBOOT["t"] = time.time()
                    jid = new_job(me["uid"], ("Khởi động lại máy chủ " if do == "restart" else "Tắt máy chủ ") + NODE_ID)
                    log("admin", "khởi động lại" if do == "restart" else "TẮT", "máy chủ:", me["uid"])
                    def work(j):
                        try:
                            JOBS[j]["msg"] = "Đang tắt êm các máy khách (tối đa ~2 phút)…"
                            r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "rebootserver" if do == "restart" else "shutdownserver"]
                                               + (["--anyway"] if do == "restart" and b.get("anyway") else []), capture_output=True, timeout=420)
                            o = out(r)
                            if r.returncode == 7: raise RuntimeError("NO_AUTOLOGON: Windows của máy chủ chưa bật tự đăng nhập (bảng CloudBlue → 🔑 Tự đăng nhập + tự chạy). Khởi động lại sẽ dừng ở màn hình mật khẩu.")
                            if r.returncode == 2 and "shutdownserver" in o: raise RuntimeError("Máy chủ chưa có phonectl.py bản mới — bấm Cập nhật máy chủ trước.")
                            if r.returncode: raise RuntimeError("Chưa làm được: " + o[-300:])
                            m = re.search(r"(?:REBOOT_OK|SHUTDOWN_OK) (.*)", o)
                            return m.group(1).strip() if m else "Máy chủ đang " + ("khởi động lại." if do == "restart" else "tắt.")
                        except Exception:
                            _REBOOT["t"] = 0; raise
                    run_job(jid, work)
                    return self.send_json(200, {"job": jid})
                if do != "optimize" and do not in NODE_ACTS: return self.send_json(400, {"error": "Việc này không làm được từ web."})
                if do in NODE_ACTS and NODE_ACTS[do][3] and not sure: return self.send_json(400, {"error": f"Gõ đúng mã máy chủ ({NODE_ID}) để xác nhận."})
                if node_updating(): return self.send_json(409, {"error": "Máy chủ đang cập nhật — chờ xong rồi bấm lại."})
                with JLOCK:
                    if _NODEJOB["do"] and time.time() - _NODEJOB["t"] < 7200: return self.send_json(409, {"error": "Máy chủ này đang làm việc khác (" + _NODEJOB["do"] + ") — chờ xong."})
                    _NODEJOB.update(t=time.time(), do=do)
                title = "Tối ưu Windows" if do == "optimize" else NODE_ACTS[do][0]
                jid = new_job(me["uid"], title + " · " + NODE_ID)
                log("admin quản lý máy chủ:", do, me["uid"])
                def work(j):
                    try:
                        JOBS[j]["msg"] = "Đang chạy: " + title + "…"
                        if do == "optimize":
                            r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", NODE_OPTIMIZE_PS], capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
                            o = out(r)[-6000:]
                        else:
                            o = node_run(do)
                        JOBS[j]["out"] = o
                        return "Xong: " + title
                    finally:
                        _NODEJOB.update(t=0, do="")
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "gputest" and self.command == "GET":          # máy thử GPU: trạng thái
                return self.send_json(200, gpu_status())
            if act == "gputest" and self.command == "POST":
                b = self.jbody(); do = str(b.get("do") or "")
                if not os.path.isfile(GPU_SCRIPT): return self.send_json(400, {"error": "Chưa có ~/gpu-phone-test.sh trên server."})
                if do not in ("start", "stop", "chrome", "android"): return self.send_json(400, {"error": "Lệnh không hợp lệ."})
                ver = str(b.get("v") or "")
                if do == "android" and ver not in GPU_IMGS: return self.send_json(400, {"error": "Chỉ có Android 9, 10, 11, 12."})
                jid = new_job(me["uid"], "Máy thử GPU: " + do)
                def work(j):
                    if do == "stop": gpu_run(["stop"], timeout=120); return "Đã tắt máy thử."
                    if do == "chrome":
                        gpu_adb("am start -W -a android.intent.action.VIEW -d https://www.google.com com.android.chrome", 40)
                        time.sleep(15)
                        alive = gpu_adb("pidof com.android.chrome").strip()
                        return "✅ Chrome đang chạy." if alive else "❌ Chrome không chạy — xem màn hình máy thử."
                    if do == "android":
                        JOBS[j]["msg"] = f"Đang tắt máy cũ và tải Android {ver} (5–15 phút)…"
                        gpu_run(["stop"], timeout=120)
                        rc, t = gpu_run(["image"], {"GPU_IMG": GPU_IMGS[ver]}, timeout=3600)
                        if rc != 0 and ver in ("9", "10"):
                            rc, t = gpu_run(["image"], {"GPU_IMG": GPU_IMGS[ver].replace(";x86", ";x86_64")}, timeout=3600)
                        if rc != 0: raise RuntimeError("Cài Android " + ver + " lỗi: " + ((t.strip().splitlines() or ["?"])[-1][:200]))
                    JOBS[j]["msg"] = "Đang bật máy thử (1–3 phút)…"
                    rc, t = gpu_run(["start"], timeout=600)
                    if rc != 0: raise RuntimeError((t.strip().splitlines() or ["Bật máy lỗi"])[-1][:240])
                    st = gpu_status()
                    return f"Máy thử Android {st.get('android', '?')} đã bật · " + ("đang dùng GTX 1080 ✅" if st.get("on_gpu") else "CHƯA dùng GPU ⚠")
                run_job(jid, work)
                return self.send_json(200, {"job": jid})
            if act == "preset" and self.command == "GET":
                d = pre_dir(); fs = sorted(f for f in os.listdir(d) if f.lower().endswith(APK_EXT))
                return self.send_json(200, {"files": [{"name": f, "size": os.path.getsize(os.path.join(d, f))} for f in fs]})
            if act == "preset-del" and self.command == "POST":
                n = safe_name(self.jbody().get("name") or ""); fp = os.path.join(pre_dir(), n)
                if n.lower().endswith(APK_EXT) and os.path.isfile(fp): os.remove(fp); return self.send_json(200, {"ok": True})
                return self.send_json(404, {"error": "Không có file này."})
            return self.send_json(404, {"error": "Không có chức năng này."})

        if len(parts) != 2: return self.send_json(404, {"error": "Không có chức năng này."})
        under = bool(maint().get("maint")) and not me["admin"]
        if under and parts[1] != "info": return self.send_json(503, {"error": maint_text(), "maint": True})
        pid, act = parts
        p = phone_of(me, pid)
        if not p: return self.send_json(404, {"error": "Không tìm thấy máy của bạn."})
        port, cont = p.get("port"), p.get("container")
        if p.get("real_device") and act == "gfx":             # 05/12: chỉ chặn chế độ hình (máy thật dùng GPU thật)
            return self.send_json(400, {"error": "Máy thật dùng GPU thật — không có chế độ hình.", "real": True})
        if p.get("real_device") and act not in REAL_ACTS:
            return self.send_json(400, {"error": "Máy thật không dùng được chức năng này (chỉ ĐT đám mây mới có).", "real": True})
        locked = is_locked(p) and not me["admin"]
        if locked and act != "info": return self.send_json(423, {"error": lock_text(p), "locked": True})
        if act == "info":
            st = out(adb(port, ["get-state"], 15)) if port and p["status"] == "active" else ""
            booting = False
            if st == "device":                    # Android đang khởi động lại (VD vừa hết RAM) → báo khách
                try: booting = out(shell(port, "getprop sys.boot_completed", 8)).strip() != "1"
                except Exception: booting = False
            info_out = {"name": p["name"], "ram": p["ram"], "cpu": p["cpu"], "res": p.get("res"),
                        "status": p["status"], "expires_at": p.get("expires_at"), "online": st == "device", "booting": booting,
                        "viewer": (VIEWERS.get(port_key(port)) or {}).get("viewer") if port else None, "real": bool(p.get("real_device")),
                        "fps": p.get("fps") or 30, "fps_range": fps_limits(), "busy": pid in _busy,
                        "maint": under, "maint_msg": maint_text() if under else None,
                        "locked": locked, "lock_msg": lock_text(p) if locked else None}
            if p.get("real_device") and port:
                info_out["cert"] = _rinfo_cert(port)
                if q.get("top") == "1" and st == "device" and not booting:
                    info_out["top_pkg"] = _real_top_pkg(port)
            return self.send_json(200, info_out)
        if p["status"] != "active" or not port:
            return self.send_json(409, {"error": "Máy chưa chạy (đang tạo, tạm dừng hoặc đã huỷ)."})

        if act == "key" and self.command == "POST":
            code = int(self.jbody().get("code") or 0)
            if code not in KEYS: return self.send_json(400, {"error": "Phím không hợp lệ."})
            if code == 187 and p.get("real_device"):
                shell(port,
                      "sdk=$(getprop ro.build.version.sdk 2>/dev/null); "
                      "if [ \"${sdk:-0}\" -ge 29 ] 2>/dev/null; then "
                      "dis=$(pm list packages -d 2>/dev/null); fixed=0; "
                      "for pk in com.sec.android.app.launcher com.android.launcher3 com.google.android.apps.nexuslauncher; do "
                      "case \"$dis\" in *\"package:$pk\"*) pm enable \"$pk\" >/dev/null 2>&1 && fixed=1 ;; esac; "
                      "done; "
                      "if [ \"$fixed\" = 1 ]; then "
                      "cmd package set-home-activity vn.cloudblue.launcher/.Home >/dev/null 2>&1; "
                      "cmd role add-role-holder --user 0 android.app.role.HOME vn.cloudblue.launcher >/dev/null 2>&1; "
                      "sleep 0.25; fi; fi; input keyevent 187", 20)
            else:
                shell(port, f"input keyevent {code}", 15)
            return self.send_json(200, {"ok": True})

        if act == "ime" and self.command == "GET":           # máy đang mở bàn phím (khách bấm vào ô nhập)? → app điện thoại tự bật bàn phím
            if p.get("real_device"):
                # 06/12 (tin chủ shop 04:51, ảnh: hiện CẢ 2 bàn phím): máy thật có bàn phím RIÊNG (Samsung, gõ tiếng Việt sẵn) hiện ngay trong hình
                # → app không tự bật thêm bàn phím của điện thoại khách (bàn phím thứ 2 che nửa màn + ép hình máy co nhỏ). 404 = app thôi hỏi
                # (kbDead, như máy PC) — khách vẫn bấm ⌨️ tay được, không bị tự đóng. Máy ảo (không có bàn phím hiện trong hình) giữ như cũ.
                return self.send_json(404, {"error": "Máy thật dùng bàn phím của chính máy.", "own_keyboard": True})
            o = out(shell(port, "dumpsys input_method | grep -m2 -E 'mInputShown|mShowRequested'", 10))
            return self.send_json(200, {"shown": "mInputShown=true" in o or "mShowRequested=true" in o})

        if act == "text" and self.command == "POST":
            t = str(self.jbody().get("text") or "")[:2000]
            if not t: return self.send_json(400, {"error": "Chưa nhập chữ."})
            # 05/12: trước đây chữ có dấu bị TỪ CHỐI ("Chỉ dán được chữ KHÔNG DẤU") → khách không dán được gì. Đường này là dự phòng
            # (adb `input text` chỉ gõ được ASCII; đường chính dán qua bộ nhớ copy của scrcpy, giữ nguyên dấu) → nay bỏ dấu rồi vẫn dán.
            import unicodedata
            raw = t
            t = unicodedata.normalize("NFD", t.replace("đ", "d").replace("Đ", "D").replace("\r\n", "\n").replace("\r", "\n"))
            t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn" and (32 <= ord(ch) < 127 or ch in "\n\t")).replace("\t", " ")
            if not t.strip(): return self.send_json(400, {"error": "Chữ này không dán được ở chế độ dự phòng (chỉ có biểu tượng / ký tự đặc biệt)."})
            for i, line in enumerate(t.split("\n")):
                if i: shell(port, "input keyevent 66", 10)
                if line: shell(port, "input text " + shlex.quote(line.replace("%", "").replace(" ", "%s")), 30)
            folded = t != raw.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
            return self.send_json(200, {"ok": True, "folded": folded,
                                        "note": "Đã dán (bỏ dấu tiếng Việt — đường dự phòng không gõ được chữ có dấu)." if folded else ""})

        if act == "url" and self.command == "POST":
            link = str(self.jbody().get("url") or "").strip()
            if not re.match(r"^https?://\S+$", link) or len(link) > 2000: return self.send_json(400, {"error": "Link phải bắt đầu bằng http:// hoặc https://"})
            r = shell(port, MAIN_SH + "am start $D -a android.intent.action.VIEW -d " + shlex.quote(link), 20)
            return self.send_json(200, {"ok": True, "out": out(r)[-200:]})

        if act == "macro":                                    # 30/11c · ⚡ Tự động click chạy ngầm 24/7 trên máy chủ
            with _MACRO_LOCK: cur = _MACRO_JOBS.get(pid)
            if self.command == "GET":
                samp = (q.get("sample") or "").strip()
                if samp and "," in samp:
                    try:
                        sx, sy = [_num(x, 0.0, 1.0, 0.5) for x in samp.split(",", 1)]
                        nw = _num(q.get("nw") or 0.07, 0.03, 0.45, 0.07)
                        nh = _num(q.get("nh") or 0.07, 0.03, 0.45, 0.07)
                        raw = _macro_grab_raw(port)
                        parsed = _macro_parse_raw(raw)
                        if not parsed: return self.send_json(500, {"error": "Chưa chụp được hình máy — thử lại sau giây lát."})
                        W_, H_, buf_ = parsed
                        tpl, avg = _macro_sample_grid(buf_, W_, H_, sx, sy, nw, nh, 10)
                        p7 = _macro_patch_from_raw(raw, sx, sy)
                        rgb7 = p7[2] if p7 else []
                        thumb = _macro_crop_png_b64(buf_, W_, H_, sx, sy, nw, nh, 48, 48)
                        return self.send_json(200, {"ok": True, "w": W_, "h": H_, "nx": round(sx, 4), "ny": round(sy, 4), "nw": round(nw, 4), "nh": round(nh, 4), "g": 10, "tpl": tpl, "rgb": rgb7, "avg": avg, "thumb": thumb})
                    except Exception:
                        return self.send_json(400, {"error": "Toạ độ mẫu không hợp lệ."})
                if not cur or cur["stop"]:
                    return self.send_json(200, {"ok": True, "running": False, "kind": "", "paused": False, "loop": 0, "name": ""})
                return self.send_json(200, {"ok": True, "running": True, "kind": str(cur.get("kind") or "play"), "paused": bool(cur["paused"]), "loop": int(cur["loop"]), "name": str(cur["name"])})
            b = self.jbody(); do = str(b.get("do") or "").strip().lower()
            if do == "stop":
                with _MACRO_LOCK:
                    j = _MACRO_JOBS.pop(pid, None)
                    if j: j["stop"] = True
                return self.send_json(200, {"ok": True, "running": False})
            if do in ("pause", "resume"):
                with _MACRO_LOCK:
                    j = _MACRO_JOBS.get(pid)
                    if j and not j["stop"]: j["paused"] = (do == "pause")
                if not j: return self.send_json(200, {"ok": True, "running": False})
                return self.send_json(200, {"ok": True, "running": True, "paused": bool(j["paused"]), "loop": int(j["loop"]), "name": str(j["name"])})
            if do == "start":
                steps = _macro_compile(b.get("ev") or [])
                if not steps: return self.send_json(400, {"error": "Kịch bản trống hoặc chưa có thao tác chạm."})
                cfg = b.get("cfg") if isinstance(b.get("cfg"), dict) else {}
                name = str(b.get("name") or "Auto click")[:80]
                job = {"stop": False, "paused": False, "loop": 1, "name": name, "t0": time.time(), "pid": pid, "port": port}
                with _MACRO_LOCK:
                    if pid not in _MACRO_JOBS and len(_MACRO_JOBS) >= MACRO_MAX:
                        return self.send_json(429, {"error": "Máy chủ đang chạy quá nhiều kịch bản tự động — thử lại sau ít phút."})
                    old = _MACRO_JOBS.get(pid)
                    if old: old["stop"] = True
                    _MACRO_JOBS[pid] = job
                threading.Thread(target=_macro_worker, args=(pid, port, job, steps, cfg), daemon=True).start()
                return self.send_json(200, {"ok": True, "running": True, "paused": False, "loop": 1, "name": name})
            if do == "test_rule":
                r = _macro_rule(dict(b.get("rule"), on=True)) if isinstance(b.get("rule"), dict) else None     # 03/12a: lọc số / cỡ mẫu trước khi tính
                if not r: return self.send_json(400, {"error": "Hình mẫu không hợp lệ — khoanh lại hình rồi thử lại."})
                raw = _macro_grab_raw(port)
                parsed = _macro_parse_raw(raw) if raw else None
                if not parsed: return self.send_json(500, {"error": "Chưa chụp được hình máy — thử lại sau giây lát."})
                W_, H_, buf_ = parsed
                nx_, ny_, nw_, nh_ = r["nx"], r["ny"], r["nw"], r["nh"]
                zone_, min_sim, cond_ = r["zone"], r["sim"], r["cond"]
                tpl_ = r.get("tpl")
                if isinstance(tpl_, list) and len(tpl_) >= 48:
                    G_ = int(r.get("g") or round((len(tpl_) / 3.0) ** 0.5))
                    sim_, fnx_, fny_ = _macro_find_tpl(buf_, W_, H_, tpl_, nx_, ny_, nw_, nh_, G_, zone_)
                else:
                    p7 = _macro_patch_from_raw(raw, nx_, ny_)
                    diff_ = _macro_patch_diff(p7[2], r.get("rgb") or []) if p7 else 255.0
                    sim_, fnx_, fny_ = max(0.0, (1.0 - diff_ / 255.0) * 100.0), nx_, ny_
                found_ = (sim_ < min_sim) if cond_ in ("absent", "change") else (sim_ >= min_sim)
                px_, py_ = max(0, min(W_ - 1, int(round(fnx_ * W_)))), max(0, min(H_ - 1, int(round(fny_ * H_))))
                return self.send_json(200, {"ok": True, "found": bool(found_), "sim": round(sim_, 1), "min_sim": round(min_sim, 1), "nx": round(fnx_, 4), "ny": round(fny_, 4), "px": px_, "py": py_, "w": W_, "h": H_})
            if do == "watch_start":
                rules = [x for x in (_macro_rule(r) for r in (b.get("rules") if isinstance(b.get("rules"), list) else [])[:MACRO_RULES_MAX]) if x]
                if not rules: return self.send_json(400, {"error": "Chưa có điểm canh hình nào."})
                mmap = {}
                for m_ in (b.get("macros") if isinstance(b.get("macros"), list) else [])[:MACRO_SUB_MAX]:
                    if isinstance(m_, dict) and m_.get("id") and m_.get("ev"):
                        mmap[str(m_["id"])] = _macro_compile(m_["ev"])
                wcfg = b.get("cfg") if isinstance(b.get("cfg"), dict) else {}
                job = {"stop": False, "paused": False, "loop": 0, "kind": "img", "name": f"CloudBlueClick ({len(rules)} hình)", "t0": time.time(), "pid": pid, "port": port}
                with _MACRO_LOCK:
                    if pid not in _MACRO_JOBS and len(_MACRO_JOBS) >= MACRO_MAX:
                        return self.send_json(429, {"error": "Máy chủ đang chạy quá nhiều kịch bản tự động — thử lại sau ít phút."})
                    old = _MACRO_JOBS.get(pid)
                    if old: old["stop"] = True
                    _MACRO_JOBS[pid] = job
                threading.Thread(target=_macro_watch_worker, args=(pid, port, job, rules, mmap, wcfg), daemon=True).start()
                return self.send_json(200, {"ok": True, "running": True, "kind": "img", "paused": False, "loop": 0, "name": job["name"]})
            return self.send_json(400, {"error": "Thiếu lệnh macro (start / watch_start / pause / resume / stop)."})

        if act == "rotate" and self.command == "POST":       # XOAY MÀN: ngang / dọc. Game cần màn ngang vẫn tự xoay khi đang để dọc.
            b = self.jbody(); to = str(b.get("to") or "")       # 23/11d: máy bỏ qua khoá xoay (MuMu) → cửa sổ phủ yêu cầu màn ngang (win_rot)
            sh_ = lambda c, t=30: out(shell(port, c, t))
            with WIN_LOCKS_L: lk = WIN_LOCKS.setdefault(port_key(port), threading.Lock())
            if not lk.acquire(timeout=40): return self.send_json(409, {"error": "Đang xếp tab của máy này, đợi vài giây."})
            try:
                st = win_state(sh_)
                if not st["ok"]:
                    if p.get("real_device") and realtools:    # 05/12: đường dự phòng cho máy thật nếu am stack list khác định dạng
                        d = 1 if to == "land" or (to != "port" and bool(b.get("dir"))) else 0
                        sh_(realtools.build_rotate_cmd(d), 20)
                        msg = "Đã xoay màn NGANG." if d else "Đã về màn DỌC."
                        return self.send_json(200, {"ok": True, "to": "land" if d else "port", "turned": True, "msg": msg})
                    return self.send_json(500, {"error": "Chưa xoay được — máy chưa sẵn sàng, thử lại sau giây lát."})
                land = st["geo"]["w"] > st["geo"]["h"]
                d = 1 if to == "land" or (to != "port" and (b.get("dir") or (not to and not land))) else 0
                if p.get("real_device") and realtools:        # 15/12r2: máy thật áp luôn wm user-rotation (Android 11+ Samsung/AOSP) để xoay ăn ngay
                    sh_(realtools.build_rotate_cmd(d), 15)
                st2, turned = win_rot(sh_, d, time.sleep, lambda: rot_install(port))
                land2 = bool(st2) and st2["ok"] and st2["geo"]["w"] > st2["geo"]["h"]
            finally: lk.release()
            msg = ("Đã xoay màn NGANG." if turned else "Máy này chưa xoay ngang được màn chính — app / game cần màn ngang vẫn tự hiện ngang.") if d \
                else ("Đã về màn DỌC." if not land2 else "Đã về màn DỌC — app / game đang mở cần màn ngang nên vẫn hiện ngang.")
            return self.send_json(200, {"ok": True, "to": "land" if d else "port", "turned": bool(turned), "msg": msg})

        if act == "density":                                  # ĐỘ RỘNG NHỎ NHẤT (Smallest width) + 14/12e: sửa phóng to form chữ / WebView
            def screen_now():
                o = out(shell(port, "wm size; wm density; echo CBD=$(settings get global cb_dpi_default 2>/dev/null); echo FS=$(settings get system font_scale 2>/dev/null); dumpsys webviewupdate 2>/dev/null | head -n 40", 15))
                size = {k: (int(a), int(b)) for k, a, b in re.findall(r"(Physical|Override) size:\s*(\d+)x(\d+)", o)}
                den = {k: int(v) for k, v in re.findall(r"(Physical|Override) density:\s*(\d+)", o)}
                w, h = size.get("Override") or size.get("Physical") or (0, 0)
                pd = den.get("Physical") or 0; d = den.get("Override") or pd; short = min(w, h)
                # đổi độ phân giải không khởi động lại (phonectl liveres) đặt wm size + wm density theo cỡ mới → mặc định = mật độ đó,
                # KHÔNG phải mật độ lúc tạo máy (wm density reset lúc đó làm chữ / biểu tượng bé tí)
                cbd = dens_default(o)                             # 03/12f: máy dùng giao diện CloudBlue có mức mặc định riêng (phonectl home_dpi ghi cb_dpi_default)
                dd = max(160, min(640, round(short / 2.25))) if ("Override" in size and short) else pd
                if cbd: dd = cbd
                dd, cbd_stale = density_default_fix(short, pd, "Override" in size, cbd)
                fs = parse_font_scale(o)
                wv = parse_webview_info(o)
                return {"w": w, "h": h, "density": d, "physical": pd, "default": dd, "size_override": "Override" in size or bool(cbd),
                        "override": d != dd or abs(fs - 1.0) > 0.01, "sw": round(short * 160 / d) if d and short else 0,
                        "sw_default": round(short * 160 / dd) if dd and short else 0, "font_scale": fs, "cbd_stale": cbd_stale,
                        "webview_pkg": wv["pkg"], "webview_ver": wv["ver"], "webview_major": wv["major"],
                        "webview_old": wv["old"], "webview_best": wv["best"]}
            c = screen_now()
            if not c["density"] or not min(c["w"], c["h"]): return self.send_json(500, {"error": "Chưa đọc được màn hình máy — thử lại sau giây lát."})
            if self.command == "GET": return self.send_json(200, c)
            b = self.jbody()
            if b.get("reset") or b.get("fix_form"):
                cmds = [f"wm density {c['default']}" if c["size_override"] else "wm density reset", "settings put system font_scale 1.0"]
                if c.get("cbd_stale") or (c["size_override"] and b.get("fix_form")):
                    cmds.append(f"settings put global cb_dpi_default {c['default']}")
                if c.get("webview_best"):
                    cmds.append(f"cmd webviewupdate set-webview-implementation {c['webview_best']}")
                if b.get("open_store") and c.get("webview_old") and not c.get("webview_best"):
                    cmds.append("am start -a android.intent.action.VIEW -d 'market://details?id=com.google.android.webview' >/dev/null 2>&1")
                shell(port, "; ".join(cmds), 20)
            else:
                try: sw = int(b.get("sw"))
                except (TypeError, ValueError): return self.send_json(400, {"error": "Độ rộng nhỏ nhất không hợp lệ."})
                if not 240 <= sw <= 1600: return self.send_json(400, {"error": "Độ rộng nhỏ nhất phải từ 240 đến 1600 dp."})
                cmds = [f"wm density {max(72, min(640, round(min(c['w'], c['h']) * 160 / sw)))}"]
                if b.get("font_scale") is not None:
                    try:
                        fsv = float(b.get("font_scale"))
                        if 0.75 <= fsv <= 1.5:
                            cmds.append(f"settings put system font_scale {fsv:.2f}")
                    except (TypeError, ValueError):
                        pass
                shell(port, "; ".join(cmds), 15)
            n = screen_now()
            if b.get("fix_form"):
                extra_wv = (f" Đã chuyển WebView sang {c['webview_best']}." if c.get("webview_best")
                            else (" WebView máy ảo đang cũ (" + n["webview_ver"] + ") — hãy cập nhật Android System WebView trên CH Play nếu game vẫn phóng to form." if n.get("webview_old") else ""))
                msg = f"Đã sửa cỡ chữ & giao diện game: {n['sw']} dp · cỡ chữ 100%.{extra_wv}"
            elif b.get("reset"):
                msg = f"Đã trả về mặc định: {n['sw']} dp (cỡ chữ 100%)."
            else:
                msg = f"Đã đặt độ rộng nhỏ nhất {n['sw']} dp. App đang mở sẽ tự vẽ lại giao diện (game có thể tải lại)."
            return self.send_json(200, dict(n, ok=True, msg=msg))

        if act == "shot":          # ảnh màn hình; ?w=270 → ẢNH NHỎ (JPEG) cho "màn hình trực tiếp" / "xem tất cả máy"
            try: w = max(0, min(720, int(q.get("w") or 0)))
            except ValueError: w = 0
            key = (port_key(port), w); c = SHOTS.get(key)
            if q.get("fresh") == "1": c = None                     # nút "Chụp màn" của app: luôn chụp MỚI (không trả ảnh cũ trong bộ nhớ đệm)
            ttl = 1.0 if w > 300 else 5.0                          # ảnh nhỏ: 5 giây/ảnh là đủ cho danh sách
            if LIVE.get(port_key(port)): ttl = 30.0                     # máy đang được điều khiển → hầu như không chụp (giữ luồng hình mượt)
            busy = c is not None and not SHOT_SEM.acquire(blocking=False)   # đang có 2 ảnh khác chụp → trả ảnh cũ ngay
            if busy or (c and time.time() - c[0] < ttl):
                if not busy: SHOT_SEM.release()
                data, ctype = c[1], c[2]
            else:
              got = True if c is not None else SHOT_SEM.acquire(timeout=25)
              try:
                  data, ctype = None, "image/png"
                  if w:
                      try:                                            # NHANH: ảnh thô (không nén PNG trong máy ảo) → thu nhỏ + JPEG trên Windows
                          import io
                          from PIL import Image
                          r = adb(port, ["exec-out", "screencap"], 20)
                          raw = r.stdout or b""
                          if not r.returncode and len(raw) > 16:
                              W, H = int.from_bytes(raw[0:4], "little"), int.from_bytes(raw[4:8], "little")
                              n = W * H * 4
                              if 0 < W <= 4096 and 0 < H <= 4096 and len(raw) >= n + 12:
                                  im = Image.frombuffer("RGBA", (W, H), raw[len(raw) - n:], "raw", "RGBA", 0, 1).convert("RGB")
                                  im = im.resize((w, max(1, round(H * w / W))), Image.BILINEAR)
                                  b = io.BytesIO(); im.save(b, "JPEG", quality=65); data, ctype = b.getvalue(), "image/jpeg"
                      except Exception: data = None
                  if data is None:
                      r = adb(port, ["exec-out", "screencap", "-p"], 30)
                      if r.returncode or not r.stdout.startswith(b"\x89PNG"): return self.send_json(500, {"error": "Không chụp được màn hình."})
                      data, ctype = r.stdout, "image/png"
                      if w:
                          try:
                              import io
                              from PIL import Image
                              im = Image.open(io.BytesIO(data)).convert("RGB")
                              im = im.resize((w, max(1, round(im.height * w / im.width))))
                              b = io.BytesIO(); im.save(b, "JPEG", quality=62); data, ctype = b.getvalue(), "image/jpeg"
                          except Exception: pass
                  SHOTS[key] = (time.time(), data, ctype)
                  if len(SHOTS) > 200: SHOTS.clear()
              finally:
                if got: SHOT_SEM.release()
            self.send_response(200)
            self.cors()
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            return self.wfile.write(data)

        if act == "gsf":          # mã thiết bị Google (GSF ID) → khách đăng ký ở google.com/android/uncertified để đăng nhập Google được
            if p.get("real_device"):
                gsf_id = _real_read_gsf(lambda c, t=20: out(shell(port, c, t)))
            else:
                r = shell(port, "content query --uri content://com.google.android.gsf.gservices --where \"name='android_id'\"", 20)
                m = re.search(r"value=(\d{6,25})", out(r))
                gsf_id = m.group(1) if m else ""
            if not gsf_id: return self.send_json(409, {"error": "Chưa lấy được mã — mở Cửa hàng Play 1 lần, đợi 1 phút rồi thử lại."})
            return self.send_json(200, {"gsf": gsf_id})

        if act == "gsfclean":     # #245: CHỈ admin, CHỈ máy thật đang rảnh — làm mới CH Play mà KHÔNG pm clear GMS/GSF
            if not me["admin"]:
                return self.send_json(403, {"error": "Chỉ admin."})
            if not p.get("real_device"):
                return self.send_json(400, {"error": "Chỉ áp dụng cho điện thoại thật (máy thật)."})
            st_g, payload_g = real_gsf_clean_one(str(port))
            return self.send_json(st_g, payload_g)

        if act == "cdiag" and self.command == "GET":      # 10/12k · CHỈ ADMIN, chỉ đọc: vì sao Chromium trắng trang (app bị tắt, tiến trình, nhật ký)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            pk_ = "com.android.chromium" if q.get("pkg") != "chrome" else "com.android.chrome"
            r = shell(port, "echo ---DIS; pm list packages -d 2>/dev/null | head -n 60; echo ---LITE; cat /data/local/tmp/.cb_lite2 2>/dev/null; "
                            "echo ---PS; ps -A -o USER,PID,RSS,NAME 2>/dev/null | grep -iE 'chrom|zygote|webview|sandbox|privileged'; "
                            "echo ---MEM; grep -E 'MemTotal|MemAvailable|SwapFree' /proc/meminfo; "
                            f"echo ---PROC; dumpsys activity processes {pk_} 2>/dev/null | grep -E 'ProcessRecord|isolated|bad|crash' | head -n 30; "
                            "echo ---KEEP; tail -n 40 /data/local/tmp/cbkeep.log 2>/dev/null; cat /data/local/tmp/.cbkeep.pid 2>/dev/null; "
                            "echo ---LOG; logcat -d -t 20000 2>/dev/null | grep -vE 'nemuinit|RecentTaskMonitor|Watchdog|gpu fence|AccService|TranslateGame' "
                            "| grep -iE 'chromium|cr_|ChildProcess|Sandboxed|isolat|AppZygote|zygote|ActivityManager.*(chrom|denied|Unable|Start proc|Killing|died)|seccomp|SELinux|avc:' "
                            "| tail -n 140", 120)
            o_ = out(r); i_ = o_.find("---LOG")
            return self.send_json(200, {"ok": True, "out": (o_[:i_][:9000] + o_[i_:][-16000:]) if i_ >= 0 else o_[-24000:]})
        if act == "clog" and self.command == "GET":       # 10/12k · CHỈ ADMIN, chỉ đọc: lọc nhật ký máy theo mẫu (dò lỗi trình duyệt / tiến trình)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            pat = str(q.get("p") or "").strip(); n_ = int(_num(q.get("n") or 200, 20, 600, 200))
            if not re.fullmatch(r"[\w.:|()/ -]{2,160}", pat): return self.send_json(400, {"error": "Mẫu không hợp lệ."})
            r = shell(port, f"logcat -d -t 60000 2>/dev/null | grep -iE '{pat}' | grep -vE 'nemuinit|RecentTaskMonitor|avc: ' | tail -n {n_}; "
                            "echo ---PS; ps -A -o USER,PID,PPID,RSS,S,NAME 2>/dev/null | grep -iE 'zygote|chrom|sandbox|privileged|webview'", 90)
            return self.send_json(200, {"ok": True, "out": out(r)[-30000:]})
        if act == "dlspeed" and self.command == "GET":    # 10/12q · CHỈ ADMIN: đo tốc độ tải của máy chủ (1 kết nối vs nhiều kết nối)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            u_ = str(q.get("u") or "").strip()
            if u_ and (not re.match(r"^https://[^\s/]+/\S*$", u_) or not public_host(urllib.parse.urlparse(u_).hostname or "")):
                return self.send_json(400, {"error": "Link không hợp lệ."})
            return self.send_json(200, {"ok": True, "bench": dl_bench(int(_num(q.get("mb") or 200, 10, 1000, 200)), int(_num(q.get("c") or 8, 2, 16, 8)), u_)})
        if act == "cdrop" and self.command == "GET":      # 10/12n · CHỈ ADMIN, chỉ đọc: vì sao Android tự sập / khởi động lại (dropbox + bộ đệm crash)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            tg = str(q.get("t") or "")
            if tg not in ("system_server_crash", "system_server_native_crash", "SYSTEM_RESTART", "system_server_watchdog", "system_app_crash",
                          "system_app_native_crash", "data_app_crash", "data_app_native_crash", "SYSTEM_TOMBSTONE", "system_server_wtf", "list", "gk"):
                return self.send_json(400, {"error": "Nhãn không hợp lệ."})
            c_ = ("getprop | grep -i -e gatekeeper -e keystore -e init.svc.vendor -e ro.hardware; echo ---SVC; service list 2>/dev/null | grep -i -e gate -e keystore; "
                  "echo ---BIN; ls -la /system/bin/gatekeeperd /vendor/bin/hw/*gatekeeper* /system/etc/init/gatekeeperd.rc /vendor/etc/init/*gatekeeper* 2>&1; "
                  "cat /system/etc/init/gatekeeperd.rc 2>/dev/null; ps -A -o USER,PID,NAME | grep -i -e gate -e keystore" if tg == "gk" else
                  "dumpsys dropbox 2>/dev/null | tail -n 60" if tg == "list" else
                  f"dumpsys dropbox --print {tg} 2>/dev/null | tail -c 14000")
            r = shell(port, c_ + "; echo ---CRASH; logcat -b crash -d 2>/dev/null | tail -n 80; echo ---UP; cat /proc/uptime", 60)
            return self.send_json(200, {"ok": True, "out": out(r)[-24000:]})
        if act == "mumukill" and self.command == "POST":  # 10/12v · CHỈ ADMIN: máy MuMu kẹt « đang bật » (nút nguồn không ăn, MuMu treo theo) → tắt đúng tiến trình máy ảo
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            if not cont or not re.fullmatch(r"cp_[0-9a-f]{6,16}", str(cont)): return self.send_json(400, {"error": "Chỉ máy MuMu cp_…"})
            r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "mumulock", "--killvm", cont], capture_output=True, timeout=120)
            return self.send_json(200, {"ok": True, "out": out(r)[-3000:]})
        if act == "gkrun" and self.command == "POST":     # 10/12o2 · CHỈ ADMIN: chạy phonectl gkfix --show cho ĐÚNG máy này (dấu khoá hồ sơ clone)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "gkfix", cont, "--show"], capture_output=True, timeout=120)
            return self.send_json(200, {"ok": r.returncode == 0, "out": out(r)[-3000:]})
        if act == "pkgon" and self.command == "POST":     # 10/12k · CHỈ ADMIN: bật lại 1 app hệ thống đã bị tắt (dò app nào làm Chromium trắng)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            pk = str(self.jbody().get("pkg") or "").strip()
            if not re.fullmatch(r"[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+", pk) or len(pk) > 120: return self.send_json(400, {"error": "Tên gói không hợp lệ."})
            r = shell(port, f"pm enable --user 0 {pk} 2>&1", 30)
            return self.send_json(200, {"ok": True, "out": out(r)[-300:]})
        if act == "liteundo" and self.command == "POST":  # 10/12k · CHỈ ADMIN: bật lại mọi app MÁY NHẸ 2 đã tắt trên ĐÚNG máy này (phonectl lite --undo)
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "lite", cont, "--undo"], capture_output=True, timeout=180)
            return self.send_json(200, {"ok": r.returncode == 0, "out": out(r)[-1500:]})
        if act == "mumuhp":                               # 10/12l · CHỈ ADMIN: bản VÁ NÓNG MuMu (libhp12, tải về 09/12) làm sập app-zygote của Chrome/Chromium
            # trên máy Android 12 → trình duyệt trắng trang (Firefox vẫn chạy). Máy chưa nhận bản vá (tải hỏng) thì Chrome chạy bình thường.
            if not me["admin"]: return self.send_json(403, {"error": "Chỉ admin."})
            D_, S_, B_ = "/data/system/etc/mumu-configs", "/system/etc/mumu-configs", "/data/local/tmp/cbhp"
            if self.command == "GET":
                r = shell(port, "echo REL=$(getprop ro.build.version.release); getprop | grep hot_update; echo ---M; cat /proc/mounts | grep mumu; "
                                f"echo ---D; ls -la {D_} | head -n 60; ls -la {D_}/shared_libs {D_}/shared_libs/.bak {D_}/.bak; echo ---S; ls -la {S_}/shared_libs; "
                                f"echo ---MD5; md5sum {D_}/shared_libs/libhp12* {S_}/shared_libs/libhp12* {D_}/shared_libs/*.cbbad 2>&1; echo ---B; ls -la {B_} 2>&1", 60)
                return self.send_json(200, {"ok": True, "out": out(r)[-20000:]})
            do_ = str(self.jbody().get("do") or "")
            BK = (f"mkdir -p {B_}; [ -s {B_}/mc.tgz ] || tar czf {B_}/mc.tgz -C /data/system/etc mumu-configs 2>&1; "
                  f"[ -s {B_}/tag ] || echo \"$(getprop persist.sys.hot_update_working_tag) $(getprop persist.sys.hot_update_data_tag)\" > {B_}/tag; ")
            BLOCK = (f"rm -f {D_}/file-update.config.tmp; mkdir -p {D_}/file-update.config.tmp; touch {D_}/file-update.config.tmp/cb; "
                     f"chmod 000 {D_}/file-update.config.tmp; ")      # có 1 file bên trong + 000 → tiến trình MuMu (system) không xoá được
            if do_ == "block":        # chặn MuMu tải thêm bản vá nóng (thư mục chiếm chỗ file tạm tải về → tải hỏng, như máy chủ chưa nhận bản vá)
                cmd = BK + BLOCK
            elif do_ in ("hpoff", "tag", "fix"):
                # hpoff: cất libhp12 bản vá (.cbbad) → lấy bản gốc trong /system nếu khác (cần quyền: adb thường KHÔNG đổi được file mumu_configs →
                #        thử su nếu máy bật root). tag: trả nhãn bản vá về nhãn theo máy (ro.build.hot_update_system_tag; adb thường làm được) →
                #        MuMu coi như chưa nhận bản vá. fix = cả hai. Đều chặn tải lại + sao lưu trước. Cần khởi động lại máy để zygote nạp lại.
                X_ = "".join(
                    f"if [ -f {D_}/shared_libs/{L} ] && [ ! -f {D_}/shared_libs/{L}.cbbad ]; then "
                    f"a=$(md5sum {D_}/shared_libs/{L} | cut -d\" \" -f1); b=$(md5sum {S_}/shared_libs/{L} 2>/dev/null | cut -d\" \" -f1); "
                    f"mv {D_}/shared_libs/{L} {D_}/shared_libs/{L}.cbbad && if [ -n \"$b\" ] && [ \"$a\" != \"$b\" ]; then "
                    f"cp {S_}/shared_libs/{L} {D_}/shared_libs/{L}; chmod 755 {D_}/shared_libs/{L}; echo {L}=goc; else echo {L}=bo; fi; fi; "
                    for L in ("libhp12_x86_64.so", "libhp12_x86.so"))
                HP = f"if su -c true >/dev/null 2>&1; then su -c '{X_}'; else {X_} fi 2>&1 | grep -v denied; "
                TAG = ("t=$(getprop ro.build.hot_update_system_tag); [ -n \"$t\" ] && setprop persist.sys.hot_update_working_tag $t "
                       "&& setprop persist.sys.hot_update_data_tag $t; ")
                cmd = BK + (HP if do_ != "tag" else "") + (TAG if do_ != "hpoff" else "") + BLOCK
            elif do_ == "clean":      # 10/12l2 · ĐÚNG như máy chạy tốt: KHÔNG có thư mục bản vá (/data/…/mumu-configs) + nhãn = bản theo máy.
                # Cất nguyên thư mục bản vá → mumu-configs.cbold (cùng thư mục cha 777 → adb thường đổi tên được), tạo lại thư mục rỗng
                # của shell (755: MuMu chạy bằng system không ghi vào được → không tải lại) + ô chặn file tạm. Khởi động lại máy để có tác dụng.
                cmd = (f"mkdir -p {B_}; [ -s {B_}/tag ] || echo \"$(getprop persist.sys.hot_update_working_tag) $(getprop persist.sys.hot_update_data_tag)\" > {B_}/tag; "
                       f"if [ -d {D_} ] && [ ! -e {D_}.cbold ]; then mv {D_} {D_}.cbold && echo da-cat; fi; mkdir -p {D_}; chmod 755 {D_}; "
                       "t=$(getprop ro.build.hot_update_system_tag); [ -n \"$t\" ] && setprop persist.sys.hot_update_working_tag $t "
                       "&& setprop persist.sys.hot_update_data_tag $t; " + BLOCK + f"ls -la {D_} {D_}.cbold 2>&1 | head -n 30; ")
            elif do_ == "unclean":    # hoàn tác clean: trả thư mục bản vá cũ + nhãn cũ
                cmd = (f"if [ -d {D_}.cbold ]; then chmod 700 {D_}/file-update.config.tmp 2>/dev/null; rm -rf {D_} && mv {D_}.cbold {D_} && echo da-tra; fi; "
                       f"if [ -s {B_}/tag ]; then set -- $(cat {B_}/tag); [ -n \"$1\" ] && setprop persist.sys.hot_update_working_tag $1; "
                       f"[ -n \"$2\" ] && setprop persist.sys.hot_update_data_tag $2; fi; ")
            elif do_ == "undo":       # hoàn tác: trả libhp12 + nhãn như cũ, bỏ chặn tải
                U_ = "".join(f"[ -f {D_}/shared_libs/{L}.cbbad ] && mv -f {D_}/shared_libs/{L}.cbbad {D_}/shared_libs/{L}; "
                             for L in ("libhp12_x86_64.so", "libhp12_x86.so"))
                cmd = (f"if su -c true >/dev/null 2>&1; then su -c '{U_}'; else {U_} fi 2>&1 | grep -v denied; " +
                       f"chmod 700 {D_}/file-update.config.tmp 2>/dev/null; rm -rf {D_}/file-update.config.tmp; "
                       f"if [ -s {B_}/tag ]; then set -- $(cat {B_}/tag); [ -n \"$1\" ] && setprop persist.sys.hot_update_working_tag $1; "
                       f"[ -n \"$2\" ] && setprop persist.sys.hot_update_data_tag $2; fi; ")
            else:
                return self.send_json(400, {"error": "do = clean | unclean | block | hpoff | tag | fix | undo"})
            r = shell(port, cmd + "echo ---; getprop | grep hot_update; ls -la " + D_ + "/shared_libs | grep hp12", 90)
            return self.send_json(200, {"ok": True, "out": out(r)[-4000:]})
        if act == "gfix" and self.command == "POST":      # sau khi đăng ký mã: làm mới CH Play để nhận chứng nhận mới (#245/#247: máy thật KHÔNG cài PIF, KHÔNG xoá GMS/GSF)
            if p.get("real_device"):
                return self.send_json(200, real_gfix_one(lambda c, t=40: out(shell(port, c, t))))
            r = shell(port, "pm clear com.android.vending; pm clear com.google.android.gms", 60)
            return self.send_json(200, {"ok": True, "out": out(r)[-200:]})

        if act == "pif":                                  # 14/12k · 🛡 Ẩn root & Play Integrity cho máy thật (sửa game báo rooted / device could not be verified)
            if not (p.get("real_device") and realtools):
                return self.send_json(400, {"error": "Chỉ áp dụng cho điện thoại thật (máy thật)."})
            sh_r = lambda c, t=30: out(shell(port, c, t))
            if self.command == "GET":
                return self.send_json(200, realtools.real_integrity_status(sh_r))
            if self.command != "POST":
                return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
            b = self.jbody()
            push_r = lambda src, dst, t=90: adb(port, ["push", src, dst], t)
            res_pi = realtools.real_integrity_apply(
                sh_r, push_fn=push_r, home=HOME,
                install_pif=bool(b.get("install_pif", True)),
                clear_gms=bool(b.get("clear_gms", True)),
                force_pif=bool(b.get("force_pif", False)),
                hide_magisk_app=bool(b.get("hide_magisk_app", True)),
            )
            if res_pi.get("ok") and res_pi.get("needs_reboot") and b.get("reboot"):
                try:
                    rb_args = ["reboot", "recovery"] if res_pi.get("recovery_reboot") else ["reboot"]
                    adb(port, rb_args, 20)
                    res_pi["rebooted"] = True
                except Exception:
                    pass
            return self.send_json(200 if res_pi.get("ok") else 409, res_pi)

        if act == "store" and self.command == "GET":          # KHO ỨNG DỤNG: app có sẵn trên server (admin bỏ vào ~/apk-cai-san) + trạng thái đã cài
            d = pre_dir()
            try: fs = sorted(f for f in os.listdir(d) if f.lower().endswith(APK_EXT))
            except OSError: fs = []
            inst = set(l.split(":", 1)[1].strip() for l in out(shell(port, "pm list packages", 30)).splitlines() if l.startswith("package:"))
            try: sdk = int(out(shell(port, "getprop ro.build.version.sdk", 15)).strip() or 0)
            except ValueError: sdk = 0
            fs = [f for f in fs if for_sdk(f, os.path.join(d, f), sdk)]   # ẩn app không chạy được trên bản Android của máy này
            en = (self.headers.get("Accept-Language") or "").lower().startswith("en")
            games = getattr(realtools, "KHO_GAMES", None) if (p.get("real_device") and realtools) else None
            apps = []
            for a in KHO_APPS:
                m = kho_meta(a["id"])
                it = {"id": a["id"], "name": a["name"], "icon": a["icon"], "pkg": a["pkg"], "desc": a["desc_en"] if en else a["desc"],
                      "installed": a["pkg"] in inst, "ver": m.get("ver") or "", "size": m.get("size") or 0, "home": a["home"]}
                if games: it["grp"] = "tool"
                apps.append(it)
            res = {"apps": apps, "files": [{"name": f, "size": os.path.getsize(os.path.join(d, f))} for f in fs], "installed": sorted(inst)}
            if games:                                         # 31/12r1 · #142: Kho app máy thật có thêm nhóm Game mở CH Play
                _rbm = globals().get("real_block")
                _rbc = real_block_cfg() if _rbm is not None else None
                _chk_blk = bool(_rbm is not None and _rbm.applies_to_device(_rbc, str(port)))
                for g in games:
                    if _chk_blk and _rbm.check_package(g.get("pkg") or "", _rbc)[0]:
                        continue
                    apps.append({"id": g["id"], "name": g["name"], "icon": g["icon"], "pkg": g["pkg"], "desc": g["desc_en"] if en else g["desc"],
                                 "installed": g["pkg"] in inst, "ver": "", "size": 0, "home": "https://play.google.com/store/apps/details?id=" + g["pkg"], "grp": "game"})
                res["groups"] = realtools.KHO_GROUPS_EN if en else realtools.KHO_GROUPS
            return self.send_json(200, res)
        sbody = self.jbody() if act == "store" and self.command == "POST" else {}          # đọc thân yêu cầu 1 lần (đọc lần 2 sẽ rỗng)
        if act == "store" and self.command == "POST" and isinstance(sbody.get("id"), str):   # 🛍 KHO APP: tải chính chủ (lần đầu) + cài
            app = next((a for a in KHO_APPS if a["id"] == sbody.get("id")), None)
            if not app and p.get("real_device") and realtools:
                app = next((g for g in (getattr(realtools, "KHO_GAMES", None) or ()) if g["id"] == sbody.get("id")), None)
            if not app: return self.send_json(404, {"error": "Không có app này trong kho."})
            _rbm = globals().get("real_block")
            if p.get("real_device") and _rbm is not None:
                _rbc = real_block_cfg()
                if _rbm.applies_to_device(_rbc, str(port)):
                    blk, cat, bmsg = _rbm.check_package(app.get("pkg") or "", _rbc)
                    if blk:
                        return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
            if app.get("src") == "play":                      # 31/12r1 · #142: game máy thật → mở đúng trang CH Play + đọc CH Play trả lời
                en = (self.headers.get("Accept-Language") or "").lower().startswith("en")
                jid = new_job(me["uid"], "Mở " + app["name"])
                def work_play(j):
                    JOBS[j]["msg"] = "Đang mở CH Play…"
                    _play_open(port, app["pkg"])
                    s = _play_read(port)
                    try: model = out(shell(port, "getprop ro.product.model", 15)).strip()
                    except Exception: model = ""
                    ok, msg = realtools.play_msg(app, s, model, en)
                    if ok: return msg
                    raise RuntimeError(msg)
                run_job(jid, work_play)
                return self.send_json(200, {"job": jid})
            jid = new_job(me["uid"], "Cài " + app["name"])
            def work(j):
                def say(m): JOBS[j]["msg"] = m
                say(f"Đang chuẩn bị {app['name']}…")
                fp = kho_fetch(app, _kho_abis(port), say)
                say(f"Đang cài {app['name']} vào máy…")
                if isinstance(port, RealSerial) and realtools:   # 05/12: máy thật cài thẳng bằng adb install (không docker cp)
                    o = realtools.install_pkg_direct(lambda args, timeout=900: out(adb(port, args, timeout=timeout)), fp, os.path.basename(fp), UP_DIR, timeout=900)
                else:
                    files, dst = stage_pkg(fp, os.path.basename(fp))
                    try: o = out(adb(port, ["install", "-r", "-g", files[0]], timeout=900))
                    finally: subprocess.run(["docker", "exec", WSNAME, "rm", "-rf", dst], capture_output=True, timeout=60)
                if "Success" not in o: raise RuntimeError(install_err(o))
                _real_block_post_install_scan(port)
                return f"✅ Đã cài {app['name']} — mở trên màn hình chính của máy."
            run_job(jid, work)
            return self.send_json(200, {"job": jid})
        if act == "store" and self.command == "POST":          # cài 1 app trong kho vào máy này (file admin bỏ vào ~/apk-cai-san)
            n = safe_name(str(sbody.get("name") or "")); fp = os.path.join(pre_dir(), n)
            if not n.lower().endswith(APK_EXT) or not os.path.isfile(fp): return self.send_json(404, {"error": "Không có app này trong kho."})
            _rbm = globals().get("real_block")
            if p.get("real_device") and _rbm is not None:
                _rbc = real_block_cfg()
                if _rbm.applies_to_device(_rbc, str(port)):
                    blk, cat, bmsg, _ = _rbm.inspect_apk_file(fp, n, _rbc)
                    if blk:
                        return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
            jid = new_job(me["uid"], "Cài " + n)
            def work(j):
                JOBS[j]["msg"] = "Đang cài " + n + "…"
                if isinstance(port, RealSerial) and realtools:   # 05/12: máy thật cài thẳng bằng adb install / install-multiple (không docker)
                    o = realtools.install_pkg_direct(lambda args, timeout=900: out(adb(port, args, timeout=timeout)), fp, n, UP_DIR, timeout=900)
                else:
                    files, dst = stage_pkg(fp, n)
                    try:
                        args = (["install", "-r", "-g", files[0]] if len(files) == 1 else ["install-multiple", "-r", "-g"] + files)
                        o = out(adb(port, args, timeout=900))
                    finally:
                        subprocess.run(["docker", "exec", WSNAME, "rm", "-rf", dst], capture_output=True, timeout=60)
                if "Success" not in o: raise RuntimeError(install_err(o))
                _real_block_post_install_scan(port)
                return "✅ Đã cài " + n
            run_job(jid, work)
            return self.send_json(200, {"job": jid})
        if act == "play" and self.command == "POST":           # mở trang app trên Google Play trong máy (Chrome, Firefox…)
            pkg = str(self.jbody().get("pkg") or "")
            if not re.match(r"^[A-Za-z][\w]*(\.[A-Za-z_][\w]*)+$", pkg): return self.send_json(400, {"error": "Tên app không hợp lệ."})
            _rbm = globals().get("real_block")
            if p.get("real_device") and _rbm is not None:
                _rbc = real_block_cfg()
                if _rbm.applies_to_device(_rbc, str(port)):
                    blk, cat, bmsg = _rbm.check_package(pkg, _rbc)
                    if blk:
                        return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
            r = _play_open(port, pkg)
            return self.send_json(200, {"ok": True})

        if act == "gps" and self.command == "POST":           # ĐỔI VỊ TRÍ GPS (vị trí giả) — Android 12+ (lệnh "cmd location providers" của Android)
            b = self.jbody()
            if b.get("off"):
                shell(port, "for P in gps network fused; do cmd location providers remove-test-provider $P >/dev/null 2>&1; done; true", 30)
                return self.send_json(200, {"ok": True, "msg": "Đã tắt vị trí giả."})
            try: lat, lng = float(b.get("lat")), float(b.get("lng"))
            except (TypeError, ValueError): return self.send_json(400, {"error": "Toạ độ không hợp lệ."})
            if not (-90 <= lat <= 90 and -180 <= lng <= 180): return self.send_json(400, {"error": "Toạ độ không hợp lệ."})
            try: sdk = int(out(shell(port, "getprop ro.build.version.sdk", 15)).strip() or 0)
            except ValueError: sdk = 0
            if sdk < 31: return self.send_json(400, {"error": "Đổi vị trí GPS cần máy Android 12 trở lên."})
            loc = f"{lat:.6f},{lng:.6f}"
            o = out(shell(port, "cmd appops set com.android.shell android:mock_location allow >/dev/null 2>&1; "
                                "appops set com.android.shell android:mock_location allow >/dev/null 2>&1; "
                                "cmd location set-location-enabled true >/dev/null 2>&1; "
                                "for P in gps network fused; do cmd location providers add-test-provider $P >/dev/null 2>&1; "
                                "cmd location providers set-test-provider-enabled $P true >/dev/null 2>&1; "
                                f"cmd location providers set-test-provider-location $P --location {loc} --accuracy 3 2>&1; done; echo DONE", 40))
            if "DONE" not in o or "Exception" in o:              # 10/12f: khách chỉ thấy 1 dòng lý do, nhật ký giữ đủ
                log("gps lỗi", port, o[-1500:].replace("\n", " | "))
                return self.send_json(500, {"error": "Chưa đặt được vị trí: " + am_short(o)})
            return self.send_json(200, {"ok": True, "msg": f"Đã đặt vị trí {loc}. Mở lại app cần vị trí để nhận vị trí mới."})

        if act == "clone":                                     # CLONE TAB: chạy thêm bản thứ 2, 3… của app (VD Roblox chính thức), mỗi bản trong 1 "hồ sơ Công việc"
            LU = "pm list users | sed -n 's/.*UserInfo{\\([0-9]*\\):\\(CloneTab[0-9]*\\):.*/\\2 \\1/p'"
            if self.command == "GET":                  # 10/12h · pm list users / packages rỗng thoáng qua → đọc lại (clone_counts), không còn báo "chưa clone"
                code, j = clone_counts(port)
                if code != 200: return self.send_json(code, j)
                if is_memu(port) and j["counts"]: threading.Thread(target=clone_icons, args=(port,), daemon=True).start()   # máy cũ đã clone → thêm biểu tượng
                if j["profile"] and isinstance(port, RealSerial): threading.Thread(target=real_clone_wake, args=(port, 0, True), daemon=True).start()   # 02/01r2 · #167
                ram = float(p.get("ram") or 0) if not p.get("real_device") else 0
                res = dict(j, max=clone_cap(port), ram=ram, safe=clone_safe(ram) if ram > 0 else None)
                if real_clone_cap(port) > 0: res["rmall"] = True
                return self.send_json(200, res)
            b = self.jbody()
            if b.get("remove_all"):                    # 02/01r2 · #167: khách bấm « Xoá hết bản clone »
                if real_clone_cap(port):
                    r = real_clone_do(port, "dropall", wait=20)
                    if r is None: return self.send_json(409, {"error": REAL_CLONE_BUSY})
                    if r["end"]: return self.send_json(200, {"ok": True, "msg": "Đã xoá hết bản clone."})
                    return self.send_json(500, {"error": "Chưa xoá được bản clone — đợi một phút rồi bấm lại."})
                return self.send_json(400, {"error": "Máy này chưa hỗ trợ xoá hết bản clone."})
            pkg = str(b.get("pkg") or "")
            if not PKG.match(pkg): return self.send_json(400, {"error": "Tên ứng dụng không hợp lệ."})
            if b.get("remove"):
                if real_clone_cap(port):                       # 29/12r1 · #129: gỡ app + bỏ luôn hồ sơ trống cho nhẹ máy
                    r = real_clone_do(port, "drop", 1, pkg, wait=20)
                    if r is None: return self.send_json(409, {"error": REAL_CLONE_BUSY})
                    if r["end"]: return self.send_json(200, {"ok": True, "msg": "Đã bỏ các bản clone."})
                for l in out(shell(port, LU, 20)).splitlines():
                    if len(l.split()) == 2: shell(port, f"pm uninstall --user {l.split()[1]} {shlex.quote(pkg)}", 60)
                if is_memu(port): clone_icons(port)
                return self.send_json(200, {"ok": True, "msg": "Đã bỏ các bản clone."})
            if b.get("open"):                  # MỞ bản clone số i (màn hình chính của máy có thể không có tab Công việc)
                try: i = max(1, int(b.get("open")))
                except (TypeError, ValueError): i = 1
                real_clone_wake(port, wait=60)                 # 29/12r1 · #129: hồ sơ chưa chạy → chữa trước (mã hồ sơ có thể đổi) rồi mới mở
                q = shlex.quote(pkg); us = []
                for l in out(shell(port, LU, 20)).splitlines():
                    if len(l.split()) != 2: continue
                    nm, u = l.split()
                    if f"package:{pkg}" in out(shell(port, f"pm list packages --user {u} {q}", 20)).split():
                        us.append((int(re.sub(r"\D", "", nm) or 1), u))
                us.sort()
                if len(us) < i: return self.send_json(404, {"error": "Chưa có bản clone này — bấm Clone trước."})
                u = us[i - 1][1]
                # 10/12f · chờ hồ sơ chạy hẳn (-w; Android 9 không có -w → lệnh thường), rồi mới hỏi màn mở đầu của app trong hồ sơ
                if not p.get("real_device") and not isinstance(port, RealSerial): clone_gk(cont)    # 10/12o: MuMu A12 mở hồ sơ là sập nếu thiếu dấu khoá
                C = out(shell(port, f"am start-user -w {u} >/dev/null 2>&1 || am start-user {u} >/dev/null 2>&1; "
                                    f"cmd package resolve-activity --brief --user {u} {q} | tail -n 1", 40)).strip().splitlines()
                C = C[-1].strip() if C else ""
                if "/" not in C or not re.fullmatch(r"[\w.$/]+", C):
                    log("clone open lỗi", pkg, u, "không thấy màn mở đầu:", C[-300:])
                    return self.send_json(404, {"error": f"Chưa mở được bản clone: (bản {i}) app trong bản clone chưa sẵn sàng — bấm Clone lại."})
                qc = shlex.quote(C)
                # 10/12j · máy ảo (không MEmu, không máy thật) ít RAM: bản chính đang chạy + RAM trống < 1500 MB → mở thêm bản clone là
                #   Android tự giết app + bộ phát hình (mất hình). Hỏi khách tắt bản chính (409 need_close); khách đồng ý → close_main.
                low = False
                if not is_memu(port) and not p.get("real_device") and not isinstance(port, RealSerial):
                    rx = pkg.replace(".", "[.]")
                    mo = out(shell(port, "cat /proc/meminfo 2>/dev/null | grep -E '^(MemTotal|MemAvailable|MemFree|Cached):'; "
                                         f"echo RUN=$(ps -A -o USER,NAME 2>/dev/null | grep -cE '^u0_[^ ]+ +{rx}$')", 20))
                    mr = re.search(r"RUN=(\d+)", mo); main_on = bool(mr and int(mr.group(1)) > 0)
                    need, avail, tgb = clone_mem_plan(mo, main_on)
                    low = 0 < tgb < CLONE_LOW_GB
                    if need and not b.get("close_main"):
                        ram = float(p.get("ram") or 0) or round(tgb)
                        log("clone open: thiếu RAM, hỏi tắt bản chính", pkg, u, f"{tgb}GB trống {avail}MB")
                        return self.send_json(409, {"error": f"Máy {ram:g}GB không đủ RAM chạy 2 bản game cùng lúc (còn trống ~{avail} MB) — "
                                                             "mở bản clone lúc này Android sẽ tự tắt app và mất hình. Tắt bản chính rồi mở bản clone, "
                                                             "hoặc Nâng cấp RAM lên 6GB+ để chạy song song.", "need_close": True, "main_pkg": pkg})
                    if b.get("close_main") and main_on: shell(port, f"am force-stop --user 0 {q}", 30)      # khách đã đồng ý tắt bản chính
                # Thử LẦN LƯỢT, dừng ở kiểu đầu tiên mở được (khách Android 12: kiểu toàn màn --windowingMode/--display ném exception)
                tries = (f"{FULLSCREEN_SH}am start $W --user {u} {AS_ICON} -n {qc} 2>&1",          # mở TOÀN MÀN (không cửa sổ nổi) → game tự xoay ngang
                         f"am start --user {u} {AS_ICON} -n {qc} 2>&1",                              # như bấm biểu tượng, không ép màn
                         f"am start --user {u} -n {qc} 2>&1",                                        # trơn
                         f"am start-user {u} >/dev/null 2>&1; sleep 3; am start --user {u} -n {qc} 2>&1")   # hồ sơ vừa tỉnh → chờ thêm
                o = ""
                for t in tries:
                    o = out(shell(port, t, 40))
                    if "Error" not in o and "Exception" not in o:
                        # 10/12j · am start trả êm chưa chắc app đã lên (máy ít RAM / hồ sơ vừa tỉnh) → chờ ~6 s xem bản clone đứng trên cùng chưa;
                        #   chưa thấy thì gửi lại lệnh mở trơn 1 lần rồi đọc lại; vẫn chưa thì báo "đang tải" (không báo lỗi — app có thể chỉ chậm)
                        if clone_top_wait(port, u, pkg, 6):
                            return self.send_json(200, {"ok": True, "msg": f"Đã mở bản clone {i} của {pkg}."})
                        shell(port, f"am start --user {u} -n {qc} 2>&1", 40)
                        if clone_top_wait(port, u, pkg, 4):
                            return self.send_json(200, {"ok": True, "msg": f"Đã mở bản clone {i} của {pkg}."})
                        log("clone open chưa thấy đứng trước", pkg, u)
                        return self.send_json(200, {"ok": True, "msg": f"Đã gửi lệnh mở bản clone {i} — app đang tải, chờ 10–20 giây "
                                                                      "(vẫn không thấy thì bấm ▶ Mở lại)."})
                log("clone open lỗi", pkg, u, o[-1500:].replace("\n", " | "))
                return self.send_json(500, {"error": f"Chưa mở được bản clone: (bản {i}) " + am_err_vi(am_err(o))
                                                     + ". Bấm Khởi động lại máy rồi mở lại; vẫn lỗi thì Bỏ bản clone và Clone lại."})
            memu_cap = None
            if is_memu(port):          # máy MEmu (Windows): mỗi Roblox chạy song song cần ~3GB RAM + 2 nhân riêng
                ram, cpu = float(p.get("ram") or 0), float(p.get("cpu") or 0)
                memu_cap = int(min((ram - 3) // 3, (cpu - 2) // 2))
                if memu_cap < 1:
                    return self.send_json(400, {"error": f"Máy {ram:g}GB / {cpu:g} nhân chưa đủ để chạy thêm game (máy sẽ bị đứng). "
                                                         "Clone tab cần tối thiểu 6GB RAM + 4 nhân cho 1 bản clone (mỗi bản thêm cần +3GB, +2 nhân) — "
                                                         "bấm Nâng cấp RAM/CPU rồi clone lại. Hoặc thuê thêm máy và dùng Nhiều máy + Đồng bộ."})
            try: n = max(1, min(CLONE_MAX, int(b.get("n") or 1)))
            except (TypeError, ValueError): return self.send_json(400, {"error": "Số bản clone không hợp lệ."})
            if memu_cap is not None and n > memu_cap:
                return self.send_json(400, {"error": f"Máy này chỉ đủ chạy {memu_cap} bản clone cho mượt (mỗi bản cần +3GB RAM, +2 nhân). "
                                                     "Chọn ít bản hơn, hoặc bấm Nâng cấp RAM/CPU."})
            jid = new_job(me["uid"], f"Clone {pkg} ×{n}")
            def work_real(j, cap_):
                """29/12r1 · #129: tạo bản clone trên máy thật Samsung đã root."""
                k = min(n, cap_)
                JOBS[j]["msg"] = f"Đang tạo {k} bản clone (mỗi bản ~40 giây)…"
                r = real_clone_do(port, "make", k, pkg, wait=120)
                if r is None: raise RuntimeError(REAL_CLONE_BUSY)
                if r["nopkg"]: raise RuntimeError("Máy chưa cài app này — cài bản chính trước rồi mới clone.")
                if r["done"] < 1 or not any(x["run"] for x in r["users"]):
                    raise RuntimeError("Chưa tạo được bản clone — bấm Khởi động lại máy rồi Clone lại; vẫn lỗi thì báo hỗ trợ.")
                clone_wait_ready(port)
                nm, dn = clone_app_name(pkg), r["done"]
                more = "" if dn >= k else f" (mới được {dn}/{k} bản — bấm tạo thêm lần nữa để đủ)"
                tip = " Mở cùng lúc nhiều game nặng thì bản nằm dưới có thể phải tải lại khi mở ra." if dn > 1 else ""
                return (f"✅ Đã có {dn} bản clone{more}! Trên màn hình chính của máy có biểu tượng '{nm}' đánh số 1, 2… — bấm vào là mở "
                        "(hoặc ▶ Mở trong Clone tab)." + tip)
            def work(j):
                rcap = real_clone_cap(port)
                if rcap: return work_real(j, rcap)
                JOBS[j]["msg"] = f"Đang tạo {n} bản clone (mỗi bản ~20 giây)…"
                if p.get("real_device"):
                    shell(port, "su -c 'setprop fw.max_users 10; setprop fw.show_multiuserui 1' >/dev/null 2>&1; true", 15)
                if cont and not str(cont).startswith("cloudgpu") and not p.get("real_device"):   # máy ảo mặc định chỉ cho 1 người dùng → mở thêm (cần quyền root của server)
                    subprocess.run(["docker", "exec", cont, "/system/bin/sh", "-c", "setprop fw.max_users 10"], capture_output=True, timeout=20)
                q = shlex.quote(pkg)
                o = out(shell(port, f"pm path {q} >/dev/null 2>&1 || {{ echo NOPKG; exit 0; }}; "
                                    f"i=1; while [ $i -le {n} ]; do NM=CloneTab; [ $i -gt 1 ] && NM=CloneTab$i; "
                                    f"U=$(pm list users | sed -n \"s/.*UserInfo{{\\([0-9]*\\):$NM:.*/\\1/p\" | head -1); "
                                    f"if [ -z \"$U\" ]; then CU=$(pm create-user --profileOf 0 --managed $NM 2>&1); "
                                    f"U=$(printf '%s' \"$CU\" | sed -n 's/.*created user id \\([0-9]*\\).*/\\1/p'); "
                                    # 10/12p · Android 12 chỉ cho 1 hồ sơ managed → bản tiếp theo dùng hồ sơ loại CLONE (thêm 1 suất)
                                    f"if [ -z \"$U\" ]; then CU2=$(pm create-user --profileOf 0 --user-type android.os.usertype.profile.CLONE $NM 2>&1); "
                                    f"U=$(printf '%s' \"$CU2\" | sed -n 's/.*created user id \\([0-9]*\\).*/\\1/p'); [ -n \"$U\" ] || CU=\"$CU | $CU2\"; fi; "
                                    f"[ -n \"$U\" ] || {{ echo \"LIMIT$i $CU\"; break; }}; fi; "
                                    f"pm install-existing --user $U {q} >/dev/null 2>&1; i=$((i+1)); done; "
                                    f"settings put global package_verifier_enable 0; "
                                    f"C=0; for U in $(pm list users | sed -n 's/.*UserInfo{{\\([0-9]*\\):CloneTab[0-9]*:.*/\\1/p'); do "
                                    f"pm list packages --user $U | grep -qx package:{q} && C=$((C+1)); done; echo DONE$C", 60 + 60 * n))
                if "NOPKG" in o: raise RuntimeError("Máy chưa cài app này — cài bản chính trước rồi mới clone.")
                # 10/12o · bật hồ sơ SAU khi ghi dấu khoá (MuMu A12 thiếu gatekeeper → bật hồ sơ trước là system_server sập, máy tự khởi động lại)
                if not p.get("real_device") and not isinstance(port, RealSerial): clone_gk(cont)
                o2 = out(shell(port, f"for U in $(pm list users | sed -n 's/.*UserInfo{{\\([0-9]*\\):CloneTab[0-9]*:.*/\\1/p'); do "
                                     f"am start-user $U >/dev/null 2>&1; pm install-existing --user $U {q} >/dev/null 2>&1; done; "
                                     f"C=0; for U in $(pm list users | sed -n 's/.*UserInfo{{\\([0-9]*\\):CloneTab[0-9]*:.*/\\1/p'); do "
                                     f"pm list packages --user $U | grep -qx package:{q} && C=$((C+1)); done; echo DONE$C", 60 + 30 * n))
                if re.search(r"DONE\d+", o2): o = re.sub(r"DONE\d+", "", o) + o2
                m = re.search(r"DONE(\d+)", o); done = int(m.group(1)) if m else 0
                lim = re.search(r"LIMIT(\d+)(.*)", o)
                if lim and done < n:
                    detail = lim.group(2).strip()[:120]
                    if done == 0:
                        if p.get("real_device"):
                            raise RuntimeError("Máy thật (Samsung/Android) chặn tạo hồ sơ clone (pm create-user bị giới hạn bởi Knox / số hồ sơ Công việc)"
                                               + (f": {detail}" if detail else "."))
                        raise RuntimeError("Android trong máy không cho tạo hồ sơ clone.")
                    mc = (not p.get("real_device")) and cont and subprocess.run(["docker", "exec", cont, "/system/bin/sh", "-c", "[ -f /system/overlay/BlueRobloxMultiClone.apk ] && echo Y"],
                                                 capture_output=True, text=True, timeout=20).stdout.strip() == "Y"
                    if mc: raise RuntimeError(f"Đã có {done} bản clone. Máy cần KHỞI ĐỘNG LẠI 1 lần để mở thêm bản clone — bấm \"Khởi động lại\" rồi clone lại.")
                    raise RuntimeError(f"Đã có {done} bản clone — Android trong máy này chỉ cho tối đa {done} bản (Android 12 tối đa 2; máy Android 15 tạo được nhiều hơn). "
                                       "Cần thêm acc thì thuê thêm máy và dùng Nhiều máy + Đồng bộ.")
                if done < 1:                                   # 10/12f: 1 dòng lý do cho khách, nhật ký giữ đủ · 17/12r1 C4: Knox chặn trả câu tiếng Việt rõ ràng
                    log("clone tạo lỗi", pkg, o[-1500:].replace("\n", " | "))
                    if p.get("real_device") and re.search(r"knox|securityexception|couldn'?t create|not allowed|maximum|disallowed", o, re.I):
                        raise RuntimeError("Máy thật (Samsung Knox / Android) chặn tạo hồ sơ clone (pm create-user bị từ chối). Hãy dùng app clone cài trực tiếp hoặc thuê thêm máy.")
                    raise RuntimeError("Chưa clone được: " + am_short(re.sub(r"DONE\d*", "", o)))
                JOBS[j]["msg"] = "Đang chờ bản clone sẵn sàng…"
                if not clone_wait_ready(port):           # 10/12h · client mở lại Clone tab ngay khi job xong → chờ pm đọc được danh sách
                    log("clone: hết 10 s chờ pm sẵn sàng", pkg, port)
                if is_memu(port) and clone_icons(port) > 0:
                    return f"✅ Đã có {done} bản clone! Trên màn hình chính máy có biểu tượng cá voi \"Clone 1\", \"Clone 2\"… — bấm vào là mở bản clone."
                # 10/12j · CloudBlue Home 2 tự vẽ biểu tượng viền màu cho từng bản clone · máy ảo < 6GB chỉ đủ chạy 1 bản game mỗi lúc
                warn = ""
                if not is_memu(port) and not p.get("real_device"):
                    ram = float(p.get("ram") or 0)
                    warn = clone_warn(ram, done)           # 10/12p · tạo bao nhiêu cũng được, chỉ báo trước khi vượt sức RAM
                hv = out(shell(port, f"cat /data/local/tmp/.cb_home_v /data/local/tmp/.cb_home 2>/dev/null; "
                                     f"dumpsys package {HOME_PKG} 2>/dev/null | grep -m1 versionName", 20))
                # 10/12s · #59 máy còn CloudBlue Home đời cũ (1.x / màn hình gốc) không vẽ biểu tượng bản clone → khách vừa clone thì nâng lên Home 2
                #   cho ĐÚNG máy này (máy cũ không clone vẫn giữ giao diện như 10/12j)
                #   10/12y · máy đã có Home 2 nhưng bản cũ (chưa vẽ biểu tượng clone) → nâng lên bản máy chủ (không --force: đúng bản rồi thì thôi)
                if (not is_memu(port) and not p.get("real_device") and not isinstance(port, RealSerial)
                        and cont and not str(cont).startswith("cloudgpu")):
                    if not home2_on(hv): JOBS[j]["msg"] = "Đang cài CloudBlue Home 2 để hiện biểu tượng bản clone trên màn hình chính…"
                    try:
                        r_ = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "launcher", cont] + ([] if home2_on(hv) else ["--force"]),
                                            capture_output=True, timeout=300)
                        log("clone: nâng Home 2", cont, out(r_)[-300:].replace("\n", " | "))
                    except Exception as e: log("clone: nâng Home 2 lỗi", cont, e)
                    hv = out(shell(port, f"cat /data/local/tmp/.cb_home_v /data/local/tmp/.cb_home 2>/dev/null; "
                                         f"dumpsys package {HOME_PKG} 2>/dev/null | grep -m1 versionName", 20))
                if not is_memu(port) and home2_on(hv):
                    nm = clone_app_name(pkg)
                    return (f"✅ Đã có {done} bản clone! Trên màn hình chính có biểu tượng viền màu '{nm} · Clone 1'… — bấm vào là mở "
                            "(hoặc ▶ Mở trong Clone tab)." + warn)
                return f"✅ Đã có {done} bản clone! Mở lại Clone tab → bấm ▶ Mở bản 1, 2… để chạy bản clone (hoặc tab Công việc/Work trong danh sách ứng dụng)." + warn
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "home":                                      # 03/12e · 🏠 CloudBlue Home: web báo ngôn ngữ của khách (Việt / Anh) + nút giao diện to / nhỏ hơn
            b = self.jbody(); do = str(b.get("do") or ""); cmd = home_cmd(do, str(b.get("lang") or ""))
            if not cmd: return self.send_json(400, {"error": "Thiếu việc cần làm (ngôn ngữ / to hơn / nhỏ hơn)."})
            if "package:" not in out(shell(port, f"pm path {HOME_PKG} 2>/dev/null | head -1", 20)):
                return self.send_json(200, {"home": False})         # máy này chưa dùng giao diện CloudBlue (máy cũ) → web ẩn 2 nút
            shell(port, cmd, 25)
            return self.send_json(200, {"home": True, "do": do})

        if act == "win":                                       # 🗗 TAB CỬA SỔ NHỎ (23/11): thu nhỏ app đang mở / chia đôi / sắp xếp / phóng to (xem win_run)
            do = "list" if self.command == "GET" else str(self.jbody().get("do") or "")
            if do not in ("list", "mini", "split", "tile", "full", "refit", "grow", "shrink", "wide", "narrow"):
                return self.send_json(400, {"error": "Thiếu việc cần làm (thu nhỏ / sắp xếp / phóng to / mở lại vừa khung / to hơn / nhỏ hơn / màn ngang rộng)."})
            with WIN_LOCKS_L: lk = WIN_LOCKS.setdefault(port_key(port), threading.Lock())
            if not lk.acquire(timeout=40): return self.send_json(409, {"error": "Đang xếp tab của máy này, đợi vài giây."})
            wsh = lambda c, t=30: out(shell(port, c, t))
            try:
                code, j = win_run(wsh, do, inst=lambda: rot_install(port), memo=WIN_MEMO.setdefault(port_key(port), {}))
                if code == 200 and do != "list" and isinstance(port, RealSerial): win_own(wsh)      # 30/12r4 · #133
            finally: lk.release()
            return self.send_json(code, j)

        if act == "apps":                                      # 10/12h · rỗng → đọc lại 3 lần; vẫn rỗng mà có chữ lỗi → 503 "Máy đang bận"
            return self.send_json(*apps_get(port))

        if act in ("launch", "stop", "uninstall", "clear") and self.command == "POST":
            pkg = str(self.jbody().get("pkg") or "")
            if not PKG.match(pkg): return self.send_json(400, {"error": "Tên ứng dụng không hợp lệ."})
            if act == "launch":                               # mở TOÀN MÀN (Android 10+: không bật thành cửa sổ nổi) → game cần ngang tự xoay ngang
                mk = realtools.monkey_sh(pkg) if realtools else f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1"   # 31/12r3 · #143: giữ khoá xoay sau monkey
                r = shell(port, f"{FULLSCREEN_SH}C=$(cmd package resolve-activity --brief {pkg} 2>/dev/null | tail -n 1); "   # android/… = hộp chọn (app có 2 màn mở) → monkey
                                f'case "$C" in android/*) {mk} ;; */*) am start $W {AS_ICON} -n "$C" ;; '
                                f"*) {mk} ;; esac", 20)
            elif act == "stop": r = shell(port, f"am force-stop {pkg}", 15)
            elif act == "clear": r = shell(port, f"pm clear {pkg}", 30)
            else:
                r = adb(port, ["uninstall", pkg], 60)
                if isinstance(port, RealSerial): threading.Thread(target=real_clone_sweep, args=(port,), daemon=True).start()   # 02/01r2 · #167
            return self.send_json(200, {"ok": True, "out": out(r)[-200:]})

        if act == "upload" and self.command == "POST":
            upid = q.get("id", "")
            if not re.match(r"^[a-z0-9]{8,40}$", upid): return self.send_json(400, {"error": "Mã tải lên không hợp lệ."})
            name = safe_name(q.get("name", ""))
            total, off = int(q.get("total") or 0), int(q.get("off") or 0)
            if total <= 0 or total > MAX_FILE: return self.send_json(400, {"error": "File rỗng hoặc lớn hơn 4GB."})
            path = os.path.join(UP_DIR, f"{pid}_{upid}.part")
            if off == 0:                         # dọn file tải dở bị bỏ quá 6 giờ
                for f in os.listdir(UP_DIR):
                    fp = os.path.join(UP_DIR, f)
                    try:
                        if time.time() - os.path.getmtime(fp) > 6 * 3600: os.remove(fp)
                    except OSError: pass
            have = os.path.getsize(path) if os.path.exists(path) else 0
            if off == 0 and have == 0 and shutil.disk_usage(UP_DIR).free < total + 3 * 1024 ** 3:
                return self.send_json(507, {"error": "Server tạm hết dung lượng, thử lại sau."})
            if off != have: return self.send_json(409, {"error": "Lệch vị trí", "size": have})
            data = self.body(MAX_CHUNK)
            if have + len(data) > total: return self.send_json(400, {"error": "Dữ liệu vượt kích thước file."})
            with open(path, "ab") as f: f.write(data)
            have += len(data)
            if have < total: return self.send_json(200, {"size": have})
            _rbm = globals().get("real_block")
            if p.get("real_device") and _rbm is not None and name.lower().endswith(APK_EXT):
                _rbc = real_block_cfg()
                if _rbm.applies_to_device(_rbc, str(port)):
                    blk, cat, bmsg, _ = _rbm.inspect_apk_file(path, name, _rbc)
                    if blk:
                        try: os.remove(path)
                        except OSError: pass
                        return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
            jid = new_job(me["uid"], name)
            run_job(jid, lambda j: deliver(port, path, name, j))
            return self.send_json(200, {"size": have, "job": jid})

        if act == "fromurl" and self.command == "POST":
            link = str(self.jbody().get("url") or "").strip()
            if not re.match(r"^https?://\S+$", link) or len(link) > 2000: return self.send_json(400, {"error": "Link phải bắt đầu bằng http:// hoặc https://"})
            _rbm = globals().get("real_block")
            if p.get("real_device") and _rbm is not None:
                _rbc = real_block_cfg()
                if _rbm.applies_to_device(_rbc, str(port)):
                    blk, cat, bmsg = _rbm.check_url(link, _rbc)
                    if blk:
                        return self.send_json(403, {"error": bmsg, "blocked": True, "cat": cat})
            jid = new_job(me["uid"], link[-60:])
            def work(j):
                path, name = download(link, j)
                JOBS[j]["title"] = name
                return deliver(port, path, name, j)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "display" and self.command == "POST":
            b = self.jbody(); lo, hi = fps_limits()
            if p.get("real_device") and realtools:            # 05/12 · B1 · 15/12r2 · 17/12r1: máy thật đổi kích thước bằng wm size (nhận cả {reset:true} lẫn {res:"reset"}), đổi FPS nóng
                reset_sz = bool(b.get("reset")) or str(b.get("res") or "").strip().lower() == "reset"
                want_res = (not reset_sz) and b.get("res") is not None and str(b.get("res") or "").strip() != ""
                try: fps = int(b.get("fps") or p.get("fps") or 30)
                except Exception: return self.send_json(400, {"error": "FPS không hợp lệ."})
                if not (lo <= fps <= hi): return self.send_json(400, {"error": f"FPS phải từ {lo} đến {hi}."})
                phys = None
                res = ""
                if reset_sz or want_res:
                    sizes = realtools.parse_wm_sizes(out(shell(port, "wm size", 15)))
                    phys = sizes.get("physical")
                    if reset_sz:
                        res = f"{phys[0]}x{phys[1]}" if phys else str(p.get("res") or "")
                    else:
                        res = re.sub(r"\s", "", str(b.get("res") or "")).lower().replace("*", "x").replace("×", "x")
                        m = re.match(r"^(\d{3,4})x(\d{3,4})$", res)
                        if not m: return self.send_json(400, {"error": "Độ phân giải phải dạng rộng x cao, VD 1080x1920."})
                        w_, h_ = int(m.group(1)), int(m.group(2))
                        ok_sz, err_sz = realtools.validate_real_size(w_, h_, phys)
                        if not ok_sz: return self.send_json(400, {"error": err_sz})
                if pid in _busy: return self.send_json(409, {"error": "Máy đang được đổi cấu hình, đợi chút."})
                jid = new_job(me["uid"], "Mặc định màn hình" if reset_sz else (f"{res} · {fps} FPS" if want_res else f"{fps} FPS"))
                def work_real(j):
                    _busy.add(pid)
                    try:
                        res_out = ""
                        if reset_sz:
                            JOBS[j]["msg"] = "Đang trả kích thước màn hình máy thật về mặc định…"
                            shell(port, realtools.build_display_cmd(reset=True), 20)
                            cur = realtools.parse_wm_sizes(out(shell(port, "wm size", 15))).get("physical") or phys
                            res_out = f"{cur[0]}x{cur[1]}" if cur else res
                        elif want_res:
                            JOBS[j]["msg"] = "Đang đặt kích thước màn hình máy thật…"
                            w_i, h_i = [int(x) for x in res.split("x", 1)]
                            shell(port, realtools.build_display_cmd(w_i, h_i, reset=False), 20)
                            res_out = f"{w_i}x{h_i}"
                        else:
                            JOBS[j]["msg"] = f"Đang đổi tốc độ khung hình sang {fps} FPS…"
                        if not p.get("admin_direct"):
                            patch_body = {"fps": fps}
                            if res_out: patch_body["res"] = res_out
                            sb_patch(f"/rest/v1/cloud_phones?id=eq.{pid}", patch_body)
                        realtools.write_real_fps_hint(REAL_FPS_F, pid, fps)
                        if reset_sz:
                            return f"Đã trả kích thước màn hình về mặc định ({res_out or 'gốc'}) · {fps} FPS (không cần khởi động lại)."
                        if want_res:
                            return f"Đã đổi sang {res_out} · {fps} FPS (không cần khởi động lại; FPS áp dụng cho hình truyền)."
                        return f"Đã đổi sang {fps} FPS (áp dụng ngay cho máy thật, không cần khởi động lại)."
                    finally:
                        _busy.discard(pid)
                run_job(jid, work_real)
                return self.send_json(200, {"job": jid})
            try: fps = int(b.get("fps") or p.get("fps") or 30)
            except Exception: return self.send_json(400, {"error": "FPS không hợp lệ."})
            res = re.sub(r"\s", "", str(b.get("res") or p.get("res") or "720x1280")).lower().replace("*", "x").replace("×", "x")
            m = re.match(r"^(\d{3,4})x(\d{3,4})$", res)
            if not (lo <= fps <= hi): return self.send_json(400, {"error": f"FPS phải từ {lo} đến {hi}."})
            if fps > 60 and float(p.get("cpu") or 0) < 4:      # máy nhỏ chạy FPS cao → quá tải, giật, xám màn hình
                return self.send_json(400, {"error": "Máy dưới 4 nhân chỉ chọn tối đa 60 FPS (treo game nên để 30 FPS cho mượt)."})
            if not m or not all(320 <= int(v) <= 4096 for v in m.groups()): return self.send_json(400, {"error": "Độ phân giải phải dạng rộng x cao, VD 1080x1920."})
            if pid in _busy: return self.send_json(409, {"error": "Máy đang được đổi cấu hình, đợi chút."})
            jid = new_job(me["uid"], f"{res} · {fps} FPS")
            same_fps = fps == int(p.get("fps") or 30)
            def work(j):
                _busy.add(pid)
                try:
                    if same_fps:                      # chỉ đổi kích thước → đổi ngay, app đang mở KHÔNG bị tắt
                        JOBS[j]["msg"] = "Đang đổi kích thước màn hình…"
                        r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "liveres", cont, "--res", res],
                                           capture_output=True, text=True, timeout=120)
                        if r.returncode == 0:
                            sb_patch(f"/rest/v1/cloud_phones?id=eq.{pid}", {"res": res})
                            return f"Đã đổi sang {res} — app đang chạy vẫn giữ nguyên."
                    JOBS[j]["msg"] = "Đang áp dụng và khởi động lại máy (1–3 phút)…"
                    r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "reconfig", cont, "--fps", str(fps), "--res", res],
                                       capture_output=True, text=True, timeout=PCTL_LONG)
                    if r.returncode: raise RuntimeError("Đổi cấu hình lỗi: " + (r.stdout + r.stderr)[-300:])
                    sb_patch(f"/rest/v1/cloud_phones?id=eq.{pid}", {"fps": fps, "res": res})
                    return f"Đã đổi sang {res} · {fps} FPS. Dữ liệu vẫn giữ nguyên."
                finally:
                    _busy.discard(pid)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "root" and self.command == "POST":        # khách bấm "Root máy": kiểm tra + bật root (su) cho máy
            if p.get("real_device") and realtools:          # 14/12o · #179/#182: máy thật ÉP kích hoạt / cài Root Magisk (recovery / adb root vá boot / xếp hàng ROM Tool) thay vì chỉ báo lỗi su -c id
                jid = new_job(me["uid"], "Ép root máy thật")
                def work_r(j):
                    JOBS[j]["msg"] = "Đang kiểm tra & ép kích hoạt Root Magisk trên máy thật…"
                    sh_r = lambda c, t=20: out(shell(port, c, t))
                    adb_r = lambda args, t=30: out(adb(port, args, t))
                    push_r = lambda src, dst, t=90: adb(port, ["push", src, dst], t)
                    if hasattr(realtools, "real_root_force_now"):
                        ok_r, msg_r, info_r = realtools.real_root_force_now(
                            sh_r, adb_fn=adb_r, push_fn=push_r, home=HOME, serial=str(port), req_path=REAL_REQ_F,
                        )
                        if ok_r or (isinstance(info_r, dict) and info_r.get("queued")):
                            return msg_r
                        raise RuntimeError(msg_r)
                    ok_r, msg_r = realtools.real_root_check(sh_r)
                    if ok_r: return msg_r
                    raise RuntimeError(msg_r)
                run_job(jid, work_r)
                return self.send_json(200, {"job": jid})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            jid = new_job(me["uid"], "Root máy")
            def work(j):
                JOBS[j]["msg"] = "Đang kiểm tra / bật root (máy có thể khởi động lại ~1 phút)…"
                r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "rootfix", cont, "--force"], capture_output=True, text=True, timeout=PCTL_LONG)
                line = next((l for l in (r.stdout or "").splitlines() if l.startswith("ROOT_")), "")
                msg = line.split(":", 1)[1].strip() if ":" in line else "Không kiểm tra được, thử lại sau."
                if line.startswith("ROOT_OK"): return "✅ Máy đã ROOT. Tool cần root (gọi lệnh su) dùng được ngay, không cần khởi động lại."
                if line.startswith("ROOT_WAIT"): return "⏳ Máy đang bật root, chờ 1 phút rồi bấm lại."
                raise RuntimeError("Chưa root được: " + msg)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "rootcfg":                                 # ROOT THEO TỪNG APP (🔓 Root trong bảng Công cụ): công tắc + danh sách app được dùng su
            if p.get("real_device") and realtools:           # 05/12: máy thật — khách mặc định ĐƯỢC bật root; chỉ chặn khi admin tắt settings.real_root_apps
                if not me["admin"] and not real_root_apps_on():
                    return self.send_json(403, {"error": "Máy thật: chủ shop đang tạm chặn quyền root cho khách — liên hệ CloudBlue để được mở."})
                sh_r = lambda c, t=20: out(shell(port, c, t))
                if self.command == "GET":
                    return self.send_json(200, realtools.real_rootcfg_get(
                        sh_r, skip_pkgs=(BR_PKG,), all_on=realtools.real_rootall_get(REAL_ROOTALL_F, str(port))
                    ))
                if self.command != "POST": return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
                b = self.jbody(); on = b.get("on"); apps = b.get("apps") if b.get("apps") is not None else []
                all_apps = bool(b.get("all"))
                if not isinstance(on, bool): return self.send_json(400, {"error": "Thiếu bật / tắt root."})
                if not isinstance(apps, list) or len(apps) > 300 or any(not isinstance(x, str) or not PKG.match(x) for x in apps):
                    return self.send_json(400, {"error": "Danh sách app không hợp lệ."})
                if pid in _rootbusy: return self.send_json(409, {"error": "Đang lưu cấu hình root của máy này, đợi vài giây."})
                _rootbusy.add(pid)
                jid = new_job(me["uid"], "Root toàn máy" if (on and all_apps) else "Root theo app")
                def work_rc(j):
                    try:
                        JOBS[j]["msg"] = "Đang bật root toàn máy trên máy thật…" if (on and all_apps) else "Đang áp dụng cấu hình Magisk trên máy thật…"
                        if on and not realtools.real_root_check(sh_r)[0] and hasattr(realtools, "real_root_force_now"):
                            # 14/12o · #179/#182: máy thật chưa có su → tự ép kích hoạt (recovery / adb root vá Magisk / xếp hàng ROM Tool) trước khi cấp quyền app
                            JOBS[j]["msg"] = "Máy thật chưa có su — đang ép kích hoạt / cài Root Magisk…"
                            adb_r = lambda args, t=30: out(adb(port, args, t))
                            push_r = lambda src, dst, t=90: adb(port, ["push", src, dst], t)
                            ok_f, msg_f, info_f = realtools.real_root_force_now(
                                sh_r, adb_fn=adb_r, push_fn=push_r, home=HOME, serial=str(port), req_path=REAL_REQ_F,
                            )
                            if not ok_f:
                                raise RuntimeError(msg_f)
                        if on and all_apps:
                            ok_c, msg_c = realtools.real_rootcfg_set(sh_r, True, [], all_apps=True)
                            if ok_c:
                                try: realtools.real_rootall_set(REAL_ROOTALL_F, str(port), True)
                                except Exception: pass
                                return msg_c
                            raise RuntimeError(msg_c)
                        ok_c, msg_c = realtools.real_rootcfg_set(sh_r, on, list(dict.fromkeys(apps)), all_apps=False)
                        if ok_c:
                            try: realtools.real_rootall_set(REAL_ROOTALL_F, str(port), False)
                            except Exception: pass
                            return msg_c
                        raise RuntimeError(msg_c)
                    finally: _rootbusy.discard(pid)
                run_job(jid, work_rc)
                return self.send_json(200, {"job": jid})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            pc_ = os.path.join(HOME, "phonectl.py")
            if self.command == "GET":
                r = subprocess.run(["python3", pc_, "rootcfg", cont, "--get"], capture_output=True, text=True, timeout=90)
                m = re.search(r"^ROOTCFG (\{.*\})\s*$", r.stdout or "", re.M)
                if not m:
                    if r.returncode == 2 and "rootcfg" in (r.stderr or ""):
                        return self.send_json(409, {"error": "Máy chủ chưa cập nhật bản có Root theo app — báo admin cập nhật.", "old": True})
                    return self.send_json(500, {"error": "Không đọc được cấu hình root: " + ((r.stdout or "") + (r.stderr or "")).strip()[-200:]})
                try: return self.send_json(200, json.loads(m.group(1)))
                except ValueError: return self.send_json(500, {"error": "Cấu hình root đọc được bị lỗi."})
            if self.command != "POST": return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
            b = self.jbody(); on = b.get("on"); apps = b.get("apps") if b.get("apps") is not None else []
            if not isinstance(on, bool): return self.send_json(400, {"error": "Thiếu bật / tắt root."})
            if not isinstance(apps, list) or len(apps) > 300 or any(not isinstance(x, str) or not PKG.match(x) for x in apps):
                return self.send_json(400, {"error": "Danh sách app không hợp lệ."})
            if pid in _rootbusy: return self.send_json(409, {"error": "Đang lưu cấu hình root của máy này, đợi vài giây."})
            _rootbusy.add(pid)
            jid = new_job(me["uid"], "Root theo app")
            def work(j):
                try:
                    JOBS[j]["msg"] = ("Đang bật root cho app đã chọn… (máy chưa có root gốc sẽ tự khởi động lại ~1 phút)" if on else "Đang tắt root…")
                    r = subprocess.run(["python3", pc_, "rootcfg", cont, "--set", "--on" if on else "--off", "--apps", ",".join(dict.fromkeys(apps))],
                                       capture_output=True, text=True, timeout=PCTL_LONG)
                    line = next((l for l in reversed((r.stdout or "").splitlines()) if l.startswith("ROOTCFG_")), "")
                    if line.startswith("ROOTCFG_OK"): return line.split(" ", 1)[1].strip() if " " in line else "Đã lưu."
                    if not line and r.returncode == 2 and "rootcfg" in (r.stderr or ""):
                        raise RuntimeError("Máy chủ chưa cập nhật bản có Root theo app — báo admin cập nhật.")
                    raise RuntimeError(line.split(" ", 1)[1].strip() if " " in line else "Không lưu được cấu hình root, thử lại sau.")
                finally: _rootbusy.discard(pid)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "rootall":                                 # 17/12r1 · C4: bật/tắt root toàn máy đi qua đúng cổng REAL_ACTS cho máy thật
            if not (p.get("real_device") and realtools):
                return self.send_json(400, {"error": "Chức năng này chỉ áp dụng cho Máy thật."})
            if not me["admin"] and not real_root_apps_on():
                return self.send_json(403, {"error": "Máy thật: chủ shop đang tạm chặn quyền root cho khách — liên hệ CloudBlue để được mở."})
            if self.command == "GET":
                return self.send_json(200, {"all": bool(realtools.real_rootall_get(REAL_ROOTALL_F, str(port)))})
            if self.command != "POST":
                return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
            on = bool(self.jbody().get("on"))
            sh_r = lambda c, t=20: out(shell(port, c, t))
            if pid in _rootbusy:
                return self.send_json(409, {"error": "Đang lưu cấu hình root của máy này, đợi vài giây."})
            _rootbusy.add(pid)
            jid = new_job(me["uid"], "Root toàn máy" if on else "Tắt root toàn máy")
            def work_rall(j):
                try:
                    if on and not realtools.real_root_check(sh_r)[0] and hasattr(realtools, "real_root_force_now"):
                        adb_r = lambda args, t=30: out(adb(port, args, t))
                        push_r = lambda src, dst, t=90: adb(port, ["push", src, dst], t)
                        ok_f, msg_f, _ = realtools.real_root_force_now(
                            sh_r, adb_fn=adb_r, push_fn=push_r, home=HOME, serial=str(port), req_path=REAL_REQ_F,
                        )
                        if not ok_f:
                            raise RuntimeError(msg_f)
                    ok_c, msg_c = realtools.real_rootcfg_set(sh_r, on, [], all_apps=on)
                    if ok_c:
                        try: realtools.real_rootall_set(REAL_ROOTALL_F, str(port), on)
                        except Exception: pass
                        return msg_c
                    raise RuntimeError(msg_c)
                finally:
                    _rootbusy.discard(pid)
            run_job(jid, work_rall)
            return self.send_json(200, {"job": jid})

        if act == "proxy":                                   # 🌐 PROXY RIÊNG CỦA MÁY (22/11): khách tự điền IP:cổng:user:pass — CHỈ chủ máy / admin
            if not me["admin"] and p.get("user_id") != me["uid"]:      # người được chia sẻ không xem / đổi proxy (proxy là của chủ máy)
                return self.send_json(403, {"error": "Chỉ chủ máy mới xem / đặt được proxy của máy này."})
            if p.get("real_device") and realtools:           # 05/12 · B1: proxy trên máy thật dùng cbproxy-arm64/x86_64 theo SERIAL
                sh_p = lambda c, t=20: out(shell(port, c, t))
                push_p = lambda src, dst, t=120: adb(port, ["push", src, dst], timeout=t)
                sr_p = str(port)
                px_cur_p = realtools.real_px_store_get(REAL_PROXY_F, sr_p)
                is_vpn_p = bool((px_cur_p and px_cur_p.get("vpn")) or realtools.real_vpn_get(REAL_VPN_F, sr_p))
                if self.command == "GET":
                    info_p = realtools.real_px_get(sh_p, REAL_PROXY_F, sr_p)
                    if is_vpn_p:
                        return self.send_json(200, {
                            "set": False, "vpn": True, "kind": "auto", "show": "",
                            "host": "", "port": 0, "user": "", "has_pass": False,
                            "online": True, "state": info_p.get("state"),
                        })
                    return self.send_json(200, info_p)
                if self.command != "POST": return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
                b = self.jbody(); mode = str(b.get("do") or "")
                if mode not in ("set", "off", "again"): return self.send_json(400, {"error": "Thiếu việc cần làm (lưu / tắt / áp dụng lại)."})
                if mode in ("off", "again") and is_vpn_p:
                    return self.send_json(400, {"error": "Máy đang dùng Thay đổi IP máy — tắt ở công cụ đó."})
                url = str(b.get("url") or "").strip(); kind = str(b.get("kind") or "auto").strip().lower()
                px_new = None
                if mode == "set":
                    if not url or len(url) > 600 or any(ord(ch) < 32 for ch in url): return self.send_json(400, {"error": "Proxy không hợp lệ."})
                    if kind not in ("auto", "socks5", "http"): return self.send_json(400, {"error": "Kiểu proxy không hợp lệ."})
                    try: px_new = realtools.px_parse(url, kind)
                    except ValueError as e: return self.send_json(400, {"error": str(e)})
                elif mode == "again":
                    px_new = px_cur_p
                    if not px_new: return self.send_json(400, {"error": "Máy chưa đặt proxy."})
                if pid in _pxbusy: return self.send_json(409, {"error": "Đang áp dụng proxy cho máy này, đợi vài giây."})
                _pxbusy.add(pid)
                jid = new_job(me["uid"], "Proxy")
                def work_px(j):
                    try:
                        JOBS[j]["msg"] = {"set": "Đang bật proxy trên máy thật (~10–30 giây)…", "off": "Đang tắt proxy…", "again": "Đang áp dụng lại proxy…"}[mode]
                        if mode == "set":
                            if is_vpn_p:
                                _vpn_m = globals().get("cbvpnctl")
                                if _vpn_m is not None:
                                    try: _vpn_m.bo(HOME, sr_p)
                                    except Exception: pass
                                realtools.real_vpn_set(REAL_VPN_F, sr_p, None)
                            realtools.real_px_store_set(REAL_PROXY_F, sr_p, px_new)
                        elif mode == "off":
                            realtools.real_px_store_set(REAL_PROXY_F, sr_p, None)
                        ok_px, msg_px, _ = realtools.real_px_apply(sh_p, push_p, None if mode == "off" else px_new, HOME, CFG)
                        if ok_px: return msg_px
                        raise RuntimeError(msg_px)
                    finally: _pxbusy.discard(pid)
                run_job(jid, work_px)
                return self.send_json(200, {"job": jid})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            pc_ = os.path.join(HOME, "phonectl.py")
            old_ = lambda r: r.returncode == 2 and "proxy" in (r.stderr or "") and "invalid choice" in (r.stderr or "")
            if self.command == "GET":
                r = subprocess.run(["python3", pc_, "proxy", cont, "--get"], capture_output=True, text=True, timeout=60)
                m = re.search(r"^PROXY (\{.*\})\s*$", r.stdout or "", re.M)
                if not m:
                    if old_(r): return self.send_json(409, {"error": "Máy chủ chưa cập nhật bản có Proxy — báo admin cập nhật.", "old": True})
                    return self.send_json(500, {"error": "Không đọc được proxy của máy, thử lại sau."})
                try: return self.send_json(200, json.loads(m.group(1)))
                except ValueError: return self.send_json(500, {"error": "Đọc proxy bị lỗi, thử lại sau."})
            if self.command != "POST": return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
            b = self.jbody(); mode = str(b.get("do") or "")
            if mode not in ("set", "off", "again"): return self.send_json(400, {"error": "Thiếu việc cần làm (lưu / tắt / áp dụng lại)."})
            url = str(b.get("url") or "").strip(); kind = str(b.get("kind") or "auto").strip().lower()
            if mode == "set":
                if not url or len(url) > 600 or any(ord(ch) < 32 for ch in url): return self.send_json(400, {"error": "Proxy không hợp lệ."})
                if kind not in ("auto", "socks5", "http"): return self.send_json(400, {"error": "Kiểu proxy không hợp lệ."})
            if pid in _pxbusy: return self.send_json(409, {"error": "Đang áp dụng proxy cho máy này, đợi vài giây."})
            _pxbusy.add(pid)
            jid = new_job(me["uid"], "Proxy")
            def work(j):
                try:
                    JOBS[j]["msg"] = {"set": "Đang bật proxy (kiểm tra proxy + gắn vào máy, ~10–30 giây)…", "off": "Đang tắt proxy…",
                                      "again": "Đang áp dụng lại proxy…"}[mode]
                    cmd = ["python3", pc_, "proxy", cont] + {"set": ["--set", "--url-stdin", "--kind", kind], "off": ["--off"], "again": ["--again"]}[mode]
                    # proxy (có mật khẩu) đưa qua stdin — không nằm trên dòng lệnh (danh sách tiến trình / nhật ký máy chủ)
                    r = subprocess.run(cmd, input=(url + "\n") if mode == "set" else "", capture_output=True, text=True, timeout=PCTL_LONG)
                    line = next((l for l in reversed((r.stdout or "").splitlines()) if l.startswith(("PROXY_OK", "PROXY_FAIL"))), "")
                    if line.startswith("PROXY_OK"): return line.split(" ", 1)[1].strip() if " " in line else "Đã lưu."
                    if not line and old_(r): raise RuntimeError("Máy chủ chưa cập nhật bản có Proxy — báo admin cập nhật.")
                    raise RuntimeError(line.split(" ", 1)[1].strip() if " " in line else "Không áp dụng được proxy, thử lại sau.")
                finally: _pxbusy.discard(pid)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "vpn":                                     # 02/01r5 · #173: THAY ĐỔI IP MÁY — chỉ chủ máy / admin (giống Proxy)
            if not me["admin"] and p.get("user_id") != me["uid"]:
                return self.send_json(403, {"error": "Chỉ chủ máy mới xem / đổi được IP của máy này."})
            if p.get("real_device") and realtools:
                _vpn = globals().get("cbvpnctl")
                if _vpn is None:
                    return self.send_json(409, {"error": "Máy chủ chưa cập nhật bản có Thay đổi IP máy — báo admin cập nhật.", "old": True})
                sr_v = str(port)
                sh_v = lambda c, t=20: out(shell(port, c, t))
                push_v = lambda src, dst, t=120: adb(port, ["push", src, dst], timeout=t)
                if self.command == "GET":
                    qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    want_nuoc = (qs.get("nuoc", ["1"])[0] != "0")
                    luu = realtools.real_vpn_get(REAL_VPN_F, sr_v)
                    bat = vpn_cfg_on(pid)
                    # 02/01r6: hỏi thẳng tiến trình cbvpn — trang() trả « ok » cả khi nó CHƯA chạy, nên trước đây máy thật không tự bật được công cụ (danh sách nước để trống)
                    tt_v = _vpn.goi(HOME, "GET", "/tt", timeout=2) if hasattr(_vpn, "goi") else {}
                    chet = isinstance(tt_v, dict) and not tt_v.get("ok") and tt_v.get("ma") == "tat"
                    st = _vpn.trang(HOME, sr_v, luu=luu, nuoc=want_nuoc)
                    if chet or not isinstance(st, dict) or not st.get("ok") or st.get("ma") == "tat" or st.get("dang_bat"):
                        can_boot = bool((bat or luu) and getattr(_vpn, "da_phat_hanh", lambda: True)())
                        if can_boot:
                            def _boot_vpn():
                                global _vpn_boot_t
                                with _vpn_boot_lock:
                                    now_b = time.time()
                                    if now_b - _vpn_boot_t < 15:
                                        return
                                    _vpn_boot_t = now_b
                                try:
                                    lip = realtools.lan_ip_cho(sh_v)
                                    if lip:
                                        _vpn_fw_allow(HOME)
                                    _vpn.san_sang(HOME, lip or None)
                                except Exception:
                                    pass
                            threading.Thread(target=_boot_vpn, daemon=True).start()
                        # 02/01r8 · #184: công cụ đang khởi động lại → vẫn trả danh sách nước đã nhớ (trang() đã gắn sẵn); chỉ báo « đang chuẩn bị » khi chưa từng có danh sách
                        res = dict(st) if isinstance(st, dict) and st.get("ok") else {"ok": True, "on": False, "trang": "tat", "nuoc": [], "tong": 0, "chon_nhanh": []}
                        res["dang_bat"] = bool(can_boot and not (res.get("nuoc") or (hasattr(_vpn, "co_nho") and _vpn.co_nho(HOME))))
                        res["bat"] = bat
                        if not want_nuoc:
                            res.pop("nuoc", None)
                            res.pop("tong", None)
                            res.pop("chon_nhanh", None)
                        return self.send_json(200, res)
                    res = dict(st)
                    res["bat"] = bat
                    if not want_nuoc:
                        res.pop("nuoc", None)
                        res.pop("tong", None)
                        res.pop("chon_nhanh", None)
                    return self.send_json(200, res)
                if self.command != "POST":
                    return self.send_json(405, {"error": "Chỉ GET hoặc POST."})
                b = self.jbody()
                mode = str(b.get("do") or "").strip().lower()
                if mode not in ("dat", "doi", "cai", "tat"):
                    return self.send_json(400, {"error": "Thiếu việc cần làm (đổi nước / đổi IP / cài đặt / tắt)."})
                if mode in ("dat", "doi", "cai") and not vpn_cfg_on(pid):
                    return self.send_json(403, {"error": "Công cụ Thay đổi IP máy đang tạm tắt."})
                cc = str(b.get("cc") or "").strip().upper()
                cc = _vpn.ma_vao(cc) if hasattr(_vpn, "ma_vao") else cc      # 02/01r8 · #183: XT (« IP tốt nhất ») = XR của cbvpn
                xoay = str(b.get("xoay") or "giu").strip().lower()
                try:
                    phut = int(b.get("phut") if b.get("phut") is not None else 30)
                except (TypeError, ValueError):
                    return self.send_json(400, {"error": "Số phút xoay IP không hợp lệ."})
                ngat = False                                 # 02/01r7 · #181: bỏ « rớt VPN thì ngắt mạng »; app cũ còn gửi thì bỏ qua
                if mode == "dat":
                    if not re.fullmatch(r"[A-Z]{2,4}", cc):
                        return self.send_json(400, {"error": "Mã nước không hợp lệ."})
                if mode in ("dat", "cai"):
                    if xoay not in ("giu", "phien", "phut"):
                        return self.send_json(400, {"error": "Chế độ xoay IP không hợp lệ."})
                    if phut < 5 or phut > 240:
                        if xoay == "phut":
                            return self.send_json(400, {"error": "Số phút xoay phải từ 5 đến 240."})
                        phut = max(5, min(240, phut))
                if mode == "cai":
                    luu = realtools.real_vpn_get(REAL_VPN_F, sr_v)
                    if not luu:
                        return self.send_json(400, {"error": "Máy chưa bật Thay đổi IP máy."})
                    r_c = _vpn.goi(HOME, "POST", "/cai", {"may": sr_v, "xoay": xoay, "phut": phut, "ngat": ngat})
                    if not isinstance(r_c, dict) or not r_c.get("ok"):
                        code_c = 503 if (isinstance(r_c, dict) and r_c.get("ma") == "tat") else 400
                        err_c = (_vpn.cau_loi(r_c, mac_dinh="Chưa lưu được cài đặt đổi IP, thử lại sau.")
                                 if hasattr(_vpn, "cau_loi") else ((r_c or {}).get("loi") or "Chưa lưu được cài đặt."))
                        return self.send_json(code_c, {"error": err_c})
                    luu_moi = dict(luu, xoay=xoay, phut=phut, ngat=ngat)
                    realtools.real_vpn_set(REAL_VPN_F, sr_v, luu_moi)
                    px_cur_v = realtools.real_px_store_get(REAL_PROXY_F, sr_v)
                    if luu.get("ngat") or (isinstance(px_cur_v, dict) and px_cur_v.get("ngat")):      # máy còn giữ chế độ ngắt mạng của bản cũ → gỡ và áp lại
                        if isinstance(px_cur_v, dict) and px_cur_v.get("vpn"):
                            px_upd = dict(px_cur_v, ngat=ngat)
                            realtools.real_px_store_set(REAL_PROXY_F, sr_v, px_upd)
                            realtools.real_px_apply(sh_v, push_v, px_upd, HOME, CFG)
                    st_c = _vpn.trang(HOME, sr_v, luu=luu_moi, nuoc=False)
                    if isinstance(st_c, dict):
                        st_c = dict(st_c, bat=vpn_cfg_on(pid))
                        st_c.pop("nuoc", None)
                        return self.send_json(200, st_c)
                    return self.send_json(200, {"ok": True, "on": True, "xoay": xoay, "phut": phut, "ngat": ngat, "bat": vpn_cfg_on(pid)})
                if pid in _pxbusy:
                    return self.send_json(409, {"error": "Đang thay đổi IP / proxy cho máy này, đợi vài giây."})
                _pxbusy.add(pid)
                jid = new_job(me["uid"], "Thay đổi IP máy")
                def _vpn_px_sach(m_px, mac_dinh="Chưa áp dụng được thay đổi IP lên điện thoại, thử lại sau."):
                    s_px = str(m_px or "").strip()
                    if "quyền root" in s_px.lower():
                        return "Máy chưa có quyền root — kiểm tra lại quyền root rồi thử lại."
                    if "proxy" in s_px.lower():
                        return mac_dinh
                    return _vpn.sach_loi(s_px, mac_dinh) if hasattr(_vpn, "sach_loi") else (s_px or mac_dinh)
                def work_vpn(j):
                    try:
                        if mode == "dat":
                            JOBS[j]["msg"] = "Đang tìm địa chỉ mạng của máy chủ…"
                            lan_ip = realtools.lan_ip_cho(sh_v)
                            if not lan_ip:
                                raise RuntimeError("Không tìm được IP mạng nhà của máy chủ — kiểm tra kết nối mạng của điện thoại.")
                            _vpn_fw_allow(HOME)
                            JOBS[j]["msg"] = "Đang khởi động công cụ đổi IP…"
                            ok_ss, msg_ss = _vpn.san_sang(HOME, lan_ip)
                            if not ok_ss:
                                err_ss = (_vpn.sach_loi(msg_ss, "Công cụ đổi IP chưa sẵn sàng, thử lại sau.")
                                          if hasattr(_vpn, "sach_loi") else (msg_ss or "Công cụ đổi IP chưa sẵn sàng, thử lại sau."))
                                raise RuntimeError(err_ss)
                            luu_cu = realtools.real_vpn_get(REAL_VPN_F, sr_v) or {}
                            mk = luu_cu.get("mk") or _vpn.mk_moi()
                            if cc == "XR":                   # 02/01r7 · #180: câu báo đang nối cho XR / XA
                                JOBS[j]["msg"] = "Đang tìm IP tốt nhất (~5–30 giây)…"
                            elif cc == "XA":
                                JOBS[j]["msg"] = "Đang nối một nước ngẫu nhiên (~5–30 giây)…"
                            else:
                                JOBS[j]["msg"] = f"Đang kết nối sang {_vpn.ten_nuoc(cc)}…"
                            r_d = _vpn.goi(HOME, "POST", "/dat", {"may": sr_v, "mk": mk, "cc": cc, "xoay": xoay, "phut": phut, "ngat": ngat})
                            if not isinstance(r_d, dict) or not r_d.get("ok"):
                                err_d = (_vpn.cau_loi(r_d, cc=cc)
                                         if hasattr(_vpn, "cau_loi") else ((r_d or {}).get("loi") or f"Chưa nối được sang {_vpn.ten_nuoc(cc)}, thử lại hoặc chọn nước khác."))
                                raise RuntimeError(err_d)
                            px_cur_v = realtools.real_px_store_get(REAL_PROXY_F, sr_v)
                            proxy_khach = luu_cu.get("proxy_khach")
                            if isinstance(px_cur_v, dict) and not px_cur_v.get("vpn"):
                                proxy_khach = px_cur_v
                            px_vpn = dict(_vpn.px_cho(sr_v, mk, lan_ip))
                            px_vpn["ngat"] = ngat
                            luu_moi = {"cc": cc, "xoay": xoay, "phut": phut, "ngat": ngat, "mk": mk, "proxy_khach": proxy_khach}
                            stt_px = realtools.real_px_state(sh_v)
                            need_push = not (isinstance(stt_px, dict) and stt_px.get("alive") and px_cur_v == px_vpn)
                            realtools.real_vpn_set(REAL_VPN_F, sr_v, luu_moi)
                            realtools.real_px_store_set(REAL_PROXY_F, sr_v, px_vpn)
                            if need_push:
                                JOBS[j]["msg"] = "Đang áp dụng lên điện thoại…"
                                ok_px, msg_px, _ = realtools.real_px_apply(sh_v, push_v, px_vpn, HOME, CFG)
                                if not ok_px:
                                    raise RuntimeError(_vpn_px_sach(msg_px))
                            may_d = r_d.get("may") or {}
                            ms_d = int(may_d.get("ms") or 0)
                            ten_d = _vpn.ten_chon(may_d, cc) if hasattr(_vpn, "ten_chon") else _vpn.ten_nuoc(may_d.get("cc") or cc)
                            return f"Đã đổi sang IP {ten_d} · {ms_d} ms" if ms_d else f"Đã đổi sang IP {ten_d}"
                        if mode == "doi":
                            JOBS[j]["msg"] = "Đang đổi sang IP mới…"
                            r_x = _vpn.goi(HOME, "POST", "/doi", {"may": sr_v})
                            if not isinstance(r_x, dict) or not r_x.get("ok"):
                                err_x = (_vpn.cau_loi(r_x, mac_dinh="Chưa đổi được IP mới, thử lại sau ít phút.")
                                         if hasattr(_vpn, "cau_loi") else ((r_x or {}).get("loi") or "Chưa đổi được IP mới, thử lại sau."))
                                raise RuntimeError(err_x)
                            may_x = r_x.get("may") or {}
                            ms_x = int(may_x.get("ms") or 0)
                            cc_luu_x = (realtools.real_vpn_get(REAL_VPN_F, sr_v) or {}).get("cc") or ""
                            ten_x = _vpn.ten_chon(may_x, cc_luu_x) if hasattr(_vpn, "ten_chon") else _vpn.ten_nuoc(may_x.get("cc") or cc_luu_x)
                            return f"Đã đổi sang IP {ten_x} · {ms_x} ms" if ms_x else f"Đã đổi sang IP {ten_x}"
                        # mode == "tat"
                        JOBS[j]["msg"] = "Đang tắt Thay đổi IP máy…"
                        luu_cu = realtools.real_vpn_get(REAL_VPN_F, sr_v) or {}
                        try:
                            _vpn.goi(HOME, "POST", "/bo", {"may": sr_v})
                        except Exception:
                            pass
                        realtools.real_vpn_set(REAL_VPN_F, sr_v, None)
                        proxy_khach = luu_cu.get("proxy_khach")
                        if isinstance(proxy_khach, dict) and proxy_khach.get("host"):
                            realtools.real_px_store_set(REAL_PROXY_F, sr_v, proxy_khach)
                            ok_px, msg_px, _ = realtools.real_px_apply(sh_v, push_v, proxy_khach, HOME, CFG)
                            if not ok_px:
                                raise RuntimeError(_vpn_px_sach(msg_px))
                            return "Đã tắt Thay đổi IP máy và khôi phục proxy riêng của máy."
                        realtools.real_px_store_set(REAL_PROXY_F, sr_v, None)
                        ok_px, msg_px, _ = realtools.real_px_apply(sh_v, push_v, None, HOME, CFG)
                        if not ok_px:
                            raise RuntimeError(_vpn_px_sach(msg_px))
                        return "Đã tắt Thay đổi IP máy — máy đi mạng thường."
                    finally:
                        _pxbusy.discard(pid)
                run_job(jid, work_vpn)
                return self.send_json(200, {"job": jid})
            return self.send_json(409, {"error": "Máy chủ chưa cập nhật bản có Thay đổi IP máy — báo admin cập nhật.", "old": True})

        if act == "gfx" and self.command == "GET":           # CHẾ ĐỘ HÌNH (máy MEmu): mượt (DirectX) hay hiện 3D (OpenGL)
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "gfxget", cont], capture_output=True, timeout=60)
            m = re.search(r"GFX=(\w+)", out(r))
            return self.send_json(200, {"mode": m.group(1) if m else "unknown"})
        if act == "gfx" and self.command == "POST":
            mode = str(self.jbody().get("mode") or "")
            if mode not in ("opengl", "directx"): return self.send_json(400, {"error": "Chế độ không hợp lệ."})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            jid = new_job(me["uid"], "Đổi chế độ hình")
            def work(j):
                JOBS[j]["msg"] = "Máy đang khởi động lại với chế độ mới (khoảng 1–2 phút)…"
                r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "render", cont, mode], capture_output=True, timeout=PCTL_LONG)
                if r.returncode: raise RuntimeError("Không đổi được: " + out(r)[-200:])
                return ("Đã chuyển sang MƯỢT." if mode == "directx" else "Đã chuyển sang HIỆN 3D.") if wait_ready(cont, port) else "Đã đổi, đang kết nối lại…"
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        if act == "reboot" and self.command == "POST":
            force = bool(self.jbody().get("force")) and me["admin"]    # admin ÉP khởi động lại: tắt hẳn (máy treo → tắt cưỡng bức) rồi bật
            if p.get("real_device"):                          # 05/12 · B1: máy thật chạy `adb -s SERIAL reboot` + chờ boot_completed, đánh dấu bận
                if force and is_locked(p): return self.send_json(409, {"error": "Máy đang bị khoá — mở khoá trước rồi hãy ép khởi động lại."})
                if pid in _busy: return self.send_json(409, {"error": "Máy đang khởi động lại / đổi cấu hình — đợi xong rồi thử lại."})
                gap = REAL_REBOOT_GAP - (time.time() - _real_reboot_t.get(pid, 0))
                if not me["admin"] and gap > 0:
                    return self.send_json(429, {"error": f"Máy thật vừa khởi động lại — đợi {int(gap // 60) + 1} phút nữa rồi thử lại."})
                _real_reboot_t[pid] = time.time()
                jid = new_job(me["uid"], "Ép khởi động lại" if force else "Khởi động lại")
                _busy.add(pid)
                if realtools: realtools.real_busy_set(REAL_BUSY_F, str(port), "reboot", ttl=REAL_REBOOT_WAIT + 30)
                def work_rb(j):
                    try:
                        return real_reboot_run(port, jid=j, jobs_map=JOBS, force_hard=force)
                    finally:
                        _busy.discard(pid)
                        if realtools: realtools.real_busy_clear(REAL_BUSY_F, str(port))
                run_job(jid, work_rb)
                return self.send_json(200, {"job": jid})
            if not cont: return self.send_json(409, {"error": "Không xác định được máy."})
            if force and is_locked(p): return self.send_json(409, {"error": "Máy đang bị khoá — mở khoá trước rồi hãy ép khởi động lại."})
            if force and pid in _busy: return self.send_json(409, {"error": "Máy đang khởi động lại / đổi cấu hình — đợi xong rồi thử lại."})
            jid = new_job(me["uid"], "Ép khởi động lại" if force else "Khởi động lại")
            if force: _busy.add(pid)                                  # giữ chỗ ngay: bấm 2 lần liền không chạy chồng
            def work(j):
                if not force:
                    r = subprocess.run(["python3", os.path.join(HOME, "phonectl.py"), "restart", cont], capture_output=True, timeout=PCTL_LONG)
                    if r.returncode: raise RuntimeError("Không khởi động lại được: " + out(r)[-200:])
                    JOBS[j]["msg"] = "Đang khởi động Android (1–3 phút)…"
                    return "Máy đã khởi động lại xong." if wait_ready(cont, port) else "Máy đã khởi động, đang kết nối lại…"
                try:
                    JOBS[j]["msg"] = "Đang tắt hẳn máy (máy treo thì tắt cưỡng bức)…"
                    cmd = ["python3", os.path.join(HOME, "phonectl.py"), "restart", cont]
                    r = subprocess.run(cmd + ["--force"], capture_output=True, timeout=PCTL_LONG)
                    if r.returncode == 2 and b"--force" in (r.stderr or b""):     # phonectl cũ chưa có --force → khởi động lại thường
                        r = subprocess.run(cmd, capture_output=True, timeout=PCTL_LONG)
                    if r.returncode: raise RuntimeError("Không ép khởi động lại được: " + out(r)[-300:])
                    hard = "cưỡng bức" in out(r)
                    JOBS[j]["msg"] = "Đang khởi động Android (1–3 phút)…"
                    if not wait_ready(cont, port): return "Máy đã bật lại, đang kết nối…" + (" (máy treo — đã tắt cưỡng bức)" if hard else "")
                    return "Đã ép khởi động lại xong" + (" (máy treo — đã tắt cưỡng bức)." if hard else ".")
                finally:
                    _busy.discard(pid)
            run_job(jid, work)
            return self.send_json(200, {"job": jid})

        return self.send_json(404, {"error": "Không có chức năng này."})

    # ---------- Cổng bảo vệ trước ws-scrcpy ----------
    def proxy(self):
        try:
            self._proxy()
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:
            log("proxy lỗi:", repr(e))
            try: self.deny(502, "Trình điều khiển tạm thời không phản hồi.")
            except Exception: pass

    def _proxy(self):
        auth = self.cookie_auth()
        u = urllib.parse.urlparse(self.path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
        if (self.headers.get("Upgrade") or "").lower() == "websocket":
            origin = self.headers.get("Origin", "")
            if origin and origin not in SELF_ORIGINS: return self.deny(403, "Nguồn không được phép.")
            if not auth: return self.deny(401, "Hãy mở máy từ app hoặc trang web.")
            if not auth.get("a"):
                if maint().get("maint"): return self.deny(503, "Đang bảo trì.")
                if q.get("action") != "proxy-adb" or q.get("remote") != "tcp:8886": return self.deny(403, "Không được phép.")
                m = re.match(r"^127\.0\.0\.1:(\d{4,5})$", q.get("udid", ""))
                if not m or auth.get("u") not in port_owners(int(m.group(1))): return self.deny(403, "Đây không phải máy của bạn.")
            m2 = re.match(r"^127\.0\.0\.1:(\d{4,5})$", q.get("udid", ""))
            viewer = re.sub(r"[^\w-]", "", q.get("cpv", ""))[:40]
            key = (int(m2.group(1)) if m2 and q.get("action") == "proxy-adb" else None)
            return self.pipe_ws(key if key and viewer and not auth.get("a") else None, viewer, live=key,
                                uid=None if auth.get("a") or not key else auth.get("u"))
        if self.command not in ("GET", "HEAD") and not (auth and auth.get("a")):
            return self.deny(403, "Không được phép.")
        return self.pipe_http()

    def pipe_http(self):
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(n) if n else None
        hdr = {k: v for k, v in self.headers.items() if k.lower() not in HOP | {"cookie", "host", "content-length", "accept-encoding", "if-none-match", "if-modified-since"}}
        hdr["Host"] = "%s:%d" % UPSTREAM
        c = http.client.HTTPConnection(*UPSTREAM, timeout=60)
        c.request(self.command, self.path, body=data, headers=hdr)
        r = c.getresponse()
        body = r.read()
        c.close()
        self.send_response(r.status, r.reason)
        html = "text/html" in (r.getheader("Content-Type") or "")
        for k, v in r.getheaders():
            if k.lower() not in HOP | {"content-length"} and not (html and k.lower() in ("cache-control", "etag", "last-modified")): self.send_header(k, v)
        if html:
            self.send_header("Content-Security-Policy", "frame-ancestors " + " ".join(sorted(ORIGINS | SELF_ORIGINS)))
            self.send_header("Cache-Control", "no-store")
            if r.status == 200:
                m = re.search(rb"<head[^>]*>", body, re.I)
                body = (body[:m.end()] + INJECT_TAG + body[m.end():]) if m else (INJECT_TAG + body)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD": self.wfile.write(body)

    def pipe_ws(self, port=None, viewer="", live=None, uid=None):
        if live:
            with VLOCK: LIVE[live] = LIVE.get(live, 0) + 1
        up = socket.create_connection(UPSTREAM, timeout=10)
        me = {"viewer": viewer, "close": None}
        if port:                                  # mỗi máy chỉ 1 nơi xem (khách): nơi mở sau thay nơi cũ → không giành luồng hình
            with VLOCK:
                old = VIEWERS.get(port)
                VIEWERS[port] = me
            if old and old["viewer"] != viewer and old["close"]:
                try: old["close"]()
                except Exception: pass
        for s_ in (up, self.connection):          # gửi ngay từng gói nhỏ (chạm, phím) — không chờ gom
            try: s_.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            except OSError: pass
        lines = [f"{self.command} {self.path} HTTP/1.1"]
        for k, v in self.headers.items():
            if k.lower() == "cookie": continue
            lines.append(f"{k}: {'%s:%d' % UPSTREAM if k.lower() == 'host' else v}")
        up.sendall(("\r\n".join(lines) + "\r\n\r\n").encode("latin-1"))
        up.settimeout(None)
        cli = self.connection
        cli.settimeout(None)
        self.close_connection = True

        def kick():
            for s_ in (up, cli):
                try: s_.shutdown(socket.SHUT_RDWR)
                except Exception: pass
        me["close"] = kick

        if uid and live:                          # phiên đang mở: chủ máy TẮT CHIA SẺ / chuyển máy / admin khoá máy → ngắt (≤ ~40 giây)
            def guard():
                while not me.get("done"):
                    time.sleep(REAUTH_S)
                    if me.get("done"): break
                    try: ok = uid in port_owners(live)
                    except Exception: ok = True       # Supabase lỗi mạng → không ngắt oan
                    if not ok:
                        log(f"ngắt phiên web {str(uid)[:8]} cổng {live}: hết quyền (tắt chia sẻ / chuyển máy / khoá máy)")
                        kick(); break
            threading.Thread(target=guard, daemon=True).start()

        def client_to_up():
            try:
                while True:
                    d = self.rfile.read1(262144)
                    if not d: break
                    up.sendall(d)
            except Exception:
                pass
            finally:
                try: up.shutdown(socket.SHUT_WR)
                except Exception: pass

        t = threading.Thread(target=client_to_up, daemon=True)
        t.start()
        try:
            while True:
                d = up.recv(262144)
                if not d: break
                cli.sendall(d)
        except Exception:
            pass
        finally:
            me["done"] = True
            try: up.close()
            except Exception: pass
            try: cli.shutdown(socket.SHUT_RDWR)
            except Exception: pass
            with VLOCK:
                if port and VIEWERS.get(port) is me: VIEWERS.pop(port, None)
                if live:
                    LIVE[live] = LIVE.get(live, 1) - 1
                    if LIVE[live] <= 0: LIVE.pop(live, None)
        t.join(timeout=3)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    for f in os.listdir(UP_DIR):          # dọn file tải dở từ lần chạy trước
        try: os.remove(os.path.join(UP_DIR, f))
        except OSError: pass
    log(f"cpapi bản 10/12j chạy ở {LISTEN[0]}:{LISTEN[1]} → bảo vệ ws-scrcpy {UPSTREAM[1]}, trang chủ {SELF_ORIGIN}" + (f", đường thẳng {FAST_ORIGIN}" if FAST_ORIGIN else "")
        + f" · khởi động lại / đổi cấu hình chờ tối đa {PCTL_LONG // 60} phút")
    Server(LISTEN, H).serve_forever()

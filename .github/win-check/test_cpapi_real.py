# -*- coding: utf-8 -*-
"""28/11e · 📱 BLUEREAL — công cụ máy (cpapi) với điện thoại THẬT cắm USB (SQL v70: cloud_phones.real_device → real_devices.serial / node).
   Thử bằng đồ giả (không cần Windows / điện thoại): Supabase giả + adb giả, chạy máy chủ cpapi thật ở cổng ngẫu nhiên.
   1. đơn máy thật cắm ở máy chủ này → mọi lệnh adb đi theo số máy USB (adb -s <serial>), không "adb connect", không cổng 127.0.0.1
   2. phím / gõ chữ / mở link / chụp màn / ứng dụng / cài APK dùng được · Root, Proxy, xoay, tab cửa sổ, clone, GPS, kho app, khởi động lại → báo rõ
   3. máy thật gắn máy chủ KHÁC → không đụng (máy chưa chạy) · máy của người khác → không thấy · ĐT đám mây thường vẫn như cũ
   Chạy: python3 .github/win-check/test_cpapi_real.py"""
import importlib.util, json, os, sys, tempfile, threading, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:900], flush=True)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


home = tempfile.mkdtemp(prefix="cb_real_")
open(os.path.join(home, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
os.environ["HOME"] = home; os.environ["CB_HOME"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
os.makedirs(os.path.join(home, "redroid"), exist_ok=True)      # 30/11e: cpapi chỉ đụng máy có tên trong danh sách máy của máy chủ này
PJ = os.path.join(home, "redroid", "phones.json")
json.dump({"phones": [{"name": "cp_abc", "port": 16384}, {"name": "cp_doicong", "port": 16416}]}, open(PJ, "w"))
cp = load("cpapi_real", "cpapi.py")

OWNER, OTHER, ADMIN, SHARED = (
    "33333333-3333-4333-8333-333333333333",
    "44444444-4444-4444-8444-444444444444",
    "55555555-5555-4555-8555-555555555555",
    "66666666-6666-4666-8666-666666666666",
)
REAL, REAL_FAR, CLOUD = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002", "aaaaaaaa-0000-4000-8000-000000000003"
ELSE_, STALE, MAKING = "aaaaaaaa-0000-4000-8000-000000000004", "aaaaaaaa-0000-4000-8000-000000000005", "aaaaaaaa-0000-4000-8000-000000000006"
DEV, DEV_FAR = "dddddddd-0000-4000-8000-000000000001", "dddddddd-0000-4000-8000-000000000002"
PHONES = {
    REAL: {"id": REAL, "user_id": OWNER, "name": "Galaxy S10", "ram": 8, "cpu": 8, "res": "1440x3040", "status": "active", "node": "win-a",
           "container": "real_dddddddd", "port": None, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": DEV, "real_model": "s10"},
    REAL_FAR: {"id": REAL_FAR, "user_id": OWNER, "name": "Galaxy S9", "ram": 4, "cpu": 8, "res": "1440x2960", "status": "active", "node": "win-a",
               "container": "real_dddddddf", "port": None, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": DEV_FAR, "real_model": "s9"},
    CLOUD: {"id": CLOUD, "user_id": OWNER, "name": "Máy 4GB", "ram": 4, "cpu": 4, "res": "720x1280", "status": "active", "node": "win-a",
            "container": "cp_abc", "port": 16384, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": None},
    # 30/11e: web ghi máy này ở máy chủ win-a (đúng tên máy chủ) nhưng máy KHÔNG nằm ở đây — cổng 5567 ở đây là máy của khách khác
    ELSE_: {"id": ELSE_, "user_id": OWNER, "name": "Máy ở máy chủ trùng tên", "ram": 4, "cpu": 4, "res": "720x1280", "status": "active", "node": "win-a",
            "container": "cp_noikhac", "port": 16384, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": None},
    STALE: {"id": STALE, "user_id": OWNER, "name": "Máy đổi cổng", "ram": 4, "cpu": 4, "res": "720x1280", "status": "active", "node": "win-a",
            "container": "cp_doicong", "port": 16384, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": None},
    MAKING: {"id": MAKING, "user_id": OWNER, "name": "Máy đang tạo", "ram": 4, "cpu": 4, "res": "720x1280", "status": "creating", "node": "win-a",
             "container": "cp_dangtao", "port": 16384, "expires_at": "2030-01-01T00:00:00+00:00", "locked": False, "real_device": None},
}
DEVICES = {DEV: {"serial": "R58M12ABCDE", "node": "win-a"}, DEV_FAR: {"serial": "R58M99ZZZZZ", "node": "win-b"}}
GETS = []


SETTINGS_DATA = {}


def fake_sb_get(path, token=None):
    GETS.append(path)
    if path.startswith("/rest/v1/settings?id=eq.1"):
        return [{"data": dict(SETTINGS_DATA)}]
    if path.startswith("/rest/v1/cloud_phones?id=eq."):
        pid = path.split("id=eq.", 1)[1].split("&", 1)[0]
        p = PHONES.get(pid)
        return [dict(p)] if p else []
    if path.startswith("/rest/v1/cloud_phones?port=eq."):
        pt = int(path.split("port=eq.", 1)[1].split("&", 1)[0])
        return [dict(p) for p in PHONES.values() if p.get("port") == pt and p.get("status") == "active"]
    if path.startswith("/rest/v1/cloud_phones?status=eq.active"):
        return [dict(p) for p in PHONES.values() if p.get("status") == "active"]
    if path.startswith("/rest/v1/real_devices?id=eq."):
        rid = path.split("id=eq.", 1)[1].split("&", 1)[0]
        d = DEVICES.get(rid)
        return [dict(d)] if d else []
    return []


TOK = {
    "t-owner": {"uid": OWNER, "admin": False},
    "t-other": {"uid": OTHER, "admin": False},
    "t-admin": {"uid": ADMIN, "admin": True},
    "t-shared": {"uid": SHARED, "admin": False},
}
PATCHES = []
cp.whoami = lambda t: TOK.get(t)
cp.sb_get = fake_sb_get
cp.sb_patch = lambda path, body: PATCHES.append((path, dict(body)))
cp.share_users = lambda pid: {SHARED} if pid == REAL else set()
cp.maint = lambda: {}
cp.log = lambda *a: None
cp.REAL_REBOOT_POLL = 0.01
cp.REAL_REBOOT_WAIT = 2
RUNS = []
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


class _R:
    def __init__(self, out=b"", code=0, err=b""): self.stdout, self.stderr, self.returncode = out, err, code


ROT = [0]


def fake_run(cmd, *a, **k):
    RUNS.append([str(x) for x in cmd])
    s = " ".join(str(x) for x in cmd)
    if "user_rotation 1" in s: ROT[0] = 1
    elif "user_rotation 0" in s: ROT[0] = 0
    if "get-state" in s: return _R(b"device\n")
    if "sys.boot_completed" in s: return _R(b"1\n")
    if "ro.build.version.sdk" in s and "#S" not in s: return _R(b"31\n")
    if "ro.product.cpu.abi" in s: return _R(b"arm64-v8a\n")
    if "ro.product.model" in s: return _R(b"SM-G973F\n")
    if "pm create-user" in s: return _R(b"LIMIT1 Error: couldn't create User.\nDONE0\n")
    if "pm list packages -3 -d" in s: return _R(b"package:com.microsoft.office.excel\n")      # 20/12r1: app cài kèm đã ẩn
    if "pm list packages -U -3" in s: return _R(b"package:com.roblox.client uid:10123\npackage:com.zing.zalo uid:10124\npackage:com.microsoft.office.excel uid:10125\n")
    if "pm list packages -U" in s: return _R(b"package:android uid:1000\npackage:com.android.chrome uid:10050\npackage:com.topjohnwu.magisk uid:10099\npackage:vn.cloudblue.launcher uid:10100\npackage:com.roblox.client uid:10123\npackage:com.zing.zalo uid:10124\n")
    if "phonectl.py" in s and "rootcfg" in s and "--get" in s:
        return _R('ROOTCFG {"on":false,"apps":[],"running":true,"selinux":"Permissive","asked":[],"installed":["com.termux"],"online":true,"su":true}\n', 0, "")
    if "pm list packages -3" in s: return _R(b"package:com.roblox.client\npackage:com.zing.zalo\n")
    if "pm list packages" in s: return _R(b"package:com.roblox.client\npackage:com.zing.zalo\n")
    if "exec-out screencap -p" in s: return _R(PNG)
    if "exec-out screencap" in s: return _R(b"", 1)
    if "mInputShown" in s: return _R(b"mInputShown=true\n")
    if "wm size; wm density" in s: return _R(b"Physical size: 1440x3040\nPhysical density: 560\nCBD=null\n")
    if "wm size" in s and "wm size " not in s: return _R(b"Physical size: 1440x3040\n")
    if "com.google.android.gsf.gservices" in s: return _R(b"Row: 0 name=android_id, value=1234567890123456\n")
    if "cmd location providers" in s and "DONE" in s: return _R(b"DONE\n")
    if "pm list users" in s: return _R(b"Users:\n  UserInfo{0:Owner:c13} running\n")
    if "#S" in s and "#D" in s:
        wh = "3040x1440" if ROT[0] else "1440x3040"
        b2 = "[0,0][3040,1440]" if ROT[0] else "[0,0][1440,3040]"
        return _R(f"31\n#S\nRootTask id=1 bounds={b2} displayId=0\n  taskId=10: com.roblox.client/.Main bounds={b2} visible=true userId=0 mode=fullscreen\n#D\nDisplay 0 init={wh} 560dpi cur={wh} app={wh} rng=1440x1440-3040x3040\n#W\n#F\n0\n#R\n0\n0\n".encode())
    if "su -c id" in s: return _R(b"uid=0(root) gid=0(root)\n")
    if "getenforce" in s: return _R(b"Enforcing\n")
    if "SELECT value FROM settings WHERE key='root_access'" in s: return _R(b"value=2\n")
    if "SELECT uid FROM policies" in s: return _R(b"")
    if "cbproxy up" in s: return _R(b'{"ok":true,"state":{"mode":"proxy","kind":"socks5","ip":"1.2.3.4","ms":45}}\nPX_END\n')
    if "cbproxy down" in s or "iptables -t nat -D OUTPUT -j CBPX" in s: return _R(b"PX_END\n")
    if "cat /data/local/tmp/cbproxy.json" in s: return _R(b"\nNOW=1700000000\n")
    if " install " in s or "install-multiple" in s: return _R(b"Success\n")
    return _R(b"ok\n")


cp.subprocess.run = fake_run
srv = cp.Server(("127.0.0.1", 0), cp.H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
BASE = f"http://127.0.0.1:{srv.server_address[1]}/cpapi/"


def call(path, tok="t-owner", body=None, method=None, raw=False):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            b = r.read()
            return r.status, (b if raw else json.loads(b or b"{}"))
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")


def adb_calls(): return [c for c in RUNS if "adb" in c]


print("1. bản cpapi + đồ phụ")
ck("CPAPI_VER 28/11f · dòng khởi động khớp", cp.CPAPI_VER == "10/12j" and b"cpapi b\xe1\xba\xa3n 10/12j ch\xe1\xba\xa1y" in open(os.path.join(ROOT, "cpapi.py"), "rb").read())
s1 = cp.RealSerial("R58M12ABCDE")
ck("port_key(): cổng máy ảo → số · số máy USB → giữ nguyên chuỗi (khoá bảng nhớ)", cp.port_key(16384) == 16384 and cp.port_key("16384") == 16384 and cp.port_key(s1) == "R58M12ABCDE")
ck("is_memu(): cổng ≥ 21500 là MEmu · máy thật không bao giờ là MEmu", cp.is_memu(21503) and not cp.is_memu(16384) and not cp.is_memu(s1))
RUNS.clear(); cp.adb(s1, ["shell", "echo hi"])
ck("adb(máy thật) → adb -s <số máy USB>, không cổng 127.0.0.1", RUNS and RUNS[-1][-4:] == ["-s", "R58M12ABCDE", "shell", "echo hi"] and not any("127.0.0.1" in x for x in RUNS[-1]), RUNS)
RUNS.clear()
_old = cp.subprocess.run
cp.subprocess.run = lambda cmd, *a, **k: (RUNS.append([str(x) for x in cmd]), _R(b"", 1, b"error: device 'R58M12ABCDE' not found"))[1]
cp.adb(s1, ["get-state"])
ck("máy thật mất kết nối → KHÔNG chạy 'adb connect' (chỉ dành cho máy ảo qua mạng)", len(RUNS) == 1 and "connect" not in RUNS[0], RUNS)
cp.subprocess.run = _old

print("2. máy thật cắm ở máy chủ này")
RUNS.clear()
c, j = call(REAL + "/info", method="GET")
ck("info: đang chạy, online (adb get-state theo số máy USB), có cờ real", c == 200 and j.get("online") is True and j.get("real") is True
   and any("R58M12ABCDE" in x and "get-state" in x for x in [" ".join(r) for r in adb_calls()]), (c, j, RUNS))
RUNS.clear(); c, j = call(REAL + "/key", body={"code": 4})
ck("phím Quay lại → input keyevent 4 trên đúng máy", c == 200 and any("R58M12ABCDE" in " ".join(r) and "input keyevent 4" in " ".join(r) for r in RUNS), (c, j, RUNS))
RUNS.clear(); c, j = call(REAL + "/text", body={"text": "hello world"})
ck("gõ chữ không dấu → input text", c == 200 and any("input text" in " ".join(r) and "R58M12ABCDE" in " ".join(r) for r in RUNS), (c, j, RUNS))
RUNS.clear(); c, j = call(REAL + "/url", body={"url": "https://example.com/a"})
ck("mở link trong máy", c == 200 and any("android.intent.action.VIEW" in " ".join(r) and "R58M12ABCDE" in " ".join(r) for r in RUNS), (c, j))
c, j = call(REAL + "/apps", method="GET")
ck("danh sách ứng dụng", c == 200 and j.get("apps") == ["com.roblox.client", "com.zing.zalo"], (c, j))
RUNS.clear(); c, j = call(REAL + "/stop", body={"pkg": "com.roblox.client"})
ck("dừng app", c == 200 and any("am force-stop com.roblox.client" in " ".join(r) for r in RUNS), (c, j))
c, img = call(REAL + "/shot?fresh=1", method="GET", raw=True)
ck("chụp màn hình (PNG) — nhớ ảnh theo số máy USB, không lỗi int(port)", c == 200 and isinstance(img, bytes) and img.startswith(b"\x89PNG")
   and any(isinstance(k, tuple) and k[0] == "R58M12ABCDE" for k in cp.SHOTS), (c, list(cp.SHOTS)[:3]))
RUNS.clear(); c, j = call(REAL + "/ime", method="GET")
ck("06/12 · máy thật: /ime trả 404 (app thôi tự bật bàn phím thứ 2 — dùng bàn phím Samsung trong hình), không chạy lệnh nào trên máy",
   c == 404 and j.get("own_keyboard") is True and not RUNS, (c, j, RUNS[:2]))
# 05/12 · B1: chỉ còn gfx bị chặn 400 real:true; mọi act khác ở B1 đều mở cho máy thật
import time as _t, zipfile as _zf

def wait_job(jid, tok="t-owner", limit=5.0):
    t0 = _t.time()
    while _t.time() - t0 < limit:
        _, jj = call("job?id=" + jid, tok=tok, method="GET")
        if jj.get("state") in ("done", "error"): return jj
        _t.sleep(0.02)
    return {}

RUNS.clear(); c, j = call(REAL + "/gfx", method="GET")
ck("gfx GET trên máy thật vẫn 400 real:true + giải thích GPU thật", c == 400 and j.get("real") is True and "GPU thật" in j.get("error", "") and not adb_calls(), (c, j))
RUNS.clear(); c, j = call(REAL + "/gfx", method="POST", body={"mode": "opengl"})
ck("gfx POST trên máy thật vẫn 400 real:true", c == 400 and j.get("real") is True and not adb_calls(), (c, j))

# Kiểm tất cả act ở B1 KHÔNG còn 400 real:true
opened_bad = {}
for act, method, body, tok in (
    ("rotate", "POST", {"to": "land"}, "t-owner"),
    ("density", "GET", None, "t-owner"),
    ("density", "POST", {"sw": 420}, "t-owner"),
    ("gsf", "GET", None, "t-owner"),
    ("gfix", "POST", {}, "t-owner"),
    ("store", "GET", None, "t-owner"),
    ("gps", "POST", {"lat": 21.0285, "lng": 105.8542}, "t-owner"),
    ("gps", "POST", {"off": True}, "t-owner"),
    ("clone", "GET", None, "t-owner"),
    ("win", "GET", None, "t-owner"),
    ("display", "POST", {"res": "1080x2280", "fps": 60}, "t-owner"),
    ("root", "POST", {}, "t-owner"),
    ("rootcfg", "GET", None, "t-admin"),
    ("proxy", "GET", None, "t-owner"),
    ("reboot", "POST", {}, "t-owner"),
):
    c, j = call(REAL + "/" + act, tok=tok, body=body, method=method)
    if c == 400 and j.get("real") is True:
        opened_bad[f"{method} {act}"] = (c, j)
    if isinstance(j, dict) and j.get("job"):
        wait_job(j["job"], tok=tok)
ck("05/12 · mọi act ở B1 trên máy thật KHÔNG còn 400 real:true", not opened_bad, opened_bad)

# 05/12 (chủ shop chốt): khách MẶC ĐỊNH được bật root trên máy thật — settings chưa đặt → 200
SETTINGS_DATA.clear()
cp._real_root_cache["t"] = 0.0; cp._real_root_cache["v"] = False
c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · settings.real_root_apps CHƯA đặt → khách GET rootcfg máy thật 200 (mặc định cho phép)",
   c == 200 and j.get("su") == "magisk" and cp._real_root_cache["v"] is True, (c, j, cp._real_root_cache))
for _v in ("", None):
    SETTINGS_DATA["real_root_apps"] = _v
    cp._real_root_cache["t"] = 0.0
    ck(f"05/12 · real_root_apps={_v!r} → coi như chưa đặt → cho phép", cp.real_root_apps_on() is True, cp._real_root_cache)

# admin tắt rõ trên web → khách 403 (không chạy adb); mọi kiểu giá trị tắt
for _off in ("false", False, 0, "0", "off", "OFF"):
    SETTINGS_DATA["real_root_apps"] = _off
    cp._real_root_cache["t"] = 0.0
    ck(f"05/12 · real_root_apps={_off!r} → chặn khách", cp.real_root_apps_on() is False, cp._real_root_cache)
SETTINGS_DATA["real_root_apps"] = "false"
cp._real_root_cache["t"] = 0.0
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("rootcfg GET máy thật với khách thường (admin đã tắt) → 403 + không chạy adb",
   c == 403 and "tạm chặn quyền root" in j.get("error", "").lower() and not adb_calls(), (c, j, RUNS))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="POST", body={"on": True, "apps": ["com.roblox.client"]})
ck("rootcfg POST máy thật với khách thường (admin đã tắt) → 403 + không chạy adb",
   c == 403 and not adb_calls(), (c, j, RUNS))
# REAL_ROOT_APPS=1 trong conf ép cho phép dù web tắt
cp.REAL_ROOT_APPS = True
ck("05/12 · REAL_ROOT_APPS=1 (conf) ép cho phép dù web tắt", cp.real_root_apps_on() is True)
cp.REAL_ROOT_APPS = False

# 05/12 · E: bật settings.real_root_apps="true" → khách được dùng rootcfg + cache 60s + lỗi mạng giữ giá trị cũ + admin luôn được
SETTINGS_DATA["real_root_apps"] = "true"
cp._real_root_cache["t"] = 0.0; cp._real_root_cache["v"] = False
s_before = len([g for g in GETS if "settings?id=eq.1" in g])
c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · E: real_root_apps='true' → khách GET rootcfg máy thật được 200", c == 200 and j.get("su") == "magisk", (c, j))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="POST", body={"on": True, "apps": ["com.roblox.client"]})
jr = wait_job(j.get("job", ""), tok="t-owner") if c == 200 else {}
s_after = len([g for g in GETS if "settings?id=eq.1" in g])
ck("05/12 · E: real_root_apps='true' → khách POST rootcfg máy thật 200 + job done + cache 60s (gọi 2 lần chỉ đọc 1 lần)",
   c == 200 and jr.get("state") == "done" and (s_after - s_before) == 1, (c, j, jr, s_after - s_before))
# lỗi mạng khi hết hạn cache → giữ giá trị cũ (True)
cp._real_root_cache["t"] = 0.0
_sb_orig = cp.sb_get
def _sb_fail_settings(path, token=None):
    if "settings?id=eq.1" in path: raise OSError("mất mạng settings")
    return _sb_orig(path, token)
cp.sb_get = _sb_fail_settings
c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
cp.sb_get = _sb_orig
ck("05/12 · E: sb_get settings lỗi mạng → giữ giá trị cũ (True → vẫn 200)", c == 200 and cp._real_root_cache["v"] is True, (c, j, cp._real_root_cache))
# tắt lại settings → khách về 403, admin vẫn luôn được 200
SETTINGS_DATA["real_root_apps"] = "false"
cp._real_root_cache["t"] = 0.0
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · E: tắt real_root_apps='false' → khách quay lại 403 (không chạy adb)", c == 403 and not adb_calls(), (c, j))
c, j = call(REAL + "/rootcfg", tok="t-admin", method="GET")
ck("05/12 · E: admin luôn được dùng rootcfg dù settings tắt", c == 200 and j.get("su") == "magisk", (c, j))

# rootcfg với admin → 200 GET cùng định dạng + POST bật / tắt Magisk
c, j = call(REAL + "/rootcfg", tok="t-admin", method="GET")
ck("rootcfg GET máy thật (admin) → cùng định dạng (on/apps/running/installed/su)", c == 200 and j.get("su") == "magisk" and (j.get("installed") or []) == ["com.roblox.client", "com.zing.zalo"], (c, j))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-admin", method="POST", body={"on": True, "apps": ["com.roblox.client"]})
jr = wait_job(j.get("job", ""), tok="t-admin") if c == 200 else {}
all_s = "\n".join(" ".join(r) for r in RUNS)
ck("rootcfg POST bật (admin) → root_access=3, su_auto_response=1, policies uid 10123 policy=2",
   jr.get("state") == "done" and "'root_access',3" in all_s and "'su_auto_response',1" in all_s and "VALUES(10123,2,0,1,0)" in all_s and "phonectl" not in all_s, (jr, all_s))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-admin", method="POST", body={"on": False, "apps": []})
jr = wait_job(j.get("job", ""), tok="t-admin") if c == 200 else {}
all_s = "\n".join(" ".join(r) for r in RUNS)
ck("rootcfg POST tắt (admin) → DELETE policies uid>=10000 + root_access=2",
   jr.get("state") == "done" and "DELETE FROM policies WHERE uid >= 10000" in all_s and "'root_access',2" in all_s, (jr, all_s))

# 05/12 · F: root toàn máy trên máy thật (GET có 'all', POST {on:true, all:true} bật cờ + prefs, POST {on:false} tắt cờ, chặn 403, máy ảo không có 'all')
SETTINGS_DATA["real_root_apps"] = "true"
cp._real_root_cache["t"] = 0.0
c, j = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · F: GET rootcfg máy thật có khoá 'all' (mặc định False)", c == 200 and "all" in j and j["all"] is False, (c, j))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="POST", body={"on": True, "all": True, "apps": []})
jr = wait_job(j.get("job", ""), tok="t-owner") if c == 200 else {}
all_s = "\n".join(" ".join(r) for r in RUNS)
c2, j2 = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · F: POST {on:true, all:true} → all_apps=True (su_auto_response=2, prefs XML, uid hệ thống >=10000) + cờ bật + GET all=True",
   c == 200 and jr.get("state") == "done" and "root toàn máy" in jr.get("msg", "")
   and "'su_auto_response',2" in all_s and "VALUES(10050,2,0,1,0)" in all_s and "VALUES(10099," not in all_s
   and "com.topjohnwu.magisk_preferences.xml" in all_s
   and cp.realtools.real_rootall_get(cp.REAL_ROOTALL_F, "R58M12ABCDE") is True
   and c2 == 200 and j2.get("all") is True, (c, jr, j2, all_s))
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="POST", body={"on": False, "apps": []})
jr = wait_job(j.get("job", ""), tok="t-owner") if c == 200 else {}
c3, j3 = call(REAL + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · F: POST {on:false} → tắt cờ root toàn máy + GET all=False",
   c == 200 and jr.get("state") == "done"
   and cp.realtools.real_rootall_get(cp.REAL_ROOTALL_F, "R58M12ABCDE") is False
   and c3 == 200 and j3.get("all") is False, (c, jr, j3))
SETTINGS_DATA["real_root_apps"] = "false"
cp._real_root_cache["t"] = 0.0
RUNS.clear(); c, j = call(REAL + "/rootcfg", tok="t-owner", method="POST", body={"on": True, "all": True, "apps": []})
ck("05/12 · F: chủ shop chặn (real_root_apps='false') → 403 kể cả {on:true, all:true} (không chạy adb)",
   c == 403 and not adb_calls(), (c, j, RUNS))
c_v, j_v = call(CLOUD + "/rootcfg", tok="t-owner", method="GET")
ck("05/12 · F: máy ảo GET rootcfg KHÔNG có khoá 'all'", c_v == 200 and "all" not in j_v, (c_v, j_v))

# root POST → chỉ kiểm su -c id
RUNS.clear(); c, j = call(REAL + "/root", tok="t-owner", method="POST", body={})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("root POST máy thật chỉ kiểm su -c id → ✅ Máy thật đã root (Magisk)", jr.get("state") == "done" and "Máy thật đã root (Magisk)" in jr.get("msg", "") and not any("phonectl" in " ".join(r) for r in RUNS), (jr, RUNS))

# proxy với người được chia sẻ → 403 · chủ máy dùng cbproxy-arm64 theo SERIAL
c, j = call(REAL + "/proxy", tok="t-shared", method="GET")
ck("proxy GET máy thật với người được chia sẻ → 403", c == 403, (c, j))
c, j = call(REAL + "/proxy", tok="t-shared", method="POST", body={"do": "set", "url": "1.2.3.4:8080"})
ck("proxy POST máy thật với người được chia sẻ → 403", c == 403, (c, j))
RUNS.clear()
c, j = call(REAL + "/proxy", tok="t-owner", method="POST", body={"do": "set", "url": "1.2.3.4:8080:u:p", "kind": "socks5"})
jr = wait_job(j.get("job", "")) if c == 200 else {}
all_s = "\n".join(" ".join(r) for r in RUNS)
ck("proxy POST set máy thật dùng cbproxy-arm64 theo SERIAL (không gọi phonectl)",
   jr.get("state") == "done" and "cbproxy-arm64" in all_s and "R58M12ABCDE" in all_s and "phonectl" not in all_s, (jr, all_s))

# store trên máy thật dùng adb install / install-multiple, KHÔNG gọi docker
pre = cp.pre_dir()
open(os.path.join(pre, "demo.apk"), "wb").write(b"PK\x03\x04dummy")
with _zf.ZipFile(os.path.join(pre, "bundle.apks"), "w") as zf:
    zf.writestr("base.apk", b"a")
    zf.writestr("split_arm64.apk", b"b")
no_docker_stage = lambda rs: not any(r[:2] == ["docker", "cp"] or (r[:2] == ["docker", "exec"] and "adb" not in r) for r in rs)
RUNS.clear()
c, j = call(REAL + "/store", tok="t-owner", method="POST", body={"name": "demo.apk"})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("store máy thật (.apk) dùng adb -s SERIAL install thẳng từ tệp máy chủ, KHÔNG docker cp/rm",
   jr.get("state") == "done" and any("install" in r and "R58M12ABCDE" in r and "demo.apk" in r[-1] for r in RUNS) and no_docker_stage(RUNS), (jr, RUNS))
RUNS.clear()
c, j = call(REAL + "/store", tok="t-owner", method="POST", body={"name": "bundle.apks"})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("store máy thật (.apks nhiều tệp) dùng adb -s SERIAL install-multiple, KHÔNG docker cp/rm",
   jr.get("state") == "done" and any("install-multiple" in r and "R58M12ABCDE" in r for r in RUNS) and no_docker_stage(RUNS), (jr, RUNS))
# 05/12 · E: store {id:"termux"} trên máy thật chạy qua realtools.install_pkg_direct (adb install -r -g, không docker cp)
kd = cp.kho_dir()
tfp = os.path.join(kd, "termux-0.118.1-arm64-v8a.apk")
open(tfp, "wb").write(b"PK\x03\x04termux")
json.dump({"file": "termux-0.118.1-arm64-v8a.apk", "ver": "v0.118.1", "abi": "arm64-v8a", "checked": _t.time()},
          open(os.path.join(kd, "termux.json"), "w", encoding="utf-8"))
RUNS.clear()
c, j = call(REAL + "/store", tok="t-owner", method="POST", body={"id": "termux"})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("05/12 · E: store máy thật {id:'termux'} cài thẳng bằng adb -s SERIAL install -r -g, KHÔNG docker cp/rm",
   c == 200 and jr.get("state") == "done" and any("install" in r and "R58M12ABCDE" in r and "termux-0.118.1-arm64-v8a.apk" in r[-1] for r in RUNS) and no_docker_stage(RUNS), (c, j, jr, RUNS))

# clone bị Samsung chặn → báo lỗi rõ, không gọi docker exec cont
RUNS.clear()
c, j = call(REAL + "/clone", tok="t-owner", method="POST", body={"pkg": "com.roblox.client", "n": 1})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("clone máy thật bị chặn → báo lỗi rõ về Samsung/Knox, KHÔNG gọi docker exec cont",
   jr.get("state") == "error" and "Samsung" in jr.get("msg", "") and no_docker_stage(RUNS), (jr, RUNS))

# display dùng wm size + sb_patch + reset + chặn vượt kích thước thật
PATCHES.clear(); RUNS.clear()
c, j = call(REAL + "/display", tok="t-owner", method="POST", body={"res": "720x1520", "fps": 45})
jr = wait_job(j.get("job", "")) if c == 200 else {}
all_s = "\n".join(" ".join(r) for r in RUNS)
ck("display máy thật dùng wm size 720x1520 + sb_patch res/fps (không phonectl)",
   jr.get("state") == "done" and "wm size 720x1520" in all_s and "phonectl" not in all_s
   and any(pt[1].get("res") == "720x1520" and pt[1].get("fps") == 45 for pt in PATCHES)
   and os.path.isfile(cp.REAL_FPS_F), (jr, PATCHES, all_s))
c, j = call(REAL + "/display", tok="t-owner", method="POST", body={"res": "2000x4000", "fps": 30})
ck("display máy thật từ chối kích thước vượt quá màn thật (1440x3040)", c == 400 and "vượt quá" in j.get("error", ""), (c, j))
RUNS.clear()
c, j = call(REAL + "/display", tok="t-owner", method="POST", body={"reset": True, "fps": 30})
jr = wait_job(j.get("job", "")) if c == 200 else {}
ck("display máy thật reset → wm size reset", jr.get("state") == "done" and any("wm size reset" in " ".join(r) for r in RUNS), (jr, RUNS))

# reboot đánh dấu bận trong lúc chạy + dùng adb -s SERIAL reboot + force dùng cùng đường
SEEN_BUSY = []
_orig_fake_run = cp.subprocess.run
def _spy_reboot_run(cmd, *a, **k):
    if any(x == "reboot" for x in cmd):
        SEEN_BUSY.append((REAL in cp._busy, os.path.isfile(cp.REAL_BUSY_F) and "R58M12ABCDE" in open(cp.REAL_BUSY_F, encoding="utf-8").read()))
    return _orig_fake_run(cmd, *a, **k)
cp.subprocess.run = _spy_reboot_run
RUNS.clear()
c, j = call(REAL + "/reboot", tok="t-admin", method="POST", body={"force": True})
jr = wait_job(j.get("job", ""), tok="t-admin") if c == 200 else {}
cp.subprocess.run = _orig_fake_run
ck("reboot máy thật (cả force) chạy adb -s SERIAL reboot, đánh dấu bận (_busy + real-busy.json) và gỡ sau khi xong",
   jr.get("state") == "done" and SEEN_BUSY == [(True, True)] and REAL not in cp._busy
   and any("R58M12ABCDE" in r and "reboot" in r for r in RUNS) and not any("phonectl" in " ".join(r) for r in RUNS)
   and not any("input keyevent 223" in " ".join(r) for r in RUNS), (jr, SEEN_BUSY, RUNS))
ck("05/12 · S10 (root qua recovery) khởi động lại bằng 'reboot recovery' — giữ Magisk",
   any(r[-2:] == ["reboot", "recovery"] for r in RUNS), RUNS)
RUNS.clear(); c, j = call(REAL + "/reboot", tok="t-owner", method="POST", body={})
ck("05/12 15:01 · khách khởi động lại máy thật lần 2 trong 5 phút → 429, không chạy adb reboot (chống phá)",
   c == 429 and "phút" in j.get("error", "") and not any("reboot" in r for r in RUNS), (c, j, RUNS))
c, j = call(REAL + "/reboot", tok="t-admin", method="POST", body={})
jr = wait_job(j.get("job", ""), tok="t-admin") if c == 200 else {}
ck("05/12 15:01 · admin không bị giới hạn số lần khởi động lại", c == 200 and jr.get("state") == "done", (c, j, jr))

RUNS.clear(); c, j = call(REAL + "/macro", method="GET")
ck("05/12 · ⚡ Tự động click mở cho máy thật: xem trạng thái → 200 (trước đây 400)", c == 200 and j.get("running") is False, (c, j))
RUNS.clear(); c, j = call(REAL + "/home", body={"do": "lang", "lang": "vi"}, method="POST")
ck("05/12 · 🏠 CloudBlue Home cho máy thật: lệnh đi đúng số máy USB", c == 200 and adb_calls() and all("R58M12ABCDE" in " ".join(r) for r in adb_calls()), (c, j, RUNS))

print("3. không đụng nhầm máy")
RUNS.clear(); c, j = call(REAL_FAR + "/key", body={"code": 3})
ck("máy thật đang gắn máy chủ KHÁC → 'máy chưa chạy', không chạy adb ở máy chủ này", c == 409 and not adb_calls(), (c, j, RUNS))
c, j = call(REAL + "/key", tok="t-other", body={"code": 3})
ck("người khác (không được chia sẻ) → không thấy máy", c == 404, (c, j))
RUNS.clear(); c, j = call(CLOUD + "/key", body={"code": 3})
ck("ĐT đám mây thường vẫn như cũ: adb -s 127.0.0.1:<cổng>", c == 200 and any("127.0.0.1:16384" in " ".join(r) for r in RUNS), (c, j, RUNS))
RUNS.clear(); c, j = call(CLOUD + "/reboot", body={})
ck("ĐT đám mây vẫn khởi động lại được (không bị chặn như máy thật)", not (c == 400 and j.get("real")), (c, j))
n0 = len([g for g in GETS if "real_devices" in g]); call(REAL + "/apps", method="GET"); call(REAL + "/apps", method="GET")
ck("số máy USB nhớ 30 giây (không hỏi Supabase mỗi lần bấm)", len([g for g in GETS if "real_devices" in g]) == n0, GETS[-4:])

print("4. 30/11e · chỉ đụng máy nằm trên CHÍNH máy chủ này (2 máy chủ trùng NODE_ID không còn đưa lệnh vào máy khách khác)")
RUNS.clear(); c, j = call(ELSE_ + "/key", body={"code": 3})
ck("web ghi đúng tên máy chủ nhưng máy KHÔNG nằm ở đây → 'không tìm thấy', KHÔNG chạy adb vào cổng ghi trên web", c == 404 and not adb_calls(), (c, j, RUNS))
RUNS.clear(); c, j = call(ELSE_ + "/info", method="GET")
ck("  … xem thông tin / chụp màn cũng không (trước đây: adb -s 127.0.0.1:16384 = máy của khách khác)", c == 404 and not adb_calls(), (c, j, RUNS))
RUNS.clear(); c, j = call(ELSE_ + "/macro", body={"do": "start", "ev": [[0, 0, 0, 0.5, 0.5], [40, 1, 0, 0.5, 0.5]]})
ck("  … ⚡ tự động click chạy ngầm cũng không nhận", c == 404 and not adb_calls() and ELSE_ not in cp._MACRO_JOBS, (c, j, RUNS))
RUNS.clear(); c, j = call(STALE + "/key", body={"code": 3})
ck("máy ở đây mà web ghi cổng cũ → lệnh đi theo cổng THẬT trong danh sách máy chủ (16416), không theo cổng trên web (16384)",
   c == 200 and any("127.0.0.1:16416" in " ".join(r) for r in RUNS) and not any("127.0.0.1:16384" in " ".join(r) for r in RUNS), (c, j, RUNS))
RUNS.clear(); c, j = call(MAKING + "/info", method="GET")
ck("máy đang tạo (chưa có trong danh sách): vẫn xem được thông tin, không chạy adb", c == 200 and j.get("status") == "creating" and not adb_calls(), (c, j, RUNS))
cp._pcache.clear()
ck("port_owners(): chỉ tính máy nằm ở đây và ĐÚNG cổng thật (cổng 16384: chỉ cp_abc — không tính máy nơi khác / máy đổi cổng)",
   cp.port_owners(16384) == {OWNER} and [g for g in GETS if "port=eq.16384" in g and "container" in g], GETS[-2:])
PHONES[CLOUD]["user_id"] = OTHER; cp._pcache.clear()
ck("  … cổng 16384 giờ là máy của người khác → chủ của máy 'nơi khác' / máy đổi cổng KHÔNG được coi là chủ cổng đó", cp.port_owners(16384) == {OTHER}, cp.port_owners(16384))
PHONES[CLOUD]["user_id"] = OWNER; cp._pcache.clear()
open(PJ, "w").write("{hỏng")
RUNS.clear(); c, j = call(CLOUD + "/key", body={"code": 3})
ck("danh sách máy đang được ghi dở / hỏng → coi như chưa biết: không đụng máy nào (không vào theo số cổng)", c == 404 and not adb_calls() and cp.local_phones() is None, (c, j, RUNS))
os.remove(PJ)
ck("máy chủ chưa có máy nào (chưa có danh sách) → rỗng", cp.local_phones() == {})
json.dump({"phones": [{"name": "cp_abc", "port": 16384}, {"name": "cp_doicong", "port": 16416}]}, open(PJ, "w"))
RUNS.clear(); c, j = call(CLOUD + "/key", body={"code": 3})
ck("danh sách đọc lại được → máy ở đây dùng bình thường", c == 200 and any("127.0.0.1:16384" in " ".join(r) for r in RUNS), (c, j, RUNS))
# ⚡ tự động click chạy ngầm: máy đổi cổng / hết hạn / chuyển máy chủ thì việc tự dừng
ck("_macro_alive: đúng máy, đúng cổng → còn", cp._macro_alive(CLOUD, 16384) is True)
ck("_macro_alive: giả lập đổi cổng (danh sách ghi cổng khác) → dừng", cp._macro_alive(STALE, 16384) is False and cp._macro_alive(STALE, 16416) is True)
PHONES[CLOUD]["status"] = "cancelled"
ck("_macro_alive: máy đã huỷ / hết hạn → dừng", cp._macro_alive(CLOUD, 16384) is False)
PHONES[CLOUD]["status"] = "active"; PHONES[CLOUD]["node"] = "win-b"
ck("_macro_alive: máy đã chuyển sang máy chủ khác → dừng", cp._macro_alive(CLOUD, 16384) is False)
PHONES[CLOUD]["node"] = "win-a"; PHONES[CLOUD]["locked"] = True
ck("_macro_alive: máy bị khoá → dừng", cp._macro_alive(CLOUD, 16384) is False)
PHONES[CLOUD]["locked"] = False
_old = cp.sb_get; cp.sb_get = lambda *a, **k: (_ for _ in ()).throw(OSError("mất mạng"))
ck("_macro_alive: mất mạng tạm → coi như còn (lượt sau hỏi lại)", cp._macro_alive(CLOUD, 16384) is True)
cp.sb_get = _old
# 05/12: máy THẬT — còn đúng điện thoại (số máy USB) gắn máy chủ này thì chạy; hết thuê / sai máy / máy chủ khác thì dừng
cp._rcache.clear(); S1 = cp.RealSerial("R58M12ABCDE")
ck("_macro_alive (máy thật): đúng máy, đúng số máy USB → còn", cp._macro_alive(REAL, S1) is True)
ck("_macro_alive (máy thật): số máy USB khác / số cổng → dừng", cp._macro_alive(REAL, cp.RealSerial("R58MKHAC000")) is False and cp._macro_alive(REAL, 16384) is False)
PHONES[REAL]["status"] = "cancelled"
ck("_macro_alive (máy thật): hết thuê / huỷ → dừng (không bấm tiếp khi máy đang xoá sạch cho khách sau)", cp._macro_alive(REAL, S1) is False)
PHONES[REAL]["status"] = "active"
ck("_macro_alive (máy thật) gắn máy chủ khác → dừng", cp._macro_alive(REAL_FAR, cp.RealSerial("R58M99ZZZZZ")) is False)
ck("_macro_alive: ĐT đám mây không nhận số máy USB", cp._macro_alive(CLOUD, S1) is False)
job = {"stop": False, "paused": False, "pid": STALE, "port": 16384}
ck("_macro_sleep: việc đang giữ cổng cũ → dừng ngay ở lần hỏi lại đầu tiên", cp._macro_sleep(job, 0.2) is False and job["stop"] is True)
job = {"stop": False, "paused": False, "pid": CLOUD, "port": 16384}
ck("_macro_sleep: đúng máy → chạy tiếp · hỏi lại tối đa 30 giây / lần", cp._macro_sleep(job, 0.05) is True and job["stop"] is False and job.get("chk"))
open(os.path.join(home, "cloudphone.conf"), "wb").write(b"\xef\xbb\xbfNODE_ID=win-a\r\nSUPABASE_URL=http://127.0.0.1:9\r\nSUPABASE_SERVICE_KEY=x\r\nPUBLIC_BASE=https://phone.test\r\n")
ck("cloudphone.conf lưu có dấu BOM (Notepad / PowerShell): vẫn đọc được khoá đầu tiên (NODE_ID)", cp.load_conf().get("NODE_ID") == "win-a", cp.load_conf())

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

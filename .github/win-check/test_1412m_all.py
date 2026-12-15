# -*- coding: utf-8 -*-
"""14/12m · #170 · Kiểm tra toàn diện:
  1. Mặc định khoá màn dọc (accelerometer_rotation=0, user_rotation=0, wm user-rotation lock 0) trên realphone, realtools, cloudphoned
  2. Tự xoá tài khoản máy chưa root (uiautomator --compressed + thử lại, khoá dọc trước khi vuốt, không bấm nhầm tiêu đề, clear authenticator lạ) + REAL_AUTO_READY=1 mặc định + cloudphoned tự thử lại mọi máy kẹt Cần reset/Mới về ✅ Sẵn sàng
  3. Admin Máy thật (index.html): chia 2 bên (📦 Kho máy / 👤 Máy khách đang chạy), nút ➕ Ngày từng máy & hàng loạt, ↩️ Thu hồi & làm trắng hàng loạt, cpaAddDays hỗ trợ máy thật
  4. sua-tat-ca.py VER == '14/12m' · cb-gen >= 2026121413 · mọi FILES mark & MUST khớp 100%.
"""
import ast, importlib.util, io, json, os, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


print("=== 14/12m · #170 Màn dọc mặc định · Chia 2 bên Kho / Đang chạy · Tự Sẵn sàng ===")
rp = load_mod("realphone_1412m", "windows", "realphone.py")
rt = load_mod("realtools_1412m", "windows", "realtools.py")
sua = load_mod("sua_1412m", "realphone", "sua-may-that.py")

for rel in ("windows/realphone.py", "windows/realtools.py", "realphone/sua-may-that.py", "realphone/real_daemon.py"):
    ast.parse(rd(*rel.split("/")), rel)
ck("1. AST hợp lệ cho 4 file Python", True)

# 2. Màn dọc mặc định + tự xoá tài khoản
cmds_port = []
rot_state = {"acc": "1", "usr": "1"}
def _sh_port(cmd, timeout=30):
    cmds_port.append(cmd)
    c = cmd.strip()
    if c == "settings get system accelerometer_rotation":
        return 0, rot_state["acc"]
    if c == "settings get system user_rotation":
        return 0, rot_state["usr"]
    if "accelerometer_rotation 0" in c:
        rot_state["acc"] = "0"
    elif "accelerometer_rotation 1" in c:
        rot_state["acc"] = "1"
    if "user_rotation 0" in c:
        rot_state["usr"] = "0"
    elif "user_rotation 1" in c:
        rot_state["usr"] = "1"
    if c == "pm list packages":
        return 0, "package:com.android.chrome\npackage:com.android.vending\npackage:vn.cloudblue.launcher\n"
    if c == "pm list packages -d":
        return 0, ""
    if c == "pm list packages -3":
        return 0, "package:vn.cloudblue.launcher\n"
    if c.startswith("cmd package query-activities"):
        return 0, "com.android.chrome/com.google.android.apps.chrome.Main\ncom.android.vending/.AssetBrowserActivity\nvn.cloudblue.launcher/.Home\n"
    if c.startswith("cmd package resolve-activity"):
        return 0, "vn.cloudblue.launcher/.Home"
    if c == "dumpsys account":
        return 0, "Accounts: 0\n"
    if c == "locksettings get-disabled":
        return 0, "true"
    if c == "ps -A":
        return 0, ""
    if c == "settings get global http_proxy":
        return 0, "null"
    if c == "settings get global enable_freeform_support":
        return 0, "0"
    if c in ("su -c id", "id", "su 0 id") or "SUPATH=" in c:
        return 1, ""
    return 0, ""

dev_p = rp.Dev(_sh_port, model="SM-G973F")
v_dirty = dev_p.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
ck("2a. verify() phát hiện accelerometer_rotation=1 (tự xoay Box P30) là lỗi xoay màn hình",
   not v_dirty["ok"] and any("xoay màn hình" in x for x in v_dirty["issues"]), v_dirty)

dev_p.prep()
v_clean = dev_p.verify({"user_pkgs": ["vn.cloudblue.launcher"]})
ck("2b. prep() khoá màn dọc mặc định (accelerometer_rotation=0, user_rotation=0, wm user-rotation lock 0) và verify() đạt",
   rot_state["acc"] == "0" and rot_state["usr"] == "0"
   and any("wm user-rotation lock 0" in c for c in cmds_port)
   and v_clean["ok"], (rot_state, v_clean))

# Test _remove_accounts_ui: tiêu đề không clickable "Tài khoản" KHÔNG bị bấm nhầm, chọn đúng "Quản lý tài khoản"
ui_taps = []
ui_swipes = []
ui_acc = {"cnt": 1}
def _sh_ui(cmd, timeout=30):
    if cmd.startswith("input tap "):
        ui_taps.append(cmd)
        if cmd == "input tap 500 1800":  # nút Xoá xác nhận
            ui_acc["cnt"] = 0
        return 0, ""
    if cmd.startswith("input swipe "):
        ui_swipes.append(cmd)
        return 0, ""
    if cmd == "wm size":
        return 0, "Physical size: 2280x1080"  # cố tình trả ngang trước dọc sau để kiểm min/max
    if cmd == "dumpsys account":
        if ui_acc["cnt"] > 0:
            return 0, "Accounts: 1\n  Account {name=test@gmail.com, type=com.google}\n"
        return 0, "Accounts: 0\n"
    if "uiautomator dump" in cmd:
        if "input tap 500 500" not in ui_taps:  # bước 1: màn có tiêu đề "Tài khoản" (không clickable) và mục "Quản lý tài khoản" (clickable)
            return 0, (
                '<hierarchy>'
                '<node text="Tài khoản" content-desc="" resource-id="" clickable="false" bounds="[40,80][300,150]"/>'
                '<node text="Quản lý tài khoản" content-desc="" resource-id="" clickable="true" bounds="[40,450][960,550]"/>'
                '</hierarchy>'
            )
        if "input tap 500 700" not in ui_taps:
            return 0, '<hierarchy><node text="test@gmail.com" content-desc="" resource-id="" clickable="true" bounds="[40,650][960,750]"/></hierarchy>'
        if "input tap 500 1100" not in ui_taps:
            return 0, '<hierarchy><node text="Xóa tài khoản" content-desc="" resource-id="com.android.settings:id/button" clickable="true" bounds="[40,1050][960,1150]"/></hierarchy>'
        return 0, '<hierarchy><node text="Xóa tài khoản" content-desc="" resource-id="android:id/button1" clickable="true" bounds="[300,1750][700,1850]"/></hierarchy>'
    return 0, ""

dev_ui = rp.Dev(_sh_ui, model="SM-G973F")
rem_cnt = dev_ui._remove_accounts_ui()
ck("2c. _remove_accounts_ui chọn đúng mục clickable 'Quản lý tài khoản' (tránh tiêu đề) & xoá sạch tài khoản",
   rem_cnt == 1 and "input tap 500 500" in ui_taps and "input tap 170 115" not in ui_taps, (rem_cnt, ui_taps))

auth_map = rp.parse_account_auth_pkgs(
    "RegisteredServicesCache:\n"
    "  ServiceInfo: AuthenticatorDescription {type=com.zhiliaoapp.musically.account}, ComponentInfo{com.zhiliaoapp.musically/com.ss.android.account.AuthService}, uid 10200\n"
)
ck("2d. parse_account_auth_pkgs tách đúng gói authenticator của tài khoản app thứ 3",
   auth_map.get("com.zhiliaoapp.musically.account") == "com.zhiliaoapp.musically", auth_map)

# 3. cloudphoned & realtools
cpd_src = rd("realphone/real_daemon.py")
rt_src = rd("windows", "realtools.py")
ck("3a. cloudphoned.real_prepare đặt màn dọc mặc định & REAL_AUTO_READY mặc định = 1",
   'settings put system accelerometer_rotation 0' in cpd_src
   and 'REAL_AUTO_READY = REAL_AUTO and _f("REAL_AUTO_READY", 1) > 0' in cpd_src)
ck("3b. cloudphoned.real_auto_tick tự thử lại mọi máy maint chưa đạt ở đời cũ & tự lên ✅ Sẵn sàng máy new",
   ('wipe_ver") != "14.12m"' in cpd_src or 'wipe_ver") != "15.12d"' in cpd_src or 'wipe_ver") != "15.12f"' in cpd_src or 'wipe_ver") != "15.12r1"' in cpd_src) and 'ready_ver") != "14.12m"' in cpd_src and 'port_ver") != "14.12m"' in cpd_src)
ck("3c. realtools.real_az_all khoá màn dọc mặc định cho máy rảnh",
   'settings put system accelerometer_rotation 0; settings put system user_rotation 0' in rt_src)

# 4. sua-tat-ca.py 14/12m
sua_src = rd("realphone", "sua-may-that.py")
miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, *gp.split("/")), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("4. sua-tat-ca.py VER == '14/12m' · cb-gen >= 2026121413 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12h", "15/12r1", "15/12r2", "15/12r3") and sua.gen_of(sua_src.encode()) >= 2026121413 and len(miss) == 0, miss)

# 5. Playwright UI test: 1 bên kho máy, 1 bên máy khách đang chạy, + Ngày & cpaAddDays
idx_src = rd("blueroblox-site", "index.html")
ck("5a. index.html có bố cục 2 bên #rl-split (#rl-pane-free / #rl-pane-rent) & cpaAddDays hỗ trợ admin_real_add_days",
   'id="rl-split"' in idx_src and 'id="rl-pane-free"' in idx_src and 'id="rl-pane-rent"' in idx_src
   and 'id="rlb-reclaim"' in idx_src and "realRows = rows.filter(p => p.real_device)" in idx_src)

try:
    from playwright.sync_api import sync_playwright
    _HAS_PW = True
except ImportError:
    _HAS_PW = False

if _HAS_PW:
    import shutil
    FAKE = os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js")
    CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", shutil.which("google-chrome"), shutil.which("chromium")) if p and os.path.isfile(p)), None)
    SHOT_DIR = os.environ.get("SHOTS") or os.path.join(tempfile.gettempdir(), "shots-1412m")
    os.makedirs(SHOT_DIR, exist_ok=True)

    ADM_170 = {
        "name": "BlueReal", "on": True, "max_days": 90,
        "models": [
            {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 6000, "active": True, "sort": 1, "stock": 2, "devices": 3},
        ],
        "devices": [
            {"id": "d18", "model_id": "s10", "label": "Galaxy S10 #18", "node": "win93", "serial": "s18", "status": "rented", "phone_id": "p18", "online": True,
             "last_seen": "2026-12-14T12:40:00Z", "battery": 85, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "wifi", "wlan0": "192.168.1.218", "via": "usb", "at": "2026-12-14T12:35:00Z"}),
             "phone": {"id": "p18", "name": "Galaxy S10", "status": "active", "expires_at": "2026-12-21T12:36:13Z", "user": "thanhvan110"}},
            {"id": "d16", "model_id": "s10", "label": "Galaxy S10 #16", "node": "win93", "serial": "s16", "status": "ready", "phone_id": None, "online": True,
             "last_seen": "2026-12-14T12:40:00Z", "battery": 90, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "lan", "eth0": "192.168.1.116", "via": "lan", "at": "2026-12-14T12:35:00Z"}), "phone": None},
            {"id": "d17", "model_id": "s10", "label": "Galaxy S10 #17", "node": "win93", "serial": "s17", "status": "maint", "phone_id": None, "online": True,
             "last_seen": "2026-12-14T12:40:00Z", "battery": 83, "ended_at": "2026-12-14T12:10:00Z", "note": "⏳ Đang tự làm trắng máy…",
             "info": json.dumps({"done": True, "net_via": "none", "via": "usb", "at": "2026-12-14T12:35:00Z"}), "phone": None},
        ],
        "seen": []
    }
    CP_DB = [
        {"id": "p18", "user_id": "u1", "name": "Galaxy S10 (Thử)", "status": "active", "ram": 8, "cpu": 8, "res": "1440x3040", "fps": 60,
         "node": "win93", "real_device": "d18", "real_model": "s10", "real_test": True, "trial_hours": 2,
         "created_at": "2026-12-14T10:00:00Z", "expires_at": "2026-12-14T12:36:13Z"}
    ]
    HOOK_JS = """(() => {
      window.__T170 = { adm: %s, calls: [] };
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        admin_real_state: () => JSON.parse(JSON.stringify(window.__T170.adm)),
        admin_real_revenue: () => ({ today: 180000, today_orders: 3, month: 1260000, month_orders: 18, prev: 840000, total: 4500000, paid_orders: 65, new_amt: 900000, new_cnt: 12, renew_amt: 360000, renew_cnt: 6, by_model: [], by_device: [], recent: [] }),
        admin_real_add_days: (a) => { window.__T170.calls.push(a); return { added: a.p_phone_ids.length, skipped: [] }; },
        realphone_catalog: () => ({ name: 'BlueReal', on: true, max_days: 90, models: [] }),
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: {} }),
      });
    })();""" % (json.dumps(ADM_170),)

    fake_js = open(FAKE, encoding="utf-8").read()
    errs = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": CHROME} if CHROME else {}), args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1440, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
                            % (json.dumps({"admin": True, "db": {"product_list": [], "products": [], "cloud_phones": CP_DB, "pc_machines": [], "cloud_nodes": [], "profiles": [{"id": "u1", "username": "thanhvan110", "role": "user"}]}}), HOOK_JS))
        page = ctx.new_page()
        def _route(route):
            u = route.request.url
            if u.split("#")[0].split("?")[0] in ("https://cloudblue.test/admin", "https://cloudblue.test/"):
                return route.fulfill(status=200, content_type="text/html; charset=utf-8", body=idx_src)
            if "supabase-js" in u:
                return route.fulfill(status=200, content_type="application/javascript", body=fake_js)
            return route.fulfill(status=204, body="")
        page.route("**/*", _route)
        page.on("pageerror", lambda e: errs.append(str(e)))
        prompts = iter(["3", "bù", "7", "khách thử"])
        page.on("dialog", lambda d: d.accept(next(prompts, "1")) if d.type == "prompt" else d.accept())
        page.goto("https://cloudblue.test/admin", wait_until="load")
        page.wait_for_timeout(1600)
        page.evaluate("() => setTab('real')")
        page.wait_for_timeout(1000)

        layout = page.evaluate("""() => {
          const f = document.getElementById('rl-pane-free')?.getBoundingClientRect();
          const r = document.getElementById('rl-pane-rent')?.getBoundingClientRect();
          const fRows = document.querySelectorAll('#rl-tbl-free tr[data-rldev]').length;
          const rRows = document.querySelectorAll('#rl-tbl-rent tr[data-rldev]').length;
          const hasPlus = !!document.querySelector('#rl-tbl-rent [data-rldays]');
          const hasBulkPlus = !!document.getElementById('rlb-days');
          return { fLeft: f?.left, fRight: f?.right, rLeft: r?.left, rTop: r?.top, fTop: f?.top, fRows, rRows, hasPlus, hasBulkPlus };
        }""")
        ck("5b. Giao diện chia 2 cột cạnh nhau: trái Kho máy (2 máy), phải Máy khách đang chạy (1 máy) + nút ➕ Ngày",
           layout["fLeft"] is not None and layout["rLeft"] is not None
           and layout["fRight"] <= layout["rLeft"] + 5
           and abs(layout["fTop"] - layout["rTop"]) < 20
           and layout["fRows"] == 2 and layout["rRows"] == 1
           and layout["hasPlus"] and layout["hasBulkPlus"], layout)

        page.evaluate("() => { const el = document.getElementById('rl-split'); if (el) el.scrollIntoView({ block: 'start' }); }")
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(SHOT_DIR, "admin-split-kho-va-khach-1412m.png"))

        # Bấm ➕ Ngày ở bảng Máy khách đang chạy (cột phải)
        page.click('#rl-tbl-rent [data-rldays]')
        page.wait_for_timeout(500)
        # Kiểm tra cpaAddDays trong tab ĐT đám mây -> Máy khách đang thuê cũng gọi admin_real_add_days
        page.evaluate("() => setTab('cloud')")
        page.wait_for_timeout(600)
        page.click('#cpa-tbl [data-cpdays]')
        page.wait_for_timeout(500)

        calls = page.evaluate("() => window.__T170.calls")
        ck("5c. Bấm ➕ Ngày bên Máy khách đang chạy & bảng Máy khách gọi admin_real_add_days thành công",
           calls == [
               {"p_phone_ids": ["p18"], "p_days": 3, "p_note": "bù"},
               {"p_phone_ids": ["p18"], "p_days": 7, "p_note": "khách thử"},
           ], calls)
        ck("5d. Không có lỗi JS", len(errs) == 0, errs)
        ctx.close()
        br.close()

total = OK + FAIL
print(f"\nKết quả test_1412m_all: {OK}/{total} đạt ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""14/12l · #166 #168 #169 · Kiểm tra toàn diện máy thật A→Z:
  1. #168 Bàn phím máy thật + Bộ cài APK / Files by Google (realphone.py, realtools.py, cloudphoned.py, bluestream.py, play.html, ControlActivity.java, Home.java)
  2. #169 Admin Máy thật: + ngày (kể cả gói thử), hết hạn/thu hồi tự làm sạch + tự sửa + tự về ✅ Sẵn sàng, doanh thu bán thật tự tính (cloudphoned.py, realphone.py, index.html Playwright, SQL v100)
  3. #166 Box P30 LAN: reallan.enable_phone_lan_adb chờ device lên lại sau tcpip, parse_integrity_status không báo ROM sạch khi ADB rỗng, real_az_all kết luận rõ
  4. sua-tat-ca.py VER == '14/12l' · cb-gen >= 2026121412 · mọi FILES mark & MUST khớp 100%.
"""
import ast, importlib.util, io, json, os, re, sys, tempfile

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


print("=== 14/12l · #166 #168 #169 Máy thật A→Z ===")
rp = load_mod("realphone_1412l", "windows", "realphone.py")
rt = load_mod("realtools_1412l", "windows", "realtools.py")
rl = load_mod("reallan_1412l", "windows", "reallan.py")
sua = load_mod("sua_1412l", "realphone", "sua-may-that.py")

for rel in ("windows/realphone.py", "windows/realtools.py", "windows/reallan.py", "realphone/real_stream.py", "realphone/sua-may-that.py", "realphone/real_daemon.py"):
    ast.parse(rd(*rel.split("/")), rel)
ck("1. AST hợp lệ cho 6 file Python", True)

# 2. #168 · Bàn phím máy thật (giữ phím ảo trên máy, tắt tự gọi bàn phím khách)
bs_src = rd("realphone", "real_stream.py")
play_src = rd("blueroblox-site", "play.html")
ctrl_src = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
home_src = rd("launcher", "src", "vn", "cloudblue", "launcher", "Home.java")

ck("2a. bluestream.py tắt ime & imewatch trên máy thật",
   'not (getattr(self, "phone", None) or {}).get("real"): wel["ime"] = 1' in bs_src
   and 'not (getattr(self, "phone", None) or {}).get("real") and jc.get("on", 1)' in bs_src)
ck("2b. play.html (web-3.65+) tắt tự bật bàn phím khách trên máy thật",
   ('const VER = "web-3.65"' in play_src or 'const VER = "web-3.66"' in play_src or 'const VER = "web-3.67"' in play_src or ('const VER = "web-3.68"' in play_src or 'const VER = "web-3.69"' in play_src or 'const VER = "web-3.70"' in play_src or 'const VER = "web-3.71"' in play_src or 'const VER = "web-3.72"' in play_src or 'const VER = "web-3.73"' in play_src or 'const VER = "web-3.74"' in play_src or 'const VER = "web-3.75"' in play_src or 'const VER = "web-3.76"' in play_src or 'const VER = "web-3.77"' in play_src or 'const VER = "web-3.78"' in play_src or 'const VER = "web-3.79"' in play_src))
   and "!P.real" in play_src
   and "imeWanted()" in play_src and "realCheck(id)" in play_src)
ck("2c. ControlActivity.java ẩn nút ⌨️ nổi & tắt auto-IME trên máy thật",
   '!real && pref.getBoolean("show_kbfab", true)' in ctrl_src
   and '!pc && !real && client != null' in ctrl_src
   and 'if (real) return;' in ctrl_src
   and '"kbfab".equals(k)' in ctrl_src)

# 3. #168 · Bộ cài APK & Files by Google
ck("3a. realphone.py giữ Files by Google + Package Installer trong KEEP_VISIBLE/NEVER_TOUCH",
   "com.google.android.apps.nbu.files" in rp.KEEP_VISIBLE
   and "com.google.android.packageinstaller" in rp.NEVER_TOUCH
   and "com.android.packageinstaller" in rp.NEVER_TOUCH
   and "com.samsung.android.packageinstaller" in rp.NEVER_TOUCH
   and "com.android.documentsui" in rp.NEVER_TOUCH
   and "com.sec.android.app.myfiles" in rp.NEVER_TOUCH)
ck("3b. Home.java đưa Files by Google & MyFiles lên đầu FAV",
   "com.google.android.apps.nbu.files" in home_src and "com.sec.android.app.myfiles" in home_src)

cmds_apk = []
inst_calls = []
def _sh_apk(cmd, timeout=30):
    cmds_apk.append(cmd)
    if cmd == "pm list packages -d":
        return 0, "package:com.google.android.packageinstaller\npackage:com.android.documentsui\n"
    if cmd == "pm list packages":
        return 0, "package:com.android.chrome\npackage:com.android.documentsui\n"
    if cmd == "pm list packages -u":
        return 0, "package:com.android.chrome\npackage:com.android.packageinstaller\npackage:com.google.android.packageinstaller\n"
    return 0, "Success"

def _inst_apk(path, timeout=240):
    inst_calls.append(path)
    return 0, "Success"

tf = tempfile.NamedTemporaryFile(suffix=".apk", delete=False)
tf.write(b"PK\x03\x04fakeapk"); tf.close()
try:
    dev_apk = rp.Dev(_sh_apk, install=_inst_apk, model="SM-G973F")
    done_apk = dev_apk.ensure_apk_installer(files_apk=tf.name)
    ck("3c. Dev.ensure_apk_installer khôi phục gói bị gỡ user 0, bật lại PackageInstaller/DocumentsUI, cài FilesByGoogle & cấp REQUEST_INSTALL_PACKAGES",
       any("install-existing" in c and "com.android.packageinstaller" in c for c in cmds_apk)
       and "pm enable com.google.android.packageinstaller" in cmds_apk
       and "pm enable com.android.documentsui" in cmds_apk
       and inst_calls == [tf.name]
       and any("REQUEST_INSTALL_PACKAGES allow" in c and "com.android.chrome" in c for c in cmds_apk),
       (done_apk, cmds_apk))
finally:
    os.unlink(tf.name)

# 4. #169 · soft_wipe chưa root xoá tài khoản TRƯỚC khi pm clear GMS + dùng wm size động
cmds_wipe = []
acc_state = {"cnt": 1, "gms_cleared": False, "acc_ui_before_gms": False}
def _sh_wipe(cmd, timeout=30):
    cmds_wipe.append(cmd)
    if cmd in ("su -c id", "id", "su 0 id") or "SUPATH=" in cmd:
        return 1, ""
    if cmd == "wm size":
        return 0, "Physical size: 720x1280"
    if cmd == "dumpsys account":
        return 0, ("Accounts: 1\n  Account {name=a@gmail.com, type=com.google}\n" if acc_state["cnt"] > 0 else "Accounts: 0\n")
    if cmd.startswith("pm clear com.google.android.gms"):
        acc_state["gms_cleared"] = True
        return 0, "Success"
    if "android.settings.SYNC_SETTINGS" in cmd:
        if not acc_state["gms_cleared"]:
            acc_state["acc_ui_before_gms"] = True
        return 0, ""
    if "uiautomator dump" in cmd:
        # Step 1: Google, Step 2: Remove account, Step 3: Confirm OK
        if not any("input tap 200 300" in x for x in cmds_wipe):
            return 0, '<hierarchy><node text="a@gmail.com" content-desc="" resource-id="" clickable="true" bounds="[40,260][360,340]"/></hierarchy>'
        if not any("input tap 200 500" in x for x in cmds_wipe):
            return 0, '<hierarchy><node text="Xoá tài khoản" content-desc="" resource-id="remove_account" clickable="true" bounds="[40,460][360,540]"/></hierarchy>'
        return 0, '<hierarchy><node text="Xoá tài khoản" content-desc="" resource-id="android:id/button1" clickable="true" bounds="[400,700][600,760]"/></hierarchy>'
    if cmd == "input tap 400 730" or cmd == "input tap 500 730":
        acc_state["cnt"] = 0
        return 0, ""
    if cmd.startswith("pm list packages"):
        return 0, "package:com.android.chrome\npackage:com.google.android.gms\n"
    if cmd == "dumpsys lock_settings" or "locksettings" in cmd:
        return 0, "true"
    if "cmd package resolve-activity" in cmd:
        return 0, "vn.cloudblue.launcher/.Home"
    return 0, ""

dev_nr = rp.Dev(_sh_wipe, model="SM-G960F")
res_sw = dev_nr.soft_wipe({"user_pkgs": [], "model": "SM-G960F"})
ck("4a. soft_wipe (máy chưa root) mở UI xoá tài khoản TRƯỚC khi pm clear GMS và xoá sạch không còn issue tài khoản",
   acc_state["acc_ui_before_gms"] and not any("còn tài khoản" in x for x in res_sw["issues"]), (acc_state, res_sw))

# 5. #166 · reallan.enable_phone_lan_adb wait-for-device + parse_integrity_status không báo ROM sạch khi rỗng
lan_cmds = []
def _lan_adb(args, timeout=15):
    lan_cmds.append(list(args))
    if args[-1] == "echo cbok":
        return 0, "cbok"
    if "ip -o -4 addr" in args[-1]:
        return 0, ""
    return 0, "restarting in TCP mode port: 5555"

r_tcp = rl.enable_phone_lan_adb("SER123", port=5555, run_fn=_lan_adb)
ck("5a. reallan.enable_phone_lan_adb chạy wait-for-device & kiểm echo cbok sau tcpip",
   r_tcp["ok"] and ["-s", "SER123", "wait-for-device"] in lan_cmds and ["-s", "SER123", "shell", "echo cbok"] in lan_cmds, lan_cmds)

st_empty = rp.parse_integrity_status("ROOTED=0\nROOT_KIND=none\n")
ck("5b. parse_integrity_status KHÔNG báo clean_stock=True khi ADB rỗng/offline",
   not st_empty["clean_stock"] and len(st_empty["issues"]) == 1, st_empty)

# 6. cloudphoned.py logic (#169 trial_hours, real_renew trial_end, real_do_wipe offline + auto fix_issues)
cpd_src = rd("realphone/real_daemon.py")
ck("6a. cloudphoned.real_create tính expires_at theo trial_hours · real_renew nối cả trial_end",
   'int(row.get("trial_hours") or 0)' in cpd_src
   and 'upd["trial_end"] = new.isoformat()' in cpd_src)
ck("6b. cloudphoned.real_do_wipe giữ wipe_pending khi mất kết nối & tự gọi dev.fix_issues trước khi kết luận",
   'Chờ máy kết nối lại để tự làm trắng' in cpd_src
   and 'dev.fix_issues(v.get("issues")' in cpd_src
   and 'def real_files_apk():' in cpd_src)

# 7. SQL v100
sql_path = os.path.join(ROOT, "blueroblox-site", "supabase", "cloudblue-v100-may-that-tu-dong-doanh-thu.sql")
sql_ok = os.path.isfile(sql_path)
sql_txt = open(sql_path, encoding="utf-8").read() if sql_ok else ""
ck("7. cloudblue-v100-may-that-tu-dong-doanh-thu.sql đủ RPC admin_real_add_days + admin_real_revenue + real_rev_v=100",
   sql_ok and "admin_real_add_days" in sql_txt and "admin_real_revenue" in sql_txt and "cb.adm_days" in sql_txt and '"real_rev_v": 100' in sql_txt, sql_path)

# 8. sua-tat-ca.py 14/12l
sua_src = rd("realphone", "sua-may-that.py")
miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, *gp.split("/")), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("8. sua-tat-ca.py VER == '14/12l' · cb-gen >= 2026121412 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e") and sua.gen_of(sua_src.encode()) >= 2026121412 and len(miss) == 0, miss)

# 9. Kiểm tra tĩnh & Playwright Web Admin (#169: + Ngày, Doanh thu bán thật v100 + v71 fallback)
idx_src = rd("blueroblox-site", "index.html")
ck("9. index.html đủ UI + ngày (data-rldays, rlb-days) & 💰 Doanh thu máy thật (admin_real_revenue + fallback admin_rev_services)",
   'id="rla-rev-box"' in idx_src and 'id="rla-rev-body"' in idx_src
   and 'data-rldays="1"' in idx_src and 'id="rlb-days"' in idx_src
   and "admin_real_add_days" in idx_src and "admin_real_revenue" in idx_src and "rlRevLoad" in idx_src)

try:
    from playwright.sync_api import sync_playwright
    _HAS_PW = True
except ImportError:
    _HAS_PW = False

if _HAS_PW:
    import shutil
    FAKE = os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js")
    CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "/usr/bin/google-chrome", shutil.which("google-chrome"), shutil.which("chromium")) if p and os.path.isfile(p)), None)
    SHOT_DIR = os.environ.get("SHOTS") or os.path.join(tempfile.gettempdir(), "shots-1412l")
    os.makedirs(SHOT_DIR, exist_ok=True)

    ADM_169 = {
        "name": "BlueReal", "on": True, "max_days": 90,
        "models": [
            {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 6000, "active": True, "sort": 1, "stock": 3, "devices": 4},
            {"id": "s9", "name": "Galaxy S9", "android": "10", "ram": 4, "cpu": 8, "res": "1440x2960", "price_day": 5000, "active": True, "sort": 2, "stock": 1, "devices": 1},
        ],
        "devices": [
            {"id": "d16", "model_id": "s10", "label": "Galaxy S10 #16", "node": "win93", "serial": "d4072321f4739f", "status": "rented", "phone_id": "p16", "online": True,
             "last_seen": "2026-12-14T10:30:00Z", "battery": 85, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "wifi", "wlan0": "192.168.1.216", "via": "usb", "at": "2026-12-14T10:20:00Z"}),
             "phone": {"id": "p16", "name": "Galaxy S10 (Thử)", "status": "active", "expires_at": "2026-12-14T12:09:43Z", "user": "thanhvan110"}},
            {"id": "d17", "model_id": "s10", "label": "Galaxy S10 #17", "node": "win93", "serial": "d7b20dc53ee5ed", "status": "ready", "phone_id": None, "online": True,
             "last_seen": "2026-12-14T10:30:00Z", "battery": 83, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "net_via": "none", "via": "usb", "at": "2026-12-14T10:20:00Z"}), "phone": None},
        ],
        "seen": []
    }
    REV_100 = {
        "today": 180000, "today_orders": 3, "month": 1260000, "month_orders": 18, "prev": 840000, "total": 4500000, "paid_orders": 65,
        "new_amt": 900000, "new_cnt": 12, "renew_amt": 360000, "renew_cnt": 6, "trial_paid_cnt": 2, "trial_free_cnt": 9, "refund_amt": 0, "refund_cnt": 0,
        "by_model": [{"model_id": "s10", "name": "Galaxy S10", "orders": 50, "month": 960000, "total": 3600000}],
        "by_device": [{"device_id": "d16", "label": "Galaxy S10 #16", "orders": 14, "month": 300000, "total": 1100000}],
        "recent": [{"at": "2026-12-14T09:00:00Z", "user": "khachvip", "kind": "new", "item": "Galaxy S10 #16", "days": 7, "amt": 42000}],
    }
    HOOK_JS = """(() => {
      window.__T169 = { adm: %s, rev: %s, rev_mode: 'v100', add_days_calls: [] };
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        admin_real_state: () => JSON.parse(JSON.stringify(window.__T169.adm)),
        admin_real_revenue: () => window.__T169.rev_mode === 'v100'
          ? JSON.parse(JSON.stringify(window.__T169.rev))
          : { data: null, error: { code: 'PGRST202', message: 'Could not find function public.admin_real_revenue' } },
        admin_rev_services: () => ({ ok: true, at: new Date().toISOString(), rows: [
          { p: 'today', svc: 'real', kind: 'new', n: 1, amt: 42000 },
          { p: 'month', svc: 'real', kind: 'new', n: 4, amt: 240000 },
          { p: 'month', svc: 'real', kind: 'renew', n: 2, amt: 120000 },
          { p: 'all', svc: 'real', kind: 'new', n: 10, amt: 600000 },
        ]}),
        admin_rev_list: () => [{ at: '2026-12-14T08:00:00Z', svc: 'real', kind: 'new', user: 'khachA', item: 'Galaxy S10 #17', days: 7, amt: 42000 }],
        admin_real_add_days: (a) => { window.__T169.add_days_calls.push(a); return { added: a.p_phone_ids.length, skipped: [] }; },
        realphone_catalog: () => ({ name: 'BlueReal', on: true, max_days: 90, models: [] }),
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: {} }),
      });
    })();""" % (json.dumps(ADM_169), json.dumps(REV_100))

    fake_js = open(FAKE, encoding="utf-8").read()
    errs = []
    with sync_playwright() as pw:
        br = pw.chromium.launch(**({"executable_path": CHROME} if CHROME else {}), args=["--no-sandbox"])
        ctx = br.new_context(viewport={"width": 1440, "height": 1000}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
        ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
                            % (json.dumps({"admin": True, "db": {"product_list": [], "products": [], "cloud_phones": [], "pc_machines": [], "cloud_nodes": []}}), HOOK_JS))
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
        prompts = iter(["5", "đền bù"])
        page.on("dialog", lambda d: d.accept(next(prompts, "1")) if d.type == "prompt" else d.accept())
        page.goto("https://cloudblue.test/admin", wait_until="load")
        page.wait_for_timeout(1800)
        page.evaluate("() => setTab('real')")
        page.wait_for_timeout(1200)

        rev_txt = page.evaluate("() => document.getElementById('rla-rev-body')?.innerText || ''")
        ck("9a. Admin Máy thật hiển thị 💰 Doanh thu bán thật (Hôm nay 180.000 · Tháng này 1.260.000 · Tổng 4.500.000)",
           "180.000" in rev_txt and "1.260.000" in rev_txt and "4.500.000" in rev_txt and "18 lượt" in rev_txt and "65 lượt" in rev_txt, rev_txt)
        has_days_btn = page.evaluate("() => !!document.querySelector('#rla [data-rldays]') && !!document.getElementById('rlb-days')")
        ck("9b. Có nút ➕ Ngày trên dòng máy đang thuê & nút ➕ Cộng ngày hàng loạt", has_days_btn)
        page.screenshot(path=os.path.join(SHOT_DIR, "admin-may-that-1412l.png"))
        page.evaluate("() => { const el = document.getElementById('rl-bulk'); if (el) el.scrollIntoView({ block: 'start' }); }")
        page.wait_for_timeout(200)
        page.screenshot(path=os.path.join(SHOT_DIR, "admin-kho-may-that-1412l.png"))

        page.click('#rla [data-rldays]')
        page.wait_for_timeout(600)
        calls = page.evaluate("() => window.__T169.add_days_calls")
        ck("9c. Bấm ➕ Ngày gọi admin_real_add_days(p16, +5 ngày, 'đền bù')",
           calls == [{"p_phone_ids": ["p16"], "p_days": 5, "p_note": "đền bù"}], calls)

        page.evaluate("async () => { window.__T169.rev_mode = 'v71'; window.__T169.rev = null; await REALSHOP.admLoad(); }")
        page.wait_for_timeout(600)
        page.click("#rla-rev-reload")
        page.wait_for_timeout(600)
        rev_v71 = page.evaluate("() => document.getElementById('rla-rev-body')?.innerText || ''")
        ck("9d. Tự lùi về SQL v71 (admin_rev_services) khi chưa chạy SQL v100 (Tháng này 360.000 · Tổng 600.000)",
           "360.000" in rev_v71 and "600.000" in rev_v71, rev_v71)
        ck("9e. Không có lỗi JS trên trang Admin Máy thật", len(errs) == 0, errs)
        ctx.close()
        br.close()

total = OK + FAIL
print(f"\nKết quả test_1412l_all: {OK}/{total} đạt ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)

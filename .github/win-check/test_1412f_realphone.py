# -*- coding: utf-8 -*-
"""14/12f · #151, #152, #153 — Máy thật (BlueReal):
  1. #153: Đa nhiệm (KEYCODE_APP_SWITCH=187) trên máy thật Android 10+ (S10 One UI, Ulefone Armor AOSP):
     - realphone.lock_home() trên SDK >= 29 GIỮ BẬT RECENTS_HOMES (và tự bật lại nếu trước đó bị tắt),
       khoá CloudBlue Home bằng set-home-activity + cmd role add-role-holder.
     - plan_disable() không tắt com.android.launcher3 / com.google.android.apps.nexuslauncher / com.sec.android.app.launcher.
     - bluestream.Control.recents() trên máy thật tự bật lại Quickstep (1 lần) + gửi input keyevent 187;
       Cloud Phone vẫn dùng press(187) như cũ; Session._input định tuyến cả C_CMD recents và C_KEY 187.
  2. #151: Admin › 📱 Kho máy thật:
     - realtools.real_req_add gộp nhiều việc (list/str) cho cùng serial; real_req_take_all trả {serial: [acts...]};
       real_req_take giữ tương thích ngược.
     - cloudphoned._real_take_reqs xử lý đủ nhiều việc cùng lúc.
     - cpapi admin/real-act hỗ trợ {serials, acts} hàng loạt + {serial, act} đơn lẻ.
     - Trình duyệt thật (Playwright): nút ↩️ Thu hồi trên dòng đang thuê (gọi admin_cloud_delete),
       ô tích chọn từng dòng + chọn tất cả (#rl-all) + nút chọn nhanh + tích nhiều cài đặt sẵn + bấm ▶ Chạy tất.
  3. #152: Bật Bán thử nghiệm (price=0) → thẻ BlueReal hiện 0đ (/N giờ thử) + RS.from()=0 + mở bảng thuê mặc định 0đ.
Chạy: python3 .github/win-check/test_1412f_realphone.py"""
import datetime
import importlib.util
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WIN = os.path.join(ROOT, "windows")
sys.path.insert(0, WIN)

import realphone  # noqa: E402
import realtools  # noqa: E402

OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:600])


def iso(sec):
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=sec)).isoformat()


# ============================================================== 1. #153 realphone Android 10+ lock_home
print("1. #153 — realphone.lock_home trên Android 10+ (giữ / tự bật lại gói Đa nhiệm)")


class FakeA12:
    def __init__(self, pkgs, disabled=(), home="com.sec.android.app.launcher/.activities.LauncherActivity", sdk=31):
        self.pkgs = set(pkgs)
        self.dis = set(disabled)
        self.home = home
        self.sdk = sdk
        self.cmds = []

    def sh(self, cmd, timeout=30):
        self.cmds.append(cmd)
        if cmd == "getprop ro.build.version.sdk":
            return 0, str(self.sdk)
        if cmd == "pm list packages":
            return 0, "\n".join("package:" + p for p in sorted(self.pkgs))
        if cmd == "pm list packages -d":
            return 0, "\n".join("package:" + p for p in sorted(self.dis))
        if cmd.startswith("cmd package resolve-activity"):
            return 0, "priority=0 preferredOrder=0\n" + self.home
        if cmd.startswith("cmd package set-home-activity"):
            self.home = cmd.split()[-1]
            return 0, "Success"
        if cmd.startswith("cmd role add-role-holder"):
            return 0, ""
        if cmd.startswith("pm disable-user --user 0 "):
            p = cmd.split()[-1]
            self.dis.add(p)
            return 0, f"Package {p} new state: disabled-user"
        if cmd.startswith("pm enable "):
            p = cmd.split()[-1]
            self.dis.discard(p)
            return 0, f"Package {p} new state: enabled"
        return 0, ""


# S10 Android 12 (SDK 31) từng bị lock_home cũ tắt com.sec.android.app.launcher
s10 = FakeA12(
    {"vn.cloudblue.launcher", "com.sec.android.app.launcher", "com.sec.android.emergencylauncher", "com.android.chrome"},
    disabled={"com.sec.android.app.launcher"},
    home="vn.cloudblue.launcher/.Home",
    sdk=31,
)
dev_s10 = realphone.Dev(s10.sh, install=None, model="SM-G973F", log=lambda *a: None)
r_s10 = dev_s10.lock_home()
ck("S10 Android 12 từng bị tắt One UI Home → tự pm enable lại com.sec.android.app.launcher để Đa nhiệm chạy",
   r_s10["ok"] and "com.sec.android.app.launcher" not in s10.dis and "+com.sec.android.app.launcher" in r_s10["changed"],
   (r_s10, s10.dis))
ck("S10 Android 12 vẫn khoá CloudBlue Home (set-home-activity + cmd role add-role-holder) & tắt emergencylauncher",
   s10.home == "vn.cloudblue.launcher/.Home"
   and any("cmd role add-role-holder --user 0 android.app.role.HOME vn.cloudblue.launcher" in c for c in s10.cmds)
   and "com.sec.android.emergencylauncher" in s10.dis,
   (s10.home, s10.cmds))

# Ulefone Armor Android 13 (SDK 33) dùng com.android.launcher3
arm = FakeA12(
    {"vn.cloudblue.launcher", "com.android.launcher3", "com.android.chrome"},
    disabled={"com.android.launcher3"},
    home="vn.cloudblue.launcher/.Home",
    sdk=33,
)
dev_arm = realphone.Dev(arm.sh, install=None, model="ARMOR-27T-PRO", log=lambda *a: None)
r_arm = dev_arm.lock_home()
ck("Ulefone Armor Android 13 → tự bật lại com.android.launcher3, không tắt lại",
   r_arm["ok"] and "com.android.launcher3" not in arm.dis and not any("pm disable-user --user 0 com.android.launcher3" in c for c in arm.cmds),
   (r_arm, arm.dis, arm.cmds))

# plan_disable không bao giờ tắt RECENTS_HOMES
dis_plan = realphone.plan_disable(
    ["com.android.launcher3", "com.sec.android.app.launcher", "com.google.android.apps.nexuslauncher", "com.android.camera2"],
    ["com.android.launcher3", "com.sec.android.app.launcher", "com.google.android.apps.nexuslauncher", "com.android.camera2"],
)
ck("plan_disable giữ nguyên cả 3 gói RECENTS_HOMES (chỉ tắt app thừa khác)",
   dis_plan == ["com.android.camera2"], dis_plan)


# ============================================================== 2. #153 bluestream Control.recents
print("\n2. #153 — bluestream.Control.recents (máy thật tự hồi Quickstep + input keyevent 187)")
bs_spec = importlib.util.spec_from_file_location("cb_bs_1412f", os.path.join(ROOT, "realphone", "real_stream.py"))
bs = importlib.util.module_from_spec(bs_spec)
bs_spec.loader.exec_module(bs)

bs._RECENTS_HEALED.clear()
real_shells = []
c_real = bs.Control("29b95621a1d1c9", lambda t: None, dfix=False, real=True)
c_real._shell = lambda cmd: real_shells.append(cmd)
c_real.recents()
c_real.recents()
ck("máy thật bấm Đa nhiệm lần 1: chạy REAL_RECENTS_HEAL_SH (tự bật Quickstep + keyevent 187); lần 2: input keyevent 187",
   len(real_shells) == 2 and "com.sec.android.app.launcher" in real_shells[0] and "input keyevent 187" in real_shells[0]
   and real_shells[1] == "input keyevent 187", real_shells)

emu_pressed = []
c_emu = bs.Control("127.0.0.1:16384", lambda t: None, dfix=False, real=False)
c_emu.press = lambda code: emu_pressed.append(code)
c_emu.recents()
ck("Cloud Phone (giả lập) bấm Đa nhiệm: vẫn gọi press(187) như cũ", emu_pressed == [187], emu_pressed)

# Session._input định tuyến cả C_CMD recents và C_KEY 187 (chỉ trên DOWN) cho máy thật
rec_hits = []
fake_sess = bs.Session.__new__(bs.Session)
fake_sess.phone = {"real": True}
fake_sess.name = "test"
fake_sess.ime_w = False
fake_sess.ctl = mock.Mock()
fake_sess.ctl.recents = lambda: rec_hits.append("recents")
fake_sess._input(bs.C_CMD, json.dumps({"cmd": "recents"}).encode())
fake_sess._input(bs.C_KEY, struct.pack(">BII", 0, 187, 0))  # DOWN -> gọi recents
fake_sess._input(bs.C_KEY, struct.pack(">BII", 1, 187, 0))  # UP -> bỏ qua (không bấm đúp)
ck("Session._input: C_CMD recents + C_KEY(187 DOWN/UP) gọi recents đúng 2 lần (không đúp)",
   rec_hits == ["recents", "recents"], rec_hits)


# ============================================================== 3. #151 realtools + cloudphoned multi-act
print("\n3. #151 — realtools.real_req_add (nhiều việc) + real_req_take_all + cloudphoned._real_take_reqs")
req_f = os.path.join(tempfile.mkdtemp(prefix="cb1412f_"), "real-req.json")
ck("real_req_add gộp liên tiếp lock + prep + check (không ghi đè)",
   realtools.real_req_add(req_f, "29b95621a1d1c9", "lock")
   and realtools.real_req_add(req_f, "29b95621a1d1c9", ["prep", "check", "lock"])
   and realtools.real_req_add(req_f, "31ea9e2ba03f32", ["lock", "root"]))
got_all = realtools.real_req_take_all(req_f)
ck("real_req_take_all trả đủ mảng việc theo thứ tự, không trùng lặp",
   got_all == {"29b95621a1d1c9": ["lock", "prep", "check"], "31ea9e2ba03f32": ["lock", "root"]}, got_all)
ck("từ chối act lạ hoặc serial sai định dạng",
   not realtools.real_req_add(req_f, "29b95621a1d1c9", ["lock", "badact"])
   and not realtools.real_req_add(req_f, "bad serial!", "lock"))
# tương thích ngược real_req_take
realtools.real_req_add(req_f, "366ddc14822eaf", "check")
ck("real_req_take vẫn trả {serial: act} như cũ",
   realtools.real_req_take(req_f) == {"366ddc14822eaf": "check"})

# kiểm cpapi.py có nhánh bulk serials/acts
cpapi_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
ck("cpapi.py admin/real-act hỗ trợ bulk {serials, acts}",
   'isinstance(b.get("serials"), list)' in cpapi_src and 'rq(REAL_REQ_F, s1, ras)' in cpapi_src)

# kiểm cloudphoned._real_take_reqs chạy đủ nhiều việc
home_dir = tempfile.mkdtemp(prefix="cb1412f_cpd_")
for sub in ("redroid", "logs"):
    os.makedirs(os.path.join(home_dir, sub), exist_ok=True)
with open(os.path.join(home_dir, "cloudphone.conf"), "w", encoding="utf-8") as f:
    f.write("SUPABASE_URL=https://x.supabase.co\nSUPABASE_SERVICE_KEY=sb_secret_" + "c" * 35 +
            "\nPUBLIC_BASE=https://phone99.cloudblue.vn\nNODE_ID=win93\nEMU=none\nREAL=1\nREAL_AUTO=1\n")
cpd_spec = importlib.util.spec_from_file_location("cb_cpd_1412f", os.path.join(ROOT, "realphone", "real_daemon.py"))
cpd = importlib.util.module_from_spec(cpd_spec)
_orig_eu = os.path.expanduser
def _fake_eu(p):
    s = os.fspath(p)
    if s == "~": return home_dir
    if s.startswith(("~/", "~\\")): return os.path.join(home_dir, s[2:])
    return _orig_eu(p)
with mock.patch.object(os.path, "expanduser", side_effect=_fake_eu), \
     mock.patch.object(subprocess, "run", side_effect=AssertionError("run")), \
     mock.patch.object(subprocess, "Popen", side_effect=AssertionError("Popen")):
    cpd_spec.loader.exec_module(cpd)

realtools.real_req_add(cpd.REAL_REQ_F, "S10A", ["lock", "prep", "check"])
cpd._rl["home_t"] = {"S10A": time.time()}
cpd._rl["root_chk"] = {"S10A": ("none", time.time())}
jobs = []
with mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
    cpd._real_take_reqs({"d1": {"id": "d1", "serial": "S10A", "status": "ready", "phone_id": None}})
ck("cloudphoned._real_take_reqs xử lý cả 3 việc lock + prep + check trong cùng 1 lượt",
   "S10A" not in cpd._rl["home_t"] and "S10A" not in cpd._rl["root_chk"] and ("S10A", "prep") in jobs,
   (cpd._rl["home_t"], cpd._rl["root_chk"], jobs))


# ============================================================== 4. Playwright: #152 (0đ) & #151 (thu hồi + tích chọn chạy tất)
print("\n4. Trình duyệt thật (Playwright) — #152 (giá 0đ khi bật máy thử) & #151 (Thu hồi + Tích chọn chạy tất)")


def find_browser_exe():
    for p in (
        "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ):
        if os.path.exists(p):
            return p
    return None


try:
    from playwright.sync_api import sync_playwright
except Exception as e:
    print(f"  (bỏ qua Playwright: {e})")
    sync_playwright = None

if sync_playwright:
    HTML = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
    FAKE = open(os.path.join(ROOT, "winpc", "tests", "web", "fake_supabase.js"), encoding="utf-8").read()
    ORIGIN = "https://cloudblue.test"
    SHOTS = os.environ.get("SHOTS") or ""

    CAT_TRIAL = {
        "name": "BlueReal", "on": True, "max_days": 90,
        "models": [{"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 7500, "note": "", "stock": 17, "total": 19}],
        "test": {"on": True, "hours": 5, "price": 0, "model": "", "min_topup": 200000, "per_user": 1, "note": "", "note_en": "",
                 "me": {"topup": 250000, "used": 0, "ok": True, "need": 0}},
    }
    ADM_DEVS = {
        "name": "BlueReal", "on": True, "max_days": 90,
        "models": [{"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "cpu": 8, "res": "1440x3040", "price_day": 7500, "active": True, "sort": 1, "stock": 1, "devices": 3}],
        "devices": [
            {"id": "d1", "model_id": "s10", "label": "Galaxy S10 #01", "node": "win93", "serial": "29b95621a1d1c9", "status": "rented", "phone_id": "ph-1", "online": True,
             "last_seen": iso(-10), "battery": 84, "ended_at": None, "note": None,
             "info": json.dumps({"done": False, "ok": ["Màn chính CloudBlue"], "miss": [{"t": "Mẫu máy lạ", "how": "Thêm tay"}], "rented_by": "customer", "at": iso(-60)}),
             "phone": {"id": "ph-1", "name": "da co ng tet", "status": "active", "expires_at": iso(86400 * 6), "user": "user_553b6e04"}},
            {"id": "d2", "model_id": "s10", "label": "Galaxy S10 #02", "node": "win93", "serial": "31ea9e2ba03f32", "status": "rented", "phone_id": "ph-2", "online": True,
             "last_seen": iso(-10), "battery": 75, "ended_at": None, "note": None,
             "info": json.dumps({"done": False, "ok": ["Màn chính CloudBlue"], "miss": [{"t": "Thiếu root", "how": "Root"}], "rented_by": "admin", "at": iso(-60)}),
             "phone": {"id": "ph-2", "name": "may hien", "status": "active", "expires_at": iso(86400 * 6), "user": "user_553b6e04"}},
            {"id": "d3", "model_id": "s10", "label": "Galaxy S10 #03", "node": "win93", "serial": "366ddc14822eaf", "status": "ready", "phone_id": None, "online": True,
             "last_seen": iso(-10), "battery": 71, "ended_at": None, "note": None,
             "info": json.dumps({"done": True, "ok": ["Màn chính CloudBlue", "Root"], "miss": [], "at": iso(-60)}),
             "phone": None},
        ],
        "seen": [],
    }
    HOOK = """(() => {
      window.__T14 = { cat: %s, adm: %s, delIds: [], dsave: [], cpacts: [] };
      window.__FAKE_HOOK = Object.assign(window.__FAKE_HOOK || {}, {
        realphone_catalog: () => JSON.parse(JSON.stringify(window.__T14.cat)),
        admin_real_state: () => JSON.parse(JSON.stringify(window.__T14.adm)),
        admin_cloud_delete: (a) => { window.__T14.delIds.push(a.p_ids); return { data: (a.p_ids || []).length, error: null }; },
        admin_real_device_save: (a) => { window.__T14.dsave.push(a.p); return a.p; },
        cloudphone_status: () => ({ maint: false, online: true, free_ram: 80, free_cpu: 80, android: { '12': { free_ram: 40, free_cpu: 40, online: true } } }),
      });
    })();""" % (json.dumps(CAT_TRIAL), json.dumps(ADM_DEVS))

    exe = find_browser_exe()
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path=exe, args=["--no-sandbox"]) if exe else pw.chromium.launch(args=["--no-sandbox"])

        def open_site(admin=False, path="/", settings_data=None):
            ctx = br.new_context(viewport={"width": 1400, "height": 960}, locale="vi-VN", timezone_id="Asia/Ho_Chi_Minh")
            db = {
                "product_list": [], "products": [], "cloud_phones": [], "pc_machines": [],
                "cloud_nodes": [{"id": "win93", "name": "win93", "metrics": {"sw": {"win": 1}, "base": "https://win93.cloudblue.vn"}}],
                "settings": [{"id": 1, "data": settings_data or {"real_test_v": 99, "real_test": {"on": True, "hours": 5, "price": 0, "min_topup": 200000, "per_user": 1}}}],
                "cloudphone_pricing": [{"id": 1, "android_versions": "12", "min_ram": 2, "min_cpu": 2, "max_ram": 16, "max_cpu": 32,
                                        "price_ram_gb_day": 300, "price_cpu_day": 350, "min_days": 1, "max_days": 90}],
            }
            ctx.add_init_script("window.__FAKE_INIT = %s; %s try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_lite', '1'); } catch (e) {}"
                                % (json.dumps({"admin": admin, "db": db}), HOOK))
            page = ctx.new_page()
            errs = []
            cpapi_reqs = []

            def route(rt):
                u = rt.request.url
                if "win93.cloudblue.vn" in u and "admin/real-act" in u:
                    cpapi_reqs.append(json.loads(rt.request.post_data or "{}"))
                    return rt.fulfill(status=200, content_type="application/json", body='{"ok":true,"count":3,"skipped":0,"msg":"Đã gửi"}')
                if "/api/notify-admin" in u:
                    return rt.fulfill(status=200, content_type="application/json", body='{"ok":true}')
                if u.split("#")[0].split("?")[0] in (ORIGIN + "/admin", ORIGIN + "/"):
                    return rt.fulfill(status=200, content_type="text/html; charset=utf-8", body=HTML)
                if "supabase-js" in u:
                    return rt.fulfill(status=200, content_type="application/javascript", body=FAKE)
                return rt.fulfill(status=204, body="")

            page.route("**/*", route)
            page.on("pageerror", lambda e: errs.append(str(e)[:200]))
            page.on("dialog", lambda d: d.accept())
            page.goto(ORIGIN + path, wait_until="load")
            page.wait_for_timeout(1600)
            return ctx, page, errs, cpapi_reqs

        # 4a. #152: Storefront shows 0đ when Bán thử nghiệm is ON
        ctx, page, errs, _ = open_site(admin=False, path="/")
        page.evaluate("async () => { await REALSHOP.load(true); renderGrid(); }")
        page.wait_for_timeout(300)
        m3p = page.evaluate("() => document.querySelector('#grid .m3-row.real .m3p')?.innerText.replace(/\\s+/g, ' ').trim()") or ""
        regp = page.evaluate("() => document.querySelector('#grid .m3-row.real .rl-regp')?.innerText.replace(/\\s+/g, ' ').trim()") or ""
        from_val = page.evaluate("() => REALSHOP.from()")
        ck("#152 thẻ BlueReal khi bật máy thử 0đ hiện '0đ' + '/5 giờ thử' + dòng giá thuê thường",
           "0đ" in m3p and "5 giờ thử" in m3p and "7.500" in regp and from_val == 0, (m3p, regp, from_val))
        if SHOTS:
            os.makedirs(SHOTS, exist_ok=True)
            page.locator("#grid .m3-row.real").screenshot(path=os.path.join(SHOTS, "152-card-0d.png"))
        # Click regular button "Thuê máy thật" -> auto opens 0đ trial for eligible user!
        page.click("#grid .m3-row.real button.btn.main")
        page.wait_for_timeout(400)
        tot_txt = page.evaluate("() => document.getElementById('rl-total')?.innerText.trim()") or ""
        mod_txt = page.evaluate("() => document.querySelector('#rldlg [data-rlm=\"s10\"]')?.innerText.replace(/\\s+/g, ' ').trim()") or ""
        ck("#152 bấm 'Thuê máy thật' mở bảng thuê mặc định ở chế độ 0đ (tổng 0đ + thẻ mẫu hiện 0đ/5 giờ thử)",
           "0đ" in tot_txt and "0đ/5 giờ thử" in mod_txt, (tot_txt, mod_txt))
        if SHOTS:
            page.locator("#rldlg .dlg").screenshot(path=os.path.join(SHOTS, "152-modal-0d.png"))
        ck("#152 không pageerror", not errs, errs)
        ctx.close()

        # 4b. #151: Admin › 📱 Kho máy thật — Thu hồi + Tích chọn all + Tích cài đặt chạy tất
        ctx, page, errs, cpapi_reqs = open_site(admin=True, path="/admin")
        page.evaluate("() => document.querySelector('#adm-tabs button[data-tab=\"real\"]').click()")
        page.wait_for_timeout(900)
        ck("#151 dòng máy đang thuê có nút ↩️ Thu hồi; máy rảnh không có nút Thu hồi",
           page.evaluate("() => !!document.querySelector('[data-rldev=\"d1\"] [data-rlreclaim]') && !document.querySelector('[data-rldev=\"d3\"] [data-rlreclaim]')"))
        # Bấm nút Thu hồi đơn lẻ trên d1
        page.click('[data-rldev="d1"] [data-rlreclaim]')
        page.wait_for_timeout(500)
        del_ids = page.evaluate("() => window.__T14.delIds")
        ck("#151 bấm ↩️ Thu hồi máy Galaxy S10 #01 → gọi admin_cloud_delete(['ph-1'])",
           del_ids == [["ph-1"]], del_ids)

        # Tích phát chọn ALL bên Kho (#rl-all-free) + bên Máy khách đang chạy (#rl-all-rent)
        page.click("#rl-all-free")
        page.click("#rl-all-rent")
        page.wait_for_timeout(200)
        cnt_txt = page.evaluate("() => document.getElementById('rlb-cnt')?.innerText.trim()") or ""
        rcnt_txt = page.evaluate("() => document.getElementById('rlr-cnt')?.innerText.trim()") or ""
        ck("#151 tích ô Chọn tất cả (#rl-all-free + #rl-all-rent) → chọn đủ 3/3 máy",
           cnt_txt == "Đã chọn 1 / 1 máy kho" and rcnt_txt == "Đã chọn 2 / 2 máy đang chạy"
           and page.evaluate("() => document.querySelectorAll('#rla input[data-rlsel]:checked').length === 3"), (cnt_txt, rcnt_txt))

        # Tích sẵn cài đặt: Khoá màn chính + Chuẩn bị lại + Ẩn root/PIF + Kiểm lại + đổi trạng thái Bảo trì
        page.click('#rla [data-rlba="lock"]')
        page.click('#rla [data-rlba="prep"]')
        page.click('#rla [data-rlba="pif"]')
        page.click('#rla [data-rlba="check"]')
        page.select_option("#rlb-st", "maint")
        page.wait_for_timeout(200)
        if SHOTS:
            page.locator("#rl-bulk").screenshot(path=os.path.join(SHOTS, "151-bulk-bar.png"))
            page.screenshot(path=os.path.join(SHOTS, "151-admin-real.png"), full_page=False)

        page.click("#rlb-run")
        page.wait_for_timeout(800)
        page.click("#rl-all-rent")
        page.wait_for_timeout(200)
        if not page.evaluate("() => document.querySelectorAll('#rl-tbl-rent input[data-rlsel]:checked').length === 2"):
            page.click("#rl-all-rent")
            page.wait_for_timeout(200)
        page.click("#rlb-reclaim")
        page.wait_for_timeout(600)
        del_ids2 = page.evaluate("() => window.__T14.delIds")
        dsave = page.evaluate("() => window.__T14.dsave")
        ck("#151 bấm ▶ Chạy tất: thu hồi hàng loạt 2 máy đang thuê (ph-1, ph-2)",
           len(del_ids2) >= 2 and del_ids2[-1] == ["ph-1", "ph-2"], del_ids2)
        ck("#151 bấm ▶ Chạy tất: đổi trạng thái máy rảnh d3 → maint (bỏ qua máy đang thuê)",
           dsave == [{"id": "d3", "status": "maint"}], dsave)
        ck("#151/#172 bấm ▶ Chạy tất: gửi bulk admin/real-act (quyền Admin ép chạy đủ prep+lock+pif+check cho tất cả máy đã chọn)",
           len(cpapi_reqs) >= 1
           and any(set(r.get("serials") or ()) == {"29b95621a1d1c9", "31ea9e2ba03f32", "366ddc14822eaf"}
                   and r.get("acts") == ["prep", "lock", "pif", "check"]
                   and r.get("force") is True for r in cpapi_reqs),
           cpapi_reqs)
        ck("#151 không pageerror", not errs, errs)
        ctx.close()
        br.close()

# ============================================================== 5. #154 (14/12g) Box P30 checklist + pif bulk + cpapi /key 187 + sua-tat-ca 14/12g
print("\n5. #154 (14/12g) — Box P30 device_checklist · bulk pif · cpapi /key 187 · sua-tat-ca 14/12g")
c_in = realphone.device_checklist({
    "usb_state": "device", "model": "Armor-17-Pro", "in_kho": True,
    "has_baseline": True, "home": "vn.cloudblue.launcher/.Home", "battery": 95,
})
ck("14/12g device_checklist: máy Box P30/tùy chỉnh đã vào kho (in_kho=True) không còn báo giả 'Mẫu máy lạ'",
   c_in["done"] is True and not c_in["miss"] and "Màn chính CloudBlue" in c_in["ok"], c_in)
c_out = realphone.device_checklist({
    "usb_state": "device", "model": "Armor-17-Pro", "in_kho": False,
    "has_baseline": False, "home": "", "battery": 95,
})
ck("14/12g device_checklist: máy mẫu lạ chưa vào kho (in_kho=False) vẫn nhắc thêm tay",
   c_out["done"] is False and any("Mẫu máy lạ" in m["t"] for m in c_out["miss"]), c_out)

rq_pif = os.path.join(tempfile.mkdtemp(prefix="cbpif_"), "logs", "real-req.json")
ck("14/12g realtools.real_req_add nhận 'pif' cùng các lệnh khác",
   realtools.real_req_add(rq_pif, "366ddc14822eaf", ["lock", "pif"])
   and realtools.real_req_take_all(rq_pif) == {"366ddc14822eaf": ["lock", "pif"]})

cpa_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
ck("14/12g cpapi /key code=187 máy thật tự hồi Quickstep + /admin/real-act có thông báo pif",
   'if code == 187 and p.get("real_device"):' in cpa_src
   and "com.sec.android.app.launcher com.android.launcher3" in cpa_src
   and '"pif":' in cpa_src)

cpd_src = open(os.path.join(ROOT, "realphone", "real_daemon.py"), encoding="utf-8").read()
ck("14/12g cloudphoned._real_take_reqs xử lý 'pif' qua real_do_pif & bỏ qua máy khách thật",
   'elif act == "pif":' in cpd_src and "def real_do_pif(" in cpd_src)

sua_src = open(os.path.join(ROOT, "realphone", "sua-may-that.py"), encoding="utf-8").read()
ck("14/12g sua-tat-ca.py nâng VER='14/12g' + cb-gen 2026121407 để toàn bộ máy chủ (win93 + 17 server) tự cập nhật",
   any(f'VER = "{v}"' in sua_src for v in ("14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12r1", "17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1")) and int(__import__("re").search(r"cb-gen:\s*(\d+)", sua_src).group(1)) >= 2026121407)

print(f"\n{OK}/{OK + FAIL} đạt ({FAIL} lỗi)")
sys.exit(0 if FAIL == 0 else 1)

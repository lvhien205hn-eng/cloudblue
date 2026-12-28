# -*- coding: utf-8 -*-
"""Kiểm tĩnh #113 — Web iPhone (play.html + play-app.js) đủ chức năng như app Android & sẵn sàng bọc app iOS.
   Chỉ dùng thư viện chuẩn.
   Chạy:  python .github/app-check/test_web_ios_full.py [thư mục gốc repo]"""
import os, re, shutil, subprocess, sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")
APP_PATH = os.path.join(ROOT, "blueroblox-site", "play-app.js")
COMPAT_PATH = os.path.join(ROOT, ".github", "web-check", "compat.js")
COMPAT_YML = os.path.join(ROOT, ".github", "workflows", "web-compat.yml")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:300])


play = open(PLAY_PATH, encoding="utf-8").read()
app = open(APP_PATH, encoding="utf-8").read()
compat = open(COMPAT_PATH, encoding="utf-8").read()
compat_yml = open(COMPAT_YML, encoding="utf-8").read()

print("1. play.html — tải /play-app.js & phiên bản web-3.90")
m_ver_line = re.search(r'const VER = "web-(\d+)\.(\d+)";([^\n]*)', play)
ck(
    'VER >= "web-3.90" có ghi chú #113 và giữ nguyên ghi chú phiên bản cũ (web-3.89, web-3.85, web-3.58)',
    bool(m_ver_line)
    and (int(m_ver_line.group(1)), int(m_ver_line.group(2))) >= (3, 90)
    and "#113" in m_ver_line.group(3)
    and "web-3.89" in m_ver_line.group(3)
    and "web-3.85" in m_ver_line.group(3)
    and "web-3.58" in m_ver_line.group(3),
    m_ver_line and m_ver_line.group(0)[:180],
)

m_app_tag = re.search(r'<script\s+src="/play-app\.js\?v=[^"]+"\s+defer\s*></script>', play)
inline_ends = [m.end() for m in re.finditer(r"<script(?:\s[^>]*)?>[\s\S]*?</script>", play) if 'src="/play-app.js' not in m.group(0)]
ck(
    "play.html nạp /play-app.js?v=... với thuộc tính defer SAU khối <script> nội tuyến cuối cùng",
    bool(m_app_tag) and bool(inline_ends) and m_app_tag.start() > max(inline_ends),
    m_app_tag and m_app_tag.group(0),
)
ck(
    "play.html KHÔNG nhúng sẵn thẻ <script> tĩnh cho qrcode-generator (tải lười trong play-app.js)",
    "qrcode.min.js" not in play and "qrcode-generator" not in play,
)
ck(
    "loadMine() trong play.html đọc thêm vm_my() và cột mở rộng của cloud_phones",
    'sb.rpc("vm_my")' in play and "real_device,real_model,is_free,trial_hours,disk_gb,paid_ram,paid_cpu" in play,
)

print("2. play-app.js — kiến trúc IIFE, CBApp, 5 tab & chế độ App Store (CBiOS)")
app_strip = re.sub(r"^\s*/\*[\s\S]*?\*/\s*", "", app).strip()
ck(
    "play-app.js là 1 IIFE (function () { \"use strict\"; ... })();",
    app_strip.startswith("(function () {") and '"use strict";' in app_strip[:80] and app_strip.endswith("})();"),
)
ck(
    "play-app.js gắn window.CBApp với đủ 5 phương thức open / renew / upgrade / topup / manage",
    "window.CBApp = {" in app
    and all(k in app[app.find("window.CBApp = {"):app.find("window.CBApp = {") + 320] for k in ("open(", "renew(", "upgrade(", "topup(", "manage(")),
)
ck(
    "Có đủ 5 tab: home · mine · rent · topup · account",
    all(f'id: "{t}"' in app or f'cba-p-{t}' in app for t in ("home", "mine", "rent", "topup", "account"))
    and all(f'id="cba-p-{t}"' in app for t in ("home", "mine", "rent", "topup", "account")),
)
ck(
    "Có cờ SHOP nhận diện CBiOS / CBiOSPay và gắn class cba-store ẩn rent / topup",
    "CBiOS" in app and "CBiOSPay" in app and "cba-store" in app and "html.cba-store .cba-shop-only" in app,
)
ck(
    "Thanh tab dưới chỉ hiện khi ở v-list (ẩn ở v-play / v-login / v-multi)",
    'body:not([data-view="v-list"]) #cba-nav{display:none!important}' in app,
)
ck(
    "Chặn click pha capture cho #tb-nap, #di-nap, #di-renew",
    "#tb-nap" in app and "#di-nap" in app and "#di-renew" in app and "}, true);" in app,
)
ck(
    "Có quy tắc @media (prefers-reduced-motion:reduce)",
    "prefers-reduced-motion:reduce" in app or "prefers-reduced-motion: reduce" in app,
)
ck(
    "Tải lười qrcode-generator 1.4.4 từ cdnjs trong play-app.js",
    "https://cdnjs.cloudflare.com/ajax/libs/qrcode-generator/1.4.4/qrcode.min.js" in app and 'createElement("script")' in app,
)
ck(
    "Có đủ link Xoá tài khoản (/xoa-tai-khoan.html) và Chính sách bảo mật (/privacy.html)",
    "/xoa-tai-khoan.html" in app and "/privacy.html" in app,
)

print("3. play-app.js — an toàn & tương thích Safari 14")
ck("Không dùng regex lookbehind (?<= hoặc (?<!", "(?<=" not in app and "(?<!" not in app)
ck("Không dùng eval( hay new Function", not re.search(r"\beval\s*\(|\bnew\s+Function\b", app))
ck(
    "Không dùng API runtime mới quá Safari 14 (Object.hasOwn / structuredClone / .at())",
    "Object.hasOwn(" not in app and "structuredClone(" not in app and not re.search(r"\.at\s*\(", app),
)
ck("Dùng esc(...) khi dựng HTML từ dữ liệu", app.count("esc(") >= 40)
ck("Có gắn data-noi18n cho khung mới", app.count("data-noi18n") >= 4)

print("4. play-app.js — đúng tên RPC và tên tham số (section 3 & 6)")
RPC_SPECS = [
    ("blue_info", []),
    ("blue_checkin", []),
    ("promo_public", []),
    ("cp_share_claim", ["p_code"]),
    ("pc_share_claim", ["p_code"]),
    ("promo_redeem_gift", ["p_code"]),
    ("cp_share_list", ["p_phone"]),
    ("cp_share_create", ["p_phone", "p_kind", "p_days"]),
    ("cp_share_stop", ["p_phone"]),
    ("cp_share_revoke", ["p_id"]),
    ("pc_share_list", ["p_pc"]),
    ("pc_share_create", ["p_pc", "p_kind", "p_days"]),
    ("pc_share_stop", ["p_pc"]),
    ("pc_share_revoke", ["p_id"]),
    ("promo_check", ["p_code", "p_scope"]),
    ("cloudphone_renew", ["p_id", "p_days"]),
    ("realphone_renew", ["p_id", "p_days"]),
    ("realphone_catalog", []),
    ("realphone_promo_check", ["p_code", "p_scope"]),
    ("realphone_order", ["p_model", "p_days", "p_name"]),
    ("realphone_order_test", ["p_model", "p_name"]),
    ("cloudphone_upgrade_quote", ["p_id", "p_ram", "p_cpu"]),
    ("cloudphone_upgrade", ["p_id", "p_ram", "p_cpu"]),
    ("cloudphone_set_fps", ["p_id", "p_fps"]),
    ("cloudphone_rename", ["p_id", "p_name"]),
    ("pc_my_rename", ["p_pc", "p_name"]),
    ("vm_my_label", ["p_id", "p_label"]),
    ("cloudphone_switch_android", ["p_id", "p_android"]),
    ("cloudphone_change_server", ["p_id"]),
    ("cloudphone_disk_buy", ["p_id", "p_gb"]),
    ("cloudphone_cancel", ["p_id"]),
    ("pc_my_renew", ["p_pc", "p_days"]),
    ("pc_my_power", ["p_pc", "p_cmd"]),
    ("pc_my_reinstall", ["p_pc", "p_os"]),
    ("pc_my_cancel", ["p_pc"]),
    ("pc_shop_info", []),
    ("pc_buy", ["p_product", "p_days", "p_os"]),
    ("vm_shop_info", []),
    ("vm_buy", ["p_plan", "p_image", "p_days"]),
    ("vm_my_renew", ["p_id", "p_days"]),
    ("vm_my_power", ["p_id", "p_act"]),
    ("vm_my_reinstall", ["p_id", "p_image"]),
    ("vm_my_upgrade", ["p_id", "p_cores", "p_ram_gb", "p_disk_gb"]),
    ("vm_my_cancel", ["p_id"]),
    ("cloudphone_status", []),
    ("cloudphone_order_custom", ["p_ram", "p_cpu", "p_days", "p_res", "p_name", "p_fps", "p_qty", "p_android"]),
    ("cloudphone_order_test", ["p_android", "p_res", "p_fps", "p_name"]),
    ("auto_renew_set", ["p_kind", "p_target", "p_enabled", "p_days"]),
    ("create_topup", ["p_amount"]),
    ("my_sessions", []),
    ("my_session_revoke", ["p_id"]),
    ("pw_changed", []),
    ("ref_info", []),
    ("ref_claim", ["p_code"]),
]
for name, keys in RPC_SPECS:
    if not keys:
        ok = bool(re.search(rf'rpc\(\s*"{re.escape(name)}"\s*\)', app))
        ck(f'RPC {name}()', ok)
    else:
        matches = list(re.finditer(rf'rpc\(\s*"{re.escape(name)}"\s*,', app))
        ok = False
        for m in matches:
            chunk = app[m.start():m.start() + 360]
            if all(re.search(rf'\b{re.escape(k)}\s*:', chunk) for k in keys):
                ok = True
                break
        ck(f'RPC {name}({", ".join(keys)})', ok, f"found {len(matches)} call(s)")

print("5. Kiểm tĩnh hậu review #113 (C1, C2, M1–M8 & mục nhỏ)")
# C1: buildShell không gọi toList/openTab có đổi view; tách selectTab; openTab dùng showList (không toList)
m_bs = re.search(r"function buildShell\(\)\s*\{([\s\S]*?)\n  \}\n", app)
bs_body = m_bs.group(1) if m_bs else ""
m_ot = re.search(r"function openTab\([^)]*\)\s*\{([\s\S]*?)\n  \}\n", app)
ot_body = m_ot.group(1) if m_ot else ""
ck(
    "C1: buildShell dùng selectTab (không gọi openTab(saved...) hay toList)",
    bool(bs_body) and "selectTab(saved, true)" in bs_body and "openTab(saved" not in bs_body and "toList" not in app,
    bs_body[bs_body.find("saved"):bs_body.find("saved") + 160] if "saved" in bs_body else "missing buildShell",
)
ck(
    "C1: openTab đổi sang v-list bằng showList() (không gọi toList)",
    bool(ot_body) and "showList()" in ot_body and "toList" not in ot_body,
    ot_body[:200],
)

# C2: openSheet tạo node con mới bên trong #cba-sh-body; không còn addEventListener lên #cba-sh-body; có cờ sheetBusy
m_os = re.search(r"function openSheet\([^)]*\)\s*\{([\s\S]*?)\n  \}\n", app)
os_body = m_os.group(1) if m_os else ""
ck(
    "C2: openSheet tạo <div> con mới bên trong #cba-sh-body và trả về div mới",
    bool(os_body) and 'createElement("div")' in os_body and "host.appendChild(body)" in os_body and "return body;" in os_body,
    os_body[:260],
)
ck(
    "C2: không còn addEventListener lên #cba-sh-body và có khoá sheet-level busy",
    not re.search(r'cba-sh-body["\']?\)\s*\.addEventListener', app)
    and "S.sheetBusy" in app and "cbaSheetLock" in app,
)

# M1: onAuthStateChange & loadProfile kiểm uid, resetUserState
ck(
    "M1: resetUserState + onAuthStateChange + loadProfile kiểm uid trước khi trả cache",
    "function resetUserState()" in app and "onAuthStateChange" in app and "curUid !== S.uid" in app,
)

# M2: renew dùng p.ram / p.cpu (không dùng paid_ram / paid_cpu)
m_rn = re.search(r"async function openRenew\([^)]*\)\s*\{([\s\S]*?)\n  async function openRenewReal", app)
rn_body = m_rn.group(1) if m_rn else ""
ck(
    "M2: openRenew tính giá theo cpPerDay(N(p.ram), N(p.cpu)), không dùng p.paid_ram / p.paid_cpu",
    bool(rn_body) and "cpPerDay(N(p.ram), N(p.cpu))" in rn_body and "p.paid_ram" not in rn_body and "p.paid_cpu" not in rn_body,
    rn_body[rn_body.find("perDay"):rn_body.find("perDay") + 120] if "perDay" in rn_body else "missing perDay",
)

# M3: ensurePromo & vẽ lại khi sửa mã
ck(
    "M3: có ensurePromo kiểm mã trước khi trừ tiền và vẽ lại tổng khi sửa ô mã",
    "async function ensurePromo(" in app and app.count("await ensurePromo(") >= 5 and "restoreInputFocus(" in app,
)

# M4: VPS GPU dùng p_scope "vps_new"
ck(
    'M4: VPS GPU dùng p_scope "vps_new" (không dùng "product")',
    'p_scope: "vps_new"' in app and 'p_scope: "product"' not in app,
)

# M5: poll nạp tiền bật lại ở renderTopup, cờ in-flight, visibilitychange, không gắn listener qBox lặp
ck(
    "M5: renderTopup bật lại poll, startBankPoll có in-flight, có visibilitychange, không gắn qBox.addEventListener",
    "topupPollInFlight" in app and '"visibilitychange"' in app and "qBox.addEventListener" not in app
    and "if (!S.topupCur.done && !S.topupPoll) startBankPoll" in app,
)

# M6: thuê thử mở sheet xác nhận & cpTestOk
ck(
    "M6: thuê thử qua sheet xác nhận (openCpTestConfirm/openRealTestConfirm) & cpTestOk như index",
    "function cpTestOk(" in app and "function cpTestLive()" in app
    and "async function openCpTestConfirm()" in app and "async function openRealTestConfirm()" in app,
)

# M7: WALL.vps không bị lọc theo vmPcs trong loadMine; lọc ở wallRender; #tb-renew/#di-renew kiểm WALL.vm
m_lm = re.search(r"async function loadMine\(\)\s*\{([\s\S]*?)\n\}\n", play)
lm_body = m_lm.group(1) if m_lm else ""
ck(
    "M7: loadMine giữ nguyên WALL.vps (không lọc !vmPcs.has trong loadMine)",
    bool(lm_body) and "WALL.vps = vps;" in lm_body and "vmPcs" not in lm_body,
    lm_body[-320:],
)
ck(
    "M7: wallRender lọc VPS trùng WALL.vm khi vẽ & #tb-renew/#di-renew rẽ nhánh vm",
    "const vmPcs = new Set(vms.map" in play and "WALL.vm).find(v => v && v.pc === P.id)" in app,
)

# M8: data-noi18n không bọc #cba-panes hay #cba-p-mine (#list)
ck(
    "M8: data-noi18n chỉ đặt trên pane tự sinh, không bọc #cba-panes / #cba-p-mine (#list)",
    'panes.setAttribute("data-noi18n"' not in app
    and '<div class="cba-pane" id="cba-p-mine"></div>' in app
    and all(f'id="cba-p-{t}" data-noi18n' in app for t in ("home", "rent", "topup", "account")),
)

# Nhỏ: inset:0 không còn; không dùng flex gap; real_test + disk_extra + AbortController + cpAllowedHost + max_pct ?? 100
ck("iOS 14.0–14.4: không còn inset:0 trong play-app.js", "inset:0" not in app and "inset: 0" not in app)
ck(
    "Nhỏ: select thêm real_test,disk_extra; REAL_NO_PRICE; max_pct ?? 100; cpAllowedHost; AbortController; fallback CSS trong play.html",
    "real_test,disk_extra" in play
    and "REAL_NO_PRICE" in app and "models)[0]" not in app
    and "max_pct ?? 100" in app
    and "function cpAllowedHost(" in app
    and 'typeof AbortController === "function"' in app
    and "body:not(.cba-ready) .cba-card-acts" in play
    and "CBA_STORE" in play,
)

print("6. CI web-compat & kiểm cú pháp Node")
ck("compat.js hỗ trợ file .js", r"\.js$/i" in compat)
ck("web-compat.yml kích hoạt & quét blueroblox-site/play-app.js", 'blueroblox-site/play-app.js' in compat_yml and 'keep+=("blueroblox-site/play-app.js")' in compat_yml)

node = shutil.which("node")
if node:
    r = subprocess.run([node, "--check", APP_PATH], capture_output=True, text=True)
    ck("node --check blueroblox-site/play-app.js", r.returncode == 0, r.stderr or r.stdout)

print(f"\n{PASS} đạt · {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)

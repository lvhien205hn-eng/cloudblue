# -*- coding: utf-8 -*-
"""02/01 · #169 + #178 · app Android: nút « Tiếp tục với Google » ở màn đăng nhập / đăng ký.
   Kiểm tĩnh mã nguồn (+ chạy thử thật hàm trả về app trong google.js nếu có node).
   Chạy:  python .github/app-check/test_android_google.py [thư mục gốc repo]"""
import json, os, re, shutil, subprocess, sys, xml.etree.ElementTree as ET
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
APP = os.path.join(ROOT, "android-app", "app", "src", "main")
J = os.path.join(APP, "java", "shop", "blueroblox", "app")
SITE = os.path.join(ROOT, "blueroblox-site")
rd = lambda p: open(p, encoding="utf-8").read().replace("\r\n", "\n")

API = rd(os.path.join(J, "Api.java"))
LOGIN = rd(os.path.join(J, "LoginActivity.java"))
GBACK = rd(os.path.join(J, "GoogleBack.java"))
MF = rd(os.path.join(APP, "AndroidManifest.xml"))
ICON = rd(os.path.join(APP, "res", "drawable", "ic_google_g.xml"))
GJS = rd(os.path.join(SITE, "google.js"))
GHTML = rd(os.path.join(SITE, "google.html"))

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(detail)[:350])


def body(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    d = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            d += 1
        elif src[k] == "}":
            d -= 1
            if d == 0:
                return src[j:k + 1]
    return ""


AN = "{http://schemas.android.com/apk/res/android}"

print("1. AndroidManifest.xml — đúng 1 chỗ nhận blueroblox://google, giữ nguyên alias cũ, có <queries>")
root_xml = ET.fromstring(MF)
app_xml = root_xml.find("application")
gg_hits = []
for act in app_xml.findall("activity"):
    for flt in act.findall("intent-filter"):
        for d in flt.findall("data"):
            if d.attrib.get(AN + "scheme") == "blueroblox" and d.attrib.get(AN + "host") == "google":
                gg_hits.append((act, flt))
ck("Manifest có đúng 1 chỗ nhận blueroblox://google và là .GoogleBack",
   len(gg_hits) == 1 and gg_hits[0][0].attrib.get(AN + "name") == ".GoogleBack",
   f"count={len(gg_hits)}")
if len(gg_hits) == 1:
    act, flt = gg_hits[0]
    cats = {c.attrib.get(AN + "name") for c in flt.findall("category")}
    acts = {a.attrib.get(AN + "name") for a in flt.findall("action")}
    ck(".GoogleBack có exported=true, excludeFromRecents=true, noHistory=true, Theme.Translucent.NoTitleBar",
       act.attrib.get(AN + "exported") == "true"
       and act.attrib.get(AN + "excludeFromRecents") == "true"
       and act.attrib.get(AN + "noHistory") == "true"
       and act.attrib.get(AN + "theme") == "@android:style/Theme.Translucent.NoTitleBar",
       act.attrib)
    ck(".GoogleBack có intent-filter VIEW + DEFAULT + BROWSABLE",
       "android.intent.action.VIEW" in acts
       and "android.intent.category.DEFAULT" in cats
       and "android.intent.category.BROWSABLE" in cats,
       (acts, cats))

aliases = {el.attrib.get(AN + "name"): el.attrib for el in app_xml.findall("activity-alias")}
for al in (".LoginActivity", ".HomeNoel", ".HomeTet", ".Clone1", ".Clone2", ".Clone3", ".Clone4"):
    ck(f"Manifest giữ nguyên activity-alias {al}", al in aliases, list(aliases))

q_ok = False
for q in root_xml.findall("queries"):
    for it in q.findall("intent"):
        acts = {a.attrib.get(AN + "name") for a in it.findall("action")}
        cats = {c.attrib.get(AN + "name") for c in it.findall("category")}
        schemes = {d.attrib.get(AN + "scheme") for d in it.findall("data")}
        if ("android.intent.action.VIEW" in acts and "android.intent.category.BROWSABLE" in cats and "https" in schemes):
            q_ok = True
ck("Manifest có <queries> cho VIEW + BROWSABLE + https (Android 11+)", q_ok)

print("2. GoogleBack.java — chỉ chuyển tiếp sang LoginScreen, không tự đổi mã")
ck("GoogleBack đọc getIntent().getData() và query code / s trong try/catch",
   "getData()" in GBACK and '"code"' in GBACK and '"s"' in GBACK and "try {" in GBACK and "catch (" in GBACK)
ck("GoogleBack mở LoginScreen với extras gg_code / gg_s, cờ NEW_TASK | CLEAR_TOP | SINGLE_TOP và gọi finish()",
   all(x in GBACK for x in (
       "LoginScreen.class", '"gg_code"', '"gg_s"',
       "FLAG_ACTIVITY_NEW_TASK", "FLAG_ACTIVITY_CLEAR_TOP", "FLAG_ACTIVITY_SINGLE_TOP",
       "finish();"
   )))
ck("GoogleBack KHÔNG tự đổi mã (không gọi ggVao / rpcAnon / app_vao_lay / http)",
   all(x not in GBACK for x in ("ggVao", "rpcAnon", "app_vao_lay", "http(", "token(")))

print("3. Api.java — kho riêng cb_gg, PKCE, so state an toàn, xoá trước khi gọi mạng, ggBat, APP_MA_SAI")
gm = body(API, "static String[] ggMoi()")
gh = body(API, "static boolean ggHop(")
gv = body(API, "static void ggVao(")
gb = body(API, "static boolean ggBat(")
lo = body(API, "public static void logout()")

ck('Api dùng kho SharedPreferences riêng tên "cb_gg" (không dùng prefs cho ggMoi/ggHop/ggVao)',
   '"cb_gg"' in API
   and all("getSharedPreferences(" in b and "prefs.edit()" not in b and "prefs.get" not in b for b in (gm, gh, gv))
   and '"cb_gg"' not in lo and "GG_PREFS" not in lo)
ck("ggMoi dùng SecureRandom (48 byte goc, 16 byte s), SHA-256, Base64 URL_SAFE | NO_PADDING | NO_WRAP",
   all(x in gm for x in ("SecureRandom", "new byte[48]", "new byte[16]", '"SHA-256"',
                         "URL_SAFE", "NO_PADDING", "NO_WRAP")), gm)
ck("ggHop kiểm regex ^[0-9a-f]{64}$, hạn 15 phút và so state bằng MessageDigest.isEqual",
   '^[0-9a-f]{64}$' in gh and "MessageDigest.isEqual" in gh
   and ("15L * 60_000L" in API or "15 * 60000" in gh or "GG_MAX_AGE" in gh), gh)
pos_clr = gv.find(".clear()")
pos_rpc = gv.find('rpcAnon("app_vao_lay"')
ck("ggVao xoá bản lưu (.clear()) TRƯỚC khi gọi mạng rpcAnon(\"app_vao_lay\", ...)",
   pos_clr >= 0 and pos_rpc > pos_clr, f"clear={pos_clr}, rpc={pos_rpc}")
ck("ggVao gửi p_ma + p_goc, kiểm rt, ném APP_MA_SAI, rồi POST grant_type=refresh_token + saveSession",
   all(x in gv for x in ('"p_ma"', '"p_goc"', '"rt"', '"APP_MA_SAI"',
                         "/auth/v1/token?grant_type=refresh_token", "saveSession(")), gv)
ck("ggBat đọc getPublic settings (google_login, signup_v), kiểm >= 127 và không phải false",
   'getPublic("settings?id=eq.1&select=g:data->google_login,v:data->signup_v")' in gb
   and "127" in gb and "FALSE" in gb, gb)
ck("Bảng lỗi friendly có APP_MA_SAI cả tiếng Việt lẫn tiếng Anh",
   '"APP_MA_SAI"' in API
   and "Lượt đăng nhập Google đã hết hạn. Bấm « Tiếp tục với Google » lại giúp mình." in API
   and "This Google sign-in has expired. Tap « Continue with Google » again." in API)

print("4. Không ghi log verifier / code / refresh token")
log_bad = []
for fname, txt in [("Api.gg*", gm + gh + gv), ("GoogleBack.java", GBACK), ("LoginActivity.java", LOGIN)]:
    for m in re.finditer(r"\bLog\s*\.\s*[vdiwea]\s*\([^;]*\)", txt):
        if re.search(r"\b(goc|code|rt|gg_code|gg_s)\b", m.group(0)):
            log_bad.append((fname, m.group(0)))
ck("Không có Log.* nào ghi goc / code / rt", not log_bad, log_bad)

print("5. LoginActivity.java + ic_google_g.xml — nút Google, đường mở, onNewIntent, ẩn ở mode 2")
gs = body(LOGIN, "private void ggStart()")
gn = body(LOGIN, "private void ggNhan(")
sm = body(LOGIN, "private void setMode(")
ni = body(LOGIN, "protected void onNewIntent(")

ck("ic_google_g.xml có đủ 4 màu chữ G Google (#EA4335, #4285F4, #FBBC05, #34A853)",
   all(c in ICON for c in ("#EA4335", "#4285F4", "#FBBC05", "#34A853")) and 'android:width="20dp"' in ICON)
ck("Nút Google có đủ 2 thứ tiếng, dòng ngăn 2 thứ tiếng, Ui.press, contentDescription, cao 50dp",
   all(x in LOGIN for x in (
       '"Tiếp tục với Google"', '"Continue with Google"',
       '"hoặc dùng email"', '"or use email"',
       "Ui.press(gb)", "setContentDescription(", "Ui.dp(50)", "R.drawable.ic_google_g"
   )))
ck("Chế độ quên mật khẩu (mode 2) và cờ ggOff ẩn khối gg",
   "m == 2 || ggOff" in sm and "gg.setVisibility(" in sm, sm)
ck("onCreate kiểm công tắc nền Api.ggBat() → false thì đặt ggOff và ẩn gg",
   "Api::ggBat" in LOGIN and "ggOff = true" in LOGIN)
ck("ggStart đặt webOut = true, gọi Api.ggMoi(), mở đúng đường dẫn đủ app/pk/c/s, Custom Tabs extras và bắt ActivityNotFoundException",
   all(x in gs for x in (
       "webOut = true", "Api.ggMoi()",
       '/google?app=android&pk=', 'Api.PLAY ? "play" : "web"', '&c=', '&s=',
       "Intent.ACTION_VIEW", "Intent.CATEGORY_BROWSABLE",
       "android.support.customtabs.extra.SESSION",
       "android.support.customtabs.extra.TOOLBAR_COLOR",
       "ActivityNotFoundException",
       "Máy chưa có trình duyệt. Cài Chrome rồi bấm lại giúp mình.",
       "Chọn Gmail trong trình duyệt rồi quay lại app…",
   )), gs)
pos_hop = gn.find("Api.ggHop(")
pos_vao = gn.find("Api.ggVao(")
ck("ggNhan xoá extras, kiểm Api.ggHop TRƯỚC Api.ggVao, hiện chữ Đang vào tài khoản… / Signing you in…",
   'removeExtra("gg_code")' in gn and 'removeExtra("gg_s")' in gn
   and pos_hop >= 0 and pos_vao > pos_hop
   and '"Đang vào tài khoản…"' in gn and '"Signing you in…"' in gn
   and "Api.prefetch()" in gn, gn)
ck("onNewIntent gọi setIntent(intent) nhưng giữ lại open_phone / open_pc của intent cũ",
   all(x in ni for x in ('"open_phone"', '"open_pc"', "setIntent(intent)", "ggNhan(intent)")), ni)

print("6. blueroblox-site/google.js + google.html — tham số pk và đúng 2 tên gói Android")
ck('google.html nâng lên google.js?v=4', '/google.js?v=4' in GHTML and '/google.js?v=3' not in GHTML)
ck('google.js nhận pk (play|web), kiểm Chrome/, dùng intent://google với đúng 2 tên gói và giữ blueroblox://google',
   all(x in GJS for x in (
       'q.get("pk")', 'vn.cloudblue.app', 'shop.blueroblox.app',
       'Chrome/', 'intent://google', 'blueroblox://google', 'Mở app CloudBlue'
   )))

node = shutil.which("node")
if node:
    print("7. Chạy thử thật phần tạo đường mở app của google.js bằng node")
    m_pk = re.search(r'const\s+pk\s*=\s*q\.get\("pk"\);[^\n]*\n\s*app\s*=\s*(\{[^\n]+\});', GJS)
    m_trao = re.search(r'async\s+function\s+traoApp\s*\(p,\s*tt\)\s*\{(.*?)\n  \}', GJS, re.S)
    ck("Cắt được biểu thức đọc pk và hàm traoApp từ google.js", bool(m_pk and m_trao))
    if m_pk and m_trao:
        js_harness = r"""
const appExpr = %s;
const traoBody = %s;
function testCase(qs, ua) {
  const q = new URLSearchParams(qs);
  const pk = q.get("pk");
  const app = eval("(" + appExpr + ")");
  let gotHref = "";
  const location = {
    get href() { return gotHref; },
    set href(v) { gotHref = v; },
    replace(v) { gotHref = v; }
  };
  let shownBtn = "";
  const cho = () => {};
  const L = vi => vi;
  const tin = (h, p, nut) => { shownBtn = nut && nut[0] ? nut[0][0] : ""; };
  const baoLoi = () => {};
  const rpc = async () => ({ ok: true, j: "a".repeat(64) });
  const fn = new Function("p", "tt", "ua", "cho", "L", "tin", "baoLoi", "rpc", "location",
    "return (async () => {" + traoBody + "})();");
  return fn({ refresh_token: "rt", access_token: "at" }, { app }, ua, cho, L, tin, baoLoi, rpc, location)
    .then(() => ({ pk: app.pk, href: gotHref, btn: shownBtn }));
}
(async () => {
  const CHROME = "Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/125.0.0.0 Mobile Safari/537.36";
  const FF = "Mozilla/5.0 (Android 14; Mobile; rv:125.0) Gecko/125.0 Firefox/125.0";
  const base = "app=android&c=" + "A".repeat(43) + "&s=abcdefgh1234";
  const out = {
    chrome_play: await testCase(base + "&pk=play", CHROME),
    chrome_web: await testCase(base + "&pk=web", CHROME),
    ff_play: await testCase(base + "&pk=play", FF),
    chrome_none: await testCase(base, CHROME),
    chrome_bad: await testCase(base + "&pk=other", CHROME),
  };
  console.log(JSON.stringify(out));
})();
""" % (json.dumps(m_pk.group(1)), json.dumps(m_trao.group(1)))
        res = subprocess.run([node, "-e", js_harness], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        ck("Node chạy thử traoApp thành công (exit 0)", res.returncode == 0, res.stderr or res.stdout)
        if res.returncode == 0:
            out = json.loads(res.stdout)
            t = "?code=" + "a" * 64 + "&s=abcdefgh1234"
            ck("Chrome + pk=play → intent://google…package=vn.cloudblue.app;end",
               out["chrome_play"]["href"] == f"intent://google{t}#Intent;scheme=blueroblox;package=vn.cloudblue.app;end"
               and out["chrome_play"]["btn"] == "Mở app CloudBlue", out["chrome_play"])
            ck("Chrome + pk=web → intent://google…package=shop.blueroblox.app;end",
               out["chrome_web"]["href"] == f"intent://google{t}#Intent;scheme=blueroblox;package=shop.blueroblox.app;end",
               out["chrome_web"])
            ck("Firefox + pk=play → giữ blueroblox://google…",
               out["ff_play"]["href"] == f"blueroblox://google{t}", out["ff_play"])
            ck("Chrome không có pk → giữ blueroblox://google…",
               out["chrome_none"]["href"] == f"blueroblox://google{t}", out["chrome_none"])
            ck("Chrome + pk lạ → bỏ qua pk, giữ blueroblox://google…",
               out["chrome_bad"]["pk"] == "" and out["chrome_bad"]["href"] == f"blueroblox://google{t}",
               out["chrome_bad"])

print(f"\n{PASS} đạt / {FAIL} trượt")
sys.exit(0 if FAIL == 0 else 1)

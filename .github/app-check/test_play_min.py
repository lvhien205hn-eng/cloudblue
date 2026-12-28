# -*- coding: utf-8 -*-
"""28/12 · #106 — Tách mức phiên bản tối thiểu giữa bản web (min_app_android) và bản CH Play (min_app_play).
   Bản CH Play gửi UA "BlueRobloxApp/<ver> CBPlay", đọc settings.data.min_app_play, và không tự khoá
   khi Google Play chưa có bản mới nếu máy chủ chưa chặn (Api.outdated == false).
   Kiểm tĩnh + mô phỏng quy tắc. Chạy:  python .github/app-check/test_play_min.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAIN_J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
PLAY_J = os.path.join(ROOT, "android-app", "app", "src", "play", "java", "shop", "blueroblox", "app")
WEB_J = os.path.join(ROOT, "android-app", "app", "src", "web", "java", "shop", "blueroblox", "app")

rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
API = rd(MAIN_J, "Api.java")
UI = rd(MAIN_J, "Ui.java")
SC = rd(MAIN_J, "StreamClient.java")
UPD_PLAY = rd(PLAY_J, "Updater.java")
UPD_WEB = rd(WEB_J, "Updater.java")

OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


def body(src, sig):
    i = src.find(sig)
    if i < 0: return ""
    j = src.find("{", i)
    if j < 0: return ""
    d = 0
    for k in range(j, len(src)):
        if src[k] == "{": d += 1
        elif src[k] == "}": d -= 1
        if d == 0: return src[j:k + 1]
    return ""


print("1. Api.java — ua(), thay User-Agent, site() đọc min_app_play")
ua_m = body(API, "public static String ua()")
ck('Api.ua() trả "BlueRobloxApp/" + version + (PLAY ? " CBPlay" : "")',
   bool(ua_m) and 'return "BlueRobloxApp/" + version + (PLAY ? " CBPlay" : "");' in ua_m, ua_m)

old_ua_cnt = API.count('"User-Agent", "BlueRobloxApp/" + version')
new_ua_cnt = API.count('"User-Agent", ua()')
ck('Api.java không còn chuỗi "User-Agent", "BlueRobloxApp/" + version',
   old_ua_cnt == 0, f"còn {old_ua_cnt} chỗ")
ck('Api.java có đúng 3 lần "User-Agent", ua()',
   new_ua_cnt == 3, f"thấy {new_ua_cnt} chỗ")

site_m = body(API, "public static JSONObject site()")
ck('Api.site() đọc PLAY ? "min_app_play" : "min_app_android"',
   bool(site_m) and 'd.optString(PLAY ? "min_app_play" : "min_app_android", "").trim()' in site_m, site_m)

ck("Javadoc outdated/minAndroid ghi rõ cả min_app_android và min_app_play",
   bool(re.search(r"/\*\*[^*]*min_app_android[^*]*min_app_play[^*]*\*/\s*public static volatile boolean outdated", API, re.S)))

print("2. Updater.java (play & web)")
ask_m = body(UPD_PLAY, "private static void ask(")
not_avail_m = body(ask_m, "if (av != UpdateAvailability.UPDATE_AVAILABLE)")
ck("play Updater: nhánh av != UPDATE_AVAILABLE dùng Api.outdated gọi store(a, true) và KHÔNG dùng forced",
   bool(not_avail_m) and "if (Api.outdated) store(a, true);" in not_avail_m
   and "if (forced) store(a, true);" not in not_avail_m
   and "else if (manual) Ui.toast(" in not_avail_m, not_avail_m)

ck("play Updater: nhánh UPDATE_AVAILABLE vẫn truyền forced = Api.mustUpdate() cho offer()",
   "boolean forced = Api.mustUpdate();" in ask_m and "offer(a, m, info, code, sp, forced);" in ask_m)

noplay_m = body(UPD_PLAY, "private static void noPlay(")
ck("play Updater: noPlay() vẫn dùng Api.mustUpdate()",
   bool(noplay_m) and "if (Api.mustUpdate()) store(a, true);" in noplay_m, noplay_m)

ck('web Updater (src/web) KHÔNG chứa "min_app_play"',
   "min_app_play" not in UPD_WEB)

print("3. Ui.java & StreamClient.java")
ual_m = body(UI, "public static String uaLabel(")
ck('Ui.uaLabel xử lý CBPlay (\\bCBPlay\\b) → "App CH Play " trước "App Android "',
   bool(ual_m) and r'\\bCBPlay\\b' in ual_m
   and '"App CH Play "' in ual_m and '"Play Store app "' in ual_m
   and '"App Android "' in ual_m
   and ual_m.find('"App CH Play "') < ual_m.find('"App Android "'), ual_m[:600])

ck('StreamClient.java giữ nguyên "User-Agent: BlueRobloxApp/"',
   '"User-Agent: BlueRobloxApp/"' in SC)

print("4. Mô phỏng so phiên bản (Api.verLt) + quy tắc tách web / CH Play")


def ver_lt(a, b):
    x = [int(m.group()) for m in re.finditer(r"\d+", a or "")]
    y = [int(m.group()) for m in re.finditer(r"\d+", b or "")]
    if not x or not y:
        return False
    for i in range(max(len(x), len(y))):
        p = x[i] if i < len(x) else 0
        q = y[i] if i < len(y) else 0
        if p != q:
            return p < q
    return False


def sim_app(play, version, settings, outdated=False, play_has_update=False):
    ua = f"BlueRobloxApp/{version}" + (" CBPlay" if play else "")
    min_key = "min_app_play" if play else "min_app_android"
    min_ver = (settings.get(min_key) or "").strip()
    must_update = outdated or (bool(min_ver) and ver_lt(version, min_ver))
    if play:
        if play_has_update:
            lock_app = must_update
        else:
            lock_app = outdated
    else:
        lock_app = must_update
    return {"ua": ua, "min_ver": min_ver, "must_update": must_update, "lock_app": lock_app}


ck("ver_lt giống Api.verLt (thiếu số = 0, chuỗi rỗng = False)",
   ver_lt("1.44", "1.45") and not ver_lt("1.45", "1.45.0") and not ver_lt("1.45.0", "1.45")
   and ver_lt("1.245", "1.247") and not ver_lt("1.247", "1.247")
   and not ver_lt("", "1.247") and not ver_lt("1.245", ""))

s1 = sim_app(True, "1.245", {"min_app_android": "1.247", "min_app_play": ""}, outdated=False, play_has_update=False)
ck("CH Play 1.245 với min_app_android=1.247, min_app_play='' → không bị ép, UA có CBPlay",
   s1["ua"] == "BlueRobloxApp/1.245 CBPlay" and not s1["must_update"] and not s1["lock_app"], s1)

s2_no = sim_app(True, "1.245", {"min_app_android": "1.247", "min_app_play": "1.248"}, outdated=False, play_has_update=False)
s2_yes = sim_app(True, "1.245", {"min_app_android": "1.247", "min_app_play": "1.248"}, outdated=False, play_has_update=True)
s2_srv = sim_app(True, "1.245", {"min_app_android": "1.247", "min_app_play": "1.248"}, outdated=True, play_has_update=False)
ck("CH Play 1.245 < min_app_play=1.248: mustUpdate=True, CH Play chưa có bản mới + outdated=False → KHÔNG khoá; có bản mới hoặc outdated=True → khoá",
   s2_no["must_update"] and not s2_no["lock_app"]
   and s2_yes["must_update"] and s2_yes["lock_app"]
   and s2_srv["must_update"] and s2_srv["lock_app"],
   (s2_no, s2_yes, s2_srv))

s3 = sim_app(False, "1.246", {"min_app_android": "1.247", "min_app_play": ""}, outdated=False)
ck("Bản web 1.246 với min_app_android=1.247 → bị ép, UA không có CBPlay",
   s3["ua"] == "BlueRobloxApp/1.246" and s3["must_update"] and s3["lock_app"], s3)

print(f"\nKết quả: {OK[0]}/{OK[1]}")
sys.exit(0 if OK[0] == OK[1] else 1)

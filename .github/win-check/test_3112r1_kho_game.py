# -*- coding: utf-8 -*-
"""31/12r1 · #142 (chỉ máy thật, KHÔNG đụng Cloud Phone) — 🎮 Kho app máy thật có nhóm Game.
Bấm 1 chạm mở đúng trang game bản Việt Nam trên CH Play, đọc CH Play trả lời gì (uiautomator dump) rồi báo khách câu dễ hiểu.
Kiểm (không chạy adb / không mạng):
  1. realtools.play_say: đủ các câu tiếng Việt + tiếng Anh (device / country / missing / ok / login / rỗng), thứ tự ưu tiên, &#8217;, content-desc
  2. realtools.play_msg: mọi nhánh vi/en, có và không có model, có và không có alt/alt_en
  3. realtools.KHO_GAMES + KHO_GROUPS / KHO_GROUPS_EN: đủ 13 game đúng thứ tự, id/pkg không trùng nhau và không trùng KHO_APPS, pkg hợp lệ
  4. realphone/real_api.py: nhánh act == "play" gọi _play_open, _play_read hoạt động với shell giả, POST store có nhánh KHO_GAMES chỉ cho máy thật, GET có "groups"
  5. nguồn: số đời 2026123101, VER 31/12r1, MUST có _play_read / play_say, không lẫn kiểu xuống dòng, cpapi.py gốc không đổi
Chạy: python .github/win-check/test_3112r1_kho_game.py"""
import importlib.util, os, re, shutil, sys, tempfile, time, types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  OK:", name, flush=True)
    else:
        print("  HỎNG:", name, "→", str(extra)[:1000], flush=True)


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def xml_of(*nodes):
    """Dựng XML uiautomator giả: mỗi phần tử là chuỗi (text) hoặc tuple (text, content-desc)."""
    parts = ['<?xml version="1.0" encoding="UTF-8"?><hierarchy rotation="0">']
    for it in nodes:
        if isinstance(it, tuple):
            t, d = it
        else:
            t, d = it, ""
        parts.append(f'<node index="0" text="{t}" content-desc="{d}" class="android.widget.TextView" />')
    parts.append("</hierarchy>")
    return "".join(parts)


RT = load("realtools_3112r1", "windows/realtools.py")

home = tempfile.mkdtemp(prefix="cb_3112r1_h_")
os.makedirs(os.path.join(home, "logs"), exist_ok=True)
with open(os.path.join(home, "cloudphone.conf"), "w", encoding="utf-8") as fh:
    fh.write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\nEMU=none\n")
_env = {k: os.environ.get(k) for k in ("HOME", "CB_HOME", "USERPROFILE")}
os.environ.update(HOME=home, CB_HOME=home, USERPROFILE=home)
try:
    RA = load("real_api_3112r1", "realphone/real_api.py")
finally:
    for k, v in _env.items():
        if v is None: os.environ.pop(k, None)
        else: os.environ[k] = v
    shutil.rmtree(home, ignore_errors=True)

print("1. realtools.play_say")
ck("None / rỗng / không có nút → ''", RT.play_say(None) == "" and RT.play_say("") == "" and RT.play_say(xml_of("", "Mô tả game")) == "")

for s in (
    "Thiết bị của bạn không còn tương thích với phiên bản này.",
    "Ứng dụng này không tương thích với thiết bị của bạn.",
    "Ứng dụng này chỉ dùng được trên các thiết bị khác của bạn.",
    "Your device isn't compatible with this version.",
    "This app is not compatible with your device.",
    "Your device is no longer compatible with this version.",
    "This app is only available on your other devices.",
    "This app won't work on your device.",
):
    ck(f"device: {s[:48]}", RT.play_say(xml_of(s)) == "device", RT.play_say(xml_of(s)))

for s in (
    "Mục này không có sẵn ở quốc gia của bạn.",
    "Ứng dụng này không có ở quốc gia của bạn.",
    "This item isn't available in your country.",
    "This app is not available in your country.",
):
    ck(f"country: {s[:48]}", RT.play_say(xml_of(s)) == "country", RT.play_say(xml_of(s)))

for s in (
    "Không tìm thấy mục nào.",
    "Item not found.",
    "We're sorry, the requested URL was not found on this server.",
):
    ck(f"missing: {s[:48]}", RT.play_say(xml_of(s)) == "missing", RT.play_say(xml_of(s)))

for s in ("Cài đặt", "Mở", "Chơi", "Cập nhật", "Đăng ký trước",
          "Install", "Open", "Play", "Update", "Pre-register",
          "Cài đặt trên điện thoại", "Cài đặt trên điện thoại này", "Install on phone", "Install on phone (SM-G965F)"):
    ck(f"ok: {s}", RT.play_say(xml_of(s)) == "ok", RT.play_say(xml_of(s)))

ck("Chơi trên máy tính qua Google Play Games… KHÔNG phải ok",
   RT.play_say(xml_of("Chơi trên máy tính qua Google Play Games trên máy tính")) == "",
   RT.play_say(xml_of("Chơi trên máy tính qua Google Play Games trên máy tính")))
ck("Chơi trên máy tính + Mục này không có sẵn ở quốc gia của bạn → country",
   RT.play_say(xml_of("Chơi trên máy tính qua Google Play Games…", "Mục này không có sẵn ở quốc gia của bạn.")) == "country")
ck("Chơi + Không tìm thấy mục nào. + Thử lại → missing",
   RT.play_say(xml_of("Chơi", "Không tìm thấy mục nào.", "Thử lại")) == "missing")
for s in ("Gỡ cài đặt", "Uninstall"):
    ck(f"« {s} » (game đã có trong máy) → have", RT.play_say(xml_of("Chơi" if s[0] == "G" else "Play", s)) == "have")
ck("have: báo đã có trong máy, không bảo bấm Cài đặt (vi/en)",
   RT.play_msg({"name": "Free Fire"}, "have") == (True, "✅ Free Fire đã có trong máy. Mở từ màn hình chính; nếu CH Play hiện nút « Cập nhật » thì bấm cập nhật trước.")
   and RT.play_msg({"name": "Free Fire"}, "have", en=True)[1].startswith("✅ Free Fire is already on the phone."))
ck("Gỡ cài đặt + không còn tương thích → device",
   RT.play_say(xml_of("Gỡ cài đặt", "Thiết bị của bạn không còn tương thích với phiên bản này.")) == "device")
ck("&#8217; trong tiếng Anh (device / country / missing)",
   RT.play_say(xml_of("Your device isn&#8217;t compatible with this version.")) == "device"
   and RT.play_say(xml_of("This app won&#8217;t work on your device.")) == "device"
   and RT.play_say(xml_of("This item isn&#8217;t available in your country.")) == "country"
   and RT.play_say(xml_of("We&#8217;re sorry, the requested URL was not found on this server.")) == "missing")
ck("content-desc cũng được đọc (device / ok)",
   RT.play_say(xml_of(("", "Your device isn&#8217;t compatible with this version."))) == "device"
   and RT.play_say(xml_of(("", "Cài đặt"))) == "ok")
ck("login (Đăng nhập / Sign in) và ok thắng login",
   RT.play_say(xml_of("Đăng nhập")) == "login"
   and RT.play_say(xml_of("Sign in")) == "login"
   and RT.play_say(xml_of("Cài đặt", "Đăng nhập")) == "ok"
   and RT.play_say(xml_of("Install", "Sign in")) == "ok")

print("2. realtools.play_msg")
APP_G = next(g for g in RT.KHO_GAMES if g["id"] == "g-kgvn")
APP_P = next(g for g in RT.KHO_GAMES if g["id"] == "g-petit")

ck("ok vi/en",
   RT.play_msg(APP_G, "ok", "SM-G965F", False) == (True, "✅ Đã mở CH Play: Liên Quân Mobile. Bấm « Cài đặt » trên màn hình máy để tải về.")
   and RT.play_msg(APP_G, "ok", "", True) == (True, "✅ Google Play is open at Liên Quân Mobile. Tap Install on the phone screen."))
ck("login vi/en",
   RT.play_msg(APP_G, "login", "SM-G965F", False) == (True, "Đã mở CH Play. Hãy đăng nhập tài khoản Google trên máy rồi bấm « Cài đặt ».")
   and RT.play_msg(APP_G, "login", "", True) == (True, "Google Play is open. Sign in with a Google account on the phone, then tap Install."))
ck("rỗng vi/en",
   RT.play_msg(APP_G, "", "SM-G965F", False) == (True, "Đã mở CH Play: Liên Quân Mobile. Xem màn hình máy để cài.")
   and RT.play_msg(APP_G, "", "", True) == (True, "Google Play is open at Liên Quân Mobile. Check the phone screen."))
ck("device vi không model / có model",
   RT.play_msg(APP_G, "device", "", False) == (False, "Liên Quân Mobile: nhà phát hành không cho dòng máy này cài. Đây là giới hạn của game, không phải lỗi máy.")
   and RT.play_msg(APP_G, "device", "SM-G965F", False) == (False, "Liên Quân Mobile: nhà phát hành không cho dòng máy này (SM-G965F) cài. Đây là giới hạn của game, không phải lỗi máy."))
ck("device en không model / có model",
   RT.play_msg(APP_G, "device", "", True) == (False, "Liên Quân Mobile: the publisher doesn't allow this phone model. This is the game's limit, not a fault of the phone.")
   and RT.play_msg(APP_G, "device", "SM-G965F", True) == (False, "Liên Quân Mobile: the publisher doesn't allow this phone model (SM-G965F). This is the game's limit, not a fault of the phone."))
ck("device kèm alt / alt_en (g-petit)",
   RT.play_msg(APP_P, "device", "SM-G965F", False) == (False, "Hành Tinh Bé (Petit Planet): nhà phát hành không cho dòng máy này (SM-G965F) cài. Đây là giới hạn của game, không phải lỗi máy. Game cần Galaxy S10 trở lên; bản tải từ nơi khác cũng không vào được. Có bản cho máy tính (PC).")
   and RT.play_msg(APP_P, "device", "", True) == (False, "Hành Tinh Bé (Petit Planet): the publisher doesn't allow this phone model. This is the game's limit, not a fault of the phone. It needs a Galaxy S10 or newer; copies from other sites won't open either. A PC version is available."))
ck("country vi/en",
   RT.play_msg(APP_G, "country", "SM-G965F", False) == (False, "Liên Quân Mobile: không có ở quốc gia của tài khoản Google đang đăng nhập. Hãy dùng tài khoản Google Việt Nam.")
   and RT.play_msg(APP_G, "country", "", True) == (False, "Liên Quân Mobile: not available in the country of the signed-in Google account. Use a Vietnam account for this edition."))
ck("missing vi/en",
   RT.play_msg(APP_G, "missing", "SM-G965F", False) == (False, "Liên Quân Mobile: CH Play không có trang của game này.")
   and RT.play_msg(APP_G, "missing", "", True) == (False, "Liên Quân Mobile: Google Play has no page for this game."))

print("3. KHO_GAMES & KHO_GROUPS")
WANT_IDS = ["g-kgvn", "g-ff", "g-ffmax", "g-pubgvn", "g-roblox", "g-wildrift", "g-tft", "g-fcm", "g-genshin", "g-zzz", "g-playtogether", "g-vltkm", "g-petit"]
g_ids = [g["id"] for g in RT.KHO_GAMES]
g_pkgs = [g["pkg"] for g in RT.KHO_GAMES]
a_ids = {a["id"] for a in RA.KHO_APPS}
a_pkgs = {a["pkg"] for a in RA.KHO_APPS}
pkg_rx = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")
ck("đủ 13 game đúng thứ tự", g_ids == WANT_IDS, g_ids)
ck("id và pkg không trùng nhau", len(g_ids) == len(set(g_ids)) and len(g_pkgs) == len(set(g_pkgs)))
ck("id và pkg không trùng KHO_APPS", not (set(g_ids) & a_ids) and not (set(g_pkgs) & a_pkgs))
ck("mọi pkg đúng dạng tên gói và đủ khoá bắt buộc",
   all(pkg_rx.fullmatch(g["pkg"]) and g["src"] == "play" and g["grp"] == "game" and g["name"] and g["icon"] and g["desc"] and g["desc_en"] for g in RT.KHO_GAMES))
ck("KHO_GROUPS và KHO_GROUPS_EN đúng id/icon/name",
   RT.KHO_GROUPS == [{"id": "tool", "name": "Công cụ", "icon": "🧰"}, {"id": "game", "name": "Game", "icon": "🎮"}]
   and RT.KHO_GROUPS_EN == [{"id": "tool", "name": "Tools", "icon": "🧰"}, {"id": "game", "name": "Games", "icon": "🎮"}])

print("4. realphone/real_api.py")
RA_SRC = rd("realphone/real_api.py")
i_play = RA_SRC.index('if act == "play" and self.command == "POST":')
sec_play = RA_SRC[i_play:RA_SRC.index('if act == "gps"', i_play)]
ck("nhánh act == 'play' gọi _play_open", "_play_open(port, pkg)" in sec_play, sec_play)

i_open = RA_SRC.index("def _play_open(port, pkg):")
sec_open = RA_SRC[i_open:RA_SRC.index("def _play_read(", i_open)]
ck("_play_open giữ đúng lệnh mở CH Play + chú thích 29/12 · #131",
   "29/12 · #131" in sec_open and "am start $D -p com.android.vending $V" in sec_open and "am start $D $V ;; esac" in sec_open and "market://details?id=" in sec_open)

i_get = RA_SRC.index('if act == "store" and self.command == "GET":')
i_post = RA_SRC.index('if act == "store" and self.command == "POST" and isinstance(sbody.get("id"), str):', i_get)
i_post2 = RA_SRC.index('if act == "store" and self.command == "POST":', i_post + 10)
sec_get = RA_SRC[i_get:i_post]
sec_post = RA_SRC[i_post:i_post2]
ck('GET store có "groups", KHO_GAMES chỉ cho máy thật và lọc real_block',
   'p.get("real_device")' in sec_get and "KHO_GAMES" in sec_get and '"groups"' in sec_get and "check_package" in sec_get and '"grp"' in sec_get)
ck("POST store có nhánh KHO_GAMES chỉ cho máy thật, qua real_block, gọi _play_open + _play_read + play_msg",
   'p.get("real_device")' in sec_post and "KHO_GAMES" in sec_post and "check_package" in sec_post
   and "_play_open(" in sec_post and "_play_read(" in sec_post and "play_msg(" in sec_post and "ro.product.model" in sec_post)

# Thử _play_read với shell giả (không gọi adb thật)
_orig_sh, _orig_time = RA.shell, RA.time
RA.time = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("_")})
RA.time.sleep = lambda s: None
try:
    seq = iter([RuntimeError("timeout"), types.SimpleNamespace(stdout=b"", stderr=b""),
                types.SimpleNamespace(stdout=xml_of("Cài đặt").encode("utf-8"), stderr=b"")])
    dem = [0]
    def _fake_sh(port, cmd, timeout=60):
        dem[0] += 1
        v = next(seq)
        if isinstance(v, Exception): raise v
        return v
    RA.shell = _fake_sh
    ck("_play_read bỏ qua lỗi/rỗng và trả kết quả ngay khi đọc được", RA._play_read("S1", tries=5) == "ok" and dem[0] == 3, dem[0])
    RA.shell = lambda port, cmd, timeout=60: types.SimpleNamespace(stdout=b"", stderr=b"")
    ck("_play_read hết lượt trả ''", RA._play_read("S1", tries=2) == "")
finally:
    RA.shell, RA.time = _orig_sh, _orig_time

print("5. Nguồn & phiên bản")
S = rd("realphone/sua-may-that.py")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("cb-gen 3 tệp đều >= 2026123101",
   all(gen(rd(p)) >= 2026123101 for p in ("realphone/real_api.py", "windows/realtools.py", "realphone/sua-may-that.py")))
ck("sua-may-that.py có VER 31/12r1, nhật ký 31/12r1, MUST _play_read & play_say",
   '31/12r1 — 🎮 #142' in S and '"def _play_read("' in S and '"def play_say("' in S
   and bool(re.search(r'(?m)^VER = "(?:31/12r1|\d\d/\d\dr\d+)"', S)))
def mot_kieu(p):
    with open(os.path.join(ROOT, p), "rb") as fh: b = fh.read()
    return b.count(b"\n") in (b.count(b"\r\n"), len(re.findall(rb"(?<!\r)\n", b)))
ck("3 tệp chính không lẫn 2 kiểu xuống dòng",
   all(mot_kieu(p) for p in ("realphone/sua-may-that.py", "realphone/real_api.py", "windows/realtools.py")))
ck("Cloud Phone (cpapi.py ở gốc) không bị đụng", "KHO_GAMES" not in rd("cpapi.py") and "_play_read" not in rd("cpapi.py"))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

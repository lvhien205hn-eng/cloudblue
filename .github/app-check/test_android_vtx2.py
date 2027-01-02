# -*- coding: utf-8 -*-
"""12/12a · #107–#111 VTX2 "Ví Thẻ Xếp" — app Android (SPEC VTX2 §7). Kiểm tĩnh:
   font Be Vietnam Pro nhúng sẵn · 4 sản phẩm đúng thứ tự + tên · thanh dưới 5 mục (giữ số tab cũ) · màn điều khiển: thanh 6 nút,
   ngăn kéo Công cụ ĐỦ khoá (24 máy PC + 44 điện thoại của bảng cũ, lọc theo KHOÁ), dải trên (số dư · ping · hạn đỏ/vàng) ·
   công tắc ui_classic · nhắc hạn đủ 9 mốc · chuyển động (EASE · tắt hoạt ảnh).
   Chạy:  python .github/app-check/test_android_vtx2.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
APP = os.path.join(ROOT, "android-app", "app", "src", "main")
JAVA = os.path.join(APP, "java", "shop", "blueroblox", "app")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
UI = rd(JAVA, "Ui.java")
HOME = rd(JAVA, "Home.java")
MA = rd(JAVA, "MainActivity.java")
CA = rd(JAVA, "ControlActivity.java")
TD = rd(JAVA, "ToolDrawer.java")
EA = rd(JAVA, "ExpiryAlarm.java")
API = rd(JAVA, "Api.java")
OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

def method(src, sig):
    """Thân hàm theo cặp ngoặc nhọn (bỏ qua ngoặc trong chuỗi "…" / '…' và chú thích //)."""
    i = src.find(sig)
    if i < 0: return ""
    j = src.find("{", i)
    if j < 0: return ""
    d, k, n = 0, j, len(src)
    while k < n:
        ch = src[k]
        if ch == "/" and src.startswith("//", k):
            k = src.find("\n", k)
            if k < 0: break
            continue
        if ch == "/" and src.startswith("/*", k):
            k = src.find("*/", k + 2)
            if k < 0: break
            k += 2
            continue
        if ch in "\"'":
            q = ch; k += 1
            while k < n and src[k] != q:
                k += 2 if src[k] == "\\" else 1
        elif ch == "{": d += 1
        elif ch == "}":
            d -= 1
            if d == 0: return src[i:k + 1]
        k += 1
    return ""

print("1. Font Be Vietnam Pro (#107)")
FONTS = ["Regular", "Medium", "SemiBold", "Bold", "ExtraBold"]
fdir = os.path.join(APP, "assets", "fonts")
miss = [f for f in FONTS if not os.path.isfile(os.path.join(fdir, "BeVietnamPro-%s.ttf" % f))]
ck("assets/fonts có đủ 5 nét BeVietnamPro-{Regular,Medium,SemiBold,Bold,ExtraBold}.ttf + OFL.txt",
   not miss and os.path.isfile(os.path.join(fdir, "OFL.txt")), miss)
ck("Ui nạp font từ assets (\"fonts/BeVietnamPro-\") theo 5 nét W400…W800",
   '"fonts/BeVietnamPro-"' in UI and all('"%s"' % f in UI for f in FONTS) and "W400 = 0, W500 = 1, W600 = 2, W700 = 3, W800 = 4" in UI)
left = [f for f in os.listdir(JAVA) if f.endswith(".java") and "sans-serif-medium" in rd(JAVA, f)]
ck("không còn phông hệ thống \"sans-serif-medium\" trong mã Android", not left, left)

print("2. 4 sản phẩm + thanh dưới 5 mục (giữ số tab cũ)")
m = re.search(r"static final String\[\]\[\] PROD = \{(.*?)\};", HOME, re.S)
names = re.findall(r'\{"[^"]*", "([^"]+)"', m.group(1)) if m else []
ck("Home.PROD đúng thứ tự: Cloud Phone · VPS GPU · VPS ảo hoá · Cloud thật", names == ["Cloud Phone", "VPS GPU", "VPS ảo hoá", "Cloud thật"], names)
ck("Home.TAB giữ số tab cũ 1 / 3 / 4 + tab mới Cloud thật", "static final int[] TAB = {1, 3, 4, MainActivity.T_REAL};" in HOME)
ck("MainActivity: T_HOME = 5, T_REAL = 6 (tab cũ 0–4 giữ nguyên số)", "static final int T_HOME = 5, T_REAL = 6;" in MA)
ck("thanh dưới 5 mục Trang chủ · Máy của tôi · Thuê máy · Nạp tiền · Tài khoản → VNAV = {T_HOME, 0, 1, -1, 2}",
   "private static final int[] VNAV = {T_HOME, 0, 1, -1, 2};" in MA
   and all(s in MA for s in ('Ui.L("Trang chủ", "Home")', 'Ui.L("Máy của tôi", "My devices")', 'Ui.L("Thuê máy", "Rent")', 'Ui.L("Nạp tiền", "Top up")', 'Ui.L("Tài khoản", "Account")')))
ck("giao diện cũ giữ thanh 5 tab cũ (0 · 1 · 3 · 4 · 2)", bool(re.search(r"if \(vtx\) vtxBar\(bar\);[^\n]*\n\s*else for \(int i : new int\[\]\{0, 1, 3, 4, 2\}\)", MA)))
ck("Trang chủ renderHome + thẻ \"Từ X đ/ngày\" của Thuê máy", "void renderHome()" in MA and 'Ui.L("Từ ", "From ") + Ui.vnd(v) + Ui.L("/ngày", "/day")' in MA
   and "static double from(MainActivity a, int k)" in HOME and "static String[] stock(MainActivity a, int k)" in HOME)

print("3. Màn điều khiển — thanh 6 nút")
nav = method(CA, "private void vtxNav()")
order = [nav.find(s) for s in ('Ui.L("Quay lại", "Back")', 'Ui.L("Màn chính", "Home")', 'Ui.L("Đa nhiệm", "Recents")',
                               'Ui.L("Bàn phím", "Keyboard")', 'Ui.L("Dán chữ", "Paste")', 'Ui.L("Công cụ", "Tools")')]
ck("vtxNav: 6 nút đúng thứ tự Quay lại · Màn chính · Đa nhiệm · Bàn phím · Dán chữ · Công cụ", nav and min(order) >= 0 and order == sorted(order), order)
ck("6 nút gọi đúng việc: cmd back / home (PC: win) / recents · kbShow · pasteFromPhone · tools (ngăn kéo)",
   all(s in nav for s in ('cmd("back")', 'cmd(pc ? "win" : "home")', 'cmd("recents")', "this::pasteFromPhone", "this::tools"))
   and ("this::kbToggleManual" in nav or "kbShow(!(kbOpen && imeUp))" in nav))      # 17/12f · #248: nút ⌨ đi qua kbToggleManual (đánh dấu khách tự bấm)
ck("máy PC: 3 nút đầu Esc · ⊞ Windows · ▢ Win+Tab (như cũ)", '{pc ? "Esc" : "◁"' in nav and '{pc ? "⊞" : "○"' in nav and '"Win+Tab"' in nav)
ck("Công cụ nổi bật + GIỮ LÂU = xoay nhanh (PC: kiểu chạm · xoay)", "Ui.gloss(14)" in nav and "quickRotate()" in nav and "pcView()" in nav)
ck("giao diện mới dùng vtxNav, giao diện cũ giữ thanh 5 nút cũ (◁ ○ ▢ 🔄 ⋯)",
   "if (vtx) vtxNav();" in CA and 'navBar.addView(barBtn("⋯", Ui.L("Công cụ", "Tools"), v -> tools())' in CA
   and 'navBar.addView(barBtn(pc ? "🖐" : "🔄"' in CA)
oc = method(CA, "protected void onCreate(Bundle b)")
ck("ControlActivity đọc công tắc ui_classic SAU Ui.init (giữ mốc 06/12j)", "vtx = !Ui.classic(this);" in oc and oc.find("Ui.init(this);") < oc.find("vtx = !Ui.classic(this);"))

print("4. Ngăn kéo Công cụ — đủ khoá, lọc theo khoá")
items = method(CA, "private Object[][] toolItems()")
pcp, php = (items.split("} : new Object[][]{", 1) + [""])[:2]
key_re = r'^\s*\{"([a-z0-9_]+)",'
PC_KEYS = re.findall(key_re, pcp, re.M)
PH_KEYS = re.findall(key_re, php, re.M)
EXP_PC = ["pcview", "swr", "win", "alttab", "altf4", "taskmgr", "macro", "explorer", "desktop", "enter", "mute", "vol_up", "vol_down",
          "kb", "kbfab", "paste", "copyin", "clipsync", "typetx", "quality", "vpn", "stats", "disp", "hide", "multi", "reload"]
EXP_PH = ["macro", "vol_up", "vol_down", "power", "rotate", "swr", "keep", "swidth", "notif", "shot", "kb", "kbfab", "kbauto", "paste", "copyin", "clipsync",
          "typetx", "web", "apkfile", "apklink", "store", "apps", "clone", "winmini", "winsplit", "wintile", "winfull", "winrefit", "wingrow",
          "winshrink", "dpibig", "dpismall", "winwide", "gps", "device", "root", "rootall", "vpn", "proxy", "quality", "fps", "stats", "disp", "hide",
          "swphone", "multi", "android", "chgsrv", "reload", "reboot"]
ck("toolItems: máy PC đủ 26 công cụ đúng thứ tự bảng cũ (khoá ổn định)", PC_KEYS == EXP_PC, PC_KEYS)
ck("toolItems: điện thoại đủ 50 công cụ đúng thứ tự bảng cũ (khoá ổn định) · + Chia đôi màn hình + Đổi thiết bị + Tự hiện bàn phím + Thay đổi IP máy", PH_KEYS == EXP_PH, PH_KEYS)
LABELS = ["Kiểu chạm · xoay", "Nút Windows", '"Alt + Tab"', '"Alt + F4"', '"Task Manager"', '"File Explorer"', "Màn hình nền", '"Enter"',
          "Tắt tiếng", "Tăng âm", "Giảm âm", "Tắt/mở màn", "Xoay màn", "Dải vuốt: ", "Giữ kết nối 5p: ", "Độ rộng nhỏ nhất", "Thông báo",
          "Chụp màn", "Bàn phím", "Nút ⌨️ nổi", "Dán chữ vào máy", "Copy từ máy", "Gõ chữ", "Mở web", "Cài APK", "Cài từ link", "Kho app",
          "Ứng dụng", '"Clone tab"', "Thu nhỏ tab", "Chia đôi màn hình", "Sắp xếp tab", "Phóng to tab", "Vừa khung", "Cửa sổ to", "Cửa sổ nhỏ", "Hiển thị to",
          "Hiển thị nhỏ", "Màn rộng", "Vị trí GPS", '"Root"', "Root toàn máy", '"Proxy"', "Chất lượng · FPS", "Chất lượng", "Thông số",
          "dispMenuLabel()", "Ẩn thanh", "Đổi máy", "Nhiều máy", "Đổi Android / máy chủ", "Đổi máy chủ", "Tải lại hình", "Khởi động lại", "Tự động click"]
ck("giữ NGUYÊN nhãn cũ của mọi công cụ", all(l in items for l in LABELS), [l for l in LABELS if l not in items])
grp = re.findall(r'^\s*\{"[a-z0-9_]+", [^\n]*?, (SC|AU|TX|FI|WI|MA|NE|AT), \(Runnable\)', items, re.M)
ck("mỗi công cụ có nhóm ngăn kéo (76 dòng · + Chia đôi màn hình + Đổi thiết bị + Tự hiện bàn phím + Tự chuyển chữ đã copy)", len(grp) == 76, len(grp))
old = method(CA, "private void tools()")
ck("tools(): giao diện mới → ngăn kéo; giao diện cũ → bảng lưới cũ đọc cùng danh mục + toolShown(khoá)",
   "if (vtx) { toolDrawer(); return; }" in old and "for (Object[] it : toolItems())" in old and "if (!toolShown((String) it[0])) continue;" in old
   and "Ui.sheet(this, Ui.L(\"Công cụ\", \"Tools\"), g)" in old)
ck("bỏ lọc theo CHỮ NHÃN đã dịch (noReal / rootAllLabel / \"⇅\".equals)", "rootAllLabel" not in CA and "noReal" not in CA and '"⇅".equals(it[0])' not in CA)
sh = method(CA, "private boolean toolShown(String k)")
ck("toolShown: CH Play ẩn clone · root · rootall · proxy",
   'Api.PLAY && ("clone".equals(k) || "root".equals(k) || "rootall".equals(k) || "proxy".equals(k))' in sh)
ck("toolShown: Root toàn máy chỉ máy thật · máy thật chỉ ẩn Đổi Android / Đổi máy chủ (bật Dải vuốt + Menu tab như Cloud Phone)",
   '(!real || pc) && "rootall".equals(k)' in sh and 'real && !pc && ("android".equals(k) || "chgsrv".equals(k))' in sh and '"swr".equals(k)' not in sh)
tl = method(CA, "private List<ToolDrawer.Tool> toolList()")
ck("ngăn kéo = toolItems() + toolExtras(), cùng toolShown (phủ ĐỦ khoá bảng cũ)",
   "new Object[][][]{toolItems(), toolExtras()}" in tl and "if (toolShown((String) it[0]))" in tl)
ex = method(CA, "private Object[][] toolExtras()")
EXK = re.findall(key_re, ex, re.M)
ck("mục riêng ngăn kéo: Xoay nhanh · Âm thanh máy · Menu tab · Gia hạn máy này · Thông tin máy · Về danh sách máy",
   all(k in EXK for k in ("qrot", "aud", "winmenu", "renew", "minfo", "list")) and "Gia hạn máy này" in ex and "Thông tin máy" in ex and "Về danh sách máy" in ex, EXK)
ck("công tắc có trạng thái Bật/Tắt (dải vuốt · giữ kết nối · thông số · nút ⌨️ nổi · âm thanh)",
   all(s in items + ex for s in ("this::toggleSwr, swrOn}", "this::toggleKeep, keepOn}", "this::toggleStats, showStats}", "this::toggleKbFab, kf}", "this::toggleAudio, audioOn}")))
G = re.search(r"static final String\[\]\[\] GROUPS = \{(.*?)\};", TD, re.S)
gn = re.findall(r'\{"([^"]+)", "', G.group(1)) if G else []
ck("8 nhóm có nhãn đúng SPEC 2.7", gn == ["Màn hình", "Âm thanh", "Bàn phím & chữ", "Tệp & ứng dụng", "Cửa sổ / Tab", "Máy", "Kết nối", "Tự động (macro)"], gn)
ck("ô \"Tìm công cụ…\" so bỏ dấu (Home.fold — Normalizer NFD, đ→d) · KHÔNG tự focus",
   'Ui.L("Tìm công cụ…", "Search tools…")' in TD and "Home.fold(search.getText()" in TD and "Home.fold(t.name()" in TD and "requestFocus" not in TD
   and "java.text.Normalizer.Form.NFD" in HOME and "Character.NON_SPACING_MARK" in HOME)
ck("\"Hay dùng\" 4 khoá gần nhất lưu SharedPreferences (PC / điện thoại riêng)",
   "RECENT_MAX = 4" in TD and 'Ui.L("Hay dùng", "Recent")' in TD and '"vtx_recent_pc" : "vtx_recent"' in TD and "pref.edit().putString(recentKey()" in TD)
ck("trượt từ phải ~82% + nền mờ: translationX + withLayer() + Ui.EASE · tắt hoạt ảnh → hiện ngay",
   "Math.round(screenW * 0.82f)" in TD and ".translationX(0f)" in TD and ".withLayer()" in TD and "Ui.EASE" in TD and "Ui.motion(a)" in TD and "Gravity.END" in TD)
hb = method(CA, "private boolean handleBack()")
ck("Back đóng ngăn kéo trước · ngăn kéo mở thì không gửi phím sang máy",
   hb.find("drawer.isOpen()") >= 0 and hb.find("drawer.isOpen()") < hb.find("if (!full) return false;")
   and "if (drawer != null && drawer.isOpen()) return false;" in method(CA, "private boolean hardwareKey(KeyEvent e)"))

print("5. Dải trên — số dư · ping · FPS · hạn đỏ / vàng (#111)")
tk = method(CA, "private void vtxTick()")
ck("số dư CHỈ đọc Api.lastProfile đã có (không gọi API theo vòng lặp)",
   "Api.lastProfile" in tk and "Api.get(" not in tk and "Api.profile()" not in tk and "static volatile JSONObject lastProfile" in API and "lastProfile = p;" in API)
ck("ping + FPS + mức nét trên dải (cập nhật mỗi giây qua netTick + khi ping đổi)",
   'ping + " ms"' in tk and '" FPS"' in tk and "vtxTick();" in method(CA, "private void paintBall()") and "vtxTick();" in CA[CA.find("private final Runnable netTick"):CA.find("private final Runnable netTick") + 400])
ck("hạn máy đang dùng: ≤ 24 giờ ĐỎ · ≤ 48 giờ VÀNG \"Hết hạn sau HH:MM:SS · Gia hạn\"",
   "Home.ctl(phone, pc, id)" in tk and "m.warn() ? m.lvl() : 0" in tk and 'Ui.L("Hết hạn sau ", "Expires in ")' in tk and 'Ui.L("Gia hạn ›", "Renew ›")' in tk
   and "lv == 2 ? Ui.BAD : Ui.WAIT" in tk and "rem <= H24) return 2;" in HOME and "rem <= H48) return 1;" in HOME)
ck("Gia hạn / Nạp mở app đúng hộp (extra renew + T_HOME · topup)",
   '.putExtra("tab", MainActivity.T_HOME).putExtra("renew", pc ? "pc:" + id : id)' in CA and '.putExtra("topup", true)' in CA)
ck("không hiện UDP/TCP cho khách trên dải trên", "UDP" not in tk and "TCP" not in tk and "direct" not in tk)

print("6. Công tắc giao diện cũ + nhắc hạn + chuyển động")
ck("Ui.classic / setClassic đọc-ghi SharedPreferences \"ui\" › ui_classic", '.getBoolean("ui_classic", false)' in UI and '.putBoolean("ui_classic", on)' in UI)
ck("Tài khoản › Giao diện có công tắc \"Dùng giao diện cũ\" → Ui.setClassic + vẽ lại", 'Ui.L("Dùng giao diện cũ", "Use the classic layout")' in MA and "Ui.setClassic(this, on);" in MA and "recreate()" in MA)
ck("MainActivity đọc ui_classic", "vtx = !Ui.classic(this);" in MA)
mk = re.search(r"static final long\[\] MARKS = \{([^}]*)\};", EA)
ck("ExpiryAlarm đủ 9 mốc 48h · 36h · 24h · 18h · 12h · 6h · 3h · 1h · 15 phút",
   mk and re.sub(r"\s", "", mk.group(1)) == "48*HOUR,36*HOUR,24*HOUR,18*HOUR,12*HOUR,6*HOUR,3*HOUR,HOUR,15*60000L", mk and mk.group(1))
ck("thông báo nhắc hạn có nút Gia hạn mở app đúng máy (T_HOME + renew)", 'putExtra("tab", MainActivity.T_HOME)' in EA and '"renew"' in EA)
ck("chuyển động: PathInterpolator(.2f, .8f, .2f, 1f) · tắt hoạt ảnh (ANIMATOR_DURATION_SCALE) · đổi tab crossfade 150ms",
   "new android.view.animation.PathInterpolator(.2f, .8f, .2f, 1f)" in UI and "ANIMATOR_DURATION_SCALE" in UI and "Ui.fadeIn(content, 150)" in MA)

print("7. #18 · 23/12m — đầu trang gọn + Thẻ ví gọn")
moc = method(MA, "protected void onCreate(Bundle b)")
p_logo, p_chips = moc.find("top.addView(logo"), moc.find("top.addView(chips")
p_gone = moc.find("if (vtx) chips.setVisibility(View.GONE);")
p_th, p_root = moc.find("top.addView(th"), moc.find("root.addView(top")
ck("onCreate: ẩn hàng chips ở giao diện mới (sau top.addView(chips, trước root.addView(top) · giữ thứ tự logo → chips → th",
   min(p_logo, p_chips, p_gone, p_th, p_root) >= 0 and p_logo < p_chips < p_gone < p_root and p_chips < p_th < p_root,
   (p_logo, p_chips, p_gone, p_th, p_root))
ck("giao diện cũ còn đủ 2 ô balTop / blueTop trong chips",
   all(s in moc for s in ("balTop = Ui.pill(", "blueTop = Ui.pill(", "chips.addView(balTop", "chips.addView(blueTop")))
wc = method(MA, "private View walletCard()")
ck('walletCard: bỏ nút trùng "Mã giảm giá" ở hàng 3 · Offers.sheet(this) xuất hiện đúng 1 lần',
   'Ui.L("Mã giảm giá", "Coupons"), Ui.GHOST' not in wc and wc.count("Offers.sheet(this)") == 1,
   wc.count("Offers.sheet(this)"))
ck("walletCard: giữ đủ openTopup(), Blue.sheet(this), refresh()",
   all(s in wc for s in ("openTopup()", "Blue.sheet(this)", "refresh()")))
ck("walletCard: nút Nạp tiền 1 dòng, minWidth 132dp, thêm bằng Ui.wrap() (không co)",
   all(s in wc for s in ("tp.setSingleLine(true)", "tp.setMinWidth(Ui.dp(132))", "tp.setMinimumWidth(Ui.dp(132))", "bt.addView(tp, Ui.wrap())")))
ck("walletCard: chip Blue 1 dòng + rút … + cao 46dp + bọc FrameLayout thêm bằng Ui.weight(1)",
   all(s in wc for s in ("wBlue.setSingleLine(true)", "wBlue.setEllipsize(android.text.TextUtils.TruncateAt.END)",
                         "wBlue.setMinHeight(Ui.dp(46))", "new FrameLayout(this)",
                         "Gravity.CENTER_VERTICAL | (Api.SHOP ? Gravity.END : Gravity.START)", "bt.addView(fb, Ui.weight(1))")))
wbt = method(MA, "private CharSequence wBlueText()")
bc = method(MA, "void blueChanged()")
ck('wBlueText() mang chấm « • » khi có nhiệm vụ và được dùng ở cả walletCard() lẫn blueChanged()',
   'Blue.todo() > 0 ? " •" : ""' in wbt and "wBlueText()" in wc and "wBlueText()" in bc)
cn_top = wc[:wc.find("wBal = null")] if "wBal = null" in wc else ""
ck('walletCard hàng 1: nc == 0 hiện nhãn "Mã giảm giá" / "Coupons" (không hiện "0 mã giảm giá")',
   "nc > 0" in cn_top and 'Ui.L("Mã giảm giá", "Coupons")' in cn_top)
BLUE = rd(JAVA, "Blue.java")
itx = method(BLUE, "static String introText(boolean vtx)")
ck("câu chỉ đường tới 💎: đủ câu mới (VI+EN) cho giao diện mới + giữ câu cũ + Blue.intro gọi introText(a.vtx)",
   all(s in bc for s in (
       "💎 Hôm nay chưa điểm danh — bấm 💎 Blue trên Thẻ ví (Trang chủ) để nhận +",
       "💎 Check in today — tap 💎 Blue on the wallet card (Home) for +",
       "💎 Hôm nay chưa điểm danh — bấm 💎 ở trên để nhận +",
       "💎 Check in today — tap 💎 at the top for +",
   ))
   and all(s in itx for s in (
       "Xem lại bất cứ lúc nào: bấm 💎 Blue trên Thẻ ví ở Trang chủ.",
       "Tap 💎 Blue on the wallet card (Home) any time to see this again.",
       "Xem lại bất cứ lúc nào: bấm 💎 ở trên cùng.",
       "Tap 💎 at the top any time to see this again.",
   ))
   and "introText(a.vtx)" in BLUE)

# 23/12p (#21) · cỡ chữ & nút MẶC ĐỊNH 80 % cho khách chưa tự chỉnh (trước 100 %) — khách đã lưu cỡ riêng thì giữ nguyên
print("8. Cỡ chữ & nút mặc định 80 % (#21)")
ck("Ui: SCALE_DEF = 80, nằm trong khoảng thanh kéo, đúng bước 5 %",
   bool(re.search(r"public static final int SCALE_DEF = 80;", UI)) and "SCALE_MIN = 80, SCALE_MAX = 130, SCALE_STEP = 5" in UI)
ck("Ui.scalePct: chưa lưu thì lấy SCALE_DEF (không còn số 100 cứng), đã lưu thì giữ",
   'int v = SCALE_DEF;' in UI and 'getInt("scale", SCALE_DEF)' in UI and 'getInt("scale", 100)' not in UI)
ck("Ui.fitFont: chữ hệ thống > 100 % → ghi đè đúng 1 trường fontScale = 1 (Configuration rỗng, không chép cấu hình cũ)",
   bool(re.search(r"public static void fitFont\(android\.view\.ContextThemeWrapper w, Context base\) \{\s+try \{\s+if \(base\.getResources\(\)\.getConfiguration\(\)\.fontScale > 1\.001f\) \{\s+"
                  r"Configuration o = new Configuration\(\);\s+o\.fontScale = 1f;\s+w\.applyOverrideConfiguration\(o\);", UI)))
_scr = {f: rd(JAVA, f) for f in ("LoginActivity.java", "MainActivity.java", "ControlActivity.java", "MultiActivity.java")}
ck("4 màn có giao diện (đăng nhập · chính · điều khiển · nhiều máy) đều gọi Ui.fitFont TRƯỚC super.attachBaseContext (chưa màn nào kịp đọc tài nguyên), đúng 1 lần mỗi màn",
   all(s.count("{ Ui.fitFont(this, base); super.attachBaseContext(base); }") == 1 and s.count("attachBaseContext(") == 2 for s in _scr.values()),
   {f: (s.count("Ui.fitFont("), s.count("attachBaseContext(")) for f, s in _scr.items()})
ck("LoginScreen (màn đăng nhập thật) kế thừa LoginActivity → cũng không phóng theo chữ hệ thống",
   "class LoginScreen extends LoginActivity" in rd(JAVA, "LoginScreen.java"))
ck("Tài khoản › Giao diện: nhãn « (mặc định) » đi theo SCALE_DEF",
   'v == Ui.SCALE_DEF ? Ui.L(" (mặc định)", " (default)")' in MA and "v == 100 ?" not in MA)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

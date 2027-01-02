#!/usr/bin/env python3
"""10/12j · thử CloudBlue Home 2.0 (cblauncher.apk) trên máy ảo Android thật của GitHub:
   cài → đặt làm màn hình chính → bấm Home → kiểm 1 màn duy nhất (ô tìm + đếm + Settings, không còn drawer) →
   gõ tìm ngay trên màn chính → mở app → Back → bản clone (Clone 1) → đo mượt gfxinfo → cỡ chữ / tiếng Anh / khởi động lại / directBoot.
   python3 .github/launcher/test_launcher.py <cblauncher.apk> <thư mục ảnh> <API> [<wintest3.apk>]"""
import os, re, struct, subprocess, sys, time, zlib

APK, SHOTS, API = sys.argv[1], sys.argv[2], sys.argv[3]
TEST_APK = sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] else "out/wintest/wintest3.apk"
TEST_PKG, TEST_LBL = "vn.cloudblue.wintest3", "Tab 3"
PKG, HOME = "vn.cloudblue.launcher", "vn.cloudblue.launcher/.Home"
OK = [0, 0]
os.makedirs(SHOTS, exist_ok=True)


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:900], flush=True)


def adb(*a, t=120):
    try: return subprocess.run(["adb"] + list(a), capture_output=True, text=True, timeout=t, errors="replace")
    except subprocess.TimeoutExpired: return subprocess.CompletedProcess(a, 1, "", "timeout")


def sh(c, t=60): return (adb("shell", c, t=t).stdout or "").strip()


def shot(name):
    try:
        png = subprocess.run(["adb", "exec-out", "screencap", "-p"], capture_output=True, timeout=60).stdout
        if png[:4] == b"\x89PNG": open(os.path.join(SHOTS, "%s-api%s.png" % (name, API)), "wb").write(png)
    except Exception as e: print("   (chụp ảnh lỗi:", e, ")")


def blue_ratio_bottom(png_path):
    """Đọc PNG 8-bit RGB/RGBA bằng thư viện chuẩn và tính % điểm ảnh xanh đậm khung RAM ở nửa dưới."""
    if not os.path.isfile(png_path):
        return 0.0
    data = open(png_path, "rb").read()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return 0.0
    pos, w, h, bd, ct = 8, 0, 0, 0, 0
    idat = bytearray()
    while pos + 8 <= len(data):
        ln, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + ln]
        pos += 12 + ln
        if ctype == b"IHDR" and len(chunk) >= 13:
            w, h, bd, ct = struct.unpack(">IIBB", chunk[:10])
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if w <= 0 or h <= 0 or bd != 8 or ct not in (2, 6):
        return 0.0
    bpp = 3 if ct == 2 else 4
    raw = zlib.decompress(bytes(idat))
    row_bytes = w * bpp
    stride = row_bytes + 1
    if len(raw) < h * stride:
        return 0.0
    prev = bytearray(row_bytes)
    y0 = h // 2
    hit = 0
    for y in range(h):
        base = y * stride
        ftype = raw[base]
        src = raw[base + 1:base + stride]
        cur = bytearray(row_bytes)
        if ftype == 0:
            cur[:] = src
        elif ftype == 1:
            for i in range(row_bytes):
                cur[i] = (src[i] + (cur[i - bpp] if i >= bpp else 0)) & 0xFF
        elif ftype == 2:
            for i in range(row_bytes):
                cur[i] = (src[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(row_bytes):
                a = cur[i - bpp] if i >= bpp else 0
                cur[i] = (src[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(row_bytes):
                a = cur[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (src[i] + pr) & 0xFF
        else:
            return 0.0
        if y >= y0:
            for i in range(0, row_bytes, bpp):
                r, g, b = cur[i], cur[i + 1], cur[i + 2]
                if 8 <= r <= 24 and 22 <= g <= 52 and 55 <= b <= 115 and b - r >= 40:
                    hit += 1
        prev = cur
    total = (h - y0) * w
    return (100.0 * hit / total) if total > 0 else 0.0


def top():
    o = sh("dumpsys activity activities | grep -E 'ResumedActivity' | head -4")
    return o


def dump():
    for _ in range(3):                                            # máy ảo chậm: lệnh dump có lúc hụt → KHÔNG đọc lại file của lần trước
        sh("rm -f /sdcard/cbl.xml; uiautomator dump /sdcard/cbl.xml >/dev/null 2>&1", t=90)
        x = sh("cat /sdcard/cbl.xml 2>/dev/null", t=60)
        if "<hierarchy" in x: return x
        time.sleep(2)
    return ""


def bounds(xml, pat):
    m = re.search(pat + r'[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', xml)
    return tuple(int(x) for x in m.groups()) if m else None


def tap(b): sh("input tap %d %d" % ((b[0] + b[2]) // 2, (b[1] + b[3]) // 2)); time.sleep(1.5)


def cblog():
    """Dòng nhật ký CloudBlue Home (chỉ số đếm: apps / clones / top · locked / unlocked)."""
    return [l.split("CBHome", 1)[1].lstrip(" :").strip() for l in sh("logcat -d -s CBHome:I 2>/dev/null", t=30).splitlines() if "CBHome" in l]


def loaded_logs():
    return [l for l in cblog() if l.startswith("loaded apps=")]


def wait_loaded(prev_n, want_clones=None, timeout=25):
    """Chờ CBHome ghi dòng 'loaded apps=' mới sau thao tác (tối đa timeout giây)."""
    t0 = time.time()
    last = ""
    nudged = False
    while time.time() - t0 < timeout:
        ls = loaded_logs()
        if len(ls) > prev_n:
            last = ls[-1]
            if want_clones is None:
                return last
            mc = re.search(r"clones=(\d+)", last)
            if mc and int(mc.group(1)) == want_clones:
                return last
        if not nudged and time.time() - t0 >= 6:
            nudged = True
            sh("input keyevent 3")
        time.sleep(1)
    ls = loaded_logs()
    return last or (ls[-1] if ls else "")


print("== CloudBlue Home 2.0 trên Android API", API)
sh("input keyevent 82")                                           # mở khoá màn hình nếu có
r = adb("install", "-r", APK, t=300)
ck("cài được APK", "Success" in (r.stdout or ""), (r.stdout or "") + (r.stderr or ""))
vc_env = (os.environ.get("VER_CODE") or "").strip()
if vc_env.isdigit():
    dp = sh("dumpsys package %s | grep -m1 'versionCode='" % PKG)
    mvc = re.search(r"versionCode=(\d+)", dp)
    got_vc = mvc.group(1) if mvc else ""
    ck("số bản đã cài khớp APK (versionCode=%s)" % vc_env, got_vc == vc_env, dp)
o = sh("cmd package set-home-activity %s" % HOME)
ck("đặt làm màn hình chính mặc định (cmd package set-home-activity)", "uccess" in o, o)
sh("input keyevent 3"); time.sleep(5)
t1 = top()
ck("bấm Home → CloudBlue Home đứng trên cùng", HOME in t1 or PKG + "/vn.cloudblue.launcher.Home" in t1, t1)
shot("1-man-chinh")
x1 = dump()
ck("MẶC ĐỊNH TIẾNG VIỆT dù máy để tiếng Anh: ô 'Tìm ứng dụng', ngày kiểu 'Thứ …, 3 tháng 12'",
   "Tìm ứng dụng" in x1 and "Search apps" not in x1 and re.search(r'(?i)text="(thứ|chủ)[^"]*tháng', x1) is not None,
   re.findall(r'text="([^"]{3,40})"', x1)[:12])
ck("màn chính có SẴN EditText 'Tìm ứng dụng' + dòng 'N ứng dụng' + đồng hồ (HH:mm)",
   "android.widget.EditText" in x1 and "Tìm ứng dụng" in x1 and re.search(r"\d+ ứng dụng", x1) is not None and re.search(r'text="\d{1,2}:\d{2}"', x1) is not None,
   x1[:700])
ck("màn chính có sẵn ô Settings / Cài đặt", "Settings" in x1 or "Cài đặt" in x1, re.findall(r'content-desc="([^"]+)"', x1)[:20])
ck("màn chính KHÔNG còn nút / tấm 'tất cả ứng dụng'", "Tất cả ứng dụng" not in x1 and "All apps" not in x1, re.findall(r'content-desc="([^"]+)"', x1)[:20])
# 01/01 · #164: mặc định trên máy ảo KHÔNG hiện khung RAM
ck("mặc định trên máy ảo KHÔNG có khung RAM ('RAM ')", "RAM " not in x1, re.findall(r'text="([^"]{2,40})"', x1)[:16])

# Gõ 'sett' vào ô tìm NGAY trên màn chính
eb = bounds(x1, r'class="android\.widget\.EditText"')
if eb:
    tap(eb); sh("input text sett"); time.sleep(2)
    x3 = dump()
    ck("gõ 'sett' ngay trên màn chính → còn Settings, có 'N kết quả', không còn Camera",
       ("Settings" in x3 or "Cài đặt" in x3) and re.search(r"\d+ kết quả", x3) is not None and "Camera" not in x3,
       re.findall(r'content-desc="([^"]+)"', x3)[:12])
    shot("2-tim")
    sb = bounds(x3, r'content-desc="Settings"') or bounds(x3, r'text="Settings"') or bounds(x3, r'content-desc="Cài đặt"') or bounds(x3, r'text="Cài đặt"')
    if sb:
        tap(sb); time.sleep(3)
        ck("chạm vào kết quả → mở app Settings", "com.android.settings" in top(), top())
        sh("input keyevent 3"); time.sleep(3)
        ck("bấm Home → về CloudBlue Home", PKG in top(), top())
    else:
        ck("tìm thấy ô Settings sau khi lọc", False, x3[:500])
else:
    ck("thấy ô nhập tìm EditText trên màn chính", False, x1[:400])

sh("input keyevent 4"); time.sleep(1.5); sh("input keyevent 4"); time.sleep(1.5); sh("input keyevent 4"); time.sleep(1.5)
t2 = top(); x4 = dump()
ck("bấm Back 3 lần → vẫn ở CloudBlue Home (màn hình chính không thoát)", PKG in t2, t2)
shot("3-sau-back")

# 02/01 · #167 · thử bản clone đúng đời thật với app khách thử (wintest3.apk / vn.cloudblue.wintest3)
has_test_apk = os.path.isfile(TEST_APK)
ck("có tệp APK thử bản clone (%s)" % TEST_APK, has_test_apk, "không tìm thấy tệp " + TEST_APK)
cu = sh("pm create-user --profileOf 0 --managed CloneTab 2>&1", t=90)
mu = re.search(r"created user id (\d+)", cu)
if not mu:
    mu = re.search(r"UserInfo\{(\d+):CloneTab:", sh("pm list users"))
U = mu.group(1) if mu else ""
ck("tạo hồ sơ bản clone (CloneTab)", bool(U), cu)
if U:
    installed_u0 = False
    try:
        # 1) Hồ sơ rỗng (chỉ có app hệ thống) → clones=0, màn chính không có 'Clone 1' (#167)
        time.sleep(1)
        n1 = len(loaded_logs())
        su = sh("am start-user -w %s 2>&1" % U, t=60)
        if any(w in su for w in ("Error", "Exception", "Unknown", "Usage")):
            sh("am start-user %s" % U, t=30); time.sleep(2)
        sh("input keyevent 3")
        l1 = wait_loaded(n1, want_clones=0, timeout=25)
        m1 = re.search(r"clones=(\d+)", l1)
        ck("hồ sơ clone rỗng (chỉ app hệ thống): nhật ký CBHome có clones=0",
           bool(m1 and int(m1.group(1)) == 0), l1 or cblog()[-4:])
        x_empty = dump()
        shot("4-clone-rong")
        ck("hồ sơ clone rỗng: màn chính KHÔNG có 'Clone 1'",
           "Clone 1" not in x_empty, re.findall(r'content-desc="([^"]*Clone[^"]*)"', x_empty)[:10])

        # 2) Cài app khách thử cho người dùng 0 rồi nhân bản sang hồ sơ u{U} → đúng 1 ô clone
        if has_test_apk:
            ri = adb("install", "-r", "--user", "0", TEST_APK, t=120)
            installed_u0 = "Success" in (ri.stdout or "")
            ck("cài app thử (%s) cho người dùng 0" % TEST_PKG, installed_u0, (ri.stdout or "") + (ri.stderr or ""))
            if installed_u0:
                n2 = len(loaded_logs())
                ie = sh("pm install-existing --user %s %s 2>&1" % (U, TEST_PKG), t=60)
                sh("input keyevent 3")
                l2 = wait_loaded(n2, want_clones=1, timeout=25)
                m2 = re.search(r"clones=(\d+)", l2)
                ck("nhân bản app thử vào hồ sơ u%s: nhật ký CBHome có clones=1" % U,
                   bool(m2 and int(m2.group(1)) == 1), (ie, l2 or cblog()[-4:]))
                x_cl = dump()
                shot("4-clone")
                clone_descs = re.findall(r'content-desc="([^"]*Clone 1[^"]*)"', x_cl)
                ck("màn chính hiện đúng 1 ô clone ('%s · Clone 1'), không có app hệ thống kèm theo" % TEST_LBL,
                   len(clone_descs) == 1 and TEST_LBL in clone_descs[0],
                   clone_descs or re.findall(r'content-desc="([^"]+)"', x_cl)[:25])

                # 3) Chạm 'Clone 1' → mở app trong hồ sơ u{U}; bấm Home về CloudBlue Home
                cb = bounds(x_cl, r'content-desc="[^"]*Clone 1[^"]*"') or bounds(x_cl, r'text="[^"]*Clone 1[^"]*"')
                if cb:
                    tap(cb); time.sleep(4)
                    tc = top()
                    if ("u" + U) not in tc:
                        time.sleep(4); tc = top()
                    ck("chạm 'Clone 1' → mở %s trong hồ sơ u%s" % (TEST_PKG, U),
                       ("u" + U) in tc and TEST_PKG in tc, tc)
                    sh("input keyevent 3"); time.sleep(3)
                    ck("bấm Home từ bản clone → về CloudBlue Home", PKG in top(), top())
                else:
                    ck("tìm thấy ô 'Clone 1' để chạm", False, x_cl[:500])

                # 4) Gỡ app thử khỏi hồ sơ u{U} → clones=0, không còn 'Clone 1'
                n4 = len(loaded_logs())
                sh("pm uninstall --user %s %s" % (U, TEST_PKG), t=60)
                sh("input keyevent 3")
                l4 = wait_loaded(n4, want_clones=0, timeout=25)
                m4 = re.search(r"clones=(\d+)", l4)
                ck("gỡ app thử khỏi hồ sơ u%s: nhật ký CBHome về clones=0" % U,
                   bool(m4 and int(m4.group(1)) == 0), l4 or cblog()[-4:])
                x_go = dump()
                shot("4-clone-go")
                ck("sau khi gỡ app khỏi hồ sơ clone: màn chính không còn 'Clone 1'",
                   "Clone 1" not in x_go, re.findall(r'content-desc="([^"]*Clone[^"]*)"', x_go)[:10])
    finally:
        sh("pm remove-user %s" % U, t=60); time.sleep(2)
        if installed_u0:
            sh("pm uninstall --user 0 %s" % TEST_PKG, t=60)

# Đo mượt: reset gfxinfo → vuốt lưới lên xuống 6 lần → in dòng Janky frames (mềm: cảnh báo nếu > 25%, không tính trượt)
m = re.search(r"(\d+)x(\d+)", sh("wm size")); W, H = (int(m.group(1)), int(m.group(2))) if m else (1080, 1920)
sh("dumpsys gfxinfo %s reset" % PKG)
for idx in range(6):
    if idx % 2 == 0:
        sh("input swipe %d %d %d %d 260" % (W // 2, int(H * 0.78), W // 2, int(H * 0.32)))
    else:
        sh("input swipe %d %d %d %d 260" % (W // 2, int(H * 0.32), W // 2, int(H * 0.78)))
    time.sleep(0.5)
gx = sh("dumpsys gfxinfo %s" % PKG)
jline = next((l.strip() for l in gx.splitlines() if "Janky frames" in l), "")
print("   (đo mượt gfxinfo: %s)" % (jline or "không có dòng Janky frames"), flush=True)
jm = re.search(r"\(([\d.]+)%\)", jline)
if jm and float(jm.group(1)) > 25.0:
    print("   ⚠ cảnh báo: Janky frames > 25%% (%s)" % jline, flush=True)

# 1.4: cỡ hiển thị + nền chỉnh được từ ngoài — màn chính tự dựng lại theo cỡ mới
CLK = r'text="\d{1,2}:\d{2}"'
hgt = lambda x: (lambda b: (b[3] - b[1]) if b else 0)(bounds(x, CLK))
h1 = hgt(x4) or hgt(x1)


def wait_h(pred):                                                 # màn chính dựng lại theo cỡ mới mất vài giây trên máy ảo chậm → chờ tới khi đồng hồ đổi cỡ (tối đa ~25 giây)
    x = ""
    for _ in range(8):
        x = dump()
        if pred(hgt(x)): break
        time.sleep(2.5)
    return x


sh("am start -n %s --ei cb_scale 3 --ei cb_bg 0" % HOME); time.sleep(4)
x5 = wait_h(lambda h: h > h1 * 1.15); shot("5-rat-to")
ck("cỡ hiển thị 'Rất to' + nền ảnh CloudBlue → màn chính dựng lại, vẫn đứng trên cùng", PKG in top() and hgt(x5) > 0, top())
ck("'Rất to' → đồng hồ to hơn hẳn bản thường", h1 > 0 and hgt(x5) > h1 * 1.15, (h1, hgt(x5)))
sh("am start -n %s --ei cb_scale 0" % HOME); time.sleep(4)
x6 = wait_h(lambda h: 0 < h < h1 * 0.95); shot("6-nho")
ck("'Nhỏ' → đồng hồ nhỏ hơn bản thường", h1 > 0 and 0 < hgt(x6) < h1 * 0.95, (h1, hgt(x6)))
sh("am start -n %s --ei cb_scale 1 --ei cb_bg 1" % HOME); time.sleep(4)
x7 = wait_h(lambda h: h1 > 0 and abs(h - h1) <= 2)
ck("về cỡ 'Vừa' (cb_bg 1 bị bỏ qua — nền LUÔN là ảnh CloudBlue) → đồng hồ về đúng cỡ cũ", h1 > 0 and abs(hgt(x7) - h1) <= 2, (h1, hgt(x7)))
# 1.11: máy chủ báo ngôn ngữ của khách bằng broadcast — màn chính đổi chữ, KHÔNG bị kéo lên trước app đang mở
sh("am start -a android.settings.SETTINGS"); time.sleep(3)
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang en"); time.sleep(3)
ck("gửi ngôn ngữ lúc khách đang mở app khác → app đó vẫn đứng trên cùng (không bị gián đoạn)", "com.android.settings" in top(), top())
sh("input keyevent 3"); time.sleep(4)
x8 = wait_h(lambda h: h > 0)
ck("… về màn chính: đã là tiếng Anh (Search apps, ngày tiếng Anh)",
   "Search apps" in x8 and "Tìm ứng dụng" not in x8 and re.search(r'text="[A-Z][a-z]+day, ', x8) is not None,
   re.findall(r'text="([^"]{3,40})"', x8)[:12])
shot("7-tieng-anh")
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang vi --ei cb_scale_step 1"); time.sleep(5)
x9 = wait_h(lambda h: h > h1 * 1.1)
ck("… gửi lại tiếng Việt + to hơn 1 nấc → đổi cả hai", "Tìm ứng dụng" in x9 and hgt(x9) > h1 * 1.1, (h1, hgt(x9)))
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_scale_step -1"); time.sleep(4)
# 04/12c: màn chính đang TẮT + 'To hơn' 1 nấc → không tự to thêm sau khi đổi tiếng
xa = wait_h(lambda h: h1 > 0 and abs(h - h1) <= 2)
sh("am force-stop %s" % PKG); time.sleep(2)
sh("am start -n %s --ei cb_scale_step 1" % HOME); time.sleep(6)
xb = wait_h(lambda h: h > h1 * 1.1); hb = hgt(xb)
ck("màn chính đang tắt + 'To hơn' 1 nấc → to hơn ĐÚNG 1 nấc ('To', chưa tới 'Rất to')",
   h1 > 0 and abs(hgt(xa) - h1) <= 2 and h1 * 1.1 < hb < hgt(x5) * 0.95, (h1, hgt(xa), hb, hgt(x5)))
for lg in ("en", "vi"):
    sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang %s" % lg); time.sleep(5)
xc = wait_h(lambda h: h > 0)
ck("… rồi đổi tiếng 2 lần (màn dựng lại 2 lần) → cỡ GIỮ NGUYÊN, không tự to thêm", hb > 0 and abs(hgt(xc) - hb) <= 2, (hb, hgt(xc)))
sh("am start -n %s --ei cb_scale 1" % HOME); time.sleep(4)
# 01/01 · #164: khung tổng RAM — bật qua CFG --ei cb_ram 1, chạm mở hộp thoại có 'CPU' và đóng được, cb_ram 0 thì ẩn
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_ram 1"); time.sleep(4)
x_ram = ""
for _ in range(6):
    x_ram = dump()
    if "RAM" in x_ram: break
    time.sleep(2)
ck("gửi CFG --ei cb_ram 1 → màn chính hiện khung 'RAM'", "RAM" in x_ram, re.findall(r'text="([^"]{2,40})"', x_ram)[:16])
shot("7b-ram")
rb = bounds(x_ram, r'text="RAM [^"]*"') or bounds(x_ram, r'content-desc="[^"]*RAM[^"]*"')
if rb:
    tap(rb); time.sleep(2)
    x_dlg = dump()
    ck("chạm khung RAM → hộp thoại giải thích có 'CPU'", "CPU" in x_dlg, re.findall(r'text="([^"]{2,80})"', x_dlg)[:12])
    cb_btn = bounds(x_dlg, r'text="Đóng"') or bounds(x_dlg, r'text="Close"')
    if cb_btn:
        tap(cb_btn)
    else:
        sh("input keyevent 4"); time.sleep(1.5)
    x_closed = dump()
    ck("đóng được hộp thoại RAM", "CPU" not in x_closed and "RAM" in x_closed, re.findall(r'text="([^"]{2,40})"', x_closed)[:12])
else:
    ck("tìm thấy khung RAM để chạm", False, x_ram[:500])
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_ram 0"); time.sleep(4)
x_no_ram = ""
for _ in range(6):
    x_no_ram = dump()
    if "RAM " not in x_no_ram: break
    time.sleep(2)
ck("gửi CFG --ei cb_ram 0 → khung RAM biến mất", "RAM " not in x_no_ram, re.findall(r'text="([^"]{2,40})"', x_no_ram)[:16])
# 02/01 · #165: khung RAM nổi khi mở app kiểm tra phần cứng
note = lambda: "CloudBlueRamNote" in sh("dumpsys window windows 2>/dev/null | grep -F CloudBlueRamNote")


def wait_note(want, sec):
    t0 = time.time()
    while time.time() - t0 < sec:
        if note() == want: return True
        time.sleep(0.5)
    return note() == want


sh("am start -a android.settings.SETTINGS"); time.sleep(4)
ck("mặc định máy ảo (chưa bật gì): mở Settings → 4s sau KHÔNG hiện khung RAM nổi", not note())
try:
    sh("appops set %s SYSTEM_ALERT_WINDOW allow" % PKG)
    sh("appops set %s GET_USAGE_STATS allow" % PKG)
    sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_ram 1 --es cb_note_pkgs com.android.settings,com.android.contacts,com.google.android.contacts --ei cb_note 1")
    sh("input keyevent 3"); time.sleep(3)
    sh("am start -a android.settings.SETTINGS")
    ok_show = wait_note(True, 6)
    shot("7c-ram-noi")
    t_set = top()
    ck("cấp quyền + bật cb_ram/cb_note_pkgs → mở Settings hiện khung RAM nổi trong 6s và Settings vẫn trên cùng",
       ok_show and "com.android.settings" in t_set, (ok_show, t_set))
    sh("am start -a android.intent.action.DIAL")
    time.sleep(1.5)
    if "com.android.settings" in top():
        sh("am start -a android.intent.action.MAIN -c android.intent.category.APP_CONTACTS")
    ck("chuyển sang app khác → khung RAM nổi ẩn trong 5s", wait_note(False, 5), top())
    sh("am start -a android.settings.SETTINGS")
    ok_re = wait_note(True, 6)
    sh("input keyevent 3")
    ok_home = wait_note(False, 3)
    ck("mở lại Settings hiện lại khung RAM nổi, bấm Home → ẩn trong 3s", ok_re and ok_home, (ok_re, ok_home))
    sh("am start -a android.intent.action.MAIN -c android.intent.category.APP_CONTACTS")
    wait_note(True, 8)
    t_ct = top()
    if "contacts" not in t_ct.lower():
        print("   (bỏ qua: máy ảo này không có app Danh bạ)", flush=True)
    else:
        shot("7d-ram-noi-app")
        pct = blue_ratio_bottom(os.path.join(SHOTS, "7d-ram-noi-app-api%s.png" % API))
        ck("app thường (Danh bạ): khung RAM nổi VẼ RA THẬT (điểm ảnh xanh đậm ở nửa dưới)", pct >= 2.0, "%.2f%%" % pct)
    sh("input keyevent 3")
    wait_note(False, 4)
    sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_note 0"); time.sleep(1)
    sh("am start -a android.settings.SETTINGS"); time.sleep(4)
    ck("tắt cb_note 0 → mở Settings 4s sau vẫn KHÔNG hiện khung RAM nổi", not note())
finally:
    sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_note 1 --es cb_note_pkgs ' ' --ei cb_ram 0")
    sh("appops set %s SYSTEM_ALERT_WINDOW default" % PKG)
    sh("appops set %s GET_USAGE_STATS default" % PKG)
    sh("input keyevent 3"); time.sleep(3)
# 04/12e: KHỞI ĐỘNG LẠI máy với CloudBlue Home là màn chính + directBoot
dba = sh("dumpsys package %s | grep -m2 -i -e DIRECT_BOOT_AWARE -e directBootAware" % PKG)
if int(API) >= 29:
    ck("Android 10+: CloudBlue Home được chạy trước khi mở khoá (PARTIALLY_DIRECT_BOOT_AWARE)", "DIRECT_BOOT_AWARE" in dba.upper(), dba)
else:
    ck("Android 9: CloudBlue Home KHÔNG chạy trước khi mở khoá (bật thì Android 9 xoá 'mặc định' sau khởi động lại)", "DIRECT_BOOT_AWARE" not in dba.upper(), dba)

sh("am start -n %s" % HOME); time.sleep(5)
pre = [l for l in cblog() if l.startswith("loaded")]
pre = pre[-1] if pre else ""
ck("trước khi khởi động lại: CloudBlue Home ghi nhật ký danh sách app (apps / clones / top)",
   pre.startswith("loaded apps=") and "clones=" in pre and "top=" in pre, cblog()[-5:])
adb("reboot", t=60); time.sleep(8)
adb("wait-for-device", t=240)
t0 = time.time(); bc = ""
while time.time() - t0 < 240:
    bc = sh("getprop sys.boot_completed", t=15)
    if bc == "1": break
    time.sleep(3)
ck("khởi động lại với CloudBlue Home là màn chính → máy KHỞI ĐỘNG XONG (sys.boot_completed=1)", bc == "1", "sau %d giây: %r" % (time.time() - t0, bc))
time.sleep(6); sh("input keyevent 82"); time.sleep(3); sh("input keyevent 3"); time.sleep(4)
dflt = sh("cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -1")
ck("… CloudBlue Home VẪN là màn hình chính mặc định (không hiện bảng 'Use … as Home')", dflt == HOME and "ResolverActivity" not in top(), (dflt, top()))
lg = []
for _ in range(20):
    lg = cblog()
    if any(l.startswith("loaded") for l in lg): break
    time.sleep(3)
shot("8-sau-khoi-dong-lai")
post = [l for l in lg if l.startswith("loaded")]
print("   (nhật ký CloudBlue Home sau khởi động lại: %s)" % " · ".join(lg[:8]))
ck("… màn chính CloudBlue dựng ĐẦY ĐỦ sau khi mở khoá (đã nạp danh sách app), không kẹt ở màn chờ", PKG in top() and bool(post) and (lg[-1] != "locked"), (top(), lg[-6:]))
ck("… danh sách sau khởi động lại giữ nguyên (clones / top khớp)",
   bool(post) and re.findall(r"(clones|top)=(\d+)", post[-1]) == re.findall(r"(clones|top)=(\d+)", pre) if pre else bool(post), (pre, post[-1:] if post else lg[-4:]))
crash = sh("logcat -d -b crash 2>/dev/null | grep -c '%s'" % PKG)
ck("không có lỗi văng app (logcat crash)", crash in ("", "0"), sh("logcat -d -b crash 2>/dev/null | tail -30"))
ck("tiến trình CloudBlue Home còn sống", sh("pidof %s" % PKG) != "")
print("\n%d/%d đạt" % (OK[0], OK[1]))
sys.exit(0 if OK[0] == OK[1] else 1)

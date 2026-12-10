#!/usr/bin/env python3
"""03/12 · thử CloudBlue Home (cblauncher.apk) trên máy ảo Android thật của GitHub: cài → đặt làm màn hình chính → bấm Home → mở tất cả ứng dụng →
   tìm → mở app → Home / Back. Chụp ảnh từng bước vào thư mục ảnh (để xem giao diện).
   python3 .github/launcher/test_launcher.py <cblauncher.apk> <thư mục ảnh> <API>"""
import os, re, subprocess, sys, time

APK, SHOTS, API = sys.argv[1], sys.argv[2], sys.argv[3]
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


print("== CloudBlue Home trên Android API", API)
sh("input keyevent 82")                                           # mở khoá màn hình nếu có
r = adb("install", "-r", APK, t=300)
ck("cài được APK", "Success" in (r.stdout or ""), (r.stdout or "") + (r.stderr or ""))
o = sh("cmd package set-home-activity %s" % HOME)
ck("đặt làm màn hình chính mặc định (cmd package set-home-activity)", "uccess" in o, o)
sh("input keyevent 3"); time.sleep(5)
t1 = top()
ck("bấm Home → CloudBlue Home đứng trên cùng", HOME in t1 or PKG + "/vn.cloudblue.launcher.Home" in t1, t1)
shot("1-man-chinh")
x1 = dump()
ck("MẶC ĐỊNH TIẾNG VIỆT dù máy để tiếng Anh: ô 'Tìm ứng dụng', ngày kiểu 'Thứ …, 3 tháng 12'", "Tìm ứng dụng" in x1 and "Search apps" not in x1 and re.search(r'(?i)text="(thứ|chủ)[^"]*tháng', x1) is not None, re.findall(r'text="([^"]{3,40})"', x1)[:12])
ck("màn chính có ô tìm + đồng hồ (dạng HH:mm) — 10/12e nền luôn là ảnh CloudBlue (ảnh đã có chữ CLOUD BLUE nên nhãn chữ ẩn)", ("Search apps" in x1 or "Tìm ứng dụng" in x1) and re.search(r'text="\d{1,2}:\d{2}"', x1) is not None, x1[:600])
ck("màn chính có sẵn app được ghim (Settings / Cài đặt)", "Settings" in x1 or "Cài đặt" in x1, re.findall(r'content-desc="([^"]+)"', x1)[:20])
m = re.search(r"(\d+)x(\d+)", sh("wm size")); W, H = (int(m.group(1)), int(m.group(2))) if m else (1080, 1920)
sh("input swipe %d %d %d %d 220" % (W // 2, int(H * 0.72), W // 2, int(H * 0.22))); time.sleep(2.5)
x2 = dump()
ck("vuốt lên → mở 'tất cả ứng dụng' (có ô nhập tìm + dòng đếm số ứng dụng)", "android.widget.EditText" in x2 and re.search(r"\d+ (apps|ứng dụng)", x2) is not None, x2[:500])
shot("2-tat-ca-ung-dung")
eb = bounds(x2, r'class="android\.widget\.EditText"')
if eb:
    tap(eb); sh("input text sett"); time.sleep(2)
    x3 = dump()
    ck("gõ 'sett' → chỉ còn app khớp (Settings), có dòng số kết quả", ("Settings" in x3 or "Cài đặt" in x3) and re.search(r"\d+ (result|kết quả)", x3) is not None and "Camera" not in x3, re.findall(r'content-desc="([^"]+)"', x3)[:12])
    shot("3-tim")
    sb = bounds(x3, r'content-desc="Settings"') or bounds(x3, r'text="Settings"')
    if sb:
        tap(sb); time.sleep(3)
        ck("chạm vào kết quả → mở app Settings", "com.android.settings" in top(), top())
        sh("input keyevent 3"); time.sleep(3)
        ck("bấm Home → về CloudBlue Home", PKG in top(), top())
else:
    ck("thấy ô nhập tìm trong 'tất cả ứng dụng'", False, x2[:400])
sh("input keyevent 4"); time.sleep(1.5); sh("input keyevent 4"); time.sleep(1.5); sh("input keyevent 4"); time.sleep(1.5)
t2 = top(); x4 = dump()
ck("bấm Back nhiều lần → vẫn ở CloudBlue Home (màn hình chính không thoát), tấm ứng dụng đã đóng", PKG in t2 and "android.widget.EditText" not in x4, t2)
shot("4-sau-back")
# 1.4: cỡ hiển thị + nền chỉnh được từ ngoài (công cụ CloudBlue chỉnh hộ khách) — màn chính tự dựng lại theo cỡ mới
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
ck("về cỡ 'Vừa' (cb_bg 1 = hình nền máy nay bị bỏ qua — 10/12e nền LUÔN là ảnh CloudBlue) → đồng hồ về đúng cỡ cũ", h1 > 0 and abs(hgt(x7) - h1) <= 2, (h1, hgt(x7)))
# 1.11: máy chủ báo ngôn ngữ của khách bằng broadcast — màn chính đổi chữ, KHÔNG bị kéo lên trước app đang mở
sh("am start -a android.settings.SETTINGS"); time.sleep(3)
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang en"); time.sleep(3)
ck("gửi ngôn ngữ lúc khách đang mở app khác → app đó vẫn đứng trên cùng (không bị gián đoạn)", "com.android.settings" in top(), top())
sh("input keyevent 3"); time.sleep(4)
x8 = wait_h(lambda h: h > 0)
ck("… về màn chính: đã là tiếng Anh (Search apps, ngày tiếng Anh)", "Search apps" in x8 and "Tìm ứng dụng" not in x8 and re.search(r'text="[A-Z][a-z]+day, ', x8) is not None, re.findall(r'text="([^"]{3,40})"', x8)[:12])
shot("7-tieng-anh")
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang vi --ei cb_scale_step 1"); time.sleep(5)
x9 = wait_h(lambda h: h > h1 * 1.1)
ck("… gửi lại tiếng Việt + to hơn 1 nấc → đổi cả hai", "Tìm ứng dụng" in x9 and hgt(x9) > h1 * 1.1, (h1, hgt(x9)))
sh("am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --ei cb_scale_step -1"); time.sleep(4)
# 04/12c: màn chính đang TẮT (thiếu RAM) mà web bấm "To hơn" → am start kèm cb_scale_step 1 mở màn lạnh. Bản cũ: Android giữ intent mở màn →
# mỗi lần dựng lại màn (đổi tiếng / cỡ) lại cộng thêm 1 nấc → kẹt ở "Rất to".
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
# 04/12e: KHỞI ĐỘNG LẠI máy với CloudBlue Home là màn chính. Lỗi đo trên MuMu Android 15: Home không chạy được trước khi mở khoá ("not
# encryption aware") → Android không bao giờ khởi động xong (màn đen). Giờ Home chạy được lúc chưa mở khoá (màn chờ) rồi tự dựng lại đầy đủ.
dba = sh("dumpsys package %s | grep -m2 -i -e DIRECT_BOOT_AWARE -e directBootAware" % PKG)
if int(API) >= 29:
    ck("Android 10+: CloudBlue Home được chạy trước khi mở khoá (PARTIALLY_DIRECT_BOOT_AWARE)", "DIRECT_BOOT_AWARE" in dba.upper(), dba)
else:
    ck("Android 9: CloudBlue Home KHÔNG chạy trước khi mở khoá (bật thì Android 9 xoá 'mặc định' sau khởi động lại)", "DIRECT_BOOT_AWARE" not in dba.upper(), dba)


def cblog():
    """Dòng nhật ký CloudBlue Home (chỉ số đếm: apps / pins / dock · locked / unlocked) — đọc màn bằng uiautomator ngay sau khởi động
       lại trên máy ảo CI hay lỗi "null root node", nên kiểm bằng chính lời Home ghi."""
    return [l.split("CBHome", 1)[1].lstrip(" :").strip() for l in sh("logcat -d -s CBHome:I 2>/dev/null", t=30).splitlines() if "CBHome" in l]


sh("am start -n %s" % HOME); time.sleep(5)
pre = [l for l in cblog() if l.startswith("loaded")]
pre = pre[-1] if pre else ""
ck("trước khi khởi động lại: CloudBlue Home ghi nhật ký danh sách app (apps / pins / dock)", pre.startswith("loaded apps="), cblog()[-5:])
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
ck("… app đã ghim + thanh dưới giữ nguyên số lượng (khởi động lại không làm mất cách xếp của khách)",
   bool(post) and re.findall(r"(pins|dock)=(\d+)", post[-1]) == re.findall(r"(pins|dock)=(\d+)", pre) if pre else bool(post), (pre, post[-1:] if post else lg[-4:]))
crash = sh("logcat -d -b crash 2>/dev/null | grep -c '%s'" % PKG)
ck("không có lỗi văng app (logcat crash)", crash in ("", "0"), sh("logcat -d -b crash 2>/dev/null | tail -30"))
ck("tiến trình CloudBlue Home còn sống", sh("pidof %s" % PKG) != "")
print("\n%d/%d đạt" % (OK[0], OK[1]))
sys.exit(0 if OK[0] == OK[1] else 1)

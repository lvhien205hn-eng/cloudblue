# -*- coding: utf-8 -*-
"""12/12l · #130 (chủ shop 23:35: "thêm cái phần tăng fps … tối đa 60 fps và trung bình 30 fps … nhiều khách bấm vào 60 fps mà nó cứ mặc định
   mãi 30fps") — app Android: TĂNG FPS CỦA MÁY (30 thường · 60 tối đa), như web-3.58.
   · Gốc lỗi: hộp Chất lượng ghi "Cân bằng — Mượt 60 FPS" / "Siêu nét — 60 FPS" nhưng chỉ đổi HÌNH TRUYỀN; máy chủ không phát quá ô fps của máy
     (bluestream _dims) → máy mua 30 FPS bấm "60 FPS" vẫn 30. Nay bỏ chữ "60 FPS" khỏi mô tả chất lượng.
   · Công cụ (máy điện thoại) có "🎞 Tăng FPS (30)" → hộp [30 FPS] [60 FPS] · hộp Chất lượng có hàng "Khung hình / giây của máy"
   · bấm số khác → hỏi 1 bước → cloudphone_set_fps {p_id, p_fps} → reboot = true → fixReboot() (khởi động lại + màn chờ, xong tự vào) ·
     không cần → forceConnect() · ghi phone.fps → dải trên đổi theo
   · máy PC / máy thật / máy được chia sẻ: không có
   Kiểm tĩnh. Chạy:  python .github/app-check/test_android_fps.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda *p: open(os.path.join(*p), encoding="utf-8").read().replace("\r\n", "\n")
CA, API = rd(J, "ControlActivity.java"), rd(J, "Api.java")
BS, PH = rd(ROOT, "windows", "bluestream.py"), rd(ROOT, "blueroblox-site", "play.html")
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


def body(src, sig):
    i = src.index(sig); j = src.index("{", i); d = 0
    for k in range(j, len(src)):
        d += src[k] == "{"; d -= src[k] == "}"
        if d == 0: return src[j:k + 1]
    return ""


print("Gốc lỗi (máy chủ)")
ck("bluestream không phát quá ô fps của máy (máy 30 FPS → hình tối đa 30)", 'cap = int(self.phone.get("fps") or 60)' in BS and "fps = max(10, min(fps, cap))" in BS)

print("ControlActivity — hộp Chất lượng")
pq = body(CA, "private void pickQuality() {")
ck('mô tả chất lượng KHÔNG còn hứa "60 FPS" (Cân bằng / Siêu nét)', "Mượt 60 FPS" not in pq and "Nét nhất, 60 FPS" not in pq and "Mượt, nét vừa" in pq, pq[:600])
ck("có hàng 'Khung hình / giây của máy' khi fpsCan(): nút theo fpsOpts(cur), bấm số khác → askFps",
   "if (fpsCan()) {" in pq and "Khung hình / giây của máy: " in pq and "for (final int f : fpsOpts(cur))" in pq and "if (f != cur) askFps(cur, f);" in pq, pq[-1400:])
ck("hàng FPS nằm TRƯỚC khi dựng hộp (d[0] = Ui.sheet …)", pq.index("if (fpsCan()) {") < pq.index('d[0] = Ui.sheet(this, Ui.L("Chất lượng hình", "Video quality"), c);'))

print("ControlActivity — công cụ")
ck('công cụ máy điện thoại có {"fps", "🎞", "Tăng FPS (…)", …, this::pickFps}',
   re.search(r'\{"fps", "🎞", Ui\.L\("Tăng FPS \(" \+ fpsCur\(\) \+ "\)", "Boost FPS \(" \+ fpsCur\(\) \+ "\)"\), SC, \(Runnable\) this::pickFps, null\}', CA) is not None)
ck("Tăng FPS đứng ngay sau Chất lượng", CA.index('{"quality", "✨", Ui.L("Chất lượng", "Quality"), SC, (Runnable) this::pickQuality, null},') < CA.index('{"fps", "🎞"') <
   CA.index('{"stats", "📊", Ui.L("Thông số", "Stats"), NE, (Runnable) this::toggleStats, showStats},', CA.index('{"fps", "🎞"')))
ts = body(CA, "private boolean toolShown(String k) {")
ck('toolShown ẩn "fps" khi !fpsCan()', 'if ("fps".equals(k) && !fpsCan()) return false;' in ts, ts)
fc = body(CA, "private boolean fpsCan() {")
ck("fpsCan: không phải máy PC, có id, không phải máy được chia sẻ (máy thật được Tăng FPS từ web-3.70)",
   all(x in fc for x in ("!pc", "id != null", '!phone.optBoolean("shared", false)')), fc)

print("ControlActivity — lưu + khởi động lại")
sf = body(CA, "private void setFps(final int want) {")
ck('gọi Api.rpc("cloudphone_set_fps", {p_id, p_fps})', 'Api.rpc("cloudphone_set_fps", new JSONObject().put("p_id", pid).put("p_fps", want))' in sf, sf[:500])
ck("xong: ghi phone.fps + applyPhoneMeta (dải trên đổi theo)", 'phone.put("fps", want);' in sf and "applyPhoneMeta(phone);" in sf)
ck("reboot = true → fixReboot() (khởi động lại + màn chờ, xong tự vào) · không cần → forceConnect()",
   re.search(r'if \(j\.optBoolean\("reboot", false\)\) \{[^}]*fixReboot\(\);\s*\} else \{[^}]*forceConnect\(\);', sf, re.S) is not None, sf)
ck("đổi máy giữa chừng / thoát màn → bỏ qua kết quả", "if (!pid.equals(id) || isFinishing()) return;" in sf)
ck("chống bấm 2 lần (fpsBusy) + lỗi → báo khách", "if (fpsBusy || !fpsCan()) return;" in sf and "m -> { fpsBusy = false; Ui.toast(this, m); }" in sf)
af = body(CA, "private void askFps(int cur, int want) {")
ck("hỏi 1 bước: Tăng máy lên N FPS? · nói khởi động lại 1 lần + giữ dữ liệu · nút → setFps(want)",
   'Ui.L("Tăng máy lên " + want + " FPS?"' in af and "khởi động lại 1 lần" in af and "giữ nguyên dữ liệu" in af and "() -> setFps(want)" in af, af[:300])
ck("lỗi máy chủ (FPS_WAIT / FPS_NOT_ACTIVE) đã có câu dễ hiểu trong Api", "FPS_WAIT" in API and "FPS_NOT_ACTIVE" in API)

print("fpsOpts (mô phỏng)")
fo = body(CA, "static int[] fpsOpts(int cur) {")
ck("fpsOpts = {30, 60} ∪ {máy đang dùng}, tăng dần (TreeSet)", "new java.util.TreeSet<>(java.util.Arrays.asList(30, 60))" in fo and "if (cur > 0) t.add(cur);" in fo, fo)
sim = lambda cur: sorted({30, 60} | ({cur} if cur > 0 else set()))
ck("30 → [30, 60] · 45 → [30, 45, 60] · 60 → [30, 60] · 90 → [30, 60, 90]", [sim(30), sim(45), sim(60), sim(90)] == [[30, 60], [30, 45, 60], [30, 60], [30, 60, 90]])

print("Web (cùng cách)")
ck('play.html: nút data-a="fps" + sb.rpc("cloudphone_set_fps") + fixReboot()', 'data-a="fps"' in PH and 'sb.rpc("cloudphone_set_fps", { p_id: id, p_fps: v })' in PH and "fixReboot();" in PH)

print(f"\nKẾT QUẢ: {OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

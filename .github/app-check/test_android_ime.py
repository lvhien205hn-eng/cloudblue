# -*- coding: utf-8 -*-
"""12/12c · #112 / #113 — app Android: khách chạm vào ô nhập chữ trong máy → bàn phím điện thoại TỰ HIỆN, gõ thẳng vào ô.
   bluestream 12/12c báo WELCOME "ime": 1 → app xin {"cmd":"imewatch","on":1} và THÔI hỏi cpapi /ime mỗi giây (máy thật: cpapi trả 404 nên
   trước đây app không bao giờ tự bật); máy chủ gửi S_IME 0x8C {ime, it, n, sq} sau cú chạm → bật / cụp bàn phím, kiểu bàn phím theo ô
   (số · điện thoại · email · web). Máy chủ cũ (không có "ime") → hỏi cpapi như cũ.
   Kiểm tĩnh. Chạy:  python .github/app-check/test_android_ime.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
J = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
SC = open(os.path.join(J, "StreamClient.java"), encoding="utf-8").read().replace("\r\n", "\n")
CA = open(os.path.join(J, "ControlActivity.java"), encoding="utf-8").read().replace("\r\n", "\n")
BS = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read().replace("\r\n", "\n")
OK = [0, 0]


def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])


print("StreamClient")
ck("S_IME = 0x8C khớp máy chủ (bluestream S_IME = 0x8C)", "S_RTC = 0x8B, S_IME = 0x8C;" in SC and "\nS_IME = 0x8C\n" in BS)
ck("nhận S_IME → onPhoneIme(json) trên luồng giao diện (post)", re.search(r"case S_IME: \{[^}]*final JSONObject j = json\(m\);\s*post\(l -> l\.onPhoneIme\(j\)\);\s*break;", SC))
ck("Listener.onPhoneIme mặc định không làm gì (ô xem trước / nhiều máy không cần)", "default void onPhoneIme(JSONObject j) { }" in SC)
ck('imeWatch(on) gửi C_CMD {"cmd":"imewatch","on":1|0}', re.search(r'public void imeWatch\(boolean on\) \{\s*try \{ send\(C_CMD, new JSONObject\(\)\.put\("cmd", "imewatch"\)\.put\("on", on \? 1 : 0\)', SC))
ck('máy chủ hiểu "imewatch" (bluestream)', 'elif cmd == "imewatch":' in BS)

print("ControlActivity")
ow = CA[CA.find("@Override public void onWelcome(JSONObject w, boolean direct) {"):][:900]
ck('onWelcome (không phải máy PC/máy thật): WELCOME "ime": 1 → imeSrv + xin imeWatch(true) + thôi hỏi cpapi; máy chủ cũ → hỏi cpapi lại',
   'imeSrv = w.optInt("ime", 0) == 1;' in ow and "h.removeCallbacks(kbPoll);" in ow and "if (imeSrv) client.imeWatch(true);" in ow
   and "else if (resumed && !kbDead) h.postDelayed(kbPoll, 1500);" in ow and "if (!pc && !real && client != null) {" in ow, ow[:700])
ck("kbPoll dừng khi máy chủ tự báo (imeSrv)", "if (!resumed || id == null || kbDead || imeSrv) return;" in CA)
ck("listener: onPhoneIme → phoneIme (chỉ máy Android cloud, bỏ qua máy PC & máy thật)", "@Override public void onPhoneIme(JSONObject j) { if (!pc && !real) phoneIme(j); }" in CA)
ts = CA[CA.find("private void touchedScreen() {"):][:200]
ck("chạm màn máy → ghi imeTapAt", "imeTapAt = SystemClock.uptimeMillis();" in ts, ts)
pi = CA[CA.find("private void phoneIme(JSONObject j) {"):][:900]
ck("phoneIme: chỉ bật theo cú chạm vừa rồi (≤ 3 giây) · đổi kiểu bàn phím theo ô · bật khi chưa hiện",
   "if (!imeSrv || id == null || isFinishing()) return;" in pi and "SystemClock.uptimeMillis() - imeTapAt > 3000" in pi
   and 'sinkType(j.optInt("it", 1));' in pi and "if (!remoteIme || !kbOpen || !imeUp) kbShow(true);" in pi, pi[:600])
# 17/12f · #248: khách tự bấm ⌨ (kbManual) thì máy báo tắt KHÔNG cụp → chấp nhận cả 2 dạng.
ck("phoneIme: máy báo tắt → cụp bàn phím (trừ khi khách tự bấm ⌨)", re.search(r"\} else \{\s*remoteIme = false;\s*if \(kbOpen(?: && !kbManual)?\) kbShow\(false\);", pi), pi[-300:])
# 23/12c · #8: máy PC / VPS « hở tý là hiện bàn phím » → chỉ bật theo cú chạm vừa rồi (≤ 1,5 giây), chạm màn không tự bật lại, ⌨ tay không bị cụp.
pcm = CA[CA.find("private void pcIme(boolean on) {"):][:900]
ck("#8 máy PC: tự bật bàn phím mặc định TẮT (pc_autokb false) · bật rồi cũng chỉ hiện khi vừa chạm ≤ 1,5 giây",
   'if (!pref.getBoolean("pc_autokb", false)) return;' in pcm and "boolean tap = SystemClock.uptimeMillis() - imeTapAt <= 1500;" in pcm
   and "if (tap && (!kbOpen || !imeUp)) kbShow(true);" in pcm and "if (tap || kbOpen) remoteIme = true;" in pcm
   and not re.search(r"if \(on\) \{[^}]*?\n\s*kbShow\(true\);", pcm), pcm[:700])
ck("#8 máy PC: chạm màn KHÔNG tự bật lại bàn phím đã cụp (chỉ máy Android cloud mới bật lại)",
   "if (!pc && remoteIme && kbOpen && !imeUp) h.postDelayed(" in CA[CA.find("private void touchedScreen() {"):][:900])
ck("#8 máy PC: khách tự bấm ⌨ thì rời ô chữ không tự cụp (pcImeOff có !kbManual)",
   re.search(r"pcImeOff = \(\) -> \{ if \(pc && !remoteIme && kbOpen && !kbManual && pref\.getBoolean\(\"pc_autokb\", false\)\) kbShow\(false\); \};", CA))
st = CA[CA.find("private void sinkType(int it) {"):][:1500]
ck("sinkType: số / điện thoại / email / web; còn lại chữ nhiều dòng không gợi ý (như ô gõ cũ) · đổi thì restartInput",
   "InputType.TYPE_CLASS_NUMBER" in st and "InputType.TYPE_CLASS_PHONE" in st and "TYPE_TEXT_VARIATION_EMAIL_ADDRESS" in st
   and "TYPE_TEXT_VARIATION_URI" in st and "InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS" in st
   and "if (sink == null || sink.getInputType() == t) return;" in st and "im.restartInput(sink)" in st, st[:500])
ck("ô gõ vô hình mặc định vẫn như cũ (chữ, nhiều dòng, không gợi ý)",
   "sink.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);" in CA)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""Bàn phím iPhone / iPad trong trang xem máy (play.html).
   11/12f — #91: bấm ⌨ Bàn phím không lên bàn phím (khách phải chép chữ ngoài rồi dán). Đặt -webkit-user-select:text cho ô gõ ẩn #kb.
   11/12g — #92 (video khách iPhone): nút ⌨ sáng (ô ẩn đã nhận tiêu điểm) mà bàn phím vẫn không lên. Kiểm bằng nhân WebKit: ô gõ KHÔNG hề
            thừa hưởng user-select:none (web-3.46 chưa trúng gốc). Ô 2 px trong suốt nằm dưới mọi lớp, lại đổi cả bố cục xoay ngang ngay lúc
            nhận tiêu điểm → iPhone / iPad nay: bấm ⌨ = thôi xoay TRƯỚC, hiện THANH GÕ thật trên thanh công cụ rồi mới focus (vẫn trong cú
            chạm); chưa lên bàn phím thì khách chạm thẳng vào thanh. Nhấn ⌨ lần 2 = tắt (trước đây Safari bỏ tiêu điểm lúc nhấn → lại mở lại).
   11/12j — #96 (video khách iPhone, web-3.48): thanh gõ hiện, ô nhận tiêu điểm mà iPhone thật vẫn KHÔNG bật bàn phím (WebKit chỉ bật bàn
            phím khi chính ngón tay chạm vào ô) → sau 1 s khung nhìn không thấp đi thì tự mở hộp "Gõ chữ vào máy" KHÔNG focus sẵn: khách
            chạm vào ô = iOS chắc chắn bật bàn phím. Nhớ 3 ngày (cb_kbdlg): ⌨ / "Gõ chữ" mở thẳng hộp đó. Bàn phím lên được → xoá cờ.
   12/12c — #112 / #113 (web-3.49, video chủ shop iPhone): BỎ hộp đó (khách thấy khó dùng). 1 s không thấy bàn phím → thanh gõ nháy
            "⌨ Chạm vào đây để gõ" (kbHint: bỏ tiêu điểm cũ để cú chạm của khách là focus mới); cờ cb_kbdlg tự xoá. Chạm ô chữ trong máy →
            bàn phím tự hiện: kiểm bằng trình duyệt ở winpc/tests/web/test_play_ime_auto.py.
   Kiểm tĩnh (chạy được không cần trình duyệt). Chạy:  python .github/app-check/test_web_ios_kb.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read().replace("\r\n", "\n")
NL = "\n"
OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

# ---- 11/12f · #91
rule = re.search(r"\n#kb\{([^}]*)\}", PLAY)
body = re.search(r'body\[data-view="v-play"\]\{([^}]*)\}', PLAY)
ck("trang xem máy vẫn chặn bôi chữ (body -webkit-user-select:none)", body and "-webkit-user-select:none" in body.group(1))
ck("#kb tự đặt -webkit-user-select:text + user-select:text",
   rule and "-webkit-user-select:text" in rule.group(1) and re.search(r"(?<!-)user-select:text", rule.group(1)), rule and rule.group(1))
ck("#kb mặc định vẫn ẩn (opacity 0, 2px, chữ 16px để iPhone không phóng to) — Android / máy tính dùng như cũ",
   rule and all(k in rule.group(1) for k in ("opacity:0", "width:2px", "font-size:16px")))
ck("ô dán trong hộp thoại vẫn đặt text như cũ", ".msheet textarea{" in PLAY and "-webkit-user-select:text;user-select:text}" in PLAY)
ck("VER ≥ web-3.49 · 12/12c (giữ ghi chú web-3.48 · 11/12j + web-3.47 · 11/12g + web-3.46 · 11/12f + web-3.45 · 11/12a cho bài kiểm cũ)",
   re.search(r'const VER = "web-3\.(49|[5-9]\d|\d{3,})";', PLAY) and "web-3.49 · 12/12c" in PLAY and "web-3.48 · 11/12j" in PLAY
   and "web-3.47 · 11/12g" in PLAY and "web-3.46 · 11/12f" in PLAY and "web-3.45 · 11/12a" in PLAY)

# ---- 11/12g · #92: thanh gõ nhìn thấy được trên iPhone / iPad
ck("chỉ iPhone / iPad (html.ios) và không phải ô trong lưới nhiều máy mới dùng thanh gõ",
   'const KBV = document.documentElement.classList.contains("ios") && !TILE;' in PLAY)
cs = re.search(r"\nbody\.kbv #kb\{([^}]*)\}", PLAY)
ck("CSS thanh gõ: đục, cao 42, nổi trên cùng, không viền focus, chữ theo phông trang",
   cs and all(k in cs.group(1) for k in ("opacity:1", "height:42px", "z-index:40", "outline:0", "font-family:var(--font)")), cs and cs.group(1))
m = re.search(r"function kbShow\(\) \{[^\n]*\n(.*?)\n\}\n", PLAY, re.S)
kbs = m.group(1) if m else ""
i_kbv, i_fit, i_foc = kbs.find('classList.add("kbv")'), kbs.find("if (isRot()) fitApp();"), kbs.find("kb.focus(")
ck("kbShow: thêm kbv + thôi xoay + đặt thanh TRƯỚC rồi mới focus (focus vẫn trong cú chạm: không setTimeout / then trước focus)",
   m and -1 < i_kbv < i_fit < i_foc and "kbvPlace();" in kbs[:i_foc] and "setTimeout" not in kbs[:i_foc] and ".then(" not in kbs[:i_foc], kbs[:300])
ck("wantRot: đang mở thanh gõ → không xoay", 'if (document.body.classList.contains("kbv")) return false;' in PLAY)
ck("fitApp đặt lại thanh gõ sau mỗi lần đổi khung (bàn phím hiện / ẩn, xoay máy)", ("  layout();" + NL + "  kbvPlace();" + NL + "}" in PLAY or "  layout();" + NL + "  kbvPlace();" + NL + "  iosDbgPaint();" + NL + "}" in PLAY))   # web-3.88 thêm iosDbgPaint() cuối fitApp
bl = PLAY[PLAY.find('kb.addEventListener("blur", () => {'):][:700]
ck("rời ô gõ / kbHide → ẩn thanh + xoá vị trí đặt tay (12/12c: tự bỏ tiêu điểm khi nhắc chạm — IME.keep — không tính)",
   'if (IME.keep) return;' in bl and '$("kb-btn").classList.remove("on"); kbvOff();' in bl
   and 'kb.style.left = kb.style.top = kb.style.width = "";' in PLAY and re.search(r"function kbHide\(\) \{[^\n]*kbvOff\(\);", PLAY), bl[:400])
ck("nhấn ⌨ lúc ô gõ đang mở (đang hiện bàn phím, không phải ô chờ inputmode=none) = TẮT (ghi lúc pointerdown)",
   '$("kb-btn").addEventListener("pointerdown", () => { kbDownAt = kbOpen() ? Date.now() : 0; });' in PLAY
   and 'case "kb": { const was = kbOpen() || Date.now() - kbDownAt < 1500; kbDownAt = 0; return was ? kbHide() : kbShow(); }' in PLAY
   and 'function kbOpen() { return document.activeElement === kb && kb.getAttribute("inputmode") !== "none"; }' in PLAY)
ck("bàn phím chưa lên (khung nhìn không thấp đi ≥ 120 px) → thanh nháy '⌨ Chạm vào đây để gõ' nằm đè đúng thanh, không chặn cú chạm",
   "function kbUpNow(h0) {" in PLAY and "vpSize()[1] < h0 - 120" in PLAY and '<div id="kbh" hidden aria-hidden="true">⌨ <span>Chạm vào đây để gõ</span></div>' in PLAY
   and re.search(r"#kbh\{position:fixed;z-index:41;[^}]*pointer-events:none", PLAY) and "body.kbv .toast{bottom:" in PLAY)
# ---- 11/12j · #96: iPhone focus bằng mã không bật bàn phím → hộp gõ chữ chạm tay
ck("chỉ iPhone / iPod (không iPad, không Android / máy tính) mới chuyển sang hộp gõ",
   "const IPHONE = KBV && /iPhone|iPod/.test(navigator.userAgent);" in PLAY)
ck("12/12c: cờ cb_kbdlg của 3.48 tự xoá khi tải trang, không còn mở thẳng hộp gõ (kbdlgOn luôn false)",
   'const KBDLG_K = "cb_kbdlg";' in PLAY and "try { localStorage.removeItem(KBDLG_K); } catch {}" in PLAY
   and "function kbdlgOn() { return false; }" in PLAY)
ck("12/12c: bỏ kbTapDlg (⌨ không còn mở hộp 'Gõ chữ vào máy')", "kbTapDlg" not in PLAY)
m = re.search(r"function kbShow\(\) \{[^\n]*\n(.*?)\n\}\n", PLAY, re.S)
kbs = m.group(1) if m else ""
i_if = kbs.find("if (KBV && PHONE) {")
i_up = kbs.find("if (kbUpNow(h0) || Date.now() - IME.hwAt < 120000) return;")
i_act = kbs.find('if (document.activeElement !== kb || !document.body.classList.contains("kbv")) return;')
i_hint = kbs.find("kbHint(true);")
ck("kbShow: 1 s sau bàn phím đã lên / có bàn phím rời → thôi; khách đã tắt / rời ô → thôi; còn lại → kbHint (thanh nháy, không hộp)",
   -1 < i_if < i_up < i_act < i_hint and "}, 1000);" in kbs and "openDlg(" not in kbs, kbs[-900:])
ck('menu ⋯ "Gõ chữ" trên iPhone đã đánh dấu → hộp không focus sẵn', 'case "typetx": return openDlg("type", null, kbdlgOn());' in PLAY)
od = PLAY[PLAY.find("function openDlg(kind, text, tap) {"):PLAY.find("async function dlgOk()")]
i_show, i_tap, i_foc = od.find('$("dlg").hidden = false;'), od.find('if (tap && kind === "type") {'), od.find("const f = isIn ? inp : ta;")
tb = od[i_tap:i_foc] if -1 < i_tap < i_foc else ""
ck("openDlg(tap): hiện hộp rồi mới rẽ nhánh chạm; nhánh chạm KHÔNG gọi focus / select, bỏ tiêu điểm cũ, return trước đoạn focus",
   -1 < i_show < i_tap < i_foc and ".focus(" not in tb and ".select(" not in tb and "ae.blur()" in tb and "return;" in tb, tb[:600])
ck('openDlg(tap): câu hướng dẫn "Chạm vào ô bên dưới để hiện bàn phím" (VI + EN)',
   "Chạm vào ô bên dưới để hiện bàn phím" in tb and "Tap the box below to bring up the keyboard" in tb)
ck("hộp chạm đang mở → body.kbdlg + thôi xoay; wantRot trả false khi có kbdlg",
   'document.body.classList.add("kbdlg"); if (isRot()) fitApp();' in tb
   and 'if (document.body.classList.contains("kbdlg")) return false;' in PLAY)
ck("đóng hộp (dlg.hidden) → bỏ kbdlg + fitApp xoay lại (MutationObserver thuộc tính hidden)",
   re.search(r'if \(\$\("dlg"\)\.hidden\) \{\s*if \(document\.body\.classList\.contains\("kbdlg"\)\) \{ document\.body\.classList\.remove\("kbdlg"\); fitApp\(\); \}', PLAY)
   and '.observe($("dlg"), { attributes: true, attributeFilter: ["hidden"] });' in PLAY)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

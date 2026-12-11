# -*- coding: utf-8 -*-
"""Bàn phím iPhone / iPad trong trang xem máy (play.html).
   11/12f — #91: bấm ⌨ Bàn phím không lên bàn phím (khách phải chép chữ ngoài rồi dán). Đặt -webkit-user-select:text cho ô gõ ẩn #kb.
   11/12g — #92 (video khách iPhone): nút ⌨ sáng (ô ẩn đã nhận tiêu điểm) mà bàn phím vẫn không lên. Kiểm bằng nhân WebKit: ô gõ KHÔNG hề
            thừa hưởng user-select:none (web-3.46 chưa trúng gốc). Ô 2 px trong suốt nằm dưới mọi lớp, lại đổi cả bố cục xoay ngang ngay lúc
            nhận tiêu điểm → iPhone / iPad nay: bấm ⌨ = thôi xoay TRƯỚC, hiện THANH GÕ thật trên thanh công cụ rồi mới focus (vẫn trong cú
            chạm); chưa lên bàn phím thì khách chạm thẳng vào thanh. Nhấn ⌨ lần 2 = tắt (trước đây Safari bỏ tiêu điểm lúc nhấn → lại mở lại).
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
ck("VER web-3.47 · 11/12g (giữ ghi chú web-3.46 · 11/12f + web-3.45 · 11/12a cho bài kiểm cũ)",
   'const VER = "web-3.47";' in PLAY and "web-3.46 · 11/12f" in PLAY and "web-3.45 · 11/12a" in PLAY)

# ---- 11/12g · #92: thanh gõ nhìn thấy được trên iPhone / iPad
ck("chỉ iPhone / iPad (html.ios) và không phải ô trong lưới nhiều máy mới dùng thanh gõ",
   'const KBV = document.documentElement.classList.contains("ios") && !TILE;' in PLAY)
cs = re.search(r"\nbody\.kbv #kb\{([^}]*)\}", PLAY)
ck("CSS thanh gõ: đục, cao 42, nổi trên cùng, không viền focus, chữ theo phông trang",
   cs and all(k in cs.group(1) for k in ("opacity:1", "height:42px", "z-index:40", "outline:0", "font-family:var(--font)")), cs and cs.group(1))
m = re.search(r"function kbShow\(\) \{\n(.*?)\n\}\n", PLAY, re.S)
kbs = m.group(1) if m else ""
i_kbv, i_fit, i_foc = kbs.find('classList.add("kbv")'), kbs.find("if (isRot()) fitApp();"), kbs.find("kb.focus(")
ck("kbShow: thêm kbv + thôi xoay + đặt thanh TRƯỚC rồi mới focus (focus vẫn trong cú chạm: không setTimeout / then trước focus)",
   m and -1 < i_kbv < i_fit < i_foc and "kbvPlace();" in kbs[:i_foc] and "setTimeout" not in kbs[:i_foc] and ".then(" not in kbs[:i_foc], kbs[:300])
ck("wantRot: đang mở thanh gõ → không xoay", 'if (document.body.classList.contains("kbv")) return false;' in PLAY)
ck("fitApp đặt lại thanh gõ sau mỗi lần đổi khung (bàn phím hiện / ẩn, xoay máy)", "  layout();" + NL + "  kbvPlace();" + NL + "}" in PLAY)
ck("rời ô gõ / kbHide → ẩn thanh + xoá vị trí đặt tay",
   'kb.addEventListener("blur", () => { $("kb-btn").classList.remove("on"); kbvOff(); });' in PLAY
   and 'kb.style.left = kb.style.top = kb.style.width = "";' in PLAY and re.search(r"function kbHide\(\) \{[^\n]*kbvOff\(\);", PLAY))
ck("nhấn ⌨ lúc ô gõ đang mở = TẮT (ghi lúc pointerdown, trước khi Safari / Chrome bỏ tiêu điểm ô gõ)",
   '$("kb-btn").addEventListener("pointerdown", () => { kbDownAt = document.activeElement === kb ? Date.now() : 0; });' in PLAY
   and 'case "kb": { const was = document.activeElement === kb || Date.now() - kbDownAt < 1500; kbDownAt = 0; return was ? kbHide() : kbShow(); }' in PLAY)
ck("bàn phím chưa lên sau 0,9 s (khung nhìn không thấp đi) → nhắc chạm vào thanh · lời nhắc nằm trên thanh, không che",
   "vpSize()[1] > h0 - 120" in PLAY and "Chạm vào ô gõ ngay trên thanh công cụ" in PLAY and "body.kbv .toast{bottom:" in PLAY)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

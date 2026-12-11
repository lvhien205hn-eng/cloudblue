# -*- coding: utf-8 -*-
"""11/12f — #91 · iPhone / iPad bấm ⌨ Bàn phím trong trang xem máy (play.html) không lên bàn phím.
   Gốc: body[data-view="v-play"] đặt -webkit-user-select:none · Safari (WebKit) cho thuộc tính này THỪA HƯỞNG xuống ô gõ ẩn #kb
   → ô không thành ô soạn chữ → không bật bàn phím (khách phải chép chữ ngoài rồi dán ở hộp Dán — ô đó tự đặt text nên gõ được).
   Kiểm tĩnh: #kb tự đặt -webkit-user-select:text · bấm ⌨ vẫn focus ngay trong sự kiện click (không qua setTimeout / Promise).
   Chạy:  python .github/app-check/test_web_ios_kb.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read().replace("\r\n", "\n")
OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

rule = re.search(r"\n#kb\{([^}]*)\}", PLAY)
body = re.search(r'body\[data-view="v-play"\]\{([^}]*)\}', PLAY)
ck("trang xem máy vẫn chặn bôi chữ (body -webkit-user-select:none) — lý do phải đặt riêng cho ô gõ", body and "-webkit-user-select:none" in body.group(1))
ck("#kb tự đặt -webkit-user-select:text + user-select:text (Safari iPhone / iPad mới bật bàn phím)",
   rule and "-webkit-user-select:text" in rule.group(1) and re.search(r"(?<!-)user-select:text", rule.group(1)), rule and rule.group(1))
ck("#kb vẫn ẩn (opacity 0, 2px, chữ 16px để iPhone không phóng to)", rule and all(k in rule.group(1) for k in ("opacity:0", "width:2px", "font-size:16px")))
ck("ô dán trong hộp thoại vẫn đặt text như cũ", ".msheet textarea{" in PLAY and "-webkit-user-select:text;user-select:text}" in PLAY)
m = re.search(r"function kbShow\(\) \{([^\n]*)\}", PLAY)
ck("kbShow focus ngay (không setTimeout / then) — iOS chỉ bật bàn phím khi focus trong lúc chạm", m and "kb.focus(" in m.group(1) and "setTimeout" not in m.group(1) and ".then(" not in m.group(1))
ck('nút ⌨ gọi kbShow thẳng trong sự kiện click', 'case "kb": return document.activeElement === kb ? kbHide() : kbShow();' in PLAY)
ck("VER web-3.46 · 11/12f (giữ ghi chú web-3.45 · 11/12a cho bài kiểm cũ)", 'const VER = "web-3.46";' in PLAY and "web-3.45 · 11/12a" in PLAY)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

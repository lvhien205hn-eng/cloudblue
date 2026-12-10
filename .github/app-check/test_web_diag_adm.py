# -*- coding: utf-8 -*-
"""web-3.40 (10/12) — chủ shop 10:54: "máy khách vẫn hiện 1 rổ thông tin, cái này chỉ tài khoản admin được hiện".
   Dòng chẩn đoán kỹ thuật (#ovl-g: bản web · iOS · lượt · đường trung chuyển · HTTP tới máy chủ) lúc chưa nối được → CHỈ admin.
   Chạy:  python .github/app-check/test_web_diag_adm.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
html = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read()
OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name)
    else: print("  ✗", name, "→", str(extra)[:300])

m = re.search(r"function diagLine\(t\) \{.*?\n\}", html, re.S)
dl = m.group(0) if m else ""
ck("diagLine: khách (không phải admin) → xoá chữ, ẩn khung", "if (t && !diagAdm()) {" in dl and 't = ""; }' in dl and "g.hidden = !t;" in dl, dl)
ck("diagLine: chưa biết là ai → hỏi 1 lần (admCheck), trong lúc chờ vẫn ẩn", "if (ADMQ.v == null) admCheck();" in dl)
ck("admin = profiles.role 'admin' và không bị khoá (như isAdmin của trang chính)",
   'sb.from("profiles").select("role,locked").eq("id", uid).maybeSingle()' in html and 'ADMQ.v = !!(d && d.role === "admin" && !d.locked);' in html)
ck("lỗi mạng / chưa đăng nhập → KHÔNG coi là admin, 30 giây sau hỏi lại", "if (ADMQ.v == null) setTimeout(() => { ADMQ.q = null; }, 30000);" in html)
ck("biết là admin → hiện lại dòng vừa bị ẩn", "if (ADMQ.v && ADMQ.last) diagLine(ADMQ.last);" in html)
ck("admin cũng nhận ra qua số liệu máy chủ (statsAdm — chỉ phiên admin có 'ctl')", 'typeof statsAdm === "function" && statsAdm()' in html)
ck("trang thử (?test=1) vẫn thấy chẩn đoán", "if (TEST || !sb) { ADMQ.v = !!TEST;" in html)
ck("mọi chỗ ghi #ovl-g đều qua diagLine", len(re.findall(r'\$\("ovl-g"\)', html)) == 1, re.findall(r'.{40}\$\("ovl-g"\).{40}', html))
vm = re.search(r'const VER = "web-3\.(\d+)"', html)
ck("VER web-3.40+", vm and int(vm.group(1)) >= 40)
print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)

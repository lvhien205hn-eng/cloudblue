# -*- coding: utf-8 -*-
"""10/12p · Clone tab tạo bao nhiêu bản cũng được (Android 12: thêm hồ sơ loại CLONE → 2 bản), vượt sức RAM thì báo trước."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
WEB = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
i = CP.find("CLONE_GB_EACH = "); j = CP.find("def clone_gk(cont):")
ns = {"CLONE_MAX": 6, "out": lambda x: x, "shell": None}; exec(CP[i:j], ns)
sf, wn = ns["clone_safe"], ns["clone_warn"]
ck("CLONE_MAX = 6", re.search(r"^CLONE_MAX = 6\b", CP, re.M) is not None)
ck("sức RAM: 4GB→0 · 6GB→1 · 8GB→2 · 12GB→3 · 16GB→5 · không rõ→0",
   [sf(4), sf(6), sf(8), sf(12), sf(16), sf(0), sf(None), sf("x")] == [0, 1, 2, 3, 5, 0, 0, 0])
ck("báo trước khi vượt: 4GB 1 bản có câu, 8GB 2 bản không, 8GB 3 bản có, không rõ RAM không",
   wn(4, 1).startswith(" ⚠ Máy 4GB") and wn(8, 2) == "" and "~3 bản game" in wn(8, 3) and wn(0, 5) == "" and wn(None, 5) == "")
ck("câu báo nói rõ có thể đứng / văng / tự khởi động lại", "đứng, văng game hoặc tự khởi động lại" in wn(4, 3))
def cap(o):
    ns["shell"] = lambda port, cmd, t: o; return ns["clone_cap"](0)
ck("clone_cap: A12 (31/32) → 2 · A13+ → 6 · A11 → 1 · gói MultiClone → 6 · không đọc được → 6",
   [cap("31"), cap("32"), cap("33"), cap("35"), cap("30"), cap("31\nMC"), cap("")] == [2, 2, 6, 6, 1, 6, 6])
cl = CP[CP.find('if act == "clone":'):CP.find('if act == "home":')]
GET = cl[cl.find('if self.command == "GET":'):cl.find("b = self.jbody()")]
ck("GET trả max theo máy + ram + safe (máy thật không có ram)", "max=clone_cap(port), ram=ram, safe=clone_safe(ram) if ram > 0 else None" in GET
   and 'if not p.get("real_device") else 0' in GET)
W = cl[cl.find("def work(j):"):]
mg, cl2 = W.find("--managed $NM"), W.find("--user-type android.os.usertype.profile.CLONE $NM")
ck("tạo: managed trước, hết suất → hồ sơ CLONE, vẫn hết → LIMIT", 0 < mg < cl2 < W.find('echo \\"LIMIT$i $CU\\"'))
ck("câu hết suất nói Android 12 tối đa 2", "Android 12 tối đa 2" in W)
ck("không còn chặn cứng < 6GB, báo bằng clone_warn", "0 < ram < 6" not in W and "warn = clone_warn(ram, done)" in W)
ck("web: hỏi xác nhận khi số bản > sức RAM", "want > sf && !confirm(" in WEB and "tự khởi động lại" in WEB)
ck("web: dòng gợi ý sức RAM", "chạy mượt ~\" + (+c.safe + 1) + \" bản game cùng lúc" in WEB)
ck("web-3.44", 'const VER = "web-3.44"' in WEB)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

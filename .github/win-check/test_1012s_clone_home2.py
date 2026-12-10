# -*- coding: utf-8 -*-
"""10/12s · #59: vừa clone mà máy còn CloudBlue Home đời cũ → nâng Home 2 cho đúng máy đó (biểu tượng bản clone hiện trên màn hình chính)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
cl = CP[CP.find('if act == "clone":'):CP.find('if act == "home":')]
W = cl[cl.find("def work(j):"):]
i_up = W.find('"launcher", cont, "--force"'); i_use = W.find("if not is_memu(port) and home2_on(hv):")
ck("nâng Home 2 bằng phonectl launcher <máy> --force", i_up > 0)
ck("nâng TRƯỚC khi chọn câu báo Home 2 + đọc lại bản Home", 0 < i_up < i_use and W.count("grep -m1 versionName") >= 2)
g = W[W.rfind("if (", 0, i_up):i_up]
ck("chỉ khi chưa có Home 2, không MEmu / máy thật / máy GPU", all(x in g for x in ("not is_memu(port)", "not home2_on(hv)", 'not p.get("real_device")', "not isinstance(port, RealSerial)", 'startswith("cloudgpu")')))
ck("lỗi không làm hỏng việc clone (try/except + có giờ chặn)", "timeout=300)" in W[i_up:i_up + 120] and 'log("clone: nâng Home 2 lỗi"' in W)
ck("MEmu vẫn dùng biểu tượng cá voi trước", W.find("biểu tượng cá voi") < i_up)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

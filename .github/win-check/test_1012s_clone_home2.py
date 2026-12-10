# -*- coding: utf-8 -*-
"""10/12s/y · #59/#61: vừa clone mà máy chưa có Home 2 / Home 2 bản cũ → nâng CloudBlue Home cho đúng máy đó (biểu tượng bản clone)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
PC = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
cl = CP[CP.find('if act == "clone":'):CP.find('if act == "home":')]
W = cl[cl.find("def work(j):"):]
i_up = W.find('"launcher", cont] + ([] if home2_on(hv) else ["--force"])'); i_use = W.find("if not is_memu(port) and home2_on(hv):")
ck("nâng Home: phonectl launcher <máy> (chưa có Home 2 thì --force)", i_up > 0)
ck("nâng TRƯỚC khi chọn câu báo Home 2 + đọc lại bản Home", 0 < i_up < i_use and W.count("grep -m1 versionName") >= 2)
g = W[W.rfind("if (", 0, i_up):i_up]
ck("không MEmu / máy thật / máy GPU", all(x in g for x in ("not is_memu(port)", 'not p.get("real_device")', "not isinstance(port, RealSerial)", 'startswith("cloudgpu")')))
ck("lỗi không làm hỏng việc clone (try/except + có giờ chặn)", "timeout=300)" in W[i_up:i_up + 200] and 'log("clone: nâng Home 2 lỗi"' in W)
ck("MEmu vẫn dùng biểu tượng cá voi trước", W.find("biểu tượng cá voi") < i_up)
k = PC[PC.index("def clone_home_keep("):PC.index("MLK_TOOL_OLD = ")]
ck("phonectl clone_home_keep: chỉ máy có hồ sơ CloneTab, 6 giờ / lần / máy, ghi sổ", "grep -c CloneTab" in k and "21600" in k and "CH_KEEP_F" in k)
ck("Home đời cũ / chưa có → force (như cpapi), Home 2 bản cũ → nâng thường", "force=old, quiet=True, upgrade=True" in k and "lch_gen(_lch_dev_ver(s_)) < 2" in k)
r = PC[PC.index("def cmd_rootfix("):PC.index("def _norm_repo_raw(")]
ck("vòng 5 phút gọi clone_home_keep cho máy cp_ đang chạy + đã lên (dùng v2)", "clone_home_keep(p)" in r and "is_running(p[\"name\"], p, v2) and booted(p[\"port\"])" in r)
ck("CLONE_HOME=0 tắt", 'CLONE_HOME = CONF.get("CLONE_HOME", "1").strip() != "0"' in PC)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

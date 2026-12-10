# -*- coding: utf-8 -*-
"""10/12t · phonectl mumulock: xem / gỡ khoá MuMu kẹt (win5 10/12) — chỉ tắt lệnh treo, KHÔNG tắt máy ảo của khách."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PC = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
ns = {"re": re, "os": os}
exec(PC[PC.index("MLK_TOOL_OLD = "):PC.index("def _mlk_procs(")], ns)
exec(PC[PC.index("def mlk_plan("):PC.index("def cmd_mumulock(")], ns)
plan = lambda pr, lp=None, gp=None: {p for p, _ in ns["mlk_plan"](pr, lp, gp)}
P = [(1, 400, "MuMuManager.exe", "MuMuManager.exe control -v 3 launch"),
     (2, 30, "MuMuManager.exe", "MuMuManager.exe info -v all"),
     (3, 1000, "python.exe", "phonectl.py restart cp_abc --force"),
     (4, 1000, "python.exe", "phonectl.py restart cp_def"),
     (5, 2000, "python.exe", "phonectl.py create cp_new --ram 4"),
     (6, 1000, "python.exe", "phonectl.py create cp_new2 --ram 4"),
     (7, 99999, "MuMuVMMHeadless.exe", "x"), (8, 99999, "MuMuNxDevice.exe", "x"),
     (9, 5000, "python.exe", "phonectl.py mumulock --fix")]
ck("MuMuManager treo ≥ 5 phút → tắt; mới chạy → giữ", 1 in plan(P) and 2 not in plan(P))
ck("lệnh phonectl GIỮ khoá ≥ 15 phút → tắt; lệnh không giữ khoá → giữ", 3 in plan(P, "3") and 4 not in plan(P, "3"))
ck("tạo máy: chỉ tắt khi ≥ 30 phút", 5 in plan(P, "5") and 6 not in plan(P, "6") and 6 not in plan(P, None, "6"))
ck("KHÔNG bao giờ tắt máy ảo khách (MuMuVMMHeadless / MuMuNxDevice)", not ({7, 8} & plan(P, "7", "8")))
ck("không tự tắt chính mình (mumulock)", 9 not in plan(P, "9"))
ck("lệnh restart giữ khoá < 15 phút → giữ", 3 not in plan([(3, 600, "python.exe", "phonectl.py restart cp_abc")], "3"))
c = PC[PC.index("def cmd_mumulock("):PC.index("def cmd_gkfix(")]
ck("--fix: gỡ khoá của tiến trình đã chết / vừa tắt, mở lại MuMuNxMain, hỏi lại MuMu", "os.remove(os.path.join(HOME, \"redroid\", nm))" in c
   and '_mumu_main_fix("admin gỡ treo")' in c and '_mumurun(["info", "-v", "all"], 60)' in c and "os.remove(MUMU_MAIN_F)" in c)
ck("không --fix = chỉ đọc (return trước khi tắt)", "taskkill" not in c[:c.index('if getattr(a, "killvm", ""):')] and c.index("if not a.fix: return") < c.index("taskkill", c.index("if not a.fix: return")))
ck("lệnh phonectl mumulock [--fix]", 'ml = s.add_parser("mumulock"); ml.add_argument("--fix", action="store_true"); ml.add_argument("--killvm", default=""); ml.set_defaults(f=cmd_mumulock)' in PC)
ck("admin web: mumulock (chỉ đọc) + mumufix", '"mumulock": ("Xem khoá MuMu' in CP and '["phonectl.py", "mumulock", "--fix"], 300, False)' in CP)
k = c[c.index('if getattr(a, "killvm", ""):'):c.index("if not a.fix: return")]
ck("10/12v --killvm: chỉ tên cp_…, số máy từ phones.json, tìm tiến trình theo dòng lệnh (không cần khoá MuMu)",
   're.fullmatch(r"cp_[0-9a-f]{6,16}", nm)' in k and '_mumu_vm_cmd_pids(int(p["idx"]))' in k and "_Lock(" not in k and "vms()" not in k and k.rstrip().endswith("return"))
i = CP.find('if act == "mumukill"'); B = CP[i:i + 700]
ck("10/12v cpapi mumukill: chỉ admin, POST, máy cp_…", i > 0 and 'if not me["admin"]: return self.send_json(403' in B and 'self.command == "POST"' in CP[i:i + 60]
   and '"mumulock", "--killvm", cont]' in B)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""10/12x · win5: máy MuMu kẹt « đang bật » → heal tắt đúng tiến trình máy đó khi lệnh tắt không ăn · vòng 5 phút đọc danh sách MuMu 1 lần."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PC = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
h = PC[PC.index("def cmd_heal("):PC.index("# ---------- NGỦ KHI KHÔNG DÙNG")]
i_stop = h.index('memuc("stop", "-i", IDX(p), timeout=120)'); i_fs = h.index("force_stop(p, graceful=False)"); i_start = h.index("start_phone(p)", i_stop)
ck("heal: tắt thường → còn chạy (MuMu) → tắt cưỡng bức → rồi mới bật", i_stop < i_fs < i_start and 'if EMU == "mumu" and is_running(nm, p):' in h[i_stop:i_fs])
fs = PC[PC.index("def force_stop("):PC.index("def cmd_restart(")]
ck("force_stop(graceful=False) có đường tìm tiến trình theo dòng lệnh (không cần MuMu báo PID)", "_mumu_vm_cmd_pids(i)" in fs)
r = PC[PC.index("def cmd_rootfix("):PC.index("def _norm_repo_raw(")]
ck("vòng 5 phút: vms() 1 lần (v2) cho gkfix + bản vá nóng", r.count("v2 = vms()") == 1 and 'is_running(p["name"], p, v2): mumu_hp_keep' in r
   and "is_running(p[\"name\"], p, v2):\n                        gk_fix" in r)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

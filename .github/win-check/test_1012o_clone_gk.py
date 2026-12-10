# -*- coding: utf-8 -*-
"""10/12o · clone tab làm sập MuMu Android 12 (thiếu gatekeeperd → LockSettingsService NPE): ghi dấu khoá hồ sơ bằng root TRƯỚC khi bật hồ sơ."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PC = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
i = PC.find("GK_FIX = "); j = PC.find("_GK_SEEN = {}")
ns = {"CONF": {}}; exec(PC[i:j], ns); sh = ns["GK_SH"]
ck("mặc định bật, GK_FIX=0 tắt", ns["GK_FIX"] is True and (lambda d: (exec(PC[i:j], d), d["GK_FIX"])[1])({"CONF": {"GK_FIX": "0"}}) is False)
ck("máy có gatekeeperd → không đụng", sh.startswith("[ -e /system/bin/gatekeeperd ] && { echo GK_HAS; exit 0; }"))
ck("chỉ hồ sơ managed / CloneTab", "grep -q -e profile.MANAGED -e CloneTab $f" in sh)
ck("đúng file Android đọc (users/<id>/gatekeeper.profile.key), không ghi đè file có sẵn", "F=/data/system/users/$u/gatekeeper.profile.key" in sh and "[ -s $F ] && continue" in sh)
ck("chủ system + 600", "chown system:system $F && chmod 600 $F" in sh)
ck("không có ký tự ' (truyền nguyên cho mumu-cli sh -c)", "'" not in sh)
g = PC[PC.find("def gk_fix("):PC.find("def cmd_gkfix(")]
ck("chạy bằng mumu-cli sh (root nemuinit), chỉ MuMu", '_mumurun(["sh", "-v", i, "-c", GK_SH], 40)' in g and 'if EMU != "mumu" or not GK_FIX: return ""' in g)
wb = PC[PC.find("def wait_boot("):PC.find("def preinstall(")]
ck("wait_boot: ghi dấu TRƯỚC tune (tune bật sẵn hồ sơ clone)", 0 < wb.find("gk_fix(name, quiet=True)") < wb.find("tune(name, port)"))
ck("vòng 5 phút: 6 giờ / máy", "_GK_SEEN.get(p[\"name\"], 0) > 21600" in PC)
ck("lệnh phonectl gkfix", 'gk = s.add_parser("gkfix")' in PC and "gk.set_defaults(f=cmd_gkfix)" in PC)
op = CP[CP.find("if b.get(\"open\"):"):CP.find("tries = (", CP.find("if b.get(\"open\"):"))]
ck("cpapi mở clone: gkfix trước am start-user", 0 < op.find("clone_gk(cont)") < op.find("am start-user -w"))
cr = CP[CP.find('jid = new_job(me["uid"], f"Clone {pkg}'):CP.find("lim = re.search(r\"LIMIT")]
ck("cpapi tạo clone: vòng tạo KHÔNG bật hồ sơ", "am start-user" not in cr[:cr.find("clone_gk(cont)")])
ck("cpapi tạo clone: gkfix rồi mới bật hồ sơ + đếm lại", 0 < cr.find("clone_gk(cont)") < cr.find("am start-user $U") and "echo DONE$C\", 60 + 30 * n" in cr)
ck("clone_gk không ném lỗi, bỏ máy cloudgpu", "def clone_gk(cont):" in CP and 'str(cont).startswith("cloudgpu")' in CP)
i4 = CP.find('if act == "gkrun"'); b4 = CP[i4:CP.find('if act == "pkgon"', i4)]
ck("gkrun: chỉ admin", i4 > 0 and 'if not me["admin"]: return self.send_json(403' in b4[:300])
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

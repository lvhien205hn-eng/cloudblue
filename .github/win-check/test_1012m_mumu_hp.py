# -*- coding: utf-8 -*-
"""10/12m · bản vá nóng MuMu làm Chrome trắng trang (Android 12): phonectl tự cất + khởi động lại 1 lần; vòng 5 phút kiểm."""
import os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PC = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
i = PC.find("MUMU_HP_VERS = "); j = PC.find("_HP_SEEN = {}")
ns = {"re": re, "CONF": {}}; exec(PC[i:j], ns)
ck("mặc định chỉ Android 12", ns["MUMU_HP_VERS"] == ["12"])
ns2 = {"re": re, "CONF": {"MUMU_HP_CLEAN": "0"}}; exec(PC[i:j], ns2)
ck("MUMU_HP_CLEAN=0 tắt", ns2["MUMU_HP_VERS"] == [])
ns3 = {"re": re, "CONF": {"MUMU_HP_CLEAN": "12,15;x"}}; exec(PC[i:j], ns3)
ck("đọc danh sách bản, bỏ chữ lạ", ns3["MUMU_HP_VERS"] == ["12", "15"])
sh = ns["mumu_hp_sh"](["12"])
ck("chỉ bản Android trong danh sách", 'case " 12 " in *" $R "*)' in sh and "HP_SKIP" in sh)
ck("nhận bản vá: nhãn khác bản theo máy", "persist.sys.hot_update_working_tag" in sh and "ro.build.hot_update_system_tag" in sh)
ck("nhận bản vá: chỉ cr7 / shared_libs (A15 tự chép lại file gốc khác)", "for f in cr7 shared_libs;" in sh)
ck("cất (đổi tên) trước, không xoá ngay", "mv $D $O" in sh and sh.find("mv $D $O") < sh.find("rm -rf $D.cbold"))
ck("đổi tên hỏng → HP_FAIL, không báo sạch", "HP_FAIL" in sh)
ck("chặn tải lại: thư mục 000 có file bên trong", "file-update.config.tmp/cb" in sh and "chmod 000 $D/file-update.config.tmp" in sh)
ck("#55: máy đã sạch mới xoá bản lỗi đã cất", re.search(r'else if ls -d \$D\.cbold\* .*rm -rf \$D\.cbold\*', sh) is not None)
ck("không có ký tự ' trong lệnh (adb shell bọc an toàn)", "'" not in sh)
wb = PC[PC.find("def wait_boot("):PC.find("def preinstall(")]
ck("wait_boot gọi _hp_boot ngay sau gfx_boot_fix", 0 < wb.find("_hp_boot(name, port)") and wb.find("gfx_boot_fix") < wb.find("_hp_boot(name, port)") < wb.find("set_wallpaper"))
hb = PC[PC.find("def _hp_boot("):PC.find("def wait_boot(")]
ck("khởi động lại tối đa 1 lần / 30 phút", "hp_rb_" in hb and "< 1800" in hb and hb.find("< 1800") < hb.find('"reboot"'))
ck("chỉ khởi động lại khi vừa cất (HP_CLEAN)", 'if t != "HP_CLEAN": return True' in hb)
ck("vòng 5 phút kiểm máy đang chạy", 'mumu_hp_keep(p["name"], p["port"], force=True)' in PC)
ck("giữ dấu bản 10/12j (bộ cập nhật so dấu)", 'PCTL_SUB = "10/12j"' in PC)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

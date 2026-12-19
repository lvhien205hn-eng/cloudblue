# -*- coding: utf-8 -*-
"""19/12r6 · #392: bo trong Box không có tấm nền → thiếu nhịp quét → chạm trễ. Kiểm realvsync.py bằng máy giả (không cần điện thoại)."""
import os, re, sys
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "realphone"))
import realvsync as V
n = 0
def ok(c, m):
    global n
    if not c: print("✗", m); sys.exit(1)
    n += 1

b = V.payload(); ok(b[:4] == b"\x7fELF" and b[18] == 183, "chương trình phải là ELF arm64")
ok(f"cb_vsync {V.VSYNC_VER} " in V.SCRIPT and "\r" not in V.SCRIPT, "tệp khởi động đúng bản, xuống dòng LF")
ok(V.SCRIPT.replace("\r", "") == open(os.path.join(R, "realphone", "cbvsync", "cb_vsync.sh"), encoding="utf-8").read().replace("\r", ""), "SCRIPT khớp nguồn")

def out(root=1, lcd="-1", node=1, sha=V.BIN_SHA, scr=1, placed=1, old=0, run="123", mnt=1, per="16666667", fk=0, boot=1):
    return "\r\n".join(x for x in ("CBV_ROOT" if root else "", f"lcdtype={lcd}" if lcd is not None else "", "/sys/devices/platform/16030000.decon_f/vsync" if node else "",
        f"SHA={sha}", f"SCR={scr}", V.BOOT if placed else "", V.OLD if old else "", f"RUN={run}", f"MNT={mnt}", f"BOOT={boot}", "HWC=[init.svc.vendor.hwcomposer-2-2]: [running]", f"mPeriod: {per} ns (x fps)" if per else "", str(fk)) if x)
new = dict(sha="", scr=0, placed=0, run="", mnt=0)
st = V.parse_status(out()); ok(st["files_ok"] and st["running"] and st["mounted"] and not st["stalled"] and st["hwc"] == "vendor.hwcomposer-2-2", "đọc đủ trạng thái")
ok(V.parse_status(out(per="0"))["stalled"] and V.parse_status(out(per="", fk=5))["stalled"] and not V.parse_status(out(per="", fk=0))["stalled"], "nhận ra máy đói nhịp")
for kw, w in ((dict(), True), (dict(root=0), False), (dict(lcd="7900800"), False), (dict(lcd=None), False), (dict(node=0), False), (dict(lcd="la"), False)):
    ok(V.need(V.parse_status(out(**kw))) is w, f"cần đụng máy? {kw}")
ok(V.need(V.parse_status("")) is False, "không đọc được gì → không đụng")

class May:
    """Máy giả: đếm lệnh; làm mới hiển thị xong thì có nhịp (nếu nhan=True)."""
    def __init__(s, nhan=True, loi_chep=False, **kw): s.kw, s.nhan, s.loi, s.cmd, s.pushed = kw, nhan, loi_chep, [], []
    def sh(s, c, t=0):
        if c == V._ST_CMD: return 0, out(**s.kw)
        s.cmd.append(c)
        if "CBV_PUT" in c: s.kw.update(sha=V.BIN_SHA, scr=1, placed=1); return 0, "CBV_PUT"
        if c.startswith(f"su -c 'rm -f {V.OLD}"): s.kw.update(old=0)
        if f"setsid sh {V.BOOT}" in c:
            s.kw.update(run="9", mnt=1)
            if s.nhan: s.kw.update(per="16666667")
        return 0, ""
    def push(s, a, b): s.pushed.append(b); return (1 if s.loi else 0), "", ""
    def run(s, live): return V.ensure(s.sh, s.push, live=live, log=lambda m: None, sleep=lambda x: None)
    def lam_moi(s): return any("setsid sh" in c for c in s.cmd)

m = May(per="0", **new); r = m.run(True); ok(r["ok"] and r["state"] == "da_bat" and len(m.pushed) == 2 and m.lam_moi(), "máy mới: cài + bật ngay")
m.cmd.clear(); r = m.run(True); ok(r["state"] == "muot" and not m.cmd, "chạy lại: không làm gì thêm")
m = May(per="0", **new); r = m.run(False); ok(r["state"] == "cho_lan_bat_may_sau" and m.pushed and not m.lam_moi(), "máy đang có khách: KHÔNG làm mới hiển thị")
m = May(per="16666667", **new); r = m.run(True); ok(r["state"] == "dang_muot" and not m.pushed and not m.cmd, "ROM Box đã có nhịp: để yên")
m = May(per="0", lcd="7900800", **new); r = m.run(True); ok(r["state"] == "khong_can" and not m.cmd, "máy có tấm nền: không đụng")
m = May(per="16666667", sha="cu", scr=0); r = m.run(True); ok(r["state"] == "muot" and len(m.pushed) == 2 and not m.lam_moi(), "bản cũ: thay tệp, không làm mới")
m = May(per="16666667", sha="cu", scr=0, placed=0, old=1); r = m.run(False); ok(r["state"] == "muot" and V.OLD in m.cmd[0] and "rm -f" in m.cmd[0] and len(m.pushed) == 2 and not m.lam_moi(), "bản thử cũ: xoá tệp lúc khởi động ĐẦU TIÊN rồi thay")
m = May(per="0", lcd="7900800", old=1, **new); m.run(True); ok(V.OLD in m.cmd[0] and not m.pushed, "máy có tấm nền mà còn tệp cũ: chỉ xoá tệp cũ")
ok("post-fs-data.d" not in V.BOOT and "/service.d/" in V.BOOT, "không bao giờ chạy lúc khởi động")
ok(V.SCRIPT.index("boot_completed") < V.SCRIPT.index("-mount"), "chờ máy bật xong rồi mới gắn")
m = May(per="0", loi_chep=True, **new); r = m.run(True); ok(not r["ok"] and r["state"] == "loi_chep" and not m.cmd, "chép lỗi: dừng")
m = May(per="0", nhan=False, **new); r = m.run(True); ok(not r["ok"] and r["state"] == "chua_nhan_nhip", "không nhận nhịp: báo lại")
ok(not any(re.search(r"\breboot\b", c) for c in m.cmd), "không bao giờ khởi động lại máy")

rd = lambda *p: open(os.path.join(R, *p), encoding="utf-8").read()
d, s, w = rd("realphone", "real_daemon.py"), rd("realphone", "sua-may-that.py"), rd("windows", "bang-may-that.pyw")
ok("def real_vsync_fix(" in d and d.count("real_vsync_fix(sr, rented=bool(") == 1 and d.count("real_vsync_fix(sr, rented=_th)") == 1 and "live=not rented" in d, "máy chủ gọi đủ 2 chỗ, có khách thì không làm mới")
ok('"realphone/realvsync.py"' in s and f'VSYNC_VER = "{V.VSYNC_VER}"' in s and '"realvsync.py": "realphone.py"' in s and '"realphone/realvsync.py"' in w, "bộ cập nhật có tệp mới")
print(f"OK test_1912e_nhipquet: {n} phép kiểm")

# 19/12r7 · #399: cbguard không được làm máy ROM gốc Samsung bị « Custom binary blocked by OEM Lock ».
import os, sys
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(R, "windows"))
import realphone as rp
bad = []
def ck(n, ok, x=""):
    print(("  ✓ " if ok else "  ✗ ") + n, "" if ok else x)
    if not ok: bad.append(n)
S9 = "OFP=samsung/star2ltexx/star2lte:10/QP1A.190711.020/G965FXXUHFVG6:user/release-keys\nOHW=samsungexynos9810exynos9810\n"
S10 = S9.replace("star2lte", "beyond1lte").replace("9810", "9820")
BOX = "OFP=Sony/A002SO/A002SO:12/SQ3A/1:user/release-keys\nOHW=samsungexynos9810\n"
def guard(state):
    seen, logs, st = [], [], {"n": 0}
    def sh(c, t=30):
        seen.append(c)
        if c == rp.OEM_STATE_SH: return 0, state
        return 0, "GW_OK UP_OK"
    d = rp.RealPhone.__new__(rp.RealPhone) if hasattr(rp, "RealPhone") else None
    cls = type(d) if d is not None else next(v for v in vars(rp).values() if isinstance(v, type) and hasattr(v, "install_guard"))
    d = cls.__new__(cls); d.sh = sh; d.log = logs.append; d.model = "SM-G965F"
    d.has_root = lambda: True; d._resolve_model = lambda m: m
    def gs():
        st["n"] += 1; return {"alive": st["n"] > 1, "ver": "cu" if st["n"] == 1 else rp.GUARD_VER, "pct": 85}
    d.guard_status = gs
    ok = d.install_guard(85, "SM-G965F")
    return ok, [c for c in seen if "no_factory_reset" in c], logs
ok, c, lg = guard(S9 + "OBIT=1")
ck("ROM gốc S9+: gỡ lệnh cấm, không bao giờ đặt", ok and len(c) == 1 and "no_factory_reset 0" in c[0] and not [x for x in lg if "cbkeep" not in x], (c, lg))   # 22/12: install_guard kèm cbkeep (sh giả trả GW_OK → nhật ký cbkeep riêng)
ok, c, lg = guard(S9 + "OBIT=0")
ck("ROM gốc S9+ đã tắt « Mở khoá OEM » → gỡ + cảnh báo", "no_factory_reset 0" in c[0] and any("Mở khoá OEM" in x for x in lg), (c, lg))
ck("S10 ROM gốc cũng không đặt", "no_factory_reset 0" in guard(S10 + "OBIT=0")[1][0])
ck("bo ROM AOSP của Box vẫn chặn khôi phục gốc như cũ", "no_factory_reset 1" in guard(BOX + "OBIT=0")[1][0])
B = rp.oem_reboot_block
ck("chặn khởi động lại: S9+ gốc + OEM tắt", "OEM Lock" in B(lambda c: S9 + "OBIT=0\r\n"))
ck("không chặn: OEM bật · không đọc được · S10 · Box", not any(B(lambda c, s=s: s) for s in (S9 + "OBIT=1", S9, S9 + "OBIT=", S10 + "OBIT=0", BOX + "OBIT=0", "")))
ck("adb lỗi → không ném lỗi, không chặn", B(lambda c: 1 / 0) == "")
g = rp.guard_script(85, "SM-G965F") + rp.integrity_props_script()
ck("không giả giá trị « Mở khoá OEM » nữa", not __import__("re").search(r"(?:re)?setprop\b[^\n]*oem_unlock", g))
D = open(os.path.join(R, "realphone", "real_daemon.py"), encoding="utf-8").read(); A = open(os.path.join(R, "realphone", "real_api.py"), encoding="utf-8").read()
ck("dọn máy sau thuê + chuẩn bị + nút khởi động lại đều hỏi trước", D.count("_real_oem_block(sr, d)") == 2 and "if _omsg: raise RuntimeError(_omsg)" in A)
ck("máy đang tắt « Mở khoá OEM » không được lên Sẵn sàng (#400)", "if _om: issues.append(_om)" in D.split("def real_do_prep(")[1].split("Sẵn sàng\")")[0])
print("Tổng kết 19/12r7:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI"); sys.exit(1 if bad else 0)

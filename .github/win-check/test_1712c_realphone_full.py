# -*- coding: utf-8 -*-
"""17/12r1 · Gói C — Kiểm thử đầy đủ Máy Thật (C1–C5):
  C1. realphone/real_block.py: 3 nhóm shop/social/gamble + extra + allow thắng + bảo vệ KEEP_VISIBLE/NEVER_TOUCH + AXML APK + quét lớp 2 + Private DNS
  C2. windows/reallan.py + bang-may-that.pyw + real_daemon/real_api: kiểm khe box (map / #N / IP tăng dần), trạng thái ok/missing/usb_only/unauthorized/offline/no_net + cách sửa tiếng Việt, admin/real-box-check, act blink
  C3. windows/realphone.py: Files by Google + SAI-4.5.apk (ghim SHA-256 chính thức Aefyr/SAI), không ẩn bởi plan_disable, cấp REQUEST_INSTALL_PACKAGES, giữ qua wipe
  C4. real_api + realtools + real_stream: admin/real-selftest trên máy giả, display {res:"reset"}, rootall qua REAL_ACTS, Knox clone trả câu rõ, real_stream serve_ctl_link cập nhật last_rx + HELLO os
  C5. real_api + realtools + realphone: admin/real-probe, admin/real-sh danh sách trắng CHỈ ĐỌC + chống lách (; | && ` $() > ..), deep_anti_cheat_diag thêm root_capability & box_model_mechanism
"""

import ast
import asyncio
import hashlib
import importlib.util
import io
import json
import os
import re
import struct
import sys
import tempfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))
sys.path.insert(0, os.path.join(ROOT, "realphone"))

import real_block as rb
import reallan as rl
import realphone as rp
import realtools as rt

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" :: {detail}" if detail else ""))


def _build_minimal_axml(pkg_name: str) -> bytes:
    """Dựng 1 AndroidManifest.xml nhị phân (AXML) tối thiểu có thuộc tính package=pkg_name để test AXML parser."""
    strs = ["manifest", "package", pkg_name]
    pool_bytes = b""
    offs = []
    for s in strs:
        offs.append(len(pool_bytes))
        enc = s.encode("utf-16le")
        pool_bytes += struct.pack("<H", len(s)) + enc + b"\x00\x00"
    while len(pool_bytes) % 4:
        pool_bytes += b"\x00"
    sp_hdr_sz = 28
    sp_sstart = sp_hdr_sz + len(strs) * 4
    sp_sz = sp_sstart + len(pool_bytes)
    sp = struct.pack("<HHIIIIII", 0x0001, sp_hdr_sz, sp_sz, len(strs), 0, 0, sp_sstart, 0)
    for o in offs:
        sp += struct.pack("<I", o)
    sp += pool_bytes

    # Start element chunk (0x0102): header 16 bytes + ext 20 bytes + 1 attr 20 bytes = 56 bytes
    # off+20 = name(0="manifest"), off+24 = astart(20), asize(20), acnt(1)
    # attr at off+16+20 = off+36: ns(-1), name(1="package"), raw(2=pkg_name), size/res/type(0x03), data(2)
    el = struct.pack("<HHIIIIIIIIHHHHH", 0x0102, 16, 56, 1, 0xFFFFFFFF, 0xFFFFFFFF, 0, 20, 20, 1, 0, 0, 0, 0, 0)
    # Reconstruct exact layout expected by _parse_axml_package:
    # off+0..8: typ(H)=0x0102, hsz(H)=16, sz(I)=56
    # off+8..16: line(I), comment(I)
    # off+16..20: ns(I)
    # off+20..24: name(I) = 0
    # off+24..30: astart(H)=20, asize(H)=20, acnt(H)=1
    # off+30..36: id/class/style (3*H)
    # off+36..56: attr: ns(I), name(I)=1, raw(I)=2, size(H)=8, res(B)=0, dtype(B)=3, val(I)=2
    el = struct.pack("<HHIIIIIHHH", 0x0102, 16, 56, 1, 0xFFFFFFFF, 0xFFFFFFFF, 0, 20, 20, 1)
    el += struct.pack("<HHH", 0, 0, 0)
    el += struct.pack("<IIIHBBI", 0xFFFFFFFF, 1, 2, 8, 0, 3, 2)
    total = 8 + len(sp) + len(el)
    return struct.pack("<HHI", 0x0003, 8, total) + sp + el


print("== C1. Chặn ứng dụng Máy thật (realphone/real_block.py) ==")
cfg_def = rb.normalize_cfg(None)
ck("C1a. Mặc định (chưa đặt) bật cả 3 nhóm shop/social/gamble",
   cfg_def["on"] is True and cfg_def["cats"] == {"shop": True, "social": True, "gamble": True})

b1, c1, m1 = rb.check_package("com.shopee.vn")
b2, c2, m2 = rb.check_package("com.lazada.android.custom")
b3, c3, m3 = rb.check_package("com.facebook.katana")
b4, c4, m4 = rb.check_package("com.zhiliaoapp.musically")
b5, c5, m5 = rb.check_package("com.taixiu.vip88")
ck("C1b. Chặn đủ 3 nhóm shop / social / gamble (chính xác + tiền tố + từ khoá)",
   b1 and c1 == "shop" and "Mua sắm" in m1
   and b2 and c2 == "shop"
   and b3 and c3 == "social" and "Mạng xã hội" in m3
   and b4 and c4 == "social"
   and b5 and c5 == "gamble" and "Cờ bạc" in m5,
   (b1, c1, b2, c2, b3, c3, b4, c4, b5, c5))

ck("C1c. Thông báo đúng định dạng 'Ứng dụng này bị chặn trên Máy thật (nhóm: …).'",
   m1 == "Ứng dụng này bị chặn trên Máy thật (nhóm: Mua sắm).")

ck("C1d. allow của admin thắng danh sách chặn",
   rb.check_package("com.shopee.vn", {"on": True, "allow": ["com.shopee.vn"]})[0] is False
   and rb.check_package("com.custom.badapp", {"on": True, "extra": ["com.custom.badapp"]})[0] is True)

ck("C1e. KHÔNG BAO GIỜ chặn KEEP_VISIBLE / NEVER_TOUCH / Launcher / Play Store / Chrome / SAI",
   all(rb.check_package(p, {"on": True, "extra": [p]})[0] is False for p in (
       "com.android.chrome", "com.android.vending", "vn.cloudblue.launcher",
       "com.google.android.apps.nbu.files", "com.aefyr.sai", "com.topjohnwu.magisk",
       "com.android.settings", "com.android.packageinstaller",
   )))

with tempfile.TemporaryDirectory() as td:
    apk_p = os.path.join(td, "innocent_game.apk")
    with zipfile.ZipFile(apk_p, "w") as z:
        z.writestr("AndroidManifest.xml", _build_minimal_axml("com.shopee.vn"))
    ib, ic, im, ipkg = rb.inspect_apk_file(apk_p, "innocent_game.apk")
    ck("C1f. Soi AXML bên trong file APK đổi tên vẫn phát hiện com.shopee.vn",
       ib is True and ic == "shop" and ipkg == "com.shopee.vn", (ib, ic, ipkg))

    # Layer 2 scan_and_remove: suspend thay uninstall (dự phòng disable-user), ghi sổ logs/real-block-state.json
    rb_src = open(os.path.join(ROOT, "realphone", "real_block.py"), encoding="utf-8").read()
    ck("C1g0. real_block.py TUYỆT ĐỐI không chứa lệnh 'pm uninstall'", "pm uninstall" not in rb_src)

    log_cmds = []
    def fake_sh_blk(cmd, timeout=25):
        log_cmds.append(cmd)
        if "pm list packages -e" in cmd:
            return 0, "package:com.android.chrome\npackage:com.shopee.vn\npackage:com.facebook.katana\npackage:com.roblox.client\npackage:com.shopowner.poker_tool\n"
        if "pm list packages -s" in cmd:
            return 0, "package:com.android.chrome\n"
        if "pm suspend --user 0 com.shopee.vn" in cmd:
            return 0, "Package com.shopee.vn new suspended state: true"
        if "pm suspend --user 0 com.facebook.katana" in cmd:
            return 1, "Unknown command: suspend"
        if "pm disable-user --user 0 com.facebook.katana" in cmd:
            return 0, "Package com.facebook.katana new state: disabled-user"
        return 0, "DNS_OFF"

    jlog = os.path.join(td, "real-block.jsonl")
    st_f = os.path.join(td, "real-block-state.json")
    sres = rb.scan_and_remove(
        fake_sh_blk, cfg=cfg_def, log_path=jlog, serial="SER01", label="S9 #1",
        state_path=st_f, baseline_pkgs={"user_pkgs": ["com.shopowner.poker_tool"]},
    )
    rem_map = {x["pkg"]: x["action"] for x in sres["blocked"]}
    st_saved = rb.load_block_state(st_f)
    ck("C1g. Lớp 2 dùng pm suspend (dự phòng disable-user), không gỡ app, ghi sổ real-block-state.json + jsonl",
       rem_map == {"com.shopee.vn": "suspend", "com.facebook.katana": "disable"}
       and not any("pm uninstall" in c for c in log_cmds)
       and set(st_saved.get("SER01", {}).keys()) == {"com.shopee.vn", "com.facebook.katana"}
       and st_saved["SER01"]["com.shopee.vn"]["action"] == "suspend"
       and st_saved["SER01"]["com.facebook.katana"]["action"] == "disable"
       and os.path.isfile(jlog) and len(open(jlog, encoding="utf-8").read().splitlines()) == 2,
       (rem_map, st_saved))

    # Baseline app: KHÔNG chặn theo từ khoá regex, nhưng vẫn chặn nếu khớp chính xác hoặc tiền tố
    ck("C1g2. App trong baseline không bị chặn theo từ khoá regex, vẫn chặn khi khớp chính xác / tiền tố",
       rb.check_package("com.shopowner.poker_tool", cfg_def, baseline_pkgs=["com.shopowner.poker_tool"])[0] is False
       and rb.check_package("com.shopowner.poker_tool", cfg_def)[0] is True
       and rb.check_package("com.shopee.vn", cfg_def, baseline_pkgs=["com.shopee.vn"])[0] is True
       and rb.check_package("com.lazada.custom.x", cfg_def, baseline_pkgs=["com.lazada.custom.x"])[0] is True
       and "com.shopowner.poker_tool" not in rem_map)

    # mode=pick: bỏ qua máy không chọn, áp dụng máy được chọn
    cfg_pick = rb.normalize_cfg({"on": True, "mode": "pick", "devices": ["SER01", "bad;cmd", "SER01"]})
    pick_cmds = []
    res_skip = rb.scan_and_remove(
        lambda c, t=25: (pick_cmds.append(c) or (0, "package:com.shopee.vn\n")),
        cfg=cfg_pick, serial="SER02", state_path=st_f,
    )
    ck("C1g3. #211 mode=pick chuẩn hoá devices & bỏ qua hoàn toàn máy không được chọn (SER02)",
       cfg_pick["mode"] == "pick" and cfg_pick["devices"] == ["SER01"]
       and rb.applies_to_device(cfg_pick, "SER01") is True
       and rb.applies_to_device(cfg_pick, "SER02") is False
       and res_skip["applied"] is False and pick_cmds == [],
       (cfg_pick, res_skip, pick_cmds))

    # Tắt (on=False) → tự mở chặn ĐÚNG các gói trong sổ (unsuspend / enable), xoá Private DNS, xoá khỏi sổ
    unblk_cmds = []
    res_off = rb.scan_and_remove(
        lambda c, t=25: (unblk_cmds.append(c) or (0, "DNS_OFF")),
        cfg={"on": False}, serial="SER01", state_path=st_f,
    )
    unblk_map = {x["pkg"]: x["action"] for x in res_off["unblocked"]}
    st_after_off = rb.load_block_state(st_f)
    ck("C1g4. Tắt (on=false) tự mở chặn đúng sổ (unsuspend com.shopee.vn + enable com.facebook.katana), xoá DNS & xoá sổ",
       unblk_map == {"com.shopee.vn": "unsuspend", "com.facebook.katana": "enable"}
       and any("pm unsuspend --user 0 com.shopee.vn" in c for c in unblk_cmds)
       and any("pm enable --user 0 com.facebook.katana" in c for c in unblk_cmds)
       and any("private_dns_mode off" in c for c in unblk_cmds)
       and res_off["dns_cleared"] is True
       and "SER01" not in st_after_off,
       (unblk_map, unblk_cmds, st_after_off))

    # Thêm vào allow → chỉ mở chặn đúng gói được allow
    rb.scan_and_remove(fake_sh_blk, cfg=cfg_def, serial="SER03", state_path=st_f, baseline_pkgs={"user_pkgs": ["com.shopowner.poker_tool"]})
    allow_cmds = []
    res_allow = rb.scan_and_remove(
        lambda c, t=25: (allow_cmds.append(c) or (0, "package:com.shopee.vn\npackage:com.facebook.katana\n" if "list packages -e" in c else "")),
        cfg={"on": True, "allow": ["com.shopee.vn"]}, serial="SER03", state_path=st_f,
    )
    st_after_allow = rb.load_block_state(st_f)
    ck("C1g5. Đưa gói vào allow tự unsuspend đúng gói đó & giữ các gói khác trong sổ",
       [x["pkg"] for x in res_allow["unblocked"]] == ["com.shopee.vn"]
       and any("pm unsuspend --user 0 com.shopee.vn" in c for c in allow_cmds)
       and "com.shopee.vn" not in st_after_allow.get("SER03", {})
       and "com.facebook.katana" in st_after_allow.get("SER03", {}),
       (res_allow, st_after_allow))

    # Bỏ chọn máy ở mode=pick → tự mở chặn đúng sổ của máy bị bỏ chọn & xoá DNS
    drop_cmds = []
    res_drop = rb.scan_and_remove(
        lambda c, t=25: (drop_cmds.append(c) or (0, "DNS_OFF")),
        cfg={"on": True, "mode": "pick", "devices": ["SER99"]}, serial="SER03", state_path=st_f,
    )
    ck("C1g6. Bỏ chọn máy ở mode=pick tự enable/unsuspend gói trong sổ, xoá DNS & xoá sổ",
       [x["pkg"] for x in res_drop["unblocked"]] == ["com.facebook.katana"]
       and any("pm enable --user 0 com.facebook.katana" in c for c in drop_cmds)
       and res_drop["dns_cleared"] is True
       and "SER03" not in rb.load_block_state(st_f),
       (res_drop, drop_cmds))

    dns_cmds = []
    r_on = rb.apply_private_dns(lambda c, t=15: (dns_cmds.append(c) or (0, "DNS_OK")), "family.adguard-dns.com")
    r_off = rb.clear_private_dns(lambda c, t=15: (dns_cmds.append(c) or (0, "DNS_OFF")))
    r_bad = rb.validate_dns_host("bad; rm -rf /")
    ck("C1h. Private DNS đặt/trả sạch + chặn injection tên miền DNS",
       r_on["ok"] and r_on["dns"] == "family.adguard-dns.com" and r_off["ok"] and r_bad == ""
       and any("private_dns_specifier family.adguard-dns.com" in c for c in dns_cmds)
       and any("private_dns_mode off" in c for c in dns_cmds))

    hist = rb.update_blocked_history([{"pkg": f"a.b{i}", "cat": "shop", "at": i} for i in range(4)],
                                     [{"pkg": "c.d1", "cat": "gamble", "at": 10}, {"pkg": "c.d2", "cat": "social", "at": 11}], limit=5)
    ck("C1i. update_blocked_history giữ đúng 5 mục gần nhất", len(hist) == 5 and hist[-1]["pkg"] == "c.d2")


print("\n== C2. Kiểm box — nhận khe lỗi + gợi ý tiếng Việt ==")
boxes_cfg = [{"id": "box1", "name": "Box 1", "node": "win93", "slots": 6, "map": {
    "1": "SR1", "2": "SR2", "3": "SR3", "4": "SR4", "5": "SR5", "6": "SR6"
}}]
seen_box = {
    "SR1": {"state": "device", "via": "lan", "ip": "192.168.1.101", "net_via": "lan"},
    "SR2": {"state": "device", "via": "usb", "ip": ""},
    "SR3": {"state": "unauthorized", "via": "lan", "ip": "192.168.1.103"},
    "SR4": {"state": "offline", "via": "lan", "ip": "192.168.1.104"},
    "SR5": {"state": "device", "via": "lan", "ip": "192.168.1.105", "net_via": "none"},
    # SR6 missing!
}
bres = rl.resolve_box_slots(boxes_cfg=boxes_cfg, seen_devs=seen_box, node_id="win93")
st_by_slot = {it["slot"]: it["slot_state"] for it in bres["boxes"][0]["items"]}
fix_by_slot = {it["slot"]: it["fix"] for it in bres["boxes"][0]["items"]}
ck("C2a. Phân loại đủ 6 trạng thái khe (ok/usb_only/unauthorized/offline/no_net/missing)",
   st_by_slot == {1: "ok", 2: "usb_only", 3: "unauthorized", 4: "offline", 5: "no_net", 6: "missing"},
   st_by_slot)
ck("C2b. Gợi ý tiếng Việt cho khe thiếu + tóm tắt 'Box 1: 1/6 — thiếu khe 2, 3, 4, 5, 6'",
   "không thấy trên LAN" in fix_by_slot[6] and "Box 1: 1/6 — thiếu khe 2, 3, 4, 5, 6" == bres["boxes"][0]["summary"],
   (fix_by_slot[6], bres["boxes"][0]["summary"]))

# Auto assignment by #N label + ascending IP
seen_auto = {
    "A": {"state": "device", "via": "lan", "ip": "192.168.1.50"},
    "B": {"state": "device", "via": "lan", "ip": "192.168.1.20"},
    "C": {"state": "device", "via": "lan", "ip": "192.168.1.99"},
}
db_auto = [{"serial": "C", "label": "S9 #13"}]
bres_auto = rl.resolve_box_slots(boxes_cfg=[], seen_devs=seen_auto, db_devs=db_auto, node_id="win93")
ck("C2c. Chưa có map → tự xếp #13 vào khe 13, còn lại theo IP tăng dần (B=.20 → khe 1, A=.50 → khe 2) + auto=True",
   bres_auto["by_serial"]["C"]["slot"] == 13
   and bres_auto["by_serial"]["B"]["slot"] == 1
   and bres_auto["by_serial"]["A"]["slot"] == 2
   and bres_auto["boxes"][0]["auto"] is True,
   bres_auto["by_serial"])


print("\n== C3. Trình cài APK trên màn hình (Files by Google + SAI ghim SHA-256) ==")
ck("C3a. SAI (com.aefyr.sai) nằm trong KEEP_VISIBLE, NEVER_TOUCH, APK_INSTALLER_KEEP, APK_INSTALL_SOURCES",
   rp.SAI_PKG in rp.KEEP_VISIBLE
   and rp.SAI_PKG in rp.NEVER_TOUCH
   and rp.SAI_PKG in rp.APK_INSTALLER_KEEP
   and rp.SAI_PKG in rp.APK_INSTALL_SOURCES
   and len(rp.SAI_APK_SHA256) == 64)
ck("C3b. plan_disable KHÔNG ẩn Files by Google hay SAI",
   "com.google.android.apps.nbu.files" not in rp.plan_disable(["com.google.android.apps.nbu.files", rp.SAI_PKG, "com.bloat.x"], ["com.google.android.apps.nbu.files", rp.SAI_PKG, "com.bloat.x"])
   and rp.SAI_PKG not in rp.plan_disable(["com.google.android.apps.nbu.files", rp.SAI_PKG, "com.bloat.x"], ["com.google.android.apps.nbu.files", rp.SAI_PKG, "com.bloat.x"]))

with tempfile.TemporaryDirectory() as td:
    bad_f = os.path.join(td, "SAI-4.5.apk")
    open(bad_f, "wb").write(b"tampered" * 20000)
    ck("C3c. sai_apk_fetch từ chối file lệch SHA-256 (không lưu file lạ)",
       rp.sai_apk_fetch([td], get=lambda u, timeout=60: b"bad" * 50000) == "")

    # Mock install with sha256 check bypass via monkeypatching SAI_APK_SHA256 temporarily
    orig_sha = rp.SAI_APK_SHA256
    try:
        fake_apk = b"PK\x03\x04" + b"0" * 120000
        rp.SAI_APK_SHA256 = hashlib.sha256(fake_apk).hexdigest()
        got_p = rp.sai_apk_fetch([td], get=lambda u, timeout=60: fake_apk)
        installed_pkgs = {"com.android.chrome"}
        cmds_inst = []
        def sh_i(c, timeout=30):
            cmds_inst.append(c)
            if c == "pm list packages -d":
                return 0, "package:com.google.android.apps.nbu.files\n"
            if c == "pm list packages":
                return 0, "\n".join(f"package:{p}" for p in installed_pkgs)
            if c == "pm list packages -u":
                return 0, ""
            if "ro.build.version.sdk" in c:
                return 0, "31"
            return 0, ""
        def do_inst(p):
            if "SAI" in os.path.basename(p):
                installed_pkgs.add(rp.SAI_PKG)
            return 0, "Success"
        dev_i = rp.Dev(sh_i, install=do_inst)
        done_i = dev_i.ensure_apk_installer(sai_apk=got_p)
        ck("C3d. ensure_apk_installer bật Files by Google + cài SAI + cấp REQUEST_INSTALL_PACKAGES",
           bool(got_p) and "+com.google.android.apps.nbu.files" in done_i and "+install:sai" in done_i
           and any("REQUEST_INSTALL_PACKAGES" in c and rp.SAI_PKG in c for c in cmds_inst),
           done_i)
    finally:
        rp.SAI_APK_SHA256 = orig_sha


print("\n== C4. Kiểm công cụ (selftest) + sửa display/rootall/clone + real_stream A6 ==")
fake_rot = {"u": "0"}
fake_size = {"ov": None}
def sh_st(cmd, timeout=25):
    if "sys.boot_completed" in cmd: return "1"
    if "user_rotation 1" in cmd: fake_rot["u"] = "1"; return ""
    if "user_rotation 0" in cmd: fake_rot["u"] = "0"; return ""
    if "settings get system user_rotation" in cmd: return fake_rot["u"]
    if cmd == "wm density": return "Physical density: 420\n"
    if "wm size 720x1280" in cmd: fake_size["ov"] = "720x1280"; return ""
    if "wm size reset" in cmd: fake_size["ov"] = None; return ""
    if cmd == "wm size":
        return "Physical size: 1080x2220\n" + (f"Override size: {fake_size['ov']}\n" if fake_size["ov"] else "")
    if "ro.build.version.sdk" in cmd: return "31"
    if "pm list users" in cmd: return "Users:\n  UserInfo{0:Owner:13} running\n"
    if "logcat -d" in cmd: return "01-01 00:00:00.000 I/Test: ok\n"
    if "dumpsys window" in cmd: return "Display: mDisplayId=0\n"
    if "pm list packages" in cmd: return "package:com.android.chrome\n"
    if "GPS_OK" in cmd: return "GPS_OK"
    if "URL_OK" in cmd: return "URL_OK"
    if "L_OK" in cmd: return "L_OK"
    if "UP_OK" in cmd: return "UP_OK"
    if "MAC_OK" in cmd: return "MAC_OK"
    if "CLEAR_OK" in cmd: return "package:/system/app/Chrome.apk\nCLEAR_OK"
    return ""

def adb_st(args, timeout=20):
    if args[0] == "get-state": return "device"
    if args[0] == "exec-out": return b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
    return ""

st_res = rt.real_selftest_run(sh_st, adb_st, reboot=False, serial="SER01")
ck("C4a. real_selftest_run chạy đủ 22 công cụ, đạt 22/22, tự trả rotate=0 & wm size reset",
   st_res["ok"] and st_res["passed"] == st_res["total"] and st_res["total"] >= 20
   and fake_rot["u"] == "0" and fake_size["ov"] is None,
   [(r["tool"], r["ok"], r["msg"]) for r in st_res["results"] if not r["ok"]])

ra_src = open(os.path.join(ROOT, "realphone", "real_api.py"), encoding="utf-8").read()
ck("C4b. real_api.py: REAL_ACTS có rootall · display nhận {res:'reset'} · clone trả câu Knox rõ ràng",
   '"rootall"' in ra_src
   and 'str(b.get("res") or "").strip().lower() == "reset"' in ra_src
   and 'if act == "rootall":' in ra_src
   and "Samsung Knox" in ra_src)

# Test real_stream.py A6 (serve_ctl_link updates sess.last_rx + _receiver TimeoutError + HELLO os)
rs_src = open(os.path.join(ROOT, "realphone", "real_stream.py"), encoding="utf-8").read()
ck("C4c. real_stream.py có os_norm, serve_ctl_link cập nhật sess.last_rx, _receiver bắt TimeoutError",
   "def os_norm(" in rs_src and "sess.last_rx = time.time()" in rs_src and "except asyncio.TimeoutError:" in rs_src)

# Execute serve_ctl_link & os_norm via AST pick
tree_rs = ast.parse(rs_src)
ns_rs = {"re": re, "time": time, "asyncio": asyncio, "json": json, "ssl": __import__("ssl"),
         "C_PING": 0x15, "C_BYE": 0x19, "S_WELCOME": 0x80, "S_PONG": 0x85, "S_ERROR": 0x8F,
         "RTC_INPUT": {0x10}, "CTL_SESS": {}, "err_json": lambda c, m: b"{}"}
for node in tree_rs.body:
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in ("os_norm", "serve_ctl_link"):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "real_stream.py", "exec"), ns_rs)

class _FakeSess:
    closed = False
    last_rx = 0.0
    def _rtc_input(self, b): pass

class _FakeLink:
    closed = False
    def __init__(self):
        self.pkts = [(0x15, b"12345678"), (0x19, b"")]
        self.sent = []
    async def recv(self):
        return self.pkts.pop(0)
    def send_nowait(self, t, p):
        self.sent.append((t, p))
    async def close(self):
        self.closed = True

fs = _FakeSess()
ns_rs["CTL_SESS"]["tok1"] = fs
asyncio.run(ns_rs["serve_ctl_link"](_FakeLink(), {"ctl": "tok1"}))
ck("C4d. serve_ctl_link chạy thật cập nhật sess.last_rx khi nhận PING trên kênh ctl & os_norm cắt 24 ký tự",
   fs.last_rx > 0 and ns_rs["os_norm"]("ios 18.2") == "ios 18.2" and ns_rs["os_norm"]("") == "?" and len(ns_rs["os_norm"]("a" * 50)) == 24)


print("\n== C5. Chẩn đoán chống gian lận game (real-probe · real-sh whitelist · deep_anti_cheat_diag) ==")
good_cmds = [
    "getprop", "getprop ro.product.model", "settings get global adb_enabled", "settings list secure",
    "pm list packages -3", "pm path com.roblox.client", "pm dump com.roblox.client",
    "dumpsys window displays", "service list", "ls -la /data/local/tmp",
    "cat /proc/cmdline", "logcat -d -t 100", "cmd package list packages -3",
    "id", "uname -a", "df -h", "ip addr show eth0",
]
bad_cmds = [
    "getprop; id", "getprop | grep foo", "getprop && id", "getprop `id`", "getprop $(id)",
    "getprop > /sdcard/x", "cat /proc/cmdline\nid", "rm -rf /sdcard/*",
    "settings put global adb_enabled 0", "pm uninstall com.roblox.client",
    "su -c id", "cat /proc/../../../etc/passwd", "dumpsys activity; reboot",
    "sh -c 'getprop'", "cat /data/adb/magisk.db",
]
ok_good = [c for c in good_cmds if not rt.real_sh_validate(c)[0]]
ok_bad = [c for c in bad_cmds if rt.real_sh_validate(c)[0]]
ck("C5a. real_sh_validate cho phép mọi lệnh CHỈ ĐỌC hợp lệ (17/17)", not ok_good, ok_good)
ck("C5b. real_sh_validate CHẶN 100% lệnh ghi & mọi kiểu lách (; | && ` $() > \\n ..)", not ok_bad, ok_bad)

# real_probe_run mock
def sh_pr(cmd, timeout=25):
    if "pm path" in cmd: return "package:/data/app/com.realm.legends/base.apk"
    if "pidof" in cmd: return ""
    if "dumpsys activity activities" in cmd: return "mResumedActivity: ActivityRecord{abc u0 vn.cloudblue.launcher/.Home t1}"
    if "dumpsys activity exit-info" in cmd: return "reason=USER_REQUESTED status=9"
    if "logcat -d" in cmd:
        return (
            "12-17 04:00:01.000 I/ActivityManager: Start proc com.realm.legends\n"
            "12-17 04:00:02.000 W/Pairip: Play Integrity attestation failed (UNVERIFIED)\n"
            "12-17 04:00:03.000 I/Unrelated: noise line\n"
            "12-17 04:00:04.000 E/AndroidRuntime: FATAL EXCEPTION com.realm.legends\n"
        )
    return ""

pr_res = rt.real_probe_run(sh_pr, lambda a, t=20: b"\x89PNG\r\n\x1a\n1234", "com.realm.legends", secs=3, sleep_fn=lambda s: None)
ck("C5c. real_probe_run trả đúng alive=False, top_activity, exit_code, shot_b64, logcat lọc bỏ noise",
   pr_res["ok"] and pr_res["alive"] is False and "vn.cloudblue.launcher/.Home" in pr_res["top_activity"]
   and "USER_REQUESTED(9)" == str(pr_res["exit_code"])
   and bool(pr_res["shot_b64"])
   and len(pr_res["logcat"]) == 3 and all("noise line" not in l for l in pr_res["logcat"]),
   pr_res)

# deep_anti_cheat_diag new sections
diag_sample = (
    "===ID===\nuid=2000(shell)\n"
    "===PROPS===\nro.product.model=Armor 17 Pro\nro.product.board=exynos9810\nro.board.platform=MT6789V/CD\n"
    "ro.boot.flash.locked=0\nro.boot.verifiedbootstate=orange\nro.debuggable=0\nsys.oem_unlock_allowed=1\n"
    "===ROOT_CAP===\nsu_path=\nsu_ver=\nsu_id=\nflash_locked=0\n"
    "===BOX_MODEL_MECH===\n--EM_PROPS--\n[ro.boot.em.model]: [SM-G960F]\n[persist.sys.em.brand]: [Ulefone]\n"
    "--BOX_APPS--\npackage:com.mybox.changer\n--BOX_SVCS--\n42\tbox_spoof_svc: [com.mybox.ISpoof]\n"
)
parsed = rp.parse_deep_diag(diag_sample)
ck("C5d. parse_deep_diag phân tích root_capability & box_model_mechanism (em_props, vendor_box_apps, unusual_services)",
   parsed["root_capability"]["has_su"] is False
   and parsed["root_capability"]["bootloader_locked"] == "0"
   and parsed["root_capability"]["verified_boot"] == "orange"
   and any("ro.boot.em.model" in x for x in parsed["box_model_mechanism"]["em_props"])
   and "com.mybox.changer" in parsed["box_model_mechanism"]["vendor_box_apps"]
   and any("box_spoof_svc" in x for x in parsed["box_model_mechanism"]["unusual_services"]),
   (parsed.get("root_capability"), parsed.get("box_model_mechanism")))


print("\n== Kiểm kênh cập nhật realphone/sua-may-that.py & bang-may-that.pyw ==")
spec = importlib.util.spec_from_file_location("sua_mt_1712r1", os.path.join(ROOT, "realphone", "sua-may-that.py"))
sm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sm)
ck("SUA1. sua-may-that.py VER >= '17/12r1' và có realphone/real_block.py trong FILES + MUST + NEW_WITH",
   sm.VER in ("17/12r1", "17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1")
   and any(gp == "realphone/real_block.py" for gp, *_ in sm.FILES)
   and "real_block.py" in sm.MUST
   and "real_block.py" in sm.NEW_WITH)

miss = []
for gp, local, mark, _svc in sm.FILES:
    data = open(os.path.join(ROOT, gp), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{gp}:{mark}")
    for m in sm.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("SUA2. Mọi mark & MUST trong sua-may-that.py khớp 100%", not miss, miss)

bmt_src = open(os.path.join(ROOT, "windows", "bang-may-that.pyw"), encoding="utf-8").read()
ck("SUA3. bang-may-that.pyw có cột Khe, dòng tổng box_sum_lbl và realphone/real_block.py trong UPDATE_FILES",
   '("khe", "Khe"' in bmt_src and "self.box_sum_lbl" in bmt_src and '("realphone/real_block.py", "real_block.py")' in bmt_src)

for rel in (
    "realphone/real_block.py", "realphone/real_daemon.py", "realphone/real_api.py",
    "realphone/real_stream.py", "realphone/sua-may-that.py",
    "windows/reallan.py", "windows/realphone.py", "windows/realtools.py", "windows/bang-may-that.pyw",
):
    src_b = open(os.path.join(ROOT, rel), "rb").read()
    g = sm.gen_of(src_b)
    ck(f"GEN. {rel} cb-gen >= 2026121701 (got {g})", g >= 2026121701)

print(f"\nTổng kết 17/12r1 (Gói C): {PASS}/{PASS + FAIL} đạt" + ("" if FAIL == 0 else f" ({FAIL} LỖI)"))
sys.exit(0 if FAIL == 0 else 1)

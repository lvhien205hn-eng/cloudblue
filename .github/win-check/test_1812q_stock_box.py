# -*- coding: utf-8 -*-
"""18/12 · #324: Khôi phục ROM gốc — kho-rom có AP_magisk* do ROM Tool tạo KHÔNG làm từ chối oan;
bo Box P30 (không màn hình) được chuyển sang « ROM gốc + Root Magisk » thay vì ROM gốc sạch (mất ADB)."""
import hashlib, io, os, sys, tarfile, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "windows"))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


import realtools as rt  # noqa: E402


def _tar_md5(path, member="boot.img"):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        data = b"x" * 1024
        ti = tarfile.TarInfo(member)
        ti.size = len(data)
        tf.addfile(ti, io.BytesIO(data))
    raw = buf.getvalue()
    with open(path, "wb") as f:
        f.write(raw)
        if path.endswith(".md5"):
            f.write(f"{hashlib.md5(raw).hexdigest()}  {os.path.basename(path)[:-4]}\n".encode())


def _stock(d):
    os.makedirs(d, exist_ok=True)
    _tar_md5(os.path.join(d, "BL_G965FXXUHFVG6_CL1.tar.md5"), "sboot.bin")
    _tar_md5(os.path.join(d, "AP_G965FXXUHFVG6_CL1.tar.md5"), "boot.img")
    _tar_md5(os.path.join(d, "CP_G965FXXUHFVB4_CP1.tar.md5"), "modem.bin")
    _tar_md5(os.path.join(d, "CSC_OXM_G965FOXMHFVE2_CL1.tar.md5"), "cache.img")


def _artifacts(d):
    _tar_md5(os.path.join(d, "AP_magisk_mini_v31.1_G965FXXUHFVG6.tar"))
    for n in ("AP_magisk_mini_v31.1_G965FXXUHFVG6.json", "AP_magisk_v31.1_G965FXXUHFVG6.json"):
        with open(os.path.join(d, n), "w", encoding="utf-8") as f:
            f.write('{"magisk": "31.1", "patched": true}')


with tempfile.TemporaryDirectory() as td:
    kho = os.path.join(td, "kho-rom", "SM-G965F")
    _stock(kho)
    _artifacts(kho)
    ck("mặc định vẫn từ chối (an toàn)", rt.verify_stock_package(kho, check_md5=False)["ok"] is False)
    r = rt.verify_stock_package(kho, expected_model="SM-G965F", check_md5=False, ignore_tool_artifacts=True)
    ck("kho-rom có AP_magisk* do công cụ tạo → vẫn ĐẠT khi bỏ qua tệp công cụ", r["ok"] is True)
    _tar_md5(os.path.join(kho, "AP_shamiko_G965FXXUHFVG6.tar.md5"))
    ck("tệp vá lạ (shamiko) vẫn bị từ chối",
       rt.verify_stock_package(kho, check_md5=False, ignore_tool_artifacts=True)["ok"] is False)

    # real_stock_restore_one: thư mục kho-rom → bỏ qua tệp công cụ; thư mục khác → giữ nghiêm
    kho2 = os.path.join(td, "b", "kho-rom", "SM-G965F")
    _stock(kho2)
    _artifacts(kho2)
    called = {}

    def flash_fn(**kw):
        called.update(kw)
        return {"ok": True, "bootloader_relocked": True}
    try:
        st, pl = rt.real_stock_restore_one("SR_KHO_1", is_rented_fn=lambda s: False, confirm=True, rom_path=kho2,
                                           flash_fn=flash_fn, check_md5=False, model="SM-G965F")
    except TypeError:
        st, pl = rt.real_stock_restore_one("SR_KHO_1", is_rented_fn=lambda s: False, confirm=True, rom_path=kho2,
                                           flash_fn=flash_fn)
    print("   (kho-rom:", st, str(pl.get("msg") or pl.get("error") or "")[:120], ")")
    ck("Khôi phục từ kho-rom qua bước kiểm ROM gốc và tới bước nạp", bool(called))

    other = os.path.join(td, "rom-tu-tai")
    _stock(other)
    _artifacts(other)
    st2, pl2 = rt.real_stock_restore_one("SR_OTHER_1", is_rented_fn=lambda s: False, confirm=True, rom_path=other,
                                         flash_fn=flash_fn)
    ck("thư mục ROM ngoài kho có AP_magisk → vẫn từ chối", st2 == 400 and pl2.get("ok") is False)

CM = open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8").read()
seg = CM[CM.index("    def act_stock_restore(self):"):]
seg = seg[:seg.index("\n    def ", 10)]
ck("bo Box P30 → hỏi chuyển sang ROM gốc + Root Magisk",
   'if mode != "root_magisk" and is_box_spoofed(info):' in seg and 'mode = "root_magisk"' in seg)
ck("chỗ chuyển nằm TRƯỚC nhánh root_magisk",
   seg.index('if mode != "root_magisk" and is_box_spoofed(info):') < seg.index('if mode == "root_magisk":'))

print("FAILS", fails)
sys.exit(1 if fails else 0)

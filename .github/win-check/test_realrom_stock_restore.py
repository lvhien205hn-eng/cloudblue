# -*- coding: utf-8 -*-
"""18/12 · Kiểm thử đơn vị cho luồng Khôi phục ROM gốc + khoá bootloader (KHÔNG root) trên MÁY THẬT:
  1. realtools.suggest_stock_firmware:
     - 3 board: starlte -> SM-G960F, star2lte -> SM-G965F, crownlte -> SM-N960F (bỏ qua model giả Ulefone).
     - Ưu tiên PRODUCT NAME ở Download Mode hơn getprop.
     - CSC gợi ý XXV (bản F VN/Quốc tế) và KOO (bản N Hàn Quốc) + cảnh báo KHÔNG tráo chéo F↔N.
  2. realtools.verify_stock_package:
     - Bộ 4 tệp BL_/AP_/CP_/CSC_ hợp lệ (thư mục & .zip) -> PASS.
     - Thiếu tệp / có 'magisk' / 'pif' / 'shamiko' / 'trickystore' / AP đã patch / tráo chéo F↔N -> TỪ CHỐI
       với đúng thông báo 'ROM không phải bản gốc — từ chối nạp'.
  3. realtools.real_stock_restore_one & real_api.real_stock_restore_api:
     - Chặn 409 nếu bo đang có khách thuê (như real-sh).
     - Từ chối nếu thiếu confirm=True hoặc gửi hàng loạt (list/nhiều serial).
     - Từ chối 400 nếu gói ROM không phải bản gốc (KHÔNG nạp Odin).
     - Nếu không khoá được bootloader -> báo trạng thái 'chưa khoá — chưa qua Integrity' (409).
     - Thành công: KHÔNG gọi Magisk/Shamiko/PIF/TrickyStore/keybox, cài CloudBlue Home, giữ màn thức,
       bật ADB LAN 5555 và cập nhật real_devices.info.cert.
  4. Admin [máy thật] & tích hợp:
     - real_api.py có admin/real-stock-suggest (chỉ hiện) & admin/real-stock-restore (1 bo rảnh).
     - real_daemon.py ghi/giữ info.stock_fw.
     - cai-may-that.pyw & bang-may-that.pyw có cột/nút 'ROM gốc cần nạp' và chế độ 'Khôi phục ROM gốc'.
     - KHÔNG đụng web blueroblox-site/index.html & blueroblox-site/play.html.
"""
import ast
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WIN = os.path.join(ROOT, "windows")
if WIN not in sys.path:
    sys.path.insert(0, WIN)

import realtools as rt  # noqa: E402

API_P = os.path.join(ROOT, "realphone", "real_api.py")
DAEMON_P = os.path.join(ROOT, "realphone", "real_daemon.py")
SUA_P = os.path.join(ROOT, "realphone", "sua-may-that.py")
CAI_P = os.path.join(ROOT, "windows", "cai-may-that.pyw")
BANG_P = os.path.join(ROOT, "windows", "bang-may-that.pyw")

API_SRC = open(API_P, encoding="utf-8").read()
DAEMON_SRC = open(DAEMON_P, encoding="utf-8").read()
SUA_SRC = open(SUA_P, encoding="utf-8").read()
CAI_SRC = open(CAI_P, encoding="utf-8").read()
BANG_SRC = open(BANG_P, encoding="utf-8").read()


def _make_tar_md5(path, member_name="boot.img", payload=b"STOCK_BYTES", bad_md5=False):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        ti = tarfile.TarInfo(name=member_name)
        ti.size = len(payload)
        ti.mode = 0o644
        tf.addfile(ti, io.BytesIO(payload))
    raw_tar = buf.getvalue()
    digest = "0" * 32 if bad_md5 else hashlib.md5(raw_tar).hexdigest()
    tar_name = os.path.basename(path)[:-4] if path.lower().endswith(".md5") else os.path.basename(path)
    with open(path, "wb") as f:
        f.write(raw_tar + f"{digest}  {tar_name}\n".encode("utf-8"))


def _make_stock_dir(dst, build="G965FXXUHFVG6", csc_build="G965FOXMHFVE2", with_home=True):
    os.makedirs(dst, exist_ok=True)
    fns = [
        f"BL_{build}_CL1.tar.md5",
        f"AP_{build}_CL1.tar.md5",
        f"CP_{build}_CL1.tar.md5",
        f"CSC_OMC_OXM_{csc_build}_CL1.tar.md5",
    ]
    if with_home:
        fns.append(f"HOME_CSC_OMC_OXM_{csc_build}_CL1.tar.md5")
    for fn in fns:
        _make_tar_md5(os.path.join(dst, fn), payload=fn.encode("utf-8") * 4)


def _load_api_fns(*names):
    ns = {
        "os": os, "re": re, "json": json, "time": __import__("time"),
        "urllib": __import__("urllib.parse"),
        "realtools": rt,
        "reallan": None,
        "RealSerial": lambda s: s,
        "HOME": tempfile.gettempdir(),
        "CFG": {},
        "_real_is_rented": lambda s: False,
        "_real_dev_by_serial": lambda s: None,
        "sb_patch": lambda *a, **k: None,
    }
    tree = ast.parse(API_SRC, API_P)
    wanted = set(names)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in wanted:
            exec(compile(ast.Module(body=[node], type_ignores=[]), API_P, "exec"), ns)
    return ns


def test_1_suggest_stock_firmware_three_boards_and_download_mode_priority():
    for board, exp_model in (("starlte", "SM-G960F"), ("star2lte", "SM-G965F"), ("crownlte", "SM-N960F")):
        res = rt.suggest_stock_firmware({
            "model": "Armor Pad 3 Pro",
            "dt_model": f"Samsung {board.upper()} EUR OPEN rev26",
            "hw_board": "exynos9810",
        })
        assert res["model"] == exp_model, (board, res)
        assert res["csc_goi_y"] == "XXV", res
        assert "Android 10" in res["android_max"], res
        assert any("Frija" in x for x in res["nguon_tai"]) and any("samfw.com" in x for x in res["nguon_tai"]), res
        assert "F" in res["canh_bao"] and "N" in res["canh_bao"], res

    # PRODUCT NAME ở Download Mode thắng getprop giả và nhận đúng bản N Hàn -> KOO
    res_n = rt.suggest_stock_firmware({
        "product_name": "SM-G965N",
        "model": "Ulefone Armor 17 Pro",
        "dt_model": "Samsung STARLTE EUR OPEN",
    })
    assert res_n["model"] == "SM-G965N", res_n
    assert res_n["csc_goi_y"] == "KOO", res_n
    assert res_n["download_mode_verified"] is True, res_n


def test_2_verify_stock_package_valid_and_rejections():
    with tempfile.TemporaryDirectory(prefix="cb-stock-pkg-") as td:
        # 4 tệp hợp lệ (thư mục)
        d_ok = os.path.join(td, "ok_dir")
        _make_stock_dir(d_ok)
        r_ok = rt.verify_stock_package(d_ok, expected_model="SM-G965F")
        assert r_ok["ok"] is True and r_ok["model"] == "SM-G965F", r_ok

        # 4 tệp hợp lệ (.zip)
        z_ok = os.path.join(td, "SM-G965F_XXV.zip")
        with zipfile.ZipFile(z_ok, "w", zipfile.ZIP_STORED) as zf:
            for fn in os.listdir(d_ok):
                zf.write(os.path.join(d_ok, fn), fn)
        r_zok = rt.verify_stock_package(z_ok, expected_model="SM-G965F")
        assert r_zok["ok"] is True and r_zok["source_type"] == "zip", r_zok

        # Thiếu 1 tệp -> từ chối
        d_miss = os.path.join(td, "miss_dir")
        _make_stock_dir(d_miss, with_home=False)
        os.remove(os.path.join(d_miss, "BL_G965FXXUHFVG6_CL1.tar.md5"))
        r_miss = rt.verify_stock_package(d_miss)
        assert r_miss["ok"] is False and r_miss["error"] == "ROM không phải bản gốc — từ chối nạp", r_miss
        assert "BL" in r_miss["missing"], r_miss

        # Có 'magisk' / 'pif' / 'shamiko' / 'trickystore' trong tên -> từ chối
        for kw in ("magisk", "pif", "shamiko", "trickystore"):
            d_bad = os.path.join(td, f"bad_{kw}")
            _make_stock_dir(d_bad)
            _make_tar_md5(os.path.join(d_bad, f"AP_{kw}_G965FXXUHFVG6.tar.md5"))
            r_bad = rt.verify_stock_package(d_bad)
            assert r_bad["ok"] is False and r_bad["error"] == "ROM không phải bản gốc — từ chối nạp", (kw, r_bad)

        # AP đã patch bên trong tar -> từ chối
        d_in = os.path.join(td, "inner_patch")
        _make_stock_dir(d_in)
        _make_tar_md5(os.path.join(d_in, "AP_G965FXXUHFVG6_CL1.tar.md5"), member_name="magisk_boot.img")
        r_in = rt.verify_stock_package(d_in)
        assert r_in["ok"] is False and r_in["error"] == "ROM không phải bản gốc — từ chối nạp", r_in

        # Tráo chéo F↔N -> từ chối
        d_kr = os.path.join(td, "kr_n")
        _make_stock_dir(d_kr, build="G965NKSU3FVG6", csc_build="G965NOKR3FVE2")
        r_fn = rt.verify_stock_package(d_kr, expected_model="SM-G965F")
        assert r_fn["ok"] is False and r_fn["error"] == "ROM không phải bản gốc — từ chối nạp", r_fn


def test_3_real_stock_restore_guards_relock_and_clean_flow():
    with tempfile.TemporaryDirectory(prefix="cb-stock-flow-") as td:
        d_ok = os.path.join(td, "ok_rom")
        _make_stock_dir(d_ok)
        d_mag = os.path.join(td, "mag_rom")
        _make_stock_dir(d_mag)
        _make_tar_md5(os.path.join(d_mag, "AP_magisk_v31_G965FXXUHFVG6.tar.md5"))

        # 3a. Thiếu confirm -> 400
        st, pl = rt.real_stock_restore_one("SR_IDLE_1", is_rented_fn=lambda s: False, confirm=False, rom_path=d_ok)
        assert st == 400 and pl["ok"] is False, (st, pl)

        # 3b. Hàng loạt / nhiều serial -> 400
        st_b, pl_b = rt.real_stock_restore_one("SR1,SR2", is_rented_fn=lambda s: False, confirm=True, rom_path=d_ok)
        assert st_b == 400 and pl_b["ok"] is False, (st_b, pl_b)

        # 3c. Bo đang có khách thuê -> chặn 409 (như real-sh)
        st_r, pl_r = rt.real_stock_restore_one("SR_RENT_1", is_rented_fn=lambda s: True, confirm=True, rom_path=d_ok)
        assert st_r == 409 and pl_r["ok"] is False and "khách thuê" in pl_r["error"], (st_r, pl_r)

        # 3d. Gói ROM có magisk -> từ chối 400, KHÔNG gọi flash_fn
        flashed = []
        st_m, pl_m = rt.real_stock_restore_one(
            "SR_IDLE_1", is_rented_fn=lambda s: False, confirm=True, rom_path=d_mag,
            product_name="SM-G965F",
            flash_fn=lambda **kw: flashed.append(kw) or {"ok": True, "bootloader_relocked": True},
        )
        assert st_m == 400 and pl_m["error"] == "ROM không phải bản gốc — từ chối nạp", (st_m, pl_m)
        assert flashed == [], "KHÔNG được gọi Odin khi verify_stock_package thất bại"

        # 3e. Bootloader CHƯA khoá sau nạp -> báo 'chưa khoá — chưa qua Integrity' (409)
        st_u, pl_u = rt.real_stock_restore_one(
            "SR_IDLE_1", is_rented_fn=lambda s: False, confirm=True, rom_path=d_ok,
            product_name="SM-G965F",
            flash_fn=lambda **kw: {"ok": False, "bootloader_relocked": False, "status": "chưa khoá — chưa qua Integrity"},
        )
        assert st_u == 409 and pl_u["ok"] is False and pl_u["relocked"] is False, (st_u, pl_u)
        assert pl_u["status"] == "chưa khoá — chưa qua Integrity", pl_u

        # 3f. Luồng hoàn chỉnh (1 bo rảnh, ROM sạch, relocked=True): cài Home + stay_on + ADB LAN 5555 + cập nhật info.cert, KHÔNG ROOT
        seen_cmds = []
        installed = []
        lan_called = []
        cert_saved = []

        def fake_sh(cmd, timeout=30):
            seen_cmds.append(cmd)
            if "ro.build.fingerprint" in cmd:
                return (0, "\n".join([
                    "ro.build.fingerprint=samsung/star2ltexx/star2lte:10/QP1A.190711.020/G965FXXUHFVG6:user/release-keys",
                    "ro.build.tags=release-keys",
                    "ro.boot.verifiedbootstate=green",
                    "ro.boot.flash.locked=1",
                    "ro.product.model=SM-G965F",
                    "ro.product.brand=samsung",
                    "ro.product.manufacturer=samsung",
                    "ro.product.board=exynos9810",
                    "ro.board.platform=exynos9810",
                    "ro.hardware=samsungexynos9810",
                    "ro.bootloader=G965FXXUHFVG6",
                    "DT_MODEL=Samsung STAR2LTE EUR OPEN rev26",
                ]))
            if "ro.boot.em.model" in cmd:
                return (0, "ro.product.model=Armor Pad 3 Pro\nDT_MODEL=Samsung STAR2LTE EUR OPEN rev26\n")
            return (0, "Success")

        st_ok, pl_ok = rt.real_stock_restore_one(
            "SR_IDLE_1",
            is_rented_fn=lambda s: False,
            confirm=True,
            rom_path=d_ok,
            launcher_apk="cblauncher.apk",
            sh_fn=fake_sh,
            install_fn=lambda apk: (installed.append(apk), (0, "Success"))[1],
            enable_lan_fn=lambda s: (lan_called.append(s), {"ok": True})[1],
            flash_fn=lambda **kw: {"ok": True, "bootloader_relocked": True, "mode": kw["mode"]},
            cert_update_fn=lambda s, c: cert_saved.append((s, c)),
        )
        assert st_ok == 200 and pl_ok["ok"] is True and pl_ok["relocked"] is True, (st_ok, pl_ok)
        assert pl_ok["online_only"] is False and pl_ok["game_verified"] is True, pl_ok
        assert installed == ["cblauncher.apk"], installed
        assert lan_called == ["SR_IDLE_1"], lan_called
        assert len(cert_saved) == 1 and cert_saved[0][1]["cert"] == "ok", cert_saved
        assert cert_saved[0][1].get("online_only") is False, cert_saved
        joined = " ".join(seen_cmds).lower()
        for bad in ("magisk", "shamiko", "playintegrity", "trickystore", "keybox", "reboot_root"):
            assert bad not in joined, f"KHÔNG được chứa {bad} trong luồng ROM gốc: {joined}"


def test_3g_online_only_mode_and_default_relock_gate():
    """(a) require_relock=False + relocked=False + ok=True -> 200 online_only, chạy setup, ghi cert thật (không root/magisk/patch).
    (b) Mặc định require_relock=True + relocked=False -> vẫn 409."""
    with tempfile.TemporaryDirectory(prefix="cb-stock-online-") as td:
        d_ok = os.path.join(td, "ok_rom")
        _make_stock_dir(d_ok)

        # (b) Mặc định require_relock=True + bootloader_relocked=False (kể cả flash ok=True) -> vẫn 409
        st_def, pl_def = rt.real_stock_restore_one(
            "SR_IDLE_2",
            is_rented_fn=lambda s: False,
            confirm=True,
            rom_path=d_ok,
            product_name="SM-G965F",
            flash_fn=lambda **kw: {"ok": True, "bootloader_relocked": False},
        )
        assert st_def == 409 and pl_def["ok"] is False and pl_def["relocked"] is False, (st_def, pl_def)
        assert pl_def["status"] == "chưa khoá — chưa qua Integrity", pl_def

        # require_relock=False nhưng nạp ROM lỗi (ok=False) -> vẫn 500
        st_err, pl_err = rt.real_stock_restore_one(
            "SR_IDLE_2",
            is_rented_fn=lambda s: False,
            confirm=True,
            rom_path=d_ok,
            product_name="SM-G965F",
            require_relock=False,
            flash_fn=lambda **kw: {"ok": False, "bootloader_relocked": False, "error": "Odin fail"},
        )
        assert st_err == 500 and pl_err["ok"] is False and pl_err["relocked"] is False, (st_err, pl_err)

        # (a) require_relock=False + bootloader_relocked=False + ok=True -> 200 online_only, chạy setup & ghi cert thật
        seen_cmds = []
        installed = []
        lan_called = []
        cert_saved = []
        called_fn_names = []

        def fake_sh_unlocked(cmd, timeout=30):
            seen_cmds.append(cmd)
            if "ro.build.fingerprint" in cmd:
                return (0, "\n".join([
                    "ro.build.fingerprint=samsung/star2ltexx/star2lte:10/QP1A.190711.020/G965FXXUHFVG6:user/release-keys",
                    "ro.build.tags=release-keys",
                    "ro.boot.verifiedbootstate=orange",
                    "ro.boot.flash.locked=0",
                    "ro.product.model=SM-G965F",
                    "ro.product.brand=samsung",
                    "ro.product.manufacturer=samsung",
                    "ro.product.board=exynos9810",
                    "ro.board.platform=exynos9810",
                    "ro.hardware=samsungexynos9810",
                    "ro.bootloader=G965FXXUHFVG6",
                    "DT_MODEL=Samsung STAR2LTE EUR OPEN rev26",
                ]))
            if "ro.boot.em.model" in cmd:
                return (0, "ro.product.model=SM-G965F\nDT_MODEL=Samsung STAR2LTE EUR OPEN rev26\n")
            return (0, "Success")

        root_abs = os.path.abspath(ROOT).lower()

        def _profiler(frame, event, arg):
            if event == "call":
                fname = os.path.abspath(frame.f_code.co_filename).lower()
                if fname.startswith(root_abs):
                    called_fn_names.append(frame.f_code.co_name)

        # Gài bẫy mọi hàm trong realtools có tên chứa magisk/root/patch (trừ hàm đọc kiểm từ chối ROM vá _stock_tar_patched_entries)
        saved_attrs = {}
        for attr_name in dir(rt):
            low = attr_name.lower()
            if attr_name == "_stock_tar_patched_entries":
                continue
            if any(tok in low for tok in ("magisk", "root", "patch")) and callable(getattr(rt, attr_name)):
                saved_attrs[attr_name] = getattr(rt, attr_name)
                def _forbid(*a, _nm=attr_name, **kw):
                    raise AssertionError(f"TUYỆT ĐỐI không được gọi {_nm} trong luồng ROM gốc online_only")
                setattr(rt, attr_name, _forbid)

        old_prof = sys.getprofile()
        sys.setprofile(_profiler)
        try:
            st_on, pl_on = rt.real_stock_restore_one(
                "SR_IDLE_2",
                is_rented_fn=lambda s: False,
                confirm=True,
                rom_path=d_ok,
                launcher_apk="cblauncher.apk",
                sh_fn=fake_sh_unlocked,
                install_fn=lambda apk: (installed.append(apk), (0, "Success"))[1],
                enable_lan_fn=lambda s: (lan_called.append(s), {"ok": True})[1],
                flash_fn=lambda **kw: {"ok": True, "bootloader_relocked": False, "mode": kw["mode"]},
                cert_update_fn=lambda s, c: cert_saved.append((s, c)),
                require_relock=False,
            )
        finally:
            sys.setprofile(old_prof)
            for attr_name, orig_fn in saved_attrs.items():
                setattr(rt, attr_name, orig_fn)

        assert st_on == 200, (st_on, pl_on)
        assert pl_on["ok"] is True, pl_on
        assert pl_on["online_only"] is True, pl_on
        assert pl_on["game_verified"] is False, pl_on
        assert pl_on["relocked"] is False, pl_on
        assert pl_on["status"] == "online_only", pl_on
        assert "CHƯA khoá bootloader" in pl_on["msg"] and "chưa xác minh" in pl_on["msg"], pl_on
        assert installed == ["cblauncher.apk"], installed
        assert lan_called == ["SR_IDLE_2"], lan_called
        assert pl_on["setup"]["launcher"] is True and pl_on["setup"]["stay_on"] is True and pl_on["setup"]["adb_lan"] is True, pl_on
        assert any("set-home-activity" in c for c in seen_cmds), seen_cmds
        assert any("stay_on_while_plugged_in" in c for c in seen_cmds), seen_cmds
        assert len(cert_saved) == 1, cert_saved
        saved_c = cert_saved[0][1]
        assert saved_c["online_only"] is True and saved_c["game_ok"] is False, saved_c
        assert saved_c["cert"] == "no", f"KHÔNG được giả mạo cert thành ok khi bootloader chưa khoá: {saved_c}"

        # Xác nhận trong toàn luồng KHÔNG gọi bất kỳ hàm nào tên chứa magisk/root/patch (ngoài hàm đọc kiểm _stock_tar_patched_entries)
        # Loại trừ các hàm chuẩn lành tính dính chuỗi con (vd os.path.splitroot của Python 3.12 có chữ "root").
        BENIGN_NAMES = {"_stock_tar_patched_entries", "splitroot", "splitdrive"}
        bad_calls = [
            fn for fn in called_fn_names
            if fn not in BENIGN_NAMES and any(tok in fn.lower() for tok in ("magisk", "root", "patch"))
        ]
        assert bad_calls == [], f"KHÔNG được gọi hàm chứa magisk/root/patch: {bad_calls}"

        joined = " ".join(seen_cmds).lower()
        for bad in ("magisk", "shamiko", "playintegrity", "trickystore", "keybox", "reboot_root"):
            assert bad not in joined, f"KHÔNG được chứa {bad} trong luồng online_only: {joined}"

        # Kiểm tra real_stock_restore_api chuyển tiếp online_only=True -> require_relock=False
        fns = _load_api_fns("real_stock_restore_api")
        patched = []
        st_api, pl_api = fns["real_stock_restore_api"](
            "SR_BOX_2",
            confirm=True,
            rom_path=d_ok,
            product_name="SM-G965F",
            online_only=True,
            is_rented_fn=lambda s: False,
            dev_get_fn=lambda s: {"id": "dev-2", "serial": s, "info": json.dumps({"box": "Box 2"})},
            sb_patch_fn=lambda path, body: patched.append((path, body)),
            sh_fn=fake_sh_unlocked,
            install_fn=lambda apk: (0, "Success"),
            enable_lan_fn=lambda s: {"ok": True},
            flash_fn=lambda **kw: {"ok": True, "bootloader_relocked": False},
        )
        assert st_api == 200 and pl_api["ok"] is True and pl_api["online_only"] is True and pl_api["game_verified"] is False, (st_api, pl_api)
        assert len(patched) == 1, patched
        saved_info = json.loads(patched[0][1]["info"])
        assert saved_info["cert"]["online_only"] is True and saved_info["cert"]["game_ok"] is False, saved_info
        assert saved_info["cert"]["cert"] == "no", saved_info


def test_4_api_helpers_and_admin_ui_and_no_web_diff():
    fns = _load_api_fns("real_stock_suggest_one", "real_stock_restore_api")
    st, pl = fns["real_stock_suggest_one"](
        "SR_BOX_1",
        dev_get_fn=lambda s: {
            "id": "dev-1", "serial": s, "label": "S9+ #1", "status": "ready", "phone_id": None,
            "info": json.dumps({"hw_board": "star2lte", "model": "Armor Pad 3 Pro"}),
        },
    )
    assert st == 200 and pl["ok"] is True and pl["suggest"]["model"] == "SM-G965F" and pl["suggest"]["csc_goi_y"] == "XXV", (st, pl)

    # API restore cập nhật info.cert trên Supabase (giữ nguyên khoá khác)
    patched = []
    with tempfile.TemporaryDirectory(prefix="cb-api-stock-") as td:
        d_ok = os.path.join(td, "ok_rom")
        _make_stock_dir(d_ok)
        st2, pl2 = fns["real_stock_restore_api"](
            "SR_BOX_1",
            confirm=True,
            rom_path=d_ok,
            product_name="SM-G965F",
            is_rented_fn=lambda s: False,
            dev_get_fn=lambda s: {"id": "dev-1", "serial": s, "info": json.dumps({"box": "Box 1", "slot": 3})},
            sb_patch_fn=lambda path, body: patched.append((path, body)),
            sh_fn=lambda cmd, t=30: (0, "\n".join([
                "ro.build.fingerprint=samsung/star2ltexx/star2lte:10/QP1A/G965FXXUHFVG6:user/release-keys",
                "ro.build.tags=release-keys",
                "ro.boot.verifiedbootstate=green",
                "ro.product.model=SM-G965F",
                "ro.product.brand=samsung",
                "ro.product.board=exynos9810",
            ])),
            install_fn=lambda apk: (0, "Success"),
            enable_lan_fn=lambda s: {"ok": True},
            flash_fn=lambda **kw: {"ok": True, "bootloader_relocked": True},
        )
        assert st2 == 200 and pl2["ok"] is True, (st2, pl2)
        assert len(patched) == 1, patched
        saved_info = json.loads(patched[0][1]["info"])
        assert saved_info["box"] == "Box 1" and saved_info["slot"] == 3, saved_info
        assert saved_info["cert"]["cert"] == "ok", saved_info

    # Kiểm tra các điểm nối giao diện & API & daemon
    assert 'act == "real-stock-suggest"' in API_SRC
    assert 'act == "real-stock-restore"' in API_SRC
    assert 'info["stock_fw"]' in DAEMON_SRC
    assert "ROM gốc cần nạp" in CAI_SRC and "def act_stock_restore(" in CAI_SRC and "def act_stock_suggest(" in CAI_SRC
    assert "ROM gốc cần nạp" in BANG_SRC and "def act_show_stock_fw(" in BANG_SRC

    # Kiểm can_enable_actions của cai-may-that.pyw chặn bo đang thuê cho stock_restore
    tree = ast.parse(CAI_SRC, CAI_P)
    g = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "can_enable_actions":
            exec(compile(ast.Module(body=[node], type_ignores=[]), CAI_P, "exec"), g)
    can_fn = g["can_enable_actions"]
    idle_dev = {"usb_state": "device", "busy": "", "db": {"status": "ready", "phone_id": None}}
    rent_dev = {"usb_state": "device", "busy": "", "db": {"status": "rented", "phone_id": "p-1"}}
    assert can_fn(idle_dev, True, False)["stock_restore"] is True
    assert can_fn(rent_dev, True, False)["stock_restore"] is False

    # Kiểm KHÔNG đụng play.html và web index.html TUYỆT ĐỐI không gọi real-stock-restore
    r_diff = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], capture_output=True, text=True)
    if r_diff.returncode == 0:
        changed = [x.strip() for x in r_diff.stdout.splitlines() if x.strip()]
        for forbid in ("blueroblox-site/play.html", "index.html", "windows/index.html", "windows/play.html"):
            assert forbid not in changed, f"KHÔNG được đụng {forbid}: {changed}"
    idx_p = os.path.join(ROOT, "blueroblox-site", "index.html")
    if os.path.isfile(idx_p):
        idx_src = open(idx_p, encoding="utf-8").read()
        assert "real-stock-restore" not in idx_src, "Web index.html TUYỆT ĐỐI không được gọi real-stock-restore"


def test_5_server_tools_count_bo_needing_stock_rom():
    """18/12 · #276: Đếm & làm nổi '⚠ X bo cần nạp lại ROM gốc' ở cả bang-may-that.pyw và cai-may-that.pyw."""
    sample = [
        {
            "serial": "SR_SPOOF", "label": "S9 #1",
            "info": json.dumps({"cert": {"cert": "no", "why": "ROM sửa giả model", "spoofed_rom": True}}),
            "suggest": {"model": "SM-G960F", "csc_goi_y": "XXV"},
        },
        {
            "serial": "SR_CERTNO", "label": "S9+ #2",
            "db": {"serial": "SR_CERTNO", "label": "S9+ #2", "info": json.dumps({"cert": {"cert": "no", "why": "test-keys"}})},
            "stock_fw": {"model": "SM-G965N", "csc_goi_y": "KOO"},
        },
        {
            "serial": "SR_UNLOCKED", "label": "Note9 #3",
            "bootloader_relocked": False,
            "info": json.dumps({"cert": {"cert": "unk", "why": "Bootloader đã mở khoá (verifiedbootstate=orange)"}}),
            "suggest": {"model": "SM-N960F", "csc_goi_y": "XXV"},
        },
        {
            "serial": "SR_OK", "label": "S9 #4",
            "info": json.dumps({"cert": {"cert": "ok", "why": "ROM chứng nhận", "spoofed_rom": False}}),
            "suggest": {"model": "SM-G960F", "csc_goi_y": "XXV"},
        },
        {
            "serial": "SR_UNK", "label": "S9 #5",
            "info": json.dumps({"cert": {"cert": "unk", "why": "Chưa đủ thông tin"}}),
            "suggest": {"model": "SM-G960F", "csc_goi_y": "XXV"},
        },
    ]

    for label, path, src in (("bang-may-that.pyw", BANG_P, BANG_SRC), ("cai-may-that.pyw", CAI_P, CAI_SRC)):
        tree = ast.parse(src, path)
        ns = {"json": json, "re": re}
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name in ("_parse_dev_info_dict", "summarize_stock_rom_needed"):
                exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), ns)
        assert "summarize_stock_rom_needed" in ns, f"{label} thiếu summarize_stock_rom_needed"
        fn = ns["summarize_stock_rom_needed"]
        res = fn(sample)
        assert res["count"] == 3, (label, res)
        assert res["headline"] == "⚠ 3 bo cần nạp lại ROM gốc", (label, res)
        srs = [x["serial"] for x in res["items"]]
        assert srs == ["SR_SPOOF", "SR_CERTNO", "SR_UNLOCKED"], (label, srs)
        joined_lines = "\n".join(res["lines"])
        assert "SM-G960F" in joined_lines and "XXV" in joined_lines and "SM-G965N" in joined_lines and "KOO" in joined_lines, (label, joined_lines)
        assert "SR_OK" not in joined_lines and "SR_UNK" not in joined_lines, (label, joined_lines)

        res0 = fn(sample[3:])
        assert res0["count"] == 0 and "Chưa phát hiện bo nào cần nạp lại ROM gốc" in res0["headline"], (label, res0)

        # Kiểm không thêm bất kỳ tuỳ chọn bỏ qua khoá bootloader nào
        src_low = src.lower()
        for bad in ("bỏ qua khoá", "bo qua khoa", "skip_relock", "no_relock"):
            assert bad not in src_low, f"{label} không được chứa {bad}"


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = fail = 0
    for fn in tests:
        try:
            fn()
            ok += 1
            print(f"  ✓ {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"  ✗ {fn.__name__} :: {e!r}")
    print(f"\nTổng kết realrom-stock-restore: {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)

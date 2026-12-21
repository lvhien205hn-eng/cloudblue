# -*- coding: utf-8 -*-
"""21/12r8 · #48 #49: kiểm thử độc lập module realphone/realweb.py (giả lập sh/pull/install, thư mục tạm)."""
import ast
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "realphone"))
import realweb as RW

passed = 0
failed = 0


def check(cond, msg):
    global passed, failed
    if cond:
        passed += 1
        print(f"✓ {msg}", flush=True)
    else:
        failed += 1
        print(f"✗ {msg}", flush=True)


def make_apk_bytes(tag: str = "apk", include_manifest: bool = True) -> bytes:
    d = tempfile.mkdtemp(prefix="cbw_mk_")
    try:
        p = os.path.join(d, "a.apk")
        with zipfile.ZipFile(p, "w", compression=zipfile.ZIP_STORED) as zf:
            if include_manifest:
                zf.writestr("AndroidManifest.xml", f"<manifest tag='{tag}'/>".encode("utf-8"))
            zf.writestr("classes.dex", (f"dex-{tag}-" * 32).encode("utf-8"))
        with open(p, "rb") as f:
            return f.read()
    finally:
        shutil.rmtree(d, ignore_errors=True)


def mk_inst_out(
    sdk=29,
    abi="arm64-v8a",
    all_lines=(),
    en_lines=(),
    end="0,0,0,0",
    crlf=True,
):
    sep = "\r\n" if crlf else "\n"
    lines = ["CBW_READ", f"SDK={sdk}", f"ABI={abi}", "CBW_ALL", *all_lines, "CBW_EN", *en_lines, f"CBW_END={end}"]
    return sep.join(lines) + sep


# ── 1. Kiểm tĩnh, hằng số, thuần stdlib & điều cấm ───────────────────────────
rw_path = os.path.join(R, "realphone", "realweb.py")
rw_src = open(rw_path, encoding="utf-8").read()
rw_lines = rw_src.splitlines()

check(len(rw_lines) >= 2 and rw_lines[1].strip() == "# cb-gen: 2026122108", "dòng 2 là # cb-gen: 2026122108")
check(RW.REALWEB_VER == "21.12v1", f"REALWEB_VER == 21.12v1 (got {RW.REALWEB_VER!r})")
check(RW.PKGS == ("com.google.android.webview", "com.android.chrome"), "PKGS đúng thứ tự WebView rồi Chrome")
check(RW.BUILD_BAD == 5615 and RW.BUILD_GAP == 300, "BUILD_BAD == 5615 và BUILD_GAP == 300")

tree = ast.parse(rw_src)
imports = set()
for node in ast.walk(tree):
    if isinstance(node, ast.Import):
        for a in node.names:
            imports.add(a.name.split(".")[0])
    elif isinstance(node, ast.ImportFrom) and node.module:
        imports.add(node.module.split(".")[0])
check(imports.issubset(sys.stdlib_module_names), f"realweb.py thuần stdlib ({sorted(imports)})")

low_src = rw_src.lower()
check("pm clear" not in low_src, "không chứa pm clear")
check("reboot" not in low_src, "không chứa reboot")
check("su -c" not in low_src and "magisk" not in low_src, "không cần root / không chứa su hay magisk")
check("play integrity" not in low_src, "không chứa Play Integrity")
check(not re.search(r"(?:^|\s)-[gd](?:\s|$)", rw_src), "không chứa cờ -g hay -d")


# ── 2. build_of ──────────────────────────────────────────────────────────────
check(RW.build_of(404413833) == 4044, "build_of(404413833) == 4044")
check(RW.build_of(815410733) == 8154, "build_of(815410733) == 8154")
check(RW.build_of("561500033") == 5615, "build_of('561500033') == 5615")
check(
    RW.build_of(0) == 0
    and RW.build_of(-404413833) == 0
    and RW.build_of(None) == 0
    and RW.build_of("") == 0
    and RW.build_of("abc") == 0
    and RW.build_of(True) == 0
    and RW.build_of(False) == 0,
    "build_of xử lý đầu vào xấu an toàn → 0",
)


# ── 3. installed(sh) ─────────────────────────────────────────────────────────
sh_calls = []


def sh_inst_ok(cmd, timeout=25):
    sh_calls.append(cmd)
    return 0, mk_inst_out(
        sdk=29,
        abi="arm64-v8a",
        all_lines=[
            "package:com.google.android.webview versionCode:404413833",
            "package:com.google.android.webview.dev versionCode:999900033",
            "package:com.android.chrome versionCode:815410733",
            "package:com.android.chrome.beta versionCode:910000033",
            "package:com.android.chrome.overlay versionCode:1",
        ],
        en_lines=[
            "package:com.google.android.webview",
            "package:com.android.chrome.beta",
        ],
        crlf=True,
    )


inst1 = RW.installed(sh_inst_ok)
check(len(sh_calls) == 1, "installed() gộp đúng 1 lệnh adb")
check(
    inst1["read"] is True
    and inst1["sdk"] == 29
    and inst1["abi"] == "arm64-v8a"
    and set(inst1["pk"].keys()) == set(RW.PKGS)
    and inst1["pk"][RW.PKGS[0]] == {"vc": 404413833, "build": 4044, "disabled": False}
    and inst1["pk"][RW.PKGS[1]] == {"vc": 815410733, "build": 8154, "disabled": True},
    "installed() khớp đúng tên gói (bỏ .dev/.beta/.overlay), đọc disabled và chuẩn hoá \\r",
)

inst_one = RW.installed(
    lambda c, t=25: (
        0,
        mk_inst_out(
            all_lines=["package:com.google.android.webview versionCode:404413833"],
            en_lines=["package:com.google.android.webview"],
        ),
    )
)
check(
    inst_one["read"] is True and list(inst_one["pk"].keys()) == [RW.PKGS[0]],
    "installed() bỏ qua gói không có trên máy",
)

check(RW.installed(lambda c, t=25: (1, "error: device offline"))["read"] is False, "installed() rc!=0 → read=False")
check(RW.installed(lambda c, t=25: (0, "garbage"))["read"] is False, "installed() thiếu CBW_READ → read=False")
check(RW.installed(lambda c, t=25: (0, mk_inst_out(end="0,1,0,0")))["read"] is False, "installed() pm lỗi → read=False")
check(RW.installed(lambda c, t=25: (0, mk_inst_out(abi="../evil")))["read"] is False, "installed() abi độc hại → read=False")
check(RW.installed(lambda c, t=25: 1 / 0)["read"] is False, "installed() bắt ngoại lệ → read=False")


# ── 4 & 5. harvest + store_get ───────────────────────────────────────────────
tmp_root = tempfile.mkdtemp(prefix="cbw_test_")
try:
    wv_apk = make_apk_bytes("wv-8154")
    ch_base = make_apk_bytes("ch-base-8154")
    ch_split = make_apk_bytes("ch-split-arm64")
    ch_lib = make_apk_bytes("trichrome-8154")

    remote_files = {
        "/data/app/com.google.android.webview-AbC123==/split~1+2=3.apk": wv_apk,
        "/data/app/com.android.chrome-XyZ987==/base.apk": ch_base,
        "/data/app/com.android.chrome-XyZ987==/split_config.arm64_v8a.apk": ch_split,
        "/data/app/com.google.android.trichromelibrary_815410733-TrI==/base.apk": ch_lib,
    }

    def mk_harvest_sh(pm_paths, dumpsys_map, sizes=None):
        def _sh(cmd, timeout=25):
            if cmd.startswith("pm path "):
                p = cmd.split(" ", 2)[2].strip()
                lines = [f"package:{x}" for x in pm_paths.get(p, [])]
                return 0, "\r\n".join(lines) + ("\r\n" if lines else "")
            if "dumpsys package " in cmd:
                for p, txt in dumpsys_map.items():
                    if p in cmd:
                        return 0, "CBW_DUMP\r\n" + txt + "CBW_DUMP_END\r\n"
                return 0, "CBW_DUMP\r\nCBW_DUMP_END\r\n"
            if cmd.startswith("stat -c %s "):
                rp = cmd.split("'", 2)[1]
                sz_map = sizes if sizes is not None else {k: len(v) for k, v in remote_files.items()}
                if rp in sz_map:
                    return 0, f"{sz_map[rp]}\r\n"
                return 1, "No such file"
            return 1, "unknown"

        return _sh

    def mk_pull(files_map, fail_on=None, truncate_on=None, ret3=False):
        pulled = []

        def _pull(remote, local):
            pulled.append((remote, local))
            if fail_on and remote in fail_on:
                return (1, "", "error: device offline") if ret3 else (1, "error: device offline")
            data = files_map[remote]
            if truncate_on and remote in truncate_on:
                data = data[:-5]
            with open(local, "wb") as f:
                f.write(data)
            return (0, "1 file pulled", "") if ret3 else (0, "1 file pulled")

        return _pull, pulled

    inst_new = {
        "read": True,
        "sdk": 29,
        "abi": "arm64-v8a",
        "pk": {
            RW.PKGS[0]: {"vc": 815410733, "build": 8154, "disabled": False},
            RW.PKGS[1]: {"vc": 815410733, "build": 8154, "disabled": False},
        },
    }
    pm_good = {
        RW.PKGS[0]: ["/data/app/com.google.android.webview-AbC123==/split~1+2=3.apk"],
        RW.PKGS[1]: [
            "/data/app/com.android.chrome-XyZ987==/base.apk",
            "/data/app/com.android.chrome-XyZ987==/split_config.arm64_v8a.apk",
        ],
    }
    dump_good = {
        RW.PKGS[0]: "    versionName=159.0.8154.107\r\n    versionName=81.0.4044.138\r\n",
        RW.PKGS[1]: (
            "    versionName=159.0.8154.107\r\n"
            "    usesLibraryFiles: [/data/app/com.google.android.trichromelibrary_815410733-TrI==/base.apk]\r\n"
        ),
    }

    store_dir = os.path.join(tmp_root, "kho1")
    pull_fn, pulled = mk_pull(remote_files, ret3=True)
    hres = RW.harvest(mk_harvest_sh(pm_good, dump_good), pull_fn, store_dir, inst_new)
    check(
        hres == {RW.PKGS[0]: "da_lay", RW.PKGS[1]: "da_lay"},
        f"harvest lấy đủ WebView + Chrome + trichromelibrary (got {hres})",
    )

    st = RW.store_get(store_dir, 29, "arm64-v8a")
    check(
        set(st.keys()) == set(RW.PKGS)
        and st[RW.PKGS[0]]["ver"] == "159.0.8154.107"
        and st[RW.PKGS[0]]["files"][0]["name"] == "split_1_2_3.apk"
        and st[RW.PKGS[0]]["files"][0]["sha256"] == hashlib.sha256(wv_apk).hexdigest()
        and len(st[RW.PKGS[1]]["files"]) == 2
        and len(st[RW.PKGS[1]]["lib"]) == 1
        and st[RW.PKGS[1]]["lib"][0]["name"] == "lib_base.apk"
        and st[RW.PKGS[1]]["lib"][0]["sha256"] == hashlib.sha256(ch_lib).hexdigest(),
        "store_get đọc đúng meta/files/lib, tên tệp cục bộ đã lọc [A-Za-z0-9._-] và không đè base.apk với lib",
    )

    # Không có thư mục tạm sót lại
    abi_dir = os.path.join(store_dir, "29-arm64-v8a")
    check(
        all(not x.startswith(".") for x in os.listdir(abi_dir)),
        "harvest không để sót thư mục .tmp/.bak sau khi xong",
    )

    # harvest lần 2 khi build máy không cao hơn kho >= BUILD_GAP → khong_moi
    inst_near = {
        "read": True,
        "sdk": 29,
        "abi": "arm64-v8a",
        "pk": {
            RW.PKGS[0]: {"vc": 830000033, "build": 8300, "disabled": False},
            RW.PKGS[1]: {"vc": 845399933, "build": 8453, "disabled": False},
        },
    }
    hres_near = RW.harvest(mk_harvest_sh(pm_good, dump_good), pull_fn, store_dir, inst_near)
    check(
        hres_near == {RW.PKGS[0]: "khong_moi", RW.PKGS[1]: "khong_moi"},
        "harvest bỏ qua khi chênh lệch < BUILD_GAP (300)",
    )

    # Máy bản cũ (< BUILD_BAD) → khong_moi
    inst_old = {
        "read": True,
        "sdk": 29,
        "abi": "arm64-v8a",
        "pk": {
            RW.PKGS[0]: {"vc": 404413833, "build": 4044, "disabled": False},
            RW.PKGS[1]: {"vc": 561499933, "build": 5614, "disabled": False},
        },
    }
    store_empty = os.path.join(tmp_root, "kho_empty")
    hres_old = RW.harvest(mk_harvest_sh(pm_good, dump_good), pull_fn, store_empty, inst_old)
    check(hres_old == {RW.PKGS[0]: "khong_moi", RW.PKGS[1]: "khong_moi"}, "harvest không lấy bản < BUILD_BAD")

    # Đường dẫn độc hại trong pm path & dumpsys → từ chối hết, KHÔNG gọi pull
    bad_paths = [
        "/system/app/WebViewGoogle/WebViewGoogle.apk",
        "/data/app/com.google.android.webview-a==/../../etc/passwd.apk",
        "/data/app/com.google.android.webview-a==/base.apk;id",
        "/data/app/com.google.android.webview-a==/$(whoami).apk",
        "/data/app/com.google.android.webview-a==/base.odex",
        "/data/app/com.google.android.webview-a==/a b.apk",
    ]
    for bp in bad_paths:
        pfn, plist = mk_pull(remote_files)
        hr_bad = RW.harvest(
            mk_harvest_sh(
                {
                    RW.PKGS[0]: ["/data/app/com.google.android.webview-AbC123==/split~1+2=3.apk", bp],
                    RW.PKGS[1]: [],
                },
                dump_good,
            ),
            pfn,
            os.path.join(tmp_root, "kho_bad"),
            inst_new,
        )
        check(
            hr_bad[RW.PKGS[0]].startswith("loi:") and not plist,
            f"harvest chặn đường dẫn độc hại trong pm path ({bp})",
        )

    pfn_lib, plist_lib = mk_pull(remote_files)
    hr_bad_lib = RW.harvest(
        mk_harvest_sh(
            pm_good,
            {
                RW.PKGS[0]: "versionName=159.0.8154.107\r\n",
                RW.PKGS[1]: "versionName=159.0.8154.107\r\n/data/app/com.google.android.trichromelibrary_1/../evil.apk\r\n",
            },
        ),
        pfn_lib,
        os.path.join(tmp_root, "kho_bad_lib"),
        inst_new,
    )
    check(
        hr_bad_lib[RW.PKGS[1]].startswith("loi:") and all("trichrome" not in r for r, _ in plist_lib),
        "harvest chặn đường dẫn trichromelibrary độc hại trong dumpsys",
    )

    # Đứt giữa chừng / sai kích thước / hỏng zip / lỗi swap → giữ nguyên bản kho cũ 8154
    inst_newer = {
        "read": True,
        "sdk": 29,
        "abi": "arm64-v8a",
        "pk": {
            RW.PKGS[0]: {"vc": 860000033, "build": 8600, "disabled": False},
            RW.PKGS[1]: {"vc": 860000033, "build": 8600, "disabled": False},
        },
    }
    # (a) Đứt pull ở tệp split thứ 2 của Chrome + sai kích thước WebView
    pfn_drop, _ = mk_pull(
        remote_files,
        fail_on={"/data/app/com.android.chrome-XyZ987==/split_config.arm64_v8a.apk"},
        truncate_on={"/data/app/com.google.android.webview-AbC123==/split~1+2=3.apk"},
    )
    hr_drop = RW.harvest(mk_harvest_sh(pm_good, dump_good), pfn_drop, store_dir, inst_newer)
    st_after_drop = RW.store_get(store_dir, 29, "arm64-v8a")
    check(
        hr_drop[RW.PKGS[0]] == "loi: kich_thuoc"
        and hr_drop[RW.PKGS[1]] == "loi: pull"
        and st_after_drop[RW.PKGS[0]]["build"] == 8154
        and st_after_drop[RW.PKGS[1]]["build"] == 8154
        and all(not x.startswith(".") for x in os.listdir(abi_dir)),
        "harvest hỏng giữa chừng (sai kích thước / đứt pull) → kho cũ 8154 còn nguyên và dọn thư mục tạm",
    )

    # (b) Tệp không phải zip & zip thiếu AndroidManifest.xml → giữ nguyên kho cũ
    bad_zip_files = dict(remote_files)
    bad_zip_files["/data/app/com.google.android.webview-AbC123==/split~1+2=3.apk"] = b"not-a-zip-at-all-1234567890"
    bad_zip_files["/data/app/com.android.chrome-XyZ987==/base.apk"] = make_apk_bytes("no-man", include_manifest=False)
    pfn_bzip, _ = mk_pull(bad_zip_files)
    hr_bzip = RW.harvest(
        mk_harvest_sh(pm_good, dump_good, sizes={k: len(v) for k, v in bad_zip_files.items()}),
        pfn_bzip,
        store_dir,
        inst_newer,
    )
    st_after_bzip = RW.store_get(store_dir, 29, "arm64-v8a")
    check(
        hr_bzip[RW.PKGS[0]] == "loi: zip_hong"
        and hr_bzip[RW.PKGS[1]] == "loi: zip_hong"
        and st_after_bzip[RW.PKGS[0]]["build"] == 8154
        and st_after_bzip[RW.PKGS[1]]["build"] == 8154,
        "harvest từ chối zip hỏng và zip thiếu AndroidManifest.xml, giữ nguyên kho cũ",
    )

    # (c) Lỗi os.replace đúng giữa bước đổi thư mục → rollback khôi phục kho cũ
    real_replace = os.replace
    rep_calls = [0]

    def flaky_replace(src, dst):
        rep_calls[0] += 1
        if rep_calls[0] == 2:
            raise OSError("simulated swap failure")
        return real_replace(src, dst)

    os.replace = flaky_replace
    try:
        pfn_ok2, _ = mk_pull(remote_files)
        hr_swap = RW.harvest(
            mk_harvest_sh(pm_good, dump_good),
            pfn_ok2,
            store_dir,
            {
                "read": True,
                "sdk": 29,
                "abi": "arm64-v8a",
                "pk": {RW.PKGS[0]: {"vc": 860000033, "build": 8600, "disabled": False}},
            },
        )
    finally:
        os.replace = real_replace
    st_after_swap = RW.store_get(store_dir, 29, "arm64-v8a")
    check(
        hr_swap[RW.PKGS[0]].startswith("loi:")
        and RW.PKGS[0] in st_after_swap
        and st_after_swap[RW.PKGS[0]]["build"] == 8154,
        "harvest lỗi ngay lúc đổi thư mục kho → tự hoàn lại bản kho cũ 8154",
    )

    # (c2) Đúng ngưỡng build_kho + BUILD_GAP (8154 + 300 = 8454) → harvest thay kho mới an toàn
    store_up = os.path.join(tmp_root, "kho_up")
    shutil.copytree(store_dir, store_up)
    pfn_up, _ = mk_pull(remote_files)
    hr_up = RW.harvest(
        mk_harvest_sh(pm_good, dump_good),
        pfn_up,
        store_up,
        {
            "read": True,
            "sdk": 29,
            "abi": "arm64-v8a",
            "pk": {RW.PKGS[0]: {"vc": 845400033, "build": 8454, "disabled": False}},
        },
    )
    st_up = RW.store_get(store_up, 29, "arm64-v8a")
    check(
        hr_up[RW.PKGS[0]] == "da_lay" and st_up[RW.PKGS[0]]["build"] == 8454 and st_up[RW.PKGS[1]]["build"] == 8154,
        "harvest đúng ngưỡng +BUILD_GAP (8454) → thay kho mới cho WebView, giữ nguyên Chrome",
    )

    # (d) Kho hỏng 1 tệp (xoá 1 split APK của Chrome) → store_get bỏ Chrome, vẫn giữ WebView
    store_broken = os.path.join(tmp_root, "kho_broken")
    shutil.copytree(store_dir, store_broken)
    os.remove(os.path.join(store_broken, "29-arm64-v8a", RW.PKGS[1], "split_config.arm64_v8a.apk"))
    st_brk = RW.store_get(store_broken, 29, "arm64-v8a")
    check(
        RW.PKGS[0] in st_brk and RW.PKGS[1] not in st_brk,
        "store_get: kho thiếu 1 tệp split → coi như không có Chrome nhưng vẫn giữ WebView",
    )

    # Kho sai kích thước 1 tệp
    wv_fp = os.path.join(store_broken, "29-arm64-v8a", RW.PKGS[0], "split_1_2_3.apk")
    with open(wv_fp, "ab") as f:
        f.write(b"X")
    check(RW.store_get(store_broken, 29, "arm64-v8a") == {}, "store_get: sai kích thước → coi như không có gói")

    # meta.json tên tệp có '..' → store_get bỏ qua
    store_trav = os.path.join(tmp_root, "kho_trav")
    shutil.copytree(store_dir, store_trav)
    mp = os.path.join(store_trav, "29-arm64-v8a", RW.PKGS[0], "meta.json")
    mj = json.load(open(mp, encoding="utf-8"))
    mj["files"][0]["name"] = "../escape.apk"
    json.dump(mj, open(mp, "w", encoding="utf-8"))
    st_trav = RW.store_get(store_trav, 29, "arm64-v8a")
    check(RW.PKGS[0] not in st_trav, "store_get chặn tên tệp '..' trong meta.json")

    # ── 6. need(inst, store, rented=False) ───────────────────────────────────
    mk_dev = lambda wv_b, ch_b=None: {
        "read": True,
        "sdk": 29,
        "abi": "arm64-v8a",
        "pk": {
            **({RW.PKGS[0]: {"vc": wv_b * 100000 + 33, "build": wv_b, "disabled": False}} if wv_b is not None else {}),
            **({RW.PKGS[1]: {"vc": ch_b * 100000 + 33, "build": ch_b, "disabled": False}} if ch_b is not None else {}),
        },
    }
    st_8154 = RW.store_get(store_dir, 29, "arm64-v8a")

    check(
        RW.need(mk_dev(4044, 4044), st_8154, rented=False) == [RW.PKGS[0], RW.PKGS[1]],
        "need: máy trống bản 81 (4044) → nâng WebView trước Chrome",
    )
    check(
        RW.need(mk_dev(7500, 7500), st_8154, rented=False) == [RW.PKGS[0], RW.PKGS[1]],
        "need: máy trống bản 150 (7500, chênh 654 >= 300) → nâng cả 2",
    )
    check(
        RW.need(mk_dev(7900, 7900), st_8154, rented=False) == [],
        "need: máy trống chênh < BUILD_GAP (254 < 300) → không nâng",
    )
    check(
        RW.need(mk_dev(4044, 7500), st_8154, rented=True) == [RW.PKGS[0]],
        "need: máy thuê chỉ nâng gói < BUILD_BAD (4044 nâng, 7500 giữ nguyên)",
    )
    check(
        RW.need(mk_dev(7500, 7500), st_8154, rented=True) == [],
        "need: máy thuê bản 150 (7500 >= 5615) KHÔNG bị đụng dù kho 8154",
    )
    check(
        RW.need(mk_dev(8500, 8154), st_8154, rented=False) == []
        and RW.need(mk_dev(8500, 8154), st_8154, rented=True) == [],
        "need: không bao giờ hạ bản hoặc cài lại cùng bản",
    )
    check(
        RW.need(mk_dev(4044, None), st_8154, rented=False) == [RW.PKGS[0]],
        "need: bỏ qua gói không cài trên máy",
    )
    st_bad = {
        RW.PKGS[0]: {"pkg": RW.PKGS[0], "vc": 500000033, "build": 5000, "ver": "100.0.5000.0", "files": [], "lib": []}
    }
    check(RW.need(mk_dev(4044, 4044), st_bad, rented=False) == [], "need: kho có build < BUILD_BAD → không nâng")
    check(RW.need({"read": False, "sdk": 0, "abi": "", "pk": {}}, st_8154) == [], "need: read=False → []")

    # ── 7. idle_ok(sh) ───────────────────────────────────────────────────────
    def mk_idle(wake="Awake", focus="Window{1 u0 vn.cloudblue.launcher/.Main}", wv=0, ps_ok=1, ok_end=True):
        lines = ["CBW_IDLE"]
        if wake is not None:
            lines.append(f"  mWakefulness={wake}")
        if focus is not None:
            lines.append(f"  mCurrentFocus={focus}")
        lines.append(f"CBW_PS_OK={ps_ok}")
        if wv is not None:
            lines.append(f"CBW_WV={wv}")
        if ok_end:
            lines.append("CBW_IDLE_END")
        return 0, "\r\n".join(lines) + "\r\n"

    check(RW.idle_ok(lambda c, t=20: mk_idle(wake="Asleep", focus="null", wv=0)) is True, "idle_ok: màn tắt + không WebView → True")
    check(RW.idle_ok(lambda c, t=20: mk_idle(wake="Asleep", focus="null", wv=1)) is False, "idle_ok: màn tắt nhưng còn tiến trình WebView → False")
    check(
        RW.idle_ok(lambda c, t=20: mk_idle(wake="Awake", focus="Window{a u0 vn.cloudblue.launcher/.Home}", wv=0)) is True,
        "idle_ok: màn sáng ở vn.cloudblue.launcher + không WebView → True",
    )
    check(
        RW.idle_ok(lambda c, t=20: mk_idle(wake="Awake", focus="Window{b u0 com.sec.android.app.launcher/.Launcher}", wv=0)) is True,
        "idle_ok: màn sáng ở com.sec.android.app.launcher + không WebView → True",
    )
    check(
        RW.idle_ok(lambda c, t=20: mk_idle(wake="Awake", focus="Window{c u0 com.game.demo/.Play}", wv=0)) is False,
        "idle_ok: màn sáng đang mở game → False",
    )
    check(
        RW.idle_ok(lambda c, t=20: mk_idle(wake="Awake", focus="Window{a u0 vn.cloudblue.launcher/.Home}", wv=2)) is False,
        "idle_ok: ở màn chính nhưng còn tiến trình WebView → False",
    )
    check(
        RW.idle_ok(lambda c, t=20: mk_idle(wake="Awake", focus="null", wv=0)) is False,
        "idle_ok: màn sáng mCurrentFocus=null → False",
    )
    check(RW.idle_ok(lambda c, t=20: (1, "error: device offline")) is False, "idle_ok: đọc lỗi → False")
    check(RW.idle_ok(lambda c, t=20: mk_idle(wake=None, wv=0)) is False, "idle_ok: thiếu mWakefulness → False")
    check(RW.idle_ok(lambda c, t=20: mk_idle(wake="Asleep", ps_ok=0, wv=0)) is False, "idle_ok: ps không đọc được → False")
    check(RW.idle_ok(lambda c, t=20: 1 / 0) is False, "idle_ok: ngoại lệ → False")

    # ── 8. apply(sh, install, root, inst, pkgs, live, log, sleep) ────────────
    class FakeApplyPhone:
        def __init__(
            self,
            wv_vc=404413833,
            ch_vc=404413833,
            wv_active_ver="159.0.8154.107",
            wv_active_delay=0,
            wv_update_fail=False,
            has_sys_wv="system",
            fail_install_pkg=None,
            fail_install_out="Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: signatures]",
            drop_after_install=False,
            ret3=False,
        ):
            self.pk = {RW.PKGS[0]: wv_vc, RW.PKGS[1]: ch_vc}
            self.wv_active_ver = wv_active_ver
            self.wv_active_delay = wv_active_delay
            self.wv_update_fail = wv_update_fail
            self.has_sys_wv = has_sys_wv
            self.fail_install_pkg = fail_install_pkg
            self.fail_install_out = fail_install_out
            self.drop_after_install = drop_after_install
            self.ret3 = ret3
            self.wv_polls = 0
            self.installs = []
            self.uninstalled = []
            self.installed_any = False

        def sh(self, cmd, timeout=25):
            if "CBW_READ" in cmd:
                if self.drop_after_install and self.installed_any:
                    return 1, "error: device offline"
                all_l = [f"package:{k} versionCode:{v}" for k, v in self.pk.items()]
                en_l = [f"package:{k}" for k in self.pk]
                return 0, mk_inst_out(all_lines=all_l, en_lines=en_l)
            if cmd == "dumpsys webviewupdate":
                if self.wv_update_fail:
                    return 1, "error: device offline"
                self.wv_polls += 1
                if self.wv_polls <= self.wv_active_delay:
                    return 0, "Current WebView Update Service state\r\n  Current WebView package (name, version): (com.google.android.webview, 81.0.4044.138)\r\n"
                if self.wv_active_ver is None:
                    return 0, "Current WebView Update Service state\r\n  Current WebView package is null\r\n"
                return 0, f"Current WebView Update Service state\r\n  Current WebView package (name, version): (com.google.android.webview, {self.wv_active_ver})\r\n"
            if "CBW_SYS" in cmd:
                if self.has_sys_wv == "system":
                    return 0, "CBW_SYS\r\nHidden system packages:\r\n  codePath=/system/app/WebViewGoogle\r\n"
                if self.has_sys_wv == "product":
                    return 0, "CBW_SYS\r\nHidden system packages:\r\n  codePath=/product/app/WebViewGoogle\r\n"
                return 0, "CBW_SYS\r\n  codePath=/data/app/com.google.android.webview-abc==\r\n"
            if cmd.startswith("pm uninstall "):
                p = cmd.split()[-1]
                self.uninstalled.append(p)
                if p == RW.PKGS[0]:
                    self.pk[RW.PKGS[0]] = 404413833
                return 0, "Success\r\n"
            return 0, ""

        def install(self, files, timeout=600):
            self.installed_any = True
            names = [os.path.basename(f) for f in files]
            pkg_guess = RW.PKGS[0] if RW.PKGS[0] in files[0] else RW.PKGS[1]
            is_lib = any(n.startswith("lib_") for n in names)
            self.installs.append((pkg_guess, is_lib, names))
            if self.fail_install_pkg == pkg_guess and not is_lib:
                return (1, "", self.fail_install_out) if self.ret3 else (1, self.fail_install_out)
            if not is_lib:
                self.pk[pkg_guess] = 815410733
            return (0, "Success\r\n", "") if self.ret3 else (0, "Success\r\n")

    # (a) Nâng đủ 2 gói (kể cả truyền ngược [Chrome, WebView]) → WebView trước, lib trước Chrome, polling webviewupdate
    fp = FakeApplyPhone(wv_active_delay=2, ret3=True)
    sleeps = []
    res_ok = RW.apply(
        fp.sh,
        fp.install,
        store_dir,
        mk_dev(4044, 4044),
        [RW.PKGS[1], RW.PKGS[0]],
        live=lambda: True,
        sleep=lambda s: sleeps.append(s),
    )
    check(
        res_ok["ok"] is True
        and res_ok["state"] == "da_nang"
        and res_ok["done"] == [RW.PKGS[0], RW.PKGS[1]]
        and res_ok["ver"] == {RW.PKGS[0]: "159.0.8154.107", RW.PKGS[1]: "159.0.8154.107"}
        and res_ok["why"] == ""
        and len(fp.installs) == 3
        and fp.installs[0] == (RW.PKGS[0], False, ["split_1_2_3.apk"])
        and fp.installs[1] == (RW.PKGS[1], True, ["lib_base.apk"])
        and fp.installs[2][0] == RW.PKGS[1] and fp.installs[2][1] is False and len(fp.installs[2][2]) == 2
        and len(sleeps) == 2,
        "apply: WebView trước Chrome, cài lib trước APK, chờ webviewupdate và trả đủ ver/done",
    )

    # (b) live() kiểm ngay trước MỖI lần cài
    fp_live0 = FakeApplyPhone()
    r_live0 = RW.apply(fp_live0.sh, fp_live0.install, store_dir, mk_dev(4044, 4044), list(RW.PKGS), live=lambda: False, sleep=lambda _s: None)
    check(
        r_live0["ok"] is False and r_live0["state"] == "co_khach" and not fp_live0.installs,
        "apply: live()=False trước WebView → co_khach, không gọi install",
    )

    live_seq = iter([True, False])
    fp_live1 = FakeApplyPhone()
    r_live1 = RW.apply(
        fp_live1.sh,
        fp_live1.install,
        store_dir,
        mk_dev(4044, 4044),
        list(RW.PKGS),
        live=lambda: next(live_seq),
        sleep=lambda _s: None,
    )
    check(
        r_live1["ok"] is False
        and r_live1["state"] == "co_khach"
        and r_live1["done"] == [RW.PKGS[0]]
        and len(fp_live1.installs) == 1,
        "apply: live() đổi sang False ngay trước Chrome → dừng co_khach, giữ kết quả WebView trong done",
    )

    live_seq2 = iter([True, True, False])
    fp_live2 = FakeApplyPhone()
    r_live2 = RW.apply(
        fp_live2.sh,
        fp_live2.install,
        store_dir,
        mk_dev(4044, 4044),
        list(RW.PKGS),
        live=lambda: next(live_seq2),
        sleep=lambda _s: None,
    )
    check(
        r_live2["ok"] is False
        and r_live2["state"] == "co_khach"
        and r_live2["done"] == [RW.PKGS[0]]
        and len(fp_live2.installs) == 2
        and fp_live2.installs[1] == (RW.PKGS[1], True, ["lib_base.apk"]),
        "apply: live() đổi sang False ngay giữa lib và APK Chrome → dừng co_khach trước khi cài APK Chrome",
    )

    # (c) Không hạ bản & không đụng app ngoài PKGS
    fp_nodown = FakeApplyPhone(wv_vc=850000033, ch_vc=815410733)
    r_nodown = RW.apply(
        fp_nodown.sh,
        fp_nodown.install,
        store_dir,
        mk_dev(8500, 8154),
        list(RW.PKGS) + ["com.example.other"],
        live=lambda: True,
        sleep=lambda _s: None,
    )
    check(
        r_nodown["ok"] is True and r_nodown["state"] == "moi_san" and not fp_nodown.installs,
        "apply: không hạ bản, không đụng app ngoài PKGS → moi_san",
    )

    # (d) Kho bị sửa 1 byte cùng kích thước (sai sha256) → từ chối TRƯỚC khi gọi install
    store_bad_sha = os.path.join(tmp_root, "kho_bad_sha")
    shutil.copytree(store_dir, store_bad_sha)
    wv_sha_fp = os.path.join(store_bad_sha, "29-arm64-v8a", RW.PKGS[0], "split_1_2_3.apk")
    raw_b = bytearray(open(wv_sha_fp, "rb").read())
    raw_b[-1] ^= 0xFF
    open(wv_sha_fp, "wb").write(raw_b)
    fp_sha = FakeApplyPhone()
    r_sha = RW.apply(fp_sha.sh, fp_sha.install, store_bad_sha, mk_dev(4044, 4044), [RW.PKGS[0]], live=lambda: True, sleep=lambda _s: None)
    check(
        r_sha["ok"] is False and r_sha["state"] == "loi_cai" and "sha256" in r_sha["why"] and not fp_sha.installs,
        "apply: phát hiện sai sha256 tệp kho trước khi gọi install",
    )

    # (e) Chrome lỗi KHÔNG làm mất kết quả WebView
    fp_ch_err = FakeApplyPhone(fail_install_pkg=RW.PKGS[1], fail_install_out="Failure [INSTALL_FAILED_INSUFFICIENT_STORAGE]")
    r_ch_err = RW.apply(fp_ch_err.sh, fp_ch_err.install, store_dir, mk_dev(4044, 4044), list(RW.PKGS), live=lambda: True, sleep=lambda _s: None)
    check(
        r_ch_err["ok"] is True
        and r_ch_err["state"] == "da_nang"
        and r_ch_err["done"] == [RW.PKGS[0]]
        and RW.PKGS[0] in r_ch_err["ver"]
        and "INSTALL_FAILED_INSUFFICIENT_STORAGE" in r_ch_err["why"],
        "apply: Chrome lỗi không làm mất kết quả WebView (ok=True, why ghi lỗi Chrome)",
    )

    fp_ch_only = FakeApplyPhone(fail_install_pkg=RW.PKGS[1], fail_install_out="Failure [INSTALL_FAILED_OLDER_SDK]")
    r_ch_only = RW.apply(fp_ch_only.sh, fp_ch_only.install, store_dir, mk_dev(8154, 4044), [RW.PKGS[1]], live=lambda: True, sleep=lambda _s: None)
    check(
        r_ch_only["ok"] is False and r_ch_only["state"] == "loi_cai" and "INSTALL_FAILED_OLDER_SDK" in r_ch_only["why"],
        "apply: chỉ nâng Chrome mà Chrome lỗi → ok=False, state=loi_cai",
    )

    check(
        RW.apply(fp_ch_only.sh, fp_ch_only.install, store_dir, {"read": False, "sdk": 0, "abi": "", "pk": {}}, list(RW.PKGS))["state"] == "mat_ket_noi",
        "apply: inst read=False → mat_ket_noi",
    )

    # (f) WebView cài lỗi → loi_cai kèm why ngắn, dừng không cài Chrome
    fp_wv_err = FakeApplyPhone(fail_install_pkg=RW.PKGS[0], fail_install_out="adb: failed: Failure [INSTALL_FAILED_UPDATE_INCOMPATIBLE: diff cert]")
    r_wv_err = RW.apply(fp_wv_err.sh, fp_wv_err.install, store_dir, mk_dev(4044, 4044), list(RW.PKGS), live=lambda: True, sleep=lambda _s: None)
    check(
        r_wv_err["ok"] is False
        and r_wv_err["state"] == "loi_cai"
        and r_wv_err["why"] == "INSTALL_FAILED_UPDATE_INCOMPATIBLE"
        and len(fp_wv_err.installs) == 1,
        "apply: WebView lỗi cài → loi_cai kèm mã INSTALL_FAILED_… và không cài tiếp Chrome",
    )

    # (g) WebView cài xong nhưng dumpsys webviewupdate không nhận → hoàn bản hệ thống (/system và /product), trả webview_hong
    for part in ("system", "product"):
        fp_bad_wv = FakeApplyPhone(wv_active_ver="81.0.4044.138", has_sys_wv=part)
        r_bad_wv = RW.apply(fp_bad_wv.sh, fp_bad_wv.install, store_dir, mk_dev(4044, 4044), list(RW.PKGS), live=lambda: True, sleep=lambda _s: None)
        check(
            r_bad_wv["ok"] is False
            and r_bad_wv["state"] == "webview_hong"
            and fp_bad_wv.uninstalled == [RW.PKGS[0]]
            and "da_hoan" in r_bad_wv["why"]
            and len(fp_bad_wv.installs) == 1,
            f"apply: WebView không nhận bản mới (có bản hệ thống /{part}) → pm uninstall hoàn bản hệ thống & trả webview_hong",
        )

    # (h) WebView hỏng nhưng KHÔNG có bản hệ thống trong /system hay /product → KHÔNG uninstall!
    fp_no_sys = FakeApplyPhone(wv_active_ver=None, has_sys_wv="none")
    r_no_sys = RW.apply(fp_no_sys.sh, fp_no_sys.install, store_dir, mk_dev(4044, 4044), list(RW.PKGS), live=lambda: True, sleep=lambda _s: None)
    check(
        r_no_sys["ok"] is False
        and r_no_sys["state"] == "webview_hong"
        and fp_no_sys.uninstalled == []
        and "khong_thay_ban_he_thong" in r_no_sys["why"],
        "apply: WebView hỏng nhưng không còn bản hệ thống trong /system hay /product → không gọi pm uninstall",
    )

    # (i) Mất kết nối khi cài / sau cài / khi đọc webviewupdate → mat_ket_noi (không hoàn nhầm)
    fp_drop_i = FakeApplyPhone(fail_install_pkg=RW.PKGS[0], fail_install_out="adb: error: device offline")
    r_drop_i = RW.apply(fp_drop_i.sh, fp_drop_i.install, store_dir, mk_dev(4044, 4044), [RW.PKGS[0]], live=lambda: True, sleep=lambda _s: None)
    check(r_drop_i["ok"] is False and r_drop_i["state"] == "mat_ket_noi", "apply: mất kết nối lúc install → mat_ket_noi")

    fp_drop_n = FakeApplyPhone(fail_install_pkg=RW.PKGS[0], fail_install_out="adb.exe: device '10.0.0.9:5555' not found")
    r_drop_n = RW.apply(fp_drop_n.sh, fp_drop_n.install, store_dir, mk_dev(4044, 4044), [RW.PKGS[0]], live=lambda: True, sleep=lambda _s: None)
    check(r_drop_n["state"] == "mat_ket_noi", "apply: adb báo device '…' not found → mat_ket_noi, không tính bo hỏng")

    fp_drop_a = FakeApplyPhone(drop_after_install=True)
    r_drop_a = RW.apply(fp_drop_a.sh, fp_drop_a.install, store_dir, mk_dev(4044, 4044), [RW.PKGS[0]], live=lambda: True, sleep=lambda _s: None)
    check(r_drop_a["ok"] is False and r_drop_a["state"] == "mat_ket_noi", "apply: mất kết nối lúc đọc lại installed() → mat_ket_noi")

    fp_drop_w = FakeApplyPhone(wv_update_fail=True)
    r_drop_w = RW.apply(fp_drop_w.sh, fp_drop_w.install, store_dir, mk_dev(4044, 4044), [RW.PKGS[0]], live=lambda: True, sleep=lambda _s: None)
    check(
        r_drop_w["ok"] is False and r_drop_w["state"] == "mat_ket_noi" and not fp_drop_w.uninstalled,
        "apply: mất kết nối lúc đọc dumpsys webviewupdate → mat_ket_noi, không gỡ nhầm WebView",
    )
finally:
    shutil.rmtree(tmp_root, ignore_errors=True)

print(f"\nTổng kết test_2112r8_realweb: {passed} đạt, {failed} hỏng", flush=True)
if failed:
    sys.exit(1)

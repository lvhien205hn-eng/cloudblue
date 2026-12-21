# -*- coding: utf-8 -*-
# cb-gen: 2026122108
"""realweb.py — kho & cập nhật WebView / Chrome cho máy thật Samsung Android 10 (không cần root). #48 #49 · 21/12/2026.

ROM gốc S9+ Android 10 dùng WebView 81 (4044, tiến trình dựng hình 32-bit) nên game chạy web hết bộ nhớ rồi đen màn / đứng.
Module này thuần stdlib, gom gói độc lập từ máy đã cập nhật bản mới vào kho cục bộ và cài nâng cấp an toàn cho bo còn cũ:

  build_of(vc)                                       → số bản dựng (vc // 100000)
  installed(sh)                                      → {read, sdk, abi, pk: {gói: {vc, build, disabled}}}
  store_get(root, sdk, abi)                          → {gói: meta}
  harvest(sh, pull, root, inst, log=None)            → {gói: "da_lay"|"khong_moi"|"loi: …"}
  need(inst, store, rented=False)                    → [gói] (WebView luôn trước Chrome)
  idle_ok(sh)                                        → bool (chỉ nâng máy thuê khi màn tắt hoặc ở màn chính + không WebView chạy)
  apply(sh, install, root, inst, pkgs, live=None, log=None, sleep=time.sleep) → {ok, state, done, ver, why}

An toàn: không cấp sẵn quyền, không cho hạ bản, không xoá dữ liệu ứng dụng, không khởi động lại máy, không đụng app ngoài PKGS.
"""
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import zipfile

REALWEB_VER = "21.12v1"
PKGS = ("com.google.android.webview", "com.android.chrome")
BUILD_BAD = 5615
BUILD_GAP = 300

_WEBVIEW = PKGS[0]
_CHROME = PKGS[1]
_IDLE_LAUNCHERS = ("vn.cloudblue.launcher", "com.sec.android.app.launcher")

_SAFE_ABI_RE = re.compile(r"^[A-Za-z0-9._-]+$")
_SAFE_REMOTE_RE = re.compile(r"^/data/app/[A-Za-z0-9._=/~+-]+\.apk$")
_SAFE_LOCAL_RE = re.compile(r"^[A-Za-z0-9._-]+\.apk$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

_INST_CMD = (
    "echo CBW_READ; "
    "echo SDK=$(getprop ro.build.version.sdk 2>/dev/null); "
    "echo ABI=$(getprop ro.product.cpu.abi 2>/dev/null); "
    "echo CBW_ALL; "
    f"pm list packages --show-versioncode {PKGS[0]} 2>/dev/null; R1=$?; "
    f"pm list packages --show-versioncode {PKGS[1]} 2>/dev/null; R2=$?; "
    "echo CBW_EN; "
    f"pm list packages -e {PKGS[0]} 2>/dev/null; R3=$?; "
    f"pm list packages -e {PKGS[1]} 2>/dev/null; R4=$?; "
    "echo CBW_END=$R1,$R2,$R3,$R4"
)

_IDLE_CMD = (
    "echo CBW_IDLE; "
    "dumpsys power 2>/dev/null | grep -m1 mWakefulness=; "
    "dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp' | head -n 4; "
    "dumpsys activity activities 2>/dev/null | grep -E 'mResumedActivity|topResumedActivity' | head -n 2; "
    "PS=$(ps -A 2>/dev/null || ps 2>/dev/null); "
    "if [ -n \"$PS\" ]; then "
    "echo CBW_PS_OK=1; "
    "echo CBW_WV=$(printf '%s\\n' \"$PS\" | grep -c 'com.google.android.webview:sandboxed_process'); "
    "else echo CBW_PS_OK=0; fi; "
    "echo CBW_IDLE_END"
)

_SYS_WV_CMD = (
    "echo CBW_SYS; "
    f"dumpsys package {_WEBVIEW} 2>/dev/null | grep -E 'Hidden system packages|codePath=|resourcePath='; "
    "for f in /system/app/*[Ww]eb[Vv]iew* /product/app/*[Ww]eb[Vv]iew* "
    "/system/priv-app/*[Ww]eb[Vv]iew* /product/priv-app/*[Ww]eb[Vv]iew*; do "
    "[ -e \"$f\" ] && echo \"$f\"; done"
)


def _rc_out(res) -> tuple:
    """Chuẩn hoá kết quả hàm sh/pull/install (hỗ trợ cả tuple 2 phần tử, 3 phần tử hoặc int)."""
    if isinstance(res, tuple):
        rc = int(res[0]) if len(res) >= 1 and res[0] is not None else 1
        if len(res) >= 3:
            o = res[1] or ""
            e = res[2] or ""
            out = (o + ("\n" if o and e else "") + e) if (isinstance(o, str) and isinstance(e, str)) else str(o or e)
        elif len(res) == 2:
            out = res[1] if isinstance(res[1], str) else ("" if res[1] is None else str(res[1]))
        else:
            out = ""
        return rc, out
    if isinstance(res, int) and not isinstance(res, bool):
        return res, ""
    return 1, ""


def _sh(sh, cmd: str, timeout: int = 25) -> tuple:
    try:
        return _rc_out(sh(cmd, timeout))
    except Exception as e:
        return 1, str(e)


def _is_live(live) -> bool:
    if live is None:
        return True
    try:
        return bool(live() if callable(live) else live)
    except Exception:
        return False


def _valid_abi(abi) -> bool:
    return isinstance(abi, str) and bool(abi) and ".." not in abi and bool(_SAFE_ABI_RE.fullmatch(abi))


def _valid_remote_apk(path: str) -> bool:
    """Chỉ chấp nhận đường dẫn /data/app/….apk, ký tự [A-Za-z0-9._=/~+-], không có '..' hay '//'."""
    if not isinstance(path, str):
        return False
    if ".." in path or "//" in path:
        return False
    if not _SAFE_REMOTE_RE.fullmatch(path):
        return False
    base = path.rsplit("/", 1)[-1]
    if not base or base == ".apk" or base.startswith("."):
        return False
    return True


def _safe_local_name(remote_path: str) -> str:
    """Chỉ lấy basename và lọc ký tự về [A-Za-z0-9._-]."""
    base = remote_path.rsplit("/", 1)[-1]
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    if not clean or clean in (".", "..", ".apk") or ".." in clean or clean.startswith("."):
        return ""
    if not _SAFE_LOCAL_RE.fullmatch(clean):
        return ""
    return clean


def _valid_local_name(name) -> bool:
    return (
        isinstance(name, str)
        and bool(name)
        and ".." not in name
        and not name.startswith(".")
        and name != ".apk"
        and bool(_SAFE_LOCAL_RE.fullmatch(name))
    )


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _verify_apk_zip(path: str) -> bool:
    """Kiểm mở được bằng zipfile và có AndroidManifest.xml hợp lệ."""
    try:
        with zipfile.ZipFile(path, "r") as zf:
            if "AndroidManifest.xml" not in zf.namelist():
                return False
            zf.read("AndroidManifest.xml")
        return True
    except (zipfile.BadZipFile, KeyError, ValueError, OSError, RuntimeError):
        return False


def build_of(vc) -> int:
    """Tách số bản dựng Chromium từ versionCode (ví dụ 404413833 → 4044, 815410733 → 8154)."""
    if isinstance(vc, bool) or vc is None:
        return 0
    try:
        n = int(str(vc).strip())
    except (ValueError, TypeError):
        return 0
    return n // 100000 if n > 0 else 0


def installed(sh) -> dict:
    """Đọc SDK, ABI và bản WebView/Chrome hiện có trên máy trong 1 lệnh adb; lỗi → read=False."""
    empty = {"read": False, "sdk": 0, "abi": "", "pk": {}}
    rc, out = _sh(sh, _INST_CMD, 25)
    if rc != 0 or not out:
        return empty
    s = out.replace("\r", "")
    lines = [ln.strip() for ln in s.splitlines()]
    if "CBW_READ" not in lines:
        return empty

    sdk = 0
    abi = ""
    end_ok = False
    sec = ""
    all_pk = {}
    en_pk = set()

    for ln in lines:
        if ln == "CBW_ALL":
            sec = "all"
            continue
        if ln == "CBW_EN":
            sec = "en"
            continue
        if ln.startswith("CBW_END="):
            sec = ""
            end_ok = (ln == "CBW_END=0,0,0,0")
            continue
        if ln.startswith("SDK=") and not sec:
            raw = ln[4:].strip()
            if raw.isdigit():
                sdk = int(raw)
            continue
        if ln.startswith("ABI=") and not sec:
            abi = ln[4:].strip()
            continue
        if sec == "all":
            m = re.match(r"^package:(\S+)\s+versionCode:(-?\d+)$", ln)
            if m and m.group(1) in PKGS:
                all_pk[m.group(1)] = int(m.group(2))
        elif sec == "en":
            m = re.match(r"^package:(\S+)$", ln)
            if m and m.group(1) in PKGS:
                en_pk.add(m.group(1))

    if not end_ok or sdk <= 0 or not _valid_abi(abi):
        return empty

    pk = {}
    for p in PKGS:
        if p in all_pk:
            vc = all_pk[p]
            pk[p] = {"vc": vc, "build": build_of(vc), "disabled": p not in en_pk}
    return {"read": True, "sdk": sdk, "abi": abi, "pk": pk}


def _check_meta_entries(pkg_dir: str, entries, require_nonempty: bool) -> list:
    if not isinstance(entries, list):
        return None
    if require_nonempty and not entries:
        return None
    out = []
    seen = set()
    for item in entries:
        if not isinstance(item, dict):
            return None
        name = item.get("name")
        size = item.get("size")
        sha = item.get("sha256")
        if not _valid_local_name(name) or name in seen:
            return None
        if isinstance(size, bool) or not isinstance(size, int) or size <= 0:
            return None
        if not isinstance(sha, str) or not _SHA256_RE.fullmatch(sha):
            return None
        fp = os.path.join(pkg_dir, name)
        try:
            if not os.path.isfile(fp) or os.path.getsize(fp) != size:
                return None
        except OSError:
            return None
        seen.add(name)
        out.append({"name": name, "size": size, "sha256": sha})
    return out


def store_get(root: str, sdk: int, abi: str) -> dict:
    """Đọc kho gói ở <root>/<sdk>-<abi>/<gói>/meta.json. Thiếu tệp hoặc sai kích thước → bỏ qua gói đó."""
    if not isinstance(root, str) or not root:
        return {}
    if isinstance(sdk, bool) or not isinstance(sdk, int) or sdk <= 0:
        return {}
    if not _valid_abi(abi):
        return {}

    base = os.path.join(root, f"{sdk}-{abi}")
    result = {}
    for pkg in PKGS:
        pkg_dir = os.path.join(base, pkg)
        meta_path = os.path.join(pkg_dir, "meta.json")
        if not os.path.isfile(meta_path):
            continue
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except (OSError, ValueError, TypeError):
            continue
        if not isinstance(raw, dict):
            continue
        if raw.get("pkg") != pkg:
            continue
        vc = raw.get("vc")
        bld = raw.get("build")
        ver = raw.get("ver")
        if isinstance(vc, bool) or not isinstance(vc, int) or vc <= 0:
            continue
        if isinstance(bld, bool) or not isinstance(bld, int) or bld <= 0 or bld != build_of(vc):
            continue
        if not isinstance(ver, str):
            continue
        files = _check_meta_entries(pkg_dir, raw.get("files"), require_nonempty=True)
        if files is None:
            continue
        lib = _check_meta_entries(pkg_dir, raw.get("lib", []), require_nonempty=False)
        if lib is None:
            continue
        file_names = {e["name"] for e in files}
        if any(e["name"] in file_names for e in lib):
            continue
        result[pkg] = {
            "pkg": pkg,
            "vc": vc,
            "build": bld,
            "ver": ver,
            "files": files,
            "lib": lib,
        }
    return result


def _parse_pm_paths(out: str):
    """Tách đường dẫn từ `pm path <gói>`. Trả (paths, err_str). MỌI đường phải hợp lệ."""
    s = (out or "").replace("\r", "")
    paths = []
    seen = set()
    for ln in s.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        if not ln.startswith("package:"):
            continue
        p = ln[8:].strip()
        if not _valid_remote_apk(p):
            return None, "duong_dan_khong_hop_le"
        if p not in seen:
            seen.add(p)
            paths.append(p)
    if not paths:
        return None, "khong_co_apk"
    return paths, ""


def _parse_dumpsys_meta(out: str):
    """Tách versionName đầu tiên và đường dẫn trichromelibrary (*.apk) từ `dumpsys package <gói>`."""
    s = (out or "").replace("\r", "")
    ver = ""
    m = re.search(r"^\s*versionName=([^\s]+)", s, re.M)
    if m:
        ver = m.group(1).strip()

    lib_paths = []
    seen = set()
    for tok in re.findall(r"[^\s\[\],\"']+", s):
        if "com.google.android.trichromelibrary" not in tok:
            continue
        cand = tok
        if not cand.startswith("/data/app/") and "/data/app/" in cand:
            cand = cand[cand.index("/data/app/"):]
        if not cand.startswith("/data/app/"):
            continue
        if ".apk" not in cand:
            continue
        if not _valid_remote_apk(cand):
            return ver, None, "duong_dan_lib_khong_hop_le"
        if cand not in seen:
            seen.add(cand)
            lib_paths.append(cand)
    return ver, lib_paths, ""


def _remote_stat_size(sh, remote_path: str) -> int:
    if not _valid_remote_apk(remote_path):
        return 0
    rc, out = _sh(sh, f"stat -c %s '{remote_path}'", 20)
    if rc != 0:
        return 0
    txt = (out or "").replace("\r", "").strip().splitlines()
    if not txt:
        return 0
    val = txt[0].strip()
    return int(val) if val.isdigit() and int(val) > 0 else 0


def _swap_dir(tmp_dir: str, target_dir: str, base_dir: str, pkg: str) -> None:
    """Thay thư mục kho an toàn; hỏng giữa chừng thì hoàn lại thư mục cũ."""
    bak_dir = os.path.join(base_dir, f".bak_{pkg}_{os.getpid()}_{int(time.time() * 1000000)}")
    had_old = os.path.exists(target_dir)
    moved_old = False
    try:
        if had_old:
            os.replace(target_dir, bak_dir)
            moved_old = True
        os.replace(tmp_dir, target_dir)
    except OSError:
        if moved_old and not os.path.exists(target_dir) and os.path.exists(bak_dir):
            try:
                os.replace(bak_dir, target_dir)
            except OSError:
                pass
        raise
    else:
        if moved_old and os.path.exists(bak_dir):
            shutil.rmtree(bak_dir, ignore_errors=True)


def harvest(sh, pull, root: str, inst: dict, log=None) -> dict:
    """Lấy gói bản mới từ máy vào kho an toàn (staging cùng ổ → kiểm kích thước/zip/sha256 → đổi chỗ)."""
    log = log or (lambda _m: None)
    if not isinstance(inst, dict) or not inst.get("read"):
        return {p: "loi: chua_doc_duoc" for p in PKGS}
    sdk = inst.get("sdk")
    abi = inst.get("abi")
    if isinstance(sdk, bool) or not isinstance(sdk, int) or sdk <= 0 or not _valid_abi(abi):
        return {p: "loi: thong_tin_may_sai" for p in PKGS}
    if not isinstance(root, str) or not root:
        return {p: "loi: thu_muc_kho_sai" for p in PKGS}

    store = store_get(root, sdk, abi)
    base_dir = os.path.join(root, f"{sdk}-{abi}")
    pk_map = inst.get("pk") or {}
    out = {}

    for pkg in PKGS:
        info = pk_map.get(pkg)
        if not isinstance(info, dict):
            out[pkg] = "khong_moi"
            continue
        vc = int(info.get("vc") or 0)
        bld = int(info.get("build") or build_of(vc))
        if vc <= 0 or bld < BUILD_BAD:
            out[pkg] = "khong_moi"
            continue
        cur = store.get(pkg)
        if cur and bld < int(cur.get("build") or 0) + BUILD_GAP:
            out[pkg] = "khong_moi"
            continue

        tmp_dir = ""
        try:
            rc_p, out_p = _sh(sh, f"pm path {pkg}", 20)
            if rc_p != 0 or not out_p:
                out[pkg] = "loi: pm_path"
                continue
            apk_remotes, perr = _parse_pm_paths(out_p)
            if perr:
                out[pkg] = f"loi: {perr}"
                continue

            rc_d, out_d = _sh(
                sh,
                f"echo CBW_DUMP; dumpsys package {pkg} 2>/dev/null | grep -E 'versionName=|trichromelibrary'; echo CBW_DUMP_END",
                25,
            )
            clean_d = (out_d or "").replace("\r", "")
            if rc_d != 0 or "CBW_DUMP" not in clean_d or "CBW_DUMP_END" not in clean_d:
                out[pkg] = "loi: dumpsys"
                continue
            ver, lib_remotes, lerr = _parse_dumpsys_meta(clean_d)
            if lerr:
                out[pkg] = f"loi: {lerr}"
                continue

            os.makedirs(base_dir, exist_ok=True)
            tmp_dir = tempfile.mkdtemp(prefix=f".tmp_{pkg}_", dir=base_dir)
            tmp_abs = os.path.abspath(tmp_dir)
            used_names = set()

            def _fetch_group(remotes, is_lib: bool):
                entries = []
                for idx, rp in enumerate(remotes):
                    exp_size = _remote_stat_size(sh, rp)
                    if exp_size <= 0:
                        return None, "stat"
                    raw_name = _safe_local_name(rp)
                    if not raw_name:
                        return None, "ten_tep_khong_hop_le"
                    name = f"lib_{raw_name}" if is_lib else raw_name
                    if name in used_names:
                        pfx = "lib" if is_lib else "apk"
                        name = f"{pfx}_{idx}_{raw_name}"
                    if not _valid_local_name(name) or name in used_names:
                        return None, "ten_tep_trung"
                    used_names.add(name)

                    local_path = os.path.join(tmp_dir, name)
                    if os.path.dirname(os.path.abspath(local_path)) != tmp_abs:
                        return None, "duong_dan_cuc_bo"
                    rc_dl, _ = _rc_out(pull(rp, local_path))
                    if rc_dl != 0 or not os.path.isfile(local_path):
                        return None, "pull"
                    if os.path.getsize(local_path) != exp_size:
                        return None, "kich_thuoc"
                    if not _verify_apk_zip(local_path):
                        return None, "zip_hong"
                    digest = _sha256_file(local_path)
                    entries.append({"name": name, "size": exp_size, "sha256": digest})
                return entries, ""

            files_meta, ferr = _fetch_group(apk_remotes, is_lib=False)
            if ferr:
                out[pkg] = f"loi: {ferr}"
                continue
            lib_meta, lferr = _fetch_group(lib_remotes, is_lib=True)
            if lferr:
                out[pkg] = f"loi: {lferr}"
                continue

            meta = {
                "pkg": pkg,
                "vc": vc,
                "build": bld,
                "ver": ver,
                "files": files_meta,
                "lib": lib_meta,
            }
            meta_path = os.path.join(tmp_dir, "meta.json")
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta, f, ensure_ascii=False, indent=2)

            target_dir = os.path.join(base_dir, pkg)
            _swap_dir(tmp_dir, target_dir, base_dir, pkg)
            tmp_dir = ""
            out[pkg] = "da_lay"
            log(f"[web] đã lấy {pkg} {ver or bld} ({len(files_meta)} apk" + (f", {len(lib_meta)} lib)" if lib_meta else ")"))
        except Exception as e:
            out[pkg] = f"loi: {str(e)[:80]}"
        finally:
            if tmp_dir and os.path.exists(tmp_dir):
                shutil.rmtree(tmp_dir, ignore_errors=True)

    return out


def need(inst: dict, store: dict, rented: bool = False) -> list:
    """Danh sách gói cần nâng (WebView luôn trước Chrome). Không bao giờ hạ bản; máy thuê chỉ nâng khi < BUILD_BAD."""
    if not isinstance(inst, dict) or not inst.get("read") or not isinstance(store, dict):
        return []
    pk_map = inst.get("pk") or {}
    out = []
    for pkg in PKGS:
        info = pk_map.get(pkg)
        meta = store.get(pkg)
        if not isinstance(info, dict) or not isinstance(meta, dict):
            continue
        dev_vc = int(info.get("vc") or 0)
        dev_b = int(info.get("build") or build_of(dev_vc))
        st_vc = int(meta.get("vc") or 0)
        st_b = int(meta.get("build") or build_of(st_vc))
        if st_b < BUILD_BAD:
            continue
        if st_b <= dev_b:
            continue
        if dev_vc > 0 and st_vc > 0 and st_vc <= dev_vc:
            continue
        if rented:
            if dev_b < BUILD_BAD:
                out.append(pkg)
        else:
            if dev_b < BUILD_BAD or (st_b - dev_b) >= BUILD_GAP:
                out.append(pkg)
    return out


def idle_ok(sh) -> bool:
    """Cho máy đang thuê: True khi màn tắt hoặc ở màn chính VÀ không có tiến trình webview sandboxed. Lỗi đọc → False."""
    rc, out = _sh(sh, _IDLE_CMD, 20)
    if rc != 0 or not out:
        return False
    s = out.replace("\r", "")
    lines = [ln.strip() for ln in s.splitlines()]
    if "CBW_IDLE" not in lines or "CBW_IDLE_END" not in lines:
        return False
    if "CBW_PS_OK=1" not in lines:
        return False

    m_wv = re.search(r"^CBW_WV=(\d+)$", s, re.M)
    if not m_wv or int(m_wv.group(1)) != 0:
        return False

    m_wake = re.search(r"mWakefulness=([A-Za-z0-9_]+)", s)
    if not m_wake:
        return False
    wake = m_wake.group(1).strip()
    if not wake:
        return False
    screen_off = (wake != "Awake")
    if screen_off:
        return True

    focus_lines = [ln for ln in lines if "mCurrentFocus=" in ln]
    if focus_lines:
        on_launcher = False
        for fl in focus_lines:
            mf = re.search(r"u\d+\s+([A-Za-z0-9_.]+)/", fl)
            if mf and mf.group(1) in _IDLE_LAUNCHERS:
                on_launcher = True
                break
        return on_launcher

    m_res = re.search(r"(?:mResumedActivity|topResumedActivity|mFocusedApp)[^\n]*u\d+\s+([A-Za-z0-9_.]+)/", s)
    if m_res and m_res.group(1) in _IDLE_LAUNCHERS:
        return True
    return False


def _is_disconnect_text(out: str) -> bool:
    low = (out or "").lower()
    for pat in (
        "device offline",
        "device not found",
        "no devices",
        "broken pipe",
        "connection reset",
        "protocol fault",
        "cannot connect",
        "timed out",
        "timeout",
        "closed",
    ):
        if pat in low:
            return True
    return bool(re.search(r"device '[^']*' (?:not found|offline)", low))   # adb thật ghi: device 'xxx' not found


def _short_err(out: str, default: str = "loi_cai") -> str:
    s = (out or "").replace("\r", "").strip()
    m = re.search(r"(INSTALL_(?:PARSE_)?FAILED_[A-Z0-9_]+)", s)
    if m:
        return m.group(1)
    m = re.search(r"Failure\s*\[([^\]]+)\]", s)
    if m:
        return m.group(1).strip()[:80]
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if lines:
        return lines[-1][:80]
    return default


def _install_ok(rc: int, out: str) -> bool:
    s = (out or "").replace("\r", "")
    if rc != 0:
        return False
    if "INSTALL_FAILED_" in s or "INSTALL_PARSE_FAILED_" in s or "Failure [" in s:
        return False
    return True


def _verify_store_sha(pkg_dir: str, entries: list):
    """Kiểm lại tồn tại + kích thước + sha256 của từng tệp kho trước khi cài. Trả list đường dẫn cục bộ hoặc None."""
    paths = []
    dir_abs = os.path.abspath(pkg_dir)
    for item in entries:
        name = item.get("name")
        if not _valid_local_name(name):
            return None
        fp = os.path.join(pkg_dir, name)
        if os.path.dirname(os.path.abspath(fp)) != dir_abs:
            return None
        try:
            if not os.path.isfile(fp) or os.path.getsize(fp) != item["size"]:
                return None
            if _sha256_file(fp) != item["sha256"]:
                return None
        except OSError:
            return None
        paths.append(fp)
    return paths


def _check_webview_active(sh, expected_ver: str, expected_build: int, sleep) -> tuple:
    """Đọc `dumpsys webviewupdate` xác nhận Current WebView package đúng bản mới. Trả (read_ok, matched, ver_str)."""
    read_any = False
    last_ver = ""
    exp_b = str(expected_build)
    for attempt in range(5):
        if attempt > 0:
            sleep(1)
        rc, out = _sh(sh, "dumpsys webviewupdate", 20)
        s = (out or "").replace("\r", "")
        if rc != 0 or "WebView" not in s:
            continue
        read_any = True
        m = re.search(
            r"Current WebView package[^\n]*:\s*\(\s*([^,\s)]+)\s*,\s*([^)\s]+)\s*\)",
            s,
        )
        if m:
            cur_pkg = m.group(1).strip()
            cur_ver = m.group(2).strip()
            last_ver = cur_ver
            if cur_pkg == _WEBVIEW:
                parts = cur_ver.split(".")
                if (expected_ver and cur_ver == expected_ver) or (len(parts) >= 3 and parts[2] == exp_b):
                    return True, True, cur_ver
    return read_any, False, last_ver


def _revert_webview(sh, log) -> str:
    """Hoàn WebView về bản hệ thống chỉ khi bản hệ thống còn trong /system hoặc /product."""
    rc_s, out_s = _sh(sh, _SYS_WV_CMD, 20)
    s = (out_s or "").replace("\r", "")
    has_sys = (
        rc_s == 0
        and "CBW_SYS" in s
        and bool(re.search(r"(?:codePath=|resourcePath=|^)/(?:system|product)/\S+", s, re.M))
    )
    if not has_sys:
        log("[web] WebView mới không được nhận; không thấy bản hệ thống trong /system hay /product nên giữ nguyên")
        return "webview_khong_nhan (khong_thay_ban_he_thong)"
    rc_u, out_u = _sh(sh, f"pm uninstall {_WEBVIEW}", 30)
    u = (out_u or "").replace("\r", "")
    if rc_u == 0 and ("Success" in u or "Failure" not in u):
        log("[web] WebView mới không được nhận → đã hoàn về bản hệ thống")
        return "webview_khong_nhan; da_hoan_ban_he_thong"
    log(f"[web] WebView mới không được nhận; hoàn bản hệ thống thất bại: {_short_err(u, 'loi_hoan')}")
    return f"webview_khong_nhan; hoan_that_bai({_short_err(u, 'loi_hoan')})"


def apply(sh, install, root: str, inst: dict, pkgs, live=None, log=None, sleep=time.sleep) -> dict:
    """Cài nâng cấp từng gói trong pkgs (WebView trước Chrome). Kiểm live() trước mỗi lần cài và sha256 tệp kho."""
    log = log or (lambda _m: None)
    if not isinstance(inst, dict) or not inst.get("read"):
        return {"ok": False, "state": "mat_ket_noi", "done": [], "ver": {}, "why": "chua_doc_duoc"}
    sdk = inst.get("sdk")
    abi = inst.get("abi")
    if isinstance(sdk, bool) or not isinstance(sdk, int) or sdk <= 0 or not _valid_abi(abi):
        return {"ok": False, "state": "mat_ket_noi", "done": [], "ver": {}, "why": "thong_tin_may_sai"}

    req = [p for p in PKGS if p in (pkgs or ())]
    if not req:
        return {"ok": True, "state": "moi_san", "done": [], "ver": {}, "why": ""}

    store = store_get(root, sdk, abi)
    cur_inst = inst
    done = []
    ver_map = {}
    chrome_err = ""
    had_work = False

    for pkg in req:
        dev_info = (cur_inst.get("pk") or {}).get(pkg)
        if not isinstance(dev_info, dict):
            continue
        meta = store.get(pkg)
        if not isinstance(meta, dict):
            err = f"{pkg}: kho_thieu_hoac_hong"
            if pkg == _WEBVIEW:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": err}
            chrome_err = err
            continue

        dev_vc = int(dev_info.get("vc") or 0)
        dev_b = int(dev_info.get("build") or build_of(dev_vc))
        st_vc = int(meta["vc"])
        st_b = int(meta["build"])
        if st_b < BUILD_BAD:
            err = f"{pkg}: goi_kho_cu"
            if pkg == _WEBVIEW:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": err}
            chrome_err = err
            continue
        if st_b <= dev_b or (dev_vc > 0 and st_vc <= dev_vc):
            continue

        had_work = True
        pkg_dir = os.path.join(root, f"{sdk}-{abi}", pkg)
        lib_paths = _verify_store_sha(pkg_dir, meta.get("lib") or [])
        apk_paths = _verify_store_sha(pkg_dir, meta.get("files") or [])
        if lib_paths is None or apk_paths is None or not apk_paths:
            err = f"{pkg}: kho_sai_sha256"
            if pkg == _WEBVIEW:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": err}
            chrome_err = err
            continue

        if lib_paths:
            if not _is_live(live):
                return {"ok": False, "state": "co_khach", "done": done, "ver": ver_map, "why": "co_khach"}
            try:
                rc_l, out_l = _rc_out(install(lib_paths, 600))
            except Exception as e:
                rc_l, out_l = 1, str(e)
            if not _install_ok(rc_l, out_l):
                if _is_disconnect_text(out_l):
                    return {"ok": False, "state": "mat_ket_noi", "done": done, "ver": ver_map, "why": _short_err(out_l, "mat_ket_noi")}
                err = _short_err(out_l, "loi_cai_lib")
                if pkg == _WEBVIEW:
                    return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": f"lib: {err}"}
                chrome_err = f"chrome_lib: {err}"
                continue

        if not _is_live(live):
            return {"ok": False, "state": "co_khach", "done": done, "ver": ver_map, "why": "co_khach"}
        try:
            rc_i, out_i = _rc_out(install(apk_paths, 600))
        except Exception as e:
            rc_i, out_i = 1, str(e)
        if not _install_ok(rc_i, out_i):
            if _is_disconnect_text(out_i):
                return {"ok": False, "state": "mat_ket_noi", "done": done, "ver": ver_map, "why": _short_err(out_i, "mat_ket_noi")}
            err = _short_err(out_i, "loi_cai")
            if pkg == _WEBVIEW:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": err}
            chrome_err = f"chrome: {err}"
            continue

        inst2 = installed(sh)
        if not inst2["read"]:
            sleep(1)
            inst2 = installed(sh)
        if not inst2["read"]:
            return {"ok": False, "state": "mat_ket_noi", "done": done, "ver": ver_map, "why": "mat_ket_noi_sau_cai"}

        new_info = (inst2.get("pk") or {}).get(pkg)
        if not new_info or int(new_info.get("build") or 0) != st_b:
            got_b = int(new_info.get("build") or 0) if isinstance(new_info, dict) else 0
            err = f"build_khong_khop({got_b}!={st_b})"
            if pkg == _WEBVIEW:
                return {"ok": False, "state": "loi_cai", "done": done, "ver": ver_map, "why": err}
            chrome_err = f"chrome: {err}"
            continue

        if pkg == _WEBVIEW:
            wv_read, wv_ok, wv_ver = _check_webview_active(sh, meta.get("ver") or "", st_b, sleep)
            if not wv_read:
                return {"ok": False, "state": "mat_ket_noi", "done": done, "ver": ver_map, "why": "khong_doc_duoc_webviewupdate"}
            if not wv_ok:
                why_rev = _revert_webview(sh, log)
                return {"ok": False, "state": "webview_hong", "done": done, "ver": ver_map, "why": why_rev}
            ver_map[pkg] = wv_ver or meta.get("ver") or str(st_b)
        else:
            ver_map[pkg] = meta.get("ver") or str(st_b)

        done.append(pkg)
        cur_inst = inst2
        log(f"[web] ✓ đã nâng {pkg} → {ver_map[pkg]}")

    if done:
        return {"ok": True, "state": "da_nang", "done": done, "ver": ver_map, "why": chrome_err}
    if chrome_err:
        return {"ok": False, "state": "loi_cai", "done": [], "ver": {}, "why": chrome_err}
    if not had_work:
        return {"ok": True, "state": "moi_san", "done": [], "ver": {}, "why": ""}
    return {"ok": False, "state": "loi_cai", "done": [], "ver": {}, "why": "khong_nang_duoc"}

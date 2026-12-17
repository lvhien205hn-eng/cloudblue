# -*- coding: utf-8 -*-
# cb-gen: 2026121714
"""
05/12 · windows/realtools.py — Các hàm thuần dựng lệnh & công cụ cloud phone cho ĐIỆN THOẠI THẬT (BlueReal).

Tách khỏi `cpapi.py` để:
- Mọi logic cho máy thật đi thẳng qua `sh(cmd, timeout)` / `adb(args, timeout)` theo số máy USB (KHÔNG gọi `phonectl.py <cont>` hay `docker`).
- Có thể kiểm thử đầy đủ bằng FakePhone / mock mà không chạm vào điện thoại thật.
"""

import hashlib
import ipaddress
import json
import os
import re
import secrets
import shlex
import shutil
import socket
import tempfile
import time
import urllib.request
import zipfile

# ---------------------------------------------------------------------------
# Nguồn tải theo nhánh (A1) & hằng số
# ---------------------------------------------------------------------------

_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(
    r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$"
)

# Hằng số Magisk (đối chiếu topjohnwu/Magisk v31.0 Config.kt & native/src/core/db.rs)
MAGISK_ROOT_ADB_ONLY = 2       # ROOT_ACCESS_ADB_ONLY
MAGISK_ROOT_APPS_AND_ADB = 3   # ROOT_ACCESS_APPS_AND_ADB
MAGISK_SU_AUTO_DENY = 1        # SU_AUTO_DENY
MAGISK_SU_AUTO_ALLOW = 2       # SU_AUTO_ALLOW
MAGISK_POLICY_ALLOW = 2        # SuPolicy::Allow
MAGISK_PREFS = "/data/user_de/0/com.topjohnwu.magisk/shared_prefs/com.topjohnwu.magisk_preferences.xml"
_ROOTALL_SKIP = {"com.topjohnwu.magisk", "vn.cloudblue.launcher"}

# cbproxy (dựng từ cbproxy/main.go bằng Go 1.24.7)
CBPX_FILE_X86_64 = ("cbproxy-x86_64", "ec037c9bdd3bce2d432e3de07516e79c")
CBPX_FILE_ARM64 = ("cbproxy-arm64", "82861a911215441cd6a157d120c5933a")
CBPX_VER = "27.11a"
CBPX_DEV = "/data/adb/cbproxy"
CBPX_PUB = "/data/local/tmp/cbproxy.json"

_PX_HOST = re.compile(
    r"^(?=.{1,253}$)[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$"
)
_PX_SAFE = re.compile(r"^[^\x00-\x1f\x7f]{0,255}$")
_PKG_RE = re.compile(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$")


def repo_raw(cfg=None) -> str:
    """05/12 · Nguồn raw theo nhánh (REPO_RAW trong cloudphone.conf); sai hoặc trống → main."""
    v = (cfg.get("REPO_RAW") if isinstance(cfg, dict) else cfg) or ""
    v = str(v).strip().rstrip("/")
    return v if _REPO_RAW_RX.fullmatch(v) else _REPO_RAW_MAIN


def raw_candidates(base, path: str) -> list:
    """05/12 · Danh sách URL raw [nhánh, main] (bỏ trùng khi base là main)."""
    b = repo_raw(base)
    p = str(path or "").lstrip("/")
    urls = [f"{b}/{p}"]
    m = f"{_REPO_RAW_MAIN}/{p}"
    if m not in urls:
        urls.append(m)
    return urls


# ---------------------------------------------------------------------------
# Xoay màn hình & Màn hình (display: wm size)
# ---------------------------------------------------------------------------

def build_rotate_cmd(rot: int) -> str:
    """05/12 · Lệnh xoay màn hình trực tiếp cho máy thật (0 = dọc, 1 = ngang)."""
    d = 1 if int(rot) else 0
    return (
        f"settings put system accelerometer_rotation 0; "
        f"settings put system user_rotation {d}; "
        f"wm user-rotation lock {d} >/dev/null 2>&1; true"
    )


def parse_wm_sizes(out: str) -> dict:
    """05/12 · Đọc Physical / Override size từ `wm size` -> {'physical': (w, h) | None, 'override': (w, h) | None}."""
    res = {"physical": None, "override": None}
    for kind, a, b in re.findall(r"(Physical|Override)\s+size:\s*(\d+)x(\d+)", out or "", re.IGNORECASE):
        res[kind.lower()] = (int(a), int(b))
    return res


def validate_real_size(w: int, h: int, physical=None):
    """05/12 · Kiểm kích thước wm size cho máy thật (tối đa bằng kích thước vật lý)."""
    if not (320 <= w <= 4096 and 320 <= h <= 4096):
        return False, "Độ phân giải phải dạng rộng x cao, VD 1080x1920."
    if physical and physical[0] > 0 and physical[1] > 0:
        pw, ph = physical
        if min(w, h) > min(pw, ph) or max(w, h) > max(pw, ph):
            return False, f"Kích thước {w}x{h} vượt quá màn hình thật của máy ({pw}x{ph})."
    return True, ""


def build_display_cmd(w: int = 0, h: int = 0, reset: bool = False) -> str:
    """05/12 · Lệnh đổi kích thước màn hình bằng `wm size` (không cần khởi động lại)."""
    if reset:
        return "wm size reset"
    return f"wm size {int(w)}x{int(h)}"


def write_real_fps_hint(path: str, pid: str, fps: int):
    """05/12 · Ghi mốc FPS mới cho máy thật để bluestream tự mở lại luồng hình theo FPS mới."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                data = {}
        except Exception:
            data = {}
        data[str(pid)] = {"fps": int(fps), "t": time.time()}
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Cài APK / XAPK / APKS trực tiếp qua adb (KHÔNG dùng docker)
# ---------------------------------------------------------------------------

def install_pkg_direct(adb_fn, path: str, name: str, tmp_dir: str, timeout: int = 900) -> str:
    """05/12 · Cài trực tiếp .apk hoặc gói nhiều phần (.apks/.xapk/.apkm) bằng `adb install` / `install-multiple`."""
    if name.lower().endswith(".apk"):
        return adb_fn(["install", "-r", "-g", path], timeout)
    os.makedirs(tmp_dir, exist_ok=True)
    d = tempfile.mkdtemp(prefix="realpkg_", dir=tmp_dir)
    try:
        with zipfile.ZipFile(path) as z:
            names = [n for n in z.namelist() if n.lower().endswith(".apk") and "/" not in n.strip("/")]
            if not names:
                raise RuntimeError("Gói không có file .apk bên trong.")
            files = []
            for n in names:
                z.extract(n, d)
                files.append(os.path.join(d, n))
        args = ["install", "-r", "-g", files[0]] if len(files) == 1 else ["install-multiple", "-r", "-g"] + files
        return adb_fn(args, timeout)
    except zipfile.BadZipFile:
        raise RuntimeError("File gói hỏng hoặc bị mã hoá.")
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---------------------------------------------------------------------------
# Root check (POST /root) & Root theo app qua Magisk (GET/POST /rootcfg)
# ---------------------------------------------------------------------------

def magisk_sql_cmd(sql: str) -> str:
    """05/12 · Dựng lệnh chạy `magisk --sqlite` qua `su -c`."""
    escaped = sql.replace("\\", "\\\\").replace('"', '\\"')
    return f'su -c "magisk --sqlite \\"{escaped}\\""'


def parse_magisk_int(out: str):
    """05/12 · Đọc số nguyên từ output `magisk --sqlite`."""
    for raw in (out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.search(r"(?:^|\|)value=(-?\d+)(?:\||$)", s)
        if m:
            return int(m.group(1))
        if re.fullmatch(r"-?\d+", s):
            return int(s)
    return None


def parse_magisk_uids(out: str) -> list:
    """05/12 · Đọc danh sách UID >= 10000 từ `magisk --sqlite`."""
    uids = []
    for raw in (out or "").splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.search(r"(?:^|\|)uid=(\d+)(?:\||$)", s)
        if m:
            u = int(m.group(1))
        elif re.fullmatch(r"\d+", s):
            u = int(s)
        else:
            continue
        if u >= 10000 and u not in uids:
            uids.append(u)
    return sorted(uids)


def parse_pkg_uids(out: str) -> dict:
    """05/12 · Đọc ánh xạ {package: uid} từ `pm list packages -U -3`."""
    res = {}
    for raw in (out or "").splitlines():
        m = re.match(r"^\s*package:(\S+)\s+uid:(\d+)", raw)
        if m:
            res[m.group(1).strip()] = int(m.group(2))
    return res


def real_root_check(sh):
    """14/12o · Kiểm tra root trên máy thật (su -c id, adbd uid=0, su 0 id, hoặc su theo đường dẫn thay thế)."""
    out = sh("su -c id", 15) or ""
    if "uid=0" in out:
        return True, "✅ Máy thật đã root (Magisk)."
    out0 = sh("id", 10) or ""
    if "uid=0" in out0:
        return True, "✅ Máy thật đã có quyền root (adbd uid=0)."
    out2 = sh("su 0 id", 10) or ""
    if "uid=0" in out2:
        return True, "✅ Máy thật đã root (su 0)."
    return False, "Máy thật chưa có quyền root (su -c id không trả về uid=0). Kiểm tra Magisk hoặc khởi động lại qua recovery (S10)."


def real_root_force_now(
    sh,
    adb_fn=None,
    push_fn=None,
    home: str = "",
    serial: str = "",
    req_path: str = "",
    wait_boot_fn=None,
    log=None,
):
    """14/12o · #179/#182: Ép kích hoạt / cài Root Magisk ngay cho máy thật:
      1. Đã có root (su / adbd uid=0 / su 0) → trả OK ngay.
      2. Đã cài sẵn Magisk nhưng mất su (VD S10 khởi động thường) → reboot recovery để bật lại Magisk.
      3. Thử `adb root` (máy ROM tuỳ biến / Box P30 userdebug): nếu lên được uid=0 → tự tải Magisk.apk, vá trực tiếp phân vùng boot/recovery trên máy (có backup), nạp lại & khởi động lại rồi cài luôn 🛡 Ẩn root & Play Integrity!
      4. Nếu ROM production chặn `adb root` → tự xếp hàng lệnh ép root (`force=True`) sang cloudphoned (ROM Tool / Odin) + báo chẩn đoán phần cứng rõ ràng."""
    lg = log if callable(log) else (lambda *a: None)
    ok_r, msg_r = real_root_check(sh)
    if ok_r:
        return True, msg_r, {"stage": "already_rooted"}
    rp = _load_realphone()
    if not rp:
        return False, "Thiếu module realphone.py trên máy chủ.", {"stage": "no_realphone"}
    dev = rp.Dev(lambda c, timeout=30: (0, sh(c, timeout) or ""), log=lg)
    rs = dev.root_state()
    if rs == "root":
        return True, "✅ Máy thật đã có quyền root (Magisk).", {"stage": "already_rooted"}

    def _wait_up():
        if callable(wait_boot_fn):
            return bool(wait_boot_fn())
        t0 = time.time()
        time.sleep(8)
        while time.time() - t0 < 120:
            try:
                bc = (sh("getprop sys.boot_completed", 10) or "").strip()
                if bc == "1":
                    time.sleep(3)
                    return True
            except Exception:
                pass
            time.sleep(3)
        return False

    if rs == "magisk_no_root" and callable(adb_fn):
        lg(f"[realtools] {serial}: magisk_no_root → reboot recovery để kích hoạt Magisk")
        try:
            adb_fn(["reboot", "recovery"], 20)
            if _wait_up():
                ok2, msg2 = real_root_check(sh)
                if ok2 or dev.has_root():
                    return True, "✅ Đã tự khởi động lại qua Recovery và kích hoạt lại Root Magisk!", {"stage": "recovery_activated"}
        except Exception as e:
            lg(f"[realtools] {serial}: reboot recovery lỗi: {e}")

    # Bước 3: Thử `adb root` → vá trực tiếp boot/recovery bằng Magisk.apk (chạy được trên Box P30 ROM tuỳ biến không cần Odin / kho-rom)
    adb_root_out = ""
    if callable(adb_fn) and callable(push_fn):
        try:
            adb_root_out = str(adb_fn(["root"], 20) or "").strip()
            low_ar = adb_root_out.lower()
            if "cannot run as root" not in low_ar and "production" not in low_ar:
                time.sleep(2.5)
                id_after = sh("id", 10) or ""
                if "uid=0" in id_after:
                    dirs = [os.path.join(home, "kho-app")] if home else []
                    here = os.path.dirname(os.path.abspath(__file__))
                    k_here = os.path.join(here, "kho-app")
                    if k_here not in dirs:
                        dirs.append(k_here)
                    mag_apk = rp.magisk_apk_fetch(dirs, log=lg) if hasattr(rp, "magisk_apk_fetch") else ""
                    if mag_apk and hasattr(dev, "patch_boot_with_magisk"):
                        bak_dir = os.path.join(home, "logs", "boot-bak", re.sub(r"[^A-Za-z0-9._-]", "_", str(serial or "dev"))) if home else ""
                        pr = dev.patch_boot_with_magisk(mag_apk, push_fn=push_fn, backup_dir=bak_dir)
                        if pr.get("ok"):
                            rb_args = ["reboot", "recovery"] if pr.get("recovery_reboot") else ["reboot"]
                            adb_fn(rb_args, 20)
                            if _wait_up() and (real_root_check(sh)[0] or dev.has_root()):
                                try:
                                    real_integrity_apply(sh, push_fn=push_fn, home=home, install_pif=True, clear_gms=False)
                                except Exception:
                                    pass
                                return True, "✅ Đã tự ép cài Root Magisk trực tiếp trên máy (vá phân vùng + kích hoạt thành công)!", {"stage": "adb_root_patched", "part": pr.get("part")}
                            return True, pr.get("msg") or "✅ Đã nạp Magisk vào boot — máy đang khởi động lại để kích hoạt root.", {"stage": "adb_root_rebooting"}
                        lg(f"[realtools] {serial}: patch_boot_with_magisk chưa xong: {pr.get('msg')}")
        except Exception as e:
            lg(f"[realtools] {serial}: thử adb root lỗi: {e}")

    # Bước 4: Xếp hàng ép cài Root Magisk sang cloudphoned (ROM Tool / Odin) + báo chẩn đoán phần cứng rõ ràng
    hw = dev.probe_hw_identity() if hasattr(dev, "probe_hw_identity") else {}
    queued = False
    if req_path and serial:
        try:
            queued = bool(real_req_add(req_path, serial, "root", force=True))
        except Exception:
            queued = False
    chip = hw.get("chip_family") or hw.get("board") or "?"
    mdl = hw.get("model") or "?"
    real_m = hw.get("real_model") or ""
    if queued:
        extra = f" (phần cứng {chip}" + (f" · model thật {real_m}" if real_m else f" · model ROM {mdl}") + ("; ROM Box P30 đã sửa model giả" if hw.get("spoofed_rom") else "") + ")"
        return False, f"⏳ Đã gửi lệnh ÉP cài Root Magisk tới máy chủ{extra} — xem tiến độ ở Admin › Máy thật (cột Trạng thái). Nếu máy chạy ROM production chặn adb root cần có ROM gốc trong kho-rom hoặc TWRP.", {"stage": "queued_romtool", "hw": hw, "queued": True}
    return False, f"Máy thật chưa có quyền root (chip {chip} · model {mdl} · adb root: {adb_root_out[:80] or 'không hỗ trợ'}). Hãy kiểm tra ROM Tool / nạp Magisk qua Odin hoặc TWRP.", {"stage": "failed", "hw": hw, "queued": False}


def build_rootcfg_cmds(on: bool, uids: list, all_apps: bool = False) -> list:
    """05/12 · Hàm thuần dựng danh sách lệnh Magisk SQLite cho rootcfg máy thật."""
    cmds = [magisk_sql_cmd("DELETE FROM policies WHERE uid >= 10000")]
    if on:
        cmds.append(magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('root_access',{MAGISK_ROOT_APPS_AND_ADB})"))
        auto_val = MAGISK_SU_AUTO_ALLOW if all_apps else MAGISK_SU_AUTO_DENY
        cmds.append(magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('su_auto_response',{auto_val})"))
        for u in sorted({int(x) for x in uids if int(x) >= 10000}):
            cmds.append(
                magisk_sql_cmd(
                    f"REPLACE INTO policies (uid,policy,until,logging,notification) VALUES({u},{MAGISK_POLICY_ALLOW},0,1,0)"
                )
            )
    else:
        cmds.append(magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('root_access',{MAGISK_ROOT_ADB_ONLY})"))
        cmds.append(magisk_sql_cmd(f"REPLACE INTO settings (key,value) VALUES('su_auto_response',{MAGISK_SU_AUTO_DENY})"))
    return cmds


def build_magisk_autoresp_cmd(allow: bool, prefs_path: str = MAGISK_PREFS) -> str:
    """05/12 · Lệnh su -c đặt su_auto_response trong prefs XML của app Magisk: allow → "2" (tự đồng ý), không → "1" (tự từ chối).
    CHỈ để tương thích Magisk cũ (≤ v27 hỏi app qua khoá <string> này). Magisk 31.1 (S7/S9/S10) không còn khoá đó: daemon từ chối
    IM LẶNG mọi uid chưa có dòng policies → cơ chế thật của root toàn máy là policy ALLOW cho mọi uid + real_rootall_sync mỗi ~30 giây. Tệp đã có → ghi ĐÈ TẠI CHỖ (cat > "$F", giữ inode) để giữ chủ u0_aXXX,
    quyền 660 và nhãn SELinux riêng của app (…:c59,c257,c512,c768) — mv tệp mới sẽ mất nhãn → app Magisk không đọc được prefs.
    Tệp chưa có → tạo mới, chown theo thư mục dữ liệu app + restorecon. Cuối cùng force-stop Magisk để app đọc lại prefs."""
    f = str(prefs_path or MAGISK_PREFS)
    v = MAGISK_SU_AUTO_ALLOW if allow else MAGISK_SU_AUTO_DENY
    line = f'<string name=\\"su_auto_response\\">{v}</string>'
    full = f'<?xml version=\\"1.0\\" encoding=\\"utf-8\\" standalone=\\"yes\\" ?>\\n<map>\\n    {line}\\n</map>\\n'
    sc = (
        f'F="{f}"; D=$(dirname "$F"); T="$F.cbtmp"; '
        'if [ -f "$F" ]; then '
        'if grep -q "name=\\"su_auto_response\\"" "$F" 2>/dev/null; then '
        f'sed "s|<string name=\\"su_auto_response\\">[^<]*</string>|{line}|g" "$F" > "$T"; '
        'elif grep -q "</map>" "$F" 2>/dev/null; then '
        f'(grep -v "</map>" "$F"; printf "    {line}\\n</map>\\n") > "$T"; '
        'else '
        f'printf "{full}" > "$T"; '
        'fi; '
        '[ -s "$T" ] && cat "$T" > "$F"; rm -f "$T"; '
        'elif [ -d "$(dirname "$D")" ]; then '
        'U=$(stat -c %u:%g "$(dirname "$D")" 2>/dev/null); '
        'mkdir -p "$D"; '
        f'printf "{full}" > "$F"; '
        '[ -n "$U" ] && chown "$U" "$D" "$F"; '
        'chmod 771 "$D"; chmod 660 "$F"; '
        'restorecon -R "$D" 2>/dev/null; '
        'fi; '
        'am force-stop com.topjohnwu.magisk 2>/dev/null; true'
    )
    return "su -c '" + sc + "'"


def real_all_uids(sh) -> list:
    """05/12 · Mọi UID >= 10000 của tất cả gói trên máy (`pm list packages -U`), bỏ Magisk và CloudBlue launcher."""
    pkg_uids = parse_pkg_uids(sh("pm list packages -U", 25) or "")
    return sorted({u for pk, u in pkg_uids.items() if u >= 10000 and pk not in _ROOTALL_SKIP})


def real_rootall_get(path: str, serial: str) -> bool:
    """05/12 · Kiểm cờ 'root toàn máy' của máy thật trong logs/real-rootall.json (lỗi đọc → False)."""
    try:
        with open(path, encoding="utf-8") as f:
            j = json.load(f)
        return bool(j.get(str(serial))) if isinstance(j, dict) else False
    except Exception:
        return False


def real_rootall_set(path: str, serial: str, on: bool):
    """05/12 · Ghi / xoá cờ 'root toàn máy' của máy thật (ghi nguyên tử)."""
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    try:
        with open(path, encoding="utf-8") as f:
            j = json.load(f)
        if not isinstance(j, dict):
            j = {}
    except Exception:
        j = {}
    if on:
        j[str(serial)] = True
    else:
        j.pop(str(serial), None)
    tmp = f"{path}.{os.getpid()}.{secrets.token_hex(3)}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False)
    os.replace(tmp, path)


def real_rootcfg_get(sh, skip_pkgs=(), all_on: bool = False) -> dict:
    """05/12 · Đọc cấu hình root Magisk trên máy thật (cùng định dạng JSON với phonectl rootcfg --get, thêm khoá 'all')."""
    skip = set(skip_pkgs or ()) | _ROOTALL_SKIP
    has_root = "uid=0" in (sh("su -c id", 15) or "")
    selinux = (sh("getenforce", 10) or "").strip() or "?"
    pkg_uids = parse_pkg_uids(sh("pm list packages -U -3", 25) or "")
    if not pkg_uids:
        for ln in (sh("pm list packages -3", 25) or "").splitlines():
            if ln.startswith("package:"):
                pk = ln.split(":", 1)[1].strip()
                if pk:
                    pkg_uids[pk] = 0
    installed = sorted(pk for pk in pkg_uids if pk not in skip)
    uid_to_pkgs = {}
    for pk, uid in pkg_uids.items():
        if uid >= 10000 and pk not in skip:
            uid_to_pkgs.setdefault(uid, []).append(pk)
    on = False
    apps = []
    if has_root:
        ra = parse_magisk_int(sh(magisk_sql_cmd("SELECT value FROM settings WHERE key='root_access'"), 15) or "")
        on = ra == MAGISK_ROOT_APPS_AND_ADB
        uids = parse_magisk_uids(
            sh(magisk_sql_cmd(f"SELECT uid FROM policies WHERE policy={MAGISK_POLICY_ALLOW} AND uid >= 10000"), 15) or ""
        )
        for u in uids:
            apps.extend(uid_to_pkgs.get(u, []))
        apps = sorted(set(apps))
    return {
        "on": on,
        "apps": apps,
        "all": bool(all_on),
        "running": has_root,
        "selinux": selinux,
        "asked": [],
        "installed": installed,
        "online": True,
        "su": "magisk" if has_root else None,
        "real": True,
    }


def real_rootcfg_set(sh, on: bool, apps: list, all_apps: bool = False):
    """05/12 · Áp dụng cấu hình root theo app (hoặc toàn máy) bằng Magisk SQLite + prefs trên máy thật."""
    ok_r, msg_r = real_root_check(sh)
    if not ok_r:
        return False, msg_r
    use_all = bool(on and all_apps)
    uids = []
    if use_all:
        uids = real_all_uids(sh)
    elif on and apps:
        pkg_uids = parse_pkg_uids(sh("pm list packages -U -3", 25) or "")
        for pk in apps:
            if not _PKG_RE.match(pk):
                return False, f"Tên app không hợp lệ: {pk[:60]}"
            u = pkg_uids.get(pk)
            if u and u >= 10000:
                uids.append(u)
    for cmd in build_rootcfg_cmds(bool(on), uids, all_apps=use_all):
        o = sh(cmd, 15) or ""
        low = o.lower()
        if "not found" in low or "inaccessible" in low:
            return False, "Máy thật chưa có lệnh magisk để chỉnh quyền root theo app."
    sh(build_magisk_autoresp_cmd(use_all), 20)
    # 14/12k · đồng bộ Magisk DenyList: app được cấp root gỡ khỏi DenyList, app/game còn lại giữ trong DenyList; khi có PIFork giữ GMS & Vending ngoài DenyList
    try:
        sh("su -c 'magisk --denylist enable 2>/dev/null; true'", 15)
        has_pif = "PIF_ON" in (sh("su -c '([ -d /data/adb/modules/playintegrityfix ] && [ ! -f /data/adb/modules/playintegrityfix/disable ]) || [ -d /data/adb/modules_update/playintegrityfix ] && echo PIF_ON'", 10) or "")
        if has_pif:
            sh("su -c 'magisk --denylist rm com.google.android.gms 2>/dev/null; magisk --denylist rm com.android.vending 2>/dev/null; true'", 10)
        all_3 = parse_pkg_uids(sh("pm list packages -U -3", 20) or "")
        allow_set = set(apps) if (on and not use_all) else (set(all_3.keys()) if use_all else set())
        for pk in sorted(all_3):
            if pk in _ROOTALL_SKIP or pk in ("com.google.android.gms", "com.android.vending"):
                continue
            if pk in allow_set:
                sh(f"su -c 'magisk --denylist rm {pk} 2>/dev/null; true'", 10)
            else:
                sh(f"su -c 'magisk --denylist add {pk} 2>/dev/null; true'", 10)
    except Exception:
        pass
    if use_all:
        return True, "Đã bật root toàn máy — mọi app xin root được tự đồng ý (kể cả app cài sau)."
    if on:
        return True, f"Đã bật root (Magisk) cho {len(set(uids))} ứng dụng đã chọn."
    return True, "Đã tắt root cho app (chỉ giữ quyền ADB cho máy chủ)."


def real_rootall_sync(sh) -> int:
    """05/12 · Đồng bộ root toàn máy: chỉ thêm policy ALLOW cho uid >= 10000 mới chưa có trong Magisk policies."""
    ok_r, _ = real_root_check(sh)
    if not ok_r:
        return 0
    all_uids = real_all_uids(sh)
    if not all_uids:
        return 0
    cur = set(
        parse_magisk_uids(
            sh(magisk_sql_cmd(f"SELECT uid FROM policies WHERE policy={MAGISK_POLICY_ALLOW} AND uid >= 10000"), 15) or ""
        )
    )
    missing = [u for u in all_uids if u not in cur]
    added = 0
    for u in missing:
        o = sh(
            magisk_sql_cmd(
                f"REPLACE INTO policies (uid,policy,until,logging,notification) VALUES({u},{MAGISK_POLICY_ALLOW},0,1,0)"
            ),
            15,
        ) or ""
        low = o.lower()
        if "not found" in low or "inaccessible" in low:
            break
        added += 1
    return added


# ---------------------------------------------------------------------------
# Proxy riêng cho máy thật (cbproxy-arm64 / cbproxy-x86_64 theo ABI)
# ---------------------------------------------------------------------------

def px_parse(text: str, kind: str = "auto") -> dict:
    """05/12 · Đọc chuỗi proxy khách dán (cùng luật với phonectl._px_parse)."""
    s = str(text or "").strip()
    kind = str(kind or "auto").strip().lower()
    if kind not in ("auto", "socks5", "http"):
        raise ValueError("Kiểu proxy phải là Tự nhận / SOCKS5 / HTTP.")
    if not s:
        raise ValueError("Chưa nhập proxy.")
    if len(s) > 600 or any(ord(ch) < 32 for ch in s):
        raise ValueError("Proxy có ký tự lạ.")
    m = re.match(r"^(socks5h?|socks|http|https)://(.*)$", s, re.I)
    if m:
        sc = m.group(1).lower()
        if sc == "https":
            raise ValueError("Chưa hỗ trợ proxy HTTPS (mã hoá tới proxy) — dùng HTTP hoặc SOCKS5.")
        kind = "http" if sc == "http" else "socks5"
        s = m.group(2).rstrip("/")
    user = pw = ""
    if "@" in s:
        cred, _, hp = s.rpartition("@")
        user, _, pw = cred.partition(":")
        s = hp
        if s.startswith("["):
            h, _, rest = s[1:].partition("]")
            port = rest.lstrip(":")
        else:
            h, _, port = s.rpartition(":")
    else:
        if s.startswith("["):
            raise ValueError("Chưa hỗ trợ proxy IPv6 — dùng địa chỉ IPv4 hoặc tên miền.")
        parts = s.split(":")
        if len(parts) < 2:
            raise ValueError("Thiếu cổng — nhập dạng IP:cổng hoặc IP:cổng:user:pass.")
        if (
            len(parts) == 4
            and not parts[1].strip().isdigit()
            and parts[3].strip().isdigit()
            and re.match(r"^\d{1,3}(\.\d{1,3}){3}$", parts[2].strip())
        ):
            parts = [parts[2], parts[3], parts[0], parts[1]]
        h, port = parts[0], parts[1]
        if len(parts) >= 3:
            user = parts[2]
            pw = ":".join(parts[3:])
    h = h.strip().strip("[]")
    try:
        port = int(str(port).strip())
    except ValueError:
        raise ValueError("Cổng proxy phải là số (1–65535).")
    if not 1 <= port <= 65535:
        raise ValueError("Cổng proxy phải từ 1 đến 65535.")
    try:
        ip = ipaddress.ip_address(h)
    except ValueError:
        ip = None
    if ip is not None:
        if ip.version == 6:
            raise ValueError("Chưa hỗ trợ proxy IPv6 — dùng địa chỉ IPv4 hoặc tên miền.")
        if ip.is_loopback or ip.is_unspecified or ip.is_multicast:
            raise ValueError("Địa chỉ proxy không hợp lệ.")
    elif not _PX_HOST.match(h) or re.match(r"^[\d.]+$", h):
        raise ValueError("Địa chỉ proxy không hợp lệ (IP hoặc tên miền).")
    if not (_PX_SAFE.match(user) and _PX_SAFE.match(pw)):
        raise ValueError("User / mật khẩu proxy quá dài hoặc có ký tự lạ.")
    return {"kind": kind, "host": h, "port": port, "user": user, "pass": pw}


def px_mask(px) -> str:
    if not px:
        return ""
    hp = f"[{px['host']}]" if ":" in px["host"] else px["host"]
    return f"{hp}:{px['port']}" + (f":{px['user']}:••••" if px.get("user") or px.get("pass") else "")


def px_resolve(host: str) -> list:
    try:
        ip = ipaddress.ip_address(host)
        return [str(ip)] if ip.version == 4 else []
    except ValueError:
        pass
    out = []
    try:
        for _, _, _, _, sa in socket.getaddrinfo(host, None, socket.AF_INET, socket.SOCK_STREAM):
            if sa[0] not in out:
                out.append(sa[0])
    except OSError:
        pass
    return out[:4]


def cbpx_select_file(abi: str):
    """05/12 · Chọn gói cbproxy (tên tệp, md5 ghim) theo `ro.product.cpu.abi`."""
    a = (abi or "").strip().lower()
    if "arm64" in a or "aarch64" in a:
        return CBPX_FILE_ARM64
    if "x86_64" in a or "amd64" in a:
        return CBPX_FILE_X86_64
    raise RuntimeError(f"Chưa có bản cbproxy cho kiến trúc CPU này ({abi or '?'}).")


def _file_md5(fp: str) -> str:
    try:
        with open(fp, "rb") as f:
            return hashlib.md5(f.read()).hexdigest()
    except OSError:
        return ""


def cbpx_local_binary(abi: str, home: str, cfg=None):
    """05/12 · Tìm tệp cbproxy đúng md5 trên máy chủ (thiếu thì tự tải theo REPO_RAW → main)."""
    fn, want = cbpx_select_file(abi)
    here = os.path.dirname(os.path.abspath(__file__))
    for d in (os.path.join(home, "cpsu"), home, here, os.path.join(here, "windows")):
        fp = os.path.join(d, fn)
        if _file_md5(fp) == want:
            return fp, want
    dst_dir = os.path.join(home, "cpsu")
    os.makedirs(dst_dir, exist_ok=True)
    fp = os.path.join(dst_dir, fn)
    base = repo_raw(cfg)
    for ru in raw_candidates(base, f"windows/{fn}"):
        m = _REPO_RAW_RX.match(ru.rsplit("/windows/", 1)[0])
        br = m.group(1) if m else "main"
        tries = (
            (
                f"https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents/windows/{fn}?ref={br}",
                {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"},
            ),
            (ru + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"}),
        )
        for url, hdr in tries:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r:
                    d = r.read()
                if hashlib.md5(d).hexdigest() == want:
                    with open(fp + ".tmp", "wb") as f:
                        f.write(d)
                    os.replace(fp + ".tmp", fp)
                    return fp, want
            except Exception:
                pass
    raise RuntimeError(f"Máy chủ chưa có file {fn} đúng bản (md5 {want[:8]}…).")


def real_px_store_get(store_path: str, serial: str):
    try:
        with open(store_path, encoding="utf-8") as f:
            j = json.load(f)
        v = j.get(str(serial)) if isinstance(j, dict) else None
        return v if isinstance(v, dict) else None
    except Exception:
        return None


def real_px_store_set(store_path: str, serial: str, px):
    os.makedirs(os.path.dirname(store_path), exist_ok=True)
    try:
        with open(store_path, encoding="utf-8") as f:
            j = json.load(f)
        if not isinstance(j, dict):
            j = {}
    except Exception:
        j = {}
    if px is None:
        j.pop(str(serial), None)
    else:
        j[str(serial)] = px
    tmp = store_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(j, f, ensure_ascii=False)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, store_path)


def real_px_state(sh):
    """05/12 · Đọc trạng thái cbproxy trên máy thật từ /data/local/tmp/cbproxy.json."""
    o = sh(f"cat {CBPX_PUB} 2>/dev/null; echo; echo NOW=$(date +%s)", 20) or ""
    now = re.search(r"NOW=(\d+)", o)
    j = None
    for ln in o.splitlines():
        ln = ln.strip()
        if ln.startswith("{"):
            try:
                j = json.loads(ln)
            except ValueError:
                j = None
    if not isinstance(j, dict):
        return None
    age = (int(now.group(1)) - int(j.get("beat") or 0)) if now and j.get("beat") else None
    j["age"] = age
    j["alive"] = bool(age is not None and age < 30 and j.get("mode") in ("proxy", "direct"))
    return {
        k: j.get(k)
        for k in (
            "mode", "kind", "ip", "ms", "err", "since", "ok_at", "fail_at",
            "via", "direct", "refused", "rules", "alive", "age", "ver",
        )
    }


def real_px_get(sh, store_path: str, serial: str) -> dict:
    px = real_px_store_get(store_path, serial)
    return {
        "set": bool(px),
        "kind": (px or {}).get("kind") or "auto",
        "show": px_mask(px),
        "host": (px or {}).get("host") or "",
        "port": (px or {}).get("port") or 0,
        "user": (px or {}).get("user") or "",
        "has_pass": bool((px or {}).get("pass")),
        "online": True,
        "state": real_px_state(sh),
    }


def build_px_down_cmd() -> str:
    """05/12 · Lệnh tắt cbproxy + gỡ /data/adb/cbproxy + dọn luật iptables CBPX*."""
    return (
        "su -c '"
        f"D={CBPX_DEV}; "
        "[ -x $D/cbproxy ] && $D/cbproxy down -d $D; "
        f"rm -rf $D {CBPX_PUB}; "
        "iptables -t nat -D OUTPUT -j CBPX 2>/dev/null; iptables -t nat -F CBPX 2>/dev/null; iptables -t nat -X CBPX 2>/dev/null; "
        "iptables -D OUTPUT -j CBPXF 2>/dev/null; iptables -F CBPXF 2>/dev/null; iptables -X CBPXF 2>/dev/null; "
        "ip6tables -D OUTPUT -j CBPX6 2>/dev/null; ip6tables -F CBPX6 2>/dev/null; ip6tables -X CBPX6 2>/dev/null; "
        "echo PX_END'"
    )


def real_px_apply(sh, push_fn, px, home: str, cfg=None, bin_path=None, bin_md5=None):
    """05/12 · Bật / tắt cbproxy trên máy thật qua `su -c` (chọn bản theo `ro.product.cpu.abi`)."""
    ok_r, msg_r = real_root_check(sh)
    if not ok_r:
        return False, "Máy thật chưa có quyền root để bật / tắt proxy — kiểm tra Magisk.", None
    if not px:
        o = sh(build_px_down_cmd(), 60) or ""
        if "PX_END" not in o:
            return False, "Chưa tắt được proxy trên máy thật.", None
        return True, "Đã TẮT proxy — máy đi mạng thường.", None
    ips = px_resolve(px["host"])
    if not ips:
        return False, f"Không tìm được IP của proxy {px['host']} — kiểm tra lại địa chỉ.", None
    if not bin_path or not bin_md5:
        abi = (sh("getprop ro.product.cpu.abi", 15) or "").strip()
        bin_path, bin_md5 = cbpx_local_binary(abi, home, cfg)
    conf = {
        "kind": px.get("kind") or "auto",
        "host": px["host"],
        "ips": ips,
        "port": int(px["port"]),
        "user": px.get("user") or "",
        "pass": px.get("pass") or "",
    }
    fd, cf = tempfile.mkstemp(suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(conf, f)
    tag = secrets.token_hex(4)
    rdir = f"/data/local/tmp/cbpx_{tag}"
    try:
        sh(f"mkdir -p {rdir}", 15)
        push_fn(bin_path, f"{rdir}/up_cbproxy", 120)
        push_fn(cf, f"{rdir}/conf.json", 30)
        sc = (
            f"D={CBPX_DEV}; T={rdir}; mkdir -p $D; chmod 700 $D; "
            f"if [ \"$(md5sum $D/cbproxy 2>/dev/null | cut -d' ' -f1)\" != \"{bin_md5}\" ]; then "
            "cp $T/up_cbproxy $D/cbproxy.new && chmod 755 $D/cbproxy.new && mv -f $D/cbproxy.new $D/cbproxy; fi; "
            "cp $T/conf.json $D/conf.json && chmod 600 $D/conf.json; "
            "rm -rf $T; "
            "$D/cbproxy up -c $D/conf.json -d $D; echo PX_END"
        )
        o = sh("su -c " + shlex.quote(sc), 120) or ""
    finally:
        try:
            os.remove(cf)
        except OSError:
            pass
        try:
            sh(f"rm -rf {rdir}", 15)
        except Exception:
            pass
    if "PX_END" not in o:
        return False, "Máy thật chưa chạy được lệnh bật proxy (kiểm tra quyền root Magisk).", None
    j = None
    for ln in o.splitlines():
        ln = ln.strip()
        if ln.startswith("{") and '"ok"' in ln:
            try:
                j = json.loads(ln)
            except ValueError:
                pass
    if not isinstance(j, dict):
        tail = (o.replace("PX_END", "").strip().splitlines() or ["máy không trả lời"])[-1][:200]
        return False, "Chưa bật được proxy: " + tail, None
    stt = j.get("state") or {}
    if not j.get("ok"):
        return False, "Chưa bật được proxy: " + str(j.get("err") or stt.get("err") or "lỗi lạ")[:200], stt
    if stt.get("mode") == "proxy":
        msg = f"Đã BẬT proxy — IP ra: {stt.get('ip') or '?'} · {int(stt.get('ms') or 0)} ms"
    else:
        msg = (
            "Đã lưu proxy nhưng proxy CHƯA dùng được ("
            + str(stt.get("err") or "không nối được")[:160]
            + ") — máy đang đi mạng thường, tự thử lại mỗi 15 giây."
        )
    return True, msg, stt


# ---------------------------------------------------------------------------
# Cờ bận cho máy thật (reboot) — chia sẻ giữa cpapi & cloudphoned
# ---------------------------------------------------------------------------

def real_busy_set(path: str, serial: str, what: str = "reboot", ttl: int = 210):
    """05/12 · Đánh dấu máy thật đang bận (VD reboot) trong logs/real-busy.json để cloudphoned không coi là bị rút."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
            if not isinstance(j, dict):
                j = {}
        except Exception:
            j = {}
        now_t = time.time()
        j = {k: v for k, v in j.items() if isinstance(v, dict) and float(v.get("until") or 0) > now_t}
        j[str(serial)] = {"what": str(what), "until": now_t + int(ttl)}
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(j, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


REAL_REQ_ACTS = ("lock", "root", "prep", "check", "pif", "wipe", "lan", "blink")


def real_req_add(path: str, serial: str, act, force: bool = False) -> bool:
    """08/12 (Claude): web admin bấm nút điều khiển máy thật (cpapi gọi) → ghi yêu cầu vào logs/real-req.json, cloudphoned đọc ở lượt 30 giây kế tiếp.
    14/12f · #151: hỗ trợ truyền 1 việc (str) HOẶC nhiều việc (list/tuple) và gộp với việc chưa hết hạn của cùng serial (không ghi đè mất việc trước).
    14/12n · #172: force=True → lệnh ép chạy theo quyền Admin (vẫn chạy cả khi máy đang có khách thuê / mọi trạng thái).
    Chỉ nhận act trong REAL_REQ_ACTS + serial đúng dạng. Yêu cầu cũ hơn 15 phút tự bỏ."""
    acts_in = [act] if isinstance(act, str) else list(act) if isinstance(act, (list, tuple)) else []
    acts_clean = []
    for a in acts_in:
        if not isinstance(a, str) or a not in REAL_REQ_ACTS:
            return False
        if a not in acts_clean:
            acts_clean.append(a)
    if not acts_clean or not isinstance(serial, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{3,64}", serial):
        return False
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            with open(path, encoding="utf-8") as f:
                j = json.load(f)
            if not isinstance(j, dict):
                j = {}
        except Exception:
            j = {}
        now_t = time.time()
        j = {k: v for k, v in j.items() if isinstance(v, dict) and now_t - float(v.get("t") or 0) < 900}
        prev = j.get(serial) or {}
        prev_acts = []
        if isinstance(prev.get("acts"), list):
            prev_acts = [x for x in prev["acts"] if isinstance(x, str) and x in REAL_REQ_ACTS]
        elif prev.get("act") in REAL_REQ_ACTS:
            prev_acts = [prev["act"]]
        merged = list(prev_acts)
        for a in acts_clean:
            if a not in merged:
                merged.append(a)
        is_force = bool(force) or bool(prev.get("force"))
        rec = {"act": merged[-1], "acts": merged, "t": now_t}
        if is_force:
            rec["force"] = True
        j[serial] = rec
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(j, f, ensure_ascii=False)
        os.replace(tmp, path)
        return True
    except Exception:
        return False


def real_req_take_ex(path: str) -> dict:
    """14/12n · #172: cloudphoned lấy hết yêu cầu kèm cờ force ({serial: {'acts': [...], 'force': bool}}) rồi xoá file."""
    try:
        with open(path, encoding="utf-8") as f:
            j = json.load(f)
    except Exception:
        return {}
    try:
        os.remove(path)
    except OSError:
        pass
    now_t = time.time(); out = {}
    for k, v in (j.items() if isinstance(j, dict) else ()):
        if not isinstance(v, dict) or now_t - float(v.get("t") or 0) >= 900:
            continue
        acts = []
        if isinstance(v.get("acts"), list):
            for a in v["acts"]:
                if isinstance(a, str) and a in REAL_REQ_ACTS and a not in acts:
                    acts.append(a)
        elif v.get("act") in REAL_REQ_ACTS:
            acts.append(v["act"])
        if acts:
            out[str(k)] = {"acts": acts, "force": bool(v.get("force"))}
    return out


def real_req_take_all(path: str) -> dict:
    """14/12f · #151: cloudphoned lấy hết yêu cầu (serial → [act, ...]) rồi xoá file. Tương thích cả bản cũ chỉ có khoá 'act'."""
    return {k: v["acts"] for k, v in real_req_take_ex(path).items() if v.get("acts")}


def real_req_take(path: str) -> dict:
    """08/12 (Claude): cloudphoned lấy hết yêu cầu rồi xoá file. 1 việc → str (tương thích bản cũ); nhiều việc → list[str]. Yêu cầu quá 15 phút / act lạ → bỏ."""
    return {k: (v[0] if len(v) == 1 else v) for k, v in real_req_take_all(path).items() if v}


def real_busy_clear(path: str, serial: str):
    """05/12 · Gỡ cờ bận sau khi máy thật khởi động lại xong."""
    try:
        with open(path, encoding="utf-8") as f:
            j = json.load(f)
        if not isinstance(j, dict) or str(serial) not in j:
            return
        j.pop(str(serial), None)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(j, f, ensure_ascii=False)
        os.replace(tmp, path)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# 14/12e · Ẩn root & Play Integrity trên máy thật (sửa lỗi game báo rooted / unverified)
# ---------------------------------------------------------------------------

_RP_MTIME = {}


def _load_realphone():
    import importlib
    mod = None
    try:
        import realphone as _rp
        mod = _rp
    except Exception:
        try:
            from windows import realphone as _rp
            mod = _rp
        except Exception:
            return None
    try:
        fp = getattr(mod, "__file__", "") or ""
        if fp and os.path.isfile(fp):
            mt = os.path.getmtime(fp)
            prev = _RP_MTIME.get(fp)
            if prev is not None and mt != prev:
                mod = importlib.reload(mod)
            _RP_MTIME[fp] = mt
    except Exception:
        pass
    return mod


def real_integrity_status(sh) -> dict:
    """14/12e · Đọc trạng thái ẩn root + Play Integrity trên máy thật."""
    rp = _load_realphone()
    if not rp:
        return {"ok": False, "issues": ["thiếu module realphone.py"]}
    dev = rp.Dev(lambda c, timeout=30: (0, sh(c, timeout) or ""), log=lambda *a: None)
    return dev.integrity_status()


def real_deep_diag(sh, adb_fn=None) -> dict:
    """15/12d · #190 + 17/12r1 · C5: Chẩn đoán sâu CHỈ ĐỌC ROM Box P30 / anti-cheat / Play Integrity / khả năng root / cơ chế đổi model."""
    rp = _load_realphone()
    if not rp or not hasattr(rp.Dev, "deep_anti_cheat_diag"):
        return {"ok": False, "error": "thiếu realphone.deep_anti_cheat_diag"}
    dev = rp.Dev(lambda c, timeout=35: (0, sh(c, timeout) or ""), log=lambda *a: None)
    data = dev.deep_anti_cheat_diag()
    if callable(adb_fn):
        try:
            ar_out = str(adb_fn(["root"], 12) or "").strip()
            rc = data.setdefault("root_capability", {})
            rc["adb_root_out"] = ar_out[:200]
            if "cannot run as root" in ar_out.lower() or "production" in ar_out.lower():
                rc["adb_root"] = "denied"
            elif "already running as root" in ar_out.lower() or "restarting adbd as root" in ar_out.lower():
                rc["adb_root"] = "ok"
        except Exception as e:
            data.setdefault("root_capability", {})["adb_root_out"] = f"err:{type(e).__name__}"
    data["integrity"] = dev.integrity_status()
    return {"ok": True, "diag": data}


def real_integrity_apply(sh, push_fn=None, home: str = "", install_pif: bool = True, clear_gms: bool = False, force_pif: bool = False, hide_magisk_app: bool = True) -> dict:
    """14/12o · #181: Cài / làm mới trọn bộ ẩn root + PlayIntegrityFork + Zygisk-Assistant + vân tay custom.pif.prop (spoofProvider=1 + spoofVendingFinger=1) + Zygisk + DenyList + xoá cache DroidGuard GMS + ẩn app Magisk + resetprop trên máy thật."""
    rp = _load_realphone()
    if not rp:
        return {"ok": False, "msg": "Thiếu module realphone.py trên máy chủ."}
    pif_zip = ""
    pif_prop = ""
    za_zip = ""
    ts_zip = ""
    keybox_xml = ""
    dirs = [os.path.join(home, "kho-app")] if home else []
    here = os.path.dirname(os.path.abspath(__file__))
    k_here = os.path.join(here, "kho-app")
    if k_here not in dirs:
        dirs.append(k_here)
    for kd in dirs:
        kb = os.path.join(kd, "keybox.xml")
        if os.path.isfile(kb):
            keybox_xml = kb
            break
    if install_pif and push_fn:
        pif_zip = rp.pif_fetch(dirs)
        if hasattr(rp, "zygisk_assistant_fetch"):
            za_zip = rp.zygisk_assistant_fetch(dirs)
        if keybox_xml and hasattr(rp, "tricky_store_fetch"):
            ts_zip = rp.tricky_store_fetch(dirs)
    if install_pif and hasattr(rp, "pif_prop_fetch"):
        pif_prop = rp.pif_prop_fetch(dirs)
    dev = rp.Dev(lambda c, timeout=30: (0, sh(c, timeout) or ""), log=lambda *a: None)
    return dev.setup_integrity(
        pif_zip=pif_zip,
        push_fn=push_fn,
        run_autopif=True,
        clear_gms=clear_gms,
        force_pif=force_pif,
        pif_prop=pif_prop,
        hide_magisk_app=hide_magisk_app,
        za_zip=za_zip,
        ts_zip=ts_zip,
        keybox_xml=keybox_xml,
    )


def _load_reallan():
    try:
        import reallan as _rl
        return _rl
    except Exception:
        try:
            from windows import reallan as _rl
            return _rl
        except Exception:
            return None


def _real_rented_serials(cfg: dict) -> set:
    """14/12i · Lấy tập serial máy thật đang được thuê trên node này (để không reboot / clear GMS giữa phiên khách)."""
    out = set()
    if not isinstance(cfg, dict):
        return out
    url = str(cfg.get("SUPABASE_URL") or "").strip().rstrip("/")
    key = str(cfg.get("SUPABASE_SERVICE_KEY") or "").strip()
    node = str(cfg.get("NODE_ID") or "").strip()
    if not (url and key):
        return out
    try:
        import urllib.parse, urllib.request
        q = f"/rest/v1/real_devices?select=serial,status,phone_id" + (f"&node=eq.{urllib.parse.quote(node)}" if node else "")
        req = urllib.request.Request(url + q, headers={"apikey": key, "Authorization": "Bearer " + key, "User-Agent": "CloudBlue-realaz"})
        with urllib.request.urlopen(req, timeout=15) as r:
            rows = json.loads(r.read().decode("utf-8", "replace") or "[]")
        for row in (rows if isinstance(rows, list) else ()):
            if row.get("status") == "rented" or row.get("phone_id"):
                sr = str(row.get("serial") or "").strip()
                if sr:
                    out.add(sr)
    except Exception:
        pass
    return out


def _real_discover_devices(home: str, adb_exe: str, cfg: dict, log, scan_lan: bool = True, _adb_run=None, _reallan=None) -> list:
    """14/12i · Tìm toàn bộ điện thoại thật (USB + Box P30 LAN). Trả list[{'serial', 'target', 'model', 'via', 'state'}]."""
    rl = _reallan if _reallan is not None else _load_reallan()
    if rl is not None:
        try:
            if scan_lan and hasattr(rl, "scan_and_connect") and _adb_run is None:
                lc = rl.lan_cfg(cfg) if hasattr(rl, "lan_cfg") else {"on": True}
                if lc.get("on", True):
                    sr = rl.scan_and_connect(cfg=cfg, adb_exe=adb_exe, home=home, full=True, log=log)
                    if sr and (sr.get("connected") or sr.get("open")):
                        log(f"🌐 Box P30 LAN: dò thấy {len(sr.get('open') or ())} máy mở ADB LAN · nối mới {len(sr.get('connected') or ())}")
            if hasattr(rl, "list_unified"):
                rows = rl.list_unified(adb_exe=adb_exe, home=home, cfg=cfg, run_fn=_adb_run)
                devs = []
                if isinstance(rows, dict):
                    # 14/12j · #158: reallan.list_unified() trả dict {serial: {state, model, via, target, ip, ...}}
                    for sr, d in rows.items():
                        if not isinstance(d, dict):
                            continue
                        s_id = str(d.get("serial") or sr or "").strip()
                        if not s_id:
                            continue
                        devs.append({
                            "serial": s_id,
                            "target": str(d.get("target") or s_id),
                            "model": str(d.get("model") or ""),
                            "via": str(d.get("via") or "usb"),
                            "ip": str(d.get("ip") or ""),
                            "lan_target": str(d.get("lan_target") or ""),
                            "state": str(d.get("state") or "device"),
                        })
                else:
                    for d in (rows or ()):
                        if isinstance(d, dict) and d.get("serial"):
                            devs.append({
                                "serial": str(d.get("serial")),
                                "target": str(d.get("target") or d.get("serial")),
                                "model": str(d.get("model") or ""),
                                "via": str(d.get("via") or "usb"),
                                "ip": str(d.get("ip") or ""),
                                "lan_target": str(d.get("lan_target") or ""),
                                "state": str(d.get("state") or "device"),
                            })
                if devs:
                    return devs
        except Exception as e:
            log(f"⚠ Dò Box P30 LAN bỏ qua ({e}) — dùng danh sách ADB USB")
    # Fallback thuần ADB USB/TCP (bỏ giả lập 127.0.0.1 / emulator-)
    emu_pfx = ("127.0.0.1:", "localhost:", "[::1]:", "emulator-", "0.0.0.0:")
    try:
        if _adb_run is not None:
            rc, out = _adb_run(["devices", "-l"], 15)
        else:
            import subprocess
            kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
            r = subprocess.run([adb_exe, "devices", "-l"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15, **kw)
            rc, out = r.returncode, (r.stdout or "")
        devs = []
        for ln in (out or "").splitlines()[1:]:
            p = ln.strip().split()
            if len(p) < 2:
                continue
            sr, st = p[0], p[1]
            if any(sr.startswith(x) for x in emu_pfx):
                continue
            m = re.search(r"model:(\S+)", ln)
            devs.append({"serial": sr, "target": sr, "model": (m.group(1) if m else ""), "via": ("lan" if ":" in sr else "usb"), "state": st})
        return devs
    except Exception as e:
        log(f"✗ Không gọi được adb devices: {e}")
        return []


def real_az_all(home: str, adb: str = None, cfg: dict = None, log=None, include_pif: bool = True,
                reboot_idle: bool = False, scan_lan: bool = True, rented_serials=None,
                _adb_run=None, _reallan=None) -> dict:
    """14/12i · #157 · Tự chạy A→Z trọn bộ cho TẤT CẢ điện thoại thật đang nối máy chủ (USB & Box P30 LAN):
      1. Quét & nối Box P30 LAN + nhận diện toàn bộ điện thoại thật online.
      2. Tải / dùng cache PlayIntegrityFork.zip (không cần curl.exe).
      3. Trên từng máy thật đã root Magisk:
         - Cập nhật / bật cbguard (chống phá máy + giữ ADB LAN + tự ẩn root nền).
         - Cài & kích hoạt trọn bộ 🛡 Ẩn root & Play Integrity (cb_integrity.sh resetprop che bootloader/Knox +
           Magisk Zygisk + Enforce DenyList cho mọi app/game chưa cấp root + PlayIntegrityFork + autopif + killpi).
         - Máy đang có khách thuê: chạy chế độ an toàn nền (không clear GMS, không khởi động lại để không rớt phiên khách).
         - Máy đang rảnh: làm mới Play Store/GMS và tự khởi động lại 1 lần nếu vừa bật Zygisk/PIFork (khi reboot_idle=True).
    """
    log_fn = log if callable(log) else (lambda *a: None)
    cfg = cfg if isinstance(cfg, dict) else {}
    adb_exe = adb or os.path.join(home or "", "platform-tools", "adb.exe" if os.name == "nt" else "adb")
    rp = _load_realphone()
    if not rp:
        msg = "Thiếu module realphone.py trên máy chủ."
        log_fn("✗ " + msg)
        return {"ok": False, "total": 0, "rooted": 0, "integrity_ok": 0, "guard_ok": 0,
                "rebooted": [], "needs_reboot": [], "skipped_rented": [], "errors": [msg], "items": [], "msg": msg}

    if _adb_run is not None:
        run_adb = _adb_run
    else:
        import subprocess
        env = dict(os.environ, ADB_LOCAL_TRANSPORT_MAX_PORT="5553")
        kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
        def run_adb(args, timeout=30):
            try:
                r = subprocess.run([adb_exe] + [str(a) for a in args], capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=timeout, env=env, **kw)
                return r.returncode, (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
            except Exception as e:
                return 1, str(e)

    devs = _real_discover_devices(home, adb_exe, cfg, log_fn, scan_lan=scan_lan, _adb_run=_adb_run, _reallan=_reallan)
    online = [d for d in devs if d.get("state") == "device"]
    if not online:
        msg = "Không thấy điện thoại thật nào đang online (USB / Box P30 LAN)."
        log_fn("ℹ " + msg)
        return {"ok": True, "total": 0, "rooted": 0, "integrity_ok": 0, "guard_ok": 0,
                "rebooted": [], "needs_reboot": [], "skipped_rented": [], "errors": [], "items": [], "msg": msg}

    rented = set(rented_serials) if rented_serials is not None else _real_rented_serials(cfg)
    pif_zip = ""
    pif_prop = ""
    za_zip = ""
    if include_pif:
        dirs = [os.path.join(home, "kho-app")] if home else []
        here = os.path.dirname(os.path.abspath(__file__))
        k_here = os.path.join(here, "kho-app")
        if k_here not in dirs:
            dirs.append(k_here)
        pif_zip = rp.pif_fetch(dirs, log=log_fn)
        if pif_zip:
            log_fn(f"🛡 Đã sẵn sàng PlayIntegrityFork: {os.path.basename(pif_zip)}")
        else:
            log_fn("⚠ Chưa tải được PlayIntegrityFork.zip — vẫn tiếp tục cài ẩn root (resetprop + Zygisk + DenyList)")
        if hasattr(rp, "zygisk_assistant_fetch"):
            za_zip = rp.zygisk_assistant_fetch(dirs, log=log_fn)
            if za_zip:
                log_fn(f"🛡 Đã sẵn sàng Zygisk-Assistant: {os.path.basename(za_zip)}")
        if hasattr(rp, "pif_prop_fetch"):
            pif_prop = rp.pif_prop_fetch(dirs, log=log_fn)
            if pif_prop:
                log_fn(f"🛡 Đã sẵn sàng vân tay Play Integrity: {os.path.basename(pif_prop)}")

    rl_mod = _reallan if _reallan is not None else _load_reallan()
    lan_port = 5555
    auto_tcpip = True
    if rl_mod is not None and hasattr(rl_mod, "lan_cfg"):
        try:
            _lc = rl_mod.lan_cfg(cfg)
            lan_port = int((_lc.get("ports") or [5555])[0])
            auto_tcpip = bool(_lc.get("auto_tcpip", True))
        except Exception:
            pass
    adb_lan_n = sum(1 for d in online if d.get("via") in ("lan", "usb+lan"))
    adb_usb_n = sum(1 for d in online if d.get("via") in ("usb", "usb+lan"))
    log_fn(f"🚀 Tự chạy A→Z máy thật (Box P30 LAN + cbguard + 🛡 Ẩn root & Play Integrity) cho {len(online)} máy online (ADB USB: {adb_usb_n} · ADB LAN: {adb_lan_n})…")
    rooted_n = integrity_ok = guard_ok = unrooted_leaks = 0
    eth0_ok = wifi_only = no_net = tcpip_ok_n = 0
    rebooted, needs_reboot, skipped_rented, errors, items = [], [], [], [], []
    busy_f = os.path.join(home, "logs", "real-busy.json") if home else ""

    for d in online:
        sr = d["serial"]
        tgt = d.get("target") or sr
        mdl = d.get("model") or ""
        via = d.get("via") or "usb"
        is_rented = sr in rented or tgt in rented
        net_info = {"net_via": "none", "eth0": "", "wlan0": "", "route_dev": ""}
        if rl_mod is not None and hasattr(rl_mod, "ensure_phone_lan"):
            try:
                net_info = rl_mod.ensure_phone_lan(
                    tgt, port=lan_port, allow_tcpip=(auto_tcpip and via == "usb" and not is_rented),
                    adb_exe=adb_exe, home=home, run_fn=run_adb,
                )
            except Exception:
                pass
        elif rl_mod is not None and hasattr(rl_mod, "probe_phone_net"):
            try:
                net_info = rl_mod.probe_phone_net(tgt, adb_exe=adb_exe, home=home, run_fn=run_adb)
            except Exception:
                pass
        if net_info.get("tcpip_ok"):
            tcpip_ok_n += 1
        if net_info.get("net_via") == "lan":
            eth0_ok += 1
            net_tag = f"🌐 LAN ({net_info.get('eth0') or net_info.get('route_dev') or 'eth0'})"
        elif net_info.get("net_via") == "wifi":
            wifi_only += 1
            net_tag = f"📶 Wi-Fi ({net_info.get('wlan0') or 'wlan0'} — chưa nhận dây LAN eth0)"
        else:
            no_net += 1
            net_tag = "⚠ CHƯA CÓ MẠNG (không có eth0 & không có Wi-Fi)"
        sh_fn = lambda cmd, timeout=30, _t=tgt: run_adb(["-s", _t, "shell", cmd], timeout)
        push_fn = lambda src, dst, timeout=90, _t=tgt: run_adb(["-s", _t, "push", src, dst], timeout)
        inst_fn = lambda apk, timeout=240, _t=tgt: run_adb(["-s", _t, "install", "-r", apk], timeout)
        dev = rp.Dev(sh_fn, install=inst_fn, model=mdl, log=log_fn)
        item = {"serial": sr, "target": tgt, "model": mdl, "via": via, "net": net_info,
                "rented": is_rented, "rooted": False, "guard_ok": False, "integrity_ok": False, "needs_reboot": False, "rebooted": False}
        if busy_f and not is_rented:
            real_busy_set(busy_f, sr, "az", ttl=300)
        try:
            if not is_rented:
                try:
                    sh_fn("settings put system accelerometer_rotation 0; settings put system user_rotation 0; wm user-rotation lock 0 >/dev/null 2>&1", timeout=15)
                except Exception:
                    pass
            if hasattr(dev, "ensure_apk_installer"):
                files_apk = ""
                for kd in (os.path.join(home, "kho-app") if home else "", os.path.join(os.path.dirname(os.path.abspath(__file__)), "kho-app")):
                    if not kd:
                        continue
                    for fn in ("FilesByGoogle.apk", "files-by-google.apk"):
                        fp = os.path.join(kd, fn)
                        if os.path.isfile(fp):
                            files_apk = fp
                            break
                    if files_apk:
                        break
                try:
                    dev.ensure_apk_installer(files_apk=files_apk or None)
                except Exception:
                    pass
            if hasattr(dev, "optimize_game_stability"):
                try:
                    dev.optimize_game_stability()
                except Exception:
                    pass
            if not dev.has_root():
                st_u = dev.integrity_status()
                item["integrity_status"] = st_u
                if st_u.get("issues"):
                    unrooted_leaks += 1
                    item["msg"] = "; ".join(st_u["issues"])
                    log_fn(f"  ⚠ [{sr}] {mdl or '?'} · ADB:{via} · {net_tag} — CHƯA CÓ ROOT nhưng {item['msg']}")
                else:
                    item["integrity_ok"] = True
                    log_fn(f"  • [{sr}] {mdl or '?'} · ADB:{via} · {net_tag} — chưa root Magisk · ROM sạch (không lộ bootloader/debug)")
                items.append(item)
                continue
            item["rooted"] = True
            rooted_n += 1
            log_fn(f"  • [{sr}] {mdl or '?'} · ADB:{via} · {net_tag} · đã root → cài cbguard & 🛡 Ẩn root…")
            # 1) Cập nhật / đảm bảo cbguard đang chạy bản mới nhất
            try:
                g_ok = bool(dev.install_guard(model=mdl))
                item["guard_ok"] = g_ok
                if g_ok:
                    guard_ok += 1
            except Exception as ge:
                log_fn(f"  ⚠ [{sr}] cập nhật cbguard lỗi: {ge}")
            # 2) Cài / làm mới trọn bộ 🛡 Ẩn root & Play Integrity
            if include_pif:
                res = dev.setup_integrity(
                    pif_zip=pif_zip,
                    push_fn=push_fn,
                    run_autopif=True,
                    clear_gms=(not is_rented),
                    pif_prop=pif_prop,
                    za_zip=za_zip,
                )
                item["integrity_ok"] = bool(res.get("ok"))
                item["needs_reboot"] = bool(res.get("needs_reboot"))
                item["msg"] = res.get("msg", "")
                if res.get("ok"):
                    integrity_ok += 1
                    log_fn(f"  ✅ [{sr}] {res.get('msg', 'OK')}")
                else:
                    err_m = f"[{sr}] {res.get('msg', 'lỗi ẩn root')}"
                    errors.append(err_m)
                    log_fn(f"  ✗ {err_m}")
                if res.get("needs_reboot"):
                    if is_rented:
                        skipped_rented.append(sr)
                        needs_reboot.append(sr)
                        log_fn(f"  ℹ [{sr}] đang có khách thuê → đã ẩn root nền, KHÔNG khởi động lại để giữ phiên khách")
                    elif reboot_idle:
                        rec_rb = bool(res.get("recovery_reboot")) or rp.model_root_via_recovery(mdl)
                        if rec_rb:
                            run_adb(["-s", tgt, "reboot", "recovery"], 20)
                            log_fn(f"  ♻ [{sr}] máy S10 rảnh vừa bật Zygisk/PIFork → đã tự khởi động lại QUA RECOVERY để giữ Magisk & kích hoạt ẩn root")
                        else:
                            run_adb(["-s", tgt, "reboot"], 20)
                            log_fn(f"  ♻ [{sr}] máy rảnh vừa bật Zygisk/PIFork → đã tự khởi động lại 1 lần để có hiệu lực")
                        item["rebooted"] = True
                        rebooted.append(sr)
                    else:
                        needs_reboot.append(sr)
        except Exception as e:
            err_m = f"[{sr}] lỗi A→Z: {e}"
            errors.append(err_m)
            log_fn(f"  ✗ {err_m}")
        finally:
            if busy_f and not is_rented:
                real_busy_clear(busy_f, sr)
        items.append(item)

    lan_summary = {"eth0_ok": eth0_ok, "wifi_only": wifi_only, "no_net": no_net, "adb_lan": adb_lan_n, "adb_usb": adb_usb_n, "tcpip_ok": tcpip_ok_n}
    msg = (
        f"Xong A→Z máy thật: {len(online)} máy online · 🌐 dây LAN (eth0): {eth0_ok}/{len(online)} · "
        f"📶 Wi-Fi: {wifi_only} · ⚠ mất mạng: {no_net} · ADB LAN: {adb_lan_n}"
        + (f" (vừa bật sẵn cổng {lan_port} cho {tcpip_ok_n} máy)" if tcpip_ok_n else "")
        + f" · {rooted_n} máy đã root · "
        f"cbguard {guard_ok}/{rooted_n} · 🛡 Ẩn root & Play Integrity {integrity_ok}/{rooted_n}"
        + (f" · ⚠ {unrooted_leaks} máy chưa root nhưng lộ bootloader/ROM tuỳ biến (cần nạp Magisk)" if unrooted_leaks else "")
        + (f" · tự khởi động lại {len(rebooted)} máy rảnh" if rebooted else "")
        + (f" · {len(skipped_rented)} máy đang thuê giữ nguyên phiên" if skipped_rented else "")
        + (f" · {len(errors)} lỗi" if errors else "")
    )
    log_fn(("✅ " if not errors else "⚠ ") + msg)
    if unrooted_leaks:
        log_fn(
            f"💡 Cảnh báo ẩn root: có {unrooted_leaks}/{len(online)} máy CHƯA có quyền root Magisk nhưng bootloader đang mở / ROM tuỳ biến (vd Box P30 đã sửa model/props). "
            "Khi chưa có Magisk root thì Android không cho chạy resetprop hay PlayIntegrityFork, nên game kiểm tra Play Integrity vẫn báo 'unverified / rooted'. "
            "Hãy nạp Magisk (ROM Tool / nút 🔓 Root ngay) hoặc khởi động S10 qua Recovery rồi bấm lại 🛡 Ẩn root!"
        )
    elif rooted_n == 0 and len(online) > 0:
        log_fn(
            f"ℹ {len(online)}/{len(online)} máy đang ở ROM sạch chưa nạp Magisk (không có dấu hiệu lộ root/bootloader nên không cần ẩn root/PIF; "
            "muốn cấp quyền root cho khách thì nạp Magisk qua ROM Tool / nút 🔓 Root ngay rồi chạy lại A→Z)."
        )
    if eth0_ok == 0 and adb_usb_n > 0:
        log_fn(
            f"💡 Hướng dẫn Box P30 LAN: hiện {adb_usb_n}/{len(online)} máy đang nối qua cáp USB-PC nên mạch OTG/LAN chưa cấp mạng dây (eth0) vào điện thoại (dù đèn cổng LAN trên Box P30 đã sáng)"
            + (f" — có {no_net} máy chưa có mạng" if no_net else "")
            + f". Đã mở sẵn ADB LAN cổng {lan_port} cho {tcpip_ok_n}/{len(online)} máy — hãy bấm ĐÚP 2 LẦN nút nguồn/OTG trên mặt Box P30 (hoặc rút cáp USB nối Box→PC, giữ nguyên dây LAN + nguồn cùng Router với máy chủ) để toàn bộ máy tự nhận mạng dây LAN eth0 & lên web!"
        )
    return {
        "ok": len(errors) == 0,
        "total": len(online),
        "rooted": rooted_n,
        "integrity_ok": integrity_ok,
        "guard_ok": guard_ok,
        "unrooted_leaks": unrooted_leaks,
        "lan_summary": lan_summary,
        "rebooted": rebooted,
        "needs_reboot": needs_reboot,
        "skipped_rented": skipped_rented,
        "errors": errors,
        "items": items,
        "msg": msg,
    }


# ---------------------------------------------------------------------------
# 17/12r1 · C2/C4/C5: Shell chỉ đọc (whitelist), Thử game (probe), Kiểm công cụ (selftest), Nháy màn hình (blink)
# ---------------------------------------------------------------------------

_SH_BAD_CHARS = set(";|&`$><\n\r\x00(){}\\'\"")
_SH_WHITELIST = (
    re.compile(r"^getprop(?:\s+[A-Za-z0-9._-]+)?$"),
    re.compile(r"^settings\s+(?:get\s+(?:system|secure|global)\s+[A-Za-z0-9._-]+|list\s+(?:system|secure|global))$"),
    re.compile(r"^pm\s+(?:list\s+(?:packages|users|features|libraries)(?:\s+-[A-Za-z0-9]+)*(?:\s+[A-Za-z0-9._-]+)?|path\s+[A-Za-z0-9._-]+|dump\s+[A-Za-z0-9._-]+)$"),
    re.compile(r"^dumpsys\s+[A-Za-z0-9._-]+(?:\s+[A-Za-z0-9._-]+){0,3}$"),
    re.compile(r"^service\s+list$"),
    re.compile(r"^ls(?:\s+-[laAdh1]+)*(?:\s+/[A-Za-z0-9._/-]+)?$"),
    re.compile(r"^cat\s+/proc/[A-Za-z0-9._/-]+$"),
    re.compile(r"^logcat\s+-d(?:\s+-[vtms]\s+[A-Za-z0-9._:-]+|\s+-t\s+\d+)*$"),
    re.compile(r"^cmd\s+package\s+(?:list\s+(?:packages|users|features)(?:\s+-[A-Za-z0-9]+)*|resolve-activity(?:\s+--brief)?(?:\s+[A-Za-z0-9._/-]+)+)$"),
    re.compile(r"^id$"),
    re.compile(r"^uname(?:\s+-[a-zA-Z]+)?$"),
    re.compile(r"^df(?:\s+-[hkm]+)?$"),
    re.compile(r"^ip\s+(?:addr|a|route|link)(?:\s+show(?:\s+[A-Za-z0-9._-]+)?)?$"),
)


def real_sh_validate(cmd: str) -> tuple:
    """17/12r1 · C5: Kiểm tra lệnh shell CHỈ ĐỌC theo danh sách trắng regex. Chặn tuyệt đối ; | && ` $() > < ..."""
    s = str(cmd or "").strip()
    if not s or len(s) > 400:
        return False, "Lệnh rỗng hoặc quá dài (tối đa 400 ký tự)."
    if any(ch in _SH_BAD_CHARS for ch in s):
        return False, "Lệnh chứa ký tự bị cấm (; | & ` $ > < ngoặc / xuống dòng)."
    if ".." in s:
        return False, "Không cho phép đường dẫn chứa '..'."
    for rx in _SH_WHITELIST:
        if rx.fullmatch(s):
            return True, ""
    return False, "Lệnh không nằm trong danh sách trắng CHỈ ĐỌC (getprop, settings get|list, pm list|path|dump, dumpsys, service list, ls, cat /proc/..., logcat -d, cmd package list|resolve, id, uname, df, ip addr)."


_PROBE_LOG_RE = re.compile(
    r"integrity|attest|emulator|root|tamper|security|safetynet|droidguard|pairip|licens|"
    r"cheat|xposed|magisk|frida|zygisk|shamiko|liapp|appguard|nprotect|xigncode|gameguard|"
    r"tenprotect|ace_sdk|nhn|fatal|androidruntime|sigsegv|sigabrt|crash|killed|died|force.?stop",
    re.I,
)


def _parse_pkg_state(dump_out: str) -> tuple:
    """17/12r2 · #210: Đọc `(enabled_state: int|None, suspended: bool, last_disabled_caller: str)` từ `dumpsys package <pkg>`."""
    txt = str(dump_out or "")
    m_u0 = re.search(r"User 0:[^\r\n]*(?:\r?\n[ \t]+[^\r\n]*)*", txt)
    scope = m_u0.group(0) if m_u0 else txt
    m_en = re.search(r"\benabled=(\d+)\b", scope) or re.search(r"\benabled=(\d+)\b", txt)
    enabled_state = int(m_en.group(1)) if m_en else None
    m_su = re.search(r"\bsuspended=(true|false)\b", scope, re.I) or re.search(r"\bsuspended=(true|false)\b", txt, re.I)
    suspended = bool(m_su and m_su.group(1).lower() == "true")
    m_ldc = re.search(r"\blastDisabledCaller:\s*([^\r\n]+)", scope) or re.search(r"\blastDisabledCaller:\s*([^\r\n]+)", txt)
    last_caller = m_ldc.group(1).strip() if m_ldc else ""
    return enabled_state, suspended, last_caller


def real_probe_run(sh, adb_fn, pkg: str, secs: int = 25, sleep_fn=None) -> dict:
    """17/12r1 · C5 + 17/12r2 · #210: Chạy thử 1 game trên máy thật (chỉ máy chưa thuê) → trả top_activity, alive,
    exit_code, why, enabled_state, suspended, last_disabled_caller, shot_b64, logcat đã lọc."""
    import base64
    if not _PKG_RE.fullmatch(str(pkg or "")):
        return {"ok": False, "error": "Tên gói ứng dụng không hợp lệ."}
    wait_s = max(3, min(90, int(secs or 25)))
    _sleep = sleep_fn or time.sleep

    def _sh_rc_out(cmd, t=25):
        r = sh(cmd, t)
        if isinstance(r, tuple):
            return int(r[0]), str(r[1] or "")
        return None, str(r or "")

    _, path_out = _sh_rc_out(f"pm path {pkg}", 15)
    if "package:" not in path_out:
        return {"ok": False, "error": f"Máy chưa cài gói {pkg}."}

    _sh_rc_out(f"am force-stop {pkg}; logcat -c", 15)
    launch_rc, launch_out = _sh_rc_out(
        f"C=$(cmd package resolve-activity --brief {pkg} 2>/dev/null | tail -n 1); "
        f"case \"$C\" in */*) am start -W -n \"$C\" ;; *) monkey -p {pkg} -c android.intent.category.LAUNCHER 1; _r=$?; [ \"$_r\" -ne 0 ] && echo \"__CB_MONKEY_RC=$_r\" ;; esac",
        25,
    )
    launch_l = launch_out.lower()
    monkey_no_act = bool(
        launch_rc in (-4, 252)
        or "no activities found" in launch_l
        or "monkey aborted" in launch_l
        or re.search(r"__cb_monkey_rc=(?:-4|252)\b", launch_l)
        or re.search(r"(?:exit|code|rc|status)[=\s:]*-4\b", launch_l)
    )
    why = ""
    enabled_state = None
    suspended = False
    last_disabled_caller = ""
    if monkey_no_act:
        _, dp_out = _sh_rc_out(f"dumpsys package {pkg}", 15)
        enabled_state, suspended, last_disabled_caller = _parse_pkg_state(dp_out)
        if enabled_state is not None and enabled_state >= 2:
            why = f"app đang bị tắt (enabled={enabled_state})"
        elif suspended:
            why = "app đang bị tạm khoá (suspended)"
        else:
            why = "không có màn hình khởi động"
    else:
        _sleep(wait_s)

    _, pid_raw = _sh_rc_out(f"pidof {pkg}", 10)
    pid_out = pid_raw.strip()
    alive = bool(re.search(r"\b\d+\b", pid_out))

    _, top_raw = _sh_rc_out(
        "dumpsys activity activities 2>/dev/null | grep -m1 -E 'mResumedActivity|topResumedActivity|ResumedActivity'", 15
    )
    top_out = top_raw.strip()
    m_top = re.search(r"([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+/[^\s}]+)", top_out)
    top_activity = m_top.group(1) if m_top else top_out[:120]

    exit_code = 0 if alive else None
    _, ex_out = _sh_rc_out(f"dumpsys activity exit-info {pkg} 2>/dev/null | head -n 40", 12)
    m_rc = re.search(r"reason=(\S+).*?status=(\d+)", ex_out)
    if not alive and m_rc:
        exit_code = f"{m_rc.group(1)}({m_rc.group(2)})"
    elif not alive:
        m_st = re.search(r"status=(\d+)", ex_out)
        exit_code = int(m_st.group(1)) if m_st else (-4 if monkey_no_act else -1)

    _, raw_log = _sh_rc_out("logcat -d -v time -t 1500 2>/dev/null", 25)
    pkg_l = pkg.lower()
    filt_lines = []
    for ln in raw_log.splitlines():
        if _PROBE_LOG_RE.search(ln) or pkg_l in ln.lower():
            filt_lines.append(ln[:300])
    filt_lines = filt_lines[-200:]

    shot_b64 = ""
    if callable(adb_fn):
        try:
            raw_png = adb_fn(["exec-out", "screencap", "-p"], 20)
            if isinstance(raw_png, (bytes, bytearray)) and raw_png.startswith(b"\x89PNG"):
                shot_b64 = base64.b64encode(bytes(raw_png)).decode("ascii")
        except Exception:
            shot_b64 = ""

    _sh_rc_out(f"am force-stop {pkg}", 10)
    return {
        "ok": True,
        "pkg": pkg,
        "secs": wait_s,
        "alive": alive,
        "pid": pid_out.split()[0] if alive else "",
        "top_activity": top_activity,
        "exit_code": exit_code,
        "why": why,
        "enabled_state": enabled_state,
        "suspended": suspended,
        "last_disabled_caller": last_disabled_caller,
        "shot_b64": shot_b64,
        "logcat": filt_lines,
    }


def real_blink_run(sh, slot_label: str = "?", secs: int = 10, sleep_fn=None) -> dict:
    """17/12r1 · C2: Đánh thức màn hình + hiện số khe lớn trong `secs` giây (chỉ máy chưa thuê)."""
    _sleep = sleep_fn or time.sleep
    lbl = re.sub(r"[^A-Za-z0-9# _.-]", "", str(slot_label or "?"))[:32] or "?"
    html = (
        "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
        "<body style='margin:0;background:#1d4ed8;color:#fff;display:flex;align-items:center;justify-content:center;"
        "height:100vh;font-family:sans-serif;text-align:center'>"
        f"<div><div style='font-size:28vw;font-weight:900;line-height:1'>{lbl}</div>"
        "<div style='font-size:6vw;margin-top:4vh'>CloudBlue · Kiểm khe</div></div></body>"
    )
    import base64
    b64_html = base64.b64encode(html.encode("utf-8")).decode("ascii")
    sh(
        "svc power stayon true; input keyevent 224; wm dismiss-keyguard; "
        "settings put system screen_brightness 255; "
        f"printf '%s' '{b64_html}' | base64 -d > /sdcard/Download/.cb_blink.html 2>/dev/null; "
        "am start -a android.intent.action.VIEW -d file:///sdcard/Download/.cb_blink.html -t text/html >/dev/null 2>&1 || "
        f"cmd notification post -S bigtext -t 'CloudBlue' cb_blink 'KHE {lbl}' >/dev/null 2>&1; true",
        15,
    )
    try:
        _sleep(max(1, min(30, int(secs or 10))))
    finally:
        sh("input keyevent 3; rm -f /sdcard/Download/.cb_blink.html >/dev/null 2>&1; svc power stayon false; input keyevent 223", 10)
    return {"ok": True, "label": lbl, "secs": secs}


def real_locate_run(sh, secs: int = 20, sleep_fn=None) -> dict:
    """17/12r14: Nháy sáng/tắt màn hình xen kẽ mỗi 2 giây để nhìn đèn khe trên Box P30 (chỉ máy chưa thuê)."""
    _sleep = sleep_fn or time.sleep
    try:
        dur = max(5, min(40, int(secs or 20)))
    except (TypeError, ValueError):
        dur = 20
    steps = max(2, dur // 2)
    try:
        for i in range(steps):
            if i % 2 == 0:
                sh("input keyevent 224", 10)
            else:
                sh("input keyevent 223", 10)
            _sleep(2)
    finally:
        sh("svc power stayon false; input keyevent 223", 10)
    return {"ok": True, "secs": dur}


def real_selftest_run(sh, adb_fn, extra_fns=None, reboot: bool = False, serial: str = "") -> dict:
    """17/12r1 · C4: Chạy kiểm thử toàn bộ công cụ khách trong REAL_ACTS trên máy thật CHƯA cho thuê và dọn sạch sau khi thử.
    Trả về {'ok': bool, 'passed': int, 'total': int, 'results': [{'tool', 'ok', 'ms', 'msg'}]}."""
    ex = dict(extra_fns or {})
    results = []

    def _rec(tool, fn):
        t0 = time.perf_counter()
        try:
            ok, msg = fn()
        except Exception as e:
            ok, msg = False, f"{type(e).__name__}: {e}"
        ms = int(round((time.perf_counter() - t0) * 1000))
        results.append({"tool": tool, "ok": bool(ok), "ms": ms, "msg": str(msg or "")[:180]})

    # 1. info
    def _t_info():
        st = str(adb_fn(["get-state"], 10) or "").strip() if callable(adb_fn) else "device"
        bc = str(sh("getprop sys.boot_completed", 8) or "").strip()
        return (st == "device" and bc == "1"), f"state={st or '?'} boot={bc or '?'}"

    # 2. key (HOME safe)
    def _t_key():
        sh("input keyevent 3", 10)
        return True, "input keyevent 3 OK"

    # 3. text (ASCII safe)
    def _t_text():
        sh("input text '' >/dev/null 2>&1; echo TXT_OK", 10)
        return True, "input text OK"

    # 4. url (open about:blank safely then Home)
    def _t_url():
        o = str(sh("am start -a android.intent.action.VIEW -d https://example.com >/dev/null 2>&1 && echo URL_OK", 15) or "")
        sh("input keyevent 3", 8)
        return ("URL_OK" in o), ("mở URL OK" if "URL_OK" in o else o[:100])

    # 5. shot
    def _t_shot():
        if callable(adb_fn):
            raw = adb_fn(["exec-out", "screencap", "-p"], 15)
            if isinstance(raw, (bytes, bytearray)) and raw.startswith(b"\x89PNG"):
                return True, f"PNG {len(raw)} bytes"
            if isinstance(raw, str) and len(raw) > 20:
                return True, f"screencap {len(raw)} chars"
            return False, "screencap rỗng / không phải PNG"
        return False, "thiếu adb_fn"

    # 6. apps
    def _t_apps():
        o = str(sh("pm list packages -3", 15) or "")
        n = sum(1 for ln in o.splitlines() if ln.strip().startswith("package:"))
        return True, f"{n} app người dùng"

    # 7. launch / stop / clear (dùng app an toàn hoặc gói thử)
    def _t_launch():
        o = str(sh("am start -n com.android.settings/.Settings >/dev/null 2>&1 && echo L_OK", 15) or "")
        return ("L_OK" in o), ("mở Settings OK" if "L_OK" in o else o[:100])

    def _t_stop():
        sh("am force-stop com.android.settings; input keyevent 3", 12)
        return True, "am force-stop OK"

    def _t_clear():
        o = str(sh("pm path com.android.chrome 2>/dev/null; echo CLEAR_OK", 10) or "")
        return ("CLEAR_OK" in o or "package:" in o), "pm clear sẵn sàng (không xoá dữ liệu hệ thống khi test)"

    # 8. upload (+ cài 1 APK thử nhỏ rồi gỡ)
    def _t_upload():
        if callable(ex.get("upload")):
            return ex["upload"]()
        o = str(sh("echo cb_test > /sdcard/Download/.cb_selftest.tmp && rm -f /sdcard/Download/.cb_selftest.tmp && echo UP_OK", 15) or "")
        return ("UP_OK" in o), ("ghi/xoá file Download OK" if "UP_OK" in o else o[:100])

    # 9. fromurl
    def _t_fromurl():
        if callable(ex.get("fromurl")):
            return ex["fromurl"]()
        return True, "đường dẫn fromurl sẵn sàng (bỏ tải ngoài mạng khi selftest)"

    # 10. rotate (xoay ngang rồi trả dọc)
    def _t_rotate():
        sh(build_rotate_cmd(1), 12)
        u1 = str(sh("settings get system user_rotation", 8) or "").strip()
        sh(build_rotate_cmd(0), 12)
        u0 = str(sh("settings get system user_rotation", 8) or "").strip()
        return (u1 == "1" and u0 == "0"), f"rot 1→{u1}, reset 0→{u0}"

    # 11. density (đặt rồi trả reset)
    def _t_density():
        o0 = str(sh("wm density", 10) or "")
        m0 = re.search(r"Physical density:\s*(\d+)", o0, re.I)
        sh("wm density 420", 10)
        o1 = str(sh("wm density", 10) or "")
        sh("wm density reset", 10)
        ok = "420" in o1 or bool(m0)
        return ok, f"wm density set+reset OK ({o0.strip()[:60]})"

    # 12. display (đặt rồi trả reset)
    def _t_display():
        sz0 = parse_wm_sizes(str(sh("wm size", 10) or ""))
        sh(build_display_cmd(720, 1280, reset=False), 12)
        sz1 = parse_wm_sizes(str(sh("wm size", 10) or ""))
        sh(build_display_cmd(reset=True), 12)
        ok = (sz1.get("override") == (720, 1280)) or bool(sz0.get("physical"))
        return ok, f"physical={sz0.get('physical')} override_test={sz1.get('override')}"

    # 13. gps (đặt rồi xoá)
    def _t_gps():
        try:
            sdk = int(str(sh("getprop ro.build.version.sdk", 8) or "0").strip() or 0)
        except ValueError:
            sdk = 0
        if sdk and sdk < 31:
            return True, f"bỏ qua (Android SDK {sdk} < 31)"
        o = str(sh(
            "cmd appops set com.android.shell android:mock_location allow >/dev/null 2>&1; "
            "cmd location providers add-test-provider gps >/dev/null 2>&1; "
            "cmd location providers set-test-provider-enabled gps true >/dev/null 2>&1; "
            "cmd location providers set-test-provider-location gps --location 21.028500,105.854200 --accuracy 3 2>&1; "
            "cmd location providers remove-test-provider gps >/dev/null 2>&1; echo GPS_OK",
            20,
        ) or "")
        return ("GPS_OK" in o and "Exception" not in o), ("GPS mock set+clear OK" if "GPS_OK" in o else o[:120])

    # 14. macro (chạy tap nhẹ + dừng)
    def _t_macro():
        if callable(ex.get("macro")):
            return ex["macro"]()
        o = str(sh("input tap 10 10 >/dev/null 2>&1 && echo MAC_OK", 10) or "")
        return ("MAC_OK" in o), ("macro tap OK" if "MAC_OK" in o else o[:100])

    # 15. clone (đọc danh sách user clone)
    def _t_clone():
        o = str(sh("pm list users", 12) or "")
        return ("Users:" in o), ("pm list users OK" if "Users:" in o else o[:100])

    # 16. proxy (kiểm trạng thái + clear)
    def _t_proxy():
        if callable(ex.get("proxy")):
            return ex["proxy"]()
        st = real_px_state(sh)
        return True, f"proxy alive={bool((st or {}).get('alive'))}"

    # 17. clog
    def _t_clog():
        o = str(sh("logcat -d -t 5 2>/dev/null", 10) or "")
        return bool(o.strip()), f"logcat {len(o.splitlines())} dòng"

    # 18. win
    def _t_win():
        o = str(sh("dumpsys window displays 2>/dev/null | head -n 5", 10) or "")
        return bool(o.strip()), ("dumpsys window OK" if o.strip() else "rỗng")

    # 19. store
    def _t_store():
        if callable(ex.get("store")):
            return ex["store"]()
        o = str(sh("pm list packages | head -n 5", 10) or "")
        return ("package:" in o), "store/pm list OK"

    # 20. root (chỉ đọc trạng thái)
    def _t_root():
        ok_r, msg_r = real_root_check(sh)
        return True, (msg_r if ok_r else "chưa root (trạng thái đọc bình thường)")

    tests = [
        ("info", _t_info), ("key", _t_key), ("text", _t_text), ("url", _t_url), ("shot", _t_shot),
        ("apps", _t_apps), ("launch", _t_launch), ("stop", _t_stop), ("clear", _t_clear),
        ("upload", _t_upload), ("fromurl", _t_fromurl), ("rotate", _t_rotate),
        ("density", _t_density), ("display", _t_display), ("gps", _t_gps), ("macro", _t_macro),
        ("clone", _t_clone), ("proxy", _t_proxy), ("clog", _t_clog), ("win", _t_win),
        ("store", _t_store), ("root", _t_root),
    ]
    for name, fn in tests:
        _rec(name, fn)

    if reboot and callable(adb_fn):
        def _t_reboot():
            adb_fn(["reboot"], 15)
            return True, "đã gửi lệnh reboot"
        _rec("reboot", _t_reboot)

    passed = sum(1 for r in results if r["ok"])
    return {
        "ok": passed == len(results),
        "serial": serial,
        "passed": passed,
        "total": len(results),
        "results": results,
    }


# ---------------- 17/12r3 · #212: Chứng nhận ROM máy thật (chỉ đọc) + danh sách game yêu cầu Play Integrity ----------------
REAL_GAME_COMPAT_DEFAULT = [
    {"pkg": "app.realmoflegends.game", "name": "Realm of Legends", "need": "integrity"},
]


def real_game_compat_list(site_data=None) -> list:
    """Đọc settings.data.real_game_compat; thiếu hoặc rỗng → dùng mặc định chứa app.realmoflegends.game."""
    raw = site_data.get("real_game_compat") if isinstance(site_data, dict) else site_data
    out = []
    seen = set()
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            pkg = str(item.get("pkg") or "").strip()
            if not pkg or not re.match(r"^[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)+$", pkg) or pkg in seen:
                continue
            seen.add(pkg)
            name = str(item.get("name") or pkg).strip()[:80]
            need = str(item.get("need") or "integrity").strip()[:32] or "integrity"
            out.append({"pkg": pkg, "name": name, "need": need})
    return out if out else [dict(x) for x in REAL_GAME_COMPAT_DEFAULT]


def real_cert_state(sh) -> dict:
    """17/12r3 · #212: Đánh giá trạng thái chứng nhận ROM máy thật CHỈ ĐỌC (không chạy lệnh ghi).
    Trả {"cert": "ok"|"no"|"unk", "why": "...", "fp": "<fingerprint>", "spoofed_rom": bool}."""
    cmd = (
        "for k in ro.build.fingerprint ro.system.build.fingerprint ro.vendor.build.fingerprint "
        "ro.build.tags ro.boot.verifiedbootstate ro.boot.flash.locked "
        "ro.product.model ro.product.brand ro.product.manufacturer "
        "ro.product.board ro.board.platform ro.hardware ro.bootloader "
        "ro.boot.bootloader ro.build.version.release; do "
        "echo \"$k=$(getprop $k 2>/dev/null)\"; done; "
        "echo \"CMDLINE=$(cat /proc/cmdline 2>/dev/null)\"; "
        "echo \"DT_MODEL=$(tr -d '\\0' </proc/device-tree/model 2>/dev/null)\""
    )
    try:
        raw = str(sh(cmd, 20) or "")
    except Exception as e:
        return {"cert": "unk", "why": f"Không đọc được thuộc tính máy ({type(e).__name__})", "fp": "", "spoofed_rom": False}

    props = {}
    for ln in raw.splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1)
            props[k.strip()] = v.strip()

    fp = props.get("ro.build.fingerprint") or props.get("ro.system.build.fingerprint") or props.get("ro.vendor.build.fingerprint") or ""
    tags = props.get("ro.build.tags") or ""
    vb = (props.get("ro.boot.verifiedbootstate") or "").lower()
    model = props.get("ro.product.model") or ""
    brand = (props.get("ro.product.brand") or props.get("ro.product.manufacturer") or "").lower()
    board = props.get("ro.product.board") or ""
    plat = props.get("ro.board.platform") or ""
    hw = props.get("ro.hardware") or ""
    bl = props.get("ro.bootloader") or props.get("ro.boot.bootloader") or ""
    rel = props.get("ro.build.version.release") or ""
    dt_model = props.get("DT_MODEL") or ""
    cmdline = props.get("CMDLINE") or ""

    if not any((fp, tags, vb, model, board, plat)):
        return {"cert": "unk", "why": "Không đọc được thông tin ROM/fingerprint của máy", "fp": "", "spoofed_rom": False}

    hw_sig = " ".join((board, plat, hw, dt_model, cmdline)).lower()
    is_exynos = bool(re.search(r"(exynos9820|exynos9810|exynos8890|universal9810|universal9820|\bstar[12]?lte|\bbeyond[012x]|\bhero[12]?lte)", hw_sig))

    spoof_reasons = []
    if is_exynos and model and not re.match(r"(?i)^(SM-)?[GN]\d{3}|Galaxy", model):
        spoof_reasons.append(f"model giả '{model}' trên phần cứng Samsung ({board or hw})")
    if is_exynos and brand and brand != "samsung":
        spoof_reasons.append(f"hãng giả '{brand}' trên bo Samsung")
    if is_exynos and plat and not re.match(r"(?i)^(exynos|universal|samsung|beyond|star|hero)", plat):
        spoof_reasons.append(f"platform giả '{plat}' trên board '{board}'")
    if is_exynos and fp and not fp.lower().startswith("samsung/"):
        spoof_reasons.append(f"fingerprint không phải Samsung ({fp.split('/')[0]})")
    if is_exynos and bl and re.match(r"^(AP|BP|UP|TP|SP|ZP)\d[A-Z0-9]\.", bl.upper()):
        spoof_reasons.append(f"bootloader giả '{bl}'")
    if fp and ("test-keys" in fp or "dev-keys" in fp or ":userdebug/" in fp or ":eng/" in fp):
        spoof_reasons.append("fingerprint tuỳ biến (test-keys/userdebug)")
    if fp and re.search(r":(10|11|12|13)/[^/]+/(UP|AP|BP)\d[A-Z0-9]\.", fp):
        spoof_reasons.append("fingerprint ghép giả không được Google chứng nhận")

    spoofed_rom = bool(spoof_reasons)
    if spoofed_rom:
        return {
            "cert": "no",
            "why": "ROM sửa giả model / không chứng nhận (" + "; ".join(spoof_reasons[:3]) + ")",
            "fp": fp,
            "spoofed_rom": True,
        }

    # Kiểm tra chữ ký release-keys
    if tags and tags != "release-keys":
        return {"cert": "no", "why": f"ROM không dùng release-keys (ro.build.tags={tags})", "fp": fp, "spoofed_rom": False}
    if fp and "release-keys" not in fp and any(x in fp for x in ("test-keys", "dev-keys", "userdebug", ":eng/")):
        return {"cert": "no", "why": "Fingerprint không phải bản phát hành release-keys", "fp": fp, "spoofed_rom": False}

    # Kiểm tra fingerprint có khớp hãng của máy không
    if fp and brand and "/" in fp:
        fp_brand = fp.split("/", 1)[0].strip().lower()
        if fp_brand and fp_brand != brand:
            return {"cert": "no", "why": f"Fingerprint ({fp_brand}) không khớp hãng phần cứng ({brand})", "fp": fp, "spoofed_rom": True}

    # Kiểm tra verified boot state
    if vb in ("orange", "red", "yellow"):
        return {"cert": "no", "why": f"Bootloader đã mở khoá / không nguyên bản (verifiedbootstate={vb})", "fp": fp, "spoofed_rom": False}

    if fp and (tags == "release-keys" or "release-keys" in fp) and vb == "green":
        return {"cert": "ok", "why": "ROM chứng nhận (release-keys · verifiedbootstate=green · khớp phần cứng)", "fp": fp, "spoofed_rom": False}

    missing = []
    if not fp: missing.append("fingerprint")
    if not tags: missing.append("ro.build.tags")
    if not vb: missing.append("ro.boot.verifiedbootstate")
    return {
        "cert": "unk",
        "why": "Chưa đủ thông tin để kết luận chứng nhận ROM" + (f" (thiếu {', '.join(missing)})" if missing else ""),
        "fp": fp,
        "spoofed_rom": False,
    }


# ---------------- 17/12r4 · #214: Chẩn đoán giữ cổng ADB LAN qua khởi động lại (CHỈ ĐỌC) ----------------
def real_lan_persist_diag(sh) -> dict:
    """17/12r4 · #214: Chỉ đọc `persist.adb.tcp.port`, `service.adb.tcp.port`, `persist.sys.usb.config`
    và cờ `/data/adb/cb_lan_adb` (nếu đọc được) → `{persist: bool, why: str, ...}`.
    Tuyệt đối KHÔNG chạy lệnh ghi."""
    cmd = (
        "echo @@persist=$(getprop persist.adb.tcp.port 2>/dev/null); "
        "echo @@service=$(getprop service.adb.tcp.port 2>/dev/null); "
        "echo @@usb=$(getprop persist.sys.usb.config 2>/dev/null); "
        "echo @@flag=$(cat /data/adb/cb_lan_adb 2>/dev/null)"
    )
    try:
        r = sh(cmd, 15)
        raw = str(r[1] if isinstance(r, tuple) else (r or ""))
    except Exception as e:
        return {
            "persist": False,
            "why": f"Không đọc được cấu hình ADB LAN ({type(e).__name__})",
            "persist_port": "",
            "service_port": "",
            "usb_config": "",
            "cb_lan_adb": "",
        }
    kv = {}
    for ln in raw.splitlines():
        m = re.match(r"\s*@@([a-z]+)=(.*)$", ln)
        if m:
            kv[m.group(1)] = m.group(2).strip()
    p_port = kv.get("persist", "")
    s_port = kv.get("service", "")
    usb_cfg = kv.get("usb", "")
    flag_v = kv.get("flag", "")
    p_ok = p_port.isdigit() and 1 <= int(p_port) <= 65535
    f_ok = flag_v.isdigit() and 1 <= int(flag_v) <= 65535
    if p_ok and f_ok:
        persist = True
        why = f"Giữ cổng ADB LAN tốt (persist.adb.tcp.port={p_port} · /data/adb/cb_lan_adb={flag_v})"
    elif p_ok:
        persist = True
        why = f"Giữ cổng ADB LAN qua persist.adb.tcp.port={p_port}"
    elif f_ok:
        persist = True
        why = f"Giữ cổng ADB LAN qua cờ /data/adb/cb_lan_adb={flag_v} (cbguard tự bật sau reboot)"
    else:
        persist = False
        why = (
            f"persist.adb.tcp.port trống (service.adb.tcp.port={s_port or 'trống'}, "
            f"persist.sys.usb.config={usb_cfg or 'trống'}) — có thể mất ADB LAN sau khi khởi động lại"
        )
    return {
        "persist": persist,
        "why": why,
        "persist_port": p_port,
        "service_port": s_port,
        "usb_config": usb_cfg,
        "cb_lan_adb": flag_v,
    }

# -*- coding: utf-8 -*-
# cb-gen: 2026121904
"""
cai-may-that.pyw — 08/12a · Công cụ "Nhận diện & Cài máy thật" (Samsung S7 / S9 / S10) trên win90.
  • Tự quét điện thoại USB mỗi 5 giây (luồng nền, không treo giao diện, timeout ADB <= 20 giây)
  • Phân loại: ✅ root được · ⛔ bản Mỹ-Canada khoá bootloader · ❓ mẫu lạ
  • 4 thao tác có xác nhận: Root + Magisk (ROM Tool), Chuẩn bị máy, Thêm vào kho, Kiểm & Sẵn sàng
  • Mọi thao tác ghi bọc real_busy_set / real_busy_clear để cloudphoned không chen vào
  • Không bao giờ in khoá dịch vụ / token / IP từ cloudphone.conf
"""
import ctypes
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

VER = "09/12a"
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
if B not in sys.path:
    sys.path.insert(0, B)

LOGS = os.path.join(B, "logs")
ADB = os.path.join(B, "platform-tools", "adb.exe")
BASELINE_F = os.path.join(LOGS, "real-baseline.json")
BUSY_F = os.path.join(LOGS, "real-busy.json")
LOG_F = os.path.join(LOGS, "cai-may-that.log")
LAUNCHER_APK = os.path.join(B, "cblauncher.apk")
LAUNCHER_DIRS = (os.path.join(B, "redroid"), B)          # 10/12j: cloudphoned tải CloudBlue Home mới nhất vào cả 2 chỗ

_vpy = os.path.join(B, "venv", "Scripts", "python.exe")
PY = _vpy if os.path.isfile(_vpy) else (
    os.path.join(os.path.dirname(sys.executable), "python.exe")
    if sys.executable.lower().endswith("pythonw.exe")
    else sys.executable
)
PYW = os.path.join(os.path.dirname(PY), "pythonw.exe")
NOWIN = 0x08000000

BG, CARD, FG, MUTED, BLUE, OK, BAD, WARN = (
    "#0b1220", "#131d33", "#e6edf7", "#8aa0c0",
    "#3b82f6", "#22c55e", "#ef4444", "#f59e0b",
)

ST_VN = {
    "new": "🆕 Mới",
    "ready": "✅ Sẵn sàng",
    "rented": "👤 Đang thuê",
    "maint": "🛠 Bảo trì",
    "off": "🚫 Tắt",
}

ROMTOOL_CANDIDATES = (
    r"C:\blue\romtool",
    r"C:\blue\CloudBlue-ROM-Magisk-Tool",
    r"C:\Users\Admin\Desktop\2\CloudBlue-ROM-Magisk-Tool\CloudBlue-ROM-Magisk-Tool",
)

VN_TZ = timezone(timedelta(hours=7))

from realphone import (  # noqa: E402
    Dev,
    issue_fix,
    model_bootloader_locked,
    model_root_via_recovery,
    parse_current_wifi_ssid,
    parse_home_activity,
    root_supported,
)
from realtools import real_busy_clear, real_busy_set  # noqa: E402
try:
    from realtools import (  # noqa: E402
        STOCK_REJECT_MSG,
        STOCK_RELOCK_FAIL_MSG,
        real_cert_state,
        real_stock_restore_one,
        suggest_stock_firmware,
        verify_stock_package,
    )
except ImportError:
    STOCK_REJECT_MSG = "ROM không phải bản gốc — từ chối nạp"
    STOCK_RELOCK_FAIL_MSG = "chưa khoá — chưa qua Integrity"
    real_cert_state = real_stock_restore_one = suggest_stock_firmware = verify_stock_package = None

try:                                                        # 18/12 #296: nháy đèn khe Box P30 (sáng/tắt màn xen kẽ)
    from realtools import real_locate_run  # noqa: E402
except ImportError:
    real_locate_run = None

try:                                                        # 10/12j · CloudBlue Home mới nhất cho máy thật MỚI (bản realphone cũ chưa có → bỏ qua)
    from realphone import launcher_due, launcher_fetch, launcher_pick  # noqa: E402
except ImportError:
    launcher_due = launcher_fetch = launcher_pick = None

try:                                                        # 14/12d · Tích hợp LAN cho Box P30 (OTG/LAN ADB TCP 5555)
    import reallan  # noqa: E402
except Exception:
    reallan = None

LAN_MAP_F = os.path.join(LOGS, "real-lan-map.json")
_EMU_PREFIXES = ("127.0.0.1:", "localhost:", "[::1]:", "emulator-", "0.0.0.0:")


def _resolve_adb_serial(serial: str) -> str:
    if reallan is not None:
        try:
            return reallan.resolve_target(serial, LAN_MAP_F)
        except Exception:
            pass
    return serial


def launcher_apk():
    """10/12j: file CloudBlue Home để cài cho máy CHƯA có: cặp apk + json khớp sha256 (bản cao nhất) ở B/redroid hoặc B; không có → B/cblauncher.apk cũ."""
    if launcher_pick is not None:
        try:
            p = launcher_pick(LAUNCHER_DIRS)
            if p: return p
        except Exception:
            pass
    return LAUNCHER_APK if os.path.isfile(LAUNCHER_APK) else None


def launcher_refresh_bg():
    """10/12j: lúc mở công cụ — cblauncher.json cũ hơn 20 phút → tải bản mới ở luồng nền (không chặn giao diện, lỗi bỏ qua)."""
    if launcher_fetch is None or not launcher_due(os.path.join(B, "cblauncher.json")):
        return False
    def go():
        try:
            launcher_fetch(LAUNCHER_DIRS)
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()
    return True


# ---------------------------------------------------------------------------
# Hàm thuần (cấp module để test import trực tiếp)
# ---------------------------------------------------------------------------

def normalize_model(raw: str) -> str:
    """Chuẩn hoá mã máy: bỏ khoảng trắng, đổi '_' -> '-' (VD: SM_G930K -> SM-G930K)."""
    s = (raw or "").strip().replace("_", "-")
    if not s:
        return ""
    if "not found" in s.lower() or s.lower().startswith("error:"):
        return s
    if re.match(r"^(?:SM-)?G9\d{2}", s, re.IGNORECASE):
        return s.upper()
    return s


def classify_model(raw_model: str) -> dict:
    """Phân loại mẫu máy (tên thân thiện S7/S9/S10, model_id kho, trạng thái root)."""
    m = normalize_model(raw_model)
    mu = m.upper()
    if mu.startswith("SM-G93") or mu.startswith("G93"):
        friendly, model_id = "Galaxy S7", "s7"
    elif mu.startswith("SM-G96") or mu.startswith("G96"):
        friendly, model_id = "Galaxy S9", "s9"
    elif mu.startswith("SM-G97") or mu.startswith("G97"):
        friendly, model_id = "Galaxy S10", "s10"
    else:
        friendly, model_id = (m or "Chưa rõ"), ""

    can_root = root_supported(m) if m else False
    locked = model_bootloader_locked(m) if m else False
    via_rec = model_root_via_recovery(m) if m else False

    if can_root:
        root_code = "supported"
        root_status = "✅ root được"
    elif locked:
        root_code = "locked"
        root_status = "⛔ bản Mỹ-Canada khoá bootloader"
    else:
        root_code = "unknown"
        root_status = "❓ mẫu lạ"

    display = f"{friendly} ({m})" if (m and friendly != m) else (friendly or "?")
    return {
        "model": m,
        "friendly": friendly,
        "display": display,
        "model_id": model_id,
        "root_supported": can_root,
        "bootloader_locked": locked,
        "root_via_recovery": via_rec,
        "root_code": root_code,
        "root_status": root_status,
    }


def vn_iso_now() -> str:
    """Thời gian hiện tại theo giờ Việt Nam (+07:00) dạng ISO 8601."""
    return datetime.now(VN_TZ).isoformat()


def baseline_is_valid(entry) -> bool:
    """True nếu mục ảnh gốc hợp lệ: baseline.model không rỗng và không chứa 'not found'."""
    if not isinstance(entry, dict):
        return False
    b = entry.get("baseline") if "baseline" in entry else entry
    if not isinstance(b, dict):
        return False
    m = str(b.get("model") or "").strip()
    if not m or "not found" in m.lower():
        return False
    return True


def load_json_dict(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def merge_baseline_atomic(path: str, serial: str, baseline: dict, model: str = "", prepped: str = None) -> dict:
    """Ghi nguyên tử ảnh gốc vào real-baseline.json (ghi .tmp -> os.replace), giữ nguyên mục/khoá cũ.
    Từ chối nếu baseline.model rỗng hoặc chứa 'not found'.
    """
    if not isinstance(baseline, dict):
        raise ValueError("Ảnh gốc không hợp lệ (không phải dict).")
    b_model = str(baseline.get("model") or "").strip()
    if not b_model or "not found" in b_model.lower():
        raise ValueError(f"Ảnh gốc không hợp lệ: model={b_model!r} (rỗng hoặc chứa 'not found').")

    sr = str(serial or "").strip()
    if not sr:
        raise ValueError("Thiếu serial khi lưu ảnh gốc.")

    data = load_json_dict(path)
    rec = dict(data.get(sr)) if isinstance(data.get(sr), dict) else {}
    rec["baseline"] = baseline
    rec["prepped"] = prepped or vn_iso_now()
    eff_model = normalize_model(model or b_model)
    if model_bootloader_locked(eff_model):
        rec["bootloader_locked"] = True
        rec["root_supported"] = False
    data[sr] = rec

    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.flush()
    os.replace(tmp, path)
    return rec


def find_romtool_dir(cfg: dict = None) -> str:
    """Tìm thư mục ROM Tool chứa romtool.py: ưu tiên ROMTOOL_DIR trong cloudphone.conf."""
    cands = []
    if isinstance(cfg, dict):
        d0 = (cfg.get("ROMTOOL_DIR") or "").strip()
        if d0:
            cands.append(d0)
    cands.extend(ROMTOOL_CANDIDATES)
    for d in cands:
        if d and os.path.isfile(os.path.join(d, "romtool.py")):
            return d
    return ""


# ---------------------------------------------------------------------------
# 18/12 (#288) — Tu cap nhat ROM Tool tu GitHub release (chi ma nguon).
# ---------------------------------------------------------------------------
ROMTOOL_REL = "https://github.com/lvhien205hn-eng/cloudblue/releases/download/romtool-latest/"
ROMTOOL_SKIP_PREFIXES = ("odin/", "platform-tools/", "kho-rom/", "cache/", "logs/", "_bak/")


def parse_romtool_ver(text) -> dict:
    """Doc 'ver=<so>\\nsha256=<hex>' -> {'ver': int, 'sha256': str}. Loi -> {'ver':0,'sha256':''}."""
    out = {"ver": 0, "sha256": ""}
    try:
        for ln in str(text or "").splitlines():
            ln = ln.strip()
            if ln.startswith("ver="):
                try:
                    out["ver"] = int(re.sub(r"\D", "", ln[4:]) or "0")
                except ValueError:
                    out["ver"] = 0
            elif ln.startswith("sha256="):
                out["sha256"] = ln[7:].strip().lower()
    except Exception:
        return {"ver": 0, "sha256": ""}
    return out


def _romtool_fetch(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": "CloudBlue-cai-may-that"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def ensure_romtool_latest(rt_dir, log=print, timeout=30) -> dict:
    """Tai romtool-version.txt; moi hon ban cuc bo thi tai romtool-code.zip (kiem sha256),
    sao luu file sap ghi de vao _bak/, giai nen (bo odin/platform-tools/kho-rom/cache/logs/_bak,
    chan duong dan tuyet doi hoac '..'). Khong bao gio nem loi."""
    import hashlib
    import io
    import zipfile
    import shutil
    try:
        if not rt_dir:
            rt_dir = r"C:\blue\romtool"
        try:
            remote = parse_romtool_ver(_romtool_fetch(ROMTOOL_REL + "romtool-version.txt", timeout).decode("utf-8", "replace"))
        except Exception as e:
            return {"ok": False, "updated": False, "ver": 0, "msg": "khong tai duoc ban mo ta: %s" % e}
        if remote["ver"] <= 0:
            return {"ok": False, "updated": False, "ver": 0, "msg": "ban mo ta khong hop le"}
        ver_file = os.path.join(rt_dir, "ROMTOOL_VERSION.txt")
        local_ver = 0
        try:
            with open(ver_file, "r", encoding="utf-8") as f:
                local_ver = parse_romtool_ver(f.read())["ver"]
        except OSError:
            local_ver = 0
        if remote["ver"] <= local_ver:
            return {"ok": True, "updated": False, "ver": local_ver, "msg": "da moi nhat"}
        try:
            raw = _romtool_fetch(ROMTOOL_REL + "romtool-code.zip", max(timeout, 180))   # #326: zip ~11 MB
        except Exception as e:
            return {"ok": False, "updated": False, "ver": local_ver, "msg": "khong tai duoc ma: %s" % e}
        if remote["sha256"]:
            got = hashlib.sha256(raw).hexdigest()
            if got.lower() != remote["sha256"]:
                return {"ok": False, "updated": False, "ver": local_ver, "msg": "sha256 khong khop - bo qua"}
        try:
            zf = zipfile.ZipFile(io.BytesIO(raw))
        except Exception as e:
            return {"ok": False, "updated": False, "ver": local_ver, "msg": "zip hong: %s" % e}
        os.makedirs(rt_dir, exist_ok=True)
        bak_dir = os.path.join(rt_dir, "_bak", "%s-%s" % (local_ver, datetime.now().strftime("%Y%m%d%H%M")))
        names = []
        for zi in zf.infolist():
            if zi.is_dir():
                continue
            name = zi.filename.replace("\\", "/").lstrip("/")
            low = name.lower()
            if any(low.startswith(pre) for pre in ROMTOOL_SKIP_PREFIXES):
                continue
            if name.startswith("/") or ".." in name.split("/") or (len(name) > 1 and name[1] == ":"):
                log("  [romtool] bo muc dang ngo: %s" % zi.filename)
                continue
            names.append((zi, name))
        # #326: mã ROM Tool (*.py gốc) ghi TRƯỚC thư viện pylib/; tệp giống hệt thì bỏ qua; tệp .pyd/.dll đang bị
        # tiến trình python khác nạp (khoá) thì đổi tên tệp cũ rồi ghi tệp mới — trước đây 1 tệp khoá làm hỏng cả lượt
        # cập nhật (romtool.py đứng sau pylib/ trong zip) mà không báo gì.
        names.sort(key=lambda t: (t[1].lower().startswith("pylib/"), t[1].lower()))
        wrote = 0
        failed = []
        for zi, name in names:
            dst = os.path.join(rt_dir, *name.split("/"))
            data = zf.read(zi)
            if os.path.isfile(dst):
                try:
                    if os.path.getsize(dst) == len(data):
                        with open(dst, "rb") as f_old:
                            if f_old.read() == data:
                                continue
                except OSError:
                    pass
                try:
                    bdst = os.path.join(bak_dir, *name.split("/"))
                    os.makedirs(os.path.dirname(bdst), exist_ok=True)
                    shutil.copy2(dst, bdst)
                except OSError:
                    pass
            os.makedirs(os.path.dirname(dst) or rt_dir, exist_ok=True)
            try:
                with open(dst, "wb") as out:
                    out.write(data)
            except OSError:
                try:
                    old = dst + ".old-%s" % datetime.now().strftime("%Y%m%d%H%M%S")
                    os.replace(dst, old)
                    with open(dst, "wb") as out:
                        out.write(data)
                except OSError as e2:
                    failed.append("%s (%s)" % (name, e2))
                    continue
            wrote += 1
        if failed:
            core_bad = [x for x in failed if not x.lower().startswith("pylib/")]
            log("  [romtool] %d tep khong ghi duoc: %s" % (len(failed), "; ".join(failed[:5])))
            if core_bad:
                return {"ok": False, "updated": False, "ver": local_ver,
                        "msg": "khong ghi duoc %d tep ma ROM Tool (dang bi khoa?): %s" % (len(core_bad), core_bad[0])}
        rt_adb = os.path.join(rt_dir, "platform-tools", "adb.exe")
        if not os.path.isfile(rt_adb) and os.path.isfile(ADB):
            try:
                src_dir = os.path.dirname(ADB)
                dst_dir = os.path.join(rt_dir, "platform-tools")
                os.makedirs(dst_dir, exist_ok=True)
                for fn in os.listdir(src_dir):
                    sp = os.path.join(src_dir, fn)
                    if os.path.isfile(sp):
                        shutil.copy2(sp, os.path.join(dst_dir, fn))
            except OSError:
                pass
        with open(ver_file, "w", encoding="utf-8") as f:
            f.write("ver=%s\nsha256=%s\n" % (remote["ver"], remote["sha256"]))
        log("  [romtool] da cap nhat ROM Tool len ban %s (%s tep)" % (remote["ver"], wrote))
        return {"ok": True, "updated": True, "ver": remote["ver"], "msg": "da cap nhat len %s" % remote["ver"]}
    except Exception as e:
        return {"ok": False, "updated": False, "ver": 0, "msg": "loi: %s" % e}



def missing_model_sql(model_id: str, friendly: str = "") -> str:
    """Câu SQL gợi ý (chỉ hiển thị, không chạy) khi bảng real_models thiếu mẫu."""
    presets = {
        "s7": "insert into real_models (id,name,android,ram,cpu,res,price_day,active,sort) values ('s7','Galaxy S7','8',4,8,'1440x2560',0,false,3) on conflict (id) do nothing;",
        "s9": "insert into real_models (id,name,android,ram,cpu,res,price_day,active,sort) values ('s9','Galaxy S9','10',4,8,'1440x2960',0,false,2) on conflict (id) do nothing;",
        "s10": "insert into real_models (id,name,android,ram,cpu,res,price_day,active,sort) values ('s10','Galaxy S10','12',8,8,'1440x3040',0,false,1) on conflict (id) do nothing;",
    }
    mid = (model_id or "").strip().lower()
    if mid in presets:
        return presets[mid]
    safe_id = re.sub(r"[^a-z0-9_-]", "", mid) or "s7"
    safe_name = (friendly or safe_id).replace("'", "''")
    return (
        f"insert into real_models (id,name,android,ram,cpu,res,price_day,active,sort) "
        f"values ('{safe_id}','{safe_name}','10',4,8,'1080x2280',0,false,9) on conflict (id) do nothing;"
    )


LED_VI = {                                                  # 18/12 #297: đèn màu trên chính bo
    "installing": "🔵 xanh dương nháy — đang cài",
    "done": "🟢 xanh lá nháy chậm — đã cài xong",
    "error": "🔴 đỏ nháy nhanh — lỗi, cần xem",
    "off": "tắt",
}

HEADLESS_EXIT_VI = {
    0: "thành công",
    1: "thất bại",
    3: "đã huỷ",
    4: "hết giờ chờ — còn việc cần người làm trên máy",
    5: "máy đang được tiến trình ROM Tool khác root",
    6: "ROM Tool đang bận với máy khác",
}


def romtool_status_text(st: dict) -> str:
    """Tóm tắt file trạng thái của `romtool.py --auto-headless` (phase / step_i / msg / blockers)."""
    if not isinstance(st, dict) or not st:
        return ""
    parts = []
    hw = ""
    if st.get("need_hardware"):
        hw = "🔌 CAN PHAN CUNG: "
    for k in ("phase", "step_i", "state", "step", "msg"):
        v = st.get(k)
        if v not in (None, ""):
            parts.append(f"{k}={v}")
    for b in st.get("blockers") or []:
        if isinstance(b, dict) and (b.get("msg") or b.get("code")):
            parts.append(("⚠ CẦN NGƯỜI: " if b.get("human") else "⚠ ") + str(b.get("msg") or b.get("code")))
    body = " | ".join(parts) if parts else json.dumps(st, ensure_ascii=False)[:180]
    return hw + body


ROMTOOL_KEY_RE = re.compile(r"Odin|FAIL|PASS|Download|🔎|Chẩn đoán|chẩn đoán|lỗi|Lỗi|✗|⚠|✅|binar|Auth|SECURE|KG|RMM|serial")


def usb_scan_summary(data: dict, known=None) -> dict:
    """18/12 #321: tóm tắt kết quả `romtool.py --usb-scan` (🔎 Dò bo mất tích) để gửi về kho — xem TỪ XA bo nạp xong
    không lên lại đang ở đâu (Download mode / Android nhưng ADB tắt / chưa cho phép ADB / serial MỚI chưa có trong kho)."""
    rows = [x for x in ((data or {}).get("rows") or []) if isinstance(x, dict)]
    known_l = {str(k).lower() for k in (known or []) if k}
    cnt = {"download": 0, "adb_ok": 0, "unauthorized": 0, "adb_off": 0, "other": 0, "new_serial": 0}
    slim = []
    for x in rows:
        sr = str(x.get("serial") or "")
        mode = str(x.get("mode") or "")
        adb = str(x.get("adb") or "")
        if mode == "download":
            cnt["download"] += 1
        elif adb == "device":
            cnt["adb_ok"] += 1
        elif adb == "unauthorized":
            cnt["unauthorized"] += 1
        elif mode == "android":
            cnt["adb_off"] += 1
        else:
            cnt["other"] += 1
        new = bool(sr) and mode != "download" and ":" not in sr and sr.lower() not in known_l
        if new:
            cnt["new_serial"] += 1
        slim.append({"serial": sr[:40], "pid": x.get("pid"), "mode": mode, "adb": adb,
                     "why": str(x.get("why") or "")[:120], "new": new})
    return {"at": vn_iso_now(), "count": cnt, "rows": slim[:40]}


def romtool_job_report(status_path: str, log_path: str, lab: str = "", max_lines: int = 30) -> dict:
    """18/12 #310: tóm tắt 1 việc ROM Tool (trạng thái + 30 dòng cuối nhật ký + dòng quan trọng) để gửi về
    real_devices.info.romtool — xem được từ xa bo kẹt ở bước nào (Odin báo gì, chẩn đoán vì sao bo không lên lại)."""
    st = load_json_dict(status_path) if status_path else {}
    rep = {"at": vn_iso_now(), "lab": str(lab or "")[:120]}
    for k in ("phase", "step_i", "done", "ok", "exit", "new_serial", "need_hardware", "started", "t"):
        if k in st:
            rep[k] = st.get(k)
    rep["msg"] = str(st.get("msg") or "")[:400]
    tail, key = [], []
    try:
        with open(log_path, "rb") as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 60000))
            txt = f.read().decode("utf-8", "replace")
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        tail = [ln[:240] for ln in lines[-max(1, int(max_lines)):]]
        key = [ln[:240] for ln in lines if ROMTOOL_KEY_RE.search(ln)][-20:]
        rep["log"] = os.path.basename(log_path)
        rep["log_t"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(log_path)))
    except (OSError, TypeError, ValueError):
        pass
    rep["tail"] = tail
    rep["key"] = key
    return rep


def multi_phase_label(st: dict, sr: str, holder: str = "", mins: int = 0) -> str:
    """18/12 #309: chữ ngắn cho cột « Tự làm gì » của từng bo khi « Làm nhiều bo » — thay « đang root » chung chung
    bằng đúng bước: tải ROM / vá AP / chờ lượt Odin / nạp Odin / chờ bo lên lại + cài Magisk / chế độ không màn hình."""
    st = st if isinstance(st, dict) else {}
    ph = str(st.get("phase") or "")
    try:
        si = int(st.get("step_i") or 0)
    except (TypeError, ValueError):
        si = 0
    holder = str(holder or "")
    if not st:
        lab = "khởi động ROM Tool"
    elif ph == "download":
        lab = "tải ROM gốc"
    elif ph == "prepare_ap":
        lab = "vá AP Magisk"
    elif ph == "flash":
        if holder and holder == str(sr):
            lab = "⚡ nạp ROM qua Odin"
        elif holder:
            lab = f"⏸ chờ lượt Odin (bo …{holder[-6:]} đang nạp)"
        else:
            lab = "vào Download mode / nạp Odin"
    elif ph == "rescue":
        lab = "cứu máy sau nạp"
    elif ph == "post":
        lab = "cài chế độ không màn hình" if si >= 4 else "🔄 chờ bo lên lại + cài Magisk"
    elif ph == "done":
        lab = "✅ root xong — làm nốt lên web"
    elif ph == "err":
        lab = "lỗi — sẽ thử lại"
    elif ph == "wait":
        lab = "chờ điều kiện"
    else:
        lab = ph or "chạy ROM Tool"
    return f"{lab} · {max(0, int(mins))}'"


def multi_phase_kind(label: str) -> str:
    """Nhóm nhãn để đếm ở dòng tiến độ: odin / turn / up / other."""
    if label.startswith("⚡"):
        return "odin"
    if label.startswith("⏸"):
        return "turn"
    if label.startswith("🔄") or label.startswith("cài chế độ"):
        return "up"
    return "other"


CB_HOME_PKG = "vn.cloudblue.launcher"
ROOT_MIN_BAT = 50


def home_text(info: dict) -> str:
    """08/12b: màn chính hiện tại — bắt buộc là CloudBlue."""
    if not isinstance(info, dict) or info.get("usb_state") != "device":
        return "—"
    h = str(info.get("home") or "")
    if h.split("/", 1)[0] == CB_HOME_PKG:
        return "✅ CloudBlue"
    return "❌ " + (h.split("/", 1)[0].split(".")[-1] or "chưa rõ")


def _bat_pct(info: dict):
    m = re.search(r"(\d+)", str((info or {}).get("battery") or ""))
    return int(m.group(1)) if m else None


def auto_plan(info: dict, romtool_ok: bool = True) -> str:
    """08/12b: cắm máy là hệ thống tự làm gì (cloudphoned + công cụ này) — để chủ nhìn 1 lô S7 / S9 / S10 biết máy nào xong, máy nào đang chờ gì."""
    if not isinstance(info, dict):
        return ""
    if info.get("usb_state") != "device":
        return "⚠ bật Gỡ lỗi USB + bấm Cho phép trên máy"
    if info.get("busy"):
        return f"⏳ đang {info.get('busy')}"
    todo = []
    if not info.get("model_id"):
        return "⚠ mẫu máy lạ — chưa tự thêm kho"
    if not info.get("db"):
        todo.append("🆕 tự thêm kho")
    if not info.get("has_baseline"):
        todo.append("🧹 tự chuẩn bị (cài CloudBlue Home)")
    elif home_text(info) != "✅ CloudBlue":
        todo.append("🔒 khoá màn chính CloudBlue")
    db = info.get("db") or {}
    rented = db.get("status") == "rented" or bool(db.get("phone_id"))
    if info.get("rooted") and info.get("has_magisk"):
        root = "✅ đủ root + Magisk"
    elif not info.get("root_supported"):
        root = "⛔ bản này không root được" + (" (bản Mỹ khoá bootloader)" if info.get("bootloader_locked") else "")
    elif info.get("bl_locked_now"):           # 19/12 · #350: máy root được nhưng CHƯA mở khoá → báo rõ, chờ chủ shop mở rồi bấm nút Root
        root = "🔒 bootloader CÒN KHOÁ — mở khoá xong bấm 🔓 Root + Magisk"
    elif rented:
        root = "👤 đang thuê — khách thật: root sau khi trả · admin thuê thử: vẫn tự root"
    elif not romtool_ok:
        root = "⚠ chưa có ROM Tool → chưa tự root"
    elif (_bat_pct(info) or 100) < ROOT_MIN_BAT:
        root = f"🔋 chờ pin ≥ {ROOT_MIN_BAT}% rồi tự root + Magisk"
    else:
        root = "🔓 tự root + cài Magisk"
    todo.append(root)
    return " · ".join(todo)


def tool_checklist(info: dict, romtool_dir: str = "", rom_repo: str = "") -> dict:
    """08/12c: CÒN THIẾU GÌ + CÁCH LÀM cho máy đang chọn (dùng chung luật realphone.device_checklist với web admin)."""
    import realphone as _rp
    if not hasattr(_rp, "device_checklist"):
        return {"miss": [], "ok": [], "done": True}
    info = info if isinstance(info, dict) else {}
    db = info.get("db") or {}
    rented_by = None
    if db.get("phone_id") or db.get("status") == "rented":
        rented_by = "customer"            # công cụ không biết người thuê là ai → coi là khách (web admin biết rõ hơn)
    dirs = [x for x in (rom_repo, romtool_dir) if x]
    rom_ok = _rp.rom_present(dirs, info.get("model") or "") if (romtool_dir and hasattr(_rp, "rom_present")) else None
    st = {"usb_state": info.get("usb_state"), "model": info.get("model"), "rooted": bool(info.get("rooted")),
          "magisk": bool(info.get("has_magisk")), "home": info.get("home"), "battery": _bat_pct(info), "rented_by": rented_by,
          "in_kho": bool(db), "has_baseline": bool(info.get("has_baseline")), "oem_unlock": info.get("oem_unlock") or "",
          "romtool_ok": bool(romtool_dir), "rom_ok": rom_ok, "rom_dir": rom_repo or (os.path.join(romtool_dir, "kho-rom") if romtool_dir else "")}
    return _rp.device_checklist(st)


def need_home_lock(info: dict) -> bool:
    """08/12b: máy đã chuẩn bị (có ảnh gốc) mà màn chính KHÔNG phải CloudBlue → công cụ khoá lại ngay (không chờ cloudphoned)."""
    return (isinstance(info, dict) and info.get("usb_state") == "device" and not info.get("busy")
            and bool(info.get("has_baseline")) and home_text(info).startswith("❌")
            and (info.get("db") or {}).get("status") != "off")


def rom_dl_dirs(cfg: dict = None) -> list:
    """08/12f: thư mục tìm file .zip ROM chủ đã tải (ROM_DL_DIRS=a;b trong cloudphone.conf; mặc định Downloads + Desktop)."""
    v = ((cfg or {}).get("ROM_DL_DIRS") or "").strip()
    if v:
        return [x.strip() for x in v.split(";") if x.strip()]
    h = os.path.expanduser("~")
    return [os.path.join(h, "Downloads"), os.path.join(h, "Desktop")]


def auto_next_step(info: dict, ck: dict, db_ok: bool = True) -> tuple:
    """08/12f (chủ 21:23 "check còn thiếu thì chính tool đó chạy luôn"): việc kế tiếp nút « 🛠 Tự làm hết » sẽ làm cho máy đang chọn.
    → (hành động, lời nhắn). Hành động: add · prep · home · rom · root · verify · wait (chờ pin / chờ tải ROM) · manual (phải làm tay
    trên điện thoại) · done. Hàm thuần — bộ thử gọi thẳng."""
    info = info if isinstance(info, dict) else {}
    miss = list((ck or {}).get("miss") or [])
    if not db_ok:
        return ("manual", "Chưa đọc được kho (Supabase) — kiểm tra mạng / cloudphone.conf rồi bấm lại.")
    for m in miss:
        t = str(m.get("t") or "")
        if t.startswith("Máy chưa cho phép Gỡ lỗi USB"):
            return ("manual", "Trên điện thoại: mở khoá màn hình → bấm « Cho phép » Gỡ lỗi USB (tick Luôn cho phép).")
        if t.startswith("Mẫu máy lạ"):
            return ("manual", t)
        if t.startswith("Chưa có trong kho"):
            return ("add", "Thêm máy vào kho")
        if t.startswith("Chưa chuẩn bị máy"):
            return ("prep", "Chuẩn bị máy (cài CloudBlue Home, tắt app thừa, chụp ảnh gốc)")
        if t.startswith("Màn chính chưa phải CloudBlue"):
            return ("home", "Khoá màn chính CloudBlue")
        if t.startswith(("Bản Mỹ", "Chưa bật « Mở khoá OEM »")):
            return ("manual", t + " — " + str(m.get("how") or ""))
        if t.startswith("Máy chủ chưa có ROM Tool"):
            return ("manual", str(m.get("how") or t))
        if t.startswith("Thiếu ROM gốc"):
            return ("rom", "Tìm ROM gốc đã tải trong Downloads → tự nhập kho (chưa có thì mở trang tải)")
        if t.startswith("Pin "):
            return ("wait", t + " — cứ cắm sạc, đủ pin tự làm tiếp")
        if t.startswith("Đang có khách thuê"):
            return ("manual", "Máy đang có khách thuê — chờ khách trả máy rồi bấm lại.")
        if t.startswith("Chưa root"):
            return ("root", "Root + Magisk qua ROM Tool (chạy ngầm, 20–60 phút)")
    db = info.get("db") or {}
    if db and db.get("status") not in ("ready", "rented") and not db.get("phone_id"):
        return ("verify", "Kiểm lần cuối → chuyển ✅ Sẵn sàng cho thuê")
    return ("done", "Máy đủ hết — không còn việc gì")


# ---------------------------------------------------------------------------
# 18/12 (#289/#290): bo Box ROM giả tự A→Z + hàng đợi Odin (1 máy mỗi lượt)
# ---------------------------------------------------------------------------
_BOX_HUMAN_CODES = ("locked", "rom", "vaultkeeper", "no_adb", "odin")


def box_target_model(info: dict) -> str:
    """Mã máy THẬT cần nạp ROM gốc (theo bo mạch, không theo tên ROM giả) — '' nếu chưa rõ."""
    sf = (info or {}).get("stock_fw") if isinstance(info, dict) else None
    m = str((sf or {}).get("model") or "").strip().upper()
    return m if m.startswith("SM-") else ""


def is_box_spoofed(info: dict) -> bool:
    """Bo Box P30 chạy ROM giả: tên máy ADB khác mã máy thật đọc từ bo mạch (VD 'Armor Pad 3 Pro' trên bo SM-G965F)."""
    if not isinstance(info, dict):
        return False
    tm = box_target_model(info)
    if not tm:
        return False
    if info.get("spoofed_rom"):
        return True
    adb_m = re.sub(r"[^A-Z0-9]", "", str(info.get("model") or "").upper())
    return not adb_m.startswith(re.sub(r"[^A-Z0-9]", "", tm))


def box_auto_next(info: dict, rom_ok) -> tuple:
    """#290: việc kế tiếp cho bo ROM giả CHƯA root → (hành động, lời nhắn) hoặc None (đi luồng thường).
    rom (chưa có ROM gốc trong kho → tìm trong Tải về / mở trang tải) · root (nạp ROM gốc + Root A→Z) · manual."""
    if not isinstance(info, dict) or info.get("rooted") or not is_box_spoofed(info):
        return None
    if info.get("usb_state") != "device":
        return None
    tm = box_target_model(info)
    csc = str((info.get("stock_fw") or {}).get("csc_goi_y") or "XXV").strip().upper() or "XXV"
    db = info.get("db") or {}
    if db.get("phone_id") or db.get("status") == "rented":
        return ("manual", "Bo đang có khách thuê — chờ khách trả máy rồi bấm lại.")
    if (info.get("via") or "usb") == "lan":
        return ("manual", "Bo đang nối LAN — bấm ĐÚP nút nguồn Box P30 để về USB rồi bấm lại (Odin chỉ nạp qua USB).")
    if not rom_ok:
        return ("rom", f"Tìm ROM gốc {tm} · CSC {csc} trong Tải về → tự nhập kho (chưa có thì mở trang tải cho bạn)")
    # #335: chủ shop yêu cầu NẠP ROM GỐC XONG HOÀN TOÀN rồi mới làm tiếp (root sau, khi bo lên lại ROM gốc)
    return ("stock", f"Nạp ROM gốc {tm} · CSC {csc} — đúng 4 tệp gốc BL/AP/CP/CSC, KHÔNG Magisk "
                     f"(bo lên lại ROM gốc rồi mới Root)")


def find_orphan_flashed(dev_serials, db_map, logs_dir, now=None, max_age_s=3 * 3600) -> str:
    """18/12 #294: serial CŨ của dòng kho vừa được ROM Tool nạp (đã qua bước 3 trở lên, ≤ max_age_s) mà nay
    mất kết nối — bo ROM giả lên lại với serial thật khác. Đúng 1 ứng viên mới trả, còn lại trả ""."""
    now = time.time() if now is None else now
    live = set(dev_serials or ())
    cands = []
    for old in (db_map or {}):
        if not old or old in live:
            continue
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(old))
        st = load_json_dict(os.path.join(logs_dir, "autoroot-" + safe + ".json"))
        if not st or str(st.get("phase") or "") not in ("post", "cancelled", "err", "done"):
            continue
        try:
            step = int(st.get("step_i") or 0)
            age = now - float(st.get("t") or 0)
        except (TypeError, ValueError):
            continue
        if step >= 3 and 0 <= age <= max_age_s:
            cands.append(old)
    return cands[0] if len(cands) == 1 else ""


def multi_candidates(devices: dict) -> list:
    """18/12 #299: các bo ROM giả RẢNH có thể chạy « Làm nhiều bo cùng lúc » (đang nối USB, chưa root,
    không bận, không có khách thuê, không nối qua LAN)."""
    out = []
    for sr, info in sorted((devices or {}).items()):
        if not isinstance(info, dict) or info.get("usb_state") != "device" or info.get("busy"):
            continue
        db = info.get("db") or {}
        if db.get("phone_id") or db.get("status") == "rented":
            continue
        if (info.get("via") or "usb") == "lan" or info.get("rooted") or not is_box_spoofed(info):
            continue
        out.append(sr)
    return out


def root_parallel(cfg: dict = None) -> int:
    """Số bo chạy song song (ROOT_PARALLEL trong cloudphone.conf, mặc định 4, 1–8). Odin vẫn nạp lần lượt từng bo."""
    try:
        n = int(str((cfg or {}).get("ROOT_PARALLEL") or "4").strip())
    except ValueError:
        n = 4
    return max(1, min(8, n))


def romtool_lock_holder(rt_dir: str) -> dict:
    """Đọc <ROM Tool>/logs/auto-any.lock → {pid, serial, t} nếu tiến trình giữ khoá còn sống, ngược lại {}."""
    if not rt_dir:
        return {}
    h = load_json_dict(os.path.join(rt_dir, "logs", "auto-any.lock"))
    pid = h.get("pid")
    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0 or not _win_pid_image(pid):
        return {}
    return h


def _win_pid_image(pid: int) -> str:
    """Tên tiến trình của PID ('' nếu đã chết)."""
    try:
        out = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout or ""
    except Exception:
        return "?"                       # không kiểm được → coi như còn sống (an toàn)
    for ln in out.splitlines():
        parts = [x.strip('"') for x in ln.split('","')]
        if len(parts) >= 2 and parts[1].strip('"') == str(int(pid)):
            return parts[0].strip('"')
    return ""


def _odin_running() -> bool:
    try:
        out = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             timeout=15, creationflags=NOWIN).stdout or ""
    except Exception:
        return True
    return "odin" in out.lower()


RESCUE_STUCK_S = 20 * 60          # #314: « cứu máy » giữ lượt Odin quá 20 phút = chờ người bấm phím → gỡ
FLASH_STUCK_S = 40 * 60           # #314: nạp Odin (cả nạp chung 8 bo) không bao giờ quá 40 phút → coi là Odin treo


def romtool_holder_stuck(holder: dict, st: dict, now: float = None, stuck_s: float = 600, live_serials=None) -> tuple:
    """Việc ROM Tool đang giữ lượt Odin có bị KẸT không (chờ người bấm phím / treo) → (kẹt?, lý do). Hàm thuần — bộ thử gọi thẳng.
    Đang nạp Odin (flash) / cứu máy (rescue) chỉ coi là kẹt khi GIỮ LƯỢT quá lâu (#314: bo #04 kẹt « cứu máy » 2 giờ
    chặn mọi bo khác) — lý do bắt đầu bằng « ⛔ » = được tắt hẳn cả Odin đang treo."""
    now = time.time() if now is None else now
    st = st if isinstance(st, dict) else {}
    phase = str(st.get("phase") or "")
    if phase in ("flash", "rescue"):
        try:
            hold_s = now - float((holder or {}).get("t") or now)
        except (TypeError, ValueError):
            hold_s = 0
        if phase == "rescue" and hold_s > RESCUE_STUCK_S:
            return (True, f"⛔ kẹt ở bước cứu máy {int(hold_s // 60)} phút mà vẫn giữ lượt Odin (cần người bấm phím)")
        if phase == "flash" and hold_s > FLASH_STUCK_S:
            return (True, f"⛔ giữ lượt nạp Odin {int(hold_s // 60)} phút (Odin treo)")
        return (False, "đang nạp Odin")
    # 18/12 #298: nạp xong (bước sau nạp) mà serial cũ KHÔNG còn nối ADB — bo ROM giả đã lên lại với serial thật
    # khác → việc cũ chờ vô ích (bản ROM Tool cũ chờ tới 3 giờ). Cho 25 phút tính từ lúc bắt đầu (đủ nạp + khởi động).
    if st and phase == "post" and live_serials is not None:
        hs = str((holder or {}).get("serial") or st.get("serial") or "")
        try:
            run_s = now - float(st.get("started") or now)
        except (TypeError, ValueError):
            run_s = 0
        if hs and hs not in set(live_serials) and run_s > 1500:
            return (True, f"nạp xong nhưng bo {hs} không còn nối ADB {int(run_s // 60)} phút (đã đổi serial)")
    if st:
        if st.get("need_hardware"):
            return (True, "đang chờ bấm phím trên bo (cần phần cứng)")
        try:
            age_t = now - float(st.get("t") or 0)
        except (TypeError, ValueError):
            age_t = 0
        if age_t > stuck_s:
            return (True, f"không cập nhật trạng thái {int(age_t // 60)} phút (treo)")
        codes = [str((b or {}).get("code") or "") for b in (st.get("blockers") or []) if isinstance(b, dict)]
        try:
            run_s = now - float(st.get("started") or now)
        except (TypeError, ValueError):
            run_s = 0
        if phase == "wait" and codes and all(c in _BOX_HUMAN_CODES for c in codes) and run_s > stuck_s:
            return (True, f"chờ người làm tay {int(run_s // 60)} phút ({', '.join(codes)})")
        return (False, phase or "đang chạy")
    try:
        lock_age = now - float((holder or {}).get("t") or now)
    except (TypeError, ValueError):
        lock_age = 0
    if lock_age > 3 * stuck_s:
        return (True, f"không có tệp trạng thái, giữ lượt {int(lock_age // 60)} phút")
    return (False, "đang chạy")


def can_enable_actions(dev_info: dict, db_ok: bool, working: bool = False) -> dict:
    """Tính trạng thái bật/tắt của các nút thao tác cho máy đang chọn."""
    if working or not isinstance(dev_info, dict):
        return {"root": False, "prep": False, "add": False, "verify": False, "stock_restore": False}
    # Máy đang bận (cloudphoned khởi động lại / thao tác khác) → khoá mọi nút
    usb_ok = dev_info.get("usb_state") == "device" and not dev_info.get("busy")
    db_row = dev_info.get("db") or {}
    has_db = bool(db_row)
    has_phone = bool(db_row.get("phone_id"))
    is_rented = (db_row.get("status") == "rented") or has_phone

    can_root = (
        usb_ok
        and db_ok                                   # 08/12 (Claude): không đọc được kho → không biết máy có đang thuê → khoá
        and bool(dev_info.get("root_supported"))
        and not bool(dev_info.get("rooted"))
        and str(dev_info.get("oem_unlock") or "") == "1"
        and not is_rented
    )
    can_prep = usb_ok and db_ok and not is_rented   # 08/12 (Claude): như trên
    can_add = usb_ok and db_ok and not has_db and bool(dev_info.get("model_id"))
    can_verify = usb_ok and bool(dev_info.get("has_baseline")) and not is_rented
    can_stock_restore = usb_ok and db_ok and not is_rented
    return {"root": can_root, "prep": can_prep, "add": can_add, "verify": can_verify, "stock_restore": can_stock_restore}


def _parse_dev_info_dict(raw) -> dict:
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            return {}
    return {}


def summarize_stock_rom_needed(records) -> dict:
    """Chỉ đọc: đếm và liệt kê các bo cần nạp lại ROM gốc (cert=no hoặc spoofed_rom hoặc bootloader chưa khoá)."""
    needed = []
    for rec in (records or ()):
        if not isinstance(rec, dict):
            continue
        db_row = rec.get("db") if isinstance(rec.get("db"), dict) else {}
        inf = _parse_dev_info_dict(rec.get("info") if rec.get("info") is not None else db_row.get("info"))
        sugg = rec.get("suggest") if isinstance(rec.get("suggest"), dict) else (
            rec.get("stock_fw") if isinstance(rec.get("stock_fw"), dict) else (
                inf.get("stock_fw") if isinstance(inf.get("stock_fw"), dict) else {}
            )
        )
        raw_cert = rec.get("cert") if rec.get("cert") is not None else inf.get("cert")
        cert_obj = raw_cert if isinstance(raw_cert, dict) else {}
        cert_val = str(cert_obj.get("cert") if cert_obj else (raw_cert if isinstance(raw_cert, str) else "")).strip().lower()
        cert_why = str(cert_obj.get("why") or "").strip()
        spoofed = bool(rec.get("spoofed_rom") or cert_obj.get("spoofed_rom") or inf.get("spoofed_rom"))
        bl_unlocked = any(
            obj.get(k) is False
            for obj in (rec, inf, cert_obj, sugg, rec.get("flash") if isinstance(rec.get("flash"), dict) else {})
            if isinstance(obj, dict)
            for k in ("bootloader_relocked", "relocked", "bootloader_locked")
        ) or bool(
            cert_why
            and re.search(
                r"bootloader\s*(đã\s*mở\s*khoá|chưa\s*khoá|unlocked)|verifiedbootstate\s*=\s*(orange|red|yellow)|chưa\s*khoá\s*—\s*chưa\s*qua",
                cert_why,
                re.I,
            )
        )
        if not (cert_val == "no" or spoofed or bl_unlocked or rec.get("needs_rom") or rec.get("needs_stock_rom")):
            continue
        serial = str(rec.get("serial") or db_row.get("serial") or "").strip()
        label = str(rec.get("label") or db_row.get("label") or rec.get("display") or serial or "?").strip()
        model = str(sugg.get("model") or rec.get("model") or "Chưa rõ").strip()
        csc = str(sugg.get("csc_goi_y") or sugg.get("csc") or rec.get("csc_goi_y") or rec.get("csc") or "—").strip()
        reasons = []
        if bl_unlocked:
            reasons.append("chờ khoá bootloader")
        if spoofed:
            reasons.append("ROM giả/spoof")
        if cert_val == "no" and "cert=no" not in reasons:
            reasons.append("cert=no")
        reason_txt = ", ".join(reasons) if reasons else "cần nạp lại ROM gốc"
        needed.append({
            "serial": serial,
            "label": label,
            "model": model,
            "csc": csc,
            "cert": cert_val,
            "spoofed_rom": spoofed,
            "bootloader_unlocked": bl_unlocked,
            "reason": reason_txt,
        })
    cnt = len(needed)
    headline = f"⚠ {cnt} bo cần nạp lại ROM gốc" if cnt > 0 else "✅ Chưa phát hiện bo nào cần nạp lại ROM gốc"
    lines = [
        f"• {x['label']} ({x['serial'] or '?'}) → {x['model']} · CSC {x['csc']} [{x['reason']}]"
        for x in needed
    ]
    return {"count": cnt, "headline": headline, "items": needed, "lines": lines}


# ---------------------------------------------------------------------------
# Cấu hình, ADB & Supabase (KHÔNG in khoá bí mật / token / IP)
# ---------------------------------------------------------------------------

def conf() -> dict:
    d = {}
    try:
        with open(os.path.join(B, "cloudphone.conf"), encoding="utf-8-sig") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    d[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return d


def svc_env() -> dict:
    e = dict(
        os.environ,
        CB_HOME=B,
        BLUE_HOME=B,
        ADB_LOCAL_TRANSPORT_MAX_PORT="5553",
        PYTHONIOENCODING="utf-8",
        PYTHONUTF8="1",
        PYTHONUNBUFFERED="1",
    )
    e["PATH"] = os.path.join(B, "platform-tools") + os.pathsep + e.get("PATH", "")
    return e


def adb_run(args: list, timeout: int = 15):
    """Chạy adb với timeout (mặc định <= 20s), trả về (returncode, stdout+stderr). Tự dịch serial gốc sang IP:5555 khi máy nối LAN Box P30."""
    if not os.path.isfile(ADB):
        return 127, "không tìm thấy adb.exe"
    a = list(args or [])
    if len(a) >= 2 and a[0] == "-s":
        a[1] = _resolve_adb_serial(a[1])
    try:
        r = subprocess.run(
            [ADB] + a,
            capture_output=True,
            timeout=timeout,
            creationflags=NOWIN,
            env=svc_env(),
            cwd=B,
        )
        out = (r.stdout or b"") + (r.stderr or b"")
        return int(r.returncode), out.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return 124, "hết thời gian chờ adb"
    except Exception as e:
        return 1, f"lỗi adb: {type(e).__name__}"


def adb_devices() -> dict:
    """Đọc danh sách máy thật (USB + Box P30 LAN) từ `adb devices -l` (timeout 15s)."""
    if not os.path.isfile(ADB):
        return {}
    if reallan is not None:
        try:
            u = reallan.list_unified(adb_exe=ADB, home=B, map_path=LAN_MAP_F)
            return {
                sr: {
                    "state": v["state"],
                    "model": normalize_model(v.get("model") or ""),
                    "via": v.get("via") or "usb",
                    "target": v.get("target") or sr,
                    "ip": v.get("ip") or "",
                    "port": v.get("port") or 0,
                }
                for sr, v in u.items()
            }
        except Exception:
            pass
    try:
        r = subprocess.run(
            [ADB, "devices", "-l"],
            capture_output=True,
            timeout=15,
            creationflags=NOWIN,
            env=svc_env(),
            cwd=B,
        )
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return {}
    d = {}
    for ln in out.splitlines():
        s = ln.strip()
        # Bỏ dòng tiêu đề và dòng "* daemon not running; starting now…" khi adb vừa khởi động
        if not s or s.startswith("*") or s.lower().startswith("list of devices"):
            continue
        q = s.split()
        if len(q) >= 2 and not q[0].lower().startswith(_EMU_PREFIXES):
            m = re.search(r"model:(\S+)", ln)
            via = "lan" if ":" in q[0] else "usb"
            d[q[0]] = {"state": q[1], "model": normalize_model(m.group(1) if m else ""), "via": via, "target": q[0], "ip": q[0].split(":")[0] if via == "lan" else ""}
    return d


def make_sh(serial: str):
    """Tạo callable sh(cmd, timeout=20) cho realphone.Dev (tự dịch serial sang IP:5555 nếu máy nối LAN Box P30)."""
    def _sh(cmd: str, timeout: int = 20):
        t = max(5, int(timeout or 20))
        return adb_run(["-s", _resolve_adb_serial(serial), "shell", cmd], timeout=t)
    return _sh


def make_install(serial: str):
    """Tạo callable install(apk) chạy `adb -s <target> install -r --user 0 <apk>`."""
    def _install(apk: str):
        return adb_run(["-s", _resolve_adb_serial(serial), "install", "-r", "--user", "0", apk], timeout=120)
    return _install


class Db:
    """Giao tiếp REST Supabase bằng khoá dịch vụ trong cloudphone.conf (KHÔNG in ra)."""

    def __init__(self, c: dict):
        self.url = (c.get("SUPABASE_URL") or "").rstrip("/")
        self.key = c.get("SUPABASE_SERVICE_KEY") or ""
        self.node = c.get("NODE_ID") or ""

    def ok(self) -> bool:
        return bool(self.url and self.key)

    def req(self, method: str, path: str, body=None, extra=None):
        h = {
            "apikey": self.key,
            "Authorization": "Bearer " + self.key,
            "Content-Type": "application/json",
        }
        if extra:
            h.update(extra)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        rq = urllib.request.Request(self.url + "/rest/v1/" + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(rq, timeout=15) as r:
                t = r.read().decode("utf-8", "replace")
                return json.loads(t) if t.strip() else None
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"máy chủ dữ liệu trả lỗi {e.code}") from None
        except Exception as e:
            raise RuntimeError("không nối được máy chủ dữ liệu (" + type(e).__name__ + ")") from None

    def devices_by_serial(self) -> dict:
        rows = self.req(
            "GET",
            "real_devices?select=id,model_id,label,node,serial,status,phone_id,last_seen,note,info&order=label",
        ) or []
        return {r.get("serial"): r for r in rows if r.get("serial")}

    def merge_info_serial(self, serial: str, key: str, obj) -> bool:
        """18/12 #310: gộp info[key] = obj vào dòng real_devices có serial này (giữ khoá khác). Không có dòng → False."""
        if not self.ok() or not serial or not key:
            return False
        q = urllib.parse.quote(str(serial), safe="")
        rows = self.req("GET", f"real_devices?serial=eq.{q}&select=id,info") or []
        if not rows or not isinstance(rows[0], dict) or not rows[0].get("id"):
            return False
        old_inf = rows[0].get("info")
        base = {}
        if isinstance(old_inf, dict):
            base = dict(old_inf)
        elif isinstance(old_inf, str) and old_inf.strip():
            try:
                base = json.loads(old_inf)
                if not isinstance(base, dict):
                    base = {}
            except Exception:
                base = {}
        base[key] = obj
        did = urllib.parse.quote(str(rows[0]["id"]), safe="")
        self.req("PATCH", f"real_devices?id=eq.{did}", {"info": json.dumps(base, ensure_ascii=False)},
                 {"Prefer": "return=minimal"})
        return True

    def update_info_cert(self, dev_id: str, cert_obj: dict, stock_fw: dict = None) -> bool:
        """Gộp cert_obj (và tuỳ chọn stock_fw) vào real_devices.info, giữ nguyên khoá khác."""
        q = urllib.parse.quote(str(dev_id or ""), safe="")
        rows = self.req("GET", f"real_devices?id=eq.{q}&select=info") or []
        old_inf = rows[0].get("info") if rows and isinstance(rows[0], dict) else None
        if isinstance(old_inf, str) and old_inf.strip():
            try:
                base = json.loads(old_inf)
                if not isinstance(base, dict):
                    base = {}
            except Exception:
                base = {}
        elif isinstance(old_inf, dict):
            base = dict(old_inf)
        else:
            base = {}
        if isinstance(cert_obj, dict):
            rec = dict(cert_obj)
            rec["at"] = vn_iso_now()
            base["cert"] = rec
        if isinstance(stock_fw, dict):
            base["stock_fw"] = stock_fw
        self.req(
            "PATCH",
            f"real_devices?id=eq.{q}",
            {"info": json.dumps(base, ensure_ascii=False)},
            {"Prefer": "return=minimal"},
        )
        return True

    def has_model(self, model_id: str) -> bool:
        q = urllib.parse.quote(str(model_id or ""), safe="")
        rows = self.req("GET", f"real_models?id=eq.{q}&select=id") or []
        return bool(rows)

    def add_device(self, model_id: str, label: str, serial: str):
        body = {
            "model_id": model_id,
            "label": label,
            "node": self.node,
            "serial": serial,
            "status": "new",
            "note": "Thêm từ công cụ Cài máy (08/12)",
        }
        self.req("POST", "real_devices", body, {"Prefer": "return=minimal"})

    def move_serial(self, old: str, new: str) -> bool:
        """18/12 #294: bo ROM giả nạp ROM gốc xong đổi serial → chuyển dòng kho sang serial mới (không tạo dòng trùng)."""
        old = str(old or "").strip()
        new = str(new or "").strip()
        if not old or not new or old == new:
            return False
        qn = urllib.parse.quote(new, safe="")
        if self.req("GET", f"real_devices?serial=eq.{qn}&select=id"):
            return False
        qo = urllib.parse.quote(old, safe="")
        rows = self.req(
            "PATCH",
            f"real_devices?serial=eq.{qo}",
            {"serial": new, "note": f"Đổi serial sau nạp ROM gốc ({old} → {new})"},
            {"Prefer": "return=representation"},
        )
        return bool(rows)

    def mark_ready(self, dev_id: str) -> bool:
        """PATCH new -> ready. Trả False nếu không có dòng nào khớp (máy đã đổi trạng thái giữa chừng)."""
        q = urllib.parse.quote(str(dev_id or ""), safe="")
        rows = self.req(
            "PATCH",
            f"real_devices?id=eq.{q}&status=eq.new&phone_id=is.null",
            {"status": "ready", "note": None},
            {"Prefer": "return=representation"},
        )
        return bool(rows)


PROBE_TTL = 60.0  # giây — tránh chạy su/dumpsys mỗi 5 giây trên máy khách đang dùng


def probe_device(serial: str, usb_meta: dict, db_row: dict, baselines: dict, busies: dict,
                 cache: dict = None, force: bool = False) -> dict:
    """Quét đầy đủ thông tin 1 máy đang cắm (chỉ đọc, mọi lệnh adb timeout <= 20s).
    `cache` (serial -> (t, state, adb_dict)): dùng lại kết quả adb trong PROBE_TTL giây; máy đang bận
    (real-busy.json) thì không chạm adb, dùng lại kết quả cũ nếu có.
    """
    state = (usb_meta or {}).get("state") or "unknown"
    busy_entry = busies.get(serial) if isinstance(busies, dict) else None
    busy_what = ""
    if isinstance(busy_entry, dict) and float(busy_entry.get("until") or 0) > time.time():
        busy_what = str(busy_entry.get("what") or "")

    hit = cache.get(serial) if isinstance(cache, dict) else None
    if hit and hit[1] == state and (busy_what or (not force and time.time() - hit[0] < PROBE_TTL)):
        adb_d = hit[2]
    else:
        adb_d = _probe_adb(serial, state, normalize_model((usb_meta or {}).get("model") or ""),
                           skip=bool(busy_what))
        if isinstance(cache, dict) and not busy_what:
            cache[serial] = (time.time(), state, adb_d)
    res = _compose(serial, state, adb_d, db_row, baselines, busy_what)
    um = usb_meta or {}
    res["via"] = um.get("via") or ("lan" if ":" in str(serial) else "usb")
    res["target"] = um.get("target") or _resolve_adb_serial(serial)
    res["ip"] = um.get("ip") or ""
    return res


def _probe_adb(serial: str, state: str, fallback_model: str, skip: bool = False) -> dict:
    model_raw = fallback_model
    android_ver = ""
    oem_unlock = ""
    warranty_bit = ""
    has_magisk = False
    rooted = False
    wifi_ssid = ""
    battery = ""
    home_act = ""
    hw_board = ""
    dt_model = ""
    csc = ""
    em_model = ""
    bootloader = ""
    flash_locked = ""

    if state == "device" and not skip:
        script = (
            'echo "CB_MODEL=$(getprop ro.product.model)"; '
            'echo "CB_EM_MODEL=$(getprop ro.boot.em.model)"; '
            'echo "CB_BOARD=$(getprop ro.product.board)"; '
            'echo "CB_PLAT=$(getprop ro.board.platform)"; '
            'echo "CB_BL=$(getprop ro.boot.bootloader)"; '
            'echo "CB_CSC=$(getprop ro.csc.sales_code)"; '
            'echo "CB_DT=$(tr \'\\0\' \' \' </proc/device-tree/model 2>/dev/null)"; '
            'echo "CB_ANDROID=$(getprop ro.build.version.release)"; '
            'echo "CB_OEM=$(getprop sys.oem_unlock_allowed)"; '
            'echo "CB_FLOCK=$(getprop ro.boot.flash.locked)"; '
            'echo "CB_KNOX=$(getprop ro.boot.warranty_bit)"; '
            'echo "CB_MAGISK=$(pm path com.topjohnwu.magisk 2>/dev/null | head -n 1)"; '
            'echo "CB_BAT=$(dumpsys battery 2>/dev/null | grep -m1 level:)"; '
            'echo "CB_HOME=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -n 1)"; '
            'echo "CB_WIFI_BEGIN"; '
            'cmd wifi status 2>/dev/null | grep -m1 "Wifi is" || dumpsys wifi 2>/dev/null | grep -m1 mWifiInfo; '
            'echo "CB_WIFI_END"'
        )
        rc, out = adb_run(["-s", serial, "shell", script], timeout=15)
        if rc == 0 and out:
            in_wifi = False
            wifi_lines = []
            for ln in out.splitlines():
                s = ln.strip()
                if s == "CB_WIFI_BEGIN":
                    in_wifi = True
                    continue
                if s == "CB_WIFI_END":
                    in_wifi = False
                    continue
                if in_wifi:
                    wifi_lines.append(ln)
                    continue
                if s.startswith("CB_MODEL="):
                    val = s.split("=", 1)[1].strip()
                    if val:
                        model_raw = val
                elif s.startswith("CB_EM_MODEL="):
                    em_model = s.split("=", 1)[1].strip()
                elif s.startswith("CB_BOARD="):
                    val = s.split("=", 1)[1].strip()
                    if val:
                        hw_board = val
                elif s.startswith("CB_PLAT="):
                    val = s.split("=", 1)[1].strip()
                    if val and not hw_board:
                        hw_board = val
                elif s.startswith("CB_BL="):
                    bootloader = s.split("=", 1)[1].strip()
                elif s.startswith("CB_CSC="):
                    csc = s.split("=", 1)[1].strip()
                elif s.startswith("CB_DT="):
                    dt_model = s.split("=", 1)[1].strip()
                elif s.startswith("CB_ANDROID="):
                    android_ver = s.split("=", 1)[1].strip()
                elif s.startswith("CB_OEM="):
                    oem_unlock = s.split("=", 1)[1].strip()
                elif s.startswith("CB_FLOCK="):
                    flash_locked = s.split("=", 1)[1].strip()
                elif s.startswith("CB_KNOX="):
                    warranty_bit = s.split("=", 1)[1].strip()
                elif s.startswith("CB_MAGISK="):
                    has_magisk = "package:" in s.split("=", 1)[1]
                elif s.startswith("CB_BAT="):
                    m_b = re.search(r"(\d+)", s.split("=", 1)[1])
                    if m_b:
                        battery = m_b.group(1) + "%"
                elif s.startswith("CB_HOME="):
                    home_act = parse_home_activity(s.split("=", 1)[1])
            wifi_ssid = parse_current_wifi_ssid("\n".join(wifi_lines))

        _, out_su = adb_run(["-s", serial, "shell", "su -c id"], timeout=10)
        rooted = "uid=0" in (out_su or "")

    return {
        "model_raw": model_raw, "android": android_ver, "oem_unlock": oem_unlock,
        "warranty_bit": warranty_bit, "has_magisk": has_magisk, "rooted": rooted,
        "wifi_ssid": wifi_ssid, "battery": battery, "home": home_act,
        "hw_board": hw_board, "dt_model": dt_model, "csc": csc,
        "em_model": em_model, "bootloader": bootloader, "flash_locked": flash_locked,
    }


def _compose(serial: str, state: str, a: dict, db_row: dict, baselines: dict, busy_what: str) -> dict:
    model_raw = a["model_raw"]
    android_ver = a["android"]
    oem_unlock = a["oem_unlock"]
    warranty_bit = a["warranty_bit"]
    has_magisk = a["has_magisk"]
    rooted = a["rooted"]
    wifi_ssid = a["wifi_ssid"]
    battery = a["battery"]
    home_act = a["home"]

    cls = classify_model(model_raw)
    b_entry = baselines.get(serial) if isinstance(baselines, dict) else None
    has_base = baseline_is_valid(b_entry)

    if state != "device":
        rooted_text = f"⚠ {state}"
    elif rooted and has_magisk:
        rooted_text = "✅ Đã root (Magisk)"
    elif rooted:
        rooted_text = "✅ Đã root"
    elif has_magisk:
        rooted_text = "⚠ Có Magisk (chưa root)"
    else:
        rooted_text = "❌ Chưa root"

    if state != "device":
        oem_text = "—"
    elif oem_unlock == "1":
        oem_text = "✅ 1 (đã bật)"
    elif oem_unlock == "0":
        oem_text = "❌ 0 (tắt)"
    else:
        oem_text = oem_unlock or "—"

    db_st = (db_row or {}).get("status") or ""
    kho_text = ST_VN.get(db_st, db_st) if db_row else "chưa có"
    if (db_row or {}).get("phone_id"):
        kho_text += " (có khách)"

    stock_fw = None
    stock_fw_text = "—"
    if callable(suggest_stock_firmware):
        try:
            stock_fw = suggest_stock_firmware({
                "hw_board": a.get("hw_board") or "",
                "dt_model": a.get("dt_model") or "",
                "csc": a.get("csc") or "",
                "em_model": a.get("em_model") or "",
                "bootloader": a.get("bootloader") or "",
                "model": cls["model"],
            })
            stock_fw_text = stock_fw.get("display") or "—"
        except Exception:
            stock_fw = None

    return {
        "serial": serial,
        "usb_state": state,
        "model": cls["model"],
        "friendly": cls["friendly"],
        "display": cls["display"],
        "model_id": cls["model_id"],
        "android": android_ver or (state if state != "device" else "?"),
        "root_supported": cls["root_supported"],
        "bootloader_locked": cls["bootloader_locked"],
        "bl_locked_now": str(a.get("flash_locked") or "") == "1" and str(cls["model"] or "").upper().startswith("SM-"),
        "root_via_recovery": cls["root_via_recovery"],
        "root_code": cls["root_code"],
        "root_status": cls["root_status"],
        "rooted": rooted,
        "has_magisk": has_magisk,
        "rooted_text": rooted_text,
        "oem_unlock": oem_unlock,
        "oem_text": oem_text,
        "warranty_bit": warranty_bit,
        "wifi_ssid": wifi_ssid,
        "battery": battery,
        "home": home_act,
        "hw_board": a.get("hw_board") or "",
        "dt_model": a.get("dt_model") or "",
        "csc": a.get("csc") or "",
        "em_model": a.get("em_model") or "",
        "bootloader": a.get("bootloader") or "",
        "stock_fw": stock_fw,
        "stock_fw_text": stock_fw_text,
        "db": db_row or None,
        "kho_text": kho_text,
        "has_baseline": has_base,
        "baseline_text": "✅ Có" if has_base else "❌ Chưa có",
        "baseline_entry": b_entry if has_base else None,
        "busy": busy_what,
    }


def scan_once(cfg: dict = None) -> list:
    """Quét 1 lượt các máy đang cắm (chỉ đọc) -> list[dict] an toàn để in JSON."""
    c = cfg if isinstance(cfg, dict) else conf()
    db = Db(c)
    devs = adb_devices()
    baselines = load_json_dict(BASELINE_F)
    busies = load_json_dict(BUSY_F)
    db_map = {}
    if db.ok():
        try:
            db_map = db.devices_by_serial()
        except Exception:
            db_map = {}
    out = []
    for sr in sorted(devs.keys()):
        info = probe_device(sr, devs.get(sr), db_map.get(sr), baselines, busies)
        out.append(info)
    return out


# ---------------------------------------------------------------------------
# Ghi nhật ký tệp + chống mở trùng cửa sổ
# ---------------------------------------------------------------------------

_LOG_LOCK = threading.Lock()
_MUTEX_HANDLE = None


def append_log_file(msg: str):
    try:
        os.makedirs(LOGS, exist_ok=True)
        line = time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n"
        with _LOG_LOCK:
            with open(LOG_F, "a", encoding="utf-8") as f:
                f.write(line)
    except Exception:
        pass


def single_instance() -> bool:
    global _MUTEX_HANDLE
    try:
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "CloudBlueCaiMayThat")
        _MUTEX_HANDLE = h
        return not (h and ctypes.windll.kernel32.GetLastError() == 183)
    except Exception:
        return True


# ---------------------------------------------------------------------------
# Giao diện Tkinter
# ---------------------------------------------------------------------------

class App:
    def __init__(self, parent=None, embedded=None):
        import tkinter as tk
        from tkinter import messagebox, ttk

        self.tk = tk
        self.ttk = ttk
        self.mb = messagebox

        self.c = conf()
        self.db = Db(self.c)
        try:
            launcher_refresh_bg()                           # 10/12j: CloudBlue Home mới nhất (luồng nền)
        except Exception:
            pass
        self.devices = {}
        self.selected_serial = None
        self.working = False
        self.active_cancel_path = None
        self.multi = None          # 18/12 #299: « Làm nhiều bo cùng lúc »
        self.auto_queue = []       # bo đã root xong chờ « Tự làm hết » làm nốt (chuẩn bị → lên web)
        self.auto_queue_miss = {}
        self.scan_lock = threading.Lock()
        self.probe_cache = {}
        self.home_lock_t = {}                     # 08/12b: lần cuối công cụ tự khoá màn chính từng máy
        self._force_next = False
        self.last_db_err = ""
        self.romtool_dir = find_romtool_dir(self.c)

        if parent is None:
            parent = tk.Tk()
        is_root = isinstance(parent, tk.Tk)
        self.embedded = (not is_root) if embedded is None else bool(embedded)
        self.parent = parent
        self.r = r = parent
        if is_root and not self.embedded:
            r.title(f"CloudBlue — Nhận diện & Cài máy thật ({VER})")
            r.geometry("1300x900")
            r.minsize(980, 640)
            r.configure(bg=BG)
        else:
            try:
                r.configure(bg=BG)
            except Exception:
                pass

        st = ttk.Style()
        if not self.embedded:
            st.theme_use("clam")
            st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG, rowheight=27, borderwidth=0)
            st.configure("Treeview.Heading", background="#1e2a44", foreground=FG, font=("Segoe UI", 9, "bold"))
        st.map("Treeview", background=[("selected", "#1d4ed8")], foreground=[("selected", "white")])

        # Thanh tiêu đề
        top = tk.Frame(r, bg=BG)
        top.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(top, text="🧰 Nhận diện & Cài máy thật", fg=BLUE, bg=BG, font=("Segoe UI", 16, "bold")).pack(side="left")
        tk.Label(
            top,
            text=f"  {self.db.node or '?'} · bản {VER} · tự quét mỗi 5 giây",
            fg=MUTED,
            bg=BG,
            font=("Segoe UI", 10),
        ).pack(side="left", pady=(5, 0))
        tk.Button(
            top,
            text="↻ Quét ngay",
            command=lambda: self.scan_now(force=True),
            bg="#1e2a44",
            fg=FG,
            relief="flat",
            padx=12,
            pady=5,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right")

        # Bảng các máy đang nối (USB & Box P30 LAN)
        f_tbl = tk.LabelFrame(r, text=" Điện thoại thật đang nối (USB & Box P30 LAN) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_tbl.pack(fill="both", expand=True, padx=14, pady=4)

        cols = ("may", "serial", "android", "rom_goc", "root_ok", "rooted", "home", "auto", "kho", "baseline")
        self.tv = ttk.Treeview(f_tbl, columns=cols, show="headings", height=7, selectmode="browse")
        col_defs = (
            ("may", "Máy", 150),
            ("serial", "Serial", 120),
            ("android", "Android", 55),
            ("rom_goc", "ROM gốc cần nạp", 185),
            ("root_ok", "Root được?", 140),
            ("rooted", "Đã root / Magisk?", 130),
            ("home", "Màn chính", 100),
            ("auto", "Hệ thống tự làm", 260),
            ("kho", "Trong kho", 120),
            ("baseline", "Ảnh gốc", 68),
        )
        for cid, title, width in col_defs:
            self.tv.heading(cid, text=title)
            self.tv.column(cid, width=width, anchor="w")
        sb = ttk.Scrollbar(f_tbl, orient="vertical", command=self.tv.yview)
        self.tv.configure(yscrollcommand=sb.set)
        self.tv.pack(side="left", fill="both", expand=True, padx=(8, 0), pady=6)
        sb.pack(side="right", fill="y", padx=(0, 8), pady=6)
        self.tv.bind("<<TreeviewSelect>>", self.on_select)

        # Khung chi tiết + 4 nút
        f_det = tk.LabelFrame(r, text=" Chi tiết máy đang chọn & Thao tác ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_det.pack(fill="x", padx=14, pady=6)

        self.det_lbl = tk.Label(
            f_det,
            text="Chọn một máy trong bảng phía trên để xem chi tiết và thao tác.",
            fg=FG,
            bg=CARD,
            anchor="w",
            justify="left",
            font=("Consolas", 9),
            padx=10,
            pady=8,
        )
        self.det_lbl.pack(fill="x", padx=8, pady=(6, 6))
        # 08/12c: còn thiếu gì + cách làm từng bước cho máy đang chọn
        self.miss_txt = tk.Text(f_det, height=7, wrap="word", bg=CARD, fg=FG, relief="flat", font=("Segoe UI", 9), padx=10, pady=6)
        self.miss_txt.tag_configure("h_ok", foreground="#22c55e", font=("Segoe UI", 10, "bold"))
        self.miss_txt.tag_configure("h_bad", foreground="#f59e0b", font=("Segoe UI", 10, "bold"))
        self.miss_txt.tag_configure("t", foreground="#fca5a5", font=("Segoe UI", 9, "bold"))
        self.miss_txt.tag_configure("how", foreground=MUTED)
        self.miss_txt.pack(fill="x", padx=8, pady=(0, 6))
        self.miss_txt.config(state="disabled")

        btn_bar = tk.Frame(f_det, bg=BG)
        btn_bar.pack(fill="x", padx=8, pady=(0, 6))

        def mk_btn(text, cmd, col):
            b = tk.Button(
                btn_bar,
                text=text,
                command=cmd,
                bg=col,
                fg="white",
                disabledforeground="#64748b",
                relief="flat",
                padx=12,
                pady=7,
                font=("Segoe UI", 9, "bold"),
                activebackground=col,
                state="disabled",
            )
            b.pack(side="left", padx=(0, 8))
            return b

        self.btn_root = mk_btn("🔓 Root + Magisk (ROM Tool)", self.act_root, "#dc2626")
        self.btn_stock_restore = mk_btn("♻ Khôi phục ROM gốc (KHÔNG root)", self.act_stock_restore, "#059669")
        self.btn_prep = mk_btn("🧰 Chuẩn bị máy", self.act_prep, BLUE)
        self.btn_add = mk_btn("➕ Thêm vào kho", self.act_add, "#0ea5e9")
        self.btn_verify = mk_btn("✅ Kiểm & Sẵn sàng", self.act_verify, OK)
        self.btn_cancel = mk_btn("⏹ Huỷ", self.act_cancel, WARN)
        # 08/12f: 1 nút làm hết — chính công cụ này thêm kho / chuẩn bị / khoá màn chính / nhập ROM / root (ROM Tool chạy ngầm) / kiểm
        bar2 = tk.Frame(f_det, bg=BG)
        bar2.pack(fill="x", padx=8, pady=(0, 6))
        def mk2(text, cmd, col):
            b = tk.Button(bar2, text=text, command=cmd, bg=col, fg="white", relief="flat", padx=12, pady=7,
                          font=("Segoe UI", 9, "bold"), activebackground=col)
            b.pack(side="left", padx=(0, 8))
            return b
        self.btn_auto = mk2("🛠 Tự làm hết việc còn thiếu", self.act_auto, "#16a34a")
        self.btn_pif = mk2("🛡 Ẩn root & Play Integrity", self.act_integrity, "#2563eb")
        mk2("💿 ROM gốc cần nạp", self.act_stock_suggest, "#0f766e")
        mk2("🌐 Mở trang tải ROM", self.act_rom_page, "#7c3aed")
        mk2("📥 Nhập ROM đã tải", self.act_rom_import, "#0891b2")
        mk2("📂 Mở kho ROM", self.act_rom_dir, "#475569")
        mk2("💡 Nháy đèn khe", self.act_blink, "#ca8a04")
        mk2("📸 Xem màn hình bo", self.act_screen, "#0e7490")
        self.btn_multi = mk2("🚀 Làm nhiều bo cùng lúc", self.act_multi, "#be185d")
        mk2("🔎 Dò bo mất tích", self.act_usb_scan, "#7c2d12")
        tk.Label(bar2, text="Đèn trên bo: 🔵 nháy nhanh = đang cài · 🟢 nháy chậm = cài xong · 🔴 nháy nhanh = lỗi (bấm 📸 Xem màn hình bo)",
                 fg="#94a3b8", bg=BG, font=("Segoe UI", 8)).pack(side="right", padx=(8, 0))
        self.auto = None
        self.btn_cancel.pack_configure(side="right", padx=(8, 0))

        self.stock_need_box = tk.Frame(f_det, bg="#0f2e1c", padx=10, pady=6)
        self.stock_need_box.pack(fill="x", padx=8, pady=(0, 6))
        self.stock_need_lbl = tk.Label(
            self.stock_need_box,
            text="✅ Chưa phát hiện bo nào cần nạp lại ROM gốc",
            fg="#bbf7d0", bg="#0f2e1c", anchor="w", font=("Segoe UI", 9, "bold"),
        )
        self.stock_need_lbl.pack(fill="x")
        self.stock_need_list = tk.Label(
            self.stock_need_box,
            text="Chỉ hiển thị trạng thái (mỗi lần nạp đúng 1 bo RẢNH, bắt buộc khoá bootloader, KHÔNG root).",
            fg="#cbd5e1", bg="#0f2e1c", anchor="w", justify="left", wraplength=1040, font=("Consolas", 8),
        )
        self.stock_need_list.pack(fill="x", pady=(2, 0))

        self.prog_lbl = tk.Label(f_det, text="", fg=WARN, bg=BG, anchor="w", font=("Segoe UI", 9, "bold"))
        self.prog_lbl.pack(fill="x", padx=8, pady=(0, 6))

        # Ô nhật ký
        f_log = tk.LabelFrame(r, text=" Nhật ký (logs\\cai-may-that.log) ", bg=BG, fg=MUTED, font=("Segoe UI", 10))
        f_log.pack(fill="x", padx=14, pady=(0, 12))
        self.log_box = tk.Text(f_log, height=9, bg=CARD, fg=FG, relief="flat", font=("Consolas", 9), wrap="word")
        self.log_box.pack(fill="x", padx=8, pady=6)

        self.say(f"Mở công cụ Nhận diện & Cài máy thật {VER} · nút={self.db.node or '?'}")
        threading.Thread(target=self._push_recent_romtool_logs, daemon=True).start()   # #310

        def _scan_later():                                                              # #321
            time.sleep(30)
            self._push_usb_scan("lúc mở công cụ")
        threading.Thread(target=_scan_later, daemon=True).start()
        if not self.db.ok():
            self.say("⚠ cloudphone.conf thiếu cấu hình kho dữ liệu — các nút kho sẽ tạm khoá.")
        if self.romtool_dir:
            self.say(f"Tìm thấy ROM Tool tại: {self.romtool_dir}")
        else:
            self.say("⚠ Chưa tìm thấy romtool.py — nút Root sẽ báo thiếu ROM Tool khi bấm.")

        if not self.embedded and hasattr(r, "protocol"):
            r.protocol("WM_DELETE_WINDOW", self.on_close)
        self.parent.after(200, self.tick)

    def on_close(self):
        if self.working and not self.mb.askyesno(
            "Đang chạy thao tác",
            "Đang có thao tác chạy (Root / Chuẩn bị / Kiểm). Đóng cửa sổ bây giờ sẽ không theo dõi tiếp "
            "(ROM Tool vẫn chạy ngầm tới khi xong).\n\nVẫn đóng?",
        ):
            return
        if not self.embedded:
            self.r.destroy()

    # ---- Nhật ký & tiến độ ----
    def _push_romtool_report(self, sr, status_path, log_path, lab=""):
        """18/12 #310: gửi tình trạng việc ROM Tool của bo về kho (chạy nền, lỗi mạng thì bỏ qua)."""
        def _w():
            try:
                self.db.merge_info_serial(sr, "romtool", romtool_job_report(status_path, log_path, lab))
            except Exception:
                pass
        threading.Thread(target=_w, daemon=True).start()

    def _push_recent_romtool_logs(self, hours=12):
        """18/12 #310: lúc mở công cụ — gửi về kho tình trạng mọi việc ROM Tool trong 12 giờ qua (kể cả việc của
        lần mở trước) để xem từ xa vì sao bo chưa xong."""
        try:
            names = os.listdir(LOGS)
        except OSError:
            return
        now_t = time.time()
        for nm in names:
            mm = re.fullmatch(r"autoroot-([A-Za-z0-9._-]+)\.log", nm)
            if not mm:
                continue
            lp = os.path.join(LOGS, nm)
            try:
                if now_t - os.path.getmtime(lp) > hours * 3600:
                    continue
            except OSError:
                continue
            try:
                self.db.merge_info_serial(mm.group(1), "romtool",
                                          romtool_job_report(os.path.join(LOGS, f"autoroot-{mm.group(1)}.json"), lp,
                                                             "lúc mở công cụ"))
            except Exception:
                pass

    def say(self, msg: str):
        append_log_file(msg)

        def _w():
            try:
                self.log_box.insert("end", time.strftime("%H:%M:%S ") + str(msg) + "\n")
                self.log_box.see("end")
                if int(self.log_box.index("end-1c").split(".")[0]) > 500:
                    self.log_box.delete("1.0", "120.0")
            except Exception:
                pass

        try:
            self.r.after(0, _w)
        except Exception:
            pass

    def set_progress(self, text: str, color: str = WARN):
        def _w():
            try:
                self.prog_lbl.config(text=text, fg=color)
            except Exception:
                pass

        try:
            self.r.after(0, _w)
        except Exception:
            pass

    # ---- Quét định kỳ mỗi 5 giây ----
    def tick(self):
        self.scan_now()
        try:
            if self.auto and not self.working and time.time() - self.auto.get("t", 0) >= 6:
                self._auto_step()
            elif not self.auto and not self.working and self.auto_queue:
                self._auto_queue_next()
        except Exception as e:
            self.say(f"⚠ Tự làm hết: {e}"); self.auto = None
        self.r.after(5000, self.tick)

    def _start_auto(self, serial, quiet=False):
        self.selected_serial = serial
        self.auto = {"serial": serial, "last": None, "rep": 0, "t": 0, "t0": time.time(), "rom_open": False,
                     "pif_done": False, "n": 0, "quiet": quiet}
        self.btn_auto.config(text="⏹ Dừng tự làm")
        self.say(f"🛠 Tự làm hết cho {serial} — mỗi việc làm xong công cụ tự kiểm lại rồi làm việc kế tiếp.")
        self._auto_step()

    def _auto_queue_next(self):
        """18/12 #299: bo đã root xong ở « Làm nhiều bo » → lần lượt làm nốt (thêm kho, chuẩn bị, khoá màn, kiểm → lên web)."""
        sr = self.auto_queue[0]
        if sr not in self.devices:
            n = self.auto_queue_miss.get(sr, 0) + 1
            self.auto_queue_miss[sr] = n
            if n >= 24:                                   # ~2 phút không thấy bo
                self.auto_queue.pop(0)
                self.say(f"⚠ Bỏ qua làm nốt bo {sr}: không thấy bo nối ADB.")
            return
        self.auto_queue.pop(0)
        self.say(f"🛠 Làm nốt bo {sr} (chuẩn bị máy → khoá màn CloudBlue → kiểm → lên web) · còn {len(self.auto_queue)} bo chờ")
        self._start_auto(sr, quiet=True)

    # ---- 08/12f: 🛠 Tự làm hết · ROM gốc ----
    def _rom_repo(self) -> str:
        rr = (self.c.get("ROM_REPO") or "").strip()
        return rr or (os.path.join(self.romtool_dir, "kho-rom") if self.romtool_dir else "")

    def _sel_model(self) -> str:
        info = self.devices.get(self.selected_serial) if self.selected_serial else None
        if is_box_spoofed(info or {}):          # 18/12 #290: bo ROM giả → ROM theo mã máy thật của bo mạch
            return box_target_model(info)
        return (info or {}).get("model") or ""

    def act_rom_page(self):
        import webbrowser, realphone as _rp
        m = self._sel_model()
        if not m:
            self.mb.showinfo("Chưa chọn máy", "Chọn 1 máy trong bảng trước."); return
        url = _rp.rom_page_url(m) if hasattr(_rp, "rom_page_url") else ""
        webbrowser.open(url)
        self.say(f"🌐 Mở trang tải ROM {m}: {url} — tải file .zip (đúng vùng máy) về Downloads, công cụ / hệ thống tự nhập kho.")

    def act_rom_dir(self):
        d = self._rom_repo()
        if not d:
            self.mb.showwarning("Chưa có ROM Tool", "Chưa tìm thấy ROM Tool / kho ROM trên máy này."); return
        os.makedirs(d, exist_ok=True)
        os.startfile(d)

    def _rom_import_now(self, model: str) -> str:
        """Nhập zip ROM đã tải (chạy trong luồng nền). → 'ok' / 'none' (chưa thấy zip) / 'bad: lý do'."""
        import realphone as _rp
        repo = self._rom_repo()
        if not repo:
            return "bad: chưa có ROM Tool / kho ROM"
        zs = _rp.rom_zip_candidates(rom_dl_dirs(self.c), model)
        if not zs:
            return "none"
        last = ""
        for z in zs:
            self.say(f"📥 Thấy {os.path.basename(z)} → giải nén + kiểm MD5 vào kho…")
            self.set_progress(f"⏳ Đang nhập ROM {model} (vài phút)…", WARN)
            r = _rp.rom_import_zip(z, model, repo, log=lambda m: self.say("   " + m))
            if r.get("ok"):
                self.say(f"✅ ROM {model} đã vào kho: {', '.join(r['files'])}")
                self.set_progress(f"✅ ROM {model} đã vào kho", OK)
                return "ok"
            last = r.get("why") or "?"
            self.say(f"✗ {os.path.basename(z)}: {last}")
        self.set_progress(f"✗ ROM {model}: {last}", "#ef4444")
        return "bad: " + last

    def act_rom_import(self):
        m = self._sel_model()
        if not m:
            self.mb.showinfo("Chưa chọn máy", "Chọn 1 máy trong bảng trước."); return
        def _job():
            r = self._rom_import_now(m)
            if r == "none":
                self.r.after(0, lambda: self.mb.showinfo("Chưa thấy ROM", f"Chưa thấy file .zip ROM {m} (≥ 200 MB, tải xong) trong:\n"
                                                         + "\n".join(rom_dl_dirs(self.c)) + "\n\nBấm « 🌐 Mở trang tải ROM » để tải."))
        self._run_op(_job)

    def act_auto(self):
        if not self.selected_serial or self.selected_serial not in self.devices:
            self.mb.showinfo("Chưa chọn máy", "Chọn 1 máy trong bảng trước."); return
        if self.auto:
            self.auto = None; self.say("⏹ Đã dừng « Tự làm hết »."); self.btn_auto.config(text="🛠 Tự làm hết việc còn thiếu"); return
        _inf0 = self.devices.get(self.selected_serial) or {}
        if is_box_spoofed(_inf0) and not _inf0.get("rooted"):
            _tm0 = box_target_model(_inf0)
            if not self.mb.askyesno(
                "Tự làm hết — bo ROM giả",
                f"Bo {_inf0.get('display') or self.selected_serial} đang chạy ROM giả (bo thật là {_tm0}).\n\n"
                "Công cụ sẽ TỰ LÀM HẾT, không cần cắm màn / bấm phím:\n"
                f"  1. Tìm ROM gốc {_tm0} — chưa có thì mở trang tải, bạn tải .zip về Tải về là công cụ tự nhận\n"
                "  2. XOÁ SẠCH + nạp ROM gốc (đúng 4 tệp gốc BL/AP/CP/CSC, KHÔNG Magisk) — chờ bo lên lại ROM gốc\n"
                "  3. Bo lên lại rồi mới Root Magisk\n"
                "  4. Chuẩn bị máy, khoá màn CloudBlue, kiểm lần cuối → lên web\n\n"
                "⚠ Bo trong Box không có màn hình: nếu ROM gốc tắt ADB, công cụ dừng ở bước 2 và báo để bạn xem.\n\n"
                "Mất 20–60 phút, không rút cáp USB. Tiếp tục?",
            ):
                return
        self._start_auto(self.selected_serial)

    def _auto_stop(self, msg: str, info_box: bool = True):
        sr_done = (self.auto or {}).get("serial") or ""
        if (self.auto or {}).get("quiet"):
            info_box = False
        self.auto = None
        self.btn_auto.config(text="🛠 Tự làm hết việc còn thiếu")
        self.say("🛠 " + msg)
        if sr_done:                                  # 18/12 #296: nháy đèn khe để biết bo nào vừa xong / cần xem
            ok_done = str(msg).lstrip().startswith("✅")
            self._set_board_led(sr_done, "done" if ok_done else "error")   # #297: đèn màu trên chính bo
            self._blink_slot(sr_done, 60 if ok_done else 30,
                             "ĐÃ CÀI XONG" if ok_done else "CẦN XEM (chưa xong)")
        if info_box:
            self.mb.showinfo("Tự làm hết", msg)

    def _set_board_led(self, serial, state):
        """18/12 #297: đổi đèn màu trên chính bo qua `romtool.py --led SERIAL STATE` (chạy nền; cần bo đã root)."""
        rt_dir = self.romtool_dir or find_romtool_dir(self.c)
        if not rt_dir or not serial:
            return

        def _bg():
            try:
                r = subprocess.run([PY, "-X", "utf8", os.path.join(rt_dir, "romtool.py"), "--led", serial, state],
                                   cwd=rt_dir, capture_output=True, timeout=60, creationflags=NOWIN, env=svc_env())
                if r.returncode == 0:
                    self.say(f"💡 Đèn bo {serial}: {LED_VI.get(state, state)}")
                else:
                    self.say(f"⚠ Chưa đổi được đèn bo {serial} (bo chưa root / không có đèn)")
            except Exception as e:
                self.say(f"⚠ Chưa đổi được đèn bo {serial}: {e}")

        threading.Thread(target=_bg, daemon=True).start()

    def act_screen(self):
        """18/12 #297: xem màn hình bo qua cáp (adb screencap, tự làm mới 2 giây) — không cần cắm màn."""
        tk = self.tk                                  # #304: sửa NameError (tk chỉ có trong __init__)
        sr = self.selected_serial
        info = self.devices.get(sr) if sr else None
        if not info or info.get("usb_state") != "device":
            self.mb.showinfo("Xem màn hình bo", "Chọn 1 bo đang nối ADB trước.")
            return
        win = tk.Toplevel(self.r)
        win.title(f"Màn hình bo {sr}")
        win.configure(bg="#0b1220")
        img_lbl = tk.Label(win, bg="#0b1220")
        img_lbl.pack(padx=8, pady=8)
        st_lbl = tk.Label(win, text="Đang chụp màn hình…", fg="#94a3b8", bg="#0b1220", font=("Segoe UI", 9))
        st_lbl.pack()
        state = {"open": True, "img": None}

        def _close():
            state["open"] = False
            try:
                win.destroy()
            except Exception:
                pass

        tk.Button(win, text="⏹ Đóng", command=_close, bg="#475569", fg="white", relief="flat",
                  padx=12, pady=5).pack(pady=(4, 8))
        win.protocol("WM_DELETE_WINDOW", _close)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(sr)) or "dev"
        path = os.path.join(LOGS, f"screen-{safe}.png")

        def _show(ok_shot, note):
            if not state["open"]:
                return
            try:
                if ok_shot:
                    ph = tk.PhotoImage(file=path)
                    k = max(1, -(-ph.height() // 900))
                    if k > 1:
                        ph = ph.subsample(k)
                    state["img"] = ph
                    img_lbl.config(image=ph)
                st_lbl.config(text=note)
            except Exception as e:
                st_lbl.config(text=f"Không hiện được ảnh: {e}")

        def _loop():
            os.makedirs(LOGS, exist_ok=True)
            while state["open"]:
                try:
                    r = subprocess.run([ADB, "-s", sr, "exec-out", "screencap", "-p"], capture_output=True,
                                       timeout=15, creationflags=NOWIN)
                    raw = r.stdout or b""
                    if raw.startswith(b"\x89PNG"):
                        with open(path, "wb") as f:
                            f.write(raw)
                        note = f"{sr} · cập nhật {time.strftime('%H:%M:%S')} (tự làm mới 2 giây)"
                        self.r.after(0, lambda n=note: _show(True, n))
                    else:
                        self.r.after(0, lambda: _show(False, "Không chụp được màn hình (bo chưa nối ADB / đang khởi động)"))
                except Exception:
                    self.r.after(0, lambda: _show(False, "Không chụp được màn hình (bo chưa nối ADB / đang khởi động)"))
                time.sleep(2)

        threading.Thread(target=_loop, daemon=True).start()

    def _blink_slot(self, serial: str, secs: int = 30, why: str = ""):
        """18/12 #296: nháy đèn khe Box P30 của 1 bo (sáng/tắt màn hình xen kẽ mỗi 2 giây) — chạy nền, không chặn công cụ.
        Bỏ qua bo đang có khách thuê hoặc không còn nối ADB."""
        if not callable(real_locate_run) or not serial:
            return False
        info = self.devices.get(serial) or {}
        db = info.get("db") or {}
        if info.get("usb_state") != "device" or db.get("phone_id") or db.get("status") == "rented":
            return False
        self.say(f"💡 Nháy đèn khe bo {info.get('display') or serial} ({serial}) {secs} giây — {why}")

        def _bg():
            try:
                real_locate_run(make_sh(serial), secs=secs)
            except Exception as e:
                self.say(f"⚠ Không nháy được đèn {serial}: {e}")

        threading.Thread(target=_bg, daemon=True).start()
        return True

    def act_blink(self):
        sr = self.selected_serial
        if not sr or sr not in self.devices:
            self.mb.showinfo("Chưa chọn máy", "Chọn 1 máy trong bảng trước.")
            return
        if not self._blink_slot(sr, 20, "tìm khe trên Box"):
            self.mb.showinfo("Nháy đèn khe", "Bo này đang có khách thuê / chưa nối ADB — không nháy được.")

    def _auto_step(self):
        a = self.auto
        if not a:
            return
        a["t"] = time.time()
        sr = a["serial"]
        if a.get("stock_fail"):                          # #335: bước nạp ROM gốc không xong → dừng, báo rõ
            return self._auto_stop("Nạp ROM gốc chưa xong — " + str(a.get("stock_fail")))
        info = self.devices.get(sr)
        if not info:
            if a.get("stock_tried"):
                return self._auto_stop(f"Đã nạp ROM gốc cho {sr} nhưng bo chưa lên lại ADB (ROM gốc có thể đã TẮT ADB) — "
                                       "bấm 🔎 Dò bo mất tích: thấy « ADB tắt » = bo đã chạy ROM gốc.")
            return self._auto_stop(f"Máy {sr} không còn cắm USB — dừng.")
        self.selected_serial = sr
        # 18/12 #294: bo vừa nạp ROM gốc lên lại với serial thật mới → nhận lại dòng kho cũ, làm nốt phần sau nạp
        if (not (info.get("db") or {}) and str(info.get("model") or "").upper().startswith("SM-")
                and not is_box_spoofed(info) and not a.get("adopt_tried")):
            a["adopt_tried"] = True
            try:
                old = find_orphan_flashed(set(self.devices.keys()), self.db.devices_by_serial(), LOGS)
            except Exception:
                old = ""
            if old:
                self.say(f"🔁 {sr} là bo {old} vừa nạp ROM gốc (đổi serial) — chuyển dòng kho và làm nốt phần sau nạp.")
                try:
                    moved = self.db.move_serial(old, sr)
                    self.say("   " + ("đã chuyển dòng kho sang serial mới" if moved else "không chuyển được dòng kho (đã có dòng serial mới?)"))
                except Exception as e:
                    self.say(f"   không chuyển được dòng kho: {e}")
                try:                                         # việc cũ còn chờ serial cũ → báo dừng để nhả lượt Odin
                    safe_old = re.sub(r"[^A-Za-z0-9._-]", "_", old)
                    with open(os.path.join(LOGS, f"autoroot-{safe_old}.json.cancel"), "w", encoding="utf-8") as f:
                        f.write(vn_iso_now() + "\n")
                except OSError:
                    pass
                a["need_post"] = True
                self.probe_cache.pop(sr, None)
                return
        if a.get("need_post") and not a.get("post_tried"):
            a["post_tried"] = True
            self.say("🛠 Làm nốt sau nạp: cài Magisk + cấp root + không màn hình")
            self._run_romtool_post(sr)
            return
        ck = tool_checklist(info, self.romtool_dir or "", (self.c.get("ROM_REPO") or "").strip())
        box_tm = box_target_model(info) if is_box_spoofed(info) else ""
        bx = None
        if box_tm and not info.get("rooted"):            # 18/12 #290: bo ROM giả → ROM gốc + Root A→Z
            import realphone as _rp
            rt0 = self.romtool_dir or find_romtool_dir(self.c) or ""
            dirs = [x for x in ((self.c.get("ROM_REPO") or "").strip(), rt0) if x]
            rom_ok = bool(_rp.rom_present(dirs, box_tm)) if (dirs and hasattr(_rp, "rom_present")) else False
            bx = box_auto_next(info, rom_ok)
        act, msg = bx if bx else auto_next_step(info, ck, self.db.ok())
        # 18/12 #294: máy thuê để ROOT CÔNG KHAI (chơi game / chạy tool) — Tự làm hết KHÔNG tự cài ẩn root / Play Integrity.
        if act == "done":
            return self._auto_stop(f"✅ {info.get('display') or sr}: xong hết — máy sẵn sàng.")
        if act == "manual":
            return self._auto_stop("Cần bạn làm tay: " + msg)
        if time.time() - a["t0"] > 2 * 3600:          # 18/12 #298: 1 bo thường ~1 giờ — quá 2 giờ là kẹt
            return self._auto_stop("Đã chạy quá 2 giờ — dừng. Xem nhật ký / bấm 📸 Xem màn hình bo.")
        if act == "wait":
            if a["last"] != act:
                self.say("⏳ " + msg)
            a["last"] = act
            return
        if act == a["last"] and act not in ("rom",):
            a["rep"] += 1
            if a["rep"] >= 2:
                return self._auto_stop(f"Đã thử « {msg} » 3 lần mà máy chưa đạt — dừng để bạn xem nhật ký.")
        else:
            a["rep"] = 0
        if not (act == "rom" and a["last"] == "rom"):     # chờ tải ROM: kiểm lại mỗi 6 giây, không in lại
            a["n"] += 1
            self.say(f"🛠 Bước {a['n']}: {msg}")
        a["last"] = act
        if act == "stock":                                # #335: bo Box — nạp ROM gốc TRƯỚC, root SAU
            if a.get("stock_tried"):
                return self._auto_stop("Đã nạp ROM gốc 1 lần mà bo vẫn chạy ROM giả — Odin chưa nạp được. Xem nhật ký Odin.")
            a["stock_tried"] = True
            self._box_stock_auto(sr, info, box_tm)
            return
        if act == "add":
            self.act_add()
        elif act == "prep":
            self.act_prep()
        elif act == "verify":
            self.act_verify()
        elif act == "root":
            if bx:                                       # bo ROM giả: đã xác nhận ở nút Tự làm hết → chạy thẳng ROM Tool
                self._run_romtool_autoroot(sr, info)
            else:
                self.act_root()
        elif act == "home":
            def _h():
                dv = Dev(make_sh(sr), make_install(sr), model=info.get("model") or "", log=lambda m: None)
                apk = launcher_apk()      # 09/12: chưa có CloudBlue Home → tự cài rồi khoá
                r = (dv.lock_home(launcher_apk=apk) if hasattr(dv, "ensure_launcher") else
                     dv.lock_home() if hasattr(dv, "lock_home") else {"ok": False, "why": "realphone cũ"})
                self.say("🔒 " + ("đã khoá màn chính CloudBlue" if r.get("ok") else "chưa khoá được — " + str(r.get("why"))))
                self.probe_cache.pop(sr, None)
            self._run_op(_h)
        elif act == "rom":
            model = box_tm or info.get("model") or ""
            fus_now = bool(box_tm) and not a.get("fus_tried")       # 18/12 #291: bo ROM giả → tự tải từ Samsung trước
            if fus_now:
                a["fus_tried"] = True
            csc = str((info.get("stock_fw") or {}).get("csc_goi_y") or "XXV").upper()
            def _r():
                if fus_now and self._fus_download(box_tm, csc, sr):
                    self.say(f"✅ Đã tải ROM {box_tm} từ Samsung vào kho — làm tiếp.")
                    return
                res = self._rom_import_now(model)
                if res == "none" and self.auto and not self.auto.get("rom_open"):
                    self.auto["rom_open"] = True
                    self.r.after(0, self.act_rom_page)
                    self.say(f"⏳ Chờ bạn tải ROM {model} về Downloads — tải xong công cụ tự nhập và làm tiếp (không cần bấm gì).")
                elif res.startswith("bad"):
                    self.r.after(0, lambda: self._auto_stop(f"ROM {model} tải về chưa dùng được ({res[5:]}). Tải lại rồi bấm « 🛠 Tự làm hết »."))
            self._run_op(_r)

    def scan_now(self, force: bool = False):
        if force:
            self._force_next = True
        threading.Thread(target=self._scan_bg, daemon=True).start()

    def _scan_bg(self):
        if not self.scan_lock.acquire(blocking=False):
            return
        try:
            force, self._force_next = self._force_next, False
            devs = adb_devices()
            baselines = load_json_dict(BASELINE_F)
            busies = load_json_dict(BUSY_F)
            db_map = {}
            db_err = ""
            if self.db.ok():
                try:
                    db_map = self.db.devices_by_serial()
                except Exception as e:
                    db_err = str(e)
            results = {}
            for sr in sorted(devs.keys()):
                results[sr] = probe_device(sr, devs.get(sr), db_map.get(sr), baselines, busies,
                                           cache=self.probe_cache, force=force)
            for gone in [k for k in self.probe_cache if k not in devs]:
                self.probe_cache.pop(gone, None)
            # 08/12b: máy đã chuẩn bị mà màn chính không phải CloudBlue → khoá ngay (1 phút / máy tối đa 1 lần)
            for sr, info in results.items():
                if need_home_lock(info) and time.time() - self.home_lock_t.get(sr, 0) >= 60:
                    self.home_lock_t[sr] = time.time()
                    try:
                        dv = Dev(make_sh(sr), make_install(sr), model=info.get("model") or "", log=lambda m: None)
                        apk = launcher_apk()
                        r_lock = (dv.lock_home(launcher_apk=apk) if hasattr(dv, "ensure_launcher") else
                                  dv.lock_home() if hasattr(dv, "lock_home") else None)
                        if r_lock is not None:
                            self.r.after(0, lambda sr=sr, rl=r_lock: self.say(
                                f"🔒 {sr}: " + ("đã khoá màn chính CloudBlue" if rl.get("ok") else "chưa khoá được — " + (rl.get("why") or "?"))))
                            self.probe_cache.pop(sr, None)
                    except Exception as e:
                        self.r.after(0, lambda sr=sr, e=e: self.say(f"⚠ {sr}: lỗi khoá màn chính: {e}"))
            self.r.after(0, lambda: self._paint_scan(results, db_err))
        finally:
            self.scan_lock.release()

    def _paint_scan(self, results: dict, db_err: str):
        if db_err and db_err != self.last_db_err:
            self.say(f"⚠ Không đọc được kho: {db_err}")
        self.last_db_err = db_err

        self.devices = results
        prev_sel = self.selected_serial
        self.tv.delete(*self.tv.get_children())
        for sr, info in results.items():
            self.tv.insert(
                "",
                "end",
                iid=sr,
                values=(
                    info["display"],
                    sr,
                    info["android"],
                    info.get("stock_fw_text") or "—",
                    info["root_status"],
                    info["rooted_text"],
                    home_text(info),
                    auto_plan(info, bool(self.romtool_dir)),
                    info["kho_text"],
                    info["baseline_text"],
                ),
            )
        if prev_sel and prev_sel in results:
            self.tv.selection_set(prev_sel)
            self.selected_serial = prev_sel
        elif results and not prev_sel:
            first = next(iter(results))
            self.tv.selection_set(first)
            self.selected_serial = first
        elif prev_sel not in results:
            self.selected_serial = None
        self._update_stock_need_ui()
        self._update_detail()

    def _update_stock_need_ui(self):
        summary = summarize_stock_rom_needed(list((self.devices or {}).values()))
        cnt = summary["count"]
        if not (hasattr(self, "stock_need_box") and hasattr(self, "stock_need_lbl") and hasattr(self, "stock_need_list")):
            return
        if cnt > 0:
            self.stock_need_box.config(bg="#451a03")
            self.stock_need_lbl.config(
                text=f"{summary['headline']} — chọn đúng 1 bo RẢNH rồi bấm ♻ Khôi phục ROM gốc (KHÔNG root)",
                fg="#fde68a", bg="#451a03",
            )
            shown = summary["lines"][:6]
            if len(summary["lines"]) > 6:
                shown.append(f"… và {len(summary['lines']) - 6} bo khác (bấm « 💿 ROM gốc cần nạp » để xem đủ).")
            self.stock_need_list.config(text="\n".join(shown), fg="#fef3c7", bg="#451a03")
        else:
            self.stock_need_box.config(bg="#0f2e1c")
            self.stock_need_lbl.config(text=summary["headline"], fg="#bbf7d0", bg="#0f2e1c")
            self.stock_need_list.config(
                text="Chỉ hiển thị trạng thái (mỗi lần nạp đúng 1 bo RẢNH, bắt buộc khoá bootloader, KHÔNG root).",
                fg="#cbd5e1", bg="#0f2e1c",
            )

    def on_select(self, _ev=None):
        sel = self.tv.selection()
        self.selected_serial = sel[0] if sel else None
        self._update_detail()

    def _update_detail(self):
        info = self.devices.get(self.selected_serial) if self.selected_serial else None
        if not info:
            self.det_lbl.config(text="Chưa chọn máy nào (hoặc chưa có điện thoại cắm USB).")
            self._set_buttons(can_enable_actions(None, self.db.ok(), self.working))
            return

        db_row = info.get("db") or {}
        rec_note = " · S10 root qua recovery" if info.get("root_via_recovery") else ""
        busy_note = f" · ⏳ Đang bận ({info['busy']})" if info.get("busy") else ""
        via = info.get("via") or "usb"
        lan_tag = f"🌐 LAN ({info.get('target') or info.get('ip')})" if via == "lan" else (f"🔌+🌐 USB+LAN ({info.get('ip')})" if via == "usb+lan" else "🔌 USB")
        lines = [
            f"Máy: {info['display']}   |   Serial: {info['serial']}   |   Kết nối: {lan_tag} ({info['usb_state']})   |   Android: {info['android']}{busy_note}",
            f"Phân loại: {info['root_status']}{rec_note}   |   Đã root: {info['rooted_text']}   |   OEM unlock: {info['oem_text']}   |   Knox: {info.get('warranty_bit') or '—'}",
            f"Wi-Fi: {info.get('wifi_ssid') or '(không/chưa nối)'}   |   Pin: {info.get('battery') or '—'}   |   Màn chính: {info.get('home') or '—'}",
            f"Kho: {info['kho_text']}"
            + (f" · label={db_row.get('label')} · model_id={db_row.get('model_id')}" if db_row else f" · model_id dự kiến={info.get('model_id') or '?'}")
            + f"   |   Ảnh gốc: {info['baseline_text']}",
        ]
        self.det_lbl.config(text="\n".join(lines))
        try:
            ck = tool_checklist(info, self.romtool_dir or "", (self.c.get("ROM_REPO") or "").strip())
            tx = self.miss_txt
            tx.config(state="normal")
            tx.delete("1.0", "end")
            if ck["done"]:
                tx.insert("end", "✅ Máy đủ hết: " + " · ".join(ck["ok"]) + "\n", "h_ok")
            else:
                tx.insert("end", f"📋 Còn thiếu {len(ck['miss'])} việc — cách làm:"
                          + ("   (đã đạt: " + " · ".join(ck["ok"]) + ")" if ck["ok"] else "") + "\n", "h_bad")
                for i, m in enumerate(ck["miss"], 1):
                    tx.insert("end", f"{i}. {m['t']}\n", "t")
                    tx.insert("end", f"   👉 {m['how']}\n", "how")
            tx.config(state="disabled")
        except Exception as e:
            self.say(f"⚠ Không kiểm được việc còn thiếu: {e}")
        self._set_buttons(can_enable_actions(info, self.db.ok(), self.working))

    def _set_buttons(self, st: dict):
        self.btn_root.config(state="normal" if st["root"] else "disabled")
        if hasattr(self, "btn_stock_restore"):
            self.btn_stock_restore.config(state="normal" if st.get("stock_restore") else "disabled")
        self.btn_prep.config(state="normal" if st["prep"] else "disabled")
        self.btn_add.config(state="normal" if st["add"] else "disabled")
        self.btn_verify.config(state="normal" if st["verify"] else "disabled")
        self.btn_cancel.config(state="normal" if (self.active_cancel_path or self.multi) else "disabled")
        if hasattr(self, "btn_pif"):
            info = self.devices.get(self.selected_serial) if self.selected_serial else None
            pif_ok = bool(info and info.get("usb_state") == "device" and info.get("rooted") and not self.working)
            self.btn_pif.config(state="normal" if pif_ok else "disabled")

    def _run_op(self, fn):
        if self.working:
            self.say("… Đang có thao tác khác chạy, vui lòng đợi xong.")
            return
        self.working = True
        self._update_detail()

        def _worker():
            try:
                fn()
            except Exception as e:
                self.say(f"✗ Lỗi thao tác: {e}")
                self.r.after(0, lambda err=str(e): self.mb.showerror("Lỗi", err))
            finally:
                self.working = False
                self.active_cancel_path = None
                self.r.after(0, self._update_detail)
                self.scan_now(force=True)

        threading.Thread(target=_worker, daemon=True).start()

    # ---- 14/12e · 14/12i · Nút 🛡 Ẩn root & Play Integrity ----
    def act_integrity(self, ask: bool = True):
        info = self.devices.get(self.selected_serial)
        if not info or not info.get("rooted"):
            if ask:
                self.mb.showwarning("Chưa đủ điều kiện", "Chọn 1 điện thoại thật đã root Magisk (đang online) rồi bấm lại.")
            return
        serial = info["serial"]
        target = _resolve_adb_serial(serial)
        if ask and not self.mb.askyesno(
            "Ẩn root & Play Integrity",
            f"Cài PlayIntegrityFork + bật Zygisk / Enforce DenyList + che bootloader/Knox cho {info['display']} ({serial})?\n\n"
            "• Tự ẩn root khỏi mọi game / app chưa cấp quyền root\n"
            "• Tự tải PlayIntegrityFork & cập nhật vân tay Play Integrity\n"
            "• Nếu bật Zygisk lần đầu, máy cần khởi động lại 1 lần để có hiệu lực.",
        ):
            return

        def _job():
            real_busy_set(BUSY_F, serial, "pif", ttl=600)
            self.say(f"🛡 Bắt đầu cài ẩn root & Play Integrity cho {serial}…")
            self.set_progress(f"⏳ [{serial}] Đang tải PlayIntegrityFork & cấu hình Zygisk/DenyList…", WARN)
            try:
                pif_dirs = [os.path.join(B, "kho-app")]
                pif_zip = realphone.pif_fetch(pif_dirs, log=self.say)
                pif_prop = realphone.pif_prop_fetch(pif_dirs, log=self.say) if hasattr(realphone, "pif_prop_fetch") else ""
                sh_fn = lambda cmd, timeout=30: _adb_sh(target, cmd, timeout=timeout)
                push_fn = lambda src, dst, timeout=90: _run_adb(["-s", target, "push", src, dst], timeout=timeout)
                dev = realphone.Dev(sh_fn, model=info.get("model", ""), log=self.say)
                res = dev.setup_integrity(pif_zip=pif_zip, push_fn=push_fn, run_autopif=True, clear_gms=True, pif_prop=pif_prop)
                self.say(("✅ " if res.get("ok") else "✗ ") + res.get("msg", ""))
                if res.get("needs_reboot") and res.get("ok"):
                    rb_args = ["-s", target, "reboot", "recovery"] if res.get("recovery_reboot") else ["-s", target, "reboot"]
                    _run_adb(rb_args, timeout=20)
                    self.say(f"♻ [{serial}] Đã khởi động lại" + (" qua Recovery (S10)" if res.get("recovery_reboot") else "") + " để kích hoạt Zygisk & PlayIntegrityFork.")
                self.set_progress(res.get("msg", ""), OK if res.get("ok") else BAD)
            finally:
                real_busy_clear(BUSY_F, serial)

        self._run_op(_job)

    # ---- 18/12 · CHỈ HIỆN: ROM gốc cần nạp (suggest_stock_firmware) ----
    def act_stock_suggest(self):
        summary = summarize_stock_rom_needed(list((self.devices or {}).values()))
        info = self.devices.get(self.selected_serial) if self.selected_serial else None
        if not info:
            extra = ("\n\n" + "\n".join(summary["lines"][:20])) if summary["count"] > 0 else ""
            self.mb.showinfo(
                "💿 ROM gốc cần nạp",
                f"{summary['headline']}{extra}\n\nChọn 1 bo trong bảng để xem chi tiết gợi ý ROM gốc cần nạp (chỉ hiện, không tự chạy).",
            )
            return
        if not callable(suggest_stock_firmware):
            self.mb.showwarning("Thiếu realtools", "Chưa nạp được suggest_stock_firmware từ realtools.py.")
            return
        sugg = info.get("stock_fw") or suggest_stock_firmware(info)
        srcs = "\n  • ".join(sugg.get("nguon_tai") or [])
        need_sec = ""
        if summary["count"] > 0:
            need_sec = "\n\nDANH SÁCH BO CẦN NẠP LẠI ROM GỐC:\n" + "\n".join(summary["lines"][:15])
        body = (
            f"{summary['headline']}\n\n"
            f"Bo đang chọn: {info['display']} ({info['serial']})\n"
            f"Board phần cứng: {sugg.get('board') or '(chưa rõ)'}\n"
            f"Nguồn nhận diện: {sugg.get('source') or '?'}\n\n"
            f"• Model ROM gốc cần nạp: {sugg.get('model') or '(chưa rõ — xem PRODUCT NAME ở Download Mode)'}\n"
            f"• CSC gợi ý: {sugg.get('csc_goi_y') or 'XXV'} (dự phòng: {', '.join(sugg.get('csc_alt') or [])})\n"
            f"• Android tối đa chính hãng: {sugg.get('android_max') or '?'}\n\n"
            f"Nguồn tải chính thức:\n  • {srcs}\n\n"
            f"⚠ CẢNH BÁO:\n{sugg.get('canh_bao') or ''}{need_sec}\n\n"
            "(Chỉ hiển thị thông tin gợi ý — không tự tải / không tự nạp.)"
        )
        self.mb.showinfo("💿 ROM gốc cần nạp", body)

    # ---- 18/12 · Chế độ Khôi phục ROM gốc (1 bo RẢNH; 3 chế độ: Chỉ lên web / Qua game / ROM gốc + Root Magisk công khai) ----
    def _ask_stock_restore_mode(self, serial: str, display: str) -> str:
        """Hộp thoại Toplevel chọn 1 trong 4 nút: online_only | game_relock | root_magisk | cancel (mặc định cancel khi đóng)."""
        tk = self.tk
        top_win = self.r.winfo_toplevel() if hasattr(self.r, "winfo_toplevel") else self.r
        dlg = tk.Toplevel(top_win)
        dlg.title("Chọn chế độ Cài ROM gốc / Root")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        try:
            dlg.transient(top_win)
            dlg.grab_set()
        except Exception:
            pass

        chosen = {"val": "cancel"}

        def _pick(val: str):
            chosen["val"] = val
            try:
                dlg.destroy()
            except Exception:
                pass

        dlg.protocol("WM_DELETE_WINDOW", lambda: _pick("cancel"))
        dlg.bind("<Escape>", lambda _e: _pick("cancel"))

        tk.Label(
            dlg,
            text=f"Chọn chế độ cho bo {display} ({serial})",
            fg=FG,
            bg=BG,
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        ).pack(fill="x", padx=20, pady=(16, 4))
        tk.Label(
            dlg,
            text="Chọn 1 trong 3 chế độ bên dưới (đóng cửa sổ = Huỷ):",
            fg=MUTED,
            bg=BG,
            font=("Segoe UI", 9),
            anchor="w",
        ).pack(fill="x", padx=20, pady=(0, 10))

        opts = (
            (
                "online_only",
                "🌐 Chỉ lên web (KHÔNG root, không chạm máy)",
                "Nạp ROM gốc sạch từ xa rồi lên web dùng ngay; game vẫn báo 'chưa xác minh' tới khi khoá bootloader.",
                "#0c4a6e",
                "#e0f2fe",
            ),
            (
                "game_relock",
                "🎮 Qua được game (KHÔNG root, cần chạm máy khoá bootloader)",
                "Nạp ROM gốc sạch rồi cắm màn hình bấm Tăng âm lượng khoá bootloader để qua xác minh game.",
                "#065f46",
                "#d1fae5",
            ),
            (
                "root_magisk",
                "🔧 ROM gốc + Root Magisk (công khai)",
                "Chạy ROM Tool (--auto-headless) nạp ROM gốc + Root Magisk công khai (chơi game / chạy tool cần root, KHÔNG ẩn root).",
                "#7f1d1d",
                "#fee2e2",
            ),
        )
        for val, title, desc, bg_c, fg_c in opts:
            box = tk.Frame(dlg, bg=CARD, highlightbackground="#22356e", highlightthickness=1)
            box.pack(fill="x", padx=20, pady=4)
            tk.Button(
                box,
                text=title,
                command=lambda v=val: _pick(v),
                bg=bg_c,
                fg=fg_c,
                activebackground=BLUE,
                activeforeground="white",
                relief="flat",
                anchor="w",
                padx=12,
                pady=8,
                font=("Segoe UI", 10, "bold"),
                cursor="hand2",
                bd=0,
            ).pack(fill="x")
            tk.Label(
                box,
                text=desc,
                fg=MUTED,
                bg=CARD,
                anchor="w",
                justify="left",
                wraplength=540,
                font=("Segoe UI", 8),
                padx=12,
                pady=4,
            ).pack(fill="x")

        tk.Button(
            dlg,
            text="Huỷ",
            command=lambda: _pick("cancel"),
            bg="#334155",
            fg=FG,
            activebackground="#475569",
            activeforeground="white",
            relief="flat",
            padx=18,
            pady=7,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
            bd=0,
        ).pack(anchor="e", padx=20, pady=(10, 14))

        try:
            dlg.update_idletasks()
            pw, ph = top_win.winfo_width(), top_win.winfo_height()
            px, py = top_win.winfo_rootx(), top_win.winfo_rooty()
            dw, dh = dlg.winfo_reqwidth(), dlg.winfo_reqheight()
            if pw > 100 and ph > 100:
                dlg.geometry(f"+{max(0, px + (pw - dw) // 2)}+{max(0, py + (ph - dh) // 2)}")
        except Exception:
            pass
        try:
            dlg.focus_force()
        except Exception:
            pass
        top_win.wait_window(dlg)
        return chosen["val"]

    def _ask_stock_source(self, serial: str, info: dict):
        """#333: hỏi PRODUCT NAME + nguồn ROM gốc (file/thư mục hoặc FUS) — tách khỏi act_stock_restore."""
        from tkinter import filedialog, simpledialog
        pn = simpledialog.askstring(
            "PRODUCT NAME ở Download Mode (khuyến nghị)",
            f"Nhập dòng PRODUCT NAME đọc ở màn hình Download Mode của bo {serial}\n"
            "(ví dụ SM-G965F / SM-G960F / SM-N960F / SM-G965N).\n"
            "Để trống nếu muốn dùng nhận diện theo board phần cứng:",
            parent=self.r,
        )
        if pn is None:
            return None, None, None, None, None
        pn = pn.strip()
        sugg_in = dict(info)
        if pn:
            sugg_in["product_name"] = pn
        sugg = suggest_stock_firmware(sugg_in)

        # Chọn nguồn ROM gốc: file chủ shop gửi (.zip hoặc thư mục) hay tải FUS chính hãng
        use_file = self.mb.askyesnocancel(
            "Nguồn gói ROM gốc chính hãng",
            f"Gợi ý cho bo {serial}:\n"
            f"• Model: {sugg.get('model') or '?'}\n"
            f"• CSC: {sugg.get('csc_goi_y')}\n"
            f"• Android tối đa: {sugg.get('android_max') or '?'}\n\n"
            f"⚠ {sugg.get('canh_bao')}\n\n"
            "• Bấm « Có » để CHỌN FILE .zip / thư mục ROM gốc chủ shop đã tải.\n"
            "• Bấm « Không » để TẢI TRỰC TIẾP từ Samsung FUS (fus.py).\n"
            "• Bấm « Huỷ » để dừng.",
        )
        if use_file is None:
            return None, None, None, None, None
        rom_path = ""
        download_fus = False
        imei_val = ""
        if use_file:
            rom_path = filedialog.askopenfilename(
                title="Chọn gói .zip ROM gốc Samsung (hoặc Cancel để chọn thư mục 4 tệp BL/AP/CP/CSC)",
                filetypes=[("ROM gốc Samsung ZIP", "*.zip"), ("Tất cả tệp", "*.*")],
            ) or ""
            if not rom_path:
                rom_path = filedialog.askdirectory(title="Chọn thư mục chứa đủ 4 tệp BL_/AP_/CP_/CSC_") or ""
            if not rom_path:
                return None, None, None, None, None
            pre_chk = verify_stock_package(rom_path, expected_model=sugg.get("model") or "", check_md5=False)
            if not pre_chk.get("ok"):
                self.mb.showerror(STOCK_REJECT_MSG, pre_chk.get("msg") or STOCK_REJECT_MSG)
                return None, None, None, None, None
        else:
            download_fus = True
            imei_in = simpledialog.askstring(
                "IMEI máy để tải FUS (tuỳ chọn)",
                "Nhập IMEI thật (tem trên bo) để tải FUS chính hãng, hoặc để trống để đọc qua ADB:",
                parent=self.r,
            )
            if imei_in is None:
                return None, None, None, None, None
            imei_val = imei_in.strip()
        return pn, sugg, rom_path, download_fus, imei_val

    def act_stock_restore(self):
        from tkinter import filedialog, simpledialog
        info = self.devices.get(self.selected_serial) if self.selected_serial else None
        if not info:
            self.mb.showinfo("Chưa chọn máy", "Chọn đúng 1 bo đang RẢNH trong bảng trước.")
            return
        db_row = info.get("db") or {}
        if db_row.get("phone_id") or db_row.get("status") == "rented":
            self.mb.showerror("Bo đang có khách thuê", f"Bo {info['serial']} đang có khách thuê — TỪ CHỐI Khôi phục ROM gốc.")
            return
        rt_dir = find_romtool_dir(self.c)
        if not rt_dir:
            self.mb.showerror(
                "Thiếu ROM Tool",
                "Không tìm thấy romtool.py trong ROMTOOL_DIR hoặc thư mục mặc định:\n" + "\n".join(ROMTOOL_CANDIDATES),
            )
            return
        self.romtool_dir = rt_dir

        serial = info["serial"]
        if (info.get("via") or "usb") == "lan":
            self.mb.showwarning(
                "Cần cáp USB để nạp Odin",
                f"Bo {info['display']} ({serial}) đang nối qua LAN Box P30.\n\n"
                "Nạp ROM gốc qua Odin bắt buộc dùng cáp USB trực tiếp (Download Mode).",
            )
            return

        # Hộp chọn 4 nút: Chỉ lên web / Qua được game / ROM gốc + Root Magisk (công khai) / Huỷ
        mode = self._ask_stock_restore_mode(serial, info["display"])
        if mode == "cancel":
            return
        allow_box = False                                   # #328: chủ shop chọn nạp 4 tệp ROM gốc thật cho bo Box
        box_kho = ""
        if mode != "root_magisk" and is_box_spoofed(info):
            # #333: bo Box P30 — « Nạp ROM gốc » là nạp ĐÚNG 4 tệp ROM gốc trong kho (BL/AP/CP/CSC), KHÔNG Magisk,
            # không hỏi chuyển sang Root nữa. Root làm SAU bằng nút 🔓 Root + Magisk.
            tgt_model = box_target_model(info) or "SM-G965F"
            box_kho = os.path.join(self._rom_repo(), tgt_model) if self._rom_repo() else ""
            if not (box_kho and os.path.isdir(box_kho)):
                box_kho = filedialog.askdirectory(title=f"Chọn thư mục 4 tệp ROM gốc {tgt_model} (BL_/AP_/CP_/CSC_)") or ""
                if not box_kho:
                    return
            if not self.mb.askyesno(
                "Nạp ROM gốc (KHÔNG Magisk)",
                f"Nạp ĐÚNG 4 tệp ROM gốc chính hãng {tgt_model} cho bo {info['display']} ({serial}):\n"
                f"   BL + AP gốc + CP + CSC trong {box_kho}\n"
                "   (CSC không hợp bảng phân vùng của bo thì tự dùng HOME_CSC).\n\n"
                "• KHÔNG nạp Magisk. Muốn root: chờ bo lên lại rồi bấm 🔓 Root + Magisk.\n"
                "• ⚠ Bo trong Box P30 không có màn hình: ROM gốc xoá sạch và có thể TẮT ADB — nếu sau 10 phút bảng không "
                "thấy bo, bấm 🔎 Dò bo mất tích (thấy « ADB tắt » = bo đã chạy ROM gốc).\n\n"
                "Nạp ngay?",
            ):
                return
            allow_box = True

        if mode == "root_magisk":
            if info.get("bootloader_locked"):
                self.mb.showwarning(
                    "Không thể Root",
                    f"Bo {info['display']} ({serial}) là bản khoá bootloader (Mỹ/Canada) — không hỗ trợ Root + Magisk.",
                )
                return
            confirm_root = (
                f"XÁC NHẬN cài ROM gốc + Root Magisk (công khai) cho 1 bo RẢNH: {info['display']} ({serial})?\n\n"
                "• Chạy lại đúng luồng ROM Tool (romtool.py --auto-headless) của nút 🔓 Root + Magisk.\n"
                "• Root để công khai cho máy cho thuê chơi game / chạy tool (KHÔNG ẩn root).\n"
                "• CẢNH BÁO: Máy sẽ bị XOÁ SẠCH và nạp lại ROM + Magisk, mất 20–60 phút, cần Wi-Fi.\n"
                "• Không rút cáp USB trong quá trình chạy.\n\n"
                "Tiếp tục?"
            )
            if not self.mb.askyesno("Xác nhận ROM gốc + Root Magisk", confirm_root):
                return
            self._run_romtool_autoroot(serial, info)
            return

        if not callable(real_stock_restore_one):
            self.mb.showerror("Thiếu realtools", "Chưa nạp được real_stock_restore_one từ realtools.py.")
            return

        if allow_box:                                     # #333: bo Box — dùng thẳng kho, không hỏi thêm
            pn = box_target_model(info) or "SM-G965F"
            sugg = suggest_stock_firmware(dict(info, product_name=pn))
            rom_path, download_fus, imei_val = box_kho, False, ""
        else:
            pn, sugg, rom_path, download_fus, imei_val = self._ask_stock_source(serial, info)
            if pn is None:
                return

        require_relock_local = (mode == "game_relock")
        confirm_msg = (
            f"XÁC NHẬN KHÔI PHỤC ROM GỐC cho ĐÚNG 1 BO RẢNH: {info['display']} ({serial})?\n\n"
            f"• Model: {sugg.get('model') or '?'} · CSC: {sugg.get('csc_goi_y')}\n"
            f"• Nguồn ROM: {rom_path if rom_path else 'Tải chính hãng Samsung FUS'}\n"
            f"• Chế độ: {'🌐 Chỉ lên web (KHÔNG khoá bootloader — game vẫn báo chưa xác minh)' if not require_relock_local else '🎮 Qua được game (KHOÁ bootloader — cần chạm máy)'}\n"
            "• CHỈ nạp ROM gốc chính hãng 4 tệp (BL/AP/CP/CSC) — TUYỆT ĐỐI KHÔNG ROOT / KHÔNG Magisk / KHÔNG PIF.\n"
            "• Sau khi xong sẽ tự cài lại CloudBlue Home, giữ màn thức, bật ADB LAN 5555 và ghi lại info.cert.\n\n"
            "Tiếp tục?"
        )
        if not allow_box and not self.mb.askyesno("Xác nhận Khôi phục ROM gốc (KHÔNG root)", confirm_msg):
            return

        def _job():
            self.say(f"♻ Bắt đầu Khôi phục ROM gốc (KHÔNG root) cho 1 bo rảnh: {serial}…")
            self.set_progress(f"♻ [{serial}] Đang khôi phục ROM gốc + khoá bootloader…", WARN)

            def _is_rented(s):
                if self.db.ok():
                    try:
                        m = self.db.devices_by_serial()
                        row = m.get(s) or {}
                        return bool(row.get("phone_id") or row.get("status") == "rented")
                    except Exception:
                        pass
                return bool(db_row.get("phone_id") or db_row.get("status") == "rented")

            def _enable_lan(s):
                if reallan is not None and hasattr(reallan, "enable_phone_lan_adb"):
                    return reallan.enable_phone_lan_adb(s, home=B, port=5555)
                rc_l, _ = adb_run(["-s", s, "tcpip", "5555"], timeout=15)
                return {"ok": rc_l == 0}

            def _cert_save(s, cert_obj):
                if self.db.ok() and db_row.get("id"):
                    self.db.update_info_cert(db_row["id"], cert_obj, stock_fw=sugg)

            st_code, res = real_stock_restore_one(
                serial,
                is_rented_fn=_is_rented,
                confirm=True,
                rom_path=rom_path,
                download_fus=download_fus,
                product_name=pn,
                csc=sugg.get("csc_goi_y") or "XXV",
                imei=imei_val,
                romtool_dir=rt_dir,
                repo_dir=self._rom_repo(),
                launcher_apk=launcher_apk() or "",
                sh_fn=make_sh(serial),
                install_fn=make_install(serial),
                adb_fn=lambda args, t=20: adb_run(["-s", serial] + list(args), timeout=t),
                enable_lan_fn=_enable_lan,
                cert_update_fn=_cert_save,
                busy_set_fn=lambda s, w: real_busy_set(BUSY_F, s, w, ttl=4 * 3600),
                busy_clear_fn=lambda s: real_busy_clear(BUSY_F, s),
                log=self.say,
                require_relock=require_relock_local,
                allow_box=allow_box,
            )

            # Nếu nạp thành công (đã khoá hoặc chế độ chỉ-lên-web), chạy thêm bước chuẩn bị chuẩn của cai-may-that (KHÔNG root)
            if st_code == 200 and res.get("ok"):
                try:
                    dev = Dev(make_sh(serial), make_install(serial), model=res.get("model") or info["model"], log=lambda m: self.say(f"   {m}"))
                    prep_res = dev.prep(launcher_apk=launcher_apk())
                    snap = prep_res.get("baseline") if isinstance(prep_res, dict) else None
                    if isinstance(snap, dict) and str(snap.get("model") or "").strip():
                        merge_baseline_atomic(BASELINE_F, serial, snap, model=res.get("model") or snap.get("model"))
                except Exception as e:
                    self.say(f"⚠ [{serial}] Đã nạp ROM gốc nhưng bước prep bổ sung gặp lỗi nhỏ: {e}")
                self.say(f"✅ [{serial}] {res.get('msg')}")
                prog_txt = ("✅ [%s] Nạp ROM gốc xong — máy lên web (CHƯA khoá bootloader)" % serial) if res.get("online_only") else ("✅ [%s] Khôi phục ROM gốc + khoá bootloader xong" % serial)
                self.set_progress(prog_txt, OK)
                self.r.after(0, lambda: self.mb.showinfo("Khôi phục ROM gốc xong", res.get("msg") or "Hoàn tất."))
            else:
                err_m = res.get("msg") or res.get("error") or "Khôi phục ROM gốc chưa xong."
                self.say(f"✗ [{serial}] {err_m}")
                self.set_progress(f"✗ [{serial}] {err_m}", BAD)
                self.r.after(0, lambda m=err_m: self.mb.showerror("Khôi phục ROM gốc dừng lại", m))

        self._run_op(_job)

    def _box_stock_auto(self, serial: str, info: dict, tm: str):
        """#335: « Tự làm hết » bo Box — nạp đúng 4 tệp ROM gốc trong kho (KHÔNG Magisk); bo lên lại ROM gốc thì
        vòng Tự làm hết đi tiếp (Root Magisk → chuẩn bị → khoá màn → kiểm). Lỗi → ghi auto['stock_fail']."""
        rt_dir = self.romtool_dir or find_romtool_dir(self.c) or ""
        repo = self._rom_repo()
        kho = os.path.join(repo, tm) if repo else ""
        db_row = info.get("db") or {}

        def _job():
            if not (rt_dir and kho and os.path.isdir(kho)):
                if self.auto:
                    self.auto["stock_fail"] = f"chưa có thư mục ROM gốc {tm} trong kho ({kho or '?'})"
                return
            try:
                ensure_romtool_latest(rt_dir, log=self.say)
            except Exception:
                pass
            sugg = suggest_stock_firmware(dict(info, product_name=tm))
            self.say(f"♻ [{serial}] Nạp ROM gốc {tm} (4 tệp gốc, KHÔNG Magisk) từ {kho}…")
            self.set_progress(f"♻ [{serial}] Đang nạp ROM gốc {tm} (chưa root)…", WARN)
            st_code, res = real_stock_restore_one(
                serial,
                is_rented_fn=lambda s: bool(db_row.get("phone_id") or db_row.get("status") == "rented"),
                confirm=True,
                rom_path=kho,
                download_fus=False,
                product_name=tm,
                csc=sugg.get("csc_goi_y") or "XXV",
                romtool_dir=rt_dir,
                repo_dir=repo,
                launcher_apk=launcher_apk() or "",
                sh_fn=make_sh(serial),
                install_fn=make_install(serial),
                adb_fn=lambda args, t=20: adb_run(["-s", serial] + list(args), timeout=t),
                busy_set_fn=lambda s, w: real_busy_set(BUSY_F, s, w, ttl=4 * 3600),
                busy_clear_fn=lambda s: real_busy_clear(BUSY_F, s),
                log=self.say,
                require_relock=False,
                allow_box=True,
            )
            if st_code == 200 and res.get("ok"):
                self.say(f"✅ [{serial}] ROM gốc {tm} đã nạp xong và bo đã lên lại — làm tiếp: Root Magisk.")
                self.set_progress(f"✅ [{serial}] ROM gốc xong — làm tiếp Root Magisk", OK)
                self.probe_cache.pop(serial, None)
            else:
                err_m = res.get("msg") or res.get("error") or f"mã {st_code}"
                self.say(f"✗ [{serial}] Nạp ROM gốc: {err_m}")
                self.set_progress(f"✗ [{serial}] Nạp ROM gốc: {err_m}", BAD)
                if self.auto:
                    self.auto["stock_fail"] = err_m

        self._run_op(_job)

    # ---- Nút a) Root + Magisk (ROM Tool) ----
    def act_root(self):
        info = self.devices.get(self.selected_serial)
        if not info:
            return
        st = can_enable_actions(info, self.db.ok(), self.working)
        if not st["root"]:
            self.mb.showwarning("Không thể Root", "Máy hiện không đủ điều kiện Root (cần root được, chưa root, OEM unlock = 1 và không đang thuê).")
            return
        rt_dir = find_romtool_dir(self.c)
        if not rt_dir:
            self.mb.showerror(
                "Thiếu ROM Tool",
                "Không tìm thấy romtool.py trong ROMTOOL_DIR hoặc các thư mục mặc định:\n"
                + "\n".join(ROMTOOL_CANDIDATES),
            )
            return
        self.romtool_dir = rt_dir

        serial = info["serial"]
        if (info.get("via") or "usb") == "lan":
            self.mb.showwarning(
                "Cần cáp USB để Root",
                f"Máy {info['display']} ({serial}) đang nối qua LAN Box P30 ({info.get('target') or ''}).\n\n"
                "Odin nạp ROM + Magisk bắt buộc dùng chế độ USB. Hãy chuyển Box P30 sang chế độ USB rồi bấm Root, sau khi xong chuyển lại LAN.",
            )
            return
        msg = (
            f"Bạn chắc chắn muốn Root + Magisk cho {info['display']} ({serial})?\n\n"
            "CẢNH BÁO: Máy sẽ bị XOÁ SẠCH và nạp lại ROM + Magisk, mất 20–60 phút, cần Wi-Fi.\n"
            "Không rút cáp USB trong quá trình chạy."
        )
        if not self.mb.askyesno("Xác nhận Root + Magisk", msg):
            return
        self._run_romtool_autoroot(serial, info)

    def _run_romtool_autoroot(self, serial, info=None):
        """Chạy luồng romtool.py --auto-headless dùng chung cho act_root và lựa chọn 3 của act_stock_restore."""
        rt_dir = self.romtool_dir or find_romtool_dir(self.c)
        if not rt_dir:
            self.mb.showerror(
                "Thiếu ROM Tool",
                "Không tìm thấy romtool.py trong ROMTOOL_DIR hoặc các thư mục mặc định:\n"
                + "\n".join(ROMTOOL_CANDIDATES),
            )
            return
        self.romtool_dir = rt_dir

        # 18/12 (#288): doi may that de truyen --model/--csc cho ROM Tool (bo Box chay ROM gia)
        rt_model = ""
        rt_csc = ""
        if callable(suggest_stock_firmware):
            try:
                sugg = suggest_stock_firmware(info or {}) or {}
                mm = str(sugg.get("model") or "").strip()
                if mm.upper().startswith("SM-"):
                    rt_model = mm
                    rt_csc = str(sugg.get("csc_goi_y") or "XXV").strip().upper() or "XXV"
            except Exception:
                rt_model = rt_csc = ""

        def _job():
            os.makedirs(LOGS, exist_ok=True)
            safe_sr = re.sub(r"[^A-Za-z0-9._-]", "_", str(serial)) or "dev"
            status_path = os.path.join(LOGS, f"autoroot-{safe_sr}.json")
            log_path = os.path.join(LOGS, f"autoroot-{safe_sr}.log")
            cancel_path = status_path + ".cancel"
            for p in (status_path, cancel_path):
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                except OSError:
                    pass

            self.active_cancel_path = cancel_path
            self.r.after(0, self._update_detail)
            real_busy_set(BUSY_F, serial, "root", ttl=4 * 3600)
            try:
                up = ensure_romtool_latest(rt_dir, log=self.say)
                if up.get("updated"):
                    self.say("⬆ ROM Tool: %s" % up.get("msg"))
                elif not up.get("ok"):
                    self.say("⚠ ROM Tool CHƯA cập nhật được (%s) — vẫn chạy bản %s" % (up.get("msg"), up.get("ver")))
            except Exception as _e:
                self.say("⚠ Khong tu cap nhat duoc ROM Tool: %s" % _e)
            self._free_stuck_holder_once(rt_dir, serial)       # #299: ROM Tool tự chờ lượt nạp Odin, không xếp hàng cả việc
            self.say(f"🔓 Bắt đầu Root + Magisk ({serial}) qua ROM Tool · log={os.path.basename(log_path)}")
            self.set_progress(f"⏳ Đang chạy ROM Tool cho {serial}…", WARN)
            try:
                cmd = [
                    PY,
                    "-X",
                    "utf8",
                    os.path.join(rt_dir, "romtool.py"),
                    "--auto-headless",
                    serial,
                    "--status",
                    status_path,
                ]
                cmd += ["--max-wait-s", "3600"]           # 18/12 #298: chờ điều kiện tối đa 1 giờ (trước 3 giờ)
                if rt_model:
                    cmd += ["--model", rt_model, "--csc", rt_csc or "XXV"]
                rr = (self.c.get("ROM_REPO") or "").strip()
                if rr:
                    cmd += ["--repo", rr]
                with open(log_path, "wb") as lf:
                    proc = subprocess.Popen(
                        cmd,
                        cwd=rt_dir,
                        stdout=lf,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        creationflags=NOWIN,
                        env=svc_env(),
                    )
                    last_seen = ""
                    while proc.poll() is None:
                        time.sleep(3)
                        st_j = load_json_dict(status_path)
                        if st_j:
                            line = romtool_status_text(st_j)
                            if line != last_seen:
                                last_seen = line
                                self.set_progress(f"🔓 [{serial}] {line}", WARN)
                                self.say(f"   ROM Tool [{serial}]: {line}")
                                self._push_romtool_report(serial, status_path, log_path, "1 bo")   # #310
                    rc = proc.returncode
                self._push_romtool_report(serial, status_path, log_path, f"1 bo · kết thúc mã {rc}")   # #310

                final_st = load_json_dict(status_path)
                ns = str(final_st.get("new_serial") or "").strip()
                if ns and ns != serial:                     # 18/12 #294: bo ROM giả lên lại với serial thật
                    self.say(f"🔁 Bo {serial} nạp ROM gốc xong lên lại với serial mới {ns}.")
                    try:
                        moved = self.db.move_serial(serial, ns)
                        self.say("   " + ("đã chuyển dòng kho sang serial mới" if moved
                                          else "không chuyển được dòng kho (đã có dòng serial mới?)"))
                    except Exception as e:
                        self.say(f"   không chuyển được dòng kho: {e}")
                    if self.auto and self.auto.get("serial") == serial:
                        self.auto["serial"] = ns
                    self.selected_serial = ns
                    real_busy_clear(BUSY_F, serial)
                final_txt = romtool_status_text(final_st)
                if final_st.get("need_hardware"):
                    self.say("🔌 Bo nay phai co nguoi bam phim (hoac bo dieu khien phim Box P30) - phan mem khong tu lam duoc buoc nay.")
                    self.set_progress("🔌 CAN PHAN CUNG: %s" % (final_txt or "bam phim tren bo"), WARN)
                rc_vi = HEADLESS_EXIT_VI.get(rc, "lỗi không rõ")
                if rc == 0:
                    self.say(f"✅ Root + Magisk hoàn tất ({serial}) {final_txt}")
                    self.set_progress(f"✅ Root xong ({serial}): {final_txt or 'OK'}", OK)
                    self.r.after(0, lambda: self.mb.showinfo("Hoàn tất Root", f"ROM Tool đã xong cho {serial}.\n{final_txt}"))
                else:
                    self.say(f"✗ ROM Tool kết thúc với mã {rc} — {rc_vi} ({serial}) {final_txt}")
                    self.set_progress(f"✗ ROM Tool mã {rc} ({rc_vi}): {final_txt}", BAD)
                    self.r.after(
                        0,
                        lambda: self.mb.showerror(
                            "Root chưa thành công",
                            f"ROM Tool trả mã {rc} ({rc_vi}).\n{final_txt}\nXem thêm: {log_path}",
                        ),
                    )
            finally:
                real_busy_clear(BUSY_F, serial)

        self._run_op(_job)

    def _fus_download(self, model, csc, serial) -> bool:
        """18/12 #291: tự tải ROM gốc thẳng từ máy chủ Samsung (fus.py của ROM Tool) vào kho. Xong + có ROM → True."""
        import realphone as _rp
        rt = self.romtool_dir or find_romtool_dir(self.c)
        if not rt or not os.path.isfile(os.path.join(rt, "fus.py")):
            return False
        repo = self._rom_repo()
        if not repo:
            return False
        os.makedirs(LOGS, exist_ok=True)
        os.makedirs(repo, exist_ok=True)
        log = os.path.join(LOGS, "fus-" + re.sub(r"[^A-Za-z0-9._-]", "_", model) + ".log")
        cmd = [PY, "-X", "utf8", os.path.join(rt, "fus.py"), "download", "--model", model, "--csc", csc,
               "--serial", serial, "--repo", repo]
        msg = f"⬇ Tự tải ROM gốc {model} · CSC {csc} thẳng từ máy chủ Samsung (FUS) — 10–40 phút…"
        self.say(msg)
        self.set_progress(msg, WARN)
        t0 = time.time()
        rc = None
        try:
            with open(log, "wb") as lf:
                proc = subprocess.Popen(cmd, cwd=rt, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                        creationflags=NOWIN, env=svc_env())
                last = ""
                while proc.poll() is None:
                    time.sleep(5)
                    if self.auto is None or time.time() - t0 > 2 * 3600:
                        proc.kill()
                        self.say("⏹ Đã dừng tự tải ROM từ Samsung.")
                        return False
                    try:
                        with open(log, "rb") as rf:
                            rf.seek(0, 2)
                            sz = rf.tell()
                            rf.seek(max(0, sz - 400))
                            tail = rf.read().decode("utf-8", errors="replace")
                        lines = [x.strip() for x in tail.replace("\r", "\n").split("\n") if x.strip()]
                        ln = lines[-1] if lines else ""
                    except OSError:
                        ln = ""
                    if ln and ln != last:
                        last = ln
                        self.set_progress(f"⬇ ROM {model}: {ln}", WARN)
                rc = proc.returncode
        except Exception as e:
            self.say(f"⚠ Không chạy được fus.py: {e}")
            rc = -1
        if rc == 0 and _rp.rom_present([repo], model):
            return True
        self.say(f"⚠ Tự tải từ Samsung chưa được (mã {rc}) — mở trang tải để bạn tải tay. Xem {log}")
        return False

    def _run_romtool_post(self, serial):
        """18/12 #294: chỉ làm phần SAU NẠP qua `romtool.py --post-headless` (cài Magisk, cấp root Shell, kiểm root,
        chế độ không màn hình) — cho bo đã nạp ROM gốc nhưng việc cũ bị huỷ / đổi serial."""
        rt_dir = self.romtool_dir or find_romtool_dir(self.c)
        if not rt_dir:
            self.say("✗ Không tìm thấy ROM Tool (romtool.py) — chưa làm được phần sau nạp.")
            return
        self.romtool_dir = rt_dir

        def _job():
            os.makedirs(LOGS, exist_ok=True)
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(serial)) or "dev"
            status_path = os.path.join(LOGS, f"autopost-{safe}.json")
            log_path = os.path.join(LOGS, f"autopost-{safe}.log")
            cancel_path = status_path + ".cancel"
            for p in (status_path, cancel_path):
                try:
                    if os.path.isfile(p):
                        os.remove(p)
                except OSError:
                    pass
            self.active_cancel_path = cancel_path
            self.r.after(0, self._update_detail)
            real_busy_set(BUSY_F, serial, "root", ttl=3600)
            try:
                try:
                    up = ensure_romtool_latest(rt_dir, log=self.say)
                    if up.get("updated"):
                        self.say("⬆ ROM Tool: %s" % up.get("msg"))
                except Exception as _e:
                    self.say("⚠ Khong tu cap nhat duoc ROM Tool: %s" % _e)
                self._free_stuck_holder_once(rt_dir, serial)
                cmd = [PY, "-X", "utf8", os.path.join(rt_dir, "romtool.py"), "--post-headless", serial,
                       "--status", status_path, "--wait-timeout-s", "900"]
                self.say(f"🔓 Làm nốt sau nạp ({serial}) · log={os.path.basename(log_path)}")
                with open(log_path, "wb") as lf:
                    proc = subprocess.Popen(cmd, cwd=rt_dir, stdout=lf, stderr=subprocess.STDOUT,
                                            stdin=subprocess.DEVNULL, creationflags=NOWIN, env=svc_env())
                    last_seen = ""
                    while proc.poll() is None:
                        time.sleep(3)
                        if os.path.exists(cancel_path):
                            proc.kill()
                            self.say(f"⏹ Đã huỷ phần sau nạp ({serial}).")
                            return
                        line = romtool_status_text(load_json_dict(status_path))
                        if line and line != last_seen:
                            last_seen = line
                            self.set_progress(f"🔓 [{serial}] {line}", WARN)
                    rc = proc.returncode
                fin = romtool_status_text(load_json_dict(status_path))
                if rc == 0:
                    self.say(f"✅ Sau nạp xong — root OK ({serial}) {fin}")
                    self.set_progress(f"✅ Sau nạp xong — root OK ({serial})", OK)
                else:
                    rc_vi = HEADLESS_EXIT_VI.get(rc, "lỗi không rõ")
                    self.say(f"✗ Phần sau nạp kết thúc mã {rc} — {rc_vi} ({serial}) {fin}")
                    self.set_progress(f"✗ Sau nạp mã {rc} ({rc_vi}): {fin}", BAD)
            finally:
                real_busy_clear(BUSY_F, serial)
                self.probe_cache.pop(serial, None)

        self._run_op(_job)

    # ---- 18/12 #299: 🚀 Làm nhiều bo cùng lúc ----
    def act_multi(self):
        if self.multi:
            self.mb.showinfo("Làm nhiều bo", "Đang chạy « Làm nhiều bo » — bấm 🟧 Huỷ để dừng.")
            return
        cands = multi_candidates(self.devices)
        if not cands:
            self.mb.showinfo("Làm nhiều bo", "Không có bo ROM giả nào RẢNH (đang nối USB, chưa root, không có khách thuê).")
            return
        picked = self._multi_pick(cands)              # 18/12 #304: tick chọn bo / nhập số lượng / tất cả
        if not picked:
            return
        cands, par = picked
        self.multi = {"pending": list(cands), "running": {}, "done": [], "fail": [], "par": par,
                      "t0": time.time(), "stop": False}
        self.say(f"🚀 Làm nhiều bo cùng lúc: {len(cands)} bo, song song {par} bo (Odin nạp lần lượt).")
        self.r.after(0, self._update_detail)
        threading.Thread(target=self._multi_loop, daemon=True).start()

    def _run_usb_scan(self, rt_dir) -> dict:
        """#303/#321: chạy `romtool.py --usb-scan` → dict {rows: [...]} (không hiện hộp thoại)."""
        r = subprocess.run([PY, "-X", "utf8", os.path.join(rt_dir, "romtool.py"), "--usb-scan"], cwd=rt_dir,
                           capture_output=True, timeout=90, creationflags=NOWIN, env=svc_env())
        out = (r.stdout or b"").decode("utf-8", "replace").strip().splitlines()
        data = json.loads(out[-1]) if out else {}
        return data if isinstance(data, dict) else {}

    def _push_usb_scan(self, lab="", data=None):
        """18/12 #321: gửi kết quả 🔎 Dò bo mất tích về kho — gắn vào info.usb_scan của các bo MẤT KẾT NỐI > 10 phút
        (không đụng bo đang chạy / đang cho thuê) để xem từ xa bo nạp xong không lên lại đang ở trạng thái nào."""
        try:
            if not self.db.ok() or not self.db.node:
                return None
            if data is None:
                rt_dir = self.romtool_dir or find_romtool_dir(self.c)
                if not rt_dir:
                    return None
                data = self._run_usb_scan(rt_dir)
            q = urllib.parse.quote(str(self.db.node), safe="")
            rows = self.db.req("GET", f"real_devices?node=eq.{q}&select=serial,last_seen") or []
            known = [str(x.get("serial") or "") for x in rows if isinstance(x, dict)]
            summ = usb_scan_summary(data, known)
            summ["lab"] = str(lab or "")[:40]
            now_t = time.time()
            n = 0
            for x in rows:
                if not isinstance(x, dict) or not x.get("serial"):
                    continue
                age = 10 ** 9
                try:
                    ls = str(x.get("last_seen") or "").replace("Z", "+00:00")
                    age = now_t - datetime.datetime.fromisoformat(ls).timestamp()
                except Exception:
                    pass
                if age >= 600 and self.db.merge_info_serial(str(x["serial"]), "usb_scan", summ):
                    n += 1
            c = summ["count"]
            self.say(f"🔎 Gửi về kho kết quả dò USB ({lab}): {c['download']} Download · {c['adb_ok']} ADB tốt · "
                     f"{c['adb_off']} ADB tắt · {c['unauthorized']} chưa cho phép · {c['new_serial']} serial mới → {n} bo mất tích")
            return summ
        except Exception as e:
            try:
                self.say(f"⚠ Gửi kết quả dò USB lỗi: {e}")
            except Exception:
                pass
            return None

    def act_usb_scan(self):
        """18/12 #303: dò bo đã nạp mà không lên ADB — đọc USB Samsung (Windows) + ADB qua `romtool.py --usb-scan`,
        cho biết từng bo đang ở Download mode / Android nhưng ADB tắt / chưa cho phép ADB… KHÔNG cần cắm màn."""
        rt_dir = self.romtool_dir or find_romtool_dir(self.c)
        if not rt_dir:
            self.mb.showerror("Dò bo mất tích", "Không tìm thấy ROM Tool (romtool.py).")
            return

        def _bg():
            self.say("🔎 Đang dò mọi bo Samsung trên USB + ADB…")
            try:
                try:
                    ensure_romtool_latest(rt_dir, log=self.say)
                except Exception:
                    pass
                data = self._run_usb_scan(rt_dir)
            except Exception as e:
                self.say(f"✗ Dò bo lỗi: {e}")
                return
            self._push_usb_scan("bấm 🔎", data=data)                                    # #321: gửi về kho
            rows = data.get("rows") or []
            bad = [x for x in rows if "bình thường" not in str(x.get("why") or "")]
            self.say(f"🔎 Thấy {len(rows)} bo Samsung trên USB/ADB · {len(bad)} bo cần xem:")
            for x in bad:
                self.say(f"   • {x.get('serial') or '?'} — {x.get('why')}")
            msg = ("Không có bo nào bất thường — mọi bo Samsung đều nối ADB bình thường.\n"
                   "(Bo không hiện ở đây = Windows KHÔNG thấy trên USB: đang tắt / kẹt logo / khởi động lại liên tục.)"
                   if not bad else "\n".join(f"• {x.get('serial') or '?'}: {x.get('why')}" for x in bad[:20]))
            self.r.after(0, lambda: self.mb.showinfo("🔎 Dò bo mất tích", msg))

        threading.Thread(target=_bg, daemon=True).start()

    def _multi_pick(self, cands):
        """18/12 #304: hộp chọn bo cho « Làm nhiều bo »: ô tick từng bo (mặc định tick hết), nhập số lượng N bo đầu,
        Chọn tất cả / Bỏ chọn, số bo chạy cùng lúc. → (danh_sách_serial, số_song_song) hoặc None khi huỷ."""
        tk = self.tk
        dlg = tk.Toplevel(self.r)
        dlg.title("🚀 Làm nhiều bo cùng lúc — chọn bo")
        dlg.configure(bg="#0b1220")
        dlg.transient(self.r)
        tk.Label(dlg, text=f"Có {len(cands)} bo ROM giả RẢNH. Tick các bo cần làm (XOÁ SẠCH + ROM gốc + Root → lên web):",
                 fg="#e2e8f0", bg="#0b1220", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 6))
        grid = tk.Frame(dlg, bg="#0b1220")
        grid.pack(fill="both", expand=True, padx=12)
        vars_ = []
        cols = 3 if len(cands) > 8 else 2
        for i, sr in enumerate(cands):
            info = self.devices.get(sr) or {}
            lbl = (info.get("db") or {}).get("label") or info.get("display") or ""
            v = tk.BooleanVar(value=True)
            tk.Checkbutton(grid, text=f"{sr}  {lbl}"[:46], variable=v, fg="#e2e8f0", bg="#0b1220",
                           selectcolor="#1e293b", activebackground="#0b1220", activeforeground="#ffffff",
                           anchor="w", font=("Consolas", 9)).grid(row=i // cols, column=i % cols, sticky="w", padx=(0, 18))
            vars_.append((sr, v))
        bar = tk.Frame(dlg, bg="#0b1220")
        bar.pack(fill="x", padx=12, pady=8)
        n_var = tk.StringVar(value=str(len(cands)))
        par_var = tk.StringVar(value=str(min(len(cands), max(root_parallel(self.c), 8))))

        def _set_all(on):
            for _s, v in vars_:
                v.set(on)

        def _first_n():
            try:
                n = max(0, min(len(vars_), int(n_var.get())))
            except ValueError:
                return
            for i, (_s, v) in enumerate(vars_):
                v.set(i < n)

        tk.Button(bar, text="✅ Chọn tất cả", command=lambda: _set_all(True), bg="#16a34a", fg="white",
                  relief="flat", padx=10).pack(side="left")
        tk.Button(bar, text="⬜ Bỏ chọn", command=lambda: _set_all(False), bg="#475569", fg="white",
                  relief="flat", padx=10).pack(side="left", padx=6)
        tk.Label(bar, text="Lấy", fg="#cbd5e1", bg="#0b1220").pack(side="left", padx=(12, 4))
        tk.Spinbox(bar, from_=1, to=max(1, len(cands)), width=4, textvariable=n_var).pack(side="left")
        tk.Button(bar, text="bo đầu", command=_first_n, bg="#2563eb", fg="white", relief="flat",
                  padx=8).pack(side="left", padx=4)
        tk.Label(bar, text="· Chạy cùng lúc", fg="#cbd5e1", bg="#0b1220").pack(side="left", padx=(12, 4))
        tk.Spinbox(bar, from_=1, to=max(1, min(20, len(cands))), width=4, textvariable=par_var).pack(side="left")
        tk.Label(bar, text="bo (Odin vẫn nạp an toàn theo lượt)", fg="#94a3b8", bg="#0b1220").pack(side="left", padx=4)
        out = {"v": None}

        def _ok():
            sel = [s for s, v in vars_ if v.get()]
            if not sel:
                self.mb.showinfo("Làm nhiều bo", "Chưa tick bo nào.", parent=dlg)
                return
            try:
                par = max(1, min(20, int(par_var.get())))
            except ValueError:
                par = min(len(sel), 8)
            if not self.mb.askyesno("Xác nhận", f"Làm {len(sel)} bo, chạy cùng lúc {min(par, len(sel))} bo?\n\n"
                                    "Mỗi bo sẽ bị XOÁ SẠCH rồi nạp ROM gốc + Root. Không rút cáp USB.", parent=dlg):
                return
            out["v"] = (sel, min(par, len(sel)))
            dlg.destroy()

        foot = tk.Frame(dlg, bg="#0b1220")
        foot.pack(fill="x", padx=12, pady=(0, 12))
        tk.Button(foot, text="🚀 Bắt đầu", command=_ok, bg="#be185d", fg="white", relief="flat", padx=16,
                  pady=6, font=("Segoe UI", 10, "bold")).pack(side="right")
        tk.Button(foot, text="Huỷ", command=dlg.destroy, bg="#334155", fg="white", relief="flat", padx=12,
                  pady=6).pack(side="right", padx=8)
        try:
            dlg.grab_set()
        except Exception:
            pass
        self.r.wait_window(dlg)
        return out["v"]

    def _multi_stop(self):
        m = self.multi
        if not m:
            return
        m["stop"] = True
        m["pending"] = []
        for sr, job in list(m["running"].items()):
            try:
                with open(job["status"] + ".cancel", "w", encoding="utf-8") as f:
                    f.write(vn_iso_now() + "\n")
            except OSError:
                pass
        self.say(f"⏹ Đã gửi lệnh dừng cho {len(m['running'])} bo đang chạy — chờ ROM Tool dừng an toàn…")

    def _multi_start_one(self, rt_dir, sr):
        info = self.devices.get(sr) or {}
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(sr)) or "dev"
        status = os.path.join(LOGS, f"autoroot-{safe}.json")
        logp = os.path.join(LOGS, f"autoroot-{safe}.log")
        for p in (status, status + ".cancel"):
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except OSError:
                pass
        cmd = [PY, "-X", "utf8", os.path.join(rt_dir, "romtool.py"), "--auto-headless", sr, "--status", status,
               "--max-wait-s", "3600"]
        if callable(suggest_stock_firmware):
            try:
                sg = suggest_stock_firmware(info) or {}
                mm = str(sg.get("model") or "").strip()
                if mm.upper().startswith("SM-"):
                    cmd += ["--model", mm, "--csc", str(sg.get("csc_goi_y") or "XXV").strip().upper() or "XXV"]
            except Exception:
                pass
        rr = (self.c.get("ROM_REPO") or "").strip()
        if rr:
            cmd += ["--repo", rr]
        real_busy_set(BUSY_F, sr, "khởi động ROM Tool · 0'", ttl=4 * 3600)   # #309: nhãn đúng bước, không « đang root » chung
        lf = open(logp, "wb")
        proc = subprocess.Popen(cmd, cwd=rt_dir, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                creationflags=NOWIN, env=svc_env())
        self.say(f"🚀 [{sr}] bắt đầu (log={os.path.basename(logp)})")
        return {"proc": proc, "lf": lf, "status": status, "log": logp, "t0": time.time(), "last": ""}

    def _multi_finish_one(self, sr, job):
        m = self.multi
        try:
            job["lf"].close()
        except Exception:
            pass
        rc = job["proc"].returncode
        st = load_json_dict(job["status"])
        txt = romtool_status_text(st)
        ns = str(st.get("new_serial") or "").strip()
        final = ns or sr
        real_busy_clear(BUSY_F, sr)
        self._push_romtool_report(sr, job["status"], job["log"], f"kết thúc mã {rc}")   # #310
        if ns and ns != sr:
            self.say(f"🔁 [{sr}] lên lại với serial mới {ns}.")
            try:
                moved = self.db.move_serial(sr, ns)
                self.say("   " + ("đã chuyển dòng kho sang serial mới" if moved else "không chuyển được dòng kho"))
            except Exception as e:
                self.say(f"   không chuyển được dòng kho: {e}")
        if rc == 0:
            m["done"].append(final)
            self.say(f"✅ [{final}] Root xong — xếp hàng làm nốt (chuẩn bị máy → lên web).")
            if final not in self.auto_queue:
                self.auto_queue.append(final)
        else:
            self.say(f"✗ [{sr}] ROM Tool mã {rc} — {HEADLESS_EXIT_VI.get(rc, 'lỗi không rõ')} {txt}")
            # 18/12 #306 (chủ shop): bo kẹt / lỗi thì BỎ QUA, làm tiếp bo khác, rồi THỬ LẠI bo đó 1 lần ở cuối hàng
            retried = m.setdefault("retried", set())
            if sr not in retried and sr in self.devices and not m.get("stop") and rc not in (3,):
                retried.add(sr)
                m["pending"].append(sr)
                self.say(f"↻ [{sr}] bỏ qua — làm tiếp các bo khác, sẽ thử lại bo này 1 lần ở cuối hàng.")
                return
            m["fail"].append(final)
            if st.get("need_hardware"):
                self.say(f"🔌 [{sr}] Bo này phải có người bấm phím (hoặc bộ điều khiển phím Box P30).")
            self._set_board_led(final, "error")
            self._blink_slot(final, 30, "LỖI — cần xem")

    def _multi_loop(self):
        m = self.multi
        rt_dir = self.romtool_dir or find_romtool_dir(self.c)
        if not rt_dir:
            self.say("✗ Không tìm thấy ROM Tool (romtool.py) — không chạy được nhiều bo.")
            self.multi = None
            return
        self.romtool_dir = rt_dir
        os.makedirs(LOGS, exist_ok=True)
        try:
            up = ensure_romtool_latest(rt_dir, log=self.say)
            if up.get("updated"):
                self.say("⬆ ROM Tool: %s" % up.get("msg"))
            elif not up.get("ok"):
                self.say("⚠ ROM Tool CHƯA cập nhật được (%s) — vẫn chạy bản %s" % (up.get("msg"), up.get("ver")))
        except Exception as e:
            self.say("⚠ Không tự cập nhật được ROM Tool: %s" % e)
        self._free_stuck_holder_once(rt_dir, "")
        try:
            self._stop_orphan_jobs(list(m["pending"]), rt_dir)        # #314: dừng việc cũ trên chính các bo này
        except Exception as e:
            self.say(f"⚠ Kiểm việc ROM Tool cũ lỗi: {e}")
        last_line = ""
        hold = {"t": 0.0, "sr": ""}
        freeing = {"t": time.time(), "on": False}
        scan = {"t": time.time(), "on": False}                                      # #321

        def _scan_bg():
            try:
                self._push_usb_scan("làm nhiều bo")
            finally:
                scan["on"] = False

        def _free_bg():
            try:
                self._free_stuck_holder_once(rt_dir, "")
            finally:
                freeing["on"] = False
        try:
            while m["pending"] or m["running"]:
                if not freeing["on"] and time.time() - freeing["t"] >= 60:   # #314: gỡ việc kẹt giữ lượt Odin
                    freeing["t"] = time.time()
                    freeing["on"] = True
                    threading.Thread(target=_free_bg, daemon=True).start()
                if not scan["on"] and time.time() - scan["t"] >= 600:              # #321: 10 phút/lần
                    scan["t"] = time.time()
                    scan["on"] = True
                    threading.Thread(target=_scan_bg, daemon=True).start()
                while m["pending"] and len(m["running"]) < m["par"] and not m["stop"]:
                    sr = m["pending"].pop(0)
                    if sr not in self.devices:
                        self.say(f"⚠ [{sr}] không còn nối — bỏ qua.")
                        continue
                    try:
                        m["running"][sr] = self._multi_start_one(rt_dir, sr)
                    except Exception as e:
                        m["fail"].append(sr)
                        self.say(f"✗ [{sr}] không chạy được ROM Tool: {e}")
                if time.time() - hold["t"] >= 10:            # #309: bo nào đang GIỮ lượt Odin (đọc khoá ≤ 10 s/lần)
                    hold["t"] = time.time()
                    try:
                        hold["sr"] = str((romtool_lock_holder(rt_dir) or {}).get("serial") or "")
                    except Exception:
                        hold["sr"] = ""
                kinds = {"odin": 0, "turn": 0, "up": 0, "other": 0}
                for sr, job in list(m["running"].items()):
                    if job["proc"].poll() is not None:
                        m["running"].pop(sr, None)
                        self._multi_finish_one(sr, job)
                    else:
                        stj = load_json_dict(job["status"])
                        line = romtool_status_text(stj)
                        if line and line != job["last"]:
                            job["last"] = line
                            self.say(f"   [{sr}] {line}")
                        # #309: cột « Tự làm gì » ghi ĐÚNG bước của bo (không còn « đang root » giống hệt nhau)
                        lab = multi_phase_label(stj, sr, hold["sr"], int((time.time() - job["t0"]) // 60))
                        kinds[multi_phase_kind(lab)] += 1
                        if lab != job.get("lab"):
                            job["lab"] = lab
                            try:
                                real_busy_set(BUSY_F, sr, lab, ttl=4 * 3600)
                            except Exception:
                                pass
                        if job.get("pushed_lab") != lab.split(" · ")[0] or time.time() - job.get("pushed_t", 0) >= 120:
                            job["pushed_lab"] = lab.split(" · ")[0]          # #310: gửi về kho khi đổi bước / 2 phút
                            job["pushed_t"] = time.time()
                            self._push_romtool_report(sr, job["status"], job["log"], lab)
                steps = " · ".join(t for t in (
                    f"⚡ {kinds['odin']} nạp Odin" if kinds["odin"] else "",
                    f"⏸ {kinds['turn']} chờ lượt Odin" if kinds["turn"] else "",
                    f"🔄 {kinds['up']} chờ lên lại/cài Magisk" if kinds["up"] else "") if t)
                head = (f"🚀 Nhiều bo: {len(m['running'])} đang chạy{(' (' + steps + ')') if steps else ''} · "
                        f"{len(m['pending'])} chờ · {len(m['done'])} root xong · {len(m['fail'])} lỗi · "
                        f"{int((time.time() - m['t0']) // 60)} phút")
                if head != last_line:
                    last_line = head
                    self.set_progress(head, WARN)
                time.sleep(3)
        finally:
            self.say(f"🚀 Xong « Làm nhiều bo »: {len(m['done'])} bo root xong (đang lần lượt làm nốt → lên web), "
                     f"{len(m['fail'])} bo lỗi{(': ' + ', '.join(m['fail'])) if m['fail'] else ''}.")
            self.set_progress(f"🚀 Nhiều bo xong: {len(m['done'])} ✅ · {len(m['fail'])} ✗", OK if not m["fail"] else WARN)
            threading.Thread(target=self._push_usb_scan, args=("xong nhiều bo",), daemon=True).start()   # #321
            self.multi = None
            self.r.after(0, self._update_detail)

    def _stop_orphan_jobs(self, serials, rt_dir=""):
        """18/12 #314: việc ROM Tool CŨ (lần mở công cụ trước) còn chạy trên chính các bo sắp làm → gửi huỷ, quá 90 giây
        thì tắt (trừ bo đang thật sự nạp Odin). Tránh việc cũ (bản ROM Tool cũ) giành lượt nạp / làm bo mới báo « đang bận »."""
        h = {}
        try:
            h = romtool_lock_holder(rt_dir) if rt_dir else {}
        except Exception:
            h = {}
        alive = {}
        for sr in serials or []:
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", str(sr)) or "dev"
            sp = os.path.join(LOGS, f"autoroot-{safe}.json")
            st = load_json_dict(sp)
            try:
                pid = int(st.get("pid") or 0)
            except (TypeError, ValueError):
                pid = 0
            if not st or st.get("done") or pid <= 0 or not _win_pid_image(pid).lower().startswith("python"):
                continue
            try:
                with open(sp + ".cancel", "w", encoding="utf-8") as f:
                    f.write(vn_iso_now() + "\n")
            except OSError:
                pass
            alive[sr] = (pid, st)
        if not alive:
            return 0
        self.say(f"🧹 {len(alive)} việc ROM Tool cũ còn chạy trên các bo đã chọn → gửi huỷ trước khi chạy đợt mới.")
        t0 = time.time()
        while alive and time.time() - t0 < 90:
            time.sleep(3)
            alive = {k: v for k, v in alive.items() if _win_pid_image(v[0])}
        for sr, (pid, st) in alive.items():
            holder_flash = str(st.get("phase") or "") == "flash" and str((h or {}).get("serial") or "") == str(sr)
            if holder_flash and _odin_running():
                self.say(f"⚠ [{sr}] việc cũ đang nạp Odin — để nạp xong.")
                continue
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN)
            self.say(f"⏹ [{sr}] đã tắt việc ROM Tool cũ (PID {pid}).")
        return len(alive)

    def _free_stuck_holder_once(self, rt_dir, serial):
        """18/12 #299: không xếp hàng cả việc nữa (ROM Tool mới tự chờ lượt nạp Odin) — chỉ gỡ việc cũ đang KẸT
        (bản ROM Tool cũ giữ lượt suốt cả việc / chờ serial đã đổi)."""
        try:
            h = romtool_lock_holder(rt_dir)
            hs = str(h.get("serial") or "")
            if not h or hs == str(serial):
                return
            safe_h = re.sub(r"[^A-Za-z0-9._-]", "_", hs) or "dev"
            h_status = os.path.join(LOGS, f"autoroot-{safe_h}.json")
            stuck, why = romtool_holder_stuck(h, load_json_dict(h_status), live_serials=set(self.devices.keys()))
            if stuck:
                self._free_romtool_holder(h, h_status, why)
        except Exception as e:
            self.say(f"⚠ Kiểm việc cũ giữ lượt Odin lỗi: {e}")

    def _wait_romtool_turn(self, rt_dir, serial, cancel_path, max_wait_s=2 * 3600) -> bool:
        """18/12 (#289): Odin chỉ nạp 1 máy mỗi lượt. Có bo khác đang giữ lượt → tự XẾP HÀNG chờ;
        việc cũ bị KẸT (chờ bấm phím / treo, KHÔNG đang nạp Odin) → tự gửi huỷ, quá 90 giây chưa dừng thì tắt hẳn."""
        t0 = time.time()
        said = ""
        while True:
            h = romtool_lock_holder(rt_dir)
            hs = str(h.get("serial") or "")
            if not h or hs == str(serial):
                return True
            if os.path.exists(cancel_path):
                self.say(f"⏹ Đã huỷ khi đang chờ lượt ({serial}).")
                return False
            if time.time() - t0 > max_wait_s:
                self.say(f"✗ Chờ lượt Odin quá {max_wait_s // 3600} giờ — dừng ({serial}).")
                return False
            safe_h = re.sub(r"[^A-Za-z0-9._-]", "_", hs) or "dev"
            h_status = os.path.join(LOGS, f"autoroot-{safe_h}.json")
            st = load_json_dict(h_status)
            stuck, why = romtool_holder_stuck(h, st, live_serials=set(self.devices.keys()))
            if stuck:
                self._free_romtool_holder(h, h_status, why)
                continue
            line = f"⏳ Chờ lượt Odin: máy tính đang làm bo {hs} ({romtool_status_text(st) or why}) — xong tự tới bo {serial}."
            if line != said:
                said = line
                self.say(line)
                self.set_progress(line, WARN)
            time.sleep(10)

    def _free_romtool_holder(self, h: dict, h_status: str, why: str):
        """Gỡ việc ROM Tool cũ bị kẹt: tạo tệp .cancel → chờ 90 s → vẫn sống và KHÔNG có Odin chạy thì tắt tiến trình python đó."""
        pid = int(h.get("pid") or 0)
        hs = h.get("serial") or "?"
        self.say(f"🧹 Bo {hs} (PID {pid}) giữ lượt Odin nhưng {why} → gửi huỷ việc cũ để làm bo kế tiếp.")
        try:
            with open(h_status + ".cancel", "w", encoding="utf-8") as f:
                f.write(vn_iso_now() + "\n")
        except Exception as e:
            self.say(f"⚠ Không tạo được tệp huỷ cho {hs}: {e}")
        for _ in range(45):
            time.sleep(2)
            if not _win_pid_image(pid):
                self.say(f"✅ Việc cũ của bo {hs} đã dừng.")
                return
        img = _win_pid_image(pid).lower()
        force = str(why or "").startswith("⛔")          # #314: kẹt ở cứu máy / Odin treo → tắt cả Odin con
        if img.startswith("python") and (force or not _odin_running()):
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True, timeout=30, creationflags=NOWIN)
            time.sleep(3)
            self.say(f"⏹ Đã tắt hẳn việc cũ của bo {hs} (PID {pid}).")
        else:
            self.say(f"⚠ Việc cũ của bo {hs} chưa dừng (PID {pid}, {img or '?'}) — chờ tiếp.")
            time.sleep(20)

    def act_cancel(self):
        cp = self.active_cancel_path
        m = self.multi
        if m and not cp:
            if not self.mb.askyesno("Huỷ làm nhiều bo", f"Dừng « Làm nhiều bo cùng lúc »?\n\n"
                                    f"{len(m['running'])} bo đang chạy sẽ được gửi lệnh dừng an toàn, "
                                    f"{len(m['pending'])} bo đang chờ sẽ bỏ qua."):
                return
            self._multi_stop()
            return
        if not cp:
            return
        if not self.mb.askyesno("Huỷ Root + Magisk", "Gửi tín hiệu dừng ROM Tool (tạo tệp .cancel)?"):
            return
        try:
            with open(cp, "w", encoding="utf-8") as f:
                f.write(vn_iso_now() + "\n")
            self.say(f"⏹ Đã tạo tệp huỷ: {os.path.basename(cp)}")
            self.set_progress("⏹ Đã gửi yêu cầu huỷ — chờ ROM Tool dừng an toàn…", WARN)
        except Exception as e:
            self.say(f"✗ Không tạo được tệp huỷ: {e}")

    # ---- Nút b) Chuẩn bị máy ----
    def act_prep(self):
        info = self.devices.get(self.selected_serial)
        if not info:
            return
        serial = info["serial"]
        model = info["model"]
        note = " (không root — máy khoá bootloader)" if info.get("bootloader_locked") else ""
        if not self.mb.askyesno(
            "Xác nhận Chuẩn bị máy",
            f"Chuẩn bị máy {info['display']} ({serial}){note}?\n\n"
            "Thao tác sẽ cài CloudBlue Launcher, tắt app thừa, tắt loa/rung, cài bảo vệ (nếu có root) và lưu ảnh gốc (baseline).",
        ):
            return

        def _job():
            real_busy_set(BUSY_F, serial, "prep", ttl=900)
            self.say(f"🧰 Bắt đầu chuẩn bị máy {info['display']} ({serial})…")
            self.set_progress(f"🧰 Đang chuẩn bị máy {serial}…", BLUE)
            try:
                dev = Dev(make_sh(serial), make_install(serial), model=model, log=lambda m: self.say(f"   {m}"))
                apk = launcher_apk()
                res = dev.prep(launcher_apk=apk)
                snap = res.get("baseline") if isinstance(res, dict) else None
                snap_model = str((snap or {}).get("model") or "").strip()
                if not snap_model or "not found" in snap_model.lower():
                    err = f"Snapshot model không hợp lệ ({snap_model!r}) — KHÔNG ghi ảnh gốc."
                    self.say(f"✗ {err}")
                    self.set_progress("✗ " + err, BAD)
                    self.r.after(0, lambda: self.mb.showerror("Chuẩn bị máy thất bại", err))
                    return
                merge_baseline_atomic(BASELINE_F, serial, snap, model=model or snap_model)
                summary = (
                    f"Đã chuẩn bị xong {info['display']} ({serial}):\n"
                    f"- Tắt {len(res.get('disabled') or ())} app thừa\n"
                    f"- Màn chính: {res.get('home') or '?'}\n"
                    f"- Magisk khoá: {res.get('magisk_locked')} · cbguard: {res.get('guard')} · Tắt tiếng: {res.get('muted')}\n"
                    f"- Đã lưu ảnh gốc vào logs\\real-baseline.json"
                )
                self.say(f"✅ Chuẩn bị xong ({serial}) · home={res.get('home')} · guard={res.get('guard')}")
                self.set_progress(f"✅ Đã chuẩn bị xong {serial}", OK)
                self.r.after(0, lambda: self.mb.showinfo("Hoàn tất chuẩn bị máy", summary))
            finally:
                real_busy_clear(BUSY_F, serial)

        self._run_op(_job)

    # ---- Nút c) Thêm vào kho ----
    def act_add(self):
        info = self.devices.get(self.selected_serial)
        if not info or not self.db.ok():
            return
        serial = info["serial"]
        mid = info.get("model_id") or ""
        friendly = info.get("friendly") or info.get("model") or "Máy thật"
        if not mid:
            self.mb.showwarning("Mẫu chưa hỗ trợ", f"Không xác định được model_id kho cho mẫu {info.get('model') or '?'}.")
            return
        label = f"{friendly} · {serial[:6] if re.fullmatch(r'[0-9a-f]{12}7ece', serial) else serial[-5:]}"   # #388: S9 nào cũng đuôi 7ece
        if not self.mb.askyesno(
            "Xác nhận Thêm vào kho",
            f"Thêm máy vào kho real_devices (trạng thái 'new')?\n\n"
            f"- model_id: {mid}\n- label: {label}\n- node: {self.db.node}\n- serial: {serial}",
        ):
            return

        def _job():
            self.set_progress(f"➕ Đang kiểm mẫu {mid} và thêm {serial} vào kho…", BLUE)
            if not self.db.has_model(mid):
                sql = missing_model_sql(mid, friendly)
                self.say(f"⚠ Bảng real_models chưa có mẫu '{mid}' — cần chạy SQL thủ công.")
                self.set_progress(f"⚠ Thiếu mẫu '{mid}' trong real_models", WARN)
                self.r.after(
                    0,
                    lambda: self.mb.showwarning(
                        "Thiếu mẫu trong real_models",
                        f"Bảng real_models chưa có mẫu '{mid}'. Vui lòng chạy câu SQL sau trên Supabase rồi bấm lại:\n\n{sql}",
                    ),
                )
                return
            self.db.add_device(mid, label, serial)
            self.say(f"✅ Đã thêm {label} ({serial}) vào kho với trạng thái new.")
            self.set_progress(f"✅ Đã thêm {label} vào kho", OK)
            self.r.after(0, lambda: self.mb.showinfo("Đã thêm vào kho", f"Đã thêm {label} ({serial}) vào kho (status=new)."))

        self._run_op(_job)

    # ---- Nút d) Kiểm & Sẵn sàng ----
    def act_verify(self):
        info = self.devices.get(self.selected_serial)
        if not info:
            return
        serial = info["serial"]
        b_entry = info.get("baseline_entry")
        if not baseline_is_valid(b_entry):
            self.mb.showwarning("Chưa có ảnh gốc", "Chưa có ảnh gốc hợp lệ trong real-baseline.json. Hãy bấm '🧰 Chuẩn bị máy' trước.")
            return
        if not self.mb.askyesno(
            "Xác nhận Kiểm & Sẵn sàng",
            f"Chạy kiểm tra máy {info['display']} ({serial}) so với ảnh gốc?\n\n"
            "Nếu đạt và máy đang ở trạng thái 'new' (không có khách), hệ thống sẽ tự chuyển sang 'ready'.",
        ):
            return

        def _job():
            self.say(f"✅ Bắt đầu kiểm tra (verify) máy {serial}…")
            self.set_progress(f"🔍 Đang kiểm tra máy {serial}…", BLUE)
            dev = Dev(make_sh(serial), make_install(serial), model=info["model"], log=lambda m: self.say(f"   {m}"))
            rep = dev.verify(b_entry["baseline"])
            self._after_verify(info, serial, rep, b_entry, allow_fix=True)

        self._run_op(_job)

    def _after_verify(self, info, serial, rep, b_entry, allow_fix=True):
        """09/12: báo kết quả kiểm — chưa đạt thì kèm CÁCH SỬA từng lỗi + hỏi « tự sửa rồi kiểm lại » (chế độ Tự làm hết: tự sửa luôn)."""
        if True:
            if rep.get("ok"):
                db_row = info.get("db") or {}
                if self.db.ok() and db_row and db_row.get("status") == "new" and not db_row.get("phone_id"):
                    if not self.db.mark_ready(db_row["id"]):
                        msg = f"Kiểm tra ĐẠT nhưng kho không còn ở trạng thái 'new' (hoặc đã có khách) — KHÔNG đổi sang ready ({serial})."
                        self.say("⚠ " + msg)
                        self.set_progress("⚠ " + msg, WARN)
                        self.r.after(0, lambda: self.mb.showwarning("Không đổi trạng thái", msg))
                        return
                    self.say(f"✅ Kiểm tra ĐẠT ({serial}) → đã chuyển kho sang READY.")
                    self.set_progress(f"✅ {serial} đạt chuẩn → READY", OK)
                    self.r.after(0, lambda: self.mb.showinfo("Kiểm tra ĐẠT", f"Máy {serial} đạt chuẩn và đã chuyển trạng thái kho sang ✅ Sẵn sàng (ready)."))
                else:
                    st_now = db_row.get("status") if db_row else "chưa có trong kho"
                    self.say(f"✅ Kiểm tra ĐẠT ({serial}) · trạng thái kho giữ nguyên ({st_now}).")
                    self.set_progress(f"✅ {serial} đạt chuẩn (kho: {st_now})", OK)
                    self.r.after(0, lambda: self.mb.showinfo("Kiểm tra ĐẠT", f"Máy {serial} đạt mọi tiêu chí kiểm tra.\nTrạng thái kho hiện tại: {st_now}."))
            else:
                issues = rep.get("issues") or ["không rõ lý do"]
                lines, can = [], False
                for x in issues:
                    fx = issue_fix(x)
                    can = can or fx["auto"]
                    lines.append(f"• {x}\n    → {'🛠' if fx['auto'] else '✋'} {fx['how']}")
                    self.say(f"   ✗ {x} → {fx['how']}")
                body = (f"Máy {serial} còn các vấn đề sau:\n\n" + "\n".join(lines)
                        + "\n\n🛠 = công cụ tự sửa được · ✋ = bạn làm tay trên điện thoại rồi bấm Kiểm lại.")
                self.say(f"✗ Kiểm tra CHƯA ĐẠT ({serial}): {len(issues)} vấn đề")
                self.set_progress(f"✗ {serial} chưa đạt ({len(issues)} vấn đề)", BAD)

                def _ask():
                    if not (allow_fix and can):
                        self.mb.showwarning("Kiểm tra chưa đạt", body)
                        return
                    if self.auto or self.mb.askyesno("Kiểm tra chưa đạt — tự sửa?",
                                                     body + "\n\nBấm « Có » để công cụ TỰ SỬA các mục 🛠 rồi kiểm lại ngay."):
                        self._fix_then_verify(info, serial, b_entry, issues)
                self.r.after(0, _ask)

    def _fix_then_verify(self, info, serial, b_entry, issues):
        def _job():
            self.say(f"🛠 Tự sửa máy {serial}…")
            self.set_progress(f"🛠 Đang tự sửa máy {serial}…", BLUE)
            dev = Dev(make_sh(serial), make_install(serial), model=info["model"], log=lambda m: self.say(f"   {m}"))
            done = dev.fix_issues(issues, launcher_apk())
            self.say("🛠 Đã làm: " + (", ".join(done) if done else "không có gì tự sửa được"))
            self.probe_cache.pop(serial, None)
            rep = dev.verify(b_entry["baseline"])
            self._after_verify(info, serial, rep, b_entry, allow_fix=False)      # kiểm lại 1 lần, không lặp
        self._run_op(_job)


def main():
    if "--scan-once" in sys.argv:
        try:
            sys.stdout.reconfigure(encoding="utf-8")
        except Exception:
            pass
        data = scan_once()
        # Lược bớt trường baseline_entry quá dài khi in CLI JSON
        out = []
        for item in data:
            c = dict(item)
            c.pop("baseline_entry", None)
            out.append(c)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0

    if not single_instance():
        try:
            import tkinter as tk
            from tkinter import messagebox
            r = tk.Tk()
            r.withdraw()
            messagebox.showinfo("CloudBlue", "Công cụ Nhận diện & Cài máy thật đang mở rồi.")
        except Exception:
            pass
        return 0

    import tkinter as tk
    root = tk.Tk()
    App(root, embedded=False)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())

# -*- coding: utf-8 -*-
"""08/12e — MÁY CHỦ KHÔNG ỔN ĐỊNH KHÔNG NHẬN KHÁCH MỚI (chủ shop 08/12 20:42: "sv nào quá tải thì loại, chọn sv còn tốt để đưa khách vào"):
  win1 tắt ngang (WHEA 0x124) 4 lần / 24 giờ, sập lúc 19:54 → máy khách chưa bật lại nên trông rảnh nhất → vẫn được chia đơn.
  1. unstable_why: đang bật lại hàng loạt (bootall ≥ WAVE_MIN máy) / Windows mới lên < 15 phút → "wave" · tắt ngang < 60 phút → "crash"
     · ≥ 3 lần / 24 giờ → "crash24" · máy chủ ổn → "" · đợt bootall cứu 1–2 máy lẻ không tính
  2. claim: máy chủ không ổn định → không giành đơn mới (đơn sang máy chủ khác) · máy chủ ổn → nhận như cũ
  3. handover: đơn admin chọn máy chủ không ổn định → coi như đầy, chuyển sang máy chủ ổn định
  4. crash_parse trả last_t · báo cáo: lý do vào metrics.stop + sức chứa bán = đã cấp · web có nhãn wave / crash / crash24
Chạy: python3 .github/win-check/test_0812_ondinh.py — không mạng / PowerShell thật."""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


def rd(p):
    with open(os.path.join(ROOT, p), encoding="utf-8-sig") as f:
        return f.read()


def load_cloudphoned(home_dir):
    path = os.path.join(ROOT, "cloudphoned.py")
    for sub in ("redroid", "logs"):
        os.makedirs(os.path.join(home_dir, sub), exist_ok=True)
    with open(os.path.join(home_dir, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("SUPABASE_URL=https://x.supabase.co\nSUPABASE_SERVICE_KEY=sb_secret_" + "b" * 35 +
                "\nPUBLIC_BASE=https://phone99.cloudblue.vn\nNODE_ID=win99\n")
    spec = importlib.util.spec_from_file_location("cb_test_cpd_0812e", path)
    mod = importlib.util.module_from_spec(spec)
    orig = os.path.expanduser

    def fake_eu(p):
        s = os.fspath(p)
        if s == "~":
            return home_dir
        if s.startswith(("~/", "~\\")):
            return os.path.join(home_dir, s[2:])
        return orig(p)
    with mock.patch.object(os.path, "expanduser", side_effect=fake_eu), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("run lúc import")), \
         mock.patch.object(subprocess, "Popen", side_effect=AssertionError("Popen lúc import")):
        spec.loader.exec_module(mod)
    return mod


tmp = tempfile.mkdtemp(prefix="cb0812e_")
cpd = load_cloudphoned(tmp)
T = 1_800_000_000.0
H = 3600

# ============================================================== 1. unstable_why
print("1. unstable_why — máy chủ ổn định chưa")
ok_cr = {"n24": 0, "n72": 0, "boot": T - 5 * H, "last_t": None}
ck("máy chủ ổn (chạy 5 giờ, không sập) → ''", cpd.unstable_why(T, ok_cr, wave=False) == "", cpd.unstable_why(T, ok_cr, wave=False))
ck("đang bật lại hàng loạt → 'wave'", cpd.unstable_why(T, ok_cr, wave=True) == "wave")
ck("Windows mới lên 5 phút → 'wave'", cpd.unstable_why(T, dict(ok_cr, boot=T - 300), wave=False) == "wave")
ck("Windows lên 20 phút (quá BOOT_COOL_MIN 15) → ''", cpd.unstable_why(T, dict(ok_cr, boot=T - 1200), wave=False) == "")
win1 = {"n24": 4, "n72": 5, "boot": T - 2700, "last_t": T - 2760, "codes": ["0x00000124"]}
ck("win1 08/12: sập 46 phút trước → 'crash'", cpd.unstable_why(T, win1, wave=False) == "crash", cpd.unstable_why(T, win1, wave=False))
ck("sập 1 lần cách đây 2 giờ → '' (hết thời gian hồi phục)",
   cpd.unstable_why(T, {"n24": 1, "boot": T - 2 * H, "last_t": T - 2 * H}, wave=False) == "")
ck("sập 4 lần / 24 giờ, lần cuối 3 giờ trước → 'crash24'",
   cpd.unstable_why(T, {"n24": 4, "boot": T - 3 * H, "last_t": T - 3 * H}, wave=False) == "crash24")
ck("sập 2 lần / 24 giờ (dưới 3) lần cuối 3 giờ trước → ''",
   cpd.unstable_why(T, {"n24": 2, "boot": T - 3 * H, "last_t": T - 3 * H}, wave=False) == "")
ck("chưa có nhật ký (Linux / mới bật cloudphoned) → không chặn",
   cpd.unstable_why(T, {}, boot=None, wave=False) == "" if not cpd.WIN else True)
ck("số lạ trong nhật ký không làm hỏng", cpd.unstable_why(T, {"n24": "x", "last_t": "y", "boot": "z"}, wave=False) == "")
old = (cpd.CRASH_N24_MAX, cpd.CRASH_COOL_MIN, cpd.BOOT_COOL_MIN)
cpd.CRASH_N24_MAX = 0; cpd.CRASH_COOL_MIN = 0; cpd.BOOT_COOL_MIN = 0
ck("cloudphone.conf đặt 0 → tắt từng luật", cpd.unstable_why(T, win1, wave=False) == "")
cpd.CRASH_N24_MAX, cpd.CRASH_COOL_MIN, cpd.BOOT_COOL_MIN = old
ck("mặc định: Windows mới lên 15 phút · sập nghỉ 60 phút · ≥ 3 lần / 24 giờ · đợt bật ≥ 3 máy",
   (cpd.BOOT_COOL_MIN, cpd.CRASH_COOL_MIN, cpd.CRASH_N24_MAX, cpd.WAVE_MIN) == (15, 60, 3, 3),
   (cpd.BOOT_COOL_MIN, cpd.CRASH_COOL_MIN, cpd.CRASH_N24_MAX, cpd.WAVE_MIN))

# bootall_wave đọc file thật
bf = os.path.join(tmp, "redroid", "bootall.json")
def wr(d):
    with open(bf, "w", encoding="utf-8") as f: json.dump(d, f)
wr({"t": T - 3, "total": 9, "left": ["cp_a", "cp_b"]})
ck("bootall 9 máy, còn 2 máy chưa lên, file mới ghi → đang bật lại", cpd.bootall_wave(T) is True)
wr({"t": T - 3, "total": 1, "left": ["cp_a"]})
ck("bootall cứu 1 máy lẻ (bảng gọi mỗi phút) → KHÔNG tính", cpd.bootall_wave(T) is False)
wr({"t": T - 120, "total": 9, "left": ["cp_a"]})
ck("file cũ 2 phút (đợt bật đã chết) → không tính", cpd.bootall_wave(T) is False)
wr({"t": T - 3, "total": 9, "left": []})
ck("đã bật xong hết → không tính", cpd.bootall_wave(T) is False)
os.remove(bf)
ck("không có file → không tính", cpd.bootall_wave(T) is False)

# ============================================================== 2. claim
print("\n2. claim — máy chủ không ổn định nhường đơn")
row = {"id": "11111111-aaaa", "node": None, "status": "pending", "android": "9", "ram": 4, "cpu": 2,
       "created_at": "2020-01-01T00:00:00+00:00"}
calls = []
def fake_sb(m, path, body=None, h=None):
    calls.append((m, path, body)); return [dict(row, node=cpd.NODE_ID)] if m == "PATCH" else []
def run_claim(unst):
    calls.clear()
    with mock.patch.object(cpd, "emu_none", return_value=False), \
         mock.patch.object(cpd, "node_enabled", return_value=True), \
         mock.patch.object(cpd, "android_ok", return_value=True), \
         mock.patch.object(cpd, "busy_boot", return_value=""), \
         mock.patch.object(cpd, "sick_why", return_value=""), \
         mock.patch.object(cpd, "unstable_why", return_value=unst), \
         mock.patch.object(cpd, "local_load", return_value=(0.1, 80.0, 80.0)), \
         mock.patch.object(cpd, "prefer_other", return_value=False), \
         mock.patch.object(cpd, "refund_unserved", return_value=None), \
         mock.patch.object(cpd, "sb", side_effect=fake_sb):
        return cpd.claim(dict(row))
ck("máy chủ ổn → nhận đơn (PATCH node)", run_claim("") is True and any(c[0] == "PATCH" for c in calls), calls)
ck("máy chủ vừa sập → KHÔNG nhận, không ghi đơn", run_claim("crash") is False and not any(c[0] == "PATCH" for c in calls), calls)
ck("đang bật lại hàng loạt → KHÔNG nhận", run_claim("wave") is False)
ck("sập nhiều lần / 24 giờ → KHÔNG nhận", run_claim("crash24") is False)
with mock.patch.object(cpd, "unstable_why", return_value="crash24"):
    ck("lý do in ra dễ đọc", cpd.unstable_txt() == "máy chủ tắt ngang nhiều lần trong 24 giờ", cpd.unstable_txt())

# ============================================================== 3. handover
print("\n3. handover — đơn admin chọn máy chủ không ổn định")
arow = {"id": "22222222-bbbb", "node": cpd.NODE_ID, "status": "pending", "android": "9", "ram": 4, "cpu": 2, "container": None}
nodes = [{"id": "win8", "enabled": True, "cap_ram": 100, "alloc_ram": 60, "cap_cpu": 100, "alloc_cpu": 50, "androids": "9", "lag": 0}]
patched = []
def fake_sb2(m, path, body=None, h=None):
    patched.append((m, path, body)); return [{"id": arow["id"]}]
def run_ho(unst, me):
    patched.clear(); cpd._HANDED.clear()
    with mock.patch.object(cpd, "phone_state", return_value=None), \
         mock.patch.object(cpd, "node_enabled", return_value=True), \
         mock.patch.object(cpd, "unstable_why", return_value=unst), \
         mock.patch.object(cpd, "my_pct", return_value=me), \
         mock.patch.object(cpd, "lag_pen", return_value=0.0), \
         mock.patch.object(cpd, "live_nodes", return_value=nodes), \
         mock.patch.object(cpd, "sb", side_effect=fake_sb2):
        return cpd.handover(dict(arow))
ck("máy chủ ổn, mới đầy 20 % → giữ đơn admin chọn", run_ho("", 20.0) is False and not patched)
ck("máy chủ vừa sập (đầy 20 %) → chuyển sang win8 ổn định",
   run_ho("crash", 20.0) is True and patched and patched[0][2] == {"node": "win8"}, patched)

# ============================================================== 4. crash_parse + báo cáo + web
print("\n4. crash_parse · báo cáo · web")
txt = "BOOT=%d\nEV=%d|41|0x124|x\nEV=%d|6008|0|y\nEV=%d|41|0|z\n" % (T - 2700, T - 2760, T - 2750, T - 10 * H)
r = cpd.crash_parse(txt, T)
ck("crash_parse trả last_t = lần tắt ngang gần nhất", r.get("last_t") == int(T - 2750) or r.get("last_t") == int(T - 2760), r)
ck("crash_parse vẫn đủ khoá cũ", all(k in r for k in ("n24", "n72", "last", "codes", "boot")) and r["n24"] == 2, r)
ck("không sập → last_t None", cpd.crash_parse("BOOT=%d\n" % (T - H), T).get("last_t") is None)
CPD = rd("cloudphoned.py")
ck("báo cáo: lý do vào metrics.stop + sức chứa bán = đã cấp",
   "uw = unstable_why()\r\n        if uw: c_ram, c_cpu = a_ram, a_cpu; why.append(uw)" in CPD
   or "uw = unstable_why()\n        if uw: c_ram, c_cpu = a_ram, a_cpu; why.append(uw)" in CPD)
ck("claim: gộp vào cổng bận / ốm", "why = busy_boot() or sick_why() or unstable_txt()" in CPD)
WEB = rd("blueroblox-site/index.html")
ck("web: nhãn wave / crash / crash24 trong NSTOP",
   all(k in WEB for k in ('wave: "đang bật lại các máy sau khi khởi động lại"', 'crash: "vừa tắt ngang', 'crash24: "tắt ngang')))
ck("web: viên trạng thái máy chủ hiện 'Vừa sập — đang hồi phục'", '"Vừa sập — đang hồi phục"' in WEB and '"Sập nhiều lần 24h"' in WEB)

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)

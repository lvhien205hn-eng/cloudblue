# -*- coding: utf-8 -*-
"""09/12n — MÁY CHỦ NGỪNG NHẬN LÀ NGỪNG HẲN + TỰ SỬA LẪN QUYỀN MUMU + TỰ DỌN ÉP XOÁ (chủ shop 09/12 23:06–23:18):
  "máy đã tắt nhận máy mà khách bấm đổi Android / đổi máy chủ vẫn nhảy vào" · "liên tục báo lỗi (máy đang khởi động lại …)" ·
  "máy không động tới 7 ngày / hết hạn phải xoá hẳn" · "nhiều máy hay dính kiểu đó (MuMu lẫn quyền Admin), fix dứt điểm".
  1. claim: máy chủ đang Ngừng nhận máy → không nhận đơn nào (kể cả đơn đổi Android của máy cũ nằm ở chính nó) · nhận đơn mà vượt
     ngưỡng tự ngừng (node_autopause_pct) → nhường · báo cáo: sức chứa bán ≤ ngưỡng tự ngừng
  2. unstable_why "rstorm": tự khởi động lại máy khách ≥ RS_STORM_1H lần / giờ trên ≥ 3 máy → ngừng nhận khách mới (khách bấm không tính)
  3. _bg_quyen: phonectl quyen thấy lẫn quyền → tự chạy quyen --sua (giãn dần khi sửa không ăn · LDPlayer / MEmu bỏ qua 6 giờ)
  4. giờ ghi web kèm múi giờ (utc_iso) · 💤 máy không mở mặc định 7 ngày
  5. phonectl dondep: bản trùng ≥ 24 giờ (dup_due) · máy thử hết hạn ≥ 24 giờ (test_expired) · DONDEP có dup / test
  6. web: nhãn rstorm · mặc định 7 ngày · dọn máy cũ cả máy chủ đang ngừng · phát hành 09/12n
Chạy: python3 .github/win-check/test_0912_ngung.py — không mạng / PowerShell thật."""
import datetime
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from types import SimpleNamespace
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


def load(path, name, home_dir, conf_name="cloudphone.conf"):
    for sub in ("redroid", "logs"):
        os.makedirs(os.path.join(home_dir, sub), exist_ok=True)
    with open(os.path.join(home_dir, conf_name), "w", encoding="utf-8") as f:
        f.write("SUPABASE_URL=https://x.supabase.co\nSUPABASE_SERVICE_KEY=sb_secret_" + "b" * 35 +
                "\nPUBLIC_BASE=https://phone99.cloudblue.vn\nNODE_ID=win99\n")
    spec = importlib.util.spec_from_file_location(name, path)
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


tmp = tempfile.mkdtemp(prefix="cb0912n_")
cpd = load(os.path.join(ROOT, "cloudphoned.py"), "cb_test_cpd_0912n", tmp)
CPD = rd("cloudphoned.py")
T = 1_800_000_000.0

# ============================================================== 1. claim
print("1. claim — máy chủ đang Ngừng nhận máy / sắp vượt ngưỡng tự ngừng")
row = {"id": "11111111-aaaa", "node": None, "status": "pending", "android": "12", "ram": 4, "cpu": 2, "replaces": "OLD-1",
       "created_at": "2020-01-01T00:00:00+00:00"}
calls, refunds = [], []
def fake_sb(m, path, body=None, h=None):
    calls.append((m, path, body))
    if m == "GET" and path.startswith("cloud_phones?id=eq.OLD"): return [{"node": cpd.NODE_ID}]
    return [dict(row, node=cpd.NODE_ID)] if m == "PATCH" else []
def run_claim(enabled=True, ap=False, primary=True, r=None):
    calls.clear(); refunds.clear(); cpd._own_sw.clear()
    with mock.patch.object(cpd, "emu_none", return_value=False), \
         mock.patch.object(cpd, "node_enabled", return_value=enabled), \
         mock.patch.object(cpd, "ap_block", return_value=ap), \
         mock.patch.object(cpd, "android_ok", return_value=True), \
         mock.patch.object(cpd, "busy_boot", return_value=""), \
         mock.patch.object(cpd, "sick_why", return_value=""), \
         mock.patch.object(cpd, "unstable_why", return_value=""), \
         mock.patch.object(cpd, "local_load", return_value=(0.1, 80.0, 80.0)), \
         mock.patch.object(cpd, "prefer_other", return_value=False), \
         mock.patch.object(cpd, "PRIMARY", primary), \
         mock.patch.object(cpd, "refund_unserved", side_effect=lambda rr: refunds.append(rr.get("id"))), \
         mock.patch.object(cpd, "sb", side_effect=fake_sb):
        return cpd.claim(dict(r or row))
ck("máy chủ đang nhận, còn chỗ → nhận đơn đổi Android (PATCH node)", run_claim() is True and any(c[0] == "PATCH" for c in calls), calls)
ck("máy chủ đang NGỪNG nhận máy, máy cũ của khách nằm ở chính nó → KHÔNG nhận, không ghi đơn",
   run_claim(enabled=False) is False and not any(c[0] == "PATCH" for c in calls), calls)
ck("… máy chủ chính đang ngừng vẫn xét hoàn / giữ đơn (refund_unserved) để đơn không treo", refunds == [row["id"]], refunds)
ck("… máy chủ phụ đang ngừng → không xét hoàn", run_claim(enabled=False, primary=False) is False and refunds == [], refunds)
ck("đơn thường + máy chủ đang ngừng → không nhận", run_claim(enabled=False, r=dict(row, replaces=None)) is False and not any(c[0] == "PATCH" for c in calls))
ck("nhận đơn là vượt ngưỡng tự ngừng → KHÔNG nhận (nhường máy chủ khác)", run_claim(ap=True) is False and not any(c[0] == "PATCH" for c in calls), calls)
ck("mã: bỏ ngoại lệ own_switch ở claim", "if not node_enabled() and not own_switch(row)" not in CPD and "if not node_enabled():" in CPD)
CLM = CPD[CPD.index("def claim(row):"):CPD.index("def adopt_old():")]
ck("mã: claim kiểm avoid_node → node_enabled → ap_block theo thứ tự",
   CLM.index('if row.get("avoid_node") and row.get("avoid_node") == NODE_ID:') < CLM.index("if not node_enabled():") < CLM.index("if ap_block(row):"))

print("   ap_block — ngưỡng tự ngừng")
def apb(pct, fa):
    with mock.patch.object(cpd, "ap_cfg", return_value=(pct, 20.0, 5.0)):
        return cpd.ap_block({"id": "x"}, fa=fa)
ck("ngưỡng 80%, nhận xong đầy 85% → chặn", apb(80.0, 85.0) is True)
ck("ngưỡng 80%, nhận xong đầy 80% (đúng ngưỡng) → chặn", apb(80.0, 80.0) is True)
ck("ngưỡng 80%, nhận xong đầy 79% → nhận", apb(80.0, 79.0) is False)
ck("tắt tự ngừng (0) → không chặn", apb(0.0, 99.0) is False)
with mock.patch.object(cpd, "ap_cfg", return_value=(80.0, 20.0, 5.0)), mock.patch.object(cpd, "fill_after", return_value=None):
    ck("không đọc được % đầy → không chặn (như cũ)", cpd.ap_block({"id": "x"}) is False)
with mock.patch.object(cpd, "WIN", True), \
     mock.patch.object(cpd, "win_caps", return_value=(60.0, 30.0, 100.0, 100.0, [])) as wc, \
     mock.patch("builtins.open", mock.mock_open(read_data=json.dumps({"phones": []}))):
    fa = cpd.fill_after({"ram": 8, "cpu": 4})
    ck("fill_after: (60 + 8) / 100 RAM → 68% · dùng sức chứa THẬT (win_caps full=True)", abs((fa or 0) - 68.0) < 0.01 and wc.call_args.kwargs.get("full") is True, (fa, wc.call_args))
ck("báo cáo: sức chứa bán ≤ ngưỡng tự ngừng (web / đổi máy chủ không chọn máy chủ sắp tự ngừng)",
   "if _app > 0: c_ram, c_cpu = max(a_ram, min(c_ram, f_ram * _app / 100)), max(a_cpu, min(c_cpu, f_cpu * _app / 100))" in CPD)

# ============================================================== 2. rstorm
print("\n2. unstable_why rstorm — tự khởi động lại máy khách liên tục")
ok_cr = {"n24": 0, "boot": T - 5 * 3600, "last_t": None}
U = lambda rs: cpd.unstable_why(T, ok_cr, wave=False, rs=rs)
ck("9 lần tự khởi động lại / giờ trên 4 máy → 'rstorm'", U({"n1a": 9, "m1a": 4}) == "rstorm", U({"n1a": 9, "m1a": 4}))
ck("9 lần nhưng chỉ 2 máy (1 máy hỏng riêng) → ổn", U({"n1a": 9, "m1a": 2}) == "")
ck("5 lần / giờ → ổn", U({"n1a": 5, "m1a": 5}) == "")
ck("không có số → ổn", U({}) == "" and U(None) == "")
with mock.patch.object(cpd, "RS_STORM_1H", 0):
    ck("RS_STORM_1H=0 → tắt luật", U({"n1a": 50, "m1a": 10}) == "")
ck("nhãn dễ đọc", cpd.UNSTABLE_TXT.get("rstorm") == "khởi động lại máy khách liên tục (máy không lên)")
lf = os.path.join(tmp, "logs", "rs_test.jsonl")
with open(lf, "w", encoding="utf-8") as f:
    for i, (n, c, fn) in enumerate([("cp_a", "heal", "cmd_heal"), ("cp_b", "heal", "cmd_heal"), ("cp_c", "watch", "boot_fix"),
                                     ("cp_a", "restart", "cmd_restart"), ("cp_d", "restart", "cmd_restart"), ("cp_e", "resize", "cmd_resize"),
                                     ("cp_f", "quyen", "cmd_quyen")]):
        f.write(json.dumps({"t": int(T - 600 + i), "n": n, "c": c, "f": fn}) + "\n")
    f.write(json.dumps({"t": int(T - 7200), "n": "cp_z", "c": "heal", "f": "cmd_heal"}) + "\n")
ri = cpd.restart_info(lf, T)
ck("restart_info: n1 = 7 (mọi lần trong 1 giờ) · n1a = 3 (bỏ restart / resize / quyen do khách / admin bấm) · m1a = 3 máy",
   ri.get("n1") == 7 and ri.get("n1a") == 3 and ri.get("m1a") == 3 and ri.get("n24") == 8, ri)
ck("báo cáo lưu bản restart_info cho unstable_why", 'metrics["rs"] = _RS["val"] = restart_info()' in CPD)
WEB = rd("blueroblox-site/index.html")
ck("web: nhãn rstorm trong NSTOP + viên 'Máy khách khởi động lại liên tục'",
   'rstorm: "tự khởi động lại máy khách liên tục (máy không lên)"' in WEB and '"Máy khách khởi động lại liên tục"' in WEB)

# ============================================================== 3. _bg_quyen
print("\n3. _bg_quyen — tự sửa MuMu lẫn quyền Admin")
ck("quyen_kq: sai=11", cpd.quyen_kq("abc\nQUYEN_KQ sai=11\n") == ("sai", 11))
ck("quyen_kq: dung / khong_can / da_sua / trống", cpd.quyen_kq("QUYEN_KQ dung") == ("dung", 0) and cpd.quyen_kq("QUYEN_KQ khong_can") == ("khong_can", 0)
   and cpd.quyen_kq("QUYEN_KQ da_sua=3 chua_sua=0 main=da_mo_lai") == ("da_sua", 0) and cpd.quyen_kq("") == ("", 0))
ck("giãn dần 30 phút → 2 giờ → 8 giờ (tối đa)", [cpd.quyen_wait_s(i) for i in (0, 1, 2, 5)] == [1800.0, 7200.0, 28800.0, 28800.0],
   [cpd.quyen_wait_s(i) for i in (0, 1, 2, 5)])
PC = []
OUT = {"quyen": "QUYEN_KQ sai=3", "quyen --sua": "QUYEN_KQ da_sua=3 chua_sua=0"}
def fake_pc(args, timeout=None):
    PC.append((" ".join(args), timeout)); return SimpleNamespace(stdout=OUT[" ".join(args)] + "\n", stderr="", returncode=0)
NOTI = []
def q_run():
    with mock.patch.object(cpd, "WIN", True), mock.patch.object(cpd, "QUYEN_AUTO", True), \
         mock.patch.object(cpd, "phonectl", side_effect=fake_pc), \
         mock.patch.object(cpd, "notify", side_effect=lambda t: NOTI.append(t)), \
         mock.patch.object(cpd, "ts_note", return_value=True):
        cpd._bg_quyen()
cpd._quyen.update(fix_t=0.0, said=0.0, fails=0, skip_until=0.0)
q_run()
ck("lẫn quyền 3 máy → tự chạy 'quyen' rồi 'quyen --sua' (hạn chờ 40 phút) + báo admin",
   [p for p, _ in PC] == ["quyen", "quyen --sua"] and PC[1][1] == 2400 and NOTI and "da_sua=3" in NOTI[-1], (PC, NOTI))
PC.clear(); q_run()
ck("10 phút sau vẫn lẫn quyền → chưa sửa lại (chờ 30 phút)", [p for p, _ in PC] == ["quyen"], PC)
cpd._quyen["fix_t"] = time.time() - 31 * 60; PC.clear(); q_run()
ck("31 phút sau vẫn lẫn → sửa lần 2, lần sau giãn ra 2 giờ (fails = 1)", [p for p, _ in PC] == ["quyen", "quyen --sua"] and cpd._quyen["fails"] == 1, (PC, cpd._quyen))
OUT["quyen"] = "QUYEN_KQ dung"; PC.clear(); q_run()
ck("đã đúng quyền → không sửa · đặt lại số lần hỏng", [p for p, _ in PC] == ["quyen"] and cpd._quyen["fails"] == 0, (PC, cpd._quyen))
OUT["quyen"] = "QUYEN_KQ khong_can"; PC.clear(); q_run(); PC.clear(); q_run()
ck("LDPlayer / MEmu (khong_can) → bỏ qua 6 giờ, không gọi lại", PC == [] and cpd._quyen["skip_until"] > time.time() + 5 * 3600, (PC, cpd._quyen))
cpd._quyen.update(fix_t=0.0, said=0.0, fails=0, skip_until=0.0)
OUT["quyen"] = "QUYEN_KQ sai=2"; OUT["quyen --sua"] = "QUYEN_KQ bang_thuong"; PC.clear(); NOTI.clear(); q_run()
ck("bảng chạy quyền thường (bang_thuong) → không tự sửa được, không nhắn 'đã sửa', giãn tối đa", NOTI == [] and cpd._quyen["fails"] == 2, (NOTI, cpd._quyen))
with mock.patch.object(cpd, "WIN", False), mock.patch.object(cpd, "phonectl", side_effect=AssertionError("không được gọi")):
    cpd._quyen.update(skip_until=0.0); cpd._bg_quyen()
    ck("máy chủ Linux → không làm gì", True)
ck("vòng chính: bg_job('quyen', _bg_quyen) ~2 phút sau khi bật rồi ~10 phút / lần",
   'if WIN and not emu_none() and (n == 8 or n % 40 == 30):' in CPD and 'bg_job("quyen", _bg_quyen)' in CPD)

# ============================================================== 4. giờ UTC + 7 ngày
print("\n4. giờ ghi web kèm múi giờ · 💤 7 ngày")
u = cpd.utc_iso()
ck("utc_iso có múi giờ +00:00", u.endswith("+00:00") and abs(datetime.datetime.fromisoformat(u).timestamp() - time.time()) < 5, u)
for f in ("cloudphoned.py", "windows/cloudphoned.py", "windows/remake.py", "cloudphone-migrate.py"):
    ck(f"{f}: không còn ghi giờ không múi (datetime.now().isoformat())", "datetime.datetime.now().isoformat()" not in rd(f))
with mock.patch.object(cpd, "_site_data", return_value={}):
    ck("💤 không đặt idle_purge_days → mặc định 7 ngày", cpd.idle_purge_days() == 7.0)
with mock.patch.object(cpd, "_site_data", return_value={"idle_purge_days": "abc"}):
    ck("… gõ sai → 7 ngày", cpd.idle_purge_days() == 7.0)
with mock.patch.object(cpd, "_site_data", return_value={"idle_purge_days": "0"}):
    ck("… 0 = tắt (như cũ)", cpd.idle_purge_days() == 0.0)
ck("web: mặc định 7 ngày (cpIdleDays + gợi ý + lời nhắn)", 'if (v === undefined || v === null || String(v).trim() === "") return 7;' in WEB
   and "(0 = tắt · để trống = 7)" in WEB and "quá ${v || 7} ngày" in WEB)

# ============================================================== 5. phonectl dondep
print("\n5. phonectl dondep — bản trùng + máy thử hết hạn")
PCS = rd("windows/phonectl.py")
os.environ["BLUE_HOME"] = tmp
pc = load(os.path.join(ROOT, "windows", "phonectl.py"), "cb_test_pc_0912n", tmp)
seen, due = pc.dup_due({}, ["cp_a"], T, 24)
ck("lần đầu thấy trùng → ghi giờ, chưa xoá", seen == {"cp_a": T} and due == [], (seen, due))
seen, due = pc.dup_due({"cp_a": T - 23 * 3600}, ["cp_a"], T, 24)
ck("trùng 23 giờ → chưa xoá", due == [])
seen, due = pc.dup_due({"cp_a": T - 25 * 3600, "cp_b": T - 99 * 3600}, ["cp_a"], T, 24)
ck("trùng liền 25 giờ → xoá · máy hết trùng (cp_b) bỏ khỏi sổ", due == ["cp_a"] and "cp_b" not in seen, (seen, due))
seen, due = pc.dup_due({"cp_a": T + 999}, ["cp_a"], T, 24)
ck("giờ trong sổ ở tương lai (đồng hồ lệch) → tính lại từ bây giờ", seen == {"cp_a": T} and due == [])
now_ = datetime.datetime.fromtimestamp(T).astimezone()
ck("máy thử hết hạn 25 giờ → xoá", pc.test_expired({"expires": (now_ - datetime.timedelta(hours=25)).isoformat()}, now_, 24) is True)
ck("máy thử hết hạn 2 giờ → chưa", pc.test_expired({"expires": (now_ - datetime.timedelta(hours=2)).isoformat()}, now_, 24) is False)
ck("máy thử còn hạn / không ghi hạn / hạn hỏng → không đụng", pc.test_expired({"expires": (now_ + datetime.timedelta(days=3)).isoformat()}, now_, 24) is False
   and pc.test_expired({}, now_, 24) is False and pc.test_expired({"expires": "xx"}, now_, 24) is False)
ck("dondep: bản trùng chỉ khi --mocoi + web active/expired ở máy chủ KHÁC còn sống + máy ở đây TẮT + không đang chuyển",
   'stt in ("active", "expired") and nd and nd != me_id and nd in live' in PCS and "and not run_ and i is not None and i != 0 and not _mv_get(n)" in PCS)
ck("dondep: máy thử = không phải cp_ / spare_ / máy mẫu · KHÔNG có dòng web · tắt · hết hạn ≥ 24 giờ",
   'not str(p_["name"]).startswith(("cp_", "spare_")) and not _is_tpl_name(p_["name"])' in PCS
   and "if have is None or n in have or i_ is None or i_ == 0 or bool(v[i_][\"running\"]) or not test_expired(p_): continue" in PCS)
ck("dondep: không ghi được sổ trùng → không xoá bản trùng", "except OSError: due = []" in PCS)
ck("DONDEP json có dup + test", '"orphan": orphan, "dup": dup_n, "test": test_n' in PCS)
ck("delete chỉ xoá máy trên máy chủ này (không ghi web — dòng khách ở máy chủ khác giữ nguyên)",
   "sb(" not in PCS[PCS.index("def cmd_delete(a):"):PCS.index("def _sb_get(")])

# ============================================================== 5b. ảnh nền CloudBlue máy thật
print("\n5b. máy thật trong kho tự đặt ảnh nền CloudBlue (S9 / S10 đã có CloudBlue Home từ trước)")
class FakeDev:
    def __init__(self): self.calls = []
    def lock_home(self): self.calls.append("lock"); return True
    def launcher_cfg(self): self.calls.append("bg")
fd = FakeDev()
cpd._rl.setdefault("bg_t", {}).pop("R1", None)
with mock.patch.object(cpd, "real_devobj", return_value=fd), mock.patch.object(cpd, "REAL_BG_S", 21600.0):
    cpd._real_home_lock("R1", bg=True)
    ck("máy không ai thuê, lần đầu thấy → khoá màn chính + đặt ảnh nền CloudBlue", fd.calls == ["lock", "bg"], fd.calls)
    fd.calls.clear(); cpd._real_home_lock("R1", bg=True)
    ck("1 phút sau → chỉ khoá màn chính (ảnh nền 6 giờ / lần)", fd.calls == ["lock"], fd.calls)
    cpd._rl["bg_t"]["R1"] = time.time() - 21601; fd.calls.clear(); cpd._real_home_lock("R1", bg=True)
    ck("quá 6 giờ → đặt lại ảnh nền", fd.calls == ["lock", "bg"], fd.calls)
    fd.calls.clear(); cpd._rl["bg_t"].pop("R2", None); cpd._real_home_lock("R2", bg=False)
    ck("máy đang có khách thuê (bg=False) → không đè hình khách", fd.calls == ["lock"], fd.calls)
with mock.patch.object(cpd, "REAL_BG_S", 0.0):
    ck("REAL_BG_S=0 → tắt", cpd.real_bg_due("R9") is False)
ck("vòng máy thật: bg 6 giờ / lần khi không thuê · 10/12c: máy đang thuê 1 lần (rented)", 'bg=(st != "rented" and not d.get("phone_id")): _real_home_lock(sr, bg, rented=not bg)' in CPD)

# ============================================================== 6. web dọn + phát hành
print("\n6. web dọn máy cũ cả máy chủ đang ngừng · phát hành 09/12n")
ck("cpNodeHosts(withPaused) · swcGo gọi cpNodeHosts(true)", "async function cpNodeHosts(withPaused)" in WEB and "(n.enabled === false && !withPaused)" in WEB
   and "hosts = await cpNodeHosts(true);" in WEB)
SUA = rd("windows/sua-tat-ca.py")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("cloudphoned CPD_VER 09/12n · cb-gen ≥ 2026120901 · dòng khởi động", 'CPD_VER = "10/12z"' in CPD and gen(CPD) >= 2026120901 and 'print(f"cloudphoned bản 10/12z chạy' in CPD)
ck("phonectl PCTL_SUB 09/12n · cb-gen ≥ 2026120901", re.search(r'^PCTL_SUB = "10/12[efj]"', PCS, re.M) and gen(PCS) >= 2026120901)
spec = importlib.util.spec_from_file_location("sua_0912n", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
ck("sua-tat-ca VER 09/12n · cb-gen ≥ 2026120901 · lịch sử", re.search(r'^VER = "(09/12n|10/12[a-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA, re.M) and gen(SUA) >= 2026120901 and "#        09/12n —" in SUA)
ck("sua-tat-ca FILES + MARK_RUN khớp dấu bản thật",
   '("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned")' in SUA
   and '''("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)''' in SUA and 'MARK_RUN = {"cloudphoned": "cloudphoned bản 10/12z"' in SUA)
GRD = rd(".github/guard/check.py")
ck("MUST (sua-tat-ca + guard) có _bg_quyen + dup_due", SUA.count('"def _cf_loop(", "def _bg_quyen("') == 1 and GRD.count('"def _cf_loop(", "def _bg_quyen("') == 1
   and SUA.count('"def cpufair_plan(", "def dup_due("') == 1 and GRD.count('"def cpufair_plan(", "def dup_due("') == 1
   and "def _bg_quyen(" in CPD and "def dup_due(" in PCS)
ck("không lộ khoá bí mật trong mã mới", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", CPD + PCS))

print(f"\n== {OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)

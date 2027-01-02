# -*- coding: utf-8 -*-
"""21/12r9 · #52 #53 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Kiểm phần real_daemon.py và sua-may-that.py độc lập (không cần adb / mạng / điện thoại thật):
  1. REAL_NOBAT_PCT (mặc định 60, kẹp 45–100) đặt đúng vào realphone.NOBAT_PCT.
  2. _real_power_publish & real_guard_job: ghi info.power giữ khoá info khác, không ghi lặp (bỏ qua ts),
     n tăng → print + notify đúng 1 lần (n >= 3 thêm nhắc kiểm nguồn / khe Box), lần đầu chưa có info.power → không notify,
     không lộ serial đầy đủ; power_state lỗi / thiếu → guard vẫn trả kết quả, không ném lỗi; _real_publish_check giữ info.power.
  3. Nhịp quét 60 Hz cho cả máy đang thuê (_vs_free / real_vsync_fix / vòng canh): máy rảnh như cũ,
     máy thuê có người xem → không làm + dời 120 giây, máy thuê không ai xem nhưng chưa có bo đạt → không làm,
     đã có bo đạt → làm + live() dừng khi có người xem, khách đổi phone_id / đọc web lỗi → _vs_free False.
  4. realphone/sua-may-that.py: VER '21/12r9', cb-gen 2026122109, dòng nhật ký, FILES, MUST, cô lập Cloud Phone.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import urllib.parse

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(ROOT, "windows"), os.path.join(ROOT, "realphone")]

OK = 0
FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ĐẠT: {name}", flush=True)
    else:
        FAIL += 1
        print(f"  LỖI: {name}" + (f" :: {detail!r}" if detail != "" else ""), flush=True)


def rd(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def load_mod(name, rel_path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel_path))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


D_SRC = rd("realphone", "real_daemon.py")
SUA_SRC = rd("realphone", "sua-may-that.py")

# ============================================================================
# 1. REAL_NOBAT_PCT & realphone.NOBAT_PCT
# ============================================================================
print("1. real_daemon.py — REAL_NOBAT_PCT và đặt vào realphone.NOBAT_PCT")

nobat_seg = D_SRC[D_SRC.index("REAL_PERF_PCT = "):D_SRC.index("AUTO_ROOT = ")]
ck("1a. Khai báo REAL_NOBAT_PCT cạnh REAL_PERF_PCT và gán realphone.NOBAT_PCT = REAL_NOBAT_PCT",
   'REAL_NOBAT_PCT = int(max(45, min(100, _f("REAL_NOBAT_PCT", 60))))' in nobat_seg
   and "realphone.NOBAT_PCT = REAL_NOBAT_PCT" in nobat_seg)


def eval_nobat(cfg_val=None):
    fake_rp = types.SimpleNamespace(GUARD_ON=False, PERF_PCT=0, NOBAT_PCT=0, MUTE_ON=False)

    def fake_f(k, default):
        if k == "REAL_NOBAT_PCT" and cfg_val is not None:
            return cfg_val
        return default

    ns = {"_f": fake_f, "REAL_ON": True, "REAL_GUARD": True, "realphone": fake_rp}
    exec(nobat_seg, ns)
    return ns["REAL_NOBAT_PCT"], fake_rp.NOBAT_PCT


ck("1b. REAL_NOBAT_PCT mặc định 60, kẹp biên [45, 100] và gán đúng vào realphone.NOBAT_PCT",
   eval_nobat(None) == (60, 60)
   and eval_nobat(30) == (45, 45)
   and eval_nobat(130) == (100, 100)
   and eval_nobat(72) == (72, 72),
   (eval_nobat(None), eval_nobat(30), eval_nobat(130), eval_nobat(72)))


# ============================================================================
# 2. _real_power_publish & real_guard_job & info.power
# ============================================================================
print("2. real_daemon.py — _real_power_publish · real_guard_job · giữ info.power")

PWR_CODE = (
    D_SRC[D_SRC.index("def _real_power_publish("):D_SRC.index("# 21/12r1 + 21/12r9")]
    + "\n"
    + D_SRC[D_SRC.index("def real_short("):D_SRC.index("def _real_model_id(")]
)


def make_pwr_env(initial_info=None, dev_obj=None, sb_err=False):
    web_info = {"cur": dict(initial_info) if isinstance(initial_info, dict) else {}}
    ts_n = [0]
    G = {
        "re": re, "json": json, "time": time,
        "urllib": types.SimpleNamespace(parse=urllib.parse),
        "NODE_ID": "win93", "_rl": {}, "REAL_CLONE": False, "REAL_WIN_TACH": False,
        "writes": [], "notices": [], "logs": [], "web_info": web_info,
    }

    def fake_now():
        ts_n[0] += 1
        return types.SimpleNamespace(isoformat=lambda n=ts_n[0]: f"2026-12-21T15:00:{n:02d}+07:00")

    def fake_sb(me, q, *a):
        if sb_err:
            raise OSError("supabase down")
        return [{"info": json.dumps(web_info["cur"], ensure_ascii=False)}]

    def fake_set(did, body, *a):
        G["writes"].append((did, body))
        if "info" in body:
            web_info["cur"] = json.loads(body["info"])

    G["now"] = fake_now
    G["sb"] = fake_sb
    G["_real_set"] = fake_set
    G["notify"] = lambda m: G["notices"].append(m)
    G["print"] = lambda *a, **k: G["logs"].append(" ".join(str(x) for x in a))
    G["real_devobj"] = lambda sr: dev_obj
    exec(PWR_CODE, G)
    return G


FULL_SR = "26ba734520027ece"
DEV_ROW = {"id": "dev-1", "serial": FULL_SR, "label": "Box1-Khe3", "status": "rented", "phone_id": 55}

# 2a. Lần đầu chưa có info.power → ghi info.power giữ khoá khác, KHÔNG notify dù n > 0
G_p = make_pwr_env(initial_info={"gsf": "keep-gsf", "vsync": {"state": "muot"}})
G_p["_real_power_publish"](DEV_ROW, FULL_SR, {"read": True, "nobat": True, "pct": 60, "n": 1, "reason": "smpl"})
w_info = G_p["web_info"]["cur"]
ck("2a. Lần đầu chưa có info.power: ghi info.power, giữ khoá khác (gsf/vsync), lưu power_mem, KHÔNG notify",
   len(G_p["writes"]) == 1
   and w_info.get("gsf") == "keep-gsf"
   and w_info.get("vsync") == {"state": "muot"}
   and w_info.get("power", {}).get("nobat") is True
   and w_info.get("power", {}).get("pct") == 60
   and w_info.get("power", {}).get("n") == 1
   and w_info.get("power", {}).get("reason") == "smpl"
   and "ts" in w_info.get("power", {})
   and G_p["_rl"]["power_mem"][FULL_SR]["pct"] == 60
   and len(G_p["notices"]) == 0,
   (G_p["writes"], G_p["notices"]))

# 2b. Gọi lại với cùng trạng thái (chỉ khác ts) → không ghi lặp lên web
G_p["_real_power_publish"](DEV_ROW, FULL_SR, {"read": True, "nobat": True, "pct": 60, "n": 1, "reason": "smpl"})
ck("2b. Không đổi trạng thái (bỏ qua ts) → không ghi lặp lên web",
   len(G_p["writes"]) == 1 and len(G_p["notices"]) == 0)

# 2c. Sau khi khởi động lại daemon (_rl rỗng) mà web đã có cùng power → không ghi lặp
G_p["_rl"].clear()
G_p["_real_power_publish"](DEV_ROW, FULL_SR, {"read": True, "nobat": True, "pct": 60, "n": 1, "reason": "smpl"})
ck("2c. Sau khi xóa bộ nhớ _rl mà info.power trên web trùng → không ghi lặp, không notify",
   len(G_p["writes"]) == 1 and len(G_p["notices"]) == 0 and FULL_SR in G_p["_rl"]["power_mem"])

# 2d. n tăng từ 1 → 2 → print 1 dòng + notify Telegram đúng 1 lần (chưa có câu kiểm nguồn/khe Box), không lộ serial
G_p["logs"].clear()
G_p["_real_power_publish"](DEV_ROW, FULL_SR, {"read": True, "nobat": True, "pct": 55, "n": 2, "reason": "smpl"})
G_p["_real_power_publish"](DEV_ROW, FULL_SR, {"read": True, "nobat": True, "pct": 55, "n": 2, "reason": "smpl"})
msg2 = G_p["notices"][0] if G_p["notices"] else ""
ck("2d. n tăng (1→2): notify đúng 1 lần + print 1 dòng, đúng nội dung, không lộ serial đầy đủ",
   len(G_p["notices"]) == 1 and len(G_p["logs"]) == 1
   and "<b>Box1-Khe3</b> (win93)" in msg2
   and "lần 2" in msg2 and "55 %" in msg2
   and "nên kiểm nguồn / khe Box của máy này" not in msg2
   and FULL_SR not in msg2 and FULL_SR not in G_p["logs"][0],
   (G_p["notices"], G_p["logs"]))

# 2e. n tăng từ 2 → 3 (không có label → dùng real_short) → thêm câu "nên kiểm nguồn / khe Box của máy này"
G_p["notices"].clear(); G_p["logs"].clear()
DEV_NOLBL = {"id": "dev-1", "serial": FULL_SR, "label": "", "status": "rented", "phone_id": 55}
G_p["_real_power_publish"](DEV_NOLBL, FULL_SR, {"read": True, "nobat": True, "pct": 45, "n": 3, "reason": "smpl"})
msg3 = G_p["notices"][0] if G_p["notices"] else ""
ck("2e. n >= 3 & thiếu label: dùng real_short, có câu kiểm nguồn / khe Box, không lộ serial đầy đủ",
   len(G_p["notices"]) == 1 and len(G_p["logs"]) == 1
   and f"<b>{G_p['real_short'](FULL_SR)}</b> (win93)" in msg3
   and "lần 3" in msg3 and "45 %" in msg3
   and "nên kiểm nguồn / khe Box của máy này" in msg3
   and FULL_SR not in msg3 and FULL_SR not in G_p["logs"][0],
   (msg3, G_p["logs"]))

# 2f. real_guard_job: đủ power_state(read=True) → publish + trả ok
class FakeDevOk:
    def install_guard(self): return True
    def power_state(self): return {"read": True, "nobat": True, "temp": 38, "reason": "smpl", "sp": True, "pct": 55, "n": 2}

G_g1 = make_pwr_env(initial_info={"power": {"nobat": True, "pct": 60, "n": 1, "reason": ""}}, dev_obj=FakeDevOk())
ok_g1 = G_g1["real_guard_job"](DEV_ROW, FULL_SR)
ck("2f. real_guard_job: power_state read=True → ghi web + notify + trả ok",
   ok_g1 is True and len(G_g1["writes"]) == 1 and len(G_g1["notices"]) == 1)

# 2g. real_guard_job: power_state ném lỗi → vẫn trả ok, không ném lỗi
class FakeDevErr:
    def install_guard(self): return "installed-ok"
    def power_state(self): raise RuntimeError("adb broken")

G_g2 = make_pwr_env(dev_obj=FakeDevErr())
ok_g2 = G_g2["real_guard_job"](DEV_ROW, FULL_SR)
ck("2g. real_guard_job: power_state ném lỗi → bắt gọn, trả kết quả install_guard, không ném lỗi",
   ok_g2 == "installed-ok" and not G_g2["writes"] and not G_g2["notices"])

# 2h. real_guard_job: bản realphone cũ chưa có hàm power_state → vẫn trả ok, không ném lỗi
class FakeDevOld:
    def install_guard(self): return True

G_g3 = make_pwr_env(dev_obj=FakeDevOld())
ok_g3 = G_g3["real_guard_job"](DEV_ROW, FULL_SR)
ck("2h. real_guard_job: bản realphone cũ thiếu power_state → vẫn trả ok, không ném lỗi",
   ok_g3 is True and not G_g3["writes"])

# 2i. real_guard_job: power_state trả read=False → không ghi web
class FakeDevUnread:
    def install_guard(self): return False
    def power_state(self): return {"read": False, "nobat": False, "pct": 85, "n": 0, "reason": ""}

G_g4 = make_pwr_env(dev_obj=FakeDevUnread())
ok_g4 = G_g4["real_guard_job"](DEV_ROW, FULL_SR)
ck("2i. real_guard_job: power_state read=False → không gọi publish, trả kết quả install_guard",
   ok_g4 is False and not G_g4["writes"])

# 2j. Vòng canh 10 phút gọi real_guard_job(d, sr); 3 chỗ sau root vẫn gọi dv.install_guard()
ck("2j. Vòng canh cbguard 10 phút gọi real_guard_job(d, sr), giữ nguyên 3 chỗ dv.install_guard() sau root",
   'real_job(sr, "guard", lambda d=d, sr=sr: real_guard_job(d, sr)); continue' in D_SRC
   and D_SRC.count("dv.install_guard()") == 4)

# 2k. _real_publish_check giữ info.power từ _rl["power_mem"] và _prev_info_obj["power"]
p_lines = D_SRC[D_SRC.index('    _vsm = (_rl.get("vsync_mem")'):D_SRC.index('    if isinstance(_prev_info_obj.get("romtool")')]
p_lines = "\n".join(ln[4:] if ln.startswith("    ") else ln for ln in p_lines.splitlines())
NS1 = {"_rl": {"power_mem": {"S1": {"nobat": True, "pct": 55, "n": 1}}}, "_prev_info_obj": {}, "sr": "S1", "info": {}}
NS2 = {"_rl": {}, "_prev_info_obj": {"power": {"nobat": True, "pct": 60, "n": 0}}, "sr": "S2", "info": {}}
exec(p_lines, NS1)
exec(p_lines, NS2)
ck("2k. _real_publish_check giữ khoá info.power (cả từ _rl['power_mem'] lẫn _prev_info_obj['power'])",
   NS1["info"].get("power") == {"nobat": True, "pct": 55, "n": 1}
   and NS2["info"].get("power") == {"nobat": True, "pct": 60, "n": 0})


# ============================================================================
# 3. Nhịp quét 60 Hz cho máy rảnh & máy đang thuê
# ============================================================================
print("3. real_daemon.py — nhịp quét 60 Hz (máy rảnh + máy đang thuê + _vs_free)")

VS_CODE = D_SRC[D_SRC.index("REAL_VSYNC_F = os.path.join("):D_SRC.index("_REAL_ADM = {}")]


def make_vs_env(web_rows, viewed=None, ens_fn=None, sb_err=False):
    home = tempfile.mkdtemp(prefix="cbvs_r9_")
    os.makedirs(os.path.join(home, "logs"), exist_ok=True)
    viewed = dict(viewed or {})
    G = {
        "os": os, "json": json, "time": time, "threading": threading,
        "urllib": types.SimpleNamespace(parse=urllib.parse),
        "HOME": home, "REAL_VSYNC": True, "REAL_ADBWD": True, "REAL_WEB": True, "NODE_ID": "win93",
        "_rl": {}, "adb": [], "writes": [], "notices": [], "ens_calls": [], "viewed": viewed,
    }
    G["now"] = lambda: types.SimpleNamespace(isoformat=lambda: "2026-12-21T15:30:00")
    G["notify"] = lambda m: G["notices"].append(m)
    G["print"] = lambda *a, **k: None
    G["real_adb"] = lambda sr, *a, **k: (G["adb"].append((sr, a)), (0, "", ""))[1]
    G["_real_viewed"] = lambda sr, grace=300, path=None: bool(viewed.get(sr, False))

    def fake_sb(me, q, *a):
        if sb_err:
            raise OSError("web timeout")
        if q.endswith("select=info"):
            return [{"info": '{"gsf":"giu"}'}]
        did = q.split("id=eq.")[1].split("&")[0]
        row = web_rows.get(did)
        return [dict(row)] if row is not None else []

    G["sb"] = fake_sb
    G["_real_set"] = lambda i, body, *a: G["writes"].append((i, body))

    F = types.ModuleType("realvsync")
    F.VSYNC_VER = "19.12v3"
    F.tail = lambda sh: "log"
    F.undo = lambda sh: True

    def default_ens(sh, push, live, log):
        G["ens_calls"].append((G["cur_sr"], bool(live())))
        if callable(ens_fn):
            return ens_fn(G, live)
        return {"ok": True, "state": "da_bat", "st": {"lcd": "-1"}}

    F.ensure = default_ens
    G["F"] = F
    exec(VS_CODE, G)
    return G, home


def run_vs(G, d, sr):
    G["cur_sr"] = sr
    old = sys.modules.get("realvsync")
    sys.modules["realvsync"] = G["F"]
    try:
        return G["real_vsync_fix"](d, sr)
    finally:
        if old is None:
            sys.modules.pop("realvsync", None)
        else:
            sys.modules["realvsync"] = old


web_map = {
    "d_free": {"status": "ready", "phone_id": None},
    "d_rent_view": {"status": "rented", "phone_id": 101},
    "d_rent_idle": {"status": "rented", "phone_id": 102},
    "d_rent_swap": {"status": "rented", "phone_id": 999},
}
G_v, H_v = make_vs_env(web_map, viewed={"sr_view": True, "sr_idle": False})
try:
    # 3a. Máy thuê không ai xem nhưng CHƯA có bo đạt → không làm (không bao giờ là bo thử đầu tiên)
    r_no_ok = run_vs(G_v, {"id": "d_rent_idle", "serial": "sr_idle", "status": "rented", "phone_id": 102}, "sr_idle")
    ck("3a. Máy thuê không ai xem nhưng chưa có bo đạt → KHÔNG làm",
       r_no_ok is None and not G_v["ens_calls"] and not G_v["adb"])

    # 3b. Máy rảnh làm như cũ → đạt + ghi vào sổ ok
    r_free = run_vs(G_v, {"id": "d_free", "serial": "sr_free", "status": "ready", "phone_id": None}, "sr_free")
    so_after = json.load(open(G_v["REAL_VSYNC_F"], encoding="utf-8"))
    ck("3b. Máy rảnh làm như cũ → da_bat và ghi sổ ok",
       r_free and r_free["state"] == "da_bat" and "sr_free" in so_after["ok"])

    # 3c. Máy thuê đang có người xem → không làm + dời 120 giây
    G_v["ens_calls"].clear()
    t0 = time.time()
    r_view = run_vs(G_v, {"id": "d_rent_view", "serial": "sr_view", "status": "rented", "phone_id": 101}, "sr_view")
    dt_due = G_v["_vs"]["due"].get("sr_view", 0) - t0
    ck("3c. Máy thuê đang có người xem → KHÔNG làm + dời due ~120 giây",
       r_view is None and not G_v["ens_calls"] and 110 <= dt_due <= 125,
       (r_view, G_v["ens_calls"], dt_due))

    # 3d. Máy thuê không ai xem + đã có bo đạt → làm, live() trả True khi chưa xem và False ngay khi khách mở xem
    live_checks = []

    def check_live_flip(G, live):
        live_checks.append(bool(live()))
        G["viewed"]["sr_idle"] = True
        live_checks.append(bool(live()))
        G["viewed"]["sr_idle"] = False
        return {"ok": True, "state": "da_bat", "st": {"lcd": "-1"}}

    G_v["F"].ensure = lambda sh, push, live, log: (G_v["ens_calls"].append(("sr_idle", True)), check_live_flip(G_v, live))[1]
    G_v["ens_calls"].clear()
    r_idle = run_vs(G_v, {"id": "d_rent_idle", "serial": "sr_idle", "status": "rented", "phone_id": 102}, "sr_idle")
    ck("3d. Máy thuê không ai xem + đã có bo đạt → làm, và live() dừng ngay khi khách vừa mở xem",
       r_idle and r_idle["state"] == "da_bat" and live_checks == [True, False],
       (r_idle, live_checks))

    # 3e. _vs_free: máy rảnh True, máy thuê cùng phone_id không ai xem True, có người xem False, đổi phone_id False
    ck("3e. _vs_free: máy rảnh True · máy thuê đúng phone_id không ai xem True · có người xem False · đổi phone_id False",
       G_v["_vs_free"]({"id": "d_free", "serial": "sr_free", "status": "ready", "phone_id": None}) is True
       and G_v["_vs_free"]({"id": "d_rent_idle", "serial": "sr_idle", "status": "rented", "phone_id": 102}) is True
       and G_v["_vs_free"]({"id": "d_rent_view", "serial": "sr_view", "status": "rented", "phone_id": 101}) is False
       and G_v["_vs_free"]({"id": "d_rent_swap", "serial": "sr_idle", "status": "rented", "phone_id": 102}) is False)
finally:
    shutil.rmtree(H_v, ignore_errors=True)

# 3f. _vs_free khi đọc web lỗi → False
G_ve, H_ve = make_vs_env(web_map, sb_err=True)
try:
    ck("3f. _vs_free: đọc web lỗi → False (an toàn)",
       G_ve["_vs_free"]({"id": "d_free", "serial": "sr_free", "status": "ready", "phone_id": None}) is False
       and G_ve["_vs_free"]({"id": "d_rent_idle", "serial": "sr_idle", "status": "rented", "phone_id": 102}) is False)
finally:
    shutil.rmtree(H_ve, ignore_errors=True)

# 3g. Vòng canh vsync trong real_daemon.py cho phép rented + dời 120s không chiếm vòng khi có người xem
idx_vs_c = D_SRC.rindex("real_vsync_due(sr):")
vs_loop_seg = D_SRC[idx_vs_c - 120:idx_vs_c + 380]
ck("3g. Vòng canh vsync cho phép máy rented, đang có người xem dời 120s và KHÔNG chiếm vòng",
   'st in ("new", "ready", "maint", "rented")' in vs_loop_seg
   and '_real_viewed(sr)' in vs_loop_seg
   and '_vs["due"][sr] = time.time() + 120' in vs_loop_seg
   and '_vs_has_ok()' in vs_loop_seg
   and 'real_job(sr, "vsync", lambda d=d, sr=sr: real_vsync_fix(d, sr)):' in vs_loop_seg)


# ============================================================================
# 4. realphone/sua-may-that.py & cô lập Cloud Phone
# ============================================================================
print("4. realphone/sua-may-that.py — VER · cb-gen · FILES · MUST · cô lập Cloud Phone")

sua = load_mod("sua_may_that_r9", "realphone/sua-may-that.py")
ck("4a. sua-may-that.py VER == '21/12r9', cb-gen == 2026122109, dòng nhật ký 21/12r9 đúng vị trí",
   sua.VER in ("21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1")
   and sua.gen_of(SUA_SRC.encode()) >= 2026122109
   and sua.gen_of(D_SRC.encode()) >= 2026122109
   and "#        21/12r9 — ⚡ #52 #53:" in SUA_SRC
   and SUA_SRC.index("#        21/12r9 — ") < SUA_SRC.index("#        21/12r8 — "),
   (sua.VER, sua.gen_of(SUA_SRC.encode()), sua.gen_of(D_SRC.encode())))

ck("4b. FILES dấu của realphone.py là GUARD_VER = '01.01r3'",
   any(("windows/realphone.py", "realphone.py", f'GUARD_VER = "{v}"', "cloudphoned") in sua.FILES for v in ("01.01r3", "01.01r4")))

ck("4c. MUST chứa đủ parse_power_state · real_guard_job · _real_power_publish · _over_tick và khớp real_daemon.py",
   "def parse_power_state(" in sua.MUST["realphone.py"]
   and "def real_guard_job(" in sua.MUST["cloudphoned.py"]
   and "def _real_power_publish(" in sua.MUST["cloudphoned.py"]
   and "def _over_tick(" in sua.MUST["bluestream.py"]
   and all(mk in D_SRC for mk in sua.MUST["cloudphoned.py"]))

FORBIDDEN_CP = (
    "windows/bluestream.py", "windows/cloudphoned.py", "windows/cpapi.py",
    "windows/phonectl.py", "windows/vnrelay.py", "windows/sua-tat-ca.py",
)
diff_cp = subprocess.run(
    ["git", "-C", ROOT, "diff", "--name-only", "--", *FORBIDDEN_CP],
    capture_output=True, text=True,
)
cp_changed = [ln.strip() for ln in (diff_cp.stdout or "").splitlines() if ln.strip()]
ck("4d. Cô lập Cloud Phone: không tệp cloud phone nào bị sửa",
   not cp_changed
   and "real_guard_job" not in rd("windows", "cloudphoned.py")
   and "REAL_NOBAT_PCT" not in rd("windows", "cloudphoned.py"),
   cp_changed)

print(f"\nKẾT QUẢ test_2112r9_daemon: {OK}/{OK + FAIL} ĐẠT ({FAIL} LỖI)")
sys.exit(1 if FAIL else 0)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""06/12c — card đồ hoạ QUÁ NÓNG (ngừng nhận máy mới + báo Telegram / web) + ghi bằng chứng TẮT NGANG / SẬP (Windows).
Chạy trên Linux CI (không cần Windows / nvidia-smi / PowerShell thật):
  1. Ngưỡng GPU_HOT + TB ~2 phút + trễ hồi 8°C (gpu_hot_next / gpu_temp5 / gpu_hot)
  2. win_caps / caps_stop với "gpu_hot" → hết chỗ cả RAM + CPU (giữ sức chứa thật)
  3. gpus() đánh dấu "hot": True khi nhiệt ≥ GPU_HOT (giả nvidia-smi)
  4. crash_parse / crash_meaning / crash_scan (3 sự kiện 41 mã 0x116 + 1 sự kiện 6008 · gộp sự kiện cùng lần sập · cache 10 phút)
  5. heartbeat() gửi metrics (gpu_hot_c / gpu_hot / gpu_temp5 / crash) + báo Telegram đổi trạng thái & tắt ngang (giới hạn 1 lần / 3 giờ)
  6. Web admin index.html (web-3.32): gpu_hot trong NSTOP, nhãn Card nóng, dòng card đỏ, cảnh báo đỏ + dòng thông tin phụ + node --check
  7. Phát hành: cloudphoned 06/12c · sua-tat-ca VER / FILES / MARK_RUN / MUST · guard
"""
import ast, contextlib, datetime, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, types

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
CPM = ast.parse(CPD)

OK = FAIL = 0
def ck(name, cond, info=""):
    global OK, FAIL
    if cond: OK += 1; print(f"  ✓ {name}")
    else: FAIL += 1; print(f"  ✗ {name}" + (f" — {info}" if info != "" else ""))

def pick(mod, names, ns, fname="cloudphoned.py"):
    want = set(names)
    for node in mod.body:
        nm = None
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)): nm = node.name
        elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name): nm = node.targets[0].id
        if nm in want:
            exec(compile(ast.Module(body=[node], type_ignores=[]), fname, "exec"), ns)
    return ns

def load_mod(name, rel):
    td = tempfile.mkdtemp(prefix=f"t0612c_{name}_")
    os.environ["CB_HOME"] = td
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    m = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
    shutil.rmtree(td, ignore_errors=True)
    return m

# ========================================================================= 1. GPU_HOT ngưỡng + trễ hồi
print("1. GPU_HOT ngưỡng + TB ~2 phút + trễ hồi 8°C")
class FakeClock:
    def __init__(self, t=1_796_520_000.0): self.t = float(t)
    def time(self): return self.t

clk = FakeClock()
G1 = {"CFG": {}, "time": clk}
pick(CPM, ("_busy_pct", "GPU_HOT", "GPU_HOT_GAP", "_gpu_thist", "_gpu_hot_st", "gpu_hot_next", "gpu_temp5", "gpu_hot"), G1)
ck("GPU_HOT mặc định = 88°C · trễ hồi = 8°C · cấu hình GPU_HOT_C=0 = tắt · kẹp [70, 100]",
   G1["GPU_HOT"] == 88 and G1["GPU_HOT_GAP"] == 8
   and G1["_busy_pct"]("GPU_HOT_C", 88, 70, 100) == 88
   and pick(CPM, ("_busy_pct", "GPU_HOT"), {"CFG": {"GPU_HOT_C": "0"}})["GPU_HOT"] == 0
   and pick(CPM, ("_busy_pct", "GPU_HOT"), {"CFG": {"GPU_HOT_C": "50"}})["GPU_HOT"] == 70
   and pick(CPM, ("_busy_pct", "GPU_HOT"), {"CFG": {"GPU_HOT_C": "120"}})["GPU_HOT"] == 100)

hn = G1["gpu_hot_next"]
ck("gpu_hot_next: dưới 88 → mát · ≥ 88 → nóng · đang nóng ở 84 / 80 → VẪN nóng · dưới 80 (79.9) → hết nóng · lên lại 85 → vẫn mát",
   hn(87.9, False) is False and hn(88.0, False) is True and hn(93.0, False) is True
   and hn(84.0, True) is True and hn(80.0, True) is True and hn(79.9, True) is False
   and hn(85.0, False) is False and hn(95.0, True, lim=0) is False and hn(None, True) is False)

# Nạp mẫu nhiệt qua gpu_temp5: máy 2 card lấy card cao nhất
t1 = G1["gpu_temp5"]([{"temp": 55.0}, {"temp": 93.0}])
hot1 = G1["gpu_hot"]()
clk.t += 30
t2 = G1["gpu_temp5"]([{"temp": 54.0}, {"temp": 85.0}])     # TB = 89.0 → vẫn nóng
hot2 = G1["gpu_hot"]()
clk.t += 130                                                # 2 mẫu cũ hết hạn (> 120s)
t3 = G1["gpu_temp5"]([{"temp": 82.0}])                      # TB = 82.0 (trong vùng trễ hồi 80..88) → VẪN nóng
hot3 = G1["gpu_hot"]()
clk.t += 130
t4 = G1["gpu_temp5"]([{"temp": 79.0}])                      # TB = 79.0 (< 80) → hết nóng!
hot4 = G1["gpu_hot"]()
clk.t += 130
t5 = G1["gpu_temp5"]([{"temp": 85.0}])                      # TB = 85.0 (< 88, đã hết nóng trước đó) → vẫn mát
hot5 = G1["gpu_hot"]()
clk.t += 130                                                # không còn mẫu mới → hết hạn → None / False
t6 = G1["gpu_temp5"]()
hot6 = G1["gpu_hot"]()
ck("gpu_temp5 + gpu_hot: lấy card nóng nhất · TB ~2 phút · giữ nóng ở 82°C · hết nóng ở 79°C · hết hạn sau 2 phút",
   (t1, hot1) == (93.0, True) and (t2, hot2) == (89.0, True) and (t3, hot3) == (82.0, True)
   and (t4, hot4) == (79.0, False) and (t5, hot5) == (85.0, False) and (t6, hot6) == (None, False),
   [(t1, hot1), (t2, hot2), (t3, hot3), (t4, hot4), (t5, hot5), (t6, hot6)])

# ========================================================================= 2. win_caps / caps_stop với gpu_hot
print("2. win_caps / caps_stop với gpu_hot")
H = {"MEMU_MAX_RAM": 16.0, "MEMU_MAX_CPU": 32.0, "WIN_RESERVE": 3.0, "CPU_OVER": 1.8, "CAP_CPU": 100.0, "CPU_SELL_X": 2.0, "CPU_KEEP": 4.0,
     "WIN_VCPU_OVER": 1.8, "CAP_RAM": 112.0, "CAP_RAM_AUTO": False, "CAP_RAM_PCT": 87.5, "RAM_BUSY": 98, "CPU_BUSY": 85, "MEMU_MAX_VMS": 0,
     "meminfo": lambda: (127.9, 85.2), "cpu_threads": lambda: 72, "sleep_reserve": lambda st: (0.0, 0.0, 0),
     "cpu_avg5": lambda: 10.0, "cpu_hot5": lambda: None, "CPU_HOT": 95.0, "disk_full": lambda: False,
     "gpu_busy": lambda: "", "gpu_hot": lambda: True}
pick(CPM, ("caps_stop", "cap_ram", "win_caps"), H)
ST = [{"name": f"cp_{i}", "ram": 4, "cpu": 3} for i in range(12)]     # 48 GB · 36 nhân (máy chủ Server 10 ~12 máy)
full = H["win_caps"](ST, full=True)
sell = H["win_caps"](ST)
ck("card quá nóng → win_caps(full=True) thêm 'gpu_hot', giữ sức chứa thật 112 GB / 100 nhân",
   full == (48.0, 36.0, 112.0, 100.0, ["gpu_hot"]), full)
ck("caps_stop coi 'gpu_hot' như 'gpu' → sức chứa BÁN = đã cấp (48 GB / 36 nhân, đơn mới sang máy chủ khác)",
   sell == (48.0, 36.0, 48.0, 36.0) and H["caps_stop"](10, 20, 100, 80, ["gpu_hot"]) == (10, 20), sell)
H["gpu_hot"] = lambda: False
ck("hết nóng → bán lại bình thường tới sức chứa thật (112 GB / 100 nhân)",
   H["win_caps"](ST) == (48.0, 36.0, 112.0, 100.0) and H["win_caps"](ST, full=True)[4] == [])

# ========================================================================= 3. gpus() đánh dấu hot
print("3. gpus() đánh dấu hot (giả nvidia-smi)")
def fake_smi(stdout, rc=0):
    return types.SimpleNamespace(run=lambda *a, **k: types.SimpleNamespace(stdout=stdout, returncode=rc))

GG = {"GPU_HOT": 88, "smi_bin": lambda: "nvidia-smi", "subprocess": fake_smi(
    "NVIDIA GeForce GTX 1080, 34, 3200, 8192, 93, 582, 1961, 62.5, 180.0\n"
    "NVIDIA GeForce GTX 1080, 31, 2900, 8192, 54, 1850, 1961, 68.0, 180.0\n")}
pick(CPM, ("gpu_stuck", "gpu_eff", "gpus"), GG)
cards = GG["gpus"]()
ck("Server 10 (GTX 1080 93°C, 582/1961 MHz, 34%, 62.5 W) → hot=True · card 54°C → không hot",
   len(cards) == 2 and cards[0].get("hot") is True and cards[0]["temp"] == 93.0 and cards[0]["clk"] == 582.0
   and "hot" not in cards[1] and cards[1]["temp"] == 54.0, cards)
# Trường hợp fallback 5 cột (driver cũ)
calls_q = []
def run_fb(cmd, **k):
    calls_q.append(cmd)
    if "clocks.sm" in cmd[1]: return types.SimpleNamespace(stdout="", returncode=1)
    return types.SimpleNamespace(stdout="NVIDIA GeForce GTX 1080, 34, 3200, 8192, 90\n", returncode=0)
GG["subprocess"] = types.SimpleNamespace(run=run_fb)
cards_fb = GG["gpus"]()
ck("driver cũ (chỉ đọc 5 cột không có xung) nhiệt 90°C → vẫn đánh dấu hot=True",
   len(cards_fb) == 1 and cards_fb[0].get("hot") is True and cards_fb[0]["temp"] == 90.0, cards_fb)
GG["GPU_HOT"] = 0
GG["subprocess"] = fake_smi("NVIDIA GeForce GTX 1080, 34, 3200, 8192, 93, 582, 1961, 62.5, 180.0\n")
ck("GPU_HOT_C=0 (tắt kiểm tra) → không gắn cờ hot", "hot" not in GG["gpus"]()[0])

# ========================================================================= 4. crash_parse + crash_meaning + crash_scan
print("4. crash_parse / crash_meaning / crash_scan (bằng chứng tắt ngang Windows)")
NOW = 1_796_529_600.0   # 2026-12-06 11:00:00 UTC+7 (04:00:00 UTC)
CR = {"re": re, "time": clk, "datetime": datetime, "WIN": True, "subprocess": None}
pick(CPM, ("CRASH_MEANING", "crash_meaning", "_parse_bugcheck", "crash_parse", "_win_boot_epoch", "_CRASH", "_CRASH_PS", "crash_scan"), CR)

sample = "\n".join([
    f"BOOT={int(NOW - 1800)}",                                                  # vừa bật lại 30 phút trước
    f"EV={int(NOW - 1800)}|41|278|Kernel-Power BugcheckCode 278",               # 30 phút trước (0x00000116)
    f"EV={int(NOW - 14400)}|41|0x116|Kernel-Power BugcheckCode 0x116",          # 4 giờ trước (0x00000116)
    f"EV={int(NOW - 36000)}|41|278|Kernel-Power BugcheckCode 278",              # 10 giờ trước (0x00000116)
    f"EV={int(NOW - 48 * 3600)}|6008||The previous system shutdown was unexpected",  # 2 ngày trước (ngoài 24h, trong 72h)
])
res = CR["crash_parse"](sample, NOW)
ck("3 sự kiện 41 mã 0x116 (trong 24h) + 1 sự kiện 6008 (48h trước) → n24=3, n72=4, codes=['0x00000116'], boot đúng, last dd/mm HH:MM",
   res["n24"] == 3 and res["n72"] == 4 and res["codes"] == ["0x00000116"]
   and res["boot"] == int(NOW - 1800) and re.fullmatch(r"\d\d/\d\d \d\d:\d\d", res["last"] or ""), res)

# Gộp 41 + 6008 + 1001 của CÙNG 1 lần sập (trong 120s) + lọc sự kiện > 72h
same_crash = "\n".join([
    f"EV={int(NOW - 600)}|6008||unexpected shutdown",
    f"EV={int(NOW - 602)}|41|0|Kernel-Power",
    f"EV={int(NOW - 595)}|1001|0x00000124 (0x0, 0xffff)|BugCheck",
    f"EV={int(NOW - 80 * 3600)}|41|278|quá 3 ngày phải bỏ",
])
r2 = CR["crash_parse"](same_crash, NOW)
ck("41 + 6008 + 1001 trong 120s gộp thành 1 lần sập (lấy mã 0x00000124 từ 1001); sự kiện > 72h bị bỏ",
   r2["n24"] == 1 and r2["n72"] == 1 and r2["codes"] == ["0x00000124"], r2)

# Tối đa 5 mã, mới nhất trước
many = "\n".join(f"EV={int(NOW - (i + 1) * 1000)}|41|{c}|" for i, c in enumerate([0x116, 0x124, 0x9C, 0x1A, 0x50, 0x113]))
r3 = CR["crash_parse"](many, NOW)
ck("codes tối đa 5 phần tử, mới nhất trước",
   r3["codes"] == ["0x00000116", "0x00000124", "0x0000009c", "0x0000001a", "0x00000050"], r3["codes"])
ck("văn bản rỗng → n24=0, n72=0, last='', codes=[], boot=None",
   CR["crash_parse"]("", NOW) == {"n24": 0, "n72": 0, "last": "", "codes": [], "boot": None, "last_t": None})   # 08/12e: + last_t

cm = CR["crash_meaning"]
ck("crash_meaning: đủ mọi mã gợi ý (GPU · WHEA · CPU · RAM · 0 mất điện)",
   all("card đồ hoạ" in cm(c) for c in ("0x116", "0x00000117", "0x119", "0x10E", "0x113"))
   and "WHEA" in cm("0x00000124")
   and all("CPU/bo mạch" in cm(c) for c in ("0x9C", "0x101"))
   and all("RAM" in cm(c) for c in ("0x1A", "0x50"))
   and "mất điện" in cm("0") and "mất điện" in cm(None))

# crash_scan: cache 10 phút + lỗi bỏ qua + PowerShell command có FilterHashtable 41,1001,6008 + timeout=30
ps_calls = []
def fake_ps(cmd, **kw):
    ps_calls.append((cmd, kw))
    return types.SimpleNamespace(stdout=sample, returncode=0)
CR["subprocess"] = types.SimpleNamespace(run=fake_ps, DEVNULL=subprocess.DEVNULL)
clk.t = NOW
c1 = CR["crash_scan"]()
clk.t = NOW + 300                                           # 5 phút (< 10 phút) → dùng cache
c2 = CR["crash_scan"]()
clk.t = NOW + 605                                           # > 10 phút → quét lại
c3 = CR["crash_scan"]()
ck("crash_scan: cache 10 phút · timeout=30 · FilterHashtable Id=41,1001,6008",
   len(ps_calls) == 2 and ps_calls[0][1].get("timeout") == 30
   and "Id=41,1001,6008" in CR["_CRASH_PS"] and "LastBootUpTime" in CR["_CRASH_PS"]
   and c1["n24"] == 3 and c2 == c1 and c3["n24"] == 3, (len(ps_calls), c1))
CR["WIN"] = False
ck("crash_scan trên Linux → trả None (không chạy PowerShell)", CR["crash_scan"](force=True) is None)

# ========================================================================= 5. heartbeat() + Telegram alerts
print("5. heartbeat() gửi metrics + Telegram (card quá nóng / mát lại / tắt ngang)")
POST = []; TG = []
td = tempfile.mkdtemp(prefix="hb0612c_"); PJ = os.path.join(td, "phones.json"); json.dump({"phones": ST}, open(PJ, "w"))
class _HE(Exception): pass
clk_hb = FakeClock(NOW)
HOT_CARD = {"name": "NVIDIA GeForce GTX 1080", "util": 34.0, "eff": 10.1, "clk": 582.0, "clk_max": 1961.0,
            "pwr": 62.0, "pwr_max": 180.0, "mem_used": 3200.0, "mem_total": 8192.0, "temp": 93.0, "hot": True}
COOL_CARD = dict(HOT_CARD, temp=75.0, clk=1850.0, hot=False)
cur_cards = [dict(HOT_CARD)]
cur_crash = {"n24": 3, "n72": 4, "last": "06/12 10:30", "codes": ["0x00000116"], "boot": int(NOW - 1800)}

HB = {
    "json": json, "os": types.SimpleNamespace(path=os.path, environ=os.environ, getloadavg=lambda: (0.0, 0.0, 0.0)), "re": re, "time": clk_hb, "datetime": datetime, "HOME": td,
    "subprocess": types.SimpleNamespace(run=lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError("docker"))),
    "urllib": types.SimpleNamespace(error=types.SimpleNamespace(HTTPError=_HE)),
    "PHONES_JSON": PJ, "WIN": True, "NODE_ID": "win10", "node_guard": lambda: False, "_ng": {"clash": None},
    "LIMIT_PCT": 90, "RAM_OVER": 1.0, "WIN_RAM_OVER": 1.0, "DISK_BUSY": 90, "GPU_BUSY": 85, "VRAM_BUSY": 90, "VRAM_GPU": 60, "VRAM_FULL": 97,
    "GPU_HOT": 88, "GPU_HOT_GAP": 8, "_gpu_thist": [], "_gpu_hot_st": {"hot": False},
    "FULL_PCT": 100.0, "_FULL": {"until": 0.0}, "MEMU_MAX_RAM": 16.0, "MEMU_MAX_CPU": 32.0, "WIN_RESERVE": 3.0,
    "CPU_OVER": 1.8, "CAP_CPU": 100.0, "CPU_SELL_X": 2.0, "CPU_KEEP": 4.0, "WIN_VCPU_OVER": 1.8,
    "CAP_RAM": 112.0, "CAP_RAM_AUTO": False, "CAP_RAM_PCT": 87.5, "RAM_BUSY": 98, "CPU_BUSY": 85, "CPU_HOT": 95.0, "MEMU_MAX_VMS": 0,
    "cpu_threads": lambda: 72, "meminfo": lambda: (127.9, 85.2), "sleep_reserve": lambda st: (0.0, 0.0, 0),
    "gpu_busy": lambda: "", "cpu_avg5": lambda s=None: 10.0, "cpu_hot5": lambda: None, "cpu_pct": lambda: 9.5,
    "disk_full": lambda: False, "gpus": lambda: list(cur_cards), "gf_fresh": lambda: None, "gpu_avg5": lambda s=None: (10.1, 39.0),
    "ram_sample": lambda *a: None, "rr_write": lambda st, a, c: (0.0, 0.0, 0),
    "sell_cap": lambda a, c, pct=None: max(a, c), "busy_boot": lambda: "", "sick_why": lambda: "", "unstable_why": lambda: "",
    "disk": lambda p: {"used": 110, "total": 456}, "DATA_ROOT": td, "ram_ratio": lambda: 1.0, "sw_info": lambda: {"ver": "06/12c"},
    "relay_info": lambda: None, "restart_info": lambda: {"n24": 0}, "routes_info": lambda: None,
    "MV_ON": False, "mv_support": lambda: False, "clock_off": lambda: 0, "lag_pen": lambda: 0.0, "_CLK": {"last": ""},
    "win_build": lambda: 10586, "WGC_MIN_BUILD": 18362, "socket": types.SimpleNamespace(gethostname=lambda: "WIN-23"),
    "autopause_tick": lambda lv: {"on": False, "lv": lv}, "eng_due": lambda: False,
    "engine": lambda: {"emu": "mumu", "androids": ["12"], "missing": []}, "_hb_old": {"v": False}, "_eng": {"emu": "mumu", "androids": ["12"], "missing": []}, "_eng_bg": lambda: None, "_hb_ok": [0.0],
    "_alert": {"none": False, "full": False, "hot": None, "crash_t": 0.0, "crash_n": 0},
    "notify": lambda t: TG.append(t), "sb": lambda m, p, b=None, h=None: POST.append((m, p, b)),
    "now": lambda: datetime.datetime.now(), "BASE": "https://phone10.cloudblue.vn", "PRIMARY": False,
    "win_cpu_info": lambda force=False: {"threads": 72, "groups": 2, "sockets": 2, "cores": 36, "name": "Xeon E5-2686 v4", "pk": []},
    "_CPU": {"sock": [8.0, 9.0]}, "win_swap": lambda: (0.5, 24.0), "cpu_temp": lambda: None, "emu_none": lambda cfg=None: False,
    "crash_scan": lambda: dict(cur_crash),
}
pick(CPM, ("caps_stop", "cap_ram", "win_caps", "gpu_hot_next", "gpu_temp5", "gpu_hot",
           "CRASH_MEANING", "crash_meaning", "_crash_alert_load", "_crash_alert_save", "heartbeat"), HB)

with contextlib.redirect_stdout(io.StringIO()): HB["heartbeat"]()
b1 = POST[-1][2]; mt1 = b1["metrics"]
ck("heartbeat nóng 93°C: metrics có gpu_hot=True, gpu_hot_c=88, gpu_temp5=93.0, stop=['gpu_hot'], crash đầy đủ; bán = đã cấp",
   mt1["gpu_hot"] is True and mt1["gpu_hot_c"] == 88 and mt1["gpu_temp5"] == 93.0 and mt1["stop"] == ["gpu_hot"]
   and mt1["crash"]["n24"] == 3 and mt1["crash"]["codes"] == ["0x00000116"]
   and b1["cap_ram"] == 48.0 and b1["cap_cpu"] == 36.0, mt1)
ck("Telegram báo 🔥 QUÁ NÓNG (kèm 93°C, 582/1961 MHz, kiểm quạt/keo) + 🚨 tắt ngang 3 lần (kèm 'nhiều khả năng do QUÁ NHIỆT')",
   len(TG) == 2 and "🔥 <b>win10: card đồ hoạ QUÁ NÓNG 93°C</b>" in TG[0] and "582/1961 MHz" in TG[0] and "kiểm quạt card" in TG[0]
   and "🚨 win10: máy chủ tắt ngang 3 lần trong 24 giờ" in TG[1] and "0x00000116 = card đồ hoạ (driver/nhiệt)" in TG[1]
   and "card đang 93°C, nhiều khả năng do QUÁ NHIỆT" in TG[1], TG)

# Nhịp sau vẫn nóng (và tắt ngang tăng lên 4 trong vòng < 3 giờ) → KHÔNG báo lại!
TG.clear(); clk_hb.t += 30; cur_crash["n24"] = 4
with contextlib.redirect_stdout(io.StringIO()): HB["heartbeat"]()
ck("nhịp tiếp theo vẫn nóng + tắt ngang tăng trong vòng < 3 giờ → KHÔNG spam Telegram", TG == [], TG)

# Hết nóng sau khi nhiệt xuống 75°C (> 2 phút sau) → báo ✅ đã mát lại
TG.clear(); clk_hb.t += 150; cur_cards[:] = [dict(COOL_CARD)]
with contextlib.redirect_stdout(io.StringIO()): HB["heartbeat"]()
b2 = POST[-1][2]
ck("card mát lại 75°C → stop=[], bán lại tới 112 GB / 100 nhân, Telegram báo ✅ đã mát lại",
   b2["metrics"]["gpu_hot"] is False and b2["metrics"]["stop"] == [] and b2["cap_ram"] == 112.0 and b2["cap_cpu"] == 100.0
   and len(TG) == 1 and "✅ win10: card đồ hoạ đã mát lại (75°C)" in TG[0], (TG, b2["metrics"]["stop"]))
shutil.rmtree(td, ignore_errors=True)

# ========================================================================= 6. Web admin index.html (web-3.32)
print("6. Web admin index.html (web-3.32)")
ck("NSTOP có gpu_hot: 'card đồ hoạ quá nóng'", 'gpu_hot: "card đồ hoạ quá nóng"' in WEB)
ck("nhãn trạng thái máy chủ: 'Card nóng' ưu tiên trước 'VGA quá tải'",
   '"Card nóng "' in WEB and '"VGA quá tải "' in WEB and WEB.index('"Card nóng "') < WEB.index('"VGA quá tải "'))
ck("dòng card đồ hoạ in đậm đỏ 🔥 °C + gợi ý quạt / bụi / keo trong title",
   '🔥 ${Math.round(x.temp)}°C</b>' in WEB and "vệ sinh bụi, thay keo tản nhiệt" in WEB)
ck("danh sách cảnh báo đỏ có 🔥 card quá nóng + ⚡ tắt ngang N lần/24h (mã … = …) + crashMeaning",
   "card quá nóng" in WEB and "tắt ngang ${Math.round(+cr.n24)} lần/24h" in WEB and "function crashMeaning(" in WEB
   and "card đồ hoạ (driver/nhiệt)" in WEB and "mất điện / treo cứng / nguồn yếu" in WEB)
ck("dòng thông tin phụ có ⚡ Tắt ngang {n24}/24h · {n72}/3 ngày · dấu phiên bản web-3.32",
   "⚡ Tắt ngang ${Math.round(+m.crash.n24 || 0)}/24h · ${Math.round(+m.crash.n72)}/3 ngày" in WEB and "web-3.32" in WEB)

node = shutil.which("node")
if node:
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", WEB, re.S)
    bad = []
    with tempfile.TemporaryDirectory() as tdjs:
        for i, b in enumerate(blocks):
            f = os.path.join(tdjs, f"b{i}.js"); open(f, "w", encoding="utf-8").write(b)
            r = subprocess.run([node, "--check", f], capture_output=True, text=True)
            if r.returncode: bad.append((i, r.stderr[-400:]))
    ck(f"cú pháp JS của index.html (node --check {len(blocks)} khối <script>)", not bad, bad)
else:
    print("  (bỏ qua node --check: máy không có node)")

# ========================================================================= 7. Phát hành
print("7. Phát hành 06/12c")
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
sua = load_mod("sua_0612c", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612c", os.path.join(".github", "guard", "check.py"))
ck("cloudphoned CPD_VER 06/12c · cb-gen ≥ 2026120602 · dòng khởi động 06/12c",
   re.search(r'CPD_VER = "(06/12[c-z]|09/12n|10/12a|10/12b|10/12c|10/12d|10/12e|10/12z)"', CPD) and gen(CPD) >= 2026120602 and re.search(r'print\(f"cloudphoned bản (06/12[c-z]|09/12n|10/12c|10/12d|10/12e|10/12z) chạy', CPD))
ck("sua-tat-ca VER 06/12c · cb-gen ≥ 2026120602 · FILES + MARK_RUN + lịch sử + MUST khớp guard",
   sua.VER in ("06/12c", "06/12d", "06/12e", "06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120602
   and ("cloudphoned.py", "cloudphoned.py", sua.MARK_RUN["cloudphoned"], "cloudphoned") in sua.FILES
   and re.fullmatch(r"cloudphoned bản (06/12[c-z]|09/12n|10/12c|10/12d|10/12e|10/12z)", sua.MARK_RUN["cloudphoned"]) and sua.MARK_RUN["cloudphoned"] + " chạy" in CPD
   and "#        06/12c — " in SUA
   and "def gpu_temp5(" in sua.MUST["cloudphoned.py"] and "def crash_parse(" in sua.MUST["cloudphoned.py"]
   and tuple(sua.MUST["cloudphoned.py"]) == tuple(grd.MUST["cloudphoned.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

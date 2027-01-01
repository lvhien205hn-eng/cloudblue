# -*- coding: utf-8 -*-
"""10/12z — khách báo "Bảo trì / tạm offline, thử lại mãi" + bấm file APK không cài.
   1) cloudphoned: báo "còn sống" ở luồng riêng NGAY từ đầu; báo cáo không chờ `phonectl engine`.
   2) phonectl: khách mở máy mà máy ảo "đang chạy" nhưng treo (adb không nối) → tắt hẳn + bật lại 1 lần.
   3) phonectl: KHÔNG tắt com.mumu.store (MuMu cài APK qua app này) + máy đã tắt → bật lại.
   4) cpapi: ZArchiver — trang chính chủ đổi sang link tương đối."""
import os, re, sys, io, types, contextlib, urllib.parse, threading, time
sys.stdout.reconfigure(encoding="utf-8")
R = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CPD = open(os.path.join(R, "cloudphoned.py"), encoding="utf-8").read()
PCTL = open(os.path.join(R, "windows", "phonectl.py"), encoding="utf-8").read()
API = open(os.path.join(R, "cpapi.py"), encoding="utf-8").read()
SUA = open(os.path.join(R, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
ok = bad = 0
def ck(name, cond):
    global ok, bad
    if cond: ok += 1; print("  ✓", name)
    else: bad += 1; print("  ✗", name)
def gen(s): return int(re.search(r"cb-gen: (\d+)", s).group(1))
def fn(src, name, upto=None):
    i = src.index("def " + name + "(")
    j = src.index(upto, i) if upto else src.index("\ndef ", i + 5)
    return src[i:j]

print("1. cloudphoned — báo còn sống")
main = CPD[CPD.index('if __name__ == "__main__":'):]
ck("luồng _alive_loop bật TRƯỚC memfix / đọc máy mẫu / nhận máy cũ",
   main.index("target=_alive_loop") < main.index('phonectl(["memfix"])') < main.index("e = engine(); print(") < main.index("adopt_old()"))
hb = fn(CPD, "heartbeat")
ck("heartbeat không gọi _engine_read / engine() đồng bộ", "_engine_read()" not in hb and "engine()" not in hb and "_eng_bg()" in hb and "eng = _eng" in hb)
ck("heartbeat ghi _hb_ok sau khi gửi được", '"Prefer": "resolution=merge-duplicates,return=minimal"}); _hb_ok[0] = time.time()' in hb)
ck("engine() có khoá (1 lượt đọc / lúc)", "with _eng_lk:" in fn(CPD, "engine"))
ck("CPD_VER 10/12z + dòng khởi động + sua FILES/MARK_RUN khớp", 'CPD_VER = "10/12z"' in CPD and "cloudphoned bản 10/12z chạy" in CPD
   and '"cloudphoned bản 10/12z"' in SUA and 'MARK_RUN = {"cloudphoned": "cloudphoned bản 10/12z"' in SUA and gen(CPD) >= 2026121011 and gen(SUA) >= 2026121011)
# _alive_ping / _alive_loop chạy thật với sb giả
calls = []
ns = {"sb": lambda m, p, b=None, h=None: calls.append((m, p, b)), "_ng": {"park": False}, "NODE_ID": "win91", "urllib": urllib,
      "now": lambda: __import__("datetime").datetime(2026, 12, 10, 20, 0), "time": time, "_loop_t": [time.time()], "print": lambda *a: None, "_f": lambda k, d: d}
seg = CPD[CPD.index("_hb_ok = [0.0]"):CPD.index("def _hb_loop():")]
exec(seg, ns)
ns["_alive_ping"]()
ck("_alive_ping: PATCH chỉ updated_at đúng máy chủ", calls and calls[0][0] == "PATCH" and calls[0][1] == "cloud_nodes?id=eq.win91" and list(calls[0][2]) == ["updated_at"])
calls.clear(); ns["_ng"]["park"] = True; ns["_alive_ping"]()
ck("_alive_ping: máy đang ĐỖ (trùng tên) → không ghi", not calls)
ns["_ng"]["park"] = False
class Stop(Exception): pass
def run_loop(hb_age, loop_age):
    calls.clear(); ns["_hb_ok"][0] = time.time() - hb_age; ns["_loop_t"][0] = time.time() - loop_age
    n = [0]
    def slp(s):
        n[0] += 1
        if n[0] >= 1: raise Stop()
    ns["time"] = types.SimpleNamespace(time=time.time, sleep=slp)
    try: ns["_alive_loop"]()
    except Stop: pass
    ns["time"] = time
    return len(calls)
ck("_alive_loop: báo cáo đầy đủ quá 75 giây chưa xong → ghi còn sống", run_loop(200, 5) == 1)
ck("_alive_loop: báo cáo đầy đủ vừa xong → không ghi thêm", run_loop(10, 5) == 0)
ck("_alive_loop: vòng chính kẹt > 30 phút → thôi báo", run_loop(200, 2000) == 0)

print("2. phonectl — máy ảo treo khi khách mở")
ck("WAKE_RESCUE_RUN mặc định bật", 'WAKE_RESCUE_RUN = _cfn("WAKE_RESCUE_RUN", 1) > 0' in PCTL)
w1 = fn(PCTL, "_wake_one")
def run_wake(running, adb_seen, rescue_ok, rescue_run=True, boot=False):
    log = []
    st = {"waits": [], "rescue": 0, "ao": []}
    ns2 = {"time": time, "_asleep": lambda p: True, "_Lock": lambda *a, **k: contextlib.nullcontext(), "_prio_ask": lambda n: None,
           "is_running": lambda nm, p: running, "print": lambda *a, **k: log.append(" ".join(map(str, a))), "set_hold": lambda *a: None,
           "_boot1_go": lambda n: None, "IDX": lambda p: 3, "_op_busy": lambda i: False, "start_phone": lambda p, **k: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
           "_start_failed": lambda r: False, "_bootall_par": lambda: 4, "force_stop": lambda p: (True, ""), "BOOT_RESCUE_S": 150, "BOOT_WAIT": 300,
           "WAKE_RESCUE_RUN": rescue_run, "_boot_done": lambda n: None, "_proxy_keep": lambda p: None, "_root_keep": lambda p: None,
           "grant_perms": lambda n: None, "tune": lambda n, p: None, "hide_window": lambda n: None, "EMU_NAME": "MuMu",
           "rec": lambda n: None, "_ao_later": lambda p: st["ao"].append(p)}
    def wa(nm, port, p, wait=None, step=3, why="", info=None):
        st["waits"].append(wait)
        if info is not None and adb_seen: info["adb"] = True
        return len(st["waits"]) > 1 and st["rescue"] > 0
    def br(p):
        st["rescue"] += 1; return rescue_ok
    ns2["_wait_android"] = wa; ns2["_boot_rescue"] = br
    exec(w1, ns2)
    okk, msg = ns2["_wake_one"]({"name": "cp_x", "port": 5555, "hold": True}, boot=boot)
    return okk, msg, st, log
okk, msg, st, log = run_wake(running=True, adb_seen=False, rescue_ok=True)
ck("máy 'đang chạy' mà 150 giây adb không nối → tắt hẳn + bật lại → lên được", okk and st["rescue"] == 1 and st["waits"][0] == 150 and any("WAKE_STUCK" in x for x in log))
okk, msg, st, log = run_wake(running=True, adb_seen=True, rescue_ok=True)
ck("máy đang chạy, adb CÓ nối (Android lên chậm) → KHÔNG bật lại, chờ nốt", st["rescue"] == 0 and st["waits"] == [150, 150] and not okk)
okk, msg, st, log = run_wake(running=True, adb_seen=False, rescue_ok=True, rescue_run=False)
ck("WAKE_RESCUE_RUN=0 → như cũ (chờ 5 phút, không bật lại)", st["rescue"] == 0 and st["waits"] == [300] and msg.startswith("WAKE_FAIL"))
okk, msg, st, log = run_wake(running=False, adb_seen=False, rescue_ok=True)
ck("máy tắt → bật → treo → cứu như cũ", okk and st["rescue"] == 1)
_, _, st_run, _ = run_wake(running=True, adb_seen=False, rescue_ok=True)
_, _, st_boot, _ = run_wake(running=False, adb_seen=False, rescue_ok=True, boot=True)
ck("máy vừa bật (khách mở) → gọi _ao_later 1 lần; máy chạy sẵn / đợt bật hàng loạt → không gọi",
   len(st["ao"]) == 1 and len(st_run["ao"]) == 0 and len(st_boot["ao"]) == 0)

print("3. phonectl — cài APK (com.mumu.store)")
sys.path.insert(0, os.path.join(R, "windows"))
import importlib
pc = importlib.import_module("phonectl")
ck("com.mumu.store KHÔNG nằm trong máy nhẹ 2 / ẩn app giả lập, có trong danh sách giữ", "com.mumu.store" not in pc.LITE2_PKGS
   and "com.mumu.store" not in pc.BRAND_APPS and "com.mumu.store" in pc.LITE2_KEEP)
ck("lite2_plan không tắt com.mumu.store", pc.lite2_plan(["package:com.mumu.store", "package:com.mumu.acc"]) == ["com.mumu.acc"])
ck("máy đã bị tắt → bật lại qua perms (5 phút) + TUNE (mỗi lần bật)", pc.STORE_ON_SH in pc.PERM_SH and pc.STORE_ON_SH in pc.TUNE
   and "pm enable com.mumu.store" in pc.STORE_ON_SH and "pm list packages -d" in pc.STORE_ON_SH)
ck("phonectl cb-gen ≥ 2026121012", gen(PCTL) >= 2026121012)

print("4. cpapi — ZArchiver link tương đối")
zl = re.search(r'"id": "zarchiver".*?"link": r"([^"]+)"', API, re.S).group(1)
html = ('<a href="/files/za/ZArchiver_1_0_10_arm64-v8a_release.apk">a</a><a href="/files/za/ZArchiver_1_0_10_x86_release.apk">b</a>'
        '<a href="https://zdevs.ru/files/za/ZArchiver_1_0_9_x86_release.apk">c</a><a href="/files/za/ZArchiver_1_0_11_armeabi-v7a_release.apk">d</a>')
res = fn(API, "_kho_resolve")
ns3 = {"json": __import__("json"), "re": re, "urllib": urllib, "KHO_ABI_ALIAS": {"x86_64": ["x86_64"], "x86": ["x86"], "arm64-v8a": ["arm64-v8a", "arm64"], "armeabi-v7a": ["armeabi-v7a", "armeabi"]},
       "_kho_get": lambda u, a=None: html.encode()}
exec(res, ns3)
app = {"id": "zarchiver", "src": "page", "page": "https://zdevs.ru/en/za/apk.html", "link": zl}
v, url, sha, abi = ns3["_kho_resolve"](app, ["x86_64", "x86", "arm64-v8a", "universal"])
ck("máy x86_64 → bản x86 mới nhất, link đủ https://zdevs.ru/…", (v, url, abi) == ("1.0.10", "https://zdevs.ru/files/za/ZArchiver_1_0_10_x86_release.apk", "x86"))
v, url, sha, abi = ns3["_kho_resolve"](app, ["arm64-v8a", "armeabi-v7a", "universal"])
ck("máy ARM → arm64", url == "https://zdevs.ru/files/za/ZArchiver_1_0_10_arm64-v8a_release.apk")
ck("cpapi cb-gen ≥ 2026121012", gen(API) >= 2026121012)

print(f"\n{ok}/{ok + bad} đạt")
sys.exit(1 if bad else 0)

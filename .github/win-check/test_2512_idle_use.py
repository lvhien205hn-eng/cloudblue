#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""25/12 · Chống xoá oan trong cmd_idle (windows/phonectl.py):
  1. idle.json ghi cách đây 10 ngày, use = t - 10,5 ngày, máy idle → use mới ≈ t - 0,5 ngày (+ in 'bỏ qua X giờ không đo được' khi verbose/dry).
  2. idle.json mới, use = t - 8 ngày, seen[port] = t - 3600 → use = t - 3600.
  3. không có seen → use giữ nguyên t - 8 ngày (luật xoá đúng vẫn chạy).
  4. máy busy → use = t.
  5. máy không đo lượt này → giữ use + shift (và seen nếu mới hơn).
"""
import contextlib, datetime as _dt, io, json, os, runpy, shutil, sys, tempfile, time, types

if hasattr(sys.stdout, "reconfigure"):
    try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PHC = os.path.join(ROOT, "windows", "phonectl.py")
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:1200], flush=True)


def run_idle(G, dry=False, verbose=False, khong_ngu=True):
    buf = io.StringIO()
    a = types.SimpleNamespace(min=None, gio=None, dry=dry, verbose=verbose, khong_ngu=khong_ngu)
    with contextlib.redirect_stdout(buf):
        G["cmd_idle"](a)
    return buf.getvalue()


HOME = tempfile.mkdtemp(prefix="t2512_idle_use_")
try:
    os.makedirs(os.path.join(HOME, "redroid"), exist_ok=True)
    with open(os.path.join(HOME, "cloudphone.conf"), "w", encoding="utf-8") as f:
        f.write("EMU=mumu\nNODE_ID=win-test\n")
    old_bh = os.environ.get("BLUE_HOME")
    os.environ["BLUE_HOME"] = HOME
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            g = runpy.run_path(PHC, run_name="t2512_idle_use")
    finally:
        if old_bh is None: os.environ.pop("BLUE_HOME", None)
        else: os.environ["BLUE_HOME"] = old_bh

    G = g["cmd_idle"].__globals__
    IDLE_F = os.path.join(HOME, "redroid", "idle.json")
    G["IDLE_F"] = IDLE_F
    ck("có hằng IDLE_HOLE_S mặc định = 1800", G.get("IDLE_HOLE_S") == 1800.0, G.get("IDLE_HOLE_S"))

    DAY = 86400.0
    H = 3600.0
    phones = [
        {"name": "cp_idle", "port": 16384, "expires": "2099-01-01T00:00:00+00:00"},
        {"name": "cp_seen", "port": 16416, "expires": "2099-01-01T00:00:00+00:00"},
        {"name": "cp_noseen", "port": 16448, "expires": "2099-01-01T00:00:00+00:00"},
        {"name": "cp_busy", "port": 16480, "expires": "2099-01-01T00:00:00+00:00"},
        {"name": "cp_off", "port": 16512, "expires": "2099-01-01T00:00:00+00:00"},
    ]
    kind_map = {
        "cp_idle": ("idle", "màn hình chính · CPU 1%", 5 * DAY, 30 * DAY),
        "cp_seen": ("idle", "màn hình chính · CPU 1%", 5 * DAY, 30 * DAY),
        "cp_noseen": ("idle", "màn hình chính · CPU 1%", 5 * DAY, 30 * DAY),
        "cp_busy": ("busy", "đang mở com.roblox.client", 0.0, None),
    }
    seen_box = {}
    G["load"] = lambda: {"phones": [dict(p) for p in phones]}
    G["vms_sure"] = lambda: {"ok": 1}
    G["is_running"] = lambda nm, p, v: nm in kind_map
    G["parse_dt"] = lambda s: _dt.datetime.fromisoformat(s)
    G["now"] = lambda: _dt.datetime.now(_dt.timezone.utc)
    G["_viewers"] = lambda: (True, dict(seen_box))
    G["_idle_kind"] = lambda p, seen, t: kind_map[p["name"]]

    # 1. idle.json ghi cách đây 10 ngày, use = t - 10.5 ngày, máy idle → use mới ≈ t - 0.5 ngày
    #    + máy không đo lượt này (cp_off) cũng được cộng shift
    t1 = time.time()
    seen_box.clear()
    with open(IDLE_F, "w", encoding="utf-8") as f:
        json.dump({
            "cp_idle": {"use": t1 - 10.5 * DAY, "act": t1 - 10.5 * DAY, "since": t1 - 10.5 * DAY},
            "cp_off": {"use": t1 - 12.0 * DAY},
        }, f)
    os.utime(IDLE_F, (t1 - 10.0 * DAY, t1 - 10.0 * DAY))

    out_dry = run_idle(G, dry=True, verbose=False, khong_ngu=True)
    ck("dry in 'bỏ qua X giờ không đo được' khi gap > IDLE_HOLE_S",
       "bỏ qua " in out_dry and "giờ không đo được" in out_dry, out_dry)

    out_v = run_idle(G, dry=False, verbose=True, khong_ngu=True)
    d1 = json.load(open(IDLE_F, encoding="utf-8"))
    ck("verbose in 'bỏ qua X giờ không đo được'",
       "bỏ qua " in out_v and "giờ không đo được" in out_v, out_v)
    ck("idle.json cũ 10 ngày, use = t-10,5 ngày, máy idle → use mới ≈ t-0,5 ngày",
       abs(d1["cp_idle"]["use"] - (t1 - 0.5 * DAY)) < 15.0, (d1.get("cp_idle"), t1 - 0.5 * DAY))
    ck("máy không đo lượt này (cp_off) giữ use + shift (t-12 ngày + 10 ngày ≈ t-2 ngày)",
       abs(d1["cp_off"]["use"] - (t1 - 2.0 * DAY)) < 15.0, (d1.get("cp_off"), t1 - 2.0 * DAY))

    # 2, 3, 4, 5. file mới (gap < IDLE_HOLE_S): seen[port] cập nhật use, không seen giữ nguyên, busy → t, máy không đo giữ nguyên / seen
    t2 = time.time()
    seen_box.clear()
    seen_box["16416"] = t2 - H           # cp_seen có người xem 1 giờ trước
    seen_box["16512"] = t2 - 2 * H       # cp_off (không đo lượt này) cũng nhận seen mới hơn
    with open(IDLE_F, "w", encoding="utf-8") as f:
        json.dump({
            "cp_seen": {"use": t2 - 8 * DAY, "act": t2 - 8 * DAY, "since": t2 - 8 * DAY},
            "cp_noseen": {"use": t2 - 8 * DAY, "act": t2 - 8 * DAY, "since": t2 - 8 * DAY},
            "cp_busy": {"use": t2 - 8 * DAY, "act": t2 - 8 * DAY, "since": t2 - 8 * DAY},
            "cp_off": {"use": t2 - 8 * DAY},
        }, f)
    os.utime(IDLE_F, (t2 - 120.0, t2 - 120.0))

    run_idle(G, dry=False, verbose=False, khong_ngu=True)
    d2 = json.load(open(IDLE_F, encoding="utf-8"))
    ck("file mới, use = t-8 ngày, seen[port] = t-3600 → use = t-3600",
       abs(d2["cp_seen"]["use"] - (t2 - H)) < 5.0, (d2.get("cp_seen"), t2 - H))
    ck("không có seen → use giữ t-8 ngày (luật xoá đúng vẫn chạy)",
       abs(d2["cp_noseen"]["use"] - (t2 - 8 * DAY)) < 5.0, (d2.get("cp_noseen"), t2 - 8 * DAY))
    ck("busy → use = t",
       abs(d2["cp_busy"]["use"] - t2) < 5.0 and d2["cp_busy"]["k"] == "busy", (d2.get("cp_busy"), t2))
    ck("máy không đo lượt này nhận seen mới hơn nếu có",
       abs(d2["cp_off"]["use"] - (t2 - 2 * H)) < 5.0, (d2.get("cp_off"), t2 - 2 * H))
finally:
    shutil.rmtree(HOME, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

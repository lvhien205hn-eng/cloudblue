# -*- coding: utf-8 -*-
"""22/12b · #6 / #3 — « ping khá cao, phải mượt như Wi-Fi / 95–99 % ». Đo thật S25U 4G + nhật ký win5 22/12: khách chọn Nét 2K → trần UDP 12000
   cả trên 4G, bộ nén vọt 13–15 Mbps, trạm chỉ ~6–9 Mbps → trễ dồn +100…580 ms; hạ rồi « trả lại 10200 » (coi là sóng sụt thoáng qua) rồi leo lại
   12000 (răng cưa); UDP sập (mất 70 % gói, đứng hình 3 giây) → về TCP → nối lại là « trả lại 1660 → 10200 » → sập tiếp. Nhãn thời gian khung rung
   ±1–3 ms → điện thoại 120 Hz lúc 3 lúc 5 nhịp màn. Bài này chạy ĐÚNG mã của bluestream / real_stream với đồng hồ giả:
   1. TsGrid: nhãn đi UDP đều nhịp (30 / 60 / 120 FPS, bỏ khung, 24–25 FPS trên màn 60 Hz, lệch đồng hồ, nghỉ, đổi FPS), không lệch giờ gốc > 10 ms,
      luôn tăng; nguồn không đều nhịp → giữ giờ gốc; đường TCP vẫn dùng pts gốc; STREAM_RTC_TS_GRID=0 tắt.
   2. Trần UDP 4G/5G (RTC_CELL_MAX_KBPS 8000) mọi mức nét — Wi-Fi / máy tính / khách tự đặt kbps / đường TCP giữ như cũ.
   3. rtc_capk: hạ vì nghẽn mà đang gửi thật + ước lượng theo trễ thấp hẳn → nhớ ước lượng (không trả lại 85 % mức đang chạy).
   4. Không leo khi trễ dồn ≥ 20 ms / mất ≥ 1 % (4G/5G).
   5. UDP sập trên 4G/5G → quên mức trả lại, trần 0,75 × mức lúc sập; đỗ nền / Wi-Fi không đụng.
   Chạy: python .github/win-check/test_2212d_4g_ping.py"""
import asyncio, collections, importlib.util, io, os, random, re, sys, tempfile, types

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


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


class Clk:
    t = 1e6
    def time(s): return s.t
    def monotonic(s): return s.t
    def __getattr__(s, k): import time; return getattr(time, k)


def load(rel, conf=None):
    os.environ["CB_HOME"] = tempfile.mkdtemp(prefix="cb2212d-")
    sp = importlib.util.spec_from_file_location("m2212d_" + rel[-1].split(".")[0], os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp); o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    m.LOGS = []; m.log = lambda *a: m.LOGS.append(" ".join(str(x) for x in a)); m.vt_note = lambda *a, **k: None; m.time = Clk()
    return m


def ev(ds, P, tol=500):
    """% khoảng cách khung nằm đúng bội số của nhịp P (± tol µs)."""
    return 100.0 * sum(1 for x in ds if abs(x - P * max(1, round(x / P))) <= tol) / max(1, len(ds))


def grid(m, raw):
    g = m.TsGrid(); return [g.put(x) for x in raw]


def deltas(a, skip=0):
    return [y - x for x, y in zip(a, a[1:])][skip:]


def sess(m, net="c", os_="android 14", kbps=4000, cap=8000):
    S = m.Session; now = m.time.t
    s = types.SimpleNamespace(net=net, os=os_, name="t", kbps_cur=kbps, kbps_cap=cap, kbps_req=0, is_preview=False, last_cong=0, restart_req=None,
        rate_t=now - 60, rtc_on=True, rtc_sid=1, rtc_n=0, rtc_on_t=now - 60, inflight=collections.deque(), ack_pts=None, closed=False, calm_since=now,
        last_key_sent=now, rtc_bad=0, congest=collections.deque(maxlen=20), ceil_kbps=0, ceil_s=0, ceil_until=0, _dims_due=0.0, rtc_st=None, rtc_cst=None,
        enc=None, q="2k", cur_q="2k", t_sgap=0.0, rtc_sth=[], rtc_path="", _vt_noted=False, wait_key=False)
    for n in ("_fq_get", "_rtc_fast", "_rtc_cong", "_rtc_hold", "_rtc_stop", "_rtc_fall_mem"):
        setattr(s, n, types.MethodType(getattr(S, n), s))
    s._rate_save = lambda *a: None; s._rtc_fast_ok = lambda j=None: True; s._kcmd = lambda: False; s._rtc_diag = lambda: ""
    s.link = types.SimpleNamespace(send_nowait=lambda *a, **k: None)
    m.RTC_HUB = types.SimpleNamespace(close=lambda sid: None)
    return s


def tick(m, s, n=1, frac=0.95, rtt=40, loss=0.0, bwe=0):
    for _ in range(n):
        m.time.t += 1.0; s.restart_req = None
        k = frac * s.kbps_cur if frac <= 1.5 else frac
        s._lost = getattr(s, "_lost", 0) + int(k / 9.6 * loss)
        j = {"rtt": rtt, "loss": loss, "lost": s._lost, "kbps": int(k), "bwe": int(bwe), "_t": m.time.t}; s.rtc_st = j
        s._rtc_fast(m.time.t, j, s.kbps_cur, loss, int(bwe), False, False)
    return s.kbps_cur


for nhan, rel in (("bluestream (cloud phone · VPS GPU)", ("windows", "bluestream.py")), ("real_stream (máy thật)", ("realphone", "real_stream.py"))):
    print("==", nhan, "==")
    m = load(rel); S = rd(*rel); random.seed(2212)

    # ------------------------------------------------------------------ 1. TsGrid
    P = 1e6 / 30; raw = [int(1e9 + i * P + random.uniform(-2500, 2500)) for i in range(900)]; out = grid(m, raw)
    ck("30 FPS rung ±2,5 ms → ≥ 99 % khoảng cách đúng 33,3 ± 0,5 ms (giờ gốc chỉ ~20 %)", ev(deltas(out, 13), P) >= 99 and ev(deltas(raw, 13), P) < 40,
       (ev(deltas(out, 13), P), ev(deltas(raw, 13), P)))
    ck("… không lệch giờ gốc quá 10 ms · luôn tăng · 13 khung đầu (đang học) giữ giờ gốc",
       max(abs(a - b) for a, b in zip(raw, out)) <= 10_000 and all(y > x for x, y in zip(out, out[1:])) and out[:13] == raw[:13])
    P6 = 1e6 / 60; raw = [int(2e9 + i * P6 + random.uniform(-2000, 2000)) for i in range(900)]
    ck("60 FPS rung ±2 ms → ≥ 99 % đúng 16,7 ms", ev(deltas(grid(m, raw), 13), P6) >= 99)
    P12 = 1e6 / 120; raw = [int(3e9 + i * P12 + random.uniform(-1500, 1500)) for i in range(1200)]
    ck("120 FPS (VPS GPU) rung ±1,5 ms → ≥ 97 % đúng 8,3 ms", ev(deltas(grid(m, raw), 13), P12) >= 97)
    raw = []; i = 0
    while len(raw) < 900:
        i += 1
        if random.random() < 0.1: continue
        raw.append(int(4e9 + i * P + random.uniform(-2000, 2000)))
    ck("30 FPS bỏ 10 % khung → mọi khoảng cách là bội số đúng của 33,3 ms", ev(deltas(grid(m, raw), 13), P) >= 99.5)
    raw = []; k = 0
    for i in range(900):
        k += 2 if random.random() > 0.08 else 3; raw.append(int(5e9 + k * P6 + random.gauss(0, 1200)))
    ck("30 FPS trên màn 60 Hz, 8 % khung cách 50 ms → ≥ 95 % đúng lưới 16,7 ms", ev(deltas(grid(m, raw), 13), P6) >= 95, ev(deltas(grid(m, raw), 13), P6))
    raw = []; k = 0
    for i in range(900): k += (2, 3, 2, 3, 2)[i % 5]; raw.append(int(6e9 + k * P6 + random.gauss(0, 1000)))
    ck("24 / 25 FPS trên màn 60 Hz (33 / 50 ms xen kẽ) → ≥ 99 % đúng lưới 16,7 ms", ev(deltas(grid(m, raw), 13), P6) >= 99)
    Pd = P * 1.003; raw = [int(7e9 + i * Pd + random.uniform(-2000, 2000)) for i in range(3000)]; out = grid(m, raw)
    ck("đồng hồ máy lệch 0,3 % → bám theo, không trôi (≥ 99 %, lệch giờ gốc ≤ 5 ms)", ev(deltas(out, 13), Pd) >= 99 and max(abs(a - b) for a, b in zip(raw, out)) <= 5000)
    raw = [int(8e9 + i * P + random.uniform(-2000, 2000)) for i in range(300)]; t = raw[-1] + 1_500_000
    raw += [int(t + i * P + random.uniform(-2000, 2000)) for i in range(300)]; t = raw[-1] + P
    raw += [int(t + i * P6 + random.uniform(-1500, 1500)) for i in range(600)]; out = grid(m, raw)
    ck("nghỉ 1,5 giây → khung sau nghỉ giữ đúng khoảng nghỉ thật (± 3 ms)", abs((out[300] - out[299]) - (raw[300] - raw[299])) <= 3000, (out[300] - out[299], raw[300] - raw[299]))
    ck("đổi 30 → 60 FPS → học lại, 500 khung cuối ≥ 98 % đúng 16,7 ms", ev(deltas(out[-500:]), P6) >= 98, ev(deltas(out[-500:]), P6))
    raw = []; t = 9e9
    for i in range(3000): t += random.uniform(20000, 80000); raw.append(int(t))
    out = grid(m, raw)
    ck("nguồn KHÔNG đều nhịp (20–80 ms ngẫu nhiên) → lệch giờ gốc ≤ 10 ms, luôn tăng, ≥ 80 % khung giữ nguyên giờ gốc",
       max(abs(a - b) for a, b in zip(raw, out)) <= 10_000 and all(y > x for x, y in zip(out, out[1:])) and sum(a == b for a, b in zip(raw, out)) >= 0.8 * len(raw))
    g = m.TsGrid(); a = [g.put(x) for x in (10_000_000, 10_033_000, 10_066_000)]; b = g.put(5_000_000)
    ck("pts lùi (bộ nén bật lại) → trả đúng giờ gốc (cbrtc tự theo đồng hồ thật)", b == 5_000_000)

    # ------------------------------------------------------------------ 1b. _send_au: chỉ đường UDP đổi nhãn
    calls = []
    m.RTC_HUB = types.SimpleNamespace(au=lambda sid, key, pts, data: calls.append((sid, pts)))
    s = types.SimpleNamespace(rtc_sid=7, rtc_on=True, t_au=0.0, t_sgap=0.0, sent=0, bytes=0, last_vid_t=0.0, key_grace=0.0, last_key_sent=0.0)
    s._rtc_vui = lambda d: d; s._send_au = types.MethodType(m.Session._send_au, s)
    raw = [int(2e10 + i * P + random.uniform(-2500, 2500)) for i in range(120)]
    for x in raw: asyncio.run(s._send_au((0, b"x", False, False, x, 0)))
    ck("_send_au: khung đi cbrtc mang nhãn đều nhịp (≥ 99 %)", [c[0] for c in calls] == [7] * 120 and ev(deltas([c[1] for c in calls], 13), P) >= 99)
    s.rtc_sid = 8; asyncio.run(s._send_au((0, b"x", False, False, raw[-1] + 33_000, 0)))
    ck("_send_au: phiên cbrtc mới → lưới mới (khung đầu = giờ gốc)", calls[-1] == (8, raw[-1] + 33_000), calls[-1])
    ck("_send_au: đường TCP vẫn gửi pts GỐC (sổ ACK / độ trễ không đổi)",
       'RTC_HUB.au(self.rtc_sid, key, rpts,' in S and 'await self.link.send(S_VIDEO, struct.pack(">BQ", (1 if key else 0) | (2 if cfg else 0), pts) + data' in S)
    os.environ["STREAM_RTC_TS_GRID"] = "0"
    try:
        m0 = load(rel); m0.RTC_TS_GRID = m0.C.get("STREAM_RTC_TS_GRID", "1") != "0" and m0.RTC_TS_GRID
    finally:
        os.environ.pop("STREAM_RTC_TS_GRID", None)
    m0.RTC_TS_GRID = False; calls.clear(); m0.RTC_HUB = types.SimpleNamespace(au=lambda sid, key, pts, data: calls.append((sid, pts)))
    s0 = types.SimpleNamespace(rtc_sid=7, rtc_on=True, t_au=0.0, t_sgap=0.0, sent=0, bytes=0, last_vid_t=0.0, key_grace=0.0, last_key_sent=0.0)
    s0._rtc_vui = lambda d: d; s0._send_au = types.MethodType(m0.Session._send_au, s0)
    for x in raw[:40]: asyncio.run(s0._send_au((0, b"x", False, False, x, 0)))
    ck("công tắc STREAM_RTC_TS_GRID=0 → giữ nguyên pts gốc", [c[1] for c in calls] == raw[:40] and 'RTC_TS_GRID = str(C.get("STREAM_RTC_TS_GRID", "1")).strip() != "0"' in S)

    # ------------------------------------------------------------------ 2. trần 4G/5G mọi mức nét
    m = load(rel)

    def dims(net, q, rtc=True, req=0, real=False, os_="android 14"):
        d = types.SimpleNamespace(cur_q="bal" if q == "auto" else q, q=q, a9=False, phone={"fps": 60, "real": real}, maxh_req=0, fps_req=0, real_hz=60, kbps_req=req, rtc_on=rtc,
                                  kbps_cur=None, net=net, os=os_, src=types.SimpleNamespace(cw=1440, ch=2560), fps_over=1.0)
        m.Session._dims(d); return d.kbps_cap
    ck("4G/5G Nét 2K / Siêu nét / Nét qua UDP → trần 8000 (trước 12000 / 12000 / 10000)", [dims("c", q) for q in ("2k", "uhd", "hd")] == [8000] * 3,
       [dims("c", q) for q in ("2k", "uhd", "hd")])
    ck("máy thật Nét 2K trên 4G/5G → 8000 (trước 20000) · iPhone không báo mạng cũng vậy", dims("c", "2k", real=True) == 8000 and dims("", "2k", os_="ios 18.7") == 8000)
    ck("Wi-Fi / máy tính giữ trần cũ (12000 · máy thật 20000)", dims("w", "2k") == 12000 and dims("", "2k", os_="win") == 12000 and dims("w", "2k", real=True) == m.REAL_2K_KBPS)
    ck("khách tự đặt 15000 kbps → giữ ý khách · đường TCP (chưa / không UDP) không đổi", dims("c", "2k", req=15000) == 15000 and dims("c", "2k", rtc=False) == 12000)
    ck("Tự động trên 4G/5G vẫn 8000 · Tiết kiệm / Cân bằng không bị nâng", dims("c", "auto") == 8000 and dims("c", "eco") == m.PRESETS["eco"][2] and dims("c", "bal") == m.PRESETS["bal"][2])
    m.RTC_CELL_MAX_KBPS = 0
    ck("công tắc STREAM_RTC_CELL_MAX_KBPS=0 → như cũ (12000)", dims("c", "2k") == 12000)
    ck("hằng số: trần 8000 · ngưỡng leo 20 ms · công tắc đọc từ conf",
       'RTC_CELL_MAX_KBPS = (lambda v: max(1500, v) if v > 0 else 0)(_int_conf("STREAM_RTC_CELL_MAX_KBPS", 8000))' in S and load(rel).RTC_UP_D_MOB == 20)

    # ------------------------------------------------------------------ 3. rtc_capk: ước lượng theo trễ đáng tin = sức tải
    m = load(rel); s = sess(m, kbps=8000, cap=8000)
    tick(m, s, 30, 0.95, rtt=40)                                               # chạy yên lâu ở 8000 (mức « từng yên »)
    f = s._fq_get(); ok0 = f.get("okk")
    s._rtc_cong({"why": "gcc", "dly": 3800, "sent": 6000}); k1 = s.kbps_cur
    ck("chạy yên 30 giây ở 8000 rồi GCC báo nghẽn (ước lượng 3800 · đang gửi 6000) → hạ dưới sức tải", ok0 and k1 < 3800, (ok0, k1))
    ck("… mức nhớ để trả lại = 85 % ước lượng (~3230), KHÔNG phải 85 % mức đang chạy (6800 — bản cũ « trả lại 10200 »)",
       2800 <= f["back"] <= 3400 and not f.get("okk"), (f["back"], f.get("okk")))
    tick(m, s, 4, 0.9, rtt=45); ck("hàng chờ rút → trả lại ≤ 3400", s.kbps_cur <= 3400, s.kbps_cur)
    tick(m, s, 45, 0.95, rtt=42); ck("đường khoẻ lại (ping về nền) → ≤ 45 giây leo về ≥ 85 % mức cũ (8000), không bị ghìm", s.kbps_cur >= 6800, s.kbps_cur)
    s = sess(m, kbps=6000, cap=8000); tick(m, s, 30, 0.95)
    s._rtc_cong({"why": "gcc", "dly": 9000, "sent": 5800}); f = s._fq_get()
    ck("ước lượng không thấp hơn mức đang chạy (sóng sụt thoáng qua) → giữ cách cũ: trả lại ~85 % mức đang chạy", f["back"] >= 0.8 * 6000, f["back"])
    s = sess(m, kbps=6000, cap=8000); tick(m, s, 30, 0.95)
    s._rtc_cong({"why": "gcc", "dly": 3000, "sent": 1500}); f = s._fq_get()
    ck("gần như không gửi (màn đứng yên) mà ước lượng thấp → không tin ước lượng (bỏ qua / giữ mức cũ)", s.kbps_cur == 6000 or f.get("back", 0) >= 0.8 * 6000, (s.kbps_cur, f.get("back")))

    # ------------------------------------------------------------------ 4. không leo khi trễ bắt đầu dồn
    s = sess(m, kbps=3500, cap=8000); tick(m, s, 6, 0.95, rtt=40); k0 = s.kbps_cur
    tick(m, s, 20, 0.95, rtt=66)
    ck("4G/5G: trễ dồn 26 ms (đo thật lúc leo 8832 → 11090 rồi sập) → KHÔNG leo", s.kbps_cur == k0, (k0, s.kbps_cur))
    s = sess(m, kbps=3500, cap=8000); tick(m, s, 6, 0.95, rtt=40); tick(m, s, 30, 0.95, rtt=44)
    ck("4G/5G: trễ dồn 4 ms → vẫn leo tới trần 8000", s.kbps_cur >= 7900, s.kbps_cur)
    s = sess(m, kbps=3500, cap=8000); tick(m, s, 6, 0.95, rtt=40); k0 = s.kbps_cur; tick(m, s, 40, 0.95, rtt=42, loss=0.025)
    ck("4G/5G: mất lẻ 2,5 % đều đều do sóng (không trễ dồn) → vẫn hiểu là sóng như 20/12b, vẫn lên trần 8000", s.kbps_cur >= 7900, (k0, s.kbps_cur))
    s = sess(m, net="w", kbps=6000, cap=12000); tick(m, s, 6, 0.95, rtt=10); tick(m, s, 30, 0.95, rtt=12)
    ck("Wi-Fi: vẫn leo nhanh tới 12000 như cũ", s.kbps_cur >= 11500, s.kbps_cur)

    # ------------------------------------------------------------------ 5. UDP sập trên 4G/5G
    s = sess(m, kbps=8000, cap=8000); tick(m, s, 30, 0.95)
    s._rtc_cong({"why": "pli", "dly": 9000, "sent": 9500}); k1 = s.kbps_cur; f = s._fq_get(); b0 = f.get("back")
    s._rtc_stop("web báo đứng hình UDP 3.1 giây", tell=False, note="fall")
    ck("UDP sập (đứng hình → TCP) trên 4G → quên mức trả lại (back 0), trần = 0,75 × mức lúc sập, mức hiện tại ≤ trần",
       b0 and f["back"] == 0 and f["ceil"] == int(max(m.MIN_KBPS, k1 * 0.75)) and s.kbps_cur <= f["ceil"] and not f.get("okk"), (b0, f["back"], f["ceil"], k1, s.kbps_cur))
    ck("… ghi nhật ký + tính là 1 lần hạ (sập lặp lại → giữ trần)", any("sập trên 4G/5G" in x for x in m.LOGS) and len(f["cuts"]) >= 2)
    s.rtc_on = True; s.rtc_sid = 2; s.kbps_cur = 1660; tick(m, s, 6, 0.95, rtt=40)
    ck("nối lại UDP → KHÔNG nhảy « trả lại 1660 → 10200 »", s.kbps_cur <= f["ceil"], (s.kbps_cur, f["ceil"]))
    tick(m, s, 50, 0.95, rtt=42)
    ck("50 giây sau vẫn leo êm dưới 0,9 × trần", s.kbps_cur <= max(1660, int(f["ceil"] * 0.9)) + 1, (s.kbps_cur, f["ceil"]))
    s = sess(m, kbps=8000, cap=8000); tick(m, s, 30, 0.95); s._rtc_cong({"why": "gcc", "dly": 5000, "sent": 7600}); f = s._fq_get(); b0 = f.get("back")
    s._rtc_stop("web báo đỗ nền", tell=False, note="park")
    ck("app đỗ nền (park) → không đụng mức nhớ", f.get("back") == b0, (b0, f.get("back")))
    s = sess(m, net="w", kbps=12000, cap=12000); tick(m, s, 30, 0.95, rtt=10); s._rtc_cong({"why": "gcc", "dly": 5000, "sent": 11000}); f = s._fq_get(); b0 = f.get("back")
    s._rtc_stop("web báo đứng hình UDP 3 giây", tell=False, note="fall")
    ck("Wi-Fi sập → giữ cách cũ (không đụng mức nhớ)", f.get("back") == b0, (b0, f.get("back")))

    # ------------------------------------------------------------------ 6. hai file giống hệt
    ck("có mặt đủ: TsGrid · RTC_CELL_MAX_KBPS · _rtc_fall_mem · luật leo 20 ms",
       all(x in S for x in ("class TsGrid:", "RTC_CELL_MAX_KBPS", "def _rtc_fall_mem(self):", "if mob and (d >= RTC_UP_D_MOB or loss >= 0.01): new = cur")))


def sect(s, a, b):
    i = s.index(a); return s[i:s.index(b, i + len(a))]


BS, RS = rd("windows", "bluestream.py"), rd("realphone", "real_stream.py")
print("== 2 file ==")
ck("TsGrid + bộ điều mức + _rtc_fall_mem + _send_au (phần UDP) của 2 file giống hệt nhau",
   sect(BS, "class TsGrid:", "\ndef log(") == sect(RS, "class TsGrid:", "\ndef log(")
   and sect(BS, "def rtc_mob(", "\nRTC_BUF_MAX") == sect(RS, "def rtc_mob(", "\nRTC_BUF_MAX")
   and sect(BS, "    def _rtc_fall_mem(", "\n    def ") == sect(RS, "    def _rtc_fall_mem(", "\n    def ")
   and sect(BS, "    async def _send_au(", "        if self.rtc_on:") == sect(RS, "    async def _send_au(", "        if self.rtc_on:"))
gb = re.search(r"cb-gen:\s*(\d+)", BS).group(1); gr = re.search(r"cb-gen:\s*(\d+)", RS).group(1)
ck("số đời 2 file ≥ 2026122202", int(gb) >= 2026122202 and int(gr) >= 2026122202, (gb, gr))

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)

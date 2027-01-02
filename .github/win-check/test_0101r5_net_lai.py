# -*- coding: utf-8 -*-
"""01/01r5 · #162 — cloud phone (MuMu · Encoder NVENC/x264) mạng yếu 1 lúc rồi TỰ NÉT LẠI + đổi bộ nén KHÔNG đứng hình.
   1a–1g: bộ điều « nấc lớn » (_rtc_step) cho Encoder trên đường UDP (không hạ oan vì GCC, nâng nhanh về mức cũ / trần,
          ổn định trên đường hẹp 2500 kbps, tăng chờ 4→8→16… khi nâng hỏng, giảm fail sau 20s yên, tắt bằng RTC_STEP=0,
          phân nhánh _rtc_stats giữa Encoder và ScrcpyVideo + giữ Auto-Relay Escalation).
   2a–2f: đổi bộ nén không đứng hình (_seam_can · _seam_start · _start_video · restart_video · _NvencSlots.room).
   3a–3c: đường TCP với Encoder khi SEAM_ON (_up_gap 15s · hold_s 15s · ×1,6 + 100 · nâng lại ≤ 60s).
Chạy: python .github/win-check/test_0101r5_net_lai.py"""
import asyncio, collections, importlib.util, io, json, os, random, re, sys, tempfile, threading, time as real_time, types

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
    t = 1_000_000.0
    def time(s): return s.t
    def monotonic(s): return s.t
    def __getattr__(s, k): return getattr(real_time, k)


def load(fake_clk=True):
    home = tempfile.mkdtemp(prefix="cb0101r5-")
    os.environ["CB_HOME"] = home
    sp = importlib.util.spec_from_file_location("bs0101r5", os.path.join(ROOT, "windows", "bluestream.py"))
    m = importlib.util.module_from_spec(sp)
    o = sys.stdout; sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = o
    m.LOGS = []
    m.log = lambda *a: m.LOGS.append(" ".join(str(x) for x in a))
    m.VTS = []
    m.vt_note = lambda k, *a, **kw: m.VTS.append(k)
    if fake_clk:
        m.time = Clk()
    return m


def mk_enc_dummy(m, enc_type="nvenc"):
    e = m.Encoder.__new__(m.Encoder)
    e.enc = enc_type; e.alive = True; e.frames_in = 10; e.stopped = False
    e.proc = types.SimpleNamespace(poll=lambda: None)
    e.src = None
    return e


class StepMay:
    """1 phiên cloud phone dùng Encoder trên đường UDP với đồng hồ giả."""
    def __init__(self, m, kbps=8000, cap=8000, net="c", os_="android 14", enc=None):
        self.m = m; self.ck = m.time; self.lost = 0; S = m.Session; now = self.ck.t
        self.sent_msgs = []
        self.s = s = types.SimpleNamespace(
            net=net, os=os_, name="cp_mumu1", kbps_cur=kbps, kbps_cap=cap, kbps_req=0, is_preview=False,
            last_cong=0.0, restart_req=None, rate_t=now - 60, rtc_on=True, rtc_sid=1, rtc_n=0, rtc_on_t=now - 60,
            inflight=collections.deque(), ack_pts=None, closed=False, calm_since=now - 60, last_key_sent=now,
            rtc_bad=0, congest=collections.deque(maxlen=20), ceil_kbps=0, ceil_s=0.0, ceil_until=0.0,
            hold_s=0.0, hold_until=0.0, _dims_due=0.0, rtc_st=None, rtc_cst=None, enc=enc or mk_enc_dummy(m),
            q="auto", cur_q="bal", t_sgap=0.0, rtc_sth=collections.deque(maxlen=6), rtc_csth=collections.deque(maxlen=6),
            rtc_path="turn", _vt_noted=True, rtc_boost=True, t_start=now - 60,
            link=types.SimpleNamespace(send_nowait=lambda t, p: self.sent_msgs.append((t, p))),
        )
        for nm in ("_fq_get", "_step_enc", "_rtc_step_ok", "_rtc_step", "_rtc_fast_ok", "_rtc_fast",
                   "_rtc_escalate", "_rtc_stats", "_rtt_bloat", "_rtc_raise_ok", "_ov_note",
                   "_up_gap", "_may_raise", "_calm", "_raise_to", "_lower", "_rtc_msg"):
            setattr(s, nm, types.MethodType(getattr(S, nm), s))
        s._rate_save = lambda *a: None
        self.ha = self.len = 0; self.min = self.max = kbps

    def giay(self, n, sent=0.9, loss=0.0, rtt=40, bwe=0, lost=None, frz=False, stall=False, kb=None):
        for _ in range(n):
            self.ck.t += 1.0; s = self.s; s.restart_req = None
            k = sent * s.kbps_cur if sent <= 1.5 else sent
            self.lost += (round(k / 9.6 * loss) if lost is None else lost)
            j = {"rtt": int(rtt), "loss": float(loss), "lost": int(self.lost), "kbps": int(k), "bwe": int(bwe), "_t": self.ck.t}
            if frz or stall:
                s.rtc_cst = {"_t": self.ck.t, "frz": 1 if frz else 0, "pk": 20 if stall else 5, "fd": 0 if stall else 30}
            else:
                s.rtc_cst = {"_t": self.ck.t, "frz": 0, "pk": 20, "fd": 30}
            if kb is not None:
                s.rtc_cst["kb"] = int(kb)
            a = s.kbps_cur
            s._rtc_stats(j)
            if s.kbps_cur < a: self.ha += 1
            elif s.kbps_cur > a: self.len += 1
            self.min = min(self.min, s.kbps_cur); self.max = max(self.max, s.kbps_cur)
        return self.s.kbps_cur


print("== 1. Bộ điều nấc lớn (_rtc_step) ==")
m = load()

# 1a: 8000 kbps (net="c") → 10s mất 12% + trễ +400ms → hạ; khoẻ lại → ≤ 30s về ≥ 0.85 × cũ, tổng số lần nâng ≤ 5
a = StepMay(m, kbps=8000, cap=8000, net="c")
a.giay(3, 0.9, loss=0.0, rtt=40)
a.giay(10, 0.9, loss=0.12, rtt=440)
k_bad = a.s.kbps_cur; ha_bad = a.ha
t_rec = None; up0 = a.len
for sec in range(1, 35):
    a.giay(1, 0.9, loss=0.0, rtt=40)
    if t_rec is None and a.s.kbps_cur >= int(0.85 * 8000):
        t_rec = sec
ck("1a. 8000 kbps (4G) → 10s mất 12% + trễ +400ms → có hạ; khoẻ lại ≤ 30s về ≥ 6800, tổng số lần nâng ≤ 5",
   ha_bad >= 1 and k_bad < 8000 and t_rec is not None and t_rec <= 30 and (a.len - up0) <= 5,
   (ha_bad, k_bad, t_rec, a.len - up0, a.s.kbps_cur))

# Kiểm thêm _rtc_msg(t="on") với last_cong > 60s cho Encoder
m.time.t += 100
s_on = StepMay(m, kbps=600, cap=8000, net="c").s
s_on.rtc_on = False; s_on.last_cong = m.time.t - 90
s_on._rtc_msg(json.dumps({"t": "on", "ms": 200}).encode())
ck("1a+. _rtc_msg(t='on'): Encoder có last_cong > 60s vẫn nhảy lên mức vào UDP (không giữ mờ từ phiên trước)",
   s_on.rtc_on and s_on.kbps_cur == m.rtc_boost_k(s_on) and s_on.restart_req == "quality", (s_on.kbps_cur, s_on.restart_req))

# 1b: bắt đầu 180 kbps, mạng tốt → ≤ 45 giây tới trần 8000
b = StepMay(m, kbps=180, cap=8000, net="c")
t_cap = None
for sec in range(1, 50):
    b.giay(1, 0.9, loss=0.0, rtt=40)
    if t_cap is None and b.s.kbps_cur >= 8000:
        t_cap = sec
ck("1b. bắt đầu 180 kbps, mạng tốt → ≤ 45 giây tới trần 8000",
   t_cap is not None and t_cap <= 45 and b.s.kbps_cur == 8000, (t_cap, b.s.kbps_cur, b.len))

# 1c: bwe=100, loss=0, rtt=40, màn đứng yên (20 kbps) và màn động (0.9 × mức), 120s, frz=True → KHÔNG hạ lần nào
c1 = StepMay(m, kbps=4000, cap=8000, net="c")
c1.giay(120, 20, loss=0.0, rtt=40, bwe=100, frz=True)
c2 = StepMay(m, kbps=4000, cap=8000, net="c")
c2.giay(120, 0.9, loss=0.0, rtt=40, bwe=100, frz=True)
ck("1c. bwe=100, mất 0%, rtt=40, frz=True suốt 120s (màn đứng yên 20 kbps + màn động 0,9×mức) → KHÔNG hạ lần nào",
   c1.ha == 0 and c1.s.kbps_cur == 4000 and c2.ha == 0 and c2.s.kbps_cur >= 4000,
   (c1.ha, c1.s.kbps_cur, c2.ha, c2.s.kbps_cur))

# 1d: đường hẹp 2500 kbps (mô hình hàng chờ) 5 phút (300s)
d = StepMay(m, kbps=4000, cap=8000, net="c")
q = 0.0; buf = 2500.0 * 0.7; ks = []; low_run = max_low_run = 0
for _ in range(300):
    send_k = d.s.kbps_cur * 0.9
    q = max(0.0, q + send_k - 2500.0)
    if q > buf:
        mat = min(1.0, (q - buf) / max(1.0, send_k))
        q = buf
    else:
        mat = 0.0
    rtt = 40 + int(q / 2.5)
    delivered = min(2500.0, send_k) if mat < 0.01 else send_k
    d.giay(1, delivered, loss=round(mat * 256) / 256, rtt=rtt, bwe=2000)
    ks.append(d.s.kbps_cur)
    if d.s.kbps_cur < 800:
        low_run += 1; max_low_run = max(max_low_run, low_run)
    else:
        low_run = 0
avg_k = sum(ks) / len(ks)
ck("1d. đường hẹp 2500 kbps trong 5 phút → số lần hạ ≤ 8, TB 1000–2800, không kẹt < 800 quá 30s liền",
   d.ha <= 8 and 1000 <= avg_k <= 2800 and max_low_run <= 30,
   (d.ha, round(avg_k, 1), max_low_run, d.min, d.max))

# 1e: nâng dò mà nghẽn trong 12s → fail tăng 1,2,3; ceil = mức vừa hỏng; back = mức trước khi nâng;
#     ≤ 6s yên về đúng up_from; lần dò sau (< 60s) không quá căn(cur × ceil); nâng rồi yên ≥ 12s → fail //= 2
e = StepMay(m, kbps=1000, cap=8000, net="c")
e.giay(3, 0.9, rtt=40)
k_before = e.s.kbps_cur
e.giay(1, 0.9, rtt=40)  # good=4 -> nâng dò lần 1
k_up1 = e.s.kbps_cur
e.giay(3, 0.9, rtt=40)
e.giay(1, 0.9, rtt=300)  # nghẽn trong 12s -> fail=1, ceil=k_up1, back=up_from
f1 = e.s._gq["fail"]; ceil1 = e.s._gq["ceil"]; back1 = e.s._gq["back"]; k_drop1 = e.s.kbps_cur
t_back1 = None
for sec in range(1, 8):
    e.giay(1, 0.9, rtt=40)
    if t_back1 is None and e.s.kbps_cur == k_before:
        t_back1 = sec; break
# Chờ dò lần 2 (fail=1 -> need=8s, chưa qua 60s -> không quá sqrt(cur * ceil1))
e.giay(8, 0.9, rtt=40)
k_up2 = e.s.kbps_cur
# Nghẽn trong 12s -> fail=2, ceil=k_up2, back=k_before
e.giay(3, 0.9, rtt=40)
e.giay(1, 0.9, rtt=300)
f2 = e.s._gq["fail"]; ceil2 = e.s._gq["ceil"]; back2 = e.s._gq["back"]
t_back2 = None
for sec in range(1, 8):
    e.giay(1, 0.9, rtt=40)
    if t_back2 is None and e.s.kbps_cur == k_before:
        t_back2 = sec; break
# Đợi qua cửa sổ ceil để dò lần 3 rồi nghẽn trong 12s -> fail=3
for _ in range(70):
    e.giay(1, 0.9, rtt=40)
    if e.s.kbps_cur > k_before:
        break
k_up3 = e.s.kbps_cur
e.giay(3, 0.9, rtt=40)
e.giay(1, 0.9, rtt=300)
f3 = e.s._gq["fail"]; ceil3 = e.s._gq["ceil"]; back3 = e.s._gq["back"]
# Về lại mức cũ trong ≤ 6s, sau đó dò lên và chạy yên ≥ 12s -> fail //= 2
for _ in range(8):
    e.giay(1, 0.9, rtt=40)
    if e.s.kbps_cur == k_before:
        break
for _ in range(70):
    e.giay(1, 0.9, rtt=40)
    if e.s.kbps_cur > k_before:
        break
k_up4 = e.s.kbps_cur
e.giay(12, 0.9, rtt=40)
f_after = e.s._gq["fail"]
ck("1e. nâng dò nghẽn < 12s → fail 1,2,3 · ceil/back đúng · ≤ 6s về up_from · không quá √(cur×ceil) · yên ≥ 12s → fail//=2",
   k_up1 > k_before and (f1, f2, f3) == (1, 2, 3)
   and ceil1 == k_up1 and back1 == k_before and ceil2 == k_up2 and back2 == k_before and ceil3 == k_up3 and back3 == k_before
   and t_back1 is not None and t_back1 <= 6 and t_back2 is not None and t_back2 <= 6
   and k_before < k_up2 <= int((k_before * ceil1) ** 0.5)
   and k_up4 > k_before and f_after == f3 // 2,
   (k_up1, (f1, f2, f3), (ceil1, back1, t_back1), (k_up2, int((k_before * ceil1) ** 0.5)), (ceil2, back2, t_back2), (k_up3, ceil3, back3), k_up4, f_after))

# Kiểm ceil không bị đẩy lên cap khi đang bị ceil giới hạn
e2 = StepMay(m, kbps=5000, cap=8000, net="w")
e2.giay(3, 0.9, rtt=20)
e2.s._gq.update(ceil=7500, ceil_t=m.time.t, fail=1, good=10)
e2.s.rate_t = m.time.t - 20
e2.giay(1, 0.9, rtt=20)
ck("1e+. đang bị ceil ép (√(5000×7500) = 6123) → KHÔNG bị đẩy vượt lên cap 8000",
   5000 < e2.s.kbps_cur <= int((5000 * 7500) ** 0.5), e2.s.kbps_cur)

# 1f: RTC_STEP = False → _rtc_step_ok False, luật cũ chạy như trước
m.RTC_STEP = False
sf = StepMay(m, kbps=4000, cap=8000, net="c")
ok_step_off = sf.s._rtc_step_ok({"loss": 0.0})
sf.s.rate_t = m.time.t - 20
# Luật cũ: bwe < 0.6 * cur trong 3 giây liền -> hạ!
sf.giay(3, 0.9, loss=0.0, rtt=40, bwe=1000)
m.RTC_STEP = True
ck("1f. RTC_STEP=False → _rtc_step_ok False, luật cũ chạy như trước (hạ vì bwe thấp 3 giây)",
   ok_step_off is False and sf.s.kbps_cur < 4000 and sf.ha == 1, (ok_step_off, sf.s.kbps_cur, sf.ha))

# 1g: _rtc_stats gọi _rtc_step khi enc là Encoder, gọi _rtc_fast khi enc là ScrcpyVideo có cmd_ok (+ Auto-Relay Escalation vẫn chạy)
calls_1g = []
m_g = load()
m_g.has_cell_relay = lambda: True
m_g.client_ice_servers = lambda for_cell=False: [{"urls": ["turn:1.2.3.4:3478"]}]

g_enc = StepMay(m_g, kbps=4000, cap=8000, net="")
g_enc.s.rtc_path = "direct"
orig_step = g_enc.s._rtc_step; orig_fast = g_enc.s._rtc_fast
g_enc.s._rtc_step = lambda *a, **kw: (calls_1g.append("step"), orig_step(*a, **kw))[1]
g_enc.s._rtc_fast = lambda *a, **kw: (calls_1g.append("fast"), orig_fast(*a, **kw))[1]
for _ in range(3):
    g_enc.giay(1, 0.9, loss=0.05, rtt=185)
reice_enc = [json.loads(p.decode()) for t, p in g_enc.sent_msgs if t == m_g.S_RTC]

calls_sc = []
sv = m_g.ScrcpyVideo.__new__(m_g.ScrcpyVideo); sv.cmd_ok = True
g_sc = StepMay(m_g, kbps=4000, cap=8000, net="c", enc=sv)
orig_step2 = g_sc.s._rtc_step; orig_fast2 = g_sc.s._rtc_fast
g_sc.s._rtc_step = lambda *a, **kw: (calls_sc.append("step"), orig_step2(*a, **kw))[1]
g_sc.s._rtc_fast = lambda *a, **kw: (calls_sc.append("fast"), orig_fast2(*a, **kw))[1]
g_sc.giay(1, 0.9, loss=0.0, rtt=40)
ck("1g. _rtc_stats: Encoder → _rtc_step + vẫn chạy Auto-Relay Escalation (reice); ScrcpyVideo(cmd_ok) → _rtc_fast",
   calls_1g == ["step", "step", "step"] and len(reice_enc) == 1 and reice_enc[0].get("t") == "reice"
   and calls_sc == ["fast"], (calls_1g, reice_enc, calls_sc))

# 1h: mạng rộng, mất ngẫu nhiên đều 8–12 % gói, không trễ dồn, 200 giây, bắt đầu 8000 → ≤ 2 lần hạ và sau giây 15 luôn ≥ 8000
rng_h = random.Random(101)
h_m = StepMay(m, kbps=8000, cap=8000, net="c")
min_after15 = 8000
for sec in range(1, 201):
    h_m.giay(1, 0.9, loss=rng_h.uniform(0.08, 0.12), rtt=40 + rng_h.randint(0, 12))
    if sec > 15:
        min_after15 = min(min_after15, h_m.s.kbps_cur)
ck("1h. mạng rộng mất đều 8–12% không trễ dồn (200s, bắt đầu 8000) → số lần hạ ≤ 2, sau giây 15 luôn ≥ 8000",
   h_m.ha <= 2 and min_after15 >= 8000, (h_m.ha, min_after15, h_m.min, h_m.s.kbps_cur))

# 1i: mạng rộng, mất đều 3–7 %, bắt đầu 600 → tới 8000 trong ≤ 50 giây
rng_i = random.Random(102)
i_m = StepMay(m, kbps=600, cap=8000, net="c")
t_i = None
for sec in range(1, 61):
    i_m.giay(1, 0.9, loss=rng_i.uniform(0.03, 0.07), rtt=40 + rng_i.randint(0, 12))
    if t_i is None and i_m.s.kbps_cur >= 8000:
        t_i = sec
ck("1i. mạng rộng mất đều 3–7% bắt đầu 600 → tới 8000 trong ≤ 50 giây",
   t_i is not None and t_i <= 50, (t_i, i_m.s.kbps_cur, i_m.ha, i_m.len))

# 1j: mạng 20 Mbps, giây 20–80 tụt còn 1000 kbps (mô hình hàng chờ như 1d) rồi khoẻ lại → về 8000 trong ≤ 45s kể từ giây 80
rng_j = random.Random(103)
j_m = StepMay(m, kbps=8000, cap=8000, net="c")
q_j = 0.0; t_j = None
for sec in range(1, 161):
    bw = 1000.0 if 20 <= sec <= 80 else 20000.0
    buf = bw * 0.7
    send_k = j_m.s.kbps_cur * 0.9
    q_j = max(0.0, q_j + send_k - bw)
    if q_j > buf:
        mat = min(1.0, (q_j - buf) / max(1.0, send_k)); q_j = buf
    else:
        mat = 0.0
    rtt = 40 + rng_j.randint(0, 12) + int(q_j / (bw / 1000.0))
    delivered = min(bw, send_k) if mat < 0.01 else send_k
    j_m.giay(1, delivered, loss=round(mat * 256) / 256, rtt=rtt, bwe=int(bw * 0.8))
    if sec > 80 and t_j is None and j_m.s.kbps_cur >= 8000:
        t_j = sec - 80
ck("1j. mạng 20 Mbps, giây 20–80 tụt còn 1000 kbps rồi khoẻ lại → về 8000 trong ≤ 45s kể từ giây 80",
   t_j is not None and t_j <= 45, (t_j, j_m.min, j_m.s.kbps_cur, j_m.ha, j_m.len))

# 1k: đường hẹp 2500 kbps suốt 170 giây rồi thành 20 Mbps → về 8000 trong ≤ 90 giây
rng_k = random.Random(104)
k_m = StepMay(m, kbps=4000, cap=8000, net="c")
q_k = 0.0; t_k = None
for sec in range(1, 281):
    bw = 2500.0 if sec <= 170 else 20000.0
    buf = bw * 0.7
    send_k = k_m.s.kbps_cur * 0.9
    q_k = max(0.0, q_k + send_k - bw)
    if q_k > buf:
        mat = min(1.0, (q_k - buf) / max(1.0, send_k)); q_k = buf
    else:
        mat = 0.0
    rtt = 40 + rng_k.randint(0, 12) + int(q_k / (bw / 1000.0))
    delivered = min(bw, send_k) if mat < 0.01 else send_k
    k_m.giay(1, delivered, loss=round(mat * 256) / 256, rtt=rtt, bwe=int(bw * 0.8))
    if sec > 170 and t_k is None and k_m.s.kbps_cur >= 8000:
        t_k = sec - 170
ck("1k. đường hẹp 2500 kbps suốt 170s rồi thành 20 Mbps → về 8000 trong ≤ 90 giây",
   t_k is not None and t_k <= 90, (t_k, k_m.min, k_m.s.kbps_cur, k_m.ha, k_m.len))

# 1l: nhà mạng bóp: gói vượt 3000 kbps bị bỏ (mất = max(0, 1 − 3000/gửi)), RTT không đổi, 200s, bắt đầu 8000 → ≤ 8 lần hạ, TB ≥ 2200, không trả lại ≥ 6000 sau giây 20
rng_l = random.Random(105)
l_m = StepMay(m, kbps=8000, cap=8000, net="c")
ks_l = []; max_after20 = 0
for sec in range(1, 201):
    send_k = l_m.s.kbps_cur * 0.9
    mat = max(0.0, 1.0 - 3000.0 / max(1.0, send_k))
    l_m.giay(1, send_k, loss=round(mat * 256) / 256, rtt=40 + rng_l.randint(0, 12))
    ks_l.append(l_m.s.kbps_cur)
    if sec > 20:
        max_after20 = max(max_after20, l_m.s.kbps_cur)
avg_l = sum(ks_l) / len(ks_l)
ck("1l. nhà mạng bóp 3000 kbps (RTT không đổi, 200s, bắt đầu 8000) → ≤ 8 lần hạ, TB ≥ 2200, sau giây 20 không ≥ 6000",
   l_m.ha <= 8 and avg_l >= 2200 and max_after20 < 6000,
   (l_m.ha, round(avg_l, 1), max_after20, l_m.min, l_m.max))

# 1m: đường 20 Mbps tụt còn 700 kbps (mô hình hàng chờ bộ đệm 0,7s như 1d; app báo kb = TB 2s gần nhất của lượng nhận; rtt/loss báo trễ TB 2s), bắt đầu 3000 → trong ≤ 4s mức đã ≤ 700
m_m = StepMay(m, kbps=3000, cap=8000, net="c")
q_m = 0.0; kb_h = collections.deque(maxlen=2); rtt_h = collections.deque(maxlen=2); loss_h = collections.deque(maxlen=2)
for _ in range(5):
    send_k = m_m.s.kbps_cur * 0.9
    kb_h.append(send_k); rtt_h.append(40.0); loss_h.append(0.0)
    m_m.giay(1, send_k, loss=0.0, rtt=40, kb=int(sum(kb_h) / len(kb_h)))
t_m = None
for sec in range(1, 15):
    bw = 700.0; buf = bw * 0.7
    send_k = m_m.s.kbps_cur * 0.9
    q_prev = q_m
    q_m = max(0.0, q_m + send_k - bw)
    if q_m > buf:
        mat = min(1.0, (q_m - buf) / max(1.0, send_k)); q_m = buf
    else:
        mat = 0.0
    recv_k = min(bw, q_prev + send_k)
    rtt_now = 40.0 + q_m / (bw / 1000.0)
    kb_h.append(recv_k); rtt_h.append(rtt_now); loss_h.append(mat)
    m_m.giay(1, send_k, loss=round((sum(loss_h) / len(loss_h)) * 256) / 256,
             rtt=int(sum(rtt_h) / len(rtt_h)), kb=int(sum(kb_h) / len(kb_h)))
    if t_m is None and m_m.s.kbps_cur <= 700:
        t_m = sec
ck("1m. đường 20 Mbps tụt còn 700 kbps (bắt đầu 3000, báo kb/rtt/loss TB 2s) → trong ≤ 4 giây mức đã ≤ 700",
   t_m is not None and t_m <= 4, (t_m, m_m.s.kbps_cur, m_m.ha, m_m.min))

# 1n: rớt gói 18–26 % từng đợt 13 giây / nghỉ 12 giây, không trễ dồn, mức 3000 = trần, 200 giây → ≤ 2 lần hạ, TB ≥ 2700
rng_n = random.Random(106)
n_m = StepMay(m, kbps=3000, cap=3000, net="c")
ks_n = []
for sec in range(200):
    loss_n = rng_n.uniform(0.18, 0.26) if (sec % 25) < 13 else 0.0
    n_m.giay(1, 0.9, loss=loss_n, rtt=40 + rng_n.randint(0, 12))
    ks_n.append(n_m.s.kbps_cur)
avg_n = sum(ks_n) / len(ks_n)
ck("1n. rớt gói 18–26% từng đợt 13s / nghỉ 12s, không trễ dồn (3000 = trần, 200s) → ≤ 2 lần hạ, TB ≥ 2700",
   n_m.ha <= 2 and avg_n >= 2700, (n_m.ha, round(avg_n, 1), n_m.min, n_m.s.kbps_cur))

# 1o: không có "kb" (app cũ) và bwe = 400 lúc d ≥ 200 → hạ 1 lần xuống ≤ max(0.2×cur, 360)
o1 = StepMay(m, kbps=3000, cap=8000, net="c")
o1.giay(3, 0.9, loss=0.0, rtt=40)
o1.giay(1, 0.9, loss=0.0, rtt=260, bwe=400)
o2 = StepMay(m, kbps=1000, cap=8000, net="c")
o2.giay(3, 0.9, loss=0.0, rtt=40)
o2.giay(1, 0.9, loss=0.0, rtt=260, bwe=400)
ck("1o. không có kb (app cũ) + bwe=400 lúc d ≥ 200 → hạ 1 lần xuống ≤ max(0.2×cur, 360)",
   o1.ha == 1 and o1.s.kbps_cur <= max(int(0.2 * 3000), 360)
   and o2.ha == 1 and o2.s.kbps_cur <= max(int(0.2 * 1000), 360),
   ((o1.ha, o1.s.kbps_cur), (o2.ha, o2.s.kbps_cur)))


print("== 2. Đổi bộ nén không đứng hình (_seam_can / _seam_start) ==")
m2 = load(fake_clk=False)
m2.SEAM_WAIT_S = 0.8
m2.NVENC = m2._NvencSlots()
m2.NVENC_MAX = 3
m2.C.clear()
m2._FFNV["legacy"] = False
m2.video_mode = lambda: "nemu"


class FakeSrc:
    def __init__(self, w=720, h=1280):
        self.cw, self.ch = w, h; self.closed = False; self._resized = False; self.rate = 30
    def resized(self): return self._resized
    def set_rate(self, r): self.rate = r
    def stop(self): self.closed = True


class FakeProc:
    def __init__(self, dead=False): self.dead = dead
    def poll(self): return 1 if self.dead else None
    def kill(self): self.dead = True


class FakeEncoder(m2.Encoder):
    """Encoder giả có luồng nền phát khung giống ffmpeg thật, cấu hình hành vi theo kịch bản."""
    mode = "ok"          # ok | die | x264 | hang | race
    delay = 0.08
    instances = []

    def __init__(self, src, ow, oh, fps, kbps, on_au, cpu=False):
        self.src, self.ow, self.oh, self.fps, self.kbps, self.on_au = src, ow, oh, fps, kbps, on_au
        self.cpu = cpu; self.proc = FakeProc(dead=False); self.alive = False; self.stopped = False
        self.slot = False; self.enc = "x264" if cpu else "nvenc"; self.frames_in = 0
        self.th = None; self.started_ev = threading.Event()
        FakeEncoder.instances.append(self)

    def start(self):
        if self.enc == "nvenc":
            if FakeEncoder.mode == "x264" or not m2.NVENC.take():
                self.enc = "x264"
            else:
                self.slot = True
        self.alive = True
        self.frames_in = 1
        self.started_ev.set()
        if FakeEncoder.mode == "die":
            self.proc.dead = True; self.alive = False
            return
        if FakeEncoder.mode == "hang":
            return
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def _run(self):
        # Gửi 2 khung P trước khung khoá (phải bị bỏ qua trước khi switch)
        real_time.sleep(FakeEncoder.delay / 2)
        if self.stopped: return
        self.on_au(b"NEW_PRE_P1", False, False, 100)
        self.on_au(b"NEW_PRE_P2", False, False, 110)
        real_time.sleep(FakeEncoder.delay / 2)
        if self.stopped: return
        self.on_au(b"NEW_KEY", True, True, 200)
        real_time.sleep(0.02)
        if not self.stopped:
            self.on_au(b"NEW_P1", False, False, 233)

    def stop(self):
        self.stopped = True; self.alive = False
        if self.proc: self.proc.dead = True
        if self.slot:
            m2.NVENC.give(); self.slot = False


m2.Encoder = FakeEncoder


def mk_seam_sess(loop, vw=720, vh=1280, want=(720, 1280, 30, 3000)):
    src = FakeSrc(720, 1280)
    evlog = []
    S = m2.Session
    s = types.SimpleNamespace(
        name="cp_seam", is_preview=False, closed=False, from_android=False,
        src=src, enc=None, gen=1, vw=vw, vh=vh, fps=30, kbps=1500,
        wait_key=False, n_restart=0, n_seam=0, _dims_due=0.0, last_restart=0.0, t_rate0=0.0,
        loop=loop, aq=asyncio.Queue(), prodlog=None, n_in=0, drop=0, dr=None,
        vlock=asyncio.Lock(), phone={"fps": 30}, serial="127.0.0.1:16384",
        ctl=types.SimpleNamespace(views=[], set_view=lambda w, h: s.ctl.views.append((w, h))),
        link=types.SimpleNamespace(send_nowait=lambda t, p: evlog.append(("link", t, json.loads(p.decode())))),
        evlog=evlog, want=want,
    )
    def enq(it):
        evlog.append(("au", it[0], it[1], it[2]))
        s.aq.put_nowait(it)
    s._enqueue = enq
    s._dims = lambda: s.want
    for nm in ("_step_enc", "_seam_can", "_seam_start", "_start_video", "restart_video", "_on_au"):
        setattr(s, nm, types.MethodType(getattr(S, nm), s))
    # Tạo old_enc đang chạy tốt (giữ 1 slot NVENC)
    old_enc = FakeEncoder(src, vw, vh, 30, 1500, lambda d, k, c, p: s._on_au(1, d, k, c, p), cpu=False)
    m2.NVENC.take(); old_enc.slot = True; old_enc.alive = True; old_enc.frames_in = 50
    s.enc = old_enc
    return s, old_enc


async def run_seam_tests():
    loop = asyncio.get_running_loop()

    # 2a: bộ cũ vẫn gửi khung tới khi bộ mới có khung khoá; khung P trước key bị bỏ; sau switch bộ cũ tắt
    m2.NVENC = m2._NvencSlots(); FakeEncoder.instances.clear()
    FakeEncoder.mode = "ok"; FakeEncoder.delay = 0.12
    s, old = mk_seam_sess(loop, vw=720, vh=1280, want=(720, 1280, 30, 4000))
    stop_old = threading.Event()
    def old_pump():
        i = 0
        while not stop_old.is_set() and old.alive:
            i += 1
            s._on_au(1, f"OLD_{i}".encode(), False, False, i * 10)
            real_time.sleep(0.02)
    tp = threading.Thread(target=old_pump, daemon=True); tp.start()
    await s.restart_video()
    await asyncio.sleep(0.06)
    stop_old.set(); tp.join(1)
    aus = [x for x in s.evlog if x[0] == "au"]
    old_frames = [x for x in aus if x[1] == 1]
    new_frames = [x for x in aus if x[1] == 2]
    ck("2a. đổi êm: bộ cũ vẫn gửi khung tới khi bộ mới ra khung khoá · bỏ P trước key · bộ cũ dừng · wait_key=False · n_seam=1",
       len(old_frames) >= 2 and len(new_frames) >= 2 and new_frames[0][2] == b"NEW_KEY" and new_frames[0][3] is True
       and not any(x[2].startswith(b"NEW_PRE_") for x in aus)
       and old.stopped and s.enc is not old and s.gen == 2 and s.wait_key is False and s.n_seam == 1 and m2.NVENC.n == 1,
       (len(old_frames), new_frames[:3], old.stopped, s.gen, s.wait_key, s.n_seam, m2.NVENC.n))

    # 2b: đổi cỡ → S_SIZE tới TRƯỚC khung khoá mới, KHÔNG gửi S_SIZE lần 2 (trừ size_msg=True)
    m2.NVENC = m2._NvencSlots(); FakeEncoder.instances.clear()
    FakeEncoder.mode = "ok"; FakeEncoder.delay = 0.06
    s, old = mk_seam_sess(loop, vw=720, vh=1280, want=(540, 960, 30, 1200))
    await s.restart_video(size_msg=False)
    await asyncio.sleep(0.04)
    sz_idxs = [i for i, x in enumerate(s.evlog) if x[0] == "link" and x[1] == m2.S_SIZE]
    key_idx = next((i for i, x in enumerate(s.evlog) if x[0] == "au" and x[2] == b"NEW_KEY"), -1)
    ck("2b. đổi cỡ (720×1280 → 540×960): S_SIZE tới TRƯỚC khung khoá mới · đúng 1 lần · ctl.set_view khớp",
       len(sz_idxs) == 1 and 0 <= sz_idxs[0] < key_idx and s.evlog[sz_idxs[0]][2] == {"w": 540, "h": 960}
       and (540, 960) in s.ctl.views, (sz_idxs, key_idx, s.evlog, s.ctl.views))
    # size_msg=True vẫn gửi S_SIZE khi gọi lại
    s.evlog.clear(); s.want = (540, 960, 30, 2000)
    await s.restart_video(size_msg=True)
    await asyncio.sleep(0.04)
    ck("2b+. restart_video(size_msg=True) vẫn gửi S_SIZE khi được yêu cầu",
       any(x[0] == "link" and x[1] == m2.S_SIZE for x in s.evlog), s.evlog)

    # 2c: ffmpeg mới chết → _seam_start trả None, quay về cách cũ, wait_key=True
    m2.NVENC = m2._NvencSlots(); FakeEncoder.instances.clear()
    FakeEncoder.mode = "die"
    s, old = mk_seam_sess(loop, vw=720, vh=1280, want=(720, 1280, 30, 3000))
    r_die = s._seam_start(old, 720, 1280, 30, 3000)
    ck("2c. ffmpeg mới chết → _seam_start trả None, bộ mới tắt, giữ nguyên bộ cũ + slot",
       r_die is None and old.alive and not old.stopped and s.enc is old and s.n_seam == 0 and m2.NVENC.n == 1,
       (r_die, old.alive, s.n_seam, m2.NVENC.n))
    # Chạy qua restart_video: _seam_start hỏng → đặt wait_key=True và chạy cách cũ
    await s.restart_video()
    ck("2c+. restart_video khi đổi êm hỏng → quay về cách cũ, wait_key=True, n_seam vẫn 0",
       s.wait_key is True and s.n_seam == 0 and s.gen == 2 and old.stopped, (s.wait_key, s.n_seam, s.gen, old.stopped))

    # 2d: hết chỗ card → không đổi êm (_seam_can False · cả khi enc rơi về x264)
    m2.NVENC = m2._NvencSlots(); m2.NVENC_MAX = 1
    FakeEncoder.mode = "ok"
    s, old = mk_seam_sess(loop)  # old chiếm 1/1 slot
    can_full = s._seam_can(old)
    m2.NVENC_MAX = 3
    FakeEncoder.mode = "x264"
    r_x264 = s._seam_start(old, 720, 1280, 30, 3000)
    ck("2d. hết chỗ card → _seam_can False; nếu enc mới rơi về x264 → _seam_start trả None không dùng",
       can_full is False and r_x264 is None and s.n_seam == 0 and s.enc is old, (can_full, r_x264, s.n_seam))

    # 2e: phiên đóng giữa chừng → bộ mới bị tắt, raise Closed
    m2.NVENC = m2._NvencSlots(); m2.NVENC_MAX = 3; FakeEncoder.instances.clear()
    FakeEncoder.mode = "hang"
    s, old = mk_seam_sess(loop)
    def close_soon():
        real_time.sleep(0.08)
        s.closed = True
    threading.Thread(target=close_soon, daemon=True).start()
    raised = None
    try:
        s._seam_start(old, 720, 1280, 30, 3000)
    except m2.Closed as ex:
        raised = ex
    new_e = FakeEncoder.instances[-1]
    ck("2e. phiên đóng giữa chừng → bộ mới bị tắt, giải phóng slot, raise Closed",
       isinstance(raised, m2.Closed) and new_e.stopped and m2.NVENC.n == 1, (raised, new_e.stopped, m2.NVENC.n))

    # 2f: huỷ đúng lúc vừa chuyển (timeout nhỏ, khung khoá tới ngay sát biên) → không mất phiên
    m2.NVENC = m2._NvencSlots(); m2.NVENC_MAX = 3; FakeEncoder.instances.clear()
    m2.SEAM_WAIT_S = 0.05
    FakeEncoder.mode = "ok"; FakeEncoder.delay = 0.045
    ok_2f = True
    for _ in range(5):
        m2.NVENC = m2._NvencSlots()
        s, old = mk_seam_sess(loop)
        r = s._seam_start(old, 720, 1280, 30, 3000)
        if r is not None:
            # Đã chuyển thành công: enc mới hoạt động, old đã tắt, gen=2
            if not (s.enc is not old and old.stopped and s.gen == 2 and s.n_seam == 1 and m2.NVENC.n == 1):
                ok_2f = False; break
        else:
            # Chưa kịp chuyển: old vẫn sống, gen vẫn 1, bộ mới đã tắt, slot về 1
            if not (s.enc is old and not old.stopped and s.gen == 1 and s.n_seam == 0 and m2.NVENC.n == 1):
                ok_2f = False; break
    m2.SEAM_WAIT_S = 0.8
    ck("2f. huỷ / hết giờ đúng lúc giao tranh với khung khoá đầu → luôn nhất quán, không bao giờ mất phiên / rò slot",
       ok_2f, (s.gen, s.n_seam, old.stopped, m2.NVENC.n))


asyncio.run(run_seam_tests())


print("== 3. Đường TCP với Encoder khi SEAM_ON ==")
m3 = load()
sv3 = m3.ScrcpyVideo.__new__(m3.ScrcpyVideo); sv3.cmd_ok = True

s_enc = StepMay(m3, kbps=3000, cap=8000, net="w").s; s_enc.rtc_on = False
s_scr = StepMay(m3, kbps=3000, cap=8000, net="w", enc=sv3).s; s_scr.rtc_on = False
s_prv = StepMay(m3, kbps=3000, cap=8000, net="w").s; s_prv.rtc_on = False; s_prv.is_preview = True
s_udp = StepMay(m3, kbps=3000, cap=8000, net="w").s; s_udp.rtc_on = True

ck("3a. _up_gap: 15s với Encoder TCP · 45s với ScrcpyVideo / xem trước / UDP",
   s_enc._up_gap() == 15.0 and s_scr._up_gap() == 45.0 and s_prv._up_gap() == 45.0 and s_udp._up_gap() == 45.0,
   (s_enc._up_gap(), s_scr._up_gap(), s_prv._up_gap(), s_udp._up_gap()))
m3.SEAM_ON = False
ck("3a+. SEAM_ON=False → _up_gap về 45s như cũ", s_enc._up_gap() == 45.0, s_enc._up_gap())
m3.SEAM_ON = True

# 3b: _lower hold_s lần đầu 15s (lặp lại nhân đôi 30s) vs ScrcpyVideo 40s; _raise_to ×1.6 + 100 và thôi giữ trần sau 45s
for sx in (s_enc, s_scr):
    sx.goodput_kbps = lambda: 1200.0
now = m3.time.t
s_enc._lower(now, None, False)
h1_enc = s_enc.hold_s; k1_enc = s_enc.kbps_cur
s_scr._lower(now, None, False)
h1_scr = s_scr.hold_s; k1_scr = s_scr.kbps_cur
m3.time.t = now + 10
s_enc.restart_req = None
s_enc._lower(m3.time.t, (600.0, 1000.0), True)
h2_enc = s_enc.hold_s
ck("3b. _lower: TCP Encoder hold_s lần đầu 15s, nghẽn lặp nhân đôi 30s · ScrcpyVideo giữ 40s",
   h1_enc == 15.0 and h2_enc == 30.0 and h1_scr == m3.RATE_HOLD_MIN, (h1_enc, h2_enc, h1_scr))

# 3c: sau 1 lần nghẽn tạm thời trên TCP Encoder → nâng lại trong ≤ 60 giây (và vượt trần cũ sau 45s yên)
m3 = load()
st = StepMay(m3, kbps=4000, cap=8000, net="w").s
st.rtc_on = False; st.goodput_kbps = lambda: 1500.0
t0 = m3.time.t
st._lower(t0, None, False)
k_low = st.kbps_cur; ceil_old = st.ceil_kbps
t_first_up = None; k_after60 = k_low
for sec in range(1, 61):
    m3.time.t = t0 + sec
    if st._may_raise(m3.time.t):
        st.kbps_cur = st._raise_to(m3.time.t); st.rate_t = m3.time.t
        if t_first_up is None: t_first_up = sec
k_after60 = st.kbps_cur
ck("3c. TCP Encoder sau 1 lần nghẽn tạm thời → nâng lại trong ≤ 60 giây (về gần / vượt mức trước nghẽn)",
   t_first_up is not None and t_first_up <= 20 and k_after60 >= ceil_old,
   (k_low, ceil_old, t_first_up, k_after60))


print("== 4. Phát hành · MUST · guard · dòng nhật ký · CRLF ==")
BS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
GU = rd(".github", "guard", "check.py")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("4a. cb-gen ≥ 2027010101 · VER 01/01r5 · MUST (sua-tat-ca + guard) có _rtc_step & _seam_start",
   gen(BS) >= 2027010101 and gen(SUA) >= 2027010101 and any(f'VER = "{v}"' in SUA for v in ("01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"))
   and all('"def _rtc_step(", "def _seam_start("' in x for x in (SUA, GU)),
   (gen(BS), gen(SUA)))
ck("4b. dòng khởi động bản 01/01r5 + thông số admin st['sm'] = self.n_seam",
   'bản 01/01r5:' in BS and 'if self.n_seam: st["sm"] = self.n_seam' in BS)
raw_bs = open(os.path.join(ROOT, "windows", "bluestream.py"), "rb").read()
raw_sua = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), "rb").read()
ck("4c. giữ nguyên CRLF (không lẫn LF)",
   raw_bs.count(b"\r\n") == raw_bs.count(b"\n") and raw_sua.count(b"\r\n") == raw_sua.count(b"\n"),
   ((raw_bs.count(b"\r\n"), raw_bs.count(b"\n")), (raw_sua.count(b"\r\n"), raw_sua.count(b"\n"))))


print("== 5. 01/01r7 · #162: tụt mạnh không kịp báo RTT (hole) · ngắt khung cũ (_mute) · chờ UDP trên web ==")
# 5a: cur 3000, sent ~2950, rx 660, loss 0.5, rtt chưa báo (không có trễ dồn) → đúng 1 lần hạ
#     01/01r8 · #162: đổi kỳ vọng từ 500..620 (01/01r7 dùng max(0.2×cur, 0.85×rx)=600) sang ~60 % rx (396 = int(660×0.6))
#     vì nghẽn nặng mà biết kbps app nhận (rx ≥ 250) → hạ còn 60 % sức đường đo được cho hàng chờ rút hẳn, nhớ cm=660 rồi yên 2s về 90 % cm.
p5a = StepMay(m, kbps=3000, cap=8000, net="c")
p5a.giay(1, 2950, loss=0.0, rtt=0, kb=2950)
p5a.giay(1, 2950, loss=0.5, rtt=0, kb=660)
ck("5a. 01/01r7→r8: cur 3000, sent 2950, rx 660, loss 50%, chưa báo RTT (hole) → đúng 1 lần hạ, mức mới ~60% rx (380..410), nhớ cm=660",
   p5a.ha == 1 and 380 <= p5a.s.kbps_cur <= 410 and p5a.s._gq.get("cm") == 660,
   (p5a.ha, p5a.s.kbps_cur, p5a.s._gq.get("cm")))

# 5b: rớt sóng 35 % (rx = 0,65 × sent) → không coi là hole (mức mới như luật cũ)
p5b = StepMay(m, kbps=3000, cap=8000, net="c")
p5b.giay(1, 2950, loss=0.0, rtt=0, kb=2950)
p5b.giay(2, 2950, loss=0.35, rtt=0, kb=int(2950 * 0.65))
ck("5b. 01/01r7: rớt sóng 35% (rx = 0,65×sent) → không coi là hole, mức mới như luật cũ (1500)",
   p5b.ha == 1 and p5b.s.kbps_cur == 1500, (p5b.ha, p5b.s.kbps_cur))

# 5c: hạ kiểu deep + đổi êm được → _mute đặt đúng; _on_au bỏ gen cũ trong hạn, gen mới qua, hết hạn gen cũ qua lại;
#     hạ không deep → không có _mute; _seam_can False → không có _mute
p5c = StepMay(m, kbps=3000, cap=8000, net="c")
p5c.s.gen = 7; p5c.s.wait_key = False; p5c.s._seam_can = lambda old=None: True
enq_5c = []
p5c.s.loop = types.SimpleNamespace(call_soon_threadsafe=lambda fn, arg: enq_5c.append(arg))
p5c.s._enqueue = lambda it: None
p5c.s._on_au = types.MethodType(m.Session._on_au, p5c.s)
p5c.giay(1, 2950, loss=0.0, rtt=0, kb=2950)
p5c.giay(1, 2950, loss=0.5, rtt=0, kb=660)
mu_5c = p5c.s.__dict__.get("_mute")
t_drop = m.time.t
# Trong hạn: gen cũ (7) bị bỏ
enq_5c.clear()
p5c.s._on_au(7, b"OLD_MUTED", False, False, 10)
old_muted_ok = len(enq_5c) == 0
# Gen mới (8): qua được (giống _seam_start tăng gen rồi gọi _on_au(g, ...)) và KHÔNG đổi wait_key
p5c.s.gen = 8; p5c.s.wait_key = False
p5c.s._on_au(8, b"NEW_KEY", True, True, 20)
p5c.s._on_au(8, b"NEW_P", False, False, 25)
new_pass_ok = (len(enq_5c) == 2 and enq_5c[0][0] == 8 and enq_5c[0][1] == b"NEW_KEY"
               and enq_5c[1][1] == b"NEW_P" and p5c.s.wait_key is False)
# Hết hạn + khung P của gen cũ (7): khung vẫn vào _enqueue, _mute = None, wait_key thành True
enq_5c.clear(); p5c.s.gen = 7; p5c.s.wait_key = False; m.time.t = t_drop + 2.1
p5c.s._on_au(7, b"OLD_AFTER_P", False, False, 30)
after_exp_p_ok = (len(enq_5c) == 1 and enq_5c[0][1] == b"OLD_AFTER_P"
                  and p5c.s._mute is None and p5c.s.wait_key is True)
# Hết hạn + khung khoá của gen cũ (7): vào _enqueue, _mute = None, wait_key giữ nguyên False
enq_5c.clear(); p5c.s.gen = 7; p5c.s.wait_key = False; p5c.s._mute = (7, t_drop + 2.0)
p5c.s._on_au(7, b"OLD_AFTER_KEY", True, True, 40)
after_exp_k_ok = (len(enq_5c) == 1 and enq_5c[0][1] == b"OLD_AFTER_KEY"
                  and p5c.s._mute is None and p5c.s.wait_key is False)

# Hạ không deep (rớt sóng 35%, _seam_can True) → không có _mute
p5c_nd = StepMay(m, kbps=3000, cap=8000, net="c")
p5c_nd.s.gen = 3; p5c_nd.s._seam_can = lambda old=None: True
p5c_nd.giay(1, 2950, loss=0.0, rtt=0, kb=2950)
p5c_nd.giay(2, 2950, loss=0.35, rtt=0, kb=int(2950 * 0.65))
no_mute_nd = p5c_nd.ha == 1 and p5c_nd.s.__dict__.get("_mute") is None

# Hạ deep nhưng _seam_can trả False → không có _mute
p5c_ns = StepMay(m, kbps=3000, cap=8000, net="c")
p5c_ns.s.gen = 4; p5c_ns.s._seam_can = lambda old=None: False
p5c_ns.giay(1, 2950, loss=0.0, rtt=0, kb=2950)
p5c_ns.giay(1, 2950, loss=0.5, rtt=0, kb=660)
no_mute_ns = p5c_ns.ha == 1 and p5c_ns.s.__dict__.get("_mute") is None

ck("5c. 01/01r7: deep + _seam_can → đặt _mute (gen, ≤ 2s), bỏ khung gen cũ trong hạn, gen mới qua không đổi wait_key; không deep / _seam_can=False → không đặt",
   mu_5c is not None and mu_5c[0] == 7 and 0 < mu_5c[1] - t_drop <= 2.0
   and old_muted_ok and new_pass_ok and no_mute_nd and no_mute_ns,
   (mu_5c, old_muted_ok, new_pass_ok, no_mute_nd, no_mute_ns))
ck("5c+. 01/01r7: hết hạn _mute + khung P gen cũ → vào _enqueue, _mute = None, wait_key thành True",
   after_exp_p_ok, (enq_5c, p5c.s._mute, p5c.s.wait_key))
ck("5c++. 01/01r7: hết hạn _mute + khung khoá gen cũ → vào _enqueue, _mute = None, wait_key giữ nguyên False",
   after_exp_k_ok, (enq_5c, p5c.s._mute, p5c.s.wait_key))

# 5d: kiểm tĩnh play.html (ngưỡng 6000 & 2500 trong rtcTick, RT.inT đặt trong rtcStats và khởi tạo về 0)
PLAY = rd("blueroblox-site", "play.html")
m_tick = re.search(r"function rtcTick\(\)\s*\{.*?\n\}", PLAY, re.S)
m_stats = re.search(r"async function rtcStats\(\)\s*\{.*?\n\}", PLAY, re.S)
tick_src = m_tick.group(0) if m_tick else ""
stats_src = m_stats.group(0) if m_stats else ""
raw_play = open(os.path.join(ROOT, "blueroblox-site", "play.html"), "rb").read()
ck("5d. 01/01r7: play.html có ngưỡng 6000 và 2500 trong rtcTick · RT.inT trong rtcTick/rtcStats/khởi tạo · giữ CRLF",
   "6000" in tick_src and "2500" in tick_src and "RT.inT" in tick_src and "RT.lossT" in tick_src
   and "RT.inT = now" in stats_src and "> 4000" in stats_src and "RT.inT = 0" in PLAY
   and raw_play.count(b"\r\n") == raw_play.count(b"\n"),
   (bool(m_tick), bool(m_stats), "6000" in tick_src, "RT.inT" in tick_src, "RT.inT = now" in stats_src))


print("== 6. Nhớ sức đường (01/01r8 · #162) ==")


def sim_duong(m_mod, bwf, secs, start=3000, cap=3000, lossf=None, rb0=None, with_kb=True, seed=5, buf_s=0.7, act=0.95, lag_rtt=3):
    """Mô hình đường truyền gọn (theo sim16.chay): hàng chờ buf=0,7s, app nhận=min(sức đường, gửi+hàng chờ),
       ping lên theo hàng chờ, báo trễ RTT tối đa 3 giây; tất định theo seed."""
    rng = random.Random(seed)
    d = StepMay(m_mod, kbps=start, cap=cap, net="c")
    q = 0.0; prx = None; prtt = rb0(0) if rb0 else 40; pm = 0.0; be = 20000.0; nghen = 0; rcu = prtt + 5
    ks = []; rtts = []; drops = []; ups = []; cms = []; hrs = []
    for s in range(secs):
        b = bwf(s); k0 = d.s.kbps_cur; send_k = k0 * act; buf = b * buf_s
        q = max(0.0, q + send_k - b); mat = 0.0
        if q > buf:
            mat = min(1.0, (q - buf) / max(1.0, send_k)); q = buf
        x = lossf(s) if lossf else 0.0
        mat = mat + x
        rtt = (rb0(s) if rb0 else 40) + int(q / b * 1000) + rng.randint(0, 12)
        be = max(100.0, be * 0.35) if rtt > 200 else min(20000.0, max(be * 1.08, min(send_k, b) * 1.3))
        rx = min(b, send_k + q) * (1 - x)
        kb = int((rx + (prx if prx is not None else rx)) / 2) if with_kb else None
        prx = rx
        nghen = nghen + 1 if rtt > 200 else 0
        rb = rcu if 0 < nghen <= lag_rtt else int((rtt + prtt) / 2); rcu = rb
        d.giay(1, send_k, loss=round(min(1.0, (mat + pm) / 2) * 256) / 256, rtt=rb, bwe=int(be), kb=kb)
        prtt = rtt; pm = mat
        ks.append(d.s.kbps_cur); rtts.append(rtt); cms.append(d.s._gq.get("cm", 0))
        h_q = d.s._fq_get()["h"]
        hrs.append(len([x_h[1] for x_h in h_q if x_h[0] > d.s.rate_t + 2]))
        if d.s.kbps_cur < k0: drops.append((s, k0, d.s.kbps_cur))
        elif d.s.kbps_cur > k0: ups.append((s, k0, d.s.kbps_cur))
    return d, ks, rtts, drops, ups, cms, hrs


# 6a: 3000 kbps, đường còn 700 trong 30 giây (s=20..49) rồi rộng lại
d6a, ks6a, _, dr6a, up6a, _, _ = sim_duong(m, lambda s: 700 if 20 <= s < 50 else 20000, 110, start=3000, cap=3000)
s0_6a, _, k0_6a = dr6a[0] if dr6a else (-1, 0, 9999)
no_drop_6s = bool(dr6a) and not any(s0_6a < ds <= s0_6a + 6 for ds, _, _ in dr6a)
max_sq_6a = max(ks6a[s0_6a:50]) if s0_6a >= 0 else 9999
t_1700_6a = next((s - 50 for s in range(50, len(ks6a)) if ks6a[s] >= 1700), None)
ck("6a. 3000 kbps, đường còn 700 trong 30s rồi rộng lại → hạ đầu ≤ 0,65×700 · không hạ chồng 6s · trong lúc bóp ≤ 1,7×700 · ≤ 3 lần hạ · ≤ 24s đạt ≥ 1700 · cuối về 3000",
   bool(dr6a) and k0_6a <= int(0.65 * 700) and no_drop_6s and max_sq_6a <= int(1.7 * 700)
   and d6a.ha <= 3 and t_1700_6a is not None and t_1700_6a <= 24 and ks6a[-1] == 3000,
   (dr6a, max_sq_6a, d6a.ha, t_1700_6a, ks6a[-1]))

# 6b: đường còn 700 mãi (180 giây sau 20s mở đầu): ≤ 7 lần hạ, tổng thời gian ping > 140 ms ≤ 30 giây
d6b, ks6b, rtts6b, dr6b, _, _, _ = sim_duong(m, lambda s: 700 if s >= 20 else 20000, 200, start=3000, cap=3000)
ping_bad_6b = sum(1 for r in rtts6b[20:] if r > 140)
ck("6b. đường còn 700 mãi (180s) → ≤ 7 lần hạ, tổng thời gian ping > 140 ms ≤ 30 giây",
   d6b.ha <= 7 and ping_bad_6b <= 30, (d6b.ha, ping_bad_6b, dr6b))

# 6c: app KHÔNG báo kb (app cũ): cm luôn 0, vẫn hạ / nâng như trước (có hạ, sau khi hết bóp về lại ≥ 2500)
d6c, ks6c, _, dr6c, _, cms6c, _ = sim_duong(m, lambda s: 700 if 20 <= s < 50 else 20000, 120, start=3000, cap=3000, with_kb=False)
ck("6c. app KHÔNG báo kb (app cũ) → cm luôn 0, có hạ, sau khi hết bóp về lại được ≥ 2500",
   max(cms6c) == 0 and d6c.ha >= 1 and ks6c[-1] >= 2500, (max(cms6c), d6c.ha, dr6c, ks6c[-1]))

# 6d: ping tụt hẳn khi đường rộng lại (75 → 40 ms) ở thời điểm đã đủ ≥ 7 mẫu ping → nâng trong ≤ 6 giây sau khi rộng
#     (so với đối chứng ping giữ nguyên 75 ms phải chờ nhịp dò dài > 6 giây)
t_open_6d = 62
d6d, ks6d, _, _, up6d, _, hrs6d = sim_duong(
    m, lambda s: 700 if s < t_open_6d else 20000, 95, start=3000, cap=3000,
    rb0=lambda s: 75 if s < t_open_6d else 40,
)
_, _, _, _, up6d_flat, _, _ = sim_duong(
    m, lambda s: 700 if s < t_open_6d else 20000, 95, start=3000, cap=3000,
    rb0=lambda s: 75,
)
dt_up_6d = next((u[0] - t_open_6d for u in up6d if u[0] >= t_open_6d), None)
dt_up_flat = next((u[0] - t_open_6d for u in up6d_flat if u[0] >= t_open_6d), None)
ck("6d. ping tụt hẳn khi đường rộng lại (75 → 40 ms, đủ ≥ 7 mẫu ping) → nâng trong ≤ 6 giây sau khi rộng (đối chứng giữ 75 ms > 6s)",
   hrs6d[t_open_6d - 1] >= 7 and dt_up_6d is not None and dt_up_6d <= 6 and (dt_up_flat is None or dt_up_flat > 6),
   (hrs6d[t_open_6d - 1], dt_up_6d, dt_up_flat, [u for u in up6d if u[0] >= t_open_6d]))

# 6e: 2 giây liền app nhận < 60 % số gửi mà chưa có mất gói / chưa có RTT xấu → đã hạ (không chờ RTT)
e6 = StepMay(m, kbps=3000, cap=3000, net="c")
e6.giay(3, 2800, loss=0.0, rtt=40, kb=2800)
e6.giay(1, 2800, loss=0.0, rtt=40, kb=1000)
ha_1s_6e = e6.ha
e6.giay(1, 2800, loss=0.0, rtt=40, kb=1000)
ck("6e. 2 giây liền app nhận < 60 % số gửi (loss=0, RTT=40) → đã hạ ở giây thứ 2 không chờ RTT",
   ha_1s_6e == 0 and e6.ha == 1 and e6.s.kbps_cur <= int(1000 * 0.65) and e6.s._gq.get("cm") == 1000,
   (ha_1s_6e, e6.ha, e6.s.kbps_cur, e6.s._gq.get("cm")))

# 6f: rớt gói 20 % do sóng (không trễ dồn) → không bị hạ sâu kiểu sức đường (cm vẫn 0)
d6f, ks6f, _, dr6f, up6f, cms6f, _ = sim_duong(
    m, lambda s: 20000, 60, start=3000, cap=3000, lossf=lambda s: 0.20 if s >= 10 else 0.0
)
ck("6f. rớt gói 20 % do sóng (không trễ dồn) → không hạ sâu kiểu sức đường (cm luôn 0, trả lại 3000)",
   max(cms6f) == 0 and ks6f[-1] == 3000, (max(cms6f), d6f.ha, dr6f, up6f, ks6f[-1]))

print(f"\nTổng kết 01/01r5: {OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

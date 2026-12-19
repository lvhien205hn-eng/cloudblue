# -*- coding: utf-8 -*-
"""19/12d · đường 4G/5G về bản ổn 14/12b (chủ shop 19/12 21:57).
   Khách 4G/5G (net "c") + iPhone (không báo loại mạng) → đúng thông số 14/12b; Wi-Fi / máy tính giữ nguyên 14/12c.
   Đang đi trạm nhà mà có VPS bật → máy chủ vẫn lấy TURN của VPS cho riêng 4G/5G; VPS tắt → mất đường đó (chính là lỗi 14/12 → 19/12)."""
import asyncio, collections, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, time, types
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
OK = FAIL = 0
def ck(n, c, x=""):
    global OK, FAIL
    if c: OK += 1; print("  ✓", n)
    else: FAIL += 1; print("  ✗", n, "→", str(x)[:400])
def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()
tmp = tempfile.mkdtemp(prefix="t1912d-"); os.environ["CB_HOME"] = tmp
def load(name, *rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *rel)); m = importlib.util.module_from_spec(sp)
    o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    return m
NS = types.SimpleNamespace
WHO = {"4G": ("c", ""), "wifi": ("w", "android 14"), "iphone": ("", "ios 18.7"), "ipados": ("", "ipados 18"), "android?": ("", "android 10"), "pc": ("", "win"), "mac": ("", "mac"), "iphone-wifi-bao": ("w", "ios 26.5")}
MOB = {"4G", "iphone", "ipados", "android?"}

for rel in (("windows", "bluestream.py"), ("realphone", "real_stream.py")):
    bs = load("bs_" + rel[1][:-3], *rel); bs.log = lambda *a: None; bs.vt_note = lambda *a: None
    print("—", "/".join(rel))
    ck("rtc_mob: 4G/5G + iPhone / iPad / Android không báo mạng = sóng di động · Wi-Fi + máy tính = không",
       {k for k, (n, o) in WHO.items() if bs.rtc_mob(NS(net=n, cos=o))} == MOB)
    ck("phiên lạ thiếu trường net / cos → không văng, coi như Wi-Fi", bs.rtc_mob(NS()) is False and bs.rtc_mob(NS(net=None, cos=None)) is False)
    ck("đủ số 14/12b: đệm 10–50 · vào UDP 3500 (4G) / 4800 (iPhone) · trần Tự động 6000 — Wi-Fi 0–20 · 8000 · 12000",
       (bs.RTC_PD, bs.RTC_ON_BOOST_CELL, bs.RTC_ON_BOOST_MOB, bs.RTC_AUTO_MOB_KBPS, bs.RTC_PD_WIFI, bs.RTC_ON_BOOST_WIFI, bs.RTC_AUTO_KBPS)
       == ([10, 50], 3500, 4800, 6000, [0, 20], 8000, 12000))

    async def offers():                                            # offer thật: "pd" gửi cho cbrtc theo từng loại khách
        out = {}
        for k, (n, o) in WHO.items():
            h = NS(ready=True, why="", nsid=0, pend={}, sess={}, caps=("vpsrelay",), opened=0, sent=None, _push_conf=lambda: None, close=lambda s: None)
            def send(t, sid, b, h=h):
                h.sent = json.loads(b); h.pend[sid].set_result({"sdp": "v=0", "pd": h.sent.get("pd"), "vps": h.sent.get("vps")}); return True
            h._send = send; h.T_OFFER = 1
            r = await bs.RtcHub.offer(h, NS(net=n, cos=o), "v=0", 1500, vps=(k == "4G")); out[k] = (r["pd"], h.sent.get("vps"))
        return out
    of = asyncio.run(offers())
    ck("offer: 4G/5G + iPhone đệm 10–50 ms · Wi-Fi + máy tính 0–20 ms", all(v[0] == ([10, 50] if k in MOB else [0, 20]) for k, v in of.items()), of)
    ck("offer: khách 4G/5G xin đường TURN VPS (vps=true)", of["4G"][1] is True and of["wifi"][1] is None, of)

    def ses(k, **kw):
        n, o = WHO[k]; now = time.time()
        d = dict(net=n, cos=o, name="t", kbps_cur=1500, kbps_cap=20000, kbps_req=0, is_preview=False, last_cong=0, restart_req=None, rate_t=now - 60, rtc_on=True,
                 rtc_sid=1, rtc_n=0, rtc_on_t=0, inflight=collections.deque(), ack_pts=None, closed=False, calm_since=now, last_key_sent=now, rtc_bad=0,
                 congest=collections.deque(maxlen=20), ceil_kbps=0, ceil_s=0, ceil_until=0, _dims_due=0.0)
        d.update(kw); s = NS(**d); s._rate_save = lambda *a: None; s._rtc_hold = lambda *a: False
        s._fq_get = types.MethodType(bs.Session._fq_get, s); return s
    up = {}
    for k in WHO:
        s = ses(k, rtc_on=False); bs.Session._rtc_msg(s, b'{"t":"on","ms":900}'); up[k] = s.kbps_cur
    ck("vừa vào UDP: 4G 3500 · iPhone / Android lạ 4800 · Wi-Fi + máy tính 8000",
       all(v == (3500 if k == "4G" else 4800 if k in MOB else 8000) for k, v in up.items()), up)

    def climb(k, secs, start=3500, ceil=None):                     # đường sạch tuyệt đối: đếm lần tăng + mức sau `secs` giây
        s = ses(k, kbps_cur=start, rate_t=1000.0); f = s._fq_get(); n = 0
        if ceil: f["ceil"] = ceil; f["ceil_t"] = 1000.0; f["drop_t"] = 1000.0
        for i in range(1, secs + 1):
            b = s.kbps_cur; s.restart_req = None
            bs.Session._rtc_fast(s, 1000.0 + i, {"rtt": 40}, s.kbps_cur, 0.0, 0, False); n += s.kbps_cur != b
        return s.kbps_cur, n
    c4, ip, wf = climb("4G", 15), climb("iphone", 15), climb("wifi", 15)
    ck("15 giây đường sạch: 4G leo êm nhất < iPhone < Wi-Fi", c4[0] < ip[0] < wf[0] and c4[0] <= 3500 * 1.15 ** 3 + 300, (c4, ip, wf))
    a, b = climb("4G", 40, 3000, 4000), climb("wifi", 40, 3000, 4000)
    ck("40 giây sau khi nghẽn ở 4000: 4G KHÔNG vượt lại mức vừa nghẽn (Wi-Fi được vượt)", a[0] <= 4000 and b[0] > 4000, (a, b))
    s = ses("4G", kbps_cur=4000, rate_t=1000.0); f = s._fq_get()
    for i in range(1, 6): bs.Session._rtc_fast(s, 1000.0 + i, {"rtt": 40}, s.kbps_cur, 0.0, 0, False)
    s.restart_req = None; k0 = s.kbps_cur
    bs.Session._rtc_fast(s, 1010.0, {"rtt": 400}, s.kbps_cur, 0.2, 0, False)
    ck("4G nghẽn thật (trễ dồn + mất 20%) → vẫn hạ ngay", s.kbps_cur < k0, (k0, s.kbps_cur))

    def dims(k, q="auto"):
        n, o = WHO[k]
        o_ = NS(cur_q="bal", q=q, a9=False, phone={"real": False, "fps": 60}, real_hz=0, maxh_req=0, fps_req=0, kbps_req=0, rtc_on=True, kbps_cap=0, kbps_cur=None,
                fps_over=1.0, net=n, cos=o, src=NS(cw=1080, ch=1920))
        r = bs.Session._dims(o_); return o_.kbps_cap, r
    d4, di, dw = dims("4G"), dims("iphone"), dims("wifi")
    ck("trần Tự động: 4G + iPhone 6000 · Wi-Fi 12000 — hình vẫn Full HD cho cả ba", d4[0] == di[0] == 6000 and dw[0] == 12000 and all(x[1][:2] == (1080, 1920) for x in (d4, di, dw)), (d4, di, dw))

print("— vnrelay: đang đi trạm nhà h1, 4G/5G lấy TURN của VPS")
VN = rd("windows", "vnrelay.py")
ck("nhánh TURN VPS riêng 4G/5G chỉ xét dòng ĐANG BẬT (cands lấy từ enabled) + bỏ VPS sắp hết băng thông",
   'on = [r for r in rows if r.get("enabled") and r.get("token")]' in VN and 'for vr in cands:' in VN and 'if bw_block(vr, bw_of(vr)): continue' in VN and 'want_c["RELAY_TURN_VPS"] = f"turn:{vh}:3478?transport=udp"' in VN)

print("— play.html")
W = rd("blueroblox-site", "play.html"); node = shutil.which("node")
ck("web-3.75+ · rtcMob · trần đệm 60/100 cho sóng di động, 35/70 cho Wi-Fi", re.search(r'const VER = "web-3\.(7[5-9]|[89]\d)', W) and "const RTC_JB_CAP_MOB = 60, RTC_JB_CAP_MOB_HI = 100;" in W and "const RTC_JB_CAP = 35, RTC_JB_CAP_HI = 70;" in W)
if node:
    parts = [re.search(r, W, re.S | re.M).group(0) for r in (r"^const RTC_JB_CAP_MOB = .*?;", r"^function rtcMob\(\).*?\}$", r"^const RTC_JB_CAP = .*?;", r"function rtcSetJB\(ms\)\s*\{.*?\n\}", r"function rtcAdjJB\(.*?\n\}")]
    js = """
let NET = {}, IS_IOS = false; const netHint = () => NET; let navigator = { userAgent: "" };
let RT; const fresh = () => { RT = { rx: {}, jb: 0, jbGood: 0 }; };
""" + "\n".join(parts) + """
const run = (net, ios, ua) => { NET = net ? { net } : {}; IS_IOS = ios; navigator = { userAgent: ua }; fresh();
  rtcAdjJB(30, 1, 0.02, 0, 60); const a = RT.jb;                      // sóng rung + mất gói
  rtcAdjJB(30, 1, 0.02, 0, 60); rtcAdjJB(30, 1, 0.02, 0, 60); rtcAdjJB(30, 1, 0.02, 0, 60); const b = RT.jb;
  let n = 0; while (RT.jb > 0 && n < 200) { rtcAdjJB(3, 0, 0, 0, 30); n++; } return [a, b, n]; };
console.log(JSON.stringify({ cell: run("c", false, "Android"), ip: run("", true, "iPhone"), and: run("", false, "Linux; Android 10"), wifi: run("w", false, "Android"), pc: run("", false, "Windows NT") }));
"""
    fn = os.path.join(tmp, "a.js"); open(fn, "w", encoding="utf-8").write(js)
    r = subprocess.run([node, fn], capture_output=True, text=True, encoding="utf-8"); j = json.loads(r.stdout) if r.returncode == 0 else {}
    ck("sóng rung: 4G / iPhone / Android lạ đệm 60 → 100 ms · Wi-Fi + máy tính 35 → 70 ms",
       j and all(j[k][:2] == [60, 100] for k in ("cell", "ip", "and")) and all(j[k][:2] == [35, 70] for k in ("wifi", "pc")), (j, r.stderr[-300:]))
    ck("mạng yên lại → cả hai đều tự về 0 ms (không giữ trễ)", j and all(0 < v[2] <= 30 for v in j.values()), j)
    bad = []
    for i, b in enumerate(re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", W, re.S)):
        f = os.path.join(tmp, f"b{i}.js"); open(f, "w", encoding="utf-8").write(b)
        if subprocess.run([node, "--check", f], capture_output=True).returncode: bad.append(i)
    ck("cú pháp JS play.html", not bad, bad)
g = lambda p: int(re.search(r"cb-gen: (\d+)", rd(*p)).group(1))
ck("số đời ≥ 2026121953 + VER 19/12d · 19/12r8", all(g(p) >= 2026121953 for p in (("windows", "bluestream.py"), ("realphone", "real_stream.py"), ("windows", "sua-tat-ca.py"), ("realphone", "sua-may-that.py")))
   and re.search(r'^VER = "(19/12[d-z]|[2-3]\d/12\w+|\d\d/0\d\w+)"', rd("windows", "sua-tat-ca.py"), re.M) and re.search(r'^VER = "(19/12r([89]|\d\d)|[2-3]\d/12r\d+|\d\d/0\d\w+)"', rd("realphone", "sua-may-that.py"), re.M))
shutil.rmtree(tmp, ignore_errors=True)
print(f"{OK}/{OK + FAIL} đạt"); sys.exit(1 if FAIL else 0)

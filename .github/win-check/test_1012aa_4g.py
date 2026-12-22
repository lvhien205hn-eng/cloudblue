# -*- coding: utf-8 -*-
"""10/12aa — 4G/5G mượt + hết lag (phần Python + web):
   1. bluestream: khung khoá thưa (RTC_KEY_S=15 / RTC_KEY_S_PC=4 / TCP_KEY_S=3 · key_base_s · trần _iframe 30)
   2. bluestream: báo nghẽn sớm R_CONG → _rtc_cong (0,8 / 0,7 · kẹp dly · sàn 0,5 · chặn 1 giây · điều kiện bỏ qua)
   3. bluestream: RtcHub (HELLO caps → T_CONF 1 lần · đổi RELAY_TURN gửi lại · cbrtc cũ không gửi · R_CONG → _rtc_cong) + rtc_sdp_add_vps (ưu tiên 1000 khi có typ relay)
   4. bluestream + cloudphoned: số đo kiểm chứng vt / vt2h (route_state · _rtc_stats · _rtc_stop · routes_info)
   5. vnrelay + vpsrelay: turn_key khớp · stun_probe UDP cục bộ · turn_sh · turn_only (IP khác Stop · thành công CB_DONE · che bí mật)
   6. cpapi + index.html: relay_add_params chế độ turn · nút vra-turn + vraTurn + b.turn · cb-gen 2026121020
   Chạy: python .github/win-check/test_1012aa_4g.py"""
import ast, asyncio, collections, contextlib, importlib.util, io, json, os, re, socket, struct, sys, tempfile, threading, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def quiet(fn, *a, **k):
    buf = io.StringIO(); r = e = None
    with contextlib.redirect_stdout(buf):
        try: r = fn(*a, **k)
        except Exception as x: e = x
    return r, e, buf.getvalue()


BSS = rd("windows", "bluestream.py")
BSM = ast.parse(BSS)
CPD = rd("cloudphoned.py")
CPM = ast.parse(CPD)
CPA = rd("cpapi.py")
CPAM = ast.parse(CPA)
IDX = rd("blueroblox-site", "index.html")


def fn_src(tree, src, name):
    f = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(src, f)


def cls_src(tree, src, name):
    c = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == name)
    return ast.get_source_segment(src, c)


def method_src(tree, src, cls, name):
    c = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    f = next(n for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    return ast.get_source_segment(src, f)


def const_src(tree, src, name):
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
            return ast.get_source_segment(src, n)
    raise KeyError(name)


def pick(tree, names, g, fname="x.py"):
    keep = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=keep, type_ignores=[]), fname, "exec"), g)
    return g


# ========================================================================= 1
print("1. bluestream — khung khoá thưa + key_base_s + trần _iframe")
hub = types.SimpleNamespace(ready=True)
gk = {"SCR_KEY_S": 1.0, "SCR_IFRAME": 1.0, "SCR_IFRAME_A9": 5.0, "LOW_KEY_KBPS": 450, "_CMD_SAID": {}, "RTC_HUB": hub,
      "cmd_jar_ok": lambda s: False,     # 22/12d: máy chưa có bản cbsec lệnh K (thử ở test_2212e)
      "C": {}, "_float_conf": lambda k, d: float(gk["C"].get(k, d))}
for nm in ("RTC_KEY_S", "RTC_KEY_S_PC", "TCP_KEY_S"):
    exec(compile(const_src(BSM, BSS, nm), nm, "exec"), gk)
ck("mặc định: RTC_KEY_S=15 · RTC_KEY_S_PC=4 · TCP_KEY_S=3",
   gk["RTC_KEY_S"] == 15.0 and gk["RTC_KEY_S_PC"] == 4.0 and gk["TCP_KEY_S"] == 3.0,
   (gk["RTC_KEY_S"], gk["RTC_KEY_S_PC"], gk["TCP_KEY_S"]))

gk_cap = {"C": {"STREAM_RTC_KEY_S": "99", "STREAM_RTC_KEY_S_PC": "99", "STREAM_TCP_KEY_S": "99"},
          "_float_conf": lambda k, d: float(gk_cap["C"].get(k, d))}
for nm in ("RTC_KEY_S", "RTC_KEY_S_PC", "TCP_KEY_S"):
    exec(compile(const_src(BSM, BSS, nm), nm, "exec"), gk_cap)
ck("trần: RTC_KEY_S ≤ 30 · RTC_KEY_S_PC ≤ 30 · TCP_KEY_S ≤ 10",
   gk_cap["RTC_KEY_S"] == 30.0 and gk_cap["RTC_KEY_S_PC"] == 30.0 and gk_cap["TCP_KEY_S"] == 10.0,
   (gk_cap["RTC_KEY_S"], gk_cap["RTC_KEY_S_PC"], gk_cap["TCP_KEY_S"]))

exec(compile(fn_src(BSM, BSS, "key_base_s"), "key_base_s", "exec"), gk)
exec(compile(fn_src(BSM, BSS, "key_every"), "key_every", "exec"), gk)
exec(compile("class S:\n" + "\n".join("    " + x for x in method_src(BSM, BSS, "Session", "_iframe").split("\n")), "S", "exec"), gk)


def mk_s(**kw):
    o = gk["S"]()
    o.is_preview = False; o.a9 = False; o.kf_legacy = False; o.want_rtc = True
    o.serial = "127.0.0.1:16384"; o.hello = {"client": "web"}
    o.__dict__.update(kw)
    return o


ck("key_base_s: ô xem trước → SCR_KEY_S (1)", gk["key_base_s"](mk_s(is_preview=True)) == 1.0)
ck("key_base_s: máy chưa báo lệnh K → SCR_KEY_S (1)", gk["key_base_s"](mk_s()) == 1.0)
gk["_CMD_SAID"]["127.0.0.1:16384"] = 1.0
ck("key_base_s: web UDP → 15 · PC UDP → 4 · TCP (want_rtc=False) → 3 · cbrtc chưa sẵn → 3",
   gk["key_base_s"](mk_s(hello={"client": "web"})) == 15.0
   and gk["key_base_s"](mk_s(hello={"client": "pc"})) == 4.0
   and gk["key_base_s"](mk_s(want_rtc=False)) == 3.0)
hub.ready = False
ck("key_base_s: RTC_HUB chưa sẵn → TCP_KEY_S (3)", gk["key_base_s"](mk_s()) == 3.0)
hub.ready = True
ck("_iframe: web UDP (ks=15) cho trần 30 (decl>0: 15 · bitrate thấp ×2 = 30 · decl=0 ở 30fps = 7,5)",
   mk_s()._iframe(60, 3000, 30) == 15.0 and mk_s()._iframe(60, 300, 30) == 30.0 and mk_s()._iframe(30, 3000, 0) == 7.5,
   (mk_s()._iframe(60, 3000, 30), mk_s()._iframe(60, 300, 30), mk_s()._iframe(30, 3000, 0)))
ck("_iframe: PC (ks=4) và TCP (ks=3) vẫn kẹp trần 5 khi bitrate thấp (×2)",
   mk_s(hello={"client": "pc"})._iframe(60, 300, 30) == 5.0 and mk_s(want_rtc=False)._iframe(60, 300, 30) == 5.0)


# ========================================================================= 2
print("2. bluestream — _rtc_cong (báo nghẽn sớm R_CONG)")
T = [1000.0]
LOGS = []
VTS = []


class SV:
    def __init__(self, ok=True): self.cmd_ok = ok


gc = {
    "collections": collections, "time": types.SimpleNamespace(time=lambda: T[0]),
    "rtc_mob": lambda s: getattr(s, "net", "") == "c", "log": LOGS.append, "ScrcpyVideo": SV, "vt_note": lambda k, now=None: VTS.append(k),
    "RTC_BLOAT_MS": 100, "RTC_RTT_WIN": 30.0, "RTC_LOSS_BAD": 0.08, "RATE_DOWN_GAP": 8.0,
    "MIN_KBPS": 180, "CEIL_S": 600.0, "RATE_HOLD_MIN": 40.0, "RTC_START_KBPS": 3000,
    "RTC_SGAP_HOLD": 4.5, "C": {}, "_int_conf": lambda k, d: d,
}
gc.update(RTC_EV=False, rtc_mob=lambda s: getattr(s, "net", "") == "c", rtc_capk=lambda f, now, cur, *a: int(cur))   # 20/12b: bài này thử luật cũ (bộ lọc bóp oan tắt) — luật mới ở test_2012b_4g_mau_do.py
for nm in ("RTC_FAST", "RTC_CONG", "RTC_CONG_GAP", "RTC_Q_SEV", "RTC_Q_MOD"):
    exec(compile(const_src(BSM, BSS, nm), nm, "exec"), gc)
ck("mặc định: RTC_CONG bật · RTC_CONG_GAP = 1,0", gc["RTC_CONG"] is True and gc["RTC_CONG_GAP"] == 1.0)
src_s = "class S:\n" + "\n".join("    " + method_src(BSM, BSS, "Session", n) for n in ("_fq_get", "_ov_note", "_rtc_fast_ok", "_rtc_cong", "_rtc_fast", "_rtc_stats", "_rtt_bloat"))
exec(compile(src_s, "s_cong.py", "exec"), gc)


def mk_cong_sess(cur=3000, cap=6000, enc=True, loss_ok=True):
    o = gc["S"]()
    o.__dict__.update(dict(
        rtc_st={"loss": 0.0} if loss_ok else {}, rtc_sth=collections.deque(maxlen=10),
        rtc_on=True, closed=False, is_preview=False, kbps_cur=cur, kbps_cap=cap,
        rtc_cst={}, rtc_bad=0, congest=collections.deque(maxlen=50), calm_since=0.0,
        rate_t=990.0, restart_req=None, ceil_kbps=0, ceil_s=0, ceil_until=0,
        hold_s=0, hold_until=0, last_cong=0, name="Máy 1", rtc_boost=True, q="auto",
        rtc_on_t=900.0, saves=[], net="", enc=SV(True) if enc else None, t_sgap=0.0,
        rtc_path="", _vt_noted=False,
    ))
    o._rate_save = lambda n: o.saves.append(n)
    return o


o = mk_cong_sess(3000); VTS.clear(); LOGS.clear()
o._rtc_cong({"why": "gcc", "tgt": 2400, "dly": 0, "sent": 2900, "ms": 80})
ck("_rtc_cong why='gcc' → hạ 0,8 (3000 → 2400), ghi vt_note('cong') + nhật ký",
   o.kbps_cur == 2400 and o.restart_req == "quality" and o.ceil_kbps == 3000 and VTS == ["cong"] and LOGS and "GCC báo nghẽn" in LOGS[-1],
   (o.kbps_cur, VTS, LOGS))

o.restart_req = None; T[0] = 1000.5
o._rtc_cong({"why": "q", "dly": 0, "sent": 2400})
ck("_rtc_cong chặn trong 1 giây (RTC_CONG_GAP)", o.kbps_cur == 2400, o.kbps_cur)

T[0] = 1002.0
o._rtc_cong({"why": "q", "dly": 0, "sent": 2400})
ck("_rtc_cong why='q' (sau 1 giây) → hạ 0,7 (2400 → 1680)", o.kbps_cur == 1680 and o.restart_req == "quality", o.kbps_cur)

o2 = mk_cong_sess(3000); T[0] = 1010.0
o2._rtc_cong({"why": "gcc", "dly": 2000, "sent": 2900})
ck("_rtc_cong kẹp theo dly × 0,9 (2000 × 0,9 = 1800 < 2400)", o2.kbps_cur == 1800, o2.kbps_cur)

o3 = mk_cong_sess(3000); T[0] = 1020.0
o3._rtc_cong({"why": "gcc", "dly": 1000, "sent": 2900})
ck("_rtc_cong giữ sàn 0,5 × cur (1000 × 0,9 = 900 → kẹp sàn 1500)", o3.kbps_cur == 1500, o3.kbps_cur)

o4 = mk_cong_sess(3000); o4.restart_req = "quality"; T[0] = 1030.0
o4._rtc_cong({"why": "gcc", "dly": 0, "sent": 2900})
ck("_rtc_cong bỏ qua khi đã có restart_req", o4.kbps_cur == 3000)

o5 = mk_cong_sess(3000); gc["RTC_CONG"] = False; T[0] = 1040.0
o5._rtc_cong({"why": "gcc", "dly": 0, "sent": 2900})
gc["RTC_CONG"] = True
ck("_rtc_cong bỏ qua khi STREAM_RTC_CONG=0", o5.kbps_cur == 3000)

o6 = mk_cong_sess(3000, enc=False); T[0] = 1050.0
o6._rtc_cong({"why": "gcc", "dly": 0, "sent": 2900})
o7 = mk_cong_sess(3000, loss_ok=False); T[0] = 1050.0
o7._rtc_cong({"why": "gcc", "dly": 0, "sent": 2900})
ck("_rtc_cong bỏ qua khi chưa _rtc_fast_ok (không lệnh B / cbrtc cũ)", o6.kbps_cur == 3000 and o7.kbps_cur == 3000)


# ========================================================================= 3
print("3. bluestream — RtcHub (T_CONF / caps / R_CONG) + rtc_sdp_add_vps")
HUB_LOGS = []
gh = {
    "asyncio": asyncio, "json": json, "os": os, "re": re, "secrets": __import__("secrets"),
    "socket": socket, "struct": struct, "subprocess": __import__("subprocess"), "time": __import__("time"),
    "log": lambda *a: HUB_LOGS.append(" ".join(str(x) for x in a)),
    "relay_now": lambda: ("", "", ""),
    "RELAY_TURN": "turn:r1.example.net:3478?transport=udp",
    "RELAY_TURN_KEY": "deadbeef" * 5,
    "RTC_TURN": True, "RTC_PD": None, "RTC_BUF_MAX": 8 << 20, "RTC_UDP_PORT": 8189, "RTC_EXE": "cbrtc.exe",
    "B": tempfile.gettempdir(), "NOWIN": 0,
}
exec(compile(const_src(BSM, BSS, "RTC_VPS_PRIO_TURN"), "RTC_VPS_PRIO_TURN", "exec"), gh)
exec(compile(fn_src(BSM, BSS, "rtc_sdp_add_vps"), "rtc_sdp_add_vps", "exec"), gh)
exec(compile(cls_src(BSM, BSS, "RtcHub"), "RtcHub", "exec"), gh)


def pack_frame(t, sid, body=b""):
    return struct.pack(">IBI", 5 + len(body), t, sid) + body


def parse_frames(buf):
    out, i = [], 0
    while i + 9 <= len(buf):
        n, t, sid = struct.unpack(">IBI", buf[i:i + 9])
        out.append((t, sid, buf[i + 9:i + 4 + n]))
        i += 4 + n
    return out


class FakeW:
    def __init__(self): self.buf = bytearray(); self._closed = False
    def is_closing(self): return self._closed
    def write(self, b): self.buf.extend(b)
    def close(self): self._closed = True


async def test_hub():
    h = gh["RtcHub"](); fw = FakeW(); h.w = fw; h.ready = True
    got_cong = []
    h.sess[7] = types.SimpleNamespace(name="m1", _rtc_cong=lambda j: got_cong.append(j))
    rd_in = asyncio.StreamReader()
    rd_in.feed_data(pack_frame(h.R_HELLO, 0, json.dumps({"ver": "10.12aa", "caps": ["turn", "cong", "path"]}).encode()))
    rd_in.feed_data(pack_frame(h.R_CONG, 7, json.dumps({"why": "gcc", "tgt": 1200, "dly": 1100, "sent": 1500, "ms": 95}).encode()))
    rd_in.feed_eof()
    try: await h._reader(rd_in)
    except asyncio.IncompleteReadError: pass
    frames = parse_frames(bytes(fw.buf))
    tconf = [f for f in frames if f[0] == h.T_CONF]
    ck("HELLO có caps 'turn' → gửi đúng 1 T_CONF kèm turn + key · log KHÔNG in key",
       len(tconf) == 1 and tconf[0][1] == 0 and json.loads(tconf[0][2]) == {"turn": gh["RELAY_TURN"], "key": gh["RELAY_TURN_KEY"]}
       and all(gh["RELAY_TURN_KEY"] not in x for x in HUB_LOGS), (tconf, HUB_LOGS))
    ck("R_CONG chuyển đúng tới s._rtc_cong",
       len(got_cong) == 1 and got_cong[0]["why"] == "gcc" and got_cong[0]["dly"] == 1100, got_cong)
    h._push_conf()
    ck("gọi _push_conf lần nữa khi không đổi → không gửi trùng",
       len([f for f in parse_frames(bytes(fw.buf)) if f[0] == h.T_CONF]) == 1)
    gh["RELAY_TURN"] = "turn:r2.example.net:3478?transport=udp"
    h._push_conf()
    tconf2 = [f for f in parse_frames(bytes(fw.buf)) if f[0] == h.T_CONF]
    ck("đổi RELAY_TURN → gửi lại T_CONF với URL mới",
       len(tconf2) == 2 and json.loads(tconf2[-1][2])["turn"] == "turn:r2.example.net:3478?transport=udp", tconf2)

    h2 = gh["RtcHub"](); fw2 = FakeW(); h2.w = fw2; h2.ready = True
    rd_old = asyncio.StreamReader()
    rd_old.feed_data(pack_frame(h2.R_HELLO, 0, json.dumps({"ver": "10.12a"}).encode()))
    rd_old.feed_eof()
    try: await h2._reader(rd_old)
    except asyncio.IncompleteReadError: pass
    h2._push_conf()
    ck("cbrtc cũ (HELLO không có caps 'turn') → KHÔNG gửi T_CONF",
       len([f for f in parse_frames(bytes(fw2.buf)) if f[0] == h2.T_CONF]) == 0)


asyncio.run(test_hub())

sdp_no_relay = "v=0\r\nm=video 9 UDP/TLS/RTP/SAVPF 102\r\na=candidate:1 1 udp 2130706431 192.168.1.2 8189 typ host\r\n"
sdp_has_relay = sdp_no_relay + "a=candidate:2 1 udp 16777215 203.0.113.10 40001 typ relay raddr 0.0.0.0 rport 0\r\n"
out_no = gh["rtc_sdp_add_vps"](sdp_no_relay, ("203.0.113.10", 19007))
out_yes = gh["rtc_sdp_add_vps"](sdp_has_relay, ("203.0.113.10", 19007))
ck("rtc_sdp_add_vps: không có typ relay → ưu tiên 16777215 · đã có typ relay (TURN) → ưu tiên 1000",
   "a=candidate:cbvps 1 udp 16777215 203.0.113.10 19007 typ relay" in out_no
   and "a=candidate:cbvps 1 udp 1000 203.0.113.10 19007 typ relay" in out_yes, (out_no, out_yes))


# ========================================================================= 4
print("4. bluestream + cloudphoned — số đo kiểm chứng vt / vt2h")
td = tempfile.mkdtemp(prefix="vt1012aa-")
gr = {"os": os, "json": json, "time": __import__("time"), "collections": collections, "B": td,
      "SESSIONS": {}, "_direct_ok_t": 0.0, "PCRELAY": None}
pick(BSM, {"ROUTES_F", "ROUTE_KEEP_S", "_ROUTES", "_VT", "vt_note", "link_route", "route_state", "routes_write"}, gr)
t0 = 1_800_000_000.0
lk_vps = types.SimpleNamespace(kind="wsd", via_relay=True, w=None)
gr["SESSIONS"].update({
    1: types.SimpleNamespace(closed=False, is_preview=False, link=lk_vps, rtc_on=True, rtc_path="turn"),
    2: types.SimpleNamespace(closed=False, is_preview=False, link=lk_vps, rtc_on=True, rtc_path="frp"),
    3: types.SimpleNamespace(closed=False, is_preview=False, link=lk_vps, rtc_on=True, rtc_path=""),
    4: types.SimpleNamespace(closed=False, is_preview=False, link=lk_vps, rtc_on=False, rtc_path=""),
    5: types.SimpleNamespace(closed=False, is_preview=True, link=lk_vps, rtc_on=False, rtc_path=""),
    6: types.SimpleNamespace(closed=True, is_preview=False, link=lk_vps, rtc_on=True, rtc_path="direct"),
    7: types.SimpleNamespace(closed=False, is_preview=False, link=lk_vps, rtc_on=False, rtc_path="", kbps_req=300),
})
gr["vt_note"]("turn", now=t0 - 10)
gr["vt_note"]("cong", now=t0 - 20)
gr["vt_note"]("cut", now=t0 - 30)
gr["vt_note"]("fall", now=t0 - 40)
gr["vt_note"]("park", now=t0 - 50)
gr["vt_note"]("turn", now=t0 - 9000)   # quá 2 giờ → bỏ
st = gr["route_state"](now=t0)
ck("route_state: vt đếm khách đang xem (bỏ ô xem trước & đã đóng; đậu phiên / ô nhỏ → park) · vt2h lọc trong 2 giờ",
   st.get("vt") == {"turn": 1, "frp": 1, "udp": 1, "tcp": 1, "park": 1}
   and st.get("vt2h") == {"turn": 1, "cong": 1, "cut": 1, "fall": 1, "park": 1}, st)

# 10/12ab: _rtc_stop chỉ đếm "fall" khi UDP về TCP thật — "mở lại" không đếm, app đỗ nền → "park"
gst = {"vt_note": lambda k, now=None: VTS.append(k), "log": lambda *a: None, "json": json,
       "RTC_HUB": types.SimpleNamespace(close=lambda sid: None), "S_RTC": 9,
       "PRESETS": {"bal": (0, 0, 2500)}, "RTC_EV": False, "rtc_mob": lambda s: False}      # 22/12b: nhớ trần khi sập 4G thử ở test_2212d_4g_ping.py
exec(compile("class SS:\n    " + method_src(BSM, BSS, "Session", "_rtc_stop"), "s_stop.py", "exec"), gst)


def mk_stop_sess():
    o = gst["SS"]()
    o.__dict__.update(dict(rtc_sid=7, rtc_on=True, rtc_bad=0, rtc_path="frp", _vt_noted=True, closed=False,
                           wait_key=False, inflight=set(), ack_pts=None, cur_q="bal", kbps_req=0, kbps_cur=2000,
                           restart_req=None, name="Máy 1", link=types.SimpleNamespace(send_nowait=lambda *a: None)))
    o._kcmd = lambda: False; o._cbv_key = lambda force=False: None; o._rtc_diag = lambda: ""
    return o


VTS.clear()
mk_stop_sess()._rtc_stop("UDP failed")
mk_stop_sess()._rtc_stop("mở lại", tell=False, note="")
mk_stop_sess()._rtc_stop("web báo đỗ nền", tell=False, note="park")
s_off = mk_stop_sess(); s_off.rtc_on = False; s_off._rtc_stop("web báo x", tell=False)
off_src = BSS[BSS.index('elif t == "off":'):][:400]
ck("_rtc_stop: UDP hỏng → 'fall' · mở lại → không đếm · đỗ nền → 'park' · chưa bật UDP → không đếm; app báo off 'đỗ nền' → park",
   VTS == ["fall", "park"] and 'note="park" if w.startswith("đỗ nền") else "fall"' in off_src
   and '_rtc_stop("mở lại", tell=False, note="")' in BSS, (VTS, off_src[:200]))

# kiểm _rtc_stats ghi path + vt_note 1 lần (và 'udp' khi thiếu path)
s_vt = mk_cong_sess(3000); VTS.clear()
s_vt._rtc_stats({"loss": 0.0, "rtt": 30, "path": ""})
s_vt._rtc_stats({"loss": 0.0, "rtt": 30, "path": "turn"})
s_vt._rtc_stats({"loss": 0.0, "rtt": 30, "path": "turn"})
s_old = mk_cong_sess(3000)
s_old._rtc_stats({"loss": 0.0, "rtt": 30})
s_old._rtc_stats({"loss": 0.0, "rtt": 30})
ck("_rtc_stats: cập nhật rtc_path · ghi vt_note đúng 1 lần (cbrtc cũ thiếu 'path' → 'udp')",
   s_vt.rtc_path == "turn" and VTS == ["turn", "udp"], (s_vt.rtc_path, VTS))

# cloudphoned routes_info lọc vt / vt2h
gcpd = {"os": os, "json": json, "time": __import__("time"), "HOME": td}
pick(CPM, {"ROUTES_F", "ROUTE_KEYS", "VT_KEYS", "routes_info"}, gcpd)
rf = os.path.join(td, "routes.json")
json.dump({"t": int(t0), "v": {"vps": 2},
           "vt": {"turn": 2, "tcp": 1, "la": 9, "bad": True, "zero": 0, "neg": -1},
           "vt2h": {"turn": 5, "cong": 3, "fall": 1, "cut": 2, "park": 4, "hack": 99}}, open(rf, "w"))
ro = gcpd["routes_info"](rf, now=t0 + 10)
ck("cloudphoned routes_info: cho qua vt / vt2h đã lọc theo VT_KEYS, bỏ khoá lạ / bool / ≤ 0",
   ro == {"t": int(t0), "v": {"vps": 2}, "vt": {"turn": 2, "tcp": 1}, "vt2h": {"turn": 5, "cong": 3, "fall": 1, "cut": 2, "park": 4}}, ro)


# ========================================================================= 5
print("5. vnrelay + vpsrelay — turn_key · stun_probe · turn_sh · turn_only")
os.environ["CB_HOME"] = td
spec_vn = importlib.util.spec_from_file_location("vnr_aa", os.path.join(ROOT, "windows", "vnrelay.py"))
VNR = importlib.util.module_from_spec(spec_vn); spec_vn.loader.exec_module(VNR)
spec_vp = importlib.util.spec_from_file_location("vps_aa", os.path.join(ROOT, "windows", "vpsrelay.py"))
VPS = importlib.util.module_from_spec(spec_vp); spec_vp.loader.exec_module(VPS)

TOK = "Tok-Demo-1012aa-" + "aB9_" * 8
k1, k2 = VNR.turn_key(TOK), VPS.turn_key(TOK)
ck("vnrelay.turn_key == vpsrelay.turn_key (40 ký tự hex)", k1 == k2 and bool(re.fullmatch(r"[0-9a-f]{40}", k1)), (k1, k2))

# Máy chủ STUN UDP cục bộ giả
srv_ok = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
srv_ok.bind(("127.0.0.1", 0))
port_ok = srv_ok.getsockname()[1]
srv_ok.settimeout(3.0)


def stun_srv():
    try:
        data, addr = srv_ok.recvfrom(2048)
        if len(data) >= 20 and data[:2] == b"\x00\x01" and data[4:8] == b"\x21\x12\xa4\x42":
            resp = struct.pack(">HHI", 0x0101, 0, 0x2112A442) + data[8:20]
            srv_ok.sendto(resp, addr)
    except OSError:
        pass
    finally:
        srv_ok.close()


th = threading.Thread(target=stun_srv, daemon=True); th.start()
ms_ok = VNR.stun_probe("127.0.0.1", port=port_ok, timeout=1.5, tries=1)
th.join(timeout=2)

srv_silent = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
srv_silent.bind(("127.0.0.1", 0))
port_silent = srv_silent.getsockname()[1]
ms_none = VNR.stun_probe("127.0.0.1", port=port_silent, timeout=0.15, tries=1)
srv_silent.close()
ck("stun_probe: STUN giả trả 0x0101 đúng txid → số ms (float) · im lặng → None",
   isinstance(ms_ok, float) and ms_ok >= 0.0 and ms_none is None, (ms_ok, ms_none))

sh = VPS.turn_sh(k1, "203.0.113.10", 19001, 19099)
must_sh = (
    "apt-get install -y -qq coturn", "/etc/turnserver.conf.truoc-cloudblue",
    "listening-port=3478", "fingerprint", "use-auth-secret", f"static-auth-secret={k1}", "realm=cloudblue",
    "min-port=40000", "max-port=40999", "no-tcp", "no-tls", "no-dtls", "no-tcp-relay", "no-cli", "no-multicast-peers",
    "denied-peer-ip=0.0.0.0-0.255.255.255", "denied-peer-ip=10.0.0.0-10.255.255.255",
    "denied-peer-ip=100.64.0.0-100.127.255.255", "denied-peer-ip=127.0.0.0-127.255.255.255",
    "denied-peer-ip=169.254.0.0-169.254.255.255", "denied-peer-ip=172.16.0.0-172.31.255.255",
    "denied-peer-ip=192.0.0.0-192.0.0.255", "denied-peer-ip=192.168.0.0-192.168.255.255",
    "denied-peer-ip=198.18.0.0-198.19.255.255", "denied-peer-ip=224.0.0.0-255.255.255.255",
    "user-quota=12", "total-quota=1500", "stale-nonce=600", "simple-log",
    "external-ip=203.0.113.10/$LOC", "TURNSERVER_ENABLED=1", "/etc/default/coturn",
    "systemctl enable coturn", "systemctl restart coturn",
    "ufw allow 3478/udp", "ufw allow 40000:40999/udp", "ufw allow 19001:19099/udp",
    "CB_TURN_OK",
)
ck("turn_sh: đủ các dòng cấu hình coturn + external-ip + ufw udp + CB_TURN_OK",
   all(x in sh for x in must_sh), [x for x in must_sh if x not in sh])

# turn_only với ssh + sb + stun_probe giả
PW = "MatKhau-Test#1012aa"
P_GOOD = {"host": "203.0.113.10", "port": 22, "user": "root", "pass": PW}
sb_calls = []
ssh_calls = []


def fake_sb(c, method, q, body=None, prefer=None):
    sb_calls.append((method, q))
    return 200, [{"addr": "203.0.113.10", "direct_host": "203.0.113.10", "token": TOK, "tls_base": 19000}]


def fake_ssh(ssh, p, cmd, data=None, timeout=60):
    ssh_calls.append((cmd, data))
    if cmd.startswith("echo CB_HELLO"):
        return 0, "CB_HELLO uid=0 os=ubuntu cpu=x86_64"
    return 0, f"CB_VPS cài TURN (coturn)\nCB_WARN test {PW} {TOK} {k1}\nCB_TURN_OK\n"


VPS.find_ssh = lambda: "ssh.exe"
VPS.sb = fake_sb
VPS.stun_probe = lambda host, **kw: 12.3

r_bad, e_bad, out_bad = quiet(VPS.turn_only, dict(P_GOOD, host="198.51.100.99"), {}, fake_ssh)
ck("turn_only: IP khác VPS đang dùng → Stop, KHÔNG in IP đang dùng, chưa SSH",
   isinstance(e_bad, VPS.Stop) and "không phải VPS trung chuyển đang dùng" in str(e_bad)
   and "203.0.113.10" not in str(e_bad) + out_bad and len(ssh_calls) == 0, (e_bad, out_bad))

sb_calls.clear(); ssh_calls.clear()
r_ok, e_ok, out_ok = quiet(VPS.turn_only, dict(P_GOOD), {}, fake_ssh)
ck("turn_only: thành công → đủ 5 bước CB_STEP + CB_DONE · không ghi cloud_relay · không lộ mật khẩu/token/key",
   e_ok is None and [int(x) for x in re.findall(r"CB_STEP (\d)/5", out_ok)] == [1, 2, 3, 4, 5]
   and "CB_DONE" in out_ok and all(m == "GET" for m, _ in sb_calls)
   and not any(s in out_ok for s in (PW, TOK, k1)), (e_ok, out_ok, sb_calls))

VPS.stun_probe = lambda host, **kw: None
r_st, e_st, out_st = quiet(VPS.turn_only, dict(P_GOOD), {}, fake_ssh)
ck("turn_only: STUN không trả lời → Stop nhắc mở UDP 3478 và 40000–40999",
   isinstance(e_st, VPS.Stop) and "3478" in str(e_st) and "40000" in str(e_st), e_st)


# ========================================================================= 6
print("6. cpapi + index.html + cb-gen")
gcp = pick(CPAM, {"relay_add_params"}, {"json": json}, "cpapi.py")
p_turn = gcp["relay_add_params"]({"host": "203.0.113.10", "port": 2222, "pass": PW, "turn": True, "domain": "bo.example.net"})
ck("cpapi relay_add_params chế độ turn → {do: turn, host, port, user, pass}, bỏ domain",
   json.loads(p_turn) == {"do": "turn", "host": "203.0.113.10", "port": 2222, "user": "root", "pass": PW}, p_turn)
ck("cpapi nhánh relay-add hỗ trợ turn + lỗi mặc định trung tính",
   'cài TURN cho VPS trung chuyển' in CPA and 'Cài TURN cho VPS trung chuyển · ' in CPA
   and 'log("admin cài TURN cho VPS trung chuyển:"' in CPA
   and '"Chưa xong (mã %s) — xem khung bên dưới."' in CPA)
ck("index.html có nút vra-turn + hàm vraTurn + b.turn + VRA_ARMT + ghi chú web-3.43 · 10/12aa",
   'id="vra-turn"' in IDX and "async function vraTurn()" in IDX and "b.turn = true" in IDX
   and "VRA_ARMT" in IDX and "web-3.43 · 10/12aa" in IDX and '$("vra-turn") && ($("vra-turn").onclick = vraTurn)' in IDX)

gen_of = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("cb-gen = 2026121020 cho 5 file .py · cloudphoned giữ CPD_VER 10/12z",
   all(gen_of(rd(*p)) >= 2026121020 for p in (("windows", "bluestream.py"), ("cloudphoned.py",), ("windows", "vnrelay.py"), ("windows", "vpsrelay.py"), ("cpapi.py",)))
   and 'CPD_VER = "10/12z"' in CPD and 'cloudphoned bản 10/12z chạy' in CPD)

import shutil
shutil.rmtree(td, ignore_errors=True)
print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

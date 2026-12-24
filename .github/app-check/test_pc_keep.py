# -*- coding: utf-8 -*-
"""04/12d · Kiểm thử lưới Xem tất cả theo hướng máy + giữ kết nối nền 5 phút trên app PC (bluepc.py + brstream.py).
   Chạy không cần màn hình / mạng:  python test_pc_keep.py [thư mục pc-client]"""
import json, os, struct, sys, tempfile, time, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import bluepc as B
import brstream as BS

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])

P1 = "11111111-1111-4111-8111-111111111111"
P2 = "22222222-2222-4222-8222-222222222222"
P3 = "33333333-3333-4333-8333-333333333333"
P4 = "44444444-4444-4444-8444-444444444444"
P5 = "55555555-5555-4555-8555-555555555555"

class FakeCli:
    def __init__(self, pid=""):
        self.pid = pid
        self.parked = False
        self.stop_flag = False
        self.closed = False
        self.on_event = None
        self.quals = []
        self.kf = 0
        self.ev = []
    @property
    def alive(self): return not self.stop_flag and not self.closed
    def quality(self, q, fps=None, kbps=None, fpsx=None):
        self.quals.append((q, fps, kbps, fpsx))
    def keyframe(self):
        self.kf += 1
    def touch(self, *a): self.ev.append(("touch",) + a)
    def close(self):
        self.stop_flag = True
        self.closed = True

def mk_viewer(pid=P1, pc=False):
    v = B.Viewer(pid, None, pc=pc)
    v._post = lambda *a, **k: None
    v._reset_decoder = lambda: None
    v.macro = None
    v._bg_calls = []
    v._connect_bg = lambda: v._bg_calls.append(v.pid)
    v.swr_list = [{"id": p, "name": f"M{i+1}", "until": ""} for i, p in enumerate((P1, P2, P3, P4, P5))]
    return v


print("1. Hàm thuần hướng máy (hysteresis 1.1 · res · wor_<pid>) + xếp lưới wall_pack")
ck("orient_of: ngang 1280x720=True · dọc 720x1280=False · vùng trễ 110x100 & 1000x1000 giữ hướng cũ · 0x0 giữ cũ",
   B.orient_of(1280, 720, False) is True
   and B.orient_of(720, 1280, True) is False
   and B.orient_of(110, 100, False) is False
   and B.orient_of(110, 100, True) is True
   and B.orient_of(111, 100, False) is True
   and B.orient_of(100, 111, True) is False
   and B.orient_of(1000, 1000, True) is True
   and B.orient_of(1000, 1000, False) is False
   and B.orient_of(0, 0, True) is True)
ck("res_wh: 720x1280 · 1280X720 · sai dạng → (0, 0)",
   B.res_wh("720x1280") == (720, 1280) and B.res_wh("1280X720") == (1280, 720) and B.res_wh("bad") == (0, 0))
ck("wor_get ưu tiên wor_<pid> > res > dọc; wor_save ghi prefs wor_<pid>",
   B.wor_get(P1) is False
   and B.wor_get(P1, "1280x720") is True
   and B.wor_get(P1, "720x1280") is False
   and B.wor_save(P1, 1280, 720) is True
   and B.prefs().get("wor_" + P1) == "l"
   and B.wor_get(P1, "720x1280") is True
   and B.wor_save(P1, 720, 1280) is False
   and B.prefs().get("wor_" + P1) == "p")
ck("wall_pack: 3 cột toàn dọc",
   B.wall_pack([False, False, False, False], 3) == [(0, 0, 1), (0, 1, 1), (0, 2, 1), (1, 0, 1)])
ck("wall_pack: 3 cột [dọc, dọc, ngang, dọc] → ô ngang sang hàng mới chiếm 2 cột, dọc lấp cột 3",
   B.wall_pack([False, False, True, False], 3) == [(0, 0, 1), (0, 1, 1), (1, 0, 2), (1, 2, 1)])
ck("wall_pack: 2 cột → ngang chiếm cả hàng (span=2); 1 cột → span=1",
   B.wall_pack([True, True], 2) == [(0, 0, 2), (1, 0, 2)]
   and B.wall_pack([True, False], 1) == [(0, 0, 1), (1, 0, 1)])
ck("wall_pack: 4 cột [ngang, dọc, ngang] → ngang thứ 2 xuống hàng mới",
   B.wall_pack([True, False, True], 4) == [(0, 0, 2), (0, 2, 1), (1, 0, 2)])


print("2. LiveTile + WallDlg._relayout + Viewer lưu wor_<pid>")
class _FakeWidget:
    def __init__(self, w=620):
        self._w = w; self.g = None; self.cfg = {}; self.colcfg = {}
    def winfo_width(self): return self._w
    def grid(self, **kw): self.g = kw
    def configure(self, **kw): self.cfg.update(kw)
    def grid_columnconfigure(self, j, **kw): self.colcfg[j] = kw

wall = object.__new__(B.WallDlg)
wall.alive = True; wall.tk = types.SimpleNamespace(dp=1.0); wall.app = types.SimpleNamespace()
wall.grid = _FakeWidget(600); wall.grid_pc = _FakeWidget(600)
wall.lay = {"pc": (0, 0), "phone": (0, 0)}; wall.pcs = []
wall.rows = [{"id": P1, "res": "720x1280"}, {"id": P2, "res": "720x1280"}, {"id": P3, "res": "1280x720"}]
wall._dirty = False; wall._orient_dirty = False
t1 = B.LiveTile(wall, wall.rows[0]); t1.playing = True
t2 = B.LiveTile(wall, wall.rows[1]); t2.playing = True
t3 = B.LiveTile(wall, wall.rows[2]); t3.playing = True
wall.tiles = {P1: t1, P2: t2, P3: t3}
wall.cells = {pid: {"cell": _FakeWidget(), "box": _FakeWidget(), "kind": "phone"} for pid in (P1, P2, P3)}
wall._relayout()
cols0, tw0, lands0 = wall.lay["phone"]
bw_land = tw0 * 2 + wall.GAP
ck("WallDlg ban đầu: P3 (res 1280x720) ngang span=2, cao 16:9; P1/P2 dọc span=1, cao 9:16; box_wh đúng",
   cols0 == 3 and lands0 == (False, False, True)
   and wall.cells[P1]["cell"].g["columnspan"] == 1 and wall.cells[P1]["box"].cfg["height"] == int(tw0 * 16 / 9)
   and wall.cells[P3]["cell"].g["row"] == 1 and wall.cells[P3]["cell"].g["columnspan"] == 2
   and wall.cells[P3]["box"].cfg["height"] == int(bw_land * 9 / 16)
   and t3.box_wh == (max(40, bw_land - 8), max(40, int(bw_land * 9 / 16) - 8)),
   (wall.lay["phone"], wall.cells[P3]["cell"].g, wall.cells[P3]["box"].cfg, t3.box_wh))
# P1 nhận welcome ngang → đánh dấu _orient_dirty, ghi wor_<P1>="l", xếp lại KHÔNG tắt t1.playing
t1._ev(t1.gen, "welcome", {"w": 1280, "h": 720})
ck("LiveTile nhận welcome ngang → t1.land=True, lưu wor_<P1>='l', báo wall.orient_changed",
   t1.land is True and B.prefs().get("wor_" + P1) == "l" and wall._orient_dirty is True)
wall._orient_dirty = False; wall.lay["phone"] = (0, 0); wall._relayout()
ck("Xếp lại sau khi P1 xoay ngang: P1 span=2 ở hàng 0, P2 dọc ở (0,2), P3 ngang hàng 1, mọi luồng vẫn playing",
   wall.cells[P1]["cell"].g["row"] == 0 and wall.cells[P1]["cell"].g["columnspan"] == 2
   and wall.cells[P2]["cell"].g["row"] == 0 and wall.cells[P2]["cell"].g["column"] == 2
   and wall.cells[P3]["cell"].g["row"] == 1 and wall.cells[P3]["cell"].g["columnspan"] == 2
   and t1.playing and t2.playing and t3.playing)
# Viewer nhận welcome / size cũng lưu wor_<pid>
vw = mk_viewer(P4)
vw.on_event("welcome", {"name": "Phone 4", "w": 1280, "h": 720, "fps": 60})
w_after_wel = B.prefs().get("wor_" + P4)
vw.on_event("size", {"w": 720, "h": 1280})
w_after_sz = B.prefs().get("wor_" + P4)
ck("Viewer lưu wor_<pid> khi nhận welcome và size", w_after_wel == "l" and w_after_sz == "p", (w_after_wel, w_after_sz))


print("3. Bể giữ kết nối nền trong Viewer (park · adopt · evict · expire · kicked · tắt cài đặt · thoát)")
v = mk_viewer(P1)
v.q = "hd"; v.name = "May 1"; v.path = "trực tiếp"; v.node = "win1"; v.cp = "CP1"; v.real = False
v.vw, v.vh = 720, 1280; v._wel_fps = 60; v.state = ("connected", "trực tiếp")
c1 = FakeCli(P1); v.cli = c1
v._do_switch(P2, "May 2", 1)
ck("Rời P1 đang kết nối → đậu vào v.parked[P1], không đóng c1, gửi quality(hd, 10, 300), c1.parked=True, nối P2 mới",
   P1 in v.parked and not c1.closed and c1.parked is True
   and c1.quals == [("hd", 10, 300, None)] and v._bg_calls == [P2] and v.pid == P2,
   (list(v.parked), c1.closed, c1.parked, c1.quals, v._bg_calls))

# P2 nối xong → chuyển ngược lại P1 → nhận lại (adopt) không gọi _connect_bg!
c2 = FakeCli(P2); v.cli = c2; v.state = ("connected", "trực tiếp"); v.name = "May 2"; v.path = "trực tiếp"
v.vw, v.vh = 1280, 720; v._wel_fps = 60
v._bg_calls.clear()
v._do_switch(P1, "May 1", -1)
ck("Quay lại P1 trong hạn 5 phút → nhận lại phiên đậu nền (bỏ qua _connect_bg), c1.parked=False, khôi phục quality + keyframe, state='connected', P2 được đậu",
   v.cli is c1 and P1 not in v.parked and P2 in v.parked
   and v._bg_calls == [] and c1.parked is False and v.state == ("connected", "trực tiếp")
   and v.cp == "CP1" and v.node == "win1" and v.name == "May 1" and (v.vw, v.vh) == (720, 1280)
   and c1.quals[-1] == ("hd", 60, None, None) and c1.kf == 1,
   (v.cli is c1, list(v.parked), v._bg_calls, c1.parked, v.state, c1.quals, c1.kf))
# Sau khi nhận lại, on_event trỏ về Viewer thật
c1.on_event("ping", 42)
ck("Sau adopt: sự kiện c1.on_event quay lại Viewer (ping=42)", v.ping == 42, v.ping)

# Đổi cỡ khi đang đậu nền → cập nhật entry['wh'] + wor_<P2>
c2.on_event("size", {"w": 1280, "h": 720})
ck("SIZE lúc đang đậu nền cập nhật wh trong bể và wor_<P2>='l'",
   v.parked[P2]["wh"] == (1280, 720) and B.prefs().get("wor_" + P2) == "l")

# Bị KICKED lúc đang đậu nền → gỡ im lặng khỏi bể, KHÔNG ảnh hưởng máy đang mở (P1)
v.notice = None; v.kicked = False
c2.on_event("state", ("kicked", "Máy đang được mở ở nơi khác.", "KICKED", {}))
ck("Bị KICKED lúc đang đậu nền → gỡ P2 im lặng khỏi bể, máy đang mở P1 giữ nguyên connected & không hiện lỗi",
   P2 not in v.parked and v.state[0] == "connected" and v.kicked is False and v.notice is None,
   (list(v.parked), v.state, v.kicked, v.notice))

# Giới hạn tối đa 3 phiên đậu (KEEP_MAX = 3): đậu 4 máy liên tiếp → đóng máy cũ nhất
v._park_close_all()
cs = {}
t_base = time.monotonic()
for idx, pid in enumerate((P1, P2, P3, P4)):
    v.pid = pid; v.name = f"M{idx+1}"; v.state = ("connected", "trực tiếp"); v.kicked = False
    c = FakeCli(pid); cs[pid] = c; v.cli = c
    v._park_cur(now=t_base + idx)
time.sleep(0.05)
ck("Vượt KEEP_MAX=3: chỉ giữ 3 máy mới nhất (P2, P3, P4), tự đóng máy đậu lâu nhất (P1)",
   set(v.parked.keys()) == {P2, P3, P4} and cs[P1].closed and not cs[P2].closed and not cs[P3].closed and not cs[P4].closed,
   (set(v.parked.keys()), {k: x.closed for k, x in cs.items()}))

# Hết hạn TTL 5 phút (300s): _park_sweep đóng máy quá hạn
dropped = v._park_sweep(now=t_base + 1 + B.KEEP_TTL + 0.01)   # P2 quá hạn (t_base+1 + 300 + 0,01 — 24/12: quét đúng mốc thì phép trừ số thực có lúc ra 299,99999… → bộ kiểm chập chờn), P3/P4 còn hạn
time.sleep(0.05)
ck("Quét TTL 300s: đóng P2 quá hạn, giữ P3 và P4 còn hạn",
   dropped == 1 and P2 not in v.parked and cs[P2].closed and set(v.parked.keys()) == {P3, P4},
   (dropped, set(v.parked.keys()), cs[P2].closed))

# Nhận lại máy vừa quá hạn trước khi kịp quét → đóng và nối mới
v.pid = P5; v.cli = None; v.state = ("connecting", "..."); v._bg_calls.clear()
v.parked[P3]["t"] = time.monotonic() - (B.KEEP_TTL + 5)
v._do_switch(P3, "M3", 1)
time.sleep(0.05)
ck("Chuyển vào P3 đã quá hạn 5 phút → không nhận lại, đóng P3 cũ và gọi _connect_bg",
   cs[P3].closed and v._bg_calls == [P3] and v.state[0] == "connecting",
   (cs[P3].closed, v._bg_calls, v.state))

# Không đậu: phiên đang connecting · phiên kicked · máy PC · tắt cài đặt keep_on
v_no = mk_viewer(P1)
c_conn = FakeCli(P1); v_no.cli = c_conn; v_no.state = ("connecting", "Đang kết nối…")
v_no._do_switch(P2, "M2", 1)
c_kick = FakeCli(P2); v_no.cli = c_kick; v_no.state = ("kicked", "Bị đá"); v_no.kicked = True
v_no._do_switch(P3, "M3", 1)
v_pc = mk_viewer(P1, pc=True)
c_pc = FakeCli(P1); v_pc.cli = c_pc; v_pc.state = ("connected", "trực tiếp")
v_pc._do_switch(P2, "VPS 2", 1)
time.sleep(0.05)
ck("Không bao giờ đậu: phiên đang connecting · phiên kicked · máy PC (VPS GPU)",
   v_no.parked == {} and c_conn.closed and c_kick.closed and v_pc.parked == {} and c_pc.closed,
   (v_no.parked, c_conn.closed, c_kick.closed, v_pc.parked, c_pc.closed))

# Công tắc keep_on: tắt → đóng hết bể + lưu prefs + chuyển máy đóng ngay
v.parked[P4] = {"cli": cs[P4], "t": time.monotonic(), "cp": None, "real": False, "node": "n", "name": "M4", "path": "", "wh": (720, 1280), "fps": 60, "q": "auto"}
v._toggle_keep()
c_off = FakeCli(P3); v.cli = c_off; v.state = ("connected", "trực tiếp"); v.kicked = False
v._do_switch(P5, "M5", 1)
time.sleep(0.05)
ck("Tắt cài đặt giữ kết nối: lưu keep_alive=False, đóng hết bể đang đậu (P4), rời máy sau đó đóng ngay không đậu",
   v.keep_on is False and B.prefs().get("keep_alive") is False and cs[P4].closed and v.parked == {} and c_off.closed,
   (v.keep_on, B.prefs().get("keep_alive"), cs[P4].closed, v.parked, c_off.closed))

# _park_close_all đóng toàn bộ (thoát cửa sổ)
v_ex = mk_viewer(P1)
ca, cb = FakeCli(P1), FakeCli(P2)
v_ex.parked[P1] = {"cli": ca, "t": time.monotonic()}; v_ex.parked[P2] = {"cli": cb, "t": time.monotonic()}
v_ex._park_close_all()
ck("Thoát cửa sổ (_park_close_all): đóng toàn bộ phiên đậu nền",
   v_ex.parked == {} and ca.closed and cb.closed)


print("4. brstream.StreamClient khi parked=True: KHÔNG nối lại khi rớt mạng / ERROR, bỏ video nhưng vẫn ACK")
class FakeConn:
    def __init__(self, script):
        self.script = list(script)
        self.sent = []
        self.closed = False
    def send(self, t, payload=b""):
        self.sent.append((t, payload))
    def settimeout(self, t): pass
    def recv(self):
        if not self.script: raise EOFError("mất kết nối")
        it = self.script.pop(0)
        if callable(it): return it()
        if isinstance(it, BaseException): raise it
        return it
    def close(self): self.closed = True

# 4a: Rớt mạng khi parked=True → dừng hẳn, chỉ nối 1 lần, bỏ video nhưng vẫn gửi ACK
evs_a = []; conns_a = []
video_pkt = struct.pack(">BQ", 1, 123456) + b"\x00\x00\x00\x01\x67"
def make_drop_client():
    cli = BS.StreamClient({"stream": {}}, lambda force=False: "tok", P1, lambda k, d: evs_a.append((k, d)))
    def step_park():
        cli.parked = True
        return (BS.S_VIDEO, struct.pack(">BQ", 1, 999999) + b"\x00\x00\x00\x01\x65")
    def fake_connect():
        c = FakeConn([(BS.S_VIDEO, video_pkt), step_park, EOFError("rớt mạng")])
        conns_a.append(c); return c
    cli._connect = fake_connect
    return cli

cli_a = make_drop_client()
cli_a._run()
ck("brstream parked + rớt mạng: chỉ nối đúng 1 lần (KHÔNG reconnect), dừng hẳn, video khi parked bị bỏ nhưng vẫn ACK pts mới",
   len(conns_a) == 1 and cli_a.stop_flag is True and cli_a.last_pts == 999999
   and sum(1 for k, _ in evs_a if k == "video") == 1
   and any(t == BS.C_ACK and struct.unpack(">Q", p)[0] == 999999 for t, p in conns_a[0].sent)
   and not any(k == "state" and d[0] == "reconnecting" for k, d in evs_a)
   and any(k == "state" and d[0] == "closed" for k, d in evs_a),
   (len(conns_a), cli_a.stop_flag, cli_a.last_pts, evs_a))

# 4b: Nhận ERROR AUTH hoặc KICKED khi parked=True → KHÔNG thử làm mới token / nối lại
evs_b = []; conns_b = []; auth_refreshes = [0]
cli_b = BS.StreamClient({"stream": {}}, lambda force=False: (auth_refreshes.__setitem__(0, auth_refreshes[0] + (1 if force else 0)), "tok")[1],
                        P1, lambda k, d: evs_b.append((k, d)))
def _conn_auth():
    def park_then_auth():
        cli_b.parked = True
        return (BS.S_ERROR, json.dumps({"code": "AUTH", "msg": "Hết phiên"}).encode())
    c = FakeConn([park_then_auth])
    conns_b.append(c); return c
cli_b._connect = _conn_auth
cli_b._run()
ck("brstream parked + ERROR AUTH: không gọi token_fn(force=True) và không nối lại",
   len(conns_b) == 1 and auth_refreshes[0] == 0 and cli_b.stop_flag is True
   and any(k == "state" and d[0] == "error" for k, d in evs_b),
   (len(conns_b), auth_refreshes, evs_b))

evs_c = []; conns_c = []
cli_c = BS.StreamClient({"stream": {}}, lambda force=False: "tok", P1, lambda k, d: evs_c.append((k, d)))
def _conn_kick():
    def park_then_kick():
        cli_c.parked = True
        return (BS.S_ERROR, json.dumps({"code": "KICKED", "msg": "Mở nơi khác"}).encode())
    c = FakeConn([park_then_kick])
    conns_c.append(c); return c
cli_c._connect = _conn_kick
cli_c._run()
ck("brstream parked + ERROR KICKED: dừng hẳn, báo kicked rồi closed, không nối lại",
   len(conns_c) == 1 and cli_c.stop_flag is True
   and any(k == "state" and d[0] == "kicked" for k, d in evs_c)
   and any(k == "state" and d[0] == "closed" for k, d in evs_c),
   (len(conns_c), evs_c))

print("5. Thanh công cụ + cài đặt")
SRC = open(B.__file__, encoding="utf-8").read()
names = [n for n, _ in B.TOOLS]
ck("thanh công cụ KHÔNG thêm nút (đủ chật) — công tắc nằm trong bảng chọn nhanh + 🎨 Giao diện",
   "keep" not in names and "swr_pick_keep" in SRC and "keep_alive" in SRC and 'L("Giữ kết nối máy vừa rời 5 phút' in SRC, names)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

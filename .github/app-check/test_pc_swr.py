# -*- coding: utf-8 -*-
"""app-3.21 · Dải vuốt chuyển máy trên app PC (bluepc.py + pcmacro.py + bluepc_en.py) — chạy không cần màn hình.
   Chạy:  python test_pc_swr.py <thư mục pc-client>"""
import datetime, json, os, sys, tempfile, time, types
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
import pcmacro as M
import bluepc_en as EN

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

pg = types.SimpleNamespace(
    MOUSEMOTION=1, MOUSEBUTTONDOWN=2, MOUSEBUTTONUP=3, MOUSEWHEEL=4, TEXTINPUT=5, KEYDOWN=6, KEYUP=7,
    WINDOWFOCUSGAINED=8, WINDOWFOCUSLOST=9,
    KMOD_CTRL=64, KMOD_SHIFT=1, KMOD_ALT=256,
    K_ESCAPE=27, K_RETURN=13, K_KP_ENTER=1073741912,
    K_PAGEUP=1073741899, K_PAGEDOWN=1073741902,
    K_F11=1073741892, K_F10=1073741891, K_F5=1073741886, K_F3=1073741884,
    K_r=114, K_u=117, K_k=107, K_v=118, K_a=97,
)
mods = [0]
mpos = [(10, 200)]
pg.key = types.SimpleNamespace(get_mods=lambda: mods[0], name=lambda k: "")
pg.mouse = types.SimpleNamespace(get_pos=lambda: mpos[0])
E = lambda **k: types.SimpleNamespace(**k)

class FakeCli:
    def __init__(self):
        self.ev = []
        self.closed = False
    def touch(self, *a): self.ev.append(("touch",) + a)
    def mouse(self, *a): self.ev.append(("mouse",) + a)
    def key(self, *a): self.ev.append(("key",) + a)
    def text(self, s): self.ev.append(("text", s))
    def cmd(self, n): self.ev.append(("cmd", n))
    def scroll(self, *a): self.ev.append(("scroll",) + a)
    def clip_set(self, *a): self.ev.append(("clip",) + a)
    def close(self): self.closed = True

print("1. Hàm thuần (vòng tròn chỉ số · ngưỡng 56 / 24+0.5 · lực cản <= 40%)")
ck("vòng tròn chỉ số tiến / lùi / rỗng",
   (B.swr_wrap_idx(0, -1, 3), B.swr_wrap_idx(2, 1, 3), B.swr_wrap_idx(1, 1, 3), B.swr_wrap_idx(0, 1, 0)) == (2, 0, 2, -1))
ck("ngưỡng 56px: vuốt lên (-56) = +1, vuốt xuống (+56) = -1; nhỏ chậm (-30, 200ms) = 0",
   (B.swr_should_switch(-56, 400), B.swr_should_switch(56, 400), B.swr_should_switch(-30, 200)) == (1, -1, 0))
ck("ngưỡng nhanh 24px + vận tốc >= 0.5 px/ms: (-24, 40ms)=+1, (+24, 48ms)=-1, (-23, 10ms)=0, (-24, 60ms)=0",
   (B.swr_should_switch(-24, 40), B.swr_should_switch(24, 48), B.swr_should_switch(-23, 10), B.swr_should_switch(-24, 60)) == (1, -1, 0, 0))
off_big = B.swr_drag_offset(-9999, 800)
off_pos = B.swr_drag_offset(9999, 800)
ck("lực cản giữ dấu và không vượt 40% chiều cao khung hình",
   off_big < 0 and abs(off_big) <= 800 * 0.4 and off_pos > 0 and abs(off_pos) <= 800 * 0.4, (off_big, off_pos))
three = [{"id": P1, "name": "May 1"}, {"id": P2, "name": "May 2"}, {"id": P3, "name": "May 3"}]
ck("swr_next_name: [] → '' · 1 máy → '' · thiếu name → ''",
   B.swr_next_name([], 0) == "" and B.swr_next_name(three[:1], 0) == "" and B.swr_next_name([{"id": P1}, {"id": P2}], 0) == "")
ck("swr_next_name: 3 máy, cur=0 → May 2, cur=2 → May 1, cur=-1 → May 2",
   (B.swr_next_name(three, 0), B.swr_next_name(three, 2), B.swr_next_name(three, -1)) == ("May 2", "May 1", "May 2"))

print("2. _video_rect chừa đúng 28px bên trái khi dải bật (cả Cloud Phone và máy thật), 0px khi tắt / < 2 máy")
v = B.Viewer(P1, None, pc=False)
v._size = lambda: (500, 800)
v.bar_on = True; v.vw = 0; v.vh = 0; v.real = False; v.swr_on = True
v.swr_list = [{"id": P1, "name": "M1", "until": ""}, {"id": P2, "name": "M2", "until": ""}]
r_on = v._video_rect()
v.vw, v.vh = 720, 1280
r_on_vid = v._video_rect()
v.swr_on = False
r_off_vid = v._video_rect()
v.swr_on = True; v.real = True
r_real = v._sw()
v.real = False; v.swr_list = [{"id": P1, "name": "M1", "until": ""}]
r_one = v._sw()
ck("dải bật: _sw() == 28, _video_rect chừa 28px bên trái (x=28, aw=W-BAR-28)",
   r_on == (28, 0, 500 - B.BAR - 28, 800) and r_on_vid[0] >= 28, (r_on, r_on_vid))
ck("dải tắt: _video_rect bắt đầu từ x < 28 (chừa 0px); máy thật ≥ 2 máy vẫn hiện dải (_sw() == 28); < 2 máy thì _sw() == 0",
   r_off_vid[0] == (500 - B.BAR - r_off_vid[2]) // 2 and r_real == B.SWR_W and r_one == 0, (r_off_vid, r_real, r_one))

print("3. Chuột / lăn chuột trong dải KHÔNG gọi gửi chạm của client giả")
v.swr_on = True; v.real = False; v.state = ("connected", ""); v.macro = None
v.swr_list = [{"id": P1, "name": "M1", "until": ""}, {"id": P2, "name": "M2", "until": ""}, {"id": P3, "name": "M3", "until": ""}]
cli = FakeCli(); v.cli = cli; v._cx = lambda: cli; v._post = lambda *a, **k: None
v._connect_bg = lambda: None; v._reset_decoder = lambda: None
# Nhấn trong dải rồi kéo ra ngoài dải rồi thả dưới ngưỡng → không gửi chạm nào
v._input(E(type=pg.MOUSEBUTTONDOWN, pos=(12, 300), button=1), pg)
v._input(E(type=pg.MOUSEMOTION, pos=(120, 285)), pg)
v._input(E(type=pg.MOUSEBUTTONUP, pos=(120, 285), button=1), pg)
# Chạm nhẹ trong dải → mở bảng chọn nhanh; bấm khi bảng mở + Esc đóng → không gửi chạm nào
v._input(E(type=pg.MOUSEBUTTONDOWN, pos=(10, 300), button=1), pg)
v._input(E(type=pg.MOUSEBUTTONUP, pos=(10, 301), button=1), pg)
picked_open = v.swr_pick
v._input(E(type=pg.MOUSEBUTTONDOWN, pos=(200, 200), button=1), pg)   # bấm ra ngoài đóng bảng
picked_closed = not v.swr_pick
# Lăn chuột trên dải → chuyển máy, không gọi cli.scroll
mpos[0] = (10, 250)
v.swr_last_go = 0.0; v.swr_wheel_t = 0.0
v._input(E(type=pg.MOUSEWHEEL, x=0, y=-1), pg)
ck("chuột kéo / chạm / lăn trong dải: client giả nhận 0 sự kiện chạm/cuộn",
   cli.ev == [] and picked_open and picked_closed and v.pid == P2, (cli.ev, picked_open, picked_closed, v.pid))
# 3.21c: Esc khi bảng chọn đang mở → đóng bảng, trả True (vòng chính vẽ lại), KHÔNG gửi Esc xuống máy
v.swr_pick = True; n_ev = len(cli.ev)
esc_r = v._input(E(type=pg.KEYDOWN, key=pg.K_ESCAPE, mod=0, unicode=""), pg)
ck("Esc đóng bảng chọn nhanh: trả True để vẽ lại, swr_pick = False, máy không nhận phím",
   esc_r is True and v.swr_pick is False and len(cli.ev) == n_ev, (esc_r, v.swr_pick, cli.ev[n_ev:]))

print("4. _switch KHÔNG gửi 'stop', tăng gen, đổi pid, giữ macro 24/7, hỏi khi macro cục bộ bận")
v2 = B.Viewer(P1, None, pc=False)
v2._size = lambda: (500, 800); v2._post = lambda *a, **k: None
v2._connect_bg = lambda: None; v2._reset_decoder = lambda: None
v2.swr_list = [{"id": P1, "name": "M1", "until": ""}, {"id": P2, "name": "M2", "until": ""}]
mc = M.MacroController(v2, _tmp)
mc_calls = []
mc._cp_macro = lambda method, body=None, pid=None: mc_calls.append((method, body, pid))
v2.macro = mc
# Trường hợp A: macro 24/7 trên máy chủ đang chạy → local_busy() == "", _switch chuyển ngay, KHÔNG gửi stop
mc.mode = "play"; mc._srv_play = True; mc._srv_pids = [P1]
old_cli = FakeCli(); v2.cli = old_cli; v2.frame = "FAKE_FRAME"; g0 = v2.gen
ok_sw = v2._switch(P2, "May 2", 1)
time.sleep(0.05)
ck("macro 24/7: local_busy() rỗng · _switch đổi pid + tăng gen + xoá frame + đóng cli cũ + KHÔNG gọi stop",
   ok_sw and v2.pid == P2 and v2.name == "May 2" and v2.gen == g0 + 1 and v2.frame is None and old_cli.closed
   and not any(isinstance(b, dict) and b.get("do") == "stop" for _, b, _ in mc_calls), (ok_sw, v2.pid, v2.gen, mc_calls))
# Khoá 700ms: gọi tiếp ngay lập tức phải từ chối
ck("khoá chống bấm liên tục 700ms", v2._switch(P1, "M1", -1) is False)
# Trường hợp B: đang ghi cục bộ → local_busy() == "rec", _switch mở hộp hỏi trước khi đổi
v2.swr_last_go = 0.0
mc.mode = "rec"; mc._srv_play = False
ck("macro cục bộ đang ghi → local_busy() == 'rec'", mc.local_busy() == "rec")
v2._switch(P1, "M1", -1)
ck("đang ghi cục bộ: hiện swr_confirm, chưa đổi pid", v2.swr_confirm is not None and v2.pid == P2)
v2._input(E(type=pg.KEYDOWN, key=pg.K_RETURN), pg)
ck("xác nhận chuyển: đổi sang P1, tắt swr_confirm, vẫn KHÔNG gửi stop",
   v2.pid == P1 and v2.swr_confirm is None and not any(isinstance(b, dict) and b.get("do") == "stop" for _, b, _ in mc_calls), (v2.pid, mc_calls))

print("5. Alt+PageDown / Alt+PageUp không gửi phím xuống client (cả ĐT và VPS PC)")
vp = B.Viewer(P1, None, pc=True)
vp._size = lambda: (900, 600); vp._post = lambda *a, **k: None
vp._connect_bg = lambda: None; vp._reset_decoder = lambda: None; vp.macro = None
vp.swr_list = [{"id": P1, "name": "VPS 1", "until": ""}, {"id": P2, "name": "VPS 2", "until": ""}]
pcli = FakeCli(); vp.cli = pcli; vp._cx = lambda: pcli; vp.state = ("connected", "")
mods[0] = pg.KMOD_ALT
vp._input(E(type=pg.KEYDOWN, key=pg.K_PAGEDOWN), pg)
vp._input(E(type=pg.KEYUP, key=pg.K_PAGEDOWN), pg)
mods[0] = 0
ck("PC VPS: Alt+PageDown đổi sang VPS 2 và KHÔNG gửi KEYDOWN/KEYUP xuống client",
   vp.pid == P2 and pcli.ev == [], (vp.pid, pcli.ev))

print("6. DockPanel._msg('pid') cập nhật s.pid, tên, sync_push và gửi open")
dp = object.__new__(B.DockPanel)
ipc_dir = tempfile.mkdtemp()
dp.ipc = ipc_dir; dp.sync = True; dp.old = []; dp.act = None; dp.full = None
changed = [0]
dp.app = types.SimpleNamespace(_dock_changed=lambda: changed.__setitem__(0, changed[0] + 1), rows_last=[], vps_last={})
class FakeLbl:
    def __init__(self): self.txt = ""
    def config(self, **kw):
        if "text" in kw: self.txt = kw["text"]
s1 = B._DockSess(P1, "May 1", "tok1"); s1.name_l = FakeLbl()
s2 = B._DockSess(P3, "May 3", "tok2"); s2.name_l = FakeLbl()
dp.sess = [s1, s2]
dp._msg({"cmd": "pid", "tok": "tok1", "pid": P2, "name": "May 2"})
msgs_t2 = B.ipc_take(ipc_dir, "to-tok2-")
ck("DockPanel._msg('pid') đổi s1.pid → P2, đổi nhãn tên, đẩy open + sync mới, gọi _dock_changed",
   s1.pid == P2 and s1.name == "May 2" and s1.name_l.txt == "May 2" and changed[0] == 1
   and any(m.get("cmd") == "open" and set(m.get("pids") or ()) == {P2, P3} for m in msgs_t2)
   and any(m.get("cmd") == "sync" and m.get("on") is True for m in msgs_t2), (s1.pid, s1.name, msgs_t2))

print("7. Lọc danh sách máy (khoá · không active · UUID · đang mở ở ô dock khác)")
now = datetime.datetime(2026, 12, 4, 12, 0, tzinfo=datetime.timezone.utc)
fut = (now + datetime.timedelta(hours=2)).isoformat()
past = (now - datetime.timedelta(hours=2)).isoformat()
rows = [
    {"id": P1, "name": "OK cur", "status": "active", "locked": False, "expires_at": fut},
    {"id": P2, "name": "OK unlocked past", "status": "active", "locked": True, "locked_until": past, "expires_at": fut},
    {"id": P3, "name": "Opened other tile", "status": "active", "locked": False},
    {"id": "44444444-4444-4444-8444-444444444444", "name": "Locked perm", "status": "active", "locked": True, "locked_until": None},
    {"id": "55555555-5555-4555-8555-555555555555", "name": "Locked future", "status": "active", "locked": True, "locked_until": fut},
    {"id": "66666666-6666-4666-8666-666666666666", "name": "Expired", "status": "expired", "locked": False},
    {"id": "not-a-uuid", "name": "Bad id", "status": "active", "locked": False},
]
got_p = B.swr_filter_phones(rows, cur_pid=P1, dock_open={P1, P3}, now=now)
ck("lọc ĐT: giữ cur(P1) + hết hạn khoá(P2), bỏ khoá vĩnh viễn / khoá tương lai / expired / sai UUID / mở ở ô khác(P3)",
   [x["id"] for x in got_p] == [P1, P2], got_p)
vps_items = [
    {"state": "active", "until": fut, "pc": {"id": P1, "name": "V1", "online": True, "remote": True, "lock": False}},
    {"state": "active", "until": fut, "pc": {"id": P2, "name": "V2", "online": True, "remote": False, "lock": False}},
    {"state": "active", "until": fut, "pc": {"id": P3, "name": "V3", "online": True, "lock": False}},
    {"state": "active", "until": fut, "pc": {"id": "44444444-4444-4444-8444-444444444444", "name": "V4", "online": False}},
    {"state": "active", "until": fut, "pc": {"id": "55555555-5555-4555-8555-555555555555", "name": "V5", "online": True, "lock": True}},
    {"state": "expired", "until": past, "pc": {"id": "66666666-6666-4666-8666-666666666666", "name": "V6", "online": True}},
]
got_v = B.swr_filter_vps(vps_items, cur_pid=P1, dock_open={P1})
ck("lọc VPS: giữ active+online+remote!=False+!lock (P1, P3), bỏ remote=False / offline / lock / expired",
   [x["id"] for x in got_v] == [P1, P3], got_v)

print("8. Thanh công cụ + vẽ dải + tiếng Anh")
ck("TOOLS, PC_TOOLS và REAL_TOOLS đều có nút 'swr' (máy thật bật dải chuyển máy như Cloud Phone)",
   "swr" in dict(B.TOOLS) and "swr" in dict(B.PC_TOOLS) and "swr" in dict(B.REAL_TOOLS))
class _Draw:
    def __init__(self): self.n = 0
    def __getattr__(self, k):
        def _f(*a, **kw): self.n += 1
        return _f
class _Rend:
    def get_width(self): return 40
    def get_height(self): return 14
    def get_rect(self, **kw): return (0, 0, 40, 14)
class _Font:
    def __init__(self): self.rendered = []
    def render(self, txt, *a, **kw):
        self.rendered.append(str(txt))
        return _Rend()
    def size(self, s): return (len(str(s)) * 7, 14)
    def get_height(self): return 14
class _Surf:
    def blit(self, *a, **kw): pass
    def fill(self, *a, **kw): pass
rot_angles = []
pgd = types.SimpleNamespace(
    draw=_Draw(),
    SRCALPHA=65536,
    Surface=lambda *a, **kw: _Surf(),
    transform=types.SimpleNamespace(rotate=lambda surf, ang: (rot_angles.append(ang), surf)[1]),
)
v.font = _Font(); v.font_s = _Font(); v.font_b = _Font()
v.swr_drag = {"x0": 10, "y0": 300, "t0": 0.0, "dy": -70.0, "moved": True}
v.swr_pick = True
v.swr_confirm = {"msg": "Chuyển máy sẽ dừng ghi thao tác. Vẫn chuyển?", "pid": P2, "name": "M2", "dir": 1}
try:
    v._draw_swr(pgd, _Surf(), 500, 800); draw_err = None
except Exception as ex:
    draw_err = repr(ex)
ck("_draw_swr vẽ dải + thẻ kéo + bảng chọn + hộp xác nhận không lỗi", draw_err is None and pgd.draw.n > 10 and len(v.swr_pick_rects) == 3, (draw_err, pgd.draw.n))
# Tên máy kế tiếp rất dài (200 ký tự) phải được cắt kèm "…" và xoay 90° không lỗi
v.swr_drag = None; v.swr_pick = False; v.swr_confirm = None
v.pid = P1
long_name = "Phuoc_" + ("X" * 194)
v.swr_list = [{"id": P1, "name": "M1", "until": ""}, {"id": P2, "name": long_name, "until": ""}]
v.font_s.rendered.clear(); rot_angles.clear()
try:
    v._draw_swr(pgd, _Surf(), 500, 800); long_err = None
except Exception as ex:
    long_err = repr(ex)
nx_rendered = [t for t in v.font_s.rendered if t.startswith("▲ ")]
ck("_draw_swr với tên máy kế tiếp 200 ký tự: không lỗi, cắt '…' <= 45% H, xoay 90°",
   long_err is None and len(nx_rendered) == 1 and nx_rendered[0].endswith("…")
   and v.font_s.size(nx_rendered[0])[0] <= int(0.45 * 800) and 90 in rot_angles,
   (long_err, nx_rendered, rot_angles))
for vi in ["Dải máy", "Chuyển nhanh máy", "Thả tay để chuyển máy", "Kéo thêm để chuyển máy",
           "Đã bật dải vuốt chuyển máy (hiện khi có ≥ 2 máy chạy).", "Đã tắt dải vuốt chuyển máy.",
           "Đang mở Phone 2…", "Chuyển máy sẽ dừng ghi thao tác. Vẫn chuyển?"]:
    en = EN.tr(vi)
    ck(f"EN: {vi[:42]} → {en[:42]}", en != vi and not EN.has_vi(en), en)

# 3.21c — kiểm thật bằng tài khoản thật: câu REST lấy máy của mình THIẾU cột status → swr_filter_phones bỏ hết → dải không hiện
import inspect as _insp, re as _re
_src = _insp.getsource(B.Viewer._swr_refresh_bg)
_m = _re.search(r'cloud_phones\?[^"]*select=([a-z_,]+)', _src)
_cols = set(_m.group(1).split(",")) if _m else set()
ck("REST máy của mình select đủ cột swr_filter_phones cần (id, name, status, expires_at, locked, locked_until)",
   {"id", "name", "status", "expires_at", "locked", "locked_until"} <= _cols, _m.group(1) if _m else _src[:200])
_rows = [{"id": "00000000-0000-4000-8000-00000000000%d" % i, "name": "M%d" % i, "status": "active",
          "expires_at": "2099-01-01T00:00:00+00:00", "locked": False, "user_id": "x", "ram": 4} for i in (1, 2)]
ck("2 máy chỉ mang đúng các cột đã select → dải vẫn hiện đủ 2 máy",
   len(B.swr_filter_phones([{k: v for k, v in r.items() if k in _cols} for r in _rows])) == 2)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

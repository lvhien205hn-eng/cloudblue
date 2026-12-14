# -*- coding: utf-8 -*-
"""12/12a (#107–#111) · Ví Thẻ Xếp v2 trên app PC (bluepc.py + bluepc_en.py) — chạy không cần màn hình / mạng.
   1. Font chuẩn Be Vietnam Pro (kèm app) + chữ dự phòng Segoe UI khi máy không nạp được font
   2. Thuê máy (RentHubDlg): đúng 4 sản phẩm, đúng thứ tự, mở đúng trang mua cũ
   3. Ngăn kéo Công cụ phủ ĐỦ TOOLS · REAL_TOOLS · PC_TOOLS · thẻ ToolsDlg + hành động máy, đúng loại máy
   4. IPC mới app → trình xem {"t":"tool"} và trình xem → app {"t":"stats"} (khách không thấy đường đi / UDP)
   5. Tiếng Anh: chữ mới không còn tiếng Việt
   6. "Dùng giao diện cũ" (ui_classic) chạy y nguyên mã cũ
   7. So bỏ dấu · xếp chồng thẻ ĐỎ → VÀNG → đang chạy → còn lại · làm mới 20 giây không dựng lại khi dữ liệu không đổi
   8. Nhắc hạn #111: mốc 48h…15 phút, mỗi mốc mỗi máy 1 lần (settings.json), gia hạn xong tính lại
   Chạy:  python test_pc_vtx2.py <thư mục gốc repo>"""
import inspect, json, os, sys, tempfile, time, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
PC = os.path.join(ROOT, "pc-client")
sys.path.insert(0, PC)
import bluepc as B
import bluepc_en as EN

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1; print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:600])

def rd(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as f: return f.read().replace("\r\n", "\n")

SRC = rd("pc-client", "bluepc.py")
def src(obj): return inspect.getsource(obj).replace("\r\n", "\n")
ISO = lambda s: time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(time.time() + s))

# ========================================================================= 1
print("1. Font chuẩn + dự phòng")
fd = os.path.join(PC, "fonts")
ck("pc-client/fonts có đủ 5 file Be Vietnam Pro + giấy phép OFL", all(os.path.isfile(os.path.join(fd, f)) for f in B.FONT_FILES) and len(B.FONT_FILES) == 5
   and os.path.isfile(os.path.join(fd, "OFL.txt")), B.FONT_FILES)
ck("máy không có font (Tk không thấy họ nào) → cả 4 kiểu chữ về Segoe UI", B.font_names(fams=[]) == ("Segoe UI",) * 4, B.font_names(fams=[]))
ck("vt_font: kiểu đậm khi chỉ còn Segoe UI = (FONT, cỡ, 'bold')",
   all(B.vt_font(k, 11) == ((B.FONT_SEMI, 11) if k == "semi" and B.FONT_SEMI != "Segoe UI" else (B.FONT_XB, 11) if k == "xb" and B.FONT_XB != "Segoe UI"
                            else (B.FONT, 11, "bold")) for k in ("semi", "xb")), [B.vt_font(k, 11) for k in ("semi", "xb")])
ck("bản đóng gói mang theo thư mục fonts (build.bat + pc-client.yml)", "fonts" in rd("pc-client", "build.bat") and "fonts" in rd(".github", "workflows", "pc-client.yml"))

# ========================================================================= 2
print("2. Thuê máy · 4 sản phẩm")
ck("VT_PRODUCTS đúng thứ tự Cloud Phone → VPS GPU → VPS ảo hoá → Cloud thật",
   [p["k"] for p in B.VT_PRODUCTS] == ["cp", "vps", "vm", "real"] and [p["name"] for p in B.VT_PRODUCTS] == ["Cloud Phone", "VPS GPU", "VPS ảo hoá", "Cloud thật"],
   [p["name"] for p in B.VT_PRODUCTS])
g = src(B.vt_go)
ck("bấm sản phẩm → mở đúng trang mua cũ (OrderDlg · VpsBuyDlg · VmBuyDlg · RealOrderDlg)", all(x in g for x in ("OrderDlg(", "VpsBuyDlg(", "VmBuyDlg(", "RealOrderDlg(")), g[:300])
ck("nút ＋ Thuê thêm máy ở đáy cột trái → RentHubDlg", "lambda: RentHubDlg(app)" in src(B.VtHome._build_left))
ck("RentHubDlg: tiêu đề Thuê máy + 4 thẻ sản phẩm + mục Dịch vụ khác (Proxy)",
   'L("Thuê máy", "Rent a machine")' in src(B.RentHubDlg) and "for p in VT_PRODUCTS" in src(B.RentHubDlg) and "def _other" in src(B.RentHubDlg))

# ========================================================================= 3
print("3. Ngăn kéo Công cụ phủ đủ công cụ")
TL = B.vt_tools()
keys = [t[0] for t in TL]
def avail(kind, how): return {t[6][1] for t in TL if t[6][0] == how and kind in t[5]}
ck("khoá công cụ không trùng", len(keys) == len(set(keys)), [k for k in keys if keys.count(k) > 1])
ck("nhóm đủ 8 nhãn (Màn hình · Âm thanh · Bàn phím & chữ · Tệp & ứng dụng · Cửa sổ / Tab · Máy · Kết nối · Tự động)",
   [g_[1] for g_ in B.VT_TOOL_GROUPS] == ["Màn hình", "Âm thanh", "Bàn phím & chữ", "Tệp & ứng dụng", "Cửa sổ / Tab", "Máy", "Kết nối", "Tự động (macro)"]
   and all(t[4] in {g_[0] for g_ in B.VT_TOOL_GROUPS} for t in TL))
need_cp = {k for k, _ in B.TOOLS} - {"tools"}
need_real = {k for k, _ in B.REAL_TOOLS} - {"tools"}
need_pc = {k for k, _ in B.PC_TOOLS}
ck("Cloud Phone: đủ mọi nút TOOLS của cửa sổ máy", need_cp <= avail("cp", "v"), need_cp - avail("cp", "v"))
ck("Cloud thật: đủ REAL_TOOLS kể cả Xoay · Thu nhỏ tab · Sắp xếp tab · Dải máy (như Cloud Phone)",
   need_real <= avail("real", "v") and {"rotate", "winmini", "wintile", "swr"} <= avail("real", "v"), avail("real", "v"))
ck("VPS GPU + VPS ảo hoá: đủ PC_TOOLS (Esc · Windows · Win+Tab · Alt+Tab · Task Mgr…), không nút Android",
   all(need_pc <= avail(k, "v") and not ({"home", "rotate", "shot", "audio"} & avail(k, "v")) for k in ("vps", "vm")), (avail("vps", "v"), avail("vm", "v")))
ck("Trang Công cụ đầy đủ (khoá tools) cho Cloud Phone + Cloud thật", all(("tools" in [t[0] for t in TL if k in t[5]]) for k in ("cp", "real")))
tabs = {k for k, _ in B.ToolsDlg.TABS}
ck("mọi thẻ ToolsDlg (cài APK, kho app, ứng dụng, clone, root, proxy, khác…) mở đúng thẻ", avail("cp", "t") == tabs, tabs ^ avail("cp", "t"))
ck("máy thật chỉ có thẻ ToolsDlg.REAL_TABS", avail("real", "t") == set(B.ToolsDlg.REAL_TABS), avail("real", "t"))
acts = {t[6][1] for t in TL if t[6][0] == "a"}
ck("hành động máy: gia hạn · nâng cấp · đổi Android · đổi FPS · khởi động lại · nguồn VPS · thông tin máy · về danh sách",
   {"renew", "upgrade", "switch", "fpsdlg", "reboot", "power", "vmreset", "minfo", "list", "more", "undock", "close"} <= acts, acts)
ck("6 công cụ nhanh đều có trong ngăn kéo + đúng loại máy",
   all(k in keys for v in B.VT_QUICK.values() for k in v) and all("cp" in TL[keys.index(k)][5] for k in B.VT_QUICK["phone"])
   and all("vps" in TL[keys.index(k)][5] for k in B.VT_QUICK["pc"]))
dr = src(B.VtDrawer)
ck("ngăn kéo: 296dp · gập nhớ vt_drawer · trượt place()+after(16) · Hay dùng vt_recent 4 · ô tìm KHÔNG tự focus · phím tắt",
   B.VT_DRAW_W == 296 and '"vt_drawer"' in dr and "after(16" in dr and "place_configure(x=" in dr and '"vt_recent"' in dr and "[:4]" in dr
   and "focus_set()" not in dr.replace('self.qph.bind("<Button-1>", lambda e: self.qent.focus_set())', "") and "vt_keys()" in dr)
ck("phím tắt gợi ý: F11 · F10 · F5 · F3 · Ctrl+V · Alt+PgUp / PgDn", [k for k, _ in B.vt_keys()] == ["F11", "F10", "F5", "F3", "Ctrl+V", "Alt+PgUp / PgDn"])
ck("tìm so bỏ dấu: 'xoay' khớp 'Xoay màn' · 'doi android' khớp 'Đổi Android / máy chủ'",
   B.vt_fold("xoay") in B.vt_fold("Xoay màn") and B.vt_fold("doi android") in B.vt_fold("Đổi Android / máy chủ") and B.vt_fold("Đổi") == "doi")

# ========================================================================= 4
print("4. IPC tool / stats")
ipc = tempfile.mkdtemp()
dp = object.__new__(B.DockPanel)
dp.ipc = ipc; dp.sync = False; dp.old = []; dp.full = None; dp.drawer = None
dp.app = types.SimpleNamespace(_dock_changed=lambda: None, rows_last=[], vps_last={})
s1 = B._DockSess("11111111-1111-4111-8111-111111111111", "Máy 01", "tokA")
dp.sess = [s1]; dp.act = s1
foc = []; dp.focus = lambda s=None: foc.append(s)
ok_send = dp.send_tool("rotate")
got = B.ipc_take(ipc, "to-tokA-")
ck("app → cửa sổ máy: send_tool ghi đúng 1 tin {'cmd':'tool','t':'tool','k':…} cho máy đang chọn rồi trả bàn phím về máy",
   ok_send and got == [{"cmd": "tool", "t": "tool", "k": "rotate"}] and foc == [s1], (got, foc))

class _Pg: pass
sys.modules.setdefault("pygame", _Pg())
def viewer(pc=False, real=False):
    v = object.__new__(B.Viewer); v.pc = pc; v.real = real; v.calls = []
    v._tool = lambda k, pg: v.calls.append(k)
    v._reload = lambda: v.calls.append("reload")
    v._audio_toggle = lambda: v.calls.append("mute")
    v._toggle_keep = lambda: v.calls.append("keep")
    return v
v = viewer()
r = [v._tool_ipc({"k": k}) for k in ("rotate", "shot", "reload", "mute", "keep", "tools", "xoa-het", "")]
ck("trình xem (Cloud Phone): làm đúng nút của thanh mình · reload = F5 · mute · keep · từ chối 'tools' / khoá lạ",
   r == [True, True, True, True, True, False, False, False] and v.calls == ["rotate", "shot", "reload", "mute", "keep"], (r, v.calls))
v = viewer(pc=True)
r = [v._tool_ipc({"k": k}) for k in ("win", "alttab", "taskmgr", "fps", "rotate", "home", "mute")]
ck("trình xem máy PC: chỉ nhận PC_TOOLS (không nhận nút Android)", r == [True, True, True, True, False, False, False] and v.calls == ["win", "alttab", "taskmgr", "fps"], (r, v.calls))
v = viewer(real=True)
r = [v._tool_ipc({"k": k}) for k in ("rotate", "winmini", "wintile", "swr", "shot", "win")]
ck("trình xem máy thật: nhận Xoay · Thu nhỏ tab · Sắp xếp tab · Dải máy · Chụp màn, từ chối phím Windows", r == [True, True, True, True, True, False], r)

class _Dock:
    def __init__(self, cmds): self.cmds = cmds; self.sent = []
    def sync(self): c, self.cmds = self.cmds, []; return c
    def send(self, cmd, **kw): self.sent.append(dict(kw, cmd=cmd))
v = viewer(); v.docked = True; v.vw = v.vh = 0; v.state = ("connected", "thẳng · UDP qua VPS"); v.stats = {"kbps": 3200, "ctl": "x"}
v.fps_show = 59.6; v.fps_t = time.time(); v.path = "UDP qua VPS"; v._ping_ui = lambda: 6
v.dock = _Dock([{"cmd": "tool", "t": "tool", "k": "shot"}])
dirty = v._dock_sync()
st = [m for m in v.dock.sent if m.get("cmd") == "stats"]
ck("_dock_sync: nhận tin 'tool' → làm nút + vẽ lại", dirty is True and v.calls == ["shot"], (dirty, v.calls))
ck("trình xem → app mỗi 1 giây: {'t':'stats', fps, mbps, ping} — KHÔNG gửi đường đi / UDP / số admin",
   len(st) == 1 and set(st[0]) == {"cmd", "t", "fps", "mbps", "ping"} and st[0]["t"] == "stats" and st[0]["fps"] == 59.6 and st[0]["mbps"] == 3.2
   and st[0]["ping"] == 6 and "UDP" not in json.dumps(st[0], ensure_ascii=False), st)
v._dock_sync(); ck("chưa đủ 1 giây → không gửi lại", len([m for m in v.dock.sent if m.get("cmd") == "stats"]) == 1)
v.state = ("connecting", "…"); v._vt_st = 0; v._dock_sync()
ck("chưa nối xong → không gửi số liệu", len([m for m in v.dock.sent if m.get("cmd") == "stats"]) == 1)

dp._vt_head = lambda s: None
dp._msg({"cmd": "stats", "tok": "tokA", "t": "stats", "fps": 60, "mbps": 3.2, "ping": 6})
ck("app nhận 'stats' → nhớ theo máy (s.stats + app._vt_stats[pid]) cho thanh thông tin / ô Đường truyền",
   s1.stats and s1.stats["fps"] == 60 and s1.stats["ping"] == 6 and dp.app._vt_stats.get(s1.pid) is s1.stats, (s1.stats, getattr(dp.app, "_vt_stats", None)))
it = {"os": "Android 12", "lvl": 0}
txt = B.vt_info_txt(it, {"fps": 59.6, "ping": 6, "mbps": 3.2})
ck("thanh thông tin: 'Android 12 · 6 ms · 60 FPS' (không đường đi / UDP)", txt == "Android 12 · 6 ms · 60 FPS" and "UDP" not in txt, txt)
ck("chưa có số liệu → chỉ hệ điều hành · không gì → 'Đang chạy'", B.vt_info_txt(it, None) == "Android 12" and B.vt_info_txt(None, None) == "Đang chạy")
hd = src(B.DockPanel._vt_head)
ck("_vt_head: tô màu hạn + '⏱ Hết hạn sau … · Gia hạn' khi ≤ 48 giờ, không đọc s.path / UDP",
   "vt_info_txt(" in hd and "Hết hạn sau" in hd and "Gia hạn" in hd and ".path" not in hd and "UDP" not in hd.replace("KHÔNG đường đi / UDP", ""))

# ========================================================================= 5
print("5. Tiếng Anh")
B.EN_UI = EN
try:
    en_txt = ([B.L(t[2], t[3]) for t in TL] + [B.L(g_[1], g_[2]) for g_ in B.VT_TOOL_GROUPS] + [B.vt_pname(p) + B.vt_psub(p) + B.vt_pdesc(p) for p in B.VT_PRODUCTS]
              + [B.vt_left_txt(3600, 2), B.vt_left_txt(5 * 86400), B.vt_left_txt(-1), B.vt_mark_txt(86400), B.vt_mark_txt(900), B.vt_info_txt(None, None)]
              + [B.L(*v_) for v_ in B.VT_SHORT.values()] + [b for _k, b in B.vt_keys()])
    bad = [x for x in en_txt if EN.has_vi(x)]
    ck(f"{len(en_txt)} chữ mới (công cụ · nhóm · sản phẩm · thời hạn · mốc nhắc · phím tắt) không còn tiếng Việt", not bad, bad)
    old = ["🎁 Máy dùng thử 24 giờ — hết giờ máy và dữ liệu tự xoá, không gia hạn được.", "🔄 Đang đổi Android: máy mới đang tạo, máy này vẫn dùng được tới lúc đó rồi tự xoá.",
           "⏳ Đang nâng cấp lên 8GB · 4 nhân…"]
    bad = [x for x in old if EN.has_vi(EN.tr(x))]
    ck("ghi chú thẻ máy cũ dùng lại trong thẻ bung vẫn được bluepc_en dịch", not bad, bad)
    ck("số ngày tiếng Anh đúng số ít / nhiều (1 day · 30 days) · nút tab hẹp dùng tên ngắn 'Virtual VPS'",
       B.vt_days(1) == "1 day" and B.vt_days(30) == "30 days" and [B.vt_ptab(p) for p in B.VT_PRODUCTS] == ["Cloud Phone", "GPU VPS", "Virtual VPS", "Real Phone"],
       (B.vt_days(1), [B.vt_ptab(p) for p in B.VT_PRODUCTS]))
finally:
    B.EN_UI = None

# ========================================================================= 6
print("6. Dùng giao diện cũ (ui_classic)")
ck("mặc định là giao diện mới · bật công tắc → giao diện cũ · tắt → mới", not B.vt_classic() and (B.prefs({"ui_classic": True}) and B.vt_classic())
   and (B.prefs({"ui_classic": False}) is not None and not B.vt_classic()))
sl = src(B.Launcher.show_list)
body = sl.split('"""', 2)[2]
ck("show_list: mới → _vt_show() · cũ → chạy tiếp mã cũ (đặt vt = None) — các dòng cũ bài kiểm khác ghim vẫn còn",
   body.lstrip().startswith("if not vt_classic(): return self._vt_show()\n        self.vt = None\n        tk = self.tk; self.clear(); self._list_sig = None")
   and 'lambda: RealOrderDlg(self), "primary"' in sl and "self.vm_slot = tk.Frame(page, bg=BG)" in sl, body[:200])
rn = src(B.Launcher.render)
ck("render: giao diện mới giao cho VtHome.render, cũ giữ nguyên", "if vt is not None and vt.alive(): return vt.render(rows)" in rn and "sig = self._rows_sig(rows)" in rn)
B.prefs({"ui_classic": True})
dq = object.__new__(B.DockPanel); dq.full = None; dq.list_off = False; dq.drawer = None
dq.frame = types.SimpleNamespace(winfo_manager=lambda: "pack"); dq.sess = [B._DockSess("p", "Máy", "t")]
dq._vt_head = lambda s: None
dq._vt_drawer_sync()
ck("giao diện cũ: KHÔNG tạo Ngăn kéo, lề ô máy y như cũ (2, 14)", dq.drawer is None and dq._padx() == (2, 14), (dq.drawer, dq._padx()))
class _W:
    def __init__(self, w=0): self.w = w; self.cfg = {}
    def winfo_width(self): return self.w
    def config(self, **k): self.cfg.update(k)
lb = object.__new__(B.DockPanel); lb.app = types.SimpleNamespace(tk=types.SimpleNamespace(px=lambda n: int(n)))
sl = types.SimpleNamespace(tile=_W(1), b_close=_W(), b_pop=_W(), lbl_long=None)
lb._vt_lbl(sl, True); lbl = [sl.b_close.cfg.get("text")]                     # giao diện cũ (đang bật): 1 máy → đủ chữ như trước
B.prefs({"ui_classic": False})
for w_, one in ((300, True), (500, True), (500, False), (1, True)):
    sl.tile.w = w_; lb._vt_lbl(sl, one); lbl.append(sl.b_close.cfg.get("text"))
ck("nút ô máy: 1 máy + ô ≥ 380 điểm → đủ chữ · ô hẹp (màn 1024 + Ngăn kéo) → gọn ⧉ ✕ (tên máy không bị cắt) · ≥ 2 máy → gọn · giao diện cũ như trước",
   lbl == ["✕  Đóng máy", "✕", "✕  Đóng máy", "✕", "✕  Đóng máy"] and sl.b_pop.cfg.get("text") == "⧉  Cửa sổ riêng", lbl)
hd = src(B.DockPanel._vt_head)
ck("thanh thông tin ô máy hẹp: hạn xuống dòng riêng (có khoảng đệm chống nhảy) · ô rất hẹp bỏ chữ 'Hết hạn sau'",
   "s.exp_l.pack(side=\"top\", anchor=\"w\")" in hd and "px(24) if nar else 0" in hd and "vt_text_w(s.exp_l, t)" in hd)
ck("🎨 Giao diện có công tắc 'Dùng giao diện cũ (danh sách thẻ như trước)' → ui_classic + vẽ lại màn chính",
   "Dùng giao diện cũ (danh sách thẻ như trước)" in src(B.LookDlg) and 'prefs({"ui_classic": bool(self.uv.get())})' in src(B.LookDlg) and "self.app.show_list()" in src(B.LookDlg))

# ========================================================================= 7
print("7. Chồng thẻ · làm mới không nháy")
ck("mức hạn: > 48h = 0 · ≤ 48h = 1 (VÀNG) · ≤ 24h = 2 (ĐỎ) · quá hạn = 2",
   [B.vt_level(x) for x in (172801, 172800, 90000, 86400, 3600, -60)] == [0, 1, 1, 2, 2, 2])
mk = lambda n, lvl, left, run: {"name": n, "lvl": lvl, "left": left, "run": run}
arr = [mk("tắt", 0, 900000, False), mk("chạy", 0, 900000, True), mk("vàng 40h", 1, 144000, True), mk("đỏ 2h", 2, 7200, True), mk("vàng 30h", 1, 108000, False),
       mk("đỏ quá hạn", 2, -100, False)]
ck("xếp ĐỎ → VÀNG (sắp hết trước) → đang chạy → còn lại", [x["name"] for x in B.vt_sort(arr)] == ["đỏ quá hạn", "đỏ 2h", "vàng 30h", "vàng 40h", "chạy", "tắt"],
   [x["name"] for x in B.vt_sort(arr)])
h = object.__new__(B.VtHome)
h.app = types.SimpleNamespace(prof={"role": "user"}); h.open_key = None; h.flt = "all"; h.q = ""
base = dict(key="cp:1", name="Máy 01", sub="Blue Pro", os="Android 12", cfg="8GB", st="Đang chạy", stc="#0e9f74", run=True, on=False, can_open=True, note=[],
            acts={"renew": True})
h.items = [dict(base, lvl=2, left=7200), dict(base, key="cp:2", lvl=0, left=900000)]
s0 = h._sig()
h.items[0]["left"] = 7199
ck("chữ ký không đổi khi chỉ đếm ngược (đếm từng giây cập nhật tại chỗ)", h._sig() == s0)
h.items[1]["st"] = "Đang tắt"
ck("trạng thái máy đổi → chữ ký đổi (dựng lại thẻ)", h._sig() != s0)
h.sig = h._sig(); sw = []; h._swap = lambda: sw.append(1)
h._stack()
ck("làm mới 20 giây mà dữ liệu không đổi → KHÔNG dựng lại khung thẻ (hết nháy)", sw == [])
ck("_swap dựng khung mới xong mới huỷ khung cũ trong cùng 1 lượt", "old.pack_forget(); old.destroy()" in src(B.VtHome._swap) and "self.inner = f" in src(B.VtHome._swap))

# ========================================================================= 8
print("8. Nhắc hạn #111")
ck("mốc: 48h · 36h · 24h · 18h · 12h · 6h · 3h · 1h · 15 phút", B.VT_MARKS == (172800, 129600, 86400, 64800, 43200, 21600, 10800, 3600, 900))
ck("mốc vừa qua: còn 47h → 48h · 20h → 24h · 30 phút → 1h · 10 phút → 15 phút · > 48h / hết hạn → không",
   [B.vt_mark(x) for x in (169200, 72000, 1800, 600, 172801, 0, -5)] == [172800, 86400, 3600, 900, None, None, None])
r = object.__new__(B.VtHome)
r.app = types.SimpleNamespace(root=None)
shown, fl = [], []
FW0 = B.flash_window
r._notice = lambda items, m, mixed=False: shown.append(([x["name"] for x in items], m, mixed))
B.flash_window = lambda root: fl.append(1) or True
exp1 = ISO(20 * 3600)
r.items = [dict(key="cp:1", name="Máy 02", exp=exp1, lvl_ok=True, acts={"renew": True}),
           dict(key="cp:2", name="Máy 03", exp=ISO(40 * 3600), lvl_ok=True, acts={"renew": True}),
           dict(key="cp:3", name="Máy chia sẻ", exp=ISO(3600), lvl_ok=True, acts={"renew": False}),
           dict(key="cp:4", name="Máy còn dài", exp=ISO(9 * 86400), lvl_ok=True, acts={"renew": True})]
t0 = time.time()
a1 = r._remind(now=t0)
ck("tới mốc → 1 hộp gộp các máy (bỏ máy không gia hạn được / còn dài) + nháy thanh tác vụ 1 lần",
   [x["name"] for x in a1] == ["Máy 02", "Máy 03"] and shown == [(["Máy 02", "Máy 03"], 86400, True)] and fl == [1], (shown, fl))
noti = B.prefs().get("exp_noti") or {}
ck("đã nhắc thì ghi settings.json exp_noti (máy|hạn|mốc)", {"cp:1|" + exp1 + "|86400"} <= set(noti), noti)
r._rm_t = 0; a2 = r._remind(now=t0 + 10)
ck("lần sau cùng mốc → KHÔNG nhắc lại (kể cả mở lại app — đọc settings.json)", a2 == [] and len(shown) == 1 and len(fl) == 1, (a2, shown))
r._rm_t = 0; a3 = r._remind(now=t0 + 2)
ck("gọi dày (< 5 giây) → bỏ qua", a3 == [] and len(shown) == 1)
r.items[0]["exp"] = ISO(30 * 60)
r._rm_t = 0; a4 = r._remind(now=t0 + 20)
ck("sang mốc mới (còn 30 phút → mốc 1h) → nhắc tiếp đúng máy đó", [x["name"] for x in a4] == ["Máy 02"] and shown[-1][1] == 3600 and len(fl) == 2, shown)
r.items[0]["exp"] = ISO(20 * 3600 + 7)
r._rm_t = 0; a5 = r._remind(now=t0 + 30)
ck("gia hạn xong (hạn mới) → các mốc tính lại từ đầu", [x["name"] for x in a5] == ["Máy 02"], a5)
ns = src(B.VtHome._notice)
ck("hộp nhắc KHÔNG chặn (không grab_set / wait) · có Gia hạn + Để sau · tự ẩn", "grab_set" not in ns and "wait_variable" not in ns and "Gia hạn" in ns
   and "Để sau" in ns and "after(180000" in ns)
fw = src(FW0)
ck("FlashWindowEx với FLASHW_ALL | FLASHW_TIMERNOFG", "FlashWindowEx" in fw and "0x3 | 0xC" in fw)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

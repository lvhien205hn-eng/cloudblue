# -*- coding: utf-8 -*-
"""02/01 · #173–#177 · App PC: thẻ công cụ « 🌍 Thay đổi IP máy » trong Công cụ (Cloud Phone + máy thật)
   và lối mở web cho máy PC (VPS GPU / VPS NVMe). Không mở cửa sổ Tk thật.
   02/01r7 · #180 nút « 🎮 Vào web Roblox » / « 🎲 Ngẫu nhiên » + dòng tổng · #181 bỏ hẳn công tắc « Rớt VPN thì ngắt mạng » (mục 6, 7).
   Chạy:  python .github/app-check/test_pc_iptool.py [thư mục pc-client] [play.html khác để so chữ]"""
import inspect, json, os, re, sys, tempfile, threading, time, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp(prefix="cb_iptool_")
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

PC_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY_PATH = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "blueroblox-site", "play.html")

sys.path.insert(0, PC_DIR)
import bluepc as B
import bluepc_en as EN

PLAY = open(PLAY_PATH, encoding="utf-8").read()
SRC = open(B.__file__, encoding="utf-8").read()
# 02/01r7 · #180: chữ mới có trên web từ web-3.101; nhánh còn giữ bản web cũ thì chỉ bỏ phần SO VỚI WEB của các chữ đó, phần của app vẫn kiểm đủ
_ver = re.search(r'const VER = "web-(\d+)\.(\d+)"', PLAY)
WEB_MOI = not _ver or tuple(map(int, _ver.groups())) >= (3, 101)
if not WEB_MOI: print(f"(!) play.html đang là web-{'.'.join(_ver.groups())}: chưa so được chữ của #180 / #181 với web, chỉ kiểm trong app")

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])


# ========================================================================= 1. Ẩn / hiện theo settings.data.vpn & vị trí thẻ
print("1. Ẩn / hiện theo settings.data.vpn & vị trí thẻ")
tab_keys = [k for k, _ in B.ToolsDlg.TABS]
ck("thẻ 'vpn' nằm ngay TRƯỚC thẻ 'proxy' trong ToolsDlg.TABS",
   "vpn" in tab_keys and "proxy" in tab_keys and tab_keys.index("vpn") == tab_keys.index("proxy") - 1, tab_keys)
ck("thẻ 'vpn' có tên « 🌍 Thay đổi IP máy »", dict(B.ToolsDlg.TABS).get("vpn") == "🌍 Thay đổi IP máy")
ck("máy thật (REAL_TABS) có thẻ 'vpn'", "vpn" in B.ToolsDlg.REAL_TABS, B.ToolsDlg.REAL_TABS)

TL = B.vt_tools()
tl_keys = [t[0] for t in TL]
ck("Ngăn kéo Công cụ có 'tab:vpn' (cp + real) và 'pc:vpn' (vps + vm) ngay trước 'tab:proxy'",
   "tab:vpn" in tl_keys and "pc:vpn" in tl_keys and tl_keys.index("tab:vpn") < tl_keys.index("tab:proxy")
   and set(TL[tl_keys.index("tab:vpn")][5]) == {"cp", "real"}
   and set(TL[tl_keys.index("pc:vpn")][5]) == {"vps", "vm"}, tl_keys)

pid_a = "11112222-3333-4444-5555-666677778888"
pid_b = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"
B.SITE["d"] = {}
ck("chưa đọc được settings (SITE['d'] rỗng) → hiện", B.vp_site_off(pid_a) is False)
B.SITE["d"] = {"web": "https://example.com"}
ck("không có khoá vpn → hiện", B.vp_site_off(pid_a) is False)
B.SITE["d"] = {"vpn": {"on": True}}
ck("vpn.on = true → hiện", B.vp_site_off(pid_a) is False)
B.SITE["d"] = {"vpn": {"on": False}}
ck("vpn.on = false, không có thu → ẩn", B.vp_site_off(pid_a) is True)
B.SITE["d"] = {"vpn": {"on": False, "thu": ["11112222", ""]}}
ck("vpn.on = false, mã máy khớp phần tử dài >= 8 trong thu → hiện", B.vp_site_off(pid_a) is False)
ck("vpn.on = false, mã máy KHÔNG khớp thu → ẩn", B.vp_site_off(pid_b) is True)
B.SITE["d"] = {"vpn": {"on": False, "thu": ["1111222"]}}
ck("vpn.on = false, phần tử trong thu ngắn hơn 8 ký tự → vẫn ẩn", B.vp_site_off(pid_a) is True)
B.SITE["d"] = {}


# ========================================================================= 2. Lời chữ trùng play.html + bảng VP_CC + tìm kiếm
print("2. Lời chữ trùng với blueroblox-site/play.html & bảng VP_CC")
m_cc = re.search(r"const VP_CC = \{([\s\S]*?)\};", PLAY)
play_cc = {c: (vi, en) for c, vi, en in re.findall(r'([A-Z]{2}):\["([^"]+)","([^"]+)"\]', m_cc.group(1) if m_cc else "")}
if not WEB_MOI: play_cc["GB"] = ("Anh", "United Kingdom")          # web-3.101 đổi « Vương quốc Anh » → « Anh »
ck(f"VP_CC trong bluepc.py đủ toàn bộ {len(play_cc)} mã của play.html và đúng từng cặp [Việt, Anh]",
   len(play_cc) >= 65 and set(B.VP_CC.keys()) == set(play_cc.keys())
   and all(tuple(B.VP_CC[k]) == play_cc[k] for k in play_cc),
   (len(B.VP_CC), len(play_cc), set(play_cc) ^ set(B.VP_CC)))
ck("mã lạ 'ZZ' → trả nguyên 'ZZ' (không lỗi)", B.vp_name("zz") == "ZZ" and B.vp_name("ZZ", "en") == "ZZ")
ck("vp_name trả đúng tên Việt / Anh (VP_CC ưu tiên + đủ 250 nước VP_ISO)",
   B.vp_name("JP", "vi") == "Nhật Bản" and B.vp_name("JP", "en") == "Japan"
   and B.vp_name("PY") == "Paraguay" and "Virgin" in B.vp_name("VG", "vi"))
ck("không còn ký tự '⟳' (U+27F3) trong bluepc.py", "\u27f3" not in SRC)

ck("dòng lưu ý cuối tiếng Việt trùng nguyên văn play.html", B.VP_NOTE_VI in PLAY or not WEB_MOI)
ck("dòng lưu ý cuối tiếng Anh trùng nguyên văn play.html", B.VP_NOTE_EN in PLAY or not WEB_MOI)
ck("dòng lưu ý cuối bắt đầu bằng « Miễn phí. » (không còn tên Roblox) + có câu « VPN rớt thì máy tự về mạng thường » (VI + EN), bảng tiếng Anh khớp",
   B.VP_NOTE_VI.startswith("Miễn phí. ")
   and "roblox" not in B.VP_NOTE_VI.lower()
   and " VPN rớt thì máy tự về mạng thường, không mất điều khiển. " in B.VP_NOTE_VI
   and B.VP_NOTE_EN.startswith("Free. ")
   and "roblox" not in B.VP_NOTE_EN.lower()
   and " If the VPN drops, the machine goes back to the normal network and you keep control of it. " in B.VP_NOTE_EN
   and EN.tr(B.VP_NOTE_VI) == B.VP_NOTE_EN and EN.tr(B.VP_NOTE_EN) == B.VP_NOTE_EN)
for vi, en in (
    ("🌍 THAY ĐỔI IP MÁY", "🌍 CHANGE DEVICE IP"),
    ("Chọn nước, máy đổi IP ngay và không mất kết nối", "Pick a country — the phone switches IP immediately without disconnecting"),
    ("Tự đổi IP", "Auto IP rotation"),
    ("Giữ nguyên", "Keep same"),
    ("Mỗi lần mở máy", "Every session"),
    ("Theo phút", "Every N min"),
    ("Đổi sau mỗi (phút)", "Change every (min)"),
    ("Tìm nước…", "Search country…"),
    ("⚡ Nhanh", "⚡ Fast"),
    ("🌐 Thêm nhiều nước (chậm hơn)", "🌐 More countries (slower)"),
    ("🔄 Đổi IP ngay", "🔄 Change IP now"),
    ("Tắt, dùng IP thường", "Turn off, use normal IP"),
    ("Máy đang dùng IP thường", "Using normal IP"),
    ("Công cụ đang tạm tắt", "This tool is temporarily disabled"),
    ("Công cụ đang khởi động", "The tool is starting"),
    ("Cứ chọn nước, máy sẽ tự nối.", "Pick a country, it will connect by itself."),
):
    ck(f"câu « {vi[:38]} » khớp play.html & bluepc_en",
       vi in PLAY and en in PLAY and vi in SRC and en in SRC and EN.tr(vi) == en, (EN.tr(vi), en))

# 02/01 · #180 · #183: chữ của 2 nút chọn nhanh, nhãn, lỗi hết máy
CHU_180 = {
    "XT": {"t": ("⭐ IP tốt nhất", "⭐ Best IP"), "d": ("Nhanh, mở được nhiều web", "Fast, opens the most sites"),
           "tag": ("⭐ tốt nhất", "⭐ best"), "conn": ("Đang tìm IP tốt nhất…", "Finding the best IP…"),
           "name": ("IP tốt nhất", "the best IP")},
    "XA": {"t": ("🎲 Ngẫu nhiên", "🎲 Random"), "d": ("Mỗi lần một nước khác", "A different country each time"),
           "tag": ("🎲 ngẫu nhiên", "🎲 random"), "conn": ("Đang nối một nước ngẫu nhiên…", "Connecting to a random country…"),
           "name": ("nước ngẫu nhiên", "a random country")}}
LOI_SP = (("Chưa tìm được IP phù hợp, thử lại sau ít phút.", "No suitable IP found yet. Try again in a few minutes."), ("Chưa nối được, thử lại giúp mình.", "Couldn't connect. Please try again."))
cap_180 = [c for m in CHU_180.values() for c in m.values()] + [*LOI_SP]
sai = [c for c in cap_180 if c[0] not in SRC or c[1] not in SRC or EN.tr(c[0]) != c[1] or EN.tr(c[1]) != c[1] or (WEB_MOI and (c[0] not in PLAY or c[1] not in PLAY))]
ck(f"#180/#183: {len(cap_180)} câu mới (nút, nhãn, đang nối, lỗi hết máy) đủ VI + EN, khớp bluepc_en" + (" và play.html" if WEB_MOI else ""), not sai, sai)
ck("#180/#183: XT / XR / XA không phải tên nước (vp_name trả rỗng), mã nước thường không có chữ của nút nhanh",
   all(B.vp_name(c, lg) == "" for c in ("XT", "XR", "xa", " XA ") for lg in (None, "vi", "en")) and not any(B.vp_spec_meta(c) for c in ("JP", "", None, "XX")))
ck("#180/#183: câu máy chủ gửi về (cả mới lẫn đời cũ) có bản tiếng Anh sạch, không dịch nửa vời và không còn chữ Roblox",
   all(EN.tr(c) != c and not EN.has_vi(EN.tr(c)) and "roblox" not in EN.tr(c).lower()
       for c in ("Đang tìm IP tốt nhất (~5–30 giây)…", "Đang tìm IP vào được web Roblox (~5–30 giây)…",
                 "Đang nối một nước ngẫu nhiên (~5–30 giây)…",
                 "Chưa tìm được IP phù hợp, thử lại sau ít phút.", "Chưa tìm được IP vào web Roblox, thử lại sau ít phút.",
                 "Chưa nối được, thử lại giúp mình.")))
ck("vp_fmt_cd định dạng m:ss và h:mm:ss như vpFmtCd",
   B.vp_fmt_cd(0) == "0:00" and B.vp_fmt_cd(65) == "1:05" and B.vp_fmt_cd(3661) == "1:01:01")
ck("vp_country_sub giống web (bỏ ms < 30, bỏ ms khi active, cộng vpn+tor ở nhóm chậm)",
   B.vp_country_sub({"loai": "nhanh", "vpn": 1, "tor": 44, "ms": 3}) == "1 IP"
   and B.vp_country_sub({"loai": "nhanh", "vpn": 23, "tor": 0, "ms": 85}, active=False) == "23 IP · ~85 ms"
   and B.vp_country_sub({"loai": "nhanh", "vpn": 23, "tor": 0, "ms": 85}, active=True) == "23 IP"
   and B.vp_country_sub({"loai": "cham", "vpn": 2, "tor": 0, "ms": 90}) == "2 IP"
   and B.vp_country_sub({"loai": "cham", "vpn": 0, "tor": 382}) == "382 IP")


# ========================================================================= 3. Dịch lỗi (VI + EN) khớp play.html
print("3. Dịch lỗi khớp play.html (cả tiếng Việt và tiếng Anh)")
ERR_CASES = [
    ("het_may", "", 0, None,
     "Nước này hiện tạm hết máy trống, hãy chọn nước khác hoặc thử lại sau ít phút.",
     "No servers are available in this country right now — pick another country or try again in a few minutes."),
    ("het_ip_moi", "", 0, None,
     "Nước này hiện chưa có IP khác, máy vẫn giữ IP hiện tại.",
     "No other IP is available in this country right now — keeping your current IP."),
    ("qua_gio", "", 0, None,
     "Kết nối quá lâu, hãy thử lại hoặc chọn nước khác.",
     "Connection timed out — try again or pick another country."),
    ("mang", "", 0, None,
     "Lỗi mạng trên máy chủ, thử lại sau vài giây.",
     "Server network error — try again in a few seconds."),
    ("nuoc_la", "", 0, None,
     "Nước này chưa được hỗ trợ.",
     "This country isn't supported."),
    ("", "forbidden", 403, None,
     "Chỉ chủ máy mới xem / đổi được IP của máy này.",
     "Only the phone's owner can view or change this phone's IP."),
    ("", "old", 409, {"old": True},
     "Máy chủ này chưa cập nhật, thử lại sau ít phút",
     "This server hasn't been updated yet, try again in a few minutes"),
]
orig_en = B.EN_UI
try:
    for ma, raw, st, dt, exp_vi, exp_en in ERR_CASES:
        B.EN_UI = None
        got_vi = B.vp_err_text(ma, raw, status=st, data=dt)
        B.EN_UI = EN
        got_en = B.vp_err_text(ma, raw, status=st, data=dt)
        ck(f"lỗi {ma or st}: khớp VI + EN của play.html",
           got_vi == exp_vi and got_en == exp_en and exp_vi in PLAY and exp_en in PLAY, (got_vi, got_en))
    for lg, en in ((0, None), (1, EN)):
        B.EN_UI = en
        got = [B.vp_err_text("het_may", "", chon=c) for c in ("XT", "XR", "xa", "JP", None)] + [B.vp_err_text("", c[0]) for c in LOI_SP] + [B.vp_err_text("", "Hết máy", chon="XR")]
        ck("#180/#183: ⭐ (XT/XR) / 🎲 hết máy có câu riêng, nước thường giữ câu cũ" + (" (EN)" if lg else ""),
           got == [LOI_SP[0][lg], LOI_SP[0][lg], LOI_SP[1][lg], ERR_CASES[0][4 + lg], ERR_CASES[0][4 + lg], LOI_SP[0][lg], LOI_SP[1][lg], LOI_SP[0][lg]], got)
finally:
    B.EN_UI = orig_en


# ========================================================================= 4. Gọi máy chủ, poll, dừng khi đóng/đổi thẻ/đổi máy, bỏ trả lời muộn, lưới 50 ô
print("4. Thân lệnh gửi, poll 5s/3s, dừng timer, bỏ trả lời muộn & không dựng lại lưới 50 ô")


class FakeWin:
    def __init__(self):
        self.seq = 0
        self.timers = {}
        self.cancelled = []
        self.clip = ""
    def after(self, ms, fn):
        self.seq += 1
        self.timers[self.seq] = (ms, fn)
        return self.seq
    def after_cancel(self, tid):
        self.cancelled.append(tid)
        self.timers.pop(tid, None)
    def clipboard_clear(self): self.clip = ""
    def clipboard_append(self, s): self.clip += str(s)


class FakeLbl:
    def __init__(self): self.text = ""; self.fg = None; self.cfg = 0
    def winfo_exists(self): return True
    def config(self, **kw):
        self.cfg += 1
        if "text" in kw: self.text = kw["text"]
        if "fg" in kw: self.fg = kw["fg"]


class FakeEnt:
    def __init__(self, v=""): self.v = v
    def get(self): return self.v


class FakeTileWidget:
    def __init__(self): self.cfg = 0; self.last = {}
    def config(self, **kw): self.cfg += 1; self.last.update(kw)


class FakeCp:
    def __init__(self):
        self.calls = []
        self.waits = []
        self.bao = []                                       # câu tiến độ máy chủ báo trong lúc chờ việc
        self.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False, "bat": True, "nuoc": []}
        self.post_resp = lambda body: {"job": "j1"}
        self.job_resp = lambda jid: "Đã đổi IP sang JP (203.0.113.10)."
    def json(self, method, path, body=None, timeout=60):
        self.calls.append((method, path, body))
        return self.get_resp(path) if method == "GET" else self.post_resp(body)
    def wait_job(self, jid, on_msg=None, limit=1800):
        self.waits.append(jid)
        for m in self.bao: on_msg(m)
        r = self.job_resp(jid)
        if isinstance(r, Exception): raise r
        return r


def make_dlg(pid=pid_a):
    d = object.__new__(B.ToolsDlg)
    d.alive = True
    d.p = {"id": pid, "name": "TestPhone"}
    d.tab = "vpn"
    d.loaded = set()
    d.jobs_on = set()
    d.win = FakeWin()
    d.cp = FakeCp()
    d.app = types.SimpleNamespace(ui=lambda fn: fn(), scrollers={}, show_login=lambda m: None)
    d.vp_pid = pid; d.vp_st = None; d.vp_nuoc = []; d.vp_err = None
    d.vp_busy = False; d.vp_loi_n = 0; d.vp_viec = 0; d.vp_pick_cc = ""; d.vp_xoay = "giu"; d.vp_phut = 15
    d.vp_touched = False; d.vp_poll_t = None; d.vp_cd_t = None; d.vp_gen = 0
    d.vp_tiles = {}; d._vp_grid_sig = None; d._vp_card_sig = None; d._vp_cd_lbl = FakeLbl()
    d.vp_chon_nhanh = []; d.vp_tong = 0; d.vp_that = False; d.vp_qtiles = {}; d._vp_quick_sig = None; d._vp_sum_txt = ""; d._vp_bo = set(); d.vp_quick = None; d.vp_sum = None
    d.vp_msg = FakeLbl(); d.vp_q_ent = FakeEnt("")
    d.vp_card = None; d.vp_lists = None; d.vp_xoay_btns = {}; d.vp_min_btns = {}; d.vp_mins_frm = None
    d.pages = {"vpn": types.SimpleNamespace(pack=lambda **k: None, pack_forget=lambda: None),
               "proxy": types.SimpleNamespace(pack=lambda **k: None, pack_forget=lambda: None)}
    d.c_tab = types.SimpleNamespace(paint=lambda: None)
    d._build_count = 0
    def fake_build(fast, slow):
        d._build_count += 1
        d.vp_tiles = {}
        for x in fast + slow:
            cc = str(x["cc"]).upper()
            d.vp_tiles[cc] = {"fr": FakeTileWidget(), "inn": FakeTileWidget(), "tx": FakeTileWidget(),
                              "nm": FakeTileWidget(), "sub_l": FakeTileWidget(), "st_l": FakeTileWidget(),
                              "sub": B.vp_country_sub(x, False), "state": None}
    d._vp_build_grid = fake_build
    return d


# Tạo 50 nước giả (10 nhanh + 40 chậm)
CODES_50 = list(B.VP_CC.keys())[:50]
NUOC_50 = [{"cc": c, "loai": "nhanh" if i < 10 else "cham", "vpn": 10 if i < 10 else 0,
            "tor": 0 if i < 10 else 50, "ms": 80 if i < 10 else 0} for i, c in enumerate(CODES_50)]

# Chạy luồng nền đồng bộ trong test bằng cách đợi thread hoàn tất
def run_sync(fn):
    before = set(threading.enumerate())
    fn()
    for _ in range(6):                                      # việc xong lại mở luồng đọc trạng thái → đợi tới khi hết luồng mới
        moi = [th for th in threading.enumerate() if th not in before and th.is_alive()]
        if not moi: break
        for th in moi: th.join(timeout=3.0)


d = make_dlg()
d.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False,
                              "bat": True, "dang_bat": False, "nuoc": NUOC_50}
run_sync(lambda: d.load_vpn(False))
b_after_load = d._build_count
ck("load_vpn(False) nạp danh sách tạm ngay rồi gọi GET 'vpn', thay bằng lưới 50 ô thật, hẹn poll 5000 ms",
   d.cp.calls[-1] == ("GET", "vpn", None) and b_after_load == 2 and d.vp_that is True and len(d.vp_tiles) == 50
   and d.vp_poll_t in d.win.timers and d.win.timers[d.vp_poll_t][0] == 5000,
   (d.cp.calls, d._build_count, d.vp_that, d.win.timers))

# Kích hoạt 3 lần poll 5s liên tiếp → phải gọi vpn?nuoc=0, KHÔNG dựng lại lưới, KHÔNG config lại ô nào!
for w in d.vp_tiles.values(): w["fr"].cfg = 0
for _ in range(3):
    tid = d.vp_poll_t
    _, tick_fn = d.win.timers.pop(tid)
    run_sync(tick_fn)
ck("poll 5s gọi GET 'vpn?nuoc=0', KHÔNG dựng lại lưới và 0 lần config lại 50 ô không đổi",
   all(c == ("GET", "vpn?nuoc=0", None) for c in d.cp.calls[-3:])
   and d._build_count == b_after_load and sum(w["fr"].cfg for w in d.vp_tiles.values()) == 0,
   (d.cp.calls[-3:], d._build_count, sum(w["fr"].cfg for w in d.vp_tiles.values())))

# Tìm nước không dấu + tên Anh + mã
d.vp_q_ent.v = "nhat"
ck("tìm không dấu 'nhat' ra Nhật Bản (JP)", [x["cc"] for x in d._vp_filtered()] == ["JP"])
d.vp_q_ent.v = "duc"
ck("tìm không dấu 'duc' ra Đức (DE)", [x["cc"] for x in d._vp_filtered()] == ["DE"])
d.vp_q_ent.v = "united"
ck("tìm tiếng Anh 'united' ra US và GB", {"US", "GB"} <= {x["cc"] for x in d._vp_filtered()})
d.vp_q_ent.v = "jp"
ck("tìm theo mã 'jp' ra JP", [x["cc"] for x in d._vp_filtered()] == ["JP"])
d.vp_q_ent.v = "kr"
ck("tìm theo mã 'kr' có KR (và khớp chuỗi con như web)", "KR" in [x["cc"] for x in d._vp_filtered()])
d.vp_nuoc = d.vp_nuoc + [{"cc": "PY", "loai": "cham", "vpn": 0, "tor": 2}, {"cc": "VG", "loai": "cham", "vpn": 0, "tor": 1}]
d.vp_q_ent.v = "paraguay"
ck("tìm tên nước mới 'paraguay' ra PY", [x["cc"] for x in d._vp_filtered()] == ["PY"])
d.vp_q_ent.v = "virgin"
ck("tìm tên nước mới 'virgin' ra VG", [x["cc"] for x in d._vp_filtered()] == ["VG"])
d.vp_nuoc = d.vp_nuoc[:-2]
d.vp_q_ent.v = ""

# Chưa bật VPN → đổi cài đặt KHÔNG gửi POST ngay, rồi bấm chọn nước JP → gửi POST do:'dat' kèm xoay/phut/ngat + chờ wait_job
d.cp.calls.clear()
d._vp_pick_xoay("phut"); d._vp_pick_phut(10)
ck("chưa bật VPN: chỉnh Tự đổi IP / phút chưa gửi POST (vp_touched=True)",
   d.cp.calls == [] and d.vp_touched is True, d.cp.calls)

d.cp.get_resp = lambda path: {"ok": True, "on": True, "cc": "JP", "ip": "203.0.113.10", "loai": "vpn", "ms": 80,
                              "trang": "dang", "xoay": "phut", "phut": 10, "ngat": False, "ke": int(time.time()) + 300, "bat": True}
run_sync(lambda: d.vp_do("dat", "JP"))
posts = [c[2] for c in d.cp.calls if c[0] == "POST"]
ck("bấm chọn nước JP gửi POST 'vpn' {do:'dat', cc:'JP', xoay:'phut', phut:10, ngat:False} và chờ wait_job('j1')",
   posts == [{"do": "dat", "cc": "JP", "xoay": "phut", "phut": 10, "ngat": False}]
   and d.cp.waits == ["j1"] and "Nhật Bản" in d.vp_msg.text and "203.0.113.10" in d.vp_msg.text,
   (posts, d.cp.waits, d.vp_msg.text))

# Chỉ đúng ô JP đổi trạng thái trong lưới 50 ô (không dựng lại lưới!)
ck("bật JP xong: không dựng lại lưới, chỉ ô JP có dấu ✓",
   d._build_count == b_after_load and d.vp_tiles["JP"]["st_l"].last.get("text") == "✓"
   and d.vp_tiles["KR"]["st_l"].last.get("text") == "",
   (d._build_count, d.vp_tiles["JP"]["st_l"].last, d.vp_tiles["KR"]["st_l"].last))

# Đang bật VPN → đổi sang 'phien' gửi ngay POST {do:'cai', ...}
d.cp.calls.clear()
d.cp.post_resp = lambda body: {"ok": True, "on": True, "cc": "JP", "xoay": body["xoay"], "phut": body["phut"], "ngat": body["ngat"], "ke": 0}
run_sync(lambda: d._vp_pick_xoay("phien"))
posts_cai = [c[2] for c in d.cp.calls if c[0] == "POST"]
ck("đang bật VPN: đổi Tự đổi IP gửi ngay POST {do:'cai', xoay:'phien', phut:10, ngat:False}",
   posts_cai == [{"do": "cai", "xoay": "phien", "phut": 10, "ngat": False}], posts_cai)

# Bấm Đổi IP ngay (do:'doi') và Tắt (do:'tat')
d.cp.calls.clear(); d.cp.waits.clear()
d.cp.post_resp = lambda body: {"job": "j2"}
d.cp.job_resp = lambda jid: "Đã đổi sang IP mới 198.51.100.7."
run_sync(lambda: d.vp_do("doi"))
ck("bấm Đổi IP ngay gửi POST {do:'doi'} + chờ wait_job",
   [c[2] for c in d.cp.calls if c[0] == "POST"] == [{"do": "doi"}] and d.cp.waits == ["j2"])

d.cp.calls.clear(); d.cp.waits.clear()
d.cp.post_resp = lambda body: {"job": "j3"}
d.cp.job_resp = lambda jid: "Đã tắt, máy dùng IP thường."
d.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "phien", "phut": 10, "ngat": True, "bat": True}
run_sync(lambda: d.vp_do("tat"))
ck("bấm Tắt gửi POST {do:'tat'} + chờ wait_job",
   [c[2] for c in d.cp.calls if c[0] == "POST"] == [{"do": "tat"}] and d.cp.waits == ["j3"])

# Lỗi het_may từ wait_job được dịch đúng lời web
d.cp.post_resp = lambda body: {"job": "j4"}
d.cp.job_resp = lambda jid: B.ApiError(0, "het_may", {"state": "error", "ma": "het_may", "msg": "Hết máy"})
run_sync(lambda: d.vp_do("dat", "TH"))
ck("wait_job trả lỗi ma='het_may' → hiện đúng lời dịch của web",
   "Nước này hiện tạm hết máy trống" in d.vp_msg.text, d.vp_msg.text)

# dang_bat: True → hỏi lại mỗi 2000 ms và lần poll tiếp theo gọi GET 'vpn' (không ?nuoc=0)
d.cp.calls.clear()
d.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "bat": True, "dang_bat": True}
run_sync(lambda: d.load_vpn(False))
tid_2s = d.vp_poll_t
ck("dang_bat=True → hẹn poll 2000 ms", tid_2s in d.win.timers and d.win.timers[tid_2s][0] == 2000, d.win.timers)
_, tick_2s = d.win.timers.pop(tid_2s)
run_sync(tick_2s)
ck("dang_bat=True → lượt poll kế gọi GET 'vpn' (để lấy danh sách nước khi sẵn sàng)",
   d.cp.calls[-1] == ("GET", "vpn", None), d.cp.calls[-2:])

# Dừng poll + countdown khi đổi thẻ, đóng cửa sổ, đổi máy
d.vp_st = {"ok": True, "on": True, "cc": "JP", "ke": int(time.time()) + 120, "bat": True}
d._vp_cd_start(); d._vp_poll_sched()
p_id, c_id = d.vp_poll_t, d.vp_cd_t
d.tab = "proxy"; d.loaded.add("proxy"); d._show_tab()
ck("đổi sang thẻ khác → after_cancel cả poll lẫn đếm ngược",
   p_id in d.win.cancelled and c_id in d.win.cancelled and d.vp_poll_t is None and d.vp_cd_t is None,
   (d.win.cancelled, d.vp_poll_t, d.vp_cd_t))

d.tab = "vpn"; d._vp_cd_start(); d._vp_poll_sched()
p_id2, c_id2 = d.vp_poll_t, d.vp_cd_t
d.vp_reset_phone(pid_b)
ck("đổi máy (vp_reset_phone) → after_cancel cả 2 timer & xoá trạng thái cũ",
   p_id2 in d.win.cancelled and c_id2 in d.win.cancelled and d.vp_st is None and d.vp_pid == pid_b)

d.p["id"] = pid_b; d.vp_st = {"ok": True, "on": True, "cc": "US", "ke": int(time.time()) + 60, "bat": True}
d._vp_cd_start(); d._vp_poll_sched()
p_id3, c_id3 = d.vp_poll_t, d.vp_cd_t
d._vp_stop_timers(); d.alive = False
ck("đóng cửa sổ → after_cancel cả 2 timer",
   p_id3 in d.win.cancelled and c_id3 in d.win.cancelled and d.vp_poll_t is None and d.vp_cd_t is None)
ck("ToolsDlg.close() có gọi self._vp_stop_timers()", "_vp_stop_timers()" in inspect.getsource(B.ToolsDlg.close))

# Trả lời muộn của máy cũ / gen cũ bị bỏ hoàn toàn
d2 = make_dlg(pid_b)
d2.vp_gen = 5
d2.vp_st = {"ok": True, "on": True, "cc": "US", "ip": "198.51.100.1"}
d2._vp_on_loaded(4, pid_b, False, {"ok": True, "on": True, "cc": "JP", "ip": "203.0.113.99"})
d2._vp_on_loaded(5, pid_a, False, {"ok": True, "on": True, "cc": "KR", "ip": "203.0.113.88"})
d2._vp_on_load_err(4, pid_b, B.ApiError(403, "denied"))
d2._vp_on_load_err(5, pid_a, B.ApiError(409, "old", {"old": True}))
ck("trả lời muộn (gen cũ hoặc mã máy cũ) bị bỏ hoàn toàn — không đè vp_st / vp_err, không hẹn poll",
   d2.vp_st["cc"] == "US" and d2.vp_err is None and d2.vp_poll_t is None, (d2.vp_st, d2.vp_err, d2.vp_poll_t))

# Copy IP vào clipboard
d2._vp_copy_ip("203.0.113.42")
ck("bấm IP sao chép vào clipboard", d2.win.clip == "203.0.113.42" and "203.0.113.42" in d2.vp_msg.text, (d2.win.clip, d2.vp_msg.text))


# ========================================================================= 4b. Chịu lỗi mạng tạm thời & đổi máy khi đang vp_busy
print("4b. Chịu lỗi mạng tạm thời (ApiError 0/408/429/5xx) & đổi máy khi đang vp_busy")


class FakeW:
    def __init__(self, *a, **kw):
        self.mapped = True
        self._ch = []
    def winfo_children(self): return list(self._ch)
    def winfo_ismapped(self): return self.mapped
    def pack(self, **kw): self.mapped = True; return self
    def pack_forget(self): self.mapped = False
    def config(self, **kw): pass
    def bind(self, *a, **kw): pass
    def destroy(self): pass


def attach_fake_card(dlg):
    dlg.vp_card = FakeW()
    dlg.vp_body = FakeW()
    dlg._vp_note_lbl = FakeW()
    dlg.app.tk = types.SimpleNamespace(Frame=FakeW, Label=FakeW)
    dlg.app.f_s = ("Segoe UI", 9)
    dlg.app.btn = lambda *a, **kw: FakeW()
    dlg.label = lambda *a, **kw: FakeW()
    dlg._wrap = lambda w: w


d3 = make_dlg(pid_a)
attach_fake_card(d3)
d3.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False,
                               "bat": True, "dang_bat": False, "nuoc": NUOC_50}
run_sync(lambda: d3.load_vpn(False))

# (1) Đang có trạng thái, 1 lần đọc hỏng ApiError(0) → vp_err vẫn None, có hẹn đọc lại
d3.win.timers.clear(); d3.vp_poll_t = None
d3.vp_gen += 1
d3._vp_on_load_err(d3.vp_gen, pid_a, B.ApiError(0, "network down"))
ck("(1) đang có trạng thái, 1 lần hỏng ApiError(0) → vp_err vẫn None, vp_loi_n=1, vẫn hẹn đọc lại 5000 ms",
   d3.vp_err is None and d3.vp_loi_n == 1 and d3.vp_body.mapped is True
   and d3.vp_poll_t in d3.win.timers and d3.win.timers[d3.vp_poll_t][0] == 5000,
   (d3.vp_err, d3.vp_loi_n, d3.win.timers))

# (2) 3 lần hỏng liên tiếp → vp_err có tam True, ẩn phần thân và vẫn hẹn đọc lại 10000 ms
d3.vp_gen += 1
d3._vp_on_load_err(d3.vp_gen, pid_a, B.ApiError(0, "network down 2"))
ok_2 = (d3.vp_err is None and d3.vp_loi_n == 2 and d3.vp_poll_t in d3.win.timers)
d3.vp_gen += 1
d3._vp_on_load_err(d3.vp_gen, pid_a, B.ApiError(502, "bad gateway"))
ck("(2) 3 lần hỏng liên tiếp → vp_err có tam=True, ẩn phần thân, vẫn hẹn đọc lại 10000 ms",
   ok_2 and isinstance(d3.vp_err, dict) and d3.vp_err.get("tam") is True and d3.vp_loi_n == 3
   and d3.vp_body.mapped is False
   and d3.vp_poll_t in d3.win.timers and d3.win.timers[d3.vp_poll_t][0] == 10000,
   (ok_2, d3.vp_err, d3.vp_loi_n, d3.vp_body.mapped, d3.win.timers))

# (3) Sau đó đọc được → vp_err None, vp_loi_n 0, phần thân hiện lại
d3.vp_gen += 1
d3._vp_on_loaded(d3.vp_gen, pid_a, True, {"ok": True, "on": False, "trang": "tat", "bat": True})
ck("(3) đọc lại được → vp_err None, vp_loi_n 0, phần thân hiện lại, hẹn 5000 ms",
   d3.vp_err is None and d3.vp_loi_n == 0 and d3.vp_body.mapped is True
   and d3.vp_poll_t in d3.win.timers and d3.win.timers[d3.vp_poll_t][0] == 5000,
   (d3.vp_err, d3.vp_loi_n, d3.vp_body.mapped, d3.win.timers))

# (4) Lỗi 403 → vp_err có tam False, KHÔNG hẹn đọc lại
d3._vp_poll_stop(); d3.win.timers.clear()
d3.vp_gen += 1
d3._vp_on_load_err(d3.vp_gen, pid_a, B.ApiError(403, "forbidden"))
ck("(4) lỗi 403 → vp_err (tam=False), KHÔNG hẹn đọc lại",
   isinstance(d3.vp_err, dict) and d3.vp_err.get("tam") is False and d3.vp_poll_t is None and not d3.win.timers,
   (d3.vp_err, d3.vp_poll_t, d3.win.timers))

# (5) Đang vp_busy mà vp_reset_phone sang máy khác → vp_busy False và done() của việc cũ không đụng việc mới
d4 = make_dlg(pid_a)
ev_started = threading.Event()
ev_release = threading.Event()
def slow_post(body):
    ev_started.set()
    ev_release.wait(timeout=3.0)
    return {"ok": True, "msg": "old"}
d4.cp.post_resp = slow_post
d4.vp_do("dat", "JP")
ev_started.wait(timeout=2.0)
was_busy = d4.vp_busy
d4.p["id"] = pid_b
d4.vp_reset_phone(pid_b)
reset_ok = (d4.vp_busy is False and d4.vp_loi_n == 0)
# Giả lập việc mới trên máy B (và thậm chí quay lại máy A) đang chạy vp_busy=True
d4.vp_busy = True
d4.vp_pick_cc = "US"
ev_release.set()
time.sleep(0.1)
ck("(5) đang vp_busy mà vp_reset_phone sang máy khác → vp_busy False và done() việc cũ không đụng việc mới",
   was_busy is True and reset_ok and d4.vp_busy is True and d4.vp_pick_cc == "US",
   (was_busy, reset_ok, d4.vp_busy, d4.vp_pick_cc))


# ========================================================================= 5. Máy PC thuê (VPS GPU / VPS NVMe) mở web đúng tham số P.wantVpn
print("5. Máy PC thuê (VPS GPU / VPS NVMe) mở web đúng tham số P.wantVpn")
ck("play.html nhận tham số ?vpn=1 cho P.wantVpn", 'Q.get("vpn") === "1"' in PLAY)
pc_url = B.vp_pc_url(pid_a)
ck("vp_pc_url trả đúng WEB + '/play.html?pc=<mã máy>&vpn=1'",
   pc_url == B.WEB.rstrip("/") + f"/play.html?pc={pid_a}&vpn=1", pc_url)
ck("vps_more và vm_more có dòng « 🌍 Thay đổi IP máy » mở webbrowser.open(vp_pc_url(pid))",
   "vp_pc_url(pid)" in inspect.getsource(B.vps_more) and "webbrowser.open(vp_pc_url(pid))" in inspect.getsource(B.vps_more)
   and "vp_pc_url(pid)" in inspect.getsource(B.vm_more) and "webbrowser.open(vp_pc_url(pid))" in inspect.getsource(B.vm_more))

opened = []
orig_open = B.webbrowser.open
try:
    B.webbrowser.open = lambda u: opened.append(u)
    dr = object.__new__(B.VtDrawer)
    dr.app = types.SimpleNamespace(vt=None)
    dr.dock = types.SimpleNamespace(_row=lambda pid: None)
    s_pc = types.SimpleNamespace(pid=pid_a, pc=True, name="PC 1")
    B.SITE["d"] = {}
    dr._app("pc_vpn", s_pc)
    B.SITE["d"] = {"vpn": {"on": False}}
    dr._app("pc_vpn", s_pc)
    ck("VtDrawer._app('pc_vpn') mở đúng URL khi bật, không mở khi settings.data.vpn.on=false",
       opened == [B.WEB.rstrip("/") + f"/play.html?pc={pid_a}&vpn=1"], opened)
finally:
    B.webbrowser.open = orig_open
    B.SITE["d"] = {}

# ========================================================================= 6. 02/01 · #180 · #183: nút chọn nhanh ⭐ IP tốt nhất · 🎲 Ngẫu nhiên, nhãn, dòng tổng
print("6. #180/#183: ⭐ IP tốt nhất · 🎲 Ngẫu nhiên, nhãn trên thẻ, dòng tổng")


class W:
    """Widget giả có cây cha con + thứ tự pack: chạy được _page_vpn THẬT rồi đọc « trên màn đang có chữ gì », không mở cửa sổ."""
    def __init__(self, master=None, **kw):
        self.m = master; self.kw = kw; self.ch = []; self.dat = []; self.ev = {}; self.cfg = 0; self.hien = False
        if isinstance(master, W): master.ch.append(self)
    def pack(self, **kw):
        ds = self.m.dat
        if self in ds: ds.remove(self)
        moc = kw.get("before") or kw.get("after")
        ds.insert(len(ds) if moc is None else ds.index(moc) + (1 if kw.get("after") else 0), self); self.hien = True; return self
    def grid(self, **kw):
        if self not in self.m.dat: self.m.dat.append(self)
        self.hien = True; return self
    def pack_forget(self):
        if self in self.m.dat: self.m.dat.remove(self)
        self.hien = False
    def destroy(self): self.pack_forget(); self.m.ch.remove(self)
    def winfo_ismapped(self): return self.hien
    def winfo_exists(self): return True
    def winfo_children(self): return list(self.ch)
    def grid_columnconfigure(self, *a, **kw): pass
    def place(self, **kw): pass
    def place_forget(self): pass
    def config(self, **kw): self.cfg += 1; self.kw.update(kw)
    def cget(self, k): return self.kw.get(k, "")
    __getitem__ = cget
    def bind(self, seq, fn, add=None): self.ev.setdefault(seq, []).append(fn)
    def ban(self, seq):
        for fn in self.ev.get(seq, []): fn(None)
    def get(self): return self.kw.get("go", "")
    def focus_set(self): pass


def het(w):
    """Mọi widget đang đặt trên màn, từ trên xuống."""
    out = [w]
    for c in w.dat: out += het(c)
    return out


def chu(w): return [x.kw["text"] for x in het(w) if x.kw.get("text")]


def make_page(pid=pid_a, lang=None):
    d = make_dlg(pid); del d._vp_build_grid
    B.EN_UI = lang
    d.app.tk = types.SimpleNamespace(Frame=W, Label=W, Entry=W)        # không có Checkbutton: còn dựng công tắc là hỏng ngay
    d.app.f_s, d.app.f_t = ("Segoe UI", 9), ("Segoe UI", 10)
    d.app.btn = lambda box, text, cmd, kind="", **kw: W(box, text=text, command=cmd, kind=kind)
    d.body = W(); d.pages = {"vpn": W(d.body), "proxy": W(d.body)}; d._vp_cd_lbl = None
    d._page_vpn()
    d.noi = []; goc = d.say
    d.say = lambda lbl, t, col=B.TXT: (d.noi.append(t), goc(lbl, t, col))      # nhớ mọi câu đã báo
    d.dung = 0; g0 = d._vp_build_grid
    def dem(f, c): d.dung += 1; g0(f, c)
    d._vp_build_grid = dem
    return d


def nap(d, j, no_list=False):
    d.vp_gen += 1; d._vp_on_loaded(d.vp_gen, d.vp_pid, no_list, j)


MA = re.compile(r"\bX[TRA]\b")
def lo_ma(d): return [t for t in chu(d.pages["vpn"]) + d.noi if MA.search(t)]


def nuoc_52():
    """52 nước mẫu (có thể còn trường rbx từ máy chủ đời cũ — app phải bỏ qua hoàn toàn)."""
    return [{"cc": c, "loai": "nhanh" if i < 10 else "cham", "vpn": 10 if i < 10 else 0, "tor": 0 if i < 10 else 50, "ms": 80 if i < 10 else 0,
             "rbx": -1 if c in ("JP", "BR") else 0 if c == "VN" else 1} for i, c in enumerate(list(B.VP_CC)[:52])]


TAT = {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False, "bat": True, "dang_bat": False}
MOI = {"chon_nhanh": ["XT", "XA"], "tong": 1894}
BAT = dict(TAT, on=True, trang="dang", cc="JP", ip="203.0.113.10", loai="vpn", ms=45)

try:
    # ---- máy chủ cũ: không có chon_nhanh / tong
    d = make_page(); nap(d, dict(TAT, nuoc=NUOC_50)); t_cu = chu(d.pages["vpn"])
    ck("máy chủ cũ (không có chon_nhanh / tong): không hiện nút nhanh hay dòng tổng, 50 nước vẫn đủ",
       not d.vp_quick.hien and not d.vp_sum.hien and d.vp_qtiles == {} and len(d.vp_tiles) == 50
       and not [t for t in t_cu if re.search(r"Roblox|nhiên|\d nước", t, re.I)], [t for t in t_cu if re.search(r"Roblox|nhiên|\d nước", t, re.I)])
    d.vp_q_ent.kw["go"] = "roblox"; d._vp_on_query()
    ck("gõ « roblox » không còn lọc đặc biệt → báo không tìm thấy", "Không tìm thấy nước phù hợp." in chu(d.vp_lists))

    # ---- máy chủ mới
    d = make_page(); nap(d, dict(TAT, nuoc=nuoc_52(), **MOI)); t = chu(d.pages["vpn"])
    vt = [t.index(x) for x in ("Máy đang dùng IP thường", "⭐ IP tốt nhất", "Nhanh, mở được nhiều web", "🎲 Ngẫu nhiên", "Mỗi lần một nước khác", "Tự đổi IP")]
    ck("2 nút nhanh nằm ngay dưới thẻ trạng thái, trước « Tự đổi IP »", vt == sorted(vt), vt)
    tong = "1.894 IP · 52 nước"
    ck("dòng tổng « 1.894 IP · 52 nước » (không còn câu gõ roblox) nằm trên danh sách nước",
       tong in t and t.index("Tự đổi IP") < t.index(tong) < t.index("⚡ Nhanh")
       and not any("roblox" in x.lower() for x in t), [x for x in t if " IP ·" in x][:3])
    ck("không còn dòng ghi chú « không vào web Roblox » dù máy chủ trả trường rbx=-1",
       not any("không vào web" in x.lower() or "roblox" in x.lower() for x in t))
    ck("không chỗ nào lộ chữ XT / XR / XA", not lo_ma(d), lo_ma(d))

    # ---- lượt hỏi 5 giây (?nuoc=0): không kèm tong / chon_nhanh → giữ nguyên, không dựng lại, không vẽ lại gì
    cu = [id(x) for x in het(d.vp_body)]; cfg0 = sum(x.cfg for q in d.vp_qtiles.values() for x in (q["fr"],) + q["ws"]) + sum(x["fr"].cfg for x in d.vp_tiles.values()) + d.vp_sum.cfg
    for _ in range(3): nap(d, dict(TAT), no_list=True)
    cfg1 = sum(x.cfg for q in d.vp_qtiles.values() for x in (q["fr"],) + q["ws"]) + sum(x["fr"].cfg for x in d.vp_tiles.values()) + d.vp_sum.cfg
    ck("3 lượt hỏi ?nuoc=0: nút nhanh + dòng tổng còn nguyên, không dựng lại và không vẽ lại thứ gì",
       cu == [id(x) for x in het(d.vp_body)] and cfg0 == cfg1 and d.dung == 1 and d.vp_tong == 1894, (d.dung, cfg0, cfg1))
    nap(d, dict(TAT, nuoc=nuoc_52(), **MOI)); d1 = d.dung
    nap(d, dict(TAT, nuoc=nuoc_52()[:-1], **MOI))
    ck("đọc lại cả danh sách y hệt → không dựng lại; đổi danh sách nước → dựng lại đúng 1 lần", d1 == 1 and d.dung == 2, (d1, d.dung))
    nap(d, dict(TAT, nuoc=nuoc_52(), chon_nhanh=["XQ", "xa", None, "XA", "XT"], tong="x"))
    ck("chon_nhanh có mã lạ / mã trùng → bỏ, giữ thứ tự máy chủ; tong hỏng → ẩn dòng tổng",
       list(d.vp_qtiles) == ["XA", "XT"] and not d.vp_sum.hien, (list(d.vp_qtiles), d.vp_sum.hien, d.vp_sum.kw.get("text")))
    nap(d, dict(TAT, nuoc=NUOC_50))
    ck("máy chủ thôi gửi chon_nhanh / tong → nút nhanh + dòng tổng biến mất", not d.vp_quick.hien and not d.vp_sum.hien and d.vp_qtiles == {})

    # ---- tìm
    d = make_page(); nap(d, dict(TAT, nuoc=nuoc_52(), **MOI))
    def tim(q): d.vp_q_ent.kw["go"] = q; return [x["cc"] for x in d._vp_filtered()]
    ck("gõ « roblox » → không có lọc đặc biệt (trả rỗng)", tim("roblox") == [] and tim(" Web Roblox ") == [], tim("roblox"))
    ck("gõ « vương quốc », « vuong quoc anh », « anh » đều ra GB", all("GB" in tim(q) for q in ("vương quốc", "vuong quoc anh", "anh")) and tim("vuong quoc anh") == ["GB"], tim("vuong quoc anh"))
    tim("")

    # ---- bấm nút nhanh
    for code, nut, dang, ten in (("XT", "⭐ IP tốt nhất", "Đang tìm IP tốt nhất…", "IP tốt nhất"), ("XA", "🎲 Ngẫu nhiên", "Đang nối một nước ngẫu nhiên…", "nước ngẫu nhiên")):
        d = make_page(); nap(d, dict(TAT, nuoc=nuoc_52(), **MOI)); giua = {}
        khac = "XA" if code == "XT" else "XT"
        def gui(body, d=d, giua=giua, code=code, khac=khac):
            q, k = d.vp_qtiles[code], d.vp_qtiles[khac]
            k["fr"].ban("<Enter>")
            giua.update(quay=q["st_l"].kw["text"], khoa=k["fr"].kw["cursor"], nen=k["fr"].kw["bg"]); k["fr"].ban("<Leave>")
            d._vp_tile_click(khac)                          # bấm nút khác lúc đang đổi → bỏ qua
            return {"job": "j9"}
        d.cp.post_resp = gui; d.cp.bao = [dang[:-1] + " (~5–30 giây)…"]
        d.cp.job_resp = lambda jid: "Đã đổi sang IP Nhật Bản · 45 ms 203.0.113.10"
        d.cp.get_resp = lambda path, code=code: dict(BAT, chon=code)
        nhan = [x for x in het(d.vp_quick) if x.kw.get("text") == nut][0]
        run_sync(lambda: nhan.ban("<Button-1>"))
        gui_di = [c[2] for c in d.cp.calls if c[0] == "POST"]
        ck(f"bấm « {nut} » → gửi đúng 1 lệnh dat cc={code}, ngat:False", gui_di == [{"do": "dat", "cc": code, "xoay": "giu", "phut": 15, "ngat": False}], gui_di)
        ck(f"« {nut} » đang đổi: ô bấm hiện ⏳, nút kia khoá và rê chuột không sáng", giua == {"quay": "⏳", "khoa": "arrow", "nen": B.CARD}, giua)
        ck(f"« {nut} » câu báo: « {dang[:24]}… » rồi câu của máy chủ có tên nước thật",
           d.noi[0] == dang and d.noi[-1].startswith("✓ Đã đổi sang IP Nhật Bản · 45 ms"), d.noi)
        q, k = d.vp_qtiles[code], d.vp_qtiles[khac]; the = chu(d.vp_card)
        ck(f"« {nut} » xong: nút viền xanh + ✓, nút kia không; thẻ ghi nước thật Nhật Bản + nhãn « {CHU_180[code]['tag'][0]} »",
           q["st_l"].kw["text"] == "✓" and q["fr"].kw["highlightbackground"] == B.SEL_RING and q["fr"].kw["highlightthickness"] == 2
           and k["st_l"].kw["text"] == "" and k["fr"].kw["highlightbackground"] == B.LINE and k["fr"].kw["cursor"] == "hand2"
           and the[:3] == ["JP", "Nhật Bản", CHU_180[code]["tag"][0]] and "Nhanh" in the and d.vp_tiles["JP"]["st_l"].kw["text"] == "✓", the)
        ck(f"« {nut} » không lộ mã ở thẻ, nút, câu báo", not lo_ma(d), lo_ma(d))

    # ---- rê chuột: sáng lên, rời ra thì về cũ, kể cả nút đang dùng
    d = make_page(); nap(d, dict(BAT, chon="XT", nuoc=nuoc_52(), **MOI)); doi = []
    for code in ("XT", "XA"):
        q = d.vp_qtiles[code]; truoc = (q["fr"].kw["bg"], q["fr"].kw["highlightbackground"])
        for w in (q["fr"],) + q["ws"]:
            w.ban("<Enter>"); sang = (q["fr"].kw["bg"], q["fr"].kw["highlightbackground"]); cung = all(x.kw["bg"] == sang[0] for x in q["ws"])
            w.ban("<Leave>"); doi.append(sang[0] != truoc[0] and sang[1] != truoc[1] and cung and (q["fr"].kw["bg"], q["fr"].kw["highlightbackground"]) == truoc)
    ck("rê chuột vào bất kỳ chỗ nào của 2 nút → cả nút sáng lên, rời ra thì về cũ", len(doi) == 12 and all(doi), doi)

    # ---- thẻ trạng thái: mọi trạng thái × có / chưa có nước thật × VI / EN
    loi = []
    for lang, lg in ((None, 0), (EN, 1)):
        for code, ic in (("XT", "⭐"), ("XR", "⭐"), ("XA", "🎲")):
            m = CHU_180[B.vp_ma(code)]; ten_nut = m["t"][lg].split(" ", 1)[1]; nhat = ("Nhật Bản", "Japan")[lg]
            for st, muon in (
                (dict(BAT, trang="noi", cc="", ip="", loai="", chon=code), [ic, "⏳ " + m["conn"][lg]]),
                (dict(BAT, trang="noi", cc=code, ip="", loai=""), [ic, "⏳ " + m["conn"][lg]]),            # máy chủ lỡ trả mã đặc biệt ở cc
                (dict(BAT, trang="noi", ip="", loai="", chon=code), ["JP", "⏳ " + ("Đang nối ", "Connecting to ")[lg] + nhat + "…", m["tag"][lg]]),
                (dict(BAT, trang="loi", cc="", ip="", loai="", ma="qua_gio", chon=code), [ic, ten_nut, m["tag"][lg]]),
                (dict(BAT, trang="loi", ip="", ma="qua_gio", chon=code), ["JP", nhat, ("Nhanh", "Fast")[lg], m["tag"][lg]]),
                (dict(BAT, chon=code), ["JP", nhat, m["tag"][lg], "203.0.113.10", "45 ms", ("Nhanh", "Fast")[lg]]),
                (dict(BAT), ["JP", nhat, "203.0.113.10", "45 ms", ("Nhanh", "Fast")[lg]]),                # nước thường: không có nhãn
            ):
                d = make_page(lang=lang); nap(d, dict(st, nuoc=nuoc_52(), **MOI)); co = chu(d.vp_card)
                if co[:len(muon)] != muon or lo_ma(d): loi.append((lg, code, st["trang"], co[:6], lo_ma(d)))
    B.EN_UI = None
    ck("thẻ trạng thái đúng chữ ở 42 trường hợp (XT/XR/XA, đang nối / lỗi / đã nối, VI + EN), không lộ XT / XR / XA", not loi, loi[:3])

    d = make_page(lang=EN); nap(d, dict(TAT, nuoc=nuoc_52(), **MOI)); t = chu(d.pages["vpn"])
    ck("tiếng Anh: nút, dòng tổng « 1,894 IPs · 52 countries », không còn chữ Roblox",
       all(x in t for x in ("⭐ Best IP", "Fast, opens the most sites", "🎲 Random", "A different country each time",
                            "1,894 IPs · 52 countries"))
       and not any("roblox" in x.lower() for x in t)
       and not any(EN.has_vi(x) for x in t if x != "Côte d’Ivoire"),
       [x for x in t if EN.has_vi(x) or "roblox" in x.lower()][:5])
    B.EN_UI = None

    # ---- lưu « Tự đổi IP » khi đang dùng ⭐
    d = make_page(); nap(d, dict(BAT, chon="XT", nuoc=nuoc_52(), **MOI))
    d.cp.post_resp = lambda body: {"ok": True, "on": True, "xoay": body["xoay"], "phut": body["phut"], "ngat": False, "bat": True}      # máy thật trả gọn, không có cc / chon
    run_sync(lambda: d._vp_pick_xoay("phien")); giu = d.vp_st.get("chon")
    d.cp.post_resp = lambda body: dict(BAT, xoay=body["xoay"])                                                                           # trạng thái đủ, không có chon
    run_sync(lambda: d._vp_pick_xoay("giu"))
    ck("lưu cài đặt: trả lời gọn → giữ nhãn ⭐; trạng thái đủ mà không có chon → bỏ nhãn + ✓", giu == "XT" and "chon" not in d.vp_st
       and d.vp_qtiles["XT"]["st_l"].kw["text"] == "" and CHU_180["XT"]["tag"][0] not in chu(d.vp_card), (giu, d.vp_st))
    d.vp_reset_phone(pid_b)
    ck("đổi sang máy khác → quên nút nhanh + tổng số IP của máy cũ", d.vp_chon_nhanh == [] and d.vp_tong == 0 and d.vp_that is False)
finally:
    B.EN_UI = orig_en


# ========================================================================= 7. 02/01r7 · #181: bỏ hẳn công tắc « Rớt VPN thì ngắt mạng »
print("7. #181: không còn công tắc ngắt mạng, luôn gửi ngat:false, tự gỡ chế độ cũ")
EN_SRC = open(EN.__file__, encoding="utf-8").read()
con = [x for x in ("vp_ngat", "_vp_on_ngat", "Rớt VPN thì ngắt mạng", "Block Internet if VPN drops", "không lộ IP thật", "máy tự dùng mạng thường, không mất mạng") if x in SRC or x in EN_SRC]
ck("mã nguồn + bảng tiếng Anh không còn dấu vết công tắc", not con, con)
ck("mọi lệnh gửi trong ToolsDlg đều ghi « \"ngat\": False »", len(re.findall(r'"ngat": False', inspect.getsource(B.ToolsDlg))) == 3
   and set(re.findall(r'"ngat":\s*([^,}]+)', inspect.getsource(B.ToolsDlg))) == {"False"}, re.findall(r'"ngat":\s*([^,}]+)', inspect.getsource(B.ToolsDlg)))

NGAT = dict(BAT, xoay="phut", phut=30, ngat=True, nuoc=NUOC_50)
d = make_page(); cua, vao = threading.Event(), threading.Event()
def cham(body): vao.set(); cua.wait(3.0); return {"ok": True}
d.cp.post_resp = cham
t0 = time.time(); nap(d, NGAT); mat = time.time() - t0
ck("máy chủ cũ báo ngat=true → lặng lẽ gửi « cai » ngat:False ở luồng nền, giữ nguyên kiểu tự đổi IP, không chặn giao diện",
   vao.wait(2.0) and mat < 1.0 and [c for c in d.cp.calls if c[0] == "POST"] == [("POST", "vpn", {"do": "cai", "xoay": "phut", "phut": 30, "ngat": False})]
   and d.vp_busy is False and not d.noi, (mat, d.cp.calls, d.vp_busy, d.noi))
cua.set()
for _ in range(3): run_sync(lambda: nap(d, dict(NGAT), no_list=True))
ck("các lượt đọc sau vẫn báo ngat=true → không gửi lại (1 lần / máy / lượt mở trang)", len([c for c in d.cp.calls if c[0] == "POST"]) == 1, d.cp.calls)
d.p["id"] = pid_b; d.vp_reset_phone(pid_b); run_sync(lambda: nap(d, NGAT))
ck("đổi sang máy khác cũng đang ngat=true → gửi cho máy đó 1 lần", len([c for c in d.cp.calls if c[0] == "POST"]) == 2, d.cp.calls)

d = make_page(); d.vp_busy = True; run_sync(lambda: nap(d, NGAT)); ban = len(d.cp.calls)
d.vp_busy = False; run_sync(lambda: nap(d, NGAT))
ck("đang đổi IP thì chưa gửi, xong việc mới gửi", ban == 0 and len([c for c in d.cp.calls if c[0] == "POST"]) == 1, (ban, d.cp.calls))
d = make_page(); run_sync(lambda: (nap(d, dict(TAT, ngat=True, nuoc=NUOC_50)), nap(d, dict(BAT, nuoc=NUOC_50)), nap(d, dict(BAT, ngat=None)), nap(d, dict(BAT, ngat="true"))))
ck("VPN đang tắt, hoặc ngat không phải true → không gửi gì", d.cp.calls == [], d.cp.calls)
d = make_page()
def hong(body): raise B.ApiError(409, "Đang xử lý đổi IP / proxy cho máy này, đợi vài giây.")
d.cp.post_resp = hong; run_sync(lambda: nap(d, NGAT))
ck("gửi hỏng → im lặng, không hiện lỗi, trang vẫn chạy tiếp", not d.noi and d.vp_err is None and d.vp_poll_t is not None, (d.noi, d.vp_err))


# ========================================================================= 8. #183 + #184: bỏ chữ Roblox, danh sách có sẵn + lưu/đọc, dang_bat không khoá, XT == XR
print("8. #183 + #184: không còn Roblox, danh sách có sẵn + lưu/đọc lại, dang_bat không khoá, XT == XR")

# (a) Không còn chữ Roblox trong chuỗi hiện cho khách (hộp IP + hướng dẫn trong bluepc.py, và bảng dịch bluepc_en.py)
vpn_src = "\n".join(inspect.getsource(fn) for fn in (
    B.vp_ma, B.vp_spec_meta, B.vp_sach, B.vp_ds_doc, B.vp_ds_ghi, B.vp_ds_tam, B.vp_err_text,
    B.ToolsDlg._page_vpn, B.ToolsDlg._vp_paint_card, B.ToolsDlg._vp_render_quick, B.ToolsDlg._vp_render_sum,
    B.ToolsDlg._vp_filtered, B.ToolsDlg._vp_build_grid, B.ToolsDlg._vp_sync_list, B.ToolsDlg._vp_render_list,
    B.ToolsDlg.load_vpn, B.ToolsDlg._vp_on_loaded, B.ToolsDlg.vp_do, B.ToolsDlg._page_screen,
))
ck("(a) bluepc.py phần hộp IP + hướng dẫn _page_screen không còn chữ Roblox",
   "roblox" not in vpn_src.lower() and "roblox" not in B.VP_NOTE_VI.lower() and "roblox" not in B.VP_NOTE_EN.lower()
   and not any("roblox" in s.lower() for pair in B.VP_LOI_SP.values() for s in pair))
en_bad_dict = [(k, v) for k, v in EN.EXACT.items() if "roblox" in k.lower() or "roblox" in str(v).lower()]
en_bad_srv = [r for r in EN.SRV_R if "roblox" in str(r[1]).lower()]
ck("(a) bluepc_en.py: bảng dịch EXACT không còn Roblox và bản dịch đích SRV_R không còn Roblox",
   not en_bad_dict and not en_bad_srv, (en_bad_dict[:3], en_bad_srv[:3]))
ck("(a) vp_sach làm sạch câu máy chủ đời cũ (VI + EN)",
   B.vp_sach("Đã đổi sang IP Nhật Bản · 45 ms (vào được web Roblox)") == "Đã đổi sang IP Nhật Bản · 45 ms"
   and B.vp_sach("Đang tìm IP vào được web Roblox (~5–30 giây)…") == "Đang tìm IP tốt nhất (~5–30 giây)…"
   and B.vp_sach("Chưa tìm được IP vào web Roblox, thử lại sau ít phút.") == "Chưa tìm được IP phù hợp, thử lại sau ít phút."
   and "roblox" not in EN.tr(B.vp_sach("Đang tìm IP vào được web Roblox (~5–30 giây)…")).lower())

# (b) Danh sách có sẵn + lưu / đọc lại trong settings.json (khoá vp_ds)
try:
    with open(B.PREFS, "w", encoding="utf-8") as _f: json.dump({"lang": "vi"}, _f)
    B._vp_ds_luu_t[0] = 0.0
    nuoc_mam, tong_mam, chon_mam = B.vp_ds_tam()
    ck("(b) chưa từng lưu → lấy danh sách có sẵn (JP/KR/TH nhanh + 21 nước chậm, chon=['XR','XA'], tong=0)",
       [x["cc"] for x in nuoc_mam if x["loai"] == "nhanh"] == ["JP", "KR", "TH"]
       and len([x for x in nuoc_mam if x["loai"] == "cham"]) == 21
       and chon_mam == ["XR", "XA"] and tong_mam == 0, (len(nuoc_mam), chon_mam, tong_mam))
    d_open = make_page()
    ck("(b) mở hộp là có danh sách nước + nút nhanh NGAY (trước khi máy chủ trả lời), thẻ vẫn « Đang đọc… »",
       len(d_open.vp_tiles) == 24 and d_open.vp_quick.hien and not d_open.vp_sum.hien
       and "⏳ Đang đọc…" in chu(d_open.vp_card), (len(d_open.vp_tiles), chu(d_open.vp_card)))
    # Máy chủ trả danh sách rỗng (đang khởi động) → giữ danh sách tạm, không xoá trắng
    nap(d_open, dict(TAT, dang_bat=True, nuoc=[]))
    ck("(b) máy chủ trả danh sách rỗng → giữ nguyên danh sách tạm (24 nước), không xoá trắng",
       len(d_open.vp_tiles) == 24 and d_open.vp_that is False, len(d_open.vp_tiles))
    # Máy chủ trả danh sách thật → lưu vào settings.json (vp_ds) và đọc lại được
    B._vp_ds_luu_t[0] = 0.0
    nap(d_open, dict(TAT, nuoc=nuoc_52(), chon_nhanh=["XT", "XA"], tong=2063))
    saved = B.prefs().get("vp_ds")
    ck("(b) máy chủ trả danh sách thật → lưu khoá 'vp_ds' vào settings.json và đọc lại đúng",
       isinstance(saved, dict) and saved.get("tong") == 2063 and saved.get("chon") == ["XT", "XA"]
       and len(saved.get("nuoc") or []) == 52 and B.vp_ds_doc() is not None, saved and list(saved.keys()))
    # Ghi tối đa 1 lần / phút
    ok_fast = B.vp_ds_ghi(NUOC_50, 999, ["XA"], now=B._vp_ds_luu_t[0] + 10)
    ok_later = B.vp_ds_ghi(NUOC_50, 999, ["XA"], now=B._vp_ds_luu_t[0] + 61)
    ck("(b) giới hạn ghi tối đa 1 lần / phút", ok_fast is False and ok_later is True, (ok_fast, ok_later))
    # Quá 14 ngày → hết hạn, quay về danh sách có sẵn
    ck("(b) dữ liệu lưu quá 14 ngày → hết hạn, trả về danh sách có sẵn",
       B.vp_ds_doc(now=B._vp_ds_luu_t[0] + 15 * 86400) is None)
    # File hỏng → bỏ qua lỗi, không treo
    with open(B.PREFS, "w", encoding="utf-8") as _f: _f.write("{broken json")
    nuoc_fb, tong_fb, chon_fb = B.vp_ds_tam()
    ck("(b) file settings.json hỏng → bỏ qua lỗi, trả danh sách có sẵn",
       len(nuoc_fb) == 24 and tong_fb == 0 and chon_fb == ["XR", "XA"])
finally:
    with open(B.PREFS, "w", encoding="utf-8") as _f: json.dump({"lang": "vi"}, _f)

# (c) dang_bat không khoá nút, không ẩn thân hộp
d_db = make_page()
nap(d_db, dict(TAT, dang_bat=True, nuoc=[]))
t_db = chu(d_db.vp_card)
ck("(c) dang_bat=True (khi chưa bật): hiện « Công cụ đang khởi động » + « Cứ chọn nước, máy sẽ tự nối. », không khoá nút, không ẩn thân hộp",
   "⏳ Công cụ đang khởi động" in t_db and "Cứ chọn nước, máy sẽ tự nối." in t_db
   and d_db._vp_ctrl_disabled() is False and d_db.vp_body.hien is True, (t_db, d_db._vp_ctrl_disabled(), d_db.vp_body.hien))
d_db.cp.post_resp = lambda body: {"job": "j_db"}
d_db.cp.job_resp = lambda jid: "Đã đổi sang IP Nhật Bản · 45 ms 203.0.113.10"
d_db.cp.get_resp = lambda path: dict(BAT, nuoc=nuoc_52())
run_sync(lambda: d_db._vp_tile_click("JP"))
ck("(c) dang_bat=True vẫn bấm chọn nước JP gửi POST bình thường",
   any(c[0] == "POST" and c[2].get("cc") == "JP" for c in d_db.cp.calls), d_db.cp.calls)

# (d) XT và XR cùng một kiểu chữ, so sánh bằng nhau nhưng gửi đúng mã máy chủ đưa
try:
    B.EN_UI = None
    m_xt_vi, m_xr_vi = B.vp_spec_meta("XT"), B.vp_spec_meta("XR")
    B.EN_UI = EN
    m_xt_en, m_xr_en = B.vp_spec_meta("XT"), B.vp_spec_meta("XR")
    B.EN_UI = None
    ck("(d) XT và XR cùng 1 kiểu chữ (cả VI lẫn EN)",
       m_xt_vi == m_xr_vi and m_xt_en == m_xr_en and m_xt_vi["t"] == "⭐ IP tốt nhất" and m_xt_en["t"] == "⭐ Best IP",
       (m_xt_vi, m_xr_vi, m_xt_en, m_xr_en))
    # Nút là XT nhưng máy chủ báo chon='XR' → dấu ✓ vẫn hiện đúng trên nút XT
    d_eq = make_page()
    nap(d_eq, dict(BAT, chon="XR", chon_nhanh=["XT", "XA"], nuoc=nuoc_52(), tong=1894))
    ck("(d) nút chon_nhanh=['XT','XA'] mà trạng thái chon='XR' → nút XT vẫn có ✓",
       d_eq.vp_qtiles["XT"]["st_l"].kw["text"] == "✓", d_eq.vp_qtiles["XT"]["st_l"].kw)
    # Máy chủ cũ đưa chon_nhanh=['XR','XA'] → bấm nút gửi đúng 'XR'
    d_old = make_page()
    nap(d_old, dict(TAT, chon_nhanh=["XR", "XA"], nuoc=nuoc_52(), tong=1894))
    d_old.cp.post_resp = lambda body: {"ok": True, "msg": "Đã đổi sang IP Nhật Bản · 45 ms (vào được web Roblox)"}
    d_old.cp.get_resp = lambda path: dict(BAT, chon="XR", chon_nhanh=["XR", "XA"], nuoc=nuoc_52(), tong=1894)
    run_sync(lambda: d_old._vp_tile_click("XR"))
    posts_old = [c[2] for c in d_old.cp.calls if c[0] == "POST"]
    ck("(d) chon_nhanh=['XR','XA'] → bấm gửi đúng cc='XR' và làm sạch câu máy chủ đời cũ",
       posts_old == [{"do": "dat", "cc": "XR", "xoay": "giu", "phut": 15, "ngat": False}]
       and not any("roblox" in s.lower() for s in d_old.noi), (posts_old, d_old.noi))
finally:
    B.EN_UI = orig_en

# ========================================================================= 9. Cuộn về đầu trang trong vp_do() khi trang đang cuộn xuống
print("9. Cuộn về đầu trang trong vp_do() khi trang đang cuộn xuống")
vp_do_src = inspect.getsource(B.ToolsDlg.vp_do)
ck("vp_do() lấy canvas từ app.scrollers.get(str(self.win)) và gọi yview_moveto(0)",
   "app.scrollers.get(str(self.win))" in vp_do_src and "yview_moveto(0)" in vp_do_src)


class FakeCanvas:
    def __init__(self, top=0.0):
        self.top = float(top)
        self.moves = []
    def yview(self):
        return (self.top, min(1.0, self.top + 0.5))
    def yview_moveto(self, v):
        self.moves.append(float(v))
        self.top = float(v)


d_sc = make_page()
nap(d_sc, dict(TAT, nuoc=nuoc_52(), **MOI))
cv_sc = FakeCanvas(top=0.45)
d_sc.app.scrollers[str(d_sc.win)] = cv_sc
seen_mid = {}
def post_check_scroll(body):
    seen_mid["top"] = cv_sc.top
    seen_mid["moves"] = list(cv_sc.moves)
    seen_mid["msg"] = d_sc.vp_msg.kw.get("text", "")
    return {"ok": True, "msg": "Đã đổi sang IP Nhật Bản 203.0.113.10"}
d_sc.cp.post_resp = post_check_scroll
d_sc.cp.get_resp = lambda path: dict(BAT, nuoc=nuoc_52(), **MOI)
run_sync(lambda: d_sc.vp_do("dat", "JP"))
ck("vp_do() khi trang đang cuộn xuống (yview[0] > 0) → cuộn về đầu (yview_moveto(0)) ngay sau khi báo Đang đổi",
   seen_mid.get("top") == 0.0 and seen_mid.get("moves") == [0.0] and "Đang đổi" in seen_mid.get("msg", ""),
   seen_mid)

# Khi đã ở đầu trang (yview[0] == 0.0) → không gọi yview_moveto thừa
cv_sc.moves.clear()
d_sc.cp.post_resp = lambda body: {"ok": True, "msg": "Đã đổi sang IP mới 198.51.100.8."}
run_sync(lambda: d_sc.vp_do("doi"))
ck("vp_do() khi trang đã ở đầu (yview[0] == 0) → không gọi yview_moveto thừa",
   cv_sc.moves == [], cv_sc.moves)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

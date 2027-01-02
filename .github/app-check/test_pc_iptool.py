# -*- coding: utf-8 -*-
"""02/01 · #173–#177 · App PC: thẻ công cụ « 🌍 Thay đổi IP máy » trong Công cụ (Cloud Phone + máy thật)
   và lối mở web cho máy PC (VPS GPU / VPS NVMe). Không mở cửa sổ Tk thật.
   Chạy:  python .github/app-check/test_pc_iptool.py [thư mục pc-client]"""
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
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")

sys.path.insert(0, PC_DIR)
import bluepc as B
import bluepc_en as EN

PLAY = open(PLAY_PATH, encoding="utf-8").read()
SRC = open(B.__file__, encoding="utf-8").read()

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
ck(f"VP_CC trong bluepc.py đủ toàn bộ {len(play_cc)} mã của play.html và đúng từng cặp [Việt, Anh]",
   len(play_cc) >= 65 and set(B.VP_CC.keys()) == set(play_cc.keys())
   and all(tuple(B.VP_CC[k]) == play_cc[k] for k in play_cc),
   (len(B.VP_CC), len(play_cc), set(play_cc) ^ set(B.VP_CC)))
ck("mã lạ 'ZZ' → trả nguyên 'ZZ' (không lỗi)", B.vp_name("zz") == "ZZ" and B.vp_name("ZZ", "en") == "ZZ")
ck("vp_name trả đúng tên Việt / Anh (VP_CC ưu tiên + đủ 250 nước VP_ISO)",
   B.vp_name("JP", "vi") == "Nhật Bản" and B.vp_name("JP", "en") == "Japan"
   and B.vp_name("PY") == "Paraguay" and "Virgin" in B.vp_name("VG", "vi"))
ck("không còn ký tự '⟳' (U+27F3) trong bluepc.py", "\u27f3" not in SRC)

ck("dòng lưu ý cuối tiếng Việt trùng nguyên văn play.html", B.VP_NOTE_VI in PLAY)
ck("dòng lưu ý cuối tiếng Anh trùng nguyên văn play.html", B.VP_NOTE_EN in PLAY)
for vi, en in (
    ("🌍 THAY ĐỔI IP MÁY", "🌍 CHANGE DEVICE IP"),
    ("Chọn nước, máy đổi IP ngay và không mất kết nối", "Pick a country — the phone switches IP immediately without disconnecting"),
    ("Tự đổi IP", "Auto IP rotation"),
    ("Giữ nguyên", "Keep same"),
    ("Mỗi lần mở máy", "Every session"),
    ("Theo phút", "Every N min"),
    ("Đổi sau mỗi (phút)", "Change every (min)"),
    ("Rớt VPN thì ngắt mạng (không lộ IP thật)", "Block Internet if VPN drops (no real IP leak)"),
    ("Tắt: VPN rớt thì máy tự dùng mạng thường, không mất mạng", "Off: if VPN drops, the phone falls back to normal network without losing Internet"),
    ("Tìm nước…", "Search country…"),
    ("⚡ Nhanh", "⚡ Fast"),
    ("🌐 Thêm nhiều nước (chậm hơn)", "🌐 More countries (slower)"),
    ("🔄 Đổi IP ngay", "🔄 Change IP now"),
    ("Tắt, dùng IP thường", "Turn off, use normal IP"),
    ("Máy đang dùng IP thường", "Using normal IP"),
    ("Công cụ đang tạm tắt", "This tool is temporarily disabled"),
    ("Đang chuẩn bị công cụ lần đầu (~1 phút)…", "Preparing the tool for the first time (~1 minute)…"),
):
    ck(f"câu « {vi[:38]} » khớp play.html & bluepc_en",
       vi in PLAY and en in PLAY and vi in SRC and en in SRC and EN.tr(vi) == en, (EN.tr(vi), en))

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
        self.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False, "bat": True, "nuoc": []}
        self.post_resp = lambda body: {"job": "j1"}
        self.job_resp = lambda jid: "Đã đổi IP sang JP (203.0.113.10)."
    def json(self, method, path, body=None, timeout=60):
        self.calls.append((method, path, body))
        return self.get_resp(path) if method == "GET" else self.post_resp(body)
    def wait_job(self, jid, on_msg=None, limit=1800):
        self.waits.append(jid)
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
    d.vp_busy = False; d.vp_loi_n = 0; d.vp_viec = 0; d.vp_pick_cc = ""; d.vp_xoay = "giu"; d.vp_phut = 15; d.vp_ngat = False
    d.vp_touched = False; d.vp_poll_t = None; d.vp_cd_t = None; d.vp_gen = 0
    d.vp_tiles = {}; d._vp_grid_sig = None; d._vp_card_sig = None; d._vp_cd_lbl = FakeLbl()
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
    for th in list(threading.enumerate()):
        if th not in before and th.is_alive():
            th.join(timeout=3.0)


d = make_dlg()
d.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "xoay": "giu", "phut": 15, "ngat": False,
                              "bat": True, "dang_bat": False, "nuoc": NUOC_50}
run_sync(lambda: d.load_vpn(False))
ck("load_vpn(False) gọi GET 'vpn', dựng lưới 50 ô đúng 1 lần, hẹn poll 5000 ms",
   d.cp.calls[-1] == ("GET", "vpn", None) and d._build_count == 1 and len(d.vp_tiles) == 50
   and d.vp_poll_t in d.win.timers and d.win.timers[d.vp_poll_t][0] == 5000,
   (d.cp.calls, d._build_count, d.win.timers))

# Kích hoạt 3 lần poll 5s liên tiếp → phải gọi vpn?nuoc=0, KHÔNG dựng lại lưới, KHÔNG config lại ô nào!
for w in d.vp_tiles.values(): w["fr"].cfg = 0
for _ in range(3):
    tid = d.vp_poll_t
    _, tick_fn = d.win.timers.pop(tid)
    run_sync(tick_fn)
ck("poll 5s gọi GET 'vpn?nuoc=0', KHÔNG dựng lại lưới (build_count=1) và 0 lần config lại 50 ô không đổi",
   all(c == ("GET", "vpn?nuoc=0", None) for c in d.cp.calls[-3:])
   and d._build_count == 1 and sum(w["fr"].cfg for w in d.vp_tiles.values()) == 0,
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
d.vp_nuoc.extend([{"cc": "PY", "loai": "cham", "vpn": 0, "tor": 2}, {"cc": "VG", "loai": "cham", "vpn": 0, "tor": 1}])
d.vp_q_ent.v = "paraguay"
ck("tìm tên nước mới 'paraguay' ra PY", [x["cc"] for x in d._vp_filtered()] == ["PY"])
d.vp_q_ent.v = "virgin"
ck("tìm tên nước mới 'virgin' ra VG", [x["cc"] for x in d._vp_filtered()] == ["VG"])
d.vp_nuoc = d.vp_nuoc[:-2]
d.vp_q_ent.v = ""

# Chưa bật VPN → đổi cài đặt KHÔNG gửi POST ngay, rồi bấm chọn nước JP → gửi POST do:'dat' kèm xoay/phut/ngat + chờ wait_job
d.cp.calls.clear()
d._vp_pick_xoay("phut"); d._vp_pick_phut(10); d.vp_ngat = True; d.vp_save_cfg()
ck("chưa bật VPN: chỉnh Tự đổi IP / phút / ngắt mạng chưa gửi POST (vp_touched=True)",
   d.cp.calls == [] and d.vp_touched is True, d.cp.calls)

d.cp.get_resp = lambda path: {"ok": True, "on": True, "cc": "JP", "ip": "203.0.113.10", "loai": "vpn", "ms": 80,
                              "trang": "dang", "xoay": "phut", "phut": 10, "ngat": True, "ke": int(time.time()) + 300, "bat": True}
run_sync(lambda: d.vp_do("dat", "JP"))
posts = [c[2] for c in d.cp.calls if c[0] == "POST"]
ck("bấm chọn nước JP gửi POST 'vpn' {do:'dat', cc:'JP', xoay:'phut', phut:10, ngat:True} và chờ wait_job('j1')",
   posts == [{"do": "dat", "cc": "JP", "xoay": "phut", "phut": 10, "ngat": True}]
   and d.cp.waits == ["j1"] and "Nhật Bản" in d.vp_msg.text and "203.0.113.10" in d.vp_msg.text,
   (posts, d.cp.waits, d.vp_msg.text))

# Chỉ đúng ô JP đổi trạng thái trong lưới 50 ô (không dựng lại lưới!)
ck("bật JP xong: không dựng lại lưới (build_count=1), chỉ ô JP có dấu ✓",
   d._build_count == 1 and d.vp_tiles["JP"]["st_l"].last.get("text") == "✓"
   and d.vp_tiles["KR"]["st_l"].last.get("text") == "",
   (d._build_count, d.vp_tiles["JP"]["st_l"].last, d.vp_tiles["KR"]["st_l"].last))

# Đang bật VPN → đổi sang 'phien' gửi ngay POST {do:'cai', ...}
d.cp.calls.clear()
d.cp.post_resp = lambda body: {"ok": True, "on": True, "cc": "JP", "xoay": body["xoay"], "phut": body["phut"], "ngat": body["ngat"], "ke": 0}
run_sync(lambda: d._vp_pick_xoay("phien"))
posts_cai = [c[2] for c in d.cp.calls if c[0] == "POST"]
ck("đang bật VPN: đổi Tự đổi IP gửi ngay POST {do:'cai', xoay:'phien', phut:10, ngat:True}",
   posts_cai == [{"do": "cai", "xoay": "phien", "phut": 10, "ngat": True}], posts_cai)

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

# dang_bat: True → hỏi lại mỗi 3000 ms và lần poll tiếp theo gọi GET 'vpn' (không ?nuoc=0)
d.cp.calls.clear()
d.cp.get_resp = lambda path: {"ok": True, "on": False, "trang": "tat", "bat": True, "dang_bat": True}
run_sync(lambda: d.load_vpn(False))
tid_3s = d.vp_poll_t
ck("dang_bat=True → hẹn poll 3000 ms", tid_3s in d.win.timers and d.win.timers[tid_3s][0] == 3000, d.win.timers)
_, tick_3s = d.win.timers.pop(tid_3s)
run_sync(tick_3s)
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

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

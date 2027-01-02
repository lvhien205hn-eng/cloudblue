# -*- coding: utf-8 -*-
"""02/01 · #172 · App PC (bluepc.py): đợt giảm giá áp dụng cả gia hạn / nâng cấp / gói test (SQL v128: settings.data.xmas_sale_renew_v >= 128).
   Nạp trực tiếp các hàm & lớp thật từ pc-client/bluepc.py, so từng đồng với công thức máy chủ,
   kiểm cờ 128 / tắt / hết hạn / CTV 10% / không giảm lần hai cho giá máy chủ trả / đồng bộ chỗ vẽ & chỗ bấm / bản dịch tiếng Anh.
   Chạy:  python .github/app-check/test_pc_sale_renew.py [thư mục gốc repo]"""
import datetime
import inspect
import os
import shutil
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PC_PY = open(os.path.join(ROOT, "pc-client", "bluepc.py"), encoding="utf-8").read().replace("\r\n", "\n")

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])


# Nạp bluepc.py thật (không mở cửa sổ, dùng thư mục tạm cho APPDATA/HOME — giống test_qty_disc.py)
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
_tmp = tempfile.mkdtemp()
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN


def srv_sale_apply(v, pct):
    """Công thức máy chủ SQL v128: public._sale_apply(p_total, p_key) = p_total * (100 - pct) // 100."""
    return v if v <= 0 else (v * (100 - pct)) // 100


print("1. qd_load + rn_pct / rn_apply / rn_note")


class MockAuth:
    def __init__(self, row):
        self.row = row
        self.calls = []

    def rest(self, path):
        self.calls.append(path)
        return [self.row]


class MockApp:
    pass


ma = MockApp()
ma.auth = MockAuth({"q": None, "v": 0, "xs": True, "xp": 20, "xu": "2099-12-31", "xv": 91, "xb": "tet", "xr": 128})
B._QD.update({"t": 0.0, "q": None, "v": 0, "xs": None})
B.qd_load(ma, True)
ck("qd_load gửi select có xr:data->xmas_sale_renew_v và lưu _QD['xs']['r'] = 128",
   len(ma.auth.calls) == 1 and "xr:data->xmas_sale_renew_v" in ma.auth.calls[0]
   and (B._QD.get("xs") or {}).get("r") == 128 and B.rn_pct("cp") == 20,
   (ma.auth.calls, B._QD.get("xs")))

# Bảng số chuẩn theo đề: giảm 20% khi r >= 128
B._QD.update({"t": 9e9, "q": None, "v": 0, "xs": {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": 128}})
CASES_20 = [
    (199200, 159360),
    (3000, 2400),
    (8000, 6400),
    (18000, 14400),
    (77000, 61600),
    (45000, 36000),
]
got_20 = [(v, B.rn_apply(v, "cp"), srv_sale_apply(v, 20)) for v, _ in CASES_20]
ck("so số rn_apply(v, 'cp') với công thức máy chủ (20%): 199200→159360, 3000→2400, 8000→6400, 18000→14400, 77000→61600, 45000→36000",
   all(g == exp and g == srv for (v, g, srv), (_, exp) in zip(got_20, CASES_20)),
   got_20)

# Có CTV 10%: giá niêm yết → ctv(prof, v) → rn_apply(v, key)
prof_ctv = {"balance": 500000, "ctv_status": "approved", "ctv_discount": 10}
ctv_cases = [(199200, 179280, 143424), (8000, 7200, 5760), (77000, 69300, 55440), (45000, 40500, 32400)]
ctv_out = [(v, B.ctv(prof_ctv, v), B.rn_apply(B.ctv(prof_ctv, v), "cp")) for v, _, _ in ctv_cases]
ck("CTV 10% rồi đợt giảm 20% khớp máy chủ từng đồng",
   all(c == ec and r == er and r == srv_sale_apply(c, 20) for (_, c, r), (_, ec, er) in zip(ctv_out, ctv_cases)),
   ctv_out)

# Hàng clone không bao giờ giảm
ck("khoá 'clone' không giảm kể cả khi r=128",
   B.rn_pct("clone") == 0 and B.rn_apply(77000, "clone") == 77000 and B.rn_note("clone") == "")

# Chưa có cờ 128 → giữ giá
for bad_r in (None, 0, 127, "127", "", "abc", True, False, float("nan"), float("inf")):
    B._QD["xs"] = {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": bad_r}
    assert B.rn_pct("cp") == 0 and B.rn_apply(199200, "cp") == 199200 and B.rn_note("cp") == "", f"bad_r={bad_r}"
ck("chưa có cờ 128 (None/0/127/chuỗi/bool/NaN/inf) → rn_pct=0, giữ nguyên giá 199200, rn_note rỗng", True)

# Cờ 128 dạng chuỗi "128" hoặc > 128 vẫn bật
B._QD["xs"] = {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": "128"}
ck("cờ r='128' vẫn bật đúng (20%)", B.rn_pct("cp") == 20 and B.rn_apply(199200, "cp") == 159360)

# Cờ 128 nhưng đợt giảm đã tắt / thiếu v91 / hết ngày → giữ giá
for xs_off, why in (
    ({"on": False, "p": 20, "u": "", "v": 91, "by": "tet", "r": 128}, "đợt giảm đã tắt"),
    ({"on": True, "p": 20, "u": "", "v": 90, "by": "tet", "r": 128}, "thiếu xmas_sale_v >= 91"),
    ({"on": True, "p": 20, "u": "2000-01-01", "v": 91, "by": "tet", "r": 128}, "đợt giảm đã hết ngày"),
):
    B._QD["xs"] = xs_off
    ck("cờ 128 nhưng " + why + " → giữ nguyên giá",
       B.rn_pct("cp") == 0 and B.rn_apply(199200, "cp") == 199200 and B.rn_note("cp") == "",
       (B.rn_pct("cp"), B.rn_apply(199200, "cp")))

# rn_note() theo mùa & ngôn ngữ
_en0 = B.EN_UI
B._QD["xs"] = {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": 128}
B.EN_UI = None
n_vi_tet = B.rn_note("cp")
B._QD["xs"]["by"] = "noel"
n_vi_noel = B.rn_note("cp")
B.EN_UI = EN
n_en_noel = B.rn_note("cp")
B._QD["xs"]["by"] = "tet"
n_en_tet = B.rn_note("cp")
B.EN_UI = _en0
ck("rn_note() đúng cả Năm mới / Noel và VI / EN",
   n_vi_tet == "🎉 Giảm giá năm mới 20% · áp dụng cả gia hạn"
   and n_vi_noel == "🎄 Giảm giá Noel 20% · áp dụng cả gia hạn"
   and n_en_tet == "🎉 New Year sale 20% off · applies to renewals too"
   and n_en_noel == "🎄 Christmas sale 20% off · applies to renewals too",
   (n_vi_tet, n_vi_noel, n_en_tet, n_en_noel))

print("2. Các hộp thật trong bluepc.py (bật 20% r=128 vs tắt r=None)")
B._QD.update({"t": 9e9, "q": None, "v": 0, "xs": {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": 128}})


class FakePromo:
    def __init__(self, disc):
        self._disc = disc

    def price(self, t0):
        return max(0, t0 - self._disc)


class FakeBlue:
    def __init__(self, b):
        self._b = b

    def use(self, p1):
        return min(p1, self._b)


# 2a. RenewDlg (ĐT đám mây): 6640/ngày × 30 ngày = 199200 → 159360; CTV 10% → 179280 → 143424; mã + Blue
rn = object.__new__(B.RenewDlg)
rn.pr = {"price_ram_gb_day": 1000, "price_cpu_day": 660}  # 4*1000 + 4*660 = 6640/ngày
rn.p = {"id": "p1", "name": "Phone 1", "ram": 4, "cpu": 4}
rn.days = 30
rn.prof = {"balance": 159360}
rn.promo = None
rn.bpay = None
ck("RenewDlg (ĐT đám mây): 199.200 → 159.360, đủ số dư 159.360 (không báo thiếu oan)",
   rn.total_raw() == 199200 and rn.total() == 159360 and rn.pay() == (159360, 159360, 0, 159360),
   (rn.total_raw(), rn.total(), rn.pay()))

rn.prof = dict(prof_ctv)
rn.promo = FakePromo(10000)
rn.bpay = FakeBlue(5000)
ck("RenewDlg: thứ tự CTV 10% (179.280) → đợt giảm 20% (143.424) → mã (−10.000 = 133.424) → Blue (−5.000 = 128.424)",
   rn.total_raw() == 179280 and rn.total() == 143424 and rn.pay() == (143424, 133424, 5000, 128424),
   (rn.total_raw(), rn.total(), rn.pay()))

# 2b. OrderDlg gói test: 3000 → 2400 (không tính CTV)
od = object.__new__(B.OrderDlg)
od.site = {"cp_test_v": 94, "cp_test": {"on": True, "days": 1, "ram": 4, "cpu": 4, "price": 3000}}
od.pr = dict(B.CP_DEF)
od.prof = dict(prof_ctv)
od.s = {"ram": 4, "cpu": 4, "days": 1, "qty": 1, "free": False, "test": True}
ck("OrderDlg gói test: 3.000 → 2.400 (không tính CTV 10%)",
   od.price_raw() == 3000 and od.price() == 2400, (od.price_raw(), od.price()))

# 2c. UpgradeDlg (nâng cấp ĐT đám mây): giá tự tính tạm qua rn_apply; giá máy chủ trả KHÔNG giảm lần hai
up = object.__new__(B.UpgradeDlg)
up.pr = {"price_ram_gb_day": 1000, "price_cpu_day": 1000}
up.prof = {"balance": 100000}
exp_future = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=10)).isoformat()
up.p = {"id": "p1", "name": "Phone 1", "ram": 4, "cpu": 4, "expires_at": exp_future}
up.r0, up.c0, up.nr, up.nc = 4, 4, 6, 4  # +2GB × 1000 × ~10d ≈ 20000 → 16000
up.promo = None
lb, lq = up._local_base(), up._local_quote()
up.cost = 14400  # giả lập giá cloudphone_upgrade_quote máy chủ đã giảm sẵn từ 18000 → 14400
ck("UpgradeDlg: _local_quote() qua rn_apply; giá từ cloudphone_upgrade_quote (14.400) không giảm lần hai",
   lq == B.rn_apply(lb, "cp") and lq < lb and up._pay() == 14400, (lb, lq, up._pay()))

# 2d. RealRenewDlg (gia hạn máy thật): 8000 → 6400; CTV 10% → 7200 → 5760
rr = object.__new__(B.RealRenewDlg)
rr.p = {"id": "r1", "name": "Real 1", "real_model": "s10"}
rr.md = {"id": "s10", "price_day": 8000}
rr.per = 8000
rr.cat = None
rr.days = 1
rr.promo = None
rr.bpay = None
rr.prof = {"balance": 6400}
ck("RealRenewDlg: 8.000 → 6.400 (CTV 0%)",
   rr.total_raw() == 8000 and rr.pay() == (6400, 6400, 0, 6400), (rr.total_raw(), rr.pay()))
rr.prof = dict(prof_ctv)
ck("RealRenewDlg: CTV 10% (7.200) → đợt giảm 20% (5.760)",
   rr.total_raw() == 7200 and rr.pay() == (5760, 5760, 0, 5760), (rr.total_raw(), rr.pay()))

# 2e. VpsRenewDlg (gia hạn VPS GPU): 77000 → 61600; CTV 10% → 69300 → 55440; clone giữ 77000
vr = object.__new__(B.VpsRenewDlg)
vr.prod = {"id": "gpu-1", "cat": "vps"}
vr.pl = [(7, 77000)]
vr.days = 7
vr.prof = {"balance": 61600}
ck("VpsRenewDlg (VPS GPU): 77.000 → 61.600",
   vr.price_raw() == 77000 and vr.price() == 61600, (vr.price_raw(), vr.price()))
vr.prof = dict(prof_ctv)
ck("VpsRenewDlg: CTV 10% (69.300) → đợt giảm 20% (55.440)",
   vr.price_raw() == 69300 and vr.price() == 55440, (vr.price_raw(), vr.price()))
vr.prof = {"balance": 100000}
vr.prod = {"id": "acc-1", "cat": "clone"}
ck("VpsRenewDlg: hàng clone không giảm (77.000)",
   vr.price() == 77000, vr.price())
vr.prod = {"id": "gpu-1", "cat": "vps"}

# 2f. VmRenewDlg (gia hạn VPS NVMe): 45000 → 36000; CTV 10% → 40500 → 32400
mr = object.__new__(B.VmRenewDlg)
mr.pl = [(30, 45000)]
mr.days = 30
mr.prof = {"balance": 36000}
ck("VmRenewDlg (VPS NVMe): 45.000 → 36.000",
   mr.price_raw() == 45000 and mr.price() == 36000, (mr.price_raw(), mr.price()))
mr.prof = dict(prof_ctv)
ck("VmRenewDlg: CTV 10% (40.500) → đợt giảm 20% (32.400)",
   mr.price_raw() == 40500 and mr.price() == 32400, (mr.price_raw(), mr.price()))

# Tắt cờ 128 → tất cả các hộp về nguyên giá gốc
B._QD["xs"] = {"on": True, "p": 20, "u": "", "v": 91, "by": "tet", "r": None}
rn.prof, rn.promo, rn.bpay = {"balance": 500000}, None, None
rr.prof = {"balance": 500000}
vr.prof = {"balance": 500000}
mr.prof = {"balance": 500000}
ck("khi chưa có cờ 128: toàn bộ hộp gia hạn & gói test giữ nguyên giá",
   rn.total() == 199200 and od.price() == 3000 and rr.pay()[0] == 8000 and vr.price() == 77000 and mr.price() == 45000,
   (rn.total(), od.price(), rr.pay(), vr.price(), mr.price()))

print("3. Đồng bộ chỗ vẽ và chỗ bấm + nâng cấp NVMe + chữ ký màn hình + tiếng Anh")
# Kiểm tra nguồn mỗi hộp dùng chung công thức giữa chỗ vẽ và chỗ bấm
rn_upd = inspect.getsource(B.RenewDlg.upd)
rn_clk = inspect.getsource(B.RenewDlg._renew)
ck("RenewDlg: cả upd() và _renew() dùng chung self.pay() và self.total_raw()",
   "self.pay()" in rn_upd and "self.pay()" in rn_clk and "self.total_raw()" in rn_upd and "self.total_raw()" in rn_clk)

od_upd = inspect.getsource(B.OrderDlg.upd)
od_buy = inspect.getsource(B.OrderDlg._buy)
ck("OrderDlg gói test: cả upd() và _buy() dùng chung self.price() và self.price_raw()",
   "self.price()" in od_upd and "self.price()" in od_buy and "self.price_raw()" in od_upd and "self.price_raw()" in od_buy)

up_upd = inspect.getsource(B.UpgradeDlg.upd)
up_drw = inspect.getsource(B.UpgradeDlg._draw)
up_clk = inspect.getsource(B.UpgradeDlg._upgrade)
ck("UpgradeDlg: got() nhận nguyên int(num(v)) không rn_apply; _draw() và _upgrade() dùng chung self._pay()",
   "self.cost = int(num(v))" in up_upd and "rn_apply(v" not in up_upd and "rn_apply(int(num(v))" not in up_upd
   and "self._pay()" in up_drw and "self._pay()" in up_clk)

rr_load = inspect.getsource(B.RealRenewDlg._loaded)
rr_upd = inspect.getsource(B.RealRenewDlg.upd)
rr_clk = inspect.getsource(B.RealRenewDlg._renew)
ck("RealRenewDlg: nhãn nút ngày dùng rn_apply(..., 'real'); upd() và _renew() dùng chung self.pay()",
   'rn_apply(ctv(self.prof, u["total"]), "real")' in rr_load
   and "self.pay()" in rr_upd and "self.pay()" in rr_clk and "self.total_raw()" in rr_upd and "self.total_raw()" in rr_clk)

vr_load = inspect.getsource(B.VpsRenewDlg._loaded)
vr_upd = inspect.getsource(B.VpsRenewDlg.upd)
vr_clk = inspect.getsource(B.VpsRenewDlg.renew)
ck("VpsRenewDlg: nhãn nút ngày dùng rn_apply; upd() và renew() dùng chung self.price() và self.price_raw()",
   "rn_apply(ctv(self.prof, pr), xk)" in vr_load
   and "self.price()" in vr_upd and "self.price()" in vr_clk and "self.price_raw()" in vr_upd and "self.price_raw()" in vr_clk)

mr_chip = inspect.getsource(B.VmRenewDlg._chip_txt)
mr_upd = inspect.getsource(B.VmRenewDlg.upd)
mr_clk = inspect.getsource(B.VmRenewDlg.renew)
ck("VmRenewDlg: nhãn nút ngày dùng rn_apply(..., 'vm'); upd() và renew() dùng chung self.price() và self.price_raw()",
   'rn_apply(ctv(self._prof(), pr), "vm")' in mr_chip
   and "self.price()" in mr_upd and "self.price()" in mr_clk and "self.price_raw()" in mr_upd and "self.price_raw()" in mr_clk)

vu_q = inspect.getsource(B.VmUpDlg.quote)
vu_r = inspect.getsource(B.VmUpDlg.run)
ck("VmUpDlg: p_dry nhận nguyên r.get('price') (không giảm lần hai), hiện giá gốc khi list_price > price, run() kiểm số dư bằng self.price",
   'self.price = int(num(r.get("price")))' in vu_q and "rn_apply" not in vu_q and "xs_apply" not in vu_q
   and 'r.get("list_price")' in vu_q and "lp > self.price" in vu_q and "self.price > bal" in vu_r)

vt_sig = inspect.getsource(B.VtHome._sig)
vt_qr = inspect.getsource(B.VtHome._quick_renew)
ck("VtHome._sig() có rn_pct('cp') và _quick_renew() tính giá qua rn_apply(..., 'cp')",
   'rn_pct("cp")' in vt_sig and 'rn_apply(ctv(prof, day_p * dd), "cp")' in vt_qr)

# Kiểm tra bản dịch tiếng Anh bluepc_en.py cho toàn bộ chuỗi mới
en_samples = [
    "🎉 Giảm giá năm mới 20% · áp dụng cả gia hạn",
    "🎄 Giảm giá Noel 20% · áp dụng cả gia hạn",
    "🎉 Năm mới −20%: −39.840đ",
    "🎄 Noel −20%: −39.840đ",
    "  🧪 Gói test: 3 ngày · 4GB RAM · 4 nhân — 2.400đ (🎉 New Year −20%: −600đ)",
    "  🧪 Gói test: 3 ngày · 4GB RAM · 4 nhân — 2.400đ (🎉 Năm mới −20%: −600đ)",
    "Đơn giá 6.640đ / ngày  ·  Hạn mới: 15:00 01/02/2027\nThanh toán: 159.360đ   ·   Số dư: 500.000đ\n🎉 Năm mới −20%: −39.840đ",
    "Đơn giá 6.640đ / ngày (CTV −10%)  ·  Hạn mới: 15:00 01/02/2027\nThanh toán: 143.424đ (🏷️ −10.000đ)   ·   Số dư: 500.000đ\n🎉 New Year −20%: −35.856đ",
    "Cấu hình mới: 8GB RAM · 8 nhân\nTrả thêm cho thời gian còn lại: 14.400đ   ·   Số dư: 500.000đ\n🎉 Năm mới −20%: −3.600đ",
    "Gia hạn “Phone 1” thêm 30 ngày, trừ 159.360đ từ số dư?\n🎉 Năm mới −20%: −39.840đ",
    "Nâng “Phone 1” lên 8GB RAM · 8 nhân, trừ khoảng 14.400đ từ số dư?\n🎉 Năm mới −20%: −3.600đ\nMáy sẽ tự khởi động lại khoảng 1 phút.",
    "🧪 Gói test · Android 12 · 4GB · 4 nhân · 3 ngày · 720x1280 · 30 FPS\n🎉 Năm mới −20%: −600đ\n\nGiá cố định: 2.400đ",
]
bad_en = [(s, EN.tr(s)) for s in en_samples if EN.has_vi(EN.tr(s))]
ck("bluepc_en.py dịch sạch toàn bộ chuỗi mới (has_vi = False)", not bad_en, bad_en)

shutil.rmtree(_tmp, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

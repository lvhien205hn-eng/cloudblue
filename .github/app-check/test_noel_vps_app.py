# -*- coding: utf-8 -*-
"""11/12l · #95 phần còn lại (G1 + G2): Giảm giá Noel (SQL v91) cho VPS GPU và VPS NVMe trên app Android + app PC,
   và làm tròn nửa lên trong bluepc.py ctv() / vm_r1k() khớp web.
   Chạy:  python .github/app-check/test_noel_vps_app.py [thư mục gốc repo]"""
import os, re, shutil, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

JD = os.path.join("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
QD_J = rd(JD, "QtyDisc.java")
PC_J = rd(JD, "PcVps.java")
VM_J = rd(JD, "VmNvme.java")
PC_PY = rd("pc-client", "bluepc.py")

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

def slice_between(src, start_pat, end_pat=None):
    i = src.find(start_pat)
    if i < 0: return ""
    j = src.find(end_pat, i + len(start_pat)) if end_pat else len(src)
    return src[i:j if j > i else len(src)]

print("1. app Android — kiểm tĩnh QtyDisc / PcVps / VmNvme")
ck("QtyDisc.java có xsApply() + xsLow() + loại trừ clone",
   "static double xsApply(double v, String key)" in QD_J
   and "static double xsLow(double v, String key)" in QD_J
   and 'if ("clone".equals(key)) return 0;' in QD_J
   and "(s * (100L - p)) / 100L" in QD_J)

pc_fetch = slice_between(PC_J, "static JSONObject[] fetchShop()", "static void loadShop(")
ck("PcVps.fetchShop() gọi QtyDisc.fetch(false) trong luồng nền", "QtyDisc.fetch(false);" in pc_fetch, pc_fetch)
ck("PcVps.java dùng khoá prod:<id>, loại trừ clone, và gọi QtyDisc.xs / QtyDisc.xsApply / QtyDisc.xsLow",
   '"prod:" + prod.optString("id")' in PC_J and '"clone".equals(prod.optString("cat"))' in PC_J
   and "QtyDisc.xs(xsKey())" in PC_J and "QtyDisc.xsApply(v, xsKey())" in PC_J and "QtyDisc.xsLow(v, xsKey())" in PC_J)

pc_tab = slice_between(PC_J, "static View tab(MainActivity a, LinearLayout body)", "private static void place(")
ck("PcVps.tab(): giá / ngày đầu trang dùng xsLow + hiện nhãn QtyDisc.badge",
   "xsLow(a.ctv(pl[best][1]) / (double) pl[best][0])" in pc_tab and "QtyDisc.badge(xsKey())" in pc_tab)
ck("PcVps.tab(): giá mỗi gói dùng xsApply(a.ctv(p[1]))",
   "double px = xsApply(a.ctv(p[1]));" in pc_tab and "Ui.vnd(px)" in pc_tab)
ck("PcVps.tab(): tổng (upd) áp CTV → Noel → mã khuyến mãi",
   "double raw = a.ctv(Math.max(0, priceOf(pl, tDays)));" in pc_tab
   and "double t0 = xsApply(raw);" in pc_tab
   and "double t = tPromo == null ? t0 : tPromo.price(t0)" in pc_tab)
ck("PcVps.tab(): hộp xác nhận + so số dư áp CTV → Noel → mã khuyến mãi",
   "double raw = a.ctv(price), t0 = xsApply(raw), t = tPromo == null ? t0 : tPromo.price(t0)" in pc_tab
   and "if (bal < t) { a.openTopup(t - bal); return; }" in pc_tab)
pc_renew = slice_between(PC_J, "private static void renew(MainActivity a, JSONObject x)", "private static void cancel(")
# 02/01 · #172: đợt giảm giá áp dụng cả gia hạn — CHỈ qua QtyDisc.rn (tự tắt khi máy chủ chưa chạy SQL v128), không gọi thẳng xsApply
ck("PcVps.renew() giảm giá qua QtyDisc.rn (có chốt xmas_sale_renew_v), không gọi thẳng xsApply / xsLow / xsPct",
   "QtyDisc.rn(a.ctv(price), xsKey())" in pc_renew and all(k not in pc_renew for k in ("xsApply", "xsLow", "xsPct")), pc_renew[:200])

vm_load = slice_between(VM_J, "static void loadInfo(MainActivity a)", "static int[] lim()")
ck("VmNvme.loadInfo() gọi QtyDisc.fetch(false) trong luồng nền", "QtyDisc.fetch(false);" in vm_load, vm_load)
vm_tab = slice_between(VM_J, "static View tab(MainActivity a, LinearLayout body)", "private static void pay(")
ck("VmNvme.tab(): giá từ đầu trang dùng QtyDisc.xsLow(..., \"vm\") + hiện nhãn QtyDisc.badge(\"vm\")",
   'QtyDisc.xsLow(a.ctv(low), "vm")' in vm_tab and 'QtyDisc.badge("vm")' in vm_tab and 'QtyDisc.xs("vm")' in vm_tab)
ck("VmNvme.tab(): giá gói và giá tháng \"từ\" dùng QtyDisc.xsApply / QtyDisc.xsLow khoá \"vm\"",
   'QtyDisc.xsApply(a.ctv(q[1]), "vm")' in vm_tab
   and 'bCust ? QtyDisc.xsApply(a.ctv(cm), "vm") : QtyDisc.xsLow(a.ctv(cm), "vm")' in vm_tab)
ck("VmNvme.tab(): mỗi gói thời gian + tổng dùng QtyDisc.xsApply khoá \"vm\"",
   'double px = QtyDisc.xsApply(a.ctv(p), "vm");' in vm_tab
   and 'final double raw0 = pr0 == null ? 0 : a.ctv(pr0);' in vm_tab
   and 'final double t0 = pr0 == null ? 0 : QtyDisc.xsApply(raw0, "vm")' in vm_tab)
vm_pay = slice_between(VM_J, "private static void pay(MainActivity a, Button buy)", "private static void place(")
ck("VmNvme.pay(): tải QtyDisc.fetch(false), áp CTV → Noel cho xác nhận + so số dư",
   "QtyDisc.fetch(false);" in vm_pay and 'QtyDisc.xsApply(a.ctv(prShown), "vm")' in vm_pay
   and 'QtyDisc.xsApply(raw, "vm")' in vm_pay and "if (code.isEmpty() && bal < t)" in vm_pay)
vm_renew = slice_between(VM_J, "private static void renew(MainActivity a, JSONObject v)", "private static void upgrade(")
vm_upg = slice_between(VM_J, "private static void upgrade(MainActivity a, JSONObject v)", "private static void reinstall(")
ck("VmNvme.renew() giảm giá qua QtyDisc.rn; upgrade() dùng giá máy chủ trả về — cả hai không gọi thẳng xsApply / xsLow",
   'QtyDisc.rn(a.ctv(p), "vm")' in vm_renew and vm_upg != ""
   and all(k not in vm_renew and k not in vm_upg for k in ("xsApply", "xsLow")))

ck("QtyDisc.java đọc xb:data->xmas_sale_by, sig() đổi theo xsNy, có xsEmo/xsTag/xsShort/xsSale",
   ",xb:data->xmas_sale_by" in QD_J and 'xsNy = "tet".equals(xb);' in QD_J and "xsNy" in slice_between(QD_J, "static String sig()", "static void fetch(")
   and all(k in QD_J for k in ("static String xsEmo()", "static String xsTag(int p)", "static String xsShort(int p)", "static String xsSale(int p)")))
ck("PcVps.java và VmNvme.java dùng QtyDisc.xsEmo / xsShort / xsTag thay chữ Noel cứng",
   "QtyDisc.xsEmo()" in PC_J and "QtyDisc.xsShort(" in PC_J and "QtyDisc.xsTag(" in PC_J and "🎄 Noel" not in PC_J
   and "QtyDisc.xsEmo()" in VM_J and "QtyDisc.xsShort(" in VM_J and "QtyDisc.xsTag(" in VM_J and "🎄 Noel" not in VM_J)

print("2. app PC — kiểm tĩnh bluepc.py")
vps_buy_cls = slice_between(PC_PY, "class VpsBuyDlg(Dlg):", "class VpsReDlg(Dlg):")
ck("VpsBuyDlg._fetch() gọi qd_load(self.app)", "qd_load(self.app)" in slice_between(vps_buy_cls, "def _fetch(self):", "def _arm(self):"))
ck("VpsBuyDlg._loaded() áp xs_low đầu trang, qd_badge nhãn Noel, và xs_apply từng gói",
   "xs_low(ctv(self.prof, best[1]) / best[0], xk)" in vps_buy_cls
   and "qd_badge(xk)" in vps_buy_cls
   and "px = xs_apply(ctv(self.prof, price), xk)" in vps_buy_cls)
ck("VpsBuyDlg price() / upd() / _confirm() áp CTV → Noel → mã khuyến mãi",
   "def price(self): return xs_apply(self.price_raw(), self._xs_key())" in vps_buy_cls
   and "raw = self.price_raw(); t0 = self.price(); t = self.promo.price(t0)" in vps_buy_cls
   and "raw = ctv(prof, price); t0 = xs_apply(raw, xk); t = self.promo.price(t0)" in vps_buy_cls)

vm_buy_cls = slice_between(PC_PY, "class VmBuyDlg(Dlg):", "class VmRenewDlg(Dlg):")
vm_hero_fn = slice_between(PC_PY, "def vm_hero(app, parent, info):", "class VmStep:")
ck("vm_low_day() dùng xs_low(..., \"vm\") và vm_hero() hiện nhãn qd_badge(\"vm\")",
   'return xs_low(min(v), "vm") if v else 0' in PC_PY
   and 'xp = xs_pct("vm"); xbadge = qd_badge("vm") if xp else ""' in vm_hero_fn)
ck("VmBuyDlg._fetch() gọi qd_load(self.app)", "qd_load(self.app)" in slice_between(vm_buy_cls, "def _fetch(self):", "def _loaded(self, r):"))
ck("VmBuyDlg price_for() / upd() / _confirm() áp CTV → Noel khoá \"vm\"",
   'return xs_apply(v, "vm") if v is not None else None' in vm_buy_cls
   and 'xs_apply(ctv(self.prof or {}, q[1]), "vm")' in vm_buy_cls
   and 'xs_low(ctv(self.prof or {}, cm), "vm")' in vm_buy_cls
   and 'raw = self.price_raw(b["days"]); pr = self.price_for(b["days"]); xp = xs_pct("vm")' in vm_buy_cls)

vps_ren_cls = slice_between(PC_PY, "class VpsRenewDlg(Dlg):", "def vm_shop(")
vm_ren_cls = slice_between(PC_PY, "class VmRenewDlg(Dlg):", "class VmUpDlg(Dlg):")
ck("VpsRenewDlg và VmRenewDlg giảm giá qua rn_apply (có chốt xmas_sale_renew_v), không gọi thẳng xs_apply",
   "rn_apply(" in vps_ren_cls and "rn_apply(" in vm_ren_cls
   and all(k not in vps_ren_cls and k not in vm_ren_cls for k in ("xs_apply", "xs_low", "xs_pct", "qd_badge")))
ck("G2: ctv() và vm_r1k() dùng math.floor(... + 0.5) (làm tròn nửa lên)",
   'def ctv(prof, v): return int(math.floor(v * (100 - num(prof.get("ctv_discount"))) / 100 + 0.5)) if is_ctv(prof) else v' in PC_PY
   and "def vm_r1k(v): return int(math.floor(num(v) / 1000.0 + 0.5)) * 1000" in PC_PY)
ck("PC VpsBuyDlg / VmBuyDlg dùng xs_emo / xs_short / xs_tag thay chữ Noel cứng",
   "xs_emo()" in vps_buy_cls and "xs_short(" in vps_buy_cls and "xs_tag(" in vps_buy_cls and "🎄 Noel" not in vps_buy_cls
   and "xs_emo()" in vm_buy_cls and "xs_short(" in vm_buy_cls and "xs_tag(" in vm_buy_cls and "🎄 Noel" not in vm_buy_cls)

print("3. app PC — chạy thử với _QD['xs'] = {'on': True, 'p': 5, 'u': '', 'v': 91}")
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
td = tempfile.mkdtemp(); os.environ["APPDATA"] = td; os.environ["HOME"] = td
os.makedirs(os.path.join(td, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN

B._QD.update({"t": 9e9, "q": None, "v": 0, "xs": {"on": True, "p": 5, "u": "", "v": 91}})

# VPS GPU mua mới: 350.000 → 332.500; CTV 10% → 315.000 → 299.250; hàng clone giữ 350.000
vp = object.__new__(B.VpsBuyDlg)
vp.prod = {"id": "gpu-1", "cat": "vps"}
vp.pl = [(1, 15000), (30, 350000)]
vp.days = 30
vp.prof = {"balance": 500000}
ck("VPS GPU mua mới (Noel 5%): 350.000 → 332.500", vp.price() == 332500, vp.price())

vp.prof = {"balance": 500000, "ctv_status": "approved", "ctv_discount": 10}
ck("VPS GPU mua mới (CTV 10% → Noel 5%): 350.000 → 315.000 → 299.250",
   vp.price_raw() == 315000 and vp.price() == 299250, (vp.price_raw(), vp.price()))

vp.prof = {"balance": 500000}; vp.prod = {"id": "acc-1", "cat": "clone"}
ck("Hàng clone KHÔNG giảm Noel: 350.000 → 350.000", vp.price() == 350000, vp.price())
vp.prod = {"id": "gpu-1", "cat": "vps"}

# VPS NVMe mua mới: 20.000 → 19.000 và 720.000 → 684.000; vm_low_day cũng giảm 5%
vm_info = {
    "sell": True,
    "plans": [{
        "id": "p1", "name": "NVMe-1", "cores": 2, "ram_mb": 4096, "disk_gb": 40, "free": True,
        "prices": [{"days": 1, "price": 20000}, {"days": 30, "price": 720000}],
    }],
    "custom": {"on": True, "unit_cpu": 40000, "unit_ram": 30000, "unit_disk": 1000, "disk_free_gb": 20, "short_up": 0, "days": [1, 30]},
}
vm = object.__new__(B.VmBuyDlg)
vm.info = vm_info; vm.ps = B.vm_plans(vm_info); vm.prof = {"balance": 1000000}
vm.b = {"plan": "p1", "cust": False, "image": "w10", "days": 1, "disk": 40, "cc": 2, "cr": 4, "cd": 20}
ck("VPS NVMe mua mới (Noel 5%): 20.000 → 19.000 và 720.000 → 684.000",
   vm.price_for(1) == 19000 and vm.price_for(30) == 684000, (vm.price_for(1), vm.price_for(30)))
ck("VPS NVMe giá từ vm_low_day (Noel 5%): 20.000 → 19.000",
   B.vm_low_day(vm_info) == 19000.0, B.vm_low_day(vm_info))

vm.prof = {"balance": 1000000, "ctv_status": "approved", "ctv_discount": 10}
ck("VPS NVMe mua mới (CTV 10% → Noel 5%): 20.000 → 18.000 → 17.100",
   vm.price_raw(1) == 18000 and vm.price_for(1) == 17100, (vm.price_raw(1), vm.price_for(1)))
vm.prof = {"balance": 1000000}

vm.b["cust"] = True
# 2*40000 + 4*30000 = 200000 -> Noel 5% = 190000
ck("VPS NVMe tự chọn cấu hình (Noel 5%): 200.000 → 190.000",
   vm.price_for(30) == 190000, vm.price_for(30))
vm.b["cust"] = False

# Gia hạn KHÔNG giảm khi Noel đang bật
vr = object.__new__(B.VpsRenewDlg)
vr.pl = [(30, 350000)]; vr.days = 30; vr.prof = {"balance": 500000}
mr = object.__new__(B.VmRenewDlg)
mr.pl = [(1, 20000), (30, 720000)]; mr.days = 1
p1 = mr.price(); mr.days = 30; p30 = mr.price()
ck("Gia hạn KHÔNG giảm khi Noel bật (VPS GPU 350.000 · NVMe 20.000 / 720.000)",
   vr.price() == 350000 and p1 == 20000 and p30 == 720000, (vr.price(), p1, p30))

# Nhãn theo mùa xmas_sale_by="tet" vs thiếu khoá (VPS GPU + VPS NVMe): đổi nhãn sang Năm mới, số tiền y hệt nhau
_en0 = B.EN_UI; B.EN_UI = None                      # máy kiểm GitHub chạy tiếng Anh → ép tiếng Việt cho mấy ca nhãn
B._QD["xs"] = {"on": True, "p": 5, "u": "", "v": 91}
noel_p = (vp.price(), vm.price_for(1), vm.price_for(30), B.vm_low_day(vm_info))
noel_lbls = (B.qd_badge("prod:gpu-1"), B.qd_badge("vm"), f"{B.xs_emo()} {B.xs_short(5)}", f"{B.xs_emo()} {B.xs_tag(5)}")
B._QD["xs"] = {"on": True, "p": 5, "u": "", "v": 91, "by": "tet"}
tet_p = (vp.price(), vm.price_for(1), vm.price_for(30), B.vm_low_day(vm_info))
tet_lbls = (B.qd_badge("prod:gpu-1"), B.qd_badge("vm"), f"{B.xs_emo()} {B.xs_short(5)}", f"{B.xs_emo()} {B.xs_tag(5)}")
ck('xmas_sale_by="tet" (VPS GPU + NVMe): nhãn « Năm mới », không còn « Noel » / « 🎄 »',
   B.xs_ny() and tet_lbls == ("🎉 Năm mới giảm 5%", "🎉 Năm mới giảm 5%", "🎉 Năm mới −5%", "🎉 Năm mới giảm 5%")
   and all("noel" not in s.lower() and "🎄" not in s for s in tet_lbls), tet_lbls)
ck("xmas_sale_by thiếu khoá → vẫn « Noel »; số tiền 2 trường hợp (tet vs thiếu khoá) y hệt nhau",
   noel_lbls == ("🎄 Noel giảm 5%", "🎄 Noel giảm 5%", "🎄 Noel −5%", "🎄 Noel giảm 5%")
   and tet_p == noel_p == (332500, 19000, 684000, 19000.0), (noel_lbls, noel_p, tet_p))
B.EN_UI = _en0 or EN                                 # giao diện tiếng Anh: New Year / Xmas
B._QD["xs"]["by"] = "tet"; en_tet = (B.xs_short(5), B.xs_tag(5), B.xs_sale(5))
B._QD["xs"]["by"] = "noel"; en_noel = (B.xs_short(5), B.xs_tag(5), B.xs_sale(5))
ck("Giao diện tiếng Anh: « New Year » / « Xmas », không lẫn tiếng Việt",
   en_tet == ("New Year −5%", "New Year 5% off", "New Year sale 5% off") and en_noel == ("Xmas −5%", "Xmas 5% off", "Christmas sale 5% off"), (en_tet, en_noel))
B.EN_UI = _en0

# Tắt Noel → giá gốc
B._QD["xs"] = {"on": False, "p": 5, "u": "", "v": 91}
ck("Tắt Noel → về giá gốc (VPS GPU 350.000 · NVMe 20.000 / 720.000 · low_day 20.000)",
   vp.price() == 350000 and vm.price_for(1) == 20000 and vm.price_for(30) == 720000 and B.vm_low_day(vm_info) == 20000.0,
   (vp.price(), vm.price_for(1), vm.price_for(30), B.vm_low_day(vm_info)))

B._QD["xs"] = None
ck("Chưa có cấu hình Noel → về giá gốc",
   vp.price() == 350000 and vm.price_for(1) == 20000 and vm.price_for(30) == 720000)

# G2: làm tròn nửa lên (không banker's rounding)
p50 = {"ctv_status": "approved", "ctv_discount": 50}
ck("G2 ctv(): làm tròn nửa lên (0.5→1 · 2.5→3 · 4.5→5)",
   B.ctv(p50, 1) == 1 and B.ctv(p50, 5) == 3 and B.ctv(p50, 9) == 5,
   (B.ctv(p50, 1), B.ctv(p50, 5), B.ctv(p50, 9)))
ck("G2 vm_r1k(): làm tròn nửa lên (500→1000 · 2500→3000 · 4500→5000)",
   B.vm_r1k(500) == 1000 and B.vm_r1k(2500) == 3000 and B.vm_r1k(4500) == 5000,
   (B.vm_r1k(500), B.vm_r1k(2500), B.vm_r1k(4500)))

# Bản dịch tiếng Anh cho các chuỗi Noel mới trên PC
en_samples = [
    "🎄 Noel giảm 5%",
    "🎄 Noel giảm 5%  −17.500đ",
    "🎄 Noel −5%",
]
bad_en = [(s, EN.tr(s)) for s in en_samples if EN.has_vi(EN.tr(s)) or EN.tr(s) == s]
ck("bluepc_en.py dịch đủ mọi chuỗi Noel mới trên PC", not bad_en, bad_en)

shutil.rmtree(td, ignore_errors=True)
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

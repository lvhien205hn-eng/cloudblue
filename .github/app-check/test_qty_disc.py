# -*- coding: utf-8 -*-
"""05/12 · G · Giảm giá theo số lượng (settings.data.qty_disc · kích hoạt khi settings.data.qty_disc_v >= 86).
   Kiểm logic web (node), app PC (bluepc + bluepc_en), kiểm tĩnh app Android (và SQL v86 nếu có trên máy).
   Chạy:  python .github/app-check/test_qty_disc.py [thư mục gốc repo]"""
import json, os, re, shutil, subprocess, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
JD = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
QD_J = open(os.path.join(JD, "QtyDisc.java"), encoding="utf-8").read()
RP_J = open(os.path.join(JD, "RealPhone.java"), encoding="utf-8").read()
MA_J = open(os.path.join(JD, "MainActivity.java"), encoding="utf-8").read()
TR_J = open(os.path.join(JD, "Tiers.java"), encoding="utf-8").read()

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

# Bảng ca kiểm chung cho Web JS + PC Python:
# (v: qty_disc_v, cfg: qty_disc map, key, qty, expected_pct)
PCT_CASES = [
    # không bậc
    (86, None, "real", 5, 0),
    (86, {}, "real", 5, 0),
    (86, {"real": []}, "real", 5, 0),
    (86, {"cp": [{"q": 5, "p": 10}]}, "real", 5, 0),
    # 1 bậc: dưới ngưỡng / đúng ngưỡng / trên ngưỡng
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 1, 0),
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 4, 0),
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 5, 10),
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 12, 10),
    # nhiều bậc (chưa sắp thứ tự): chọn bậc q lớn nhất <= qty, không cộng dồn
    (86, {"cp": [{"q": 10, "p": 12}, {"q": 3, "p": 5}]}, "cp", 2, 0),
    (86, {"cp": [{"q": 10, "p": 12}, {"q": 3, "p": 5}]}, "cp", 3, 5),
    (86, {"cp": [{"q": 10, "p": 12}, {"q": 3, "p": 5}]}, "cp", 9, 5),
    (86, {"cp": [{"q": 10, "p": 12}, {"q": 3, "p": 5}]}, "cp", 10, 12),
    (86, {"cp": [{"q": 10, "p": 12}, {"q": 3, "p": 5}]}, "cp", 50, 12),
    # trùng q → giữ bậc sau
    (86, {"px": [{"q": 5, "p": 10}, {"q": 5, "p": 15}]}, "px", 5, 15),
    # tối đa 5 bậc (sắp q tăng dần, lấy 5 bậc đầu)
    (86, {"px": [{"q": 2, "p": 2}, {"q": 3, "p": 3}, {"q": 4, "p": 4}, {"q": 5, "p": 5}, {"q": 6, "p": 6}, {"q": 10, "p": 20}]}, "px", 10, 6),
    # bậc sai bị bỏ (q < 2, q > 999999999, p < 1, p > 90, chữ, số lẻ, null, bool)
    (86, {"prod:abc": [
        {"q": 1, "p": 10}, {"q": 0, "p": 10}, {"q": -3, "p": 10}, {"q": 1000000000, "p": 10},
        {"q": 5, "p": 0}, {"q": 5, "p": 91}, {"q": 5, "p": 100},
        {"q": "5", "p": 10}, {"q": "abc", "p": 10}, {"q": 5, "p": "10"}, {"q": 2.5, "p": 10},
        {"q": True, "p": 10}, None, "bad",
        {"q": 4, "p": 8}
    ]}, "prod:abc", 5, 8),
    (86, {"prod:bad": [{"q": 1, "p": 10}, {"q": 3, "p": 95}, {"q": "x", "p": 5}]}, "prod:bad", 10, 0),
    # biên hợp lệ: q=2, q=5500 (07/12 bỏ trần 1000), q=999999999, p=1, p=90
    (86, {"cp": [{"q": 2, "p": 1}, {"q": 1000, "p": 90}]}, "cp", 2, 1),
    (86, {"cp": [{"q": 2, "p": 1}, {"q": 1000, "p": 90}]}, "cp", 1000, 90),
    (86, {"clone": [{"q": 5500, "p": 10}]}, "clone", 5499, 0),
    (86, {"clone": [{"q": 5500, "p": 10}]}, "clone", 5500, 10),
    (86, {"clone": [{"q": 5500, "p": 10}, {"q": 999999999, "p": 20}]}, "clone", 999999999, 20),
    # qty_disc_v thiếu / < 86 → 0% mọi nơi
    (None, {"real": [{"q": 2, "p": 10}]}, "real", 5, 0),
    (0, {"real": [{"q": 2, "p": 10}]}, "real", 5, 0),
    (85, {"real": [{"q": 2, "p": 10}]}, "real", 5, 0),
    ("abc", {"real": [{"q": 2, "p": 10}]}, "real", 5, 0),
    # qty_disc_v > 86 vẫn bật
    (87, {"real": [{"q": 2, "p": 10}]}, "real", 5, 10),
]

# Làm tròn xuống đồng: (v, cfg, key, qty, subtotal, expected_total)
APPLY_CASES = [
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 5, 10001, 9000),      # floor(10001 * 90 / 100) = 9000
    (86, {"real": [{"q": 5, "p": 30}]}, "real", 5, 30000, 21000),     # không lệch số thực 20999
    (86, {"real": [{"q": 3, "p": 5}]}, "real", 3, 999, 949),          # floor(999 * 95 / 100) = 949
    (86, {"real": [{"q": 5, "p": 10}]}, "real", 4, 10001, 10001),     # dưới ngưỡng giữ nguyên
    (None, {"real": [{"q": 5, "p": 10}]}, "real", 5, 10001, 10001),   # thiếu qty_disc_v giữ nguyên
]

print("1. web — trích hàm qd* và chạy bằng node")
web_lf = WEB.replace("\r\n", "\n")
m = re.search(r"const qdOn = \(\) => .*?\nfunction qdLow\(v, key\) \{.*?\n\}", web_lf, re.S)
ck("có đủ bộ hàm qdOn / qdRawTiers / qdTiers / qdPct / qdBest / qdNext / qdApply / qdLow", bool(m))
node = shutil.which("node")
if m and node:
    js = (
        "let SITE = {};\n" + m.group(0) + "\n"
        "const PC = " + json.dumps(PCT_CASES) + ";\n"
        "const AC = " + json.dumps(APPLY_CASES) + ";\n"
        "const pOut = PC.map(([v, cfg, k, q]) => { SITE = v === null ? { qty_disc: cfg } : { qty_disc_v: v, qty_disc: cfg }; return qdPct(k, q); });\n"
        "const aOut = AC.map(([v, cfg, k, q, sub]) => { SITE = v === null ? { qty_disc: cfg } : { qty_disc_v: v, qty_disc: cfg }; return qdApply(sub, k, q); });\n"
        "SITE = { qty_disc_v: 86, qty_disc: { cp: [{ q: 3, p: 5 }, { q: 10, p: 12 }] } };\n"
        "const bOn = qdBest('cp'); const loOn = qdLow(10000, 'cp'); const nxOn = qdNext('cp', 3);\n"
        "SITE = { qty_disc: { cp: [{ q: 3, p: 5 }, { q: 10, p: 12 }] } };\n"
        "const bOff = qdBest('cp'); const loOff = qdLow(10000, 'cp');\n"
        "console.log(JSON.stringify({ pOut, aOut, bOn, loOn, nxOn, bOff, loOff }));\n"
    )
    d = tempfile.mkdtemp(); f = os.path.join(d, "t.js"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run([node, f], capture_output=True, text=True, encoding="utf-8")
    res = json.loads(r.stdout) if r.returncode == 0 and r.stdout else r.stderr
    shutil.rmtree(d, ignore_errors=True)
    ck("web qdPct() đúng mọi ca (không bậc / 1 bậc / nhiều bậc / trùng q / max 5 / bậc sai / thiếu v86)",
       isinstance(res, dict) and res.get("pOut") == [c[4] for c in PCT_CASES], res)
    ck("web qdApply() làm tròn xuống đồng chính xác",
       isinstance(res, dict) and res.get("aOut") == [c[5] for c in APPLY_CASES], res)
    ck("web qdBest / qdLow / qdNext đúng khi bật v86 và tắt khi thiếu v86",
       isinstance(res, dict) and res.get("bOn") == {"q": 10, "p": 12} and res.get("loOn") == 8800
       and res.get("nxOn") == {"q": 10, "p": 12} and res.get("bOff") is None and res.get("loOff") == 10000, res)
else:
    ck("chạy node cho web qd*", False, "thiếu node hoặc không trích được hàm")

print("2. web — giao diện admin + khách")
ck("admin có tab 🏷️ Giảm theo số lượng + khung #pane-qtydisc + cảnh báo vàng khi thiếu v86",
   'data-tab="qtydisc"' in WEB and 'id="pane-qtydisc"' in WEB and 'id="qda-warn"' in WEB
   and "Cần chạy SQL v86 thì khách mới được giảm" in WEB and "saveSettings({ qty_disc: out }" in WEB)
ck("admin nằm trong nhóm Bán hàng (ADMNAV) + kiểm giới hạn ≥ 2 (không trần 1000) / 1–90 / tối đa 5 bậc",
   '["ord", "prod", "qtydisc", "promo"]' in WEB and "Số lượng từ phải là số nguyên từ 2 trở lên" in WEB and "+qs > 1000" not in WEB
   and "Giảm % phải là số nguyên 1–90" in WEB and "tối đa 5 bậc" in WEB)
ck("khách: thẻ + hộp mua của ĐT đám mây, Máy thật, Proxy, sản phẩm thường đều gắn qdLow / qdApply / qdBadgeHtml",
   'qdLow(m3From(), "cp")' in WEB and 'qdApply(price, "cp"' in WEB
   and 'qdLow(lowDay(), "real")' in WEB and 'qdApply(sub0, "real", qty)' in WEB
   and 'qdLow(lowDay(), "px")' in WEB and 'qdApply(sub0, "px", b.q)' in WEB
   and 'prodQdKey(p)' in WEB and 'window.isAutoPc = autoP;' in WEB)

print("3. app Android — kiểm tĩnh")
ck("QtyDisc.java tải đúng settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v, nhớ 60 giây, bật khi ver >= 86",
   'Api.get("settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v,xs:data->xmas_sale,xp:data->xmas_sale_pct,xu:data->xmas_sale_until,xv:data->xmas_sale_v,xb:data->xmas_sale_by,xr:data->xmas_sale_renew_v")' in QD_J
   and "60_000L" in QD_J and "ver >= 86" in QD_J and "(s * (100L - p)) / 100L" in QD_J)
ck("QtyDisc.java kiểm giới hạn 2–999999999 / 1–90 / tối đa 5 bậc / bỏ chữ / trùng q giữ bậc sau (TreeMap)",
   "q < 2 || q > 999999999 || p < 1 || p > 90" in QD_J and "out.size() >= 5" in QD_J
   and "o instanceof Number" in QD_J and "TreeMap" in QD_J and "Ui.L(" in QD_J)
ck("RealPhone.java áp QtyDisc cho thẻ + chip + hộp đặt + xác nhận",
   "QtyDisc.fetch(false)" in RP_J and 'QtyDisc.badge("real")' in RP_J
   and 'QtyDisc.low(lowDay(), "real")' in RP_J and 'QtyDisc.apply(sub0, "real", qty[0])' in RP_J
   and 'QtyDisc.hint("real", qty[0], sub0)' in RP_J)
ck("MainActivity.java áp QtyDisc cho trang Thuê máy + hộp đặt ĐT đám mây",
   "QtyDisc.load(this::qdChanged)" in MA_J and 'QtyDisc.badge("cp")' in MA_J
   and 'QtyDisc.apply(sub0, "cp", sQty)' in MA_J and 'QtyDisc.hint("cp", sQty, sub0)' in MA_J)
ck("11/12k · #95: thẻ gói ĐT đám mây hiện giá GỐC / ngày như web — không \"từ\", không trừ bậc giảm cao nhất / Noel",
   "Tiers.Card cd = new Tiers.Card(this, t, perDay(t.ram, t.cpu), ands, busy," in MA_J and 'QtyDisc.low(perDay(t.ram, t.cpu), "cp")' not in MA_J
   and "TextView p = Ui.text(c, Ui.vnd(perDay), 17, Ui.MONEY, true);" in TR_J and 'QtyDisc.best("cp")' not in TR_J)

print("4. app PC — logic + REST + hộp thuê + bản dịch tiếng Anh")
PCS = open(os.path.join(ROOT, "pc-client", "bluepc.py"), encoding="utf-8").read()
ck("11/12k · #95: app PC thẻ gói ĐT đám mây hiện giá GỐC / ngày như web (không \"từ\", không trừ bậc giảm cao nhất / Noel)",
   'per = per_day(self.dlg.pr, t["ram"], t["cpu"])' in PCS and 'per = qd_low(per0, "cp")' not in PCS
   and 'text=vnd(per), font=(FONT, 13, "bold")' in PCS and 'text=f"≈ {vnd(per * 30)} / 30 ngày"' in PCS)
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
d = tempfile.mkdtemp(); os.environ["APPDATA"] = d; os.environ["HOME"] = d
os.makedirs(os.path.join(d, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN

pc_p = []
for v, cfg, k, q, _exp in PCT_CASES:
    B._QD.update({"t": 9e9, "q": cfg, "v": 0 if v is None else v})
    pc_p.append(B.qd_pct(k, q))
ck("PC qd_pct() đúng mọi ca", pc_p == [c[4] for c in PCT_CASES], pc_p)

pc_a = []
for v, cfg, k, q, sub, _exp in APPLY_CASES:
    B._QD.update({"t": 9e9, "q": cfg, "v": 0 if v is None else v})
    pc_a.append(B.qd_apply(sub, k, q))
ck("PC qd_apply() làm tròn xuống đồng đúng mọi ca", pc_a == [c[5] for c in APPLY_CASES], pc_a)

B._QD.update({"t": 9e9, "q": {"cp": [{"q": 3, "p": 5}, {"q": 10, "p": 12}]}, "v": 86})
ck("PC qd_best / qd_low / qd_next đúng khi bật v86",
   B.qd_best("cp") == (10, 12) and B.qd_low(10000, "cp") == 8800.0 and B.qd_next("cp", 3) == (10, 12))
B._QD.update({"t": 9e9, "q": {"cp": [{"q": 3, "p": 5}, {"q": 10, "p": 12}]}, "v": 0})
ck("PC qd_best / qd_low tắt khi thiếu v86", B.qd_best("cp") is None and B.qd_low(10000, "cp") == 10000.0)

class MockAuth:
    def __init__(self, row): self.row = row; self.calls = []
    def rest(self, path): self.calls.append(path); return [self.row]
class MockApp: pass
ma = MockApp(); ma.auth = MockAuth({"q": {"real": [{"q": 2, "p": 5}]}, "v": 86})
B._QD.update({"t": 0.0, "q": None, "v": 0})
B.qd_load(ma, True); B.qd_load(ma, False)
ck("PC qd_load tải đúng REST settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v và nhớ 60 giây",
   ma.auth.calls == ["settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v,xs:data->xmas_sale,xp:data->xmas_sale_pct,xu:data->xmas_sale_until,xv:data->xmas_sale_v,xb:data->xmas_sale_by,xr:data->xmas_sale_renew_v"]
   and B.qd_pct("real", 2) == 5, (ma.auth.calls, B._QD))

# Kiểm tra RealOrderDlg & OrderDlg tính giá khớp thứ tự CTV -> qty_disc (làm tròn xuống)
md = {"id": "s10", "name": "Galaxy S10", "android": "12", "ram": 8, "price_day": 6000, "stock": 5}
dl = object.__new__(B.RealOrderDlg)
dl.ms, dl.m, dl.days, dl.qty, dl.adm, dl.mx, dl.promo, dl.bpay = [md], "s10", 3, 2, False, 90, None, None
dl.prof = {"balance": 500000, "ctv_status": "approved", "ctv_discount": 10}
# 6000 * 3 * 2 = 36000 -> CTV -10% = 32400 -> qty_disc -5% = floor(32400 * 95 / 100) = 30780
ck("RealOrderDlg: CTV −10% rồi giảm SL −5% → 30.780đ", dl.price_raw() == 32400 and dl.price() == 30780 and dl.pay() == (30780, 30780, 0, 30780), dl.pay())
B._QD["v"] = 0
ck("RealOrderDlg: thiếu v86 → giữ nguyên giá 32.400đ", dl.price() == 32400)

B._QD.update({"t": 9e9, "q": {"cp": [{"q": 3, "p": 10}]}, "v": 86})
od = object.__new__(B.OrderDlg)
od.pr = {"price_ram_gb_day": 1000, "price_cpu_day": 1000}
od.prof = {"balance": 500000}
od.s = {"ram": 2, "cpu": 2, "days": 1, "qty": 3, "free": False}
# (2*1000 + 2*1000) * 1 * 3 = 12000 -> -10% = 10800
ck("OrderDlg (ĐT đám mây): 3 máy giảm 10% → 10.800đ (máy miễn phí vẫn 0đ)",
   od.price_raw() == 12000 and od.price() == 10800 and (od.s.update({"free": True}) or od.price() == 0), (od.price_raw(), od.price()))

# 07/12 · 🎄 Giảm giá Noel (SQL v91) — gộp với giảm theo số lượng: 100 − (100 − a)·(100 − b)/100, trần 90
B._QD.update({"t": 9e9, "q": {"cp": [{"q": 2, "p": 10}]}, "v": 86, "xs": {"on": True, "p": 25, "u": "", "v": 91}})
ck("PC Noel: 1 máy −25%, 2 máy (bậc 10%) → 33%, qd_low/qd_apply/nhãn/gợi ý",
   B.qd_pct("cp", 1) == 25 and B.qd_pct("cp", 2) == 33 and B.qd_apply(10000, "cp", 1) == 7500 and B.qd_low(10000, "cp") == 6700.0
   and B.qd_badge("cp").startswith("🎄 Noel giảm 25%") and B.qd_hint("cp", 2, 10000).startswith("🎄 Giảm giá Noel 25% + mua nhiều 10%: −3.300"),
   (B.qd_pct("cp", 1), B.qd_pct("cp", 2), B.qd_low(10000, "cp"), B.qd_badge("cp"), B.qd_hint("cp", 2, 10000)))
for xs, want, why in (({"on": True, "p": 25, "u": "", "v": None}, 0, "máy chủ chưa có v91"), ({"on": False, "p": 25, "u": "", "v": 91}, 0, "tắt"),
                      ({"on": True, "p": 25, "u": "2000-01-01", "v": 91}, 0, "quá ngày"), ({"on": True, "p": "abc", "u": "", "v": 91}, 25, "% sai → 25"),
                      ({"on": True, "p": 95, "u": "", "v": 91}, 90, "trần 90"), ({"on": True, "p": 40.0, "u": "2099-12-31", "v": "91"}, 40, "40% còn hạn")):
    B._QD["xs"] = xs
    ck("PC Noel: " + why, B.xs_pct("cp") == want, B.xs_pct("cp"))
# Nhãn theo mùa xmas_sale_by: "tet" → Năm mới (không còn Noel); thiếu khoá / "noel" / khác → Noel; số tiền y hệt nhau
_en0 = B.EN_UI; B.EN_UI = None                      # máy kiểm GitHub chạy tiếng Anh → ép tiếng Việt cho mấy ca nhãn
B._QD.update({"t": 9e9, "q": {"cp": [{"q": 2, "p": 10}]}, "v": 86, "xs": {"on": True, "p": 25, "u": "", "v": 91}})
noel_nums = (B.qd_pct("cp", 1), B.qd_pct("cp", 2), B.qd_apply(10000, "cp", 1), B.qd_apply(10000, "cp", 2), B.qd_low(10000, "cp"))
noel_b, noel_h = B.qd_badge("cp"), B.qd_hint("cp", 2, 10000)
B._QD["xs"] = {"on": True, "p": 25, "u": "", "v": 91, "by": "tet"}
tet_nums = (B.qd_pct("cp", 1), B.qd_pct("cp", 2), B.qd_apply(10000, "cp", 1), B.qd_apply(10000, "cp", 2), B.qd_low(10000, "cp"))
tet_b, tet_h = B.qd_badge("cp"), B.qd_hint("cp", 2, 10000)
ck('PC xmas_sale_by="tet": nhãn « Năm mới », không còn « Noel » / « 🎄 »',
   B.xs_ny() and B.xs_emo() == "🎉"
   and tet_b.startswith("🎉 Năm mới giảm 25%") and tet_h.startswith("🎉 Giảm giá năm mới 25% + mua nhiều 10%: −3.300")
   and "Năm mới" in B.xs_tag(25) and "Năm mới" in B.xs_short(25) and "năm mới" in B.xs_sale(25)
   and all("noel" not in s.lower() and "🎄" not in s for s in (tet_b, tet_h, B.xs_tag(25), B.xs_short(25), B.xs_sale(25))),
   (tet_b, tet_h, B.xs_tag(25), B.xs_short(25), B.xs_sale(25)))
ck("PC xmas_sale_by: thiếu khoá / 'noel' / giá trị khác → vẫn « Noel », số tiền y hệt « tet »",
   noel_b.startswith("🎄 Noel giảm 25%") and noel_h.startswith("🎄 Giảm giá Noel 25% + mua nhiều 10%: −3.300")
   and tet_nums == noel_nums
   and all((B._QD.__setitem__("xs", {"on": True, "p": 25, "u": "", "v": 91, "by": bv}) or (not B.xs_ny() and B.qd_badge("cp").startswith("🎄 Noel giảm 25%")))
           for bv in (None, "", "noel", "other")),
   (noel_nums, tet_nums, noel_b, noel_h))
B.EN_UI = _en0
ma2 = MockApp(); ma2.auth = MockAuth({"q": None, "v": 0, "xs": True, "xp": 25, "xu": "", "xv": 91, "xb": "tet"})
B._QD.update({"t": 0.0, "q": None, "v": 0, "xs": None})
B.qd_load(ma2, True)
ck('PC qd_load lưu _QD["xs"]["by"] = "tet" và bật xs_ny()',
   (B._QD.get("xs") or {}).get("by") == "tet" and B.xs_ny(), B._QD.get("xs"))

B._QD["xs"] = None
ck("Android QtyDisc có xs() / join() / xsNy / xsEmo / xsTag / xsShort / xsSale + sig() theo xsNy",
   all(k in QD_J for k in ("static int xs(String key)", "static int join(int a, int b)", "return x > 0 ? join(pct, x) : pct;",
                           "static volatile boolean xsNy = false;", 'xsNy = "tet".equals(xb);', "xsNy ? 1 : 0",
                           "static String xsEmo()", "static String xsTag(int p)", "static String xsShort(int p)", "static String xsSale(int p)",
                           "Năm mới giảm ", "Noel giảm ", "Giảm giá năm mới ", "Giảm giá Noel ", "!(xsVer >= 91)")))

en_samples = [
    "🏷️ Mua ≥ 5 giảm 10%",
    "🏷️ Mua nhiều giảm đến 12%",
    "🏷️ Giảm 10% (mua ≥ 5): −25.000đ",
    "🏷️ Giảm 10% (mua ≥ 5)",
    "💡 Mua thêm 2 để được giảm 12%",
    "🎄 Noel giảm 25%",
    "🎄 Noel giảm 25%  ·  🏷️ Mua ≥ 2 giảm 10%",
    "🎄 Giảm giá Noel 25%: −2.500đ",
    "🎄 Giảm giá Noel 25% + mua nhiều 10%: −3.300đ  ·  💡 Mua thêm 2 để được giảm 12%",
    "🏷️ Giảm 10% (mua ≥ 5): −25.000đ  ·  💡 Mua thêm 2 để được giảm 12%",
    "🏷️ Giảm số lượng: −15.000đ",
    "từ 5.400đ",
    "≈ từ 162.000đ / 30 ngày",
    "Galaxy S10\nAndroid 12 · 8GB · từ 5.400đ/ngày · còn 2 máy",
    "Galaxy S9\nAndroid 10 · 4GB · từ 4.500đ/ngày · hết máy",
]
bad_en = [(s, EN.tr(s)) for s in en_samples if EN.has_vi(EN.tr(s))]
ck("bản dịch tiếng Anh bluepc_en.py phủ đủ mọi chuỗi mới (has_vi = False)", not bad_en, bad_en)

B._QD.update({"t": 9e9, "q": {"cp": [{"q": 2, "p": 10}]}, "v": 86, "xs": {"on": True, "p": 25, "u": "", "v": 91, "by": "tet"}})
tet_en_raw = [
    B.qd_badge("cp"),
    B.qd_hint("cp", 2, 10000),
    B.qd_hint("cp", 1, 10000),
    B.qd_badge("vm"),
    B.qd_hint("vm", 1, 10000),
    B.qd_hint("vm", 1, 0),
]
tet_en_out = [(s, EN.tr(s)) for s in tet_en_raw]
B._QD["xs"] = None
ck('bluepc_en dịch qd_badge & qd_hint khi xmas_sale_by="tet" (có và không có mua nhiều) sang « New Year »',
   all("New Year" in t and "Năm mới" not in t and "năm mới" not in t and "Giảm giá" not in t and not EN.has_vi(t)
       for _, t in tet_en_out),
   tet_en_out)
shutil.rmtree(d, ignore_errors=True)

sql_path = r"E:\file cua ai\KET_QUA\cloudblue-v86-giam-gia-theo-so-luong.sql"
if os.path.isfile(sql_path):
    print("5. SQL v86 — kiểm tĩnh file cục bộ")
    SQL = open(sql_path, encoding="utf-8").read()
    ck("SQL v86 có public._qty_disc_pct + _qty_disc_apply + dấu -- v86 + câu update qty_disc_v",
       "create or replace function public._qty_disc_pct(p_key text, p_qty int)" in SQL.lower()
       and "create or replace function public._qty_disc_apply(" in SQL.lower()
       and "-- v86" in SQL and '"qty_disc_v": 86' in SQL)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""05/12 · Máy thật (BlueReal): công tắc "Đang cho thuê" hiện rõ + gạt là lưu, công tắc Bán từng mẫu gạt là lưu,
   ô "Số lượng hiện" (admin tự nhập, settings.real_qty) — web + app Android + app PC cùng hiện "còn N máy" theo số đó.
   Quy tắc: trống = số máy thật · 0 = hết máy · máy thật hết → luôn hết máy · số máy tối đa / đơn vẫn theo máy thật.
   Chạy:  python test_real_qty.py [thư mục gốc repo]"""
import json, os, re, subprocess, sys, tempfile, shutil
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
WEB = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
JD = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
RP = open(os.path.join(JD, "RealPhone.java"), encoding="utf-8").read()
MA = open(os.path.join(JD, "MainActivity.java"), encoding="utf-8").read()

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

CASES = [  # (stock thật, real_qty map, mã mẫu, số mong đợi)
    (3, None, "s10", 3), (3, {}, "s10", 3), (3, {"s10": 15}, "s10", 15), (3, {"s10": 0}, "s10", 0),
    (0, {"s10": 15}, "s10", 0), (2, {"s9": 7}, "s10", 2), (2, {"s10": ""}, "s10", 2), (2, {"s10": "9"}, "s10", 9),
    (2, {"s10": -4}, "s10", 0), (2, {"s10": "abc"}, "s10", 2),
]

print("1. web — khách thấy số lượng hiện")
m = re.search(r"  const qtyOf = id => \{.*?\n.*?\};\n  const shown = m => \{.*?\};", WEB.replace("\r\n", "\n"), re.S)
ck("có hàm qtyOf + shown (đọc SITE.real_qty)", bool(m))
node = shutil.which("node")
if m and node:
    js = "const N = v => +v || 0;\nlet SITE = null;\n" + m.group(0) + "\nconst C = " + json.dumps(CASES) + ";\n" + \
         "console.log(JSON.stringify(C.map(([st, q, id]) => { SITE = q === null ? {} : { real_qty: q }; return shown({ id, stock: st }); })));"
    d = tempfile.mkdtemp(); f = os.path.join(d, "t.js"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run([node, f], capture_output=True, text=True, encoding="utf-8")
    got = json.loads(r.stdout or "null") if r.returncode == 0 else r.stderr
    ck("web shown() đúng mọi ca (trống / số / 0 / thật hết / mẫu khác / chuỗi / âm / chữ)", got == [c[3] for c in CASES], got)
    shutil.rmtree(d, ignore_errors=True)
ck("thẻ sản phẩm hiện 'Còn N máy' theo tổng số hiện", 'L(`Còn ${stock()} máy`, `${stock()} left`)' in WEB)
ck("hộp thuê: hết máy theo số hiện, tối đa / đơn vẫn theo máy thật",
   "const so = !shown(x)" in WEB and "L(`Còn ${shown(x)} máy`" in WEB and "N(md().stock) || 1" in WEB)

print("2. web — admin")
ck("công tắc Đang cho thuê đúng kiểu gạt (có <i>) + gạt là lưu real_on",
   '<span class="sw bl"><input type="checkbox" id="rla-on"' in WEB and '$i("rla-on").onchange' in WEB
   and 'saveSettings({ real_on: on ? "true" : "false" }' in WEB and '<label class="sw"><input type="checkbox" id="rla-on"' not in WEB)
ck("lưu lỗi → công tắc trả về như cũ", '$i("rla-on").checked = !on; return;' in WEB)
ck("công tắc Bán từng mẫu đúng kiểu gạt + gạt là lưu (admin_real_model_save {id, active})",
   '<span class="sw bl"><input type="checkbox" data-k="active"' in WEB and "[data-rlmod] [data-k=\"active\"]" in WEB
   and '{ p: { id, active: false } }' in WEB and re.search(r'const p = \{ id, active: true \}', WEB) is not None)   # 31/12 #542: bật thì kiểm giá trước
ck("cột Số lượng hiện + lưu vào settings.real_qty (đọc mới từ DB, trống = xoá khoá)",
   '<th class="num">Số lượng hiện</th>' in WEB and 'data-k="qty"' in WEB and "saveSettings({ real_qty: qm }" in WEB
   and 'if (qv === "") delete qm[body.id]; else qm[body.id] = +qv;' in WEB and '!/^\\d{1,6}$/.test(qv)' in WEB)

print("3. app Android")
ck("tải settings.real_qty cùng lúc tải danh mục", 'Api.get("settings?id=eq.1&select=q:data->real_qty")' in RP and "qtyMap" in RP)
ck("shown(): trống = thật · số = số đó · thật hết = 0", "static int shown(JSONObject m)" in RP and "if (r <= 0) return 0;" in RP)
ck("thẻ + hộp thuê dùng shown(), tối đa / đơn vẫn theo stock thật",
   'Ui.L("Còn " + st + " máy", st + " left")' in RP and RP.count("int s = shown(m);") == 2
   and "boolean out = shown(md) <= 0 && !admin;" in RP and 'Math.min(10, md.optInt("stock", 0))' in RP)
ck("admin đổi số → trang Thuê máy vẽ lại", 'String.valueOf(RealPhone.cat) + "|" + RealPhone.qtyMap' in MA)

print("4. app PC")
sys.path.insert(0, os.path.join(ROOT, "pc-client"))
d = tempfile.mkdtemp(); os.environ["APPDATA"] = d; os.environ["HOME"] = d
os.makedirs(os.path.join(d, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
res = []
for st, q, mid, exp in CASES:
    B._REAL_CAT["q"] = q; res.append(B.real_shown({"id": mid, "stock": st}))
ck("real_shown() đúng mọi ca", res == [c[3] for c in CASES], res)

class Auth:
    def __init__(self, q): self.q = q; self.calls = []
    def rpc(self, fn, a): self.calls.append(fn); return {"on": True, "models": [{"id": "s10", "stock": 1, "price_day": 5000}]}
    def rest(self, path): self.calls.append(path); return [{"q": self.q}]
class App: pass
a = App(); a.auth = Auth({"s10": 12})
B._REAL_CAT.update({"t": 0.0, "v": None, "q": None})
c = B.real_catalog(a, True)
ck("real_catalog tải thêm settings.real_qty", "settings?id=eq.1&select=q:data->real_qty" in a.auth.calls and B._REAL_CAT["q"] == {"s10": 12}
   and B.real_shown(c["models"][0]) == 12, (a.auth.calls, B._REAL_CAT))
a.auth = Auth("rác"); B.real_catalog(a, True)
ck("settings hỏng → bỏ qua (hiện số thật)", B._REAL_CAT["q"] is None and B.real_shown({"id": "s10", "stock": 2}) == 2)
SRC = open(B.__file__, encoding="utf-8").read()
ck("admin TẮT cho thuê → hộp thuê PC báo tạm ngừng (admin vẫn vào)", '(self.cat or {}).get("on") is False and not self.adm' in SRC
   and "Tạm ngừng cho thuê máy thật — quay lại sau nhé." in SRC)
ck("chip mẫu + kiểm đơn dùng real_shown, tối đa / đơn vẫn theo stock thật",
   'f"còn {real_shown(m)}' in SRC and "if not real_shown(md) and not self.adm" in SRC
   and 'min(10, int(num(self._md().get("stock"))))' in SRC)
import bluepc_en as EN
ck("có bản tiếng Anh câu tạm ngừng", not EN.has_vi(EN.tr("Tạm ngừng cho thuê máy thật — quay lại sau nhé.")))
shutil.rmtree(d, ignore_errors=True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

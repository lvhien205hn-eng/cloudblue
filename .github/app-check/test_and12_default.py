# -*- coding: utf-8 -*-
"""11/12k · #97 (chủ shop 16:56): web · app Android · app PC đều CHỌN SẴN Android 12 khi thuê điện thoại đám mây — khách hay bấm nhầm
   Android 9 (nhiều app không chạy); muốn 9 / 15 thì khách tự bấm. Bản 12 hết chỗ / bảo trì / không bán → bản đầu tiên còn chỗ (thứ tự admin).
   Kiểm tĩnh + chạy thử đúng biểu thức chọn bản của app PC. Chạy:  python .github/app-check/test_and12_default.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")
WEB = rd("blueroblox-site", "index.html")
AND = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "MainActivity.java")
PC = rd("pc-client", "bluepc.py")
OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])
OLD_TIP = "Chưa chắc thì chọn Android 9"
NEW_TIP = "Chưa chắc thì cứ để Android 12 (đã chọn sẵn) — chạy được nhiều app nhất."

print("1. web (blueroblox-site/index.html)")
ck("const CP_AND_DEF = \"12\"", 'const CP_AND_DEF = "12";' in WEB)
m = re.search(r"function cpAndPick\(\) \{[^\n]*\n(.*?)\n\}", WEB, re.S)
ck("cpAndPick: còn chỗ → 12; 12 hết chỗ → bản đầu còn chỗ; không còn ưu tiên \"9\"",
   m and "return ok.includes(CP_AND_DEF) ? CP_AND_DEF : ok[0] || (l.includes(CP_AND_DEF) ? CP_AND_DEF : l[0]);" in m.group(1) and '"9"' not in m.group(1), m and m.group(1))
ck("mở bảng thuê: cpSel android = CP_AND_DEF rồi cpAndPick()",
   'qty: 1, android: CP_AND_DEF, node: "" };\n  cpSel.android = cpAndPick();' in WEB)
ck("vẽ ô hệ điều hành (2 bản cpAndChips): bản đang chọn không còn bán → cpAndPick (không còn rơi về 9)",
   WEB.count("if (!l0.includes(cpSel.android)) cpSel.android = cpAndPick();") == 2 and 'l0.includes("9") ? "9"' not in WEB)
ck("bấm gói mà bản đang chọn không đủ trần → ưu tiên Android 12 còn chỗ",
   "const ok = ands.find(a => !a.why && a.v === CP_AND_DEF) || ands.find(a => !a.why) || ands[0];" in WEB)
ck("dòng gợi ý khuyên Android 12, bỏ câu khuyên Android 9", NEW_TIP in WEB and OLD_TIP not in WEB)
h = re.search(r"const CP_AND_HINT = \{([^\n]*)\};", WEB)
ck("nhãn ô: 12 'Khuyên dùng', 9 'Bản cũ' (bỏ 'Ổn định · phổ biến')",
   h and '"12": ["Khuyên dùng' in h.group(1) and '"9": ["Bản cũ"' in h.group(1) and "Ổn định" not in h.group(1), h and h.group(1))
ck("đơn gửi (cpBuy + cpBuyTest) lỡ trống bản → Android 12, không còn || \"9\"",
   WEB.count("p_android: cpSel.android || CP_AND_DEF") == 2 and 'p_android: cpSel.android || "9"' not in WEB)
ck("form quà máy của admin mặc định 12", 'a.value = l.includes(cur) ? cur : (l.includes(CP_AND_DEF) ? CP_AND_DEF : l[0]);' in WEB)
ck("biến cpSel ban đầu android \"12\"", 'qty: 1, android: "12", node: "" }, myCloud = []' in WEB)

print("2. app Android (MainActivity.java)")
ck("static final String AND_DEF = \"12\"", 'static final String AND_DEF = "12";' in AND)
m = re.search(r"String andPick\(\) \{\n(.*?)\n    \}", AND, re.S)
ck("andPick: còn chỗ → 12; 12 hết chỗ → bản đầu còn chỗ; không còn ưu tiên \"9\"",
   m and "return ok.contains(AND_DEF) ? AND_DEF : !ok.isEmpty() ? ok.get(0) : l.contains(AND_DEF) ? AND_DEF : l.get(0);" in m.group(1) and '"9"' not in m.group(1), m and m.group(1))
ck("dòng gợi ý bước ① khuyên Android 12, bỏ câu khuyên Android 9", NEW_TIP in AND and OLD_TIP not in AND and "avs.size() > 1 && avs.contains(AND_DEF)" in AND)
ck("nhãn ô: 12 'Khuyên dùng', 9 'Bản cũ'", '"9".equals(v) ? Ui.L("Bản cũ", "Older") : "12".equals(v) ? Ui.L("Khuyên dùng", "Recommended")' in AND and "Ổn định · phổ biến" not in AND)
pt = AND[AND.find("void pickTier("):AND.find("void pickTier(") + 900]
ck("bấm gói mà bản đang chọn không đủ trần → ưu tiên Android 12 còn chỗ",
   "if (ands.contains(AND_DEF) && !busy.contains(AND_DEF)) nv = AND_DEF;" in pt
   and pt.find("for (String v : ands) if (!busy.contains(v)) { nv = v; break; }") < pt.find("if (ands.contains(AND_DEF)"), pt[:500])
ck("đơn gửi lỡ trống bản → andPick() (không còn \"9\")", AND.count('.put("p_android", sAnd.isEmpty() ? andPick() : sAnd)') == 2 and 'sAnd.isEmpty() ? "9"' not in AND)

print("3. app PC (pc-client/bluepc.py)")
ck("AND_DEF = \"12\" ở đầu mô-đun, trước AND_HINT", re.search(r'^AND_DEF = "12"(?=\s)', PC, re.M) is not None and PC.find('AND_DEF = "12"') < PC.find("AND_HINT = {"))
hh = re.search(r"^AND_HINT = \{([^\n]*)\}", PC, re.M)
ck("nhãn ô: 12 'Khuyên dùng · …', 9 'Bản cũ'", hh and '"12": "Khuyên dùng' in hh.group(1) and '"9": "Bản cũ"' in hh.group(1), hh and hh.group(1))
ck("dòng gợi ý khuyên Android 12, bỏ câu khuyên Android 9", NEW_TIP in PC and OLD_TIP not in PC and "if len(avs) > 1 and AND_DEF in avs else" in PC)
ck("không còn chỗ nào ưu tiên \"9\" khi chọn bản", '"9" if "9" in ok' not in PC and '"android": "9"' not in PC and 's["android"] or "9"' not in PC)
# chạy thử đúng các biểu thức của app PC
m1 = re.search(r'\n        self\.s\["android"\] = (AND_DEF if AND_DEF in ok else [^\n#]+?)\s*(#[^\n]*)?\n', PC)
m2 = re.search(r"\n                nv = (AND_DEF if AND_DEF in ok else ok\[0\])\n", PC)
m3 = re.search(r'\n            c = free or ands; s\["android"\] = (AND_DEF if AND_DEF in c else c\[0\])', PC)
ck("tìm được 3 biểu thức chọn bản (mở bảng · tự đổi khi hết chỗ · bấm gói)", m1 and m2 and m3)
if m1 and m2 and m3:
    E = lambda ex, **v: eval(ex, {"AND_DEF": "12"}, v)
    ck("mở bảng: 9,12,15 đủ chỗ → 12 · 12 hết chỗ → 9 · admin xếp 15,12,9 → 12 · không bán 12 → ô đầu · không bản nào còn chỗ → 12 / ô đầu",
       [E(m1.group(1), ok=["9", "12", "15"], avs=["9", "12", "15"]), E(m1.group(1), ok=["9", "15"], avs=["9", "12", "15"]),
        E(m1.group(1), ok=["15", "12", "9"], avs=["15", "12", "9"]), E(m1.group(1), ok=["9", "15"], avs=["9", "15"]),
        E(m1.group(1), ok=[], avs=["9", "12"]), E(m1.group(1), ok=[], avs=["9", "15"])] == ["12", "9", "12", "9", "12", "9"], m1.group(1))
    ck("bản đang chọn hết chỗ → tự đổi: có 12 → 12, không → bản đầu", [E(m2.group(1), ok=["9", "12"]), E(m2.group(1), ok=["15", "9"])] == ["12", "15"])
    ck("bấm gói 16GB: 15,12 đều còn chỗ → 12 · 12 hết chỗ → 15 · cả 2 hết chỗ → 12",
       [E(m3.group(1), c=["15", "12"]), E(m3.group(1), c=["15"]), E(m3.group(1), c=["15", "12"])] == ["12", "15", "12"])
print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

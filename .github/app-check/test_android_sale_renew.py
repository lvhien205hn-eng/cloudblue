# -*- coding: utf-8 -*-
"""02/01 · #172 · App Android: đợt giảm giá áp dụng cả GIA HẠN / NÂNG CẤP / GÓI TEST (SQL v128 · xmas_sale_renew_v >= 128).
   (a) Tính bằng Python cùng công thức SQL v128 / web và so với chạy thật QtyDisc.java nếu có javac/java trong PATH (không có thì kiểm tĩnh).
   (b) Kiểm mọi hộp gia hạn / gói test đều qua QtyDisc.rn ở CẢ chỗ vẽ và chỗ bấm + tải lại QtyDisc.load khi > 60 giây.
   (c) Giá nâng cấp do máy chủ trả (cloudphone_upgrade_quote, vm_my_upgrade p_dry) KHÔNG bị giảm lần hai.
   (d) Chưa có cờ xmas_sale_renew_v >= 128 thì giữ nguyên giá cũ.
   Chạy:  python .github/app-check/test_android_sale_renew.py [thư mục gốc repo]"""
import json, math, os, re, shutil, subprocess, sys, tempfile
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JD = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
QD_J = open(os.path.join(JD, "QtyDisc.java"), encoding="utf-8").read()
MA_J = open(os.path.join(JD, "MainActivity.java"), encoding="utf-8").read()
RP_J = open(os.path.join(JD, "RealPhone.java"), encoding="utf-8").read()
PC_J = open(os.path.join(JD, "PcVps.java"), encoding="utf-8").read()
VM_J = open(os.path.join(JD, "VmNvme.java"), encoding="utf-8").read()

OK = [0, 0]
def ck(name, cond, detail=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(detail)[:400])


def j_round(v):
    """Math.round(double) của Java cho số không âm (0.5 làm tròn lên)."""
    return int(math.floor(v + 0.5)) if v >= 0 else 0


def py_xs_pct(on, ver, pct, until, key):
    if key == "clone":
        return 0
    if not on or not (ver >= 91):
        return 0
    if until == "2000-01-01":
        return 0
    p = int(pct) if re.fullmatch(r"\d{1,2}", str(pct)) else 25
    return max(0, min(90, p))


def py_rn_pct(on, ver, rn_ver, pct, until, key):
    return py_xs_pct(on, ver, pct, until, key) if rn_ver >= 128 else 0


def py_rn(val, on, ver, rn_ver, pct, until, key):
    s = max(0, j_round(val))
    p = py_rn_pct(on, ver, rn_ver, pct, until, key)
    return (s * (100 - p)) // 100 if p > 0 else s


def py_ctv(val, ctv_pct):
    return j_round(val * (100 - ctv_pct) / 100.0) if ctv_pct > 0 else val


# (label, on, xsVer, xsRnVer, xsP, xsUntil, key, val, expected_pct, expected_pay)
CASES = [
    ("chưa có cờ 128 (rnVer=0) → giữ giá cũ",          True,  91,   0, "20", "",           "cp",       100000,  0, 100000),
    ("cờ cũ 127 (< 128) → giữ giá cũ",                 True,  91, 127, "20", "",           "real",      75000,  0,  75000),
    ("đủ cờ 128 · cp −20%",                            True,  91, 128, "20", "",           "cp",       100000, 20,  80000),
    ("đủ cờ 128 · làm tròn xuống đồng (100001 −20%)",  True,  91, 128, "20", "",           "cp",       100001, 20,  80000),
    ("đủ cờ 128 · real −20% lẻ (33333 → 26666)",       True,  91, 128, "20", "",           "real",      33333, 20,  26666),
    ("đủ cờ 128 · vm −25% (99999 → 74999)",            True,  91, 128, "25", "",           "vm",        99999, 25,  74999),
    ("đủ cờ 128 · prod:gpu −20% (250000 → 200000)",    True,  91, 128, "20", "",           "prod:gpu", 250000, 20, 200000),
    ("đủ cờ 128 · clone KHÔNG giảm",                   True,  91, 128, "20", "",           "clone",     50000,  0,  50000),
    ("đủ cờ 129 · gói test 15000 −20% → 12000",        True,  91, 129, "20", "",           "cp",        15000, 20,  12000),
    ("gói test miễn phí 0đ → 0đ",                      True,  91, 128, "20", "",           "cp",            0, 20,      0),
    ("đợt giảm tắt (xsOn=false) → giữ giá cũ",         False, 91, 128, "20", "",           "cp",       100000,  0, 100000),
    ("xsVer < 91 → giữ giá cũ",                        True,  90, 128, "20", "",           "cp",       100000,  0, 100000),
    ("quá hạn (2000-01-01) → giữ giá cũ",              True,  91, 128, "20", "2000-01-01", "cp",       100000,  0, 100000),
    ("còn hạn (2099-12-31) → giảm 20%",                True,  91, 128, "20", "2099-12-31", "cp",        50000, 20,  40000),
]

print("1. Công thức Python (SQL v128) + kiểm thật QtyDisc.java nếu có javac/java")
py_ok = True
for lbl, on, xv, rv, xp, xu, k, v, ep, ea in CASES:
    gp = py_rn_pct(on, xv, rv, xp, xu, k)
    ga = py_rn(v, on, xv, rv, xp, xu, k)
    if gp != ep or ga != ea:
        py_ok = False
        ck("Python: " + lbl, False, f"got ({gp}, {ga}) != ({ep}, {ea})")
ck("Python khớp toàn bộ 14 ca tính rnPct / rn (gồm làm tròn xuống, clone, hết hạn, cờ < 128)", py_ok)

# CTV -> đợt giảm (không cộng dồn %)
ctv_base = py_ctv(100000, 10)  # 90000
ctv_sale = py_rn(ctv_base, True, 91, 128, "20", "", "cp")  # 72000
ck("Thứ tự niêm yết → CTV (−10%) → đợt giảm (−20%): 100.000 → 90.000 → 72.000 (không phải 70.000)",
   ctv_base == 90000 and ctv_sale == 72000, (ctv_base, ctv_sale))

javac = shutil.which("javac")
java = shutil.which("java")
if javac and java:
    print("  (phát hiện javac + java trong PATH — biên dịch và chạy thật QtyDisc.java)")
    tmp = tempfile.mkdtemp()
    try:
        pkg = os.path.join(tmp, "shop", "blueroblox", "app")
        jorg = os.path.join(tmp, "org", "json")
        os.makedirs(pkg, exist_ok=True)
        os.makedirs(jorg, exist_ok=True)
        shutil.copy(os.path.join(JD, "QtyDisc.java"), os.path.join(pkg, "QtyDisc.java"))
        open(os.path.join(jorg, "JSONObject.java"), "w", encoding="utf-8").write(
            "package org.json;\n"
            "import java.util.*;\n"
            "public class JSONObject {\n"
            "  public static final Object NULL = new Object();\n"
            "  final Map<String,Object> m = new HashMap<>();\n"
            "  public JSONObject put(String k, Object v) { m.put(k, v); return this; }\n"
            "  public Object opt(String k) { return m.get(k); }\n"
            "  public int optInt(String k, int d) { Object v = m.get(k); return v instanceof Number ? ((Number)v).intValue() : d; }\n"
            "  public JSONObject optJSONObject(String k) { Object v = m.get(k); return v instanceof JSONObject ? (JSONObject)v : null; }\n"
            "  public JSONArray optJSONArray(String k) { Object v = m.get(k); return v instanceof JSONArray ? (JSONArray)v : null; }\n"
            "}\n"
        )
        open(os.path.join(jorg, "JSONArray.java"), "w", encoding="utf-8").write(
            "package org.json;\n"
            "import java.util.*;\n"
            "public class JSONArray {\n"
            "  final List<Object> l = new ArrayList<>();\n"
            "  public JSONArray put(Object v) { l.add(v); return this; }\n"
            "  public int length() { return l.size(); }\n"
            "  public JSONObject optJSONObject(int i) { Object v = i >= 0 && i < l.size() ? l.get(i) : null; return v instanceof JSONObject ? (JSONObject)v : null; }\n"
            "}\n"
        )
        open(os.path.join(pkg, "Ui.java"), "w", encoding="utf-8").write(
            "package shop.blueroblox.app;\n"
            "import java.text.NumberFormat; import java.util.Locale;\n"
            "public final class Ui {\n"
            "  static boolean VI = true;\n"
            "  static String L(String vi, String en) { return VI ? vi : en; }\n"
            "  static String vnd(double v) { return NumberFormat.getInstance(new Locale(\"vi\", \"VN\")).format(Math.round(v)) + \"đ\"; }\n"
            "}\n"
        )
        open(os.path.join(pkg, "Api.java"), "w", encoding="utf-8").write(
            "package shop.blueroblox.app;\n"
            "import org.json.*;\n"
            "public final class Api {\n"
            "  interface Task<T> { T run() throws Exception; }\n"
            "  interface Ok<T> { void run(T v); }\n"
            "  interface Err { void run(String m); }\n"
            "  static Object stub = null; static String lastPath = \"\";\n"
            "  static Object get(String p) { lastPath = p; return stub; }\n"
            "  static <T> void bg(Task<T> t, Ok<T> ok, Err err) { try { ok.run(t.run()); } catch (Exception e) { err.run(String.valueOf(e)); } }\n"
            "}\n"
        )
        runner = [
            "package shop.blueroblox.app;",
            "import org.json.*;",
            "public class RunTest {",
            "  public static void main(String[] args) {",
            "    JSONObject row = new JSONObject().put(\"xs\", true).put(\"xp\", 20).put(\"xu\", \"\").put(\"xv\", 91).put(\"xb\", \"tet\").put(\"xr\", 128);",
            "    Api.stub = new JSONArray().put(row);",
            "    QtyDisc.fetch(true);",
            "    if (!Api.lastPath.contains(\"xr:data->xmas_sale_renew_v\")) throw new AssertionError(\"bad path: \" + Api.lastPath);",
            "    if (!QtyDisc.rnOn() || QtyDisc.rnPct(\"cp\") != 20) throw new AssertionError(\"fetch xr failed\");",
            "    Ui.VI = true;",
            "    String noteVi = QtyDisc.rnNote(\"cp\");",
            "    String savVi = QtyDisc.rnSave(100000, 80000, \"cp\");",
            "    Ui.VI = false;",
            "    String noteEn = QtyDisc.rnNote(\"cp\");",
            "    Ui.VI = true;",
            "    String sigOn = QtyDisc.sig();",
            "    QtyDisc.xsRnVer = 0;",
            "    String sigOff = QtyDisc.sig();",
            "    if (sigOn.equals(sigOff)) throw new AssertionError(\"sig unchanged: \" + sigOn);",
            "    if (!QtyDisc.rnNote(\"cp\").isEmpty() || !QtyDisc.rnSave(100000, 100000, \"cp\").isEmpty()) throw new AssertionError(\"off not empty\");",
            "    System.out.println(\"NOTES|\" + noteVi + \"|\" + noteEn + \"|\" + savVi);",
        ]
        for idx, (_lbl, on, xv, rv, xp, xu, k, v, _ep, _ea) in enumerate(CASES):
            runner.append(
                f'    QtyDisc.xsOn = {"true" if on else "false"}; QtyDisc.xsVer = {xv}; QtyDisc.xsRnVer = {rv}; '
                f'QtyDisc.xsP = "{xp}"; QtyDisc.xsUntil = "{xu}";'
            )
            runner.append(
                f'    System.out.println("CASE|{idx}|" + QtyDisc.rnPct("{k}") + "|" + Math.round(QtyDisc.rn({v}, "{k}")));'
            )
        runner.append("  }")
        runner.append("}")
        open(os.path.join(pkg, "RunTest.java"), "w", encoding="utf-8").write("\n".join(runner))
        srcs = [
            os.path.join(jorg, "JSONObject.java"),
            os.path.join(jorg, "JSONArray.java"),
            os.path.join(pkg, "Ui.java"),
            os.path.join(pkg, "Api.java"),
            os.path.join(pkg, "QtyDisc.java"),
            os.path.join(pkg, "RunTest.java"),
        ]
        c_res = subprocess.run([javac, "-encoding", "UTF-8", "-d", tmp] + srcs, capture_output=True, text=True, encoding="utf-8", errors="replace")
        ck("javac biên dịch thật QtyDisc.java thành công", c_res.returncode == 0, c_res.stderr)
        if c_res.returncode == 0:
            r_res = subprocess.run([java, "-Dfile.encoding=UTF-8", "-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8", "-cp", tmp, "shop.blueroblox.app.RunTest"], capture_output=True, text=True, encoding="utf-8", errors="replace")
            ck("java chạy thật QtyDisc.java thành công", r_res.returncode == 0, r_res.stderr)
            got = {}
            notes = None
            for ln in r_res.stdout.splitlines():
                if ln.startswith("NOTES|"):
                    notes = ln.split("|")
                elif ln.startswith("CASE|"):
                    _, i, p, a = ln.split("|")
                    got[int(i)] = (int(p), int(a))
            mismatches = []
            for idx, (lbl, _on, _xv, _rv, _xp, _xu, _k, _v, ep, ea) in enumerate(CASES):
                if got.get(idx) != (ep, ea):
                    mismatches.append((lbl, got.get(idx), (ep, ea)))
            ck("Kết quả chạy thật Java khớp 100% Python trên cả 14 ca", not mismatches, mismatches)
            ck("Java rnNote VI/EN & rnSave đúng định dạng",
               notes is not None
               and notes[1] == "🎉 Giảm giá năm mới 20% · áp dụng cả gia hạn"
               and notes[2] == "🎉 New Year sale 20% off · also for renewals"
               and notes[3].startswith("🎉 Năm mới −20%: −"), notes)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
else:
    print("  (không có javac/java trong PATH — chạy kiểm tĩnh cấu trúc QtyDisc.java)")
    ck("QtyDisc.java có xsRnVer + xr:data->xmas_sale_renew_v + sig() chứa rnPct(\"cp\")",
       "static volatile double xsRnVer = 0;" in QD_J
       and "xr:data->xmas_sale_renew_v" in QD_J
       and 'row.opt("xr")' in QD_J
       and 'rnPct("cp")' in QD_J and re.search(r'static String sig\(\).*rnPct\("cp"\)', QD_J))
    ck("QtyDisc.java có đủ rnOn() (>= 128), rnPct(), rn() (qua xsApply / round), rnNote() (VI/EN), rnSave()",
       "static boolean rnOn() { return xsRnVer >= 128; }" in QD_J
       and "static int rnPct(String key) { return rnOn() ? xs(key) : 0; }" in QD_J
       and "static double rn(double v, String key)" in QD_J
       and "rnPct(key) > 0 ? xsApply(v, key) : (double) Math.max(0L, Math.round(v))" in QD_J
       and "static String rnNote(String key)" in QD_J
       and "áp dụng cả gia hạn" in QD_J and "also for renewals" in QD_J
       and "static String rnSave(" in QD_J and "xsEmo()" in QD_J and "xsShort(p)" in QD_J)

print("2. Kiểm mọi hộp gia hạn / gói test đi qua QtyDisc.rn ở CẢ chỗ vẽ và chỗ bấm + tải lại khi cũ > 60s")
# MainActivity.renew
m_ma_rn = re.search(r"void renew\(JSONObject p, int pre\)\s*\{.*?\n    \}", MA_J, re.S)
ck("MainActivity.renew: có khối hàm", bool(m_ma_rn))
if m_ma_rn:
    blk = m_ma_rn.group(0)
    parts = blk.split("ok.setOnClickListener")
    ck("MainActivity.renew: vẽ giá (draw) dùng QtyDisc.rn(..., \"cp\") + rnSave",
       len(parts) == 2 and 'QtyDisc.rn(raw0, "cp")' in parts[0] and 'QtyDisc.rnSave(raw0, total0, "cp")' in parts[0])
    ck("MainActivity.renew: bấm gia hạn (setOnClickListener) dùng QtyDisc.rn(..., \"cp\") + làm mới QtyDisc.load khi > 60s",
       len(parts) == 2 and 'QtyDisc.rn(ctv(perDay(p.optInt("ram"), p.optInt("cpu")) * days[0]), "cp")' in parts[1]
       and "QtyDisc.at > 60_000L" in parts[1] and "QtyDisc.load(" in parts[1])

# MainActivity.quickRenew
m_qr = re.search(r"private View quickRenew\(.*?\n    \}", MA_J, re.S)
ck("MainActivity.quickRenew (+7/+30 ngày trên thẻ máy): Cloud Phone qua QtyDisc.rn(..., \"cp\"), máy thật qua RealPhone.renewPrice",
   bool(m_qr) and 'RealPhone.renewPrice(this, p, d)' in m_qr.group(0)
   and 'QtyDisc.rn(ctv(perDay(p.optInt("ram"), p.optInt("cpu")) * d), "cp")' in m_qr.group(0))

# MainActivity.renderRent — gói test (sTest)
m_rent = re.search(r"void renderRent\(\)\s*\{.*?\n    \}", MA_J, re.S)
ck("MainActivity.renderRent (gói test): đủ 3 chỗ (dòng tổng upd, thẻ chip, nút bấm buy) qua QtyDisc.rn(tp0, \"cp\") và không áp CTV",
   bool(m_rent)
   and m_rent.group(0).count('QtyDisc.rn(tp0, "cp")') >= 3
   and "ctv(tp0)" not in m_rent.group(0) and "ctv(CpTest" not in m_rent.group(0))

# RealPhone.renewPrice + RealPhone.renewSheet
m_rp_pr = re.search(r"static double renewPrice\(.*?\n    \}", RP_J, re.S)
ck("RealPhone.renewPrice dùng QtyDisc.rn(a.ctv(up.total), \"real\")",
   bool(m_rp_pr) and 'QtyDisc.rn(a.ctv(up.total), "real")' in m_rp_pr.group(0))

m_rp_sh = re.search(r"private static void renewSheet\(.*?\n    \}", RP_J, re.S)
ck("RealPhone.renewSheet: có khối hàm", bool(m_rp_sh))
if m_rp_sh:
    blk = m_rp_sh.group(0)
    parts = blk.split("go.setOnClickListener")
    ck("RealPhone.renewSheet: vẽ giá + nhãn nút số ngày qua QtyDisc.rn(..., \"real\") + rnSave",
       len(parts) == 2
       and 'QtyDisc.rn(raw0, "real")' in parts[0]
       and 'QtyDisc.rnSave(raw0, t0, "real")' in parts[0]
       and parts[0].count('QtyDisc.rn(a.ctv(prOpt.total), "real")') >= 2)
    ck("RealPhone.renewSheet: nút bấm dùng QtyDisc.rn(a.ctv(up.total), \"real\") + làm mới QtyDisc.load khi > 60s",
       len(parts) == 2
       and 'QtyDisc.rn(a.ctv(up.total), "real")' in parts[1]
       and "QtyDisc.at > 60_000L" in parts[1] and "QtyDisc.load(" in parts[1])

# PcVps.renewSheet
m_pc_sh = re.search(r"private static void renewSheet\(.*?\n    \}", PC_J, re.S)
ck("PcVps.renewSheet: có khối hàm", bool(m_pc_sh))
if m_pc_sh:
    blk = m_pc_sh.group(0)
    parts = blk.split("ok.setOnClickListener")
    ck("PcVps.renewSheet: vẽ giá dùng QtyDisc.rn(raw0, xsKey()) + rnSave",
       len(parts) == 2 and "QtyDisc.rn(raw0, xsKey())" in parts[0] and "QtyDisc.rnSave(raw0, total, xsKey())" in parts[0])
    ck("PcVps.renewSheet: nút bấm dùng QtyDisc.rn(a.ctv(price), xsKey()) + làm mới QtyDisc.load khi > 60s",
       len(parts) == 2 and "QtyDisc.rn(a.ctv(price), xsKey())" in parts[1]
       and "QtyDisc.at > 60_000L" in parts[1] and "QtyDisc.load(" in parts[1])

# VmNvme.renew
m_vm_rn = re.search(r"private static void renew\(MainActivity a, JSONObject v\)\s*\{.*?\n    \}", VM_J, re.S)
ck("VmNvme.renew: có khối hàm", bool(m_vm_rn))
if m_vm_rn:
    blk = m_vm_rn.group(0)
    parts = blk.split("go.setOnClickListener")
    ck("VmNvme.renew: nhãn nút + dòng tổng qua QtyDisc.rn(..., \"vm\") + rnSave",
       len(parts) == 2
       and 'QtyDisc.rn(raw0, "vm")' in parts[0]
       and 'QtyDisc.rnSave(raw0, t0, "vm")' in parts[0]
       and parts[0].count('QtyDisc.rn(a.ctv(x[1]), "vm")') >= 2)
    ck("VmNvme.renew: nút bấm dùng QtyDisc.rn(a.ctv(p), \"vm\") + làm mới QtyDisc.load khi > 60s",
       len(parts) == 2 and 'QtyDisc.rn(a.ctv(p), "vm")' in parts[1]
       and "QtyDisc.at > 60_000L" in parts[1] and "QtyDisc.load(" in parts[1])

print("3. Giá nâng cấp do máy chủ trả KHÔNG bị giảm lần hai")
m_up = re.search(r"void upgrade\(JSONObject p\)\s*\{.*?\n    \}", MA_J, re.S)
m_upgo = re.search(r"private void upgradeGo\(.*?\n    \}", MA_J, re.S)
m_lq = re.search(r"long localQuote\(.*?\n    \}", MA_J, re.S)
m_uh = re.search(r"String upgradeHow\(.*?\n    \}", MA_J, re.S)
ck("MainActivity.upgrade & upgradeGo: giá cloudphone_upgrade_quote KHÔNG gọi QtyDisc.rn",
   bool(m_up) and bool(m_upgo)
   and "cost[0] = v >= 0 ? v : localQuote(p, qr, qc);" in m_up.group(0)
   and "QtyDisc.rn(" not in m_up.group(0)
   and "QtyDisc.rn(" not in m_upgo.group(0))
ck("MainActivity.localQuote (giá tạm) qua QtyDisc.rn(..., \"cp\") + upgradeHow thêm dòng giảm giá khi rnPct > 0",
   bool(m_lq) and 'QtyDisc.rn(Math.ceil(raw * (100 - pct) / 100), "cp")' in m_lq.group(0)
   and bool(m_uh) and 'QtyDisc.rnPct("cp")' in m_uh.group(0) and "giảm giá năm mới " in m_uh.group(0))

m_vm_up = re.search(r"private static void upgrade\(MainActivity a, JSONObject v\)\s*\{.*?\n    \}", VM_J, re.S)
ck("VmNvme.upgrade (vm_my_upgrade p_dry): price KHÔNG bị giảm lần hai + hiện (giá gốc … −%) khi list_price > price",
   bool(m_vm_up)
   and "QtyDisc.rn(" not in m_vm_up.group(0)
   and 'o.optLong("list_price", 0)' in m_vm_up.group(0)
   and 'o.optInt("sale_pct", 0)' in m_vm_up.group(0)
   and "lp > price[0]" in m_vm_up.group(0)
   and 'Ui.L("giá gốc ", "orig. ")' in m_vm_up.group(0))

print("4. Khi chưa có cờ 128 (rnPct = 0): chữ và số giữ nguyên như bản cũ")
ck("Mọi hiển thị giảm giá đều có điều kiện rỗng khi rnPct = 0 (rnSave/rnNote trả rỗng, upgradeHow kiểm rp > 0)",
   'return p > 0 && sv > 0 ?' in QD_J and ': "";' in QD_J
   and 'return p > 0 ?' in QD_J
   and 'rp > 0 ?' in MA_J)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

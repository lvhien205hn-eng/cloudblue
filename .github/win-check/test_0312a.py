#!/usr/bin/env python3
"""03/12a · 🛡 KHÔNG CÀI BẢN CŨ / MẤT LỚP BẢO VỆ + 🎨 MÀN BỊ GIẢ LẬP VẼ HỎNG + lọc dữ liệu ⚡ CloudBlueClick — thử bằng đồ giả:
   1. cpapi: luật canh hình / chuỗi sự kiện khách gửi sai dạng không làm lỗi, không tính toán nặng; lớp 30/11e còn nguyên
   2. sua-tat-ca: file trên GitHub thiếu lớp bảo vệ / số đời nhỏ hơn file đang chạy → KHÔNG cài; file đúng → cài; dấu bản khớp
   3. cloudphoned: không tự chạy sua-tat-ca.py cũ hơn bản đã chạy
   4. phonectl: đo độ nhiễu màn, tự bật lại máy vừa bật mà màn rác, chế độ vẽ MuMu đúng khoá / giá trị, đếm số lần lặp lại
   5. guard (CI): main bị tải đè bản cũ → tự lấy lại bản tốt của đúng file đó
   6. pcrelay: VIEWERS là tập người điều khiển (ô xem trước không văng lỗi), admin vào chung thì máy PC được báo
"""
import ast, importlib.util, json, os, random, re, shutil, struct, subprocess, sys, tempfile, time, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1200], flush=True)


def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read()


def load(name, path, argv=None):
    old = sys.argv
    if argv is not None: sys.argv = argv
    try:
        spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    finally:
        sys.argv = old


def pick(src, names, g, fname="x.py"):
    for node in ast.parse(src).body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Assign)) and (getattr(node, "name", None) in names or
                (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), fname, "exec"), g)
    return g


CPD, BSS, SUA, CPA, PCS, PCR = (rd("cloudphoned.py"), rd("windows", "bluestream.py"), rd("windows", "sua-tat-ca.py"), rd("cpapi.py"),
                                rd("windows", "phonectl.py"), rd("windows", "pcrelay.py"))
GEN0 = 2026120301
GRX = re.compile(rb"cb-gen:\s*(\d{8,12})")


def regen(b, delta=0, kill=False):
    """Đổi số đời của 1 file (bản sau 03/12a mỗi file có số đời riêng): +delta, hoặc kill = xoá dòng số đời."""
    m = GRX.search(b)
    return b[:m.start()] + (b"cb-g3n: 0" if kill else b"cb-gen: %d" % (int(m.group(1)) + delta)) + b[m.end():]

# ------------------------------------------------------------------ 1. cpapi
print("1. cpapi · lọc dữ liệu ⚡ tự động click / CloudBlueClick khách gửi")
home = tempfile.mkdtemp(prefix="cb0312_")
open(os.path.join(home, "cloudphone.conf"), "w").write("SUPABASE_URL=http://127.0.0.1:9\nSUPABASE_SERVICE_KEY=x\nPUBLIC_BASE=https://phone.test\nNODE_ID=win-a\n")
os.environ["HOME"] = home; os.environ["CB_HOME"] = home
os.makedirs(os.path.join(home, "logs"), exist_ok=True); os.makedirs(os.path.join(home, "redroid"), exist_ok=True)
json.dump({"phones": [{"name": "cp_abc", "port": 16384}]}, open(os.path.join(home, "redroid", "phones.json"), "w"))
cp = load("cpapi_0312", "cpapi.py")
nan = float("nan")
ck("_num: số ngoài khoảng bị kẹp · chữ / None / NaN / vô cực → mặc định hoặc mép", cp._num("7", 0, 5, 1) == 5 and cp._num(None, 0, 5, 1) == 1 and cp._num("x", 0, 5, 1) == 1
   and cp._num(nan, 0, 5, 1) == 1 and cp._num(float("inf"), 0, 5, 1) == 5 and cp._num(-3, 0, 5, 1) == 0 and cp._num([1], 0, 5, 2) == 2)
good = {"id": "r1", "nx": 0.5, "ny": 0.5, "tpl": [10] * 300, "sim": 85, "cool": 2}
r = cp._macro_rule(good)
ck("luật đúng (mẫu 10×10) → nhận, g = 10", r and r["g"] == 10 and len(r["tpl"]) == 300 and r["sim"] == 85 and r["cool"] == 2, r)
ck("mẫu to hơn lưới 16×16 (khách gửi 40×40 để bắt máy chủ tính nặng) → bỏ luật", cp._macro_rule(dict(good, tpl=[1] * 4800)) is None)
ck("mẫu không phải G×G×3 / có chữ trong mẫu / luật tắt / không phải dict → bỏ", cp._macro_rule(dict(good, tpl=[1] * 301)) is None
   and cp._macro_rule(dict(good, tpl=["a"] * 300)) is None and cp._macro_rule(dict(good, on=False)) is None and cp._macro_rule("x") is None and cp._macro_rule(None) is None)
r = cp._macro_rule({"tpl": [999, -5, 3.7] * 100, "nx": "abc", "ny": 9, "nw": 5, "nh": -1, "sim": 5, "tol": 1e9, "cool": 0, "tx": nan, "ty": 2, "id": "x" * 500, "act": "y" * 500})
ck("số sai dạng trong luật đều bị kẹp: toạ độ 0–1 · cỡ vùng 0,03–0,45 · sim 50–99 · tol 8–90 · nghỉ ≥ 0,5 giây · điểm màu 0–255 · tên cắt ngắn",
   r and r["nx"] == 0.5 and r["ny"] == 1 and r["nw"] == 0.45 and r["nh"] == 0.03 and r["sim"] == 50 and r["tol"] == 90 and r["cool"] == 0.5 and r["tx"] == 0.5 and r["ty"] == 1
   and r["tpl"][:3] == [255, 0, 3] and len(r["id"]) == 64 and len(r["act"]) == 80, r)
ck("luật kiểu cũ (rgb 147 số) vẫn nhận · rgb sai số lượng → bỏ", cp._macro_rule({"rgb": [1] * 147}) is not None and cp._macro_rule({"rgb": [1] * 146}) is None)
ev = [[0, 0, 0, 0.5, 0.5], [80, 1, 0, 0.5, 0.5], "rác", [1, 2], [None, 0, 0, 0.1, 0.1], [5, 9, 0, 0.1, 0.1], [-4, 0, 0, 0.1, 0.1], [200, 0, 1, "x", 0.2], [300, 0, 0, 0.9, 0.9], [420, 1, 0, 0.9, 0.9]]
try: st = cp._macro_compile(ev); err = ""
except Exception as e: st, err = None, repr(e)
ck("_macro_compile: bước sai dạng (chữ, thiếu số, giờ không phải số, loại lạ) bị bỏ · toạ độ chữ → giữa màn · các bước đúng vẫn chạy, không ném lỗi",
   st is not None and len(st) == 3 and all(0 <= x[2] <= 1 and 0 <= x[3] <= 1 for x in st) and (0, "tap", 0.5, 0.5, 0.5, 0.5, 0) in st and (300, "tap", 0.9, 0.9, 0.9, 0.9, 0) in st, err or st)
ck("… không phải danh sách → []", cp._macro_compile("abc") == [] and cp._macro_compile(None) == [] and cp._macro_compile({"a": 1}) == [])
W, H = 240, 400
px = bytearray(W * H * 4)
for y in range(H):                                              # màn giả: nền chuyển màu mượt + 1 nút sáng ở giữa
    for x in range(W):
        i = (y * W + x) * 4
        if 100 <= x < 140 and 180 <= y < 220: px[i], px[i + 1], px[i + 2] = 250, 200 - (x - 100) * 2, 40 + (y - 180) * 3
        else: px[i], px[i + 1], px[i + 2] = 30 + x // 4, 40 + y // 5, 90
        px[i + 3] = 255
raw = struct.pack("<III", W, H, 1) + bytes(px)
pr = cp._macro_parse_raw(raw)
ck("_macro_parse_raw đọc được ảnh thô · rác / quá ngắn → None", pr is not None and pr[0] == W and pr[1] == H and cp._macro_parse_raw(b"abc") is None and cp._macro_parse_raw(b"\xff" * 64) is None)
if pr:
    bd = pr[2]
    g, _avg = cp._macro_sample_grid(bd, W, H, 0.5, 0.5, 0.2, 0.2, 10)
    s_, fx, fy = cp._macro_find_tpl(bd, W, H, g, 0.56, 0.45, 0.2, 0.2, 10, "near")
    ck("mẫu lấy ở nút giữa màn → tìm lại quanh đó (bắt đầu lệch 6%) khớp ≥ 90%, đúng chỗ", len(g) == 300 and s_ >= 90 and abs(fx - 0.5) < 0.04 and abs(fy - 0.5) < 0.04, (s_, fx, fy))
    ck("… vùng 'exact' ở chỗ không có nút → độ khớp thấp hẳn", cp._macro_find_tpl(bd, W, H, g, 0.15, 0.15, 0.2, 0.2, 10, "exact")[0] < s_ - 10)
    ck("mẫu sai cỡ → 0%, không lỗi", cp._macro_find_tpl(bd, W, H, [1, 2, 3], 0.5, 0.5)[0] == 0.0)
ck("lớp 30/11e còn nguyên trong cpapi (bản 02/12 tải đè làm mất): local_row · port_owners · _macro_alive · phone_of kiểm máy nằm trên máy chủ này",
   all(x in CPA for x in ("def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_still(", "if not local_row(p):")) and 'CPAPI_VER = "10/12j"' in CPA
   and "cpapi bản 10/12j chạy ở" in CPA)
ck("canh hình: tối đa 40 hình / 60 kịch bản con · mức sàn giữa 2 lần chụp màn (MACRO_WATCH_S) · luật đi qua _macro_rule",
   "[:MACRO_RULES_MAX]" in CPA and "[:MACRO_SUB_MAX]" in CPA and "MACRO_WATCH_S" in CPA and CPA.count("_macro_rule(") >= 3 and cp.MACRO_G_MAX == 16)

# ------------------------------------------------------------------ 2. sua-tat-ca
print("2. sua-tat-ca · không cài file thiếu lớp bảo vệ / cũ hơn file đang chạy")
td = tempfile.mkdtemp(prefix="sua0312-"); os.makedirs(os.path.join(td, "logs"))
os.environ["CB_HOME"] = td
sua = load("sua_0312", os.path.join("windows", "sua-tat-ca.py"), ["sua-tat-ca.py"])
SAY = []
sua.say = lambda *a, **k: SAY.append(" ".join(str(x) for x in a))
REPO = {gp: open(os.path.join(ROOT, gp), "rb").read() for gp, _l, _m, _s in sua.FILES}
miss = [(gp, mark) for gp, local, mark, svc in sua.FILES if mark.encode("utf-8") not in REPO[gp]]
ck("VER 03/12a · MỌI dấu bản trong FILES có thật trong file (không còn cảnh 'GitHub CHƯA có bản mới' như bản 30/11j tải đè)", sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and not miss, miss)
ck("… dòng khởi động chờ sau khi bật lại có thật trong từng dịch vụ", sua.MARK_RUN["cloudphoned"] + " chạy" in CPD and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and sua.MARK_RUN["cpapi"] + " chạy ở" in CPA)
ck("… mọi lớp bảo vệ trong MUST có thật trong file đang đứng + mọi file có số đời ≥ GEN0", all(m.encode() in REPO[gp] for gp, local, _m, _s in sua.FILES for m in sua.MUST.get(local, ()))
   and all(sua.gen_of(REPO[gp]) >= GEN0 for gp, _l, _m, _s in sua.FILES) and sua.GEN0 == GEN0 and set(sua.MUST) == {l for _g, l, _m, _s in sua.FILES})
ck("… còn nguyên bước 0 sửa tên máy chủ (30/11e) + VPS trung chuyển (30/11a) — bản 30/11j tải đè làm mất", all(x in SUA for x in ("def node_fix(", "def nf_plan(", "def relay_step(c):"))
   and sua.NEW_WITH.get("vnrelay.py") == "cloudphoned.py" and "hinhnen" not in SUA)


def run_update(serve, installed):
    """Máy chủ giả có sẵn `installed` {tên file: bytes}; GitHub giả trả `serve` {đường dẫn: bytes}. → (changed, problems, file trên máy sau đó)."""
    d = tempfile.mkdtemp(prefix="srv0312-")
    for n, b in installed.items(): open(os.path.join(d, n), "wb").write(b)
    sua.B = d; sua.NO_UPDATE = False; SAY.clear()
    sua.gh_get = lambda gp: serve.get(gp)
    ch, pr = sua.update_files()
    return ch, pr, {n: open(os.path.join(d, n), "rb").read() for n in os.listdir(d) if os.path.isfile(os.path.join(d, n))}


OLD = {local: b"# ban cu 30/11e\nprint('cu')\n" for _g, local, _m, _s in sua.FILES}
ch, pr, now = run_update(REPO, OLD)
ck("máy chủ đang chạy bản cũ (chưa có số đời) + GitHub đúng bản 03/12a → cài đủ 7 file, không báo lỗi", not pr and all(now[l] == REPO[g] for g, l, _m, _s in sua.FILES), (pr, SAY[-6:]))
CUR = {local: REPO[gp] for gp, local, _m, _s in sua.FILES}
ch, pr, now = run_update(REPO, CUR)
ck("chạy lại khi đã là bản mới → không thay gì, không lỗi", not ch and not pr)
# (a) có người sửa trên bản cũ rồi tải đè: dấu bản vẫn khớp nhưng mất lớp bảo vệ
stale = REPO["cpapi.py"].replace(b"def local_row(", b"def local_row_bo_roi(")
ch, pr, now = run_update(dict(REPO, **{"cpapi.py": stale}), CUR)
ck("cpapi.py trên GitHub mất lớp 'chỉ đụng máy nằm trên máy chủ này' (dấu bản vẫn khớp) → KHÔNG cài, giữ bản đang chạy, báo rõ",
   "cpapi" not in ch and now["cpapi.py"] == CUR["cpapi.py"] and any("thiếu lớp bảo vệ" in p for p in pr) and any("THIẾU lớp bảo vệ" in x and "local_row" in x for x in SAY), (ch, pr))
# (b) file đủ lớp bảo vệ nhưng số đời nhỏ hơn file đang chạy (bản cũ của chính đời có số đời)
newer = {l: regen(b, 5) for l, b in CUR.items()}
ch, pr, now = run_update(REPO, newer)
ck("máy chủ đang chạy bản số đời cao hơn bản trên GitHub → KHÔNG hạ bản (cả 7 file), báo 'CŨ HƠN bản đang chạy'",
   not ch and all(now[l] == newer[l] for l in newer) and len([p for p in pr if "là bản cũ" in p]) == len(sua.FILES), (ch, pr[:3]))
# (c) file trên GitHub bị xoá dòng số đời
nogen = regen(REPO["windows/phonectl.py"], kill=True)
ch, pr, now = run_update(dict(REPO, **{"windows/phonectl.py": nogen}), OLD)
ck("phonectl.py trên GitHub không có số đời (bản trước 03/12a bị tải đè, dấu bản sửa tay cho khớp) → KHÔNG cài kể cả máy chủ đang chạy bản cũ",
   now["phonectl.py"] == OLD["phonectl.py"] and any("phonectl.py trên GitHub là bản cũ" in p for p in pr), pr)
ck("… các file khác của lượt đó vẫn cài bình thường", now["cpapi.py"] == REPO["cpapi.py"] and now["bluestream.py"] == REPO["windows/bluestream.py"])

# ------------------------------------------------------------------ 3. cloudphoned
print("3. cloudphoned · không tự chạy sua-tat-ca.py cũ hơn bản đã chạy")
sd = tempfile.mkdtemp(prefix="cpd0312-"); SF = os.path.join(sd, "sua-tat-ca.py")
G = pick(CPD, {"sua_fetch", "gen_of", "sua_gen_local", "GEN_RX", "GEN0", "SUA_URLS"}, {"re": re, "os": os, "urllib": __import__("urllib.request").request and __import__("urllib"), "SUA_FILE": SF})
real = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), "rb").read()
d, v = G["sua_fetch"](get=lambda u, h: real)
ck("bản 03/12a trên GitHub, máy chưa có file sua-tat-ca.py → nhận (số đời = GEN0)", v in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and d == real and G["sua_gen_local"]() == GEN0 and G["gen_of"](real) >= GEN0)
old_upd = subprocess.run(["git", "-C", ROOT, "show", "6e24bf2:windows/sua-tat-ca.py"], capture_output=True).stdout
if len(old_upd) < 20000: old_upd = regen(real, kill=True)           # CI lấy nông không có commit cũ → giả bản cũ bằng cách bỏ số đời
try: G["sua_fetch"](get=lambda u, h: old_upd); refused = ""
except RuntimeError as e: refused = str(e)
ck("sua-tat-ca.py bản CŨ (30/11e, chưa có số đời) bị tải đè lên GitHub → cloudphoned KHÔNG chạy, nói rõ lý do", "CŨ HƠN" in refused and "không chạy" in refused, refused)
open(SF, "wb").write(regen(real, 9))
try: G["sua_fetch"](get=lambda u, h: real); refused = ""
except RuntimeError as e: refused = str(e)
ck("máy đã chạy bản số đời cao hơn → bản thấp hơn trên GitHub không được chạy", "CŨ HƠN" in refused and G["sua_gen_local"]() == G["gen_of"](real) + 9, refused)
d, v = G["sua_fetch"](get=lambda u, h: regen(real, 9))
ck("… bản bằng / cao hơn thì nhận", v in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"))
ck("cloudphoned bản 10/12z · còn node_guard (30/11e)", 'CPD_VER = "10/12z"' in CPD and "cloudphoned bản 10/12z chạy" in CPD and "def node_guard(" in CPD)

# ------------------------------------------------------------------ 4. phonectl
print("4. phonectl · màn bị giả lập vẽ hỏng: đo, tự bật lại, chế độ vẽ MuMu")
ph = tempfile.mkdtemp(prefix="pc0312-"); os.makedirs(os.path.join(ph, "logs")); os.makedirs(os.path.join(ph, "redroid"))
NAMES = {"_cnum", "_dx_state", "GFX_DX_F", "GFX_DX_GRACE_S", "gfx_noise", "gfx_same", "gfx_probe", "gfx_event", "gfx_count", "gfx_renderer", "gfx_boot_fix", "_gfx_vram", "MUMU_RENDERER", "GFX_BOOT", "GFX_BAD",
         "GFX_BOOT_TRIES", "GFX_DX_AFTER", "GFX_DAYS", "GFX_LOG", "_mumu_perf"}
SLEEP = []


def mk(conf=None):
    g = {"os": os, "re": re, "json": json, "time": types.SimpleNamespace(time=time.time, sleep=lambda s: SLEEP.append(s), strftime=time.strftime, localtime=time.localtime),
         "subprocess": subprocess, "sys": sys, "CONF": dict(conf or {}), "HOME": ph, "NOWIN": 0, "ADB": "adb", "_smi_exe": lambda: "/khong/co/nvidia-smi"}
    return pick(PCS, NAMES, g, "phonectl.py")


P = mk()
rnd = random.Random(7)
Wd, Hd = 180, 320


def img_clean():                                               # màn chính bình thường: nền chuyển màu mượt + vài ô icon phẳng
    px = bytearray(Wd * Hd * 4)
    for y in range(Hd):
        for x in range(Wd):
            v = 40 + (y * 120) // Hd
            if 40 <= x % 60 <= 55 and 30 <= y % 80 <= 45: v = 220
            i = (y * Wd + x) * 4; px[i] = v; px[i + 1] = v; px[i + 2] = min(255, v + 20); px[i + 3] = 255
    return Wd, Hd, bytes(px)


def img_garbage(seed=3):                                       # rác màu kiểu sọc dọc / nhiễu hạt kín màn
    r2 = random.Random(seed); cols = [r2.getrandbits(8) for _ in range(Wd)]
    px = bytearray(Wd * Hd * 4)
    for y in range(Hd):
        for x in range(Wd):
            v = cols[x] if y % 7 else r2.getrandbits(8)
            i = (y * Wd + x) * 4; px[i] = v ^ 0x55; px[i + 1] = v; px[i + 2] = 255 - v; px[i + 3] = 255
    return Wd, Hd, bytes(px)


vc, vg = P["gfx_noise"](*img_clean()), P["gfx_noise"](*img_garbage())
ck(f"độ nhiễu: màn bình thường {vc:.2f} < 0,10 · màn rác {vg:.2f} > 0,30 (cùng cách đo với bluestream)", vc < 0.10 and vg > 0.30, (vc, vg))
ck("… ảnh hỏng / quá nhỏ → None, không lỗi", P["gfx_noise"](8, 8, b"x" * 256) is None and P["gfx_noise"](100, 100, b"x" * 10) is None)
ck("… hai hàm đo trong phonectl và bluestream cho cùng số trên cùng ảnh", abs(pick(BSS, {"noise_score"}, {})["noise_score"](*img_garbage()) - vg) < 1e-9)
SHOTS = []
P["_gfx_shot"] = lambda s_: SHOTS.pop(0) if SHOTS else None
SHOTS[:] = [img_clean()]
ck("gfx_probe: màn sạch → không hỏng (chỉ chụp 1 lần)", P["gfx_probe"]("x")[0] is False and not SHOTS)
SHOTS[:] = [img_garbage(3), img_garbage(3)]
ck("gfx_probe: 2 ảnh rác giống nhau (rác đứng yên) → HỎNG", P["gfx_probe"]("x")[0] is True)
SHOTS[:] = [img_garbage(3), img_garbage(99)]
ck("gfx_probe: nhiễu mà đổi liên tục (game hạt đang chạy) → không tính là hỏng lúc vừa bật", P["gfx_probe"]("x")[0] is False)
SHOTS[:] = [None]
ck("gfx_probe: không chụp được → không kết luận hỏng", P["gfx_probe"]("x") == (False, None))
# nhật ký + đếm
P["gfx_event"]("cp_a", 0.55, "boot"); P["gfx_event"]("cp_a", 0.6, "phien"); P["gfx_event"]("cp_b", 0.4, "boot")
with open(P["GFX_LOG"], "a", encoding="utf-8") as h: h.write(f"{int(time.time()) - 9 * 86400}\tcp_a\t0.50\tboot\t91\n" + "dòng rác\n\n")
ck("gfx-events.log: mỗi lần 1 dòng (giờ · máy · độ nhiễu · lúc nào · %VRAM) · đếm theo máy trong 7 ngày, bỏ dòng cũ / dòng rác",
   P["gfx_count"]("cp_a") == 2 and P["gfx_count"]("cp_b") == 1 and P["gfx_count"]("cp_khac") == 0 and P["gfx_count"]("cp_a", days=30) == 3,
   open(P["GFX_LOG"], encoding="utf-8").read())
ck("chế độ vẽ: máy bị 2 lần / 7 ngày → 'dx' · máy 1 lần → để nguyên · đang 'dx' thì thôi · giá trị lạ 'directx' của bản 02/12 → sửa về 'vk'",
   P["gfx_renderer"]("cp_a", "vk")[0] == "dx" and P["gfx_renderer"]("cp_b", "vk") == (None, "") and P["gfx_renderer"]("cp_a", "dx") == (None, "")
   and P["gfx_renderer"]("cp_b", "directx")[0] == "vk" and P["gfx_renderer"]("", "vk") == (None, ""))
st = P["_dx_state"]()
ck("… máy được tự chuyển dx ghi vào sổ gfx-dx.json (lúc chuyển, chưa biết Android lên được không)", st.get("cp_a", {}).get("t") and not st["cp_a"].get("ok") and "cp_b" not in st, st)
t1 = time.time()
ck("máy đã ở dx, mới chuyển (< 15 phút) → để nguyên · quá 15 phút mà Android chưa lên lại lần nào → trả về 'vk' và THÔI thử dx cho máy đó",
   P["gfx_renderer"]("cp_a", "dx", now_t=t1 + 60) == (None, "") and P["gfx_renderer"]("cp_a", "dx", now_t=t1 + 1000)[0] == "vk"
   and P["_dx_state"]()["cp_a"].get("bad") == 1 and P["gfx_renderer"]("cp_a", "vk", now_t=t1 + 1100) == (None, ""))
os.remove(P["GFX_DX_F"])
P2 = mk({"MUMU_RENDERER": "DirectX", "GFX_DX_AFTER": "0"})
ck("MUMU_RENDERER=directx trong cloudphone.conf → ghi đúng giá trị MuMu hiểu ('dx') cho mọi máy · GFX_DX_AFTER=0 tắt tự chuyển",
   P2["MUMU_RENDERER"] == "dx" and P2["gfx_renderer"]("cp_b", "vk")[0] == "dx" and mk({"GFX_DX_AFTER": "0"})["gfx_renderer"]("cp_a", "vk") == (None, "")
   and mk({"MUMU_RENDERER": "bậy"})["MUMU_RENDERER"] == "")
ck("bỏ hẳn các khoá không có trong MuMu của bản 02/12 (graphics_render_mode / astc_texture / gpu_memory_optimization…) + giá trị 'directx'",
   not re.search(r'"(graphics_render_mode|enable_astc_texture|astc_texture|gpu_memory_optimization|graphics_memory_optimization)"\s*:', PCS.split("# ---------- MÁY MẪU")[0].split("MUMU_PERF = {}")[1].split("def ")[0])
   and 'CONF.get("MUMU_RENDERER", "directx")' not in PCS)
# _mumu_perf ghi renderer_mode đúng lúc
SET, CUR_SET = [], {"renderer_mode": "vk", "app_keptlive": "false", "max_frame_rate": "60"}


def _mumurun(args, t=60):
    return types.SimpleNamespace(stdout=json.dumps(CUR_SET), returncode=0)


def _mumu_set(idx, kv):
    SET.append((idx, dict(kv)))
    for k, v2 in kv.items():
        if k in CUR_SET: CUR_SET[k] = v2


for g_ in (P, P2):
    g_.update({"_mumurun": _mumurun, "_mumu_json": lambda t: json.loads(t), "_mumu_set": _mumu_set, "_MUMU_KEYS": {}, "MUMU_PERF": {"app_keptlive": "false"},
               "MUMU_FPS_CAP": 0, "MUMU_VRAM_STRATEGY": "", "_fnum": lambda x: float(x), "print": lambda *a, **k: None})
P["_mumu_perf"]("3", None, "cp_b")
ck("_mumu_perf: máy không bị lỗi vẽ → không đụng renderer_mode", SET == [], SET)
P["_mumu_perf"]("4", None, "cp_a")
ck("_mumu_perf: máy bị lặp lại → ghi renderer_mode = dx (đúng khoá, đúng giá trị) rồi đọc lại kiểm", SET == [("4", {"renderer_mode": "dx"})] and CUR_SET["renderer_mode"] == "dx", SET)
SET.clear(); CUR_SET["renderer_mode"] = "directx"
P["_mumu_perf"]("5", None, "cp_b")
ck("_mumu_perf: máy bị bản 02/12 ghi 'directx' → trả về 'vk'", SET == [("5", {"renderer_mode": "vk"})], SET)
SET.clear(); CUR_SET.pop("renderer_mode")
P["_mumu_perf"]("6", None, "cp_a")
ck("_mumu_perf: bản MuMu không có khoá renderer_mode → không ghi bừa", SET == [], SET)
# gfx_boot_fix
CALLS = []


import contextlib


def fix_env(shots, tries=2, stop_ok=True, start_ok=True, up=True, busy=False):
    g = mk({"GFX_BOOT_TRIES": str(tries)})
    seq = list(shots)
    g.update({"_gfx_shot": lambda s_: seq.pop(0) if seq else img_clean(), "android_ready": lambda port, w: CALLS.append("ready"), "rec": lambda n: {"name": n, "port": 16384},
              "adb": lambda *a, **k: CALLS.append("adb " + a[0]), "_restart_mark": lambda n: CALLS.append("mark"),
              "force_stop": lambda p: (CALLS.append("stop") or (stop_ok, "tắt hẳn")), "start_phone": lambda p: (CALLS.append("start") or start_ok),
              "_start_failed": lambda r: not r, "IDX": lambda p: 3, "_op_busy": lambda i: busy, "_pre_slot": lambda p: CALLS.append("slot"),
              "_cycle": contextlib.contextmanager(lambda: (yield)), "_wait_android": lambda n, port, why="": (CALLS.append("wait") or up), "_boot_done": lambda n: CALLS.append("done"),
              "print": lambda *a, **k: CALLS.append("say " + str(a[0])[:60])})
    CALLS.clear()
    return g


g = fix_env([img_clean()])
n0 = g["gfx_count"]("cp_x")
ck("máy vừa bật, màn sạch → không làm gì thêm", g["gfx_boot_fix"]("cp_x", 16384) is True and "stop" not in CALLS and g["gfx_count"]("cp_x") == n0, CALLS)
g = fix_env([img_garbage(), img_garbage(), img_clean()])
ck("máy vừa bật, màn RÁC → ghi nhật ký, đánh dấu đang khởi động lại, tắt hẳn + bật lại, chờ Android, trả suất khởi động → lần sau sạch = xong",
   g["gfx_boot_fix"]("cp_x", 16384) is True and [c for c in CALLS if c in ("slot", "mark", "stop", "start", "wait", "done")] == ["slot", "mark", "stop", "start", "wait", "done"]
   and g["gfx_count"]("cp_x") == n0 + 1, CALLS)
g = fix_env([img_garbage()] * 8)
ck("rác mãi → bật lại đúng 2 lần rồi thôi (không lặp vô hạn), trả False + nói rõ xem VRAM / driver", g["gfx_boot_fix"]("cp_x", 16384) is False and CALLS.count("stop") == 2
   and any("VẪN bị vẽ hỏng" in c for c in CALLS), CALLS)
ck("… lần bật kế của máy đó sẽ chuyển chế độ vẽ dx (đã ≥ 2 lần trong 7 ngày)", g["gfx_renderer"]("cp_x", "vk")[0] == "dx")
g = fix_env([img_clean()])
ck("… Android lên lại dưới dx (tới bước kiểm màn) → sổ ghi ok: dx hợp máy chủ này, không bị trả về vk nữa", g["gfx_boot_fix"]("cp_x", 16384) is True
   and g["_dx_state"]()["cp_x"].get("ok") == 1 and g["gfx_renderer"]("cp_x", "dx", now_t=time.time() + 5000) == (None, ""))
g = fix_env([img_garbage()] * 4, up=False)
ck("bật lại mà Android không lên → trả None (nơi gọi không giao máy), vẫn trả suất khởi động", g["gfx_boot_fix"]("cp_y", 16384) is None and CALLS[-1] == "done", CALLS)
g = fix_env([img_garbage()] * 4, stop_ok=False)
ck("không tắt được máy → không bật chồng, không lỗi", g["gfx_boot_fix"]("cp_y", 16384) is False and "start" not in CALLS)
g = fix_env([img_garbage()] * 4, busy=True)
ck("lệnh khác đang tắt / bật chính máy đó → không chen", g["gfx_boot_fix"]("cp_y", 16384) is False and "stop" not in CALLS and "slot" not in CALLS)
g = fix_env([img_garbage()] * 4); g["GFX_BOOT"] = False
ck("GFX_BOOT_CHECK=0 → bỏ qua hẳn", g["gfx_boot_fix"]("cp_y", 16384) is True and not CALLS)
g = fix_env([img_garbage()] * 4); g["android_ready"] = lambda *a: 1 / 0
ck("lỗi bất ngờ trong lúc kiểm → không làm hỏng lệnh bật máy (trả True)", g["gfx_boot_fix"]("cp_y", 16384) is True)
ck("wait_boot kiểm màn TRƯỚC khi tối ưu / đặt ảnh nền / giao máy · khởi động lại thì kiểm ở lệnh nền gfxboot · bluestream ghi chung nhật ký",
   "if ok and gfx_boot_fix(name, port) is None: ok = False" in PCS and "_gfx_later(p[\"name\"])" in PCS and 's.add_parser("gfxboot")' in PCS
   and "gfx_event(self.name, v)" in BSS and 'GFX_LOG = os.path.join(B, "logs", "gfx-events.log")' in BSS and 'PCTL_SUB = "10/12j"' in PCS and 'BS_SUB = "06/12g"' in BSS
   and "GFX_AUTO_HEAL" not in BSS)

# ------------------------------------------------------------------ 5. guard
print("5. guard (CI) · main bị tải đè bản cũ → tự lấy lại bản tốt")
gd = tempfile.mkdtemp(prefix="guard0312-")
GUARD = load("guard_0312", os.path.join(".github", "guard", "check.py"))
ck("guard và sua-tat-ca cùng danh sách lớp bảo vệ cho từng file máy chủ", all(tuple(GUARD.MUST[gp]) == tuple(sua.MUST[local]) for gp, local, _m, _s in sua.FILES)
   and "windows/sua-tat-ca.py" in GUARD.MUST and GUARD.GEN0 == GEN0)


def sh(*a):
    return subprocess.run(["git", "-C", gd] + list(a), capture_output=True, text=True)


sh("init", "-q", "-b", "main"); sh("config", "user.email", "t@example.invalid"); sh("config", "user.name", "t")
for gp in GUARD.MUST:
    os.makedirs(os.path.dirname(os.path.join(gd, gp)), exist_ok=True)
    open(os.path.join(gd, gp), "wb").write(b"# ban truoc khi co so doi\n")
sh("add", "-A"); sh("commit", "-q", "-m", "ban cu")
for gp in GUARD.MUST: shutil.copyfile(os.path.join(ROOT, gp), os.path.join(gd, gp))
os.makedirs(os.path.join(gd, ".github", "guard")); shutil.copyfile(os.path.join(ROOT, ".github", "guard", "check.py"), os.path.join(gd, ".github", "guard", "check.py"))
sh("add", "-A"); sh("commit", "-q", "-m", "03/12a")


def guard(*a):
    r = subprocess.run([sys.executable, os.path.join(gd, ".github", "guard", "check.py")] + list(a), capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


rc, out = guard()
ck("main đúng bản 03/12a → guard xanh", rc == 0 and "✓ đủ lớp bảo vệ" in out, out[-400:])
good_cpapi = open(os.path.join(gd, "cpapi.py"), "rb").read()
open(os.path.join(gd, "cpapi.py"), "wb").write(good_cpapi.replace(b"def local_row(", b"def lr(").replace(b"def port_owners(", b"def po("))
open(os.path.join(gd, "windows", "sua-tat-ca.py"), "wb").write(b"# -*- coding: utf-8 -*-\nVER = \"30/11j\"\n# cloudblue-sua-tat-ca ban cu tai de\n")
sh("add", "-A"); sh("commit", "-q", "-m", "Add files via upload")
rc, out = guard()
ck("có người tải đè cpapi.py + sua-tat-ca.py bằng bản cũ → guard đỏ, nêu đúng file + lớp bảo vệ bị mất", rc == 1 and "cpapi.py: thiếu lớp bảo vệ" in out and "def local_row(" in out
   and "windows/sua-tat-ca.py: thiếu lớp bảo vệ" in out, out[-600:])
if os.path.exists("/tmp/guard-msg.txt"): os.remove("/tmp/guard-msg.txt")
rc, out = guard("--restore")
msg = open("/tmp/guard-msg.txt", encoding="utf-8").read() if os.path.exists("/tmp/guard-msg.txt") else ""
ck("--restore: lấy lại ĐÚNG bản tốt gần nhất của 2 file đó (file khác không đụng), viết lời giải thích để commit", rc == 0
   and open(os.path.join(gd, "cpapi.py"), "rb").read() == good_cpapi
   and open(os.path.join(gd, "windows", "sua-tat-ca.py"), "rb").read() == open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), "rb").read()
   and sh("status", "--porcelain").stdout.split() == ["M", "cpapi.py", "M", "windows/sua-tat-ca.py"] and "Tự khôi phục / dọn 2 mục" in msg and "tải bản MỚI NHẤT" in msg, (out[-500:], msg[:200]))
sh("commit", "-q", "-a", "-m", "khoi phuc")
ck("… sau khi khôi phục guard lại xanh", guard()[0] == 0)
b = open(os.path.join(gd, "windows", "phonectl.py"), "rb").read()
open(os.path.join(gd, "windows", "phonectl.py"), "wb").write(regen(b, 1) + b"# sua tiep tren ban moi\n")
sh("commit", "-q", "-a", "-m", "sua dung cach")
ck("sửa tiếp trên bản MỚI NHẤT (giữ lớp bảo vệ, số đời tăng) → guard không cản", guard()[0] == 0)
open(os.path.join(gd, "windows", "phonectl.py"), "wb").write(b)
sh("commit", "-q", "-a", "-m", "tai de ban doi truoc")
rc, out = guard("--restore")
ck("tải đè bản đời trước (đủ lớp bảo vệ nhưng số đời nhỏ hơn) → cũng bị lấy lại bản đời mới", rc == 0 and "nhỏ hơn bản trước" in out
   and GRX.search(open(os.path.join(gd, "windows", "phonectl.py"), "rb").read()).group(1) == GRX.search(regen(b, 1)).group(1), out[-400:])
for p in ("blueroblox-sit/index.html", "CloudBlue-WebFix-v15c/blueroblox-site/index.html", "blueroblox-site/blueroblox-site/play.html", "blueroblox-site/pc-client/bluepc.py",
          "blueroblox-site/android-app/app/src/A.java", "app/src/main/java/shop/blueroblox/app/MacroTool.java", "blueroblox-site/index.html", "android-app/app/src/A.java",
          "pc-client/bluepc.py", "blueroblox-site/api/x.js"):
    os.makedirs(os.path.dirname(os.path.join(gd, p)), exist_ok=True); open(os.path.join(gd, p), "w").write("x\n")
sh("add", "-A"); sh("commit", "-q", "-m", "Add files via upload")
rc, out = guard()
ck("file tải NHẦM THƯ MỤC (sai tên blueroblox-sit, thư mục giải nén, lồng thư mục, app nằm trong trang web) → guard đỏ, nói thư mục đúng",
   rc == 1 and out.count("tải nhầm thư mục") == 6 and "trang web nằm ở blueroblox-site/" in out, out[-900:])
rc, out = guard("--restore")
left = sh("ls-files").stdout.split()
ck("--restore: xoá đúng 6 chỗ nhầm, KHÔNG đụng file nằm đúng chỗ (blueroblox-site/index.html, android-app/…, pc-client/…, api/…)", rc == 0
   and not any(x.startswith(("blueroblox-sit/", "CloudBlue-", "blueroblox-site/blueroblox-site/", "blueroblox-site/pc-client/", "blueroblox-site/android-app/", "app/")) for x in left)
   and all(x in left for x in ("blueroblox-site/index.html", "android-app/app/src/A.java", "pc-client/bluepc.py", "blueroblox-site/api/x.js", "cpapi.py")), (out[-500:], left))
sh("commit", "-q", "-m", "don")
ck("… sau khi dọn guard lại xanh", guard()[0] == 0)
WF = rd(".github", "workflows", "guard.yml")
ck("workflow guard chạy mỗi lần main đổi, có quyền ghi, tự commit bản khôi phục / dọn rồi kiểm lại", "branches: [main]" in WF and "contents: write" in WF
   and "check.py --restore" in WF and "git commit -q -F /tmp/guard-msg.txt" in WF and "paths:" not in WF and WF.rstrip().endswith("python3 .github/guard/check.py"))
ck("04/12: công cụ quét lịch sử + giấy hướng dẫn gói tải về nằm trong thư mục web → guard coi là tải nhầm (web công khai)",
   all(any(re.search(rx, x) for rx, _h in GUARD.STRAY) for x in ("blueroblox-site/tool-quet-claude/quet_lich_su_claude.py", "tool-quet-claude/MO_TOOL_CLAUDE.bat", "blueroblox-site/README-TONG.txt"))
   and not any(re.search(rx, x) for rx, _h in GUARD.STRAY for x in ("blueroblox-site/HUONG-DAN.md", "blueroblox-site/index.html", "blueroblox-site/api/x.js", "blueroblox-site/play.html")))
VI = rd("blueroblox-site", ".vercelignore")
ck("04/12: Vercel không đăng công cụ / giấy hướng dẫn / file .bat lỡ tải lên", all(x in VI.split("\n") for x in ("/tool-*", "/README-TONG*.txt", "*.bat")))
st_now = GUARD.strays()
ck("kho mã thật: liệt kê đúng các file Gemini / người dùng tải nhầm chỗ (guard sẽ dọn khi bản này vào main) — hoặc đã sạch", all(re.match(r"^(CloudBlue-|blueroblox-sit/|blueroblox-site/(blueroblox-site|CloudBlue-|android-app|pc-client|tool-quet-|README-TONG)|tool-quet-|app/src/main/java/)", p) for p, _h in st_now), st_now[:5])

# ------------------------------------------------------------------ 6. pcrelay
print("6. pcrelay · xem chung máy PC")
ck("VIEWERS[pid] là TẬP: không còn chỗ nào coi là 1 người (bản 02/12: ô xem trước gọi c.closed trên tập → văng lỗi)",
   "c = VIEWERS.get(self.pid)" not in PCR and "if any(not c.closed for c in (VIEWERS.get(self.pid) or ())): return" in PCR and 'PCRELAY_VER = "03/12n"' in PCR)
ck("admin (không phải chủ máy) vào chung lúc khách đang xem → mở phiên mới có admin = true (máy PC hiện lời báo), người đang xem được giữ",
   "already_live = (not self.pv_on) and bool(self.viewers) and self.sid > 0 and not (adm and not self.adm_told)" in PCR and "self.adm_told = adm" in PCR
   and "x.sid = self.sid; x.got_info = False; x.wait_key = True" in PCR)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

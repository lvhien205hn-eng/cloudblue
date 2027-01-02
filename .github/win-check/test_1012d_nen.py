# -*- coding: utf-8 -*-
"""10/12d — 🖼 NỀN THƯƠNG HIỆU BẮT BUỘC (chủ shop 10/12 10:36: "nhiều máy chưa lên ảnh nền … bắt buộc phải có nền thương hiệu, không để lộ là
   giả lập" — ảnh: màn CloudBlue Home mà nền là logo MuMu · 10:38: ảnh mới cá voi nền đa giác "áp dụng cho all dịch vụ"). Thử bằng đồ giả:
   1. home_bg: CloudBlue Home mọi máy ảo dùng nền « Ảnh CloudBlue » (cb_bg 0) — 1 lần / dấu .cb_bg, gửi lại khi vừa cài app
   2. _wp_cur_id + _wp_by_app: hình nền hệ thống bị giả lập đặt lại (mã dumpsys khác mã ảnh CloudBlue) → đặt lại, hết "giữ ảnh khách"
   3. wp_sync: máy chủ tự tải wallpaper.png mới theo md5 ghim (sua-tat-ca không phát file ảnh)
   4. ảnh: windows/wallpaper.png (dọc) khớp md5 ghim · winpc/os/wallpaper.jpg (ngang) + manifest
   5. phát hành 10/12d
   Chạy: python3 .github/win-check/test_1012d_nen.py"""
import ast, contextlib, hashlib, io, json, os, re, sys, tempfile, time as _tm, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


def quiet(f, *a, **k):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf): r = f(*a, **k)
    return r, buf.getvalue()


PCS = open(os.path.join(ROOT, "windows", "phonectl.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GRD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()
PCM = ast.parse(PCS)


def pick(names, g):
    for node in PCM.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "phonectl.py", "exec"), g)
    return g


class R:
    def __init__(self, out=""): self.stdout, self.stderr, self.returncode = out, "", 0


# ============================================================== 1. home_bg
print("1. CloudBlue Home dùng nền « Ảnh CloudBlue » (cb_bg 0)")
CALLS = []
BC = {"out": "Broadcasting: Intent { act=vn.cloudblue.launcher.CFG }\nBroadcast completed: result=0"}
def fadb(*a, timeout=None):
    cmd = a[-1] if a else ""; CALLS.append(cmd)
    if "am broadcast" in cmd: return R(BC["out"])
    return R("")
G = {"adb": fadb, "re": re, "CONF": {}, "print": print, "time": _tm}
pick({"HOME_BG", "HOME_BG_MARK", "HOME_BG_SH", "_LCH_B", "_LCH_BF", "home_bg"}, G)
ck("mặc định BẬT (HOME_BG khác 0)", G["HOME_BG"] is True and G["HOME_BG_MARK"] == "1")
ck("lệnh: broadcast tới Home$Cfg, cb_bg 0, -f 32 (cả app đang dừng), không kéo màn chính lên",
   "am broadcast -f 32 -a vn.cloudblue.launcher.CFG" in G["HOME_BG_SH"] and "'vn.cloudblue.launcher/.Home$Cfg'" in G["HOME_BG_SH"]
   and "--ei cb_bg 0" in G["HOME_BG_SH"] and "am start" not in G["HOME_BG_SH"])
r, out = quiet(G["home_bg"], "cp_a", "127.0.0.1:5555")
ck("máy chưa có dấu → gửi + ghi dấu .cb_bg", r is True and any("am broadcast" in c for c in CALLS) and any("> /data/local/tmp/.cb_bg" in c for c in CALLS)
   and G["_LCH_B"].get("127.0.0.1:5555") == "1", (CALLS, out))
CALLS.clear(); r, _ = quiet(G["home_bg"], "cp_a", "127.0.0.1:5555")
ck("đã có dấu → không gửi lại (khách tự chọn nền khác trong ⋮ thì giữ)", r is False and not CALLS, CALLS)
CALLS.clear(); r, _ = quiet(G["home_bg"], "cp_a", "127.0.0.1:5555", force=True)
ck("vừa cài / cài lại app (force) → gửi lại", r is True and any("am broadcast" in c for c in CALLS))
BC["out"] = "Error: Bad component name"; CALLS.clear(); G["_LCH_B"].clear()
r, out = quiet(G["home_bg"], "cp_b", "127.0.0.1:5557")
ck("broadcast lỗi → None, KHÔNG ghi dấu (lượt canh sau thử lại)", r is None and not any(".cb_bg" in c and ">" in c for c in CALLS) and "chưa bật được" in out, (r, CALLS))
CALLS.clear(); r, out = quiet(G["home_bg"], "cp_b", "127.0.0.1:5557")
ck("… lượt canh 2 phút sau: KHÔNG thử lại / không in (chờ 30 phút)", r is None and not CALLS and not out.strip(), (CALLS, out))
G["_LCH_BF"]["127.0.0.1:5557"] -= 1801; BC["out"] = "Broadcast completed: result=0"; CALLS.clear()
r, _ = quiet(G["home_bg"], "cp_b", "127.0.0.1:5557")
ck("… quá 30 phút → thử lại, được thì xoá mốc lỗi", r is True and "127.0.0.1:5557" not in G["_LCH_BF"])
G["HOME_BG"] = False; BC["out"] = "Broadcast completed: result=0"; CALLS.clear()
r, _ = quiet(G["home_bg"], "cp_c", "127.0.0.1:5559")
ck("HOME_BG=0 → tắt hẳn", r is False and not CALLS)
ck("_lch_state đọc dấu .cb_bg cùng lệnh adb (không thêm lượt adb)", "echo B=$(cat /data/local/tmp/.cb_bg 2>/dev/null)" in PCS and '_LCH_B[s_] = kv.get("B", "").strip()' in PCS)
ck("set_launcher gọi home_bg (force khi vừa cài)", ('if home_bg(name, s_, force="cài" in did)' in PCS or 'if "cài" in did and home_bg(name, s_, force=True)' in PCS))

# ============================================================== 2. hình nền hệ thống bị giả lập đặt lại
print("\n2. hình nền hệ thống: giả lập đặt lại → đặt lại ảnh CloudBlue")
G2 = {"re": re}
pick({"WP_ID_RX"}, G2)
A12 = "System wallpaper state:\n User 0: id=7\n Display state:\n  displayId=0\n  mWidth=720\nLock wallpaper state:\n User 0: id=8\n"
A15 = "System wallpaper state:\n mDefaultWallpaperComponent=null\n User 0: id=12\n  mWhich=1\n"
ck("đọc mã Android 12 (User 0: id=N ngay dưới)", G2["WP_ID_RX"].search(A12).group(1) == "7")
ck("đọc mã khi có dòng chen giữa (Android mới)", G2["WP_ID_RX"].search(A15).group(1) == "12")
ck("không lấy nhầm mã màn khoá", G2["WP_ID_RX"].search("Lock wallpaper state:\n User 0: id=9\n") is None)
STATE = {"br": "abc 7", "cur": "7", "res": "OK 15"}
C2 = []
def fadb2(*a, timeout=None):
    c = " ".join(a); C2.append(c)
    if "cat /data/local/tmp/.br_wp2" in c: return R(STATE["br"])
    if "dumpsys wallpaper" in c: return R(f"System wallpaper state:\n User 0: id={STATE['cur']}\n")
    if "pm install" in c: return R("Success")
    if "res.txt" in c and c.strip().endswith("2>/dev/null"): return R(STATE["res"])
    return R("")
G3 = {"adb": fadb2, "re": re, "time": types.SimpleNamespace(sleep=lambda s: None, time=_tm.time), "WP": "x.png", "WPA_EXT": "/sdcard/x",
      "WPA_SVC": "vn.cloudblue.wp/.Svc", "WPA_PKG": "vn.cloudblue.wp", "_wpa_local": lambda: "cbwp.apk", "print": print}
pick({"WP_ID_RX", "_wp_cur_id", "_wp_by_app"}, G3)
r, out = quiet(G3["_wp_by_app"], "cp_a", "s", "abc")
ck("đúng ảnh CloudBlue (mã dumpsys = mã đã đặt) → không làm gì", r is False and not any("pm install" in c for c in C2), (r, out))
C2.clear(); STATE["cur"] = "9"
r, out = quiet(G3["_wp_by_app"], "cp_a", "s", "abc")
svc = [c for c in C2 if "start-foreground-service" in c]
ck("giả lập đặt lại ảnh của nó (mã 9 ≠ 7) → đặt lại ảnh CloudBlue, KHÔNG gửi if_id", r is True and svc and "if_id" not in svc[0] and "đặt lại ảnh CloudBlue" in out, (r, svc, out))
ck("ghi mã mới vào dấu .br_wp2", any("echo 'abc 15' > /data/local/tmp/.br_wp2" in c for c in C2), C2[-3:])
C2.clear(); STATE.update(br="old 7", cur="7")
r, out = quiet(G3["_wp_by_app"], "cp_a", "s", "abc")
svc = [c for c in C2 if "start-foreground-service" in c]
ck("ảnh mới (bản khác) → đặt cho MỌI máy, kể cả máy từng bị tưởng 'khách đổi ảnh'", r is True and svc and "if_id" not in svc[0], (r, svc))
C2.clear(); STATE.update(br="abc -", cur="3")
r, _ = quiet(G3["_wp_by_app"], "cp_a", "s", "abc")
ck("máy bản cũ ghi 'abc -' (bị coi là khách đổi) → nay đặt lại", r is True)
C2.clear(); STATE.update(br="abc 7", cur="")
r, _ = quiet(G3["_wp_by_app"], "cp_a", "s", "abc")
ck("không đọc được mã (dumpsys lạ) → không đụng (an toàn)", r is False and not any("pm install" in c for c in C2))
ck("bỏ hẳn nhánh 'giữ ảnh khách tự đổi' khi lên ảnh mới", "chỉ thay khi khách chưa tự đổi ảnh nền" not in PCS and "khách đã tự đổi ảnh nền → giữ ảnh của khách" not in PCS)

# ============================================================== 3. wp_sync
print("\n3. máy chủ tự tải ảnh nền mới (md5 ghim)")
tmp = tempfile.mkdtemp(prefix="t1012d_")
WPF = os.path.join(tmp, "wallpaper.png")
GOOD = open(os.path.join(ROOT, "windows", "wallpaper.png"), "rb").read()
open(WPF, "wb").write(b"anh cu")
NET = {"data": GOOD, "n": 0}
class FakeResp:
    def __init__(self, d): self.d = d
    def read(self): return self.d
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fopen(req, timeout=None): NET["n"] += 1; return FakeResp(NET["data"])
import urllib.request as _ur
_ur_open = _ur.urlopen; _ur.urlopen = fopen
def _fmd5(fp):
    try: return hashlib.md5(open(fp, "rb").read()).hexdigest()
    except OSError: return ""
G4 = {"os": os, "time": _tm, "hashlib": hashlib, "WP": WPF, "_WPV": {"k": 1}, "_fmd5": _fmd5, "CPSU_API": "https://api/", "CPSU_RAW": "https://raw/", "print": print}
pick({"WP_FILE", "_WPS", "wp_sync"}, G4)
r, out = quiet(G4["wp_sync"])
ck("ảnh trên máy chủ cũ → tải ảnh mới, đúng md5 thì thay + xoá bộ nhớ mã phiên bản", r is True and open(WPF, "rb").read() == GOOD and not G4["_WPV"] and NET["n"] == 1, (r, out))
NET["n"] = 0; r, _ = quiet(G4["wp_sync"])
ck("mỗi tiến trình hỏi 1 lần", r is True and NET["n"] == 0)
G4["_WPS"].clear(); r, _ = quiet(G4["wp_sync"])
ck("đã đúng md5 → không tải", r is True and NET["n"] == 0)
G4["_WPS"].clear(); open(WPF, "wb").write(b"anh cu"); NET["data"] = b"file la"
r, _ = quiet(G4["wp_sync"])
ck("tải về sai md5 (file lạ / GitHub lỗi) → KHÔNG thay, giữ ảnh cũ", r is False and open(WPF, "rb").read() == b"anh cu")
_ur.urlopen = _ur_open
ck("set_wallpaper gọi wp_sync trước khi đặt", "try: wp_sync()" in PCS and PCS.index("try: wp_sync()") > PCS.index("def set_wallpaper("))

# ============================================================== 4. ảnh
print("\n4. ảnh nền mới (cá voi + nền đa giác)")
pin = re.search(r'WP_FILE = \("wallpaper.png", "([0-9a-f]{32})"\)', PCS)
ck("windows/wallpaper.png khớp md5 ghim trong phonectl", pin and hashlib.md5(GOOD).hexdigest() == pin.group(1), pin and pin.group(1))
def dims(b):
    if b[:4] == b"RIFF" and b[12:16] == b"VP8 ": return int.from_bytes(b[26:28], "little") & 0x3fff, int.from_bytes(b[28:30], "little") & 0x3fff
    if b[:8] == b"\x89PNG\r\n\x1a\n": return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
    return 0, 0
w, h = dims(GOOD)
ck(f"ảnh điện thoại dọc 9:16 ({w}×{h}) · < 400 KB (đóng vào CloudBlue Home)", w and h and abs(h / w - 16 / 9) < 0.02 and len(GOOD) < 400_000, (w, h, len(GOOD)))
J = open(os.path.join(ROOT, "winpc", "os", "wallpaper.jpg"), "rb").read()
def jdims(b):
    i = 2
    while i < len(b):
        if b[i] != 0xFF: return 0, 0
        m = b[i + 1]; L = int.from_bytes(b[i + 2:i + 4], "big")
        if m in (0xC0, 0xC1, 0xC2): return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
        i += 2 + L
    return 0, 0
jw, jh = jdims(J)
ck(f"ảnh máy tính (VPS) ngang 16:9 ({jw}×{jh})", J[:2] == b"\xff\xd8" and jw and abs(jw / jh - 16 / 9) < 0.02, (jw, jh))
MAN = json.load(open(os.path.join(ROOT, "winpc", "manifest.json"), encoding="utf-8"))
ck("winpc/manifest.json ghi đúng sha256 ảnh mới (tao-iso kiểm sau khi tải)", json.dumps(MAN).count(hashlib.sha256(J).hexdigest()) >= 1)

# ============================================================== 5. phát hành
print("\n5. phát hành 10/12d")
def gen(s):
    m = re.search(r"cb-gen:\s*(\d+)", s); return int(m.group(1)) if m else 0
ck("phonectl PCTL_SUB 10/12d · cb-gen ≥ 2026121004", re.search(r'^PCTL_SUB = "10/12[efj]"', PCS, re.M) and gen(PCS) >= 2026121004)
ck("sua-tat-ca VER 10/12d · cb-gen ≥ 2026121004 · lịch sử", re.search(r'^VER = "(10/12[d-j]|12/12[cfhij]|13/12[ab]|14/12[a-z]|15/12[a-z]|17/12[a-z]|19/12[a-z]|20/12[a-z]|22/12[a-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA, re.M) and gen(SUA) >= 2026121004 and "#        10/12d — 🖼 NỀN THƯƠNG HIỆU" in SUA)
ck("sua-tat-ca FILES khớp dấu phonectl", '''("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None)''' in SUA)
ck("MUST (sua-tat-ca + guard): home_bg + wp_sync", SUA.count('"def _ngu_off(", "def home_bg(", "def wp_sync("') == 1 and GRD.count('"def _ngu_off(", "def home_bg(", "def wp_sync("') == 1)
ck("không lộ khoá bí mật", not re.search(r"sb_secret_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}", PCS))

print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)

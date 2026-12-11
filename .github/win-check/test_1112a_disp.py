# -*- coding: utf-8 -*-
"""11/12a — #74 tự nhận màn hình + kéo vừa toàn màn (play.html web-3.45 · StreamView · ControlActivity) · #73 vnrelay đỗ khi VPS chết có TURN.
   1. play.html: trích hàm thuần dispFill(...) chạy bằng node qua mọi ca bảng kiểm (thiếu node → bỏ qua) + cb_disp + web-3.45 · 11/12a
   2. StreamView.java: DISP_AUTO / DISP_FIT / DISP_FILL / setDisplayMode / isStretched / autoStretch / 1.005 / 1.32
   3. ControlActivity.java: pref "disp" / "disp_hint" / LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES / setDisplayMode
   4. vnrelay.py: điều kiện đỗ dùng `not core` + cb-gen ≥ 2026121101
   Chạy: python -X utf8 .github/win-check/test_1112a_disp.py"""
import json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", str(extra)[:1200], flush=True)


def rd(*parts):
    return open(os.path.join(ROOT, *parts), encoding="utf-8").read().replace("\r\n", "\n")


def extract_js_func(src, name):
    m = re.search(r"function\s+" + re.escape(name) + r"\s*\([^)]*\)\s*\{", src)
    if not m:
        return None
    i = m.end() - 1
    depth = 0
    while i < len(src):
        ch = src[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():i + 1]
        i += 1
    return None


PLAY = rd("blueroblox-site", "play.html")
SV = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamView.java")
CA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
VNR = rd("windows", "vnrelay.py")

print("1. play.html · dispFill + cb_disp + web-3.45 · 11/12a")
fn_src = extract_js_func(PLAY, "dispFill")
ck("play.html có hàm dispFill, localStorage cb_disp và ghi chú 'web-3.45 · 11/12a'",
   bool(fn_src) and '"cb_disp"' in PLAY and "web-3.45 · 11/12a" in PLAY and "dispFill(W, H, P.vw, P.vh, DISP, PHONE)" in PLAY,
   (bool(fn_src), '"cb_disp"' in PLAY, "web-3.45 · 11/12a" in PLAY))

CASES = [
    ("390x844 (19.5:9) / 720x1280 · auto · phone=true → true", 390, 844, 720, 1280, "auto", True, True),
    ("1080x2400 (20:9) / 720x1280 · auto · phone=true → true", 1080, 2400, 720, 1280, "auto", True, True),
    ("1080x2520 (21:9) / 720x1280 · auto · phone=true → true", 1080, 2520, 720, 1280, "auto", True, True),
    ("1536x2048 (4:3 tablet) / 720x1280 · auto · phone=true → false", 1536, 2048, 720, 1280, "auto", True, False),
    ("1920x1080 (ngang) / 720x1280 (dọc) · auto · phone=true → false", 1920, 1080, 720, 1280, "auto", True, False),
    ("1080x2400 / 720x1280 · auto · phone=false → false", 1080, 2400, 720, 1280, "auto", False, False),
    ("1080x2400 / 720x1280 · fit · phone=true → false", 1080, 2400, 720, 1280, "fit", True, False),
    ("1920x1080 / 720x1280 · fill · phone=false → true", 1920, 1080, 720, 1280, "fill", False, True),
    ("W = 0 / 720x1280 · auto · phone=true → false", 0, 844, 720, 1280, "auto", True, False),
]

node = shutil.which("node")
if not node:
    print("  - bỏ qua chạy dispFill (không có node trên máy này)", flush=True)
elif not fn_src:
    ck("chạy dispFill bằng node", False, "không trích được hàm dispFill từ play.html")
else:
    payload = [[W, H, vw, vh, mode, phone] for _, W, H, vw, vh, mode, phone, _ in CASES]
    js = fn_src + "\nconst cases = " + json.dumps(payload) + ";\nconsole.log(JSON.stringify(cases.map(c => dispFill(...c))));\n"
    proc = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=15)
    if proc.returncode != 0:
        ck("chạy dispFill bằng node", False, proc.stderr or proc.stdout)
    else:
        got = json.loads(proc.stdout.strip())
        for (label, *_args, want), actual in zip(CASES, got):
            ck("dispFill: " + label, actual is want, (actual, want))

print("2. StreamView.java · API kiểu hiển thị + hằng 1.005 / 1.32")
sv_need = ("DISP_AUTO", "DISP_FIT", "DISP_FILL", "setDisplayMode", "isStretched", "autoStretch", "1.005", "1.32")
sv_miss = [tok for tok in sv_need if tok not in SV]
ck("StreamView.java có đủ API DISP_AUTO / DISP_FIT / DISP_FILL / setDisplayMode / isStretched / autoStretch / 1.005 / 1.32",
   not sv_miss, f"thiếu: {sv_miss}")
# 11/12a (thử thật MuMu 1080x2400): mặt vẽ UDP không tự co giãn khung cũ khi ô đổi cỡ → màn đứng yên thì dồn lên trên, dư dải đen.
# onLayout phải gọi rtcResized(); rtcResized xin khung khoá (requestKeyframeNow) khi khung gốc đổi cỡ lúc đang đi UDP, bỏ qua lần đầu.
_rr = SV[SV.find("private void rtcResized()"):]
_rr = _rr[:_rr.find("\n    }") + 6]
_ol = SV[SV.find("protected void onLayout("):]
_ol = _ol[:_ol.find("\n    }") + 6]
ck("StreamView: đổi cỡ khung gốc lúc đi UDP → xin khung khoá vẽ lại đúng cỡ (rtcResized trong onLayout, bỏ qua lần đầu, không xin khi đi TCP)",
   "rtcResized();" in _ol and "requestKeyframeNow()" in _rr and "if (first) return;" in _rr and "if (!rtcMode)" in _rr
   and SV.count("rtcPicW = 0;") >= 2, (_ol[:200], _rr[:300]))

print("3. ControlActivity.java · pref disp / disp_hint / cutout / setDisplayMode")
ca_need = ('"disp"', '"disp_hint"', "LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES", "setDisplayMode")
ca_miss = [tok for tok in ca_need if tok not in CA]
ck("ControlActivity.java có đủ \"disp\", \"disp_hint\", LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES, setDisplayMode",
   not ca_miss, f"thiếu: {ca_miss}")

print("4. vnrelay.py · điều kiện đỗ dùng not core (#73)")
ck("vnrelay.py có điều kiện đỗ `fails >= PARK_AFTER and not core` và cb-gen ≥ 2026121101",
   bool(re.search(r"if\s+fails\s*>=\s*PARK_AFTER\s+and\s+not\s+core\s*:", VNR))
   and int(re.search(r"cb-gen:\s*(\d+)", VNR).group(1)) >= 2026121101,
   VNR.splitlines()[1:2])

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

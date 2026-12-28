# -*- coding: utf-8 -*-
"""Kiểm tĩnh + chạy thật (Node) cho khối ÉP CẬP NHẬT APP (CH Play) và uaLabel trong blueroblox-site/index.html.
   Chạy:  python .github/app-check/test_web_play_min.py [thư mục gốc repo]"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(detail)[:300])


def rd(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def extract_js_func(src, fname):
    """Tách nguyên văn định nghĩa function <fname>(...) { ... } bằng đếm ngoặc nhọn."""
    m = re.search(r"(?:async\s+)?function\s+" + re.escape(fname) + r"\s*\([^)]*\)\s*\{", src)
    if not m:
        return ""
    i = m.end() - 1
    depth = 0
    in_str = None
    esc = False
    n = len(src)
    while i < n:
        ch = src[i]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ("'", '"', "`"):
                in_str = ch
            elif ch == "/" and i + 1 < n and src[i + 1] == "/":
                nl = src.find("\n", i)
                i = n if nl == -1 else nl
                continue
            elif ch == "/" and i + 1 < n and src[i + 1] == "*":
                end = src.find("*/", i + 2)
                i = n if end == -1 else end + 2
                continue
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return src[m.start():i + 1]
        i += 1
    return ""


print("1. Kiểm tĩnh HTML khối ÉP CẬP NHẬT APP (blueroblox-site/index.html)")
ck("Tồn tại blueroblox-site/index.html", os.path.isfile(IDX_PATH), IDX_PATH)
idx = rd(IDX_PATH)

m_box = re.search(r'<div class="f mtbox" id="am-box">.*?</div>\s*</div>', idx, re.S)
am_html = m_box.group(0) if m_box else ""
ck("Tìm thấy khối HTML #am-box", bool(am_html))
ck('Có ô nhập id="am-play"', 'id="am-play"' in am_html)
ck('Có nút id="am-play-get"', 'id="am-play-get"' in am_html)
ck('Có dòng ghi chú id="am-play-note"', 'id="am-play-note"' in am_html)
p_and = am_html.find('id="am-and"')
p_play = am_html.find('id="am-play"')
p_note = am_html.find('id="am-play-note"')
p_save = am_html.find('id="am-save"')
ck("Thứ tự HTML: am-and < am-play < am-play-note < am-save",
   0 <= p_and < p_play < p_note < p_save, (p_and, p_play, p_note, p_save))

print("2. Kiểm tĩnh JS khối ÉP CẬP NHẬT APP và hàm uaLabel")
m_js = re.search(
    r"/\* ===================== ADMIN: ÉP CẬP NHẬT APP.*?/\* ===================== ADMIN: 🔁 LƯỢT ĐỔI MÁY",
    idx,
    re.S,
)
am_js = m_js.group(0) if m_js else ""
ck("Tách được khối JS ADMIN: ÉP CẬP NHẬT APP", bool(am_js))

m_amf = re.search(r"const\s+AM_F\s*=\s*\[[^\n]+\];", am_js)
amf_line = m_amf.group(0) if m_amf else ""
ck('AM_F có "min_app_play" và "chplay" ở vị trí thứ 3 (sau pc và android)',
   bool(amf_line)
   and '"min_app_play"' in amf_line
   and '"chplay"' in amf_line
   and amf_line.find('"min_app_pc"') < amf_line.find('"min_app_android"') < amf_line.find('"min_app_play"'),
   amf_line)

fn_play_live = extract_js_func(am_js, "amPlayLive")
ck("Có hàm amPlayLive()", bool(fn_play_live))
ck('amPlayLive() gọi RPC "admin_play_track"', '"admin_play_track"' in fn_play_live)
ck("amPlayLive() dùng regex lấy số trong ngoặc /\\((\\d+(?:\\.\\d+)+)\\)/",
   r"/\((\d+(?:\.\d+)+)\)/" in fn_play_live)
ck("amPlayLive() nhớ kết quả 60 giây (60000)", "60000" in fn_play_live)
ck("amPlayLive() báo lỗi chỉ sang cloudblue.vn/chplay.html khi thiếu số",
   "cloudblue.vn/chplay.html" in fn_play_live)

fn_latest = extract_js_func(am_js, "amLatest")
ck('amLatest(kind) rẽ nhánh kind === "chplay" sang amPlayLive()',
   bool(fn_latest) and '"chplay"' in fn_latest and "amPlayLive()" in fn_latest)

fn_legacy = extract_js_func(am_js, "amPlayLegacy")
ck("Có hàm amPlayLegacy(pv) kiểm play_ua_from và amCmp",
   bool(fn_legacy) and "play_ua_from" in fn_legacy and "amCmp" in fn_legacy)

ck('saveSettings có min_app_play: vals[2]',
   re.search(r"saveSettings\s*\(\s*\{[^}]*min_app_pc\s*:\s*vals\[0\][^}]*min_app_android\s*:\s*vals\[1\][^}]*min_app_play\s*:\s*vals\[2\]", am_js) is not None)
ck('Có kiểm chặn lưu "cao hơn bản CH Play đang phát"',
   "cao hơn bản CH Play đang phát" in am_js)
ck("Có xử lý SITE.min_app_android_held",
   "min_app_android_held" in am_js and "Máy chủ giữ Android ở" in am_js)
ck("am-play-note hiển thị trạng thái CH Play đang phát",
   "am-play-note" in am_js and "CH Play đang phát:" in am_js)

fn_check = extract_js_func(am_js, "amCheck")
ck("amCheck kiểm thêm min_app_android khoá app CH Play bản cũ",
   bool(fn_check) and "Android (đang khoá cả app CH Play " in fn_check and "amPlayLegacy" in fn_check)

fn_ua = extract_js_func(idx, "uaLabel")
ck("Hàm uaLabel có nhận diện CBPlay trả về App CH Play",
   bool(fn_ua) and "CBPlay" in fn_ua and "App CH Play " in fn_ua and fn_ua.find("CBPlay") < fn_ua.find("App Android "))

raw_idx = open(IDX_PATH, "rb").read() if os.path.isfile(IDX_PATH) else b""
bare_lf = raw_idx.count(b"\n") - raw_idx.count(b"\r\n")
ck(f"blueroblox-site/index.html giữ nguyên CRLF (LF trần = {bare_lf})",
   bool(raw_idx) and bare_lf == 0, bare_lf)

print("3. Chạy thật hàm JS bằng Node (amCmp, amPlayLegacy, uaLabel) và kiểm cú pháp")
node_bin = shutil.which("node")
if not node_bin:
    print("  (bỏ qua phần chạy Node: không thấy node trong PATH)")
else:
    m_amver = re.search(r"const\s+amVer\s*=\s*[^\n]+;", am_js)
    fn_amver = m_amver.group(0) if m_amver else ""
    fn_amcmp = extract_js_func(am_js, "amCmp")
    ck("Tách được nguyên văn amVer, amCmp, amPlayLegacy, uaLabel để chạy Node",
       all([fn_amver, fn_amcmp, fn_legacy, fn_ua]))

    if all([fn_amver, fn_amcmp, fn_legacy, fn_ua]):
        harness = "\n".join([
            "const L = (vi, en) => vi;",
            "var SITE = {};",
            fn_amver,
            fn_amcmp,
            fn_legacy,
            fn_ua,
            "const out = {",
            '  ua_play: uaLabel("BlueRobloxApp/1.248 CBPlay"),',
            '  ua_and: uaLabel("BlueRobloxApp/1.247"),',
            '  leg_empty: (SITE = { play_ua_from: "" }, amPlayLegacy("1.245")),',
            '  leg_old: (SITE = { play_ua_from: "1.248" }, amPlayLegacy("1.245")),',
            '  leg_eq: (SITE = { play_ua_from: "1.248" }, amPlayLegacy("1.248")),',
            '  leg_new: (SITE = { play_ua_from: "1.248" }, amPlayLegacy("1.249")),',
            '  leg_blank_pv: (SITE = { play_ua_from: "" }, amPlayLegacy("")),',
            "};",
            "console.log(JSON.stringify(out));",
        ])
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False)
        try:
            tf.write(harness)
            tf.close()
            proc = subprocess.run([node_bin, tf.name], capture_output=True, text=True, encoding="utf-8", errors="replace")
            ck("Chạy harness Node không lỗi", proc.returncode == 0, proc.stderr or proc.stdout)
            if proc.returncode == 0:
                res = json.loads(proc.stdout.strip())
                ck('uaLabel("BlueRobloxApp/1.248 CBPlay") chứa "App CH Play 1.248"',
                   "App CH Play 1.248" in res.get("ua_play", ""), res.get("ua_play"))
                ck('uaLabel("BlueRobloxApp/1.247") chứa "App Android 1.247"',
                   "App Android 1.247" in res.get("ua_and", ""), res.get("ua_and"))
                ck('amPlayLegacy("1.245") với play_ua_from "" → true',
                   res.get("leg_empty") is True, res.get("leg_empty"))
                ck('amPlayLegacy("1.245") với play_ua_from "1.248" → true',
                   res.get("leg_old") is True, res.get("leg_old"))
                ck('amPlayLegacy("1.248") với play_ua_from "1.248" → false',
                   res.get("leg_eq") is False, res.get("leg_eq"))
                ck('amPlayLegacy("1.249") với play_ua_from "1.248" → false',
                   res.get("leg_new") is False, res.get("leg_new"))
                ck('amPlayLegacy("") → false',
                   res.get("leg_blank_pv") is False, res.get("leg_blank_pv"))
        finally:
            try:
                os.unlink(tf.name)
            except Exception:
                pass

    scripts = [
        m.group(1)
        for m in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", idx, re.S | re.I)
        if not re.search(r"\bsrc\s*=", m.group(0)[:m.group(0).find(">")], re.I)
        and m.group(1).strip()
    ]
    bad_scripts = []
    for i, sc in enumerate(scripts, 1):
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False)
        try:
            tf.write(sc)
            tf.close()
            proc = subprocess.run([node_bin, "--check", tf.name], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if proc.returncode != 0:
                bad_scripts.append((i, (proc.stderr or proc.stdout).strip()[:200]))
        finally:
            try:
                os.unlink(tf.name)
            except Exception:
                pass
    ck(f"Tất cả {len(scripts)} khối <script> nội tuyến qua node --check",
       len(scripts) > 0 and not bad_scripts, bad_scripts)

print(f"\nKết quả: {PASS}/{PASS + FAIL}")
sys.exit(0 if FAIL == 0 else 1)

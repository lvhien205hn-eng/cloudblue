# -*- coding: utf-8 -*-
"""01/01r6 — Kiểm web hiển thị « + 6GB RAM ảo » cho điện thoại THẬT Galaxy S9 / S9+ (index.html + play.html).
  - Rút hàm rlVram / rlVramTxt từ cả 2 trang và chạy thật bằng node:
    bảng ca S9+, S9, S10, cloud phone, mode 0, off có id, swap_gb 0/8/chuỗi/NaN, cfg null, chữ vi/en.
  - Kiểm đủ 5 chỗ hiển thị (3 ở index.html + 2 ở play.html) đều gọi đúng hàm, không cộng gộp thành 12GB.
  - Kiểm CRLF ở 2 file HTML và node --check mọi khối <script> nội tuyến của 2 trang.
Chạy: python .github/win-check/test_0101r6_ram_ao_web.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")

INDEX_RAW = open(INDEX_P, "rb").read()
PLAY_RAW = open(PLAY_P, "rb").read()
INDEX_SRC = INDEX_RAW.decode("utf-8")
PLAY_SRC = PLAY_RAW.decode("utf-8")

ok = 0
bad = 0


def ck(name, cond, detail=""):
    global ok, bad
    if cond:
        ok += 1
        print(f"  ✓ {name}", flush=True)
    else:
        bad += 1
        print(f"  ✗ {name}" + (f" ({detail})" if detail else ""), flush=True)


def extract_fn(src, header_pat):
    m = re.search(header_pat, src)
    if not m:
        return ""
    i = src.find("{", m.start())
    if i < 0:
        return ""
    depth = 0
    in_str = None
    esc = False
    for j in range(i, len(src)):
        ch = src[j]
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_str:
                in_str = None
            continue
        if ch in ('"', "'", "`"):
            in_str = ch
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    return ""


def check_html_scripts(path, src, node):
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)</script>", src, re.I)
    if not scripts:
        return False, "không tìm thấy khối <script> nào"
    with tempfile.TemporaryDirectory(prefix="cb_0101r6_js_") as td:
        for idx, code in enumerate(scripts, 1):
            fp = os.path.join(td, f"{os.path.basename(path)}_{idx}.js")
            with open(fp, "w", encoding="utf-8", newline="\n") as f:
                f.write(code)
            r = subprocess.run([node, "--check", fp], capture_output=True, text=True, timeout=30)
            if r.returncode != 0:
                return False, f"script #{idx} lỗi cú pháp: {(r.stderr or r.stdout).strip()[:300]}"
    return True, f"{len(scripts)} khối script hợp lệ"


def run_node_matrix(label, fn_vram, fn_txt, cfg_var_init, sp):
    node = shutil.which("node")
    if not node:
        ck(f"{label}: có node để chạy hàm thật", False, "không tìm thấy node trong PATH")
        return
    js = f"""
let LANG = "vi";
const L = (vi, en) => (LANG === "en" ? en : vi);
{cfg_var_init}
{fn_vram}
{fn_txt}

const out = [];
const eq = (name, got, exp) => out.push({{ name, ok: got === exp, got, exp }});

// Bảng ca rlVram
eq("S9+ (s9+)", rlVram("s9+", null, null), 6);
eq("S9+ (SM-G965F)", rlVram("SM-G965F", null, null), 6);
eq("S9+ (id+name)", rlVram("s9plus Samsung Galaxy S9+", null, null), 6);
eq("S9 (s9)", rlVram("s9", null, null), 6);
eq("S9 (g960n)", rlVram("g960n", null, null), 6);
eq("S10 -> 0", rlVram("s10", null, null), 0);
eq("SM-G973F (S10) -> 0", rlVram("SM-G973F", null, null), 0);
eq("cloud phone (empty) -> 0", rlVram("", null, null), 0);
eq("cloud phone (null) -> 0", rlVram(null, null, null), 0);
eq("mode 0 -> 0", rlVram("s9+", null, {{ mode: 0 }}), 0);
eq("mode '0' -> 0", rlVram("s9+", null, {{ mode: "0" }}), 0);
eq("off chứa id -> 0", rlVram("s9+", "dev-42", {{ off: ["dev-42"] }}), 0);
eq("off chứa id trong mảng -> 0", rlVram("s9+", ["dev-42", "ph-1"], {{ off: ["dev-42"] }}), 0);
eq("off không chứa id -> 6", rlVram("s9+", "dev-99", {{ off: ["dev-42"] }}), 6);
eq("swap_gb 0 -> 2", rlVram("s9+", null, {{ swap_gb: 0 }}), 2);
eq("swap_gb 8 -> 10", rlVram("s9+", null, {{ swap_gb: 8 }}), 10);
eq("swap_gb chuỗi '6' -> mặc định 6", rlVram("s9+", null, {{ swap_gb: "6" }}), 6);
eq("swap_gb chuỗi 'abc' -> mặc định 6", rlVram("s9+", null, {{ swap_gb: "abc" }}), 6);
eq("swap_gb chuỗi '' -> mặc định 6", rlVram("s9+", null, {{ swap_gb: "" }}), 6);
eq("swap_gb NaN -> mặc định 6", rlVram("s9+", null, {{ swap_gb: NaN }}), 6);
eq("swap_gb -1 -> mặc định 6", rlVram("s9+", null, {{ swap_gb: -1 }}), 6);
eq("swap_gb 9 -> mặc định 6", rlVram("s9+", null, {{ swap_gb: 9 }}), 6);
eq("cfg null -> 6", rlVram("s9+", null, null), 6);
eq("cfg mặc định từ trang -> 6", rlVram("s9+"), 6);

// Chữ vi / en
LANG = "vi";
eq("vi S9+", rlVramTxt("s9+", null, null), " + 6{sp}GB RAM ảo");
eq("vi S9+ swap 0", rlVramTxt("s9+", null, {{ swap_gb: 0 }}), " + 2{sp}GB RAM ảo");
eq("vi S9+ swap 8", rlVramTxt("s9+", null, {{ swap_gb: 8 }}), " + 10{sp}GB RAM ảo");
eq("vi S10 -> rỗng", rlVramTxt("s10", null, null), "");
eq("vi mode 0 -> rỗng", rlVramTxt("s9+", null, {{ mode: 0 }}), "");

LANG = "en";
eq("en S9+", rlVramTxt("s9+", null, null), " + 6{sp}GB virtual RAM");
eq("en không chứa chữ Việt", !/[À-ỹđĐ]/.test(rlVramTxt("s9+", null, null)), true);
eq("không gộp 12GB", !/12\\s*GB/i.test(rlVramTxt("s9+", null, null)), true);

// Đọc cfg toàn cục khi tắt mode 0
if (typeof SITE !== "undefined") SITE.real_ram = {{ mode: 0 }};
if (typeof RL_RAM_CFG !== "undefined") RL_RAM_CFG = {{ mode: 0 }};
eq("cfg toàn cục mode 0 -> 0", rlVram("s9+"), 0);

console.log(JSON.stringify(out));
"""
    with tempfile.TemporaryDirectory(prefix="cb_0101r6_run_") as td:
        fp = os.path.join(td, "run.js")
        with open(fp, "w", encoding="utf-8", newline="\n") as f:
            f.write(js)
        r = subprocess.run([node, fp], capture_output=True, text=True, encoding="utf-8", timeout=20)
        if r.returncode != 0:
            ck(f"{label}: chạy node thành công", False, (r.stderr or r.stdout).strip()[:400])
            return
        rows = json.loads(r.stdout.strip())
        for row in rows:
            ck(f"{label}: {row['name']}", row["ok"], f"got={row['got']!r}, exp={row['exp']!r}")


print("1. Rút hàm rlVram / rlVramTxt và chạy thật bằng node")
idx_vram = extract_fn(INDEX_SRC, r"function rlVram\s*\(")
idx_txt = extract_fn(INDEX_SRC, r"function rlVramTxt\s*\(")
pl_vram = extract_fn(PLAY_SRC, r"function rlVram\s*\(")
pl_txt = extract_fn(PLAY_SRC, r"function rlVramTxt\s*\(")

ck("index.html có hàm rlVram và rlVramTxt", bool(idx_vram and idx_txt))
ck("play.html có hàm rlVram và rlVramTxt", bool(pl_vram and pl_txt))

if idx_vram and idx_txt:
    run_node_matrix("index.html", idx_vram, idx_txt, "const SITE = {};", "")
if pl_vram and pl_txt:
    run_node_matrix("play.html", pl_vram, pl_txt, "let RL_RAM_CFG = null;", " ")

print("\n2. Kiểm 5 chỗ hiển thị & dịch thuật")
# Chỗ 1: index.html thẻ Máy của tôi
m_c1 = re.search(r"function renderCloud\s*\(\)[\s\S]{0,3500}", INDEX_SRC)
c1 = m_c1.group(0) if m_c1 else ""
ck("index.html #1 (Máy của tôi) gọi rlVramTxt chỉ khi rl (máy thật)",
   "${p.ram}GB${rl ? rlVramTxt(p.real_model, [p.real_device, p.id]) : \"\"}" in c1)

# Chỗ 2: index.html danh sách chọn mẫu thuê máy thật (nút nhỏ 6+6GB RAM + title đầy đủ)
m_c2 = re.search(r"const card = x => \{[\s\S]{0,2200}", INDEX_SRC)
c2 = m_c2.group(0) if m_c2 else ""
ck("index.html #2 (chọn mẫu máy thật) gọi rlVram + rlVramTxt, dạng ngắn N+vrGB RAM và title đầy đủ",
   "rlVram(" in c2 and "rlVramTxt(" in c2 and "${N(x.ram)}+${vr}GB RAM" in c2 and 'title="${esc(ramTtl)}"' in c2)

# Chỗ 3: index.html tóm tắt trong bảng thuê
real_src = INDEX_SRC[INDEX_SRC.index("const RS = window.REALSHOP"):]
m_c3 = re.search(r'<div class="cpp" style="--t:#7cbcff"[\s\S]{0,400}', real_src)
c3 = m_c3.group(0) if m_c3 else ""
ck("index.html #3 (tóm tắt bảng thuê) gọi rlVramTxt",
   "${N(d.ram)}GB RAM${rlVramTxt(" in c3)

# Chỗ 4: play.html danh sách máy
m_c4 = re.search(r"const vr = p\.real_device \? rlVramTxt\([\s\S]{0,400}", PLAY_SRC)
c4 = m_c4.group(0) if m_c4 else ""
ck("play.html #4 (danh sách máy) gọi rlVramTxt khi p.real_device và in dạng GB RAM + GB RAM ảo",
   bool(m_c4) and "${esc(p.ram)} GB RAM${esc(vr)}" in c4 and "${esc(p.ram)}GB" in c4)

# Chỗ 5: play.html bảng Thông tin máy (minfoOpen)
m_c5 = re.search(r"function minfoOpen\s*\(\)[\s\S]{0,1600}", PLAY_SRC)
c5 = m_c5.group(0) if m_c5 else ""
ck("play.html #5 (Thông tin máy) gọi rlVramTxt khi row.real_device và ghép sau ' GB RAM'",
   "row && row.real_device ? rlVramTxt(" in c5 and 'row.ram + " GB RAM" + vr' in c5)

# Dịch thuật I18X_TOK
ck("index.html I18X_TOK có dịch RAM ảo -> virtual RAM", '[/RAM ảo/g, "virtual RAM"]' in INDEX_SRC)
ck("play.html I18X_TOK có dịch RAM ảo -> virtual RAM", '["RAM ảo", "virtual RAM"]' in PLAY_SRC)

# play.html tái dùng settings.data sẵn có, không thêm lượt gọi mạng mới
settings_calls = re.findall(r'sb\.from\("settings"\)\.select\("data"\)', PLAY_SRC)
ck("play.html tái dùng settings.data (không thêm lượt gọi mạng mới)",
   len(settings_calls) <= 4 and "RL_RAM_CFG = d.real_ram" in PLAY_SRC,
   f"calls={len(settings_calls)}")

print("\n3. Kiểm CRLF & cú pháp JS bằng node --check")
bare_lf_idx = len(re.findall(rb"(?<!\r)\n", INDEX_RAW))
bare_lf_pl = len(re.findall(rb"(?<!\r)\n", PLAY_RAW))
ck("index.html giữ nguyên CRLF (0 bare LF)", bare_lf_idx == 0, f"bare_lf={bare_lf_idx}")
ck("play.html giữ nguyên CRLF (0 bare LF)", bare_lf_pl == 0, f"bare_lf={bare_lf_pl}")

node_bin = shutil.which("node")
ck("có node trong PATH để chạy node --check", bool(node_bin))
if node_bin:
    ok_i, msg_i = check_html_scripts(INDEX_P, INDEX_SRC, node_bin)
    ok_p, msg_p = check_html_scripts(PLAY_P, PLAY_SRC, node_bin)
    ck(f"node --check index.html ({msg_i})", ok_i, msg_i)
    ck(f"node --check play.html ({msg_p})", ok_p, msg_p)

print(f"\nTổng kết: {ok} đạt, {bad} lỗi", flush=True)
sys.exit(0 if bad == 0 else 1)

# -*- coding: utf-8 -*-
"""web-3.92 · #143 — Kho app trong blueroblox-site/play.html: kết quả hiện dưới tên app, mở CH Play xong tự đóng bảng, câu báo nổi trên bảng.
Kiểm (không chạy adb / không mạng):
  - VER >= web-3.92
  - z-index .toast > .sheet, .toast có width:max-content, có luật :has đưa .toast lên mép trên khi mở bảng (trừ #menu)
  - watchJob có 3 tham số (id, label, say) và gọi không có say vẫn toast như cũ
  - api có header Accept-Language, apiAt giữ nguyên không sửa
  - storeRow không dùng innerHTML, không còn chữ kguide trong play.html
  - storeInstall đóng bảng khi play và done
  - node --check mọi khối <script> nội tuyến của play.html
Chạy: python .github/win-check/test_3112_kho_web.py"""
import os, re, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  OK:", name, flush=True)
    else:
        print("  HỎNG:", name, "→", str(extra)[:1000], flush=True)


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


print("web-3.92 · #143 — kiểm blueroblox-site/play.html")
PLAY = rd("blueroblox-site/play.html")

m_ver = re.search(r'(?m)^const VER = "web-(\d+)\.(\d+)";', PLAY)
ver_ok = bool(m_ver and (int(m_ver.group(1)), int(m_ver.group(2))) >= (3, 92))
ck("VER là web-3.92 trở lên", ver_ok, m_ver.group(0) if m_ver else None)

m_tz = re.search(r"\.toast\{[^}]*z-index:(\d+)", PLAY)
m_sz = re.search(r"\.sheet\{[^}]*z-index:(\d+)", PLAY)
ck("z-index của .toast lớn hơn .sheet",
   bool(m_tz and m_sz and int(m_tz.group(1)) > int(m_sz.group(1))),
   (m_tz.group(1) if m_tz else None, m_sz.group(1) if m_sz else None))

m_tw = re.search(r"\.toast\{[^}]*width:max-content", PLAY)
ck(".toast có width:max-content", bool(m_tw))

ck("có luật CSS :has đưa .toast lên mép trên khi mở bảng (trừ #menu)",
   "body:has(.sheet:not(#menu):not([hidden])) .toast{top:calc(12px + var(--sat));bottom:auto}" in PLAY)

ck("watchJob có 3 tham số (id, label, say)",
   bool(re.search(r"async function watchJob\(\s*\w+\s*,\s*\w+\s*,\s*\w+\s*\)", PLAY)))

i_wj = PLAY.index("async function watchJob(")
sec_wj = PLAY[i_wj:PLAY.index("\n}", i_wj) + 2]
ck("watchJob gọi không có say vẫn toast như cũ (lúc running và lúc xong/lỗi)",
   bool(re.search(r"if\s*\(\s*say\s*\)\s*say\([^;]+\)\s*;\s*else\s+toast\(", sec_wj))
   and bool(re.search(r"if\s*\(\s*!\s*say\s*\)\s*toast\(", sec_wj)),
   sec_wj)

i_api = PLAY.index("async function api(path, opt)")
i_api_at = PLAY.index("async function apiAt(base, path, opt)", i_api)
sec_api = PLAY[i_api:i_api_at]
sec_api_at = PLAY[i_api_at:PLAY.index("const sysDown", i_api_at)]
ck('hàm api có header "Accept-Language", hàm apiAt giữ nguyên không sửa',
   '"Accept-Language"' in sec_api and '"Accept-Language"' not in sec_api_at)

i_sr = PLAY.index("function storeRow(")
sec_sr = PLAY[i_sr:PLAY.index("function storeSyncBasicBtn(", i_sr)]
ck("storeRow không dùng innerHTML", "innerHTML" not in sec_sr, sec_sr)
ck("có const nbq và storeRow dùng nbq(note.text)",
   bool(re.search(r"(?m)^const nbq\s*=", PLAY)) and "nbq(note.text)" in sec_sr)

ck("không còn chữ kguide trong play.html", "kguide" not in PLAY)

i_si = PLAY.index("async function storeInstall(")
sec_si = PLAY[i_si:PLAY.index("async function storeBasicInstall(", i_si)]
m_close = re.search(
    r'if\s*\(\s*r\.state\s*===\s*"done"\s*&&\s*play\s*\)\s*\{[^}]*\$\("storedlg"\)\.hidden\s*=\s*true',
    sec_si, re.S)
ck("storeInstall đóng bảng (#storedlg.hidden = true) khi play và done", bool(m_close), sec_si)

node_bin = shutil.which("node")
if not node_bin:
    print("  bỏ qua: không có node trong PATH để chạy node --check", flush=True)
else:
    scripts = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", PLAY, re.S | re.I)
    ck("play.html có ít nhất 1 khối <script> nội tuyến", len(scripts) >= 1, len(scripts))
    bad_js = []
    td_js = tempfile.mkdtemp(prefix="cb_3112_js_")
    try:
        for idx, code in enumerate(scripts):
            fp = os.path.join(td_js, f"s{idx}.js")
            with open(fp, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(code)
            p = subprocess.run([node_bin, "--check", fp], capture_output=True, text=True, timeout=20)
            if p.returncode != 0:
                bad_js.append((idx, (p.stderr or p.stdout).strip()[:300]))
    finally:
        shutil.rmtree(td_js, ignore_errors=True)
    ck(f"node --check đạt cả {len(scripts)} khối <script> nội tuyến của play.html", not bad_js, bad_js)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""Kiểm tĩnh #30 — tối ưu tốc độ vào trang web CloudBlue (blueroblox-site/play.html & blueroblox-site/index.html).
   Chỉ dùng thư viện chuẩn.
   Chạy:  python .github/app-check/test_web_fast.py [thư mục gốc repo]"""
import os, re, shutil, subprocess, sys, tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PLAY_PATH = os.path.join(ROOT, "blueroblox-site", "play.html")
INDEX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:400])


def extract_fn(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    depth = 0
    in_s = ""
    esc = False
    k = j
    n = len(src)
    while k < n:
        ch = src[k]
        if in_s:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == in_s:
                in_s = ""
        else:
            if ch in ("'", '"', "`"):
                in_s = ch
            elif ch == "/" and k + 1 < n and src[k + 1] == "/":
                nl = src.find("\n", k)
                k = n if nl < 0 else nl
                continue
            elif ch == "/" and k + 1 < n and src[k + 1] == "*":
                ed = src.find("*/", k + 2)
                k = n if ed < 0 else ed + 2
                continue
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return src[i:k + 1]
        k += 1
    return ""


def check_node_syntax(label, js_code):
    node = shutil.which("node")
    if not node:
        return
    fd, tmp_js = tempfile.mkstemp(suffix=".js", prefix="cb_fast_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(js_code)
        r = subprocess.run([node, "--check", tmp_js], capture_output=True, text=True)
        ck(f"node --check {label} hợp lệ cú pháp JS", r.returncode == 0, r.stderr or r.stdout)
    finally:
        try:
            os.remove(tmp_js)
        except OSError:
            pass


play = open(PLAY_PATH, encoding="utf-8").read()
idx = open(INDEX_PATH, encoding="utf-8").read()

play_head = play[:play.find("</head>")] if "</head>" in play else ""
play_scripts = re.findall(r"<script(?:\s[^>]*)?>(.*?)</script>", play, re.S)
play_main = next((s for s in play_scripts if "const VER =" in s), "")

print("1. play.html — <head> không chặn vẽ & tải sẵn supabase-js")
m_font = re.search(
    r'<link\s+rel="stylesheet"\s+href="(https://fonts\.googleapis\.com/css2\?[^"]+)"[^>]*>',
    play_head,
)
font_tag = m_font.group(0) if m_font else ""
font_url = m_font.group(1) if m_font else ""
ck(
    'thẻ phông Google Fonts có media="print" và onload="this.media=\'all\'"',
    bool(font_tag) and 'media="print"' in font_tag and "onload=\"this.media='all'\"" in font_tag,
    font_tag,
)
ck(
    "ngay sau thẻ phông có <noscript><link rel=\"stylesheet\" href=\"…cùng URL…\"></noscript>",
    bool(font_url)
    and f'{font_tag}<noscript><link rel="stylesheet" href="{font_url}"></noscript>' in play_head,
)
ck(
    'có <link rel="preconnect" href="https://cdn.jsdelivr.net"> trong <head>',
    '<link rel="preconnect" href="https://cdn.jsdelivr.net">' in play_head
    or '<link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>' in play_head,
)
m_preload = re.search(r'<link\s+rel="preload"\s+as="script"\s+href="([^"]*supabase[^"]*)"', play_head)
m_sb_src = re.search(r'<script\s+src="([^"]*supabase[^"]*)"\s*></script>', play)
ck(
    "URL <link rel=\"preload\" as=\"script\"> trùng hệt URL <script src> supabase-js",
    bool(m_preload) and bool(m_sb_src) and m_preload.group(1) == m_sb_src.group(1),
    (m_preload and m_preload.group(1), m_sb_src and m_sb_src.group(1)),
)

print("2. play.html — phiên bản & bản lưu danh sách máy (cb_list_v1)")
m_ver = re.search(r'const VER = "web-(\d+)\.(\d+)";', play_main)
ck(
    'VER >= "web-3.85" và có chú thích web-3.85 (#30)',
    bool(m_ver) and (int(m_ver.group(1)), int(m_ver.group(2))) >= (3, 85) and "web-3.85" in play_main[:play_main.find("\n", play_main.find("const VER ="))],
    m_ver and m_ver.group(0),
)

list_uid_fn = extract_fn(play_main, "function listUid(")
list_get_fn = extract_fn(play_main, "function listCacheGet(")
list_put_fn = extract_fn(play_main, "function listCachePut(")
list_drop_fn = extract_fn(play_main, "function listCacheDrop(")
show_list_fn = extract_fn(play_main, "async function showList(")
show_login_fn = extract_fn(play_main, "function showLogin(")

ck(
    "khai báo LIST_KEY = cb_list_v1 và LIST_MAX_AGE = 7 ngày (7 * 864e5)",
    'LIST_KEY = "cb_list_v1"' in play_main and "7 * 864e5" in play_main,
)
ck(
    "listUid() đọc đồng bộ sb-<ref>-auth-token, chỉ lấy user.id/email và KHÔNG đụng access_token / refresh_token",
    bool(list_uid_fn)
    and '"-auth-token"' in list_uid_fn
    and "CFG.url" in list_uid_fn
    and "access_token" not in list_uid_fn
    and "refresh_token" not in list_uid_fn,
    list_uid_fn,
)
ck(
    "listCacheGet() bỏ qua TEST / TILE, kiểm v === 1, uid khớp listUid(), mảng rows/vps và tuổi trong [0, 7 ngày]",
    bool(list_get_fn)
    and "TEST" in list_get_fn
    and "TILE" in list_get_fn
    and "listUid()" in list_get_fn
    and "d.v !== 1" in list_get_fn
    and "d.uid !== u.id" in list_get_fn
    and "Array.isArray(d.rows)" in list_get_fn
    and "Array.isArray(d.vps)" in list_get_fn
    and "LIST_MAX_AGE" in list_get_fn
    and "age < 0" in list_get_fn,
    list_get_fn,
)
ck(
    "listCachePut() bỏ qua TEST / TILE và bọc try/catch nuốt lỗi bộ nhớ đầy",
    bool(list_put_fn) and "TEST" in list_put_fn and "TILE" in list_put_fn and "LIST_KEY" in list_put_fn and "catch" in list_put_fn,
    list_put_fn,
)
ck(
    "listCacheDrop() xoá LIST_KEY trong try/catch",
    bool(list_drop_fn) and "removeItem(LIST_KEY)" in list_drop_fn and "catch" in list_drop_fn,
    list_drop_fn,
)
ck(
    "showLogin() gọi listCacheDrop()",
    bool(show_login_fn) and "listCacheDrop();" in show_login_fn,
    show_login_fn,
)
ck(
    'play.html có nghe sb.auth.onAuthStateChange xoá bản lưu khi SIGNED_OUT (bọc if (sb))',
    "onAuthStateChange" in play_main and '"SIGNED_OUT"' in play_main and "listCacheDrop()" in play_main[play_main.find("onAuthStateChange"):play_main.find("onAuthStateChange") + 160],
)

pos_load_mine = show_list_fn.find("await loadMine()")
pos_last_wall = show_list_fn.rfind("wallRender()")
after_load = show_list_fn[pos_load_mine:pos_last_wall] if pos_load_mine >= 0 and pos_last_wall > pos_load_mine else ""
ck(
    "showList() có bộ đếm lượt (++showList.seq), khởi tạo showList.seq = 0, vẽ sẵn từ listCacheGet()",
    bool(show_list_fn)
    and "++showList.seq" in show_list_fn
    and "showList.seq = 0;" in play_main
    and "listCacheGet()" in show_list_fn,
)
ck(
    'showList() kiểm tk !== showList.seq và document.body.dataset.view !== "v-list" sau session() và trước wallRender() sau loadMine()',
    show_list_fn.count("tk !== showList.seq") >= 3
    and show_list_fn.count('document.body.dataset.view !== "v-list"') >= 3
    and "tk !== showList.seq" in after_load
    and 'document.body.dataset.view !== "v-list"' in after_load
    and "listCachePut(" in after_load
    and "pre.sig" in after_load,
    after_load,
)
ck(
    "showList() xoá bản lưu khi không có phiên (!s -> listCacheDrop)",
    "if (!s)" in show_list_fn and "listCacheDrop()" in show_list_fn[show_list_fn.find("if (!s)"):show_list_fn.find("if (!s)") + 140],
)
check_node_syntax("play.html <script> chính", play_main)

print("3. index.html — xin sẵn settings & product_list ở <head>")
pos_cfg = idx.find("window.BR_CONFIG")
pos_early = idx.find("window.__cbEarly")
m_idx_sb = re.search(r'<script\s+src="[^"]*supabase[^"]*"\s*></script>', idx)
pos_idx_sb = m_idx_sb.start() if m_idx_sb else -1
ck(
    "thẻ xin sẵn (window.__cbEarly) nằm SAU window.BR_CONFIG và TRƯỚC <script src=…supabase.js>",
    pos_cfg >= 0 and pos_early > pos_cfg and pos_idx_sb > pos_early,
    (pos_cfg, pos_early, pos_idx_sb),
)

early_script = ""
for m in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", idx, re.S):
    if "window.__cbEarly" in m.group(1) and "settings?select=data&id=eq.1" in m.group(1):
        early_script = m.group(1)
        break
ck(
    "thẻ xin sẵn gọi settings & product_list bằng khoá công khai và KHÔNG chứa localStorage / access_token",
    bool(early_script)
    and "settings?select=data&id=eq.1" in early_script
    and "product_list?select=*&order=sort.asc" in early_script
    and "localStorage" not in early_script
    and "access_token" not in early_script,
    early_script[:300],
)
if early_script:
    check_node_syntax("index.html <script> xin sẵn", early_script)

early_take_fn = extract_fn(idx, "function cbEarlyTake(")
load_settings_fn = extract_fn(idx, "async function loadSettings(")
load_products_fn = extract_fn(idx, "async function loadProducts(")

ck(
    "cbEarlyTake(k) dùng 1 lần (e[k] = null) và bỏ qua khi quá 15000 ms",
    bool(early_take_fn) and "15000" in early_take_fn and "e[k] = null" in early_take_fn,
    early_take_fn,
)
ck(
    'loadSettings() dùng cbEarlyTake("settings") và vẫn giữ nguyên câu sb.from("settings").select("data").eq("id", 1).maybeSingle()',
    bool(load_settings_fn)
    and 'cbEarlyTake("settings")' in load_settings_fn
    and 'sb.from("settings").select("data").eq("id", 1).maybeSingle()' in load_settings_fn
    and "sysDownErr(error)" in load_settings_fn
    and "JSON.stringify(data.data) === pre" in load_settings_fn,
    load_settings_fn,
)
ck(
    'loadProducts() dùng cbEarlyTake("products") và vẫn giữ nguyên câu sb.from("product_list").select("*").order("sort")',
    bool(load_products_fn)
    and 'cbEarlyTake("products")' in load_products_fn
    and 'sb.from("product_list").select("*").order("sort")' in load_products_fn
    and "sysDownErr(error)" in load_products_fn
    and "JSON.stringify(data || []) === pre" in load_products_fn,
    load_products_fn,
)

pos_idx_auth = idx.find("sb.auth.onAuthStateChange((ev, s)")
auth_chunk = idx[pos_idx_auth:pos_idx_auth + 500] if pos_idx_auth >= 0 else ""
ck(
    'index.html xoá cb_list_v1 khi sự kiện SIGNED_OUT trong onAuthStateChange chính',
    bool(auth_chunk) and '"SIGNED_OUT"' in auth_chunk and 'localStorage.removeItem("cb_list_v1")' in auth_chunk,
    auth_chunk[:300],
)

print(f"\n{PASS} đạt / {FAIL} trượt")
sys.exit(0 if FAIL == 0 else 1)

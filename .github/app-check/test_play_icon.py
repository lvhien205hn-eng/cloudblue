# -*- coding: utf-8 -*-
"""24/12 · Gói R — Bản CH Play luôn giữ 1 biểu tượng chuẩn (gỡ alias Noel .HomeNoel khỏi src/play).
   Kiểm tĩnh các manifest (play, main, web), NoelIcon.java, play_scope.py và workflow app-check.yml.
   Chạy:  python .github/app-check/test_play_icon.py [thư mục gốc repo]"""
import importlib.util
import os
import re
import struct
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

PLAY_MF = os.path.join(ROOT, "android-app", "app", "src", "play", "AndroidManifest.xml")
MAIN_MF = os.path.join(ROOT, "android-app", "app", "src", "main", "AndroidManifest.xml")
WEB_MF = os.path.join(ROOT, "android-app", "app", "src", "web", "AndroidManifest.xml")
NOEL_JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "NoelIcon.java")
LOGIN_JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "LoginActivity.java")
API_JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "Api.java")
SCOPE_PY = os.path.join(ROOT, ".github", "app-check", "play_scope.py")
WF_CHK = os.path.join(ROOT, ".github", "workflows", "app-check.yml")


def rd(path):
    """Đọc tệp UTF-8 và chuẩn hoá xuống dòng LF; trả chuỗi rỗng nếu không tồn tại."""
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


def strip_xml_comments(text):
    """Bỏ toàn bộ khối chú thích XML <!-- ... --> trước khi so khớp."""
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)


def has_tag_attrs(xml_text, tag, attrs):
    """Kiểm tra có thẻ <tag ...> mang đủ các cặp thuộc tính (không phụ thuộc thứ tự hay khoảng trắng)."""
    pattern = re.compile(r"<" + re.escape(tag) + r"\b[^>]*>", re.DOTALL)
    for m in pattern.finditer(xml_text):
        chunk = m.group(0)
        if all(
            re.search(r"\b" + re.escape(k) + r'\s*=\s*"' + re.escape(v) + r'"', chunk)
            for k, v in attrs.items()
        ):
            return True
    return False


def extract_method_body(src, sig_pattern):
    """Tách thân hàm Java (đã bỏ chú thích) bằng cách đếm ngoặc { }."""
    m = re.search(sig_pattern, src)
    if not m:
        return ""
    i = src.find("{", m.end() - 1)
    if i < 0:
        return ""
    n = len(src)
    depth = 0
    out = []
    while i < n:
        ch = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if ch == "/" and nxt == "/":
            i += 2
            while i < n and src[i] != "\n":
                i += 1
            continue
        if ch == "/" and nxt == "*":
            i += 2
            while i + 1 < n and not (src[i] == "*" and src[i + 1] == "/"):
                i += 1
            i += 2
            continue
        if ch in ('"', "'"):
            q = ch
            out.append(ch)
            i += 1
            while i < n:
                c = src[i]
                out.append(c)
                i += 1
                if c == "\\" and i < n:
                    out.append(src[i])
                    i += 1
                elif c == q:
                    break
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            out.append(ch)
            if depth == 0:
                return "".join(out)
            i += 1
            continue
        out.append(ch)
        i += 1
    return ""


PASSED = 0
FAILED = 0


def check(name, cond, detail=""):
    """Ghi nhận và in kết quả 1 ca kiểm."""
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print(f"  ✔ {name}")
    else:
        FAILED += 1
        suffix = f" → {str(detail)[:300]}" if detail else ""
        print(f"  ✘ {name}{suffix}")


play_xml = strip_xml_comments(rd(PLAY_MF))
main_xml = strip_xml_comments(rd(MAIN_MF))
web_xml = strip_xml_comments(rd(WEB_MF))
noel_src = rd(NOEL_JAVA)
login_src = rd(LOGIN_JAVA)
api_src = rd(API_JAVA)
wf_chk = rd(WF_CHK)

# 1. Play manifest gỡ alias Noel .HomeNoel và Tết .HomeTet
print("1. Bản CH Play gỡ biểu tượng Noel .HomeNoel và Tết .HomeTet")
check(
    "play manifest gỡ activity-alias .HomeNoel bằng tools:node=\"remove\"",
    has_tag_attrs(play_xml, "activity-alias", {"android:name": ".HomeNoel", "tools:node": "remove"}),
)
check(
    "play manifest gỡ activity-alias .HomeTet bằng tools:node=\"remove\"",
    has_tag_attrs(play_xml, "activity-alias", {"android:name": ".HomeTet", "tools:node": "remove"}),
)

# 2. Play manifest vẫn gỡ đủ các thành phần & quyền không dành cho CH Play
print("2. Bản CH Play vẫn gỡ đủ thành phần bản web / máy cloud")
PLAY_REMOVALS = [
    ("activity-alias", ".Clone1"),
    ("activity-alias", ".Clone2"),
    ("activity-alias", ".Clone3"),
    ("activity-alias", ".Clone4"),
    ("activity", ".CloneLaunch"),
    ("receiver", ".Updater$Result"),
    ("uses-permission", "android.permission.REQUEST_INSTALL_PACKAGES"),
    ("uses-permission", "android.permission.UPDATE_PACKAGES_WITHOUT_USER_ACTION"),
]
for tag, name in PLAY_REMOVALS:
    check(
        f'play manifest gỡ {tag} "{name}" bằng tools:node="remove"',
        has_tag_attrs(play_xml, tag, {"android:name": name, "tools:node": "remove"}),
    )

# 3. Play manifest giữ nguyên biểu tượng chuẩn .LoginActivity
print("3. Bản CH Play giữ biểu tượng chuẩn và không tự thêm biểu tượng mới")
check(
    "play manifest KHÔNG có thẻ nào tên .LoginActivity",
    bool(play_xml)
    and re.search(r'<[^>]*\bandroid:name\s*=\s*"\.LoginActivity"[^>]*>', play_xml, re.DOTALL) is None,
)

# 4. Play manifest không khai thêm intent-filter hay LAUNCHER
check(
    "play manifest không khai thêm intent-filter hay android.intent.category.LAUNCHER",
    bool(play_xml)
    and "intent-filter" not in play_xml
    and "android.intent.category.LAUNCHER" not in play_xml,
)

# 5. Main manifest giữ nguyên 2 alias cho bản web
print("4. Bản gốc (main) và bản web giữ nguyên cơ chế đổi logo Noel")
check(
    'main manifest vẫn khai activity-alias .LoginActivity (enabled="true", targetActivity=".LoginScreen")',
    has_tag_attrs(
        main_xml,
        "activity-alias",
        {
            "android:name": ".LoginActivity",
            "android:enabled": "true",
            "android:targetActivity": ".LoginScreen",
        },
    ),
)
check(
    'main manifest vẫn khai activity-alias .HomeNoel (enabled="false", targetActivity=".LoginScreen")',
    has_tag_attrs(
        main_xml,
        "activity-alias",
        {
            "android:name": ".HomeNoel",
            "android:enabled": "false",
            "android:targetActivity": ".LoginScreen",
        },
    ),
)
check(
    'main manifest khai activity-alias .HomeTet (enabled="false", targetActivity=".LoginScreen", icon/roundIcon Tết)',
    has_tag_attrs(
        main_xml,
        "activity-alias",
        {
            "android:name": ".HomeTet",
            "android:enabled": "false",
            "android:targetActivity": ".LoginScreen",
            "android:icon": "@mipmap/ic_launcher_tet",
            "android:roundIcon": "@mipmap/ic_launcher_tet_round",
        },
    ),
)

# 6. Web manifest không đụng HomeNoel / HomeTet
check(
    "web manifest không chứa chuỗi HomeNoel",
    bool(web_xml) and "HomeNoel" not in web_xml,
)
check(
    "web manifest không chứa chuỗi HomeTet",
    bool(web_xml) and "HomeTet" not in web_xml,
)

# 6b. Đủ 10 tệp PNG logo Tết (ic_launcher_tet & ic_launcher_tet_round) ở 5 mật độ đúng kích thước IHDR
print("4b. Ảnh logo Tết Android (10 tệp mipmap, đúng kích thước IHDR)")
TET_SIZES = [
    ("mdpi", 48),
    ("hdpi", 72),
    ("xhdpi", 96),
    ("xxhdpi", 144),
    ("xxxhdpi", 192),
]
RES_DIR = os.path.join(ROOT, "android-app", "app", "src", "main", "res")
for dens, want_px in TET_SIZES:
    for fname in ("ic_launcher_tet.png", "ic_launcher_tet_round.png"):
        p = os.path.join(RES_DIR, f"mipmap-{dens}", fname)
        ok = False
        detail = "thiếu tệp"
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                hdr = fh.read(24)
            if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
                w, h = struct.unpack(">II", hdr[16:24])
                ok = (w == want_px and h == want_px)
                detail = f"{w}x{h} (cần {want_px}x{want_px})"
            else:
                detail = "không phải PNG/IHDR hợp lệ"
        check(f"mipmap-{dens}/{fname} kích thước {want_px}x{want_px}", ok, detail)

# 7. NoelIcon.apply bọc try/catch trước khi gọi get/setComponentEnabledSetting và hỗ trợ công tắc Tết
print("5. NoelIcon.java hỗ trợ công tắc Tết và nuốt êm lỗi khi thiếu alias .HomeNoel / .HomeTet")
sig = "static void apply(Context c)"
sig_idx = noel_src.find(sig)
apply_body = noel_src[sig_idx:] if sig_idx >= 0 else ""
pos_try = apply_body.find("try {")
pos_get = apply_body.find("getComponentEnabledSetting(")
pos_set = apply_body.find("setComponentEnabledSetting(")
pos_catch = apply_body.find("catch (Exception")
check(
    "NoelIcon.apply có try { trước get/setComponentEnabledSetting và có catch (Exception sau đó",
    sig_idx >= 0
    and pos_try >= 0
    and pos_try < pos_get
    and pos_try < pos_set
    and pos_catch > pos_get
    and pos_catch > pos_set,
    f"sig={sig_idx}, try={pos_try}, get={pos_get}, set={pos_set}, catch={pos_catch}",
)
for tok in ("tet_on", "tet_until", "tet_logo", ".HomeTet"):
    check(f'NoelIcon.java có chuỗi "{tok}"', tok in noel_src)

resume_body = extract_method_body(login_src, r"\bvoid\s+onResume\s*\(\s*\)\s*\{")
check(
    "LoginActivity.onResume gọi NoelIcon.load()",
    bool(resume_body) and "NoelIcon.load()" in resume_body,
    resume_body,
)

stop_body = extract_method_body(login_src, r"\bvoid\s+onStop\s*\(\s*\)\s*\{")
check(
    "LoginActivity.onStop giữ biểu tượng khi khách sang trình duyệt (webOut) hoặc đang gõ dở user/mail/pass/pass2, không tự gọi NoelIcon.apply(",
    "StreamPool.giuLogo = !isFinishing() && (webOut || !trong);" in stop_body
    and all(f"blank({k})" in stop_body for k in ("user", "mail", "pass", "pass2"))
    and "NoelIcon.apply(" not in login_src,
    stop_body[:300],
)
# 02/01/2027: vừa đăng nhập xong app văng ra màn chính (đổi biểu tượng lúc app còn ở trước mặt) → đếm từ màn đăng nhập + chờ 2 giây + hỏi lại hệ thống
pool_txt = rd(os.path.join(os.path.dirname(NOEL_JAVA), "StreamPool.java"))
check("LoginActivity.onCreate gọi StreamPool.init(this) trước khi có thể mở MainActivity",
   0 < login_src.find("StreamPool.init(this);") < login_src.find("openMain(); return; }"))
check("StreamPool chỉ đổi biểu tượng khi startedCount == 0, không bị giữ, và app không còn ở trước mặt khách",
   "if (app != null && startedCount == 0 && !giuLogo && !dangHien()) NoelIcon.apply(app);" in pool_txt and pool_txt.count("NoelIcon.apply(") == 1)
_ms = re.search(r"DOI_LOGO_MS = (\d+);", pool_txt)
check("StreamPool chờ ≥ 1 giây sau khi ra nền và huỷ khi khách mở lại", _ms is not None and int(_ms.group(1)) >= 1000
   and "MAIN.removeCallbacks(DOI_LOGO);\n                KeepService.stop(app);" in pool_txt.replace("\r\n", "\n"))

pub_body = extract_method_body(api_src, r"\bpublic\s+static\s+Object\s+getPublic\s*\([^)]*\)[^{]*\{")
check(
    'Api.getPublic có "apikey", KHÔNG có "Authorization" và KHÔNG gọi token()',
    bool(pub_body)
    and '"apikey"' in pub_body
    and "Authorization" not in pub_body
    and re.search(r"\btoken\s*\(", pub_body) is None,
    pub_body,
)

fetch_body = extract_method_body(noel_src, r"\bstatic\s+void\s+fetch\s*\([^)]*\)\s*\{")
pos_logged = fetch_body.find("Api.loggedIn()")
pos_get_auth = fetch_body.find("Api.get(")
pos_get_pub = fetch_body.find("Api.getPublic(")
check(
    "NoelIcon.fetch dùng Api.loggedIn() để chọn Api.get / Api.getPublic",
    bool(fetch_body)
    and pos_logged >= 0
    and pos_get_auth > pos_logged
    and pos_get_pub > pos_logged,
    f"loggedIn={pos_logged}, get={pos_get_auth}, getPublic={pos_get_pub}",
)

# 8. play_scope.py phân loại đúng phạm vi build CH Play
print("6. Phạm vi build CH Play (play_scope.py) và workflow kiểm thử")
scope_mod = None
if os.path.exists(SCOPE_PY):
    spec = importlib.util.spec_from_file_location("play_scope", SCOPE_PY)
    scope_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope_mod)

play_only = getattr(scope_mod, "play_only", None)
check(
    "play_scope.play_only chỉ nhận src/play/AndroidManifest.xml trả True",
    callable(play_only) and play_only(["android-app/app/src/play/AndroidManifest.xml"]) is True,
)
check(
    "play_scope.play_only có thêm src/main/AndroidManifest.xml trả False",
    callable(play_only)
    and play_only([
        "android-app/app/src/play/AndroidManifest.xml",
        "android-app/app/src/main/AndroidManifest.xml",
    ])
    is False,
)

# 9. app-check.yml có dòng chạy test_play_icon.py
check(
    "app-check.yml có dòng chạy test_play_icon.py",
    re.search(r"(?m)^\s*python\s+\.\.\\\.github\\app-check\\test_play_icon\.py\s+\.\.\s*$", wf_chk) is not None,
)

print(f"\n{PASSED} đạt / {FAILED} lỗi")
sys.exit(1 if FAILED else 0)

# -*- coding: utf-8 -*-
"""24/12 · Gói Q2 (#42) — Quà người thử nghiệm CH Play (tách riêng src/play + build riêng .aab).
   Kiểm tĩnh phần Android (src/main, src/web, src/play), play_scope.py và workflow android-app.yml / app-check.yml.
   Chạy:  python .github/app-check/test_play_trial.py [thư mục gốc repo]"""
import importlib.util
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MAIN_DIR = os.path.join(ROOT, "android-app", "app", "src", "main")
WEB_DIR = os.path.join(ROOT, "android-app", "app", "src", "web")
PLAY_DIR = os.path.join(ROOT, "android-app", "app", "src", "play")
PKG_REL = os.path.join("java", "shop", "blueroblox", "app")

MAIN_PT = os.path.join(MAIN_DIR, PKG_REL, "PlayTrial.java")
WEB_PT = os.path.join(WEB_DIR, PKG_REL, "PlayTrial.java")
PLAY_PT = os.path.join(PLAY_DIR, PKG_REL, "PlayTrial.java")
PLAY_PAY = os.path.join(PLAY_DIR, PKG_REL, "PlayPay.java")
SCOPE_PY = os.path.join(ROOT, ".github", "app-check", "play_scope.py")
WF_AND = os.path.join(ROOT, ".github", "workflows", "android-app.yml")
WF_CHK = os.path.join(ROOT, ".github", "workflows", "app-check.yml")


def rd(path):
    if not os.path.exists(path):
        return ""
    return open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")


def scan_dir(base, needles):
    hits = []
    if not os.path.isdir(base):
        return hits
    for dp, _, fns in os.walk(base):
        for fn in fns:
            p = os.path.join(dp, fn)
            if not fn.endswith((".java", ".kt", ".xml", ".gradle", ".pro", ".json", ".txt")):
                continue
            txt = rd(p)
            rel = os.path.relpath(p, ROOT).replace("\\", "/")
            for n in needles:
                if n in txt:
                    hits.append((rel, n))
    return hits


def fn_body(src, sig):
    i = src.find(sig)
    if i < 0:
        return ""
    j = src.find("{", i)
    if j < 0:
        return ""
    d = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            d += 1
        elif src[k] == "}":
            d -= 1
            if d == 0:
                return src[j:k + 1]
    return ""


def split_steps(yml_text):
    """Tách danh sách các khối step trong jobs.build.steps của android-app.yml."""
    m = re.search(r"(?m)^    steps:\s*$", yml_text)
    if not m:
        return []
    body = yml_text[m.end():]
    starts = [x.start() for x in re.finditer(r"(?m)^      - ", body)]
    blocks = []
    for idx, pos in enumerate(starts):
        end = starts[idx + 1] if idx + 1 < len(starts) else len(body)
        blocks.append(body[pos:end])
    return blocks


OK = [0, 0]


def ck(name, cond, detail=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(detail)[:320])


PT = rd(PLAY_PT)
PP = rd(PLAY_PAY)
Y_AND = rd(WF_AND)
Y_CHK = rd(WF_CHK)

print("1. Tách riêng mã nguồn (src/main & src/web sạch, chỉ có ở src/play)")
ck("KHÔNG có src/main/java/shop/blueroblox/app/PlayTrial.java", not os.path.exists(MAIN_PT))
ck("KHÔNG có src/web/java/shop/blueroblox/app/PlayTrial.java", not os.path.exists(WEB_PT))
ck("CÓ src/play/java/shop/blueroblox/app/PlayTrial.java", os.path.exists(PLAY_PT))

main_pt_hits = scan_dir(MAIN_DIR, ("PlayTrial",))
ck("Không tệp nào dưới src/main/ chứa PlayTrial", not main_pt_hits, main_pt_hits)

main_tok_hits = scan_dir(MAIN_DIR, ("x-cb-pkg", "play_trial", "TRIAL_"))
ck("Không tệp nào dưới src/main/ chứa x-cb-pkg / play_trial / TRIAL_", not main_tok_hits, main_tok_hits)

web_hits = scan_dir(WEB_DIR, ("PlayTrial", "x-cb-pkg", "play_trial", "TRIAL_"))
ck("Không tệp nào dưới src/web/ chứa PlayTrial / x-cb-pkg / play_trial / TRIAL_", not web_hits, web_hits)

ck("PlayTrial.java khai báo đúng package shop.blueroblox.app và final class PlayTrial",
   "package shop.blueroblox.app;" in PT and "final class PlayTrial" in PT)


print("2. Android src/play — PlayTrial.java")
ck("PlayTrial.java có header x-cb-pkg và gói vn.cloudblue.app",
   '"x-cb-pkg"' in PT and '"vn.cloudblue.app"' in PT)

ck("PlayTrial.java gọi 2 RPC play_trial_status và cloudphone_play_trial",
   '"play_trial_status"' in PT and '"cloudphone_play_trial"' in PT)

ck("PlayTrial.java dùng Api.PLAY, Api.http(, Api.token(), Api.friendly(, Api.mustUpdate()",
   all(k in PT for k in ("Api.PLAY", "Api.http(", "Api.token()", "Api.friendly(", "Api.mustUpdate()")))

ck("PlayTrial.java có later_, isFinishing, chống bấm 2 lần, Ui.sheet(, Ui.card(",
   all(k in PT for k in ("later_", "isFinishing", "busy[0]", "Ui.sheet(", "Ui.card(")))

ck("PlayTrial.java KHÔNG gọi Api.rpc(", "Api.rpc(" not in PT)
ck("PlayTrial.java KHÔNG chứa chuỗi refresh", "refresh" not in PT.lower())

why_fn = fn_body(PT, "private static String why(")
TRIAL_CODES = (
    "TRIAL_DEVICE_USED",
    "TRIAL_USED",
    "TRIAL_FULL",
    "TRIAL_OFF",
    "TRIAL_PLAY_ONLY",
    "TRIAL_NO_DEVICE",
    "TRIAL_TOPUP",
)
for code in TRIAL_CODES:
    m = re.search(
        r'\{\s*"' + re.escape(code) + r'"\s*,\s*"([^"]+)"\s*,\s*"([^"]+)"\s*\}',
        why_fn,
        re.S,
    )
    has_vi = bool(m and any(ord(ch) > 127 for ch in m.group(1)))
    has_en = bool(m and m.group(2).strip() and m.group(1).strip() != m.group(2).strip())
    ck(f"PlayTrial.why có đủ Việt + Anh cho mã {code}", bool(m and has_vi and has_en), m.groups() if m else "missing")

ck("PlayTrial xử lý thiếu hàm máy chủ (Could not find the function) và chuyển tab MainActivity.T_HOME",
   "Could not find the function" in why_fn and "MainActivity.T_HOME" in PT)


print("3. Android src/play — PlayPay.java")
pp_resume = fn_body(PP, "static void resume(")
pos_pt_res = pp_resume.find("PlayTrial.resume(a, credited);")
pos_login = pp_resume.find("if (!Api.loggedIn()) return;")
ck("PlayPay.resume gọi PlayTrial.resume(a, credited);", pos_pt_res >= 0, pp_resume)
ck("PlayTrial.resume(a, credited); đứng TRƯỚC if (!Api.loggedIn()) return;",
   0 <= pos_pt_res < pos_login, (pos_pt_res, pos_login))

pp_sheet = fn_body(PP, "private void showSheet(")
ck("PlayPay.showSheet chèn PlayTrial.card( khi PlayTrial.live()",
   "PlayTrial.live()" in pp_sheet and "PlayTrial.card(" in pp_sheet, pp_sheet[:300])


print("4. Phạm vi build CH Play — .github/app-check/play_scope.py")
scope_mod = None
if os.path.exists(SCOPE_PY):
    spec = importlib.util.spec_from_file_location("play_scope", SCOPE_PY)
    scope_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scope_mod)

ck("Nạp play_scope.py qua importlib và có hàm play_only",
   scope_mod is not None and callable(getattr(scope_mod, "play_only", None)))

play_only = getattr(scope_mod, "play_only", lambda _x: None)
SCOPE_CASES = [
    ("chỉ tệp trong src/play/", ["android-app/app/src/play/java/shop/blueroblox/app/PlayTrial.java"], True),
    ("src/play/ + android-app.yml", ["android-app/app/src/play/java/shop/blueroblox/app/PlayTrial.java", ".github/workflows/android-app.yml"], True),
    ("chỉ .github/workflows/android-app.yml", [".github/workflows/android-app.yml"], True),
    ("src/play/ + blueroblox-site/chplay.html", ["android-app/app/src/play/java/shop/blueroblox/app/PlayTrial.java", "blueroblox-site/chplay.html"], True),
    ("src/play/ + src/main/Api.java", ["android-app/app/src/play/java/shop/blueroblox/app/PlayTrial.java", "android-app/app/src/main/java/shop/blueroblox/app/Api.java"], False),
    ("android-app/app/build.gradle", ["android-app/app/build.gradle"], False),
    ("src/web/Updater.java", ["android-app/app/src/web/java/shop/blueroblox/app/Updater.java"], False),
    ("danh sách rỗng []", [], False),
    ("chỉ blueroblox-site/index.html", ["blueroblox-site/index.html"], False),
]
for label, files, want in SCOPE_CASES:
    got = play_only(files)
    ck(f"play_only({label}) == {want}", got is want, f"got={got!r}")

cli_ok = False
cli_detail = ""
if os.path.exists(SCOPE_PY):
    r1 = subprocess.run([sys.executable, SCOPE_PY], input="android-app/app/src/play/java/shop/blueroblox/app/PlayTrial.java\n", text=True, capture_output=True)
    r0 = subprocess.run([sys.executable, SCOPE_PY], input="android-app/app/build.gradle\n", text=True, capture_output=True)
    cli_ok = (r1.returncode == 0 and r1.stdout.strip() == "1" and r0.returncode == 0 and r0.stdout.strip() == "0")
    cli_detail = (r1.returncode, r1.stdout.strip(), r0.returncode, r0.stdout.strip())
ck("Chạy trực tiếp play_scope.py qua stdin in 1 / 0 và mã thoát luôn 0", cli_ok, cli_detail)


print("5. Workflow — android-app.yml & app-check.yml")
ck("android-app.yml có workflow_dispatch.inputs.target với lựa chọn all và play",
   re.search(r"workflow_dispatch:\s*\n\s+inputs:\s*\n\s+target:", Y_AND) is not None
   and re.search(r"(?m)^\s+-\s+all\s*$", Y_AND) is not None
   and re.search(r"(?m)^\s+-\s+play\s*$", Y_AND) is not None)

steps = split_steps(Y_AND)
scope_steps = [b for b in steps if "id: scope" in b]
ck("android-app.yml có bước id: scope gọi play_scope.py và ghi PLAY_ONLY",
   len(scope_steps) == 1 and "play_scope.py" in scope_steps[0] and "PLAY_ONLY=" in scope_steps[0])

WEB_MARKERS = (
    "name: Build APK (web)",
    "name: Bộ UDP bản web (06/12f)",
    "name: Rotate signing key (old -> new)",
    "name: Copy APK to website",
    "name: Key rotation result",
    "name: blueroblox-cloud-apk",
    "name: Save APK to repo (Vercel publishes it)",
)
web_guarded = []
web_missing = []
for marker in WEB_MARKERS:
    matched = [b for b in steps if marker in b]
    if matched and "env.PLAY_ONLY != '1'" in matched[0]:
        web_guarded.append(marker)
    else:
        web_missing.append(marker)

ck("Đủ 7 bước riêng bản web trong android-app.yml có điều kiện env.PLAY_ONLY != '1'",
   len(web_guarded) == 7 and not web_missing, f"guarded={len(web_guarded)}, missing={web_missing}")

rot_steps = [b for b in steps if "name: Rotate signing key (old -> new)" in b]
ck("Bước Rotate signing key giữ đủ điều kiện env.PLAY_ONLY != '1' && env.OLD_KEYSTORE_FILE != ''",
   len(rot_steps) == 1 and "if: env.PLAY_ONLY != '1' && env.OLD_KEYSTORE_FILE != ''" in rot_steps[0])

aab_steps = [b for b in steps if "name: Build CH Play bundle (.aab)" in b]
ck("Bước Build CH Play bundle (.aab) KHÔNG có điều kiện PLAY_ONLY",
   len(aab_steps) == 1 and "PLAY_ONLY" not in aab_steps[0])

last_step = steps[-1] if steps else ""
ck("Bước cuối android-app.yml báo đỏ khi env.PLAY_ONLY == '1' && steps.play.outcome != 'success'",
   "env.PLAY_ONLY == '1' && steps.play.outcome != 'success'" in last_step and "::error::" in last_step and "exit 1" in last_step,
   last_step[:240])

ck("app-check.yml gọi cả test_play_trial.py và test_play_trial_sql.py",
   re.search(
       r"python \.\.\\\.github\\app-check\\test_play_trial\.py \.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}\s*\n\s*python \.\.\\\.github\\app-check\\test_play_trial_sql\.py \.\.\s*\n\s*if \(\$LASTEXITCODE -ne 0\) \{ exit 1 \}",
       Y_CHK,
   ) is not None)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
leaks = []
for fp in (PLAY_PT, SCOPE_PY, os.path.abspath(__file__)):
    txt = rd(fp)
    em = EMAIL_RE.findall(txt)
    ip = IPV4_RE.findall(txt)
    if em or ip:
        leaks.append((os.path.basename(fp), em, ip))
ck("Không có chuỗi giống email hoặc IPv4 trong các tệp mới", not leaks, leaks)


print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

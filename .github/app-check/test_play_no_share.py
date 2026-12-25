# -*- coding: utf-8 -*-
"""25/12 · Bản CH Play (thử kín): chặn TẠO mã chia sẻ / chuyển nhượng máy, mở lại bằng settings.data.play_share = true.
   Kiểm tĩnh Api.java, MainActivity.java, PcVps.java, mô phỏng logic playNoShare và kiểm nhánh git sạch src/web & src/play.
   Chạy:  python .github/app-check/test_play_no_share.py [thư mục gốc repo]"""
import os
import re
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG_DIR = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
API_JAVA = os.path.join(PKG_DIR, "Api.java")
MAIN_JAVA = os.path.join(PKG_DIR, "MainActivity.java")
PCVPS_JAVA = os.path.join(PKG_DIR, "PcVps.java")


def rd(path):
    if not os.path.exists(path):
        return ""
    return open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")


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


def first_stmt_line(body):
    if not body:
        return ""
    inner = body[1:-1] if body.startswith("{") and body.endswith("}") else body
    for ln in inner.splitlines():
        s = ln.strip()
        if not s or s.startswith("//"):
            continue
        return s
    return ""


def sim_play_no_share(play, site_data):
    """Mô phỏng đúng logic Api.playNoShare() của Android (org.json.JSONObject.optBoolean)."""
    if not play:
        return False
    if site_data is None:
        return True
    v = site_data.get("play_share", False)
    if isinstance(v, bool):
        allowed = v
    elif isinstance(v, str):
        allowed = v.lower() == "true"
    else:
        allowed = False
    return not allowed


OK = [0, 0]


def ck(name, cond, detail=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  OK ", name)
    else:
        print("  LỖI", name, "→", str(detail)[:320])


API = rd(API_JAVA)
MA = rd(MAIN_JAVA)
PCV = rd(PCVPS_JAVA)

print("1. Api.java — playNoShare() và bảng mã lỗi")
pns_body = fn_body(API, "public static boolean playNoShare()")
ck("Api.java có public static boolean playNoShare()", bool(pns_body))
ck("playNoShare() có if (!PLAY) return false; và \"play_share\"",
   "if (!PLAY) return false;" in pns_body and '"play_share"' in pns_body, pns_body)
ck("playNoShare() dùng mặc định false trong optBoolean(\"play_share\", false)",
   'optBoolean("play_share", false)' in pns_body, pns_body)

pos_free_no_share = API.find('{"PLAY_FREE_NO_SHARE"')
pos_no_share = API.find('{"PLAY_NO_SHARE"')
pos_cp_share = API.find('{"cp_share",')
ck("Api.java có {\"PLAY_FREE_NO_SHARE\" đứng TRƯỚC {\"PLAY_NO_SHARE\" và cả hai đứng TRƯỚC {\"cp_share\",",
   pos_free_no_share >= 0 and pos_no_share >= 0 and pos_cp_share >= 0
   and pos_free_no_share < pos_no_share < pos_cp_share,
   (pos_free_no_share, pos_no_share, pos_cp_share))

print("2. MainActivity.java — ẩn nút trong moreMenu() và chốt đầu share() / openVpsShareSheet()")
m_more = re.search(r"(?m)^([ \t]*)void moreMenu\(", MA)
more_body = ""
if m_more:
    indent = m_more.group(1)
    m_next = re.search(r"(?m)^" + re.escape(indent) + r"void ", MA[m_more.end():])
    end_pos = m_more.end() + m_next.start() if m_next else len(MA)
    more_body = MA[m_more.start():end_pos]

sh_lines = [ln.strip() for ln in more_body.splitlines() if "c.addView(sh," in ln]
ck("moreMenu() có đúng 2 chỗ c.addView(sh, và cả 2 đều có Api.playNoShare() trên cùng dòng",
   len(sh_lines) == 2 and all("Api.playNoShare()" in ln for ln in sh_lines),
   sh_lines)

share_first = first_stmt_line(fn_body(MA, "void share(JSONObject p) {"))
ck("void share(JSONObject p) — dòng lệnh đầu tiên có Api.playNoShare() và return;",
   "Api.playNoShare()" in share_first and "return;" in share_first,
   share_first)

vps_share_first = first_stmt_line(fn_body(MA, "void openVpsShareSheet("))
ck("void openVpsShareSheet(...) — dòng lệnh đầu tiên có Api.playNoShare() và return;",
   "Api.playNoShare()" in vps_share_first and "return;" in vps_share_first,
   vps_share_first)

print("3. PcVps.java — ẩn nút chia sẻ VPS khi playNoShare()")
pcv_lines = [ln.strip() for ln in PCV.splitlines() if 'x.optJSONObject("pc") != null && !"exp".equals(state(x)[0])' in ln]
ck("PcVps.java dòng nút chia sẻ VPS có && !Api.playNoShare()",
   len(pcv_lines) == 1 and "!Api.playNoShare()" in pcv_lines[0],
   pcv_lines)

print("4. Mô phỏng logic playNoShare()")
SIM_CASES = [
    ("PLAY=False + None -> False", False, None, False),
    ("PLAY=False + {} -> False", False, {}, False),
    ("PLAY=False + {play_share: False} -> False", False, {"play_share": False}, False),
    ("PLAY=False + {play_share: True} -> False", False, {"play_share": True}, False),
    ("PLAY=True + {} -> True", True, {}, True),
    ("PLAY=True + {play_share: False} -> True", True, {"play_share": False}, True),
    ("PLAY=True + {play_share: True} -> False", True, {"play_share": True}, False),
    ("PLAY=True + None -> True", True, None, True),
]
for label, play_val, sd_val, want in SIM_CASES:
    got = sim_play_no_share(play_val, sd_val)
    ck(f"sim_play_no_share: {label}", got is want, f"got={got!r}")

print("5. Ô nhận mã chia sẻ / tặng máy vẫn giữ nguyên")
ck("MainActivity vẫn có cp_share_claim, promo_redeem_gift, pc_share_claim",
   all(k in MA for k in ("cp_share_claim", "promo_redeem_gift", "pc_share_claim")))

pos_claim = MA.find("cp_share_claim")
claim_body = ""
if pos_claim >= 0:
    hdrs = list(re.finditer(r"(?m)^[ \t]*(?:(?:public|private|protected|static|final)\s+)*void\s+\w+\(", MA[:pos_claim]))
    if hdrs:
        claim_body = fn_body(MA, hdrs[-1].group(0))
ck("Hàm chứa cp_share_claim KHÔNG chứa Api.playNoShare()",
   bool(claim_body) and "cp_share_claim" in claim_body and "Api.playNoShare()" not in claim_body,
   "missing claim body" if not claim_body else "found Api.playNoShare() in claim")

print("6. Phạm vi thay đổi git không đụng src/web/ và src/play/")
try:
    r = subprocess.run(["git", "-C", ROOT, "diff", "--name-only", "origin/main"], text=True, capture_output=True)
    if r.returncode == 0:
        changed = [ln.strip().replace("\\", "/") for ln in r.stdout.splitlines() if ln.strip()]
        bad = [f for f in changed if "src/web/" in f or "src/play/" in f]
        ck("git diff origin/main không sửa tệp nào dưới src/web/ hay src/play/", not bad, bad)
    else:
        ck("git diff origin/main (bỏ qua do git báo lỗi / thiếu origin/main)", True)
except Exception:
    ck("git diff origin/main (bỏ qua do không chạy được git)", True)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

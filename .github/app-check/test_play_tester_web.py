# -*- coding: utf-8 -*-
"""Gói S1 · Kiểm tĩnh khối 📲 Người thử CH Play (CBPT, SQL v114) trong blueroblox-site/index.html.
   Chạy:  python .github/app-check/test_play_tester_web.py [thư mục gốc repo]"""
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


print("1. Tệp index.html và 4 điểm nối admin")
ck("Tồn tại blueroblox-site/index.html", os.path.isfile(IDX_PATH), IDX_PATH)
idx = rd(IDX_PATH)

m_subs = re.search(r"const RL_SUBS = \[([^\]]+)\];", idx)
subs_list = re.findall(r'"([^"]+)"', m_subs.group(1)) if m_subs else []
orig_subs = ["all", "price", "servers", "box", "hosts", "rented", "cfg", "sec", "rom", "history", "finance", "guide"]
ck("RL_SUBS có đủ 12 mục cũ", all(x in subs_list for x in orig_subs), subs_list)
ck('RL_SUBS có "ptest" nằm ngay trước "guide"',
   "ptest" in subs_list and "guide" in subs_list and subs_list.index("ptest") == subs_list.index("guide") - 1,
   subs_list)

pos_fin_btn = idx.find('data-rlsub="finance"')
pos_pt_btn = idx.find('data-rlsub="ptest"')
ck('Có nút tab admin data-rlsub="ptest" đứng sau nút finance',
   0 <= pos_fin_btn < pos_pt_btn and (pos_pt_btn - pos_fin_btn) < 400, (pos_fin_btn, pos_pt_btn))

ck('rlSubApply có showSec("rl-pt-box", RL_SUB === "ptest")',
   'showSec("rl-pt-box", RL_SUB === "ptest");' in idx)
ck('rlSubApply gọi window.CBPT.admShow($i("rl-pt-box")) khi RL_SUB === "ptest"',
   'RL_SUB === "ptest" && window.CBPT' in idx and 'window.CBPT.admShow($i("rl-pt-box"))' in idx)

m_guide_box = re.search(r"\$\{rlGuideHtml\(\)\}\s*\n\s*<div class=\"gpubox\" id=\"rl-pt-box\" hidden></div>`;", idx)
ck('Khung id="rl-pt-box" nằm ngay sau ${rlGuideHtml()} trong admDraw()', m_guide_box is not None)

print("2. Khối CBPT (CSS + JS) cuối trang")
MARKER = "/* ===== 25/12 · 📲 NGƯỜI THỬ CH PLAY (SQL v114) — CBPT ===== */"
ck("Có đúng dòng chú thích mở đầu khối CBPT", MARKER in idx)

m_css = re.search(r'<style id="cbpt-css">(.*?)</style>', idx, re.S)
css_blk = m_css.group(1) if m_css else ""
ck('Có thẻ <style id="cbpt-css"> với #grid > .cbpt-card{grid-column:1/-1}',
   bool(css_blk) and "#grid > .cbpt-card{grid-column:1/-1}" in css_blk)
ck("CSS hỗ trợ màn hẹp 360px (flex-wrap, min-width:0, overflow-wrap:anywhere)",
   "flex-wrap:wrap" in css_blk and "min-width:0" in css_blk and "overflow-wrap:anywhere" in css_blk)

# Sau khối CBPT chỉ được có thêm khối hướng dẫn trình duyệt trong app (cb-iab) trước </body>
m_js = re.search(r"<script>\s*" + re.escape(MARKER) + r"(.*?)</script>\s*(?:<script id=\"cb-iab\">.*?</script>\s*)?</body>", idx, re.S)
js_blk = (MARKER + m_js.group(1)) if m_js else ""
ck("Tách được thẻ <script> khối CBPT nằm cuối trang (trước </body>, chỉ khối cb-iab được đứng sau)", bool(js_blk))

ck('Khối CBPT có "use strict" và khai báo window.CBPT = { v: 114, load, admShow }',
   '"use strict"' in js_blk and re.search(r"window\.CBPT\s*=\s*\{\s*v:\s*114\s*,\s*load\s*,\s*admShow\s*\}", js_blk) is not None)

rpcs = [
    "play_tester_me",
    "play_tester_join",
    "play_tester_joined",
    "play_tester_report",
    "admin_play_tester_list",
    "admin_play_tester_set",
    "admin_play_tester_report_set",
    "admin_play_tester_cfg",
]
for rpc in rpcs:
    ck(f'Gọi RPC "{rpc}" trong khối CBPT', f'"{rpc}"' in js_blk)

ck('Cả trang KHÔNG đọc/ghi thẳng bảng play_testers hay play_tester_reports (.from(...))',
   re.search(r"""\.from\(\s*['"]play_tester(?:s|_reports)['"]""", idx) is None)

print("3. Hành vi khách: renderGrid, cat === real, #thu-chplay, nháp, tự làm mới")
ck("Bọc renderGrid theo mẫu an toàn",
   'typeof renderGrid === "function"' in js_blk and "renderGrid = function" in js_blk and "_rg.apply(this, arguments)" in js_blk)
ck('Kiểm điều kiện cat === "real" (chỉ hiện ở mục máy thật)',
   'cat === "real"' in js_blk and 'cat !== "real"' in js_blk)
ck("Chèn thẻ #cbpt-card vào đầu #grid bằng insertAdjacentHTML afterbegin",
   'id="cbpt-card"' in js_blk and 'insertAdjacentHTML("afterbegin"' in js_blk)
ck("Hỗ trợ link #thu-chplay (tải trang + hashchange + cuộn mượt)",
   "#thu-chplay" in js_blk and "hashchange" in js_blk and "scrollIntoView" in js_blk)
ck("Giữ nháp DRAFT và khôi phục focus/con trỏ khi vẽ lại",
   "DRAFT" in js_blk and "selectionStart" in js_blk and "setSelectionRange" in js_blk)
ck("Có đủ 30s interval + onAuthStateChange + kiểm hàm chưa tồn tại (PGRST202)",
   "setInterval" in js_blk and "30000" in js_blk and "onAuthStateChange" in js_blk
   and "PGRST202" in js_blk and "Could not find the function" in js_blk)

print("4. Đủ 11 mã lỗi, liên kết chuẩn, thoát HTML và an toàn mã")
err_codes = [
    "AUTH", "PT_OFF", "PT_FULL", "PT_BAD_EMAIL", "PT_EMAIL_TAKEN",
    "PT_SLOW", "PT_NONE", "PT_NOT_ADDED", "PT_REMOVED", "PT_BAD", "FORBIDDEN",
]
miss_err = [c for c in err_codes if c not in js_blk]
ck("Đủ 11 mã lỗi (AUTH .. FORBIDDEN) trong khối CBPT", not miss_err, miss_err)

esc_count = js_blk.count("esc(")
ck(f"Khối CBPT gọi esc() ít nhất 25 lần (hiện có {esc_count})", esc_count >= 25, esc_count)
ck("Khối CBPT KHÔNG dùng eval( hay new Function",
   "eval(" not in js_blk and "new Function" not in js_blk)
ck("Đúng link join và store CH Play + kiểm tiền tố URL an toàn",
   "https://play.google.com/apps/testing/vn.cloudblue.app" in js_blk
   and "https://play.google.com/store/apps/details?id=vn.cloudblue.app" in js_blk
   and 'startsWith("https://play.google.com/")' in js_blk
   and 'startsWith("https://cloudblue.vn/")' in js_blk)

print("5. Hành vi admin: RDRAFT, tránh mất chữ đang gõ, báo chưa chạy v113, nút chép")
ck("Admin giữ nháp trả lời RDRAFT và tránh vẽ lại khi document.activeElement trong hộp",
   "RDRAFT" in js_blk and "document.activeElement" in js_blk and "el.contains(document.activeElement)" in js_blk)
ck("Admin báo thiếu SQL v113, dẫn /chplay.html và có chép clipboard + ô dự phòng",
   "cloudblue-v113-nguoi-thu-ch-play.sql" in js_blk
   and "/chplay.html" in js_blk
   and "navigator.clipboard.writeText" in js_blk
   and "cbpt-a-copyta" in js_blk)
ck("Không lọt đường dẫn người dùng Windows (C:\\Users\\) hoặc IP vào khối CBPT",
   re.search(r"[A-Za-z]:\\Users\\", js_blk, re.I) is None
   and re.search(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b", js_blk) is None)

print("6. Tính năng v114 (#48 duyệt + điều kiện nạp & #49 máy tự thêm Gmail)")
ck('Có "CBPT = { v: 114" trong khối CBPT', "CBPT = { v: 114" in js_blk)
ck('Có mã lỗi "PT_LOW_TOPUP"', "PT_LOW_TOPUP" in js_blk)
ck('Có nút nạp tiền id="cbpt-topup" gọi openTopup(',
   "cbpt-topup" in js_blk and "openTopup(" in js_blk)
ck('Gọi RPC "admin_play_tester_approve"', '"admin_play_tester_approve"' in js_blk)
ck('Hỗ trợ trạng thái "review" (Chờ shop duyệt / Chờ duyệt)',
   '"review"' in js_blk and "Chờ shop duyệt" in js_blk and "Chờ duyệt" in js_blk)
ck('Đọc trường min_topup và my_topup',
   "min_topup" in js_blk and "my_topup" in js_blk)
ck('Cấu hình admin có "Bắt buộc shop duyệt Gmail" và "Nạp tối thiểu"',
   "Bắt buộc shop duyệt Gmail" in js_blk and "Nạp tối thiểu" in js_blk)
ck('Có ô "Máy tự thêm Gmail" cùng handover_after và runner',
   "Máy tự thêm Gmail" in js_blk and "handover_after" in js_blk and "runner" in js_blk)
ck('Không chứa tên máy thật "win9" trong khối CBPT',
   "win9" not in js_blk.lower())

raw_idx = open(IDX_PATH, "rb").read() if os.path.isfile(IDX_PATH) else b""
bare_lf = raw_idx.count(b"\n") - raw_idx.count(b"\r\n")
ck(f"blueroblox-site/index.html giữ nguyên CRLF toàn tệp (LF trần = {bare_lf})",
   bool(raw_idx) and bare_lf == 0, bare_lf)

print("7. Kiểm cú pháp JS bằng node --check")
node_bin = shutil.which("node")
if node_bin and js_blk:
    tf = tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False)
    try:
        tf.write(js_blk)
        tf.close()
        proc = subprocess.run([node_bin, "--check", tf.name], capture_output=True, text=True, encoding="utf-8", errors="replace")
        ck("node --check khối CBPT hợp lệ (exit 0)", proc.returncode == 0, proc.stderr or proc.stdout)
    finally:
        try:
            os.unlink(tf.name)
        except Exception:
            pass
else:
    print("  (bỏ qua node --check: không thấy node trong PATH)")

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)

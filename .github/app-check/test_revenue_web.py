# -*- coding: utf-8 -*-
"""Gói S2 · Kiểm tĩnh mục 💰 Tiền (SQL v115 — #50) trong blueroblox-site/index.html.
   Chạy:  python .github/app-check/test_revenue_web.py [thư mục gốc repo]"""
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


print("1. Tệp index.html và khối 💰 Tiền (loadStats · SQL v115)")
ck("Tồn tại blueroblox-site/index.html", os.path.isfile(IDX_PATH), IDX_PATH)
idx = rd(IDX_PATH)

m_rev = re.search(
    r"function revCashSub\b.*?/\* ===== 📊 DOANH THU THEO DỊCH VỤ",
    idx,
    re.S,
)
rev_blk = m_rev.group(0) if m_rev else ""
ck("Tách được khối loadStats / tiền thật theo kênh (SQL v115)", bool(rev_blk))

ck('Kiểm phiên bản rev_v (>= 115)', "rev_v" in rev_blk and "115" in rev_blk)
ck('Đọc cash.month (tiền thật khách nạp theo kênh)', "cash.month" in rev_blk)
ck('Đọc bank_in (tiền vào ngân hàng khớp sao kê)', "bank_in" in rev_blk)
ck('Đọc admin_credit (tiền admin cộng tay)', "admin_credit" in rev_blk)
ck('Có bảng 14 ngày gần nhất id="st-days"', "st-days" in rev_blk)
ck('Có khung tài khoản không tính doanh thu id="st-rx"', "st-rx" in rev_blk)
ck('Gọi RPC "admin_rev_exclude_list"', '"admin_rev_exclude_list"' in rev_blk)
ck('Gọi RPC "admin_rev_exclude_set"', '"admin_rev_exclude_set"' in rev_blk)
ck('Có nhãn "Tiền thật khách nạp"', "Tiền thật khách nạp" in rev_blk)
ck('Có gợi ý dự phòng khi chưa chạy "SQL v115"', "SQL v115" in rev_blk)
ck('Vẫn giữ id="st-revm" và id="st-profm" cho revDraw()',
   'id="st-revm"' in rev_blk and 'id="st-profm"' in rev_blk and '$("st-revm")' in idx and '$("st-profm")' in idx)
ck('Không chứa tên máy thật "win90" trong khối 💰 Tiền',
   "win90" not in rev_blk.lower())

print("2. Kiểm CRLF toàn tệp index.html")
raw_idx = open(IDX_PATH, "rb").read() if os.path.isfile(IDX_PATH) else b""
bare_lf = raw_idx.count(b"\n") - raw_idx.count(b"\r\n")
ck(f"blueroblox-site/index.html toàn CRLF (LF trần = {bare_lf})",
   bool(raw_idx) and bare_lf == 0, bare_lf)

print("3. Kiểm cú pháp tất cả thẻ <script> nội tuyến trong index.html bằng node --check")
node_bin = shutil.which("node")
if node_bin and idx:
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
    ck(f"Tất cả {len(scripts)} thẻ <script> nội tuyến của index.html qua node --check",
       len(scripts) > 0 and not bad_scripts, bad_scripts)
else:
    print("  (bỏ qua node --check: không thấy node trong PATH)")

print(f"\n{PASS} đạt / {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)

# -*- coding: utf-8 -*-
"""08/12g — ĐỔI MÁY CHỦ TRONG PHIÊN (phone.html · pc-app · Android ControlActivity):
  1. blueroblox-site/phone.html: nút data-act="chgsrv", gọi RPC cloudphone_change_server,
     cảnh báo xoá dữ liệu, kiểm chủ máy + máy thật, đọc settings.switch_limit, chặn bấm đúp,
     tương thích iPhone Safari (dán chữ qua ô nhập, CSS fullscreen fallback, wakeLock).
  2. pc-app/src-tauri/index.html: nút "Đổi máy chủ" + gọi RPC cloudphone_change_server + kiểm chủ máy / máy thật.
  3. android-app ControlActivity + SwitchAndroid: mục riêng "Đổi máy chủ" + overload open(..., boolean srvFirst).
Chạy: python3 .github/win-check/test_0812_doisv.py"""
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:400])


def rd(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8-sig") as f:
        return f.read()


print("1. blueroblox-site/phone.html")
phone = rd("blueroblox-site/phone.html")
ck('có nút data-act="chgsrv" cạnh reboot trong #tools',
   bool(re.search(r'<button[^>]+data-act="chgsrv"[^>]*>.*?Đổi máy chủ</button>', phone, re.S)))
ck("gọi RPC cloudphone_change_server",
   bool(re.search(r'sb\.rpc\(\s*["\']cloudphone_change_server["\']\s*,\s*\{\s*p_id\s*:', phone)))
ck("có câu cảnh báo xoá dữ liệu",
   bool(re.search(r"DỮ LIỆU TRONG MÁY SẼ BỊ XOÁ", phone)))
ck("có kiểm máy thật (real_device)",
   bool(re.search(r"p\.real_device", phone)) and bool(re.search(r"Máy thật không đổi máy chủ được", phone)))
ck("có kiểm chủ máy (p.user_id !== uid / shared)",
   bool(re.search(r"p\.user_id\s*!==\s*uid", phone)) and bool(re.search(r"Chỉ chủ máy mới đổi máy chủ được", phone)))
ck("đọc settings.switch_limit theo regex swLimNow()",
   bool(re.search(r'sb\.from\(\s*["\']settings["\']\s*\)', phone))
   and bool(re.search(r"switch_limit", phone))
   and bool(re.search(r"/\^\\s\*\\d\{1,2\}\\s\*\$/", phone)))
ck("chặn bấm hai lần liên tiếp và quay về danh sách khi thành công",
   bool(re.search(r"chgsrvBusy", phone)) and bool(re.search(r"Đang chuyển máy chủ,\s*1–3 phút", phone)))
ck("hỗ trợ iOS Safari (CSS fullscreen, dán chữ qua ô nhập, wakeLock)",
   bool(re.search(r"navigator\.wakeLock", phone)) and bool(re.search(r"data-act=\"wakelock\"", phone)))

print("\n2. pc-app/src-tauri/index.html")
pc = rd("pc-app/src-tauri/index.html")
ck("pc-app có nút 🔀 Đổi máy chủ",
   bool(re.search(r"data-cpchgsrv", pc)) and bool(re.search(r"🔀.*Đổi máy chủ", pc)))
ck("pc-app gọi RPC cloudphone_change_server",
   bool(re.search(r'sb\.rpc\(\s*["\']cloudphone_change_server["\']\s*,\s*\{\s*p_id\s*:', pc)))
ck("pc-app có cảnh báo xoá dữ liệu + kiểm máy thật & chủ máy",
   bool(re.search(r"DỮ LIỆU TRONG MÁY SẼ BỊ XOÁ", pc))
   and bool(re.search(r"p\.real_device", pc))
   and bool(re.search(r"p\.user_id\s*!==\s*uid", pc)))

print("\n3. Android ControlActivity.java & SwitchAndroid.java")
ctrl = rd("android-app/app/src/main/java/shop/blueroblox/app/ControlActivity.java")
sw = rd("android-app/app/src/main/java/shop/blueroblox/app/SwitchAndroid.java")
ck('ControlActivity có mục riêng "Đổi máy chủ" mở chế độ srvFirst',
   bool(re.search(r'"🔀"\s*,\s*Ui\.L\(\s*"Đổi máy chủ"', ctrl))
   and bool(re.search(r"switchAndroid\(\s*true\s*\)", ctrl)))
ck('ControlActivity giữ nguyên mục "Đổi Android / máy chủ" hiện có',
   bool(re.search(r'"🤖"\s*,\s*Ui\.L\(\s*"Đổi Android / máy chủ"', ctrl)))
ck("SwitchAndroid có overload open(..., boolean srvFirst) chọn sẵn SRV",
   bool(re.search(r"static\s+void\s+open\([^)]*boolean\s+srvFirst\s*\)", sw))
   and bool(re.search(r"srvFirst\s*&&\s*canSrv\s*\?\s*SRV\s*:\s*null", sw)))

print("\n4. VPS GPU — đổi / tráo máy (SQL v92 pc_admin_swap)")
idx = rd("blueroblox-site/index.html")
ck("handOpen: khách đang thuê → swapOpen", 'if (r.state === "active" && O(r.pc).id) return swapOpen(r);' in idx)
ck("swapOpen gọi pc_admin_swap + hiện máy trống và máy đang có khách", "function swapOpen(r)" in idx and 'admCall("pc_admin_swap"' in idx and 'data-kind="swap"' in idx and 'data-kind="free"' in idx)
ck("tráo máy có hỏi xác nhận xoá sạch 2 máy", "CẢ 2 MÁY sẽ tự XOÁ SẠCH" in idx)
ck("báo admin chạy SQL v92 khi thiếu hàm", 'pc_admin_swap: ["Admin cần chạy SQL v92' in idx)

total = OK + FAIL
print(f"\n{OK}/{total} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)

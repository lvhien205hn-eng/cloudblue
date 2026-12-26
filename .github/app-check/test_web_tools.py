# -*- coding: utf-8 -*-
"""web-3.40 (10/12d) — ⋯ trang điều khiển web có ĐỦ công cụ như app điện thoại (chủ shop 10/12 10:13, ảnh bảng Công cụ của app Android).
   Kiểm tĩnh blueroblox-site/play.html + index.html: đủ nút, có xử lý, gọi đúng lệnh máy chủ (cpapi), máy PC / máy thật ẩn nút không dùng được.
   Chạy:  python .github/app-check/test_web_tools.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
html = open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read()
idx = open(os.path.join(ROOT, "blueroblox-site", "index.html"), encoding="utf-8").read()
OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name)
    else: print("  ✗", name, "→", str(extra)[:400])

m = re.search(r'<div class="sheet" id="menu" hidden>(.*?)<!-- ⚡ TỰ ĐỘNG CLICK', html, re.S)
menu = m.group(1) if m else ""
btn = set(re.findall(r'data-a="([a-z0-9]+)"', menu))
APP = {  # nút trong bảng Công cụ của app Android → data-a trên web
    "Tự động click": "macro", "Tăng âm": "volup", "Giảm âm": "voldown", "Tắt/mở màn": "power", "Xoay màn": "rotate",
    "Độ rộng nhỏ nhất": "swidth", "Thông báo": "notif", "Chụp màn": "shot", "Bàn phím": "kb", "Dán chữ vào máy": "paste",
    "Copy từ máy": "copyin", "Gõ chữ": "typetx", "Mở web": "web", "Cài APK": "apkfile", "Cài từ link": "apklink", "Kho app": "store",
    "Ứng dụng": "apps", "Clone tab": "clone", "Thu nhỏ tab": "winmini", "Chia đôi màn hình": "winsplit", "Sắp xếp tab": "wintile", "Phóng to tab": "winfull",
    "Vừa khung": "winrefit", "Cửa sổ to": "wingrow", "Cửa sổ nhỏ": "winshrink", "Màn rộng": "winwide", "Vị trí GPS": "gps", "Root": "root",
    "Proxy": "proxy", "Chất lượng": "quality", "Thông số": "stats", "Ẩn thanh": "full", "Đổi máy": "swphone", "Nhiều máy": "multi",
    "Đổi Android / máy chủ": "android", "Tải lại hình": "reload", "Khởi động lại": "reboot"}
miss = [k for k, v in APP.items() if v not in btn]
ck(f"⋯ có đủ {len(APP)} công cụ của app điện thoại", not miss, miss)
sw = re.search(r'document\.addEventListener\("click", e => \{\s*const b = e\.target\.closest\("\[data-a\]"\).*?\n\}\);', html, re.S)
sws = sw.group(0) if sw else ""
nocase = [v for v in APP.values() if f'case "{v}"' not in sws]
ck("mọi nút đều có xử lý khi bấm", sws and not nocase, nocase)
for ep, what in (("/shot?fresh=1", "Chụp màn"), ('"/apps"', "Ứng dụng"), ('"/launch"', "mở app"), ('"/stop"', "dừng app"), ('"/uninstall"', "gỡ app"),
                 ('"/clone"', "Clone tab"), ('"/gps"', "Vị trí GPS"), ('"/density"', "Độ rộng nhỏ nhất"), ('"/url"', "Mở web")):
    ck(f"{what}: gọi cpapi {ep.strip(chr(34))}", ep in html)
ck("Clone tab: tạo theo TỔNG số bản (n) + mở bản i (open) + bỏ (remove) như app", "{ pkg, n: want }" in html and "{ pkg, open: i }" in html and "{ pkg, remove: true }" in html)
ck("Gỡ app / bỏ clone đều hỏi lại trước", html.count("confirm(L(\"Gỡ ") == 1 and html.count("confirm(L(\"Bỏ hết bản clone") == 1)
ck("Mở web: gõ 'google.com' tự thêm https://", 'u = "https://" + u' in html)
ck("GPS: kiểm vĩ độ / kinh độ hợp lệ trước khi gửi", "Math.abs(+m[1]) > 90 || Math.abs(+m[2]) > 180" in html)
ck("Độ rộng nhỏ nhất: chặn ngoài 240–1600 dp như máy chủ", "v >= 240 && v <= 1600" in html)
ck("máy PC (VPS GPU) ẩn công cụ chỉ dành cho Android", "body.pcm #menu .ao{display:none!important}" in html
   and all(re.search(rf'data-a="{a}" class="ao"', menu) for a in ("shot", "web", "apps", "clone", "gps", "android")))
ck("máy thật ẩn Đổi Android (Clone tab mở cho máy thật từ web-3.70)", 'body.realm #menu [data-a="android"]{display:none!important}' in html
   or 'body.realm #menu [data-a="android"], body.realm #menu [data-a="clone"]{display:none!important}' in html)
ck("Đổi Android / máy chủ → /#cpswitch=<máy> · trang chính mở Máy của tôi + hộp đổi (chỉ chủ máy)",
   ('location.href = "/#cpswitch=" + encodeURIComponent(P.id)' in html or 'goOut("/#cpswitch=" + encodeURIComponent(P.id))' in html)   # 26/12 v122: play.html chuyển trang qua goOut()
   and "function cpSwitchFromPlay()" in idx
   and "if (myCloud.some(p => p.id === id)) cpSwitch(id)" in idx and "^#cpswitch=([0-9a-f-]{36})$" in idx)
ck("Tải lại hình = nối lại phiên (retryNow)", 'case "reload":' in sws and "return retryNow();" in sws)
ck("hộp công cụ đóng được khi bấm ra ngoài",
   re.search(r'for \(const id of \["menu", "dlg",(?: "[a-z-]+",)* "rootdlg", "storedlg", "tooldlg"\]\) \$\(id\)\.addEventListener\("click"', html) is not None)
ck("chữ tĩnh mới có bản tiếng Anh", all(f'"{k}":' in html for k in ("Chụp màn", "Gõ chữ", "Tải lại hình", "Độ rộng nhỏ nhất", "Mở web", "Vị trí GPS", "Đổi máy")))
vm = re.search(r'const VER = "web-3\.(\d+)"', html)
ck("VER web-3.40+", vm and int(vm.group(1)) >= 40, vm and vm.group(0))
print(f"\n== {OK[0]} đạt · {OK[1] - OK[0]} hỏng")
sys.exit(0 if OK[0] == OK[1] else 1)

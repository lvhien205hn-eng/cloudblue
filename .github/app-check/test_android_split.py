# -*- coding: utf-8 -*-
"""23/12h (#14) · Kiểm tĩnh ◫ Chia đôi màn hình trong app Android (WinTab.java · ControlActivity.java · Srv.java).
   Chạy:  python .github/app-check/test_android_split.py [thư mục gốc repo]"""
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
JAVA = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
rd = lambda f: open(os.path.join(JAVA, f), encoding="utf-8").read().replace("\r\n", "\n")

WT = rd("WinTab.java")
CA = rd("ControlActivity.java")
SRV = rd("Srv.java")

OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:400])


print("1. WinTab.java")
ck("run() có câu chờ Việt + Anh cho split",
   '"split".equals(what)' in WT and 'Ui.L("Đang chia đôi màn hình…", "Splitting the screen…")' in WT)
ck("run() có câu xong dự phòng cho split", '"Split screen applied to the top 2 apps."' in WT)
_menu = WT[WT.index("static void menu("):]
ck("menu() có mục thứ hai split '◫  Chia đôi màn hình (2 app)'",
   '{"split", "◫  " + Ui.L("Chia đôi màn hình (2 app)", "Split screen (2 apps)")}' in _menu
   and _menu.index('"mini"') < _menu.index('"split"') < _menu.index('"tile"'))
ck("menu() có lời hướng dẫn Chia đôi màn hình đủ Việt + Anh",
   "Chia đôi màn hình: mở 2 app rồi bấm" in WT and "Split screen: open 2 apps, then tap" in WT)
ck("menu() có câu hướng dẫn mới về 2 game ép ngang xếp chồng đủ Việt + Anh",
   "Game ép ngang giữ đúng tỉ lệ hình nên 2 game xếp chồng có thể còn 1 dải trống." in _menu
   and "Landscape-only games keep their picture ratio, so two stacked games may leave an empty band." in _menu)
ck("missing() xử lý 400 máy chủ cũ khi việc là split",
   '"split".equals(what)' in WT and "Thiếu việc cần làm" in WT and "missing(m, what)" in WT)

print("2. ControlActivity.java")
ck("toolItems() có ô winsplit ngay sau winmini và trước wintile",
   '{"winsplit", "◫", Ui.L("Chia đôi màn hình", "Split screen"), WI, (Runnable) () -> winTab("split"), null}' in CA
   and CA.index('"winmini"') < CA.index('"winsplit"') < CA.index('"wintile"'))

print("3. Srv.java")
ck("Srv.java dịch đủ 3 câu máy chủ mới (Đã chia đôi màn hình trên/dưới/trái/phải · Cần mở ít nhất 2 app · Chưa chia đôi được)",
   "Đã chia đôi màn hình: (.+) \\\\(trên\\\\)" in SRV
   and "Đã chia đôi màn hình: (.+) \\\\(trái\\\\)" in SRV
   and "Cần mở ít nhất 2 app rồi mới chia đôi được" in SRV
   and "Chưa chia đôi được — 1 trong 2 app vừa đóng" in SRV)
_srv_lines = [ln.strip() for ln in SRV.splitlines() if ln.strip()]
_i_closed = next((i for i, ln in enumerate(_srv_lines) if "Chưa chia đôi được — 1 trong 2 app vừa đóng" in ln), -1)
_new_rule = '{"Chưa chia đôi được — (.+) không thu nhỏ thành cửa sổ được\\\\. Hãy chia đôi với app khác\\\\.", "Couldn\'t split the screen — {1} can\'t be turned into a window. Try splitting with another app.", ""},'
ck("Srv.java có luật mới (app không thu nhỏ thành cửa sổ được) đứng ngay sau luật 'vừa đóng'",
   _i_closed >= 0 and _i_closed + 1 < len(_srv_lines) and _srv_lines[_i_closed + 1] == _new_rule,
   (_i_closed, _srv_lines[_i_closed:_i_closed + 2] if _i_closed >= 0 else None))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

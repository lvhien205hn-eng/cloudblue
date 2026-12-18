# -*- coding: utf-8 -*-
"""18/12 · #297 · Đèn màu trên chính bo (romtool --led) khi Tự làm hết xong / lỗi + nút 📸 Xem màn hình bo
(adb screencap tự làm mới) — kiểm bằng đọc nguồn (không Tk, không thiết bị)."""
import ast
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("OK " if cond else "XX ") + name)
    if not cond:
        fails += 1


with open(os.path.join(ROOT, "windows", "cai-may-that.pyw"), encoding="utf-8") as f:
    CM = f.read()
TREE = ast.parse(CM)


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


sl = meth("_set_board_led")
ck("_set_board_led gọi romtool --led + LED_VI", '"--led"' in sl and "LED_VI" in sl)
ck("_set_board_led chạy nền (không chặn giao diện)", "threading.Thread" in sl)
st = meth("_auto_stop")
ck("_auto_stop đặt đèn 🟢 xong / 🔴 lỗi", "_set_board_led(" in st and '"done" if ok_done else "error"' in st)
ck("_auto_stop vẫn nháy đèn khe", "_blink_slot(" in st)
sc = meth("act_screen")
ck("act_screen chụp màn qua adb screencap + PhotoImage", "screencap" in sc and "PhotoImage" in sc)
ck("act_screen tự làm mới + đóng được", "time.sleep(2)" in sc and "WM_DELETE_WINDOW" in sc)
ck("act_screen chỉ khi bo đang nối ADB", 'usb_state") != "device"' in sc)
ck("nút 📸 Xem màn hình bo + chú thích đèn 🟢", "📸 Xem màn hình bo" in CM and "🟢 nháy chậm = cài xong" in CM)
ck("LED_VI đủ 4 trạng thái", all(k in CM for k in ('"installing":', '"done":', '"error":', '"off":')))
ck("cb-gen >= 2026121808", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121808)

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)

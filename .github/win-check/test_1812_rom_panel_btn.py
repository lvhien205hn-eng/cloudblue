# -*- coding: utf-8 -*-
"""18/12 · #283/#284 · Nút 💿 Cài ROM gốc + Root trên bảng máy chủ máy thật (real_panel.py)
+ lựa chọn 'ROM gốc + Root Magisk (công khai)' trong cai-may-that.pyw dùng lại luồng act_root.
Kiểm bằng đọc mã nguồn (không cần Windows / thiết bị)."""
import ast
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
fails = 0


def ck(name, cond):
    global fails
    print(("✓ " if cond else "✗ ") + name)
    if not cond:
        fails += 1


def src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def func_src(text, cls_name, fn_name):
    tree = ast.parse(text)
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == cls_name:
            for it in node.body:
                if isinstance(it, ast.FunctionDef) and it.name == fn_name:
                    return ast.get_source_segment(text, it) or ""
    return ""


RP = src("realphone/real_panel.py")
PAN = src("windows/panel.py")
CM = src("windows/cai-may-that.pyw")

ck("real_panel.py có nút 💿 Cài ROM gốc + Root", 'btn("💿 Cài ROM gốc + Root", self.real_rom_tool' in RP)
rt = func_src(RP, "App", "real_rom_tool")
ck("real_panel.py có def real_rom_tool(self) mở cai-may-that.pyw", bool(rt) and "cai-may-that.pyw" in rt and "subprocess.Popen" in rt)
ck("real_rom_tool báo khi thiếu tệp → ① Cài đặt / Cập nhật", "① Cài đặt / Cập nhật" in rt and "showerror" in rt)
ck("real_rom_tool bọc try/except (không sập bảng)", "except Exception" in rt)
ck("windows/panel.py (bảng Cloud Phone) KHÔNG có nút Cài ROM gốc + Root", "Cài ROM gốc + Root" not in PAN and "real_rom_tool" not in PAN)

ar = func_src(CM, "App", "act_root")
sr = func_src(CM, "App", "act_stock_restore")
dl = func_src(CM, "App", "_ask_stock_restore_mode")
ck("cai-may-that có def _run_romtool_autoroot(", "def _run_romtool_autoroot(" in CM)
ck("act_root gọi _run_romtool_autoroot", "self._run_romtool_autoroot(" in ar)
ck("_run_romtool_autoroot chạy romtool --auto-headless", "--auto-headless" in func_src(CM, "App", "_run_romtool_autoroot"))
ck("hộp chọn có 3 chế độ + Huỷ (mặc định Huỷ)",
   all(s in dl for s in ("online_only", "game_relock", "root_magisk", "ROM gốc + Root Magisk", "wait_window", '"cancel"')))
ck("act_stock_restore: lựa chọn root_magisk → _run_romtool_autoroot", 'mode == "root_magisk"' in sr and "self._run_romtool_autoroot(" in sr)
ck("act_stock_restore vẫn chặn bo đang thuê + bo nối LAN", "đang có khách thuê" in sr and '== "lan"' in sr)
ck("act_stock_restore: chọn chế độ TRƯỚC khi hỏi PRODUCT NAME (#333: hỏi trong _ask_stock_source)",
   0 <= sr.find("_ask_stock_restore_mode") < sr.find("_ask_stock_source(") and "PRODUCT NAME" in func_src(CM, "App", "_ask_stock_source"))
bad = [w for w in ("Shamiko", "TrickyStore", "keybox", "PlayIntegrityFix", "PlayIntegrityFork") if w in sr or w in dl]
ck("lựa chọn root KHÔNG thêm ẩn root / giả Play Integrity", not bad)

print(f"\n{'OK' if not fails else 'LỖI'} — {fails} lỗi")
sys.exit(1 if fails else 0)

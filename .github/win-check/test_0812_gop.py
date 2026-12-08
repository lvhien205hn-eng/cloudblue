# -*- coding: utf-8 -*-
"""08/12h — GỘP BẢNG MÁY THẬT + NHẬN DIỆN & CÀI MÁY + ROM TOOL VÀO 1 CỬA SỔ:
  1. windows/bang-may-that.pyw (VER 08/12a):
     - dùng ttk.Notebook có đủ 3 tab: "🖥 Máy chủ & dịch vụ", "📱 Nhận diện & Cài máy", "💿 ROM & Root";
     - import windows/cai-may-that.pyw bằng importlib;
     - giữ nguyên logic giám sát dịch vụ (SVCS / svc_procs / start_all / dead_since);
     - nút 🧰 Nhận diện & Cài máy chuyển sang tab 2, KHÔNG còn gọi subprocess.Popen cai-may-that;
     - tab ROM & Root dùng lại hàm trong cai-may-that + nút Mở ROM Tool đọc ROMTOOL_DIR, không hiện console (NOWIN),
       không có ROMTOOL_DIR thì nút disabled kèm hướng dẫn.
  2. windows/cai-may-that.pyw (VER 08/12e):
     - class App nhận parent trong __init__(self, parent, ...);
     - giữ chạy riêng được qua if __name__ == "__main__": tạo Tk và gắn App vào;
     - dùng parent.after, không gọi title/geometry/protocol khi nhúng.
  3. windows/setup.ps1: vẫn tải cai-may-that.pyw nhưng không tạo lối tắt Desktop riêng cho cai-may-that.
Chạy: python3 .github/win-check/test_0812_gop.py"""
import ast
import os
import re
import sys
import tempfile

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


print("1. windows/bang-may-that.pyw")
bm = rd("windows/bang-may-that.pyw")
bm_ast = ast.parse(bm)
ck('VER = "08/12a"', 'VER = "08/12a"' in bm)
ck("có ttk.Notebook với đủ 3 tab",
   "ttk.Notebook" in bm
   and "🖥 Máy chủ & dịch vụ" in bm
   and "📱 Nhận diện & Cài máy" in bm
   and "💿 ROM & Root" in bm)
ck("import cai-may-that.pyw bằng importlib",
   "importlib" in bm
   and "spec_from_file_location" in bm
   and "cai-may-that.pyw" in bm)
ck("nút 🧰 Nhận diện & Cài máy chuyển sang tab 2, không còn gọi subprocess.Popen cai-may-that",
   "🧰 Nhận diện & Cài máy" in bm
   and "self.nb.select(self.tab_cai)" in bm
   and not re.search(r"subprocess\.Popen[^\n]*cai-may-that", bm))
ck("xử lý lỗi import cai-may-that để bảng vẫn chạy bình thường",
   bool(re.search(r"load_caimay_module\(\)", bm))
   and "except Exception as e:" in bm
   and "Không tải được công cụ Nhận diện & Cài máy" in bm)
ck("tab ROM & Root dùng lại act_rom_page / act_rom_import / act_rom_dir + nút Mở ROM Tool theo ROMTOOL_DIR",
   all(x in bm for x in ("act_rom_page", "act_rom_import", "act_rom_dir", "Mở ROM Tool", "ROMTOOL_DIR", "creationflags=NOWIN")))

# Kiểm tra hàm romtool_entry trực tiếp
ns = {"os": os}
for node in bm_ast.body:
    if isinstance(node, ast.FunctionDef) and node.name == "romtool_entry":
        exec(compile(ast.Module(body=[node], type_ignores=[]), "bm", "exec"), ns)
fn_rt = ns["romtool_entry"]
tmp = tempfile.mkdtemp(prefix="cbgop_")
open(os.path.join(tmp, "romtool.py"), "w", encoding="utf-8").close()
ck("romtool_entry: không có ROMTOOL_DIR → ('', '') · có romtool.py → trả đường dẫn hợp lệ",
   fn_rt({}) == ("", "") and fn_rt({"ROMTOOL_DIR": os.path.join(tmp, "nope")}) == ("", "")
   and fn_rt({"ROMTOOL_DIR": tmp}) == (tmp, os.path.join(tmp, "romtool.py")))

print("\n2. windows/cai-may-that.pyw")
cm = rd("windows/cai-may-that.pyw")
cm_ast = ast.parse(cm)
ck('VER = "09/12a"', 'VER = "09/12a"' in cm)
app_cls = next((n for n in cm_ast.body if isinstance(n, ast.ClassDef) and n.name == "App"), None)
init_fn = next((n for n in (app_cls.body if app_cls else []) if isinstance(n, ast.FunctionDef) and n.name == "__init__"), None)
init_args = [a.arg for a in init_fn.args.args] if init_fn else []
ck("class App có __init__(self, parent, ...)",
   len(init_args) >= 2 and init_args[0] == "self" and init_args[1] == "parent", init_args)
ck("vẫn giữ khối if __name__ == '__main__': tạo Tk và gắn App vào",
   bool(re.search(r'if\s+__name__\s*==\s*["\']__main__["\']\s*:', cm))
   and "tk.Tk()" in cm)
ck("chỉ đặt title / geometry / protocol khi chạy riêng (không nhúng)",
   "if is_root and not self.embedded:" in cm
   and "if not self.embedded and hasattr(r, \"protocol\"):" in cm
   and "self.parent.after(" in cm)

print("\n3. windows/setup.ps1")
sp = rd("windows/setup.ps1")
ck("setup.ps1 vẫn tải cai-may-that.pyw và không tạo lối tắt Desktop riêng cho cai-may-that",
   '"cai-may-that.pyw"' in sp
   and "bang-may-that.pyw" in sp
   and not re.search(r"CreateShortcut[^\n]*cai-may-that", sp, re.I))

total = OK + FAIL
print(f"\n{OK}/{total} pass ({FAIL} lỗi)")
sys.exit(1 if FAIL else 0)

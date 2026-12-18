# -*- coding: utf-8 -*-
"""18/12 · #304 · Hộp chọn bo cho « Làm nhiều bo »: tick từng bo / lấy N bo đầu / chọn tất cả / số bo chạy cùng lúc;
dừng mở bo mới khi có bo nạp xong mà không lên lại; 📸 Xem màn hình bo hết lỗi NameError tk.
Chạy THẬT hộp thoại Tk (ẩn) với bấm nút tự động."""
import ast
import os
import re
import sys
import textwrap
import time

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


def top(fn):
    for n in TREE.body:
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


def meth(fn):
    for n in ast.walk(TREE):
        if isinstance(n, ast.FunctionDef) and n.name == fn:
            return ast.get_source_segment(CM, n) or ""
    return ""


ck("act_screen dùng self.tk (hết NameError)", "tk = self.tk" in meth("act_screen"))
ck("act_multi mở hộp chọn bo", "self._multi_pick(cands)" in meth("act_multi"))
ck("#306: bo lỗi bỏ qua, thử lại 1 lần ở cuối hàng (không dừng cả hàng)", 'm["pending"].append(sr)' in meth("_multi_finish_one")
   and "retried" in meth("_multi_finish_one") and 'm["pending"] = []' not in meth("_multi_finish_one"))
ck("cb-gen >= 2026121811", int(re.search(r"# cb-gen: (\d+)", CM).group(1)) >= 2026121811)

try:
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
except Exception as e:  # máy kiểm không có màn hình
    print(f"-- bỏ qua phần Tk: {e}")
    root = None

if root is not None:
    env = {"root_parallel": lambda c: 4}
    exec(top("root_parallel"), env)
    src = "class FakeApp:\n" + textwrap.indent(textwrap.dedent(meth("_multi_pick")), "    ") + "\n"
    exec(src, env)

    class MB:
        @staticmethod
        def askyesno(*a, **k):
            return True

        @staticmethod
        def showinfo(*a, **k):
            return None

    def run_pick(script):
        app = env["FakeApp"]()
        app.tk = tk
        app.r = root
        app.c = {}
        app.mb = MB
        app.devices = {s: {"db": {"label": f"Galaxy S10 #{i:02d}"}} for i, s in enumerate(CANDS)}

        def drive():
            dlgs = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
            if not dlgs:
                root.after(50, drive)
                return
            script(dlgs[-1])

        root.after(100, drive)
        return app._multi_pick(list(CANDS))

    CANDS = [f"S{i:02d}" for i in range(14)]

    def walk(w):
        for c in w.winfo_children():
            yield c
            yield from walk(c)

    def btn(dlg, text):
        for c in walk(dlg):
            if isinstance(c, tk.Button) and text in c.cget("text"):
                return c
        raise KeyError(text)

    def spins(dlg):
        return [c for c in walk(dlg) if isinstance(c, tk.Spinbox)]

    # 1) mặc định: tick hết, chạy cùng lúc min(14, 8)
    r1 = run_pick(lambda d: btn(d, "Bắt đầu").invoke())
    ck(f"mặc định chọn tất cả 14 bo, song song 8 → {r1 and (len(r1[0]), r1[1])}", r1 and len(r1[0]) == 14 and r1[1] == 8)

    # 2) nhập số lượng: lấy 5 bo đầu, chạy cùng lúc 3
    def s2(d):
        sp = spins(d)
        sp[0].delete(0, "end"); sp[0].insert(0, "5")
        btn(d, "bo đầu").invoke()
        sp[1].delete(0, "end"); sp[1].insert(0, "3")
        btn(d, "Bắt đầu").invoke()
    r2 = run_pick(s2)
    ck(f"lấy 5 bo đầu, chạy cùng lúc 3 → {r2 and (r2[0], r2[1])}", r2 and r2[0] == CANDS[:5] and r2[1] == 3)

    # 3) bỏ chọn rồi tick tay 2 bo
    def s3(d):
        btn(d, "Bỏ chọn").invoke()
        cbs = [c for c in walk(d) if isinstance(c, tk.Checkbutton)]
        cbs[3].invoke(); cbs[9].invoke()
        btn(d, "Bắt đầu").invoke()
    r3 = run_pick(s3)
    ck(f"tick tay 2 bo → {r3 and r3[0]}, song song tối đa = số bo", r3 and r3[0] == ["S03", "S09"] and r3[1] == 2)

    # 4) huỷ
    r4 = run_pick(lambda d: btn(d, "Huỷ").invoke())
    ck("bấm Huỷ → không chạy", r4 is None)
    root.destroy()

print("\nOK - 0 loi" if not fails else f"\nXX - {fails} loi")
raise SystemExit(1 if fails else 0)

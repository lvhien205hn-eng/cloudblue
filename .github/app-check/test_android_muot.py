# -*- coding: utf-8 -*-
"""28/12 · #116 — app Android "siêu mượt": đo trên S10 thật (4G) trang chủ vẽ lại 60 khung/giây cả lúc đứng yên (dải chữ MARQUEE lặp
vô hạn) và mỗi khung ~27 ms (nền Trời xanh dựng lại 6 Path lớn mỗi khung trên RenderThread) → cuộn 82 % khung trễ.
Kiểm tĩnh: dải ưu đãi chạy theo lượt (không MARQUEE vô hạn, nghỉ khi bị che / rời cửa sổ) · nền vẽ sẵn 1 lần vào ảnh."""
import os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
SRC = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
OK = [0, 0]


def rd(n):
    with open(os.path.join(SRC, n), encoding="utf-8") as f: return f.read()


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1
    print(("  ✓ " if cond else "  ✗ ") + name + ("" if cond or not extra else f"  → {str(extra)[:300]}"))


def block(s, head):
    i = s.find(head)
    if i < 0: return ""
    j = s.find("{", i); d = 0
    for k in range(j, len(s)):
        d += {"{": 1, "}": -1}.get(s[k], 0)
        if d == 0: return s[i:k + 1]
    return s[i:]


def balanced(s):
    s = re.sub(r'"(?:\\.|[^"\\])*"', '""', s); s = re.sub(r"'(?:\\.|[^'\\])'", "''", s)
    s = re.sub(r"//[^\n]*", "", s); s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return s.count("{") == s.count("}") and s.count("(") == s.count(")")


OF, UI, MA = rd("Offers.java"), rd("Ui.java"), rd("MainActivity.java")
print("1. Dải chữ ưu đãi chạy theo lượt (Offers)")
tk = block(OF, "static TextView ticker(MainActivity a)")
fl = block(OF, "static void fillTicker(TextView t)")
tc = block(OF, "static final class Tick implements Runnable")
ck("không còn MARQUEE lặp vô hạn (setEllipsize MARQUEE / setMarqueeRepeatLimit(-1) / setSelected(true))",
   "TruncateAt.MARQUEE" not in OF and "setMarqueeRepeatLimit" not in OF and "t.setSelected(true)" not in OF)
ck("ticker() gắn Tick vào view · dừng khi rời cửa sổ · chạy lại khi cửa sổ có lại tiêu điểm",
   "new Tick(t)" in tk and "t.setTag(tk)" in tk and "onViewDetachedFromWindow(View v) { tk.stop(); }" in tk
   and "addOnWindowFocusChangeListener" in tk and "tk.idle()" in tk)
ck("ticker() giữ bấm mở danh sách ưu đãi + mô tả cho trình đọc màn hình", "setOnClickListener(v -> sheet(a))" in tk and "setContentDescription" in tk)
ck("Tick: bị che / view ẩn / cửa sổ mất tiêu điểm → nghỉ (không vẽ) · có kiểm bật/tắt hoạt ảnh của máy",
   "hasWindowFocus()" in tc and "isShown()" in tc and "areAnimatorsEnabled()" in tc and "kick(1500)" in tc)
ck("Tick: dòng ngắn đứng ~4,2 giây rồi mờ sang dòng sau · 1 dòng ngắn thì đứng yên luôn",
   "kick(4200)" in tc and "alpha(0f).setDuration(160)" in tc and "items.size() == 1 && t.getScrollX() == 0" in tc)
ck("Tick: dòng dài trượt 1 lượt (chờ 1,2 giây · ~42 dp/giây · dừng cuối 1,8 giây) · trượt giữa chừng mà bị che → huỷ",
   "setStartDelay(1200)" in tc and "42f" in tc and "kick(1800)" in tc and "if (away()) { va = null; an.cancel();" in tc)
ck("Tick.stop() gỡ mọi việc chờ + huỷ hoạt ảnh (không rò khi đổi nội dung / rời màn)",
   "t.removeCallbacks(this); t.removeCallbacks(holdR)" in tc and "v.cancel()" in tc and "t.animate().cancel()" in tc)
ck("fillTicker: nội dung không đổi → không chạy lại từ đầu · đổi → dòng đầu hiện ngay · rỗng → ẩn",
   "if (k.items.equals(its)) return;" in fl and "t.setText(its.get(0));" in fl and "t.setVisibility(View.GONE)" in fl)
ck("MainActivity vẫn dùng Offers.ticker / fillTicker như cũ", "Offers.ticker(this)" in MA and MA.count("Offers.fillTicker(tickerV)") >= 2)

print("2. Nền vẽ sẵn 1 lần (Ui.CachedBg)")
cb = block(UI, "abstract static class CachedBg extends Drawable")
ck("Sky + Night dùng CachedBg · nền chỉ drawBitmap mỗi khung", "static final class Sky extends CachedBg" in UI
   and "static final class Night extends CachedBg" in UI and "cv.drawBitmap(m, b.left, b.top, null)" in cb)
ck("ảnh dùng chung theo cỡ + kiểu (Sáng/Tối) · thiếu bộ nhớ → vẽ thẳng · không recycle ảnh đang dùng",
   "bw == w && bh == h && bk == d.getClass()" in cb and "OutOfMemoryError" in cb and "else paint(cv, b)" in cb and "recycle()" not in cb)
ck("Sky / Night không còn draw() riêng (vẽ qua paint vào ảnh)",
   "public void draw(Canvas cv)" not in block(UI, "static final class Sky extends CachedBg")
   and "public void draw(Canvas cv)" not in block(UI, "static final class Night extends CachedBg"))

print("3. Cú pháp")
ck("Offers.java cân ngoặc {} ()", balanced(OF))
ck("Ui.java cân ngoặc {} ()", balanced(UI))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

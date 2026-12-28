# -*- coding: utf-8 -*-
"""28/12 · #116 · App PC mượt: dòng chữ chạy ưu đãi (Ticker) đi theo thời gian thật ~60 khung, không khựng khi đồng hồ Windows lỡ nhịp,
   không vẽ khi cửa sổ thu nhỏ; main() xin đồng hồ 1 ms (timeBeginPeriod).
   Chạy:  python test_pc_muot.py <thư mục pc-client>"""
import inspect, json, os, sys, tempfile, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

_tmp = tempfile.mkdtemp(prefix="cb_muot_")
os.environ["APPDATA"] = _tmp
os.environ["HOME"] = _tmp
os.makedirs(os.path.join(_tmp, "BlueRobloxPC"), exist_ok=True)
with open(os.path.join(_tmp, "BlueRobloxPC", "settings.json"), "w", encoding="utf-8") as _f:
    json.dump({"lang": "vi"}, _f)

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import bluepc as B

OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name)
    else:
        print("  ✗", name, "→", str(extra)[:500])


print("28/12 · #116 · App PC mượt")
src_main = inspect.getsource(B.main)
ck("1. main(): xin đồng hồ Windows 1 ms (timeBeginPeriod(1)) trong try, sau DPI", "timeBeginPeriod(1)" in src_main
   and src_main.index("SetProcessDpiAwareness") < src_main.index("timeBeginPeriod(1)"))
src_t = inspect.getsource(B.Ticker)
ck("2. Ticker: hẹn 16 ms · không còn bước cố định 1,2 px / 30 ms", "after(16, self._step)" in src_t and "self.x -= 1.2" not in src_t
   and "after(30, self._step)" not in src_t)


class FakeCv:
    def __init__(self):
        self.view = True; self.exists = True; self.pos = []; self.jobs = []
    def winfo_exists(self): return self.exists
    def winfo_viewable(self): return self.view
    def coords(self, tag, x, y): self.pos.append(x)
    def after(self, ms, fn): self.jobs.append(ms); return len(self.jobs)
    def after_cancel(self, j): pass


clock = [100.0]
B.time.perf_counter = lambda: clock[0]          # đồng hồ giả (Ticker chỉ đọc perf_counter)
t = B.Ticker.__new__(B.Ticker)
t.text = "Nạp 300.000đ → mã 15%"; t.x = 0.0; t.w = 500; t.job = None; t.t = None; t.h = 26; t.cv = FakeCv()
t._step()
ck("3. bước đầu: chưa có mốc → đứng yên ở 0, hẹn 16 ms", t.cv.pos == [0] and t.cv.jobs == [16], (t.cv.pos, t.cv.jobs))
for dt in (0.016, 0.031, 0.016, 0.047, 0.016):         # đồng hồ Windows lỡ nhịp: 16 · 31 · 47 ms
    clock[0] += dt; t._step()
ck("4. vị trí theo thời gian thật: sau 0,126 s đi đúng 40 px/s × 0,126 ≈ 5 px (không phụ thuộc số lần hẹn)",
   abs(t.x + 40.0 * 0.126) < 1e-6 and t.cv.pos[-1] == round(-40.0 * 0.126), (t.x, t.cv.pos))
ck("5. toạ độ đưa Tk là số nguyên (chữ không nhoè do lệch nửa điểm ảnh)", all(isinstance(p, int) for p in t.cv.pos), t.cv.pos)
x0 = t.x; clock[0] += 3.0; t._step()
ck("6. máy khựng 3 s → chỉ đi tối đa 0,1 s (4 px), không nhảy cóc", abs((x0 - t.x) - 4.0) < 1e-6, x0 - t.x)
t.cv.view = False; n = len(t.cv.pos); clock[0] += 0.016; t._step()
ck("7. cửa sổ thu nhỏ / che khuất → không vẽ, hỏi lại sau 500 ms", len(t.cv.pos) == n and t.cv.jobs[-1] == 500 and t.t is None, (t.cv.jobs[-3:], t.t))
x1 = t.x; clock[0] += 10.0; t._step(); t.cv.view = True; clock[0] += 0.016; t._step()
ck("8. hiện lại → đi tiếp từ chỗ cũ (không nhảy theo thời gian đã ẩn)", t.x == x1 and t.cv.jobs[-1] == 16, (x1, t.x))
clock[0] += 0.016; t._step()
ck("9. rồi chạy tiếp bình thường", abs((x1 - t.x) - 40.0 * 0.016) < 1e-6, x1 - t.x)
t.x = -499.5; clock[0] += 0.05; t._step()
ck("10. hết 1 vòng chữ → nối vòng (x trong [-w, 0])", -t.w < t.x <= 0, t.x)
t.cv.exists = False; nj = len(t.cv.jobs); t._step()
ck("11. canvas đã huỷ (đổi trang) → dừng hẳn, không hẹn nữa", len(t.cv.jobs) == nj and t.job is None)
t.cv.exists = True; t.text = ""; t._step()
ck("12. hết chữ → dừng", len(t.cv.jobs) == nj)

src_set = inspect.getsource(B.Ticker.set)
ck("13. set(): chữ mới → về đầu + xoá mốc thời gian", "self.x = 0.0; self.t = None" in src_set)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

# -*- coding: utf-8 -*-
"""03/12n · NHẮC ĐỔI ĐƯỜNG cho máy PC cho thuê (VPS ảo hoá / VPS GPU) — windows/pcrelay.py.
   Số đo của bản 03/12m: ngay sau 1 lượt cập nhật máy chủ, 20/20 máy PC vào trạm bằng đường vòng Cloudflare (cả loạt cùng nối lại lúc trạm vừa bật,
   đường mạng nhà chỉ chờ 1,5 giây không kịp) rồi ở luôn đường đó → hình của máy đi 2 chặng xa, để 1920×1080 là giật.
   Bản này: máy đang RẢNH mà đi đường xa → trạm đóng kết nối TỪNG máy một cho nó tự nối lại bằng đường mạng nhà; vẫn đường xa → giãn 1 · 5 · 15 · 60 phút.
   python3 .github/win-check/test_0312n.py"""
import asyncio, importlib.util, io, os, re, sys, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()

spec = importlib.util.spec_from_file_location("pcrelay_n", os.path.join(ROOT, "windows", "pcrelay.py")); R = importlib.util.module_from_spec(spec); spec.loader.exec_module(R)
PCR, SUA = rd("windows/pcrelay.py"), rd("windows/sua-tat-ca.py")


class Link:
    def __init__(self): self.closed = False; self.n_close = 0
    def dead(self): return self.closed
    async def close(self): self.closed = True; self.n_close += 1


def src(pid, route, age, viewers=0, peeks=0, pv=False, closed=False, dead=False, now=10_000.0):
    s = types.SimpleNamespace(pid=pid, route=route, t0=now - age, viewers=set(range(viewers)), peeks=set(range(peeks)), pv_on=pv, closed=closed, link=Link(), why="",
                              tag="VPS-" + pid, name="VPS-" + pid)
    s.link.closed = dead
    return s


logs = []
H = types.SimpleNamespace(log=lambda *a: logs.append(" ".join(str(x) for x in a)), C={}, SELFTEST=True, NODE_ID="wintest")
NOW = 10_000.0
def fill(*ss):
    R.SOURCES.clear(); R._nudged.clear()
    for s in ss: R.SOURCES[s.pid] = s
run = lambda coro: asyncio.new_event_loop().run_until_complete(coro)

print("1. chọn máy để nhắc")
a, b, c, d, e, f, g, h = (src("a", "cf", 70), src("b", "lan", 9000), src("c", "vps", 500, viewers=1), src("d", "cf", 30), src("e", "", 9000), src("f", "pub", 500, peeks=1),
                          src("g", "cf", 500, closed=True), src("h", "vps", 500, dead=True))
fill(a, b, c, d, e, f, g, h)
ck("máy rảnh đi vòng Cloudflare đã nối ≥ 1 phút → được chọn", R._nudge_pick(NOW) is a, R._nudge_pick(NOW))
ck("KHÔNG đụng: máy đã đi mạng nhà · máy đang có người xem · máy có ô xem trước đang mở · máy vừa nối chưa đủ 1 phút · trạm chưa rõ đường · máy đang rời / kết nối đã đóng",
   all(R._nudge_pick(NOW) is not x for x in (b, c, d, e, f, g, h)))
i, j = src("i", "pub", 400), src("j", "vps", 900)
fill(a, i, j)
ck("nhiều máy cùng đủ điều kiện → máy nối LÂU NHẤT trước (IP công khai · qua VPS cũng tính là đường xa)", R._nudge_pick(NOW) is j, R._nudge_pick(NOW))
k = src("k", "cf", 200, pv=True)
fill(k)
ck("máy đang phát luồng nhỏ cho ô xem trước → chưa nhắc", R._nudge_pick(NOW) is None)
fill(b)
ck("mọi máy đã đi mạng nhà → không nhắc ai", R._nudge_pick(NOW) is None)

print("2. nhắc: đóng kết nối từng máy một")
fill(a, i, j); logs.clear()
got = run(R._nudge_one(H, NOW))
ck("1 nhịp chỉ nhắc 1 máy: đóng kết nối máy đó (máy tự nối lại sau ~2 giây), ghi lý do + nhật ký nêu đường đang đi",
   got is j and j.link.n_close == 1 and j.closed and "nối lại bằng đường gần hơn" in j.why and "qua VPS trung chuyển" in j.why and len(logs) == 1 and "🧭 máy PC VPS-j" in logs[0]
   and a.link.n_close == 0 and i.link.n_close == 0 and R._nudged == {"j": 1}, (got, logs, R._nudged))
got2 = run(R._nudge_one(H, NOW))
ck("nhịp kế → máy kế tiếp (không dồn cả loạt nối lại cùng lúc)", got2 is i and i.link.n_close == 1 and a.link.n_close == 0 and R._nudged == {"j": 1, "i": 1}, R._nudged)
got3, got4 = run(R._nudge_one(H, NOW)), run(R._nudge_one(H, NOW))
ck("hết máy cần nhắc → nhịp sau không làm gì", got3 is a and got4 is None and a.link.n_close == 1)

class Bad(Link):
    async def close(self): raise OSError("đã đóng")
z = src("z", "cf", 500); z.link = Bad(); fill(z)
ck("đóng kết nối bị lỗi → không ném lỗi ra vòng lặp", run(R._nudge_one(H, NOW)) is None)

print("3. vẫn đường xa → giãn dần; về mạng nhà → tính lại từ đầu")
def due(n_prev, age):
    s = src("m", "cf", age); fill(s); R._nudged["m"] = n_prev
    return R._nudge_pick(NOW) is s
ck("lần 1 sau 1 phút · lần 2 sau 5 phút · lần 3 sau 15 phút · từ lần 4: 60 phút / lần",
   [due(0, 59), due(0, 61), due(1, 299), due(1, 301), due(2, 899), due(2, 901), due(3, 3599), due(3, 3601), due(9, 3599), due(9, 3601)]
   == [False, True, False, True, False, True, False, True, False, True] and R.NUDGE_S == (60, 300, 900, 3600))
ck("máy nối lại mà vào được đường mạng nhà → xoá số lần nhắc (mã nguồn chỗ máy nối vào)", 'if src.route == "lan": _nudged.pop(pid, None)' in PCR)
ck("tắt được bằng PC_ROUTE_NUDGE=0 trong cloudphone.conf; mặc định BẬT",
   R._nudge_on(H) is True and R._nudge_on(types.SimpleNamespace(C={"PC_ROUTE_NUDGE": "0"})) is False and R._nudge_on(types.SimpleNamespace(C={"PC_ROUTE_NUDGE": "off"})) is False
   and R._nudge_on(types.SimpleNamespace()) is True)
ck("vòng nhắc bật cùng nhịp báo web khi có máy PC nối vào; mỗi nhịp 12 giây",
   'if _nudge_on(H) and (t is None or t.done()): _state["nudge"] = asyncio.ensure_future(_nudge_loop(H))' in PCR and R.NUDGE_TICK_S == 12 and "await _nudge_one(H)" in PCR)

async def loop_once():
    s1, s2 = src("p", "cf", 500, now=__import__("time").time()), src("q", "lan", 500, now=__import__("time").time())
    fill(s1, s2); R.NUDGE_TICK_S = 0.02
    t = asyncio.ensure_future(R._nudge_loop(H)); await asyncio.sleep(0.15); t.cancel()
    return s1, s2
s1, s2 = run(loop_once())
ck("chạy thật vòng nhắc: máy đi vòng Cloudflare bị đóng kết nối đúng 1 lần, máy mạng nhà không bị đụng", s1.link.n_close == 1 and s2.link.n_close == 0, (s1.link.n_close, s2.link.n_close))

print("4. bản + cập nhật")
spec = importlib.util.spec_from_file_location("sua_n", os.path.join(ROOT, "windows", "sua-tat-ca.py")); sua = importlib.util.module_from_spec(spec)
_o = sys.stdout; sys.stdout = io.StringIO()
try: spec.loader.exec_module(sua)
finally: sys.stdout = _o
ck("pcrelay bản 03/12n · sua-tat-ca 03/12n tải pcrelay mới và bật lại phát hình (dấu bản có thật trong file) · số đời 2026120314",
   R.PCRELAY_VER == "03/12n" and sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and ("windows/pcrelay.py", "pcrelay.py", 'PCRELAY_VER = "03/12n"', "bluestream") in sua.FILES
   and sua.gen_of(PCR.encode("utf-8")) == 2026120314 and sua.gen_of(SUA.encode("utf-8")) >= 2026120314)
ck("các lớp bảo vệ của pcrelay còn đủ (guard MUST)", all(m in PCR for m in (sua.MUST.get("windows/pcrelay.py") or sua.MUST.get("pcrelay.py") or ("self.adm_told", "def _recheck("))))
print(f"\n{OK} đạt · {FAIL} hỏng")
sys.exit(1 if FAIL else 0)

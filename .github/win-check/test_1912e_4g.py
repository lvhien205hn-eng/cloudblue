# -*- coding: utf-8 -*-
"""19/12e — khách 4G/5G không bị cắt phiên mỗi 15 giây.
Web/app dùng 4G/5G gửi ping + chạm qua kênh điều khiển phụ (mode="ctl"), kênh chính im lặng. 19/12c làm mất #205 → máy chủ tưởng khách
đã đi, cắt phiên sau 15 giây rồi khách nối lại, lặp mãi (chỉ 4G/5G bị, Wi-Fi không). Chạy THẬT serve_ctl_link + Session._receiver với đồng hồ
nhanh gấp 40 lần. CB_BS=<file> để thử 1 bản bluestream khác.
Chạy: python .github/win-check/test_1912e_4g.py"""
import ast, asyncio, json, os, re, ssl, struct, sys, time, types
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:400])
def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

K = 40.0                                                       # 40 giây giả = 1 giây thật
T0 = time.time()
class Clock:
    time = staticmethod(lambda: T0 + (time.time() - T0) * K)
    monotonic = staticmethod(lambda: time.monotonic() * K)
    def __getattr__(self, k): return getattr(time, k)
class Aio:
    @staticmethod
    async def wait_for(c, t): return await asyncio.wait_for(c, t / K)
    @staticmethod
    async def sleep(t): return await asyncio.sleep(t / K)
    def __getattr__(self, k): return getattr(asyncio, k)

def load(src):
    tree = ast.parse(src); ns = {"asyncio": Aio(), "time": Clock(), "json": json, "ssl": ssl, "struct": struct, "log": lambda *a: None,
                                 "err_json": lambda *a, **k: b"{}", "CTL_SESS": {}, "RTC_INPUT": {0x10, 0x11, 0x12, 0x13}}
    for m in re.finditer(r"^([CS]_[A-Z_]+(?:\s*,\s*[CS]_[A-Z_]+)*)\s*=\s*([0-9xA-Fa-f, ]+)", src, re.M): exec(m.group(0), ns)
    for n in tree.body:
        if isinstance(n, ast.AsyncFunctionDef) and n.name == "serve_ctl_link": exec(ast.get_source_segment(src, n), ns)
        if isinstance(n, ast.ClassDef) and n.name == "Session":
            for f in n.body:
                if getattr(f, "name", "") == "_receiver":
                    seg = ast.get_source_segment(src, f, padded=True); exec("if 1:\n" + seg, ns)
    return ns

class Link:
    def __init__(self, gen): self.q = gen; self.closed = False; self.out = []
    async def recv(self): return await self.q()
    def send_nowait(self, t, p): self.out.append((t, p))
    async def close(self): self.closed = True

async def phien(ns, giay, ping):
    """Khách 4G: kênh chính im lặng; ping=True → kênh ctl gửi PING 1 lần / 2 giây. Trả số giây phiên sống."""
    async def im(): await asyncio.sleep(999)
    async def pg(): await asyncio.sleep(2 / K); return ns["C_PING"], b"12345678"
    s = types.SimpleNamespace(link=Link(im), closed=False, last_rx=ns["time"].time(), why="", name="t", _rtc_input=lambda b: None)
    ns["CTL_SESS"]["t"] = s; cl = Link(pg); t0 = ns["time"].time()
    c = asyncio.ensure_future(ns["serve_ctl_link"](cl, {"ctl": "t"})) if ping else None
    r = asyncio.ensure_future(ns["_receiver"](s))
    await asyncio.wait({r}, timeout=giay / K)
    dt = ns["time"].time() - t0; dead = r.done() or ns["time"].time() - s.last_rx > 15
    if r.done(): r.exception()
    s.closed = True; r.cancel()
    if c: c.cancel()
    await asyncio.gather(r, *( [c] if c else []), return_exceptions=True)
    return dead, dt, sum(1 for t, _ in cl.out if t == ns["S_PONG"])

for nhan, p in ([("bản thử", None)] if os.environ.get("CB_BS") else [("cloud phone", ("windows", "bluestream.py")), ("máy thật", ("realphone", "real_stream.py"))]):
    src = open(os.environ["CB_BS"], encoding="utf-8").read().replace("\r\n", "\n") if p is None else rd(*p)
    ns = load(src)
    dead, dt, n = asyncio.run(phien(ns, 60, True))
    ck(f"{nhan}: khách 4G/5G chỉ gửi ping qua kênh phụ 60 giây → phiên KHÔNG bị cắt", not dead and n >= 10, (dead, round(dt, 1), n))
    dead, dt, n = asyncio.run(phien(ns, 30, False))
    ck(f"{nhan}: khách im hẳn cả 2 kênh → vẫn đóng phiên sau ~15 giây", dead and dt < 31, (dead, round(dt, 1)))
if os.environ.get("CB_BS"): sys.exit(1 if FAIL else 0)

print("== chặn tái phát + số bản ==")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
BS, RS, SUA, MT, PLAY = rd("windows", "bluestream.py"), rd("realphone", "real_stream.py"), rd("windows", "sua-tat-ca.py"), rd("realphone", "sua-may-that.py"), rd("blueroblox-site", "play.html")
DAU = ("sess.last_rx = time.time()", "if time.time() - self.last_rx <= 15:")
for nm, s in (("sua-tat-ca", SUA), ("sua-may-that", MT)):
    ln = re.search(r'^        "bluestream\.py": \(.*$', s, re.M).group(0)
    ck(f"{nm}: MUST bắt buộc bluestream có #205", all(f'"{d}"' in ln for d in DAU), ln[:200])
ck("cả 2 file phát hình có đủ dấu", all(d in BS and d in RS for d in DAU))
ck("20/12b thay phần chỉnh 4G: có đủ bộ lọc bóp oan ở cả 2 file", all(f"def {d}(" in x for d in ("rtc_ev", "rtc_mob", "rtc_capk") for x in (BS, RS)))
ck("cb-gen ≥ 2026121954", min(gen(BS), gen(RS), gen(SUA), gen(MT)) >= 2026121954, (gen(BS), gen(RS), gen(SUA), gen(MT)))
ck("VER", any(f'VER = "{v}"' in SUA for v in ("19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "03/01r1")) and any(f'VER = "{v}"' in MT for v in ("19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5")) and int(re.search(r'const VER = "web-3\.(\d+)"', PLAY).group(1)) >= 76)
print(f"\nTổng kết 19/12e: {OK}/{OK + FAIL} đạt"); sys.exit(1 if FAIL else 0)

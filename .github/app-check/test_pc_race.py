# -*- coding: utf-8 -*-
"""05/12 · app PC: nối máy SO LE như web (brstream.StreamClient._connect) — trước đây thử lần lượt LAN 0,4 s → IP công khai 2 s
   → Cloudflare, máy chủ không mở cổng ra ngoài thì lần vào nào cũng chờ 2–4 giây (web vào ngay).
   Chạy:  python test_pc_race.py <thư mục pc-client>"""
import os, sys, threading, time
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "..", "pc-client"))
import brstream as S

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:400])

PLAN = {}; CLOSED = []; LOCK = threading.Lock()
class Fake:
    def __init__(self, key, to):
        d, ok = PLAN[key]
        time.sleep(min(d, to))
        if not ok or d > to: raise OSError(f"{key} hỏng")
        self.key = key; self.desc = key
    def close(self):
        with LOCK: CLOSED.append(self.key)
class FD(Fake):
    def __init__(self, host, port, cert, to): super().__init__(f"{host}:{port}", to)
class FW(Fake):
    def __init__(self, url, to): super().__init__(url, to)
S.DirectConn = FD; S.WSConn = FW

EP = {"stream": {"cert": "ab", "direct": [{"host": "192.168.1.5", "port": 8278, "lan": True}, {"host": "1.2.3.4", "port": 8278}],
                 "ws": "wss://stream90.example/v2/stream"}}
def cli(prefer=None): return S.StreamClient(EP, lambda **k: "tok", "p1", lambda *a: None, prefer=prefer)
def run(plan, prefer=None):
    PLAN.clear(); PLAN.update(plan); CLOSED.clear()
    c = cli(prefer); t = time.time()
    try: conn = c._connect(); err = None
    except Exception as e: conn = None; err = e
    return c, conn, err, time.time() - t

LAN, PUB, WS = "192.168.1.5:8278", "1.2.3.4:8278", "wss://stream90.example/v2/stream"

print("1. máy chủ không mở cổng ra ngoài (LAN + IP công khai treo) → Cloudflare thắng sau ~1 giây, không chờ 2,4 giây")
c, conn, err, dt = run({LAN: (0.4, False), PUB: (2.0, False), WS: (0.15, True)})
ck("vào bằng Cloudflare", conn is not None and conn.key == WS and c.path == "trung chuyển", (conn and conn.key, err))
ck(f"thời gian nối {dt:.2f}s < 1,5s (trước đây ≥ 2,55s)", dt < 1.5, dt)
ck("ghi nhớ đường trực tiếp vừa hỏng (5 phút sau đi Cloudflare trước)", c.direct_fail_t > 0)

print("2. đường thẳng khoẻ → vẫn dùng đường thẳng (nhanh, nét hơn)")
c, conn, err, dt = run({LAN: (0.4, False), PUB: (0.08, True), WS: (0.15, True)})
ck("vào bằng IP công khai, prefer lưu đúng", conn is not None and conn.key == PUB and c.prefer == ("direct", PUB), (conn and conn.key, c.prefer))
time.sleep(0.5)
ck("đường thua (nếu đã kịp nối) tự đóng", all(k != PUB for k in CLOSED), CLOSED)

print("3. LAN nối được → thắng ngay, không mở thêm đường")
c, conn, err, dt = run({LAN: (0.02, True), PUB: (0.02, True), WS: (0.02, True)})
ck("LAN thắng", conn is not None and conn.key == LAN and dt < 0.4, (conn and conn.key, dt))
time.sleep(0.2)
ck("không mở thêm đường nào (không có kết nối thừa phải đóng)", CLOSED == [], CLOSED)

print("4. đường trước hỏng NGAY → mở đường kế ngay, không chờ đủ 0,5 giây")
c, conn, err, dt = run({LAN: (0.0, False), PUB: (0.0, False), WS: (0.05, True)})
ck(f"vào Cloudflare trong {dt:.2f}s < 0,3s", conn is not None and conn.key == WS and dt < 0.3, (conn and conn.key, dt))

print("5. mọi đường hỏng → báo lỗi gộp, không treo")
c, conn, err, dt = run({LAN: (0.0, False), PUB: (0.1, False), WS: (0.1, False)})
ck("ConnectionError kèm lỗi từng đường", conn is None and isinstance(err, ConnectionError) and "ws" in str(err) and "direct" in str(err), err)

print("6. 2 đường nối xong gần như cùng lúc → chỉ 1 đường thắng, đường kia bị đóng")
c, conn, err, dt = run({LAN: (0.0, False), PUB: (0.75, True), WS: (0.05, True)})
time.sleep(0.8)
ck("Cloudflare thắng, IP công khai nối sau bị đóng", conn is not None and conn.key == WS and PUB in CLOSED, (conn and conn.key, CLOSED))

print("7. đang dừng (stop_flag) → không nhận kết nối mới")
PLAN.clear(); PLAN.update({LAN: (0.3, True), PUB: (0.3, True), WS: (0.3, True)}); CLOSED.clear()
c = cli(); threading.Timer(0.1, lambda: setattr(c, "stop_flag", True)).start()
try: conn = c._connect(); err = None
except Exception as e: conn = None; err = e
time.sleep(0.5)
ck("không trả kết nối, kết nối nối xong muộn tự đóng", conn is None and LAN in CLOSED, (conn, CLOSED, err))

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

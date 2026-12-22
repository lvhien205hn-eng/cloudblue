# -*- coding: utf-8 -*-
"""22/12b — Khách Android & PC: đệm chống giật tự chỉnh + thử lại nhanh khi máy PC chưa online + nối so le.
   1. Android StreamClient.java: PC offline lùi dần 1500/3000/5000 ms (pcOffTries, về 0 khi online), giữ 10000 ms cho máy chủ điện thoại.
   2. Android RtcLink.java: setJitterBufferMinimumDelay qua reflection (tắt êm nếu bản WebRTC không có), sàn 10 ms (không về 0),
      khởi đầu 40/20 ms, trần 60/100 (4G) & 35/70 (Wi-Fi), dùng StreamClient.netTag, giữ nguyên WebRTC-ZeroPlayoutDelay/.
   3. App PC bluepc.py: PC offline lùi dần 1.5/3.0/5.0 s (_pc_off_n, về 0 khi online), bỏ time.sleep(10), giữ kiểm self.gen.
   4. App PC brstream.py: giữ nối so le RACE_GAP = 0.5 s, đóng đường thua trước HELLO.
Chạy: python .github/win-check/test_2212b_clients.py"""
import ast, os, re, sys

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
        print("  \u2713", name)
    else:
        FAIL += 1
        print("  \u2717", name, "\u2192", str(extra)[:600])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


SC = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")
RL = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "RtcLink.java")
BP = rd("pc-client", "bluepc.py")
BR = rd("pc-client", "brstream.py")

print("1. Android StreamClient.java — PC offline lùi dần 1500 / 3000 / 5000 ms")
m_open = re.search(r"private Session open\(JSONObject ep\).*?\n    \}", SC, re.S)
open_src = m_open.group(0) if m_open else ""
ck("tìm thấy hàm open(JSONObject ep) trong StreamClient.java", bool(open_src))
m_pc_blk = re.search(r"if \(pc\)\s*\{.*?\n        \}", open_src, re.S)
pc_blk = m_pc_blk.group(0) if m_pc_blk else ""
ck("PC offline không còn Retry cố định 10000 ms",
   bool(pc_blk) and "true, 10000)" not in pc_blk, pc_blk)
ck("PC offline có pcOffTries và lùi dần 1500 / 3000 / 5000 ms, về 0 khi online",
   "private int pcOffTries = 0;" in SC
   and "pcOffTries++" in pc_blk
   and "pcOffTries = 0;" in pc_blk
   and all(x in pc_blk for x in ("1500", "3000", "5000")), pc_blk)
ck("Retry máy chủ điện thoại ('Máy chủ đang bảo trì / offline') giữ nguyên 10000 ms",
   'Ui.L("Máy chủ đang bảo trì / offline"' in open_src
   and 'Server under maintenance / offline"), true, 10000);' in open_src)

print("2. Android RtcLink.java — đệm chống giật tự chỉnh qua reflection")
ck("dùng reflection gọi setJitterBufferMinimumDelay + bắt Throwable tắt êm 1 lần",
   '"setJitterBufferMinimumDelay"' in RL
   and ".getMethod(" in RL
   and ".invoke(" in RL
   and "jbUnsupported = true;" in RL
   and "catch (Throwable" in RL)
ck("sàn 10 ms (không về 0) · khởi đầu 4G 40 ms / Wi-Fi 20 ms · kẹp 0.010..0.200 s · log debug",
   "JB_MIN_MS = 10;" in RL
   and "JB_INIT_CELL_MS = 40;" in RL
   and "JB_INIT_WIFI_MS = 20;" in RL
   and "0.010" in RL and "0.200" in RL
   and "clampedMs / 1000.0" in RL
   and "clampedMs == jbAppliedMs" in RL
   and "Log.d(TAG," in RL)
ck("trần đệm 4G 60/100 ms · Wi-Fi 35/70 ms · nâng trần khi >= 2 đứng hình trong 30 giây",
   "JB_CAP_CELL = 60;" in RL and "JB_CAP_CELL_HI = 100;" in RL
   and "JB_CAP_WIFI = 35;" in RL and "JB_CAP_WIFI_HI = 70;" in RL
   and "jbTick - jbFrzAt.get(0) >= 30" in RL
   and "jbFrzAt.size() >= 2 ? c1 : c0" in RL)
ck("công thức tăng/hạ đệm khớp web (jit > 15 / loss > 0.01 / rtt / +30|+20 / good >= 5|3 / -20|-15 / sàn 10)",
   "jitMs > 15.0" in RL
   and "lossRate > 0.01" in RL
   and "jitMs > 8.0 || lossRate > 0.003" in RL
   and "jitMs * 3.0 + 20.0" in RL and "jitMs * 2.5 + 15.0" in RL
   and "rtt * 1.2 + jitMs * 2.0 + 20.0" in RL and "rtt * 1.1 + jitMs * 1.8 + 15.0" in RL
   and "mob ? 30 : 20" in RL
   and "mob ? 5 : 3" in RL
   and "Math.max(JB_MIN_MS, njb - (mob ? 20 : 15))" in RL)
ck("dò 4G/Wi-Fi bằng đúng StreamClient.netTag(app) và giữ nguyên chuỗi WebRTC-ZeroPlayoutDelay/",
   '"c".equals(StreamClient.netTag(app))' in RL
   and "WebRTC-ZeroPlayoutDelay/" in RL)

print("3. App PC bluepc.py — PC offline lùi dần 1,5 / 3,0 / 5,0 s")
m_conn = re.search(r"    def connect\(self\):.*?\n    def _cp\(self\):", BP, re.S)
conn_src = m_conn.group(0) if m_conn else ""
ck("tìm thấy Viewer.connect() trong bluepc.py", bool(conn_src))
ck("later() của PC offline không còn time.sleep(10)",
   "time.sleep(10)" not in conn_src, conn_src)
ck("có _pc_off_n lùi dần 1.5 / 3.0 / 5.0 s, về 0 khi online và giữ kiểm self.gen",
   "self._pc_off_n = 0" in BP
   and "self._pc_off_n" in conn_src
   and all(x in conn_src for x in ("1.5", "3.0", "5.0"))
   and "if g1 == self.gen and self.cli is None:" in conn_src, conn_src)

print("4. App PC brstream.py — nối so le RACE_GAP = 0.5 s & cú pháp Python")
ck("brstream.py nối so le RACE_GAP = 0.5 và đóng đường thua trước HELLO",
   "RACE_GAP = 0.5" in BR
   and "if c is not None and not won:" in BR
   and "c.close()" in BR)
try:
    ast.parse(BP)
    ast.parse(BR)
    syn_ok, syn_err = True, ""
except SyntaxError as e:
    syn_ok, syn_err = False, str(e)
ck("cú pháp Python bluepc.py + brstream.py sạch (ast.parse)", syn_ok, syn_err)

print(f"\n== {OK} đạt / {FAIL} hỏng")
sys.exit(0 if FAIL == 0 else 1)

# -*- coding: utf-8 -*-
"""06/12h — bộ nén có lệnh (scrcpy-cbsec K / B) KHÔNG bị gạt oan · số "trễ mạng" khi hình đi UDP = độ trễ thật của đường UDP
   Ca thật 06/12 18:23 (S10 · máy chủ 13): phiên bị đá ("mở ở nơi khác") đúng lúc vừa gửi lệnh B → finish() tắt bộ nén của CHÍNH phiên đó,
   _monitor (đang ngủ 0,25 s) tỉnh dậy thấy tiến trình đã dừng < 5 giây sau lệnh → "bộ nén dừng ngay sau lệnh" → S10 về scrcpy gốc 6 giờ
   → khách 5G lag (mỗi lần đổi bitrate / xin khung khoá lại tắt / bật bộ nén 1–3 giây).
   Ảnh khách 18:35: app Android hiện ping 281 ms (đỏ) trong khi hình + chạm đang đi UDP 41 ms — ping đo trên đường TCP phụ.
   1. _monitor: phiên vừa đóng trong lúc chờ → thoát, không xét "bộ nén chết"
   2. nhánh "bộ nén dừng": bỏ qua bộ nén do ta tắt (stopped) · cmd_strike: lần 1 chỉ nhớ, 2 lần / 30 phút mới gạt
   3. app PC: _ping_ui = RTT đường UDP khi đang đi UDP (không thì ping TCP)
   4. app Android: StreamClient.uiPing / RtcBridge.rtcRttMs
   5. Phát hành: sua-tat-ca VER 06/12h · cb-gen · MUST + guard có cmd_strike
"""
import ast, importlib.util, io, os, re, sys, time, types
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")
BSS = rd("windows", "bluestream.py")
BSM = ast.parse(BSS)
def pick(names, g):
    body = [n for n in BSM.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=body, type_ignores=[]), "bluestream.py", "exec"), g)
    return g

# ========================================================================= 1
print("1. _monitor: phiên vừa đóng trong lúc chờ → thoát ngay")
i = BSS.index("    async def _monitor(self):")
MON = BSS[i:i + 2500]
ck("sau await asyncio.sleep(0.25) kiểm self.closed TRƯỚC mọi việc khác",
   "        while not self.closed:\n            await asyncio.sleep(0.25)\n            if self.closed: return" in MON)

# ========================================================================= 2
print("2. Bộ nén dừng: bỏ qua bộ nén do ta tắt · gạt sau 2 lần / 30 phút")
ck("nhánh 'bộ nén đã dừng' đòi not stopped (bộ nén do đóng phiên / bật lại không phải 'chết')",
   'and not getattr(self.enc, "stopped", False)):   # 06/12h' in BSS)
ck("2 chỗ gạt (dừng khi chưa ra khung · dừng ngay sau lệnh) dùng cmd_strike, không gọi thẳng cmd_mark_bad",
   'cmd_strike(self.serial, "dừng khi chưa ra khung")' in BSS and 'cmd_strike(self.serial, "bộ nén dừng ngay sau lệnh đổi bitrate / khung khoá")' in BSS
   and 'cmd_mark_bad(self.serial, "dừng khi chưa ra khung")' not in BSS
   and 'cmd_mark_bad(self.serial, "bộ nén dừng ngay sau lệnh đổi bitrate / khung khoá")' not in BSS)
ck("'không bật được' vẫn gạt ngay 30 phút (lỗi thật, không phải đua đóng phiên)", 'cmd_mark_bad(self.serial, f"không bật được (' in BSS)
logs = []
g = {"time": time, "log": logs.append, "CMD_BAD_S": 6 * 3600, "_CMD_BAD": {}, "_CMD_JAR": {"S10": "x"}}
pick({"CMD_STRIKE_S", "_CMD_STRIKE", "cmd_strike", "cmd_mark_bad"}, g)
r1 = g["cmd_strike"]("S10", "bộ nén dừng ngay sau lệnh")
ck("lần 1: KHÔNG gạt (trả False) · máy vẫn dùng bản cbsec · ghi nhật ký 'lần 1'",
   r1 is False and "S10" not in g["_CMD_BAD"] and g["_CMD_JAR"].get("S10") == "x" and any("lần 1" in x for x in logs), logs)
r2 = g["cmd_strike"]("S10", "bộ nén dừng ngay sau lệnh")
ck("lần 2 trong 30 phút: gạt về scrcpy gốc 6 giờ (như 06/12g) · xoá đếm",
   r2 is True and g["_CMD_BAD"].get("S10", 0) > time.time() + 6 * 3600 - 60 and "S10" not in g["_CMD_JAR"] and "S10" not in g["_CMD_STRIKE"], (g["_CMD_BAD"], logs[-1:]))
g["_CMD_BAD"].clear(); g["_CMD_STRIKE"]["S9"] = (1, time.time() - 1900)
r3 = g["cmd_strike"]("S9", "dừng khi chưa ra khung")
ck("lần trước đã quá 30 phút → tính lại từ lần 1 (không gạt)", r3 is False and "S9" not in g["_CMD_BAD"] and g["_CMD_STRIKE"]["S9"][0] == 1)
ck("mỗi máy đếm riêng", g["cmd_strike"]("S7", "x") is False and "S7" not in g["_CMD_BAD"])

# ========================================================================= 3
print("3. App PC: số trễ mạng khi hình đi UDP")
BP = rd("pc-client", "bluepc.py")
ck("bluepc: ô thông tin + khoá vẽ lại dùng _ping_ui() (không còn self.ping trực tiếp)",
   "trễ mạng {self._ping_ui()} ms" in BP and "self._ping_ui() if self.show_info else 0, self.path," in BP and "trễ mạng {self.ping} ms" not in BP)
src = BP[BP.index("    def _ping_ui(self):"):]
src = src[:src.index("\n\n")]
ns = {}
exec("class W:\n" + src, ns)
W = ns["W"]
def mk(ping, rtc):
    w = W(); w.ping = ping; w.rtc = rtc; return w
on = types.SimpleNamespace(is_on=True, rtt=41)
ck("đang đi UDP + có RTT → hiện RTT UDP (41) thay ping TCP (281)", mk(281, on)._ping_ui() == 41)
ck("UDP chưa bật / chưa có RTT / không có rtc → ping TCP như cũ",
   mk(281, types.SimpleNamespace(is_on=False, rtt=41))._ping_ui() == 281 and mk(281, types.SimpleNamespace(is_on=True, rtt=None))._ping_ui() == 281
   and mk(50, None)._ping_ui() == 50)
class Boom:
    @property
    def is_on(self): raise RuntimeError("x")
ck("rtc lỗi → không sập, về ping TCP", mk(77, Boom())._ping_ui() == 77)

# ========================================================================= 4
print("4. App Android: ping hiện cho khách")
JD = os.path.join("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app")
SC, RL = rd(JD, "StreamClient.java"), rd(JD, "RtcLink.java")
ck("RtcBridge có int rtcRttMs() · RtcLink trả rttMs khi đang đi UDP, -1 khi không",
   "        int rtcRttMs();\n    }" in SC and "@Override public int rtcRttMs() {\n        return (on && !released) ? rttMs : -1;" in RL)
ck("StreamClient: số liệu mỗi giây dùng uiPing(s) · uiPing: UDP đang bật + RTT ≥ 0 → RTT UDP, không thì s.ping",
   "ping = uiPing(s);" in SC and "private int uiPing(Session s) {" in SC
   and "if (rb != null && rb.isRtcOn()) {\n            int r = rb.rtcRttMs();\n            if (r >= 0) return r;\n        }\n        return s.ping;" in SC)
ck("rttMs = currentRoundTripTime của cặp ICE (như web)", 'pm.get("currentRoundTripTime")' in RL and "rttMs = (int) Math.round(rttSec * 1000.0);" in RL)
WEB = rd("blueroblox-site", "play.html")
ck("web đã làm vậy từ trước: trễ mạng … (UDP) khi RT.on", 'RT.on && RT.rtt != null ? RT.rtt + " ms (UDP)"' in WEB)

# ========================================================================= 5
print("5. Phát hành")


def load_mod(name, rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); m = importlib.util.module_from_spec(sp)
    _o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = _o
    return m


gen = lambda s: int(re.search(r"cb-gen: (\d+)", s).group(1))
sua = load_mod("sua_0612h", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612h", os.path.join(".github", "guard", "check.py"))
SUA = rd("windows", "sua-tat-ca.py")
ck("sua-tat-ca VER 06/12h (mọi máy chủ tự cập nhật) · cb-gen ≥ 2026120607 · lịch sử 06/12h",
   sua.VER in ("06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120607 and "#        06/12h —" in SUA)
ck("bluestream cb-gen ≥ 2026120607 · dấu bản FILES (BS_SUB 06/12g) + MARK_RUN vẫn khớp file thật",
   gen(BSS) >= 2026120607 and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and 'log("' + sua.MARK_RUN["bluestream"] in BSS)
ck("MUST bluestream có cmd_strike · sua-tat-ca và guard GIỐNG HỆT · mọi dấu MUST có trong file",
   "def cmd_strike(" in sua.MUST["bluestream.py"] and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"])
   and all(m in BSS for m in sua.MUST["bluestream.py"]))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

# -*- coding: utf-8 -*-
"""22/12f · #6 — 4G/5G: BỘ NÉN TRONG MÁY ẢO PHÁT VƯỢT MỨC ĐẶT. Quét nhật ký 18 máy chủ 22/12: 425 lần đường UDP sập về TCP, ngay trước lúc sập
   cbrtc gửi THẬT trung vị 1,5 lần mức đặt (mức ≤ 800 kbps ~2 lần; S25U 4G: đặt 541 → ra 1,7–2,6 Mbps). Bộ nén phần mềm của MuMu chia bit theo số
   khung KHAI mà máy ra nhiều khung hơn số đã xin → bộ điều mức "hạ" mà đường 4G vẫn nghẽn. Nay cloud phone dùng đúng cách của máy thật
   (21/12r9 · 21/12r10), chỉ cho phiên 4G/5G. Bài này chạy ĐÚNG mã của bluestream với đồng hồ giả + socket giả:
   1. over_next: vượt > 15 % → hạ đúng tỉ lệ (tối đa ½ / bước, sàn OVER_LO) · thiếu → nhả từ từ · ở giữa → giữ.
   2. _over_tick: phát gấp đôi → lệnh B còn ~½; khung khoá + lát tiếp của nó không tính; Wi-Fi / chưa "CBCMD on" / mức < OVER_MIN_K → không bù.
   3. set_rate / _kout / lệnh bật scrcpy dùng mức đã bù · mức danh nghĩa giữ nguyên · nhớ theo máy (bật lại bắt đầu ≥ OVER_LO0).
   4. request_key: phiên bù ≥ 1000 kbps → hạ mức còn KEY_DIP rồi K, thấy khung khoá → trả lại mức; Wi-Fi chỉ K như cũ.
   5. Phiên: _ov_want chỉ 4G/5G (+ điện thoại không báo mạng), không ô xem trước / Android 9 / máy thật / STREAM_CLOUD_OVER=0 · _ov_note ghi
      1 dòng "đường UDP" (admin/rtclog thấy), ≤ 1 dòng / 30 giây.
   6. Mô phỏng: MuMu phát gấp 2,5 lần, đường 4G chở 1500 kbps, mức đặt 1000 → luật cũ gửi 2500 (vượt sức) · nay ≤ 1150 sau ≤ 2 giây.
   7. MUST · số đời · VER · giữ #205.
   Chạy: python .github/win-check/test_2212g_bu_vuot_cloud.py"""
import importlib.util, io, os, re, struct, sys, tempfile, types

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
        FAIL += 1; print("  ✗", name, "→", str(extra)[:600])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


class Clk:
    t = 1e6
    def time(s): return s.t
    def monotonic(s): return s.t
    def __getattr__(s, k): import time; return getattr(time, k)


def load(rel):
    os.environ["CB_HOME"] = tempfile.mkdtemp(prefix="cb2212g-")
    sp = importlib.util.spec_from_file_location("m2212g_" + rel[-1].split(".")[0], os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp); o = sys.stdout; sys.stdout = io.StringIO()
    try: sp.loader.exec_module(m)
    finally: sys.stdout = o
    m.LOGS = []; m.log = lambda *a: m.LOGS.append(" ".join(str(x) for x in a)); m.time = Clk()
    return m


class Sock:
    def __init__(s): s.out = []
    def sendall(s, b):
        b = bytes(b)
        while b:
            if b[:1] == b"B": s.out.append(("B", struct.unpack(">i", b[1:5])[0] // 1000)); b = b[5:]
            else: s.out.append((b[:1].decode(), 0)); b = b[1:]
    def bs(s): return [k for c, k in s.out if c == "B"]


class Proc:
    def poll(s): return None


def vid(m, kbps=1000, ov=True, ok=True, serial=None):
    serial = serial or f"127.0.0.1:{16000 + len(m._OVER_MEM) * 7 + int(m.time.t) % 997}"
    v = m.ScrcpyVideo(serial, 1080, 30, kbps, lambda *a: None, ov=ov)
    v.cmd_ok = ok; v.sock = Sock(); v.proc = Proc(); v.frames_in = 100
    return v


def window(m, v, kbps_out, frames=15, key=None, conts=(), t0=None):
    """1 cửa sổ 0,5 giây: `frames` khung P đều nhau tổng = kbps_out × 0,5 giây (+ khung khoá / lát tiếp nếu có), rồi 1 gói mở cửa sổ sau."""
    t = m.time.t if t0 is None else t0
    each = int(kbps_out * 1000 / 8 * 0.5 / frames)
    for i in range(frames):
        if key is not None and i == frames // 2:
            v._over_tick(key, True, False, now=t + i * 0.5 / frames)
            for c in conts: v._over_tick(c, False, True, now=t + i * 0.5 / frames)
        v._over_tick(each, False, False, now=t + i * 0.5 / frames)
    m.time.t = t + 0.5
    return each


print("22/12f · cloud phone bù bộ nén phát vượt mức (4G/5G)")
BS_ = load(("windows", "bluestream.py"))
m = BS_

# 1. over_next
on = m.over_next
ck("1a. phát gấp đôi → hệ số còn ½ (1 bước tối đa ½)", abs(on(1.0, 1000, 2000) - 0.5) < 1e-9 and abs(on(1.0, 1000, 5000) - 0.5) < 1e-9, (on(1.0, 1000, 2000), on(1.0, 1000, 5000)))
ck("1b. vượt 1,5 lần → 1/1,5 · vượt ≤ 15 % → giữ nguyên", abs(on(1.0, 1000, 1500) - 1 / 1.5) < 1e-9 and on(0.8, 1000, 1100) == 0.8, on(1.0, 1000, 1500))
ck("1c. sàn OVER_LO = 0,35 (MuMu ra tới ~3 lần số khung xin)", m.OVER_LO == 0.35 and on(0.4, 1000, 3000) == 0.35, on(0.4, 1000, 3000))
ck("1d. thiếu nhiều (< 75 %) → nhả ×1,12 · thiếu ít → ×1,06 · không vượt 1", abs(on(0.5, 1000, 400) - 0.56) < 1e-9 and abs(on(0.5, 1000, 900) - 0.53) < 1e-9
   and on(0.99, 1000, 100) == 1.0 and on(1.0, 1000, 100) == 1.0, (on(0.5, 1000, 400), on(0.5, 1000, 900)))
RS_ = load(("realphone", "real_stream.py"))
grid = [(o, k, x) for o in (0.5, 0.6, 0.8, 1.0) for k in (500, 1000, 3000) for x in (100, 400, 900, 1000, 1100, 1500, 2600, 9000)]
RS_.OVER_LO = m.OVER_LO
ck("1e. over_next y hệt máy thật 21/12r9 (cùng sàn)", all(abs(m.over_next(*g) - RS_.over_next(*g)) < 1e-12 for g in grid))

# 2. _over_tick
v = vid(m, 1000)
window(m, v, 2000); window(m, v, 2000)
b = v.sock.bs()
ck("2a. 4G/5G phát gấp đôi → lệnh B ~500 kbps · mức danh nghĩa giữ 1000", len(b) == 1 and 480 <= b[0] <= 520 and v.kbps == 1000 and abs(v._over - 0.5) < 0.02, (b, v.kbps, v._over))
m.time.t += 0.6; window(m, v, 1000); window(m, v, 1000)
ck("2b. đã bù đúng (ra ≈ mức đặt) → không gửi thêm lệnh", len(v.sock.bs()) == 1, v.sock.bs())
v2 = vid(m, 1000)
window(m, v2, 1000, key=120_000, conts=(60_000, 60_000, 60_000)); window(m, v2, 1000, key=120_000, conts=(60_000,))
ck("2c. khung khoá 120 KB + 3 lát tiếp 60 KB (MuMu chia lát) không bị tính là vượt", v2.sock.bs() == [] and v2._over == 1.0, (v2.sock.bs(), v2._over))
for nm, kw in (("Wi-Fi (ov=False)", dict(ov=False)), ("chưa báo CBCMD on", dict(ok=False))):
    v3 = vid(m, 1000, **kw); window(m, v3, 3000); window(m, v3, 3000)
    ck(f"2d. {nm} → không bù", v3.sock.bs() == [] and v3._over == 1.0, (v3.sock.bs(), v3._over))
v4 = vid(m, 200); window(m, v4, 800); window(m, v4, 800)
ck("2e. mức < OVER_MIN_K (250) → không bù (lệnh B tối thiểu 100 kbps)", v4.sock.bs() == [] and m.OVER_MIN_K == 250, v4.sock.bs())
v5 = vid(m, 1000); window(m, v5, 2000, frames=4); window(m, v5, 2000, frames=4)
ck("2f. cửa sổ < OVER_PK gói (màn gần như đứng yên) → giữ hệ số", v5.sock.bs() == [], v5.sock.bs())
ck("2g. có nhật ký '[hình …] bộ nén ra … → bù còn …'", any("bù còn 50 %" in x for x in m.LOGS), m.LOGS[-3:])

# 3. set_rate / _kout / nhớ theo máy / lệnh bật
v6 = vid(m, 1000); v6._over = 0.5
ok6 = v6.set_rate(800)
ck("3a. set_rate(800) ở hệ số 0,5 → lệnh B 400 · kbps danh nghĩa 800", ok6 and v6.sock.bs() == [400] and v6.kbps == 800, (v6.sock.bs(), v6.kbps))
ck("3b. _kout: sàn 100 kbps · dưới OVER_MIN_K giữ nguyên · hệ số 1 giữ nguyên",
   v6._kout(1000) == 500 and v6._kout(240) == 240 and (setattr(v6, "_over", 0.35) or v6._kout(260)) == 100 and (setattr(v6, "_over", 1.0) or v6._kout(777)) == 777)
srl = "127.0.0.1:16999"; m.over_put(srl, 0.5)
ck("3c. nhớ theo máy: bộ nén mới của phiên 4G/5G bắt đầu ≥ OVER_LO0 (0,6) · phiên Wi-Fi 1,0",
   m.ScrcpyVideo(srl, 1080, 30, 1000, lambda *a: None, ov=True)._over == 0.6 and m.ScrcpyVideo(srl, 1080, 30, 1000, lambda *a: None, ov=False)._over == 1.0
   and m.ScrcpyVideo(srl, 1080, 30, 1000, lambda *a: None, kind="cbv", ov=True)._over == 1.0)
BS = rd("windows", "bluestream.py")
la = BS[BS.index("    def _launch(self):"):]; la = la[:la.index("\n    def ", 10)]
ck("3d. lệnh bật scrcpy (bản rút gọn + bản đủ) dùng mức đã bù · cbvideo như cũ · scrcpy gốc không bù",
   "scid, self.max_size, self.fps, self._kout(self.kbps), self.iframe, self.decl)" in la and "video_bit_rate={self._kout(self.kbps) * 1000} video_codec_options=" in la
   and "max_fps={self.fps} video_bit_rate={self.kbps * 1000} i_frame=" in la and la.count("self._over = 1.0") == 2)

# 4. request_key + _key_seen
v7 = vid(m, 2000); v7._over = 0.5
ok7 = v7.request_key()
o7 = list(v7.sock.out)
ck("4a. phiên bù ≥ 1000 kbps xin khung khoá → B = 2000 × 0,5 × 0,4 = 400 rồi K", ok7 and o7 == [("B", 400), ("K", 0)] and v7._dip_t > 0, o7)
v7._key_seen(True, 50 * 1024)
ck("4b. thấy khung khoá → trả lại B 1000 · ghi cỡ khung khoá khi có hạ mức", v7.sock.out[-1] == ("B", 1000) and v7._dip_t == 0.0 and v7.kf_dip == 50, (v7.sock.out, v7.kf_dip))
v8 = vid(m, 2000); v8.request_key(); m.time.t += 0.5; v8._key_seen(False, 3000)
ck("4c. quá KEY_DIP_MAX_S chưa có khung khoá → vẫn trả lại mức", [c for c in v8.sock.out] == [("B", 800), ("K", 0), ("B", 2000)], v8.sock.out)
v9 = vid(m, 2000, ov=False); v9.request_key(); v9._key_seen(True, 9000)
ck("4d. Wi-Fi: chỉ K như cũ · ghi cỡ khung khoá thường", v9.sock.out == [("K", 0)] and v9.kf_kb == 8, (v9.sock.out, v9.kf_kb))
v10 = vid(m, 800); v10.request_key()
ck("4e. dưới 1000 kbps: chỉ K (không hạ)", v10.sock.out == [("K", 0)], v10.sock.out)

# 5. phiên
S = m.Session
def ses(**kw):
    d = dict(is_preview=False, a9=False, phone={"id": 1}, net="c", os="android 14", name="cp_t", enc=None)
    d.update(kw); s = types.SimpleNamespace(**d)
    s._ov_want = types.MethodType(S._ov_want, s); s._ov_note = types.MethodType(S._ov_note, s)
    return s
ck("5a. _ov_want: 4G/5G · điện thoại không báo mạng → bật",
   ses()._ov_want() and ses(net="", os="android 15")._ov_want() and ses(net="", os="ios 18")._ov_want())
ck("5b. _ov_want: Wi-Fi · máy tính · ô xem trước · Android 9 · máy thật → tắt",
   not ses(net="w")._ov_want() and not ses(net="", os="windows")._ov_want() and not ses(is_preview=True)._ov_want()
   and not ses(a9=True)._ov_want() and not ses(phone={"real": 1})._ov_want())
m.OVER_ON = False; off = ses()._ov_want(); m.OVER_ON = True
ck("5c. STREAM_CLOUD_OVER=0 → tắt", off is False)
src = BS[BS.index("        def mk(kd, qk):"):]; src = src[:src.index("        enc = mk(kind, quick)")]
ck("5d. phiên tạo bộ nén với ov=self._ov_want()", "decl=dc, ov=self._ov_want())" in src)
e = vid(m, 1000); s = ses(enc=e); m.LOGS.clear()
e._over = 0.5; s._ov_note(m.time.t); s._ov_note(m.time.t + 1); e._over = 0.4; s._ov_note(m.time.t + 5)
n1 = [x for x in m.LOGS if "đường UDP" in x]
e._over = 0.9; s._ov_note(m.time.t + 40)
n2 = [x for x in m.LOGS if "đường UDP" in x]
ck("5e. _ov_note: 1 dòng 'đường UDP' khi đổi ≥ 15 %, ≤ 1 dòng / 30 giây, có mức gửi thật",
   len(n1) == 1 and "còn 50 %" in n1[0] and "(500 kbps)" in n1[0] and len(n2) == 2 and "còn 90 %" in n2[1], n2)
s2 = ses(enc=vid(m, 1000, ov=False)); m.LOGS.clear(); s2.enc._over = 0.3; s2._ov_note(m.time.t + 99)
ck("5f. _ov_note: phiên không bù → im", m.LOGS == [])
rtc = BS[BS.index("    def _rtc_stats(self, j):"):]; rtc = rtc[:rtc.index("\n    def ", 10)]
ck("5g. _rtc_stats gọi _ov_note trước _rtc_fast", 0 < rtc.find("self._ov_note(now)") < rtc.find("self._rtc_fast(now, j, cur"))

# 6. mô phỏng: MuMu phát gấp 2,5 lần mức lệnh, đường 4G chở 1500 kbps, mức đặt 1000
MUL, CAP = 2.5, 1500
v11 = vid(m, 1000); outs = []
for _ in range(12):
    out = MUL * v11._kout(v11.kbps)
    outs.append(out); window(m, v11, out)
ck("6a. luật cũ: ra 2500 kbps > sức đường 1500 (nghẽn → sập)", MUL * 1000 > CAP)
ck("6b. 22/12f: sau ≤ 4 cửa sổ (2 giây) ra ≤ 1150 kbps và giữ dưới sức đường tới cuối", max(outs[4:]) <= 1150 and max(outs[4:]) <= CAP, [int(x) for x in outs])
ck("6c. không dao động: 8 cửa sổ cuối lệch ≤ 15 %", max(outs[4:]) / max(1, min(outs[4:])) <= 1.15, [int(x) for x in outs])

# 7. MUST · số đời · VER · #205
SUA, GUARD = rd("windows", "sua-tat-ca.py"), rd(".github", "guard", "check.py")
gb = int(re.search(r"cb-gen: (\d+)", BS).group(1)); gs = int(re.search(r"cb-gen: (\d+)", SUA).group(1))
ck("7a. số đời bluestream ≥ 2026122206 · sua-tat-ca ≥ 2026122206", gb >= 2026122206 and gs >= 2026122206, (gb, gs))
ck("7b. sua-tat-ca ≥ 22/12f · MUST sua-tat-ca + guard có over_next + móc đo trong luồng đọc khung",
   re.search(r'VER = "(?:22/12[f-z]|(?:2[3-9]|3[01])/12[a-z]|0[1-9]/01r\d+)"', SUA) and all(x.count('"def over_next(", "self._over_tick(n, key, bool(fm))"') == 1 for x in (SUA, GUARD))
   and "self._key_seen(key, n); self._over_tick(n, key, bool(fm))" in BS)
ck("7c. giữ #205 + MUST cũ", all(x in BS for x in ("sess.last_rx = time.time()", "if time.time() - self.last_rx <= 15:", "def cmd_jar_ok(", "RTC_RS_CUT = ", "def _ask_key(")))

print(f"\n{OK} đạt · {FAIL} lỗi")
sys.exit(1 if FAIL else 0)

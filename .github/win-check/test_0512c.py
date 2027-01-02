# -*- coding: utf-8 -*-
"""05/12c · H — Khoá âm thanh: máy thật + cloud phone im hẳn, tiếng Opus chỉ phát ở máy khách.
   Kiểm thuần Python 3 (không cần máy thật / adb):
     1. ScrcpyAudio giải luồng scrcpy giả (codec id opus / 0 / 1 / lạ, gói cấu hình bit63 → AUDIO_INFO.head, gói thường → AUDIO)
     2. Lệnh scrcpy_audio_cmd (máy thật ≤ SCRCPY_ARGS_MAX, máy ảo đủ đối số)
     3. Hàng đợi tiếng ≤ 25 gói (đầy bỏ gói CŨ nhất), mạng nghẽn bỏ tiếng trước hình, AUDIO_CTL 0/1
     4. HELLO không có 'audio' → không gửi tiếng; Preview → không có tiếng; Android < 11 → AUDIO_INFO off; STREAM_AUDIO=0 → off
     5. H1: mute_cmds(sdk) (Android 8 / 10 / 12 / 15) · parse_mute_status(out) · cloudphoned REAL_MUTE & chỉ áp máy đã giao
     6. Phát hành 05/12c: BS_SUB · sua-tat-ca VER / FILES / MARK_RUN / MUST · guard giống hệt · STREAM-PROTOCOL.md
   Chạy: python3 .github/win-check/test_0512c.py"""
import asyncio, base64, collections, importlib.util, io, json, os, re, socket, struct, sys, threading, time, types

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

spec = importlib.util.spec_from_file_location("bluestream_0512c", os.path.join(ROOT, "windows", "bluestream.py"))
bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)
spec = importlib.util.spec_from_file_location("sua_0512c", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
sua = importlib.util.module_from_spec(spec)
_out = sys.stdout; sys.stdout = io.StringIO()
try: spec.loader.exec_module(sua)
finally: sys.stdout = _out
spec = importlib.util.spec_from_file_location("rp_0512c", os.path.join(ROOT, "windows", "realphone.py"))
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
spec = importlib.util.spec_from_file_location("grd_0512c", os.path.join(ROOT, ".github", "guard", "check.py"))
grd = importlib.util.module_from_spec(spec); spec.loader.exec_module(grd)

BSS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
GRD = rd(".github", "guard", "check.py")
CPD = rd("cloudphoned.py")
PROTO = rd("docs", "STREAM-PROTOCOL.md")

print("1. giao thức & lệnh ScrcpyAudio")
ck("mã gói mới: C_AUDIO_CTL=0x1D · S_AUDIO_INFO=0x89 · S_AUDIO=0x8A",
   bs.C_AUDIO_CTL == 0x1D and bs.S_AUDIO_INFO == 0x89 and bs.S_AUDIO == 0x8A)
c_emu = bs.scrcpy_audio_cmd("/data/local/tmp/s.jar", 0x1234ABCD, 64000, short=False)
c_real = bs.scrcpy_audio_cmd("/data/local/tmp/s.jar", 0x1234ABCD, 64000, short=True)
args_real = c_real.split(" ", 1)[1]
ck("lệnh máy ảo có đủ video=false audio=true control=false audio_codec=opus audio_bit_rate=64000 audio_source=output",
   all(k in c_emu for k in ("video=false", "audio=true", "control=false", "tunnel_forward=true",
                            "send_device_meta=false", "send_dummy_byte=true", "cleanup=false",
                            "audio_codec=opus", "audio_bit_rate=64000", "audio_source=output")), c_emu)
ck(f"lệnh rút gọn máy thật ≤ SCRCPY_ARGS_MAX ({len(args_real)}/{bs.SCRCPY_ARGS_MAX} byte)",
   len(args_real) <= bs.SCRCPY_ARGS_MAX and "audio_codec=opus" in args_real and "video=false" in args_real, (len(args_real), args_real))

print("2. giải luồng scrcpy tiếng giả (codec opus / 0 / 1, gói cấu hình bit63, gói thường)")
def feed_stream(payload_bytes):
    a_sock, b_sock = socket.socketpair()
    infos, pkts, ends = [], [], []
    done = threading.Event()
    def on_end(e): ends.append(e); done.set()
    sa = bs.ScrcpyAudio("127.0.0.1:16384", lambda i: infos.append(i), lambda pts, d: pkts.append((pts, d)), on_end=on_end)
    def writer():
        try: b_sock.sendall(payload_bytes)
        finally:
            try: b_sock.shutdown(socket.SHUT_WR)
            except Exception: pass
            b_sock.close()
    t = threading.Thread(target=writer, daemon=True); t.start()
    ok = sa.attach(a_sock)
    if ok: done.wait(3.0)
    sa.stop(); t.join(2.0)
    return ok, infos, pkts, sa

head = b"OpusHead\x01\x02\x38\x01\x80\xbb\x00\x00\x00\x00\x00"
pkt1, pkt2 = b"\xf8\x01\x02\x03\x04", b"\xf8\x05\x06\x07\x08\x09"
stream_ok = (
    struct.pack(">I", bs.AUDIO_CODEC_OPUS)
    + struct.pack(">QI", (1 << 63), len(head)) + head
    + struct.pack(">QI", 20_000, len(pkt1)) + pkt1
    + struct.pack(">QI", 40_000, len(pkt2)) + pkt2
)
ok, infos, pkts, sa = feed_stream(stream_ok)
ck("codec opus: gói cấu hình → AUDIO_INFO.head (base64) · 2 gói thường → AUDIO đúng pts & dữ liệu",
   ok and len(infos) == 1 and infos[0].get("codec") == "opus" and infos[0].get("rate") == 48000 and infos[0].get("ch") == 2
   and base64.b64decode(infos[0]["head"]) == head
   and pkts == [(20_000, pkt1), (40_000, pkt2)] and sa.pk_in == 2, (ok, infos, pkts))

ok0, inf0, pk0, _ = feed_stream(struct.pack(">I", 0))
ck("codec 0 (máy tắt tiếng) → attach False + báo AUDIO_INFO off",
   (not ok0) and len(inf0) == 1 and bool(inf0[0].get("off")) and not pk0, (ok0, inf0))

ok1, inf1, pk1, _ = feed_stream(struct.pack(">I", 1))
ck("codec 1 (lỗi cấu hình) → attach False + báo AUDIO_INFO off",
   (not ok1) and len(inf1) == 1 and bool(inf1[0].get("off")) and not pk1, (ok1, inf1))

bad_raised = False
try: feed_stream(struct.pack(">I", 0xDEADBEEF))
except RuntimeError: bad_raised = True
ck("codec lạ (0xDEADBEEF) → RuntimeError", bad_raised)

print("3. hàng đợi tiếng (≤ 25 gói, bỏ gói cũ nhất) · mạng nghẽn bỏ tiếng trước hình · AUDIO_CTL")
def fake_sess(**kw):
    sent_msgs = []
    link = types.SimpleNamespace(send_nowait=lambda t, p=b"": sent_msgs.append((t, p)))
    f = types.SimpleNamespace(
        is_preview=False, a9=False, closed=False, want_audio=True, audio_on=True,
        aud_q=collections.deque(maxlen=bs.AUDIO_QMAX), aud_ev=None, aud_sent=0,
        _aud_drop_until=0.0, _aud_fails=collections.deque(), _aud_retry_at=0.0,
        _aud_off_sent=False, _aud_starting=False, aq=asyncio.Queue(),
        congest=collections.deque(maxlen=20), calm_since=time.time(), rate_t=0.0,
        ack_pts=None, ack_t=0.0, inflight=collections.deque(), delivered=collections.deque(),
        prodlog=None, base_ms=0.0, phone={"android": "12"}, serial="127.0.0.1:16384",
        link=link, _behind_ms=lambda: 0,
    )
    f.__dict__.update(kw)
    return f, sent_msgs

f, _ = fake_sess()
for i in range(40):
    bs.Session._audio_enqueue(f, i * 20_000, f"p{i}".encode())
ck(f"hàng đợi đầy → giữ tối đa AUDIO_QMAX={bs.AUDIO_QMAX} gói và BỎ GÓI CŨ NHẤT",
   len(f.aud_q) == bs.AUDIO_QMAX and f.aud_q[0] == (15 * 20_000, b"p15") and f.aud_q[-1] == (39 * 20_000, b"p39"),
   (len(f.aud_q), f.aud_q[0] if f.aud_q else None, f.aud_q[-1] if f.aud_q else None))

f._aud_drop_until = time.time() + 2.0
f.aud_q.clear()
bs.Session._audio_enqueue(f, 999, b"dropme")
ck("mạng nghẽn (_aud_drop_until) → bỏ tiếng trước hình (hàng đợi rỗng)", len(f.aud_q) == 0)

f._aud_drop_until = 0.0; f.audio_on = False
bs.Session._audio_enqueue(f, 1000, b"muted")
ck("khách tắt tiếng (audio_on=False sau AUDIO_CTL 0) → không nạp gửi tiếng", len(f.aud_q) == 0)

print("4. quyết định bật tiếng: HELLO không có audio · Preview · Android < 11 · STREAM_AUDIO=0")
old_ao = bs.AUDIO_ON
try:
    bs.AUDIO_ON = True
    f_no, _ = fake_sess(want_audio=False, phone={"android": "12"})
    ck("HELLO không có 'audio' → (False, '') (tương thích ngược, không gửi gói tiếng nào)",
       bs.Session._audio_decide(f_no) == (False, ""), bs.Session._audio_decide(f_no))
    f_pv, _ = fake_sess(want_audio=True, is_preview=True, phone={"android": "12"})
    ck("Ô xem trước (Preview) → không bao giờ bật tiếng",
       bs.Session._audio_decide(f_pv) == (False, ""))
    for av in ("8", "8.0", "9", "10"):
        f_old, _ = fake_sess(want_audio=True, a9=(av == "9"), phone={"android": av})
        ok_a, why_a = bs.Session._audio_decide(f_old)
        ck(f"Android {av} (< 11) → AUDIO_INFO off ('Máy Android <11...')", (not ok_a) and "<11" in why_a, (ok_a, why_a))
    for av in ("11", "12", "12L", "15"):
        f_ok, _ = fake_sess(want_audio=True, phone={"android": av})
        ck(f"Android {av} (≥ 11) + HELLO audio:1 → bật tiếng", bs.Session._audio_decide(f_ok) == (True, ""))
    bs.AUDIO_ON = False
    f_off, _ = fake_sess(want_audio=True, phone={"android": "12"})
    ok_o, why_o = bs.Session._audio_decide(f_off)
    ck("STREAM_AUDIO=0 → tắt tiếng có lý do", (not ok_o) and bool(why_o), (ok_o, why_o))
finally:
    bs.AUDIO_ON = old_ao

print("5. H1 — máy thật im tuyệt đối (mute_cmds · parse_mute_status · cloudphoned REAL_MUTE)")
cmds31 = rp.mute_cmds(31)
cmds26 = rp.mute_cmds(26)
cmds_nomus = rp.mute_cmds(31, mute_music=False)
all31 = "\n".join(cmds31)
ck("mute_cmds(31): đủ settings rung/âm + streams 1/2/5/8 (=0) & 0/4/10 (=1) + stream 3 có điều kiện scrcpy + appops VIBRATE ignore",
   len(cmds31) == 4 and all(k in all31 for k in (
       "haptic_feedback_enabled", "vibrate_when_ringing", "vibrate_on", "sound_effects_enabled",
       "lockscreen_sounds_enabled", "dtmf_tone", "cmd media_session volume", "for s in 1 2 5 8", "for s in 0 4 10",
       "com[.]genymobile[.]scrcpy[.]Server.*audio=true", "--stream 3 --set 0", "PLAY_AUDIO ignore", "appops set", "VIBRATE ignore"))
   and all(c.startswith("su -c '") for c in cmds31), cmds31)
ck("mute_cmds(26) Android 8 ưu tiên `media volume` có dự phòng `cmd media_session`",
   "media volume --stream $s --set 0" in cmds26[1] and "cmd media_session volume" in cmds26[1], cmds26[1])
ck("mute_cmds(31, mute_music=False) không đụng STREAM_MUSIC", len(cmds_nomus) == 3 and "--stream 3" not in "\n".join(cmds_nomus))

st_ok = rp.parse_mute_status(
    "haptic_feedback_enabled=0\nvibrate_when_ringing=0\nvibrate_on=0\nsound_effects_enabled=0\n"
    "lockscreen_sounds_enabled=0\ndtmf_tone=0\nstream_1=0\nstream_2=0\nstream_3=0\nstream_4=0\nstream_5=0\nstream_8=0\n"
    "vib_ignored=42\nvib_allowed=0\n"
)
ck("parse_mute_status: sạch toàn bộ → ok=True, vib_ignored=42",
   st_ok["ok"] and not st_ok["issues"] and st_ok["vib_ignored"] == 42 and st_ok["streams"][2] == 0, st_ok)

st_bad = rp.parse_mute_status(
    "haptic_feedback_enabled=1\nvibrate_on=0\nstream_2=5\nstream_5=0\nvib_ignored=10\nvib_allowed=2\n"
)
ck("parse_mute_status: còn rung / loa chuông > 0 / app VIBRATE allow → ok=False + đủ 3 vấn đề",
   (not st_bad["ok"]) and len(st_bad["issues"]) == 3, st_bad)

ck("parse_mute_status: trống → ok=False", not rp.parse_mute_status("")["ok"])
ck("cloudphoned.py: công tắc REAL_MUTE (mặc định 1), gọi mute khi giao máy + định kỳ 180s cho mọi máy đang cắm (trừ đang root)",
   'REAL_MUTE = REAL_ON and _f("REAL_MUTE", 1) > 0' in CPD
   and "REAL_MUTE_EVERY = 180" in CPD
   and 'REAL_MUTE and _rl.get("rooting") != sr' in CPD
   and 'real_devobj(sr).mute()' in CPD)

print("6. phát hành 05/12d (kế thừa 05/12c) + MUST + guard + tài liệu giao thức")
gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("bluestream BS_SUB 05/12d · số đời ≥ 2026120509 · dòng log khởi động",
   'BS_SUB = "06/12g"' in BSS and gen(BSS) >= 2026120509 and 'log("bản 05/12c: truyền âm thanh' in BSS and 'log("bản 05/12d: im loa máy chính' in BSS)
ck("sua-tat-ca VER 05/12d · số đời ≥ 2026120509 · FILES + MARK_RUN + ghi chú đầu file",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120509
   and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén"
   and "#        05/12c — Khoá âm thanh" in SUA)
ck("MUST bluestream có 'class ScrcpyAudio' — sua-tat-ca và .github/guard/check.py GIỐNG HỆT NHAU",
   "class ScrcpyAudio" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"])
   and all(m in BSS for m in sua.MUST["bluestream.py"]),
   (sua.MUST["bluestream.py"], grd.MUST["windows/bluestream.py"]))
ck("docs/STREAM-PROTOCOL.md có 0x1D AUDIO_CTL · 0x89 AUDIO_INFO · 0x8A AUDIO · HELLO audio",
   all(k in PROTO for k in ("0x1D", "AUDIO_CTL", "0x89", "AUDIO_INFO", "0x8A", "AUDIO", '"audio":1')))


print("8. duyệt của Claude (05/12c)")
inc, full = rp.mute_cmds(31, full=False)[-1], rp.mute_cmds(31, full=True)[-1]
ck("chặn rung: định kỳ chỉ xử lý gói MỚI (đánh dấu .cbvib, không xoá) · giao máy (full) làm lại hết",
   rp.VIB_DONE_F in inc and "grep -qx" in inc and "rm -f" not in inc and full.startswith("su -c 'rm -f " + rp.VIB_DONE_F) and "cmd appops set" in inc, (inc, full[:80]))
ck("prep + giao máy (cloudphoned real_prepare) gọi mute(full=True)",
   "muted = self.mute(full=True) if MUTE_ON else False" in rd("windows", "realphone.py") and "real_devobj(sr).mute(full=True)" in rd("cloudphoned.py"))
_i = BSS.index("    def _on_audio_info(self, gen, info):"); _body = BSS[_i:BSS.index("    def _on_audio_pkt", _i)]
ck("AUDIO_INFO không bị bỏ khi hình vừa bật lại bộ nén (không so self.gen — luồng tiếng độc lập với gen của hình)",
   "gen != self.gen" not in _body and "if self.closed: return" in _body, _body)


print("9. mức tiếng lúc bắt (đo CI audio-check: music 0 → câm · âm lượng riêng từng đường ra · mặc định ≈ −33 dB)")
def _vol_run(real, get_out):
    calls = []
    def fake_adb(serial, *a, **k):
        calls.append(" ".join(str(x) for x in a))
        return (0, get_out if "--get" in calls[-1] else "", "")
    old_adb, old_st = bs.adb, bs.SELFTEST
    bs.adb, bs.SELFTEST = fake_adb, False
    try:
        sa = bs.ScrcpyAudio("emulator-5554", None, None, real=real)
        sa._real_music_vol(True); up = list(calls); calls.clear()
        sa._real_music_vol(False); down = list(calls)
        return sa, up, down
    finally:
        bs.adb, bs.SELFTEST = old_adb, old_st
_sa, _up, _down = _vol_run(True, "volume is 0 in range [0..15]")
ck("máy thật: lúc bắt tiếng nâng đường bắt tiếng lên TỐI ĐA theo máy báo (0..15 → 15) · lúc dừng hạ về 0",
   any("--set 15" in c for c in _up) and any("--set 0" in c for c in _down) and _sa.vol_set == 15, (_up, _down))
_sa, _up, _down = _vol_run(True, "volume is 25 in range [0..25]")
ck("máy thật đã ở mức tối đa (0..25) → không đặt lại lúc bắt, nhưng VẪN hạ về 0 khi dừng",
   not any("--set" in c for c in _up) and any("--set 0" in c for c in _down), (_up, _down))
_sa, _up, _down = _vol_run(False, "volume is 5 in range [0..15]")
ck("cloud phone (MuMu, 05/12d): mức mặc định 5/15 → nâng lên 15 lúc bắt · cũng hạ về 0 khi dừng",
   any("--set 15" in c for c in _up) and any("--set 0" in c for c in _down), (_up, _down))
_sa, _up, _down = _vol_run(False, "lỗi lạ")
ck("máy không báo mức → dùng mức dự phòng AUDIO_VOL_TOP = 15", bs.AUDIO_VOL_TOP == 15 and any("--set 15" in c for c in _up), _up)
_sa = bs.ScrcpyAudio("emulator-5554", None, None, real=True, boost=False)
ck("boost=False (bài đo CI) → không đụng âm lượng", _sa.boost is False and "if SELFTEST or not self.boost: return" in BSS)
ck("attach: nâng mức cho MỌI máy bắt được tiếng (không chỉ máy thật)", "if self.boost and self.proc is not None:\n            self._real_music_vol(True)" in BSS.replace("\r\n", "\n"))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

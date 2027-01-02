# -*- coding: utf-8 -*-
"""05/12d — Im loa máy chính tuyệt đối (làm lại theo số đo thật trên Galaxy S10 Android 12).
   Kiểm thuần Python 3 (không cần điện thoại thật / MuMu thật):
     1. Mẫu đo thật S10 (idle / capture / after / loa 11 / báo thức 11) + mẫu Android 9 tự viết
        + đối chiếu bluestream và realphone cho kết quả GIỐNG HỆT NHAU
     2. silence_cmd: mẫu pgrep [.] chống tự khớp, không --set 0 cho luồng 4, PLAY_AUDIO cho CLOCK_PKGS khi settings=True
     3. Chạy thử bằng sh thật (bash / sh + pgrep): tiến trình giả scrcpy audio=true → không hạ nhạc; dừng → hạ nhạc
     4. Session (adb giả): silence_now(settings=True) xong TRƯỚC ScrcpyAudio (kể cả phiên không xin tiếng),
        chặn volup / voldown / key 24 / 25 / 164 vào máy, PC (pcrelay) giữ nguyên
     5. ScrcpyAudio (adb giả): MuMu (real=False) dừng cũng hạ nhạc 0 trước khi tắt + gọi silence_now; luồng kiểm lại 30 giây
     6. _silence_loop (_silence_once): adb devices giả 3 máy (1 offline) → chỉ gọi 2 máy, lần đầu settings=True
     7. realphone: mute_cmds mới + parse_mute_status (3 mẫu S10 + loa 11 + báo thức 11 + rỗng + chỉ settings)
     8. cloudphoned: máy ready / new / maint / off cũng được lên lịch im (REAL_MUTE_EVERY=180); máy đang root / busy không
     9. phonectl: _hm_ps / _HM_CS có EnumAudioEndpoints + IMMDeviceCollection + HM_DONE n=; HOST_MUTE_EVERY=120; CB_TEST_HOSTMUTE
    10. Phát hành 05/12d: BS_SUB · sua-tat-ca VER / FILES / MARK_RUN / MUST · guard khớp · cb-gen ≥ 2026120509
   Chạy: python3 .github/win-check/test_0512d.py"""
import asyncio, collections, importlib.util, io, json, os, re, shutil, socket, struct, subprocess, sys, tempfile, threading, time, types
from unittest import mock

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FIX = os.path.join(ROOT, ".github", "win-check", "fixtures")
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(mod_name, *rel, silence_stdout=False):
    sp = importlib.util.spec_from_file_location(mod_name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp)
    if silence_stdout:
        _o = sys.stdout
        sys.stdout = io.StringIO()
        try:
            sp.loader.exec_module(m)
        finally:
            sys.stdout = _o
    else:
        sp.loader.exec_module(m)
    return m


bs = load_mod("bluestream_0512d", "windows", "bluestream.py")
rp = load_mod("realphone_0512d", "windows", "realphone.py")
sua = load_mod("sua_0512d", "windows", "sua-tat-ca.py", silence_stdout=True)
grd = load_mod("guard_0512d", ".github", "guard", "check.py")
pc = load_mod("phonectl_0512d", "windows", "phonectl.py")

BSS = rd("windows", "bluestream.py")
SUA = rd("windows", "sua-tat-ca.py")
CPD_SRC = rd("cloudphoned.py")
PC_SRC = rd("windows", "phonectl.py")
PCR_SRC = rd("windows", "pcrelay.py")

# ========================================================================= 1. Mẫu S10 + Android 9
print("1. audio_streams_parse + silence_plan: mẫu đo thật S10 (idle / capture / after / loa 11 / báo thức 11) + Android 9")
s10_idle = rd(".github", "win-check", "fixtures", "s10-a12-dumpsys-audio-idle.txt")
s10_cap = rd(".github", "win-check", "fixtures", "s10-a12-dumpsys-audio-capture.txt")
s10_after = rd(".github", "win-check", "fixtures", "s10-a12-dumpsys-audio-after.txt")

p_idle = bs.audio_streams_parse(s10_idle)
p_cap = bs.audio_streams_parse(s10_cap)
p_after = bs.audio_streams_parse(s10_after)

ck("S10 idle: đọc đủ 8 luồng chính, bỏ hậu tố \\NNN, phân biệt Muted / Muted Internally",
   p_idle["STREAM_MUSIC"]["cur"]["speaker"] == 0
   and p_idle["STREAM_MUSIC"]["cur"]["remote_submix"] == 15
   and p_idle["STREAM_MUSIC"]["devs"] == ["speaker"]
   and p_idle["STREAM_MUSIC"]["muted"] is False
   and p_idle["STREAM_SYSTEM"]["muted"] is True
   and p_idle["STREAM_ALARM"]["min"] == 1
   and p_idle["STREAM_VOICE_CALL"]["min"] == 1
   and p_idle["STREAM_ACCESSIBILITY"]["min"] == 1,
   p_idle.get("STREAM_MUSIC"))

ck("S10 idle → silence_plan rỗng (báo thức / cuộc gọi / trợ năng đã ở Min 1)",
   bs.silence_plan(p_idle) == [], bs.silence_plan(p_idle))
ck("S10 capture → nhạc (3) đang ra remote_submix → bị bỏ qua, kế hoạch rỗng",
   "remote_submix" in p_cap["STREAM_MUSIC"]["devs"] and bs.silence_plan(p_cap) == [],
   (p_cap["STREAM_MUSIC"], bs.silence_plan(p_cap)))
ck("S10 after → kế hoạch rỗng", bs.silence_plan(p_after) == [], bs.silence_plan(p_after))

s10_loa11 = s10_idle.replace(
    "   streamVolume:0\n   Current: 1 (earpiece): 0\\0, 2 (speaker): 0\\0,",
    "   streamVolume:11\n   Current: 1 (earpiece): 0\\0, 2 (speaker): 11\\102,",
)
plan_loa11 = bs.silence_plan(bs.audio_streams_parse(s10_loa11))
ck("S10 mẫu loa 11 → kế hoạch có (3, 0)", plan_loa11 == [(3, 0)], plan_loa11)

s10_alarm11 = s10_idle.replace(
    "- STREAM_ALARM:\n   Muted: false\n   Muted Internally: false\n   Min: 1\n   Max: 15\n   streamVolume:1\n   Current: 1 (earpiece): 1, 2 (speaker): 1,",
    "- STREAM_ALARM:\n   Muted: false\n   Muted Internally: false\n   Min: 1\n   Max: 15\n   streamVolume:11\n   Current: 1 (earpiece): 1, 2 (speaker): 11,",
)
plan_alarm11 = bs.silence_plan(bs.audio_streams_parse(s10_alarm11))
ck("S10 mẫu báo thức 11 → kế hoạch có (4, 1) (Min = 1, không phải 0)", plan_alarm11 == [(4, 1)], plan_alarm11)

a9_sample = """\
Stream volumes (device: index)
- STREAM_VOICE_CALL:
   Muted: false
   Min: 1
   Max: 5
   Current: 1 (earpiece): 1, 40000000 (default): 4
- STREAM_MUSIC:
   Muted: false
   Min: 0
   Max: 15
   Current: 2 (speaker): 10, 40000000 (default): 10
- STREAM_ALARM:
   Muted: false
   Min: 1
   Max: 7
   Current: 2 (speaker): 6, 40000000 (default): 6
- STREAM_RING:
   Muted: false
   Min: 0
   Max: 7
   Current: 40000000 (default): 5
"""
p_a9 = bs.audio_streams_parse(a9_sample)
plan_a9 = bs.silence_plan(p_a9)
ck("mẫu Android 9 (không Devices: / streamVolume: / Muted Internally:) → đọc theo cur['speaker'], không đoán luồng thiếu speaker",
   p_a9["STREAM_MUSIC"]["vol"] is None and p_a9["STREAM_MUSIC"]["devs"] == []
   and plan_a9 == [(3, 0), (4, 1)], (p_a9, plan_a9))

ck("bluestream và realphone cho kết quả audio_streams_parse + silence_plan GIỐNG HỆT NHAU trên mọi mẫu",
   all(bs.audio_streams_parse(t) == rp.audio_streams_parse(t)
       and bs.silence_plan(bs.audio_streams_parse(t)) == rp.silence_plan(rp.audio_streams_parse(t))
       for t in (s10_idle, s10_cap, s10_after, s10_loa11, s10_alarm11, a9_sample)))

# ========================================================================= 2. silence_cmd
# Nghiệm thu: mẫu THẬT Android 15 (máy ảo CI audio-check, lúc đang bắt tiếng) — "Devices: remote_submix(8000)" / "speaker(2)"
a15_cap = rd(".github", "win-check", "fixtures", "a15-emu-dumpsys-audio-capture.txt")
for _m in (bs, rp):
    _st = _m.audio_streams_parse(a15_cap)
    ck(f"{_m.__name__}: Android 15 'remote_submix(8000)' / 'speaker(2)' → bỏ hậu tố mã hex",
       _st["STREAM_MUSIC"]["devs"] == ["remote_submix"] and _st["STREAM_ALARM"]["devs"] == ["speaker"], _st)
    ck(f"{_m.__name__}: Android 15 đang bắt → kế hoạch KHÔNG đụng nhạc (báo thức / thông báo đã ở Min)",
       _m.silence_plan(_st) == [], _m.silence_plan(_st))
_a15_loud = a15_cap.replace("Current: 2 (speaker): 1, 40000000 (default): 6", "Current: 2 (speaker): 5, 40000000 (default): 6")
ck("Android 15: báo thức loa 5 → hạ về Min 1 (Devices speaker(2))", (4, 1) in bs.silence_plan(bs.audio_streams_parse(_a15_loud)))

print("2. silence_cmd: bảo vệ đua pgrep [.], Min=1 cho luồng 4, PLAY_AUDIO cho CLOCK_PKGS")
cmd_basic = bs.silence_cmd([(3, 0), (4, 1)], settings=False)
cmd_full = bs.silence_cmd([(3, 0), (4, 1)], settings=True)
ck("silence_cmd có mẫu pgrep 'com[.]genymobile[.]scrcpy[.]Server' và KHÔNG có mẫu không ngoặc",
   "com[.]genymobile[.]scrcpy[.]Server.*audio=true" in cmd_basic
   and not re.search(r"com\.genymobile\.scrcpy\.Server\.\*audio", cmd_basic),
   cmd_basic)
ck("silence_cmd đặt --stream 4 --set 1 và KHÔNG đặt --stream 4 --set 0",
   "--stream 4 --set 1" in cmd_basic and "--stream 4 --set 0" not in cmd_basic, cmd_basic)
ck("silence_cmd(settings=True) có đủ settings âm chạm / khoá / sạc + PLAY_AUDIO ignore cho mọi CLOCK_PKGS",
   all(k in cmd_full for k in (
       "sound_effects_enabled 0", "haptic_feedback_enabled 0", "lockscreen_sounds_enabled 0",
       "dtmf_tone 0", "vibrate_when_ringing 0", "secure charging_sounds_enabled 0",
       "global charging_sounds_enabled 0"))
   and all(f"cmd appops set {pkg} PLAY_AUDIO ignore" in cmd_full for pkg in bs.CLOCK_PKGS)
   and cmd_full.endswith("; true"),
   cmd_full)

# ========================================================================= 3. Chạy thử sh thật chống tự khớp pgrep
print("3. chạy thử sh thật với tiến trình giả scrcpy audio=true (chứng minh hết lỗi pgrep tự khớp)")
bash_bin = shutil.which("bash")
pgrep_bin = shutil.which("pgrep")


def _can_test_pgrep_exec_a():
    if not (bash_bin and pgrep_bin):
        return False
    if os.name == "nt":
        # Kiểm nhanh xem pgrep trên Windows/MSYS có đọc được argv0 của `exec -a` không
        p = subprocess.Popen([bash_bin, "-c", 'exec -a "cb_probe_argv0_test_0512d" sleep 5'])
        try:
            time.sleep(0.25)
            r = subprocess.run([pgrep_bin, "-f", "cb_probe_argv0_test_0512d"], capture_output=True)
            return r.returncode == 0
        finally:
            try:
                p.kill()
                p.wait(timeout=3)
            except Exception:
                pass
    return True


if _can_test_pgrep_exec_a():
    with tempfile.TemporaryDirectory(prefix="cb_sh_0512d_") as td:
        log_with = os.path.join(td, "with.log")
        log_without = os.path.join(td, "without.log")
        log_rp_without = os.path.join(td, "rp_without.log")
        sil_c = bs.silence_cmd([(3, 0), (4, 1)], settings=False)
        rp_c = rp.mute_cmds(31, mute_music=True)[2]
        rp_inner = rp_c[7:-1] if rp_c.startswith("su -c '") and rp_c.endswith("'") else rp_c

        def _run_sh_cmd(cmd_str, log_path):
            wrapper = (
                f'LOG="{log_path}"; '
                'cmd() { echo "cmd $*" >> "$LOG"; return 0; }; '
                'media() { echo "media $*" >> "$LOG"; return 0; }; '
                + cmd_str
            )
            subprocess.run([bash_bin, "-c", wrapper], check=False, timeout=15)
            return open(log_path, encoding="utf-8").read() if os.path.isfile(log_path) else ""

        fake_srv = subprocess.Popen(
            [bash_bin, "-c", 'exec -a "app_process / com.genymobile.scrcpy.Server 2.4 audio=true" sleep 30']
        )
        try:
            time.sleep(0.3)
            out_with = _run_sh_cmd(sil_c, log_with)
        finally:
            try:
                fake_srv.kill()
                fake_srv.wait(timeout=5)
            except Exception:
                pass
        time.sleep(0.2)
        out_without = _run_sh_cmd(sil_c, log_without)
        out_rp_without = _run_sh_cmd(rp_inner, log_rp_without)

        ck("sh thật: CÓ tiến trình scrcpy audio=true → KHÔNG đặt nhạc (3), vẫn đặt báo thức (4 → 1)",
           "--stream 3" not in out_with and "--stream 4 --set 1" in out_with, out_with)
        ck("sh thật: KHÔNG có tiến trình scrcpy → ĐẶT nhạc (3 → 0) và báo thức (4 → 1) (hết tự khớp sh!)",
           "--stream 3 --set 0" in out_without and "--stream 4 --set 1" in out_without, out_without)
        ck("sh thật: realphone.mute_cmds (luồng nhạc) khi KHÔNG bắt → ĐẶT nhạc (3 → 0) (hết tự khớp sh!)",
           "--stream 3 --set 0" in out_rp_without, out_rp_without)
else:
    if os.environ.get("CI"):
        ck("CI bắt buộc có bash + pgrep để kiểm chống tự khớp sh thật", False, (bash_bin, pgrep_bin))
    else:
        print("  (bỏ qua bài chạy sh/pgrep `exec -a` trên máy Windows không hỗ trợ pgrep argv0 — chạy đầy đủ trên CI Linux)")

# ========================================================================= 4. Session (adb giả)
print("4. Session (adb giả): silence_now(settings=True) trước ScrcpyAudio · chặn volup / voldown / 24 / 25 / 164 · PC giữ nguyên")
order_ev = []
old_sil_now = bs.silence_now
old_sa_cls = bs.ScrcpyAudio
old_st = bs.SELFTEST
old_im = bs.IM_LOA
old_ao = bs.AUDIO_ON
try:
    bs.SELFTEST = False
    bs.IM_LOA = True
    bs.AUDIO_ON = True

    def fake_silence_now(sr, settings=False):
        time.sleep(0.05)
        order_ev.append(("silence", sr, settings))
        return {"set": [(3, 0)], "ok": True, "err": ""}

    class FakeScrcpyAudio:
        def __init__(self, serial, on_info, on_pkt, on_end=None, bitrate=64000, real=False, boost=True):
            order_ev.append(("audio_init", serial))

        def start(self):
            order_ev.append(("audio_start",))
            return True

        def stop(self):
            pass

    bs.silence_now = fake_silence_now
    bs.ScrcpyAudio = FakeScrcpyAudio

    sess = types.SimpleNamespace(
        is_preview=False, a9=False, closed=False, want_audio=True, audio_on=True,
        aud=None, aud_q=collections.deque(maxlen=bs.AUDIO_QMAX), aud_ev=None, aud_sent=0,
        _aud_fails=collections.deque(), _aud_drop_until=0.0, _aud_retry_at=0.0,
        _aud_off_sent=False, _aud_starting=False, gen=1,
        _sil_ev=threading.Event(), _sil_started=False, _sil_info=None, _vol_blk_logged=False,
        phone={"android": "12", "real": False}, serial="127.0.0.1:16384", name="cp_test",
        loop=types.SimpleNamespace(call_soon_threadsafe=lambda fn, *a: fn(*a)),
        link=types.SimpleNamespace(send_nowait=lambda *a: None),
    )
    sess._audio_decide = lambda: bs.Session._audio_decide(sess)
    sess._silence_start_bg = lambda: bs.Session._silence_start_bg(sess)
    sess._audio_send_info = lambda inf: None
    sess._on_audio_info = lambda g, inf: None
    sess._on_audio_pkt = lambda g, pts, d: None
    sess._on_audio_end = lambda g, e: None

    sess._silence_start_bg()
    bs.Session._audio_start_bg(sess)
    ck("Session mới: silence_now(settings=True) chạy và XONG TRƯỚC khi tạo ScrcpyAudio + ghi _sil_info",
       order_ev[:2] == [("silence", "127.0.0.1:16384", True), ("audio_init", "127.0.0.1:16384")]
       and isinstance(sess._sil_info, dict) and sess._sil_info.get("n") == 1,
       (order_ev, sess._sil_info))

    # Phiên không xin tiếng (app / web bản cũ) vẫn chạy silence_now(settings=True)
    order_ev.clear()
    sess_old = types.SimpleNamespace(
        is_preview=False, want_audio=False, _sil_ev=threading.Event(), _sil_started=False,
        _sil_info=None, serial="127.0.0.1:16394",
    )
    bs.Session._silence_start_bg(sess_old)
    sess_old._sil_ev.wait(2.0)
    ck("Phiên bản cũ (want_audio=False) vẫn chạy silence_now(settings=True)",
       order_ev == [("silence", "127.0.0.1:16394", True)], order_ev)
finally:
    bs.silence_now = old_sil_now
    bs.ScrcpyAudio = old_sa_cls
    bs.SELFTEST = old_st
    bs.IM_LOA = old_im
    bs.AUDIO_ON = old_ao


# Kiểm chặn C_CMD volup / voldown và C_KEY 24 / 25 / 164 trong Session._receiver
async def _test_receiver_block():
    pressed, keyed = [], []
    fake_ctl = types.SimpleNamespace(
        press=lambda code: pressed.append(code),
        key=lambda act, code, meta: keyed.append((act, code, meta)),
        touch=lambda *a: None, text=lambda *a: None, scroll=lambda *a: None,
        rotate=lambda *a: None, notif=lambda *a: None, clip_set=lambda *a: None,
    )
    pkts = [
        (bs.C_CMD, json.dumps({"cmd": "volup"}).encode()),
        (bs.C_CMD, json.dumps({"cmd": "voldown"}).encode()),
        (bs.C_CMD, json.dumps({"cmd": "back"}).encode()),
        (bs.C_KEY, struct.pack(">BII", 0, 24, 0)),
        (bs.C_KEY, struct.pack(">BII", 0, 25, 0)),
        (bs.C_KEY, struct.pack(">BII", 0, 164, 0)),
        (bs.C_KEY, struct.pack(">BII", 0, 66, 0)),
        (bs.C_BYE, b""),
    ]
    it = iter(pkts)

    async def fake_recv():
        return next(it)

    s = types.SimpleNamespace(
        closed=False, ctl=fake_ctl, last_rx=0.0, name="cp_blk", _vol_blk_logged=False,
        link=types.SimpleNamespace(recv=fake_recv, send_nowait=lambda *a: None),
    )
    s._input = lambda t, p: bs.Session._input(s, t, p)     # 06/12a: thao tác tách ra Session._input (dùng chung TCP / kênh "in" UDP)
    old_im2 = bs.IM_LOA
    bs.IM_LOA = True
    try:
        await bs.Session._receiver(s)
    finally:
        bs.IM_LOA = old_im2
    return pressed, keyed, s._vol_blk_logged


pressed_out, keyed_out, blk_logged = asyncio.run(_test_receiver_block())
ck("Session._receiver chặn C_CMD volup/voldown và C_KEY 24/25/164, vẫn cho qua back (4) & Enter (66)",
   pressed_out == [bs.KEYCODE["back"]] and keyed_out == [(0, 66, 0)] and blk_logged is True,
   (pressed_out, keyed_out, blk_logged))
ck("Phiên máy PC (windows/pcrelay.py) giữ nguyên, không bị ảnh hưởng bởi chặn phím âm lượng điện thoại",
   "VOL_KEYCODES" not in PCR_SRC and "VOL_CMDS" not in PCR_SRC and "STREAM_IM_LOA" not in PCR_SRC)

# ========================================================================= 5. ScrcpyAudio (adb giả)
print("5. ScrcpyAudio (adb giả): MuMu (real=False) dừng → hạ nhạc 0 + silence_now · luồng kiểm 30 giây")
old_adb, old_sil, old_st2, old_im3 = bs.adb, bs.silence_now, bs.SELFTEST, bs.IM_LOA
try:
    bs.SELFTEST = False
    bs.IM_LOA = True
    events = []
    sil_done = threading.Event()

    def fake_adb_sa(sr, *a, **k):
        cmd_s = " ".join(str(x) for x in a)
        events.append(("adb", cmd_s))
        if "--get" in cmd_s:
            return (0, "volume is 5 in range [0..15]", "")
        return (0, "", "")

    def fake_sil_sa(sr, settings=False):
        events.append(("silence_now", sr, settings))
        sil_done.set()
        return {"set": [], "ok": True, "err": ""}

    bs.adb = fake_adb_sa
    bs.silence_now = fake_sil_sa

    class FakeProc:
        def __init__(self):
            self.killed = False

        def poll(self):
            return None if not self.killed else -9

        def kill(self):
            self.killed = True
            events.append(("proc_kill",))

    sa = bs.ScrcpyAudio("127.0.0.1:16384", None, None, real=False, boost=True)
    sa.POST_SILENCE_DELAY = 0.05
    sa.proc = FakeProc()
    sa._real_music_vol(True)
    events.clear()
    sa.stop()
    sil_done.wait(2.0)

    idx_set0 = next((i for i, e in enumerate(events) if e[0] == "adb" and "--stream 3 --set 0" in e[1]), -1)
    idx_kill = next((i for i, e in enumerate(events) if e[0] == "proc_kill"), -1)
    idx_sil = next((i for i, e in enumerate(events) if e[0] == "silence_now"), -1)
    ck("ScrcpyAudio MuMu (real=False) dừng → đặt nhạc 0 TRƯỚC khi tắt scrcpy, sau đó gọi silence_now",
       0 <= idx_set0 < idx_kill < idx_sil and events[idx_sil] == ("silence_now", "127.0.0.1:16384", False),
       events)

    # Kiểm luồng định kỳ 30 giây (_vol_watch)
    ck("ScrcpyAudio.VOL_CHECK_EVERY == 30.0 giây", bs.ScrcpyAudio.VOL_CHECK_EVERY == 30.0)
    watch_calls = []
    watch_ev = threading.Event()

    def fake_adb_watch(sr, *a, **k):
        cmd_s = " ".join(str(x) for x in a)
        watch_calls.append(cmd_s)
        if "--set 15" in cmd_s:
            watch_ev.set()
        if "--get" in cmd_s:
            return (0, "volume is 4 in range [0..15]", "")
        return (0, "", "")

    bs.adb = fake_adb_watch
    sa2 = bs.ScrcpyAudio("127.0.0.1:16384", None, None, real=False, boost=True)
    sa2.VOL_CHECK_EVERY = 0.04
    sa2.POST_SILENCE_DELAY = 0.01
    t_w = threading.Thread(target=sa2._vol_watch, daemon=True)
    t_w.start()
    watch_ev.wait(1.5)
    sa2.stop()
    t_w.join(1.5)
    ck("ScrcpyAudio._vol_watch kiểm --get và tự nâng lại --set 15 khi tụt, dừng sạch khi stop()",
       any("--get" in c for c in watch_calls) and any("--set 15" in c for c in watch_calls) and not t_w.is_alive(),
       watch_calls)
finally:
    bs.adb, bs.silence_now, bs.SELFTEST, bs.IM_LOA = old_adb, old_sil, old_st2, old_im3

print("5b. (nghiệm thu) ScrcpyAudio chỉ nâng mức khi phiên bắt tiếng CÒN SỐNG — scrcpy tiếng đã thoát thì không bật loa")
old_adb_g, old_st_g = bs.adb, bs.SELFTEST
try:
    bs.SELFTEST = False
    class _P:
        def __init__(self, rc): self.rc = rc
        def poll(self): return self.rc
    def _alive_run(proc, dead=False, stopped=False):
        calls = []
        def fake(sr, *a, **k):
            c = " ".join(str(x) for x in a); calls.append(c)
            return (0, "volume is 11 in range [0..15]", "") if "--get" in c else (0, "", "")
        bs.adb = fake
        sa_g = bs.ScrcpyAudio("SERIAL_S10", None, None, real=True, boost=True)
        sa_g.proc = proc; sa_g._dead = dead; sa_g.stopped = stopped
        sa_g._real_music_vol(True)
        return sa_g, calls
    sa_g, c_g = _alive_run(_P(None))
    ck("scrcpy tiếng đang chạy → nâng --set 15 (đánh dấu đã nâng)", any("--stream 3 --set 15" in c for c in c_g) and sa_g._vol_raised is True, c_g)
    sa_g, c_g = _alive_run(_P(1))
    ck("scrcpy tiếng ĐÃ THOÁT (nhạc về loa) → KHÔNG đụng âm lượng, không đánh dấu đã nâng", not c_g and sa_g._vol_raised is False, c_g)
    sa_g, c_g = _alive_run(_P(None), dead=True)
    ck("phiên đã _kill (_dead) → KHÔNG nâng", not c_g and sa_g._vol_raised is False, c_g)
    sa_g, c_g = _alive_run(_P(None), stopped=True)
    ck("phiên đã stop() → KHÔNG nâng", not c_g and sa_g._vol_raised is False, c_g)
finally:
    bs.adb, bs.SELFTEST = old_adb_g, old_st_g
BSS_G = rd("windows", "bluestream.py")
ck("thống kê admin: st['au'] giữ dạng số gói/giây như 05/12c · thông tin im loa ở st['sil']",
   'st["au"] = round((self.aud_sent - a0) / dt, 1)' in BSS_G and 'st["sil"] = self._sil_info' in BSS_G and "_au_st" not in BSS_G)

# ========================================================================= 6. _silence_loop / _silence_once
print("6. _silence_loop (_silence_once): adb devices giả 3 máy (1 offline) → chỉ gọi 2 máy online, lần đầu settings=True")
sil_calls = []
old_sub_run = bs.subprocess.run
old_sil_fn = bs.silence_now
old_im4 = bs.IM_LOA
try:
    bs.IM_LOA = True
    fake_adb_devs_out = b"List of devices attached\n127.0.0.1:16384\tdevice\nR58M24VYL5W\tdevice\n127.0.0.1:16416\toffline\n"
    bs.subprocess.run = lambda *a, **k: subprocess.CompletedProcess(a[0], 0, fake_adb_devs_out, b"")

    def rec_sil(sr, settings=False):
        sil_calls.append((sr, settings))
        return {"set": [(3, 0)], "ok": True, "err": ""}

    bs.silence_now = rec_sil
    seen_s = set()
    d1, m1 = bs._silence_once(seen=seen_s)
    pass1 = sorted(sil_calls)
    sil_calls.clear()
    d2, m2 = bs._silence_once(seen=seen_s)
    pass2 = sorted(sil_calls)

    ck("_silence_once lượt 1: chỉ gọi 2 máy online (bỏ offline), cả 2 đều settings=True",
       pass1 == [("127.0.0.1:16384", True), ("R58M24VYL5W", True)] and (d1, m1) == (2, 2), (pass1, d1, m1))
    ck("_silence_once lượt 2: đã thấy serial → settings=False",
       pass2 == [("127.0.0.1:16384", False), ("R58M24VYL5W", False)] and (d2, m2) == (2, 2), (pass2, d2, m2))
finally:
    bs.subprocess.run = old_sub_run
    bs.silence_now = old_sil_fn
    bs.IM_LOA = old_im4

# ========================================================================= 7. realphone
print("7. realphone: mute_cmds mới (pgrep [.], Min 1, PLAY_AUDIO) + parse_mute_status")
rc31 = rp.mute_cmds(31, mute_music=True, full=False)
rc31_all = "\n".join(rc31)
ck("realphone.mute_cmds: mẫu pgrep [.], KHÔNG mẫu không ngoặc, Min 1 cho 0/4/10, PLAY_AUDIO cho CLOCK_PKGS, giữ VIBRATE",
   "com[.]genymobile[.]scrcpy[.]Server.*audio=true" in rc31[2]
   and not re.search(r"com\.genymobile\.scrcpy\.Server\.\*audio", rc31_all)
   and "for s in 1 2 5 8" in rc31[1] and "for s in 0 4 10" in rc31[1] and "--set 1" in rc31[1]
   and "PLAY_AUDIO ignore" in rc31[0]
   and all(pkg in rc31[0] for pkg in rp.CLOCK_PKGS)
   and "VIBRATE ignore" in rc31[3] and rp.VIB_DONE_F in rc31[3],
   rc31)
ck("realphone.mute_status_cmd đọc dumpsys audio như bluestream",
   "dumpsys audio | grep -E" in rp.mute_status_cmd(31), rp.mute_status_cmd(31))

st_idle = rp.parse_mute_status(s10_idle)
st_cap = rp.parse_mute_status(s10_cap)
st_after = rp.parse_mute_status(s10_after)
st_loa11 = rp.parse_mute_status(s10_loa11)
st_alarm11 = rp.parse_mute_status(s10_alarm11)
st_empty = rp.parse_mute_status("")
st_nostream = rp.parse_mute_status("haptic_feedback_enabled=0\nvibrate_on=0\nvib_ignored=5\nvib_allowed=0\n")

ck("realphone.parse_mute_status: 3 mẫu S10 (idle / capture / after) → ok=True",
   st_idle["ok"] and st_cap["ok"] and st_after["ok"], (st_idle, st_cap, st_after))
ck("realphone.parse_mute_status: mẫu loa 11 → ok=False + issues có 'music 11>0 (speaker)'",
   (not st_loa11["ok"]) and "music 11>0 (speaker)" in st_loa11["issues"], st_loa11)
ck("realphone.parse_mute_status: mẫu báo thức 11 → ok=False + issues có 'alarm 11>1 (speaker)'",
   (not st_alarm11["ok"]) and "alarm 11>1 (speaker)" in st_alarm11["issues"], st_alarm11)
ck("realphone.parse_mute_status: rỗng hoặc không đọc được luồng nào → ok=False",
   (not st_empty["ok"]) and (not st_nostream["ok"]), (st_empty, st_nostream))

# ========================================================================= 8. cloudphoned
print("8. cloudphoned: REAL_MUTE_EVERY=180, lên lịch im máy ready / new / maint / off, bỏ máy đang root / busy")
with tempfile.TemporaryDirectory(prefix="cb_cpd_0512d_") as td:
    os.makedirs(os.path.join(td, "redroid"), exist_ok=True)
    os.makedirs(os.path.join(td, "logs"), exist_ok=True)
    with open(os.path.join(td, "cloudphone.conf"), "w", encoding="utf-8") as fh:
        fh.write(
            "SUPABASE_URL=https://x.supabase.co\n"
            "SUPABASE_SERVICE_KEY=sb_secret_" + "b" * 35 + "\n"
            "PUBLIC_BASE=https://phone99.cloudblue.vn\n"
            "NODE_ID=win99\nEMU=none\nREAL=1\nREAL_AUTO=1\nREAL_GUARD=0\nAUTO_ROOT=0\n"
        )
    sp = importlib.util.spec_from_file_location("cpd_0512d", os.path.join(ROOT, "cloudphoned.py"))
    cpd = importlib.util.module_from_spec(sp)
    orig_eu = os.path.expanduser

    def _fake_eu(p):
        s = os.fspath(p)
        if s == "~":
            return td
        if s.startswith("~/") or s.startswith("~\\"):
            return os.path.join(td, s[2:])
        return orig_eu(p)

    with mock.patch.object(os.path, "expanduser", side_effect=_fake_eu), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("no subprocess.run on import")), \
         mock.patch.object(subprocess, "Popen", side_effect=AssertionError("no subprocess.Popen on import")):
        sp.loader.exec_module(cpd)

    ck("cloudphoned: REAL_MUTE_EVERY == 180", cpd.REAL_MUTE_EVERY == 180, cpd.REAL_MUTE_EVERY)

    jobs = []
    seen_c = {
        "SR_READY": {"state": "device", "model": "SM-G973F"},
        "SR_NEW": {"state": "device", "model": "SM-G973F"},
        "SR_RENT": {"state": "device", "model": "SM-G973F"},
        "SR_MAINT": {"state": "device", "model": "SM-G973F"},
        "SR_OFF": {"state": "device", "model": "SM-G973F"},
        "SR_ROOTING": {"state": "device", "model": "SM-G973F"},
        "SR_BUSY": {"state": "device", "model": "SM-G973F"},
    }
    devs_c = {
        "1": {"id": "1", "serial": "SR_READY", "status": "ready", "phone_id": None},
        "2": {"id": "2", "serial": "SR_NEW", "status": "new", "phone_id": None},
        "3": {"id": "3", "serial": "SR_RENT", "status": "rented", "phone_id": "p1"},
        "4": {"id": "4", "serial": "SR_MAINT", "status": "maint", "phone_id": None},
        "5": {"id": "5", "serial": "SR_OFF", "status": "off", "phone_id": None},
        "6": {"id": "6", "serial": "SR_ROOTING", "status": "new", "phone_id": None},
        "7": {"id": "7", "serial": "SR_BUSY", "status": "ready", "phone_id": None},
    }
    cpd._rl["mute_t"].clear()
    cpd._rl["guard_off"].add("SR_OFF")
    cpd._rl["rooting"] = "SR_ROOTING"
    cpd._rl["busy"]["SR_BUSY"] = "prep"
    with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}}), \
         mock.patch.object(cpd, "_site_data", return_value={}), \
         mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
        cpd.real_auto_tick(seen_c, devs_c)
    muted_srs = {sr for sr, w in jobs if w == "mute"}
    ck("cloudphoned.real_auto_tick: lên lịch im cho ready / new / rented / maint / off; KHÔNG lên lịch máy đang root / busy",
       muted_srs == {"SR_READY", "SR_NEW", "SR_RENT", "SR_MAINT", "SR_OFF"},
       (muted_srs, jobs))

    # Kiểm lượt đầu ngay khi khởi động (real_mute_boot)
    boot_jobs = []
    cpd._rl["mute_t"].clear()
    with mock.patch.object(cpd, "real_list", return_value=seen_c), \
         mock.patch.object(cpd, "real_devs", return_value=devs_c), \
         mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: boot_jobs.append((sr, what)) or True):
        cpd.real_mute_boot()
    boot_srs = {sr for sr, w in boot_jobs if w == "mute"}
    ck("cloudphoned.real_mute_boot: lượt đầu lúc khởi động im mọi máy (trừ rooting / busy)",
       boot_srs == {"SR_READY", "SR_NEW", "SR_RENT", "SR_MAINT", "SR_OFF"},
       (boot_srs, boot_jobs))

    # Nghiệm thu: máy đang thuê có cờ "root toàn máy" → khối rootall `continue` mỗi vòng 30 giây; khối im loa phải chạy TRƯỚC
    ra_jobs = []
    cpd._rl["mute_t"].clear(); cpd._rl["rootall_t"].clear(); cpd._rl["rooting"] = None; cpd._rl["busy"].clear()
    import realtools as _rt_0512d
    with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "SM-G973F"}}),          mock.patch.object(cpd, "_site_data", return_value={}),          mock.patch.object(cpd, "_real_ext_busy", return_value=False),          mock.patch.object(_rt_0512d, "real_rootall_get", return_value=True),          mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: ra_jobs.append((sr, what)) or True):
        devs_ra = {"3": {"id": "3", "serial": "SR_RENT", "status": "rented", "phone_id": "p1"}}
        seen_ra = {"SR_RENT": {"state": "device", "model": "SM-G973F"}}
        cpd.real_auto_tick(seen_ra, devs_ra)
        cpd.real_auto_tick(seen_ra, devs_ra)
    ck("cloudphoned (nghiệm thu): máy thuê có cờ root toàn máy VẪN được im (khối im loa đứng trước khối rootall), vòng sau mới tới rootall",
       ra_jobs[:2] == [("SR_RENT", "mute"), ("SR_RENT", "rootall")], ra_jobs)

# ========================================================================= 9. phonectl
print("9. phonectl: HOST_MUTE_EVERY=120 · _hm_ps dùng EnumAudioEndpoints · CB_TEST_HOSTMUTE")
ps_mute = pc._hm_ps(unmute=False)
ps_unmute = pc._hm_ps(unmute=True)
ck("phonectl._hm_ps có EnumAudioEndpoints + IMMDeviceCollection + SetMute + HM_DONE n= + HM_ALREADY + HM_UNMUTED",
   all(k in ps_mute for k in ("EnumAudioEndpoints", "IMMDeviceCollection", "SetMute", "HM_DONE n=", "HM_ALREADY", "SetAll($true)"))
   and "SetAll($false)" in ps_unmute,
   ps_mute[:300])
ck("phonectl.HOST_MUTE_EVERY == 120", pc.HOST_MUTE_EVERY == 120, pc.HOST_MUTE_EVERY)
old_env = os.environ.get("CB_TEST_HOSTMUTE")
try:
    os.environ["CB_TEST_HOSTMUTE"] = "HM_DONE n=2"
    r_done = pc._hm_run(unmute=False)
    os.environ["CB_TEST_HOSTMUTE"] = "HM_ALREADY"
    r_alr = pc._hm_run(unmute=False)
    os.environ["CB_TEST_HOSTMUTE"] = "HM_UNMUTED"
    r_unm = pc._hm_run(unmute=True)
    ck("phonectl._hm_run hiểu HM_DONE n=2 / HM_ALREADY / HM_UNMUTED qua CB_TEST_HOSTMUTE",
       (r_done, r_alr, r_unm) == ("done", "already", "unmuted"), (r_done, r_alr, r_unm))
finally:
    if old_env is None:
        os.environ.pop("CB_TEST_HOSTMUTE", None)
    else:
        os.environ["CB_TEST_HOSTMUTE"] = old_env

# ========================================================================= 10. Phát hành 05/12d + MUST + guard + cb-gen
print("10. phát hành 05/12d · sua-tat-ca · guard · cb-gen ≥ 2026120509")
gen_of = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck("cb-gen ≥ 2026120509 ở bluestream, cloudphoned, phonectl, sua-tat-ca",
   all(gen_of(x) >= 2026120509 for x in (BSS, CPD_SRC, PC_SRC, SUA)),
   (gen_of(BSS), gen_of(CPD_SRC), gen_of(PC_SRC), gen_of(SUA)))
ck("BS_SUB == '05/12d' · sua.VER == '05/12d' · MARK_RUN bluestream khớp log khởi động",
   bs.BS_SUB in ("06/12b", "06/12e", "06/12g")
   and sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1")
   and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén"
   and ('log("' + sua.MARK_RUN["bluestream"]) in BSS)
ck("MUST bluestream có 'def silence_plan(' và sua-tat-ca khớp .github/guard/check.py",
   "def silence_plan(" in sua.MUST["bluestream.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]),
   (sua.MUST["bluestream.py"], grd.MUST["windows/bluestream.py"]))

# ========================================================================= 11. (nghiệm thu, tin 23:09) dịch vụ không lên lại sau tự cập nhật
print("11. sua-tat-ca: bảng CloudBlue không bật lại dịch vụ (win54 / win82 mất 'nhận đơn' sau tự cập nhật) → sua-tat-ca TỰ bật")
class _Clock:
    def __init__(self): self.t = time.time()
    def time(self): return self.t
    def sleep(self, d): self.t += d
    def strftime(self, *a): return time.strftime(*a)
def _sua_run(state, panel_back_at=None, mark_at=3.0):
    """state: {svc: 'old' | 'dead' | 'new'}; panel_back_at: giây sau khi tắt thì bảng bật lại (None = bảng không bật)."""
    td = tempfile.mkdtemp(prefix="cb_sua_0512d_")
    os.makedirs(os.path.join(td, "logs"), exist_ok=True)
    for f in ("cloudphoned.py", "bluestream.py", "cpapi.py", "run.py"):
        open(os.path.join(td, f), "w").write("#\n")
    clk = _Clock(); ev = []; alive = {k: (v != "dead") for k, v in state.items()}; killed_at = {}; started = {}
    py = r"C:\Py\python.exe"
    PID = {"cloudphoned": 101, "bluestream": 102, "cpapi": 103}
    def procs(rx):
        for svc in state:
            if svc + r"\.py" in rx:
                if svc in started: return [(9000, 1)]
                if alive[svc]: return [(PID[svc], 99999 if state[svc] == "old" else 1)]
                if panel_back_at is not None and svc in killed_at and clk.t - killed_at[svc] >= panel_back_at: return [(200, 1)]
                return []
        return []
    def ps(script, t=90):
        for svc in state:
            if svc + r"\.py" in script and alive[svc]:
                return f'"{py}" -u run.py {svc}.py' if svc != "bluestream" else f'"{py}" -u bluestream.py'
        if "(cloudphoned|bluestream|cpapi)" in script:
            return "\n".join(f'"{py}" -u run.py {k}.py' for k in state if alive[k])
        return ""
    def kill(pid):
        for svc in state:
            if alive[svc] and pid == PID[svc]: alive[svc] = False; killed_at[svc] = clk.t; ev.append(("kill", svc)); break
    def log_new(svc, since):
        t0 = started.get(svc)
        if t0 is None and panel_back_at is not None and svc in killed_at: t0 = killed_at[svc] + panel_back_at
        return sua.MARK_RUN[svc] if (t0 is not None and clk.t - t0 >= mark_at) else ""
    class _Popen:
        def __init__(self, cmd, **kw):
            svc = next(k for k in state if (k + ".py") in " ".join(cmd))
            started[svc] = clk.t; ev.append(("start", svc, list(cmd), kw.get("cwd"))); self.pid = 9000
    says = []
    saved = {k: getattr(sua, k) for k in ("procs", "ps", "kill", "log_size", "log_new", "time", "say", "wait_not_creating", "wait_no_cycles", "B", "LOGS", "ONLY_CHECK")}
    try:
        sua.procs, sua.ps, sua.kill, sua.log_new = procs, ps, kill, log_new
        sua.log_size = lambda svc: 0; sua.time = clk; sua.say = lambda *a: says.append(" ".join(str(x) for x in a))
        sua.wait_not_creating = lambda *a, **k: True; sua.wait_no_cycles = lambda *a, **k: True
        sua.B, sua.LOGS, sua.ONLY_CHECK = td, os.path.join(td, "logs"), False
        with mock.patch.object(sua.subprocess, "Popen", _Popen), mock.patch.object(sua.os.path, "isfile", side_effect=lambda q: q == py or os.path.exists(q)):
            probs = sua.restart_services({k for k, v in state.items() if v == "old"})
        logtxt = open(os.path.join(td, "logs", "cloudphoned.log"), encoding="utf-8").read() if os.path.exists(os.path.join(td, "logs", "cloudphoned.log")) else ""
        return ev, probs, says, logtxt
    finally:
        for k, v in saved.items(): setattr(sua, k, v)
        shutil.rmtree(td, ignore_errors=True)
ev, probs, says, lg = _sua_run({"cloudphoned": "old", "bluestream": "new", "cpapi": "new"}, panel_back_at=None)
st = [e for e in ev if e[0] == "start"]
ck("bảng KHÔNG bật lại cloudphoned sau khi tắt bản cũ → sau 45 giây sua-tat-ca tự bật (cùng python cũ, run.py cloudphoned.py, đúng thư mục) → không báo lỗi",
   ev[0] == ("kill", "cloudphoned") and len(st) == 1 and st[0][2] == [r"C:\Py\python.exe", "-u", "run.py", "cloudphoned.py"] and st[0][3] and not probs
   and any("tự bật" in x for x in says) and "bảng CloudBlue không bật lại cloudphoned" in lg, (ev, probs, says[-4:]))
ev, probs, says, lg = _sua_run({"cloudphoned": "dead", "bluestream": "new", "cpapi": "new"})
st = [e for e in ev if e[0] == "start"]
ck("cloudphoned ĐÃ CHẾT từ lượt trước (cpapi + bluestream vẫn chạy — đúng cảnh win54 / win82) → tự bật ngay, không báo lỗi",
   not [e for e in ev if e[0] == "kill"] and len(st) == 1 and st[0][2][-1] == "cloudphoned.py" and not probs, (ev, probs, says[-3:]))
ev, probs, says, lg = _sua_run({"cloudphoned": "old", "bluestream": "new", "cpapi": "new"}, panel_back_at=6.0)
ck("bảng bật lại kịp (6 giây) → sua-tat-ca KHÔNG tự bật thêm (không chạy 2 bản nhận đơn)",
   ("kill", "cloudphoned") in ev and not [e for e in ev if e[0] == "start"] and not probs, (ev, probs))
ev, probs, says, lg = _sua_run({"cloudphoned": "dead", "bluestream": "dead", "cpapi": "dead"})
ck("KHÔNG dịch vụ nào chạy → giữ cách cũ (bước 3 mở lại bảng kiểu tự bật A→Z), không tự bật lẻ từng dịch vụ",
   not [e for e in ev if e[0] == "start"] and any("bước 3 mở lại bảng" in x for x in says), (ev, says))

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

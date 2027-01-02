# -*- coding: utf-8 -*-
"""15/12a · Kiểm thử tự động #184 — Sửa triệt để máy thật liệt cảm ứng lặp lại & văng game (KHÔNG đụng CloudPhone):
  1. bluestream.real_touch_screen() & Control.screen(): làm tròn xuống bội số 8 đúng như scrcpy 2.4 (19/12 #383 đo thật trên SM-G965F: 2220 bị bỏ, 2216 được nhận).
  2. bluestream.Control.touch() trên máy thật: lọc gói MOVE mồ côi từ kênh UDP in_fast + tự nhả ngón dính khi nhận DOWN trùng pointer; CloudPhone giữ nguyên.
  3. bluestream.Control._reader() / _retry_loop() / Session.run(): phát hiện chết scrcpy control tức thì, retry nhanh 0.8–6s, tắt dfix & _gfx_watch cho máy thật, giãn restart_video 8s khi không có lệnh tại chỗ.
  4. realphone.game_stability_cmds() & optimize_game_stability() & cbguard 15.12a: tắt Phantom Process Killer, Cached Apps Freezer, Adaptive Battery, Doze, Samsung GOS, whitelist Doze/RUN_ANY_IN_BACKGROUND; giãn hide_root_apps 5 phút.
  5. realphone.Dev.lock_home(go_home=False) & Dev.mute(rented=True): không bấm phím Home đá văng game, chỉ 1 lệnh đọc khi đã đúng home, không spam 350+ gói hay volume khi đã im.
  6. cloudphoned.py: giãn chu kỳ máy đang thuê (REAL_MUTE_RENTED_EVERY=900, REAL_HOME_LOCK_RENTED_S=600, REAL_CHECK_RENTED_S=600), bỏ qua auto_tcpip trên máy đang thuê, tự áp chống văng game 15.12a một lần.
  7. play.html (web-3.68): realPtrReleaseAll + realPtrPruneStale + lostpointercapture / blur / visibilitychange chỉ cho P.real.
  8. sua-tat-ca.py (15/12a) & .github/guard/check.py khớp 100%.
"""
import importlib.util
import io
import os
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "windows"))

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

OK = FAIL = 0


def ck(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✓ {name}")
    else:
        FAIL += 1
        print(f"  ✗ {name}" + (f" — {detail}" if detail else ""))


def rd(*rel):
    return open(os.path.join(ROOT, *rel), encoding="utf-8").read().replace("\r\n", "\n")


def load_mod(name, *rel):
    p = os.path.join(ROOT, *rel)
    sp = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(sp)
    _o = sys.stdout
    sys.stdout = io.StringIO()
    try:
        sp.loader.exec_module(m)
    finally:
        sys.stdout = _o
    return m


bs = load_mod("bluestream_1512a", "realphone", "real_stream.py")
rp = load_mod("realphone_1512a", "windows", "realphone.py")
sua = load_mod("sua_1512a", "realphone", "sua-may-that.py")

print("== 1. bluestream: real_touch_screen & Control.screen() (Exynos 9810 1080x2220 → 1080x2216 như scrcpy 2.4) ==")
ck("1a. real_touch_screen dọc 1080x2220 → 1080x2216",
   bs.real_touch_screen((1080, 2220), 720, 1480) == (1080, 2216),
   bs.real_touch_screen((1080, 2220), 720, 1480))
ck("1b. real_touch_screen ngang (1080x2220 + video 1480x720) → 2216x1080",
   bs.real_touch_screen((1080, 2220), 1480, 720) == (2216, 1080),
   bs.real_touch_screen((1080, 2220), 1480, 720))
ck("1c. real_touch_screen 1080x2340 ngang → 2336x1080",
   bs.real_touch_screen((1080, 2340), 1920, 888) == (2336, 1080),
   bs.real_touch_screen((1080, 2340), 1920, 888))

ctl_real = bs.Control("eba9f524ce4477", lambda _t: None, dfix=False, real=True)
ctl_real.nat = (1080, 2220)
ctl_real.set_view(1480, 720)
ck("1d. Control(real=True).screen() trả đúng (2216, 1080) khi chơi game ngang",
   ctl_real.screen() == (2216, 1080), ctl_real.screen())

ctl_cloud = bs.Control("127.0.0.1:16384", lambda _t: None, dfix=True, real=False)
ctl_cloud.nat = (1080, 2220)
ctl_cloud.set_view(1480, 720)
ck("1e. Control(real=False, CloudPhone).screen() giữ nguyên logic & ~7 = (2216, 1080) (KHÔNG đụng CloudPhone)",
   ctl_cloud.screen() == (2216, 1080), ctl_cloud.screen())

print("\n== 2. bluestream: Control.touch() lọc MOVE mồ côi & tự nhả ngón dính trên máy thật ==")
ctl_t = bs.Control("eba9f524ce4477", lambda _t: None, dfix=False, real=True)
ctl_t.nat = (1080, 2220)
ctl_t.set_view(1480, 720)
ctl_t.mode = "scrcpy"
ctl_t.ready.set()
old_hold = bs.TAP_HOLD
bs.TAP_HOLD = 0.0
try:
    # MOVE mồ côi (chưa DOWN) → phải bị bỏ qua
    ctl_t.touch(2, 0, 10000, 10000)
    ck("2a. MOVE mồ côi (chưa DOWN) trên máy thật bị bỏ qua (queue rỗng)", ctl_t.q.empty(), ctl_t.q.qsize())

    # Chuỗi chuẩn DOWN -> MOVE -> UP
    ctl_t.touch(0, 1, 10000, 10000)
    ctl_t.touch(2, 1, 12000, 12000)
    ctl_t.touch(1, 1, 12000, 12000)
    # MOVE trễ từ kênh in_fast tới sau UP → phải bị bỏ qua!
    ctl_t.touch(2, 1, 13000, 13000)
    acts = []
    while not ctl_t.q.empty():
        k, v = ctl_t.q.get_nowait()
        if k == "touch":
            acts.append((v[1], v[2]))
    ck("2b. Chuỗi DOWN→MOVE→UP + MOVE trễ in_fast → chỉ gửi đúng [DOWN, MOVE, UP]",
       acts == [(0, 1), (2, 1), (1, 1)], acts)

    # Ngón dính: DOWN(ptr=2) không có UP, rồi nhận DOWN(ptr=2) mới → tự chèn UP(ptr=2) trước DOWN(ptr=2)
    ctl_t.touch(0, 2, 20000, 20000)
    ctl_t.touch(0, 2, 30000, 30000)
    acts2 = []
    while not ctl_t.q.empty():
        k, v = ctl_t.q.get_nowait()
        if k == "touch":
            acts2.append((v[1], v[2]))
    ck("2c. Nhận DOWN trùng pointer (mất UP trước đó) → tự chèn UP sạch rồi mới gửi DOWN mới",
       acts2 == [(0, 2), (1, 2), (0, 2)], acts2)

    # CloudPhone (real=False) không bị đổi hành vi
    ctl_c = bs.Control("127.0.0.1:16384", lambda _t: None, dfix=True, real=False)
    ctl_c.nat = (720, 1280)
    ctl_c.mode = "scrcpy"
    ctl_c.ready.set()
    ctl_c.touch(2, 0, 10000, 10000)
    ck("2d. CloudPhone (real=False) giữ nguyên không lọc MOVE", not ctl_c.q.empty())
finally:
    bs.TAP_HOLD = old_hold

print("\n== 3. bluestream: _reader phát hiện chết socket tức thì & tắt dfix / _gfx_watch cho máy thật ==")
ctl_eof = bs.Control("eba9f524ce4477", lambda _t: None, dfix=False, real=True)
ctl_eof.mode = "scrcpy"
kicked = []
ctl_eof._kick_retry = lambda: kicked.append(1)
fake_sock = mock.MagicMock()
fake_sock.recv.return_value = b""  # EOF ngay
ctl_eof.sock = fake_sock
ctl_eof._reader(fake_sock)
ck("3a. Control(real=True)._reader() gặp EOF → lập tức chuyển mode='input' & gọi _kick_retry()",
   ctl_eof.mode == "input" and len(kicked) == 1 and ctl_eof._ctl_eof_t > 0,
   (ctl_eof.mode, kicked, ctl_eof._ctl_eof_t))

bs_src = rd("realphone", "real_stream.py")
ck("3b. Session.run() & _reserial() tắt dfix cho máy thật và tắt _gfx_watch cho máy thật",
   'dfix=(not self.a9 and not bool(self.phone.get("real")))' in bs_src
   and 'if GFX_CHECK and not self.is_preview and not (self.phone or {}).get("real"):' in bs_src
   and '_min_rs = 8.0 if ((self.phone or {}).get("real")' in bs_src)

print("\n== 4. realphone: game_stability_cmds, optimize_game_stability, cbguard 15.12a, lock_home(go_home=False), mute(rented=True) ==")
cmds_nr = rp.game_stability_cmds(sdk=31, rooted=False)
cmds_r = rp.game_stability_cmds(sdk=31, rooted=True)
joined_nr = "\n".join(cmds_nr)
ck("4a. game_stability_cmds tắt Phantom Process Killer, Cached Apps Freezer, Adaptive Battery, Doze, GOS & whitelist app khách",
   "settings_enable_monitor_phantom_procs false" in joined_nr
   and "max_phantom_processes 2147483647" in joined_nr
   and "cached_apps_freezer disabled" in joined_nr
   and "adaptive_battery_management_enabled 0" in joined_nr
   and "always_finish_activities 0" in joined_nr
   and "dumpsys deviceidle disable" in joined_nr
   and "com.samsung.android.game.gos" in joined_nr
   and "RUN_ANY_IN_BACKGROUND allow" in joined_nr
   and len(cmds_r) == len(cmds_nr) + 1,
   (len(cmds_nr), len(cmds_r)))

gsh = rp.guard_script(85, "SM-G973F")
ck("4b. cbguard 15.12a có keep_game_stab & giãn hide_root_apps lên n % 600 (5 phút thay vì 30s)",
   rp.GUARD_VER in ("15.12a", "15.12d", "15.12e", "15.12f", "15.12r1", "19.12r5", "19.12r7", "21.12r9", "21.12r10", "23.12r1", "26.12r1", "01.01r1", "01.01r2", "01.01r3", "01.01r4")
   and "keep_game_stab()" in gsh
   and "if [ $((n % 600)) -eq 0 ]; then" in gsh
   and "hide_root_apps; keep_game_stab" in gsh
   and "cap; keep_adb; keep_lan_adb; usb_fix; keep_net\n" in gsh,   # 23.12r1 · #19: thêm keep_net (tự bật lại Ethernet) ở cuối, thứ tự cũ giữ nguyên
   rp.GUARD_VER)

# lock_home(go_home=False) khi đã đúng CloudBlue Home → chỉ 1 lệnh đọc, KHÔNG pm list packages, KHÔNG keyevent 3
log_lh = []
def sh_lh(cmd, timeout=30):
    log_lh.append(cmd)
    if "resolve-activity" in cmd:
        return 0, "vn.cloudblue.launcher/.Home\n"
    return 0, ""

dv_lh = rp.Dev(sh_lh, log=lambda *a: None)
res_lh = dv_lh.lock_home(go_home=False)
ck("4c. lock_home(go_home=False) khi đã đúng CloudBlue Home → chỉ 1 lệnh đọc nhẹ, không pm list, không keyevent 3",
   res_lh["ok"] is True and len(log_lh) == 1 and not any("pm list" in c or "keyevent 3" in c for c in log_lh),
   (res_lh, log_lh))

# lock_home(go_home=False) khi home bị đổi → sửa lại nhưng TUYỆT ĐỐI không gửi keyevent 3 đá khách khỏi game
log_lh2 = []
def sh_lh2(cmd, timeout=30):
    log_lh2.append(cmd)
    if cmd == "pm list packages":
        return 0, "package:vn.cloudblue.launcher\npackage:com.sec.android.app.easylauncher\n"
    if cmd == "pm list packages -d":
        return 0, ""
    if "resolve-activity" in cmd:
        return 0, ("com.sec.android.app.easylauncher/.Main\n" if sum("resolve-activity" in x for x in log_lh2) == 1 else "vn.cloudblue.launcher/.Home\n")
    return 0, ""

dv_lh2 = rp.Dev(sh_lh2, log=lambda *a: None)
res_lh2 = dv_lh2.lock_home(go_home=False)
ck("4d. lock_home(go_home=False) khi phải sửa home → sửa xong nhưng KHÔNG gửi input keyevent 3 đá game",
   res_lh2["ok"] is True and not any("keyevent 3" in c for c in log_lh2),
   (res_lh2, log_lh2))

# mute(rented=True) khi loa đã im → không gọi volume --set, chỉ quét pm list packages -3
log_mr = []
def sh_mr(cmd, timeout=30):
    log_mr.append(cmd)
    if "ro.build.version.sdk" in cmd:
        return 0, "31\n"
    if "su -c id" in cmd:
        return 1, ""
    if "dumpsys audio" in cmd:
        return 0, "- STREAM_RING:\n   Muted: false\n   Min: 0\n   Max: 15\n   Current: 2 (speaker): 0\n"
    return 0, ""

dv_mr = rp.Dev(sh_mr, log=lambda *a: None)
ok_mr = dv_mr.mute(rented=True)
ck("4e. mute(rented=True) khi loa đã im → không bắn volume --set, chỉ chặn rung app -3 (không quét 350+ gói hệ thống)",
   ok_mr is True
   and any("pm list packages -3" in c for c in log_mr)
   and not any("pm list packages " in c and "-3" not in c for c in log_mr)
   and not any("volume --stream" in c for c in log_mr),
   log_mr)

# sleep() bật lại deviceidle trước force-idle; wake() tắt deviceidle disable chống Doze giết game
log_sw = []
dv_sw = rp.Dev(lambda c, timeout=30: (log_sw.append(c) or (0, "1")), log=lambda *a: None)
dv_sw.sleep()
dv_sw.wake()
ck("4f. sleep() gọi deviceidle enable trước force-idle & wake() gọi deviceidle disable chống Doze giết game",
   any("dumpsys deviceidle enable" in c for c in log_sw)
   and any("dumpsys deviceidle disable" in c for c in log_sw),
   log_sw)

print("\n== 5. cloudphoned: giãn chu kỳ máy đang thuê, bỏ auto_tcpip khi đang thuê, tự áp stab_ver 15.12a ==")
with tempfile.TemporaryDirectory(prefix="cb_cpd_1512a_") as td:
    os.makedirs(os.path.join(td, "redroid"), exist_ok=True)
    os.makedirs(os.path.join(td, "logs"), exist_ok=True)
    with open(os.path.join(td, "cloudphone.conf"), "w", encoding="utf-8") as fh:
        fh.write(
            "SUPABASE_URL=https://x.supabase.co\n"
            "SUPABASE_SERVICE_KEY=sb_secret_" + "c" * 35 + "\n"
            "PUBLIC_BASE=https://phone99.cloudblue.vn\n"
            "NODE_ID=win99\nEMU=none\nREAL=1\nREAL_AUTO=1\nREAL_GUARD=0\nREAL_WEB=0\nAUTO_ROOT=0\n"
        )
    sp = importlib.util.spec_from_file_location("cpd_1512a", os.path.join(ROOT, "realphone", "real_daemon.py"))
    cpd = importlib.util.module_from_spec(sp)
    orig_eu = os.path.expanduser
    def _fake_eu(p):
        s = os.fspath(p)
        if s == "~": return td
        if s.startswith("~/") or s.startswith("~\\"): return os.path.join(td, s[2:])
        return orig_eu(p)
    with mock.patch.object(os.path, "expanduser", side_effect=_fake_eu), \
         mock.patch.object(subprocess, "run", side_effect=AssertionError("no subprocess")), \
         mock.patch.object(subprocess, "Popen", side_effect=AssertionError("no Popen")):
        sp.loader.exec_module(cpd)

    ck("5a. Hằng số giãn chu kỳ máy đang thuê đầy đủ & giữ nguyên hằng số cũ",
       cpd.REAL_MUTE_EVERY == 180 and cpd.REAL_MUTE_RENTED_EVERY == 900
       and cpd.REAL_HOME_LOCK_S == 60 and cpd.REAL_HOME_LOCK_RENTED_S == 600
       and cpd.REAL_CHECK_S == 120 and cpd.REAL_CHECK_RENTED_S == 600)

    # Máy đang thuê (đã mute gần đây 200s trước < 900s) → KHÔNG mute lại, nhưng chưa có stab_ver='15.12a' → lên lịch job 'stab'
    jobs = []
    cpd._rl["mute_t"]["SR_R"] = time.time() - 200
    cpd._rl["home_t"]["SR_R"] = time.time() - 200
    cpd._rl.setdefault("chk_t", {})["SR_R"] = time.time() - 200
    cpd._rl.setdefault("stab_try", {}).clear()
    seen_r = {"SR_R": {"state": "device", "model": "Armor-Pad-3-Pro", "via": "usb"}}
    devs_r = {"1": {"id": "1", "serial": "SR_R", "status": "rented", "phone_id": "p1"}}
    with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "Armor-Pad-3-Pro"}}), \
         mock.patch.object(cpd, "_site_data", return_value={}), \
         mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs.append((sr, what)) or True):
        cpd.real_auto_tick(seen_r, devs_r)
    ck("5b. Máy đang thuê (200s sau mute/home/chk) không bị spam mute/home/chk mà lên lịch tối ưu chống văng game 'stab'",
       jobs == [("SR_R", "stab")], jobs)

    # Đã có stab_ver='15.12a' + 200s sau mute/home/chk → hoàn toàn yên tĩnh (0 job ADB bắn vào máy đang chơi game!)
    jobs2 = []
    with mock.patch.object(cpd, "_rbase_get", return_value={"baseline": {"model": "Armor-Pad-3-Pro"}, "stab_ver": "15.12a"}), \
         mock.patch.object(cpd, "_site_data", return_value={}), \
         mock.patch.object(cpd, "_real_ext_busy", return_value=False), \
         mock.patch.object(cpd, "real_job", side_effect=lambda sr, what, fn: jobs2.append((sr, what)) or True):
        cpd.real_auto_tick(seen_r, devs_r)
    ck("5c. Máy đang thuê đã áp 15.12a yên tĩnh hoàn toàn trong 10–15 phút (0 job ADB làm giật cảm ứng/game)",
       jobs2 == [], jobs2)

cpd_src = rd("realphone/real_daemon.py")
ck("5d. cloudphoned.real_tick() bỏ qua auto_tcpip cho máy đang rented & real_prepare() gọi optimize_game_stability()",
   "if sr in _rented_srs:" in cpd_src and "dv_st.optimize_game_stability()" in cpd_src)

print("\n== 6. play.html (web-3.68) & sua-tat-ca.py (15/12a) & KHÔNG đụng CloudPhone ==")
play_src = rd("blueroblox-site", "play.html")
ck("6a. play.html web-3.68 có realPtrReleaseAll + realPtrPruneStale + lostpointercapture/blur/visibilitychange chỉ cho P.real",
   (any(('const VER = "web-3.%d"' % _n) in play_src for _n in range(68, 1000)))
   and "function realPtrReleaseAll()" in play_src
   and "if (!P.real || P.kind === \"pc\" || !ptrs.size) return;" in play_src
   and 'cv.addEventListener("lostpointercapture", e => { if (P.real && ptrs.has(e.pointerId)) ptrEnd(e, 3); });' in play_src)

sua_src = rd("realphone", "sua-may-that.py")
miss = []
for gp, local, mark, _svc in sua.FILES:
    data = open(os.path.join(ROOT, gp), "rb").read()
    if mark.encode("utf-8") not in data:
        miss.append(f"mark:{local}")
    for m in sua.MUST.get(local, ()):
        if m.encode("utf-8") not in data:
            miss.append(f"must:{local}:{m}")
ck("6b. sua-tat-ca.py VER == '15/12a' · cb-gen >= 2026121501 · mọi FILES mark & MUST khớp 100%",
   sua.VER in ("15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12r1", "17/12r2", "17/12r3", "17/12r4", "17/12r5", "17/12r6", "17/12r7", "17/12r9", "17/12r11", "17/12r12", "17/12r13", "17/12r14", "17/12r15", "17/12r16", "19/12r1", "19/12r2", "19/12r3", "19/12r4", "19/12r5", "19/12r7", "19/12r8", "19/12r9", "20/12r1", "20/12r2", "20/12r3", "20/12r4", "20/12r5", "20/12r6", "20/12r7", "21/12r1", "21/12r2", "21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1") and sua.gen_of(sua_src.encode()) >= 2026121501 and not miss, miss)

print(f"\nTổng kết 15/12a: {OK} đạt · {FAIL} lỗi")
sys.exit(0 if FAIL == 0 else 1)

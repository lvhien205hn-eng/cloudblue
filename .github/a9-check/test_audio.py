# -*- coding: utf-8 -*-
"""05/12c · H — Kiểm thử âm thanh THẬT trên máy ảo Android API 31 (Android 12) & API 35 (Android 15):
   1. Đẩy file .wav (440 Hz, 5 giây) vào /sdcard và phát trên máy ảo → chạy `ScrcpyAudio` thật → đếm gói Opus nhận được > 0.
   2. ĐO câu hỏi H1: đặt STREAM_MUSIC = 0 so với STREAM_MUSIC = 10 — giải mã gói Opus bằng PyAV rồi tính năng lượng RMS PCM
      để xác định REMOTE_SUBMIX có bị câm khi âm lượng loa = 0 hay không (chọn H1a hay H1b).
   3. Chạy mọi lệnh `realphone.mute_cmds(api)` trên máy ảo API 31 / 35 và kiểm kết quả qua `mute_status_cmd` + `parse_mute_status`.
   4. In bảng kết quả ra `$GITHUB_STEP_SUMMARY` + ghi `audio-<api>.json`.
   Chạy: python3 .github/a9-check/test_audio.py <api>"""
import importlib.util, json, math, os, struct, subprocess, sys, threading, time, wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
API = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 31
OUT = []


def say(s=""):
    print(s, flush=True); OUT.append(s)


def load_mod(name, *rel):
    sp = importlib.util.spec_from_file_location(name, os.path.join(ROOT, *rel))
    m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


bs = load_mod("bs_aud", "windows", "bluestream.py")
rp = load_mod("rp_aud", "windows", "realphone.py")


def adb_cmd(serial, *args, timeout=30):
    cmd = ["adb"] + (["-s", serial] if serial else []) + [str(a) for a in args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout, r.stderr
    except Exception as e:
        return -1, "", str(e)


def find_serial():
    _, out, _ = adb_cmd(None, "devices")
    for ln in out.splitlines()[1:]:
        p = ln.split()
        if len(p) >= 2 and p[1] == "device":
            return p[0]
    return ""


def make_wav(path, secs=6.0, freq=440.0, rate=48000):
    n = int(secs * rate)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(rate)
        buf = bytearray()
        for i in range(n):
            v = int(22000 * math.sin(2.0 * math.pi * freq * i / rate))
            buf += struct.pack("<hh", v, v)
        wf.writeframes(bytes(buf))


def decode_rms(packets):
    """Giải mã danh sách gói Opus bằng PyAV → (số mẫu PCM, năng lượng RMS 0..32768)."""
    if not packets:
        return 0, 0.0
    import av, numpy as np
    ctx = av.CodecContext.create("opus", "r")
    ctx.sample_rate = 48000
    try: ctx.layout = "stereo"
    except Exception: pass
    resamp = av.AudioResampler(format="s16", layout="stereo", rate=48000)
    sq_sum = 0.0; count = 0
    for data in packets:
        try:
            for fr in ctx.decode(av.Packet(data)):
                rfs = resamp.resample(fr)
                if not isinstance(rfs, list): rfs = [rfs]
                for rf in rfs:
                    arr = rf.to_ndarray().astype(np.float64)
                    sq_sum += float(np.sum(arr * arr))
                    count += arr.size
        except Exception:
            pass
    return count, (math.sqrt(sq_sum / count) if count > 0 else 0.0)


TONE_JAR = "/tmp/cbtone.jar"
_TONE = {"pushed": False, "out": []}


def vol_get(serial):
    _, out, _ = adb_cmd(serial, "shell", "cmd media_session volume --stream 3 --get 2>/dev/null || media volume --stream 3 --get 2>/dev/null", timeout=10)
    import re
    m = re.search(r"volume\s+is\s+(\d+)", out or "", re.IGNORECASE)
    return int(m.group(1)) if m else -1


def trigger_sound(serial, secs=6):
    """Phát tiếng 440 Hz qua STREAM_MUSIC: ưu tiên CbTone (app_process + AudioTrack, dựng ở bước trước) — máy ảo không có app nghe nhạc."""
    if os.path.exists(TONE_JAR):
        if not _TONE["pushed"]:
            adb_cmd(serial, "push", TONE_JAR, "/data/local/tmp/cbtone.jar", timeout=20); _TONE["pushed"] = True
        p = subprocess.Popen(["adb", "-s", serial, "shell", f"CLASSPATH=/data/local/tmp/cbtone.jar app_process / CbTone {int(secs)}"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        def rd():
            try: _TONE["out"].append((p.communicate(timeout=secs + 30)[0] or "")[-400:])
            except Exception as e: _TONE["out"].append("cbtone: " + repr(e)[:120])
        threading.Thread(target=rd, daemon=True).start()
        return "cbtone"
    adb_cmd(serial, "shell",
            "am start -a android.intent.action.VIEW -d file:///sdcard/cb_audio_test.wav -t audio/wav >/dev/null 2>&1 || true",
            timeout=15)
    return "am-start"


def dumpsys_route(serial):
    """Ghi lại (rút gọn) thiết bị ra của các luồng phát lúc đang bắt tiếng — xem loa có bị tắt khi REMOTE_SUBMIX mở."""
    _, out, _ = adb_cmd(serial, "shell", "dumpsys media.audio_flinger 2>/dev/null | grep -iE 'Output devices|Output device|Standby|Thread|Tracks|active' | head -60", timeout=20)
    return (out or "")[-3000:]


def measure_capture(serial, vol_music, secs=5.0, real=False, boost=False, mid_silence=False):
    """Đặt STREAM_MUSIC = vol_music, chạy ScrcpyAudio thật, phát tiếng, thu gói Opus + đo năng lượng RMS PCM.
       mid_silence=True (05/12d): gọi bs.silence_now(serial) GIỮA lúc đang bắt để chứng minh nhạc không bị hạ (remote_submix)."""
    adb_cmd(serial, "shell", f"cmd media_session volume --stream 3 --set {int(vol_music)} 2>/dev/null || media volume --stream 3 --set {int(vol_music)}", timeout=10)
    time.sleep(0.5)
    v_before = vol_get(serial)
    infos, pkts = [], []
    sa = bs.ScrcpyAudio(serial, lambda i: infos.append(i), lambda pts, d: pkts.append(d), bitrate=64000, real=real, boost=boost)
    err = ""; how = ""; v_during = -1; route = ""; mid_sil = None
    try:
        ok = sa.start()
        if not ok:
            err = sa.off_reason or "attach False"
        else:
            how = trigger_sound(serial, int(secs) + 1)
            time.sleep(min(2.5, secs / 2))
            if mid_silence:
                _, mus_dump, _ = adb_cmd(serial, "shell", bs.SILENCE_DUMPSYS_CMD, timeout=20)   # nghiệm thu: ghi khối STREAM_* lúc đang bắt (Android 15 ghi Devices khác Android 12)
                mid_sil = bs.silence_now(serial, settings=False)
                mid_sil = dict(mid_sil or {}, dump=(mus_dump or "")[-4000:])
            v_during = vol_get(serial); route = dumpsys_route(serial)
            time.sleep(max(0.5, secs - min(2.5, secs / 2)))
    except Exception as e:
        err = repr(e)[:200]
    finally:
        try: sa.stop()
        except Exception: pass
    time.sleep(2.0)
    v_after = vol_get(serial)
    samples, rms = decode_rms(pkts)
    return {
        "vol_music": vol_music, "real": real, "boost": boost, "vol_set": getattr(sa, "vol_set", 0), "vol_before": v_before, "vol_during": v_during, "vol_after": v_after,
        "packets": len(pkts),
        "bytes": sum(len(x) for x in pkts),
        "has_head": any(isinstance(i, dict) and bool(i.get("head")) for i in infos),
        "pcm_samples": samples,
        "rms": round(rms, 1),
        "err": err, "sound": how, "route": route, "mid_silence": mid_sil,
    }


def speaker_music_level(serial):
    """05/12d: đọc mức STREAM_MUSIC trên thiết bị speaker từ dumpsys audio."""
    _, out, _ = adb_cmd(serial, "shell", bs.SILENCE_DUMPSYS_CMD, timeout=20)
    st = bs.audio_streams_parse(out)
    m = st.get("STREAM_MUSIC") or {}
    cur = m.get("cur") or {}
    if "speaker" in cur:
        return cur["speaker"]
    return m.get("vol")


def main():
    serial = ""
    for _ in range(60):
        serial = find_serial()
        if serial: break
        time.sleep(2)
    if not serial:
        print("không thấy máy ảo Android"); return 1
    bs.adb_ready(serial, 30)
    adb_cmd(serial, "root", timeout=20); time.sleep(2)
    bs.adb_ready(serial, 30)
    _, rel, _ = adb_cmd(serial, "shell", "getprop ro.build.version.release")
    if not bs.ensure_jar():
        print("không tải được scrcpy-server"); return 1
    bs.push_jar(serial)

    wav_local = "/tmp/cb_audio_test.wav"
    make_wav(wav_local, secs=6.0)
    adb_cmd(serial, "push", wav_local, "/sdcard/cb_audio_test.wav", timeout=20)

    # 1. Đo STREAM_MUSIC = 10 và STREAM_MUSIC = 0
    r_loud = measure_capture(serial, 10, secs=5.0)
    time.sleep(1.0)
    r_zero = measure_capture(serial, 0, secs=5.0)
    time.sleep(1.0)
    r_real = measure_capture(serial, 0, secs=5.0, real=True, boost=True)    # đường máy thật: music 0 → nâng đường bắt tiếng lên tối đa → hạ 0 khi dừng
    time.sleep(1.0)
    r_cloud = measure_capture(serial, 10, secs=5.0, real=False, boost=True) # 05/12d: cloud phone cũng hạ về 0 + silence_now khi dừng

    # 1b. 05/12d — 5 kịch bản "im loa máy chính" trên Android thật:
    #   (1) Nhạc 10 → bs.silence_now() → speaker = 0
    adb_cmd(serial, "shell", "cmd media_session volume --stream 3 --set 10 2>/dev/null || media volume --stream 3 --set 10", timeout=10)
    time.sleep(0.5)
    sil_idle = bs.silence_now(serial, settings=True)
    spk_after_sil = speaker_music_level(serial)
    #   (2) + (3) + (4) Bắt tiếng (boost=True) + CbTone → RMS > 5000; GIỮA lúc bắt gọi bs.silence_now() → nhạc không bị hạ (kế hoạch không có 3), RMS > 5000; dừng → speaker = 0
    r_0512d = measure_capture(serial, 0, secs=5.0, real=False, boost=True, mid_silence=True)
    spk_after_stop = speaker_music_level(serial)
    mid_plan = (r_0512d.get("mid_silence") or {}).get("set") or []

    # 2. (5) Chạy realphone.mute_cmds khi KHÔNG bắt → đặt nhạc 10 trước để chứng minh hết lỗi pgrep tự khớp → nhạc = 0 + parse_mute_status ok
    adb_cmd(serial, "shell", "cmd media_session volume --stream 3 --set 10 2>/dev/null || media volume --stream 3 --set 10", timeout=10)
    time.sleep(0.5)
    mute_errs = []
    for cmd in rp.mute_cmds(API, mute_music=True):
        inner = cmd[7:-1] if cmd.startswith("su -c '") and cmd.endswith("'") else cmd
        rc, out, err = adb_cmd(serial, "shell", inner, timeout=240)
        if rc != 0:
            mute_errs.append(f"rc={rc}: {(err or out).strip()[:120]}")
    spk_after_rp = speaker_music_level(serial)
    _, st_out, _ = adb_cmd(serial, "shell", rp.mute_status_cmd(API), timeout=30)
    mst = rp.parse_mute_status(st_out)

    dep_h1 = "H1(b) — REMOTE_SUBMIX phụ thuộc âm lượng STREAM_MUSIC (music=0 → câm)" if (r_loud["rms"] > 50 and r_zero["rms"] < r_loud["rms"] * 0.15) else (
        "H1(a) — REMOTE_SUBMIX độc lập âm lượng loa" if (r_zero["rms"] > 50) else "chưa có tiếng rõ từ app phát wav trên máy ảo (cần xem log)"
    )

    say(f"## 🔊 Kiểm thử âm thanh 05/12d (H1 + H2 + im loa máy chính) — Android {rel.strip()} (API {API})")
    say("")
    say("| Kịch bản | Gói Opus | Tổng byte | OpusHead | Mẫu PCM | Năng lượng RMS | Lỗi |")
    say("|---|---:|---:|:---:|---:|---:|---|")
    for label, r in (
        ("STREAM_MUSIC = 10", r_loud),
        ("STREAM_MUSIC = 0", r_zero),
        ("máy thật: 0 → nâng tối đa", r_real),
        ("cloud phone: loa 10 → nâng đường bắt tiếng → dừng về 0", r_cloud),
        ("05/12d: boost + silence_now GIỮA lúc bắt → dừng về 0", r_0512d),
    ):
        say(f"| {label} (âm lượng trước/giữa/sau {r['vol_before']}/{r['vol_during']}/{r['vol_after']} · {r['sound']}) | {r['packets']} | {r['bytes']} | {'✓' if r['has_head'] else '✗'} | {r['pcm_samples']} | **{r['rms']}** | {r['err'] or '–'} |")
    say("")
    say(f"- **Kết luận đo H1:** {dep_h1}")
    hb_ok = r_real["rms"] > 50 and r_real["vol_after"] == 0
    cl_ok = r_cloud["rms"] > r_loud["rms"] * 2 and r_cloud["vol_after"] == 0
    s1_ok = spk_after_sil == 0
    # Nghiệm thu: điều cần là tiếng KHÔNG bị hạ giữa lúc bắt. Android 12: kế hoạch không có nhạc (Devices = remote_submix).
    # Android 15: dumpsys vẫn ghi Devices khác remote_submix nên kế hoạch có thể có nhạc — lớp pgrep [.] chặn lệnh hạ → RMS vẫn cao.
    s23_ok = r_0512d["rms"] > 5000
    s4_ok = spk_after_stop == 0
    s5_ok = spk_after_rp == 0 and mst["ok"]
    say(f"- **Đường cloud phone (05/12d):** {'✓ tiếng to hơn hẳn mức mặc định, loa về 0 sau khi dừng' if cl_ok else '✗ rms=' + str(r_cloud['rms']) + ' · mức loa sau=' + str(r_cloud['vol_after'])}")
    say(f"- **Đường máy thật H1(b):** {'✓ có tiếng khi bắt, âm lượng về 0 sau khi dừng' if hb_ok else '✗ rms=' + str(r_real['rms']) + ' · âm lượng sau=' + str(r_real['vol_after'])}")
    r05_rms = r_0512d["rms"]
    mst_ok, mst_iss = mst["ok"], mst["issues"]
    say(f"- **05/12d (1) nhạc 10 → silence_now:** {'✓ speaker=0' if s1_ok else f'✗ speaker={spk_after_sil} · res={sil_idle}'}")
    say(f"- **05/12d (2+3) bắt tiếng + silence_now giữa chừng:** {('✓ RMS=' + str(r05_rms) + ' > 5000 — tiếng không bị hạ' + (' (kế hoạch không đụng nhạc)' if not any(sid == 3 for sid, _ in mid_plan) else ' (kế hoạch có nhạc nhưng pgrep chặn)')) if s23_ok else f'✗ rms={r05_rms} · mid_plan={mid_plan}'}")
    say(f"- **05/12d (4) sau khi dừng:** {'✓ speaker=0' if s4_ok else f'✗ speaker={spk_after_stop}'}")
    say(f"- **05/12d (5) realphone.mute_cmds khi không bắt:** {'✓ speaker=0 + parse_mute_status ok' if s5_ok else f'✗ speaker={spk_after_rp} · ok={mst_ok} · issues={mst_iss}'}")
    say(f"- **CbTone:** {' | '.join(x.strip() for x in _TONE['out'])[:600] or '–'}")
    say(f"- **Lệnh `mute_cmds({API})`:** {'✓ chạy sạch' if not mute_errs else '✗ ' + '; '.join(mute_errs)}")
    say(f"- **Trạng thái `parse_mute_status`:** ok={mst['ok']} · vib_ignored={mst['vib_ignored']} · vib_allowed={mst['vib_allowed']} · streams={mst['streams']} · issues={mst['issues']}")
    say("")

    res = {
        "api": API, "android": rel.strip(), "loud": r_loud, "zero": r_zero, "real": r_real, "cloud": r_cloud,
        "d0512": {"sil_idle": sil_idle, "spk_after_sil": spk_after_sil, "capture": r_0512d, "spk_after_stop": spk_after_stop, "spk_after_rp": spk_after_rp},
        "tone": _TONE["out"], "h1_verdict": dep_h1, "mute_errs": mute_errs, "mute_status": mst,
    }
    with open(os.path.join(ROOT, f"audio-{API}.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=2)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as fh:
            fh.write("\n".join(OUT) + "\n")

    ok_all = (r_loud["packets"] > 0) and (not mute_errs) and mst["ok"] and hb_ok and cl_ok and s1_ok and s23_ok and s4_ok and s5_ok
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())

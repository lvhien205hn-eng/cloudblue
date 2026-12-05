# -*- coding: utf-8 -*-
"""05/12 · ĐO NGÂN SÁCH BIT của bộ nén trong máy Android 12 / 15 (c2.android.avc.encoder — đúng bộ nén mặc định của MuMu 12, đo 28/11)
   qua scrcpy-server 2.4. Chỉ đo, không phát hành gì, không đụng máy chủ thật.
     python3 .github/a9-check/test_rate.py <api>
   Giả thuyết (khách báo "vỡ hình" khi chơi Roblox trên MuMu 05/12): scrcpy LUÔN khai KEY_FRAME_RATE = 60 cho bộ nén ("không ảnh hưởng FPS
   thật"). Bộ nén phần mềm libavc chia bitrate theo SỐ KHUNG khai báo → máy ảo bận chỉ ra 15–30 khung/giây thì bitrate thật chỉ còn 1/4–1/2,
   mỗi khung thiếu bit → khối nhoè / bóng hình cũ (đúng ảnh khách gửi). Ghi đè bằng video_codec_options=…,frame-rate=N thì sao?
   Mỗi lần đo: khung/giây thật, kbps thật / kbps xin, khoảng khung khoá (số khung), KB trung bình khung P — lúc cuộn liên tục,
   có lần đo thêm 3 vòng lặp bận CPU trong máy (giống máy ảo đang chạy game). Ghi ảnh khung giữa của vài lần đo để xem bằng mắt.
   Kết quả: bảng trong $GITHUB_STEP_SUMMARY + rate-<api>.json + rate-<api>-*.png."""
import importlib.util, json, os, re, subprocess, sys, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
_sp = importlib.util.spec_from_file_location("a9s", os.path.join(HERE, "test_a9stream.py"))
T = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(T)
bs = T.bs
API = sys.argv[1] if len(sys.argv) > 1 else "?"
OUT = []


def say(s=""):
    print(s, flush=True); OUT.append(s)


def burn(on, n=3):
    """Vòng lặp bận CPU trong máy (giống game ăn CPU máy ảo) — n luồng · on=False: tắt hết."""
    if on:
        for _ in range(n):
            T.sh("shell", "nohup sh -c 'while :; do :; done' > /dev/null 2>&1 &", t=10)
    else:
        T.sh("shell", "pkill -f 'while :' ; true", t=10)


def cap(tag, fps, kbps, extra="", secs=8.0, msz=1280, ifr=1.0, rec=None):
    fr = []; lock = threading.Lock(); fh = open(rec, "wb") if rec else None
    def on_au(d, k, c, p):
        if d is None: return
        with lock:
            fr.append((time.monotonic(), len(d), bool(k)))
            if fh: fh.write(d)
    mv = T.Mover(); mv.start(); time.sleep(0.8)
    T._EXTRA["v"] = extra
    sv = bs.ScrcpyVideo(T.SERIAL, msz, fps, kbps, on_au, iframe=ifr)
    r = {"tag": tag, "fps_req": fps, "kbps": kbps, "extra": extra, "ifr": ifr}
    f = []
    try:
        w, h = sv.start(); r["size"] = f"{w}x{h}"
        time.sleep(1.5)                                      # bỏ khung khởi động
        with lock: n0 = len(fr)
        time.sleep(secs)
        with lock: f = fr[n0:]
    except Exception as e:
        r["err"] = repr(e)[:200]
    finally:
        try: sv.stop()
        except Exception: pass
        mv.stop(); T._EXTRA["v"] = ""
        if fh: fh.close()
    r["frames"] = len(f)
    if len(f) >= 3:
        span = max(0.5, f[-1][0] - f[0][0])
        r["fps"] = round((len(f) - 1) / span, 1)
        r["kbps_out"] = int(sum(x[1] for x in f[1:]) * 8 / span / 1000)
        r["util"] = round(r["kbps_out"] / float(kbps), 2)
        ks = [i for i, x in enumerate(f) if x[2]]
        r["keys"] = len(ks)
        r["key_gap"] = round((ks[-1] - ks[0]) / (len(ks) - 1), 1) if len(ks) >= 2 else None
        ps = [x[1] for x in f if not x[2]]
        r["kb_p"] = round(sum(ps) / max(1, len(ps)) / 1024, 1)
        r["bpp_p"] = round(sum(ps) * 8 / max(1, len(ps)) / max(1, _px(r.get("size"))), 3)     # bit / điểm ảnh của khung P
    return r


def _px(sz):
    try: w, h = str(sz).split("x"); return int(w) * int(h)
    except Exception: return 0


def snap(rec, png, at=0.5):
    """Ảnh khung ở giữa dòng hình đã ghi (để xem bằng mắt có nhoè / bóng hình cũ không)."""
    try:
        n = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries", "stream=nb_read_frames",
                            "-of", "csv=p=0", rec], capture_output=True, text=True, timeout=60).stdout.strip()
        k = max(0, int(int(n or 0) * at))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", rec, "-vf", f"select=eq(n\\,{k})", "-frames:v", "1", png],
                       capture_output=True, timeout=60)
        return os.path.isfile(png)
    except Exception:
        return False


def row(r):
    if r.get("err") and not r.get("frames"): return f"| {r['tag']} | ✗ {r['err']} |" + " |" * 7
    return (f"| {r['tag']} | {r.get('size', '?')} | {r.get('fps', 0)} | {r.get('kbps_out', 0)} / {r['kbps']} | **{r.get('util', 0)}** | "
            f"{r.get('kb_p', 0)} | {r.get('bpp_p', 0)} | {r.get('key_gap', '–')} | {r.get('frames', 0)} |")


def main():
    for _ in range(60):
        T.SERIAL = T.serial()
        if T.SERIAL: break
        time.sleep(2)
    if not T.SERIAL: print("không thấy máy ảo"); return 1
    bs.adb_ready(T.SERIAL, 30)
    T.sh("shell", "wm size 720x1280"); T.sh("shell", "wm density 320")
    T.sh("shell", "svc power stayon true; settings put system screen_off_timeout 2147483647; input keyevent 224; wm dismiss-keyguard")
    T.sh("shell", "am start -a android.settings.SETTINGS"); time.sleep(3)
    if not bs.ensure_jar(): print("không tải được scrcpy-server"); return 1
    bs.push_jar(T.SERIAL)
    _, ver = T.sh("shell", "getprop ro.build.version.release")
    _, enc = T.sh("shell", f"CLASSPATH={bs.JAR_DEV} app_process / com.genymobile.scrcpy.Server 2.4 list_encoders=true log_level=info", t=40)
    encs = re.findall(r"--video-codec=h264\s+--video-encoder='?([\w.\-]+)'?", enc or "")
    say(f"## Ngân sách bit bộ nén — Android {ver.strip()} (API {API}) · bộ nén: **{', '.join(encs) or '?'}** (scrcpy dùng cái đầu)")
    say("util = kbps thật / kbps xin (1 = dùng đủ bitrate). bpp P = bit mỗi điểm ảnh của khung P. Khoá = số khung giữa 2 khung khoá.")
    say("")
    K = 1500
    plan = [("60 · như hiện nay", 60, K, ""), ("60 · khai 30", 60, K, ",frame-rate=30"), ("60 · khai 20", 60, K, ",frame-rate=20"),
            ("30 · như hiện nay", 30, K, ""), ("30 · khai 30", 30, K, ",frame-rate=30"), ("30 · khai 30 + CBR", 30, K, ",frame-rate=30,bitrate-mode=2")]
    res = []
    for burning in (False, True):
        if burning: burn(True); time.sleep(2)
        for tag, fps, kbps, extra in plan:
            nm = ("BẬN · " if burning else "") + tag
            rec = None
            if burning and fps == 60 and extra in ("", ",frame-rate=20"):
                rec = os.path.join(ROOT, f"rate-{API}-{'mac-dinh' if not extra else 'khai20'}.h264")
            r = cap(nm, fps, kbps, extra, rec=rec); r["busy"] = burning; res.append(r)
            print(json.dumps(r, ensure_ascii=False), flush=True)
            if rec: r["png"] = os.path.basename(rec[:-5] + ".png") if snap(rec, rec[:-5] + ".png") else None
            time.sleep(1.0)
        if burning: burn(False)
    # khoảng khung khoá khi khai frame-rate: i-frame-interval tính theo FPS khai (để chỉnh _iframe cho đúng)
    kr = [cap("khoá · 30 · khai 30 · i=1", 30, K, ",frame-rate=30", ifr=1.0), cap("khoá · 30 · khai 15 · i=1", 30, K, ",frame-rate=15", ifr=1.0)]
    for r in kr: print(json.dumps(r, ensure_ascii=False), flush=True)
    say("| lần đo | cỡ | khung/giây thật | kbps thật / xin | util | KB khung P | bpp P | khoá (khung) | số khung |")
    say("|---|---|---|---|---|---|---|---|---|")
    for r in res + kr: say(row(r))
    say("")
    pairs = [(a, b) for a in res for b in res if a["busy"] == b["busy"] and a["fps_req"] == 60 and b["fps_req"] == 60
             and a["extra"] == "" and b["extra"] == ",frame-rate=20"]
    for a, b in pairs:
        if a.get("util") is not None and b.get("util") is not None:
            say(f"- {'Máy bận' if a['busy'] else 'Máy rảnh'}, xin 60 khung: khai 60 → util **{a['util']}** ({a.get('fps')} khung thật) · "
                f"khai 20 → util **{b['util']}** ({b.get('fps')} khung thật)")
    js = os.path.join(ROOT, f"rate-{API}.json")
    json.dump({"api": API, "encoders": encs, "tests": res, "keys": kr}, open(js, "w"), ensure_ascii=False, indent=1)
    p = os.environ.get("GITHUB_STEP_SUMMARY")
    if p:
        with open(p, "a", encoding="utf-8") as fh: fh.write("\n".join(OUT) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

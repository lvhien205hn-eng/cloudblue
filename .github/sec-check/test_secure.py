#!/usr/bin/env python3
"""CI sec-check — app CHẶN CHỤP MÀN (FLAG_SECURE) có hiện trên hình máy chủ lấy từ Android không.

Chạy trong máy ảo Android (reactivecircus/android-emulator-runner, google_apis x86_64). Dùng:
    python3 test_secure.py API STOCK_JAR CBSEC_JAR SECTEST_APK CPSU_SU
Mỗi trường hợp: mở app thử (màn ĐỎ + FLAG_SECURE) → chạy scrcpy-server (raw H.264) theo 1 cách → giải mã khung cuối → giữa màn
đỏ (thấy app) / đen (bị che). Kết quả: sec-<API>.json + bảng trong trang tóm tắt; thêm sec-ok-<API>.txt nếu cách "sys" ra đỏ.
"""
import json, os, random, socket, subprocess, sys, threading, time

API = sys.argv[1] if len(sys.argv) > 1 else "?"
STOCK, CBSEC, APK, CBSU = (sys.argv[2:6] + [""] * 4)[:4]
DEV = "/data/local/tmp"
PKG = "com.cloudblue.sectest"


def adb(*a, timeout=60):
    try:
        r = subprocess.run(["adb", *a], capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL)
        return ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace").strip()
    except subprocess.TimeoutExpired:
        return "TIMEOUT"


def sh(cmd, timeout=60): return adb("shell", cmd, timeout=timeout)


ROOT = ""                                         # cách chạy root: "su 0 sh -c" (su AOSP) · "su -c" (su kiểu Magisk / MuMu)


def as_root(cmd): return f"{ROOT} '{cmd}'"


def as_sys(cmd): return as_root(f'{DEV}/cbsu 1000 -c "{cmd}"')


def wait_boot():
    adb("wait-for-device", timeout=300)
    for _ in range(120):
        if sh("getprop sys.boot_completed") == "1": return True
        time.sleep(2)
    return False


def color(path):
    """Màu trung bình vùng giữa khung CUỐI của dòng H.264 → (tên, (r, g, b))."""
    w, h = 32, 64
    try:
        raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True, timeout=60).stdout
    except Exception as e:
        return f"lỗi giải mã {e!r}", None
    n = w * h * 3
    if len(raw) < n: return "không giải mã được khung nào", None
    f = raw[len(raw) - n:]
    acc = [0, 0, 0]; k = 0
    for y in range(h // 4, 3 * h // 4):
        for x in range(w // 4, 3 * w // 4):
            i = (y * w + x) * 3
            for c in range(3): acc[c] += f[i + c]
            k += 1
    r, g, b = (round(v / k) for v in acc)
    name = "ĐỎ" if r > 150 and g < 90 and b < 90 else "ĐEN" if max(r, g, b) < 35 else "khác"
    return name, (r, g, b)


def open_app(plain=False):
    sh(f"am force-stop {PKG}")
    sh(f"am start -W -n {PKG}/.Main" + (" --ez plain true" if plain else ""), timeout=40)
    time.sleep(2.5)


def run_case(name, jar, wrap, plain=False, secs=3.0, rotate=False):
    open_app(plain)
    scid = random.randint(1, 0x7FFFFFFF)
    cmd = (f"CLASSPATH={jar} app_process / com.genymobile.scrcpy.Server 2.4 scid={scid:08x} log_level=info video=true audio=false "
           "control=false tunnel_forward=true raw_stream=true cleanup=false power_on=false video_codec=h264 max_size=640 max_fps=30")
    full = {"shell": cmd, "root": as_root(cmd) if ROOT else "", "sys": as_sys(cmd) if ROOT else ""}[wrap]
    res = {"case": name, "wrap": wrap, "plain": plain, "bytes": 0, "color": "", "rgb": None, "log": [], "alive": None}
    if not full: res["color"] = "bỏ qua (không có root)"; return res
    p = subprocess.Popen(["adb", "shell", full], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    lines = []
    threading.Thread(target=lambda: [lines.append(x.decode("utf-8", "replace").rstrip()) for x in iter(p.stdout.readline, b"")], daemon=True).start()
    port = adb("forward", "tcp:0", f"localabstract:scrcpy_{scid:08x}").strip()
    data = bytearray(); t0 = time.time()
    try:
        port = int(port)
        while time.time() - t0 < 12 and not data:
            if p.poll() is not None: break
            try:
                s = socket.create_connection(("127.0.0.1", port), timeout=2); s.settimeout(4)
                first = s.recv(65536)
                if not first: s.close(); time.sleep(0.3); continue
                data += first; t1 = time.time(); turned = False
                if rotate:                                   # xoay giữa chừng → scrcpy huỷ + tạo lại màn ảo (đường destroyDisplay đã vá)
                    secs = max(secs, 5.0)
                while time.time() - t1 < secs:
                    if rotate and not turned and time.time() - t1 > 1.5:
                        turned = True
                        threading.Thread(target=sh, args=("settings put system accelerometer_rotation 0; settings put system user_rotation 1",), daemon=True).start()
                    try:
                        b = s.recv(65536)
                        if not b: break
                        data += b
                    except socket.timeout:
                        break
                s.close()
                res["alive"] = p.poll() is None
            except OSError:
                time.sleep(0.3)
    except ValueError:
        res["log"].append("forward lỗi: " + str(port)[:120])
    finally:
        if rotate: sh("settings put system user_rotation 0")
        sh(f"pkill -f scid={scid:08x}")
        if ROOT: sh(as_root(f"pkill -f scid={scid:08x}"))
        try: p.kill()
        except Exception: pass
        adb("forward", "--remove-all")
    res["bytes"] = len(data)
    if data:
        fp = f"/tmp/sec-{API}-{name}.h264"
        with open(fp, "wb") as f: f.write(data)
        res["color"], res["rgb"] = color(fp)
    else:
        res["color"] = "không có hình"
    time.sleep(0.5)
    res["log"] = res["log"] + [x for x in lines if x][-12:]
    return res


def main():
    global ROOT
    out = {"api": API, "cases": [], "env": {}}
    if not wait_boot(): print("máy ảo chưa lên"); return
    sh("svc power stayon true; input keyevent 224; wm dismiss-keyguard; settings put system screen_off_timeout 1800000")
    env = out["env"]
    env["release"] = sh("getprop ro.build.version.release"); env["debuggable"] = sh("getprop ro.debuggable")
    env["selinux"] = sh("getenforce")
    print("install:", adb("install", "-r", "-g", APK, timeout=180)[-120:])
    for f, dst in ((STOCK, "stock.jar"), (CBSEC, "cbsec.jar"), (CBSU, "cbsu")):
        print("push", dst, adb("push", f, f"{DEV}/{dst}", timeout=120)[-80:])
    sh(f"chmod 755 {DEV}/cbsu; chmod 644 {DEV}/stock.jar {DEV}/cbsec.jar")
    for m in ("su 0 sh -c", "su -c"):
        if "uid=0" in sh(f"{m} 'id'"): ROOT = m; break
    env["root"] = ROOT or "không có"
    env["id_sys"] = sh(as_sys("id")) if ROOT else ""
    S, C = f"{DEV}/stock.jar", f"{DEV}/cbsec.jar"
    cases = [("gốc · shell · app thường (kiểm cách đo)", S, "shell", True),
             ("gốc · shell (như máy chủ hiện nay)", S, "shell", False),
             ("cbsec · shell", C, "shell", False),
             ("cbsec · root", C, "root", False),
             ("cbsec · uid 1000 (cách sửa)", C, "sys", False),
             ("cbsec · uid 1000 · xoay giữa chừng", C, "sys", False, True)]
    for name, jar, wrap, plain, *rot in cases:
        r = run_case(name, jar, wrap, plain, rotate=bool(rot and rot[0])); out["cases"].append(r)
        print(f"[{API}] {name}: {r['color']} {r['rgb']} · {r['bytes']} byte"); [print("     ", x) for x in r["log"][-6:]]
    # Android 15+ (máy debuggable): khoá cài đặt "disable_secure_windows" — thử xem có bỏ được FLAG_SECURE mà không cần root không
    env["dsw_put"] = sh("settings put secure disable_secure_windows 1; settings get secure disable_secure_windows")
    r = run_case("gốc · shell · disable_secure_windows=1", S, "shell", False); out["cases"].append(r)
    print(f"[{API}] {r['case']}: {r['color']} {r['rgb']} · {r['bytes']} byte")
    sh("settings delete secure disable_secure_windows")
    with open(f"sec-{API}.json", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    # Cách sửa: Android 11–13 → cbsec chạy bằng uid 1000 · Android 14+ → disable_secure_windows (cbsec chạy như bản gốc, không được sập)
    fix = [c for c in out["cases"] if c["wrap"] == "sys"]
    dsw = [c for c in out["cases"] if "disable_secure_windows" in c["case"]]
    ok = (all(c["color"] == "ĐỎ" for c in fix) if int(API) < 34 else
          (dsw and dsw[0]["color"] == "ĐỎ" and all(c["bytes"] > 0 and c["alive"] for c in fix)))
    if fix and ok:
        with open(f"sec-ok-{API}.txt", "w") as f: f.write("ok\n")
    summ = os.environ.get("GITHUB_STEP_SUMMARY")
    if summ:
        with open(summ, "a", encoding="utf-8") as f:
            f.write(f"\n### Android API {API} ({env.get('release')}) · debuggable={env.get('debuggable')} · SELinux={env.get('selinux')} · root: `{env.get('root')}`\n")
            f.write(f"- uid 1000 qua cpsu-su: `{env.get('id_sys', '')[:120]}`\n- disable_secure_windows: `{env.get('dsw_put', '')[:80]}`\n\n")
            f.write("| trường hợp | giữa màn | RGB | byte | dòng CBSEC / lỗi |\n|---|---|---|---|---|\n")
            for c in out["cases"]:
                tag = " · ".join(x for x in c["log"] if "CBSEC" in x or "ERROR" in x or "Exception" in x)[:160]
                f.write(f"| {c['case']} | {c['color']} | {c['rgb']} | {c['bytes']} | {tag} |\n")


if __name__ == "__main__":
    main()

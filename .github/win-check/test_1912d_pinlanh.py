# 19/12r5 · #390: bo trong Box không có pin → báo −20 °C giả → Samsung bóp CPU → điều khiển trễ. cbguard tự gỡ ghìm, đúng điều kiện mới gỡ.
import os, shutil, subprocess, sys, tempfile
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "windows"))
try: sys.stdout.reconfigure(encoding="utf-8")
except Exception: pass
import realphone as rp
bad = []
def ck(n, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + n, more)
    if not ok: bad.append(n)
SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"
def run(temp, cap, cpu, table="1794000 1690000 1170000 113750"):
    """Chạy THẬT cbguard.sh 1 vòng trên cây /sys giả → trả giá trị cpufreq_max_limit sau cùng."""
    d = tempfile.mkdtemp(prefix="cbg_")
    try:
        def w(p, v):
            f = os.path.join(d, *p.split("/")); os.makedirs(os.path.dirname(f), exist_ok=True)
            open(f, "w", newline="\n").write(str(v) + "\n"); return f
        if temp is not None: w("sys/class/power_supply/battery/temp", temp)
        f = w("sys/power/cpufreq_max_limit", cap) if cap is not None else os.path.join(d, "khong")
        w("sys/power/cpufreq_table", table); w("sys/class/thermal/thermal_zone0/temp", cpu)
        b = os.path.join(d, "bin"); os.makedirs(b); os.makedirs(os.path.join(d, "data", "adb"))
        for n in ("getprop", "setprop", "settings", "device_config", "pm", "stop", "start"):
            open(os.path.join(b, n), "w", newline="\n").write("#!/bin/sh\nexit 0\n"); os.chmod(os.path.join(b, n), 0o755)
        s = os.path.join(d, "cbguard.sh"); open(s, "w", encoding="utf-8", newline="\n").write(rp.guard_script(85, "SM-G965F"))
        env = dict(os.environ, CBG_ROOT=d.replace("\\", "/"), CBG_ONCE="1", PATH=b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
        r = subprocess.run([SH, s.replace("\\", "/")], env=env, capture_output=True, text=True, timeout=50, stdin=subprocess.DEVNULL)
        return (open(f).read().strip() if os.path.exists(f) else None), r.returncode
    finally: shutil.rmtree(d, ignore_errors=True)
ck("pin −20 °C giả + CPU mát → gỡ ghìm", run(-200, 1170000, 44000) == ("1794000", 0))
ck("pin thật 31 °C → để nguyên mức của Samsung", run(310, 1170000, 44000) == ("1170000", 0))
ck("CPU nóng 80 °C → để Samsung hạ xung", run(-200, 1170000, 80000) == ("1170000", 0))
ck("không bị ghìm → không đụng", run(-200, 1794000, 44000) == ("1794000", 0))
ck("máy không có mục ghìm (không phải Exynos) → không lỗi", run(-200, None, 44000) == (None, 0))
ck("máy không có cảm biến pin → không lỗi, không đụng", run(None, 1170000, 44000) == ("1170000", 0))
ck("bản cbguard mới + cập nhật viên đòi đúng bản", rp.GUARD_VER in ("01.01r3", "01.01r4") and any(f'GUARD_VER = "{v}"' in open(os.path.join(R, "realphone", "sua-may-that.py"), encoding="utf-8").read() for v in ("01.01r3", "01.01r4")))
print("Tổng kết 19/12r5:", "ĐẠT HẾT" if not bad else f"{len(bad)} LỖI"); sys.exit(1 if bad else 0)

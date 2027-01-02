# -*- coding: utf-8 -*-
# 01/01r1 · #151: game cấm ADB → cbguard 01.01r1 tắt THẬT Gỡ lỗi USB (adb_enabled=0, Android tự dừng dịch vụ adbd,
# xoá service.adb.tcp.port) và chạy 1 tiến trình adbd riêng ở cổng 5555 qua dây LAN cho máy chủ.
# Kiểm bằng cách chạy THẬT cbguard.sh (sh, CBG_ROOT + CBG_ONCE=1) trên cây /sys /proc giả.
import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "windows"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import realphone as rp

bad = []
n_ok = [0]


def ck(name, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + name, "" if ok else more)
    if ok:
        n_ok[0] += 1
    else:
        bad.append(name)


SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"
REAL_SLEEP = "/usr/bin/sleep" if os.name == "nt" else (shutil.which("sleep") or "/bin/sleep")
BOOT_ID = "11111111-2222-3333-4444-555555555555"
TCP_HDR = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
TCP_EST = "   1: 0A00000A:15B3 0A000001:C350 01 00000000:00000000 00:00000000 00000000     0        0 12345 1 0000000000000000 20 4 0 10 -1\n"
TCP_LIS = "  0: 00000000:15B3 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 99999 1 0000000000000000 100 0 0 10 0\n"
GAME_PKG = "com.game.camadb"


def to_sh_path(p: str) -> str:
    s = p.replace("\\", "/")
    if os.name == "nt" and len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


def sh_pid_alive(pid: str) -> bool:
    if not pid or not str(pid).isdigit():
        return False
    r = subprocess.run([SH, "-c", f"kill -0 {pid} 2>/dev/null"], capture_output=True, timeout=10)
    return r.returncode == 0


def sh_kill(pid: str):
    if not pid or not str(pid).isdigit():
        return
    subprocess.run([SH, "-c", f"kill {pid} 2>/dev/null; sleep 0.05; kill -9 {pid} 2>/dev/null || true"],
                   capture_output=True, timeout=10)


def read_kv(path: str) -> dict:
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as fp:
        for ln in fp:
            ln = ln.rstrip("\r\n")
            if "=" in ln:
                k, v = ln.split("=", 1)
                out[k] = v
    return out


def make_env(aom=1, aop=(GAME_PKG,), has_game=True, established=True, sdk=29, eth_ipv4=True,
             bpid=False, adbd_broken=False, adb_enabled="1", tcp_port="5555",
             aos_content=None, sys_adbd=True, boot_id=BOOT_ID, rom="", oem="1"):
    d = tempfile.mkdtemp(prefix="cbg_ao_")
    ds = to_sh_path(d)

    def w(rel, val, mode=None):
        f = os.path.join(d, *rel.split("/"))
        os.makedirs(os.path.dirname(f), exist_ok=True)
        if isinstance(val, bytes):
            with open(f, "wb") as fp:
                fp.write(val)
        else:
            s = str(val)
            with open(f, "w", encoding="utf-8", newline="\n") as fp:
                fp.write(s + ("" if s.endswith("\n") or s == "" else "\n"))
        if mode is not None:
            os.chmod(f, mode)
        return f

    os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
    w("proc/sys/kernel/random/boot_id", boot_id)
    w("proc/net/tcp", TCP_HDR + (TCP_EST if established else ""))
    w("sys/class/net/eth0/carrier", "1")
    w("sys/class/net/eth0/operstate", "up")
    if has_game:
        os.makedirs(os.path.join(d, "data", "data", GAME_PKG), exist_ok=True)
    if bpid:
        w("dev/.cb_adbwd/bpid", "1234")
    if aos_content is not None:
        w("data/adb/cbguard.aos", aos_content)

    b = os.path.join(d, "bin")
    os.makedirs(b, exist_ok=True)
    bs = to_sh_path(b)
    sh_bin_path = f"{bs}:/usr/bin:/bin" if os.name == "nt" else f"{bs}:{os.path.dirname(SH)}:/usr/bin:/bin"

    if sys_adbd:
        w("proc/900/stat", "900 (adbd) S 1 900 900 0 -1")
        w("proc/900/environ", f"PATH={sh_bin_path}\0ANDROID_SOCKET_adbd=7\0X_TEST=co\0".encode("utf-8"))
        w("pidof.list", "900")
    else:
        w("pidof.list", "")

    w("settings.kv", f"global.adb_enabled={adb_enabled}\nglobal.development_settings_enabled=1\n")
    w("props.kv", (
        f"sys.boot_completed=1\n"
        f"ro.build.version.sdk={sdk}\n"
        f"persist.adb.tcp.port=5555\n"
        f"service.adb.tcp.port={tcp_port}\n"
        f"persist.sys.usb.config=mtp\n"
        f"sys.oem_unlock_allowed={oem}\n"
        + (f"init.svc.cb_guard={rom}\n" if rom else "")
    ))

    # system/bin/adbd giả: đường dẫn cây giả ghi thẳng bên trong vì env -i xoá CBG_ROOT
    if adbd_broken:
        w("system/bin/adbd", "#!/bin/sh\nexit 1\n", 0o755)
    else:
        w("system/bin/adbd", f"""#!/bin/sh
R0="{ds}"
sp=
cleanup() {{
  [ -n "$sp" ] && kill "$sp" 2>/dev/null
  rm -rf "$R0/proc/$$"
  if [ -f "$R0/pidof.list" ]; then
    np=""
    for x in $(cat "$R0/pidof.list" 2>/dev/null); do [ "$x" = "$$" ] || np="$np $x"; done
    printf '%s\\n' "${{np# }}" > "$R0/pidof.list"
  fi
  exit 0
}}
trap cleanup TERM INT
env > "$R0/adbd.env"
mkdir -p "$R0/proc/$$"
printf '%s (adbd) S 1 %s %s 0 -1\\n' "$$" "$$" "$$" > "$R0/proc/$$/stat"
cur=$(cat "$R0/pidof.list" 2>/dev/null)
printf '%s\\n' "${{cur:+$cur }}$$" > "$R0/pidof.list"
printf '%s\\n' "{TCP_LIS.strip()}" >> "$R0/proc/net/tcp"
"{REAL_SLEEP}" 20 & sp=$!
wait "$sp"
cleanup
""", 0o755)

    def stub(name, body):
        w(f"bin/{name}", "#!/bin/sh\n" + body + "\n", 0o755)

    for n in ("device_config", "dumpsys", "resetprop", "magisk", "logcat"):
        stub(n, "exit 0")
    stub("pm", 'echo "pm $*" >> "$CBG_ROOT/pm.log"\nexit 0')
    stub("setsid", 'exec "$@"')
    stub("runcon", 'shift\nexec "$@"')
    stub("stop", 'echo "stop $*" >> "$CBG_ROOT/svc.log"\nexit 0')
    stub("start", 'echo "start $*" >> "$CBG_ROOT/svc.log"\nexit 0')
    stub("sleep", f'"{REAL_SLEEP}" 0.05')
    stub("pidof", 'if [ "$1" = adbd ]; then cat "$CBG_ROOT/pidof.list" 2>/dev/null; fi\nexit 0')
    stub("service", 'echo "service $*" >> "$CBG_ROOT/service.log"\nexit 0')
    stub("ip", 'echo "    inet 10.0.0.5/24 brd 10.0.0.255 scope global eth0"' if eth_ipv4 else "exit 0")
    stub("getprop", r'''f="$CBG_ROOT/props.kv"
[ -f "$f" ] || exit 0
while IFS= read -r ln; do
  case "$ln" in "$1="*) printf '%s\n' "${ln#*=}"; exit 0 ;; esac
done < "$f"
exit 0''')
    stub("setprop", r'''f="$CBG_ROOT/props.kv"
k="$1"; v="$2"
if [ "$2" = "cb_guard" ] && { [ "$1" = "ctl.stop" ] || [ "$1" = "ctl.start" ]; }; then
  echo "$1 $2" >> "$CBG_ROOT/svc.log"
  k="init.svc.cb_guard"
  if [ "$1" = "ctl.stop" ]; then v="stopped"; else v="running"; fi
fi
t="$f.tmp.$$"
: > "$t"
if [ -f "$f" ]; then
  while IFS= read -r ln; do
    case "$ln" in "$k="*) ;; *) printf '%s\n' "$ln" >> "$t" ;; esac
  done < "$f"
fi
printf '%s=%s\n' "$k" "$v" >> "$t"
mv -f "$t" "$f"
exit 0''')
    stub("settings", r'''f="$CBG_ROOT/settings.kv"
op="$1"; ns="$2"; k="$3"; v="$4"; key="$ns.$k"
if [ "$op" = get ]; then
  [ -f "$f" ] || exit 0
  while IFS= read -r ln; do
    case "$ln" in "$key="*) printf '%s\n' "${ln#*=}"; exit 0 ;; esac
  done < "$f"
  exit 0
fi
if [ "$op" = put ]; then
  t="$f.tmp.$$"
  : > "$t"
  if [ -f "$f" ]; then
    while IFS= read -r ln; do
      case "$ln" in "$key="*) ;; *) printf '%s\n' "$ln" >> "$t" ;; esac
    done < "$f"
  fi
  printf '%s=%s\n' "$key" "$v" >> "$t"
  mv -f "$t" "$f"
  if [ "$key" = "global.adb_enabled" ] && [ "$v" = "0" ]; then
    rm -rf "$CBG_ROOT/proc/900"
    np=""
    for x in $(cat "$CBG_ROOT/pidof.list" 2>/dev/null); do [ "$x" = 900 ] || np="$np $x"; done
    printf '%s\n' "${np# }" > "$CBG_ROOT/pidof.list"
  elif [ "$key" = "global.adb_enabled" ] && [ "$v" = "1" ]; then
    mkdir -p "$CBG_ROOT/proc/900"
    printf '900 (adbd) S 1 900 900 0 -1\n' > "$CBG_ROOT/proc/900/stat"
    cur=" $(cat "$CBG_ROOT/pidof.list" 2>/dev/null) "
    case "$cur" in *" 900 "*) ;; *) printf '%s\n' "$(cat "$CBG_ROOT/pidof.list" 2>/dev/null) 900" > "$CBG_ROOT/pidof.list" ;; esac
  fi
fi
exit 0''')

    s = os.path.join(d, "cbguard.sh")
    with open(s, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(rp.guard_script(85, "SM-G965F", 60, True, 0, aom, aop, adb_sach=0))
    return d, ds, s, b


def run_case(pre_spawn=False, **kw):
    d, ds, s, b = make_env(**kw)
    pids_to_kill = []
    try:
        env = dict(os.environ, CBG_ROOT=ds, CBG_ONCE="1",
                   PATH=b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
        pre_pid = ""
        if pre_spawn:
            p_res = subprocess.run([SH, "-c", f'"{ds}/system/bin/adbd" </dev/null >/dev/null 2>&1 & echo $!'],
                                   env=env, capture_output=True, text=True, timeout=15)
            pre_pid = p_res.stdout.strip()
            pids_to_kill.append(pre_pid)
            for _ in range(30):
                if os.path.exists(os.path.join(d, "proc", pre_pid, "stat")):
                    break
                time.sleep(0.05)
            with open(os.path.join(d, "data", "adb", "cbguard.aos"), "w", encoding="utf-8", newline="\n") as fp:
                fp.write(f"{pre_pid} {BOOT_ID}\n")

        r = subprocess.run([SH, to_sh_path(s)], env=env, capture_output=True, text=True, timeout=45, stdin=subprocess.DEVNULL)

        def rd(rel):
            f = os.path.join(d, *rel.split("/"))
            return open(f, encoding="utf-8", errors="replace").read() if os.path.exists(f) else None

        aos = rd("data/adb/cbguard.aos")
        aos_pid = aos.strip().split()[0] if aos and aos.strip() else ""
        if aos_pid:
            pids_to_kill.append(aos_pid)
        return {
            "rc": r.returncode,
            "err": r.stderr.strip()[-300:],
            "settings": read_kv(os.path.join(d, "settings.kv")),
            "props": read_kv(os.path.join(d, "props.kv")),
            "aos": aos.strip() if aos is not None else None,
            "aos_pid": aos_pid,
            "aos_alive": sh_pid_alive(aos_pid) if aos_pid else False,
            "pre_pid": pre_pid,
            "pre_alive": sh_pid_alive(pre_pid) if pre_pid else False,
            "adbd_env": rd("adbd.env") or "",
            "log": rd("data/adb/cbguard.log") or "",
            "svc": rd("svc.log") or "",
            "service": rd("service.log") or "",
            "pm": rd("pm.log") or "",
        }
    finally:
        for p in pids_to_kill:
            sh_kill(p)
        shutil.rmtree(d, ignore_errors=True)


print(f"cbguard {rp.GUARD_VER} · GUARD_AOS={rp.GUARD_AOS} · sh={SH}")

# a) AOM=1 + có data/data/<gói>
a = run_case(aom=1, aop=[GAME_PKG], has_game=True)
ck("a. AOM=1 + có game → tắt thật Gỡ lỗi USB, đặt thuộc tính/cài đặt đúng, chạy adbd riêng đúng môi trường",
   a["rc"] == 0
   and a["settings"].get("global.adb_enabled") == "0"
   and a["settings"].get("global.adb_allowed_connection_time") == "0"
   and a["props"].get("service.adb.tcp.port") == ""
   and a["props"].get("persist.sys.usb.config") == "mtp,adb"
   and a["aos"] == f"{a['aos_pid']} {BOOT_ID}"
   and a["aos_alive"]
   and "X_TEST=co" in a["adbd_env"]
   and "ANDROID_SOCKET_adbd" not in a["adbd_env"]
   and "da tat Go loi USB" in a["log"],
   {k: a[k] for k in ("rc", "settings", "props", "aos", "aos_alive", "err")})

# b) AOM=1 nhưng không có thư mục game
b_ = run_case(aom=1, aop=[GAME_PKG], has_game=False)
ck("b. AOM=1 nhưng không có thư mục game → không đụng gì (adb_enabled=1, không có cbguard.aos)",
   b_["rc"] == 0 and b_["settings"].get("global.adb_enabled") == "1" and b_["aos"] is None, b_)

# c) AOM=0 dù có game
c = run_case(aom=0, aop=[GAME_PKG], has_game=True)
ck("c. AOM=0 dù có thư mục game → không đụng gì",
   c["rc"] == 0 and c["settings"].get("global.adb_enabled") == "1" and c["aos"] is None, c)

# d) AOM=2 không cần game
d_ = run_case(aom=2, aop=[], has_game=False)
ck("d. AOM=2 không cần game → vẫn tắt thật Gỡ lỗi USB + chạy adbd riêng",
   d_["rc"] == 0 and d_["settings"].get("global.adb_enabled") == "0"
   and d_["aos"] == f"{d_['aos_pid']} {BOOT_ID}" and d_["aos_alive"]
   and "da tat Go loi USB" in d_["log"], d_)

# e) Không có ESTABLISHED (máy chủ không nối)
e_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, established=False)
ck("e. Không có dòng ESTABLISHED (máy chủ không nối) → không tắt",
   e_["rc"] == 0 and e_["settings"].get("global.adb_enabled") == "1" and e_["aos"] is None, e_)

# f) sdk=31
f_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, sdk=31)
ck("f. sdk=31 → không tắt + nhật ký « chua ho tro »",
   f_["rc"] == 0 and f_["settings"].get("global.adb_enabled") == "1"
   and f_["aos"] is None and "chua ho tro" in f_["log"], f_)

# g) Không có eth0 IPv4
g_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, eth_ipv4=False)
ck("g. Không có eth0 IPv4 → không tắt",
   g_["rc"] == 0 and g_["settings"].get("global.adb_enabled") == "1" and g_["aos"] is None, g_)

# h) Có dev/.cb_adbwd/bpid
h_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, bpid=True)
ck("h. Có dev/.cb_adbwd/bpid → không tắt",
   h_["rc"] == 0 and h_["settings"].get("global.adb_enabled") == "1" and h_["aos"] is None, h_)

# i) adbd riêng giả hỏng
i_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, adbd_broken=True)
ck("i. adbd riêng giả hỏng → tự trả lại (adb_enabled=1, port 5555, xoá cbguard.aos, nhật ký « khong bat duoc »)",
   i_["rc"] == 0 and i_["settings"].get("global.adb_enabled") == "1"
   and i_["props"].get("service.adb.tcp.port") == "5555"
   and i_["aos"] is None and "khong bat duoc" in i_["log"], i_)

# j) Đang ở chế độ AO mà chạy bản AOM=0 (như remove_guard)
j_ = run_case(pre_spawn=True, aom=0, aop=[], has_game=True, adb_enabled="0", tcp_port="", sys_adbd=False)
ck("j. Đang ở chế độ AO mà chạy AOM=0 → trả adb_enabled=1, port 5555, dừng adbd riêng, xoá cbguard.aos, nhật ký « da tat trong cau hinh »",
   j_["rc"] == 0 and j_["settings"].get("global.adb_enabled") == "1"
   and j_["props"].get("service.adb.tcp.port") == "5555"
   and not j_["pre_alive"] and j_["aos"] is None
   and "da tat trong cau hinh" in j_["log"], j_)

# k) cbguard.aos của lần khởi động trước (boot_id khác)
k_ = run_case(aom=1, aop=[GAME_PKG], has_game=False, adb_enabled="0",
              aos_content="99999 00000000-old0-0000-0000-000000000000\n")
ck("k. cbguard.aos của boot_id cũ → bị bỏ, keep_adb chạy như thường (adb_enabled=0 được bật lại 1)",
   k_["rc"] == 0 and k_["aos"] is None and k_["settings"].get("global.adb_enabled") == "1"
   and "bat lai Go loi USB" in k_["log"], k_)

# l) Hàm thuần adb_off_mode / adb_off_pkgs
m_ok = (
    rp.adb_off_mode(None) == 0
    and rp.adb_off_mode(False) == 0
    and rp.adb_off_mode(True) == 1
    and rp.adb_off_mode(0) == 0
    and rp.adb_off_mode(1) == 1
    and rp.adb_off_mode(2) == 2
    and rp.adb_off_mode(9) == 2
    and rp.adb_off_mode(-5) == 0
    and rp.adb_off_mode("1") == 1
    and rp.adb_off_mode("2") == 2
    and rp.adb_off_mode("sai") == 0
    and rp.adb_off_mode([]) == 0
)
p_mix = rp.adb_off_pkgs([
    'a.b";reboot;"', '$(x).y', 'khong_cham', 'com.game.one',
    'com.game.two', 'com.game.one', '1so.dau', 'a..b', 'a.' + 'x' * 120,
    None, 123,
])
p_str = rp.adb_off_pkgs("com.a.one, com.b.two; com.a.one\ncom.c.three")
p_50 = rp.adb_off_pkgs([f"com.pkg.g{i}" for i in range(50)])
p_ok = (
    p_mix == "com.game.one com.game.two"
    and p_str == "com.a.one com.b.two com.c.three"
    and rp.adb_off_pkgs(None) == ""
    and rp.adb_off_pkgs(42) == ""
    and rp.adb_off_pkgs({"a.b": 1}) == ""
    and len(p_50.split()) == 40
    and p_50.split()[0] == "com.pkg.g0"
    and p_50.split()[-1] == "com.pkg.g39"
    and rp.adb_off_pkgs(("com.t.a", "com.t.b")) == "com.t.a com.t.b"
    and rp.adb_off_pkgs({"com.s.a"}) == "com.s.a"
)
ck("l. Hàm thuần adb_off_mode / adb_off_pkgs (lọc chèn lệnh, không chấm, trùng, phẩy, None, tối đa 40 gói)",
   m_ok and p_ok, (m_ok, p_mix, p_str, len(p_50.split())))

# m) guard_script tĩnh + sh -n
gs_def = rp.guard_script(85, "SM-G965F", 60)
gs_0 = rp.guard_script(85, "SM-G965F", 60, True, 1, 0, [GAME_PKG])
gs_1 = rp.guard_script(85, "SM-G965F", 60, True, 1, 1, [GAME_PKG, "com.other.g2"])
gs_2 = rp.guard_script(85, "SM-G965F", 60, True, 1, 2, [GAME_PKG])
syn_ok = all(subprocess.run([SH, "-n"], input=g, capture_output=True, text=True).returncode == 0
             for g in (gs_def, gs_0, gs_1, gs_2))
ck("m. guard_script: không sót __AO, sh -n đạt mọi chế độ, AOM/AOP đúng, keep_adb & keep_lan_adb có chốt AO",
   syn_ok
   and all("__AO" not in g for g in (gs_def, gs_0, gs_1, gs_2))
   and re.search(r"^AOM=0$", gs_def, re.M) and re.search(r'^AOP=""$', gs_def, re.M)
   and re.search(r"^AOM=0$", gs_0, re.M) and re.search(r'^AOP=""$', gs_0, re.M)
   and re.search(r"^AOM=1$", gs_1, re.M) and re.search(rf'^AOP="{GAME_PKG} com\.other\.g2"$', gs_1, re.M)
   and re.search(r"^AOM=2$", gs_2, re.M) and re.search(r'^AOP=""$', gs_2, re.M)
   and 'keep_adb() {\n  [ "$AO" = 1 ] && return 0\n' in gs_def
   and 'keep_lan_adb() {\n  [ "$AO" = 1 ] && return 0\n' in gs_def
   and 'tat-adb=$AOM)"' in gs_def
   and 'n=0\nao_init\nwhile true; do\n  ao_tick\n' in gs_def,
   syn_ok)

# n) parse_guard_status + install_guard + last_guard
st_on = rp.parse_guard_status(f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nAOM=1\nAOP="com.a.b com.c.d "\nAO_RUN\nGUARD_ST\n')
st_off = rp.parse_guard_status(f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nAOM=0\nAOP=""\nGUARD_ST\n')
st_old = rp.parse_guard_status("GUARD_OK\ncbguard 26.12r1\nPCT=85\nNBP=60\nPG=1\nBAT=1\nGUARD_ST\n")
ps_ok = (
    st_on.get("ao") == 1 and st_on.get("aop") == "com.a.b com.c.d" and st_on.get("ao_on") is True
    and st_off.get("ao") == 0 and st_off.get("aop") == "" and st_off.get("ao_on") is False
    and "ao" not in st_old and "aop" not in st_old and "ao_on" not in st_old
)


def sim_install(cur_ao, cur_aop, dev_ao, dev_pkgs=()):
    cmds = []
    chunks = {}
    written_body = [""]
    cur = [cur_ao, cur_aop]

    def extract_b64(cmd):
        m1 = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", cmd)
        if m1:
            return base64.b64decode(m1.group(1)).decode("utf-8")
        m2 = re.search(r"\{ cat ([^;]+); rm -f [^}]+\} \| base64 -d", cmd)
        if m2:
            return base64.b64decode(chunks.get(m2.group(1), "")).decode("utf-8")
        return ""

    def sh(cmd, timeout=30):
        cmds.append(cmd)
        if "su -c id" in cmd:
            return 0, "uid=0(root)"
        m_up = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
        if m_up:
            data, op, path = m_up.group(1), m_up.group(2), m_up.group(3)
            chunks[path] = (chunks.get(path, "") + data) if op == ">>" else data
            return 0, "UP_OK\n"
        if "GUARD_ST" in cmd:
            return 0, (f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\n"
                       f'AOM={cur[0]}\nAOP="{cur[1]}"\nGUARD_ST\n')
        if "GW_OK" in cmd:
            body = extract_b64(cmd)
            written_body[0] = body
            ma = re.search(r"^AOM=(\d+)$", body, re.M)
            mp = re.search(r'^AOP="([^"]*)"$', body, re.M)
            cur[0] = int(ma.group(1)) if ma else 0
            cur[1] = mp.group(1) if mp else ""
            return 0, "GW_OK\n"
        if "KEEP_ST" in cmd:
            return 0, f"KEEP_OK\ncbkeep {rp.KEEP_V}\nKEEP_ST\n"
        return 0, ""

    dev = rp.Dev(sh, model="SM-G965F", log=lambda *a: None)
    dev._root = True
    dev.adb_off = dev_ao
    dev.adb_off_pkgs = dev_pkgs
    ok = dev.install_guard(85, "SM-G965F", 60, True, 1)
    return ok, written_body[0], dev.last_guard, cmds


ok_keep, wb_keep, lg_keep, c_keep = sim_install(1, GAME_PKG, None, ())
ok_chg, wb_chg, lg_chg, _ = sim_install(0, "", 1, [GAME_PKG, "com.g.two"])
ok_same, wb_same, lg_same, _ = sim_install(1, f"{GAME_PKG} com.g.two", 1, [GAME_PKG, "com.g.two"])
gs_cmd = next((x for x in c_keep if "GUARD_ST" in x), "")
ck("n. parse_guard_status + guard_status + install_guard (None giữ nguyên, 0→1 cài lại, khớp bỏ qua, gán last_guard)",
   ps_ok
   and ('grep -m1 \\"^AOM=\\"' in gs_cmd or 'grep -m1 "^AOM="' in gs_cmd)
   and ('grep -m1 \\"^AOP=\\"' in gs_cmd or 'grep -m1 "^AOP="' in gs_cmd)
   and rp.GUARD_AOS in gs_cmd and "AO_RUN" in gs_cmd
   and ok_keep and wb_keep == "" and lg_keep is not None and lg_keep.get("ao") == 1 and lg_keep.get("aop") == GAME_PKG
   and ok_chg and wb_chg != "" and re.search(r"^AOM=1$", wb_chg, re.M) is not None
   and re.search(rf'^AOP="{GAME_PKG} com\.g\.two"$', wb_chg, re.M) is not None
   and lg_chg is not None and lg_chg.get("ao") == 1 and lg_chg.get("aop") == f"{GAME_PKG} com.g.two"
   and ok_same and wb_same == "" and lg_same is not None and lg_same.get("ao") == 1,
   (ps_ok, ok_keep, bool(wb_keep), lg_keep, ok_chg, bool(wb_chg), lg_chg, ok_same, bool(wb_same)))

# o) remove_guard
rm_cmds = []
rm_chunks = {}


def sh_rm(cmd, timeout=30):
    rm_cmds.append(cmd)
    if "su -c id" in cmd:
        return 0, "uid=0(root)"
    m_up = re.search(r"printf %s ([A-Za-z0-9+/=]+) (>>|>) (\S+) && echo UP_OK", cmd)
    if m_up:
        data, op, path = m_up.group(1), m_up.group(2), m_up.group(3)
        rm_chunks[path] = (rm_chunks.get(path, "") + data) if op == ">>" else data
        return 0, "UP_OK\n"
    if "GR_OK" in cmd:
        return 0, "GR_OK"
    return 0, ""


dv = rp.Dev(sh_rm, model="SM-G965F", log=lambda *a: None)
dv._root = True
ok_rm = dv.remove_guard()
rm_line = next((x for x in rm_cmds if "GR_OK" in x), "")
m1 = re.search(r"echo ([A-Za-z0-9+/=]+) \| base64 -d", rm_line)
m2 = re.search(r"\{ cat ([^;]+); rm -f [^}]+\} \| base64 -d", rm_line)
rm_body = (base64.b64decode(m1.group(1)).decode("utf-8") if m1
           else base64.b64decode(rm_chunks.get(m2.group(1), "")).decode("utf-8") if m2 else "")
ck("o. remove_guard: thân script AOM=0, lệnh rm -f có cbguard.aos và cbguard.aoenv",
   ok_rm and re.search(r"^AOM=0$", rm_body, re.M) is not None and re.search(r'^AOP=""$', rm_body, re.M) is not None
   and f" {rp.GUARD_AOS} " in rm_line and f" {rp.GUARD_AOE} " in rm_line,
   rm_line[:240])

# p) realphone.py không lẫn lộn kiểu xuống dòng + không BOM + cb-gen + GUARD_VER
src = open(os.path.join(R, "windows", "realphone.py"), "rb").read()
cg = int(re.search(rb"# cb-gen: (\d+)", src).group(1))
ck("p. realphone.py không lẫn lộn CRLF/LF, không BOM + cb-gen ≥ 2027010103 + GUARD_VER == 01.01r3",
   src.count(b"\r\n") in (0, src.count(b"\n")) and not src.startswith(b"\xef\xbb\xbf")
   and cg >= 2027010103 and rp.GUARD_VER in ("01.01r3", "01.01r4", "02.01r1"),
   (src.count(b"\n"), src.count(b"\r\n"), cg, rp.GUARD_VER))


# q) ROM MOD, AOM=1 + có game, rom="running", oem="1"
q_ = run_case(aom=1, aop=[GAME_PKG], has_game=True, rom="running", oem="1")
ck("q. ROM MOD + AOM=1 + có game, oem=1 → dừng cb_guard (ctl.stop), adb_enabled=0, log đúng, không gọi service/pm restriction",
   q_["rc"] == 0
   and q_["settings"].get("global.adb_enabled") == "0"
   and q_["props"].get("init.svc.cb_guard") == "stopped"
   and "ctl.stop cb_guard" in q_["svc"]
   and "ctl.start cb_guard" not in q_["svc"]
   and "tam dung dich vu cb_guard" in q_["log"]
   and q_["service"].strip() == ""
   and "set-user-restriction" not in q_["pm"],
   (q_["rc"], q_["settings"], q_["props"], q_["svc"], q_["service"], q_["pm"], q_["log"][-200:]))

# r) Đang ở chế độ AO + AOM=0, rom="stopped"
r_ = run_case(pre_spawn=True, aom=0, aop=[], has_game=True, adb_enabled="0", tcp_port="", sys_adbd=False, rom="stopped")
ck("r. Đang ở chế độ AO + AOM=0, rom=stopped → adb_enabled=1, cho cb_guard chạy lại (ctl.start), log đúng",
   r_["rc"] == 0
   and r_["settings"].get("global.adb_enabled") == "1"
   and r_["props"].get("init.svc.cb_guard") == "running"
   and "ctl.start cb_guard" in r_["svc"]
   and "cho dich vu cb_guard chay lai" in r_["log"],
   (r_["rc"], r_["settings"], r_["props"], r_["svc"], r_["log"][-200:], r_["err"]))

# r2) Đang ở chế độ AO + AOM=1 + có game + established, rom="running" + adb_enabled="1"
r2_ = run_case(pre_spawn=True, aom=1, aop=[GAME_PKG], has_game=True, established=True,
               adb_enabled="1", tcp_port="", sys_adbd=False, rom="running")
ck("r2. Đang ở chế độ AO + AOM=1 + có game + established, rom=running + adb_enabled=1 → dừng lại cb_guard, adb_enabled=0, adbd riêng vẫn sống",
   r2_["rc"] == 0
   and r2_["props"].get("init.svc.cb_guard") == "stopped"
   and r2_["settings"].get("global.adb_enabled") == "0"
   and r2_["pre_alive"],
   (r2_["rc"], r2_["settings"], r2_["props"], r2_["pre_alive"], r2_["svc"], r2_["err"]))

# s) cbguard.aos của boot_id cũ, rom="stopped"
s_ = run_case(aom=1, aop=[GAME_PKG], has_game=False, adb_enabled="0",
              aos_content="99999 00000000-old0-0000-0000-000000000000\n", rom="stopped")
ck("s. cbguard.aos của boot_id cũ, rom=stopped → ao_init cho cb_guard chạy lại (init.svc.cb_guard == running)",
   s_["rc"] == 0 and s_["props"].get("init.svc.cb_guard") == "running",
   (s_["rc"], s_["settings"], s_["props"], s_["svc"], s_["err"]))

# t) ROM MOD + oem=0 → giữ hộ Mở khoá OEM; không phải ROM MOD + oem=0 → không gọi service
t_rom = run_case(aom=1, aop=[GAME_PKG], has_game=True, rom="running", oem="0")
t_no = run_case(aom=1, aop=[GAME_PKG], has_game=True, rom="", oem="0")
ck("t. ROM MOD + oem=0 → service.log đúng « service call oem_lock 4 i32 1 » + pm gỡ restriction + log; không phải ROM MOD + oem=0 → rỗng",
   t_rom["rc"] == 0 and t_rom["service"].strip() == "service call oem_lock 4 i32 1"
   and "pm set-user-restriction no_factory_reset 0" in t_rom["pm"]
   and "pm set-user-restriction no_oem_unlock 0" in t_rom["pm"]
   and "Mo khoa OEM" in t_rom["log"] and "bat lai" in t_rom["log"]
   and t_no["rc"] == 0 and t_no["service"].strip() == ""
   and "set-user-restriction" not in t_no["pm"]
   and "cb_guard" not in t_no["svc"],
   (t_rom["rc"], t_rom["service"], t_rom["pm"], t_rom["log"][-200:], t_no["rc"], t_no["service"], t_no["pm"], t_no["svc"]))

# u) Kiểm tĩnh ROM MOD trên guard_script
gs_u = rp.guard_script(85, "SM-G965N", 60, True, 0, 1, [GAME_PKG])
m_on = re.search(r"(?ms)^ao_on\(\) \{.*?^\}", gs_u)
m_off = re.search(r"(?ms)^ao_off\(\) \{.*?^\}", gs_u)
m_init = re.search(r"(?ms)^ao_init\(\) \{.*?^\}", gs_u)
m_clean = re.search(r"(?ms)^ao_clean\(\) \{.*?^\}", gs_u)
b_on = m_on.group(0) if m_on else ""
b_off = m_off.group(0) if m_off else ""
b_init = m_init.group(0) if m_init else ""
b_clean = m_clean.group(0) if m_clean else ""
ck("u. Kiểm tĩnh guard_script ROM MOD: ctl.stop/ctl.start cb_guard mỗi cái 1 lần; không kill -STOP/pgrep; thứ tự ao_rom trong ao_on/ao_off/ao_init/ao_clean",
   gs_u.count("setprop ctl.stop cb_guard") == 1
   and gs_u.count("setprop ctl.start cb_guard") == 1
   and "kill -STOP" not in gs_u
   and "cb_rommod.sh [g]uard" not in gs_u
   and "ao_rom stop" in b_on and "settings put global adb_enabled 0" in b_on
   and b_on.index("ao_rom stop") < b_on.index("settings put global adb_enabled 0")
   and "ao_rom start" in b_off and "settings put global adb_enabled 1" in b_off
   and b_off.index("ao_rom start") > b_off.index("settings put global adb_enabled 1")
   and "ao_rom start" in b_init
   and "ao_rom stop" in b_clean
   and re.search(r"(?:re)?setprop\b[^\n]*oem_unlock", gs_u) is None,
   (gs_u.count("setprop ctl.stop cb_guard"), gs_u.count("setprop ctl.start cb_guard"), bool(b_on), bool(b_off), bool(b_init), bool(b_clean)))

print(f"\nKẾT QUẢ test_0101r1_adb_off: {n_ok[0]}/{n_ok[0] + len(bad)} ĐẠT ({len(bad)} LỖI)")
sys.exit(1 if bad else 0)

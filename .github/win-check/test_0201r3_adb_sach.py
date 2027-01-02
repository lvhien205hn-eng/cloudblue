# -*- coding: utf-8 -*-
"""02/01r3 · #170/#171 (chỉ máy thật, KHÔNG đụng Cloud Phone):
Tắt sạch sâu dấu « Gỡ lỗi USB (ADB) » còn lại trong bộ nhớ (persist.adb.tcp.port, persist.sys.usb.config,
development_settings_enabled) bằng `resetprop -n`, giữ nguyên trên đĩa (/data/property/persistent_properties)
để khởi động lại máy vẫn có lại Gỡ lỗi USB + cổng 5555.
"""
import ast
import base64
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import types

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [os.path.join(R, "windows"), os.path.join(R, "realphone")]

import realphone as rp
import realtools as rt
import reallan

bad = []
n_ok = [0]


def ck(name, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + name, "" if ok else repr(more), flush=True)
    if ok:
        n_ok[0] += 1
    else:
        bad.append(name)


SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"
DASH = shutil.which("dash")
REAL_SLEEP = "/usr/bin/sleep" if os.name == "nt" else (shutil.which("sleep") or "/bin/sleep")
BOOT_ID = "11111111-2222-3333-4444-555555555555"
TCP_HDR = "  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode\n"
TCP_EST = "   1: 0A00000A:15B3 0A000001:C350 01 00000000:00000000 00:00000000 00000000     0        0 12345 1 0000000000000000 20 4 0 10 -1\n"
TCP_LIS = "  0: 00000000:15B3 00000000:0000 0A 00000000:00000000 00:00000000 00:00000000     0        0 99999 1 0000000000000000 100 0 0 10 0\n"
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


def encode_ppf(items: dict) -> bytes:
    """Tạo tệp /data/property/persistent_properties dạng protobuf nhị phân thật:
    \\n<len>\\n<nlen>tên\\x12<vlen>giá trị"""
    chunks = []
    for k, v in items.items():
        kb = str(k).encode("utf-8")
        vb = str(v).encode("utf-8")
        body = b"\n" + bytes([len(kb)]) + kb + b"\x12" + bytes([len(vb)]) + vb
        chunks.append(b"\n" + bytes([len(body)]) + body)
    return b"".join(chunks)


def disk_has_both(ppf_path: str) -> bool:
    if not os.path.exists(ppf_path):
        return False
    raw = open(ppf_path, "rb").read()
    has_p = re.search(rb"persist\.adb\.tcp\.port..5555", raw) is not None
    has_u = re.search(rb"persist\.sys\.usb\.config..[a-z_,]*adb", raw) is not None
    return has_p and has_u


def make_env(aom=1, aop=(GAME_PKG,), aod=1, has_game=True, established=True, sdk=29, eth_ipv4=True,
             adb_enabled="1", dev_enabled="1", tcp_port="5555", persist_port="5555",
             persist_usb="mtp,adb", sys_usb="mtp", usb_state="mtp", init_adbd="stopped",
             aos_content=None, aoh_content=None, sys_adbd=True, boot_id=BOOT_ID,
             disk_props=None, disk_ro=False, has_resetprop=True, rp_n_noop=False,
             no_mkfifo=False, sleep_s="0.05"):
    d = tempfile.mkdtemp(prefix="cbg_aod_")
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
    os.makedirs(os.path.join(d, "data", "property"), exist_ok=True)
    w("proc/sys/kernel/random/boot_id", boot_id)
    w("proc/cmdline", "androidboot.hardware=qcom")
    w("sys/class/power_supply/battery/temp", "300")
    w("proc/net/tcp", TCP_HDR + (TCP_EST if established else ""))
    w("sys/class/net/eth0/carrier", "1")
    w("sys/class/net/eth0/operstate", "up")
    if has_game:
        os.makedirs(os.path.join(d, "data", "data", GAME_PKG), exist_ok=True)
    if aos_content is not None:
        w("data/adb/cbguard.aos", aos_content)
    if aoh_content is not None:
        w("data/adb/cbguard.aoh", aoh_content)

    # Đĩa persistent_properties (dạng nhị phân protobuf thật) + bảng phụ disk.kv để setprop cập nhật lại tệp nhị phân
    if disk_props is None:
        disk_props = {"persist.adb.tcp.port": "5555", "persist.sys.usb.config": "mtp,adb"}
    if disk_props:
        w("disk.kv", "".join(f"{k}={v}\n" for k, v in disk_props.items()))
        w("data/property/persistent_properties", encode_ppf(disk_props))
    else:
        w("disk.kv", "")
    if disk_ro:
        w("disk.ro", "1")
    if rp_n_noop:
        w("rp_n.noop", "1")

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

    w("settings.kv", f"global.adb_enabled={adb_enabled}\nglobal.adb_wifi_enabled=0\nglobal.development_settings_enabled={dev_enabled}\n")
    w("props.kv", (
        f"sys.boot_completed=1\n"
        f"ro.build.version.sdk={sdk}\n"
        f"init.svc.adbd={init_adbd}\n"
        f"sys.usb.config={sys_usb}\n"
        f"sys.usb.state={usb_state}\n"
        f"persist.adb.tcp.port={persist_port}\n"
        f"service.adb.tcp.port={tcp_port}\n"
        f"persist.sys.usb.config={persist_usb}\n"
    ))

    # system/bin/adbd giả: ghi lại cổng persist.adb.tcp.port thấy được lúc khởi động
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
p_seen=""
if [ -f "$R0/props.kv" ]; then
  while IFS= read -r ln; do
    case "$ln" in persist.adb.tcp.port=*) p_seen="${{ln#*=}}"; break ;; esac
  done < "$R0/props.kv"
fi
printf '%s\\n' "$p_seen" >> "$R0/adbd.ports"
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

    for n in ("device_config", "dumpsys", "magisk", "logcat"):
        stub(n, "exit 0")
    if no_mkfifo:
        stub("mkfifo", "exit 1")
    stub("pm", "exit 0")
    stub("setsid", 'exec "$@"')
    stub("runcon", 'shift\nexec "$@"')
    stub("stop", 'echo "stop $*" >> "$CBG_ROOT/svc.log"\nexit 0')
    stub("start", 'echo "start $*" >> "$CBG_ROOT/svc.log"\nexit 0')
    stub("sleep", f'"{REAL_SLEEP}" {sleep_s}')
    stub("pidof", 'if [ "$1" = adbd ]; then cat "$CBG_ROOT/pidof.list" 2>/dev/null; fi\nexit 0')
    stub("ip", 'echo "    inet 10.0.0.5/24 brd 10.0.0.255 scope global eth0"' if eth_ipv4 else "exit 0")
    stub("getprop", r'''f="$CBG_ROOT/props.kv"
[ -f "$f" ] || exit 0
while IFS= read -r ln; do
  case "$ln" in "$1="*) printf '%s\n' "${ln#*=}"; exit 0 ;; esac
done < "$f"
exit 0''')

    # setprop: ghi props.kv; nếu persist.* và đĩa không bị khoá (disk.ro) thì ghi cả persistent_properties dạng nhị phân thật
    stub("setprop", r'''f="$CBG_ROOT/props.kv"
k="$1"; v="$2"
printf 'setprop %s %s\n' "$k" "$v" >> "$CBG_ROOT/sp.log"
t="$f.tmp.$$"
: > "$t"
if [ -f "$f" ]; then
  while IFS= read -r ln; do
    case "$ln" in "$k="*) ;; *) printf '%s\n' "$ln" >> "$t" ;; esac
  done < "$f"
fi
printf '%s=%s\n' "$k" "$v" >> "$t"
mv -f "$t" "$f"
case "$k" in
  persist.*)
    if [ ! -f "$CBG_ROOT/disk.ro" ]; then
      df="$CBG_ROOT/disk.kv"
      dt="$df.tmp.$$"
      : > "$dt"
      if [ -f "$df" ]; then
        while IFS= read -r ln; do
          case "$ln" in "$k="*) ;; *) printf '%s\n' "$ln" >> "$dt" ;; esac
        done < "$df"
      fi
      printf '%s=%s\n' "$k" "$v" >> "$dt"
      mv -f "$dt" "$df"
      ppf="$CBG_ROOT/data/property/persistent_properties"
      pt="$ppf.tmp.$$"
      : > "$pt"
      while IFS= read -r ln; do
        case "$ln" in *=*) ;; *) continue ;; esac
        pk="${ln%%=*}"; pv="${ln#*=}"
        nl=${#pk}; vl=${#pv}; bl=$((nl + vl + 4))
        bo=$(printf '%03o' "$bl"); no=$(printf '%03o' "$nl"); vo=$(printf '%03o' "$vl")
        printf "\n\\${bo}\n\\${no}%s\022\\${vo}%s" "$pk" "$pv" >> "$pt"
      done < "$df"
      mv -f "$pt" "$ppf"
    fi
    ;;
esac
exit 0''')

    if has_resetprop:
        # resetprop giả: CHỈ sửa props.kv (bộ nhớ), KHÔNG đụng đĩa persistent_properties
        stub("resetprop", r'''f="$CBG_ROOT/props.kv"
echo "resetprop $*" >> "$CBG_ROOT/rp.log"
if [ "$1" = "-w" ]; then exit 0; fi
if [ "$1" = "--delete" ]; then
  k="$2"
  t="$f.tmp.$$"
  : > "$t"
  if [ -f "$f" ]; then
    while IFS= read -r ln; do
      case "$ln" in "$k="*) ;; *) printf '%s\n' "$ln" >> "$t" ;; esac
    done < "$f"
  fi
  mv -f "$t" "$f"
  exit 0
fi
if [ "$1" = "-n" ]; then shift; fi
k="$1"; v="$2"
if [ -f "$CBG_ROOT/rp_n.noop" ] && [ "$k" = "persist.adb.tcp.port" ] && [ -z "$v" ]; then
  exit 0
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
        fp.write(rp.guard_script(85, "SM-G965F", 60, True, 0, aom, aop, adb_sach=aod))
    return d, ds, s, b


def run_once(pre_spawn=False, pre_aoh=False, **kw):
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
        if pre_aoh:
            with open(os.path.join(d, "data", "adb", "cbguard.aoh"), "w", encoding="utf-8", newline="\n") as fp:
                fp.write(f"{BOOT_ID}\n")

        r = subprocess.run([SH, to_sh_path(s)], env=env, capture_output=True, text=True, timeout=45, stdin=subprocess.DEVNULL)

        def rd(rel):
            f = os.path.join(d, *rel.split("/"))
            return open(f, encoding="utf-8", errors="replace").read() if os.path.exists(f) else None

        aos = rd("data/adb/cbguard.aos")
        aos_pid = aos.strip().split()[0] if aos and aos.strip() else ""
        if aos_pid:
            pids_to_kill.append(aos_pid)
        props = read_kv(os.path.join(d, "props.kv"))
        settings = read_kv(os.path.join(d, "settings.kv"))
        aov_str = "|".join([
            props.get("init.svc.adbd", ""),
            props.get("sys.usb.config", ""),
            props.get("sys.usb.state", ""),
            props.get("persist.sys.usb.config", ""),
            props.get("service.adb.tcp.port", ""),
            props.get("persist.adb.tcp.port", ""),
            settings.get("global.adb_enabled", ""),
            settings.get("global.adb_wifi_enabled", ""),
            settings.get("global.development_settings_enabled", ""),
        ])
        return {
            "rc": r.returncode,
            "err": r.stderr.strip()[-300:],
            "settings": settings,
            "props": props,
            "signs": rp.adb_signs(aov_str),
            "disk_ok": disk_has_both(os.path.join(d, "data", "property", "persistent_properties")),
            "aos": aos.strip() if aos is not None else None,
            "aos_pid": aos_pid,
            "aos_alive": sh_pid_alive(aos_pid) if aos_pid else False,
            "aoh": os.path.exists(os.path.join(d, "data", "adb", "cbguard.aoh")),
            "pre_pid": pre_pid,
            "pre_alive": sh_pid_alive(pre_pid) if pre_pid else False,
            "adbd_ports": (rd("adbd.ports") or "").splitlines(),
            "log": rd("data/adb/cbguard.log") or "",
            "rp_log": rd("rp.log") or "",
        }
    finally:
        for p in pids_to_kill:
            sh_kill(p)
        shutil.rmtree(d, ignore_errors=True)


print(f"cbguard {rp.GUARD_VER} · GUARD_AOH={rp.GUARD_AOH} · sh={SH} · dash={DASH}", flush=True)

# (1) Bật lần đầu AOD=1 → 6 thuộc tính sạch, dev=0, đĩa còn 5555 + adb, tiến trình riêng sống, có AOH
c1 = run_once(aom=1, aod=1, has_game=True)
ck("1. Bật lần đầu AOD=1 → 6 thuộc tính sạch + dev=0, đĩa còn 5555 + adb, tiến trình riêng sống, có AOH",
   c1["rc"] == 0
   and c1["signs"] == []
   and c1["props"].get("persist.adb.tcp.port") == ""
   and c1["props"].get("persist.sys.usb.config") == "mtp"
   and c1["props"].get("service.adb.tcp.port") == ""
   and c1["settings"].get("global.adb_enabled") == "0"
   and c1["settings"].get("global.development_settings_enabled") == "0"
   and c1["disk_ok"]
   and c1["aos_alive"]
   and c1["aoh"]
   and c1["log"].count("da xoa dau ADB con lai trong bo nho") == 1,
   c1)

# (1b) Fallback resetprop --delete khi resetprop -n không xoá được persist.adb.tcp.port
c1b = run_once(aom=1, aod=1, has_game=True, rp_n_noop=True)
ck("1b. Fallback resetprop --delete khi resetprop -n chưa xoá được persist.adb.tcp.port",
   c1b["rc"] == 0 and c1b["signs"] == [] and "resetprop --delete persist.adb.tcp.port" in c1b["rp_log"] and c1b["disk_ok"],
   (c1b["signs"], c1b["rp_log"]))

# (2) AOD=0 → hành vi cũ y nguyên
c2 = run_once(aom=1, aod=0, has_game=True)
ck("2. AOD=0 → hành vi cũ y nguyên (persist.sys.usb.config=mtp,adb; persist.adb.tcp.port=5555; không có AOH)",
   c2["rc"] == 0
   and c2["props"].get("persist.sys.usb.config") == "mtp,adb"
   and c2["props"].get("persist.adb.tcp.port") == "5555"
   and c2["settings"].get("global.adb_enabled") == "0"
   and c2["settings"].get("global.development_settings_enabled") == "1"
   and not c2["aoh"]
   and c2["aos_alive"],
   c2)

# (3) Đĩa không ghi được → KHÔNG giấu, log đúng 1 lần (chạy nhiều nhịp để kiểm AOHW)
d3, ds3, s3, b3 = make_env(aom=1, aod=1, has_game=True, disk_props={}, disk_ro=True,
                           adb_enabled="0", tcp_port="", sys_adbd=False, no_mkfifo=True, sleep_s="0.01")
p3_kill = []
try:
    env3 = dict(os.environ, CBG_ROOT=ds3,
                PATH=b3 + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
    pr3 = subprocess.run([SH, "-c", f'"{ds3}/system/bin/adbd" </dev/null >/dev/null 2>&1 & echo $!'],
                         env=env3, capture_output=True, text=True, timeout=15)
    pp3 = pr3.stdout.strip()
    p3_kill.append(pp3)
    for _ in range(30):
        if os.path.exists(os.path.join(d3, "proc", pp3, "stat")):
            break
        time.sleep(0.05)
    open(os.path.join(d3, "data", "adb", "cbguard.aos"), "w", encoding="utf-8", newline="\n").write(f"{pp3} {BOOT_ID}\n")
    proc3 = subprocess.Popen([SH, to_sh_path(s3)], env=env3, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    log3_path = os.path.join(d3, "data", "adb", "cbguard.log")
    for _ in range(160):
        if os.path.exists(log3_path) and "chua giau duoc: cau hinh cong 5555 chua nam tren dia" in open(log3_path, encoding="utf-8", errors="replace").read():
            break
        time.sleep(0.05)
    time.sleep(0.4)
    proc3.terminate()
    try:
        proc3.wait(timeout=5)
    except Exception:
        proc3.kill()
    for pf_name in ("cbguard.pid", "cbguard.wpid", "cbguard.lpid"):
        pf3 = os.path.join(d3, "data", "adb", pf_name)
        if os.path.exists(pf3):
            p3_kill.append(open(pf3).read().strip())
    props3 = read_kv(os.path.join(d3, "props.kv"))
    log3 = open(log3_path, encoding="utf-8", errors="replace").read() if os.path.exists(log3_path) else ""
    aoh3 = os.path.exists(os.path.join(d3, "data", "adb", "cbguard.aoh"))
    ck("3. Đĩa không ghi được → KHÔNG giấu (giữ 5555 + mtp,adb trong bộ nhớ), không có AOH, log đúng 1 lần",
       props3.get("persist.adb.tcp.port") == "5555"
       and props3.get("persist.sys.usb.config") == "mtp,adb"
       and not aoh3
       and log3.count("chua giau duoc: cau hinh cong 5555 chua nam tren dia") == 1,
       (props3, aoh3, log3))
finally:
    for p in p3_kill:
        sh_kill(p)
    shutil.rmtree(d3, ignore_errors=True)

# (3b) Đĩa không ghi được: chạy nhiều vòng ao_hide trong cùng 1 tiến trình chỉ gọi setprop đúng 1 lượt (AOHX giãn 10 phút = 1200 nhịp)
d3b, ds3b, s3b, b3b = make_env(aom=1, aod=1, has_game=True, disk_props={}, disk_ro=True,
                               adb_enabled="0", tcp_port="", sys_adbd=False)
try:
    env3b = dict(os.environ, CBG_ROOT=ds3b, CBG_ONCE="1",
                 PATH=b3b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
    s3b_src = open(s3b, encoding="utf-8").read()
    defs3b = s3b_src[:s3b_src.index('[ -z "$CBG_ONCE" ] && start_watch')]
    harness3b = os.path.join(d3b, "test_aohx.sh")
    with open(harness3b, "w", encoding="utf-8", newline="\n") as fp:
        fp.write(defs3b + """
AO=1; n=0
ao_hide; r0=$?
n=10; ao_hide; r1=$?
n=20; ao_hide; r2=$?
n=60; ao_hide du; r3=$?
n=120; ao_hide du; r4=$?
n=1190; ao_hide; r5=$?
c1=$(grep -c '^setprop persist\\.' "$CBG_ROOT/sp.log" 2>/dev/null || echo 0)
aohx1=$AOHX
n=1200; ao_hide; r6=$?
c2=$(grep -c '^setprop persist\\.' "$CBG_ROOT/sp.log" 2>/dev/null || echo 0)
aohx2=$AOHX
rm -f "$CBG_ROOT/disk.ro"
n=2400; ao_hide; r7=$?
aohx3=$AOHX
printf 'RES %s %s %s %s %s %s | c1=%s aohx1=%s r6=%s c2=%s aohx2=%s r7=%s aohx3=%s\\n' "$r0" "$r1" "$r2" "$r3" "$r4" "$r5" "$c1" "$aohx1" "$r6" "$c2" "$aohx2" "$r7" "$aohx3"
""")
    res3b = subprocess.run([SH, to_sh_path(harness3b)], env=env3b, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
    out3b = res3b.stdout.strip()
    props3b = read_kv(os.path.join(d3b, "props.kv"))
    log3b = open(os.path.join(d3b, "data", "adb", "cbguard.log"), encoding="utf-8", errors="replace").read() if os.path.exists(os.path.join(d3b, "data", "adb", "cbguard.log")) else ""
    aoh3b = os.path.exists(os.path.join(d3b, "data", "adb", "cbguard.aoh"))
    ck("3b. AOHX: đĩa không ghi được chạy nhiều vòng ao_hide trong cùng 1 tiến trình chỉ gọi setprop đúng 1 lượt (c1=2), đủ 1200 nhịp mới thử lại, đạt thì AOHX=0",
       res3b.returncode == 0
       and "RES 1 1 1 1 1 1 | c1=2 aohx1=1200 r6=1 c2=4 aohx2=2400 r7=0 aohx3=0" in out3b
       and aoh3b
       and props3b.get("persist.adb.tcp.port") == ""
       and props3b.get("persist.sys.usb.config") == "mtp"
       and disk_has_both(os.path.join(d3b, "data", "property", "persistent_properties"))
       and log3b.count("chua giau duoc: cau hinh cong 5555 chua nam tren dia") == 1,
       (res3b.returncode, out3b, res3b.stderr.strip(), props3b, aoh3b, log3b))
finally:
    shutil.rmtree(d3b, ignore_errors=True)

# (4) Không có resetprop → không giấu, không lỗi
c4 = run_once(aom=1, aod=1, has_game=True, has_resetprop=False)
c4_real_err = [ln for ln in c4["err"].splitlines() if ln.strip() and not ("/proc/" in ln and "No such file or directory" in ln)]
ck("4. Không có resetprop → không giấu, không lỗi, tiến trình riêng vẫn chạy",
   c4["rc"] == 0
   and c4["props"].get("persist.adb.tcp.port") == "5555"
   and c4["props"].get("persist.sys.usb.config") == "mtp,adb"
   and not c4["aoh"]
   and c4["aos_alive"]
   and c4_real_err == [],
   c4)

# (5) Tiến trình riêng chết → dựng lại được (tạm đặt 5555 cho adbd) rồi giấu lại
d5, ds5, s5, b5 = make_env(aom=1, aod=1, has_game=True, adb_enabled="0", dev_enabled="0",
                           tcp_port="", persist_port="", persist_usb="mtp", sys_adbd=False,
                           no_mkfifo=True, sleep_s="0.02")
p5_kill = []
try:
    env5 = dict(os.environ, CBG_ROOT=ds5,
                PATH=b5 + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""))
    pr5 = subprocess.run([SH, "-c", f'"{ds5}/system/bin/adbd" </dev/null >/dev/null 2>&1 & echo $!'],
                         env=env5, capture_output=True, text=True, timeout=15)
    pp5 = pr5.stdout.strip()
    p5_kill.append(pp5)
    for _ in range(30):
        if os.path.exists(os.path.join(d5, "proc", pp5, "stat")):
            break
        time.sleep(0.05)
    open(os.path.join(d5, "data", "adb", "cbguard.aos"), "w", encoding="utf-8", newline="\n").write(f"{pp5} {BOOT_ID}\n")
    open(os.path.join(d5, "data", "adb", "cbguard.aoh"), "w", encoding="utf-8", newline="\n").write(f"{BOOT_ID}\n")
    # Xoá log cổng lần khởi động trước để chỉ đo cổng lần dựng lại
    ap_f = os.path.join(d5, "adbd.ports")
    if os.path.exists(ap_f):
        os.remove(ap_f)
    proc5 = subprocess.Popen([SH, to_sh_path(s5)], env=env5, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL)
    log5_path = os.path.join(d5, "data", "adb", "cbguard.log")
    for _ in range(120):
        if os.path.exists(log5_path) and "chay ban" in open(log5_path, encoding="utf-8", errors="replace").read():
            break
        time.sleep(0.05)
    time.sleep(0.25)
    # Giết tiến trình adbd riêng
    sh_kill(pp5)
    shutil.rmtree(os.path.join(d5, "proc", pp5), ignore_errors=True)
    new_pid5 = ""
    for _ in range(400):
        if os.path.exists(os.path.join(d5, "data", "adb", "cbguard.aos")):
            txt = open(os.path.join(d5, "data", "adb", "cbguard.aos")).read().strip()
            cand = txt.split()[0] if txt else ""
            if cand and cand != pp5 and read_kv(os.path.join(d5, "props.kv")).get("persist.adb.tcp.port") == "":
                new_pid5 = cand
                break
        time.sleep(0.05)
    if new_pid5:
        p5_kill.append(new_pid5)
    alive5 = sh_pid_alive(new_pid5) if new_pid5 else False
    proc5.terminate()
    try:
        proc5.wait(timeout=5)
    except Exception:
        proc5.kill()
    for pf_name in ("cbguard.pid", "cbguard.wpid", "cbguard.lpid"):
        pf5 = os.path.join(d5, "data", "adb", pf_name)
        if os.path.exists(pf5):
            p5_kill.append(open(pf5).read().strip())
    props5 = read_kv(os.path.join(d5, "props.kv"))
    ports5 = open(ap_f).read().splitlines() if os.path.exists(ap_f) else []
    log5 = open(os.path.join(d5, "data", "adb", "cbguard.log"), encoding="utf-8", errors="replace").read() if os.path.exists(os.path.join(d5, "data", "adb", "cbguard.log")) else ""
    ck("5. Tiến trình riêng chết → ao_spawn đặt lại 5555 để dựng lại được, rồi ao_hide giấu lại",
       bool(new_pid5) and new_pid5 != pp5 and alive5
       and "5555" in ports5
       and props5.get("persist.adb.tcp.port") == ""
       and props5.get("persist.sys.usb.config") == "mtp"
       and disk_has_both(os.path.join(d5, "data", "property", "persistent_properties"))
       and "tien trinh dieu khien rieng da dung -> bat lai (lan 1)" in log5,
       (pp5, new_pid5, alive5, ports5, props5, log5))
finally:
    for p in p5_kill:
        sh_kill(p)
    shutil.rmtree(d5, ignore_errors=True)

# (6) Có ai setprop lại 5555 → vòng sau giấu lại
c6 = run_once(pre_spawn=True, pre_aoh=True, aom=1, aod=1, has_game=True,
              adb_enabled="0", dev_enabled="0", tcp_port="", persist_port="5555", persist_usb="mtp,adb", sys_adbd=False)
ck("6. Có ai setprop lại 5555 + mtp,adb → vòng sau giấu lại ngay, cùng pid adbd",
   c6["rc"] == 0
   and c6["signs"] == []
   and c6["props"].get("persist.adb.tcp.port") == ""
   and c6["props"].get("persist.sys.usb.config") == "mtp"
   and c6["aos_pid"] == c6["pre_pid"]
   and c6["pre_alive"]
   and c6["disk_ok"],
   c6)

# (7) ao_off trả bộ nhớ về 5555 + mtp,adb + dev=1 + adb_enabled=1 và xoá AOH
c7 = run_once(pre_spawn=True, pre_aoh=True, aom=0, aod=1, has_game=True,
              adb_enabled="0", dev_enabled="0", tcp_port="", persist_port="", persist_usb="mtp", sys_adbd=False)
ck("7. ao_off (AOM=0) trả bộ nhớ về 5555 + mtp,adb + dev=1 + adb_enabled=1, dừng adbd riêng, xoá AOH",
   c7["rc"] == 0
   and c7["props"].get("persist.adb.tcp.port") == "5555"
   and c7["props"].get("persist.sys.usb.config") == "mtp,adb"
   and c7["props"].get("service.adb.tcp.port") == "5555"
   and c7["settings"].get("global.development_settings_enabled") == "1"
   and c7["settings"].get("global.adb_enabled") == "1"
   and not c7["pre_alive"]
   and not c7["aoh"]
   and c7["aos"] is None,
   c7)

# (8) AOD 1→0 khi đang chạy: trả bộ nhớ, tiến trình riêng KHÔNG bị dựng lại (cùng pid)
c8 = run_once(pre_spawn=True, pre_aoh=True, aom=1, aod=0, has_game=True,
              adb_enabled="0", dev_enabled="0", tcp_port="", persist_port="", persist_usb="mtp", sys_adbd=False)
ck("8. AOD 1→0 khi đang chạy: trả bộ nhớ (5555 + mtp,adb + dev=1), xoá AOH, tiến trình riêng giữ nguyên cùng pid",
   c8["rc"] == 0
   and c8["props"].get("persist.adb.tcp.port") == "5555"
   and c8["props"].get("persist.sys.usb.config") == "mtp,adb"
   and c8["settings"].get("global.development_settings_enabled") == "1"
   and c8["settings"].get("global.adb_enabled") == "0"
   and not c8["aoh"]
   and c8["aos_pid"] == c8["pre_pid"]
   and c8["pre_alive"]
   and "tra lai nhu cu" in c8["log"],
   c8)

# (9) ao_init không nhận lại được → bộ nhớ được trả
c9 = run_once(aom=1, aod=1, has_game=False,
              aos_content="99999 00000000-old0-0000-0000-000000000000\n",
              aoh_content="00000000-old0-0000-0000-000000000000\n",
              adb_enabled="0", dev_enabled="0", tcp_port="", persist_port="", persist_usb="mtp", sys_adbd=False)
ck("9. ao_init không nhận lại được → ao_show trả bộ nhớ (5555 + mtp,adb) và xoá AOH",
   c9["rc"] == 0
   and c9["props"].get("persist.adb.tcp.port") == "5555"
   and c9["props"].get("persist.sys.usb.config") == "mtp,adb"
   and c9["settings"].get("global.development_settings_enabled") == "1"
   and c9["settings"].get("global.adb_enabled") == "1"
   and not c9["aoh"]
   and c9["aos"] is None,
   c9)

# (10) Hệ thống ghi đĩa mất chữ adb → ao_keep_disk ghi lại rồi giấu
c10 = run_once(pre_spawn=True, pre_aoh=True, aom=1, aod=1, has_game=True,
               disk_props={"persist.adb.tcp.port": "5555", "persist.sys.usb.config": "mtp"},
               adb_enabled="0", dev_enabled="0", tcp_port="", persist_port="", persist_usb="mtp", sys_adbd=False)
ck("10. Hệ thống ghi đĩa mất chữ adb → ao_keep_disk ghi lại 5555 + mtp,adb lên đĩa rồi ao_hide giấu lại bộ nhớ",
   c10["rc"] == 0
   and c10["disk_ok"]
   and c10["signs"] == []
   and c10["props"].get("persist.adb.tcp.port") == ""
   and c10["props"].get("persist.sys.usb.config") == "mtp"
   and c10["aoh"]
   and c10["pre_alive"],
   c10)

# (11) adb_signs: đủ tổ hợp, gồm "0"/"-1"/rỗng, thiếu cột, sai kiểu, thứ tự cột
ALL9 = [
    "init.svc.adbd", "sys.usb.config", "sys.usb.state", "persist.sys.usb.config",
    "service.adb.tcp.port", "persist.adb.tcp.port",
    "adb_enabled", "adb_wifi_enabled", "development_settings_enabled",
]
ck("11. adb_signs: đủ tổ hợp (sạch, 0/-1/rỗng, tất cả 9 cột, từng cột, thiếu cột, sai kiểu, đúng thứ tự)",
   rp.adb_signs("stopped|mtp|mtp|mtp||0|0|0|0") == []
   and rp.adb_signs("stopped|mtp|none|mtp|-1|0|null|null|0") == []
   and rp.adb_signs("stopped|mtp|mtp|mtp|0|-1|0|0|0") == []
   and rp.adb_signs("running|mtp,adb|adb|ptp,adb|5555|5555|1|1|1") == ALL9
   and rp.adb_signs("stopped|mtp|mtp|mtp,adb||5555|0|0|1") == ["persist.sys.usb.config", "persist.adb.tcp.port", "development_settings_enabled"]
   and rp.adb_signs("running|mtp|mtp,adb") == ["init.svc.adbd", "sys.usb.state"]
   and rp.adb_signs("||||5555") == ["service.adb.tcp.port"]
   and rp.adb_signs("") == []
   and rp.adb_signs(None) == []
   and rp.adb_signs(123) == []
   and rp.adb_signs(["running"]) == [],
   (rp.adb_signs("running|mtp,adb|adb|ptp,adb|5555|5555|1|1|1"),
    rp.adb_signs("stopped|mtp|mtp|mtp|-1|0|0|0|0")))

# (12) parse_guard_status có read/aod/ao_hid/ao_ro + guard_status lệnh su
st_clean = rp.parse_guard_status(
    f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nAOM=1\nAOP="com.a.b"\nAOD=1\nAO_RUN\nAO_HID\n'
    f'AOV=stopped|mtp|mtp|mtp|||0|0|0\nGUARD_ST\n'
)
st_leak = rp.parse_guard_status(
    f'GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\nAOM=1\nAOP=""\nAOD=0\nAO_RUN\n'
    f'AOV=stopped|mtp|mtp|mtp,adb||5555|0|0|1\nGUARD_ST\n'
)
st_fail = rp.parse_guard_status("")
st_old = rp.parse_guard_status("GUARD_OK\ncbguard 26.12r1\nPCT=85\nNBP=60\nPG=1\nBAT=1\nGUARD_ST\n")
gs_seen = []
dv_gs = rp.Dev(lambda c, t=15: (gs_seen.append(c), (0, ""))[1], model="SM-G965F", log=lambda *a: None)
dv_gs.guard_status()
gs_cmd = gs_seen[0] if gs_seen else ""
# Kiểm trong su -c '...' không có dấu nháy đơn lọt bên trong
gs_inner = gs_cmd[gs_cmd.index("su -c '") + 7:-1] if gs_cmd.startswith("su -c '") and gs_cmd.endswith("'") else None
ck("12. parse_guard_status (read/aod/ao_hid/ao_ro) + guard_status (AOD/AO_HID/AOV, chỉ nháy kép bên trong)",
   st_clean["read"] is True and st_clean["aod"] == 1 and st_clean["ao_hid"] is True and st_clean["ao_ro"] == []
   and st_leak["read"] is True and st_leak["aod"] == 0 and st_leak["ao_hid"] is False
   and st_leak["ao_ro"] == ["persist.sys.usb.config", "persist.adb.tcp.port", "development_settings_enabled"]
   and st_fail["read"] is False and "aod" not in st_fail and "ao_hid" not in st_fail and "ao_ro" not in st_fail
   and st_old["read"] is True and "aod" not in st_old and "ao_hid" not in st_old and "ao_ro" not in st_old
   and gs_inner is not None and "'" not in gs_inner
   and '^AOD=' in gs_inner and rp.GUARD_AOH in gs_inner and "AO_HID" in gs_inner
   and "AOV=" in gs_inner and gs_inner.rstrip().endswith("echo GUARD_ST"),
   (st_clean, st_leak, st_fail, gs_cmd[:240]))

# (13) _install_guard: adb_off None + không đọc được → False + không ghi; đổi adb_sach → cài lại; trùng → bỏ qua; remove_guard xoá AOH
def sim_ig(cur_aod, dev_ao, dev_sach, read_ok=True):
    cmds, chunks, written, logs = [], {}, [""], []
    cur = [1, GAME_PKG, cur_aod]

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
            if not read_ok:
                return 1, ""
            return 0, (f"GUARD_OK\ncbguard {rp.GUARD_VER}\nPCT=85\nNBP=60\nPG=1\nBAT=1\n"
                       f'AOM={cur[0]}\nAOP="{cur[1]}"\nAOD={cur[2]}\nRAMM=1\nRKP=""\nRAO=4\nGUARD_ST\n')
        if "GW_OK" in cmd:
            body = extract_b64(cmd)
            written[0] = body
            md = re.search(r"^AOD=(\d+)$", body, re.M)
            if md:
                cur[2] = int(md.group(1))
            return 0, "GW_OK\n"
        return 0, ""

    dv = rp.Dev(sh, model="SM-G965F", log=logs.append)
    dv._root = True
    dv.adb_off = dev_ao
    dv.adb_off_pkgs = (GAME_PKG,)
    dv.adb_sach = dev_sach
    ok = dv._install_guard(85, "SM-G965F", 60, True, 1)
    return ok, written[0], cmds, logs


ok_unr, wb_unr, cmd_unr, lg_unr = sim_ig(1, None, None, read_ok=False)
ok_chg, wb_chg, _, _ = sim_ig(1, 1, 0, read_ok=True)
ok_same, wb_same, _, _ = sim_ig(1, 1, 1, read_ok=True)
ok_keep, wb_keep, _, _ = sim_ig(0, None, None, read_ok=True)
rm_cmds = []
dv_rm = rp.Dev(lambda c, t=30: (rm_cmds.append(c), (0, "uid=0(root)" if "su -c id" in c else "UP_OK\nGR_OK"))[1],
               model="SM-G965F", log=lambda *a: None)
dv_rm._root = True
ok_rm = dv_rm.remove_guard()
rm_line = next((x for x in rm_cmds if "GR_OK" in x), "")
ck("13. _install_guard (adb_off None + read False → False & không ghi; đổi adb_sach → cài lại; trùng → bỏ qua) + remove_guard xoá AOH + adb_sach_mode",
   ok_unr is False and wb_unr == "" and not any("GW_OK" in c or "UP_OK" in c for c in cmd_unr) and len(lg_unr) >= 1
   and ok_chg is True and re.search(r"^AOD=0$", wb_chg, re.M) is not None
   and ok_same is True and wb_same == ""
   and ok_keep is True and wb_keep == ""
   and ok_rm and f" {rp.GUARD_AOH} " in rm_line
   and rp.adb_sach_mode(None) == 1 and rp.adb_sach_mode(True) == 1 and rp.adb_sach_mode(False) == 0
   and rp.adb_sach_mode(0) == 0 and rp.adb_sach_mode(-1) == 0 and rp.adb_sach_mode(2) == 1
   and rp.adb_sach_mode("0") == 0 and rp.adb_sach_mode("1") == 1 and rp.adb_sach_mode("sai") == 1
   and rp.adb_sach_mode([]) == 1,
   (ok_unr, bool(wb_unr), lg_unr, ok_chg, ok_same, ok_keep, ok_rm))

# (14) real_lan_persist_diag / try_persist_lan_adb với bộ nhớ trống + đĩa có → persist True và không có setprop
diag_cmds = []
def sh_diag_disk(c, t=15):
    diag_cmds.append(c)
    return 0, "@@persist=\n@@service=\n@@usb=mtp\n@@flag=\n@@disk=1\n"

dg = rt.real_lan_persist_diag(sh_diag_disk)
dg_no = rt.real_lan_persist_diag(lambda c, t=15: (0, "@@persist=\n@@service=\n@@usb=mtp\n@@flag=\n@@disk=0\n"))
dg_p = rt.real_lan_persist_diag(lambda c, t=15: (0, "@@persist=5555\n@@service=5555\n@@usb=mtp,adb\n@@flag=\n@@disk=1\n"))

tp_cmds = []
def sh_tp_disk(c, t=12):
    tp_cmds.append(c)
    if "@@disk=" in c:
        return 0, "@@disk=1\n"
    return 0, "@@p=\n@@f=5555\n"

tp_ok = reallan.try_persist_lan_adb(sh_tp_disk, port=5555)
tp_cmds_nodisk = []
def sh_tp_nodisk(c, t=12):
    tp_cmds_nodisk.append(c)
    if "@@disk=" in c:
        return 0, "@@disk=0\n"
    return 0, "@@p=5555\n@@f=5555\n"

tp_fallback = reallan.try_persist_lan_adb(sh_tp_nodisk, port=5555)
ck("14. real_lan_persist_diag & try_persist_lan_adb: bộ nhớ trống + đĩa có → persist True, disk True, KHÔNG setprop",
   dg["persist"] is True and dg["disk"] is True and dg["why"] == "Giữ cổng ADB LAN trên đĩa (đã ẩn khỏi bộ nhớ)"
   and not any(re.search(r"\bsetprop\b|>\s*/", c.replace("2>/dev/null", "")) for c in diag_cmds)
   and dg_no["persist"] is False and dg_no["disk"] is False
   and dg_p["persist"] is True and dg_p["disk"] is True and "persist.adb.tcp.port=5555" in dg_p["why"]
   and tp_ok["persist"] is True and tp_ok["status"] == "ok" and tp_ok["disk"] is True
   and not any("setprop" in c for c in tp_cmds)
   and tp_fallback["persist"] is True and tp_fallback["disk"] is False
   and any("setprop persist.adb.tcp.port 5555" in c for c in tp_cmds_nodisk),
   (dg, tp_ok, tp_cmds, tp_fallback))

# (15) real_adb_sach_plan đủ kiểu + real_adb_sach_for + real_adb_off_changed + real_guard_job + info.adb_sach/adb_ro
D_BYTES = open(os.path.join(R, "realphone", "real_daemon.py"), "rb").read()
D_SRC = D_BYTES.decode("utf-8")


def extract_funcs(src, names):
    tree = ast.parse(src)
    lines = src.splitlines(True)
    wanted = set(names)
    return "\n\n".join("".join(lines[n.lineno - 1:n.end_lineno])
                       for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in wanted)


DA_CODE = extract_funcs(D_SRC, (
    "real_adb_off_plan", "real_adb_off_for", "real_adb_sach_plan",
    "real_adb_sach_for", "real_adb_off_changed", "real_guard_job",
))
st_box = {"data": {"real_adb_off": {"mode": 1, "sach": 1}}}
rl_sim = {"ao_done": {"SR1": (1, "com.shaiyaeternity.game")}, "ao_sach_done": {"SR1": 1}}
ns_d = {
    "realphone": rp,
    "REAL_ADB_OFF": True,
    "REAL_ADB_OFF_PKGS": ("com.shaiyaeternity.game",),
    "_rl": rl_sim,
    "_real_settings_data": lambda force=False: st_box["data"],
    "real_win_heal": lambda d, sr: None,
    "real_clone_heal": lambda d, sr: None,
    "real_short": lambda sr: sr[-4:],
    "_real_power_publish": lambda d, sr, st: None,
    "print": lambda *a, **k: None,
}
exec(DA_CODE, ns_d)
sp = ns_d["real_adb_sach_plan"]
sf = ns_d["real_adb_sach_for"]
chg = ns_d["real_adb_off_changed"]

plan_ok = (
    sp(None, "d1") == 1
    and sp("bad", "d1") == 1
    and sp({}, "d1") == 1
    and sp({"sach": None}, "d1") == 1
    and sp({"sach": True}, "d1") == 1
    and sp({"sach": False}, "d1") == 0
    and sp({"sach": 1}, "d1") == 1
    and sp({"sach": 0}, "d1") == 0
    and sp({"sach": -2}, "d1") == 0
    and sp({"sach": 0.5}, "d1") == 1
    and sp({"sach": float("nan")}, "d1") == 1
    and sp({"sach": ["d1", 42]}, "d1") == 1
    and sp({"sach": ("d1", 42)}, "42") == 1
    and sp({"sach": ["d1", 42]}, "d2") == 0
    and sp({"sach": ["d1"]}, "") == 0
    and sp({"sach": "la"}, "d1") == 1
    and sp({"sach": {"a": 1}}, "d1") == 1
)
st_box["data"] = {}
for_none = sf({"id": "d1"}) is None
st_box["data"] = {"real_adb_off": {"mode": 1, "sach": 1}}
chg_same = chg({"id": "d1"}, "SR1")
st_box["data"] = {"real_adb_off": {"mode": 1, "sach": 0}}
chg_only_sach = chg({"id": "d1"}, "SR1")
st_box["data"] = {}
chg_web_empty = chg({"id": "d1"}, "SR1")

# real_guard_job: đặt dv.adb_sach trước install_guard, nhớ ao_sach_done & ao_ro
st_box["data"] = {"real_adb_off": {"mode": 1, "sach": 0}}
seen_before = []


class FakeDevJob:
    def __init__(self):
        self.adb_off = None
        self.adb_off_pkgs = ()
        self.adb_sach = None
        self.last_guard = None

    def install_guard(self):
        seen_before.append((self.adb_off, self.adb_sach))
        self.last_guard = {"ao_on": True, "ao_ro": ["persist.adb.tcp.port"]}
        return True


ns_d["real_devobj"] = lambda sr: FakeDevJob()
ok_job = ns_d["real_guard_job"]({"id": "d1"}, "SR_JOB")
info_wired = (
    'info["adb_sach"] = not _aoro' in D_SRC
    and 'info["adb_ro"] = ", ".join(str(x) for x in _aoro)[:160]' in D_SRC
    and D_SRC.index('info["adb_sach"]') < D_SRC.index('key = json.dumps(info, ensure_ascii=False, sort_keys=True)')
)
ck("15. real_adb_sach_plan / real_adb_sach_for / real_adb_off_changed / real_guard_job / info.adb_sach & adb_ro",
   plan_ok and for_none and chg_same is False and chg_only_sach is True and chg_web_empty is False
   and ok_job is True and seen_before == [((1, "com.shaiyaeternity.game")[0], 0)]
   and rl_sim.get("ao_sach_done", {}).get("SR_JOB") == 0
   and rl_sim.get("ao_ro", {}).get("SR_JOB") == ["persist.adb.tcp.port"]
   and info_wired,
   (plan_ok, for_none, chg_same, chg_only_sach, seen_before, rl_sim, info_wired))

# (16) VER / cb-gen / GUARD_VER / FILES / MUST / xuống dòng / không BOM / sh -n & dash -n
sua_spec = importlib.util.spec_from_file_location("sua_0201r3", os.path.join(R, "realphone", "sua-may-that.py"))
sua = importlib.util.module_from_spec(sua_spec)
sua_spec.loader.exec_module(sua)

files_check = [
    os.path.join(R, "windows", "realphone.py"),
    os.path.join(R, "windows", "realtools.py"),
    os.path.join(R, "windows", "reallan.py"),
    os.path.join(R, "realphone", "real_daemon.py"),
    os.path.join(R, "realphone", "sua-may-that.py"),
]
eol_ok = True
gen_ok = True
for fp in files_check:
    raw = open(fp, "rb").read()
    if raw.startswith(b"\xef\xbb\xbf") or raw.count(b"\r\n") not in (0, raw.count(b"\n")):
        eol_ok = False
    if sua.gen_of(raw) < 2027010203:
        gen_ok = False

gs_1 = rp.guard_script(85, "SM-G965F", 60, True, 1, 1, [GAME_PKG], adb_sach=1)
gs_0 = rp.guard_script(85, "SM-G965F", 60, True, 1, 1, [GAME_PKG], adb_sach=0)
sh_syn = all(subprocess.run([SH, "-n"], input=g.encode("utf-8"), capture_output=True).returncode == 0 for g in (gs_1, gs_0))
dash_syn = True if not DASH else all(
    subprocess.run([DASH, "-n"], input=g.encode("utf-8"), capture_output=True).returncode == 0 for g in (gs_1, gs_0)
)
rp_src = open(os.path.join(R, "windows", "realphone.py"), encoding="utf-8").read()
ck("16. VER=02/01r3, GUARD_VER=02.01r1, cb-gen>=2027010203, FILES/MUST, CRLF/không BOM, sh -n & dash -n",
   sua.VER in ("02/01r3", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "03/01r1")
   and rp.GUARD_VER == "02.01r1"
   and ("windows/realphone.py", "realphone.py", 'GUARD_VER = "02.01r1"', "cloudphoned") in sua.FILES
   and "ao_hide() {" in sua.MUST["realphone.py"]
   and "def adb_signs(" in sua.MUST["realphone.py"]
   and "def real_adb_sach_plan(" in sua.MUST["cloudphoned.py"]
   and all(mk in rp_src for mk in sua.MUST["realphone.py"])
   and all(mk in D_SRC for mk in sua.MUST["cloudphoned.py"])
   and "__AOD__" not in gs_1 and "__AOD__" not in gs_0
   and re.search(r"^AOD=1$", gs_1, re.M) is not None
   and re.search(r"^AOD=0$", gs_0, re.M) is not None
   and eol_ok and gen_ok and sh_syn and dash_syn,
   (sua.VER, rp.GUARD_VER, eol_ok, gen_ok, sh_syn, dash_syn))

print(f"\nKẾT QUẢ test_0201r3_adb_sach: {n_ok[0]}/{n_ok[0] + len(bad)} ĐẠT ({len(bad)} LỖI)", flush=True)
sys.exit(1 if bad else 0)

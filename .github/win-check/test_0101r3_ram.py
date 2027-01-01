# -*- coding: utf-8 -*-
# 01/01r3 · #152–#157: giữ RAM trống trên S9 / S9+ Android 10 (cbguard.sh --ram).
# Kiểm bằng cách chạy THẬT cbguard.sh --ram (sh, CBG_ROOT + CBG_ONCE=1) trên cây /proc /sys /data giả.
from concurrent.futures import ThreadPoolExecutor
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "windows"))

import realphone as rp

T0 = time.monotonic()
SH = shutil.which("sh") or shutil.which("bash") or r"C:\Program Files\Git\bin\sh.exe"
REAL_CAT = "/usr/bin/cat" if os.name == "nt" else (shutil.which("cat") or "/bin/cat")
BOOT_ID = "11111111-2222-3333-4444-555555555555"
BOOT_ID_2 = "22222222-3333-4444-5555-666666666666"

# Lưu danh sách gói thật để kiểm ở ca 1 và ca 14; các ca chạy sh dùng danh sách ngắn để chạy nhanh trên Windows
ORIG_OFF = rp.RAM_OFF_PKGS
ORIG_SS = rp.RAM_SS_PKGS
ORIG_RM = rp.RAM_RM_PKGS
ORIG_IMS = rp.RAM_IMS_PKGS
ORIG_KEEP = rp.RAM_MUST_KEEP

SHORT_OFF = ("com.fake.off1", "com.fake.off2", "com.fake.off3", "com.fake.off4")
SHORT_SS = ("com.fake.ss1", "com.fake.ss2")
SHORT_RM = ("com.fake.rm1", "com.fake.rm2")
SHORT_IMS = ("com.fake.ims1", "com.fake.ims2")

bad = []
n_ok = [0]


def ck(name, ok, more=""):
    print(("ĐẠT " if ok else "LỖI ") + name, "" if ok else more, flush=True)
    if ok:
        n_ok[0] += 1
    else:
        bad.append(name)


def to_sh_path(p: str) -> str:
    s = p.replace("\\", "/")
    if os.name == "nt" and len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


def fmt_meminfo(mem_free=500, buffers=40, cached=800, anon=400, swap_free=1800, mem_total=4000, swap_total=2048, sreclaim=0):
    return (
        f"MemTotal:       {mem_total * 1024:8d} kB\n"
        f"MemFree:        {mem_free * 1024:8d} kB\n"
        f"Buffers:        {buffers * 1024:8d} kB\n"
        f"Cached:         {cached * 1024:8d} kB\n"
        f"AnonPages:      {anon * 1024:8d} kB\n"
        f"SReclaimable:   {sreclaim * 1024:8d} kB\n"
        f"SwapTotal:      {swap_total * 1024:8d} kB\n"
        f"SwapFree:       {swap_free * 1024:8d} kB\n"
    )


def write_file_lf(path: str, val, mode=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if isinstance(val, bytes):
        with open(path, "wb") as fp:
            fp.write(val)
    else:
        s = str(val)
        with open(path, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(s + ("" if s.endswith("\n") or s == "" else "\n"))
    if mode is not None:
        os.chmod(path, mode)


def read_text(path: str):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8", errors="replace") as fp:
        return fp.read()


def make_pkgs_state(extra_sys=(), state_overrides=None):
    """Tạo danh sách (pkg, uid, state) mặc định cho cây giả."""
    ov = dict(state_overrides or {})
    rows = [("com.android.settings", 1000, ov.get("com.android.settings", "enabled"))]
    uid = 10010
    for p in SHORT_OFF + SHORT_SS + SHORT_RM + SHORT_IMS + tuple(extra_sys):
        rows.append((p, uid, ov.get(p, "enabled")))
        uid += 1
    return rows


def write_procs(d: str, ds: str, procs):
    """Tạo proc/<pid>/{oom_score_adj,statm,cmdline} và stat.txt.
    Mỗi phần tử procs là tuple (pid, uid, adj, priv_mb, cmdline).
    statm: tổng, resident, shared tính theo trang 4 KB (priv_mb = (resident - shared) / 256).
    """
    stat_lines = []
    for pid, uid, adj, priv_mb, cmd in procs:
        pdir = os.path.join(d, "proc", str(pid))
        os.makedirs(pdir, exist_ok=True)
        sh_pages = 100
        res_pages = int(priv_mb) * 256 + sh_pages
        tot_pages = res_pages + 100
        write_file_lf(os.path.join(pdir, "oom_score_adj"), str(adj))
        write_file_lf(os.path.join(pdir, "statm"), f"{tot_pages} {res_pages} {sh_pages} 0 0 0 0")
        write_file_lf(os.path.join(pdir, "cmdline"), (cmd + "\0").encode("utf-8"))
        stat_lines.append(f"{uid} {ds}/proc/{pid}")
    write_file_lf(os.path.join(d, "stat.txt"), "\n".join(stat_lines))


def make_ap_txt(te=6, lv=0, cem=13, sep="="):
    lines = [
        f"    Proc #{i:2d}: cch+{i:2d} B/ /CEM  trm:80 {7000 + i}:com.fake.cem{i}/u0a{50 + i} (cch-empty)"
        for i in range(cem)
    ]
    lines.append(f"  CUR_TRIM_EMPTY_PROCESSES{sep}{te}")
    lines.append(f"  mLastMemoryLevel={lv}")
    return "\n".join(lines) + "\n"


def make_env(
    script_text: str,
    hw="samsungexynos9810",
    sdk="29",
    boot_completed="1",
    uptime="1000.0 1.0",
    boot_id=BOOT_ID,
    dha_empty_max="30",
    sim_state="ABSENT",
    ap_txt=None,
    acc_txt="",
    mem_kw=None,
    efk="85644",
    swappiness="160",
    page_cluster="3",
    drop_caches="0",
    ion_shrink="1",
    power_txt="  mWakefulness=Awake\n  mLastUserActivityTime=1000 (600000 ms ago)\n",
    home_txt="",
    wall_txt="",
    partitions_txt=None,
    pkgs_state=None,
    procs=(),
    pre_files=None,
    reject_swap_200=False,
    extra_stubs=False,
    swaps_txt=None,
    df_kb=None,
    stat_size=None,
    swapon_fail=False,
    swapoff_fail=False,
    mkswap_fail=False,
    fallocate_fail=False,
):
    d = tempfile.mkdtemp(prefix="cbg_ram_")
    ds = to_sh_path(d)

    def w(rel, val, mode=None):
        f = os.path.join(d, *rel.split("/"))
        write_file_lf(f, val, mode=mode)
        return f

    os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
    os.makedirs(os.path.join(d, "data", "local", "tmp"), exist_ok=True)

    w("proc/meminfo", fmt_meminfo(**(mem_kw or {})))
    w("proc/uptime", uptime)
    w("proc/sys/kernel/random/boot_id", boot_id)
    w("proc/sys/vm/extra_free_kbytes", efk)
    w("proc/sys/vm/swappiness", swappiness)
    if page_cluster is not None:
        w("proc/sys/vm/page-cluster", page_cluster)
    w("proc/sys/vm/drop_caches", drop_caches)
    w("sys/kernel/debug/ion/heaps/ion_noncontig_heap_shrink", ion_shrink)
    if partitions_txt is not None:
        w("proc/partitions", partitions_txt)
    if swaps_txt is not None:
        w("proc/swaps", swaps_txt)
    if df_kb is not None:
        w("df.kb", str(df_kb))
    if stat_size is not None:
        w("stat_size.txt", str(stat_size))
    if swapon_fail:
        w("swapon.fail", "1")
    if swapoff_fail:
        w("swapoff.fail", "1")
    if mkswap_fail:
        w("mkswap.fail", "1")
    if fallocate_fail:
        w("fallocate.fail", "1")

    props_lines = [
        f"ro.hardware={hw}",
        f"ro.build.version.sdk={sdk}",
        f"sys.boot_completed={boot_completed}",
        f"ro.cfg.dha_empty_max={dha_empty_max}",
        f"gsm.sim.state={sim_state}",
    ]
    w("props.kv", "\n".join(props_lines))
    w("ap.txt", make_ap_txt() if ap_txt is None else ap_txt)
    w("acc.txt", acc_txt)
    w("power.txt", power_txt)
    w("home.txt", home_txt)
    w("wall.txt", wall_txt)

    if pkgs_state is None:
        pkgs_state = make_pkgs_state()
    w("pkgs.state", "\n".join(f"{p} {u} {st}" for p, u, st in pkgs_state))
    write_procs(d, ds, procs)

    if pre_files:
        for rel, val in pre_files.items():
            w(rel, val)

    b = os.path.join(d, "bin")
    os.makedirs(b, exist_ok=True)

    def stub(name, body):
        w(f"bin/{name}", "#!/bin/sh\n" + body + "\n", 0o755)

    stub("getprop", r'''f="$CBG_ROOT/props.kv"
[ -f "$f" ] || exit 0
while IFS= read -r ln; do
  case "$ln" in "$1="*) printf '%s\n' "${ln#*=}"; exit 0 ;; esac
done < "$f"
exit 0''')

    stub("pm", r'''echo "pm $*" >> "$CBG_ROOT/pm.log"
f="$CBG_ROOT/pkgs.state"
op="$1"
if [ "$op" = "list" ]; then
  shift
  # ho tro: list packages -s -e  va  list packages -s -U
  has_e=0; has_u=0
  for a in "$@"; do
    case "$a" in -e) has_e=1 ;; -U) has_u=1 ;; esac
  done
  [ -f "$f" ] || exit 0
  while read -r pk uid st _z; do
    [ -n "$pk" ] || continue
    if [ $has_u = 1 ]; then
      printf 'package:%s uid:%s\n' "$pk" "$uid"
    elif [ $has_e = 1 ]; then
      [ "$st" = "enabled" ] && printf 'package:%s\n' "$pk"
    else
      printf 'package:%s\n' "$pk"
    fi
  done < "$f"
  exit 0
fi
if [ "$op" = "disable" ] || [ "$op" = "enable" ]; then
  target=
  for a in "$@"; do target="$a"; done
  case "$target" in
    */*)
      if [ "$op" = "disable" ]; then
        printf 'Component {%s} new state: disabled\n' "$target"
      else
        printf 'Component {%s} new state: enabled\n' "$target"
      fi
      exit 0 ;;
  esac
fi
if [ "$op" = "disable-user" ] || [ "$op" = "enable" ] || [ "$op" = "uninstall" ]; then
  target=
  for a in "$@"; do target="$a"; done
  nst="enabled"
  [ "$op" = "disable-user" ] && nst="disabled"
  [ "$op" = "uninstall" ] && nst="uninstalled"
  tf="$f.tmp.$$"
  : > "$tf"
  found=0
  if [ -f "$f" ]; then
    while read -r pk uid st _z; do
      [ -n "$pk" ] || continue
      if [ "$pk" = "$target" ]; then
        printf '%s %s %s\n' "$pk" "$uid" "$nst" >> "$tf"
        found=1
      else
        printf '%s %s %s\n' "$pk" "$uid" "$st" >> "$tf"
      fi
    done < "$f"
  fi
  mv -f "$tf" "$f"
  if [ $found = 1 ]; then
    if [ "$op" = "disable-user" ]; then
      printf 'Package %s new state: disabled-user\n' "$target"
    elif [ "$op" = "enable" ]; then
      printf 'Package %s new state: enabled\n' "$target"
    else
      printf 'Success\n'
    fi
    exit 0
  fi
  exit 1
fi
exit 0''')

    stub("cmd", r'''echo "cmd $*" >> "$CBG_ROOT/cmd.log"
if [ "$1" = "package" ] && [ "$2" = "resolve-activity" ]; then
  cat "$CBG_ROOT/home.txt" 2>/dev/null
  exit 0
fi
if [ "$1" = "package" ] && [ "$2" = "install-existing" ]; then
  target=
  for a in "$@"; do target="$a"; done
  f="$CBG_ROOT/pkgs.state"
  tf="$f.tmp.$$"
  : > "$tf"
  if [ -f "$f" ]; then
    while read -r pk uid st _z; do
      [ -n "$pk" ] || continue
      if [ "$pk" = "$target" ]; then
        printf '%s %s enabled\n' "$pk" "$uid" >> "$tf"
      else
        printf '%s %s %s\n' "$pk" "$uid" "$st" >> "$tf"
      fi
    done < "$f"
  fi
  mv -f "$tf" "$f"
  printf 'Package %s installed for user: 0\n' "$target"
  exit 0
fi
exit 0''')

    stub("dumpsys", r'''if [ "$1" = "activity" ] && [ "$2" = "processes" ]; then
  cat "$CBG_ROOT/ap.txt" 2>/dev/null
elif [ "$1" = "account" ]; then
  cat "$CBG_ROOT/acc.txt" 2>/dev/null
elif [ "$1" = "power" ]; then
  cat "$CBG_ROOT/power.txt" 2>/dev/null
elif [ "$1" = "wallpaper" ]; then
  cat "$CBG_ROOT/wall.txt" 2>/dev/null
fi
exit 0''')

    stub("blockdev", r'''echo "blockdev $*" >> "$CBG_ROOT/blockdev.log"
exit 0''')

    stub("stat", r'''if [ "$1" = "-c" ] && [ "$2" = "%s" ]; then
  if [ -f "$CBG_ROOT/stat_size.txt" ]; then
    cat "$CBG_ROOT/stat_size.txt"
    exit 0
  fi
  exit 1
fi
cat "$CBG_ROOT/stat.txt" 2>/dev/null
exit 0''')

    stub("df", r'''echo "df $*" >> "$CBG_ROOT/df.log"
if [ -f "$CBG_ROOT/df.kb" ]; then
  av=$(cat "$CBG_ROOT/df.kb")
  printf 'Filesystem 1K-blocks Used Available Use%% Mounted on\n/dev/block/dm-1 62914560 10485760 %s 20%% /data\n' "$av"
fi
exit 0''')

    stub("fallocate", r'''echo "fallocate $*" >> "$CBG_ROOT/swap.log"
[ -f "$CBG_ROOT/fallocate.fail" ] && exit 1
last=
for a in "$@"; do last="$a"; done
[ -n "$last" ] && : > "$last"
exit 0''')

    stub("mkswap", r'''echo "mkswap $*" >> "$CBG_ROOT/swap.log"
[ -f "$CBG_ROOT/mkswap.fail" ] && exit 1
exit 0''')

    stub("swapon", r'''echo "swapon $*" >> "$CBG_ROOT/swap.log"
[ -f "$CBG_ROOT/swapon.fail" ] && exit 1
exit 0''')

    stub("swapoff", r'''echo "swapoff $*" >> "$CBG_ROOT/swap.log"
[ -f "$CBG_ROOT/swapoff.fail" ] && exit 1
exit 0''')

    stub("sleep", r'''efk=
read -r efk _z < "$CBG_ROOT/proc/sys/vm/extra_free_kbytes" 2>/dev/null
if [ "$efk" -gt 200000 ] 2>/dev/null; then
  sw=
  read -r sw _z < "$CBG_ROOT/proc/sys/vm/swappiness" 2>/dev/null
  printf '%s %s\n' "$efk" "$sw" >> "$CBG_ROOT/squeeze.log"
  mf="$CBG_ROOT/proc/meminfo"
  tf="$mf.tmp.$$"
  : > "$tf"
  while read -r k v u; do
    case "$k" in
      AnonPages:)
        nv=$((v - 102400)); [ $nv -lt 0 ] && nv=0
        printf '%s %s %s\n' "$k" "$nv" "$u" >> "$tf" ;;
      MemFree:)
        nv=$((v + 102400))
        printf '%s %s %s\n' "$k" "$nv" "$u" >> "$tf" ;;
      *)
        printf '%s %s %s\n' "$k" "$v" "$u" >> "$tf" ;;
    esac
  done < "$mf"
  mv -f "$tf" "$mf"
fi
exit 0''')

    stub("fake_kill", r'''echo "$*" >> "$CBG_ROOT/kill.log"
exit 0''')

    if reject_swap_200:
        # Giả lập nhân không nhận swappiness=200 (trả về 160 khi đọc $VMS)
        stub("cat", f'''case "$1" in
  */proc/sys/vm/swappiness) printf '160\\n'; exit 0 ;;
esac
exec "{REAL_CAT}" "$@"''')

    if extra_stubs:
        for nm in ("settings", "setprop", "resetprop", "magisk", "device_config", "logcat", "pidof", "ip", "stop", "start", "service"):
            stub(nm, "exit 0")
        stub("setsid", 'exec "$@"')
        stub("runcon", 'shift; exec "$@"')

    s = w("cbguard.sh", script_text, 0o755)
    return d, ds, s, b


def run_sh(d, ds, s, b, args=("--ram",)):
    env = dict(
        os.environ,
        CBG_ROOT=ds,
        CBG_ONCE="1",
        CBG_KILL=to_sh_path(os.path.join(b, "fake_kill")),
        PATH=b + os.pathsep + os.path.dirname(SH) + os.pathsep + os.environ.get("PATH", ""),
    )
    r = subprocess.run(
        [SH, to_sh_path(s), *args],
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        stdin=subprocess.DEVNULL,
    )
    return r


def snap(d):
    def rd(rel):
        return read_text(os.path.join(d, *rel.split("/")))

    def rds(rel):
        v = rd(rel)
        return v.strip() if v is not None else None

    pkgs = {}
    ps = rd("pkgs.state") or ""
    for ln in ps.splitlines():
        parts = ln.split()
        if len(parts) >= 3:
            pkgs[parts[0]] = parts[2]
    return {
        "pm_log": rd("pm.log") or "",
        "cmd_log": rd("cmd.log") or "",
        "kill_log": rd("kill.log") or "",
        "squeeze_log": rd("squeeze.log") or "",
        "blockdev_log": rd("blockdev.log") or "",
        "swap_log": rd("swap.log") or "",
        "df_log": rd("df.log") or "",
        "sw_file": rds("data/adb/cbguard.sw"),
        "rsw_exists": os.path.exists(os.path.join(d, "data", "adb", "cbram.swp")),
        "lite": rd("data/adb/cb_lite_off"),
        "rv": rds("data/adb/cbguard.rv"),
        "rc_file": rds("data/adb/cbguard.rc"),
        "rs": rds("data/adb/cbguard.rs"),
        "sq": rds("data/adb/cbguard.sq"),
        "rb": rds("data/adb/cbguard.rb"),
        "rt": rds("data/adb/cbguard.rt"),
        "cbram": rd("data/adb/post-fs-data.d/cbram.sh"),
        "log": rd("data/adb/cbguard.log") or "",
        "efk": rds("proc/sys/vm/extra_free_kbytes"),
        "swap": rds("proc/sys/vm/swappiness"),
        "page_cluster": rds("proc/sys/vm/page-cluster"),
        "drop": rds("proc/sys/vm/drop_caches"),
        "ion": rds("sys/kernel/debug/ion/heaps/ion_noncontig_heap_shrink"),
        "meminfo": rd("proc/meminfo") or "",
        "pkgs": pkgs,
    }


def sh_syntax_ok(text: str) -> bool:
    r = subprocess.run([SH, "-n"], input=text, capture_output=True, text=True, timeout=15)
    return r.returncode == 0


print(f"cbguard {rp.GUARD_VER} · RAM_LIST_VER={rp.RAM_LIST_VER} · sh={SH}", flush=True)

# ============================================================================
# Ca 1 (chạy với danh sách gói thật): sh -n, không sót __R, RAMM, RKP
# ============================================================================
gs_full = rp.guard_script(85)
gs_ram0 = rp.guard_script(85, ram=0)
gs_keep = rp.guard_script(85, ram_keep=("a.b.c", "xấu xí;rm"))
ck(
    "1. guard_script(85): sh -n đạt, không sót __R, đúng 1 dòng RAMM=1; ram=0 → RAMM=0; ram_keep lọc ký tự bẩn",
    sh_syntax_ok(gs_full)
    and sh_syntax_ok(gs_ram0)
    and sh_syntax_ok(gs_keep)
    and "__R" not in gs_full
    and "__R" not in gs_ram0
    and "__R" not in gs_keep
    and len(re.findall(r"^RAMM=1$", gs_full, re.M)) == 1
    and re.search(r"^RAMM=0$", gs_ram0, re.M) is not None
    and re.search(r'^RKP="a\.b\.c"$', gs_keep, re.M) is not None,
    (
        [x for x in ("__R",) if x in gs_full],
        len(re.findall(r"^RAMM=1$", gs_full, re.M)),
        re.findall(r"^RKP=.*$", gs_keep, re.M),
    ),
)

ck(
    "1b. _GUARD_RAM_SH: không còn biến RB đứng riêng và sh -n đạt",
    re.search(r'(?<![A-Z$"{])\bRB=', rp._GUARD_RAM_SH) is None
    and re.search(r'\$RB\b', rp._GUARD_RAM_SH) is None
    and sh_syntax_ok(rp._GUARD_RAM_SH),
    (
        re.findall(r'(?<![A-Z$"{])\bRB=.*', rp._GUARD_RAM_SH),
        re.findall(r'.*\$RB\b.*', rp._GUARD_RAM_SH),
    ),
)

# ============================================================================
# Ca 14 (danh sách thật): 4 tuple không trùng nhau, tên hợp lệ, không giao RAM_MUST_KEEP
# ============================================================================
all_four = [ORIG_OFF, ORIG_SS, ORIG_RM, ORIG_IMS]
flat_four = [p for grp in all_four for p in grp]
pkg_rx = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")
bad_names = [p for p in flat_four if not (isinstance(p, str) and len(p) <= 120 and pkg_rx.fullmatch(p))]
overlap_keep = sorted(set(flat_four) & set(ORIG_KEEP))
must_not_off = {
    "com.android.chrome",
    "com.android.vending",
    "com.android.settings",
    "com.sec.android.app.launcher",
    "vn.cloudblue.launcher",
    "com.samsung.android.honeyboard",
    "com.google.android.gms",
    "com.topjohnwu.magisk",
    "com.android.documentsui",
    "com.sec.android.app.myfiles",
}
bad_off_icons = sorted(set(ORIG_OFF) & must_not_off)
must_not_any = {
    "com.android.nfc",
    "com.android.se",
    "com.samsung.accessibility",
    "com.samsung.android.lool",
}
bad_any = sorted(set(flat_four) & must_not_any)
ck(
    "14. Danh sách thật: 4 tuple không trùng nhau, tên hợp lệ, không giao RAM_MUST_KEEP, không chứa gói biểu tượng khách cần / NFC / Trợ năng / lool",
    all(isinstance(g, tuple) and len(g) > 0 for g in all_four)
    and isinstance(ORIG_KEEP, tuple)
    and len(ORIG_KEEP) > 0
    and len(ORIG_OFF) >= 74
    and "com.ims.dm" in ORIG_OFF
    and "com.expway.embmsserver" in ORIG_RM
    and len(flat_four) == len(set(flat_four))
    and not bad_names
    and not overlap_keep
    and not bad_off_icons
    and not bad_any,
    (len(ORIG_OFF), len(flat_four) - len(set(flat_four)), bad_names[:5], overlap_keep[:5], bad_off_icons, bad_any),
)

# Đổi sang danh sách gói ngắn cho các ca chạy sh thật (tạo sẵn chuỗi script trước khi chạy song song)
rp.RAM_OFF_PKGS = SHORT_OFF
rp.RAM_SS_PKGS = SHORT_SS
rp.RAM_RM_PKGS = SHORT_RM
rp.RAM_IMS_PKGS = SHORT_IMS
try:
    SCRIPT_ON = rp.guard_script(85, "SM-G965F", 60, True, 0, 0, (), ram=1, ram_keep=())
    SCRIPT_OFF = rp.guard_script(85, "SM-G965F", 60, True, 0, 0, (), ram=0, ram_keep=())
    SCRIPT_KEEP = rp.guard_script(
        85, "SM-G965F", 60, True, 0, 0, (), ram=1, ram_keep=(SHORT_OFF[0], SHORT_RM[0], SHORT_OFF[1])
    )
finally:
    rp.RAM_OFF_PKGS = ORIG_OFF
    rp.RAM_SS_PKGS = ORIG_SS
    rp.RAM_RM_PKGS = ORIG_RM
    rp.RAM_IMS_PKGS = ORIG_IMS


def case_2():
    """Ca 2: máy khác (qcom / sdk 31), uptime 60, sys.boot_completed rỗng → không làm gì."""
    variants = [
        ("qcom", {"hw": "qcom"}),
        ("sdk31", {"sdk": "31"}),
        ("uptime60", {"uptime": "60.0 1.0"}),
        ("boot_empty", {"boot_completed": ""}),
    ]
    bad_v = []
    for tag, kw in variants:
        d, ds, s, b = make_env(SCRIPT_ON, mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "buffers": 150}, **kw)
        try:
            r = run_sh(d, ds, s, b)
            st = snap(d)
            ok = (
                r.returncode == 0
                and st["pm_log"] == ""
                and st["cmd_log"] == ""
                and st["kill_log"] == ""
                and st["squeeze_log"] == ""
                and st["lite"] is None
                and st["rv"] is None
                and st["cbram"] is None
                and st["ion"] == "1"
                and st["efk"] == "85644"
                and st["page_cluster"] == "3"
                and st["drop"] == "0"
            )
            if not ok:
                bad_v.append((tag, r.returncode, st["pm_log"], st["cbram"], st["ion"], st["efk"]))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return (
        "2. Máy khác (ro.hardware=qcom, sdk 31), uptime 60, boot_completed rỗng → không gọi pm, không đổi gì",
        not bad_v,
        bad_v,
    )


def case_3():
    """Ca 3: ngưỡng còn cao (CUR_TRIM_EMPTY_PROCESSES:15, mLastMemoryLevel=0)."""
    d, ds, s, b = make_env(
        SCRIPT_ON,
        ap_txt="  CUR_TRIM_EMPTY_PROCESSES:15\n  mLastMemoryLevel=0\n",
    )
    try:
        r = run_sh(d, ds, s, b)
        st = snap(d)
        lite_lines = set((st["lite"] or "").splitlines())
        want_u = {f"u:{p}" for p in SHORT_RM + SHORT_IMS}
        cbram_ok = (
            bool(st["cbram"])
            and "dha_empty_max 8" in st["cbram"]
            and "dha_empty_init 8" in st["cbram"]
            and "-gt 8" in st["cbram"]
            and sh_syntax_ok(st["cbram"])
        )
        ok1 = (
            r.returncode == 0
            and all(f"pm uninstall -k --user 0 {p}" in st["pm_log"] for p in SHORT_RM + SHORT_IMS)
            and "disable-user" not in st["pm_log"]
            and lite_lines == want_u
            and all(st["pkgs"].get(p) == "uninstalled" for p in SHORT_RM + SHORT_IMS)
            and all(st["pkgs"].get(p) == "enabled" for p in SHORT_OFF + SHORT_SS)
            and cbram_ok
            and st["rv"] is not None
            and st["rv"].startswith(BOOT_ID + "|")
            and st["rv"].endswith("|u")
        )
        # Lượt 2 cùng boot_id, ngưỡng vẫn cao → không gọi pm uninstall và không gọi list packages -s -e
        if os.path.exists(os.path.join(d, "pm.log")):
            os.remove(os.path.join(d, "pm.log"))
        r2 = run_sh(d, ds, s, b)
        st2 = snap(d)
        ok2 = (
            r2.returncode == 0
            and "uninstall" not in st2["pm_log"]
            and "list packages -s -e" not in st2["pm_log"]
            and "disable-user" not in st2["pm_log"]
        )
        # Lượt 3 cùng boot_id nhưng ngưỡng đã 6 → tắt nhóm RAM_OFF_PKGS (+ SS) và cbguard.rv hết đuôi |u
        write_file_lf(os.path.join(d, "ap.txt"), "  CUR_TRIM_EMPTY_PROCESSES=6\n  mLastMemoryLevel=0\n")
        if os.path.exists(os.path.join(d, "pm.log")):
            os.remove(os.path.join(d, "pm.log"))
        r3 = run_sh(d, ds, s, b)
        st3 = snap(d)
        ok3 = (
            r3.returncode == 0
            and all(st3["pkgs"].get(p) == "disabled" for p in SHORT_OFF + SHORT_SS)
            and st3["rv"] is not None
            and st3["rv"].startswith(BOOT_ID + "|")
            and not st3["rv"].endswith("|u")
        )
        return (
            "3. Ngưỡng còn cao (TE:15) → gỡ RM + IMS, ghi cbguard.rv dạng …|u; lượt 2 không gọi pm uninstall / list -s -e; lượt 3 TE=6 tắt OFF/SS và bỏ đuôi |u",
            ok1 and ok2 and ok3,
            (ok1, ok2, ok3, st["rv"], st2["pm_log"], st3["rv"], st3["pkgs"]),
        )
    finally:
        shutil.rmtree(d, ignore_errors=True)


def case_4():
    """Ca 4: ngưỡng đã hạ (=6 và :6), chạy lần 2 không gọi pm disable-user/uninstall, đổi boot_id + 1 gói bật lại."""
    results = []
    # 4a: dấu = và chạy lại cùng boot_id + đổi boot_id bật lại 1 gói
    d, ds, s, b = make_env(
        SCRIPT_ON,
        ap_txt="  CUR_TRIM_EMPTY_PROCESSES=6\n  mLastMemoryLevel=0\n",
    )
    try:
        r1 = run_sh(d, ds, s, b)
        st1 = snap(d)
        lite1 = (st1["lite"] or "").splitlines()
        want_all = {f"u:{p}" for p in SHORT_RM + SHORT_IMS} | {f"d:{p}" for p in SHORT_OFF + SHORT_SS}
        ok1 = (
            r1.returncode == 0
            and set(lite1) == want_all
            and len(lite1) == len(want_all)
            and st1["rv"] is not None
            and st1["rv"].startswith(BOOT_ID + "|")
            and all(st1["pkgs"].get(p) == "disabled" for p in SHORT_OFF + SHORT_SS)
        )
        results.append(("4. Ngưỡng đã hạ (CUR_TRIM_EMPTY_PROCESSES=6) → tắt OFF + SS (d:…), ghi cbguard.rv", ok1, (r1.returncode, lite1, st1["rv"])))

        # Lần 2 cùng boot_id: xoá pm.log rồi chạy lại
        os.remove(os.path.join(d, "pm.log"))
        r2 = run_sh(d, ds, s, b)
        st2 = snap(d)
        ok2 = r2.returncode == 0 and "disable-user" not in st2["pm_log"] and "uninstall" not in st2["pm_log"]
        results.append(("4b. Chạy lần 2 cùng boot_id → không gọi pm disable-user / uninstall nữa", ok2, (r2.returncode, st2["pm_log"])))

        # Đổi boot_id + hệ thống bật lại đúng 1 gói SHORT_OFF[0]
        write_file_lf(os.path.join(d, "proc/sys/kernel/random/boot_id"), BOOT_ID_2)
        ps_lines = []
        for ln in (read_text(os.path.join(d, "pkgs.state")) or "").splitlines():
            parts = ln.split()
            if parts and parts[0] == SHORT_OFF[0]:
                ps_lines.append(f"{parts[0]} {parts[1]} enabled")
            elif parts:
                ps_lines.append(ln)
        write_file_lf(os.path.join(d, "pkgs.state"), "\n".join(ps_lines))
        if os.path.exists(os.path.join(d, "pm.log")):
            os.remove(os.path.join(d, "pm.log"))

        r3 = run_sh(d, ds, s, b)
        st3 = snap(d)
        lite3 = (st3["lite"] or "").splitlines()
        dis_calls = [ln for ln in st3["pm_log"].splitlines() if "disable-user" in ln or "uninstall" in ln]
        ok3 = (
            r3.returncode == 0
            and dis_calls == [f"pm disable-user --user 0 {SHORT_OFF[0]}"]
            and st3["pkgs"].get(SHORT_OFF[0]) == "disabled"
            and len(lite3) == len(set(lite3)) == len(want_all)
            and st3["rv"] is not None
            and st3["rv"].startswith(BOOT_ID_2 + "|")
        )
        results.append(("4c. Đổi boot_id + 1 gói bật lại → tắt lại đúng gói đó, sổ không bị trùng dòng", ok3, (dis_calls, len(lite3), len(set(lite3)), st3["rv"])))
    finally:
        shutil.rmtree(d, ignore_errors=True)

    # 4d: dấu : (CUR_TRIM_EMPTY_PROCESSES:6)
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        ap_txt="  CUR_TRIM_EMPTY_PROCESSES:6\n  mLastMemoryLevel=0\n",
    )
    try:
        r4 = run_sh(d2, ds2, s2, b2)
        st4 = snap(d2)
        ok4 = (
            r4.returncode == 0
            and all(st4["pkgs"].get(p) == "disabled" for p in SHORT_OFF + SHORT_SS)
            and st4["rv"] is not None
        )
        results.append(("4d. Ngưỡng dạng dấu hai chấm (CUR_TRIM_EMPTY_PROCESSES:6) → vẫn tắt OFF + SS và ghi cbguard.rv", ok4, (r4.returncode, st4["rv"])))
    finally:
        shutil.rmtree(d2, ignore_errors=True)
    return results


def case_5():
    """Ca 5: SIM state READY,ABSENT / LOADED → giữ IMS; ABSENT / ABSENT,NOT_READY / rỗng → gỡ IMS."""
    checks = [
        ("READY,ABSENT", False),
        ("LOADED", False),
        ("ABSENT", True),
        ("ABSENT,NOT_READY", True),
        ("", True),
    ]
    bad_s = []
    for sim_v, should_rm in checks:
        d, ds, s, b = make_env(SCRIPT_ON, sim_state=sim_v)
        try:
            r = run_sh(d, ds, s, b)
            st = snap(d)
            ims_removed = all(st["pkgs"].get(p) == "uninstalled" for p in SHORT_IMS)
            ims_kept = all(st["pkgs"].get(p) == "enabled" for p in SHORT_IMS)
            rm_removed = all(st["pkgs"].get(p) == "uninstalled" for p in SHORT_RM)
            ok = r.returncode == 0 and rm_removed and (ims_removed if should_rm else ims_kept)
            if not ok:
                bad_s.append((sim_v, should_rm, ims_removed, ims_kept, rm_removed))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    return (
        "5. SIM: READY,ABSENT / LOADED → giữ RAM_IMS_PKGS; ABSENT / ABSENT,NOT_READY / rỗng → có gỡ",
        not bad_s,
        bad_s,
    )


def case_6():
    """Ca 6: tài khoản Samsung thật vs dòng AuthenticatorDescription."""
    bad_a = []
    # Có tài khoản Samsung thật → không tắt SS
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        acc_txt="  Account {name=x@y.z, type=com.osp.app.signin}\n",
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        if not (
            r1.returncode == 0
            and all(st1["pkgs"].get(p) == "enabled" for p in SHORT_SS)
            and all(st1["pkgs"].get(p) == "disabled" for p in SHORT_OFF)
        ):
            bad_a.append(("has_account", st1["pkgs"]))
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # Chỉ có AuthenticatorDescription → vẫn tắt SS
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        acc_txt="  AuthenticatorDescription {type=com.osp.app.signin}\n",
    )
    try:
        r2 = run_sh(d2, ds2, s2, b2)
        st2 = snap(d2)
        if not (
            r2.returncode == 0
            and all(st2["pkgs"].get(p) == "disabled" for p in SHORT_SS)
            and all(st2["pkgs"].get(p) == "disabled" for p in SHORT_OFF)
        ):
            bad_a.append(("auth_desc_only", st2["pkgs"]))
    finally:
        shutil.rmtree(d2, ignore_errors=True)

    return (
        "6. Tài khoản Samsung: có Account thật → giữ RAM_SS_PKGS; chỉ có AuthenticatorDescription → vẫn tắt",
        not bad_a,
        bad_a,
    )


def case_7():
    """Ca 7: ram_keep không tắt gói dặn giữ + bật lại gói đã tắt trước đó và bỏ khỏi sổ."""
    keep_d = SHORT_OFF[0]
    keep_u = SHORT_RM[0]
    keep_fresh = SHORT_OFF[1]
    d, ds, s, b = make_env(
        SCRIPT_KEEP,
        pkgs_state=make_pkgs_state(state_overrides={keep_d: "disabled", keep_u: "uninstalled"}),
        pre_files={"data/adb/cb_lite_off": f"d:{keep_d}\nu:{keep_u}\n"},
    )
    try:
        r = run_sh(d, ds, s, b)
        st = snap(d)
        lite_lines = set((st["lite"] or "").splitlines())
        ok = (
            r.returncode == 0
            and f"pm enable --user 0 {keep_d}" in st["pm_log"]
            and f"cmd package install-existing --user 0 {keep_u}" in st["cmd_log"]
            and f"disable-user --user 0 {keep_fresh}" not in st["pm_log"]
            and st["pkgs"].get(keep_d) == "enabled"
            and st["pkgs"].get(keep_u) == "enabled"
            and st["pkgs"].get(keep_fresh) == "enabled"
            and f"d:{keep_d}" not in lite_lines
            and f"u:{keep_u}" not in lite_lines
            and f"d:{keep_fresh}" not in lite_lines
            and f"d:{SHORT_OFF[2]}" in lite_lines
            and f"u:{SHORT_RM[1]}" in lite_lines
        )
        return (
            "7. ram_keep: gói dặn giữ không bị tắt; gói đã tắt trước đó → pm enable / install-existing và bỏ khỏi sổ",
            ok,
            (r.returncode, lite_lines, st["pm_log"], st["cmd_log"]),
        )
    finally:
        shutil.rmtree(d, ignore_errors=True)


def case_8():
    """Ca 8: ram=0 bật lại mọi gói trong sổ, xoá sổ + cbram.sh, ghi log giu RAM: TAT, lần 2 không gọi pm, không kill/nén."""
    procs = [(4000 + i, 10010, 900, 60, f"com.sys.bg{i}") for i in range(14)]
    d, ds, s, b = make_env(
        SCRIPT_OFF,
        mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "mem_free": 500, "buffers": 150},
        pkgs_state=make_pkgs_state(
            state_overrides={
                SHORT_OFF[0]: "disabled",
                SHORT_OFF[1]: "disabled",
                SHORT_RM[0]: "uninstalled",
                SHORT_IMS[0]: "uninstalled",
            }
        ),
        procs=procs,
        pre_files={
            "data/adb/cb_lite_off": f"d:{SHORT_OFF[0]}\nd:{SHORT_OFF[1]}\nu:{SHORT_RM[0]}\nu:{SHORT_IMS[0]}\n",
            "data/adb/post-fs-data.d/cbram.sh": "#!/system/bin/sh\n# cbram 1\n",
        },
    )
    try:
        r1 = run_sh(d, ds, s, b)
        st1 = snap(d)
        ok1 = (
            r1.returncode == 0
            and f"pm enable --user 0 {SHORT_OFF[0]}" in st1["pm_log"]
            and f"pm enable --user 0 {SHORT_OFF[1]}" in st1["pm_log"]
            and f"cmd package install-existing --user 0 {SHORT_RM[0]}" in st1["cmd_log"]
            and f"cmd package install-existing --user 0 {SHORT_IMS[0]}" in st1["cmd_log"]
            and st1["lite"] is None
            and st1["cbram"] is None
            and "giu RAM: TAT" in st1["log"]
            and st1["kill_log"] == ""
            and st1["squeeze_log"] == ""
            and st1["efk"] == "85644"
            and st1["ion"] == "1"
        )
        # Chạy lần 2: xoá pm.log & cmd.log → không gọi lại nữa
        for lf in ("pm.log", "cmd.log"):
            p = os.path.join(d, lf)
            if os.path.exists(p):
                os.remove(p)
        r2 = run_sh(d, ds, s, b)
        st2 = snap(d)
        ok2 = r2.returncode == 0 and st2["pm_log"] == "" and st2["cmd_log"] == ""
        return (
            "8. ram=0: bật lại đúng mọi gói (d: enable, u: install-existing), xoá sổ + cbram.sh, log giu RAM: TAT, lần 2 không gọi pm, không đóng app / nén",
            ok1 and ok2,
            (ok1, ok2, st1["pm_log"], st1["cmd_log"], st1["log"], st2["pm_log"]),
        )
    finally:
        shutil.rmtree(d, ignore_errors=True)


def case_9():
    """Ca 9: đang chơi game (300 MB adj 0) → tắt tối đa 3 gói, không xả ION / không nén; app nhẹ 80 MB adj 0 → vẫn nén."""
    # 9a: đang chơi game nặng 300 MB
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "mem_free": 500, "buffers": 150},
        procs=[(5001, 10250, 0, 300, "com.game.heavy")],
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        off_calls = [ln for ln in st1["pm_log"].splitlines() if "disable-user" in ln or "uninstall" in ln]
        ok1 = (
            r1.returncode == 0
            and len(off_calls) == 3
            and st1["ion"] == "1"
            and st1["efk"] == "85644"
            and st1["squeeze_log"] == ""
            and st1["drop"] == "0"
            and st1["rv"] is None
        )
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # 9b: app nhẹ 80 MB (như CPU-Z) ở adj 0 → vẫn nén + xả ION
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "mem_free": 500, "buffers": 40},
        procs=[(5002, 10251, 0, 80, "com.cpuid.cpu_z")],
    )
    try:
        r2 = run_sh(d2, ds2, s2, b2)
        st2 = snap(d2)
        ok2 = (
            r2.returncode == 0
            and st2["squeeze_log"].strip() != ""
            and st2["ion"] == "0"
            and st2["efk"] == "85644"
            and st2["swap"] == "160"
        )
    finally:
        shutil.rmtree(d2, ignore_errors=True)

    return (
        "9. Đang chơi game (300 MB, adj 0) → tắt tối đa 3 gói, không ghi ion_shrink / extra_free_kbytes; app nhẹ 80 MB adj 0 → vẫn nén",
        ok1 and ok2,
        (ok1, len(off_calls), st1["ion"], st1["efk"], ok2, st2["squeeze_log"]),
    )


def case_10():
    """Ca 10: đóng app nền (lần đầu, lượt sau, Chrome lượt 8, mLastMemoryLevel=1, verifier uid khách)."""
    out = []
    # Đánh dấu sẵn cbguard.rv để ram_lite trả RO=0 và chạy ram_kill
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"

    # 10a: Lần đầu của 1 lần khởi động: TE=6, 14 app nền (adj 850–999) + 1 app adj<850
    procs_10a = [
        # 9 app hệ thống nặng khác cỡ (uid 10010 nằm trong pkgs.state)
        (2001, 10010, 900, 95, "com.sys.heavy1"),
        (2002, 10010, 905, 80, "com.sys.heavy2"),
        (2003, 10010, 910, 65, "com.sys.heavy3"),
        (2004, 10010, 920, 50, "com.sys.heavy4"),
        (2005, 10010, 930, 40, "com.sys.heavy5"),
        (2006, 10010, 940, 30, "com.sys.heavy6"),
        (2007, 10010, 950, 20, "com.sys.heavy7"),
        (2008, 10010, 960, 15, "com.sys.heavy8"),
        (2009, 10010, 970, 10, "com.sys.heavy9"),
        # 5 app nền được bảo vệ / nhẹ (tổng 14 app adj>=850 → mx = 14 - 6 - 4 = 4)
        (2010, 10299, 950, 180, "com.user.app"),
        (2011, 10010, 900, 170, "vn.cloudblue.launcher"),
        (2012, 10010, 900, 160, "com.samsung.android.kgclient"),
        (2013, 10010, 900, 150, "com.sec.android.app.launcher"),
        (2014, 10010, 980, 5, "com.sys.light"),
        # 1 app adj < 850 (không tính vào RK và không đóng)
        (2015, 10010, 700, 140, "com.sys.fg"),
    ]
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        procs=procs_10a,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        killed = [ln.strip() for ln in st1["kill_log"].splitlines() if ln.strip()]
        ok1 = r1.returncode == 0 and killed == ["-9 2001", "-9 2002", "-9 2003", "-9 2004"]
        out.append((
            "10a. Đóng app nền lần đầu: TE=6, 14 app nền → đóng đúng 4 app hệ thống nặng nhất theo thứ tự, không đụng app khách / launcher / kgclient / adj<850 / <8MB",
            ok1,
            (r1.returncode, killed),
        ))
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # 10b: Lượt sau (cùng boot_id, fs=0): app mới lần 1 chưa đóng, lần 2 mới đóng; Chrome chỉ đóng ở lượt 8; verifier (uid khách) được đóng; mLastMemoryLevel=1 không đóng
    base_pad = [(3100 + i, 10010, 960, 4, f"com.sys.pad{i}") for i in range(10)]
    procs_10b = base_pad + [
        (3001, 10010, 900, 60, "com.sys.newapp"),
        (3002, 10010, 900, 70, "com.android.chrome"),
        (3003, 10333, 900, 50, "com.google.android.verifier"),
    ]
    # RK = 13 → mx = 13 - 6 - 4 = 3
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        procs=procs_10b,
        pre_files={
            "data/adb/cbguard.rv": done_rv,
            "data/adb/cbguard.rc": f"{BOOT_ID} ",
        },
    )
    try:
        # Lượt 1 (fs=0): 3001, 3002, 3003 đều n=1 → chưa đóng app nào
        run_sh(d2, ds2, s2, b2)
        k1 = [ln.strip() for ln in snap(d2)["kill_log"].splitlines() if ln.strip()]

        # Lượt 2: 3001 và 3003 (verifier uid khách) đạt n=2 → bị đóng; 3002 (chrome) n=2 < 8 → chưa đóng
        run_sh(d2, ds2, s2, b2)
        k2 = [ln.strip() for ln in snap(d2)["kill_log"].splitlines() if ln.strip()]

        # Bỏ 3001 và 3003 (đã bị đóng), giữ 10 pad + 1 pad thêm + chrome = 12 app (mx = 2)
        procs_chrome = base_pad + [
            (3110, 10010, 960, 4, "com.sys.pad10"),
            (3002, 10010, 900, 70, "com.android.chrome"),
        ]
        write_procs(d2, ds2, procs_chrome)
        if os.path.exists(os.path.join(d2, "kill.log")):
            os.remove(os.path.join(d2, "kill.log"))

        # Lượt 3..7: chrome đi từ n=3 đến n=7 → chưa đóng
        k_3_7 = []
        for _ in range(5):
            run_sh(d2, ds2, s2, b2)
            k_3_7.extend(ln.strip() for ln in snap(d2)["kill_log"].splitlines() if ln.strip())

        # Kiểm mLastMemoryLevel=1 ở lúc chrome đã sẵn sàng (n=7 → sẽ thành 8): không được đóng!
        write_file_lf(os.path.join(d2, "ap.txt"), make_ap_txt(te=6, lv=1, cem=13))
        # Đặt lại cbguard.rc sao cho lượt kế chrome n=8 nhưng LV=1
        rc_before_lv1 = read_text(os.path.join(d2, "data/adb/cbguard.rc")) or ""
        run_sh(d2, ds2, s2, b2)
        k_lv1 = [ln.strip() for ln in snap(d2)["kill_log"].splitlines() if ln.strip()]

        # Khôi phục cbguard.rc (n=7) và LV=0 → lượt thứ 8 chrome bị đóng!
        write_file_lf(os.path.join(d2, "data/adb/cbguard.rc"), rc_before_lv1)
        write_file_lf(os.path.join(d2, "ap.txt"), make_ap_txt(te=6, lv=0, cem=13))
        run_sh(d2, ds2, s2, b2)
        k_8 = [ln.strip() for ln in snap(d2)["kill_log"].splitlines() if ln.strip()]

        ok2 = (
            k1 == []
            and k2 == ["-9 3001", "-9 3003"]
            and k_3_7 == []
            and k_lv1 == []
            and k_8 == ["-9 3002"]
        )
        out.append((
            "10b. Lượt sau: app mới lần 2 mới đóng, verifier (uid khách) được đóng, Chrome đóng đúng lượt 8, mLastMemoryLevel=1 không đóng",
            ok2,
            (k1, k2, k_3_7, k_lv1, k_8),
        ))
    finally:
        shutil.rmtree(d2, ignore_errors=True)
    return out


def case_11():
    """Ca 11: nén RAM (Anon/Cached/SwapFree đủ ngưỡng, chạy lại chưa tăng >=120MB, thiếu ngưỡng, swappiness từ chối 200)."""
    out = []
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"

    # 11a: Đủ ngưỡng → nâng extra_free_kbytes, swappiness=200 lúc nén, xong trả 85644/160, xoá sq, ghi rs; chạy lại chưa tăng >=120MB không nén
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "mem_free": 500, "buffers": 40},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        sq_rows = [ln.split() for ln in st1["squeeze_log"].splitlines() if ln.strip()]
        sq_vals_ok = (
            len(sq_rows) >= 1
            and all(int(x[0]) > 200000 and x[1] == "200" for x in sq_rows)
        )
        rs_ok = st1["rs"] is not None and st1["rs"].endswith(" " + BOOT_ID) and int(st1["rs"].split()[0]) <= 200
        ok1 = (
            r1.returncode == 0
            and sq_vals_ok
            and st1["efk"] == "85644"
            and st1["swap"] == "160"
            and st1["sq"] is None
            and rs_ok
        )
        out.append((
            "11a. Nén: Anon 1000 / Cached 2000 / SwapFree 1800 → nâng extra_free_kbytes, swappiness=200 lúc nén, trả 85644/160, xoá cbguard.sq, ghi cbguard.rs",
            ok1,
            (r1.returncode, sq_rows, st1["efk"], st1["swap"], st1["sq"], st1["rs"]),
        ))

        # Chạy lại ngay (và thử nâng Anon thêm 50 MB từ rs=220 → 270 khi rảnh, chưa đủ +60 MB; và từ 500 → 600 khi có người chạm, chưa đủ +120 MB) → không nén nữa
        os.remove(os.path.join(d1, "squeeze.log"))
        r2 = run_sh(d1, ds1, s1, b1)
        st2 = snap(d1)
        write_file_lf(os.path.join(d1, "data/adb/cbguard.rs"), f"220 {BOOT_ID}")
        write_file_lf(os.path.join(d1, "proc/meminfo"), fmt_meminfo(anon=270, cached=2000, swap_free=1800, mem_free=500, buffers=40))
        r3 = run_sh(d1, ds1, s1, b1)
        st3 = snap(d1)
        write_file_lf(os.path.join(d1, "power.txt"), "  mWakefulness=Awake\n  mLastUserActivityTime=1000 (3000 ms ago)\n")
        write_file_lf(os.path.join(d1, "data/adb/cbguard.rs"), f"500 {BOOT_ID}")
        write_file_lf(os.path.join(d1, "proc/meminfo"), fmt_meminfo(anon=600, cached=2000, swap_free=1800, mem_free=500, buffers=40))
        r4 = run_sh(d1, ds1, s1, b1)
        st4 = snap(d1)
        ok_repeat = (
            r2.returncode == 0 and st2["squeeze_log"] == ""
            and r3.returncode == 0 and st3["squeeze_log"] == ""
            and r4.returncode == 0 and st4["squeeze_log"] == ""
        )
        out.append((
            "11b. Chạy lại khi AnonPages chưa tăng đủ bước (+60 MB lúc rảnh / +120 MB lúc có người chạm) → không nén nữa",
            ok_repeat,
            (st2["squeeze_log"], st3["squeeze_log"], st4["squeeze_log"]),
        ))
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # 11c: Thiếu từng ngưỡng: Anon 250 (< 260), Cached 300, SwapFree 400 → không nén
    bad_low = []
    for tag, mkw in (
        ("anon250", {"anon": 250, "cached": 2000, "swap_free": 1800, "mem_free": 500}),
        ("cached300", {"anon": 1000, "cached": 300, "swap_free": 1800, "mem_free": 500}),
        ("swap400", {"anon": 1000, "cached": 2000, "swap_free": 400, "mem_free": 500}),
    ):
        dl, dsl, sl, bl = make_env(SCRIPT_ON, mem_kw=mkw, pre_files={"data/adb/cbguard.rv": done_rv})
        try:
            rl = run_sh(dl, dsl, sl, bl)
            stl = snap(dl)
            if not (rl.returncode == 0 and stl["squeeze_log"] == "" and stl["efk"] == "85644" and stl["rs"] is None):
                bad_low.append((tag, rl.returncode, stl["squeeze_log"], stl["rs"]))
        finally:
            shutil.rmtree(dl, ignore_errors=True)
    out.append(("11c. AnonPages 250 / Cached 300 / SwapFree 400 → không nén", not bad_low, bad_low))

    # 11d: swappiness không nhận 200 → không nâng extra_free_kbytes (giả lập bằng cat giả + kiểm mã)
    dr, dsr, sr, br = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 1000, "cached": 2000, "swap_free": 1800, "mem_free": 500, "buffers": 40},
        pre_files={"data/adb/cbguard.rv": done_rv},
        reject_swap_200=True,
    )
    try:
        rr = run_sh(dr, dsr, sr, br)
        str_ = snap(dr)
        has_guard_branch = '[ "$(cat $VMS 2>/dev/null)" = 200 ]' in SCRIPT_ON
        ok_rej = (
            rr.returncode == 0
            and has_guard_branch
            and str_["squeeze_log"] == ""
            and str_["efk"] == "85644"
            and str_["sq"] is None
        )
        out.append((
            "11d. swappiness không nhận 200 → không nâng extra_free_kbytes, xoá cbguard.sq",
            ok_rej,
            (rr.returncode, has_guard_branch, str_["squeeze_log"], str_["efk"], str_["sq"]),
        ))
    finally:
        shutil.rmtree(dr, ignore_errors=True)
    return out


def case_12():
    """Ca 12: hồi phục cbguard.sq khi lượt trước dừng giữa chừng; cbguard.sq hỏng không ghi số sai."""
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"
    # 12a: cbguard.sq hợp lệ "85644 160", nhân đang kẹt 2500000 / 200
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        efk="2500000",
        swappiness="200",
        mem_kw={"anon": 200, "cached": 800, "swap_free": 1800},
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbguard.sq": "85644 160"},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        ok1 = r1.returncode == 0 and st1["efk"] == "85644" and st1["swap"] == "160" and st1["sq"] is None
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # 12b: cbguard.sq hỏng "8 1" → không ghi số sai vào nhân, file bị xoá
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        efk="85644",
        swappiness="160",
        mem_kw={"anon": 200, "cached": 800, "swap_free": 1800},
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbguard.sq": "8 1"},
    )
    try:
        r2 = run_sh(d2, ds2, s2, b2)
        st2 = snap(d2)
        ok2 = r2.returncode == 0 and st2["efk"] == "85644" and st2["swap"] == "160" and st2["sq"] is None
    finally:
        shutil.rmtree(d2, ignore_errors=True)

    return (
        "12. Lượt trước dừng giữa chừng: cbguard.sq '85644 160' → trả đúng 85644/160; cbguard.sq hỏng '8 1' → giữ nguyên số nhân và xoá file",
        ok1 and ok2,
        (ok1, st1["efk"], st1["swap"], st1["sq"], ok2, st2["efk"], st2["swap"], st2["sq"]),
    )


def case_13():
    """Ca 13: drop_caches: Buffers 150 MB → ghi 3; chạy lại ngay → không ghi (6 giờ/lần); Buffers 40 → không ghi."""
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 300, "cached": 800, "swap_free": 1800, "buffers": 150},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        ok1 = r1.returncode == 0 and st1["drop"] == "3" and st1["rb"] is not None and st1["rb"].isdigit()

        # Đặt lại drop_caches về 0 và chạy lại ngay → không ghi 3 nữa
        write_file_lf(os.path.join(d1, "proc/sys/vm/drop_caches"), "0")
        r2 = run_sh(d1, ds1, s1, b1)
        st2 = snap(d1)
        ok2 = r2.returncode == 0 and st2["drop"] == "0"
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    d3, ds3, s3, b3 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 300, "cached": 800, "swap_free": 1800, "buffers": 40},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r3 = run_sh(d3, ds3, s3, b3)
        st3 = snap(d3)
        ok3 = r3.returncode == 0 and st3["drop"] == "0" and st3["rb"] is None
    finally:
        shutil.rmtree(d3, ignore_errors=True)

    return (
        "13. drop_caches: Buffers 150 MB → ghi 3; chạy lại ngay → không ghi nữa (6 giờ/lần); Buffers 40 MB → không ghi",
        ok1 and ok2 and ok3,
        (ok1, st1["drop"], st1["rb"], ok2, st2["drop"], ok3, st3["drop"]),
    )


def case_15():
    """Ca 15: chế độ 1 vòng (CBG_ONCE=1, không --ram) KHÔNG gọi khối RAM; mã vòng chính có ram_go và 60/240 nhịp."""
    d, ds, s, b = make_env(
        SCRIPT_ON,
        ap_txt="  CUR_TRIM_EMPTY_PROCESSES=6\n  mLastMemoryLevel=0\n",
        extra_stubs=True,
    )
    try:
        r = run_sh(d, ds, s, b, args=())
        st = snap(d)
        m_loop = re.search(r"(?ms)^while true; do\b.*", gs_full)
        loop_body = m_loop.group(0) if m_loop else ""
        ok = (
            r.returncode == 0
            and "disable-user" not in st["pm_log"]
            and "uninstall" not in st["pm_log"]
            and st["lite"] is None
            and st["cbram"] is None
            and "ram_go" in loop_body
            and "ram_tick" in loop_body
            and "RGN=$n" in loop_body
            and "gi=60" in loop_body
            and "gi=240" in loop_body
            and "n -lt 1200" in loop_body
        )
        return (
            "15. cbguard chế độ 1 vòng (CBG_ONCE=1, không --ram) không gọi khối RAM; vòng chính có ram_go và nhịp 60 / 240",
            ok,
            (r.returncode, st["pm_log"], st["lite"], "ram_go" in loop_body),
        )
    finally:
        shutil.rmtree(d, ignore_errors=True)


def case_16():
    """Ca 16: Danh sách đổi bản (RAM_LIST_VER tăng, 1 gói d: và 1 gói u: không còn trong danh sách) cùng boot_id."""
    old_d = "com.fake.old_d"
    old_u = "com.fake.old_u"
    old_ver = str(int(rp.RAM_LIST_VER) - 1)
    old_rv = f"{BOOT_ID}|{old_ver}|1|"
    new_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"
    ov = {old_d: "disabled", old_u: "uninstalled"}
    for p in SHORT_OFF + SHORT_SS:
        ov[p] = "disabled"
    for p in SHORT_RM + SHORT_IMS:
        ov[p] = "uninstalled"
    pre_lite_lines = (
        [f"d:{old_d}", f"u:{old_u}"]
        + [f"d:{p}" for p in SHORT_OFF + SHORT_SS]
        + [f"u:{p}" for p in SHORT_RM + SHORT_IMS]
    )
    d, ds, s, b = make_env(
        SCRIPT_ON,
        pkgs_state=make_pkgs_state(extra_sys=(old_d, old_u), state_overrides=ov),
        pre_files={
            "data/adb/cbguard.rv": old_rv,
            "data/adb/cb_lite_off": "\n".join(pre_lite_lines) + "\n",
        },
    )
    try:
        r = run_sh(d, ds, s, b)
        st = snap(d)
        lite_lines = set((st["lite"] or "").splitlines())
        want_keep = {f"d:{p}" for p in SHORT_OFF + SHORT_SS} | {f"u:{p}" for p in SHORT_RM + SHORT_IMS}
        ok = (
            r.returncode == 0
            and f"pm enable --user 0 {old_d}" in st["pm_log"]
            and f"cmd package install-existing --user 0 {old_u}" in st["cmd_log"]
            and st["pkgs"].get(old_d) == "enabled"
            and st["pkgs"].get(old_u) == "enabled"
            and f"d:{old_d}" not in lite_lines
            and f"u:{old_u}" not in lite_lines
            and lite_lines == want_keep
            and all(st["pkgs"].get(p) == "disabled" for p in SHORT_OFF + SHORT_SS)
            and all(st["pkgs"].get(p) == "uninstalled" for p in SHORT_RM + SHORT_IMS)
            and st["rv"] == new_rv
        )
        return (
            "16. Danh sách đổi bản (RAM_LIST_VER tăng, 1 gói không còn trong danh sách) cùng boot_id → gói đó được bật lại (u: → install-existing, d: → pm enable), bị bỏ khỏi sổ, các gói khác giữ nguyên, cbguard.rv ghi khoá mới",
            ok,
            (r.returncode, st["rv"], new_rv, st["pm_log"], st["cmd_log"], sorted(lite_lines)),
        )
    finally:
        shutil.rmtree(d, ignore_errors=True)


def case_17_r4_squeeze():
    """Ca 17a–e (#159): nén sâu theo tình huống chạm / màn tắt / app khách nặng nền / app đang mở."""
    out = []
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"

    # 17a: không ai chạm (15000 ms ago), RAM riêng 400 → có nén, đích ~180 (efk = (500 + 220) * 1024 = 737280)
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        power_txt="  mWakefulness=Awake\n  mLastUserActivityTime=1000 (15000 ms ago)\n",
        mem_kw={"anon": 400, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        sq1 = [ln.split() for ln in st1["squeeze_log"].splitlines() if ln.strip()]
        ok1 = (
            r1.returncode == 0
            and len(sq1) >= 1
            and int(sq1[0][0]) == (500 + (400 - 180)) * 1024
            and st1["rs"] is not None
            and int(st1["rs"].split()[0]) <= 200
            and st1["rt"] is not None
            and "cham: khong" in st1["log"]
            and "app mo 0MB" in st1["log"]
        )
        out.append(("17a. Không ai chạm (15000 ms ago), Anon 400 → nén sâu đích 180, ghi cbguard.rt & log cham: khong", ok1, (sq1, st1["rs"], st1["rt"], st1["log"])))
    finally:
        shutil.rmtree(d1, ignore_errors=True)

    # 17b: có người chạm (3000 ms ago), Anon 400 → KHÔNG nén; Anon 700 → nén đích 380 (efk = (500 + 320) * 1024 = 839680)
    d2a, ds2a, s2a, b2a = make_env(
        SCRIPT_ON,
        power_txt="  mWakefulness=Awake\n  mLastUserActivityTime=1000 (3000 ms ago)\n",
        mem_kw={"anon": 400, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    d2b, ds2b, s2b, b2b = make_env(
        SCRIPT_ON,
        power_txt="  mWakefulness=Awake\n  mLastUserActivityTime=1000 (3000 ms ago)\n",
        mem_kw={"anon": 700, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r2a = run_sh(d2a, ds2a, s2a, b2a)
        st2a = snap(d2a)
        r2b = run_sh(d2b, ds2b, s2b, b2b)
        st2b = snap(d2b)
        sq2b = [ln.split() for ln in st2b["squeeze_log"].splitlines() if ln.strip()]
        ok2 = (
            r2a.returncode == 0
            and st2a["squeeze_log"] == ""
            and r2b.returncode == 0
            and len(sq2b) >= 1
            and int(sq2b[0][0]) == (500 + (700 - 380)) * 1024
            and st2b["rs"] is not None
            and 300 <= int(st2b["rs"].split()[0]) <= 400
            and "cham: co" in st2b["log"]
        )
        out.append(("17b. Có người chạm (3000 ms ago): Anon 400 → KHÔNG nén; Anon 700 → nén đích 380, log cham: co", ok2, (st2a["squeeze_log"], sq2b, st2b["rs"], st2b["log"])))
    finally:
        shutil.rmtree(d2a, ignore_errors=True)
        shutil.rmtree(d2b, ignore_errors=True)

    # 17c: màn tắt (Dozing) → coi như không ai chạm dù mLastUserActivityTime mới 1000 ms
    d3, ds3, s3, b3 = make_env(
        SCRIPT_ON,
        power_txt="  mWakefulness=Dozing\n  mLastUserActivityTime=1000 (1000 ms ago)\n",
        mem_kw={"anon": 400, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r3 = run_sh(d3, ds3, s3, b3)
        st3 = snap(d3)
        sq3 = [ln.split() for ln in st3["squeeze_log"].splitlines() if ln.strip()]
        ok3 = r3.returncode == 0 and len(sq3) >= 1 and int(sq3[0][0]) == (500 + (400 - 180)) * 1024
        out.append(("17c. Màn tắt (Dozing) → coi như không ai chạm, Anon 400 nén đích 180", ok3, (sq3, st3["rs"])))
    finally:
        shutil.rmtree(d3, ignore_errors=True)

    # 17d: app khách nặng nằm nền (adj 950, 300 MB) + không ai chạm + Anon 450 → KHÔNG nén (mức nhẹ 560)
    d4, ds4, s4, b4 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 450, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        procs=[(6001, 10299, 950, 300, "com.client.heavybg")],
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r4 = run_sh(d4, ds4, s4, b4)
        st4 = snap(d4)
        ok4 = r4.returncode == 0 and st4["squeeze_log"] == ""
        out.append(("17d. App khách nặng nằm nền (adj 950, 300 MB) + không ai chạm + Anon 450 → KHÔNG nén", ok4, (r4.returncode, st4["squeeze_log"])))
    finally:
        shutil.rmtree(d4, ignore_errors=True)

    # 17e: app đang mở 100 MB (adj 0) → đích 230, ngưỡng 310 (Anon 300 không nén; Anon 350 nén với đích 230)
    d5a, ds5a, s5a, b5a = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 300, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        procs=[(6002, 10250, 0, 100, "com.client.openapp")],
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    d5b, ds5b, s5b, b5b = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 350, "cached": 800, "swap_free": 1800, "mem_free": 500, "buffers": 20},
        procs=[(6002, 10250, 0, 100, "com.client.openapp")],
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r5a = run_sh(d5a, ds5a, s5a, b5a)
        st5a = snap(d5a)
        r5b = run_sh(d5b, ds5b, s5b, b5b)
        st5b = snap(d5b)
        sq5b = [ln.split() for ln in st5b["squeeze_log"].splitlines() if ln.strip()]
        ok5 = (
            r5a.returncode == 0
            and st5a["squeeze_log"] == ""
            and r5b.returncode == 0
            and len(sq5b) >= 1
            and int(sq5b[0][0]) == (500 + (350 - 230)) * 1024
            and "app mo 100MB" in st5b["log"]
        )
        out.append(("17e. App đang mở 100 MB (adj 0) → ngưỡng 310 (300 không nén), đích 230 (350 nén đúng đích, log app mo 100MB)", ok5, (st5a["squeeze_log"], sq5b, st5b["log"])))
    finally:
        shutil.rmtree(d5a, ignore_errors=True)
        shutil.rmtree(d5b, ignore_errors=True)

    return out


def case_18_r4_pool_vm_wall():
    """Ca 17f–h (#159): blockdev --flushbufs, page-cluster 3 <-> 0, hình nền động Samsung."""
    out = []
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"
    parts = (
        "major minor  #blocks  name\n\n"
        " 253        0    1048576 dm-0\n"
        "   8        1    2097152 sda1\n"
        "   7        0      65536 loop0\n"
    )

    # 17f: Buffers 60 + không ai chạm → flushbufs dm-0 & sda1, không gọi loop0; có người chạm → không gọi
    d1, ds1, s1, b1 = make_env(
        SCRIPT_ON,
        mem_kw={"anon": 200, "cached": 800, "swap_free": 1800, "buffers": 60},
        partitions_txt=parts,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    d2, ds2, s2, b2 = make_env(
        SCRIPT_ON,
        power_txt="  mWakefulness=Awake\n  mLastUserActivityTime=1000 (3000 ms ago)\n",
        mem_kw={"anon": 200, "cached": 800, "swap_free": 1800, "buffers": 60},
        partitions_txt=parts,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        r1 = run_sh(d1, ds1, s1, b1)
        st1 = snap(d1)
        r2 = run_sh(d2, ds2, s2, b2)
        st2 = snap(d2)
        ok_f = (
            r1.returncode == 0
            and f"blockdev --flushbufs {ds1}/dev/block/dm-0" in st1["blockdev_log"]
            and f"blockdev --flushbufs {ds1}/dev/block/sda1" in st1["blockdev_log"]
            and "loop0" not in st1["blockdev_log"]
            and r2.returncode == 0
            and st2["blockdev_log"] == ""
        )
        out.append(("17f. Buffers 60: không ai chạm → blockdev --flushbufs dm-0 & sda1 (bỏ loop0); có người chạm → không gọi", ok_f, (st1["blockdev_log"], st2["blockdev_log"])))
    finally:
        shutil.rmtree(d1, ignore_errors=True)
        shutil.rmtree(d2, ignore_errors=True)

    # 17g: page-cluster 3 → 0 khi bật; RAMM=0 → trả lại 3
    dg1, dsg1, sg1, bg1 = make_env(SCRIPT_ON, page_cluster="3", mem_kw={"anon": 200}, pre_files={"data/adb/cbguard.rv": done_rv})
    dg2, dsg2, sg2, bg2 = make_env(SCRIPT_OFF, page_cluster="0", mem_kw={"anon": 200})
    try:
        rg1 = run_sh(dg1, dsg1, sg1, bg1)
        stg1 = snap(dg1)
        rg2 = run_sh(dg2, dsg2, sg2, bg2)
        stg2 = snap(dg2)
        ok_g = rg1.returncode == 0 and stg1["page_cluster"] == "0" and rg2.returncode == 0 and stg2["page_cluster"] == "3"
        out.append(("17g. page-cluster: 3 → 0 khi RAMM=1; 0 → 3 khi RAMM=0", ok_g, (stg1["page_cluster"], stg2["page_cluster"])))
    finally:
        shutil.rmtree(dg1, ignore_errors=True)
        shutil.rmtree(dg2, ignore_errors=True)

    # 17h: hình nền động Samsung
    wcomp = "com.android.systemui/com.android.systemui.infinity.InfinityWallpaper"
    wtxt = f"  mWallpaperComponent=ComponentInfo{{{wcomp}}}\n"
    dh1, dsh1, sh1, bh1 = make_env(
        SCRIPT_ON,
        home_txt="priority=0 preferredOrder=0\nvn.cloudblue.launcher/.Home\n",
        wall_txt=wtxt,
        mem_kw={"anon": 200},
    )
    dh2, dsh2, sh2, bh2 = make_env(
        SCRIPT_ON,
        home_txt="priority=0 preferredOrder=0\ncom.sec.android.app.launcher/.activities.LauncherActivity\n",
        wall_txt=wtxt,
        mem_kw={"anon": 200},
    )
    dh3, dsh3, sh3, bh3 = make_env(
        SCRIPT_OFF,
        mem_kw={"anon": 200},
        pre_files={"data/adb/cb_lite_off": f"c:{wcomp}\n"},
    )
    try:
        rh1 = run_sh(dh1, dsh1, sh1, bh1)
        sth1 = snap(dh1)
        rh2 = run_sh(dh2, dsh2, sh2, bh2)
        sth2 = snap(dh2)
        rh3 = run_sh(dh3, dsh3, sh3, bh3)
        sth3 = snap(dh3)
        ok_h = (
            rh1.returncode == 0
            and f"pm disable {wcomp}" in sth1["pm_log"]
            and f"c:{wcomp}" in (sth1["lite"] or "").splitlines()
            and rh2.returncode == 0
            and f"pm disable {wcomp}" not in sth2["pm_log"]
            and f"c:{wcomp}" not in (sth2["lite"] or "").splitlines()
            and rh3.returncode == 0
            and f"pm enable {wcomp}" in sth3["pm_log"]
            and sth3["lite"] is None
        )
        out.append(("17h. Hình nền động: màn CloudBlue → pm disable + ghi c: vào sổ; màn khác → không đụng; RAMM=0 → pm enable", ok_h, (sth1["pm_log"], sth1["lite"], sth2["pm_log"], sth3["pm_log"], sth3["lite"])))
    finally:
        shutil.rmtree(dh1, ignore_errors=True)
        shutil.rmtree(dh2, ignore_errors=True)
        shutil.rmtree(dh3, ignore_errors=True)

    return out


def case_19_r4_tick_restore():
    """Ca 17i–j (#159): ram_tick xem nhanh & Dev.restore_lite nhận dòng c:."""
    out = []

    # 17i: ram_tick trích đúng từ SCRIPT_ON, gọi thật bằng sh
    m_tick = re.search(r"(?ms)^ram_tick\(\) \{.*?^\}", SCRIPT_ON)
    tick_fn = m_tick.group(0) if m_tick else ""
    d = tempfile.mkdtemp(prefix="cbg_tick_")
    ds = to_sh_path(d)
    try:
        os.makedirs(os.path.join(d, "proc"), exist_ok=True)
        os.makedirs(os.path.join(d, "data", "adb"), exist_ok=True)
        harness = (
            "#!/bin/sh\n"
            f"R='{ds}'\n"
            "RAMM=1\n"
            "RTF=$R/data/adb/cbguard.rt\n"
            "ram_go() { echo \"GO:$n:$RGN\" >> \"$R/tick.log\"; }\n"
            + tick_fn
            + "\n"
            # 1) rla=180, ma=350 (>=330 va >=330), n=130, RGN=0 -> goi
            "RGN=0; n=130; ram_tick\n"
            # 2) n=200, RGN=130 (200-130=70 < 120) -> KHONG goi
            "n=200; ram_tick\n"
            # 3) ma=320 (< 330), n=300, RGN=0 -> KHONG goi
            f"printf 'AnonPages: %d kB\\n' $((320 * 1024)) > '{ds}/proc/meminfo'\n"
            "RGN=0; n=300; ram_tick\n"
            # 4) rla=250, ma=380 (>=330 nhung < 250+150=400), n=300, RGN=0 -> KHONG goi
            f"echo '250 0' > '{ds}/data/adb/cbguard.rt'\n"
            f"printf 'AnonPages: %d kB\\n' $((380 * 1024)) > '{ds}/proc/meminfo'\n"
            "RGN=0; n=300; ram_tick\n"
            # 5) rla=250, ma=400 (>=330 va >=400), n=400, RGN=0 -> goi
            f"printf 'AnonPages: %d kB\\n' $((400 * 1024)) > '{ds}/proc/meminfo'\n"
            "RGN=0; n=400; ram_tick\n"
        )
        write_file_lf(os.path.join(d, "data/adb/cbguard.rt"), "180 0")
        write_file_lf(os.path.join(d, "proc/meminfo"), fmt_meminfo(anon=350))
        hf = os.path.join(d, "run_tick.sh")
        write_file_lf(hf, harness, 0o755)
        r = subprocess.run([SH, to_sh_path(hf)], capture_output=True, text=True, timeout=15)
        tlog = [ln.strip() for ln in (read_text(os.path.join(d, "tick.log")) or "").splitlines() if ln.strip()]
        ok_i = bool(tick_fn) and r.returncode == 0 and tlog == ["GO:130:130", "GO:400:400"]
        out.append(("17i. ram_tick: phình ≥ 150 & ≥ 330 → gọi; chưa đủ hoặc < 120 nhịp từ RGN → không gọi", ok_i, (r.returncode, tlog, r.stderr)))
    finally:
        shutil.rmtree(d, ignore_errors=True)

    # 17j: Dev.restore_lite nhận dòng c: (kể cả tên lớp có $, lọc dòng bẩn, chạy thật qua sh kiểm thoát $)
    c1 = "com.android.systemui/com.android.systemui.infinity.InfinityWallpaper"
    c2 = "com.android.systemui/com.android.systemui.infinity.Foo$Bar"
    cat_blob = f"d:com.fake.d1\nu:com.fake.u1\nc:{c1}\nc:{c2}\nc:bad;rm/x\nc:no_slash\n"
    cmds = []

    def fake_sh(cmd, timeout=40):
        cmds.append(cmd)
        if f"cat {rp.GUARD_LITE}" in cmd:
            return 0, cat_blob
        if "RL_OK" in cmd:
            return 0, "RL_OK\n"
        return 0, ""

    dv = rp.Dev(fake_sh, model="SM-G965F", log=lambda *a: None)
    dv._root = True
    cnt = dv.restore_lite()
    c_cmds = [c for c in cmds if 'pm enable "$p"' in c]
    rm_cmds = [c for c in cmds if f"rm -f {rp.GUARD_LITE}" in c]

    # Kiểm chứng 2 lớp shell thật: su -c '...' -> pm enable "$p" giữ nguyên dấu $Bar
    sh_eval_ok = False
    if len(c_cmds) == 1:
        test_cmd = (
            'su() { shift; sh -c "pm() { printf \'PM:%s\\n\' \\"\\$*\\"; }; $1"; }; '
            + c_cmds[0].replace(" >/dev/null 2>&1", "")
        )
        rr = subprocess.run([SH, "-c", test_cmd], capture_output=True, text=True, timeout=15)
        sh_eval_ok = rr.returncode == 0 and f"PM:enable {c1}" in rr.stdout and f"PM:enable {c2}" in rr.stdout

    # Lỗi lô c: → không xoá sổ
    cmds_fail = []

    def fake_sh_fail(cmd, timeout=40):
        cmds_fail.append(cmd)
        if f"cat {rp.GUARD_LITE}" in cmd:
            return 0, f"c:{c1}\n"
        if "RL_OK" in cmd:
            return 1, "ERR\n"
        return 0, ""

    dv_f = rp.Dev(fake_sh_fail, model="SM-G965F", log=lambda *a: None)
    dv_f._root = True
    cnt_f = dv_f.restore_lite()
    ok_j = (
        cnt == 4
        and len(c_cmds) == 1
        and "bad" not in c_cmds[0]
        and "no_slash" not in c_cmds[0]
        and len(rm_cmds) == 1
        and sh_eval_ok
        and cnt_f == 0
        and not any(f"rm -f {rp.GUARD_LITE}" in c for c in cmds_fail)
    )
    out.append(("17j. Dev.restore_lite: nhận dòng c: (kể cả dấu $ thoát an toàn qua 2 lớp shell), lọc dòng bẩn, lỗi lô giữ sổ", ok_j, (cnt, c_cmds, sh_eval_ok, cnt_f)))
    return out


def case_20_r4_cem_boot_upgrade():
    """Ca 18a–e: NE theo CEM thật, mx theo NE, fallback NE=-1, cbram.sh ghi 8, sổ d: → u: khi gói chuyển sang nhóm gỡ."""
    out = []
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"

    # 18a: mẫu dòng thật Android 10 → NE = 1 (configupdater; bỏ picked, CACC, sandboxed_process, SVC, isolated)
    sample_ap = (
        "    Proc # 8: picked  B/ /CEM  trm:80 19566:android.process.media/u0a64 (cch-empty)\n"
        "    Proc # 6: cch    B/ /CACC trm:80 8993:com.android.chrome/u0a203 (cch-client-act)\n"
        "    Proc #10: cch    B/ /CEM  trm:80 9148:com.android.chrome:sandboxed_process0:org.chromium.content.app.Sandb\n"
        "  CUR_TRIM_EMPTY_PROCESSES=6\n"
        "    Proc #14: cch+25 B/ /CEM  trm:60 2019:com.google.android.configupdater/u0a59 (cch-empty)\n"
        "    Proc #18: cch+55 B/ /SVC  trm: 5 9460:com.samsung.android.server.iris/1000 (cch-started-services)\n"
        "    Proc #19: cch+60 B/ /CEM  trm:60 9461:com.example.isolated_proc/u0i2 (cch-empty)\n"
        "  mLastMemoryLevel=0\n"
    )
    da, dsa, sa, ba = make_env(SCRIPT_ON, ap_txt=sample_ap)
    try:
        ra = run_sh(da, dsa, sa, ba)
        sta = snap(da)
        ok_a = (
            ra.returncode == 0
            and "app nen 0/1, can > 6, muc 0" in sta["log"]
        )
        out.append(("18a. NE đếm đúng mẫu dòng Android 10 (kết quả 1: configupdater, bỏ picked/CACC/sandboxed/SVC/isolated)", ok_a, (ra.returncode, sta["log"])))

        # 18d: cbram.sh ghi 8 (cả dha_empty_max, dha_empty_init, -gt 8, 30 -> 8)
        cb = sta["cbram"] or ""
        ok_d = (
            bool(cb)
            and "30 -> 8" in cb
            and "-gt 8" in cb
            and "resetprop -n ro.cfg.dha_empty_max 8" in cb
            and "resetprop -n ro.cfg.dha_empty_init 8" in cb
            and "12" not in cb
            and sh_syntax_ok(cb)
        )
        out.append(("18d. cbram.sh ghi ngưỡng 8 (dha_empty_max/init 8, -gt 8, 30 -> 8)", ok_d, cb))
    finally:
        shutil.rmtree(da, ignore_errors=True)

    # 18b & 18c: cùng RK=14, TE=6:
    # - 18b có 11 dòng CEM đếm được (+2 sandboxed/isolated) → NE=11 → mx = 11 - 6 - 3 = 2
    # - 18c không có dòng CEM nào → NE=-1 → công thức cũ mx = 14 - 6 - 4 = 4
    procs_rk14 = [
        (2101, 10010, 900, 95, "com.sys.h1"),
        (2102, 10010, 905, 80, "com.sys.h2"),
        (2103, 10010, 910, 65, "com.sys.h3"),
        (2104, 10010, 915, 50, "com.sys.h4"),
        (2105, 10010, 920, 40, "com.sys.h5"),
        (2106, 10010, 925, 30, "com.sys.h6"),
    ] + [(2110 + i, 10010, 960, 4, f"com.sys.pad{i}") for i in range(8)]

    ap_ne11 = (
        make_ap_txt(te=6, lv=0, cem=11)
        + "    Proc #20: cch    B/ /CEM  trm:80 9148:com.android.chrome:sandboxed_process0\n"
        + "    Proc #21: cch    B/ /CEM  trm:80 9149:com.foo.isolated/u0i1\n"
    )
    db, dsb, sb, bb = make_env(
        SCRIPT_ON,
        ap_txt=ap_ne11,
        procs=procs_rk14,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    dc, dsc, sc, bc = make_env(
        SCRIPT_ON,
        ap_txt="  CUR_TRIM_EMPTY_PROCESSES=6\n  mLastMemoryLevel=0\n",
        procs=procs_rk14,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        rb = run_sh(db, dsb, sb, bb)
        stb = snap(db)
        kb = [ln.strip() for ln in stb["kill_log"].splitlines() if ln.strip()]
        ok_b = (
            rb.returncode == 0
            and kb == ["-9 2101", "-9 2102"]
            and "app nen 14/11" in stb["log"]
        )
        out.append(("18b. mx theo NE: RK=14, NE=11, TE=6 → đóng đúng 2 app (NE-TE-3) và log app nen 14/11", ok_b, (kb, stb["log"])))

        rc = run_sh(dc, dsc, sc, bc)
        stc = snap(dc)
        kc = [ln.strip() for ln in stc["kill_log"].splitlines() if ln.strip()]
        ok_c = (
            rc.returncode == 0
            and kc == ["-9 2101", "-9 2102", "-9 2103", "-9 2104"]
            and "app nen 14/-1" in stc["log"]
        )
        out.append(("18c. Không có dòng CEM → NE=-1, giữ công thức cũ RK-TE-4 (đóng 4 app) và log app nen 14/-1", ok_c, (kc, stc["log"])))
    finally:
        shutil.rmtree(db, ignore_errors=True)
        shutil.rmtree(dc, ignore_errors=True)

    # 18e: sổ có d:com.fake.rm1 (nay thuộc RAM_RM_PKGS) → pm enable rồi pm uninstall -k, sổ thành u:com.fake.rm1; u:com.fake.off1 giữ nguyên
    rm1 = SHORT_RM[0]
    off1 = SHORT_OFF[0]
    de, dse, se, be = make_env(
        SCRIPT_ON,
        pkgs_state=make_pkgs_state(state_overrides={rm1: "disabled", off1: "uninstalled"}),
        pre_files={"data/adb/cb_lite_off": f"d:{rm1}\nu:{off1}\n"},
    )
    try:
        re_ = run_sh(de, dse, se, be)
        ste = snap(de)
        pm_lines = [ln.strip() for ln in ste["pm_log"].splitlines() if ln.strip()]
        en_cmd = f"pm enable --user 0 {rm1}"
        un_cmd = f"pm uninstall -k --user 0 {rm1}"
        lite_lines = set((ste["lite"] or "").splitlines())
        ok_e = (
            re_.returncode == 0
            and en_cmd in pm_lines
            and un_cmd in pm_lines
            and pm_lines.index(en_cmd) < pm_lines.index(un_cmd)
            and ste["pkgs"].get(rm1) == "uninstalled"
            and f"u:{rm1}" in lite_lines
            and f"d:{rm1}" not in lite_lines
            and f"u:{off1}" in lite_lines
            and f"install-existing --user 0 {off1}" not in ste["cmd_log"]
        )
        out.append(("18e. Sổ có d:com.fake.rm1 (nhóm gỡ) → pm enable rồi pm uninstall -k, sổ thành u:com.fake.rm1; u:com.fake.off1 giữ nguyên", ok_e, (pm_lines, sorted(lite_lines), ste["pkgs"].get(rm1))))
    finally:
        shutil.rmtree(de, ignore_errors=True)

    return out


def case_21_r4_ram_ao():
    """Nhóm 19 (#161): RAM ảo thêm (ram_ao, ram_swap_gb, sd swapoff, guard_script RAO/RAB)."""
    out = []
    done_rv = f"{BOOT_ID}|{rp.RAM_LIST_VER}|1|"
    sw_hdr = "Filename\t\t\t\tType\t\tSize\tUsed\tPriority\n"
    sw_vn = sw_hdr + "/dev/block/vnswap0                      partition\t2097148\t0\t-1\n"
    sw_both_idle = sw_vn + "/data/adb/cbram.swp                     file\t\t4194300\t102400\t-2\n"

    # 19a: chưa có gì + còn 40 GB → fallocate đúng "4294967296", mkswap, swapon; nhật ký « RAM ao: them 4 GB »
    da, dsa, sa, ba = make_env(
        SCRIPT_ON,
        swaps_txt=sw_vn,
        df_kb=40 * 1024 * 1024,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        ra = run_sh(da, dsa, sa, ba)
        sta = snap(da)
        slogs = [ln.strip() for ln in sta["swap_log"].splitlines() if ln.strip()]
        rsw_p = f"{dsa}/data/adb/cbram.swp"
        ok_a = (
            ra.returncode == 0
            and slogs == [
                f"fallocate -l 4294967296 {rsw_p}",
                f"mkswap {rsw_p}",
                f"swapon {rsw_p}",
            ]
            and sta["rsw_exists"]
            and "RAM ao: them 4 GB" in sta["log"]
        )
        out.append(("19a. Chưa có gì + còn 40 GB → fallocate 4294967296, mkswap, swapon & log RAM ao: them 4 GB", ok_a, (ra.returncode, slogs, sta["rsw_exists"], sta["log"])))
    finally:
        shutil.rmtree(da, ignore_errors=True)

    # 19b: /proc/swaps đã có cbram.swp 4194300 KB → không gọi lệnh nào
    db, dsb, sb, bb = make_env(
        SCRIPT_ON,
        swaps_txt=sw_both_idle,
        df_kb=40 * 1024 * 1024,
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbram.swp": "x"},
    )
    try:
        rb = run_sh(db, dsb, sb, bb)
        stb = snap(db)
        ok_b = rb.returncode == 0 and stb["swap_log"] == "" and stb["rsw_exists"]
        out.append(("19b. /proc/swaps đã có cbram.swp 4194300 KB → không gọi lệnh nào", ok_b, (rb.returncode, stb["swap_log"], stb["rsw_exists"])))
    finally:
        shutil.rmtree(db, ignore_errors=True)

    # 19c: còn 10 GB (< 4+8) → không tạo
    dc, dsc, sc, bc = make_env(
        SCRIPT_ON,
        swaps_txt=sw_vn,
        df_kb=10 * 1024 * 1024,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        rc = run_sh(dc, dsc, sc, bc)
        stc = snap(dc)
        ok_c = rc.returncode == 0 and stc["swap_log"] == "" and not stc["rsw_exists"]
        out.append(("19c. Bộ nhớ trong còn 10 GB (< 4+8) → không tạo", ok_c, (rc.returncode, stc["swap_log"], stc["rsw_exists"])))
    finally:
        shutil.rmtree(dc, ignore_errors=True)

    # 19d: đang bật mà bộ nhớ trong còn 1 GB → swapoff + xoá tệp; không tạo lại khi vẫn < 12 GB
    dd, dsd, sd_, bd = make_env(
        SCRIPT_ON,
        swaps_txt=sw_both_idle,
        df_kb=1 * 1024 * 1024,
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbram.swp": "x"},
    )
    try:
        rd_ = run_sh(dd, dsd, sd_, bd)
        std = snap(dd)
        slogs_d = [ln.strip() for ln in std["swap_log"].splitlines() if ln.strip()]
        ok_d = (
            rd_.returncode == 0
            and slogs_d == [f"swapoff {dsd}/data/adb/cbram.swp"]
            and not std["rsw_exists"]
            and "RAM ao: tra lai" in std["log"]
        )
        out.append(("19d. Đang bật mà bộ nhớ trong còn 1 GB → swapoff + xoá tệp, không tạo lại khi vẫn < 12 GB", ok_d, (rd_.returncode, slogs_d, std["rsw_exists"], std["log"])))
    finally:
        shutil.rmtree(dd, ignore_errors=True)

    # 19e: RAMM=0 mà đang bật → swapoff + xoá
    de, dse, se, be = make_env(
        SCRIPT_OFF,
        swaps_txt=sw_both_idle,
        df_kb=40 * 1024 * 1024,
        pre_files={"data/adb/cbram.swp": "x"},
    )
    try:
        re_ = run_sh(de, dse, se, be)
        ste = snap(de)
        slogs_e = [ln.strip() for ln in ste["swap_log"].splitlines() if ln.strip()]
        ok_e = (
            re_.returncode == 0
            and slogs_e == [f"swapoff {dse}/data/adb/cbram.swp"]
            and not ste["rsw_exists"]
        )
        out.append(("19e. RAMM=0 mà đang bật → swapoff + xoá tệp", ok_e, (re_.returncode, slogs_e, ste["rsw_exists"])))
    finally:
        shutil.rmtree(de, ignore_errors=True)

    # 19f: tệp còn từ lần khởi động trước, đúng cỡ (giả stat trả đúng) → chỉ swapon, không fallocate / mkswap
    df_, dsf, sf, bf = make_env(
        SCRIPT_ON,
        swaps_txt=sw_vn,
        df_kb=40 * 1024 * 1024,
        stat_size="4294967296",
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbram.swp": "x"},
    )
    try:
        rf = run_sh(df_, dsf, sf, bf)
        stf = snap(df_)
        slogs_f = [ln.strip() for ln in stf["swap_log"].splitlines() if ln.strip()]
        ok_f = (
            rf.returncode == 0
            and slogs_f == [f"swapon {dsf}/data/adb/cbram.swp"]
            and stf["rsw_exists"]
        )
        out.append(("19f. Tệp còn từ lần khởi động trước, đúng cỡ → chỉ swapon, không fallocate / mkswap", ok_f, (rf.returncode, slogs_f, stf["rsw_exists"])))
    finally:
        shutil.rmtree(df_, ignore_errors=True)

    # 19g: swapon hỏng → xoá tệp, ghi cbguard.sw = BID, lượt sau cùng BID không thử lại
    dg, dsg, sg, bg = make_env(
        SCRIPT_ON,
        swaps_txt=sw_vn,
        df_kb=40 * 1024 * 1024,
        swapon_fail=True,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        rg1 = run_sh(dg, dsg, sg, bg)
        stg1 = snap(dg)
        if os.path.exists(os.path.join(dg, "swap.log")):
            os.remove(os.path.join(dg, "swap.log"))
        rg2 = run_sh(dg, dsg, sg, bg)
        stg2 = snap(dg)
        ok_g = (
            rg1.returncode == 0
            and not stg1["rsw_exists"]
            and stg1["sw_file"] == BOOT_ID
            and "khong bat duoc" in stg1["log"]
            and rg2.returncode == 0
            and stg2["swap_log"] == ""
            and not stg2["rsw_exists"]
        )
        out.append(("19g. swapon hỏng → xoá tệp, ghi cbguard.sw = BID, lượt sau cùng BID không thử lại", ok_g, (stg1["sw_file"], stg1["rsw_exists"], stg1["log"], stg2["swap_log"])))
    finally:
        shutil.rmtree(dg, ignore_errors=True)

    # 19h: không có vnswap0 trong /proc/swaps → không tạo
    dh, dsh, sh_, bh = make_env(
        SCRIPT_ON,
        swaps_txt=sw_hdr,
        df_kb=40 * 1024 * 1024,
        pre_files={"data/adb/cbguard.rv": done_rv},
    )
    try:
        rh = run_sh(dh, dsh, sh_, bh)
        sth = snap(dh)
        ok_h = rh.returncode == 0 and sth["swap_log"] == "" and not sth["rsw_exists"]
        out.append(("19h. Không có vnswap0 trong /proc/swaps → không tạo", ok_h, (rh.returncode, sth["swap_log"], sth["rsw_exists"])))
    finally:
        shutil.rmtree(dh, ignore_errors=True)

    # 19i: us lớn hơn RAM trống (mT=1300, mT-900=400, us=600) → không swapoff
    sw_heavy = sw_vn + "/data/adb/cbram.swp                     file\t\t4194300\t614400\t-2\n"
    di, dsi, si, bi = make_env(
        SCRIPT_ON,
        swaps_txt=sw_heavy,
        df_kb=1 * 1024 * 1024,
        mem_kw={"mem_free": 500, "cached": 800, "anon": 200, "swap_free": 1800},
        pre_files={"data/adb/cbguard.rv": done_rv, "data/adb/cbram.swp": "x"},
    )
    try:
        ri = run_sh(di, dsi, si, bi)
        sti = snap(di)
        ok_i = ri.returncode == 0 and sti["swap_log"] == "" and sti["rsw_exists"]
        out.append(("19i. us lớn hơn RAM trống (600 >= 1300-900) → không swapoff", ok_i, (ri.returncode, sti["swap_log"], sti["rsw_exists"])))
    finally:
        shutil.rmtree(di, ignore_errors=True)

    # 19j: ram_swap_gb: None/True/False/0/4/12/-3/"6"/"x"/nan
    j_vals = [
        (None, rp.RAM_SWAP_GB),
        (True, rp.RAM_SWAP_GB),
        (False, 0),
        (0, 0),
        (4, 4),
        (12, 8),
        (-3, 0),
        ("6", 6),
        ("x", rp.RAM_SWAP_GB),
        (float("nan"), rp.RAM_SWAP_GB),
    ]
    j_bad = [(x, rp.ram_swap_gb(x), exp) for x, exp in j_vals if rp.ram_swap_gb(x) != exp]
    out.append(("19j. ram_swap_gb: None/True/False/0/4/12/-3/'6'/'x'/nan", not j_bad, j_bad))

    # 19k: sd "1reboot" và sd "0userrequested" có gọi swapoff khi có tệp, mã trả về vẫn 0 và 1; sd "" không gọi
    m_sd = re.search(r"(?ms)^sd\(\) \{.*?^\}", SCRIPT_ON)
    sd_fn = m_sd.group(0) if m_sd else ""
    dk = tempfile.mkdtemp(prefix="cbg_sd_")
    dsk = to_sh_path(dk)
    try:
        os.makedirs(os.path.join(dk, "data", "adb"), exist_ok=True)
        write_file_lf(os.path.join(dk, "data/adb/cbram.swp"), "x")
        h_sd = (
            "#!/bin/sh\n"
            f"R='{dsk}'\n"
            "RSW=$R/data/adb/cbram.swp\n"
            "RB=reboot,cbguard\n"
            "lg() { :; }\n"
            "setprop() { echo \"setprop $*\" >> \"$R/sp.log\"; }\n"
            "swapoff() { echo \"swapoff $*\" >> \"$R/so.log\"; }\n"
            + sd_fn
            + "\n"
            "sd '1reboot'; rc1=$?; wait\n"
            "n1=$(wc -l < \"$R/so.log\" 2>/dev/null || echo 0)\n"
            ": > \"$R/so.log\"\n"
            "sd '0userrequested'; rc2=$?; wait\n"
            "n2=$(wc -l < \"$R/so.log\" 2>/dev/null || echo 0)\n"
            ": > \"$R/so.log\"\n"
            "sd ''; rc3=$?; wait\n"
            "n3=$(wc -l < \"$R/so.log\" 2>/dev/null || echo 0)\n"
            "printf '%s|%s|%s|%s|%s|%s\\n' \"$rc1\" \"$n1\" \"$rc2\" \"$n2\" \"$rc3\" \"$n3\"\n"
        )
        hf = os.path.join(dk, "run_sd.sh")
        write_file_lf(hf, h_sd, 0o755)
        rk = subprocess.run([SH, to_sh_path(hf)], capture_output=True, text=True, timeout=15)
        parts = [p.strip() for p in rk.stdout.strip().split("|")]
        ok_k = bool(sd_fn) and rk.returncode == 0 and parts == ["0", "1", "1", "1", "0", "0"]
        out.append(("19k. sd '1reboot' (rc=0) và sd '0userrequested' (rc=1) gọi swapoff khi có tệp; sd '' (rc=0) không gọi", ok_k, (rk.returncode, rk.stdout, rk.stderr)))
    finally:
        shutil.rmtree(dk, ignore_errors=True)

    # 19l: guard_script(ram=1, ram_gb=6) có RAO=6 và RAB=6442450944; ram=0 → RAO=0; không còn chuỗi "__RA"
    g6 = rp.guard_script(85, ram=1, ram_gb=6)
    g0 = rp.guard_script(85, ram=0, ram_gb=6)
    ok_l = (
        sh_syntax_ok(g6)
        and sh_syntax_ok(g0)
        and re.search(r"^RAO=6$", g6, re.M) is not None
        and re.search(r"^RAB=6442450944$", g6, re.M) is not None
        and re.search(r"^RAO=0$", g0, re.M) is not None
        and re.search(r"^RAB=0$", g0, re.M) is not None
        and "__RA" not in g6
        and "__RA" not in g0
    )
    out.append(("19l. guard_script(ram=1, ram_gb=6) → RAO=6, RAB=6442450944; ram=0 → RAO=0; không còn '__RA'", ok_l, (re.findall(r"^RA[OB]=.*$", g6, re.M), re.findall(r"^RA[OB]=.*$", g0, re.M))))

    return out


# Chạy song song các ca độc lập (tối đa 4 luồng để chạy nhanh trên Windows)
JOBS = [case_2, case_3, case_4, case_5, case_6, case_7, case_8, case_9, case_10, case_11, case_12, case_13, case_15, case_16, case_17_r4_squeeze, case_18_r4_pool_vm_wall, case_19_r4_tick_restore, case_20_r4_cem_boot_upgrade, case_21_r4_ram_ao]
with ThreadPoolExecutor(max_workers=4) as ex:
    futs = [ex.submit(fn) for fn in JOBS]
    for fut in futs:
        res = fut.result()
        if isinstance(res, list):
            for name, ok, more in res:
                ck(name, ok, more)
        else:
            name, ok, more = res
            ck(name, ok, more)

dt = time.monotonic() - T0
print(f"\nKẾT QUẢ test_0101r3_ram: {n_ok[0]}/{n_ok[0] + len(bad)} ĐẠT ({len(bad)} LỖI) · {dt:.2f}s", flush=True)
sys.exit(1 if bad else 0)

# -*- coding: utf-8 -*-
# cb-gen: 2026122106
"""realadbwd.py — canh adbd treo khi Box chuyển USB → LAN trên bo Samsung Android 10 có root Magisk. #39 #41 · 21/12/2026.

Khi Box chuyển USB → LAN, trên một số bo `adbd` bị treo: kernel vẫn mở cổng 5555 nhưng `adbd` không trả lời gói bắt tay ADB
(`CNXN`), khiến máy chủ thấy "offline" mãi. Công cụ này đặt một script POSIX sh nhỏ tại `/data/adb/cloudblue/cb_adbwd.sh` và
một script khởi động mỏng tại `/data/adb/service.d/cb_adbwd.sh` (chỉ chạy SAU khi máy bật xong). Khi `eth0` có IPv4 + cổng
5555 bật + `adbd` đang chạy, script gửi gói bắt tay ADB thật tới 127.0.0.1:5555; nếu treo 2 lần liên tiếp (cách nhau ≥ 5 s)
thì chạy `setprop ctl.restart adbd` + `kill -9` với giãn cách tăng dần (30 → 60 → 120 → 300 → 600 s). Nếu `adbd` chính kẹt
cứng trong nhân (kill -9 không chết), script ghi chẩn đoán `/proc` và chạy `adbd` dự phòng ở cổng 5556 kèm chuyển hướng
iptables 5555 → 5556 trên `eth0`, tự dọn ngay khi `eth0` mất IP hoặc cổng 5555 sống lại.

  status(sh)                    → dict chỉ đọc {read, root, files_ok, running, ver, restarts, backup, backups, log}
  parse_status(out)             → hàm thuần tách kết quả đọc trạng thái
  ensure(sh, push, live, log)   → dict {ok, state, st}
  undo(sh)                      → dừng vòng + dự phòng + luật iptables + gỡ sạch tệp, nhật ký, khoá (an toàn khi gọi nhiều lần)
"""
import hashlib
import os
import re
import tempfile
import time

ADBWD_VER = "21.12v3"
DIR = "/data/adb/cloudblue"
BIN = DIR + "/cb_adbwd.sh"
BOOT = "/data/adb/service.d/cb_adbwd.sh"

SCRIPT = (
    "#!/system/bin/sh\n"
    f"# cb_adbwd {ADBWD_VER} (CloudBlue)\n"
    "# Watchdog for hung adbd after Box switches USB to LAN, with backup adbd on 5556.\n"
    "# Pure POSIX sh (mksh/toybox, bash, dash). Never writes partitions or USB config.\n"
    "\n"
    'ROOT="${CB_ROOT:-}"\n'
    'PROC="${CB_PROC:-/proc}"\n'
    'D="${ROOT}/data/adb/cloudblue"\n'
    'LOCK="${ROOT}/dev/.cb_adbwd"\n'
    'PIDF="$LOCK/pid"\n'
    'BPIDF="$LOCK/bpid"\n'
    'LOG="$D/adbwd.log"\n'
    'CNT="$D/adbwd.cnt"\n'
    'BCNT="$D/adbwd.bcnt"\n'
    'NAP="${CB_WD_NAP:-10}"\n'
    'BNAP="${CB_WD_BNAP:-2}"\n'
    'BCHK55="${CB_WD_BCHK55:-60}"\n'
    'BCHK56="${CB_WD_BCHK56:-30}"\n'
    'MAX_LOOPS="${CB_WD_LOOPS:-0}"\n'
    'ADBD_EXE="${CB_WD_ADBD:-}"\n'
    "PORT_CHANGED=0\n"
    "\n"
    "now_s() {\n"
    "    v=\n"
    "    if [ -r /proc/uptime ]; then\n"
    "        v=$(cut -d. -f1 /proc/uptime 2>/dev/null | tr -dc '0-9')\n"
    "    fi\n"
    '    [ -n "$v" ] || v=$(date +%s 2>/dev/null | tr -dc \'0-9\')\n'
    '    echo "${v:-0}"\n'
    "}\n"
    "\n"
    "comm_of() {\n"
    '    cat "${PROC}/$1/comm" 2>/dev/null | tr -d \'\\r\\n\'\n'
    "}\n"
    "\n"
    "is_mine() {\n"
    '    p="$1"\n'
    '    [ -n "$p" ] || return 1\n'
    '    case "$p" in *[!0-9]*) return 1 ;; esac\n'
    '    kill -0 "$p" 2>/dev/null || return 1\n'
    '    [ -r "/proc/$p/cmdline" ] || return 1\n'
    '    tr \'\\000\' \' \' < "/proc/$p/cmdline" 2>/dev/null | grep -q "cb_adbwd"\n'
    "}\n"
    "\n"
    "log_line() {\n"
    '    mkdir -p "$D" 2>/dev/null\n'
    '    printf \'%s\\n\' "$1" >> "$LOG"\n'
    '    n=$(wc -l < "$LOG" 2>/dev/null | tr -dc \'0-9\')\n'
    '    if [ -n "$n" ] && [ "$n" -gt 200 ]; then\n'
    '        tail -n 200 "$LOG" > "$LOG.tmp" 2>/dev/null && mv -f "$LOG.tmp" "$LOG" 2>/dev/null\n'
    "    fi\n"
    "}\n"
    "\n"
    "find_nc() {\n"
    "    if command -v toybox >/dev/null 2>&1; then\n"
    "        if toybox 2>/dev/null | tr ' ' '\\n' | grep -qx nc; then\n"
    "            NC_MODE=toybox; return 0\n"
    "        fi\n"
    "        if toybox nc --help >/dev/null 2>&1; then\n"
    "            NC_MODE=toybox; return 0\n"
    "        fi\n"
    "    fi\n"
    '    if [ -x "${ROOT}/data/adb/magisk/busybox" ]; then\n'
    "        NC_MODE=busybox; return 0\n"
    "    fi\n"
    "    if command -v nc >/dev/null 2>&1; then\n"
    "        NC_MODE=nc; return 0\n"
    "    fi\n"
    "    NC_MODE=\n"
    "    return 1\n"
    "}\n"
    "\n"
    "_to_nc() {\n"
    '    port="${1:-5555}"\n'
    "    if command -v timeout >/dev/null 2>&1; then\n"
    '        case "$NC_MODE" in\n'
    '            toybox) timeout 6 toybox nc 127.0.0.1 "$port" ;;\n'
    '            busybox) timeout 6 "${ROOT}/data/adb/magisk/busybox" nc 127.0.0.1 "$port" ;;\n'
    '            nc) timeout 6 nc 127.0.0.1 "$port" ;;\n'
    "            *) return 127 ;;\n"
    "        esac\n"
    "    else\n"
    '        case "$NC_MODE" in\n'
    '            toybox) toybox nc -w 5 127.0.0.1 "$port" ;;\n'
    '            busybox) "${ROOT}/data/adb/magisk/busybox" nc -w 5 127.0.0.1 "$port" ;;\n'
    '            nc) nc -w 5 127.0.0.1 "$port" ;;\n'
    "            *) return 127 ;;\n"
    "        esac\n"
    "    fi\n"
    "}\n"
    "\n"
    "do_probe() {\n"
    '    p_port="${1:-5555}"\n'
    "    if ! find_nc; then\n"
    "        echo NA\n"
    "        return 0\n"
    "    fi\n"
    '    tdir="$D"\n'
    '    if ! mkdir -p "$tdir" 2>/dev/null || [ ! -w "$tdir" ]; then\n'
    '        tdir="${TMPDIR:-${ROOT}/tmp}"\n'
    '        mkdir -p "$tdir" 2>/dev/null || tdir="/tmp"\n'
    "    fi\n"
    '    rcf="$tdir/.probe_rc.$$"\n'
    '    rm -f "$rcf"\n'
    "    out=$(\n"
    "        {\n"
    "            printf 'CNXN\\000\\000\\000\\001\\000\\000\\004\\000\\007\\000\\000\\000\\062\\002\\000\\000\\274\\261\\247\\261host::\\000'\n"
    "            sleep 3\n"
    "        } | {\n"
    "            (\n"
    '                _to_nc "$p_port" 2>/dev/null\n'
    '                printf \'%s\' "$?" > "$rcf"\n'
    "            ) | head -c 4\n"
    "        }\n"
    "    )\n"
    "    rc=\n"
    '    [ -f "$rcf" ] && rc=$(cat "$rcf" 2>/dev/null)\n'
    '    rm -f "$rcf"\n'
    '    case "$out" in\n'
    "        AUTH|CNXN|STLS) echo OK; return 0 ;;\n"
    "    esac\n"
    '    if [ -n "$out" ]; then\n'
    "        echo NA\n"
    "        return 0\n"
    "    fi\n"
    '    case "$rc" in\n'
    "        0|124|137|143) echo HANG; return 0 ;;\n"
    "        *) echo NA; return 0 ;;\n"
    "    esac\n"
    "}\n"
    "\n"
    "find_adbd_exe() {\n"
    '    if [ -n "${CB_WD_ADBD:-}" ]; then\n'
    '        ADBD_EXE="$CB_WD_ADBD"\n'
    "        return 0\n"
    "    fi\n"
    '    if [ -n "$ADBD_EXE" ] && [ -x "$ADBD_EXE" ]; then\n'
    "        return 0\n"
    "    fi\n"
    "    for p in $(pidof adbd 2>/dev/null); do\n"
    '        exe=$(readlink "${PROC}/$p/exe" 2>/dev/null | tr -d \'\\r\')\n'
    '        exe="${exe% (deleted)}"\n'
    '        if [ -n "$exe" ] && [ -f "$exe" ] && [ -x "$exe" ]; then\n'
    '            ADBD_EXE="$exe"\n'
    "            return 0\n"
    "        fi\n"
    "    done\n"
    "    for cand in /system/bin/adbd /apex/com.android.adbd/bin/adbd /sbin/adbd; do\n"
    '        if [ -f "$cand" ] && [ -x "$cand" ]; then\n'
    '            ADBD_EXE="$cand"\n'
    "            return 0\n"
    "        fi\n"
    "    done\n"
    "    return 1\n"
    "}\n"
    "\n"
    "diag_adbd() {\n"
    '    tag="$1"\n'
    "    shift\n"
    "    n_lines=0\n"
    "    now_d=$(now_s)\n"
    '    for dp in "$@"; do\n'
    '        [ "$n_lines" -ge 25 ] && break\n'
    '        [ -d "${PROC}/$dp" ] || continue\n'
    '        st=$(grep \'^State:\' "${PROC}/$dp/status" 2>/dev/null | head -n 1 | tr \'\\t\\r\' \'  \' | sed \'s/  */ /g; s/ $//\')\n'
    '        log_line "up=$now_d diag=$tag pid=$dp ${st:-State: ?}"\n'
    "        n_lines=$((n_lines + 1))\n"
    '        for td in "${PROC}/$dp/task"/*; do\n'
    '            [ "$n_lines" -ge 25 ] && break\n'
    '            [ -d "$td" ] || continue\n'
    '            tid="${td##*/}"\n'
    '            tc=$(cat "$td/comm" 2>/dev/null | tr -d \'\\r\\n\')\n'
    '            ts=$(grep \'^State:\' "$td/status" 2>/dev/null | head -n 1 | tr \'\\t\\r\' \'  \' | sed \'s/^State: *//; s/  */ /g; s/ $//\')\n'
    '            [ "$tag" = "stuck" ] && [ "$tid" != "$dp" ] && case "$ts" in D*) ;; *) continue ;; esac\n'
    '            tw=$(cat "$td/wchan" 2>/dev/null | tr \'\\r\\n\\t\' \'   \' | sed \'s/  */ /g; s/^ //; s/ $//\')\n'
    '            tk=$(head -n 6 "$td/stack" 2>/dev/null | tr \'\\r\' \' \' | tr \'\\n\' \';\' | sed \'s/;*$//\')\n'
    '            log_line "up=$now_d diag=$tag tid=$tid comm=${tc:-?} state=${ts:-?} wchan=${tw:-?} stack=${tk:-?}"\n'
    "            n_lines=$((n_lines + 1))\n"
    "        done\n"
    "    done\n"
    "}\n"
    "\n"
    "# init can leave a frozen adbd alive after ctl.restart (state stays restarting): force-kill the old pid\n"
    "# returns 1 if old adbd stays alive (D-state) with no new adbd pid, else 0\n"
    "restart_adbd() {\n"
    "    old=$(pidof adbd 2>/dev/null)\n"
    "    setprop ctl.restart adbd\n"
    '    [ -n "$old" ] || return 0\n'
    "    sleep 3\n"
    '    still=""\n'
    "    for op in $old; do\n"
    '        if kill -0 "$op" 2>/dev/null && [ "$(comm_of "$op")" = "adbd" ]; then\n'
    '            still="$still $op"\n'
    "        fi\n"
    "    done\n"
    '    [ -n "$still" ] || return 0\n'
    "    diag_adbd pre_kill $still\n"
    "    for op in $still; do\n"
    '        [ "$(comm_of "$op")" = "adbd" ] && kill -9 "$op" 2>/dev/null\n'
    "    done\n"
    "    sleep 2\n"
    '    stuck=""\n'
    "    for op in $still; do\n"
    '        if kill -0 "$op" 2>/dev/null && [ "$(comm_of "$op")" = "adbd" ]; then\n'
    '            stuck="$stuck $op"\n'
    "        fi\n"
    "    done\n"
    '    [ -n "$stuck" ] || return 0\n'
    "    has_new=0\n"
    "    for np in $(pidof adbd 2>/dev/null); do\n"
    "        is_old=0\n"
    "        for op in $old; do\n"
    '            [ "$np" = "$op" ] && is_old=1 && break\n'
    "        done\n"
    '        if [ "$is_old" -eq 0 ] && kill -0 "$np" 2>/dev/null && [ "$(comm_of "$np")" = "adbd" ]; then\n'
    "            has_new=1\n"
    "            break\n"
    "        fi\n"
    "    done\n"
    '    if [ "$has_new" -eq 0 ]; then\n'
    "        diag_adbd stuck $stuck\n"
    "        return 1\n"
    "    fi\n"
    "    return 0\n"
    "}\n"
    "\n"
    "_ipt() {\n"
    '    err=$(iptables -w "$@" 2>&1)\n'
    "    rc=$?\n"
    '    if [ "$rc" -eq 0 ]; then\n'
    "        return 0\n"
    "    fi\n"
    '    if [ "$rc" -eq 2 ]; then\n'
    '        iptables "$@" >/dev/null 2>&1\n'
    "        return $?\n"
    "    fi\n"
    '    case "$err" in\n'
    '        *"-w"*|*"unknown option"*|*"unrecognized"*|*"invalid option"*)\n'
    '            iptables "$@" >/dev/null 2>&1\n'
    "            return $?\n"
    "            ;;\n"
    "    esac\n"
    '    return "$rc"\n'
    "}\n"
    "\n"
    "ipt_add() {\n"
    "    command -v iptables >/dev/null 2>&1 || return 1\n"
    "    if _ipt -t nat -C PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556; then\n"
    "        return 0\n"
    "    fi\n"
    "    _ipt -t nat -A PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556\n"
    "}\n"
    "\n"
    "ipt_del() {\n"
    "    command -v iptables >/dev/null 2>&1 || return 0\n"
    "    i=0\n"
    '    while [ "$i" -lt 5 ]; do\n'
    "        _ipt -t nat -D PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556 || break\n"
    "        i=$((i + 1))\n"
    "    done\n"
    "    return 0\n"
    "}\n"
    "\n"
    "get_bpid() {\n"
    '    [ -f "$BPIDF" ] || return 1\n'
    '    bp=$(cat "$BPIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '    [ -n "$bp" ] || return 1\n'
    '    kill -0 "$bp" 2>/dev/null || return 1\n'
    '    [ "$(comm_of "$bp")" = "adbd" ] || return 1\n'
    '    echo "$bp"\n'
    "    return 0\n"
    "}\n"
    "\n"
    "find_new_adbd() {\n"
    '    b_before="$1"\n'
    "    for np in $(pidof adbd 2>/dev/null); do\n"
    "        seen_before=0\n"
    "        for op in $b_before; do\n"
    '            [ "$np" = "$op" ] && seen_before=1 && break\n'
    "        done\n"
    '        if [ "$seen_before" -eq 0 ] && kill -0 "$np" 2>/dev/null && [ "$(comm_of "$np")" = "adbd" ]; then\n'
    '            echo "$np"\n'
    "            return 0\n"
    "        fi\n"
    "    done\n"
    "    return 1\n"
    "}\n"
    "\n"
    "stop_backup() {\n"
    "    ipt_del\n"
    '    if [ -f "$BPIDF" ]; then\n'
    '        bp=$(cat "$BPIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '        if [ -n "$bp" ] && [ "$bp" != "$$" ]; then\n'
    '            if kill -0 "$bp" 2>/dev/null && [ "$(comm_of "$bp")" = "adbd" ]; then\n'
    '                kill "$bp" 2>/dev/null\n'
    "                sleep 1\n"
    '                if kill -0 "$bp" 2>/dev/null && [ "$(comm_of "$bp")" = "adbd" ]; then\n'
    '                    kill -9 "$bp" 2>/dev/null\n'
    "                fi\n"
    "            fi\n"
    "        fi\n"
    '        rm -f "$BPIDF" 2>/dev/null\n'
    "    fi\n"
    "    cur_p=$(getprop service.adb.tcp.port 2>/dev/null | tr -d '\\r\\n')\n"
    '    if [ "$cur_p" = "5556" ] || [ "${PORT_CHANGED:-0}" -eq 1 ]; then\n'
    "        setprop service.adb.tcp.port 5555\n"
    "        PORT_CHANGED=0\n"
    "    fi\n"
    "    return 0\n"
    "}\n"
    "\n"
    "start_backup() {\n"
    "    bp=$(get_bpid)\n"
    '    if [ -n "$bp" ] && [ "$(do_probe 5556)" = "OK" ]; then\n'
    "        return 0\n"
    "    fi\n"
    '    [ -f "$BPIDF" ] && stop_backup\n'
    '    [ -n "$ADBD_EXE" ] || find_adbd_exe\n'
    '    if [ -z "$ADBD_EXE" ]; then\n'
    "        stop_backup\n"
    '        log_line "up=$(now_s) backup fail reason=no_adbd_exe"\n'
    "        return 1\n"
    "    fi\n"
    "    before_pids=$(pidof adbd 2>/dev/null)\n"
    "    PORT_CHANGED=1\n"
    "    setprop service.adb.tcp.port 5556\n"
    "    if command -v setsid >/dev/null 2>&1; then\n"
    '        setsid "$ADBD_EXE" </dev/null >/dev/null 2>&1 &\n'
    "    else\n"
    '        "$ADBD_EXE" </dev/null >/dev/null 2>&1 &\n'
    "    fi\n"
    "    t_end=$(($(now_s) + 8))\n"
    "    probe_ok=0\n"
    '    bpid=""\n'
    "    while :; do\n"
    "        sleep 1\n"
    '        [ -z "$bpid" ] && bpid=$(find_new_adbd "$before_pids")\n'
    '        if [ -n "$bpid" ]; then\n'
    '            printf \'%s\\n\' "$bpid" > "$BPIDF"\n'
    "        fi\n"
    '        if [ "$(do_probe 5556)" = "OK" ]; then\n'
    "            probe_ok=1\n"
    "            break\n"
    "        fi\n"
    '        [ "$(now_s)" -ge "$t_end" ] && break\n'
    "    done\n"
    "    setprop service.adb.tcp.port 5555\n"
    "    PORT_CHANGED=0\n"
    '    [ -z "$bpid" ] && bpid=$(find_new_adbd "$before_pids")\n'
    '    if [ -n "$bpid" ]; then\n'
    '        printf \'%s\\n\' "$bpid" > "$BPIDF"\n'
    "    fi\n"
    '    if [ "$probe_ok" -ne 1 ]; then\n'
    "        stop_backup\n"
    '        log_line "up=$(now_s) backup fail reason=probe5556"\n'
    "        return 1\n"
    "    fi\n"
    '    if [ -z "$bpid" ]; then\n'
    "        stop_backup\n"
    '        log_line "up=$(now_s) backup fail reason=no_bpid"\n'
    "        return 1\n"
    "    fi\n"
    "    if ! ipt_add; then\n"
    "        stop_backup\n"
    '        log_line "up=$(now_s) backup fail reason=iptables"\n'
    "        return 1\n"
    "    fi\n"
    "    bc=0\n"
    '    if [ -f "$BCNT" ]; then\n'
    '        bc0=$(cat "$BCNT" 2>/dev/null | tr -dc \'0-9\')\n'
    '        [ -n "$bc0" ] && bc="$bc0"\n'
    "    fi\n"
    "    bc=$((bc + 1))\n"
    '    log_line "up=$(now_s) backup adbd on 5556 pid=$bpid total=$bc"\n'
    '    printf \'%s\\n\' "$bc" > "$BCNT"\n'
    "    return 0\n"
    "}\n"
    "\n"
    "eth0_ip() {\n"
    "    ip -4 addr show eth0 2>/dev/null | tr -d '\\r' | sed -n 's/.*inet \\([0-9][0-9]*\\.[0-9][0-9]*\\.[0-9][0-9]*\\.[0-9][0-9]*\\).*/\\1/p' | head -n 1\n"
    "}\n"
    "\n"
    "do_stop() {\n"
    '    if [ -f "$PIDF" ]; then\n'
    '        p=$(cat "$PIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '        if [ -n "$p" ] && [ "$p" != "$$" ] && is_mine "$p"; then\n'
    '            kill "$p" 2>/dev/null\n'
    "            i=0\n"
    '            while [ "$i" -lt 15 ] && kill -0 "$p" 2>/dev/null; do\n'
    "                sleep 0.2 2>/dev/null || sleep 1\n"
    "                i=$((i + 1))\n"
    "            done\n"
    '            if is_mine "$p"; then\n'
    '                kill -9 "$p" 2>/dev/null\n'
    "            fi\n"
    "        fi\n"
    "    fi\n"
    "    stop_backup\n"
    '    rm -rf "$LOCK" 2>/dev/null\n'
    "}\n"
    "\n"
    "acquire_lock() {\n"
    '    mkdir -p "${ROOT}/dev" 2>/dev/null\n'
    '    if mkdir "$LOCK" 2>/dev/null; then\n'
    '        printf \'%s\\n\' "$$" > "$PIDF"\n'
    "        return 0\n"
    "    fi\n"
    '    [ -f "$PIDF" ] || sleep 1\n'
    '    old=$(cat "$PIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '    if [ -n "$old" ] && [ "$old" != "$$" ] && is_mine "$old"; then\n'
    "        return 1\n"
    "    fi\n"
    '    old_bp=""\n'
    '    [ -f "$BPIDF" ] && old_bp=$(cat "$BPIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '    rm -rf "$LOCK" 2>/dev/null\n'
    '    if mkdir "$LOCK" 2>/dev/null; then\n'
    '        printf \'%s\\n\' "$$" > "$PIDF"\n'
    '        [ -n "$old_bp" ] && printf \'%s\\n\' "$old_bp" > "$BPIDF"\n'
    "        return 0\n"
    "    fi\n"
    "    return 1\n"
    "}\n"
    "\n"
    "cleanup_lock() {\n"
    '    cur=$(cat "$PIDF" 2>/dev/null | tr -dc \'0-9\')\n'
    '    if [ "$cur" = "$$" ]; then\n'
    '        rm -rf "$LOCK" 2>/dev/null\n'
    "    fi\n"
    "}\n"
    "\n"
    "on_exit() {\n"
    "    stop_backup\n"
    "    cleanup_lock\n"
    "}\n"
    "\n"
    "do_run() {\n"
    "    acquire_lock || exit 0\n"
    "    trap 'trap - EXIT; on_exit; exit 0' INT TERM HUP\n"
    "    trap 'on_exit' EXIT\n"
    '    mkdir -p "$D" 2>/dev/null\n'
    "    find_adbd_exe\n"
    "    in_backup=0\n"
    "    b56_fail=0\n"
    "    last_b55=0\n"
    "    last_b56=0\n"
    "    if get_bpid >/dev/null; then\n"
    "        in_backup=1\n"
    "        now_b=$(now_s)\n"
    '        last_b55="$now_b"\n'
    '        last_b56="$now_b"\n'
    "    else\n"
    "        stop_backup\n"
    "    fi\n"
    "\n"
    '    while [ "$(getprop sys.boot_completed 2>/dev/null | tr -d \'\\r\\n\')" != "1" ]; do\n'
    '        sleep "$NAP"\n'
    "    done\n"
    "\n"
    '    last_ip=""\n'
    "    checked=0\n"
    "    last_ok=0\n"
    "    hang=0\n"
    "    last_hang=0\n"
    "    backoff=30\n"
    "    last_rst=0\n"
    "    restarts=0\n"
    '    if [ -f "$CNT" ]; then\n'
    '        c0=$(cat "$CNT" 2>/dev/null | tr -dc \'0-9\')\n'
    '        [ -n "$c0" ] && restarts="$c0"\n'
    "    fi\n"
    "    loops=0\n"
    "\n"
    "    while :; do\n"
    '        [ -n "$ADBD_EXE" ] || find_adbd_exe\n'
    "        cur_ip=$(eth0_ip)\n"
    '        if [ "$in_backup" -eq 1 ]; then\n'
    '            if [ -z "$cur_ip" ]; then\n'
    "                stop_backup\n"
    '                log_line "up=$(now_s) stop backup reason=eth0_lost"\n'
    "                in_backup=0\n"
    "                b56_fail=0\n"
    "                hang=0\n"
    "                last_hang=0\n"
    "                checked=0\n"
    '                last_ip=""\n'
    "            else\n"
    '                last_ip="$cur_ip"\n'
    "                now=$(now_s)\n"
    "                if ! get_bpid >/dev/null; then\n"
    "                    stop_backup\n"
    '                    log_line "up=$now stop backup reason=bpid_dead"\n'
    "                    in_backup=0\n"
    "                    b56_fail=0\n"
    "                else\n"
    '                    if [ $((now - last_b55)) -ge "$BCHK55" ]; then\n'
    '                        last_b55="$now"\n'
    '                        if [ "$(do_probe 5555)" = "OK" ]; then\n'
    "                            stop_backup\n"
    '                            log_line "up=$(now_s) stop backup reason=main_5555_ok"\n'
    "                            in_backup=0\n"
    "                            b56_fail=0\n"
    "                            hang=0\n"
    "                            last_hang=0\n"
    "                            checked=1\n"
    "                            last_ok=$(now_s)\n"
    "                            backoff=30\n"
    "                        fi\n"
    "                    fi\n"
    '                    if [ "$in_backup" -eq 1 ]; then\n'
    "                        now=$(now_s)\n"
    '                        if [ $((now - last_b56)) -ge "$BCHK56" ]; then\n'
    '                            last_b56="$now"\n'
    '                            if [ "$(do_probe 5556)" = "OK" ]; then\n'
    "                                b56_fail=0\n"
    "                            else\n"
    "                                b56_fail=$((b56_fail + 1))\n"
    '                                if [ "$b56_fail" -ge 2 ]; then\n'
    "                                    stop_backup\n"
    '                                    log_line "up=$(now_s) stop backup reason=probe5556_fail2"\n'
    "                                    in_backup=0\n"
    "                                    b56_fail=0\n"
    "                                    now=$(now_s)\n"
    '                                    if [ "$last_rst" -eq 0 ] || [ $((now - last_rst)) -ge "$backoff" ]; then\n'
    "                                        if start_backup; then\n"
    "                                            in_backup=1\n"
    "                                            now_b=$(now_s)\n"
    '                                            last_b55="$now_b"\n'
    '                                            last_b56="$now_b"\n'
    "                                        fi\n"
    '                                        if [ "$last_rst" -ne 0 ]; then\n'
    '                                            case "$backoff" in\n'
    "                                                30) backoff=60 ;;\n"
    "                                                60) backoff=120 ;;\n"
    "                                                120) backoff=300 ;;\n"
    "                                                *) backoff=600 ;;\n"
    "                                            esac\n"
    "                                        fi\n"
    "                                        last_rst=$(now_s)\n"
    "                                    fi\n"
    "                                fi\n"
    "                            fi\n"
    "                        fi\n"
    "                    fi\n"
    "                fi\n"
    "            fi\n"
    '        elif [ -z "$cur_ip" ]; then\n'
    "            hang=0\n"
    "            last_hang=0\n"
    "            checked=0\n"
    '            last_ip=""\n'
    "        else\n"
    "            sp=$(getprop service.adb.tcp.port 2>/dev/null | tr -d '\\r\\n')\n"
    "            pp=$(getprop persist.adb.tcp.port 2>/dev/null | tr -d '\\r\\n')\n"
    "            # init.svc.adbd is masked as stopped on rooted shop phones: trust the live adbd pid too\n"
    "            svc=$(getprop init.svc.adbd 2>/dev/null | tr -d '\\r\\n')\n"
    '            if { [ "$sp" = "5555" ] || [ "$pp" = "5555" ]; } && { [ "$svc" = "running" ] || [ "$svc" = "restarting" ] || [ -n "$(pidof adbd 2>/dev/null)" ]; }; then\n'
    "                need_probe=1\n"
    '                if [ "$cur_ip" != "$last_ip" ]; then\n'
    '                    last_ip="$cur_ip"\n'
    "                    checked=0\n"
    "                    hang=0\n"
    "                    last_hang=0\n"
    "                    sleep 5\n"
    '                elif [ "$checked" -eq 1 ]; then\n'
    "                    now=$(now_s)\n"
    '                    if [ $((now - last_ok)) -lt 60 ]; then\n'
    "                        need_probe=0\n"
    "                    fi\n"
    '                elif [ "$hang" -ge 1 ]; then\n'
    "                    now=$(now_s)\n"
    '                    if [ $((now - last_hang)) -lt 5 ]; then\n'
    "                        need_probe=0\n"
    "                    fi\n"
    "                fi\n"
    "\n"
    '                if [ "$need_probe" -eq 1 ]; then\n'
    "                    res=$(do_probe 5555)\n"
    "                    now=$(now_s)\n"
    '                    case "$res" in\n'
    "                        OK)\n"
    "                            hang=0\n"
    "                            last_hang=0\n"
    "                            checked=1\n"
    '                            last_ok="$now"\n'
    "                            backoff=30\n"
    "                            ;;\n"
    "                        HANG)\n"
    "                            checked=0\n"
    "                            hang=$((hang + 1))\n"
    '                            last_hang="$now"\n'
    '                            if [ "$hang" -ge 2 ]; then\n'
    '                                if [ "$last_rst" -eq 0 ] || [ $((now - last_rst)) -ge "$backoff" ]; then\n'
    "                                    restart_adbd\n"
    "                                    rrc=$?\n"
    "                                    restarts=$((restarts + 1))\n"
    '                                    printf \'%s\\n\' "$restarts" > "$CNT"\n'
    '                                    log_line "up=$now restart adbd reason=hang2 backoff=$backoff total=$restarts"\n'
    '                                    if [ "$rrc" -ne 0 ]; then\n'
    "                                        if start_backup; then\n"
    "                                            in_backup=1\n"
    "                                            b56_fail=0\n"
    "                                            now_b=$(now_s)\n"
    '                                            last_b55="$now_b"\n'
    '                                            last_b56="$now_b"\n'
    "                                        fi\n"
    "                                    fi\n"
    '                                    if [ "$last_rst" -ne 0 ]; then\n'
    '                                        case "$backoff" in\n'
    "                                            30) backoff=60 ;;\n"
    "                                            60) backoff=120 ;;\n"
    "                                            120) backoff=300 ;;\n"
    "                                            *) backoff=600 ;;\n"
    "                                        esac\n"
    "                                    fi\n"
    "                                    last_rst=$(now_s)\n"
    "                                    hang=0\n"
    "                                    last_hang=0\n"
    "                                fi\n"
    "                            fi\n"
    "                            ;;\n"
    "                        *)\n"
    "                            hang=0\n"
    "                            last_hang=0\n"
    "                            ;;\n"
    "                    esac\n"
    "                fi\n"
    "            else\n"
    "                hang=0\n"
    "                last_hang=0\n"
    "            fi\n"
    "        fi\n"
    "\n"
    "        loops=$((loops + 1))\n"
    '        if [ "$MAX_LOOPS" -gt 0 ] 2>/dev/null && [ "$loops" -ge "$MAX_LOOPS" ]; then\n'
    "            break\n"
    "        fi\n"
    '        if [ "$in_backup" -eq 1 ]; then\n'
    '            sleep "$BNAP"\n'
    "        else\n"
    '            sleep "$NAP"\n'
    "        fi\n"
    "    done\n"
    "}\n"
    "\n"
    'case "${1:-}" in\n'
    "    run) do_run ;;\n"
    '    probe) do_probe "${2:-5555}" ;;\n'
    "    stop) do_stop ;;\n"
    '    "")\n'
    "        if command -v setsid >/dev/null 2>&1; then\n"
    '            setsid sh "$0" run </dev/null >/dev/null 2>&1 &\n'
    "        elif command -v nohup >/dev/null 2>&1; then\n"
    '            nohup sh "$0" run </dev/null >/dev/null 2>&1 &\n'
    "        else\n"
    '            sh "$0" run </dev/null >/dev/null 2>&1 &\n'
    "        fi\n"
    "        exit 0\n"
    "        ;;\n"
    "    *) exit 2 ;;\n"
    "esac\n"
)

BOOT_SCRIPT = (
    "#!/system/bin/sh\n"
    f"# cb_adbwd {ADBWD_VER} (CloudBlue) boot\n"
    f"BIN={BIN}\n"
    '[ -x "$BIN" ] || exit 0\n'
    "if command -v setsid >/dev/null 2>&1; then\n"
    f"    setsid sh -c 'sleep 15; exec sh {BIN} run' </dev/null >/dev/null 2>&1 &\n"
    "elif command -v nohup >/dev/null 2>&1; then\n"
    f"    nohup sh -c 'sleep 15; exec sh {BIN} run' </dev/null >/dev/null 2>&1 &\n"
    "else\n"
    '    (sleep 15; exec sh "$BIN" run) </dev/null >/dev/null 2>&1 &\n'
    "fi\n"
    "exit 0\n"
)

BIN_SHA = hashlib.sha256(SCRIPT.encode("utf-8")).hexdigest()
BOOT_SHA = hashlib.sha256(BOOT_SCRIPT.encode("utf-8")).hexdigest()

_ST_CMD = (
    "echo CBA_READ; "
    "su -c 'echo CBA_ROOT; "
    f"echo SHA=$(sha256sum {BIN} 2>/dev/null | cut -c1-64); "
    f"echo BSHA=$(sha256sum {BOOT} 2>/dev/null | cut -c1-64); "
    f"echo VER=$(sed -n \"s/^# cb_adbwd \\([^ ]*\\) .*/\\1/p\" {BIN} 2>/dev/null | head -n 1); "
    "P=$(cat /dev/.cb_adbwd/pid 2>/dev/null | tr -dc 0-9); "
    "RUN=0; "
    "if [ -n \"$P\" ] && kill -0 \"$P\" 2>/dev/null && tr \"\\000\" \" \" < \"/proc/$P/cmdline\" 2>/dev/null | grep -q cb_adbwd; then RUN=$P; fi; "
    "echo RUN=$RUN; "
    "BP=$(cat /dev/.cb_adbwd/bpid 2>/dev/null | tr -dc 0-9); "
    "BK=0; "
    "if [ -n \"$BP\" ] && kill -0 \"$BP\" 2>/dev/null && [ \"$(cat /proc/$BP/comm 2>/dev/null)\" = \"adbd\" ]; then BK=$BP; fi; "
    "echo BK=$BK; "
    f"echo RST=$(cat {DIR}/adbwd.cnt 2>/dev/null | tr -dc 0-9); "
    f"echo BCNT=$(cat {DIR}/adbwd.bcnt 2>/dev/null | tr -dc 0-9); "
    f"echo LOG=$(tail -n 20 {DIR}/adbwd.log 2>/dev/null | tr \"\\n\" \"|\")'"
)


def parse_status(out: str) -> dict:
    """Hàm thuần: tách kết quả `_ST_CMD` → {read, root, files_ok, running, ver, restarts, backup, backups, log}."""
    s = (out or "").replace("\r", "")
    def _g(k):
        m = re.search(rf"^{k}=(.*)$", s, re.M)
        return m.group(1).strip() if m else ""
    read = bool(re.search(r"^CBA_READ$", s, re.M))
    root = bool(re.search(r"^CBA_ROOT$", s, re.M))
    sha = _g("SHA")
    bsha = _g("BSHA")
    ver = _g("VER")
    run_raw = _g("RUN")
    bk_raw = _g("BK")
    rst_raw = _g("RST")
    bcnt_raw = _g("BCNT")
    log_raw = _g("LOG").strip("|").replace("|", "\n").strip()
    files_ok = bool(root and sha == BIN_SHA and bsha == BOOT_SHA)
    running = bool(root and run_raw.isdigit() and int(run_raw) > 0)
    backup = bool(root and bk_raw.isdigit() and int(bk_raw) > 0)
    restarts = int(rst_raw) if rst_raw.isdigit() else 0
    backups = int(bcnt_raw) if bcnt_raw.isdigit() else 0
    return {
        "read": read,
        "root": root,
        "files_ok": files_ok,
        "running": running,
        "ver": ver,
        "restarts": restarts,
        "backup": backup,
        "backups": backups,
        "log": log_raw,
    }


def status(sh) -> dict:
    """Đọc trạng thái cb_adbwd trên bo (chỉ đọc)."""
    try:
        _, out = sh(_ST_CMD, 20)
    except Exception:
        return parse_status("")
    return parse_status(out if isinstance(out, str) else "")


def _is_live(live) -> bool:
    if live is None:
        return True
    return bool(live() if callable(live) else live)


def _put(sh, push, log) -> bool:
    """Đẩy SCRIPT và BOOT_SCRIPT qua /data/local/tmp rồi chuyển đúng chỗ/quyền/chủ và đối chiếu sha256."""
    d = tempfile.mkdtemp(prefix="cbaw_")
    try:
        items = (("cb_adbwd.sh", SCRIPT.encode("utf-8")), ("cb_adbwd_boot.sh", BOOT_SCRIPT.encode("utf-8")))
        for name, data in items:
            p = os.path.join(d, name)
            with open(p, "wb") as f:
                f.write(data)
            c = push(p, f"/data/local/tmp/{name}")
            if (c[0] if isinstance(c, tuple) else c) != 0:
                log(f"[adbwd] không chép được {name}")
                return False
        cmd = (
            f"su -c 'mkdir -p {DIR} /data/adb/service.d "
            f"&& cp /data/local/tmp/cb_adbwd.sh {BIN}.new && chmod 755 {BIN}.new && chown 0:0 {BIN}.new && mv -f {BIN}.new {BIN} "
            f"&& cp /data/local/tmp/cb_adbwd_boot.sh {BOOT}.new && chmod 755 {BOOT}.new && chown 0:0 {BOOT}.new && mv -f {BOOT}.new {BOOT} "
            f"&& [ \"$(sha256sum {BIN} 2>/dev/null | cut -c1-64)\" = \"{BIN_SHA}\" ] "
            f"&& [ \"$(sha256sum {BOOT} 2>/dev/null | cut -c1-64)\" = \"{BOOT_SHA}\" ] "
            "&& sync && echo CBA_PUT; "
            "rm -f /data/local/tmp/cb_adbwd.sh /data/local/tmp/cb_adbwd_boot.sh'"
        )
        _, out = sh(cmd, 30)
        return "CBA_PUT" in (out or "")
    finally:
        for name in os.listdir(d):
            try:
                os.remove(os.path.join(d, name))
            except OSError:
                pass
        try:
            os.rmdir(d)
        except OSError:
            pass


def _probe(sh) -> str:
    """Thử thăm dò adbd 1 lần ngay trên bo → OK / HANG / NA / "" (không đọc được). Chỉ để biết phép thử có dùng được trên bo thật không."""
    try:
        _, out = sh(f"su -c 'sh {BIN} probe'", 25)
    except Exception:
        return ""
    m = re.search(r"^(OK|HANG|NA)$", (out or "").replace("\r", ""), re.M)
    return m.group(1) if m else ""


def ensure(sh, push, live=None, log=None, sleep=time.sleep) -> dict:
    """Đảm bảo cb_adbwd đúng bản và đang chạy. Không ghi nếu đã đúng bản + đang chạy, backup đang bật, hoặc live() == False."""
    log = log or (lambda _m: None)
    st = status(sh)
    if not st["read"]:
        return {"ok": False, "state": "mat_ket_noi", "st": st}
    if not st["root"]:
        return {"ok": False, "state": "chua_root", "st": st}
    if st["files_ok"] and st["ver"] == ADBWD_VER and st["running"]:
        return {"ok": True, "state": "dang_chay", "st": st}
    if st.get("backup"):
        return {"ok": True, "state": "dang_du_phong", "st": st}
    if not _is_live(live):
        return {"ok": False, "state": "co_khach", "st": st}
    if not st["files_ok"] or st["ver"] != ADBWD_VER:
        if st["running"]:
            sh(
                f"su -c 'if [ -x {BIN} ]; then sh {BIN} stop 2>/dev/null; fi; "
                "P=$(cat /dev/.cb_adbwd/pid 2>/dev/null | tr -dc 0-9); "
                "if [ -n \"$P\" ] && kill -0 \"$P\" 2>/dev/null && tr \"\\000\" \" \" < \"/proc/$P/cmdline\" 2>/dev/null | grep -q cb_adbwd; then kill \"$P\" 2>/dev/null; fi; "
                "rm -rf /dev/.cb_adbwd'",
                20,
            )
        if not _put(sh, push, log):
            return {"ok": False, "state": "loi_chep", "st": st}
        log(f"[adbwd] đã cài cb_adbwd {ADBWD_VER}")
    sh(
        "su -c 'if command -v setsid >/dev/null 2>&1; then "
        f"setsid sh {BIN} run </dev/null >/dev/null 2>&1 & "
        "elif command -v nohup >/dev/null 2>&1; then "
        f"nohup sh {BIN} run </dev/null >/dev/null 2>&1 & "
        "else "
        f"sh {BIN} run </dev/null >/dev/null 2>&1 & "
        "fi'",
        20,
    )
    s2 = None
    for _ in range(4):
        sleep(1)
        s = status(sh)
        if s["read"]:
            s2 = s
            if s["root"] and s["files_ok"] and s["ver"] == ADBWD_VER and s["running"]:
                s["probe"] = _probe(sh)
                log(f"[adbwd] ✓ cb_adbwd {ADBWD_VER} đang chạy · thăm dò adbd: {s['probe'] or '?'}")
                return {"ok": True, "state": "da_bat", "st": s}
    if not s2:
        return {"ok": False, "state": "mat_ket_noi", "st": st}
    return {"ok": False, "state": "khong_chay", "st": s2}


def undo(sh) -> bool:
    """Dừng vòng lặp + tiến trình dự phòng + luật iptables + xoá BIN, BOOT, log, bộ đếm, khoá; gọi nhiều lần vẫn an toàn."""
    cmd = (
        f"su -c 'if [ -x {BIN} ]; then sh {BIN} stop 2>/dev/null; fi; "
        "P=$(cat /dev/.cb_adbwd/pid 2>/dev/null | tr -dc 0-9); "
        "if [ -n \"$P\" ] && kill -0 \"$P\" 2>/dev/null && tr \"\\000\" \" \" < \"/proc/$P/cmdline\" 2>/dev/null | grep -q cb_adbwd; then kill \"$P\" 2>/dev/null; fi; "
        "BP=$(cat /dev/.cb_adbwd/bpid 2>/dev/null | tr -dc 0-9); "
        "if [ -n \"$BP\" ] && kill -0 \"$BP\" 2>/dev/null && [ \"$(cat /proc/$BP/comm 2>/dev/null)\" = \"adbd\" ]; then "
        "kill \"$BP\" 2>/dev/null; sleep 1; "
        "if kill -0 \"$BP\" 2>/dev/null && [ \"$(cat /proc/$BP/comm 2>/dev/null)\" = \"adbd\" ]; then kill -9 \"$BP\" 2>/dev/null; fi; fi; "
        "i=0; while [ \"$i\" -lt 5 ]; do "
        "iptables -w -t nat -D PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556 2>/dev/null "
        "|| iptables -t nat -D PREROUTING -i eth0 -p tcp --dport 5555 -j REDIRECT --to-ports 5556 2>/dev/null || break; "
        "i=$((i + 1)); done; "
        "if [ \"$(getprop service.adb.tcp.port 2>/dev/null | tr -dc 0-9)\" = \"5556\" ]; then setprop service.adb.tcp.port 5555; fi; "
        "rm -rf /dev/.cb_adbwd; "
        f"rm -f {BOOT} {BOOT}.new {BIN} {BIN}.new {DIR}/adbwd.log {DIR}/adbwd.log.tmp {DIR}/adbwd.cnt {DIR}/adbwd.bcnt "
        "/data/local/tmp/cb_adbwd.sh /data/local/tmp/cb_adbwd_boot.sh; "
        f"sync; [ -e {BOOT} ] || [ -e {BIN} ] || [ -e /dev/.cb_adbwd ] || echo CBA_GO'"
    )
    try:
        _, out = sh(cmd, 30)
    except Exception:
        return False
    return "CBA_GO" in (out or "")

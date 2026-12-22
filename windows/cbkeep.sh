#!/system/bin/sh
# cbkeep.sh — Canh app/game đang mở trên cloud phone & máy thật (CloudBlue).
# Tự mở lại khi app đang mở bị văng (sập hoặc bị giết ngầm); KHÔNG mở lại khi khách tự đóng.
# Viết thuần POSIX sh (tương thích mksh + toybox Android 9–15 và Git Bash sh khi thử).
# v2 (22/12g): sập lần 2 trong ~1 phút → Android hiện hộp « … đã dừng » và GIỮ tiến trình (không có am_proc_died)
#   → crash_hold: chờ HOLD_S giây, tiến trình sập (đúng PID, đúng gói) còn bị giữ thì dừng gói rồi mở lại.
#   am_crash ghi [PID, user, gói] (log thật MuMu Android 15) — v1 so nhầm PID với user nên cờ « sập lúc đang mở » không bật.
CBKEEP_V=2

D=${CBKEEP_DIR:-/data/local/tmp}
export TMPDIR="$D"
OFFF="$D/.cbkeep_off"
PAUSEF="$D/.cbkeep_pause"
PIDF="$D/.cbkeep.pid"
LOGF="$D/cbkeep.log"
HISTF="$D/.cbk_hist"
FSF="$D/.cbk_fs"
TEST_MODE=${CBKEEP_TEST:-0}
PROCD=${CBKEEP_PROC:-/proc}
HOLD_S=${CBKEEP_HOLD_S:-3}
if [ "$TEST_MODE" = 1 ]; then
  PROCD=${CBKEEP_PROC:-$D/proc}
  HOLD_S=${CBKEEP_HOLD_S:-0}
fi
CR=$(printf '\r')

[ -f "$OFFF" ] && exit 0

if [ "$TEST_MODE" != 1 ]; then
  mkdir -p "$D" 2>/dev/null
  if [ -f "$PIDF" ]; then
    _op=$(cat "$PIDF" 2>/dev/null)
    case "$_op" in
      ''|*[!0-9]*) ;;
      *)
        if [ "$_op" != "$$" ] && kill -0 "$_op" 2>/dev/null; then
          if [ -r "/proc/$_op/cmdline" ] && tr '\0' ' ' < "/proc/$_op/cmdline" 2>/dev/null | grep -q cbkeep; then
            exit 0
          fi
        fi
        ;;
    esac
  fi
  echo "$$" > "$PIDF" 2>/dev/null
fi

HOME_PKG=""
if [ "$TEST_MODE" != 1 ]; then
  _hl=$(cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.HOME 2>/dev/null | tail -n 1)
  _hl=${_hl%$CR}
  case "$_hl" in */*) HOME_PKG=${_hl%%/*} ;; esac
fi

log_ev() {
  printf '%s %s %s %s %s\n' "$1" "$2" "$3" "$4" "$5" >> "$LOGF" 2>/dev/null
  set -- $(wc -l < "$LOGF" 2>/dev/null)
  _lc=$1
  case "$_lc" in
    ''|*[!0-9]*) ;;
    *)
      if [ "$_lc" -gt 400 ]; then
        tail -n 200 "$LOGF" > "$LOGF.tmp" 2>/dev/null && mv -f "$LOGF.tmp" "$LOGF" 2>/dev/null
      fi
      ;;
  esac
}

do_skip() {
  log_ev "$1" "SKIP" "$2" "$3" "$4"
  if [ "$TEST_MODE" = 1 ]; then
    printf 'SKIP %s %s\n' "$2" "$4"
  fi
}

is_ignored() {
  case "$1" in
    ''|android|system|\
    com.android.*|com.google.android.*|\
    com.mumu.*|com.netease.*|app.lawnchair*|\
    com.sec.*|com.samsung.*|vn.cloudblue.*|shop.blueroblox.*|\
    com.topjohnwu.magisk|io.github.huskydg.magisk)
      return 0 ;;
  esac
  [ -n "$HOME_PKG" ] && [ "$1" = "$HOME_PKG" ] && return 0
  return 1
}

split5() {
  _s=$1
  f1=${_s%%,*}
  if [ "$_s" = "$f1" ]; then f2=""; f3=""; f4=""; f5=""; return; fi
  _s=${_s#*,}; f2=${_s%%,*}
  if [ "$_s" = "$f2" ]; then f3=""; f4=""; f5=""; return; fi
  _s=${_s#*,}; f3=${_s%%,*}
  if [ "$_s" = "$f3" ]; then f4=""; f5=""; return; fi
  _s=${_s#*,}; f4=${_s%%,*}
  if [ "$_s" = "$f4" ]; then f5=""; return; fi
  f5=${_s#*,}
}

# Mở gói $1 cho user $2 (màn khởi động của app; không có thì monkey cho user 0)
start_pkg() {
  _sc=$(cmd package resolve-activity --brief --user "$2" -c android.intent.category.LAUNCHER "$1" 2>/dev/null | tail -n 1)
  _sc=${_sc%$CR}
  case "$_sc" in
    */*)
      am start --user "$2" -n "$_sc" -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000 >/dev/null 2>&1
      ;;
    *)
      if [ "$2" = 0 ]; then
        monkey -p "$1" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
      fi
      ;;
  esac
  return 0
}

# Số lần đã mở lại gói $1 trong 600 s tính tới $2 → _hc (chỉ đọc sổ; vòng chính tự dọn sổ)
hold_count() {
  _hc=0
  [ -f "$HISTF" ] || return 0
  while IFS=' ' read -r _ht _hp; do
    case "$_ht" in ''|*[!0-9]*) continue ;; esac
    [ "$_hp" = "$1" ] && [ $(($2 - _ht)) -le 600 ] && _hc=$((_hc + 1))
  done < "$HISTF"
  return 0
}

# Gói $1 đang có tiến trình chạy? (khi thử: dò cmdline trong PROCD giả)
is_running() {
  if [ "$TEST_MODE" = 1 ]; then
    for _ir in "$PROCD"/*/cmdline; do
      [ -f "$_ir" ] || continue
      _irn=$(tr '\0' ' ' < "$_ir" 2>/dev/null)
      _irn=${_irn%% *}
      [ "$_irn" = "$1" ] && return 0
    done
    return 1
  fi
  pidof "$1" >/dev/null 2>&1
}

# am_kill gói $1 lý do $2 lúc $3 là do chính crash_hold dừng gói? (dấu FSF « gói lúc », lý do « stop <gói> … », ≤ 10 s)
own_stop() {
  case "$2" in "stop $1"*) ;; *) return 1 ;; esac
  [ -f "$FSF" ] || return 1
  _osp=""
  _ost=""
  read -r _osp _ost < "$FSF" 2>/dev/null
  [ "$_osp" = "$1" ] || return 1
  case "$_ost" in ''|*[!0-9]*) return 1 ;; esac
  [ $(($3 - _ost)) -ge -2 ] && [ $(($3 - _ost)) -le 10 ]
}

# 22/12g · App đang mở bị SẬP ($1 = PID, $2 = gói, $3 = user, $4 = lúc sập). Sập lần 2 trong ~1 phút Android hiện hộp
#   « … đã dừng / keeps stopping » và GIỮ tiến trình chờ khách bấm → không có am_proc_died → v1 không mở lại.
#   Chờ HOLD_S giây: tiến trình sập (đúng PID, đúng gói) vẫn còn → dừng gói (đóng luôn hộp lỗi) rồi mở lại.
#   Đã chết như thường (sập lần đầu) → nhánh am_proc_died lo. Vẫn theo tạm dừng / tắt / tối đa 3 lần mỗi 600 s.
#   KHÔNG đụng hộp « không phản hồi » (ANR): game nặng hay đứng vài giây rồi chạy tiếp.
crash_hold() {
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  [ "$HOLD_S" -gt 0 ] 2>/dev/null && sleep "$HOLD_S"
  [ -f "$OFFF" ] && return 0
  [ -d "$PROCD/$1" ] || return 0
  _hn=$(tr '\0' ' ' < "$PROCD/$1/cmdline" 2>/dev/null)
  _hn=${_hn%% *}
  [ "$_hn" = "$2" ] || return 0
  _hnow=$4
  if [ "$TEST_MODE" != 1 ]; then
    _hnow=$(date +%s 2>/dev/null)
    case "$_hnow" in ''|*[!0-9]*) _hnow=$4 ;; esac
  fi
  if [ -f "$PAUSEF" ]; then
    _hpt=$(cat "$PAUSEF" 2>/dev/null)
    _hpt=${_hpt%%.*}
    case "$_hpt" in
      ''|*[!0-9]*) ;;
      *)
        if [ $((_hnow - _hpt)) -lt 120 ]; then
          do_skip "$_hnow" "$2" "$3" "pause"
          return 0
        fi
        ;;
    esac
  fi
  hold_count "$2" "$_hnow"
  if [ "$_hc" -ge 3 ]; then
    do_skip "$_hnow" "$2" "$3" "lap"
    return 0
  fi
  printf '%s %s\n' "$_hnow" "$2" >> "$HISTF" 2>/dev/null
  printf '%s %s\n' "$2" "$_hnow" > "$FSF" 2>/dev/null      # am_kill « stop <gói> » ngay sau đây là của cbkeep, không phải khách đóng
  if [ "$TEST_MODE" = 1 ]; then
    rm -rf "$PROCD/$1" 2>/dev/null                    # thử: dừng gói = tiến trình cũ mất · mở lại = tiến trình mới (PID + 1)
    mkdir -p "$PROCD/$(($1 + 1))" 2>/dev/null && printf '%s\0' "$2" > "$PROCD/$(($1 + 1))/cmdline"
    printf 'HOLD %s %s\n' "$2" "$3"
    log_ev "$_hnow" "RELAUNCH" "$2" "$3" "sap-hop"
    printf 'RELAUNCH %s %s\n' "$2" "$3"
    return 0
  fi
  am force-stop --user "$3" "$2" >/dev/null 2>&1
  sleep 1
  start_pkg "$2" "$3"
  log_ev "$_hnow" "RELAUNCH" "$2" "$3" "sap-hop"
  return 0
}

run_loop() {
  RES_PKG=""
  RES_USER=""
  KILL_PKG=""
  KILL_T=""
  KILL_WHY=""
  FIN_PKG=""
  FIN_T=""
  CRASH_PKG=""
  CRASH_T=""
  CRASH_FG=0

  while IFS= read -r line; do
    line=${line%$CR}
    case "$line" in *:*\[*\]) ;; *) continue ;; esac
    _head=${line%%:*}
    _tail=${line#*:}

    _oifs=$IFS
    set -f
    IFS=' 	'
    # shellcheck disable=SC2086
    set -- $_head
    set +f
    IFS=$_oifs
    _ts=$1
    _tag=$5
    now=${_ts%%.*}
    case "$now" in ''|*[!0-9]*) continue ;; esac

    _body=${_tail#*\[}
    _body=${_body%\]*}
    split5 "$_body"

    case "$_tag" in
      wm_set_resumed_activity|am_set_resumed_activity)
        case "$f2" in
          */*)
            RES_PKG=${f2%%/*}
            RES_USER=$f1
            ;;
        esac
        ;;

      am_kill)
        # 22/12g: am_kill do CHÍNH crash_hold dừng gói (dấu .cbk_fs cùng gói, ≤ 10 s) → không coi là khách đóng
        if ! own_stop "$f3" "$f5" "$now"; then
          KILL_PKG=$f3
          KILL_T=$now
          KILL_WHY=$f5
        fi
        ;;

      wm_finish_activity|am_finish_activity)
        case "$f5" in
          app-request*)
            case "$f4" in
              */*)
                FIN_PKG=${f4%%/*}
                FIN_T=$now
                ;;
            esac
            ;;
        esac
        ;;

      am_crash)
        for _c in "$f1" "$f2" "$f3"; do
          case "$_c" in
            *.*)
              case "$_c" in
                *[!0-9.]*)
                  CRASH_PKG=$_c
                  CRASH_T=$now
                  # app đang ở màn trên cùng lúc sập? (Android có thể đẩy oomAdj lên trước khi tiến trình chết hẳn)
                  # 22/12g: Android ghi [PID, user, gói] (log thật) — vẫn nhận dạng cũ [user, PID, gói]
                  CRASH_FG=0
                  _cpid=""
                  if [ "$_c" = "$RES_PKG" ]; then
                    if [ "$f2" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f1
                    elif [ "$f1" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f2
                    fi
                  fi
                  if [ "$CRASH_FG" = 1 ]; then
                    if [ "$TEST_MODE" = 1 ]; then
                      crash_hold "$_cpid" "$_c" "$RES_USER" "$now"
                    else
                      crash_hold "$_cpid" "$_c" "$RES_USER" "$now" </dev/null >/dev/null 2>&1 &
                    fi
                  fi
                  break
                  ;;
              esac
              ;;
          esac
        done
        ;;

      am_proc_died)
        _usr=$f1
        _proc=$f3
        _adj=$f4

        # 1. Bỏ qua tiến trình phụ (tên có ':')
        case "$_proc" in *:*) continue ;; esac
        # 2. Bỏ qua gói hệ thống / của shop / HOME mặc định
        is_ignored "$_proc" && continue

        # Bỏ sự kiện cũ phát lại từ logcat -T 1 khi mới khởi động
        if [ "$TEST_MODE" != 1 ]; then
          _rnow=$(date +%s 2>/dev/null)
          case "$_rnow" in
            ''|*[!0-9]*) ;;
            *) [ $((_rnow - now)) -gt 60 ] && continue ;;
          esac
        fi

        # 3. Đang mở = oomAdj 0..100 (màn trên cùng / đang hiện; âm = tiến trình hệ thống, Android tự bật lại)
        #    Android cũ không ghi oomAdj → gói == RES_PKG và user == RES_USER
        #    Sập (am_crash) lúc đang ở màn trên cùng ≤ 10 s trước → vẫn là đang mở
        _fg=0
        _adja=${_adj#-}
        case "$_adja" in
          ''|*[!0-9]*)
            [ "$_proc" = "$RES_PKG" ] && [ "$_usr" = "$RES_USER" ] && _fg=1
            ;;
          *)
            [ "$_adj" -ge 0 ] && [ "$_adj" -le 100 ] && _fg=1
            ;;
        esac
        if [ "$_fg" = 0 ] && [ "$CRASH_FG" = 1 ] && [ "$_proc" = "$CRASH_PKG" ] && [ -n "$CRASH_T" ]; then
          _dt=$((now - CRASH_T))
          [ "$_dt" -ge -1 ] && [ "$_dt" -le 10 ] && _fg=1
        fi
        if [ "$_fg" = 0 ]; then
          do_skip "$now" "$_proc" "$_usr" "nen"
          continue
        fi

        # 4. am_kill cùng gói trong <= 5 s -> khách / hệ thống chủ động đóng
        if [ "$_proc" = "$KILL_PKG" ] && [ -n "$KILL_T" ]; then
          _dt=$((now - KILL_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 5 ]; then
            do_skip "$now" "$_proc" "$_usr" "kill:$KILL_WHY"
            continue
          fi
        fi

        # 5. finish app-request cùng gói trong <= 5 s -> app tự thoát
        if [ "$_proc" = "$FIN_PKG" ] && [ -n "$FIN_T" ]; then
          _dt=$((now - FIN_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 5 ]; then
            do_skip "$now" "$_proc" "$_usr" "tu-thoat"
            continue
          fi
        fi

        # 6. Đang tạm dừng hoặc đã tắt
        if [ -f "$PAUSEF" ]; then
          _pt=$(cat "$PAUSEF" 2>/dev/null)
          _pt=${_pt%%.*}
          case "$_pt" in
            ''|*[!0-9]*) ;;
            *)
              if [ $((now - _pt)) -lt 120 ]; then
                do_skip "$now" "$_proc" "$_usr" "pause"
                continue
              fi
              ;;
          esac
        fi
        if [ -f "$OFFF" ]; then
          do_skip "$now" "$_proc" "$_usr" "off"
          if [ "$TEST_MODE" = 1 ]; then continue; else exit 0; fi
        fi

        # 7. Chặn vòng lặp: tối đa 3 lần mở lại / 600 s cho mỗi gói
        _cnt=0
        _last_r=0
        : > "$HISTF.tmp" 2>/dev/null
        if [ -f "$HISTF" ]; then
          while IFS=' ' read -r _ht _hp; do
            case "$_ht" in ''|*[!0-9]*) continue ;; esac
            if [ $((now - _ht)) -le 600 ]; then
              printf '%s %s\n' "$_ht" "$_hp" >> "$HISTF.tmp"
              if [ "$_hp" = "$_proc" ]; then
                _cnt=$((_cnt + 1))
                [ "$_ht" -gt "$_last_r" ] && _last_r=$_ht
              fi
            fi
          done < "$HISTF"
          mv -f "$HISTF.tmp" "$HISTF" 2>/dev/null
        else
          rm -f "$HISTF.tmp" 2>/dev/null
        fi
        if [ "$_cnt" -ge 3 ]; then
          do_skip "$now" "$_proc" "$_usr" "lap"
          continue
        fi

        # 8. Lý do mở lại
        _why="chet-ngam"
        if [ "$_proc" = "$CRASH_PKG" ] && [ -n "$CRASH_T" ]; then
          _dt=$((now - CRASH_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 10 ]; then
            _why="sap"
          fi
        fi

        if [ "$TEST_MODE" = 1 ]; then
          if is_running "$_proc"; then
            do_skip "$now" "$_proc" "$_usr" "da-chay"
            continue
          fi
          printf '%s %s\n' "$now" "$_proc" >> "$HISTF" 2>/dev/null
          log_ev "$now" "RELAUNCH" "$_proc" "$_usr" "$_why"
          printf 'RELAUNCH %s %s\n' "$_proc" "$_usr"
          continue
        fi

        # Chờ trước khi mở lại (10 s nếu vừa mở lại trong 60 s, ngược lại 2 s)
        if [ "$_last_r" -gt 0 ] && [ $((now - _last_r)) -le 60 ]; then
          sleep 10
        else
          sleep 2
        fi
        [ -f "$OFFF" ] && exit 0

        if is_running "$_proc"; then
          do_skip "$now" "$_proc" "$_usr" "da-chay"
          continue
        fi

        printf '%s %s\n' "$now" "$_proc" >> "$HISTF" 2>/dev/null
        start_pkg "$_proc" "$_usr"
        log_ev "$now" "RELAUNCH" "$_proc" "$_usr" "$_why"
        ;;
    esac
  done
}

if [ "$TEST_MODE" = 1 ]; then
  run_loop
  exit 0
fi

while [ ! -f "$OFFF" ]; do
  logcat -b events -v epoch -T 1 -s \
    am_proc_died am_crash am_kill \
    wm_finish_activity am_finish_activity \
    wm_set_resumed_activity am_set_resumed_activity 2>/dev/null | run_loop
  [ -f "$OFFF" ] && exit 0
  sleep 5
done

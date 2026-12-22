#!/system/bin/sh
# cbkeep.sh — Canh app/game đang mở trên cloud phone & máy thật (CloudBlue).
# Tự mở lại khi app đang mở bị văng (sập hoặc bị giết ngầm); KHÔNG mở lại khi khách tự đóng.
# Viết thuần POSIX sh (tương thích mksh + toybox Android 9–15 và Git Bash sh khi thử).
CBKEEP_V=1

D=${CBKEEP_DIR:-/data/local/tmp}
export TMPDIR="$D"
OFFF="$D/.cbkeep_off"
PAUSEF="$D/.cbkeep_pause"
PIDF="$D/.cbkeep.pid"
LOGF="$D/cbkeep.log"
HISTF="$D/.cbk_hist"
TEST_MODE=${CBKEEP_TEST:-0}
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
        KILL_PKG=$f3
        KILL_T=$now
        KILL_WHY=$f5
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
                  CRASH_FG=0
                  [ "$_c" = "$RES_PKG" ] && [ "$f1" = "$RES_USER" ] && CRASH_FG=1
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

        if pidof "$_proc" >/dev/null 2>&1; then
          do_skip "$now" "$_proc" "$_usr" "da-chay"
          continue
        fi

        printf '%s %s\n' "$now" "$_proc" >> "$HISTF" 2>/dev/null
        _comp=$(cmd package resolve-activity --brief --user "$_usr" -c android.intent.category.LAUNCHER "$_proc" 2>/dev/null | tail -n 1)
        _comp=${_comp%$CR}
        case "$_comp" in
          */*)
            am start --user "$_usr" -n "$_comp" -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -f 0x10200000 >/dev/null 2>&1
            ;;
          *)
            if [ "$_usr" = 0 ]; then
              monkey -p "$_proc" -c android.intent.category.LAUNCHER 1 >/dev/null 2>&1
            fi
            ;;
        esac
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

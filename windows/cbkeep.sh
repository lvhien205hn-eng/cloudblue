#!/system/bin/sh
# cbkeep.sh — Canh app/game đang mở trên cloud phone & máy thật (CloudBlue).
# Tự mở lại khi app đang mở bị văng (sập hoặc bị giết ngầm); KHÔNG mở lại khi khách tự đóng.
# Viết thuần POSIX sh (tương thích mksh + toybox Android 9–15 và Git Bash sh khi thử).
# v2 (22/12g): sập lần 2 trong ~1 phút → Android hiện hộp « … đã dừng » và GIỮ tiến trình (không có am_proc_died)
#   → crash_hold: chờ HOLD_S giây, tiến trình sập (đúng PID, đúng gói) còn bị giữ thì dừng gói rồi mở lại.
#   am_crash ghi [PID, user, gói] (log thật MuMu Android 15) — v1 so nhầm PID với user nên cờ « sập lúc đang mở » không bật.
# v3 (28/12 · #99/#100 Roblox nhiều tab cửa sổ nhỏ « mở tab 1 đóng tab 2 tab 3 », « qua đêm văng hết tab »):
#   - tab cửa sổ nhỏ đang HIỆN chết ở oomAdj 101..199 (vis+1..+99) — v2 coi là chạy nền (SKIP nen). Nay: gói + user đã từng lên màn
#     (wm_set_resumed_activity, hoặc đang có cửa sổ lúc cbkeep khởi động) mà chết ở 101..199 = tab đang mở → mở lại.
#   - « da-chay »: app nhân bản (App Cloner) tự dựng lại tiến trình bằng dịch vụ nền → pidof thấy còn dù cửa sổ đã mất. Tab đang mở
#     chỉ coi là còn chạy khi CÒN CỬA SỔ của đúng gói + đúng user (dumpsys window windows).
#   - sổ mở lại tính theo gói + user (bản clone u10 / u11 không ăn chung 3 lần / 600 s với bản chính); đọc được sổ cũ « lúc gói ».
#   - sập lần 2 (hộp « đã dừng ») của tab đang hiện mà không phải app được chọn cũng được crash_hold lo (oomAdj lúc sập ≤ 199).
# v4 (29/12 · #131/#132 — app tự bật lên sau « Đóng tất cả », hộp « Tải ứng dụng này xuống từ Play » cứ hiện lại):
#   - Samsung Android 10 (S9 / S9+) ghi am_proc_died 8 ô [user, PID, gói, ?, oomAdj, …]: v1–v3 đọc ô 4 (luôn 3..7) làm oomAdj → app nào
#     chết ngầm cũng bị coi là đang mở rồi bật lên đè màn khách. Nay 8 ô → oomAdj là ô 5; 5 ô (Android gốc) và 7 ô (Samsung 12) vẫn ô 4.
#   - nhớ MỌI lần đóng gần đây (v3 chỉ nhớ lần cuối): « Đóng tất cả » nhiều app cùng lúc → app nào cũng được coi là khách đóng.
#   - app tự đóng cả tab (finish-and-remove-task) = tự thoát như app-request.
#   - game có khoá của Google Play (màn com.pairip.licensecheck.*) mà bản cài không tải từ Play: Play hiện hộp báo rồi game tự thoát
#     → không mở lại (mở lại chỉ làm hộp báo hiện thêm lần nữa).
# v5 (30/12 · #132 — hộp « Tải ứng dụng này xuống từ Play » tự hiện dù khách không mở game):
#   - Android bật ngầm tiến trình của app để chạy việc nền (JobScheduler) / nhận tin (broadcast): lúc đó oomAdj = 0 y như app đang mở,
#     app tự tắt → v1–v4 tưởng khách đang chơi bị văng rồi mở lên đè màn. Nay xem thêm procState (ô ngay sau oomAdj): 2 = màn khách đang
#     thấy, TOP_SLEEPING = màn đang tắt; số khác = chạy ngầm → kệ.
CBKEEP_V=5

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
# v5 · procState của app trên cùng lúc màn tắt (TOP_SLEEPING): Android 9 = 11 · 10 = 13 · 11 trở lên = 12
SDK=${CBKEEP_SDK:-}
[ -z "$SDK" ] && [ "$TEST_MODE" != 1 ] && SDK=$(getprop ro.build.version.sdk 2>/dev/null)
SDK=${SDK%$CR}
case "$SDK" in 28) TOP_SLEEP=11 ;; 29) TOP_SLEEP=13 ;; *) TOP_SLEEP=12 ;; esac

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

# v3 · Gói + user ĐÃ LÊN MÀN (tab khách đã mở): « gói@user » trong SEEN. Thêm khi app lên màn, bỏ khi app bị đóng / chết lúc chạy nền.
SEEN=" "
seen_has() {
  case "$SEEN" in *" $1@$2 "*) return 0 ;; esac
  return 1
}
seen_add() {
  seen_has "$1" "$2" && return 0
  [ ${#SEEN} -gt 4000 ] && SEEN=" "
  SEEN="$SEEN$1@$2 "
}
seen_del() {
  seen_has "$1" "$2" || return 0
  SEEN="${SEEN%%" $1@$2 "*} ${SEEN#*" $1@$2 "}"
}

# v4 · Các lần gói bị đóng chủ động (am_kill) gần đây, mỗi dòng « gói|user|PID|lúc|lý do » (mới nhất ở cuối)
NL='
'
KILLS="$NL"
kill_add() {
  [ ${#KILLS} -gt 3000 ] && KILLS="$NL"
  KILLS="$KILLS$1|$2|$3|$4|$5$NL"
}
# Gói $1 của user $2 (PID $3) chết lúc $4 là do vừa bị đóng? → _kw = lý do. Đúng PID: ≤ 30 s (game nặng nhả bộ nhớ lâu); khác PID: ≤ 5 s
kill_recent() {
  _kw=""
  case "$KILLS" in *"$NL$1|$2|"*) ;; *) return 1 ;; esac
  _kr=${KILLS##*"$NL$1|$2|"}
  _kr=${_kr%%"$NL"*}
  _kpid=${_kr%%|*}
  _kr=${_kr#*|}
  _kt=${_kr%%|*}
  case "$_kt" in ''|*[!0-9]*) return 1 ;; esac
  _kd=$(($4 - _kt))
  [ "$_kd" -ge -1 ] || return 1
  if [ "$_kpid" = "$3" ]; then
    [ "$_kd" -le 30 ] || return 1
  else
    [ "$_kd" -le 5 ] || return 1
  fi
  _kw=${_kr#*|}
  return 0
}

# Danh sách cửa sổ (khi thử: file $D/wins giả; không có file = không đọc được)
wins_dump() {
  if [ "$TEST_MODE" = 1 ]; then
    [ -f "$D/wins" ] && cat "$D/wins" 2>/dev/null
    return 0
  fi
  dumpsys window windows 2>/dev/null
}

# Gói $1 của user $2 còn CỬA SỔ? (dòng « Window{… u<user> <gói>/… ») — không đọc được danh sách → coi như còn (giữ cách v2)
has_win() {
  _hw=$(wins_dump | grep -F 'Window{')
  [ -z "$_hw" ] && return 0
  printf '%s\n' "$_hw" | grep -qF " u$2 $1/"
}

# Lúc cbkeep khởi động: tab đang có cửa sổ = đã lên màn (khách mở từ trước khi cbkeep chạy / cập nhật)
seen_seed() {
  _sl=$(wins_dump | sed -n 's/.*Window{[0-9a-f]* u\([0-9][0-9]*\) \([A-Za-z0-9_.]*\)\/.*/\2@\1/p')
  for _se in $_sl; do
    _sp=${_se%@*}
    _su=${_se##*@}
    is_ignored "$_sp" || seen_add "$_sp" "$_su"
  done
  return 0
}

# oomAdj hiện tại của PID $1 → _oa (không đọc được → rỗng)
adj_of() {
  _oa=""
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  _oa=$(cat "$PROCD/$1/oom_score_adj" 2>/dev/null)
  _oa=${_oa%$CR}
  case "$_oa" in ''|-|*[!0-9-]*) _oa="" ;; esac
  return 0
}

# v5 · procState đang áp dụng của PID $1 gói $2 → _ps (không đọc được → rỗng; khi thử: file cb_pst giả)
pst_of() {
  _ps=""
  case "$1" in ''|*[!0-9]*) return 0 ;; esac
  if [ "$TEST_MODE" = 1 ]; then
    _ps=$(cat "$PROCD/$1/cb_pst" 2>/dev/null)
  else
    _ps=$(dumpsys activity processes "$2" 2>/dev/null | sed -n "/ProcessRecord{[^ ]* $1:/,/setProcState=/p" | sed -n 's/.*setProcState=\([0-9]*\).*/\1/p' | head -n 1)
  fi
  _ps=${_ps%$CR}
  return 0
}

# v5 · procState $1 = màn khách đang thấy (2 = TOP, hoặc TOP_SLEEPING lúc tắt màn)? Không ghi / không đọc được → coi như phải (giữ cách v4)
on_screen() {
  case "$1" in ''|*[!0-9]*|2|"$TOP_SLEEP") return 0 ;; esac
  return 1
}

# Số lần đã mở lại gói $1 của user $3 trong 600 s tính tới $2 → _hc (chỉ đọc sổ; vòng chính tự dọn sổ). Dòng sổ cũ « lúc gói » = user 0
hold_count() {
  _hc=0
  [ -f "$HISTF" ] || return 0
  while IFS=' ' read -r _ht _hp _hu; do
    case "$_ht" in ''|*[!0-9]*) continue ;; esac
    [ -z "$_hu" ] && _hu=0
    [ "$_hp" = "$1" ] && [ "$_hu" = "$3" ] && [ $(($2 - _ht)) -le 600 ] && _hc=$((_hc + 1))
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
  hold_count "$2" "$_hnow" "$3"
  if [ "$_hc" -ge 3 ]; then
    do_skip "$_hnow" "$2" "$3" "lap"
    return 0
  fi
  printf '%s %s %s\n' "$_hnow" "$2" "$3" >> "$HISTF" 2>/dev/null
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
  KILLS="$NL"
  FIN_PKG=""
  FIN_T=""
  CRASH_PKG=""
  CRASH_T=""
  CRASH_FG=0
  CRASH_TOP=0
  CRASH_USR=""
  LIC_PKG=""
  LIC_USER=""
  LIC_T=""
  seen_seed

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
            is_ignored "$RES_PKG" || seen_add "$RES_PKG" "$RES_USER"
            # v4: màn kiểm quyền Google Play vừa lên → nhớ gói; game vào được màn chính của nó (được cấp quyền) → bỏ nhớ
            case "$f2" in
              */com.pairip.*)
                LIC_PKG=$RES_PKG
                LIC_USER=$RES_USER
                LIC_T=$now
                ;;
              *)
                [ "$RES_PKG" = "$LIC_PKG" ] && [ "$RES_USER" = "$LIC_USER" ] && LIC_PKG=""
                ;;
            esac
            ;;
        esac
        ;;

      am_kill)
        # 22/12g: am_kill do CHÍNH crash_hold dừng gói (dấu .cbk_fs cùng gói, ≤ 10 s) → không coi là khách đóng
        if ! own_stop "$f3" "$f5" "$now"; then
          kill_add "$f3" "$f1" "$f2" "$now" "$f5"
          seen_del "$f3" "$f1"
        fi
        ;;

      wm_finish_activity|am_finish_activity)
        case "$f5" in
          app-request*|finish-and-remove-task*)
            case "$f4" in
              */*)
                FIN_PKG=${f4%%/*}
                FIN_T=$now
                seen_del "$FIN_PKG" "$f1"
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
                  CRASH_TOP=0
                  _cpid=""
                  CRASH_USR=""
                  if [ "$_c" = "$RES_PKG" ]; then
                    if [ "$f2" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f1
                    elif [ "$f1" = "$RES_USER" ]; then
                      CRASH_FG=1
                      _cpid=$f2
                    fi
                    [ "$CRASH_FG" = 1 ] && CRASH_USR=$RES_USER && CRASH_TOP=1
                  fi
                  # v3: tab cửa sổ nhỏ đang HIỆN (đã lên màn, oomAdj lúc sập 0..199) dù không phải app được chọn
                  if [ "$CRASH_FG" = 0 ]; then
                    for _cu in "$f2" "$f1"; do
                      if [ "$_cu" = "$f2" ]; then _cp=$f1; else _cp=$f2; fi
                      seen_has "$_c" "$_cu" || continue
                      adj_of "$_cp"
                      case "$_oa" in ''|-*) continue ;; esac
                      if [ "$_oa" -le 199 ]; then
                        # v5: oomAdj thấp vì đang chạy việc nền / nhận tin chứ không phải tab đang hiện → không mở lên đè màn khách
                        pst_of "$_cp" "$_c"
                        on_screen "$_ps" || continue
                        CRASH_FG=1
                        _cpid=$_cp
                        CRASH_USR=$_cu
                        break
                      fi
                    done
                  fi
                  if [ "$CRASH_FG" = 1 ]; then
                    if [ "$TEST_MODE" = 1 ]; then
                      crash_hold "$_cpid" "$_c" "$CRASH_USR" "$now"
                    else
                      crash_hold "$_cpid" "$_c" "$CRASH_USR" "$now" </dev/null >/dev/null 2>&1 &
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
        _dpid=$f2
        _proc=$f3
        _adj=$f4
        _pst=${f5%%,*}
        # v4: Samsung Android 10 ghi 8 ô, thêm 1 ô trước oomAdj → f5 = « oomAdj,procState,free,cached »
        case "$f5" in *,*,*,*) _adj=${f5%%,*}; _pst=${f5#*,}; _pst=${_pst%%,*} ;; esac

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
        #    v3: oomAdj 101..199 (tab cửa sổ nhỏ đang hiện, vis+1..+99) mà gói + user đã lên màn (SEEN) → cũng là đang mở
        #    Android cũ không ghi oomAdj → gói == RES_PKG và user == RES_USER
        #    Sập (am_crash) lúc đang mở ≤ 10 s trước → vẫn là đang mở
        #    v5: procState có ghi mà không phải 2 (TOP) / TOP_SLEEPING → tiến trình chạy ngầm (việc nền, nhận tin, app khác gọi) → không phải đang mở
        _fg=0
        _tab=0
        _on=1
        _job=0
        on_screen "$_pst" || _on=0
        seen_has "$_proc" "$_usr" && _tab=1
        _adja=${_adj#-}
        case "$_adja" in
          ''|*[!0-9]*)
            [ "$_proc" = "$RES_PKG" ] && [ "$_usr" = "$RES_USER" ] && _fg=1
            ;;
          *)
            if [ "$_on" = 0 ]; then
              [ "$_adj" -ge 0 ] && [ "$_adj" -le 199 ] && _job=1
            elif [ "$_adj" -ge 0 ] && [ "$_adj" -le 100 ]; then
              _fg=1
            elif [ "$_adj" -gt 100 ] && [ "$_adj" -le 199 ] && [ "$_tab" = 1 ]; then
              _fg=1
            fi
            ;;
        esac
        # v5: sập trong lúc chạy ngầm (_job) của app không phải app khách đang chọn → vẫn là chạy ngầm
        if [ "$_fg" = 0 ] && [ "$CRASH_FG" = 1 ] && [ "$_proc" = "$CRASH_PKG" ] && [ -n "$CRASH_T" ] &&
           { [ "$_job" = 0 ] || [ "$CRASH_TOP" = 1 ]; }; then
          if [ -z "$CRASH_USR" ] || [ "$CRASH_USR" = "$_usr" ]; then
            _dt=$((now - CRASH_T))
            [ "$_dt" -ge -1 ] && [ "$_dt" -le 10 ] && _fg=1
          fi
        fi
        if [ "$_fg" = 0 ]; then
          seen_del "$_proc" "$_usr"
          _nw="nen"
          kill_recent "$_proc" "$_usr" "$_dpid" "$now" && _nw="kill:$_kw"
          do_skip "$now" "$_proc" "$_usr" "$_nw"
          continue
        fi
        [ "$_proc" = "$RES_PKG" ] && [ "$_usr" = "$RES_USER" ] && _tab=1

        # 4. am_kill cùng gói + user vừa rồi -> khách / hệ thống chủ động đóng (v4: nhớ mọi app khi « Đóng tất cả »)
        if kill_recent "$_proc" "$_usr" "$_dpid" "$now"; then
          do_skip "$now" "$_proc" "$_usr" "kill:$_kw"
          continue
        fi

        # 5. finish app-request / finish-and-remove-task cùng gói trong <= 5 s -> app tự thoát
        if [ "$_proc" = "$FIN_PKG" ] && [ -n "$FIN_T" ]; then
          _dt=$((now - FIN_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 5 ]; then
            do_skip "$now" "$_proc" "$_usr" "tu-thoat"
            continue
          fi
        fi

        # 5b. v4: game tự thoát ngay sau màn kiểm quyền của Google Play (bản không tải từ Play) → mở lại chỉ làm hộp báo hiện lại
        if [ -n "$LIC_PKG" ] && [ "$_proc" = "$LIC_PKG" ] && [ "$_usr" = "$LIC_USER" ]; then
          _dt=$((now - LIC_T))
          if [ "$_dt" -ge -1 ] && [ "$_dt" -le 600 ]; then
            seen_del "$_proc" "$_usr"
            do_skip "$now" "$_proc" "$_usr" "play"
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

        # 7. Chặn vòng lặp: tối đa 3 lần mở lại / 600 s cho mỗi gói + user (v3; dòng sổ cũ « lúc gói » = user 0)
        _cnt=0
        _last_r=0
        : > "$HISTF.tmp" 2>/dev/null
        if [ -f "$HISTF" ]; then
          while IFS=' ' read -r _ht _hp _hu; do
            case "$_ht" in ''|*[!0-9]*) continue ;; esac
            [ -z "$_hu" ] && _hu=0
            if [ $((now - _ht)) -le 600 ]; then
              printf '%s %s %s\n' "$_ht" "$_hp" "$_hu" >> "$HISTF.tmp"
              if [ "$_hp" = "$_proc" ] && [ "$_hu" = "$_usr" ]; then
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
          if is_running "$_proc" && { [ "$_tab" = 0 ] || has_win "$_proc" "$_usr"; }; then
            do_skip "$now" "$_proc" "$_usr" "da-chay"
            continue
          fi
          printf '%s %s %s\n' "$now" "$_proc" "$_usr" >> "$HISTF" 2>/dev/null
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

        # v3: tab đang mở chỉ « đã chạy » khi CÒN CỬA SỔ của đúng gói + user (app nhân bản tự dựng lại tiến trình bằng dịch vụ nền)
        if is_running "$_proc" && { [ "$_tab" = 0 ] || has_win "$_proc" "$_usr"; }; then
          do_skip "$now" "$_proc" "$_usr" "da-chay"
          continue
        fi

        printf '%s %s %s\n' "$now" "$_proc" "$_usr" >> "$HISTF" 2>/dev/null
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

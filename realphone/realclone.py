# -*- coding: utf-8 -*-
# cb-gen: 2027010202
"""realclone.py — 🧬 Clone tab cho máy thật Samsung đã root (Android 9 / 10). #129 · 29/12/2026 · #167 · 02/01/2027.

Vì sao trước đây bấm bản clone chỉ hiện « Bản clone đang khởi động » mãi:
  `pm create-user --managed` tạo « hồ sơ Công việc ». Trên bo đã mở khoá, Samsung (Knox) chặn KHỞI ĐỘNG mọi hồ sơ Công việc
  (nhật ký: « shouldBlockUserStart … Device tampered … blocking when device compromised ») → hồ sơ tạo được nhưng không bao giờ chạy.
Cách làm ở đây:
  · hồ sơ mới mang thêm dấu 0x20000000 (loại « Dual App » của chính Samsung) → không nằm trong danh sách Knox canh → chạy được,
    tự chạy lại sau khi máy khởi động, tạo được nhiều hồ sơ;
  · hồ sơ kiểu cũ CHƯA từng chạy (không có dữ liệu) → làm lại kiểu mới, giữ đủ app; hồ sơ cũ ĐÃ từng chạy → giữ nguyên dữ liệu,
    gỡ nó khỏi danh sách canh rồi khởi động;
  · hồ sơ mới không kéo theo các app shop đã tắt ở máy chính (Facebook, OneDrive, Maps…) → nhẹ máy, không nhảy màn chào;
  · #167 (02/01/2027): khách gỡ hết app trong bản clone mà hồ sơ vẫn nằm lại rỗng (màn chính bày Chrome / CH Play mang số clone, tốn RAM)
    → `clean` tự bỏ hồ sơ rỗng chắc chắn (2 lần đọc không còn app khách, không còn tệp dữ liệu, không có tài khoản — đọc ở `dumpsys content` vì Samsung giấu ở `dumpsys account`, không đứng trên cùng);
    `dropall` bỏ hết mọi hồ sơ CloneTab* khi khách bấm « Xoá hết bản clone ».

  script(do, n, pkg)              → đoạn sh chạy bằng root trên máy (hàm thuần)
  parse(text)                     → {ok, end, busy, users: [{u, name, flags, run, new, init}], done, limit, nopkg, made, redo, fixed, gone, keep, why}
  run(sh, do, n, pkg, timeout)    → parse(...) sau khi gửi script xuống máy; sh(cmd, timeout) → (mã, chữ)
  cap(text)                       → số bản clone tối đa từ chữ của CAP_SH (0 = không phải loại máy này → dùng cách cũ)

An toàn: chỉ đụng hồ sơ tên CloneTab*, không đụng người dùng 0, không khởi động lại máy, không xoá hồ sơ còn app / dữ liệu / tài khoản của khách (trừ khi khách bấm bỏ).
"""
import base64
import re

REALCLONE_VER = "02.01v3"
CLONE_MAX = 3                       # Android 10 chạy cùng lúc tối đa 4 người dùng = máy chính + 3 hồ sơ
FLAG_DUAL = 0x20000000
FLAG_INIT = 0x10
FLAGS_NEW = 0x20 | FLAG_DUAL        # hồ sơ Công việc + dấu Dual App
DOS = ("fix", "make", "drop", "list", "clean", "dropall")
_PKG_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)+$")

# app không cần trong bản clone, ngoài các app shop đã tắt sẵn ở máy chính
SKIP = ("flipboard.boxer.app", "com.android.hotwordenrollment.okgoogle", "com.android.hotwordenrollment.xgoogle",
        "com.android.traceur", "com.android.dynsystem", "com.facebook.appmanager", "com.facebook.services", "com.facebook.system",
        "com.microsoft.skydrive", "com.linkedin.android",
        # 29.12v2: app phụ của Samsung cứ tự chạy trong mỗi bản clone (đo trên S9+: 36 → 14 tiến trình ngay sau khi tạo) — máy chính vẫn dùng bình thường
        "com.osp.app.signin", "com.samsung.android.mobileservice", "com.samsung.android.scloud", "com.samsung.android.themestore",
        "com.samsung.android.stickercenter", "com.samsung.android.app.simplesharing", "com.samsung.android.beaconmanager", "com.samsung.android.app.routines",
        "com.samsung.android.forest", "com.samsung.android.wellbeing", "com.samsung.android.visionintelligence", "com.samsung.android.smartcallprovider",
        "com.samsung.android.rlc", "com.skms.android.agent", "com.sec.enterprise.knox.shareddevice.keyguard", "com.sec.location.nsflp2",
        "com.samsung.android.app.cocktailbarservice", "com.samsung.android.app.appsedge", "com.samsung.android.app.sbrowseredge", "com.sec.android.app.desktoplauncher",
        "com.samsung.android.game.gamehome", "com.samsung.android.game.gametools", "com.sec.android.app.kidshome", "com.samsung.android.kidsinstaller",
        "com.sec.android.daemonapp", "com.sec.android.easyMover.Agent", "com.sec.android.easyonehand", "com.sec.android.app.myfiles", "com.android.printspooler")

# máy có root + Samsung + Android 9 / 10 thì in « CB_CLONE_OK »
CAP_SH = ("S=$(getprop ro.build.version.sdk); case \"$S\" in 28|29) ;; *) S= ;; esac; "
          "[ -n \"$S\" ] && { [ -n \"$(getprop ro.build.version.sem)\" ] || [ -f /system/framework/knoxsdk.jar ]; } "
          "&& su -c id 2>/dev/null </dev/null | grep -q 'uid=0' && echo CB_CLONE_OK; true")

_SH = r"""
exec </dev/null
DO=__DO__; N=__N__; PKG=__PKG__; MAXN=__MAX__; SKIP='__SKIP__'
OLDIFS=$IFS
P() { "$@" </dev/null 2>&1 | cat; }
# thêm / gỡ app trong hồ sơ clone: Samsung lặng lẽ từ chối khi người gọi là root → chạy dưới quyền shell (2000), hỏng mới thử bằng root
S() { o=$(P su 2000 -c "$1"); case "$o" in *Success*|*nstalled*) ;; *) o=$(P $1) ;; esac; }
users() { P pm list users | sed -n 's/.*UserInfo{\([0-9][0-9]*\):\(CloneTab[0-9]*\):\([0-9a-fA-F][0-9a-fA-F]*\)}.*/\1 \2 \3/p'; }
row() { users | while read a b c; do [ "$b" = "$1" ] && { echo "$a $c"; break; }; done; }
is_new() { [ $((0x$1 & 0x20000000)) -ne 0 ]; }
is_init() { [ $((0x$1 & 0x10)) -ne 0 ]; }
running() { case "$(P am get-started-user-state "$1")" in *RUNNING_UNLOCKED*) return 0 ;; esac; return 1; }
SDK=$(getprop ro.build.version.sdk)
NEWOK=0
case "$SDK" in 28|29) { [ -n "$(getprop ro.build.version.sem)" ] || [ -f /system/framework/knoxsdk.jar ]; } && NEWOK=1 ;; esac
W=-w; [ "$SDK" = 28 ] && W=
WHY=
up() {
  running "$1" && return 0
  o=$(P am start-user $W "$1")
  case "$o" in
    *Success*) ;;
    *) setprop persist.sys.knox.userinfo ""; o=$(P am start-user $W "$1") ;;
  esac
  k=0
  while [ $k -lt 15 ]; do running "$1" && return 0; k=$((k+1)); sleep 1; done
  WHY="user $1: $(echo $o | cut -c1-100)"
  return 1
}
# 1 máy chỉ 1 việc clone một lúc (cpapi và cloudphoned là 2 dịch vụ khác nhau) — khoá quá 6 phút = lượt trước đứt giữa chừng → bỏ
LK=${CBC_ROOT:-}/data/local/tmp/.cbclone.lk
unlock() { rm -rf "$LK"; }
lock() {
  w=0
  while ! mkdir "$LK" 2>/dev/null; do
    t=; read t < "$LK/t" 2>/dev/null; n=$(date +%s)
    case "$t" in ''|*[!0-9]*) t=$n; echo "$n" > "$LK/t" 2>/dev/null ;; esac
    if [ $((n - t)) -gt 360 ] || [ "$t" -gt "$n" ]; then unlock; continue; fi
    [ $w -ge __WAIT__ ] && { echo CBC_BUSY; exit 0; }
    sleep 2; w=$((w+2))
  done
  date +%s > "$LK/t"
  trap unlock EXIT
  trap 'unlock; exit 1' HUP INT TERM PIPE
}
RU=
newrow() {
  # hồ sơ tên $1 vừa có thêm (mã không nằm trong danh sách $B0 đọc trước lúc tạo)
  RU=
  for q in $(users | while read a b c; do [ "$b" = "$1" ] && echo "$a"; done); do
    case " $B0 " in *" $q "*) ;; *) RU=$q ;; esac
  done
  [ -n "$RU" ]
}
mk() {
  nm=$1; shift
  B0=$(users | cut -d' ' -f1); B0=$(echo $B0)
  setprop fw.max_users 10; setprop fw.show_multiuserui 1
  if [ $NEWOK = 1 ]; then
    set --; k=0
    for p in $(P pm list packages -d --user 0 | sed -n 's/^package://p') $SKIP; do
      case "$p" in
        ''|*[!A-Za-z0-9_.]*|"$PKG") continue ;;
        android|com.google.android.gms|com.google.android.gsf|com.android.vending|com.google.android.webview|com.android.webview|com.android.systemui|com.android.settings|com.android.providers.*|com.google.android.permissioncontroller|com.google.android.packageinstaller|com.samsung.android.honeyboard) continue ;;
      esac
      set -- "$@" s16 "$p"; k=$((k+1))
    done
    o=$(P service call user 4 s16 "$nm" i32 __FLAGS__ i32 0 i32 $k "$@")
    newrow "$nm" && { echo "MADE $RU $nm"; return 0; }
    WHY=$(echo $o | cut -c1-90)
  fi
  o=$(P pm create-user --profileOf 0 --managed "$nm")
  newrow "$nm" && { echo "MADE0 $RU $nm"; return 0; }
  WHY="$WHY $(echo $o | cut -c1-90)"
  return 1
}
used() {
  for a in $2; do
    [ -n "$(find "${CBC_ROOT:-}/data/user/$1/$a" "${CBC_ROOT:-}/data/user_de/$1/$a" -type f 2>/dev/null | head -n 1)" ] && return 0
  done
  return 1
}
# app khách (không phải app hệ thống) trong hồ sơ $1: 0 = có · 1 = đọc được, không có app nào · 2 = đọc hỏng (pm bận / mất dịch vụ)
third() {
  o=$(P pm list packages -3 --user "$1")
  case "$o" in *package:*) return 0 ;; '') return 1 ;; esac
  return 2
}
# số tài khoản (Google…) đang đăng nhập trong hồ sơ $1. Samsung giấu hết ở `dumpsys account` nên đọc `dumpsys content`:
# « Accounts: N » = tổng cả máy, mỗi tài khoản một dòng « Account <tên> u<mã hồ sơ> <loại> ». Không đọc được / số dòng không khớp tổng → « ? » (coi như có)
acc() {
  t=$(P dumpsys content | tr -d '\r')
  n=$(echo "$t" | sed -n 's/^ *Accounts: *\([0-9][0-9]*\) *$/\1/p' | head -n 1)
  case "$n" in '') echo '?'; return ;; 0) echo 0; return ;; esac
  k=$(echo "$t" | grep -cE '^ *Account .* u[0-9]+ [^ ]+ *$')
  [ "$k" -ge "$n" ] || { echo '?'; return; }
  echo "$t" | grep -cE "^ *Account .* u$1 [^ ]+ *\$"
}
# hồ sơ RỖNG CHẮC CHẮN: 2 lần đọc đều không có app khách, vẫn đọc được app hệ thống của hồ sơ, không còn tệp dữ liệu của app khách nào
empty() {
  third "$1"; [ $? = 1 ] || return 1
  P pm list packages --user "$1" | grep -q '^package:' || return 1
  used "$1" "$(P pm list packages -3 -u --user 0 | sed -n 's/^package://p')" && return 1
  sleep 1
  third "$1"; [ $? = 1 ]
}
# app của hồ sơ $1 đang đứng trên cùng (khách đang nhìn)
front() { P dumpsys activity activities | grep 'ResumedActivity' | grep -q " u$1 "; }
# #167 · bỏ hồ sơ rỗng: khách đã gỡ hết app trong bản clone mà hồ sơ còn nằm lại → màn chính bày Chrome + CH Play mang số clone, tốn RAM
sweep() {
  for l in $(users | cut -d' ' -f1); do
    empty "$l" || continue
    if [ "$(acc "$l")" != 0 ]; then echo "KEEP $l tk"; continue; fi
    if front "$l"; then echo "KEEP $l xem"; continue; fi
    P pm remove-user "$l" >/dev/null
    k=0; while [ $k -lt 10 ] && users | grep -q "^$l "; do sleep 1; k=$((k+1)); done
    users | grep -q "^$l " || echo "GONE $l"
  done
}
fix() {
  L=$(users)
  [ -n "$L" ] || return 0
  IFS='
'
  for l in $L; do
    IFS=$OLDIFS
    set -- $l; u=$1; nm=$2; f=$3
    if is_new "$f" || is_init "$f" || [ $NEWOK != 1 ]; then
      running "$u" || { up "$u" && echo "FIXED $u $nm"; }
      continue
    fi
    apps=$(P pm list packages -3 --user "$u" | sed -n 's/^package://p')
    if used "$u" "$apps"; then up "$u" && echo "FIXED $u $nm"; continue; fi
    P pm remove-user "$u" >/dev/null
    k=0; while [ $k -lt 30 ] && users | grep -q "^$u "; do sleep 1; k=$((k+1)); done
    if mk "$nm"; then
      nu=$RU
      for a in $apps; do S "pm install-existing --user $nu $a"; done
      up "$nu" && echo "REDO $u $nu $nm"
    fi
  done
  IFS=$OLDIFS
}
count() {
  C=0
  for u in $(users | cut -d' ' -f1); do P pm list packages --user "$u" "$PKG" | grep -qx "package:$PKG" && C=$((C+1)); done
}
drop() {
  for l in $(users | cut -d' ' -f1); do
    S "pm uninstall --user $l $PKG"
    # hồ sơ không còn app nào của khách → bỏ hẳn cho nhẹ máy
    third "$l"; [ $? = 1 ] || continue
    sleep 1
    third "$l"; [ $? = 1 ] || continue
    P pm remove-user "$l" >/dev/null
    echo "GONE $l"
  done
}
dropall() {
  # #167 · khách bấm « Xoá hết bản clone » → bỏ mọi hồ sơ CloneTab*
  for l in $(users | cut -d' ' -f1); do
    P pm remove-user "$l" >/dev/null
    k=0; while [ $k -lt 10 ] && users | grep -q "^$l "; do sleep 1; k=$((k+1)); done
    users | grep -q "^$l " || echo "GONE $l"
  done
}
echo CBC_BEGIN
[ "$DO" = list ] || lock
case "$DO" in
  fix) sweep; fix ;;
  clean) sweep ;;
  drop) drop ;;
  dropall) dropall ;;
  make)
    if [ -z "$PKG" ] || ! P pm path "$PKG" | grep -q '^package:'; then echo NOPKG
    else
      fix
      [ "$N" -gt "$MAXN" ] && N=$MAXN
      i=1
      while [ $i -le "$N" ]; do
        nm=CloneTab; [ $i -gt 1 ] && nm=CloneTab$i
        u=$(row "$nm"); u=${u%% *}
        if [ -z "$u" ]; then mk "$nm" && u=$RU; fi
        [ -n "$u" ] || { echo "LIMIT$i"; break; }
        S "pm install-existing --user $u $PKG"
        up "$u" || echo "NOSTART $u"
        i=$((i+1))
      done
      sweep
      settings put global package_verifier_enable 0 >/dev/null 2>&1
      count; echo "DONE $C"
    fi ;;
esac
users | while read a b c; do r=0; running "$a" && r=1; echo "USER $a $b $c $r"; done
[ -n "$WHY" ] && echo "WHY $WHY"
echo CBC_END
"""


def script(do, n=1, pkg="") -> str:
    """Đoạn sh chạy bằng root. do: fix (dọn rỗng + chữa + bật mọi hồ sơ clone) · make (có đủ n bản clone của pkg) · drop (bỏ bản clone của pkg) · clean (bỏ hồ sơ rỗng) · dropall (xoá hết hồ sơ clone) · list."""
    if do not in DOS: raise ValueError("việc không hợp lệ: " + str(do)[:20])
    pkg = str(pkg or "")
    if pkg and not _PKG_RE.match(pkg): raise ValueError("tên gói không hợp lệ")
    if do in ("make", "drop") and not pkg: raise ValueError("thiếu tên gói")
    try: n = int(n)
    except (TypeError, ValueError): n = 1
    n = max(1, min(CLONE_MAX, n))
    return (_SH.replace("__DO__", do).replace("__N__", str(n)).replace("__PKG__", pkg).replace("__MAX__", str(CLONE_MAX))
            .replace("__SKIP__", " ".join(SKIP)).replace("__FLAGS__", str(FLAGS_NEW))
            .replace("__WAIT__", "0" if do in ("fix", "clean") else "150")).lstrip("\n")


def command(do, n=1, pkg="") -> str:
    """Lệnh adb shell: đưa script qua base64 (khỏi vướng dấu nháy) rồi chạy bằng root."""
    b64 = base64.b64encode(script(do, n, pkg).encode("utf-8")).decode("ascii")
    return f"su -c 'sh -c \"$(echo {b64} | base64 -d)\"' 2>&1"


def parse(text) -> dict:
    """Hàm thuần: chữ script in ra → dict. ok = chạy tới cuối và mọi hồ sơ clone đều đang chạy."""
    r = {"ok": False, "end": False, "busy": False, "users": [], "done": 0, "limit": 0, "nopkg": False, "made": 0, "redo": 0, "fixed": 0, "gone": 0, "keep": 0, "why": ""}
    for l in str(text or "").replace("\r", "").splitlines():
        l = l.strip()
        m = re.fullmatch(r"USER (\d+) (CloneTab\d*) ([0-9a-fA-F]+) ([01])", l)
        if m:
            f = int(m.group(3), 16)
            r["users"].append({"u": int(m.group(1)), "name": m.group(2), "flags": f, "run": m.group(4) == "1",
                               "new": bool(f & FLAG_DUAL), "init": bool(f & FLAG_INIT)})
        elif re.fullmatch(r"DONE \d+", l): r["done"] = int(l[5:])
        elif re.fullmatch(r"LIMIT\d+", l): r["limit"] = int(l[5:])
        elif l == "NOPKG": r["nopkg"] = True
        elif l == "CBC_BUSY": r["busy"] = True
        elif l.startswith(("MADE ", "MADE0 ")): r["made"] += 1
        elif l.startswith("REDO "): r["redo"] += 1
        elif l.startswith("FIXED "): r["fixed"] += 1
        elif l.startswith("GONE "): r["gone"] += 1
        elif re.fullmatch(r"KEEP \d+( [a-z]+)?", l): r["keep"] += 1
        elif l.startswith("WHY "): r["why"] = l[4:].strip()[:200]
        elif l == "CBC_END": r["end"] = True
    r["ok"] = r["end"] and all(x["run"] for x in r["users"])
    return r


def run(sh, do, n=1, pkg="", timeout=0) -> dict:
    """Gửi xuống máy + đọc kết quả. Không ném lỗi vì máy; chỉ ValueError khi gọi sai."""
    cmd = command(do, n, pkg)
    if not timeout: timeout = {"make": 240 + 90 * CLONE_MAX, "fix": 300, "drop": 300, "clean": 150, "dropall": 150}.get(do, 40)
    try: res = sh(cmd, timeout)
    except Exception as e: return dict(parse(""), why=str(e)[:200])
    return parse(res[1] if isinstance(res, (tuple, list)) else res)


def cap(text) -> int:
    """Chữ của CAP_SH → số bản clone tối đa (0 = máy khác loại, dùng cách cũ)."""
    return CLONE_MAX if "CB_CLONE_OK" in str(text or "") else 0


# 10 phút 1 lần (lúc kiểm cbguard): đọc nhẹ xem có hồ sơ clone nào chưa chạy không — chỉ khi có mới gửi script chữa
IDLE_SH = "pm list users 2>/dev/null | grep 'UserInfo{[0-9]*:CloneTab'; echo CBC_L"
# #167 · đọc nhẹ 1 lệnh: vừa kiểm hồ sơ chưa chạy vừa đếm app khách của từng hồ sơ CloneTab (máy không có clone chỉ chạy đúng 1 lệnh pm)
IDLE2_SH = (
    "U=$(pm list users 2>/dev/null | grep 'UserInfo{[0-9]*:CloneTab'); "
    "[ -n \"$U\" ] && printf '%s\\n' \"$U\"; "
    "for i in $(printf '%s\\n' \"$U\" | sed -n 's/.*UserInfo{\\([0-9][0-9]*\\):CloneTab.*/\\1/p'); do "
    "echo \"CBC_N $i $(pm list packages -3 --user \"$i\" 2>&1 | grep -c .)\"; "
    "done; echo CBC_L"
)


def need_fix(text) -> bool:
    """Hàm thuần: danh sách `pm list users` có hồ sơ CloneTab chưa « running »."""
    s = str(text or "")
    if "CBC_L" not in s: return False
    return any(re.search(r"UserInfo\{\d+:CloneTab\d*:[0-9a-fA-F]+\}", l) and not re.search(r"\}\s*running\b", l) for l in s.replace("\r", "").splitlines())


def empties(text) -> list:
    """Hàm thuần: danh sách mã hồ sơ CloneTab (int) có `CBC_N <mã> 0`; thiếu CBC_L → []."""
    s = str(text or "")
    if "CBC_L" not in s: return []
    out = []
    for l in s.replace("\r", "").splitlines():
        m = re.fullmatch(r"CBC_N (\d+) 0", l.strip())
        if m: out.append(int(m.group(1)))
    return out

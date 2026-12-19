#!/system/bin/sh
# cb_vsync 19.12v2 (CloudBlue) - bo trong Box khong co tam nen: gan nhip quet 60 Hz TRUOC khi trinh dieu khien hien thi mo tep vsync.
# post-fs-data tu chay; may co tam nen thi cbvsync tu thoat, khong dung gi.
D=/data/adb/cloudblue; B=$D/cbvsync; L=$D/cbvsync.log
[ -x $B ] || exit 0
$B -check | grep -q "PANEL=0 NODE=/" || exit 0
# chot an toan: 2 lan bat may lien tiep khong len tron -> tu dung ngoai, may khoi dong nhu chua cai
F=$D/cbvsync.try; K=$(cat $F 2>/dev/null); [ "${K:-0}" -ge 2 ] 2>/dev/null && [ "$(getprop sys.boot_completed)" != 1 ] && exit 0
echo $((${K:-0}+1)) >$F
( I=0; while [ $I -lt 72 ]; do sleep 5; [ "$(getprop sys.boot_completed)" = 1 ] && { rm -f $F; break; }; I=$((I+1)); done ) </dev/null >/dev/null 2>&1 &
P=$(command -v magiskpolicy); [ -n "$P" ] || P=/data/adb/magisk/magiskpolicy
T=$(ls -Z /proc/sys/kernel/domainname 2>/dev/null | cut -d: -f3); [ -n "$T" ] || T=proc_hostname
[ -x "$P" ] && $P --live "allow hal_graphics_composer_default $T file { open read getattr ioctl lock map }" >/dev/null 2>&1
N=; [ -x /system/bin/nsenter ] && N="nsenter -t 1 -m --"
$N $B -mount </dev/null >$L 2>&1
pkill -f "cbvsync -run" 2>/dev/null
$N setsid $B -run </dev/null >>$L 2>&1 &
exit 0

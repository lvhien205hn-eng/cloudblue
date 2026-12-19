#!/system/bin/sh
# cb_vsync 19.12v3 (CloudBlue) - bo trong Box khong co tam nen: cap nhip quet 60 Hz cho trinh dieu khien hien thi.
# Nam o service.d: CHI chay SAU KHI may da bat xong, khong bao gio dung vao luc khoi dong -> co loi thi may van len, van con USB.
D=/data/adb/cloudblue; B=$D/cbvsync; L=$D/cbvsync.log
rm -f /data/adb/post-fs-data.d/cb_vsync.sh
[ -x $B ] || exit 0
$B -check | grep -q "PANEL=0 NODE=/" || exit 0
I=0; while [ "$(getprop sys.boot_completed)" != 1 ]; do I=$((I+1)); [ $I -gt 60 ] && exit 0; sleep 5; done
# Android da co nhip (ROM rieng cua Box, hoac da bat roi) -> de yen
[ "$(dumpsys SurfaceFlinger --dispsync 2>/dev/null | sed -n 's/.*mPeriod: *\([0-9]*\) ns.*/\1/p' | head -1)" = 0 ] || exit 0
H=$(getprop | sed -n 's/^\[init\.svc\.\(.*hwcomposer[^]]*\)\]: \[running\].*/\1/p' | head -1); [ -n "$H" ] || exit 0
P=$(command -v magiskpolicy); [ -n "$P" ] || P=/data/adb/magisk/magiskpolicy
T=$(ls -Z /proc/sys/kernel/domainname 2>/dev/null | cut -d: -f3); [ -n "$T" ] || T=proc_hostname
[ -x "$P" ] && $P --live "allow hal_graphics_composer_default $T file { open read getattr ioctl lock map }" >/dev/null 2>&1
N=; [ -x /system/bin/nsenter ] && N="nsenter -t 1 -m --"
$N $B -mount </dev/null >$L 2>&1 || exit 0
pkill -f "cbvsync -run" 2>/dev/null
$N setsid $B -run </dev/null >>$L 2>&1 &
sleep 2
# lam moi phan hien thi 1 lan (~30 giay) de trinh dieu khien mo lai tep nhip; khong khoi dong lai may
pidof cbvsync >/dev/null && setprop ctl.restart "$H"
exit 0

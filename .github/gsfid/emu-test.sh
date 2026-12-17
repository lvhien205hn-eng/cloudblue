#!/usr/bin/env bash
# 17/12 · thử cbgsfid.apk trên máy ảo Android (CI gsfid-app). android-emulator-runner chạy TỪNG DÒNG `script:` riêng nên gom vào file này.
#   Đạt khi: cài được + app NHẬN broadcast (am in `data="…"` chỉ khi receiver đã đặt kết quả; mã GSF có thể rỗng trên máy ảo chưa checkin).
set -euo pipefail
APK=${1:-out/cbgsfid.apk}
adb install -r "$APK"
adb shell pm list packages | tr -d '\r' | grep -q "^package:vn.cloudblue.gsfid$"
for i in 1 2 3; do
  OUT=$(adb shell am broadcast -f 0x10000020 -a vn.cloudblue.gsfid.GET -n vn.cloudblue.gsfid/.Gsf | tr -d '\r')
  echo "$OUT" | sed -E 's/data="[0-9]{6,}"/data="<GSF>"/'
  if echo "$OUT" | grep -Eq 'Broadcast completed: result=[01], data="'; then echo "OK: app nhận broadcast"; exit 0; fi
  sleep 5
done
echo "LỖI: app không nhận broadcast vn.cloudblue.gsfid.GET"; exit 1

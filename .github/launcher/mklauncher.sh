#!/usr/bin/env bash
# 03/12 · dựng cblauncher.apk (CloudBlue Home — màn hình chính riêng của điện thoại đám mây, vn.cloudblue.launcher) bằng công cụ có sẵn của
#   Android SDK trên máy GitHub (javac, d8, aapt2, zipalign, apksigner) — không Gradle, không thư viện ngoài.
#   bash .github/launcher/mklauncher.sh <file ra>      (mặc định ./cblauncher.apk)
#   Biến: LAUNCHER_VERSION_CODE / LAUNCHER_VERSION_NAME · KEYSTORE_FILE + KEYSTORE_PASSWORD (+ KEY_ALIAS, mặc định blueroblox).
#   KHÔNG có KEYSTORE_FILE → ký bằng khoá tạm (chỉ để thử: bản ký khoá tạm không cài đè lên bản ký khoá thật được).
set -euo pipefail
OUT=${1:-$PWD/cblauncher.apk}
ROOT=$(cd "$(dirname "$0")/../.." && pwd); SRC="$ROOT/launcher"; W=$(mktemp -d)
SDK=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}}
BT=$(ls -d "$SDK"/build-tools/* | sort -V | tail -1)
PLAT=$(ls -d "$SDK"/platforms/android-* | sort -V | tail -1)/android.jar
VC=${LAUNCHER_VERSION_CODE:-1}; VN=${LAUNCHER_VERSION_NAME:-2.$VC}
echo "build-tools: $BT · android.jar: $PLAT · bản $VN ($VC)"
mkdir -p "$W/cls" "$W/dex"
javac -nowarn -encoding UTF-8 -source 8 -target 8 -Xlint:-options -bootclasspath "$PLAT" -d "$W/cls" $(find "$SRC/src" -name '*.java')
"$BT/d8" --release --min-api 24 --lib "$PLAT" --output "$W/dex" $(find "$W/cls" -name '*.class')
# tài nguyên = launcher/res + ẢNH NỀN CLOUDBLUE lấy thẳng từ windows/wallpaper.png (đúng ảnh máy chủ đang đặt cho máy khách; đổi ảnh đó → bản dựng sau đổi theo)
mkdir -p "$W/res/drawable-nodpi"; cp -r "$SRC/res/." "$W/res/"
WP="$ROOT/windows/wallpaper.png"
if [ -s "$WP" ]; then
  if head -c 8 "$WP" | grep -q PNG; then cp "$WP" "$W/res/drawable-nodpi/cb_wall.png"; else cp "$WP" "$W/res/drawable-nodpi/cb_wall.webp"; fi   # file tên .png nhưng ruột là WebP
  ls -l "$W/res/drawable-nodpi"
else
  echo "::warning::khong thay windows/wallpaper.png - app dung nen mau"
fi
"$BT/aapt2" compile --dir "$W/res" -o "$W/res.zip"
"$BT/aapt2" link -o "$W/b.apk" -I "$PLAT" --manifest "$SRC/AndroidManifest.xml" --min-sdk-version 24 --target-sdk-version 33 \
  --version-code "$VC" --version-name "$VN" --replace-version "$W/res.zip"
(cd "$W/dex" && zip -q "$W/b.apk" classes.dex)
"$BT/zipalign" -f 4 "$W/b.apk" "$W/a.apk"
if [ -n "${KEYSTORE_FILE:-}" ] && [ -s "${KEYSTORE_FILE}" ]; then
  KEYSTORE_PASSWORD=$(printf '%s' "${KEYSTORE_PASSWORD:-}" | tr -d '\r\n')
  export KEYSTORE_PASSWORD
  "$BT/apksigner" sign --ks "$KEYSTORE_FILE" --ks-key-alias "${KEY_ALIAS:-blueroblox}" --ks-pass env:KEYSTORE_PASSWORD --key-pass env:KEYSTORE_PASSWORD --out "$OUT" "$W/a.apk"
  echo "ky: khoa phat hanh"
else
  keytool -genkeypair -keystore "$W/k.jks" -storepass android -keypass android -alias k -keyalg RSA -keysize 2048 -validity 3650 -dname "CN=CloudBlue" >/dev/null 2>&1
  "$BT/apksigner" sign --ks "$W/k.jks" --ks-pass pass:android --key-pass pass:android --out "$OUT" "$W/a.apk"
  echo "ky: KHOA TAM (chi de thu)"
fi
"$BT/apksigner" verify "$OUT"
BADGE=$("$BT/aapt2" dump badging "$OUT")
printf '%s\n' "$BADGE" | grep -E "^package:|^sdkVersion|^targetSdkVersion|^application-label:|^uses-permission" || true
if ! printf '%s\n' "$BADGE" | grep -qF "versionCode='$VC'" || ! printf '%s\n' "$BADGE" | grep -qF "versionName='$VN'"; then echo "::error::APK sai so ban"; exit 1; fi
"$BT/aapt2" dump resources "$OUT" | grep -E "drawable/(cb_wall|ic_launcher)" || true
if [ -s "$WP" ] && ! "$BT/aapt2" dump resources "$OUT" | grep -q "drawable/cb_wall"; then echo "::error::APK thieu anh nen cb_wall"; exit 1; fi
ls -l "$OUT" && sha256sum "$OUT"
rm -rf "$W"

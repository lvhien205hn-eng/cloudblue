#!/usr/bin/env bash
# 17/12 · dựng cbgsfid.apk (app trợ giúp đọc mã GSF cho máy thật không root, vn.cloudblue.gsfid) bằng công cụ có sẵn của
#   Android SDK trên máy GitHub (javac, d8, aapt2, zipalign, apksigner) — không Gradle, không thư viện ngoài.
#   bash .github/gsfid/mkgsfid.sh <file ra>      (mặc định ./cbgsfid.apk)
#   Biến: GSFID_VERSION_CODE / GSFID_VERSION_NAME · KEYSTORE_FILE + KEYSTORE_PASSWORD (+ KEY_ALIAS, mặc định blueroblox).
#   KHÔNG có KEYSTORE_FILE → ký bằng khoá tạm (chỉ để thử: bản ký khoá tạm không cài đè lên bản ký khoá thật được).
set -euo pipefail
OUT=${1:-$PWD/cbgsfid.apk}
ROOT=$(cd "$(dirname "$0")/../.." && pwd); SRC="$ROOT/gsfid"; W=$(mktemp -d)
SDK=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-/usr/local/lib/android/sdk}}
BT=$(ls -d "$SDK"/build-tools/* | sort -V | tail -1)
PLAT=$(ls -d "$SDK"/platforms/android-* | sort -V | tail -1)/android.jar
VC=${GSFID_VERSION_CODE:-1}; VN=${GSFID_VERSION_NAME:-1.$VC}
echo "build-tools: $BT · android.jar: $PLAT · bản $VN ($VC)"
mkdir -p "$W/cls" "$W/dex"
javac -nowarn -encoding UTF-8 -source 8 -target 8 -Xlint:-options -bootclasspath "$PLAT" -d "$W/cls" $(find "$SRC/src" -name '*.java')
"$BT/d8" --release --min-api 24 --lib "$PLAT" --output "$W/dex" $(find "$W/cls" -name '*.class')
"$BT/aapt2" link -o "$W/b.apk" -I "$PLAT" --manifest "$SRC/AndroidManifest.xml" --min-sdk-version 24 --target-sdk-version 33 \
  --version-code "$VC" --version-name "$VN" --replace-version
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
"$BT/aapt2" dump badging "$OUT" | tee "$W/badging.txt" | grep -E "^package:|^sdkVersion|^targetSdkVersion|^application-label:|^uses-permission" || true
grep -q "versionCode='$VC'" "$W/badging.txt" || { echo "LỖI: versionCode trong APK khác $VC"; exit 1; }
ls -l "$OUT" && sha256sum "$OUT"
rm -rf "$W"

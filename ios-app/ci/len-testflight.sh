#!/usr/bin/env bash
# Đóng gói, ký đám mây (cloud signing) và đẩy CloudBlue iOS lên TestFlight.
# Tương thích bash 3.2 của macOS; không in thông tin cá nhân hay nội dung khoá ra nhật ký.
set -euo pipefail

TMP="${RUNNER_TEMP:-/tmp}"
PLISTBUDDY_BIN="${PLISTBUDDY:-/usr/libexec/PlistBuddy}"
BUNDLE_ID="vn.cloudblue.app"
KEY_DIR=""
KIEM_DIR=""
UNPACK_DIR=""

# Dọn sạch thư mục khoá và tệp tạm khi thoát
don_dep() {
  [ -n "$KEY_DIR" ] && rm -rf "$KEY_DIR" || true
  [ -n "$KIEM_DIR" ] && rm -rf "$KIEM_DIR" || true
  [ -n "$UNPACK_DIR" ] && rm -rf "$UNPACK_DIR" || true
}
trap don_dep EXIT

# Giải mã base64 tương thích cả macOS (BSD) lẫn Linux/Git Bash (GNU)
giai_b64() {
  if printf 'QQ==' | base64 -d >/dev/null 2>&1; then
    base64 -d
  else
    base64 -D
  fi
}

# Bộ lọc che tên chủ tài khoản, tên đội và e-mail trước khi in ra nhật ký công khai
loc() {
  sed -E \
    -e 's/((Apple (Distribution|Development)|iPhone (Distribution|Developer)|iOS (Distribution|Developer)|Mac Developer): )[^("]+/\1*** /g' \
    -e 's/\*\*\* "/\*\*\*"/g' \
    -e 's/\*\*\* $/\*\*\*/' \
    -e 's/[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/***@***/g' \
    -e 's/([Tt]eam )"[^"]*"/\1"***"/g' \
    -e 's/(teamName[[:space:]]*=[[:space:]]*)"[^"]*";/\1"***";/g' \
    -e 's/(teamName[[:space:]]*=[[:space:]]*)[^";]+;/\1***;/g' \
    -e 's/(^|[^A-Za-z0-9_])(name[[:space:]]*=[[:space:]]*)"[^"]*";/\1\2"***";/g'
}

# Chạy lệnh, ghi toàn bộ vào tệp nhật ký và chỉ in các dòng quan trọng đã lọc (tối đa 40 dòng cuối, bỏ trùng)
chay() {
  local buoc="$1"
  local nhat_ky="$2"
  shift 2

  mkdir -p "$(dirname "$nhat_ky")"
  echo "=== $buoc ==="

  local ma=0
  set +e
  "$@" >"$nhat_ky" 2>&1
  ma=$?
  set -e

  if [ -s "$nhat_ky" ]; then
    { grep -E 'error:|warning: .*([Ss]igning|[Pp]rovision|[Pp]rofile)|\*\* .* \*\*|exportArchive|Uploaded|Upload succeeded' "$nhat_ky" || true; } \
      | loc \
      | awk '!seen[$0]++' \
      | tail -n 40
  fi

  return "$ma"
}

# Dò một hoặc nhiều tệp nhật ký và in thông báo lỗi tiếng Việt dễ hiểu
giai_thich() {
  local gom="$TMP/tf-gom-$$.log"
  : > "$gom"
  local tep
  for tep in "$@"; do
    if [ -n "$tep" ] && [ -f "$tep" ]; then
      cat "$tep" >> "$gom"
      printf '\n' >> "$gom"
    fi
  done

  local khop=0

  if grep -iq 'no devices from which to generate' "$gom"; then
    echo "::error::Tài khoản Apple chưa có máy nào: vào developer.apple.com → Certificates, Identifiers & Profiles → Devices → thêm 1 iPhone bất kỳ rồi chạy lại."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'Cloud signing permission error|cloud-managed.*permission|permission.*cloud-managed' "$gom"; then
    echo "::error::Khoá App Store Connect API phải có quyền Admin."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'NOT_AUTHORIZED|Authentication credentials are missing or invalid|(^|[^0-9])401([^0-9]|$)' "$gom"; then
    echo "::error::Sai ASC_KEY_ID / ASC_ISSUER_ID / khoá .p8, hoặc khoá đã bị thu hồi."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'No suitable application records|Cannot determine the Apple ID|ITMS-90161|could not find an app|No App Store Connect app' "$gom"; then
    echo "::error::Chưa tạo app với mã gói vn.cloudblue.app trong App Store Connect → Apps → ＋."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'bundle version must be higher|already been used|redundant binary' "$gom"; then
    echo "::error::Số bản dựng đã dùng, chạy lại workflow là có số mới."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'agreement.*(missing|expired|updated|accept)|(missing|expired|updated|accept).*agreement' "$gom"; then
    echo "::error::Apple có điều khoản mới, chủ tài khoản phải vào developer.apple.com bấm đồng ý."
    khop=$((khop + 1))
  fi

  if grep -Eiq 'ITMS-90725|SDK version issue' "$gom"; then
    echo "::error::Máy dựng dùng SDK iOS cũ, cần Xcode mới hơn."
    khop=$((khop + 1))
  fi

  if [ "$khop" -eq 0 ]; then
    echo "::error::Lỗi chưa rõ, xem các dòng error: ở trên"
  fi

  rm -f "$gom"
}

# Ghi ExportOptions.plist (không thụt đầu dòng XML) và kiểm bằng plutil nếu có
plist_xuat() {
  local dich="$1"
  local doi="$2"
  local tep_ra="$3"

  mkdir -p "$(dirname "$tep_ra")"

  {
cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>method</key>
  <string>app-store-connect</string>
  <key>destination</key>
  <string>${dich}</string>
  <key>signingStyle</key>
  <string>automatic</string>
EOF
    if [ -n "$doi" ]; then
cat <<EOF
  <key>teamID</key>
  <string>${doi}</string>
EOF
    fi
cat <<'EOF'
  <key>manageAppVersionAndBuildNumber</key>
  <false/>
  <key>uploadSymbols</key>
  <true/>
  <key>stripSwiftSymbols</key>
  <true/>
</dict>
</plist>
EOF
  } > "$tep_ra"

  if command -v plutil >/dev/null 2>&1; then
    plutil -lint "$tep_ra" >/dev/null
  fi
}

# Dựng kho lưu trữ .xcarchive theo chế độ không-ký hoặc có-ký
dung_luu_tru() {
  local che_do="$1"
  local duong_dan="$2"
  local nhat_ky="${3:-$TMP/tf-archive.log}"

  rm -rf "$duong_dan"

  case "$che_do" in
    không-ký|khong-ky)
      chay "Lưu trữ không ký (archive)" "$nhat_ky" \
        xcodebuild archive \
          -project ios-app/CloudBlue.xcodeproj \
          -scheme CloudBlue \
          -configuration Release \
          -destination 'generic/platform=iOS' \
          -archivePath "$duong_dan" \
          CURRENT_PROJECT_VERSION="$BUILD_NO" \
          CODE_SIGNING_ALLOWED=NO
      ;;
    có-ký|co-ky)
      chay "Lưu trữ có ký tự động (archive)" "$nhat_ky" \
        xcodebuild archive \
          -project ios-app/CloudBlue.xcodeproj \
          -scheme CloudBlue \
          -configuration Release \
          -destination 'generic/platform=iOS' \
          -archivePath "$duong_dan" \
          -allowProvisioningUpdates \
          -authenticationKeyPath "$KEY_FILE" \
          -authenticationKeyID "$ASC_KEY_ID" \
          -authenticationKeyIssuerID "$ASC_ISSUER_ID" \
          DEVELOPMENT_TEAM="$APPLE_TEAM_ID" \
          CURRENT_PROJECT_VERSION="$BUILD_NO"
      ;;
    *)
      echo "::error::Chế độ dựng kho lưu trữ không hợp lệ: $che_do"
      return 1
      ;;
  esac
}

# Chế độ kiem: kiểm .xcarchive không ký (job ipa gọi, không dùng khoá Apple)
chay_kiem() {
  local xcarchive="${1:-}"
  if [ -z "$xcarchive" ] || [ ! -d "$xcarchive" ]; then
    echo "::error::Không tìm thấy kho lưu trữ .xcarchive: ${xcarchive:-<trống>}"
    exit 1
  fi

  if [ ! -d "$xcarchive/Products/Applications/CloudBlue.app" ]; then
    echo "::error::Thiếu Products/Applications/CloudBlue.app trong $xcarchive"
    exit 1
  fi

  if [ ! -f "$xcarchive/Info.plist" ]; then
    echo "::error::Thiếu Info.plist trong $xcarchive"
    exit 1
  fi

  local bid=""
  bid=$("$PLISTBUDDY_BIN" -c "Print :ApplicationProperties:CFBundleIdentifier" "$xcarchive/Info.plist" 2>/dev/null | tr -d '\r' || true)
  if [ "$bid" != "$BUNDLE_ID" ]; then
    echo "::error::ApplicationProperties:CFBundleIdentifier trong Info.plist không đúng (nhận '${bid:-<thiếu>}', cần '$BUNDLE_ID')."
    exit 1
  fi

  KIEM_DIR="$TMP/kiem-tf-$$"
  mkdir -p "$KIEM_DIR"
  local plist="$KIEM_DIR/ExportOptions.plist"
  local log="$KIEM_DIR/export.log"

  plist_xuat export "" "$plist"

  # Chạy thử -exportArchive không có tài khoản: bắt buộc hỏng đúng ở khâu ký
  local ma=0
  set +e
  xcodebuild -exportArchive \
    -archivePath "$xcarchive" \
    -exportOptionsPlist "$plist" \
    -exportPath "$KIEM_DIR/out" >"$log" 2>&1
  ma=$?
  set -e

  if [ "$ma" -ne 0 ] && grep -Eiq 'No Accounts|No signing certificate|No profiles|provisioning|requires a development team|No team|signing' "$log"; then
    echo "Đạt: kho lưu trữ hợp lệ, chỉ còn thiếu chữ ký của Apple"
    exit 0
  fi

  echo "::error::Kiểm tra -exportArchive không trả về lỗi thiếu chữ ký như kỳ vọng (mã thoát $ma)."
  if [ -s "$log" ]; then
    tail -n 60 "$log" | loc
  fi
  exit 1
}

# Chuẩn bị và kiểm tra tệp khoá .p8 (không bao giờ in nội dung khoá)
chuan_bi_khoa() {
  local thieu=""
  [ -z "${APPLE_TEAM_ID:-}" ] && thieu="$thieu APPLE_TEAM_ID"
  [ -z "${ASC_KEY_ID:-}" ] && thieu="$thieu ASC_KEY_ID"
  [ -z "${ASC_ISSUER_ID:-}" ] && thieu="$thieu ASC_ISSUER_ID"
  if [ -z "${ASC_KEY_P8:-}" ] && [ -z "${ASC_KEY_P8_B64:-}" ]; then
    thieu="$thieu ASC_KEY_P8(hoặc ASC_KEY_P8_B64)"
  fi

  if [ -n "$thieu" ]; then
    echo "::error::Thiếu biến môi trường để đẩy TestFlight:$thieu"
    exit 1
  fi

  KEY_DIR="$TMP/khoa"
  rm -rf "$KEY_DIR"
  mkdir -p "$KEY_DIR"
  chmod 700 "$KEY_DIR"
  KEY_FILE="$KEY_DIR/AuthKey_${ASC_KEY_ID}.p8"

  if [ -n "${ASC_KEY_P8:-}" ] && printf '%s' "$ASC_KEY_P8" | grep -q -- 'BEGIN PRIVATE KEY'; then
    local sach
    sach=$(printf '%s' "$ASC_KEY_P8" | tr -d '\r')
    # Dựng lại 3 phần PEM phòng trường hợp dán bị mất xuống dòng
    if printf '%s' "$sach" | grep -q -- '-----BEGIN PRIVATE KEY-----' \
       && printf '%s' "$sach" | grep -q -- '-----END PRIVATE KEY-----'; then
      local than="${sach#*-----BEGIN PRIVATE KEY-----}"
      than="${than%%-----END PRIVATE KEY-----*}"
      than=$(printf '%s' "$than" | tr -d ' \t\r\n')
      {
        printf '%s\n' '-----BEGIN PRIVATE KEY-----'
        printf '%s\n' "$than" | fold -w 64
        printf '%s\n' '-----END PRIVATE KEY-----'
      } > "$KEY_FILE"
    else
      printf '%s\n' "$sach" > "$KEY_FILE"
    fi
  elif [ -n "${ASC_KEY_P8_B64:-}" ]; then
    set +e
    printf '%s' "$ASC_KEY_P8_B64" | tr -d ' \t\r\n' | giai_b64 | tr -d '\r' > "$KEY_FILE" 2>/dev/null
    set -e
  else
    : > "$KEY_FILE"
  fi

  chmod 600 "$KEY_FILE"

  local dong_dau=""
  dong_dau=$(head -n 1 "$KEY_FILE" 2>/dev/null | tr -d '\r' || true)
  local key_openssl="$KEY_FILE"
  if command -v cygpath >/dev/null 2>&1; then
    key_openssl=$(cygpath -w "$KEY_FILE")
  fi
  if [ "$dong_dau" != "-----BEGIN PRIVATE KEY-----" ] || ! openssl pkey -in "$key_openssl" -noout >/dev/null 2>&1; then
    echo "::error::Khoá .p8 dán chưa đúng (cần nguyên nội dung tệp .p8 bắt đầu bằng -----BEGIN PRIVATE KEY----- hoặc bản base64 hợp lệ)."
    exit 1
  fi
}

# Kiểm tra chữ ký và hồ sơ phân phối bên trong tệp .ipa đã xuất
kiem_ipa_da_ky() {
  local thu_muc_xuat="$1"
  local ipa=""
  ipa=$(find "$thu_muc_xuat" -maxdepth 2 -type f -name '*.ipa' | head -n 1 || true)
  if [ -z "$ipa" ] || [ ! -f "$ipa" ]; then
    echo "::error::Không tìm thấy tệp .ipa sau khi xuất."
    exit 1
  fi

  UNPACK_DIR="$TMP/giai-nen-ipa-$$"
  rm -rf "$UNPACK_DIR"
  mkdir -p "$UNPACK_DIR"
  unzip -q "$ipa" -d "$UNPACK_DIR"

  local app="$UNPACK_DIR/Payload/CloudBlue.app"
  if [ ! -d "$app" ]; then
    echo "::error::Thiếu Payload/CloudBlue.app trong tệp .ipa."
    exit 1
  fi

  local cs_log="$UNPACK_DIR/codesign.log"
  if ! codesign --verify --strict "$app" >"$cs_log" 2>&1; then
    echo "::error::Chữ ký ứng dụng không hợp lệ (codesign --verify --strict thất bại)."
    loc < "$cs_log" | tail -n 20 || true
    exit 1
  fi

  local prov="$app/embedded.mobileprovision"
  if [ ! -f "$prov" ]; then
    echo "::error::Thiếu embedded.mobileprovision trong ứng dụng đã ký."
    exit 1
  fi

  local prov_plist="$UNPACK_DIR/profile.plist"
  if ! security cms -D -i "$prov" >"$prov_plist" 2>/dev/null; then
    echo "::error::Không giải mã được embedded.mobileprovision."
    exit 1
  fi

  local app_id=""
  app_id=$("$PLISTBUDDY_BIN" -c "Print :Entitlements:application-identifier" "$prov_plist" 2>/dev/null | tr -d '\r' || true)
  case "$app_id" in
    *."$BUNDLE_ID") ;;
    *)
      echo "::error::application-identifier trong hồ sơ không kết thúc bằng .${BUNDLE_ID}."
      exit 1
      ;;
  esac

  local task_allow=""
  task_allow=$("$PLISTBUDDY_BIN" -c "Print :Entitlements:get-task-allow" "$prov_plist" 2>/dev/null | tr -d '\r' || true)
  if [ "$task_allow" = "true" ] || [ "$task_allow" = "YES" ] || [ "$task_allow" = "1" ]; then
    echo "::error::Hồ sơ ký có get-task-allow=true (không phải bản phân phối App Store)."
    exit 1
  fi

  rm -rf "$UNPACK_DIR"
  UNPACK_DIR=""
  echo "Đã ký đúng cho App Store"
}

# Chế độ len: archive, ký đám mây, kiểm .ipa và đẩy lên App Store Connect
chay_len() {
  BUILD_NO="${BUILD_NO:-1}"
  chuan_bi_khoa

  local plist_x="$TMP/ExportOptions-export.plist"
  local plist_u="$TMP/ExportOptions-upload.plist"
  local thu_muc_xuat="$TMP/xuat"
  local thu_muc_tai="$TMP/xuat-upload"

  local arc1="$TMP/CloudBlue-khong-ky.xcarchive"
  local log_arc1="$TMP/tf-archive-1.log"
  local log_exp1="$TMP/tf-export-1.log"

  local arc2="$TMP/CloudBlue-co-ky.xcarchive"
  local log_arc2="$TMP/tf-archive-2.log"
  local log_exp2="$TMP/tf-export-2.log"

  local log_up="$TMP/tf-upload.log"
  local arc_dung=""
  local da_xuat=0

  # Xoá nhật ký cũ nếu chạy lại trên cùng thư mục tạm
  rm -f "$log_arc1" "$log_exp1" "$log_arc2" "$log_exp2" "$log_up"

  plist_xuat export "$APPLE_TEAM_ID" "$plist_x"

  # Cách 1: archive không ký rồi để exportArchive ký bằng cloud signing
  rm -rf "$thu_muc_xuat"
  if dung_luu_tru không-ký "$arc1" "$log_arc1"; then
    if chay "Xuất và ký bằng cloud signing (cách 1)" "$log_exp1" \
      xcodebuild -exportArchive \
        -archivePath "$arc1" \
        -exportOptionsPlist "$plist_x" \
        -exportPath "$thu_muc_xuat" \
        -allowProvisioningUpdates \
        -authenticationKeyPath "$KEY_FILE" \
        -authenticationKeyID "$ASC_KEY_ID" \
        -authenticationKeyIssuerID "$ASC_ISSUER_ID"; then
      arc_dung="$arc1"
      da_xuat=1
    fi
  fi

  # Cách 2 (dự phòng): archive có ký tự động rồi xuất
  if [ "$da_xuat" -eq 0 ]; then
    echo "::warning::Cách 1 (archive không ký + cloud signing) thất bại, thử cách 2 (archive có ký tự động)."
    rm -rf "$thu_muc_xuat"
    if dung_luu_tru có-ký "$arc2" "$log_arc2"; then
      if chay "Xuất bản đã ký (cách 2)" "$log_exp2" \
        xcodebuild -exportArchive \
          -archivePath "$arc2" \
          -exportOptionsPlist "$plist_x" \
          -exportPath "$thu_muc_xuat" \
          -allowProvisioningUpdates \
          -authenticationKeyPath "$KEY_FILE" \
          -authenticationKeyID "$ASC_KEY_ID" \
          -authenticationKeyIssuerID "$ASC_ISSUER_ID"; then
        arc_dung="$arc2"
        da_xuat=1
      fi
    fi
  fi

  if [ "$da_xuat" -eq 0 ]; then
    giai_thich "$log_arc1" "$log_exp1" "$log_arc2" "$log_exp2"
    exit 1
  fi

  kiem_ipa_da_ky "$thu_muc_xuat"

  # Đẩy lên App Store Connect từ đúng kho lưu trữ đã ký thành công
  plist_xuat upload "$APPLE_TEAM_ID" "$plist_u"
  rm -rf "$thu_muc_tai"
  if ! chay "Đẩy lên App Store Connect" "$log_up" \
    xcodebuild -exportArchive \
      -archivePath "$arc_dung" \
      -exportOptionsPlist "$plist_u" \
      -exportPath "$thu_muc_tai" \
      -allowProvisioningUpdates \
      -authenticationKeyPath "$KEY_FILE" \
      -authenticationKeyID "$ASC_KEY_ID" \
      -authenticationKeyIssuerID "$ASC_ISSUER_ID"; then
    giai_thich "$log_up"
    exit 1
  fi

  local thong_bao="Đã đẩy lên App Store Connect bản 1.0 (số dựng ${BUILD_NO}). Khoảng 10–30 phút nữa bản này hiện ở mục TestFlight."
  echo "$thong_bao"
  if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
    echo "$thong_bao" >> "$GITHUB_STEP_SUMMARY"
  fi
}

main() {
  local lenh="${1:-}"
  case "$lenh" in
    kiem)
      shift
      chay_kiem "${1:-}"
      ;;
    len)
      chay_len
      ;;
    *)
      echo "Cách dùng:" >&2
      echo "  bash ios-app/ci/len-testflight.sh kiem <đường dẫn .xcarchive>" >&2
      echo "  bash ios-app/ci/len-testflight.sh len" >&2
      exit 1
      ;;
  esac
}

main "$@"

#!/usr/bin/env bash
# Bài thử tự động cho ios-app/ci/len-testflight.sh bằng bộ công cụ giả lập.
# Chạy được trên Linux (GitHub Actions ubuntu-latest) và Windows Git Bash.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
TARGET_SCRIPT="$SCRIPT_DIR/len-testflight.sh"

WORK_DIR="$(mktemp -d "${TMPDIR:-/tmp}/thu-tf.XXXXXX")"
FAKE_BIN="$WORK_DIR/bin"
mkdir -p "$FAKE_BIN"

cleanup() {
  rm -rf "$WORK_DIR"
}
trap cleanup EXIT

PASS_COUNT=0
FAIL_COUNT=0

ghi_ket_qua() {
  local ma="$1"
  local ten="$2"
  local chi_tiet="${3:-}"
  if [ "$ma" -eq 0 ]; then
    PASS_COUNT=$((PASS_COUNT + 1))
    echo "[PASS] $ten"
  else
    FAIL_COUNT=$((FAIL_COUNT + 1))
    echo "[FAIL] $ten${chi_tiet:+ — $chi_tiet}"
  fi
}

# Tạo các công cụ giả lập (plutil, PlistBuddy, codesign, security, xcodebuild)
cat > "$FAKE_BIN/plutil" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" = "-lint" ] && [ -f "${2:-}" ]; then
  dong1=$(head -n 1 "$2" | tr -d '\r')
  case "$dong1" in
    '<?xml '*) ;;
    *)
      echo "plutil giả: dòng đầu không bắt đầu bằng <?xml" >&2
      exit 1
      ;;
  esac
  grep -q '<plist' "$2" && grep -q '</plist>' "$2"
  echo "${2}: OK"
  exit 0
fi
exit 1
EOF

cat > "$FAKE_BIN/PlistBuddy" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
if [ "${1:-}" != "-c" ] || [ $# -lt 3 ]; then
  exit 1
fi
cmd="$2"
file="$3"
[ -f "$file" ] || exit 1
key="${cmd##*:}"
val=$(awk -v k="$key" '
  found {
    if ($0 ~ /<string>/) {
      sub(/.*<string>/, "")
      sub(/<\/string>.*/, "")
      print
      exit 0
    }
    if ($0 ~ /<true\/>/)  { print "true"; exit 0 }
    if ($0 ~ /<false\/>/) { print "false"; exit 0 }
  }
  $0 ~ "<key>" k "</key>" { found = 1 }
' "$file")
if [ -z "$val" ]; then
  echo "Print: Entry, \":$key\", Does Not Exist" >&2
  exit 1
fi
printf '%s\n' "$val"
EOF

cat > "$FAKE_BIN/codesign" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
app=""
for a in "$@"; do
  case "$a" in
    -*) ;;
    *) app="$a" ;;
  esac
done
[ -n "$app" ] && [ -d "$app" ] || exit 1
if [ "${MOCK_CODESIGN_FAIL:-0}" = "1" ]; then
  echo "codesign giả: chữ ký hỏng" >&2
  exit 1
fi
exit 0
EOF

cat > "$FAKE_BIN/security" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
in_file=""
while [ $# -gt 0 ]; do
  case "$1" in
    -i)
      in_file="${2:-}"
      shift 2
      ;;
    *)
      shift
      ;;
  esac
done
[ -n "$in_file" ] && [ -f "$in_file" ] || exit 1
cat "$in_file"
EOF

cat > "$FAKE_BIN/xcodebuild" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail

# Đóng gói thư mục Payload thành tệp .ipa (dùng zip hoặc fallback sang python)
tao_ipa_gia() {
  local src_dir="$1"
  local out_ipa="$2"
  if command -v zip >/dev/null 2>&1; then
    (cd "$src_dir" && zip -qr "$out_ipa" Payload)
  else
    local py=""
    if command -v python3 >/dev/null 2>&1 && python3 -c "import zipfile" >/dev/null 2>&1; then
      py="python3"
    elif command -v python >/dev/null 2>&1 && python -c "import zipfile" >/dev/null 2>&1; then
      py="python"
    else
      echo "Thiếu zip và python để tạo .ipa giả" >&2
      exit 1
    fi
    local p_src="$src_dir" p_out="$out_ipa"
    if command -v cygpath >/dev/null 2>&1; then
      p_src=$(cygpath -w "$src_dir")
      p_out=$(cygpath -w "$out_ipa")
    fi
    "$py" - "$p_src" "$p_out" <<'PY'
import os, sys, zipfile
src, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
    for root, dirs, files in os.walk(os.path.join(src, "Payload")):
        for d in dirs:
            full = os.path.join(root, d)
            zf.write(full, os.path.relpath(full, src))
        for f in files:
            full = os.path.join(root, f)
            zf.write(full, os.path.relpath(full, src))
PY
  fi
}

mode=""
archive_path=""
plist_path=""
export_path=""
key_path=""
unsigned="0"

args=("$@")
i=0
while [ "$i" -lt "${#args[@]}" ]; do
  a="${args[$i]}"
  case "$a" in
    archive)
      mode="archive"
      ;;
    -exportArchive)
      mode="exportArchive"
      ;;
    -archivePath)
      i=$((i + 1))
      archive_path="${args[$i]:-}"
      ;;
    -exportOptionsPlist)
      i=$((i + 1))
      plist_path="${args[$i]:-}"
      ;;
    -exportPath)
      i=$((i + 1))
      export_path="${args[$i]:-}"
      ;;
    -authenticationKeyPath)
      i=$((i + 1))
      key_path="${args[$i]:-}"
      ;;
    CODE_SIGNING_ALLOWED=NO)
      unsigned="1"
      ;;
  esac
  i=$((i + 1))
done

# Kiểm tệp khoá .p8 thực sự hợp lệ mỗi khi có truyền -authenticationKeyPath
if [ -n "$key_path" ]; then
  key_chk="$key_path"
  if command -v cygpath >/dev/null 2>&1; then
    key_chk=$(cygpath -w "$key_path")
  fi
  if [ ! -f "$key_path" ] || ! openssl pkey -in "$key_chk" -noout >/dev/null 2>&1; then
    echo "error: Authentication credentials are missing or invalid (khoá giả không hợp lệ)"
    exit 1
  fi
fi

scenario="${MOCK_SCENARIO:-ok_cach1}"
log_file="${MOCK_CALL_LOG:-/dev/null}"

if [ "$mode" = "archive" ]; then
  loai="co-ky"
  [ "$unsigned" = "1" ] && loai="khong-ky"
  echo "archive|$loai|$archive_path" >> "$log_file"

  if [ "$scenario" = "ca2_hong" ] && [ "$loai" = "co-ky" ]; then
    echo "error: Your team has no devices from which to generate a provisioning profile."
    echo "** ARCHIVE FAILED **"
    exit 1
  fi

  mkdir -p "$archive_path/Products/Applications/CloudBlue.app"
  cat > "$archive_path/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>ApplicationProperties</key>
  <dict>
    <key>CFBundleIdentifier</key>
    <string>vn.cloudblue.app</string>
  </dict>
</dict>
</plist>
PLIST
  echo "** ARCHIVE SUCCEEDED **"
  exit 0
fi

if [ "$mode" = "exportArchive" ]; then
  dest="export"
  if [ -n "$plist_path" ] && [ -f "$plist_path" ]; then
    if grep -q '<string>upload</string>' "$plist_path"; then
      dest="upload"
    fi
  fi
  echo "exportArchive|$dest|$archive_path" >> "$log_file"

  case "$scenario" in
    kiem_no_accounts)
      echo "error: exportArchive: No Accounts"
      echo "** EXPORT FAILED **"
      exit 1
      ;;
    kiem_invalid_archive)
      echo "error: exportArchive: invalid archive at path $archive_path"
      echo "** EXPORT FAILED **"
      exit 1
      ;;
    cach1_hong_cach2_dat)
      if [ "$dest" = "export" ] && printf '%s' "$archive_path" | grep -q 'khong-ky'; then
        echo "error: Your team has no devices from which to generate a provisioning profile."
        echo "** EXPORT FAILED **"
        exit 1
      fi
      ;;
    ca2_hong)
      echo "error: Your team has no devices from which to generate a provisioning profile."
      echo "** EXPORT FAILED **"
      exit 1
      ;;
  esac

  # Giả lập dòng nhật ký chứa tên thật, tên đội và e-mail để kiểm tra bộ lọc che
  echo 'exportArchive: Signing Identity: "Apple Distribution: NGUYEN VAN THU (ABCDE12345)"'
  echo 'exportArchive: Account chu.shop@example.com Team "NGUYEN VAN THU"'
  echo 'warning: signing teamName = "NGUYEN VAN THU"; name = "NGUYEN VAN THU";'

  mkdir -p "$export_path"
  if [ "$dest" = "export" ]; then
    stage="$export_path/_stage"
    mkdir -p "$stage/Payload/CloudBlue.app"
    cat > "$stage/Payload/CloudBlue.app/embedded.mobileprovision" <<'PROV'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Entitlements</key>
  <dict>
    <key>application-identifier</key>
    <string>ABCDE12345.vn.cloudblue.app</string>
    <key>get-task-allow</key>
    <false/>
  </dict>
</dict>
</plist>
PROV
    tao_ipa_gia "$stage" "$export_path/CloudBlue.ipa"
    rm -rf "$stage"
    echo "** EXPORT SUCCEEDED **"
  else
    echo "Upload succeeded for CloudBlue.ipa"
    echo "** EXPORT SUCCEEDED **"
  fi
  exit 0
fi

echo "xcodebuild giả: lệnh không được hỗ trợ" >&2
exit 1
EOF

chmod +x "$FAKE_BIN/plutil" "$FAKE_BIN/PlistBuddy" "$FAKE_BIN/codesign" "$FAKE_BIN/security" "$FAKE_BIN/xcodebuild"

export PATH="$FAKE_BIN:$PATH"
export PLISTBUDDY="$FAKE_BIN/PlistBuddy"

# Sinh khoá EC P-256 tạm lúc chạy (không lưu khoá mẫu trong kho mã)
KEY_PEM_FILE="$WORK_DIR/ec-p256.p8"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 2>/dev/null | tr -d '\r' > "$KEY_PEM_FILE"
KEY_RAW_MULTI="$(cat "$KEY_PEM_FILE")"
KEY_RAW_ONE_LINE="$(tr '\n' ' ' < "$KEY_PEM_FILE")"
KEY_B64="$(base64 < "$KEY_PEM_FILE" | tr -d '\r\n')"

# --- Mục 1: Thiếu biến môi trường → thoát 1, nêu đúng tên ---
t1_tmp="$WORK_DIR/t1"
mkdir -p "$t1_tmp"
set +e
t1_out=$(RUNNER_TEMP="$t1_tmp" APPLE_TEAM_ID="" ASC_KEY_ID="KEY123" ASC_ISSUER_ID="" ASC_KEY_P8="" ASC_KEY_P8_B64="" \
  bash "$TARGET_SCRIPT" len 2>&1)
t1_rc=$?
set -e
if [ "$t1_rc" -eq 1 ] \
   && printf '%s' "$t1_out" | grep -q 'APPLE_TEAM_ID' \
   && printf '%s' "$t1_out" | grep -q 'ASC_ISSUER_ID' \
   && printf '%s' "$t1_out" | grep -q 'ASC_KEY_P8'; then
  ghi_ket_qua 0 "(1) Thiếu biến → thoát 1 và liệt kê đúng tên biến thiếu"
else
  ghi_ket_qua 1 "(1) Thiếu biến → thoát 1 và liệt kê đúng tên biến thiếu" "rc=$t1_rc out=$t1_out"
fi

# --- Mục 2: Khoá raw nhiều dòng, 1 dòng, base64 đạt; khoá rác → thoát 1 ---
t2_ok=0
t2_err=""

for kieu in multi oneline b64; do
  sub_tmp="$WORK_DIR/t2-$kieu"
  mkdir -p "$sub_tmp"
  call_log="$sub_tmp/calls.log"
  set +e
  if [ "$kieu" = "multi" ]; then
    out=$(RUNNER_TEMP="$sub_tmp" MOCK_SCENARIO="ok_cach1" MOCK_CALL_LOG="$call_log" \
      APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
      ASC_KEY_P8="$KEY_RAW_MULTI" ASC_KEY_P8_B64="" BUILD_NO="42" \
      bash "$TARGET_SCRIPT" len 2>&1)
    rc=$?
  elif [ "$kieu" = "oneline" ]; then
    out=$(RUNNER_TEMP="$sub_tmp" MOCK_SCENARIO="ok_cach1" MOCK_CALL_LOG="$call_log" \
      APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
      ASC_KEY_P8="$KEY_RAW_ONE_LINE" ASC_KEY_P8_B64="" BUILD_NO="42" \
      bash "$TARGET_SCRIPT" len 2>&1)
    rc=$?
  else
    out=$(RUNNER_TEMP="$sub_tmp" MOCK_SCENARIO="ok_cach1" MOCK_CALL_LOG="$call_log" \
      APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
      ASC_KEY_P8="" ASC_KEY_P8_B64="$KEY_B64" BUILD_NO="42" \
      bash "$TARGET_SCRIPT" len 2>&1)
    rc=$?
  fi
  set -e
  if [ "$rc" -ne 0 ]; then
    t2_ok=1
    t2_err="kiểu $kieu thất bại (rc=$rc): $out"
    break
  fi
done

if [ "$t2_ok" -eq 0 ]; then
  sub_tmp="$WORK_DIR/t2-rac"
  mkdir -p "$sub_tmp"
  set +e
  out_rac=$(RUNNER_TEMP="$sub_tmp" MOCK_SCENARIO="ok_cach1" \
    APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
    ASC_KEY_P8="day-khong-phai-khoa-p8" ASC_KEY_P8_B64="" BUILD_NO="42" \
    bash "$TARGET_SCRIPT" len 2>&1)
  rc_rac=$?
  set -e
  if [ "$rc_rac" -ne 1 ]; then
    t2_ok=1
    t2_err="khoá rác không thoát 1 (rc=$rc_rac)"
  fi
fi
ghi_ket_qua "$t2_ok" "(2) Định dạng khoá .p8 (nhiều dòng, 1 dòng, base64 đạt; khoá rác thoát 1)" "$t2_err"

# --- Mục 3: Cách 1 đạt → không gọi cách 2, đúng 1 lần upload ---
t3_tmp="$WORK_DIR/t3"
mkdir -p "$t3_tmp"
t3_calls="$t3_tmp/calls.log"
t3_summary="$t3_tmp/summary.md"
set +e
t3_out=$(RUNNER_TEMP="$t3_tmp" GITHUB_STEP_SUMMARY="$t3_summary" MOCK_SCENARIO="ok_cach1" MOCK_CALL_LOG="$t3_calls" \
  APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
  ASC_KEY_P8="$KEY_RAW_MULTI" ASC_KEY_P8_B64="" BUILD_NO="77" \
  bash "$TARGET_SCRIPT" len 2>&1)
t3_rc=$?
set -e
c3_arc_khong=$(grep -c '^archive|khong-ky|' "$t3_calls" || true)
c3_arc_co=$(grep -c '^archive|co-ky|' "$t3_calls" || true)
c3_up=$(grep -c '^exportArchive|upload|' "$t3_calls" || true)
if [ "$t3_rc" -eq 0 ] \
   && [ "$c3_arc_khong" -eq 1 ] \
   && [ "$c3_arc_co" -eq 0 ] \
   && [ "$c3_up" -eq 1 ] \
   && printf '%s' "$t3_out" | grep -q 'Đã ký đúng cho App Store' \
   && grep -q 'số dựng 77' "$t3_summary"; then
  ghi_ket_qua 0 "(3) Cách 1 đạt → không gọi cách 2, upload đúng 1 lần"
else
  ghi_ket_qua 1 "(3) Cách 1 đạt → không gọi cách 2, upload đúng 1 lần" "rc=$t3_rc arc_khong=$c3_arc_khong arc_co=$c3_arc_co up=$c3_up"
fi

# --- Mục 4: Cách 1 hỏng vì no devices, cách 2 đạt → upload 1 lần ---
t4_tmp="$WORK_DIR/t4"
mkdir -p "$t4_tmp"
t4_calls="$t4_tmp/calls.log"
set +e
t4_out=$(RUNNER_TEMP="$t4_tmp" MOCK_SCENARIO="cach1_hong_cach2_dat" MOCK_CALL_LOG="$t4_calls" \
  APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
  ASC_KEY_P8="$KEY_RAW_MULTI" ASC_KEY_P8_B64="" BUILD_NO="78" \
  bash "$TARGET_SCRIPT" len 2>&1)
t4_rc=$?
set -e
c4_arc_khong=$(grep -c '^archive|khong-ky|' "$t4_calls" || true)
c4_arc_co=$(grep -c '^archive|co-ky|' "$t4_calls" || true)
c4_up=$(grep -c '^exportArchive|upload|.*co-ky' "$t4_calls" || true)
if [ "$t4_rc" -eq 0 ] && [ "$c4_arc_khong" -eq 1 ] && [ "$c4_arc_co" -eq 1 ] && [ "$c4_up" -eq 1 ]; then
  ghi_ket_qua 0 "(4) Cách 1 hỏng vì no devices, cách 2 đạt → upload 1 lần"
else
  ghi_ket_qua 1 "(4) Cách 1 hỏng vì no devices, cách 2 đạt → upload 1 lần" "rc=$t4_rc arc_khong=$c4_arc_khong arc_co=$c4_arc_co up=$c4_up"
fi

# --- Mục 5: Cả 2 hỏng → thoát 1, có câu giải thích « chưa có máy nào » ---
t5_tmp="$WORK_DIR/t5"
mkdir -p "$t5_tmp"
t5_calls="$t5_tmp/calls.log"
set +e
t5_out=$(RUNNER_TEMP="$t5_tmp" MOCK_SCENARIO="ca2_hong" MOCK_CALL_LOG="$t5_calls" \
  APPLE_TEAM_ID="ABCDE12345" ASC_KEY_ID="KEY1234567" ASC_ISSUER_ID="00000000-0000-0000-0000-000000000000" \
  ASC_KEY_P8="$KEY_RAW_MULTI" ASC_KEY_P8_B64="" BUILD_NO="79" \
  bash "$TARGET_SCRIPT" len 2>&1)
t5_rc=$?
set -e
if [ "$t5_rc" -eq 1 ] && printf '%s' "$t5_out" | grep -q 'chưa có máy nào'; then
  ghi_ket_qua 0 "(5) Cả 2 cách hỏng → thoát 1, in giải thích « chưa có máy nào »"
else
  ghi_ket_qua 1 "(5) Cả 2 cách hỏng → thoát 1, in giải thích « chưa có máy nào »" "rc=$t5_rc out=$t5_out"
fi

# --- Mục 6: Đầu ra KHÔNG lộ « NGUYEN VAN THU » và e-mail ---
if ! printf '%s' "$t3_out" | grep -q 'NGUYEN VAN THU' \
   && ! printf '%s' "$t3_out" | grep -q 'chu.shop@example.com' \
   && printf '%s' "$t3_out" | grep -q 'Apple Distribution: \*\*\*' \
   && printf '%s' "$t3_out" | grep -q '\*\*\*@\*\*\*'; then
  ghi_ket_qua 0 "(6) Bộ lọc che tên chủ tài khoản và e-mail trong đầu ra"
else
  ghi_ket_qua 1 "(6) Bộ lọc che tên chủ tài khoản và e-mail trong đầu ra" "out=$t3_out"
fi

# --- Mục 7: Sau khi chạy (đạt lẫn hỏng), thư mục khoá đã bị xoá ---
if [ ! -e "$t3_tmp/khoa" ] && [ ! -e "$t5_tmp/khoa" ]; then
  ghi_ket_qua 0 "(7) Thư mục khoá tạm bị xoá sau khi chạy"
else
  ghi_ket_qua 1 "(7) Thư mục khoá tạm bị xoá sau khi chạy" "tồn tại thư mục khoa"
fi

# --- Mục 8: Chế độ kiem: « No Accounts » → thoát 0; « invalid archive » → thoát 1 ---
t8_arc="$WORK_DIR/CloudBlue.xcarchive"
mkdir -p "$t8_arc/Products/Applications/CloudBlue.app"
cat > "$t8_arc/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>ApplicationProperties</key>
  <dict>
    <key>CFBundleIdentifier</key>
    <string>vn.cloudblue.app</string>
  </dict>
</dict>
</plist>
PLIST

t8_tmp="$WORK_DIR/t8"
mkdir -p "$t8_tmp"
set +e
t8a_out=$(RUNNER_TEMP="$t8_tmp" MOCK_SCENARIO="kiem_no_accounts" bash "$TARGET_SCRIPT" kiem "$t8_arc" 2>&1)
t8a_rc=$?
t8b_out=$(RUNNER_TEMP="$t8_tmp" MOCK_SCENARIO="kiem_invalid_archive" bash "$TARGET_SCRIPT" kiem "$t8_arc" 2>&1)
t8b_rc=$?
set -e
if [ "$t8a_rc" -eq 0 ] \
   && printf '%s' "$t8a_out" | grep -q 'Đạt: kho lưu trữ hợp lệ, chỉ còn thiếu chữ ký của Apple' \
   && [ "$t8b_rc" -eq 1 ]; then
  ghi_ket_qua 0 "(8) Chế độ kiem: No Accounts → thoát 0; invalid archive → thoát 1"
else
  ghi_ket_qua 1 "(8) Chế độ kiem: No Accounts → thoát 0; invalid archive → thoát 1" "a=$t8a_rc b=$t8b_rc"
fi

echo "Tổng kết: $PASS_COUNT PASS, $FAIL_COUNT FAIL"
[ "$FAIL_COUNT" -eq 0 ]

# CloudBlue iOS CI — Máy chủ giả lập, clip thử và kịch bản trợ giúp

> 02/01 · #166

Thư mục này chứa hạ tầng chạy thử tự động cho ứng dụng iOS CloudBlue (chạy trên máy ảo iOS của GitHub Actions và kiểm thử cục bộ):

- `mock/` — Chương trình Go `cbmock` (HTTPS + Supabase giả + Quên mật khẩu + WebSocket `/v2/stream` + WebRTC H.264 60 FPS + âm thanh Opus 48 kHz + chuyển màn dọc/ngang + điểm điều khiển `/__log`, `/__ctl`).
- `clip.h264` — Đoạn hình H.264 mẫu dọc 720×1280, 60 khung/giây, dài 4 giây (240 khung), không khung B, khung khoá mỗi 60 khung, có AUD và `repeat-headers=1`.
- `clip-ngang.h264` — Đoạn hình H.264 mẫu ngang 1280×720, 60 khung/giây, dài 4 giây (240 khung), cùng thông số H.264 với `clip.h264` (< 120 KB).
- `tone.ogg` — Đoạn âm thanh sin 440 Hz, 48 kHz, stereo, nén `libopus` 64k, khung 20 ms, dài 4 giây (< 60 KB) để kiểm tra âm thanh Opus (`AUDIO_INFO` 0x89 / `AUDIO` 0x8A / `AUDIO_CTL` 0x1D).
- `chung-chi.sh` — Sinh CA thử và chứng chỉ TLS cho `localhost` / `127.0.0.1` (30 ngày) lúc chạy CI; chứng chỉ không đưa vào kho mã.
- `chon-may.py` — Chọn máy ảo iOS có sẵn theo danh sách ưu tiên từ `xcrun simctl list devices available -j`.
- `do-cpu.sh` — Ghi nhận mức dùng CPU mỗi giây của tiến trình `com.apple.WebKit.*` và `CloudBlue` trên máy ảo.
- `len-testflight.sh` — Kịch bản dựng kho lưu trữ không ký, ký đám mây (cloud signing), kiểm tra `.ipa` và đẩy bản dựng lên TestFlight; hỗ trợ chế độ `kiem` để thử tới bước ký không cần khoá.
- `thu-len-testflight.sh` — Bài thử tự động cho `len-testflight.sh` bằng bộ công cụ giả lập (chạy được trên Linux và Git Bash).

## Lệnh tạo `clip.h264`, `clip-ngang.h264` và `tone.ogg`

Đặt biến `FONT` trỏ tới phông chữ hỗ trợ tiếng Việt (ví dụ `Arial Bold` trên Windows / macOS hoặc `DejaVuSans-Bold.ttf` trên Linux):

```bash
# Clip dọc 720×1280 @ 60 fps
ffmpeg -y \
  -f lavfi -i "color=c=#071226:s=720x1280:r=1:d=1" \
  -f lavfi -i "color=c=#7dd3fc:s=32x520:r=60:d=4" \
  -filter_complex "\
[0:v]format=rgb24,geq=r='7+16*(Y/H)':g='18+44*(Y/H)':b='38+105*(Y/H)',loop=240:1:0,fps=60,setpts=N/(60*TB)[bg];\
[bg][1:v]overlay=x='mod(n*12,720)':y=420:shortest=1,\
drawbox=x=40:y=1140:w=88:h=88:color=#FF0000:t=fill,\
drawbox=x=144:y=1140:w=88:h=88:color=#00FF00:t=fill,\
drawbox=x=248:y=1140:w=88:h=88:color=#0000FF:t=fill,\
drawtext=fontfile='${FONT}':text='CloudBlue · thử':fontcolor=white:fontsize=62:x=(w-text_w)/2:y=150,\
drawtext=fontfile='${FONT}':text='Frame %{eif\:n\:d\:3}  60 FPS':fontcolor=#8cc4ff:fontsize=44:x=(w-text_w)/2:y=250,\
format=yuv420p[out]" \
  -map "[out]" -frames:v 240 -r 60 \
  -c:v libx264 -profile:v high -level:v 4.1 -pix_fmt yuv420p -crf 23 \
  -x264-params "keyint=60:min-keyint=60:scenecut=0:bframes=0:aud=1:repeat-headers=1" \
  -f h264 ios-app/ci/clip.h264

# Clip ngang 1280×720 @ 60 fps
ffmpeg -y \
  -f lavfi -i "color=c=#071226:s=1280x720:r=1:d=1" \
  -f lavfi -i "color=c=#7dd3fc:s=32x340:r=60:d=4" \
  -filter_complex "\
[0:v]format=rgb24,geq=r='7+16*(Y/H)':g='18+44*(Y/H)':b='38+105*(Y/H)',loop=240:1:0,fps=60,setpts=N/(60*TB)[bg];\
[bg][1:v]overlay=x='mod(n*16,1280)':y=220:shortest=1,\
drawbox=x=40:y=600:w=72:h=72:color=#FF0000:t=fill,\
drawbox=x=128:y=600:w=72:h=72:color=#00FF00:t=fill,\
drawbox=x=216:y=600:w=72:h=72:color=#0000FF:t=fill,\
drawtext=fontfile='${FONT}':text='CloudBlue · ngang':fontcolor=white:fontsize=56:x=(w-text_w)/2:y=70,\
drawtext=fontfile='${FONT}':text='Frame %{eif\:n\:d\:3}  60 FPS  1280x720':fontcolor=#8cc4ff:fontsize=38:x=(w-text_w)/2:y=145,\
format=yuv420p[out]" \
  -map "[out]" -frames:v 240 -r 60 \
  -c:v libx264 -profile:v high -level:v 4.1 -pix_fmt yuv420p -crf 23 \
  -x264-params "keyint=60:min-keyint=60:scenecut=0:bframes=0:aud=1:repeat-headers=1" \
  -f h264 ios-app/ci/clip-ngang.h264

# Âm thanh sin 440 Hz, 48 kHz, stereo, Opus 64k, khung 20 ms, 4 giây
ffmpeg -y \
  -f lavfi -i "sine=frequency=440:sample_rate=48000:duration=4" \
  -ac 2 -ar 48000 -c:a libopus -b:a 64k -frame_duration 20 -application audio \
  ios-app/ci/tone.ogg
```

## Điều khiển và điểm thử của `cbmock`

- `/__ctl?clear=1` — Xoá nhật ký chạm/phím/lệnh và đưa trạng thái màn ngang `land` về `0`.
- `/__ctl?land=1` / `/__ctl?land=0` — Gửi gói `SIZE` (`0x83`) cho mọi phiên xem đang mở và chuyển ngay sang clip ngang/dọc từ khung khoá (cả WebSocket lẫn WebRTC); phiên mở mới tự theo trạng thái `land` hiện tại.
- `/__ctl?down=<giây>` — Ngắt mọi phiên và trả lỗi 503 trong `<giây>` để thử mất mạng.
- `/__log` — Trả nhật ký sự kiện chạm (`touch`), phím, lệnh, số phiên WS/RTC và số lần đăng nhập.
- Âm thanh: khi gói `HELLO` có `"audio":1` (không phải `mode:"ctl"`), `cbmock` gửi `AUDIO_INFO` (`0x89`) rồi bơm gói `AUDIO` (`0x8A`) mỗi 20 ms lặp vòng `tone.ogg`; gói `AUDIO_CTL` (`0x1D`, 1 byte `0`/`1`) tắt hoặc bật luồng tiếng.
- Quên mật khẩu giả: `/auth/v1/recover` (200 `{}`), `/auth/v1/verify` (trả phiên đăng nhập khi `token == "123456"`), `PUT /auth/v1/user` (trả đối tượng người dùng), `/api/pw-forgot`, `/rest/v1/rpc/pw_changed` và `/rest/v1/rpc/pw_forgot_note` (`{"ok":true}`).

## Chạy thử `cbmock`

```bash
bash ios-app/ci/chung-chi.sh /tmp/cb-certs
(cd ios-app/ci/mock && go build -o /tmp/cbmock .)
/tmp/cbmock \
  -addr 127.0.0.1:8443 \
  -cert /tmp/cb-certs/srv.pem \
  -key /tmp/cb-certs/srv.key \
  -site blueroblox-site \
  -clip ios-app/ci/clip.h264 \
  -tone ios-app/ci/tone.ogg \
  -log /tmp/cbmock.jsonl
```

## Đẩy lên TestFlight

### 4 secret cần khai báo trong GitHub Actions

Vào **Settings → Secrets and variables → Actions** của kho mã và tạo 4 secret:

- `APPLE_TEAM_ID` — Mã đội Apple Developer (10 ký tự).
- `ASC_KEY_ID` — Key ID của khoá App Store Connect API (quyền **Admin**).
- `ASC_ISSUER_ID` — Issuer ID của App Store Connect API.
- `ASC_KEY_P8` — Mở tệp `AuthKey_*.p8` bằng Notepad, chép hết toàn bộ nội dung (gồm cả dòng `-----BEGIN PRIVATE KEY-----` và `-----END PRIVATE KEY-----`) rồi dán trực tiếp (cũng hỗ trợ thay bằng `ASC_KEY_P8_B64` dạng base64).

### Cách chạy

Vào tab **Actions → ios-app → Run workflow**, bật tuỳ chọn `testflight=true` rồi bấm chạy. Khi bật `testflight=true`, các job `mock`, `sim`, `ipa`, `keep` tự bỏ qua để tiết kiệm thời gian chạy.

### Vì sao dựng `archive` không ký trước

Tài khoản Apple Developer mới chưa đăng ký thiết bị iPhone nào sẽ bị lỗi không tạo được hồ sơ *development* khi chạy `xcodebuild archive` có ký tự động. Vì vậy `len-testflight.sh` dựng `.xcarchive` không ký (`CODE_SIGNING_ALLOWED=NO`), sau đó dùng `xcodebuild -exportArchive` để Apple ký bằng chứng chỉ phân phối lưu trên đám mây (*cloud signing*) qua khoá App Store Connect API. Nếu cách 1 thất bại, kịch bản tự thử dự phòng bằng `archive` có ký tự động.

### Bảo mật nhật ký trên kho mã công khai

Toàn bộ đầu ra của `xcodebuild` được ghi vào thư mục tạm của runner, không in thẳng ra màn hình và không tải `.ipa` đã ký hay nhật ký lên artifact. Các dòng lỗi/trạng thái in ra đều đi qua bộ lọc che tên chủ tài khoản (`Apple Distribution: ***`), tên đội và địa chỉ e-mail; thư mục khoá `.p8` tạm luôn bị xoá ngay khi kết thúc.

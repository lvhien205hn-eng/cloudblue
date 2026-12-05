# Hướng dẫn Máy chủ Máy thật CloudBlue (`EMU=none` & `MAY_CHINH=1`)

Node CloudBlue **không giả lập** (`EMU=none`) chỉ phục vụ **điện thoại Android thật cắm USB** (BlueReal). Không tìm / cài / đụng bất kỳ giả lập nào (MuMu / LDPlayer / MEmu), không bán cloud phone ảo (`ANDROIDS=-`, `POOL_SIZE=0`).

---

## 1. Cài thử an toàn trên máy tính cá nhân (`MAY_CHINH=1`)

Chế độ `-MayChinh` luôn đi kèm `EMU=none` và giữ nguyên máy tính đang dùng hằng ngày.

1. Đảm bảo máy đã cài sẵn **Python 3.12 (64-bit)**.
2. Mở PowerShell bằng **Run as administrator**, chạy `setup.ps1` với `-MayChinh`:
   ```powershell
   Set-ExecutionPolicy -Scope Process Bypass -Force
   & C:\blue\setup.ps1 -Node win99 -PubHost phone99.cloudblue.vn -MayChinh
   ```
   - Tự tạo môi trường riêng `C:\blue\venv` (không chép Python sang `Program Files`).
   - Ghi sẵn `C:\blue\cloudphone.conf` với `EMU=none`, `ANDROIDS=-`, `POOL_SIZE=0`, `CAPTURE=scrcpy`, `REAL=1`, `MAY_CHINH=1`, `TU_CAP_NHAT=0`, `HOST_MUTE=0`, `UPNP=0`, `CLOCK_FIX=0`.
3. Dán `SUPABASE_SERVICE_KEY` vào `C:\blue\cloudphone.conf` (không gửi khoá cho ai) và nối Cloudflare Tunnel nếu cần truy cập từ xa.
4. Khởi chạy **không cần mở bảng điều khiển**:
   - Bật node: chạy `windows\chay-may-that.bat` (mở 3 cửa sổ thu nhỏ: `CB-MayThat-cpapi`, `CB-MayThat-cloudphoned`, `CB-MayThat-bluestream`).
   - Dừng node: chạy `windows\dung-may-that.bat` (chỉ tắt đúng 3 tiến trình của `C:\blue`, **không** tắt Python khác hay `adb`).

---

## 2. Cài máy chủ chuyên dụng bằng ISO (`-GiaLap none`)

Dùng cho máy chủ Windows riêng chỉ để cắm box phone / điện thoại thật (không cài giả lập):

1. Tạo ISO bằng `winpc\tao-iso.ps1`:
   ```powershell
   & .\winpc\tao-iso.ps1 -MayChu -GiaLap none -Iso "D:\Win10_22H2.iso"
   ```
   - File ISO tạo ra có tên mặc định **`CloudBlue-MayChu-MayThat.iso`**.
   - Không yêu cầu kéo thả bộ cài giả lập; `may-chu.conf` ghi `EMU=none`.
2. Cài Windows từ USB/ISO như bình thường. Script `may-chu-iso.ps1` tự động:
   - Bỏ qua cài giả lập (bước 3), bỏ qua tạo máy mẫu (bước 6), bỏ qua ẩn cửa sổ giả lập (bước 9), bỏ qua ngoại lệ Defender cho giả lập.
   - Chạy `setup.ps1 -KhongGiaLap` và chép `windows/maythat.py` về `C:\blue`.

---

## 3. Cắm điện thoại thật → tự nhận

1. Trên điện thoại Android: bật **Tùy chọn nhà phát triển** → bật **Gỡ lỗi USB (USB debugging)**.
2. Cắm cáp USB vào máy chủ → trên màn hình điện thoại bấm **Cho phép (Allow)** gỡ lỗi USB (tick *Luôn cho phép máy tính này*).
3. Kiểm tra nhanh tất cả máy đang cắm (không đụng giả lập):
   ```powershell
   C:\blue\venv\Scripts\python.exe C:\blue\maythat.py --chi-kiem
   ```
4. Sau ~30 giây, `cloudphoned` tự đọc `adb devices -l` (bỏ qua mọi thiết bị ảo) và gửi lên trang quản trị **Admin › 📱 Máy thật** để thêm vào kho và cho thuê.

---

## 4. Những gì KHÔNG thay đổi trên máy chính (`MAY_CHINH=1`)

Khi bật `-MayChinh` / `MAY_CHINH=1`, CloudBlue cam kết **KHÔNG**:
- Đổi DNS, múi giờ, đồng hồ Windows (`CLOCK_FIX=0`).
- Tắt Hyper-V / VBS / hypervisor / ảo hoá.
- Bật tự đăng nhập Windows (AutoAdminLogon), bỏ Windows Hello, hay tạo lối tắt Startup tự chạy.
- Tắt tiếng loa máy tính (`HOST_MUTE=0`).
- Chạy `baomat.py` (không dò MuMu, không tạo Job Object, không khoá clipboard, không dọn thư mục chia sẻ, không đặt luật tường lửa chặn mạng giả lập).
- Tự mở cổng modem qua UPnP (`UPNP=0`).
- Đổi gói nguồn điện, Windows Defender, Xbox Game DVR, Windows Update, hay registry `.NET` TLS.
- Tự kill tiến trình lạ đang nghe cổng (chỉ cảnh báo cổng bận).
- Tự kill `adb server` đang chạy của máy tính (chỉ dùng `ADB_LOCAL_TRANSPORT_MAX_PORT=5553` trong tiến trình CloudBlue).
- Tự cập nhật ghi đè code từ GitHub `main` (`TU_CAP_NHAT=0`).
- Chép Python của người dùng sang `C:\Program Files\Python312` (chỉ dùng venv riêng `C:\blue\venv`).
- Đụng bất kỳ giả lập nào đang cài sẵn trên máy (kể cả MuMu ở `D:\`).

---

## 5. Tự root máy mới (`AUTO_ROOT`)

Khi cắm điện thoại Samsung thật **S7 / S9 / S10** (`SM-G930`, `G935`, `G960`, `G965`, `G970`, `G973`, `G975`, `G977`) chưa root và máy đang ở trạng thái **🆕 Mới (`new`)** chưa có ảnh gốc, `cloudphoned` sẽ tự gọi **CloudBlue ROM Tool** ở chế độ chạy ngầm (`--auto-headless`) để root trước khi chuẩn bị máy cho thuê.

### 5.1 Phần máy chủ tự làm
- Chỉ chạy cho máy trong kho ở trạng thái `new`, chưa có đơn (`phone_id` trống), chưa có ảnh gốc và chưa có root/Magisk. Máy đã root (như S10 đã cài sẵn) hay đang ở `ready` / `rented` sẽ **không** bị tự root lại.
- Mỗi máy chủ chỉ tự root **1 máy tại một thời điểm** (có khoá toàn máy vì Odin nạp mọi thiết bị đang ở Download mode).
- Tự cập nhật tiến độ lên cột ghi chú (`note`) trong **Admin › 📱 Máy thật** và nhắn Telegram mỗi khi cần thao tác tay trên điện thoại.
- Khi có đủ điều kiện: tự tạo `AP_magisk` (và gói nhỏ nếu cùng bản ROM), nạp qua Odin, cài Magisk APK, tự cấp quyền root cho `com.android.shell`, rồi tự chạy tiếp bước **chuẩn bị máy** (chỉ giữ Chrome + CH Play, màn chính CloudBlue, ẩn biểu tượng Magisk, chụp ảnh gốc, đưa về ngủ đông).
- Nếu admin đổi trạng thái máy khỏi `new` (sang `off` / `ready`) giữa chừng → máy chủ tự gửi tín hiệu huỷ an toàn tới ROM Tool.
- ROM Tool dùng chung `adb` của máy chủ qua biến `CB_ADB`, tránh xung đột hai `adb server`.

### 5.2 Việc người vận hành bắt buộc phải làm trên điện thoại
1. **Gỡ hết tài khoản Google / Samsung trước khi mở khoá:** CloudBlue **KHÔNG** vượt hay lách FRP / KG. Nếu quên gỡ, máy sau khi xoá sẽ yêu cầu đăng nhập lại đúng tài khoản chủ máy.
2. **Chuẩn bị ROM gốc trong kho ROM:** Bộ ROM gốc Samsung (`BL`, `AP`, `CP`, `HOME_CSC`) đúng model và đời bootloader `>=` máy phải được tải và đặt sẵn vào thư mục kho ROM của ROM Tool (`kho-rom\<MODEL>\` hoặc thư mục trỏ bởi `ROM_REPO`).
3. **Kết nối Wi-Fi + bật Mở khoá OEM:** Trên điện thoại kết nối Wi-Fi, vào *Tuỳ chọn nhà phát triển* và bật **Mở khoá OEM (OEM unlocking)**.
4. **Mở khoá bootloader bằng phím cứng trên máy:** Thao tác này **XOÁ SẠCH toàn bộ dữ liệu trên máy và nhảy Knox 0x1 vĩnh viễn** — công cụ không tự làm thay bước này mà sẽ dừng chờ và nhắn Telegram nhắc bạn.
5. **Cài đặt ban đầu sau khi máy xoá xong:** Hoàn tất màn hình chào **có kết nối Wi-Fi** (để tránh Samsung VaultKeeper ẩn mục Mở khoá OEM), bật lại **Gỡ lỗi USB** và bấm **Cho phép** khi cắm lại PC — máy chủ sẽ tự chạy tiếp phần còn lại cho tới khi root xong.

> **Lưu ý Windows:** Odin được điều khiển qua giao diện nên phiên Windows chạy `cloudphoned` cần đang đăng nhập (chạy bằng `chay-may-that.bat` hoặc tác vụ đăng nhập là đủ).

### 5.3 Cấu hình trong `cloudphone.conf`
| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `AUTO_ROOT` | `1` (bật nếu `REAL_AUTO=1`) | Đặt `AUTO_ROOT=0` để tắt hẳn tính năng tự root máy mới. |
| `ROMTOOL_DIR` | Tự tìm `HOME\romtool` rồi `HOME\CloudBlue-ROM-Magisk-Tool` | Đường dẫn thư mục chứa `romtool.py`. Nếu không thấy ROM Tool, máy chủ chỉ báo 1 lần rồi chuẩn bị máy như cũ. |
| `ROM_REPO` | *(trống — dùng `kho-rom` mặc định của ROM Tool)* | Đường dẫn kho chứa ROM gốc Samsung (truyền `--repo`). |
| `AUTO_ROOT_WAIT_H` | `3` (giờ) | Thời gian tối đa chờ người thao tác trên điện thoại trước khi dừng lượt thử (thử lại sau tối thiểu 6 giờ nếu vẫn chưa xong). |

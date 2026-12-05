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

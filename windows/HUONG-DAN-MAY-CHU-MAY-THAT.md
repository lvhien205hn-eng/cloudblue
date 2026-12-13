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

---

## 6. Cài bằng ISO `CloudBlue-MayChu-MayThat.iso` (05/12)

ISO đóng sẵn cho máy chủ chuyên cắm điện thoại thật (`EMU=none`), đã tích hợp sẵn ROM Tool, kho ROM Samsung và driver Samsung USB.

### 6.1 Ghi USB bằng Rufus
1. Cắm USB dung lượng tối thiểu **16 GB** và mở **Rufus**.
2. Chọn tệp **`CloudBlue-MayChu-MayThat.iso`**.
3. Chọn hệ thống tệp **NTFS** (bắt buộc — vì trong ISO có tệp ảnh ROM lớn hơn 4 GB, FAT32 không ghi được; Rufus thường tự chọn NTFS).
4. Bấm **START** và chờ ghi xong.

### 6.2 Cài Windows và chờ tự cấu hình
1. Khởi động máy chủ từ USB vừa ghi, chọn ổ cài Windows.
2. Khi bộ cài hỏi tên máy, gõ số máy chủ (ví dụ **`61`** → hệ thống tự đặt `win61`, tên miền `phone61.cloudblue.vn` / `stream61.cloudblue.vn`).
3. Để máy tự cài đặt (có thể tự khởi động lại vài lần — không đóng cửa sổ PowerShell `may-chu-iso.ps1`):
   - Bỏ qua hoàn toàn giả lập (`EMU=none`).
   - Tự cài `setup.ps1` theo nhánh `BRANCH` trong `may-chu.conf` (tự quay về `main` nếu nhánh đã được gộp và xoá).
   - Tự chuyển gói **ROM Tool** sang `C:\blue\romtool`, tạo lối tắt **`CloudBlue ROM Tool`** trên Desktop và ghi `ROMTOOL_DIR` / `ROM_REPO` vào `C:\blue\cloudphone.conf`.
   - Tự cài **driver Samsung USB** bằng `pnputil /subdirs /install` (đánh dấu xong ở `C:\blue\logs\samsung-usb.done`).
   - Tự chép các khoá máy thật (`REAL_AUTO_READY`, `AUTO_ROOT`, `REAL_ROOT_APPS`) sang `C:\blue\cloudphone.conf` và bật dịch vụ.

### 6.3 Cắm điện thoại thật để tự nhận → tự root → tự lên kho
1. Trên từng điện thoại: vào *Tùy chọn nhà phát triển* → bật **Gỡ lỗi USB (USB debugging)** (và bật **Mở khoá OEM** + kết nối Wi-Fi nếu máy chưa root).
2. Cắm cáp USB vào máy chủ → bấm **Cho phép (Allow)** trên màn hình điện thoại (tick *Luôn cho phép máy tính này*).
3. Vòng đời tự động trên máy chủ:
   - Máy tự được thêm vào kho ở trạng thái **🆕 Mới (`new`)**.
   - Nếu mẫu máy hỗ trợ (S7/S9/S10) và chưa root → tự gọi ROM Tool để root (riêng bước **mở khoá bootloader** vẫn bắt buộc bấm phím cứng trên điện thoại; máy chủ sẽ nhắn Telegram nhắc).
   - Root xong → tự chuẩn bị máy (chỉ giữ Chrome + CH Play, đặt màn chính CloudBlue, khoá quyền root Magisk ở chế độ chỉ ADB, ẩn biểu tượng Magisk) → tự kiểm (`verify`).
   - Khi bật `REAL_AUTO_READY=1` và tự kiểm đạt (đủ root nếu mẫu máy hỗ trợ) → máy tự chuyển sang **✅ Sẵn sàng (`ready`)** và báo Telegram. Nếu chưa đạt, máy giữ trạng thái 🆕 và ghi rõ lý do ở cột ghi chú (`note`).

### 6.4 Công tắc bán máy thật trên web quản trị
- Vào **Admin › 📱 Máy thật**: dù máy đã ở trạng thái **✅ Sẵn sàng**, công tắc bán máy thật (`real_on`) trên web vẫn là chốt cuối cùng quyết định khách có thuê được hay không.

### 6.5 Các khoá cấu hình mới (05/12)
| Khoá | Nơi đặt | Mặc định | Ý nghĩa |
|---|---|---|---|
| `BRANCH` | `may-chu.conf` | `main` | Nhánh GitHub dùng khi cài từ ISO; `may-chu-iso.ps1` tự truyền `CB_REPO_RAW` cho `setup.ps1` và ghi `REPO_RAW` vào `cloudphone.conf` (tự quay về `main` nếu nhánh bị xoá). |
| `REPO_RAW` | `cloudphone.conf` | `.../cloudblue/main` | Nguồn raw theo nhánh cho `sua-tat-ca`, `cloudphoned`, `cpapi`, `panel`, `capnhat-ngu`, `bluestream`, `phonectl` (quay về `main` khi 404). |
| `REAL_AUTO_READY` | `cloudphone.conf` | `0` | Đặt `1` để máy thật 🆕 sau khi chuẩn bị + tự kiểm đạt (có root nếu hỗ trợ) tự chuyển sang ✅ Sẵn sàng. |
| `REAL_ROOT_APPS` | `cloudphone.conf` | `0` | Khách **mặc định được** dùng **Root theo app** (`rootcfg`) trên máy thật; chủ shop chặn / mở bằng công tắc trên web (mục 8.2). Đặt `1` = ép luôn cho phép trên máy chủ này, bỏ qua công tắc web. `0` không chặn gì. |
| `REAL_GUARD` | `cloudphone.conf` | `1` | Chống phá máy thuê (cbguard, mục 7). Đặt `0` để tắt hẳn trên máy chủ này. |
| `REAL_PERF_PCT` | `cloudphone.conf` | `85` | % hiệu năng tối đa khi web **chưa** đặt mức (50–100). Mức đặt trên web (mục 7.2) được ưu tiên. |

---

## 7. Chống phá máy thuê — cbguard (05/12)

Máy chủ tự cài một script chạy nền có quyền root lên từng điện thoại đã root: `/data/adb/service.d/cbguard.sh`, ghi nhật ký ở `/data/adb/cbguard.log`. Magisk tự chạy lại script này mỗi lần máy bật. Cứ 10 phút máy chủ kiểm lại một lần, kể cả máy đang có khách thuê (việc kiểm không làm gián đoạn khách). Nếu script thiếu, sai bản hoặc sai mức % thì máy chủ cài lại.

### 7.1 Script làm gì
- **Khách bấm TẮT NGUỒN** (từ menu nguồn, bảng thông báo, Cài đặt hay hẹn giờ tắt) → máy **tự khởi động lại** thay vì tắt. S10 khởi động lại qua recovery để không mất root.
  - Tắt vì **quá nóng** hoặc **hết pin** thì vẫn để máy tắt, để bảo vệ phần cứng.
- **Khởi động lại** từ trang Cloud Phone: khách làm được, nhưng tối đa **1 lần / 5 phút** (lần thứ hai báo lỗi 429). Admin không bị giới hạn.
- **CPU + GPU chỉ chạy tối đa X %** (mặc định 85%). Khi khách chưa bật 🔓 Root cho app nào thì Magisk chỉ cho ADB, nên khách không ép xung được. Khách đã tự bật root cho app (mặc định được phép, mục 8) thì có thể vượt giới hạn — xem rủi ro ở mục 8.3.
  - CPU: script đặt lại mức 30 giây một lần.
  - GPU: dịch vụ `epic` của Samsung cứ vài giây lại nhả khoá GPU, nên script đặt lại trong vòng 0,5 giây.
- **Script rất nhẹ**: đo trên S10 thật khoảng 1,4% một nhân (chưa tới 0,2% tổng CPU).
  - Việc canh tắt nguồn do một tiến trình con đảm nhận: nó dùng `resetprop -w` của Magisk để chờ, không tốn CPU khi chờ.
  - Vòng lặp chính ngủ bằng `read -t` trên fifo `/data/adb/cbguard.fifo` thay cho `sleep`.
  - Máy không có `resetprop` thì tự quay về cách hỏi liên tục.
- Khách tắt **Gỡ lỗi USB / Tuỳ chọn nhà phát triển** → script tự bật lại, để máy chủ không mất máy.
- Chặn **Khôi phục cài đặt gốc** trong Cài đặt (`no_factory_reset`).

### 7.2 Chỉnh % hiệu năng trên web
**Admin › 📱 Máy thật › ⚡ Hiệu năng tối đa (%)** → nhập số từ 50 đến 100 → bấm **Lưu**.
- `100` = không giới hạn; thấp nhất là `50`.
- Giá trị được lưu vào `settings.real_perf_pct` (bảng `settings` có sẵn, **không cần chạy SQL**).
- Máy chủ đọc lại mỗi phút. Khi thấy mức mới, máy chủ áp lại cbguard cho **mọi máy** ngay, kể cả máy đang thuê.
- Mức % áp theo từng bậc xung có sẵn của chip: chọn bậc cao nhất không vượt X %. Ví dụ S10 thật ở mức 85%:
  - CPU 1950 → 1586 MHz, 2314 → 1898 MHz, 2730 → 2236 MHz;
  - GPU 702 → 572 MHz.

### 7.3 Admin cần tắt hẳn 1 máy
Đặt máy sang **⛔ Tắt** trong Admin › 📱 Máy thật → máy chủ tự gỡ cbguard (và bỏ chặn khôi phục gốc). Sau đó tắt nguồn như bình thường.

Gỡ tay ngay (khi máy chủ chưa cập nhật bản mới), chạy trên máy chủ:
```
C:\blue\platform-tools\adb.exe -s <SERIAL> shell "su -c 'kill $(cat /data/adb/cbguard.pid) $(cat /data/adb/cbguard.wpid); rm -f /data/adb/service.d/cbguard.sh /data/adb/cbguard.pid /data/adb/cbguard.wpid /data/adb/cbguard.fifo; pm set-user-restriction no_factory_reset 0'"
```
Gỡ tay thì CPU/GPU vẫn giữ mức cũ cho tới lần khởi động lại sau. Gỡ bằng ⛔ Tắt thì máy chủ trả xung về gốc ngay.

---

## 8. Root cho Termux

### 8.1 Nút 1 chạm "⌨️ Root cho Termux (1 chạm)"
Trong bảng điều khiển Cloud Phone (trên web `play.html` và ứng dụng Android) › **🔓 Root**, nút **⌨️ Root cho Termux (1 chạm)** tự động làm trọn gói:
1. Nếu máy chưa có `com.termux`, tự tải và cài **Termux** chính chủ từ GitHub qua Kho app (`POST /store {"id":"termux"}`).
2. Giữ nguyên danh sách app đã cấp root trước đó, thêm `com.termux` cùng các gói mở rộng đã cài trên máy (`com.termux.api`, `com.termux.boot`, `com.termux.widget`).
3. Bật root và cấp quyền `su` (`POST /rootcfg {"on":true,"apps":[...]}`), rồi báo **✅ Termux đã có root — mở Termux gõ: su**.

Lối tắt: menu **Công cụ › ⌨️ Root Termux** (cả màn 1 máy lẫn màn Nhiều máy) mở hộp 🔓 Root rồi tự chạy nút trên.
- Máy thật (Magisk) bật SELinux Enforcing là bình thường. Hộp Root **không** hiện cảnh báo SELinux cho máy Magisk.
- Đã thử thật trên S10 (05/12):
  - Trước khi bật: Termux gọi `su` bị từ chối.
  - Sau khi bật: Termux gọi `su` được `uid=0(root)`.
  - App khác chưa được chọn vẫn bị từ chối.

### 8.2 Công tắc quản trị trên web
Trên **máy thật**, khách **mặc định được toàn quyền bật 🔓 Root** cho app (Root Termux, chọn app trong hộp 🔓 Root) — chủ shop chốt 05/12. Khi cần tạm chặn, chủ shop làm tập trung trên web, không cần sửa tệp cấu hình trên từng máy chủ:
- Vào **Admin › 📱 Máy thật** › bỏ chọn **🔓 Khách được bật root (🔓 Root / Root Termux) trên máy thật** → bấm **Lưu** → khách nhận HTTP 403 "chủ shop đang tạm chặn quyền root". Chọn lại + Lưu để mở.
- Giá trị lưu vào `settings.real_root_apps` (`"true"` / `"false"`). Chưa đặt = **cho phép**; chỉ `false` / `"false"` / `0` / `"off"` mới chặn. `cpapi` đọc và nhớ bộ đệm **60 giây** (lỗi mạng giữ nguyên giá trị cũ). Khoá `REAL_ROOT_APPS=1` trong `cloudphone.conf` ép luôn cho phép, bỏ qua công tắc web.
- **Admin luôn dùng được 🔓 Root** bất kể công tắc đang bật hay tắt.

### 8.3 Rủi ro bảo mật
- Khi khách có quyền root trong Termux (hoặc app khác), khách có thể chạy lệnh `su` để **tắt chống phá (`cbguard`)**, **ép xung CPU/GPU**, **tắt nguồn**, chỉnh hệ thống hoặc làm hỏng phần mềm máy thật.
- Chủ shop đã chọn cho khách toàn quyền bật root (mặc định bật). Để giảm rủi ro, máy chủ vẫn tự kiểm tra và cài lại `cbguard` mỗi **10 phút / lần** (kể cả máy đang thuê), và hết lượt thuê tự thu hồi root (mục 8.4). Thấy khách phá máy → bỏ chọn công tắc ở mục 8.2 để tạm chặn.

### 8.4 Tự thu hồi root khi hết lượt thuê
- Ngay khi đơn thuê kết thúc (hết hạn quá thời gian gia hạn hoặc bị huỷ), máy chủ chạy quy trình dọn máy (`cloudphoned.real_do_wipe` → `realphone.soft_wipe` + `prep`, và cả nhánh dự phòng `real_wipe` khi `REAL_AUTO=0`):
  - Gỡ Termux và mọi app khách đã cài.
  - Xoá toàn bộ quyền root của app trong Magisk (`DELETE FROM policies WHERE uid >= 10000`).
  - Khoá Magisk về lại chế độ chỉ ADB (`root_access=2`, `su_auto_response=1`).
  - Tự kiểm tra (`verify`): nếu còn sót quyền root app hoặc sai `root_access`, máy sẽ không tự chuyển sang ✅ Sẵn sàng mà giữ ở trạng thái bảo trì và báo admin.

### 8.5 Root toàn máy
Chế độ 1 chạm cho phép **mọi ứng dụng trên máy thật** (kể cả app khách cài thêm sau) dùng quyền `su` mà không cần chọn từng app hay bấm hộp thoại xác nhận Magisk.
- **Cách bật:**
  - Trên web (`play.html`) › menu **Công cụ › 🔓 Root toàn máy** (có cả ở màn Nhiều máy), hoặc trong hộp **🔓 Root** bật công tắc **Mọi app được dùng root (tự đồng ý, kể cả app cài sau)** rồi bấm **Lưu**.
  - Trên app Android › menu **Công cụ › 🔓 Root toàn máy**, hoặc bật công tắc trong màn **🔓 Root**.
  - Trên app PC › **Công cụ › thẻ Root** › bấm **🔓 Root toàn máy (1 chạm)** hoặc tick **Mọi app được dùng root (tự đồng ý)** rồi bấm **Lưu**.
  - Nút và công tắc chỉ hiện khi máy chủ trả khoá `all` trong `GET /rootcfg` (chỉ có với máy thật). Vẫn chịu kiểm soát của công tắc chặn root trên web (mục 8.2 — trả HTTP 403 khi chủ shop tạm chặn).
- **Tự thêm app mới (~30 giây):** khi bật, `cpapi` cấp policy `ALLOW` cho toàn bộ gói có `uid >= 10000` (trừ Magisk và CloudBlue Home), đặt `su_auto_response="2"` trong tệp preferences của app Magisk (`/data/user_de/0/com.topjohnwu.magisk/shared_prefs/com.topjohnwu.magisk_preferences.xml`, giữ nguyên chủ sở hữu, quyền `660`, nhãn SELinux rồi `am force-stop com.topjohnwu.magisk`), và ghi cờ vào `logs/real-rootall.json`. Mỗi vòng (~30 giây), `cloudphoned` quét các máy thật đang thuê có bật cờ và gọi `real_rootall_sync` để bổ sung policy `ALLOW` cho các app khách mới cài thêm — app mới cài xin root ngay trong 30 giây đầu có thể bị từ chối 1 lần, bấm lại sau ít giây là được. Lưu ý Magisk 31.1: daemon **từ chối im lặng** mọi app chưa có dòng `policies` (không hỏi app Magisk, khoá `su_auto_response` chỉ còn tác dụng với Magisk cũ) — nên chính policy `ALLOW` + vòng đồng bộ mới là thứ cấp root.
- **Hết thuê tự thu hồi:** khi kết thúc lượt thuê, quy trình dọn máy (`real_do_wipe` → `soft_wipe` / `_magisk_lockdown`, và cả `real_wipe` khi `REAL_AUTO=0`) tự động xoá toàn bộ policies (`uid >= 10000`), đặt lại `root_access=2`, `su_auto_response=1`, đặt `su_auto_response="1"` trong tệp preferences của Magisk (tự từ chối, bỏ tự đồng ý), và xoá cờ trong `logs/real-rootall.json`. Bước tự kiểm (`verify`) sẽ chặn đưa máy về ✅ Sẵn sàng nếu còn sót quyền root hoặc cấu hình tự đồng ý.
- **Rủi ro:** khi bật root toàn máy, **bất kỳ app nào** trên máy đều có thể lấy quyền root (`uid=0`), bao gồm tắt `cbguard`, vượt giới hạn % hiệu năng CPU/GPU, tắt nguồn hoặc sửa hệ thống. Chủ shop có thể tạm chặn toàn bộ quyền root máy thật bất cứ lúc nào bằng công tắc trên web ở mục 8.2.

---

## 9. Tích hợp LAN cho Box Phone Farm P30 (USB + OTG/LAN · 14/12d)

Dòng **Box Phone Farm P30 / P30v4 (USB + LAN / OTG)** hỗ trợ 2 chế độ: **USB trực tiếp** và **LAN / OTG Ethernet** (mỗi main điện thoại nhận IP nội bộ qua chip USB-LAN tích hợp trên mạch box và mở cổng ADB TCP `5555`). CloudBlue Máy Thật (`reallan.py` + `cloudphoned` + `cpapi` + `bluestream` + `bang-may-that` + `cai-may-that` + `cbguard 14.12d`) hỗ trợ đầy đủ cả hai chế độ và chuyển đổi liền mạch:

### 9.1 Cách hoạt động
- **Tự quét & tự nối Box P30 LAN:** mỗi 30 giây `cloudphoned` kiểm tra lại các máy đã biết / bảng ARP và mỗi 60 giây tự quét dải LAN cục bộ tìm cổng ADB `5555` đang mở rồi gọi `adb connect` (bỏ qua hoàn toàn mọi giả lập `127.0.0.1` / `emulator-*` / `ro.kernel.qemu=1`).
- **Không mất máy / không trùng máy khi đổi IP DHCP hoặc đổi USB ↔ LAN:** `reallan.py` đọc `ro.serialno` (dự phòng MAC `eth0` nếu ROM box trùng serial) để giữ **1 mã serial gốc duy nhất** trong kho `real_devices` và ánh xạ động sang `IP:5555` trong `logs/real-lan-map.json`. Khi Router cấp IP mới hoặc chuyển box từ USB sang LAN, khách đang thuê vẫn kết nối vào đúng máy đó.
- **Giữ cổng 5555 sau khi khởi động lại (`cbguard 14.12d`):** trên máy đã root Magisk, khi có giao diện `eth0`/`usb0` hoặc tệp cờ `/data/adb/cb_lan_adb`, `cbguard.sh` tự đặt `service.adb.tcp.port=5555` sau mỗi lần reboot; đồng thời `usb_fix` tự bỏ qua để **không** ngắt kết nối USB OTG Ethernet của Box P30.

### 9.2 Cách cài & sử dụng trên máy chủ Box P30
1. **Cập nhật máy chủ:** mở **Bảng Máy Thật** (`bang-may-that.pyw`) bấm **🔄 Cập nhật** (hoặc chạy `sua-tat-ca.py` / bấm Cập nhật máy chủ từ trang Admin).
2. **Nếu điện thoại trong Box P30 chưa mở sẵn cổng 5555:** để box ở chế độ **USB**, mở tab **🌐 Box P30 LAN** trong Bảng Máy Thật → bấm **⚡ Bật ADB LAN (5555) cho máy USB**.
3. **Chuyển sang LAN / OTG:** cắm dây mạng RJ45 từ Box P30 vào cùng Router/Switch với máy chủ → chuyển Box P30 sang chế độ **OTG / LAN** → bấm **🔍 Quét Box P30 LAN ngay** (hoặc để `cloudphoned` tự quét sau ≤ 60 giây).
4. **Cấu hình tuỳ chọn trong `cloudphone.conf`:**

| Khoá | Mặc định | Ý nghĩa |
|---|---|---|
| `REAL_LAN` | `1` | Bật/tắt tự quét & kết nối Box P30 LAN (`0` = tắt). |
| `REAL_LAN_SUBNETS` | *(trống — tự dò LAN)* | Dải IP cần quét, cách nhau bằng dấu phẩy (VD `192.168.1.0/24, 192.168.2.50-192.168.2.90`). |
| `REAL_LAN_HOSTS` | *(trống)* | Danh sách IP cố định ưu tiên nối nhanh (VD `192.168.1.101, 192.168.1.102:5556`). |
| `REAL_LAN_PORTS` | `5555` | Cổng ADB TCP cần quét (có thể nhiều cổng: `5555,5556`). |
| `REAL_LAN_SCAN_S` | `60` | Chu kỳ quét toàn dải LAN (giây). |
| `REAL_LAN_PREFER` | `0` | Đặt `1` để ưu tiên đường LAN nếu 1 máy nối song song cả USB và LAN. |


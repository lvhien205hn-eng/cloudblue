# BÁO CÁO TRIỂN KHAI — Dải vuốt chuyển máy (`app-3.21`)

- Worktree: `E:\cb-repo\cloudblue-vuotapp`
- Nhánh: `vuot-app` (tách từ `main` `9c9e94c`, không push / không mở PR)

## 1. File & hàm đã sửa / tạo mới

### A. App Android
1. `android-app/app/src/main/java/shop/blueroblox/app/MacroTool.java`
   - Thêm `String localBusy()`: trả `"rec"` / `"play"` / `"img"` (khi `!srvPlay`) / `"pick"` (gồm `pick` & `pickxy`), còn lại `""`.
   - Giữ nguyên `stopAll(boolean silent)` (`if (srvPlay && !silent)` không gửi `{"do":"stop"}` khi gọi im lặng).
2. `android-app/app/src/main/java/shop/blueroblox/app/ControlActivity.java`
   - Thêm imports: `Rect`, `Canvas`, `Paint`, `ArrayList`, `Collections`, `List`.
   - Trong `onCreate`: đọc `pref.getBoolean("swr_on", true)`; dựng dải `swr` rộng 30dp ở mép trái (`Gravity.START | Gravity.FILL_VERTICAL`, nền `rgb(6,10,28)` + viền phải mảnh, nút tròn `⇅` 24dp, nhãn `i/n` 10sp), gọi `setSystemGestureExclusionRects` bọc trong `Build.VERSION.SDK_INT >= 29` (200dp quanh nút `⇅` giữa dải); dựng `swrCard` (thẻ xem trước khi kéo) và `swrPill` (nhãn `"Tên · i/n"` 1,6s ở giữa mép trên).
   - Lớp cử chỉ `SwrTouch` (`OnTouchListener` luôn `return true`): kéo quá 8dp làm `screen` trượt theo trục Y với lực cản `swrDragOffset` (tối đa 40% chiều cao stage) + hiện thẻ máy kế/trước; ngưỡng chuyển ≥56dp hoặc ≥24dp kèm vận tốc ≥0,5dp/ms; thả chưa đủ ngưỡng trượt về trong 150ms (`swrSnapBack`); chạm nhẹ (<8dp, <250ms) mở bảng chọn nhanh (`switchPhone()`).
   - Hàm thuần & quản lý danh sách: `swrWrapIdx`, `swrShouldSwitchDp`, `swrDragOffset`, `swrCurIdx`, `swrSync` (chỉnh `leftMargin` 30dp/0 của `screen`, ẩn dải nếu `real`, `!swrOn`, hoặc `< 2` máy; vẫn giữ dải khi `full = true`), `swrShowPill`, `swrRefresh` (ĐT: `Api.phones()` lọc `active` + UUID + `!MainActivity.locked(p)`; PC: `Api.rpc("pc_my_vps", {})` lọc `active` + `online` + `remote != false` + `!lock`), `swrPoll` (tải lần đầu trong `frameShown()`, mỗi 60s khi đang `resumed`, và mỗi lần mở bảng chọn).
   - Chuyển máy tại chỗ: tách từ `switchPhone()` thành `goPhone(nid, name, dir)` + `doGoPhone(nid, name, dir)` + `swrStep(dir)`: hỏi xác nhận qua `Ui.confirm` nếu `macro.localBusy()` không rỗng; khoá 700ms; hiệu ứng trượt `screen` theo trục Y 150ms; cập nhật `getIntent().putExtra(pc ? "pc" : "id", nid).putExtra("name", name)`; gọi `load()` (qua `stopStream()` → `macro.stopAll(true)`, tuyệt đối không gửi `"stop"`); đặt lại `translationY = 0f`; hiện `swrPill` 1,6s.
   - Bảng chọn nhanh `switchPhone()`: dùng chung danh sách `swrRefresh`, hiện số thứ tự, tên, RAM (nếu ĐT), `⏱` thời hạn còn lại (`MainActivity.parseTime` / `MainActivity.left`), máy đang mở tô `Ui.PRIMARY`.
   - Công tắc bật/tắt `toggleSwr()` (`pref` khoá `swr_on`) thêm vào menu `⋯` (`tools()`) gần mục Xoay màn (ẩn với `real`).

### B. App PC
3. `pc-client/pcmacro.py`
   - Thêm `MacroController.local_busy()`: trả `"rec"` / `"play"` / `"img"` (khi `not self._srv_play`) / `"pick"`, còn lại `""`. Giữ nguyên `stop_all(silent=False)`.
4. `pc-client/bluepc.py`
   - Hằng số & hàm thuần cấp module: `SWR_W = 28`, `SWR_UUID_RE`, `swr_wrap_idx`, `swr_should_switch`, `swr_drag_offset`, `swr_phone_locked`, `swr_filter_phones`, `swr_filter_vps`, `swr_fmt_left`.
   - Thanh công cụ: thêm `("swr", "Dải chuyển máy")` vào `TOOLS` và `PC_TOOLS` (bỏ khỏi `REAL_TOOLS`); chỉnh `gap` linh hoạt trong `_tool_rects` để ở `H = 720` chiều cao mỗi nút vẫn ≥ 38px; vẽ biểu tượng `⇅` trong `_draw_bar`; bật/tắt `prefs()["swr_on"]` (mặc định `True`) trong `_tool`.
   - Bố cục `Viewer`: thêm `_sw()`, trừ `_sw()` và dịch phải trong `_video_rect`, `_fit_window`, cỡ cửa sổ lúc khởi tạo (`run`), và `_draw_overlay`; vẽ dải / thẻ kéo / bảng chọn nhanh / hộp xác nhận macro trong `_draw_swr`; đưa trạng thái dải (`swr_key`) vào `key` của `_draw`; dịch `y + drag_y` khi kéo và hoạt ảnh bật về 150ms.
   - Nhập liệu `_swr_input` (chạy đầu `_input` trước mọi xử lý gửi xuống máy): chặn toàn bộ sự kiện khi hộp xác nhận hoặc bảng chọn nhanh mở (Esc / bấm ra ngoài để đóng); chặn `KEYDOWN` và `KEYUP` của `Alt+PageUp` / `Alt+PageDown` trước cả nhánh PC và ĐT; kéo chuột trái trong dải (giữ bắt cả khi kéo ra ngoài dải), chạm nhẹ mở bảng chọn, lăn chuột trên dải (khoá 600ms) — không gửi bất kỳ sự kiện nào xuống máy cloud.
   - Danh sách máy nền: `_swr_refresh_bg` (ĐT: `auth.rest("cloud_phones?...&order=created_at.asc")` + `auth.rpc("cp_shared_with_me", {})`; VPS: `auth.rpc("pc_my_vps", {})["items"]`), `_swr_apply_filter`, tự tải khi kết nối lần đầu, mỗi 60s trong `_watch`, và khi mở bảng chọn.
   - Chuyển tại chỗ `_switch(pid, name, dir)` & `_do_switch(...)`: khoá 700ms; hỏi hộp xác nhận vẽ trên pygame nếu `macro.local_busy()`; dừng im lặng `macro.stop_all(silent=True)` (không gửi `"stop"`); nhả phím/chuột PC (`_pc_release`); đặt lại `pid`, `name`, `real=None`, `cp=None`, `err_x={}`, `fix_arm`/`fixing`/`auto_*`/`weak`/`stall`/`slow`, `frame=None`, `need_key=True`, `_reset_decoder()`, `gen += 1`, đóng `cli` cũ ở luồng nền, chạy `_connect_bg`; cửa sổ riêng đổi tiêu đề, cửa sổ đang dock giữ tiêu đề cũ và gửi `dock.send("pid", pid=..., name=...)`; hiện `"Tên · i/n"` 1,6s qua `_say`.
   - Dock (`DockPanel` & `Viewer._dock_sync`):
     - `DockPanel._msg` xử lý `k == "pid"`: cập nhật `s.pid`, `s.name`, nhãn `s.name_l`, gọi `_open_push()`, gọi `_sync_push()` nếu `self.sync`, gọi `app._dock_changed()`.
     - `DockPanel._open_push()` gửi `{"cmd": "open", "pids": [...]}` mỗi khi mở ô, đóng/rơi ô (`_drop`), nhận `hello`, hoặc nhận `pid`.
     - `Viewer._dock_sync` nhận `k == "open"` cập nhật `self.dock_open` và lọc lại `swr_list` (bỏ máy đang mở ở ô khác).
5. `pc-client/bluepc_en.py`
   - Thêm đầy đủ bản dịch tiếng Anh (`EXACT.update` + `TPL.extend`) cho mọi chuỗi tiếng Việt mới.

### C. Kiểm thử & CI
6. `.github/app-check/test_pc_swr.py` (mới): 26 kiểm tra không màn hình cho hàm thuần, `_video_rect`, chuột/lăn/bảng chọn trên dải không lọt client, `_switch` + macro 24/7 + macro cục bộ + khoá 700ms, `Alt+PageDown` trên PC VPS, `DockPanel._msg("pid")` + `open`/`sync`, lọc ĐT & VPS, vẽ `_draw_swr`, tiếng Anh.
7. `.github/app-check/test_android_swr.py` (mới): 25 kiểm tĩnh cho `MacroTool.java` và `ControlActivity.java`.
8. `.github/workflows/app-check.yml`: thêm bước chạy `test_pc_swr.py` và `test_android_swr.py` vào job `pc`.

---

## 2. Kết quả kiểm thử (Python 3.12.10)

### 2.1. `py_compile`
```text
python -X utf8 -m py_compile pc-client/bluepc.py pc-client/pcmacro.py pc-client/bluepc_en.py
exit=0
```

### 2.2. Các bộ test PC có sẵn (theo `.github/workflows/app-check.yml`)
- `test_pc_viewer.py`: **42/42 đạt** (`exit=0`)
- `test_pc_win.py`: **74/74 dat** (`exit=0`)
- `test_pc_switch.py`: **23/23 đạt** (`exit=0`)
- `test_pc_real.py`: **43/43 đạt** (`exit=0`)

### 2.3. `test_pc_swr.py`
```text
1. Hàm thuần (vòng tròn chỉ số · ngưỡng 56 / 24+0.5 · lực cản <= 40%)
  ✓ vòng tròn chỉ số tiến / lùi / rỗng
  ✓ ngưỡng 56px: vuốt lên (-56) = +1, vuốt xuống (+56) = -1; nhỏ chậm (-30, 200ms) = 0
  ✓ ngưỡng nhanh 24px + vận tốc >= 0.5 px/ms: (-24, 40ms)=+1, (+24, 48ms)=-1, (-23, 10ms)=0, (-24, 60ms)=0
  ✓ lực cản giữ dấu và không vượt 40% chiều cao khung hình
2. _video_rect chừa đúng 28px bên trái khi dải bật, 0px khi tắt / máy thật / < 2 máy
  ✓ dải bật: _sw() == 28, _video_rect chừa 28px bên trái (x=28, aw=W-BAR-28)
  ✓ dải tắt: _video_rect bắt đầu từ x < 28 (chừa 0px); máy thật / < 2 máy thì _sw() == 0
3. Chuột / lăn chuột trong dải KHÔNG gọi gửi chạm của client giả
  ✓ chuột kéo / chạm / lăn trong dải: client giả nhận 0 sự kiện chạm/cuộn
4. _switch KHÔNG gửi 'stop', tăng gen, đổi pid, giữ macro 24/7, hỏi khi macro cục bộ bận
  ✓ macro 24/7: local_busy() rỗng · _switch đổi pid + tăng gen + xoá frame + đóng cli cũ + KHÔNG gọi stop
  ✓ khoá chống bấm liên tục 700ms
  ✓ macro cục bộ đang ghi → local_busy() == 'rec'
  ✓ đang ghi cục bộ: hiện swr_confirm, chưa đổi pid
  ✓ xác nhận chuyển: đổi sang P1, tắt swr_confirm, vẫn KHÔNG gửi stop
5. Alt+PageDown / Alt+PageUp không gửi phím xuống client (cả ĐT và VPS PC)
  ✓ PC VPS: Alt+PageDown đổi sang VPS 2 và KHÔNG gửi KEYDOWN/KEYUP xuống client
6. DockPanel._msg('pid') cập nhật s.pid, tên, sync_push và gửi open
  ✓ DockPanel._msg('pid') đổi s1.pid → P2, đổi nhãn tên, đẩy open + sync mới, gọi _dock_changed
7. Lọc danh sách máy (khoá · không active · UUID · đang mở ở ô dock khác)
  ✓ lọc ĐT: giữ cur(P1) + hết hạn khoá(P2), bỏ khoá vĩnh viễn / khoá tương lai / expired / sai UUID / mở ở ô khác(P3)
  ✓ lọc VPS: giữ active+online+remote!=False+!lock (P1, P3), bỏ remote=False / offline / lock / expired
8. Thanh công cụ + vẽ dải + tiếng Anh
  ✓ TOOLS và PC_TOOLS có nút 'swr', REAL_TOOLS không có 'swr'
  ✓ _draw_swr vẽ dải + thẻ kéo + bảng chọn + hộp xác nhận không lỗi
  ✓ EN: Dải chuyển máy → Switch strip
  ✓ EN: Chuyển nhanh máy → Quick switch
  ✓ EN: Thả tay để chuyển máy → Release to switch
  ✓ EN: Kéo thêm để chuyển máy → Swipe further to switch
  ✓ EN: Đã bật dải vuốt chuyển máy (hiện khi có ≥  → Swipe switcher strip ON (shown with 2+ run
  ✓ EN: Đã tắt dải vuốt chuyển máy. → Swipe switcher strip OFF.
  ✓ EN: Đang mở Phone 2… → Opening Phone 2…
  ✓ EN: Chuyển máy sẽ dừng ghi thao tác. Vẫn chuyể → Switching phones will stop macro recording

26/26 đạt
exit=0
```

### 2.4. `test_android_swr.py`
```text
1. MacroTool.java — localBusy() và giữ nguyên stopAll
  ✓ MacroTool có hàm String localBusy()
  ✓ localBusy kiểm tra rec / play / img (!srvPlay) / pick
  ✓ stopAll giữ nguyên điều kiện if (srvPlay && !silent) (im lặng không gửi stop)
2. ControlActivity.java — dải vuốt, exclusion rects (API 29+), bố cục
  ✓ có import android.graphics.Rect
  ✓ có import android.graphics.Canvas
  ✓ có import android.graphics.Paint
  ✓ có import java.util.ArrayList
  ✓ có import java.util.Collections
  ✓ có import java.util.List
  ✓ có setSystemGestureExclusionRects bọc trong Build.VERSION.SDK_INT >= 29 (tối đa 200dp)
  ✓ Build.VERSION.SDK_INT >= 29 đứng ngay trước setSystemGestureExclusionRects
  ✓ dải swr rộng 30dp ở mép trái (Gravity.START), chỉnh leftMargin của screen
  ✓ ẩn dải khi máy thật (real), dưới 2 máy, hoặc pref swr_on = false
3. ControlActivity.java — cử chỉ, ngưỡng, khoá 700ms, nhãn 1,6s
  ✓ ngưỡng vuốt 56dp · vuốt nhanh 24dp + vận tốc 0,5dp/ms · lực cản 40%
  ✓ khoá chống bấm liên tục 700ms · nhãn 1,6s (1600ms) · làm mới 60s
  ✓ SwrTouch OnTouchListener luôn return true (không trả false lọt chạm)
4. ControlActivity.java — đường chuyển máy goPhone / doGoPhone
  ✓ có goPhone và doGoPhone tách riêng
  ✓ goPhone kiểm tra macro.localBusy() trước khi chuyển
  ✓ doGoPhone cập nhật Intent extra id mới (putExtra) + tên mới
  ✓ doGoPhone có hiệu ứng trượt screen theo trục Y + đặt lại translationY = 0f
  ✓ stopStream gọi macro.stopAll(true) (im lặng)
  ✓ TUYỆT ĐỐI không gửi "stop" trong toàn bộ đường chuyển máy
5. Danh sách máy (ĐT + VPS) và cân bằng ngoặc cơ bản
  ✓ ĐT dùng Api.phones() lọc active + !MainActivity.locked(p); PC dùng pc_my_vps
  ✓ ControlActivity.java cân bằng ngoặc nhọn { }
  ✓ MacroTool.java cân bằng ngoặc nhọn { }

25/25 đạt
exit=0
```

---

## 3. Những chỗ chưa kiểm được tại máy cục bộ
- **Biên dịch Android (`gradle assembleWebDebug assemblePlayDebug` / `javac`)**: máy cục bộ không cài Android SDK và JDK (`javac` không tồn tại). Đã rà soát thủ công toàn bộ import, kiểu dữ liệu, chữ ký hàm trong `Ui`, `MainActivity`, `Api`, `MacroTool`, `StreamView`, guard `Build.VERSION.SDK_INT >= 29`, cân bằng ngoặc và chạy kiểm tĩnh `test_android_swr.py` (25/25 đạt). Cần chạy job `android` trên GitHub Actions (nhánh `app-next`) để xác nhận biên dịch APK/AAB thật.
- **Tương tác đồ hoạ trực tiếp (pygame thật, Win32 dock nhiều ô thật, cảm ứng Android 10+ exclusion rects trên thiết bị thật)**: mới kiểm bằng giả lập không màn hình (`test_pc_swr.py` + các bộ test PC sẵn có).
- **Chưa đụng**: `blueroblox-site/`, SQL, máy chủ.

# -*- coding: utf-8 -*-
# cb-gen: 2027010301 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# sua-may-that.py — KÊNH CẬP NHẬT RIÊNG CHO CLOUD THẬT (EMU=none · tách biệt 100% khỏi Cloud Phone).
#   1. Cập nhật bản sửa từ GitHub (kiểm kỹ trước khi thay, giữ bản cũ *.truoc-2111a):
#        02/01r3 — 🧹 #170/#171 máy có game cấm ADB: xoá sạch dấu ADB còn lại trong bộ nhớ (persist.adb.tcp.port, persist.sys.usb.config, development_settings_enabled) bằng resetprop -n, giữ nguyên trên đĩa để khởi động lại vẫn nối được cổng 5555 (cbguard 02.01r1); tắt phần giấu sâu qua settings.data.real_adb_off.sach = 0.
#        02/01r2 — 🧬 #167 tự bỏ hồ sơ CloneTab rỗng chắc chắn sau khi gỡ app, lúc mở Clone tab và mỗi 10 phút (không xoá hồ sơ còn app / dữ liệu / tài khoản / đang mở) + hỗ trợ « Xoá hết bản clone » (realclone 02.01v3).
#        02/01r1 — 🧾 #165 mở CPU‑Z / app kiểm tra máy thì CloudBlue Home hiện khung nổi « RAM thật + RAM ảo = tổng » (không sửa số app đó đọc): máy chủ cấp sẵn 2 quyền cho CloudBlue Home khi cài / nâng, 6 giờ kiểm lại 1 lần.
#        01/01r7 — 🏠 #164 máy khách đang thuê: không có ai đang xem thì nâng CloudBlue Home ngay; đang xem + đứng ở màn hình chính mới hoãn, tối đa 1 giờ (trước 6 giờ).
#        01/01r6 — 🏠 #164 điện thoại thật tự nâng CloudBlue Home khi máy chủ có bản mới (so mã tệp APK trên máy với máy chủ): màn hình chính có khung tổng RAM = RAM thật + RAM ảo.
#                 Máy trong kho nâng ngay; máy khách đang thuê chỉ nâng lúc không đứng ở màn hình chính (chờ tối đa 6 giờ), không đụng app / game. REAL_HOME_UP=0 tắt.
#        01/01r4 — 🧹 #159 nén RAM sâu hơn khi không ai chạm máy (≥ 15 giây, cbguard 01.01r4): xả Buffers, page-cluster 0, tắt hình nền động Samsung khi màn chính là CloudBlue Home, xem nhanh mỗi 10 giây.
#                 RAM ảo thêm 4 GB (6 GB thật + 6 GB ảo), settings.data.real_ram.swap_gb = 0..8, 0 = tắt.
#        01/01r3 — 🧹 #152–#157 giữ RAM trống trên S9 / S9+ (cbguard 01.01r3, tiến trình riêng --ram): tắt app rác Samsung / nhà mạng chạy ngầm (ghi sổ, bật lại được),
#                 đóng app hệ thống nặng nằm nền (giữ đủ ngưỡng app nền, không đụng app khách cài), lúc không chơi game thì xả hồ đệm hình (ION pool) + nén RAM nguội vào zram;
#                 gỡ cbguard tự bật lại đủ gói đã tắt (restore_lite); tắt từ xa: settings.data.real_ram = {"mode":0} · REAL_RAM=0 tắt hẳn.
#        01/01r2 — 🎮 #151 tiếp: bo ROM MOD S9+ có dịch vụ cb_guard cứ 5 giây bật lại Gỡ lỗi USB → lúc máy đang tắt ADB cho game thì tạm dừng dịch vụ đó,
#                 thôi tắt thì cho chạy lại; vẫn giữ « Mở khoá OEM » (cbguard 01.01r2).
#        01/01r1 — 🎮 #151 GAME BÁO « THIẾT BỊ ĐANG BẬT ADB » CHƠI ĐƯỢC: máy có game cấm ADB (S Eternity) → tắt thật Gỡ lỗi USB trên máy, máy chủ điều khiển qua 1 tiến trình adbd riêng ở cổng 5555
#                 (cbguard 01.01r1). Mất LAN / máy chủ không nối lại được / khởi động lại → tự về như cũ. Thêm game, tắt khẩn từ xa: settings.data.real_adb_off. REAL_ADB_OFF=0 tắt hẳn.
#        31/12r4 — 📵 #144 ĐIỆN THOẠI RIÊNG KHÔNG TỰ THÀNH MÁY CHO THUÊ: cắm máy có SIM hoặc đang đặt khoá màn hình vào máy chủ → chỉ hiện ở « Máy đang cắm », không tự thêm kho, không tự chuẩn bị; muốn cho thuê thì bấm ➕ Thêm trong admin.
#        31/12r3 — 🎮 Kho game: máy đang ở màn ngang vẫn báo đúng lý do (tự vuốt nhẹ 1 lần để đọc câu CH Play nằm dưới mép màn); mở app không còn làm máy tự lật sang màn ngang (#143).
#        31/12r2 — 🎮 Kho game: nhận đúng chữ trên nút CH Play kể cả khi Google viết dấu rời → máy khách chỉ có 1 thiết bị / chưa đăng nhập Google được báo đúng việc cần làm; Hành Tinh Bé ghi rõ cần Galaxy S10 trở lên (#143).
#        31/12r1 — 🎮 #142 KHO APP MÁY THẬT CÓ NHÓM GAME: mở đúng bản Việt Nam trên CH Play, đọc CH Play trả lời gì và nói rõ lý do (nhà phát hành loại dòng máy / quốc gia tài khoản / chưa đăng nhập).
#        30/12r4 — 🗗 #133 MỞ 3 TAB CÙNG 1 GAME KHÔNG CÒN TAB NÀO ĐỨNG HÌNH: Android 10 chỉ cho app trên cùng của mỗi ngăn (stack) chạy; lúc máy bận, cách thu nhỏ dự
#                 phòng dời tab vào ngăn của tab nhỏ có sẵn → 2 tab chung 1 ngăn, thay nhau đứng. Nay mỗi tab 1 ngăn riêng, xếp tab xong tự kiểm lại, 10 phút 1 lần tự
#                 tách tab đang chung ngăn từ trước (không khởi động lại game). REAL_WIN_TACH=0 tắt phần tự tách. · Vòng canh app trên máy tự hết hạn sau ~12 phút +
#                 dọn vòng cũ (mỗi lần cập nhật để lại 1 vòng chạy mãi, tốn CPU của máy). · 📦 Tải tệp .apk lên máy thật cài được (trước chỉ .apks / .xapk).
#        30/12r3 — 📦 #132 MÁY THẬT NHẬN ĐƯỢC cbkeep v5: bản v5 mã hoá dài 33.444 ký tự, quá mức Windows nhận (32.767) → máy chủ không gửi được, máy giữ mãi bản cũ.
#                 Nay kịch bản dài tự chia khúc ngắn rồi ghép trong máy, đủ byte mới thay bản cũ.
#        30/12r2 — 🔕 #132 HỘP GOOGLE PLAY KHÔNG CÒN TỰ HIỆN KHI KHÁCH KHÔNG MỞ GAME (cbkeep v5): Android bật ngầm tiến trình của app để chạy việc nền / nhận tin, lúc đó
#                 mức ưu tiên y như app đang mở; app tự tắt thì cbkeep tưởng khách đang chơi bị văng rồi mở app lên đè màn. Nay xem thêm trạng thái tiến trình (procState): chỉ app
#                 khách ĐANG THẤY trên màn mới được mở lại. Áp dụng cả cloud phone nhiều tab.
#        30/12r1 — 🔁 #131/#132 APP KHÔNG CÒN TỰ BẬT LÊN SAU KHI KHÁCH ĐÓNG (cbkeep v4): Samsung Android 10 ghi sự kiện « app chết » thêm 1 ô, cbkeep v1–v3 đọc
#                 nhầm nên app nào chết ngầm cũng bị coi là đang mở rồi bật lên đè màn khách; « Đóng tất cả » 5 app thì 4 app tự mở lại. Nay đọc đúng ô oomAdj, nhớ mọi app
#                 vừa đóng; game tự thoát sau hộp « Tải ứng dụng này xuống từ Play » (Petit Planet…) không bị mở lại 3 lần. App đang mở bị văng thật vẫn tự mở lại.
#                 Lệnh mở trang CH Play chỉ đích danh CH Play (máy có TapTap không còn hỏi « Mở bằng »).
#        29/12r2 — 🧬 #129 bản clone nhẹ hơn (realclone.py 29.12v2): không cài app phụ của Samsung vào bản clone → 36 còn 14 tiến trình.
#        29/12r1 — 🧬 #129 CLONE TAB CHẠY ĐƯỢC TRÊN MÁY THẬT (realclone.py): bo Samsung đã mở khoá bị Knox chặn khởi động hồ sơ « Công việc » nên bấm bản
#                 clone chỉ hiện « đang khởi động » mãi. Nay tạo hồ sơ loại khác (Knox không chặn, tự chạy lại sau khi máy khởi động), tối đa 3 bản / máy, không kéo
#                 theo app shop đã tắt; cloudphoned 10 phút 1 lần tự chữa máy có bản clone kiểu cũ (chưa có dữ liệu → làm lại, có dữ liệu → giữ nguyên + bật).
#                 « Bỏ clone » xoá luôn hồ sơ trống. REAL_CLONE=0 tắt phần tự chữa.
#        27/12r1 — 📦 #86 CẮM BOX MỚI LÀ CÓ BÁO: real-box-auto có trạng thái từng box (boxes: usb/lan, đã mở LAN x/y, ô khe sống) → web + Telegram báo « Box 2: thấy 17 bo qua USB … bấm ĐÚP nút nguồn Box 2 » cả khi box khác đang chạy LAN; bo mới cắm đăng info ngay (không chờ 15 phút); bo ✅ ở USB không có mạng tự 🛠 ngừng bán, có mạng tự ✅ lại (REAL_NET_HOLD=0 tắt).
#        26/12r1 — 🔋 #71 PIN LUÔN ĐẦY cho bo Box không pin (cbguard 26.12r1 + real_daemon tự ghim 100 % / đầy / cắm sạc, tự ghim lại sau khởi động lại; REAL_BAT_FULL=0 tắt, =2 ghim mọi máy) — bo mới cắm không còn kẹt « chờ pin ».
#        23/12r2 — ◫ #14 CHIA ĐÔI MÀN HÌNH cho máy thật (real_api /win do=split: 2 app trên cùng thành 2 nửa kín màn; chọn 2 app khác nhau; app không thu nhỏ được thì báo đúng tên app + trả màn như cũ) + câu « chưa bật được cửa sổ nhỏ » của máy thật nay giống cloud phone (bấm ⚡ Khởi động lại máy — không còn chỉ vào Tuỳ chọn nhà phát triển đã khoá ở 23/12r1). Cùng 23/12h của cloud phone.
#        23/12r1 — 🔒 #19 KHOÁ CÁC TRANG CÀI ĐẶT LÀM MẤT KẾT NỐI (cbguard 23.12r1): tắt điểm vào Ethernet / USB trong Cài đặt, canh logcat SettingsActivity đóng ngay Cài đặt khi khách mở trang Ethernet / USB / Tuỳ chọn nhà phát triển / Đặt lại (+ thông báo CloudBlue), tự bật lại Ethernet khi bị tắt (eth_disabled=0 / nháy eth0 / khởi động lại khi Mở khoá OEM bật, giãn 6 giờ). REAL_PAGE_LOCK=0 để tắt (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE).
#        22/12r9 — 🧹 nhiều bảng CloudBlue cùng mở → vẫn tắt bản nhận đơn mồ côi, giữ bản do bảng quản + báo. Cùng 22/12k của cloud phone.
#        22/12r8 — 🧹 dọn bản nhận đơn thừa chạy được trên máy chủ quá tải (lọc WQL python + hỏi riêng từng cha, gộp kiểm đang tạo máy,
#                 chờ 120 giây + thử lại 1 lần). Cùng 22/12j của cloud phone.
#        22/12r7 — 🧹 dọn bản nhận đơn (cloudphoned) thừa: > 1 bản → tắt bản thừa, giữ bản do bảng CloudBlue quản (không quản bản nào →
#                 giữ bản mới nhất; ≥ 2 bảng → chỉ báo); đang tạo máy → lượt sau dọn. Cùng 22/12i của cloud phone.
#        22/12r6 — 🩺 máy chủ quá tải báo oan « 0 bản » + có thể bật thêm 1 bản dịch vụ: PowerShell quá giờ / lỗi = « không đếm được »
#                 (không báo 0 bản, không bật thêm bản, không mở lại bảng). Cùng 22/12h của cloud phone.
#        22/12r5 — 🔁 #2 APP / GAME VĂNG TỰ MỞ LẠI KỸ HƠN (cbkeep v2): sập lần 2 trong ~1 phút → Android hiện hộp « … đã dừng » và GIỮ
#                 tiến trình (không có am_proc_died) → bản cũ không mở lại. Nay chờ 3 giây rồi dừng gói + mở lại; sửa so PID / user của
#                 am_crash. Tối đa 3 lần / 10 phút, khách tự đóng không mở, ANR không đụng. Cùng 22/12g của cloud phone.
#        22/12r4 — 📶 #6 4G/5G KẸT Ở 180 kbps: app kẹt giải mã vì sóng chập chờn (hàng chờ trạm không dồn, không mất gói đáng kể) bị coi là nghẽn
#                 nặng → hạ ½ mỗi giây báo + ghìm trần 180 kbps 120 giây + nhớ mức thấp (đo S25U 4G: hình 352x624 · 12 khung/giây). Nay xin khung
#                 khoá ngay + hạ nhẹ 20 %, không ghìm / không nhớ / không đổi cỡ; kẹt ≥ 3 lần / 30 giây hoặc liền > 6 giây mới hạ như cũ. Cùng 22/12e của cloud phone.
#        22/12r3 — 📶 #6 4G/5G: real_stream cùng nội dung 22/12c của cloud phone (4G/5G đi UDP mà tăng cần đổi cỡ → tăng bitrate tại chỗ,
#                 15 giây sau bật lại bộ nén 1 lần · UDP sập ở mức < 1200 kbps thì không ghìm trần).
#        22/12r2 — 📶 #6 4G/5G ping cao: real_stream cùng nội dung 22/12b của cloud phone (trần UDP 4G/5G 8000 mọi mức nét — máy thật
#                 Nét 2K trước 20000 · không leo khi trễ dồn · nhớ sức tải · quên mức cũ khi UDP sập · nhãn khung đều nhịp).
#        22/12r1 — 📶 #1 nhãn thời gian khung hình đúng nhịp 33,3 ms (real_stream, cùng nội dung 22/12a của cloud phone)
#                 · 🔁 #2 cbkeep tự mở lại game đang mở bị văng (Magisk service.d, cài/gỡ cùng cbguard) · cpapi bỏ am kill-all mở clone.
#        21/12r10 — ⚡ #53: nhận bo không pin cả khi bo báo pin 30 °C như thật (dựa vào không có màn hình) → mọi bo trong Box đều có trần chống sụt nguồn · 🎮 #54: hết khựng khi đi trong game — khung khoá 300 KB mỗi 1–5 giây thưa ra 30 giây, xin tại chỗ (không bật lại bộ nén), nhỏ lại · Cân bằng 4200 kbps
#        21/12r9 — ⚡ #52 #53: bo trong Box không pin bị sụt nguồn khi vào game nặng rồi tự khởi động lại → cbguard 21.12r9 trần CPU/GPU 60 % cho bo không pin, tự hạ thêm khi nhân báo sụt áp · bộ nén hình hết phát vượt mức làm nghẽn mạng khách · nhịp quét 60 Hz cho cả máy đang thuê (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        21/12r8 — 🌐 #48 + #49: tự lấy & cập nhật WebView + Chrome cho máy thật (realphone/realweb.py, REALWEB_VER 21.12v1) chữa game chạy web đứng / đen màn do WebView 81 hết bộ nhớ 32-bit · thử 1 bo trước rồi tối đa 4 bo, dừng + báo khi 2 bo thử hỏng · không đụng máy khách đang xem / đang mở app · act web · selftest deep thêm mục webview (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE).
#        21/12r7 — 🛰 #46 + 🙈 #45a + 🔧 #45c: realphone/vnrelay.py nối thẳng LAN tới trạm nhà cùng modem (kiểm chứng chỉ tên miền, RELAY_* giữ IP công khai) · ẩn app nhà máy bị CH Play cập nhật base.apk (firstInstallTime 2008/2009) · bảo trì riêng Máy thật (real_maint) · tự kiểm thêm net/apps_clean/home (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE).
#        21/12r6 — 🔁 #39 #41 cb_adbwd 21.12v3: bo đã root bị che init.svc.adbd=stopped (15/12d) nên bản trước bỏ qua, không thăm dò; nay dựa vào tiến trình adbd thật.
#        21/12r5 — 🔁 #39 #41 adbd kẹt cứng trong nhân (kill -9 không chết) khi Box rời USB: cb_adbwd 21.12v2 ghi chẩn đoán /proc và bật adbd dự phòng cổng 5556 + chuyển hướng iptables 5555→5556 trên eth0, tự gỡ khi eth0 mất IP hoặc 5555 sống lại (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        21/12r4 — 🔁 #39 bo Samsung trong Box chuyển USB → LAN bị treo adbd (mở cổng 5555 nhưng không bắt tay): tự cài script canh nền (realadbwd.py) thăm dò 127.0.0.1:5555 và chạy ctl.restart adbd khi treo 2 lần liên tiếp (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        17/12r16 — 🔄 #245/#247/#253/#256/#258 Tự làm mới CH Play 3 lượt (+2 phút / +1 giờ / +6 giờ) sau khi admin tick Đã đăng ký mã GSF (máy rảnh chạy job rgfix, máy đang thuê chạy kèm rblock và bỏ qua khi khách đang mở CH Play) · real_api gsfclean hỗ trợ force=true khi admin xác nhận · UI admin thêm nút 🌐 Đăng ký, cột Tự làm mới, nút ✅ Đánh dấu tất cả đã đăng ký
#        17/12r15 — 🔑 #245/#247/#241 Máy thật giữ mã GSF qua mỗi lượt thuê (không pm clear GSF) + app đọc GSF vn.cloudblue.gsfid tự tải/tự cài (khớp sha256) + báo info.gsf · gfix không cài PIF · 🛡 tắt gỡ lỗi không dây, khoá Shizuku/LADB/aShell/Brevent/droidrun, lọc trợ năng (real_block.scan_sec)
#        21/12r3 — 🔎 #35 nghe chưa đủ 9 phút 30 giây thì không kết luận hỏng dây Box (bo mất mạng lâu ~9 phút mới xin IP lại 1 lần) (realnet.py, CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        21/12r2 — 🔎 #35 Box P30 về LAN mà 0 bo lên: máy chủ tự nghe gói xin IP rồi báo hỏng ở dây Box hay ở modem (realnet.py, CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        21/12r1 — 🖐 #392 #34 bo trong Box không có tấm nền → Android đói nhịp quét → chạm trễ 0,3–1 giây: tự cài nhịp 60 Hz (realvsync.py) cho máy rảnh, thử 1 bo trước rồi mới làm cả Box, hỏng thì tự gỡ (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE)
#        20/12r7 — 📶 #9 mất sóng thoáng qua thì không ghìm (real_stream, cùng nội dung 20/12g)
#        20/12r6 — 📶 #9 soát lại 4G/5G (real_stream, cùng nội dung 20/12f)
#        20/12r5 — 📶 #9 sóng 4G/5G rớt gói theo đợt → hết tụt dần về đáy (real_stream, cùng nội dung 20/12e)
#        20/12r4 — 📶 #9 4G/5G mất gói không trễ dồn → hạ theo lượng hình thật tới nơi (real_stream, cùng nội dung 20/12d)
#        20/12r3 — 📶 #9 sóng 4G/5G sập sâu rồi khoẻ lại → hình về nét nhanh (real_stream, cùng nội dung 20/12c của cloud phone)
#        20/12r2 — 📶 #9 4G/5G hết bị bóp oan (real_stream, cùng nội dung 20/12b của cloud phone): cần đủ gói mới tính mất gói, rớt do sóng thì trả mức lại, nhớ sức tải, leo êm · iPhone tính như 4G/5G
#        20/12r1 — 🙈 máy thật chỉ hiện CH Play + Chrome: ẩn cả app Samsung cài kèm (Excel, OneDrive, Samsung Pay…), Cài đặt, Files, SAI, Magisk · khách bật root ở Công cụ › 🔓 Root
#        19/12r9 — 📶 bỏ phần chỉnh 4G/5G của 19/12r8, đường truyền về đúng như 19/12r7 (real_stream) · đường trung chuyển chỉ h1
#        19/12r8 — 📶 đường 4G/5G về bản ổn 14/12b cho khách 4G/5G + iPhone (real_stream) · Wi-Fi giữ nguyên
#        19/12r7 — 🔓 #399 hết « Custom binary blocked by OEM Lock »: cbguard không đặt lệnh cấm khôi phục gốc trên ROM gốc Samsung nữa (Android thấy lệnh đó là tự tắt
#                 « Mở khoá OEM » → khởi động lại là máy chết), gỡ lệnh cũ, chặn khởi động lại khi « Mở khoá OEM » đang tắt (máy thật; KHÔNG đụng cloud phone).
#        19/12r5 — ⚡ #390 máy trong Box không có pin nên báo pin −20 °C giả, Samsung bóp CPU còn 65 % → điều khiển trễ: cbguard tự gỡ ghìm (chỉ khi pin báo số giả + CPU < 75 °C)
#        19/12r4 — 🏷 #388 tên máy S9 hết trùng « 7ece » · bảng máy chủ ghi rõ máy chỉ cài / chưa lên web + nút ⬆ Đưa lên web
#        19/12r3 — ☀ #386 đang có người xem máy thật thì không tự tắt màn / cho ngủ; màn lỡ tắt thì tự bật lại
#        19/12r2 — 🔁 #385 box cắm từ máy chủ khác sang: tự nhận về kho, tự chuẩn bị (không có khách, máy chủ cũ không thấy ≥ 3 phút)
#        19/12r1 — 🖐 #383 Máy thật S9+ hết trễ điều khiển (cú chạm gửi đúng 1080x2216 như scrcpy 2.4) · #381 tự sửa lỗi lúc chuẩn bị, hết báo oan game.gos + FHD+ mặc định · #384 tự báo khoá ADB công khai để bo cài ở máy khác cắm sang nhận ngay
#        17/12r14 — 🎯 Hiệu chỉnh số khe Box P30 theo box thật (bỏ xếp khe DFS · bảng real-usb-calib.json + suy luận hub · dò khe bằng đèn real-box-locate & real-box-calib)
#        17/12r13 — 📍 #235 Số khe Box P30 lấy theo vị trí cổng USB thật (reallan USB topo + real_daemon nền + API/nút đặt lại tên theo khe thật)
#        17/12r12 — 🔧 #234 sửa chữ: box P30 chỉ có nút nguồn — bấm ĐÚP nhanh = đổi USB/LAN
#        17/12r11 — ⚡ #220/#230/#232/#233 Box P30 máy thật: luồng nhanh 2s (_box_fast_loop) mở ADB LAN 5555 ngay khi box sang USB + ưu tiên máy đang thuê + báo ✅ tức thì + kích _real_loop khi về LAN · báo "mất cả box" (_box_lost_all) · real_api _box_text_fix sửa chữ "nút nguồn/OTG" · admin banner mode="none" & bảng Kiểm box dùng dữ liệu sống RL_AUTO
#        17/12r9 — 🔧 #226/#227/#220 Máy thật tự sửa box (mở LAN hàng loạt 24 bo khi box USB + ghi logs/real-box-auto.json + báo Telegram chuyển trạng thái) · chặn dòng ảo ip:port · GET admin/real-box-auto · tách phantom trong real-box-check · bố cục subtab Máy thật + Tự kiểm số máy + Hướng dẫn
#        17/12r7 — 🔁 module dùng chung (reallan/realtools/real_block/realphone) bật lại cả cloudphoned + cpapi · real_daemon mở sẵn ADB LAN 5555 qua USB nhanh hơn (tối đa 4 bo/lượt, thử lại 60s khi lỗi, mở cho cả bo đang thuê khi mất LAN về USB-PC)
#        17/12r6 — 🛡 chống máy chủ máy thật bị bản Cloud Phone đè (đồng bộ sua-tat-ca.py có chuyển kênh · kiểm sau cài cpapi.py · real_daemon tự kiểm cpapi lúc khởi động tối đa 1 lần/giờ) + gợi ý cứu box P30 khi mất cả COM CH340 nhưng đã từng thấy máy
#        17/12r5 — #219 gợi ý cứu Box P30 bằng chế độ USB/OTG
#        17/12r4 — ⛔ #214 CHẶN APP CẤM TỨC THÌ + KHỞI ĐỘNG LẠI AN TOÀN CHO BO CHỈ CÓ LAN (KHÔNG ĐỤNG CLOUD PHONE): (1) realphone/real_block.py: parse_top_pkg (Android 10/12/14), guard_decide, diff_new_pkgs, block_pkg_now (force-stop + Home + pm suspend --dialogMessage dự phòng) · (2) realphone/real_daemon.py: luồng nhẹ real_block_guard (1 phiên adb shell lặp ~2s đọc app trên cùng + ~20s so pm list -3, dừng khi root/wipe/reboot hoặc tắt/bỏ chọn) + chẩn đoán real_lan_persist_diag ghi info.adb_persist lúc mới cắm · (3) realphone/real_api.py + windows/reallan.py + windows/realtools.py: trước reboot máy LAN thử setprop persist.adb.tcp.port 5555 + ghi info.adb_persist, sau reboot lặp adb connect mỗi 5s, quá hạn báo rút/cắm lại bo (Box X · khe N), đặt maint nếu không có khách thuê và giữ nguyên status + info.need_replug=true nếu đang thuê. · (4) #216/#217: bo Box P30 chỉ mở ADB LAN tạm (service.adb.tcp.port, persist trống) → tắt nguồn là mất LAN tới khi cắm USB: daemon tự đặt persist.adb.tcp.port 1 lần + đọc lại; bo chưa giữ được cổng thì nút Khởi động lại chỉ LÀM MỚI (đóng app, giữ dữ liệu, không tắt nguồn), admin ép mới tắt nguồn thật.
#        17/12r3 — 🎮 #212 TƯƠNG THÍCH GAME YÊU CẦU ROM CHỨNG NHẬN GOOGLE TRÊN MÁY THẬT (KHÔNG ĐỤNG CLOUD PHONE): (1) windows/realtools.py: real_cert_state(sh) chỉ đọc đánh giá chứng nhận ROM (ok/no/unk theo spoofed_rom, fingerprint, release-keys, verifiedbootstate) + REAL_GAME_COMPAT_DEFAULT / real_game_compat_list · (2) realphone/real_daemon.py: định kỳ ≥ 6 giờ và lúc máy mới cắm gộp cert vào real_devices.info.cert (merge giữ nguyên khoá khác, tôn trọng cửa sổ yên / máy đang thuê) · (3) realphone/real_api.py: trả cert + top_pkg (khi ?top=1) trên info máy thật · (4) index.html [máy thật]: huy hiệu ROM chứng nhận / chưa chứng nhận + ô sửa danh sách game settings.data.real_game_compat · (5) play.html (chỉ nhánh máy thật): nhắc 1 lần / máy / app qua localStorage khi mở game cần chứng nhận trên máy cert != ok (không chặn khách).
#        17/12r1 — 📱 MÁY THẬT CHẶN APP · KIỂM BOX · SAI APK · SELFTEST · PROBE GAME (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE): (1) realphone/real_block.py: chặn 3 nhóm shop/social/gamble + extra/allow + Private DNS, chặn 2 lớp (API cài + quét định kỳ 60s), giữ nguyên KEEP_VISIBLE/NEVER_TOUCH · (2) reallan.py + bang-may-that.pyw + real_daemon/real_api: kiểm từng khe Box P30 (ok/missing/usb_only/unauthorized/offline/no_net + cách sửa tiếng Việt), admin/real-box-check, act blink · (3) realphone.py: cài sẵn Files by Google + SAI-4.5.apk (SHA-256 ghim từ Aefyr/SAI) · (4) real_api/realtools/real_stream: admin/real-selftest, sửa display {res:"reset"}, rootall qua REAL_ACTS, thông báo Knox clone rõ ràng, sửa serve_ctl_link cập nhật last_rx + HELLO os · (5) admin/real-probe, admin/real-sh (regex whitelist chỉ đọc), mở rộng deep_anti_cheat_diag (khả năng root + cơ chế đổi model ROM box)
#        15/12r2 — ⚡ #193 AUTO-CLICK 24/7 CHẠY NGẦM & FULL CHỨC NĂNG MÁY THẬT NHƯ CLOUD PHONE (KHÔNG ĐỤNG CLOUD PHONE): (1) real_api.py: _real_adb_target() có dự phòng LAN IP từ real_devices.info + tự nối lại ADB LAN khi rớt · _macro_wake_real() giữ stayon true + mở khoá màn định kỳ 45s & đánh dấu bận macro (REAL_BUSY_F) chống real_daemon cho ngủ khi thoát app · _macro_screen_wh() ưu tiên dumpsys window displays (nhanh, chuẩn Samsung 1080x2220/1440x3040, không lỗi SIGPIPE/FLAG_SECURE) + cache 4s · _macro_input() tự thử lại qua su -c nếu chặn INJECT_EVENTS · _macro_grab_raw() dự phòng screencap -p/Pillow cho Canh hình 24/7 · _macro_alive() hỗ trợ cả Admin ?rd= · /display đổi FPS nóng không đè wm size & bỏ sb_patch với admin_direct · /rotate áp wm user-rotation · /gps dùng cmd appops set · /clone mở fw.max_users khi có root · push_obb đẩy thẳng không qua docker · (2) real_daemon.py: ghi stream_url=BASE khi giao/gia hạn máy thật & không cho máy đang chạy macro ngủ · (3) sua-may-that.py: sửa state_begin() nhận bàn giao PID từ sua-tat-ca.py (os.getppid) để win93 hết kẹt ở 15/12f · (4) play.html (web-3.70) & index.html: sửa lỗi apiAt ngoài scope khiến Auto-Click web rơi về chạy cục bộ, mở Tăng FPS 30/60 + Clone tab + nút Root/Proxy thẻ máy thật (giữ nguyên 100% Cloud Phone)
#        15/12f — 🛡 #190 HOÀN THIỆN CHỐNG GAME CHẶN MÁY THẬT & CỨU TỰ ĐỘNG XOÁ TÀI KHOẢN AOSP 12L (KHÔNG ĐỤNG CLOUD PHONE): (1) bluestream.py: máy thật ARM64 KHÔNG gọi sec_plan() đẩy tệp x86_64 /data/local/tmp/cb-su-* (tránh game anti-cheat quét thấy *su* trong /data/local/tmp) · (2) realphone.py (GUARD_VER 15.12f): dọn sạch /data/local/tmp/cb-su-* / scrcpy-server.jar / ws_scrcpy.pid & thư mục anti-cheat /sdcard · Android 10+ tắt cờ cũ install_non_market_apps=0 & bật package_verifier_enable=1 (giữ appops REQUEST_INSTALL_PACKAGES cho Chrome/Files) · hỗ trợ TrickyStore + keybox.xml vượt Keystore2 ErrorCode(-1000) · sửa _remove_accounts_ui() ưu tiên chọn đúng email trước 'google' + loại trừ mục Autofill 'Dịch vụ tự động điền' ở đầu màn hình AOSP 12L + stayon true cho Box P30 LAN · (3) cloudphoned.py: bump wipe_ver 15.12f tự cứu mọi máy kẹt Cần reset về ✅ Sẵn sàng
#        15/12e — 🛡 #190 TỰ NẠP LẠI realphone TRONG cpapi + BẢO VỆ ADB LAN 5555 KHI VÁ MAGISK + CHẨN ĐOÁN SÂU BOX P30 (KHÔNG ĐỤNG CLOUD PHONE): (1) realtools._load_realphone(): kiểm mtime tự importlib.reload(realphone) tránh cpapi giữ bản cũ trong RAM · (2) realphone.patch_boot_with_magisk(): cài sẵn /data/adb/cb_lan_adb & /data/adb/service.d/cb_lan_boot.sh + cb_integrity.sh trước khi reboot để máy Box P30 thuần LAN không mất cổng 5555 ở lần boot Magisk đầu tiên · (3) deep_anti_cheat_diag() đọc thêm rom_files / spdbg / settingpatch
#        15/12d — 🛡 #190 KHẮC PHỤC TOÀN DIỆN MÁY THẬT & CHỐNG GAME CHẶN (KHÔNG ĐỤNG CLOUD PHONE): (1) realphone.py (GUARD_VER 15.12d): phát hiện chính xác ROM Box P30 giả model/platform/fingerprint (đọc đủ ro.product.board + ro.hardware + ro.bootloader + phát hiện lệch platform vs board như MT6789V/CD trên exynos9810 & fingerprint ghép giả Android 12/UP2A) · thêm game_anticheat_hardening_cmds() & harden_game_anticheat() dọn thư mục kích hoạt anti-cheat trên /sdcard (TWRP/Magisk/LSPosed/Frida/LuckyPatcher/GameGuardian), tắt adb_wifi_enabled & mock_location, che thêm sys.usb.state/config/init.svc.adbd & ROM tuỳ biến (lineage/cm/crdroid/...) bằng resetprop -n · đưa các gói hệ thống Google tự đẩy (safetycore/verifier/contactkeys/mainline) vào NEVER_TOUCH để hết kẹt Cần reset · thêm deep_anti_cheat_diag() chẩn đoán sâu ROM/anti-cheat/tài khoản · (2) cloudphoned.py & realtools.py: bảo vệ máy chưa root chạy thuần LAN không tự reboot khi làm trắng (tránh đóng cổng 5555) · không chạy adb tcpip 5555 trên máy đang có khách thuê · bump wipe_ver 15.12d tự cứu máy kẹt Cần reset · (3) cpapi.py: thêm endpoint chỉ đọc /cpapi/admin/real-diag & mở /clog chỉ admin cho máy thật
#        15/12c — 🌐 #188/#189 SỬA TRIỆT ĐỂ MÁY THẬT BOX P30 LAN KHÔNG KẾT NỐI ĐƯỢC KHI RÚT USB (KHÔNG ĐỤNG CLOUD PHONE): (1) bluestream.py: sửa lỗi NameError biến HOME không tồn tại (dùng B thay HOME) trong resolve_real_lan_target() & _wake_real_admin_bg() làm mọi máy thật Box P30 LAN (đã nhận eth0 + ADB 5555) đều thất bại khi mở trên web/app với thông báo 'mất kết nối cáp USB' · thêm dự phòng đọc lan_ip từ real_devices.info & tự đọc lại map LAN/USB khi đổi IP trong _first_video/_reserial · (2) play.html (web-3.69): Admin mở điều khiển trực tiếp máy thật trong kho (?rd=<id>) đọc qua RPC admin_real_state thay vì SELECT trực tiếp bảng real_devices bị lỗi 403
#        15/12b — 🌐 #186/#187 CÔ LẬP BOX P30 LAN KHỎI MÁY CHỦ CLOUD PHONE (SỬA DỨT ĐIỂM UNAUTHORIZED & KHÔNG KẾT NỐI ĐƯỢC — KHÔNG ĐỤNG CLOUD PHONE): (1) reallan.lan_cfg() & cloudphoned._real_lan_enabled(): chỉ tự bật quét Box P30 LAN trên máy chủ Máy Thật (EMU=none, không phải MAY_CHINH), mặc định TẮT trên máy chủ CloudPhone (EMU=mumu/ld/memu) chung LAN 192.168.1.0/24 để không tranh chấp cổng ADB 5555 với win93 & không tạo hàng loạt unauthorized · (2) reallan.disconnect_lan_targets(): tự động gỡ các kết nối ADB LAN IP:port thừa trên máy chủ CloudPhone (tuyệt đối không đụng 127.0.0.1/emulator/USB) · (3) reallan.diagnose_box_p30() & cpapi admin/real-lan: chặn quét nhầm trên máy chủ CloudPhone + phân biệt rõ unauthorized vs offline thay vì báo sai 'máy online: 0 · kiểm tra dây LAN' · (4) index.html (Admin › 📱 Máy thật): ưu tiên chọn đúng máy chủ Máy Thật (EMU=none / có kho real_devices như win93) thay vì Server 17 (win38 CloudPhone), ẩn các dòng unauthorized LAN rác từ máy chủ CloudPhone trong bảng Máy đang cắm
#        15/12a — 📱 #184 SỬA TRIỆT ĐỂ MÁY THẬT LIỆT CẢM ỨNG LẶP LẠI & VĂNG GAME (KHÔNG ĐỤNG CLOUD PHONE): (1) bluestream.real_touch_screen(): giữ nguyên kích thước màn hình gốc của máy thật (KHÔNG cắt & ~7 như 1080x2220 → 2216 trên Exynos 9810 S9/Note9 làm scrcpy-server 2.4 bỏ hết cú chạm và rơi xuống input lặp vô hạn) · tắt dfix (dumpsys activity sau mọi cú chạm) & _gfx_watch (screencap 35MB) trên máy thật · phát hiện chết scrcpy control tức thì ở _reader + retry nhanh 0.8–6s + lọc gói MOVE mồ côi từ kênh UDP in_fast & chống ngón dính · giãn restart_video tối thiểu 8s cho máy thật tránh EGL_CONTEXT_LOST · (2) realphone.game_stability_cmds() & optimize_game_stability() + cbguard 15.12a: tắt Android 12+ Phantom Process Killer (max_phantom_processes=2147483647), Cached Apps Freezer, Adaptive Battery, App Standby, Doze, Samsung GOS, whitelist Doze/RUN_ANY_IN_BACKGROUND cho app khách · giãn hide_root_apps trong cbguard từ 30s → 5 phút · (3) cloudphoned & realphone cho máy ĐANG THUÊ: lock_home(go_home=False) không bấm Home đá văng game + 1 lệnh đọc nhẹ (10 phút/lần), mute(rented=True) chế độ nhẹ (15 phút/lần), checklist 10 phút/lần, bỏ qua auto_tcpip trên máy đang có khách thuê & tự áp chống văng game 15.12a một lần · (4) play.html (web-3.68): máy thật tự nhả ngón kẹt khi lostpointercapture / blur / visibilitychange & dọn pointer mồ côi >15s
#        14/12o — 📱 #179–#183 ÉP ROOT MÁY THẬT CHẠY THẬT (ADB ROOT VÁ BOOT / RECOVERY / CHẨN ĐOÁN BOX P30) · SỬA LỖI KHÔNG VÀO ĐƯỢC GAME (ZYGISK-ASSISTANT + PLAYINTEGRITYFORK + XOÁ CACHE DROIDGUARD) · ADMIN MÁY THẬT TÌM KHÁCH/EMAIL ĐỦ TÍNH NĂNG NHƯ CLOUD PHONE (KHÔNG ĐỤNG CLOUD PHONE): (1) #179/#182 cpapi /root & /rootcfg máy thật không còn chỉ báo lỗi su -c id mà tự gọi real_root_force_now (nhận su/adbd uid=0/su 0, tự reboot recovery nếu có Magisk, tự thử adb root + tải Magisk.apk vá trực tiếp phân vùng boot/recovery có backup, hoặc xếp hàng ép root sang cloudphoned) · cloudphoned.real_do_root thử adb root vá boot trước ROM Tool và dừng nhanh sau 35s với chẩn đoán phần cứng thật (/proc/cmdline, exynos9810/9820, model giả Box P30) thay vì treo 3 giờ ở 0/5 · play.html thêm nút 🔓 Ép cài Root Magisk ngay cho riêng máy thật · (2) #181 Ẩn root & vượt xác minh game (Realm of Legends…): cb_integrity 14.12o + cb_integrity_late.sh che thêm vbmeta.digest, build.fingerprint/description, QEMU/emulator, cài Zygisk-Assistant song song PlayIntegrityFork (spoofVendingFinger=1), xoá cache DroidGuard GMS (dg.db/app_dg_cache), đồng bộ TrickyStore target.txt, phát hiện ROM Box P30 giả model · (3) #180 Admin › 📱 Máy thật thêm ô tìm tên khách / email / tên máy / serial + lọc trạng thái cho cả Kho máy, Máy khách đang chạy & Lịch sử, hiện email + mở hồ sơ khách, nút Khoá/Mở khoá/Ban chủ máy/Ép Root/Ẩn root hàng loạt như Cloud Phone — giữ nguyên 100% phần Cloud Phone (#183)
#        14/12n — 📱 #171–#178 ADMIN ĐIỀU KHIỂN TRỰC TIẾP MỌI MÁY THẬT · ÉP CÀI ROOT MAGISK THEO QUYỀN ADMIN · SỬA DỨT ĐIỂM BOX P30 LAN · CHIA MỤC VPS GPU / VPS ẢO HOÁ / MÁY THẬT: (1) #171/#172 Admin vào điều khiển trực tiếp BẤT KỲ máy thật nào qua /play.html?rd=<id> (bluestream/cpapi hỗ trợ rd_<uuid> riêng cho admin, tự đánh thức máy ngủ trong kho, KHÔNG đụng luồng CloudPhone) · (2) #172/#174 Sửa gốc lỗi bấm Root không chạy: cpapi/realtools truyền cờ force=True theo quyền Admin, cloudphoned._real_take_reqs chạy ngay real_do_root(force=True) trên mọi trạng thái & cả máy khách đang thuê, tự bật Recovery Magisk nếu đã cài sẵn, luôn báo rõ tiến độ/lỗi vào cột note (bỏ lọc &status=eq.new), hỗ trợ phần cứng S10 Box P30 đổi model (root_supported_hw) · (3) #173/#178 Box P30 LAN: tăng timeout quét LAN 0.85s + quét 2 lượt ARP, tự giữ mở sẵn ADB LAN 5555 cho mọi máy USB (không ngắt adbd nếu đã mở), dò mọi card Ethernet (eth0/eth1/usb0/ncm0/enx*), thêm API admin/real-lan chẩn đoán Box P30 từ web · (4) #176 Chia rõ 4 mục Máy chủ — Máy khách thuê — Lịch sử — Tiền thu & Chi phí điện (tự tính lãi ròng) cho cả VPS GPU (Máy PC), VPS ảo hoá, và Máy thật (KHÔNG đụng ĐT đám mây)
#        14/12m — 📱 #170 HOÀN THIỆN MÀN DỌC MẶC ĐỊNH · CHIA KHO MÁY / MÁY KHÁCH ĐANG CHẠY · TỰ XOÁ TÀI KHOẢN & TỰ VỀ SẴN SÀNG: (1) Mặc định khoá màn dọc (accelerometer_rotation=0, user_rotation=0, wm user-rotation lock 0) trong realphone.prep/soft_wipe/fix_issues, cloudphoned.real_prepare/real_auto_tick và realtools.real_az_all — hết xoay ngang theo cảm biến Box P30 · (2) Admin › 📱 Máy thật (index.html) chia 2 cột rõ ràng: bên trái 📦 Kho máy, bên phải 👤 Máy khách đang chạy (có nút ➕ Ngày từng máy & ➕ Cộng ngày / ↩️ Thu hồi & làm trắng hàng loạt; cpaAddDays hỗ trợ cả máy thật thuê thử) · (3) Sửa dứt điểm tự xoá tài khoản máy chưa root (khoá dọc trước khi vuốt UI, uiautomator --compressed + thử lại, tránh bấm tiêu đề, pm clear authenticator lạ) & REAL_AUTO_READY=1 mặc định + cloudphoned tự thử lại mọi máy kẹt Cần reset/Mới về ✅ Sẵn sàng A→Z
#        14/12l — 📱 #166 #168 #169 HOÀN THIỆN MÁY THẬT A→Z: (1) #168 Bàn phím + Bộ cài APK máy thật: tắt tự gọi bàn phím thiết bị khách đè lên phím ảo máy thật trên Web (play.html web-3.65), App Android (ControlActivity) và bluestream; giữ bàn phím ảo trên máy (show_ime_with_hard_keyboard=1); bảo đảm Package Installer / DocumentsUI / MyFiles / Files by Google luôn bật + khôi phục nếu lỡ gỡ user 0 + cấp REQUEST_INSTALL_PACKAGES cho Chrome & trình tệp (realphone.ensure_apk_installer · Home.java) · (2) #169 Admin Máy thật (index.html + cloudphoned.py + SQL v100): thêm mục ➕ Ngày (từng máy & hàng loạt, kể cả đơn thử), máy hết hạn / thu hồi tự làm sạch + tự sửa lỗi vặt + tự chuyển ✅ Sẵn sàng A→Z (gỡ cả tài khoản máy chưa root trước khi pm clear GMS, giữ hàng đợi nếu mất mạng), thêm bảng 💰 Doanh thu máy thật tự động tính khi bán thật · (3) #166 reallan.enable_phone_lan_adb chờ adbd lên lại sau tcpip tránh device offline khi kiểm root/ẩn root trong real_az_all
#        14/12k — 🛡 #165 SỬA DỨT ĐIỂM ẨN ROOT & PLAY INTEGRITY MÁY THẬT: (1) pif_prop_fetch tải sẵn vân tay Pixel Canary (spoofProvider=1, first_api≤34) ngay trên PC máy chủ & đẩy vào cả modules lẫn modules_update (trị dứt điểm lỗi autopif4.sh đặt spoofProvider=0 & lỗi không chạy trước reboot/khi máy mất mạng) · (2) cb_integrity 14.12k + cbguard 14.12k che thêm ro.boot.mode=recovery (S10), ro.debuggable=0, ro.secure=1, ro.adb.secure=1, vendor.boot.*, mọi ro.*.build.tags/type, gỡ cả com.android.vending khỏi DenyList khi có PIFork, thêm cả tiến trình phụ vào DenyList · (3) Ẩn gói com.topjohnwu.magisk (sao lưu APK trước vào /data/adb/cb_magisk_bak.apk) để game không quét PackageManager thấy Magisk · (4) Tự khởi động lại QUA RECOVERY cho S10 (kể cả Box P30 đổi model qua exynos9820/beyond*) trong real_az_all & cloudphoned.real_do_pif (tránh mất root Magisk sau reboot) · (5) Chẩn đoán rõ dấu hiệu bootloader mở / ROM tuỳ biến ngay cả trên máy chưa root + thêm UI 🛡 Ẩn root trên play.html (web-3.64) & từng thẻ máy trong Admin Kho máy thật
#        14/12j — 🚀 #158 #159 #161 #162: (1) Sửa gốc lỗi "Không thấy điện thoại thật nào đang online" trên win93 (realtools._real_discover_devices đọc dict từ reallan.list_unified + _real_rented_serials cột node) · nâng cấp Box P30 LAN (reallan.ensure_phone_lan tự kích hoạt eth0/Wi-Fi + bật sẵn ADB LAN 5555 + báo rõ trạng thái dây LAN trên panel.py & web Admin + nút 🌐 Box P30 LAN trên panel.py) · (2) Cho khách sao chép nội dung từ trong máy ra máy chính 1 chạm trên Web (play.html web-3.63), App Android (ControlActivity), App PC (bluepc.py nút Copy ra + Ctrl+Shift+C), bluestream (COPY_KEY_NONE + dự phòng ADB), winpc (getclip) · (3) Bấm Thu hồi máy thật tự làm trắng máy hoàn toàn (gỡ app + xoá file + tự xoá tài khoản cả máy chưa root qua UI Cài đặt + nút 🧹 Làm trắng máy + tự về ✅ Sẵn sàng, không còn kẹt Cần reset)
#        14/12i — 🛠 #156 #157 SỬA TRIỆT ĐỂ CẬP NHẬT MÁY THẬT + TÍCH HỢP 🛡 ẨN ROOT / PLAY INTEGRITY & TỰ CHẠY A→Z: (1) Sửa gốc lỗi bấm ① Cài đặt/Cập nhật trên win93 vẫn gọi curl.exe vì sua-tat-ca trước đây cập nhật panel.py trên đĩa nhưng không mở lại tiến trình panel.py cũ đang chạy trong RAM → sua-tat-ca tự tải lại panel.py mới trên máy chủ máy thật (EMU=none) + tự đồng bộ setup.ps1 · panel.py tải setup.ps1 vào .tmp an toàn không xoá mất file cũ & tự bật lại dịch vụ nếu tải lỗi · (2) Tích hợp đầy đủ 🛡 Ẩn root & Play Integrity (cbguard + resetprop che bootloader/Knox + Magisk Zygisk + Enforce DenyList + PlayIntegrityFork + autopif) vào cả panel.py, bang-may-that.pyw, cai-may-that.pyw (Tự làm hết) và sua-tat-ca.py · (3) Bấm Cập nhật trên cả panel.py lẫn bang-may-that.pyw xong tự mở lại bản mới (--post-update) và TỰ CHẠY A→Z xử lý toàn bộ dịch vụ + Box P30 LAN + 🛡 Ẩn root & Play Integrity (máy đang có khách thuê giữ nguyên phiên, không reboot)
#        14/12g — 🔧 #151–#154 ĐỒNG BỘ TOÀN BỘ MÁY CHỦ + HOÀN THIỆN MÁY THẬT: đẩy bản 14/12f+g xuống toàn đội máy chủ (win93 & 17 máy chủ Cloud Phone tự kéo bản mới: Đa nhiệm Recents máy thật Android 10+ cả bluestream lẫn cpapi /key · bỏ cảnh báo giả "Mẫu máy lạ" cho máy Box P30/tùy chỉnh đã có trong kho · thêm 🛡 Ẩn root / Play Integrity vào chạy hàng loạt Admin › 📱 Kho máy thật · gộp nhiều lệnh real-act & nút ↩️ Thu hồi)
#        14/12e — 🛠 #150 SỬA 3 LỖI LỚN: (1) Windows 10 1511 / Server 2016 không có curl.exe làm lỗi Cài đặt/Cập nhật trong bảng CloudBlue (panel.py · setup.ps1 · may-moi.ps1 · capnhat-ngu.ps1 · thu-webrtc.ps1 tự fallback Invoke-WebRequest TLS 1.2 + Python OpenSSL) · (2) Game phóng to form chữ không nhập được trên Cloud Phone (phonectl.py liveres_dpi giữ đúng dp khi nâng 2K + cập nhật cb_dpi_default + font_scale=1.0 + nhận diện/chuyển WebView mới nhất · cpapi /density fix_form + nút 🔧 Sửa form chữ to trên web) · (3) App/game báo "This device could not be verified / rooted" trên điện thoại thật (cbguard 14.12e + post-fs-data cb_integrity.sh che bootloader/Knox bằng resetprop + tự thêm app/game chưa cấp root vào Magisk DenyList + cài/cập nhật PlayIntegrityFork v19 & Zygisk qua cai-may-that.pyw / cpapi /pif & /gfix)
#        14/12d — 🌐 #149 TÍCH HỢP LAN CHO BOX P30 (CloudBlue Máy Thật): reallan.py (tự dò dải LAN + quét nhanh cổng ADB 5555 + ánh xạ bền vững Serial phần cứng ↔ IP LAN chống mất đơn khi đổi IP DHCP + gộp trùng USB/LAN + 1 chạm bật ADB LAN 5555) · cbguard 14.12d (tự mở lại cổng 5555 khi khởi động lại & usb_fix bỏ qua chế độ OTG/LAN) · cloudphoned/cpapi/bluestream/maythat/cai-may-that nhận đủ máy LAN Box P30 · bang-may-that thêm tab 🌐 Box P30 LAN + nút 🔄 Cập nhật bản mới · sua-tat-ca cập nhật trọn bộ tệp máy thật
#        14/12c — 🚀 #148 SIÊU MƯỢT 0 TRỄ · NÉT TỐI ĐA · DÙNG VPS NHÀ h1 BỎ r1 · QUẢN LÝ & ĐẾM BĂNG THÔNG 1.1.1.1: cbrtc 14.12c (sửa lỗi timer Windows làm tràn ss.q ở 04:14:38 · lô 6 gói · rải khung khoá 28 ms / 55 Mbps · đo dbytes/turn_src đếm 1.1.1.1) · bluestream 14/12c (Tự động UDP mở Full HD 1920 / máy thật 2K 2560 & 12 Mbps hết mờ 592p · playout-delay 0,20 ms Wi-Fi / 10,35 ms 4G · khởi đầu Wi-Fi 3500 kbps · nhảy UDP 5000/8000 kbps · dò lên nhanh ×1,35/2.5s · NVENC spatial-aq · đồng bộ & tự dừng băng thông 1.1.1.1 từ Admin) · vnrelay 14/12c (hỗ trợ UDP/TURN trạm nhà h1 cho cả máy cùng LAN) · cpapi 14/12c (admin/cf-turn lưu mã kín vào cloud_relay id=99 + kiểm thử 1.1.1.1) · Web play.html web-3.62 (đệm 35/70 ms · chạm 4 ms / 250 Hz · 2K ≥ 2560px) · App Android ZeroPlayoutDelay
#        14/12b — 🚀 #145/#146 ĐO THẬT TRÊN S25 ULTRA 5G → 4G/5G MƯỢT NHƯ WI-FI: cbrtc 14.12b (rải khung khoá I-frame êm ≤ 35 Mbps lô 2 gói, diệt vòng xoáy congPLI hạ về 180 kbps) · bluestream 14/12b (bật UDP xong nhảy ngay 3500/4800 kbps hết 12 giây đầu 15 FPS · playout-delay 10,50 ms · dò lên nhanh ×1,28/3s & thoát sớm giữ trần sau 15 giây sạch) · App Android (LowLatencyDecoding diệt đệm 10 khung Qualcomm · GATHER_CONTINUALLY · bỏ LAN trên 4G/5G · ưu tiên WSS r1 VN · chuyển UDP ở khung đầu · lùi ALL tức thì khi relay lỗi)
#        14/12a — 🚀 #144 KẾT NỐI MỚI CHO MẠNG DI ĐỘNG 4G/5G: cbrtc 14.12a (Multi-TURN · TURNS TLS 5349/443 · Cloudflare Realtime TURN Anycast = đường 1.1.1.1 tích hợp không cần cài app · DataChannel in_fast unordered cho vuốt/kéo) · bluestream 14/12a (cấp ICE/TURN cho cả client · tự chuyển nóng P2P → Relay khi P2P lag cứu cả iPhone Safari · tách kênh điều khiển Dual-Channel mode="ctl" cho Touch/Ping + chống bufferbloat TCP) · vpsrelay/vnrelay (TCP BBR + fq + frp QUIC + TURNS TLS) · cbquic (UDP 443 + XOR-FEC + Connection Migration)
#        13/12b — 📶 4G/5G hết đứng 0–4 FPS + né bóp QoS nhà mạng (không cần bật VPN 1.1.1.1): cbrtc 13.12b (MTU 1100 an toàn IPv6/464XLAT 1280 · giãn PLI 800 ms · R_CONG "pli" · TURN VPS riêng cho 4G/5G bằng ICETransportPolicyRelay) · bluestream 13/12b (khởi đầu nhẹ 1500 kbps · không xả 60 FPS qua TCP lúc chờ nối UDP · hạ cỡ hình dưới 2500 kbps trên 4G/5G · phát hiện kẹt giải mã pk ≥ 15 / fd ≤ 2) · vnrelay 13/12b (giữ trạm nhà cho Wi-Fi/TCP nhưng luôn dò thêm TURN VPS cho riêng 4G/5G)
#        13/12a — 🔐 khách đổi mật khẩu / đăng xuất thiết bị → máy đang mở ở thiết bị đó bị ngắt ngay · quyền admin ở cpapi phải qua mã 2 bước (bluestream + cpapi 13/12a)
#        12/12j — 👆 vuốt đa nhiệm / thả tay có đà khi mạng giật (giãn nhịp lệnh kéo dồn cục) · xoay máy không hạ xuống lệnh input chậm · tắt viên "đã dán từ bảng nhớ tạm" khi gõ tiếng Việt (bluestream 12/12j)
#        12/12i — 🖼 Nét 2K cho điện thoại (cạnh dài 2560 · máy cloud nâng lên 1440x2560; máy thật tới 3200 · 20 Mbps) (bluestream 12/12i)
#        12/12h — ✨ Siêu nét cho điện thoại trên web (cạnh dài 1920 · 12 Mbps; máy thật 2K) · Nét / Siêu nét giữ đủ điểm ảnh khi mạng chậm (bluestream 12/12h)
#        12/12c — ⌨ chạm vào ô nhập chữ trong máy → web / app TỰ BẬT bàn phím (bluestream đọc ô chữ đang chọn sau cú chạm, chỉ khi app khách xin)
#        10/12j — Clone tab máy ít RAM: hỏi tắt bản chính trước khi mở bản clone (cpapi 10/12j) · CloudBlue Home 2 chỉ cho máy mới · Chrome MuMu cài được APK (phonectl 10/12j) · máy thật mới nhận CloudBlue Home mới nhất
#        10/12i — MuMu gọn nhẹ: tắt dịch vụ MuMu Remote (không dùng) + kiểm / tắt Hyper-V · VBS của Windows (MuMu chạy thẳng trên CPU, cần khởi động lại) (bước 3b)
#        10/12h — Clone tab: vừa clone xong không còn báo 'Chưa có app nào' (cpapi 10/12h đọc lại khi Android đang bận)
#        10/12g — chống giật Windows: tắt Power Throttling, giữ nhân CPU thức (core parking), MMCSS, tắt SysMain / WSearch / DiagTrack (bước 3b)
#        10/12f — 🪶 máy nhẹ 2 (chỉ giữ CH Play + Chrome) + mở bản clone không lỗi thô (cpapi 10/12f)
#        10/12e — 🧨 XOÁ SÂU máy giả lập lỗi + máy sót tắt ≥ 7 ngày tự xoá · máy cũ đang chạy không bị cập nhật giao diện / đặt nền (chỉ máy mới, đổi Android, bật lại) — chủ 10/12 11:42
#        10/12d — 🖼 NỀN THƯƠNG HIỆU BẮT BUỘC (chủ 10/12 10:36 + 10:38 ảnh mới cá voi nền đa giác): phonectl tự tải wallpaper.png mới (md5 ghim) · CloudBlue Home mọi máy ảo nền Ảnh CloudBlue (cb_bg 0) · hình nền bị giả lập đặt lại → đặt lại
#        10/12c — 💤 TẮT NGỦ ĐÔNG + XOÁ MÁY KHÔNG AI DÙNG + 🖼 ẢNH NỀN MỌI MÁY + ⏻ khởi động lại máy chủ khi giả lập treo — chủ 10/12 08:44–09:35: "máy không được ngủ đông", "máy nào
#                 quá 7–10 ngày không dùng (không bấm chạm / không chuyển động) xoá vĩnh viễn cho đỡ đầy", "máy đã ngủ không cần đánh thức",
#                 "nền áp dụng all máy". Máy khách KHÔNG tự ngủ nữa (web settings.data.idle_sleep = true / IDLE_SLEEP=1 bật lại); máy đã ngủ
#                 để nguyên (khách mở là bật). Máy ĐANG CHẠY ở màn hình chính, không ai mở / chạm, không app / game ≥ idle_purge_days ngày
#                 (mặc định 7, trừ lúc máy chủ tắt) → xoá vĩnh viễn như máy ngủ cũ; máy treo game không bao giờ bị xoá. Ảnh nền CloudBlue
#                 ~6 giờ / lần cho mọi máy đang chạy chưa có (không khởi động lại máy nào; khách tự đổi thì giữ) + máy thật đang thuê 1 lần.
#        10/12b — 🔑 BẢNG LUÔN CHẠY ADMIN — bảng CloudBlue mở bằng quyền thường (bấm đúp) mà tác vụ BlueRoblox chạy quyền cao nhất → bảng
#                 tự chạy tác vụ (Windows không hỏi UAC) rồi thoát, bảng Admin mở lên tự bật A→Z. 10/12 win6: bảng quyền thường không tắt được
#                 trình phát hình Admin cũ giữ cổng 8194 (bản mới bật lại hỏng mỗi 15 giây), cloudphoned quyền thường → VPS trung chuyển
#                 "cần quyền Admin" + tự cập nhật hỏng + MuMu lẫn quyền không tự sửa được. Tác vụ không mở được bảng mới → bảng chạy như cũ.
#        10/12a — 📶 4G/5G HẾT TRỄ DỒN — cbrtc 10.12a tự đọc Receiver Report của khách → RTT + mất gói THẬT (trước: pion không đưa
#                 RemoteInboundRTP vào GetStats → bluestream luôn nhận rtt rỗng, loss = 0 → luật "trễ dồn" 06/12k chưa từng chạy, trạm 4G
#                 xếp hàng tới ~1,5 giây). bluestream: bộ nén nhận lệnh B → hạ ngay theo trễ dồn / mất gói (không hạ chồng khi hàng
#                 chờ đang rút), tăng từng bậc khi yên (4G ×1,15 / 5 giây · Wi-Fi ×1,25 / 4 giây), bỏ cú tăng vọt tin ước lượng GCC.
#                 Phiên UDP + bộ nén hiểu lệnh K: khung khoá đều đặn mỗi 4 giây thay vì 1 (khung khoá to làm 4G khựng mỗi giây).
#        09/12n — 🛑 MÁY CHỦ NGỪNG NHẬN LÀ NGỪNG HẲN + 🛠 TỰ SỬA LẪN QUYỀN MUMU — máy chủ đang Ngừng nhận máy không nhận cả đơn đổi
#                 Android / đổi máy chủ · không nhận đơn làm vượt ngưỡng tự ngừng (80%) · máy chủ tự khởi động lại máy khách liên tục
#                 (≥ 8 lần / giờ, ≥ 3 máy) → ngừng nhận khách mới · MuMu lẫn quyền Admin → cloudphoned tự chạy phonectl quyen --sua ·
#                 giờ ghi web kèm múi giờ (trước lệch +7 giờ → tự dọn trễ) · 💤 máy không mở 7 ngày → xoá · dondep xoá bản trùng + máy thử hết hạn.
#        06/12k — 📶 4G/5G ÍT TRỄ + SIÊU NÉT NÉT HƠN — cbrtc 06.12k gắn playout-delay 10…100 ms (bộ đệm chống giật của web / app Android
#                 ≤ 100 ms; trước 4G rung → 80–250 ms) · web-3.38 đệm trần 60 ms (mạng giật mạnh 100) · hạ bitrate khi RTT dồn ≥ 100 ms (4G không mất gói mà
#                 trễ dần) · Siêu nét 10000 kbps, máy thật Siêu nét 1920. cbrtc.exe tải theo md5 ghim.
#        06/12j — 🎮 FPS THEO MÀN HÌNH MÁY — máy thật trước khoá 30 khung (gói thuê ghi 30) dù màn máy 60 Hz → nay phát theo đúng màn máy
#                 (đo dumpsys display: 60 / 90 / 120 Hz). Trần Cân bằng / Nét 60 → 120: số khung = nhỏ nhất của FPS máy, màn hình khách, bậc mạng.
#        06/12i — 📶 ANDROID 9 (LDPLAYER) ĐỔI BITRATE TẠI CHỖ — cbvideo.jar bản mới hiểu lệnh B (openh264 đổi bitrate ngay trên luồng nén,
#                 MediaCodec PARAMETER_KEY_VIDEO_BITRATE) + báo "CBCMD on K B" → mạng 4G/5G yếu / khoẻ lên thì đổi bitrate KHÔNG tắt / bật
#                 bộ nén (trước đây mỗi lần đổi đứng hình ~1 giây). cbvideo dừng ngay sau lệnh 2 lần / 30 phút → máy đó thôi gửi B 6 giờ.
#        06/12h — 🛠 BỘ NÉN CÓ LỆNH KHÔNG BỊ GẠT OAN — phiên bị đá (mở ở nơi khác) đúng lúc vừa gửi lệnh K / B thì bộ nén do CHÍNH
#                 phiên đó tắt, trước đây vẫn bị coi là "bộ nén chết sau lệnh" → máy về scrcpy gốc 6 giờ (S10 thật 06/12 18:23 → khách 5G
#                 lag: mỗi lần đổi bitrate lại tắt / bật bộ nén). Nay: phiên đã đóng / bộ nén do ta tắt thì không xét; phải dừng bất thường
#                 2 lần trong 30 phút mới gạt. App PC / Android: số "trễ mạng" khi hình đi UDP = độ trễ thật của đường UDP.
#        06/12g — 📶 4G MƯỢT: BỘ NÉN NHẬN LỆNH TẠI CHỖ — máy lấy hình thẳng từ Android (scrcpy) trước đây mỗi lần đổi bitrate theo mạng khách
#                 hoặc xin khung khoá (mất gói) đều TẮT / BẬT lại bộ nén → đứng hình 0,3–1 giây, mạng 4G dao động → giật liên tục. Nay
#                 scrcpy-server-cbsec (+ CbCmd) nhận 'K' (khung khoá ~20 ms) / 'B' (đổi bitrate tại chỗ) — máy ảo + ĐIỆN THOẠI THẬT.
#                 Mạng nghẽn phải hạ xuống mức nhỏ cỡ hình hơn → hạ bitrate tại chỗ NGAY, giữ cỡ hình; 20 giây sau mạng vẫn yếu mới
#                 bật lại ở cỡ mới (4G thường chỉ chập chờn vài giây → phần lớn không phải bật lại; STREAM_DIMS_LAG_S=0: như cũ).
#                 Lỗi ở máy nào (không ra hình / bộ nén dừng ngay sau lệnh) → máy đó về scrcpy gốc 6 giờ. Tắt hẳn: STREAM_CMD=0.
#                 App Android 4G sóng yếu báo tốc độ ~400–500 kbps → trước bắt đầu 300 kbps (480p 15 khung, mờ + giật); nay không dưới
#                 700 kbps (854p 24 khung — STREAM_START_MIN_KBPS), mạng yếu thật thì tự hạ tại chỗ.
#                 Vuốt qua lại giữa các máy: app ĐẬU phiên cũ ở 10 khung · 300 kbps; vuốt quay lại trước đây KẸT 300 kbps (leo dần ≥ 45 giây
#                 / bậc, mỗi bậc bật lại bộ nén) + mức 300 bị nhớ thành "mạng yếu" 6 giờ → nay về đúng mức trước khi đậu, không nhớ mức đậu.
#                 Máy chủ tắt STREAM_SECURE (máy thật) vẫn dùng lệnh tại chỗ (chỉ cần file scrcpy-server-cbsec).
#                 Đường UDP hết về TCP oan: S_STATS có "la" (khung cuối gửi qua UDP cách đây bao lâu) — app PC / web-3.35 / app
#                 Android chỉ báo đứng hình khi máy chủ gửi khung SAU khung cuối nó nhận (màn đứng yên ≠ đứng hình). SPS khung đi UDP
#                 khai "không xếp lại khung" khi bộ nén không khai (bộ giải mã Android xuất khung ngay). Về TCP: nhật ký ghi số liệu
#                 cbrtc + app từng giây (gói / khung nhận / giải mã) để biết vì mạng hay vì máy khách.
#        06/12e — 📶 UDP QUA VPS TRUNG CHUYỂN (mượt + nét trên 4G cho MỌI máy chủ): máy chủ không mở được cổng UDP trên modem trước đây
#                 không có đường UDP (khách 4G nối thẳng không được) → nay vnrelay mở thêm đường frp UDP n<N>-udp (VPS:<cổng n<N>-tls>/udp
#                 → cbrtc), bluestream báo thêm ứng viên VPS (ưu tiên thấp nhất) cho web / app PC / app Android. Tắt riêng: VPS_UDP=0.
#        06/12d — ⚖️ CÂN CPU GIỮA 2 CPU: Windows đặt mỗi máy ảo vào 1 nhóm CPU lúc bật (chia vòng, không chia lại) → máy dồn
#                 về 1 CPU (đo 06/12: 53% · 19%). cloudphoned ~1 phút / lần gọi phonectl cpufair: nhóm nóng ≥ 35% và lệch ≥ 15
#                 điểm → dời vài máy sang CPU nguội (đổi nhóm từng luồng, máy vẫn chạy); web admin tắt được cho mọi máy chủ.
#        06/12c — Card đồ hoạ QUÁ NÓNG + bằng chứng TẮT NGANG (Windows): cloudphoned bám nhiệt độ cao nhất các card (TB ~2 phút,
#                 ngưỡng GPU_HOT_C = 88°C, trễ hồi 8°C) → quá nóng thì tạm ngừng nhận máy mới (gpu_hot, máy đang chạy giữ nguyên) +
#                 báo Telegram / web admin (web-3.32); quét nhật ký System 3 ngày (41 / 1001 / 6008) 10 phút / lần gửi metrics.crash
#                 + gợi ý nghĩa mã lỗi, tắt ngang ≥ 2 lần/24h báo Telegram (tối đa 1 lần / 3 giờ).
#        06/12b — Đường UDP mượt cả khi mạng kém: cbrtc.exe rải gói đều (pacing, hàng đệm 6 khung, đầy thì bỏ + xin khung khoá)
#                 thay vì xả cả khung khoá ~100 gói một lúc (hết tràn hàng đợi 4G); web tự điều chỉnh bộ đệm chống giật 0..150 ms.
#        06/12a — Đường UDP (WebRTC) cho web: bluestream tự tải cbrtc.exe (md5 ghim) → hình RTP/UDP thẳng tới trình duyệt, chạm qua
#                 DataChannel, mở cổng UDP bằng UPnP + luật tường lửa; UDP không thông thì web tự về TCP như cũ.
#        05/12d — Im loa máy chính tuyệt đối (làm lại): đọc dumpsys audio theo từng thiết bị ra, giữ loa luôn ở Min của luồng
#                 (nhạc 0 · báo thức / cuộc gọi / trợ năng 1 · chặn PLAY_AUDIO app đồng hồ), không đụng đường remote_submix đang bắt;
#                 luồng nền im mọi máy mỗi 120 giây (bluestream) · máy thật mọi trạng thái mỗi 180 giây (cloudphoned) ·
#                 tắt mute mọi loa Windows đang hoạt động mỗi 120 giây (phonectl) · chặn phím âm lượng vào máy (nút âm lượng chỉnh máy khách).
#                 + Dịch vụ không lên lại sau tự cập nhật (05/12: win54 + win82 mất "nhận đơn", máy vẫn chạy): bảng CloudBlue không bật lại
#                 trong 45 giây (bảng tắt / treo) → sua-tat-ca TỰ bật (cùng python, tách rời); dịch vụ chết sẵn mà dịch vụ khác vẫn chạy → tự bật luôn.
#        05/12c — Khoá âm thanh (H): máy thật + cloud phone im tuyệt đối (tắt loa + tắt rung), tiếng chỉ phát về máy khách
#                 (app PC / app Android / web play.html — Opus qua scrcpy-server 2.4, Android ≥ 11; 0x1C / 0x89 / 0x8A).
#                 Khách tự chỉnh to / nhỏ / tắt ở phía mình. Tắt truyền tiếng: STREAM_AUDIO=0 · tắt im máy thật: REAL_MUTE=0.
#        05/12b — MuMu hết "vỡ hình" khi chơi game (khách gửi ảnh Roblox 05/12): scrcpy khai 60 khung/giây cho bộ nén trong máy,
#                 bộ nén phần mềm của MuMu chia bitrate theo số đó → máy chỉ ra 15–30 khung thì mỗi khung chỉ được 1/4–1/2 dữ liệu.
#                 bluestream nay khai đúng số khung thật (đo + nhớ theo máy), máy nào không nhận thì tự về cách cũ 6 giờ.
#        05/12a — copy / dán: dán tiếng Việt được cả khi phát hình rơi về đường dự phòng (adb input), trang cũ phone.html hết chặn chữ
#                 có dấu (bluestream + cpapi). Máy thật (điện thoại thật cắm máy chủ EMU=none): đủ công cụ cloud phone, chống phá máy
#                 thuê (cbguard), giới hạn % hiệu năng chỉnh trên web, khách được bật root cho app (Termux). Máy chủ MuMu: phần máy
#                 thật tự bỏ qua (không có realtools.py / realphone.py) — chạy như cũ.
#        04/12f — phonectl: cứu máy kẹt khởi động chắc hơn. Đo 05/12 trên 2 máy khách: bản 04/12e đã tự cứu (đổi màn hình chính + khởi
#                 động lại) nhưng lần bật sau Android VẪN mở CloudBlue Home bản cũ → vẫn kẹt. Nay tắt hẳn bản cũ (pm disable-user) trước khi
#                 khởi động lại — app đã tắt thì Android không chọn được; lên xong lượt canh bật lại + cài bản mới 1.22 rồi đặt lại.
#                 Máy đã cứu bằng 04/12e được cứu lại ngay (không chờ 20 phút). + diag in màn hình chính (vai trò / lựa chọn / app đã tắt).
#        04/12e — phonectl: MÁY ANDROID 15 ĐEN MÀN, KHỞI ĐỘNG LẠI VẪN KHÔNG LÊN. CloudBlue Home tới bản 1.16 không chạy được lúc Android
#                 đang khởi động (chưa "mở khoá") → Android 15 của MuMu chọn nó làm màn hình chính rồi từ chối mở → không bao giờ khởi động
#                 xong (2/3 lần bật — đã dựng lại được trên MuMu 15). CloudBlue Home bản mới (sau 1.16) sửa ở app (directBootAware + màn chờ). Máy ĐANG kẹt:
#                 lượt canh launcher ~2 phút thấy Android chạy > 5 phút 30 giây chưa xong + màn hình chính là bản cũ → trả màn hình chính gốc
#                 + khởi động lại máy; lên xong cài bản mới rồi đặt lại (máy chủ chưa có bản mới thì giữ màn gốc). 1 lần / 20 phút / máy.
#        04/12c — phonectl: CỬA HÀNG PLAY HẾT VĂNG. Bản cũ cấm Play chạy nền (appops RUN_ANY_IN_BACKGROUND ignore) cho khỏi tự cập nhật app →
#                 Android chặn dịch vụ tải / cài / khôi phục app của Play mỗi lần Play không ở màn trước (Android 12+: Play văng; Android 9: tải
#                 treo) — khách báo "vô CH Play nó toàn văng" Android 9 / 12 / 15. Nay không cấm nữa; máy đang bị cấm tự trả lại (5 phút / lần
#                 qua phonectl perms, Play đang mở ở màn trước thì để lượt sau; đổi ignore → allow không tắt Play — đo trên MuMu 15).
#                 + 🩺 phonectl diag / cpapi do=diag (web admin): CHỈ ĐỌC — máy Android chưa khởi động xong (màn đen, khởi động lại vẫn
#                 không lên) in thuộc tính khởi động · người dùng · cửa sổ tiêu điểm · logcat crash + lỗi dịch vụ khởi động.
#        04/12b — bluestream: HẾT ĐEN CẢ ANDROID 15. MuMu 15 KHÔNG debuggable → disable_secure_windows của 04/12a bị Android bỏ qua (khách báo
#                 ExpressVPN bấm Sign in là đen). Nay Android 15 cũng dùng màn ảo bảo mật (bản vá cbsec mới: DisplayControl + Transaction)
#                 chạy bằng uid 1000 qua daemon cpsu (máy chủ bật bằng adb root 1 lần / lần máy khởi động, rồi adb unroot; không cài su
#                 cho app). Lỗi → cách cũ 1 giờ (trước 6 giờ). Mỗi máy chủ báo số máy đang chạy màn ảo bảo mật lên web (stream.sec).
#        04/12a — bluestream: APP CHẶN CHỤP MÀN KHÔNG CÒN ĐEN. Máy MuMu lấy hình thẳng từ Android (máy chủ Windows 10 bản cũ không quay được
#                 cửa sổ) dùng màn ảo KHÔNG bảo mật → app ngân hàng / ví / nhiều game, app chat (FLAG_SECURE) hiện màn đen trên web. Android 12/13
#                 có root: chạy scrcpy-server bản vá cbsec bằng uid 1000 (màn ảo bảo mật) · Android 14+: bật disable_secure_windows. Đã đo trong
#                 CI sec-check (máy ảo Android 12 + 15, app thử màn đỏ có FLAG_SECURE): cách cũ ĐEN → cách mới THẤY app. Lỗi → máy đó về cách cũ
#                 6 giờ, khách không thấy lỗi. Tắt: STREAM_SECURE=0. File mới bluestream tự tải từ GitHub theo md5 ghim (scrcpy-server-cbsec).
#        03/12n — pcrelay: NHẮC ĐỔI ĐƯỜNG. Số đo 03/12m cho thấy sau 1 lượt cập nhật, 20/20 máy PC cho thuê (VPS ảo hoá / VPS GPU) vào trạm bằng
#                 đường vòng Cloudflare rồi ở luôn đường đó (hình đi 2 chặng xa → 1920×1080 giật). Máy đang rảnh mà đi đường xa → trạm đóng kết nối
#                 từng máy một cho nó nối lại bằng đường mạng nhà; vẫn đường xa thì giãn dần 1 · 5 · 15 · 60 phút. Tắt: PC_ROUTE_NUDGE=0.
#        03/12m — CHẨN ĐOÁN lag / "đang khởi động lại" (chỉ ĐO + GHI SỔ, không đổi cách chạy máy): phonectl ghi sổ khởi động lại (logs/restarts.jsonl:
#                 máy nào, lệnh nào, lúc nào); bluestream + pcrelay ghi sổ đường nối (logs/routes.json: khách / máy PC cho thuê vào trạm qua mạng nhà ·
#                 IP công khai · VPS trung chuyển · vòng Cloudflare); vnrelay đo độ trễ + tốc độ cả vòng tới VPS mỗi 30 phút. cloudphoned gửi cả ba
#                 lên thẻ máy chủ trên web admin (metrics.rs · metrics.routes · metrics.relay.rtt/mbps).
#        03/12f — công tắc có thêm "boot" = MÁY MỚI + MÁY KHỞI ĐỘNG LẠI: mọi máy đổi sang giao diện CloudBlue ở lần bật kế tiếp (mua mới, đổi Android,
#                 khách khởi động lại); máy cũ đang chạy từ trước mốc giữ nguyên. phonectl launcher --since; hỏi bản launcher mới 5 phút / lần.
#                 Cỡ hiển thị mặc định của máy dùng giao diện CloudBlue = 450 dp (HOME_SW; đặt 1 lần lúc chuyển, khách đã tự chỉnh thì giữ);
#                 cpapi 03/12f: nút "Cỡ mặc định" trả về mức đó (cb_dpi_default).
#        03/12e — Android 12: mục "… Shared Folder" trong app Files do app hệ thống com.android.externalstorage của giả lập tự thêm → tắt app đó
#                 (launcher --off bật lại; FILES_ROOT_HIDE=0 = không tắt). cpapi 03/12e: /home — web báo ngôn ngữ của khách cho màn hình chính
#                 CloudBlue (Việt / Anh tự theo web) + nút giao diện to / nhỏ hơn.
#        03/12d — công tắc có thêm "new" = CHỈ MÁY MỚI: máy tạo (mua mới / đổi máy) từ mốc settings.data.launcher_since mới có giao diện CloudBlue +
#                 tách ổ chung; máy cũ của khách giữ nguyên. cloudphoned ghi tên các máy đó vào launcher.on, gọi "launcher --all --flagged --guard".
#        03/12c — theo kết quả quét máy thật: Android 15 ổ chung là Ổ ẢO "MuMuShared" (mục "… Shared Files" trong app Files) → sm unmount;
#                 Android 12 gỡ điểm gắn xong thì bỏ luôn thư mục gắn + cho app Files đọc lại danh sách ổ, rồi KIỂM (qua root) app Files còn mục
#                 mang tên giả lập không (báo web: metrics.sw.home.lbl). Tắt (không gỡ) app cửa hàng / nhân bản của giả lập khi máy đã dùng
#                 CloudBlue Home; launcher --off bật lại. Màn hình chính gốc là app.lawnchair (cũng là nơi chạy nút đa nhiệm → không tắt).
#        03/12b — 🏠 CLOUDBLUE HOME: màn hình chính riêng trong máy khách (app vn.cloudblue.launcher, dựng + thử tự động ở .github/launcher).
#                 phonectl 03/12b: "launcher" (tự tải windows/cblauncher.apk theo sha256, cài lúc máy bật, --guard: khách đổi lại màn hình chính cũ /
#                 gỡ app → tự đặt lại) + "brandscan" (chỉ ĐỌC: còn chỗ nào trong Android hiện tên giả lập). cloudphoned 03/12b: công tắc web
#                 settings.data.launcher_on (true / "admin" = thử trên máy của admin / "remove"), ~2 phút canh 1 lần, báo metrics.sw.home / brand.
#                 🔒 CÙNG CÔNG TẮC: tách máy khỏi Ổ CHUNG của giả lập (MuMu gắn 1 thư mục Windows vào Tải xuống / Ảnh… của MỌI máy → khách thấy file
#                 của nhau) — gỡ điểm gắn ổ chung ngay trong máy, Tải xuống / Ảnh… về bộ nhớ riêng. MẶC ĐỊNH TẮT — chưa bật công tắc thì máy khách không đổi gì.
#        03/12a — 🛡 KHÔNG CÀI BẢN CŨ / BẢN MẤT LỚP BẢO VỆ: 30/11 và 02/12 có file sửa trên bản cũ bị tải đè lên GitHub (mất lớp chặn "vào nhầm máy
#                 khách khác" của 30/11e). Từ bản này mỗi file máy chủ có "số đời" (cb-gen) + danh sách lớp bảo vệ phải có (MUST): file trên GitHub
#                 cũ hơn file đang chạy hoặc thiếu lớp bảo vệ → không cài; cloudphoned 03/12a không tự chạy sua-tat-ca.py cũ hơn bản đã chạy.
#                 🎨 MÀN BỊ GIẢ LẬP VẼ HỎNG (rác màu): phonectl 03/12a — máy vừa bật mà màn đã rác thì tự tắt hẳn + bật lại; máy bị lặp lại → riêng máy
#                 đó chuyển chế độ vẽ dx (MuMu); bỏ các khoá MuMu không có thật của bản 02/12. bluestream 03/12a ghi logs\gfx-events.log (kèm % VRAM).
#                 cpapi 03/12a: giữ ⚡ CloudBlueClick (canh hình) của 01–02/12 + trả lại lớp bảo vệ 30/11e + lọc dữ liệu kịch bản khách gửi.
#                 pcrelay 03/12a: xem chung máy PC (chủ máy + người được chia sẻ); admin vào chung thì máy PC vẫn hiện lời báo; sửa ô xem trước văng lỗi.
#        30/11e — 🪪 TRÙNG TÊN MÁY CHỦ + KHÔNG VÀO MÁY THEO SỐ CỔNG: 30/11 một máy chủ bị ghi nhầm NODE_ID của máy chủ khác (cloudphone.conf mất dòng
#                 → bảng điền mặc định win1) → 2 máy cùng báo 1 tên, khách vào nhầm máy khách khác. bluestream / cpapi 30/11e chỉ vào máy có tên
#                 nằm trong danh sách máy của chính máy chủ đó. cloudphoned 30/11e: thấy máy khác cùng tên mà máy khách cũ không nằm ở mình → tự
#                 dừng + tự chạy lệnh này. Bước 0 của lệnh này: máy khách đang nằm ở đây thuộc máy chủ nào trên web (dòng máy chủ đó do chính
#                 tên máy Windows này báo lần cuối, đã thôi báo) → sửa NODE_ID / PRIMARY / PUBLIC_BASE trong cloudphone.conf (giữ bản cũ),
#                 ghi lại máy chủ cho các máy khách lỡ tạo ở đây dưới tên sai, rồi bật lại 3 dịch vụ. panel 30/11e thôi tự điền win1.
#                 cpapi 30/11e (gồm 30/11d ⚡ tự động click chạy ngầm): việc chạy ngầm tự dừng khi máy hết hạn / đổi cổng / chuyển máy chủ.
#        30/11b — 🧮 TRẦN RAM TỰ THEO RAM THẬT: cloudphoned 30/11b — máy không ghi CAP_RAM trong cloudphone.conf thì trần RAM bán = 87,5 % RAM
#                 thật của máy (máy 128 GB vẫn 112 GB, máy 160 GB → 140 GB, 256 GB → 224 GB; trước máy nào cũng 112 GB). Đặt tay: CAP_RAM=<số>.
#        30/11a — 🛰 VPS TRUNG CHUYỂN NỘI ĐỊA TỰ CÀI (SQL v73): file MỚI vnrelay.py — máy chủ đã cài tay (frp\frpc.toml + RELAY_WSS) chép
#                 cấu hình lên bảng riêng cloud_relay (chỉ khoá máy chủ đọc được), các máy chủ khác + máy chủ MỚI tự tải frpc đúng bản đó
#                 (đối chiếu SHA-256), ghi frpc.toml, tạo tác vụ CloudBlue-FRP, thử đường thông rồi mới ghi RELAY_WSS / RELAY_DIRECT.
#                 cloudphoned 30/11a gọi lại 30 phút / lần (admin đổi mã FRP / tắt trên web → tự theo; frpc chết → bật lại; VPS hỏng →
#                 tạm về đường cũ) + báo web. bluestream 30/11a (gồm bản 29/11a: nhận khách đi qua VPS) tự đọc lại RELAY_* khi
#                 cloudphone.conf đổi — không phải bật lại phát hình. Bước 3d của lệnh này gọi vnrelay.py ngay.
#        28/11h — 🖥 CPU ĐỦ CẢ 2 CPU + RAM CHÍNH: cloudphoned 28/11h đếm luồng mọi nhóm CPU (máy 2 CPU > 64 luồng Windows chia 2 nhóm) + đo
#                 % CPU từng nhóm rồi cộng (cách cũ có thể chỉ thấy 1 CPU), báo web số CPU · luồng · % từng CPU · RAM ảo (chỉ để xem);
#                 sức chứa báo web theo RAM chính + luồng mọi CPU, không còn kéo về "đã cấp" khi ngừng nhận vì card kẹt xung / ổ đầy
#                 (lý do báo riêng). phonectl 28/11h — giãn lượt bật máy đo CPU đủ mọi nhóm.
#        28/11f — 🧹 TỰ DỌN MÁY KẸT + 💤 XOÁ MÁY KHÔNG MỞ 8 NGÀY + 🕒 GIỜ MÁY CHỦ + 🖥 WINDOWS 10 1511 ỔN ĐỊNH (SQL v71): cloudphoned 28/11f —
#                 ~5 phút gọi cp_auto_clean (máy cũ đổi Android xoá kẹt, máy huỷ kẹt, máy hết hạn quá 1 ngày, đổi Android quá 1 giờ → huỷ lệnh,
#                 khách bấm 🔁 Thử lại); máy NGỦ mà không ai mở ≥ N ngày (admin đặt, mặc định 8; máy chủ tắt không tính) → xoá vĩnh viễn, không
#                 hoàn tiền; đồng hồ lệch → tự bù + w32tm (mạng chặn NTP: chỉnh giờ theo Supabase); chia đơn theo % đầy + ĐIỂM LAG (Windows không
#                 WGC +25, CPU / card bận). phonectl 28/11f — dondep --mocoi: xoá máy cp_… mồ côi (web không còn / đã huỷ / lỗi) + máy mất tên không
#                 rõ của ai đã tắt ≥ 24 giờ; Android 13+ (MuMu 15): ảnh nền CloudBlue bằng app trợ giúp cbwp.apk (không cần root, không khởi động lại
#                 giao diện). panel / cpapi "Tối ưu Windows": máy không có Defender không còn báo lỗi Add-MpPreference; + đồng bộ giờ + TLS 1.2.
#                 Bước 3b thêm: dịch vụ giờ Windows tự chạy · .NET / PowerShell TLS 1.2 · Windows 10 1511 (hết hỗ trợ) Windows Update chỉ báo.
#                 Tải từ GitHub: thêm chứng chỉ gốc Mozilla (certifi / pip / CloudBlue PC) + PowerShell TLS 1.2 khi không có curl.exe (1511).
#        28/11e — 📱 BLUEREAL — ĐIỆN THOẠI THẬT (SQL v70): cloudphoned 28/11e — điện thoại cắm USB (bật Gỡ lỗi USB) tự hiện ở admin ›
#                 📱 Máy thật; đơn thuê máy thật → giao (đánh thức, giữ sáng khi sạc, mở khoá), gia hạn cộng ngày, hết hạn quá 30 phút → gỡ app +
#                 xoá file khách rồi trả máy (🧹 Cần reset). bluestream 28/11e — mở máy thật: hình scrcpy + điều khiển theo số máy USB.
#                 cpapi 28/11e — công cụ máy (phím, gõ chữ, mở link, chụp màn, ứng dụng, cài APK) chạy được với máy thật; Root / Proxy /
#                 xoay / tab cửa sổ / clone / GPS / kho app / khởi động lại chỉ ĐT đám mây có → máy thật báo rõ, không đụng điện thoại.
#                 Máy chủ chỉ để cắm điện thoại (không chạy giả lập): bấm "Ngừng nhận máy" — máy thật vẫn giao bình thường.
#        28/11d — 🔀 KHÁCH ĐỔI MÁY CHỦ GIỮ NGUYÊN ANDROID (SQL v67): cloudphoned 28/11d — đơn có avoid_node = máy chủ này thì KHÔNG nhận
#                 (kể cả khi máy chủ này đang giữ máy cũ của khách / đang ngừng nhận máy) → máy mới luôn sang máy chủ khác.
#                 + 📊 TỰ CHIA ĐỀU: đơn thuê mới / đổi Android / đổi máy chủ → máy chủ TRỐNG NHẤT nhận (máy chủ khác trống hơn ≥ 5% thì
#                 nhường nó 40 giây đầu — PREFER_S trong cloudphone.conf, 0 = tắt).
#        28/11c — 🤖 TỰ NGỪNG / TỰ NHẬN MÁY THEO MỨC ĐẦY: cloudphoned 28/11c — máy chủ đầy ≥ ngưỡng (web admin, mặc định 95%) tự bấm "Ngừng
#                 nhận máy"; đầy giảm ≤ ngưỡng − 20% liên tục 5 phút tự "Nhận máy lại" (chỉ lần ngừng do nó bấm; Ngừng hẳn / admin ngừng tay
#                 để nguyên). Báo Telegram + thẻ máy chủ. Chỉ bật lại dịch vụ nhận đơn — máy khách đang chạy không bị đụng.
#                 + 🔁 ĐỔI ANDROID gặp máy chủ đầy: GIỮ ĐƠN chờ chỗ trống (tối đa 20 phút, SWITCH_WAIT_MIN) — máy chủ nào trống trước nhận và
#                 tạo luôn (trước: hoàn / tạo lại vào máy chủ vẫn đầy, lỗi lặp "lần 2/6…"); máy chủ giữ máy cũ của khách nhận lại dù đang ngừng.
#        28/11b — 🎨 MÀN HÌNH MÁY BỊ VẼ HỎNG (rác màu) TỰ NHẮC KHÁCH: bluestream 28/11b đo màn thật lúc khách mở máy (rồi mỗi 3 phút) — nhiễu
#                 + đứng yên → web / app hiện "Màn hình máy đang lỗi hiển thị" + nút Khởi động lại máy (khởi động lại là hết). Admin sửa hết
#                 một lượt: python bluestream.py --quetnhieu --sua. Chỉ bật lại dịch vụ phát hình.
#        28/11a — 🙈 KHÁCH KHÔNG CÒN THẤY CÁCH MÁY CHỦ LÀM: bluestream 28/11a chỉ gửi thông số kỹ thuật (bộ nén, cách điều khiển, thống kê bộ nén)
#                 cho phiên ADMIN — app / web cũ của khách cũng hết hiện chữ kiểu "SCRCPY"; lỗi "không lấy được hình từ cửa sổ máy" → câu chung.
#                 🎞 Chẩn đoán hình đo ĐỘ NHIỄU màn thật (giả lập vẽ hỏng → rác màu; khởi động lại máy là hết): --kiemhinh TÊN không còn báo
#                 "SẠCH" sai · --quetnhieu đo mọi máy khách (chỉ in số, không lưu ảnh màn của khách). Chỉ bật lại dịch vụ phát hình.
#        27/11n — 🚚 CHUYỂN HẾT MÁY KHÁCH SANG MÁY CHỦ KHÁC (giữ nguyên dữ liệu): admin bấm ở thẻ máy chủ (cần SQL v65) → máy chủ khác cùng loại
#                 (MuMu / LDPlayer, đủ Android + chỗ trống) tự nhận từng máy: tạo máy trống → máy chủ cũ tắt êm máy khách + mở ổ dữ liệu →
#                 máy chủ mới tải thẳng (cùng mạng LAN / IP, ghim chứng chỉ; không được thì qua Cloudflare, nén), tải tiếp khi đứt, kiểm SHA-256
#                 → bật máy mới, web đổi máy chủ → máy chủ cũ xoá bản cũ. Lỗi ở bất kỳ bước nào → máy cũ tự bật lại như cũ. cloudphoned / phonectl /
#                 cpapi 27/11n. Chỉ bật lại dịch vụ nhận đơn + cổng bảo vệ — máy khách đang chạy không bị đụng.
#        27/11m — 🔓 ROOT THEO APP TRÊN ANDROID 9: phonectl 27/11m dùng cpsu mới (LDPlayer 9 không có /debug_ramdisk → cpsu tự tạo, trước đó báo
#                 "Chưa bật được root: STOPPED") · lỗi root báo đúng dòng lý do. Khách bấm Lưu trong 🔓 Root lần nữa là máy tự tải cpsu mới.
#        27/11l — ĐỌC ĐỦ PHẦN MỀM TRÊN MÁY: bản MuMu / LD đọc từ thông tin gỡ cài đặt của Windows (MuMu bản mới không ghi bản trong file chạy) ·
#                 thư mục nx_main / shell không còn bị tính là 1 chỗ cài MuMu riêng · nhớ "đã sửa gì lúc nào" ở lần tối ưu đầu (web hiện cả khi các
#                 lần sau báo đủ) · cloudphoned 27/11l đọc card bằng nvidia-smi ở thư mục NVSMI (driver cũ như 466.77 của máy ISO → web hết "không đọc được").
#        27/11k — CARD KẸT XUNG KHÔNG NHẬN KHÁCH MỚI: cloudphoned 27/11k coi card bận ≥ 80% mà ở xung nghỉ (< 30%, điện < 25%) là ĐẦY 100% (27/11b tính
#                 nhầm là ~7% → win3 kẹt card vẫn nhận khách mới) → máy chủ tự ngừng nhận máy mới + Telegram báo "KẸT XUNG NGHỈ" kèm cách sửa.
#                 Chỉ bật lại dịch vụ nhận đơn (cloudphoned) — máy khách đang chạy không bị đụng.
#        27/11j — MÁY CHỦ CÀI TAY ĐƯỢC TỐI ƯU NHƯ MÁY CÀI TỪ ISO (bước 3b, mỗi lần chạy — đủ rồi thì không đổi gì): chế độ điện CPU 100% · không
#                 ngủ / ngủ đông · Windows Defender bỏ qua C:\blue + thư mục giả lập + chương trình giả lập / adb (nút "Tối ưu Windows" cũ chỉ
#                 biết MEmu → máy MuMu / LD bị Defender quét mỗi lần máy ảo đọc / ghi ổ) · tắt Game DVR · Windows Update không chia sẻ lên mạng
#                 (giữ băng thông tải lên cho hình) + không tự khởi động lại máy chủ. Bước 3c in PHẦN MỀM TRÊN MÁY (Windows, bản giả lập, driver card,
#                 adb, Python) + SỨC KHOẺ CARD: card bận mà kẹt xung nghỉ (win3: 98% ở 139/1974 MHz, 9 W, "SW Power Cap") → báo ✗ kèm lý do card
#                 tự báo + giới hạn điện; giới hạn điện bị đặt thấp hơn mặc định → tự trả về mặc định. Không đụng máy khách, không bật lại dịch vụ.
#        27/11i — PROXY ĐỌC TÊN MIỀN: phonectl 27/11f đẩy cbproxy 27.11a (đọc SNI / Host ở cổng web, xin proxy theo tên miền → kho proxy
#                 CloudBlue ra IPv6 riêng của ô). Máy khách đang bật proxy tự thay bản cbproxy mới trong vòng canh 5 phút. Máy khách KHÔNG tắt.
#        27/11h — ANDROID 9 NÉN BẰNG OPENH264: bộ nén có sẵn của Android 9 (OMX) mất ~50–60 ms / khung → cbvideo nén bằng openh264
#                 (windows/libcbenc-x86_64.so, md5 ghim, mã nguồn .github/a9-check/cbenc.c) ngay trong tiến trình của nó. Thiếu / lỗi → bộ nén
#                 Android như 27/11g. Thông số web: "… · nén … ms (openh264)". Tắt riêng: STREAM_CBV_ENC=omx trong cloudphone.conf.
#        27/11g — CBVIDEO BẬT CHO MỌI MÁY ANDROID 9 (đã kiểm máy thật: ra hình, xoay ngang / dọc, 0 bỏ khung, 0 bật lại bộ nén). Thông số
#                 web hiện "cbvideo: màn ảo → nạp → ra … khung/s · đọc hình … ms · đổi màu … ms". Web ?cbv=0 = scrcpy để so.
#        27/11f — ANDROID 9 LẤY HÌNH BẰNG CBVIDEO: scrcpy trên Android 9 chỉ ~15 khung/giây vì bộ nén tự đọc ngược hình từ GPU trong
#                 luồng nén (đo CI simpleperf). bluestream tải windows/cbvideo.jar (md5 ghim) → đọc hình song song với nén (+50% khung/giây
#                 trên máy ảo CI) + xin khung khoá tức thì (bỏ khung không còn đứng hình chờ bật lại bộ nén). Lỗi → tự quay về scrcpy.
#                 Chỉ máy Android 9 (LDPlayer); máy MuMu không đổi. Tắt: STREAM_A9_CBVIDEO=0 trong cloudphone.conf.
#        27/11e — ANDROID 9 (LDPlayer 9) MƯỢT NHƯ 12 / 15: bộ nén trong máy LD9 không có khung khoá định kỳ (đo trên máy ảo Android 9
#                 thật) → lỡ bỏ 1 khung là đứng hình tới khi bật lại bộ nén (2–3 giây). bluestream: hình Android 9 ≤ 960 (+40–50% khung/giây,
#                 trừ mức Nét), khung I thưa, bỏ khung → bật lại bộ nén ngay, khó bỏ khung oan, không dumpsys sau mỗi cú bấm; Thông số
#                 hiện "bộ nén Android ra … khung/s" + bỏ khung vì đâu. Phát hình bật lại ~10 giây; máy MuMu phần hình không đổi.
#                 phonectl: máy MuMu gộp đủ 2 tiến trình MuMuVMMHeadless mỗi máy khi tính % card đồ hoạ (hết báo nhầm "Ngoài máy khách:
#                 MuMuVMMHeadless.exe …" trên web, chia đều card tính đúng từng máy).
#        23/11f — 🛠 QUẢN LÝ MÁY CHỦ TỪ WEB + TỰ CẬP NHẬT. Lệnh này ghi kết quả vào logs/cap-nhat.json (bản đang chạy, cập nhật sạch không);
#                 cloudphoned báo lên web → thẻ máy chủ hiện bản đang chạy. Web admin › thẻ máy chủ › 🛠 Quản lý: ⬆ Cập nhật (chạy chính lệnh
#                 này kiểu `--tu-dong`: chỉ thay file + bật lại dịch vụ, KHÔNG kiểm / sửa máy khách), 📋 Danh sách máy, 🖼 Ảnh nền, 🙈 Ẩn cửa sổ,
#                 🧪 Tạo máy thử, ⚡ Tối ưu Windows, ⚡ Khởi động lại / ⏻ Tắt máy chủ, ♻ Làm mới máy, 🧹 Dọn giả lập (việc lớn phải gõ mã máy
#                 chủ). TỰ THEO: 1 máy chủ chạy ổn bản mới đủ lâu (web đặt, mặc định 20 phút) → các máy chủ khác tự cập nhật, chỉ khi bản
#                 trên GitHub đúng là bản đó; tắt riêng 1 máy: TU_CAP_NHAT=0 trong cloudphone.conf. phonectl có thêm lệnh shutdownserver.
#                 Cập nhật cloudphoned + cpapi + phonectl (máy khách KHÔNG tắt).
#        23/11e — 🗗 TAB CỬA SỔ NHỎ đợt 5 — CỬA SỔ NHỎ NẰM ĐÚNG CHỖ trên Android 12+ (đo trên máy MuMu Android 12 thật sau bản 23/11d: tab thứ 2
#                 bị vẽ đè lên tab đầu, kéo thanh tiêu đề hình không chạy theo). Gốc: từ Android 12 bên đặt chỗ hình của cửa sổ nổi là giao diện
#                 hệ thống, mà nó chỉ làm việc đó nếu cửa sổ nổi đã bật LÚC NÓ KHỞI ĐỘNG — máy bật cài đặt sau khi đã mở máy thì không ai đặt
#                 chỗ. cpapi tự đọc chỗ thật của hình, lệch khung tab thì bật lại giao diện hệ thống 1 lần (app / game không tắt). Cập nhật cpapi.
#        23/11d — 🗗 TAB CỬA SỔ NHỎ đợt 4 — GAME VỪA KHUNG THẬT + XOAY MÀN THẬT (đo trên máy MuMu Android 12 thật): game kiểu cũ được MỞ LẠI
#                 NGAY TRONG tab của nó sau khi cửa sổ đã đúng chỗ + cỡ (am kill giữ tab → mở sạch vào đúng tab) → vẽ vừa cửa sổ; lần đầu thu nhỏ
#                 trên màn 360 dp tự bật màn rộng 600 dp; cửa sổ đúng tỉ lệ hình game 16:9. Nút Xoay / Màn ngang rộng: máy bỏ qua khoá xoay
#                 (MuMu) → cpapi cài app trợ giúp vn.cloudblue.xoay (nằm sẵn trong cpapi.py) đặt cửa sổ phủ ép màn ngang.
#                 Kiểu "Android tự thu nhỏ hình" của bản 23/11b–c: máy MuMu Android 12 thật vẽ cửa sổ kiểu đó lệch lên góc trên trái → Android
#                 12L trở xuống ép app đổi cỡ được + mở lại game ngay trong tab (bù thanh tiêu đề lúc mở lại); Android 13+ (máy MuMu Android 15
#                 thật thu hình đúng chỗ) giữ kiểu thu hình, game không phải mở lại. Cập nhật cpapi + phonectl.
#        23/11c — 🗗 TAB CỬA SỔ NHỎ đợt 3 (khách clone nhiều tab): nút Cửa sổ to hơn / nhỏ hơn (cửa sổ trên cùng to / nhỏ 25 %, giữ tỉ lệ) +
#                       🖥 Màn ngang rộng (độ rộng nhỏ nhất 600 dp + khoá ngang → màn chính nằm ngang, xếp được nhiều tab) / Màn dọc như cũ.
#                       Chỉ cập nhật cpapi (bật lại ~2 giây); máy khách KHÔNG tắt.
#        23/11b — 🗗 TAB CỬA SỔ NHỎ đợt 2: GAME VỪA KHUNG + TAB NỀN ỔN ĐỊNH. Máy Android 12L / 13 / 14 / 15: không ép game đổi cỡ nữa → thu
#                       nhỏ tab thì Android thu nhỏ CẢ HÌNH game vừa cửa sổ (không tràn viền; game mở sau khi đặt là vừa ngay). Android 10–15:
#                       nút mới 🖼 "Mở lại vừa khung" (cpapi do=refit) mở lại game ngay trong cửa sổ cho game vẽ đúng cỡ (game khởi động lại;
#                       Android 9 báo chưa hỗ trợ, không tắt game). Tab nhỏ
#                       bị app khác che: miễn tối ưu pin / nhóm đang dùng / cho chạy nền, đưa lên lại bằng `am task focus` (không gửi lệnh
#                       mở cho game), phonectl giữ tới 64 app chạy nền. Cập nhật cpapi (bật lại ~2 giây) + phonectl; máy khách KHÔNG tắt.
#        23/11a — 🗗 TAB CỬA SỔ NHỎ (như Redfinger): cpapi bản 23/11a có /cpapi/<máy>/win — khách bấm "Thu nhỏ tab" (web / app) → app đang
#                       mở (VD Roblox, bản clone) thành cửa sổ nổi ngay trên màn hình máy, vẫn chạy + điều khiển được; kéo thanh trên cùng để dời,
#                       kéo mép để đổi cỡ; "Sắp xếp tab" xếp mọi cửa sổ thành lưới; "Phóng to tab" trả về toàn màn. Chỉ cập nhật cpapi
#                       (bật lại ~2 giây, máy khách KHÔNG tắt). Máy Android 9 chưa từng khởi động lại từ 17/11 → khách bấm Khởi động lại 1 lần.
#        22/11b — ▦ XEM TẤT CẢ VPS GPU: trạm máy PC (pcrelay.py 22/11b) nhận Ô XEM TRƯỚC — chỉ xem, không đá người đang điều khiển. Không ai
#                       điều khiển → máy PC phát 1 luồng nhỏ (480p, 8 khung/giây, ~350 kbps); đang có người điều khiển → ô chỉ nhận khung khoá thưa.
#                       Máy PC KHÔNG cần cập nhật. Phát hình (bluestream) bật lại ~10 giây. Tắt ô xem trước máy PC: PC_PREVIEW=0 trong cloudphone.conf
#        22/11a — 🌐 PROXY RIÊNG TỪNG CLOUD PHONE: khách dán IP:Port:User:Pass (web / app) → cpapi (bản 22/11a, chỉ chủ máy) → phonectl
#                       proxy → cbproxy (Go, chạy root TRONG máy Android: iptables bắt TCP của app → proxy SOCKS5 / HTTP của khách).
#                       Proxy chết / sai mật khẩu → máy tự đi mạng thường. phonectl tự tải windows/cbproxy-x86_64 (md5 ghim) lần đầu dùng.
#                       Bật lại tự động: máy bật / khởi động lại / vòng 5 phút. Máy PC (VPS GPU) KHÔNG đụng. Xem: python phonectl.py proxy TÊN --get
#        21/11a — TRẠM TRUNG CHUYỂN MÁY PC CHO THUÊ (đợt 2 của "Máy PC"): thêm file pcrelay.py cạnh bluestream.py. Máy PC thuê tự nối RA cổng
#                       phát hình của máy chủ này rồi chờ; khách mở điều khiển máy PC trên web / app cũng nối vào đây → máy chủ ghép 2 kết nối
#                       (hình máy PC → khách, chuột phím khách → máy PC; máy chủ KHÔNG giải mã hình). Phần máy điện thoại KHÔNG đổi.
#                       Cần SQL v43 trên web. Tắt trạm trên 1 máy chủ: `python phonectl.py setconf PC_RELAY=0` rồi chạy lại lệnh này.
#        19/11a — BỘ NHỚ MÁY KHÁCH THEO CẤU HÌNH + KHÁCH MUA THÊM: máy khách MuMu chỉ có 2,9GB (máy mẫu tạo ở "chế độ ổ nhỏ" → máy nhân
#                       bản cũng vậy). phonectl: máy TẠO TỪ BẢN NÀY lúc lên lần đầu tự nới /data (ngay lúc máy chạy, giữ dữ liệu, ~1 giây)
#                       theo RAM: dưới 4GB → 8GB · 4–7GB → 13GB · từ 8GB → 16GB (web chạy SQL v40 thì web quyết định cỡ). Khách MUA THÊM
#                       bộ nhớ trên web (admin bật + đặt giá) → cloudphoned gọi `phonectl disk TÊN --gb N` → nới ngay, không tắt máy;
#                       máy đang ngủ thì nới lúc bật; nới không được → tự hoàn tiền. MÁY CŨ ĐỂ NGUYÊN (chủ máy chọn) trừ khi khách mua.
#                       Xem: `python phonectl.py bonho` · nới 1 máy cũ: `python phonectl.py bonho --sua TÊN` · tắt: setconf DISK_FIX=0
#        18/11a — MÁY KHÁCH CHỈ TỰ NGỦ KHI BỎ KHÔNG 18 GIỜ (trước: 30 phút — khách treo máy kêu "máy cứ tự nghỉ"). phonectl chỉ cho ngủ khi
#                       18 giờ liền không ai mở máy + không thấy máy có việc (game / app ở màn trước, app chạy nền) + 30 phút gần nhất máy
#                       đứng yên. Máy treo game KHÔNG bao giờ bị tắt. Đổi số giờ: IDLE_STOP_H trong cloudphone.conf · tắt hẳn: IDLE_STOP_MIN=0
#        17/11h — TỰ TẮT TIẾNG WINDOWS CỦA MÁY CHỦ (máy khách phát tiếng game ra loa máy chủ; khách không nghe tiếng từ máy chủ nên không
#                       ảnh hưởng): lệnh này tắt ngay, phonectl (chống kẹt) kiểm 10 phút / lần — chỉ bật nút mute của loa Windows, KHÔNG
#                       đụng giả lập. Thôi tự tắt: `python phonectl.py setconf HOST_MUTE=0` · bật tiếng lại: `python phonectl.py tattieng --bat`
#        17/11g — MÁY CHỦ BỊ TẮT NGANG (mất điện / bấm reset / sập) LÀM HỎNG FILE HỆ THỐNG ANDROID của máy khách đang chạy (roles.xml rỗng…)
#                       → Android sập liên tục, không bao giờ lên, khách "thức dậy… quay mãi". phonectl: tự đổi tên file hỏng (Android tự
#                       tạo lại, GIỮ dữ liệu khách) ở mọi chỗ chờ máy lên — khách mở máy, đợt bật sau khi máy chủ khởi động lại, chống kẹt,
#                       lệnh ksfix; lệnh mới `phonectl.py khammay TÊN` (chỉ đọc): nói VÌ SAO máy không lên. bluestream: máy lên lâu thì báo
#                       thật cho khách; bật lỗi → tự khám máy ghi nhật ký. Lệnh này: máy sửa rồi vẫn không lên → in kết quả khám máy
#                       (KHÔNG còn gợi ý xoá máy), báo số lần máy chủ bị tắt ngang 3 ngày qua, báo khách mở máy ngủ lên trong bao lâu.
#        17/11f — MÁY CHỦ KHỞI ĐỘNG LẠI: phonectl bật máy khách SONG SONG (máy 72 luồng: 4 máy cùng lúc; trước: từng máy một, mỗi máy chờ
#                       tới 5 phút), máy có khách vừa dùng lên trước, khách mở máy nào máy đó được chen lên, máy ảo treo lúc bật tự tắt
#                       hẳn + bật lại 1 lần · KHÔNG MẤT DỮ LIỆU: khởi động lại máy chủ bằng nút trên web / lệnh `phonectl.py rebootserver`
#                       / `phonectl.py tatem` → Android tự ghi dữ liệu rồi tắt (trước: tắt ngang); bấm Restart bằng tay → bảng kịp bảo mọi
#                       máy ghi dữ liệu xuống đĩa · MÁY ĐÃ HUỶ: cloudphoned tự dọn ~1 phút sau khi bật rồi 10 phút / lần (trước 30 phút),
#                       dọn cả máy MẤT TÊN ("Android Device-N") của khách đã huỷ; lệnh A dọn ngay · HÌNH VỠ: bluestream không bao giờ gửi
#                       khung thiếu lát, không học sai cách chia lát (lỗi làm hình vỡ mãi), nhớ cách chia qua lần bật lại bộ nén
#        17/11e — bluestream: DÁN CHỮ VÀO TERMUX (Termux bỏ qua phím PASTE → khách bấm "Dán chữ" mà Termux đứng im → nay dán bằng
#                       Ctrl+Alt+V của Termux) · HẾT KẸT HÌNH VỠ Ô SAU KHI MẠNG YẾU (mức mạng yếu nhớ từ lâu không còn kéo phiên mới xuống
#                       272x480; khách tự chọn chất lượng → dò lại từ đầu; yên 3 phút → bỏ trần cũ) · ghép lát chờ thêm khi còn thiếu lát
#        17/11a — MÁY CHỦ LDPLAYER (Android 9): khách mở máy chỉ thấy OFFLINE (máy chủ quay cửa sổ LDPlayer, Windows đóng phiên quay
#                       ngay) → bluestream: máy chủ LDPlayer mặc định lấy hình thẳng từ Android, phiên quay bị đóng thì tự chuyển ·
#                       lệnh này tự ghi CAPTURE=scrcpy · LDPlayer vừa cài chưa có máy nào ("không đọc được danh sách máy") →
#                       phonectl tự tạo máy gốc 'LDPlayer' rồi tạo máy khách · --kiemhinh không kết luận bừa khi máy chưa lên
#        phonectl     — 16/11k2: máy hỏng sổ khoá KHỞI ĐỘNG LẠI LIÊN TỤC (không bao giờ "lên", adb chập chờn) → canh + sửa ở mọi chỗ
#                       chờ máy lên, chống kẹt, lệnh ksfix canh tới khi nối được · trước khi tắt máy ảo: Android ghi hết dữ liệu xuống đĩa
#                       16/11k: SỔ KHOÁ ANDROID HỎNG (máy mới / máy đang chạy sập liên tục, màn đen, khách chờ hàng giờ) → tự
#                       sửa lúc máy lên + lệnh ksfix · đặt ảnh nền xong chờ giao diện lên thật mới giao máy
#                       16/11e: KHỞI ĐỘNG LẠI KHÔNG KẸT: xin lượt bật khi máy còn chạy rồi mới tắt (máy không nằm tắt chờ lượt) · lệnh
#                       tạo máy (nhân bản) nhường máy đang khởi động lại bật trước · chống kẹt: máy chủ bận thì để lần sau, không tắt
#                       máy rồi chờ CPU dịu · dấu "đang khởi động lại" ghi lúc tắt thật, kèm giờ chạy (không nhầm số PID cũ)
#        bluestream   — 16/11k: HẾT HÌNH VỠ / NHIỄU MÀU khi đổi FPS (cỡ hình chia hết 16, ghép đủ lát mỗi khung, dọn bộ nén cũ) ·
#                       chẩn đoán: python bluestream.py --kiemhinh TÊN_MÁY
#                       16/11e: nhận đúng lệnh khởi động lại còn chạy · quá 3 phút báo thật "máy chủ đang bận" · app PC không bị bảo
#                       bấm khởi động lại lần nữa khi máy đang khởi động lại
#        cpapi        — 16/11e: lệnh khởi động lại / đổi FPS / root / chế độ vẽ được chờ tới 40 phút (trước 2 phút → bị cắt giữa chừng,
#                       máy nằm tắt, khách thấy "Không khởi động lại được … timed out")
#        cloudphoned  — 16/11h: máy chủ đang "Ngừng nhận máy" → giữ đơn admin tạo máy thử ở đó (không chuyển đi)
#                       16/11g: máy chủ tạo máy mà máy không lên → tự ngừng nhận đơn 20 phút + báo admin
#                       16/11f: đơn tạo máy quá 30 phút chưa lên → tự huỷ + hoàn tiền, báo khách tạo máy mới (SQL v36) · đơn đã
#                       huỷ không "sống lại" (máy tạo dở tự xoá) · máy chủ đang quá tải tạo máy → tạm nhường đơn mới cho máy chủ khác
#                       16/11e: đơn ADMIN chọn máy chủ GẦN ĐẦY (≥ 80%) → tự chuyển sang máy chủ còn trống nhất
#        cloudphoned  — 16/11d: TRẦN 100 NHÂN mỗi máy chủ (trước 68) · đơn mới ƯU TIÊN máy chủ còn trống (tính cả nhân đã cấp) · tạo máy
#                       mà máy chủ hết chỗ → TRẢ ĐƠN cho máy chủ khác còn chỗ (không hoàn tiền nhầm), máy chủ đó nghỉ nhận đơn 5 phút
#        bluestream   — 16/11c: HÌNH SẠCH KHI LƯỚT (khung khoá 2 giây, bộ đệm lớn hơn, nén đẹp hơn, mạng yếu thì bớt điểm ảnh thay vì vỡ ô)
#                       · máy đang KHỞI ĐỘNG LẠI → khách mở máy được báo "đang khởi động lại, tự vào khi máy lên" (không báo lỗi)
#        phonectl     — 16/11c: ghi dấu "máy đang khởi động lại" cho phát hình biết
#        bluestream   — 16/11a: hết quay mãi "Máy chủ chưa bật được hình" (máy tắt / Android chưa lên → tự gọi bật máy đang TẮT, báo
#                       khách rõ + nút Khởi động lại máy) · MẠNG YẾU vẫn mượt (khung khoá theo giây thật, đo sức đường truyền để hạ
#                       đúng mức ngay, nhớ trần, bắt đầu nhẹ theo gợi ý của app)
#        phonectl     — 16/11: KHÁCH TỰ ĐỔI FPS (bật máy là ghi FPS khách chọn) · khách bấm Khởi động lại mà máy treo → tắt hẳn đúng
#                       máy đó rồi bật · wake báo WAKE_RUNNING và KHÔNG bật chen ngang lệnh khác đang làm dở với máy đó
#        phonectl     — 15/11: ĐỔI ANDROID lỗi "chưa tạo được máy mới": MuMu báo "mainnx request failed" lúc nhân bản máy mẫu →
#                       tự mở lại chương trình chính MuMu rồi nhân bản lại (trước chỉ bật / tắt máy mới tự mở lại); tin báo lỗi ghi rõ LÝ DO
#        cloudphoned  — tự sửa an toàn hơn (không tắt phát hình chỉ vì máy chủ chậm trả lời, bớt tin Telegram rác),
#                       máy mới / đổi Android chưa lên thì CHƯA giao cho khách (hết cảnh mở ra màn đen)
#        bluestream   — 13/11c: khách mở máy → bật sáng màn hình Android trước khi lấy hình
#        panel        — mở bảng CloudBlue kiểu nào cũng tự bật A→Z (dịch vụ + máy khách) nếu chưa chạy gì
#        cloudphoned  — TRẦN CỨNG mỗi máy chủ: cấp tới 68 nhân / 112GB là ngừng nhận (không bán vượt); hết hạn / huỷ / đổi Android
#                       xoá hẳn máy + dữ liệu, máy sót tự dọn 30 phút / lần
#        phonectl     — GIÃN CÁCH BẬT MÁY: tối đa 2 máy cùng khởi động (khách đang chờ được 3), cách nhau 20 giây
#        17/11e — phonectl: GIẢ LẬP CHẠY LẪN QUYỀN ADMIN (lệnh A dán vào PowerShell thường → máy bật từ đó chạy quyền thường, bảng chạy
#                       Admin → MuMu "Unable to start the Android Device … administrator privileges", không bật được máy nào) → không
#                       bật máy từ cửa sổ khác quyền + lệnh `quyen --sua` bật lại đúng máy chạy sai quyền. Lệnh A: phải chạy CÙNG quyền
#                       với bảng (thường là Admin), khác quyền thì dừng ngay từ đầu, không đụng gì
#        24/11a — phonectl: MuMu tạo máy mẫu ĐÚNG bản Android bằng lệnh (create --version 12/15 --mini; trước đây tạo mới luôn ra
#                       Android 15 → không tạo được tpl_a12) · lệnh A: máy chủ MuMu còn thiếu máy mẫu tpl_a12 / tpl_a15 → TỰ TẠO (tự đặt
#                       tên, để TẮT) · cloudphoned báo tên máy Windows (web nối máy chủ với điều khiển từ xa)
#        24/11b — BẢN MỚI TỰ CÀI, không cần bấm: GitHub có bản mới chưa máy chủ nào chạy → máy chủ ÍT KHÁCH NHẤT tự cài thử trước
#                       (hỏi GitHub 15 phút / lần), chạy ổn đủ thời gian chờ (web: 🛠 Quản lý, mặc định 20 phút) → các máy chủ khác tự
#                       theo · vừa tạo máy mẫu → cloudphoned đọc lại NGAY, web bán thêm bản Android đó sau ≤ 30 giây (trước: tới 10 phút)
#   2. Bật lại đúng dịch vụ vừa thay / đang chạy bản cũ (bảng CloudBlue tự bật lại sau 5 giây) — không đụng máy khách
#   3. Tự chạy khi Windows khởi động lại: tác vụ / lối tắt phải có --auto · bảng mở mà chưa chạy gì → mở lại bảng kiểu tự bật
#   4. Kiểm cổng phát hình, đường hầm Cloudflare
#   5. Kiểm từng máy khách: nối adb, Android đã lên chưa, bật sáng màn hình, màn đen
#   6. Máy chưa lên / mất adb / đen ở màn hình chính → ép khởi động lại. Máy đen mà đang mở app/game → KHÔNG đụng, chỉ báo
#      (game treo máy hay tắt hình cho nhẹ). Máy khách tắt ngoài ý muốn → bật lại.
#   Chạy:  python sua-tat-ca.py            · chỉ kiểm, không thay / không bật lại gì:  python sua-tat-ca.py --chi-kiem
#          tự cập nhật (cloudphoned / web admin gọi — không có người xem, không đụng máy khách):  python sua-tat-ca.py --tu-dong
import ast, concurrent.futures as cf, datetime, json, os, re, struct, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
except Exception: pass

def _ssl_ca_extra():
    """28/11f · Windows cũ (10 1511 Lite): kho chứng chỉ gốc của Windows có thể thiếu → Python báo CERTIFICATE_VERIFY_FAILED khi tải từ
       GitHub / Supabase. Nạp THÊM bộ chứng chỉ gốc Mozilla có sẵn trên máy (certifi / bản trong pip / CloudBlue PC) cho mọi kết nối HTTPS —
       chỉ thêm, không bớt chứng chỉ nào của Windows."""
    if os.name != "nt": return
    try:
        import ssl
        if getattr(ssl, "_cb_extra", None) is not None: return
        cands = [os.environ.get("SSL_CERT_FILE") or "", r"C:\CloudBluePC\os\cacert.pem"]
        for mod in ("certifi", "pip._vendor.certifi"):
            try: cands.append(__import__(mod, fromlist=["where"]).where())
            except Exception: pass
        extra = [x for x in dict.fromkeys(cands) if x and os.path.isfile(x)]
        ssl._cb_extra = extra
        if not extra: return
        base, keep = ssl._create_default_https_context, {}
        def ctx(*a, **k):
            if a or k or "c" not in keep:
                c = base(*a, **k)
                for x in extra:
                    try: c.load_verify_locations(cafile=x)
                    except Exception: pass
                if a or k: return c
                keep["c"] = c
            return keep["c"]
        ssl._create_default_https_context = ctx
    except Exception: pass
_ssl_ca_extra()

#        02/01r6 — 📉 GIẢM 70% BĂNG THÔNG SUPABASE: cloudphoned chỉ hỏi máy của CHÍNH server này (trước đây 15 giây một lần tải về mọi máy của mọi server,
#                 200 KB × 17 server ≈ 18 GB/ngày → vượt hạn mức, từ 27/01/2027 Supabase sẽ chặn cả web). bluestream chỉ hỏi đúng ô lưu lượng 1.1.1.1.
#        02/01r7 — 🌐 THAY ĐỔI IP MÁY nhiều IP hơn hẳn: cbvpn 02.01b chạy sẵn trên máy chủ (VPN_LUON=0 = tắt), gom ~500 máy VPN nhanh + ~1.300 IP Tor,
#                 nút « Vào web Roblox » (XR) + « Ngẫu nhiên » (XA), các máy chủ chia sẻ danh sách cho nhau (GET /cpapi/vpnds, ký HMAC). #180
#                 Bỏ hẳn « rớt VPN thì ngắt mạng »: VPN rớt → tự về mạng thường, không bao giờ mất điều khiển. #181
#        02/01r8 — 🌐 THAY ĐỔI IP MÁY mở là dùng được ngay: bản mới tải về TRƯỚC rồi mới thay (bản cũ vẫn chạy), file đang bị giữ thì đổi tên để thay, tải hỏng thử lại sau 10 giây
#                 (trước nghỉ cứng 10 phút), công cụ đang khởi động lại vẫn có danh sách nước đã nhớ, tên lựa chọn trung tính « IP tốt nhất » (mã XT), tình trạng công cụ báo lên admin (sw.vpn).
#                 #186: nhà mạng trả sai địa chỉ vài tên miền (127.0.0.1) nên đã đổi IP mà trang web vẫn thiếu phần — nay hỏi tên miền cũng đi qua IP mới (cbproxy 02.01a).
#        02/01r9 — 🌐 THAY ĐỔI IP MÁY đổi xong là ra IP mới NGAY: trước đây trang đang mở bấm tải lại vẫn hiện IP cũ vì trình duyệt dùng lại kết nối cũ. Nay kết nối cũ đang rảnh bị đóng
#                 liền (cbproxy 02.01b trong máy, cbvpn 02.01c trên máy chủ); trang đang tải dở được tải nốt, không cắt ngang. #185
#                 Máy thật trống đang ngủ sâu mà admin mở xem: gỡ lệnh ép ngủ (trước chỉ bật màn nên đồng hồ, báo thức, mạng nền đứng yên suốt lúc xem). #185
#        02/01r10 — ⏰ Máy thật trống mở xem là đồng hồ, báo thức, mạng nền chạy ngay: luồng canh riêng 3 giây gỡ lệnh ép ngủ sâu (r9 để ở cuối vòng chính nên hơn 5 phút vẫn chưa tới lượt).
#                 Chỉ máy chủ điện thoại thật; không khởi động lại bộ phát hình, không đụng máy khách đang thuê. #185
#        03/01r1 — 🌐 THAY ĐỔI IP MÁY: nước ít máy mà máy đó không trả lời thì bỏ sau 8 giây (trước chờ 45 giây) và loại khỏi danh sách; nước chậm mở Tor song song nên nhanh hơn (cbvpn 03.01a). #184 #185
#                 Bản mới tự bắt đầu ở máy chủ thử trước, không còn bị máy chủ điện thoại thật chặn.
VER = "03/01r1"
GEN0 = 2026120301                                 # 03/12a: đời ĐẦU TIÊN có "số đời" (dòng cb-gen trong mỗi file máy chủ) — file trên GitHub phải ≥ số này VÀ ≥ file đang chạy
B = os.environ.get("CB_HOME") or os.path.dirname(os.path.abspath(__file__))
ADB = os.path.join(B, "platform-tools", "adb.exe")
PHONECTL = os.path.join(B, "phonectl.py")
LOGS = os.path.join(B, "logs")
REPO = "lvhien205hn-eng/cloudblue"
NW = 0x08000000 if os.name == "nt" else 0
ONLY_CHECK = "--chi-kiem" in sys.argv
REMAKE = "--lam-moi-may-ma" in sys.argv          # tạo lại máy MỚI cho khách có máy "ma" (web còn thuê, máy chủ mất hẳn máy)
REMAKE_BROKEN = "--lam-moi-may-hong" in sys.argv  # máy ép khởi động lại rồi vẫn KHÔNG lên → xoá máy hỏng + tạo lại máy mới (mất dữ liệu)
NO_UPDATE = ONLY_CHECK or "--khong-cap-nhat" in sys.argv
AUTO = "--tu-dong" in sys.argv                    # 23/11f: máy chủ TỰ chạy (web admin bấm Cập nhật / cloudphoned tự theo máy chủ khác) — không có
                                                  # người xem: chỉ thay bản mới + bật lại dịch vụ + kiểm tự chạy / mạng, KHÔNG kiểm / sửa máy khách
STATE_F = os.path.join(LOGS, "cap-nhat.json")     # 23/11f: kết quả lần cập nhật gần nhất — cloudphoned báo lên web (thẻ máy chủ), máy chủ khác nhìn để tự theo
RUN = {"changed": [], "p_upd": [], "p_rst": [], "probs": [], "done": False}
ENV = dict(os.environ, PATH=os.path.join(B, "platform-tools") + os.pathsep + os.environ.get("PATH", ""), PYTHONIOENCODING="utf-8",
           PYTHONUTF8="1", ADB_LOCAL_TRANSPORT_MAX_PORT="5553")
# (đường dẫn trên GitHub, tên file trên máy chủ, dấu chắc chắn của bản mới, dịch vụ)
FILES = [("realphone/real_daemon.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned"),
         ("realphone/real_stream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream"),
         ("realphone/vnrelay.py", "vnrelay.py", 'VNRELAY_VER = "21/12r7"', None),            # 21/12r7 · #46: riêng máy thật (nối thẳng LAN tới trạm nhà cùng modem) — xem NEW_WITH
         ("windows/pcrelay.py", "pcrelay.py", 'PCRELAY_VER = "03/12n"', "bluestream"),      # file MỚI của bluestream (trạm máy PC) — xem NEW_WITH
         ("realphone/real_panel.py", "panel.py", 'PANEL_SUB = "30/11e"', "panel"),
         ("realphone/real_api.py", "cpapi.py", "cpapi bản 10/12j", "cpapi"),
         ("realphone/real_block.py", "real_block.py", 'REAL_BLOCK_VER = "17/12r4"', "cloudphoned"),
         ("realphone/realvsync.py", "realvsync.py", 'VSYNC_VER = "19.12v3"', "cloudphoned"),   # 21/12r1 · file MỚI: nhịp quét 60 Hz cho bo không tấm nền
         ("realphone/realadbwd.py", "realadbwd.py", 'ADBWD_VER = "21.12v3"', "cloudphoned"),   # 21/12r5 · #39 #41 · canh adbd treo + dự phòng cổng 5556 khi adbd kẹt cứng
         ("realphone/realweb.py", "realweb.py", 'REALWEB_VER = "21.12v1"', "cloudphoned"),    # 21/12r8 · #48 #49 · tự lấy & cập nhật WebView + Chrome cho máy thật
         ("realphone/realclone.py", "realclone.py", 'REALCLONE_VER = "02.01v3"', "cloudphoned"),   # 02/01r2 · #167: 🧬 clone trên bo Samsung đã root + tự bỏ hồ sơ rỗng (#129)
         ("realphone/realnet.py", "realnet.py", 'REALNET_VER = "21/12r3"', "cpapi"),   # 21/12r2 · file MỚI: nghe gói xin IP của Box P30
         ("windows/vpsrelay.py", "vpsrelay.py", 'VPSRELAY_VER = "03/12l"', None),
         ("windows/maythat.py", "maythat.py", 'MAYTHAT_VER = "03/12l"', None),              # 03/12l · file MỚI (kiểm / chuẩn bị điện thoại thật + box phone) — cài kèm cpapi
         ("windows/reallan.py", "reallan.py", 'REALLAN_VER = "27/12r1"', "cloudphoned"),    # 27/12r1 · Box P30 LAN + lọc members từng box + hiệu chỉnh số khe box theo đèn/USB + gợi ý cứu USB/OTG
         ("windows/realphone.py", "realphone.py", 'GUARD_VER = "02.01r1"', "cloudphoned"),  # 02/01r3 · #170/#171 tắt sạch sâu dấu ADB trong bộ nhớ + 01/01r4 · #159 nén RAM sâu hơn + 01/01r3 · #152 giữ RAM trống + 01/01r1 · #151 game cấm ADB + 26/12r1 · #71 pin luôn đầy bo không pin + #19 khoá trang Cài đặt + vòng đời máy thật + SAI APK installer + chẩn đoán sâu root/model box
         ("windows/realtools.py", "realtools.py", "def real_rootcfg_get(", "cpapi"),       # 17/12r1 · công cụ máy thật + selftest + probe + real_sh_validate
         ("windows/cbvpnctl.py", "cbvpnctl.py", 'VPN_CTL = "02/01r9"', None),              # 02/01r5 · #173: Thay đổi IP máy (cbvpn) — cài kèm cpapi, xem NEW_WITH
         ("windows/remake.py", "remake.py", "def is_real_phone_row(", None),               # 14/12j · phân tách máy thật khi kiểm làm mới máy khách
         ("windows/bang-may-that.pyw", "bang-may-that.pyw", 'LAN_VER = "17/12r1"', None),   # 17/12r1 · bảng điều khiển máy chủ máy thật (+ cột Khe + dòng tổng Box)
         ("windows/cai-may-that.pyw", "cai-may-that.pyw", "def _resolve_adb_serial(", None)]
SHARED_SVCS = {"reallan.py": ("cloudphoned", "cpapi"), "realtools.py": ("cloudphoned", "cpapi"),
               "real_block.py": ("cloudphoned", "cpapi"), "realphone.py": ("cloudphoned", "cpapi"), "realclone.py": ("cloudphoned", "cpapi")}
def svcs_for_file(local, svc):
    """17/12r7 · trả tuple dịch vụ cần bật lại khi file `local` đổi (module dùng chung bật lại cả cloudphoned + cpapi)."""
    return SHARED_SVCS.get(local) or (svc or local,)
#              # 03/12k · file MỚI (thay VPS trung chuyển bằng SSH) — cài kèm cpapi, xem NEW_WITH
# 03/12a · LỚP BẢO VỆ PHẢI CÓ trong từng file trước khi cài. 30/11 và 02/12 có người sửa trên BẢN CŨ rồi tải cả file lên GitHub → mất lớp chặn
# "vào nhầm máy khách khác" (30/11e) mà dấu bản vẫn khớp. Thiếu 1 dòng dưới đây = file trên GitHub là bản cũ / bị cắt → KHÔNG cài, giữ bản đang chạy.
MUST = {"cpapi.py": ("def vpnds_get(", "def vpn_cfg_on(", "def real_clone_sweep(", "realtools.play_swipe(", "def _play_read(", "def win_own(", "def real_clone_do(", "realnet.box_net_check(", "def real_stock_suggest_one(", "def real_stock_restore_api(", "def real_gfix_one(", "def _real_read_gsf(", 'force=bool(b.get("force"))', "def local_row(", "def port_owners(", "def _macro_alive(", "def _macro_rule(", "def _macro_wake_real(", "def _macro_input(", "def real_keep_apps_one(", "def real_reboot_run(", "real-box-auto", "def _box_text_fix(", "def real_box_relabel(", "def real_box_calib(", "def real_box_locate("),
        "bluestream.py": ("def _over_tick(", "sess.last_rx = time.time()", "def rtc_ev(", "def rtc_mob(", "def rtc_capk(", "if time.time() - self.last_rx <= 15:", "def phones_local(", "def node_parked(", "def gfx_probe(", "def sec_plan(", "def sec_daemon_up(", "def decl_fps(", "class ScrcpyAudio", "def silence_plan(", "class RtcHub", "def ensure_cbrtc(", "def rtc_sdp_add_vps(", "def set_rate(", "def cmd_jar(", "def cmd_strike(", "def cbv_b_strike(", "def real_hz(", "def rtc_pd(", "def _rtc_fast(", "def ime_parse(", "def paste_how(", "def q_pick(", "def _pace_wait(", "def _sess_alive(", "REAL_RECENTS_HEAL_SH", "def recents(", "def real_touch_screen(", "def resolve_real_lan_target(", "def hr_us(", "class PtsMap", "class TsGrid", "def _rtc_fall_mem(", "DIMS_UP_LAG_S = ", "RTC_RS_CUT = "),
        "cloudphoned.py": ("def real_undoze_tick(", "def real_adb_sach_plan(", "def real_ram_plan(", "def real_adb_off_plan(", "def real_own_reason(", "def real_win_heal(", "def real_clone_heal(", "def real_net_hold_plan(", "def _box_auto_boxes(", "def real_bat_pin(", "def real_guard_job(", "def _real_power_publish(", "def real_web_fix(", "def real_adbwd_fix(", "def real_vsync_fix(", "def vs_gate(", "def real_gfix_stage(", "def _real_gfix_run(", "def _real_gsf_update(", "def _real_run_sec(", "def node_guard(", "def gen_of(", "def sua_gen_local(", "def _bg_home(", "def gpu_temp5(", "def crash_parse(", "def _q_mine(", "def real_do_pif(", "def real_files_apk(", "def _cf_loop(", "def _bg_quyen(", "def _idle_use(", "def _bg_wp_all(", "def real_keep_idle_ok(", "def real_merge_info_cert(", "def real_block_guard(", "def check_real_cpapi_on_startup(", "def _tcpip_arm_pick(", "def _box_auto_state(", "def _box_fast_loop(", "def _usb_topo_refresh("),
        "panel.py": ("def ask_identity(", "def handoff_admin(", "def real_integrity_az(", "def real_lan_az(", "--post-update"),
        "phonectl.py": ("def gfx_boot_fix(", "def gfx_renderer(", "def _wp_by_app(", "def set_launcher(", "def share_lock(", "def cpufair_plan(", "def dup_due(", "def _ngu_off(", "def home_bg(", "def wp_sync(", "def _deep_rm(", "def stale_due(", "def lite2_plan(", "crash_hold() {", "own_stop() {", "kill_recent() {", "on_screen() {"),
        "pcrelay.py": ("self.adm_told", "def _recheck("),
        "vnrelay.py": ('VNRELAY_VER = "', "def udp_port(", "def lan_ipv4(", "def home_lan_ip(", "def connect_addr("),
        "vpsrelay.py": ("def bootstrap(", "def chk_params(", "def clean("),
        "maythat.py": ("def check_all(", "def plan_of(", "def list_devs("),
        "cbvpnctl.py": ("CBVPN_FILE = (", "def san_sang(", "def _giai_nen_an_toan(", "def _tai_file(", "def kiem_vpnds(", "def chia_se_tu_dong("),
        "reallan.py": ("def list_unified(", "def scan_and_connect(", "def resolve_target(", "def enable_phone_lan_adb(", "def probe_phone_net(", "def ensure_phone_lan(", "def diagnose_box_p30(", "def disconnect_lan_targets(", "def resolve_box_slots(", "def connect_lan_target(", "def usb_slot_order(", "def collect_usb_topo(", "def usb_slots_from_calib(", "def usb_calib_infer("),
        "realvsync.py": ("def ensure(", "def undo(", "def parse_status(", "def need(", "BIN_XZ64"),
        "realadbwd.py": ("def ensure(", "def undo(", "def parse_status(", "start_backup", "stop_backup"),
        "realclone.py": ("def script(", "def parse(", "def run(", "def need_fix(", "def empties(", "sweep() {", "def cap(", "CBC_END"),
        "realweb.py": ("def installed(", "def store_get(", "def harvest(", "def need(", "def idle_ok(", "def apply("),
        "realnet.py": ("def parse_dhcp(", "def judge(", "def listen(", "def box_net_check("),
        "real_block.py": ("def scan_sec(", "def normalize_cfg(", "def check_package(", "def inspect_apk_file(", "def scan_and_remove(", "def apply_private_dns(", "def keep_and_reenable_apps(", "def parse_top_pkg(", "def guard_decide("),
        "realphone.py": ("ao_hide() {", "def adb_signs(", "def launcher_perms(", "def launcher_digests(", "ram_ao() {", "ram_tick() {", "def ram_on_mode(", "def restore_lite(", "ram_squeeze() {", "def adb_off_pkgs(", "def battery_pin_plan(", "def parse_power_state(", "def parse_preload_pkgs(", "def is_factory_first_install(", "def detect_factory_base_pkgs(", "def hide_icons(", "def oem_reboot_block(", "def read_gsf(", "def ensure_gsfid(", "def guard_script(", "def lock_home(", "def verify_report(", "keep_lan_adb", "RECENTS_HOMES", "def setup_integrity(", "def _remove_accounts_ui(", "def parse_account_auth_pkgs(", "def pif_prop_fetch(", "def hide_magisk_manager(", "def ensure_apk_installer(", "APK_INSTALLER_KEEP", "def sai_apk_fetch(", "def root_supported_hw(", "def parse_cmdline_hw(", "def zygisk_assistant_fetch(", "def magisk_apk_fetch(", "def game_stability_cmds(", "def game_anticheat_hardening_cmds(", "def parse_deep_diag(", "def tricky_store_fetch(", "def install_keep(", "crash_hold() {", "own_stop() {", "kill_recent() {", "on_screen() {", "def _b64_in("),
        "realtools.py": ("def real_vpn_set(", "def play_swipe(", "def monkey_sh(", "def _play_norm(", "def play_say(", "def win_tach(", "def suggest_stock_firmware(", "def verify_stock_package(", "def real_stock_restore_one(", "def real_rootcfg_get(", "def real_px_apply(", "def real_busy_set(", "def real_req_take_all(", "def real_req_take_ex(", "def real_integrity_apply(", "def real_az_all(", "def real_root_force_now(", "def real_deep_diag(", "def real_sh_validate(", "def real_selftest_run(", "def real_probe_run(", "def real_cert_state(", "def real_lan_persist_diag(", "def real_locate_run("),
        "remake.py": ("def is_real_phone_row(",),
        "bang-may-that.pyw": ("def act_show_stock_fw(", "def adb_devices(", "def _build_lan_tab(", "def act_update_software(", "def act_integrity_all(", "--post-update"),
        "cai-may-that.pyw": ("def act_stock_restore(", "def act_stock_suggest(", "def adb_devices(", "def _resolve_adb_serial(", "def probe_device(")}
GEN_RX = re.compile(rb"cb-gen:\s*(\d{8,12})")
def gen_of(data):
    """Số đời ghi trong file máy chủ (dòng "cb-gen: <số>") — file cũ chưa có dòng này = 0."""
    m = GEN_RX.search(data or b"")
    return int(m.group(1)) if m else 0
NEW_WITH = {"pcrelay.py": "bluestream.py", "vnrelay.py": "cloudphoned.py", "vpsrelay.py": "cpapi.py", "maythat.py": "cpapi.py", "cbvpnctl.py": "cpapi.py",
            "reallan.py": "realphone.py", "real_block.py": "realphone.py", "realvsync.py": "realphone.py", "realadbwd.py": "realphone.py", "realweb.py": "realphone.py", "realclone.py": "realphone.py", "realnet.py": "realphone.py"}       # file mới chưa từng có trên máy chủ: vẫn cài nếu máy chủ có file đi cùng (reallan.py & real_block.py cài kèm realphone.py trên máy chủ máy thật)
MARK_RUN = {"cloudphoned": "cloudphoned bản 10/12z", "bluestream": "bản 06/12g: lệnh tại chỗ cho bộ nén", "cpapi": "cpapi bản 10/12j"}   # dòng khởi động của bản mới (trong nhật ký)
SVC_RX = {"cloudphoned": r"cloudphoned\.py\W*$", "bluestream": r"bluestream\.py\W*$", "cpapi": r"cpapi\.py\W*$"}
SVC_LOG = {"cloudphoned": "cloudphoned.log", "bluestream": "phat-hinh.log", "cpapi": "cpapi.log"}
SVC_VN = {"cloudphoned": "nhận đơn (cloudphoned)", "bluestream": "phát hình (bluestream)", "cpapi": "công cụ máy (cpapi)"}
SVC_FILE = {"cloudphoned": "cloudphoned.py", "bluestream": "bluestream.py", "cpapi": "cpapi.py"}
CYCLE_RX = r"phonectl\.py\S*\s+(?:restart|reconfig|resize|render|rootcfg|ramfix|rootfix(?!\s+--all))\s"   # khách đang khởi động lại / đổi cấu hình máy
HOME_PK = ("launcher", "lawnchair", "systemui", "keyguard", "trebuchet", "quickstep", "nexuslauncher", "com.android.settings")

def say(*a): print(*a, flush=True)

def run(cmd, t=30, raw=False):
    """Chạy 1 lệnh → chữ (hoặc byte). Không bao giờ ném lỗi; quá giờ → '' (chương trình bị tắt)."""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=t, creationflags=NW, env=ENV, stdin=subprocess.DEVNULL)
        return r.stdout if raw else (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return b"" if raw else ""

def run2(cmd, t=30):
    """(mã thoát, stdout + stderr) — mã -1 = quá giờ / không chạy được."""
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=t, creationflags=NW, env=ENV, stdin=subprocess.DEVNULL)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace") + (r.stderr or b"").decode("utf-8", "replace")
    except Exception as e:
        return -1, str(e)

def ps(script, t=90):
    return run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script], t)

def adb(*a, t=15, raw=False): return run([ADB] + [str(x) for x in a], t, raw)

def pctl(*a, t=600): return run2([sys.executable, PHONECTL] + [str(x) for x in a], t)

def tail(path, nb=2000000):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2); z = fh.tell(); fh.seek(max(0, z - nb)); return fh.read().decode("utf-8", "replace").splitlines()
    except Exception:
        return []

def conf():
    c = {}
    for ln in tail(os.path.join(B, "cloudphone.conf"), 300000):
        ln = ln.lstrip("﻿")
        if "=" in ln and not ln.lstrip().startswith("#"):
            k, v = ln.split("=", 1); c[k.strip()] = v.strip()
    return c

def listening(ports):
    out = run(["netstat", "-ano"], 40)
    if not out.strip(): return None
    return {p for p in ports if re.search(r":%d\s+(?:0\.0\.0\.0|\[::\]|127\.0\.0\.1):0\s" % int(p), out)}

class _Procs(list):
    """22/12h · kết quả procs(): .fail = True khi PowerShell quá giờ / lỗi — KHÔNG đọc được danh sách, KHÔNG có nghĩa « không chạy »."""
    fail = False

def procs(rx):
    """[(pid, số giây đã chạy)] các chương trình python* có dòng lệnh khớp rx.
       22/12h · máy chủ quá tải (win7 22/12: CPU 89–100 %) → Get-CimInstance quá 60 giây → trước đây ra danh sách rỗng = « KHÔNG chạy »:
       báo oan « nhận đơn: 0 bản » dù vẫn chạy, và có lúc tự bật THÊM 1 bản (chạy 2 bản nhận đơn). Giờ thiếu dòng CB_PS_OK → .fail = True."""
    out = ps("try { $all = @(Get-CimInstance Win32_Process -ErrorAction Stop) } catch { exit 3 }; "
             "$all | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match '%s' } | "
             "ForEach-Object { '{0} {1}' -f $_.ProcessId, [int]((Get-Date) - $_.CreationDate).TotalSeconds }; 'CB_PS_OK'" % rx.replace("'", "''"), 60)
    res = _Procs()
    for ln in out.splitlines():
        q = ln.split()
        if len(q) == 2 and q[0].isdigit() and q[1].lstrip("-").isdigit() and int(q[0]) != os.getpid(): res.append((int(q[0]), int(q[1])))
    res.fail = "CB_PS_OK" not in out
    return res

def procs_unknown(pr):
    """22/12h · True = KHÔNG đọc được danh sách tiến trình (máy chủ quá tải) — đừng coi là « không chạy »."""
    return not pr and bool(getattr(pr, "fail", False))

def py_cmdlines():
    return ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' } | ForEach-Object { $_.CommandLine }", 60)

def kill(pid): return run(["taskkill", "/PID", str(pid), "/F"], 30)       # CHỈ tắt đúng chương trình đó (không /T: giữ giả lập / adb)

# ------------------------------------------------------------------ 0. sổ ghi lần cập nhật (23/11f)
def state_read():
    try:
        d = json.load(open(STATE_F, encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def state_write(d):
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(STATE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False)
        os.replace(STATE_F + ".tmp", STATE_F)
    except Exception:
        pass

def pid_alive(pid):
    try: return str(int(pid)) in run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"], 30)
    except Exception: return False

def state_begin():
    """Ghi "đang cập nhật". Trả False khi lần chạy TỰ ĐỘNG này phải thôi vì đang có lần cập nhật khác chạy dở (dưới 30 phút, tiến trình còn sống).
    15/12r2 · Cho phép nhận bàn giao từ tiến trình cha sua-tat-ca.py (os.getppid()) khi máy chủ máy thật chuyển kênh sang sua-may-that.py."""
    if NO_UPDATE: return True
    st = state_read(); r = st.get("running") or {}
    if AUTO and r.get("pid") and r.get("pid") not in (os.getpid(), os.getppid()) and time.time() - float(r.get("start") or 0) < 1800 and pid_alive(r["pid"]): return False
    st["running"] = {"ver": VER, "start": int(time.time()), "auto": AUTO, "pid": os.getpid()}
    state_write(st); return True

def files_new():
    """{tên file: đã là bản mới (có dấu của bản này)} cho các file máy chủ này có."""
    res = {}
    for gp, local, mark, svc in FILES:
        lp = os.path.join(B, local)
        if not os.path.isfile(lp): continue
        try: res[local] = mark.encode("utf-8") in open(lp, "rb").read()
        except OSError: res[local] = False
    return res

def state_end():
    """Ghi kết quả. upd = phần CẬP NHẬT xong sạch (mọi file là bản mới + dịch vụ đã chạy bản mới). Sổ giữ:
       ver / at = bản máy chủ này đang chạy + lúc cài xong bản đó (chạy lại lệnh A cùng bản KHÔNG đổi "at" — máy chủ khác tính thời gian chạy ổn
       từ đó) · last = lượt gần nhất (kể cả lượt hỏng) · ok = lượt gần nhất không còn dòng ✗ nào."""
    if NO_UPDATE: return
    fn = files_new(); now = int(time.time())
    upd = bool(RUN["done"]) and not RUN["p_upd"] and not RUN["p_rst"] and bool(fn) and all(fn.values())
    d = state_read(); d.pop("running", None)
    prev_tune = d.get("tune") if isinstance(d.get("tune"), dict) else {}
    prev_at = (d.get("last") or {}).get("at") if isinstance(d.get("last"), dict) else None
    if (RUN.get("tune") or {}).get("did"): d["tune_fix"] = {"at": now, "did": [str(x)[:120] for x in RUN["tune"]["did"]][:8]}   # 27/11l: lần tối ưu có sửa gì
    elif prev_tune.get("did") and not d.get("tune_fix"): d["tune_fix"] = {"at": prev_at or now, "did": [str(x)[:120] for x in prev_tune["did"]][:8]}   # sửa ở lần 27/11j
    d["channel"] = "real"
    if upd:
        if d.get("ver") != VER or not d.get("upd") or not d.get("at"): d["at"] = now
        d["ver"], d["upd"] = VER, True
    d.update(ok=bool(RUN["done"]) and not RUN["probs"], auto=AUTO, changed=sorted(set(RUN["changed"])), probs=[str(x)[:200] for x in RUN["probs"]][:8],
             files=fn, last={"ver": VER, "at": now, "upd": upd, "auto": AUTO})
    if RUN.get("tune"): d["tune"] = RUN["tune"]           # 27/11j: tối ưu như ISO + phần mềm trên máy (web đọc sau)
    if RUN.get("inv"): d["inv"] = RUN["inv"]
    if RUN.get("feat"): d["feat"] = RUN["feat"]            # 03/12h: công tắc chức năng (web: thẻ máy chủ › dòng Chức năng)
    state_write(d)

# ------------------------------------------------------------------ 1. cập nhật file
# 03/12h · TẢI ĐÚNG BẢN MỚI NHẤT. 03/12 10:31: 2 / 12 máy chủ cập nhật lên 03/12g mà vẫn nhận phonectl CŨ — API GitHub giới hạn 60 lượt / giờ cho mỗi
# địa chỉ mạng (nhiều máy chủ chung 1 đường mạng, mỗi lượt cập nhật hỏi 7 file) → hết lượt thì rơi xuống raw.githubusercontent, nơi giữ bản cũ tới
# 5 phút sau khi đẩy code. Giờ: hỏi thẳng máy chủ git mã (SHA) mới nhất của nhánh main (không giới hạn kiểu API, không có bộ đệm) rồi tải file THEO
# MÃ ĐÓ — nội dung theo mã không bao giờ đổi nên không thể là bản cũ, và mọi file trong 1 lượt cùng thuộc 1 lần đẩy code. Không hỏi được → cách cũ.
_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")

def repo_raw(cfg=None):
    """05/12 · nguồn tải theo nhánh (REPO_RAW trong cloudphone.conf); sai hoặc trống → main."""
    v = (cfg.get("REPO_RAW") if isinstance(cfg, dict) else cfg) or ""
    v = str(v).strip().rstrip("/")
    return v if _REPO_RAW_RX.fullmatch(v) else _REPO_RAW_MAIN

def raw_candidates(base, path):
    """05/12 · danh sách URL raw [nhánh, main] (bỏ trùng khi base là main)."""
    b = repo_raw(base)
    p = str(path or "").lstrip("/")
    urls = [f"{b}/{p}"]
    m = f"{_REPO_RAW_MAIN}/{p}"
    if m not in urls:
        urls.append(m)
    return urls

def _raw_branch(base):
    m = _REPO_RAW_RX.fullmatch(repo_raw(base))
    return m.group(1) if m else "main"

_SHA = {}
def sha_of(text, branch="main"):
    """Hàm thuần: trả lời của "<repo>.git/info/refs?service=git-upload-pack" → mã SHA của refs/heads/<branch> ('' = không thấy)."""
    br = branch if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}", str(branch or "")) else "main"
    m = re.search(r"([0-9a-f]{40}) refs/heads/" + re.escape(br) + r"(?![\w/.-])", text or "")   # mỗi dòng trả lời: 4 ký tự độ dài DÍNH LIỀN trước mã → không dùng \\b
    return m.group(1) if m else ""

def gh_sha(branch=None):
    br = branch or _raw_branch(conf())
    if br not in _SHA:
        _SHA[br] = ""
        try:
            req = urllib.request.Request("https://github.com/%s.git/info/refs?service=git-upload-pack" % REPO, headers={"User-Agent": "git/2.40.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                txt = r.read(1500000).decode("latin-1")
            _SHA[br] = sha_of(txt, br)
            if br != "main" and "main" not in _SHA:
                _SHA["main"] = sha_of(txt, "main")
        except Exception:
            pass
    return _SHA[br]

def gh_get(path):
    """05/12 · Tải 1 file từ GitHub theo nhánh REPO_RAW (quay về main nếu nhánh mất): SHA → API (?ref=) → raw → curl.exe. None = không tải được."""
    base = repo_raw(conf())
    br0 = _raw_branch(base)
    p = str(path or "").lstrip("/")
    branches = [br0, "main"] if br0 != "main" else ["main"]
    tries = []
    ts = int(time.time())
    for br in branches:
        sha = gh_sha(br)
        if sha:
            tries.append(("https://raw.githubusercontent.com/%s/%s/%s" % (REPO, sha, p), {}))
        tries.append(("https://api.github.com/repos/%s/contents/%s?ref=%s" % (REPO, p, br), {"Accept": "application/vnd.github.raw"}))
        tries.append(("https://raw.githubusercontent.com/%s/%s/%s?t=%d" % (REPO, br, p, ts), {}))
    for url, h in tries:
        try:
            req = urllib.request.Request(url, headers=dict({"User-Agent": "cloudblue-sua-may-that", "Cache-Control": "no-cache"}, **h))
            with urllib.request.urlopen(req, timeout=60) as r: data = r.read()
            if len(data) > 2000: return data
        except Exception:
            pass
    for url, h in tries:                                   # Python không tải được (chứng chỉ cũ…) → curl.exe của Windows
        tmp = os.path.join(B, "redroid", "sua-tai.tmp")
        try:
            os.makedirs(os.path.dirname(tmp), exist_ok=True)
            run(["curl.exe", "-sSL", "-H", "User-Agent: cloudblue-sua-may-that"] + (["-H", "Accept: " + h["Accept"]] if h else []) + ["-o", tmp, url], 120)
            data = open(tmp, "rb").read(); os.remove(tmp)
            if len(data) > 2000: return data
        except Exception:
            pass
    if os.name == "nt":                                    # 28/11f: Windows 10 1511 không có curl.exe → PowerShell (ép TLS 1.2)
        for url, h in tries:
            tmp = os.path.join(B, "redroid", "sua-tai.tmp")
            try:
                os.makedirs(os.path.dirname(tmp), exist_ok=True)
                hd = "@{'User-Agent'='cloudblue-sua-may-that'" + ("; 'Accept'='" + h["Accept"] + "'" if h else "") + "}"
                run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                     "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $ProgressPreference = 'SilentlyContinue'; "
                     f"Invoke-WebRequest -UseBasicParsing -TimeoutSec 90 -Headers {hd} -Uri '{url}' -OutFile '{tmp}'"], 120)
                data = open(tmp, "rb").read(); os.remove(tmp)
                if len(data) > 2000: return data
            except Exception:
                pass
    return None

def good_py(data, name):
    try: ast.parse(data.decode("utf-8"), name); return True
    except Exception: return False

CREATE_RX = r"phonectl\.py\S*\s+(create|resize)\s"
HUNG_S = 1800                                      # lệnh tạo / nâng máy chạy quá 30 phút = treo (bình thường 2–6 phút)
def wait_not_creating(limit=600):
    """Đang tạo / nâng cấp máy khách → chờ xong rồi mới bật lại nhận đơn (tối đa 10 phút). Lệnh tạo đã chạy quá 30 phút = TREO
       → tắt riêng lệnh đó (đơn đó được hoàn tiền / tạo lại) rồi đi tiếp. True = không còn lệnh tạo nào."""
    t0 = time.time(); said = 0
    while True:
        pr = procs(CREATE_RX)
        if not pr: return True
        hung = [pid for pid, age in pr if age > HUNG_S]
        if hung:
            for pid in hung: kill(pid)
            say(f"   ⚠ lệnh tạo / nâng máy chạy quá {HUNG_S // 60} phút (treo) → đã tắt riêng lệnh đó (pid {', '.join(map(str, hung))})")
            continue
        if time.time() - t0 >= limit: return False
        if time.time() - said > 60: say("   … đang tạo / nâng cấp máy khách — chờ xong rồi mới bật lại nhận đơn (tối đa 10 phút)"); said = time.time()
        time.sleep(10)

CYC_STUCK = 600                                   # 10/12r · lệnh khởi động lại máy khách chạy quá 10 phút = treo (bình thường 1–3 phút)

def wait_no_cycles(limit=300):
    """16/11e: cpapi đang chạy lệnh khởi động lại / đổi cấu hình cho khách → chờ xong rồi mới bật lại cpapi (tối đa 5 phút).
       Bật lại cpapi lúc đó: máy vẫn khởi động lại bình thường nhưng app / web của khách mất theo dõi việc đang làm.
       10/12r · hết 5 phút mà mọi lệnh còn lại đều đã chạy ≥ CYC_STUCK (treo — win5 10/12 kẹt cả buổi, cpapi mãi không lên bản mới)
       → vẫn bật lại cpapi: kill() KHÔNG dùng /T nên lệnh đó KHÔNG bị tắt, máy khách không bị ảnh hưởng."""
    t0 = time.time(); said = 0
    while True:
        pr = procs(CYCLE_RX)
        if not pr: break
        if time.time() - t0 >= limit:
            if all(age >= CYC_STUCK for _, age in pr):
                say(f"   ⚠ lệnh khởi động lại máy khách chạy quá {CYC_STUCK // 60} phút (treo, pid {', '.join(str(p) for p, _ in pr)}) — "
                    "vẫn bật lại công cụ máy (lệnh đó không bị tắt, máy khách không ảnh hưởng)")
                return True
            return False
        if time.time() - said > 60: say("   … khách đang khởi động lại / đổi cấu hình máy — chờ xong rồi mới bật lại công cụ máy (tối đa 5 phút)"); said = time.time()
        time.sleep(10)
    return True

# 03/12i · GHI FILE MỚI CHO CHẮC. 03/12: Server 5-156 báo "không ghi được phonectl.py" 3 lượt liền, Server 2 hai lượt — Windows từ chối ĐỔI TÊN đè lên
# file đang được chương trình khác mở đọc, mà phonectl (lúc đó là bản hỏng 03/12f) bị các dịch vụ gọi đi gọi lại liên tục nên gần như lúc nào cũng có
# người đang đọc. Giờ: đổi tên bị từ chối → thử lại vài giây; vẫn không được → GHI ĐÈ TẠI CHỖ (Windows cho ghi vào file đang có người mở đọc).
PUT_TRIES = 12
def put_file(lp, data, wait=0.5):
    """→ "replace" (đổi tên, an toàn nhất) | "inplace" (ghi đè tại chỗ). Không ghi được kiểu nào → ném lỗi cho nơi gọi báo."""
    with open(lp + ".new", "wb") as f: f.write(data)
    for i in range(PUT_TRIES):
        try: os.replace(lp + ".new", lp); return "replace"
        except PermissionError:
            if i < PUT_TRIES - 1: time.sleep(wait)
    with open(lp, "wb") as f: f.write(data)
    try: os.remove(lp + ".new")
    except OSError: pass
    return "inplace"

def may_chinh(c=None):
    c = conf() if c is None else c
    return str(c.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")

def emu_none(c=None):
    c = conf() if c is None else c
    return str(c.get("EMU", "")).strip().lower() == "none" or may_chinh(c)

def is_cloudphone_cpapi(data):
    """17/12r6 · True nếu nội dung cpapi.py là bản Cloud Phone (thiếu def real_reboot_run( hoặc có act == "cp-selftest")."""
    if not data:
        return True
    raw = data if isinstance(data, (bytes, bytearray)) else str(data).encode("utf-8", "replace")
    return (b"def real_reboot_run(" not in raw) or (b'act == "cp-selftest"' in raw)

def sync_sua_tat_ca_handoff(get_fn=None, base_dir=None):
    """17/12r6 · Đồng bộ windows/sua-tat-ca.py từ GitHub sang B/sua-tat-ca.py để máy chủ máy thật luôn có chuyển kênh.
    CHỈ ghi đè khi compile được VÀ chứa def handoff_real_server( (ghi qua .tmp rồi os.replace). Lỗi chỉ cảnh báo, không dừng."""
    try:
        data = (get_fn or gh_get)("windows/sua-tat-ca.py")
        if not data or not good_py(data, "sua-tat-ca.py") or b"def handoff_real_server(" not in data:
            say("   ⚠ sua-tat-ca.py tải từ GitHub không hợp lệ hoặc thiếu chuyển kênh (def handoff_real_server) — bỏ qua, giữ bản hiện tại")
            return False
        dst = os.path.join(base_dir or B, "sua-tat-ca.py")
        cur = open(dst, "rb").read() if os.path.isfile(dst) else b""
        if cur != data:
            tmp = dst + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, dst)
        say("   ✓ sua-tat-ca.py trên máy chủ máy thật đã là bản có chuyển kênh")
        return True
    except Exception as e:
        say(f"   ⚠ không đồng bộ được sua-tat-ca.py ({e}) — bỏ qua")
        return False

def guard_cpapi_not_cloudphone(get_fn=None, base_dir=None, real_api_data=None):
    """17/12r6 · Kiểm sau khi cài: nếu B/cpapi.py bị bản Cloud Phone đè (thiếu def real_reboot_run(
    hoặc có act == "cp-selftest") → tự chép lại realphone/real_api.py thành cpapi.py và trả (repaired, probs)."""
    root = base_dir or B
    lp = os.path.join(root, "cpapi.py")
    if not os.path.isfile(lp):
        return False, []
    try:
        cur = open(lp, "rb").read()
    except OSError:
        return False, []
    if not is_cloudphone_cpapi(cur):
        return False, []
    src = real_api_data if (real_api_data and good_py(real_api_data, "cpapi.py") and not is_cloudphone_cpapi(real_api_data)) else None
    if src is None:
        try:
            cand = (get_fn or gh_get)("realphone/real_api.py")
            if cand and good_py(cand, "cpapi.py") and not is_cloudphone_cpapi(cand):
                src = cand
        except Exception:
            src = None
    if src is None:
        loc = os.path.join(root, "realphone", "real_api.py")
        if os.path.isfile(loc):
            try:
                cand = open(loc, "rb").read()
                if cand and good_py(cand, "cpapi.py") and not is_cloudphone_cpapi(cand):
                    src = cand
            except OSError:
                pass
    if src is None:
        msg = "cpapi.py bị bản Cloud Phone đè (thiếu def real_reboot_run hoặc chứa cp-selftest) nhưng chưa tải lại được realphone/real_api.py"
        say("   ✗ " + msg)
        return False, [msg]
    try:
        tmp = lp + ".tmp"
        with open(tmp, "wb") as f:
            f.write(src)
        try:
            os.replace(tmp, lp)
        except PermissionError:
            try: os.remove(tmp)
            except OSError: pass
            put_file(lp, src)
        msg = "cpapi.py bị bản Cloud Phone đè (thiếu def real_reboot_run hoặc chứa cp-selftest) → đã tự chép lại realphone/real_api.py"
        say("   ⚠ " + msg)
        return True, [msg]
    except Exception as e:
        msg = f"cpapi.py bị bản Cloud Phone đè nhưng không ghi lại được realphone/real_api.py ({e})"
        say("   ✗ " + msg)
        return False, [msg]

def update_files(c=None):
    changed = []; problems = []
    say("1/6 Cập nhật bản sửa từ GitHub")
    if NO_UPDATE: say("   (bỏ qua — chỉ kiểm)"); return changed, problems
    c = conf() if c is None else c
    if may_chinh(c):                      # 05/12 (soát lỗi): chỉ máy chính bỏ qua; TU_CAP_NHAT=0 vẫn cập nhật tay như cũ
        say("   (bỏ qua cập nhật từ GitHub — MAY_CHINH=1: máy tính cá nhân, cập nhật tay bằng file)")
        return changed, problems
    todo = []
    real_api_cache = None
    for gp, local, mark, svc in FILES:
        lp = os.path.join(B, local)
        if not os.path.isfile(lp) and svc != "panel" and not (local in NEW_WITH and os.path.isfile(os.path.join(B, NEW_WITH[local]))):
            say(f"   - {local}: máy chủ này không có — bỏ qua"); continue
        data = gh_get(gp)
        if data is None: say(f"   ✗ {local}: không tải được từ GitHub (mạng?) — giữ bản đang có"); problems.append(f"không tải được {local}"); continue
        if mark.encode("utf-8") not in data:
            say(f"   ✗ {local}: GitHub CHƯA có bản mới ({mark}) — tải đủ file lên GitHub rồi chạy lại lệnh"); problems.append(f"GitHub chưa có {local} mới"); continue
        if not good_py(data, local): say(f"   ✗ {local}: file tải về bị lỗi — giữ bản đang có"); problems.append(f"{local} tải về lỗi"); continue
        if gp == "realphone/real_api.py":
            real_api_cache = data
        try: cur = open(lp, "rb").read()
        except OSError: cur = b""
        lack = [m for m in MUST.get(local, ()) if m.encode("utf-8") not in data]
        if lack:                                              # 03/12a: bản trên GitHub mất lớp bảo vệ (sửa trên bản cũ rồi tải đè lên)
            say(f"   ✗ {local}: bản trên GitHub THIẾU lớp bảo vệ ({', '.join(lack)[:120]}) — có người tải nhầm bản cũ lên GitHub. KHÔNG cài, giữ bản đang chạy")
            problems.append(f"{local} trên GitHub thiếu lớp bảo vệ"); continue
        if gen_of(data) < max(gen_of(cur), GEN0 if local in MUST else 0):
            say(f"   ✗ {local}: bản trên GitHub CŨ HƠN bản đang chạy (số đời {gen_of(data)} < {max(gen_of(cur), GEN0)}) — KHÔNG cài, giữ bản đang chạy")
            problems.append(f"{local} trên GitHub là bản cũ"); continue
        if cur == data: say(f"   = {local}: đã là bản mới"); continue
        todo.append((local, lp, data, svc))
    for local, lp, data, svc in todo:
        try:
            bak = lp + ".truoc-2111a"
            if os.path.isfile(lp) and not os.path.isfile(bak):
                with open(lp, "rb") as a, open(bak, "wb") as b: b.write(a.read())
            if os.path.isfile(lp):                              # 03/12h: giữ BẢN VỪA CHẠY (ghi đè mỗi lượt) → bản mới hỏng thì trả lại được ngay (pctl_smoke)
                with open(lp, "rb") as a, open(lp + ".truoc", "wb") as b: b.write(a.read())
            how = put_file(lp, data)
            if how == "inplace": say(f"   (… {local} đang bị chương trình khác mở liên tục → đã ghi đè tại chỗ)")
            say(f"   ✓ {local}: " + ("đã thay bản mới (bản cũ: " + os.path.basename(bak) + ")" if os.path.isfile(bak) else "đã thêm file mới" if local in NEW_WITH else "đã thay bản mới"))
            for s in svcs_for_file(local, svc):
                if s not in changed:
                    changed.append(s)
        except Exception as e:
            say(f"   ✗ {local}: không ghi được ({e}) — đóng chương trình đang mở file này rồi chạy lại"); problems.append(f"không ghi được {local}")
    # 14/12i · đồng bộ thêm setup.ps1 (không qua AST Python) để C:\blue\setup.ps1 luôn là bản mới không phụ thuộc curl.exe
    try:
        sp_path = os.path.join(B, "setup.ps1")
        sp_data = gh_get("windows/setup.ps1")
        if sp_data and len(sp_data) >= 5000 and b"Invoke-WebRequest" in sp_data and b"setup.ps1" in sp_data:
            cur_sp = open(sp_path, "rb").read() if os.path.isfile(sp_path) else b""
            if cur_sp != sp_data:
                put_file(sp_path, sp_data)
                say("   ✓ setup.ps1: đã cập nhật bản mới (tương thích Win10 1511 không có curl.exe)")
                changed.append("setup.ps1")
    except Exception:
        pass
    # 17/12r6 · đồng bộ sua-tat-ca.py có chuyển kênh & kiểm sau cài chống cpapi.py bị bản Cloud Phone đè
    sync_sua_tat_ca_handoff()
    cp_repaired, cp_probs = guard_cpapi_not_cloudphone(real_api_data=real_api_cache)
    if cp_repaired and "cpapi" not in changed:
        changed.append("cpapi")
    if cp_probs:
        problems.extend(cp_probs)
    return changed, problems

# ------------------------------------------------------------------ 0. tên máy chủ (30/11e)
# 30/11: máy chủ win82 mất dòng trong cloudphone.conf → bảng CloudBlue điền mặc định NODE_ID=win1 + tên miền của win1 → 2 máy cùng báo cáo là
# win1, khách của win1 trúng máy này rồi vào theo số cổng = máy của khách khác; khách của win82 thì "không tìm thấy máy". Bước này chạy TRƯỚC
# khi bật lại dịch vụ: máy khách đang nằm ở đây (phones.json) thuộc máy chủ nào trên web → tên đúng của máy này.
NF = {"line": "", "fixed": False}
NF_DEAD = ("cancelled", "error", "refunded", "failed")
NF_STALE_S = 300


def nf_ts(s_):
    """'2026-11-30T07:41:02.123+00:00' → giây. Sai dạng → None."""
    try:
        import datetime as _dt
        t = str(s_ or "").strip().replace("Z", "+00:00")
        t = re.sub(r"\.(\d{1,6})\d*", lambda m: "." + m.group(1).ljust(6, "0"), t, 1)
        d = _dt.datetime.fromisoformat(t)
        if d.tzinfo is None: d = d.replace(tzinfo=_dt.timezone.utc)
        return d.timestamp()
    except Exception:
        return None


def nf_origin(u):
    try:
        x = urllib.parse.urlparse(str(u or ""))
        return f"{x.scheme}://{x.netloc}" if x.scheme in ("http", "https", "ws", "wss") and x.netloc else ""
    except Exception:
        return ""


def nf_plan(node, host, local, lrows, old_rows, nodes, now_ts, base_now=""):
    """THUẦN (thử được) — có phải sửa tên máy chủ không.
       node = NODE_ID đang ghi · host = tên máy Windows · local = {tên máy: cổng} đang nằm ở đây · lrows = dòng web của các máy đó
       [{container, node, status, port, stream_url}] · old_rows = máy ĐANG THUÊ cũ nhất của node [{container}] · nodes = cloud_nodes
       [{id, updated_at, host, stream}] · now_ts = giờ của web (giây) · base_now = PUBLIC_BASE đang ghi.
       Trả {"act": "ok" | "fix" | "warn", "to", "why", "set": {khoá: giá trị cần ghi}, "move": [tên máy ghi lại máy chủ], "other": tên máy kia}."""
    hl = str(host or "").strip().lower()
    byid = {str(n.get("id") or ""): n for n in nodes or [] if isinstance(n, dict)}
    me = byid.get(node) or {}
    other = str(me.get("host") or "")
    other = other if other and other.strip().lower() != hl else ""
    res = {"act": "ok", "to": "", "why": "", "set": {}, "move": [], "other": other}
    olds = [str(r.get("container") or "") for r in old_rows or [] if isinstance(r, dict) and r.get("container")]
    if not olds or any(n in local for n in olds):                      # tên này chưa có máy đang thuê · hoặc máy cũ nhất nằm ở đây → mình là chủ
        if other and olds: res.update(act="warn", why=f"máy {other} cũng đang báo cáo với tên {node} (máy này giữ máy khách cũ của {node} nên là máy thật)")
        return res
    # không máy đang thuê cũ nào của `node` nằm ở đây → máy này không phải `node`. Máy đang nằm ở đây thuộc máy chủ nào?
    cnt = {}
    for r in lrows or []:
        n_ = str(r.get("node") or "")
        if n_ and n_ != node and r.get("status") not in NF_DEAD and str(r.get("container") or "") in local: cnt[n_] = cnt.get(n_, 0) + 1
    top = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))
    why0 = f"cloudphone.conf ghi NODE_ID={node} nhưng các máy khách cũ đang thuê của {node} KHÔNG nằm trên máy này"
    if not top or (len(top) > 1 and top[0][1] == top[1][1]):
        # không thấy máy khác báo cùng tên → nhiều khả năng chỉ là máy "ma" (web còn dòng, máy đã mất) — không báo động giả
        res.update(act="warn" if other else "ok", why=why0 + " — chưa xác định được tên đúng (không máy khách nào ở đây thuộc máy chủ khác), sửa NODE_ID bằng tay"); return res
    to = top[0][0]; t = byid.get(to) or {}
    upd = nf_ts(t.get("updated_at"))
    if str(t.get("host") or "").strip().lower() != hl:
        res.update(act="warn", to=to, why=why0 + f"; {top[0][1]} máy khách ở đây thuộc {to} nhưng dòng {to} trên web không phải do máy {host} báo — không tự sửa"); return res
    if upd is None or now_ts is None or now_ts - upd < NF_STALE_S:
        res.update(act="warn", to=to, why=why0 + f"; {to} vẫn đang có máy báo cáo — không tự sửa (2 máy cùng tên {to}?)"); return res
    st = t.get("stream") if isinstance(t.get("stream"), dict) else {}
    base = nf_origin(st.get("api"))
    if not base:                                                       # dòng máy chủ không ghi → theo địa chỉ của chính các máy khách thuộc `to`
        os_ = {nf_origin(r.get("stream_url")).replace("wss://", "https://").replace("ws://", "http://")
               for r in lrows or [] if str(r.get("node") or "") == to and r.get("status") not in NF_DEAD and str(r.get("container") or "") in local}
        os_.discard("")
        base = os_.pop() if len(os_) == 1 else ""
    want = {"NODE_ID": to, "PRIMARY": "1" if to == "win1" else "0"}
    if base and base.rstrip("/") != str(base_now or "").rstrip("/"): want["PUBLIC_BASE"] = base
    if isinstance(st.get("ws"), str) and st["ws"].startswith(("ws://", "wss://")): want["STREAM_WS?"] = st["ws"]       # "?" = chỉ ghi khi đang thiếu
    move = sorted(str(r.get("container")) for r in lrows or []
                  if str(r.get("node") or "") == node and r.get("status") not in NF_DEAD and str(r.get("container") or "") in local
                  and str(r.get("port") or "") == str(local.get(str(r.get("container"))) or ""))
    res.update(act="fix", to=to, set=want, move=move,
               why=why0 + f"; {top[0][1]} máy khách đang nằm ở đây thuộc {to}, dòng {to} do chính máy {host} báo lần cuối và đã thôi báo {int((now_ts - upd) // 60)} phút")
    return res


# ------------------------------------------------------------------ 1a. 03/12h: chạy thử phonectl vừa thay
# Bản 03/12f có 1 dòng cấp file gọi hàm định nghĩa phía sau → phonectl lỗi NGAY LÚC NẠP, mọi lệnh hỏng (tạo máy mới lỗi, không bật được máy ngủ) trên cả
# 12 máy chủ cho tới khi ra bản sửa. ast.parse (good_py) không bắt được loại lỗi này. Giờ: vừa thay phonectl.py → chạy thử THẬT 1 lệnh vô hại
# ("--help"); không chạy được → TRẢ LẠI bản vừa chạy trước đó (phonectl.py.truoc) rồi báo ✗ — máy chủ vẫn làm việc bình thường với bản cũ.
def smoke_bad(rc, out):
    """Hàm thuần: kết quả chạy thử 'phonectl.py --help' → True = phonectl KHÔNG chạy được (Python báo lỗi). Mã -1 = quá giờ / không gọi được lệnh
       (máy chủ đang rất bận) → KHÔNG coi là hỏng: không trả lại bản cũ chỉ vì máy chậm."""
    return "Traceback (most recent call last)" in (out or "") or rc not in (0, -1)

def pctl_smoke(changed):
    """→ [dòng lỗi cho phần cập nhật] (rỗng = ổn / lượt này không thay phonectl)."""
    if "phonectl.py" not in changed or not os.path.isfile(PHONECTL): return []
    rc, out = pctl("--help", t=90)
    if not smoke_bad(rc, out):
        say("   ✓ phonectl bản mới: chạy thử được" if rc == 0 else "   ⚠ chưa chạy thử được phonectl bản mới (quá giờ — máy chủ đang bận), bỏ qua bước này"); return []
    tx = [x for x in (out or "").strip().splitlines() if x.strip()]
    err = (tx[-1].strip()[:160] if tx else f"mã thoát {rc}")
    prev = PHONECTL + ".truoc"
    if os.path.isfile(prev):
        try:
            with open(PHONECTL, "rb") as a, open(PHONECTL + ".hong", "wb") as b: b.write(a.read())
            with open(prev, "rb") as a: put_file(PHONECTL, a.read())
            rc2, out2 = pctl("--help", t=90)
            if not smoke_bad(rc2, out2):
                say(f"   ✗✗ phonectl bản MỚI trên GitHub KHÔNG CHẠY ĐƯỢC ({err}) → ĐÃ TRẢ LẠI bản trước, máy chủ vẫn làm việc bình thường. Báo người sửa code (bản hỏng: phonectl.py.hong)")
                return ["phonectl bản mới trên GitHub không chạy được — đã trả lại bản trước (" + err[:80] + ")"]
        except Exception as e:
            say(f"   (trả lại phonectl bản trước lỗi: {type(e).__name__}: {str(e)[:100]})")
    say(f"   ✗✗ phonectl KHÔNG CHẠY ĐƯỢC ({err}) và không trả lại được bản trước — tạo máy mới / bật máy sẽ lỗi cho tới khi có bản sửa")
    return ["phonectl không chạy được: " + err[:120]]

# ------------------------------------------------------------------ 1a2. 03/12h: TỰ BẬT ĐỦ CHỨC NĂNG (chủ shop 03/12: "khi update là nó cũng sẽ tự
# bật full hết chức năng, sợ vài máy nó thiếu hoặc quên không bật"). Mọi chức năng mặc định BẬT khi cloudphone.conf KHÔNG có dòng của nó; máy chủ nào
# có dòng "KHOÁ=0" là có người tắt tay ở riêng máy đó (thử nghiệm / sửa tạm rồi quên). Mỗi lượt cập nhật: đổi các dòng đó thành ghi chú (→ về mặc định
# BẬT), giữ bản cũ của file, rồi bật lại dịch vụ. Muốn GIỮ TẮT 1 chức năng ở 1 máy chủ: thêm dòng GIU_TAT=KHOÁ1,KHOÁ2. Các NGƯỠNG đặt = 0 (tắt phần
# canh đó) chỉ BÁO, không tự đổi — đổi ngưỡng có thể làm máy chủ ngừng nhận đơn. Không bao giờ in GIÁ TRỊ của dòng nào khác (file có khoá bí mật).
FEATS = {"TU_CAP_NHAT": "tự cập nhật theo máy chủ khác", "TUSUA": "tự sửa máy kẹt", "AUTO_CLEAN": "tự dọn đơn kẹt", "CLOCK_FIX": "tự chỉnh giờ Windows",
         "RELAY_AUTO": "VPS trung chuyển trong nước", "NODE_GUARD": "chống trùng tên máy chủ", "GPU_FAIR": "chia đều card đồ hoạ",
         "MOVE": "chuyển máy sang máy chủ khác", "REAL": "máy thật", "MUMU_MAIN_FIX": "tự mở lại MuMu", "PRIV_GUARD": "canh quyền chạy",
         "GFX_BOOT_CHECK": "kiểm hình lúc bật máy", "DISK_FIX": "tự nới ổ máy khách", "KS_FIX": "tự sửa phím / chuột", "BOOT_FIX": "tự cứu máy bật không lên",
         "SHARE_LOCK": "tách ổ chung (dữ liệu riêng từng khách)", "FILES_ROOT_HIDE": "ẩn mục ổ chung trong Files", "HOST_MUTE": "tắt tiếng máy chủ",
         "LAUNCHER": "giao diện CloudBlue", "PC_RELAY": "trạm máy PC", "PASTE_TERMUX": "dán vào Termux", "BOOT_IF_OFF": "tự bật máy đang tắt khi khách mở",
         "WAKE_ON_OPEN": "đánh thức máy ngủ khi khách mở", "DISPLAY_FIX": "tự sửa màn hình lệch", "WS_NUDGE": "giữ kết nối điều khiển", "GFX_CHECK": "canh hình bị vỡ"}
FEAT_OFF = ("0", "off", "false", "no")
FEAT_NUM = ("IDLE_STOP_MIN", "POOL_SIZE", "BOOT_MAX", "SICK_MIN", "STUCK_MIN", "GPU_BUSY_PCT", "VRAM_BUSY_PCT", "GPU_HOT_C", "NEAR_PCT", "BOOT_RESCUE_S", "HOME_SW")

def feat_plan(raw, stamp=""):
    """Hàm thuần: nội dung cloudphone.conf → (các dòng mới, [khoá vừa bật lại], [khoá admin giữ tắt bằng GIU_TAT], [ngưỡng đang = 0])."""
    def kv_(l):
        if "=" not in l or l.lstrip().startswith("#"): return None, ""
        k, v = l.split("=", 1)
        return k.strip().lstrip("\ufeff"), v.strip().strip('"').strip("'").strip().lower()
    keep = set()
    is_mc = False
    is_none = False
    for l in raw.splitlines():
        k, v = kv_(l)
        if k == "GIU_TAT": keep = {x.strip().upper() for x in v.replace(";", ",").split(",") if x.strip()}
        elif k == "MAY_CHINH" and v in ("1", "true", "yes", "on"): is_mc = True
        elif k == "EMU" and v == "none": is_none = True
    if is_mc: is_none = True
    EMU_ONLY_FEATS = {"MUMU_MAIN_FIX", "PRIV_GUARD", "GFX_BOOT_CHECK", "DISK_FIX", "KS_FIX", "BOOT_FIX",
                      "SHARE_LOCK", "FILES_ROOT_HIDE", "HOST_MUTE", "LAUNCHER", "GPU_FAIR", "MOVE", "BOOT_IF_OFF", "WAKE_ON_OPEN"}
    out, on, kept, zero = [], [], [], []
    for l in raw.splitlines():
        k, v = kv_(l)
        if k in FEATS and v in FEAT_OFF:
            if is_mc or k in keep or (is_none and k in EMU_ONLY_FEATS): kept.append(k)
            else:
                on.append(k); l = "# [tự bật lại%s] %s" % ((" " + stamp) if stamp else "", l.strip().lstrip("\ufeff"))
        elif k in FEAT_NUM:
            try:
                if float(v) == 0: zero.append(k)
            except ValueError: pass
        out.append(l)
    return out, on, kept, zero

def feat_fix(path=None):
    """→ [khoá vừa bật lại] (rỗng = không đổi gì). Ghi RUN["feat"] cho web (thẻ máy chủ › dòng Chức năng)."""
    path = path or os.path.join(B, "cloudphone.conf")
    try: data = open(path, "rb").read()
    except OSError: return []
    raw = data.decode("utf-8-sig", "replace")
    lines, on, kept, zero = feat_plan(raw, time.strftime("%d/%m %H:%M"))
    RUN["feat"] = {"n": len(FEATS), "on": on[:12], "keep": kept[:12], "zero": zero[:12], "at": int(time.time())}
    name = lambda ks: ", ".join(f"{FEATS.get(k, k)} ({k})" for k in ks)
    done = []
    if on and ONLY_CHECK:
        say(f"   ⚠ {len(on)} chức năng đang bị TẮT ở máy chủ này: {name(on)} — lượt cập nhật thật sẽ tự bật lại")
    elif on:
        try:
            nl = "\r\n" if "\r\n" in raw else "\n"
            bak = path + ".truoc-bat-" + time.strftime("%Y%m%d-%H%M%S")
            with open(bak, "wb") as f: f.write(data)
            with open(path + ".moi", "wb") as f: f.write((nl.join(lines) + nl).encode("utf-8"))
            os.replace(path + ".moi", path); done = list(on)
            say(f"   ✓ ĐÃ BẬT LẠI {len(on)} chức năng đang bị tắt ở máy chủ này: {name(on)}")
            say(f"     (bản cũ: {os.path.basename(bak)} · muốn GIỮ TẮT ở máy chủ này: thêm dòng GIU_TAT=TÊN_KHOÁ vào cloudphone.conf)")
        except Exception as e:
            RUN["feat"]["on"] = []
            say(f"   ✗ chưa bật lại được chức năng đang tắt ({name(on)}): {type(e).__name__}: {str(e)[:100]}")
    else:
        say(f"   ✓ chức năng: {len(FEATS)} công tắc đều đang BẬT" + (" (trừ phần admin giữ tắt)" if kept else ""))
    if kept: say(f"   ⚠ admin GIỮ TẮT (dòng GIU_TAT): {name(kept)}")
    if zero: say(f"   ⚠ ngưỡng đang đặt = 0 (tắt phần canh đó) — KHÔNG tự đổi: {', '.join(zero)}")
    return done

def conf_write(want, path=None):
    """Sửa / thêm KHOÁ=GIÁ_TRỊ trong cloudphone.conf, giữ nguyên mọi dòng khác. Khoá có đuôi "?" = chỉ thêm khi đang thiếu. Dòng trùng khoá:
       giữ 1 dòng. Ghi KHÔNG có dấu BOM (cloudphoned / cpapi đọc file có BOM thì mất khoá đầu tiên). Bản cũ → cloudphone.conf.truoc-doiten-<giờ>.
       Trả đường dẫn bản cũ."""
    path = path or os.path.join(B, "cloudphone.conf")
    data = open(path, "rb").read()
    raw = data.decode("utf-8-sig", "replace")
    nl = "\r\n" if "\r\n" in raw else "\n"
    hard = {k: v for k, v in want.items() if not k.endswith("?")}; soft = {k[:-1]: v for k, v in want.items() if k.endswith("?")}
    lines, seen = [], set()
    for l in raw.splitlines():
        k = l.split("=", 1)[0].strip().lstrip("﻿") if "=" in l and not l.lstrip().startswith("#") else None
        if k and (k in hard or k in soft):
            if k in seen: continue
            seen.add(k)
            if k in hard: l = f"{k}={hard[k]}"
        lines.append(l)
    lines += [f"{k}={v}" for k, v in list(hard.items()) + list(soft.items()) if k not in seen]
    bak = path + ".truoc-doiten-" + time.strftime("%Y%m%d-%H%M%S")
    with open(bak, "wb") as f: f.write(data)
    with open(path + ".moi", "wb") as f: f.write((nl.join(lines) + nl).encode("utf-8"))
    os.replace(path + ".moi", path)
    return bak


def sb_req(c, method, q, body=None, prefer=None):
    """→ (mã HTTP, dữ liệu, giờ của web tính bằng giây | None). 0 = không nối được / thiếu khoá."""
    url, key = c.get("SUPABASE_URL", "").rstrip("/"), c.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key: return 0, None, None
    h = {"apikey": key, "Authorization": "Bearer " + key, "User-Agent": "cloudblue-sua-may-that", "Content-Type": "application/json"}
    if prefer: h["Prefer"] = prefer
    try:
        req = urllib.request.Request(url + "/rest/v1/" + q, data=None if body is None else json.dumps(body).encode("utf-8"), headers=h, method=method)
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8", "replace"); ts = None
            try:
                import email.utils as _eu
                ts = _eu.parsedate_to_datetime(r.headers.get("Date")).timestamp()
            except Exception: pass
            return r.status, (json.loads(raw) if raw.strip() else None), ts
    except urllib.error.HTTPError as e:
        return e.code, None, None
    except Exception:
        return 0, None, None


def node_fix(c):
    """0/6 · tên máy chủ có đúng máy này không. Trả True = đã sửa cloudphone.conf (phải đọc lại cấu hình + bật lại cả 3 dịch vụ)."""
    say("0/6 Tên máy chủ (NODE_ID) — máy khách đang nằm ở đây thuộc máy chủ nào trên web")
    node = (c.get("NODE_ID") or "").strip(); host = str(os.environ.get("COMPUTERNAME") or __import__("socket").gethostname() or "")
    ph = phones()
    if not node: say("   - cloudphone.conf chưa ghi NODE_ID — bỏ qua"); return False
    if ph is None: say("   - chưa đọc được danh sách máy (phones.json) — bỏ qua bước này"); return False
    local = {str(p.get("name")): p.get("port") for p in ph if isinstance(p, dict) and str(p.get("name") or "").startswith("cp_")}
    q_ = urllib.parse.quote
    code, old_rows, _ = sb_req(c, "GET", f"cloud_phones?node=eq.{q_(node)}&status=eq.active&container=like.cp_*&select=container&order=created_at.asc&limit=12")
    if code != 200 or not isinstance(old_rows, list): say("   - chưa hỏi được web (mạng / khoá) — bỏ qua bước này"); return False
    if not old_rows or any(str(r.get("container") or "") in local for r in old_rows):
        say(f"   ✓ {node}: máy khách cũ nhất đang thuê của tên này nằm trên máy này" if old_rows else f"   ✓ {node}: tên này chưa có máy đang thuê — không có gì để đối chiếu")
        if not old_rows: return False
        code, nodes, _ = sb_req(c, "GET", "cloud_nodes?select=id,updated_at,host:metrics->>host")
        r = nf_plan(node, host, local, [], old_rows, nodes if isinstance(nodes, list) else [], None)
        if r["act"] == "warn":
            say("   ⚠ " + r["why"] + " → vào máy đó chạy lệnh này (bản 30/11e tự sửa tên)"); NF["line"] = "⚠ " + r["why"]
        return False
    names = sorted(local); lrows = []
    for i in range(0, len(names), 40):
        code, part, _ = sb_req(c, "GET", "cloud_phones?select=container,node,status,port,stream_url&container=in.(" + ",".join(q_(n) for n in names[i:i + 40]) + ")")
        if code != 200 or not isinstance(part, list): say("   - chưa đọc được dòng máy khách trên web — bỏ qua bước này"); return False
        lrows += part
    code, nodes, now_ts = sb_req(c, "GET", "cloud_nodes?select=id,updated_at,host:metrics->>host,stream")
    if code != 200 or not isinstance(nodes, list): say("   - chưa đọc được bảng máy chủ trên web — bỏ qua bước này"); return False
    r = nf_plan(node, host, local, lrows, old_rows, nodes, now_ts, c.get("PUBLIC_BASE") or "")
    if r["act"] != "fix":
        if r["act"] == "warn": say("   ✗ " + r["why"]); NF["line"] = "✗ " + r["why"]
        else: say("   - máy khách cũ của tên này không thấy trong danh sách máy ở đây, nhưng không có máy chủ khác trùng tên — bỏ qua")
        return False
    say("   ✗ " + r["why"])
    want = dict(r["set"])
    shown = ", ".join(f"{k.rstrip('?')}={'(tên miền riêng của máy này)' if k.startswith(('PUBLIC_BASE', 'STREAM_WS')) else v}" for k, v in want.items()
                      if not (k.endswith("?") and c.get(k[:-1])))
    if ONLY_CHECK:
        say(f"   → (chỉ kiểm) sẽ sửa cloudphone.conf: {shown}" + (f" · ghi lại máy chủ cho {len(r['move'])} máy khách tạo ở đây dưới tên {node}" if r["move"] else ""))
        NF["line"] = f"✗ máy này thật ra là {r['to']} (đang ghi nhầm {node}) — chạy lệnh không có --chi-kiem để tự sửa"; return False
    try: bak = conf_write(want)
    except Exception as e:
        say(f"   ✗ không ghi được cloudphone.conf ({type(e).__name__}) — sửa tay: NODE_ID={r['to']}"); NF["line"] = f"✗ chưa sửa được tên máy chủ (NODE_ID phải là {r['to']})"; return False
    say(f"   ✓ đã sửa cloudphone.conf: {shown}  (bản cũ: {os.path.basename(bak)})")
    moved = 0
    base = want.get("PUBLIC_BASE") or (c.get("PUBLIC_BASE") or "")
    by = {str(x.get("container")): x for x in lrows}
    for nm in r["move"]:
        body = {"node": r["to"]}
        u = str((by.get(nm) or {}).get("stream_url") or ""); o = nf_origin(u)
        if u and o and base and want.get("PUBLIC_BASE"):                 # địa chỉ máy tạo lúc ghi nhầm mang tên miền của máy chủ kia → đổi về tên miền máy này
            ws = u.startswith(("ws://", "wss://"))
            body["stream_url"] = (base.replace("https://", "wss://").replace("http://", "ws://") if ws else base) + u[len(o):]
        code, _, _ = sb_req(c, "PATCH", f"cloud_phones?container=eq.{q_(nm)}&node=eq.{q_(node)}", body, "return=minimal")
        if code in (200, 204): moved += 1
        else: say(f"   ⚠ {nm}: chưa ghi lại được máy chủ trên web (HTTP {code}) — admin đổi máy chủ của máy này sang {r['to']}")
    if r["move"]: say(f"   ✓ {moved}/{len(r['move'])} máy khách tạo ở đây lúc ghi nhầm tên → đã ghi lại là máy của {r['to']}")
    try: os.remove(os.path.join(B, "logs", "node-park.json"))
    except OSError: pass
    NF["fixed"] = True
    NF["line"] = f"✓ ĐÃ SỬA TÊN MÁY CHỦ: {node} → {r['to']} (máy này bị ghi nhầm tên; khách của {r['to']} mở lại máy được sau khi dịch vụ bật lại)"
    return True


# ------------------------------------------------------------------ 1b. máy chủ LDPlayer (17/11a)
def ld_fix(c, changed):
    """Máy chủ LDPlayer (Android 9): (1) hình phải lấy THẲNG từ Android — quay cửa sổ LDPlayer thì khách mở máy chỉ thấy OFFLINE (Windows
       đóng phiên quay ngay, win8 17/11) hoặc thấy quảng cáo LDPlayer (win1 13/11) → ghi CAPTURE=scrcpy + bật lại phát hình;
       (2) LDPlayer phải có ít nhất 1 máy (máy gốc) thì mới tạo được máy khách → chưa có thì tạo. Máy chủ MuMu / MEmu / none: không làm gì.
       --chi-kiem: chỉ báo. Trả [dòng cho phần TÓM TẮT]."""
    probs = []
    if emu_none(c): return probs
    e = (c.get("EMU") or "").strip().lower()
    if e in ("mumu", "memu", "none"): return probs
    if e != "ld":                                            # cấu hình cũ không ghi EMU → hỏi phonectl (chỉ đọc)
        rc, out = pctl("engine", t=120)
        try: e = str(json.loads((out or "").strip().splitlines()[-1]).get("emu") or "") if rc == 0 else ""
        except Exception: e = ""
        if e != "ld": return probs
    cap = (c.get("CAPTURE") or "").strip().lower()
    if cap == "scrcpy": say("   ✓ máy chủ LDPlayer: hình lấy thẳng từ Android (CAPTURE=scrcpy)")
    elif cap in ("wgc", "gdi"):
        say(f"   ⚠ máy chủ LDPlayer đang ÉP quay cửa sổ (CAPTURE={cap}) — khách có thể thấy quảng cáo LDPlayer / mở máy báo OFFLINE.\n"
            "     Bỏ ép: python phonectl.py setconf CAPTURE=scrcpy  rồi chạy lại lệnh này")
    elif ONLY_CHECK:
        say("   ✗ máy chủ LDPlayer CHƯA ghi CAPTURE=scrcpy (đang quay cửa sổ → khách mở máy có thể chỉ thấy OFFLINE)"); probs.append("máy chủ LDPlayer chưa ghi CAPTURE=scrcpy")
    else:
        pctl("setconf", "CAPTURE=scrcpy", t=60)
        if (conf().get("CAPTURE") or "").strip().lower() == "scrcpy":
            say("   ✓ máy chủ LDPlayer: đã ghi CAPTURE=scrcpy → hình lấy thẳng từ Android (trước: quay cửa sổ LDPlayer → khách mở máy báo OFFLINE / thấy quảng cáo)")
            if "bluestream" not in changed: changed.append("bluestream")          # bật lại phát hình để dùng cách lấy hình mới
        else:
            say("   ✗ máy chủ LDPlayer: chưa ghi được CAPTURE=scrcpy vào cloudphone.conf"); probs.append("chưa ghi được CAPTURE=scrcpy (máy chủ LDPlayer)")
    if ONLY_CHECK:
        rc, out = pctl("vmlist", t=120)
        if rc == 0 and not [ln for ln in (out or "").splitlines() if re.match(r"^\d+,", ln.strip())]:
            say("   ✗ LDPlayer chưa có máy nào (chưa có máy gốc) → chưa tạo được máy khách"); probs.append("LDPlayer chưa có máy gốc — chạy lệnh A không kèm --chi-kiem")
        return probs
    rc, out = pctl("ldbase", t=300)
    last = next((ln.strip() for ln in reversed((out or "").splitlines()) if ln.strip().startswith("LDBASE")), "")
    if last.startswith("LDBASE da_tao"): say("   ✓ LDPlayer chưa có máy nào → đã tạo máy gốc 'LDPlayer' (để nguyên, đừng xoá) — giờ tạo được máy khách")
    elif last.startswith("LDBASE loi"):
        say("   ✗ LDPlayer không đọc được danh sách máy (" + last[10:].strip()[:120] + ") → mở LDPlayer 1 lần, thấy có máy trong danh sách rồi chạy lại lệnh")
        probs.append("LDPlayer không đọc được danh sách máy — mở LDPlayer 1 lần rồi chạy lại lệnh A")
    return probs

# ------------------------------------------------------------------ 1c. máy chủ MuMu: máy mẫu (24/11a)
MUMU_TPL_VERS = ("12", "15")                             # bản Android MuMu tạo được bằng lệnh (create --version)
ENG_POKE_F = os.path.join(LOGS, "doc-lai-may-mau.txt")  # 24/11b: cloudphoned thấy file này mới hơn lần đọc trước → đọc lại máy mẫu ngay
def eng_poke():
    try:
        os.makedirs(LOGS, exist_ok=True)
        with open(ENG_POKE_F, "w", encoding="utf-8") as f: f.write(str(int(time.time())))
    except Exception: pass
def mumu_tpl(c):
    """Máy chủ MuMu phải có máy MẪU cho mỗi bản Android bán (tpl_a12 = Android 12, tpl_a15 = Android 15): máy khách nhân bản từ đó.
       Thiếu → TỰ TẠO bằng phonectl mktpl (MuMu: create --version N --mini, tự đặt tên, để TẮT) — khỏi mở MuMu bấm tay.
       Đọc danh sách máy lỗi → không tạo gì (không tạo trùng). --chi-kiem: chỉ báo. Máy chủ LDPlayer / MEmu: không làm gì.
       Trả [dòng cho phần TÓM TẮT]."""
    probs = []
    if emu_none(c) or (c.get("EMU") or "").strip().lower() != "mumu": return probs
    want = [v.strip() for v in (c.get("ANDROIDS") or "12,15").split(",") if v.strip() in MUMU_TPL_VERS]
    if not want: return probs
    rc, out = pctl("vmlist", t=180)
    names = {ln.split(",")[1].strip() for ln in (out or "").splitlines() if re.match(r"^\d+,[^,]+,", ln.strip())}
    if rc != 0 or not names:
        say("   (máy mẫu MuMu: chưa đọc được danh sách máy — lần sau kiểm lại)"); return probs
    miss = [v for v in want if f"tpl_a{v}" not in names]
    if not miss:
        say("   ✓ máy mẫu MuMu đủ: " + ", ".join(f"tpl_a{v}" for v in want)); return probs
    if ONLY_CHECK:
        say("   ✗ máy chủ MuMu THIẾU máy mẫu " + ", ".join(f"tpl_a{v}" for v in miss) + " → web không bán bản đó ở máy chủ này (chạy lệnh A không kèm --chi-kiem để tự tạo)")
        return [f"thiếu máy mẫu " + ", ".join(f"tpl_a{v}" for v in miss)]
    say("   Máy chủ MuMu thiếu máy mẫu " + ", ".join(f"tpl_a{v} (Android {v})" for v in miss) + " → tự tạo bằng lệnh (mỗi máy 1–3 phút)…")
    rc, out = pctl("mktpl", ",".join(miss), t=1800)
    for ln in (out or "").splitlines():
        if ln.strip(): say("      " + ln.strip()[:300])
    eng_poke()                                           # 24/11b: cloudphoned đọc lại máy mẫu NGAY (không chờ tới 10 phút)
    rc2, out2 = pctl("vmlist", t=180)
    names2 = {ln.split(",")[1].strip() for ln in (out2 or "").splitlines() if re.match(r"^\d+,[^,]+,", ln.strip())}
    left = [v for v in miss if f"tpl_a{v}" not in names2] if names2 else miss
    if left:
        probs.append("chưa tạo được máy mẫu " + ", ".join(f"tpl_a{v}" for v in left)
                     + " — mở MuMu: + New → đúng bản Android → đổi tên tpl_aNN → để TẮT (2 phút sau web tự bán)")
    else:
        say("   ✓ đã tạo máy mẫu " + ", ".join(f"tpl_a{v}" for v in miss) + " — khoảng 30 giây nữa web tự bán thêm các bản này ở máy chủ này")
    return probs

# ------------------------------------------------------------------ 2. bật lại dịch vụ
def log_size(svc):
    try: return os.path.getsize(os.path.join(LOGS, SVC_LOG[svc]))
    except OSError: return 0

def log_new(svc, since):
    try:
        with open(os.path.join(LOGS, SVC_LOG[svc]), "rb") as fh:
            fh.seek(0, 2); z = fh.tell(); fh.seek(since if since <= z else 0); return fh.read().decode("utf-8", "replace")
    except OSError:
        return ""

SVC_ARGS = {"cloudphoned": ["-u", "run.py", "cloudphoned.py"], "bluestream": ["-u", "bluestream.py"], "cpapi": ["-u", "run.py", "cpapi.py"]}
SVC_WAIT_PANEL = 45                                # 05/12d: chờ bảng CloudBlue bật lại tối đa 45 giây — quá thì sua-tat-ca TỰ bật

def svc_cmdlines(rx):
    """05/12d · dòng lệnh đầy đủ của các chương trình python* khớp rx (để bật lại ĐÚNG như cũ: cùng python, cùng tham số)."""
    out = ps("Get-CimInstance Win32_Process | Where-Object { $_.Name -like 'python*' -and $_.CommandLine -match '%s' } | "
             "ForEach-Object { $_.CommandLine }" % rx.replace("'", "''"), 60)
    return [ln.strip() for ln in out.splitlines() if ln.strip()]

def svc_python(saved=None):
    """05/12d · python dùng để bật dịch vụ: lấy từ dòng lệnh cũ của chính dịch vụ / dịch vụ khác đang chạy; không có thì python đang chạy file này."""
    for cl in (saved or []) + svc_cmdlines(r"(cloudphoned|bluestream|cpapi)\.py\W*$"):
        m = re.match(r'^\s*"([^"]+?python[w]?\.exe)"', cl, re.I) or re.match(r"^\s*(\S+?python[w]?\.exe)\b", cl, re.I)
        if m and os.path.isfile(m.group(1)):
            return re.sub(r"pythonw\.exe$", "python.exe", m.group(1), flags=re.I)
    return os.path.join(os.path.dirname(sys.executable), "python.exe") if sys.executable.lower().endswith("pythonw.exe") else sys.executable

def svc_start_direct(svc, saved=None, killed=False):
    """05/12d · bảng CloudBlue không bật lại dịch vụ (bảng đã tắt / treo — 05/12 win54 + win82 mất "nhận đơn" sau lượt tự cập nhật, máy vẫn chạy)
       → TỰ bật, TÁCH RỜI khỏi sua-tat-ca, nhật ký ghi tiếp vào logs/<dịch vụ>.log như bảng. Bảng bật lại sau đó thì bảng tự tắt bản thừa (đã có từ 14/11)."""
    cur = procs(SVC_RX[svc])
    if cur: return "đã chạy"
    if procs_unknown(cur) and not killed:              # 22/12h: không đọc được danh sách → KHÔNG bật thêm (tránh chạy 2 bản)
        return "KHÔNG tự bật — không đọc được danh sách tiến trình (máy chủ quá tải), tránh chạy 2 bản"
    cmd = [svc_python(saved)] + SVC_ARGS[svc]
    os.makedirs(LOGS, exist_ok=True)
    lf = open(os.path.join(LOGS, SVC_LOG[svc]), "ab")
    try:
        lf.write(("\n" + time.strftime("%H:%M:%S ") + f"[sua-tat-ca {VER}] bảng CloudBlue không bật lại {svc} → tự bật: " + " ".join(cmd[1:]) + "\n").encode("utf-8"))
        lf.flush()
        base = (0x00000008 | 0x00000200 | 0x00008000) if os.name == "nt" else 0         # tách rời + nhóm riêng + ưu tiên trên mức thường (như bảng)
        last = None
        for fl in ((base | 0x01000000, base) if os.name == "nt" else (0,)):            # thử thoát khỏi Job của tiến trình cha trước (cha tắt không kéo theo)
            try:
                p = subprocess.Popen(cmd, cwd=B, env=ENV, stdout=lf, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, close_fds=True,
                                     **({"creationflags": fl} if os.name == "nt" else {"start_new_session": True}))
                return f"pid {p.pid}"
            except OSError as e:
                last = e
        return f"lỗi: {last}"
    finally:
        lf.close()

def restart_services(changed, done_new=()):
    say("2/6 Bật lại dịch vụ (bản mới chạy ngay)")
    probs = []
    if ONLY_CHECK: say("   (bỏ qua — chỉ kiểm)"); return probs
    waited = False
    for svc in ("cloudphoned", "bluestream", "cpapi"):
        fp = os.path.join(B, SVC_FILE[svc])
        if not os.path.isfile(fp): continue
        pr = procs(SVC_RX[svc])
        if procs_unknown(pr):                               # 22/12h: máy chủ quá tải, PowerShell quá giờ → để nguyên (KHÔNG coi là chết, KHÔNG bật thêm)
            say(f"   ⚠ {SVC_VN[svc]}: không đọc được danh sách tiến trình (máy chủ quá tải — PowerShell quá 60 giây) → để nguyên, không bật thêm bản"
                + (" — bản mới chạy ở lượt cập nhật sau" if svc in changed else ""))
            if svc in changed: probs.append(f"{SVC_VN[svc]} chưa chạy bản mới (máy chủ quá tải) — bấm Cập nhật lại sau")
            continue
        if not pr:
            others = [o for o in ("cloudphoned", "bluestream", "cpapi") if o != svc and procs(SVC_RX[o])]
            if not others:
                say(f"   ⚠ {SVC_VN[svc]} đang KHÔNG chạy — bước 3 mở lại bảng CloudBlue"); continue
            # 05/12d: dịch vụ khác vẫn chạy (bước 3 sẽ KHÔNG mở lại bảng) → tự bật đúng dịch vụ đang chết
            since = log_size(svc); r = svc_start_direct(svc)
            say(f"   ⚠ {SVC_VN[svc]} đang KHÔNG chạy (dịch vụ khác vẫn chạy) → tự bật: {r}")
            t0 = time.time(); ok = False
            while time.time() - t0 < 90:
                time.sleep(3)
                if MARK_RUN[svc] in log_new(svc, since): ok = True; break
            if ok: say(f"   ✓ {SVC_VN[svc]}: đã chạy lại sau {time.time() - t0:.0f} giây")
            elif procs(SVC_RX[svc]): say(f"   ✓ {SVC_VN[svc]}: đã chạy lại — chưa thấy dòng khởi động trong nhật ký, xem lại sau 1 phút")
            else: say(f"   ✗ {SVC_VN[svc]}: tự bật không lên — mở bảng CloudBlue bấm ▶ Bật tất cả"); probs.append(f"{SVC_VN[svc]} chưa chạy lại")
            continue
        try: age_file = time.time() - os.path.getmtime(fp)
        except OSError: age_file = 0
        old = svc in changed or any(age > age_file + 5 for _, age in pr)          # chạy từ TRƯỚC khi file được thay → đang chạy bản cũ
        if not old: say(f"   = {SVC_VN[svc]}: đang chạy đúng file hiện có" + (" (bản mới)" if svc in done_new else "")); continue
        if svc == "cloudphoned" and not waited:
            waited = True
            if not wait_not_creating():
                say("   ✗ nhận đơn: máy chủ đang tạo máy khách quá 10 phút — CHƯA bật lại (file mới đã thay), chạy lại lệnh sau ít phút")
                probs.append("nhận đơn chưa chạy bản mới (đang tạo máy) — chạy lại lệnh sau"); continue
        if svc == "cpapi" and not wait_no_cycles():
            say("   ✗ công cụ máy: khách đang khởi động lại máy quá 5 phút — CHƯA bật lại (file mới đã thay), chạy lại lệnh sau ít phút")
            probs.append("công cụ máy chưa chạy bản mới (khách đang khởi động lại máy) — chạy lại lệnh sau"); continue
        if svc == "bluestream": say("   … phát hình bật lại: khách đang xem bị ngắt ~10 giây rồi app tự nối lại")
        since = log_size(svc); t0 = time.time()
        saved = svc_cmdlines(SVC_RX[svc])                    # 05/12d: nhớ dòng lệnh cũ (cùng python) để tự bật nếu bảng không bật lại
        for pid, _ in pr: kill(pid)
        since_k = log_size(svc)                              # 22/12h: mốc nhật ký NGAY SAU lúc tắt (dòng mới từ đây = bản mới đã chạy)
        say(f"   … {SVC_VN[svc]}: đã tắt bản cũ (pid {', '.join(str(p) for p, _ in pr)}) — chờ bảng CloudBlue bật lại bản mới")
        ok = False; self_started = False
        while time.time() - t0 < 90 + (SVC_WAIT_PANEL if self_started else 0):
            time.sleep(3)
            if MARK_RUN[svc] in log_new(svc, since): ok = True; break
            if not self_started and time.time() - t0 >= SVC_WAIT_PANEL:
                cur = procs(SVC_RX[svc])
                # 22/12h: không đọc được danh sách → nhật ký có dòng mới sau lúc tắt = bảng đã bật lại (chỉ dịch vụ ghi vào nhật ký) → chờ tiếp
                if not cur and not (procs_unknown(cur) and log_new(svc, since_k).strip()):
                    self_started = True                      # 05/12d: bảng không bật lại sau 45 giây (bảng tắt / treo) → tự bật
                    say(f"   ⚠ {SVC_VN[svc]}: bảng CloudBlue chưa bật lại sau {SVC_WAIT_PANEL} giây → tự bật: {svc_start_direct(svc, saved, killed=True)}")
        newp = [p for p, _ in procs(SVC_RX[svc])]
        if ok:
            say(f"   ✓ {SVC_VN[svc]}: bản mới đã chạy sau {time.time() - t0:.0f} giây")
            if svc == "bluestream":                         # 21/11a: nói rõ trạm máy PC bật hay tắt (dòng khởi động của bluestream)
                ln = next((x for x in reversed(log_new(svc, since).splitlines()) if "trạm trung chuyển máy PC" in x), "")
                if " TẮT (" in ln: say("     ⚠ trạm máy PC cho thuê đang TẮT:" + ln.split(" TẮT", 1)[1][:160] + " — phần máy điện thoại vẫn chạy bình thường")
                elif " BẬT" in ln: say("     ✓ trạm máy PC cho thuê: BẬT (máy PC thuê nối vào cổng phát hình của máy chủ này)")
        elif newp: say(f"   ✓ {SVC_VN[svc]}: đã chạy lại (pid {newp[0]}) — chưa thấy dòng khởi động trong nhật ký, xem lại sau 1 phút")
        else:
            say(f"   ✗ {SVC_VN[svc]}: CHƯA chạy lại sau 90 giây → mở bảng CloudBlue bấm ▶ Bật tất cả"); probs.append(f"{SVC_VN[svc]} chưa chạy lại")
    return probs


def restart_panel_if_old(c, changed):
    """14/12i · #156 · Trên máy chủ máy thật (EMU=none) hoặc khi chưa có dịch vụ nào chạy: nếu panel.py đang mở
    là bản CŨ hơn file C:\\blue\\panel.py trên đĩa → tự khởi động lại bảng CloudBlue (giữ quyền Admin qua tác vụ
    BlueRoblox nếu có) để giao diện nhận ngay bản mới (hết lỗi bấm ① Cài đặt / Cập nhật vẫn chạy curl.exe cũ)."""
    if ONLY_CHECK or may_chinh(c) or os.name != "nt":
        return False
    fp = os.path.join(B, "panel.py")
    if not os.path.isfile(fp):
        return False
    pr = procs(r"panel\.py")
    if not pr:
        return False
    try:
        age_file = time.time() - os.path.getmtime(fp)
    except OSError:
        age_file = 0
    is_old = ("panel" in (changed or ())) or any(age > age_file + 5 for _, age in pr)
    if not is_old:
        return False
    any_svc = any(procs(SVC_RX[s]) for s in ("cloudphoned", "bluestream", "cpapi"))
    if (not emu_none(c)) and any_svc:
        return False                               # máy chủ giả lập đang có khách xem: giữ an toàn, chỉ nạp lại khi bấm trong bảng / reboot
    say(f"   … bảng CloudBlue đang chạy bản cũ (pid {', '.join(str(p) for p, _ in pr)}) → tự mở lại bản mới…")
    for pid, _ in pr:
        kill(pid)
    time.sleep(2)
    launched = False
    try:
        q = run(["schtasks", "/query", "/tn", "BlueRoblox"], 20)
        if "BlueRoblox" in (q or ""):
            r = run(["schtasks", "/run", "/tn", "BlueRoblox"], 20)
            if "SUCCESS" in (r or "").upper() or "ATTEMPTED" in (r or "").upper():
                launched = True
    except Exception:
        pass
    if not launched:
        try:
            subprocess.Popen(
                [pythonw(), fp, "--auto"], cwd=B, env=ENV,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True, creationflags=(0x00000008 | 0x00000200),
            )
            launched = True
        except Exception as e:
            say(f"   ⚠ không mở lại được bảng CloudBlue bản mới ({e})")
            return False
    t0 = time.time()
    while time.time() - t0 < 35:
        if procs(r"panel\.py"):
            say(f"   ✓ bảng CloudBlue bản mới đã mở lại sau {time.time() - t0:.0f} giây")
            return True
        time.sleep(2)
    say("   ⚠ đã gửi lệnh mở lại bảng CloudBlue — kiểm tra sau ít giây")
    return True


def real_az_step(c):
    """14/12i · #157 · Trên máy chủ máy thật (EMU=none): tự động chạy A→Z (Box P30 LAN + cbguard + 🛡 Ẩn root & Play Integrity)
    cho toàn bộ điện thoại thật đã root đang nối máy chủ."""
    if ONLY_CHECK:
        say("5/6 · 6/6 Chế độ chỉ máy thật (EMU=none) — bỏ qua chạy A→Z máy thật (--chi-kiem).")
        return None
    if B not in sys.path:
        sys.path.insert(0, B)
    try:
        import importlib, realtools
        try:
            import reallan as _rlm
            importlib.reload(_rlm)
        except Exception:
            pass
        realtools = importlib.reload(realtools)
    except Exception as e:
        say(f"5/6 · 6/6 Chế độ chỉ máy thật (EMU=none) — chưa nạp được realtools.py ({e}).")
        return None
    say("5/6 · 6/6 Chế độ máy thật (EMU=none) → tự chạy A→Z (Box P30 LAN + cbguard + 🛡 Ẩn root & Play Integrity)…")
    return realtools.real_az_all(
        B,
        adb=ADB,
        cfg=c,
        log=say,
        include_pif=True,
        reboot_idle=(not AUTO),
    )

# ------------------------------------------------------------------ 3. tự chạy khi Windows khởi động lại
AUTOSTART_PS = r"""
$t = Get-ScheduledTask -TaskName 'BlueRoblox' -ErrorAction SilentlyContinue
if ($t) { 'TASK=1'; 'TASK_ARG=' + $t.Actions[0].Arguments; 'TASK_RL=' + $t.Principal.RunLevel } else { 'TASK=0' }
$lnk = "$env:ProgramData\Microsoft\Windows\Start Menu\Programs\StartUp\BlueRoblox.lnk"
if (Test-Path $lnk) { $s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk); 'LNK=1'; 'LNK_ARG=' + $s.Arguments } else { 'LNK=0' }
$u = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\CloudBlue.lnk"
if (Test-Path $u) { 'ULNK=1' } else { 'ULNK=0' }
$w = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon' -ErrorAction SilentlyContinue
'AUTOLOGON=' + $w.AutoAdminLogon
$a = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
'ADMIN=' + $a
"""
def kv(out):
    d = {}
    for ln in out.splitlines():
        if "=" in ln: k, v = ln.split("=", 1); d[k.strip()] = v.strip()
    return d

def pythonw():
    w = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    return w if os.path.isfile(w) else sys.executable

def fix_autostart():
    say("3/6 Tự chạy khi Windows khởi động lại")
    probs = []
    d = kv(ps(AUTOSTART_PS, 60))
    if not d: say("   ? không đọc được (PowerShell lỗi)"); return probs
    pw = pythonw(); pan = os.path.join(B, "panel.py")
    if d.get("TASK") == "1":
        rl = (d.get("TASK_RL") or "").strip().lower()                         # 17/11e2: bảng chạy quyền gì sau mỗi lần Windows lên
        if rl == "highest": say("   ✓ tác vụ BlueRoblox mở bảng bằng quyền Admin")
        elif rl:
            say("   ⚠ tác vụ BlueRoblox mở bảng bằng quyền THƯỜNG → lệnh A trên máy này phải chạy PowerShell thường.\n"
                "     Khuyên: bảng → 🔑 Tự đăng nhập + tự chạy (tác vụ chạy Admin) rồi khởi động lại Windows lúc vắng khách")
        if d.get("LNK") == "1" or d.get("ULNK") == "1":
            say("   ⚠ ngoài tác vụ còn lối tắt Startup cũng mở bảng (quyền thường) → mỗi lần Windows lên bảng có thể chạy khác quyền")
        if "--auto" in d.get("TASK_ARG", ""): say("   ✓ tác vụ BlueRoblox (tự mở bảng lúc đăng nhập): có --auto")
        elif ONLY_CHECK: say("   ✗ tác vụ BlueRoblox THIẾU --auto (bảng mở mà không tự bật gì)"); probs.append("tác vụ thiếu --auto")
        else:
            out = ps("$t = Get-ScheduledTask -TaskName 'BlueRoblox'; $a = $t.Actions[0]; $a.Arguments = ($a.Arguments + ' --auto').Trim(); "
                     "Set-ScheduledTask -TaskName 'BlueRoblox' -Action $a | Out-Null; (Get-ScheduledTask -TaskName 'BlueRoblox').Actions[0].Arguments", 60)
            if "--auto" in out: say("   ✓ tác vụ BlueRoblox thiếu --auto → đã thêm (lần sau Windows lên là tự bật A→Z)")
            else: say("   ✗ tác vụ BlueRoblox thiếu --auto mà không sửa được (mở PowerShell bằng quyền Admin rồi chạy lại)"); probs.append("tác vụ thiếu --auto")
    if d.get("LNK") == "1":
        if "--auto" in d.get("LNK_ARG", ""): say("   ✓ lối tắt Startup BlueRoblox: có --auto")
        elif not ONLY_CHECK:
            out = ps("$l = \"$env:ProgramData\\Microsoft\\Windows\\Start Menu\\Programs\\StartUp\\BlueRoblox.lnk\"; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($l); "
                     "$s.TargetPath = '%s'; $s.Arguments = '\"%s\" --auto'; $s.WorkingDirectory = '%s'; $s.Save(); "
                     "(New-Object -ComObject WScript.Shell).CreateShortcut($l).Arguments" % (pw, pan, B), 60)
            if "--auto" in out: say("   ✓ lối tắt Startup BlueRoblox thiếu --auto → đã sửa")
            else: say("   ✗ lối tắt Startup thiếu --auto mà không sửa được (cần quyền Admin)"); probs.append("lối tắt thiếu --auto")
    if d.get("TASK") != "1" and d.get("LNK") != "1" and d.get("ULNK") != "1":
        if ONLY_CHECK: say("   ✗ CHƯA có gì tự mở bảng CloudBlue khi Windows lên"); probs.append("chưa tự chạy")
        else:
            out = ps("$l = \"$env:APPDATA\\Microsoft\\Windows\\Start Menu\\Programs\\Startup\\CloudBlue.lnk\"; $s = (New-Object -ComObject WScript.Shell).CreateShortcut($l); "
                     "$s.TargetPath = '%s'; $s.Arguments = '\"%s\" --auto'; $s.WorkingDirectory = '%s'; $s.Save(); Test-Path $l" % (pw, pan, B), 60)
            if "True" in out: say("   ✓ chưa có gì tự mở bảng khi Windows lên → đã thêm lối tắt Startup (kèm --auto)")
            else: say("   ✗ chưa có gì tự mở bảng khi Windows lên — bảng CloudBlue → bấm 🔑 Tự đăng nhập + tự chạy"); probs.append("chưa tự chạy")
    if d.get("AUTOLOGON") == "1": say("   ✓ Windows tự đăng nhập: bật")
    else:
        say("   ⚠ Windows CHƯA tự đăng nhập → khởi động lại sẽ đứng ở màn hình mật khẩu, máy khách không chạy tới khi có người đăng nhập.\n"
            "     Sửa: bảng CloudBlue → bấm 🔑 Tự đăng nhập + tự chạy (tự gõ mật khẩu Windows vào bảng)")
        probs.append("Windows chưa tự đăng nhập (bấm 🔑 trong bảng)")
    return probs

# ------------------------------------------------------------------ 0. 17/11e: chạy cùng quyền với bảng CloudBlue
_WIN = os.name == "nt"
def is_admin():
    if not _WIN: return False
    try:
        import ctypes; return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception: return False

def elev(pid):
    """Tiến trình chạy bằng quyền Admin? True / False / None (không đọc được). Cửa sổ thường bị từ chối đọc → coi là Admin."""
    if not _WIN: return None
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True); a = ctypes.WinDLL("advapi32", use_last_error=True)
        k.OpenProcess.restype = ctypes.c_void_p; k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        a.OpenProcessToken.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_void_p)]
        a.GetTokenInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
        hp = k.OpenProcess(0x1000, False, int(pid))                      # PROCESS_QUERY_LIMITED_INFORMATION
        if not hp: return None
        try:
            tok = ctypes.c_void_p()
            if not a.OpenProcessToken(hp, 0x0008, ctypes.byref(tok)):    # TOKEN_QUERY
                return True if ctypes.get_last_error() == 5 and not is_admin() else None
            try:
                e = ctypes.c_ulong(0); n = ctypes.c_ulong(0)
                if not a.GetTokenInformation(tok, 20, ctypes.byref(e), 4, ctypes.byref(n)): return None   # TokenElevation
                return bool(e.value)
            finally: k.CloseHandle(tok)
        finally: k.CloseHandle(hp)
    except Exception: return None

def priv_gate():
    """17/11e: lệnh A phải chạy CÙNG quyền với bảng CloudBlue (bảng chạy bằng quyền Admin). Khác quyền → máy bật từ lệnh này chạy quyền
       khác → MuMu báo xung đột ("Unable to start the Android Device … administrator privileges") và không bật được máy nào nữa.
       Trả None (chạy tiếp) hoặc câu báo (dừng, không đụng gì)."""
    if not _WIN: return None
    me = is_admin()
    pe = [elev(pid) for pid, _ in panel_procs()] + [elev(pid) for sv in ("cloudphoned", "bluestream", "cpapi") for pid, _ in procs(SVC_RX[sv])]
    ref = True if any(e is True for e in pe) else (False if any(e is False for e in pe) else None)
    if not me and ref is not False:
        return ("lệnh A đang chạy KHÔNG có quyền Admin" + (" mà bảng CloudBlue chạy bằng quyền Admin" if ref else "") + ".\n"
                "     Bật / khởi động lại máy từ cửa sổ này → giả lập chạy lẫn quyền, MuMu báo \"Unable to start the Android Device\" và\n"
                "     không bật được máy nào nữa. Đóng cửa sổ này → chuột phải nút Start → Terminal (Admin) (hoặc Windows PowerShell (Admin))\n"
                "     → dán lại lệnh A. Thanh tiêu đề cửa sổ phải có chữ \"Administrator\".")
    if me and ref is False:
        return ("bảng CloudBlue trên máy chủ này đang chạy KHÔNG có quyền Admin mà lệnh A chạy bằng quyền Admin → máy bật từ đây sẽ lẫn quyền.\n"
                "     Lần này: đóng cửa sổ này, mở PowerShell THƯỜNG (không Admin) rồi dán lại lệnh A (cùng quyền với bảng).\n"
                "     Muốn cả máy chủ chạy Admin (khuyên dùng): bảng → 🔑 Tự đăng nhập + tự chạy, rồi khởi động lại Windows lúc vắng khách.\n"
                "     ĐỪNG đóng bảng mở lại bằng Admin lúc máy ảo còn chạy — máy ảo cũ quyền thường + bảng Admin = lẫn quyền.")
    return None

PRIV_DONE = []
def priv_fix():
    """17/11e: máy ảo đang chạy sai quyền (bật từ lệnh A chạy KHÔNG Admin lần trước, mở MuMu bằng tay…) → phonectl quyen --sua:
       mở lại chương trình chính MuMu chạy sai quyền + tắt êm rồi bật lại đúng các máy khách chạy sai quyền."""
    say("4b/6 Quyền chạy của giả lập (lẫn Admin / quyền thường → MuMu báo xung đột, không bật được máy)")
    if not _WIN: say("   (bỏ qua — không phải Windows)"); return []
    if not ONLY_CHECK: say("   (bước này có thể mất 1–3 phút — trong lúc chờ ĐỪNG bấm gì trên bảng MuMu / đừng bấm \"Restart now\" của MuMu)")
    rc, out = pctl("quyen", *([] if ONLY_CHECK else ["--sua"]), t=1800)
    if "QUYEN_KQ" not in out:
        say("   ? phonectl chưa có lệnh kiểm quyền (bản cũ) — bỏ qua"); return []
    for ln in out.splitlines():
        if ln.startswith("   ") and ("lệnh này:" in ln or "máy đang chạy:" in ln or "sau khi sửa" in ln or "SAI QUYỀN" in ln
                                      or "✓" in ln or "✗" in ln or "⚠" in ln or "…" in ln): say(ln)
    kq = next((ln for ln in out.splitlines() if ln.startswith("QUYEN_KQ")), "")
    if kq.split()[1:2] == ["khong_can"]: return []          # 17/11e4: máy chủ LDPlayer / MEmu — không có lỗi xung đột quyền
    if kq.split()[1:2] in (["dung"], ["khong_biet"]): say("   ✓ giả lập chạy đúng 1 loại quyền"); return []
    if "bang_thuong" in kq:
        return ["bảng CloudBlue chạy quyền thường mà có máy chạy quyền Admin (lẫn quyền) → khởi động lại Windows lúc vắng khách"]
    m = re.search(r"da_sua=(\d+) chua_sua=(\d+)", kq)
    if m:
        if int(m.group(1)): PRIV_DONE.append(int(m.group(1)))
        if int(m.group(2)): return [f"{m.group(2)} máy chạy sai quyền chưa sửa được (xem dòng ⚠ / ✗ ở bước 4b) — chạy lại lệnh A sau 2 phút"]
        cs = re.search(r"con_sai=(\d+)", kq)
        if cs and int(cs.group(1)):
            return [f"sau khi sửa vẫn còn {cs.group(1)} tiến trình / máy chạy sai quyền (xem bước 4b) — chạy lại lệnh A sau 2 phút"]
        return []
    m = re.search(r"sai=(\d+)", kq)
    if m: return [f"{m.group(1)} máy chạy sai quyền Admin — chạy lệnh A (không --chi-kiem) bằng PowerShell (Admin) để bật lại đúng quyền"]
    if "khong_admin" in kq: return ["chưa sửa được máy chạy sai quyền — chạy lệnh A bằng PowerShell (Admin)"]
    return []

PANEL_RX = re.compile(r"(?i)panel\.pyw?\b|bluerobloxserver\.exe")     # 22/12i: cha là bảng CloudBlue (panel.py / BlueRobloxServer.exe)
DEDUPE_PS_S = 120                                  # 22/12j: dọn bản thừa chờ PowerShell tới 120 giây (chỉ chạy khi > 1 bản — hiếm)

SVC_TREE_PS = ("try { $py = @(Get-CimInstance Win32_Process -Filter \"Name like 'python%'\" -ErrorAction Stop) } catch { exit 3 }; "
               "@BUSY@"
               "$py | Where-Object { $_.CommandLine -match '@RX@' } | ForEach-Object { "
               "$pp = $null; try { $pp = Get-CimInstance Win32_Process -Filter ('ProcessId=' + $_.ParentProcessId) -ErrorAction Stop } catch { exit 4 }; "
               "$pc = if ($pp -and $pp.CreationDate -le $_.CreationDate) { [string]$pp.Name + ' ' + [string]$pp.CommandLine } else { '' }; "
               "'{0}|{1}|{2}|{3}' -f $_.ProcessId, [int]((Get-Date) - $_.CreationDate).TotalSeconds, $_.ParentProcessId, ($pc -replace '[\\r\\n|]', ' ') }; "
               "'CB_PS_OK'")
SVC_TREE_BUSY = "$py | Where-Object { $_.CommandLine -match '@BRX@' } | ForEach-Object { 'BUSY ' + $_.ProcessId }; "

def svc_tree(rx, busy_rx=None, t=60):
    """22/12i · [(pid, tuổi giây, pid cha, tên + dòng lệnh của cha)] các python* khớp rx · None = không đọc được (PowerShell quá giờ / lỗi).
       Cha chỉ tính khi cha bật TRƯỚC con (pid cha bị tái dùng → coi như không có cha); hỏi cha lỗi → None (KHÔNG coi là mồ côi).
       22/12j · win7 22/12 quá tải: đọc toàn bộ tiến trình quá 60 giây → chỉ hỏi WMI tiến trình python (lọc WQL) + hỏi riêng từng cha;
       busy_rx → thêm .busy = [pid…] khớp busy_rx (lệnh tạo / nâng máy) trong CÙNG 1 lần đọc."""
    sc = SVC_TREE_PS.replace("@BUSY@", SVC_TREE_BUSY.replace("@BRX@", busy_rx.replace("'", "''")) if busy_rx else "").replace("@RX@", rx.replace("'", "''"))
    out = ps(sc, t)
    if "CB_PS_OK" not in out: return None
    res = _Procs(); res.busy = []
    for ln in out.splitlines():
        if ln.startswith("BUSY ") and ln[5:].strip().isdigit(): res.busy.append(int(ln[5:].strip())); continue
        q = ln.split("|", 3)
        if len(q) == 4 and q[0].strip().isdigit() and q[1].strip().lstrip("-").isdigit() and int(q[0]) != os.getpid():
            res.append((int(q[0]), int(q[1]), int(q[2]) if q[2].strip().isdigit() else 0, q[3].strip()))
    return res

def dedupe_cloudphoned():
    """22/12i · win7 22/12: 5 bản nhận đơn (cloudphoned) cùng chạy — lượt cập nhật cũ tự bật thêm lúc PowerShell quá giờ (xem 22/12h).
       cloudphoned không giữ cổng nên bản thừa KHÔNG tự thoát: bản nào cũng nhận đơn, chạy lệnh phonectl / adb riêng → máy chủ càng quá tải
       (lệnh phonectl treo quá 5 phút). Tắt bản THỪA, giữ bản do bảng CloudBlue quản (cha là bảng → bảng không bị kích bật lại, không mất
       nhịp báo); không bản nào do bảng quản → giữ bản mới nhất. Từ 2 bản do bảng quản trở lên (nhiều bảng cùng mở) → KHÔNG tắt bản do bảng
       quản (các bảng sẽ bật lại lẫn nhau), chỉ tắt bản mồ côi + báo (22/12k). Đang tạo / nâng máy khách (hoặc không đọc được) → không tắt gì, lượt sau dọn. Trả câu báo ("" = không có gì làm)."""
    rows = svc_tree(SVC_RX["cloudphoned"], CREATE_RX, DEDUPE_PS_S)
    if rows is None: rows = svc_tree(SVC_RX["cloudphoned"], CREATE_RX, DEDUPE_PS_S)     # 22/12j: máy chủ quá tải → thử lại 1 lần
    if rows is None: return "? không đọc được danh sách tiến trình (máy chủ quá tải) — chưa dọn bản thừa, lượt sau dọn"
    if len(rows) <= 1: return ""
    if getattr(rows, "busy", None):                         # đang tạo / nâng máy khách → KHÔNG tắt bản nào (bản thừa có thể đang giữ đơn đó), lượt sau dọn
        return "⚠ đang tạo / nâng máy khách — chưa dọn bản nhận đơn thừa, lượt sau dọn"
    managed = [r for r in rows if PANEL_RX.search(r[3])]
    multi = (f"{len(managed)} bản do {len(managed)} bảng CloudBlue cùng quản (pid {', '.join(str(r[0]) for r in managed)}) — KHÔNG tự tắt "
             "(các bảng sẽ bật lại lẫn nhau): đóng bớt bảng CloudBlue (chỉ để 1) hoặc khởi động lại máy chủ lúc vắng khách") if len(managed) >= 2 else ""
    if multi:                                               # 22/12k: win7 22/12 — 2 bảng + 3 bản mồ côi → vẫn tắt bản MỒ CÔI (không bảng nào bật lại)
        extra = [r for r in rows if not PANEL_RX.search(r[3])]
        if not extra: return "⚠ " + multi
        keep_txt = "còn " + multi
    else:
        keep = managed[0] if managed else min(rows, key=lambda r: r[1])
        extra = [r for r in rows if r[0] != keep[0]]
        keep_txt = f"giữ pid {keep[0]} ({'do bảng CloudBlue quản' if managed else 'mới nhất, bảng không quản bản nào'})"
    for pid, _, _, _ in extra: kill(pid)
    left = svc_tree(SVC_RX["cloudphoned"], None, DEDUPE_PS_S)
    still = [r[0] for r in (left or []) if r[0] in {x[0] for x in extra}]
    return (f"{'⚠' if (still or multi) else '✓'} đã tắt {len(extra) - len(still)}/{len(extra)} bản nhận đơn thừa (pid {', '.join(str(r[0]) for r in extra)}) — "
            + keep_txt + (f" · chưa tắt được pid {', '.join(map(str, still))}" if still else ""))

def panel_procs():
    out = ps("Get-CimInstance Win32_Process | Where-Object { ($_.Name -like 'python*' -and $_.CommandLine -match 'panel\\.py') -or $_.Name -eq 'BlueRobloxServer.exe' } | "
             "ForEach-Object { '{0} {1}' -f $_.ProcessId, $_.Name }", 60)
    return [(int(q[0]), q[1]) for q in (ln.split() for ln in out.splitlines()) if len(q) == 2 and q[0].isdigit()]

def ensure_running(c):
    """Không dịch vụ nào chạy (bảng mở mà chưa bật gì / bảng chưa mở) → mở lại bảng CloudBlue kiểu TỰ BẬT A→Z."""
    sp = int(c.get("STREAM_PORT") or 8189)
    upl = listening([8000, 8010, sp]); up = upl or set()
    if up: return None
    pc = procs(SVC_RX["cloudphoned"])
    if pc: return None
    pb = procs(SVC_RX["bluestream"])
    if pb: return None
    if upl is None and (procs_unknown(pc) or procs_unknown(pb)):      # 22/12h: netstat + PowerShell đều quá giờ (máy chủ quá tải) → không biết → để nguyên
        say("   ⚠ không kiểm được dịch vụ (máy chủ quá tải: netstat / PowerShell quá giờ) → để nguyên, không mở lại bảng"); return None
    pans = panel_procs()
    if ONLY_CHECK:
        say("   ✗ KHÔNG dịch vụ nào chạy (máy khách không bật, không nhận đơn) — mở bảng CloudBlue bấm ▶ Bật tất cả"); return "không dịch vụ nào chạy"
    if any(n.lower() == "bluerobloxserver.exe" for _, n in pans):
        say("   ✗ KHÔNG dịch vụ nào chạy — bảng BlueRobloxServer đang mở: bấm ▶ Bật tất cả trong bảng"); return "không dịch vụ nào chạy"
    for pid, _ in pans: kill(pid)
    if pans:
        time.sleep(2)
        if panel_procs():
            say("   ✗ KHÔNG dịch vụ nào chạy, mà không tắt được bảng CloudBlue đang mở (bảng chạy quyền Admin) → bấm ▶ Bật tất cả trong bảng")
            return "không dịch vụ nào chạy"
    try:
        subprocess.Popen([pythonw(), os.path.join(B, "panel.py"), "--auto"], cwd=B, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True, creationflags=(0x00000008 | 0x00000200) if os.name == "nt" else 0)
    except Exception as e:
        say(f"   ✗ không mở được bảng CloudBlue ({e}) — mở tay rồi bấm ▶ Bật tất cả"); return "không mở được bảng"
    say(("   ⚠ bảng CloudBlue mở mà KHÔNG chạy dịch vụ nào → đã mở lại bảng kiểu tự bật A→Z" if pans else
         "   ⚠ bảng CloudBlue chưa mở, không dịch vụ nào chạy → đã mở bảng kiểu tự bật A→Z") + " — chờ dịch vụ lên (tối đa 3 phút)…")
    t0 = time.time()
    while time.time() - t0 < 180:
        time.sleep(5)
        if procs(SVC_RX["cloudphoned"]) and (listening([sp]) or set()):
            say(f"   ✓ dịch vụ đã chạy sau {time.time() - t0:.0f} giây (bảng tự bật tiếp máy khách)"); return "LAUNCHED"
    say("   ✗ 3 phút dịch vụ vẫn chưa chạy — xem bảng CloudBlue (tab Tổng quan)"); return "dịch vụ chưa chạy"

# ------------------------------------------------------------------ 4. mạng / dịch vụ
def cf_status(host):
    """Hỏi https://<host>/ qua Cloudflare → 200 = tới được bộ phát hình (trả 'BlueRoblox stream v2') · 1033 = đường hầm KHÔNG NỐI
       (Cloudflare trả 530 / lỗi 1033) · 502 = hầm nối mà không tới cổng phát hình web · mã khác · 0 = không hỏi được."""
    try:
        with urllib.request.urlopen(urllib.request.Request("https://" + host + "/", headers={"User-Agent": "cloudblue-sua-may-that"}), timeout=12) as r:
            b = r.read(200)
            return 200 if r.status == 200 and b"stream v2" in b else 2000 + r.status if r.status == 200 else r.status
    except urllib.error.HTTPError as e:
        try: body = e.read(8000).decode("utf-8", "replace")
        except Exception: body = ""
        return 1033 if e.code == 530 or "Error 1033" in body else e.code
    except Exception:
        return 0

def cf_check(c, running):
    """15/11: dịch vụ cloudflared 'đang chạy' chưa chắc đường hầm đã NỐI. Hầm không nối → khách web / iPhone không mở được máy nào
       của máy chủ này (app / PC vẫn vào vì đi thẳng IP). Hỏi thử tên Cloudflare của máy chủ (STREAM_WS); lỗi 1033 → khởi động lại
       đường hầm rồi hỏi lại tối đa 30 giây. --chi-kiem: chỉ báo."""
    m = re.match(r"wss?://([A-Za-z0-9.-]+)", str(c.get("STREAM_WS") or "").strip())
    if not m: return []
    host = m.group(1); st = cf_status(host)
    if st == 0:
        say(f"   ? web qua Cloudflare ({host}): chưa hỏi thử được (máy chủ chưa ra mạng?)"); return []
    if st == 200:
        say(f"   ✓ web qua Cloudflare ({host}): thông"); return []
    if st == 2200:
        say(f"   ✗ web qua Cloudflare ({host}): trả về trang khác, không phải bộ phát hình — tên này đang trỏ nhầm chỗ?")
        return ["web qua Cloudflare trả trang lạ"]
    if st != 1033:
        say(f"   ✗ web qua Cloudflare ({host}): lỗi {st}" + (" — hầm nối mà không tới cổng phát hình web (xem dòng phát hình bên dưới)" if st == 502 else ""))
        return [f"web qua Cloudflare lỗi {st}"]
    say(f"   ✗ web qua Cloudflare ({host}): đường hầm KHÔNG NỐI (lỗi 1033) — khách web / iPhone không mở được máy nào ở máy chủ này")
    if ONLY_CHECK: return ["đường hầm Cloudflare không nối (lỗi 1033)"]
    if running: run(["sc", "stop", "cloudflared"], 40); time.sleep(4)
    run(["sc", "start", "cloudflared"], 40)
    for _ in range(6):                                   # hầm nối lại thường mất 5–20 giây
        time.sleep(5); st = cf_status(host)
        if st == 200: break
    if st == 200:
        say("     → đã khởi động lại đường hầm: ✓ web nối lại được"); return []
    say(f"     → đã khởi động lại đường hầm mà VẪN lỗi {st or '(không hỏi được)'} — xem mục 'Đường hầm Cloudflare' trong hướng dẫn")
    return [f"đường hầm Cloudflare vẫn lỗi {st or '?'} sau khi khởi động lại"]

def check_net(c):
    say("4/6 Dịch vụ + đường mạng")
    probs = []
    sp, wp = int(c.get("STREAM_PORT") or 8189), int(c.get("STREAM_WS_PORT") or 8020)
    up = listening([sp, wp, 8000, 8010])
    for lab, p in (("phát hình app (đi thẳng)", sp), ("phát hình qua Cloudflare", wp), ("trình phát hình web", 8000), ("cổng bảo vệ (cpapi)", 8010)):
        if up is None: say(f"   ? cổng {p} {lab}: không đọc được netstat"); continue
        say(f"   {'✓' if p in up else '✗'} cổng {p} {lab}: {'đang mở' if p in up else 'ĐÓNG'}")
        if p not in up and p in (sp, wp): probs.append(f"cổng {p} đóng")
    q = run(["sc", "query", "cloudflared"], 20)
    if "SERVICE_NAME" in q:
        okc = re.search(r":\s*4\s+RUNNING", q) is not None
        say(f"   {'✓' if okc else '✗'} đường hầm Cloudflare: {'đang chạy' if okc else 'KHÔNG CHẠY'}")
        if not okc:
            if not ONLY_CHECK: run(["sc", "start", "cloudflared"], 30); say("     → đã bật lại đường hầm"); time.sleep(10)
            probs.append("Cloudflare tắt")
        probs += cf_check(c, okc)
    ph = phones() or []
    a_c = sum(float(p.get("cpu") or 0) for p in ph); a_r = sum(float(p.get("ram") or 0) for p in ph)
    cap_c = float(c.get("CAP_CPU") or 100); cap_r = float(c.get("CAP_RAM") or 112)       # 16/11d: trần nhân 100 (trước 68)
    if not str(c.get("CAP_RAM") or "").strip():                                          # 30/11b: không đặt CAP_RAM → trần tự theo RAM thật (như cloudphoned)
        try:
            tot = float((ps("[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / 1GB)", 30) or "0").strip().replace(",", ".") or 0)
            if tot > 0: cap_r = max(cap_r, float(int(tot * float(c.get("CAP_RAM_PCT") or 87.5) / 100)))
        except Exception: pass
    over = (cap_c > 0 and a_c >= cap_c) or (cap_r > 0 and a_r >= cap_r)
    say(f"   {'⚠' if over else '✓'} đã cấp {a_c:g} nhân · {a_r:g}GB cho {len(ph)} máy (trần {cap_c:g} nhân · {cap_r:g}GB)"
        + (" → ĐÃ ĐẦY: ngừng nhận máy mới tới khi xuống dưới trần (máy đang có vẫn chạy bình thường)" if over else ""))
    for svc in ("cloudphoned", "bluestream"):
        pr = procs(SVC_RX[svc]); n = len(pr)
        if procs_unknown(pr):                               # 22/12h: win7 22/12 báo oan « 0 bản » lúc CPU 89–100 % (dịch vụ vẫn chạy, nhịp báo vẫn đều)
            say(f"   ? {SVC_VN[svc]}: không đếm được tiến trình (máy chủ quá tải — PowerShell quá 60 giây) — xem nhịp báo máy chủ trên web"); continue
        if svc == "cloudphoned" and n > 1 and not ONLY_CHECK and not may_chinh(c):     # 22/12i: win7 22/12 — 5 bản nhận đơn cùng chạy
            say(f"   ⚠ {SVC_VN[svc]}: {n} bản cùng chạy (nên chỉ 1) → dọn bản thừa…")
            msg = dedupe_cloudphoned()
            if msg: say("     " + msg)
            pr = procs(SVC_RX[svc]); n = len(pr)
            if procs_unknown(pr):
                say(f"   ? {SVC_VN[svc]}: không đếm được tiến trình (máy chủ quá tải — PowerShell quá 60 giây) — xem nhịp báo máy chủ trên web"); continue
        say(f"   {'✓' if n == 1 else '✗' if n == 0 else '⚠'} {SVC_VN[svc]}: " + ("đang chạy" if n == 1 else "KHÔNG chạy" if n == 0 else f"{n} bản cùng chạy (nên chỉ 1)"))
        if n != 1: probs.append(f"{SVC_VN[svc]}: {n} bản")
    return probs

# ------------------------------------------------------------------ 5. máy khách
def black(s):
    """Ảnh màn hình Android tối hết (< 0,3% điểm sáng)? None = không chụp được."""
    d = adb("-s", s, "exec-out", "screencap", t=25, raw=True)
    if len(d) < 16: return None
    w, h = struct.unpack("<II", d[:8]); n = w * h; hd = len(d) - n * 4
    if n <= 0 or hd not in (12, 16): return None
    st = max(1, n // 6000); tot = lit = 0
    for i in range(0, n, st):
        o = hd + 4 * i; tot += 1
        if d[o] > 24 or d[o + 1] > 24 or d[o + 2] > 24: lit += 1
    return lit * 1000 < tot * 3

def booted(s): return adb("-s", s, "shell", "getprop sys.boot_completed", t=12).strip() == "1"

def adb_ok(s):
    adb("connect", s, t=10)
    if adb("-s", s, "get-state", t=8).strip() == "device": return True, ""
    adb("disconnect", s, t=8); adb("connect", s, t=10)              # adb TCP hay kẹt "offline" → ngắt + nối lại
    if adb("-s", s, "get-state", t=8).strip() == "device": return True, "adb kẹt → đã nối lại"
    return False, ""

def focus(s):
    o = adb("-s", s, "shell", "dumpsys window | grep -m1 mCurrentFocus", t=15)
    m = re.search(r"\s([\w.]+)/", o)
    return m.group(1) if m else ("-" if "null" in o or not o.strip() else "?")

def is_home(pk): return pk in ("-", "?") or any(k in pk.lower() for k in HOME_PK)

# 16/11k: sổ khoá Android (keystore2) hỏng → Android sập / khởi động lại liên tục (màn đen, khách chờ mãi) — xem phonectl ksfix
KS_SH = ("[ $(id -u) = 0 ] || { echo KS_NOROOT; exit 0; }; F=/data/misc/keystore/persistent.sqlite; if [ ! -e $F ]; then echo KS_NOFILE; "
         "elif [ ! -s $F ]; then echo KS_EMPTY; elif ! H=$(head -c 6 $F); then echo KS_ERR; elif [ x$H = xSQLite ]; then echo KS_OK; else echo KS_BAD; fi")
def ks_bad(s):
    """16/11k2: lệnh kiểm không có dấu nháy, chỉ chạy khi đang là root; thử su -c · su 0 sh -c · adb đã là root. Không kiểm được → False."""
    for pre in ("su -c", "su 0 sh -c", ""):
        o = adb("-s", s, "shell", KS_SH if pre == "" else f"{pre} '{KS_SH}'", t=20)
        k = re.findall(r"KS_[A-Z]+", o)
        if k and k[-1] != "KS_NOROOT": return k[-1] == "KS_BAD"
    return False

def check_phone(p):
    nm = str(p["name"]); s = "127.0.0.1:%s" % p["port"]; r = {"name": nm, "s": s, "port": p["port"], "st": "OK", "note": "", "act": None}
    ok, note = adb_ok(s)
    if note: r["note"] += " (" + note + ")"
    if not ok: r.update(st="MẤT ADB", act="restart"); return r
    if not booted(s): r.update(st="CHƯA LÊN", act="restart"); return r
    if ks_bad(s):
        r.update(st="SỔ KHOÁ HỎNG", act="ksfix"); r["note"] += " — Android sẽ sập liên tục (màn đen) → sửa sổ khoá + khởi động lại"; return r
    w = adb("-s", s, "shell", "dumpsys power | grep -m1 mWakefulness=", t=10)
    if "mWakefulness=" in w and "Awake" not in w:
        adb("-s", s, "shell", "input keyevent 224", t=10); r["note"] += " (màn hình đang TẮT → đã bật sáng)"; time.sleep(1)
    adb("-s", s, "shell", "wm dismiss-keyguard; settings put system screen_off_timeout 2147483647; svc power stayon true", t=12)
    pk = focus(s); r["app"] = pk
    b = black(s)
    for _ in range(2):
        if not b: break
        time.sleep(4); b = black(s)
    if b is None: r.update(st="?"); r["note"] += " (không chụp được màn hình)"; return r
    if not b: return r
    if re.search(r"fl=[^\n]*\bSECURE\b", adb("-s", s, "shell", "dumpsys window windows", t=25)):
        r["note"] += " (app chặn chụp màn hình — không tính)"; return r
    if is_home(pk): r.update(st="ĐEN", act="restart"); return r
    r.update(st="ĐEN TRONG APP"); r["note"] += " — đang mở app/game (có thể game tắt hình để treo máy) → KHÔNG tự khởi động lại"
    return r

def sb_rows(c, q):
    url, key = c.get("SUPABASE_URL", "").rstrip("/"), c.get("SUPABASE_SERVICE_KEY", "")
    if not url or not key: return None
    try:
        req = urllib.request.Request(url + "/rest/v1/" + q, headers={"apikey": key, "Authorization": "Bearer " + key, "User-Agent": "cloudblue-sua-may-that"})
        with urllib.request.urlopen(req, timeout=30) as r: return json.loads(r.read().decode() or "[]")
    except Exception:
        return None

GHOST = []

def remake_ghosts():
    """--lam-moi-may-ma: tạo lại máy MỚI (đúng cấu hình, bản Android, hạn) cho khách có máy "ma" còn hạn — remake.py, từng máy một."""
    if not GHOST: return []
    say(f"--- tạo lại {len(GHOST)} máy \"ma\" còn hạn (mỗi máy 2–5 phút, làm lần lượt) ---")
    code, out = run2([sys.executable, os.path.join(B, "run.py"), "remake.py", "all"], 4 * 3600)
    for ln in out.splitlines():
        ln = ln.strip()
        if ln.startswith(("✓ ĐÃ LÀM MỚI", "✗", "=====")) or "ĐÃ LÀM MỚI" in ln: say("   " + ln[:170])
    m = re.search(r"ĐÃ LÀM MỚI (\d+)/(\d+)", out)
    return [m.group(1), m.group(2)] if m else []

def phones():
    try: return json.load(open(os.path.join(B, "redroid", "phones.json"), encoding="utf-8-sig")).get("phones", [])
    except Exception: return None

try: DISK_MIN_GB = float(os.environ.get("CB_DISK_MIN_GB") or 25)          # ổ đĩa còn dưới ngần này GB (hoặc dưới 7%) → dòng ✗ trong TÓM TẮT
except ValueError: DISK_MIN_GB = 25.0
DON = {}
def dondep():
    """17/11f — máy khách web đã HUỶ mà còn nằm trên máy chủ (lần xoá trước lỗi, khách huỷ lúc máy chủ tắt, máy mất tên…) → xoá hẳn máy ảo +
       dữ liệu ngay (phonectl dondep --xoa: CHỈ máy web ghi "đã huỷ"; máy đang thuê / không có trên web không bao giờ bị đụng). Chỉ kiểm → chỉ đếm."""
    code, out = pctl("dondep", *([] if ONLY_CHECK else ["--xoa"]), t=1800)
    m = re.search(r"DONDEP (\{.*\})", out or "")
    try: DON.update(json.loads(m.group(1)) if m else {})
    except Exception: pass
    if not m:
        last = ((out or "").strip().splitlines() or ["?"])[-1]
        if "invalid choice" not in (out or ""): say(f"   ⚠ chưa dọn được máy đã huỷ: {last[:160]}")
        return
    for ln in (out or "").splitlines():
        if ln.startswith(("🗑", "⚠")) or (ln.startswith("✗") and ONLY_CHECK): say("   " + ln.strip()[:200])
    if DON.get("deleted"): say(f"   ✓ đã xoá hẳn {DON['deleted']} máy khách web đã HUỶ còn sót trên máy chủ (máy ảo + dữ liệu) — nhả ổ đĩa")
    elif DON.get("dead") and ONLY_CHECK: say(f"   ⚠ {DON['dead']} máy khách web đã huỷ còn sót trên máy chủ — chạy lệnh A (không --chi-kiem) để xoá")
    if DON.get("lost_live"): say(f"   ⚠ {DON['lost_live']} máy khách ĐANG THUÊ bị mất tên trong giả lập — đã giữ nguyên (xem dòng ✓ đặt lại tên ở trên; còn thì chạy lại lệnh A sau 5 phút)")

def disk_report():
    """17/11f: ổ đĩa của máy chủ còn trống bao nhiêu (ổ chứa C:\\blue và ổ cài giả lập) → [(ổ, GB trống, GB tổng)], dòng cảnh báo nếu sắp đầy."""
    import shutil
    c = conf(); dirs = [B]
    for k in ("MUMU_DIR", "LD_DIR", "MEMU_DIR"):
        if c.get(k): dirs.append(c[k])
    try: dirs.append(open(os.path.join(B, "redroid", "mumu_dir.txt"), encoding="utf-8").read().strip())
    except OSError: pass
    dirs += [r"C:\Program Files\Netease\MuMuPlayer", r"C:\LDPlayer\LDPlayer9", r"D:\LDPlayer\LDPlayer9"]
    seen = {}; out = []; warn = []
    for d in dirs:
        if not d or not os.path.isdir(d): continue
        drv = os.path.splitdrive(os.path.abspath(d))[0].upper() or "/"
        if drv in seen: continue
        try: u = shutil.disk_usage(d)
        except OSError: continue
        seen[drv] = 1; fr, tot = u.free / 2 ** 30, u.total / 2 ** 30; out.append((drv, fr, tot))
        if fr < DISK_MIN_GB or (DISK_MIN_GB > 0 and fr / max(tot, 1) < 0.07): warn.append(f"ổ {drv} sắp ĐẦY: còn {fr:.0f}GB / {tot:.0f}GB — máy khách sẽ lỗi khi hết chỗ: huỷ bớt máy hết hạn, hoặc gửi Claude dòng này")
    return out, warn

def check_phones(c):
    say("5/6 Kiểm từng máy khách (nối adb · Android đã lên · bật sáng màn hình · màn đen)")
    if not os.path.isfile(PHONECTL): say("   - máy chủ này không có phonectl.py — bỏ qua"); return [], {}, []
    if not ONLY_CHECK:
        code, out = pctl("nhanlai", t=300)                  # máy còn trong giả lập mà mất khỏi danh sách, web còn thuê → nhận lại (giữ dữ liệu)
        for ln in out.splitlines():
            if ln.startswith("NHAN_LAI "): say("   ✓ " + ln[9:])
    dondep()                                                # 17/11f: máy khách web đã HUỶ còn sót (kể cả máy mất tên) → xoá hẳn ngay
    code, vl = pctl("vmlist", t=120)
    odd = [q[1].strip() for q in (ln.split(",") for ln in vl.splitlines()) if len(q) > 2 and q[0].strip().isdigit() and q[0].strip() != "0"
           and not q[1].strip().startswith(("cp_", "spare_", "tpl_"))]
    if odd: say(f"   ⚠ máy lạ trong giả lập (tên không phải máy khách): {', '.join(odd[:8])} — máy của khách ĐÃ HUỶ thì lệnh A đã tự xoá ở trên; "
                f"máy còn lại ở đây là máy khách đang thuê bị mất tên (tự đặt lại tên khi nằm đúng ô) hoặc máy không có trên web → ĐỪNG xoá khi chưa hỏi Claude")
    state = {}
    if ONLY_CHECK:                                          # chỉ kiểm: đọc giả lập, không ghi gì
        ph = phones()
        run_by = {q[1].strip(): q[2].strip() == "1" for q in (ln.split(",") for ln in vl.splitlines()) if len(q) > 2 and q[0].strip().isdigit()}
        for p in ph or []:
            nm = str(p.get("name"))
            if nm in run_by: state[nm] = "chạy" if run_by[nm] else ("ngủ" if p.get("hold") and p.get("sleep") else "tắt")
    else:
        code, lst = pctl("list", t=300)                     # đọc lại số máy / cổng thật trong giả lập (phonectl tự sửa cổng lệch)
        ph = phones()
        names = {str(p.get("name")) for p in ph or []}
        for ln in lst.splitlines():
            q = ln.split()
            if len(q) > 2 and q[0] in names and q[-1] in ("chạy", "ngủ", "tắt"): state[q[0]] = q[-1]
    if ph is None: say("   ✗ không đọc được redroid\\phones.json"); return [], {}, ["không đọc được phones.json"]
    if not ph: say("   (máy chủ chưa có máy khách nào)"); return [], {}, []
    ports = {}
    for p in ph: ports.setdefault(str(p.get("port")), []).append(str(p.get("name")))
    dup = {k: v for k, v in ports.items() if len(v) > 1 and k not in ("None", "", "0")}
    probs = []
    for k, v in dup.items(): say(f"   ✗ {len(v)} máy cùng cổng {k}: {', '.join(v)} — gửi Claude dòng này"); probs.append(f"trùng cổng {k}")
    node = c.get("NODE_ID", "")
    rows = sb_rows(c, "cloud_phones?node=eq.%s&status=in.(active,expired)&select=container,port,status,ram,cpu,android,expires_at" % urllib.parse.quote(node)) if node else None
    if rows is not None:
        byn = {str(p.get("name")): p for p in ph}
        ghost = [r["container"] for r in rows if r.get("container") and r["container"] not in byn]
        gact = [r for r in rows if r.get("container") in ghost and r.get("status") == "active"]
        GHOST[:] = gact
        lech = [r["container"] for r in rows if r.get("container") in byn and str(r.get("port")) != str(byn[r["container"]].get("port"))]
        if ghost:
            say(f"   ✗ {len(ghost)} máy \"ma\": web ghi khách đang thuê ở máy chủ này mà máy chủ KHÔNG còn máy (khách mở cứ quay 'Đang mở máy…'): "
                f"{', '.join(ghost[:8])}{' …' if len(ghost) > 8 else ''}")
            if gact:
                say(f"     trong đó {len(gact)} máy còn hạn — tổng {sum(float(r.get('cpu') or 0) for r in gact):g} nhân · {sum(float(r.get('ram') or 0) for r in gact):g}GB"
                    + ("" if REMAKE else " → muốn tạo lại máy MỚI cho khách (giữ cấu hình + hạn, dữ liệu cũ đã mất): chạy lại lệnh này kèm --lam-moi-may-ma"))
            if len(ghost) > len(gact): say(f"     {len(ghost) - len(gact)} máy đã hết hạn → nhận đơn tự ghi huỷ sau 30 phút")
            probs.append(f"{len(ghost)} máy ma (web còn, máy chủ không có)")
        if lech:
            say(f"   ⚠ {len(lech)} máy web ghi cổng khác máy chủ (app vẫn vào đúng, web xem có thể đen): {', '.join(lech[:8])}")
    now = datetime.datetime.now().astimezone()
    def exp_ok(p):
        try: return datetime.datetime.fromisoformat(str(p.get("expires")).replace("Z", "+00:00")) > now
        except Exception: return True
    run_l, sleep_n, held_n, off_l = [], 0, 0, []
    for p in ph:
        nm = str(p.get("name")); stv = state.get(nm, "")
        if p.get("hold"):
            if p.get("sleep"): sleep_n += 1
            else: held_n += 1
            continue
        if not str(p.get("port") or "").isdigit(): say(f"   - {nm}: chưa có cổng (đang tạo?) — bỏ qua"); continue
        if stv == "tắt" and exp_ok(p): off_l.append(p); continue
        if stv == "chạy" or not stv: run_l.append(p)
    res = []
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(check_phone, run_l): res.append(r)
    for r in sorted(res, key=lambda x: x["name"]):
        icon = "✓" if r["st"] == "OK" else "?" if r["st"] == "?" else "✗"
        say(f"   {icon} {r['name']:<16} cổng {r['port']:<6} {r['st']:<13} {r.get('app', '') if r['st'] != 'OK' else ''}{r['note']}")
    for p in off_l: say(f"   ✗ {p['name']:<16} cổng {p['port']:<6} ĐANG TẮT (còn hạn, không phải ngủ) → bật lại")
    say(f"   Máy đang ngủ (khách mở là tự bật): {sleep_n} · tạm dừng / khoá: {held_n}")
    return res, {"off": off_l, "sleep": sleep_n, "held": held_n, "ph": ph}, probs

# ------------------------------------------------------------------ 6. sửa
def busy(nm, cl):
    return re.search(r"phonectl\.py\S*\s+(wake|restart|create|resize|delete|start|waitboot|reconfig|ramfix)\s+" + re.escape(nm) + r"\b", cl) is not None

def fix_phones(res, extra):
    say("6/6 Sửa máy hỏng")
    bad = [r for r in res if r["act"]]
    if not bad and not extra.get("off"): say("   ✓ không có máy nào cần khởi động lại"); return [], []
    if ONLY_CHECK: say(f"   (chỉ kiểm — {len(bad) + len(extra.get('off', []))} máy cần sửa, chạy lại không kèm --chi-kiem để sửa)"); return [], []
    cl = py_cmdlines(); whole = re.search(r"phonectl\.py\S*\s+(bootall|heal)\b", cl)
    jobs = []; slow = []
    for r in bad:
        if busy(r["name"], cl): say(f"   - {r['name']}: đang được bật / sửa — để nó làm xong"); continue
        if r["st"] in ("CHƯA LÊN", "MẤT ADB"):
            slow.append(r); continue
        jobs.append(("ksfix" if r["act"] == "ksfix" else "restart", r["name"], r["s"], r["st"]))
    if slow:                                                  # có thể đang khởi động dở → chờ chung thêm 45 giây
        say(f"   … {len(slow)} máy chưa lên — chờ thêm 45 giây xem có tự lên không")
        t0 = time.time()
        while slow and time.time() - t0 < 45:
            time.sleep(9)
            for r in list(slow):
                if adb_ok(r["s"])[0] and booted(r["s"]): slow.remove(r); say(f"   ✓ {r['name']}: Android vừa lên — không cần khởi động lại")
        jobs += [("ksboot", r["name"], r["s"], r["st"]) for r in slow]
    for p in extra.get("off", []):
        if whole: say(f"   - {p['name']}: bảng đang bật lại máy khách hàng loạt — để bảng làm xong"); continue
        if not busy(str(p["name"]), cl): jobs.append(("start", str(p["name"]), "127.0.0.1:%s" % p["port"], "TẮT"))
    if not jobs: return [], []
    say(f"   Khởi động lại / bật {len(jobs)} máy (mỗi lúc 3 máy, mỗi máy 1–3 phút)…")
    lock = threading.Lock()
    def one(j):
        kind, nm, s, why = j
        if kind == "ksboot":                              # 16/11k2: máy chưa lên → canh sửa sổ khoá trước (máy hỏng sổ khoá khởi động lại bao nhiêu cũng không lên)
            code, out = pctl("ksfix", nm, "--cho", "150", t=1200)
            last = " / ".join(x.strip() for x in out.strip().splitlines()[-2:]) or "(không có kết quả)"
            if "đã sửa 1" in out:
                what = "file hệ thống Android hỏng do máy chủ bị tắt ngang" if "file hệ thống hỏng 1" in out else "sổ khoá Android hỏng"
                with lock: say(f"   ✓ {nm} ({why}) → {what}, đã sửa (giữ dữ liệu khách): {last[:160]}")
                return j, code
            if adb_ok(s)[0] and booted(s):
                with lock: say(f"   ✓ {nm} ({why}) → Android vừa lên — không cần khởi động lại")
                return j, 0
            if whole:
                with lock: say(f"   - {nm} ({why}) → sổ khoá không hỏng ({last[:90]}); bảng đang bật lại máy hàng loạt — để bảng làm xong")
                return None, code
            kind = "restart"
        code, out = pctl(*(["restart", nm, "--force"] if kind == "restart" else ["ksfix", nm, "--cho", "150"] if kind == "ksfix" else ["start", nm]), t=1200)
        last = " / ".join(x.strip() for x in out.strip().splitlines()[-2:]) or "(không có kết quả)"
        with lock: say(f"   {'✓' if code == 0 else '✗'} {nm} ({why}) → {'ép khởi động lại' if kind == 'restart' else 'sửa sổ khoá' if kind == 'ksfix' else 'bật lại'}: {last[:160]}")
        return j, code
    done = []
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        for j, code in ex.map(one, jobs):
            if j is not None: done.append(j)
    say("   Chờ các máy vừa sửa lên (tối đa 5 phút)…")
    left = list(done); t0 = time.time(); final = []
    while left and time.time() - t0 < 300:
        time.sleep(10)
        for j in list(left):
            if adb_ok(j[2])[0] and booted(j[2]):
                left.remove(j); time.sleep(6)
                adb("-s", j[2], "shell", "input keyevent 224; wm dismiss-keyguard", t=10); time.sleep(2)
                b = black(j[2]); pk = focus(j[2])
                if b and is_home(pk):
                    say(f"   ✗ {j[1]}: Android đã lên nhưng VẪN ĐEN — gửi Claude dòng này"); final.append((j[1], "vẫn đen"))
                else:
                    say(f"   ✓ {j[1]}: Android đã lên, có hình — khách vào được"); final.append((j[1], "ok"))
    kham = kham_may([j[1] for j in left]) if left else {}      # 17/11g: vì sao máy vẫn không lên (chỉ đọc)
    for j in left:
        if REMAKE_BROKEN and str(j[1]).startswith("cp_"):
            say(f"   … {j[1]}: ép khởi động lại vẫn không lên → máy hỏng: xoá hẳn + tạo lại máy mới (giữ cấu hình + hạn, mất dữ liệu cũ)")
            code, out = pctl("delete", j[1], t=600)
            gone = "Đã xoá" in out or "không còn trong" in out
            if gone:
                code, out = run2([sys.executable, os.path.join(B, "run.py"), "remake.py", "one", j[1]], 1800)
                okm = "ĐÃ LÀM MỚI" in out and "1/1" in out
                say(f"   {'✓' if okm else '✗'} {j[1]}: " + ("đã tạo lại máy mới — khách vào được" if okm else "tạo lại CHƯA được — gửi Claude dòng này: "
                    + " / ".join(x.strip() for x in out.strip().splitlines()[-2:])[:160]))
                final.append((j[1], "ok" if okm else "tạo lại lỗi")); continue
            say(f"   ✗ {j[1]}: chưa xoá được máy hỏng: {' / '.join(x.strip() for x in out.strip().splitlines()[-2:])[:160]}")
        k = kham.get(j[1]) or ("", "")
        say(f"   ✗ {j[1]}: VẪN CHƯA LÊN sau 5 phút" + (f" — vì sao: {k[1][:230]}" if k[1] else " — chưa khám được vì sao")
            + " · KHÔNG xoá máy (dữ liệu khách còn trong ổ máy)")
        final.append((j[1], "chưa lên" + (f" [{k[0]}]" if k[0] else "")))
    return done, final

def mute_host(c):
    """17/11h: tắt tiếng loa Windows của máy chủ (`phonectl tattieng`). --chi-kiem, MAY_CHINH=1, EMU=none hoặc HOST_MUTE=0 → không đụng. Trả câu cho TÓM TẮT ('' = không có)."""
    if ONLY_CHECK or may_chinh(c) or emu_none(c) or str(c.get("HOST_MUTE", "1")).strip() == "0": return ""
    code, out = pctl("tattieng", t=150)
    m = re.search(r"TATTIENG (\S+) — (.*)", out)
    if not m: return ""                                      # phonectl cũ chưa có lệnh này
    say("   🔇 " + m.group(2).strip()[:200])
    return m.group(2).strip()[:120] if m.group(1) in ("done", "already") else ""

def kham_may(names):
    """17/11g: `phonectl khammay TÊN…` (chỉ đọc) cho các máy sửa rồi vẫn không lên → in chi tiết + trả {tên: (mã, câu kết luận)}."""
    names = [str(n) for n in names][:12]
    if not names: return {}
    say(f"   --- khám {len(names)} máy chưa lên (chỉ đọc, ~15 giây / máy) ---")
    code, out = pctl("khammay", *names, t=120 + 60 * len(names))
    res = {}
    for ln in out.splitlines():
        m = re.match(r"KHAMMAY (\S+): \[([A-Z]+)\] (.*)", ln.strip())
        if m: res[m.group(1)] = (m.group(2), m.group(3).strip()); continue
        if ln.startswith(("---", "   ")) and ln.strip() and "Traceback" not in ln: say("   " + ln.rstrip()[:230])
    if not res and "KHAMMAY" not in out:
        say("   ? phonectl chưa có lệnh khammay (bản cũ) — bỏ qua")
    return res

# ------------------------------------------------------------------ báo cáo thêm
def power_report():
    """17/11g: 3 ngày qua Windows bị TẮT NGANG mấy lần (sự kiện Kernel-Power 41: mất điện / bấm reset / treo cứng / sập)? Mỗi lần tắt ngang
       lúc máy khách đang chạy có thể làm hỏng file của Android trong máy đó. Chỉ ĐỌC nhật ký Windows. Trả [dòng cho phần TÓM TẮT]."""
    out = os.environ.get("CB_TEST_POWER")
    if out is None:
        if not _WIN: return []
        out = ps("$ErrorActionPreference='SilentlyContinue'; Get-WinEvent -FilterHashtable @{LogName='System';Id=41;ProviderName='Microsoft-Windows-Kernel-Power';"
                 "StartTime=(Get-Date).AddDays(-3)} | ForEach-Object { $d=@{}; ([xml]$_.ToXml()).Event.EventData.Data | ForEach-Object { $d[$_.Name]=$_.'#text' }; "
                 "'KP41|{0:dd}/{0:MM} {0:HH}:{0:mm}|{1}|{2}' -f $_.TimeCreated, $d['BugcheckCode'], $d['PowerButtonTimestamp'] }", 60)
    ev = [x.strip().split("|") for x in (out or "").splitlines() if x.strip().startswith("KP41|")]
    ev = [e for e in ev if len(e) >= 4]
    if not ev: return []
    crash = sum(1 for e in ev if e[2].strip() not in ("", "0"))
    how = ("Windows tự SẬP (màn hình xanh) " + str(crash) + " lần" if crash == len(ev) else
           "mất điện / bấm nút reset / treo cứng" if not crash else f"{crash} lần Windows tự sập, còn lại mất điện / bấm reset / treo cứng")
    say(f"--- máy chủ bị TẮT NGANG {len(ev)} lần trong 3 ngày qua (nhật ký Windows, Kernel-Power 41) ---")
    say("   lúc: " + " · ".join(e[1] for e in ev[:8]) + (" …" if len(ev) > 8 else ""))
    say(f"   kiểu: {how}. Mỗi lần tắt ngang lúc máy khách đang chạy có thể làm HỎNG FILE Android của máy đó (bản 17/11g tự sửa loại hay gặp).")
    return [f"3 ngày qua máy chủ bị TẮT NGANG {len(ev)} lần (gần nhất {ev[0][1]}; {how}) — đây là gốc làm máy khách hỏng. Cần khởi động lại máy chủ thì "
            "bấm nút trên web / chạy `python phonectl.py rebootserver`; ĐỪNG bấm reset, đừng tắt nguồn, đừng bấm \"Restart now\" của MuMu"]

def wake_report():
    """17/11h: khách mở máy đang NGỦ / TẮT hôm nay + hôm qua lên trong bao lâu, mấy lần lỗi, vì sao (dòng ☀ và 🩺 trong logs\\phat-hinh.log).
       Nhật ký chỉ ghi giờ (không ghi ngày) → đếm ngày bằng chỗ giờ nhảy lùi hơn 1 tiếng (qua nửa đêm). Chỉ ĐỌC."""
    okt, bad, why = [], [], {}; day = 0; prev = None
    for x in tail(os.path.join(LOGS, "phat-hinh.log"), 3000000):
        m = re.match(r"(\d\d):(\d\d):(\d\d) ", x)
        if m:
            t = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
            if prev is None or 0 <= t - prev <= 82800: prev = t        # giờ đi tới bình thường
            elif t < prev - 3600: day += 1; prev = t                   # giờ nhảy lùi hơn 1 tiếng = qua nửa đêm, sang ngày mới
            # còn lại: dòng ghi lệch thứ tự quanh nửa đêm (lùi dưới 1 tiếng / vọt tới hơn 23 tiếng) → không tính
        m = re.search(r"☀ (\S+): Android đã lên sau (\d+) giây", x)
        if m: okt.append((day, int(m.group(2)))); continue
        m = re.search(r"☀ (\S+): LỖI — (.*?) \((\d+) giây\)\s*$", x)
        if m: bad.append((day, x[:8], m.group(1), m.group(2)[:110], int(m.group(3)))); continue
        m = re.search(r"🩺 KHAMMAY (\S+): \[([A-Z]+)\] (.*)", x)
        if m: why[m.group(1)] = (m.group(2), m.group(3).strip()[:170])
    old = sum(1 for q in bad if day - q[0] > 1)
    okt = sorted(sec for d, sec in okt if day - d <= 1); bad = [q for q in bad if day - q[0] <= 1]
    cu = f" · {old} lần lỗi cũ hơn trong nhật ký (bỏ qua)" if old else ""
    if not okt and not bad:
        if old: say(f"--- khách mở máy đang ngủ / tắt: hôm nay + hôm qua không có lần nào{cu} ---")
        return
    say(f"--- khách mở máy đang ngủ / tắt HÔM NAY + HÔM QUA: {len(okt)} lần lên được · {len(bad)} lần LỖI{cu} (logs\\phat-hinh.log) ---")
    if okt:
        slow = sum(1 for t in okt if t > 150)
        say(f"   lên được: thường {okt[len(okt) // 2]} giây · lâu nhất {okt[-1]} giây" + (f" · {slow} lần quá 150 giây (máy chủ bận / máy phải tự sửa)" if slow else ""))
    seen = set()
    for d, t, nm, msg, sec in bad[::-1]:
        if nm in seen or len(seen) >= 6: continue
        seen.add(nm)
        say(f"   ✗ {'hôm nay' if d == day else 'hôm qua'} {t} {nm}: {msg} ({sec} giây)" + (f" → khám: [{why[nm][0]}] {why[nm][1]}" if nm in why else ""))

def recent_report(c, res):
    node = c.get("NODE_ID", "")
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = sb_rows(c, "cloud_phones?node=eq.%s&created_at=gte.%s&select=container,status,android,replaces&order=created_at.desc&limit=60"
                   % (urllib.parse.quote(node), since)) if node else None
    if rows is None: return
    by = {r["name"]: r for r in res}
    new = [r for r in rows if r.get("container")]
    if not new: return
    sw = [r for r in new if r.get("replaces")]
    badn = [r for r in new if by.get(r["container"]) and by[r["container"]]["st"] not in ("OK", "?")]
    say(f"--- máy tạo 3 ngày qua trên máy chủ này: {len(new)} (đổi Android: {len(sw)}) · lỗi lúc kiểm: {len(badn)} ---")
    for r in badn[:20]:
        k = by[r["container"]]
        say(f"   {r['container']:<16} Android {r.get('android') or '?':<3} {'ĐỔI ANDROID · ' if r.get('replaces') else ''}{k['st']}")

def switch_report(c):
    """15/11: máy mới ĐỔI ANDROID đang "Lỗi" mà máy chủ này là nơi tạo lỗi lần cuối (3 ngày qua) → khách đang KHÔNG có máy.
       Chỉ ĐỌC + nhắc admin bấm 🔁 Tạo lại trên web (hạn dùng của khách vẫn giữ). Trả [dòng cho phần TÓM TẮT]."""
    node = c.get("NODE_ID", "")
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = sb_rows(c, "cloud_phones?node=eq.%s&status=eq.error&replaces=not.is.null&updated_at=gte.%s&select=name,android,error,updated_at"
                      "&order=updated_at.desc&limit=30" % (urllib.parse.quote(node), since)) if node else None
    if not rows: return []
    say(f"--- {len(rows)} máy ĐỔI ANDROID đang LỖI (tạo lỗi lần cuối ở máy chủ này) — khách đang không có máy ---")
    for r in rows[:10]:
        say(f"   {str(r.get('name') or '?')[:24]:<24} Android {str(r.get('android') or '?'):<3} {str(r.get('error') or '')[:110]}")
    say("   → web Quản trị › 📱 ĐT đám mây › Công cụ › 🧹 Máy đổi Android › 🔁 Tạo lại (hạn dùng của khách vẫn giữ)")
    return [f"{len(rows)} máy đổi Android đang lỗi — vào web bấm 🔁 Tạo lại (Công cụ › 🧹 Máy đổi Android)"]

def web_report():
    """15/11: khách WEB / iPhone gần đây đi đường nào, có ra hình không — chỉ ĐỌC logs\\phat-hinh.log:
       ▶ tên ← mã (đường, web) … ■ tên đóng (gửi N khung, bỏ M…) · S giây · lý do. Không in gì về khách ngoài 2 dòng nhật ký đó."""
    L = tail(os.path.join(LOGS, "phat-hinh.log"), 3000000)
    live, done = {}, []
    for x in L:
        m = re.search(r"▶ (\S+) ← \S+ \((\w+), (\w+)\)", x)
        if m:
            if m.group(3) == "web": live[m.group(1)] = (m.group(2), x[:8])
            else: live.pop(m.group(1), None)
            continue
        m = re.search(r"■ (\S+) đóng \(gửi (\d+) khung[^)]*\) · (\d+) giây(?: · (.*))?", x)
        if m and m.group(1) in live:
            k, t = live.pop(m.group(1)); done.append((k, int(m.group(2)), int(m.group(3)), (m.group(4) or "").strip(), t))
    wd = [x for x in L if "đường thẳng web" in x]
    if not done and not live and not wd: return
    nm = {"wsd": "thẳng", "ws": "Cloudflare", "direct": "thẳng (app)"}
    say(f"--- khách WEB / iPhone gần đây: {len(done)} phiên đã đóng · {len(live)} đang xem (logs\\phat-hinh.log) ---")
    if done:
        by = {}
        for k, *_ in done: by[k] = by.get(k, 0) + 1
        zero = sum(1 for _, n, *_ in done if n == 0); short = sum(1 for _, n, sec, *_ in done if n > 0 and sec < 8)
        say("   đường: " + " · ".join(f"{nm.get(k, k)} {n}" for k, n in sorted(by.items(), key=lambda kv: -kv[1]))
            + f" · không gửi được khung nào: {zero} · thoát dưới 8 giây: {short}")
        for k, n, sec, why, t in done[-6:]:
            say(f"   {t} {nm.get(k, k):<10} gửi {n} khung · {sec} giây" + (f" · {why[:70]}" if why else ""))
    else:
        say("   chưa có phiên web nào đóng trong nhật ký (khách iPhone không vào tới máy chủ, hoặc chưa ai dùng web)")
    if wd: say("   " + wd[-1].strip()[:170])

def ks_report():
    """16/11k2: các lần phonectl tự sửa sổ khoá Android hỏng (24 giờ qua). Nhiều máy bị ngay lúc vừa bật → máy mẫu có thể đang hỏng."""
    rows = []
    for x in tail(os.path.join(B, "redroid", "ks_events.log"), 60000):
        q = x.rstrip("\n").split("\t")
        try:
            if len(q) >= 3 and 0 <= (datetime.datetime.fromtimestamp(time.time()) - datetime.datetime.strptime(q[0], "%Y-%m-%d %H:%M:%S")).total_seconds() < 86400:
                rows.append(q)
        except (ValueError, OverflowError, OSError): pass
    if not rows: return []
    nf = sum(1 for q in rows if "file hệ thống hỏng" in q[2])
    say(f"--- Android hỏng file đã tự sửa 24 giờ qua: {len(rows)} lần — sổ khoá {len(rows) - nf} · file hệ thống {nf} (redroid\\ks_events.log) ---")
    for q in rows[-5:]: say(f"   {q[0][5:16]}  {q[1]:<16} {q[2]}")
    if nf: say("   (file hệ thống hỏng = máy chủ bị TẮT NGANG lúc máy đó đang chạy; đã đổi tên file hỏng, Android tự tạo lại, dữ liệu khách giữ nguyên)")
    new = len({q[1] for q in rows if "vừa bật" in q[2]})
    if new >= 3:
        say(f"   ⚠ {new} máy bị ngay lúc vừa bật → MÁY MẪU (tpl_a12 / tpl_a15) có thể đang hỏng: xoá máy mẫu trong MuMu, tạo máy mẫu mới (không bật), rồi chạy lại lệnh")
        return [f"{new} máy mới bị hỏng sổ khoá ngay lúc bật — nên làm lại máy mẫu"]
    return []

def log_report():
    try: ev = json.load(open(os.path.join(B, "redroid", "tusua.json"), encoding="utf-8")).get("events", [])
    except Exception: ev = []
    if ev:
        say("--- tự sửa gần nhất (redroid\\tusua.json) ---")
        for e in ev[-5:]: say("   " + time.strftime("%d/%m %H:%M", time.localtime(int(e.get("t", 0)))) + "  " + str(e.get("what", ""))[:150])
    T = [x for x in tail(os.path.join(LOGS, "bang-tu-sua.log"), 400000) if any(k in x for k in ("XOA", "KHOI_DONG_LAI", "NHAN_LAI", "GIU_LAI", "làm mới", "tạo lại"))]
    if T:
        say("--- bảng CloudBlue tự sửa gần nhất (logs\\bang-tu-sua.log) ---")
        for x in T[-5:]: say("   " + x[:170])
    L = tail(os.path.join(LOGS, "phat-hinh.log"))
    ks = ("lỗi bật hình", "ĐEN", "hình đen", "không ra khung", "ngừng ra hình", "lỗi quay", "không xuất được hình", "Traceback",
          "adb không thấy máy", "bật lại hình lỗi", "LỖI —")
    er = [x for x in L if any(k in x for k in ks)]
    if er:
        say(f"--- lỗi phát hình gần nhất ({len(er)} dòng trong nhật ký) ---")
        for x in er[-5:]: say("   " + x[:170])

def disk_line():
    """19/11a: 1 dòng TÓM TẮT về bộ nhớ máy khách — chỉ máy chủ MuMu có phonectl 19/11a trở lên; khác → ''."""
    try:
        cc = conf(); pc = open(PHONECTL, "rb").read()
        m = re.search(rb'PCTL_SUB = "(\d+)/(\d+)([a-z]?)"', pc)
        if not m or (int(m.group(2)), int(m.group(1)), m.group(3)) < (11, 19, b"a"): return ""
        if (cc.get("EMU") or "").strip().lower() != "mumu": return ""
        if str(cc.get("DISK_FIX", "1")).strip() == "0": return "bộ nhớ máy khách: ĐANG TẮT (DISK_FIX=0) — máy mới giữ cỡ ổ của máy mẫu, khách không mua thêm được"
        tiers = (cc.get("DISK_TIERS") or "0:8,4:13,8:16").strip()
        return (f"máy khách MỚI tự có bộ nhớ theo RAM (RAM:GB {tiers}; web chạy SQL v40 thì theo web) · khách mua thêm → nới ngay"
                " · máy cũ để nguyên — xem: python phonectl.py bonho")
    except Exception: return ""

# ------------------------------------------------------------------ 3b. 27/11j: TỐI ƯU WINDOWS NHƯ MÁY CÀI TỪ ISO
# Giống bước 8 của winpc/maychu/may-chu-iso.ps1 (Optimize-Windows + phần "không ngủ" của Register-Panel). Làm lại MỖI LẦN chạy, đủ rồi thì không đổi gì:
#   · chế độ điện: CPU tối thiểu 100% (Ultimate / High performance) — dò theo thông số CPU của chế độ đang dùng, không theo tên (Windows tiếng Việt đặt tên khác)
#   · không ngủ / ngủ đông / tắt màn hình khi cắm điện + tắt hẳn ngủ đông
#   · Windows Defender bỏ qua C:\blue + thư mục giả lập (gồm cả ổ máy ảo của khách: vms) + chương trình giả lập / adb / node (danh sách của ISO + đủ bộ
#     của giả lập máy này có). Nút "Tối ưu Windows" cũ (bảng + web) chỉ biết MEmu → máy MuMu / LD cài tay bị Defender quét mỗi lần máy ảo đọc / ghi ổ
#   · tắt Xbox Game DVR
#   · thêm (ISO không có, chống giật / chống mất máy): Windows Update không chia sẻ bản cập nhật lên mạng (Delivery Optimization chỉ tải — giữ băng thông
#     tải lên cho hình) + không tự khởi động lại khi có người đăng nhập (máy chủ luôn tự đăng nhập)
EMU_DIRS = {"mumu": [r"C:\Program Files\Netease\MuMuPlayer-12.0", r"D:\Program Files\Netease\MuMuPlayer-12.0", r"C:\Program Files\Netease\MuMu Player 12",
                     r"D:\Program Files\Netease\MuMu Player 12", r"C:\Program Files\Netease\MuMuPlayer", r"D:\Program Files\Netease\MuMuPlayer",
                     r"C:\Program Files\MuMuPlayerGlobal-12.0", r"D:\Program Files\MuMuPlayerGlobal-12.0", r"C:\Program Files\Netease\MuMuPlayerGlobal-12.0",
                     r"C:\Program Files\Netease\MuMu", r"D:\Program Files\Netease\MuMu"],
            "ld": [r"C:\LDPlayer\LDPlayer9", r"D:\LDPlayer\LDPlayer9", r"C:\Program Files\LDPlayer\LDPlayer9", r"C:\leidian\LDPlayer9", r"D:\leidian\LDPlayer9"],
            "memu": [r"C:\Program Files\Microvirt\MEmu", r"D:\Program Files\Microvirt\MEmu", r"C:\Microvirt\MEmu", r"D:\Microvirt\MEmu",
                     r"C:\Program Files (x86)\Microvirt\MEmu"]}
EMU_CONF = {"mumu": "MUMU_DIR", "ld": "LD_DIR", "memu": "MEMU_DIR"}
EMU_MARK = {"mumu": (r"nx_main\mumu-cli.exe", r"nx_main\MuMuManager.exe", r"shell\MuMuManager.exe", "MuMuManager.exe", "mumu-cli.exe"),
            "ld": ("ldconsole.exe",), "memu": ("memuc.exe",)}
EMU_MAIN = {"mumu": (r"shell\MuMuPlayer.exe", r"nx_main\MuMuNxMain.exe", r"nx_main\MuMuPlayer.exe", "MuMuPlayer.exe", r"shell\MuMuManager.exe",
                     r"nx_main\MuMuManager.exe", "MuMuManager.exe"),
            "ld": ("dnplayer.exe", "ldconsole.exe"), "memu": ("MEmu.exe", "memuc.exe")}
EMU_VN = {"mumu": "MuMu", "ld": "LDPlayer 9", "memu": "MEmu"}
ISO_PROCS = ("adb.exe", "node.exe", "MuMuVMMHeadless.exe", "MuMuNxDevice.exe", "dnplayer.exe", "Ld9BoxHeadless.exe")      # y hệt Optimize-Windows của ISO
EMU_PROCS = {"mumu": ("MuMuVMMHeadless.exe", "MuMuNxDevice.exe", "MuMuNxMain.exe", "MuMuVMMSVC.exe", "MuMuPlayer.exe", "MuMuMultiPlayer.exe"),
             "ld": ("dnplayer.exe", "Ld9BoxHeadless.exe", "LdBoxHeadless.exe", "dnmultiplayer.exe"),
             "memu": ("MEmuHeadless.exe", "MEmu.exe", "MEmuConsole.exe", "memuc.exe")}
CLOCK_TOOLS = {"msiafterburner.exe": "MSI Afterburner", "nvidiainspector.exe": "NVIDIA Inspector", "nvidiaprofileinspector.exe": "NVIDIA Profile Inspector",
               "precisionx_x64.exe": "EVGA Precision", "gputweak.exe": "ASUS GPU Tweak", "gputweakii.exe": "ASUS GPU Tweak", "thundermaster.exe": "Thunder Master",
               "xtremetuner.exe": "Xtreme Tuner", "rtss.exe": "RivaTuner"}     # phần mềm chỉnh xung / điện card — có thể giữ card ở xung thấp
EMU_PROC_PS = ("Get-CimInstance Win32_Process | Where-Object { $_.Name -match '^(MuMu|Ld9Box|LdBox|dnplayer|dnmulti|MEmu|memuc|MSIAfterburner|nvidiaInspector|"
               "nvidiaProfileInspector|PrecisionX|GPUTweak|ThunderMaster|XtremeTuner|RTSS)' } | ForEach-Object { if ($_.ExecutablePath) { $_.ExecutablePath } "
               "else { $_.Name } } | Sort-Object -Unique")
HW = {"procs": None}                              # đọc 1 lần cho bước 3b + 3c

def exe_name(p):
    """Tên chương trình (chữ thường) từ đường dẫn Windows: C:\\x\\MSIAfterburner.exe → msiafterburner.exe."""
    return re.split(r"[\\/]", str(p or ""))[-1].strip().lower()

def emu_kind(d):
    """Loại giả lập cài ở thư mục d: 'mumu' / 'ld' / 'memu' — không phải chỗ cài giả lập → ''."""
    try:
        if not d or not os.path.isdir(d): return ""
        for k, marks in EMU_MARK.items():
            if any(os.path.isfile(os.path.join(d, m)) for m in marks): return k
    except (OSError, ValueError): pass
    return ""

def emu_procs():
    """Đường dẫn các chương trình giả lập / chỉnh xung card ĐANG CHẠY (biết giả lập cài ở đâu + có phần mềm hãm card không)."""
    if emu_none(): return []
    if HW["procs"] is None:
        HW["procs"] = [ln.strip() for ln in ps(EMU_PROC_PS, 60).splitlines() if ln.strip()]
    return HW["procs"]

def emu_roots(c, running=()):
    """[(loại, thư mục cài)] giả lập trên máy: cloudphone.conf → chỗ phonectl dò được lần trước → giả lập đang chạy → chỗ cài mặc định."""
    if emu_none(c): return []
    cands = [c.get(v, "") for v in EMU_CONF.values()]
    try: cands.append(open(os.path.join(B, "redroid", "mumu_dir.txt"), encoding="utf-8").read().strip())
    except (OSError, ValueError): pass
    for p in running or ():
        d = os.path.dirname(p) if re.match(r"^[A-Za-z]:\\", p or "") else ""
        for _ in range(5):                        # ...\MuMuPlayer\nx_device\12.0\shell\MuMuVMMHeadless.exe → ...\MuMuPlayer
            if len(d) <= 3: break
            if emu_kind(d): cands.append(d); break
            d = os.path.dirname(d)
    for ds in EMU_DIRS.values(): cands += ds
    seen, res = set(), []
    for d in cands:
        d = (d or "").strip().strip('"').rstrip("\\/")
        k = emu_kind(d) if d else ""
        if not k: continue
        if k == "mumu" and exe_name(d) in ("nx_main", "shell") and emu_kind(os.path.dirname(d)) == "mumu": d = os.path.dirname(d)   # 27/11l: ...\MuMuPlayer\nx_main → ...\MuMuPlayer
        key = os.path.normcase(os.path.abspath(d))
        if key in seen: continue
        seen.add(key); res.append((k, os.path.abspath(d)))
    return res

def ps_q(s):
    """Chuỗi PowerShell trong dấu nháy đơn."""
    return "'" + str(s).replace("'", "''") + "'"

ISO_TUNE_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$APPLY = __APPLY__
$P = @(__PATHS__)
$X = @(__PROCS__)
$rx = '([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})'
function AcVal([string]$sch, [string]$sub, [string]$set) {
  $o = (& powercfg.exe /query $sch $sub $set 2>$null | Out-String)
  $m = [regex]::Matches($o, '0x([0-9a-fA-F]+)')
  if ($m.Count -ge 2) { return [Convert]::ToInt64($m[$m.Count - 2].Groups[1].Value, 16) }
  return -1
}
function PlanName {
  $a = (& powercfg.exe /getactivescheme 2>$null | Out-String).Trim()
  if ($a -match '\(([^)]*)\)\s*\*?\s*$') { return $Matches[1].Trim() }
  return '?'
}
'PLAN=' + (PlanName)
$mn = AcVal 'SCHEME_CURRENT' 'SUB_PROCESSOR' 'PROCTHROTTLEMIN'
'PLAN_MIN=' + $mn
if ($APPLY -and ($mn -ge 0) -and ($mn -lt 100)) {
  $pick = ''
  foreach ($ln in @(& powercfg.exe -list 2>$null)) {
    if (("" + $ln) -match $rx) { $g = $Matches[1]; if ((AcVal $g 'SUB_PROCESSOR' 'PROCTHROTTLEMIN') -eq 100) { $pick = $g; break } }
  }
  if (-not $pick) {
    $d = (& powercfg.exe -duplicatescheme e9a42b02-d5df-448d-aa00-03f14749eb61 2>$null | Out-String)
    if ($d -match $rx) { $pick = $Matches[1] }
  }
  if ($pick) { & powercfg.exe -setactive $pick 2>$null | Out-Null } else { & powercfg.exe -setactive SCHEME_MIN 2>$null | Out-Null }
  'PLAN_SET=' + (PlanName)
  'PLAN_MIN2=' + (AcVal 'SCHEME_CURRENT' 'SUB_PROCESSOR' 'PROCTHROTTLEMIN')
}
$sb = AcVal 'SCHEME_CURRENT' 'SUB_SLEEP' 'STANDBYIDLE'
$hb = AcVal 'SCHEME_CURRENT' 'SUB_SLEEP' 'HIBERNATEIDLE'
$vb = AcVal 'SCHEME_CURRENT' 'SUB_VIDEO' 'VIDEOIDLE'
'SLEEP=' + $sb + ',' + $hb + ',' + $vb
if (($sb -gt 0) -or ($hb -gt 0) -or ($vb -gt 0)) {
  if ($APPLY) {
    & powercfg.exe /change standby-timeout-ac 0 2>$null | Out-Null
    & powercfg.exe /change hibernate-timeout-ac 0 2>$null | Out-Null
    & powercfg.exe /change monitor-timeout-ac 0 2>$null | Out-Null
    'SLEEP_SET=' + (AcVal 'SCHEME_CURRENT' 'SUB_SLEEP' 'STANDBYIDLE') + ',' + (AcVal 'SCHEME_CURRENT' 'SUB_SLEEP' 'HIBERNATEIDLE') + ',' + (AcVal 'SCHEME_CURRENT' 'SUB_VIDEO' 'VIDEOIDLE')
  } else { 'SLEEP_MISS=1' }
}
$he = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power' -Name HibernateEnabled -ErrorAction SilentlyContinue).HibernateEnabled
if ($he -eq 1) { if ($APPLY) { & powercfg.exe /hibernate off 2>$null | Out-Null; 'HIB_SET=1' } else { 'HIB_MISS=1' } }
$mp = $null
try { $mp = Get-MpPreference -ErrorAction Stop } catch {}
if (-not $mp) { 'DEF=none' } else {
  'DEF=ok'
  try { 'DEF_RT=' + [int][bool](Get-MpComputerStatus -ErrorAction Stop).RealTimeProtectionEnabled } catch {}
  $hp = @(@($mp.ExclusionPath) | Where-Object { $_ } | ForEach-Object { ("" + $_).TrimEnd('\').ToLower() })
  $hx = @(@($mp.ExclusionProcess) | Where-Object { $_ } | ForEach-Object { ("" + $_).ToLower() })
  $np = @($P | Where-Object { $hp -notcontains ("" + $_).TrimEnd('\').ToLower() })
  $nx = @($X | Where-Object { $hx -notcontains ("" + $_).ToLower() })
  'DEF_HAVE=' + ($P.Count - $np.Count) + '/' + $P.Count + ',' + ($X.Count - $nx.Count) + '/' + $X.Count
  foreach ($d in $np) {
    if ($APPLY) { try { Add-MpPreference -ExclusionPath $d -ErrorAction Stop; 'DEF_ADDP=' + $d } catch { 'DEF_ERR=' + $_.Exception.Message } } else { 'DEF_MISSP=' + $d }
  }
  foreach ($x in $nx) {
    if ($APPLY) { try { Add-MpPreference -ExclusionProcess $x -ErrorAction Stop; 'DEF_ADDX=' + $x } catch { 'DEF_ERR=' + $_.Exception.Message } } else { 'DEF_MISSX=' + $x }
  }
}
try {
  foreach ($a in @(Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct -ErrorAction Stop)) {
    $n = "" + $a.displayName
    if ($n -and ($n -notmatch 'Defender')) { 'AV=' + $n }
  }
} catch {}
$v1 = (Get-ItemProperty 'HKCU:\System\GameConfigStore' -Name GameDVR_Enabled -ErrorAction SilentlyContinue).GameDVR_Enabled
$v2 = (Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\GameDVR' -Name AllowGameDVR -ErrorAction SilentlyContinue).AllowGameDVR
if (($v1 -ne 0) -or ($v2 -ne 0)) {
  if ($APPLY) {
    & reg.exe add HKCU\System\GameConfigStore /v GameDVR_Enabled /t REG_DWORD /d 0 /f 2>$null | Out-Null
    & reg.exe add HKLM\SOFTWARE\Policies\Microsoft\Windows\GameDVR /v AllowGameDVR /t REG_DWORD /d 0 /f 2>$null | Out-Null
    'DVR_SET=1'
  } else { 'DVR_MISS=1' }
}
$do = (Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization' -Name DODownloadMode -ErrorAction SilentlyContinue).DODownloadMode
if ($do -ne 0) {
  if ($APPLY) { & reg.exe add HKLM\SOFTWARE\Policies\Microsoft\Windows\DeliveryOptimization /v DODownloadMode /t REG_DWORD /d 0 /f 2>$null | Out-Null; 'DO_SET=1' } else { 'DO_MISS=1' }
}
$ar = (Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -Name NoAutoRebootWithLoggedOnUsers -ErrorAction SilentlyContinue).NoAutoRebootWithLoggedOnUsers
if ($ar -ne 1) {
  if ($APPLY) { & reg.exe add HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU /v NoAutoRebootWithLoggedOnUsers /t REG_DWORD /d 1 /f 2>$null | Out-Null; 'AUR_SET=1' } else { 'AUR_MISS=1' }
}
# 10/12g: anti-lag - PowerThrottling, core parking, MMCSS, background services
$pth = $null
try { $pth = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling' -Name PowerThrottlingOff -ErrorAction SilentlyContinue).PowerThrottlingOff } catch {}
if ($pth -ne 1) {
  if ($APPLY) { try { & reg.exe add HKLM\SYSTEM\CurrentControlSet\Control\Power\PowerThrottling /v PowerThrottlingOff /t REG_DWORD /d 1 /f 2>$null | Out-Null } catch {}; 'PTH_SET=1' } else { 'PTH_MISS=1' }
}
$pk = -1
try {
  foreach ($qa in @('/qh', '/query')) {
    $po = (& powercfg.exe $qa SCHEME_CURRENT 54533251-82be-4824-96c1-47b60b740d00 0cc5b647-c1df-4637-891a-dec35c318583 2>$null | Out-String)
    if ($po -match 'Current AC Power Setting Index:\s*0x([0-9a-fA-F]+)') { $pk = [Convert]::ToInt64($Matches[1], 16); break }
  }
} catch {}
if ($pk -ne 100) {
  if ($APPLY) {
    try {
      & powercfg.exe /setacvalueindex SCHEME_CURRENT 54533251-82be-4824-96c1-47b60b740d00 0cc5b647-c1df-4637-891a-dec35c318583 100 2>$null | Out-Null
      & powercfg.exe /setactive SCHEME_CURRENT 2>$null | Out-Null
    } catch {}
    'PARK_SET=1'
  } else { 'PARK_MISS=1' }
}
$mm = $null
try { $mm = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile' -ErrorAction SilentlyContinue } catch {}
$sr = if ($mm) { $mm.SystemResponsiveness } else { $null }
$nt = if ($mm) { $mm.NetworkThrottlingIndex } else { $null }
$srOk = $false
$ntOk = $false
try { if ($null -ne $sr) { $srOk = ([int64]$sr -eq 10) } } catch {}
try { if ($null -ne $nt) { $ntv = [int64]$nt; $ntOk = ($ntv -eq -1) -or ($ntv -eq 4294967295) } } catch {}
if ((-not $srOk) -or (-not $ntOk)) {
  if ($APPLY) {
    try {
      & reg.exe add 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile' /v SystemResponsiveness /t REG_DWORD /d 10 /f 2>$null | Out-Null
      & reg.exe add 'HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile' /v NetworkThrottlingIndex /t REG_DWORD /d 0xffffffff /f 2>$null | Out-Null
    } catch {}
    'MMC_SET=1'
  } else { 'MMC_MISS=1' }
}
$svcs = @()
foreach ($sn in @('SysMain','WSearch','DiagTrack')) {
  try {
    $sv = Get-Service -Name $sn -ErrorAction SilentlyContinue
    if (-not $sv) { continue }
    $sm = '' + (Get-CimInstance Win32_Service -Filter "Name='$sn'" -ErrorAction SilentlyContinue).StartMode
    if (($sm -ne 'Disabled') -or ($sv.Status -eq 'Running')) { $svcs += $sn }
  } catch {}
}
if ($svcs.Count -gt 0) {
  if ($APPLY) {
    foreach ($n in $svcs) {
      try {
        Set-Service -Name $n -StartupType Disabled -ErrorAction SilentlyContinue
        Stop-Service -Name $n -Force -ErrorAction SilentlyContinue
      } catch {}
    }
    'SVC_SET=' + ($svcs -join ',')
  } else { 'SVC_MISS=' + ($svcs -join ',') }
}
# 10/12i: MuMu Remote (unused on CloudBlue) + Hyper-V / VBS
if (__MREM__) {
  try {
    $rs = Get-Service MuMuPlayerRemoteService -ErrorAction SilentlyContinue
    $rsm = ''
    if ($rs) {
      try { $rsm = '' + (Get-CimInstance Win32_Service -Filter "Name='MuMuPlayerRemoteService'" -ErrorAction SilentlyContinue).StartMode } catch {}
    }
    $rp = @(Get-Process -Name MuMuPlayerRemoteBackend,MuMuPlayerRemoteHealthd -ErrorAction SilentlyContinue)
    if (($rs -and (($rsm -ne 'Disabled') -or ($rs.Status -eq 'Running'))) -or ($rp.Count -gt 0)) {
      if ($APPLY) {
        if ($rs) {
          try { Set-Service -Name MuMuPlayerRemoteService -StartupType Disabled -ErrorAction SilentlyContinue } catch {}
          try { Stop-Service -Name MuMuPlayerRemoteService -Force -ErrorAction SilentlyContinue } catch {}
        }
        try { Get-Process -Name MuMuPlayerRemoteBackend,MuMuPlayerRemoteHealthd,MuMuPlayerRemoteService -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue } catch {}
        'MREM_SET=1'
      } else { 'MREM_MISS=1' }
    }
  } catch {}
}
if (__HVOK__) {
  try {
    $hp = $false
    try { $hp = [bool](Get-CimInstance Win32_ComputerSystem -ErrorAction Stop).HypervisorPresent } catch {}
    $vb = $null
    try { $vb = (Get-CimInstance -Namespace root\Microsoft\Windows\DeviceGuard -ClassName Win32_DeviceGuard -ErrorAction SilentlyContinue).VirtualizationBasedSecurityStatus } catch {}
    $lt = 'none'
    try {
      $bo = (& bcdedit.exe /enum '{current}' 2>$null | Out-String)
      if ($bo -match '(?im)^\s*hypervisorlaunchtype\s+(\S+)') { $lt = $Matches[1].Trim() }
    } catch {}
    $hv = $null
    try { $hv = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' -Name Enabled -ErrorAction SilentlyContinue).Enabled } catch {}
    $fe = @()
    foreach ($f in @('Microsoft-Hyper-V-All','VirtualMachinePlatform','HypervisorPlatform')) {
      try {
        $fo = Get-WindowsOptionalFeature -Online -FeatureName $f -ErrorAction Stop
        if ($fo -and ($fo.State -eq 'Enabled')) { $fe += $f }
      } catch {}
    }
    'HV=' + "$hp,$vb,$lt,$hv," + ($fe -join '+')
    if (($lt -match '^(Auto|On)$') -or ($hv -eq 1) -or ($fe.Count -gt 0)) {
      if ($APPLY) {
        $hd = @()
        try { & bcdedit.exe /set '{current}' hypervisorlaunchtype off 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $hd += 'bcd' } } catch {}
        try { & reg.exe add 'HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity' /v Enabled /t REG_DWORD /d 0 /f 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $hd += 'hvci' } } catch {}
        try { & reg.exe add 'HKLM\SYSTEM\CurrentControlSet\Control\DeviceGuard' /v EnableVirtualizationBasedSecurity /t REG_DWORD /d 0 /f 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $hd += 'vbs' } } catch {}
        if ($fe.Count -gt 0) {
          # one detached dism for all features (parallel dism runs fight over the servicing lock)
          $da = @('/online','/disable-feature') + @($fe | ForEach-Object { "/featurename:$_" }) + @('/norestart','/quiet')
          try { Start-Process dism.exe -ArgumentList $da -WindowStyle Hidden; $hd += $fe } catch {}
        }
        'HV_SET=' + ($hd -join ',')
      } else { 'HV_MISS=1' }
    }
    # reboot needed only while the WINDOWS hypervisor (hvservice) or VBS is still up; a VPS guest always has HypervisorPresent=True (KVM)
    $hs = $null
    try { $hs = Get-Service hvservice -ErrorAction SilentlyContinue } catch {}
    if (($vb -eq 2) -or ($hp -and $hs -and ($hs.Status -eq 'Running'))) { 'HV_REBOOT=1' }
  } catch {}
}
# 28/11f: clock - Windows Time service auto + synced (a server clock that is minutes off made the web show it as disconnected)
$ts = Get-Service w32time -ErrorAction SilentlyContinue
$tsm = '' + (Get-CimInstance Win32_Service -Filter "Name='w32time'" -ErrorAction SilentlyContinue).StartMode
if (-not $ts) { 'TIME=none' } else {
  'TIME=' + $ts.Status + ',' + $tsm
  if (($ts.Status -ne 'Running') -or ($tsm -ne 'Auto')) {
    if ($APPLY) {
      & sc.exe config w32time start= auto 2>$null | Out-Null
      & net.exe start w32time 2>$null | Out-Null
      & w32tm.exe /config /manualpeerlist:"time.windows.com,0x9 time.google.com,0x9 pool.ntp.org,0x9" /syncfromflags:manual /update 2>$null | Out-Null
      & w32tm.exe /resync /force 2>$null | Out-Null
      'TIME_SET=1'
    } else { 'TIME_MISS=1' }
  }
}
# 28/11f: .NET / PowerShell use TLS 1.2 (Windows 10 1511: "Could not create SSL/TLS secure channel")
$tm = @('HKLM:\SOFTWARE\Microsoft\.NETFramework\v4.0.30319', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\.NETFramework\v4.0.30319') | Where-Object {
  (Test-Path $_) -and (((Get-ItemProperty $_ -Name SchUseStrongCrypto -ErrorAction SilentlyContinue).SchUseStrongCrypto -ne 1) -or
                       ((Get-ItemProperty $_ -Name SystemDefaultTlsVersions -ErrorAction SilentlyContinue).SystemDefaultTlsVersions -ne 1)) }
$tm = @($tm)
if ($tm.Count -gt 0) {
  if ($APPLY) {
    foreach ($k in $tm) {
      Set-ItemProperty -Path $k -Name SchUseStrongCrypto -Value 1 -Type DWord -ErrorAction SilentlyContinue
      Set-ItemProperty -Path $k -Name SystemDefaultTlsVersions -Value 1 -Type DWord -ErrorAction SilentlyContinue
    }
    'TLS_SET=' + $tm.Count
  } else { 'TLS_MISS=' + $tm.Count }
}
# 28/11f: Windows 10 1511 (out of support): Windows Update only notifies - no surprise feature upgrade / restart of the server
$bn = 0
try { $bn = [int](Get-CimInstance Win32_OperatingSystem -ErrorAction Stop).BuildNumber } catch {}
'BUILD=' + $bn
if (($bn -gt 0) -and ($bn -lt 14393)) {
  $ao = (Get-ItemProperty 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' -Name AUOptions -ErrorAction SilentlyContinue).AUOptions
  if ($ao -ne 2) {
    if ($APPLY) {
      & reg.exe add HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU /v AUOptions /t REG_DWORD /d 2 /f 2>$null | Out-Null
      & reg.exe add HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU /v NoAutoUpdate /t REG_DWORD /d 0 /f 2>$null | Out-Null
      'WU_SET=1'
    } else { 'WU_MISS=1' }
  }
}
try { 'WHEA=' + @(Get-WinEvent -FilterHashtable @{ LogName = 'System'; ProviderName = 'Microsoft-Windows-WHEA-Logger'; Id = 47 } -MaxEvents 200 -ErrorAction Stop).Count } catch { 'WHEA=0' }
'END=1'
"""

def mlines(out):
    """KHOÁ=giá trị (khoá lặp lại → danh sách)."""
    d = {}
    for ln in (out or "").splitlines():
        if "=" in ln:
            k, v = ln.split("=", 1); k = k.strip()
            if re.fullmatch(r"[A-Z_0-9]+", k): d.setdefault(k, []).append(v.strip())
    return d

def iso_tune(c):
    """3b · tối ưu Windows như máy cài từ ISO (CHỈ KIỂM: chỉ báo còn thiếu gì). Trả các dòng ✗ cho phần TÓM TẮT."""
    if may_chinh(c):
        say("3b/6 Tối ưu Windows: bỏ qua (MAY_CHINH=1 — không đổi nguồn điện / Defender / Game DVR / Windows Update / đồng hồ / TLS / chống giật / MuMu Remote / Hyper-V)")
        return []
    apply = not ONLY_CHECK
    say("3b/6 Tối ưu Windows như máy cài từ ISO" + ("" if apply else " (chỉ kiểm)"))
    roots = [] if emu_none(c) else emu_roots(c, emu_procs())
    kinds = sorted({k for k, _ in roots})
    paths = [B] + [d for _, d in roots]
    procs = ["adb.exe", "node.exe"] if emu_none(c) else list(ISO_PROCS)
    for k in kinds: procs += [x for x in EMU_PROCS[k] if x.lower() not in {p.lower() for p in procs}]
    mrem = "$false" if str(c.get("MUMU_REMOTE", "")).strip() == "1" else "$true"
    hvok = "$true" if roots else "$false"
    scr = (ISO_TUNE_PS.replace("__APPLY__", "$true" if apply else "$false")
           .replace("__PATHS__", ", ".join(ps_q(p) for p in paths)).replace("__PROCS__", ", ".join(ps_q(p) for p in procs))
           .replace("__MREM__", mrem).replace("__HVOK__", hvok))
    d = mlines(ps(scr, 240))
    g = lambda k, dv="": (d.get(k) or [dv])[-1]
    did, miss, probs = [], [], []
    T = RUN.setdefault("tune", {})
    if g("END") != "1":
        say("   ? PowerShell không chạy hết phần tối ưu (lỗi / quá giờ) — lần chạy sau làm lại")
        T.update(ok=False); return probs
    if roots: say("   giả lập: " + " · ".join(f"{EMU_VN[k]} ({p})" for k, p in roots))
    else: say("   ? không tìm thấy chỗ cài giả lập — Defender chỉ bỏ qua C:\\blue + chương trình giả lập")
    # chế độ điện
    pmin = g("PLAN_MIN", "-1")
    if d.get("PLAN_SET"):
        ok2 = g("PLAN_MIN2") == "100"
        say(f"   {'✓' if ok2 else '✗'} chế độ điện: {g('PLAN')} (CPU tối thiểu {pmin}%) → {g('PLAN_SET')}" + ("" if ok2 else " — vẫn chưa được CPU 100%"))
        did.append("chế độ điện hiệu năng cao nhất") if ok2 else probs.append("chưa đổi được chế độ điện sang hiệu năng cao (powercfg)")
    elif pmin == "100": say(f"   ✓ chế độ điện: {g('PLAN')} (CPU luôn 100%)")
    elif pmin == "-1": say("   ? không đọc được chế độ điện (powercfg)")
    else: say(f"   ⚠ chế độ điện: {g('PLAN')} — CPU được hạ xuống {pmin}% (máy cài từ ISO: 100%)"); miss.append("chế độ điện")
    # ngủ / ngủ đông
    if d.get("SLEEP_SET"):
        say(f"   ✓ vừa tắt ngủ / ngủ đông / tắt màn hình khi cắm điện (trước: {g('SLEEP')} giây)"); did.append("không ngủ")
    elif d.get("SLEEP_MISS"): say(f"   ⚠ máy còn đặt ngủ / tắt màn hình (giây: {g('SLEEP')})"); miss.append("không ngủ")
    else: say("   ✓ không ngủ / ngủ đông khi cắm điện")
    if d.get("HIB_SET"): say("   ✓ vừa tắt hẳn ngủ đông"); did.append("tắt ngủ đông")
    elif d.get("HIB_MISS"): miss.append("tắt ngủ đông")
    # Windows Defender
    if g("DEF") == "none": say("   ✓ Windows Defender không chạy trên máy này — không cần đặt bỏ qua")
    elif g("DEF") == "ok":
        ap, ax, er = d.get("DEF_ADDP") or [], d.get("DEF_ADDX") or [], d.get("DEF_ERR") or []
        mp, mx = d.get("DEF_MISSP") or [], d.get("DEF_MISSX") or []
        if ap or ax:
            say(f"   ✓ vừa cho Windows Defender bỏ qua {len(ap)} thư mục + {len(ax)} chương trình"
                + (": " + ", ".join(ap + ax)[:400] if ap or ax else "")
                + " — trước đây Defender quét mỗi lần máy ảo đọc / ghi ổ"); did.append(f"Defender bỏ qua {len(ap)} thư mục + {len(ax)} chương trình")
        if mp or mx: say(f"   ⚠ Windows Defender còn QUÉT: {', '.join(mp + mx)[:400]}"); miss.append(f"Defender bỏ qua {len(mp) + len(mx)} mục")
        if not (ap or ax or mp or mx or er): say(f"   ✓ Windows Defender đã bỏ qua đủ thư mục giả lập + C:\\blue + chương trình giả lập ({g('DEF_HAVE')})")
        if er:
            say(f"   ✗ chưa đặt được Defender bỏ qua: {er[0][:160]}")
            probs.append("Windows Defender chưa bỏ qua thư mục giả lập (chạy lệnh A bằng PowerShell Admin)")
        if g("DEF_RT") == "0": say("   (Defender đang tắt quét thời gian thực)")
    for av in d.get("AV") or []:
        say(f"   ⚠ máy có phần mềm diệt virus khác: {av} — tự thêm C:\\blue + thư mục giả lập vào mục \"bỏ qua\" của phần mềm đó (không thì giật như bị Defender quét)")
        miss.append("phần mềm diệt virus khác: " + av)
    if d.get("DVR_SET"): say("   ✓ vừa tắt Xbox Game DVR"); did.append("tắt Game DVR")
    elif d.get("DVR_MISS"): say("   ⚠ Xbox Game DVR đang bật"); miss.append("tắt Game DVR")
    else: say("   ✓ Xbox Game DVR đã tắt")
    up = [x for k, x in (("DO_SET", "không chia sẻ bản cập nhật lên mạng"), ("AUR_SET", "không tự khởi động lại máy chủ")) if d.get(k)]
    upm = [x for k, x in (("DO_MISS", "không chia sẻ bản cập nhật lên mạng"), ("AUR_MISS", "không tự khởi động lại máy chủ")) if d.get(k)]
    if up: say("   ✓ vừa đặt Windows Update: " + " + ".join(up)); did.append("Windows Update: " + " + ".join(up))
    elif upm: say("   ⚠ Windows Update còn: " + " + ".join(upm)); miss += upm
    else: say("   ✓ Windows Update: không chia sẻ lên mạng + không tự khởi động lại máy chủ")
    # 28/11f: đồng hồ · TLS 1.2 · Windows 1511 cập nhật chỉ báo
    if d.get("TIME_SET"): say("   ✓ vừa bật dịch vụ giờ Windows (tự chạy) + đồng bộ giờ — đồng hồ lệch làm web báo máy chủ \"Mất kết nối\" nhầm"); did.append("đồng bộ giờ Windows")
    elif d.get("TIME_MISS"): say(f"   ⚠ dịch vụ giờ Windows chưa tự chạy ({g('TIME')}) — đồng hồ dễ lệch"); miss.append("đồng bộ giờ Windows")
    elif g("TIME") == "none": say("   ? máy không có dịch vụ giờ Windows (w32time) — phần nhận đơn tự bù giờ theo Supabase")
    elif g("TIME"): say("   ✓ dịch vụ giờ Windows đang chạy (tự đồng bộ giờ)")
    if d.get("TLS_SET"): say("   ✓ vừa bật TLS 1.2 cho .NET / PowerShell (Windows cũ hết lỗi \"Could not create SSL/TLS secure channel\")"); did.append("TLS 1.2 cho PowerShell")
    elif d.get("TLS_MISS"): say("   ⚠ .NET / PowerShell chưa dùng TLS 1.2 mặc định"); miss.append("TLS 1.2 cho PowerShell")
    if d.get("WU_SET"): say("   ✓ Windows 10 1511 (hết hỗ trợ): Windows Update chỉ báo — không tự nâng cấp / khởi động lại máy chủ"); did.append("Windows Update chỉ báo (1511)")
    elif d.get("WU_MISS"): say("   ⚠ Windows 10 1511: Windows Update còn tự cài (có thể tự nâng cấp + khởi động lại máy chủ)"); miss.append("Windows Update chỉ báo (1511)")
    # 10/12g: chống giật (Power Throttling · core parking · MMCSS · dịch vụ nền)
    if d.get("PTH_SET"): say("   ✓ vừa tắt Windows hạ tốc chương trình chạy ẩn (Power Throttling) — MuMu chạy nền không bị bóp CPU"); did.append("không hạ tốc MuMu chạy ẩn")
    elif d.get("PTH_MISS"): say("   ⚠ Windows còn hạ tốc chương trình chạy ẩn (Power Throttling)"); miss.append("không hạ tốc MuMu chạy ẩn")
    if d.get("PARK_SET"): say("   ✓ vừa giữ mọi nhân CPU luôn thức (tắt core parking)"); did.append("giữ mọi nhân CPU thức")
    elif d.get("PARK_MISS"): say("   ⚠ Windows còn cho ngủ bớt nhân CPU (core parking)"); miss.append("giữ mọi nhân CPU thức")
    if d.get("MMC_SET"): say("   ✓ vừa ưu tiên xử lý hình / tiếng + bỏ giới hạn mạng khi phát hình (MMCSS)"); did.append("ưu tiên hình / tiếng (MMCSS)")
    elif d.get("MMC_MISS"): say("   ⚠ Windows còn giới hạn mạng khi phát hình (MMCSS)"); miss.append("ưu tiên hình / tiếng (MMCSS)")
    if d.get("SVC_SET"):
        svl = ", ".join(x.strip() for x in g("SVC_SET").split(",") if x.strip())
        if svl: say(f"   ✓ vừa tắt dịch vụ nền hay đọc ghi ổ: {svl}"); did.append(f"tắt dịch vụ nền: {svl}")
    elif d.get("SVC_MISS"):
        svl = ", ".join(x.strip() for x in g("SVC_MISS").split(",") if x.strip())
        if svl: say(f"   ⚠ dịch vụ nền còn chạy: {svl}"); miss.append(f"tắt dịch vụ nền: {svl}")
    # 10/12i: MuMu gọn nhẹ (tắt MuMu Remote · tắt Hyper-V / VBS)
    if d.get("MREM_SET"):
        say('   ✓ vừa tắt dịch vụ "chơi từ xa" của MuMu (MuMuPlayerRemote — CloudBlue không dùng, tốn CPU)')
        did.append("tắt MuMu Remote")
    elif d.get("MREM_MISS"):
        say('   ⚠ dịch vụ "chơi từ xa" của MuMu đang chạy (tốn CPU)')
        miss.append("tắt MuMu Remote")
    if d.get("HV_SET"):
        hvl = ", ".join(x.strip() for x in g("HV_SET").split(",") if x.strip())
        if hvl:
            say(f"   ✓ vừa tắt Hyper-V / VBS của Windows ({hvl}) — MuMu chạy thẳng trên CPU thay vì qua lớp ảo hoá (có tác dụng sau khi khởi động lại)")
            did.append("tắt Hyper-V / VBS")
    elif d.get("HV_MISS"):
        say("   ⚠ Hyper-V / VBS của Windows đang bật — MuMu chạy chậm qua lớp ảo hoá")
        miss.append("tắt Hyper-V / VBS")
    if d.get("HV_REBOOT"):
        say("   ✗ Hyper-V / VBS còn đang chạy — MuMu chậm: khởi động lại máy chủ lúc vắng khách (đã đặt tắt, bật lại là hết)")
        probs.append("Hyper-V / VBS còn đang chạy — MuMu chậm: khởi động lại máy chủ lúc vắng khách (đã đặt tắt, bật lại là hết)")
    T["build"] = int(g("BUILD", "0")) if g("BUILD", "0").isdigit() else 0
    T["hv"] = g("HV")
    T["hv_reboot"] = bool(d.get("HV_REBOOT"))
    wh = int(g("WHEA", "0") or 0) if g("WHEA", "0").isdigit() else 0
    if wh:
        say(f"   ✗ RAM báo lỗi phần cứng (WHEA 47) {wh} lần — máy ảo dễ treo / giật: kiểm hoặc thay RAM")
        probs.append(f"RAM báo lỗi phần cứng WHEA 47: {wh} lần (kiểm / thay RAM)")
    T.update(ok=True, did=did, miss=miss, plan=g("PLAN_SET") or g("PLAN"), defender=g("DEF"), av=d.get("AV") or [], whea=wh,
             emu=[[k, p] for k, p in roots])
    return probs

# ------------------------------------------------------------------ 3c. 27/11j: PHẦN MỀM TRÊN MÁY + SỨC KHOẺ CARD ĐỒ HOẠ
# Máy chủ cài tay khác máy cài từ ISO ở đâu: bản Windows, bản giả lập, driver card, adb, Python — in ra để so. Card: đọc 3 lần cách 2 giây — card
# BẬN (≥ 80%) mà xung < 30% xung tối đa cả 3 lần = card KẸT xung nghỉ (win3 27/11: 98% ở 139/1974 MHz, 9 W, card báo "SW Power Cap" dù giới hạn điện
# 180 W) → máy khách trên máy chủ đó lag dù ít khách. Giới hạn điện bị đặt thấp hơn mặc định → tự trả về mặc định (nvidia-smi -pl).
INV_PS = r"""
$ErrorActionPreference = 'SilentlyContinue'
$os = Get-CimInstance Win32_OperatingSystem
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
'OS=' + $os.Caption + '|' + $cv.DisplayVersion + '|' + $cv.ReleaseId + '|' + $os.BuildNumber + '.' + $cv.UBR
foreach ($v in @(Get-CimInstance Win32_VideoController)) {
  $dd = ''
  try { $dd = ([datetime]$v.DriverDate).ToString('yyyy-MM-dd') } catch {}
  'VGA=' + $v.Name + '|' + $v.DriverVersion + '|' + $dd
}
foreach ($f in @(__EXES__)) {
  if (Test-Path -LiteralPath $f) { $vi = (Get-Item -LiteralPath $f).VersionInfo; 'EXE=' + $f + '|' + $vi.ProductVersion + '|' + $vi.FileVersion }
}
foreach ($k in @(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue)) {
  $n = [string]$k.DisplayName + ' ' + $k.PSChildName
  if ($n -match 'MuMu|LDPlayer|leidian|MEmu|Microvirt') { 'APP=' + $k.PSChildName + '|' + $k.DisplayVersion + '|' + $k.InstallLocation + '|' + $k.DisplayIcon + '|' + $k.UninstallString }
}
'END=1'
"""
SMI_Q = ("name,pstate,utilization.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit,power.default_limit,memory.used,memory.total,temperature.gpu,"
         "driver_version")
SMI_Q2 = "name,utilization.gpu,clocks.sm,clocks.max.sm,power.draw,power.limit,memory.used,memory.total,temperature.gpu,driver_version"

def smi_path():
    import glob, shutil
    for p in [shutil.which("nvidia-smi") or "", r"C:\Windows\System32\nvidia-smi.exe", r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"] + \
             sorted(glob.glob(r"C:\Windows\System32\DriverStore\FileRepository\nv*\nvidia-smi.exe"), reverse=True):
        if p and os.path.isfile(p): return p
    return ""

def fnum(x):
    try: return float(str(x).strip().split()[0])
    except (TypeError, ValueError, IndexError): return None

def smi_read(smi):
    """[{tên trường: giá trị}] mỗi card, đọc 1 lần. Driver cũ không có vài trường → đọc bộ trường ngắn hơn."""
    for q in (SMI_Q, SMI_Q2):
        rc, out = run2([smi, "--query-gpu=" + q, "--format=csv,noheader,nounits"], 20)
        keys = q.split(",")
        rows = [[x.strip() for x in ln.split(",")] for ln in out.splitlines() if ln.count(",") == len(keys) - 1]
        if rc == 0 and rows: return [dict(zip(keys, r)) for r in rows]
    return []

def nv_ver(wddm):
    """Bản driver NVIDIA từ số WDDM của Windows: 31.0.15.6094 → 560.94 (5 số cuối)."""
    dg = re.sub(r"\D", "", str(wddm or "").split(".", 2)[-1]) if str(wddm or "").count(".") >= 3 else ""
    return f"{dg[-5:-2]}.{dg[-2:]}" if len(dg) >= 5 else ""

def gpu_check(apply):
    """Đọc card 3 lần → (dòng in, dòng ✗, sổ). Card kẹt xung nghỉ → đọc lý do card tự báo + giới hạn điện; giới hạn bị hạ → trả mặc định."""
    smi = smi_path()
    if not smi: return ["card NVIDIA: không có nvidia-smi (không đọc được card)"], [], {"smi": False}
    samples = []
    for i in range(3):
        if i: time.sleep(2)
        samples.append(smi_read(smi))
    cards = samples[-1]
    if not cards: return ["card NVIDIA: nvidia-smi không trả lời"], [], {"smi": True, "cards": []}
    lines, probs, book = [], [], {"smi": True, "cards": []}
    for i, x in enumerate(cards):
        nm = (x.get("name") or "?").replace("NVIDIA GeForce ", "").replace("NVIDIA ", "")
        u, ck, cm = fnum(x.get("utilization.gpu")), fnum(x.get("clocks.sm")), fnum(x.get("clocks.max.sm"))
        pw, pl, pd = fnum(x.get("power.draw")), fnum(x.get("power.limit")), fnum(x.get("power.default_limit"))
        mu, mt = fnum(x.get("memory.used")), fnum(x.get("memory.total"))
        def stuck_in(s):
            try:
                y = s[i]; uu, cc, mm = fnum(y.get("utilization.gpu")), fnum(y.get("clocks.sm")), fnum(y.get("clocks.max.sm"))
                return uu is not None and cc and mm and uu >= 80 and cc < 0.3 * mm
            except (IndexError, AttributeError): return False
        stuck = all(stuck_in(s) for s in samples)
        txt = (f"card {nm} · driver {x.get('driver_version') or '?'}" + (f" · {x.get('pstate')}" if x.get("pstate") else "")
               + (f" · bận {u:g}%" if u is not None else "") + (f" · xung {ck:g}/{cm:g} MHz" if ck and cm else "")
               + (f" · điện {pw:g}/{pl:g} W" if pw is not None and pl else "") + (f" · VRAM {mu:g}/{mt:g} MB" if mu is not None and mt else ""))
        lines.append(txt)
        cb = {"name": nm, "drv": x.get("driver_version"), "util": u, "clk": ck, "clk_max": cm, "pwr": pw, "pwr_lim": pl, "pwr_def": pd, "vram": mu,
              "vram_max": mt, "stuck": stuck}
        if mu is not None and mt and mu >= 0.88 * mt:
            lines.append(f"⚠ VRAM card đầy {100 * mu / mt:.0f}% — card phải đẩy dữ liệu qua RAM (máy khách giật): bớt máy khách trên máy chủ này")
            cb["vram_full"] = True
        if stuck:
            rc, q = run2([smi, "-q", "-d", "PERFORMANCE", "-i", str(i)], 20)
            why = [m.strip() for m in re.findall(r"^\s*([A-Za-z][A-Za-z /]+?)\s*:\s*Active\s*$", q, re.M)]
            cb["why"] = why
            fix = ""
            if apply and pd and pl and pl < pd - 1:
                rc2, o2 = run2([smi, "-i", str(i), "-pl", f"{pd:g}"], 30)
                time.sleep(4)
                rr = smi_read(smi); y = rr[i] if len(rr) > i else {}
                ck2, cm2 = fnum(y.get("clocks.sm")), fnum(y.get("clocks.max.sm"))
                fix = (f" · giới hạn điện bị đặt {pl:g} W (mặc định {pd:g} W) → đã trả về mặc định"
                       + (f", xung lên {ck2:g} MHz" if ck2 and cm2 and ck2 >= 0.3 * cm2 else " nhưng card vẫn kẹt" if rc2 == 0 else f" — không đặt được: {o2.strip()[:120]}"))
                cb["fixed_pl"] = rc2 == 0
            hw = [w for w in why if re.search(r"HW", w)]
            tools = sorted({CLOCK_TOOLS[exe_name(p)] for p in emu_procs() if exe_name(p) in CLOCK_TOOLS})
            hint = ("lỗi điện / phần cứng card: tắt máy, cắm lại chặt dây nguồn 8 pin của card (cắm thẳng từ nguồn, không qua dây chia / chuyển), kiểm riser + nguồn"
                    if hw else f"đang chạy {', '.join(tools)} — tắt / gỡ phần mềm đó rồi xem lại xung" if tools else
                    "khởi động lại máy chủ lúc vắng khách (web ⚙ Cài đặt › 🛠 Quản lý › Khởi động lại); khởi động lại vẫn kẹt → tắt máy, cắm lại chặt "
                    "dây nguồn 8 pin của card (không qua dây chia / chuyển), kiểm nguồn")
            msg = (f"card {nm} KẸT XUNG NGHỈ: bận {u:g}% mà chỉ {ck:g}/{cm:g} MHz, {pw:g} W → máy khách trên máy chủ này lag dù ít khách"
                   + (f" · card báo: {', '.join(why)}" if why else "") + (f" · giới hạn điện {pl:g}/{pd:g} W" if pl and pd and not fix else "") + fix)
            lines.append("✗ " + msg + "\n     → " + hint)
            probs.append(f"card {nm} kẹt xung nghỉ ({ck:g}/{cm:g} MHz, {pw:g} W) — {hint}")
        book["cards"].append(cb)
    return lines, probs, book

def wpath(s):
    """Đường dẫn Windows để so: chữ thường, dấu \\, bỏ nháy kép + dấu \\ cuối."""
    return str(s or "").strip().strip('"').replace("/", "\\").rstrip("\\").lower()

def app_list(lines):
    """Dòng APP=tên khoá|bản|InstallLocation|DisplayIcon|UninstallString (thông tin gỡ cài đặt của Windows) → [(bản, [đường dẫn])]."""
    out = []
    for ln in lines or []:
        q = (str(ln).split("|") + [""] * 5)[:5]
        if not q[1].strip(): continue
        ps_ = []
        for x in q[2:]:
            x = x.strip()
            x = x[1:].split('"')[0] if x.startswith('"') else x.split(",")[0].split(" /")[0]     # "C:\\..\\a.exe" /S · "C:\\..\\a.exe",0 · C:\\..\\a.exe,0 · C:\\..\\a.exe /S
            if len(wpath(x)) > 3: ps_.append(wpath(x))
        out.append((q[1].strip()[:40], ps_))
    return out

def app_ver(apps, root):
    """Bản giả lập cài ở thư mục root: mục gỡ cài đặt có file NẰM TRONG root (khớp chắc) hơn mục chỉ ghi thư mục cha (khớp lỏng)."""
    r, best = wpath(root), ("", 0)
    if len(r) <= 3: return ""
    for ver, paths in apps:
        for p in paths:
            sc = 2 if p == r or p.startswith(r + "\\") else 1 if r.startswith(p + "\\") else 0
            if sc > best[1]: best = (ver, sc)
    return best[0]

def hw_report(c):
    """3c · phần mềm trên máy (để so với máy cài từ ISO) + sức khoẻ card. Trả các dòng ✗."""
    say("3c/6 Phần mềm trên máy + card đồ hoạ")
    roots = [(k, p) for k, p in (RUN.get("tune") or {}).get("emu") or []] or emu_roots(c, emu_procs())
    exes = []
    for k, root in roots:
        exes += [os.path.join(root, rel) for rel in EMU_MAIN.get(k, ()) if os.path.isfile(os.path.join(root, rel))]   # 27/11l: hỏi mọi file, file nào có bản thì lấy
    d = mlines(ps(INV_PS.replace("__EXES__", ", ".join(ps_q(f) for f in exes)), 90))
    g = lambda k, dv="": (d.get(k) or [dv])[-1]
    inv = {}
    if g("OS"):
        cap, dv, rel, bld = (g("OS").split("|") + ["", "", "", ""])[:4]
        inv["os"] = " ".join(x for x in (cap.replace("Microsoft ", "").strip(), dv.strip() or rel.strip(), f"(build {bld.strip()})" if bld.strip() else "") if x)
        say("   Windows: " + inv["os"])
    vers = {}
    for ln in d.get("EXE") or []:
        f, pv, fv = (ln.split("|") + ["", "", ""])[:3]
        vers[f.lower()] = (pv or fv).strip()
    apps = app_list(d.get("APP"))                            # 27/11l: MuMu bản mới không ghi bản trong file chạy → đọc thông tin gỡ cài đặt
    inv["emu"] = []
    for k, root in roots:
        v = app_ver(apps, root) or next((vers.get(os.path.join(root, rel).lower()) for rel in EMU_MAIN.get(k, ()) if vers.get(os.path.join(root, rel).lower())), "")
        inv["emu"].append(f"{EMU_VN[k]} {v or '(không đọc được bản)'}")
        say(f"   giả lập: {EMU_VN[k]} {v or '(không đọc được bản)'} — {root}")
    vga = []
    for ln in d.get("VGA") or []:
        nm, wv, dd = (ln.split("|") + ["", "", ""])[:3]
        if not nm.strip(): continue
        nv = nv_ver(wv) if "nvidia" in nm.lower() else ""
        vga.append(f"{nm.strip()} · driver {nv or wv.strip()}" + (f" ({dd.strip()})" if dd.strip() else ""))
    if vga: say("   card (Windows): " + " · ".join(vga)); inv["vga"] = vga
    av = re.search(r"Version\s+(\d[\d.]*)", run([ADB, "version"], 20)) if os.path.isfile(ADB) else None
    inv["adb"] = av.group(1) if av else ""
    inv["py"] = sys.version.split()[0]
    say(f"   adb {inv['adb'] or '?'} · Python {inv['py']}")
    lines, probs, book = gpu_check(not ONLY_CHECK)
    for ln in lines: say("   " + ln)
    tools = sorted({CLOCK_TOOLS[exe_name(p)] for p in emu_procs() if exe_name(p) in CLOCK_TOOLS})
    if tools: say(f"   ⚠ đang chạy phần mềm chỉnh xung / điện card: {', '.join(tools)} — máy chủ cài từ ISO không có; nếu card chạy chậm thì tắt / gỡ")
    inv["gpu"] = book; inv["clock_tools"] = tools
    RUN["inv"] = inv
    return probs

RELAY = {"line": ""}

def relay_step(c):
    """30/11a · 3d. VPS trung chuyển nội địa: gọi vnrelay.py (máy chủ đã cài tay → chép cấu hình lên web · máy chủ chưa có → tự cài frpc +
       ghi RELAY_WSS / RELAY_DIRECT · admin tắt trên web → tắt). Lỗi ở bước này KHÔNG tính là cập nhật hỏng (đường cũ vẫn chạy)."""
    say("3d/6 VPS trung chuyển nội địa (đường trong nước cho web / iPhone)")
    fp = os.path.join(B, "vnrelay.py")
    if not os.path.isfile(fp): say("   - máy chủ này chưa có vnrelay.py — bỏ qua"); return
    rc, out = run2([sys.executable, "-u", fp] + (["--chi-kiem"] if ONLY_CHECK else []), 600)
    lines = [l.strip() for l in (out or "").splitlines() if l.strip()]
    for l in lines[-12:]: say("   " + l)
    if rc != 0 and not lines: say("   ⚠ vnrelay.py không chạy được (mã %s) — đường cũ vẫn chạy bình thường" % rc)
    RELAY["line"] = next((l for l in reversed(lines) if "VPS trung chuyển:" in l), "")

def tune_line():
    """1 dòng cho TÓM TẮT."""
    T, I = RUN.get("tune") or {}, RUN.get("inv") or {}
    out = []
    if T.get("ok"):
        if T.get("did"): out.append("⚙ tối ưu như máy cài từ ISO — vừa làm: " + " · ".join(T["did"]))
        elif T.get("miss"): out.append("⚙ tối ưu như máy cài từ ISO — còn thiếu: " + " · ".join(T["miss"]))
        else: out.append("⚙ tối ưu như máy cài từ ISO: đã đủ (không phải đổi gì)")
    elif T: out.append("⚙ tối ưu như máy cài từ ISO: chưa đọc được (lần chạy sau làm lại)")
    sw = [I.get("os", "")] + (I.get("emu") or []) + [x.split(" (")[0] for x in (I.get("vga") or [])[:1]] + ([f"adb {I['adb']}"] if I.get("adb") else [])
    if any(sw): out.append("🖥 " + " · ".join(x for x in sw if x))
    return out

def main():
    c = conf(); node = c.get("NODE_ID") or "?"
    if not emu_none(c):
        say(f"✗✗ DỪNG: sua-may-that.py ({VER}) CHỈ dành cho máy chủ Máy Thật (EMU=none) — tuyệt đối không chạy trên Cloud Phone ({node})!")
        RUN["probs"] = ["dừng: không chạy sua-may-that.py trên Cloud Phone"]
        return
    say(f"== CloudBlue · Máy Thật ({VER}) · máy chủ {node} · {time.strftime('%d/%m %H:%M')}" + (" · CHỈ KIỂM" if ONLY_CHECK else "") + " ==")
    probs = []
    g = priv_gate()                                         # 17/11e: chạy khác quyền với bảng → dừng NGAY, không đụng gì
    if g and not ONLY_CHECK:
        say("   ✗✗ DỪNG: " + g)
        say(f"== TÓM TẮT {node} ==")
        say("   ✗ chưa làm gì — xem dòng DỪNG ở trên (lệnh A phải chạy CÙNG quyền với bảng CloudBlue: PowerShell (Admin))")
        RUN["probs"] = ["dừng: " + g]
        return
    if g: say("   ⚠ " + g)
    changed, p = update_files()
    try: p = list(p) + pctl_smoke(changed)                  # 03/12h: phonectl vừa thay phải CHẠY ĐƯỢC — không thì trả lại bản trước ngay
    except Exception as e_: say(f"   (chạy thử phonectl lỗi: {type(e_).__name__}: {str(e_)[:120]})")
    probs += p
    try:                                                    # 30/11e: tên máy chủ sai (trùng tên máy chủ khác) → sửa cloudphone.conf TRƯỚC khi bật lại dịch vụ
        if node_fix(c):
            c = conf(); node = c.get("NODE_ID") or node
            changed = list(changed) + [x for x in ("cloudphoned", "bluestream", "cpapi") if x not in changed]
    except Exception as e_: say(f"   (kiểm tên máy chủ lỗi: {type(e_).__name__}: {str(e_)[:120]})")
    if NF["line"].startswith(("✗", "⚠")): probs.append("tên máy chủ: " + NF["line"].lstrip("✗⚠ ")[:200])
    try:                                                    # 03/12h: máy chủ nào có chức năng bị tắt tay (KHOÁ=0) → bật lại hết, rồi bật lại dịch vụ để nhận
        if feat_fix():
            c = conf()
            changed = list(changed) + [x for x in ("cloudphoned", "bluestream", "cpapi") if x not in changed]
    except Exception as e_: say(f"   (kiểm công tắc chức năng lỗi: {type(e_).__name__}: {str(e_)[:120]})")
    RUN["changed"], RUN["p_upd"] = list(changed), list(p)
    probs += ld_fix(c, changed)
    p = restart_services(changed, {svc for gp, local, mark, svc in FILES if svc and os.path.isfile(os.path.join(B, local))
                                   and mark.encode() in open(os.path.join(B, local), "rb").read()})
    probs += p; RUN["p_rst"] = list(p)
    panel_restarted = False
    try:
        panel_restarted = restart_panel_if_old(c, changed)
    except Exception as e_:
        say(f"   (mở lại bảng CloudBlue lỗi: {type(e_).__name__}: {str(e_)[:100]})")
    if not may_chinh(c): probs += fix_autostart()
    try: probs += iso_tune(c)                               # 27/11j: tối ưu Windows như máy cài từ ISO (mỗi lần chạy, đủ rồi thì không đổi gì)
    except Exception as e_: say(f"   (tối ưu như ISO lỗi: {e_})")
    try: probs += hw_report(c)                              # 27/11j: phần mềm trên máy (so với máy ISO) + card kẹt xung nghỉ
    except Exception as e_: say(f"   (đọc phần mềm / card lỗi: {e_})")
    if not may_chinh(c):
        try: relay_step(c)                                  # 30/11a: VPS trung chuyển nội địa (sau 3b: thư mục CloudBlue đã nằm trong ngoại lệ Defender)
        except Exception as e_: say(f"   (VPS trung chuyển lỗi: {type(e_).__name__})")
    e = ""
    if not may_chinh(c): e = ensure_running(c)               # 05/12: máy chính (MAY_CHINH=1) không tự mở lại bảng / dịch vụ
    if e and e != "LAUNCHED": probs.append(e)
    probs += check_net(c)
    if e != "LAUNCHED" and not emu_none(c):                 # bảng vừa mở lại đang bật máy khách → để lượt sau (không chen lệnh vào giả lập)
        try: probs += mumu_tpl(c)
        except Exception as e_: say(f"   (kiểm máy mẫu MuMu lỗi: {e_})")
    hm = ""
    if e != "LAUNCHED":                                     # bảng vừa mở lại đang bật máy khách → không gọi thêm lệnh nào (chống kẹt tự tắt tiếng sau ≤ 10 phút)
        try: hm = mute_host(c)
        except Exception as e_: say(f"   (tắt tiếng máy chủ lỗi: {e_})")
    if e == "LAUNCHED":
        say("5/6 · 6/6 Bỏ qua kiểm máy khách: bảng CloudBlue vừa tự bật lại và đang bật lần lượt từng máy (vài phút) —\n"
            "    10 phút nữa chạy lại lệnh này để kiểm từng máy.")
        res, extra, done, final = [], {}, [], []
        probs.append("vừa mở lại bảng — 10 phút nữa chạy lại lệnh để kiểm máy khách")
    elif emu_none(c):
        try:
            az_res = real_az_step(c)
            if isinstance(az_res, dict) and az_res.get("errors"):
                probs.append("máy thật A→Z: " + "; ".join(az_res["errors"][:3]))
        except Exception as e_:
            say(f"   (A→Z máy thật lỗi: {type(e_).__name__}: {str(e_)[:140]})")
        res, extra, done, final = [], {}, [], []
    elif AUTO:
        say("5/6 · 6/6 Bỏ qua kiểm / sửa máy khách — đây là lượt TỰ CẬP NHẬT (chỉ thay bản mới + bật lại dịch vụ). Cần kiểm từng máy: chạy lệnh A bằng tay.")
        res, extra, done, final = [], {}, [], []
    else:
        probs += priv_fix()                                 # 17/11e: máy chạy sai quyền → bật lại đúng quyền TRƯỚC khi kiểm từng máy
        res, extra, p = check_phones(c); probs += p
        done, final = fix_phones(res, extra) if res or extra.get("off") else ([], [])
    rm = []
    if REMAKE and GHOST and not ONLY_CHECK: rm = remake_ghosts()
    recent_report(c, res)
    probs += switch_report(c)
    log_report()
    if not AUTO: probs += ks_report()
    web_report()
    try: wake_report()
    except Exception as e_: say(f"   (báo cáo mở máy lỗi: {e_})")
    pw = []
    try: pw = power_report()
    except Exception as e_: say(f"   (đọc nhật ký tắt ngang lỗi: {e_})")
    okn = sum(1 for r in res if r["st"] == "OK")
    inapp = [r["name"] for r in res if r["st"] == "ĐEN TRONG APP"]
    still = [n for n, k in final if k != "ok"]
    fixed_n = {j[1] for j in done}                       # 16/11k2: máy hỏng mà lần này chưa sửa (lệnh khác đang làm / bảng đang bật) → vẫn là CHƯA ổn
    left = [r["name"] for r in res if r["act"] and r["name"] not in fixed_n] + [str(p["name"]) for p in (extra or {}).get("off", []) if str(p["name"]) not in fixed_n]
    if left and not ONLY_CHECK: probs.append(f"{len(left)} máy chưa lên, lần này chưa sửa được ({', '.join(left[:6])}) — 5 phút nữa chạy lại lệnh A")
    disks, dwarn = disk_report(); probs += dwarn
    si = {}
    try:
        if e != "LAUNCHED":                                 # bảng vừa mở lại đang bật máy khách → không gọi thêm lệnh nào vào giả lập
            m_ = re.search(r"SERVERINFO (\{.*\})", pctl("serverinfo", t=120)[1] or ""); si = json.loads(m_.group(1)) if m_ else {}
    except Exception: pass
    say(f"== TÓM TẮT {node} ==")
    if changed: say("   ✓ đã cập nhật: " + ", ".join(sorted(set(changed))))
    if "panel" in changed:
        if panel_restarted:
            say("   ✓ bảng CloudBlue bản mới đã được mở lại tự động")
        else:
            say("   (bảng CloudBlue bản mới chạy từ lần mở bảng / khởi động lại Windows kế tiếp — KHÔNG cần đóng bảng bây giờ)")
    for ln in tune_line(): say("   " + ln)
    if RELAY["line"]: say("   🛰 " + RELAY["line"].lstrip("✓✗=-· "))
    if NF["line"]: say("   🪪 " + NF["line"])
    if DON.get("deleted"): say(f"   ✓ đã xoá hẳn {DON['deleted']} máy khách đã huỷ còn sót (nhả ổ đĩa)")
    if disks: say("   ổ đĩa: " + " · ".join(f"{d} còn {fr:.0f}GB / {tot:.0f}GB" for d, fr, tot in disks))
    if si.get("boot_par"):
        say(f"   máy chủ khởi động lại → tự bật lại máy khách {si['boot_par']} máy cùng lúc, cách nhau {si.get('boot_gap', 20):g} giây (rảnh thì một nửa), "
            f"khách mở máy nào máy đó lên trước" + ("" if si.get("autologon") else " · ⚠ Windows CHƯA bật tự đăng nhập (bảng → 🔑) — khởi động lại sẽ đứng ở màn hình mật khẩu"))
        if str(si.get("boot_par")) == "1": say("   (đang đặt mỗi lúc chỉ bật 1 máy — máy chủ khoẻ nên để 2–4: `python phonectl.py setconf BOOTALL_PARALLEL=3`)")
    say(f"   máy khách: {okn} có hình · {len(done)} vừa sửa ({sum(1 for _, k in final if k == 'ok')} đã có hình)"
        + (f" · {extra.get('sleep', 0)} đang ngủ" if extra else "") + (f" · {len(inapp)} đen trong app (không đụng)" if inapp else ""))
    if rm: say(f"   ✓ đã tạo lại {rm[0]}/{rm[1]} máy \"ma\" cho khách")
    if PRIV_DONE: say(f"   ✓ đã bật lại {sum(PRIV_DONE)} máy chạy sai quyền (lẫn Admin — MuMu hết báo xung đột)")
    if hm: say("   🔇 " + hm + " — máy chủ tự giữ tắt tiếng (bật lại: python phonectl.py tattieng --bat · thôi tự tắt: python phonectl.py setconf HOST_MUTE=0)")
    try:                                                    # 18/11a: luật máy khách tự ngủ đang dùng ở máy chủ này (phonectl cũ không báo → không in)
        if "idle_h" in si:
            ih = float(si.get("idle_h") or 0)
            say(f"   💤 máy khách tự ngủ: chỉ khi {ih:g} giờ liền không ai mở máy và máy không có việc gì (đang treo game / mở app thì KHÔNG bao giờ bị tắt)"
                if ih > 0 else "   💤 máy khách tự ngủ: TẮT" + (" (10/12c — web tắt ngủ đông)" if si.get("ngu_off") else " ở máy chủ này (IDLE_STOP_MIN=0 / IDLE_STOP_H=0)")
                + " — máy không bao giờ tự ngủ; máy không ai dùng đủ số ngày đặt trên web tự xoá")
    except (TypeError, ValueError): pass
    dl = disk_line()                                        # 19/11a: bộ nhớ máy khách theo cấu hình + mua thêm
    if dl: say("   💾 " + dl)
    for x in probs: say("   ✗ " + x)
    for n in still: say(f"   ✗ {n}: sửa rồi vẫn {dict(final).get(n)}")
    for x in pw: say("   ⚠ " + x)
    RUN["probs"] = list(probs) + [f"{n}: sửa rồi vẫn {dict(final).get(n)}" for n in still]; RUN["done"] = True
    say("   → XONG, máy chủ ổn." if not probs and not still else "   → Còn dòng ✗ ở trên: chụp phần TÓM TẮT gửi Claude.")

if __name__ == "__main__":
    if not state_begin():
        say(f"== CloudBlue · sửa tất cả ({VER}) · tự cập nhật: đang có lượt cập nhật khác chạy dở — thôi =="); sys.exit(0)
    try: main()
    finally: state_end()

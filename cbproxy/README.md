# cbproxy — proxy riêng cho từng Cloud Phone (22/11)

Khách dán proxy `IP:Port:User:Pass` (web: Công cụ › 🌐 Proxy hoặc nút 🌐 Proxy trên thẻ máy · app máy tính: Công cụ › Proxy ·
app Android bản tải từ web: Công cụ › Proxy). Mọi kết nối TCP của app trong máy Android đi qua proxy đó. **Chỉ Cloud Phone** —
máy PC (VPS GPU) không có.

## Đường đi

```
web / app ──POST /cpapi/<máy>/proxy {do:set, url, kind}──▶ cpapi.py (chỉ chủ máy / admin; proxy đi qua stdin, không nằm trên dòng lệnh)
   └─▶ phonectl.py proxy TÊN --set --url-stdin   (lưu vào phones.json của máy chủ → áp dụng)
          └─▶ adb (root: su / adb là root / "adb root" 1 lần rồi "adb unroot" với máy KernelSU)
                 /data/adb/cbproxy/{cbproxy, conf.json (600), state.json, log}
                 cbproxy up → super (thoát nhóm tiến trình của adbd, oom -1000) → worker
                     iptables nat OUTPUT → chuỗi CBPX: bỏ qua mạng nội bộ + IP proxy + gói có dấu 0x40000000 (của chính cbproxy)
                     còn lại: TCP → REDIRECT (thiếu REDIRECT thì DNAT) → 127.0.0.1:12081 → SOCKS5 / HTTP CONNECT có user/pass
                     CBPXF: chặn UDP 443 (QUIC) để app chuyển sang TCP · CBPX6: chặn TCP IPv6 ra ngoài (app tự dùng IPv4)
                     khi bật "dns": true → CBPXD bắt UDP/TCP 53 về cổng DNS cục bộ (Local+1..Local+9), CBPX6D từ chối DNS IPv6
```

- **Proxy chết / sai mật khẩu** → máy tự đi mạng thường (không mất mạng), 15 giây thử lại 1 lần, sống lại thì dùng lại.
  Proxy báo không tới được đích (đích chết) → không đi thẳng (đúng như đích chết thật).
- **Trạng thái** `/data/local/tmp/cbproxy.json` (adb thường đọc được, không có user / mật khẩu): chế độ proxy / direct / crashed,
  IP ra (đo qua 1.1.1.1/cdn-cgi/trace, api.ipify.org, ifconfig.me), độ trễ, lỗi, nhịp sống 5 giây.
- **Tự bật lại**: máy bật (wait_boot / _wake_one — trước khi khách vào), khách bấm Khởi động lại (proxykeep --wait), vòng 5 phút
  (`rootfix --all` của cloudphoned). Hỏng hẳn (máy thiếu iptables…) → 30 phút mới thử lại.
- **Không qua proxy**: UDP khác ngoài DNS (gọi video, game dùng UDP); DNS mặc định vẫn đi thẳng (chỉ qua proxy khi cấu hình bật `"dns": true`). Đổi Android = máy mới → nhập lại proxy.
- **27/11 · đọc tên miền**: cổng web (80, 443, 8080, 8443) → cbproxy đọc trước SNI (TLS) / dòng Host (HTTP), chờ tối đa 250 ms, rồi xin
  proxy nối theo **tên miền** (proxy tự phân giải) → kho proxy CloudBlue (`cbpool`) ra bằng IPv6 riêng của ô khi đích có IPv6. Cổng khác
  đi theo IP như cũ (không chờ). Tắt: `"sniff": false` trong conf. Máy đang chạy bản cbproxy cũ: phonectl 27/11f tự thay (vòng canh 5 phút).
- **02/01 · DNS qua proxy (`02.01a`)**: khi conf có `"dns": true` (chỉ bật cho **Thay đổi IP máy**; mặc định tắt để giữ nguyên hành vi
  bản cũ), cbproxy mở máy hỏi DNS cục bộ (UDP + TCP cùng số cổng `127.0.0.1:(Local+1..Local+9)`), gắn chuỗi `CBPXD` (bắt UDP/TCP 53) và
  `CBPX6D` (từ chối DNS IPv6 để Android dùng IPv4), đồng thời bắt kết nối TCP cổng 80, 443 tới địa chỉ sai `127.x` và `0.x` (địa chỉ giả
  còn nằm trong bộ nhớ đệm DNS của Android) rồi đọc tên miền để đi qua proxy. Dùng 2 đường: đường chính hỏi DNS-over-TCP qua proxy
  (`1.1.1.1:53` → `8.8.8.8:53`, giữ lại tối đa 4 kết nối rảnh, tối đa 64 câu chạy cùng lúc); quá 600 ms hoặc lỗi thì hỏi đường phụ UDP
  đi thẳng có lọc địa chỉ nội bộ/giả (`dns_ban`), trong khi đường chính vẫn chạy nền tối đa 4 giây để cập nhật đệm (TTL đầy đủ) và giữ
  kết nối ấm cho câu sau. Chặn AAAA/SVCB/HTTPS bằng NOERROR rỗng, đệm TTL và gộp câu trùng. Khi chuyển sang chế độ đi thẳng thì tự xả
  `CBPXD`/`CBPX6D`; khi bật lại có tự kiểm nền ghi vào trạng thái `dns` (`qua` / `mot_phan` / `khong`), `dns_q`, `dns_ban`.
- **02/01 · đóng kết nối cũ (`02.01b`)**: chỉ bật khi conf có `"dns": true` (**Thay đổi IP máy**; proxy riêng `dns: false` giữ nguyên).
  Khi bật xong, khi phục hồi từ chế độ đi thẳng về proxy, hoặc khi gắn lại iptables bị xoá, cbproxy gỡ luật cũ (nếu có) rồi chạy nền quét
  kết nối TCP đang mở của app (`uid >= 10000`, đổi được qua `CBPX_UID_MIN`) ra địa chỉ Internet công khai không đi qua cbproxy bằng netlink
  `SOCK_DIAG` / `SOCK_DESTROY` (tối đa 30 giây, chỉ đóng kết nối thấy ≥ 2 lượt liên tiếp và đã nhận xong và yên ≥ 1 giây, hoặc cả hai chiều yên
  ≥ 3 giây — không cắt giữa chừng khi đang tải). Nếu nhân không cho `SOCK_DESTROY` (`EINVAL` / `EOPNOTSUPP` / `EPERM` / `EACCES`) thì giữ
  nguyên vòng quét `SOCK_DIAG` cùng luật rảnh đó và chuyển sang chặn từng kết nối rảnh bằng luật `REJECT --reject-with tcp-reset` theo đúng
  bộ 4 (IPv4 / IPv4-mapped, tối đa 120 luật) trong chuỗi `CBPXF`, tự gỡ sau 6 phút tính từ luật cuối cùng hoặc khi đổi chế độ; chỉ khi
  `SOCK_DIAG` lỗi hẳn mới đọc `/proc/net/tcp*` 2 lượt (thử riêng hai nhánh bằng `CBPX_CU=ipt|proc`). Kết nối đi thẳng qua cbproxy mở trong
  lúc `direct` cũng được đóng theo cùng luật rảnh khi proxy sống lại; trạng thái ghi thêm `cu` và `cu_cach` (`diag` / `ipt`).

## Lệnh trên máy chủ

```powershell
python phonectl.py proxy TÊN --get                      # trạng thái (che mật khẩu)
python phonectl.py proxy TÊN --set --url "1.2.3.4:8080:user:pass" [--kind auto|socks5|http]
python phonectl.py proxy TÊN --again                    # áp dụng lại
python phonectl.py proxy TÊN --off
python phonectl.py proxykeep --all                      # bật lại proxy cho máy nào đang có proxy mà tiến trình không chạy
```

File `windows/cbproxy-x86_64` tự tải từ GitHub lần đầu dùng (md5 ghim trong `phonectl.py` → `CBPX_FILE`).

## Dựng lại file chạy (phải ra đúng md5 đã ghim)

```bash
cd cbproxy
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -buildvcs=false -ldflags "-s -w -buildid=" -o cbproxy-x86_64 .   # Go 1.24.7
md5sum cbproxy-x86_64      # = CBPX_FILE trong windows/phonectl.py → chép sang windows/cbproxy-x86_64
```

## Bộ thử

- `sudo python3 cbproxy/test_cbproxy.py <bản cbproxy có quyền chạy>` — Linux thật, iptables thật, trong 1 không gian mạng riêng
  (`unshare -n`): SOCKS5 / HTTP có mật khẩu, proxy chết → đi thẳng → sống lại, sai mật khẩu, đích chết, iptables bị xoá tự gắn lại,
  đổi proxy, tắt sạch.
- `python3 cbproxy/test_proxy_server.py` — phonectl (đọc chuỗi proxy, lệnh proxy, đẩy vào máy bằng adb giả, adb root của KernelSU,
  tự bật lại) + cpapi (chỉ chủ máy, mật khẩu qua stdin, 1 việc / máy, máy chủ cũ).
- `python3 winpc/tests/web/test_play_proxy.py blueroblox-site/play.html` — hộp 🌐 Proxy trên web (trình duyệt thật, tiếng Việt + English).

# cbpool — kho proxy nhiều IP (27/11)

Chạy trên **máy chủ Proxmox** (cbhost tự tải `proxmox/cbpool-x86_64` đúng md5 ghim, tự chạy dịch vụ `cloudblue-pool`). Mỗi **ô**
proxy (`p01`, `p02`, …) có user / mật khẩu riêng và **IP ra riêng**:

- **IPv6**: 1 địa chỉ ngẫu nhiên trong dải /64 nhà mạng cấp cho mạng nhà (gắn `/128` lên `vmbr0`, cờ "hết hạn ưu tiên" → máy chủ
  không tự dùng cho kết nối của nó). Đổi IP = địa chỉ mới, tức thì. Nhà mạng đổi dải → tự gắn lại theo dải mới.
- **IPv4**: mỗi phiên PPPoE quay thêm bằng tài khoản mạng (macvlan riêng MAC + `pppd`) = 1 IP công khai. Ô thứ *i* dùng phiên
  *i* % số phiên. Đổi IP = quay lại phiên đó. Chưa có PPPoE → IPv4 ra bằng IP chung của mạng.
- Đích có IPv6 (tên miền có AAAA) → đi IPv6 của ô; đích chỉ có IPv4 → IPv4 của ô.

Một cổng (mặc định `8899`) nhận cả **SOCKS5** và **HTTP** (CONNECT + `http://`), bắt buộc user / mật khẩu. Chặn đích mạng nội bộ,
cổng gửi thư (25, 465, 587); giới hạn tốc độ từng ô (mặc định 30 Mbit/s mỗi chiều); chỉ nhận máy trong mạng nội bộ (`allow_from`).
VPS khách trên cùng máy Proxmox bị cách ly sẵn (cbhost, nftables) nên không dùng được.

## Dùng

Quản trị › VPS ảo hoá › Máy chủ › **🌐 Kho proxy nhiều IP**: danh sách `IP:8899:pNN:mật khẩu` → dán vào 🌐 Proxy của Cloud Phone.
Đổi IP từ xa: `http://<IP máy chủ>:8899/rotate?key=<khoá đổi IP>` (`&what=v6|v4|all`) · xem IP: `/ip?key=…`.

Shell của Proxmox:

```
cbpool status                 # trạng thái JSON (có mật khẩu từng ô)
cbpool rotate p03 [v6|v4|all] # đổi IP 1 ô
cbpool ppp-test               # dò máy chủ PPPoE của nhà mạng qua modem — KHÔNG cần mật khẩu
cbpool ppp-set                # nhập tài khoản PPPoE (mật khẩu gõ ẩn, chỉ lưu /etc/cloudblue/cbpool-ppp.secret, quyền 600) + số phiên
cbpool ppp-test --dial 2      # quay thử 2 phiên bằng tài khoản đã lưu (không đụng phiên đang chạy), in IP từng phiên
```

⚠ Nếu nhà mạng chỉ cho 1 phiên / tài khoản, quay thêm có thể làm rớt mạng chính của modem vài giây — thử lúc vắng khách.

**Tự dò PPPoE (27.11b):** khi chưa có phiên PPPoE nào lên, dịch vụ tự gửi gói dò PADI (như `cbpool ppp-test`, KHÔNG mật khẩu, không xin
phiên) lúc bật và 6 giờ / lần → `status.ppp.disc = {ok, ac, iface, t}` (hoặc `err`) → trang Quản trị hiện ngay "modem có cho PPPoE đi qua
không". Tắt: `"ppp": {"probe": false}`. Dò lại ngay: `cbpool ppp-test` (hoặc lệnh điều khiển `{"cmd":"disc"}`).

## Bán proxy cho khách (27.11c · web: Proxy dân cư, SQL v63)

- Web bán (IPv6 / IPv4, riêng hoặc share 2–5 người) → cbhost 27/11g mỗi phút gọi `px_host_sync` → ghi `/etc/cloudblue/cbpool-users.json`
  (quyền 600: `{"bw","fb4","sale4","maxc","self":[IP nhà],"users":[{"u","p","k":"v6|v4","n":"s007|3","x":hết hạn,"s":share,"r"?}]}`)
  → `cbpool users` (cbhost tự gọi qua ổ cắm điều khiển) nạp lại, khách bị bỏ / hết hạn bị cắt kết nối ngay.
- Tài khoản khách đăng nhập được từ **Internet** (modem chuyển cổng ngoài → máy chủ cổng 8899); tài khoản ô nội bộ `pNN` vẫn chỉ trong mạng nhà;
  khi chưa bán gì, máy ngoài bị đóng kết nối ngay như cũ. Dò sai mật khẩu 20 lần / 10 phút → chặn IP đó 15 phút.
- `v6`: ô bán `s001…` (IPv6 riêng, tách khỏi `pNN`), chỉ đi IPv6 (`fb4` = cho đích chỉ có IPv4 đi IPv4 chung). `v4`: đúng phiên PPPoE `k`;
  phiên đã bán (hoặc mọi phiên khi `sale4`) không chia cho ô nội bộ. Đổi IP (`/rotate?key=`, từ mọi nơi) chỉ cho proxy riêng (ô có 1 khách).
- Cấm đích là chính nhà: dải /64 IPv6 của máy, IP công khai (`self` + tự hỏi 30 phút / lần), IP các phiên PPPoE.
- Nhật ký kết nối của khách: `/var/log/cloudblue/cbpool-khach.log` (JSON 1 dòng / kết nối, xoay vòng 20 MB) — để xử lý khi bị lạm dụng.
- **Tài khoản PPPoE nhập trên web**: máy tạo khoá P-256 (`state_dir/key.json`, 600) → `status.pk`; trình duyệt mã hoá
  (ECDH P-256 → HKDF-SHA256, muối = khoá tạm, info `cbpool-ppp-v1` → AES-256-GCM) → cbhost đưa chuỗi qua stdin cho `cbpool ppp-import`.

Cấu hình `/etc/cloudblue/cbpool.json` (cbhost chỉ ghi lần đầu): `listen`, `iface6`, `slots`, `bw_kbps`, `max_conns`, `block_ports`,
`fallback4`, `allow_from`, `ppp: {iface, sessions, mtu, probe}`, `users_file`, `log_file` (`"-"` = tắt nhật ký khách),
`block_file`, `dnsbl4`, `dnsbl6`. Sửa xong: `systemctl restart cloudblue-pool` (hoặc `cbpool reload`).
Tắt hẳn: `"pool": false` trong `/etc/cloudblue/cbhost.conf`.

## Xoay IP, rửa IP và chặn trang cấm (28.12a)

Chỉ áp cho tài khoản khách (`s.cu != nil`); các ô nội bộ `p01…` giữ nguyên.

- **Ba chế độ xoay IP** (khách riêng `s=1`, trường `rm`, `ri`, `rc` trong `cbpool-users.json`):
  - `keep`: giữ IP cố định cho tới khi gọi `/rotate?key=`.
  - `auto`: tự xoay IP sau mỗi `ri` phút (`5..1440`, mặc định ngoài khoảng coi như `keep`), chạy trong `custLoop`.
  - `conn` (chỉ IPv6): mỗi kết nối TCP6 gắn 1 IPv6 tạm mới trong cùng dải `/64` (`IFA_F_NODAD`), đóng kết nối hẹn gỡ sau 30 s (`v6sync` dọn; tối đa 2048 địa chỉ tạm, quá ngưỡng hoặc lỗi thì dùng địa chỉ ô bán). Đích chỉ có IPv4 đi IPv4 chung như cũ.
- **Rửa IP qua DNSBL**:
  - Khi bật `rc: true` hoặc gọi `/rotate?key=K&clean=1`, sau khi đổi IP sẽ hỏi song song các vùng DNSBL (`dnsbl4`: `zen.spamhaus.org`, `b.barracudacentral.org`, `bl.spamcop.net`, `dnsbl.dronebl.org`; `dnsbl6`: `zen.spamhaus.org`, `dnsbl.dronebl.org`; truyền `[]` để tắt). Riêng `zen.spamhaus.org` chỉ coi `127.0.0.2..9` là bẩn (`127.0.0.10/11` là PBL dân cư, bỏ qua; `127.255.255.x` là unknown).
  - Còn bẩn thì đổi tiếp ngay (v6 tối đa 5 lượt, v4 tối đa 3 lượt), trả `{"ok":true,"ip":…,"tries":n,"clean":bool,"lists":[…]}`.
  - API mới `/check?key=K` (khách riêng): trả `{"ok":true,"ip":…,"clean":bool,"lists":[…],"unknown":n}`.
- **Chặn trang cờ bạc / lừa đảo & khoá khách**:
  - File danh sách `block_file` (mặc định `/etc/cloudblue/cbpool-block.txt`, mỗi dòng `g <domain>` hoặc `s <domain>`, bỏ `#`, tối đa 2.000.000 dòng). Nạp lúc khởi động, mỗi 60 s nếu đổi mtime, và qua lệnh điều khiển `cbpool block` (`{"cmd":"block"}` → `{"ok":true,"n":…,"t":…}`).
  - Kết hợp cấu hình `blk` trong `cbpool-users.json` (`on`, `lock` 0..100, `d` tên miền cấm, `w` từ khoá, `a` cho phép — thắng mọi luật) và luật cài sẵn (từ khoá, mẫu số+bet/win/club/vip, thương hiệu).
  - Kiểm tra trước khi dial (SOCKS5 tên miền, HTTP CONNECT / `http://`) và đọc trước TLS SNI / HTTP Host (`peekHost`) ngay sau khi mở tunnel (kể cả khi nối bằng IP trần).
  - Vào trang cấm ghi nhật ký `blocked:<cat>:<hit>`; đạt `lock` lần / 1 giờ → khoá proxy 24 giờ, cắt mọi kết nối đang chạy, từ chối đăng nhập (không tính `pubFail`) và trả HTTP `403` cho `/ip`, `/rotate`, `/check`. Lệnh `ctl cust` trả thêm `abuse` (đọc xong đặt lại `n=0`), `blk`, `rot`.

## Mở cổng tự động (cbhost 27/12b, UPnP)

- `cbhost` tự mở cổng TCP trên modem bằng **UPnP IGD**: chuyển cổng ngoài (`pub_port` web trả về, mặc định = cổng `cbpool` 8899) → IP mạng nhà của máy chủ cổng `8899`, làm mới mỗi **20 phút** (lỗi thử lại sau 10 phút) và báo trạng thái lên web ở `metrics.px.upnp`.
- Tắt mở cổng tự động: đặt `"upnp": false` trong `/etc/cloudblue/cbhost.conf` (máy chủ tự gọi `DeletePortMapping` gỡ ánh xạ cũ trên modem).
- Nếu nhà mạng dùng **CGNAT** (IP ngoài modem nằm trong `100.64.0.0/10` hoặc dải riêng) hoặc mạng đi qua **2 lớp NAT** (IP ngoài modem khác IP công khai thật), UPnP không tự thông ra Internet được — cần liên hệ nhà mạng xin IPv4 công khai hoặc mở thêm cổng ở bộ định tuyến lớp ngoài.

## VPS cùng máy chủ dùng proxy (cbhost 28/12b)

Khách thuê VPS chạy **trên chính máy chủ proxy** nối `IP công khai:cổng ngoài` (địa chỉ web đưa khách). Gói đó bình thường đi ra modem rồi
phải « quay đầu » (hairpin NAT) về máy chủ — nhiều modem không làm được, nên VPS không nối được proxy. `cbhost` bắt gói ngay trên cầu:

- bảng riêng `cloudblue_vpspx` (họ `bridge` + `ip`, xoá / đặt lại không đụng bảng cách ly `cloudblue_vps`):
  - cầu `vmbr0`, card VPS (`tapNNNi0` / `fwprNNNp0`) → `IP công khai:cổng ngoài`: đặt dấu `0x4c000000 | số máy ảo`, đổi MAC đích về MAC cầu;
  - `ip nat`: chuyển về cổng `cbpool` (8899), đổi nguồn sang `198.18.x` → `cbpool` coi VPS là **máy ngoài**: chỉ tài khoản khách dùng được,
    ô `pNN` nội bộ thì không, sai mật khẩu vẫn bị đếm / chặn (nft cũ không có `snat ip prefix` → dồn về `198.18.0.1`);
  - **gói trả lời**: cách ly chặn mọi gói VPS → máy chủ (cả ARP), nên máy chủ không hỏi ARP VPS — gói trả lời mang dấu kết nối →
    `ip rule` (bảng 7799) → « cổng » giả `169.254.203.1` (MAC cố định `02:cb:77:00:00:01`) → cầu chỉ cho ra **đúng cổng VPS đã mở kết nối**
    và đổi về MAC card VPS đọc từ `/etc/pve/qemu-server/<vmid>.conf`. Dấu theo cổng cầu, không theo IP → VPS khác không giả mạo được;
  - card có tường lửa Proxmox (`fwbrNNN`) + `br_netfilter`: không theo dõi kết nối ở lượt qua `fwbr` (dịch địa chỉ đúng 1 lần ở `vmbr0`).
- Cách ly VPS mở đúng 1 lỗ: gói mang dấu trên (VPS vẫn KHÔNG vào được IP nội bộ máy chủ, SSH, 8006, VPS khác, trang quản trị modem).
- Chỉ bật khi: kho proxy chạy, biết IPv4 công khai thật (IP web đưa khách và / hoặc IP ngoài modem qua UPnP — không phải mạng nhà / CGNAT),
  có ≥ 1 VPS đọc được MAC card. Đổi IP / cổng / VPS → tự đặt lại; 10 phút / lần đặt lại dù không đổi. Báo web `metrics.px.vpsin`
  (`ok`, `n` số VPS, `port`, `map` = `prefix` / `one`, `miss` VPS không đọc được MAC, `off` / `err` lý do).
- Tắt: `"vps_px": false` trong `/etc/cloudblue/cbhost.conf` (gỡ bảng + `ip rule`, cách ly trở lại không có lỗ).
- Máy khác trong mạng nhà (PC, điện thoại, máy ảo trên máy chủ khác) vẫn nối IP mạng nhà của máy chủ proxy (`192.168.x.x:8899`) hoặc
  nhờ modem quay đầu được.

## Dựng lại (phải ra đúng md5 ghim ở `POOL_FILE` trong `proxmox/cbhost.py`)

```bash
cd cbpool
CGO_ENABLED=0 GOOS=linux GOARCH=amd64 go build -trimpath -buildvcs=false -ldflags "-s -w -buildid=" -o ../proxmox/cbpool-x86_64 .   # Go 1.24.7
md5sum ../proxmox/cbpool-x86_64
```

## Bộ thử

- `go test -c -o /tmp/cbpool.test . && sudo unshare -n env CBPOOL_NETNS_TEST=1 /tmp/cbpool.test -test.v` — mật khẩu, chặn đích, HTTP,
  tên miền, giới hạn tốc độ, link đổi IP, ổ cắm điều khiển; máy có IPv6: mỗi ô 1 IPv6, đổi IP, đổi dải.
- `sudo python3 .github/cbpool-check/test_pool_net.py ./cbpool-x86_64` — thử thật: cầu `vmbr0` + macvlan + `pppd` ↔ `pppoe-server`
  (nhiều phiên, mỗi phiên 1 IPv4, đổi IP, phiên bị cắt tự quay lại), IPv6 qua NDP thật. CI: `.github/workflows/cbpool-check.yml`.
- `sudo python3 .github/cbpool-check/test_vps_hairpin.py` — thử thật cbhost 28/12b: VPS (card thường + card tường lửa Proxmox) nối IP công khai
  của chính máy chủ → tới cbpool, nguồn 198.18.x, modem không thấy gói; cách ly vẫn chặn; gỡ luật thì về như cũ (có / không `br_netfilter`).

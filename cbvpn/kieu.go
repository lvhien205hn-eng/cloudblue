// kieu.go — kiểu dữ liệu CHUNG của cbvpn. Nơi cấp đường ra (nguon*.go) và phần quản lý từng máy khách (may.go, socks.go, api.go)
// chỉ nói chuyện với nhau qua các kiểu ở đây.
package main

import (
	"context"
	"errors"
	"net"
	"net/netip"
	"time"
)

// LoiRa = 1 đường ra Internet ĐANG MỞ ở 1 nước (1 máy VPN Gate, hoặc 1 phiên Tor).
type LoiRa interface {
	// Dial mở TCP tới host:port qua đường này. host là tên miền thì phân giải Ở ĐẦU XA (không lộ ra mạng nhà).
	// Đích từ chối / không tới được nhưng đường vẫn sống → lỗi bọc errDich.
	Dial(ctx context.Context, host string, port uint16) (net.Conn, error)
	// DialUDP: đường không chuyển được UDP (Tor) → errKhongUDP.
	DialUDP(ap netip.AddrPort) (net.Conn, error)
	TT() TTLoiRa
	Done() <-chan struct{} // đóng khi đường chết (máy VPN tắt, tiến trình Tor thoát…) hoặc sau Close
	Close()                // gọi nhiều lần cũng được
}

// TTLoiRa = thông tin đã KIỂM THẬT của 1 đường ra.
type TTLoiRa struct {
	Loai string    `json:"loai"` // "vpn" | "tor"
	Ten  string    `json:"ten"`  // nguồn: "vpn:<ip máy>" | "tor:<cc>"
	CC   string    `json:"cc"`   // nước thật của IP ra (chữ HOA)
	IP   string    `json:"ip"`   // IP ra thật
	Ms   int       `json:"ms"`   // thời gian 1 lượt hỏi trang kiểm IP trên kết nối đã mở
	Mbps float64   `json:"mbps,omitempty"`
	Tu   time.Time `json:"tu"`
}

// NuocTT = 1 nước có thể chọn.
type NuocTT struct {
	CC   string  `json:"cc"`
	Loai string  `json:"loai"` // "nhanh" (có máy VPN còn dùng được) | "cham" (chỉ có Tor)
	VPN  int     `json:"vpn"`  // số máy VPN đang biết
	Tor  int     `json:"tor"`  // số nút ra Tor đang biết
	Ms   int     `json:"ms,omitempty"`
	Mbps float64 `json:"mbps,omitempty"`
	Rbx  int     `json:"rbx,omitempty"` // 02/01r7 · #180: 1 = IP nước này mở được web Roblox (đã thử thật), -1 = không mở được, 0 = chưa biết
}

// Lựa chọn đặc biệt thay cho mã nước (XA–XZ là mã ISO dành cho người dùng tự đặt, không trùng nước nào).
const (
	ccRoblox    = "XR" // « Vào web Roblox »: nước nào cũng được, IP phải mở được trang đăng nhập Roblox, ưu tiên nhanh
	ccNgauNhien = "XA" // « Ngẫu nhiên »: mỗi lần một nước khác
)

func laChonDacBiet(cc string) bool { return cc == ccRoblox || cc == ccNgauNhien }

// Nguon = nơi cấp đường ra theo nước.
type Nguon interface {
	Nuoc() []NuocTT
	// Mo mở 1 đường ra MỚI ở nước cc (chữ HOA), IP ra KHÔNG nằm trong tranh. Tự đua vài máy, tự kiểm IP ra + nước thật.
	// Không được → *LoiMa.
	Mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error)
	LamMoi(ctx context.Context, ep bool) // tải lại danh sách nếu đã cũ (ep = tải ngay)
	// ThuTu trả các nước nên thử cho lựa chọn đặc biệt ma (ccRoblox, ccNgauNhien), tốt nhất đứng trước; không có boNuoc trong kết quả.
	ThuTu(ma, boNuoc string) []string
	// GhiTrang ghi lại kết quả thử mở 1 trang web (trang = "rbx") qua đường ra có thông tin tt.
	GhiTrang(tt TTLoiRa, trang string, ok bool)
	TT() map[string]any
	Close()
}

// LoiMa = lỗi có mã để web dịch / chọn câu báo.
type LoiMa struct {
	Ma  string `json:"ma"` // nuoc_la · het_may · het_ip_moi · qua_gio · mang · khong_may · sai_mk · sai_yc
	Loi string `json:"loi"`
}

func (e *LoiMa) Error() string { return e.Loi }

func loiMa(ma, loi string) *LoiMa { return &LoiMa{ma, loi} }

var (
	errKhongUDP   = errors.New("đường ra này không chuyển được UDP")
	errDich       = errors.New("đích không trả lời")
	errCam        = errors.New("địa chỉ không được phép")
	errKhongDuong = errors.New("chưa có đường ra")
)

// goiNgoai mở kết nối THẬT ra mạng nhà (tới máy VPN, tải danh sách…). Chế độ card mạng (tun) thay hàm này bằng bản gắn chặt vào card vật lý.
var goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
	d := net.Dialer{Timeout: 10 * time.Second, KeepAlive: 20 * time.Second}
	return d.DialContext(ctx, network, addr)
}

// torDiaChiRa trả về IP vật lý để Tor gắn OutboundBindAddress (nil = mặc định hệ thống).
var torDiaChiRa func() string

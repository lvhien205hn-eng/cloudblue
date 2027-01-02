// tun.go — ngăn xếp gVisor làm đầu bên kia của card ảo, bộ điều khiển đóng/mở card theo trạng thái máy "vps" và ghi card.json.
// 02/01r5 · #173
package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"sync"
	"sync/atomic"
	"time"

	_ "golang.org/x/crypto/x509roots/fallback"
	"gvisor.dev/gvisor/pkg/buffer"
	"gvisor.dev/gvisor/pkg/tcpip"
	"gvisor.dev/gvisor/pkg/tcpip/adapters/gonet"
	"gvisor.dev/gvisor/pkg/tcpip/header"
	"gvisor.dev/gvisor/pkg/tcpip/link/channel"
	"gvisor.dev/gvisor/pkg/tcpip/network/ipv4"
	"gvisor.dev/gvisor/pkg/tcpip/network/ipv6"
	"gvisor.dev/gvisor/pkg/tcpip/stack"
	"gvisor.dev/gvisor/pkg/tcpip/transport/icmp"
	"gvisor.dev/gvisor/pkg/tcpip/transport/tcp"
	"gvisor.dev/gvisor/pkg/tcpip/transport/udp"
	"gvisor.dev/gvisor/pkg/waiter"
)

const (
	tunNIC       = 1
	tunTenMay    = "vps"
	tunMTU       = 1500
	tunMaxTCP    = 4000
	tunMaxUDP    = 2000
	tunHanGoiTCP = 20 * time.Second
	tunHanImTCP  = 40 * time.Minute
	tunHanImUDP  = 90 * time.Second
	tunHanImDNS  = 15 * time.Second
	tunRcvWndTCP = 1 << 20
	tunMaxInFly  = 2048
)

var (
	tunIPv4     = netip.MustParseAddr("10.254.77.2")
	tunGWv4     = netip.MustParseAddr("10.254.77.1")
	tunPrefixV4 = netip.MustParsePrefix("10.254.77.2/24")
	tunMangV4   = netip.MustParsePrefix("10.254.77.0/24")
	tunIPv6     = netip.MustParseAddr("fd77:cb::2")
	tunGWv6     = netip.MustParseAddr("fd77:cb::1")
	tunPrefixV6 = netip.MustParsePrefix("fd77:cb::2/64")

	tunBuocThuLai = []time.Duration{
		5 * time.Second,
		15 * time.Second,
		30 * time.Second,
		60 * time.Second,
	}
)

// tunConfPhu đọc các trường riêng của chế độ tun từ conf.json.
type tunConfPhu struct {
	Thang []string `json:"thang"`
}

// cardTrangThai là cấu trúc JSON ghi ra <dir>/card.json cho chương trình điều khiển từ xa đọc.
type cardTrangThai struct {
	Bat     bool   `json:"bat"`
	IP      string `json:"ip"`
	IfIndex uint32 `json:"ifindex"`
	T       int64  `json:"t"`
	Loi     string `json:"loi"`
	PID     int    `json:"pid"`
}

func ghiCardJSON(dir string, tt cardTrangThai) {
	if dir == "" {
		return
	}
	if err := os.MkdirAll(dir, 0700); err != nil {
		return
	}
	b, err := json.Marshal(tt)
	if err != nil {
		return
	}
	p := filepath.Join(dir, "card.json")
	tmp := fmt.Sprintf("%s.tmp.%d", p, os.Getpid())
	if err := os.WriteFile(tmp, b, 0644); err != nil {
		return
	}
	if err := os.Rename(tmp, p); err != nil {
		_ = os.Remove(tmp)
	}
}

func laMulticastHoacBroadcast(a netip.Addr) bool {
	if !a.IsValid() {
		return true
	}
	a = a.Unmap()
	if a.IsMulticast() {
		return true
	}
	if a.Is4() {
		b := a.As4()
		if b[0] == 255 && b[1] == 255 && b[2] == 255 && b[3] == 255 {
			return true
		}
		if b[0] == 10 && b[1] == 254 && b[2] == 77 && b[3] == 255 {
			return true
		}
	}
	return false
}

// tunMangRieng: địa chỉ mạng nhà (RFC 1918) — máy khác trong mạng nội bộ, không phải Internet. Bật đổi IP không được làm mất đường tới đó.
func tunMangRieng(a netip.Addr) bool {
	a = a.Unmap()
	return a.Is4() && a.IsPrivate() && !tunMangV4.Contains(a)
}

// tunStack là ngăn xếp gVisor làm « đầu bên kia » của card mạng ảo.
type tunStack struct {
	st      *stack.Stack
	ep      *channel.Endpoint
	ql      *QuanLy
	dns     *boDNS
	log     func(string, ...any)
	tenMay  string
	tcpDang int64
	udpDang int64

	ctx    context.Context
	cancel context.CancelFunc
	dongO  sync.Once
}

func tunStackMoi(ql *QuanLy, dns *boDNS, mtu int, out func([]byte), logFn func(string, ...any)) (*tunStack, error) {
	if mtu <= 0 {
		mtu = tunMTU
	}
	if logFn == nil {
		logFn = func(string, ...any) {}
	}
	st := stack.New(stack.Options{
		Clock: dongHoMoi(),
		NetworkProtocols: []stack.NetworkProtocolFactory{
			ipv4.NewProtocol,
			ipv6.NewProtocol,
		},
		TransportProtocols: []stack.TransportProtocolFactory{
			tcp.NewProtocol,
			udp.NewProtocol,
			icmp.NewProtocol4,
			icmp.NewProtocol6,
		},
	})

	sack := tcpip.TCPSACKEnabled(true)
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &sack)
	mod := tcpip.TCPModerateReceiveBufferOption(true)
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &mod)
	rb := tcpip.TCPReceiveBufferSizeRangeOption{Min: 4 << 10, Default: 1 << 20, Max: 8 << 20}
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &rb)
	sb := tcpip.TCPSendBufferSizeRangeOption{Min: 4 << 10, Default: 512 << 10, Max: 4 << 20}
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &sb)
	cc := tcpip.CongestionControlOption("cubic")
	st.SetTransportProtocolOption(tcp.ProtocolNumber, &cc)

	ep := channel.New(2048, uint32(mtu), "")
	if e := st.CreateNIC(tunNIC, ep); e != nil {
		st.Close()
		return nil, fmt.Errorf("gVisor CreateNIC: %v", e)
	}
	if e := st.SetPromiscuousMode(tunNIC, true); e != nil {
		st.Close()
		return nil, fmt.Errorf("gVisor Promiscuous: %v", e)
	}
	if e := st.SetSpoofing(tunNIC, true); e != nil {
		st.Close()
		return nil, fmt.Errorf("gVisor Spoofing: %v", e)
	}

	_ = st.AddProtocolAddress(tunNIC, tcpip.ProtocolAddress{
		Protocol:          ipv4.ProtocolNumber,
		AddressWithPrefix: gvTienTo(tunGWv4, 24),
	}, stack.AddressProperties{})
	_ = st.AddProtocolAddress(tunNIC, tcpip.ProtocolAddress{
		Protocol:          ipv6.ProtocolNumber,
		AddressWithPrefix: gvTienTo(tunGWv6, 64),
	}, stack.AddressProperties{})

	st.SetRouteTable([]tcpip.Route{
		{Destination: header.IPv4EmptySubnet, NIC: tunNIC},
		{Destination: header.IPv6EmptySubnet, NIC: tunNIC},
	})

	ctx, cancel := context.WithCancel(context.Background())
	ts := &tunStack{
		st:     st,
		ep:     ep,
		ql:     ql,
		dns:    dns,
		log:    logFn,
		tenMay: tunTenMay,
		ctx:    ctx,
		cancel: cancel,
	}

	tcpFwd := tcp.NewForwarder(st, tunRcvWndTCP, tunMaxInFly, ts.xuLyTCP)
	st.SetTransportProtocolHandler(tcp.ProtocolNumber, tcpFwd.HandlePacket)
	gvGanUDP(st, ts.locUDP, ts.xuLyUDP)

	go gvVongRa(ctx, ep, out)
	return ts, nil
}

// In nạp 1 gói IP thô đọc từ Wintun vào ngăn xếp gVisor.
func (ts *tunStack) In(pkt []byte) {
	if len(pkt) < 20 {
		return
	}
	ver := pkt[0] >> 4
	switch ver {
	case 4:
		// Bỏ im lặng multicast 224.0.0.0/4 và broadcast 255.255.255.255 / 10.254.77.255.
		if pkt[16]&0xf0 == 0xe0 {
			return
		}
		if pkt[16] == 255 && pkt[17] == 255 && pkt[18] == 255 && pkt[19] == 255 {
			return
		}
		if pkt[16] == 10 && pkt[17] == 254 && pkt[18] == 77 && pkt[19] == 255 {
			return
		}
		p := stack.NewPacketBuffer(stack.PacketBufferOptions{
			Payload: buffer.MakeWithData(append([]byte(nil), pkt...)),
		})
		ts.ep.InjectInbound(ipv4.ProtocolNumber, p)
		p.DecRef()
	case 6:
		if len(pkt) < 40 {
			return
		}
		// Bỏ im lặng multicast IPv6 (ff00::/8).
		if pkt[24] == 0xff {
			return
		}
		p := stack.NewPacketBuffer(stack.PacketBufferOptions{
			Payload: buffer.MakeWithData(append([]byte(nil), pkt...)),
		})
		ts.ep.InjectInbound(ipv6.ProtocolNumber, p)
		p.DecRef()
	}
}

func (ts *tunStack) Close() {
	ts.dongO.Do(func() {
		ts.cancel()
		ts.ep.Close()
		ts.st.Close()
	})
}

func (ts *tunStack) xuLyTCP(r *tcp.ForwarderRequest) {
	dstIP, dstPort := gvDich(r.ID())

	// Hứng IPv6 để từ chối ngay (RST) → ứng dụng tự lùi về IPv4.
	if !dstIP.IsValid() || !dstIP.Is4() {
		r.Complete(true)
		return
	}
	if laMulticastHoacBroadcast(dstIP) {
		r.Complete(true)
		return
	}

	laDNS := dstPort == 53 && ts.dns != nil
	noiBo := tunMangRieng(dstIP)
	if !laDNS {
		if dstPort == 25 || tunMangV4.Contains(dstIP) || (diaChiCam(dstIP) && !noiBo) {
			r.Complete(true)
			return
		}
	}

	if atomic.AddInt64(&ts.tcpDang, 1) > tunMaxTCP {
		atomic.AddInt64(&ts.tcpDang, -1)
		r.Complete(true)
		return
	}

	go func() {
		defer atomic.AddInt64(&ts.tcpDang, -1)

		if laDNS {
			var wq waiter.Queue
			ep, err := r.CreateEndpoint(&wq)
			if err != nil {
				r.Complete(true)
				return
			}
			r.Complete(false)
			c := gonet.NewTCPConn(&wq, ep)
			ts.dns.PhucVuTCP(ts.ctx, c)
			return
		}

		if ts.ql == nil {
			r.Complete(true)
			return
		}
		dialCtx, cancel := context.WithTimeout(ts.ctx, tunHanGoiTCP)
		var dich net.Conn
		var err error
		if noiBo {
			dich, err = goiNgoai(dialCtx, "tcp4", netip.AddrPortFrom(dstIP, dstPort).String())
		} else {
			dich, err = ts.ql.Noi(dialCtx, ts.tenMay, dstIP.String(), dstPort)
		}
		cancel()
		if err != nil {
			r.Complete(true)
			return
		}

		var wq waiter.Queue
		ep, errEp := r.CreateEndpoint(&wq)
		if errEp != nil {
			_ = dich.Close()
			r.Complete(true)
			return
		}
		r.Complete(false)

		c := gonet.NewTCPConn(&wq, ep)
		defer c.Close()
		defer dich.Close()
		cauHinhTCP(dich)
		chuyenHaiChieu(c, dich, tunHanImTCP)
	}()
}

// locUDP quyết định trước khi tạo endpoint UDP:
// boQua=true → bỏ im lặng; tuChoi=true → để gVisor gửi ICMP unreachable.
func (ts *tunStack) locUDP(id stack.TransportEndpointID) (boQua, tuChoi bool) {
	dstIP, dstPort := gvDich(id)

	if !dstIP.IsValid() || laMulticastHoacBroadcast(dstIP) {
		return true, false
	}
	if !dstIP.Is4() {
		return false, true
	}
	// Cổng 53 (bất kỳ đích nào) → bộ DNS ở mục E.
	if dstPort == 53 && ts.dns != nil {
		if atomic.LoadInt64(&ts.udpDang) >= tunMaxUDP {
			return false, true
		}
		return false, false
	}
	// Cổng 443 (QUIC) → LUÔN từ chối bằng ICMP unreachable để trình duyệt dùng TCP.
	if dstPort == 443 {
		return false, true
	}
	if dstPort == 25 || tunMangV4.Contains(dstIP) || (diaChiCam(dstIP) && !tunMangRieng(dstIP)) {
		return false, true
	}
	if atomic.LoadInt64(&ts.udpDang) >= tunMaxUDP {
		return false, true
	}
	if tunMangRieng(dstIP) {
		return false, false
	}
	// Nếu không có đường UDP (đang tắt / dùng Tor) và ngat=true → từ chối bằng ICMP unreachable ngay.
	if ts.ql != nil {
		tt := ts.ql.TTMay(ts.tenMay)
		if tt.Ngat && (tt.Trang != "dang" || tt.Loai == "tor") {
			return false, true
		}
	}
	return false, false
}

func (ts *tunStack) xuLyUDP(r *udp.ForwarderRequest) {
	dstIP, dstPort := gvDich(r.ID())

	if atomic.AddInt64(&ts.udpDang, 1) > tunMaxUDP {
		atomic.AddInt64(&ts.udpDang, -1)
		return
	}

	var wq waiter.Queue
	ep, err := r.CreateEndpoint(&wq)
	if err != nil {
		atomic.AddInt64(&ts.udpDang, -1)
		return
	}
	c := gvNewUDPConn(ts.st, &wq, ep)

	go func() {
		defer atomic.AddInt64(&ts.udpDang, -1)
		defer c.Close()

		if dstPort == 53 && ts.dns != nil {
			ts.phienDNSUDP(c)
			return
		}
		ts.phienUDPThuong(c, netip.AddrPortFrom(dstIP, dstPort))
	}()
}

func (ts *tunStack) phienDNSUDP(c net.Conn) {
	buf := make([]byte, 4096)
	var wmu sync.Mutex
	var wg sync.WaitGroup
	sem := make(chan struct{}, 16)
	for {
		_ = c.SetReadDeadline(time.Now().Add(tunHanImDNS))
		n, err := c.Read(buf)
		if err != nil {
			break
		}
		if n < 12 {
			continue
		}
		q := append([]byte(nil), buf[:n]...)
		select {
		case sem <- struct{}{}:
		case <-ts.ctx.Done():
			wg.Wait()
			return
		}
		wg.Add(1)
		go func(goi []byte) {
			defer wg.Done()
			defer func() { <-sem }()
			resp := ts.dns.XuLy(ts.ctx, goi)
			if len(resp) > 0 {
				wmu.Lock()
				_ = c.SetWriteDeadline(time.Now().Add(5 * time.Second))
				_, _ = c.Write(resp)
				wmu.Unlock()
			}
		}(q)
	}
	wg.Wait()
}

func (ts *tunStack) phienUDPThuong(c net.Conn, ap netip.AddrPort) {
	if ts.ql == nil {
		return
	}
	noiBo := tunMangRieng(ap.Addr())
	var up net.Conn
	err := errKhongDuong
	if !noiBo {
		up, err = ts.ql.NoiUDP(ts.tenMay, ap)
	}
	if err != nil {
		if errors.Is(err, errKhongUDP) || errors.Is(err, errKhongDuong) {
			if !noiBo && ts.ql.TTMay(ts.tenMay).Ngat {
				return
			}
			dctx, cancel := context.WithTimeout(ts.ctx, 5*time.Second)
			up, err = goiNgoai(dctx, "udp4", ap.String())
			cancel()
			if err != nil {
				return
			}
		} else {
			return
		}
	}
	defer up.Close()

	var hoatCuoi int64
	atomic.StoreInt64(&hoatCuoi, time.Now().UnixNano())

	done := make(chan struct{})
	var dongOnce sync.Once
	dong := func() {
		dongOnce.Do(func() {
			close(done)
			_ = c.Close()
			_ = up.Close()
		})
	}
	defer dong()

	// Đóng phiên nếu im lặng quá 90 giây hoặc khi tunStack đóng.
	go func() {
		tk := time.NewTicker(5 * time.Second)
		defer tk.Stop()
		for {
			select {
			case <-done:
				return
			case <-ts.ctx.Done():
				dong()
				return
			case now := <-tk.C:
				last := time.Unix(0, atomic.LoadInt64(&hoatCuoi))
				if now.Sub(last) >= tunHanImUDP {
					dong()
					return
				}
			}
		}
	}()

	var wg sync.WaitGroup
	wg.Add(2)
	chep := func(dst, src net.Conn) {
		defer wg.Done()
		defer dong()
		buf := make([]byte, 65536)
		for {
			_ = src.SetReadDeadline(time.Now().Add(tunHanImUDP))
			n, err := src.Read(buf)
			if n > 0 {
				atomic.StoreInt64(&hoatCuoi, time.Now().UnixNano())
				if _, werr := dst.Write(buf[:n]); werr != nil {
					return
				}
			}
			if err != nil {
				return
			}
		}
	}
	go chep(up, c)
	go chep(c, up)
	wg.Wait()
}

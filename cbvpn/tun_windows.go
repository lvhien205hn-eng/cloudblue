// tun_windows.go — chế độ card mạng ảo Wintun cho VPS Windows: mở/đóng card, cài IP/đường/DNS bằng winipcfg, gắn chặt goiNgoai & Tor vào card vật lý.
// 02/01r5 · #173
//go:build windows

package main

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"net"
	"net/netip"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
	"unsafe"

	"golang.org/x/sys/windows"
	"golang.zx2c4.com/wintun"
	"golang.zx2c4.com/wireguard/windows/tunnel/winipcfg"
)

const (
	tunTenCard      = "CloudBlue IP"
	tunLoaiCard     = "CloudBlue"
	tunRingSize     = 4 << 20 // 4 MiB
	tunMetricCoDinh = 3
	ipUnicastIF     = 31 // Winsock IP_UNICAST_IF
)

// GUID cố định để Windows không đẻ thêm « Network 2, 3… » mỗi lần bật lại.
var tunCardGUID = windows.GUID{
	Data1: 0x43425650,
	Data2: 0x4e54,
	Data3: 0x4e77,
	Data4: [8]byte{0x91, 0x77, 0xcb, 0x01, 0x02, 0x20, 0x27, 0x01},
}

var (
	tunDuongV4Nua1 = netip.MustParsePrefix("0.0.0.0/1")
	tunDuongV4Nua2 = netip.MustParsePrefix("128.0.0.0/1")
	tunDuongV6Nua1 = netip.MustParsePrefix("::/1")
	tunDuongV6Nua2 = netip.MustParsePrefix("8000::/1")
)

// ttCardVatLy lưu thông tin card mạng vật lý dùng để ra ngoài trực tiếp.
type ttCardVatLy struct {
	IP      netip.Addr
	IfIndex uint32
	LUID    winipcfg.LUID
	DNS     []string
}

type boCardVatLy struct {
	mu           sync.RWMutex
	tt           ttCardVatLy
	luidAo       winipcfg.LUID
	khiDoiIP     func(cu, moi string)
	log          func(string, ...any)
	lanDoGanNhat time.Time
}

func boCardVatLyMoi(logFn func(string, ...any), khiDoiIP func(cu, moi string)) *boCardVatLy {
	if logFn == nil {
		logFn = func(string, ...any) {}
	}
	b := &boCardVatLy{
		log:      logFn,
		khiDoiIP: khiDoiIP,
	}
	b.CapNhat(true)
	return b
}

func (b *boCardVatLy) datLUIDAo(luid winipcfg.LUID) {
	b.mu.Lock()
	b.luidAo = luid
	b.mu.Unlock()
}

func (b *boCardVatLy) Lay() ttCardVatLy {
	b.mu.RLock()
	tt := b.tt
	if len(tt.DNS) > 0 {
		cp := make([]string, len(tt.DNS))
		copy(cp, tt.DNS)
		tt.DNS = cp
	}
	b.mu.RUnlock()
	return tt
}

func (b *boCardVatLy) IP() string {
	tt := b.Lay()
	if !tt.IP.IsValid() {
		return ""
	}
	return tt.IP.String()
}

func (b *boCardVatLy) DNS() []string {
	return b.Lay().DNS
}

// CapNhat dò lại card vật lý đang Up, có gateway IPv4, metric IPv4 nhỏ nhất, không phải card ảo / loopback.
func (b *boCardVatLy) CapNhat(ep bool) bool {
	b.mu.Lock()
	if !ep && time.Since(b.lanDoGanNhat) < 2*time.Second {
		b.mu.Unlock()
		return false
	}
	b.lanDoGanNhat = time.Now()
	luidAo := b.luidAo
	b.mu.Unlock()

	moi, ok := timCardVatLy(luidAo)
	if !ok {
		return false
	}

	b.mu.Lock()
	ipCu := ""
	if b.tt.IP.IsValid() {
		ipCu = b.tt.IP.String()
	}
	ipMoi := moi.IP.String()
	doiIP := ipCu != ipMoi || b.tt.IfIndex != moi.IfIndex
	b.tt = moi
	b.mu.Unlock()

	if doiIP {
		b.log("tun: card vật lý ifindex=%d (DNS=%d)", moi.IfIndex, len(moi.DNS))
		if ipCu != "" && ipCu != ipMoi && b.khiDoiIP != nil {
			go b.khiDoiIP(ipCu, ipMoi)
		}
	}
	return doiIP
}

func timCardVatLy(luidAo winipcfg.LUID) (ttCardVatLy, bool) {
	ds, err := winipcfg.GetAdaptersAddresses(windows.AF_UNSPEC, winipcfg.GAAFlagIncludeGateways)
	if err != nil {
		return ttCardVatLy{}, false
	}
	var chon ttCardVatLy
	coChon := false
	metricNhoNhat := uint32(0xffffffff)

	for _, a := range ds {
		if a == nil {
			continue
		}
		if a.OperStatus != winipcfg.IfOperStatusUp {
			continue
		}
		if a.IfType == winipcfg.IfTypeSoftwareLoopback {
			continue
		}
		if luidAo != 0 && a.LUID == luidAo {
			continue
		}
		ten := a.FriendlyName()
		if strings.EqualFold(ten, tunTenCard) {
			continue
		}

		// Phải có gateway IPv4 hợp lệ (khác 0.0.0.0).
		coGW := false
		for gw := a.FirstGatewayAddress; gw != nil; gw = gw.Next {
			if ip, ok := sockAddrV4(gw.Address.IP()); ok && !ip.IsUnspecified() {
				coGW = true
				break
			}
		}
		if !coGW {
			continue
		}

		// Tìm địa chỉ unicast IPv4 không phải loopback / link-local / mạng card ảo.
		var ipChon netip.Addr
		for ua := a.FirstUnicastAddress; ua != nil; ua = ua.Next {
			ip, ok := sockAddrV4(ua.Address.IP())
			if !ok || ip.IsLoopback() || ip.IsLinkLocalUnicast() || ip.IsUnspecified() {
				continue
			}
			if tunMangV4.Contains(ip) {
				continue
			}
			ipChon = ip
			break
		}
		if !ipChon.IsValid() {
			continue
		}

		// Lấy danh sách DNS IPv4 của card này.
		var dnsList []string
		daCoDNS := make(map[string]bool)
		for da := a.FirstDNSServerAddress; da != nil; da = da.Next {
			ip, ok := sockAddrV4(da.Address.IP())
			if !ok || ip.IsUnspecified() || tunMangV4.Contains(ip) {
				continue
			}
			s := ip.String()
			if !daCoDNS[s] {
				daCoDNS[s] = true
				dnsList = append(dnsList, s)
			}
		}

		metric := a.Ipv4Metric
		if !coChon || metric < metricNhoNhat {
			coChon = true
			metricNhoNhat = metric
			chon = ttCardVatLy{
				IP:      ipChon,
				IfIndex: a.IfIndex,
				LUID:    a.LUID,
				DNS:     dnsList,
			}
		}
	}
	return chon, coChon
}

func sockAddrV4(ip net.IP) (netip.Addr, bool) {
	if ip == nil {
		return netip.Addr{}, false
	}
	v4 := ip.To4()
	if v4 == nil {
		return netip.Addr{}, false
	}
	var arr [4]byte
	copy(arr[:], v4)
	return netip.AddrFrom4(arr), true
}

func ganUnicastIF(ifIndex uint32) func(network, address string, c syscall.RawConn) error {
	return func(network, _ string, c syscall.RawConn) error {
		if ifIndex == 0 {
			return nil
		}
		if strings.HasSuffix(network, "6") {
			return nil
		}
		var b [4]byte
		binary.BigEndian.PutUint32(b[:], ifIndex)
		val := int(*(*uint32)(unsafe.Pointer(&b[0])))
		var sockErr error
		if err := c.Control(func(fd uintptr) {
			sockErr = windows.SetsockoptInt(windows.Handle(fd), windows.IPPROTO_IP, ipUnicastIF, val)
		}); err != nil {
			return err
		}
		return sockErr
	}
}

// dialTrucTiepVatLy quay số trực tiếp tới địa chỉ IP (không phân giải tên miền) gắn chặt card vật lý.
func (b *boCardVatLy) dialTrucTiepVatLy(ctx context.Context, network, addr string) (net.Conn, error) {
	tt := b.Lay()
	d := net.Dialer{
		Timeout:   10 * time.Second,
		KeepAlive: 20 * time.Second,
	}
	nw := network
	if tt.IP.IsValid() && tt.IfIndex != 0 {
		ip4 := net.IP(tt.IP.AsSlice())
		switch {
		case strings.HasPrefix(network, "tcp"):
			if network == "tcp" {
				nw = "tcp4"
			}
			if nw == "tcp4" {
				d.LocalAddr = &net.TCPAddr{IP: ip4}
				d.Control = ganUnicastIF(tt.IfIndex)
			}
		case strings.HasPrefix(network, "udp"):
			if network == "udp" {
				nw = "udp4"
			}
			if nw == "udp4" {
				d.LocalAddr = &net.UDPAddr{IP: ip4}
				d.Control = ganUnicastIF(tt.IfIndex)
			}
		}
	}
	conn, err := d.DialContext(ctx, nw, addr)
	if err != nil {
		// Lỗi kết nối → dò lại card vật lý phòng trường hợp đổi mạng / đổi IP.
		go b.CapNhat(false)
	}
	return conn, err
}

// GoiNgoai thay cho biến toàn cục goiNgoai ở chế độ tun: tự phân giải tên miền bằng DNS của card vật lý rồi gắn IP + IP_UNICAST_IF.
func (b *boCardVatLy) GoiNgoai(ctx context.Context, network, addr string) (net.Conn, error) {
	tt := b.Lay()
	if !tt.IP.IsValid() || tt.IfIndex == 0 {
		d := net.Dialer{Timeout: 10 * time.Second, KeepAlive: 20 * time.Second}
		conn, err := d.DialContext(ctx, network, addr)
		if err != nil {
			go b.CapNhat(false)
		}
		return conn, err
	}

	host, port, err := net.SplitHostPort(addr)
	if err != nil {
		return b.dialTrucTiepVatLy(ctx, network, addr)
	}
	if _, err := netip.ParseAddr(host); err == nil {
		return b.dialTrucTiepVatLy(ctx, network, addr)
	}

	// Tên miền → tự phân giải qua DNS của card vật lý, không đi qua card ảo.
	ips, err := b.phanGiaiVatLy(ctx, host)
	if err != nil || len(ips) == 0 {
		go b.CapNhat(false)
		if err == nil {
			err = errors.New("không phân giải được tên miền qua card vật lý")
		}
		return nil, err
	}

	var loiCuoi error
	for i, ip := range ips {
		if i >= 3 {
			break
		}
		conn, err := b.dialTrucTiepVatLy(ctx, network, net.JoinHostPort(ip.String(), port))
		if err == nil {
			return conn, nil
		}
		loiCuoi = err
		if ctx.Err() != nil {
			break
		}
	}
	return nil, loiCuoi
}

func (b *boCardVatLy) phanGiaiVatLy(ctx context.Context, host string) ([]netip.Addr, error) {
	ds := b.DNS()
	if len(ds) == 0 {
		ds = []string{"1.1.1.1", "8.8.8.8"}
	}
	if len(ds) > 2 {
		ds = ds[:2]
	}

	var loiCuoi error
	for _, sv := range ds {
		svAddr := net.JoinHostPort(sv, "53")
		r := &net.Resolver{
			PreferGo: true,
			Dial: func(dctx context.Context, nw, _ string) (net.Conn, error) {
				if strings.HasPrefix(nw, "tcp") {
					return b.dialTrucTiepVatLy(dctx, "tcp4", svAddr)
				}
				return b.dialTrucTiepVatLy(dctx, "udp4", svAddr)
			},
		}
		lctx, cancel := context.WithTimeout(ctx, 2*time.Second)
		as, err := r.LookupNetIP(lctx, "ip4", host)
		cancel()
		if err == nil && len(as) > 0 {
			out := make([]netip.Addr, 0, len(as))
			for _, a := range as {
				u := a.Unmap()
				if u.Is4() {
					out = append(out, u)
				}
			}
			if len(out) > 0 {
				return out, nil
			}
		}
		loiCuoi = err
		if ctx.Err() != nil {
			break
		}
	}
	if loiCuoi == nil {
		loiCuoi = errors.New("không tìm thấy địa chỉ IPv4")
	}
	return nil, loiCuoi
}

// cardWintun giữ phiên Wintun + gVisor đang mở.
type cardWintun struct {
	adapter *wintun.Adapter
	luid    winipcfg.LUID
	coV6    bool
	v6Hop   netip.Addr
	ts      *tunStack

	sessMu   sync.RWMutex
	session  wintun.Session
	sessDong bool

	dangDoc bool  // vòng đọc gói đã chạy
	dungDoc int32 // 1 = vòng đọc phải thoát
	docXong chan struct{}
	dongO   sync.Once
}

// tunThuLai: card vừa tạo, Windows có thể chưa nhận ra → lỗi « không tìm thấy » thì thử lại tối đa 3 giây.
func tunThuLai(fn func() error) error {
	var err error
	for i := 0; i < 15; i++ {
		if err = fn(); err == nil || !(errors.Is(err, windows.ERROR_NOT_FOUND) || errors.Is(err, windows.ERROR_FILE_NOT_FOUND)) {
			return err
		}
		time.Sleep(200 * time.Millisecond)
	}
	return err
}

// tunTuongLua: tường lửa Windows bỏ mất gói ICMP « cổng không mở » mà card ảo trả về khi từ chối QUIC (UDP 443), làm trình duyệt
// phải chờ hết giờ mới dùng đường thường. Cho phép đúng loại gói đó, chỉ với địa chỉ của card ảo (đã thử thật trên Server 2022: 5 giây → 0,5 ms).
var tunTuongLuaO sync.Once

func tunTuongLua(logFn func(string, ...any)) {
	netsh := "netsh.exe"
	if d, err := windows.GetSystemDirectory(); err == nil {
		netsh = filepath.Join(d, "netsh.exe")
	}
	chay := func(a ...string) error {
		ctx, huy := context.WithTimeout(context.Background(), 15*time.Second)
		defer huy()
		c := exec.CommandContext(ctx, netsh, append([]string{"advfirewall", "firewall"}, a...)...)
		c.SysProcAttr = &syscall.SysProcAttr{HideWindow: true, CreationFlags: windows.CREATE_NO_WINDOW}
		return c.Run()
	}
	ten := "name=" + tunTenCard
	if chay("show", "rule", ten) == nil {
		return
	}
	if err := chay("add", "rule", ten, "dir=in", "action=allow", "protocol=icmpv4:3,3", "localip="+tunIPv4.String()); err != nil && logFn != nil {
		logFn("tun: không thêm được luật tường lửa: %v", err)
	}
}

func moCardWintun(ql *QuanLy, dns *boDNS, logFn func(string, ...any)) (*cardWintun, error) {
	tunTuongLuaO.Do(func() { go tunTuongLua(logFn) })
	// Bước 1: tạo card ảo Wintun (tên cố định, loại cố định, GUID cố định).
	guid := tunCardGUID
	adapter, err := wintun.CreateAdapter(tunTenCard, tunLoaiCard, &guid)
	if err != nil {
		return nil, fmt.Errorf("không tạo được card mạng ảo (cần quyền quản trị và tệp wintun.dll): %w", err)
	}

	cw := &cardWintun{
		adapter: adapter,
		luid:    winipcfg.LUID(adapter.LUID()),
		docXong: make(chan struct{}),
	}

	// Nếu lỗi giữa chừng ở bất kỳ bước nào → gỡ sạch mọi thứ đã tạo.
	ok := false
	defer func() {
		if !ok {
			cw.Dong()
		}
	}()

	// Bước 2: cấu hình card. TẮT dò trùng địa chỉ (DadTransmits = 0) TRƯỚC khi gán IP, không thì IP nằm « tạm » vài giây và ứng dụng
	// chưa dùng được. Card vừa tạo có thể chưa hiện ra với Windows → lỗi « không tìm thấy » thì thử lại.
	err = tunThuLai(func() error {
		i4, e := cw.luid.IPInterface(windows.AF_INET)
		if e != nil {
			return e
		}
		i4.RouterDiscoveryBehavior = winipcfg.RouterDiscoveryDisabled
		i4.DadTransmits = 0
		i4.ManagedAddressConfigurationSupported = false
		i4.OtherStatefulConfigurationSupported = false
		i4.UseAutomaticMetric = false
		i4.Metric = tunMetricCoDinh
		i4.NLMTU = tunMTU
		i4.SitePrefixLength = 0
		return i4.Set()
	})
	if err != nil {
		return nil, fmt.Errorf("không đặt được metric/MTU IPv4 cho card ảo: %w", err)
	}
	err = tunThuLai(func() error {
		return cw.luid.SetIPAddressesForFamily(windows.AF_INET, []netip.Prefix{tunPrefixV4})
	})
	if err != nil {
		return nil, fmt.Errorf("không đặt được địa chỉ IPv4 cho card ảo: %w", err)
	}
	if err := tunThuLai(func() error { return cw.luid.SetDNS(windows.AF_INET, []netip.Addr{tunGWv4}, nil) }); err != nil {
		return nil, fmt.Errorf("không đặt được DNS cho card ảo: %w", err)
	}

	// IPv6: nếu máy có IPv6 thì gắn fd77:cb::2/64 để hứng rồi từ chối (máy tắt IPv6 → bỏ qua, không lỗi).
	if i6, e := cw.luid.IPInterface(windows.AF_INET6); e == nil {
		i6.RouterDiscoveryBehavior = winipcfg.RouterDiscoveryDisabled
		i6.DadTransmits = 0
		i6.ManagedAddressConfigurationSupported = false
		i6.OtherStatefulConfigurationSupported = false
		i6.UseAutomaticMetric = false
		i6.Metric = tunMetricCoDinh
		i6.NLMTU = tunMTU
		_ = i6.Set()
		if e := cw.luid.SetIPAddressesForFamily(windows.AF_INET6, []netip.Prefix{tunPrefixV6}); e == nil {
			cw.coV6 = true
		}
	}

	// Bước 3: khởi động vòng gói tin Wintun (ring 4 MiB) + ngăn xếp gVisor.
	sess, err := adapter.StartSession(tunRingSize)
	if err != nil {
		return nil, fmt.Errorf("không mở được phiên Wintun: %w", err)
	}
	cw.session = sess

	ts, err := tunStackMoi(ql, dns, tunMTU, cw.guiGoiRa, logFn)
	if err != nil {
		return nil, fmt.Errorf("không khởi tạo được ngăn xếp mạng ảo: %w", err)
	}
	cw.ts = ts

	cw.dangDoc = true
	go cw.vongDocGoi()

	// Bước 4 (SAU CÙNG): thêm đường định tuyến 0.0.0.0/1 và 128.0.0.0/1 qua 10.254.77.1 (và IPv6 nếu bật).
	if err := tunThuLai(func() error { return cw.luid.AddRoute(tunDuongV4Nua1, tunGWv4, 0) }); err != nil {
		return nil, fmt.Errorf("không thêm được đường mạng 0.0.0.0/1: %w", err)
	}
	if err := tunThuLai(func() error { return cw.luid.AddRoute(tunDuongV4Nua2, tunGWv4, 0) }); err != nil {
		return nil, fmt.Errorf("không thêm được đường mạng 128.0.0.0/1: %w", err)
	}
	if cw.coV6 {
		hop := tunGWv6
		if err := cw.luid.AddRoute(tunDuongV6Nua1, hop, 0); err != nil {
			hop = netip.IPv6Unspecified()
			if err2 := cw.luid.AddRoute(tunDuongV6Nua1, hop, 0); err2 != nil {
				cw.coV6 = false
			}
		}
		if cw.coV6 {
			cw.v6Hop = hop
			if err := cw.luid.AddRoute(tunDuongV6Nua2, hop, 0); err != nil {
				_ = cw.luid.DeleteRoute(tunDuongV6Nua1, hop)
				cw.coV6 = false
			}
		}
	}

	ok = true
	return cw, nil
}

func (c *cardWintun) guiGoiRa(pkt []byte) {
	if len(pkt) == 0 {
		return
	}
	c.sessMu.RLock()
	if c.sessDong {
		c.sessMu.RUnlock()
		return
	}
	buf, err := c.session.AllocateSendPacket(len(pkt))
	if err == nil {
		copy(buf, pkt)
		c.session.SendPacket(buf)
	}
	c.sessMu.RUnlock()
}

func (c *cardWintun) vongDocGoi() {
	defer close(c.docXong)
	ev := c.session.ReadWaitEvent()
	for atomic.LoadInt32(&c.dungDoc) == 0 {
		pkt, err := c.session.ReceivePacket()
		if err == nil {
			c.ts.In(pkt)
			c.session.ReleaseReceivePacket(pkt)
			continue
		}
		if !errors.Is(err, windows.ERROR_NO_MORE_ITEMS) {
			return
		}
		_, _ = windows.WaitForSingleObject(ev, 100)
	}
}

// Dong gỡ sạch theo thứ tự ngược lúc mở: gỡ đường → dừng vòng gói tin + gVisor → đóng card.
func (c *cardWintun) Dong() {
	c.dongO.Do(func() {
		// 1. Gỡ đường mạng trước.
		if c.luid != 0 {
			_ = c.luid.DeleteRoute(tunDuongV4Nua1, tunGWv4)
			_ = c.luid.DeleteRoute(tunDuongV4Nua2, tunGWv4)
			if c.coV6 {
				_ = c.luid.DeleteRoute(tunDuongV6Nua1, c.v6Hop)
				_ = c.luid.DeleteRoute(tunDuongV6Nua2, c.v6Hop)
			}
			_ = c.luid.FlushRoutes(windows.AF_INET)
			_ = c.luid.FlushRoutes(windows.AF_INET6)
		}

		// 2. Dừng vòng gói tin và đóng gVisor. PHẢI chờ vòng đọc thoát hẳn rồi mới End(): End() trả vùng nhớ dùng chung,
		// còn ai đang đọc là sập cả tiến trình. Không thoát kịp (không nên xảy ra) → bỏ End(), đóng card vẫn dọn được.
		c.sessMu.Lock()
		c.sessDong = true // từ đây guiGoiRa không đụng phiên nữa
		c.sessMu.Unlock()
		if c.dangDoc {
			atomic.StoreInt32(&c.dungDoc, 1)
			select {
			case <-c.docXong:
				c.session.End()
			case <-time.After(3 * time.Second):
			}
		} else if c.session != (wintun.Session{}) {
			c.session.End()
		}
		if c.ts != nil {
			c.ts.Close()
		}

		// 3. Xoá DNS / IP và đóng card Wintun.
		if c.luid != 0 {
			_ = c.luid.FlushDNS(windows.AF_INET)
			_ = c.luid.FlushIPAddresses(windows.AF_INET)
			_ = c.luid.FlushIPAddresses(windows.AF_INET6)
		}
		if c.adapter != nil {
			_ = c.adapter.Close()
		}
	})
}

// tunBoDieuKhien vận hành vòng 300ms đóng/mở card, xoá đệm DNS khi đổi IP, dò lại card vật lý và ghi card.json.
type tunBoDieuKhien struct {
	dir   string
	ql    *QuanLy
	dns   *boDNS
	vatLy *boCardVatLy
	log   func(string, ...any)

	ctx    context.Context
	cancel context.CancelFunc
	xong   chan struct{}

	mu        sync.Mutex
	card      *cardWintun
	loiCard   string
	lanLoi    int
	thuLaiSau time.Time
	ipMayCu   string
	ccMayCu   string
}

func tunDieuKhienChay(parent context.Context, dir string, ql *QuanLy, dns *boDNS, vatLy *boCardVatLy, logFn func(string, ...any)) *tunBoDieuKhien {
	ctx, cancel := context.WithCancel(parent)
	d := &tunBoDieuKhien{
		dir:    dir,
		ql:     ql,
		dns:    dns,
		vatLy:  vatLy,
		log:    logFn,
		ctx:    ctx,
		cancel: cancel,
		xong:   make(chan struct{}),
	}
	d.ghiTrangThai(false)
	go d.vongChay()
	return d
}

func (d *tunBoDieuKhien) ghiTrangThai(tatEm bool) {
	d.mu.Lock()
	bat := !tatEm && d.card != nil
	loi := d.loiCard
	if tatEm {
		loi = ""
	}
	d.mu.Unlock()

	vl := d.vatLy.Lay()
	ipStr := ""
	if vl.IP.IsValid() {
		ipStr = vl.IP.String()
	}
	ghiCardJSON(d.dir, cardTrangThai{
		Bat:     bat,
		IP:      ipStr,
		IfIndex: vl.IfIndex,
		T:       time.Now().Unix(),
		Loi:     loi,
		PID:     os.Getpid(),
	})
}

func (d *tunBoDieuKhien) vongChay() {
	defer close(d.xong)

	tk300 := time.NewTicker(300 * time.Millisecond)
	tk1s := time.NewTicker(1 * time.Second)
	tk5s := time.NewTicker(5 * time.Second)
	tk10s := time.NewTicker(10 * time.Second)
	defer tk300.Stop()
	defer tk1s.Stop()
	defer tk5s.Stop()
	defer tk10s.Stop()

	for {
		select {
		case <-d.ctx.Done():
			d.dongCardNeuMo()
			d.ghiTrangThai(true)
			return
		case <-tk300.C:
			d.buoc300ms()
		case <-tk1s.C:
			d.kiemDoiIP()
		case <-tk5s.C:
			d.ghiTrangThai(false)
		case <-tk10s.C:
			if d.vatLy.CapNhat(false) {
				d.ghiTrangThai(false)
			}
		}
	}
}

func (d *tunBoDieuKhien) buoc300ms() {
	tt := d.ql.TTMay(tunTenMay)
	d.mu.Lock()
	dangMo := d.card != nil
	thuLaiSau := d.thuLaiSau
	d.mu.Unlock()

	// B. on=true và (trang=="dang" hoặc ngat=true hoặc card đang mở) → card phải mở; on=false → đóng card.
	canMo := tt.On && (tt.Trang == "dang" || tt.Ngat || dangMo)

	if canMo && !dangMo {
		if !thuLaiSau.IsZero() && time.Now().Before(thuLaiSau) {
			return
		}
		// Dò lại card vật lý trước khi mở card ảo để chắc chắn có IP/ifindex đúng.
		d.vatLy.CapNhat(true)
		cw, err := moCardWintun(d.ql, d.dns, d.log)
		if err != nil {
			d.mu.Lock()
			idx := d.lanLoi
			if idx >= len(tunBuocThuLai) {
				idx = len(tunBuocThuLai) - 1
			}
			cho := tunBuocThuLai[idx]
			d.lanLoi++
			d.thuLaiSau = time.Now().Add(cho)
			d.loiCard = "Không mở được card mạng ảo: " + err.Error()
			d.mu.Unlock()
			d.log("tun: lỗi mở card ảo (thử lại sau %v): %v", cho, err)
			d.ghiTrangThai(false)
			return
		}
		d.vatLy.datLUIDAo(cw.luid)
		d.mu.Lock()
		d.card = cw
		d.loiCard = ""
		d.lanLoi = 0
		d.thuLaiSau = time.Time{}
		d.mu.Unlock()
		d.log("tun: đã mở card mạng ảo %s", tunTenCard)
		d.ghiTrangThai(false)
		return
	}

	if !canMo && dangMo {
		d.dongCardNeuMo()
		d.mu.Lock()
		d.loiCard = ""
		d.lanLoi = 0
		d.thuLaiSau = time.Time{}
		d.mu.Unlock()
		d.log("tun: đã đóng card mạng ảo %s", tunTenCard)
		d.ghiTrangThai(false)
	}
}

func (d *tunBoDieuKhien) kiemDoiIP() {
	tt := d.ql.TTMay(tunTenMay)
	d.mu.Lock()
	doi := tt.IP != d.ipMayCu || tt.CC != d.ccMayCu
	d.ipMayCu = tt.IP
	d.ccMayCu = tt.CC
	d.mu.Unlock()
	if doi {
		d.dns.XoaDem()
	}
}

func (d *tunBoDieuKhien) dongCardNeuMo() {
	d.mu.Lock()
	cw := d.card
	d.card = nil
	d.mu.Unlock()
	if cw != nil {
		cw.Dong()
		d.vatLy.datLUIDAo(0)
	}
}

func (d *tunBoDieuKhien) Dung() {
	d.cancel()
	select {
	case <-d.xong:
	case <-time.After(2500 * time.Millisecond):
		d.dongCardNeuMo()
		d.ghiTrangThai(true)
	}
}

func docConfTunPhu(path string) tunConfPhu {
	var p tunConfPhu
	b, err := os.ReadFile(path)
	if err != nil {
		return p
	}
	_ = json.Unmarshal(b, &p)
	return p
}

// lenhTun chạy « cbvpn tun -c conf.json » trên Windows.
func lenhTun(args []string) {
	f := flag.NewFlagSet("tun", flag.ExitOnError)
	confPath := f.String("c", "conf.json", "tệp cấu hình JSON")
	_ = f.Parse(args)

	c, err := docConf(*confPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, "lỗi cấu hình:", err)
		os.Exit(2)
	}
	if !c.Tun {
		c.Tun = true
	}
	phu := docConfTunPhu(*confPath)

	nk := nhatKyMoi(c.Dir)
	defer nk.Close()

	var ng *nguonThat
	vatLy := boCardVatLyMoi(nk.Log, func(cu, moi string) {
		nk.Log("tun: đổi IP card vật lý, khởi động lại Tor")
		if ng != nil && ng.tor != nil {
			ng.tor.dungTatCa()
		}
	})

	goiNgoai = vatLy.GoiNgoai
	torDiaChiRa = vatLy.IP

	ng = nguonMoi(NguonConf{
		Dir:      c.Dir,
		Tor:      c.Tor,
		VPNGate:  c.VPNGate,
		TorOn:    c.TorOn,
		ToiDaTor: c.ToiDaTor,
	}, nk.Log)
	defer ng.Close()

	// Lưu lại để ghi log khi khởi động và gỡ card trước ql.Close() lúc tắt.
	sauKhiChay = func(ctx context.Context, conf Conf, ql *QuanLy, logFn func(string, ...any)) func() {
		dns := boDNSMoi(
			phu.Thang,
			func(dctx context.Context, host string, port uint16) (net.Conn, error) {
				return ql.Noi(dctx, tunTenMay, host, port)
			},
			vatLy.DNS,
			func(dctx context.Context, addr string) (net.Conn, error) {
				return goiNgoai(dctx, "udp4", addr)
			},
			logFn,
		)
		dk := tunDieuKhienChay(ctx, conf.Dir, ql, dns, vatLy, logFn)
		return func() {
			dk.Dung()
			dns.Close()
		}
	}
	defer func() {
		sauKhiChay = nil
	}()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if err := chayVoiNK(ctx, c, ng, nk); err != nil {
		fmt.Fprintln(os.Stderr, "lỗi chạy cbvpn tun:", err)
		os.Exit(1)
	}
}

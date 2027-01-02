package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"net/netip"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// fakeRemoteConn bọc net.Conn thật tới máy chủ test cục bộ nhưng khai báo RemoteAddr giả (IP công cộng hoặc IP nội bộ khi test chặn).
type fakeRemoteConn struct {
	net.Conn
	remote net.Addr
}

func (f *fakeRemoteConn) RemoteAddr() net.Addr { return f.remote }

func (f *fakeRemoteConn) CloseWrite() error {
	if cw, ok := f.Conn.(interface{ CloseWrite() error }); ok {
		return cw.CloseWrite()
	}
	return nil
}

// loiRaGia là LoiRa giả dùng trong test (không cần mạng ngoài).
type loiRaGia struct {
	tt          TTLoiRa
	targetAddr  string
	remoteByDom map[string]string // tên miền -> IP giả trả về trong RemoteAddr
	done        chan struct{}
	once        sync.Once
}

func (l *loiRaGia) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errors.New("đường ra đã đóng")
	default:
	}
	d := net.Dialer{Timeout: 5 * time.Second}
	c, err := d.DialContext(ctx, "tcp", l.targetAddr)
	if err != nil {
		return nil, fmt.Errorf("%w: %v", errDich, err)
	}
	ipStr := "198.51.100.99"
	if l.remoteByDom != nil {
		if ov, ok := l.remoteByDom[host]; ok {
			ipStr = ov
		}
	} else if ip := net.ParseIP(host); ip != nil {
		ipStr = host
	}
	// Gửi dòng định danh IP ra của đường hầm nếu cần? Không, để máy chủ test quyết định.
	return &fakeRemoteConn{
		Conn:   c,
		remote: &net.TCPAddr{IP: net.ParseIP(ipStr), Port: int(port)},
	}, nil
}

func (l *loiRaGia) DialUDP(ap netip.AddrPort) (net.Conn, error) {
	return nil, errKhongUDP
}

func (l *loiRaGia) TT() TTLoiRa           { return l.tt }
func (l *loiRaGia) Done() <-chan struct{} { return l.done }
func (l *loiRaGia) Close() {
	l.once.Do(func() { close(l.done) })
}

// nguonGia cấp các loiRaGia với IP khác nhau theo nước.
type nguonGia struct {
	mu          sync.Mutex
	ipsByCC     map[string][]string
	loaiByCC    map[string]string
	targetAddr  string
	remoteByDom map[string]string
	chanMo      bool // nếu true, Mo sẽ trả lỗi het_may
	treMo       time.Duration
	moHook      func(ctx context.Context, cc string) error
	daMo        []*loiRaGia
	lamMoiDem   int32
	nuocDS      []NuocTT
}

func nguonGiaMoi(targetAddr string) *nguonGia {
	return &nguonGia{
		ipsByCC: map[string][]string{
			"JP": {"203.0.113.1", "203.0.113.2", "203.0.113.3", "203.0.113.4"},
			"US": {"198.51.100.1", "198.51.100.2"},
			"DE": {"198.51.100.11", "198.51.100.12"},
		},
		loaiByCC: map[string]string{
			"JP": "vpn",
			"US": "vpn",
			"DE": "tor",
		},
		targetAddr: targetAddr,
		nuocDS: []NuocTT{
			{CC: "DE", Loai: "cham", Tor: 5},
			{CC: "JP", Loai: "nhanh", VPN: 4, Ms: 45, Mbps: 25},
			{CC: "US", Loai: "nhanh", VPN: 2, Ms: 90, Mbps: 18},
		},
	}
}

func (n *nguonGia) Nuoc() []NuocTT {
	n.mu.Lock()
	defer n.mu.Unlock()
	out := make([]NuocTT, len(n.nuocDS))
	copy(out, n.nuocDS)
	return out
}

func (n *nguonGia) Mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	n.mu.Lock()
	tre := n.treMo
	hook := n.moHook
	n.mu.Unlock()

	if tre > 0 {
		t := time.NewTimer(tre)
		select {
		case <-ctx.Done():
			t.Stop()
			return nil, ctx.Err()
		case <-t.C:
		}
	}
	if hook != nil {
		if err := hook(ctx, cc); err != nil {
			return nil, err
		}
	}

	n.mu.Lock()
	defer n.mu.Unlock()
	if n.chanMo {
		return nil, loiMa("het_may", "Không còn đường ra.")
	}
	ips, ok := n.ipsByCC[cc]
	if !ok || len(ips) == 0 {
		return nil, loiMa("nuoc_la", "Nước chưa hỗ trợ.")
	}
	var chon string
	for _, ip := range ips {
		if tranh == nil || !tranh[ip] {
			chon = ip
			break
		}
	}
	if chon == "" {
		return nil, loiMa("het_ip_moi", "Không còn IP mới ở nước này.")
	}
	loai := n.loaiByCC[cc]
	if loai == "" {
		loai = "vpn"
	}
	lr := &loiRaGia{
		tt: TTLoiRa{
			Loai: loai,
			Ten:  loai + ":" + chon,
			CC:   cc,
			IP:   chon,
			Ms:   35,
			Tu:   time.Now(),
		},
		targetAddr:  n.targetAddr,
		remoteByDom: n.remoteByDom,
		done:        make(chan struct{}),
	}
	n.daMo = append(n.daMo, lr)
	return lr, nil
}

func (n *nguonGia) LamMoi(ctx context.Context, ep bool) {
	atomic.AddInt32(&n.lamMoiDem, 1)
}

func (n *nguonGia) TT() map[string]any {
	return map[string]any{"gia": true}
}

func (n *nguonGia) Close() {
	n.mu.Lock()
	ds := append([]*loiRaGia(nil), n.daMo...)
	n.mu.Unlock()
	for _, lr := range ds {
		lr.Close()
	}
}

// startEchoServer tạo máy chủ TCP giả trong test (trả lại mọi dữ liệu nhận được).
func startEchoServer(t *testing.T) (string, func()) {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			go func(conn net.Conn) {
				defer conn.Close()
				_, _ = io.Copy(conn, conn)
			}(c)
		}
	}()
	return ln.Addr().String(), func() { _ = ln.Close() }
}

func TestDiaChiCam(t *testing.T) {
	cam := []string{
		"127.0.0.1", "192.168.1.1", "100.64.0.1", "::1",
		"10.0.0.1", "172.16.0.1", "169.254.1.1", "0.0.0.0",
		"224.0.0.1", "255.255.255.255", "fc00::1", "fe80::1",
		"::ffff:127.0.0.1", "::ffff:192.168.1.5",
	}
	for _, s := range cam {
		a := netip.MustParseAddr(s)
		if !diaChiCam(a) {
			t.Fatalf("phải cấm %s", s)
		}
	}
	duoc := []string{"1.1.1.1", "8.8.8.8", "203.0.113.5", "2606:4700::1"}
	for _, s := range duoc {
		a := netip.MustParseAddr(s)
		if diaChiCam(a) {
			t.Fatalf("không được cấm %s", s)
		}
	}
}

func TestBeMoiHam3VaTorRieng(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	// Để lần mở mới ra IP khác khi đường cũ đầy, xoay vòng danh sách IP trong nguonGia:
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	ctx := context.Background()
	var ips []string
	// Khi đường 1 đã đủ 3 máy, đường mới cần IP khác -> giả lập nguồn cấp IP mới theo lượt mở.
	var dem int32
	ng.ipsByCC["JP"] = nil
	ng.moHook = func(ctx context.Context, cc string) error {
		i := atomic.AddInt32(&dem, 1)
		ng.mu.Lock()
		ng.ipsByCC["JP"] = []string{fmt.Sprintf("203.0.113.%d", i)}
		ng.mu.Unlock()
		return nil
	}

	for i := 1; i <= 4; i++ {
		tt, err := ql.Dat(ctx, DatReq{
			May:  fmt.Sprintf("m%d", i),
			MK:   "matkhau1234",
			CC:   "JP",
			Xoay: "giu",
		})
		if err != nil {
			t.Fatalf("Dat m%d lỗi: %v", i, err)
		}
		ips = append(ips, tt.IP)
	}
	if ips[0] != ips[1] || ips[1] != ips[2] {
		t.Fatalf("3 máy đầu phải chung 1 đường VPN: %v", ips)
	}
	if ips[3] == ips[0] {
		t.Fatalf("máy thứ 4 phải ra IP khác khi moi_ham=3: %v", ips)
	}

	// Đường Tor: mỗi máy 1 đường riêng.
	var demTor int32
	ng.moHook = func(ctx context.Context, cc string) error {
		if cc == "DE" {
			i := atomic.AddInt32(&demTor, 1)
			ng.mu.Lock()
			ng.ipsByCC["DE"] = []string{fmt.Sprintf("198.51.100.%d", 10+i)}
			ng.mu.Unlock()
		}
		return nil
	}
	t1, err := ql.Dat(ctx, DatReq{May: "tor1", MK: "matkhau1234", CC: "DE"})
	if err != nil {
		t.Fatal(err)
	}
	t2, err := ql.Dat(ctx, DatReq{May: "tor2", MK: "matkhau1234", CC: "DE"})
	if err != nil {
		t.Fatal(err)
	}
	if t1.IP == t2.IP {
		t.Fatalf("đường Tor phải tách riêng cho từng máy: %s == %s", t1.IP, t2.IP)
	}
}

func TestMayDoiIPKhongDutKetNoiCu(t *testing.T) {
	// Máy chủ stream gửi dữ liệu chậm để giữ kết nối mở trong lúc đổi IP.
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()

	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			go func(conn net.Conn) {
				defer conn.Close()
				var buf [4]byte
				if _, err := io.ReadFull(conn, buf[:]); err != nil {
					return
				}
				if string(buf[:]) == "LONG" {
					for i := 0; i < 6; i++ {
						_, _ = conn.Write([]byte("chunk"))
						time.Sleep(40 * time.Millisecond)
					}
					return
				}
				_, _ = conn.Write([]byte("OK"))
			}(c)
		}
	}()

	ng := nguonGiaMoi(ln.Addr().String())
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	ctx := context.Background()
	tt1, err := ql.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "JP"})
	if err != nil {
		t.Fatal(err)
	}

	// Mở kết nối dài trên đường cũ.
	cCu, err := ql.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cCu.Close()
	if _, err := cCu.Write([]byte("LONG")); err != nil {
		t.Fatal(err)
	}
	// Đọc 1 chunk đầu để chắc chắn luồng đang chạy.
	first := make([]byte, 5)
	if _, err := io.ReadFull(cCu, first); err != nil {
		t.Fatal(err)
	}

	// Đổi IP ngay trong khi cCu đang tải.
	tt2, err := ql.Doi(ctx, "p1")
	if err != nil {
		t.Fatal(err)
	}
	if tt2.IP == tt1.IP {
		t.Fatalf("đổi IP phải ra IP khác: %s", tt2.IP)
	}

	// Kết nối cũ vẫn phải đọc hết 5 chunk còn lại không bị đứt.
	rest, err := io.ReadAll(cCu)
	if err != nil {
		t.Fatalf("kết nối cũ bị đứt khi đổi IP: %v", err)
	}
	if string(first)+string(rest) != "chunkchunkchunkchunkchunkchunk" {
		t.Fatalf("dữ liệu kết nối cũ sai: %q", string(first)+string(rest))
	}

	// Kết nối mới đi qua đường mới.
	cMoi, err := ql.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cMoi.Close()
	_, _ = cMoi.Write([]byte("PING"))
	got, _ := io.ReadAll(cMoi)
	if string(got) != "OK" {
		t.Fatalf("kết nối mới sai: %q", string(got))
	}
}

func TestMayDuongChetTuNoiLai(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()

	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.buocThuLai = []time.Duration{0, 100 * time.Millisecond, 200 * time.Millisecond}
	defer ql.Close()

	ctx := context.Background()
	if _, err := ql.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "JP", Ngat: true}); err != nil {
		t.Fatal(err)
	}

	// Giả lập đường đầu chết bất ngờ.
	ng.mu.Lock()
	lrCu := ng.daMo[0]
	ng.mu.Unlock()
	lrCu.Close()

	// Chờ tự nối lại < 5 giây.
	deadline := time.Now().Add(4 * time.Second)
	for time.Now().Before(deadline) {
		tt := ql.TTMay("p1")
		if tt.Trang == "dang" && tt.IP != "" {
			return
		}
		time.Sleep(30 * time.Millisecond)
	}
	t.Fatalf("máy không tự nối lại trong 4 giây: %+v", ql.TTMay("p1"))
}

func TestMayXoayPhutVaXoayPhien(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()

	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.donViPhut = 20 * time.Millisecond
	ql.gianPhien = 80 * time.Millisecond
	defer ql.Close()

	ctx := context.Background()
	// 1) Xoay theo phút (5 * 20ms = 100ms).
	tt1, err := ql.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "JP", Xoay: "phut", Phut: 5})
	if err != nil {
		t.Fatal(err)
	}
	if tt1.Ke == 0 {
		t.Fatal("xoay phut phải có mốc ke")
	}
	deadline := time.Now().Add(2 * time.Second)
	doiDuoc := false
	for time.Now().Before(deadline) {
		if ql.TTMay("p1").IP != tt1.IP {
			doiDuoc = true
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	if !doiDuoc {
		t.Fatalf("xoay phut không đổi IP (vẫn là %s)", tt1.IP)
	}

	// 2) Xoay theo phiên.
	ttP, err := ql.Dat(ctx, DatReq{May: "p2", MK: "matkhau1234", CC: "JP", Xoay: "phien"})
	if err != nil {
		t.Fatal(err)
	}
	// Gọi Mo ngay lập tức (< gianPhien) → chưa đổi.
	xoay, err := ql.Mo("p2")
	if err != nil || xoay {
		t.Fatalf("gọi Mo quá sớm không được xoay: xoay=%v err=%v", xoay, err)
	}
	time.Sleep(100 * time.Millisecond)
	xoay, err = ql.Mo("p2")
	if err != nil || !xoay {
		t.Fatalf("gọi Mo sau gianPhien phải xoay: xoay=%v err=%v", xoay, err)
	}
	deadline = time.Now().Add(2 * time.Second)
	doiDuoc = false
	for time.Now().Before(deadline) {
		if ql.TTMay("p2").IP != ttP.IP {
			doiDuoc = true
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	if !doiDuoc {
		t.Fatalf("xoay phien không đổi IP (vẫn là %s)", ttP.IP)
	}
}

func TestMayLuuVaKhoiPhuc(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	dir := t.TempDir()

	ng1 := nguonGiaMoi(echoAddr)
	defer ng1.Close()
	be1 := beMoi(ng1, 3, 10)
	defer be1.Close()
	ql1 := quanLyMoi(ng1, be1, dir, nil)

	ctx := context.Background()
	if _, err := ql1.Dat(ctx, DatReq{May: "mayA", MK: "matkhauA123", CC: "JP", Xoay: "phien", Ngat: true}); err != nil {
		t.Fatal(err)
	}
	if _, err := ql1.Dat(ctx, DatReq{May: "mayB", MK: "matkhauB123", CC: "US", Xoay: "giu", Ngat: false}); err != nil {
		t.Fatal(err)
	}
	ql1.Close()

	// Bật lại với QuanLy mới cùng thư mục dir.
	ng2 := nguonGiaMoi(echoAddr)
	defer ng2.Close()
	be2 := beMoi(ng2, 3, 10)
	defer be2.Close()
	ql2 := quanLyMoi(ng2, be2, dir, nil)
	ql2.gianKhoiPhuc = 30 * time.Millisecond
	defer ql2.Close()

	if err := ql2.KhoiPhuc(); err != nil {
		t.Fatal(err)
	}

	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		a := ql2.TTMay("mayA")
		b := ql2.TTMay("mayB")
		if a.Trang == "dang" && b.Trang == "dang" {
			if a.CC != "JP" || !a.Ngat || a.Xoay != "phien" || !ql2.XacThuc("mayA", "matkhauA123") {
				t.Fatalf("khôi phục mayA sai: %+v", a)
			}
			if b.CC != "US" || b.Ngat || !ql2.XacThuc("mayB", "matkhauB123") {
				t.Fatalf("khôi phục mayB sai: %+v", b)
			}
			return
		}
		time.Sleep(30 * time.Millisecond)
	}
	t.Fatalf("khôi phục không tự nối lại: A=%+v B=%+v", ql2.TTMay("mayA"), ql2.TTMay("mayB"))
}

func TestMayHuyGiuaChungVaHetIPMoi(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	// 1) Huỷ giữa chừng khi đang Dat.
	dangCho := make(chan struct{})
	ng.moHook = func(ctx context.Context, cc string) error {
		if cc == "US" {
			close(dangCho)
			<-ctx.Done()
			return ctx.Err()
		}
		return nil
	}
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	errCh := make(chan error, 1)
	go func() {
		_, err := ql.Dat(context.Background(), DatReq{May: "huy1", MK: "matkhau1234", CC: "US"})
		errCh <- err
	}()
	<-dangCho
	if err := ql.Bo("huy1"); err != nil {
		t.Fatal(err)
	}
	select {
	case err := <-errCh:
		if err == nil {
			t.Fatal("Dat phải trả lỗi khi bị Bo giữa chừng")
		}
	case <-time.After(2 * time.Second):
		t.Fatal("Bo không huỷ lượt nối đang chạy")
	}

	// 2) Hết IP mới → giữ IP cũ + het_ip_moi.
	ng.moHook = nil
	ng.ipsByCC["JP"] = []string{"203.0.113.77"}
	tt1, err := ql.Dat(context.Background(), DatReq{May: "ip1", MK: "matkhau1234", CC: "JP"})
	if err != nil {
		t.Fatal(err)
	}
	_, err = ql.Doi(context.Background(), "ip1")
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_ip_moi" {
		t.Fatalf("kỳ vọng het_ip_moi, nhận %v", err)
	}
	if ql.TTMay("ip1").IP != tt1.IP {
		t.Fatalf("hết IP mới phải giữ nguyên IP cũ")
	}
}

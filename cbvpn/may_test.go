package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"strings"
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
	mu          sync.RWMutex
	tt          TTLoiRa
	targetAddr  string
	remoteByDom map[string]string // tên miền -> IP giả trả về trong RemoteAddr
	dialHook    func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error)
	done        chan struct{}
	once        sync.Once
}

func (l *loiRaGia) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	if l.dialHook != nil {
		return l.dialHook(l, ctx, host, port)
	}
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
	return &fakeRemoteConn{
		Conn:   c,
		remote: &net.TCPAddr{IP: net.ParseIP(ipStr), Port: int(port)},
	}, nil
}

func (l *loiRaGia) DialUDP(ap netip.AddrPort) (net.Conn, error) {
	return nil, errKhongUDP
}

func (l *loiRaGia) TT() TTLoiRa {
	l.mu.RLock()
	defer l.mu.RUnlock()
	return l.tt
}

func (l *loiRaGia) capNhatTT(tt TTLoiRa) {
	l.mu.Lock()
	l.tt = tt
	l.mu.Unlock()
}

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
	dialHook    func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error)
	lamMoiHook  func(ctx context.Context, ep bool)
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
		dialHook:    n.dialHook,
		done:        make(chan struct{}),
	}
	n.daMo = append(n.daMo, lr)
	return lr, nil
}

func (n *nguonGia) LamMoi(ctx context.Context, ep bool) {
	atomic.AddInt32(&n.lamMoiDem, 1)
	n.mu.Lock()
	h := n.lamMoiHook
	n.mu.Unlock()
	if h != nil {
		h(ctx, ep)
	}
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

	// Khi còn dư sức chứa (< 75% toiDaHam và < 12 đường/nước): mỗi máy mở 1 IP riêng.
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	ctx := context.Background()
	var ips []string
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
	daThay := make(map[string]bool)
	for _, ip := range ips {
		if daThay[ip] {
			t.Fatalf("khi còn máy và chưa vượt ngưỡng, mỗi máy phải nhận IP riêng: %v", ips)
		}
		daThay[ip] = true
	}

	// Đường Tor: khi còn sức chứa cũng mở riêng mỗi máy 1 đường.
	t1, err := ql.Dat(ctx, DatReq{May: "tor1", MK: "matkhau1234", CC: "DE"})
	if err != nil {
		t.Fatal(err)
	}
	t2, err := ql.Dat(ctx, DatReq{May: "tor2", MK: "matkhau1234", CC: "DE"})
	if err != nil {
		t.Fatal(err)
	}
	if t1.IP == t2.IP {
		t.Fatalf("đường Tor khi còn sức chứa phải tách riêng cho từng máy: %s == %s", t1.IP, t2.IP)
	}
}

func TestDuongTTCapNhatDongVaMbps(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	tt1, err := ql.Dat(context.Background(), DatReq{May: "torMay", MK: "matkhau1234", CC: "DE"})
	if err != nil {
		t.Fatal(err)
	}
	if tt1.IP != "198.51.100.11" {
		t.Fatalf("IP ban đầu sai: %s", tt1.IP)
	}

	// Giả lập Tor đổi vòng (IP và tốc độ Mbps đổi trên cùng LoiRa).
	ng.mu.Lock()
	lr := ng.daMo[0]
	ng.mu.Unlock()
	cu := lr.TT()
	cu.IP = "198.51.100.222"
	cu.Mbps = 17.5
	lr.capNhatTT(cu)

	tt2 := ql.TTMay("torMay")
	if tt2.IP != "198.51.100.222" || tt2.Mbps != 17.5 {
		t.Fatalf("TTMay phải phản ánh IP/Mbps mới từ lr.TT(): %+v", tt2)
	}
	b, err := json.Marshal(tt2)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(b), `"mbps":17.5`) {
		t.Fatalf("JSON TTMay thiếu trường mbps: %s", string(b))
	}
}

func TestBe4NhanhVa30GoiSongSong(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ctx := context.Background()

	// 1) Nhánh mở riêng + 4) Nhánh lấy lại đường rảnh (dung == 0).
	ng1 := nguonGiaMoi(echoAddr)
	defer ng1.Close()
	be1 := beMoi(ng1, 3, 10)
	defer be1.Close()

	d1, err := be1.Lay(ctx, "JP", nil)
	if err != nil {
		t.Fatal(err)
	}
	d2, err := be1.Lay(ctx, "JP", nil)
	if err != nil {
		t.Fatal(err)
	}
	if d1.TT().IP == d2.TT().IP {
		t.Fatalf("nhánh mở riêng phải ra 2 IP khác nhau: %s == %s", d1.TT().IP, d2.TT().IP)
	}
	soMoTruoc := len(ng1.daMo)
	be1.Tra(d1) // d1 về trạng thái rảnh (dung == 0)
	dLai, err := be1.Lay(ctx, "JP", nil)
	if err != nil {
		t.Fatal(err)
	}
	if dLai != d1 || len(ng1.daMo) != soMoTruoc {
		t.Fatalf("phải lấy lại đường rảnh mà không mở mới: same=%v soMo=%d->%d", dLai == d1, soMoTruoc, len(ng1.daMo))
	}
	// Nếu IP đường rảnh nằm trong tranh của người gọi → không lấy đường rảnh đó.
	be1.Tra(dLai)
	dKhac, err := be1.Lay(ctx, "JP", map[string]bool{d1.TT().IP: true})
	if err != nil {
		t.Fatal(err)
	}
	if dKhac == d1 || dKhac.TT().IP == d1.TT().IP {
		t.Fatalf("đường rảnh có IP trong tranh không được lấy lại")
	}

	// 2) Nhánh hết máy / hết IP mới / quá giờ / mạng → gom chung đường cùng nước (kể cả Tor).
	ng2 := nguonGiaMoi(echoAddr)
	defer ng2.Close()
	ng2.ipsByCC["DE"] = []string{"198.51.100.51"} // chỉ có 1 đường Tor
	be2 := beMoi(ng2, 3, 10)
	defer be2.Close()

	tor1, err := be2.Lay(ctx, "DE", nil)
	if err != nil {
		t.Fatal(err)
	}
	// Lần 2 mở mới gặp het_ip_moi → gom chung tor1.
	tor2, err := be2.Lay(ctx, "DE", nil)
	if err != nil {
		t.Fatalf("hết IP mới phải gom chung đường Tor sẵn có: %v", err)
	}
	if tor2 != tor1 {
		t.Fatalf("kỳ vọng gom chung tor1")
	}
	// Lần 3 mở mới gặp het_may → vẫn gom chung tor1 (dung=3 == moiHam).
	ng2.mu.Lock()
	ng2.chanMo = true
	ng2.mu.Unlock()
	tor3, err := be2.Lay(ctx, "DE", nil)
	if err != nil || tor3 != tor1 {
		t.Fatalf("het_may phải gom chung tor1 khi còn chỗ: err=%v same=%v", err, tor3 == tor1)
	}
	// Lần 4 tor1 đã đầy (dung == moiHam=3) → trả lỗi gốc het_may.
	_, err = be2.Lay(ctx, "DE", nil)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("khi không còn đường gom chung phải trả lỗi gốc het_may, nhận %v", err)
	}

	// 3a) Nhánh vượt ngưỡng 75% toiDaHam → gom chung đường ít người nhất, không gọi Mo.
	ng3 := nguonGiaMoi(echoAddr)
	defer ng3.Close()
	ng3.ipsByCC["JP"] = []string{"203.0.113.1", "203.0.113.2", "203.0.113.3", "203.0.113.4"}
	be3 := beMoi(ng3, 3, 4) // 75% của 4 = 3
	defer be3.Close()
	for i := 0; i < 3; i++ {
		if _, err := be3.Lay(ctx, "JP", nil); err != nil {
			t.Fatal(err)
		}
	}
	soMo3 := len(ng3.daMo)
	dGom, err := be3.Lay(ctx, "JP", nil)
	if err != nil {
		t.Fatal(err)
	}
	if len(ng3.daMo) != soMo3 || dGom == nil {
		t.Fatalf("vượt ngưỡng 75%% phải gom chung không mở mới: soMo=%d->%d", soMo3, len(ng3.daMo))
	}

	// 3b) Nhánh vượt ngưỡng 12 đường cho 1 nước → gom chung.
	ng4 := nguonGiaMoi(echoAddr)
	defer ng4.Close()
	var jp15 []string
	for i := 1; i <= 15; i++ {
		jp15 = append(jp15, fmt.Sprintf("203.0.113.%d", i))
	}
	ng4.ipsByCC["JP"] = jp15
	be4 := beMoi(ng4, 3, 40)
	defer be4.Close()
	for i := 0; i < 12; i++ {
		if _, err := be4.Lay(ctx, "JP", nil); err != nil {
			t.Fatal(err)
		}
	}
	soMo4 := len(ng4.daMo)
	if _, err := be4.Lay(ctx, "JP", nil); err != nil {
		t.Fatal(err)
	}
	if len(ng4.daMo) != soMo4 {
		t.Fatalf("đủ 12 đường của nước cc phải gom chung không mở thêm: soMo=%d->%d", soMo4, len(ng4.daMo))
	}

	// 5) 30 lời gọi song song không vượt quá toiDaHam.
	ng5 := nguonGiaMoi(echoAddr)
	defer ng5.Close()
	var jp40 []string
	for i := 1; i <= 40; i++ {
		jp40 = append(jp40, fmt.Sprintf("203.0.113.%d", i))
	}
	ng5.ipsByCC["JP"] = jp40
	ng5.treMo = 20 * time.Millisecond
	var tongGoiMo int32
	var dangChay int32
	var dinhDangChay int32
	ng5.moHook = func(ctx context.Context, cc string) error {
		atomic.AddInt32(&tongGoiMo, 1)
		cur := atomic.AddInt32(&dangChay, 1)
		defer atomic.AddInt32(&dangChay, -1)
		for {
			old := atomic.LoadInt32(&dinhDangChay)
			if cur <= old || atomic.CompareAndSwapInt32(&dinhDangChay, old, cur) {
				break
			}
		}
		return nil
	}
	const toiDa = 6
	be5 := beMoi(ng5, 3, toiDa)
	defer be5.Close()

	var wg sync.WaitGroup
	for i := 0; i < 30; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			_, _ = be5.Lay(ctx, "JP", nil)
		}()
	}
	wg.Wait()
	if int(atomic.LoadInt32(&tongGoiMo)) > toiDa {
		t.Fatalf("tổng số lần mở mới vượt toiDaHam=%d: nhận %d", toiDa, tongGoiMo)
	}
	if int(atomic.LoadInt32(&dinhDangChay)) > toiDa {
		t.Fatalf("số lượt mở song song vượt toiDaHam=%d: đỉnh=%d", toiDa, dinhDangChay)
	}
	if be5.SoHam() > toiDa {
		t.Fatalf("be.SoHam()=%d vượt toiDaHam=%d", be5.SoHam(), toiDa)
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
	ql.gianPhien = 600 * time.Millisecond // rộng tay: máy CI chậm + -race làm Dat tốn > 80 ms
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
	time.Sleep(650 * time.Millisecond)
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
			if a.CC != "JP" || a.Ngat || a.Xoay != "phien" || !ql2.XacThuc("mayA", "matkhauA123") {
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

// 02/01r7 · #181: may.json của bản cũ còn "ngat": true → đọc được, coi như false, ghi lại không còn ngat; VPN chưa nối thì đi mạng thường.
func TestMayTepCuNgatTrueThanhFalse(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, "tcp", echoAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	dir := t.TempDir()
	cu := `[{"ten":"mayCu","mk":"matkhau1234","cc":"JP","xoay":"giu","phut":30,"ngat":true,"ip_cu":["203.0.113.9"]}]`
	if err := os.WriteFile(filepath.Join(dir, "may.json"), []byte(cu), 0600); err != nil {
		t.Fatal(err)
	}
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	ng.mu.Lock()
	ng.chanMo = true
	ng.mu.Unlock()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, dir, nil)
	ql.choNoiLai = 100 * time.Millisecond
	ql.buocThuLai = []time.Duration{0, 5 * time.Second}
	defer ql.Close()
	if err := ql.KhoiPhuc(); err != nil {
		t.Fatal(err)
	}
	if tt := ql.TTMay("mayCu"); !tt.On || tt.Ngat {
		t.Fatalf("máy cũ phải được khôi phục với ngat=false: %+v", tt)
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	c, err := ql.Noi(ctx, "mayCu", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("VPN chưa nối được thì máy phải đi mạng thường: %v", err)
	}
	c.Close()
	if _, err := ql.Cai(CaiReq{May: "mayCu", Xoay: "phien", Ngat: true}); err != nil {
		t.Fatal(err)
	}
	b, err := os.ReadFile(filepath.Join(dir, "may.json"))
	if err != nil || strings.Contains(string(b), "ngat") || !strings.Contains(string(b), "mayCu") {
		t.Fatalf("may.json ghi lại không được còn ngat: %v %s", err, b)
	}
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

func TestMayMatTuVaLoiLuonDiMangThuong(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()

	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, "tcp", echoAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	// Phần A: chỉ chờ phần còn lại của choNoiLai tính từ matTu; qua hạn thì đi thẳng ngay.
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	dir := t.TempDir()
	ql := quanLyMoi(ng, be, dir, nil)
	ql.choNoiLai = 500 * time.Millisecond
	ql.buocThuLai = []time.Duration{5 * time.Second}
	defer ql.Close()

	ctx := context.Background()
	if _, err := ql.Dat(ctx, DatReq{May: "mOff", MK: "matkhau1234", CC: "JP", Ngat: false}); err != nil {
		t.Fatal(err)
	}
	if _, err := ql.Dat(ctx, DatReq{May: "mOn", MK: "matkhau1234", CC: "US", Ngat: true}); err != nil {
		t.Fatal(err)
	}

	ng.mu.Lock()
	ng.chanMo = true
	ds := append([]*loiRaGia(nil), ng.daMo...)
	ng.mu.Unlock()
	for _, lr := range ds {
		lr.Close()
	}
	// Chờ theoDoiChet đặt matTu.
	time.Sleep(250 * time.Millisecond)

	// Gọi Noi lúc đã trôi ~250ms/500ms → chỉ chờ phần còn lại (~250ms), không chờ đủ 500ms.
	t0 := time.Now()
	c1, err := ql.Noi(ctx, "mOff", "198.51.100.10", 80)
	dt1 := time.Since(t0)
	if err != nil {
		t.Fatalf("mOff phải đi thẳng được: %v", err)
	}
	c1.Close()
	if dt1 > 430*time.Millisecond {
		t.Fatalf("mOff chỉ nên chờ phần còn lại từ matTu (~250ms), nhưng chờ tới %v", dt1)
	}

	// Lúc này đã quá 500ms từ matTu → lần gọi mới phải đi thẳng NGAY (không chờ).
	t1 := time.Now()
	c2, err := ql.Noi(ctx, "mOff", "198.51.100.10", 80)
	dt2 := time.Since(t1)
	if err != nil {
		t.Fatalf("mOff lần 2 lỗi: %v", err)
	}
	c2.Close()
	if dt2 > 120*time.Millisecond {
		t.Fatalf("mOff khi đã quá choNoiLai từ matTu phải đi thẳng ngay, nhưng chờ %v", dt2)
	}

	// 02/01r7 · #181: app cũ gửi ngat=true cũng như máy thường: không bao giờ cắt mạng, đi thẳng ngay.
	if tt := ql.TTMay("mOn"); tt.Ngat {
		t.Fatalf("ngat phải luôn là false: %+v", tt)
	}
	tOn := time.Now()
	cOn, err := ql.Noi(ctx, "mOn", "198.51.100.10", 80)
	dtOn := time.Since(tOn)
	if err != nil {
		t.Fatalf("mOn (app cũ gửi ngat=true) phải đi mạng thường khi VPN rớt, nhận lỗi %v", err)
	}
	cOn.Close()
	if dtOn > 120*time.Millisecond {
		t.Fatalf("mOn đã quá choNoiLai từ matTu phải đi thẳng ngay, nhưng chờ %v", dtOn)
	}

	// Phần B: trạng thái "loi" → đi thẳng ngay không chờ dù choNoiLai dài (3s).
	ql2 := quanLyMoi(ng, be, t.TempDir(), nil)
	ql2.choNoiLai = 3 * time.Second
	ql2.buocThuLai = []time.Duration{0, 10 * time.Millisecond, 5 * time.Second}
	defer ql2.Close()

	ng.mu.Lock()
	ng.chanMo = false
	ng.mu.Unlock()
	if _, err := ql2.Dat(ctx, DatReq{May: "mLoi", MK: "matkhau1234", CC: "JP", Ngat: false}); err != nil {
		t.Fatal(err)
	}
	ng.mu.Lock()
	ng.chanMo = true
	lrLoi := ng.daMo[len(ng.daMo)-1]
	ng.mu.Unlock()
	lrLoi.Close()

	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if ql2.TTMay("mLoi").Trang == "loi" {
			break
		}
		time.Sleep(15 * time.Millisecond)
	}
	if ql2.TTMay("mLoi").Trang != "loi" {
		t.Fatalf("mLoi chưa chuyển sang trang loi: %+v", ql2.TTMay("mLoi"))
	}
	tLoi := time.Now()
	cLoi, err := ql2.Noi(ctx, "mLoi", "198.51.100.10", 80)
	dtLoi := time.Since(tLoi)
	if err != nil {
		t.Fatalf("mLoi phải đi thẳng ngay: %v", err)
	}
	cLoi.Close()
	if dtLoi > 150*time.Millisecond {
		t.Fatalf("trạng thái loi phải đi thẳng ngay (không chờ 3s), nhưng chờ %v", dtLoi)
	}

	// Phần C: KhoiPhuc cũng đặt matTu.
	ql.Close()
	qlKP := quanLyMoi(ng, be, dir, nil)
	qlKP.choNoiLai = 150 * time.Millisecond
	qlKP.buocThuLai = []time.Duration{5 * time.Second}
	defer qlKP.Close()
	if err := qlKP.KhoiPhuc(); err != nil {
		t.Fatal(err)
	}
	mKP := qlKP.layMay("mOff")
	if mKP == nil {
		t.Fatal("KhoiPhuc phải khôi phục mOff")
	}
	mKP.mu.Lock()
	coMatTu := !mKP.matTu.IsZero()
	mKP.mu.Unlock()
	if !coMatTu {
		t.Fatal("KhoiPhuc phải đặt matTu cho máy vừa khôi phục")
	}
	time.Sleep(200 * time.Millisecond)
	tKP := time.Now()
	cKP, err := qlKP.Noi(ctx, "mOff", "198.51.100.10", 80)
	dtKP := time.Since(tKP)
	if err != nil {
		t.Fatalf("mOff sau KhoiPhuc phải đi thẳng được: %v", err)
	}
	cKP.Close()
	if dtKP > 100*time.Millisecond {
		t.Fatalf("sau KhoiPhuc quá choNoiLai phải đi thẳng ngay, nhưng chờ %v", dtKP)
	}
}

func TestMayNoiThuLai1LanKhiDuongVuaChet(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()

	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, "tcp", echoAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.choNoiLai = 2 * time.Second
	ql.buocThuLai = []time.Duration{0, 20 * time.Millisecond}
	defer ql.Close()

	ctx := context.Background()

	// 1) Đường chết đúng lúc Dial → tự chờ đường mới và Dial lại thành công (khách không thấy lỗi).
	if _, err := ql.Dat(ctx, DatReq{May: "m1", MK: "matkhau1234", CC: "JP", Ngat: true}); err != nil {
		t.Fatal(err)
	}
	ng.mu.Lock()
	lr1 := ng.daMo[0]
	ng.mu.Unlock()
	lr1.dialHook = func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error) {
		l.Close()
		return nil, errors.New("đường VPN vừa chết giữa chừng")
	}

	c, err := ql.Noi(ctx, "m1", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("Noi phải thử lại 1 lần qua đường mới thành công, nhận lỗi: %v", err)
	}
	_, _ = c.Write([]byte("ok"))
	var b [2]byte
	if _, err := io.ReadFull(c, b[:]); err != nil || string(b[:]) != "ok" {
		t.Fatalf("dữ liệu sau khi thử lại sai: %v %q", err, string(b[:]))
	}
	c.Close()

	// 2) Chỉ thử lại ĐÚNG 1 lần; đường mới cũng chết lúc Dial → đi mạng thường, máy không mất mạng (#181).
	ng2 := nguonGiaMoi(echoAddr)
	defer ng2.Close()
	var soLanDial int32
	ng2.dialHook = func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error) {
		atomic.AddInt32(&soLanDial, 1)
		l.Close()
		return nil, errKhongDuong
	}
	be2 := beMoi(ng2, 3, 10)
	defer be2.Close()
	ql2 := quanLyMoi(ng2, be2, t.TempDir(), nil)
	ql2.choNoiLai = 2 * time.Second
	ql2.buocThuLai = []time.Duration{0, 20 * time.Millisecond}
	defer ql2.Close()

	if _, err := ql2.Dat(ctx, DatReq{May: "m2", MK: "matkhau1234", CC: "JP", Ngat: true}); err != nil {
		t.Fatal(err)
	}
	c2, err := ql2.Noi(ctx, "m2", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("khi cả 2 đường đều chết lúc Dial, Noi phải đi mạng thường, nhận lỗi %v", err)
	}
	c2.Close()
	if got := atomic.LoadInt32(&soLanDial); got != 2 {
		t.Fatalf("Noi phải gọi Dial đúng 2 lần (1 lần đầu + 1 lần thử lại), nhận %d", got)
	}

	// 3) Khi đường chết lúc Dial và không còn đường mới → thử lại 1 lần rồi đi thẳng thành công.
	ng3 := nguonGiaMoi(echoAddr)
	defer ng3.Close()
	be3 := beMoi(ng3, 3, 10)
	defer be3.Close()
	ql3 := quanLyMoi(ng3, be3, t.TempDir(), nil)
	ql3.choNoiLai = 150 * time.Millisecond
	ql3.buocThuLai = []time.Duration{5 * time.Second}
	defer ql3.Close()

	if _, err := ql3.Dat(ctx, DatReq{May: "m3", MK: "matkhau1234", CC: "US", Ngat: false}); err != nil {
		t.Fatal(err)
	}
	ng3.mu.Lock()
	ng3.chanMo = true
	lr3 := ng3.daMo[len(ng3.daMo)-1]
	ng3.mu.Unlock()
	var demDial3 int32
	lr3.dialHook = func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error) {
		atomic.AddInt32(&demDial3, 1)
		l.Close()
		return nil, errKhongDuong
	}
	c3, err := ql3.Noi(ctx, "m3", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("m3 khi đường chết lúc Dial phải thử lại rồi đi thẳng thành công: %v", err)
	}
	c3.Close()
	if atomic.LoadInt32(&demDial3) != 1 {
		t.Fatalf("đường chết không được gọi Dial lại trên chính nó: %d", demDial3)
	}
}

// 02/01r9 · #186: bảng ca cho hàm thuần nenDongRanh.
func TestNenDongRanh(t *testing.T) {
	const (
		rNhan = 600 * time.Millisecond
		rGui  = 8 * time.Second
	)
	ca := []struct {
		ten      string
		chieu    int32
		imLang   time.Duration
		ranhNhan time.Duration
		ranhGui  time.Duration
		muon     bool
	}{
		{"nhan_moi_xong", chieuNhan, 0, rNhan, rGui, false},
		{"nhan_chua_du", chieuNhan, rNhan - time.Millisecond, rNhan, rGui, false},
		{"nhan_dung_moc", chieuNhan, rNhan, rNhan, rGui, true},
		{"nhan_qua_moc", chieuNhan, 2 * time.Second, rNhan, rGui, true},
		{"gui_moi_xong", chieuGui, 0, rNhan, rGui, false},
		{"gui_qua_ranhNhan_van_giu", chieuGui, rNhan + time.Second, rNhan, rGui, false},
		{"gui_chua_du_ranhGui", chieuGui, rGui - time.Millisecond, rNhan, rGui, false},
		{"gui_dung_moc_ranhGui", chieuGui, rGui, rNhan, rGui, true},
		{"gui_qua_ranhGui", chieuGui, 10 * time.Second, rNhan, rGui, true},
		{"chieu_khac_chua_du", 0, time.Second, rNhan, rGui, false},
		{"chieu_khac_du_ranhGui", 0, rGui, rNhan, rGui, true},
		{"dong_ho_lui_am", chieuNhan, -100 * time.Millisecond, rNhan, rGui, false},
		{"nhan_nhung_qua_ranhGui_nho_hon", chieuNhan, 500 * time.Millisecond, time.Second, 400 * time.Millisecond, true},
	}
	for _, tc := range ca {
		got := nenDongRanh(tc.chieu, tc.imLang, tc.ranhNhan, tc.ranhGui)
		if got != tc.muon {
			t.Fatalf("ca %s: nenDongRanh(%d, %v, %v, %v) = %v, muốn %v",
				tc.ten, tc.chieu, tc.imLang, tc.ranhNhan, tc.ranhGui, got, tc.muon)
		}
	}
}

// 02/01r9 · #186: kết nối rảnh (đã nhận xong trả lời) bị đóng < 1,5 giây sau Dat() đổi nước và sau Doi(); kết nối mới ra đường mới.
func TestMayDongKetNoiRanhKhiDoiNuocVaDoiIP(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()

	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	var dialIPMu sync.Mutex
	var dialIPCuoi string
	ng.dialHook = func(l *loiRaGia, ctx context.Context, host string, port uint16) (net.Conn, error) {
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
		dialIPMu.Lock()
		dialIPCuoi = l.TT().IP
		dialIPMu.Unlock()
		return &fakeRemoteConn{
			Conn:   c,
			remote: &net.TCPAddr{IP: net.ParseIP("198.51.100.99"), Port: int(port)},
		}, nil
	}
	layDialIP := func() string {
		dialIPMu.Lock()
		defer dialIPMu.Unlock()
		return dialIPCuoi
	}

	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.ranhNhan = 150 * time.Millisecond
	ql.ranhGui = 1500 * time.Millisecond
	ql.nhipXa = 40 * time.Millisecond
	ql.thoiGianGiuCu = 5 * time.Second
	defer ql.Close()

	ctx := context.Background()
	ttJP, err := ql.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "JP"})
	if err != nil {
		t.Fatal(err)
	}

	// 1) Mở kết nối trên đường JP, gửi nhận xong rồi để rảnh.
	cJP, err := ql.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cJP.Close()
	if _, ok := cJP.(interface{ CloseWrite() error }); !ok {
		t.Fatal("theoDoiConn không được làm mất CloseWrite")
	}
	if _, err := cJP.Write([]byte("PING")); err != nil {
		t.Fatal(err)
	}
	var buf [4]byte
	if _, err := io.ReadFull(cJP, buf[:]); err != nil || string(buf[:]) != "PING" {
		t.Fatalf("đọc trả lời JP lỗi: %v %q", err, string(buf[:]))
	}
	if layDialIP() != ttJP.IP {
		t.Fatalf("kết nối JP phải đi qua %s, nhận %s", ttJP.IP, layDialIP())
	}

	// Đổi nước JP → US bằng Dat(): cJP đang rảnh phải bị đóng trong < 1,5 giây.
	docLoiJP := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cJP.Read(b[:])
		docLoiJP <- rerr
	}()

	t0 := time.Now()
	ttUS1, err := ql.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "US"})
	if err != nil {
		t.Fatal(err)
	}
	if ttUS1.IP == ttJP.IP {
		t.Fatalf("đổi nước phải ra IP mới: %s", ttUS1.IP)
	}
	select {
	case rerr := <-docLoiJP:
		if rerr == nil {
			t.Fatal("kỳ vọng cJP bị đóng sau Dat() sang nước khác")
		}
		if dt := time.Since(t0); dt >= 1500*time.Millisecond {
			t.Fatalf("cJP đóng quá chậm sau Dat(): %v", dt)
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("cJP rảnh không bị đóng trong 1,5 giây sau Dat() sang nước khác")
	}

	// Kết nối mới đi qua đường US mới.
	cUS1, err := ql.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cUS1.Close()
	if _, err := cUS1.Write([]byte("US01")); err != nil {
		t.Fatal(err)
	}
	if _, err := io.ReadFull(cUS1, buf[:]); err != nil || string(buf[:]) != "US01" {
		t.Fatalf("đọc trả lời US1 lỗi: %v %q", err, string(buf[:]))
	}
	if layDialIP() != ttUS1.IP {
		t.Fatalf("kết nối mới phải ra đường US1 %s, nhận %s", ttUS1.IP, layDialIP())
	}

	// 2) Chờ quá ranhNhan trước khi Doi() để kiểm lượt dongRanh đầu tiên chạy NGAY.
	time.Sleep(200 * time.Millisecond)
	docLoiUS1 := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cUS1.Read(b[:])
		docLoiUS1 <- rerr
	}()

	t1 := time.Now()
	ttUS2, err := ql.Doi(ctx, "p1")
	if err != nil {
		t.Fatal(err)
	}
	if ttUS2.IP == ttUS1.IP {
		t.Fatalf("Doi() phải ra IP khác: %s", ttUS2.IP)
	}
	select {
	case rerr := <-docLoiUS1:
		if rerr == nil {
			t.Fatal("kỳ vọng cUS1 bị đóng sau Doi()")
		}
		if dt := time.Since(t1); dt >= 1500*time.Millisecond {
			t.Fatalf("cUS1 đóng quá chậm sau Doi(): %v", dt)
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("cUS1 rảnh không bị đóng trong 1,5 giây sau Doi()")
	}

	// Kết nối mới đi qua đường US2.
	cUS2, err := ql.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cUS2.Close()
	if _, err := cUS2.Write([]byte("US02")); err != nil {
		t.Fatal(err)
	}
	if _, err := io.ReadFull(cUS2, buf[:]); err != nil || string(buf[:]) != "US02" {
		t.Fatalf("đọc trả lời US2 lỗi: %v %q", err, string(buf[:]))
	}
	if layDialIP() != ttUS2.IP {
		t.Fatalf("kết nối mới phải ra đường US2 %s, nhận %s", ttUS2.IP, layDialIP())
	}
}

// 02/01r9 · #186: vừa gửi câu hỏi mà đích trả lời chậm (< ranhGui) KHÔNG bị cắt;
// im quá ranhGui hoặc chạy quá thoiGianGiuCu thì bị cắt.
func TestMayKetNoiChoTraLoiChamVaQuaThoiGianGiuCu(t *testing.T) {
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
				var cmd [4]byte
				if _, err := io.ReadFull(conn, cmd[:]); err != nil {
					return
				}
				switch string(cmd[:]) {
				case "SLOW":
					// Trả lời chậm (> ranhNhan, < ranhGui), sau đó giữ kết nối mở (rảnh).
					time.Sleep(300 * time.Millisecond)
					_, _ = conn.Write([]byte("DONE"))
					var tmp [16]byte
					for {
						if _, err := conn.Read(tmp[:]); err != nil {
							return
						}
					}
				case "HANG":
					// Im bặt mãi không trả lời.
					var tmp [16]byte
					for {
						if _, err := conn.Read(tmp[:]); err != nil {
							return
						}
					}
				case "LIVE":
					// Luôn gửi dữ liệu đều để không bao giờ rảnh.
					for {
						if _, err := conn.Write([]byte("x")); err != nil {
							return
						}
						time.Sleep(30 * time.Millisecond)
					}
				}
			}(c)
		}
	}()

	ctx := context.Background()

	// Phần 1: vừa gửi câu hỏi, đích trả lời chậm 300ms (> ranhNhan 80ms, < ranhGui 900ms) → KHÔNG bị cắt.
	ng1 := nguonGiaMoi(ln.Addr().String())
	defer ng1.Close()
	be1 := beMoi(ng1, 3, 10)
	defer be1.Close()
	ql1 := quanLyMoi(ng1, be1, t.TempDir(), nil)
	ql1.ranhNhan = 80 * time.Millisecond
	ql1.ranhGui = 900 * time.Millisecond
	ql1.nhipXa = 30 * time.Millisecond
	ql1.thoiGianGiuCu = 4 * time.Second
	defer ql1.Close()

	if _, err := ql1.Dat(ctx, DatReq{May: "p1", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	cSlow, err := ql1.Noi(ctx, "p1", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cSlow.Close()
	if _, err := cSlow.Write([]byte("SLOW")); err != nil {
		t.Fatal(err)
	}
	// Đổi IP ngay khi vừa gửi câu hỏi (chieu = 2).
	if _, err := ql1.Doi(ctx, "p1"); err != nil {
		t.Fatal(err)
	}
	var resp [4]byte
	if _, err := io.ReadFull(cSlow, resp[:]); err != nil {
		t.Fatalf("đích trả lời chậm (< ranhGui) không được bị cắt: %v", err)
	}
	if string(resp[:]) != "DONE" {
		t.Fatalf("trả lời sai: %q", string(resp[:]))
	}
	// Nhận xong rồi im lặng (chieu = 1) → phải bị đóng sớm theo ranhNhan.
	docLoi := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cSlow.Read(b[:])
		docLoi <- rerr
	}()
	select {
	case rerr := <-docLoi:
		if rerr == nil {
			t.Fatal("kỳ vọng cSlow bị đóng sau khi nhận xong và rảnh")
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("cSlow sau khi nhận xong và rảnh không bị đóng")
	}

	// Phần 2: gửi câu hỏi rồi đích im bặt quá ranhGui → bị cắt trước thoiGianGiuCu.
	ng2 := nguonGiaMoi(ln.Addr().String())
	defer ng2.Close()
	be2 := beMoi(ng2, 3, 10)
	defer be2.Close()
	ql2 := quanLyMoi(ng2, be2, t.TempDir(), nil)
	ql2.ranhNhan = 60 * time.Millisecond
	ql2.ranhGui = 250 * time.Millisecond
	ql2.nhipXa = 30 * time.Millisecond
	ql2.thoiGianGiuCu = 4 * time.Second
	defer ql2.Close()

	if _, err := ql2.Dat(ctx, DatReq{May: "p2", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	cHang, err := ql2.Noi(ctx, "p2", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cHang.Close()
	if _, err := cHang.Write([]byte("HANG")); err != nil {
		t.Fatal(err)
	}
	if _, err := ql2.Doi(ctx, "p2"); err != nil {
		t.Fatal(err)
	}
	hangErr := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cHang.Read(b[:])
		hangErr <- rerr
	}()
	select {
	case rerr := <-hangErr:
		if rerr == nil {
			t.Fatal("cHang phải bị cắt khi im quá ranhGui")
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("cHang không bị cắt sau ranhGui")
	}

	// Phần 3: kết nối luôn có dữ liệu (không bao giờ rảnh) → quá thoiGianGiuCu vẫn phải bị cắt.
	ng3 := nguonGiaMoi(ln.Addr().String())
	defer ng3.Close()
	be3 := beMoi(ng3, 3, 10)
	defer be3.Close()
	ql3 := quanLyMoi(ng3, be3, t.TempDir(), nil)
	ql3.ranhNhan = 120 * time.Millisecond
	ql3.ranhGui = 2 * time.Second
	ql3.nhipXa = 30 * time.Millisecond
	ql3.thoiGianGiuCu = 350 * time.Millisecond
	defer ql3.Close()

	if _, err := ql3.Dat(ctx, DatReq{May: "p3", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	cLive, err := ql3.Noi(ctx, "p3", "198.51.100.50", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cLive.Close()
	if _, err := cLive.Write([]byte("LIVE")); err != nil {
		t.Fatal(err)
	}
	var one [1]byte
	if _, err := io.ReadFull(cLive, one[:]); err != nil {
		t.Fatal(err)
	}
	tStart := time.Now()
	if _, err := ql3.Doi(ctx, "p3"); err != nil {
		t.Fatal(err)
	}
	liveDone := make(chan int, 1)
	go func() {
		dem := 0
		var b [16]byte
		for {
			n, rerr := cLive.Read(b[:])
			dem += n
			if rerr != nil {
				liveDone <- dem
				return
			}
		}
	}()
	select {
	case dem := <-liveDone:
		dt := time.Since(tStart)
		if dem == 0 {
			t.Fatal("cLive bị cắt quá sớm trước khi nhận thêm dữ liệu")
		}
		if dt < 250*time.Millisecond {
			t.Fatalf("cLive bị cắt quá sớm trước thoiGianGiuCu: %v", dt)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("cLive không bị cắt sau khi quá thoiGianGiuCu")
	}
}

// startTagServer mở máy chủ TCP: đọc 4 byte rồi trả tag 4 byte và giữ kết nối mở tới khi đối phương đóng.
func startTagServer(t *testing.T, tag string) (string, func()) {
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
				var req [4]byte
				if _, err := io.ReadFull(conn, req[:]); err != nil {
					return
				}
				if _, err := conn.Write([]byte(tag)); err != nil {
					return
				}
				var tmp [16]byte
				for {
					if _, err := conn.Read(tmp[:]); err != nil {
						return
					}
				}
			}(c)
		}
	}()
	return ln.Addr().String(), func() { _ = ln.Close() }
}

// 02/01r9 · #186: VPN rớt → Noi() đi thẳng → VPN nối lại → kết nối đi thẳng rảnh bị đóng (kể cả khi chạy đua); kết nối mới qua VPN.
func TestMayRotVPNDiThangRoiNoiLaiDongKetNoiThang(t *testing.T) {
	directAddr, stopDirect := startTagServer(t, "DIR!")
	defer stopDirect()
	vpnAddr, stopVPN := startTagServer(t, "VPN!")
	defer stopVPN()

	var gateMu sync.Mutex
	var trongGate chan struct{}
	var moGate chan struct{}

	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		gateMu.Lock()
		tg := trongGate
		mg := moGate
		gateMu.Unlock()
		if tg != nil && mg != nil {
			close(tg)
			select {
			case <-mg:
			case <-ctx.Done():
				return nil, ctx.Err()
			}
		}
		var d net.Dialer
		return d.DialContext(ctx, "tcp", directAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	ng := nguonGiaMoi(vpnAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.choNoiLai = 60 * time.Millisecond
	ql.ranhNhan = 100 * time.Millisecond
	ql.ranhGui = 1 * time.Second
	ql.nhipXa = 30 * time.Millisecond
	ql.thoiGianGiuCu = 3 * time.Second
	ql.buocThuLai = []time.Duration{40 * time.Millisecond, 40 * time.Millisecond}
	defer ql.Close()

	ctx := context.Background()
	if _, err := ql.Dat(ctx, DatReq{May: "m1", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}

	// 1) Làm VPN rớt và chặn nối lại tạm thời.
	ng.mu.Lock()
	ng.chanMo = true
	lr1 := ng.daMo[len(ng.daMo)-1]
	ng.mu.Unlock()
	lr1.Close()

	// Chờ quá choNoiLai để Noi() đi thẳng.
	time.Sleep(120 * time.Millisecond)

	cThang, err := ql.Noi(ctx, "m1", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("khi VPN rớt, Noi() phải đi thẳng được: %v", err)
	}
	defer cThang.Close()
	if _, err := cThang.Write([]byte("PING")); err != nil {
		t.Fatal(err)
	}
	var tag [4]byte
	if _, err := io.ReadFull(cThang, tag[:]); err != nil || string(tag[:]) != "DIR!" {
		t.Fatalf("kết nối lúc rớt VPN phải đi thẳng (DIR!), nhận %v %q", err, string(tag[:]))
	}

	// 2) Cho VPN nối lại → cThang đang rảnh phải bị đóng; kết nối mới qua VPN.
	docLoiThang := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cThang.Read(b[:])
		docLoiThang <- rerr
	}()

	ng.mu.Lock()
	ng.chanMo = false
	ng.mu.Unlock()

	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		if ql.TTMay("m1").Trang == "dang" {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if ql.TTMay("m1").Trang != "dang" {
		t.Fatalf("VPN không nối lại được: %+v", ql.TTMay("m1"))
	}

	select {
	case rerr := <-docLoiThang:
		if rerr == nil {
			t.Fatal("cThang phải bị đóng sau khi VPN nối lại")
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("cThang rảnh không bị đóng sau khi VPN nối lại")
	}

	cVPN, err := ql.Noi(ctx, "m1", "198.51.100.10", 80)
	if err != nil {
		t.Fatal(err)
	}
	defer cVPN.Close()
	if _, err := cVPN.Write([]byte("PING")); err != nil {
		t.Fatal(err)
	}
	if _, err := io.ReadFull(cVPN, tag[:]); err != nil || string(tag[:]) != "VPN!" {
		t.Fatalf("kết nối mới sau khi nối lại phải qua VPN (VPN!), nhận %v %q", err, string(tag[:]))
	}

	// 3) Chạy đua: noiThang mở xong ĐÚNG lúc đường VPN mới vừa được gắn → vẫn phải bị xả, không sót mãi.
	ng.mu.Lock()
	ng.chanMo = true
	lr2 := ng.daMo[len(ng.daMo)-1]
	ng.mu.Unlock()
	lr2.Close()
	time.Sleep(120 * time.Millisecond)

	tg := make(chan struct{})
	mg := make(chan struct{})
	gateMu.Lock()
	trongGate = tg
	moGate = mg
	gateMu.Unlock()

	type kqNoi struct {
		c   net.Conn
		err error
	}
	raceCh := make(chan kqNoi, 1)
	go func() {
		c, nerr := ql.Noi(ctx, "m1", "198.51.100.10", 80)
		raceCh <- kqNoi{c, nerr}
	}()

	select {
	case <-tg:
	case <-time.After(2 * time.Second):
		t.Fatal("Noi() không đi vào noiThang trong ca chạy đua")
	}

	// Trong lúc noiThang đang dừng giữa chừng, cho VPN nối lại xong hoàn toàn.
	ng.mu.Lock()
	ng.chanMo = false
	ng.mu.Unlock()
	deadline = time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		if ql.TTMay("m1").Trang == "dang" {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if ql.TTMay("m1").Trang != "dang" {
		t.Fatalf("VPN không nối lại trong ca chạy đua: %+v", ql.TTMay("m1"))
	}

	// Nhả noiThang để nó hoàn tất khi m.duong đã sống.
	gateMu.Lock()
	trongGate = nil
	moGate = nil
	gateMu.Unlock()
	close(mg)

	kq := <-raceCh
	if kq.err != nil {
		t.Fatalf("Noi() ca chạy đua lỗi: %v", kq.err)
	}
	defer kq.c.Close()
	if _, err := kq.c.Write([]byte("PING")); err != nil {
		t.Fatal(err)
	}
	if _, err := io.ReadFull(kq.c, tag[:]); err != nil || string(tag[:]) != "DIR!" {
		t.Fatalf("kết nối ca chạy đua sai: %v %q", err, string(tag[:]))
	}
	raceLoi := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := kq.c.Read(b[:])
		raceLoi <- rerr
	}()
	select {
	case rerr := <-raceLoi:
		if rerr == nil {
			t.Fatal("kết nối đi thẳng ca chạy đua phải bị đóng khi rảnh")
		}
	case <-time.After(1500 * time.Millisecond):
		t.Fatal("kết nối đi thẳng mở đúng lúc đường mới gắn bị sót, không được xả")
	}
}

// 02/01r9 · #186: Bo() và Close() đều đóng hết kết nối đi thẳng.
func TestMayBoVaCloseDongKetNoiDiThang(t *testing.T) {
	directAddr, stopDirect := startTagServer(t, "DIR!")
	defer stopDirect()

	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, "tcp", directAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	ng := nguonGiaMoi(directAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.choNoiLai = 50 * time.Millisecond
	ql.buocThuLai = []time.Duration{5 * time.Second}
	defer ql.Close()

	ctx := context.Background()
	if _, err := ql.Dat(ctx, DatReq{May: "mBo", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	if _, err := ql.Dat(ctx, DatReq{May: "mDong", MK: "matkhau1234", CC: "US"}); err != nil {
		t.Fatal(err)
	}

	ng.mu.Lock()
	ng.chanMo = true
	ds := append([]*loiRaGia(nil), ng.daMo...)
	ng.mu.Unlock()
	for _, lr := range ds {
		lr.Close()
	}
	time.Sleep(120 * time.Millisecond)

	// 1) Bo() đóng kết nối đi thẳng ngay (kể cả khi chưa rảnh).
	cBo, err := ql.Noi(ctx, "mBo", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("mBo Noi() đi thẳng lỗi: %v", err)
	}
	defer cBo.Close()
	boErr := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cBo.Read(b[:])
		boErr <- rerr
	}()
	if err := ql.Bo("mBo"); err != nil {
		t.Fatal(err)
	}
	select {
	case rerr := <-boErr:
		if rerr == nil {
			t.Fatal("Bo() phải đóng kết nối đi thẳng")
		}
	case <-time.After(1 * time.Second):
		t.Fatal("Bo() không đóng kết nối đi thẳng")
	}

	// 2) Close() (đóng hệ thống) cũng đóng kết nối đi thẳng.
	cDong, err := ql.Noi(ctx, "mDong", "198.51.100.10", 80)
	if err != nil {
		t.Fatalf("mDong Noi() đi thẳng lỗi: %v", err)
	}
	defer cDong.Close()
	dongErr := make(chan error, 1)
	go func() {
		var b [1]byte
		_, rerr := cDong.Read(b[:])
		dongErr <- rerr
	}()
	ql.Close()
	select {
	case rerr := <-dongErr:
		if rerr == nil {
			t.Fatal("Close() phải đóng kết nối đi thẳng")
		}
	case <-time.After(1 * time.Second):
		t.Fatal("Close() không đóng kết nối đi thẳng")
	}
}

func (n *nguonGia) ThuTu(ma, boNuoc string) []string           { return nil }
func (n *nguonGia) GhiTrang(tt TTLoiRa, trang string, ok bool) {}

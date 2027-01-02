// tun_test.go — thử phần « đầu bên kia » của card mạng ảo bằng 2 ngăn xếp mạng nối lưng nhau (không tạo card thật, không cần Internet).
// 02/01r5 · #173
package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"net/netip"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"golang.org/x/net/dns/dnsmessage"
)

type tunThu struct {
	v  *vnet     // phía Windows (ứng dụng trong VPS)
	ts *tunStack // phía cbvpn
	ql *QuanLy
	ng *nguonGia
}

func tunThuMoi(t *testing.T, dich string, loai string, ngat bool, dns *boDNS) *tunThu {
	t.Helper()
	ng := nguonGiaMoi(dich)
	ng.mu.Lock()
	ng.ipsByCC = map[string][]string{"JP": {"203.0.113.11", "203.0.113.12"}}
	ng.loaiByCC = map[string]string{"JP": loai}
	ng.mu.Unlock()
	be := beMoi(ng, 3, 40)
	ql := quanLyMoi(ng, be, "", nil)
	if _, err := ql.Dat(context.Background(), DatReq{May: tunTenMay, MK: "matkhau1234", CC: "JP", Xoay: "giu", Ngat: ngat}); err != nil {
		t.Fatal(err)
	}
	r := &tunThu{ql: ql, ng: ng}
	ts, err := tunStackMoi(ql, dns, tunMTU, func(b []byte) { r.v.in(b) }, nil)
	if err != nil {
		t.Fatal(err)
	}
	r.ts = ts
	v, err := newVnet(tunIPv4, nil, tunMTU, func(b []byte) { ts.In(b) })
	if err != nil {
		t.Fatal(err)
	}
	r.v = v
	t.Cleanup(func() { v.Close(); ts.Close(); ql.Close(); be.Close() })
	return r
}

func thayGoiNgoai(t *testing.T, fn func(ctx context.Context, network, addr string) (net.Conn, error)) {
	t.Helper()
	cu := goiNgoai
	goiNgoai = fn
	t.Cleanup(func() { goiNgoai = cu })
}

func TestTunTCPQuaDuongRaVaMangNha(t *testing.T) {
	echo, dong := startEchoServer(t)
	defer dong()
	var lanNha int32
	thayGoiNgoai(t, func(ctx context.Context, network, addr string) (net.Conn, error) {
		if addr == "192.168.50.5:445" {
			atomic.AddInt32(&lanNha, 1)
			return (&net.Dialer{}).DialContext(ctx, "tcp", echo)
		}
		return nil, errors.New("không được đi thẳng tới " + addr)
	})
	r := tunThuMoi(t, echo, "vpn", false, nil)
	ctx, huy := context.WithTimeout(context.Background(), 20*time.Second)
	defer huy()

	// 1 MB đi + về nguyên vẹn
	c, err := r.v.dialTCP(ctx, netip.MustParseAddrPort("198.51.100.20:80"))
	if err != nil {
		t.Fatalf("không nối được qua card ảo: %v", err)
	}
	gui := bytes.Repeat([]byte("cloudblue-0123456789abcdef-"), 40000)
	go func() {
		_, _ = c.Write(gui)
		_ = c.(interface{ CloseWrite() error }).CloseWrite()
	}()
	_ = c.SetReadDeadline(time.Now().Add(15 * time.Second))
	nhan, err := io.ReadAll(c)
	if err != nil || !bytes.Equal(nhan, gui) {
		t.Fatalf("dữ liệu sai: %d/%d byte, lỗi %v", len(nhan), len(gui), err)
	}
	_ = c.Close()

	// máy khác trong mạng nhà (mạng con khác) → đi thẳng, không qua VPN
	c, err = r.v.dialTCP(ctx, netip.MustParseAddrPort("192.168.50.5:445"))
	if err != nil {
		t.Fatalf("mất đường tới mạng nhà: %v", err)
	}
	_ = c.Close()
	if atomic.LoadInt32(&lanNha) != 1 {
		t.Fatal("mạng nhà không đi thẳng")
	}

	// địa chỉ cấm + chính card ảo → từ chối nhanh
	for _, a := range []string{"169.254.9.9:80", "10.254.77.1:80", "198.51.100.20:25"} {
		t0 := time.Now()
		c, err := r.v.dialTCP(ctx, netip.MustParseAddrPort(a))
		if err == nil {
			_ = c.Close()
			t.Errorf("%s phải bị từ chối", a)
		}
		if time.Since(t0) > 2*time.Second {
			t.Errorf("%s: từ chối quá chậm (%v)", a, time.Since(t0))
		}
	}
}

func TestTunTCPDichLoiThiTuChoiNgay(t *testing.T) {
	r := tunThuMoi(t, "127.0.0.1:1", "vpn", false, nil)
	r.ng.mu.Lock()
	for _, l := range r.ng.daMo {
		l.dialHook = func(*loiRaGia, context.Context, string, uint16) (net.Conn, error) { return nil, errDich }
	}
	r.ng.mu.Unlock()
	ctx, huy := context.WithTimeout(context.Background(), 8*time.Second)
	defer huy()
	t0 := time.Now()
	if c, err := r.v.dialTCP(ctx, netip.MustParseAddrPort("198.51.100.21:443")); err == nil {
		_ = c.Close()
		t.Fatal("đích hỏng mà ứng dụng lại thấy nối được")
	}
	if time.Since(t0) > 3*time.Second {
		t.Fatalf("báo lỗi quá chậm: %v", time.Since(t0))
	}
}

func udpEcho(t *testing.T) string {
	t.Helper()
	pc, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = pc.Close() })
	go func() {
		b := make([]byte, 2048)
		for {
			n, a, err := pc.ReadFrom(b)
			if err != nil {
				return
			}
			_, _ = pc.WriteTo(b[:n], a)
		}
	}()
	return pc.LocalAddr().String()
}

func hoiUDP(c net.Conn, s string) (string, error) {
	_ = c.SetDeadline(time.Now().Add(3 * time.Second))
	if _, err := c.Write([]byte(s)); err != nil {
		return "", err
	}
	b := make([]byte, 2048)
	n, err := c.Read(b)
	return string(b[:n]), err
}

func TestTunUDP(t *testing.T) {
	echo := udpEcho(t)
	var thang int32
	thayGoiNgoai(t, func(ctx context.Context, network, addr string) (net.Conn, error) {
		atomic.AddInt32(&thang, 1)
		return (&net.Dialer{}).DialContext(ctx, "udp4", echo)
	})
	// đường không chuyển được UDP → game UDP đi thẳng
	r := tunThuMoi(t, "127.0.0.1:1", "tor", false, nil)
	c, err := r.v.dialUDP(netip.MustParseAddrPort("198.51.100.30:5000"))
	if err != nil {
		t.Fatal(err)
	}
	if s, err := hoiUDP(c, "xin chao"); err != nil || s != "xin chao" {
		t.Fatalf("UDP đi thẳng hỏng: %q %v", s, err)
	}
	_ = c.Close()
	// QUIC (443) luôn bị từ chối, không lọt ra ngoài
	truoc := atomic.LoadInt32(&thang)
	c, _ = r.v.dialUDP(netip.MustParseAddrPort("198.51.100.30:443"))
	if s, err := hoiUDP(c, "quic"); err == nil {
		t.Fatalf("UDP 443 phải bị từ chối, lại nhận %q", s)
	}
	_ = c.Close()
	if atomic.LoadInt32(&thang) != truoc {
		t.Fatal("UDP 443 lọt ra mạng thường")
	}
	// 02/01r7 · #181: app cũ gửi ngat=true cũng không bị cắt mạng, UDP vẫn đi mạng thường
	r2 := tunThuMoi(t, "127.0.0.1:1", "tor", true, nil)
	c, err = r2.v.dialUDP(netip.MustParseAddrPort("198.51.100.30:5000"))
	if err != nil {
		t.Fatal(err)
	}
	if s, err := hoiUDP(c, "con mang"); err != nil || s != "con mang" {
		t.Fatalf("UDP phải đi mạng thường kể cả khi app cũ gửi ngat=true: %q %v", s, err)
	}
	_ = c.Close()
	if atomic.LoadInt32(&thang) != truoc+1 {
		t.Fatalf("UDP phải đi mạng thường đúng 1 lần, nhận %d (trước %d)", atomic.LoadInt32(&thang), truoc)
	}
}

// ---------------------------------------------------------------- DNS

func goiDNS(t *testing.T, id uint16, ten string, loai dnsmessage.Type) []byte {
	t.Helper()
	b := dnsmessage.NewBuilder(nil, dnsmessage.Header{ID: id, RecursionDesired: true})
	_ = b.StartQuestions()
	if err := b.Question(dnsmessage.Question{Name: dnsmessage.MustNewName(ten), Type: loai, Class: dnsmessage.ClassINET}); err != nil {
		t.Fatal(err)
	}
	m, err := b.Finish()
	if err != nil {
		t.Fatal(err)
	}
	return m
}

func traLoiA(q []byte, ip [4]byte, ttl uint32) []byte {
	var p dnsmessage.Parser
	h, _ := p.Start(q)
	cau, _ := p.Question()
	b := dnsmessage.NewBuilder(nil, dnsmessage.Header{ID: h.ID, Response: true, RecursionAvailable: true})
	b.EnableCompression()
	_ = b.StartQuestions()
	_ = b.Question(cau)
	_ = b.StartAnswers()
	_ = b.AResource(dnsmessage.ResourceHeader{Name: cau.Name, Class: dnsmessage.ClassINET, TTL: ttl}, dnsmessage.AResource{A: ip})
	m, _ := b.Finish()
	return m
}

func docA(m []byte) (id uint16, rc dnsmessage.RCode, a []string) {
	var p dnsmessage.Parser
	h, err := p.Start(m)
	if err != nil {
		return 0, 99, nil
	}
	_ = p.SkipAllQuestions()
	for {
		rh, err := p.AnswerHeader()
		if err != nil {
			break
		}
		if rh.Type == dnsmessage.TypeA {
			r, err := p.AResource()
			if err != nil {
				break
			}
			a = append(a, netip.AddrFrom4(r.A).String())
			continue
		}
		_ = p.SkipAnswer()
	}
	return h.ID, h.RCode, a
}

// dnsGia = máy DNS kiểu TCP giả, đếm số câu hỏi + số kết nối.
type dnsGia struct {
	hoi, noi int32
	hong     int32 // 1 = đóng kết nối ngay khi nhận câu hỏi
}

func (g *dnsGia) dial(context.Context, string, uint16) (net.Conn, error) {
	atomic.AddInt32(&g.noi, 1)
	a, b := net.Pipe()
	go func() {
		defer b.Close()
		var mu sync.Mutex
		for {
			var l [2]byte
			if _, err := io.ReadFull(b, l[:]); err != nil {
				return
			}
			q := make([]byte, binary.BigEndian.Uint16(l[:]))
			if _, err := io.ReadFull(b, q); err != nil {
				return
			}
			atomic.AddInt32(&g.hoi, 1)
			if atomic.LoadInt32(&g.hong) == 1 {
				return
			}
			go func() {
				m := traLoiA(q, [4]byte{203, 0, 113, 77}, 300)
				mu.Lock()
				defer mu.Unlock()
				_, _ = b.Write(append([]byte{byte(len(m) >> 8), byte(len(m))}, m...))
			}()
		}
	}()
	return a, nil
}

func TestDNS(t *testing.T) {
	g := &dnsGia{}
	pc, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer pc.Close()
	var vatLy int32
	go func() {
		b := make([]byte, 2048)
		for {
			n, a, err := pc.ReadFrom(b)
			if err != nil {
				return
			}
			atomic.AddInt32(&vatLy, 1)
			_, _ = pc.WriteTo(traLoiA(append([]byte(nil), b[:n]...), [4]byte{192, 0, 2, 9}, 300), a)
		}
	}()
	d := boDNSMoi([]string{"cloudblue.vn", "supabase.co"}, g.dial, func() []string { return []string{pc.LocalAddr().String()} },
		func(ctx context.Context, addr string) (net.Conn, error) {
			return (&net.Dialer{}).DialContext(ctx, "udp4", addr)
		}, nil)
	defer d.Close()
	ctx := context.Background()

	id, rc, a := docA(d.XuLy(ctx, goiDNS(t, 4321, "Example.COM.", dnsmessage.TypeA)))
	if id != 4321 || rc != 0 || len(a) != 1 || a[0] != "203.0.113.77" {
		t.Fatalf("hỏi qua VPN sai: %d %v %v", id, rc, a)
	}
	// lần 2 lấy từ đệm, vẫn đúng ID của người hỏi
	id, _, a = docA(d.XuLy(ctx, goiDNS(t, 99, "example.com.", dnsmessage.TypeA)))
	if id != 99 || len(a) != 1 || atomic.LoadInt32(&g.hoi) != 1 {
		t.Fatalf("đệm DNS sai: id=%d a=%v hỏi=%d", id, a, g.hoi)
	}
	// IPv6 và HTTPS/SVCB → rỗng, không hỏi ra ngoài
	for _, l := range []dnsmessage.Type{dnsmessage.TypeAAAA, dnsTypeHTTPS, dnsTypeSVCB} {
		if _, rc, a := docA(d.XuLy(ctx, goiDNS(t, 7, "v6.example.com.", l))); rc != 0 || len(a) != 0 {
			t.Errorf("loại %v phải rỗng, lại %v %v", l, rc, a)
		}
	}
	if atomic.LoadInt32(&g.hoi) != 1 {
		t.Error("câu hỏi IPv6 lọt ra ngoài")
	}
	// tên của CloudBlue + tên trong mạng nhà → DNS của card vật lý
	for i, ten := range []string{"cloudblue.vn.", "phone9.cloudblue.vn.", "abc.supabase.co.", "maytinh.", "nas.local."} {
		if _, _, a := docA(d.XuLy(ctx, goiDNS(t, 8, ten, dnsmessage.TypeA))); len(a) != 1 || a[0] != "192.0.2.9" {
			t.Errorf("%s không đi DNS thường: %v", ten, a)
		}
		if int(atomic.LoadInt32(&vatLy)) != i+1 {
			t.Errorf("%s: DNS thường nhận %d câu", ten, vatLy)
		}
	}
	if _, _, a := docA(d.XuLy(ctx, goiDNS(t, 8, "gia-cloudblue.vn.", dnsmessage.TypeA))); len(a) != 1 || a[0] != "203.0.113.77" {
		t.Errorf("tên giống giống không được đi thẳng: %v", a)
	}
	// 40 câu cùng lúc dùng chung kết nối, không lẫn ID
	var wg sync.WaitGroup
	for i := 0; i < 40; i++ {
		i := i
		wg.Add(1)
		go func() {
			defer wg.Done()
			ten := "t" + string(rune('a'+i%26)) + string(rune('a'+i/26)) + ".example.net."
			if id, _, a := docA(d.XuLy(ctx, goiDNS(t, uint16(1000+i), ten, dnsmessage.TypeA))); id != uint16(1000+i) || len(a) != 1 {
				t.Errorf("câu %d sai: %d %v", i, id, a)
			}
		}()
	}
	wg.Wait()
	// đổi IP → xoá đệm, hỏi lại
	n := atomic.LoadInt32(&g.hoi)
	d.XoaDem()
	_ = d.XuLy(ctx, goiDNS(t, 1, "example.com.", dnsmessage.TypeA))
	if atomic.LoadInt32(&g.hoi) != n+1 {
		t.Error("đổi IP rồi mà vẫn dùng đệm cũ")
	}
	// máy DNS hỏng → báo lỗi SERVFAIL, không treo
	atomic.StoreInt32(&g.hong, 1)
	t0 := time.Now()
	if _, rc, _ := docA(d.XuLy(ctx, goiDNS(t, 2, "hong.example.org.", dnsmessage.TypeA))); rc != dnsmessage.RCodeServerFailure {
		t.Errorf("phải SERVFAIL, lại %v", rc)
	}
	if time.Since(t0) > 6*time.Second {
		t.Errorf("DNS hỏng mà treo %v", time.Since(t0))
	}
	// gói rác không làm chết tiến trình
	for _, b := range [][]byte{nil, {1}, bytes.Repeat([]byte{0xff}, 12), bytes.Repeat([]byte{0xc0}, 64), goiDNS(t, 3, "x.y.", dnsmessage.TypeA)[:20]} {
		_ = d.XuLy(ctx, b)
	}
}

func TestTunDNSQuaCardAo(t *testing.T) {
	g := &dnsGia{}
	d := boDNSMoi(nil, g.dial, nil, nil, nil)
	defer d.Close()
	r := tunThuMoi(t, "127.0.0.1:1", "vpn", false, d)
	// bất kỳ máy DNS nào ứng dụng hỏi cũng bị hứng lại
	for _, may := range []string{"10.254.77.1:53", "8.8.4.4:53"} {
		c, err := r.v.dialUDP(netip.MustParseAddrPort(may))
		if err != nil {
			t.Fatal(err)
		}
		s, err := hoiUDP(c, string(goiDNS(t, 77, "qua-card.example.", dnsmessage.TypeA)))
		_ = c.Close()
		if err != nil {
			t.Fatalf("%s: %v", may, err)
		}
		if id, _, a := docA([]byte(s)); id != 77 || len(a) != 1 {
			t.Fatalf("%s: %d %v", may, id, a)
		}
	}
}

// Đồng hồ của ngăn xếp mạng phải luôn tăng: 2 lần đọc liền nhau không bao giờ bằng nhau (bằng nhau = độ trễ 0 = bản gVisor cũ đứng vĩnh viễn).
func TestDongHoMangLuonTang(t *testing.T) {
	d := dongHoMoi()
	var wg sync.WaitGroup
	for k := 0; k < 4; k++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			cu := d.NowMonotonic()
			for i := 0; i < 20000; i++ {
				m := d.NowMonotonic()
				if !m.After(cu) {
					t.Errorf("đồng hồ đứng lại: %v rồi %v", cu, m)
					return
				}
				cu = m
			}
		}()
	}
	wg.Wait()
	a, t0 := d.NowMonotonic(), time.Now()
	time.Sleep(120 * time.Millisecond)
	that, do := time.Since(t0), d.NowMonotonic().Sub(a)
	if lech := do - that; lech < -25*time.Millisecond || lech > 25*time.Millisecond {
		t.Fatalf("đồng hồ chạy sai nhịp: %v so với %v", do, that)
	}
}

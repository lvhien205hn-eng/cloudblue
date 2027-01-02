package main

import (
	"context"
	"encoding/binary"
	"io"
	"net"
	"sync"
	"testing"
	"time"
)

// socksDial thực hiện bắt tay SOCKS5 user/pass và gửi lệnh CONNECT, trả về kết nối + mã rep.
func socksDial(socksAddr, user, pass string, atyp byte, dst []byte, port uint16) (net.Conn, byte, error) {
	c, err := net.DialTimeout("tcp", socksAddr, 5*time.Second)
	if err != nil {
		return nil, 0xFF, err
	}
	_ = c.SetDeadline(time.Now().Add(8 * time.Second))

	// Chào với phương thức 0x02 (user/pass).
	if _, err := c.Write([]byte{0x05, 0x01, 0x02}); err != nil {
		c.Close()
		return nil, 0xFF, err
	}
	var m [2]byte
	if _, err := io.ReadFull(c, m[:]); err != nil {
		c.Close()
		return nil, 0xFF, err
	}
	if m[0] != 0x05 || m[1] != 0x02 {
		c.Close()
		return nil, 0xFF, io.ErrUnexpectedEOF
	}

	// Xác thực user/pass.
	auth := make([]byte, 0, 3+len(user)+len(pass))
	auth = append(auth, 0x01, byte(len(user)))
	auth = append(auth, []byte(user)...)
	auth = append(auth, byte(len(pass)))
	auth = append(auth, []byte(pass)...)
	if _, err := c.Write(auth); err != nil {
		c.Close()
		return nil, 0xFF, err
	}
	var aresp [2]byte
	if _, err := io.ReadFull(c, aresp[:]); err != nil {
		c.Close()
		return nil, 0xFF, err
	}
	if aresp[1] != 0x00 {
		c.Close()
		return nil, 0xFE, nil // sai mật khẩu
	}

	// Gửi CONNECT.
	req := make([]byte, 0, 6+len(dst))
	req = append(req, 0x05, 0x01, 0x00, atyp)
	req = append(req, dst...)
	var pb [2]byte
	binary.BigEndian.PutUint16(pb[:], port)
	req = append(req, pb[:]...)
	if _, err := c.Write(req); err != nil {
		c.Close()
		return nil, 0xFF, err
	}

	var resp [10]byte
	if _, err := io.ReadFull(c, resp[:]); err != nil {
		c.Close()
		return nil, 0xFF, err
	}
	_ = c.SetDeadline(time.Time{})
	if resp[1] != 0x00 {
		c.Close()
		return nil, resp[1], nil
	}
	return c, 0x00, nil
}

func startTestSocks(t *testing.T, ql *QuanLy) (string, *SocksServer) {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	sv := socksMoi(ql, nil)
	go sv.PhucVu(ln)
	t.Cleanup(sv.Close)
	return ln.Addr().String(), sv
}

func TestSocksDatNuocVaTaiVaSaiMatKhau(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	if _, err := ql.Dat(context.Background(), DatReq{May: "m1", MK: "matkhau_dung", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	saddr, _ := startTestSocks(t, ql)

	// 1) Đúng mật khẩu → tải qua SOCKS5 thành công.
	c, rep, err := socksDial(saddr, "m1", "matkhau_dung", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x00 {
		t.Fatalf("kỳ vọng nối thành công, rep=%#x err=%v", rep, err)
	}
	msg := "xin chao cbvpn"
	if _, err := c.Write([]byte(msg)); err != nil {
		t.Fatal(err)
	}
	buf := make([]byte, len(msg))
	if _, err := io.ReadFull(c, buf); err != nil {
		t.Fatal(err)
	}
	c.Close()
	if string(buf) != msg {
		t.Fatalf("dữ liệu tải sai: %q", string(buf))
	}

	// 2) Sai mật khẩu → từ chối; sai quá 30 lần/phút → từ chối nhanh.
	for i := 0; i < 32; i++ {
		_, rep, err := socksDial(saddr, "m1", "sai_roi_123", 0x01, []byte{198, 51, 100, 10}, 80)
		if err != nil || rep != 0xFE {
			t.Fatalf("lần %d sai mật khẩu phải trả 0xFE, nhận rep=%#x err=%v", i, rep, err)
		}
	}
	// Ngay sau khi bị cấm 1 phút, kể cả mật khẩu đúng cũng bị từ chối nhanh.
	_, rep, err = socksDial(saddr, "m1", "matkhau_dung", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0xFE {
		t.Fatalf("sau >30 lần sai phải từ chối nhanh, nhận rep=%#x err=%v", rep, err)
	}
}

func TestSocksDiaChiCam(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	ng.remoteByDom = map[string]string{
		"noibo.test": "192.168.1.50",
		"ok.test":    "198.51.100.88",
	}
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	if _, err := ql.Dat(context.Background(), DatReq{May: "m1", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	saddr, _ := startTestSocks(t, ql)

	cases := []struct {
		ten  string
		atyp byte
		dst  []byte
		port uint16
		want byte
	}{
		{"loopback", 0x01, []byte{127, 0, 0, 1}, 80, 0x02},
		{"rfc1918", 0x01, []byte{192, 168, 1, 1}, 80, 0x02},
		{"cgnat", 0x01, []byte{100, 64, 0, 1}, 80, 0x02},
		{"ipv6_loopback", 0x04, net.ParseIP("::1").To16(), 80, 0x02},
		{"ipv6_public", 0x04, net.ParseIP("2606:4700::1").To16(), 80, 0x04},
		{"domain_noibo", 0x03, append([]byte{byte(len("noibo.test"))}, []byte("noibo.test")...), 80, 0x02},
		{"cong_25", 0x01, []byte{198, 51, 100, 10}, 25, 0x02},
		{"domain_hop_le", 0x03, append([]byte{byte(len("ok.test"))}, []byte("ok.test")...), 80, 0x00},
	}

	for _, tc := range cases {
		c, rep, err := socksDial(saddr, "m1", "matkhau1234", tc.atyp, tc.dst, tc.port)
		if c != nil {
			c.Close()
		}
		if err != nil {
			t.Fatalf("%s: lỗi không mong muốn %v", tc.ten, err)
		}
		if rep != tc.want {
			t.Fatalf("%s: kỳ vọng rep=%#x, nhận %#x", tc.ten, tc.want, rep)
		}
	}
}

func TestSocksNgatTrueVaFalseVaDuongChet(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	ql.choNoiLai = 300 * time.Millisecond
	ql.buocThuLai = []time.Duration{50 * time.Millisecond, 100 * time.Millisecond}
	defer ql.Close()

	// Thay goiNgoai tạm để nối thẳng tới echoAddr (không cần mạng ngoài).
	origGoiNgoai := goiNgoai
	goiNgoai = func(ctx context.Context, network, addr string) (net.Conn, error) {
		var d net.Dialer
		return d.DialContext(ctx, "tcp", echoAddr)
	}
	defer func() { goiNgoai = origGoiNgoai }()

	if _, err := ql.Dat(context.Background(), DatReq{May: "ngatOn", MK: "matkhau1234", CC: "JP", Ngat: true}); err != nil {
		t.Fatal(err)
	}
	if _, err := ql.Dat(context.Background(), DatReq{May: "ngatOff", MK: "matkhau1234", CC: "US", Ngat: false}); err != nil {
		t.Fatal(err)
	}
	saddr, _ := startTestSocks(t, ql)

	// Chặn mở đường mới và đánh sập đường đang dùng.
	ng.mu.Lock()
	ng.chanMo = true
	ds := append([]*loiRaGia(nil), ng.daMo...)
	ng.mu.Unlock()
	for _, lr := range ds {
		lr.Close()
	}
	time.Sleep(50 * time.Millisecond)

	// ngat=true khi không còn đường → mã 0x01.
	_, rep, err := socksDial(saddr, "ngatOn", "matkhau1234", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x01 {
		t.Fatalf("ngat=true khi mất đường phải trả 0x01, nhận rep=%#x err=%v", rep, err)
	}

	// ngat=false khi không còn đường → đi thẳng qua goiNgoai và chạy được.
	c, rep, err := socksDial(saddr, "ngatOff", "matkhau1234", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x00 {
		t.Fatalf("ngat=false phải đi thẳng thành công, nhận rep=%#x err=%v", rep, err)
	}
	_, _ = c.Write([]byte("hi"))
	var b [2]byte
	if _, err := io.ReadFull(c, b[:]); err != nil || string(b[:]) != "hi" {
		t.Fatalf("đi thẳng lỗi: %v %q", err, string(b[:]))
	}
	c.Close()

	// Mở lại nguồn → SOCKS trên ngatOn chờ đường nối lại rồi chạy được.
	ql.choNoiLai = 3 * time.Second
	ng.mu.Lock()
	ng.chanMo = false
	ng.mu.Unlock()

	c2, rep, err := socksDial(saddr, "ngatOn", "matkhau1234", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x00 {
		t.Fatalf("SOCKS phải chờ đường tự nối lại rồi chạy được, nhận rep=%#x err=%v", rep, err)
	}
	c2.Close()
}

func TestSocks200KetNoiSongSong(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	if _, err := ql.Dat(context.Background(), DatReq{May: "song", MK: "matkhau1234", CC: "JP"}); err != nil {
		t.Fatal(err)
	}
	saddr, _ := startTestSocks(t, ql)

	const N = 200
	var wg sync.WaitGroup
	errCh := make(chan error, N)
	for i := 0; i < N; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			c, rep, err := socksDial(saddr, "song", "matkhau1234", 0x01, []byte{198, 51, 100, 10}, 80)
			if err != nil {
				errCh <- err
				return
			}
			if rep != 0x00 {
				errCh <- io.ErrUnexpectedEOF
				return
			}
			defer c.Close()
			if _, err := c.Write([]byte("ping")); err != nil {
				errCh <- err
				return
			}
			var b [4]byte
			if _, err := io.ReadFull(c, b[:]); err != nil {
				errCh <- err
				return
			}
		}()
	}
	wg.Wait()
	close(errCh)
	for err := range errCh {
		t.Fatalf("kết nối song song lỗi: %v", err)
	}
}

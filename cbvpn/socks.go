// socks.go — máy chủ SOCKS5 bắt buộc user/pass, chặn địa chỉ cấm, giới hạn kết nối (02/01r5 · #173).
package main

import (
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"net/netip"
	"sync"
	"sync/atomic"
	"time"
)

const (
	socksMaxPerMay = 600
	socksMaxTong   = 6000
	socksBufSize   = 32 * 1024
)

var socksBufPool = sync.Pool{
	New: func() any {
		b := make([]byte, socksBufSize)
		return &b
	},
}

type thongKeSai struct {
	batDau time.Time
	dem    int
	camDen time.Time
}

// SocksServer phục vụ SOCKS5 trên một hoặc nhiều cổng nghe.
type SocksServer struct {
	ql           *QuanLy
	log          func(string, ...any)
	hanBatTay    time.Duration
	hanKhongHoat time.Duration
	hanNuaDong   time.Duration
	hanGoi       time.Duration
	treBiKhoa    time.Duration

	tong    int64
	muMay   sync.Mutex
	theoMay map[string]int

	muSai sync.Mutex
	saiMK map[string]*thongKeSai

	muLn sync.Mutex
	lns  []net.Listener
	dong bool
}

func socksMoi(ql *QuanLy, logFn func(string, ...any)) *SocksServer {
	if logFn == nil {
		logFn = func(string, ...any) {}
	}
	return &SocksServer{
		ql:           ql,
		log:          logFn,
		hanBatTay:    10 * time.Second,
		hanKhongHoat: 40 * time.Minute,
		hanNuaDong:   90 * time.Second,
		hanGoi:       20 * time.Second,
		treBiKhoa:    2 * time.Second,
		theoMay:      make(map[string]int),
		saiMK:        make(map[string]*thongKeSai),
	}
}

func (s *SocksServer) dangKyLn(ln net.Listener) bool {
	s.muLn.Lock()
	if s.dong {
		s.muLn.Unlock()
		_ = ln.Close()
		return false
	}
	s.lns = append(s.lns, ln)
	s.muLn.Unlock()
	return true
}

func (s *SocksServer) huyDangKyLn(ln net.Listener) {
	s.muLn.Lock()
	for i, x := range s.lns {
		if x == ln {
			s.lns = append(s.lns[:i], s.lns[i+1:]...)
			break
		}
	}
	s.muLn.Unlock()
}

// PhucVu nhận kết nối từ listener ln cho tới khi ln đóng.
func (s *SocksServer) PhucVu(ln net.Listener) {
	if !s.dangKyLn(ln) {
		return
	}
	s.phucVuLn(ln)
}

func (s *SocksServer) phucVuLn(ln net.Listener) {
	defer s.huyDangKyLn(ln)
	for {
		c, err := ln.Accept()
		if err != nil {
			s.muLn.Lock()
			daDong := s.dong
			s.muLn.Unlock()
			if daDong || errors.Is(err, net.ErrClosed) {
				return
			}
			time.Sleep(20 * time.Millisecond)
			continue
		}
		go s.xuLy(c)
	}
}

// Nghe trả về danh sách các địa chỉ SOCKS5 đang nghe thật.
func (s *SocksServer) Nghe() []string {
	s.muLn.Lock()
	defer s.muLn.Unlock()
	out := make([]string, 0, len(s.lns))
	for _, ln := range s.lns {
		out = append(out, ln.Addr().String())
	}
	return out
}

// Close đóng mọi listener SOCKS5.
func (s *SocksServer) Close() {
	s.muLn.Lock()
	if s.dong {
		s.muLn.Unlock()
		return
	}
	s.dong = true
	lns := s.lns
	s.lns = nil
	s.muLn.Unlock()
	for _, ln := range lns {
		_ = ln.Close()
	}
}

func (s *SocksServer) biCamThu(ip string) bool {
	s.muSai.Lock()
	defer s.muSai.Unlock()
	tk, ok := s.saiMK[ip]
	if !ok {
		return false
	}
	return time.Now().Before(tk.camDen)
}

func (s *SocksServer) ghiSaiMK(ip string) {
	now := time.Now()
	s.muSai.Lock()
	defer s.muSai.Unlock()
	tk, ok := s.saiMK[ip]
	if !ok {
		if len(s.saiMK) > 4096 {
			for k, v := range s.saiMK {
				if now.After(v.camDen) && now.Sub(v.batDau) > 2*time.Minute {
					delete(s.saiMK, k)
				}
			}
		}
		tk = &thongKeSai{batDau: now}
		s.saiMK[ip] = tk
	}
	if now.Sub(tk.batDau) > time.Minute {
		tk.batDau = now
		tk.dem = 1
		return
	}
	tk.dem++
	if tk.dem >= 30 {
		tk.camDen = now.Add(time.Minute)
	}
}

func (s *SocksServer) datSlotMay(ten string) bool {
	s.muMay.Lock()
	defer s.muMay.Unlock()
	if s.theoMay[ten] >= socksMaxPerMay {
		return false
	}
	s.theoMay[ten]++
	return true
}

func (s *SocksServer) traSlotMay(ten string) {
	s.muMay.Lock()
	if s.theoMay[ten] > 1 {
		s.theoMay[ten]--
	} else {
		delete(s.theoMay, ten)
	}
	s.muMay.Unlock()
}

func cauHinhTCP(c net.Conn) {
	if tc, ok := c.(*net.TCPConn); ok {
		_ = tc.SetKeepAlive(true)
		_ = tc.SetKeepAlivePeriod(30 * time.Second)
		_ = tc.SetNoDelay(true)
	}
}

func (s *SocksServer) xuLy(c net.Conn) {
	defer c.Close()

	// Chỉ nhận người gọi từ loopback / mạng nội bộ và lấy IP người gọi để đếm sai mật khẩu.
	ipKhach := ""
	if ta, ok := c.RemoteAddr().(*net.TCPAddr); ok {
		a, ok := netip.AddrFromSlice(ta.IP)
		if !ok || !diaChiNoiBo(a) {
			return
		}
		ipKhach = a.Unmap().String()
	} else if c.RemoteAddr() != nil {
		if h, _, err := net.SplitHostPort(c.RemoteAddr().String()); err == nil {
			ipKhach = h
		} else {
			ipKhach = c.RemoteAddr().String()
		}
	}

	if atomic.AddInt64(&s.tong, 1) > socksMaxTong {
		atomic.AddInt64(&s.tong, -1)
		return
	}
	defer atomic.AddInt64(&s.tong, -1)

	cauHinhTCP(c)
	_ = c.SetDeadline(time.Now().Add(s.hanBatTay))

	// 1) Chào SOCKS5 (RFC 1928)
	var hdr [2]byte
	if _, err := io.ReadFull(c, hdr[:]); err != nil || hdr[0] != 0x05 {
		return
	}
	nMethods := int(hdr[1])
	if nMethods == 0 {
		return
	}
	methods := make([]byte, nMethods)
	if _, err := io.ReadFull(c, methods); err != nil {
		return
	}
	coUserPass := false
	for _, m := range methods {
		if m == 0x02 {
			coUserPass = true
			break
		}
	}
	if !coUserPass {
		_, _ = c.Write([]byte{0x05, 0xFF})
		return
	}
	if _, err := c.Write([]byte{0x05, 0x02}); err != nil {
		return
	}

	// 2) Xác thực user/pass (RFC 1929)
	var ahdr [2]byte
	if _, err := io.ReadFull(c, ahdr[:]); err != nil || ahdr[0] != 0x01 {
		return
	}
	ulen := int(ahdr[1])
	ubuf := make([]byte, ulen+1)
	if _, err := io.ReadFull(c, ubuf); err != nil {
		return
	}
	user := string(ubuf[:ulen])
	plen := int(ubuf[ulen])
	pbuf := make([]byte, plen)
	if plen > 0 {
		if _, err := io.ReadFull(c, pbuf); err != nil {
			return
		}
	}
	pass := string(pbuf)

	// Kiểm mật khẩu TRƯỚC: đúng luôn cho vào; sai mới đếm theo IP người gọi.
	if user == "" || !s.ql.XacThuc(user, pass) {
		biKhoa := s.biCamThu(ipKhach)
		s.ghiSaiMK(ipKhach)
		if biKhoa && s.treBiKhoa > 0 {
			_ = c.SetDeadline(time.Now().Add(s.treBiKhoa + 5*time.Second))
			t := time.NewTimer(s.treBiKhoa)
			select {
			case <-t.C:
			case <-s.ql.ctx.Done():
				t.Stop()
				return
			}
		}
		_, _ = c.Write([]byte{0x01, 0x01})
		return
	}
	if !s.datSlotMay(user) {
		_, _ = c.Write([]byte{0x01, 0x01})
		return
	}
	defer s.traSlotMay(user)

	if _, err := c.Write([]byte{0x01, 0x00}); err != nil {
		return
	}

	// 3) Yêu cầu CONNECT
	var req [4]byte
	if _, err := io.ReadFull(c, req[:]); err != nil || req[0] != 0x05 {
		return
	}
	if req[1] != 0x01 {
		guiTraLoiSocks(c, 0x07) // không hỗ trợ lệnh khác CONNECT
		return
	}

	var host string
	isV6 := false
	switch req[3] {
	case 0x01: // IPv4
		var ip [4]byte
		if _, err := io.ReadFull(c, ip[:]); err != nil {
			return
		}
		host = netip.AddrFrom4(ip).String()
	case 0x03: // Tên miền
		var lb [1]byte
		if _, err := io.ReadFull(c, lb[:]); err != nil {
			return
		}
		dlen := int(lb[0])
		if dlen == 0 {
			guiTraLoiSocks(c, 0x04)
			return
		}
		dbuf := make([]byte, dlen)
		if _, err := io.ReadFull(c, dbuf); err != nil {
			return
		}
		host = string(dbuf)
	case 0x04: // IPv6
		var ip [16]byte
		if _, err := io.ReadFull(c, ip[:]); err != nil {
			return
		}
		a := netip.AddrFrom16(ip)
		host = a.String()
		isV6 = true
	default:
		guiTraLoiSocks(c, 0x08)
		return
	}

	var pbytes [2]byte
	if _, err := io.ReadFull(c, pbytes[:]); err != nil {
		return
	}
	port := binary.BigEndian.Uint16(pbytes[:])

	// Xoá hạn bắt tay trước khi quay số ra ngoài.
	_ = c.SetDeadline(time.Time{})

	if port == 25 {
		guiTraLoiSocks(c, 0x02)
		return
	}
	if isV6 {
		if a, err := netip.ParseAddr(host); err == nil && diaChiCam(a) {
			guiTraLoiSocks(c, 0x02)
			return
		}
		guiTraLoiSocks(c, 0x04)
		return
	}

	dialCtx, cancel := context.WithTimeout(s.ql.ctx, s.hanGoi)
	dich, err := s.ql.Noi(dialCtx, user, host, port)
	cancel()
	if err != nil {
		guiTraLoiSocks(c, maLoiSocks(err))
		return
	}
	defer dich.Close()
	cauHinhTCP(dich)

	if err := guiTraLoiSocks(c, 0x00); err != nil {
		return
	}

	// 4) Chuyển dữ liệu 2 chiều với bộ đệm sync.Pool, CloseWrite, hết hạn im lặng 40 phút và nửa đóng 90 giây.
	chuyenHaiChieuNua(c, dich, s.hanKhongHoat, s.hanNuaDong)
}

func maLoiSocks(err error) byte {
	if errors.Is(err, errCam) {
		return 0x02
	}
	if errors.Is(err, errKhongDuong) {
		return 0x01
	}
	if errors.Is(err, errDich) || errors.Is(err, context.DeadlineExceeded) {
		return 0x04
	}
	var ne net.Error
	if errors.As(err, &ne) && ne.Timeout() {
		return 0x04
	}
	return 0x04
}

func guiTraLoiSocks(c net.Conn, rep byte) error {
	resp := [10]byte{0x05, rep, 0x00, 0x01, 0, 0, 0, 0, 0, 0}
	_, err := c.Write(resp[:])
	return err
}

func closeWrite(c net.Conn) {
	if cw, ok := c.(interface{ CloseWrite() error }); ok {
		_ = cw.CloseWrite()
	}
}

func chuyenHaiChieu(a, b net.Conn, han time.Duration) {
	chuyenHaiChieuNua(a, b, han, 90*time.Second)
}

func chuyenHaiChieuNua(khach, dich net.Conn, han, hanNuaDong time.Duration) {
	var (
		mu      sync.Mutex
		nuaDong bool
		daDong  bool
	)

	hanHienTaiLocked := func() time.Duration {
		d := han
		if nuaDong && hanNuaDong > 0 && (d <= 0 || hanNuaDong < d) {
			d = hanNuaDong
		}
		return d
	}

	datHanDoc := func(c net.Conn) {
		mu.Lock()
		if !daDong {
			if d := hanHienTaiLocked(); d > 0 {
				_ = c.SetReadDeadline(time.Now().Add(d))
			}
		}
		mu.Unlock()
	}

	datHanGhi := func(c net.Conn) {
		mu.Lock()
		if !daDong {
			if d := hanHienTaiLocked(); d > 0 {
				_ = c.SetWriteDeadline(time.Now().Add(d))
			}
		}
		mu.Unlock()
	}

	dongCaHai := func() {
		mu.Lock()
		already := daDong
		daDong = true
		mu.Unlock()
		if !already {
			_ = khach.Close()
			_ = dich.Close()
		}
	}

	baoNuaDong := func(conLai net.Conn) {
		mu.Lock()
		was := nuaDong
		nuaDong = true
		if !daDong && !was && hanNuaDong > 0 && (han <= 0 || hanNuaDong < han) {
			_ = conLai.SetReadDeadline(time.Now().Add(hanNuaDong))
		}
		mu.Unlock()
	}

	var wg sync.WaitGroup
	wg.Add(2)

	chep := func(dst, src net.Conn, ghiVaoKhach bool) {
		defer wg.Done()
		bp := socksBufPool.Get().(*[]byte)
		buf := *bp
		defer socksBufPool.Put(bp)

		for {
			datHanDoc(src)
			n, rerr := src.Read(buf)
			if n > 0 {
				datHanGhi(dst)
				if _, werr := dst.Write(buf[:n]); werr != nil {
					if ghiVaoKhach {
						// Kết nối khách bị lỗi ghi → đóng hẳn 2 đầu ngay.
						dongCaHai()
						return
					}
					closeWrite(dst)
					baoNuaDong(dst)
					return
				}
			}
			if rerr != nil {
				closeWrite(dst)
				baoNuaDong(dst)
				return
			}
		}
	}

	go chep(dich, khach, false)
	go chep(khach, dich, true)
	wg.Wait()
	dongCaHai()
}

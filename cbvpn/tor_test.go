// tor_test.go — kiểm thử tiến trình Tor giả nói SOCKS5 thật, torConn qua QuanLy, mở song song, làm nóng, OutboundBindAddress và dungTatCa.
// 02/01r5 · #173
package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/rand"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net"
	"net/netip"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// TestTorHelperProcess đóng vai tiến trình tor.exe giả khi đặt CBVPN_FAKE_TOR=1.
func TestTorHelperProcess(t *testing.T) {
	if os.Getenv("CBVPN_FAKE_TOR") != "1" {
		return
	}
	torChayGia()
	os.Exit(0)
}

func torChayGia() {
	var torrc string
	for i := 0; i < len(os.Args)-1; i++ {
		if os.Args[i] == "-f" {
			torrc = os.Args[i+1]
			break
		}
	}
	b, err := os.ReadFile(torrc)
	if err != nil {
		os.Exit(2)
	}
	var socksAddr, controlAddr, dataDir string
	for _, ln := range strings.Split(string(b), "\n") {
		f := strings.Fields(ln)
		if len(f) < 2 {
			continue
		}
		if f[0] == "SocksPort" {
			socksAddr = f[1]
		}
		if f[0] == "ControlPort" {
			controlAddr = f[1]
		}
		if f[0] == "DataDirectory" {
			dataDir = strings.Trim(f[1], `"`)
		}
	}
	ln, err := net.Listen("tcp", socksAddr)
	if err != nil {
		os.Exit(3)
	}
	defer ln.Close()

	// Tạo cookie 32 byte + mở cổng điều khiển TRƯỚC khi in Bootstrapped 100% (03.01a).
	var cookie [32]byte
	_, _ = rand.Read(cookie[:])
	cookieHex := hex.EncodeToString(cookie[:])
	if dataDir != "" {
		_ = os.WriteFile(filepath.Join(dataDir, "control_auth_cookie"), cookie[:], 0600)
	}

	if controlAddr != "" {
		cln, err := net.Listen("tcp", controlAddr)
		if err != nil {
			os.Exit(4)
		}
		defer cln.Close()
		setconfFail := os.Getenv("CBVPN_FAKE_SETCONF_FAIL") == "1"
		var logMu sync.Mutex
		go func() {
			for {
				cc, err := cln.Accept()
				if err != nil {
					return
				}
				go func(conn net.Conn) {
					defer conn.Close()
					_ = conn.SetDeadline(time.Now().Add(30 * time.Second))
					br := bufio.NewReader(conn)
					authed := false
					for {
						line, err := br.ReadString('\n')
						if err != nil {
							return
						}
						line = strings.TrimSpace(line)
						if line == "" {
							continue
						}
						up := strings.ToUpper(line)
						if strings.HasPrefix(up, "AUTHENTICATE") {
							arg := strings.TrimSpace(line[len("AUTHENTICATE"):])
							arg = strings.Trim(arg, `"`)
							if strings.EqualFold(arg, cookieHex) {
								authed = true
								_, _ = io.WriteString(conn, "250 OK\r\n")
							} else {
								_, _ = io.WriteString(conn, "515 Bad authentication\r\n")
								return
							}
							continue
						}
						if !authed {
							_, _ = io.WriteString(conn, "514 Authentication required\r\n")
							continue
						}
						if up == "QUIT" {
							_, _ = io.WriteString(conn, "250 closing connection\r\n")
							return
						}
						if strings.HasPrefix(up, "SETCONF") {
							if setconfFail {
								_, _ = io.WriteString(conn, "552 Unrecognized option\r\n")
								continue
							}
							if dataDir != "" {
								logMu.Lock()
								if f, err := os.OpenFile(filepath.Join(dataDir, "setconf.log"), os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600); err == nil {
									_, _ = f.WriteString(line + "\n")
									_ = f.Close()
								}
								logMu.Unlock()
							}
							_, _ = io.WriteString(conn, "250 OK\r\n")
							continue
						}
						_, _ = io.WriteString(conn, "250 OK\r\n")
					}
				}(cc)
			}
		}()
	}

	if os.Getenv("CBVPN_FAKE_NO_BOOT") == "1" {
		select {}
	}
	if msStr := os.Getenv("CBVPN_FAKE_BOOT_DELAY_MS"); msStr != "" {
		if ms, err := strconv.Atoi(msStr); err == nil && ms > 0 {
			time.Sleep(time.Duration(ms) * time.Millisecond)
		}
	}

	// Tạo tệp danh bạ giả để kiểm tra chép sang _mau.
	if dataDir != "" {
		_ = os.WriteFile(filepath.Join(dataDir, "cached-certs"), []byte("certs"), 0600)
		_ = os.WriteFile(filepath.Join(dataDir, "cached-microdesc-consensus"), []byte("cons"), 0600)
		_ = os.WriteFile(filepath.Join(dataDir, "cached-microdescs"), []byte("micro"), 0600)
	}

	fmt.Println("Jan 02 12:00:00.000 [notice] Bootstrapped 100% (done): Done")

	sameIP := os.Getenv("CBVPN_FAKE_SAME_IP") == "1"
	speedDiff := os.Getenv("CBVPN_FAKE_SPEED_DIFF") == "1"
	msDiff := os.Getenv("CBVPN_FAKE_MS_DIFF") == "1"
	hangAll := os.Getenv("CBVPN_FAKE_HANG_ALL") == "1"
	hangFirstN, _ := strconv.Atoi(os.Getenv("CBVPN_FAKE_HANG_FIRST_N"))
	var mu sync.Mutex
	userIP := make(map[string]string)
	userIdx := make(map[string]int)
	userReq := make(map[string]int)
	seq := 10
	idxSeq := 0

	for {
		c, err := ln.Accept()
		if err != nil {
			return
		}
		go func(conn net.Conn) {
			defer conn.Close()
			_ = conn.SetDeadline(time.Now().Add(8 * time.Second))
			// 1. Greeting
			var hdr [2]byte
			if _, err := io.ReadFull(conn, hdr[:]); err != nil || hdr[0] != 0x05 {
				return
			}
			methods := make([]byte, hdr[1])
			if _, err := io.ReadFull(conn, methods); err != nil {
				return
			}
			_, _ = conn.Write([]byte{0x05, 0x02})

			// 2. User/Pass auth
			var av [2]byte
			if _, err := io.ReadFull(conn, av[:]); err != nil || av[0] != 0x01 {
				return
			}
			ub := make([]byte, av[1])
			if _, err := io.ReadFull(conn, ub); err != nil {
				return
			}
			var pl [1]byte
			if _, err := io.ReadFull(conn, pl[:]); err != nil {
				return
			}
			pb := make([]byte, pl[0])
			if _, err := io.ReadFull(conn, pb); err != nil {
				return
			}
			if string(pb) != "x" {
				_, _ = conn.Write([]byte{0x01, 0x01})
				return
			}
			_, _ = conn.Write([]byte{0x01, 0x00})

			// 3. CONNECT request (yêu cầu tên miền ATYP=0x03).
			var req [4]byte
			if _, err := io.ReadFull(conn, req[:]); err != nil || req[0] != 0x05 || req[1] != 0x01 {
				return
			}
			if req[3] != 0x03 {
				_, _ = conn.Write([]byte{0x05, 0x08, 0x00, 0x01, 0, 0, 0, 0, 0, 0})
				return
			}
			var dl [1]byte
			if _, err := io.ReadFull(conn, dl[:]); err != nil {
				return
			}
			dom := make([]byte, dl[0])
			if _, err := io.ReadFull(conn, dom); err != nil {
				return
			}
			var portB [2]byte
			if _, err := io.ReadFull(conn, portB[:]); err != nil {
				return
			}
			_ = binary.BigEndian.Uint16(portB[:])

			// Phản hồi CONNECT thành công.
			_, _ = conn.Write([]byte{0x05, 0x00, 0x00, 0x01, 127, 0, 0, 1, 0, 0})

			user := string(ub)
			mu.Lock()
			ip, ok := userIP[user]
			uIdx := userIdx[user]
			if !ok {
				idxSeq++
				uIdx = idxSeq
				userIdx[user] = uIdx
				if sameIP {
					ip = "198.51.100.77"
				} else {
					seq++
					ip = fmt.Sprintf("198.51.100.%d", seq)
				}
				userIP[user] = ip
			}
			mu.Unlock()

			// Treo vòng nếu bài kiểm yêu cầu treo hết hoặc treo N vòng đầu (theo user mới).
			if hangAll || (hangFirstN > 0 && uIdx <= hangFirstN) {
				_ = conn.SetDeadline(time.Now().Add(60 * time.Second))
				_, _ = io.Copy(io.Discard, conn)
				return
			}

			br := bufio.NewReader(conn)
			for {
				b0, err := br.Peek(1)
				if err != nil {
					return
				}
				// Nếu gặp TLS ClientHello (0x16) thì đóng ngay tránh treo test.
				if b0[0] == 0x16 {
					return
				}
				line, err := br.ReadString('\n')
				if err != nil {
					return
				}
				if strings.TrimSpace(line) == "" {
					continue
				}
				for {
					h, err := br.ReadString('\n')
					if err != nil {
						return
					}
					if h == "\r\n" || h == "\n" {
						break
					}
				}
				parts := strings.Fields(line)
				path := ""
				if len(parts) >= 2 {
					path = parts[1]
				}
				if strings.HasPrefix(path, "/__down") {
					nbyte := 64 * 1024
					if idx := strings.Index(path, "bytes="); idx >= 0 {
						if v, err := strconv.Atoi(path[idx+6:]); err == nil && v > 0 {
							nbyte = v
						}
					}
					hdrResp := fmt.Sprintf("HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: keep-alive\r\n\r\n", nbyte)
					if _, err := conn.Write([]byte(hdrResp)); err != nil {
						return
					}
					// Gửi 1 byte đầu rồi nghỉ theo độ chậm giả lập của từng vòng.
					if _, err := conn.Write([]byte{'A'}); err != nil {
						return
					}
					if speedDiff {
						// Vòng #2 nhanh nhất (15ms), vòng #1 (180ms), vòng #3 (260ms).
						switch uIdx % 3 {
						case 2:
							time.Sleep(15 * time.Millisecond)
						case 1:
							time.Sleep(180 * time.Millisecond)
						default:
							time.Sleep(260 * time.Millisecond)
						}
					} else {
						time.Sleep(10 * time.Millisecond)
					}
					if nbyte > 1 {
						payload := bytes.Repeat([]byte{'B'}, nbyte-1)
						if _, err := conn.Write(payload); err != nil {
							return
						}
					}
					continue
				}
				if msDiff {
					mu.Lock()
					userReq[user]++
					reqNum := userReq[user]
					mu.Unlock()
					// Vòng #1 về trước với ms ~140ms; vòng #2 về sau trong torChoVongThem nhưng ms ~15ms (phải thắng); vòng #3 ~220ms.
					switch uIdx % 3 {
					case 1:
						if reqNum == 1 {
							time.Sleep(5 * time.Millisecond)
						} else {
							time.Sleep(140 * time.Millisecond)
						}
					case 2:
						if reqNum == 1 {
							time.Sleep(170 * time.Millisecond)
						} else {
							time.Sleep(15 * time.Millisecond)
						}
					default:
						if reqNum == 1 {
							time.Sleep(5 * time.Millisecond)
						} else {
							time.Sleep(220 * time.Millisecond)
						}
					}
				}
				body := fmt.Sprintf("ip=%s\nloc=T1\n", ip)
				resp := fmt.Sprintf("HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: keep-alive\r\n\r\n%s", len(body), body)
				if _, err := conn.Write([]byte(resp)); err != nil {
					return
				}
			}
		}(c)
	}
}

func TestTorFakeSOCKS5VaQuanLy(t *testing.T) {
	cuTrace := torTraceURL
	cuSpeed := ngSpeedURL
	cuLenh := torTaoLenh
	defer func() {
		torTraceURL = cuTrace
		ngSpeedURL = cuSpeed
		torTaoLenh = cuLenh
	}()

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngSpeedURL = "http://speed.test:80/__down"
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	dir := t.TempDir()
	ql := torQuanLyMoi(exe, dir, true, 1, nil)
	defer ql.Close()

	// 1. Mở nước DE: SOCKS5 user ngẫu nhiên + gửi tên miền + đo tốc độ.
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	lr1, err := ql.mo(ctx, "DE", nil)
	if err != nil {
		t.Fatalf("mở Tor DE lỗi: %v", err)
	}
	tt1 := lr1.TT()
	if tt1.Loai != "tor" || tt1.CC != "DE" || !strings.HasPrefix(tt1.IP, "198.51.100.") {
		t.Fatalf("TT Tor sai: %+v", tt1)
	}
	// 03.01a: bỏ đo tốc độ Cloudflare với Tor nên Mbps = 0.
	if tt1.Mbps != 0 {
		t.Fatalf("TT Tor phải có Mbps == 0, nhận %+v", tt1)
	}
	if _, err := lr1.DialUDP(netip.MustParseAddrPort("1.1.1.1:53")); !errors.Is(err, errKhongUDP) {
		t.Fatalf("Tor DialUDP phải trả errKhongUDP, nhận %v", err)
	}

	// 2. Tránh IP cũ → user khác → IP khác.
	lr2, err := ql.mo(ctx, "DE", map[string]bool{tt1.IP: true})
	if err != nil {
		t.Fatalf("mở Tor DE lần 2 lỗi: %v", err)
	}
	if lr2.TT().IP == tt1.IP {
		t.Fatalf("cần IP khác khi tránh %s, nhưng trùng", tt1.IP)
	}

	// 3. Đầy giới hạn ToiDaTor=1 và DE đang bận → mở FR phải báo het_may.
	_, err = ql.mo(ctx, "FR", nil)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("đầy ToiDaTor mà không có nước nhàn phải trả het_may, nhận %v", err)
	}

	// 4. Đóng hết DE → DE thành nhàn → mở FR sẽ tắt DE và chạy FR thành công.
	lr1.Close()
	lr2.Close()
	lrFR, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mở FR sau khi DE nhàn phải thành công, nhận lỗi: %v", err)
	}

	// 5. Đợi 1 chút kiểm tra danh bạ mẫu _mau đã được chép.
	mauCons := filepath.Join(dir, "tor", "_mau", "cached-microdesc-consensus")
	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		if _, err := os.Stat(mauCons); err == nil {
			break
		}
		time.Sleep(30 * time.Millisecond)
	}
	if _, err := os.Stat(mauCons); err != nil {
		t.Fatalf("chưa thấy tệp danh bạ mẫu %s: %v", mauCons, err)
	}

	// 6. Tiến trình thoát → đóng mọi LoiRa của nó.
	ql.Close()
	select {
	case <-lrFR.Done():
	case <-time.After(2 * time.Second):
		t.Fatal("tiến trình Tor thoát phải đóng Done() của LoiRa")
	}

	// 7. tor.exe thiếu → TorOn coi như tắt, không lỗi.
	qlThieu := torQuanLyMoi(filepath.Join(dir, "khong_ton_tai.exe"), dir, true, 4, nil)
	if qlThieu.dangBat() {
		t.Fatal("thiếu tor.exe phải tự tắt Tor")
	}
}

type nguonTraTorGia struct {
	lr LoiRa
}

func (n *nguonTraTorGia) Nuoc() []NuocTT { return []NuocTT{{CC: "DE", Loai: "cham", Tor: 5}} }
func (n *nguonTraTorGia) Mo(context.Context, string, map[string]bool) (LoiRa, error) {
	return n.lr, nil
}
func (n *nguonTraTorGia) LamMoi(context.Context, bool) {}
func (n *nguonTraTorGia) TT() map[string]any           { return map[string]any{} }
func (n *nguonTraTorGia) Close()                       {}

// TestTorQuaQuanLyNoiVaCloseWrite kiểm tra kết nối Tor đi QUA QuanLy.Noi thật (127.0.0.1 SOCKS5 giả) không bị kiemRemoteAddr chặn,
// truyền dữ liệu 2 chiều và chuyển tiếp CloseWrite().
func TestTorQuaQuanLyNoiVaCloseWrite(t *testing.T) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()

	var nhanHost string
	var nhanPort uint16
	var nhanEOF int32
	var srvMu sync.Mutex

	go func() {
		for {
			c, err := ln.Accept()
			if err != nil {
				return
			}
			go func(conn net.Conn) {
				defer conn.Close()
				_ = conn.SetDeadline(time.Now().Add(5 * time.Second))
				// 1. Greeting
				var hdr [2]byte
				if _, err := io.ReadFull(conn, hdr[:]); err != nil {
					return
				}
				m := make([]byte, hdr[1])
				if _, err := io.ReadFull(conn, m); err != nil {
					return
				}
				_, _ = conn.Write([]byte{0x05, 0x02})

				// 2. Auth
				var av [2]byte
				if _, err := io.ReadFull(conn, av[:]); err != nil {
					return
				}
				u := make([]byte, av[1])
				if _, err := io.ReadFull(conn, u); err != nil {
					return
				}
				var pl [1]byte
				if _, err := io.ReadFull(conn, pl[:]); err != nil {
					return
				}
				p := make([]byte, pl[0])
				if _, err := io.ReadFull(conn, p); err != nil {
					return
				}
				_, _ = conn.Write([]byte{0x01, 0x00})

				// 3. CONNECT
				var req [4]byte
				if _, err := io.ReadFull(conn, req[:]); err != nil || req[3] != 0x03 {
					return
				}
				var dl [1]byte
				if _, err := io.ReadFull(conn, dl[:]); err != nil {
					return
				}
				dom := make([]byte, dl[0])
				if _, err := io.ReadFull(conn, dom); err != nil {
					return
				}
				var pb [2]byte
				if _, err := io.ReadFull(conn, pb[:]); err != nil {
					return
				}
				srvMu.Lock()
				nhanHost = string(dom)
				nhanPort = binary.BigEndian.Uint16(pb[:])
				srvMu.Unlock()

				_, _ = conn.Write([]byte{0x05, 0x00, 0x00, 0x01, 127, 0, 0, 1, 0, 0})

				// Đọc hết cho tới khi phía khách gọi CloseWrite() (EOF), sau đó trả lời ngược lại.
				data, err := io.ReadAll(conn)
				if err != nil {
					return
				}
				atomic.StoreInt32(&nhanEOF, 1)
				_, _ = conn.Write(append([]byte("PONG:"), data...))
			}(c)
		}
	}()

	p := &torTienTrinh{
		socks: ln.Addr().String(),
		done:  make(chan struct{}),
		cacRa: make(map[*torLoiRa]struct{}),
	}
	lr := &torLoiRa{
		p:    p,
		user: "u-test",
		done: make(chan struct{}),
		tt:   TTLoiRa{Loai: "tor", Ten: "tor:DE", CC: "DE", IP: "198.51.100.50", Ms: 40, Mbps: 3.5, Tu: time.Now()},
	}
	p.dangKy(lr)

	ng := &nguonTraTorGia{lr: lr}
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	if _, err := ql.Dat(ctx, DatReq{May: "m1", MK: "matkhau1234", CC: "DE", Xoay: "giu"}); err != nil {
		t.Fatalf("ql.Dat lỗi: %v", err)
	}

	conn, err := ql.Noi(ctx, "m1", "example.com", 80)
	if err != nil {
		t.Fatalf("ql.Noi qua Tor không được bị chặn, nhận lỗi: %v", err)
	}
	defer conn.Close()

	if ra := conn.RemoteAddr(); ra == nil || ra.Network() != "tcp" || ra.String() != "tor:0" {
		t.Fatalf("RemoteAddr phải là tcp / tor:0, nhận %v", ra)
	}

	if _, err := conn.Write([]byte("xin-chao-tor")); err != nil {
		t.Fatalf("ghi dữ liệu lỗi: %v", err)
	}
	cw, ok := conn.(interface{ CloseWrite() error })
	if !ok {
		t.Fatal("kết nối trả về phải hỗ trợ CloseWrite()")
	}
	if err := cw.CloseWrite(); err != nil {
		t.Fatalf("CloseWrite lỗi: %v", err)
	}

	reply, err := io.ReadAll(conn)
	if err != nil {
		t.Fatalf("đọc phản hồi lỗi: %v", err)
	}
	if string(reply) != "PONG:xin-chao-tor" {
		t.Fatalf("dữ liệu 2 chiều sai: %q", string(reply))
	}
	if atomic.LoadInt32(&nhanEOF) != 1 {
		t.Fatal("CloseWrite không chuyển tiếp EOF tới máy chủ")
	}
	srvMu.Lock()
	if nhanHost != "example.com" || nhanPort != 80 {
		t.Fatalf("đích SOCKS5 sai: %s:%d", nhanHost, nhanPort)
	}
	srvMu.Unlock()
}

// TestTorMoSongSongChonNhanhNhat kiểm tra mo() mở 3 vòng song song và chọn vòng có ms nhỏ nhất (03.01a: bỏ đo Mbps với Tor).
func TestTorMoSongSongChonNhanhNhat(t *testing.T) {
	cuTrace := torTraceURL
	cuSpeed := ngSpeedURL
	cuLenh := torTaoLenh
	cuCho := torChoVongThem
	defer func() {
		torTraceURL = cuTrace
		ngSpeedURL = cuSpeed
		torTaoLenh = cuLenh
		torChoVongThem = cuCho
	}()

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngSpeedURL = "http://speed.test:80/__down"
	torChoVongThem = 400 * time.Millisecond
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_MS_DIFF=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 2, nil)
	defer ql.Close()

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	lr, err := ql.mo(ctx, "DE", nil)
	if err != nil {
		t.Fatalf("mo() lỗi: %v", err)
	}
	defer lr.Close()

	tt := lr.TT()
	// Vòng #2 (ms ~15ms) thấp hơn hẳn vòng #1 (~140ms) và #3 (~220ms); Mbps luôn 0.
	if tt.Mbps != 0 || tt.Ms <= 0 || tt.Ms >= 90 {
		t.Fatalf("phải chọn vòng có ms nhỏ nhất (<90ms) và Mbps=0, nhận %+v", tt)
	}
}

// TestTorLamNongDiaChiRaVaDungTatCa kiểm tra lamNong, OutboundBindAddress và dungTatCa.
func TestTorLamNongDiaChiRaVaDungTatCa(t *testing.T) {
	cuTrace := torTraceURL
	cuSpeed := ngSpeedURL
	cuLenh := torTaoLenh
	cuChoPhu := torChoTaiPhu
	cuBind := torDiaChiRa
	defer func() {
		torTraceURL = cuTrace
		ngSpeedURL = cuSpeed
		torTaoLenh = cuLenh
		torChoTaiPhu = cuChoPhu
		torDiaChiRa = cuBind
	}()

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngSpeedURL = "http://speed.test:80/__down"
	torChoTaiPhu = 40 * time.Millisecond
	torDiaChiRa = func() string { return "203.0.113.55" }

	var demChay int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&demChay, 1)
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	dir := t.TempDir()
	ql := torQuanLyMoi(exe, dir, true, 4, nil)
	defer ql.Close()

	// 1. lamNong tạo _mau không dùng ExitNodes và có OutboundBindAddress.
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	ql.lamNong(ctx)

	mauCons := filepath.Join(dir, "tor", "_mau", "cached-microdesc-consensus")
	if _, err := os.Stat(mauCons); err != nil {
		t.Fatalf("lamNong chưa tạo %s: %v", mauCons, err)
	}
	nongRC, err := os.ReadFile(filepath.Join(dir, "tor", "_nong", "torrc"))
	if err != nil {
		t.Fatalf("không đọc được torrc của _nong: %v", err)
	}
	if strings.Contains(string(nongRC), "ExitNodes") {
		t.Fatalf("torrc của _nong không được chứa ExitNodes:\n%s", string(nongRC))
	}
	if !strings.Contains(string(nongRC), "OutboundBindAddress 203.0.113.55") {
		t.Fatalf("torrc của _nong phải có OutboundBindAddress:\n%s", string(nongRC))
	}

	// Gọi lamNong lần 2 khi _mau mới tạo (< 12h) → không chạy lại tor.
	truoc := atomic.LoadInt32(&demChay)
	ql.lamNong(ctx)
	if atomic.LoadInt32(&demChay) != truoc {
		t.Fatal("danh bạ _mau còn mới thì lamNong không được chạy lại")
	}

	// 2. khoiDong cũng gắn OutboundBindAddress + dungTatCa tắt sạch nhưng vẫn mở lại được sau đó.
	lr1, err := ql.mo(ctx, "DE", nil)
	if err != nil {
		t.Fatalf("mo DE lỗi: %v", err)
	}
	// 03.01a: đổi từ thư mục theo mã nước sang khe dùng lại (_khe0).
	deRC, err := os.ReadFile(filepath.Join(dir, "tor", "_khe0", "torrc"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(deRC), "OutboundBindAddress 203.0.113.55") {
		t.Fatalf("torrc của DE thiếu OutboundBindAddress:\n%s", string(deRC))
	}

	ql.dungTatCa()
	if ql.soDangChay() != 0 {
		t.Fatalf("sau dungTatCa phải có 0 tiến trình chạy, nhận %d", ql.soDangChay())
	}
	select {
	case <-lr1.Done():
	case <-time.After(2 * time.Second):
		t.Fatal("dungTatCa phải đóng Done() của LoiRa đang mở")
	}

	// Mở lại sau dungTatCa phải thành công (không bị khoá như Close), khe _khe0 đã được trả và dùng lại.
	torDiaChiRa = func() string { return "khong-phai-ip" }
	lr2, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mở lại sau dungTatCa phải thành công, nhận lỗi: %v", err)
	}
	defer lr2.Close()
	frRC, err := os.ReadFile(filepath.Join(dir, "tor", "_khe0", "torrc"))
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(frRC), "OutboundBindAddress") {
		t.Fatalf("IP không hợp lệ không được ghi OutboundBindAddress:\n%s", string(frRC))
	}
}

func (n *nguonTraTorGia) ThuTu(ma, boNuoc string) []string           { return nil }
func (n *nguonTraTorGia) GhiTrang(tt TTLoiRa, trang string, ok bool) {}

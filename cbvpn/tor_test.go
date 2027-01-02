// tor_test.go — kiểm thử tiến trình Tor giả nói SOCKS5 thật (không cần mạng hay tor.exe).
// 02/01r5 · #173
package main

import (
	"bufio"
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"net"
	"net/netip"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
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
	var socksAddr, dataDir string
	for _, ln := range strings.Split(string(b), "\n") {
		f := strings.Fields(ln)
		if len(f) < 2 {
			continue
		}
		if f[0] == "SocksPort" {
			socksAddr = f[1]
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

	// Tạo tệp danh bạ giả để kiểm tra chép sang _mau.
	if dataDir != "" {
		_ = os.WriteFile(filepath.Join(dataDir, "cached-certs"), []byte("certs"), 0600)
		_ = os.WriteFile(filepath.Join(dataDir, "cached-microdesc-consensus"), []byte("cons"), 0600)
	}

	fmt.Println("Jan 02 12:00:00.000 [notice] Bootstrapped 100% (done): Done")

	sameIP := os.Getenv("CBVPN_FAKE_SAME_IP") == "1"
	var mu sync.Mutex
	userIP := make(map[string]string)
	seq := 10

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
			if !ok {
				if sameIP {
					ip = "198.51.100.77"
				} else {
					seq++
					ip = fmt.Sprintf("198.51.100.%d", seq)
				}
				userIP[user] = ip
			}
			mu.Unlock()

			// Phục vụ HTTP keep-alive trên cùng kết nối để kiểm tra trace 2 lần.
			br := bufio.NewReader(conn)
			for {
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
	cuLenh := torTaoLenh
	defer func() {
		torTraceURL = cuTrace
		torTaoLenh = cuLenh
	}()

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	dir := t.TempDir()
	ql := torQuanLyMoi(exe, dir, true, 1, nil)
	defer ql.Close()

	// 1. Mở nước DE: SOCKS5 user ngẫu nhiên + gửi tên miền.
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

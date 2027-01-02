//go:build linux

package main

import (
	"encoding/binary"
	"errors"
	"fmt"
	"net"
	"os"
	"strings"
	"syscall"
	"testing"
	"time"
)

func buildDiagMsg(ho uint8, sport, dport uint16, src, dst net.IP, uid uint32, cookie [2]uint32, attrs []byte) []byte {
	msg := make([]byte, 72+len(attrs))
	msg[0] = ho
	msg[1] = TCP_ESTABLISHED
	binary.BigEndian.PutUint16(msg[4:6], sport)
	binary.BigEndian.PutUint16(msg[6:8], dport)
	if ho == syscall.AF_INET {
		copy(msg[8:12], src.To4())
		copy(msg[24:28], dst.To4())
	} else {
		copy(msg[8:24], src.To16())
		copy(msg[24:40], dst.To16())
	}
	binary.LittleEndian.PutUint32(msg[44:48], cookie[0])
	binary.LittleEndian.PutUint32(msg[48:52], cookie[1])
	binary.LittleEndian.PutUint32(msg[64:68], uid)
	copy(msg[72:], attrs)

	tot := (16 + len(msg) + 3) &^ 3
	out := make([]byte, tot)
	binary.LittleEndian.PutUint32(out[0:4], uint32(16+len(msg)))
	binary.LittleEndian.PutUint16(out[4:6], SOCK_DIAG_BY_FAMILY)
	copy(out[16:], msg)
	return out
}

func buildAttr(typ uint16, data []byte) []byte {
	rlen := 4 + len(data)
	tot := (rlen + 3) &^ 3
	out := make([]byte, tot)
	binary.LittleEndian.PutUint16(out[0:2], uint16(rlen))
	binary.LittleEndian.PutUint16(out[2:4], typ)
	copy(out[4:], data)
	return out
}

func buildTCPInfoAttr(sentMs, recvMs uint32) []byte {
	info := make([]byte, 64)
	binary.LittleEndian.PutUint32(info[44:48], sentMs)
	binary.LittleEndian.PutUint32(info[52:56], recvMs)
	return buildAttr(INET_DIAG_INFO, info)
}

func buildNLMsg(typ uint16, payload []byte) []byte {
	rlen := 16 + len(payload)
	tot := (rlen + 3) &^ 3
	out := make([]byte, tot)
	binary.LittleEndian.PutUint32(out[0:4], uint32(rlen))
	binary.LittleEndian.PutUint16(out[4:6], typ)
	copy(out[16:], payload)
	return out
}

func TestTachDiagMotVaNhieu(t *testing.T) {
	// 1 kết nối IPv4 có tcp_info
	p1 := buildDiagMsg(syscall.AF_INET, 43210, 443, net.ParseIP("10.0.0.2"), net.ParseIP("203.0.113.5"), 10123, [2]uint32{0x11223344, 0x55667788},
		buildTCPInfoAttr(2500, 900))
	ds, xong, err := tachDiag(p1)
	if err != nil || xong || len(ds) != 1 {
		t.Fatalf("1 kết nối: ds=%d xong=%v err=%v", len(ds), xong, err)
	}
	k := ds[0]
	if k.ho != syscall.AF_INET || k.sport != 43210 || k.dport != 443 || k.dst.String() != "203.0.113.5" || k.uid != 10123 {
		t.Fatalf("sai trường: %+v", k)
	}
	if !k.coInfo || k.gui != 2500*time.Millisecond || k.nhan != 900*time.Millisecond {
		t.Fatalf("sai tcp_info: %+v", k)
	}
	if binary.LittleEndian.Uint32(k.id[40:44]) != 0x11223344 || binary.LittleEndian.Uint32(k.id[44:48]) != 0x55667788 {
		t.Fatalf("sai cookie: %x", k.id[40:48])
	}

	// Nhiều kết nối: IPv4 không tcp_info + IPv6 có attr lạ trước tcp_info + NLMSG_DONE
	p2 := buildDiagMsg(syscall.AF_INET, 50001, 80, net.ParseIP("10.0.0.2"), net.ParseIP("1.1.1.1"), 10050, [2]uint32{1, 2}, nil)
	attrsV6 := append(buildAttr(1, []byte{1, 2, 3, 4, 5}), buildTCPInfoAttr(400, 100)...)
	p3 := buildDiagMsg(syscall.AF_INET6, 50002, 443, net.ParseIP("::ffff:10.0.0.2"), net.ParseIP("::ffff:203.0.113.5"), 10099, [2]uint32{3, 4}, attrsV6)
	done := buildNLMsg(syscall.NLMSG_DONE, make([]byte, 4))
	all := append(append(append(p1, p2...), p3...), done...)

	ds, xong, err = tachDiag(all)
	if err != nil || !xong || len(ds) != 3 {
		t.Fatalf("nhiều kết nối: ds=%d xong=%v err=%v", len(ds), xong, err)
	}
	if ds[1].coInfo || ds[1].dst.String() != "1.1.1.1" || ds[1].uid != 10050 {
		t.Fatalf("sai mục 2: %+v", ds[1])
	}
	if ds[2].ho != syscall.AF_INET6 || !ds[2].coInfo || ds[2].gui != 400*time.Millisecond || ds[2].nhan != 100*time.Millisecond {
		t.Fatalf("sai mục 3: %+v", ds[2])
	}
	if ds[2].dst.To4().String() != "203.0.113.5" {
		t.Fatalf("IPv4-mapped sai: %v", ds[2].dst)
	}
}

func TestTachDiagDoneVaLoi(t *testing.T) {
	ds, xong, err := tachDiag(buildNLMsg(syscall.NLMSG_DONE, nil))
	if err != nil || !xong || len(ds) != 0 {
		t.Fatalf("NLMSG_DONE: ds=%d xong=%v err=%v", len(ds), xong, err)
	}

	for _, want := range []syscall.Errno{syscall.EPERM, syscall.EOPNOTSUPP, syscall.ENOENT} {
		pl := make([]byte, 20)
		neg := -int32(want)
		binary.LittleEndian.PutUint32(pl[0:4], uint32(neg))
		_, _, err := tachDiag(buildNLMsg(syscall.NLMSG_ERROR, pl))
		if !errors.Is(err, want) {
			t.Fatalf("NLMSG_ERROR %v: nhận %v", want, err)
		}
	}

	// ACK (errno = 0)
	ack := make([]byte, 20)
	_, xong, err = tachDiag(buildNLMsg(syscall.NLMSG_ERROR, ack))
	if err != nil || !xong {
		t.Fatalf("ACK: xong=%v err=%v", xong, err)
	}
}

func TestTachDiagGoiCutKhongPanic(t *testing.T) {
	full := append(
		buildDiagMsg(syscall.AF_INET, 12345, 443, net.ParseIP("10.0.0.2"), net.ParseIP("8.8.8.8"), 10001, [2]uint32{9, 9}, buildTCPInfoAttr(1000, 700)),
		buildNLMsg(syscall.NLMSG_DONE, make([]byte, 4))...,
	)
	for n := 0; n <= len(full); n++ {
		_, _, _ = tachDiag(full[:n])
	}

	// Các gói độ dài bậy / thuộc tính hỏng
	bad := [][]byte{
		make([]byte, 16), // nlmsg_len = 0
		{15, 0, 0, 0, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0},                                                                                               // nlmsg_len = 15 < 16
		{0xff, 0xff, 0xff, 0xff, 20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0},                                                                                    // nlmsg_len = 0xffffffff
		buildNLMsg(syscall.NLMSG_ERROR, []byte{1, 2}),                                                                                                    // NLMSG_ERROR cụt
		buildNLMsg(SOCK_DIAG_BY_FAMILY, make([]byte, 30)),                                                                                                // inet_diag_msg cụt
		buildDiagMsg(syscall.AF_INET, 1, 2, net.IPv4(1, 1, 1, 1), net.IPv4(8, 8, 8, 8), 10000, [2]uint32{}, []byte{0, 0, 2, 0}),                          // rta_len = 0
		buildDiagMsg(syscall.AF_INET, 1, 2, net.IPv4(1, 1, 1, 1), net.IPv4(8, 8, 8, 8), 10000, [2]uint32{}, []byte{2, 0, 2, 0}),                          // rta_len = 2 < 4
		buildDiagMsg(syscall.AF_INET, 1, 2, net.IPv4(1, 1, 1, 1), net.IPv4(8, 8, 8, 8), 10000, [2]uint32{}, []byte{0xff, 0xff, 2, 0}),                    // rta_len vượt gói
		buildDiagMsg(syscall.AF_INET, 1, 2, net.IPv4(1, 1, 1, 1), net.IPv4(8, 8, 8, 8), 10000, [2]uint32{}, buildAttr(INET_DIAG_INFO, make([]byte, 20))), // tcp_info cụt
	}
	for i, b := range bad {
		ds, _, _ := tachDiag(b)
		if i == len(bad)-1 && (len(ds) != 1 || ds[0].coInfo) {
			t.Fatalf("tcp_info cụt không được bật coInfo: %+v", ds)
		}
	}
}

func TestLaCongKhai(t *testing.T) {
	cases := []struct {
		ip   string
		want bool
	}{
		{"1.1.1.1", true},
		{"8.8.8.8", true},
		{"203.0.113.5", true},
		{"198.51.100.8", true},
		{"100.63.255.255", true},
		{"100.128.0.1", true},
		{"172.15.255.255", true},
		{"172.32.0.1", true},
		{"0.0.0.1", false},
		{"10.0.0.1", false},
		{"100.64.0.1", false},
		{"100.127.255.254", false},
		{"127.0.0.1", false},
		{"169.254.1.1", false},
		{"172.16.0.1", false},
		{"172.31.255.254", false},
		{"192.168.1.1", false},
		{"224.0.0.1", false},
		{"240.0.0.1", false},
		{"255.255.255.255", false},
		{"::ffff:8.8.8.8", true},
		{"::ffff:203.0.113.5", true},
		{"::ffff:127.0.0.1", false},
		{"::ffff:10.0.0.5", false},
		{"::ffff:192.168.1.1", false},
		{"2001:4860:4860::8888", true},
		{"2606:4700:4700::1111", true},
		{"::", false},
		{"::1", false},
		{"fe80::1", false},
		{"febf::1234", false},
		{"fc00::1", false},
		{"fd12:3456::1", false},
		{"ff02::1", false},
	}
	for _, tc := range cases {
		got := laCongKhai(net.ParseIP(tc.ip))
		if got != tc.want {
			t.Errorf("laCongKhai(%q) = %v, muốn %v", tc.ip, got, tc.want)
		}
	}
	if laCongKhai(nil) || laCongKhai(net.IP{}) {
		t.Errorf("nil / rỗng phải false")
	}
}

func TestKhongChoDong(t *testing.T) {
	cases := []struct {
		name string
		err  error
		want bool
	}{
		{"nil", nil, false},
		{"EINVAL", syscall.EINVAL, true},
		{"EOPNOTSUPP", syscall.EOPNOTSUPP, true},
		{"EPERM", syscall.EPERM, true},
		{"EACCES", syscall.EACCES, true},
		{"wrapped_EINVAL", fmt.Errorf("sock_destroy: %w", syscall.EINVAL), true},
		{"wrapped_EACCES", fmt.Errorf("sock_destroy: %w", syscall.EACCES), true},
		{"ENOENT", syscall.ENOENT, false},
		{"EBADF", syscall.EBADF, false},
		{"EAGAIN", syscall.EAGAIN, false},
		{"khac", errors.New("loi khac"), false},
	}
	for _, tc := range cases {
		if got := khongChoDong(tc.err); got != tc.want {
			t.Errorf("%s: khongChoDong(%v) = %v, muốn %v", tc.name, tc.err, got, tc.want)
		}
	}
}

func TestNenDong(t *testing.T) {
	cases := []struct {
		name string
		k    ketNoi
		want bool
	}{
		{"khong_co_info", ketNoi{coInfo: false}, true},
		{"nhan_cuoi_1s", ketNoi{coInfo: true, gui: 1100 * time.Millisecond, nhan: 1000 * time.Millisecond}, true},
		{"nhan_cuoi_999ms", ketNoi{coInfo: true, gui: 1100 * time.Millisecond, nhan: 999 * time.Millisecond}, false},
		{"dang_tai_nho_giot", ketNoi{coInfo: true, gui: 5 * time.Second, nhan: 200 * time.Millisecond}, false},
		{"dang_cho_tra_loi", ketNoi{coInfo: true, gui: 2 * time.Second, nhan: 10 * time.Second}, false},
		{"im_lang_3s_gui_nho", ketNoi{coInfo: true, gui: 3 * time.Second, nhan: 12 * time.Second}, true},
		{"gan_3s_chua_du", ketNoi{coInfo: true, gui: 2999 * time.Millisecond, nhan: 9 * time.Second}, false},
		{"cung_nhip_1s", ketNoi{coInfo: true, gui: 1 * time.Second, nhan: 1 * time.Second}, true},
		{"cung_nhip_chua_du", ketNoi{coInfo: true, gui: 500 * time.Millisecond, nhan: 500 * time.Millisecond}, false},
	}
	for _, tc := range cases {
		if got := nenDong(tc.k); got != tc.want {
			t.Errorf("%s: nenDong=%v, muốn %v", tc.name, got, tc.want)
		}
	}
}

func TestDocProcTCP(t *testing.T) {
	sample4 := strings.Join([]string{
		"  sl  local_address rem_address   st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode",
		"   0: 0200000A:A8CA 057100CB:01BB 01 00000000:00000000 00:00000000 00000000 10123        0 12345 1 0",
		"   1: 0100007F:2F31 00000000:0000 0A 00000000:00000000 00:00000000 00000000     0        0 12346 1 0",
	}, "\n")
	ds4 := docProcTCP(strings.NewReader(sample4), false)
	if len(ds4) != 1 || ds4[0].sport != 0xA8CA || ds4[0].dport != 443 || ds4[0].dst.String() != "203.0.113.5" || ds4[0].uid != 10123 {
		t.Fatalf("docProcTCP v4 sai: %+v", ds4)
	}

	sample6 := strings.Join([]string{
		"  sl  local_address                         remote_address                        st tx_queue rx_queue tr tm->when retrnsmt   uid  timeout inode",
		"   0: 0000000000000000FFFF00000200000A:9C40 0000000000000000FFFF0000057100CB:0050 01 00000000:00000000 00:00000000 00000000 10200 0 999",
	}, "\n")
	ds6 := docProcTCP(strings.NewReader(sample6), true)
	if len(ds6) != 1 || ds6[0].sport != 40000 || ds6[0].dport != 80 || ds6[0].dst.To4().String() != "203.0.113.5" || ds6[0].uid != 10200 {
		t.Fatalf("docProcTCP v6 sai: %+v", ds6)
	}
}

func TestLietKeVaDongLoopback(t *testing.T) {
	if os.Geteuid() != 0 {
		t.Skip("cần quyền root để thử SOCK_DESTROY thật")
	}
	ln, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer ln.Close()

	srvCh := make(chan net.Conn, 1)
	go func() {
		if c, err := ln.Accept(); err == nil {
			srvCh <- c
		}
	}()

	cli, err := net.Dial("tcp4", ln.Addr().String())
	if err != nil {
		t.Fatal(err)
	}
	defer cli.Close()
	srv := <-srvCh
	defer srv.Close()

	_, _ = cli.Write([]byte("a"))
	buf := make([]byte, 1)
	_, _ = srv.Read(buf)

	ds, err := lietKe(syscall.AF_INET)
	if err != nil {
		t.Skipf("nhân không hỗ trợ lietKe: %v", err)
	}
	la := cli.LocalAddr().(*net.TCPAddr)
	ra := cli.RemoteAddr().(*net.TCPAddr)
	var target *ketNoi
	for i := range ds {
		if int(ds[i].sport) == la.Port && int(ds[i].dport) == ra.Port && ds[i].dst.Equal(ra.IP) {
			target = &ds[i]
			break
		}
	}
	if target == nil {
		t.Fatalf("lietKe không thấy kết nối loopback %d→%d", la.Port, ra.Port)
	}
	if err := dongKetNoi(*target); err != nil {
		if khongChoDong(err) {
			t.Skipf("nhân không cho SOCK_DESTROY: %v", err)
		}
		t.Fatalf("dongKetNoi lỗi: %v", err)
	}
	cli.SetReadDeadline(time.Now().Add(2 * time.Second))
	if n, err := cli.Read(buf); err == nil && n > 0 {
		t.Fatalf("kết nối chưa bị đóng")
	}
}

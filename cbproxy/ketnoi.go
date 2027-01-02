//go:build linux

// ketnoi.go — liệt kê và đóng kết nối TCP cũ của app bằng netlink (SOCK_DIAG / SOCK_DESTROY),
// không CGO, không thư viện ngoài; kèm đọc /proc/net/tcp* cho đường dự phòng.
package main

import (
	"bufio"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"os"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const (
	NETLINK_SOCK_DIAG   = 4
	SOCK_DIAG_BY_FAMILY = 20
	SOCK_DESTROY        = 21
	INET_DIAG_INFO      = 2
	TCP_ESTABLISHED     = 1
)

const (
	ranhNhan = 1 * time.Second // nhận xong, yên từng này → rảnh
	ranhGui  = 3 * time.Second // vừa gửi (có thể đang chờ trả lời): yên từng này mới đóng; trình duyệt tự hỏi lại trên kết nối mới
)

type ketNoi struct {
	id           [48]byte
	ho           uint8
	sport, dport uint16
	dst          net.IP
	uid          uint32
	coInfo       bool
	gui, nhan    time.Duration
}

var private4Nets []*net.IPNet

func init() {
	for _, s := range private4 {
		if _, n, err := net.ParseCIDR(s); err == nil {
			private4Nets = append(private4Nets, n)
		}
	}
}

// laCongKhai: true nếu là địa chỉ Internet thật (IPv4 ngoài private4; ::ffff:a.b.c.d quy về IPv4;
// IPv6 thuần ngoài ::, ::1, fe80::/10, fc00::/7, ff00::/8).
func laCongKhai(ip net.IP) bool {
	if len(ip) == 0 {
		return false
	}
	if ip4 := ip.To4(); ip4 != nil {
		for _, n := range private4Nets {
			if n.Contains(ip4) {
				return false
			}
		}
		return true
	}
	ip16 := ip.To16()
	if ip16 == nil {
		return false
	}
	if ip16.IsUnspecified() || ip16.IsLoopback() {
		return false
	}
	if ip16[0] == 0xfe && (ip16[1]&0xc0) == 0x80 { // fe80::/10
		return false
	}
	if (ip16[0] & 0xfe) == 0xfc { // fc00::/7
		return false
	}
	if ip16[0] == 0xff { // ff00::/8
		return false
	}
	return true
}

// khongChoDong: true nếu nhân không hỗ trợ hoặc từ chối SOCK_DESTROY.
func khongChoDong(err error) bool {
	return errors.Is(err, syscall.EINVAL) ||
		errors.Is(err, syscall.EOPNOTSUPP) ||
		errors.Is(err, syscall.EPERM) ||
		errors.Is(err, syscall.EACCES)
}

// nenDong: luật rảnh quyết định có nên đóng kết nối cũ hay không.
// Không có tcp_info → đóng ngay; lần cuối là NHẬN và yên >= ranhNhan → đóng; cả hai chiều yên >= ranhGui → đóng;
// còn lại để chạy tiếp (đang tải / vừa hỏi, chờ trả lời). Nhân chỉ đo theo nhịp đồng hồ (4–10 ms): trả lời về trong cùng nhịp
// (máy chủ gần) hoặc kết nối trình duyệt mở sẵn chưa dùng thì gui == nhan → cũng coi là nhận cuối.
func nenDong(k ketNoi) bool {
	if !k.coInfo {
		return true
	}
	if k.nhan <= k.gui && k.nhan >= ranhNhan {
		return true
	}
	m := k.gui
	if k.nhan < m {
		m = k.nhan
	}
	return m >= ranhGui
}

// tachDiag: tách 1 gói trả lời netlink (nhiều nlmsghdr), thuần không gọi hệ thống.
// NLMSG_DONE (3) → xong=true; NLMSG_ERROR (2) → lỗi theo errno (0 = ACK). Gói cụt / độ dài bậy → bỏ qua an toàn.
func tachDiag(b []byte) (ds []ketNoi, xong bool, err error) {
	for off := 0; off+16 <= len(b); {
		msgLen := binary.LittleEndian.Uint32(b[off : off+4])
		msgType := binary.LittleEndian.Uint16(b[off+4 : off+6])
		if msgLen < 16 || uint64(msgLen) > uint64(len(b)-off) {
			break
		}
		payload := b[off+16 : off+int(msgLen)]
		switch msgType {
		case syscall.NLMSG_DONE:
			return ds, true, nil
		case syscall.NLMSG_ERROR:
			if len(payload) < 4 {
				return ds, false, nil
			}
			code := int32(binary.LittleEndian.Uint32(payload[0:4]))
			if code == 0 {
				return ds, true, nil
			}
			if code < 0 {
				return ds, false, syscall.Errno(-code)
			}
			return ds, false, syscall.Errno(code)
		case SOCK_DIAG_BY_FAMILY:
			if len(payload) >= 72 {
				var k ketNoi
				k.ho = payload[0]
				copy(k.id[:], payload[4:52])
				k.sport = binary.BigEndian.Uint16(k.id[0:2])
				k.dport = binary.BigEndian.Uint16(k.id[2:4])
				switch k.ho {
				case syscall.AF_INET:
					k.dst = net.IPv4(k.id[20], k.id[21], k.id[22], k.id[23])
				case syscall.AF_INET6:
					ip := make(net.IP, 16)
					copy(ip, k.id[20:36])
					k.dst = ip
				}
				k.uid = binary.LittleEndian.Uint32(payload[64:68])
				attrs := payload[72:]
				for aoff := 0; aoff+4 <= len(attrs); {
					rlen := int(binary.LittleEndian.Uint16(attrs[aoff : aoff+2]))
					rtype := binary.LittleEndian.Uint16(attrs[aoff+2 : aoff+4])
					if rlen < 4 || rlen > len(attrs)-aoff {
						break
					}
					if rtype == INET_DIAG_INFO {
						data := attrs[aoff+4 : aoff+rlen]
						if len(data) >= 56 {
							k.coInfo = true
							k.gui = time.Duration(binary.LittleEndian.Uint32(data[44:48])) * time.Millisecond
							k.nhan = time.Duration(binary.LittleEndian.Uint32(data[52:56])) * time.Millisecond
						}
					}
					astep := (rlen + 3) &^ 3
					if astep <= 0 || astep > len(attrs)-aoff {
						break
					}
					aoff += astep
				}
				ds = append(ds, k)
			}
		}
		step := (int(msgLen) + 3) &^ 3
		if step < 16 || step > len(b)-off {
			break
		}
		off += step
	}
	return ds, false, nil
}

func moNetlinkDiag() (int, error) {
	fd, err := syscall.Socket(syscall.AF_NETLINK, syscall.SOCK_DGRAM|syscall.SOCK_CLOEXEC, NETLINK_SOCK_DIAG)
	if err != nil {
		return -1, err
	}
	tv := syscall.Timeval{Sec: 2}
	if err := syscall.SetsockoptTimeval(fd, syscall.SOL_SOCKET, syscall.SO_RCVTIMEO, &tv); err != nil {
		syscall.Close(fd)
		return -1, err
	}
	if err := syscall.Bind(fd, &syscall.SockaddrNetlink{Family: syscall.AF_NETLINK}); err != nil {
		syscall.Close(fd)
		return -1, err
	}
	return fd, nil
}

// lietKe: liệt kê kết nối TCP ở trạng thái ESTABLISHED theo họ địa chỉ (AF_INET / AF_INET6).
func lietKe(ho uint8) ([]ketNoi, error) {
	fd, err := moNetlinkDiag()
	if err != nil {
		return nil, err
	}
	defer syscall.Close(fd)

	var req [72]byte
	binary.LittleEndian.PutUint32(req[0:4], 72)
	binary.LittleEndian.PutUint16(req[4:6], SOCK_DIAG_BY_FAMILY)
	binary.LittleEndian.PutUint16(req[6:8], syscall.NLM_F_REQUEST|syscall.NLM_F_DUMP)
	binary.LittleEndian.PutUint32(req[8:12], 1)
	req[16] = ho
	req[17] = syscall.IPPROTO_TCP
	req[18] = 1 << (INET_DIAG_INFO - 1)
	binary.LittleEndian.PutUint32(req[20:24], 1<<TCP_ESTABLISHED)

	if err := syscall.Sendto(fd, req[:], 0, &syscall.SockaddrNetlink{Family: syscall.AF_NETLINK}); err != nil {
		return nil, err
	}
	var res []ketNoi
	buf := make([]byte, 65536)
	for {
		n, _, err := syscall.Recvfrom(fd, buf, 0)
		if err != nil {
			if errors.Is(err, syscall.EINTR) {
				continue
			}
			return nil, err
		}
		if n == 0 {
			break
		}
		ds, xong, err := tachDiag(buf[:n])
		if err != nil {
			return nil, err
		}
		res = append(res, ds...)
		if xong {
			break
		}
	}
	return res, nil
}

// dongKetNoi: gửi SOCK_DESTROY cho đúng 1 socket (kể cả cookie). Errno 0 hoặc ENOENT → nil.
func dongKetNoi(k ketNoi) error {
	fd, err := moNetlinkDiag()
	if err != nil {
		return err
	}
	defer syscall.Close(fd)

	var req [72]byte
	binary.LittleEndian.PutUint32(req[0:4], 72)
	binary.LittleEndian.PutUint16(req[4:6], SOCK_DESTROY)
	binary.LittleEndian.PutUint16(req[6:8], syscall.NLM_F_REQUEST|syscall.NLM_F_ACK)
	binary.LittleEndian.PutUint32(req[8:12], 1)
	req[16] = k.ho
	req[17] = syscall.IPPROTO_TCP
	binary.LittleEndian.PutUint32(req[20:24], 1<<TCP_ESTABLISHED)
	copy(req[24:72], k.id[:])

	if err := syscall.Sendto(fd, req[:], 0, &syscall.SockaddrNetlink{Family: syscall.AF_NETLINK}); err != nil {
		return err
	}
	buf := make([]byte, 4096)
	for {
		n, _, err := syscall.Recvfrom(fd, buf, 0)
		if err != nil {
			if errors.Is(err, syscall.EINTR) {
				continue
			}
			return err
		}
		_, _, err = tachDiag(buf[:n])
		if err == nil || errors.Is(err, syscall.ENOENT) {
			return nil
		}
		return err
	}
}

// docProcAddr: đọc chuỗi HEX_IP:HEX_PORT trong /proc/net/tcp (4 byte LE) hoặc /proc/net/tcp6 (4 từ 32-bit LE).
func docProcAddr(s string, v6 bool) (net.IP, uint16, bool) {
	i := strings.IndexByte(s, ':')
	if i <= 0 {
		return nil, 0, false
	}
	ipHex, portHex := s[:i], s[i+1:]
	pv, err := strconv.ParseUint(portHex, 16, 16)
	if err != nil {
		return nil, 0, false
	}
	if !v6 {
		if len(ipHex) != 8 {
			return nil, 0, false
		}
		v, err := strconv.ParseUint(ipHex, 16, 32)
		if err != nil {
			return nil, 0, false
		}
		var b [4]byte
		binary.LittleEndian.PutUint32(b[:], uint32(v))
		return net.IPv4(b[0], b[1], b[2], b[3]), uint16(pv), true
	}
	if len(ipHex) != 32 {
		return nil, 0, false
	}
	ip := make(net.IP, 16)
	for w := 0; w < 4; w++ {
		v, err := strconv.ParseUint(ipHex[w*8:(w+1)*8], 16, 32)
		if err != nil {
			return nil, 0, false
		}
		binary.LittleEndian.PutUint32(ip[w*4:(w+1)*4], uint32(v))
	}
	return ip, uint16(pv), true
}

// docProcTCP: tách danh sách kết nối ESTABLISHED (st=01) từ /proc/net/tcp hoặc /proc/net/tcp6.
func docProcTCP(r io.Reader, v6 bool) []ketNoi {
	var ds []ketNoi
	sc := bufio.NewScanner(r)
	first := true
	for sc.Scan() {
		if first {
			first = false
			continue
		}
		f := strings.Fields(sc.Text())
		if len(f) < 8 || f[3] != "01" {
			continue
		}
		srcIP, sport, ok1 := docProcAddr(f[1], v6)
		dstIP, dport, ok2 := docProcAddr(f[2], v6)
		if !ok1 || !ok2 {
			continue
		}
		uid, err := strconv.ParseUint(f[7], 10, 32)
		if err != nil {
			continue
		}
		var k ketNoi
		if v6 {
			k.ho = syscall.AF_INET6
			copy(k.id[4:20], srcIP.To16())
			copy(k.id[20:36], dstIP.To16())
		} else {
			k.ho = syscall.AF_INET
			copy(k.id[4:8], srcIP.To4())
			copy(k.id[20:24], dstIP.To4())
		}
		binary.BigEndian.PutUint16(k.id[0:2], sport)
		binary.BigEndian.PutUint16(k.id[2:4], dport)
		k.sport, k.dport, k.dst, k.uid = sport, dport, dstIP, uint32(uid)
		ds = append(ds, k)
	}
	return ds
}

// lietKeProc: đường dự phòng đọc /proc/net/tcp và /proc/net/tcp6 khi netlink lỗi.
func lietKeProc() ([]ketNoi, error) {
	var ds []ketNoi
	var err4 error
	if f, err := os.Open("/proc/net/tcp"); err == nil {
		ds = append(ds, docProcTCP(f, false)...)
		f.Close()
	} else {
		err4 = err
	}
	if f, err := os.Open("/proc/net/tcp6"); err == nil {
		ds = append(ds, docProcTCP(f, true)...)
		f.Close()
	} else if err4 != nil {
		return nil, err4
	}
	return ds, nil
}

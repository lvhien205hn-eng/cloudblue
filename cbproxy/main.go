//go:build linux

// cbproxy — PROXY RIÊNG cho 1 máy Android (Cloud Phone CloudBlue). Chạy ROOT bên trong máy ảo; máy chủ đẩy vào qua adb.
//
// Mọi kết nối TCP của app trong máy → iptables (nat OUTPUT, REDIRECT) → cbproxy (127.0.0.1:PORT) → proxy của khách
// (SOCKS5 hoặc HTTP CONNECT, có user:pass) → đích thật. App không cần biết gì, không cần cài app proxy.
//
//   - Proxy chết / sai mật khẩu → TỰ ĐI MẠNG THƯỜNG (khách chọn): kết nối nào nối proxy hỏng thì nối thẳng; hỏng liên tiếp → cả máy
//     đi thẳng, 15 giây thử lại proxy 1 lần, lành thì quay lại dùng proxy.
//   - Proxy sống nhưng báo không tới được đích (đích chặn / sai cổng) → báo lỗi cho app như mạng thường, KHÔNG đi thẳng (không lộ IP).
//   - UDP không qua proxy; UDP 443 (QUIC) bị chặn để Chrome / YouTube / Google tự chuyển sang TCP → đi qua proxy.
//   - IPv6 TCP bị chặn (app tự dùng IPv4 → qua proxy). Mạng nội bộ / DNS của máy ảo (10.x, 192.168.x…) đi thẳng như cũ.
//   - 27/11: cổng web (80, 443, 8080, 8443): đọc trước tên miền app hỏi (SNI của TLS / dòng Host của HTTP) → xin proxy nối theo TÊN MIỀN
//     thay vì IP → proxy tự phân giải (đích có IPv6 thì kho proxy CloudBlue ra bằng IPv6 riêng của ô). Tắt: "sniff": false.
//   - Kết nối của chính cbproxy mang dấu SO_MARK 0x40000000 → iptables bỏ qua (không vòng lặp). Dấu này không đụng các bit Android
//     dùng để chọn mạng (16 bit thấp) → định tuyến vẫn theo mạng mặc định.
//   - Giám sát: tiến trình "super" chạy tiến trình "worker"; worker chết → gỡ iptables NGAY (máy vẫn có mạng), 2 giây sau bật lại;
//     chết liên tục → gỡ hẳn, đứng đó báo lỗi. Tắt (down) → gỡ sạch iptables.
//
// Lệnh:  cbproxy up -c CONF [-d DIR]     bật (chạy nền) + in trạng thái JSON
//
//	cbproxy down [-d DIR]           tắt + gỡ iptables
//	cbproxy status [-d DIR]         in trạng thái JSON (cũng ghi sẵn ở /data/local/tmp/cbproxy.json cho adb thường đọc)
//	cbproxy test -c CONF            thử proxy: in {"ok", "kind", "ip", "ms", "err"}
//	cbproxy version
//
// CONF (JSON): {"kind": "auto|socks5|http", "host": "…", "ips": ["1.2.3.4"], "port": 1080, "user": "…", "pass": "…"}
package main

import (
	"bufio"
	"context"
	"crypto/rand"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

const (
	VER       = "02.01b"
	MARK      = 0x40000000
	DEF_LOCAL = 12081
	PUB_STATE = "/data/local/tmp/cbproxy.json"
	CH_NAT    = "CBPX"
	CH_DNS    = "CBPXD"
	CH_FIL    = "CBPXF"
	CH_V6     = "CBPX6"
	CH_V6D    = "CBPX6D"
)

var DEF_DIR = "/data/adb/cbproxy"
var PUB = envOr("CBPX_PUB", PUB_STATE) // bộ thử đổi chỗ ghi trạng thái công khai

func envOr(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

type Conf struct {
	Kind  string   `json:"kind"`
	Host  string   `json:"host"`
	IPs   []string `json:"ips"`
	Port  int      `json:"port"`
	User  string   `json:"user"`
	Pass  string   `json:"pass"`
	Local int      `json:"local"`
	Quic  *bool    `json:"block_quic"`
	Fail  *bool    `json:"failover"`
	Sniff *bool    `json:"sniff"`
	DNS   *bool    `json:"dns"`
}

func (c *Conf) blockQuic() bool { return c.Quic == nil || *c.Quic }
func (c *Conf) sniff() bool     { return c.Sniff == nil || *c.Sniff }
func (c *Conf) failover() bool  { return c.Fail == nil || *c.Fail }
func (c *Conf) dns() bool       { return c.DNS != nil && *c.DNS }

type State struct {
	Ver     string `json:"ver"`
	Pid     int    `json:"pid"`
	Mode    string `json:"mode"` // starting | proxy | direct | crashed | off
	Kind    string `json:"kind"`
	Host    string `json:"host"`
	Port    int    `json:"port"`
	IP      string `json:"ip"`
	Ms      int    `json:"ms"`
	OkAt    int64  `json:"ok_at"`
	FailAt  int64  `json:"fail_at"`
	Err     string `json:"err"`
	Since   int64  `json:"since"`
	Beat    int64  `json:"beat"`
	Conns   int64  `json:"conns"`
	Via     int64  `json:"via"`
	Direct  int64  `json:"direct"`
	Refused int64  `json:"refused"`
	Sniffed int64  `json:"sniffed"` // kết nối đi theo tên miền đọc được (SNI / Host)
	DNS     string `json:"dns"`     // "" = không dùng · "qua" = qua cbproxy · "mot_phan" · "khong"
	DNSQ    int64  `json:"dns_q"`   // số câu hỏi DNS
	DNSBan  int64  `json:"dns_ban"` // số câu nhà mạng trả địa chỉ sai đã bị thay
	Cu      int64  `json:"cu"`      // số kết nối cũ đã đóng
	CuCach  string `json:"cu_cach"` // "diag" | "ipt" | ""
	Rules   bool   `json:"rules"`
	Running bool   `json:"running"`
	Age     int64  `json:"age"`
}

// ------------------------------------------------------------------ lỗi: proxy hỏng (đi thẳng được) / đích không tới được (không đi thẳng)
type proxyErr struct{ e error }

func (p *proxyErr) Error() string { return p.e.Error() }

type dstErr struct{ e error }

func (d *dstErr) Error() string { return d.e.Error() }

func pErr(f string, a ...interface{}) error { return &proxyErr{fmt.Errorf(f, a...)} }
func dErr(f string, a ...interface{}) error { return &dstErr{fmt.Errorf(f, a...)} }

// ------------------------------------------------------------------ nối ra ngoài (mang dấu → iptables bỏ qua)
var testNoMark = os.Getenv("CBPX_NOMARK") == "1"

func dialer(to time.Duration) *net.Dialer {
	return &net.Dialer{Timeout: to, KeepAlive: 30 * time.Second, Control: func(network, address string, c syscall.RawConn) error {
		if testNoMark {
			return nil
		}
		var serr error
		if err := c.Control(func(fd uintptr) { serr = syscall.SetsockoptInt(int(fd), syscall.SOL_SOCKET, syscall.SO_MARK, MARK) }); err != nil {
			return err
		}
		return serr
	}}
}

// target: đích muốn tới qua proxy — IP (kết nối của app) hoặc tên miền (thử proxy)
type target struct {
	host string
	port int
}

func (t target) String() string { return net.JoinHostPort(t.host, strconv.Itoa(t.port)) }

// socks5: bắt tay + CONNECT. Lỗi kết nối / đăng nhập = proxyErr; proxy báo không tới đích = dstErr.
func socks5(c net.Conn, t target, user, pass string) error {
	methods := []byte{0x00}
	if user != "" || pass != "" {
		methods = []byte{0x02, 0x00}
	}
	if _, err := c.Write(append([]byte{5, byte(len(methods))}, methods...)); err != nil {
		return pErr("gửi tới proxy lỗi: %v", err)
	}
	r := make([]byte, 2)
	if _, err := io.ReadFull(c, r); err != nil {
		return pErr("proxy không trả lời (SOCKS5): %v", err)
	}
	if r[0] != 5 {
		return pErr("không phải proxy SOCKS5")
	}
	switch r[1] {
	case 0x00:
	case 0x02:
		u, p := []byte(user), []byte(pass)
		if len(u) > 255 || len(p) > 255 {
			return pErr("user / mật khẩu quá dài")
		}
		a := append([]byte{1, byte(len(u))}, u...)
		a = append(a, byte(len(p)))
		a = append(a, p...)
		if _, err := c.Write(a); err != nil {
			return pErr("gửi user / mật khẩu lỗi: %v", err)
		}
		if _, err := io.ReadFull(c, r); err != nil {
			return pErr("proxy không trả lời đăng nhập: %v", err)
		}
		if r[1] != 0 {
			return pErr("proxy báo SAI user / mật khẩu")
		}
	case 0xFF:
		if user == "" && pass == "" {
			return pErr("proxy cần user / mật khẩu")
		}
		return pErr("proxy không nhận cách đăng nhập user / mật khẩu")
	default:
		return pErr("proxy SOCKS5 trả lời lạ (%d)", r[1])
	}
	req := []byte{5, 1, 0}
	if ip := net.ParseIP(t.host); ip != nil {
		if ip4 := ip.To4(); ip4 != nil {
			req = append(append(req, 1), ip4...)
		} else {
			req = append(append(req, 4), ip.To16()...)
		}
	} else {
		if len(t.host) > 255 {
			return dErr("tên miền quá dài")
		}
		req = append(append(req, 3, byte(len(t.host))), []byte(t.host)...)
	}
	req = append(req, byte(t.port>>8), byte(t.port))
	if _, err := c.Write(req); err != nil {
		return pErr("gửi lệnh nối lỗi: %v", err)
	}
	h := make([]byte, 4)
	if _, err := io.ReadFull(c, h); err != nil {
		return pErr("proxy không trả lời lệnh nối: %v", err)
	}
	if h[0] != 5 {
		return pErr("proxy SOCKS5 trả lời lạ")
	}
	if h[1] != 0 {
		return dErr("proxy báo không tới được đích (mã SOCKS %d)", h[1])
	}
	var n int
	switch h[3] {
	case 1:
		n = 4
	case 4:
		n = 16
	case 3:
		b := make([]byte, 1)
		if _, err := io.ReadFull(c, b); err != nil {
			return pErr("proxy trả lời thiếu: %v", err)
		}
		n = int(b[0])
	default:
		return pErr("proxy SOCKS5 trả địa chỉ lạ")
	}
	if _, err := io.ReadFull(c, make([]byte, n+2)); err != nil {
		return pErr("proxy trả lời thiếu: %v", err)
	}
	return nil
}

// bufConn: kết nối còn dữ liệu đọc thừa trong bộ đệm (sau trả lời HTTP CONNECT)
type bufConn struct {
	net.Conn
	r *bufio.Reader
}

func (b *bufConn) Read(p []byte) (int, error) { return b.r.Read(p) }
func (b *bufConn) CloseWrite() error {
	if tc, ok := b.Conn.(*net.TCPConn); ok {
		return tc.CloseWrite()
	}
	return b.Conn.Close()
}

func httpConnect(c net.Conn, t target, user, pass string) (net.Conn, error) {
	hp := t.String()
	req := "CONNECT " + hp + " HTTP/1.1\r\nHost: " + hp + "\r\n"
	if user != "" || pass != "" {
		req += "Proxy-Authorization: Basic " + base64.StdEncoding.EncodeToString([]byte(user+":"+pass)) + "\r\n"
	}
	req += "Proxy-Connection: Keep-Alive\r\nUser-Agent: cbproxy/" + VER + "\r\n\r\n"
	if _, err := io.WriteString(c, req); err != nil {
		return nil, pErr("gửi tới proxy lỗi: %v", err)
	}
	br := bufio.NewReaderSize(c, 4096)
	line, err := br.ReadString('\n')
	if err != nil {
		return nil, pErr("proxy không trả lời (HTTP): %v", err)
	}
	f := strings.Fields(line)
	if len(f) < 2 || !strings.HasPrefix(f[0], "HTTP/") {
		return nil, pErr("không phải proxy HTTP")
	}
	code, _ := strconv.Atoi(f[1])
	for i := 0; i < 100; i++ {
		l, err := br.ReadString('\n')
		if err != nil {
			return nil, pErr("proxy trả lời thiếu: %v", err)
		}
		if l == "\r\n" || l == "\n" {
			break
		}
	}
	switch {
	case code == 200:
	case code == 407:
		return nil, pErr("proxy báo SAI user / mật khẩu (407)")
	case code == 502 || code == 503 || code == 504 || code == 403:
		return nil, dErr("proxy báo không tới được đích (HTTP %d)", code)
	default:
		return nil, pErr("proxy HTTP trả lời %d", code)
	}
	if br.Buffered() > 0 {
		return &bufConn{c, br}, nil
	}
	return c, nil
}

// handshake qua proxy theo kiểu đã biết
func viaProxy(c net.Conn, kind string, t target, user, pass string) (net.Conn, error) {
	if kind == "http" {
		return httpConnect(c, t, user, pass)
	}
	if err := socks5(c, t, user, pass); err != nil {
		return nil, err
	}
	return c, nil
}

// ------------------------------------------------------------------ worker
type W struct {
	conf       Conf
	dir        string
	mu         sync.Mutex
	st         State
	kind       atomic.Value // "socks5" | "http"
	direct     atomic.Bool  // đang đi thẳng (proxy hỏng)
	fails      atomic.Int32 // lỗi proxy liên tiếp (kết nối của app)
	lastOK     atomic.Int64
	wake       chan struct{}
	dns        *dnsSrv
	dnsPort    int
	dnsMu      sync.Mutex // khoá riêng cho bật/tắt chuỗi DNS iptables (không giữ cùng w.mu)
	dnsActive  bool
	rulesReady atomic.Bool
	dnsCheckCh chan struct{}
	bat        sync.Map // khoá: cổng nguồn uint16 của kết nối app cbproxy đang giữ
	thang      sync.Map // khoá: *thangItem kết nối đi thẳng qua cbproxy (khi dns=true)
	cuChay     atomic.Bool
	thangChay  atomic.Bool
	stopCh     chan struct{}
	stopOnce   sync.Once
	logf       func(string, ...interface{})
	cuIptMu    sync.Mutex
	cuIptRules [][]string
	cuIptTimer *time.Timer
}

func (w *W) Kind() string {
	if k, ok := w.kind.Load().(string); ok && k != "" {
		return k
	}
	if w.conf.Kind == "http" || w.conf.Kind == "socks5" {
		return w.conf.Kind
	}
	return "socks5"
}

func (w *W) dialProxy(t target, to time.Duration) (net.Conn, error) {
	var last error = pErr("chưa có IP proxy")
	for _, ip := range w.conf.IPs {
		c, err := dialer(to).Dial("tcp", net.JoinHostPort(ip, strconv.Itoa(w.conf.Port)))
		if err != nil {
			last = pErr("không nối được proxy %s:%d: %v", ip, w.conf.Port, err)
			continue
		}
		c.SetDeadline(time.Now().Add(to + 2*time.Second))
		cc, err := viaProxy(c, w.Kind(), t, w.conf.User, w.conf.Pass)
		if err != nil {
			c.Close()
			if _, ok := err.(*dstErr); ok {
				return nil, err
			}
			last = err
			continue
		}
		c.SetDeadline(time.Time{})
		return cc, nil
	}
	return nil, last
}

// probe: thử proxy thật — nối qua proxy tới trang báo IP (không cần DNS trong máy: tên miền do proxy tự phân giải).
// Trả (IP ra, kiểu proxy, ms, lỗi). Proxy sống mà mọi trang thử đều không tới được → coi là SỐNG (chỉ không biết IP ra).
func probe(conf Conf, kinds []string) (string, string, int, error) {
	targets := []struct {
		t    target
		path string
		tls  bool
	}{
		{target{"1.1.1.1", 80}, "/cdn-cgi/trace", false},
		{target{"api.ipify.org", 80}, "/", false},
		{target{"ifconfig.me", 80}, "/ip", false},
	}
	var lastErr error = pErr("chưa thử")
	for _, kind := range kinds {
		w := &W{conf: conf}
		w.kind.Store(kind)
		alive := false
		for _, tg := range targets {
			t0 := time.Now()
			c, err := w.dialProxy(tg.t, 5*time.Second)
			if err != nil {
				lastErr = err
				if _, ok := err.(*dstErr); ok {
					alive = true
					continue
				}
				break // proxy hỏng với kiểu này → thử kiểu khác
			}
			alive = true
			ip, err := fetchIP(c, tg.t.host, tg.path, tg.tls)
			c.Close()
			ms := int(time.Since(t0) / time.Millisecond)
			if err == nil && ip != "" {
				return ip, kind, ms, nil
			}
			lastErr = dErr("đọc IP ra lỗi: %v", err)
		}
		if alive {
			return "", kind, 0, nil
		}
	}
	return "", "", 0, lastErr
}

func fetchIP(c net.Conn, host, path string, _ bool) (string, error) {
	c.SetDeadline(time.Now().Add(8 * time.Second))
	var rw io.ReadWriter = c
	if _, err := io.WriteString(rw, "GET "+path+" HTTP/1.1\r\nHost: "+host+"\r\nUser-Agent: cbproxy/"+VER+"\r\nConnection: close\r\n\r\n"); err != nil {
		return "", err
	}
	b, _ := io.ReadAll(io.LimitReader(rw, 16384))
	s := string(b)
	i := strings.Index(s, "\r\n\r\n")
	if i < 0 {
		return "", errors.New("trả lời lạ")
	}
	body := s[i+4:]
	if strings.HasPrefix(path, "/cdn-cgi/trace") {
		for _, l := range strings.Split(body, "\n") {
			if strings.HasPrefix(l, "ip=") {
				return cleanIP(strings.TrimSpace(l[3:])), nil
			}
		}
		return "", errors.New("không thấy ip=")
	}
	return cleanIP(strings.TrimSpace(body)), nil
}

func cleanIP(s string) string {
	if ip := net.ParseIP(s); ip != nil {
		return ip.String()
	}
	return ""
}

func (w *W) kinds() []string {
	switch w.conf.Kind {
	case "http":
		return []string{"http"}
	case "socks5":
		return []string{"socks5"}
	}
	if k, ok := w.kind.Load().(string); ok && k == "http" {
		return []string{"http", "socks5"}
	}
	return []string{"socks5", "http"}
}

func (w *W) doProbe() {
	ip, kind, ms, err := probe(w.conf, w.kinds())
	now := time.Now().Unix()
	w.mu.Lock()
	var wasDirect bool
	if err == nil {
		w.kind.Store(kind)
		wasDirect = w.direct.Swap(false)
		w.fails.Store(0)
		w.lastOK.Store(now)
		w.st.Mode, w.st.Kind, w.st.OkAt, w.st.Err = "proxy", kind, now, ""
		if ip != "" {
			w.st.IP, w.st.Ms = ip, ms
		}
	} else {
		w.direct.Store(true)
		w.st.Mode, w.st.FailAt, w.st.Err = "direct", now, err.Error()
	}
	w.mu.Unlock()
	w.syncDNS(false)
	if err != nil {
		w.xoaCuIpt()
	} else if wasDirect && w.conf.dns() && w.rulesReady.Load() {
		go w.dongThang()
		go w.dongCu()
	}
}

func (w *W) connFail(err error) {
	if _, ok := err.(*dstErr); ok {
		return
	}
	if w.fails.Add(1) >= 3 && !w.direct.Load() {
		w.direct.Store(true)
		w.mu.Lock()
		w.st.Mode, w.st.FailAt, w.st.Err = "direct", time.Now().Unix(), err.Error()
		w.mu.Unlock()
		go w.syncDNS(false)
		go w.xoaCuIpt()
		select {
		case w.wake <- struct{}{}:
		default:
		}
	}
}

func isFakeDst(ip net.IP) bool {
	ip4 := ip.To4()
	return ip4 != nil && (ip4[0] == 127 || ip4[0] == 0)
}

func (w *W) handle(c net.Conn) {
	defer c.Close()
	if ra, ok := c.RemoteAddr().(*net.TCPAddr); ok && ra.Port > 0 && ra.Port <= 65535 {
		sp := uint16(ra.Port)
		tok := new(byte)
		w.bat.Store(sp, tok)
		defer w.bat.CompareAndDelete(sp, tok)
	}
	atomic.AddInt64(&w.st.Conns, 1)
	dst, err := origDst(c)
	if err != nil {
		return
	}
	if dst.IP.IsLoopback() && (dst.Port == w.conf.Local || (w.dnsPort > 0 && dst.Port == w.dnsPort)) {
		return
	}
	fake := isFakeDst(dst.IP) && (dst.Port == 80 || dst.Port == 443)
	var up net.Conn
	var pre []byte
	wentDirect := false
	if fake {
		if !w.direct.Load() {
			var host string
			pre, host = sniffHost(c)
			if host != "" {
				atomic.AddInt64(&w.st.Sniffed, 1)
				up, err = w.dialProxy(target{host, dst.Port}, 8*time.Second)
				if err != nil {
					w.connFail(err)
					if _, ok := err.(*dstErr); ok || !w.conf.failover() {
						atomic.AddInt64(&w.st.Refused, 1)
						return
					}
					up = nil
				} else {
					w.fails.Store(0)
					w.lastOK.Store(time.Now().Unix())
					atomic.AddInt64(&w.st.Via, 1)
				}
			}
		}
		if up == nil {
			// Đích 127.x / 0.x không có tên miền hợp lệ hoặc đang đi thẳng → nối thẳng đích gốc (mang dấu, không lặp)
			up, err = dialer(10*time.Second).Dial("tcp", dst.String())
			if err != nil {
				return
			}
			wentDirect = true
			atomic.AddInt64(&w.st.Direct, 1)
		}
	} else {
		if !w.direct.Load() {
			t := target{dst.IP.String(), dst.Port}
			if w.conf.sniff() && sniffPorts[dst.Port] {
				var host string
				pre, host = sniffHost(c)
				if host != "" {
					t.host = host
					atomic.AddInt64(&w.st.Sniffed, 1)
				}
			}
			up, err = w.dialProxy(t, 8*time.Second)
			if err != nil {
				w.connFail(err)
				if _, ok := err.(*dstErr); ok || !w.conf.failover() {
					atomic.AddInt64(&w.st.Refused, 1)
					return
				}
				up = nil
			} else {
				w.fails.Store(0)
				w.lastOK.Store(time.Now().Unix())
				atomic.AddInt64(&w.st.Via, 1)
			}
		}
		if up == nil {
			if !w.conf.failover() {
				atomic.AddInt64(&w.st.Refused, 1)
				return
			}
			up, err = dialer(10*time.Second).Dial("tcp", dst.String())
			if err != nil {
				return
			}
			wentDirect = true
			atomic.AddInt64(&w.st.Direct, 1)
		}
	}
	defer up.Close()
	if len(pre) > 0 {
		if _, err := up.Write(pre); err != nil {
			return
		}
	}
	if wentDirect && w.conf.dns() {
		now := time.Now().UnixNano()
		ti := &thangItem{c: c, up: up, mo: now}
		if len(pre) > 0 {
			ti.gui.Store(now)
			ti.chieu.Store(1)
		}
		w.thang.Store(ti, struct{}{})
		defer w.thang.Delete(ti)
		c = &thangConn{Conn: c, ts: &ti.gui, chieu: &ti.chieu, dir: 1}
		up = &thangConn{Conn: up, ts: &ti.nhan, chieu: &ti.chieu, dir: 2}
	}
	relay(c, up)
}

// ------------------------------------------------------------------ đọc trước tên miền (27/11)
var sniffPorts = map[int]bool{80: true, 443: true, 8080: true, 8443: true}

// sniffHost: đọc những byte đầu app gửi (chờ tối đa 250 ms) → (byte đã đọc — phải gửi tiếp cho đích, tên miền hoặc "").
func sniffHost(c net.Conn) ([]byte, string) {
	buf := make([]byte, 0, 4096)
	tmp := make([]byte, 4096)
	end := time.Now().Add(250 * time.Millisecond)
	defer c.SetReadDeadline(time.Time{})
	for len(buf) < 16384 {
		c.SetReadDeadline(end)
		n, err := c.Read(tmp)
		buf = append(buf, tmp[:n]...)
		if h, done := parseHost(buf); done {
			return buf, h
		}
		if err != nil {
			break
		}
	}
	h, _ := parseHost(buf)
	return buf, h
}

// parseHost: TLS ClientHello → SNI · HTTP → Host. done = đủ dữ liệu để kết luận (không cần đọc thêm).
func parseHost(b []byte) (string, bool) {
	if len(b) == 0 {
		return "", false
	}
	if b[0] == 0x16 { // TLS handshake
		if len(b) < 5 {
			return "", false
		}
		rl := int(b[3])<<8 | int(b[4])
		if len(b) < 5+rl && len(b) < 16384 {
			return "", false
		}
		return validHost(tlsSNI(b[5:min(len(b), 5+rl)])), true
	}
	i := 0
	for i < len(b) && i < 10 && b[i] >= 'A' && b[i] <= 'Z' {
		i++
	}
	if i < 3 || i >= len(b) || b[i] != ' ' {
		return "", true // không phải HTTP / TLS → đi theo IP
	}
	hdr := string(b)
	e := strings.Index(hdr, "\r\n\r\n")
	if e < 0 {
		if len(b) >= 8192 {
			return "", true
		}
		return "", false
	}
	for _, l := range strings.Split(hdr[:e], "\r\n")[1:] {
		if k := strings.IndexByte(l, ':'); k > 0 && strings.EqualFold(strings.TrimSpace(l[:k]), "host") {
			h := strings.TrimSpace(l[k+1:])
			if hh, _, err := net.SplitHostPort(h); err == nil {
				h = hh
			}
			return validHost(h), true
		}
	}
	return "", true
}

func tlsSNI(h []byte) string {
	if len(h) < 4 || h[0] != 1 { // ClientHello
		return ""
	}
	p := h[4:]
	if len(p) < 34 {
		return ""
	}
	p = p[34:] // phiên bản + random
	if len(p) < 1 || len(p) < 1+int(p[0]) {
		return ""
	}
	p = p[1+int(p[0]):] // session id
	if len(p) < 2 {
		return ""
	}
	cs := int(p[0])<<8 | int(p[1])
	if len(p) < 2+cs {
		return ""
	}
	p = p[2+cs:]
	if len(p) < 1 || len(p) < 1+int(p[0]) {
		return ""
	}
	p = p[1+int(p[0]):] // compression
	if len(p) < 2 {
		return ""
	}
	el := int(p[0])<<8 | int(p[1])
	p = p[2:]
	if len(p) > el {
		p = p[:el]
	}
	for len(p) >= 4 {
		t, l := int(p[0])<<8|int(p[1]), int(p[2])<<8|int(p[3])
		if len(p) < 4+l {
			return ""
		}
		if t == 0 { // server_name
			d := p[4 : 4+l]
			if len(d) < 5 || d[2] != 0 {
				return ""
			}
			nl := int(d[3])<<8 | int(d[4])
			if len(d) < 5+nl {
				return ""
			}
			return string(d[5 : 5+nl])
		}
		p = p[4+l:]
	}
	return ""
}

// validHost: chỉ nhận tên miền thật (chữ, số, '-', '.', có dấu chấm, không phải IP) — còn lại đi theo IP như cũ.
func validHost(h string) string {
	h = strings.TrimSuffix(strings.ToLower(h), ".")
	if len(h) < 3 || len(h) > 253 || !strings.Contains(h, ".") || net.ParseIP(h) != nil {
		return ""
	}
	for _, r := range h {
		if !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9' || r == '-' || r == '.' || r == '_') {
			return ""
		}
	}
	if strings.HasPrefix(h, ".") || strings.HasPrefix(h, "-") || strings.Contains(h, "..") {
		return ""
	}
	return h
}

func min(a, b int) int {
	if a < b {
		return a
	}
	return b
}

type closeWriter interface{ CloseWrite() error }

func relay(a, b net.Conn) {
	var wg sync.WaitGroup
	wg.Add(2)
	cp := func(dst, src net.Conn) {
		defer wg.Done()
		io.Copy(dst, src)
		if cw, ok := dst.(closeWriter); ok {
			cw.CloseWrite()
		} else {
			dst.Close()
		}
	}
	go cp(a, b)
	go cp(b, a)
	wg.Wait()
}

// SO_ORIGINAL_DST (80): đích thật của kết nối bị iptables REDIRECT
func origDst(c net.Conn) (*net.TCPAddr, error) {
	if s := os.Getenv("CBPX_TEST_DST"); s != "" { // chỉ bộ thử không có iptables
		a, err := net.ResolveTCPAddr("tcp", s)
		return a, err
	}
	tc, ok := c.(*net.TCPConn)
	if !ok {
		return nil, errors.New("không phải TCP")
	}
	rc, err := tc.SyscallConn()
	if err != nil {
		return nil, err
	}
	var addr *net.TCPAddr
	var gerr error
	err = rc.Control(func(fd uintptr) {
		m, e := syscall.GetsockoptIPv6Mreq(int(fd), syscall.IPPROTO_IP, 80)
		if e != nil {
			gerr = e
			return
		}
		b := m.Multiaddr
		addr = &net.TCPAddr{IP: net.IPv4(b[4], b[5], b[6], b[7]), Port: int(b[2])<<8 | int(b[3])}
	})
	if err != nil {
		return nil, err
	}
	return addr, gerr
}

// ------------------------------------------------------------------ iptables
var (
	iptBin  = findBin("iptables")
	ip6tBin = findBin("ip6tables")
	iptWait = []string{"-w"}
)

func findBin(name string) string {
	for _, d := range []string{"/system/bin", "/system/xbin", "/vendor/bin", "/sbin", "/usr/sbin", "/usr/bin", "/bin"} {
		p := filepath.Join(d, name)
		if st, err := os.Stat(p); err == nil && !st.IsDir() {
			return p
		}
	}
	return name
}

func ipt(bin string, args ...string) (string, error) {
	a := append(append([]string{}, iptWait...), args...)
	out, err := exec.Command(bin, a...).CombinedOutput()
	s := string(out)
	if err != nil && len(iptWait) > 0 && (strings.Contains(s, "unknown option") || strings.Contains(s, "invalid option")) {
		iptWait = nil
		out, err = exec.Command(bin, args...).CombinedOutput()
		s = string(out)
	}
	return s, err
}

var private4 = []string{"0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12",
	"192.168.0.0/16", "224.0.0.0/4", "240.0.0.0/4"}

func markArg() []string {
	return []string{"-m", "mark", "--mark", fmt.Sprintf("0x%x/0x%x", MARK, MARK), "-j", "RETURN"}
}

func natRedirect(chain string, match []string, port int) error {
	a1 := append(append([]string{"-t", "nat", "-A", chain}, match...), "-j", "REDIRECT", "--to-ports", strconv.Itoa(port))
	if out, err := ipt(iptBin, a1...); err != nil {
		a2 := append(append([]string{"-t", "nat", "-A", chain}, match...), "-j", "DNAT", "--to-destination", fmt.Sprintf("127.0.0.1:%d", port))
		if out2, err2 := ipt(iptBin, a2...); err2 != nil {
			return fmt.Errorf("iptables nat: %v %s / %s", err, strings.TrimSpace(out), strings.TrimSpace(out2))
		}
	}
	return nil
}

func dnsBatV6() {
	ipt(ip6tBin, "-F", CH_V6D)
	if _, err := ipt(ip6tBin, "-A", CH_V6D, "-p", "udp", "--dport", "53", "-j", "REJECT"); err != nil {
		ipt(ip6tBin, "-F", CH_V6D)
		return
	}
	if _, err := ipt(ip6tBin, "-A", CH_V6D, "-p", "tcp", "--dport", "53", "-j", "REJECT", "--reject-with", "tcp-reset"); err != nil {
		ipt(ip6tBin, "-F", CH_V6D)
	}
}

func dnsBat(dnsPort int) {
	ipt(iptBin, "-t", "nat", "-F", CH_DNS)
	ipt(iptBin, "-t", "nat", "-A", CH_DNS, "-d", "127.0.0.0/8", "-j", "RETURN")
	_ = natRedirect(CH_DNS, []string{"-p", "udp", "--dport", "53"}, dnsPort)
	_ = natRedirect(CH_DNS, []string{"-p", "tcp", "--dport", "53"}, dnsPort)
	dnsBatV6()
}

func dnsTat() {
	ipt(iptBin, "-t", "nat", "-F", CH_DNS)
	ipt(ip6tBin, "-F", CH_V6D)
}

func rulesUp(c *Conf, dnsPort int) error {
	rulesDown()
	ipt(iptBin, "-t", "nat", "-N", CH_NAT)
	if out, err := ipt(iptBin, append([]string{"-t", "nat", "-A", CH_NAT}, markArg()...)...); err != nil {
		rulesDown()
		return fmt.Errorf("iptables nat: %v %s", err, strings.TrimSpace(out))
	}
	useDNS := c.dns() && dnsPort > 0
	if useDNS {
		ipt(iptBin, "-t", "nat", "-N", CH_DNS)
		if out, err := ipt(iptBin, "-t", "nat", "-A", CH_NAT, "-j", CH_DNS); err != nil {
			rulesDown()
			return fmt.Errorf("iptables nat: %v %s", err, strings.TrimSpace(out))
		}
		// Bắt địa chỉ giả đã nằm sẵn trong bộ nhớ đệm DNS của Android (127/8 và 0/8 cổng 443/80)
		for _, netCIDR := range []string{"127.0.0.0/8", "0.0.0.0/8"} {
			for _, p := range []string{"443", "80"} {
				if err := natRedirect(CH_NAT, []string{"-d", netCIDR, "-p", "tcp", "--dport", p}, c.Local); err != nil {
					rulesDown()
					return err
				}
			}
		}
	}
	var rules [][]string
	for _, n := range private4 {
		rules = append(rules, []string{"-d", n, "-j", "RETURN"})
	}
	for _, ip := range c.IPs {
		if p := net.ParseIP(ip); p != nil && p.To4() != nil {
			rules = append(rules, []string{"-d", p.String() + "/32", "-j", "RETURN"})
		}
	}
	for _, r := range rules {
		if out, err := ipt(iptBin, append([]string{"-t", "nat", "-A", CH_NAT}, r...)...); err != nil {
			rulesDown()
			return fmt.Errorf("iptables nat: %v %s", err, strings.TrimSpace(out))
		}
	}
	// bắt TCP về cổng của cbproxy: REDIRECT; nhân thiếu REDIRECT thì DNAT về 127.0.0.1 (cùng cách lấy đích gốc SO_ORIGINAL_DST)
	if err := natRedirect(CH_NAT, []string{"-p", "tcp"}, c.Local); err != nil {
		rulesDown()
		return err
	}
	if out, err := ipt(iptBin, "-t", "nat", "-I", "OUTPUT", "1", "-j", CH_NAT); err != nil {
		rulesDown()
		return fmt.Errorf("iptables nat OUTPUT: %v %s", err, strings.TrimSpace(out))
	}
	if c.blockQuic() { // chặn QUIC (UDP 443) → app chuyển sang TCP qua proxy; lỗi thì bỏ qua
		ipt(iptBin, "-N", CH_FIL)
		ipt(iptBin, append([]string{"-A", CH_FIL}, markArg()...)...)
		if _, err := ipt(iptBin, "-A", CH_FIL, "-p", "udp", "--dport", "443", "-j", "REJECT"); err != nil {
			ipt(iptBin, "-A", CH_FIL, "-p", "udp", "--dport", "443", "-j", "DROP")
		}
		ipt(iptBin, "-I", "OUTPUT", "1", "-j", CH_FIL)
	}
	{ // IPv6: chặn TCP ra ngoài (app tự dùng IPv4 → qua proxy); máy không có ip6tables thì các lệnh này lỗi, bỏ qua
		ipt(ip6tBin, "-N", CH_V6)
		ipt(ip6tBin, append([]string{"-A", CH_V6}, markArg()...)...)
		if useDNS {
			ipt(ip6tBin, "-N", CH_V6D)
			ipt(ip6tBin, "-A", CH_V6, "-j", CH_V6D)
		}
		for _, n := range []string{"::1/128", "fe80::/10", "fc00::/7", "ff00::/8"} {
			ipt(ip6tBin, "-A", CH_V6, "-d", n, "-j", "RETURN")
		}
		if _, err := ipt(ip6tBin, "-A", CH_V6, "-p", "tcp", "-j", "REJECT", "--reject-with", "tcp-reset"); err != nil {
			ipt(ip6tBin, "-A", CH_V6, "-p", "tcp", "-j", "DROP")
		}
		if c.blockQuic() {
			ipt(ip6tBin, "-A", CH_V6, "-p", "udp", "--dport", "443", "-j", "DROP")
		}
		ipt(ip6tBin, "-I", "OUTPUT", "1", "-j", CH_V6)
	}
	return nil
}

func rulesDown() {
	for i := 0; i < 10; i++ {
		if _, err := ipt(iptBin, "-t", "nat", "-D", "OUTPUT", "-j", CH_NAT); err != nil {
			break
		}
	}
	ipt(iptBin, "-t", "nat", "-F", CH_NAT)
	ipt(iptBin, "-t", "nat", "-X", CH_NAT)
	ipt(iptBin, "-t", "nat", "-F", CH_DNS)
	ipt(iptBin, "-t", "nat", "-X", CH_DNS)
	for i := 0; i < 10; i++ {
		if _, err := ipt(iptBin, "-D", "OUTPUT", "-j", CH_FIL); err != nil {
			break
		}
	}
	ipt(iptBin, "-F", CH_FIL)
	ipt(iptBin, "-X", CH_FIL)
	for i := 0; i < 10; i++ {
		if _, err := ipt(ip6tBin, "-D", "OUTPUT", "-j", CH_V6); err != nil {
			break
		}
	}
	ipt(ip6tBin, "-F", CH_V6)
	ipt(ip6tBin, "-X", CH_V6)
	ipt(ip6tBin, "-F", CH_V6D)
	ipt(ip6tBin, "-X", CH_V6D)
}

func rulesOn() bool {
	_, err := ipt(iptBin, "-t", "nat", "-C", "OUTPUT", "-j", CH_NAT)
	return err == nil
}

// ------------------------------------------------------------------ trạng thái
func writeJSON(path string, v interface{}, mode os.FileMode) {
	b, _ := json.Marshal(v)
	tmp := path + ".tmp"
	if err := os.WriteFile(tmp, b, mode); err == nil {
		os.Chmod(tmp, mode)
		os.Rename(tmp, path)
	}
}

func (w *W) save() {
	w.mu.Lock()
	s := w.st
	w.mu.Unlock()
	s.Conns, s.Via, s.Direct, s.Refused = atomic.LoadInt64(&w.st.Conns), atomic.LoadInt64(&w.st.Via), atomic.LoadInt64(&w.st.Direct), atomic.LoadInt64(&w.st.Refused)
	s.Sniffed = atomic.LoadInt64(&w.st.Sniffed)
	s.Cu = atomic.LoadInt64(&w.st.Cu)
	if w.dns != nil {
		s.DNSQ, s.DNSBan = w.dns.q.Load(), w.dns.ban.Load()
	}
	s.Beat = time.Now().Unix()
	writeJSON(filepath.Join(w.dir, "state.json"), s, 0600)
	writeJSON(PUB, s, 0644) // adb thường (không root) đọc được: máy chủ hỏi trạng thái mà không cần root
}

// syncDNS đồng bộ chuỗi iptables DNS theo chế độ proxy / direct; chỉ chạy iptables khi trạng thái đổi (trừ force).
func (w *W) syncDNS(force bool) {
	if w.dns == nil || w.dnsPort == 0 || !w.rulesReady.Load() {
		return
	}
	w.dnsMu.Lock()
	want := !w.direct.Load()
	if !force && w.dnsActive == want {
		w.dnsMu.Unlock()
		return
	}
	if want {
		dnsBat(w.dnsPort)
		w.dnsActive = true
		w.dnsMu.Unlock()
		w.triggerDNSCheck()
		return
	}
	dnsTat()
	w.dnsActive = false
	w.dnsMu.Unlock()
	w.dns.closePool()
	w.mu.Lock()
	w.st.DNS = ""
	w.mu.Unlock()
	w.save()
}

func (w *W) triggerDNSCheck() {
	if w.dnsCheckCh == nil {
		return
	}
	select {
	case w.dnsCheckCh <- struct{}{}:
	default:
	}
}

func (w *W) setDNSState(val string) {
	w.mu.Lock()
	w.st.DNS = val
	w.mu.Unlock()
	w.save()
}

func findPing() (string, bool) {
	if p := strings.TrimSpace(os.Getenv("CBPX_PING")); p != "" {
		return p, true
	}
	for _, d := range []string{"/system/bin", "/system/xbin", "/vendor/bin", "/bin", "/usr/bin", "/sbin"} {
		p := filepath.Join(d, "ping")
		if st, err := os.Stat(p); err == nil && !st.IsDir() {
			return p, true
		}
	}
	if p, err := exec.LookPath("ping"); err == nil {
		return p, true
	}
	return "", false
}

func runPing(pingCmd, name string) {
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	var bin string
	var args []string
	if st, err := os.Stat(pingCmd); err == nil && !st.IsDir() {
		bin = pingCmd
	} else {
		f := strings.Fields(pingCmd)
		if len(f) == 0 {
			return
		}
		bin = f[0]
		args = append(args, f[1:]...)
	}
	args = append(args, "-c", "1", "-W", "1", name)
	_ = exec.CommandContext(ctx, bin, args...).Run()
}

func randProbeName() string {
	var b [4]byte
	if _, err := rand.Read(b[:]); err != nil {
		return fmt.Sprintf("%x.cbdns.test", time.Now().UnixNano()&0xffffffff)
	}
	return hex.EncodeToString(b[:]) + ".cbdns.test"
}

func (w *W) runDNSCheck(rearmV6 bool) {
	if w.dns == nil || w.dnsPort == 0 || w.direct.Load() || !w.rulesReady.Load() {
		return
	}
	pingCmd, ok := findPing()
	if !ok {
		w.setDNSState("qua")
		return
	}
	if rearmV6 {
		w.dnsMu.Lock()
		if w.dnsActive {
			dnsBatV6()
		}
		w.dnsMu.Unlock()
	}
	tryOnce := func() bool {
		name := randProbeName()
		runPing(pingCmd, name)
		return w.dns.seenProbe(name)
	}
	if tryOnce() {
		w.setDNSState("qua")
		return
	}
	if w.direct.Load() {
		return
	}
	time.Sleep(200 * time.Millisecond)
	if tryOnce() {
		w.setDNSState("qua")
		return
	}
	if w.direct.Load() {
		return
	}
	// Không nhận sau 2 lần → xả CBPX6D rồi thử thêm 1 lần
	w.dnsMu.Lock()
	if w.dnsActive {
		ipt(ip6tBin, "-F", CH_V6D)
	}
	w.dnsMu.Unlock()
	if tryOnce() {
		w.setDNSState("mot_phan")
		return
	}
	if !w.direct.Load() {
		w.setDNSState("khong")
	}
}

func (w *W) dnsCheckLoop() {
	t := time.NewTicker(5 * time.Minute)
	defer t.Stop()
	for {
		select {
		case <-w.dnsCheckCh:
			w.runDNSCheck(false)
		case <-t.C:
			w.mu.Lock()
			cur := w.st.DNS
			w.mu.Unlock()
			if cur != "qua" && !w.direct.Load() {
				w.runDNSCheck(true)
			}
		}
	}
}

// ------------------------------------------------------------------ đóng kết nối cũ (02.01b, chỉ khi conf.dns() == true)
type thangItem struct {
	c     net.Conn
	up    net.Conn
	mo    int64
	gui   atomic.Int64 // UnixNano lần cuối app gửi dữ liệu
	nhan  atomic.Int64 // UnixNano lần cuối app nhận dữ liệu
	chieu atomic.Int32 // 1 = gửi (app→đích), 2 = nhận (đích→app)
}

func (ti *thangItem) asKetNoi(now int64) ketNoi {
	g := ti.gui.Load()
	if g == 0 {
		g = ti.mo
	}
	n := ti.nhan.Load()
	if n == 0 {
		n = ti.mo
	}
	gd := time.Duration(now - g)
	nd := time.Duration(now - n)
	if gd < 0 {
		gd = 0
	}
	if nd < 0 {
		nd = 0
	}
	if ti.chieu.Load() == 1 && nd <= gd { // vừa gửi câu hỏi, chưa nhận gì → chờ trả lời
		nd = gd + time.Nanosecond
	}
	return ketNoi{coInfo: true, gui: gd, nhan: nd}
}

type thangConn struct {
	net.Conn
	ts    *atomic.Int64
	chieu *atomic.Int32
	dir   int32
}

func (t *thangConn) Read(p []byte) (int, error) {
	n, err := t.Conn.Read(p)
	if n > 0 {
		t.ts.Store(time.Now().UnixNano())
		t.chieu.Store(t.dir)
	}
	return n, err
}

func (t *thangConn) CloseWrite() error {
	if cw, ok := t.Conn.(closeWriter); ok {
		return cw.CloseWrite()
	}
	return t.Conn.Close()
}

func (w *W) log(f string, a ...interface{}) {
	if w.logf != nil {
		w.logf(f, a...)
	}
}

func (w *W) stopping() bool {
	if w.stopCh == nil {
		return false
	}
	select {
	case <-w.stopCh:
		return true
	default:
		return false
	}
}

// sleepCu: ngủ tối đa d, dừng sớm ngay khi tắt hoặc direct bật lên.
func (w *W) sleepCu(d time.Duration) bool {
	end := time.Now().Add(d)
	for {
		if w.direct.Load() || w.stopping() {
			return false
		}
		rem := time.Until(end)
		if rem <= 0 {
			return true
		}
		step := rem
		if step > 200*time.Millisecond {
			step = 200 * time.Millisecond
		}
		t := time.NewTimer(step)
		if w.stopCh != nil {
			select {
			case <-w.stopCh:
				t.Stop()
				return false
			case <-t.C:
			}
		} else {
			<-t.C
		}
	}
}

func uidMin() uint32 {
	if s := os.Getenv("CBPX_UID_MIN"); s != "" {
		if v, err := strconv.ParseUint(s, 10, 32); err == nil {
			return uint32(v)
		}
	}
	return 10000
}

func (w *W) proxyIPSet() map[string]bool {
	m := make(map[string]bool, len(w.conf.IPs))
	for _, s := range w.conf.IPs {
		if ip := net.ParseIP(s); ip != nil {
			if ip4 := ip.To4(); ip4 != nil {
				m[ip4.String()] = true
			} else {
				m[ip.String()] = true
			}
		}
	}
	return m
}

func (w *W) laUngVien(k ketNoi, umin uint32, pxIPs map[string]bool) bool {
	if k.uid < umin || !laCongKhai(k.dst) {
		return false
	}
	ds := k.dst.String()
	if ip4 := k.dst.To4(); ip4 != nil {
		ds = ip4.String()
	}
	if pxIPs[ds] {
		return false
	}
	if _, ok := w.bat.Load(k.sport); ok {
		return false
	}
	return true
}

func (w *W) setCuCach(c string) {
	w.mu.Lock()
	w.st.CuCach = c
	w.mu.Unlock()
}

// themLuatCu: thêm 1 luật REJECT tcp-reset theo bộ 4 (IPv4 / IPv4-mapped) vào CBPXF, tối đa 120 luật.
func (w *W) themLuatCu(k ketNoi) bool {
	ip4 := k.dst.To4()
	if ip4 == nil {
		return false
	}
	w.cuIptMu.Lock()
	defer w.cuIptMu.Unlock()
	if w.direct.Load() || w.stopping() || len(w.cuIptRules) >= 120 {
		return false
	}
	if len(w.cuIptRules) == 0 {
		if _, err := ipt(iptBin, "-S", CH_FIL); err != nil {
			ipt(iptBin, "-N", CH_FIL)
			ipt(iptBin, append([]string{"-A", CH_FIL}, markArg()...)...)
		}
		if _, err := ipt(iptBin, "-C", "OUTPUT", "-j", CH_FIL); err != nil {
			ipt(iptBin, "-I", "OUTPUT", "1", "-j", CH_FIL)
		}
	}
	spec := []string{"-p", "tcp", "-d", ip4.String() + "/32",
		"--sport", strconv.Itoa(int(k.sport)),
		"--dport", strconv.Itoa(int(k.dport)),
		"-j", "REJECT", "--reject-with", "tcp-reset"}
	if _, err := ipt(iptBin, append([]string{"-A", CH_FIL}, spec...)...); err != nil {
		return false
	}
	w.cuIptRules = append(w.cuIptRules, spec)
	if w.cuIptTimer != nil {
		w.cuIptTimer.Stop()
	}
	w.cuIptTimer = time.AfterFunc(6*time.Minute, w.xoaCuIpt)
	return true
}

// dongCu: tìm và đóng kết nối TCP cũ của app (không qua cbproxy) theo luật rảnh.
func (w *W) dongCu() {
	if !w.conf.dns() || !w.rulesReady.Load() || w.direct.Load() || w.stopping() {
		return
	}
	if !w.cuChay.CompareAndSwap(false, true) {
		return
	}
	defer w.cuChay.Store(false)

	w.xoaCuIpt()
	umin := uidMin()
	pxIPs := w.proxyIPSet()
	start := time.Now()
	cach := "diag"
	switch strings.ToLower(strings.TrimSpace(os.Getenv("CBPX_CU"))) {
	case "proc":
		w.dongCuIpt(umin, pxIPs, start)
		return
	case "ipt":
		cach = "ipt"
	}

	deadline := start.Add(30 * time.Second)
	prev := make(map[[48]byte]bool)
	daXuLy := make(map[[48]byte]bool)
	var closed int64
	emptyStreak := 0

	for turn := 0; ; turn++ {
		if w.direct.Load() || w.stopping() {
			break
		}
		cuoi := !time.Now().Before(deadline)
		ds4, err4 := lietKe(syscall.AF_INET)
		if err4 != nil {
			w.dongCuIpt(umin, pxIPs, start)
			return
		}
		ds6, err6 := lietKe(syscall.AF_INET6)
		if err6 != nil && !errors.Is(err6, syscall.EAFNOSUPPORT) && !errors.Is(err6, syscall.EPROTONOSUPPORT) && !errors.Is(err6, syscall.ENOENT) {
			w.dongCuIpt(umin, pxIPs, start)
			return
		}
		all := append(ds4, ds6...)

		nextPrev := make(map[[48]byte]bool)
		candCount := 0
		turnClosed := 0
		for _, k := range all {
			if daXuLy[k.id] || !w.laUngVien(k, umin, pxIPs) {
				continue
			}
			candCount++
			if !prev[k.id] {
				nextPrev[k.id] = true
				continue
			}
			if !cuoi && !nenDong(k) {
				nextPrev[k.id] = true
				continue
			}
			if w.direct.Load() || w.stopping() {
				break
			}
			if cach == "diag" {
				if err := dongKetNoi(k); err != nil {
					if khongChoDong(err) {
						cach = "ipt"
					} else {
						continue
					}
				} else {
					closed++
					turnClosed++
					atomic.AddInt64(&w.st.Cu, 1)
					continue
				}
			}
			daXuLy[k.id] = true
			if w.themLuatCu(k) {
				closed++
				turnClosed++
				atomic.AddInt64(&w.st.Cu, 1)
			}
		}
		prev = nextPrev
		if turnClosed > 0 {
			w.setCuCach(cach)
			w.save()
		}

		if cuoi || w.direct.Load() || w.stopping() {
			break
		}
		if candCount == 0 {
			emptyStreak++
			if time.Since(start) >= 3*time.Second && emptyStreak >= 3 {
				break
			}
		} else {
			emptyStreak = 0
		}
		step := time.Second
		if turn < 6 {
			step = 500 * time.Millisecond
		}
		if rem := time.Until(deadline); rem <= 0 {
			continue
		} else if rem < step {
			step = rem
		}
		if !w.sleepCu(step) {
			break
		}
	}

	w.setCuCach(cach)
	w.save()
	w.log("kết nối cũ: đóng %d (cách %s, %.1fs)", closed, cach, time.Since(start).Seconds())
}

// dongCuIpt: đường dự phòng khi netlink lỗi hẳn — đọc /proc 2 lượt (không có tcp_info),
// thêm luật REJECT tcp-reset theo đúng bộ 4 (chỉ IPv4 / IPv4-mapped, tối đa 120 luật) vào CBPXF.
func (w *W) dongCuIpt(umin uint32, pxIPs map[string]bool, start time.Time) {
	if w.direct.Load() || w.stopping() {
		return
	}
	type bo4 struct {
		ip    string
		sport uint16
		dport uint16
	}
	ds1, err := lietKeProc()
	if err != nil {
		w.setCuCach("ipt")
		w.save()
		w.log("kết nối cũ: không đọc được danh sách kết nối (cách ipt)")
		return
	}
	prev4 := make(map[bo4]bool)
	for _, k := range ds1 {
		if !w.laUngVien(k, umin, pxIPs) {
			continue
		}
		if ip4 := k.dst.To4(); ip4 != nil {
			prev4[bo4{ip: ip4.String(), sport: k.sport, dport: k.dport}] = true
		}
	}
	if !w.sleepCu(500 * time.Millisecond) {
		return
	}
	ds2, err := lietKeProc()
	if err != nil {
		w.setCuCach("ipt")
		w.save()
		w.log("kết nối cũ: không đọc được danh sách kết nối (cách ipt)")
		return
	}
	seen := make(map[bo4]bool)
	var added int64
	for _, k := range ds2 {
		if w.direct.Load() || w.stopping() {
			break
		}
		if !w.laUngVien(k, umin, pxIPs) {
			continue
		}
		ip4 := k.dst.To4()
		if ip4 == nil {
			continue
		}
		key := bo4{ip: ip4.String(), sport: k.sport, dport: k.dport}
		if seen[key] || !prev4[key] {
			continue
		}
		seen[key] = true
		if w.themLuatCu(k) {
			added++
			atomic.AddInt64(&w.st.Cu, 1)
		}
	}
	w.setCuCach("ipt")
	w.save()
	w.log("kết nối cũ: đóng %d (cách ipt, %.1fs)", added, time.Since(start).Seconds())
}

// xoaCuIpt: xoá đúng các luật bộ 4 đã thêm vào CBPXF bằng -D.
func (w *W) xoaCuIpt() {
	w.cuIptMu.Lock()
	if w.cuIptTimer != nil {
		w.cuIptTimer.Stop()
		w.cuIptTimer = nil
	}
	rules := w.cuIptRules
	w.cuIptRules = nil
	w.cuIptMu.Unlock()
	for _, spec := range rules {
		ipt(iptBin, append([]string{"-D", CH_FIL}, spec...)...)
	}
}

// dongThang: đóng các kết nối đi thẳng qua cbproxy mở từ lúc direct khi proxy sống lại.
func (w *W) dongThang() {
	if !w.conf.dns() || w.direct.Load() || w.stopping() {
		return
	}
	if !w.thangChay.CompareAndSwap(false, true) {
		return
	}
	defer w.thangChay.Store(false)

	start := time.Now()
	deadline := start.Add(30 * time.Second)
	var closed int64

	for turn := 0; ; turn++ {
		if w.direct.Load() || w.stopping() {
			break
		}
		cuoi := !time.Now().Before(deadline)
		now := time.Now().UnixNano()
		remain := 0
		w.thang.Range(func(key, _ interface{}) bool {
			if w.direct.Load() || w.stopping() {
				return false
			}
			ti := key.(*thangItem)
			if cuoi || nenDong(ti.asKetNoi(now)) {
				w.thang.Delete(ti)
				ti.c.Close()
				ti.up.Close()
				closed++
				atomic.AddInt64(&w.st.Cu, 1)
			} else {
				remain++
			}
			return true
		})
		if remain == 0 || cuoi || w.direct.Load() || w.stopping() {
			break
		}
		step := time.Second
		if turn < 6 {
			step = 500 * time.Millisecond
		}
		if rem := time.Until(deadline); rem <= 0 {
			continue
		} else if rem < step {
			step = rem
		}
		if !w.sleepCu(step) {
			break
		}
	}
	if closed > 0 {
		w.save()
		w.log("kết nối thẳng cũ: đóng %d (%.1fs)", closed, time.Since(start).Seconds())
	}
}

func worker(conf Conf, dir string) int {
	logf := func(f string, a ...interface{}) {
		fmt.Fprintf(os.Stderr, time.Now().Format("01-02 15:04:05 ")+f+"\n", a...)
	}
	noOOM()
	ln, err := net.Listen("tcp4", fmt.Sprintf("127.0.0.1:%d", conf.Local))
	if err != nil {
		logf("không mở được cổng %d: %v", conf.Local, err)
		return 3
	}
	w := &W{conf: conf, dir: dir, wake: make(chan struct{}, 1), stopCh: make(chan struct{}), logf: logf}
	if conf.dns() {
		dialPrimary := func(ctx context.Context, host string, port int) (net.Conn, error) {
			to := dnsDefPrimaryTO
			if dl, ok := ctx.Deadline(); ok {
				rem := time.Until(dl)
				if rem <= 0 {
					return nil, ctx.Err()
				}
				if rem < to {
					to = rem
				}
			}
			c, err := w.dialProxy(target{host, port}, to)
			if err != nil {
				return nil, err
			}
			if ctx.Err() != nil {
				c.Close()
				return nil, ctx.Err()
			}
			return c, nil
		}
		dialSecondary := func(ctx context.Context, addr string) (net.Conn, error) {
			return dialer(dnsDefSecondTO).DialContext(ctx, "udp4", addr)
		}
		ds := newDNS(dialPrimary, dialSecondary, w.direct.Load, logf)
		if p, err := ds.listen(conf.Local); err != nil {
			logf("không mở được cổng DNS (%d..%d): %v — chạy không DNS", conf.Local+1, conf.Local+9, err)
		} else {
			w.dns = ds
			w.dnsPort = p
			w.dnsCheckCh = make(chan struct{}, 1)
			go w.dnsCheckLoop()
		}
	}
	now := time.Now().Unix()
	w.st = State{Ver: VER, Pid: os.Getpid(), Mode: "starting", Host: conf.Host, Port: conf.Port, Since: now}
	w.save()
	w.doProbe() // biết proxy sống / chết trước khi bắt app đi qua
	if err := rulesUp(&conf, w.dnsPort); err != nil {
		logf("%v", err)
		if w.dns != nil {
			w.dns.Close()
		}
		w.mu.Lock()
		w.st.Err = err.Error()
		w.mu.Unlock()
		w.save()
		return 4
	}
	w.rulesReady.Store(true)
	w.syncDNS(true)
	if conf.dns() && !w.direct.Load() {
		go w.dongCu()
	}
	w.mu.Lock()
	w.st.Rules = true
	w.mu.Unlock()
	w.save()
	logf("chạy: proxy %s:%d (%s) · chế độ %s · IP ra %s · DNS cổng %d", conf.Host, conf.Port, w.Kind(), w.st.Mode, w.st.IP, w.dnsPort)

	sig := make(chan os.Signal, 2)
	signal.Notify(sig, syscall.SIGTERM, syscall.SIGINT, syscall.SIGHUP)
	go func() {
		<-sig
		w.stopOnce.Do(func() { close(w.stopCh) })
		w.xoaCuIpt()
		if w.dns != nil {
			w.dns.Close()
		}
		rulesDown()
		w.mu.Lock()
		w.st.Mode, w.st.Rules = "off", false
		w.mu.Unlock()
		w.save()
		os.Exit(0)
	}()
	go func() { // canh proxy: đang dùng → 60 giây thử 1 lần (cập nhật IP ra); đang đi thẳng → 15 giây thử lại
		for {
			d := 60 * time.Second
			if w.direct.Load() {
				d = 15 * time.Second
			}
			select {
			case <-time.After(d):
			case <-w.wake:
				time.Sleep(2 * time.Second)
			}
			w.doProbe()
		}
	}()
	go func() { // nhịp sống + iptables bị xoá mất (Android nạp lại) → gắn lại
		n := 0
		for {
			time.Sleep(5 * time.Second)
			n++
			if n%3 == 0 && !rulesOn() {
				w.xoaCuIpt()
				w.dnsMu.Lock()
				err := rulesUp(&conf, w.dnsPort)
				recheck := false
				if err == nil && w.dns != nil && w.dnsPort > 0 {
					if !w.direct.Load() {
						dnsBat(w.dnsPort)
						w.dnsActive = true
						recheck = true
					} else {
						dnsTat()
						w.dnsActive = false
					}
				}
				w.dnsMu.Unlock()
				if err != nil {
					logf("gắn lại iptables lỗi: %v", err)
				} else {
					if recheck {
						w.triggerDNSCheck()
					}
					logf("iptables bị xoá → đã gắn lại")
					if conf.dns() && !w.direct.Load() {
						go w.dongCu()
					}
				}
			}
			w.save()
		}
	}()
	for {
		c, err := ln.Accept()
		if err != nil {
			time.Sleep(50 * time.Millisecond)
			continue
		}
		go w.handle(c)
	}
}

// ------------------------------------------------------------------ giám sát + bật / tắt
func pidAlive(pid int) bool {
	if pid <= 0 {
		return false
	}
	if syscall.Kill(pid, 0) != nil {
		return false
	}
	b, err := os.ReadFile(fmt.Sprintf("/proc/%d/cmdline", pid))
	return err == nil && strings.Contains(string(b), "cbproxy")
}

func readPid(p string) int {
	b, err := os.ReadFile(p)
	if err != nil {
		return 0
	}
	n, _ := strconv.Atoi(strings.TrimSpace(string(b)))
	return n
}

// thoát khỏi nhóm tiến trình của adbd / su: "adb unroot" khởi động lại adbd cũng không giết cbproxy
func escapeCgroup() {
	for _, p := range []string{"/sys/fs/cgroup/cgroup.procs", "/acct/cgroup.procs", "/dev/cpuctl/cgroup.procs"} {
		os.WriteFile(p, []byte("0"), 0644)
	}
}

// không để Android dọn bộ nhớ giết cbproxy (giết giữa chừng = iptables còn, cổng đóng → máy mất mạng tới lần canh sau)
func noOOM() { os.WriteFile("/proc/self/oom_score_adj", []byte("-1000"), 0644) }

func super(confPath, dir string) int {
	escapeCgroup()
	noOOM()
	self, _ := os.Executable()
	os.WriteFile(filepath.Join(dir, "super.pid"), []byte(strconv.Itoa(os.Getpid())), 0600)
	var cur *os.Process
	var curMu sync.Mutex
	stopping := atomic.Bool{}
	sig := make(chan os.Signal, 2)
	signal.Notify(sig, syscall.SIGTERM, syscall.SIGINT, syscall.SIGHUP)
	go func() {
		<-sig
		stopping.Store(true)
		curMu.Lock()
		if cur != nil {
			cur.Signal(syscall.SIGTERM)
		}
		curMu.Unlock()
		time.Sleep(1500 * time.Millisecond)
		curMu.Lock()
		if cur != nil {
			cur.Kill()
		}
		curMu.Unlock()
		rulesDown()
		os.Remove(filepath.Join(dir, "super.pid"))
		os.Exit(0)
	}()
	var deaths []time.Time
	for !stopping.Load() {
		lf, _ := os.OpenFile(filepath.Join(dir, "log"), os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0600)
		p, err := os.StartProcess(self, []string{self, "worker", "-c", confPath, "-d", dir}, &os.ProcAttr{Files: []*os.File{nil, lf, lf}})
		if lf != nil {
			lf.Close()
		}
		if err != nil {
			time.Sleep(3 * time.Second)
			continue
		}
		curMu.Lock()
		cur = p
		curMu.Unlock()
		os.WriteFile(filepath.Join(dir, "worker.pid"), []byte(strconv.Itoa(p.Pid)), 0600)
		ps, _ := p.Wait()
		curMu.Lock()
		cur = nil
		curMu.Unlock()
		if stopping.Load() {
			break
		}
		rulesDown() // worker chết → app vẫn có mạng (đi thẳng) trong lúc bật lại
		now := time.Now()
		deaths = append(deaths, now)
		k := 0
		for _, t := range deaths {
			if now.Sub(t) < 2*time.Minute {
				deaths[k] = t
				k++
			}
		}
		deaths = deaths[:k]
		code := -1
		if ps != nil {
			code = ps.ExitCode()
		}
		if len(deaths) >= 5 || code == 3 || code == 4 {
			st := State{Ver: VER, Pid: os.Getpid(), Mode: "crashed", Err: fmt.Sprintf("tiến trình proxy dừng (mã %d) — đã gỡ, máy đi mạng thường", code), Beat: now.Unix()}
			if old, err := os.ReadFile(filepath.Join(dir, "state.json")); err == nil {
				var o State
				if json.Unmarshal(old, &o) == nil && o.Err != "" {
					st.Err = o.Err + " — đã gỡ, máy đi mạng thường"
				}
			}
			writeJSON(filepath.Join(dir, "state.json"), st, 0600)
			writeJSON(PUB, st, 0644)
			os.Remove(filepath.Join(dir, "super.pid"))
			return 5
		}
		time.Sleep(2 * time.Second)
	}
	return 0
}

func loadConf(path string) (Conf, error) {
	var c Conf
	b, err := os.ReadFile(path)
	if err != nil {
		return c, err
	}
	if err := json.Unmarshal(b, &c); err != nil {
		return c, fmt.Errorf("cấu hình hỏng: %v", err)
	}
	if c.Local == 0 {
		c.Local = DEF_LOCAL
	}
	if c.Port < 1 || c.Port > 65535 {
		return c, errors.New("cổng proxy sai")
	}
	ok := false
	for _, s := range c.IPs {
		if net.ParseIP(s) != nil {
			ok = true
		}
	}
	if !ok {
		return c, errors.New("chưa có IP proxy (máy chủ chưa phân giải được tên miền)")
	}
	switch c.Kind {
	case "", "auto", "socks5", "http":
	default:
		return c, errors.New("kiểu proxy sai (auto / socks5 / http)")
	}
	return c, nil
}

func stop(dir string) {
	for _, n := range []string{"super.pid", "worker.pid"} {
		if pid := readPid(filepath.Join(dir, n)); pidAlive(pid) {
			syscall.Kill(pid, syscall.SIGTERM)
		}
	}
	for i := 0; i < 30; i++ {
		if !pidAlive(readPid(filepath.Join(dir, "super.pid"))) && !pidAlive(readPid(filepath.Join(dir, "worker.pid"))) {
			break
		}
		time.Sleep(100 * time.Millisecond)
	}
	for _, n := range []string{"super.pid", "worker.pid"} {
		if pid := readPid(filepath.Join(dir, n)); pidAlive(pid) {
			syscall.Kill(pid, syscall.SIGKILL)
		}
		os.Remove(filepath.Join(dir, n))
	}
	rulesDown()
}

func status(dir string) State {
	var s State
	b, err := os.ReadFile(filepath.Join(dir, "state.json"))
	if err != nil {
		b, err = os.ReadFile(PUB)
	}
	if err == nil {
		json.Unmarshal(b, &s)
	}
	s.Running = pidAlive(readPid(filepath.Join(dir, "super.pid"))) && pidAlive(readPid(filepath.Join(dir, "worker.pid")))
	if s.Beat > 0 {
		s.Age = time.Now().Unix() - s.Beat
	}
	if !s.Running && s.Mode != "crashed" {
		s.Mode = "off"
	}
	s.Rules = rulesOn()
	return s
}

func out(v interface{}) {
	b, _ := json.Marshal(v)
	fmt.Println(string(b))
}

func main() {
	if len(os.Args) < 2 {
		fmt.Fprintln(os.Stderr, "cbproxy up|down|status|test|version")
		os.Exit(2)
	}
	cmd := os.Args[1]
	fs := flag.NewFlagSet(cmd, flag.ExitOnError)
	confPath := fs.String("c", "", "cấu hình JSON")
	dir := fs.String("d", DEF_DIR, "thư mục làm việc")
	fs.Parse(os.Args[2:])
	switch cmd {
	case "version":
		fmt.Println(VER)
	case "worker":
		c, err := loadConf(*confPath)
		if err != nil {
			fmt.Fprintln(os.Stderr, err)
			os.Exit(4)
		}
		os.Exit(worker(c, *dir))
	case "super":
		os.Exit(super(*confPath, *dir))
	case "test":
		c, err := loadConf(*confPath)
		if err != nil {
			out(map[string]interface{}{"ok": false, "err": err.Error()})
			os.Exit(1)
		}
		w := &W{conf: c}
		t0 := time.Now()
		ip, kind, ms, err := probe(c, w.kinds())
		if err != nil {
			out(map[string]interface{}{"ok": false, "err": err.Error(), "ms": int(time.Since(t0) / time.Millisecond)})
			os.Exit(1)
		}
		out(map[string]interface{}{"ok": true, "kind": kind, "ip": ip, "ms": ms})
	case "up":
		c, err := loadConf(*confPath)
		if err != nil {
			out(map[string]interface{}{"ok": false, "err": err.Error()})
			os.Exit(1)
		}
		os.MkdirAll(*dir, 0700)
		stop(*dir)
		cp := filepath.Join(*dir, "conf.json")
		if abs, _ := filepath.Abs(*confPath); abs != cp {
			b, _ := json.Marshal(c)
			if err := os.WriteFile(cp, b, 0600); err != nil {
				out(map[string]interface{}{"ok": false, "err": "không ghi được cấu hình: " + err.Error()})
				os.Exit(1)
			}
		}
		os.Remove(filepath.Join(*dir, "state.json"))
		if fi, err := os.Stat(filepath.Join(*dir, "log")); err == nil && fi.Size() > 256<<10 {
			os.Remove(filepath.Join(*dir, "log"))
		}
		self, _ := os.Executable()
		devnull, _ := os.OpenFile(os.DevNull, os.O_RDWR, 0)
		p, err := os.StartProcess(self, []string{self, "super", "-c", cp, "-d", *dir},
			&os.ProcAttr{Files: []*os.File{devnull, devnull, devnull}, Sys: &syscall.SysProcAttr{Setsid: true}})
		if err != nil {
			out(map[string]interface{}{"ok": false, "err": "không chạy được: " + err.Error()})
			os.Exit(1)
		}
		p.Release()
		t0 := time.Now()
		for time.Since(t0) < 25*time.Second {
			time.Sleep(250 * time.Millisecond)
			s := status(*dir)
			if s.Mode == "crashed" {
				out(map[string]interface{}{"ok": false, "err": s.Err, "state": s})
				os.Exit(1)
			}
			if s.Running && s.Rules && (s.Mode == "proxy" || s.Mode == "direct") {
				out(map[string]interface{}{"ok": true, "state": s})
				return
			}
		}
		s := status(*dir)
		out(map[string]interface{}{"ok": false, "err": "chưa bật xong sau 25 giây", "state": s})
		os.Exit(1)
	case "down":
		stop(*dir)
		os.Remove(PUB)
		os.Remove(filepath.Join(*dir, "state.json"))
		out(map[string]interface{}{"ok": true, "rules": rulesOn()})
	case "status":
		out(status(*dir))
	default:
		fmt.Fprintln(os.Stderr, "lệnh lạ:", cmd)
		os.Exit(2)
	}
}

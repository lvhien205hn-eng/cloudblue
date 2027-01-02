// ovpn.go — máy khách OpenVPN chạy hoàn toàn trong tiến trình (không driver, không đổi mạng của Windows / Linux).
//
// Chỉ làm đúng phần cần cho máy VPN Gate (SoftEther) và máy OpenVPN thường: TLS mode, key-method 2, UDP + TCP, AES-CBC + HMAC hoặc AES-GCM,
// P_DATA_V1 / V2, đổi khoá giữa chừng (soft reset) do máy chủ hoặc do mình. Tệp cấu hình tải về là DỮ LIỆU LẠ: chỉ đọc các dòng có tên trong
// danh sách cho phép, không bao giờ chạy lệnh (up / down / script…) ghi trong tệp.
package main

import (
	"bytes"
	"context"
	"crypto"
	"crypto/aes"
	"crypto/cipher"
	"crypto/hmac"
	"crypto/md5"
	"crypto/rand"
	"crypto/sha1"
	"crypto/sha256"
	"crypto/sha512"
	"crypto/subtle"
	"crypto/tls"
	"crypto/x509"
	"encoding/binary"
	"encoding/pem"
	"errors"
	"fmt"
	"hash"
	"io"
	"net"
	"net/netip"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const (
	opSoftReset   = 3
	opControl     = 4
	opAck         = 5
	opDataV1      = 6
	opHardClient2 = 7
	opHardServer2 = 8
	opDataV2      = 9

	ctlChunk  = 1100 // 1 gói điều khiển chở tối đa chừng này byte TLS
	ctlWindow = 4    // số gói điều khiển chưa được báo nhận (OpenVPN cũ chỉ giữ 4 – 8)
)

var ovPing = []byte{0x2a, 0x18, 0x7b, 0xf3, 0x64, 0x1e, 0xb4, 0xcb, 0x07, 0xed, 0x2d, 0x0a, 0x98, 0x1f, 0xc7, 0x48}

var errClosed = errors.New("đường VPN đã đóng")

func ovMin(a, b int) int {
	if a < b {
		return a
	}
	return b
}

func ovMax(a, b int) int {
	if a > b {
		return a
	}
	return b
}

// ovSauHuy thay context.AfterFunc để biên dịch được với Go 1.20.
func ovSauHuy(ctx context.Context, fn func()) func() bool {
	if ctx.Done() == nil {
		return func() bool { return true }
	}
	done := make(chan struct{})
	var mu sync.Mutex
	daChay := false
	daDung := false
	go func() {
		select {
		case <-ctx.Done():
			mu.Lock()
			if daDung {
				mu.Unlock()
				return
			}
			daChay = true
			mu.Unlock()
			fn()
		case <-done:
		}
	}()
	return func() bool {
		mu.Lock()
		defer mu.Unlock()
		if daChay {
			return false
		}
		if !daDung {
			daDung = true
			close(done)
		}
		return true
	}
}

// ---------------------------------------------------------------- cấu hình

type OvConf struct {
	Proto  string // udp | tcp
	Host   string
	Port   int
	Cipher string
	Auth   string
	CA     []byte
	Cert   []byte
	Key    []byte
	User   string
	Pass   string
	Comp   bool // có byte nén trước gói (comp-lzo / compress)
}

func (c *OvConf) Addr() string { return net.JoinHostPort(c.Host, strconv.Itoa(c.Port)) }

// parseOvpn đọc tệp .ovpn: chỉ nhận các dòng cần dùng, dòng lạ bỏ qua, kiểu không hỗ trợ → lỗi.
func parseOvpn(text string) (*OvConf, error) {
	if len(text) > 64<<10 {
		return nil, errors.New("tệp cấu hình quá dài")
	}
	c := &OvConf{Proto: "udp", Port: 1194, Cipher: "AES-128-CBC", Auth: "SHA1", User: "vpn", Pass: "vpn"}
	blocks := map[string]*bytes.Buffer{}
	in := ""
	for _, ln := range strings.Split(strings.ReplaceAll(text, "\r", ""), "\n") {
		s := strings.TrimSpace(ln)
		if in != "" {
			if s == "</"+in+">" {
				in = ""
				continue
			}
			blocks[in].WriteString(s + "\n")
			continue
		}
		if s == "" || s[0] == '#' || s[0] == ';' {
			continue
		}
		if s[0] == '<' && strings.HasSuffix(s, ">") && !strings.HasPrefix(s, "</") {
			in = s[1 : len(s)-1]
			blocks[in] = &bytes.Buffer{}
			continue
		}
		f := strings.Fields(s)
		switch f[0] {
		case "proto":
			if len(f) > 1 {
				c.Proto = "udp"
				if strings.HasPrefix(f[1], "tcp") {
					c.Proto = "tcp"
				}
			}
		case "remote":
			if len(f) > 1 && c.Host == "" {
				c.Host = f[1]
				if len(f) > 2 {
					p, err := strconv.Atoi(f[2])
					if err != nil || p < 1 || p > 65535 {
						return nil, errors.New("cổng sai")
					}
					c.Port = p
				}
				if len(f) > 3 {
					c.Proto = "udp"
					if strings.HasPrefix(f[3], "tcp") {
						c.Proto = "tcp"
					}
				}
			}
		case "cipher":
			if len(f) > 1 {
				c.Cipher = strings.ToUpper(f[1])
			}
		case "auth":
			if len(f) > 1 {
				c.Auth = strings.ToUpper(f[1])
			}
		case "dev":
			if len(f) > 1 && !strings.HasPrefix(f[1], "tun") {
				return nil, errors.New("chỉ hỗ trợ dev tun")
			}
		case "comp-lzo", "compress":
			c.Comp = true
		case "tls-auth", "tls-crypt", "tls-crypt-v2", "http-proxy", "socks-proxy", "fragment":
			return nil, errors.New("chưa hỗ trợ " + f[0])
		}
	}
	for _, k := range []string{"tls-auth", "tls-crypt", "tls-crypt-v2"} {
		if blocks[k] != nil {
			return nil, errors.New("chưa hỗ trợ " + k)
		}
	}
	get := func(k string) []byte {
		if b := blocks[k]; b != nil {
			return b.Bytes()
		}
		return nil
	}
	c.CA, c.Cert, c.Key = get("ca"), get("cert"), get("key")
	if c.Host == "" {
		return nil, errors.New("không có địa chỉ máy chủ")
	}
	if _, _, err := cipherOf(c.Cipher); err != nil {
		return nil, err
	}
	if hashOf(c.Auth) == nil {
		return nil, errors.New("auth lạ: " + c.Auth)
	}
	return c, nil
}

func cipherOf(name string) (keyLen int, gcm bool, err error) {
	switch strings.ToUpper(name) {
	case "AES-128-CBC":
		return 16, false, nil
	case "AES-192-CBC":
		return 24, false, nil
	case "AES-256-CBC":
		return 32, false, nil
	case "AES-128-GCM":
		return 16, true, nil
	case "AES-256-GCM":
		return 32, true, nil
	}
	return 0, false, errors.New("cipher lạ: " + name)
}

func hashOf(name string) func() hash.Hash {
	switch strings.ToUpper(name) {
	case "SHA1":
		return sha1.New
	case "SHA256":
		return sha256.New
	case "SHA512":
		return sha512.New
	}
	return nil
}

// ---------------------------------------------------------------- khoá dữ liệu

type dataKey struct {
	id     byte
	gcm    bool
	encBlk cipher.Block
	decBlk cipher.Block
	encMac []byte
	decMac []byte
	hash   func() hash.Hash
	macLen int
	encG   cipher.AEAD
	decG   cipher.AEAD
	encIV  [12]byte
	decIV  [12]byte
	pid    atomic.Uint32
	at     time.Time

	rmu  sync.Mutex // chống phát lại: cửa sổ 64 gói
	rmax uint32
	rbit uint64
}

// prf1 = TLS 1.0 PRF (MD5 xor SHA1) — OpenVPN key-method 2 dùng đúng hàm này dù TLS bản nào.
func prf1(secret []byte, label string, seeds ...[]byte) func(n int) []byte {
	seed := []byte(label)
	for _, s := range seeds {
		seed = append(seed, s...)
	}
	ph := func(h func() hash.Hash, sec []byte, out []byte) {
		m := hmac.New(h, sec)
		m.Write(seed)
		a := m.Sum(nil)
		for len(out) > 0 {
			m.Reset()
			m.Write(a)
			m.Write(seed)
			b := m.Sum(nil)
			n := ovMin(len(b), len(out))
			for i := 0; i < n; i++ {
				out[i] ^= b[i]
			}
			out = out[n:]
			m.Reset()
			m.Write(a)
			a = m.Sum(nil)
		}
	}
	return func(n int) []byte {
		out := make([]byte, n)
		half := (len(secret) + 1) / 2
		ph(md5.New, secret[:half], out)
		ph(sha1.New, secret[len(secret)-half:], out)
		return out
	}
}

type keySrc struct{ pre, r1, r2 []byte }

func makeDataKey(id byte, cipherName, authName string, c, s keySrc, csid, ssid []byte) (*dataKey, error) {
	master := prf1(c.pre, "OpenVPN master secret", c.r1, s.r1)(48)
	kb := prf1(master, "OpenVPN key expansion", c.r2, s.r2, csid, ssid)(256)
	kl, gcm, err := cipherOf(cipherName)
	if err != nil {
		return nil, err
	}
	k := &dataKey{id: id, gcm: gcm, at: time.Now()}
	if k.encBlk, err = aes.NewCipher(kb[0:kl]); err != nil {
		return nil, err
	}
	if k.decBlk, err = aes.NewCipher(kb[128 : 128+kl]); err != nil {
		return nil, err
	}
	if gcm {
		if k.encG, err = cipher.NewGCM(k.encBlk); err != nil {
			return nil, err
		}
		if k.decG, err = cipher.NewGCM(k.decBlk); err != nil {
			return nil, err
		}
		copy(k.encIV[4:], kb[64:72])
		copy(k.decIV[4:], kb[192:200])
		return k, nil
	}
	if k.hash = hashOf(authName); k.hash == nil {
		return nil, errors.New("auth lạ: " + authName)
	}
	k.macLen = k.hash().Size()
	k.encMac = append([]byte(nil), kb[64:64+k.macLen]...)
	k.decMac = append([]byte(nil), kb[192:192+k.macLen]...)
	return k, nil
}

func (k *dataKey) replayOK(id uint32) bool {
	k.rmu.Lock()
	defer k.rmu.Unlock()
	switch {
	case id == 0:
		return false
	case id > k.rmax:
		d := id - k.rmax
		if d >= 64 {
			k.rbit = 0
		} else {
			k.rbit <<= d
		}
		k.rbit |= 1
		k.rmax = id
		return true
	case k.rmax-id >= 64:
		return false
	}
	b := uint64(1) << (k.rmax - id)
	if k.rbit&b != 0 {
		return false
	}
	k.rbit |= b
	return true
}

// seal: gói dữ liệu hoàn chỉnh (kể cả byte mở đầu). peer < 0 → P_DATA_V1.
func (k *dataKey) seal(peer int, comp bool, ip []byte) ([]byte, error) {
	head := []byte{opDataV1<<3 | k.id}
	if peer >= 0 {
		head = []byte{opDataV2<<3 | k.id, byte(peer >> 16), byte(peer >> 8), byte(peer)}
	}
	id := k.pid.Add(1)
	if id >= 0xff000000 {
		return nil, errors.New("hết số gói của khoá")
	}
	var pid [4]byte
	binary.BigEndian.PutUint32(pid[:], id)
	n := len(ip)
	if comp {
		n++
	}
	if k.gcm {
		pt := make([]byte, 0, n)
		if comp {
			pt = append(pt, 0xfa)
		}
		pt = append(pt, ip...)
		iv := k.encIV
		copy(iv[:4], pid[:])
		ad := pid[:]
		if peer >= 0 {
			ad = append(append([]byte(nil), head...), pid[:]...)
		}
		ct := k.encG.Seal(nil, iv[:], pt, ad)
		out := make([]byte, 0, len(head)+4+len(ct))
		out = append(append(out, head...), pid[:]...)
		out = append(out, ct[len(ct)-16:]...)
		return append(out, ct[:len(ct)-16]...), nil
	}
	pad := 16 - (4+n)%16
	tot := 4 + n + pad
	out := make([]byte, len(head)+k.macLen+16+tot)
	copy(out, head)
	iv := out[len(head)+k.macLen : len(head)+k.macLen+16]
	if _, err := rand.Read(iv); err != nil {
		return nil, err
	}
	b := out[len(head)+k.macLen+16:]
	copy(b, pid[:])
	j := 4
	if comp {
		b[4] = 0xfa
		j = 5
	}
	copy(b[j:], ip)
	for i := 4 + n; i < tot; i++ {
		b[i] = byte(pad)
	}
	cipher.NewCBCEncrypter(k.encBlk, iv).CryptBlocks(b, b)
	m := hmac.New(k.hash, k.encMac)
	m.Write(out[len(head)+k.macLen:])
	m.Sum(out[len(head):len(head)])
	return out, nil
}

// open: trả gói IP (hoặc gói ping) — sai khoá / phát lại → lỗi.
func (k *dataKey) open(head, b []byte, comp bool) ([]byte, error) {
	var pt []byte
	if k.gcm {
		if len(b) < 4+16 {
			return nil, errors.New("gói ngắn")
		}
		iv := k.decIV
		copy(iv[:4], b[:4])
		ad := append([]byte(nil), b[:4]...)
		if len(head) == 4 {
			ad = append(append([]byte(nil), head...), b[:4]...)
		}
		ct := append(append(make([]byte, 0, len(b)-4), b[20:]...), b[4:20]...)
		p, err := k.decG.Open(ct[:0], iv[:], ct, ad)
		if err != nil {
			return nil, err
		}
		if !k.replayOK(binary.BigEndian.Uint32(b[:4])) {
			return nil, errors.New("gói lặp")
		}
		pt = p
	} else {
		if len(b) < k.macLen+32 || (len(b)-k.macLen)%16 != 0 {
			return nil, errors.New("gói ngắn")
		}
		m := hmac.New(k.hash, k.decMac)
		m.Write(b[k.macLen:])
		if subtle.ConstantTimeCompare(m.Sum(nil), b[:k.macLen]) != 1 {
			return nil, errors.New("sai chữ ký gói")
		}
		iv, ct := b[k.macLen:k.macLen+16], b[k.macLen+16:]
		p := make([]byte, len(ct))
		cipher.NewCBCDecrypter(k.decBlk, iv).CryptBlocks(p, ct)
		pad := int(p[len(p)-1])
		if pad < 1 || pad > 16 || pad > len(p)-4 {
			return nil, errors.New("đệm sai")
		}
		if !k.replayOK(binary.BigEndian.Uint32(p[:4])) {
			return nil, errors.New("gói lặp")
		}
		pt = p[4 : len(p)-pad]
	}
	if comp && len(pt) > 0 {
		switch pt[0] {
		case 0xfa, 0x00: // không nén
			pt = pt[1:]
		default:
			return nil, errors.New("gói nén — không hỗ trợ")
		}
	}
	return pt, nil
}

// ---------------------------------------------------------------- kênh điều khiển (1 kênh cho mỗi lần thoả thuận khoá)

type ctlPkt struct {
	pid  uint32
	op   byte
	data []byte
	at   time.Time
	n    int
}

type ctlChan struct {
	o      *ovConn
	key    byte
	mu     sync.Mutex
	cond   *sync.Cond
	next   uint32 // số gói gửi kế tiếp
	sent   []*ctlPkt
	want   uint32 // số gói nhận kế tiếp
	early  map[uint32][]byte
	rbuf   bytes.Buffer
	closed bool
	dl     time.Time
}

func newCtl(o *ovConn, key byte) *ctlChan {
	c := &ctlChan{o: o, key: key, early: map[uint32][]byte{}}
	c.cond = sync.NewCond(&c.mu)
	return c
}

func (c *ctlChan) close() {
	c.mu.Lock()
	c.closed = true
	c.cond.Broadcast()
	c.mu.Unlock()
}

// send xếp 1 gói vào cửa sổ gửi; cửa sổ đầy thì chờ.
func (c *ctlChan) send(op byte, data []byte) error {
	c.mu.Lock()
	for len(c.sent) >= ctlWindow && !c.closed {
		c.cond.Wait()
	}
	if c.closed {
		c.mu.Unlock()
		return errClosed
	}
	p := &ctlPkt{pid: c.next, op: op, data: append([]byte(nil), data...), at: time.Now(), n: 1}
	c.next++
	c.sent = append(c.sent, p)
	c.mu.Unlock()
	return c.o.sendCtl(p.op, c.key, p.pid, p.data)
}

func (c *ctlChan) acked(ids []uint32) {
	c.mu.Lock()
	for _, id := range ids {
		for i, p := range c.sent {
			if p.pid == id {
				c.sent = append(c.sent[:i], c.sent[i+1:]...)
				break
			}
		}
	}
	c.cond.Broadcast()
	c.mu.Unlock()
}

// got nhận 1 gói (đã báo nhận ở nơi gọi), xếp lại đúng thứ tự.
func (c *ctlChan) got(pid uint32, data []byte) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if pid < c.want || pid > c.want+32 {
		return
	}
	c.early[pid] = append([]byte(nil), data...)
	for {
		d, ok := c.early[c.want]
		if !ok {
			break
		}
		delete(c.early, c.want)
		c.want++
		if c.rbuf.Len() < 256<<10 {
			c.rbuf.Write(d)
		}
	}
	c.cond.Broadcast()
}

// tick gửi lại gói chưa được báo nhận (UDP mất gói). Trả false khi đã gửi quá nhiều lần.
func (c *ctlChan) tick(now time.Time) bool {
	c.mu.Lock()
	var re []*ctlPkt
	ok := true
	for _, p := range c.sent {
		wait := time.Second << ovMin(p.n-1, 3)
		if now.Sub(p.at) >= wait {
			if p.n >= 8 {
				ok = false
			}
			p.n++
			p.at = now
			re = append(re, p)
		}
	}
	c.mu.Unlock()
	for _, p := range re {
		_ = c.o.sendCtl(p.op, c.key, p.pid, p.data)
	}
	return ok
}

// net.Conn cho crypto/tls
func (c *ctlChan) Read(b []byte) (int, error) {
	c.mu.Lock()
	defer c.mu.Unlock()
	for c.rbuf.Len() == 0 {
		if c.closed {
			return 0, io.EOF
		}
		if !c.dl.IsZero() && time.Now().After(c.dl) {
			return 0, errTimeout{}
		}
		c.cond.Wait()
	}
	return c.rbuf.Read(b)
}

func (c *ctlChan) Write(b []byte) (int, error) {
	n := 0
	for len(b) > 0 {
		k := ovMin(len(b), ctlChunk)
		if err := c.send(opControl, b[:k]); err != nil {
			return n, err
		}
		n += k
		b = b[k:]
	}
	return n, nil
}

type errTimeout struct{}

func (errTimeout) Error() string   { return "quá giờ" }
func (errTimeout) Timeout() bool   { return true }
func (errTimeout) Temporary() bool { return true }

func (c *ctlChan) Close() error         { c.close(); return nil }
func (c *ctlChan) LocalAddr() net.Addr  { return c.o.raw.LocalAddr() }
func (c *ctlChan) RemoteAddr() net.Addr { return c.o.raw.RemoteAddr() }
func (c *ctlChan) SetDeadline(t time.Time) error {
	c.mu.Lock()
	c.dl = t
	c.cond.Broadcast()
	c.mu.Unlock()
	if !t.IsZero() {
		time.AfterFunc(time.Until(t)+time.Millisecond, func() { c.mu.Lock(); c.cond.Broadcast(); c.mu.Unlock() })
	}
	return nil
}
func (c *ctlChan) SetReadDeadline(t time.Time) error  { return c.SetDeadline(t) }
func (c *ctlChan) SetWriteDeadline(t time.Time) error { return nil }

// ---------------------------------------------------------------- đường nối

// Push: thứ máy chủ giao (địa chỉ trong đường hầm, DNS, nhịp ping…)
type Push struct {
	IP      netip.Addr
	Gateway netip.Addr
	DNS     []netip.Addr
	MTU     int
	Cipher  string
	PeerID  int
	Ping    int
	Restart int
	Raw     string
}

type ovConn struct {
	conf   *OvConf
	raw    net.Conn
	framed bool
	wmu    sync.Mutex

	sid  [8]byte
	rsid [8]byte
	have atomic.Bool

	mu    sync.Mutex
	chans map[byte]*ctlChan
	keys  map[byte]*dataKey
	cur   *dataKey
	push  Push

	pending pendKey // khoá của lần thoả thuận đầu (máy chủ chọn bộ mã khác thì dựng lại từ đây)

	recv   func(ip []byte) // gói IP giải mã xong
	rx     atomic.Int64
	tx     atomic.Int64
	lastRx atomic.Int64
	lastTx atomic.Int64
	no     atomic.Int64 // mốc (ms) của gói IP đầu tiên đang chờ trả lời mà từ đó chưa nhận lại gói IP nào; 0 = không chờ ai

	done chan struct{}
	once sync.Once
	err  atomic.Value
}

func (o *ovConn) fail(e error) {
	o.once.Do(func() {
		if e != nil {
			o.err.Store(e)
		}
		close(o.done)
		o.raw.Close()
		o.mu.Lock()
		for _, c := range o.chans {
			c.close()
		}
		o.mu.Unlock()
	})
}

func (o *ovConn) Close()                { o.fail(errClosed) }
func (o *ovConn) Done() <-chan struct{} { return o.done }
func (o *ovConn) Err() error {
	if e, _ := o.err.Load().(error); e != nil {
		return e
	}
	return nil
}

// canDap: gói IPv4 gửi đi này có chờ bên kia trả lời không (TCP mở / có dữ liệu / đóng, hoặc hỏi tên miền).
// ACK trơn, RST và UDP khác thì không — nhờ vậy kết nối đang nghỉ không bị hiểu nhầm là đường đứng.
func canDap(ip []byte) bool {
	if len(ip) < 28 || ip[0]>>4 != 4 {
		return false
	}
	ihl := int(ip[0]&15) * 4
	switch ip[9] {
	case 6:
		if ihl < 20 || len(ip) < ihl+20 {
			return false
		}
		t := ip[ihl:]
		if t[13]&0x04 != 0 {
			return false
		}
		return t[13]&0x03 != 0 || len(t) > int(t[12]>>4)*4
	case 17:
		return ihl >= 20 && len(ip) >= ihl+8 && binary.BigEndian.Uint16(ip[ihl+2:]) == 53
	}
	return false
}

func (o *ovConn) ghiGui(ip []byte) {
	if o.no.Load() == 0 && canDap(ip) {
		o.no.CompareAndSwap(0, time.Now().UnixMilli())
	}
}

func (o *ovConn) ghiNhan() {
	if o.no.Load() != 0 {
		o.no.Store(0)
	}
}

// ImLang: đã gửi đi mà bao lâu rồi chưa nhận lại gói nào (0 = đường vẫn trả lời, hoặc đang rảnh).
func (o *ovConn) ImLang() time.Duration {
	if m := o.no.Load(); m != 0 {
		return time.Duration(time.Now().UnixMilli()-m) * time.Millisecond
	}
	return 0
}

func (o *ovConn) writeRaw(b []byte) error {
	o.lastTx.Store(time.Now().UnixMilli())
	o.tx.Add(int64(len(b)))
	o.wmu.Lock()
	defer o.wmu.Unlock()
	if o.framed {
		f := make([]byte, 2+len(b))
		binary.BigEndian.PutUint16(f, uint16(len(b)))
		copy(f[2:], b)
		_ = o.raw.SetWriteDeadline(time.Now().Add(15 * time.Second))
		_, err := o.raw.Write(f)
		if err != nil {
			go o.fail(fmt.Errorf("gửi lỗi: %w", err))
		}
		return err
	}
	_, err := o.raw.Write(b)
	return err
}

func (o *ovConn) sendCtl(op, key byte, pid uint32, data []byte) error {
	b := make([]byte, 0, 14+len(data))
	b = append(b, op<<3|key)
	b = append(b, o.sid[:]...)
	b = append(b, 0) // gói điều khiển không kèm báo nhận — báo nhận gửi riêng ngay khi nhận
	b = binary.BigEndian.AppendUint32(b, pid)
	return o.writeRaw(append(b, data...))
}

func (o *ovConn) sendAck(key byte, pid uint32) {
	b := make([]byte, 0, 22)
	b = append(b, opAck<<3|key)
	b = append(b, o.sid[:]...)
	b = append(b, 1)
	b = binary.BigEndian.AppendUint32(b, pid)
	b = append(b, o.rsid[:]...)
	_ = o.writeRaw(b)
}

func (o *ovConn) reader() {
	buf := make([]byte, 65536)
	for {
		var pkt []byte
		if o.framed {
			if _, err := io.ReadFull(o.raw, buf[:2]); err != nil {
				o.fail(fmt.Errorf("đường nối đứt: %w", err))
				return
			}
			n := int(binary.BigEndian.Uint16(buf))
			if n == 0 || n > 4096 {
				o.fail(errors.New("khung TCP sai"))
				return
			}
			if _, err := io.ReadFull(o.raw, buf[:n]); err != nil {
				o.fail(fmt.Errorf("đường nối đứt: %w", err))
				return
			}
			pkt = buf[:n]
		} else {
			n, err := o.raw.Read(buf)
			if err != nil {
				select {
				case <-o.done:
					return
				default:
				}
				var ne net.Error
				if errors.As(err, &ne) && ne.Timeout() {
					continue
				}
				// UDP: ICMP « cổng đóng » về dưới dạng lỗi đọc → coi như máy chết
				o.fail(fmt.Errorf("đường nối đứt: %w", err))
				return
			}
			pkt = buf[:n]
		}
		if len(pkt) > 0 {
			o.rx.Add(int64(len(pkt)))
			o.handle(pkt)
		}
	}
}

func (o *ovConn) handle(pkt []byte) {
	op, key := pkt[0]>>3, pkt[0]&7
	switch op {
	case opDataV1, opDataV2:
		h := 1
		if op == opDataV2 {
			h = 4
		}
		if len(pkt) <= h {
			return
		}
		o.mu.Lock()
		k := o.keys[key]
		o.mu.Unlock()
		if k == nil {
			return
		}
		ip, err := k.open(pkt[:h], pkt[h:], o.conf.Comp)
		if err != nil {
			return
		}
		o.lastRx.Store(time.Now().UnixMilli())
		if bytes.Equal(ip, ovPing) || len(ip) < 20 {
			return
		}
		o.ghiNhan()
		if o.recv != nil {
			o.recv(ip)
		}
	case opAck, opControl, opHardServer2, opSoftReset:
		b := pkt[1:]
		if len(b) < 9 {
			return
		}
		sid := b[:8]
		if !o.have.Load() {
			if op != opHardServer2 {
				return
			}
			copy(o.rsid[:], sid)
			o.have.Store(true)
		} else if !bytes.Equal(sid, o.rsid[:]) {
			return
		}
		na := int(b[8])
		b = b[9:]
		var ids []uint32
		if na > 0 {
			if na > 8 || len(b) < na*4+8 {
				return
			}
			for i := 0; i < na; i++ {
				ids = append(ids, binary.BigEndian.Uint32(b[i*4:]))
			}
			if !bytes.Equal(b[na*4:na*4+8], o.sid[:]) {
				return
			}
			b = b[na*4+8:]
		}
		o.lastRx.Store(time.Now().UnixMilli())
		o.mu.Lock()
		c := o.chans[key]
		if c == nil && op == opSoftReset && o.cur != nil && len(o.chans) < 6 { // máy chủ đòi đổi khoá
			c = newCtl(o, key)
			o.chans[key] = c
			go o.rekey(c, false)
		}
		o.mu.Unlock()
		if c == nil {
			return
		}
		if len(ids) > 0 {
			c.acked(ids)
		}
		if op == opAck || len(b) < 4 {
			return
		}
		pid := binary.BigEndian.Uint32(b)
		o.sendAck(key, pid)
		c.got(pid, b[4:])
	}
}

func (o *ovConn) ticker() {
	t := time.NewTicker(250 * time.Millisecond)
	defer t.Stop()
	for {
		select {
		case <-o.done:
			return
		case now := <-t.C:
			o.mu.Lock()
			cs := make([]*ctlChan, 0, len(o.chans))
			for _, c := range o.chans {
				cs = append(cs, c)
			}
			k, ping, rst := o.cur, o.push.Ping, o.push.Restart
			o.mu.Unlock()
			if !o.framed {
				for _, c := range cs {
					if !c.tick(now) && k == nil {
						o.fail(errors.New("máy VPN không trả lời"))
						return
					}
				}
			}
			if k == nil {
				continue
			}
			ms := now.UnixMilli()
			if ms-o.lastTx.Load() >= int64(ping)*1000 {
				o.sendData(ovPing)
			}
			if ms-o.lastRx.Load() >= int64(rst)*1000 {
				o.fail(errors.New("máy VPN im quá lâu"))
				return
			}
		}
	}
}

func (o *ovConn) sendData(ip []byte) {
	o.mu.Lock()
	k, peer := o.cur, o.push.PeerID
	o.mu.Unlock()
	if k == nil {
		return
	}
	b, err := k.seal(peer, o.conf.Comp, ip)
	if err != nil {
		o.fail(err)
		return
	}
	o.ghiGui(ip)
	_ = o.writeRaw(b)
}

// ---------------------------------------------------------------- TLS + thoả thuận khoá

func ovTLS(c *OvConf) (*tls.Config, error) {
	pool := x509.NewCertPool()
	var anchors [][]byte
	rest := c.CA
	for {
		var b *pem.Block
		b, rest = pem.Decode(rest)
		if b == nil {
			break
		}
		if x, err := x509.ParseCertificate(b.Bytes); err == nil {
			pool.AddCert(x)
			anchors = append(anchors, x.Raw)
		}
	}
	if len(anchors) == 0 {
		return nil, errors.New("tệp cấu hình thiếu chứng chỉ gốc (ca)")
	}
	t := &tls.Config{
		MinVersion:         tls.VersionTLS10, // nhiều máy tình nguyện còn chạy bản cũ
		InsecureSkipVerify: true,             // không có tên miền để so → tự kiểm chuỗi chứng chỉ với « ca » ở dưới
		CipherSuites: []uint16{
			tls.TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256, tls.TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256,
			tls.TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384, tls.TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA, tls.TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA,
			tls.TLS_RSA_WITH_AES_128_GCM_SHA256, tls.TLS_RSA_WITH_AES_256_GCM_SHA384,
			tls.TLS_RSA_WITH_AES_128_CBC_SHA, tls.TLS_RSA_WITH_AES_256_CBC_SHA,
		},
		VerifyPeerCertificate: func(raw [][]byte, _ [][]*x509.Certificate) error {
			if len(raw) == 0 {
				return errors.New("máy VPN không đưa chứng chỉ")
			}
			for _, a := range anchors {
				if bytes.Equal(a, raw[0]) { // chứng chỉ tự ký nằm sẵn trong « ca »
					return nil
				}
			}
			leaf, err := x509.ParseCertificate(raw[0])
			if err != nil {
				return err
			}
			mid := x509.NewCertPool()
			for _, r := range raw[1:] {
				if x, e := x509.ParseCertificate(r); e == nil {
					mid.AddCert(x)
				}
			}
			_, err = leaf.Verify(x509.VerifyOptions{Roots: pool, Intermediates: mid, KeyUsages: []x509.ExtKeyUsage{x509.ExtKeyUsageAny}})
			return err
		},
	}
	if len(c.Cert) > 0 && len(c.Key) > 0 {
		kp, err := tls.X509KeyPair(c.Cert, c.Key)
		if err != nil {
			return nil, fmt.Errorf("chứng chỉ máy khách: %w", err)
		}
		if s, ok := kp.PrivateKey.(crypto.Signer); ok && s != nil {
			t.Certificates = []tls.Certificate{kp}
		}
	}
	return t, nil
}

func ovStr(s string) []byte {
	if s == "" {
		return []byte{0, 0}
	}
	b := make([]byte, 0, len(s)+3)
	b = binary.BigEndian.AppendUint16(b, uint16(len(s)+1))
	return append(append(b, s...), 0)
}

func (o *ovConn) options() string {
	kl, _, _ := cipherOf(o.conf.Cipher)
	pr, mtu := "UDPv4", 1557
	if o.framed {
		pr, mtu = "TCPv4_CLIENT", 1559
	}
	comp := ""
	if o.conf.Comp {
		comp = ",comp-lzo"
	}
	return fmt.Sprintf("V4,dev-type tun,link-mtu %d,tun-mtu 1500,proto %s%s,cipher %s,auth %s,keysize %d,key-method 2,tls-client",
		mtu, pr, comp, o.conf.Cipher, o.conf.Auth, kl*8)
}

// negotiate: TLS + trao đổi khoá trên 1 kênh. Trả đường TLS (để hỏi PUSH) và khoá dữ liệu.
func (o *ovConn) negotiate(ctx context.Context, c *ctlChan, cipherName string) (*tls.Conn, *dataKey, error) {
	tc, err := ovTLS(o.conf)
	if err != nil {
		return nil, nil, err
	}
	t := tls.Client(c, tc)
	if dl, ok := ctx.Deadline(); ok {
		_ = t.SetDeadline(dl)
	}
	if err := t.HandshakeContext(ctx); err != nil {
		return nil, nil, fmt.Errorf("TLS: %w", err)
	}
	me := keySrc{make([]byte, 48), make([]byte, 32), make([]byte, 32)}
	for _, b := range [][]byte{me.pre, me.r1, me.r2} {
		if _, err := rand.Read(b); err != nil {
			return nil, nil, err
		}
	}
	b := []byte{0, 0, 0, 0, 2}
	b = append(append(append(b, me.pre...), me.r1...), me.r2...)
	b = append(b, ovStr(o.options())...)
	b = append(b, ovStr(o.conf.User)...)
	b = append(b, ovStr(o.conf.Pass)...)
	b = append(b, ovStr("IV_VER=2.6.8\nIV_PLAT=linux\nIV_PROTO=2\nIV_CIPHERS=AES-128-GCM:AES-256-GCM:"+o.conf.Cipher+"\n")...)
	if _, err := t.Write(b); err != nil {
		return nil, nil, fmt.Errorf("gửi khoá: %w", err)
	}
	h := make([]byte, 5+64+2)
	if _, err := io.ReadFull(t, h); err != nil {
		return nil, nil, fmt.Errorf("nhận khoá: %w", err)
	}
	if h[4] != 2 {
		return nil, nil, errors.New("máy chủ dùng kiểu khoá lạ")
	}
	sv := keySrc{nil, h[5:37], h[37:69]}
	if n := int(binary.BigEndian.Uint16(h[69:])); n > 0 { // chuỗi tuỳ chọn của máy chủ — đọc bỏ
		if n > 4096 {
			return nil, nil, errors.New("chuỗi tuỳ chọn quá dài")
		}
		if _, err := io.ReadFull(t, make([]byte, n)); err != nil {
			return nil, nil, err
		}
	}
	k, err := makeDataKey(c.key, cipherName, o.conf.Auth, me, sv, o.sid[:], o.rsid[:])
	if err != nil {
		return nil, nil, err
	}
	o.pending = pendKey{me, sv, c.key}
	return t, k, nil
}

func parsePush(s string) (Push, error) {
	p := Push{PeerID: -1, Ping: 8, Restart: 30, MTU: 1500, Raw: s}
	for _, f := range strings.Split(s, ",") {
		w := strings.Fields(f)
		if len(w) < 2 {
			continue
		}
		num := func(lo, hi, def int) int {
			n, err := strconv.Atoi(w[1])
			if err != nil || n < lo || n > hi {
				return def
			}
			return n
		}
		switch w[0] {
		case "ifconfig":
			if a, err := netip.ParseAddr(w[1]); err == nil && a.Is4() {
				p.IP = a
			}
		case "route-gateway":
			if a, err := netip.ParseAddr(w[1]); err == nil && a.Is4() {
				p.Gateway = a
			}
		case "dhcp-option":
			if len(w) > 2 && strings.EqualFold(w[1], "DNS") {
				if a, err := netip.ParseAddr(w[2]); err == nil && a.Is4() && len(p.DNS) < 4 {
					p.DNS = append(p.DNS, a)
				}
			}
		case "tun-mtu":
			p.MTU = num(576, 9000, 1500)
		case "peer-id":
			p.PeerID = num(0, 0xfffffe, -1)
		case "ping":
			p.Ping = num(1, 60, 8)
		case "ping-restart":
			p.Restart = num(5, 600, 30)
		case "cipher":
			p.Cipher = strings.ToUpper(w[1])
		}
	}
	if !p.IP.IsValid() {
		return p, errors.New("máy VPN không cấp địa chỉ")
	}
	p.Ping = ovMin(p.Ping, 10)
	p.Restart = ovMax(20, ovMin(p.Restart, 45)) // chết thì đổi máy sớm, nhưng không giật vì mạng chậm vài giây
	return p, nil
}

type pendKey struct {
	me, sv keySrc
	id     byte
}

// dialOvpn nối xong hẳn (đã có địa chỉ trong đường hầm). dial = cách mở đường ra ngoài (để bài thử thay được).
func dialOvpn(ctx context.Context, conf *OvConf, dial func(ctx context.Context, network, addr string) (net.Conn, error)) (*ovConn, error) {
	if dial == nil {
		dial = goiNgoai
	}
	nw := "udp4"
	if conf.Proto == "tcp" {
		nw = "tcp4"
	}
	raw, err := dial(ctx, nw, conf.Addr())
	if err != nil {
		return nil, fmt.Errorf("không nối được: %w", err)
	}
	if tc, ok := raw.(*net.TCPConn); ok {
		_ = tc.SetNoDelay(true)
	}
	if uc, ok := raw.(*net.UDPConn); ok {
		_ = uc.SetReadBuffer(4 << 20)
		_ = uc.SetWriteBuffer(1 << 20)
	}
	o := &ovConn{conf: conf, raw: raw, framed: conf.Proto == "tcp", chans: map[byte]*ctlChan{}, keys: map[byte]*dataKey{}, done: make(chan struct{})}
	o.push.PeerID = -1
	if _, err := rand.Read(o.sid[:]); err != nil {
		raw.Close()
		return nil, err
	}
	stop := ovSauHuy(ctx, func() { o.fail(ctx.Err()) })
	c := newCtl(o, 0)
	o.chans[0] = c
	go o.reader()
	go o.ticker()
	bad := func(e error) (*ovConn, error) {
		stop()
		if x := o.Err(); x != nil && !errors.Is(x, errClosed) {
			e = x
		}
		o.fail(e)
		return nil, e
	}
	if err := c.send(opHardClient2, nil); err != nil {
		return bad(err)
	}
	t, k, err := o.negotiate(ctx, c, conf.Cipher)
	if err != nil {
		return bad(err)
	}
	// hỏi cấu hình mạng (máy VPN Gate phải xin DHCP xong mới trả lời)
	type rep struct {
		s string
		e error
	}
	ch := make(chan rep, 1)
	go func() {
		buf := make([]byte, 8192)
		acc := ""
		for {
			n, err := t.Read(buf)
			if err != nil {
				ch <- rep{"", err}
				return
			}
			acc += string(buf[:n])
			for {
				i := strings.IndexByte(acc, 0)
				if i < 0 {
					break
				}
				msg := acc[:i]
				acc = acc[i+1:]
				if strings.HasPrefix(msg, "PUSH_REPLY") {
					ch <- rep{msg, nil}
					return
				}
				if strings.HasPrefix(msg, "AUTH_FAILED") {
					ch <- rep{"", errors.New("máy VPN từ chối đăng nhập")}
					return
				}
			}
			if len(acc) > 32<<10 {
				ch <- rep{"", errors.New("máy VPN gửi dữ liệu lạ")}
				return
			}
		}
	}()
	tk := time.NewTicker(1500 * time.Millisecond)
	defer tk.Stop()
	_, _ = t.Write([]byte("PUSH_REQUEST\x00"))
	for {
		select {
		case <-o.done:
			return bad(errClosed)
		case <-tk.C:
			_, _ = t.Write([]byte("PUSH_REQUEST\x00"))
		case r := <-ch:
			if r.e != nil {
				return bad(r.e)
			}
			p, err := parsePush(r.s)
			if err != nil {
				return bad(err)
			}
			if p.Cipher != "" && p.Cipher != conf.Cipher { // máy chủ chọn bộ mã khác (NCP) → dựng lại khoá
				if k, err = makeDataKey(0, p.Cipher, conf.Auth, o.pending.me, o.pending.sv, o.sid[:], o.rsid[:]); err != nil {
					return bad(err)
				}
			}
			_ = t.SetDeadline(time.Time{})
			now := time.Now().UnixMilli()
			o.lastRx.Store(now)
			o.lastTx.Store(now)
			o.mu.Lock()
			o.push = p
			o.keys[0] = k
			o.cur = k
			o.mu.Unlock()
			if !stop() { // vừa hết giờ đúng lúc xong
				return bad(ctx.Err())
			}
			go o.drain(t)
			return o, nil
		}
	}
}

// drain giữ kênh TLS cũ đọc tiếp (máy chủ có thể gửi RESTART / EXIT).
func (o *ovConn) drain(t *tls.Conn) {
	b := make([]byte, 2048)
	for {
		n, err := t.Read(b)
		if err != nil {
			return
		}
		if s := string(b[:n]); strings.HasPrefix(s, "RESTART") || strings.HasPrefix(s, "EXIT") || strings.HasPrefix(s, "HALT") {
			o.fail(errors.New("máy VPN báo dừng"))
			return
		}
	}
}

// rekey: đổi khoá giữa chừng trên kênh c. mine=true khi mình là bên đòi.
func (o *ovConn) rekey(c *ctlChan, mine bool) {
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Second)
	defer cancel()
	if err := c.send(opSoftReset, nil); err != nil {
		return
	}
	cn := o.push.Cipher
	if cn == "" {
		cn = o.conf.Cipher
	}
	t, k, err := o.negotiate(ctx, c, cn)
	if err != nil { // khoá cũ còn dùng được tới khi máy chủ bỏ → lúc đó đường tự báo chết
		c.close()
		o.mu.Lock()
		if o.chans[c.key] == c {
			delete(o.chans, c.key)
		}
		o.mu.Unlock()
		return
	}
	_ = t.SetDeadline(time.Time{})
	o.mu.Lock()
	old := o.cur
	o.keys[k.id] = k
	o.mu.Unlock()
	time.Sleep(2 * time.Second) // máy chủ dựng xong khoá mới rồi mình mới gửi bằng khoá mới
	o.mu.Lock()
	o.cur = k
	o.mu.Unlock()
	go o.drain(t)
	time.AfterFunc(60*time.Second, func() {
		if old == nil || old.id == k.id {
			return
		}
		o.mu.Lock()
		if o.keys[old.id] == old {
			delete(o.keys, old.id)
		}
		oc := o.chans[old.id]
		delete(o.chans, old.id)
		o.mu.Unlock()
		if oc != nil {
			oc.close()
		}
	})
	_ = mine
}

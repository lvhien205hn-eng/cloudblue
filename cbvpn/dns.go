// dns.go — bộ phân giải DNS cho chế độ card mạng (tun): lọc AAAA/HTTPS/SVCB, tên đi thẳng qua DNS card vật lý, còn lại DNS TCP tái dùng kết nối qua đường VPN + đệm TTL.
// 02/01r5 · #173
package main

import (
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"strings"
	"sync"
	"time"

	"golang.org/x/net/dns/dnsmessage"
)

const (
	dnsTypeSVCB  = dnsmessage.Type(64)
	dnsTypeHTTPS = dnsmessage.Type(65)

	dnsMaxDem       = 2000
	dnsMinTTL       = 30 * time.Second
	dnsMaxTTL       = 3600 * time.Second
	dnsHanVatLy     = 2 * time.Second
	dnsHanTCP       = 5 * time.Second
	dnsMaxGoiTCP    = 65535
	dnsHanImTCPServ = 15 * time.Second
)

type dnsKhoa struct {
	ten  string
	loai dnsmessage.Type
}

type dnsMuc struct {
	goi []byte
	han time.Time
	luc time.Time
}

type boDNS struct {
	thang        []string
	mayTCP       []string
	dialTCP      func(ctx context.Context, host string, port uint16) (net.Conn, error)
	layDNSVatLy  func() []string
	dialUDPVatLy func(ctx context.Context, addr string) (net.Conn, error)
	log          func(string, ...any)
	bayGio       func() time.Time

	muDem sync.Mutex
	dem   map[dnsKhoa]dnsMuc

	pool *dnsTCPPool
}

func boDNSMoi(
	thang []string,
	dialTCP func(ctx context.Context, host string, port uint16) (net.Conn, error),
	layDNSVatLy func() []string,
	dialUDPVatLy func(ctx context.Context, addr string) (net.Conn, error),
	logFn func(string, ...any),
) *boDNS {
	if logFn == nil {
		logFn = func(string, ...any) {}
	}
	dsThang := make([]string, 0, len(thang))
	for _, s := range thang {
		s = strings.Trim(strings.ToLower(strings.TrimSpace(s)), ".")
		if s != "" {
			dsThang = append(dsThang, s)
		}
	}
	d := &boDNS{
		thang:        dsThang,
		mayTCP:       []string{"1.1.1.1", "8.8.8.8"},
		dialTCP:      dialTCP,
		layDNSVatLy:  layDNSVatLy,
		dialUDPVatLy: dialUDPVatLy,
		log:          logFn,
		bayGio:       time.Now,
		dem:          make(map[dnsKhoa]dnsMuc),
	}
	d.pool = &dnsTCPPool{
		dial:  dialTCP,
		conns: map[string]*dnsTCPConn{},
	}
	return d
}

// XoaDem xoá sạch bộ nhớ đệm DNS và đóng các kết nối DNS TCP cũ (gọi khi đổi IP / nước).
func (d *boDNS) XoaDem() {
	d.muDem.Lock()
	d.dem = make(map[dnsKhoa]dnsMuc)
	d.muDem.Unlock()
	if d.pool != nil {
		d.pool.CloseAll()
	}
}

func (d *boDNS) Close() {
	if d.pool != nil {
		d.pool.CloseAll()
	}
}

func (d *boDNS) coDiThang(ten string) bool {
	if !strings.Contains(ten, ".") { // tên máy trong mạng nhà
		return true
	}
	for _, duoi := range []string{".local", ".lan", ".home", ".internal", ".home.arpa"} {
		if strings.HasSuffix(ten, duoi) {
			return true
		}
	}
	for _, m := range d.thang {
		if ten == m || strings.HasSuffix(ten, "."+m) {
			return true
		}
	}
	return false
}

// XuLy xử lý 1 gói hỏi DNS dạng dây (wire format) và trả về gói trả lời.
// Mọi gói lỗi / tên không hợp lệ đều được chặn và recover để không làm chết tiến trình.
func (d *boDNS) XuLy(ctx context.Context, req []byte) (resp []byte) {
	defer func() {
		if r := recover(); r != nil {
			d.log("dns: recover gói lỗi: %v", r)
			resp = nil
		}
	}()

	if len(req) < 12 {
		return nil
	}
	var p dnsmessage.Parser
	h, err := p.Start(req)
	if err != nil {
		return dnsTraLoiLoi(binary.BigEndian.Uint16(req[:2]), nil, dnsmessage.RCodeFormatError, false)
	}
	if h.Response {
		return nil
	}
	q, err := p.Question()
	if err != nil {
		return dnsTraLoiLoi(h.ID, nil, dnsmessage.RCodeFormatError, h.RecursionDesired)
	}
	// Chỉ nhận đúng 1 câu hỏi mỗi gói.
	if _, err2 := p.Question(); err2 == nil {
		return dnsTraLoiLoi(h.ID, &q, dnsmessage.RCodeFormatError, h.RecursionDesired)
	} else if !errors.Is(err2, dnsmessage.ErrSectionDone) {
		return dnsTraLoiLoi(h.ID, &q, dnsmessage.RCodeFormatError, h.RecursionDesired)
	}

	ten := strings.Trim(strings.ToLower(q.Name.String()), ".")
	if ten == "" || len(ten) > 253 {
		return dnsTraLoiLoi(h.ID, &q, dnsmessage.RCodeFormatError, h.RecursionDesired)
	}

	// Chặn AAAA, HTTPS (65) và SVCB (64) bằng NOERROR rỗng để tránh lộ IPv6 và bỏ HTTPS/QUIC RR.
	if q.Type == dnsmessage.TypeAAAA || q.Type == dnsTypeHTTPS || q.Type == dnsTypeSVCB {
		return dnsTraLoiRong(h.ID, q, dnsmessage.RCodeSuccess, h.RecursionDesired)
	}

	khoa := dnsKhoa{ten: ten, loai: q.Type}
	if cached := d.layDem(khoa, req); cached != nil {
		return cached
	}

	var kq []byte
	if d.coDiThang(ten) {
		kq, err = d.hoiVatLy(ctx, req)
	} else {
		kq, err = d.hoiQuaVPN(ctx, req)
	}
	if err != nil || len(kq) < 12 {
		return dnsTraLoiLoi(h.ID, &q, dnsmessage.RCodeServerFailure, h.RecursionDesired)
	}

	d.luuDem(khoa, kq)
	return dnsGanID(kq, req)
}

// PhucVuTCP phục vụ DNS qua TCP (RFC 1035: 2 byte độ dài big-endian + gói DNS).
func (d *boDNS) PhucVuTCP(ctx context.Context, c net.Conn) {
	defer c.Close()
	var lenBuf [2]byte
	for {
		_ = c.SetReadDeadline(time.Now().Add(dnsHanImTCPServ))
		if _, err := io.ReadFull(c, lenBuf[:]); err != nil {
			return
		}
		n := int(binary.BigEndian.Uint16(lenBuf[:]))
		if n < 12 || n > dnsMaxGoiTCP {
			return
		}
		req := make([]byte, n)
		if _, err := io.ReadFull(c, req); err != nil {
			return
		}
		resp := d.XuLy(ctx, req)
		if len(resp) == 0 || len(resp) > dnsMaxGoiTCP {
			return
		}
		out := make([]byte, 2+len(resp))
		binary.BigEndian.PutUint16(out[:2], uint16(len(resp)))
		copy(out[2:], resp)
		_ = c.SetWriteDeadline(time.Now().Add(dnsHanImTCPServ))
		if _, err := c.Write(out); err != nil {
			return
		}
	}
}

func (d *boDNS) hoiVatLy(ctx context.Context, req []byte) ([]byte, error) {
	if d.dialUDPVatLy == nil {
		return nil, errors.New("chưa có hàm hỏi DNS vật lý")
	}
	var ds []string
	if d.layDNSVatLy != nil {
		ds = d.layDNSVatLy()
	}
	if len(ds) == 0 {
		ds = []string{"1.1.1.1", "8.8.8.8"}
	}
	if len(ds) > 2 {
		ds = ds[:2]
	}

	var loiCuoi error
	wantID := binary.BigEndian.Uint16(req[:2])
	for _, sv := range ds {
		addr := sv
		if _, _, err := net.SplitHostPort(addr); err != nil {
			addr = net.JoinHostPort(sv, "53")
		}
		cctx, cancel := context.WithTimeout(ctx, dnsHanVatLy)
		conn, err := d.dialUDPVatLy(cctx, addr)
		if err != nil {
			cancel()
			loiCuoi = err
			continue
		}
		dl := time.Now().Add(dnsHanVatLy)
		if d2, ok := cctx.Deadline(); ok && d2.Before(dl) {
			dl = d2
		}
		_ = conn.SetDeadline(dl)
		if _, err := conn.Write(req); err != nil {
			_ = conn.Close()
			cancel()
			loiCuoi = err
			continue
		}
		buf := make([]byte, 4096)
		n, err := conn.Read(buf)
		_ = conn.Close()
		cancel()
		if err != nil {
			loiCuoi = err
			continue
		}
		if n < 12 || binary.BigEndian.Uint16(buf[:2]) != wantID {
			loiCuoi = errors.New("gói DNS vật lý không khớp ID")
			continue
		}
		return append([]byte(nil), buf[:n]...), nil
	}
	if loiCuoi == nil {
		loiCuoi = errors.New("không có máy DNS vật lý")
	}
	return nil, loiCuoi
}

func (d *boDNS) hoiQuaVPN(ctx context.Context, req []byte) ([]byte, error) {
	if d.pool == nil || d.dialTCP == nil {
		return nil, errors.New("chưa có đường DNS TCP")
	}
	tctx, cancel := context.WithTimeout(ctx, dnsHanTCP)
	defer cancel()

	var loiCuoi error
	for _, sv := range d.mayTCP {
		resp, err := d.pool.hoi(tctx, sv, req)
		if err == nil && len(resp) >= 12 {
			return resp, nil
		}
		loiCuoi = err
		if tctx.Err() != nil {
			break
		}
	}
	if loiCuoi == nil {
		loiCuoi = errors.New("hỏi DNS qua VPN thất bại")
	}
	return nil, loiCuoi
}

func (d *boDNS) layDem(k dnsKhoa, req []byte) []byte {
	now := d.bayGio()
	d.muDem.Lock()
	m, ok := d.dem[k]
	if ok && now.After(m.han) {
		delete(d.dem, k)
		ok = false
	}
	d.muDem.Unlock()
	if !ok {
		return nil
	}
	return dnsGanID(m.goi, req)
}

func (d *boDNS) luuDem(k dnsKhoa, resp []byte) {
	ttl, ok := dnsDocTTL(resp)
	if !ok {
		return
	}
	if ttl < dnsMinTTL {
		ttl = dnsMinTTL
	}
	if ttl > dnsMaxTTL {
		ttl = dnsMaxTTL
	}
	now := d.bayGio()
	cp := append([]byte(nil), resp...)

	d.muDem.Lock()
	defer d.muDem.Unlock()
	if _, daCo := d.dem[k]; !daCo && len(d.dem) >= dnsMaxDem {
		// Xoá các mục hết hạn trước.
		for kk, mm := range d.dem {
			if now.After(mm.han) {
				delete(d.dem, kk)
			}
		}
		// Vẫn đầy → bỏ mục cũ nhất.
		for len(d.dem) >= dnsMaxDem {
			var cuNhat dnsKhoa
			var lucCu time.Time
			co := false
			for kk, mm := range d.dem {
				if !co || mm.luc.Before(lucCu) {
					cuNhat = kk
					lucCu = mm.luc
					co = true
				}
			}
			if !co {
				break
			}
			delete(d.dem, cuNhat)
		}
	}
	d.dem[k] = dnsMuc{
		goi: cp,
		han: now.Add(ttl),
		luc: now,
	}
}

// dnsDocTTL đọc RCode và TTL nhỏ nhất trong phần Answer của gói trả lời DNS.
// Chỉ đệm khi RCode == NOERROR.
func dnsDocTTL(resp []byte) (time.Duration, bool) {
	var p dnsmessage.Parser
	h, err := p.Start(resp)
	if err != nil || !h.Response || h.RCode != dnsmessage.RCodeSuccess {
		return 0, false
	}
	if err := p.SkipAllQuestions(); err != nil {
		return 0, false
	}
	var minTTL uint32
	coAns := false
	for {
		ah, err := p.AnswerHeader()
		if errors.Is(err, dnsmessage.ErrSectionDone) {
			break
		}
		if err != nil {
			return 0, false
		}
		if !coAns || ah.TTL < minTTL {
			minTTL = ah.TTL
			coAns = true
		}
		if err := p.SkipAnswer(); err != nil {
			return 0, false
		}
	}
	if !coAns {
		return dnsMinTTL, true
	}
	return time.Duration(minTTL) * time.Second, true
}

// dnsGanID sao chép gói trả lời và đặt lại ID (và chữ hoa/thường phần QNAME nếu cùng độ dài) theo gói hỏi.
func dnsGanID(resp, req []byte) []byte {
	out := append([]byte(nil), resp...)
	if len(out) >= 2 && len(req) >= 2 {
		out[0] = req[0]
		out[1] = req[1]
	}
	// Giữ nguyên QNAME của gói hỏi (hỗ trợ 0x20 case randomization nếu client dùng).
	if len(out) > 12 && len(req) > 12 {
		l1 := dnsDoDaiQName(req[12:])
		l2 := dnsDoDaiQName(out[12:])
		if l1 > 0 && l1 == l2 {
			copy(out[12:12+l1], req[12:12+l1])
		}
	}
	return out
}

func dnsDoDaiQName(b []byte) int {
	i := 0
	for i < len(b) {
		n := int(b[i])
		if n == 0 {
			return i + 1
		}
		if n&0xc0 != 0 {
			return -1
		}
		i += 1 + n
		if i > len(b) {
			return -1
		}
	}
	return -1
}

func dnsTraLoiRong(id uint16, q dnsmessage.Question, rcode dnsmessage.RCode, rd bool) []byte {
	b := dnsmessage.NewBuilder(nil, dnsmessage.Header{
		ID:                 id,
		Response:           true,
		RecursionDesired:   rd,
		RecursionAvailable: true,
		RCode:              rcode,
	})
	_ = b.StartQuestions()
	_ = b.Question(q)
	out, err := b.Finish()
	if err != nil {
		return dnsTraLoiLoi(id, nil, rcode, rd)
	}
	return out
}

func dnsTraLoiLoi(id uint16, q *dnsmessage.Question, rcode dnsmessage.RCode, rd bool) []byte {
	if q != nil {
		return dnsTraLoiRong(id, *q, rcode, rd)
	}
	b := dnsmessage.NewBuilder(nil, dnsmessage.Header{
		ID:                 id,
		Response:           true,
		RecursionDesired:   rd,
		RecursionAvailable: true,
		RCode:              rcode,
	})
	out, err := b.Finish()
	if err != nil {
		return nil
	}
	return out
}

// dnsTCPPool giữ 1 kết nối TCP tái dùng cho mỗi máy chủ DNS (1.1.1.1, 8.8.8.8).
type dnsTCPPool struct {
	dial  func(ctx context.Context, host string, port uint16) (net.Conn, error)
	mu    sync.Mutex
	conns map[string]*dnsTCPConn
}

func (p *dnsTCPPool) hoi(ctx context.Context, host string, req []byte) ([]byte, error) {
	// Thử kết nối đang có; nếu hỏng thì mở mới đúng 1 lần rồi báo lỗi.
	for lan := 0; lan < 2; lan++ {
		c, laMoi, err := p.layHoacMo(ctx, host)
		if err != nil {
			return nil, err
		}
		resp, err := c.hoi(ctx, req)
		if err == nil {
			return resp, nil
		}
		p.boNeuTrung(host, c)
		c.Close()
		if laMoi || ctx.Err() != nil {
			// Đã là kết nối vừa mở mới mà vẫn hỏng → không lặp thêm.
			return nil, err
		}
	}
	return nil, errors.New("không nhận được trả lời DNS TCP")
}

func (p *dnsTCPPool) layHoacMo(ctx context.Context, host string) (*dnsTCPConn, bool, error) {
	p.mu.Lock()
	c := p.conns[host]
	p.mu.Unlock()
	if c != nil && !c.daDong() {
		return c, false, nil
	}
	raw, err := p.dial(ctx, host, 53)
	if err != nil {
		return nil, true, err
	}
	cauHinhTCP(raw)
	nc := dnsTCPConnMoi(raw)
	p.mu.Lock()
	cu := p.conns[host]
	if cu != nil && !cu.daDong() {
		p.mu.Unlock()
		nc.Close()
		return cu, false, nil
	}
	p.conns[host] = nc
	p.mu.Unlock()
	return nc, true, nil
}

func (p *dnsTCPPool) boNeuTrung(host string, c *dnsTCPConn) {
	p.mu.Lock()
	if p.conns[host] == c {
		delete(p.conns, host)
	}
	p.mu.Unlock()
}

func (p *dnsTCPPool) CloseAll() {
	p.mu.Lock()
	ds := make([]*dnsTCPConn, 0, len(p.conns))
	for k, c := range p.conns {
		delete(p.conns, k)
		ds = append(ds, c)
	}
	p.mu.Unlock()
	for _, c := range ds {
		c.Close()
	}
}

// dnsTCPConn cho phép nhiều câu hỏi dùng chung 1 kết nối TCP, khớp theo ID tự sinh.
type dnsTCPConn struct {
	raw  net.Conn
	wmu  sync.Mutex
	mu   sync.Mutex
	next uint16
	cho  map[uint16]chan []byte
	done chan struct{}
	once sync.Once
	loi  error
}

func dnsTCPConnMoi(raw net.Conn) *dnsTCPConn {
	c := &dnsTCPConn{
		raw:  raw,
		next: uint16(time.Now().UnixNano() & 0xffff),
		cho:  make(map[uint16]chan []byte),
		done: make(chan struct{}),
	}
	go c.vongDoc()
	return c
}

func (c *dnsTCPConn) daDong() bool {
	select {
	case <-c.done:
		return true
	default:
		return false
	}
}

func (c *dnsTCPConn) Close() {
	c.dongVoi(errors.New("kết nối DNS đã đóng"))
}

func (c *dnsTCPConn) dongVoi(err error) {
	c.once.Do(func() {
		c.mu.Lock()
		c.loi = err
		c.mu.Unlock()
		close(c.done)
		_ = c.raw.Close()
	})
}

func (c *dnsTCPConn) vongDoc() {
	var lenBuf [2]byte
	for {
		_ = c.raw.SetReadDeadline(time.Now().Add(90 * time.Second))
		if _, err := io.ReadFull(c.raw, lenBuf[:]); err != nil {
			c.dongVoi(err)
			return
		}
		n := int(binary.BigEndian.Uint16(lenBuf[:]))
		if n < 2 || n > dnsMaxGoiTCP {
			c.dongVoi(errors.New("độ dài gói DNS TCP không hợp lệ"))
			return
		}
		buf := make([]byte, n)
		if _, err := io.ReadFull(c.raw, buf); err != nil {
			c.dongVoi(err)
			return
		}
		id := binary.BigEndian.Uint16(buf[:2])
		c.mu.Lock()
		ch, ok := c.cho[id]
		if ok {
			delete(c.cho, id)
		}
		c.mu.Unlock()
		if ok {
			ch <- buf
		}
	}
}

func (c *dnsTCPConn) hoi(ctx context.Context, req []byte) ([]byte, error) {
	if len(req) < 12 || len(req) > dnsMaxGoiTCP {
		return nil, errors.New("gói DNS không hợp lệ")
	}
	ch := make(chan []byte, 1)

	c.mu.Lock()
	select {
	case <-c.done:
		err := c.loi
		c.mu.Unlock()
		if err == nil {
			err = errors.New("kết nối DNS đã đóng")
		}
		return nil, err
	default:
	}
	var id uint16
	timThay := false
	for i := 0; i < 65536; i++ {
		c.next++
		if c.next == 0 {
			c.next = 1
		}
		if _, dung := c.cho[c.next]; !dung {
			id = c.next
			c.cho[id] = ch
			timThay = true
			break
		}
	}
	c.mu.Unlock()
	if !timThay {
		return nil, errors.New("hết mã ID DNS")
	}

	khung := make([]byte, 2+len(req))
	binary.BigEndian.PutUint16(khung[:2], uint16(len(req)))
	copy(khung[2:], req)
	binary.BigEndian.PutUint16(khung[2:4], id)

	c.wmu.Lock()
	dl := time.Now().Add(dnsHanTCP)
	if d2, ok := ctx.Deadline(); ok && d2.Before(dl) {
		dl = d2
	}
	_ = c.raw.SetWriteDeadline(dl)
	_, werr := c.raw.Write(khung)
	c.wmu.Unlock()
	if werr != nil {
		c.mu.Lock()
		delete(c.cho, id)
		c.mu.Unlock()
		c.dongVoi(werr)
		return nil, werr
	}

	select {
	case resp := <-ch:
		return dnsGanID(resp, req), nil
	case <-c.done:
		c.mu.Lock()
		delete(c.cho, id)
		err := c.loi
		c.mu.Unlock()
		if err == nil {
			err = errors.New("kết nối DNS bị ngắt")
		}
		return nil, err
	case <-ctx.Done():
		c.mu.Lock()
		delete(c.cho, id)
		c.mu.Unlock()
		return nil, ctx.Err()
	}
}

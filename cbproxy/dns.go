// dns.go — máy hỏi tên miền (DNS) cục bộ cho cbproxy (02.01a), chỉ dùng thư viện chuẩn Go.
// Nghe UDP + TCP trên 127.0.0.1:(Local+1..Local+9), ưu tiên DNS-over-TCP qua proxy (1.1.1.1 / 8.8.8.8),
// phụ trợ UDP đi thẳng có lọc địa chỉ giả của nhà mạng, có bộ nhớ đệm TTL và gộp câu trùng.
package main

import (
	"context"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"net"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const (
	dnsTypeA     uint16 = 1
	dnsTypeAAAA  uint16 = 28
	dnsTypeSVCB  uint16 = 64
	dnsTypeHTTPS uint16 = 65
	dnsClassIN   uint16 = 1

	dnsRcodeOK       byte = 0
	dnsRcodeFormErr  byte = 1
	dnsRcodeServFail byte = 2
	dnsRcodeNXDomain byte = 3

	dnsUDPMax         = 1232
	dnsTCPMax         = 65535
	dnsMaxInflight    = 128
	dnsMaxPriInflight = 64
	dnsDefCacheMax    = 1000
	dnsMinTTL         = 30 * time.Second
	dnsMaxTTL         = 3600 * time.Second
	dnsDirectMaxTTL   = 60 * time.Second
	dnsDefPrimaryTO   = 4 * time.Second
	dnsDefSecondTO    = 2 * time.Second
	dnsDefTotalTO     = 5 * time.Second
	dnsDefHedgeDelay  = 600 * time.Millisecond
	dnsDefPoolIdle    = 20 * time.Second
	dnsDefPoolMax     = 4
	dnsDefTCPReadTO   = 15 * time.Second
)

var (
	errDNSBad   = errors.New("gói DNS hỏng")
	errDNSDirty = errors.New("câu trả lời DNS bẩn")
	dnsProbeIP  = [4]byte{198, 18, 0, 77}
)

type dnsKey struct {
	name   string
	qtype  uint16
	qclass uint16
}

type dnsCacheItem struct {
	resp []byte
	exp  time.Time
	at   time.Time
}

type dnsFlight struct {
	done chan struct{}
	resp []byte
	ok   bool
}

type dnsQuery struct {
	id      uint16
	rd      bool
	name    string // giữ nguyên chữ hoa/thường
	lower   string // tên thường (khoá đệm)
	rawName []byte // wire QNAME chưa nén, giữ nguyên chữ hoa/thường
	qtype   uint16
	qclass  uint16
}

type dnsRespInfo struct {
	valid    bool
	rcode    byte
	tc       bool
	minTTL   uint32
	hasAns   bool
	aCount   int
	hasBadIP bool
}

type dnsIdleConn struct {
	host string
	conn net.Conn
	idle time.Time
}

type dnsSrv struct {
	dialPrimary   func(ctx context.Context, host string, port int) (net.Conn, error)
	dialSecondary func(ctx context.Context, addr string) (net.Conn, error)
	isDirect      func() bool
	logf          func(string, ...interface{})
	now           func() time.Time

	primaryServers   []string
	secondaryServers []string
	primaryTimeout   time.Duration
	secondaryTimeout time.Duration
	totalTimeout     time.Duration
	hedgeDelay       time.Duration
	poolIdleMax      time.Duration
	poolMax          int
	maxCache         int
	tcpReadTimeout   time.Duration

	q   atomic.Int64
	ban atomic.Int64

	sem    chan struct{}
	priSem chan struct{}

	cacheMu sync.Mutex
	cache   map[dnsKey]dnsCacheItem

	flightMu sync.Mutex
	flights  map[dnsKey]*dnsFlight

	poolMu sync.Mutex
	pool   []dnsIdleConn

	probeMu   sync.Mutex
	probeSeen map[string]time.Time

	port   int
	udp    *net.UDPConn
	tcp    *net.TCPListener
	closed atomic.Bool
}

func newDNS(
	dialPrimary func(ctx context.Context, host string, port int) (net.Conn, error),
	dialSecondary func(ctx context.Context, addr string) (net.Conn, error),
	isDirect func() bool,
	logf func(string, ...interface{}),
) *dnsSrv {
	if logf == nil {
		logf = func(string, ...interface{}) {}
	}
	if isDirect == nil {
		isDirect = func() bool { return false }
	}
	return &dnsSrv{
		dialPrimary:      dialPrimary,
		dialSecondary:    dialSecondary,
		isDirect:         isDirect,
		logf:             logf,
		now:              time.Now,
		primaryServers:   []string{"1.1.1.1", "8.8.8.8"},
		secondaryServers: []string{"8.8.8.8", "1.1.1.1"},
		primaryTimeout:   dnsDefPrimaryTO,
		secondaryTimeout: dnsDefSecondTO,
		totalTimeout:     dnsDefTotalTO,
		hedgeDelay:       dnsDefHedgeDelay,
		poolIdleMax:      dnsDefPoolIdle,
		poolMax:          dnsDefPoolMax,
		maxCache:         dnsDefCacheMax,
		tcpReadTimeout:   dnsDefTCPReadTO,
		sem:              make(chan struct{}, dnsMaxInflight),
		priSem:           make(chan struct{}, dnsMaxPriInflight),
		cache:            make(map[dnsKey]dnsCacheItem),
		flights:          make(map[dnsKey]*dnsFlight),
		probeSeen:        make(map[string]time.Time),
	}
}

// listen mở cùng 1 cổng UDP và TCP trên 127.0.0.1 trong khoảng [base+1 .. base+9].
func (d *dnsSrv) listen(base int) (int, error) {
	var lastErr error
	for p := base + 1; p <= base+9; p++ {
		if p > 65535 {
			break
		}
		udpAddr := &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: p}
		uc, err := net.ListenUDP("udp4", udpAddr)
		if err != nil {
			lastErr = err
			continue
		}
		tcpAddr := &net.TCPAddr{IP: net.IPv4(127, 0, 0, 1), Port: p}
		tl, err := net.ListenTCP("tcp4", tcpAddr)
		if err != nil {
			uc.Close()
			lastErr = err
			continue
		}
		d.port = p
		d.udp = uc
		d.tcp = tl
		go d.serveUDP()
		go d.serveTCP()
		return p, nil
	}
	if lastErr == nil {
		lastErr = errors.New("không còn cổng DNS hợp lệ")
	}
	return 0, lastErr
}

func (d *dnsSrv) Close() {
	if !d.closed.CompareAndSwap(false, true) {
		return
	}
	if d.udp != nil {
		d.udp.Close()
	}
	if d.tcp != nil {
		d.tcp.Close()
	}
	d.closePool()
}

func (d *dnsSrv) serveUDP() {
	buf := make([]byte, 4096)
	for {
		n, addr, err := d.udp.ReadFromUDP(buf)
		if err != nil {
			if d.closed.Load() {
				return
			}
			time.Sleep(10 * time.Millisecond)
			continue
		}
		pkt := append([]byte(nil), buf[:n]...)
		select {
		case d.sem <- struct{}{}:
			go func() {
				defer func() { <-d.sem }()
				resp := d.handlePacket(context.Background(), pkt, true)
				if len(resp) > 0 {
					_, _ = d.udp.WriteToUDP(resp, addr)
				}
			}()
		default:
			// Quá 128 câu đang xử lý → bỏ gói để không làm nghẽn vòng đọc
		}
	}
}

func (d *dnsSrv) serveTCP() {
	for {
		c, err := d.tcp.Accept()
		if err != nil {
			if d.closed.Load() {
				return
			}
			time.Sleep(20 * time.Millisecond)
			continue
		}
		go d.handleTCPConn(c)
	}
}

// handleTCPConn phục vụ nhiều câu hỏi DNS trên 1 kết nối TCP (2 byte độ dài big-endian), hạn đọc 15 giây.
func (d *dnsSrv) handleTCPConn(c net.Conn) {
	defer c.Close()
	var lb [2]byte
	for {
		_ = c.SetReadDeadline(time.Now().Add(d.tcpReadTimeout))
		if _, err := io.ReadFull(c, lb[:]); err != nil {
			return
		}
		n := int(binary.BigEndian.Uint16(lb[:]))
		if n < 12 || n > dnsTCPMax {
			return
		}
		req := make([]byte, n)
		_ = c.SetReadDeadline(time.Now().Add(d.tcpReadTimeout))
		if _, err := io.ReadFull(c, req); err != nil {
			return
		}
		var resp []byte
		select {
		case d.sem <- struct{}{}:
			resp = d.handlePacket(context.Background(), req, false)
			<-d.sem
		default:
			if q, formErr := dnsParseQuery(req); q != nil {
				resp = dnsBuildEmpty(q, dnsRcodeServFail, false)
			} else if formErr {
				resp = dnsBuildHeaderOnly(binary.BigEndian.Uint16(req[:2]), (req[2]&1) != 0, dnsRcodeServFail)
			}
		}
		if len(resp) == 0 || len(resp) > dnsTCPMax {
			continue
		}
		out := make([]byte, 2+len(resp))
		binary.BigEndian.PutUint16(out[:2], uint16(len(resp)))
		copy(out[2:], resp)
		_ = c.SetWriteDeadline(time.Now().Add(d.tcpReadTimeout))
		if _, err := c.Write(out); err != nil {
			return
		}
	}
}

// handlePacket xử lý 1 gói hỏi DNS; isUDP=true sẽ cắt gói dài hơn 1232 byte (đặt cờ TC).
func (d *dnsSrv) handlePacket(ctx context.Context, req []byte, isUDP bool) (resp []byte) {
	defer func() {
		if r := recover(); r != nil {
			d.logf("dns: recover gói lỗi: %v", r)
			resp = nil
		}
	}()

	q, formErr := dnsParseQuery(req)
	if q == nil {
		if formErr && len(req) >= 12 {
			return dnsBuildHeaderOnly(binary.BigEndian.Uint16(req[:2]), (req[2]&1) != 0, dnsRcodeFormErr)
		}
		return nil
	}
	d.q.Add(1)

	// Tên thử tự kiểm của chính cbproxy: <ngẫu nhiên>.cbdns.test
	if strings.HasSuffix(q.lower, ".cbdns.test") {
		d.markProbe(q.lower)
		if q.qtype == dnsTypeA {
			return dnsBuildA(q, dnsProbeIP, 5)
		}
		return dnsBuildEmpty(q, dnsRcodeOK, false)
	}

	// AAAA (28), SVCB (64), HTTPS (65) → NOERROR rỗng ngay
	if q.qtype == dnsTypeAAAA || q.qtype == dnsTypeSVCB || q.qtype == dnsTypeHTTPS {
		return dnsBuildEmpty(q, dnsRcodeOK, false)
	}

	// Tên nội bộ (không có dấu chấm hoặc đuôi mạng nhà) → NXDOMAIN ngay
	if isLocalDNSName(q.lower) {
		return dnsBuildEmpty(q, dnsRcodeNXDomain, false)
	}

	key := dnsKey{name: q.lower, qtype: q.qtype, qclass: q.qclass}
	if cached := d.cacheGet(key); cached != nil {
		out := dnsPatchResp(cached, q.id, q.rd, q.rawName)
		if isUDP {
			return dnsTruncateUDP(out, q)
		}
		return out
	}

	// Gộp nhiều câu hỏi giống nhau đang chạy cùng lúc
	raw, ok := d.resolveDedup(ctx, key, q)
	if !ok || len(raw) < 12 {
		return dnsBuildEmpty(q, dnsRcodeServFail, false)
	}
	out := dnsPatchResp(raw, q.id, q.rd, q.rawName)
	if isUDP {
		return dnsTruncateUDP(out, q)
	}
	return out
}

func (d *dnsSrv) markProbe(name string) {
	now := d.now()
	d.probeMu.Lock()
	for k, t := range d.probeSeen {
		if now.Sub(t) > 10*time.Minute {
			delete(d.probeSeen, k)
		}
	}
	if len(d.probeSeen) >= 64 {
		d.probeSeen = make(map[string]time.Time)
	}
	d.probeSeen[name] = now
	d.probeMu.Unlock()
}

func (d *dnsSrv) seenProbe(name string) bool {
	d.probeMu.Lock()
	_, ok := d.probeSeen[strings.ToLower(name)]
	d.probeMu.Unlock()
	return ok
}

func isLocalDNSName(lower string) bool {
	if lower == "" || !strings.Contains(lower, ".") {
		return true
	}
	if lower == "home.arpa" {
		return true
	}
	for _, suf := range []string{".local", ".lan", ".home", ".internal", ".home.arpa"} {
		if strings.HasSuffix(lower, suf) {
			return true
		}
	}
	return false
}

// resolveDedup đảm bảo nhiều câu hỏi trùng (tên thường, loại) cùng lúc chỉ hỏi ra ngoài 1 lần.
func (d *dnsSrv) resolveDedup(ctx context.Context, key dnsKey, q *dnsQuery) ([]byte, bool) {
	d.flightMu.Lock()
	if f, ok := d.flights[key]; ok {
		d.flightMu.Unlock()
		select {
		case <-f.done:
			return f.resp, f.ok
		case <-ctx.Done():
			return nil, false
		}
	}
	f := &dnsFlight{done: make(chan struct{})}
	d.flights[key] = f
	d.flightMu.Unlock()

	defer func() {
		d.flightMu.Lock()
		delete(d.flights, key)
		d.flightMu.Unlock()
		close(f.done)
	}()

	// Kiểm lại đệm phòng trường hợp câu trước vừa ghi xong
	if cached := d.cacheGet(key); cached != nil {
		f.resp, f.ok = cached, true
		return cached, true
	}

	resp, ok := d.resolveUpstream(ctx, key, q)
	if !ok {
		return nil, false
	}
	f.resp, f.ok = resp, true
	return resp, true
}

// resolveUpstream phối hợp đường chính (TCP qua proxy) và đường phụ (UDP đi thẳng có lọc bẩn).
// Khi đường phụ thắng trước, đường chính KHÔNG bị huỷ mà tiếp tục chạy nền với hạn riêng (4 giây)
// để cập nhật đệm (TTL đầy đủ, đè câu đường phụ) và giữ kết nối ấm trong hồ.
func (d *dnsSrv) resolveUpstream(ctx context.Context, key dnsKey, q *dnsQuery) ([]byte, bool) {
	totalCtx, totalCancel := context.WithTimeout(ctx, d.totalTimeout)
	defer totalCancel()

	// Chế độ đi thẳng → chỉ dùng đường phụ
	if d.isDirect() {
		resp, info, poisoned, err := d.querySecondary(totalCtx, q)
		if poisoned {
			d.ban.Add(1)
		}
		if err == nil && len(resp) >= 12 {
			d.cachePut(key, resp, info, true)
			return resp, true
		}
		return nil, false
	}

	// Giới hạn tối đa 64 đường chính chạy cùng lúc; quá thì câu này chỉ dùng đường phụ
	priStarted := false
	select {
	case d.priSem <- struct{}{}:
		priStarted = true
	default:
	}
	if !priStarted {
		sctx, scancel := context.WithTimeout(totalCtx, d.secondaryTimeout)
		defer scancel()
		resp, info, poisoned, err := d.querySecondary(sctx, q)
		if poisoned {
			d.ban.Add(1)
		}
		if err == nil && len(resp) >= 12 {
			d.cachePut(key, resp, info, true)
			return resp, true
		}
		return nil, false
	}

	type priRes struct {
		resp []byte
		info dnsRespInfo
		err  error
	}
	type secRes struct {
		resp     []byte
		info     dnsRespInfo
		poisoned bool
		err      error
	}

	// Đường chính dùng context riêng (hạn 4 giây), không gắn vào totalCtx
	priCtx, priCancel := context.WithTimeout(context.Background(), d.primaryTimeout)
	priCh := make(chan priRes, 1)
	var priMu sync.Mutex
	var priDetached bool
	var priPending *priRes

	go func() {
		defer priCancel()
		defer func() { <-d.priSem }()
		r, info, err := d.queryPrimary(priCtx, q)
		res := priRes{resp: r, info: info, err: err}

		priMu.Lock()
		detached := priDetached
		if !detached {
			priPending = &res
		}
		priMu.Unlock()

		if detached {
			if res.err == nil && len(res.resp) >= 12 && !d.closed.Load() {
				d.cachePut(key, res.resp, res.info, false)
			}
			return
		}
		priCh <- res
	}()

	detachPrimary := func() {
		priMu.Lock()
		priDetached = true
		pending := priPending
		priMu.Unlock()
		if pending != nil && pending.err == nil && len(pending.resp) >= 12 && !d.closed.Load() {
			d.cachePut(key, pending.resp, pending.info, false)
		}
	}

	var secCh chan secRes
	var secCancel context.CancelFunc
	startSecondary := func() {
		if secCh != nil {
			return
		}
		secCh = make(chan secRes, 1)
		var sctx context.Context
		sctx, secCancel = context.WithTimeout(totalCtx, d.secondaryTimeout)
		go func() {
			r, info, poisoned, err := d.querySecondary(sctx, q)
			secCh <- secRes{resp: r, info: info, poisoned: poisoned, err: err}
		}()
	}
	defer func() {
		if secCancel != nil {
			secCancel()
		}
	}()

	hedge := time.NewTimer(d.hedgeDelay)
	defer hedge.Stop()

	priDone := false
	secDone := false

	for {
		if priDone && secDone {
			return nil, false
		}
		var pCh <-chan priRes
		if !priDone {
			pCh = priCh
		}
		var sCh <-chan secRes
		if secCh != nil && !secDone {
			sCh = secCh
		}
		var hCh <-chan time.Time
		if secCh == nil && !priDone {
			hCh = hedge.C
		}

		select {
		case r := <-pCh:
			priDone = true
			if r.err == nil && len(r.resp) >= 12 {
				d.cachePut(key, r.resp, r.info, false)
				return r.resp, true
			}
			// Đường chính vừa lỗi → bật đường phụ ngay (nếu chưa bật)
			if secCh == nil {
				hedge.Stop()
				startSecondary()
			}
		case <-hCh:
			// Quá 600 ms đường chính chưa trả lời → bật đường phụ
			startSecondary()
		case r := <-sCh:
			secDone = true
			if r.poisoned {
				d.ban.Add(1)
			}
			if r.err == nil && len(r.resp) >= 12 {
				d.cachePut(key, r.resp, r.info, true)
				if !priDone {
					detachPrimary()
				}
				return r.resp, true
			}
			// Đường phụ bẩn hoặc lỗi → tiếp tục chờ đường chính (nếu còn chạy)
		case <-totalCtx.Done():
			if !priDone {
				detachPrimary()
			}
			return nil, false
		}
	}
}

// queryPrimary hỏi DNS qua TCP trên proxy: 1.1.1.1:53 trước, hỏng thì 8.8.8.8:53.
func (d *dnsSrv) queryPrimary(ctx context.Context, q *dnsQuery) ([]byte, dnsRespInfo, error) {
	if d.dialPrimary == nil {
		return nil, dnsRespInfo{}, errors.New("chưa có hàm hỏi đường chính")
	}
	var lastErr error
	for _, host := range d.primaryServers {
		if ctx.Err() != nil {
			return nil, dnsRespInfo{}, ctx.Err()
		}
		resp, info, err := d.queryPrimaryHost(ctx, host, q)
		if err == nil {
			return resp, info, nil
		}
		lastErr = err
	}
	if lastErr == nil {
		lastErr = errors.New("hỏi DNS đường chính thất bại")
	}
	return nil, dnsRespInfo{}, lastErr
}

func (d *dnsSrv) queryPrimaryHost(ctx context.Context, host string, q *dnsQuery) ([]byte, dnsRespInfo, error) {
	for attempt := 0; attempt < 2; attempt++ {
		if ctx.Err() != nil {
			return nil, dnsRespInfo{}, ctx.Err()
		}
		var conn net.Conn
		reused := false
		if attempt == 0 {
			conn = d.poolGet(host)
			reused = conn != nil
		}
		if conn == nil {
			var err error
			conn, err = d.dialPrimary(ctx, host, 53)
			if err != nil {
				return nil, dnsRespInfo{}, err
			}
		}
		resp, info, err := d.exchangeTCP(ctx, conn, q)
		if err == nil {
			if info.rcode == dnsRcodeOK || info.rcode == dnsRcodeNXDomain {
				d.poolPut(host, conn)
				return resp, info, nil
			}
			// Máy chủ trả SERVFAIL/REFUSED — giữ kết nối sạch nhưng báo lỗi để thử máy chủ kế
			d.poolPut(host, conn)
			return nil, info, fmt.Errorf("DNS rcode %d", info.rcode)
		}
		conn.Close()
		if !reused {
			return nil, dnsRespInfo{}, err
		}
		// Kết nối tái dùng bị lỗi → thử lại đúng 1 lần bằng kết nối mới
	}
	return nil, dnsRespInfo{}, errors.New("hỏi DNS TCP thất bại")
}

func (d *dnsSrv) exchangeTCP(ctx context.Context, conn net.Conn, q *dnsQuery) ([]byte, dnsRespInfo, error) {
	rid := dnsRandID()
	pkt := dnsBuildQuery(rid, q)
	frame := make([]byte, 2+len(pkt))
	binary.BigEndian.PutUint16(frame[:2], uint16(len(pkt)))
	copy(frame[2:], pkt)

	dl := time.Now().Add(d.primaryTimeout)
	if cd, ok := ctx.Deadline(); ok && cd.Before(dl) {
		dl = cd
	}
	_ = conn.SetDeadline(dl)

	// Nếu ctx hết hạn/bị huỷ, đặt hạn về quá khứ để thoát Read ngay
	stopCancel := make(chan struct{})
	cancelDone := make(chan struct{})
	go func() {
		defer close(cancelDone)
		select {
		case <-ctx.Done():
			_ = conn.SetDeadline(time.Now().Add(-time.Second))
		case <-stopCancel:
		}
	}()
	stopWatch := func() {
		if stopCancel != nil {
			close(stopCancel)
			<-cancelDone
			stopCancel = nil
		}
	}
	defer stopWatch()

	if _, err := conn.Write(frame); err != nil {
		return nil, dnsRespInfo{}, err
	}
	var lb [2]byte
	if _, err := io.ReadFull(conn, lb[:]); err != nil {
		return nil, dnsRespInfo{}, err
	}
	n := int(binary.BigEndian.Uint16(lb[:]))
	if n < 12 || n > dnsTCPMax {
		return nil, dnsRespInfo{}, errDNSBad
	}
	resp := make([]byte, n)
	if _, err := io.ReadFull(conn, resp); err != nil {
		return nil, dnsRespInfo{}, err
	}
	stopWatch()
	if ctx.Err() != nil {
		return nil, dnsRespInfo{}, ctx.Err()
	}
	_ = conn.SetDeadline(time.Time{})

	info := dnsInspectResp(resp, rid, q.lower, q.qtype)
	if !info.valid {
		return nil, dnsRespInfo{}, errDNSBad
	}
	return resp, info, nil
}

// querySecondary hỏi UDP đi thẳng tới 8.8.8.8:53 và 1.1.1.1:53 cùng lúc, chỉ nhận câu trả lời SẠCH.
func (d *dnsSrv) querySecondary(ctx context.Context, q *dnsQuery) ([]byte, dnsRespInfo, bool, error) {
	if d.dialSecondary == nil {
		return nil, dnsRespInfo{}, false, errors.New("chưa có hàm hỏi đường phụ")
	}
	sctx, cancel := context.WithCancel(ctx)
	defer cancel()

	type res struct {
		resp     []byte
		info     dnsRespInfo
		poisoned bool
		err      error
	}
	ch := make(chan res, len(d.secondaryServers))
	for _, host := range d.secondaryServers {
		h := host
		go func() {
			r, info, poisoned, err := d.querySecondaryOne(sctx, net.JoinHostPort(h, "53"), q)
			ch <- res{resp: r, info: info, poisoned: poisoned, err: err}
		}()
	}

	sawPoisoned := false
	var lastErr error
	for i := 0; i < len(d.secondaryServers); i++ {
		select {
		case r := <-ch:
			if r.poisoned {
				sawPoisoned = true
			}
			if r.err == nil && len(r.resp) >= 12 {
				cancel()
				return r.resp, r.info, false, nil
			}
			if r.err != nil {
				lastErr = r.err
			}
		case <-ctx.Done():
			return nil, dnsRespInfo{}, sawPoisoned, ctx.Err()
		}
	}
	if lastErr == nil {
		lastErr = errDNSDirty
	}
	return nil, dnsRespInfo{}, sawPoisoned, lastErr
}

func (d *dnsSrv) querySecondaryOne(ctx context.Context, addr string, q *dnsQuery) ([]byte, dnsRespInfo, bool, error) {
	conn, err := d.dialSecondary(ctx, addr)
	if err != nil {
		return nil, dnsRespInfo{}, false, err
	}
	defer conn.Close()

	dl := time.Now().Add(d.secondaryTimeout)
	if cd, ok := ctx.Deadline(); ok && cd.Before(dl) {
		dl = cd
	}
	_ = conn.SetDeadline(dl)

	stopCancel := make(chan struct{})
	go func() {
		select {
		case <-ctx.Done():
			_ = conn.SetDeadline(time.Now().Add(-time.Second))
		case <-stopCancel:
		}
	}()
	defer close(stopCancel)

	rid := dnsRandID()
	pkt := dnsBuildQuery(rid, q)
	if _, err := conn.Write(pkt); err != nil {
		return nil, dnsRespInfo{}, false, err
	}

	buf := make([]byte, 4096)
	for {
		n, err := conn.Read(buf)
		if err != nil {
			return nil, dnsRespInfo{}, false, err
		}
		resp := append([]byte(nil), buf[:n]...)
		info := dnsInspectResp(resp, rid, q.lower, q.qtype)
		if !info.valid {
			// Bỏ gói lạc ID / sai câu hỏi, chờ tiếp đến hết hạn
			continue
		}
		if info.tc {
			return nil, info, false, errors.New("gói UDP bị cắt ngắn")
		}
		clean, poisoned := isCleanSecondary(info, q.qtype)
		if clean {
			return resp, info, false, nil
		}
		return nil, info, poisoned, errDNSDirty
	}
}

// isCleanSecondary kiểm tra câu trả lời đường phụ có SẠCH không:
// rcode 0; nếu hỏi A thì phải có ít nhất 1 địa chỉ và không có địa chỉ nào thuộc dải nội bộ/giả.
func isCleanSecondary(info dnsRespInfo, qtype uint16) (clean bool, poisoned bool) {
	if !info.valid || info.tc {
		return false, false
	}
	if info.hasBadIP {
		return false, true
	}
	if info.rcode != dnsRcodeOK {
		return false, false
	}
	if qtype == dnsTypeA && info.aCount == 0 {
		return false, false
	}
	return true, false
}

// isBadDNSIP trả true nếu IPv4 thuộc 127/8, 0/8, 10/8, 172.16/12, 192.168/16, 169.254/16, 100.64/10.
func isBadDNSIP(b []byte) bool {
	if len(b) != 4 {
		return true
	}
	switch b[0] {
	case 0, 10, 127:
		return true
	case 100:
		return b[1]&0xc0 == 64 // 100.64.0.0/10
	case 169:
		return b[1] == 254 // 169.254.0.0/16
	case 172:
		return b[1]&0xf0 == 16 // 172.16.0.0/12
	case 192:
		return b[1] == 168 // 192.168.0.0/16
	}
	return false
}

// ------------------------------------------------------------------ hồ kết nối TCP rảnh (tối đa 4, quá 20 giây bỏ)
func (d *dnsSrv) poolGet(host string) net.Conn {
	now := d.now()
	d.poolMu.Lock()
	defer d.poolMu.Unlock()

	var found net.Conn
	kept := d.pool[:0]
	for _, it := range d.pool {
		if now.Sub(it.idle) > d.poolIdleMax {
			it.conn.Close()
			continue
		}
		if found == nil && it.host == host {
			found = it.conn
			continue
		}
		kept = append(kept, it)
	}
	d.pool = kept
	return found
}

func (d *dnsSrv) poolPut(host string, conn net.Conn) {
	if d.closed.Load() {
		conn.Close()
		return
	}
	now := d.now()
	d.poolMu.Lock()
	if d.closed.Load() {
		d.poolMu.Unlock()
		conn.Close()
		return
	}
	defer d.poolMu.Unlock()

	kept := d.pool[:0]
	for _, it := range d.pool {
		if now.Sub(it.idle) > d.poolIdleMax {
			it.conn.Close()
			continue
		}
		kept = append(kept, it)
	}
	d.pool = kept
	if len(d.pool) >= d.poolMax {
		// Bỏ kết nối cũ nhất
		d.pool[0].conn.Close()
		d.pool = d.pool[1:]
	}
	d.pool = append(d.pool, dnsIdleConn{host: host, conn: conn, idle: now})
}

func (d *dnsSrv) closePool() {
	d.poolMu.Lock()
	list := d.pool
	d.pool = nil
	d.poolMu.Unlock()
	for _, it := range list {
		it.conn.Close()
	}
}

// ------------------------------------------------------------------ bộ nhớ đệm TTL
func (d *dnsSrv) cacheGet(key dnsKey) []byte {
	now := d.now()
	d.cacheMu.Lock()
	it, ok := d.cache[key]
	if ok && !now.Before(it.exp) {
		delete(d.cache, key)
		ok = false
	}
	d.cacheMu.Unlock()
	if !ok {
		return nil
	}
	return it.resp
}

func (d *dnsSrv) cachePut(key dnsKey, resp []byte, info dnsRespInfo, fromDirect bool) {
	if !info.valid || info.tc {
		return
	}
	var ttl time.Duration
	switch info.rcode {
	case dnsRcodeOK:
		if info.hasAns {
			ttl = time.Duration(info.minTTL) * time.Second
		} else {
			ttl = dnsMinTTL
		}
		if ttl < dnsMinTTL {
			ttl = dnsMinTTL
		}
		if ttl > dnsMaxTTL {
			ttl = dnsMaxTTL
		}
		if fromDirect && ttl > dnsDirectMaxTTL {
			ttl = dnsDirectMaxTTL
		}
	case dnsRcodeNXDomain:
		if fromDirect {
			return
		}
		ttl = dnsMinTTL
	default:
		return
	}

	now := d.now()
	cp := append([]byte(nil), resp...)
	d.cacheMu.Lock()
	defer d.cacheMu.Unlock()

	if _, exists := d.cache[key]; !exists && len(d.cache) >= d.maxCache {
		// Bỏ các mục hết hạn trước
		for k, it := range d.cache {
			if !now.Before(it.exp) {
				delete(d.cache, k)
			}
		}
		// Vẫn đầy → bỏ mục cũ nhất
		for len(d.cache) >= d.maxCache {
			var oldK dnsKey
			var oldAt time.Time
			hasOld := false
			for k, it := range d.cache {
				if !hasOld || it.at.Before(oldAt) {
					oldK = k
					oldAt = it.at
					hasOld = true
				}
			}
			if !hasOld {
				break
			}
			delete(d.cache, oldK)
		}
	}
	d.cache[key] = dnsCacheItem{resp: cp, exp: now.Add(ttl), at: now}
}

// ------------------------------------------------------------------ đọc / dựng gói DNS (RFC 1035, không thư viện ngoài)
func dnsRandID() uint16 {
	var b [2]byte
	if _, err := rand.Read(b[:]); err == nil {
		id := binary.BigEndian.Uint16(b[:])
		if id != 0 {
			return id
		}
	}
	return uint16(time.Now().UnixNano()&0xfffe) | 1
}

// dnsReadName đọc tên miền tại vị trí off, chống vòng lặp con trỏ nén và kiểm biên chặt.
func dnsReadName(pkt []byte, off int) (string, []byte, int, error) {
	if off < 0 || off >= len(pkt) {
		return "", nil, 0, errDNSBad
	}
	var labels []string
	var raw []byte
	pos := off
	nextOff := -1
	jumps := 0
	totalWire := 0

	for {
		if pos < 0 || pos >= len(pkt) {
			return "", nil, 0, errDNSBad
		}
		b := pkt[pos]
		if b == 0 {
			if nextOff < 0 {
				nextOff = pos + 1
			}
			totalWire++
			if totalWire > 255 {
				return "", nil, 0, errDNSBad
			}
			raw = append(raw, 0)
			break
		}
		switch b & 0xc0 {
		case 0x00:
			n := int(b)
			if n > 63 || pos+1+n > len(pkt) {
				return "", nil, 0, errDNSBad
			}
			totalWire += 1 + n
			if totalWire > 255 {
				return "", nil, 0, errDNSBad
			}
			lbl := pkt[pos+1 : pos+1+n]
			labels = append(labels, string(lbl))
			raw = append(raw, b)
			raw = append(raw, lbl...)
			pos += 1 + n
		case 0xc0:
			if pos+1 >= len(pkt) {
				return "", nil, 0, errDNSBad
			}
			ptr := int(b&0x3f)<<8 | int(pkt[pos+1])
			if ptr >= len(pkt) {
				return "", nil, 0, errDNSBad
			}
			if nextOff < 0 {
				nextOff = pos + 2
			}
			jumps++
			if jumps > 16 {
				return "", nil, 0, errDNSBad
			}
			pos = ptr
		default:
			return "", nil, 0, errDNSBad
		}
	}
	return strings.Join(labels, "."), raw, nextOff, nil
}

func dnsSkipName(pkt []byte, off int) (int, error) {
	if off < 0 || off >= len(pkt) {
		return 0, errDNSBad
	}
	pos := off
	nextOff := -1
	jumps := 0
	totalWire := 0
	for {
		if pos < 0 || pos >= len(pkt) {
			return 0, errDNSBad
		}
		b := pkt[pos]
		if b == 0 {
			if nextOff < 0 {
				nextOff = pos + 1
			}
			totalWire++
			if totalWire > 255 {
				return 0, errDNSBad
			}
			return nextOff, nil
		}
		switch b & 0xc0 {
		case 0x00:
			n := int(b)
			if n > 63 || pos+1+n > len(pkt) {
				return 0, errDNSBad
			}
			totalWire += 1 + n
			if totalWire > 255 {
				return 0, errDNSBad
			}
			pos += 1 + n
		case 0xc0:
			if pos+1 >= len(pkt) {
				return 0, errDNSBad
			}
			ptr := int(b&0x3f)<<8 | int(pkt[pos+1])
			if ptr >= len(pkt) {
				return 0, errDNSBad
			}
			if nextOff < 0 {
				nextOff = pos + 2
			}
			jumps++
			if jumps > 16 {
				return 0, errDNSBad
			}
			pos = ptr
		default:
			return 0, errDNSBad
		}
	}
}

// dnsParseQuery phân tích gói hỏi DNS; trả (nil, false) nếu bỏ qua, (nil, true) nếu trả FORMERR.
func dnsParseQuery(req []byte) (*dnsQuery, bool) {
	if len(req) < 12 {
		return nil, false
	}
	if req[2]&0x80 != 0 { // QR=1 (gói trả lời, không phải câu hỏi)
		return nil, false
	}
	if (req[2]>>3)&0x0f != 0 { // chỉ nhận câu hỏi chuẩn (opcode 0)
		return nil, true
	}
	qd := binary.BigEndian.Uint16(req[4:6])
	if qd != 1 {
		return nil, true
	}
	name, rawName, off, err := dnsReadName(req, 12)
	if err != nil || off+4 > len(req) {
		return nil, true
	}
	lower := strings.ToLower(name)
	if len(lower) > 253 {
		return nil, true
	}
	return &dnsQuery{
		id:      binary.BigEndian.Uint16(req[0:2]),
		rd:      (req[2] & 0x01) != 0,
		name:    name,
		lower:   lower,
		rawName: rawName,
		qtype:   binary.BigEndian.Uint16(req[off : off+2]),
		qclass:  binary.BigEndian.Uint16(req[off+2 : off+4]),
	}, false
}

// dnsInspectResp kiểm tra ID, câu hỏi, RCODE, cờ TC, TTL nhỏ nhất và địa chỉ A trong gói trả lời.
func dnsInspectResp(resp []byte, wantID uint16, wantLower string, wantType uint16) dnsRespInfo {
	if len(resp) < 12 {
		return dnsRespInfo{}
	}
	if binary.BigEndian.Uint16(resp[0:2]) != wantID {
		return dnsRespInfo{}
	}
	if resp[2]&0x80 == 0 { // không phải gói trả lời
		return dnsRespInfo{}
	}
	qd := int(binary.BigEndian.Uint16(resp[4:6]))
	an := int(binary.BigEndian.Uint16(resp[6:8]))
	if qd != 1 {
		return dnsRespInfo{}
	}
	qname, _, off, err := dnsReadName(resp, 12)
	if err != nil || off+4 > len(resp) {
		return dnsRespInfo{}
	}
	if strings.ToLower(qname) != wantLower || binary.BigEndian.Uint16(resp[off:off+2]) != wantType {
		return dnsRespInfo{}
	}
	off += 4

	info := dnsRespInfo{
		valid: true,
		rcode: resp[3] & 0x0f,
		tc:    resp[2]&0x02 != 0,
	}
	for i := 0; i < an; i++ {
		off, err = dnsSkipName(resp, off)
		if err != nil || off+10 > len(resp) {
			return dnsRespInfo{}
		}
		rrType := binary.BigEndian.Uint16(resp[off : off+2])
		rrClass := binary.BigEndian.Uint16(resp[off+2 : off+4])
		ttl := binary.BigEndian.Uint32(resp[off+4 : off+8])
		rdlen := int(binary.BigEndian.Uint16(resp[off+8 : off+10]))
		off += 10
		if off+rdlen > len(resp) {
			return dnsRespInfo{}
		}
		if !info.hasAns || ttl < info.minTTL {
			info.minTTL = ttl
			info.hasAns = true
		}
		if rrType == dnsTypeA && rrClass == dnsClassIN {
			if rdlen != 4 {
				return dnsRespInfo{}
			}
			info.aCount++
			if isBadDNSIP(resp[off : off+4]) {
				info.hasBadIP = true
			}
		}
		off += rdlen
	}
	return info
}

func dnsBuildQuery(id uint16, q *dnsQuery) []byte {
	out := make([]byte, 12+len(q.rawName)+4)
	binary.BigEndian.PutUint16(out[0:2], id)
	out[2] = 0x01 // RD=1
	out[5] = 1    // QDCOUNT=1
	copy(out[12:], q.rawName)
	off := 12 + len(q.rawName)
	binary.BigEndian.PutUint16(out[off:off+2], q.qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], q.qclass)
	return out
}

func dnsBuildHeaderOnly(id uint16, rd bool, rcode byte) []byte {
	out := make([]byte, 12)
	binary.BigEndian.PutUint16(out[0:2], id)
	out[2] = 0x80
	if rd {
		out[2] |= 0x01
	}
	out[3] = 0x80 | (rcode & 0x0f) // RA=1
	return out
}

func dnsBuildEmpty(q *dnsQuery, rcode byte, tc bool) []byte {
	out := make([]byte, 12+len(q.rawName)+4)
	binary.BigEndian.PutUint16(out[0:2], q.id)
	out[2] = 0x80
	if tc {
		out[2] |= 0x02
	}
	if q.rd {
		out[2] |= 0x01
	}
	out[3] = 0x80 | (rcode & 0x0f)
	out[5] = 1 // QDCOUNT=1
	copy(out[12:], q.rawName)
	off := 12 + len(q.rawName)
	binary.BigEndian.PutUint16(out[off:off+2], q.qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], q.qclass)
	return out
}

func dnsBuildA(q *dnsQuery, ip [4]byte, ttl uint32) []byte {
	qEnd := 12 + len(q.rawName) + 4
	out := make([]byte, qEnd+16)
	binary.BigEndian.PutUint16(out[0:2], q.id)
	out[2] = 0x80
	if q.rd {
		out[2] |= 0x01
	}
	out[3] = 0x80 // RA=1, NOERROR
	out[5] = 1    // QDCOUNT=1
	out[7] = 1    // ANCOUNT=1
	copy(out[12:], q.rawName)
	off := 12 + len(q.rawName)
	binary.BigEndian.PutUint16(out[off:off+2], q.qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], q.qclass)
	// Phần Answer trỏ về QNAME ở offset 12 (0xC00C)
	a := out[qEnd:]
	a[0], a[1] = 0xc0, 0x0c
	binary.BigEndian.PutUint16(a[2:4], dnsTypeA)
	binary.BigEndian.PutUint16(a[4:6], dnsClassIN)
	binary.BigEndian.PutUint32(a[6:10], ttl)
	binary.BigEndian.PutUint16(a[10:12], 4)
	copy(a[12:16], ip[:])
	return out
}

// dnsPatchResp sao chép gói trả lời, gắn đúng ID + cờ RD và giữ nguyên chữ hoa/thường phần QNAME của câu hỏi.
func dnsPatchResp(resp []byte, id uint16, rd bool, rawName []byte) []byte {
	out := append([]byte(nil), resp...)
	if len(out) < 12 {
		return out
	}
	binary.BigEndian.PutUint16(out[0:2], id)
	if rd {
		out[2] |= 0x01
	} else {
		out[2] &^= 0x01
	}
	if n := dnsUncompressedNameLen(out[12:]); n > 0 && n == len(rawName) {
		copy(out[12:12+n], rawName)
	}
	return out
}

func dnsUncompressedNameLen(b []byte) int {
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

// dnsTruncateUDP cắt gói UDP dài hơn 1232 byte: đặt cờ TC và chỉ giữ phần đầu + câu hỏi.
func dnsTruncateUDP(resp []byte, q *dnsQuery) []byte {
	if len(resp) <= dnsUDPMax {
		return resp
	}
	rcode := byte(0)
	if len(resp) >= 4 {
		rcode = resp[3] & 0x0f
	}
	return dnsBuildEmpty(q, rcode, true)
}

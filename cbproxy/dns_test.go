// dns_test.go — bộ thử logic DNS cho cbproxy (chạy được trên cả Windows lẫn Linux).
package main

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"math/rand"
	"net"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// makeQuery dựng gói hỏi DNS chuẩn (1 câu hỏi, RD=1).
func makeQuery(id uint16, name string, qtype uint16) []byte {
	var raw []byte
	if name != "" && name != "." {
		for _, lbl := range bytes.Split([]byte(name), []byte(".")) {
			raw = append(raw, byte(len(lbl)))
			raw = append(raw, lbl...)
		}
	}
	raw = append(raw, 0)
	out := make([]byte, 12+len(raw)+4)
	binary.BigEndian.PutUint16(out[0:2], id)
	out[2] = 0x01 // RD=1
	out[5] = 1    // QDCOUNT=1
	copy(out[12:], raw)
	off := 12 + len(raw)
	binary.BigEndian.PutUint16(out[off:off+2], qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], dnsClassIN)
	return out
}

// makeAResp dựng gói trả lời A (có thể kèm nhiều IP và TTL riêng) khớp với gói hỏi req.
func makeAResp(req []byte, rcode byte, ips [][4]byte, ttls []uint32) []byte {
	q, _ := dnsParseQuery(req)
	if q == nil {
		return nil
	}
	qEnd := 12 + len(q.rawName) + 4
	out := make([]byte, qEnd+len(ips)*16)
	binary.BigEndian.PutUint16(out[0:2], q.id)
	out[2] = 0x81 // QR=1, RD=1
	out[3] = 0x80 | (rcode & 0x0f)
	out[5] = 1
	binary.BigEndian.PutUint16(out[6:8], uint16(len(ips)))
	copy(out[12:], q.rawName)
	off := 12 + len(q.rawName)
	binary.BigEndian.PutUint16(out[off:off+2], q.qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], q.qclass)
	pos := qEnd
	for i, ip := range ips {
		ttl := uint32(300)
		if i < len(ttls) {
			ttl = ttls[i]
		}
		out[pos], out[pos+1] = 0xc0, 0x0c
		binary.BigEndian.PutUint16(out[pos+2:pos+4], dnsTypeA)
		binary.BigEndian.PutUint16(out[pos+4:pos+6], dnsClassIN)
		binary.BigEndian.PutUint32(out[pos+6:pos+10], ttl)
		binary.BigEndian.PutUint16(out[pos+10:pos+12], 4)
		copy(out[pos+12:pos+16], ip[:])
		pos += 16
	}
	return out
}

// makeBigTXTResp dựng gói trả lời TXT lớn hơn 1232 byte để thử cờ TC.
func makeBigTXTResp(req []byte, records int) []byte {
	q, _ := dnsParseQuery(req)
	if q == nil {
		return nil
	}
	out := make([]byte, 12+len(q.rawName)+4)
	binary.BigEndian.PutUint16(out[0:2], q.id)
	out[2] = 0x81
	out[3] = 0x80
	out[5] = 1
	binary.BigEndian.PutUint16(out[6:8], uint16(records))
	copy(out[12:], q.rawName)
	off := 12 + len(q.rawName)
	binary.BigEndian.PutUint16(out[off:off+2], q.qtype)
	binary.BigEndian.PutUint16(out[off+2:off+4], q.qclass)

	txtPayload := bytes.Repeat([]byte("a"), 80)
	rdata := append([]byte{byte(len(txtPayload))}, txtPayload...)
	for i := 0; i < records; i++ {
		rr := make([]byte, 12+len(rdata))
		rr[0], rr[1] = 0xc0, 0x0c
		binary.BigEndian.PutUint16(rr[2:4], 16) // TXT
		binary.BigEndian.PutUint16(rr[4:6], dnsClassIN)
		binary.BigEndian.PutUint32(rr[6:10], 120)
		binary.BigEndian.PutUint16(rr[10:12], uint16(len(rdata)))
		copy(rr[12:], rdata)
		out = append(out, rr...)
	}
	return out
}

// fakeTCPDial trả về 1 kết nối pipe chạy hàm handler cho mỗi gói DNS-over-TCP.
func fakeTCPDial(fn func(ctx context.Context, host string, req []byte) ([]byte, error)) func(context.Context, string, int) (net.Conn, error) {
	return func(ctx context.Context, host string, port int) (net.Conn, error) {
		c1, c2 := net.Pipe()
		go func() {
			defer c2.Close()
			var lb [2]byte
			for {
				if _, err := io.ReadFull(c2, lb[:]); err != nil {
					return
				}
				n := int(binary.BigEndian.Uint16(lb[:]))
				req := make([]byte, n)
				if _, err := io.ReadFull(c2, req); err != nil {
					return
				}
				resp, err := fn(ctx, host, req)
				if err != nil || len(resp) == 0 {
					return
				}
				frame := make([]byte, 2+len(resp))
				binary.BigEndian.PutUint16(frame[:2], uint16(len(resp)))
				copy(frame[2:], resp)
				if _, err := c2.Write(frame); err != nil {
					return
				}
			}
		}()
		return c1, nil
	}
}

// fakeUDPDial trả về 1 kết nối pipe giả UDP cho mỗi truy vấn đường phụ.
func fakeUDPDial(fn func(ctx context.Context, addr string, req []byte) ([]byte, error)) func(context.Context, string) (net.Conn, error) {
	return func(ctx context.Context, addr string) (net.Conn, error) {
		c1, c2 := net.Pipe()
		go func() {
			defer c2.Close()
			buf := make([]byte, 4096)
			n, err := c2.Read(buf)
			if err != nil {
				return
			}
			resp, err := fn(ctx, addr, buf[:n])
			if err != nil || len(resp) == 0 {
				return
			}
			_, _ = c2.Write(resp)
		}()
		return c1, nil
	}
}

func extractFirstA(t *testing.T, resp []byte) [4]byte {
	t.Helper()
	if len(resp) < 12 {
		t.Fatalf("gói trả lời quá ngắn: %d", len(resp))
	}
	an := int(binary.BigEndian.Uint16(resp[6:8]))
	if an < 1 {
		t.Fatalf("không có bản ghi trả lời (ancount=%d, rcode=%d)", an, resp[3]&0x0f)
	}
	_, _, off, err := dnsReadName(resp, 12)
	if err != nil {
		t.Fatalf("lỗi đọc QNAME: %v", err)
	}
	off += 4
	for i := 0; i < an; i++ {
		off, err = dnsSkipName(resp, off)
		if err != nil {
			t.Fatalf("lỗi bỏ qua tên Answer: %v", err)
		}
		typ := binary.BigEndian.Uint16(resp[off : off+2])
		rdlen := int(binary.BigEndian.Uint16(resp[off+8 : off+10]))
		off += 10
		if typ == dnsTypeA && rdlen == 4 {
			var ip [4]byte
			copy(ip[:], resp[off:off+4])
			return ip
		}
		off += rdlen
	}
	t.Fatalf("không tìm thấy bản ghi A trong trả lời")
	return [4]byte{}
}

func TestDNSParseAndSpecialCases(t *testing.T) {
	d := newDNS(nil, nil, nil, nil)

	// Gói quá ngắn → bỏ qua
	if r := d.handlePacket(context.Background(), []byte{1, 2, 3}, true); r != nil {
		t.Fatalf("gói ngắn phải trả nil, nhận %d byte", len(r))
	}
	// Gói có QR=1 (response) → bỏ qua
	qr1 := makeQuery(0x1234, "a.example.com", dnsTypeA)
	qr1[2] |= 0x80
	if r := d.handlePacket(context.Background(), qr1, true); r != nil {
		t.Fatalf("gói QR=1 phải bỏ qua")
	}
	// QDCOUNT=0 hoặc QDCOUNT=2 → FORMERR
	for _, qd := range []uint16{0, 2} {
		bad := makeQuery(0x2222, "a.example.com", dnsTypeA)
		binary.BigEndian.PutUint16(bad[4:6], qd)
		r := d.handlePacket(context.Background(), bad, true)
		if len(r) < 12 || r[3]&0x0f != dnsRcodeFormErr {
			t.Fatalf("QDCOUNT=%d phải trả FORMERR, nhận %x", qd, r)
		}
	}

	// AAAA (28), SVCB (64), HTTPS (65) → NOERROR rỗng
	for _, qt := range []uint16{dnsTypeAAAA, dnsTypeSVCB, dnsTypeHTTPS} {
		req := makeQuery(0x3333, "Css.RbxCdn.Com", qt)
		r := d.handlePacket(context.Background(), req, true)
		if len(r) < 12 || r[3]&0x0f != dnsRcodeOK || binary.BigEndian.Uint16(r[6:8]) != 0 {
			t.Fatalf("qtype %d phải trả NOERROR rỗng, nhận rcode=%d an=%d", qt, r[3]&0x0f, binary.BigEndian.Uint16(r[6:8]))
		}
		gotName, _, _, err := dnsReadName(r, 12)
		if err != nil || gotName != "Css.RbxCdn.Com" {
			t.Fatalf("qtype %d không giữ tên gốc: %q err=%v", qt, gotName, err)
		}
	}

	// Tên không dấu chấm & đuôi nội bộ → NXDOMAIN ngay
	for _, name := range []string{"localhost", "router", "phone.local", "nas.lan", "box.home", "app.internal", "my.home.arpa", "home.arpa"} {
		req := makeQuery(0x4444, name, dnsTypeA)
		r := d.handlePacket(context.Background(), req, true)
		if len(r) < 12 || r[3]&0x0f != dnsRcodeNXDomain {
			t.Fatalf("tên nội bộ %q phải trả NXDOMAIN, nhận rcode=%d", name, r[3]&0x0f)
		}
	}

	// Tên tự kiểm <ngẫu nhiên>.cbdns.test → trả A 198.18.0.77 và ghi nhận đã thấy
	probeName := "Ab12Cd34.cbdns.test"
	req := makeQuery(0x5555, probeName, dnsTypeA)
	r := d.handlePacket(context.Background(), req, true)
	ip := extractFirstA(t, r)
	if ip != [4]byte{198, 18, 0, 77} {
		t.Fatalf("cbdns.test phải trả 198.18.0.77, nhận %v", ip)
	}
	if !d.seenProbe(probeName) {
		t.Fatalf("phải ghi nhận đã thấy %s", probeName)
	}
}

func TestDNSCompressionLoops(t *testing.T) {
	d := newDNS(nil, nil, nil, nil)

	// 1. Con trỏ tự trỏ về chính nó tại offset 12 (0xC0 0x0C)
	selfLoop := make([]byte, 18)
	binary.BigEndian.PutUint16(selfLoop[0:2], 0x1111)
	selfLoop[5] = 1
	selfLoop[12], selfLoop[13] = 0xc0, 0x0c
	r := d.handlePacket(context.Background(), selfLoop, true)
	if len(r) < 12 || r[3]&0x0f != dnsRcodeFormErr {
		t.Fatalf("self-loop phải trả FORMERR, nhận %x", r)
	}

	// 2. Vòng lặp 2 bước: 12 → 14 → 12
	twoLoop := make([]byte, 20)
	binary.BigEndian.PutUint16(twoLoop[0:2], 0x1112)
	twoLoop[5] = 1
	twoLoop[12], twoLoop[13] = 0xc0, 0x0e
	twoLoop[14], twoLoop[15] = 0xc0, 0x0c
	r = d.handlePacket(context.Background(), twoLoop, true)
	if len(r) < 12 || r[3]&0x0f != dnsRcodeFormErr {
		t.Fatalf("2-step loop phải trả FORMERR, nhận %x", r)
	}

	// 3. Con trỏ vượt biên cuối gói
	oob := make([]byte, 18)
	binary.BigEndian.PutUint16(oob[0:2], 0x1113)
	oob[5] = 1
	oob[12], oob[13] = 0xc0, 0xff
	r = d.handlePacket(context.Background(), oob, true)
	if len(r) < 12 || r[3]&0x0f != dnsRcodeFormErr {
		t.Fatalf("con trỏ vượt biên phải trả FORMERR, nhận %x", r)
	}

	// 4. Chuỗi nhãn dài > 255 byte bằng con trỏ quay ngược (pointer bomb)
	bomb := make([]byte, 12)
	binary.BigEndian.PutUint16(bomb[0:2], 0x1114)
	bomb[5] = 1
	// offset 12: nhãn 60 ký tự + con trỏ trỏ về offset 12
	bomb = append(bomb, 60)
	bomb = append(bomb, bytes.Repeat([]byte("a"), 60)...)
	bomb = append(bomb, 0xc0, 0x0c, 0, 1, 0, 1)
	r = d.handlePacket(context.Background(), bomb, true)
	if len(r) < 12 || r[3]&0x0f != dnsRcodeFormErr {
		t.Fatalf("pointer bomb phải trả FORMERR, nhận %x", r)
	}
}

func TestDNS2000RandomGarbageNoPanic(t *testing.T) {
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			return nil, errors.New("không gọi ra ngoài trong bài thử gói rác")
		}),
		fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
			return nil, errors.New("không gọi ra ngoài trong bài thử gói rác")
		}),
		nil,
		nil,
	)
	d.primaryTimeout = 20 * time.Millisecond
	d.secondaryTimeout = 20 * time.Millisecond
	d.totalTimeout = 30 * time.Millisecond
	d.hedgeDelay = 10 * time.Millisecond

	rng := rand.New(rand.NewSource(20270102))
	for i := 0; i < 2000; i++ {
		n := rng.Intn(400)
		pkt := make([]byte, n)
		rng.Read(pkt)
		// Nửa số gói ép header giống câu hỏi thật để đi sâu vào bộ đọc tên
		if i%2 == 0 && n >= 12 {
			pkt[2] &^= 0xf8 // QR=0, Opcode=0
			binary.BigEndian.PutUint16(pkt[4:6], 1)
		}
		_ = d.handlePacket(context.Background(), pkt, i%3 != 0)
	}
}

func TestDNSCacheIDCaseTTLAndEviction(t *testing.T) {
	now := time.Date(2027, 1, 2, 12, 0, 0, 0, time.UTC)
	var muNow sync.Mutex
	getNow := func() time.Time {
		muNow.Lock()
		defer muNow.Unlock()
		return now
	}
	advance := func(dt time.Duration) {
		muNow.Lock()
		now = now.Add(dt)
		muNow.Unlock()
	}

	var calls atomic.Int32
	var respTTL atomic.Uint32
	respTTL.Store(600)

	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			calls.Add(1)
			return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 5}}, []uint32{respTTL.Load()}), nil
		}),
		nil, nil, nil,
	)
	d.now = getNow

	// Lần 1: ExAmPlE.CoM với ID 0x1111
	r1 := d.handlePacket(context.Background(), makeQuery(0x1111, "ExAmPlE.CoM", dnsTypeA), true)
	if binary.BigEndian.Uint16(r1[0:2]) != 0x1111 {
		t.Fatalf("sai ID lần 1: %x", r1[0:2])
	}
	n1, _, _, _ := dnsReadName(r1, 12)
	if n1 != "ExAmPlE.CoM" {
		t.Fatalf("không giữ chữ hoa/thường lần 1: %q", n1)
	}
	if calls.Load() != 1 {
		t.Fatalf("mong gọi ra ngoài 1 lần, thực tế %d", calls.Load())
	}

	// Lần 2: eXaMpLe.cOm với ID 0x2222 → lấy từ đệm, đúng ID + đúng chữ hoa/thường mới
	r2 := d.handlePacket(context.Background(), makeQuery(0x2222, "eXaMpLe.cOm", dnsTypeA), true)
	if binary.BigEndian.Uint16(r2[0:2]) != 0x2222 {
		t.Fatalf("sai ID lần 2: %x", r2[0:2])
	}
	n2, _, _, _ := dnsReadName(r2, 12)
	if n2 != "eXaMpLe.cOm" {
		t.Fatalf("không giữ chữ hoa/thường lần 2: %q", n2)
	}
	if calls.Load() != 1 {
		t.Fatalf("lần 2 phải lấy từ đệm, không được hỏi ra ngoài (calls=%d)", calls.Load())
	}

	// Kẹp TTL nhỏ (5s → 30s)
	respTTL.Store(5)
	_ = d.handlePacket(context.Background(), makeQuery(0x3001, "short.test", dnsTypeA), true)
	advance(20 * time.Second)
	_ = d.handlePacket(context.Background(), makeQuery(0x3002, "short.test", dnsTypeA), true)
	if calls.Load() != 2 {
		t.Fatalf("TTL 5s phải được kẹp lên 30s (calls=%d)", calls.Load())
	}
	advance(15 * time.Second) // tổng 35s > 30s → hết hạn
	_ = d.handlePacket(context.Background(), makeQuery(0x3003, "short.test", dnsTypeA), true)
	if calls.Load() != 3 {
		t.Fatalf("sau 35s phải hết hạn đệm (calls=%d)", calls.Load())
	}

	// Kẹp TTL lớn (7200s → 3600s)
	respTTL.Store(7200)
	_ = d.handlePacket(context.Background(), makeQuery(0x3010, "long.test", dnsTypeA), true)
	advance(50 * time.Minute)
	_ = d.handlePacket(context.Background(), makeQuery(0x3011, "long.test", dnsTypeA), true)
	if calls.Load() != 4 {
		t.Fatalf("sau 50 phút vẫn phải còn trong đệm (calls=%d)", calls.Load())
	}
	advance(15 * time.Minute) // tổng 65 phút > 1 giờ → hết hạn
	_ = d.handlePacket(context.Background(), makeQuery(0x3012, "long.test", dnsTypeA), true)
	if calls.Load() != 5 {
		t.Fatalf("sau 65 phút phải hết hạn kẹp 1 giờ (calls=%d)", calls.Load())
	}

	// Đầy 1000 mục: bỏ mục hết hạn trước, rồi bỏ mục cũ nhất
	d2 := newDNS(nil, nil, nil, nil)
	d2.now = getNow
	d2.maxCache = 1000
	baseResp := makeAResp(makeQuery(1, "k0.test", dnsTypeA), dnsRcodeOK, [][4]byte{{203, 0, 113, 1}}, []uint32{600})
	infoShort := dnsRespInfo{valid: true, rcode: dnsRcodeOK, hasAns: true, minTTL: 30}
	infoLong := dnsRespInfo{valid: true, rcode: dnsRcodeOK, hasAns: true, minTTL: 600}

	// Mục 0 (cũ nhất, TTL 600s), mục 1 (TTL 30s), mục 2..999 (TTL 600s)
	d2.cachePut(dnsKey{"k0.test", dnsTypeA, dnsClassIN}, baseResp, infoLong, false)
	advance(time.Second)
	d2.cachePut(dnsKey{"k1.test", dnsTypeA, dnsClassIN}, baseResp, infoShort, false)
	for i := 2; i < 1000; i++ {
		advance(time.Millisecond)
		d2.cachePut(dnsKey{fmt.Sprintf("k%d.test", i), dnsTypeA, dnsClassIN}, baseResp, infoLong, false)
	}
	// Cho k1 hết hạn sau 40 giây, k0 vẫn còn hạn → thêm k1000 phải bỏ k1 (hết hạn), giữ k0
	advance(40 * time.Second)
	d2.cachePut(dnsKey{"k1000.test", dnsTypeA, dnsClassIN}, baseResp, infoLong, false)
	if d2.cacheGet(dnsKey{"k1.test", dnsTypeA, dnsClassIN}) != nil {
		t.Fatalf("mục hết hạn k1 phải bị bỏ")
	}
	if d2.cacheGet(dnsKey{"k0.test", dnsTypeA, dnsClassIN}) == nil {
		t.Fatalf("mục còn hạn k0 không được bị bỏ khi có mục hết hạn")
	}
	// Giờ cả 1000 mục đều còn hạn → thêm k1001 phải bỏ mục cũ nhất (k0)
	advance(time.Second)
	d2.cachePut(dnsKey{"k1001.test", dnsTypeA, dnsClassIN}, baseResp, infoLong, false)
	if d2.cacheGet(dnsKey{"k0.test", dnsTypeA, dnsClassIN}) != nil {
		t.Fatalf("khi đầy không có mục hết hạn phải bỏ mục cũ nhất k0")
	}
	if len(d2.cache) != 1000 {
		t.Fatalf("kích thước đệm phải giữ ≤ 1000, thực tế %d", len(d2.cache))
	}
}

func TestDNSBadIPFilter(t *testing.T) {
	badIPs := [][4]byte{
		{127, 0, 0, 1}, {127, 255, 255, 254},
		{0, 0, 0, 0}, {0, 1, 2, 3},
		{10, 0, 0, 1}, {10, 255, 0, 1},
		{172, 16, 0, 1}, {172, 31, 255, 254},
		{192, 168, 0, 1}, {192, 168, 255, 1},
		{169, 254, 1, 1}, {169, 254, 254, 1},
		{100, 64, 0, 1}, {100, 127, 255, 254},
	}
	for _, ip := range badIPs {
		if !isBadDNSIP(ip[:]) {
			t.Errorf("phải chặn IP bẩn %v", ip)
		}
	}
	goodIPs := [][4]byte{
		{1, 1, 1, 1}, {8, 8, 8, 8}, {11, 0, 0, 1},
		{100, 63, 255, 255}, {100, 128, 0, 1},
		{172, 15, 255, 255}, {172, 32, 0, 1},
		{192, 167, 1, 1}, {169, 253, 1, 1}, {203, 0, 113, 5},
	}
	for _, ip := range goodIPs {
		if isBadDNSIP(ip[:]) {
			t.Errorf("không được chặn IP hợp lệ %v", ip)
		}
	}

	// Trả lời A rỗng (0 bản ghi) → không sạch
	req := makeQuery(0x7001, "a.test", dnsTypeA)
	emptyA := makeAResp(req, dnsRcodeOK, nil, nil)
	info := dnsInspectResp(emptyA, 0x7001, "a.test", dnsTypeA)
	if clean, _ := isCleanSecondary(info, dnsTypeA); clean {
		t.Fatalf("trả lời A rỗng không được coi là sạch")
	}
	// Rcode khác 0 → không sạch
	nx := makeAResp(req, dnsRcodeNXDomain, nil, nil)
	info = dnsInspectResp(nx, 0x7001, "a.test", dnsTypeA)
	if clean, _ := isCleanSecondary(info, dnsTypeA); clean {
		t.Fatalf("NXDOMAIN từ đường phụ không được coi là sạch")
	}
	// Trộn 1 IP tốt + 1 IP bẩn → bẩn
	mixed := makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 5}, {127, 0, 0, 1}}, []uint32{60, 60})
	info = dnsInspectResp(mixed, 0x7001, "a.test", dnsTypeA)
	if clean, poisoned := isCleanSecondary(info, dnsTypeA); clean || !poisoned {
		t.Fatalf("gói có lẫn 127.0.0.1 phải bị đánh dấu bẩn (clean=%v poisoned=%v)", clean, poisoned)
	}
}

func TestDNSSlowPrimaryFallsBackToSecondary(t *testing.T) {
	now := time.Date(2027, 1, 2, 12, 0, 0, 0, time.UTC)
	var muNow sync.Mutex
	getNow := func() time.Time {
		muNow.Lock()
		defer muNow.Unlock()
		return now
	}
	var secCalls atomic.Int32
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			select {
			case <-time.After(1500 * time.Millisecond):
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 1}}, []uint32{600}), nil
			case <-ctx.Done():
				return nil, ctx.Err()
			}
		}),
		fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
			secCalls.Add(1)
			return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 9}}, []uint32{600}), nil
		}),
		nil, nil,
	)
	d.now = getNow
	d.hedgeDelay = 120 * time.Millisecond

	t0 := time.Now()
	r := d.handlePacket(context.Background(), makeQuery(0x8001, "slow.example.com", dnsTypeA), true)
	dt := time.Since(t0)
	if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 9} {
		t.Fatalf("phải nhận IP từ đường phụ 203.0.113.9, nhận %v", ip)
	}
	if dt > 700*time.Millisecond {
		t.Fatalf("trả lời quá chậm: %v", dt)
	}
	// Đường phụ chỉ giữ đệm tối đa 60 giây dù TTL gốc 600s
	muNow.Lock()
	now = now.Add(65 * time.Second)
	muNow.Unlock()
	if d.cacheGet(dnsKey{"slow.example.com", dnsTypeA, dnsClassIN}) != nil {
		t.Fatalf("đệm từ đường phụ không được giữ quá 60 giây")
	}
	if secCalls.Load() == 0 {
		t.Fatalf("đường phụ phải được gọi")
	}
}

func TestDNSDirtySecondaryWaitsForPrimary(t *testing.T) {
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			select {
			case <-time.After(220 * time.Millisecond):
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 5}}, []uint32{300}), nil
			case <-ctx.Done():
				return nil, ctx.Err()
			}
		}),
		fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
			// Nhà mạng trả địa chỉ giả 127.0.0.1 ngay lập tức
			return makeAResp(req, dnsRcodeOK, [][4]byte{{127, 0, 0, 1}}, []uint32{3000}), nil
		}),
		nil, nil,
	)
	d.hedgeDelay = 60 * time.Millisecond

	r := d.handlePacket(context.Background(), makeQuery(0x8101, "css.rbxcdn.com", dnsTypeA), true)
	if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 5} {
		t.Fatalf("đường phụ bẩn phải chờ đường chính trả 203.0.113.5, nhận %v", ip)
	}
	if d.ban.Load() != 1 {
		t.Fatalf("phải tăng DNSBan lên 1, thực tế %d", d.ban.Load())
	}
}

func TestDNSSingleflightDedup(t *testing.T) {
	var upstreamCalls atomic.Int32
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			upstreamCalls.Add(1)
			time.Sleep(120 * time.Millisecond)
			return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 77}}, []uint32{120}), nil
		}),
		nil, nil, nil,
	)

	const N = 10
	names := []string{
		"Same.Example.Com", "same.example.com", "SAME.EXAMPLE.COM", "SaMe.ExAmPlE.cOm", "sAmE.eXaMpLe.CoM",
		"Same.example.Com", "same.Example.com", "SAME.example.COM", "same.EXAMPLE.com", "SaMe.example.CoM",
	}
	var wg sync.WaitGroup
	errs := make(chan error, N)
	for i := 0; i < N; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			id := uint16(0x9000 + i)
			r := d.handlePacket(context.Background(), makeQuery(id, names[i], dnsTypeA), true)
			if len(r) < 12 || binary.BigEndian.Uint16(r[0:2]) != id {
				errs <- fmt.Errorf("goroutine %d sai ID", i)
				return
			}
			gotName, _, _, err := dnsReadName(r, 12)
			if err != nil || gotName != names[i] {
				errs <- fmt.Errorf("goroutine %d sai chữ hoa/thường: %q != %q", i, gotName, names[i])
				return
			}
			if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 77} {
				errs <- fmt.Errorf("goroutine %d sai IP: %v", i, ip)
			}
		}(i)
	}
	wg.Wait()
	close(errs)
	for err := range errs {
		t.Fatal(err)
	}
	if upstreamCalls.Load() != 1 {
		t.Fatalf("10 câu trùng cùng lúc chỉ được hỏi ra ngoài 1 lần, thực tế %d", upstreamCalls.Load())
	}
}

func TestDNSServfailOnTimeout(t *testing.T) {
	// Kiểm tra giá trị mặc định khớp đặc tả
	def := newDNS(nil, nil, nil, nil)
	if def.primaryTimeout != 4*time.Second || def.secondaryTimeout != 2*time.Second || def.totalTimeout != 5*time.Second || def.hedgeDelay != 600*time.Millisecond {
		t.Fatalf("hạn mặc định sai: pri=%v sec=%v total=%v hedge=%v", def.primaryTimeout, def.secondaryTimeout, def.totalTimeout, def.hedgeDelay)
	}

	block := func(ctx context.Context) error {
		<-ctx.Done()
		return ctx.Err()
	}
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			return nil, block(ctx)
		}),
		fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
			return nil, block(ctx)
		}),
		nil, nil,
	)
	d.primaryTimeout = 180 * time.Millisecond
	d.secondaryTimeout = 100 * time.Millisecond
	d.totalTimeout = 250 * time.Millisecond
	d.hedgeDelay = 40 * time.Millisecond

	t0 := time.Now()
	r := d.handlePacket(context.Background(), makeQuery(0xA001, "timeout.test", dnsTypeA), true)
	dt := time.Since(t0)
	if len(r) < 12 || binary.BigEndian.Uint16(r[0:2]) != 0xA001 || r[3]&0x0f != dnsRcodeServFail {
		t.Fatalf("hết hạn phải trả SERVFAIL đúng ID, nhận %x", r)
	}
	if dt > 450*time.Millisecond {
		t.Fatalf("SERVFAIL quá hạn: %v", dt)
	}
}

func TestDNSTruncateUDPAndFullTCP(t *testing.T) {
	var calls atomic.Int32
	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			calls.Add(1)
			return makeBigTXTResp(req, 20), nil // > 1800 byte
		}),
		nil, nil, nil,
	)

	// UDP → phải đặt cờ TC và chỉ gửi phần đầu + câu hỏi (≤ 1232 byte)
	reqUDP := makeQuery(0xB001, "big.example.com", 16)
	rUDP := d.handlePacket(context.Background(), reqUDP, true)
	if len(rUDP) > dnsUDPMax {
		t.Fatalf("gói UDP phải ≤ 1232 byte, thực tế %d", len(rUDP))
	}
	if rUDP[2]&0x02 == 0 {
		t.Fatalf("gói UDP cắt ngắn phải đặt cờ TC")
	}
	if binary.BigEndian.Uint16(rUDP[4:6]) != 1 || binary.BigEndian.Uint16(rUDP[6:8]) != 0 {
		t.Fatalf("gói TC chỉ gồm phần đầu + 1 câu hỏi, nhận qd=%d an=%d",
			binary.BigEndian.Uint16(rUDP[4:6]), binary.BigEndian.Uint16(rUDP[6:8]))
	}

	// TCP hỏi lại → lấy trọn gói từ đệm (> 1232 byte, không cờ TC, không hỏi lại ra ngoài)
	reqTCP := makeQuery(0xB002, "big.example.com", 16)
	rTCP := d.handlePacket(context.Background(), reqTCP, false)
	if len(rTCP) <= dnsUDPMax {
		t.Fatalf("gói TCP phải đầy đủ (> 1232 byte), thực tế %d", len(rTCP))
	}
	if rTCP[2]&0x02 != 0 {
		t.Fatalf("gói TCP không được đặt cờ TC")
	}
	if binary.BigEndian.Uint16(rTCP[0:2]) != 0xB002 {
		t.Fatalf("gói TCP sai ID")
	}
	if calls.Load() != 1 {
		t.Fatalf("lần hỏi TCP phải lấy từ đệm, calls=%d", calls.Load())
	}
}

func TestDNSDirectModeAndNXDomainCache(t *testing.T) {
	var priCalls, secCalls atomic.Int32
	var direct atomic.Bool
	direct.Store(true)

	d := newDNS(
		fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
			priCalls.Add(1)
			return makeAResp(req, dnsRcodeNXDomain, nil, nil), nil
		}),
		fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
			secCalls.Add(1)
			return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 44}}, []uint32{120}), nil
		}),
		direct.Load, nil,
	)

	// Chế độ đi thẳng → chỉ dùng đường phụ, không đụng đường chính
	r := d.handlePacket(context.Background(), makeQuery(0xC001, "direct.test", dnsTypeA), true)
	if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 44} {
		t.Fatalf("sai IP ở chế độ direct: %v", ip)
	}
	if priCalls.Load() != 0 || secCalls.Load() == 0 {
		t.Fatalf("direct mode không được gọi đường chính (pri=%d sec=%d)", priCalls.Load(), secCalls.Load())
	}

	// Chuyển về proxy → NXDOMAIN từ đường chính được nhận và đệm 30 giây
	direct.Store(false)
	r1 := d.handlePacket(context.Background(), makeQuery(0xC002, "missing.test", dnsTypeA), true)
	if r1[3]&0x0f != dnsRcodeNXDomain {
		t.Fatalf("đường chính NXDOMAIN phải trả NXDOMAIN, nhận %d", r1[3]&0x0f)
	}
	r2 := d.handlePacket(context.Background(), makeQuery(0xC003, "missing.test", dnsTypeA), true)
	if r2[3]&0x0f != dnsRcodeNXDomain || priCalls.Load() != 1 {
		t.Fatalf("NXDOMAIN phải được đệm (priCalls=%d)", priCalls.Load())
	}
}

func TestDNSPoolReuseRetryAndLocalServer(t *testing.T) {
	var dials atomic.Int32
	var failFirstReuse atomic.Bool

	d := newDNS(
		func(ctx context.Context, host string, port int) (net.Conn, error) {
			n := dials.Add(1)
			c1, c2 := net.Pipe()
			go func() {
				defer c2.Close()
				var lb [2]byte
				qCount := 0
				for {
					if _, err := io.ReadFull(c2, lb[:]); err != nil {
						return
					}
					sz := int(binary.BigEndian.Uint16(lb[:]))
					req := make([]byte, sz)
					if _, err := io.ReadFull(c2, req); err != nil {
						return
					}
					qCount++
					// Giả lập kết nối tái dùng bị đóng đột ngột trên câu thứ 3 của conn #1
					if n == 1 && qCount == 3 && failFirstReuse.Load() {
						return
					}
					resp := makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 88}}, []uint32{60})
					frame := make([]byte, 2+len(resp))
					binary.BigEndian.PutUint16(frame[:2], uint16(len(resp)))
					copy(frame[2:], resp)
					if _, err := c2.Write(frame); err != nil {
						return
					}
				}
			}()
			return c1, nil
		},
		nil, nil, nil,
	)

	// Câu 1 và câu 2 dùng chung 1 kết nối TCP (dials == 1)
	_ = d.handlePacket(context.Background(), makeQuery(0xD001, "p1.test", dnsTypeA), true)
	_ = d.handlePacket(context.Background(), makeQuery(0xD002, "p2.test", dnsTypeA), true)
	if dials.Load() != 1 {
		t.Fatalf("phải tái dùng kết nối TCP rảnh, dials=%d", dials.Load())
	}

	// Câu 3: kết nối cũ gãy → tự thử lại 1 lần bằng kết nối mới (dials == 2) và vẫn thành công
	failFirstReuse.Store(true)
	r3 := d.handlePacket(context.Background(), makeQuery(0xD003, "p3.test", dnsTypeA), true)
	if ip := extractFirstA(t, r3); ip != [4]byte{203, 0, 113, 88} {
		t.Fatalf("thử lại kết nối mới phải thành công, nhận %v", ip)
	}
	if dials.Load() != 2 {
		t.Fatalf("phải mở kết nối mới 1 lần khi kết nối tái dùng lỗi, dials=%d", dials.Load())
	}

	// Mở cổng thật UDP + TCP trên 127.0.0.1 và thử nhiều câu trên cùng 1 kết nối TCP
	port, err := d.listen(39100)
	if err != nil {
		t.Fatalf("listen thất bại: %v", err)
	}
	defer d.Close()

	// Thử UDP thật
	uc, err := net.DialTimeout("udp4", fmt.Sprintf("127.0.0.1:%d", port), time.Second)
	if err != nil {
		t.Fatalf("dial UDP lỗi: %v", err)
	}
	_ = uc.SetDeadline(time.Now().Add(2 * time.Second))
	_, _ = uc.Write(makeQuery(0xE001, "udp.test", dnsTypeA))
	ubuf := make([]byte, 2048)
	un, err := uc.Read(ubuf)
	uc.Close()
	if err != nil {
		t.Fatalf("đọc UDP lỗi: %v", err)
	}
	if ip := extractFirstA(t, ubuf[:un]); ip != [4]byte{203, 0, 113, 88} {
		t.Fatalf("UDP server trả sai IP: %v", ip)
	}

	// Thử 2 câu liên tiếp trên 1 kết nối TCP thật
	tc, err := net.DialTimeout("tcp4", fmt.Sprintf("127.0.0.1:%d", port), time.Second)
	if err != nil {
		t.Fatalf("dial TCP lỗi: %v", err)
	}
	defer tc.Close()
	_ = tc.SetDeadline(time.Now().Add(2 * time.Second))
	for i, nm := range []string{"tcp1.test", "tcp2.test"} {
		q := makeQuery(uint16(0xE100+i), nm, dnsTypeA)
		frame := make([]byte, 2+len(q))
		binary.BigEndian.PutUint16(frame[:2], uint16(len(q)))
		copy(frame[2:], q)
		if _, err := tc.Write(frame); err != nil {
			t.Fatalf("ghi TCP câu %d lỗi: %v", i, err)
		}
		var lb [2]byte
		if _, err := io.ReadFull(tc, lb[:]); err != nil {
			t.Fatalf("đọc độ dài TCP câu %d lỗi: %v", i, err)
		}
		rb := make([]byte, binary.BigEndian.Uint16(lb[:]))
		if _, err := io.ReadFull(tc, rb); err != nil {
			t.Fatalf("đọc gói TCP câu %d lỗi: %v", i, err)
		}
		if ip := extractFirstA(t, rb); ip != [4]byte{203, 0, 113, 88} {
			t.Fatalf("TCP câu %d sai IP: %v", i, ip)
		}
	}
}

func TestDNSPrimaryBackgroundCacheAndReuse(t *testing.T) {
	t.Run("secondary_wins_primary_overwrites_cache", func(t *testing.T) {
		var priQueries, secCalls atomic.Int32
		d := newDNS(
			fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
				priQueries.Add(1)
				select {
				case <-time.After(1 * time.Second):
					return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 10}}, []uint32{600}), nil
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}),
			fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
				secCalls.Add(1)
				select {
				case <-time.After(50 * time.Millisecond):
					return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 20}}, []uint32{600}), nil
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}),
			nil, nil,
		)
		defer d.Close()

		// Lượt 1: đường chính chậm 1s, đường phụ trả 50ms sau hedge 600ms → lấy câu đường phụ
		r1 := d.handlePacket(context.Background(), makeQuery(0xF101, "bg.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r1); ip != [4]byte{203, 0, 113, 20} {
			t.Fatalf("lượt 1 phải lấy IP đường phụ 203.0.113.20, nhận %v", ip)
		}
		secAfter1 := secCalls.Load()

		// Sau 1,2 giây hỏi lại → lấy câu của đường chính từ đệm, không hỏi thêm ra ngoài
		time.Sleep(1200 * time.Millisecond)
		r2 := d.handlePacket(context.Background(), makeQuery(0xF102, "bg.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r2); ip != [4]byte{203, 0, 113, 10} {
			t.Fatalf("lượt 2 phải lấy IP đường chính 203.0.113.10 từ đệm, nhận %v", ip)
		}
		if priQueries.Load() != 1 {
			t.Fatalf("lượt 2 không được hỏi thêm đường chính (priQueries=%d)", priQueries.Load())
		}
		if secCalls.Load() != secAfter1 {
			t.Fatalf("lượt 2 không được hỏi thêm đường phụ (secCalls=%d, trước=%d)", secCalls.Load(), secAfter1)
		}

		// TTL trong đệm phải là TTL đầy đủ của đường chính (> 60 giây giới hạn đường phụ)
		d.cacheMu.Lock()
		it, ok := d.cache[dnsKey{"bg.example.com", dnsTypeA, dnsClassIN}]
		d.cacheMu.Unlock()
		if !ok || time.Until(it.exp) < 300*time.Second {
			t.Fatalf("đệm từ đường chính phải giữ TTL đầy đủ (ok=%v, còn=%v)", ok, time.Until(it.exp))
		}
	})

	t.Run("primary_conn_reused_across_two_names", func(t *testing.T) {
		var priDials, priReqs atomic.Int32
		d := newDNS(
			func(ctx context.Context, host string, port int) (net.Conn, error) {
				priDials.Add(1)
				c1, c2 := net.Pipe()
				go func() {
					defer c2.Close()
					var lb [2]byte
					for {
						if _, err := io.ReadFull(c2, lb[:]); err != nil {
							return
						}
						sz := int(binary.BigEndian.Uint16(lb[:]))
						req := make([]byte, sz)
						if _, err := io.ReadFull(c2, req); err != nil {
							return
						}
						n := priReqs.Add(1)
						if n == 1 {
							time.Sleep(1 * time.Second)
						} else {
							time.Sleep(20 * time.Millisecond)
						}
						ip := [4]byte{203, 0, 113, byte(30 + n)}
						resp := makeAResp(req, dnsRcodeOK, [][4]byte{ip}, []uint32{300})
						frame := make([]byte, 2+len(resp))
						binary.BigEndian.PutUint16(frame[:2], uint16(len(resp)))
						copy(frame[2:], resp)
						if _, err := c2.Write(frame); err != nil {
							return
						}
					}
				}()
				return c1, nil
			},
			fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
				time.Sleep(50 * time.Millisecond)
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 99}}, []uint32{300}), nil
			}),
			nil, nil,
		)
		defer d.Close()

		// Tên 1: đường phụ thắng trước, đường chính chạy xong ở nền và trả kết nối về hồ
		r1 := d.handlePacket(context.Background(), makeQuery(0xF201, "warm1.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r1); ip != [4]byte{203, 0, 113, 99} {
			t.Fatalf("tên 1 phải lấy đường phụ 203.0.113.99, nhận %v", ip)
		}

		// Hỏi tên 2 cách 1,5 giây → dùng lại đúng kết nối ấm của đường chính (priDials == 1)
		time.Sleep(1500 * time.Millisecond)
		r2 := d.handlePacket(context.Background(), makeQuery(0xF202, "warm2.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r2); ip != [4]byte{203, 0, 113, 32} {
			t.Fatalf("tên 2 phải lấy đường chính 203.0.113.32, nhận %v", ip)
		}
		if priDials.Load() != 1 {
			t.Fatalf("phải dùng lại kết nối ấm (dials == 1), thực tế %d", priDials.Load())
		}
	})

	t.Run("max_64_primary_cap_falls_back_to_secondary", func(t *testing.T) {
		var priDials atomic.Int32
		d := newDNS(
			fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
				priDials.Add(1)
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 1}}, []uint32{300}), nil
			}),
			fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 2}}, []uint32{300}), nil
			}),
			nil, nil,
		)
		defer d.Close()

		if cap(d.priSem) != 64 {
			t.Fatalf("giới hạn đường chính phải là 64, thực tế %d", cap(d.priSem))
		}
		for i := 0; i < cap(d.priSem); i++ {
			d.priSem <- struct{}{}
		}
		defer func() {
			for i := 0; i < cap(d.priSem); i++ {
				<-d.priSem
			}
		}()

		r := d.handlePacket(context.Background(), makeQuery(0xF301, "cap.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 2} {
			t.Fatalf("quá 64 đường chính phải dùng đường phụ 203.0.113.2, nhận %v", ip)
		}
		if priDials.Load() != 0 {
			t.Fatalf("quá 64 không được gọi đường chính, priDials=%d", priDials.Load())
		}
	})

	t.Run("close_stops_cleanly_no_pool_leak", func(t *testing.T) {
		priDone := make(chan struct{})
		d := newDNS(
			fakeTCPDial(func(ctx context.Context, host string, req []byte) ([]byte, error) {
				defer close(priDone)
				time.Sleep(250 * time.Millisecond)
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 55}}, []uint32{300}), nil
			}),
			fakeUDPDial(func(ctx context.Context, addr string, req []byte) ([]byte, error) {
				time.Sleep(20 * time.Millisecond)
				return makeAResp(req, dnsRcodeOK, [][4]byte{{203, 0, 113, 56}}, []uint32{300}), nil
			}),
			nil, nil,
		)
		d.hedgeDelay = 50 * time.Millisecond

		r := d.handlePacket(context.Background(), makeQuery(0xF401, "close.example.com", dnsTypeA), true)
		if ip := extractFirstA(t, r); ip != [4]byte{203, 0, 113, 56} {
			t.Fatalf("phải nhận đường phụ 203.0.113.56, nhận %v", ip)
		}
		d.Close()
		<-priDone
		time.Sleep(30 * time.Millisecond)

		d.poolMu.Lock()
		poolLen := len(d.pool)
		d.poolMu.Unlock()
		if poolLen != 0 {
			t.Fatalf("sau Close() kết nối đường chính đang chạy dở không được trả lại hồ (poolLen=%d)", poolLen)
		}
	})
}

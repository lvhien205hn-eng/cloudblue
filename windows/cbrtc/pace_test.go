package main

import (
	"bufio"
	"encoding/binary"
	"math"
	"math/rand/v2"
	"net"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/pion/rtp"
)

type recTrack struct {
	mu   sync.Mutex
	pkts []*rtp.Packet
	ts   []time.Time
}

func (r *recTrack) WriteRTP(p *rtp.Packet) error {
	cp := *p
	r.mu.Lock()
	r.pkts = append(r.pkts, &cp)
	r.ts = append(r.ts, time.Now())
	r.mu.Unlock()
	return nil
}

// makeFakeH264 tạo 1 khung H.264 Annex-B hợp lệ kích thước nalSize byte (mã khởi đầu + IDR 0x65 + dữ liệu không trùng start code).
func makeFakeH264(nalSize int) []byte {
	b := make([]byte, 4+nalSize)
	b[0], b[1], b[2], b[3] = 0x00, 0x00, 0x00, 0x01
	b[4] = 0x65 // IDR slice
	for i := 5; i < len(b); i++ {
		b[i] = 0xAB
	}
	return b
}

// (a) khung 150 KB → số gói đúng, thứ tự seq liên tục, marker bit chỉ ở gói cuối, cùng timestamp.
func TestPacketize150KB(t *testing.T) {
	tr := &recTrack{}
	srv := &server{sessions: map[uint32]*sess{}}
	ss := newSess(1, tr)

	nalSize := 150 * 1024 // 153600 byte
	data := makeFakeH264(nalSize)
	// payloadMTU = paceMTU - 12; mỗi gói FU-A chở payloadMTU - 2 byte (bỏ 1 byte header NAL)
	fuaMax := paceMTU - 12 - 2
	wantPkts := (nalSize - 1 + fuaMax - 1) / fuaMax

	srv.sendFrame(ss, frame{data: data, pts: 1_000_000, key: true}, false)
	if len(tr.pkts) != wantPkts {
		t.Fatalf("số gói khung 150 KB: nhận %d, cần %d", len(tr.pkts), wantPkts)
	}
	for i, p := range tr.pkts {
		if p.Timestamp != 0 {
			t.Fatalf("gói %d: timestamp khung đầu = %d, cần 0", i, p.Timestamp)
		}
		if i > 0 && p.SequenceNumber != tr.pkts[i-1].SequenceNumber+1 {
			t.Fatalf("gói %d: seq không liên tục (%d → %d)", i, tr.pkts[i-1].SequenceNumber, p.SequenceNumber)
		}
		wantMark := i == len(tr.pkts)-1
		if p.Marker != wantMark {
			t.Fatalf("gói %d: Marker=%v, cần %v", i, p.Marker, wantMark)
		}
	}

	// Khung thứ 2 cách 16667 µs → timestamp tăng đúng 16667 * 90 / 1000 = 1500, seq nối tiếp khung 1
	lastSeq := tr.pkts[len(tr.pkts)-1].SequenceNumber
	tr.pkts = nil
	small := makeFakeH264(3000)
	srv.sendFrame(ss, frame{data: small, pts: 1_016_667, key: false}, false)
	if len(tr.pkts) == 0 {
		t.Fatalf("khung 2 không tạo được gói RTP")
	}
	if tr.pkts[0].SequenceNumber != lastSeq+1 {
		t.Fatalf("seq khung 2 không nối tiếp khung 1: %d → %d", lastSeq, tr.pkts[0].SequenceNumber)
	}
	for i, p := range tr.pkts {
		if p.Timestamp != 1500 {
			t.Fatalf("khung 2 gói %d: timestamp=%d, cần 1500", i, p.Timestamp)
		}
		if p.Marker != (i == len(tr.pkts)-1) {
			t.Fatalf("khung 2 gói %d: Marker=%v sai", i, p.Marker)
		}
	}
}

// 13/12b · MTU an toàn 4G/5G: mọi gói RTP (đã gắn extension playout-delay) + TWCC(8) + SRTP(10) + UDP(8) + IPv6(40) + TURN(36) + PPPoE(8) ≤ 1280 byte.
func TestMobileMTUSafe(t *testing.T) {
	tr := &recTrack{}
	srv := &server{sessions: map[uint32]*sess{}}
	ss := newSess(99, tr)
	pdb, ok := pdPayload(10, 100)
	if !ok {
		t.Fatal("pdPayload lỗi")
	}
	ss.pdID, ss.pdBuf = 5, pdb
	srv.sendFrame(ss, frame{data: makeFakeH264(64 * 1024), pts: 1_000_000, key: true}, false)
	if len(tr.pkts) == 0 {
		t.Fatal("không tạo được gói RTP")
	}
	maxWire := 0
	for i, p := range tr.pkts {
		raw, err := p.Marshal()
		if err != nil {
			t.Fatalf("gói %d Marshal lỗi: %v", i, err)
		}
		// TWCC(8) + SRTP auth(10) + UDP(8) + IPv6 464XLAT(40) + TURN SendInd(36) + PPPoE(8) = 110 byte
		wire := len(raw) + 110
		if wire > maxWire {
			maxWire = wire
		}
		if wire > 1280 {
			t.Fatalf("gói %d vượt MTU 1280 byte của 4G/5G IPv6: RTP=%d + 110 = %d byte", i, len(raw), wire)
		}
	}
	t.Logf("13/12b MTU an toàn: paceMTU=%d → gói lớn nhất cả IPv6+TURN+PPPoE+SRTP = %d ≤ 1280 byte", paceMTU, maxWire)
}

// (b) thời gian rải nằm trong giới hạn (cả công thức paceSpread lẫn chạy thật sendFrame).
func TestPacingBounds(t *testing.T) {
	// Kiểm công thức giới hạn: ≤ 0,7 × khoảng cách khung, kẹp trong [6 ms, 30 ms], có khung chờ → chia đôi
	if got := paceSpread(150*1024, 16*time.Millisecond, 0, 0); got != 11200*time.Microsecond {
		t.Fatalf("150 KB @ 16ms: got %v, want 11.2ms", got)
	}
	if got := paceSpread(150*1024, 33*time.Millisecond, 0, 0); got != 23100*time.Microsecond {
		t.Fatalf("150 KB @ 33ms: got %v, want 23.1ms", got)
	}
	if got := paceSpread(150*1024, 100*time.Millisecond, 0, 0); got != 30*time.Millisecond {
		t.Fatalf("150 KB @ 100ms (kẹp trên): got %v, want 30ms", got)
	}
	if got := paceSpread(150*1024, 5*time.Millisecond, 0, 0); got != 6*time.Millisecond {
		t.Fatalf("150 KB @ 5ms (kẹp dưới): got %v, want 6ms", got)
	}
	if got := paceSpread(150*1024, 20*time.Millisecond, 0, 2); got != 7*time.Millisecond {
		t.Fatalf("150 KB @ 20ms có khung chờ (chia đôi): got %v, want 7ms", got)
	}
	// Khung nhỏ hơn trần khi bwe cao (10 Mbps → tốc độ rải 25 Mbps): 15000*8 / 25e6 = 4.8 ms < 14 ms
	if got := paceSpread(15000, 20*time.Millisecond, 10_000_000, 0); got < 4*time.Millisecond || got > 6*time.Millisecond {
		t.Fatalf("15 KB @ 10Mbps bwe: got %v, want ~4.8ms", got)
	}

	// Chạy thật sendFrame với khung 150 KB, khoảng cách 25 ms → spread = 17,5 ms
	tr := &recTrack{}
	srv := &server{sessions: map[uint32]*sess{}}
	ss := newSess(2, tr)
	// Khung 1 nhỏ để chốt lastPts (≤ 8 gói → gửi ngay)
	tSmall0 := time.Now()
	srv.sendFrame(ss, frame{data: makeFakeH264(3000), pts: 1_000_000, key: true}, true)
	if dur := time.Since(tSmall0); dur > 10*time.Millisecond {
		t.Fatalf("khung nhỏ ≤ 8 gói không nên ngủ: mất %v", dur)
	}

	// Khung 2 lớn 150 KB, cách 25 ms → mục tiêu rải 17,5 ms
	tBig0 := time.Now()
	srv.sendFrame(ss, frame{data: makeFakeH264(150 * 1024), pts: 1_025_000, key: true}, true)
	elapsed := time.Since(tBig0)
	if elapsed < 10*time.Millisecond || elapsed > 60*time.Millisecond {
		t.Fatalf("thời gian rải khung 150 KB ngoài giới hạn kỳ vọng (10..60 ms): %v", elapsed)
	}
}

// (c) kênh đầy → bỏ khung + đánh dấu chờ khung khoá + đòi khung khoá (tPLI), đóng phiên thoát sạch.
func TestQueueFullDropAndAskKey(t *testing.T) {
	c1, c2 := net.Pipe()
	defer c1.Close()
	defer c2.Close()

	srv := &server{
		ctl:      &ctl{c: c1, w: bufio.NewWriter(c1)},
		sessions: map[uint32]*sess{},
	}
	ss := newSess(7, &recTrack{})
	ss.ready.Store(true)
	ss.keyed.Store(true)
	srv.sessions[7] = ss

	// Đọc khung PLI ở đầu kia ống nội bộ
	pliCh := make(chan uint32, 4)
	go func() {
		for {
			typ, sid, _, err := readFrame(c2)
			if err != nil {
				return
			}
			if typ == tPLI {
				pliCh <- sid
			}
		}
	}()

	mkBody := func(key bool, pts uint64) []byte {
		b := make([]byte, 9+32)
		if key {
			b[0] = 1
		}
		binary.BigEndian.PutUint64(b[1:9], pts)
		copy(b[9:], makeFakeH264(28))
		return b
	}

	// Lấp đầy kênh đệm (cap = 6) khi chưa có goroutine tiêu thụ
	for i := 0; i < frameQCap; i++ {
		srv.au(7, mkBody(i == 0, uint64(1000+i*16000)))
	}
	if len(ss.q) != frameQCap || ss.qdrop.Load() != 0 {
		t.Fatalf("kênh cần đầy %d khung và chưa bỏ khung nào: len=%d qdrop=%d", frameQCap, len(ss.q), ss.qdrop.Load())
	}

	// Khung thứ 7 → kênh đầy → bỏ khung, keyed=false, gửi tPLI
	srv.au(7, mkBody(false, 200000))
	if ss.qdrop.Load() != 1 {
		t.Fatalf("kênh đầy cần tăng qdrop lên 1, nhận %d", ss.qdrop.Load())
	}
	if ss.keyed.Load() {
		t.Fatalf("kênh đầy cần đặt keyed=false để chờ khung khoá")
	}
	select {
	case sid := <-pliCh:
		if sid != 7 {
			t.Fatalf("tPLI sai sid: nhận %d, cần 7", sid)
		}
	case <-time.After(time.Second):
		t.Fatalf("không nhận được tPLI khi kênh đầy")
	}

	// Khung thường tiếp theo bị bỏ qua ngay vì keyed=false (không tăng qdrop)
	srv.au(7, mkBody(false, 216000))
	if ss.qdrop.Load() != 1 {
		t.Fatalf("khi keyed=false khung thường không được đẩy vào kênh: qdrop=%d", ss.qdrop.Load())
	}

	// Kiểm đóng phiên làm goroutine sendLoop thoát sạch ngay cả khi đang có khung
	doneLoop := make(chan struct{})
	go func() {
		srv.sendLoop(ss)
		close(doneLoop)
	}()
	srv.close(7, "hết thử")
	select {
	case <-doneLoop:
	case <-time.After(time.Second):
		t.Fatalf("sendLoop không thoát sạch sau khi đóng phiên")
	}
}

type fakePacketConn struct {
	sent  atomic.Int64
	mu    sync.Mutex
	order []byte
}

func (f *fakePacketConn) ReadFrom(p []byte) (int, net.Addr, error) { return 0, nil, nil }
func (f *fakePacketConn) WriteTo(p []byte, addr net.Addr) (int, error) {
	f.sent.Add(1)
	if len(p) > 0 {
		f.mu.Lock()
		f.order = append(f.order, p[0])
		f.mu.Unlock()
	}
	return len(p), nil
}
func (f *fakePacketConn) Close() error { return nil }
func (f *fakePacketConn) LocalAddr() net.Addr {
	return &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 9999}
}
func (f *fakePacketConn) SetDeadline(t time.Time) error      { return nil }
func (f *fakePacketConn) SetReadDeadline(t time.Time) error  { return nil }
func (f *fakePacketConn) SetWriteDeadline(t time.Time) error { return nil }

// (d) lossyConn với tloss=0.2 bỏ ~20% (±5%) trên 5000 gói; tjit giữ đủ gói khi tloss=0.
func TestLossyConn(t *testing.T) {
	base := &fakePacketConn{}
	lc := &lossyConn{
		PacketConn: base,
		loss:       0.2,
		rng:        rand.New(rand.NewPCG(42, 99)),
	}
	const total = 5000
	pkt := []byte("rtp-test-packet")
	dst := &net.UDPAddr{IP: net.IPv4(127, 0, 0, 1), Port: 12345}
	for i := 0; i < total; i++ {
		n, err := lc.WriteTo(pkt, dst)
		if err != nil || n != len(pkt) {
			t.Fatalf("WriteTo lỗi ở gói %d: n=%d err=%v", i, n, err)
		}
	}
	dropped := total - base.sent.Load()
	ratio := float64(dropped) / float64(total)
	if math.Abs(ratio-0.20) > 0.05 {
		t.Fatalf("tỉ lệ bỏ gói = %.4f (%d/%d), ngoài khoảng 0.20 ± 0.05", ratio, dropped, total)
	}

	// Kiểm -tjit + -tdelay: không mất gói và GIỮ ĐÚNG THỨ TỰ (hàng đợi FIFO như mạng thật)
	base2 := &fakePacketConn{}
	lcJit := newLossyConn(base2, 0, 15)
	lcJit.rng = rand.New(rand.NewPCG(7, 13))
	lcJit.delay = 5 * time.Millisecond
	for i := 0; i < 50; i++ {
		if _, err := lcJit.WriteTo([]byte{byte(i)}, dst); err != nil {
			t.Fatalf("WriteTo với jitter lỗi: %v", err)
		}
	}
	time.Sleep(120 * time.Millisecond)
	if got := base2.sent.Load(); got != 50 {
		t.Fatalf("lossyConn chỉ bật tjit không được làm mất gói: nhận %d/50", got)
	}
	base2.mu.Lock()
	for i, v := range base2.order {
		if int(v) != i {
			t.Fatalf("gói ra sai thứ tự ở vị trí %d: %d", i, v)
		}
	}
	base2.mu.Unlock()

	// Kiểm nút cổ chai -tbw: 1 Mbps, hàng đợi 20 ms, xả 100 gói 1200 B một lúc → chỉ ~2 gói lọt hàng đợi + phần còn lại rớt
	base3 := &fakePacketConn{}
	lcBW := newLossyConn(base3, 0, 0)
	lcBW.bwBps, lcBW.qMax = 1_000_000, 20*time.Millisecond
	big := make([]byte, 1200)
	for i := 0; i < 100; i++ {
		_, _ = lcBW.WriteTo(big, dst)
	}
	if d := lcBW.bwDrop.Load(); d < 90 {
		t.Fatalf("nút cổ chai phải rớt gói khi tràn hàng đợi: rớt %d/100", d)
	}
}

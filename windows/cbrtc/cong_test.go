package main

// 10/12aa · báo nghẽn sớm R_CONG: hàm quyết định (đủ 3 mẫu overuse liền · dly < 0,85 × sent · sent ≥ 300 · cách nhau ≥ 1500 ms,
// "gcc" + "q" chung khoảng cách) · đọc GCC thật / giả (thiếu khoá bỏ qua êm) · congLoop bắn đúng 1 lần · hàng đệm đầy: R_CONG "q"
// + xin khung khoá thưa ≥ 1 giây (hẹn lại, không bỏ lỡ).

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"math"
	"net"
	"sync"
	"testing"
	"time"

	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/cc"
	"github.com/pion/interceptor/pkg/gcc"
	"github.com/pion/rtcp"
)

func smp(at int64, over bool, dly, sent int) gccSample {
	return gccSample{at: at, over: over, tgt: dly, dly: dly, sent: sent, ms: 25.5}
}

func TestCongNeedThreeSamples(t *testing.T) {
	var c congState
	if c.gcc(smp(10_000, true, 500, 2000)) || c.gcc(smp(10_100, true, 500, 2000)) {
		t.Fatal("chưa đủ 3 mẫu overuse liền mà đã báo")
	}
	if !c.gcc(smp(10_200, true, 500, 2000)) {
		t.Fatal("mẫu overuse thứ 3 liền phải báo")
	}
	// mẫu thường xen giữa → đếm lại từ đầu
	var d congState
	for i, over := range []bool{true, true, false, true, true} {
		if d.gcc(smp(int64(20_000+i*100), over, 500, 2000)) {
			t.Fatalf("mẫu %d: overuse bị ngắt quãng mà vẫn báo", i)
		}
	}
	if !d.gcc(smp(20_500, true, 500, 2000)) {
		t.Fatal("đủ 3 mẫu liền sau khi ngắt quãng phải báo")
	}
}

func TestCongDlyNotLow(t *testing.T) {
	var c congState
	for i := 0; i < 6; i++ {
		if c.gcc(smp(int64(10_000+i*100), true, 1700, 2000)) { // = 0,85 × sent → chưa thấp
			t.Fatal("dly = 0,85 × sent: chưa phải hạ thật — không báo")
		}
		if c.gcc(smp(int64(10_050+i*100), true, 1900, 2000)) {
			t.Fatal("dly > 0,85 × sent — không báo")
		}
	}
	if !c.gcc(smp(11_000, true, 1699, 2000)) {
		t.Fatal("dly < 0,85 × sent (đã đủ mẫu overuse liền) phải báo")
	}
}

func TestCongSentLow(t *testing.T) {
	var c congState
	for i := 0; i < 6; i++ {
		if c.gcc(smp(int64(10_000+i*100), true, 100, 299)) {
			t.Fatal("gửi < 300 kbps (màn đứng yên / khung nhỏ) — không báo")
		}
	}
	if !c.gcc(smp(10_600, true, 200, 300)) {
		t.Fatal("gửi đúng 300 kbps, dly thấp — phải báo")
	}
}

// GCC chưa có số: Stats rỗng của pion có usage = "overuse" (giá trị 0) và delayTargetBitrate = 0 → không bao giờ được báo.
func TestCongNoDataNoFire(t *testing.T) {
	var c congState
	for i := 0; i < 10; i++ {
		if c.gcc(smp(int64(10_000+i*100), true, 0, 5000)) {
			t.Fatal("dly = 0 (GCC chưa có số) mà vẫn báo")
		}
	}
	e, err := gcc.NewSendSideBWE(gcc.SendSideBWEInitialBitrate(1_000_000), gcc.SendSideBWEPacer(gcc.NewNoOpPacer()))
	if err != nil {
		t.Fatal(err)
	}
	defer e.Close()
	g := gccRead(e)
	t.Logf("GCC mới tạo: usage overuse=%v · tgt %d kbps · dly %d kbps · ms %.1f", g.over, g.tgt, g.dly, g.ms)
	if g.tgt != 1000 || g.dly != 0 {
		t.Fatalf("GCC mới: tgt %d (cần 1000) · dly %d (cần 0)", g.tgt, g.dly)
	}
	var d congState
	for i := 0; i < 10; i++ {
		g.at, g.sent = int64(30_000+i*100), 5000
		if d.gcc(g) {
			t.Fatal("GCC thật chưa có phản hồi mà bộ quyết định đã báo")
		}
	}
}

func TestCongGap1500(t *testing.T) {
	var c congState
	c.gcc(smp(10_000, true, 500, 2000))
	c.gcc(smp(10_100, true, 500, 2000))
	if !c.gcc(smp(10_200, true, 500, 2000)) {
		t.Fatal("lần đầu phải báo")
	}
	for at := int64(10_300); at < 11_700; at += 100 {
		if c.gcc(smp(at, true, 500, 2000)) {
			t.Fatalf("mới %d ms đã báo lại (cần ≥ 1500)", at-10_200)
		}
	}
	if !c.gcc(smp(11_700, true, 500, 2000)) {
		t.Fatal("đủ 1500 ms, vẫn nghẽn → báo lại")
	}
}

// "q" (hàng đệm đầy) dùng CHUNG khoảng cách 1500 ms với "gcc".
func TestCongQSharesGap(t *testing.T) {
	var c congState
	if !c.q(10_000) {
		t.Fatal("hàng đệm đầy lần đầu phải báo \"q\"")
	}
	if c.q(10_500) || c.q(11_499) {
		t.Fatal("\"q\" lặp trong 1500 ms")
	}
	c.gcc(smp(11_000, true, 500, 2000))
	c.gcc(smp(11_100, true, 500, 2000))
	if c.gcc(smp(11_200, true, 500, 2000)) {
		t.Fatal("\"gcc\" ngay sau \"q\" (< 1500 ms) — phải chờ")
	}
	if !c.gcc(smp(11_500, true, 500, 2000)) {
		t.Fatal("\"gcc\" đủ 1500 ms sau \"q\" phải báo")
	}
	if c.q(12_000) {
		t.Fatal("\"q\" ngay sau \"gcc\" (< 1500 ms) — phải chờ")
	}
	if !c.q(13_000) {
		t.Fatal("\"q\" đủ 1500 ms sau \"gcc\" phải báo")
	}
	if c.cur.at != 11_500 || c.cur.dly != 500 {
		t.Fatalf("mẫu gần nhất (điền số cho \"q\") sai: %+v", c.cur)
	}
}

func TestRateWin(t *testing.T) {
	var w rateWin
	if k := w.add(1000, 0); k != 0 {
		t.Fatalf("mẫu đầu: %d", k)
	}
	b := int64(0)
	var k int
	for i := 1; i <= 12; i++ {
		b += 12_500 // 12,5 KB / 100 ms = 1000 kbps
		k = w.add(int64(1000+i*100), b)
		if k != 1000 {
			t.Fatalf("mẫu %d: %d kbps, cần 1000", i, k)
		}
	}
	// ngừng gửi: sau ~500 ms về 0 (cửa sổ chỉ nhìn ~500 ms gần nhất)
	for i := 13; i <= 18; i++ {
		k = w.add(int64(1000+i*100), b)
	}
	if k != 0 {
		t.Fatalf("ngừng gửi 600 ms mà vẫn %d kbps", k)
	}
	var w2 rateWin
	w2.add(5000, 0)
	if w2.add(5000, 9000) != 0 { // đồng hồ không tiến
		t.Fatal("dt ≤ 0 phải trả 0")
	}
}

// fakeBWE: bộ ước lượng giả (số GCC cố định, đổi được giữa chừng).
type fakeBWE struct {
	mu  sync.Mutex
	tgt int
	st  map[string]any
}

func (f *fakeBWE) AddStream(_ *interceptor.StreamInfo, w interceptor.RTPWriter) interceptor.RTPWriter {
	return w
}
func (f *fakeBWE) WriteRTCP([]rtcp.Packet, interceptor.Attributes) error { return nil }
func (f *fakeBWE) GetTargetBitrate() int {
	f.mu.Lock()
	defer f.mu.Unlock()
	return f.tgt
}
func (f *fakeBWE) OnTargetBitrateChange(func(int)) {}
func (f *fakeBWE) GetStats() map[string]any {
	f.mu.Lock()
	defer f.mu.Unlock()
	m := map[string]any{}
	for k, v := range f.st {
		m[k] = v
	}
	return m
}
func (f *fakeBWE) Close() error { return nil }

// Thiếu khoá / khác kiểu → bỏ qua êm; số kiểu khác (int64 / float64) vẫn đọc được.
func TestGCCReadKeys(t *testing.T) {
	cases := []struct {
		st       map[string]any
		over     bool
		dly      int
		ms       float64
		wantNote string
	}{
		{map[string]any{}, false, 0, 0, "không khoá nào"},
		{map[string]any{"usage": "overuse", "delayTargetBitrate": 640_000, "delayEstimate": 23.44}, true, 640, 23.4, "đủ khoá (kiểu pion)"},
		{map[string]any{"usage": "normal", "delayTargetBitrate": int64(900_000), "delayEstimate": float32(1.25)}, false, 900, 1.3, "int64 / float32"},
		{map[string]any{"usage": 0, "delayTargetBitrate": "640", "delayEstimate": math.NaN()}, false, 0, 0, "sai kiểu / NaN"},
		{map[string]any{"usage": "overuse", "delayTargetBitrate": 512_000.0, "delayEstimate": math.Inf(1)}, true, 512, 0, "float64 / vô cực"},
		{map[string]any{"usage": "overuse", "delayTargetBitrate": -5}, true, 0, 0, "số âm"},
	}
	for _, c := range cases {
		g := gccRead(&fakeBWE{tgt: 777_000, st: c.st})
		if g.tgt != 777 || g.over != c.over || g.dly != c.dly || math.Abs(g.ms-c.ms) > 1e-9 {
			t.Fatalf("%s: được %+v", c.wantNote, g)
		}
	}
	if _, err := json.Marshal(gccRead(&fakeBWE{st: map[string]any{"delayEstimate": math.NaN()}}).msg("gcc")); err != nil {
		t.Fatalf("R_CONG phải luôn đóng JSON được: %v", err)
	}
}

// congLoop thật (nhịp 100 ms) với GCC giả đang overuse, gửi ~2000 kbps → R_CONG "gcc" đúng số, ≥ 1500 ms mới báo lại, thoát khi đóng phiên.
func TestCongLoopFires(t *testing.T) {
	c1, c2 := net.Pipe()
	defer c1.Close()
	defer c2.Close()
	srv := &server{ctl: &ctl{c: c1, w: bufio.NewWriter(c1)}, sessions: map[uint32]*sess{}}
	rx := newCtlRx(c2)
	ss := newSess(5, &recTrack{})
	fb := &fakeBWE{tgt: 450_000, st: map[string]any{"usage": "normal", "delayTargetBitrate": 400_000, "delayEstimate": 31.27}}
	ss.bwe.Store(cc.BandwidthEstimator(fb))
	stop := make(chan struct{})
	defer close(stop)
	go func() { // đường gửi 2000 kbps = 250 byte / ms theo đồng hồ thật (nhịp hẹn giờ thô cỡ nào cũng đúng)
		tk := time.NewTicker(5 * time.Millisecond)
		defer tk.Stop()
		last := time.Now()
		for {
			select {
			case <-stop:
				return
			case now := <-tk.C:
				ss.bytes.Add(now.Sub(last).Microseconds() * 250 / 1000)
				last = now
			}
		}
	}()
	done := make(chan struct{})
	go func() { srv.congLoop(ss); close(done) }()
	if _, ok := rx.next(tCong, 5, 700*time.Millisecond); ok {
		t.Fatal("GCC \"normal\" mà đã báo nghẽn")
	}
	fb.mu.Lock()
	fb.st["usage"] = "overuse"
	fb.mu.Unlock()
	t0 := time.Now()
	j, ok := rx.nextJSON(t, tCong, 5, 2*time.Second)
	if !ok {
		t.Fatal("overuse kéo dài + dly thấp mà không có R_CONG")
	}
	if el := time.Since(t0); el < 150*time.Millisecond || el > 900*time.Millisecond {
		t.Fatalf("R_CONG phải tới sau 3 mẫu liền (200–300 ms), mất %v", el)
	}
	sent, _ := j["sent"].(float64)
	if j["why"] != "gcc" || j["tgt"] != 450.0 || j["dly"] != 400.0 || j["ms"] != 31.3 || sent < 1400 || sent > 2600 {
		t.Fatalf("R_CONG sai số: %v", j)
	}
	t1 := time.Now()
	if _, ok := rx.next(tCong, 5, 1200*time.Millisecond); ok {
		t.Fatal("báo lại trong 1500 ms")
	}
	if _, ok := rx.next(tCong, 5, 1500*time.Millisecond); !ok {
		t.Fatal("vẫn nghẽn sau 1500 ms → phải báo lại")
	}
	if el := time.Since(t1); el < 1200*time.Millisecond {
		t.Fatalf("lần 2 tới quá sớm (%v)", el)
	}
	ss.closed.Store(true) // phiên không nằm trong sessions → đóng tay
	close(ss.done)
	select {
	case <-done:
	case <-time.After(time.Second):
		t.Fatal("congLoop không thoát khi đóng phiên")
	}
}

// Hàng đệm đầy: R_CONG "q" (chung khoảng cách 1500 ms) + xin khung khoá THƯA ≥ 1 giây: lần tràn sau trong 1 giây không xin ngay mà HẸN,
// tới hạn thì khung kế tiếp (đang chờ khung khoá) xin — không bỏ lỡ.
func TestQueueFullCongQAndKeyGap(t *testing.T) {
	c1, c2 := net.Pipe()
	defer c1.Close()
	defer c2.Close()
	srv := &server{ctl: &ctl{c: c1, w: bufio.NewWriter(c1)}, sessions: map[uint32]*sess{}}
	rx := newCtlRx(c2)
	ss := newSess(7, &recTrack{})
	ss.ready.Store(true)
	ss.keyed.Store(true)
	srv.sessions[7] = ss
	pts := uint64(1000)
	body := func(key bool) []byte {
		b := make([]byte, 9+32)
		if key {
			b[0] = 1
		}
		pts += 16_000
		binary.BigEndian.PutUint64(b[1:9], pts)
		copy(b[9:], makeFakeH264(28))
		return b
	}
	for i := 0; i < frameQCap; i++ {
		srv.au(7, body(i == 0))
	}
	srv.au(7, body(false)) // tràn lần 1
	if _, ok := rx.next(tPLI, 7, time.Second); !ok {
		t.Fatal("tràn lần 1: phải xin khung khoá")
	}
	j, ok := rx.nextJSON(t, tCong, 7, time.Second)
	if !ok || j["why"] != "q" {
		t.Fatalf("tràn lần 1: phải báo R_CONG \"q\", được %v", j)
	}
	srv.au(7, body(true)) // khung khoá tới nhưng kênh vẫn đầy → tràn lần 2 (< 1 giây)
	if ss.qdrop.Load() != 2 || !ss.qKeyDue.Load() {
		t.Fatalf("tràn lần 2: qdrop %d (cần 2) · hẹn xin khung khoá %v (cần true)", ss.qdrop.Load(), ss.qKeyDue.Load())
	}
	srv.au(7, body(false)) // đang chờ khung khoá, chưa đủ 1 giây → vẫn chưa xin
	if _, ok := rx.next(tPLI, 7, 200*time.Millisecond); ok {
		t.Fatal("xin khung khoá do hàng đệm đầy lặp trong 1 giây")
	}
	if _, ok := rx.next(tCong, 7, 50*time.Millisecond); ok {
		t.Fatal("R_CONG lặp trong 1500 ms")
	}
	ss.qKeyAt.Add(-qKeyGapMs) // giả lập đã qua 1 giây
	ss.lastPLI.Add(-qKeyGapMs)
	srv.au(7, body(false))
	if _, ok := rx.next(tPLI, 7, time.Second); !ok {
		t.Fatal("đủ 1 giây: lần hẹn phải xin khung khoá ngay ở khung kế tiếp")
	}
	if ss.qKeyDue.Load() {
		t.Fatal("đã xin → hết hẹn")
	}
	ss.congMu.Lock()
	ss.cong.last -= congGapMs
	ss.congMu.Unlock()
	srv.au(7, body(true)) // tràn lần 3, đủ 1500 ms → R_CONG "q" lần 2
	if j, ok := rx.nextJSON(t, tCong, 7, time.Second); !ok || j["why"] != "q" {
		t.Fatalf("đủ 1500 ms: phải báo R_CONG \"q\" lần 2, được %v", j)
	}
	if _, ok := rx.next(tPLI, 7, 200*time.Millisecond); ok {
		t.Fatal("tràn lần 3 (< 1 giây sau lần xin trước) không được xin ngay")
	}
	for len(ss.q) > 0 { // đường gửi kịp lại
		<-ss.q
	}
	srv.au(7, body(true))
	if ss.qKeyDue.Load() || !ss.keyed.Load() || len(ss.q) != 1 {
		t.Fatalf("khung khoá vào kênh được → hết hẹn, chạy tiếp: hẹn %v · keyed %v · q %d", ss.qKeyDue.Load(), ss.keyed.Load(), len(ss.q))
	}
	srv.close(7, "xong")
}

// 10/12aa: đang chờ khung khoá (keyed = false, không có hẹn "q") mà ≥ 1 giây chưa xin lại → khung thường kế tiếp tự xin lại
// (lần xin trước bị gộp vào cửa sổ 300 ms / lạc) · trong 1 giây không xin lặp.
func TestKeyRetryWhileWaiting(t *testing.T) {
	c1, c2 := net.Pipe()
	defer c1.Close()
	defer c2.Close()
	srv := &server{ctl: &ctl{c: c1, w: bufio.NewWriter(c1)}, sessions: map[uint32]*sess{}}
	rx := newCtlRx(c2)
	ss := newSess(9, &recTrack{})
	ss.ready.Store(true)
	srv.sessions[9] = ss
	pts := uint64(1000)
	body := func(key bool) []byte {
		b := make([]byte, 9+32)
		if key {
			b[0] = 1
		}
		pts += 16_000
		binary.BigEndian.PutUint64(b[1:9], pts)
		copy(b[9:], makeFakeH264(28))
		return b
	}
	ss.lastPLI.Store(time.Now().UnixMilli()) // vừa xin (vd lúc nối xong)
	srv.au(9, body(false))
	if _, ok := rx.next(tPLI, 9, 200*time.Millisecond); ok {
		t.Fatal("chưa đủ 1 giây từ lần xin trước — không được xin lại")
	}
	ss.lastPLI.Add(-keyRetryMs) // giả lập đã qua 1 giây mà khung khoá chưa tới
	srv.au(9, body(false))
	if _, ok := rx.next(tPLI, 9, time.Second); !ok {
		t.Fatal("chờ khung khoá ≥ 1 giây: phải tự xin lại")
	}
	srv.au(9, body(false))
	if _, ok := rx.next(tPLI, 9, 200*time.Millisecond); ok {
		t.Fatal("vừa xin lại — trong 1 giây không xin lặp")
	}
	if len(ss.q) != 0 {
		t.Fatalf("đang chờ khung khoá: khung thường không được vào kênh (q %d)", len(ss.q))
	}
	srv.au(9, body(true))
	if !ss.keyed.Load() || len(ss.q) != 1 {
		t.Fatalf("khung khoá tới → chạy tiếp: keyed %v · q %d", ss.keyed.Load(), len(ss.q))
	}
	srv.close(9, "xong")
}

// 14/12b · bão PLI (≥ 2 PLI trong 4 giây khi đang gửi ≥ 300 kbps) → báo R_CONG "pli", giãn ≥ 4 giây giữa 2 lần báo + đặt lại pliAt (chống vòng xoáy hạ về 180 kbps).
func TestCongPLIStorm(t *testing.T) {
	var c congState
	c.gcc(smp(10_000, false, 3000, 2000)) // đang gửi 2000 kbps, RTT êm (không overuse)
	if c.pli(10_500) {
		t.Fatal("PLI đầu tiên chưa phải bão — không báo")
	}
	if !c.pli(11_500) {
		t.Fatal("PLI thứ 2 trong 4 giây khi đang gửi 2000 kbps phải báo R_CONG \"pli\"")
	}
	if c.pli(12_300) {
		t.Fatal("chưa đủ 4 giây từ lần báo PLI trước + đã đặt lại pliAt — không báo lặp")
	}
	if c.pli(13_500) {
		t.Fatal("vẫn trong khoảng nghỉ 4 giây sau lần báo PLI trước — không hạ dồn về 180 kbps")
	}
	// Sau ≥ 4 giây mới tính cơn bão PLI mới (2 PLI liên tiếp)
	if c.pli(16_000) {
		t.Fatal("PLI đầu của đợt mới — chờ PLI thứ 2 mới báo")
	}
	if !c.pli(17_000) {
		t.Fatal("đủ 4 giây + 2 PLI mới trong 4 giây → phải báo R_CONG \"pli\"")
	}
	// PLI cách xa > 4 giây → không tính bão
	if c.pli(22_500) {
		t.Fatal("PLI cách xa > 4 giây — không báo")
	}
	// Đang gửi < 300 kbps (màn đứng yên) → không báo
	c.gcc(smp(23_000, false, 3000, 150))
	if c.pli(23_500) {
		t.Fatal("đang gửi < 300 kbps — không báo")
	}
}

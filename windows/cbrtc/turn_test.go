package main

// 10/12aa · TURN (UDP thật qua VPS): T_CONF → ứng viên relay trong answer (cấu hình y như main: UDP mux 1 cổng + chỉ UDP4) ·
// 1 bên đề nghị pion nối được CHỈ qua TURN (đường thẳng bị chặn) · TURN không tới được → answer vẫn ra ~1,5 s, 2 lần liền thì tạm bỏ
// 5 phút · mật khẩu REST khớp coturn use-auth-secret · kiểm / từ chối T_CONF sai · HELLO có caps.
// Kho CÔNG KHAI: khoá TURN sinh ngẫu nhiên mỗi lần chạy, IP lấy từ máy thử lúc chạy, không in IP / khoá ra nhật ký bài thử.

import (
	"bufio"
	"bytes"
	"crypto/hmac"
	crand "crypto/rand"
	"crypto/sha1" //nolint:gosec
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"net"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/pion/ice/v4"
	"github.com/pion/rtp"
	"github.com/pion/turn/v5"
	"github.com/pion/webrtc/v4"
)

// ---------------- đồ nghề chung (cong_test.go dùng lại) ----------------

type rxMsg struct {
	sid  uint32
	body []byte
}

// ctlRx: "bluestream giả" — đọc LIÊN TỤC mọi khung cbrtc gửi qua đường nội bộ (net.Pipe đồng bộ: không đọc thì cbrtc kẹt), chia theo loại.
type ctlRx struct {
	ch map[byte]chan rxMsg
}

func newCtlRx(c net.Conn) *ctlRx {
	x := &ctlRx{ch: map[byte]chan rxMsg{}}
	for _, t := range []byte{tHello, tAnswer, tState, tPLI, tStats, tIn, tCong} {
		x.ch[t] = make(chan rxMsg, 512)
	}
	go func() {
		for {
			t, sid, body, err := readFrame(c)
			if err != nil {
				return
			}
			if ch := x.ch[t]; ch != nil {
				select {
				case ch <- rxMsg{sid, body}:
				default:
				}
			}
		}
	}()
	return x
}

// next: khung loại typ kế tiếp của phiên sid trong thời hạn d (khung của phiên khác bỏ qua).
func (x *ctlRx) next(typ byte, sid uint32, d time.Duration) (rxMsg, bool) {
	tm := time.NewTimer(d)
	defer tm.Stop()
	for {
		select {
		case m := <-x.ch[typ]:
			if m.sid == sid {
				return m, true
			}
		case <-tm.C:
			return rxMsg{}, false
		}
	}
}

func (x *ctlRx) nextJSON(t *testing.T, typ byte, sid uint32, d time.Duration) (map[string]any, bool) {
	t.Helper()
	m, ok := x.next(typ, sid, d)
	if !ok {
		return nil, false
	}
	var j map[string]any
	if err := json.Unmarshal(m.body, &j); err != nil {
		t.Fatalf("khung %#x không phải JSON: %v", typ, err)
	}
	return j, true
}

// writeFrame: gửi 1 khung bluestream → cbrtc ([u32 len=5+n][u8 loại][u32 sid][dữ liệu]).
func writeFrame(t *testing.T, c net.Conn, typ byte, sid uint32, body []byte) {
	t.Helper()
	b := make([]byte, 9, 9+len(body))
	binary.BigEndian.PutUint32(b[0:4], uint32(5+len(body)))
	b[4] = typ
	binary.BigEndian.PutUint32(b[5:9], sid)
	if _, err := c.Write(append(b, body...)); err != nil {
		t.Fatalf("gửi khung %#x: %v", typ, err)
	}
}

// syncBuf + captureLog: hứng nhật ký cbrtc (log chuẩn) để kiểm — có khoá (nhiều goroutine cùng ghi).
type syncBuf struct {
	mu sync.Mutex
	b  bytes.Buffer
}

func (s *syncBuf) Write(p []byte) (int, error) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.Write(p)
}

func (s *syncBuf) String() string {
	s.mu.Lock()
	defer s.mu.Unlock()
	return s.b.String()
}

func captureLog(t *testing.T) *syncBuf {
	b := &syncBuf{}
	old := log.Writer()
	log.SetOutput(b)
	t.Cleanup(func() { log.SetOutput(old) })
	return b
}

// testKey: khoá chung ngẫu nhiên 40 hex (như vnrelay.turn_key) — không có khoá cố định nào trong kho.
func testKey(t *testing.T) string {
	b := make([]byte, 20)
	if _, err := crand.Read(b); err != nil {
		t.Fatal(err)
	}
	return hex.EncodeToString(b)
}

// lanIP: IPv4 của 1 card mạng "thật" (CÙNG bộ lọc với cbrtc: bật, không ảo, không loopback / link-local). Không có → bỏ qua bài thử.
func lanIP(t *testing.T) net.IP {
	t.Helper()
	if ifs, err := net.Interfaces(); err == nil {
		for _, it := range ifs {
			if it.Flags&net.FlagUp == 0 || it.Flags&net.FlagLoopback != 0 || badIface(it.Name) {
				continue
			}
			as, _ := it.Addrs()
			for _, a := range as {
				if ipn, ok := a.(*net.IPNet); ok {
					if ip := ipn.IP.To4(); ip != nil && !ip.IsLoopback() && !ip.IsLinkLocalUnicast() {
						return ip
					}
				}
			}
		}
	}
	t.Skip("máy thử không có card mạng thật có IPv4 — bỏ qua bài thử TURN")
	return nil
}

// startTURN: máy chủ TURN THẬT (pion/turn v5) trong tiến trình, xác thực REST bằng cùng khoá (y như coturn use-auth-secret),
// nghe trên IP LAN (cbrtc lọc loopback nên ứng viên relay gắn vào IP LAN — máy chủ TURN phải tới được từ đó).
func startTURN(t *testing.T, ip net.IP, key string) (string, *turn.Server) {
	t.Helper()
	pc, err := net.ListenPacket("udp4", net.JoinHostPort(ip.String(), "0"))
	if err != nil {
		t.Fatal(err)
	}
	s, err := turn.NewServer(turn.ServerConfig{
		Realm:       "cloudblue",
		AuthHandler: turn.LongTermTURNRESTAuthHandler(key, nil),
		PacketConnConfigs: []turn.PacketConnConfig{{
			PacketConn:            pc,
			RelayAddressGenerator: &turn.RelayAddressGeneratorStatic{RelayAddress: ip, Address: ip.String()},
		}},
	})
	if err != nil {
		pc.Close()
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = s.Close() })
	return fmt.Sprintf("turn:%s:%d?transport=udp", ip, pc.LocalAddr().(*net.UDPAddr).Port), s
}

// onlyConn: cổng UDP của "khách 4G" giả — chỉ gửi / nhận với các địa chỉ cho phép (địa chỉ relay TURN của máy chủ). Máy chủ sau NAT,
// khách không tới thẳng được → mọi cặp ứng viên không qua TURN (host qua UDP mux, srflx) đều chết. (pion chỉ đi đường tắt
// ReadFromAddrPort / WriteToAddrPort khi conn đúng là *net.UDPConn → bọc thế này thì mọi gói đều qua ReadFrom / WriteTo dưới đây.)
type onlyConn struct {
	net.PacketConn
	mu    sync.Mutex
	allow map[string]bool
}

func (o *onlyConn) ok(a net.Addr) bool {
	o.mu.Lock()
	defer o.mu.Unlock()
	return a != nil && o.allow[a.String()]
}

func (o *onlyConn) setAllow(addrs []string) {
	o.mu.Lock()
	defer o.mu.Unlock()
	o.allow = map[string]bool{}
	for _, a := range addrs {
		o.allow[a] = true
	}
}

func (o *onlyConn) ReadFrom(p []byte) (int, net.Addr, error) {
	for {
		n, a, err := o.PacketConn.ReadFrom(p)
		if err != nil || o.ok(a) {
			return n, a, err
		}
	}
}

func (o *onlyConn) WriteTo(p []byte, a net.Addr) (int, error) {
	if !o.ok(a) {
		return len(p), nil
	}
	return o.PacketConn.WriteTo(p, a)
}

// testSrv: cbrtc cấu hình Y NHƯ main() (setup: UDP mux 1 cổng · chỉ UDP4 · lọc card / IP), không STUN (bài thử không ra Internet),
// đường nội bộ là net.Pipe + serve() thật (bài thử đóng vai bluestream).
type testSrv struct {
	srv *server
	bs  net.Conn // đầu "bluestream"
	rx  *ctlRx
}

func newTestSrv(t *testing.T) *testSrv {
	t.Helper()
	conn, err := net.ListenUDP("udp4", &net.UDPAddr{})
	if err != nil {
		t.Fatal(err)
	}
	dm := ice.NewUDPMuxDefault(ice.UDPMuxParams{UDPConn: conn})
	mux := &fmux{UDPMuxDefault: dm, addrs: goodAddrs(dm.GetListenAddresses())}
	c1, c2 := net.Pipe()
	srv := &server{ctl: &ctl{c: c1, w: bufio.NewWriter(c1)}, sessions: map[uint32]*sess{}}
	srv.setup(mux, nil, nil)
	go srv.serve(bufio.NewReader(c1))
	ts := &testSrv{srv: srv, bs: c2, rx: newCtlRx(c2)}
	t.Cleanup(func() {
		srv.closeAll()
		c1.Close()
		c2.Close()
		time.Sleep(50 * time.Millisecond) // pc.Close() chạy nền
		_ = dm.Close()
	})
	return ts
}

// conf: bluestream gửi T_CONF (sid 0) rồi chờ cbrtc áp dụng.
func (ts *testSrv) conf(t *testing.T, url, key string) {
	t.Helper()
	b, _ := json.Marshal(map[string]string{"turn": url, "key": key})
	writeFrame(t, ts.bs, tConf, 0, b)
	deadline := time.Now().Add(2 * time.Second)
	for {
		c := ts.srv.turnC.Load()
		if (url == "" && c == nil) || (c != nil && c.url == url) {
			return
		}
		if time.Now().After(deadline) {
			t.Fatal("cbrtc không áp dụng T_CONF")
		}
		time.Sleep(5 * time.Millisecond)
	}
}

// offer: gửi T_OFFER, trả SDP answer + thời gian từ lúc gửi tới lúc có answer.
func (ts *testSrv) offer(t *testing.T, sid uint32, sdp string) (string, time.Duration) {
	t.Helper()
	b, _ := json.Marshal(map[string]any{"sdp": sdp, "kbps": 3000})
	t0 := time.Now()
	writeFrame(t, ts.bs, tOffer, sid, b)
	j, ok := ts.rx.nextJSON(t, tAnswer, sid, 10*time.Second)
	el := time.Since(t0)
	if !ok {
		t.Fatalf("phiên %d: cbrtc không trả answer", sid)
	}
	ans, _ := j["sdp"].(string)
	if ans == "" {
		t.Fatalf("phiên %d: answer lỗi: %v", sid, j["err"])
	}
	return ans, el
}

// newOfferer: bên đề nghị pion giống trình duyệt (H.264, chỉ nhận hình) + kênh gói RTP tới nơi.
// via != nil: mọi gói ICE của bên đề nghị đi qua 1 cổng UDP này (UDP mux, chỉ UDP4) — để lọc như khách 4G sau NAT.
func newOfferer(t *testing.T, via net.PacketConn) (*webrtc.PeerConnection, chan *rtp.Packet) {
	t.Helper()
	m := &webrtc.MediaEngine{}
	if err := m.RegisterCodec(webrtc.RTPCodecParameters{RTPCodecCapability: webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
		SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e01f"}, PayloadType: 102}, webrtc.RTPCodecTypeVideo); err != nil {
		t.Fatal(err)
	}
	var se webrtc.SettingEngine
	if via != nil {
		om := ice.NewUDPMuxDefault(ice.UDPMuxParams{UDPConn: via})
		t.Cleanup(func() { _ = om.Close() })
		se.SetICEUDPMux(om)
		se.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	}
	pc, err := webrtc.NewAPI(webrtc.WithMediaEngine(m), webrtc.WithSettingEngine(se)).NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = pc.Close() })
	if _, err := pc.AddTransceiverFromKind(webrtc.RTPCodecTypeVideo, webrtc.RTPTransceiverInit{Direction: webrtc.RTPTransceiverDirectionRecvonly}); err != nil {
		t.Fatal(err)
	}
	pktCh := make(chan *rtp.Packet, 4)
	pc.OnTrack(func(tr *webrtc.TrackRemote, _ *webrtc.RTPReceiver) {
		for {
			p, _, err := tr.ReadRTP()
			if err != nil {
				return
			}
			select {
			case pktCh <- p:
			default:
			}
		}
	})
	return pc, pktCh
}

func offerSDP(t *testing.T, pc *webrtc.PeerConnection) string {
	t.Helper()
	offer, err := pc.CreateOffer(nil)
	if err != nil {
		t.Fatal(err)
	}
	g := webrtc.GatheringCompletePromise(pc)
	if err := pc.SetLocalDescription(offer); err != nil {
		t.Fatal(err)
	}
	<-g
	return pc.LocalDescription().SDP
}

var relayRx = regexp.MustCompile(`(?mi)^a=candidate:\S+ \d+ udp (\d+) (\S+) (\d+) typ relay\b`)

// ---------------- bài thử ----------------

// Mật khẩu REST: khớp HMAC-SHA1 tự tính + khớp bộ xác thực TURN REST của pion/turn (cùng cách coturn use-auth-secret).
func TestTurnCredHMAC(t *testing.T) {
	key := testKey(t)
	now := time.Unix(1_800_000_000, 0)
	user, pass := turnCred(key, now)
	if user != "1800604800:cb" {
		t.Fatalf("username = %q, cần \"<unix now+7 ngày>:cb\" = 1800604800:cb", user)
	}
	m := hmac.New(sha1.New, []byte(key))
	m.Write([]byte(user))
	if want := base64.StdEncoding.EncodeToString(m.Sum(nil)); pass != want {
		t.Fatal("credential không khớp base64(HMAC-SHA1(khoá ASCII, username))")
	}
	if u2, p2 := turnCred(strings.ToUpper(key), now); u2 != user || p2 == pass {
		t.Fatal("khoá dùng NGUYÊN chuỗi (coturn static-auth-secret) — đổi hoa / thường phải ra mật khẩu khác")
	}
	// máy chủ TURN REST (pion/turn) chấp nhận: khoá MD5(user:realm:pass) nó tính = khoá từ mật khẩu cbrtc
	user, pass = turnCred(key, time.Now())
	_, k, ok := turn.LongTermTURNRESTAuthHandler(key, nil)(&turn.RequestAttributes{Username: user, Realm: "cloudblue"})
	if !ok || !bytes.Equal(k, turn.GenerateAuthKey(user, "cloudblue", pass)) {
		t.Fatal("máy chủ TURN REST không chấp nhận mật khẩu cbrtc")
	}
	if exp, _ := strconv.ParseInt(strings.TrimSuffix(user, ":cb"), 10, 64); exp-time.Now().Unix() < 7*86400-60 || exp-time.Now().Unix() > 7*86400+60 {
		t.Fatalf("hạn mật khẩu phải ~7 ngày, được %d giây", exp-time.Now().Unix())
	}
}

// Kiểm / từ chối T_CONF sai (hàm thuần). Địa chỉ dùng tên miền dành riêng cho tài liệu (không IP thật).
func TestTurnConfParse(t *testing.T) {
	key := strings.Repeat("ab", 20)
	long := "turn:vps.example.net:3478?transport=udp"
	long = strings.Replace(long, "vps", strings.Repeat("v", turnMaxURL-len(long)+3), 1) // đúng 200 ký tự
	if len(long) != turnMaxURL {
		t.Fatalf("dựng sai URL dài: %d", len(long))
	}
	cases := []struct {
		name, turn, key string
		ok, off         bool
		host            string
	}{
		{"hợp lệ", "turn:vps.example.net:3478?transport=udp", key, true, false, "vps.example.net"},
		{"không ghi cổng → 3478", "turn:vps.example.net", key, true, false, "vps.example.net"},
		{"khoá hex hoa", "turn:vps.example.net:3478?transport=udp", strings.ToUpper(key), true, false, "vps.example.net"},
		{"khoá 16", "turn:vps.example.net:3478", strings.Repeat("a", 16), true, false, "vps.example.net"},
		{"khoá 128", "turn:vps.example.net:3478", strings.Repeat("0", 128), true, false, "vps.example.net"},
		{"URL dài đúng 200", long, key, true, false, ""},
		{"rỗng = tắt", "", "", true, true, ""},
		{"rỗng = tắt (kèm khoá)", "", key, true, true, ""},
		{"URL dài 201", long + "x", key, false, false, ""},
		{"turns:", "turns:vps.example.net:5349", key, false, false, ""},
		{"stun:", "stun:vps.example.net:3478", key, false, false, ""},
		{"http:", "http://vps.example.net:3478", key, false, false, ""},
		{"thiếu máy", "turn:", key, false, false, ""},
		{"cổng 0", "turn:vps.example.net:0?transport=udp", key, false, false, ""},
		{"cổng 70000", "turn:vps.example.net:70000", key, false, false, ""},
		{"cổng chữ", "turn:vps.example.net:abc", key, false, false, ""},
		{"transport lạ", "turn:vps.example.net:3478?transport=sctp", key, false, false, ""},
		{"khoá rỗng", "turn:vps.example.net:3478", "", false, false, ""},
		{"khoá 15", "turn:vps.example.net:3478", strings.Repeat("a", 15), false, false, ""},
		{"khoá 129", "turn:vps.example.net:3478", strings.Repeat("a", 129), false, false, ""},
		{"khoá không hex", "turn:vps.example.net:3478", strings.Repeat("g", 40), false, false, ""},
		{"khoá có cách", "turn:vps.example.net:3478", strings.Repeat("a", 20) + " " + strings.Repeat("b", 19), false, false, ""},
	}
	for _, c := range cases {
		got, err := parseTurn(c.turn, c.key)
		if (err == nil) != c.ok {
			t.Fatalf("%s: lỗi = %v, cần hợp lệ = %v", c.name, err, c.ok)
		}
		if err != nil {
			if strings.Contains(err.Error(), c.key) && c.key != "" {
				t.Fatalf("%s: lỗi lộ khoá", c.name)
			}
			continue
		}
		if c.off != (got == nil) {
			t.Fatalf("%s: tắt = %v, cần %v", c.name, got == nil, c.off)
		}
		if got != nil && c.host != "" && got.host != c.host {
			t.Fatalf("%s: host = %q, cần %q", c.name, got.host, c.host)
		}
	}
}

// T_CONF đi qua đường nội bộ thật (serve): bật · gửi lại y hệt không ghi lại · sai thì bỏ qua (giữ cấu hình cũ, ghi 1 dòng, KHÔNG lộ khoá)
// · không có trường "turn" thì không đổi · rỗng = tắt. HELLO có caps.
func TestTurnConfViaCtl(t *testing.T) {
	logs := captureLog(t)
	ts := newTestSrv(t)
	go ts.srv.hello()
	h, ok := ts.rx.nextJSON(t, tHello, 0, 2*time.Second)
	if !ok || h["ver"] != VER {
		t.Fatalf("HELLO sai: %v", h)
	}
	cs, _ := h["caps"].([]any)
	if fmt.Sprint(cs) != "[turn cong path vpsrelay multiice infast]" {
		t.Fatalf("HELLO caps = %v, cần [turn cong path vpsrelay multiice infast]", cs)
	}

	key, key2 := testKey(t), testKey(t)
	ts.conf(t, "turn:vps.example.net:3478?transport=udp", key)
	ts.conf(t, "turn:vps.example.net:3478?transport=udp", key) // y hệt → không ghi lại
	bad := []string{
		`{"turn":"turn:vps.example.net:3478","key":"` + key2[:15] + `"}`, // khoá ngắn
		`{"turn":"turns:vps.example.net:5349","key":"` + key2 + `"}`,
		`{"turn":"turn:vps.example.net:3478","key":"` + strings.Repeat("x", 40) + `"}`,
		`{"turn":123}`,
		`không phải JSON ` + key2,
		`{"key":"` + key2 + `"}`, // không có "turn" → không đổi, không ghi
	}
	for _, b := range bad {
		writeFrame(t, ts.bs, tConf, 0, []byte(b))
	}
	// rào: 1 lệnh hợp lệ khác — serve xử lý theo thứ tự nên khi nó có hiệu lực, các lệnh sai đã xử lý xong
	ts.conf(t, "turn:relay.example.net:3478?transport=udp", key2)
	ts.conf(t, "", "")
	ts.conf(t, "", "") // tắt lần 2 → không ghi lại
	out := logs.String()
	if n := strings.Count(out, "TURN: bật vps.example.net"); n != 1 {
		t.Fatalf("\"TURN: bật\" của cấu hình đầu phải ghi đúng 1 lần (gửi lại y hệt không ghi), được %d:\n%s", n, out)
	}
	if n := strings.Count(out, "T_CONF sai"); n != 5 {
		t.Fatalf("5 lệnh sai → 5 dòng \"T_CONF sai\", được %d:\n%s", n, out)
	}
	if !strings.Contains(out, "TURN: bật relay.example.net") || strings.Count(out, "TURN: tắt") != 1 {
		t.Fatalf("thiếu / thừa dòng bật / tắt:\n%s", out)
	}
	if strings.Contains(out, key) || strings.Contains(out, key2) || strings.Contains(out, key2[:15]) {
		t.Fatal("nhật ký lộ khoá TURN")
	}
}

// Tạm bỏ / đặt lại (đồng hồ giả): hỏng 1 lần rồi được → đặt lại · 2 lần liền → tạm bỏ 5 phút (ghi 1 dòng, kết quả muộn không tính)
// · được → bỏ tạm bỏ · gửi lại y hệt giữ tạm bỏ · cấu hình mới thử lại ngay · kết quả của cấu hình cũ không tính.
func TestTurnPauseState(t *testing.T) {
	logs := captureLog(t)
	s := &server{sessions: map[uint32]*sess{}}
	c1, _ := parseTurn("turn:vps.example.net:3478", strings.Repeat("ab", 20))
	s.turnSet(c1)
	now := time.Unix(1_900_000_000, 0)
	if s.turnPick(now) != c1 {
		t.Fatal("vừa bật phải dùng TURN")
	}
	s.turnDone(c1, false, now)
	s.turnDone(c1, true, now)
	s.turnDone(c1, false, now)
	if s.turnPick(now) != c1 {
		t.Fatal("hỏng – được – hỏng: chưa phải 2 lần LIỀN → vẫn dùng")
	}
	s.turnDone(c1, false, now)
	if s.turnPick(now) != nil || s.turnPick(now.Add(turnPause-time.Second)) != nil {
		t.Fatal("2 lần hỏng liền → tạm bỏ 5 phút")
	}
	s.turnDone(c1, false, now.Add(time.Second)) // phiên mở trước khi tạm bỏ báo muộn
	s.turnDone(c1, false, now.Add(2*time.Second))
	if n := strings.Count(logs.String(), "tạm bỏ"); n != 1 {
		t.Fatalf("tạm bỏ phải ghi đúng 1 dòng, được %d", n)
	}
	if s.turnPick(now.Add(turnPause+time.Second)) != c1 {
		t.Fatal("hết 5 phút → dùng lại")
	}
	s.turnDone(c1, true, now.Add(3*time.Second))
	if s.turnPick(now.Add(3*time.Second)) != c1 {
		t.Fatal("phiên có relay → bỏ tạm bỏ")
	}
	s.turnDone(c1, false, now)
	s.turnDone(c1, false, now)
	same, _ := parseTurn("turn:vps.example.net:3478", strings.Repeat("ab", 20))
	s.turnSet(same)
	if s.turnPick(now) != nil {
		t.Fatal("gửi lại cấu hình y hệt không được xoá tạm bỏ")
	}
	c2, _ := parseTurn("turn:relay.example.net:3478", strings.Repeat("cd", 20))
	s.turnSet(c2)
	if s.turnPick(now) != c2 {
		t.Fatal("cấu hình mới → thử lại ngay")
	}
	s.turnDone(c1, false, now)
	s.turnDone(c1, false, now)
	if s.turnPick(now) != c2 {
		t.Fatal("kết quả của cấu hình cũ không được tính")
	}
	s.turnSet(nil)
	if s.turnPick(now) != nil {
		t.Fatal("tắt → không dùng")
	}
	if ice := s.iceFor(nil, now); len(ice) != 0 {
		t.Fatalf("không TURN, không STUN → ICEServers rỗng, được %v", ice)
	}
	ice := s.iceFor(c2, now)
	if len(ice) != 1 || ice[0].URLs[0] != c2.url || ice[0].Username == "" || ice[0].Credential == "" {
		t.Fatalf("TURN trong ICEServers sai: %+v", ice)
	}
}

func TestPathKind(t *testing.T) {
	cases := []struct {
		local  webrtc.ICECandidateType
		remote string
		want   string
	}{
		{webrtc.ICECandidateTypeRelay, "198.51.100.20", "turn"},
		{webrtc.ICECandidateTypeRelay, "127.0.0.1", "turn"},
		{webrtc.ICECandidateTypeHost, "127.0.0.1", "frp"},
		{webrtc.ICECandidateTypeHost, "127.3.2.1", "frp"},
		{webrtc.ICECandidateTypeHost, "198.51.100.20", "direct"},
		{webrtc.ICECandidateTypeSrflx, "10.0.0.5", "direct"},
		{webrtc.ICECandidateTypeHost, "abc.local", "direct"},
	}
	for _, c := range cases {
		if got := pathKind(c.local, c.remote); got != c.want {
			t.Fatalf("pathKind(%v, %s) = %q, cần %q", c.local, c.remote, got, c.want)
		}
	}
	if (&sess{}).path() != "" {
		t.Fatal("phiên chưa có sender → path rỗng")
	}
}

// bluestream cũ (không gửi T_CONF): answer KHÔNG có relay, ra ngay như 10.12a.
func TestTurnOffLikeBefore(t *testing.T) {
	ts := newTestSrv(t)
	pc, _ := newOfferer(t, nil)
	ans, el := ts.offer(t, 1, offerSDP(t, pc))
	if hasRelay(ans) {
		t.Fatal("chưa T_CONF mà answer có relay")
	}
	if el > time.Second {
		t.Fatalf("không TURN / STUN thì answer phải ra ngay, mất %v", el)
	}
}

// KIỂM CHỨNG pion v4 (ice v4.4.10 / webrtc v4.2.29) vẫn gom relay khi đã SetICEUDPMux + chỉ UDP4 (cbrtc đúng cấu hình main): answer có
// "typ relay" (priority > 1000) và 1 "khách 4G" pion CHỈ tới được địa chỉ relay (máy chủ sau NAT) vẫn nối được → path "turn"
// (STATS + phiên) · gói RTP tới nơi qua TURN.
func TestTurnRelayEndToEnd(t *testing.T) {
	ip := lanIP(t)
	key := testKey(t)
	logs := captureLog(t)
	url, tsrv := startTURN(t, ip, key)
	ts := newTestSrv(t)
	ts.conf(t, url, key)

	oc, err := net.ListenPacket("udp4", net.JoinHostPort(ip.String(), "0"))
	if err != nil {
		t.Fatal(err)
	}
	only := &onlyConn{PacketConn: oc}
	pc, pktCh := newOfferer(t, only)
	ans, el := ts.offer(t, 21, offerSDP(t, pc))
	if !hasRelay(ans) {
		t.Fatalf("đã T_CONF mà answer không có ứng viên relay (mất %v)", el)
	}
	var relays []string
	seen := map[string]bool{}
	for _, m := range relayRx.FindAllStringSubmatch(ans, -1) { // pion ghi mỗi ứng viên 2 dòng (thành phần 1 + 2)
		prio, _ := strconv.ParseUint(m[1], 10, 32)
		if prio <= 1000 {
			t.Fatalf("priority relay %d phải > 1000 (bluestream hạ cbvps xuống 1000)", prio)
		}
		if a := net.JoinHostPort(m[2], m[3]); !seen[a] {
			seen[a] = true
			relays = append(relays, a)
			t.Logf("answer sau %v · priority ứng viên relay UDP của pion = %d", el.Round(time.Millisecond), prio)
		}
	}
	if len(relays) == 0 {
		t.Fatal("không đọc được dòng ứng viên relay UDP")
	}
	if tsrv.AllocationCount() < 1 {
		t.Fatal("máy chủ TURN không có cấp phát nào")
	}
	only.setAllow(relays) // khách chỉ nói chuyện được với địa chỉ relay trên "VPS"
	if err := pc.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: ans}); err != nil {
		t.Fatal(err)
	}
	ts.srv.mu.Lock()
	ss := ts.srv.sessions[21]
	ts.srv.mu.Unlock()
	if ss == nil {
		t.Fatal("không có phiên 21")
	}
	deadline := time.Now().Add(15 * time.Second)
	for !ss.ready.Load() {
		if time.Now().After(deadline) {
			t.Fatal("không nối được qua TURN trong 15 giây")
		}
		time.Sleep(20 * time.Millisecond)
	}
	if p := ss.path(); p != "turn" {
		t.Fatalf("khách không tới thẳng được → phải đi TURN, path = %q", p)
	}
	gotPath := ""
	for end := time.Now().Add(4 * time.Second); time.Now().Before(end) && gotPath != "turn"; {
		if j, ok := ts.rx.nextJSON(t, tStats, 21, 1500*time.Millisecond); ok {
			gotPath, _ = j["path"].(string)
		}
	}
	if gotPath != "turn" {
		t.Fatalf("STATS path = %q, cần \"turn\"", gotPath)
	}
	body := make([]byte, 9, 9+4000)
	body[0] = 1
	var got *rtp.Packet
	for i := 0; i < 50 && got == nil; i++ {
		binary.BigEndian.PutUint64(body[1:9], uint64(1_000_000+i*16_667))
		ts.srv.au(21, append(body[:9:9], makeFakeH264(3000)...))
		select {
		case got = <-pktCh:
		case <-time.After(100 * time.Millisecond):
		}
	}
	if got == nil {
		t.Fatal("bên nhận không thấy gói RTP nào qua TURN")
	}
	if strings.Contains(logs.String(), key) {
		t.Fatal("nhật ký lộ khoá TURN")
	}
}

// TURN không tới được (cổng đóng): answer vẫn ra trong ~1,5 s (trần chờ gom), không có relay · 2 lần liền → tạm bỏ (ghi 1 dòng) →
// phiên thứ 3 không dùng TURN, answer ra ngay · gửi lại y hệt vẫn tạm bỏ · cấu hình mới thử lại ngay.
func TestTurnDeadPauses(t *testing.T) {
	ip := lanIP(t)
	key := testKey(t)
	logs := captureLog(t)
	l, err := net.ListenPacket("udp4", net.JoinHostPort(ip.String(), "0"))
	if err != nil {
		t.Fatal(err)
	}
	url := fmt.Sprintf("turn:%s:%d?transport=udp", ip, l.LocalAddr().(*net.UDPAddr).Port)
	l.Close() // cổng đóng
	ts := newTestSrv(t)
	ts.conf(t, url, key)
	for i := uint32(1); i <= 3; i++ {
		pc, _ := newOfferer(t, nil)
		ans, el := ts.offer(t, i, offerSDP(t, pc))
		t.Logf("phiên %d: answer sau %v", i, el.Round(time.Millisecond))
		if hasRelay(ans) {
			t.Fatalf("phiên %d: TURN chết mà answer có relay", i)
		}
		switch i {
		case 1, 2:
			if el < 1200*time.Millisecond || el > 2500*time.Millisecond {
				t.Fatalf("phiên %d: TURN chết → answer ra đúng trần chờ gom ~1,5 s, mất %v", i, el)
			}
		case 3:
			if el > time.Second {
				t.Fatalf("TURN đã tạm bỏ → answer phải ra ngay, mất %v", el)
			}
		}
	}
	out := logs.String()
	if strings.Count(out, "tạm bỏ") != 1 {
		t.Fatalf("tạm bỏ TURN phải ghi đúng 1 dòng:\n%s", out)
	}
	if strings.Contains(out, key) {
		t.Fatal("nhật ký lộ khoá TURN")
	}
	ts.conf(t, url, key) // gửi lại y hệt
	if ts.srv.turnPick(time.Now()) != nil {
		t.Fatal("gửi lại y hệt không được xoá tạm bỏ")
	}
	url2 := strings.Replace(url, "?transport=udp", "", 1)
	ts.conf(t, url2, key)
	if c := ts.srv.turnPick(time.Now()); c == nil || c.url != url2 {
		t.Fatal("cấu hình mới → thử lại ngay")
	}
}

// 13/12b · #143: khách 4G/5G (offer "vps": true) khi có TURN VPS (T_CONF turn_vps/key_vps) → ép đi relay qua TURN VPS
// (ICETransportPolicyRelay, kể cả khi đường P2P trực tiếp thông 100% — né tuyến bóp QoS Viettel 4G/5G ↔ FPT nhà);
// khách Wi-Fi ("vps": false) vẫn đi direct (0 tốn băng thông VPS); TURN VPS chết → tự lùi êm về P2P.
func TestVPSRelayPolicy4G(t *testing.T) {
	ip := lanIP(t)
	key := testKey(t)
	url, tsrv := startTURN(t, ip, key)
	ts := newTestSrv(t)

	// Gửi T_CONF chỉ cài TURN VPS (turn_vps), không đụng turn thường
	b, _ := json.Marshal(map[string]string{"turn_vps": url, "key_vps": key})
	writeFrame(t, ts.bs, tConf, 0, b)
	deadline := time.Now().Add(2 * time.Second)
	for {
		if c := ts.srv.turnVPSC.Load(); c != nil && c.url == url {
			break
		}
		if time.Now().After(deadline) {
			t.Fatal("cbrtc không áp dụng turn_vps")
		}
		time.Sleep(5 * time.Millisecond)
	}

	offerOpt := func(sid uint32, sdp string, vps bool) map[string]any {
		t.Helper()
		m := map[string]any{"sdp": sdp, "kbps": 1500}
		if vps {
			m["vps"] = true
		}
		raw, _ := json.Marshal(m)
		writeFrame(t, ts.bs, tOffer, sid, raw)
		j, ok := ts.rx.nextJSON(t, tAnswer, sid, 10*time.Second)
		if !ok {
			t.Fatalf("phiên %d: không có answer", sid)
		}
		return j
	}
	waitReady := func(sid uint32) *sess {
		t.Helper()
		dl := time.Now().Add(10 * time.Second)
		for {
			ts.srv.mu.Lock()
			ss := ts.srv.sessions[sid]
			ts.srv.mu.Unlock()
			if ss != nil && ss.ready.Load() {
				return ss
			}
			if time.Now().After(dl) {
				t.Fatalf("phiên %d: không nối xong trong 10 giây", sid)
			}
			time.Sleep(20 * time.Millisecond)
		}
	}

	// 1. Khách Wi-Fi (vps: false) → đi direct, không tốn TURN VPS
	pcWifi, _ := newOfferer(t, nil)
	jWifi := offerOpt(31, offerSDP(t, pcWifi), false)
	ansWifi, _ := jWifi["sdp"].(string)
	if hasRelay(ansWifi) {
		t.Fatal("phiên Wi-Fi không xin vps mà answer lại có relay")
	}
	if err := pcWifi.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: ansWifi}); err != nil {
		t.Fatal(err)
	}
	if p := waitReady(31).path(); p != "direct" {
		t.Fatalf("phiên Wi-Fi phải đi direct, got %q", p)
	}

	// 2. Khách 4G/5G (vps: true) — đường P2P vẫn thông 100%, nhưng cbrtc ép ICETransportPolicyRelay → đi "turn" qua VPS
	pc4g, _ := newOfferer(t, nil)
	j4g := offerOpt(32, offerSDP(t, pc4g), true)
	ans4g, _ := j4g["sdp"].(string)
	if v, _ := j4g["vps"].(bool); !v {
		t.Fatalf("answer 4G/5G phải báo vps=true: %v", j4g)
	}
	if !hasRelay(ans4g) {
		t.Fatal("answer 4G/5G phải có ứng viên relay")
	}
	if strings.Contains(ans4g, " typ host") || strings.Contains(ans4g, " typ srflx") {
		t.Fatalf("answer relay-only không được chứa host/srflx:\n%s", ans4g)
	}
	if err := pc4g.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: ans4g}); err != nil {
		t.Fatal(err)
	}
	if p := waitReady(32).path(); p != "turn" {
		t.Fatalf("phiên 4G/5G xin vps phải đi TURN, got %q", p)
	}
	if tsrv.AllocationCount() < 1 {
		t.Fatal("TURN VPS phải có cấp phát")
	}

	// 3. TURN VPS chết → phiên 4G/5G tự lùi êm về P2P (direct), không lỗi
	l, err := net.ListenPacket("udp4", net.JoinHostPort(ip.String(), "0"))
	if err != nil {
		t.Fatal(err)
	}
	deadURL := fmt.Sprintf("turn:%s:%d?transport=udp", ip, l.LocalAddr().(*net.UDPAddr).Port)
	l.Close()
	b2, _ := json.Marshal(map[string]string{"turn_vps": deadURL, "key_vps": key})
	writeFrame(t, ts.bs, tConf, 0, b2)
	dl2 := time.Now().Add(2 * time.Second)
	for {
		if c := ts.srv.turnVPSC.Load(); c != nil && c.url == deadURL {
			break
		}
		if time.Now().After(dl2) {
			t.Fatal("không đổi được turn_vps")
		}
		time.Sleep(5 * time.Millisecond)
	}
	pcFb, _ := newOfferer(t, nil)
	jFb := offerOpt(33, offerSDP(t, pcFb), true)
	ansFb, _ := jFb["sdp"].(string)
	if v, _ := jFb["vps"].(bool); v {
		t.Fatal("TURN VPS chết → phải lùi về P2P (vps=false)")
	}
	if err := pcFb.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: ansFb}); err != nil {
		t.Fatal(err)
	}
	if p := waitReady(33).path(); p != "direct" {
		t.Fatalf("TURN VPS chết → phải lùi êm về direct, got %q", p)
	}
}

// 14/12a · #144: kiểm ice_extra (Cloudflare Realtime TURN) + turn_tls + DataChannel "in_fast" (unordered cho vuốt/kéo 4G/5G).
func TestMultiICEAndInFastDC(t *testing.T) {
	ip := lanIP(t)
	key := testKey(t)
	turnURL, tsrv := startTURN(t, ip, key)
	ts := newTestSrv(t)

	// 1. parseTurnTLS chấp nhận turns:5349 và turn:...transport=tcp; từ chối URL rỗng/sai
	if c, err := parseTurnTLS("turns:r1.cloudblue.vn:5349?transport=tcp", key); err != nil || c == nil || c.host != "r1.cloudblue.vn" {
		t.Fatalf("parseTurnTLS turns: lỗi %v / %+v", err, c)
	}
	if _, err := parseTurnTLS("http://bad", key); err == nil {
		t.Fatal("parseTurnTLS phải từ chối http://")
	}

	// 2. Cấu hình ice_extra (giống Cloudflare Realtime TURN API trả về) + mở phiên vps=true → phải đi TURN dù turn_vps rỗng
	user, pass := turnCred(key, time.Now())
	cfgB, _ := json.Marshal(map[string]any{
		"ice_extra": []map[string]any{{
			"urls":       []string{turnURL},
			"username":   user,
			"credential": pass,
		}},
	})
	writeFrame(t, ts.bs, tConf, 0, cfgB)
	dl := time.Now().Add(2 * time.Second)
	for ts.srv.cfICE.Load() == nil {
		if time.Now().After(dl) {
			t.Fatal("không nạp được ice_extra")
		}
		time.Sleep(5 * time.Millisecond)
	}

	// Tạo client có cả DataChannel "in" (ordered) và "in_fast" (unordered, maxRetransmits=0)
	pc, _ := newOfferer(t, nil)
	ord := false
	mr := uint16(0)
	dcFast, err := pc.CreateDataChannel("in_fast", &webrtc.DataChannelInit{Ordered: &ord, MaxRetransmits: &mr})
	if err != nil {
		t.Fatal(err)
	}
	b, _ := json.Marshal(map[string]any{"sdp": offerSDP(t, pc), "kbps": 1500, "vps": true})
	writeFrame(t, ts.bs, tOffer, 41, b)
	j, ok := ts.rx.nextJSON(t, tAnswer, 41, 5*time.Second)
	if !ok || j["err"] != nil {
		t.Fatalf("answer multi-ice lỗi: %v", j)
	}
	if v, _ := j["vps"].(bool); !v {
		t.Fatalf("ice_extra phải bật vps=true: %v", j)
	}
	ans, _ := j["sdp"].(string)
	if !hasRelay(ans) {
		t.Fatalf("answer ice_extra phải có ứng viên relay:\n%s", ans)
	}
	if err := pc.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: ans}); err != nil {
		t.Fatal(err)
	}
	// Chờ dcFast mở rồi gửi 1 gói chạm MOVE giả qua in_fast → cbrtc phải đẩy tIn lên bluestream
	opened := make(chan struct{})
	dcFast.OnOpen(func() { close(opened) })
	select {
	case <-opened:
	case <-time.After(6 * time.Second):
		t.Fatal("DataChannel in_fast không mở")
	}
	payload := []byte{0x10, 0x02, 0x01, 0x02, 0x03}
	if err := dcFast.Send(payload); err != nil {
		t.Fatal(err)
	}
	msg, ok := ts.rx.next(tIn, 41, 3*time.Second)
	if !ok || string(msg.body) != string(payload) {
		t.Fatalf("tIn từ in_fast sai: ok=%v body=%x", ok, msg.body)
	}
	if tsrv.AllocationCount() < 1 {
		t.Fatal("ice_extra TURN phải có cấp phát")
	}
}

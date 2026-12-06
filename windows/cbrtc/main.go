// cbrtc — đường hình UDP (WebRTC) cho CloudBlue. Chạy kèm bluestream.py trên mỗi máy chủ.
//
//	bluestream ──(127.0.0.1 TCP, khung [u32 len][u8 loại][u32 sid][dữ liệu])──► cbrtc ──(UDP 1 cổng, WebRTC)──► trình duyệt
//
// Hình H.264 lấy NGUYÊN từ bộ nén Android (scrcpy) → đóng gói RTP (không nén lại). Có NACK (gửi lại gói mất),
// ước lượng băng thông GCC (transport-cc), PLI → báo bluestream xin khung khoá. Kênh dữ liệu "in" chở thao tác
// chạm / phím y như trên WebSocket (bluestream xử lý chung một chỗ).
//
// Mọi khách dùng CHUNG 1 cổng UDP (ICE UDP mux) → chỉ cần mở 1 cổng ở modem (UPnP), giống cổng TCP đang dùng.
package main

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"os"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/pion/ice/v4"
	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/cc"
	"github.com/pion/interceptor/pkg/gcc"
	"github.com/pion/rtcp"
	"github.com/pion/webrtc/v4"
	"github.com/pion/webrtc/v4/pkg/media"
)

const VER = "06.12a"

// Loại khung trên đường nội bộ bluestream ↔ cbrtc
const (
	tAuth   = 0x00 // B→R: khoá nội bộ (CBRTC_KEY)
	tOffer  = 0x01 // B→R: JSON {sdp, kbps}
	tAU     = 0x02 // B→R: [u8 cờ: bit0 khoá][u64 pts µs][Annex-B]
	tClose  = 0x03 // B→R: đóng phiên
	tHello  = 0x80 // R→B: JSON {ver, udp}
	tAnswer = 0x81 // R→B: JSON {sdp} hoặc {err}
	tState  = 0x82 // R→B: JSON {s}
	tPLI    = 0x83 // R→B: trình duyệt xin khung khoá
	tStats  = 0x84 // R→B: JSON {bwe, rtt, loss, lost, nack, pli, kbps}
	tIn     = 0x85 // R→B: 1 tin nhắn thao tác từ kênh "in" (y như khung WebSocket: [u8 loại][dữ liệu])
	maxBody = 8 << 20
)

var (
	ctlAddr = flag.String("ctl", "127.0.0.1:8190", "địa chỉ nội bộ cho bluestream")
	udpPort = flag.Int("udp", 8189, "cổng UDP dùng chung cho mọi khách")
	pubIPs  = flag.String("pub", "", "IP công cộng của máy chủ (cách nhau dấu phẩy) → báo cho khách làm ứng viên srflx")
	stunSrv = flag.String("stun", "stun:stun.l.google.com:19302,stun:stun.cloudflare.com:3478", "máy STUN")
	verbose = flag.Bool("v", false, "ghi log chi tiết")
	selfOff = flag.Bool("version", false, "in phiên bản rồi thoát")
)

func logf(f string, a ...any) { log.Printf(f, a...) }

// ---------------- đường nội bộ ----------------

type ctl struct {
	c  net.Conn
	mu sync.Mutex
	w  *bufio.Writer
}

func (x *ctl) send(t byte, sid uint32, body []byte) {
	x.mu.Lock()
	defer x.mu.Unlock()
	var h [9]byte
	binary.BigEndian.PutUint32(h[0:4], uint32(5+len(body)))
	h[4] = t
	binary.BigEndian.PutUint32(h[5:9], sid)
	x.c.SetWriteDeadline(time.Now().Add(5 * time.Second))
	if _, err := x.w.Write(h[:]); err != nil {
		return
	}
	if _, err := x.w.Write(body); err != nil {
		return
	}
	x.w.Flush()
}

func (x *ctl) sendJSON(t byte, sid uint32, v any) {
	b, _ := json.Marshal(v)
	x.send(t, sid, b)
}

func readFrame(r io.Reader) (byte, uint32, []byte, error) {
	var h [9]byte
	if _, err := io.ReadFull(r, h[:]); err != nil {
		return 0, 0, nil, err
	}
	n := binary.BigEndian.Uint32(h[0:4])
	if n < 5 || n > maxBody {
		return 0, 0, nil, fmt.Errorf("khung sai độ dài %d", n)
	}
	body := make([]byte, n-5)
	if _, err := io.ReadFull(r, body); err != nil {
		return 0, 0, nil, err
	}
	return h[4], binary.BigEndian.Uint32(h[5:9]), body, nil
}

// ---------------- phiên WebRTC ----------------

type sess struct {
	sid     uint32
	pc      *webrtc.PeerConnection
	track   *webrtc.TrackLocalStaticSample
	sender  *webrtc.RTPSender
	bwe     atomic.Value // cc.BandwidthEstimator
	ready   atomic.Bool  // đã nối xong (ICE + DTLS)
	keyed   atomic.Bool  // đã gửi khung khoá đầu tiên sau khi nối
	lastPts uint64
	closed  atomic.Bool
	pli     atomic.Int64
	nPLI    atomic.Int64
	lastPLI atomic.Int64 // unix ms
	bytes   atomic.Int64
}

type server struct {
	ctl      *ctl
	se       webrtc.SettingEngine
	ice      []webrtc.ICEServer
	mu       sync.Mutex
	sessions map[uint32]*sess
}

func h264Codecs() []webrtc.RTPCodecParameters {
	fb := []webrtc.RTCPFeedback{{Type: "goog-remb"}, {Type: "transport-cc"}, {Type: "ccm", Parameter: "fir"}, {Type: "nack"}, {Type: "nack", Parameter: "pli"}}
	mk := func(pt webrtc.PayloadType, plid string) webrtc.RTPCodecParameters {
		return webrtc.RTPCodecParameters{
			RTPCodecCapability: webrtc.RTPCodecCapability{
				MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
				SDPFmtpLine:  "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=" + plid,
				RTCPFeedback: fb,
			},
			PayloadType: pt,
		}
	}
	return []webrtc.RTPCodecParameters{mk(102, "42e01f"), mk(127, "42001f"), mk(123, "640032"), mk(125, "4d001f")}
}

// API riêng cho mỗi phiên (bộ ước lượng băng thông GCC gắn theo từng kết nối)
func (s *server) newAPI(kbps int, onBWE func(cc.BandwidthEstimator)) (*webrtc.API, error) {
	m := &webrtc.MediaEngine{}
	for _, c := range h264Codecs() {
		if err := m.RegisterCodec(c, webrtc.RTPCodecTypeVideo); err != nil {
			return nil, err
		}
	}
	ir := &interceptor.Registry{}
	init := kbps * 1000
	if init < 300_000 {
		init = 300_000
	}
	ccI, err := cc.NewInterceptor(func() (cc.BandwidthEstimator, error) {
		return gcc.NewSendSideBWE(
			gcc.SendSideBWEInitialBitrate(init),
			gcc.SendSideBWEMinBitrate(150_000),
			gcc.SendSideBWEMaxBitrate(30_000_000),
			gcc.SendSideBWEPacer(gcc.NewNoOpPacer()),
		)
	})
	if err != nil {
		return nil, err
	}
	ccI.OnNewPeerConnection(func(_ string, e cc.BandwidthEstimator) { onBWE(e) })
	ir.Add(ccI)
	if err := webrtc.ConfigureTWCCHeaderExtensionSender(m, ir); err != nil {
		return nil, err
	}
	if err := webrtc.RegisterDefaultInterceptors(m, ir); err != nil {
		return nil, err
	}
	return webrtc.NewAPI(webrtc.WithMediaEngine(m), webrtc.WithInterceptorRegistry(ir), webrtc.WithSettingEngine(s.se)), nil
}

type offerMsg struct {
	SDP  string `json:"sdp"`
	Kbps int    `json:"kbps"`
}

func (s *server) open(sid uint32, body []byte) {
	var o offerMsg
	if err := json.Unmarshal(body, &o); err != nil || !strings.HasPrefix(o.SDP, "v=0") || len(o.SDP) > 64000 {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "offer sai"})
		return
	}
	s.close(sid, "mở lại")
	ss := &sess{sid: sid}
	api, err := s.newAPI(o.Kbps, func(e cc.BandwidthEstimator) { ss.bwe.Store(e) })
	if err != nil {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "api: " + err.Error()})
		return
	}
	pc, err := api.NewPeerConnection(webrtc.Configuration{ICEServers: s.ice, BundlePolicy: webrtc.BundlePolicyMaxBundle})
	if err != nil {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "pc: " + err.Error()})
		return
	}
	ss.pc = pc
	track, err := webrtc.NewTrackLocalStaticSample(webrtc.RTPCodecCapability{
		MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
		SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e01f",
	}, "video", "cloudblue")
	if err != nil {
		pc.Close()
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "track: " + err.Error()})
		return
	}
	ss.track = track
	if err := pc.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeOffer, SDP: o.SDP}); err != nil {
		pc.Close()
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "remote: " + err.Error()})
		return
	}
	// AddTrack sau SetRemoteDescription → pion gắn vào transceiver video "recvonly" mà trình duyệt đã đề nghị
	sender, err := pc.AddTrack(track)
	if err != nil {
		pc.Close()
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "addtrack: " + err.Error()})
		return
	}
	ss.sender = sender
	pc.OnConnectionStateChange(func(st webrtc.PeerConnectionState) {
		s.ctl.sendJSON(tState, sid, map[string]string{"s": st.String()})
		switch st {
		case webrtc.PeerConnectionStateConnected:
			ss.ready.Store(true)
			s.askKey(ss) // nối xong → xin khung khoá để trình duyệt bắt đầu giải mã ngay
		case webrtc.PeerConnectionStateFailed, webrtc.PeerConnectionStateClosed:
			s.close(sid, st.String())
		}
	})
	pc.OnDataChannel(func(dc *webrtc.DataChannel) {
		if dc.Label() != "in" {
			return
		}
		dc.OnMessage(func(m webrtc.DataChannelMessage) {
			if len(m.Data) > 0 && len(m.Data) < 65536 && !ss.closed.Load() {
				s.ctl.send(tIn, sid, m.Data)
			}
		})
	})
	answer, err := pc.CreateAnswer(nil)
	if err != nil {
		pc.Close()
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "answer: " + err.Error()})
		return
	}
	gather := webrtc.GatheringCompletePromise(pc)
	if err := pc.SetLocalDescription(answer); err != nil {
		pc.Close()
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "local: " + err.Error()})
		return
	}
	select {
	case <-gather:
	case <-time.After(1500 * time.Millisecond): // STUN chậm → gửi luôn ứng viên đã có
	}
	s.mu.Lock()
	s.sessions[sid] = ss
	s.mu.Unlock()
	s.ctl.sendJSON(tAnswer, sid, map[string]string{"sdp": pc.LocalDescription().SDP})
	go s.rtcpLoop(ss)
	go s.statsLoop(ss)
	if *verbose {
		logf("phiên %d: đã trả lời", sid)
	}
}

func (s *server) askKey(ss *sess) {
	now := time.Now().UnixMilli()
	if now-ss.lastPLI.Load() < 300 {
		return
	}
	ss.lastPLI.Store(now)
	ss.keyed.Store(false)
	s.ctl.send(tPLI, ss.sid, nil)
}

func (s *server) rtcpLoop(ss *sess) {
	buf := make([]byte, 1500)
	for !ss.closed.Load() {
		n, _, err := ss.sender.Read(buf)
		if err != nil {
			return
		}
		pkts, err := rtcp.Unmarshal(buf[:n])
		if err != nil {
			continue
		}
		for _, p := range pkts {
			switch p.(type) {
			case *rtcp.PictureLossIndication, *rtcp.FullIntraRequest:
				ss.nPLI.Add(1)
				// trình duyệt mất khung không cứu được → cần khung khoá; nhưng KHÔNG bỏ khung đang gửi
				now := time.Now().UnixMilli()
				if now-ss.lastPLI.Load() >= 300 {
					ss.lastPLI.Store(now)
					s.ctl.send(tPLI, ss.sid, nil)
				}
			}
		}
	}
}

func (s *server) statsLoop(ss *sess) {
	t := time.NewTicker(time.Second)
	defer t.Stop()
	var lastBytes int64
	for range t.C {
		if ss.closed.Load() {
			return
		}
		st := map[string]any{}
		if e, ok := ss.bwe.Load().(cc.BandwidthEstimator); ok && e != nil {
			st["bwe"] = e.GetTargetBitrate() / 1000
		}
		b := ss.bytes.Load()
		st["kbps"] = (b - lastBytes) * 8 / 1000
		lastBytes = b
		for _, v := range ss.pc.GetStats() {
			switch x := v.(type) {
			case webrtc.RemoteInboundRTPStreamStats:
				st["rtt"] = int(x.RoundTripTime * 1000)
				st["loss"] = x.FractionLost
				st["lost"] = x.PacketsLost
			case webrtc.OutboundRTPStreamStats:
				st["nack"] = x.NACKCount
			}
		}
		st["pli"] = ss.nPLI.Load()
		s.ctl.sendJSON(tStats, ss.sid, st)
	}
}

func (s *server) au(sid uint32, body []byte) {
	if len(body) < 10 {
		return
	}
	s.mu.Lock()
	ss := s.sessions[sid]
	s.mu.Unlock()
	if ss == nil || !ss.ready.Load() || ss.closed.Load() {
		return
	}
	key := body[0]&1 == 1
	pts := binary.BigEndian.Uint64(body[1:9])
	data := body[9:]
	if !ss.keyed.Load() {
		if !key {
			return // chờ khung khoá đầu tiên → trình duyệt giải mã sạch, không ô vuông
		}
		ss.keyed.Store(true)
	}
	d := 16 * time.Millisecond
	if ss.lastPts != 0 && pts > ss.lastPts {
		dd := time.Duration(pts-ss.lastPts) * time.Microsecond
		if dd > 0 && dd < 2*time.Second {
			d = dd
		}
	}
	ss.lastPts = pts
	if err := ss.track.WriteSample(media.Sample{Data: data, Duration: d}); err == nil {
		ss.bytes.Add(int64(len(data)))
	}
}

func (s *server) close(sid uint32, why string) {
	s.mu.Lock()
	ss := s.sessions[sid]
	delete(s.sessions, sid)
	s.mu.Unlock()
	if ss == nil || ss.closed.Swap(true) {
		return
	}
	go ss.pc.Close()
	if *verbose {
		logf("phiên %d: đóng (%s)", sid, why)
	}
}

func (s *server) closeAll() {
	s.mu.Lock()
	ids := make([]uint32, 0, len(s.sessions))
	for id := range s.sessions {
		ids = append(ids, id)
	}
	s.mu.Unlock()
	for _, id := range ids {
		s.close(id, "bluestream ngắt")
	}
}

// ---------------- khởi động ----------------

func badIface(name string) bool {
	n := strings.ToLower(name)
	for _, k := range []string{"vethernet", "virtualbox", "vmware", "loopback", "hyper-v", "npcap", "bluetooth", "teredo", "isatap", "mumu", "ldplayer", "vbox", "docker", "wsl", "zerotier", "tailscale", "radmin", "hamachi"} {
		if strings.Contains(n, k) {
			return true
		}
	}
	return false
}

// fmux: cổng UDP dùng chung nhưng chỉ báo cho khách địa chỉ của card mạng thật (bỏ card ảo MuMu / VirtualBox / Hyper-V… — khách thử
// nối vào đó chỉ tốn thời gian). Không còn card nào hợp lệ → giữ nguyên danh sách gốc (trừ loopback).
type fmux struct {
	*ice.UDPMuxDefault
	addrs []net.Addr
}

func (m *fmux) GetListenAddresses() []net.Addr { return m.addrs }

func goodAddrs(all []net.Addr) []net.Addr {
	okIP := map[string]bool{}
	if ifs, err := net.Interfaces(); err == nil {
		for _, it := range ifs {
			if it.Flags&net.FlagUp == 0 || badIface(it.Name) {
				continue
			}
			as, _ := it.Addrs()
			for _, a := range as {
				if ipn, ok := a.(*net.IPNet); ok {
					okIP[ipn.IP.String()] = true
				}
			}
		}
	}
	var good, rest []net.Addr
	for _, a := range all {
		ua, ok := a.(*net.UDPAddr)
		if !ok || ua.IP.To4() == nil || ua.IP.IsLoopback() || ua.IP.IsLinkLocalUnicast() {
			continue
		}
		rest = append(rest, a)
		if okIP[ua.IP.String()] {
			good = append(good, a)
		}
	}
	if len(good) > 0 {
		return good
	}
	return rest
}

func main() {
	flag.Parse()
	if *selfOff {
		fmt.Println("cbrtc", VER)
		return
	}
	log.SetFlags(log.Ltime)
	log.SetPrefix("cbrtc ")

	conn, err := net.ListenUDP("udp4", &net.UDPAddr{Port: *udpPort})
	if err != nil {
		logf("KHÔNG mở được cổng UDP %d: %v", *udpPort, err)
		os.Exit(3)
	}
	dm := ice.NewUDPMuxDefault(ice.UDPMuxParams{UDPConn: conn})
	mux := &fmux{UDPMuxDefault: dm, addrs: goodAddrs(dm.GetListenAddresses())}
	for _, a := range mux.addrs {
		logf("địa chỉ báo khách: %s", a)
	}

	srv := &server{sessions: map[uint32]*sess{}}
	srv.se.SetICEUDPMux(mux)
	srv.se.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	srv.se.SetInterfaceFilter(func(n string) bool { return !badIface(n) })
	srv.se.SetIPFilter(func(ip net.IP) bool { return ip.To4() != nil && !ip.IsLinkLocalUnicast() && !ip.IsLoopback() })
	srv.se.SetICEMulticastDNSMode(ice.MulticastDNSModeDisabled)
	srv.se.SetICETimeouts(5*time.Second, 12*time.Second, 2*time.Second)
	srv.se.SetIncludeLoopbackCandidate(false)
	// IP công cộng (modem đã chuyển cổng UDP này về máy chủ — UPnP / mở tay): báo THÊM ứng viên IP công cộng : cổng UDP chung,
	// giữ ứng viên IP LAN (khách cùng mạng). Khách 4G (NAT đối xứng) nối thẳng vào được, không cần đục lỗ.
	if ips := splitList(*pubIPs); len(ips) > 0 {
		if err := srv.se.SetICEAddressRewriteRules(webrtc.ICEAddressRewriteRule{
			External: ips, AsCandidateType: webrtc.ICECandidateTypeHost, Mode: webrtc.ICEAddressRewriteAppend,
		}); err != nil {
			logf("không đặt được IP công cộng %v: %v", ips, err)
		}
	}
	for _, u := range splitList(*stunSrv) {
		srv.ice = append(srv.ice, webrtc.ICEServer{URLs: []string{u}})
	}

	ln, err := net.Listen("tcp", *ctlAddr)
	if err != nil {
		logf("KHÔNG mở được cổng nội bộ %s: %v", *ctlAddr, err)
		os.Exit(4)
	}
	logf("bản %s · UDP %d · nội bộ %s · IP công cộng: %s", VER, *udpPort, *ctlAddr, *pubIPs)
	key := os.Getenv("CBRTC_KEY")

	// chỉ phục vụ 1 bluestream; bluestream ngắt (hoặc không nối trong 30 giây) → thoát để lần sau bật lại sạch
	ln.(*net.TCPListener).SetDeadline(time.Now().Add(30 * time.Second))
	c, err := ln.Accept()
	if err != nil {
		logf("bluestream không nối tới — thoát")
		os.Exit(5)
	}
	ln.Close()
	if tc, ok := c.(*net.TCPConn); ok {
		tc.SetNoDelay(true)
	}
	r := bufio.NewReaderSize(c, 256<<10)
	srv.ctl = &ctl{c: c, w: bufio.NewWriterSize(c, 64<<10)}
	c.SetReadDeadline(time.Now().Add(10 * time.Second))
	t, _, body, err := readFrame(r)
	if err != nil || t != tAuth || (key != "" && string(body) != key) {
		logf("bluestream xác thực sai — thoát")
		os.Exit(6)
	}
	c.SetReadDeadline(time.Time{})
	srv.ctl.sendJSON(tHello, 0, map[string]any{"ver": VER, "udp": *udpPort})

	for {
		t, sid, body, err := readFrame(r)
		if err != nil {
			if !errors.Is(err, io.EOF) {
				logf("đường nội bộ lỗi: %v", err)
			}
			break
		}
		switch t {
		case tOffer:
			go srv.open(sid, body)
		case tAU:
			srv.au(sid, body)
		case tClose:
			srv.close(sid, "bluestream đóng")
		}
	}
	srv.closeAll()
	time.Sleep(300 * time.Millisecond)
	logf("bluestream đã ngắt — thoát")
}

func splitList(s string) []string {
	var out []string
	for _, p := range strings.Split(s, ",") {
		if p = strings.TrimSpace(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}

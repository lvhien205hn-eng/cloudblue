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
	"math"
	"math/rand/v2"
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
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

const VER = "10.12a"

// Thông số rải gói đều (pacing) cho khung lớn
const (
	frameQCap     = 6                    // sức chứa kênh đệm khung mỗi phiên
	paceMTU       = 1200                 // cỡ tối đa 1 gói RTP
	paceImmediate = 8                    // khung ≤ 8 gói → gửi ngay không rải
	paceBatch     = 6                    // số gói mỗi lô khi rải
	paceMinRate   = 8_000_000.0          // tốc độ rải tối thiểu 8 Mbps
	paceMinCap    = 6 * time.Millisecond // giới hạn thời gian rải tối thiểu
	paceMaxCap    = 30 * time.Millisecond
)

// 06/12k · PLAYOUT-DELAY (RTP header extension của WebRTC): máy chủ báo trình duyệt / app Android "đệm chống giật ≥ min, ≤ max ms"
// (bluestream gửi 10,100). Không có thì Chrome / libwebrtc tự nâng bộ đệm theo độ rung mạng — trên 4G/5G đệm 80–250 ms = trễ thao tác
// cao, trong khi Wi-Fi nhà gần như 0. KHÔNG dùng min 0: libwebrtc chuyển sang "low-latency rendering" (hiện ngay, bỏ đệm) → đo bằng
// Chrome thật trên 4G rung: giật gấp ~10 lần. Web vẫn tự đặt jitterBufferTarget khi mạng xấu thật → bị kẹp ≤ max.
const pdURI = "http://www.webrtc.org/experiments/rtp-hdrext/playout-delay"

// pdPayload: 3 byte của extension (đơn vị 10 ms, 12 bit mỗi số). ok = false khi không dùng (max < 0) hoặc số sai.
func pdPayload(minMs, maxMs int) ([]byte, bool) {
	if maxMs < 0 || minMs < 0 || minMs > maxMs || maxMs > 40950 {
		return nil, false
	}
	b, err := rtp.PlayoutDelayExtension{MinDelay: uint16((minMs + 5) / 10), MaxDelay: uint16((maxMs + 5) / 10)}.Marshal()
	if err != nil {
		return nil, false
	}
	return b, true
}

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
	tStats  = 0x84 // R→B: JSON {bwe, rtt, loss, lost, nack, pli, kbps, q, qdrop, pace_ms}
	tIn     = 0x85 // R→B: 1 tin nhắn thao tác từ kênh "in" (y như khung WebSocket: [u8 loại][dữ liệu])
	maxBody = 8 << 20
)

var (
	ctlAddr  = flag.String("ctl", "127.0.0.1:8190", "địa chỉ nội bộ cho bluestream")
	udpPort  = flag.Int("udp", 8189, "cổng UDP dùng chung cho mọi khách")
	pubIPs   = flag.String("pub", "", "IP công cộng của máy chủ (cách nhau dấu phẩy) → báo cho khách làm ứng viên srflx")
	stunSrv  = flag.String("stun", "stun:stun.l.google.com:19302,stun:stun.cloudflare.com:3478", "máy STUN")
	verbose  = flag.Bool("v", false, "ghi log chi tiết")
	selfOff  = flag.Bool("version", false, "in phiên bản rồi thoát")
	paceOn   = flag.Bool("pace", true, "rải gói đều khi gửi khung lớn (false = xả ngay để so sánh)")
	testLoss = flag.Float64("tloss", 0, "giả lập mất gói UDP gửi đi (0..1, vd 0.05 = 5%, chỉ dùng khi thử)")
	testJit  = flag.Int("tjit", 0, "giả lập trễ ngẫu nhiên 0..N ms mỗi gói UDP gửi đi (chỉ dùng khi thử)")
	testBW   = flag.Int("tbw", 0, "giả lập NÚT CỔ CHAI kiểu trạm 4G: băng thông kbps (0 = không), gói vượt hàng đợi -tq thì rớt (chỉ dùng khi thử)")
	testQ    = flag.Int("tq", 40, "hàng đợi nút cổ chai (ms) cho -tbw")
	testDly  = flag.Int("tdelay", 0, "giả lập trễ nền mỗi chiều (ms, chỉ dùng khi thử)")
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

type frame struct {
	data []byte
	pts  uint64
	key  bool
}

type rtpWriter interface {
	WriteRTP(p *rtp.Packet) error
}

type sess struct {
	sid     uint32
	pc      *webrtc.PeerConnection
	track   rtpWriter
	pkz     rtp.Packetizer
	sender  *webrtc.RTPSender
	bwe     atomic.Value // cc.BandwidthEstimator
	ready   atomic.Bool  // đã nối xong (ICE + DTLS)
	keyed   atomic.Bool  // đã gửi khung khoá đầu tiên sau khi nối
	hasPts  bool
	lastPts uint64
	lastAt  time.Time // 06/12k: lúc gửi khung trước (đồng hồ thật — dùng khi pts không dùng được)
	ts      uint32
	q       chan frame
	done    chan struct{}
	closed  atomic.Bool
	pli     atomic.Int64
	nPLI    atomic.Int64
	lastPLI atomic.Int64 // unix ms
	bytes   atomic.Int64
	qdrop   atomic.Int64 // cộng dồn số khung bỏ vì kênh đầy
	paceNs  atomic.Int64 // tổng thời gian rải (ns) trong 1 giây qua
	paceN   atomic.Int64 // số khung đã gửi trong 1 giây qua
	pdID    uint8        // 06/12k: số hiệu extension playout-delay đã thoả thuận (0 = không gửi)
	pdBuf   []byte       // 06/12k: 3 byte playout-delay gắn vào MỌI gói
	rrRTT   atomic.Int64 // 10/12a: RTT (ms) tính từ Receiver Report của khách (LSR/DLSR) — 0 = chưa có
	rrAt    atomic.Int64 // 10/12a: lúc nhận RR có RTT gần nhất (unix ms)
	rrLoss  atomic.Int64 // 10/12a: tỉ lệ mất gói trong RR gần nhất (0..255, /256)
	rrLost  atomic.Int64 // 10/12a: tổng số gói khách báo mất (cộng dồn, sau khi gửi lại)
	rrN     atomic.Int64 // 10/12a: số RR đã nhận
}

func newSess(sid uint32, track rtpWriter) *sess {
	return &sess{
		sid:   sid,
		track: track,
		pkz:   rtp.NewPacketizer(paceMTU, 102, 0, &codecs.H264Payloader{}, rtp.NewRandomSequencer(), 90000),
		q:     make(chan frame, frameQCap),
		done:  make(chan struct{}),
	}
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
func (s *server) newAPI(kbps int, pd bool, onBWE func(cc.BandwidthEstimator)) (*webrtc.API, error) {
	m := &webrtc.MediaEngine{}
	for _, c := range h264Codecs() {
		if err := m.RegisterCodec(c, webrtc.RTPCodecTypeVideo); err != nil {
			return nil, err
		}
	}
	if pd { // 06/12k: chỉ nhận extension khi bluestream xin (offer có "pd") — trình duyệt / app có đề nghị thì câu trả lời mới có
		if err := m.RegisterHeaderExtension(webrtc.RTPHeaderExtensionCapability{URI: pdURI}, webrtc.RTPCodecTypeVideo); err != nil {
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
	PD   []int  `json:"pd,omitempty"` // 06/12k: [min, max] ms playout-delay · thiếu = không gửi (như 06.12b)
}

func (s *server) open(sid uint32, body []byte) {
	var o offerMsg
	if err := json.Unmarshal(body, &o); err != nil || !strings.HasPrefix(o.SDP, "v=0") || len(o.SDP) > 64000 {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "offer sai"})
		return
	}
	s.close(sid, "mở lại")
	track, err := webrtc.NewTrackLocalStaticRTP(webrtc.RTPCodecCapability{
		MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
		SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e01f",
	}, "video", "cloudblue")
	if err != nil {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": "track: " + err.Error()})
		return
	}
	ss := newSess(sid, track)
	var pdb []byte
	if len(o.PD) == 2 {
		if b, ok := pdPayload(o.PD[0], o.PD[1]); ok {
			pdb = b
		}
	}
	api, err := s.newAPI(o.Kbps, pdb != nil, func(e cc.BandwidthEstimator) { ss.bwe.Store(e) })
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
	if pdb != nil { // 06/12k: số hiệu extension do bên đề nghị chọn (Chrome thường là 5) — không đề nghị thì không gửi
		for _, e := range sender.GetParameters().HeaderExtensions {
			if e.URI == pdURI && e.ID > 0 && e.ID < 15 {
				ss.pdID, ss.pdBuf = uint8(e.ID), pdb
			}
		}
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
	ans := map[string]any{"sdp": pc.LocalDescription().SDP}
	if ss.pdID > 0 {
		ans["pd"] = o.PD // 06/12k: báo bluestream extension đã bật (ghi nhật ký / Thông số admin)
	}
	s.ctl.sendJSON(tAnswer, sid, ans)
	go s.sendLoop(ss)
	go s.rtcpLoop(ss)
	go s.statsLoop(ss)
	if *verbose {
		logf("phiên %d: đã trả lời", sid)
	}
}

func (s *server) askKey(ss *sess) {
	ss.keyed.Store(false)
	now := time.Now().UnixMilli()
	if now-ss.lastPLI.Load() < 300 {
		return
	}
	ss.lastPLI.Store(now)
	ss.pli.Add(1)
	if s.ctl != nil {
		s.ctl.send(tPLI, ss.sid, nil)
	}
}

// ntpMid trả 32 bit giữa của dấu thời gian NTP (16 bit giây thấp + 16 bit phần lẻ cao) — đơn vị LSR / DLSR của RTCP (1/65536 giây).
func ntpMid(t time.Time) uint32 {
	secs := uint64(t.Unix()) + 2208988800
	frac := (uint64(t.Nanosecond()) << 32) / 1_000_000_000
	return uint32(((secs << 32) | frac) >> 16)
}

// rrRTTms: RTT (ms) theo RFC 3550 §6.4.1 = bây giờ − LSR − DLSR. LSR = 0 (khách chưa nhận Sender Report nào) / số lạ → -1.
func rrRTTms(now, lsr, dlsr uint32) int64 {
	if lsr == 0 {
		return -1
	}
	d := int64(int32(now - lsr - dlsr))
	if d < 0 {
		return -1
	}
	ms := d * 1000 / 65536
	if ms > 10000 {
		return -1
	}
	return ms
}

// onRR ghi RTT + mất gói từ Receiver Report của khách (chỉ có 1 luồng hình / phiên → lấy khối báo cáo đầu tiên).
func (ss *sess) onRR(rr *rtcp.ReceiverReport, now time.Time) {
	if len(rr.Reports) == 0 {
		return
	}
	r := rr.Reports[0]
	ss.rrN.Add(1)
	ss.rrLoss.Store(int64(r.FractionLost))
	ss.rrLost.Store(int64(r.TotalLost))
	if ms := rrRTTms(ntpMid(now), r.LastSenderReport, r.Delay); ms >= 0 {
		if ms == 0 {
			ms = 1
		}
		ss.rrRTT.Store(ms)
		ss.rrAt.Store(now.UnixMilli())
	}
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
			if rr, ok := p.(*rtcp.ReceiverReport); ok {
				ss.onRR(rr, time.Now())
				continue
			}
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
	for {
		select {
		case <-ss.done:
			return
		case <-t.C:
		}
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
		if ss.rrN.Load() > 0 { // 10/12a: RR của khách (pion không đưa RemoteInboundRTP vào GetStats)
			st["loss"] = float64(ss.rrLoss.Load()) / 256
			st["lost"] = ss.rrLost.Load()
			if ms := ss.rrRTT.Load(); ms > 0 && time.Now().UnixMilli()-ss.rrAt.Load() < 5000 {
				st["rtt"] = ms
			}
		}
		st["pli"] = ss.nPLI.Load()
		st["q"] = len(ss.q)
		st["qdrop"] = ss.qdrop.Load()
		pNs := ss.paceNs.Swap(0)
		pN := ss.paceN.Swap(0)
		paceMs := 0.0
		if pN > 0 {
			paceMs = math.Round(float64(pNs)/float64(pN)/1e5) / 10
		}
		st["pace_ms"] = paceMs
		s.ctl.sendJSON(tStats, ss.sid, st)
	}
}

// nowFn: đồng hồ của nextTiming (bài thử thay được).
var nowFn = time.Now

// nextTiming tính khoảng cách khung (Duration) và timestamp RTP 90 kHz từ pts (µs) của bluestream.
// Khung đầu dùng timestamp 0; khoảng pts 0..2 giây → theo pts; pts trùng khung trước → 16 ms như cũ.
// 06/12k: nghỉ ≥ 2 giây (màn đứng yên — scrcpy không gửi khung) hoặc pts lùi (bộ nén bật lại) → theo ĐỒNG HỒ THẬT
// (≤ 10 phút). Trước: chỉ +16 ms → khung tới sau 3 giây mà nhãn thời gian chỉ cách 16 ms = trình duyệt / app Android
// tưởng mạng rung hàng trăm ms (đo thật S10 06/12: jitter 207 ms trên LAN 1 ms) → tự nâng bộ đệm, thao tác trễ.
func (ss *sess) nextTiming(pts uint64) (time.Duration, uint32) {
	d := 16 * time.Millisecond
	now := nowFn()
	if ss.hasPts {
		var dd time.Duration
		if pts > ss.lastPts {
			dd = time.Duration(pts-ss.lastPts) * time.Microsecond
		}
		if dd > 0 && dd < 2*time.Second {
			d = dd
		} else if pts != ss.lastPts && !ss.lastAt.IsZero() {
			if w := now.Sub(ss.lastAt); w > 0 {
				d = w
				if d > 10*time.Minute {
					d = 10 * time.Minute
				}
			}
		}
		ss.ts += uint32((d / time.Microsecond) * 90 / 1000)
	} else {
		ss.hasPts = true
		ss.ts = 0
	}
	ss.lastPts = pts
	ss.lastAt = now
	return d, ss.ts
}

// packetizeFrame đóng gói 1 khung H.264 (Annex-B) thành các gói RTP có cùng timestamp.
func (ss *sess) packetizeFrame(data []byte, ts uint32) []*rtp.Packet {
	pkts := ss.pkz.Packetize(data, 0)
	for _, p := range pkts {
		p.Timestamp = ts
		if ss.pdID > 0 {
			_ = p.Header.SetExtension(ss.pdID, ss.pdBuf) // 06/12k: mọi gói (khung nào cũng mang giới hạn đệm, mất gói đầu vẫn còn)
		}
	}
	return pkts
}

// paceSpread tính tổng thời gian rải cho khung lớn (> 8 gói):
// tốc độ ≈ max(2,5 × bwe, 8 Mbps), tổng thời gian ≤ 0,7 × khoảng cách khung (kẹp 6..30 ms).
// Đã có khung mới chờ trong kênh thì chia đôi để không trễ dồn.
func paceSpread(totalBytes int, frameGap time.Duration, bweBps int, queued int) time.Duration {
	rate := paceMinRate
	if bweBps > 0 {
		if r := 2.5 * float64(bweBps); r > rate {
			rate = r
		}
	}
	spread := time.Duration(float64(totalBytes*8) / rate * float64(time.Second))
	capDur := time.Duration(float64(frameGap) * 0.7)
	if capDur < paceMinCap {
		capDur = paceMinCap
	}
	if capDur > paceMaxCap {
		capDur = paceMaxCap
	}
	if spread > capDur {
		spread = capDur
	}
	if queued > 0 {
		spread /= 2
	}
	return spread
}

// sendLoop là goroutine gửi riêng của mỗi phiên: đọc khung từ kênh đệm, đóng gói RTP và rải gói đều.
func (s *server) sendLoop(ss *sess) {
	for {
		select {
		case <-ss.done:
			return
		case f := <-ss.q:
			if ss.closed.Load() {
				return
			}
			s.sendFrame(ss, f, *paceOn)
		}
	}
}

func (s *server) sendFrame(ss *sess, f frame, pace bool) {
	d, ts := ss.nextTiming(f.pts)
	pkts := ss.packetizeFrame(f.data, ts)
	if len(pkts) == 0 {
		return
	}
	t0 := time.Now()
	if !pace || len(pkts) <= paceImmediate {
		for _, p := range pkts {
			if ss.closed.Load() {
				return
			}
			_ = ss.track.WriteRTP(p)
		}
		ss.bytes.Add(int64(len(f.data)))
		ss.paceN.Add(1)
		return
	}
	totalBytes := 0
	for _, p := range pkts {
		totalBytes += 12 + len(p.Payload)
	}
	bweBps := 0
	if e, ok := ss.bwe.Load().(cc.BandwidthEstimator); ok && e != nil {
		bweBps = e.GetTargetBitrate()
	}
	queued := len(ss.q)
	spread := paceSpread(totalBytes, d, bweBps, queued)
	batches := (len(pkts) + paceBatch - 1) / paceBatch
	gaps := batches - 1
	fast := queued > 0

	var timer *time.Timer
	defer func() {
		if timer != nil {
			timer.Stop()
		}
	}()
	for bi := 0; bi < batches; bi++ {
		if bi > 0 && spread > 0 && gaps > 0 {
			if !fast && len(ss.q) > 0 {
				fast = true
				spread /= 2
			}
			target := t0.Add(time.Duration(int64(spread) * int64(bi) / int64(gaps)))
			if wait := time.Until(target); wait > 0 {
				if timer == nil {
					timer = time.NewTimer(wait)
				} else {
					timer.Reset(wait)
				}
				select {
				case <-timer.C:
				case <-ss.done:
					return
				}
			}
		}
		start := bi * paceBatch
		end := start + paceBatch
		if end > len(pkts) {
			end = len(pkts)
		}
		for _, p := range pkts[start:end] {
			if ss.closed.Load() {
				return
			}
			_ = ss.track.WriteRTP(p)
		}
	}
	ss.bytes.Add(int64(len(f.data)))
	ss.paceNs.Add(time.Since(t0).Nanoseconds())
	ss.paceN.Add(1)
}

func (s *server) enqueue(ss *sess, f frame) {
	select {
	case <-ss.done:
		return
	default:
	}
	select {
	case ss.q <- f:
	case <-ss.done:
	default:
		// kênh đầy (đường gửi không kịp) → bỏ khung, đánh dấu chờ khung khoá và xin khung khoá
		ss.qdrop.Add(1)
		ss.keyed.Store(false)
		s.askKey(ss)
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
	s.enqueue(ss, frame{data: data, pts: pts, key: key})
}

func (s *server) close(sid uint32, why string) {
	s.mu.Lock()
	ss := s.sessions[sid]
	delete(s.sessions, sid)
	s.mu.Unlock()
	if ss == nil || ss.closed.Swap(true) {
		return
	}
	close(ss.done)
	if ss.pc != nil {
		go ss.pc.Close()
	}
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

// lossyConn bọc net.PacketConn ở tầng WriteTo để giả lập mạng kém (CHỈ khi thử, cờ -tloss / -tjit / -tdelay / -tbw / -tq):
// mất gói ngẫu nhiên · nút cổ chai băng thông -tbw với hàng đợi -tq (đầy thì rớt — kiểu trạm 4G) · trễ nền -tdelay · trễ chập chờn 0..-tjit ms.
// Gói ra GIỮ ĐÚNG THỨ TỰ (hàng đợi FIFO như đường mạng thật), đi qua NACK của pion nên gửi lại được như thật.
type lossyConn struct {
	net.PacketConn
	loss   float64
	jitMs  int
	delay  time.Duration
	bwBps  float64
	qMax   time.Duration
	mu     sync.Mutex
	rng    *rand.Rand
	busy   time.Time // lúc nút cổ chai rảnh
	last   time.Time // lúc gói trước ra (giữ thứ tự)
	out    chan lossyPkt
	bwDrop atomic.Int64
}

type lossyPkt struct {
	at   time.Time
	data []byte
	addr net.Addr
}

func newLossyConn(base net.PacketConn, loss float64, jitMs int) *lossyConn {
	l := &lossyConn{PacketConn: base, loss: loss, jitMs: jitMs, out: make(chan lossyPkt, 8192)}
	go l.pump()
	return l
}

func (l *lossyConn) pump() {
	for p := range l.out {
		if d := time.Until(p.at); d > 0 {
			time.Sleep(d)
		}
		_, _ = l.PacketConn.WriteTo(p.data, p.addr)
	}
}

func (l *lossyConn) randFloat() float64 {
	if l.rng != nil {
		l.mu.Lock()
		defer l.mu.Unlock()
		return l.rng.Float64()
	}
	return rand.Float64()
}

func (l *lossyConn) randIntN(n int) int {
	if l.rng != nil {
		l.mu.Lock()
		defer l.mu.Unlock()
		return l.rng.IntN(n)
	}
	return rand.IntN(n)
}

func (l *lossyConn) WriteTo(p []byte, addr net.Addr) (int, error) {
	if l.loss > 0 && l.randFloat() < l.loss {
		return len(p), nil
	}
	if l.bwBps <= 0 && l.jitMs <= 0 && l.delay <= 0 {
		return l.PacketConn.WriteTo(p, addr)
	}
	jit := time.Duration(0)
	if l.jitMs > 0 {
		jit = time.Duration(l.randIntN(l.jitMs*1000+1)) * time.Microsecond
	}
	now := time.Now()
	l.mu.Lock()
	at := now
	if l.bwBps > 0 {
		if l.busy.Before(now) {
			l.busy = now
		}
		if l.busy.Sub(now) > l.qMax {
			l.mu.Unlock()
			l.bwDrop.Add(1)
			return len(p), nil // hàng đợi nút cổ chai đầy → rớt
		}
		l.busy = l.busy.Add(time.Duration(float64((len(p)+28)*8) / l.bwBps * float64(time.Second)))
		at = l.busy
	}
	at = at.Add(l.delay + jit)
	if at.Before(l.last) {
		at = l.last
	}
	l.last = at
	l.mu.Unlock()
	select {
	case l.out <- lossyPkt{at: at, data: append([]byte(nil), p...), addr: addr}:
	default:
	}
	return len(p), nil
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
	var udpConn net.PacketConn = conn
	if *testLoss > 0 || *testJit > 0 || *testBW > 0 || *testDly > 0 {
		logf("CẢNH BÁO: đang bật giả lập mạng kém (-tloss=%.3f, -tjit=%d ms, -tbw=%d kbps, -tq=%d ms) — chỉ dùng khi thử!", *testLoss, *testJit, *testBW, *testQ)
		lc := newLossyConn(conn, *testLoss, *testJit)
		lc.bwBps, lc.qMax = float64(*testBW)*1000, time.Duration(*testQ)*time.Millisecond
		lc.delay = time.Duration(*testDly) * time.Millisecond
		udpConn = lc
	}
	dm := ice.NewUDPMuxDefault(ice.UDPMuxParams{UDPConn: udpConn})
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

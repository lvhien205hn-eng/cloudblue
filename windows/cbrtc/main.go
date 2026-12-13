// cbrtc — đường hình UDP (WebRTC) cho CloudBlue. Chạy kèm bluestream.py trên mỗi máy chủ.
//
//	bluestream ──(127.0.0.1 TCP, khung [u32 len][u8 loại][u32 sid][dữ liệu])──► cbrtc ──(UDP 1 cổng, WebRTC)──► trình duyệt
//
// Hình H.264 lấy NGUYÊN từ bộ nén Android (scrcpy) → đóng gói RTP (không nén lại). Có NACK (gửi lại gói mất),
// ước lượng băng thông GCC (transport-cc), PLI → báo bluestream xin khung khoá. Kênh dữ liệu "in" chở thao tác
// chạm / phím y như trên WebSocket (bluestream xử lý chung một chỗ).
//
// Mọi khách dùng CHUNG 1 cổng UDP (ICE UDP mux) → chỉ cần mở 1 cổng ở modem (UPnP), giống cổng TCP đang dùng.
//
// 10/12aa: máy chủ sau NAT → khách 4G vào qua VPS bằng TURN (UDP thật, coturn use-auth-secret — bluestream gửi T_CONF) thay cho
// UDP nhét trong 1 đường TCP frp (chặn đầu hàng, đệm phồng). GCC đọc mỗi 100 ms → quá tải kéo dài / hàng đệm đầy thì báo bluestream
// NGAY (R_CONG) để hạ bitrate trước khi hình khựng; xin khung khoá do hàng đệm đầy thưa lại ≥ 1 giây (tránh bão khung khoá).
package main

import (
	"bufio"
	"crypto/hmac"
	"crypto/sha1" //nolint:gosec // TURN REST (coturn use-auth-secret) bắt buộc HMAC-SHA1
	"encoding/base64"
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
	"strconv"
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
	"github.com/pion/stun/v4"
	"github.com/pion/webrtc/v4"
)

const VER = "14.12c"

// Thông số rải gói đều (pacing) cho khung lớn
const (
	frameQCap      = 6                    // sức chứa kênh đệm khung mỗi phiên
	paceMTU        = 1100                 // 13/12b: cỡ tối đa 1 gói RTP — an toàn cho MTU 1280 byte của 4G/5G (464XLAT IPv6 + PPPoE + TURN + SRTP + ext < 1280)
	paceImmediate  = 8                    // khung ≤ 8 gói → gửi ngay không rải
	paceBatch      = 6                    // số gói mỗi lô khi rải khung P
	paceKeyBatch   = 6                    // 14/12c: lô 6 gói (~6.6 KB) tránh 70 nhịp hẹn giờ trên Windows gây tràn hàng đệm ss.q (04:14:38) mà vẫn rải êm không burst
	paceMinRate    = 8_000_000.0          // tốc độ rải tối thiểu 8 Mbps
	paceKeyMaxRate = 55_000_000.0         // 14/12c: 55 Mbps giúp khung khoá 2K (150 KB) gửi gọn ~22 ms, không chặn khung P kế tiếp
	paceMinCap     = 6 * time.Millisecond // giới hạn thời gian rải tối thiểu
	paceMaxCap     = 30 * time.Millisecond
	paceKeyMaxCap  = 28 * time.Millisecond // 14/12c: rải khung khoá tối đa 28 ms (trước 45 ms gây tràn hàng đệm 6 khung ở 60-120 FPS)
	paceMinSleep   = 700 * time.Microsecond // 14/12c: dưới 0.7 ms không gọi NewTimer (Windows timer overshoot 1-2 ms/nhịp)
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
	tConf   = 0x04 // B→R (sid 0): 10/12aa JSON {turn: "turn:HOST:3478?transport=udp" | "", key: "<hex 16..128>" | ""} — rỗng = tắt TURN
	tHello  = 0x80 // R→B: JSON {ver, udp, caps}
	tAnswer = 0x81 // R→B: JSON {sdp} hoặc {err}
	tState  = 0x82 // R→B: JSON {s}
	tPLI    = 0x83 // R→B: trình duyệt xin khung khoá
	tStats  = 0x84 // R→B: JSON {bwe, dly, rtt, loss, lost, nack, pli, kbps, q, qdrop, pace_ms, path}
	tIn     = 0x85 // R→B: 1 tin nhắn thao tác từ kênh "in" (y như khung WebSocket: [u8 loại][dữ liệu])
	tCong   = 0x86 // R→B: 10/12aa báo nghẽn sớm JSON {why: "gcc" | "q", tgt, dly, sent, ms} (bluestream cũ bỏ qua loại lạ)
	maxBody = 8 << 20
)

// caps: tính năng báo bluestream trong HELLO (bluestream mới chỉ gửi T_CONF / chờ R_CONG khi cbrtc có)
var caps = []string{"turn", "cong", "path", "vpsrelay", "multiice", "infast"}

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
	congMu  sync.Mutex   // 10/12aa: giữ cong (congLoop + enqueue cùng dùng)
	cong    congState    // 10/12aa: bộ quyết định R_CONG của phiên
	qKeyAt  atomic.Int64 // 10/12aa: lúc xin khung khoá do hàng đệm đầy gần nhất (unix ms) — thưa ≥ 1 giây, riêng với PLI của khách
	qKeyDue atomic.Bool  // 10/12aa: hàng đệm đầy lúc chưa đủ 1 giây → hẹn xin khung khoá (au() xin khi tới hạn)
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
	ctl       *ctl
	se        webrtc.SettingEngine
	seTurn    webrtc.SettingEngine // 10/12aa: như se, dùng cho phiên có TURN (máy không còn card mạng "thật" → bỏ lọc tên card, xem setup)
	seTurnTLS webrtc.SettingEngine // 14/12a: như seTurn + bật TCP4 để đi TURNS (TLS 443/5349) / TURN-TCP khi mạng 4G/5G chặn UDP
	ice       []webrtc.ICEServer
	mu        sync.Mutex
	sessions  map[uint32]*sess

	turnC       atomic.Pointer[turnConf]            // 10/12aa: TURN do bluestream gửi (T_CONF) — nil = tắt
	turnMu      sync.Mutex                          // giữ turnFail / turnOff / đổi turnC
	turnFail    int                                 // số phiên LIỀN NHAU có TURN mà answer không có ứng viên relay
	turnOff     time.Time                           // tạm bỏ TURN tới lúc này (2 lần hỏng liền)
	turnVPSC    atomic.Pointer[turnConf]            // 13/12b: TURN VPS riêng cho 4G/5G (bypass bóp QoS nhà mạng ↔ FPT nhà)
	turnTLSC    atomic.Pointer[turnConf]            // 14/12a: TURNS (TLS 5349/443) trên VPS khi mạng 4G/5G chặn/bóp UDP cổng cao
	cfICE       atomic.Pointer[[]webrtc.ICEServer]  // 14/12a: ICE bổ sung (Cloudflare Realtime TURN Anycast = đường 1.1.1.1 tích hợp)
	turnVPSFail int                                 // số phiên 4G/5G LIỀN NHAU không gom được relay VPS
	turnVPSOff  time.Time                           // tạm bỏ TURN VPS tới lúc này (2 lần hỏng liền)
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
func (s *server) newAPI(kbps int, pd bool, se webrtc.SettingEngine, onBWE func(cc.BandwidthEstimator)) (*webrtc.API, error) {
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
	return webrtc.NewAPI(webrtc.WithMediaEngine(m), webrtc.WithInterceptorRegistry(ir), webrtc.WithSettingEngine(se)), nil
}

type offerMsg struct {
	SDP  string `json:"sdp"`
	Kbps int    `json:"kbps"`
	PD   []int  `json:"pd,omitempty"`  // 06/12k: [min, max] ms playout-delay · thiếu = không gửi (như 06.12b)
	VPS  bool   `json:"vps,omitempty"` // 13/12b: khách 4G/5G → ưu tiên ép đi TURN VPS (ICETransportPolicyRelay), lỗi tự lùi P2P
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
	// 13/12b + 14/12a: khách 4G/5G (hoặc tự nâng cấp khi P2P lag) xin đi Relay (o.VPS=true) → thử ICETransportPolicyRelay
	// qua tập TURN ưu tiên (Cloudflare Realtime TURN Anycast 1.1.1.1 + TURN VPS UDP + TURNS TLS 5349/443) để né bóp QoS 4G/5G.
	// Nếu không gom được ứng viên relay → đóng PC relay-only, ghi nhận lỗi và lùi êm về ICETransportPolicyAll (P2P + TURN thường).
	now := time.Now()
	var tc *turnConf
	var tcTLS *turnConf
	var cfList []webrtc.ICEServer
	vpsRelay := false
	if o.VPS {
		vc, vt, cf := s.turnPickRelay4G(now)
		if vc != nil || vt != nil || len(cf) > 0 {
			tc, tcTLS, cfList = vc, vt, cf
			vpsRelay = true
		}
	}
	if !vpsRelay {
		tc = s.turnPick(now)
	}
	mkPC := func(curTC *turnConf, curTLS *turnConf, curCF []webrtc.ICEServer, relayOnly bool) (*webrtc.PeerConnection, *webrtc.RTPSender, string, error) {
		iceList := s.iceForMulti(curTC, curTLS, curCF, now)
		needTCP := curTLS != nil || iceNeedsTCP(curCF)
		se := s.se
		if needTCP {
			se = s.seTurnTLS
		} else if curTC != nil || len(curCF) > 0 {
			se = s.seTurn
		}
		api, err := s.newAPI(o.Kbps, pdb != nil, se, func(e cc.BandwidthEstimator) { ss.bwe.Store(e) })
		if err != nil {
			return nil, nil, "", fmt.Errorf("api: %w", err)
		}
		cfg := webrtc.Configuration{ICEServers: iceList, BundlePolicy: webrtc.BundlePolicyMaxBundle}
		if relayOnly {
			cfg.ICETransportPolicy = webrtc.ICETransportPolicyRelay
		}
		pc, err := api.NewPeerConnection(cfg)
		if err != nil {
			return nil, nil, "", fmt.Errorf("pc: %w", err)
		}
		if err := pc.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeOffer, SDP: o.SDP}); err != nil {
			pc.Close()
			return nil, nil, "", fmt.Errorf("remote: %w", err)
		}
		// AddTrack sau SetRemoteDescription → pion gắn vào transceiver video "recvonly" mà trình duyệt đã đề nghị
		sender, err := pc.AddTrack(track)
		if err != nil {
			pc.Close()
			return nil, nil, "", fmt.Errorf("addtrack: %w", err)
		}
		pc.OnConnectionStateChange(func(st webrtc.PeerConnectionState) {
			if ss.pc != pc {
				return
			}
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
			// 14/12a: nhận cả "in" (ordered — chạm nhấn/nhả/phím/dán) và "in_fast" (unordered — vuốt/kéo mượt trên 4G/5G)
			if dc.Label() != "in" && dc.Label() != "in_fast" {
				return
			}
			dc.OnMessage(func(m webrtc.DataChannelMessage) {
				if ss.pc == pc && len(m.Data) > 0 && len(m.Data) < 65536 && !ss.closed.Load() {
					s.ctl.send(tIn, sid, m.Data)
				}
			})
		})
		answer, err := pc.CreateAnswer(nil)
		if err != nil {
			pc.Close()
			return nil, nil, "", fmt.Errorf("answer: %w", err)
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
			return nil, nil, "", fmt.Errorf("local: %w", err)
		}
		select {
		case <-gather:
		case <-time.After(gatherWait): // STUN / TURN chậm → gửi luôn ứng viên đã có
		}
		return pc, sender, pc.LocalDescription().SDP, nil
	}

	pc, sender, sdp, err := mkPC(tc, tcTLS, cfList, vpsRelay)
	if vpsRelay && (err != nil || !hasRelay(sdp)) {
		if pc != nil {
			pc.Close()
		}
		hostLog := "multi-relay"
		if tc != nil {
			hostLog = tc.host
		} else if tcTLS != nil {
			hostLog = tcTLS.host
		}
		logf("TURN VPS: phiên %d không gom được relay (%s) — lùi về P2P", sid, hostLog)
		s.turnDoneVPS(tc, false, time.Now())
		vpsRelay = false
		tc = s.turnPick(time.Now())
		pc, sender, sdp, err = mkPC(tc, nil, nil, false)
	}
	if err != nil && tc != nil && !vpsRelay {
		// TURN không bao giờ được làm hỏng phiên: lỗi thì mở lại y như 10.12a + tính 1 lần hỏng (2 lần → tạm bỏ).
		logf("TURN: không dùng được cho phiên %d (%v) — mở không TURN", sid, err)
		s.turnDone(tc, false, time.Now())
		tc = nil
		pc, sender, sdp, err = mkPC(nil, nil, nil, false)
	}
	if err != nil {
		s.ctl.sendJSON(tAnswer, sid, map[string]string{"err": err.Error()})
		return
	}
	ss.pc = pc
	ss.sender = sender
	s.mu.Lock()
	s.sessions[sid] = ss
	s.mu.Unlock()
	if vpsRelay {
		s.turnDoneVPS(tc, true, time.Now())
	} else if tc != nil { // 10/12aa: TURN bật mà answer không có ứng viên relay → tính 1 lần hỏng (2 lần liền → tạm bỏ 5 phút)
		s.turnDone(tc, hasRelay(sdp), time.Now())
	}
	ans := map[string]any{"sdp": sdp}
	if vpsRelay {
		ans["vps"] = true
	}
	if ss.pdID > 0 {
		ans["pd"] = o.PD // 06/12k: báo bluestream extension đã bật (ghi nhật ký / Thông số admin)
	}
	s.ctl.sendJSON(tAnswer, sid, ans)
	go s.sendLoop(ss)
	go s.rtcpLoop(ss)
	go s.statsLoop(ss)
	go s.congLoop(ss)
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

// askKeyQ: 10/12aa — xin khung khoá vì hàng đệm đầy (đường gửi không kịp = mạng đang nghẽn) THƯA ≥ 1 giây/lần (biến thời điểm riêng;
// PLI của khách vẫn 300 ms như cũ). Trước: 300 ms/lần → nghẽn mà xin khung khoá (to ~9 lần khung thường) liên tục = bão khung khoá.
// Chưa đủ 1 giây thì HẸN (qKeyDue) — au() xin khi tới hạn, để phiên không đứng chờ khung khoá định kỳ (15 giây).
func (s *server) askKeyQ(ss *sess) {
	now := time.Now().UnixMilli()
	if now-ss.qKeyAt.Load() < qKeyGapMs {
		ss.qKeyDue.Store(true)
		return
	}
	ss.qKeyDue.Store(false)
	ss.qKeyAt.Store(now)
	s.askKey(ss)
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
				// 13/12b: giãn PLI của khách ≥ 800 ms (trước 300 ms → khung khoá 2K ~300 KB lặp 3 lần/giây gây bão trên 4G/5G)
				// + báo nghẽn R_CONG "pli" khi khách xin khung khoá liên tục (ping thấp 17–29 ms nhưng mất gói / không giải mã được)
				now := time.Now().UnixMilli()
				if now-ss.lastPLI.Load() >= pliGapMs {
					ss.lastPLI.Store(now)
					s.ctl.send(tPLI, ss.sid, nil)
					s.congPLI(ss, now)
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
			if g := gccRead(e); g.dly > 0 {
				st["dly"] = g.dly // 10/12aa: mục tiêu theo trễ của GCC (kbps) — thấp hơn bwe nhiều = hàng chờ trạm đang dồn
			}
		}
		path, relIP := ss.pathInfo()
		st["path"] = path // 10/12aa: "turn" · "frp" · "direct" · "" (chưa nối)
		if path == "turn" {
			st["turn_src"] = s.turnSource(relIP) // 14/12c: "cf" (Cloudflare 1.1.1.1) | "own" (h1/r1) để đếm băng thông 1.1.1.1
		}
		b := ss.bytes.Load()
		db := b - lastBytes
		if db < 0 {
			db = 0
		}
		st["kbps"] = db * 8 / 1000
		st["dbytes"] = db // 14/12c: số byte hình vừa đẩy trong 1 giây qua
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

// pathInfo: trả (loại đường, IP ứng viên local). path() giữ nguyên chữ ký cũ.
func (ss *sess) pathInfo() (string, string) {
	if ss.sender == nil {
		return "", ""
	}
	dt := ss.sender.Transport()
	if dt == nil {
		return "", ""
	}
	it := dt.ICETransport()
	if it == nil {
		return "", ""
	}
	p, err := it.GetSelectedCandidatePair()
	if err != nil || p == nil || p.Local == nil || p.Remote == nil {
		return "", ""
	}
	return pathKind(p.Local.Typ, p.Remote.Address), p.Local.Address
}

// path: đường hình của phiên theo cặp ứng viên ICE đang dùng — "turn" (ứng viên của ta là relay: UDP thật qua VPS) · "frp" (khách
// hiện ra là 127.x = gói đi qua frpc, UDP nhét trong TCP) · "direct" · "" (chưa nối / không đọc được).
func (ss *sess) path() string {
	p, _ := ss.pathInfo()
	return p
}

// turnSource: 14/12c — phân biệt relay IP thuộc TURN nhà/VPS ("own") hay Cloudflare 1.1.1.1 ("cf") để đếm băng thông 1.1.1.1 chính xác.
func (s *server) turnSource(relIP string) string {
	ip := strings.TrimSpace(relIP)
	if ip == "" {
		return ""
	}
	for _, tc := range []*turnConf{s.turnC.Load(), s.turnVPSC.Load(), s.turnTLSC.Load()} {
		if tc != nil && tc.host != "" && strings.EqualFold(tc.host, ip) {
			return "own"
		}
	}
	if cf := s.cfICE.Load(); cf != nil && len(*cf) > 0 {
		return "cf"
	}
	return "own"
}

// pathKind: hàm thuần của path (bài thử gọi thẳng).
func pathKind(local webrtc.ICECandidateType, remote string) string {
	if local == webrtc.ICECandidateTypeRelay {
		return "turn"
	}
	if ip := net.ParseIP(remote); ip != nil && ip.IsLoopback() {
		return "frp"
	}
	return "direct"
}

// ---------------- 10/12aa · báo nghẽn sớm (R_CONG) ----------------

const (
	congTick      = 100 * time.Millisecond // nhịp đọc GCC (transport-cc của khách ~100 ms/lần)
	congOverN     = 3                      // số mẫu "overuse" LIỀN NHAU mới báo (≥ 300 ms — bỏ rung lắc lẻ)
	congDlyFrac   = 0.85                   // mục tiêu theo trễ < 0,85 × đang gửi = phải hạ thật (GCC hạ = 0,85 × tốc độ khách nhận)
	congMinSent   = 300                    // kbps — gửi ít hơn thì không báo (màn đứng yên / khung nhỏ)
	congGapMs     = 1500                   // khoảng cách tối thiểu 2 lần báo của 1 phiên (chung "gcc" + "q" + "pli")
	qKeyGapMs     = 1000                   // xin khung khoá do hàng đệm đầy: thưa ≥ 1 giây
	keyRetryMs    = 1000                   // đang chờ khung khoá: ≥ 1 giây chưa xin lại thì xin lại (au)
	pliGapMs      = 800                    // 13/12b: giãn PLI từ khách ≥ 800 ms (tránh bão khung khoá 2K trên 4G/5G)
	pliStormWinMs = 4000                   // 13/12b: ≥ 2 PLI trong 4 giây khi đang gửi ≥ 300 kbps → báo R_CONG "pli"
	pliCongGapMs  = 4000                   // 14/12b: giãn 2 lần báo R_CONG "pli" ≥ 4 giây + đặt lại pliAt sau khi báo (chống vòng xoáy hạ 19 Mbps → 180 kbps)
)

// gccSample: 1 mẫu GCC + tốc độ gửi thật, đưa vào bộ quyết định.
type gccSample struct {
	at   int64   // unix ms
	over bool    // GCC báo "overuse" (trễ đang dồn)
	tgt  int     // kbps — mục tiêu GCC (GetTargetBitrate = min(theo trễ, theo mất gói))
	dly  int     // kbps — mục tiêu theo trễ ("delayTargetBitrate"); 0 = GCC chưa có số
	sent int     // kbps — đã gửi ~500 ms qua
	ms   float64 // ước lượng trễ GCC ("delayEstimate", ms — xu hướng trễ đã nhân hệ số, so với ngưỡng "delayThreshold")
}

// congMsg: dữ liệu R_CONG gửi bluestream.
type congMsg struct {
	Why  string  `json:"why"`
	Tgt  int     `json:"tgt"`
	Dly  int     `json:"dly"`
	Sent int     `json:"sent"`
	Ms   float64 `json:"ms"`
}

func (g gccSample) msg(why string) congMsg {
	return congMsg{Why: why, Tgt: g.tgt, Dly: g.dly, Sent: g.sent, Ms: g.ms}
}

// congState: bộ quyết định R_CONG của 1 phiên (hàm THUẦN — không khoá, không đồng hồ; người gọi giữ sess.congMu).
type congState struct {
	overN      int       // số mẫu "overuse" liền nhau
	fired      bool      // đã báo lần nào chưa
	last       int64     // unix ms lần báo gần nhất (chung "gcc" + "q" + "pli")
	cur        gccSample // mẫu gần nhất (điền số cho R_CONG "q" / "pli")
	pliAt      int64     // 13/12b: thời điểm PLI gần trước đó (unix ms)
	pliCutAt   int64     // 14/12b: thời điểm báo R_CONG "pli" gần nhất (giãn ≥ 4 giây chống hạ dồn về 180 kbps)
}

// gcc nhận 1 mẫu 100 ms → true = báo R_CONG "gcc" ngay. Đủ cả: "overuse" ≥ 3 mẫu liền · dly < 0,85 × sent · sent ≥ 300 kbps
// · cách lần báo trước ≥ 1500 ms. dly = 0 (GCC chưa có số: Stats rỗng của pion ghi sẵn "overuse") → không tính.
func (c *congState) gcc(g gccSample) bool {
	c.cur = g
	if !g.over || g.dly <= 0 {
		c.overN = 0
		return false
	}
	c.overN++
	if c.overN < congOverN || g.sent < congMinSent || float64(g.dly) >= congDlyFrac*float64(g.sent) {
		return false
	}
	return c.gap(g.at)
}

// q: hàng đệm đầy (bỏ khung) → true = báo R_CONG "q" (chung khoảng cách 1500 ms với "gcc").
func (c *congState) q(at int64) bool { return c.gap(at) }

// pli: 14/12b — khách gửi ≥ 2 PLI trong 4 giây khi đang gửi ≥ 300 kbps → báo R_CONG "pli", giãn ≥ 4 giây giữa 2 lần báo
// và đặt lại pliAt sau khi báo để bộ nén kịp hạ bitrate (không còn hạ liên hoàn 6 lần trong 12 giây về 180 kbps).
func (c *congState) pli(at int64) bool {
	if c.pliCutAt > 0 && at-c.pliCutAt < pliCongGapMs {
		return false
	}
	prev := c.pliAt
	c.pliAt = at
	if prev == 0 || at-prev > pliStormWinMs || c.cur.sent < congMinSent {
		return false
	}
	if !c.gap(at) {
		return false
	}
	c.pliCutAt = at
	c.pliAt = 0
	return true
}

func (c *congState) gap(at int64) bool {
	if c.fired && at-c.last < congGapMs {
		return false
	}
	c.fired, c.last = true, at
	return true
}

// gccRead đọc 1 mẫu GCC (đã kiểm ở interceptor v0.1.53, gcc.SendSideBWE.GetStats): "usage" chuỗi "overuse" / "normal" / "underuse"
// · "delayTargetBitrate" int (bps) · "delayEstimate" float64 (ms). Thiếu khoá / khác kiểu → bỏ qua êm (over = false, dly = 0, ms = 0).
func gccRead(e cc.BandwidthEstimator) gccSample {
	g := gccSample{tgt: e.GetTargetBitrate() / 1000}
	st := e.GetStats()
	if u, ok := st["usage"].(string); ok {
		g.over = u == "overuse"
	}
	if v, ok := numOf(st["delayTargetBitrate"]); ok && v > 0 {
		g.dly = int(v / 1000)
	}
	if v, ok := numOf(st["delayEstimate"]); ok {
		g.ms = math.Round(v*10) / 10
	}
	return g
}

// numOf: số trong map GetStats (int / int64 / float64…) → float64; NaN / vô cực / kiểu khác → false.
func numOf(v any) (float64, bool) {
	var f float64
	switch x := v.(type) {
	case int:
		f = float64(x)
	case int64:
		f = float64(x)
	case int32:
		f = float64(x)
	case uint64:
		f = float64(x)
	case float64:
		f = x
	case float32:
		f = float64(x)
	default:
		return 0, false
	}
	if math.IsNaN(f) || math.IsInf(f, 0) {
		return 0, false
	}
	return f, true
}

// rateWin: tốc độ gửi (kbps) trong ~500 ms gần nhất từ bộ đếm byte cộng dồn (vòng 6 mẫu × 100 ms).
type rateWin struct {
	at [6]int64 // unix ms
	b  [6]int64
	n  int
}

func (w *rateWin) add(at, b int64) int {
	w.at[w.n%len(w.at)], w.b[w.n%len(w.b)] = at, b
	w.n++
	old := 0 // mẫu cũ nhất còn giữ
	if w.n > len(w.at) {
		old = w.n % len(w.at)
	}
	dt := at - w.at[old]
	if dt <= 0 {
		return 0
	}
	return int((b - w.b[old]) * 8 / dt) // bit / ms = kbps
}

// congLoop: 1 goroutine / phiên — đọc GCC mỗi 100 ms, quá tải kéo dài thì báo bluestream NGAY bằng R_CONG "gcc" (trước: bluestream chỉ
// thấy "bwe" trong STATS 1 lần/giây + Receiver Report ~1 giây/lần → hạ bitrate chậm 1–3 giây, 4G khựng). Thoát khi phiên đóng.
func (s *server) congLoop(ss *sess) {
	t := time.NewTicker(congTick)
	defer t.Stop()
	var w rateWin
	for {
		var now time.Time
		select {
		case <-ss.done:
			return
		case now = <-t.C:
		}
		if ss.closed.Load() {
			return
		}
		g := gccSample{}
		if e, ok := ss.bwe.Load().(cc.BandwidthEstimator); ok && e != nil {
			g = gccRead(e)
		}
		g.at = now.UnixMilli()
		g.sent = w.add(g.at, ss.bytes.Load())
		ss.congMu.Lock()
		fire := ss.cong.gcc(g)
		ss.congMu.Unlock()
		if fire && s.ctl != nil {
			s.ctl.sendJSON(tCong, ss.sid, g.msg("gcc"))
		}
	}
}

// congQ: hàng đệm đầy (bỏ khung) → R_CONG "q" với số GCC / tốc độ gửi của mẫu gần nhất (chung khoảng cách 1500 ms với "gcc").
func (s *server) congQ(ss *sess) {
	ss.congMu.Lock()
	fire := ss.cong.q(time.Now().UnixMilli())
	g := ss.cong.cur
	ss.congMu.Unlock()
	if fire && s.ctl != nil {
		s.ctl.sendJSON(tCong, ss.sid, g.msg("q"))
	}
}

// congPLI: 13/12b — khách xin khung khoá liên tục (≥ 2 PLI / 4 giây, đang gửi ≥ 300 kbps) → báo bluestream hạ bitrate ngay (R_CONG "pli").
func (s *server) congPLI(ss *sess, at int64) {
	ss.congMu.Lock()
	fire := ss.cong.pli(at)
	g := ss.cong.cur
	ss.congMu.Unlock()
	if fire && s.ctl != nil {
		s.ctl.sendJSON(tCong, ss.sid, g.msg("pli"))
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

// paceKeySpread: 14/12b — rải khung khoá (I-frame) êm hơn để tránh burst 100–250 Mbps gây trạm 4G/5G tail-drop gói RTP.
// Tốc độ rải kẹp trong [8 Mbps, 35 Mbps] (≈ 1,8 × bwe), tổng thời gian ≤ 45 ms khi hàng chờ rỗng (có khung mới chờ → chia đôi).
func paceKeySpread(totalBytes int, frameGap time.Duration, bweBps int, queued int) time.Duration {
	rate := paceMinRate
	if bweBps > 0 {
		if r := 1.8 * float64(bweBps); r > rate {
			rate = r
		}
	}
	if rate > paceKeyMaxRate {
		rate = paceKeyMaxRate
	}
	spread := time.Duration(float64(totalBytes*8) / rate * float64(time.Second))
	capDur := paceKeyMaxCap
	if frameGap > 0 && frameGap < 16*time.Millisecond {
		capDur = 30 * time.Millisecond
	}
	if spread < paceMinCap {
		spread = paceMinCap
	}
	if spread > capDur {
		spread = capDur
	}
	if queued > 0 {
		spread /= 2
	}
	return spread
}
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
	batchSz := paceBatch
	var spread time.Duration
	if f.key {
		spread = paceKeySpread(totalBytes, d, bweBps, queued)
		batchSz = paceKeyBatch
	} else {
		spread = paceSpread(totalBytes, d, bweBps, queued)
	}
	batches := (len(pkts) + batchSz - 1) / batchSz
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
			if wait := time.Until(target); wait >= paceMinSleep {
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
		start := bi * batchSz
		end := start + batchSz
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
		// kênh đầy (đường gửi không kịp) → bỏ khung, đánh dấu chờ khung khoá và xin khung khoá (10/12aa: thưa ≥ 1 giây)
		ss.qdrop.Add(1)
		ss.keyed.Store(false)
		s.askKeyQ(ss)
		s.congQ(ss) // 10/12aa: báo bluestream hạ bitrate ngay (R_CONG "q")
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
			if ss.qKeyDue.Load() {
				s.askKeyQ(ss) // 10/12aa: lần xin khung khoá do hàng đệm đầy đang hẹn → đủ 1 giây thì xin
			} else if time.Now().UnixMilli()-ss.lastPLI.Load() >= keyRetryMs {
				// 10/12aa: đang chờ khung khoá mà ≥ 1 giây chưa xin lại → xin lại. Lần xin trước có thể bị gộp vào cửa sổ 300 ms của PLI
				// (hàng đệm tràn ngay sau khung khoá vừa tới) hoặc lạc khi bộ nén đang bật lại — khung khoá định kỳ nay 15 giây, không chờ nổi.
				s.askKey(ss)
			}
			return // chờ khung khoá đầu tiên → trình duyệt giải mã sạch, không ô vuông
		}
		ss.keyed.Store(true)
		ss.qKeyDue.Store(false)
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

// ---------------- 10/12aa · TURN (UDP thật qua VPS) ----------------
//
// Máy chủ sau NAT: khách 4G trước vào qua ứng viên "cbvps" (VPS:cổng → frps → 1 đường TCP chung → frpc → cbrtc) = UDP nhét trong TCP
// (mất 1 gói ở chặng máy chủ↔VPS là mọi khách cùng khựng, đệm phồng). TURN: cbrtc tự xin 1 cổng UDP trên VPS (coturn) — gói đi UDP
// thật cả 2 chặng. Ứng viên relay UDP của pion có priority ≈ 8,3 triệu (> 1000 — bluestream hạ "cbvps" xuống 1000 khi answer có relay).

const (
	gatherWait   = 1500 * time.Millisecond // trần chờ gom ứng viên trước khi trả answer (như 10.12a)
	turnTTL      = 7 * 24 * time.Hour      // hạn mật khẩu REST
	turnFailMax  = 2                       // số phiên LIỀN NHAU có TURN mà không gom được relay → tạm bỏ TURN
	turnPause    = 5 * time.Minute         // thời gian tạm bỏ
	turnMaxURL   = 200
	turnMinKey   = 16
	turnMaxKey   = 128
	turnUserTail = ":cb" // username REST = "<unix hết hạn>:cb"
)

// turnConf: 1 cấu hình TURN hợp lệ (T_CONF). key KHÔNG BAO GIỜ được ghi nhật ký / đưa vào lỗi.
type turnConf struct {
	url  string // "turn:HOST:3478?transport=udp"
	key  string // khoá chung coturn static-auth-secret (hex, dùng nguyên chuỗi ASCII)
	host string // chỉ để ghi nhật ký
}

var (
	errTurnURL = errors.New("địa chỉ TURN sai")
	errTurnKey = errors.New("khoá TURN sai") // không kèm khoá
)

// parseTurn kiểm 1 cặp (turn, key) của T_CONF (chỉ UDP turn:). (nil, nil) = tắt TURN; lỗi = bỏ qua cả lệnh.
func parseTurn(turn, key string) (*turnConf, error) {
	if turn == "" {
		return nil, nil
	}
	if len(turn) > turnMaxURL || !strings.HasPrefix(turn, "turn:") {
		return nil, errTurnURL
	}
	if n := len(key); n < turnMinKey || n > turnMaxKey || !isHex(key) {
		return nil, errTurnKey
	}
	u, err := stun.ParseURI(turn) // cùng bộ đọc với pion → URL qua được đây thì NewPeerConnection không vấp
	if err != nil || u.Scheme != stun.SchemeTypeTURN || u.Host == "" || u.Port < 1 || u.Port > 65535 {
		return nil, errTurnURL
	}
	return &turnConf{url: turn, key: key, host: u.Host}, nil
}

// parseTurnTLS kiểm 1 cặp (turn_tls, key_tls) của T_CONF — cho phép turns: (TLS 5349/443) hoặc turn:...?transport=tcp (14/12a).
func parseTurnTLS(turn, key string) (*turnConf, error) {
	if turn == "" {
		return nil, nil
	}
	if len(turn) > turnMaxURL || (!strings.HasPrefix(turn, "turns:") && !strings.HasPrefix(turn, "turn:")) {
		return nil, errTurnURL
	}
	if n := len(key); n < turnMinKey || n > turnMaxKey || !isHex(key) {
		return nil, errTurnKey
	}
	u, err := stun.ParseURI(turn)
	if err != nil || (u.Scheme != stun.SchemeTypeTURNS && u.Scheme != stun.SchemeTypeTURN) || u.Host == "" || u.Port < 1 || u.Port > 65535 {
		return nil, errTurnURL
	}
	return &turnConf{url: turn, key: key, host: u.Host}, nil
}

func isHex(s string) bool {
	for i := 0; i < len(s); i++ {
		c := s[i]
		if (c < '0' || c > '9') && (c < 'a' || c > 'f') && (c < 'A' || c > 'F') {
			return false
		}
	}
	return true
}

// turnCred: mật khẩu REST chuẩn coturn use-auth-secret — username = "<unix hết hạn = now + 7 ngày>:cb",
// credential = base64(HMAC-SHA1(khoá ASCII, username)).
func turnCred(key string, now time.Time) (user, pass string) {
	user = strconv.FormatInt(now.Add(turnTTL).Unix(), 10) + turnUserTail
	m := hmac.New(sha1.New, []byte(key))
	m.Write([]byte(user))
	return user, base64.StdEncoding.EncodeToString(m.Sum(nil))
}

// hasRelay: answer có ứng viên relay (TURN gom được).
func hasRelay(sdp string) bool { return strings.Contains(sdp, " typ relay") }

type iceExtra struct {
	URLs       []string `json:"urls"`
	Username   string   `json:"username,omitempty"`
	Credential string   `json:"credential,omitempty"`
}

func parseExtraICE(raw []iceExtra) []webrtc.ICEServer {
	var out []webrtc.ICEServer
	for _, x := range raw {
		var urls []string
		for _, u := range x.URLs {
			u = strings.TrimSpace(u)
			if len(u) == 0 || len(u) > turnMaxURL {
				continue
			}
			pu, err := stun.ParseURI(u)
			if err != nil || pu.Host == "" || pu.Port < 1 || pu.Port > 65535 {
				continue
			}
			if pu.Scheme != stun.SchemeTypeSTUN && pu.Scheme != stun.SchemeTypeTURN && pu.Scheme != stun.SchemeTypeTURNS {
				continue
			}
			urls = append(urls, u)
		}
		if len(urls) == 0 {
			continue
		}
		sv := webrtc.ICEServer{URLs: urls}
		if x.Username != "" {
			sv.Username = x.Username
			sv.Credential = x.Credential
			sv.CredentialType = webrtc.ICECredentialTypePassword
		}
		out = append(out, sv)
	}
	return out
}

func iceNeedsTCP(list []webrtc.ICEServer) bool {
	for _, s := range list {
		for _, u := range s.URLs {
			ul := strings.ToLower(u)
			if strings.HasPrefix(ul, "turns:") || strings.Contains(ul, "transport=tcp") {
				return true
			}
		}
	}
	return false
}

// setConf xử lý T_CONF. Sai → ghi 1 dòng ngắn, bỏ qua (giữ cấu hình cũ). Không có trường nào → không đổi phần đó.
func (s *server) setConf(body []byte) {
	var m struct {
		Turn     *string    `json:"turn"`
		Key      string     `json:"key"`
		TurnVPS  *string    `json:"turn_vps"`
		KeyVPS   string     `json:"key_vps"`
		TurnTLS  *string    `json:"turn_tls"`
		KeyTLS   string     `json:"key_tls"`
		IceExtra *[]iceExtra `json:"ice_extra"`
	}
	if err := json.Unmarshal(body, &m); err != nil {
		logf("T_CONF sai (không đọc được JSON) — bỏ qua")
		return
	}
	if m.Turn != nil {
		c, err := parseTurn(*m.Turn, m.Key)
		if err != nil {
			logf("T_CONF sai (%v) — bỏ qua, giữ cấu hình cũ", err)
		} else {
			s.turnSet(c)
		}
	}
	if m.TurnVPS != nil {
		c, err := parseTurn(*m.TurnVPS, m.KeyVPS)
		if err != nil {
			logf("T_CONF VPS sai (%v) — bỏ qua, giữ cấu hình cũ", err)
		} else {
			s.turnSetVPS(c)
		}
	}
	if m.TurnTLS != nil {
		c, err := parseTurnTLS(*m.TurnTLS, m.KeyTLS)
		if err != nil {
			logf("T_CONF TLS sai (%v) — bỏ qua, giữ cấu hình cũ", err)
		} else {
			s.turnSetTLS(c)
		}
	}
	if m.IceExtra != nil {
		list := parseExtraICE(*m.IceExtra)
		s.turnMu.Lock()
		if len(list) == 0 {
			if s.cfICE.Load() != nil {
				s.cfICE.Store(nil)
				logf("ICE bổ sung (Cloudflare TURN): tắt")
			}
		} else {
			cp := append([]webrtc.ICEServer(nil), list...)
			s.cfICE.Store(&cp)
			s.turnVPSFail, s.turnVPSOff = 0, time.Time{}
			logf("ICE bổ sung (Cloudflare TURN): bật (%d mục)", len(cp))
		}
		s.turnMu.Unlock()
	}
}

func (s *server) turnSetTLS(c *turnConf) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	old := s.turnTLSC.Load()
	if c == nil {
		if old != nil {
			s.turnTLSC.Store(nil)
			logf("TURNS TLS (4G/5G): tắt")
		}
		return
	}
	if old != nil && old.url == c.url && old.key == c.key {
		return
	}
	s.turnTLSC.Store(c)
	s.turnVPSFail, s.turnVPSOff = 0, time.Time{}
	logf("TURNS TLS (4G/5G): bật %s", c.host)
}

func (s *server) turnPickRelay4G(now time.Time) (*turnConf, *turnConf, []webrtc.ICEServer) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	if now.Before(s.turnVPSOff) {
		return nil, nil, nil
	}
	vc := s.turnVPSC.Load()
	vt := s.turnTLSC.Load()
	var cf []webrtc.ICEServer
	if p := s.cfICE.Load(); p != nil {
		cf = append(cf, (*p)...)
	}
	return vc, vt, cf
}

func (s *server) turnSetVPS(c *turnConf) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	old := s.turnVPSC.Load()
	if c == nil {
		if old != nil {
			s.turnVPSC.Store(nil)
			logf("TURN VPS (4G/5G): tắt")
		}
		return
	}
	if old != nil && old.url == c.url && old.key == c.key {
		return
	}
	s.turnVPSC.Store(c)
	s.turnVPSFail, s.turnVPSOff = 0, time.Time{}
	logf("TURN VPS (4G/5G): bật %s", c.host)
}

func (s *server) turnPickVPS(now time.Time) *turnConf {
	c := s.turnVPSC.Load()
	if c == nil {
		return nil
	}
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	if now.Before(s.turnVPSOff) {
		return nil
	}
	return c
}

func (s *server) turnDoneVPS(c *turnConf, ok bool, now time.Time) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	if c == nil || c != s.turnVPSC.Load() {
		return
	}
	if ok {
		s.turnVPSFail, s.turnVPSOff = 0, time.Time{}
		return
	}
	if now.Before(s.turnVPSOff) {
		return
	}
	s.turnVPSFail++
	if s.turnVPSFail >= turnFailMax {
		s.turnVPSFail, s.turnVPSOff = 0, now.Add(turnPause)
		logf("TURN VPS (4G/5G): %d phiên liền không gom được ứng viên relay (%s) → tạm bỏ %v", turnFailMax, c.host, turnPause)
	}
}

// turnSet lưu cấu hình (nil = tắt). Gửi lại y hệt → giữ bộ đếm hỏng / tạm bỏ; cấu hình mới → thử lại ngay.
func (s *server) turnSet(c *turnConf) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	old := s.turnC.Load()
	if c == nil {
		if old != nil {
			s.turnC.Store(nil)
			logf("TURN: tắt")
		}
		return
	}
	if old != nil && old.url == c.url && old.key == c.key {
		return
	}
	s.turnC.Store(c)
	s.turnFail, s.turnOff = 0, time.Time{}
	logf("TURN: bật %s", c.host)
}

// turnPick: TURN cho phiên sắp mở — nil = không dùng (chưa cấu hình / đang tạm bỏ).
func (s *server) turnPick(now time.Time) *turnConf {
	c := s.turnC.Load()
	if c == nil {
		return nil
	}
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	if now.Before(s.turnOff) {
		return nil
	}
	return c
}

// turnDone: kết quả gom ứng viên của 1 phiên có TURN. Có relay → đặt lại (cả tạm bỏ); không có 2 lần liền → tạm bỏ 5 phút, ghi 1 dòng.
// Kết quả của cấu hình cũ (đã đổi giữa chừng) / phiên mở trước khi tạm bỏ → không tính.
func (s *server) turnDone(c *turnConf, ok bool, now time.Time) {
	s.turnMu.Lock()
	defer s.turnMu.Unlock()
	if c == nil || c != s.turnC.Load() {
		return
	}
	if ok {
		s.turnFail, s.turnOff = 0, time.Time{}
		return
	}
	if now.Before(s.turnOff) {
		return
	}
	s.turnFail++
	if s.turnFail >= turnFailMax {
		s.turnFail, s.turnOff = 0, now.Add(turnPause)
		logf("TURN: %d phiên liền không gom được ứng viên relay (%s) → tạm bỏ %v", turnFailMax, c.host, turnPause)
	}
}

// iceFor: máy STUN (cờ -stun) + 1 TURN (nếu dùng) cho 1 phiên.
func (s *server) iceFor(c *turnConf, now time.Time) []webrtc.ICEServer {
	return s.iceForMulti(c, nil, nil, now)
}

// iceForMulti: STUN + TURN UDP + TURNS TLS + ICE bổ sung (Cloudflare Realtime TURN) cho 1 phiên.
func (s *server) iceForMulti(c *turnConf, cTLS *turnConf, extra []webrtc.ICEServer, now time.Time) []webrtc.ICEServer {
	out := make([]webrtc.ICEServer, 0, len(s.ice)+len(extra)+2)
	out = append(out, s.ice...)
	if len(extra) > 0 {
		out = append(out, extra...)
	}
	if c != nil {
		user, pass := turnCred(c.key, now)
		out = append(out, webrtc.ICEServer{URLs: []string{c.url}, Username: user, Credential: pass, CredentialType: webrtc.ICECredentialTypePassword})
	}
	if cTLS != nil {
		user, pass := turnCred(cTLS.key, now)
		out = append(out, webrtc.ICEServer{URLs: []string{cTLS.url}, Username: user, Credential: pass, CredentialType: webrtc.ICECredentialTypePassword})
	}
	return out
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

// hasRealIface: còn ít nhất 1 card mạng "thật" (bật, không ảo, không loopback) có IPv4 dùng được. Không đọc được danh sách → coi như có.
func hasRealIface() bool {
	ifs, err := net.Interfaces()
	if err != nil {
		return true
	}
	for _, it := range ifs {
		if it.Flags&net.FlagUp == 0 || it.Flags&net.FlagLoopback != 0 || badIface(it.Name) {
			continue
		}
		as, _ := it.Addrs()
		for _, a := range as {
			if ipn, ok := a.(*net.IPNet); ok && ipn.IP.To4() != nil && !ipn.IP.IsLoopback() && !ipn.IP.IsLinkLocalUnicast() {
				return true
			}
		}
	}
	return false
}

// setup: cấu hình mạng chung cho mọi phiên (main và bài thử dùng CHUNG → thử đúng cấu hình thật).
func (s *server) setup(mux ice.UDPMux, pub, stuns []string) {
	s.se.SetICEUDPMux(mux)
	s.se.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	s.se.SetInterfaceFilter(func(n string) bool { return !badIface(n) })
	s.se.SetIPFilter(func(ip net.IP) bool { return ip.To4() != nil && !ip.IsLinkLocalUnicast() && !ip.IsLoopback() })
	s.se.SetICEMulticastDNSMode(ice.MulticastDNSModeDisabled)
	s.se.SetICETimeouts(5*time.Second, 12*time.Second, 2*time.Second)
	s.se.SetIncludeLoopbackCandidate(false)
	// IP công cộng (modem đã chuyển cổng UDP này về máy chủ — UPnP / mở tay): báo THÊM ứng viên IP công cộng : cổng UDP chung,
	// giữ ứng viên IP LAN (khách cùng mạng). Khách 4G (NAT đối xứng) nối thẳng vào được, không cần đục lỗ.
	if len(pub) > 0 {
		if err := s.se.SetICEAddressRewriteRules(webrtc.ICEAddressRewriteRule{
			External: pub, AsCandidateType: webrtc.ICECandidateTypeHost, Mode: webrtc.ICEAddressRewriteAppend,
		}); err != nil {
			logf("không đặt được IP công cộng %v: %v", pub, err)
		}
	}
	for _, u := range stuns {
		s.ice = append(s.ice, webrtc.ICEServer{URLs: []string{u}})
	}
	// 10/12aa · TURN: pion (ice v4.4.10) gom relay bằng socket RIÊNG (không qua UDP mux — đã kiểm: mux + chỉ UDP4 vẫn ra "typ relay"),
	// gắn vào từng IP qua bộ lọc card / IP. Máy không còn card "thật" nào (vd card chính là vEthernet của Hyper-V) → riêng phiên có TURN
	// bỏ lọc tên card (vẫn bỏ loopback / link-local), không thì không có IP nào để gắn = không bao giờ có relay. TURN tắt: y như 10.12a.
	s.seTurn = s.se
	if !hasRealIface() {
		s.seTurn.SetInterfaceFilter(func(string) bool { return true })
	}
	s.seTurnTLS = s.seTurn
	s.seTurnTLS.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4, webrtc.NetworkTypeTCP4})
}

// hello: báo bluestream phiên bản + cổng UDP + tính năng (10/12aa: "caps").
func (s *server) hello() {
	s.ctl.sendJSON(tHello, 0, map[string]any{"ver": VER, "udp": *udpPort, "caps": caps})
}

// serve đọc lệnh của bluestream tới khi đường nội bộ đứt (trả lỗi đọc, io.EOF = bluestream đóng êm).
func (s *server) serve(r io.Reader) error {
	for {
		t, sid, body, err := readFrame(r)
		if err != nil {
			return err
		}
		switch t {
		case tOffer:
			go s.open(sid, body)
		case tAU:
			s.au(sid, body)
		case tClose:
			s.close(sid, "bluestream đóng")
		case tConf:
			s.setConf(body) // 10/12aa (bluestream gửi sid 0) — chỉ áp dụng cho phiên mở sau
		}
	}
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
	srv.setup(mux, splitList(*pubIPs), splitList(*stunSrv))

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
	srv.hello()

	if err := srv.serve(r); !errors.Is(err, io.EOF) {
		logf("đường nội bộ lỗi: %v", err)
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

package main

// 06/12k · playout-delay: máy chủ báo trình duyệt / app "phát ngay, đệm tối đa max ms" (giảm trễ trên 4G/5G).

import (
	"bufio"
	"bytes"
	"encoding/binary"
	"encoding/json"
	"net"
	"regexp"
	"strconv"
	"testing"
	"time"

	"github.com/pion/rtp"
	"github.com/pion/webrtc/v4"
)

func TestPdPayload(t *testing.T) {
	cases := []struct {
		min, max int
		ok       bool
		want     []byte
	}{
		{0, 100, true, []byte{0x00, 0x00, 0x0A}},
		{0, 0, true, []byte{0x00, 0x00, 0x00}},
		{20, 120, true, []byte{0x00, 0x20, 0x0C}},
		{0, 40950, true, []byte{0x00, 0x0F, 0xFF}},
		{-1, 100, false, nil},
		{0, -1, false, nil},
		{50, 20, false, nil},
		{0, 40960, false, nil},
	}
	for _, c := range cases {
		b, ok := pdPayload(c.min, c.max)
		if ok != c.ok || !bytes.Equal(b, c.want) {
			t.Fatalf("pdPayload(%d, %d) = %x %v, cần %x %v", c.min, c.max, b, ok, c.want, c.ok)
		}
		if ok {
			var e rtp.PlayoutDelayExtension
			if err := e.Unmarshal(b); err != nil || int(e.MinDelay)*10 != (c.min+5)/10*10 || int(e.MaxDelay)*10 != (c.max+5)/10*10 {
				t.Fatalf("pdPayload(%d, %d) giải ngược sai: %+v %v", c.min, c.max, e, err)
			}
		}
	}
}

func TestPacketizePlayoutDelayEveryPacket(t *testing.T) {
	ss := newSess(1, &recTrack{})
	pkts := ss.packetizeFrame(makeFakeH264(40_000), 1234)
	for i, p := range pkts {
		if p.Header.Extension || p.Header.GetExtension(5) != nil {
			t.Fatalf("gói %d: chưa bật playout-delay mà đã có extension", i)
		}
	}
	ss.pdID, ss.pdBuf = 5, []byte{0x00, 0x00, 0x0A}
	pkts = ss.packetizeFrame(makeFakeH264(40_000), 4321)
	if len(pkts) < 30 {
		t.Fatalf("khung 40 KB phải ra nhiều gói, nhận %d", len(pkts))
	}
	for i, p := range pkts {
		if got := p.Header.GetExtension(5); !bytes.Equal(got, ss.pdBuf) {
			t.Fatalf("gói %d: playout-delay = %x, cần %x", i, got, ss.pdBuf)
		}
		raw, err := p.Marshal()
		if err != nil {
			t.Fatalf("gói %d không đóng được: %v", i, err)
		}
		var q rtp.Packet
		if err := q.Unmarshal(raw); err != nil || !bytes.Equal(q.Header.GetExtension(5), ss.pdBuf) || q.Timestamp != 4321 {
			t.Fatalf("gói %d đọc lại sai: %v ext=%x ts=%d", i, err, q.Header.GetExtension(5), q.Timestamp)
		}
	}
}

var extmapRx = regexp.MustCompile(`(?m)^a=extmap:(\d+)(?:/\S+)? ` + regexp.QuoteMeta(pdURI) + `\s*$`)

// Thoả thuận THẬT bằng pion (bên đề nghị giống Chrome: có / không có playout-delay) → câu trả lời cbrtc, số hiệu, gói RTP thật tới nơi.
func TestPlayoutDelayNegotiationEndToEnd(t *testing.T) {
	for _, tc := range []struct {
		name               string
		offerPD, askPD, on bool
	}{
		{"bên kia có + máy chủ xin → bật", true, true, true},
		{"bên kia KHÔNG có → không gửi", false, true, false},
		{"máy chủ không xin → như 06.12b", true, false, false},
	} {
		t.Run(tc.name, func(t *testing.T) { runPD(t, tc.offerPD, tc.askPD, tc.on) })
	}
}

func runPD(t *testing.T, offerPD, askPD, wantOn bool) {
	c1, c2 := net.Pipe()
	defer c1.Close()
	defer c2.Close()
	srv := &server{ctl: &ctl{c: c1, w: bufio.NewWriter(c1)}, sessions: map[uint32]*sess{}}
	ansCh := make(chan map[string]any, 1)
	go func() {
		for {
			typ, _, body, err := readFrame(c2)
			if err != nil {
				return
			}
			if typ == tAnswer {
				var m map[string]any
				_ = json.Unmarshal(body, &m)
				ansCh <- m
			}
		}
	}()

	m := &webrtc.MediaEngine{}
	if err := m.RegisterCodec(webrtc.RTPCodecParameters{RTPCodecCapability: webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeH264, ClockRate: 90000,
		SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e01f"}, PayloadType: 102}, webrtc.RTPCodecTypeVideo); err != nil {
		t.Fatal(err)
	}
	if err := m.RegisterHeaderExtension(webrtc.RTPHeaderExtensionCapability{URI: "urn:ietf:params:rtp-hdrext:toffset"}, webrtc.RTPCodecTypeVideo); err != nil {
		t.Fatal(err)
	}
	if offerPD {
		if err := m.RegisterHeaderExtension(webrtc.RTPHeaderExtensionCapability{URI: pdURI}, webrtc.RTPCodecTypeVideo); err != nil {
			t.Fatal(err)
		}
	}
	pc, err := webrtc.NewAPI(webrtc.WithMediaEngine(m)).NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		t.Fatal(err)
	}
	defer pc.Close()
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
	offer, err := pc.CreateOffer(nil)
	if err != nil {
		t.Fatal(err)
	}
	g := webrtc.GatheringCompletePromise(pc)
	if err := pc.SetLocalDescription(offer); err != nil {
		t.Fatal(err)
	}
	<-g
	o := map[string]any{"sdp": pc.LocalDescription().SDP, "kbps": 3000}
	if askPD {
		o["pd"] = []int{0, 100}
	}
	ob, _ := json.Marshal(o)
	go srv.open(9, ob)
	var ans map[string]any
	select {
	case ans = <-ansCh:
	case <-time.After(10 * time.Second):
		t.Fatal("cbrtc không trả lời")
	}
	defer srv.close(9, "xong bài kiểm")
	sdp, _ := ans["sdp"].(string)
	if sdp == "" {
		t.Fatalf("câu trả lời lỗi: %v", ans)
	}
	mm := extmapRx.FindStringSubmatch(sdp)
	_, hasPD := ans["pd"]
	srv.mu.Lock()
	ss := srv.sessions[9]
	srv.mu.Unlock()
	if ss == nil {
		t.Fatal("không có phiên 9")
	}
	if wantOn != (mm != nil) || wantOn != hasPD || wantOn != (ss.pdID > 0) {
		t.Fatalf("playout-delay bật=%v nhưng: extmap trong trả lời %v · trường pd %v · pdID %d", wantOn, mm != nil, hasPD, ss.pdID)
	}
	if wantOn {
		id, _ := strconv.Atoi(mm[1])
		if int(ss.pdID) != id {
			t.Fatalf("số hiệu extension: cbrtc dùng %d, câu trả lời ghi %d", ss.pdID, id)
		}
	}
	if err := pc.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: sdp}); err != nil {
		t.Fatal(err)
	}
	deadline := time.Now().Add(10 * time.Second)
	for !ss.ready.Load() {
		if time.Now().After(deadline) {
			t.Fatal("ICE / DTLS không nối được trong 10 giây")
		}
		time.Sleep(20 * time.Millisecond)
	}
	body := make([]byte, 9, 9+4000)
	body[0] = 1
	var got *rtp.Packet
	for i := 0; i < 50 && got == nil; i++ {
		binary.BigEndian.PutUint64(body[1:9], uint64(1_000_000+i*16_667))
		srv.au(9, append(body[:9:9], makeFakeH264(3000)...))
		select {
		case got = <-pktCh:
		case <-time.After(100 * time.Millisecond):
		}
	}
	if got == nil {
		t.Fatal("bên nhận không thấy gói RTP nào")
	}
	if wantOn {
		id, _ := strconv.Atoi(mm[1])
		var e rtp.PlayoutDelayExtension
		if err := e.Unmarshal(got.Header.GetExtension(uint8(id))); err != nil || e.MinDelay != 0 || e.MaxDelay != 10 {
			t.Fatalf("gói tới nơi: playout-delay %+v (%v), cần min 0 · max 10 (=100 ms)", e, err)
		}
	} else {
		for _, id := range got.Header.GetExtensionIDs() {
			if bytes.Equal(got.Header.GetExtension(id), []byte{0, 0, 0x0A}) {
				t.Fatalf("không thoả thuận mà gói vẫn mang playout-delay (id %d)", id)
			}
		}
	}
}

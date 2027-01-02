// 02/01 · #166 — Bài kiểm đơn vị cho cbmock: bộ tách Annex-B H.264, bộ đọc Ogg Opus, gói TOUCH, lệnh land và quên mật khẩu.
package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"io"
	"math"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/coder/websocket"
)

func TestParseAnnexB_WithAUD(t *testing.T) {
	// AU 0: AUD (9) + SPS (7) + PPS (8) + IDR (5) với cả start code 4 byte và 3 byte
	// AU 1: AUD (9) + non-IDR slice (1)
	stream := []byte{
		0x00, 0x00, 0x00, 0x01, 0x09, 0x10, // AUD
		0x00, 0x00, 0x00, 0x01, 0x67, 0x64, 0x00, 0x29, // SPS
		0x00, 0x00, 0x01, 0x68, 0xEE, 0x3C, // PPS (3-byte start code)
		0x00, 0x00, 0x00, 0x01, 0x65, 0x88, 0x84, // IDR
		0x00, 0x00, 0x00, 0x01, 0x09, 0x30, // AUD khung 2
		0x00, 0x00, 0x01, 0x41, 0x9A, 0x22, // P-frame
	}

	aus := parseAnnexB(stream)
	if len(aus) != 2 {
		t.Fatalf("kỳ vọng 2 AU, nhận %d", len(aus))
	}
	if !aus[0].Key || !aus[0].Cfg {
		t.Fatalf("AU 0 phải là key=true & cfg=true, nhận key=%v cfg=%v", aus[0].Key, aus[0].Cfg)
	}
	if aus[1].Key || aus[1].Cfg {
		t.Fatalf("AU 1 phải là key=false & cfg=false, nhận key=%v cfg=%v", aus[1].Key, aus[1].Cfg)
	}
}

func TestParseAnnexB_WithoutAUD(t *testing.T) {
	stream := []byte{
		0x00, 0x00, 0x00, 0x01, 0x67, 0x42, // SPS
		0x00, 0x00, 0x00, 0x01, 0x68, 0xCE, // PPS
		0x00, 0x00, 0x00, 0x01, 0x65, 0x01, // IDR
		0x00, 0x00, 0x00, 0x01, 0x41, 0x02, // P1
		0x00, 0x00, 0x00, 0x01, 0x41, 0x03, // P2
	}
	aus := parseAnnexB(stream)
	if len(aus) != 3 {
		t.Fatalf("kỳ vọng 3 AU, nhận %d", len(aus))
	}
	if !aus[0].Key || !aus[0].Cfg {
		t.Fatalf("AU 0 phải có key+cfg")
	}
	if aus[1].Key || aus[2].Key {
		t.Fatalf("AU 1 và AU 2 không phải khung khoá")
	}
}

func TestParseAnnexB_RealClip(t *testing.T) {
	clip := filepath.Join("..", "clip.h264")
	raw, err := os.ReadFile(clip)
	if err != nil {
		t.Fatalf("không đọc được %s: %v", clip, err)
	}
	aus := parseAnnexB(raw)
	if len(aus) != 240 {
		t.Fatalf("clip.h264 phải có đúng 240 khung, nhận %d", len(aus))
	}
	keys := 0
	for i, au := range aus {
		if au.Key {
			keys++
			if i%60 != 0 {
				t.Fatalf("khung khoá lệch nhịp tại %d", i)
			}
			if !au.Cfg {
				t.Fatalf("khung khoá %d thiếu SPS/PPS (repeat-headers)", i)
			}
		}
	}
	if keys != 4 {
		t.Fatalf("kỳ vọng 4 khung khoá trong 240 khung, nhận %d", keys)
	}
}

func TestDecodeTouch(t *testing.T) {
	makePkt := func(a, ptr byte, nx, ny float64) []byte {
		b := make([]byte, 6)
		b[0] = a
		b[1] = ptr
		binary.BigEndian.PutUint16(b[2:4], uint16(math.Round(nx*65535)))
		binary.BigEndian.PutUint16(b[4:6], uint16(math.Round(ny*65535)))
		return b
	}

	cases := []struct {
		a, ptr byte
		x, y   float64
		via    string
	}{
		{0, 0, 0.5, 0.75, "in"},
		{2, 0, 0.5, 0.25, "in_fast"},
		{1, 0, 0.5, 0.25, "in"},
		{3, 2, 0.0, 1.0, "ws"},
	}

	for _, tc := range cases {
		ev, err := decodeTouch(makePkt(tc.a, tc.ptr, tc.x, tc.y), tc.via)
		if err != nil {
			t.Fatalf("decodeTouch lỗi: %v", err)
		}
		if ev.A != tc.a || ev.ID != tc.ptr || ev.Via != tc.via {
			t.Fatalf("sai trường: nhận %+v, muốn a=%d id=%d via=%s", ev, tc.a, tc.ptr, tc.via)
		}
		if math.Abs(ev.X-tc.x) > 0.001 || math.Abs(ev.Y-tc.y) > 0.001 {
			t.Fatalf("sai toạ độ: nhận (%.4f, %.4f), muốn (%.4f, %.4f)", ev.X, ev.Y, tc.x, tc.y)
		}
	}

	if _, err := decodeTouch([]byte{0, 0, 1}, "ws"); err == nil {
		t.Fatal("gói ngắn 3 byte phải trả lỗi")
	}
	if _, err := decodeTouch([]byte{9, 0, 0, 0, 0, 0}, "ws"); err == nil {
		t.Fatal("action=9 phải trả lỗi")
	}
}

func makeOggPage(hdrType byte, segs [][]byte) []byte {
	var lacing []byte
	var body []byte
	for _, pkt := range segs {
		rem := pkt
		for len(rem) >= 255 {
			lacing = append(lacing, 255)
			body = append(body, rem[:255]...)
			rem = rem[255:]
		}
		lacing = append(lacing, byte(len(rem)))
		body = append(body, rem...)
	}
	hdr := make([]byte, 27+len(lacing))
	copy(hdr[0:4], "OggS")
	hdr[4] = 0
	hdr[5] = hdrType
	hdr[26] = byte(len(lacing))
	copy(hdr[27:], lacing)
	return append(hdr, body...)
}

func TestParseOggOpus_SyntheticAndRealTone(t *testing.T) {
	head := append([]byte("OpusHead"), 1, 2, 0x38, 0x01, 0x80, 0xbb, 0x00, 0x00, 0, 0, 0)
	tags := append([]byte("OpusTags"), make([]byte, 16)...)
	// Gói dài > 255 byte để kiểm ghép nhiều đoạn lacing
	bigPkt := bytes.Repeat([]byte{0xAB}, 300)
	smallPkt := []byte{0xFC, 0x01, 0x02, 0x03}

	var buf bytes.Buffer
	buf.Write(makeOggPage(0x02, [][]byte{head}))
	buf.Write(makeOggPage(0x00, [][]byte{tags}))
	buf.Write(makeOggPage(0x04, [][]byte{bigPkt, smallPkt}))

	clip, err := parseOggOpus(buf.Bytes())
	if err != nil {
		t.Fatalf("parseOggOpus lỗi: %v", err)
	}
	if len(clip.Head) != 19 || string(clip.Head[:8]) != "OpusHead" {
		t.Fatalf("OpusHead sai: len=%d", len(clip.Head))
	}
	if len(clip.Packets) != 2 {
		t.Fatalf("kỳ vọng 2 gói âm thanh, nhận %d", len(clip.Packets))
	}
	if !bytes.Equal(clip.Packets[0], bigPkt) || !bytes.Equal(clip.Packets[1], smallPkt) {
		t.Fatalf("nội dung gói âm thanh không khớp")
	}

	// Kiểm tệp tone.ogg thật trong kho
	raw, err := os.ReadFile(filepath.Join("..", "tone.ogg"))
	if err != nil {
		t.Fatalf("không đọc được tone.ogg: %v", err)
	}
	if len(raw) >= 60*1024 {
		t.Fatalf("tone.ogg quá lớn: %d byte (yêu cầu < 60 KB)", len(raw))
	}
	realClip, err := parseOggOpus(raw)
	if err != nil {
		t.Fatalf("parseOggOpus(tone.ogg) lỗi: %v", err)
	}
	if len(realClip.Head) != 19 {
		t.Fatalf("tone.ogg OpusHead phải 19 byte, nhận %d", len(realClip.Head))
	}
	if len(realClip.Packets) < 180 || len(realClip.Packets) > 220 {
		t.Fatalf("tone.ogg 4 giây 20 ms phải có ~200 gói Opus, nhận %d", len(realClip.Packets))
	}
}

func TestParseAnnexB_RealClipLand(t *testing.T) {
	clip := filepath.Join("..", "clip-ngang.h264")
	raw, err := os.ReadFile(clip)
	if err != nil {
		t.Fatalf("không đọc được %s: %v", clip, err)
	}
	if len(raw) >= 120*1024 {
		t.Fatalf("clip-ngang.h264 quá lớn: %d byte (yêu cầu < 120 KB)", len(raw))
	}
	aus := parseAnnexB(raw)
	if len(aus) != 240 {
		t.Fatalf("clip-ngang.h264 phải có đúng 240 khung, nhận %d", len(aus))
	}
	keys := 0
	for i, au := range aus {
		if au.Key {
			keys++
			if i%60 != 0 || !au.Cfg {
				t.Fatalf("khung khoá clip-ngang sai tại %d (cfg=%v)", i, au.Cfg)
			}
		}
	}
	if keys != 4 {
		t.Fatalf("kỳ vọng 4 khung khoá trong clip-ngang.h264, nhận %d", keys)
	}
}

func TestLandAndAudioAndForgotEndpoints(t *testing.T) {
	rawPort, err := os.ReadFile(filepath.Join("..", "clip.h264"))
	if err != nil {
		t.Fatalf("đọc clip.h264: %v", err)
	}
	rawLand, err := os.ReadFile(filepath.Join("..", "clip-ngang.h264"))
	if err != nil {
		t.Fatalf("đọc clip-ngang.h264: %v", err)
	}
	rawTone, err := os.ReadFile(filepath.Join("..", "tone.ogg"))
	if err != nil {
		t.Fatalf("đọc tone.ogg: %v", err)
	}
	opus, err := parseOggOpus(rawTone)
	if err != nil {
		t.Fatalf("parseOggOpus: %v", err)
	}

	ms, err := newMockServer("127.0.0.1:0", filepath.Join("..", "..", "..", "blueroblox-site"), parseAnnexB(rawPort), parseAnnexB(rawLand), nil, opus, "")
	if err != nil {
		t.Fatalf("newMockServer: %v", err)
	}
	ts := httptest.NewServer(ms)
	defer ts.Close()

	// Kiểm các điểm quên mật khẩu
	resp, err := http.Post(ts.URL+"/auth/v1/recover", "application/json", strings.NewReader(`{"email":"thu@vidu.test"}`))
	if err != nil || resp.StatusCode != 200 {
		t.Fatalf("/auth/v1/recover thất bại: err=%v code=%v", err, resp)
	}
	_ = resp.Body.Close()

	resp, err = http.Post(ts.URL+"/auth/v1/verify", "application/json", strings.NewReader(`{"email":"thu@vidu.test","token":"123456","type":"recovery"}`))
	if err != nil || resp.StatusCode != 200 {
		t.Fatalf("/auth/v1/verify đúng mã thất bại: err=%v", err)
	}
	var sessResp map[string]any
	_ = json.NewDecoder(resp.Body).Decode(&sessResp)
	_ = resp.Body.Close()
	if sessResp["access_token"] == nil {
		t.Fatalf("/auth/v1/verify thiếu access_token: %+v", sessResp)
	}

	reqPut, _ := http.NewRequest(http.MethodPut, ts.URL+"/auth/v1/user", strings.NewReader(`{"password":"new-password"}`))
	resp, err = http.DefaultClient.Do(reqPut)
	if err != nil || resp.StatusCode != 200 {
		t.Fatalf("PUT /auth/v1/user thất bại: err=%v", err)
	}
	_ = resp.Body.Close()

	for _, p := range []string{"/api/pw-forgot", "/rest/v1/rpc/pw_changed", "/rest/v1/rpc/pw_forgot_note"} {
		r2, e2 := http.Post(ts.URL+p, "application/json", strings.NewReader(`{}`))
		if e2 != nil || r2.StatusCode != 200 {
			t.Fatalf("%s thất bại: %v", p, e2)
		}
		var j map[string]any
		_ = json.NewDecoder(r2.Body).Decode(&j)
		_ = r2.Body.Close()
		if j["ok"] != true {
			t.Fatalf("%s phải trả ok:true, nhận %+v", p, j)
		}
	}

	// Kiểm WS: HELLO audio=1 → WELCOME + AUDIO_INFO + AUDIO, rồi /__ctl?land=1 → SIZE 1280x720, rồi clear=1 → land=0 + SIZE 720x1280
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	wsURL := "ws" + strings.TrimPrefix(ts.URL, "http") + "/v2/stream"
	conn, _, err := websocket.Dial(ctx, wsURL, nil)
	if err != nil {
		t.Fatalf("websocket.Dial: %v", err)
	}
	defer conn.Close(websocket.StatusNormalClosure, "")

	helloPayload := append([]byte{cHello}, []byte(`{"phone":"aaaaaaaa-1111-4111-8111-111111111111","audio":1}`)...)
	if err := conn.Write(ctx, websocket.MessageBinary, helloPayload); err != nil {
		t.Fatalf("gửi HELLO: %v", err)
	}

	gotWelcome := false
	gotAudioInfo := false
	gotAudio := false
	for !gotWelcome || !gotAudioInfo || !gotAudio {
		_, msg, err := conn.Read(ctx)
		if err != nil {
			t.Fatalf("đọc WS trước land=1: %v", err)
		}
		switch msg[0] {
		case sWelcome:
			var w map[string]any
			_ = json.Unmarshal(msg[1:], &w)
			if int(w["w"].(float64)) != 720 || int(w["h"].(float64)) != 1280 {
				t.Fatalf("WELCOME ban đầu phải 720x1280, nhận %+v", w)
			}
			gotWelcome = true
		case sAudioInfo:
			var ai struct {
				Codec string `json:"codec"`
				Rate  int    `json:"rate"`
				Ch    int    `json:"ch"`
				Head  string `json:"head"`
			}
			_ = json.Unmarshal(msg[1:], &ai)
			hb, err := base64.StdEncoding.DecodeString(ai.Head)
			if err != nil || len(hb) != 19 || ai.Codec != "opus" || ai.Rate != 48000 || ai.Ch != 2 {
				t.Fatalf("AUDIO_INFO sai: %+v (head len=%d)", ai, len(hb))
			}
			gotAudioInfo = true
		case sAudio:
			if len(msg) <= 9 {
				t.Fatalf("gói AUDIO quá ngắn: %d", len(msg))
			}
			gotAudio = true
		}
	}

	// Gửi /__ctl?land=1 và chờ nhận SIZE 1280x720
	rLand, err := http.Get(ts.URL + "/__ctl?land=1")
	if err != nil || rLand.StatusCode != 200 {
		t.Fatalf("/__ctl?land=1 lỗi: %v", err)
	}
	_ = rLand.Body.Close()

	gotLandSize := false
	for !gotLandSize {
		_, msg, err := conn.Read(ctx)
		if err != nil {
			t.Fatalf("chờ SIZE ngang: %v", err)
		}
		if msg[0] == sSize {
			var sz struct{ W, H int }
			_ = json.Unmarshal(msg[1:], &sz)
			if sz.W == 1280 && sz.H == 720 {
				gotLandSize = true
			}
		}
	}

	// Phiên mới mở lúc land=1 phải nhận WELCOME 1280x720
	conn2, _, err := websocket.Dial(ctx, wsURL, nil)
	if err != nil {
		t.Fatalf("dial conn2: %v", err)
	}
	defer conn2.Close(websocket.StatusNormalClosure, "")
	_ = conn2.Write(ctx, websocket.MessageBinary, append([]byte{cHello}, []byte(`{"phone":"aaaaaaaa-1111-4111-8111-111111111111"}`)...))
	_, w2Msg, err := conn2.Read(ctx)
	if err != nil || w2Msg[0] != sWelcome {
		t.Fatalf("conn2 WELCOME lỗi: %v", err)
	}
	var w2 map[string]any
	_ = json.Unmarshal(w2Msg[1:], &w2)
	if int(w2["w"].(float64)) != 1280 || int(w2["h"].(float64)) != 720 {
		t.Fatalf("phiên mới khi land=1 phải 1280x720, nhận %+v", w2)
	}

	// /__ctl?clear=1 phải đưa land về 0 và gửi SIZE 720x1280
	rClr, err := http.Get(ts.URL + "/__ctl?clear=1")
	if err != nil || rClr.StatusCode != 200 {
		t.Fatalf("/__ctl?clear=1 lỗi: %v", err)
	}
	_ = rClr.Body.Close()
	if ms.land.Load() {
		t.Fatal("clear=1 phải đặt land về false")
	}

	gotPortSize := false
	for !gotPortSize {
		_, msg, err := conn.Read(ctx)
		if err != nil {
			t.Fatalf("chờ SIZE dọc sau clear=1: %v", err)
		}
		if msg[0] == sSize {
			var sz struct{ W, H int }
			_ = json.Unmarshal(msg[1:], &sz)
			if sz.W == 720 && sz.H == 1280 {
				gotPortSize = true
			}
		}
	}
}

func TestIceIPOK(t *testing.T) {
	cases := []struct {
		raw  string
		ip   net.IP
		want bool
	}{
		{"127.0.0.1", net.ParseIP("127.0.0.1"), true},
		{"192.168.64.3", net.ParseIP("192.168.64.3"), true},
		{"10.0.0.5", net.ParseIP("10.0.0.5"), true},
		{"172.20.1.1", net.ParseIP("172.20.1.1"), true},
		{"100.64.1.1", net.ParseIP("100.64.1.1"), true},
		{"169.254.1.1", net.ParseIP("169.254.1.1"), false},
		{"8.8.8.8", net.ParseIP("8.8.8.8"), false},
		{"::1", net.ParseIP("::1"), false},
		{"nil", nil, false},
		{"172.15.255.255", net.ParseIP("172.15.255.255"), false},
		{"172.32.0.1", net.ParseIP("172.32.0.1"), false},
		{"100.63.255.255", net.ParseIP("100.63.255.255"), false},
		{"100.128.0.1", net.ParseIP("100.128.0.1"), false},
	}
	for _, tc := range cases {
		if got := iceIPOK(tc.ip); got != tc.want {
			t.Errorf("iceIPOK(%s) = %v, muốn %v", tc.raw, got, tc.want)
		}
	}
}

func TestCtlServerWhenDownAndPageLog(t *testing.T) {
	rawPort, err := os.ReadFile(filepath.Join("..", "clip.h264"))
	if err != nil {
		t.Fatalf("đọc clip.h264: %v", err)
	}
	logPath := filepath.Join(t.TempDir(), "mock.jsonl")
	ms, err := newMockServer("127.0.0.1:0", filepath.Join("..", "..", "..", "blueroblox-site"), parseAnnexB(rawPort), nil, nil, nil, logPath)
	if err != nil {
		t.Fatalf("newMockServer: %v", err)
	}
	defer ms.closeLog()

	mainSrv := httptest.NewServer(ms)
	defer mainSrv.Close()
	ctlSrv := httptest.NewServer(ms.ctlHandler())
	defer ctlSrv.Close()

	// Tải /play.html?nong=1 phải tăng bộ đếm page và ghi JSONL kind="page"
	resp, err := http.Get(mainSrv.URL + "/play.html?nong=1")
	if err != nil || resp.StatusCode != http.StatusOK {
		t.Fatalf("GET /play.html?nong=1 lỗi: err=%v resp=%v", err, resp)
	}
	_ = resp.Body.Close()

	// Đường dẫn lạ trên cổng ctl phải trả 404
	r404, err := http.Get(ctlSrv.URL + "/play.html")
	if err != nil || r404.StatusCode != http.StatusNotFound {
		t.Fatalf("cổng ctl phải trả 404 cho /play.html, nhận err=%v resp=%v", err, r404)
	}
	_ = r404.Body.Close()

	// Bật down=10 qua cổng ctl thường
	rDown, err := http.Get(ctlSrv.URL + "/__ctl?down=10")
	if err != nil || rDown.StatusCode != http.StatusOK {
		t.Fatalf("cổng ctl /__ctl?down=10 lỗi: %v", err)
	}
	_ = rDown.Body.Close()

	// Máy chủ chính phải trả 503 khi down
	rMain, err := http.Get(mainSrv.URL + "/api/geo")
	if err != nil || rMain.StatusCode != http.StatusServiceUnavailable {
		t.Fatalf("máy chủ chính khi down phải trả 503, nhận err=%v resp=%v", err, rMain)
	}
	_ = rMain.Body.Close()

	// Cổng ctl thường vẫn trả lời /__log kể cả khi đang down, có CORS và trường page=1
	rLog, err := http.Get(ctlSrv.URL + "/__log")
	if err != nil || rLog.StatusCode != http.StatusOK {
		t.Fatalf("cổng ctl /__log khi down thất bại: err=%v resp=%v", err, rLog)
	}
	if rLog.Header.Get("Access-Control-Allow-Origin") == "" {
		t.Fatalf("cổng ctl /__log thiếu tiêu đề CORS")
	}
	var lg struct {
		Page int `json:"page"`
	}
	if err := json.NewDecoder(rLog.Body).Decode(&lg); err != nil {
		t.Fatalf("giải mã /__log lỗi: %v", err)
	}
	_ = rLog.Body.Close()
	if lg.Page != 1 {
		t.Fatalf("kỳ vọng page=1, nhận %d", lg.Page)
	}

	// Gỡ down=0 qua cổng ctl
	rUp, err := http.Get(ctlSrv.URL + "/__ctl?down=0")
	if err != nil || rUp.StatusCode != http.StatusOK {
		t.Fatalf("cổng ctl /__ctl?down=0 lỗi: %v", err)
	}
	_ = rUp.Body.Close()
	if ms.isDown() {
		t.Fatal("sau down=0 thì isDown() phải là false")
	}

	// Kiểm tra tệp JSONL có bản ghi kind="page" với q="nong=1"
	ms.closeLog()
	rawLog, err := os.ReadFile(logPath)
	if err != nil {
		t.Fatalf("đọc mock.jsonl lỗi: %v", err)
	}
	if !strings.Contains(string(rawLog), `"kind":"page"`) || !strings.Contains(string(rawLog), `"q":"nong=1"`) {
		t.Fatalf("mock.jsonl thiếu bản ghi page/nong=1: %s", string(rawLog))
	}
}

func TestCloudPhonesStableAcrossRequests(t *testing.T) {
	rawPort, err := os.ReadFile(filepath.Join("..", "clip.h264"))
	if err != nil {
		t.Fatalf("đọc clip.h264: %v", err)
	}
	ms, err := newMockServer("127.0.0.1:0", filepath.Join("..", "..", "..", "blueroblox-site"), parseAnnexB(rawPort), nil, nil, nil, "")
	if err != nil {
		t.Fatalf("newMockServer: %v", err)
	}
	ts := httptest.NewServer(ms)
	defer ts.Close()

	fetch := func() []byte {
		resp, err := http.Get(ts.URL + "/rest/v1/cloud_phones")
		if err != nil {
			t.Fatalf("GET /rest/v1/cloud_phones lỗi: %v", err)
		}
		defer resp.Body.Close()
		if resp.StatusCode != http.StatusOK {
			t.Fatalf("kỳ vọng 200, nhận %d", resp.StatusCode)
		}
		b, err := io.ReadAll(resp.Body)
		if err != nil {
			t.Fatalf("đọc thân trả lời lỗi: %v", err)
		}
		return b
	}

	first := fetch()
	time.Sleep(1100 * time.Millisecond)
	second := fetch()

	if !bytes.Equal(first, second) {
		t.Fatalf("thân trả lời danh sách máy thay đổi sau > 1 giây:\nlần 1: %s\nlần 2: %s", string(first), string(second))
	}

	var rows []mockMachine
	if err := json.Unmarshal(first, &rows); err != nil {
		t.Fatalf("giải mã JSON danh sách máy lỗi: %v", err)
	}
	if len(rows) != 3 {
		t.Fatalf("kỳ vọng 3 máy, nhận %d", len(rows))
	}
}

// spsProfileIDC tìm NAL SPS (type 7) trong khung Annex-B và trả về byte profile_idc.
func spsProfileIDC(au []byte) (byte, bool) {
	n := len(au)
	for i := 0; i+4 < n; i++ {
		var body int
		if au[i] == 0 && au[i+1] == 0 && au[i+2] == 1 {
			body = i + 3
		} else if i+4 < n && au[i] == 0 && au[i+1] == 0 && au[i+2] == 0 && au[i+3] == 1 {
			body = i + 4
		} else {
			continue
		}
		if body+1 < n && (au[body]&0x1f) == 7 {
			return au[body+1], true
		}
	}
	return 0, false
}

func TestHelloDecSWUsesBaselineClip(t *testing.T) {
	rawPort, err := os.ReadFile(filepath.Join("..", "clip.h264"))
	if err != nil {
		t.Fatalf("đọc clip.h264: %v", err)
	}
	rawLand, err := os.ReadFile(filepath.Join("..", "clip-ngang.h264"))
	if err != nil {
		t.Fatalf("đọc clip-ngang.h264: %v", err)
	}
	rawSW, err := os.ReadFile(filepath.Join("..", "clip-sw.h264"))
	if err != nil {
		t.Fatalf("đọc clip-sw.h264: %v", err)
	}
	ausPort := parseAnnexB(rawPort)
	ausLand := parseAnnexB(rawLand)
	ausSW := parseAnnexB(rawSW)
	if len(ausPort) == 0 || len(ausSW) == 0 {
		t.Fatalf("clip rỗng: port=%d sw=%d", len(ausPort), len(ausSW))
	}
	portProf, ok := spsProfileIDC(ausPort[0].Data)
	if !ok {
		t.Fatal("clip.h264 thiếu SPS ở khung đầu")
	}
	if portProf == 66 {
		t.Fatalf("clip.h264 không nên có profile_idc=66 để phân biệt với clip-sw")
	}

	ms, err := newMockServer("127.0.0.1:0", filepath.Join("..", "..", "..", "blueroblox-site"), ausPort, ausLand, ausSW, nil, "")
	if err != nil {
		t.Fatalf("newMockServer: %v", err)
	}
	ts := httptest.NewServer(ms)
	defer ts.Close()

	wsURL := "ws" + strings.TrimPrefix(ts.URL, "http") + "/v2/stream"

	readWelcomeAndFirstKey := func(helloJSON string) (w, h int, prof byte) {
		t.Helper()
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		conn, _, err := websocket.Dial(ctx, wsURL, nil)
		if err != nil {
			t.Fatalf("websocket.Dial: %v", err)
		}
		defer conn.Close(websocket.StatusNormalClosure, "")

		if err := conn.Write(ctx, websocket.MessageBinary, append([]byte{cHello}, []byte(helloJSON)...)); err != nil {
			t.Fatalf("gửi HELLO: %v", err)
		}
		gotWelcome := false
		for {
			_, msg, err := conn.Read(ctx)
			if err != nil {
				t.Fatalf("đọc WS: %v", err)
			}
			if len(msg) == 0 {
				continue
			}
			switch msg[0] {
			case sWelcome:
				var wm struct{ W, H int }
				if err := json.Unmarshal(msg[1:], &wm); err != nil {
					t.Fatalf("giải mã WELCOME: %v", err)
				}
				w, h = wm.W, wm.H
				gotWelcome = true
			case sVideo:
				if len(msg) <= 10 {
					t.Fatalf("gói VIDEO quá ngắn: %d", len(msg))
				}
				flags := msg[1]
				if flags&1 == 0 {
					continue
				}
				p, found := spsProfileIDC(msg[10:])
				if !found {
					t.Fatal("khung khoá TCP đầu tiên thiếu SPS")
				}
				if !gotWelcome {
					t.Fatal("nhận VIDEO trước WELCOME")
				}
				return w, h, p
			}
		}
	}

	// HELLO có dec=sw → WELCOME 540x960 và khung khoá đầu tiên có SPS profile_idc=66 (Baseline)
	wSW, hSW, profSW := readWelcomeAndFirstKey(`{"phone":"aaaaaaaa-1111-4111-8111-111111111111","dec":"sw"}`)
	if wSW != 540 || hSW != 960 {
		t.Fatalf("HELLO dec=sw: WELCOME phải 540x960, nhận %dx%d", wSW, hSW)
	}
	if profSW != 66 {
		t.Fatalf("HELLO dec=sw: kỳ vọng SPS profile_idc=66, nhận %d", profSW)
	}

	// HELLO không có dec → WELCOME 720x1280 và profile như clip thường
	wDef, hDef, profDef := readWelcomeAndFirstKey(`{"phone":"aaaaaaaa-1111-4111-8111-111111111111"}`)
	if wDef != 720 || hDef != 1280 {
		t.Fatalf("HELLO thường: WELCOME phải 720x1280, nhận %dx%d", wDef, hDef)
	}
	if profDef != portProf {
		t.Fatalf("HELLO thường: kỳ vọng SPS profile_idc=%d, nhận %d", portProf, profDef)
	}
}

func TestStaticFilesAndTraversal(t *testing.T) {
	siteDir := filepath.Join("..", "..", "..", "blueroblox-site")
	ms, err := newMockServer("127.0.0.1:0", siteDir, nil, nil, nil, nil, "")
	if err != nil {
		t.Fatalf("newMockServer: %v", err)
	}
	ts := httptest.NewServer(ms)
	defer ts.Close()

	wantOK := []struct {
		path string
		ct   string
	}{
		{"/icon-192.png", "image/png"},
		{"/apple-touch-icon.png", "image/png"},
		{"/og.jpg", "image/jpeg"},
		{"/chu-CLOUD-BLUE.svg", "image/svg+xml"},
		{"/play.webmanifest", "application/manifest+json"},
		{"/styles.css", "text/css"},
		{"/ios.html", "text/html"},
	}
	for _, tc := range wantOK {
		resp, err := http.Get(ts.URL + tc.path)
		if err != nil {
			t.Fatalf("GET %s lỗi: %v", tc.path, err)
		}
		body, _ := io.ReadAll(resp.Body)
		_ = resp.Body.Close()
		if resp.StatusCode != http.StatusOK {
			t.Fatalf("GET %s: kỳ vọng 200, nhận %d", tc.path, resp.StatusCode)
		}
		if len(body) == 0 {
			t.Fatalf("GET %s: nội dung rỗng", tc.path)
		}
		ct := resp.Header.Get("Content-Type")
		if !strings.HasPrefix(ct, tc.ct) {
			t.Fatalf("GET %s: kỳ vọng Content-Type bắt đầu bằng %q, nhận %q", tc.path, tc.ct, ct)
		}
	}

	// Chặn đường dẫn leo thư mục (..)
	for _, bad := range []string{"/../ios-app/ci/mock/main.go", "/sub/../../go.mod", "/%2e%2e/ios-app/ci/mock/main.go"} {
		req, err := http.NewRequest(http.MethodGet, ts.URL+bad, nil)
		if err != nil {
			t.Fatalf("NewRequest %s: %v", bad, err)
		}
		resp, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatalf("Do %s: %v", bad, err)
		}
		_ = resp.Body.Close()
		if resp.StatusCode != http.StatusNotFound {
			t.Fatalf("GET %s phải trả 404, nhận %d", bad, resp.StatusCode)
		}
	}
}

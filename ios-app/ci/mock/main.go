// 02/01 · #166 — cbmock: máy chủ giả lập HTTPS + Supabase + WS /v2/stream + WebRTC H.264 60 FPS cho kiểm thử iOS CloudBlue.
package main

import (
	"bytes"
	"context"
	"crypto/tls"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"math"
	"mime"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/coder/websocket"
	"github.com/pion/interceptor"
	"github.com/pion/rtcp"
	"github.com/pion/webrtc/v4"
	"github.com/pion/webrtc/v4/pkg/media"
)

// Mã khung nhị phân giao thức BRS2 (khớp play.html & bluestream.py)
const (
	cHello    = 0x01
	cTouch    = 0x10
	cKey      = 0x11
	cText     = 0x12
	cScroll   = 0x13
	cCmd      = 0x14
	cPing     = 0x15
	cQuality  = 0x16
	cKeyframe = 0x17
	cClip     = 0x18
	cBye      = 0x19
	cAck      = 0x1A
	cAudioCtl = 0x1D
	cRTC      = 0x1E

	sWelcome   = 0x81
	sVideo     = 0x82
	sSize      = 0x83
	sPong      = 0x85
	sStats     = 0x87
	sAudioInfo = 0x89
	sAudio     = 0x8A
	sRTC       = 0x8B
)

const (
	mockUserID       = "11111111-1111-4111-8111-111111111111"
	mockUserEmail    = "thu@vidu.test"
	mockUserPassword = "matkhau-thu"
	supabaseOrigURL  = "https://nprftgodswlpzomcttal.supabase.co"
	maxTouchLog      = 200
)

// accessUnit biểu diễn 1 khung hình H.264 Annex-B (đủ cho 1 gói S_VIDEO hoặc 1 WriteSample WebRTC).
type accessUnit struct {
	Data []byte
	Key  bool // có lát IDR (NAL type 5)
	Cfg  bool // có SPS (7) hoặc PPS (8)
}

// parseAnnexB tách dòng byte H.264 Annex-B thành các Access Unit (hỗ trợ cả mã mở đầu 3 byte và 4 byte).
func parseAnnexB(raw []byte) []accessUnit {
	type nalSpan struct {
		start int // vị trí bắt đầu start code
		body  int // vị trí byte đầu tiên của NAL header
		end   int // vị trí kết thúc (không bao gồm)
		typ   byte
	}
	var nals []nalSpan
	n := len(raw)
	i := 0
	findSC := func(from int) (pos, scLen int) {
		for j := from; j+2 < n; j++ {
			if raw[j] == 0 && raw[j+1] == 0 {
				if raw[j+2] == 1 {
					return j, 3
				}
				if j+3 < n && raw[j+2] == 0 && raw[j+3] == 1 {
					return j, 4
				}
			}
		}
		return -1, 0
	}

	pos, scLen := findSC(i)
	for pos >= 0 {
		body := pos + scLen
		nextPos, nextLen := findSC(body)
		end := n
		if nextPos >= 0 {
			end = nextPos
		}
		if body < end {
			nals = append(nals, nalSpan{
				start: pos,
				body:  body,
				end:   end,
				typ:   raw[body] & 0x1f,
			})
		}
		pos, scLen = nextPos, nextLen
	}
	if len(nals) == 0 {
		return nil
	}

	var aus []accessUnit
	var curBuf bytes.Buffer
	var curKey, curCfg, hasVCL bool
	flush := func() {
		if curBuf.Len() == 0 {
			return
		}
		cp := make([]byte, curBuf.Len())
		copy(cp, curBuf.Bytes())
		aus = append(aus, accessUnit{Data: cp, Key: curKey, Cfg: curCfg})
		curBuf.Reset()
		curKey, curCfg, hasVCL = false, false, false
	}

	for _, nl := range nals {
		isVCL := nl.typ == 1 || nl.typ == 5
		if nl.typ == 9 { // AUD luôn mở đầu Access Unit mới
			if curBuf.Len() > 0 {
				flush()
			}
		} else if hasVCL && (isVCL || nl.typ == 7 || nl.typ == 8 || nl.typ == 6) {
			// Không có AUD: gặp khung VCL mới hoặc SPS/PPS/SEI sau khi đã có lát VCL → chốt AU trước
			flush()
		}
		curBuf.Write(raw[nl.start:nl.end])
		if nl.typ == 5 {
			curKey = true
		}
		if nl.typ == 7 || nl.typ == 8 {
			curCfg = true
		}
		if isVCL {
			hasVCL = true
		}
	}
	flush()
	return aus
}

// touchEvent là bản ghi giải mã từ gói C_TOUCH (0x10).
type touchEvent struct {
	A   uint8   `json:"a"`
	ID  uint8   `json:"id"`
	X   float64 `json:"x"`
	Y   float64 `json:"y"`
	Via string  `json:"via"`
}

// decodeTouch giải mã payload 6 byte của gói C_TOUCH: [u8 action][u8 ptr][u16 x BE][u16 y BE].
func decodeTouch(p []byte, via string) (touchEvent, error) {
	if len(p) < 6 {
		return touchEvent{}, fmt.Errorf("touch ngắn: %d byte", len(p))
	}
	action := p[0]
	if action > 3 {
		return touchEvent{}, fmt.Errorf("touch action lạ: %d", action)
	}
	ptr := p[1]
	rx := binary.BigEndian.Uint16(p[2:4])
	ry := binary.BigEndian.Uint16(p[4:6])
	x := math.Round((float64(rx)/65535.0)*10000) / 10000
	y := math.Round((float64(ry)/65535.0)*10000) / 10000
	return touchEvent{A: action, ID: ptr, X: x, Y: y, Via: via}, nil
}

type keyEvent struct {
	A    uint8  `json:"a"`
	Code uint32 `json:"code"`
	Meta uint32 `json:"meta"`
	Via  string `json:"via"`
}

type cmdEvent struct {
	Cmd string         `json:"cmd"`
	Raw map[string]any `json:"raw,omitempty"`
	Via string         `json:"via"`
}

type mockMachine struct {
	ID         string  `json:"id"`
	UserID     string  `json:"user_id"`
	Name       string  `json:"name"`
	Android    string  `json:"android"`
	RAM        int     `json:"ram"`
	CPU        int     `json:"cpu"`
	Status     string  `json:"status"`
	ExpiresAt  string  `json:"expires_at"`
	Locked     bool    `json:"locked"`
	LockedTill *string `json:"locked_until"`
	LockReason *string `json:"lock_reason"`
	FPS        int     `json:"fps"`
	Res        string  `json:"res"`
	RealDevice bool    `json:"real_device"`
	RealModel  string  `json:"real_model"`
	IsFree     bool    `json:"is_free"`
	TrialHours int     `json:"trial_hours"`
	DiskGB     int     `json:"disk_gb"`
	PaidRAM    int     `json:"paid_ram"`
	PaidCPU    int     `json:"paid_cpu"`
	RealTest   bool    `json:"real_test"`
	DiskExtra  int     `json:"disk_extra"`
	CreatedAt  string  `json:"created_at"`
	StreamURL  string  `json:"stream_url"`
	SwitchTo   *string `json:"switch_to"`
}

type mockServer struct {
	siteDir   string
	originURL string // https://localhost:<port>
	wsURL     string // wss://localhost:<port>/v2/stream
	ausPort   []accessUnit
	keyPort   []int
	ausLand   []accessUnit
	keyLand   []int
	ausSW     []accessUnit
	keySW     []int
	opus      *opusClip
	startedAt time.Time // mốc khởi động mock để hạn 3 máy luôn cố định giữa các lần hỏi
	machines  []mockMachine

	logFileMu sync.Mutex
	logFile   *os.File

	mu      sync.Mutex
	touches []touchEvent
	keys    []keyEvent
	textBuf strings.Builder
	cmds    []cmdEvent
	logins  int

	land      atomic.Bool
	downUntil atomic.Int64 // unix nano
	wsCount   atomic.Int64
	rtcCount  atomic.Int64
	pageCount atomic.Int64

	connsMu sync.Mutex
	wsConns map[*wsSession]struct{}
	rtcPCs  map[*webrtc.PeerConnection]struct{}
}

func keyIndices(aus []accessUnit) []int {
	var ks []int
	for i, au := range aus {
		if au.Key {
			ks = append(ks, i)
		}
	}
	if len(ks) == 0 && len(aus) > 0 {
		ks = []int{0}
	}
	return ks
}

func newMockServer(addr, siteDir string, ausPort, ausLand, ausSW []accessUnit, opus *opusClip, logPath string) (*mockServer, error) {
	_, port, err := net.SplitHostPort(addr)
	if err != nil {
		port = "8443"
	}
	// Dùng mốc khởi động cố định để mọi lần gọi /rest/v1/cloud_phones trả kết quả giống hệt nhau
	startedAt := time.Now().UTC()
	created := startedAt.Add(-24 * time.Hour).Format(time.RFC3339)

	machines := []mockMachine{
		{
			ID:        "aaaaaaaa-1111-4111-8111-111111111111",
			UserID:    mockUserID,
			Name:      "Máy chơi game",
			Android:   "12",
			RAM:       6,
			CPU:       4,
			Status:    "active",
			ExpiresAt: startedAt.Add(150 * time.Minute).Format(time.RFC3339), // +2 giờ rưỡi
			FPS:       60,
			Res:       "720x1280",
			DiskGB:    32,
			PaidRAM:   6,
			PaidCPU:   4,
			CreatedAt: created,
		},
		{
			ID:         "bbbbbbbb-2222-4222-8222-222222222222",
			UserID:     mockUserID,
			Name:       "Galaxy S9+",
			Android:    "12",
			RAM:        4,
			CPU:        8,
			Status:     "active",
			ExpiresAt:  startedAt.Add(30 * time.Hour).Format(time.RFC3339), // +30 giờ
			FPS:        60,
			Res:        "720x1280",
			RealDevice: true,
			RealModel:  "SM-G965N",
			DiskGB:     64,
			PaidRAM:    4,
			PaidCPU:    8,
			CreatedAt:  created,
		},
		{
			ID:        "cccccccc-3333-4333-8333-333333333333",
			UserID:    mockUserID,
			Name:      "Máy treo nick",
			Android:   "12",
			RAM:       4,
			CPU:       4,
			Status:    "active",
			ExpiresAt: startedAt.Add(6 * 24 * time.Hour).Format(time.RFC3339), // +6 ngày
			FPS:       60,
			Res:       "720x1280",
			DiskGB:    32,
			PaidRAM:   4,
			PaidCPU:   4,
			CreatedAt: created,
		},
	}

	keyPort := keyIndices(ausPort)
	keyLand := keyIndices(ausLand)
	keySW := keyIndices(ausSW)

	var lf *os.File
	if logPath != "" {
		if err := os.MkdirAll(filepath.Dir(logPath), 0o755); err != nil {
			return nil, err
		}
		lf, err = os.OpenFile(logPath, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o644)
		if err != nil {
			return nil, err
		}
	}

	return &mockServer{
		siteDir:   siteDir,
		originURL: "https://localhost:" + port,
		wsURL:     "wss://localhost:" + port + "/v2/stream",
		ausPort:   ausPort,
		keyPort:   keyPort,
		ausLand:   ausLand,
		keyLand:   keyLand,
		ausSW:     ausSW,
		keySW:     keySW,
		opus:      opus,
		startedAt: startedAt,
		machines:  machines,
		logFile:   lf,
		wsConns:   make(map[*wsSession]struct{}),
		rtcPCs:    make(map[*webrtc.PeerConnection]struct{}),
	}, nil
}

// videoFor chọn chuỗi khung và kích thước theo hướng màn hình và chế độ giải mã phần mềm.
func (m *mockServer) videoFor(land, sw bool) ([]accessUnit, []int, int, int) {
	if land && len(m.ausLand) > 0 {
		return m.ausLand, m.keyLand, 1280, 720
	}
	if sw && len(m.ausSW) > 0 {
		return m.ausSW, m.keySW, 540, 960
	}
	return m.ausPort, m.keyPort, 720, 1280
}

func (m *mockServer) setLand(on bool) {
	m.land.Store(on)

	m.connsMu.Lock()
	wss := make([]*wsSession, 0, len(m.wsConns))
	for s := range m.wsConns {
		if !s.isCtl {
			wss = append(wss, s)
		}
	}
	m.connsMu.Unlock()

	var wg sync.WaitGroup
	for _, s := range wss {
		s.switchWS.Store(true)
		s.switchRTC.Store(true)
		_, _, w, h := m.videoFor(on, s.decSW.Load())
		wg.Add(1)
		go func(sess *wsSession, w, h int) {
			defer wg.Done()
			_ = sess.sendJSON(sSize, map[string]int{"w": w, "h": h})
		}(s, w, h)
	}
	wg.Wait()
}

func (m *mockServer) closeLog() {
	m.logFileMu.Lock()
	defer m.logFileMu.Unlock()
	if m.logFile != nil {
		_ = m.logFile.Close()
		m.logFile = nil
	}
}

func (m *mockServer) writeJSONL(kind string, payload any) {
	if m.logFile == nil {
		return
	}
	rec := map[string]any{
		"ts":   time.Now().UTC().Format(time.RFC3339Nano),
		"kind": kind,
		"data": payload,
	}
	b, err := json.Marshal(rec)
	if err != nil {
		return
	}
	b = append(b, '\n')
	m.logFileMu.Lock()
	if m.logFile != nil {
		_, _ = m.logFile.Write(b)
	}
	m.logFileMu.Unlock()
}

func (m *mockServer) isDown() bool {
	u := m.downUntil.Load()
	return u > 0 && time.Now().UnixNano() < u
}

func (m *mockServer) dropAllConnections() {
	m.connsMu.Lock()
	wss := make([]*wsSession, 0, len(m.wsConns))
	for s := range m.wsConns {
		wss = append(wss, s)
	}
	pcs := make([]*webrtc.PeerConnection, 0, len(m.rtcPCs))
	for pc := range m.rtcPCs {
		pcs = append(pcs, pc)
	}
	m.connsMu.Unlock()

	for _, s := range wss {
		s.close()
	}
	for _, pc := range pcs {
		_ = pc.Close()
	}
}

func (m *mockServer) findMachine(id string) *mockMachine {
	for i := range m.machines {
		if strings.EqualFold(m.machines[i].ID, id) {
			return &m.machines[i]
		}
	}
	return nil
}

func (m *mockServer) recordInput(typ byte, p []byte, via string) {
	switch typ {
	case cTouch:
		ev, err := decodeTouch(p, via)
		if err != nil {
			return
		}
		m.mu.Lock()
		m.touches = append(m.touches, ev)
		if len(m.touches) > maxTouchLog {
			m.touches = m.touches[len(m.touches)-maxTouchLog:]
		}
		m.mu.Unlock()
		m.writeJSONL("touch", ev)

	case cKey:
		if len(p) < 9 {
			return
		}
		ev := keyEvent{
			A:    p[0],
			Code: binary.BigEndian.Uint32(p[1:5]),
			Meta: binary.BigEndian.Uint32(p[5:9]),
			Via:  via,
		}
		m.mu.Lock()
		m.keys = append(m.keys, ev)
		if len(m.keys) > 200 {
			m.keys = m.keys[len(m.keys)-200:]
		}
		m.mu.Unlock()
		m.writeJSONL("key", ev)

	case cText:
		s := string(p)
		m.mu.Lock()
		m.textBuf.WriteString(s)
		m.mu.Unlock()
		m.writeJSONL("text", map[string]any{"s": s, "via": via})

	case cScroll:
		if len(p) < 8 {
			return
		}
		x := float64(binary.BigEndian.Uint16(p[0:2])) / 65535.0
		y := float64(binary.BigEndian.Uint16(p[2:4])) / 65535.0
		h := int16(binary.BigEndian.Uint16(p[4:6]))
		v := int16(binary.BigEndian.Uint16(p[6:8]))
		m.writeJSONL("scroll", map[string]any{"x": x, "y": y, "h": h, "v": v, "via": via})

	case cCmd:
		var raw map[string]any
		_ = json.Unmarshal(p, &raw)
		name, _ := raw["cmd"].(string)
		ev := cmdEvent{Cmd: name, Raw: raw, Via: via}
		m.mu.Lock()
		m.cmds = append(m.cmds, ev)
		if len(m.cmds) > 200 {
			m.cmds = m.cmds[len(m.cmds)-200:]
		}
		m.mu.Unlock()
		m.writeJSONL("cmd", ev)

	case cClip:
		if len(p) < 1 {
			return
		}
		m.writeJSONL("clip", map[string]any{"paste": p[0], "s": string(p[1:]), "via": via})
	}
}

// ---------------- HTTP Router ----------------

func writeCORS(w http.ResponseWriter, r *http.Request) {
	origin := r.Header.Get("Origin")
	if origin == "" {
		origin = "*"
	}
	w.Header().Set("Access-Control-Allow-Origin", origin)
	w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, HEAD, OPTIONS")
	w.Header().Set("Access-Control-Allow-Headers", "authorization, apikey, content-type, x-client-info, prefer, accept, range")
	w.Header().Set("Access-Control-Expose-Headers", "content-range")
	w.Header().Set("Cache-Control", "no-store")
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.Header().Set("Cache-Control", "no-store")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (m *mockServer) ctlHandler() http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		writeCORS(w, r)
		if r.Method == http.MethodOptions {
			w.WriteHeader(http.StatusNoContent)
			return
		}
		switch r.URL.Path {
		case "/__log":
			m.handleLog(w, r)
		case "/__ctl":
			m.handleCtl(w, r)
		default:
			http.NotFound(w, r)
		}
	})
}

func (m *mockServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	writeCORS(w, r)
	if r.Method == http.MethodOptions {
		w.WriteHeader(http.StatusNoContent)
		return
	}

	// Điểm điều khiển bài thử luôn phản hồi kể cả khi đang giả lập mất mạng
	switch r.URL.Path {
	case "/__log":
		m.handleLog(w, r)
		return
	case "/__ctl":
		m.handleCtl(w, r)
		return
	}

	if m.isDown() {
		http.Error(w, "cbmock: tạm ngắt mô phỏng mất mạng", http.StatusServiceUnavailable)
		return
	}

	switch {
	case r.URL.Path == "/v2/stream":
		m.handleWS(w, r)
	case r.URL.Path == "/api/geo":
		writeJSON(w, http.StatusOK, map[string]int{"vn": 1})
	case r.URL.Path == "/api/pw-forgot":
		writeJSON(w, http.StatusOK, map[string]any{"ok": true})
	case strings.HasPrefix(r.URL.Path, "/auth/v1/"):
		m.handleAuth(w, r)
	case strings.HasPrefix(r.URL.Path, "/rest/v1/rpc/"):
		m.handleRPC(w, r)
	case strings.HasPrefix(r.URL.Path, "/rest/v1/"):
		m.handleRest(w, r)
	default:
		m.handleStatic(w, r)
	}
}

func (m *mockServer) handleLog(w http.ResponseWriter, _ *http.Request) {
	m.mu.Lock()
	touches := make([]touchEvent, len(m.touches))
	copy(touches, m.touches)
	keys := make([]keyEvent, len(m.keys))
	copy(keys, m.keys)
	cmds := make([]cmdEvent, len(m.cmds))
	copy(cmds, m.cmds)
	txt := m.textBuf.String()
	logins := m.logins
	m.mu.Unlock()

	writeJSON(w, http.StatusOK, map[string]any{
		"touch": touches,
		"keys":  keys,
		"text":  txt,
		"cmd":   cmds,
		"rtc":   m.rtcCount.Load(),
		"ws":    m.wsCount.Load(),
		"page":  m.pageCount.Load(),
		"login": logins,
	})
}

func (m *mockServer) handleCtl(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	res := map[string]any{"ok": true}
	if q.Get("clear") == "1" {
		m.mu.Lock()
		m.touches = nil
		m.keys = nil
		m.cmds = nil
		m.textBuf.Reset()
		m.logins = 0
		m.mu.Unlock()
		if m.land.Load() {
			m.setLand(false)
		} else {
			m.land.Store(false)
		}
		m.writeJSONL("ctl", map[string]any{"clear": true, "land": false})
		res["cleared"] = true
		res["land"] = 0
	}
	if ls := q.Get("land"); ls != "" {
		on := ls == "1" || strings.EqualFold(ls, "true")
		m.setLand(on)
		m.writeJSONL("ctl", map[string]any{"land": on})
		if on {
			res["land"] = 1
		} else {
			res["land"] = 0
		}
	}
	if ds := q.Get("down"); ds != "" {
		sec, err := strconv.ParseFloat(ds, 64)
		if err != nil || sec < 0 {
			sec = 0
		}
		if sec > 0 {
			m.downUntil.Store(time.Now().Add(time.Duration(sec * float64(time.Second))).UnixNano())
			m.dropAllConnections()
		} else {
			m.downUntil.Store(0)
		}
		m.writeJSONL("ctl", map[string]any{"down": sec})
		res["down"] = sec
	}
	writeJSON(w, http.StatusOK, res)
}

// ---------------- Supabase giả ----------------

func fakeJWT(now time.Time, exp time.Time) string {
	hdr, _ := json.Marshal(map[string]any{"alg": "HS256", "typ": "JWT"})
	pay, _ := json.Marshal(map[string]any{
		"aud":   "authenticated",
		"exp":   exp.Unix(),
		"iat":   now.Unix(),
		"iss":   "https://localhost/auth/v1",
		"sub":   mockUserID,
		"email": mockUserEmail,
		"role":  "authenticated",
	})
	enc := base64.RawURLEncoding
	return enc.EncodeToString(hdr) + "." + enc.EncodeToString(pay) + "." + enc.EncodeToString([]byte("cbmock-signature-fake-0201"))
}

func mockUserObj() map[string]any {
	return map[string]any{
		"id":                 mockUserID,
		"aud":                "authenticated",
		"role":               "authenticated",
		"email":              mockUserEmail,
		"email_confirmed_at": "2026-01-01T00:00:00Z",
		"confirmed_at":       "2026-01-01T00:00:00Z",
		"created_at":         "2026-01-01T00:00:00Z",
		"updated_at":         "2026-01-01T00:00:00Z",
		"app_metadata":       map[string]any{"provider": "email", "providers": []string{"email"}},
		"user_metadata":      map[string]any{"username": "KhachThu"},
	}
}

func mockSessionObj() map[string]any {
	now := time.Now().UTC()
	exp := now.Add(time.Hour)
	return map[string]any{
		"access_token":  fakeJWT(now, exp),
		"token_type":    "bearer",
		"expires_in":    3600,
		"expires_at":    exp.Unix(),
		"refresh_token": "cbmock-refresh-token-v1",
		"user":          mockUserObj(),
	}
}

func (m *mockServer) handleAuth(w http.ResponseWriter, r *http.Request) {
	sub := strings.TrimPrefix(r.URL.Path, "/auth/v1/")
	switch sub {
	case "token":
		if r.Method != http.MethodPost {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		var body struct {
			Email        string `json:"email"`
			Password     string `json:"password"`
			RefreshToken string `json:"refresh_token"`
		}
		_ = json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&body)
		grant := r.URL.Query().Get("grant_type")
		if grant == "" {
			if body.RefreshToken != "" {
				grant = "refresh_token"
			} else {
				grant = "password"
			}
		}
		switch grant {
		case "password":
			if body.Password != mockUserPassword || strings.TrimSpace(body.Email) == "" {
				writeJSON(w, http.StatusBadRequest, map[string]any{
					"code":              400,
					"error_code":        "invalid_credentials",
					"error":             "invalid_grant",
					"error_description": "Invalid login credentials",
					"msg":               "Invalid login credentials",
				})
				return
			}
			m.mu.Lock()
			m.logins++
			m.mu.Unlock()
			m.writeJSONL("login", map[string]any{"email": body.Email})
		case "refresh_token":
			if body.RefreshToken == "" {
				writeJSON(w, http.StatusBadRequest, map[string]any{
					"error":             "invalid_grant",
					"error_description": "Invalid Refresh Token",
					"msg":               "Invalid Refresh Token",
				})
				return
			}
		default:
			writeJSON(w, http.StatusBadRequest, map[string]any{"error": "unsupported_grant_type", "msg": "Unsupported grant type"})
			return
		}

		writeJSON(w, http.StatusOK, mockSessionObj())

	case "recover":
		if r.Method != http.MethodPost {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		var body map[string]any
		_ = json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&body)
		m.writeJSONL("recover", body)
		writeJSON(w, http.StatusOK, map[string]any{})

	case "verify":
		if r.Method != http.MethodPost {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		var body struct {
			Email string `json:"email"`
			Token string `json:"token"`
			Type  string `json:"type"`
		}
		_ = json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&body)
		if strings.TrimSpace(body.Token) != "123456" || (body.Type != "" && body.Type != "recovery") {
			writeJSON(w, http.StatusBadRequest, map[string]any{
				"code":              400,
				"error_code":        "otp_expired",
				"error":             "invalid_grant",
				"error_description": "Token has expired or is invalid",
				"msg":               "Token has expired or is invalid",
			})
			return
		}
		m.mu.Lock()
		m.logins++
		m.mu.Unlock()
		m.writeJSONL("verify", map[string]any{"email": body.Email, "type": body.Type})
		writeJSON(w, http.StatusOK, mockSessionObj())

	case "user":
		if r.Method != http.MethodGet && r.Method != http.MethodPut && r.Method != http.MethodPatch {
			w.WriteHeader(http.StatusMethodNotAllowed)
			return
		}
		writeJSON(w, http.StatusOK, mockUserObj())

	case "logout":
		w.WriteHeader(http.StatusNoContent)

	default:
		writeJSON(w, http.StatusNotFound, map[string]any{"msg": "Not found"})
	}
}

func pgrstEqFilter(r *http.Request, col string) (string, bool) {
	v := r.URL.Query().Get(col)
	if strings.HasPrefix(v, "eq.") {
		return strings.TrimPrefix(v, "eq."), true
	}
	return "", false
}

func (m *mockServer) handleRest(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodGet && r.Method != http.MethodHead {
		writeJSON(w, http.StatusOK, []any{})
		return
	}
	table := strings.TrimPrefix(r.URL.Path, "/rest/v1/")
	table = strings.Trim(table, "/")

	var rows []any
	switch table {
	case "profiles":
		prof := map[string]any{
			"id":           mockUserID,
			"username":     "KhachThu",
			"email":        mockUserEmail,
			"role":         "user",
			"balance":      150000,
			"ctv_status":   nil,
			"ctv_discount": 0,
			"locked":       false,
		}
		if id, ok := pgrstEqFilter(r, "id"); !ok || strings.EqualFold(id, mockUserID) {
			rows = append(rows, prof)
		}

	case "settings":
		row := map[string]any{
			"id": 1,
			"data": map[string]any{
				"rtc":                 true,
				"notice_on":           false,
				"ref_on":              true,
				"ref_pct":             5,
				"cp_expire_grace_min": 0,
				"play_share":          false,
				"real_maint":          false,
				"pc_maint":            false,
			},
		}
		if id, ok := pgrstEqFilter(r, "id"); !ok || id == "1" {
			rows = append(rows, row)
		}

	case "cloud_phones":
		wantID, hasID := pgrstEqFilter(r, "id")
		wantUID, hasUID := pgrstEqFilter(r, "user_id")
		for _, mc := range m.machines {
			if hasID && !strings.EqualFold(mc.ID, wantID) {
				continue
			}
			if hasUID && !strings.EqualFold(mc.UserID, wantUID) {
				continue
			}
			rows = append(rows, mc)
		}

	case "cloudphone_pricing":
		row := map[string]any{
			"id":                1,
			"price_ram_gb_day":  2500,
			"price_cpu_day":     2000,
			"min_ram":           1,
			"max_ram":           16,
			"min_cpu":           1,
			"max_cpu":           16,
			"min_days":          1,
			"max_days":          90,
			"min_fps":           10,
			"max_fps":           120,
			"android_versions":  "12,9,15",
		}
		rows = append(rows, row)

	default:
		rows = []any{}
	}

	wantObj := strings.Contains(r.Header.Get("Accept"), "application/vnd.pgrst.object+json")
	if len(rows) > 0 {
		w.Header().Set("Content-Range", fmt.Sprintf("0-%d/%d", len(rows)-1, len(rows)))
	} else {
		w.Header().Set("Content-Range", "*/0")
	}

	if wantObj {
		if len(rows) == 0 {
			w.Header().Set("Content-Type", "application/json; charset=utf-8")
			w.WriteHeader(http.StatusNotAcceptable)
			if r.Method != http.MethodHead {
				_ = json.NewEncoder(w).Encode(map[string]any{
					"code":    "PGRST116",
					"details": "The result contains 0 rows",
					"hint":    nil,
					"message": "JSON object requested, multiple (or no) rows returned",
				})
			}
			return
		}
		w.Header().Set("Content-Type", "application/vnd.pgrst.object+json; charset=utf-8")
		w.WriteHeader(http.StatusOK)
		if r.Method != http.MethodHead {
			_ = json.NewEncoder(w).Encode(rows[0])
		}
		return
	}

	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(http.StatusOK)
	if r.Method != http.MethodHead {
		if rows == nil {
			rows = []any{}
		}
		_ = json.NewEncoder(w).Encode(rows)
	}
}

func (m *mockServer) handleRPC(w http.ResponseWriter, r *http.Request) {
	fn := strings.Trim(strings.TrimPrefix(r.URL.Path, "/rest/v1/rpc/"), "/")
	var body map[string]any
	_ = json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&body)

	switch fn {
	case "cloudphone_endpoint":
		pid, _ := body["p_id"].(string)
		mc := m.findMachine(pid)
		name := "Máy chơi game"
		android := "12"
		realDev := false
		if mc != nil {
			name = mc.Name
			android = mc.Android
			realDev = mc.RealDevice
		}
		writeJSON(w, http.StatusOK, map[string]any{
			"online":      true,
			"status":      "active",
			"name":        name,
			"android":     android,
			"real":        realDev,
			"real_device": realDev,
			"stream": map[string]any{
				"wss":     m.wsURL,
				"ws":      "",
				"api":     "",
				"preview": false,
			},
		})

	case "my_session_ok":
		writeJSON(w, http.StatusOK, true)

	case "pc_my_vps":
		writeJSON(w, http.StatusOK, map[string]any{"items": []any{}})

	case "vm_my":
		writeJSON(w, http.StatusOK, map[string]any{"items": []any{}})

	case "cp_shared_with_me":
		writeJSON(w, http.StatusOK, []any{})

	case "my_sessions":
		writeJSON(w, http.StatusOK, []any{})

	case "blue_info":
		writeJSON(w, http.StatusOK, map[string]any{"on": false, "blue": 0, "can_use": false, "today": false})

	case "blue_task":
		writeJSON(w, http.StatusOK, map[string]any{"ok": true})

	case "promo_public":
		writeJSON(w, http.StatusOK, map[string]any{})

	case "ref_info":
		writeJSON(w, http.StatusOK, map[string]any{})

	case "pw_changed", "pw_forgot_note":
		writeJSON(w, http.StatusOK, map[string]any{"ok": true})

	default:
		writeJSON(w, http.StatusOK, nil)
	}
}

// ---------------- Phục vụ tệp tĩnh + tiêm CBTestState ----------------

const cbTestStateScript = `
<script>
// 02/01 · #166 — cbmock tiêm hàm đọc trạng thái trang và đo tiếng cho bài thử tự động
(function () {
  if (window.__cbAudStats) return;
  var st = { n: 0, peak: 0 };
  window.__cbAudStats = st;
  function measure(ad) {
    if (!ad) return;
    st.n++;
    try {
      if (typeof ad.copyTo === "function") {
        var nf = ad.numberOfFrames || 0;
        var ch = ad.numberOfChannels || 1;
        if (nf > 0) {
          var fmt = String(ad.format || "");
          var buf;
          try {
            if (fmt.endsWith("-planar")) {
              buf = new Float32Array(nf);
              ad.copyTo(buf, { planeIndex: 0, format: "f32-planar" });
            } else {
              buf = new Float32Array(nf * ch);
              ad.copyTo(buf, { planeIndex: 0, format: "f32" });
            }
          } catch (e1) {
            buf = new Float32Array(nf);
            ad.copyTo(buf, { planeIndex: 0 });
          }
          for (var i = 0; i < buf.length; i++) {
            var a = Math.abs(buf[i]);
            if (a > st.peak) st.peak = a;
          }
        }
      } else if (typeof ad.getChannelData === "function") {
        var ch0 = ad.getChannelData(0);
        for (var j = 0; j < ch0.length; j++) {
          var b = Math.abs(ch0[j]);
          if (b > st.peak) st.peak = b;
        }
      } else if (ad instanceof Float32Array) {
        for (var k = 0; k < ad.length; k++) {
          var c = Math.abs(ad[k]);
          if (c > st.peak) st.peak = c;
        }
      }
    } catch (e) {}
  }
  if (typeof window.audOnData === "function") {
    var orig = window.audOnData;
    window.audOnData = function (ad) {
      measure(ad);
      return orig.apply(this, arguments);
    };
  }
})();
window.CBTestState = function () {
  var o = {};
  try { o.ver = typeof VER !== "undefined" ? String(VER) : ""; } catch (e) { o.ver = ""; }
  try { o.view = (document.body && document.body.dataset && document.body.dataset.view) || ""; } catch (e) { o.view = ""; }
  try { o.first = typeof P !== "undefined" && P ? !!P.first : false; } catch (e) { o.first = false; }
  try { o.rtc = typeof RT !== "undefined" && RT ? !!RT.on : false; } catch (e) { o.rtc = false; }
  try { o.wc = typeof window.VideoDecoder === "function"; } catch (e) { o.wc = false; }
  try {
    var vd = 0;
    if (typeof RT !== "undefined" && RT) {
      if (typeof RT.vd === "boolean") vd = RT.vd ? 1 : 0;
      else if (typeof RT.vd === "number") vd = RT.vd ? 1 : 0;
      else if (typeof RT.direct === "boolean") vd = RT.direct ? 1 : 0;
    }
    if (!vd && typeof P !== "undefined" && P && typeof P.vd !== "undefined") vd = P.vd ? 1 : 0;
    if (!vd && document.body && document.body.classList.contains("vd")) vd = 1;
    if (!vd) {
      var vv = (typeof RT !== "undefined" && RT && RT.vid) || document.querySelector("#stage video");
      var cc = typeof cv !== "undefined" ? cv : document.getElementById("cv");
      if (vv && cc) {
        var vcs = getComputedStyle(vv), ccs = getComputedStyle(cc);
        var cvHidden = cc.hidden || ccs.display === "none" || ccs.visibility === "hidden" || parseFloat(ccs.opacity) === 0;
        var vAbove = (parseInt(vcs.zIndex, 10) || 0) > (parseInt(ccs.zIndex, 10) || 0);
        if ((cvHidden || vAbove) && vcs.display !== "none" && (vv.videoWidth || 0) > 0) vd = 1;
      }
    }
    o.vd = vd;
  } catch (e) { o.vd = 0; }
  try {
    var vEl = (typeof RT !== "undefined" && RT && RT.vid) || document.querySelector("#stage video");
    o.vdSize = vEl ? [vEl.videoWidth || 0, vEl.videoHeight || 0] : [0, 0];
  } catch (e) { o.vdSize = [0, 0]; }
  try {
    var pf = (typeof P !== "undefined" && P && Number(P.frames)) || 0;
    var rd = (typeof RT !== "undefined" && RT && Number(RT.decN)) || 0;
    o.frames = pf > 0 ? pf : rd;
  } catch (e) { o.frames = 0; }
  try {
    var pfps = (typeof P !== "undefined" && P && Number(P.fps)) || 0;
    var rfps = (typeof RT !== "undefined" && RT && RT.st && Number(RT.st.fps)) || 0;
    o.fps = pfps > 0 ? pfps : Math.round(rfps);
  } catch (e) { o.fps = 0; }
  try { o.vw = (typeof P !== "undefined" && P && Number(P.vw)) || 0; } catch (e) { o.vw = 0; }
  try { o.vh = (typeof P !== "undefined" && P && Number(P.vh)) || 0; } catch (e) { o.vh = 0; }
  try { o.size = [o.vw, o.vh]; } catch (e) { o.size = [0, 0]; }
  try {
    var stg = document.getElementById("stage");
    if (stg) {
      var rect = stg.getBoundingClientRect();
      o.stage = [Math.round(rect.width), Math.round(rect.height)];
    } else {
      o.stage = [0, 0];
    }
  } catch (e) { o.stage = [0, 0]; }
  try { o.rot = !!(document.body && document.body.classList.contains("rot")); } catch (e) { o.rot = false; }
  try { o.cat = (navigator.audioSession && navigator.audioSession.type) ? String(navigator.audioSession.type) : ""; } catch (e) { o.cat = ""; }
  try {
    var ast = window.__cbAudStats || { n: 0, peak: 0 };
    o.aud = {
      has: typeof HAS_AUD !== "undefined" ? !!HAS_AUD : false,
      soft: typeof window.AudioDecoder !== "function",
      on: typeof AUD !== "undefined" && AUD ? !!AUD.on : false,
      act: typeof AUD !== "undefined" && AUD ? !!AUD.active : false,
      st: (typeof AUD !== "undefined" && AUD && AUD.ctx) ? String(AUD.ctx.state || "") : "",
      n: ast.n || 0,
      peak: Math.round((ast.peak || 0) * 10000) / 10000
    };
  } catch (e) {
    o.aud = { has: false, soft: typeof window.AudioDecoder !== "function", on: false, act: false, st: "", n: 0, peak: 0 };
  }
  try { o.ws = (typeof P !== "undefined" && P && P.ws) ? P.ws.readyState : -1; } catch (e) { o.ws = -1; }
  try {
    var ae = document.activeElement;
    o.kb = {
      id: (ae && ae.id) ? String(ae.id) : "",
      inputmode: (ae && ae.getAttribute && ae.getAttribute("inputmode")) || ""
    };
  } catch (e) { o.kb = { id: "", inputmode: "" }; }
  try { o.nat = (window.CBN && window.CBN.info) || null; } catch (e) { o.nat = null; }
  try { o.shop = !document.documentElement.classList.contains("cba-store"); } catch (e) { o.shop = true; }
  try {
    var tBox = document.getElementById("toast");
    var tTxt = document.getElementById("toast-t");
    o.toast = (tBox && !tBox.hidden && tTxt) ? (tTxt.textContent || "") : "";
  } catch (e) { o.toast = ""; }
  // 02/01 · #166 — Thông số tab đang chọn, vị trí cuộn, khung nhìn và đáy thanh tab
  try {
    var tb = document.querySelector("#cba-nav button.on");
    o.tab = (tb && tb.dataset && tb.dataset.tab) ? String(tb.dataset.tab) : "";
  } catch (e) { o.tab = ""; }
  try { o.sy = Math.round(window.scrollY || 0); } catch (e) { o.sy = 0; }
  try {
    var vvp = window.visualViewport;
    o.vv = [
      Math.round(vvp ? vvp.offsetTop : 0),
      Math.round(vvp ? vvp.height : window.innerHeight),
      window.innerHeight || 0
    ];
  } catch (e) { o.vv = [0, 0, 0]; }
  try {
    var navEl = document.getElementById("cba-nav");
    if (navEl && !navEl.hidden) {
      var ncs = getComputedStyle(navEl);
      var nr = navEl.getBoundingClientRect();
      o.navb = (ncs.display !== "none" && ncs.visibility !== "hidden" && nr.height > 0) ? Math.round(nr.bottom) : 0;
    } else {
      o.navb = 0;
    }
  } catch (e) { o.navb = 0; }
  return JSON.stringify(o);
};
</script>
`

func staticContentType(ext string) string {
	switch strings.ToLower(ext) {
	case ".html", ".htm":
		return "text/html; charset=utf-8"
	case ".png":
		return "image/png"
	case ".webp":
		return "image/webp"
	case ".jpg", ".jpeg":
		return "image/jpeg"
	case ".svg":
		return "image/svg+xml"
	case ".ico":
		return "image/x-icon"
	case ".webmanifest":
		return "application/manifest+json; charset=utf-8"
	case ".json":
		return "application/json; charset=utf-8"
	case ".js", ".mjs":
		return "application/javascript; charset=utf-8"
	case ".css":
		return "text/css; charset=utf-8"
	case ".woff2":
		return "font/woff2"
	case ".wasm":
		return "application/wasm"
	default:
		return mime.TypeByExtension(strings.ToLower(ext))
	}
}

func (m *mockServer) handleStatic(w http.ResponseWriter, r *http.Request) {
	reqPath := r.URL.Path
	rawLower := strings.ToLower(r.URL.RawPath)
	if strings.Contains(reqPath, "..") || strings.Contains(reqPath, "\\") ||
		strings.Contains(rawLower, "..") || strings.Contains(rawLower, "%2e%2e") {
		http.NotFound(w, r)
		return
	}
	if reqPath == "/" || reqPath == "" {
		reqPath = "/play.html"
	}
	clean := filepath.Clean(strings.TrimPrefix(reqPath, "/"))
	if clean == "." || strings.HasPrefix(clean, "..") || filepath.IsAbs(clean) {
		http.NotFound(w, r)
		return
	}
	absSite, err := filepath.Abs(m.siteDir)
	if err != nil {
		http.NotFound(w, r)
		return
	}
	full, err := filepath.Abs(filepath.Join(absSite, clean))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	rel, err := filepath.Rel(absSite, full)
	if err != nil || rel == ".." || strings.HasPrefix(rel, ".."+string(os.PathSeparator)) {
		http.NotFound(w, r)
		return
	}
	st, err := os.Stat(full)
	if err != nil || st.IsDir() {
		http.NotFound(w, r)
		return
	}

	base := strings.ToLower(filepath.Base(full))
	if base == "play.html" || base == "play-app.js" || base == "play-ios.js" || base == "config.js" {
		raw, err := os.ReadFile(full)
		if err != nil {
			http.Error(w, "read error", http.StatusInternalServerError)
			return
		}
		txt := strings.ReplaceAll(string(raw), supabaseOrigURL, m.originURL)
		if base == "play.html" {
			m.pageCount.Add(1)
			m.writeJSONL("page", map[string]any{"q": r.URL.RawQuery})
			if idx := strings.LastIndex(strings.ToLower(txt), "</body>"); idx >= 0 {
				txt = txt[:idx] + cbTestStateScript + txt[idx:]
			} else {
				txt += cbTestStateScript
			}
		}
		ct := staticContentType(filepath.Ext(base))
		if ct == "" {
			if strings.HasSuffix(base, ".html") {
				ct = "text/html; charset=utf-8"
			} else {
				ct = "application/javascript; charset=utf-8"
			}
		}
		w.Header().Set("Content-Type", ct)
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(http.StatusOK)
		if r.Method != http.MethodHead {
			_, _ = io.WriteString(w, txt)
		}
		return
	}

	if ct := staticContentType(filepath.Ext(full)); ct != "" {
		w.Header().Set("Content-Type", ct)
	}
	w.Header().Set("Cache-Control", "no-store")
	http.ServeFile(w, r, full)
}

// ---------------- WebSocket /v2/stream + WebRTC ----------------

type wsSession struct {
	srv    *mockServer
	conn   *websocket.Conn
	ctx    context.Context
	cancel context.CancelFunc
	wmu    sync.Mutex

	isCtl     bool
	decSW     atomic.Bool
	rtcOn     atomic.Bool
	wantKey   atomic.Bool
	switchWS  atomic.Bool
	switchRTC atomic.Bool
	audioOn   atomic.Bool
	sentByte  atomic.Int64

	pcMu   sync.Mutex
	pc     *webrtc.PeerConnection
	pcStop chan struct{}
}

func (s *wsSession) sendBin(typ byte, payload []byte) error {
	buf := make([]byte, 1+len(payload))
	buf[0] = typ
	copy(buf[1:], payload)
	s.wmu.Lock()
	defer s.wmu.Unlock()
	wctx, cancel := context.WithTimeout(s.ctx, 5*time.Second)
	defer cancel()
	return s.conn.Write(wctx, websocket.MessageBinary, buf)
}

func (s *wsSession) sendJSON(typ byte, v any) error {
	b, err := json.Marshal(v)
	if err != nil {
		return err
	}
	return s.sendBin(typ, b)
}

func (s *wsSession) closeRTC() {
	s.pcMu.Lock()
	pc := s.pc
	stop := s.pcStop
	s.pc = nil
	s.pcStop = nil
	s.pcMu.Unlock()

	if stop != nil {
		close(stop)
	}
	if pc != nil {
		s.srv.connsMu.Lock()
		if _, ok := s.srv.rtcPCs[pc]; ok {
			delete(s.srv.rtcPCs, pc)
			s.srv.rtcCount.Add(-1)
		}
		s.srv.connsMu.Unlock()
		_ = pc.Close()
	}
}

func (s *wsSession) close() {
	s.cancel()
	s.closeRTC()
	_ = s.conn.Close(websocket.StatusGoingAway, "down")
}

func (m *mockServer) handleWS(w http.ResponseWriter, r *http.Request) {
	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{
		InsecureSkipVerify: true,
	})
	if err != nil {
		return
	}
	conn.SetReadLimit(1 << 20)

	ctx, cancel := context.WithCancel(r.Context())
	sess := &wsSession{
		srv:    m,
		conn:   conn,
		ctx:    ctx,
		cancel: cancel,
	}

	m.connsMu.Lock()
	m.wsConns[sess] = struct{}{}
	m.connsMu.Unlock()
	wsN := m.wsCount.Add(1)
	m.writeJSONL("ws", map[string]any{"n": wsN})

	defer func() {
		sess.closeRTC()
		cancel()
		_ = conn.Close(websocket.StatusNormalClosure, "")
		m.connsMu.Lock()
		delete(m.wsConns, sess)
		m.connsMu.Unlock()
		m.wsCount.Add(-1)
	}()

	// Đợi gói HELLO đầu tiên
	hctx, hcancel := context.WithTimeout(ctx, 10*time.Second)
	_, data, err := conn.Read(hctx)
	hcancel()
	if err != nil || len(data) < 1 || data[0] != cHello {
		return
	}
	var hello struct {
		Mode  string `json:"mode"`
		Phone string `json:"phone"`
		PC    string `json:"pc"`
		Audio int    `json:"audio"`
		Dec   string `json:"dec"`
	}
	_ = json.Unmarshal(data[1:], &hello)

	if hello.Mode == "ctl" {
		sess.isCtl = true
		if err := sess.sendJSON(sWelcome, map[string]any{"ok": true, "mode": "ctl"}); err != nil {
			return
		}
		sess.readLoop()
		return
	}

	sess.decSW.Store(hello.Dec == "sw")

	name := "Máy chơi game"
	if mc := m.findMachine(hello.Phone); mc != nil {
		name = mc.Name
	}
	_, _, w0, h0 := m.videoFor(m.land.Load(), sess.decSW.Load())
	welcome := map[string]any{
		"ok":      true,
		"w":       w0,
		"h":       h0,
		"fps":     60,
		"kbps":    4000,
		"codec":   "h264",
		"name":    name,
		"android": "12",
		"rtc":     true,
	}
	if err := sess.sendJSON(sWelcome, welcome); err != nil {
		return
	}

	if hello.Audio == 1 && m.opus != nil && len(m.opus.Packets) > 0 {
		info := map[string]any{
			"codec": "opus",
			"rate":  48000,
			"ch":    2,
			"head":  base64.StdEncoding.EncodeToString(m.opus.Head),
		}
		if err := sess.sendJSON(sAudioInfo, info); err != nil {
			return
		}
		sess.audioOn.Store(true)
		go sess.audioLoop()
	}

	go sess.wsVideoLoop()
	go sess.statsLoop()
	sess.readLoop()
}

func (s *wsSession) readLoop() {
	for {
		_, data, err := s.conn.Read(s.ctx)
		if err != nil {
			return
		}
		if len(data) == 0 {
			continue
		}
		typ := data[0]
		p := data[1:]
		switch typ {
		case cTouch, cKey, cText, cScroll, cCmd, cClip:
			via := "ws"
			if s.isCtl {
				via = "ctl"
			}
			s.srv.recordInput(typ, p, via)
		case cPing:
			n := len(p)
			if n > 8 {
				n = 8
			}
			_ = s.sendBin(sPong, p[:n])
		case cKeyframe:
			s.wantKey.Store(true)
		case cRTC:
			s.handleRTCMsg(p)
		case cBye:
			return
		case cAudioCtl:
			if len(p) >= 1 {
				s.audioOn.Store(p[0] != 0)
			}
		case cAck, cQuality:
			// bỏ qua êm
		}
	}
}

func nextKeyIdxFrom(ks []int, cur int) int {
	if len(ks) == 0 {
		return 0
	}
	for _, k := range ks {
		if k > cur {
			return k
		}
	}
	return ks[0]
}

func (s *wsSession) audioLoop() {
	clip := s.srv.opus
	if clip == nil || len(clip.Packets) == 0 {
		return
	}
	ticker := time.NewTicker(20 * time.Millisecond)
	defer ticker.Stop()

	idx := 0
	var pts uint64
	for {
		select {
		case <-s.ctx.Done():
			return
		case <-ticker.C:
		}
		if !s.audioOn.Load() {
			continue
		}
		pkt := clip.Packets[idx]
		idx = (idx + 1) % len(clip.Packets)

		payload := make([]byte, 8+len(pkt))
		binary.BigEndian.PutUint64(payload[0:8], pts)
		copy(payload[8:], pkt)
		pts += 20000

		if err := s.sendBin(sAudio, payload); err != nil {
			return
		}
	}
}

func (s *wsSession) wsVideoLoop() {
	sw := s.decSW.Load()
	curLand := s.srv.land.Load()
	aus, keyIdxs, _, _ := s.srv.videoFor(curLand, sw)
	if len(aus) == 0 {
		return
	}
	ticker := time.NewTicker(time.Second / 60)
	defer ticker.Stop()

	idx := keyIdxs[0]
	var pts uint64
	wasPaused := false

	for {
		select {
		case <-s.ctx.Done():
			return
		case <-ticker.C:
		}
		wantLand := s.srv.land.Load()
		if wantLand != curLand || s.switchWS.Swap(false) {
			curLand = wantLand
			aus, keyIdxs, _, _ = s.srv.videoFor(curLand, sw)
			if len(aus) == 0 {
				return
			}
			idx = keyIdxs[0]
			wasPaused = false
			s.wantKey.Store(false)
		}
		if s.rtcOn.Load() {
			wasPaused = true
			continue
		}
		if wasPaused || s.wantKey.Swap(false) {
			idx = nextKeyIdxFrom(keyIdxs, idx)
			wasPaused = false
		}

		au := aus[idx]
		idx = (idx + 1) % len(aus)

		var flags byte
		if au.Key {
			flags |= 1
		}
		if au.Cfg {
			flags |= 2
		}
		payload := make([]byte, 9+len(au.Data))
		payload[0] = flags
		binary.BigEndian.PutUint64(payload[1:9], pts)
		copy(payload[9:], au.Data)
		pts += 16667

		if err := s.sendBin(sVideo, payload); err != nil {
			return
		}
		s.sentByte.Add(int64(len(payload)))
	}
}

func (s *wsSession) statsLoop() {
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	var prev int64
	for {
		select {
		case <-s.ctx.Done():
			return
		case <-ticker.C:
		}
		cur := s.sentByte.Load()
		db := cur - prev
		if db < 0 {
			db = 0
		}
		prev = cur
		kbps := db * 8 / 1000
		if kbps == 0 {
			kbps = 180
		}
		if err := s.sendJSON(sStats, map[string]any{
			"fps":  60,
			"kbps": kbps,
			"la":   0.0,
		}); err != nil {
			return
		}
	}
}

func (s *wsSession) handleRTCMsg(p []byte) {
	var msg struct {
		T   string `json:"t"`
		SDP string `json:"sdp"`
	}
	if err := json.Unmarshal(p, &msg); err != nil {
		return
	}
	switch msg.T {
	case "on":
		s.rtcOn.Store(true)
	case "off":
		s.rtcOn.Store(false)
		s.wantKey.Store(true)
	case "offer":
		if msg.SDP == "" {
			_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": "thiếu sdp"})
			return
		}
		go s.startRTC(msg.SDP)
	}
}

func mockH264Codecs() []webrtc.RTPCodecParameters {
	fb := []webrtc.RTCPFeedback{
		{Type: "goog-remb"},
		{Type: "transport-cc"},
		{Type: "ccm", Parameter: "fir"},
		{Type: "nack"},
		{Type: "nack", Parameter: "pli"},
	}
	mk := func(pt webrtc.PayloadType, plid string) webrtc.RTPCodecParameters {
		return webrtc.RTPCodecParameters{
			RTPCodecCapability: webrtc.RTPCodecCapability{
				MimeType:     webrtc.MimeTypeH264,
				ClockRate:    90000,
				SDPFmtpLine:  "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=" + plid,
				RTCPFeedback: fb,
			},
			PayloadType: pt,
		}
	}
	return []webrtc.RTPCodecParameters{
		mk(102, "42e01f"),
		mk(127, "42001f"),
		mk(123, "640032"),
		mk(125, "4d001f"),
	}
}

// iceIPOK lọc địa chỉ IPv4 loopback hoặc IPv4 riêng (RFC1918 và 100.64/10), loại 169.254/16 và IP công cộng / IPv6.
func iceIPOK(ip net.IP) bool {
	if ip == nil {
		return false
	}
	v4 := ip.To4()
	if v4 == nil {
		return false
	}
	if v4[0] == 127 {
		return true
	}
	if v4[0] == 10 {
		return true
	}
	if v4[0] == 172 && v4[1] >= 16 && v4[1] <= 31 {
		return true
	}
	if v4[0] == 192 && v4[1] == 168 {
		return true
	}
	if v4[0] == 100 && v4[1] >= 64 && v4[1] <= 127 {
		return true
	}
	return false
}

// selectedPairLabel trả chuỗi "local→remote" chỉ gồm loại ứng viên và giao thức, không ghi địa chỉ IP.
func selectedPairLabel(pc *webrtc.PeerConnection, sender *webrtc.RTPSender) string {
	var iceTr *webrtc.ICETransport
	if sender != nil {
		if dtls := sender.Transport(); dtls != nil {
			iceTr = dtls.ICETransport()
		}
	}
	if iceTr == nil && pc != nil {
		if sctp := pc.SCTP(); sctp != nil {
			if dtls := sctp.Transport(); dtls != nil {
				iceTr = dtls.ICETransport()
			}
		}
	}
	if iceTr == nil {
		return ""
	}
	pair, err := iceTr.GetSelectedCandidatePair()
	if err != nil || pair == nil || pair.Local == nil || pair.Remote == nil {
		return ""
	}
	return fmt.Sprintf("%s/%s→%s/%s",
		pair.Local.Typ.String(), pair.Local.Protocol.String(),
		pair.Remote.Typ.String(), pair.Remote.Protocol.String(),
	)
}

func (s *wsSession) startRTC(offerSDP string) {
	s.closeRTC()

	m := &webrtc.MediaEngine{}
	for _, c := range mockH264Codecs() {
		if err := m.RegisterCodec(c, webrtc.RTPCodecTypeVideo); err != nil {
			_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
			return
		}
	}
	ir := &interceptor.Registry{}
	if err := webrtc.RegisterDefaultInterceptors(m, ir); err != nil {
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}

	se := webrtc.SettingEngine{}
	se.SetIncludeLoopbackCandidate(true)
	se.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	se.SetIPFilter(iceIPOK)

	api := webrtc.NewAPI(
		webrtc.WithMediaEngine(m),
		webrtc.WithInterceptorRegistry(ir),
		webrtc.WithSettingEngine(se),
	)
	pc, err := api.NewPeerConnection(webrtc.Configuration{
		BundlePolicy: webrtc.BundlePolicyMaxBundle,
	})
	if err != nil {
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}

	track, err := webrtc.NewTrackLocalStaticSample(
		webrtc.RTPCodecCapability{
			MimeType:    webrtc.MimeTypeH264,
			ClockRate:   90000,
			SDPFmtpLine: "level-asymmetry-allowed=1;packetization-mode=1;profile-level-id=42e01f",
		},
		"video",
		"cloudblue",
	)
	if err != nil {
		_ = pc.Close()
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}

	if err := pc.SetRemoteDescription(webrtc.SessionDescription{
		Type: webrtc.SDPTypeOffer,
		SDP:  offerSDP,
	}); err != nil {
		_ = pc.Close()
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}

	sender, err := pc.AddTrack(track)
	if err != nil {
		_ = pc.Close()
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}

	stopCh := make(chan struct{})
	var wantRTCKey atomic.Bool
	wantRTCKey.Store(true)

	pc.OnDataChannel(func(dc *webrtc.DataChannel) {
		lbl := dc.Label()
		if lbl != "in" && lbl != "in_fast" {
			return
		}
		dc.OnMessage(func(msg webrtc.DataChannelMessage) {
			if len(msg.Data) > 0 {
				s.srv.recordInput(msg.Data[0], msg.Data[1:], lbl)
			}
		})
	})

	pc.OnConnectionStateChange(func(st webrtc.PeerConnectionState) {
		rec := map[string]any{"st": st.String()}
		if st == webrtc.PeerConnectionStateConnected {
			if pair := selectedPairLabel(pc, sender); pair != "" {
				rec["pair"] = pair
			}
		}
		s.srv.writeJSONL("rtc", rec)
		switch st {
		case webrtc.PeerConnectionStateConnected:
			wantRTCKey.Store(true)
		case webrtc.PeerConnectionStateFailed, webrtc.PeerConnectionStateClosed:
			s.srv.connsMu.Lock()
			if _, ok := s.srv.rtcPCs[pc]; ok {
				delete(s.srv.rtcPCs, pc)
				s.srv.rtcCount.Add(-1)
			}
			s.srv.connsMu.Unlock()
		}
	})

	answer, err := pc.CreateAnswer(nil)
	if err != nil {
		_ = pc.Close()
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}
	gather := webrtc.GatheringCompletePromise(pc)
	if err := pc.SetLocalDescription(answer); err != nil {
		_ = pc.Close()
		_ = s.sendJSON(sRTC, map[string]any{"t": "err", "why": err.Error()})
		return
	}
	select {
	case <-gather:
	case <-time.After(3 * time.Second):
	case <-s.ctx.Done():
		_ = pc.Close()
		return
	}

	s.pcMu.Lock()
	if s.ctx.Err() != nil {
		s.pcMu.Unlock()
		_ = pc.Close()
		return
	}
	s.pc = pc
	s.pcStop = stopCh
	s.pcMu.Unlock()

	s.srv.connsMu.Lock()
	s.srv.rtcPCs[pc] = struct{}{}
	s.srv.rtcCount.Add(1)
	s.srv.connsMu.Unlock()

	if err := s.sendJSON(sRTC, map[string]any{
		"t":   "answer",
		"sdp": pc.LocalDescription().SDP,
	}); err != nil {
		s.closeRTC()
		return
	}

	// Đọc RTCP để xử lý PLI/FIR nhảy ngay về khung khoá
	go func() {
		buf := make([]byte, 1500)
		for {
			n, _, err := sender.Read(buf)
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
					wantRTCKey.Store(true)
				}
			}
		}
	}()

	// Bơm H.264 60 khung/giây qua TrackLocalStaticSample (WebRTC luôn dùng clip thường)
	go func() {
		curLand := s.srv.land.Load()
		aus, keyIdxs, _, _ := s.srv.videoFor(curLand, false)
		if len(aus) == 0 {
			return
		}
		ticker := time.NewTicker(time.Second / 60)
		defer ticker.Stop()
		idx := keyIdxs[0]
		for {
			select {
			case <-stopCh:
				return
			case <-s.ctx.Done():
				return
			case <-ticker.C:
			}
			wantLand := s.srv.land.Load()
			if wantLand != curLand || s.switchRTC.Swap(false) {
				curLand = wantLand
				aus, keyIdxs, _, _ = s.srv.videoFor(curLand, false)
				if len(aus) == 0 {
					return
				}
				idx = keyIdxs[0]
				wantRTCKey.Store(false)
			} else if wantRTCKey.Swap(false) {
				idx = keyIdxs[0]
			}
			au := aus[idx]
			idx = (idx + 1) % len(aus)
			if err := track.WriteSample(media.Sample{
				Data:     au.Data,
				Duration: time.Second / 60,
			}); err != nil && !errors.Is(err, io.ErrClosedPipe) {
				return
			}
			s.sentByte.Add(int64(len(au.Data)))
		}
	}()
}

func main() {
	addr := flag.String("addr", "127.0.0.1:8443", "địa chỉ lắng nghe HTTPS/WSS")
	ctlAddr := flag.String("ctl", "127.0.0.1:8442", "địa chỉ HTTP thường cho /__ctl và /__log (rỗng = tắt)")
	certPath := flag.String("cert", "", "đường dẫn chứng chỉ TLS PEM")
	keyPath := flag.String("key", "", "đường dẫn khoá riêng TLS PEM")
	siteDir := flag.String("site", "blueroblox-site", "thư mục trang web blueroblox-site")
	clipPath := flag.String("clip", "ios-app/ci/clip.h264", "tệp hình H.264 Annex-B lặp vô hạn")
	landPath := flag.String("clip-land", "", "tệp hình H.264 ngang (mặc định clip-ngang.h264 cạnh clip)")
	swPath := flag.String("clip-sw", "", "tệp hình H.264 Baseline cho giải mã phần mềm (mặc định clip-sw.h264 cạnh clip)")
	tonePath := flag.String("tone", "", "tệp tiếng Ogg Opus lặp vòng (mặc định tone.ogg cạnh clip)")
	logPath := flag.String("log", "", "tệp nhật ký JSONL")
	flag.Parse()

	if *certPath == "" || *keyPath == "" {
		log.Fatal("thiếu tham số -cert hoặc -key")
	}
	rawClip, err := os.ReadFile(*clipPath)
	if err != nil {
		log.Fatalf("không đọc được clip %s: %v", *clipPath, err)
	}
	ausPort := parseAnnexB(rawClip)
	if len(ausPort) == 0 {
		log.Fatalf("clip %s không có khung H.264 hợp lệ", *clipPath)
	}

	var ausLand []accessUnit
	lp := *landPath
	if lp == "" {
		lp = filepath.Join(filepath.Dir(*clipPath), "clip-ngang.h264")
	}
	if rawLand, err := os.ReadFile(lp); err == nil {
		ausLand = parseAnnexB(rawLand)
		if len(ausLand) == 0 {
			log.Fatalf("clip ngang %s không có khung H.264 hợp lệ", lp)
		}
	} else if *landPath != "" {
		log.Fatalf("không đọc được clip ngang %s: %v", lp, err)
	} else {
		log.Printf("cảnh báo: không tìm thấy %s, dùng tạm clip dọc cho chế độ ngang", lp)
	}

	var ausSW []accessUnit
	sp := *swPath
	if sp == "" {
		sp = filepath.Join(filepath.Dir(*clipPath), "clip-sw.h264")
	}
	if rawSW, err := os.ReadFile(sp); err == nil {
		ausSW = parseAnnexB(rawSW)
		if len(ausSW) == 0 {
			log.Fatalf("clip sw %s không có khung H.264 hợp lệ", sp)
		}
	} else if *swPath != "" {
		log.Fatalf("không đọc được clip sw %s: %v", sp, err)
	} else {
		log.Printf("cảnh báo: không tìm thấy %s, dùng clip thường cho giải mã phần mềm", sp)
	}

	var opus *opusClip
	tp := *tonePath
	if tp == "" {
		tp = filepath.Join(filepath.Dir(*clipPath), "tone.ogg")
	}
	if rawTone, err := os.ReadFile(tp); err == nil {
		opus, err = parseOggOpus(rawTone)
		if err != nil {
			log.Fatalf("lỗi đọc tệp tiếng %s: %v", tp, err)
		}
	} else if *tonePath != "" {
		log.Fatalf("không đọc được tệp tiếng %s: %v", tp, err)
	} else {
		log.Printf("cảnh báo: không tìm thấy %s, tạm tắt âm thanh mẫu", tp)
	}

	ms, err := newMockServer(*addr, *siteDir, ausPort, ausLand, ausSW, opus, *logPath)
	if err != nil {
		log.Fatalf("khởi tạo máy chủ giả lập lỗi: %v", err)
	}
	defer ms.closeLog()

	cert, err := tls.LoadX509KeyPair(*certPath, *keyPath)
	if err != nil {
		log.Fatalf("không nạp được chứng chỉ TLS: %v", err)
	}

	srv := &http.Server{
		Addr:    *addr,
		Handler: ms,
		TLSConfig: &tls.Config{
			MinVersion:   tls.VersionTLS12,
			Certificates: []tls.Certificate{cert},
		},
	}

	ln, err := tls.Listen("tcp", *addr, srv.TLSConfig)
	if err != nil {
		log.Fatalf("không mở được cổng %s: %v", *addr, err)
	}

	var ctlSrv *http.Server
	if *ctlAddr != "" {
		ctlLn, err := net.Listen("tcp", *ctlAddr)
		if err != nil {
			_ = ln.Close()
			log.Fatalf("không mở được cổng điều khiển HTTP %s: %v", *ctlAddr, err)
		}
		ctlSrv = &http.Server{
			Addr:    *ctlAddr,
			Handler: ms.ctlHandler(),
		}
		go func() {
			if err := ctlSrv.Serve(ctlLn); err != nil && !errors.Is(err, http.ErrServerClosed) {
				log.Printf("lỗi phục vụ cổng điều khiển HTTP %s: %v", *ctlAddr, err)
			}
		}()
	}

	opusPkts := 0
	if opus != nil {
		opusPkts = len(opus.Packets)
	}
	log.Printf("cbmock chạy tại %s (ctl: %s, clip dọc: %d khung, ngang: %d khung, sw: %d khung, tiếng: %d gói Opus, site: %s)",
		ms.originURL, *ctlAddr, len(ausPort), len(ausLand), len(ausSW), opusPkts, *siteDir)

	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, os.Interrupt, syscall.SIGTERM)
	go func() {
		<-sigCh
		ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
		defer cancel()
		ms.dropAllConnections()
		if ctlSrv != nil {
			_ = ctlSrv.Shutdown(ctx)
		}
		_ = srv.Shutdown(ctx)
	}()

	if err := srv.Serve(ln); err != nil && !errors.Is(err, http.ErrServerClosed) {
		if ctlSrv != nil {
			_ = ctlSrv.Close()
		}
		log.Fatalf("lỗi phục vụ HTTPS: %v", err)
	}
	if ctlSrv != nil {
		ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
		_ = ctlSrv.Shutdown(ctx)
		cancel()
	}
}

package main

// 28.12a · XOAY IP, RỬA IP (DNSBL) VÀ CHẶN TRANG CỜ BẠC / LỪA ĐẢO (chỉ áp cho tài khoản khách):
//   · Ba chế độ xoay IP cho khách riêng (s=1): keep (giữ), auto (tự xoay theo chu kỳ 5..1440 phút), conn (mỗi kết nối 1 IPv6 tạm mới, gỡ sau 30 s).
//   · Rửa IP qua DNSBL (ipListed): đổi IP nhiều lượt (v6 tối đa 5, v4 tối đa 3) cho tới khi sạch khi bật rc hoặc gọi /rotate?clean=1; thêm /check?key=.
//   · Chặn tên miền cờ bạc / lừa đảo từ danh sách file (cbpool-block.txt, nạp lại qua ctl "block" và mỗi 60 s nếu đổi mtime), cấu hình admin (blk),
//     luật cài sẵn, và đọc trước SNI / HTTP Host (peekHost) sau khi mở tunnel; vào trang cấm đủ ngưỡng Lock lần / 1 giờ thì khoá 24 giờ và cắt kết nối.

import (
	"bufio"
	"context"
	"errors"
	"fmt"
	"net"
	"os"
	"strings"
	"sync"
	"time"
)

const (
	blockMaxLines   = 2000000
	blockHitMax     = 200
	blockLockDur    = 24 * time.Hour
	httpBlockedBody = "CloudBlue: trang này bị chặn (cờ bạc / lừa đảo). Cố truy cập nhiều lần proxy sẽ bị khoá."
)

type blkConf struct {
	On   bool     `json:"on"`
	Lock int      `json:"lock"` // vào trang cấm bao nhiêu lần / 1 giờ thì khoá (0 = chỉ chặn); kẹp 0..100
	D    []string `json:"d"`    // admin thêm tên miền cấm (khớp cả tên miền con)
	W    []string `json:"w"`    // admin thêm từ khoá (chuỗi con trong 1 nhãn), 3..30 ký tự [a-z0-9-]
	A    []string `json:"a"`    // tên miền cho phép — thắng mọi luật chặn (khớp cả tên miền con)
}

type blkState struct {
	on   bool
	lock int
	d    map[string]bool
	w    []string
	a    map[string]bool
}

type blockList struct {
	m     map[string]byte
	n     int
	mtime int64
	mnano int64
}

type abuseRec struct {
	N    int    `json:"n"`
	D    string `json:"d"`
	Why  string `json:"why"`
	Lock bool   `json:"lock"`
	sent bool   // đã báo khoá cho cbhost (khỏi báo lại mỗi phút)
}

// peekPorts: chỉ đọc trước SNI / Host ở cổng web — giao thức máy chủ nói trước (FTP, IMAP…) khỏi chờ 3 giây.
var peekPorts = map[int]bool{80: true, 443: true, 8080: true, 8443: true}

var (
	nowFn      = time.Now
	lookupHost = net.DefaultResolver.LookupHost
)

var defaultBlkState = &blkState{on: true, lock: 5}

func normHost(h string) string {
	h = strings.TrimSpace(h)
	h = strings.TrimPrefix(h, "[")
	h = strings.TrimSuffix(h, "]")
	h = strings.TrimSuffix(strings.ToLower(h), ".")
	return h
}

func okAdminWord(w string) bool {
	if len(w) < 3 || len(w) > 30 {
		return false
	}
	for i := 0; i < len(w); i++ {
		c := w[i]
		if !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' || c == '-') {
			return false
		}
	}
	return true
}

func compileBlkConf(bc *blkConf) *blkState {
	if bc == nil {
		return defaultBlkState
	}
	lk := bc.Lock
	if lk < 0 {
		lk = 0
	} else if lk > 100 {
		lk = 100
	}
	st := &blkState{on: bc.On, lock: lk}
	if len(bc.D) > 0 {
		st.d = make(map[string]bool, len(bc.D))
		for _, s := range bc.D {
			if h := normHost(s); h != "" && net.ParseIP(h) == nil {
				st.d[h] = true
			}
		}
	}
	if len(bc.A) > 0 {
		st.a = make(map[string]bool, len(bc.A))
		for _, s := range bc.A {
			if h := normHost(s); h != "" && net.ParseIP(h) == nil {
				st.a[h] = true
			}
		}
	}
	if len(bc.W) > 0 {
		seen := map[string]bool{}
		for _, s := range bc.W {
			w := strings.ToLower(strings.TrimSpace(s))
			if okAdminWord(w) && !seen[w] {
				seen[w] = true
				st.w = append(st.w, w)
			}
		}
	}
	return st
}

func (p *Pool) getBlkCfg() *blkState {
	if cfg := p.blkCfg.Load(); cfg != nil {
		return cfg
	}
	return defaultBlkState
}

func (p *Pool) blkOn() bool {
	return p.getBlkCfg().on
}

// loadBlock đọc file danh sách tên miền cấm (ngoài khoá p.mu) rồi đổi map qua atomic.Pointer.
// Không có file → map rỗng, không báo lỗi.
func (p *Pool) loadBlock(force bool) (int, int64, error) {
	p.mu.RLock()
	path := p.c.BlockFile
	p.mu.RUnlock()
	if path == "" {
		p.blkList.Store(&blockList{})
		return 0, 0, nil
	}
	fi, err := os.Stat(path)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			p.blkList.Store(&blockList{})
			return 0, 0, nil
		}
		if cur := p.blkList.Load(); cur != nil {
			return cur.n, cur.mtime, err
		}
		return 0, 0, err
	}
	mnano := fi.ModTime().UnixNano()
	if !force {
		if cur := p.blkList.Load(); cur != nil && cur.mnano == mnano {
			return cur.n, cur.mtime, nil
		}
	}
	f, err := os.Open(path)
	if err != nil {
		if errors.Is(err, os.ErrNotExist) {
			p.blkList.Store(&blockList{})
			return 0, 0, nil
		}
		if cur := p.blkList.Load(); cur != nil {
			return cur.n, cur.mtime, err
		}
		return 0, 0, err
	}
	defer f.Close()
	m := make(map[string]byte)
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 64*1024), 256*1024)
	lines := 0
	for sc.Scan() {
		lines++
		if lines > blockMaxLines {
			break
		}
		line := strings.TrimSpace(sc.Text())
		if len(line) < 3 || line[0] == '#' {
			continue
		}
		cat := line[0]
		if (cat != 'g' && cat != 's') || (line[1] != ' ' && line[1] != '\t') {
			continue
		}
		rest := strings.TrimSpace(line[2:])
		if sp := strings.IndexAny(rest, " \t#"); sp >= 0 {
			rest = rest[:sp]
		}
		dom := normHost(rest)
		if dom == "" || !strings.Contains(dom, ".") || net.ParseIP(dom) != nil {
			continue
		}
		m[dom] = cat
	}
	bl := &blockList{m: m, n: len(m), mtime: fi.ModTime().Unix(), mnano: mnano}
	p.blkList.Store(bl)
	return bl.n, bl.mtime, nil
}

// ---------------------------------------------------------------- luật cài sẵn (không dùng regexp)

var gamblingKeywords = []string{
	"casino", "baccarat", "nohu", "taixiu", "xocdia", "gamebai", "danhbai",
	"lodeonline", "soicau", "keonhacai", "nhacai", "cacuoc", "tylekeo",
	"sportsbook", "roulette", "jackpot", "slotgame", "poker",
}

var winExclude = map[string]bool{
	"win10": true, "win11": true, "win32": true, "win64": true,
	"win95": true, "win98": true, "win2000": true, "win2003": true,
	"win2008": true, "win2012": true, "win2016": true, "win2019": true,
	"win2022": true, "win2025": true,
}

var brandNum = []string{
	"fb88", "w88", "m88", "jun88", "new88", "hi88", "f8bet", "j88", "mb66", "fun88",
	"sv388", "fi88", "vn88", "go88", "b52club", "yo88", "bk8", "v9bet", "vn138", "ae888",
	"cmd368", "five88", "lucky88", "qh88", "vz99", "s666", "bong88", "viva88", "may88", "u888",
	"i9bet", "hb88", "mu88", "sky88", "789win", "ok365", "tf88", "ta88", "xo88", "red88",
	"twin68", "188bet", "12bet", "1xbet", "bet365", "22bet", "8xbet", "33win", "789bet", "789club",
	"68gamebai", "9bet", "78win", "98win", "23win", "88clb", "kubet88", "ku888", "ku11", "bet88",
}

var brandAlpha = map[string]bool{
	"shbet": true, "okvip": true, "sunwin": true, "hitclub": true, "iwin": true,
	"rikvip": true, "manclub": true, "zbet": true, "dafabet": true, "letou": true,
	"kubet": true, "thabet": true, "sbobet": true, "debet": true, "oxbet": true,
	"nbet": true, "nhatvip": true, "kingfun": true, "zowin": true, "vwin": true,
	"cwin": true, "kkwin": true, "sbotop": true,
}

func allDigits(s string) bool {
	for i := 0; i < len(s); i++ {
		if s[i] < '0' || s[i] > '9' {
			return false
		}
	}
	return true
}

func allAlnumLower(s string) bool {
	for i := 0; i < len(s); i++ {
		c := s[i]
		if !(c >= 'a' && c <= 'z' || c >= '0' && c <= '9') {
			return false
		}
	}
	return true
}

func matchGamblingPattern(s string) bool {
	n := len(s)
	if n < 4 {
		return false
	}
	// ^[0-9]{1,4}[a-z]{0,2}(bet|win)[0-9]{0,4}$  và  ^[0-9]{2,4}(club|vip)$
	if s[0] >= '0' && s[0] <= '9' {
		d1 := 0
		for d1 < n && s[d1] >= '0' && s[d1] <= '9' {
			d1++
		}
		if d1 >= 1 && d1 <= 4 {
			if d1 >= 2 && (s[d1:] == "club" || s[d1:] == "vip") {
				return true
			}
			for k := 0; k <= 2; k++ {
				pos := d1 + k
				if pos+3 > n {
					break
				}
				if k > 0 {
					c := s[pos-1]
					if c < 'a' || c > 'z' {
						break
					}
				}
				kw := s[pos : pos+3]
				if kw == "bet" || kw == "win" {
					rem := s[pos+3:]
					if len(rem) <= 4 && allDigits(rem) {
						return true
					}
				}
			}
		}
		return false
	}
	// ^bet[0-9]{2,4}$
	if strings.HasPrefix(s, "bet") {
		rem := s[3:]
		return len(rem) >= 2 && len(rem) <= 4 && allDigits(rem)
	}
	// ^win[0-9]{2,4}$ (trừ các tên Windows)
	if strings.HasPrefix(s, "win") && !winExclude[s] {
		rem := s[3:]
		return len(rem) >= 2 && len(rem) <= 4 && allDigits(rem)
	}
	return false
}

func matchBuiltin(host string) string {
	for _, dl := range strings.Split(host, ".") {
		if dl == "" {
			continue
		}
		for _, sl := range strings.Split(dl, "-") {
			if sl == "" {
				continue
			}
			for _, kw := range gamblingKeywords {
				if strings.Contains(sl, kw) {
					return "kw:" + kw
				}
			}
			if matchGamblingPattern(sl) {
				return "pat:" + sl
			}
			for _, b := range brandNum {
				if strings.HasPrefix(sl, b) {
					rem := sl[len(b):]
					if len(rem) <= 4 && allAlnumLower(rem) {
						return "brand:" + b
					}
				}
			}
			if brandAlpha[sl] {
				return "brand:" + sl
			}
		}
	}
	return ""
}

func matchSuffixMap(host string, m map[string]bool) string {
	if len(m) == 0 {
		return ""
	}
	suf := host
	for {
		if m[suf] {
			return suf
		}
		i := strings.IndexByte(suf, '.')
		if i < 0 {
			return ""
		}
		suf = suf[i+1:]
	}
}

func trunc120(s string) string {
	if len(s) > 120 {
		return s[:120]
	}
	return s
}

// blockWhy: hàm thuần, không giữ khoá lâu. Trả về ("", "") nếu cho qua; ngược lại cat ∈ {"gambling", "scam", "custom"} và hit ≤ 120 ký tự.
func (p *Pool) blockWhy(host string) (cat, hit string) {
	h := normHost(host)
	if h == "" || net.ParseIP(h) != nil {
		return "", ""
	}
	cfg := p.getBlkCfg()
	if !cfg.on {
		return "", ""
	}
	// 3. Danh sách cho phép A thắng mọi luật chặn
	if matchSuffixMap(h, cfg.a) != "" {
		return "", ""
	}
	// 4. Tra danh sách file: chính host và mọi hậu tố cha có ≥ 2 nhãn
	if bl := p.blkList.Load(); bl != nil && len(bl.m) > 0 {
		suf := h
		for strings.Contains(suf, ".") {
			if v, ok := bl.m[suf]; ok {
				if v == 'g' {
					return "gambling", trunc120(suf)
				}
				if v == 's' {
					return "scam", trunc120(suf)
				}
			}
			i := strings.IndexByte(suf, '.')
			if i < 0 {
				break
			}
			suf = suf[i+1:]
		}
	}
	// 5. Admin D (khớp hậu tố)
	if d := matchSuffixMap(h, cfg.d); d != "" {
		return "custom", trunc120(d)
	}
	// 6. Luật cài sẵn + từ khoá W của admin
	if b := matchBuiltin(h); b != "" {
		return "gambling", trunc120(b)
	}
	if len(cfg.w) > 0 {
		for _, dl := range strings.Split(h, ".") {
			if dl == "" {
				continue
			}
			for _, kw := range cfg.w {
				if strings.Contains(dl, kw) {
					return "gambling", trunc120("w:" + kw)
				}
			}
		}
	}
	return "", ""
}

// blockHit: ghi nhận vi phạm của khách, đếm trong 1 giờ gần nhất, đủ ngưỡng Lock thì khoá 24 giờ và cắt toàn bộ kết nối.
func (p *Pool) blockHit(s *slotRT, from net.Addr, host string, port int, how, cat, hit string, t0 time.Time) {
	cu := s.cu
	if cu == nil {
		return
	}
	p.clog(cu, from, host, port, how, 0, 0, t0, errors.New("blocked:"+cat+":"+hit))
	now := nowFn()
	cut := now.Add(-time.Hour)
	u := cu.U
	cfg := p.getBlkCfg()
	p.mu.Lock()
	if p.hitTimes == nil {
		p.hitTimes = map[string][]time.Time{}
	}
	if p.abuse == nil {
		p.abuse = map[string]*abuseRec{}
	}
	if p.locked == nil {
		p.locked = map[string]time.Time{}
	}
	ts := p.hitTimes[u]
	j := 0
	for _, t := range ts {
		if !t.Before(cut) {
			ts[j] = t
			j++
		}
	}
	ts = append(ts[:j], now)
	if len(ts) > blockHitMax {
		ts = ts[len(ts)-blockHitMax:]
	}
	p.hitTimes[u] = ts
	ab := p.abuse[u]
	if ab == nil {
		ab = &abuseRec{}
		p.abuse[u] = ab
	}
	ab.N++
	ab.D = host
	ab.Why = cat
	doLock := false
	count := len(ts)
	if cfg.lock > 0 && count >= cfg.lock {
		p.locked[u] = now.Add(blockLockDur)
		ab.Lock = true
		doLock = true
	}
	p.mu.Unlock()
	if doLock {
		cu.closeAll()
		logf("khách %s vào trang cấm %d lần / 1 giờ → KHOÁ proxy", u, count)
	}
}

func (p *Pool) isLockedLocked(u string) bool {
	if p.locked == nil {
		return false
	}
	t, ok := p.locked[u]
	return ok && nowFn().Before(t)
}

// ---------------------------------------------------------------- đọc trước tên miền (SNI / HTTP Host)

// parseHost: TLS ClientHello → SNI · HTTP → Host. done = đủ dữ liệu để kết luận (không cần đọc thêm).
func parseHost(b []byte) (string, bool) {
	if len(b) == 0 {
		return "", false
	}
	if b[0] == 0x16 { // TLS handshake
		if len(b) < 5 {
			return "", false
		}
		rl := int(b[3])<<8 | int(b[4])
		if len(b) < 5+rl && len(b) < 16384 {
			return "", false
		}
		return validHost(tlsSNI(b[5:min(len(b), 5+rl)])), true
	}
	i := 0
	for i < len(b) && i < 10 && b[i] >= 'A' && b[i] <= 'Z' {
		i++
	}
	if i < 3 || i >= len(b) || b[i] != ' ' {
		return "", true // không phải HTTP / TLS → đi theo IP
	}
	hdr := string(b)
	e := strings.Index(hdr, "\r\n\r\n")
	if e < 0 {
		if len(b) >= 8192 {
			return "", true
		}
		return "", false
	}
	for _, l := range strings.Split(hdr[:e], "\r\n")[1:] {
		if k := strings.IndexByte(l, ':'); k > 0 && strings.EqualFold(strings.TrimSpace(l[:k]), "host") {
			h := strings.TrimSpace(l[k+1:])
			if hh, _, err := net.SplitHostPort(h); err == nil {
				h = hh
			}
			return validHost(h), true
		}
	}
	return "", true
}

func tlsSNI(h []byte) string {
	if len(h) < 4 || h[0] != 1 { // ClientHello
		return ""
	}
	p := h[4:]
	if len(p) < 34 {
		return ""
	}
	p = p[34:] // phiên bản + random
	if len(p) < 1 || len(p) < 1+int(p[0]) {
		return ""
	}
	p = p[1+int(p[0]):] // session id
	if len(p) < 2 {
		return ""
	}
	cs := int(p[0])<<8 | int(p[1])
	if len(p) < 2+cs {
		return ""
	}
	p = p[2+cs:]
	if len(p) < 1 || len(p) < 1+int(p[0]) {
		return ""
	}
	p = p[1+int(p[0]):] // compression
	if len(p) < 2 {
		return ""
	}
	el := int(p[0])<<8 | int(p[1])
	p = p[2:]
	if len(p) > el {
		p = p[:el]
	}
	for len(p) >= 4 {
		t, l := int(p[0])<<8|int(p[1]), int(p[2])<<8|int(p[3])
		if len(p) < 4+l {
			return ""
		}
		if t == 0 { // server_name
			d := p[4 : 4+l]
			if len(d) < 5 || d[2] != 0 {
				return ""
			}
			nl := int(d[3])<<8 | int(d[4])
			if len(d) < 5+nl {
				return ""
			}
			return string(d[5 : 5+nl])
		}
		p = p[4+l:]
	}
	return ""
}

// validHost: chỉ nhận tên miền thật (chữ, số, '-', '.', có dấu chấm, không phải IP).
func validHost(h string) string {
	h = strings.TrimSuffix(strings.ToLower(h), ".")
	if len(h) < 3 || len(h) > 253 || !strings.Contains(h, ".") || net.ParseIP(h) != nil {
		return ""
	}
	for _, r := range h {
		if !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9' || r == '-' || r == '.' || r == '_') {
			return ""
		}
	}
	if strings.HasPrefix(h, ".") || strings.HasPrefix(h, "-") || strings.Contains(h, "..") {
		return ""
	}
	return h
}

// peekHost: đọc trước TLS SNI hoặc HTTP Host mà không tiêu byte từ br. Hết giờ hoặc không phải TLS/HTTP → "".
func peekHost(c net.Conn, br *bufio.Reader, wait time.Duration) string {
	c.SetReadDeadline(time.Now().Add(wait))
	defer c.SetReadDeadline(time.Time{})
	first, err := br.Peek(1)
	if err != nil || len(first) == 0 {
		return ""
	}
	if first[0] == 0x16 { // TLS
		hdr, err := br.Peek(5)
		if err != nil || len(hdr) < 5 {
			return ""
		}
		rl := int(hdr[3])<<8 | int(hdr[4])
		want := 5 + rl
		if want > br.Size() {
			want = br.Size()
		}
		rec, _ := br.Peek(want)
		if len(rec) <= 5 {
			return ""
		}
		if h, done := parseHost(rec); done {
			return h
		}
		return validHost(tlsSNI(rec[5:min(len(rec), 5+rl)]))
	}
	if first[0] < 'A' || first[0] > 'Z' {
		return ""
	}
	maxHTTP := min(8192, br.Size())
	avail := br.Buffered()
	if avail > maxHTTP {
		avail = maxHTTP
	}
	for {
		buf, err := br.Peek(avail)
		if h, done := parseHost(buf); done {
			return h
		}
		if err != nil || avail >= maxHTTP {
			return ""
		}
		if _, err := br.Peek(avail + 1); err != nil {
			if n := br.Buffered(); n > avail {
				buf, _ = br.Peek(min(n, maxHTTP))
				h, _ := parseHost(buf)
				return h
			}
			return ""
		}
		avail = br.Buffered()
		if avail > maxHTTP {
			avail = maxHTTP
		}
	}
}

// ---------------------------------------------------------------- kiểm tra DNSBL (rửa IP)

func dnsblName(ip net.IP, zone string) string {
	if v4 := ip.To4(); v4 != nil {
		return fmt.Sprintf("%d.%d.%d.%d.%s", v4[3], v4[2], v4[1], v4[0], zone)
	}
	v6 := ip.To16()
	const hexChars = "0123456789abcdef"
	var b strings.Builder
	b.Grow(64 + len(zone))
	for i := 15; i >= 0; i-- {
		if i < 15 {
			b.WriteByte('.')
		}
		b.WriteByte(hexChars[v6[i]&0x0f])
		b.WriteByte('.')
		b.WriteByte(hexChars[v6[i]>>4])
	}
	b.WriteByte('.')
	b.WriteString(zone)
	return b.String()
}

// ipListed hỏi song song các vùng DNSBL (timeout 2 s / vùng).
// Trả về danh sách vùng báo bẩn và số vùng không xác định (lỗi mạng / resolver bị từ chối 127.255.255.x).
func (p *Pool) ipListed(ip net.IP) (lists []string, unknown int) {
	if ip == nil {
		return []string{}, 0
	}
	p.mu.RLock()
	var zones []string
	if ip.To4() != nil {
		zones = append(zones, p.c.Dnsbl4...)
	} else {
		zones = append(zones, p.c.Dnsbl6...)
	}
	p.mu.RUnlock()
	if len(zones) == 0 {
		return []string{}, 0
	}
	const (
		resClean = iota
		resDirty
		resUnknown
	)
	res := make([]int, len(zones))
	var wg sync.WaitGroup
	for i, z := range zones {
		wg.Add(1)
		go func(idx int, zone string) {
			defer wg.Done()
			ctx, cancel := context.WithTimeout(context.Background(), 2*time.Second)
			addrs, err := lookupHost(ctx, dnsblName(ip, zone))
			cancel()
			if err != nil {
				var de *net.DNSError
				if errors.As(err, &de) && de.IsNotFound {
					res[idx] = resClean
				} else {
					res[idx] = resUnknown
				}
				return
			}
			isZen := strings.EqualFold(zone, "zen.spamhaus.org")
			dirty := false
			unk := false
			for _, a := range addrs {
				rip := net.ParseIP(a).To4()
				if rip == nil {
					continue
				}
				if rip[0] == 127 && rip[1] == 255 && rip[2] == 255 {
					unk = true
					continue
				}
				if rip[0] == 127 && rip[1] == 0 && rip[2] == 0 {
					if isZen {
						if rip[3] >= 2 && rip[3] <= 9 {
							dirty = true
						}
					} else {
						dirty = true
					}
				}
			}
			if dirty {
				res[idx] = resDirty
			} else if unk {
				res[idx] = resUnknown
			} else {
				res[idx] = resClean
			}
		}(i, z)
	}
	wg.Wait()
	lists = []string{}
	for i, r := range res {
		switch r {
		case resDirty:
			lists = append(lists, zones[i])
		case resUnknown:
			unknown++
		}
	}
	return lists, unknown
}

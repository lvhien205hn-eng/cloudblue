// tor.go — quản lý tiến trình Tor theo từng nước và mở đường ra SOCKS5 cách ly theo phiên.
// 02/01r5 · #173
package main

import (
	"bufio"
	"context"
	"crypto/rand"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/netip"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

const (
	torGioiHanNut    = 12 << 20 // 12 MB
	torChuKyCapNhat  = 12 * time.Hour
	torToiDaThuTranh = 5
	torSongSongVong  = 3
	torSoDotMo       = 2
	torByteDo        = 200 * 1024
)

var (
	// 02/01r7 · #180: xin thêm địa chỉ nút để đếm số IP khác nhau thay vì số nút.
	torUrlOnionoo  = "https://onionoo.torproject.org/details?type=relay&running=true&flag=Exit&fields=country,or_addresses,exit_addresses"
	torHanNhan     = 10 * time.Minute
	torChuKyKiemIP = 10 * time.Minute
	torChuKyDon    = 30 * time.Second
	torChoVongThem = 2500 * time.Millisecond
	torHanMauCu    = 12 * time.Hour
	torChoTaiPhu   = 20 * time.Second
	torGianLoiNong = 10 * time.Minute
	torHanNong     = 4 * time.Minute  // 02/01r7 · #180: quá hạn mà Tor chưa vào được mạng thì tắt tiến trình làm nóng
	torHanTaiNut   = 60 * time.Second // 02/01r7 · #180: hạn 1 lượt tải bảng IP Tor
	torTraceURL    = "https://www.cloudflare.com/cdn-cgi/trace"
	torTaoLenh     = func(bin, torrc string) *exec.Cmd { return exec.Command(bin, "-f", torrc) }
)

// Bảng số IP ra Tor khác nhau theo nước (đo thật · 02/01r7 · #180).
var torNutMacDinh = map[string]int{
	"US": 534, "DE": 222, "NL": 175, "SE": 46, "CH": 34, "PL": 29, "RO": 23,
	"FR": 21, "AT": 18, "NO": 18, "FI": 18, "DK": 16, "IS": 14, "CZ": 13,
	"UA": 13, "SG": 12, "IT": 12, "BG": 12, "ZA": 10, "GB": 10, "HK": 9,
	"HU": 9, "BA": 7, "ID": 7, "CA": 5, "MD": 5, "LT": 5, "MY": 4, "RS": 4,
	"AU": 3, "VN": 3, "HR": 3, "ES": 3, "JP": 3, "CL": 3, "NZ": 2, "CR": 2,
	"MX": 2, "PE": 2, "TW": 2, "VG": 2, "SI": 2, "TR": 1, "EE": 1, "AE": 1,
	"IN": 1, "AZ": 1, "IL": 1, "KR": 1, "BE": 1, "SC": 1,
}

type torQuanLy struct {
	bat   bool
	bin   string
	dir   string
	toiDa int
	log   func(string, ...any)

	mu          sync.Mutex
	nuoc        map[string]int
	capNhatNut  time.Time
	dangTaiNut  bool
	chay        map[string]*torTienTrinh
	dong        bool
	dangNong    bool
	loiNongCuoi time.Time
	nongCmd     *exec.Cmd
	tat         chan struct{}
	tatOnce     sync.Once
}

func torQuanLyMoi(bin, dir string, bat bool, toiDa int, log func(string, ...any)) *torQuanLy {
	if log == nil {
		log = func(string, ...any) {}
	}
	if toiDa <= 0 {
		toiDa = 12
	}
	q := &torQuanLy{
		bat:   bat,
		bin:   bin,
		dir:   dir,
		toiDa: toiDa,
		log:   log,
		nuoc:  make(map[string]int, len(torNutMacDinh)),
		chay:  make(map[string]*torTienTrinh),
		tat:   make(chan struct{}),
	}
	for k, v := range torNutMacDinh {
		q.nuoc[k] = v
	}
	if q.bat {
		if q.bin == "" {
			q.bat = false
			q.log("tor: chưa cấu hình đường dẫn tor.exe, tạm tắt Tor")
		} else if fi, err := os.Stat(q.bin); err != nil || fi.IsDir() {
			q.bat = false
			q.log("tor: không tìm thấy tor.exe (%v), tạm tắt Tor", err)
		}
	}
	if q.bat {
		go q.vongDon()
	}
	return q
}

func (q *torQuanLy) dangBat() bool {
	return q != nil && q.bat
}

func (q *torQuanLy) bangNuoc() map[string]int {
	if !q.dangBat() {
		return nil
	}
	q.mu.Lock()
	defer q.mu.Unlock()
	out := make(map[string]int, len(q.nuoc))
	for k, v := range q.nuoc {
		if v >= 1 {
			out[k] = v
		}
	}
	return out
}

func (q *torQuanLy) coNuoc(cc string) bool {
	if !q.dangBat() {
		return false
	}
	q.mu.Lock()
	n := q.nuoc[cc]
	q.mu.Unlock()
	return n >= 1
}

func (q *torQuanLy) soDangChay() int {
	if q == nil {
		return 0
	}
	q.mu.Lock()
	n := len(q.chay)
	q.mu.Unlock()
	return n
}

// torLayIP tách IP từ chuỗi địa chỉ Onionoo (có thể kèm cổng hoặc ngoặc vuông). 02/01r7 · #180
func torLayIP(raw string, chiV4 bool) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	host := raw
	if h, _, err := net.SplitHostPort(raw); err == nil {
		host = h
	} else {
		host = strings.Trim(raw, "[]")
	}
	ip := net.ParseIP(host)
	if ip == nil {
		return ""
	}
	if ip4 := ip.To4(); ip4 != nil {
		return ip4.String()
	}
	if chiV4 {
		return ""
	}
	return ip.String()
}

// torDemIPOnionoo đếm số IP khác nhau theo từng nước từ JSON Onionoo. 02/01r7 · #180
func torDemIPOnionoo(s string) map[string]int {
	var res struct {
		Relays []struct {
			Country       string   `json:"country"`
			ORAddresses   []string `json:"or_addresses"`
			ExitAddresses []string `json:"exit_addresses"`
		} `json:"relays"`
	}
	if err := json.Unmarshal([]byte(s), &res); err != nil || len(res.Relays) == 0 {
		return nil
	}
	ips := make(map[string]map[string]struct{})
	them := func(cc, ip string) {
		if ip == "" {
			return
		}
		tap, ok := ips[cc]
		if !ok {
			tap = make(map[string]struct{})
			ips[cc] = tap
		}
		tap[ip] = struct{}{}
	}
	for _, r := range res.Relays {
		cc := strings.ToUpper(strings.TrimSpace(r.Country))
		if len(cc) != 2 {
			continue
		}
		daThem := false
		for _, ea := range r.ExitAddresses {
			if ip := torLayIP(ea, false); ip != "" {
				them(cc, ip)
				daThem = true
			}
		}
		if !daThem {
			for _, oa := range r.ORAddresses {
				if ip := torLayIP(oa, true); ip != "" {
					them(cc, ip)
					break
				}
			}
		}
	}
	moi := make(map[string]int, len(ips))
	for cc, tap := range ips {
		if len(tap) >= 1 {
			moi[cc] = len(tap)
		}
	}
	return moi
}

func (q *torQuanLy) lamMoiNut(ctx context.Context, ep bool) {
	if !q.dangBat() {
		return
	}
	q.mu.Lock()
	if q.dangTaiNut || (!ep && !q.capNhatNut.IsZero() && time.Since(q.capNhatNut) < torChuKyCapNhat) {
		q.mu.Unlock()
		return
	}
	q.dangTaiNut = true
	q.mu.Unlock()

	defer func() {
		q.mu.Lock()
		q.dangTaiNut = false
		q.mu.Unlock()
	}()

	cl := vgHttpClient(vgHanTaiTrang)
	defer cl.CloseIdleConnections()
	s, err := vgTaiChuoi(ctx, cl, torUrlOnionoo, torGioiHanNut)
	if err != nil {
		return
	}
	moi := torDemIPOnionoo(s)
	if len(moi) == 0 {
		return
	}
	q.mu.Lock()
	q.nuoc = moi
	q.capNhatNut = time.Now()
	q.mu.Unlock()
	q.log("tor: cập nhật %d nước có IP ra", len(moi))
}

func (q *torQuanLy) vongDon() {
	tk := time.NewTicker(torChuKyDon)
	defer tk.Stop()
	for {
		select {
		case <-q.tat:
			return
		case <-tk.C:
			q.donNhan()
		}
	}
}

func (q *torQuanLy) donNhan() {
	now := time.Now()
	var canTat []*torTienTrinh
	q.mu.Lock()
	for cc, p := range q.chay {
		p.mu.Lock()
		nhan := p.soDung == 0 && !p.nhanTu.IsZero() && now.Sub(p.nhanTu) >= torHanNhan
		p.mu.Unlock()
		if nhan {
			delete(q.chay, cc)
			canTat = append(canTat, p)
		}
	}
	q.mu.Unlock()
	for _, p := range canTat {
		p.dung()
	}
}

func (q *torQuanLy) Close() {
	if q == nil {
		return
	}
	q.tatOnce.Do(func() {
		close(q.tat)
		q.mu.Lock()
		q.dong = true
		ds := make([]*torTienTrinh, 0, len(q.chay))
		for k, p := range q.chay {
			delete(q.chay, k)
			ds = append(ds, p)
		}
		nong := q.nongCmd
		q.mu.Unlock()
		if nong != nil && nong.Process != nil {
			_ = nong.Process.Kill()
		}
		for _, p := range ds {
			p.dung()
		}
	})
}

// dungTatCa tắt mọi tiến trình Tor đang chạy nhưng không khoá các lần mở sau.
func (q *torQuanLy) dungTatCa() {
	if q == nil {
		return
	}
	q.mu.Lock()
	ds := make([]*torTienTrinh, 0, len(q.chay))
	for k, p := range q.chay {
		delete(q.chay, k)
		ds = append(ds, p)
	}
	nong := q.nongCmd
	q.mu.Unlock()
	if nong != nil && nong.Process != nil {
		_ = nong.Process.Kill()
	}
	for _, p := range ds {
		p.dung()
	}
}

// torTienTrinh đại diện cho 1 tiến trình tor.exe phục vụ 1 nước.
type torTienTrinh struct {
	ql      *torQuanLy
	cc      string
	socks   string
	dataDir string
	cmd     *exec.Cmd

	sanSang chan struct{}
	loiKhoi error
	done    chan struct{}
	doneO   sync.Once

	mu     sync.Mutex
	soDung int
	nhanTu time.Time
	cacRa  map[*torLoiRa]struct{}
}

func (q *torQuanLy) layTienTrinh(ctx context.Context, cc string) (*torTienTrinh, error) {
	q.mu.Lock()
	if q.dong {
		q.mu.Unlock()
		return nil, loiMa("het_may", "Công cụ đang tắt.")
	}
	if p, ok := q.chay[cc]; ok {
		select {
		case <-p.done:
			delete(q.chay, cc)
		default:
			p.mu.Lock()
			p.soDung++
			p.nhanTu = time.Time{}
			p.mu.Unlock()
			q.mu.Unlock()
			if err := p.choSanSang(ctx); err != nil {
				p.giamDung()
				return nil, err
			}
			return p, nil
		}
	}

	// Đầy giới hạn → tắt nước nhàn rỗi lâu nhất.
	if len(q.chay) >= q.toiDa {
		var chonCC string
		var chonP *torTienTrinh
		var lauNhat time.Time
		for k, p := range q.chay {
			p.mu.Lock()
			okNhan := p.soDung == 0 && !p.nhanTu.IsZero()
			tu := p.nhanTu
			p.mu.Unlock()
			if okNhan && (chonP == nil || tu.Before(lauNhat)) {
				chonCC = k
				chonP = p
				lauNhat = tu
			}
		}
		if chonP == nil {
			q.mu.Unlock()
			return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
		}
		delete(q.chay, chonCC)
		go chonP.dung()
	}

	p, err := q.khoiDong(cc)
	if err != nil {
		q.mu.Unlock()
		return nil, err
	}
	p.soDung = 1
	q.chay[cc] = p
	q.mu.Unlock()

	if err := p.choSanSang(ctx); err != nil {
		p.giamDung()
		return nil, err
	}
	return p, nil
}

func (p *torTienTrinh) choSanSang(ctx context.Context) error {
	select {
	case <-p.sanSang:
		if p.loiKhoi != nil {
			return p.loiKhoi
		}
		select {
		case <-p.done:
			return loiMa("het_may", "Tiến trình Tor đã thoát.")
		default:
			return nil
		}
	case <-p.done:
		if p.loiKhoi != nil {
			return p.loiKhoi
		}
		return loiMa("het_may", "Tiến trình Tor đã thoát.")
	case <-ctx.Done():
		return loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}
}

func (p *torTienTrinh) giamDung() {
	p.mu.Lock()
	if p.soDung > 0 {
		p.soDung--
	}
	if p.soDung == 0 {
		p.nhanTu = time.Now()
	}
	p.mu.Unlock()
}

func (p *torTienTrinh) dangKy(lr *torLoiRa) {
	p.mu.Lock()
	p.cacRa[lr] = struct{}{}
	p.mu.Unlock()
}

func (p *torTienTrinh) huyDangKy(lr *torLoiRa) {
	p.mu.Lock()
	delete(p.cacRa, lr)
	if p.soDung > 0 {
		p.soDung--
	}
	if p.soDung == 0 {
		p.nhanTu = time.Now()
	}
	p.mu.Unlock()
}

func (p *torTienTrinh) dongHet() {
	p.doneO.Do(func() {
		close(p.done)
		p.mu.Lock()
		ds := make([]*torLoiRa, 0, len(p.cacRa))
		for lr := range p.cacRa {
			ds = append(ds, lr)
		}
		p.mu.Unlock()
		for _, lr := range ds {
			lr.Close()
		}
	})
}

func (p *torTienTrinh) dung() {
	if p.cmd != nil && p.cmd.Process != nil {
		_ = p.cmd.Process.Kill()
	}
	p.dongHet()
}

func torCongTrong() (int, error) {
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return 0, err
	}
	addr := ln.Addr().(*net.TCPAddr)
	_ = ln.Close()
	return addr.Port, nil
}

func torTimGeoIP(bin, ten string) string {
	thuMuc := filepath.Dir(bin)
	ungVien := []string{
		filepath.Join(thuMuc, "..", "data", ten),
		filepath.Join(thuMuc, ten),
	}
	for _, p := range ungVien {
		if fi, err := os.Stat(p); err == nil && !fi.IsDir() {
			if abs, err := filepath.Abs(p); err == nil {
				return abs
			}
			return p
		}
	}
	return ""
}

func torDinhDangDuongDan(p string) string {
	s := filepath.ToSlash(p)
	if strings.ContainsAny(s, " \t") {
		return `"` + s + `"`
	}
	return s
}

func torChepDanhBa(tu, den string) {
	if tu == "" || den == "" {
		return
	}
	_ = os.MkdirAll(den, 0755)
	ent, err := os.ReadDir(tu)
	if err != nil {
		return
	}
	for _, e := range ent {
		if e.IsDir() {
			continue
		}
		n := e.Name()
		if n == "cached-certs" || n == "cached-microdesc-consensus" || strings.HasPrefix(n, "cached-microdescs") {
			b, err := os.ReadFile(filepath.Join(tu, n))
			if err != nil || len(b) == 0 {
				continue
			}
			tmp := filepath.Join(den, fmt.Sprintf("%s.tmp.%d", n, time.Now().UnixNano()))
			if err := os.WriteFile(tmp, b, 0600); err == nil {
				if err := os.Rename(tmp, filepath.Join(den, n)); err != nil {
					_ = os.Remove(tmp)
				}
			}
		}
	}
}

func (q *torQuanLy) khoiDong(cc string) (*torTienTrinh, error) {
	cong, err := torCongTrong()
	if err != nil {
		return nil, loiMa("het_may", "Không mở được cổng nội bộ cho Tor.")
	}
	gocTor := filepath.Join(q.dir, "tor")
	dataDir := filepath.Join(gocTor, strings.ToLower(cc))
	if err := os.MkdirAll(dataDir, 0755); err != nil {
		return nil, loiMa("het_may", "Không tạo được thư mục dữ liệu Tor.")
	}
	// Chép sẵn danh bạ từ _mau nếu thư mục nước mới chưa có.
	if _, err := os.Stat(filepath.Join(dataDir, "cached-microdesc-consensus")); err != nil {
		torChepDanhBa(filepath.Join(gocTor, "_mau"), dataDir)
	}

	var sb strings.Builder
	fmt.Fprintf(&sb, "SocksPort 127.0.0.1:%d IsolateSOCKSAuth KeepAliveIsolateSOCKSAuth\n", cong)
	fmt.Fprintf(&sb, "DataDirectory %s\n", torDinhDangDuongDan(dataDir))
	if g4 := torTimGeoIP(q.bin, "geoip"); g4 != "" {
		fmt.Fprintf(&sb, "GeoIPFile %s\n", torDinhDangDuongDan(g4))
	}
	if g6 := torTimGeoIP(q.bin, "geoip6"); g6 != "" {
		fmt.Fprintf(&sb, "GeoIPv6File %s\n", torDinhDangDuongDan(g6))
	}
	if torDiaChiRa != nil {
		if s := strings.TrimSpace(torDiaChiRa()); s != "" {
			if ip := net.ParseIP(s); ip != nil {
				fmt.Fprintf(&sb, "OutboundBindAddress %s\n", ip.String())
			}
		}
	}
	fmt.Fprintf(&sb, "ExitNodes {%s}\n", strings.ToLower(cc))
	sb.WriteString("StrictNodes 1\n")
	sb.WriteString("ClientOnly 1\n")
	sb.WriteString("AvoidDiskWrites 1\n")
	sb.WriteString("MaxCircuitDirtiness 86400\n")
	sb.WriteString("Log notice stdout\n")
	sb.WriteString("SafeLogging 1\n")

	torrc := filepath.Join(dataDir, "torrc")
	if err := os.WriteFile(torrc, []byte(sb.String()), 0600); err != nil {
		return nil, loiMa("het_may", "Không ghi được cấu hình Tor.")
	}

	cmd := torTaoLenh(q.bin, torrc)
	torDatThuocTinh(cmd)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return nil, loiMa("het_may", "Không mở được đầu ra Tor.")
	}
	cmd.Stderr = io.Discard

	if err := cmd.Start(); err != nil {
		q.log("tor: không chạy được tor.exe: %v", err)
		return nil, loiMa("het_may", "Không khởi động được Tor.")
	}
	torGanJob(cmd)

	p := &torTienTrinh{
		ql:      q,
		cc:      cc,
		socks:   fmt.Sprintf("127.0.0.1:%d", cong),
		dataDir: dataDir,
		cmd:     cmd,
		sanSang: make(chan struct{}),
		done:    make(chan struct{}),
		cacRa:   make(map[*torLoiRa]struct{}),
	}

	go func() {
		sc := bufio.NewScanner(stdout)
		sc.Buffer(make([]byte, 0, 16384), 65536)
		daSan := false
		for sc.Scan() {
			line := sc.Text()
			if !daSan && strings.Contains(line, "Bootstrapped 100%") {
				daSan = true
				close(p.sanSang)
				go torChepDanhBa(dataDir, filepath.Join(gocTor, "_mau"))
			}
		}
		errWait := cmd.Wait()
		if !daSan {
			if errWait != nil {
				p.loiKhoi = loiMa("het_may", "Tor khởi động không thành công.")
			} else {
				p.loiKhoi = loiMa("het_may", "Tor thoát sớm.")
			}
			close(p.sanSang)
		}
		q.mu.Lock()
		if q.chay[cc] == p {
			delete(q.chay, cc)
		}
		q.mu.Unlock()
		p.dongHet()
	}()

	return p, nil
}

// lamNong chạy ngầm 1 tiến trình Tor không gắn nước để tải sẵn danh bạ vào _mau.
func (q *torQuanLy) lamNong(ctx context.Context) {
	if !q.dangBat() || q.dir == "" {
		return
	}
	gocTor := filepath.Join(q.dir, "tor")
	mauDir := filepath.Join(gocTor, "_mau")
	mauCons := filepath.Join(mauDir, "cached-microdesc-consensus")
	if fi, err := os.Stat(mauCons); err == nil && !fi.IsDir() && fi.Size() > 0 && time.Since(fi.ModTime()) < torHanMauCu {
		return
	}

	q.mu.Lock()
	if q.dong || q.dangNong {
		q.mu.Unlock()
		return
	}
	if !q.loiNongCuoi.IsZero() && time.Since(q.loiNongCuoi) < torGianLoiNong {
		q.mu.Unlock()
		return
	}
	q.dangNong = true
	q.mu.Unlock()

	thanhCong := false
	defer func() {
		q.mu.Lock()
		q.dangNong = false
		q.nongCmd = nil
		if !thanhCong {
			q.loiNongCuoi = time.Now()
		} else {
			q.loiNongCuoi = time.Time{}
		}
		q.mu.Unlock()
	}()

	cong, err := torCongTrong()
	if err != nil {
		return
	}
	dataDir := filepath.Join(gocTor, "_nong")
	if err := os.MkdirAll(dataDir, 0755); err != nil {
		return
	}

	var sb strings.Builder
	fmt.Fprintf(&sb, "SocksPort 127.0.0.1:%d\n", cong)
	fmt.Fprintf(&sb, "DataDirectory %s\n", torDinhDangDuongDan(dataDir))
	if g4 := torTimGeoIP(q.bin, "geoip"); g4 != "" {
		fmt.Fprintf(&sb, "GeoIPFile %s\n", torDinhDangDuongDan(g4))
	}
	if g6 := torTimGeoIP(q.bin, "geoip6"); g6 != "" {
		fmt.Fprintf(&sb, "GeoIPv6File %s\n", torDinhDangDuongDan(g6))
	}
	if torDiaChiRa != nil {
		if s := strings.TrimSpace(torDiaChiRa()); s != "" {
			if ip := net.ParseIP(s); ip != nil {
				fmt.Fprintf(&sb, "OutboundBindAddress %s\n", ip.String())
			}
		}
	}
	sb.WriteString("ClientOnly 1\n")
	sb.WriteString("Log notice stdout\n")
	sb.WriteString("SafeLogging 1\n")

	torrc := filepath.Join(dataDir, "torrc")
	if err := os.WriteFile(torrc, []byte(sb.String()), 0600); err != nil {
		return
	}

	cmd := torTaoLenh(q.bin, torrc)
	torDatThuocTinh(cmd)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		return
	}
	cmd.Stderr = io.Discard

	q.mu.Lock()
	if q.dong {
		q.mu.Unlock()
		return
	}
	if err := cmd.Start(); err != nil {
		q.mu.Unlock()
		q.log("tor: không khởi động được tiến trình làm nóng: %v", err)
		return
	}
	q.nongCmd = cmd
	q.mu.Unlock()
	torGanJob(cmd)

	sanSang := make(chan struct{})
	xong := make(chan struct{})
	go func() {
		defer close(xong)
		sc := bufio.NewScanner(stdout)
		sc.Buffer(make([]byte, 0, 16384), 65536)
		daSan := false
		for sc.Scan() {
			if !daSan && strings.Contains(sc.Text(), "Bootstrapped 100%") {
				daSan = true
				close(sanSang)
			}
		}
		_ = cmd.Wait()
	}()

	// Chờ Bootstrapped 100%, có hạn giờ: lõi chạy thường trực nên mạng chặn Tor thì không để tiến trình nằm lại mãi.
	hanNong := time.NewTimer(torHanNong)
	defer hanNong.Stop()
	select {
	case <-sanSang:
	case <-xong:
		return
	case <-hanNong.C:
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		<-xong
		q.log("tor: làm nóng quá %s chưa xong, dừng và thử lại sau", torHanNong)
		return
	case <-ctx.Done():
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		<-xong
		return
	case <-q.tat:
		if cmd.Process != nil {
			_ = cmd.Process.Kill()
		}
		<-xong
		return
	}

	// Chờ thêm cho tải xong danh bạ phụ.
	if torChoTaiPhu > 0 {
		tm := time.NewTimer(torChoTaiPhu)
		select {
		case <-tm.C:
		case <-xong:
			tm.Stop()
			return
		case <-ctx.Done():
			tm.Stop()
			if cmd.Process != nil {
				_ = cmd.Process.Kill()
			}
			<-xong
			return
		case <-q.tat:
			tm.Stop()
			if cmd.Process != nil {
				_ = cmd.Process.Kill()
			}
			<-xong
			return
		}
	}

	torChepDanhBa(dataDir, mauDir)
	if cmd.Process != nil {
		_ = cmd.Process.Kill()
	}
	<-xong
	if fi, err := os.Stat(mauCons); err == nil && !fi.IsDir() && fi.Size() > 0 {
		thanhCong = true
		q.log("tor: làm nóng danh bạ mẫu xong")
	}
}

func torUserNgauNhien() string {
	var b [8]byte
	_, _ = rand.Read(b[:])
	return hex.EncodeToString(b[:])
}

// torDialSOCKS5 mở kết nối TCP qua cổng SOCKS5 nội bộ của Tor, gửi tên miền để Tor tự phân giải.
func torDialSOCKS5(ctx context.Context, socksAddr, user, pass, host string, port uint16) (net.Conn, error) {
	d := net.Dialer{Timeout: 10 * time.Second}
	conn, err := d.DialContext(ctx, "tcp", socksAddr)
	if err != nil {
		return nil, err
	}
	if dl, ok := ctx.Deadline(); ok {
		_ = conn.SetDeadline(dl)
	} else {
		_ = conn.SetDeadline(time.Now().Add(20 * time.Second))
	}
	// 1. Chào + chọn xác thực user/pass (0x02).
	if _, err := conn.Write([]byte{0x05, 0x01, 0x02}); err != nil {
		_ = conn.Close()
		return nil, err
	}
	var rep [2]byte
	if _, err := io.ReadFull(conn, rep[:]); err != nil {
		_ = conn.Close()
		return nil, err
	}
	if rep[0] != 0x05 || rep[1] != 0x02 {
		_ = conn.Close()
		return nil, fmt.Errorf("tor socks5 từ chối phương thức xác thực (%d)", rep[1])
	}

	// 2. Xác thực RFC 1929.
	if len(user) > 255 || len(pass) > 255 {
		_ = conn.Close()
		return nil, errors.New("tài khoản socks5 quá dài")
	}
	auth := make([]byte, 0, 3+len(user)+len(pass))
	auth = append(auth, 0x01, byte(len(user)))
	auth = append(auth, user...)
	auth = append(auth, byte(len(pass)))
	auth = append(auth, pass...)
	if _, err := conn.Write(auth); err != nil {
		_ = conn.Close()
		return nil, err
	}
	if _, err := io.ReadFull(conn, rep[:]); err != nil {
		_ = conn.Close()
		return nil, err
	}
	if rep[0] != 0x01 || rep[1] != 0x00 {
		_ = conn.Close()
		return nil, errors.New("tor socks5 sai xác thực")
	}

	// 3. Yêu cầu CONNECT (gửi nguyên tên miền, không tự phân giải).
	req := make([]byte, 0, 7+len(host))
	req = append(req, 0x05, 0x01, 0x00)
	if ip := net.ParseIP(host); ip != nil {
		if ip4 := ip.To4(); ip4 != nil {
			req = append(req, 0x01)
			req = append(req, ip4...)
		} else {
			req = append(req, 0x04)
			req = append(req, ip.To16()...)
		}
	} else {
		if len(host) > 255 {
			_ = conn.Close()
			return nil, errors.New("tên miền quá dài")
		}
		req = append(req, 0x03, byte(len(host)))
		req = append(req, host...)
	}
	var pb [2]byte
	binary.BigEndian.PutUint16(pb[:], port)
	req = append(req, pb[:]...)
	if _, err := conn.Write(req); err != nil {
		_ = conn.Close()
		return nil, err
	}

	// 4. Đọc phản hồi.
	var hdr [4]byte
	if _, err := io.ReadFull(conn, hdr[:]); err != nil {
		_ = conn.Close()
		return nil, err
	}
	if hdr[0] != 0x05 {
		_ = conn.Close()
		return nil, errors.New("phản hồi socks5 lạ")
	}
	var skip int
	switch hdr[3] {
	case 0x01:
		skip = 4 + 2
	case 0x04:
		skip = 16 + 2
	case 0x03:
		var lb [1]byte
		if _, err := io.ReadFull(conn, lb[:]); err != nil {
			_ = conn.Close()
			return nil, err
		}
		skip = int(lb[0]) + 2
	default:
		_ = conn.Close()
		return nil, errors.New("kiểu địa chỉ socks5 lạ")
	}
	if skip > 0 {
		buf := make([]byte, skip)
		if _, err := io.ReadFull(conn, buf); err != nil {
			_ = conn.Close()
			return nil, err
		}
	}
	if hdr[1] != 0x00 {
		_ = conn.Close()
		return nil, fmt.Errorf("%w: socks5 mã %d", errDich, hdr[1])
	}
	_ = conn.SetDeadline(time.Time{})
	return conn, nil
}

func torTraceQua(ctx context.Context, cl *http.Client) (ip, loc string, err error) {
	if torTraceURL == "https://www.cloudflare.com/cdn-cgi/trace" {
		return traceVia(ctx, cl)
	}
	rq, err := http.NewRequestWithContext(ctx, "GET", torTraceURL, nil)
	if err != nil {
		return "", "", err
	}
	r, err := cl.Do(rq)
	if err != nil {
		return "", "", err
	}
	defer r.Body.Close()
	b, err := io.ReadAll(io.LimitReader(r.Body, 8192))
	if err != nil {
		return "", "", err
	}
	for _, l := range strings.Split(string(b), "\n") {
		l = strings.TrimSpace(l)
		if v, ok := strings.CutPrefix(l, "ip="); ok {
			ip = v
		}
		if v, ok := strings.CutPrefix(l, "loc="); ok {
			loc = v
		}
	}
	if ip == "" {
		err = fmt.Errorf("trang kiểm IP trả lời lạ (%d)", r.StatusCode)
	}
	return
}

func (q *torQuanLy) mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	if !q.dangBat() {
		return nil, loiMa("het_may", "Tor đang tắt.")
	}
	if !q.coNuoc(cc) {
		return nil, loiMa("het_may", "Nước này không có nút ra Tor.")
	}
	p, err := q.layTienTrinh(ctx, cc)
	if err != nil {
		return nil, err
	}

	type kqVong struct {
		user    string
		ip      string
		ms      int
		mbps    float64
		biTranh bool
		err     error
	}

	biTranh := false
	var loiCuoi error

	for dot := 0; dot < torSoDotMo; dot++ {
		if ctx.Err() != nil {
			p.giamDung()
			return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
		}

		dotCtx, huyDot := context.WithCancel(ctx)
		ch := make(chan kqVong, torSongSongVong)

		for i := 0; i < torSongSongVong; i++ {
			user := torUserNgauNhien()
			go func(u string) {
				dialFn := func(dctx context.Context, host string, port uint16) (net.Conn, error) {
					return torDialSOCKS5(dctx, p.socks, u, "x", host, port)
				}
				cl := httpVia(dialFn)
				defer cl.CloseIdleConnections()

				ip, loc, err := torTraceQua(dotCtx, cl)
				if err != nil {
					ch <- kqVong{err: err}
					return
				}
				locUp := strings.ToUpper(strings.TrimSpace(loc))
				if locUp != "T1" && locUp != cc {
					ch <- kqVong{err: fmt.Errorf("tor ra sai nước (%s)", locUp)}
					return
				}
				if tranh != nil && tranh[ip] {
					ch <- kqVong{biTranh: true}
					return
				}
				var ms int
				t1 := time.Now()
				if _, _, err2 := torTraceQua(dotCtx, cl); err2 == nil {
					ms = int(time.Since(t1).Milliseconds())
				}
				mbps := doMbps(dotCtx, cl, torByteDo)
				ch <- kqVong{user: u, ip: ip, ms: ms, mbps: mbps}
			}(user)
		}

		var tot *kqVong
		var choThem *time.Timer
		var choThemCh <-chan time.Time
		xong := 0

	vongThu:
		for xong < torSongSongVong {
			select {
			case <-ctx.Done():
				break vongThu
			case <-choThemCh:
				break vongThu
			case r := <-ch:
				xong++
				if r.err != nil {
					loiCuoi = r.err
					continue
				}
				if r.biTranh {
					biTranh = true
					continue
				}
				if tot == nil {
					cp := r
					tot = &cp
					if xong < torSongSongVong && torChoVongThem > 0 {
						choThem = time.NewTimer(torChoVongThem)
						choThemCh = choThem.C
					}
				} else if r.mbps > tot.mbps || (r.mbps == tot.mbps && r.ms > 0 && (tot.ms == 0 || r.ms < tot.ms)) {
					cp := r
					tot = &cp
				}
			}
		}

		if choThem != nil {
			choThem.Stop()
		}
		huyDot()

		if tot != nil {
			lr := &torLoiRa{
				p:    p,
				user: tot.user,
				done: make(chan struct{}),
				tt: TTLoiRa{
					Loai: "tor",
					Ten:  "tor:" + cc,
					CC:   cc,
					IP:   tot.ip,
					Ms:   tot.ms,
					Mbps: tot.mbps,
					Tu:   time.Now(),
				},
			}
			p.dangKy(lr)
			go lr.vongCapNhatIP()
			return lr, nil
		}
	}

	p.giamDung()
	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}
	if biTranh {
		return nil, loiMa("het_ip_moi", "Nước này chưa có IP khác, máy đang giữ IP hiện tại.")
	}
	if loiCuoi != nil {
		q.log("tor %s: lỗi kiểm IP: %v", cc, loiCuoi)
	}
	return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
}

type torAddr struct{}

func (torAddr) Network() string { return "tcp" }
func (torAddr) String() string  { return "tor:0" }

type torConn struct {
	net.Conn
}

func (c *torConn) RemoteAddr() net.Addr { return torAddr{} }

func (c *torConn) CloseWrite() error {
	if cw, ok := c.Conn.(interface{ CloseWrite() error }); ok {
		return cw.CloseWrite()
	}
	return nil
}

type torLoiRa struct {
	p     *torTienTrinh
	user  string
	done  chan struct{}
	doneO sync.Once

	mu sync.RWMutex
	tt TTLoiRa
}

func (l *torLoiRa) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errKhongDuong
	case <-l.p.done:
		l.Close()
		return nil, errKhongDuong
	default:
	}
	conn, err := torDialSOCKS5(ctx, l.p.socks, l.user, "x", host, port)
	if err != nil {
		select {
		case <-l.p.done:
			l.Close()
			return nil, errKhongDuong
		default:
		}
		if errors.Is(err, errDich) {
			return nil, err
		}
		return nil, fmt.Errorf("%w: %v", errDich, err)
	}
	return &torConn{Conn: conn}, nil
}

func (l *torLoiRa) DialUDP(netip.AddrPort) (net.Conn, error) {
	return nil, errKhongUDP
}

func (l *torLoiRa) TT() TTLoiRa {
	l.mu.RLock()
	defer l.mu.RUnlock()
	return l.tt
}

func (l *torLoiRa) Done() <-chan struct{} {
	return l.done
}

func (l *torLoiRa) Close() {
	l.doneO.Do(func() {
		close(l.done)
		l.p.huyDangKy(l)
	})
}

// vongCapNhatIP hỏi lại IP mỗi 10 phút vì Tor tự đổi vòng khi nút ra hỏng.
func (l *torLoiRa) vongCapNhatIP() {
	tk := time.NewTicker(torChuKyKiemIP)
	defer tk.Stop()
	for {
		select {
		case <-l.done:
			return
		case <-l.p.done:
			l.Close()
			return
		case <-tk.C:
			c, cancel := context.WithTimeout(context.Background(), 20*time.Second)
			cl := httpVia(l.Dial)
			t0 := time.Now()
			ip, _, err := torTraceQua(c, cl)
			ms := int(time.Since(t0).Milliseconds())
			cl.CloseIdleConnections()
			cancel()
			if err == nil && ip != "" {
				l.mu.Lock()
				if l.tt.IP != ip {
					l.tt.IP = ip
					l.tt.Tu = time.Now()
				}
				if ms > 0 {
					l.tt.Ms = ms
				}
				l.mu.Unlock()
			}
		}
	}
}

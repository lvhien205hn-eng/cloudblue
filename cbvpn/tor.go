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
	"sync/atomic"
	"time"
)

const (
	torGioiHanNut    = 12 << 20 // 12 MB
	torChuKyCapNhat  = 12 * time.Hour
	torToiDaThuTranh = 5
	torVongDau       = 3
	torVongThem      = 2
	torToiDaVong     = 9
	torTrongSoNho    = 200
)

var (
	// 02/01r7 · #180: xin thêm địa chỉ nút để đếm số IP khác nhau thay vì số nút.
	// 03.01a: lấy thêm consensus_weight để loại nút ra quá yếu (< 200).
	torUrlOnionoo    = "https://onionoo.torproject.org/details?type=relay&running=true&flag=Exit&fields=country,or_addresses,exit_addresses,consensus_weight"
	torHanNhan       = 10 * time.Minute
	torHanChoSan     = 10 * time.Minute
	torChuKyKiemIP   = 10 * time.Minute
	torChuKyDon      = 30 * time.Second
	torNhipThem      = 2500 * time.Millisecond
	torChoVongThem   = 400 * time.Millisecond
	torHanMo         = 14 * time.Second
	torHanKhoiDong   = 25 * time.Second
	torHanKhoiLanDau = 90 * time.Second
	torHanDieuKhien  = 3 * time.Second
	torHanNghi       = 10 * time.Minute
	torPhatItGoc     = 30 * time.Minute
	torPhatItToiDa   = 6 * time.Hour
	torPhatNhieu     = 3 * time.Minute
	torHanMauCu      = 12 * time.Hour
	torChoTaiPhu     = 20 * time.Second
	torGianLoiNong   = 10 * time.Minute
	torHanNong       = 4 * time.Minute  // 02/01r7 · #180: quá hạn mà Tor chưa vào được mạng thì tắt tiến trình làm nóng
	torHanTaiNut     = 60 * time.Second // 02/01r7 · #180: hạn 1 lượt tải bảng IP Tor
	torTraceURL      = "https://www.cloudflare.com/cdn-cgi/trace"
	torTaoLenh       = func(bin, torrc string) *exec.Cmd { return exec.Command(bin, "-f", torrc) }
	torChep          = torChepDanhBa
)

// Bảng số IP ra Tor khác nhau theo nước (đo thật · 02/01r7 · #180; 03.01a bỏ IN, AZ).
var torNutMacDinh = map[string]int{
	"US": 534, "DE": 222, "NL": 175, "SE": 46, "CH": 34, "PL": 29, "RO": 23,
	"FR": 21, "AT": 18, "NO": 18, "FI": 18, "DK": 16, "IS": 14, "CZ": 13,
	"UA": 13, "SG": 12, "IT": 12, "BG": 12, "ZA": 10, "GB": 10, "HK": 9,
	"HU": 9, "BA": 7, "ID": 7, "CA": 5, "MD": 5, "LT": 5, "MY": 4, "RS": 4,
	"AU": 3, "VN": 3, "HR": 3, "ES": 3, "JP": 3, "CL": 3, "NZ": 2, "CR": 2,
	"MX": 2, "PE": 2, "TW": 2, "VG": 2, "SI": 2, "TR": 1, "EE": 1, "AE": 1,
	"IL": 1, "KR": 1, "BE": 1, "SC": 1,
}

type torMucPhat struct {
	den time.Time
	lan int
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
	choSan      *torTienTrinh
	hoiCuoi     time.Time
	kheDung     map[int]bool
	phat        map[string]torMucPhat
	loiKhoiLien int
	nghiDen     time.Time
	dong        bool
	dangNong    bool
	loiNongCuoi time.Time
	nongCmd     *exec.Cmd
	tat         chan struct{}
	tatOnce     sync.Once
	donDone     chan struct{}
}

func torQuanLyMoi(bin, dir string, bat bool, toiDa int, log func(string, ...any)) *torQuanLy {
	if log == nil {
		log = func(string, ...any) {}
	}
	if toiDa <= 0 {
		toiDa = 12
	}
	q := &torQuanLy{
		bat:     bat,
		bin:     bin,
		dir:     dir,
		toiDa:   toiDa,
		log:     log,
		nuoc:    make(map[string]int, len(torNutMacDinh)),
		chay:    make(map[string]*torTienTrinh),
		kheDung: make(map[int]bool),
		phat:    make(map[string]torMucPhat),
		tat:     make(chan struct{}),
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
	if q.dir != "" {
		go q.donThuMucCu()
	}
	if q.bat {
		q.donDone = make(chan struct{})
		go q.vongDon(torChuKyDon)
	}
	return q
}

// donThuMucCu xoá 1 lần các thư mục kiểu cũ <dir>/tor/<2 chữ cái thường> có chứa tệp torrc. 03.01a
func (q *torQuanLy) donThuMucCu() {
	gocTor := filepath.Join(q.dir, "tor")
	ent, err := os.ReadDir(gocTor)
	if err != nil {
		return
	}
	for _, e := range ent {
		if !e.IsDir() {
			continue
		}
		ten := e.Name()
		if len(ten) != 2 || ten[0] < 'a' || ten[0] > 'z' || ten[1] < 'a' || ten[1] > 'z' {
			continue
		}
		duong := filepath.Join(gocTor, ten)
		fi, err := os.Stat(filepath.Join(duong, "torrc"))
		if err != nil || fi.IsDir() {
			continue
		}
		_ = os.RemoveAll(duong)
	}
}

func (q *torQuanLy) dangBat() bool {
	return q != nil && q.bat
}

func (q *torQuanLy) dangNghiLocked(now time.Time) bool {
	return !q.nghiDen.IsZero() && now.Before(q.nghiDen)
}

func (q *torQuanLy) dangNghi() bool {
	if !q.dangBat() {
		return false
	}
	q.mu.Lock()
	ok := q.dangNghiLocked(time.Now())
	q.mu.Unlock()
	return ok
}

func (q *torQuanLy) dangPhat(cc string) bool {
	if q == nil {
		return false
	}
	cc = strings.ToUpper(strings.TrimSpace(cc))
	q.mu.Lock()
	m, ok := q.phat[cc]
	q.mu.Unlock()
	return ok && time.Now().Before(m.den)
}

// coTrongBang cho biết nước cc có trong bảng nút Tor (bỏ qua trạng thái phạt và tạm nghỉ). 03.01a
func (q *torQuanLy) coTrongBang(cc string) bool {
	if !q.dangBat() {
		return false
	}
	cc = strings.ToUpper(strings.TrimSpace(cc))
	q.mu.Lock()
	n := q.nuoc[cc]
	q.mu.Unlock()
	return n >= 1
}

func (q *torQuanLy) bangNuoc() map[string]int {
	if !q.dangBat() {
		return nil
	}
	now := time.Now()
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.dangNghiLocked(now) {
		return nil
	}
	out := make(map[string]int, len(q.nuoc))
	for k, v := range q.nuoc {
		if v >= 1 {
			if m, ok := q.phat[k]; ok && now.Before(m.den) {
				continue
			}
			out[k] = v
		}
	}
	return out
}

func (q *torQuanLy) coNuoc(cc string) bool {
	if !q.dangBat() {
		return false
	}
	cc = strings.ToUpper(strings.TrimSpace(cc))
	now := time.Now()
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.dangNghiLocked(now) {
		return false
	}
	if q.nuoc[cc] < 1 {
		return false
	}
	if m, ok := q.phat[cc]; ok && now.Before(m.den) {
		return false
	}
	return true
}

func (q *torQuanLy) coChoSan() bool {
	if !q.dangBat() {
		return false
	}
	q.mu.Lock()
	p := q.choSan
	q.mu.Unlock()
	return p != nil && !p.daXong() && p.daSanSang()
}

func (q *torQuanLy) ghiKhoiDongOK() {
	q.mu.Lock()
	q.loiKhoiLien = 0
	q.nghiDen = time.Time{}
	q.mu.Unlock()
}

// ghiKhoiDongHong đếm lỗi khởi động 100% liên tiếp (gọi ngMangThuong ngoài mọi khoá). 03.01a
func (q *torQuanLy) ghiKhoiDongHong() {
	q.ghiKhoiDongHongVoi(ngMangThuong, torHanNghi)
}

func (q *torQuanLy) ghiKhoiDongHongVoi(mangThuong func() bool, hanNghi time.Duration) {
	if mangThuong == nil || !mangThuong() {
		return
	}
	now := time.Now()
	q.mu.Lock()
	q.loiKhoiLien++
	if q.loiKhoiLien >= 2 {
		q.nghiDen = now.Add(hanNghi)
		q.loiKhoiLien = 0
		q.log("tor: 2 lần liên tiếp khởi động không xong, tạm nghỉ %s", hanNghi)
	}
	q.mu.Unlock()
}

// ghiPhatNuoc phạt nước cc khi tiến trình Tor đã sẵn sàng nhưng không mở được vòng nào (gọi ngMangThuong ngoài mọi khoá). 03.01a
func (q *torQuanLy) ghiPhatNuoc(cc string) {
	if !ngMangThuong() {
		return
	}
	now := time.Now()
	q.mu.Lock()
	soIP := q.nuoc[cc]
	m := q.phat[cc]
	if soIP <= 5 {
		m.lan++
		sh := m.lan - 1
		if sh > 5 {
			sh = 5
		}
		dur := torPhatItGoc << uint(sh)
		if dur > torPhatItToiDa {
			dur = torPhatItToiDa
		}
		m.den = now.Add(dur)
	} else {
		m.lan = 1
		m.den = now.Add(torPhatNhieu)
	}
	q.phat[cc] = m
	q.mu.Unlock()
}

func (q *torQuanLy) xoaPhat(cc string) {
	q.mu.Lock()
	delete(q.phat, cc)
	q.mu.Unlock()
}

// canChoSan ghi mốc khách hỏi danh sách và mở ngầm 1 tiến trình chờ sẵn nếu chưa có. 03.01a
func (q *torQuanLy) canChoSan() {
	if !q.dangBat() {
		return
	}
	now := time.Now()
	q.mu.Lock()
	q.hoiCuoi = now
	if q.choSan != nil && q.choSan.daXong() {
		q.choSan = nil
	}
	if !q.dong && q.choSan == nil && !q.dangNghiLocked(now) {
		q.khoiDong("")
	}
	q.mu.Unlock()
}

func (q *torQuanLy) daDong() bool {
	q.mu.Lock()
	d := q.dong
	q.mu.Unlock()
	return d
}

func (q *torQuanLy) canBuChoSanLocked(now time.Time) bool {
	return q.bat && !q.dong && q.choSan == nil && !q.dangNghiLocked(now) &&
		!q.hoiCuoi.IsZero() && now.Sub(q.hoiCuoi) < torHanChoSan
}

func (q *torQuanLy) moChoSan() {
	if !q.dangBat() {
		return
	}
	now := time.Now()
	q.mu.Lock()
	if q.dong || q.dangNghiLocked(now) {
		q.mu.Unlock()
		return
	}
	if q.choSan != nil {
		if !q.choSan.daXong() {
			q.mu.Unlock()
			return
		}
		q.choSan = nil
	}
	q.khoiDong("")
	q.mu.Unlock()
}

func (q *torQuanLy) moChoSanNeuCan() {
	if !q.dangBat() {
		return
	}
	now := time.Now()
	q.mu.Lock()
	if q.choSan != nil && q.choSan.daXong() {
		q.choSan = nil
	}
	if q.canBuChoSanLocked(now) {
		q.khoiDong("")
	}
	q.mu.Unlock()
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

// torDemIPOnionoo đếm số IP khác nhau theo từng nước từ JSON Onionoo. 02/01r7 · #180 · 03.01a
func torDemIPOnionoo(s string) map[string]int {
	var res struct {
		Relays []struct {
			Country         string   `json:"country"`
			ORAddresses     []string `json:"or_addresses"`
			ExitAddresses   []string `json:"exit_addresses"`
			ConsensusWeight *int     `json:"consensus_weight"`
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
		if r.ConsensusWeight != nil && *r.ConsensusWeight < torTrongSoNho {
			continue
		}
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

func (q *torQuanLy) vongDon(chuKy time.Duration) {
	defer close(q.donDone)
	tk := time.NewTicker(chuKy)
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
	var choSanTat *torTienTrinh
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
	if q.choSan != nil && (q.hoiCuoi.IsZero() || now.Sub(q.hoiCuoi) >= torHanChoSan) {
		choSanTat = q.choSan
		q.choSan = nil
	}
	q.mu.Unlock()
	if choSanTat != nil {
		choSanTat.dungChuDong()
	}
	for _, p := range canTat {
		p.dungChuDong()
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
		ds := make([]*torTienTrinh, 0, len(q.chay)+1)
		for k, p := range q.chay {
			delete(q.chay, k)
			ds = append(ds, p)
		}
		if q.choSan != nil {
			ds = append(ds, q.choSan)
			q.choSan = nil
		}
		nong := q.nongCmd
		q.mu.Unlock()
		if nong != nil && nong.Process != nil {
			_ = nong.Process.Kill()
		}
		for _, p := range ds {
			p.dungChuDong()
		}
		if q.donDone != nil {
			<-q.donDone
		}
	})
}

// dungTatCa tắt mọi tiến trình Tor đang chạy (kể cả tiến trình chờ sẵn) nhưng không khoá các lần mở sau.
func (q *torQuanLy) dungTatCa() {
	if q == nil {
		return
	}
	q.mu.Lock()
	ds := make([]*torTienTrinh, 0, len(q.chay)+1)
	for k, p := range q.chay {
		delete(q.chay, k)
		ds = append(ds, p)
	}
	if q.choSan != nil {
		ds = append(ds, q.choSan)
		q.choSan = nil
	}
	nong := q.nongCmd
	q.mu.Unlock()
	if nong != nil && nong.Process != nil {
		_ = nong.Process.Kill()
	}
	for _, p := range ds {
		p.dungChuDong()
	}
}

// torTienTrinh đại diện cho 1 tiến trình tor.exe (có thể dùng lại và đổi nước qua cổng điều khiển). 03.01a
type torTienTrinh struct {
	ql            *torQuanLy
	socks         string
	dieuKhien     string
	dataDir       string
	khe           int
	cmd           *exec.Cmd
	hanKhoi       time.Duration
	sanSang       chan struct{}
	loiKhoi       error
	done          chan struct{}
	doneO         sync.Once
	waitDone      chan struct{}
	chuDongTat    atomic.Bool
	quaHanKhoi    atomic.Bool
	loiTruocStart atomic.Bool

	mu      sync.Mutex
	daGiet  bool
	cc      string
	nuocSan chan struct{}
	loiNuoc error
	soDung  int
	nhanTu  time.Time
	cacRa   map[*torLoiRa]struct{}
}

func (p *torTienTrinh) daXong() bool {
	select {
	case <-p.done:
		return true
	default:
		return false
	}
}

func (p *torTienTrinh) daBiGiet() bool {
	p.mu.Lock()
	g := p.daGiet
	p.mu.Unlock()
	return g
}

func (p *torTienTrinh) datLoiKhoi(err error) {
	p.mu.Lock()
	p.loiKhoi = err
	p.mu.Unlock()
}

func (p *torTienTrinh) layLoiKhoi() error {
	p.mu.Lock()
	err := p.loiKhoi
	p.mu.Unlock()
	return err
}

func (p *torTienTrinh) daSanSang() bool {
	select {
	case <-p.sanSang:
		return p.layLoiKhoi() == nil && !p.daXong()
	default:
		return false
	}
}

func (p *torTienTrinh) coLoiNuoc() bool {
	p.mu.Lock()
	err := p.loiNuoc
	p.mu.Unlock()
	return err != nil
}

func (q *torQuanLy) donChayChetLocked() {
	for k, p := range q.chay {
		if p.daXong() {
			delete(q.chay, k)
		}
	}
	if q.choSan != nil && q.choSan.daXong() {
		q.choSan = nil
	}
}

func (q *torQuanLy) timNhanLocked(canSanSang bool) (string, *torTienTrinh) {
	var chonCC string
	var chonP *torTienTrinh
	var lauNhat time.Time
	for k, p := range q.chay {
		if canSanSang && !p.daSanSang() {
			continue
		}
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
	return chonCC, chonP
}

func (q *torQuanLy) layTienTrinh(ctx context.Context, cc string) (*torTienTrinh, error) {
	return q.layTienTrinhLap(ctx, cc, false)
}

func (q *torQuanLy) layTienTrinhLap(ctx context.Context, cc string, daThuLai bool) (*torTienTrinh, error) {
	q.mu.Lock()
	if q.dong {
		q.mu.Unlock()
		return nil, loiMa("het_may", "Công cụ đang tắt.")
	}
	q.donChayChetLocked()

	// a) Đang có tiến trình sống gắn cc → dùng chung (chờ cả sanSang lẫn nuocSan).
	if p, ok := q.chay[cc]; ok {
		p.mu.Lock()
		p.soDung++
		p.nhanTu = time.Time{}
		ns := p.nuocSan
		p.mu.Unlock()
		q.mu.Unlock()
		if err := p.choSanSangVaNuoc(ctx, ns); err != nil {
			p.giamDung()
			if !daThuLai && ctx.Err() == nil && p.coLoiNuoc() && !p.quaHanKhoi.Load() && !p.loiTruocStart.Load() && !p.chuDongTat.Load() {
				return q.layTienTrinhLap(ctx, cc, true)
			}
			return nil, err
		}
		return p, nil
	}

	// b) Tiến trình chờ sẵn đã sẵn sàng.
	if q.choSan != nil && q.choSan.daSanSang() {
		var tatCu *torTienTrinh
		if len(q.chay) >= q.toiDa {
			oldCC, oldP := q.timNhanLocked(false)
			if oldP == nil {
				q.mu.Unlock()
				return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
			}
			delete(q.chay, oldCC)
			tatCu = oldP
		}
		p := q.choSan
		q.choSan = nil
		ns := make(chan struct{})
		p.mu.Lock()
		p.cc = cc
		p.soDung = 1
		p.nhanTu = time.Time{}
		p.nuocSan = ns
		p.loiNuoc = nil
		p.mu.Unlock()
		q.chay[cc] = p
		if q.canBuChoSanLocked(time.Now()) {
			q.khoiDong("")
		}
		q.mu.Unlock()
		if tatCu != nil {
			go tatCu.dungChuDong()
		}
		return q.hoanTatChuyenNuoc(ctx, p, cc, ns, false)
	}

	// c) Tiến trình đã sẵn sàng đang rảnh (soDung == 0) của nước khác, rảnh lâu nhất.
	if oldCC, p := q.timNhanLocked(true); p != nil {
		delete(q.chay, oldCC)
		ns := make(chan struct{})
		p.mu.Lock()
		p.cc = cc
		p.soDung = 1
		p.nhanTu = time.Time{}
		p.nuocSan = ns
		p.loiNuoc = nil
		p.mu.Unlock()
		q.chay[cc] = p
		q.mu.Unlock()
		return q.hoanTatChuyenNuoc(ctx, p, cc, ns, false)
	}

	// d) Tiến trình chờ sẵn đang khởi động (luôn nhanh hơn mở nguội).
	if q.choSan != nil {
		var tatCu *torTienTrinh
		if len(q.chay) >= q.toiDa {
			oldCC, oldP := q.timNhanLocked(false)
			if oldP == nil {
				q.mu.Unlock()
				return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
			}
			delete(q.chay, oldCC)
			tatCu = oldP
		}
		p := q.choSan
		q.choSan = nil
		ns := make(chan struct{})
		p.mu.Lock()
		p.cc = cc
		p.soDung = 1
		p.nhanTu = time.Time{}
		p.nuocSan = ns
		p.loiNuoc = nil
		p.mu.Unlock()
		q.chay[cc] = p
		buSau := q.canBuChoSanLocked(time.Now())
		q.mu.Unlock()
		if tatCu != nil {
			go tatCu.dungChuDong()
		}
		return q.hoanTatChuyenNuoc(ctx, p, cc, ns, buSau)
	}

	// e) Mở nguội mới (có gắn ExitNodes trong torrc).
	return q.moNguoiLocked(ctx, cc)
}

func (q *torQuanLy) hoanTatChuyenNuoc(ctx context.Context, p *torTienTrinh, cc string, ns chan struct{}, buSau bool) (*torTienTrinh, error) {
	err := p.choSanSang(ctx)
	if err == nil {
		cookiePath := filepath.Join(p.dataDir, "control_auth_cookie")
		lenh := fmt.Sprintf("SETCONF ExitNodes={%s} StrictNodes=1", strings.ToLower(cc))
		err = torDieuKhien(ctx, p.dieuKhien, cookiePath, lenh)
	}
	if err == nil && p.daXong() {
		err = loiMa("het_may", "Tiến trình Tor đã thoát.")
	}
	if err == nil {
		p.mu.Lock()
		p.loiNuoc = nil
		p.mu.Unlock()
		close(ns)
		if ctx.Err() != nil {
			p.giamDung()
			return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
		}
		if buSau {
			q.moChoSanNeuCan()
		}
		return p, nil
	}

	// Khách huỷ giữa chừng khi tiến trình vẫn đang sống → giao goroutine nền hoàn tất để giữ tiến trình.
	if ctx.Err() != nil {
		if !p.daXong() && !p.quaHanKhoi.Load() && !p.loiTruocStart.Load() && !p.chuDongTat.Load() && !q.daDong() {
			go q.hoanTatChuyenNuocNen(p, cc, ns, torHanKhoiLanDau, torHanDieuKhien)
			return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
		}
		p.mu.Lock()
		p.loiNuoc = err
		p.mu.Unlock()
		close(ns)
		q.mu.Lock()
		if q.chay[cc] == p {
			delete(q.chay, cc)
		}
		q.mu.Unlock()
		p.giamDung()
		p.dungChuDong()
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}

	p.mu.Lock()
	p.loiNuoc = err
	p.mu.Unlock()
	close(ns)

	q.mu.Lock()
	if q.chay[cc] == p {
		delete(q.chay, cc)
	}
	q.mu.Unlock()
	p.giamDung()

	// Tiến trình không khởi động xong trong hạn hoặc lỗi trước Start / đã chủ động tắt → báo het_may luôn, không mở nguội lại.
	if p.quaHanKhoi.Load() || p.loiTruocStart.Load() || p.chuDongTat.Load() {
		p.dung()
		var lm *LoiMa
		if errors.As(err, &lm) {
			return nil, err
		}
		return nil, loiMa("het_may", "Tor khởi động quá hạn.")
	}

	q.log("tor %s: chuyển nước lỗi (%v), mở nguội lại", cc, err)
	p.dung()
	return q.moNguoi(ctx, cc)
}

// hoanTatChuyenNuocNen làm nốt phần chờ sanSang + SETCONF khi khách huỷ ctx giữa chừng để tiến trình thành rảnh của nước cc.
func (q *torQuanLy) hoanTatChuyenNuocNen(p *torTienTrinh, cc string, ns chan struct{}, hanKhoi, hanDK time.Duration) {
	han := hanKhoi + 5*time.Second
	if hanKhoi <= 0 {
		han = 95 * time.Second
	}
	bgCtx, huy := context.WithTimeout(context.Background(), han)
	defer huy()
	xong := make(chan struct{})
	defer close(xong)
	go func() {
		select {
		case <-p.done:
			huy()
		case <-q.tat:
			huy()
		case <-xong:
		}
	}()

	err := p.choSanSangHan(bgCtx, hanKhoi)
	if err == nil {
		cookiePath := filepath.Join(p.dataDir, "control_auth_cookie")
		lenh := fmt.Sprintf("SETCONF ExitNodes={%s} StrictNodes=1", strings.ToLower(cc))
		err = torDieuKhienHan(bgCtx, p.dieuKhien, cookiePath, hanDK, lenh)
	}
	if err == nil && p.daXong() {
		err = loiMa("het_may", "Tiến trình Tor đã thoát.")
	}
	if err == nil {
		p.mu.Lock()
		p.loiNuoc = nil
		p.mu.Unlock()
		close(ns)
		p.giamDung()
		return
	}

	p.mu.Lock()
	p.loiNuoc = err
	p.mu.Unlock()
	close(ns)

	q.mu.Lock()
	if q.chay[cc] == p {
		delete(q.chay, cc)
	}
	q.mu.Unlock()
	p.giamDung()
	p.dung()
}

func (q *torQuanLy) moNguoi(ctx context.Context, cc string) (*torTienTrinh, error) {
	q.mu.Lock()
	if q.dong {
		q.mu.Unlock()
		return nil, loiMa("het_may", "Công cụ đang tắt.")
	}
	q.donChayChetLocked()
	if p, ok := q.chay[cc]; ok {
		p.mu.Lock()
		p.soDung++
		p.nhanTu = time.Time{}
		ns := p.nuocSan
		p.mu.Unlock()
		q.mu.Unlock()
		if err := p.choSanSangVaNuoc(ctx, ns); err != nil {
			p.giamDung()
			return nil, err
		}
		return p, nil
	}
	return q.moNguoiLocked(ctx, cc)
}

// moNguoiLocked khởi động tiến trình mới gắn sẵn nước cc; giải phóng q.mu trước khi trả về. 03.01a
func (q *torQuanLy) moNguoiLocked(ctx context.Context, cc string) (*torTienTrinh, error) {
	var tatCu *torTienTrinh
	if len(q.chay) >= q.toiDa {
		oldCC, oldP := q.timNhanLocked(false)
		if oldP == nil {
			q.mu.Unlock()
			return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
		}
		delete(q.chay, oldCC)
		tatCu = oldP
	}

	p := q.khoiDong(cc)
	q.mu.Unlock()
	if tatCu != nil {
		go tatCu.dungChuDong()
	}

	if err := p.choSanSang(ctx); err != nil {
		p.giamDung()
		return nil, err
	}
	return p, nil
}

func (p *torTienTrinh) choSanSang(ctx context.Context) error {
	return p.choSanSangHan(ctx, torHanKhoiLanDau)
}

func (p *torTienTrinh) choSanSangHan(ctx context.Context, hanKhoiLanDau time.Duration) error {
	var hanCh <-chan time.Time
	var tm *time.Timer
	if hanKhoiLanDau > 0 {
		tm = time.NewTimer(hanKhoiLanDau + 5*time.Second)
		defer tm.Stop()
		hanCh = tm.C
	}
	select {
	case <-p.sanSang:
		if err := p.layLoiKhoi(); err != nil {
			return err
		}
		if p.daXong() {
			return loiMa("het_may", "Tiến trình Tor đã thoát.")
		}
		return nil
	case <-p.done:
		if err := p.layLoiKhoi(); err != nil {
			return err
		}
		return loiMa("het_may", "Tiến trình Tor đã thoát.")
	case <-hanCh:
		p.quaHanKhoi.Store(true)
		return loiMa("het_may", "Tor khởi động quá hạn.")
	case <-ctx.Done():
		return loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}
}

func (p *torTienTrinh) choSanSangVaNuoc(ctx context.Context, ns chan struct{}) error {
	if err := p.choSanSang(ctx); err != nil {
		return err
	}
	if ns == nil {
		return nil
	}
	select {
	case <-ns:
		p.mu.Lock()
		err := p.loiNuoc
		p.mu.Unlock()
		if err != nil {
			return err
		}
		if p.daXong() {
			return loiMa("het_may", "Tiến trình Tor đã thoát.")
		}
		return nil
	case <-p.done:
		p.mu.Lock()
		err := p.loiNuoc
		p.mu.Unlock()
		if err != nil {
			return err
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
	p.mu.Lock()
	p.daGiet = true
	cmd := p.cmd
	p.mu.Unlock()
	if cmd != nil && cmd.Process != nil {
		_ = cmd.Process.Kill()
	}
	p.dongHet()
	if p.waitDone != nil {
		<-p.waitDone
	}
}

func (p *torTienTrinh) dungChuDong() {
	p.chuDongTat.Store(true)
	p.dung()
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

// torHaiCongTrong xin 2 cổng TCP nội bộ khác nhau cho SocksPort và ControlPort. 03.01a
func torHaiCongTrong() (int, int, error) {
	ln1, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return 0, 0, err
	}
	defer ln1.Close()
	ln2, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return 0, 0, err
	}
	defer ln2.Close()
	return ln1.Addr().(*net.TCPAddr).Port, ln2.Addr().(*net.TCPAddr).Port, nil
}

func torDocTraLoi(br *bufio.Reader) error {
	for {
		line, err := br.ReadString('\n')
		if err != nil {
			return err
		}
		line = strings.TrimRight(line, "\r\n")
		if len(line) < 3 {
			return errors.New("phản hồi cổng điều khiển Tor không hợp lệ")
		}
		ma := line[:3]
		if ma != "250" {
			return fmt.Errorf("cổng điều khiển Tor từ chối (%s)", ma)
		}
		if len(line) == 3 || line[3] == ' ' {
			return nil
		}
		if line[3] == '-' {
			continue
		}
		if line[3] == '+' {
			for {
				dl, err := br.ReadString('\n')
				if err != nil {
					return err
				}
				if strings.TrimRight(dl, "\r\n") == "." {
					break
				}
			}
			continue
		}
		return errors.New("định dạng phản hồi cổng điều khiển Tor lạ")
	}
}

// torDieuKhien nối cổng điều khiển Tor trên 127.0.0.1, xác thực bằng cookie 32 byte rồi gửi các lệnh (hạn chung 3 s). 03.01a
func torDieuKhien(ctx context.Context, addr, cookiePath string, lenh ...string) error {
	return torDieuKhienHan(ctx, addr, cookiePath, torHanDieuKhien, lenh...)
}

func torDieuKhienHan(ctx context.Context, addr, cookiePath string, han time.Duration, lenh ...string) error {
	cookie, err := os.ReadFile(cookiePath)
	if err != nil {
		return errors.New("không đọc được tệp xác thực cổng điều khiển Tor")
	}
	if len(cookie) != 32 {
		return errors.New("tệp xác thực cổng điều khiển Tor sai kích thước")
	}

	c, huy := context.WithTimeout(ctx, han)
	defer huy()

	d := net.Dialer{}
	conn, err := d.DialContext(c, "tcp", addr)
	if err != nil {
		return err
	}
	defer conn.Close()

	if dl, ok := c.Deadline(); ok {
		_ = conn.SetDeadline(dl)
	}
	xongDK := make(chan struct{})
	defer close(xongDK)
	go func() {
		select {
		case <-c.Done():
			_ = conn.SetDeadline(time.Now())
		case <-xongDK:
		}
	}()

	br := bufio.NewReader(conn)
	if _, err := fmt.Fprintf(conn, "AUTHENTICATE %s\r\n", hex.EncodeToString(cookie)); err != nil {
		return errors.New("không gửi được xác thực tới cổng điều khiển Tor")
	}
	if err := torDocTraLoi(br); err != nil {
		return errors.New("xác thực cổng điều khiển Tor thất bại")
	}
	for _, l := range lenh {
		if _, err := fmt.Fprintf(conn, "%s\r\n", l); err != nil {
			return err
		}
		if err := torDocTraLoi(br); err != nil {
			return err
		}
	}
	_, _ = io.WriteString(conn, "QUIT\r\n")
	return nil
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

func (q *torQuanLy) layKheLocked() int {
	for i := 0; ; i++ {
		if !q.kheDung[i] {
			q.kheDung[i] = true
			return i
		}
	}
}

type torKhoiConf struct {
	chep          func(string, string)
	hanKhoiDong   time.Duration
	hanKhoiLanDau time.Duration
	diaChiRa      func() string
	taoLenh       func(string, string) *exec.Cmd
	mangThuong    func() bool
	hanNghi       time.Duration
}

// khoiDong giành khe, tạo tiến trình và đăng ký vào q.chay / q.choSan (phải đang giữ q.mu);
// mọi bước đụng đĩa/mạng/Start chạy ngoài khoá trong goroutine khoiChay. 03.01a
func (q *torQuanLy) khoiDong(cc string) *torTienTrinh {
	khe := q.layKheLocked()
	var nuocSan chan struct{}
	if cc != "" {
		nuocSan = make(chan struct{})
		close(nuocSan)
	}
	p := &torTienTrinh{
		ql:       q,
		cc:       cc,
		khe:      khe,
		sanSang:  make(chan struct{}),
		nuocSan:  nuocSan,
		done:     make(chan struct{}),
		waitDone: make(chan struct{}),
		cacRa:    make(map[*torLoiRa]struct{}),
	}
	if cc == "" {
		q.choSan = p
	} else {
		p.soDung = 1
		q.chay[cc] = p
	}
	cfg := torKhoiConf{
		chep:          torChep,
		hanKhoiDong:   torHanKhoiDong,
		hanKhoiLanDau: torHanKhoiLanDau,
		diaChiRa:      torDiaChiRa,
		taoLenh:       torTaoLenh,
		mangThuong:    ngMangThuong,
		hanNghi:       torHanNghi,
	}
	go p.khoiChay(cc, cfg)
	return p
}

func (p *torTienTrinh) khoiChay(ccGoc string, cfg torKhoiConf) {
	q := p.ql
	ketThucTruocStart := func(err error) {
		p.loiTruocStart.Store(true)
		p.datLoiKhoi(err)

		q.mu.Lock()
		if q.choSan == p {
			q.choSan = nil
		}
		p.mu.Lock()
		curCC := p.cc
		p.mu.Unlock()
		if curCC != "" && q.chay[curCC] == p {
			delete(q.chay, curCC)
		}
		delete(q.kheDung, p.khe)
		q.mu.Unlock()

		close(p.sanSang)
		p.dongHet()
		close(p.waitDone)
	}

	if p.daBiGiet() {
		ketThucTruocStart(loiMa("het_may", "Tiến trình Tor đã tắt."))
		return
	}

	cong, congDK, err := torHaiCongTrong()
	if err != nil {
		ketThucTruocStart(loiMa("het_may", "Không mở được cổng nội bộ cho Tor."))
		return
	}

	gocTor := filepath.Join(q.dir, "tor")
	dataDir := filepath.Join(gocTor, fmt.Sprintf("_khe%d", p.khe))
	if err := os.MkdirAll(dataDir, 0755); err != nil {
		ketThucTruocStart(loiMa("het_may", "Không tạo được thư mục dữ liệu Tor."))
		return
	}

	// Chép danh bạ từ _mau nếu khe chưa có consensus hoặc tệp mẫu mới hơn tệp trong khe.
	mauDir := filepath.Join(gocTor, "_mau")
	if fiMau, errMau := os.Stat(filepath.Join(mauDir, "cached-microdesc-consensus")); errMau == nil && !fiMau.IsDir() && fiMau.Size() > 0 {
		fiKhe, errKhe := os.Stat(filepath.Join(dataDir, "cached-microdesc-consensus"))
		if errKhe != nil || fiMau.ModTime().After(fiKhe.ModTime()) {
			cfg.chep(mauDir, dataDir)
		}
	}

	p.hanKhoi = cfg.hanKhoiDong
	if fiKhe, errKhe := os.Stat(filepath.Join(dataDir, "cached-microdesc-consensus")); errKhe != nil || fiKhe.IsDir() || fiKhe.Size() == 0 {
		p.hanKhoi = cfg.hanKhoiLanDau
	}

	if p.daBiGiet() {
		ketThucTruocStart(loiMa("het_may", "Tiến trình Tor đã tắt."))
		return
	}

	var sb strings.Builder
	fmt.Fprintf(&sb, "SocksPort 127.0.0.1:%d IsolateSOCKSAuth KeepAliveIsolateSOCKSAuth\n", cong)
	fmt.Fprintf(&sb, "ControlPort 127.0.0.1:%d\n", congDK)
	sb.WriteString("CookieAuthentication 1\n")
	sb.WriteString("CircuitBuildTimeout 10\n")
	sb.WriteString("LearnCircuitBuildTimeout 0\n")
	fmt.Fprintf(&sb, "DataDirectory %s\n", torDinhDangDuongDan(dataDir))
	if g4 := torTimGeoIP(q.bin, "geoip"); g4 != "" {
		fmt.Fprintf(&sb, "GeoIPFile %s\n", torDinhDangDuongDan(g4))
	}
	if g6 := torTimGeoIP(q.bin, "geoip6"); g6 != "" {
		fmt.Fprintf(&sb, "GeoIPv6File %s\n", torDinhDangDuongDan(g6))
	}
	if cfg.diaChiRa != nil {
		if s := strings.TrimSpace(cfg.diaChiRa()); s != "" {
			if ip := net.ParseIP(s); ip != nil {
				fmt.Fprintf(&sb, "OutboundBindAddress %s\n", ip.String())
			}
		}
	}
	if ccGoc != "" {
		fmt.Fprintf(&sb, "ExitNodes {%s}\n", strings.ToLower(ccGoc))
		sb.WriteString("StrictNodes 1\n")
	}
	sb.WriteString("ClientOnly 1\n")
	sb.WriteString("AvoidDiskWrites 1\n")
	sb.WriteString("MaxCircuitDirtiness 86400\n")
	sb.WriteString("Log notice stdout\n")
	sb.WriteString("SafeLogging 1\n")

	torrc := filepath.Join(dataDir, "torrc")
	if err := os.WriteFile(torrc, []byte(sb.String()), 0600); err != nil {
		ketThucTruocStart(loiMa("het_may", "Không ghi được cấu hình Tor."))
		return
	}

	p.socks = fmt.Sprintf("127.0.0.1:%d", cong)
	p.dieuKhien = fmt.Sprintf("127.0.0.1:%d", congDK)
	p.dataDir = dataDir

	p.mu.Lock()
	if p.daGiet {
		p.mu.Unlock()
		ketThucTruocStart(loiMa("het_may", "Tiến trình Tor đã tắt."))
		return
	}
	cmd := cfg.taoLenh(q.bin, torrc)
	torDatThuocTinh(cmd)
	stdout, err := cmd.StdoutPipe()
	if err != nil {
		p.mu.Unlock()
		ketThucTruocStart(loiMa("het_may", "Không mở được đầu ra Tor."))
		return
	}
	cmd.Stderr = io.Discard
	if err := cmd.Start(); err != nil {
		p.mu.Unlock()
		q.log("tor: không chạy được tor.exe: %v", err)
		ketThucTruocStart(loiMa("het_may", "Không khởi động được Tor."))
		return
	}
	p.cmd = cmd
	p.mu.Unlock()

	torGanJob(cmd)

	sc := bufio.NewScanner(stdout)
	sc.Buffer(make([]byte, 0, 16384), 65536)
	daSan := false
	var tmKhoi *time.Timer
	if p.hanKhoi > 0 {
		tmKhoi = time.AfterFunc(p.hanKhoi, func() {
			if !p.chuDongTat.Load() {
				p.quaHanKhoi.Store(true)
			}
			if cmd.Process != nil {
				_ = cmd.Process.Kill()
			}
		})
	}
	for sc.Scan() {
		line := sc.Text()
		if !daSan && strings.Contains(line, "Bootstrapped 100%") {
			daSan = true
			if tmKhoi != nil {
				tmKhoi.Stop()
			}
			q.ghiKhoiDongOK()
			close(p.sanSang)
			go cfg.chep(dataDir, filepath.Join(gocTor, "_mau"))
		}
	}
	if tmKhoi != nil {
		tmKhoi.Stop()
	}
	errWait := cmd.Wait()
	chuDong := p.chuDongTat.Load()

	q.mu.Lock()
	if q.choSan == p {
		q.choSan = nil
	}
	p.mu.Lock()
	curCC := p.cc
	p.mu.Unlock()
	if curCC != "" && q.chay[curCC] == p {
		delete(q.chay, curCC)
	}
	delete(q.kheDung, p.khe)
	dong := q.dong
	q.mu.Unlock()

	if !daSan && !chuDong && !dong {
		q.ghiKhoiDongHongVoi(cfg.mangThuong, cfg.hanNghi)
	}
	if !daSan {
		if p.quaHanKhoi.Load() {
			p.datLoiKhoi(loiMa("het_may", "Tor khởi động quá hạn."))
		} else if errWait != nil {
			p.datLoiKhoi(loiMa("het_may", "Tor khởi động không thành công."))
		} else {
			p.datLoiKhoi(loiMa("het_may", "Tor thoát sớm."))
		}
		close(p.sanSang)
	}
	p.dongHet()
	close(p.waitDone)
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
	xongHand := make(chan struct{})
	var dongHand sync.Once
	dungHand := func() { dongHand.Do(func() { close(xongHand) }) }
	defer dungHand()
	go func() {
		select {
		case <-ctx.Done():
			_ = conn.SetDeadline(time.Now())
		case <-xongHand:
		}
	}()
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
	dungHand()
	if ctx.Err() != nil {
		_ = conn.Close()
		return nil, ctx.Err()
	}
	_ = conn.SetDeadline(time.Time{})
	return conn, nil
}

func torTraceQua(ctx context.Context, cl *http.Client) (ip, loc string, err error) {
	return torTraceQuaURL(ctx, cl, torTraceURL)
}

func torTraceQuaURL(ctx context.Context, cl *http.Client, traceURL string) (ip, loc string, err error) {
	if traceURL == "https://www.cloudflare.com/cdn-cgi/trace" {
		return traceVia(ctx, cl)
	}
	rq, err := http.NewRequestWithContext(ctx, "GET", traceURL, nil)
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
	cc = strings.ToUpper(strings.TrimSpace(cc))
	if !q.coNuoc(cc) {
		return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
	}
	p, err := q.layTienTrinh(ctx, cc)
	if err != nil {
		return nil, err
	}

	type kqVong struct {
		user    string
		ip      string
		ms      int
		biTranh bool
		err     error
	}

	// 03.01a: bỏ đo Mbps với Tor; cuốn chiếu tối đa torToiDaVong vòng trong hạn torHanMo tính từ lúc tiến trình sẵn sàng.
	moCtx, huyMo := context.WithTimeout(ctx, torHanMo)
	defer huyMo()

	traceURL := torTraceURL
	ch := make(chan kqVong, torToiDaVong)
	daMo := 0
	dangChay := 0

	moVong := func() {
		if daMo >= torToiDaVong {
			return
		}
		daMo++
		dangChay++
		user := torUserNgauNhien()
		go func(u string) {
			dialFn := func(dctx context.Context, host string, port uint16) (net.Conn, error) {
				return torDialSOCKS5(dctx, p.socks, u, "x", host, port)
			}
			cl := httpVia(dialFn)
			defer cl.CloseIdleConnections()

			ip, loc, err := torTraceQuaURL(moCtx, cl, traceURL)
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
			if _, _, err2 := torTraceQuaURL(moCtx, cl, traceURL); err2 == nil {
				ms = int(time.Since(t1).Milliseconds())
				if ms <= 0 {
					ms = 1
				}
			}
			ch <- kqVong{user: u, ip: ip, ms: ms}
		}(user)
	}

	for i := 0; i < torVongDau; i++ {
		moVong()
	}

	var nhip *time.Ticker
	var nhipCh <-chan time.Time
	if torNhipThem > 0 && daMo < torToiDaVong {
		nhip = time.NewTicker(torNhipThem)
		defer nhip.Stop()
		nhipCh = nhip.C
	}

	var tot *kqVong
	var choThem *time.Timer
	var choThemCh <-chan time.Time
	biTranh := false
	var loiCuoi error

	totHon := func(a, b kqVong) bool {
		if a.ms <= 0 {
			return false
		}
		if b.ms <= 0 {
			return true
		}
		return a.ms < b.ms
	}

vongThu:
	for dangChay > 0 {
		select {
		case <-moCtx.Done():
			break vongThu
		case <-choThemCh:
			break vongThu
		case <-nhipCh:
			if tot == nil && daMo < torToiDaVong {
				for i := 0; i < torVongThem && daMo < torToiDaVong; i++ {
					moVong()
				}
				if daMo >= torToiDaVong && nhip != nil {
					nhip.Stop()
					nhipCh = nil
				}
			}
		case r := <-ch:
			dangChay--
			if r.err != nil {
				loiCuoi = r.err
				if tot == nil && daMo < torToiDaVong {
					moVong()
				}
				continue
			}
			if r.biTranh {
				biTranh = true
				if tot == nil && daMo < torToiDaVong {
					moVong()
				}
				continue
			}
			if tot == nil {
				cp := r
				tot = &cp
				if nhip != nil {
					nhip.Stop()
					nhipCh = nil
				}
				if dangChay > 0 && torChoVongThem > 0 {
					choThem = time.NewTimer(torChoVongThem)
					choThemCh = choThem.C
				} else {
					break vongThu
				}
			} else if totHon(r, *tot) {
				cp := r
				tot = &cp
			}
		}
	}

	if choThem != nil {
		choThem.Stop()
	}
	huyMo()

	if tot != nil {
		q.xoaPhat(cc)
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
				Mbps: 0,
				Tu:   time.Now(),
			},
		}
		p.dangKy(lr)
		go lr.vongCapNhatIP(torChuKyKiemIP, traceURL)
		return lr, nil
	}

	p.giamDung()
	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}
	if biTranh {
		return nil, loiMa("het_ip_moi", "Nước này chưa có IP khác, máy đang giữ IP hiện tại.")
	}
	q.ghiPhatNuoc(cc)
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
func (l *torLoiRa) vongCapNhatIP(chuKy time.Duration, traceURL string) {
	tk := time.NewTicker(chuKy)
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
			ip, _, err := torTraceQuaURL(c, cl, traceURL)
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

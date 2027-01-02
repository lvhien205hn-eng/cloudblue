// danhsach.go — tải, gộp, lưu và làm mới danh sách máy VPN Gate.
// 02/01r5 · #173
package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math/rand"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	vgGioiHanTai   = 6 << 20 // 6 MB mỗi trang
	vgHanTaiTrang  = 25 * time.Second
	vgChoHTTPS     = 4 * time.Second
	vgHanCuDS      = 20 * time.Minute
	vgHanGiuMay    = 24 * time.Hour
	vgUrlChinhS    = "https://www.vpngate.net/api/iphone/"
	vgUrlChinhH    = "http://www.vpngate.net/api/iphone/"
	vgUrlGuongList = "https://www.vpngate.net/en/sites.aspx"
)

var vgReGuong = regexp.MustCompile(`http://(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)/`)

// vgMuc = 1 máy VPN Gate trong danh sách (lưu vào vpngate.json + giữ trạng thái phạt trong RAM).
type vgMuc struct {
	Ten       string  `json:"ten"`
	IP        string  `json:"ip"`
	CC        string  `json:"cc"`
	CCThat    string  `json:"cc_that,omitempty"`
	IPRa      string  `json:"ip_ra,omitempty"`
	Nuoc      string  `json:"nuoc,omitempty"`
	Diem      int64   `json:"diem,omitempty"`
	Ping      int     `json:"ping,omitempty"`
	Mbps      float64 `json:"mbps,omitempty"`
	Phien     int     `json:"phien,omitempty"`
	B64       string  `json:"b64"`
	ThayLuc   int64   `json:"thay"`
	ThanhCong int64   `json:"ok_luc,omitempty"`
	MsThat    int     `json:"ms_that,omitempty"`
	MbpsThat  float64 `json:"mbps_that,omitempty"`
	DoMbpsLuc int64   `json:"do_mbps_luc,omitempty"`

	conf    *OvConf
	phatDen time.Time
	loiLien int
	tungLoi bool
}

func (m *vgMuc) nuocHieuLuc() string {
	if m.CCThat != "" {
		return m.CCThat
	}
	return m.CC
}

type vgTepLuu struct {
	CapNhat int64    `json:"t"`
	May     []*vgMuc `json:"may"`
}

type vgDanhSach struct {
	mu         sync.Mutex
	dir        string
	may        map[string]*vgMuc
	capNhat    time.Time
	loiGanNhat error
	dangTai    bool
	choTai     chan struct{}
	log        func(string, ...any)
	rng        *rand.Rand

	luuMu   sync.Mutex // mỗi lúc chỉ 1 lượt ghi tệp (bản cũ không đè bản mới)
	luuDong bool       // đã tắt → thôi ghi
}

// dongLuu chờ lượt ghi tệp đang chạy xong rồi cấm ghi tiếp.
func (d *vgDanhSach) dongLuu() {
	d.luuMu.Lock()
	d.luuDong = true
	d.luuMu.Unlock()
}

func vgDanhSachMoi(dir string, log func(string, ...any)) *vgDanhSach {
	if log == nil {
		log = func(string, ...any) {}
	}
	ds := &vgDanhSach{
		dir: dir,
		may: make(map[string]*vgMuc),
		log: log,
		rng: rand.New(rand.NewSource(time.Now().UnixNano())),
	}
	ds.docTep()
	return ds
}

func vgHttpClient(han time.Duration) *http.Client {
	return &http.Client{
		Timeout: han,
		Transport: &http.Transport{
			DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
				return goiNgoai(ctx, network, addr)
			},
			TLSHandshakeTimeout: 12 * time.Second,
			DisableKeepAlives:   true,
		},
	}
}

func vgTaiChuoi(ctx context.Context, cl *http.Client, u string, gioiHan int64) (string, error) {
	c, cancel := context.WithTimeout(ctx, vgHanTaiTrang)
	defer cancel()
	rq, err := http.NewRequestWithContext(c, "GET", u, nil)
	if err != nil {
		return "", err
	}
	rq.Header.Set("User-Agent", "cbvpn/"+VER)
	r, err := cl.Do(rq)
	if err != nil {
		return "", err
	}
	defer r.Body.Close()
	if r.StatusCode < 200 || r.StatusCode >= 300 {
		return "", fmt.Errorf("HTTP %d", r.StatusCode)
	}
	b, err := io.ReadAll(io.LimitReader(r.Body, gioiHan))
	if err != nil {
		return "", err
	}
	return string(b), nil
}

// vgTimGuong lọc các gương dạng http://<ipv4>:<cổng>/ từ trang sites.aspx.
func vgTimGuong(html string) []string {
	matches := vgReGuong.FindAllStringSubmatch(html, -1)
	seen := make(map[string]bool)
	var out []string
	for _, m := range matches {
		if len(m) < 3 {
			continue
		}
		ip := net.ParseIP(m[1])
		if ip == nil || ip.To4() == nil {
			continue
		}
		p, err := strconv.Atoi(m[2])
		if err != nil || p < 1 || p > 65535 {
			continue
		}
		u := fmt.Sprintf("http://%s:%d/api/iphone/", ip.To4().String(), p)
		if !seen[u] {
			seen[u] = true
			out = append(out, u)
		}
	}
	return out
}

// vgTaiNguon tải trang chính + 2 gương ngẫu nhiên rồi gộp theo IP.
var vgTaiNguon = vgTaiNguonThat

// Trang nào về trước thì đưa ngay cho nhan (khách khỏi chờ trang chậm nhất); kết quả trả về là tất cả gộp lại.
func vgTaiNguonThat(ctx context.Context, rng *rand.Rand, nhan func([]*vgMay)) ([]*vgMay, error) {
	cl := vgHttpClient(vgHanTaiTrang)
	defer cl.CloseIdleConnections()

	type kq struct {
		ds  []*vgMay
		err error
	}

	// Chạy song song: tải trang chính (https -> http) và tìm gương + tải 2 gương.
	chChinh := make(chan kq, 1)
	go func() {
		ch := make(chan kq, 2)
		tai := func(u string) {
			s, err := vgTaiChuoi(ctx, cl, u, vgGioiHanTai)
			if err != nil {
				ch <- kq{err: err}
				return
			}
			ch <- kq{ds: docCSV(s)}
		}
		go tai(vgUrlChinhS)
		con, daHTTP := 1, false
		hen := time.NewTimer(vgChoHTTPS) // https chậm quá thì hỏi thêm http, trang nào có trước dùng trang đó
		defer hen.Stop()
		var cuoi kq
		for con > 0 {
			select {
			case r := <-ch:
				con--
				if len(r.ds) > 0 {
					chChinh <- r
					return
				}
				cuoi = r
				if !daHTTP {
					daHTTP = true
					con++
					go tai(vgUrlChinhH)
				}
			case <-hen.C:
				if !daHTTP {
					daHTTP = true
					con++
					go tai(vgUrlChinhH)
				}
			}
		}
		chChinh <- cuoi
	}()

	chGuong := make(chan []*vgMay, 1)
	go func() {
		html, err := vgTaiChuoi(ctx, cl, vgUrlGuongList, vgGioiHanTai)
		if err != nil {
			chGuong <- nil
			return
		}
		gs := vgTimGuong(html)
		if len(gs) == 0 {
			chGuong <- nil
			return
		}
		// Xáo ngẫu nhiên chọn tối đa 2 gương.
		r := rand.New(rand.NewSource(time.Now().UnixNano()))
		r.Shuffle(len(gs), func(i, j int) { gs[i], gs[j] = gs[j], gs[i] })
		if len(gs) > 2 {
			gs = gs[:2]
		}
		var wg sync.WaitGroup
		var mu sync.Mutex
		var gop []*vgMay
		for _, u := range gs {
			u := u
			wg.Add(1)
			go func() {
				defer wg.Done()
				s, err := vgTaiChuoi(ctx, cl, u, vgGioiHanTai)
				if err != nil {
					return
				}
				d := docCSV(s)
				if len(d) > 0 {
					mu.Lock()
					gop = append(gop, d...)
					mu.Unlock()
				}
			}()
		}
		wg.Wait()
		chGuong <- gop
	}()

	var all []*vgMay
	var loiChinh error
	them := func(ds []*vgMay) {
		if len(ds) > 0 {
			all = append(all, ds...)
			if nhan != nil {
				nhan(ds)
			}
		}
	}
	for i := 0; i < 2; i++ {
		select {
		case r := <-chChinh:
			loiChinh = r.err
			them(r.ds)
		case g := <-chGuong:
			them(g)
		}
	}
	if len(all) == 0 {
		if loiChinh != nil {
			return nil, loiChinh
		}
		return nil, errors.New("không tải được danh sách VPN Gate")
	}
	return all, nil
}

// gopDanhSach gộp máy mới vào bản đồ hiện có, giữ máy trong 24 giờ.
func (d *vgDanhSach) gopDanhSach(moi []*vgMay, luc time.Time) int {
	now := luc.Unix()
	han := luc.Add(-vgHanGiuMay).Unix()
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, m := range moi {
		if m == nil || m.IP == "" || m.Conf == nil {
			continue
		}
		if cu, ok := d.may[m.IP]; ok {
			cu.Ten = m.Ten
			cu.CC = m.CC
			cu.Nuoc = m.Nuoc
			cu.Diem = m.Diem
			cu.Ping = m.Ping
			cu.Mbps = m.Mbps
			cu.Phien = m.Phien
			if m.B64 != "" {
				cu.B64 = m.B64
			}
			cu.conf = m.Conf
			cu.ThayLuc = now
		} else {
			d.may[m.IP] = &vgMuc{
				Ten:     m.Ten,
				IP:      m.IP,
				CC:      m.CC,
				Nuoc:    m.Nuoc,
				Diem:    m.Diem,
				Ping:    m.Ping,
				Mbps:    m.Mbps,
				Phien:   m.Phien,
				B64:     m.B64,
				ThayLuc: now,
				conf:    m.Conf,
			}
		}
	}
	for ip, m := range d.may {
		if m.ThayLuc < han {
			delete(d.may, ip)
		}
	}
	d.capNhat = luc
	d.loiGanNhat = nil
	return len(d.may)
}

// LamMoi tải lại danh sách nếu cũ quá 20 phút (hoặc ep=true); gom nhiều lời gọi cùng lúc thành 1 lượt.
func (d *vgDanhSach) lamMoi(ctx context.Context, ep bool) {
	d.mu.Lock()
	if !ep && len(d.may) > 0 && time.Since(d.capNhat) < vgHanCuDS {
		d.mu.Unlock()
		return
	}
	if d.dangTai {
		ch := d.choTai
		d.mu.Unlock()
		select {
		case <-ch:
		case <-ctx.Done():
		}
		return
	}
	d.dangTai = true
	ch := make(chan struct{})
	d.choTai = ch
	d.mu.Unlock()

	defer func() {
		d.mu.Lock()
		d.dangTai = false
		close(ch)
		d.mu.Unlock()
	}()

	moi, err := vgTaiNguon(ctx, d.rng, func(phan []*vgMay) { d.gopDanhSach(phan, time.Now()) })
	if err != nil {
		d.mu.Lock()
		d.loiGanNhat = err
		d.mu.Unlock()
		d.log("vpngate: lỗi tải danh sách: %v", err)
		return
	}
	n := d.gopDanhSach(moi, time.Now())
	d.log("vpngate: cập nhật %d máy", n)
	if err := d.luuTep(); err != nil {
		d.log("vpngate: lỗi lưu tệp: %v", err)
	}
}

// choCo tải danh sách nếu chưa có; có phần đầu tiên là trả về ngay (phần còn lại tải tiếp phía sau).
func (d *vgDanhSach) choCo(ctx context.Context) {
	coMay := func() bool {
		d.mu.Lock()
		defer d.mu.Unlock()
		return len(d.may) > 0
	}
	if coMay() {
		return
	}
	xong := make(chan struct{})
	go func() {
		defer close(xong)
		c, huy := context.WithTimeout(context.Background(), vgHanTaiTrang)
		defer huy()
		d.lamMoi(c, false)
	}()
	tk := time.NewTicker(40 * time.Millisecond)
	defer tk.Stop()
	for {
		select {
		case <-xong:
			return
		case <-ctx.Done():
			return
		case <-tk.C:
			if coMay() {
				return
			}
		}
	}
}

func (d *vgDanhSach) duongDan() string {
	if d.dir == "" {
		return ""
	}
	return filepath.Join(d.dir, "vpngate.json")
}

func (d *vgDanhSach) docTep() {
	p := d.duongDan()
	if p == "" {
		return
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return
	}
	var t vgTepLuu
	if err := json.Unmarshal(b, &t); err != nil {
		d.log("vpngate: tệp danh sách hỏng, bỏ qua")
		return
	}
	han := time.Now().Add(-vgHanGiuMay).Unix()
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, m := range t.May {
		if m == nil || net.ParseIP(m.IP) == nil || len(m.CC) != 2 || m.B64 == "" {
			continue
		}
		if m.ThayLuc < han {
			continue
		}
		raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(m.B64))
		if err != nil {
			continue
		}
		c, err := parseOvpn(string(raw))
		if err != nil {
			continue
		}
		c.Host = m.IP // không tin địa chỉ lạ trong tệp
		m.CC = strings.ToUpper(m.CC)
		if m.CCThat != "" {
			m.CCThat = strings.ToUpper(m.CCThat)
		}
		m.conf = c
		d.may[m.IP] = m
	}
	if len(d.may) > 0 && t.CapNhat > 0 {
		d.capNhat = time.Unix(t.CapNhat, 0)
	}
}

// luuTep ghi tệp tạm rồi đổi tên sang <dir>/vpngate.json.
func (d *vgDanhSach) luuTep() error {
	p := d.duongDan()
	if p == "" {
		return nil
	}
	d.luuMu.Lock()
	defer d.luuMu.Unlock()
	if d.luuDong {
		return nil
	}
	if err := os.MkdirAll(d.dir, 0755); err != nil {
		return err
	}
	d.mu.Lock()
	t := vgTepLuu{
		CapNhat: d.capNhat.Unix(),
		May:     make([]*vgMuc, 0, len(d.may)),
	}
	for _, m := range d.may {
		cp := *m
		cp.conf = nil
		t.May = append(t.May, &cp)
	}
	d.mu.Unlock()

	b, err := json.Marshal(t)
	if err != nil {
		return err
	}
	tmp := fmt.Sprintf("%s.tmp.%d", p, time.Now().UnixNano())
	if err := os.WriteFile(tmp, b, 0600); err != nil {
		return err
	}
	if err := os.Rename(tmp, p); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	return nil
}

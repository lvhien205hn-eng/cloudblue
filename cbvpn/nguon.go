// nguon.go — chọn ứng viên, đua mở đường VPN Gate, đo tốc độ, kiểm ngầm, dự phòng Tor và canh sống đường VPN.
// 02/01r5 · #173
package main

import (
	"bytes"
	"context"
	"errors"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"net/http"
	"net/netip"
	"net/url"
	"sort"
	"strings"
	"sync"
	"time"
)

const (
	ngToiDaDua       = 4
	ngToiDaThuVPN    = 14
	ngPhatAuth       = 10 * time.Minute
	ngPhatLoiGoc     = 30 * time.Minute
	ngPhatLoiToiDa   = 6 * time.Hour
	ngTranMbps       = 50.0
	ngSoQuaGioThu    = 2
	ngSoHongCanhTat  = 2
	ngByteDoVPN      = 384 * 1024
	ngByteToiThieuDo = 32 * 1024
	ngToiDaKiemNgam  = 24
	ngSongKiemNgam   = 2
	ngToiDaKiemRanh  = 8
	ngSongKiemRanh   = 1
	ngNguongItMay    = 6
	ngHanRbx         = 72 * time.Hour
	ngHanKiemRanhCu  = 12 * time.Hour
	ngByteDocRbx     = 256 * 1024
)

var (
	ngTachDua        = 1200 * time.Millisecond
	ngChuKyCanhSong  = 45 * time.Second
	ngHanThuSong     = 4 * time.Second
	ngChoThuLaiSong  = 1 * time.Second
	ngChuKyXemIm     = 1 * time.Second  // nhịp xem đường có đang « gửi mà không ai trả lời » không
	ngHanIm          = 5 * time.Second  // im chừng này là thử ngay, không đợi hết chu kỳ
	ngGianThuIm      = 10 * time.Second // hai lần thử vì im cách nhau ít nhất chừng này
	ngChoMangThuong  = 5 * time.Second  // mạng của chính máy chủ đang rớt → chờ rồi thử lại, giữ nguyên đường ra
	ngMbpsChap       = 1.2
	ngMbpsTamDuoc    = 1.0 // 03.01a: dự phòng VPN đạt ngưỡng này thì giữ luôn, không thay bằng Tor
	ngMbpsRatCham    = 0.1 // hết giờ đo mà chưa tải nổi 32 KB (khác với 0 = trang đo không trả lời đúng, chưa rõ nhanh chậm)
	ngChoDuPhong     = 3 * time.Second
	ngHanTorDuPhong  = 20 * time.Second
	ngHanNoiMay      = 8 * time.Second         // 03/01r1: hạn riêng bắt tay 1 máy VPN
	ngHanHoiIP       = 6 * time.Second         // 03/01r1: hạn riêng hỏi IP ra qua đường vừa nối
	ngTreTorDua      = 2500 * time.Millisecond // 03.01a: quá mốc này chưa có VPN đạt thì mở Tor song song
	ngTreTorDuaNhieu = 8 * time.Second         // nước nhiều máy VPN (>= ngNguongItMay) thì lùi mốc mở Tor song song
	ngHanNghiChet    = 5 * time.Second         // 03/01r1: máy VPN chạy chừng này chưa xong mà cuộc đua dừng → phạt
	ngTreNghiNgo     = 3 * time.Second         // máy VPN chạy quá mốc này coi là nghi chết, không tính vào giới hạn ngToiDaDua
	ngToiDaDuaTong   = 8                       // tổng số máy VPN chạy song song tối đa (kể cả máy nghi chết)
	ngHanDoMbps      = 2500 * time.Millisecond
	ngHanDoCu        = 6 * time.Hour
	ngHanHoiNuoc     = 10 * time.Minute
	ngGianKiemNgam   = 15 * time.Minute
	ngGianKiemRanh   = 15 * time.Minute // 02/01r7 · #180: chu kỳ nhịp rảnh khi Luon=true
	ngHanKiemMay     = 20 * time.Second
	ngHanThuRbx      = 8 * time.Second
	ngSpeedURL       = "https://speed.cloudflare.com/__down"
	ngRbxURL         = "https://www.roblox.com/login" // 02/01r7 · #180: biến để bài kiểm thay
	// ngRbxMacDinh: kết quả đo sẵn hôm nay khi chưa có số đo thật của nước đó (02/01r7 · #180).
	ngRbxMacDinh = map[string]int{
		"AT": 1, "AU": 1, "BA": 1, "BG": 1, "CA": 1, "CH": 1, "CL": 1, "CR": 1,
		"CZ": 1, "DE": 1, "DK": 1, "ES": 1, "FI": 1, "FR": 1, "GB": 1, "HK": 1,
		"HR": 1, "HU": 1, "ID": 1, "IS": 1, "IT": 1, "JP": 1, "KR": 1, "LT": 1,
		"MD": 1, "MX": 1, "MY": 1, "NL": 1, "NO": 1, "NZ": 1, "PE": 1, "PL": 1,
		"RO": 1, "RS": 1, "SE": 1, "SG": 1, "TH": 1, "TW": 1, "UA": 1, "US": 1,
		"VG": 1, "ZA": 1, "IN": 1, "UZ": 1, "GD": 1, "RU": 1,
		"VN": -1,
	}
	ngTorGanRbx = []string{"SG", "HK", "TW", "JP", "ID", "MY"}
	ngTorPhuRbx = []string{"US", "DE", "NL"}
	// ngMangThuong: mạng thường của máy này có đang chạy không (để không đổ oan cho đường VPN); test có thể thay.
	ngMangThuong = func() bool {
		c, huy := context.WithTimeout(context.Background(), 3*time.Second)
		defer huy()
		for _, dc := range []string{"1.1.1.1", "8.8.8.8"} {
			if conn, err := noiThang(c, dc, 443); err == nil {
				_ = conn.Close()
				return true
			}
		}
		return false
	}
	// vgMo mở 1 máy VPN Gate và kiểm tra IP/nước/trễ/tốc độ; test có thể thay biến này.
	vgMo = vgMoThat
	// 03/01r1: móc gọi Tor để bài kiểm thay được mà không cần chạy tiến trình Tor thật.
	torCoNuoc = func(q *torQuanLy, cc string) bool { return q.coNuoc(cc) }
	torMo     = func(q *torQuanLy, ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
		return q.mo(ctx, cc, tranh)
	}
)

// NguonConf = cấu hình cho nguồn đường ra (VPN Gate + Tor).
type NguonConf struct {
	Dir, Tor       string
	VPNGate, TorOn bool
	ToiDaTor       int
	Luon           bool // 02/01r7 · #180: bật nhịp kiểm ngầm lúc rảnh
}

type rbxTorKQ struct {
	ok  bool
	luc time.Time
}

type nguonThat struct {
	conf NguonConf
	log  func(string, ...any)
	ds   *vgDanhSach
	tor  *torQuanLy

	bgCtx    context.Context
	bgCancel context.CancelFunc
	bgWg     sync.WaitGroup

	mu             sync.Mutex
	dong           bool
	rng            *rand.Rand
	hoiNuocCuoi    time.Time
	dangKiem       bool
	kiemTuDongCuoi time.Time
	rbxTor         map[string]rbxTorKQ
}

var _ Nguon = (*nguonThat)(nil)

func nguonMoi(c NguonConf, log func(string, ...any)) *nguonThat {
	if log == nil {
		log = func(string, ...any) {}
	}
	bgCtx, bgCancel := context.WithCancel(context.Background())
	n := &nguonThat{
		conf:     c,
		log:      log,
		bgCtx:    bgCtx,
		bgCancel: bgCancel,
		rng:      rand.New(rand.NewSource(time.Now().UnixNano())),
		rbxTor:   make(map[string]rbxTorKQ),
	}
	if c.VPNGate {
		n.ds = vgDanhSachMoi(c.Dir, log)
	}
	n.tor = torQuanLyMoi(c.Tor, c.Dir, c.TorOn, c.ToiDaTor, log)
	if n.tor != nil && n.tor.dangBat() {
		n.chayNgam(n.tor.lamNong)
	}
	if c.Luon && n.ds != nil {
		n.chayNgam(n.vongKiemRanh)
	}
	return n
}

func (n *nguonThat) chayNgam(fn func(context.Context)) {
	n.mu.Lock()
	if n.dong {
		n.mu.Unlock()
		return
	}
	n.bgWg.Add(1)
	n.mu.Unlock()
	go func() {
		defer n.bgWg.Done()
		fn(n.bgCtx)
	}()
}

func (n *nguonThat) LamMoi(ctx context.Context, ep bool) {
	if n.ds != nil {
		n.ds.lamMoi(ctx, ep)
	}
	if n.tor != nil && n.tor.dangBat() {
		// Bảng IP Tor tải ngầm với hạn giờ riêng: ctx của lượt này bị huỷ ngay khi hàm trả về. Không theo ep —
		// máy chủ của Tor chỉ cần hỏi lại sau mỗi torChuKyCapNhat (12 giờ), dù lõi làm mới VPN Gate dày hơn.
		n.chayNgam(func(nen context.Context) {
			c, huy := context.WithTimeout(nen, torHanTaiNut)
			defer huy()
			n.tor.lamMoiNut(c, false)
		})
		n.chayNgam(n.tor.lamNong)
	}
}

// ngTenMienRbxHopLe kiểm tra tên miền cuối cùng sau chuyển hướng vẫn thuộc roblox.com (hoặc đúng máy chủ kiểm thử khi bài kiểm đổi ngRbxURL). 02/01r7 · #180
func ngTenMienRbxHopLe(goc, cuoi *url.URL) bool {
	if cuoi == nil {
		return false
	}
	hCuoi := strings.TrimSuffix(strings.ToLower(strings.TrimSpace(cuoi.Hostname())), ".")
	if hCuoi == "" {
		return false
	}
	if hCuoi == "roblox.com" || strings.HasSuffix(hCuoi, ".roblox.com") {
		return true
	}
	if goc != nil {
		hGoc := strings.TrimSuffix(strings.ToLower(strings.TrimSpace(goc.Hostname())), ".")
		if hGoc != "" && hGoc != "roblox.com" && !strings.HasSuffix(hGoc, ".roblox.com") {
			return strings.EqualFold(cuoi.Host, goc.Host)
		}
	}
	return false
}

// thuRoblox kiểm tra đường ra qua cl có mở được trang đăng nhập web Roblox hay không (chỉ GET, không đăng nhập). 02/01r7 · #180
func thuRoblox(ctx context.Context, cl *http.Client) bool {
	if cl == nil || ngRbxURL == "" {
		return false
	}
	origURL, err := url.Parse(ngRbxURL)
	if err != nil {
		return false
	}
	c, cancel := context.WithTimeout(ctx, ngHanThuRbx)
	defer cancel()
	rq, err := http.NewRequestWithContext(c, "GET", ngRbxURL, nil)
	if err != nil {
		return false
	}
	rq.Header.Set("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
	rq.Header.Set("Accept-Language", "en-US,en;q=0.9")
	r, err := cl.Do(rq)
	if err != nil {
		return false
	}
	defer r.Body.Close()
	if r.StatusCode != http.StatusOK {
		return false
	}
	if r.Request == nil || !ngTenMienRbxHopLe(origURL, r.Request.URL) {
		return false
	}
	b, err := io.ReadAll(io.LimitReader(r.Body, ngByteDocRbx))
	if err != nil {
		return false
	}
	return bytes.Contains(bytes.ToLower(b), []byte("roblox"))
}

// ThuTu: xem Nguon.ThuTu (kieu.go). 02/01r7 · #180
func (n *nguonThat) ThuTu(ma, boNuoc string) []string {
	ma = strings.ToUpper(strings.TrimSpace(ma))
	boNuoc = strings.ToUpper(strings.TrimSpace(boNuoc))
	ds, rbx1Tin := n.dsNuoc(false)
	if len(ds) == 0 {
		return nil
	}

	switch ma {
	case ccRoblox:
		type ungVienNhanh struct {
			cc   string
			diem float64
		}
		var nhanh []ungVienNhanh
		torMap := make(map[string]NuocTT)

		n.mu.Lock()
		for _, x := range ds {
			if x.CC == "VN" || x.Rbx == -1 || (boNuoc != "" && x.CC == boNuoc) {
				continue
			}
			if x.Loai == "nhanh" {
				soRbx1 := rbx1Tin[x.CC]
				ms := x.Ms
				if ms <= 0 {
					ms = 150
				}
				base := 0.5 + 0.3*float64(x.VPN)
				if soRbx1 > 0 {
					base = 1.0 + float64(soRbx1)*3.0 + 0.5*float64(x.VPN)
				}
				diem := base * 100.0 / float64(ms+40)
				// Lắc nhẹ để không dồn toàn bộ khách vào cùng 1 nước.
				diem *= 0.75 + 0.5*n.rng.Float64()
				nhanh = append(nhanh, ungVienNhanh{cc: x.CC, diem: diem})
			} else if x.Tor >= 1 {
				torMap[x.CC] = x
			}
		}
		n.mu.Unlock()

		sort.Slice(nhanh, func(i, j int) bool {
			if nhanh[i].diem != nhanh[j].diem {
				return nhanh[i].diem > nhanh[j].diem
			}
			return nhanh[i].cc < nhanh[j].cc
		})

		const toiDaXR = 6
		out := make([]string, 0, toiDaXR)
		daCo := make(map[string]bool, toiDaXR)
		them := func(cc string) {
			if len(out) >= toiDaXR || daCo[cc] {
				return
			}
			daCo[cc] = true
			out = append(out, cc)
		}
		for _, u := range nhanh {
			them(u.cc)
		}
		for _, cc := range ngTorGanRbx {
			if _, ok := torMap[cc]; ok {
				them(cc)
			}
		}
		for _, cc := range ngTorPhuRbx {
			if _, ok := torMap[cc]; ok {
				them(cc)
			}
		}
		if len(out) < toiDaXR {
			var conLai []NuocTT
			for cc, x := range torMap {
				if !daCo[cc] {
					conLai = append(conLai, x)
				}
			}
			sort.Slice(conLai, func(i, j int) bool {
				if conLai[i].Tor != conLai[j].Tor {
					return conLai[i].Tor > conLai[j].Tor
				}
				return conLai[i].CC < conLai[j].CC
			})
			for _, x := range conLai {
				them(x.CC)
			}
		}
		return out

	case ccNgauNhien:
		var nhanh, conLai []string
		for _, x := range ds {
			if x.CC == "VN" || (boNuoc != "" && x.CC == boNuoc) {
				continue
			}
			if x.VPN+x.Tor < 2 {
				continue
			}
			if x.Loai == "nhanh" {
				nhanh = append(nhanh, x.CC)
			} else {
				conLai = append(conLai, x.CC)
			}
		}
		const toiDaXA = 5
		out := make([]string, 0, toiDaXA)
		n.mu.Lock()
		n.rng.Shuffle(len(nhanh), func(i, j int) { nhanh[i], nhanh[j] = nhanh[j], nhanh[i] })
		n.rng.Shuffle(len(conLai), func(i, j int) { conLai[i], conLai[j] = conLai[j], conLai[i] })
		for len(out) < toiDaXA && (len(nhanh) > 0 || len(conLai) > 0) {
			chonNhanh := false
			if len(nhanh) > 0 && len(conLai) > 0 {
				chonNhanh = n.rng.Float64() < 0.6
			} else {
				chonNhanh = len(nhanh) > 0
			}
			if chonNhanh {
				out = append(out, nhanh[0])
				nhanh = nhanh[1:]
			} else {
				out = append(out, conLai[0])
				conLai = conLai[1:]
			}
		}
		n.mu.Unlock()
		return out
	}
	return nil
}

// GhiTrang: xem Nguon.GhiTrang (kieu.go). 02/01r7 · #180
func (n *nguonThat) GhiTrang(tt TTLoiRa, trang string, ok bool) {
	if trang != "rbx" {
		return
	}
	now := time.Now()
	switch tt.Loai {
	case "vpn":
		if n.ds == nil {
			return
		}
		ipMay := strings.TrimPrefix(tt.Ten, "vpn:")
		val := -1
		if ok {
			val = 1
		}
		doi := false
		n.ds.mu.Lock()
		m := n.ds.may[ipMay]
		if m == nil && tt.IP != "" {
			for _, cand := range n.ds.may {
				if cand.IPRa == tt.IP || cand.IP == tt.IP {
					m = cand
					break
				}
			}
		}
		if m != nil {
			m.Rbx = val
			m.RbxLuc = now.Unix()
			doi = true
		}
		n.ds.mu.Unlock()
		if doi {
			n.chayNgam(func(context.Context) { _ = n.ds.luuTep() })
		}
	case "tor":
		cc := strings.ToUpper(strings.TrimSpace(tt.CC))
		if cc == "" && strings.HasPrefix(tt.Ten, "tor:") {
			cc = strings.ToUpper(strings.TrimSpace(strings.TrimPrefix(tt.Ten, "tor:")))
		}
		if len(cc) != 2 {
			return
		}
		n.mu.Lock()
		if n.rbxTor == nil {
			n.rbxTor = make(map[string]rbxTorKQ)
		}
		n.rbxTor[cc] = rbxTorKQ{ok: ok, luc: now}
		n.mu.Unlock()
	}
}

// RbxMoiDat cho biết máy VPN của đường ra tt đã thử đạt web Roblox trong khoảng han gần đây hay chưa (02/01r7 · #180).
func (n *nguonThat) RbxMoiDat(tt TTLoiRa, han time.Duration) bool {
	if tt.Loai != "vpn" || n.ds == nil || han <= 0 {
		return false
	}
	ipMay := strings.TrimPrefix(tt.Ten, "vpn:")
	now := time.Now()
	n.ds.mu.Lock()
	defer n.ds.mu.Unlock()
	m := n.ds.may[ipMay]
	if m == nil && tt.IP != "" {
		for _, cand := range n.ds.may {
			if cand.IPRa == tt.IP || cand.IP == tt.IP {
				m = cand
				break
			}
		}
	}
	return m != nil && m.Rbx == 1 && m.RbxLuc > 0 && now.Sub(time.Unix(m.RbxLuc, 0)) < han
}

func (n *nguonThat) Close() {
	n.mu.Lock()
	n.dong = true
	n.mu.Unlock()
	n.bgCancel()
	if n.tor != nil {
		n.tor.Close()
	}
	n.bgWg.Wait()
	if n.ds != nil {
		n.ds.dongLuu()
	}
}

func (n *nguonThat) TT() map[string]any {
	out := map[string]any{
		"vpngate": n.conf.VPNGate,
		"tor_on":  n.tor != nil && n.tor.dangBat(),
	}
	if n.ds != nil {
		n.ds.mu.Lock()
		out["vpn_may"] = len(n.ds.may)
		if !n.ds.capNhat.IsZero() {
			out["cap_nhat"] = n.ds.capNhat.Unix()
		}
		n.ds.mu.Unlock()
	}
	if n.tor != nil {
		out["tor_chay"] = n.tor.soDangChay()
		out["tor_nuoc"] = len(n.tor.bangNuoc())
		torSan := 0
		if n.tor.coChoSan() {
			torSan = 1
		}
		out["tor_san"] = torSan
	}
	return out
}

// doMbps đo tốc độ tải qua cl bằng cách GET ngSpeedURL?bytes=<nbyte>, bấm giờ từ byte đầu tới byte cuối.
// 0 = không đo được; ngMbpsRatCham = đường chậm tới mức hết giờ đo.
func doMbps(ctx context.Context, cl *http.Client, nbyte int) float64 {
	if cl == nil || nbyte <= 0 || ngSpeedURL == "" {
		return 0
	}
	c, cancel := context.WithTimeout(ctx, ngHanDoMbps)
	defer cancel()

	sep := "?"
	if strings.Contains(ngSpeedURL, "?") {
		sep = "&"
	}
	u := fmt.Sprintf("%s%sbytes=%d", ngSpeedURL, sep, nbyte)
	rq, err := http.NewRequestWithContext(c, "GET", u, nil)
	if err != nil {
		return 0
	}
	quaHan := func() bool { return errors.Is(c.Err(), context.DeadlineExceeded) && ctx.Err() == nil }
	r, err := cl.Do(rq)
	if err != nil {
		if quaHan() {
			return ngMbpsRatCham
		}
		return 0
	}
	defer r.Body.Close()
	if r.StatusCode < 200 || r.StatusCode >= 300 {
		return 0
	}

	var b1 [1]byte
	var n1 int
	for {
		n1, err = r.Body.Read(b1[:])
		if n1 > 0 || err != nil {
			break
		}
	}
	if n1 == 0 {
		if quaHan() {
			return ngMbpsRatCham
		}
		return 0
	}
	t0 := time.Now()
	tong := int64(n1)
	if err == nil {
		buf := make([]byte, 16*1024)
		var n2 int64
		n2, err = io.CopyBuffer(io.Discard, r.Body, buf)
		tong += n2
	}
	dur := time.Since(t0)

	if err != nil && err != io.EOF {
		if !quaHan() {
			return 0
		}
		if tong < ngByteToiThieuDo {
			return ngMbpsRatCham
		}
	}
	if tong < ngByteToiThieuDo {
		return 0
	}
	if dur < time.Millisecond {
		dur = time.Millisecond
	}
	mbps := float64(tong) * 8.0 / dur.Seconds() / 1e6
	if mbps <= 0 {
		return 0
	}
	return math.Round(mbps*100) / 100
}

func ngTrungVi(arr []float64) float64 {
	if len(arr) == 0 {
		return 0
	}
	sort.Float64s(arr)
	n := len(arr)
	if n%2 == 1 {
		return arr[n/2]
	}
	return (arr[n/2-1] + arr[n/2]) / 2.0
}

func (n *nguonThat) Nuoc() []NuocTT {
	ds, _ := n.dsNuoc(true)
	return ds
}

// dsNuoc tổng hợp danh sách nước; ghiHoi=true dùng cho Nuoc() để kích nhịp kiểm ngầm khi có khách hỏi. 02/01r7 · #180
func (n *nguonThat) dsNuoc(ghiHoi bool) ([]NuocTT, map[string]int) {
	type tongHop struct {
		vpnRanh  int
		vpnNhanh int
		tor      int
		msThat   int
		mbpsDo   []float64
		pingList int
		mbpsList float64
		rbx1     int
		rbx1Tin  int
		rbxThu   int
	}
	gop := make(map[string]*tongHop)
	lay := func(cc string) *tongHop {
		t, ok := gop[cc]
		if !ok {
			t = &tongHop{}
			gop[cc] = t
		}
		return t
	}

	now := time.Now()
	coMayVPN := false
	if n.ds != nil {
		n.ds.mu.Lock()
		coMayVPN = len(n.ds.may) > 0
		for _, m := range n.ds.may {
			cc := m.nuocHieuLuc()
			if len(cc) != 2 {
				continue
			}
			t := lay(cc)
			tin := m.conTinDuoc(now)
			if m.Rbx != 0 && m.RbxLuc > 0 && now.Sub(time.Unix(m.RbxLuc, 0)) < ngHanRbx {
				t.rbxThu++
				if m.Rbx == 1 {
					t.rbx1++
					if tin {
						t.rbx1Tin++
					}
				}
			}
			if tin {
				t.vpnRanh++
				if m.MbpsThat <= 0 || m.MbpsThat >= ngMbpsChap {
					t.vpnNhanh++
				}
				if m.MsThat > 0 && (t.msThat == 0 || m.MsThat < t.msThat) {
					t.msThat = m.MsThat
				}
				if m.MbpsThat > 0 {
					t.mbpsDo = append(t.mbpsDo, m.MbpsThat)
				}
				if m.Ping > 0 && (t.pingList == 0 || m.Ping < t.pingList) {
					t.pingList = m.Ping
				}
				mb := m.Mbps
				if mb > ngTranMbps {
					mb = ngTranMbps
				}
				if mb > t.mbpsList {
					t.mbpsList = mb
				}
			}
		}
		n.ds.mu.Unlock()
	}

	// Chụp kết quả kiểm Roblox qua Tor và (nếu ghiHoi) ghi mốc khách hỏi để kích kiểm ngầm giãn >= 15 phút.
	kichKiem := false
	n.mu.Lock()
	rbxTorSnap := make(map[string]rbxTorKQ, len(n.rbxTor))
	for cc, kq := range n.rbxTor {
		rbxTorSnap[cc] = kq
	}
	if ghiHoi {
		n.hoiNuocCuoi = now
		if coMayVPN && !n.dong && !n.dangKiem && (n.kiemTuDongCuoi.IsZero() || now.Sub(n.kiemTuDongCuoi) >= ngGianKiemNgam) {
			n.kiemTuDongCuoi = now
			kichKiem = true
		}
	}
	n.mu.Unlock()
	if kichKiem {
		n.chayNgam(n.KiemNgam)
	}
	if ghiHoi && n.tor != nil && n.tor.dangBat() {
		n.tor.canChoSan()
	}

	if n.tor != nil && n.tor.dangBat() {
		for cc, so := range n.tor.bangNuoc() {
			if so >= 1 {
				lay(cc).tor = so
			}
		}
	}

	out := make([]NuocTT, 0, len(gop))
	rbx1Map := make(map[string]int, len(gop))
	for cc, t := range gop {
		if t.vpnRanh == 0 && t.tor < 1 {
			continue
		}
		loai := "cham"
		if t.vpnNhanh >= 1 {
			loai = "nhanh"
		}
		ms := t.msThat
		if ms == 0 {
			ms = t.pingList
		}
		var mbps float64
		if len(t.mbpsDo) > 0 {
			mbps = ngTrungVi(t.mbpsDo)
		} else {
			mbps = t.mbpsList
		}
		if mbps > 0 {
			mbps = math.Round(mbps*10) / 10
		}
		rbx := 0
		if t.rbx1 > 0 {
			rbx = 1
		} else if t.rbxThu >= 2 {
			rbx = -1
		} else if kq, ok := rbxTorSnap[cc]; ok && now.Sub(kq.luc) < ngHanRbx {
			if kq.ok {
				rbx = 1
			} else {
				rbx = -1
			}
		} else if v, ok := ngRbxMacDinh[cc]; ok {
			rbx = v
		}
		if t.rbx1Tin > 0 {
			rbx1Map[cc] = t.rbx1Tin
		}
		out = append(out, NuocTT{
			CC:   cc,
			Loai: loai,
			VPN:  t.vpnRanh,
			Tor:  t.tor,
			Ms:   ms,
			Mbps: mbps,
			Rbx:  rbx,
		})
	}

	sort.Slice(out, func(i, j int) bool {
		if out[i].Loai != out[j].Loai {
			return out[i].Loai == "nhanh"
		}
		if out[i].Loai == "nhanh" {
			if out[i].VPN != out[j].VPN {
				return out[i].VPN > out[j].VPN
			}
			if out[i].Tor != out[j].Tor {
				return out[i].Tor > out[j].Tor
			}
			return out[i].CC < out[j].CC
		}
		if out[i].Tor != out[j].Tor {
			return out[i].Tor > out[j].Tor
		}
		if out[i].VPN != out[j].VPN {
			return out[i].VPN > out[j].VPN
		}
		return out[i].CC < out[j].CC
	})
	return out, rbx1Map
}

// KiemNgam kiểm thử ngầm các máy VPN chưa biết kết quả trong 6 giờ để khách không bấm trúng máy chết.
func (n *nguonThat) KiemNgam(ctx context.Context) {
	if n.ds == nil || ctx.Err() != nil {
		return
	}
	now := time.Now()
	n.mu.Lock()
	if n.dong || n.dangKiem || n.hoiNuocCuoi.IsZero() || now.Sub(n.hoiNuocCuoi) > ngHanHoiNuoc {
		n.mu.Unlock()
		return
	}
	n.dangKiem = true
	n.mu.Unlock()

	defer func() {
		n.mu.Lock()
		n.dangKiem = false
		n.mu.Unlock()
	}()

	kCtx, kCancel := context.WithCancel(ctx)
	defer kCancel()
	go func() {
		select {
		case <-n.bgCtx.Done():
			kCancel()
		case <-kCtx.Done():
		}
	}()

	// Chọn ứng viên: bỏ máy đang bị phạt hoặc đã biết kết quả trong 6 giờ, ưu tiên nước có <= 6 máy.
	demNuoc := make(map[string]int)
	var dsAll []*vgMuc

	n.ds.mu.Lock()
	for _, m := range n.ds.may {
		cc := m.nuocHieuLuc()
		if len(cc) != 2 {
			continue
		}
		demNuoc[cc]++
		if now.Before(m.phatDen) {
			continue
		}
		if m.ThanhCong > 0 && now.Sub(time.Unix(m.ThanhCong, 0)) < ngHanDoCu {
			continue
		}
		if m.DoMbpsLuc > 0 && now.Sub(time.Unix(m.DoMbpsLuc, 0)) < ngHanDoCu {
			continue
		}
		dsAll = append(dsAll, m)
	}
	n.ds.mu.Unlock()

	if len(dsAll) == 0 {
		return
	}

	var itMay, nhieuMay []*vgMuc
	for _, m := range dsAll {
		cc := m.nuocHieuLuc()
		if demNuoc[cc] <= ngNguongItMay {
			itMay = append(itMay, m)
		} else {
			nhieuMay = append(nhieuMay, m)
		}
	}

	n.mu.Lock()
	itMay = ngXaoTrongSo(itMay, n.rng)
	nhieuMay = ngXaoTrongSo(nhieuMay, n.rng)
	n.mu.Unlock()

	// Trong nhóm ít máy, ưu tiên nước ít máy hơn lên trước.
	sort.SliceStable(itMay, func(i, j int) bool {
		return demNuoc[itMay[i].nuocHieuLuc()] < demNuoc[itMay[j].nuocHieuLuc()]
	})

	ungVien := make([]*vgMuc, 0, len(itMay)+len(nhieuMay))
	ungVien = append(ungVien, itMay...)
	ungVien = append(ungVien, nhieuMay...)
	if len(ungVien) > ngToiDaKiemNgam {
		ungVien = ungVien[:ngToiDaKiemNgam]
	}

	n.kiemDanhSach(kCtx, ungVien, ngSongKiemNgam)
}

// kiemDanhSach chạy kiểm thử danh sách máy VPN với soLuong luồng song song, thử luôn web Roblox trên chính đường đang mở (02/01r7 · #180).
func (n *nguonThat) kiemDanhSach(kCtx context.Context, ungVien []*vgMuc, soLuong int) {
	if len(ungVien) == 0 || kCtx.Err() != nil {
		return
	}
	if soLuong <= 0 {
		soLuong = 1
	}
	if soLuong > len(ungVien) {
		soLuong = len(ungVien)
	}
	ch := make(chan *vgMuc, len(ungVien))
	for _, m := range ungVien {
		ch <- m
	}
	close(ch)

	var wg sync.WaitGroup
	for w := 0; w < soLuong; w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for m := range ch {
				if kCtx.Err() != nil {
					return
				}
				n.ds.mu.Lock()
				cp := *m
				ccGoc := m.nuocHieuLuc()
				n.ds.mu.Unlock()

				cMay, huyMay := context.WithTimeout(kCtx, ngHanKiemMay)
				lr, err := vgMo(cMay, &cp)
				huyMay()

				if err != nil {
					if kCtx.Err() == nil {
						n.phatMay(m, err)
					}
					continue
				}
				if lr == nil {
					continue
				}
				tt := lr.TT()
				loc := strings.ToUpper(strings.TrimSpace(tt.CC))
				if tt.IP == "" {
					lr.Close()
					n.phatMay(m, errors.New("không lấy được IP ra"))
					continue
				}
				nuocThat := loc
				if nuocThat == "" {
					nuocThat = ccGoc
				}
				rbx := 0
				if nuocThat == "VN" {
					rbx = -1
				} else if kCtx.Err() == nil {
					cl := httpVia(lr.Dial)
					okRbx := thuRoblox(kCtx, cl)
					cl.CloseIdleConnections()
					if kCtx.Err() == nil {
						if okRbx {
							rbx = 1
						} else {
							rbx = -1
						}
					}
				}
				lr.Close()
				if loc != "" && loc != ccGoc {
					n.ghiNuocThat(m, tt.IP, loc)
					if rbx != 0 {
						n.ghiRbxMay(m, rbx, true)
					}
				} else {
					if rbx != 0 {
						n.ghiRbxMay(m, rbx, false)
					}
					n.ghiThanhCong(m, tt)
				}
			}
		}()
	}
	wg.Wait()
}

// vongKiemRanh chạy nhịp kiểm ngầm lúc rảnh khi NguonConf.Luon = true: mỗi 15 phút (±20%) kiểm 8 máy, 1 luồng (02/01r7 · #180).
func (n *nguonThat) vongKiemRanh(ctx context.Context) {
	for {
		n.mu.Lock()
		heSo := 0.8 + 0.4*n.rng.Float64()
		n.mu.Unlock()
		cho := time.Duration(float64(ngGianKiemRanh) * heSo)
		if cho <= 0 {
			cho = time.Millisecond
		}
		tm := time.NewTimer(cho)
		select {
		case <-ctx.Done():
			tm.Stop()
			return
		case <-tm.C:
		}
		n.kiemRanh(ctx)
	}
}

// kiemRanh kiểm tối đa 8 máy theo 1 luồng: ưu tiên máy chưa từng kiểm, rồi máy có kết quả quá 12 giờ; bỏ qua máy vừa kiểm trong 6 giờ (02/01r7 · #180).
func (n *nguonThat) kiemRanh(ctx context.Context) {
	if n.ds == nil || ctx.Err() != nil {
		return
	}
	now := time.Now()
	n.mu.Lock()
	if n.dong || n.dangKiem || (!n.hoiNuocCuoi.IsZero() && now.Sub(n.hoiNuocCuoi) <= ngHanHoiNuoc) {
		n.mu.Unlock()
		return
	}
	n.dangKiem = true
	n.mu.Unlock()

	defer func() {
		n.mu.Lock()
		n.dangKiem = false
		n.mu.Unlock()
	}()

	kCtx, kCancel := context.WithCancel(ctx)
	defer kCancel()
	go func() {
		select {
		case <-n.bgCtx.Done():
			kCancel()
		case <-kCtx.Done():
		}
	}()

	var chuaKiem, cuHon12h []*vgMuc
	n.ds.mu.Lock()
	for _, m := range n.ds.may {
		cc := m.nuocHieuLuc()
		if len(cc) != 2 {
			continue
		}
		if now.Before(m.phatDen) {
			continue
		}
		if m.ThanhCong > 0 && now.Sub(time.Unix(m.ThanhCong, 0)) < ngHanDoCu {
			continue
		}
		if m.DoMbpsLuc > 0 && now.Sub(time.Unix(m.DoMbpsLuc, 0)) < ngHanDoCu {
			continue
		}
		lanCuoi := m.ThanhCong
		if m.RbxLuc > lanCuoi {
			lanCuoi = m.RbxLuc
		}
		if m.DoMbpsLuc > lanCuoi {
			lanCuoi = m.DoMbpsLuc
		}
		if lanCuoi == 0 {
			chuaKiem = append(chuaKiem, m)
		} else if now.Sub(time.Unix(lanCuoi, 0)) >= ngHanKiemRanhCu {
			cuHon12h = append(cuHon12h, m)
		}
	}
	n.ds.mu.Unlock()

	if len(chuaKiem) == 0 && len(cuHon12h) == 0 {
		return
	}

	n.mu.Lock()
	chuaKiem = ngXaoTrongSo(chuaKiem, n.rng)
	cuHon12h = ngXaoTrongSo(cuHon12h, n.rng)
	n.mu.Unlock()

	ungVien := make([]*vgMuc, 0, len(chuaKiem)+len(cuHon12h))
	ungVien = append(ungVien, chuaKiem...)
	ungVien = append(ungVien, cuHon12h...)
	if len(ungVien) > ngToiDaKiemRanh {
		ungVien = ungVien[:ngToiDaKiemRanh]
	}

	n.kiemDanhSach(kCtx, ungVien, ngSongKiemRanh)
}

func (n *nguonThat) ghiRbxMay(m *vgMuc, rbx int, luu bool) {
	if n.ds == nil || m == nil || rbx == 0 {
		return
	}
	now := time.Now().Unix()
	n.ds.mu.Lock()
	m.Rbx = rbx
	m.RbxLuc = now
	n.ds.mu.Unlock()
	if luu {
		n.chayNgam(func(context.Context) { _ = n.ds.luuTep() })
	}
}

func ngMaNuocHopLe(cc string) bool {
	if len(cc) != 2 {
		return false
	}
	return cc[0] >= 'A' && cc[0] <= 'Z' && cc[1] >= 'A' && cc[1] <= 'Z'
}

func ngDai16(ip string) string {
	p := strings.Split(ip, ".")
	if len(p) >= 2 {
		return p[0] + "." + p[1]
	}
	return ip
}

func ngTrongSo(m *vgMuc) float64 {
	mb := m.MbpsThat
	if mb <= 0 {
		mb = m.Mbps
	}
	if mb > ngTranMbps {
		mb = ngTranMbps
	}
	if mb < 0.1 {
		mb = 0.1
	}
	ms := m.MsThat
	if ms <= 0 {
		ms = m.Ping
	}
	if ms <= 0 {
		ms = 150
	}
	w := mb * 100.0 / float64(ms+30)
	if w < 0.1 {
		w = 0.1
	}
	return w
}

// ngXaoTrongSo xáo ngẫu nhiên có trọng số (Efraimidis-Spirakis) rồi xen kẽ các dải /16.
func ngXaoTrongSo(ds []*vgMuc, rng *rand.Rand) []*vgMuc {
	if len(ds) <= 1 {
		return ds
	}
	type coKhoa struct {
		m *vgMuc
		k float64
	}
	arr := make([]coKhoa, len(ds))
	for i, m := range ds {
		u := rng.Float64()
		if u <= 1e-12 {
			u = 1e-12
		}
		arr[i] = coKhoa{m: m, k: math.Pow(u, 1.0/ngTrongSo(m))}
	}
	sort.Slice(arr, func(i, j int) bool { return arr[i].k > arr[j].k })

	// Gom theo dải /16 giữ thứ tự xuất hiện đầu tiên, rồi lấy vòng tròn để xen kẽ.
	var thuTu []string
	nhom := make(map[string][]*vgMuc)
	for _, it := range arr {
		d16 := ngDai16(it.m.IP)
		if _, ok := nhom[d16]; !ok {
			thuTu = append(thuTu, d16)
		}
		nhom[d16] = append(nhom[d16], it.m)
	}
	out := make([]*vgMuc, 0, len(ds))
	for len(out) < len(ds) {
		for _, d16 := range thuTu {
			g := nhom[d16]
			if len(g) == 0 {
				continue
			}
			out = append(out, g[0])
			nhom[d16] = g[1:]
		}
	}
	return out
}

// ngXepUngVien chọn và sắp xếp ứng viên VPN cho nước cc.
func (n *nguonThat) ngXepUngVien(cc string, tranh map[string]bool) (ds []*vgMuc, coBiTranh bool, coTrongDS bool) {
	if n.ds == nil {
		return nil, false, false
	}
	now := time.Now()
	var hang0, hang1, hang2 []*vgMuc

	n.ds.mu.Lock()
	for _, m := range n.ds.may {
		if m.nuocHieuLuc() != cc {
			continue
		}
		coTrongDS = true
		if m.IPRa != "" && tranh != nil && tranh[m.IPRa] {
			coBiTranh = true
			continue
		}
		if now.Before(m.phatDen) {
			continue
		}
		if m.ThanhCong > 0 && !m.tungLoi && (m.MbpsThat <= 0 || m.MbpsThat >= ngMbpsChap) {
			hang0 = append(hang0, m)
		} else if !m.tungLoi && (m.MbpsThat <= 0 || m.MbpsThat >= ngMbpsChap) {
			hang1 = append(hang1, m)
		} else {
			hang2 = append(hang2, m)
		}
	}
	n.ds.mu.Unlock()

	n.mu.Lock()
	hang0 = ngXaoTrongSo(hang0, n.rng)
	hang1 = ngXaoTrongSo(hang1, n.rng)
	hang2 = ngXaoTrongSo(hang2, n.rng)
	n.mu.Unlock()

	ds = make([]*vgMuc, 0, len(hang0)+len(hang1)+len(hang2))
	ds = append(ds, hang0...)
	ds = append(ds, hang1...)
	ds = append(ds, hang2...)
	return ds, coBiTranh, coTrongDS
}

func (n *nguonThat) phatMay(m *vgMuc, err error) {
	if n.ds == nil || m == nil {
		return
	}
	now := time.Now()
	msg := ""
	if err != nil {
		msg = err.Error()
	}
	n.ds.mu.Lock()
	m.tungLoi = true
	if strings.Contains(msg, "từ chối đăng nhập") || strings.Contains(msg, "AUTH_FAILED") {
		m.phatDen = now.Add(ngPhatAuth)
	} else {
		m.loiLien++
		sh := m.loiLien - 1
		if sh > 5 {
			sh = 5
		}
		dur := ngPhatLoiGoc << uint(sh)
		if dur > ngPhatLoiToiDa {
			dur = ngPhatLoiToiDa
		}
		m.phatDen = now.Add(dur)
	}
	n.ds.mu.Unlock()
}

func (n *nguonThat) ghiThanhCong(m *vgMuc, tt TTLoiRa) {
	if n.ds == nil || m == nil {
		return
	}
	now := time.Now()
	n.ds.mu.Lock()
	m.phatDen = time.Time{}
	m.loiLien = 0
	m.tungLoi = false
	m.ThanhCong = now.Unix()
	if tt.IP != "" {
		m.IPRa = tt.IP
	}
	if tt.CC != "" {
		m.CCThat = strings.ToUpper(tt.CC)
	}
	if tt.Ms > 0 {
		m.MsThat = tt.Ms
	}
	if tt.Mbps > 0 {
		// Chỉ cập nhật mốc đo mới nếu không phải dùng lại kết quả cũ còn hạn 6 giờ.
		dungCu := m.MbpsThat >= ngMbpsChap && m.DoMbpsLuc > 0 && now.Sub(time.Unix(m.DoMbpsLuc, 0)) < ngHanDoCu && m.MbpsThat == tt.Mbps
		m.MbpsThat = tt.Mbps
		if !dungCu {
			m.DoMbpsLuc = now.Unix()
		}
	}
	n.ds.mu.Unlock()
	n.chayNgam(func(context.Context) { _ = n.ds.luuTep() })
}

func (n *nguonThat) ghiNuocThat(m *vgMuc, ip, ccThat string) {
	if n.ds == nil || m == nil {
		return
	}
	n.ds.mu.Lock()
	if ip != "" {
		m.IPRa = ip
	}
	if len(ccThat) == 2 {
		m.CCThat = strings.ToUpper(ccThat)
	}
	n.ds.mu.Unlock()
}

func (n *nguonThat) Mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	cc = strings.ToUpper(strings.TrimSpace(cc))
	if !ngMaNuocHopLe(cc) {
		return nil, loiMa("nuoc_la", "Mã nước không hợp lệ.")
	}

	// Nếu chưa có danh sách VPN thì thử tải 1 lượt.
	loiTaiMang := false
	if n.ds != nil {
		n.ds.mu.Lock()
		rong := len(n.ds.may) == 0
		n.ds.mu.Unlock()
		if rong {
			n.ds.choCo(ctx)
		}
		n.ds.mu.Lock()
		if len(n.ds.may) == 0 && n.ds.loiGanNhat != nil {
			loiTaiMang = true
		}
		n.ds.mu.Unlock()
	}

	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}

	ungVien, coBiTranh, coTrongVPN := n.ngXepUngVien(cc, tranh)
	if chiRbx(ctx) && len(ungVien) > 1 && n.ds != nil {
		// 02/01r7 · #180: khi chọn XR, ưu tiên máy đã đạt Roblox lên đầu, đẩy máy đã hỏng Roblox xuống cuối.
		nowRbx := time.Now()
		n.ds.mu.Lock()
		hangRbx := make(map[*vgMuc]int, len(ungVien))
		for _, m := range ungVien {
			if m.Rbx == 1 && m.RbxLuc > 0 && nowRbx.Sub(time.Unix(m.RbxLuc, 0)) < ngHanRbx {
				hangRbx[m] = 0
			} else if m.Rbx == -1 && m.RbxLuc > 0 && nowRbx.Sub(time.Unix(m.RbxLuc, 0)) < ngHanRbx {
				hangRbx[m] = 2
			} else {
				hangRbx[m] = 1
			}
		}
		n.ds.mu.Unlock()
		sort.SliceStable(ungVien, func(i, j int) bool {
			return hangRbx[ungVien[i]] < hangRbx[ungVien[j]]
		})
	}
	if len(ungVien) > ngToiDaThuVPN {
		ungVien = ungVien[:ngToiDaThuVPN]
	}

	// 03/01r1: nước có nút Tor và không đòi chỉ-nhanh → đua Tor song song sau ngTreTorDua.
	coTor := !chiNhanh(ctx) && n.tor != nil && torCoNuoc(n.tor, cc)

	// Đua các máy VPN (và mở Tor song song sau ngTreTorDua nếu coTor).
	tatCaLoiNhanh := len(ungVien) > 0
	var duPhong LoiRa
	torDaChay := false
	var loiTor error
	if len(ungVien) > 0 {
		kq := n.duaVPN(ctx, cc, ungVien, tranh, coTor)
		if kq.lr != nil && kq.datNguong {
			return kq.lr, nil
		}
		if kq.lr != nil {
			duPhong = kq.lr
		}
		if kq.coBiTranh {
			coBiTranh = true
		}
		tatCaLoiNhanh = kq.tatCaLoiNhanh
		torDaChay = kq.torDaChay
		loiTor = kq.loiTor
		if loiTor != nil {
			var lm *LoiMa
			if errors.As(loiTor, &lm) && lm.Ma == "het_ip_moi" {
				coBiTranh = true
			}
		}
	} else {
		tatCaLoiNhanh = false
	}

	// Bể đang có sẵn đường nhanh cùng nước để dùng chung → không lấy đường chậm, không lùi sang Tor.
	if chiNhanh(ctx) {
		if duPhong != nil {
			duPhong.Close()
		}
		if ctx.Err() != nil {
			return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
		}
		if coBiTranh && duPhong == nil {
			return nil, loiMa("het_ip_moi", "Nước này chưa có IP khác, máy đang giữ IP hiện tại.")
		}
		return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
	}

	// Nếu chỉ có dự phòng: ctx khách hết hạn thì trả dự phòng ngay;
	// 03.01a: chỉ thử thay bằng Tor khi dự phòng rất chậm (< ngMbpsTamDuoc) và Tor chưa chạy.
	if duPhong != nil {
		if ctx.Err() != nil {
			return duPhong, nil
		}
		if coTor && !torDaChay && duPhong.TT().Mbps < ngMbpsTamDuoc {
			cTor, huyTor := context.WithTimeout(ctx, ngHanTorDuPhong)
			torLR, err := torMo(n.tor, cTor, cc, tranh)
			huyTor()
			if err == nil && torLR != nil {
				duPhong.Close()
				return torLR, nil
			}
		}
		return duPhong, nil
	}

	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}

	// Dự phòng sang Tor nếu bật, có nút ra và chưa mở Tor trong lúc đua VPN.
	if coTor && !torDaChay {
		lr, err := torMo(n.tor, ctx, cc, tranh)
		if err == nil && lr != nil {
			return lr, nil
		}
		loiTor = err
		var lm *LoiMa
		if errors.As(err, &lm) && lm.Ma == "het_ip_moi" {
			coBiTranh = true
		}
	}

	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}
	if loiTaiMang && !coTor {
		return nil, loiMa("mang", "Không có kết nối mạng, kiểm tra lại đường truyền.")
	}
	if !coTrongVPN && !coTor {
		if n.tor != nil && n.tor.coTrongBang(cc) && (n.tor.dangPhat(cc) || n.tor.dangNghi()) {
			return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
		}
		if loiTaiMang {
			return nil, loiMa("mang", "Không có kết nối mạng, kiểm tra lại đường truyền.")
		}
		return nil, loiMa("nuoc_la", "Nước này chưa được hỗ trợ.")
	}
	if coBiTranh {
		return nil, loiMa("het_ip_moi", "Nước này chưa có IP khác, máy đang giữ IP hiện tại.")
	}
	if tatCaLoiNhanh && !coTor && loiTaiMang {
		return nil, loiMa("mang", "Không có kết nối mạng, kiểm tra lại đường truyền.")
	}
	if loiTor != nil {
		var lm *LoiMa
		if errors.As(loiTor, &lm) {
			return nil, lm
		}
	}
	return nil, loiMa("het_may", "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác.")
}

// ketQuaDua gom kết quả của một lượt đua VPN (và Tor song song nếu có). 03/01r1
type ketQuaDua struct {
	lr            LoiRa
	datNguong     bool
	coBiTranh     bool
	tatCaLoiNhanh bool
	torDaChay     bool
	loiTor        error
}

func (n *nguonThat) duaVPN(ctx context.Context, cc string, ungVien []*vgMuc, tranh map[string]bool, coTorDua bool) ketQuaDua {
	moVPN := vgMo
	moTor := torMo
	duaCtx, huyDua := context.WithCancel(ctx)
	defer huyDua()

	type kq struct {
		m   *vgMuc
		lr  LoiRa
		err error
		dur time.Duration
	}
	ch := make(chan kq, len(ungVien))

	dangChay := make(map[*vgMuc]time.Time)
	keTiep := 0
	conCho := func() bool {
		if keTiep >= len(ungVien) || len(dangChay) >= ngToiDaDuaTong {
			return false
		}
		if len(dangChay) < ngToiDaDua {
			return true
		}
		if ngTreNghiNgo <= 0 {
			return false
		}
		now := time.Now()
		dangHoat := 0
		for _, luc := range dangChay {
			if now.Sub(luc) < ngTreNghiNgo {
				dangHoat++
			}
		}
		return dangHoat < ngToiDaDua
	}
	batDau := func() {
		if keTiep >= len(ungVien) {
			return
		}
		m := ungVien[keTiep]
		keTiep++
		dangChay[m] = time.Now()
		var cp vgMuc
		if n.ds != nil {
			n.ds.mu.Lock()
			cp = *m
			n.ds.mu.Unlock()
		} else {
			cp = *m
		}
		go func(orig *vgMuc, snap vgMuc) {
			t0 := time.Now()
			lr, err := moVPN(duaCtx, &snap)
			ch <- kq{m: orig, lr: lr, err: err, dur: time.Since(t0)}
		}(m, cp)
	}

	xaConLai := func(conLai int) {
		if conLai <= 0 {
			return
		}
		go func(sl int) {
			for i := 0; i < sl; i++ {
				o := <-ch
				if o.lr != nil {
					o.lr.Close()
				}
			}
		}(conLai)
	}

	// 03/01r1: phạt máy VPN còn treo quá ngHanNghiChet khi dừng cuộc đua, huỷ và xả các máy còn chạy.
	dungVPN := func() {
		if ngHanNghiChet > 0 {
			now := time.Now()
			for m, luc := range dangChay {
				if now.Sub(luc) >= ngHanNghiChet {
					n.phatMay(m, errors.New("không trả lời"))
				}
			}
		}
		huyDua()
		xaConLai(len(dangChay))
		for m := range dangChay {
			delete(dangChay, m)
		}
	}

	// 03/01r1: chạy đua Tor song song sau ngTreTorDua khi nước có nút Tor.
	type kqTor struct {
		lr  LoiRa
		err error
	}
	var treTor *time.Timer
	var treTorCh <-chan time.Time
	if coTorDua {
		tre := ngTreTorDua
		if len(ungVien) >= ngNguongItMay {
			tre = ngTreTorDuaNhieu
		}
		treTor = time.NewTimer(tre)
		treTorCh = treTor.C
	}
	defer func() {
		if treTor != nil {
			treTor.Stop()
		}
	}()

	var torCh chan kqTor
	var torHuy context.CancelFunc
	torDangChay := false
	torDaChay := false
	var torBatDau time.Time
	var loiTor error

	moTorSongSong := func() {
		if torDaChay || !coTorDua {
			return
		}
		torDaChay = true
		torDangChay = true
		torBatDau = time.Now()
		var c context.Context
		c, torHuy = context.WithCancel(ctx)
		out := make(chan kqTor, 1)
		torCh = out
		go func(tctx context.Context, dst chan<- kqTor) {
			lr, err := moTor(n.tor, tctx, cc, tranh)
			dst <- kqTor{lr: lr, err: err}
		}(c, out)
	}

	xaTor := func() {
		if torHuy != nil {
			torHuy()
			torHuy = nil
		}
		if !torDangChay {
			return
		}
		torDangChay = false
		cKQ := torCh
		torCh = nil
		go func() {
			r := <-cKQ
			if r.lr != nil {
				r.lr.Close()
			}
		}()
	}

	batDau()
	tk := time.NewTicker(ngTachDua)
	defer tk.Stop()

	var duPhong LoiRa
	var duPhongMbps float64
	var hanDuPhong *time.Timer
	var hanDuPhongCh <-chan time.Time
	defer func() {
		if hanDuPhong != nil {
			hanDuPhong.Stop()
		}
	}()

	// 03.01a: khi dự phòng rất chậm (< ngMbpsTamDuoc) và Tor đang chạy dở thì chờ tiếp Tor trong phần còn lại của ngHanTorDuPhong.
	choTorDuPhong := func() LoiRa {
		if ctx.Err() != nil {
			xaTor()
			return duPhong
		}
		han := ngHanTorDuPhong - time.Since(torBatDau)
		if han <= 0 {
			xaTor()
			return duPhong
		}
		tm := time.NewTimer(han)
		defer tm.Stop()
		select {
		case <-ctx.Done():
			xaTor()
			return duPhong
		case <-tm.C:
			xaTor()
			return duPhong
		case r := <-torCh:
			torDangChay = false
			torCh = nil
			if torHuy != nil {
				torHuy()
				torHuy = nil
			}
			if r.err == nil && r.lr != nil {
				duPhong.Close()
				return r.lr
			}
			return duPhong
		}
	}

	coBiTranh := false
	tatCaLoiNhanh := true

	for len(dangChay) > 0 || keTiep < len(ungVien) {
		select {
		case <-ctx.Done():
			dungVPN()
			xaTor()
			return ketQuaDua{
				lr:        duPhong,
				coBiTranh: coBiTranh,
				torDaChay: torDaChay,
				loiTor:    loiTor,
			}
		case <-treTorCh:
			treTorCh = nil
			moTorSongSong()
		case r := <-torCh:
			torDangChay = false
			torCh = nil
			if torHuy != nil {
				torHuy()
				torHuy = nil
			}
			if r.err == nil && r.lr != nil {
				if ctx.Err() != nil {
					r.lr.Close()
					dungVPN()
					return ketQuaDua{
						lr:        duPhong,
						coBiTranh: coBiTranh,
						torDaChay: torDaChay,
						loiTor:    loiTor,
					}
				}
				dungVPN()
				if duPhong != nil {
					if duPhongMbps >= ngMbpsTamDuoc {
						r.lr.Close()
						return ketQuaDua{lr: duPhong, coBiTranh: coBiTranh, torDaChay: true}
					}
					duPhong.Close()
					return ketQuaDua{lr: r.lr, datNguong: true, coBiTranh: coBiTranh, torDaChay: true}
				}
				return ketQuaDua{lr: r.lr, datNguong: true, coBiTranh: coBiTranh, torDaChay: true}
			}
			loiTor = r.err
		case <-hanDuPhongCh:
			dungVPN()
			if duPhongMbps >= ngMbpsTamDuoc {
				xaTor()
				return ketQuaDua{lr: duPhong, coBiTranh: coBiTranh, torDaChay: torDaChay, loiTor: loiTor}
			}
			if torDangChay {
				return ketQuaDua{lr: choTorDuPhong(), datNguong: true, coBiTranh: coBiTranh, torDaChay: true}
			}
			return ketQuaDua{lr: duPhong, coBiTranh: coBiTranh, torDaChay: torDaChay, loiTor: loiTor}
		case <-tk.C:
			if conCho() {
				batDau()
			}
		case r := <-ch:
			delete(dangChay, r.m)
			if r.err != nil {
				if duaCtx.Err() == nil {
					n.phatMay(r.m, r.err)
				}
				if r.dur > 500*time.Millisecond {
					tatCaLoiNhanh = false
				}
			} else if r.lr != nil {
				tatCaLoiNhanh = false
				tt := r.lr.TT()
				loc := strings.ToUpper(strings.TrimSpace(tt.CC))
				if tt.IP == "" {
					r.lr.Close()
					n.phatMay(r.m, errors.New("không lấy được IP ra"))
				} else if loc != "" && loc != cc {
					n.ghiNuocThat(r.m, tt.IP, loc)
					r.lr.Close()
				} else if tranh != nil && tranh[tt.IP] {
					n.ghiNuocThat(r.m, tt.IP, cc)
					coBiTranh = true
					r.lr.Close()
				} else {
					n.ghiThanhCong(r.m, tt)
					if tt.Mbps == 0 || tt.Mbps >= ngMbpsChap {
						if duPhong != nil {
							duPhong.Close()
							duPhong = nil
						}
						dungVPN()
						xaTor()
						return ketQuaDua{lr: r.lr, datNguong: true, coBiTranh: coBiTranh, torDaChay: torDaChay}
					}
					// Máy chậm (0 < Mbps < ngMbpsChap): giữ làm dự phòng tốt nhất và đua thêm tối đa ngChoDuPhong.
					if duPhong == nil {
						duPhong = r.lr
						duPhongMbps = tt.Mbps
						if ngChoDuPhong > 0 {
							hanDuPhong = time.NewTimer(ngChoDuPhong)
							hanDuPhongCh = hanDuPhong.C
						}
					} else if tt.Mbps > duPhongMbps {
						duPhong.Close()
						duPhong = r.lr
						duPhongMbps = tt.Mbps
					} else {
						r.lr.Close()
					}
				}
			}
			// Một máy vừa xong mà chưa có máy đạt ngưỡng → bù ngay máy kế nếu còn chỗ.
			if conCho() {
				batDau()
			}
		}
	}
	if duPhong != nil {
		if duPhongMbps >= ngMbpsTamDuoc {
			xaTor()
			return ketQuaDua{lr: duPhong, coBiTranh: coBiTranh, torDaChay: torDaChay, loiTor: loiTor}
		}
		if torDangChay {
			return ketQuaDua{lr: choTorDuPhong(), datNguong: true, coBiTranh: coBiTranh, torDaChay: true}
		}
		return ketQuaDua{lr: duPhong, coBiTranh: coBiTranh, torDaChay: torDaChay, loiTor: loiTor}
	}
	if torDangChay {
		// 03/01r1: VPN đã hết máy nhưng Tor đang chạy → chờ tiếp Tor đang chạy trong hạn ctx khách.
		select {
		case <-ctx.Done():
			xaTor()
			return ketQuaDua{coBiTranh: coBiTranh, tatCaLoiNhanh: tatCaLoiNhanh, torDaChay: true, loiTor: loiTor}
		case r := <-torCh:
			torDangChay = false
			torCh = nil
			if torHuy != nil {
				torHuy()
				torHuy = nil
			}
			if r.err == nil && r.lr != nil {
				if ctx.Err() != nil {
					r.lr.Close()
					return ketQuaDua{coBiTranh: coBiTranh, tatCaLoiNhanh: tatCaLoiNhanh, torDaChay: true, loiTor: loiTor}
				}
				return ketQuaDua{lr: r.lr, datNguong: true, coBiTranh: coBiTranh, torDaChay: true}
			}
			return ketQuaDua{coBiTranh: coBiTranh, tatCaLoiNhanh: tatCaLoiNhanh, torDaChay: true, loiTor: r.err}
		}
	}
	return ketQuaDua{coBiTranh: coBiTranh, tatCaLoiNhanh: tatCaLoiNhanh, torDaChay: torDaChay, loiTor: loiTor}
}

// vgMoThat mở kết nối OpenVPN thật và kiểm IP/nước/trễ/tốc độ qua Cloudflare.
func vgMoThat(ctx context.Context, m *vgMuc) (LoiRa, error) {
	if m == nil || m.conf == nil {
		return nil, errors.New("thiếu cấu hình VPN")
	}
	// 03/01r1: đặt hạn riêng cho bước bắt tay và từng lượt hỏi IP; dialOvpn đã dừng ovSauHuy trước khi trả nên huỷ ctx con không làm rớt đường.
	cNoi, huyNoi := context.WithTimeout(ctx, ngHanNoiMay)
	h, err := moHam(cNoi, m.conf)
	huyNoi()
	if err != nil {
		return nil, err
	}
	cl := httpVia(h.net.Dial)
	cIP1, huyIP1 := context.WithTimeout(ctx, ngHanHoiIP)
	ip, loc, err := traceVia(cIP1, cl)
	huyIP1()
	if err != nil {
		cl.CloseIdleConnections()
		h.Close()
		return nil, err
	}
	var ms int
	t1 := time.Now()
	cIP2, huyIP2 := context.WithTimeout(ctx, ngHanHoiIP)
	_, _, err2 := traceVia(cIP2, cl)
	huyIP2()
	if err2 == nil {
		ms = int(time.Since(t1).Milliseconds())
	}

	var mbps float64
	if m.MbpsThat >= ngMbpsChap && m.DoMbpsLuc > 0 && time.Since(time.Unix(m.DoMbpsLuc, 0)) < ngHanDoCu {
		mbps = m.MbpsThat
	} else {
		mbps = doMbps(ctx, cl, ngByteDoVPN)
	}
	cl.CloseIdleConnections()

	tt := TTLoiRa{
		Loai: "vpn",
		Ten:  "vpn:" + m.IP,
		CC:   strings.ToUpper(strings.TrimSpace(loc)),
		IP:   ip,
		Ms:   ms,
		Mbps: mbps,
		Tu:   time.Now(),
	}
	return vgLoiRaMoi(h, tt), nil
}

// vgLoiRa bọc *Ham thoả interface LoiRa và tự canh sống.
type vgLoiRa struct {
	h       *Ham
	dialFn  func(ctx context.Context, host string, port uint16) (net.Conn, error)
	imFn    func() time.Duration // đã gửi mà bao lâu chưa ai trả lời; nil = không theo dõi
	ovDone  <-chan struct{}
	closeFn func()

	done   chan struct{}
	doneO  sync.Once
	thuCh  chan struct{}
	mu     sync.Mutex
	tt     TTLoiRa
	okCuoi time.Time
	quaGio int
}

func vgLoiRaMoi(h *Ham, tt TTLoiRa) *vgLoiRa {
	lr := &vgLoiRa{
		h:      h,
		tt:     tt,
		done:   make(chan struct{}),
		thuCh:  make(chan struct{}, 1),
		okCuoi: time.Now(),
	}
	if h != nil {
		lr.dialFn = h.net.Dial
		lr.imFn = h.ov.ImLang
		lr.ovDone = h.ov.Done()
		lr.closeFn = h.Close
	}
	ch := chupCanhSongCauHinh()
	go lr.vongCanhSongVoi(ch)
	return lr
}

func (l *vgLoiRa) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errKhongDuong
	case <-l.ovDone:
		l.Close()
		return nil, errKhongDuong
	default:
	}

	conn, err := l.dialFn(ctx, host, port)
	if err == nil {
		l.mu.Lock()
		l.okCuoi = time.Now()
		l.quaGio = 0
		l.mu.Unlock()
		return conn, nil
	}

	select {
	case <-l.ovDone:
		l.Close()
		return nil, err
	default:
	}

	// Kiểm tra quá giờ liên tiếp (2 lần không có lần thành công xen giữa → thử canh sống ngay).
	laQuaGio := errors.Is(err, context.DeadlineExceeded)
	if !laQuaGio {
		var ne net.Error
		if errors.As(err, &ne) && ne.Timeout() {
			laQuaGio = true
		}
	}
	if laQuaGio {
		l.mu.Lock()
		l.quaGio++
		kich := l.quaGio >= ngSoQuaGioThu
		if kich {
			l.quaGio = 0
		}
		l.mu.Unlock()
		if kich {
			select {
			case l.thuCh <- struct{}{}:
			default:
			}
		}
	}
	return nil, fmt.Errorf("%w: %v", errDich, err)
}

func (l *vgLoiRa) DialUDP(ap netip.AddrPort) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errKhongDuong
	default:
	}
	if l.h == nil {
		return nil, errKhongUDP
	}
	return l.h.net.dialUDP(ap)
}

func (l *vgLoiRa) TT() TTLoiRa {
	l.mu.Lock()
	defer l.mu.Unlock()
	return l.tt
}

func (l *vgLoiRa) Done() <-chan struct{} { return l.done }

func (l *vgLoiRa) Close() {
	l.doneO.Do(func() {
		close(l.done)
		if l.closeFn != nil {
			l.closeFn()
		}
	})
}

type canhSongCauHinh struct {
	chuKyCanhSong time.Duration
	chuKyXemIm    time.Duration
	hanIm         time.Duration
	gianThuIm     time.Duration
	hanThuSong    time.Duration
	choMangThuong time.Duration
	choThuLaiSong time.Duration
	mangThuong    func() bool
}

func chupCanhSongCauHinh() canhSongCauHinh {
	return canhSongCauHinh{
		chuKyCanhSong: ngChuKyCanhSong,
		chuKyXemIm:    ngChuKyXemIm,
		hanIm:         ngHanIm,
		gianThuIm:     ngGianThuIm,
		hanThuSong:    ngHanThuSong,
		choMangThuong: ngChoMangThuong,
		choThuLaiSong: ngChoThuLaiSong,
		mangThuong:    ngMangThuong,
	}
}

func (l *vgLoiRa) vongCanhSong() {
	l.vongCanhSongVoi(chupCanhSongCauHinh())
}

func (l *vgLoiRa) vongCanhSongVoi(ch canhSongCauHinh) {
	tk := time.NewTicker(ch.chuKyCanhSong)
	defer tk.Stop()
	tkIm := time.NewTicker(ch.chuKyXemIm)
	defer tkIm.Stop()
	var thuCuoi time.Time
	vuaRot := false // mạng của chính máy chủ vừa bị rớt
	hongLien := 0
	var thuLai *time.Timer
	var thuLaiCh <-chan time.Time
	defer func() {
		if thuLai != nil {
			thuLai.Stop()
		}
	}()

	for {
		canThu := false
		select {
		case <-l.done:
			return
		case <-l.ovDone:
			l.Close()
			return
		case <-l.thuCh:
			canThu = true
		case <-thuLaiCh:
			thuLaiCh = nil
			canThu = true
		case <-tk.C:
			l.mu.Lock()
			canThu = time.Since(l.okCuoi) >= ch.chuKyCanhSong
			l.mu.Unlock()
		case <-tkIm.C:
			if l.imFn != nil && thuLaiCh == nil && l.imFn() >= ch.hanIm && (thuCuoi.IsZero() || time.Since(thuCuoi) >= ch.gianThuIm) {
				canThu = true
				hongLien = ovMax(hongLien, 1) // bản thân việc im lâu đã là một lần hỏng
			}
		}
		if !canThu {
			continue
		}
		thuCuoi = time.Now()
		if thuLai != nil {
			thuLai.Stop()
			thuLaiCh = nil
		}
		c, cancel := context.WithTimeout(context.Background(), ch.hanThuSong)
		conn, err := l.dialFn(c, "1.1.1.1", 443)
		cancel()
		if err == nil {
			_ = conn.Close()
			hongLien, vuaRot = 0, false
			l.mu.Lock()
			l.okCuoi = time.Now()
			l.quaGio = 0
			l.mu.Unlock()
		} else {
			hongLien++
			if hongLien >= ngSoHongCanhTat {
				cho := ch.choMangThuong
				if ch.mangThuong() {
					if !vuaRot {
						l.Close()
						return
					}
					vuaRot, cho = false, ch.choThuLaiSong // mạng vừa có lại giữa lúc đang thử → thử thêm 1 lần rồi mới kết luận
				} else {
					vuaRot = true // mạng của chính máy chủ đang rớt: không phải lỗi đường VPN → giữ đường (giữ IP), chờ rồi thử lại
				}
				hongLien = 1
				thuLai = time.NewTimer(cho)
				thuLaiCh = thuLai.C
				continue
			}
			// 1 lần thử hỏng → thử lại sau 1 giây thay vì đợi hết chu kỳ.
			thuLai = time.NewTimer(ch.choThuLaiSong)
			thuLaiCh = thuLai.C
		}
	}
}

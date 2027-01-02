// nguon.go — chọn ứng viên, đua mở đường VPN Gate, đo tốc độ, kiểm ngầm, dự phòng Tor và canh sống đường VPN.
// 02/01r5 · #173
package main

import (
	"context"
	"errors"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"net/http"
	"net/netip"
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
	ngNguongItMay    = 6
)

var (
	ngTachDua       = 1200 * time.Millisecond
	ngChuKyCanhSong = 45 * time.Second
	ngHanThuSong    = 4 * time.Second
	ngChoThuLaiSong = 1 * time.Second
	ngChuKyXemIm    = 1 * time.Second  // nhịp xem đường có đang « gửi mà không ai trả lời » không
	ngHanIm         = 5 * time.Second  // im chừng này là thử ngay, không đợi hết chu kỳ
	ngGianThuIm     = 10 * time.Second // hai lần thử vì im cách nhau ít nhất chừng này
	ngChoMangThuong = 5 * time.Second  // mạng của chính máy chủ đang rớt → chờ rồi thử lại, giữ nguyên đường ra
	ngMbpsChap      = 1.2
	ngMbpsRatCham   = 0.1 // hết giờ đo mà chưa tải nổi 32 KB (khác với 0 = trang đo không trả lời đúng, chưa rõ nhanh chậm)
	ngChoDuPhong    = 6 * time.Second
	ngHanTorDuPhong = 20 * time.Second
	ngHanDoMbps     = 2500 * time.Millisecond
	ngHanDoCu       = 6 * time.Hour
	ngHanHoiNuoc    = 10 * time.Minute
	ngGianKiemNgam  = 15 * time.Minute
	ngHanKiemMay    = 20 * time.Second
	ngSpeedURL      = "https://speed.cloudflare.com/__down"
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
)

// NguonConf = cấu hình cho nguồn đường ra (VPN Gate + Tor).
type NguonConf struct {
	Dir, Tor       string
	VPNGate, TorOn bool
	ToiDaTor       int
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
	}
	if c.VPNGate {
		n.ds = vgDanhSachMoi(c.Dir, log)
	}
	n.tor = torQuanLyMoi(c.Tor, c.Dir, c.TorOn, c.ToiDaTor, log)
	if n.tor != nil && n.tor.dangBat() {
		n.chayNgam(n.tor.lamNong)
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
		go n.tor.lamMoiNut(ctx, ep)
		n.chayNgam(n.tor.lamNong)
	}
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
	type tongHop struct {
		vpnRanh  int
		vpnNhanh int
		tor      int
		msThat   int
		mbpsDo   []float64
		pingList int
		mbpsList float64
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
			if !now.Before(m.phatDen) {
				t.vpnRanh++
				if m.MbpsThat <= 0 || m.MbpsThat >= ngMbpsChap {
					t.vpnNhanh++
				}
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
		n.ds.mu.Unlock()
	}

	// Ghi mốc có khách vừa hỏi danh sách và tự gọi kiểm ngầm giãn >= 15 phút.
	kichKiem := false
	n.mu.Lock()
	n.hoiNuocCuoi = now
	if coMayVPN && !n.dong && !n.dangKiem && (n.kiemTuDongCuoi.IsZero() || now.Sub(n.kiemTuDongCuoi) >= ngGianKiemNgam) {
		n.kiemTuDongCuoi = now
		kichKiem = true
	}
	n.mu.Unlock()
	if kichKiem {
		n.chayNgam(n.KiemNgam)
	}

	if n.tor != nil && n.tor.dangBat() {
		for cc, so := range n.tor.bangNuoc() {
			if so >= 2 {
				lay(cc).tor = so
			}
		}
	}

	out := make([]NuocTT, 0, len(gop))
	for cc, t := range gop {
		if t.vpnRanh == 0 && t.tor < 2 {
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
		out = append(out, NuocTT{
			CC:   cc,
			Loai: loai,
			VPN:  t.vpnRanh,
			Tor:  t.tor,
			Ms:   ms,
			Mbps: mbps,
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
	return out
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

	ch := make(chan *vgMuc, len(ungVien))
	for _, m := range ungVien {
		ch <- m
	}
	close(ch)

	var wg sync.WaitGroup
	for w := 0; w < ngSongKiemNgam; w++ {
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
				lr.Close()
				loc := strings.ToUpper(strings.TrimSpace(tt.CC))
				if tt.IP == "" {
					n.phatMay(m, errors.New("không lấy được IP ra"))
				} else if loc != "" && loc != ccGoc {
					n.ghiNuocThat(m, tt.IP, loc)
				} else {
					n.ghiThanhCong(m, tt)
				}
			}
		}()
	}
	wg.Wait()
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
	go func() { _ = n.ds.luuTep() }()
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
	if len(ungVien) > ngToiDaThuVPN {
		ungVien = ungVien[:ngToiDaThuVPN]
	}

	// Đua các máy VPN.
	tatCaLoiNhanh := len(ungVien) > 0
	var duPhong LoiRa
	if len(ungVien) > 0 {
		lr, datNguong, biTranhKhiMo, loiNhanh := n.duaVPN(ctx, cc, ungVien, tranh)
		if lr != nil && datNguong {
			return lr, nil
		}
		if lr != nil {
			duPhong = lr
		}
		if biTranhKhiMo {
			coBiTranh = true
		}
		tatCaLoiNhanh = loiNhanh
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

	// Nếu chỉ có dự phòng: ctx khách hết hạn thì trả dự phòng ngay; ngược lại có Tor thì thử Tor (<= 20s) trước.
	if duPhong != nil {
		if ctx.Err() != nil {
			return duPhong, nil
		}
		if n.tor != nil && n.tor.coNuoc(cc) {
			cTor, huyTor := context.WithTimeout(ctx, ngHanTorDuPhong)
			torLR, err := n.tor.mo(cTor, cc, tranh)
			huyTor()
			if err == nil && torLR != nil {
				if torLR.TT().Mbps >= duPhong.TT().Mbps {
					duPhong.Close()
					return torLR, nil
				}
				torLR.Close()
			}
		}
		return duPhong, nil
	}

	if ctx.Err() != nil {
		return nil, loiMa("qua_gio", "Nối lâu quá, thử lại giúp mình.")
	}

	// Dự phòng sang Tor nếu bật và có nút ra cho nước này.
	coTor := n.tor != nil && n.tor.coNuoc(cc)
	var loiTor error
	if coTor {
		lr, err := n.tor.mo(ctx, cc, tranh)
		if err == nil {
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

func (n *nguonThat) duaVPN(ctx context.Context, cc string, ungVien []*vgMuc, tranh map[string]bool) (LoiRa, bool, bool, bool) {
	duaCtx, huyDua := context.WithCancel(ctx)
	defer huyDua()

	type kq struct {
		m   *vgMuc
		lr  LoiRa
		err error
		dur time.Duration
	}
	ch := make(chan kq, len(ungVien))

	dangChay := 0
	keTiep := 0
	batDau := func() {
		if keTiep >= len(ungVien) {
			return
		}
		m := ungVien[keTiep]
		keTiep++
		dangChay++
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
			lr, err := vgMo(duaCtx, &snap)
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

	coBiTranh := false
	tatCaLoiNhanh := true

	for dangChay > 0 || keTiep < len(ungVien) {
		select {
		case <-ctx.Done():
			huyDua()
			xaConLai(dangChay)
			if duPhong != nil {
				return duPhong, false, coBiTranh, false
			}
			return nil, false, coBiTranh, false
		case <-hanDuPhongCh:
			huyDua()
			xaConLai(dangChay)
			return duPhong, false, coBiTranh, false
		case <-tk.C:
			if dangChay < ngToiDaDua && keTiep < len(ungVien) {
				batDau()
			}
		case r := <-ch:
			dangChay--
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
						huyDua()
						xaConLai(dangChay)
						return r.lr, true, coBiTranh, false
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
			// Một máy vừa xong mà chưa có máy đạt ngưỡng → bù ngay máy kế nếu chưa đạt tối đa 4.
			if dangChay < ngToiDaDua && keTiep < len(ungVien) {
				batDau()
			}
		}
	}
	if duPhong != nil {
		return duPhong, false, coBiTranh, false
	}
	return nil, false, coBiTranh, tatCaLoiNhanh
}

// vgMoThat mở kết nối OpenVPN thật và kiểm IP/nước/trễ/tốc độ qua Cloudflare.
func vgMoThat(ctx context.Context, m *vgMuc) (LoiRa, error) {
	if m == nil || m.conf == nil {
		return nil, errors.New("thiếu cấu hình VPN")
	}
	h, err := moHam(ctx, m.conf)
	if err != nil {
		return nil, err
	}
	cl := httpVia(h.net.Dial)
	ip, loc, err := traceVia(ctx, cl)
	if err != nil {
		cl.CloseIdleConnections()
		h.Close()
		return nil, err
	}
	var ms int
	t1 := time.Now()
	if _, _, err2 := traceVia(ctx, cl); err2 == nil {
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
	go lr.vongCanhSong()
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

func (l *vgLoiRa) vongCanhSong() {
	tk := time.NewTicker(ngChuKyCanhSong)
	defer tk.Stop()
	tkIm := time.NewTicker(ngChuKyXemIm)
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
			canThu = time.Since(l.okCuoi) >= ngChuKyCanhSong
			l.mu.Unlock()
		case <-tkIm.C:
			if l.imFn != nil && thuLaiCh == nil && l.imFn() >= ngHanIm && (thuCuoi.IsZero() || time.Since(thuCuoi) >= ngGianThuIm) {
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
		c, cancel := context.WithTimeout(context.Background(), ngHanThuSong)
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
				cho := ngChoMangThuong
				if ngMangThuong() {
					if !vuaRot {
						l.Close()
						return
					}
					vuaRot, cho = false, ngChoThuLaiSong // mạng vừa có lại giữa lúc đang thử → thử thêm 1 lần rồi mới kết luận
				} else {
					vuaRot = true // mạng của chính máy chủ đang rớt: không phải lỗi đường VPN → giữ đường (giữ IP), chờ rồi thử lại
				}
				hongLien = 1
				thuLai = time.NewTimer(cho)
				thuLaiCh = thuLai.C
				continue
			}
			// 1 lần thử hỏng → thử lại sau 1 giây thay vì đợi hết chu kỳ.
			thuLai = time.NewTimer(ngChoThuLaiSong)
			thuLaiCh = thuLai.C
		}
	}
}

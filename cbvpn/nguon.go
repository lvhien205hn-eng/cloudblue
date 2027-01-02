// nguon.go — chọn ứng viên, đua mở đường VPN Gate, dự phòng Tor và canh sống đường VPN.
// 02/01r5 · #173
package main

import (
	"context"
	"errors"
	"fmt"
	"math"
	"math/rand"
	"net"
	"net/netip"
	"sort"
	"strings"
	"sync"
	"time"
)

const (
	ngToiDaDua      = 4
	ngToiDaThuVPN   = 14
	ngPhatAuth      = 10 * time.Minute
	ngPhatLoiGoc    = 30 * time.Minute
	ngPhatLoiToiDa  = 6 * time.Hour
	ngTranMbps      = 50.0
	ngSoQuaGioThu   = 4
	ngSoHongCanhTat = 2
)

var (
	ngTachDua       = 1200 * time.Millisecond
	ngChuKyCanhSong = 45 * time.Second
	ngHanThuSong    = 4 * time.Second
	// vgMo mở 1 máy VPN Gate và kiểm tra IP/nước/trễ; test có thể thay biến này.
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

	mu  sync.Mutex
	rng *rand.Rand
}

var _ Nguon = (*nguonThat)(nil)

func nguonMoi(c NguonConf, log func(string, ...any)) *nguonThat {
	if log == nil {
		log = func(string, ...any) {}
	}
	n := &nguonThat{
		conf: c,
		log:  log,
		rng:  rand.New(rand.NewSource(time.Now().UnixNano())),
	}
	if c.VPNGate {
		n.ds = vgDanhSachMoi(c.Dir, log)
	}
	n.tor = torQuanLyMoi(c.Tor, c.Dir, c.TorOn, c.ToiDaTor, log)
	return n
}

func (n *nguonThat) LamMoi(ctx context.Context, ep bool) {
	if n.ds != nil {
		n.ds.lamMoi(ctx, ep)
	}
	if n.tor != nil && n.tor.dangBat() {
		go n.tor.lamMoiNut(ctx, ep)
	}
}

func (n *nguonThat) Close() {
	if n.tor != nil {
		n.tor.Close()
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

func (n *nguonThat) Nuoc() []NuocTT {
	type tongHop struct {
		vpnTong  int
		vpnRanh  int
		tor      int
		msThat   int
		mbpsThat float64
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
	if n.ds != nil {
		n.ds.mu.Lock()
		for _, m := range n.ds.may {
			cc := m.nuocHieuLuc()
			if len(cc) != 2 {
				continue
			}
			t := lay(cc)
			t.vpnTong++
			if !now.Before(m.phatDen) {
				t.vpnRanh++
			}
			if m.MsThat > 0 && (t.msThat == 0 || m.MsThat < t.msThat) {
				t.msThat = m.MsThat
			}
			if m.MbpsThat > t.mbpsThat {
				t.mbpsThat = m.MbpsThat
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

	if n.tor != nil && n.tor.dangBat() {
		for cc, so := range n.tor.bangNuoc() {
			if so >= 2 {
				lay(cc).tor = so
			}
		}
	}

	out := make([]NuocTT, 0, len(gop))
	for cc, t := range gop {
		if t.vpnTong == 0 && t.tor < 2 {
			continue
		}
		loai := "cham"
		if t.vpnRanh >= 1 {
			loai = "nhanh"
		}
		ms := t.msThat
		if ms == 0 {
			ms = t.pingList
		}
		mbps := t.mbpsThat
		if mbps <= 0 {
			mbps = t.mbpsList
		}
		if mbps > 0 {
			mbps = math.Round(mbps*10) / 10
		}
		out = append(out, NuocTT{
			CC:   cc,
			Loai: loai,
			VPN:  t.vpnTong,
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
	if mb < 1 {
		mb = 1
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
		if m.ThanhCong > 0 && !m.tungLoi {
			hang0 = append(hang0, m)
		} else if !m.tungLoi {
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
	n.ds.mu.Lock()
	m.phatDen = time.Time{}
	m.loiLien = 0
	m.tungLoi = false
	m.ThanhCong = time.Now().Unix()
	if tt.IP != "" {
		m.IPRa = tt.IP
	}
	if tt.CC != "" {
		m.CCThat = strings.ToUpper(tt.CC)
	}
	if tt.Ms > 0 {
		m.MsThat = tt.Ms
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
			n.ds.lamMoi(ctx, false)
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
	if len(ungVien) > 0 {
		lr, biTranhKhiMo, loiNhanh := n.duaVPN(ctx, cc, ungVien, tranh)
		if lr != nil {
			return lr, nil
		}
		if biTranhKhiMo {
			coBiTranh = true
		}
		tatCaLoiNhanh = loiNhanh
	} else {
		tatCaLoiNhanh = false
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

func (n *nguonThat) duaVPN(ctx context.Context, cc string, ungVien []*vgMuc, tranh map[string]bool) (LoiRa, bool, bool) {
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
		go func(m *vgMuc) {
			t0 := time.Now()
			lr, err := vgMo(duaCtx, m)
			ch <- kq{m: m, lr: lr, err: err, dur: time.Since(t0)}
		}(m)
	}

	batDau()
	tk := time.NewTicker(ngTachDua)
	defer tk.Stop()

	coBiTranh := false
	tatCaLoiNhanh := true

	for dangChay > 0 || keTiep < len(ungVien) {
		select {
		case <-ctx.Done():
			huyDua()
			return nil, coBiTranh, false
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
					huyDua()
					// Đóng các đường khác nếu kịp mở xong sau khi đã có máy thắng.
					go func(conLai int) {
						for i := 0; i < conLai; i++ {
							o := <-ch
							if o.lr != nil {
								o.lr.Close()
							}
						}
					}(dangChay)
					return r.lr, coBiTranh, false
				}
			}
			// Một máy vừa trượt → bù ngay máy kế nếu chưa đạt tối đa 4.
			if dangChay < ngToiDaDua && keTiep < len(ungVien) {
				batDau()
			}
		}
	}
	return nil, coBiTranh, tatCaLoiNhanh
}

// vgMoThat mở kết nối OpenVPN thật và kiểm IP/nước/trễ qua Cloudflare trace.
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
	cl.CloseIdleConnections()

	tt := TTLoiRa{
		Loai: "vpn",
		Ten:  "vpn:" + m.IP,
		CC:   strings.ToUpper(strings.TrimSpace(loc)),
		IP:   ip,
		Ms:   ms,
		Tu:   time.Now(),
	}
	return vgLoiRaMoi(h, tt), nil
}

// vgLoiRa bọc *Ham thoả interface LoiRa và tự canh sống.
type vgLoiRa struct {
	h      *Ham
	tt     TTLoiRa
	done   chan struct{}
	doneO  sync.Once
	thuCh  chan struct{}
	mu     sync.Mutex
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
	go lr.vongCanhSong()
	return lr
}

func (l *vgLoiRa) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errKhongDuong
	case <-l.h.ov.Done():
		l.Close()
		return nil, errKhongDuong
	default:
	}

	conn, err := l.h.net.Dial(ctx, host, port)
	if err == nil {
		l.mu.Lock()
		l.okCuoi = time.Now()
		l.quaGio = 0
		l.mu.Unlock()
		return conn, nil
	}

	select {
	case <-l.h.ov.Done():
		l.Close()
		return nil, err
	default:
	}

	// Kiểm tra quá giờ liên tiếp (4 lần không có lần thành công xen giữa → thử canh sống ngay).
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
	return l.h.net.dialUDP(ap)
}

func (l *vgLoiRa) TT() TTLoiRa { return l.tt }

func (l *vgLoiRa) Done() <-chan struct{} { return l.done }

func (l *vgLoiRa) Close() {
	l.doneO.Do(func() {
		close(l.done)
		l.h.Close()
	})
}

func (l *vgLoiRa) vongCanhSong() {
	tk := time.NewTicker(ngChuKyCanhSong)
	defer tk.Stop()
	hongLien := 0
	for {
		canThu := false
		select {
		case <-l.done:
			return
		case <-l.h.ov.Done():
			l.Close()
			return
		case <-l.thuCh:
			canThu = true
		case <-tk.C:
			l.mu.Lock()
			canThu = time.Since(l.okCuoi) >= ngChuKyCanhSong
			l.mu.Unlock()
		}
		if !canThu {
			continue
		}
		c, cancel := context.WithTimeout(context.Background(), ngHanThuSong)
		conn, err := l.h.net.Dial(c, "1.1.1.1", 443)
		cancel()
		if err == nil {
			_ = conn.Close()
			hongLien = 0
			l.mu.Lock()
			l.okCuoi = time.Now()
			l.quaGio = 0
			l.mu.Unlock()
		} else {
			hongLien++
			if hongLien >= ngSoHongCanhTat {
				l.Close()
				return
			}
		}
	}
}

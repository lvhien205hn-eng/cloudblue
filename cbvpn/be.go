// be.go — bể đường ra dùng chung cho nhiều máy khách (02/01r5 · #173).
package main

import (
	"context"
	"errors"
	"net"
	"net/netip"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

const beToiDaMoiNuoc = 12

// beChoNhanh: đã có sẵn đường nhanh cùng nước để dùng chung thì chỉ chờ mở đường riêng chừng này.
const beChoNhanh = 12 * time.Second

// 02/01r7 · #180: hạn riêng cho từng nước trong lựa chọn đặc biệt (XR / XA) và hạn bỏ qua thử lại web Roblox.
var (
	beHanDacBietNhanh = 14 * time.Second
	beHanDacBietTor   = 22 * time.Second
	beHanRbxDat       = 30 * time.Minute
)

// khoaChiNhanh: cờ trong ctx báo cho Nguon.Mo « chỉ nhận đường VPN đạt ngưỡng nhanh » — không lùi sang Tor / đường chậm,
// vì bể đang có sẵn 1 đường nhanh cùng nước còn chỗ: dùng chung đường đó tốt hơn là có IP riêng mà chậm.
type khoaChiNhanh struct{}

func chiNhanh(ctx context.Context) bool { return ctx.Value(khoaChiNhanh{}) != nil }

// khoaBoNuoc: truyền nước cũ cần tránh qua ctx cho lựa chọn ngẫu nhiên (XA) khi đổi IP. 02/01r7 · #180
type khoaBoNuoc struct{}

func voiBoNuoc(ctx context.Context, cc string) context.Context {
	cc = strings.ToUpper(strings.TrimSpace(cc))
	if cc == "" {
		return ctx
	}
	return context.WithValue(ctx, khoaBoNuoc{}, cc)
}

func boNuocTuCtx(ctx context.Context) string {
	if v, ok := ctx.Value(khoaBoNuoc{}).(string); ok {
		return v
	}
	return ""
}

// khoaChiRbx: cờ nội bộ báo layThuong tránh chọn lại đường vừa thử web Roblox không đạt. 02/01r7 · #180
type khoaChiRbx struct{}

func chiRbx(ctx context.Context) bool { return ctx.Value(khoaChiRbx{}) != nil }

// nguonCoRbxMoi cho phép bể hỏi nguồn xem máy VPN tương ứng đã thử đạt web Roblox gần đây hay chưa. 02/01r7 · #180
type nguonCoRbxMoi interface {
	RbxMoiDat(tt TTLoiRa, han time.Duration) bool
}

// Duong là 1 đường ra trong bể, có đếm số máy khách đang dùng.
type Duong struct {
	lr        LoiRa
	be        *Be
	dung      int
	hen       *time.Timer
	chet      int32
	rbxOKLuc  int64 // 02/01r7 · #180: mốc Unix gần nhất đường này đạt web Roblox
	rbxLoiLuc int64 // 02/01r7 · #180: mốc Unix gần nhất đường này không đạt web Roblox
}

func (d *Duong) rbxMoiDat(now time.Time) bool {
	luc := atomic.LoadInt64(&d.rbxOKLuc)
	return luc > 0 && now.Sub(time.Unix(luc, 0)) < beHanRbxDat
}

func (d *Duong) rbxVuaLoi(now time.Time) bool {
	luc := atomic.LoadInt64(&d.rbxLoiLuc)
	return luc > 0 && now.Sub(time.Unix(luc, 0)) < beHanRbxDat
}

func (d *Duong) danhDauRbx(ok bool) {
	now := time.Now().Unix()
	if ok {
		atomic.StoreInt64(&d.rbxOKLuc, now)
		atomic.StoreInt64(&d.rbxLoiLuc, 0)
	} else {
		atomic.StoreInt64(&d.rbxLoiLuc, now)
		atomic.StoreInt64(&d.rbxOKLuc, 0)
	}
}

func (d *Duong) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	return d.lr.Dial(ctx, host, port)
}

func (d *Duong) DialUDP(ap netip.AddrPort) (net.Conn, error) {
	return d.lr.DialUDP(ap)
}

func (d *Duong) TT() TTLoiRa { return d.lr.TT() }

func (d *Duong) Done() <-chan struct{} { return d.lr.Done() }

func (d *Duong) daChet() bool {
	select {
	case <-d.lr.Done():
		return true
	default:
		return atomic.LoadInt32(&d.chet) != 0
	}
}

// Be quản lý các đường ra đang mở; ưu tiên mở đường riêng khi còn dư sức chứa, bí mới dùng chung.
type Be struct {
	nguon    Nguon
	moiHam   int
	toiDaHam int
	nghi     time.Duration // thời gian giữ đường rảnh trước khi đóng (mặc định 120s)

	mu       sync.Mutex
	ds       []*Duong
	dangMo   int
	dangMoCC map[string]int
	moXong   chan struct{} // 02/01r7 · #180: báo khi có đường mở xong / nhả chỗ để lượt đồng thời dùng chung
	daDong   bool
}

func beMoi(ng Nguon, moiHam, toiDaHam int) *Be {
	if moiHam <= 0 {
		moiHam = 3
	}
	if toiDaHam <= 0 {
		toiDaHam = 40
	}
	return &Be{
		nguon:    ng,
		moiHam:   moiHam,
		toiDaHam: toiDaHam,
		nghi:     120 * time.Second,
		dangMoCC: make(map[string]int),
		moXong:   make(chan struct{}),
	}
}

func (b *Be) baoMoXongLocked() {
	if b.moXong != nil {
		close(b.moXong)
		b.moXong = make(chan struct{})
	}
}

// chupTT đọc TT() của mọi đường ngoài khoá b.mu để tránh kẹt khoá chéo với LoiRa.
func (b *Be) chupTT(cu map[*Duong]TTLoiRa) map[*Duong]TTLoiRa {
	b.mu.Lock()
	var can []*Duong
	for _, d := range b.ds {
		if d.daChet() {
			continue
		}
		if cu == nil {
			can = append(can, d)
		} else if _, ok := cu[d]; !ok {
			can = append(can, d)
		}
	}
	b.mu.Unlock()

	if cu == nil {
		cu = make(map[*Duong]TTLoiRa, len(can))
	}
	for _, d := range can {
		cu[d] = d.TT()
	}
	return cu
}

func (b *Be) layTTDayDuLocked(ttMap map[*Duong]TTLoiRa) map[*Duong]TTLoiRa {
	for {
		var thieu []*Duong
		for _, d := range b.ds {
			if d.daChet() {
				continue
			}
			if _, ok := ttMap[d]; !ok {
				thieu = append(thieu, d)
			}
		}
		if len(thieu) == 0 {
			return ttMap
		}
		b.mu.Unlock()
		for _, d := range thieu {
			ttMap[d] = d.TT()
		}
		b.mu.Lock()
	}
}

func (b *Be) chonDuongChungLocked(cc string, tranh map[string]bool, ttMap map[*Duong]TTLoiRa, chiRanh, locRbx bool) *Duong {
	now := time.Now()
	var chon *Duong
	for _, d := range b.ds {
		if d.daChet() {
			continue
		}
		if chiRanh {
			if d.dung != 0 {
				continue
			}
		} else if d.dung >= b.moiHam {
			continue
		}
		if locRbx && d.rbxVuaLoi(now) {
			continue
		}
		tt, ok := ttMap[d]
		if !ok || tt.CC != cc {
			continue
		}
		if tranh != nil && tranh[tt.IP] {
			continue
		}
		// Đường VPN (nhanh) trước, rồi mới tới đường ít người dùng hơn.
		if chon == nil || (tt.Loai == "vpn") != (ttMap[chon].Loai == "vpn") && tt.Loai == "vpn" ||
			(tt.Loai == "vpn") == (ttMap[chon].Loai == "vpn") && d.dung < chon.dung {
			chon = d
		}
	}
	if chon != nil {
		chon.dung++
		if chon.hen != nil {
			chon.hen.Stop()
			chon.hen = nil
		}
	}
	return chon
}

// moMoiLocked giữ 1 chỗ trong bể rồi nhờ nguồn mở đường mới. Vào và ra đều đang giữ b.mu (nhả khoá trong lúc mở).
func (b *Be) moMoiLocked(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	b.dangMo++
	b.dangMoCC[cc]++
	b.mu.Unlock()

	lr, err := b.nguon.Mo(ctx, cc, tranh)

	b.mu.Lock()
	b.dangMo--
	if b.dangMoCC[cc] > 1 {
		b.dangMoCC[cc]--
	} else {
		delete(b.dangMoCC, cc)
	}
	b.baoMoXongLocked()
	return lr, err
}

func loiCoTheGomChung(err error) bool {
	if err == nil {
		return false
	}
	var lm *LoiMa
	if errors.As(err, &lm) {
		switch lm.Ma {
		case "het_may", "het_ip_moi", "qua_gio", "mang":
			return true
		}
		return false
	}
	if errors.Is(err, context.Canceled) {
		return false
	}
	return true
}

// Lay trả về 1 đường ra cho nước cc (hoặc lựa chọn đặc biệt XR / XA) có IP không nằm trong tranh.
// Ưu tiên lấy lại đường rảnh (dung == 0); khi chưa vượt ngưỡng (<75% toiDaHam và <12 đường/nước)
// thì mở đường mới với IP khác các đường cùng nước đang mở; bí hoặc vượt ngưỡng mới dùng chung.
func (b *Be) Lay(ctx context.Context, cc string, tranh map[string]bool) (*Duong, error) {
	cc = strings.ToUpper(strings.TrimSpace(cc))
	if laChonDacBiet(cc) {
		return b.layDacBiet(ctx, cc, tranh)
	}
	return b.layThuong(ctx, cc, tranh)
}

// layDacBiet xử lý lựa chọn nhanh XR (« Vào web Roblox ») và XA (« Ngẫu nhiên ») ngoài khoá b.mu để nhiều khách không khoá nhau. 02/01r7 · #180
func (b *Be) layDacBiet(ctx context.Context, ma string, tranh map[string]bool) (*Duong, error) {
	b.mu.Lock()
	dong := b.daDong
	b.mu.Unlock()
	if dong {
		return nil, loiMa("mang", "Hệ thống đang tắt.")
	}

	boNuoc := boNuocTuCtx(ctx)
	thuTu := b.nguon.ThuTu(ma, boNuoc)
	if len(thuTu) == 0 && boNuoc != "" {
		// Chỉ còn 1 nước thì thôi không bắt buộc tránh nước cũ.
		thuTu = b.nguon.ThuTu(ma, "")
	} else if ma == ccNgauNhien && boNuoc != "" && boNuoc != "VN" {
		// 02/01r7 · #180: nếu mọi nước khác đều không nối được thì thử lại cùng nước (khác IP cũ).
		coBo := false
		for _, x := range thuTu {
			if strings.EqualFold(strings.TrimSpace(x), boNuoc) {
				coBo = true
				break
			}
		}
		if !coBo {
			thuTu = append(append([]string(nil), thuTu...), boNuoc)
		}
	}

	loaiNuoc := make(map[string]string)
	for _, x := range b.nguon.Nuoc() {
		loaiNuoc[strings.ToUpper(x.CC)] = x.Loai
	}

	tranhThu := make(map[string]bool, len(tranh))
	for ip, v := range tranh {
		if v {
			tranhThu[ip] = true
		}
	}

	for _, rawCC := range thuTu {
		if ctx.Err() != nil {
			break
		}
		c := strings.ToUpper(strings.TrimSpace(rawCC))
		if len(c) != 2 || c == "VN" {
			continue
		}
		han := beHanDacBietTor
		if loaiNuoc[c] == "nhanh" {
			han = beHanDacBietNhanh
		}
		baseCtx := ctx
		if ma == ccRoblox {
			baseCtx = context.WithValue(ctx, khoaChiRbx{}, true)
		}
		cCtx, cCancel := context.WithTimeout(baseCtx, han)
		d, err := b.layThuong(cCtx, c, tranhThu)
		if err != nil {
			cCancel()
			continue
		}

		tt := d.TT()
		if strings.EqualFold(strings.TrimSpace(tt.CC), "VN") {
			cCancel()
			if ma == ccRoblox {
				d.danhDauRbx(false)
			}
			b.Tra(d)
			if tt.IP != "" {
				tranhThu[tt.IP] = true
			}
			continue
		}
		if ma != ccRoblox {
			cCancel()
			return d, nil
		}

		daDat := d.rbxMoiDat(time.Now())
		if !daDat {
			if co, ok := b.nguon.(nguonCoRbxMoi); ok && co.RbxMoiDat(tt, beHanRbxDat) {
				daDat = true
			}
		}
		if daDat {
			cCancel()
			return d, nil
		}

		cl := httpVia(d.Dial)
		okRbx := thuRoblox(cCtx, cl)
		cl.CloseIdleConnections()
		cCancel()

		if okRbx {
			d.danhDauRbx(true)
			b.nguon.GhiTrang(tt, "rbx", true)
			return d, nil
		}
		if ctx.Err() == nil {
			d.danhDauRbx(false)
			b.nguon.GhiTrang(tt, "rbx", false)
		}
		b.Tra(d)
		if tt.IP != "" {
			tranhThu[tt.IP] = true
		}
	}

	if errors.Is(ctx.Err(), context.Canceled) {
		return nil, loiMa("mang", "Yêu cầu đã bị huỷ.")
	}
	if errors.Is(ctx.Err(), context.DeadlineExceeded) {
		return nil, loiMa("qua_gio", "Kết nối quá thời gian chờ, vui lòng thử lại.")
	}
	if ma == ccRoblox {
		return nil, loiMa("het_may", "Chưa tìm được IP vào web Roblox, thử lại sau ít phút.")
	}
	return nil, loiMa("het_may", "Chưa nối được, thử lại giúp mình.")
}

func (b *Be) layThuong(ctx context.Context, cc string, tranh map[string]bool) (*Duong, error) {
	locRbx := chiRbx(ctx)
	ttMap := b.chupTT(nil)

	b.mu.Lock()
	var soCC int
	for {
		if b.daDong {
			b.mu.Unlock()
			return nil, loiMa("mang", "Hệ thống đang tắt.")
		}
		ttMap = b.layTTDayDuLocked(ttMap)
		if b.daDong {
			b.mu.Unlock()
			return nil, loiMa("mang", "Hệ thống đang tắt.")
		}

		// 1) Đường rảnh (dung == 0, đang chờ 120 giây) cùng nước và IP hợp lệ → lấy dùng ngay.
		if ranh := b.chonDuongChungLocked(cc, tranh, ttMap, true, locRbx); ranh != nil {
			b.mu.Unlock()
			return ranh, nil
		}

		// Đếm số đường sống toàn bể và số đường của nước cc (kể cả đang mở dở).
		soSong := 0
		soCC = b.dangMoCC[cc]
		for _, d := range b.ds {
			if d.daChet() {
				continue
			}
			soSong++
			if ttMap[d].CC == cc {
				soCC++
			}
		}
		tong := soSong + b.dangMo
		vuotNguong := tong*4 >= b.toiDaHam*3 || soCC >= beToiDaMoiNuoc

		// 2) Đã vượt ngưỡng → ưu tiên dùng chung đường cùng nước còn chỗ (kể cả Tor).
		if vuotNguong {
			if chung := b.chonDuongChungLocked(cc, tranh, ttMap, false, locRbx); chung != nil {
				b.mu.Unlock()
				return chung, nil
			}
		}

		// 3) Chưa có đường phù hợp (hoặc chưa vượt ngưỡng để mở IP riêng) → giữ 1 chỗ rồi mở đường mới.
		if tong >= b.toiDaHam {
			// Hết hạn mức tổng → thử lần cuối dùng chung đường cùng nước còn chỗ.
			if chung := b.chonDuongChungLocked(cc, tranh, ttMap, false, locRbx); chung != nil {
				b.mu.Unlock()
				return chung, nil
			}
			// 02/01r7 · #180: đang có đường mở dở chiếm hạn mức tổng → chờ 1 lượt mở xong rồi thử dùng chung / mở mới.
			if b.dangMo > 0 {
				ch := b.moXong
				b.mu.Unlock()
				select {
				case <-ch:
					b.mu.Lock()
					continue
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}
			b.mu.Unlock()
			return nil, loiMa("het_may", "Đã đạt giới hạn số đường ra đang mở, vui lòng thử lại sau.")
		}
		break
	}

	// Gom tranh của người gọi + IP của mọi đường cùng nước đang mở để mở ra IP khác nhau.
	tranhMo := make(map[string]bool, len(tranh)+soCC)
	nhanhChung := false // có đường VPN nhanh cùng nước còn chỗ → chỉ mở đường riêng khi nó cũng nhanh
	now := time.Now()
	for ip, v := range tranh {
		if v {
			tranhMo[ip] = true
		}
	}
	for _, d := range b.ds {
		if d.daChet() {
			continue
		}
		tt := ttMap[d]
		if tt.CC == cc && tt.IP != "" {
			tranhMo[tt.IP] = true
		}
		if tt.CC == cc && tt.Loai == "vpn" && d.dung < b.moiHam && !tranh[tt.IP] && !(locRbx && d.rbxVuaLoi(now)) {
			nhanhChung = true
		}
	}

	var lr LoiRa
	var err error
	if nhanhChung {
		cNhanh, huy := context.WithTimeout(context.WithValue(ctx, khoaChiNhanh{}, true), beChoNhanh)
		lr, err = b.moMoiLocked(cNhanh, cc, tranhMo)
		huy()
	} else {
		lr, err = b.moMoiLocked(ctx, cc, tranhMo)
	}
	if err != nil && !b.daDong && loiCoTheGomChung(err) {
		// Mở mới không được vì het_may / het_ip_moi / qua_gio / mang → thử dùng chung đường cùng nước còn chỗ.
		ttMap = b.layTTDayDuLocked(ttMap)
		if !b.daDong {
			if chung := b.chonDuongChungLocked(cc, tranh, ttMap, false, locRbx); chung != nil {
				b.mu.Unlock()
				return chung, nil
			}
			if nhanhChung && ctx.Err() == nil {
				// Đường nhanh định dùng chung vừa chết / vừa đầy → mở như thường (kể cả Tor).
				lr, err = b.moMoiLocked(ctx, cc, tranhMo)
			}
		}
	}
	if err != nil {
		b.mu.Unlock()
		return nil, err
	}
	if b.daDong {
		b.mu.Unlock()
		lr.Close()
		return nil, loiMa("mang", "Hệ thống đang tắt.")
	}
	d := &Duong{
		lr:   lr,
		be:   b,
		dung: 1,
	}
	b.ds = append(b.ds, d)
	b.mu.Unlock()

	// Theo dõi khi đường tự chết để dọn khỏi bể ngay.
	go func(duong *Duong) {
		<-duong.lr.Done()
		atomic.StoreInt32(&duong.chet, 1)
		b.mu.Lock()
		if duong.hen != nil {
			duong.hen.Stop()
			duong.hen = nil
		}
		b.xoaKhoiDSLocked(duong)
		b.mu.Unlock()
	}(d)

	return d, nil
}

// Tra trả lại đường sau khi máy khách không còn dùng nữa.
// Nếu không còn ai dùng → giữ tối đa b.nghi (120 giây) rồi đóng.
func (b *Be) Tra(d *Duong) {
	if d == nil {
		return
	}
	b.mu.Lock()
	if d.dung > 0 {
		d.dung--
	}
	b.baoMoXongLocked()
	if d.dung > 0 {
		b.mu.Unlock()
		return
	}
	if b.daDong || d.daChet() {
		if d.hen != nil {
			d.hen.Stop()
			d.hen = nil
		}
		b.xoaKhoiDSLocked(d)
		b.mu.Unlock()
		d.lr.Close()
		return
	}
	if d.hen != nil {
		d.hen.Stop()
	}
	nghi := b.nghi
	d.hen = time.AfterFunc(nghi, func() {
		b.mu.Lock()
		if d.dung > 0 {
			b.mu.Unlock()
			return
		}
		d.hen = nil
		b.xoaKhoiDSLocked(d)
		b.mu.Unlock()
		d.lr.Close()
	})
	b.mu.Unlock()
}

func (b *Be) xoaKhoiDSLocked(target *Duong) {
	for i, x := range b.ds {
		if x == target {
			b.ds = append(b.ds[:i], b.ds[i+1:]...)
			b.baoMoXongLocked()
			return
		}
	}
}

// SoHam trả về số đường ra đang mở trong bể.
func (b *Be) SoHam() int {
	b.mu.Lock()
	defer b.mu.Unlock()
	n := 0
	for _, d := range b.ds {
		if !d.daChet() {
			n++
		}
	}
	return n
}

// Close đóng toàn bộ đường trong bể.
func (b *Be) Close() {
	b.mu.Lock()
	if b.daDong {
		b.mu.Unlock()
		return
	}
	b.daDong = true
	b.baoMoXongLocked()
	ds := b.ds
	b.ds = nil
	for _, d := range ds {
		if d.hen != nil {
			d.hen.Stop()
			d.hen = nil
		}
	}
	b.mu.Unlock()
	for _, d := range ds {
		d.lr.Close()
	}
}

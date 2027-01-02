// be.go — bể đường ra dùng chung cho nhiều máy khách (02/01r5 · #173).
package main

import (
	"context"
	"net"
	"net/netip"
	"strings"
	"sync"
	"time"
)

// Duong là 1 đường ra trong bể, có đếm số máy khách đang dùng.
type Duong struct {
	lr   LoiRa
	tt   TTLoiRa
	be   *Be
	dung int
	hen  *time.Timer
	chet bool
}

func (d *Duong) Dial(ctx context.Context, host string, port uint16) (net.Conn, error) {
	return d.lr.Dial(ctx, host, port)
}

func (d *Duong) DialUDP(ap netip.AddrPort) (net.Conn, error) {
	return d.lr.DialUDP(ap)
}

func (d *Duong) TT() TTLoiRa { return d.tt }

func (d *Duong) Done() <-chan struct{} { return d.lr.Done() }

func (d *Duong) daChet() bool {
	select {
	case <-d.lr.Done():
		return true
	default:
		return d.chet
	}
}

// Be quản lý các đường ra đang mở; nhiều máy cùng nước có thể dùng chung 1 đường VPN.
type Be struct {
	nguon    Nguon
	moiHam   int
	toiDaHam int
	nghi     time.Duration // thời gian giữ đường rảnh trước khi đóng (mặc định 120s)

	mu     sync.Mutex
	ds     []*Duong
	dangMo int
	daDong bool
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
	}
}

// Lay trả về 1 đường ra cho nước cc có IP không nằm trong tranh.
// Nếu có đường VPN cùng nước đang mở còn chỗ và IP hợp lệ → dùng ngay;
// ngược lại mở đường mới qua nguon.Mo (không giữ khoá trong lúc chờ mạng).
func (b *Be) Lay(ctx context.Context, cc string, tranh map[string]bool) (*Duong, error) {
	cc = strings.ToUpper(strings.TrimSpace(cc))

	b.mu.Lock()
	if b.daDong {
		b.mu.Unlock()
		return nil, loiMa("mang", "Hệ thống đang tắt.")
	}

	// Tìm đường VPN đang mở cùng nước còn chỗ và không trùng IP cần tránh.
	var chon *Duong
	for _, d := range b.ds {
		if d.tt.CC != cc || d.tt.Loai == "tor" || d.daChet() {
			continue
		}
		if d.dung >= b.moiHam {
			continue
		}
		if tranh != nil && tranh[d.tt.IP] {
			continue
		}
		if chon == nil || d.dung < chon.dung {
			chon = d
		}
	}
	if chon != nil {
		chon.dung++
		if chon.hen != nil {
			chon.hen.Stop()
			chon.hen = nil
		}
		b.mu.Unlock()
		return chon, nil
	}

	// Không có đường dùng lại → giữ 1 chỗ rồi mở đường mới ngoài khoá.
	if len(b.ds)+b.dangMo >= b.toiDaHam {
		b.mu.Unlock()
		return nil, loiMa("het_may", "Đã đạt giới hạn số đường ra đang mở, vui lòng thử lại sau.")
	}
	b.dangMo++
	b.mu.Unlock()

	lr, err := b.nguon.Mo(ctx, cc, tranh)

	b.mu.Lock()
	b.dangMo--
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
		tt:   lr.TT(),
		be:   b,
		dung: 1,
	}
	b.ds = append(b.ds, d)
	b.mu.Unlock()

	// Theo dõi khi đường tự chết để dọn khỏi bể ngay.
	go func(duong *Duong) {
		<-duong.lr.Done()
		b.mu.Lock()
		duong.chet = true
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

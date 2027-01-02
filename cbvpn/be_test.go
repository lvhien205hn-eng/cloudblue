package main

import (
	"context"
	"math/rand"
	"sync"
	"testing"
	"time"
)

// beNguonThu = nguồn giả cho bể: ghi lại mỗi lần được gọi có cờ « chỉ nhanh » không, trả lời theo hàm cho sẵn.
type beNguonThu struct {
	mu   sync.Mutex
	goi  []bool
	traL func(lan int, nhanh bool, tranh map[string]bool) (LoiRa, error)
}

func (n *beNguonThu) Nuoc() []NuocTT { return nil }
func (n *beNguonThu) Mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	n.mu.Lock()
	n.goi = append(n.goi, chiNhanh(ctx))
	lan := len(n.goi)
	n.mu.Unlock()
	return n.traL(lan, chiNhanh(ctx), tranh)
}
func (n *beNguonThu) LamMoi(context.Context, bool) {}
func (n *beNguonThu) TT() map[string]any           { return nil }
func (n *beNguonThu) Close()                       {}

func beLoiRa(loai, cc, ip string, mbps float64) *ngLoiRaGia {
	l := ngLoiRaGiaMbps(cc, ip, 50, mbps)
	l.tt.Loai = loai
	return l
}

func TestBeUuTienDungChungDuongNhanhHonMoDuongCham(t *testing.T) {
	ctx := context.Background()
	het := loiMa("het_may", "hết")

	// 1) Chưa có đường nào → không gắn cờ. Có đường VPN nhanh còn chỗ → gắn cờ; nguồn không có thêm đường nhanh → dùng chung.
	nhanh := beLoiRa("vpn", "JP", "1.1.1.1", 20)
	ng := &beNguonThu{traL: func(lan int, n bool, _ map[string]bool) (LoiRa, error) {
		if lan == 1 {
			return nhanh, nil
		}
		return nil, het
	}}
	be := beMoi(ng, 3, 20)
	d1, err := be.Lay(ctx, "JP", nil)
	if err != nil {
		t.Fatal(err)
	}
	d2, err := be.Lay(ctx, "JP", nil)
	if err != nil || d2 != d1 || d1.dung != 2 {
		t.Fatalf("phải dùng chung đường nhanh: err=%v chung=%v", err, d2 == d1)
	}
	if len(ng.goi) != 2 || ng.goi[0] || !ng.goi[1] {
		t.Fatalf("cờ chỉ nhanh sai: %v", ng.goi)
	}

	// 2) Khách đòi IP khác đường nhanh đang có → không tính là dùng chung được → mở như thường (không cờ).
	tor := beLoiRa("tor", "JP", "2.2.2.2", 5)
	ng.traL = func(int, bool, map[string]bool) (LoiRa, error) { return tor, nil }
	d3, err := be.Lay(ctx, "JP", map[string]bool{"1.1.1.1": true})
	if err != nil || d3.TT().IP != "2.2.2.2" || ng.goi[2] {
		t.Fatalf("đòi IP khác: err=%v goi=%v", err, ng.goi)
	}

	// 3) Nguồn mở được đường nhanh riêng → lấy đường riêng chứ không dùng chung.
	nhanh2 := beLoiRa("vpn", "JP", "3.3.3.3", 15)
	ng.traL = func(_ int, n bool, tranh map[string]bool) (LoiRa, error) {
		if !n || !tranh["1.1.1.1"] || !tranh["2.2.2.2"] {
			t.Errorf("phải có cờ + tránh IP đang mở: %v %v", n, tranh)
		}
		return nhanh2, nil
	}
	d4, err := be.Lay(ctx, "JP", nil)
	if err != nil || d4.TT().IP != "3.3.3.3" {
		t.Fatalf("đường riêng nhanh: %v", err)
	}

	// 4) Dùng chung: có cả Tor (ít người) lẫn VPN → chọn VPN.
	ng.traL = func(int, bool, map[string]bool) (LoiRa, error) { return nil, het }
	d5, err := be.Lay(ctx, "JP", nil)
	if err != nil || d5.TT().Loai != "vpn" {
		t.Fatalf("phải ưu tiên VPN: %v %v", err, d5)
	}
	be.Close()
}

func TestBeDuongNhanhChetGiuaChungThiMoNhuThuong(t *testing.T) {
	ctx := context.Background()
	nhanh := beLoiRa("vpn", "JP", "1.1.1.1", 20)
	tor := beLoiRa("tor", "JP", "9.9.9.9", 6)
	ng := &beNguonThu{}
	ng.traL = func(lan int, n bool, _ map[string]bool) (LoiRa, error) {
		switch {
		case lan == 1:
			return nhanh, nil
		case n:
			nhanh.Close() // đường nhanh chết đúng lúc đang tìm đường riêng
			time.Sleep(50 * time.Millisecond)
			return nil, loiMa("het_may", "hết")
		}
		return tor, nil
	}
	be := beMoi(ng, 3, 20)
	defer be.Close()
	if _, err := be.Lay(ctx, "JP", nil); err != nil {
		t.Fatal(err)
	}
	d, err := be.Lay(ctx, "JP", nil)
	if err != nil || d.TT().Loai != "tor" {
		t.Fatalf("phải mở lại như thường: %v", err)
	}
	if len(ng.goi) != 3 || !ng.goi[1] || ng.goi[2] {
		t.Fatalf("thứ tự gọi sai: %v", ng.goi)
	}
	be.mu.Lock()
	mo, cc := be.dangMo, len(be.dangMoCC)
	be.mu.Unlock()
	if mo != 0 || cc != 0 {
		t.Fatalf("đếm đường đang mở bị lệch: %d %d", mo, cc)
	}
}

// Có cờ « chỉ nhanh »: nguồn không trả đường chậm (và đóng nó lại), không đụng tới Tor; không có cờ thì vẫn trả đường chậm như cũ.
func TestNguonChiNhanhKhongTraDuongCham(t *testing.T) {
	cuMo, cuTach, cuCho := vgMo, ngTachDua, ngChoDuPhong
	defer func() { vgMo, ngTachDua, ngChoDuPhong = cuMo, cuTach, cuCho }()
	ngTachDua, ngChoDuPhong = 10*time.Millisecond, 60*time.Millisecond

	ng := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true}, nil)
	defer ng.Close()
	ng.ds.gopDanhSach([]*vgMay{ngTaoMay("198.51.30.1", "JP", 20, 30)}, time.Now())
	var mu sync.Mutex
	var cac []*ngLoiRaGia
	vgMo = func(context.Context, *vgMuc) (LoiRa, error) {
		g := ngLoiRaGiaMbps("JP", "198.51.30.1", 30, 0.5)
		mu.Lock()
		cac = append(cac, g)
		mu.Unlock()
		return g, nil
	}
	_, err := ng.Mo(context.WithValue(context.Background(), khoaChiNhanh{}, true), "JP", nil)
	if lm, ok := err.(*LoiMa); !ok || lm.Ma != "het_may" {
		t.Fatalf("phải báo het_may, nhận %v", err)
	}
	mu.Lock()
	if len(cac) != 1 || !cac[0].daBiDong() {
		t.Fatalf("đường chậm phải được đóng lại")
	}
	mu.Unlock()
	lr, err := ng.Mo(context.Background(), "JP", nil)
	if err != nil || lr.TT().Mbps != 0.5 {
		t.Fatalf("không cờ thì vẫn phải trả đường chậm: %v", err)
	}
	lr.Close()
}

// Trang nào về trước thì dùng ngay: khách chọn nước lần đầu không phải chờ trang chậm nhất.
func TestChoCoTraVeNgayKhiCoPhanDau(t *testing.T) {
	cu := vgTaiNguon
	defer func() { vgTaiNguon = cu }()
	nha := make(chan struct{})
	vgTaiNguon = func(_ context.Context, _ *rand.Rand, nhan func([]*vgMay)) ([]*vgMay, error) {
		dau := []*vgMay{ngTaoMay("198.51.90.1", "JP", 20, 10)}
		nhan(dau)
		<-nha
		return append(dau, ngTaoMay("198.51.90.2", "KR", 20, 10)), nil
	}
	d := vgDanhSachMoi(t.TempDir(), nil)
	t0 := time.Now()
	d.choCo(context.Background())
	if dt := time.Since(t0); dt > 600*time.Millisecond {
		t.Fatalf("chờ quá lâu: %v", dt)
	}
	d.mu.Lock()
	n := len(d.may)
	d.mu.Unlock()
	if n != 1 {
		t.Fatalf("phải có ngay 1 máy, có %d", n)
	}
	close(nha)
	for i := 0; i < 100; i++ {
		d.mu.Lock()
		n = len(d.may)
		tai := d.dangTai
		d.mu.Unlock()
		if n == 2 && !tai {
			break
		}
		time.Sleep(10 * time.Millisecond)
	}
	if n != 2 {
		t.Fatalf("phần sau phải được gộp thêm, có %d", n)
	}
	d.dongLuu()
}

func (n *beNguonThu) ThuTu(ma, boNuoc string) []string           { return nil }
func (n *beNguonThu) GhiTrang(tt TTLoiRa, trang string, ok bool) {}

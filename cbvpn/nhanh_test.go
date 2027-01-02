// nhanh_test.go — kiểm thử hạn riêng từng máy VPN và chạy đua Tor sớm (03/01r1).
package main

import (
	"bytes"
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/binary"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"math/big"
	"net"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// nhanhLuuBien lưu toàn bộ biến mức gói hay thay trong bài kiểm và trả hàm khôi phục cho defer. 03/01r1
func nhanhLuuBien() func() {
	cuVgMo := vgMo
	cuTorCoNuoc := torCoNuoc
	cuTorMo := torMo
	cuHanNoi := ngHanNoiMay
	cuHanIP := ngHanHoiIP
	cuTreTor := ngTreTorDua
	cuTreTorNhieu := ngTreTorDuaNhieu
	cuNghiChet := ngHanNghiChet
	cuTreNghiNgo := ngTreNghiNgo
	cuToiDaDuaTong := ngToiDaDuaTong
	cuTach := ngTachDua
	cuChoDP := ngChoDuPhong
	cuHanTorDP := ngHanTorDuPhong
	cuTamDuoc := ngMbpsTamDuoc
	cuGianKiem := ngGianKiemNgam
	cuGianLuu := vgGianLuu
	return func() {
		vgMo = cuVgMo
		torCoNuoc = cuTorCoNuoc
		torMo = cuTorMo
		ngHanNoiMay = cuHanNoi
		ngHanHoiIP = cuHanIP
		ngTreTorDua = cuTreTor
		ngTreTorDuaNhieu = cuTreTorNhieu
		ngHanNghiChet = cuNghiChet
		ngTreNghiNgo = cuTreNghiNgo
		ngToiDaDuaTong = cuToiDaDuaTong
		ngTachDua = cuTach
		ngChoDuPhong = cuChoDP
		ngHanTorDuPhong = cuHanTorDP
		ngMbpsTamDuoc = cuTamDuoc
		ngGianKiemNgam = cuGianKiem
		vgGianLuu = cuGianLuu
	}
}

func nhanhLoiRaTor(cc, ip string, mbps float64) *ngLoiRaGia {
	return &ngLoiRaGia{
		tt:   TTLoiRa{Loai: "tor", Ten: "tor:" + cc, CC: cc, IP: ip, Ms: 60, Mbps: mbps, Tu: time.Now()},
		done: make(chan struct{}),
	}
}

func nhanhTaoNguon(t *testing.T, mays ...*vgMay) *nguonThat {
	t.Helper()
	ng := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	ng.mu.Lock()
	ng.kiemTuDongCuoi = time.Now() // chặn Nuoc() kích KiemNgam ngầm trong bài kiểm
	ng.mu.Unlock()
	if len(mays) > 0 {
		ng.ds.gopDanhSach(mays, time.Now())
	}
	return ng
}

// 1. 1 máy VPN chết (mô phỏng hạn riêng như vgMoThat), không Tor → trả het_may trong khoảng hạn riêng, máy bị phạt và Nuoc() bỏ nước đó.
func TestNhanh1MayVPNChetKhongTor(t *testing.T) {
	defer nhanhLuuBien()()
	ngHanNoiMay = 100 * time.Millisecond
	ngTachDua = 30 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.101.1", "SG", 25, 30))
	defer ng.Close()

	torCoNuoc = func(*torQuanLy, string) bool { return false }
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		c, huy := context.WithTimeout(ctx, ngHanNoiMay)
		defer huy()
		<-c.Done()
		return nil, c.Err()
	}

	ctx, huy := context.WithTimeout(context.Background(), 4*time.Second)
	defer huy()

	t0 := time.Now()
	_, err := ng.Mo(ctx, "SG", nil)
	dur := time.Since(t0)

	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("cần mã lỗi het_may, nhận %v", err)
	}
	if dur < 60*time.Millisecond || dur > 1*time.Second {
		t.Fatalf("thời gian thoát phải theo hạn riêng (~100ms), thực tế %v", dur)
	}

	ng.ds.mu.Lock()
	m := ng.ds.may["198.51.101.1"]
	phatDen := m.phatDen
	ng.ds.mu.Unlock()
	if !time.Now().Before(phatDen) {
		t.Fatalf("máy chết phải bị phạt (phatDen ở tương lai), nhận %v", phatDen)
	}

	for _, x := range ng.Nuoc() {
		if x.CC == "SG" {
			t.Fatalf("SG không còn máy rảnh và không có Tor thì Nuoc() không được liệt kê: %+v", x)
		}
	}
}

// 2. VPN chết + Tor mở được: trả đường Tor, tổng thời gian ≈ ngTreTorDua + thời gian Tor, máy VPN chạy quá ngHanNghiChet bị phạt.
func TestNhanh2VPNChetTorMoPhatMay(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 90 * time.Millisecond
	ngHanNghiChet = 120 * time.Millisecond
	ngTachDua = 50 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.102.1", "FR", 30, 30))
	defer ng.Close()

	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "FR" }
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		<-ctx.Done()
		return nil, ctx.Err()
	}
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		select {
		case <-time.After(80 * time.Millisecond):
			return nhanhLoiRaTor(cc, "185.220.101.2", 2.0), nil
		case <-ctx.Done():
			return nil, ctx.Err()
		}
	}

	t0 := time.Now()
	lr, err := ng.Mo(context.Background(), "FR", nil)
	dur := time.Since(t0)
	if err != nil {
		t.Fatalf("lẽ ra lấy được đường Tor, nhận lỗi: %v", err)
	}
	defer lr.Close()

	if lr.TT().Loai != "tor" || lr.TT().CC != "FR" {
		t.Fatalf("phải trả đường Tor FR, nhận %+v", lr.TT())
	}
	if dur < 130*time.Millisecond || dur > 900*time.Millisecond {
		t.Fatalf("tổng thời gian phải gần ngTreTorDua + Tor (~170ms), thực tế %v", dur)
	}

	ng.ds.mu.Lock()
	phatDen := ng.ds.may["198.51.102.1"].phatDen
	ng.ds.mu.Unlock()
	if !time.Now().Before(phatDen) {
		t.Fatalf("máy VPN chạy quá ngHanNghiChet phải bị phạt, nhận phatDen=%v", phatDen)
	}
}

// 3. VPN đang chạy + Tor về trước khi máy VPN chạm mốc ngHanNghiChet → không phạt máy VPN.
func TestNhanh3VPNChuaToiHanNghiChetKhongPhat(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 60 * time.Millisecond
	ngHanNghiChet = 400 * time.Millisecond
	ngTachDua = 50 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.103.1", "FR", 30, 30))
	defer ng.Close()

	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "FR" }
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		<-ctx.Done()
		return nil, ctx.Err()
	}
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		select {
		case <-time.After(40 * time.Millisecond):
			return nhanhLoiRaTor(cc, "185.220.101.3", 2.0), nil
		case <-ctx.Done():
			return nil, ctx.Err()
		}
	}

	lr, err := ng.Mo(context.Background(), "FR", nil)
	if err != nil {
		t.Fatalf("Mo lỗi: %v", err)
	}
	defer lr.Close()
	if lr.TT().Loai != "tor" {
		t.Fatalf("phải trả đường Tor, nhận %+v", lr.TT())
	}

	ng.ds.mu.Lock()
	phatDen := ng.ds.may["198.51.103.1"].phatDen
	ng.ds.mu.Unlock()
	if !phatDen.IsZero() {
		t.Fatalf("máy VPN chạy chưa tới ngHanNghiChet không được bị phạt, nhận phatDen=%v", phatDen)
	}
}

// 4. VPN xong trước mốc ngTreTorDua → torMo không được gọi lần nào.
func TestNhanh4VPNXongTruocTreTor(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 250 * time.Millisecond
	ngTachDua = 40 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.104.1", "DE", 20, 40))
	defer ng.Close()

	var demTor int32
	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "DE" }
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		atomic.AddInt32(&demTor, 1)
		return nhanhLoiRaTor(cc, "185.220.101.4", 2.0), nil
	}
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		time.Sleep(30 * time.Millisecond)
		return ngLoiRaGiaMbps("DE", m.IP, 20, 5.0), nil
	}

	lr, err := ng.Mo(context.Background(), "DE", nil)
	if err != nil {
		t.Fatalf("Mo lỗi: %v", err)
	}
	defer lr.Close()
	if lr.TT().Loai != "vpn" {
		t.Fatalf("phải trả đường VPN, nhận %+v", lr.TT())
	}
	time.Sleep(60 * time.Millisecond)
	if atomic.LoadInt32(&demTor) != 0 {
		t.Fatalf("VPN xong trước ngTreTorDua thì không được gọi torMo, thực tế gọi %d lần", demTor)
	}
}

// 5. VPN xong sau khi Tor đã bắt đầu → trả VPN, ctx của Tor bị huỷ, đường Tor về muộn bị Close.
func TestNhanh5VPNXongSauKhiTorBatDau(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 50 * time.Millisecond
	ngHanNghiChet = 500 * time.Millisecond
	ngTachDua = 40 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.105.1", "DE", 20, 40))
	defer ng.Close()

	torBatDau := make(chan struct{}, 1)
	torBiHuy := make(chan struct{}, 1)
	torMuon := nhanhLoiRaTor("DE", "185.220.101.5", 3.0)

	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "DE" }
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		select {
		case torBatDau <- struct{}{}:
		default:
		}
		<-ctx.Done()
		select {
		case torBiHuy <- struct{}{}:
		default:
		}
		// Cố tình trả đường về muộn sau khi ctx bị huỷ để kiểm tra không rò đường.
		time.Sleep(30 * time.Millisecond)
		return torMuon, nil
	}
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		select {
		case <-torBatDau:
		case <-ctx.Done():
			return nil, ctx.Err()
		}
		time.Sleep(30 * time.Millisecond)
		return ngLoiRaGiaMbps("DE", m.IP, 25, 6.0), nil
	}

	lr, err := ng.Mo(context.Background(), "DE", nil)
	if err != nil {
		t.Fatalf("Mo lỗi: %v", err)
	}
	defer lr.Close()
	if lr.TT().Loai != "vpn" || lr.TT().IP != "198.51.105.1" {
		t.Fatalf("phải trả VPN thắng cuộc, nhận %+v", lr.TT())
	}

	select {
	case <-torBiHuy:
	case <-time.After(1 * time.Second):
		t.Fatal("ctx của Tor phải bị huỷ khi VPN thắng")
	}

	han := time.Now().Add(1 * time.Second)
	for !torMuon.daBiDong() && time.Now().Before(han) {
		time.Sleep(10 * time.Millisecond)
	}
	if !torMuon.daBiDong() {
		t.Fatal("đường Tor trả về muộn phải được Close, không được rò")
	}
}

// 6. Tor lỗi sớm: nếu VPN xong sau → trả VPN; nếu VPN hết máy → lỗi đúng luật cũ và torMo chỉ gọi 1 lần.
func TestNhanh6TorLoiSom(t *testing.T) {
	t.Run("TorLoiSom_VPNXongSau", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 40 * time.Millisecond
		ngTachDua = 30 * time.Millisecond

		ng := nhanhTaoNguon(t, ngTaoMay("198.51.106.1", "NL", 20, 40))
		defer ng.Close()

		var demTor int32
		torLoiXong := make(chan struct{}, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "NL" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			defer func() {
				select {
				case torLoiXong <- struct{}{}:
				default:
				}
			}()
			return nil, errors.New("tor lỗi tạm")
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			select {
			case <-torLoiXong:
			case <-ctx.Done():
				return nil, ctx.Err()
			}
			time.Sleep(30 * time.Millisecond)
			return ngLoiRaGiaMbps("NL", m.IP, 25, 4.0), nil
		}

		lr, err := ng.Mo(context.Background(), "NL", nil)
		if err != nil {
			t.Fatalf("Tor lỗi sớm nhưng VPN xong sau phải trả VPN, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "vpn" {
			t.Fatalf("sai loại đường ra: %+v", lr.TT())
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("torMo phải gọi đúng 1 lần, thực tế %d", demTor)
		}
	})

	t.Run("TorLoiSom_VPNHetMay", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 40 * time.Millisecond
		ngTachDua = 30 * time.Millisecond

		ng := nhanhTaoNguon(t, ngTaoMay("198.51.106.2", "NL", 20, 40))
		defer ng.Close()

		var demTor int32
		torLoiXong := make(chan struct{}, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "NL" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			defer func() {
				select {
				case torLoiXong <- struct{}{}:
				default:
				}
			}()
			return nil, loiMa("het_ip_moi", "Nước này chưa có IP khác, máy đang giữ IP hiện tại.")
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			select {
			case <-torLoiXong:
			case <-ctx.Done():
				return nil, ctx.Err()
			}
			time.Sleep(30 * time.Millisecond)
			return nil, errors.New("vpn hỏng")
		}

		_, err := ng.Mo(context.Background(), "NL", nil)
		var lm *LoiMa
		if !errors.As(err, &lm) || lm.Ma != "het_ip_moi" {
			t.Fatalf("phải giữ lỗi het_ip_moi từ Tor theo luật cũ, nhận %v", err)
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("sau khi Tor đã lỗi sớm thì không được gọi torMo lần 2, thực tế %d", demTor)
		}
	})

	t.Run("VPNHetMayTruocTorXong_ChoTiepTorDangChay", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 40 * time.Millisecond
		ngTachDua = 25 * time.Millisecond

		ng := nhanhTaoNguon(t, ngTaoMay("198.51.106.3", "NL", 20, 40))
		defer ng.Close()

		var demTor int32
		torBatDau := make(chan struct{}, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "NL" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			select {
			case torBatDau <- struct{}{}:
			default:
			}
			select {
			case <-time.After(90 * time.Millisecond):
				return nhanhLoiRaTor(cc, "185.220.101.6", 2.4), nil
			case <-ctx.Done():
				return nil, ctx.Err()
			}
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			select {
			case <-torBatDau:
			case <-ctx.Done():
				return nil, ctx.Err()
			}
			return nil, errors.New("vpn hỏng sau khi tor đã chạy")
		}

		lr, err := ng.Mo(context.Background(), "NL", nil)
		if err != nil {
			t.Fatalf("VPN hết máy khi Tor đang chạy phải chờ tiếp Tor, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "tor" {
			t.Fatalf("phải nhận đường Tor đang chạy, nhận %+v", lr.TT())
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("không được mở Tor mới lần 2, thực tế gọi %d lần", demTor)
		}
	})

	t.Run("VPNHetMayTruocTreTor_MoTorNgay", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 500 * time.Millisecond
		ngTachDua = 25 * time.Millisecond

		ng := nhanhTaoNguon(t, ngTaoMay("198.51.106.4", "NL", 20, 40))
		defer ng.Close()

		var demTor int32
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "NL" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			return nhanhLoiRaTor(cc, "185.220.101.16", 2.2), nil
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			return nil, errors.New("hỏng ngay")
		}

		t0 := time.Now()
		lr, err := ng.Mo(context.Background(), "NL", nil)
		dur := time.Since(t0)
		if err != nil {
			t.Fatalf("VPN hết máy sớm phải mở Tor ngay, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "tor" {
			t.Fatalf("phải trả đường Tor, nhận %+v", lr.TT())
		}
		if dur >= 350*time.Millisecond {
			t.Fatalf("VPN hết máy trước ngTreTorDua phải mở Tor ngay không đợi mốc 500ms, thực tế %v", dur)
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("torMo phải gọi đúng 1 lần, thực tế %d", demTor)
		}
	})
}

// 7. ctx chiNhanh → không gọi torMo dù chạy lâu hơn ngTreTorDua và VPN đều hỏng.
func TestNhanh7ChiNhanhKhongGoiTor(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 30 * time.Millisecond
	ngTachDua = 20 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.107.1", "US", 20, 40))
	defer ng.Close()

	var demTor int32
	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "US" }
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		atomic.AddInt32(&demTor, 1)
		return nhanhLoiRaTor(cc, "185.220.101.7", 5.0), nil
	}
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		time.Sleep(90 * time.Millisecond)
		return nil, errors.New("hỏng")
	}

	ctx := context.WithValue(context.Background(), khoaChiNhanh{}, true)
	_, err := ng.Mo(ctx, "US", nil)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("chiNhanh hết máy phải trả het_may, nhận %v", err)
	}
	if atomic.LoadInt32(&demTor) != 0 {
		t.Fatalf("ctx chiNhanh không được gọi torMo, thực tế gọi %d lần", demTor)
	}
}

// 8. Dự phòng VPN + Tor (03.01a: Tor không có Mbps; dự phòng < ngMbpsTamDuoc thì lấy Tor, >= ngMbpsTamDuoc thì giữ VPN và đóng Tor).
func TestNhanh8DuPhongVPNVaTor(t *testing.T) {
	for _, tc := range []struct {
		ten      string
		dpMbps   float64
		muonLoai string
	}{
		{"DuPhongRatCham_LayTor", 0.3, "tor"},
		{"DuPhongTamDuoc_GiuVPN", 1.1, "vpn"},
	} {
		tc := tc
		t.Run(tc.ten, func(t *testing.T) {
			defer nhanhLuuBien()()
			ngTreTorDua = 60 * time.Millisecond
			ngChoDuPhong = 400 * time.Millisecond
			ngHanNghiChet = 600 * time.Millisecond
			ngTachDua = 25 * time.Millisecond

			// 2 máy VPN: máy 1 trả dự phòng chậm, máy 2 treo để cuộc đua tiếp tục tới lúc Tor về.
			ng := nhanhTaoNguon(t,
				ngTaoMay("198.51.108.1", "DE", 20, 40),
				ngTaoMay("203.0.113.108", "DE", 25, 40),
			)
			defer ng.Close()
			ng.ds.mu.Lock()
			ng.ds.may["198.51.108.1"].ThanhCong = time.Now().Unix() // ép máy 1 chạy trước
			ng.ds.mu.Unlock()

			dpVPN := ngLoiRaGiaMbps("DE", "198.51.108.1", 40, tc.dpMbps)
			lrTor := nhanhLoiRaTor("DE", "185.220.101.8", 0)

			torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "DE" }
			torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
				select {
				case <-time.After(40 * time.Millisecond):
					return lrTor, nil
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}
			vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
				if m.IP == "198.51.108.1" {
					return dpVPN, nil
				}
				<-ctx.Done()
				return nil, ctx.Err()
			}

			lr, err := ng.Mo(context.Background(), "DE", nil)
			if err != nil {
				t.Fatalf("Mo lỗi: %v", err)
			}
			defer lr.Close()

			if lr.TT().Loai != tc.muonLoai {
				t.Fatalf("muốn loại %s, nhận %+v", tc.muonLoai, lr.TT())
			}
			if tc.muonLoai == "tor" {
				if !dpVPN.daBiDong() {
					t.Fatal("khi chọn Tor phải Close dự phòng VPN")
				}
				if lrTor.daBiDong() {
					t.Fatal("đường Tor được chọn không được bị Close")
				}
			} else {
				if !lrTor.daBiDong() {
					t.Fatal("khi giữ dự phòng VPN >= ngMbpsTamDuoc phải Close đường Tor")
				}
				if dpVPN.daBiDong() {
					t.Fatal("đường dự phòng VPN được chọn không được bị Close")
				}
			}
		})
	}

	// Dự phòng >= ngMbpsTamDuoc hết ngChoDuPhong trước khi Tor xong → trả ngay dự phòng, huỷ Tor, không mở thêm Tor trong Mo.
	t.Run("DuPhongTamDuoc_HetHanChoTraNgayHuyTor", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 30 * time.Millisecond
		ngChoDuPhong = 120 * time.Millisecond
		ngHanNghiChet = 600 * time.Millisecond
		ngTachDua = 20 * time.Millisecond

		ng := nhanhTaoNguon(t,
			ngTaoMay("198.51.108.2", "DE", 20, 40),
			ngTaoMay("203.0.113.109", "DE", 25, 40),
		)
		defer ng.Close()
		ng.ds.mu.Lock()
		ng.ds.may["198.51.108.2"].ThanhCong = time.Now().Unix()
		ng.ds.mu.Unlock()

		var demTor int32
		torBiHuy := make(chan struct{}, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "DE" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			<-ctx.Done()
			select {
			case torBiHuy <- struct{}{}:
			default:
			}
			return nil, ctx.Err()
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			if m.IP == "198.51.108.2" {
				return ngLoiRaGiaMbps("DE", "198.51.108.2", 40, 1.1), nil
			}
			<-ctx.Done()
			return nil, ctx.Err()
		}

		t0 := time.Now()
		lr, err := ng.Mo(context.Background(), "DE", nil)
		dur := time.Since(t0)
		if err != nil {
			t.Fatalf("Mo lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "vpn" || lr.TT().IP != "198.51.108.2" {
			t.Fatalf("phải trả dự phòng VPN 1.1 Mbps, nhận %+v", lr.TT())
		}
		if dur > 800*time.Millisecond {
			t.Fatalf("phải trả ngay khi hết ngChoDuPhong (~120ms), thực tế %v", dur)
		}
		select {
		case <-torBiHuy:
		case <-time.After(1 * time.Second):
			t.Fatal("Tor đang chạy phải bị huỷ khi trả dự phòng >= ngMbpsTamDuoc")
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("không được mở Tor thêm trong Mo, thực tế gọi %d lần", demTor)
		}
	})
}

// 9. ctx khách bị huỷ sớm → trả lỗi ngay, máy không bị phạt, đóng mọi đường về muộn (không rò).
func TestNhanh9CtxKhachHuySom(t *testing.T) {
	defer nhanhLuuBien()()
	ngTreTorDua = 40 * time.Millisecond
	ngHanNghiChet = 500 * time.Millisecond
	ngTachDua = 30 * time.Millisecond

	ng := nhanhTaoNguon(t, ngTaoMay("198.51.109.1", "FR", 20, 40))
	defer ng.Close()

	torBatDau := make(chan struct{}, 1)
	vpnMuon := ngLoiRaGiaMbps("FR", "198.51.109.1", 30, 5.0)
	torMuon := nhanhLoiRaTor("FR", "185.220.101.9", 3.0)

	torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "FR" }
	torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
		select {
		case torBatDau <- struct{}{}:
		default:
		}
		<-ctx.Done()
		time.Sleep(25 * time.Millisecond)
		return torMuon, nil
	}
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		<-ctx.Done()
		time.Sleep(25 * time.Millisecond)
		return vpnMuon, nil
	}

	ctx, huy := context.WithCancel(context.Background())
	go func() {
		<-torBatDau
		time.Sleep(20 * time.Millisecond)
		huy()
	}()

	t0 := time.Now()
	_, err := ng.Mo(ctx, "FR", nil)
	dur := time.Since(t0)

	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "qua_gio" {
		t.Fatalf("ctx bị huỷ phải trả qua_gio, nhận %v", err)
	}
	if dur > 1*time.Second {
		t.Fatalf("ctx bị huỷ phải thoát ngay, thực tế %v", dur)
	}

	ng.ds.mu.Lock()
	phatDen := ng.ds.may["198.51.109.1"].phatDen
	ng.ds.mu.Unlock()
	if !phatDen.IsZero() {
		t.Fatalf("ctx khách bị huỷ trước ngHanNghiChet không được phạt máy, nhận phatDen=%v", phatDen)
	}

	han := time.Now().Add(1 * time.Second)
	for (!vpnMuon.daBiDong() || !torMuon.daBiDong()) && time.Now().Before(han) {
		time.Sleep(10 * time.Millisecond)
	}
	if !vpnMuon.daBiDong() || !torMuon.daBiDong() {
		t.Fatalf("rò đường về muộn: vpnDong=%v torDong=%v", vpnMuon.daBiDong(), torMuon.daBiDong())
	}
}

// nhanhTaoCertGia dựng chứng chỉ tự ký ECDSA trong bộ nhớ cho bài kiểm OpenVPN nội bộ. 03/01r1
func nhanhTaoCertGia(t *testing.T) (tls.Certificate, []byte) {
	t.Helper()
	priv, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	tmpl := &x509.Certificate{
		SerialNumber:          big.NewInt(1),
		Subject:               pkix.Name{CommonName: "cbvpn-test"},
		NotBefore:             time.Now().Add(-time.Hour),
		NotAfter:              time.Now().Add(24 * time.Hour),
		KeyUsage:              x509.KeyUsageDigitalSignature | x509.KeyUsageCertSign,
		ExtKeyUsage:           []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
		BasicConstraintsValid: true,
		IsCA:                  true,
	}
	der, err := x509.CreateCertificate(rand.Reader, tmpl, tmpl, &priv.PublicKey, priv)
	if err != nil {
		t.Fatal(err)
	}
	certPEM := pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der})
	keyDER, err := x509.MarshalECPrivateKey(priv)
	if err != nil {
		t.Fatal(err)
	}
	keyPEM := pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: keyDER})
	kp, err := tls.X509KeyPair(certPEM, keyPEM)
	if err != nil {
		t.Fatal(err)
	}
	return kp, certPEM
}

// nhanhOvCtlConn bọc luồng khung TCP OpenVPN thành net.Conn để chạy tls.Server phía máy chủ giả. 03/01r1
type nhanhOvCtlConn struct {
	raw      net.Conn
	ssid     [8]byte
	csid     [8]byte
	wmu      sync.Mutex
	srvPid   uint32
	rmu      sync.Mutex
	rcond    *sync.Cond
	rbuf     bytes.Buffer
	closed   bool
	dataRecv chan struct{}
}

func nhanhOvCtlMoi(raw net.Conn, ssid, csid [8]byte, dataRecv chan struct{}) *nhanhOvCtlConn {
	c := &nhanhOvCtlConn{
		raw:      raw,
		ssid:     ssid,
		csid:     csid,
		srvPid:   1, // pid 0 đã dùng ở gói opHardServer2
		dataRecv: dataRecv,
	}
	c.rcond = sync.NewCond(&c.rmu)
	return c
}

func (c *nhanhOvCtlConn) writeFrame(pkt []byte) error {
	c.wmu.Lock()
	defer c.wmu.Unlock()
	f := make([]byte, 2+len(pkt))
	binary.BigEndian.PutUint16(f, uint16(len(pkt)))
	copy(f[2:], pkt)
	_, err := c.raw.Write(f)
	return err
}

func (c *nhanhOvCtlConn) sendAck(cpid uint32) {
	b := make([]byte, 0, 22)
	b = append(b, opAck<<3|0)
	b = append(b, c.ssid[:]...)
	b = append(b, 1)
	b = binary.BigEndian.AppendUint32(b, cpid)
	b = append(b, c.csid[:]...)
	_ = c.writeFrame(b)
}

func (c *nhanhOvCtlConn) vongDoc() {
	defer func() {
		c.rmu.Lock()
		c.closed = true
		c.rcond.Broadcast()
		c.rmu.Unlock()
	}()
	var hdr [2]byte
	buf := make([]byte, 8192)
	for {
		if _, err := io.ReadFull(c.raw, hdr[:]); err != nil {
			return
		}
		n := int(binary.BigEndian.Uint16(hdr[:]))
		if n == 0 || n > len(buf) {
			return
		}
		if _, err := io.ReadFull(c.raw, buf[:n]); err != nil {
			return
		}
		pkt := buf[:n]
		op := pkt[0] >> 3
		switch op {
		case opDataV1, opDataV2:
			select {
			case c.dataRecv <- struct{}{}:
			default:
			}
		case opControl:
			if len(pkt) < 14 {
				continue
			}
			na := int(pkt[9])
			off := 10
			if na > 0 {
				off += na*4 + 8
			}
			if len(pkt) < off+4 {
				continue
			}
			cpid := binary.BigEndian.Uint32(pkt[off : off+4])
			c.sendAck(cpid)
			c.rmu.Lock()
			c.rbuf.Write(pkt[off+4:])
			c.rcond.Broadcast()
			c.rmu.Unlock()
		}
	}
}

func (c *nhanhOvCtlConn) Read(p []byte) (int, error) {
	c.rmu.Lock()
	defer c.rmu.Unlock()
	for c.rbuf.Len() == 0 {
		if c.closed {
			return 0, io.EOF
		}
		c.rcond.Wait()
	}
	return c.rbuf.Read(p)
}

func (c *nhanhOvCtlConn) Write(p []byte) (int, error) {
	tong := 0
	for len(p) > 0 {
		k := len(p)
		if k > ctlChunk {
			k = ctlChunk
		}
		c.wmu.Lock()
		pid := c.srvPid
		c.srvPid++
		pkt := make([]byte, 0, 14+k)
		pkt = append(pkt, opControl<<3|0)
		pkt = append(pkt, c.ssid[:]...)
		pkt = append(pkt, 0)
		pkt = binary.BigEndian.AppendUint32(pkt, pid)
		pkt = append(pkt, p[:k]...)
		f := make([]byte, 2+len(pkt))
		binary.BigEndian.PutUint16(f, uint16(len(pkt)))
		copy(f[2:], pkt)
		_, err := c.raw.Write(f)
		c.wmu.Unlock()
		if err != nil {
			return tong, err
		}
		tong += k
		p = p[k:]
	}
	return tong, nil
}

func (c *nhanhOvCtlConn) Close() error                       { return c.raw.Close() }
func (c *nhanhOvCtlConn) LocalAddr() net.Addr                { return c.raw.LocalAddr() }
func (c *nhanhOvCtlConn) RemoteAddr() net.Addr               { return c.raw.RemoteAddr() }
func (c *nhanhOvCtlConn) SetDeadline(t time.Time) error      { return nil }
func (c *nhanhOvCtlConn) SetReadDeadline(t time.Time) error  { return nil }
func (c *nhanhOvCtlConn) SetWriteDeadline(t time.Time) error { return nil }

// nhanhChayMayChuOvpnGia dựng máy chủ OpenVPN TCP tối thiểu hoàn tất bắt tay + PUSH_REPLY trên 127.0.0.1. 03/01r1
func nhanhChayMayChuOvpnGia(t *testing.T, kp tls.Certificate) (port int, dataCh <-chan struct{}, dong func()) {
	t.Helper()
	ln, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	dCh := make(chan struct{}, 1)
	var mu sync.Mutex
	var conns []net.Conn
	var wg sync.WaitGroup

	wg.Add(1)
	go func() {
		defer wg.Done()
		raw, err := ln.Accept()
		if err != nil {
			return
		}
		mu.Lock()
		conns = append(conns, raw)
		mu.Unlock()

		// 1. Đọc gói opHardClient2 đầu tiên để lấy csid.
		var hdr [2]byte
		if _, err := io.ReadFull(raw, hdr[:]); err != nil {
			return
		}
		n := int(binary.BigEndian.Uint16(hdr[:]))
		first := make([]byte, n)
		if _, err := io.ReadFull(raw, first); err != nil || len(first) < 14 {
			return
		}
		var csid, ssid [8]byte
		copy(csid[:], first[1:9])
		_, _ = rand.Read(ssid[:])

		ctl := nhanhOvCtlMoi(raw, ssid, csid, dCh)

		// 2. Gửi opHardServer2 (báo nhận pid=0 của khách + pid=0 của máy chủ).
		hs := make([]byte, 0, 26)
		hs = append(hs, opHardServer2<<3|0)
		hs = append(hs, ssid[:]...)
		hs = append(hs, 1)
		hs = binary.BigEndian.AppendUint32(hs, 0)
		hs = append(hs, csid[:]...)
		hs = binary.BigEndian.AppendUint32(hs, 0)
		if err := ctl.writeFrame(hs); err != nil {
			return
		}

		go ctl.vongDoc()

		// 3. Bắt tay TLS + trao đổi khoá key-method 2 + trả PUSH_REPLY.
		ts := tls.Server(ctl, &tls.Config{Certificates: []tls.Certificate{kp}})
		if err := ts.Handshake(); err != nil {
			return
		}
		// Đọc phần cố định: 4 byte 0 + method(1) + pre(48) + r1(32) + r2(32) = 117 byte.
		fix := make([]byte, 117)
		if _, err := io.ReadFull(ts, fix); err != nil {
			return
		}
		// Đọc 4 chuỗi ovStr: options, user, pass, peer-info.
		for i := 0; i < 4; i++ {
			var sl [2]byte
			if _, err := io.ReadFull(ts, sl[:]); err != nil {
				return
			}
			if l := int(binary.BigEndian.Uint16(sl[:])); l > 0 {
				if _, err := io.ReadFull(ts, make([]byte, l)); err != nil {
					return
				}
			}
		}
		// Gửi lại khoá máy chủ (key-method 2 + r1 + r2 + options rỗng).
		rep := make([]byte, 5+64+2)
		rep[4] = 2
		_, _ = rand.Read(rep[5:69])
		if _, err := ts.Write(rep); err != nil {
			return
		}
		// Đợi PUSH_REQUEST rồi trả PUSH_REPLY.
		buf := make([]byte, 256)
		acc := ""
		for !bytes.Contains([]byte(acc), []byte("PUSH_REQUEST")) {
			m, err := ts.Read(buf)
			if err != nil {
				return
			}
			acc += string(buf[:m])
		}
		_, _ = ts.Write([]byte("PUSH_REPLY,ifconfig 10.8.0.2 10.8.0.1,route-gateway 10.8.0.1,ping 5,ping-restart 30\x00"))
		// Giữ phiên mở tới khi bài kiểm đóng.
		_, _ = io.Copy(io.Discard, ts)
	}()

	return ln.Addr().(*net.TCPAddr).Port, dCh, func() {
		_ = ln.Close()
		mu.Lock()
		for _, c := range conns {
			_ = c.Close()
		}
		mu.Unlock()
		wg.Wait()
	}
}

// 10. Hạn riêng trong vgMoThat (cổng TCP im lặng trên 127.0.0.1) + đường đã nối vẫn sống sau khi ctx con bị huỷ.
func TestNhanh10VgMoThatHanRiengVaCtxConHuyVanSong(t *testing.T) {
	kp, caPEM := nhanhTaoCertGia(t)

	t.Run("VgMoThatHetHanNoiMay", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngHanNoiMay = 130 * time.Millisecond

		// Cổng TCP nhận kết nối rồi im lặng hoàn toàn.
		ln, err := net.Listen("tcp4", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		var mu sync.Mutex
		var conns []net.Conn
		var wg sync.WaitGroup
		wg.Add(1)
		go func() {
			defer wg.Done()
			for {
				c, err := ln.Accept()
				if err != nil {
					return
				}
				mu.Lock()
				conns = append(conns, c)
				mu.Unlock()
			}
		}()
		defer func() {
			_ = ln.Close()
			mu.Lock()
			for _, c := range conns {
				_ = c.Close()
			}
			mu.Unlock()
			wg.Wait()
		}()

		port := ln.Addr().(*net.TCPAddr).Port
		m := &vgMuc{
			IP: "127.0.0.1",
			conf: &OvConf{
				Proto:  "tcp",
				Host:   "127.0.0.1",
				Port:   port,
				Cipher: "AES-128-CBC",
				Auth:   "SHA1",
				CA:     caPEM,
				User:   "vpn",
				Pass:   "vpn",
			},
		}

		ctxKhach, huyKhach := context.WithTimeout(context.Background(), 5*time.Second)
		defer huyKhach()

		t0 := time.Now()
		lr, err := vgMoThat(ctxKhach, m)
		dur := time.Since(t0)
		if lr != nil {
			lr.Close()
		}
		if err == nil {
			t.Fatal("cổng TCP im lặng phải làm vgMoThat trả lỗi")
		}
		if ctxKhach.Err() != nil {
			t.Fatalf("ctx khách lẽ ra vẫn còn sống, nhận %v", ctxKhach.Err())
		}
		if dur < 80*time.Millisecond || dur > 1*time.Second {
			t.Fatalf("vgMoThat phải trả lỗi trong khoảng ngHanNoiMay (~130ms), thực tế %v", dur)
		}
	})

	t.Run("DuongVanSongSauKhiHuyCtxCon", func(t *testing.T) {
		port, dataCh, dongSrv := nhanhChayMayChuOvpnGia(t, kp)
		defer dongSrv()

		conf := &OvConf{
			Proto:  "tcp",
			Host:   "127.0.0.1",
			Port:   port,
			Cipher: "AES-128-CBC",
			Auth:   "SHA1",
			CA:     caPEM,
			User:   "vpn",
			Pass:   "vpn",
		}

		// Tạo ctx con có hạn ngắn như vgMoThat, huỷ ngay sau khi moHam nối xong rồi đợi quá luôn mốc hạn gốc.
		cNoi, huyNoi := context.WithTimeout(context.Background(), 150*time.Millisecond)
		h, err := moHam(cNoi, conf)
		huyNoi()
		if err != nil {
			t.Fatalf("moHam nối tới máy chủ OpenVPN giả thất bại: %v", err)
		}
		defer h.Close()

		time.Sleep(220 * time.Millisecond)
		select {
		case <-h.ov.Done():
			t.Fatalf("đường đã nối bị rớt sau khi huỷ ctx con: %v", h.ov.Err())
		default:
		}
		if h.ov.Err() != nil {
			t.Fatalf("đường vẫn sống không được có lỗi: %v", h.ov.Err())
		}

		// Gửi một gói dữ liệu qua đường hầm sau khi ctx con đã huỷ và xác nhận máy chủ giả nhận được.
		h.ov.sendData(ovPing)
		select {
		case <-dataCh:
		case <-time.After(1 * time.Second):
			t.Fatal("máy chủ OpenVPN giả không nhận được gói dữ liệu sau khi huỷ ctx con")
		}
	})
}

// 11. Mốc lùi mở Tor theo số máy VPN: nước >= ngNguongItMay (6) máy dùng ngTreTorDuaNhieu, ít hơn dùng ngTreTorDua.
func TestNhanh11TreTorTheoSoMayVPN(t *testing.T) {
	taoNhieuMay := func(cc string, so int) []*vgMay {
		out := make([]*vgMay, 0, so)
		for i := 1; i <= so; i++ {
			out = append(out, ngTaoMay(fmt.Sprintf("198.%d.1.1", 50+i), cc, 20+i, 40))
		}
		return out
	}

	t.Run("8MayTreo_TorChiGoiSauTreTorDuaNhieu", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 60 * time.Millisecond
		ngTreTorDuaNhieu = 260 * time.Millisecond
		ngHanNghiChet = 1 * time.Second
		ngTachDua = 15 * time.Millisecond

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 8)...)
		defer ng.Close()

		var t0 time.Time
		torLucCh := make(chan time.Duration, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "JP" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			select {
			case torLucCh <- time.Since(t0):
			default:
			}
			return nhanhLoiRaTor(cc, "185.220.101.11", 3.0), nil
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			<-ctx.Done()
			return nil, ctx.Err()
		}

		t0 = time.Now()
		lr, err := ng.Mo(context.Background(), "JP", nil)
		if err != nil {
			t.Fatalf("Mo lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "tor" {
			t.Fatalf("phải trả đường Tor, nhận %+v", lr.TT())
		}
		select {
		case lucGoi := <-torLucCh:
			if lucGoi < ngTreTorDuaNhieu-10*time.Millisecond {
				t.Fatalf("8 máy VPN treo không được gọi Tor trước ngTreTorDuaNhieu (%v), thực tế gọi ở %v", ngTreTorDuaNhieu, lucGoi)
			}
			if lucGoi > 1*time.Second {
				t.Fatalf("Tor phải được gọi ngay sau ngTreTorDuaNhieu (%v), thực tế %v", ngTreTorDuaNhieu, lucGoi)
			}
		default:
			t.Fatal("torMo không được gọi")
		}
	})

	t.Run("8May_May5XongGiuaHaiMoc_TraVPNKhongGoiTor", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 60 * time.Millisecond
		ngTreTorDuaNhieu = 350 * time.Millisecond
		ngHanNghiChet = 1 * time.Second
		ngTachDua = 10 * time.Millisecond

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 8)...)
		defer ng.Close()

		var demTor int32
		var thuTu int32
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "JP" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			return nhanhLoiRaTor(cc, "185.220.101.12", 3.0), nil
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			k := atomic.AddInt32(&thuTu, 1)
			if k <= 4 {
				return nil, errors.New("4 máy đầu lỗi")
			}
			if k == 5 {
				select {
				case <-time.After(110 * time.Millisecond):
					return ngLoiRaGiaMbps("JP", m.IP, 25, 10.0), nil
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}
			<-ctx.Done()
			return nil, ctx.Err()
		}

		t0 := time.Now()
		lr, err := ng.Mo(context.Background(), "JP", nil)
		dur := time.Since(t0)
		if err != nil {
			t.Fatalf("Mo lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "vpn" {
			t.Fatalf("phải trả đường VPN từ máy thứ 5, nhận %+v", lr.TT())
		}
		if dur < ngTreTorDua || dur >= ngTreTorDuaNhieu {
			t.Fatalf("máy 5 phải xong trong khoảng (%v, %v), thực tế %v", ngTreTorDua, ngTreTorDuaNhieu, dur)
		}
		time.Sleep(40 * time.Millisecond)
		if atomic.LoadInt32(&demTor) != 0 {
			t.Fatalf("máy VPN thứ 5 xong trước ngTreTorDuaNhieu thì không được gọi Tor, thực tế gọi %d lần", demTor)
		}
	})

	t.Run("3MayTreo_TorGoiOMocTreTorDua", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 70 * time.Millisecond
		ngTreTorDuaNhieu = 500 * time.Millisecond
		ngHanNghiChet = 1 * time.Second
		ngTachDua = 15 * time.Millisecond

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 3)...)
		defer ng.Close()

		var t0 time.Time
		torLucCh := make(chan time.Duration, 1)
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "JP" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			select {
			case torLucCh <- time.Since(t0):
			default:
			}
			return nhanhLoiRaTor(cc, "185.220.101.13", 3.0), nil
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			<-ctx.Done()
			return nil, ctx.Err()
		}

		t0 = time.Now()
		lr, err := ng.Mo(context.Background(), "JP", nil)
		if err != nil {
			t.Fatalf("Mo lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "tor" {
			t.Fatalf("phải trả đường Tor, nhận %+v", lr.TT())
		}
		select {
		case lucGoi := <-torLucCh:
			if lucGoi < ngTreTorDua-10*time.Millisecond || lucGoi >= ngTreTorDuaNhieu/2 {
				t.Fatalf("3 máy VPN treo phải gọi Tor ở mốc ngTreTorDua (%v), thực tế %v", ngTreTorDua, lucGoi)
			}
		default:
			t.Fatal("torMo không được gọi")
		}
	})

	t.Run("8MayLoiNhanhHet_MoTorNgay", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTreTorDua = 300 * time.Millisecond
		ngTreTorDuaNhieu = 2 * time.Second
		ngTachDua = 15 * time.Millisecond

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 8)...)
		defer ng.Close()

		var demTor int32
		torCoNuoc = func(_ *torQuanLy, cc string) bool { return cc == "JP" }
		torMo = func(_ *torQuanLy, ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			atomic.AddInt32(&demTor, 1)
			return nhanhLoiRaTor(cc, "185.220.101.14", 3.0), nil
		}
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			return nil, errors.New("hỏng ngay")
		}

		t0 := time.Now()
		lr, err := ng.Mo(context.Background(), "JP", nil)
		dur := time.Since(t0)
		if err != nil {
			t.Fatalf("8 máy lỗi nhanh hết phải mở Tor ngay, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "tor" {
			t.Fatalf("phải trả đường Tor, nhận %+v", lr.TT())
		}
		if dur >= ngTreTorDua {
			t.Fatalf("8 máy lỗi nhanh hết phải mở Tor ngay không đợi ngTreTorDuaNhieu, thực tế %v", dur)
		}
		if atomic.LoadInt32(&demTor) != 1 {
			t.Fatalf("torMo phải gọi đúng 1 lần, thực tế %d", demTor)
		}
	})
}

// 12. Máy VPN chạy quá ngTreNghiNgo coi là nghi chết: gọi thêm máy mới không đợi hết hạn, không vượt ngToiDaDuaTong, máy nghi chết thành công vẫn dùng.
func TestNhanh12MayNghiChetMoThemMayMoi(t *testing.T) {
	taoNhieuMay := func(cc string, so int) []*vgMay {
		out := make([]*vgMay, 0, so)
		for i := 1; i <= so; i++ {
			out = append(out, ngTaoMay(fmt.Sprintf("198.%d.2.1", 60+i), cc, 20+i, 40))
		}
		return out
	}

	t.Run("4MayDauTreo_May5ThanhCongNhanh", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTachDua = 30 * time.Millisecond
		ngTreNghiNgo = 90 * time.Millisecond
		ngHanNghiChet = 600 * time.Millisecond
		const hanTreo = 800 * time.Millisecond

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 6)...)
		defer ng.Close()

		torCoNuoc = func(*torQuanLy, string) bool { return false }
		var thuTu int32
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			k := atomic.AddInt32(&thuTu, 1)
			if k == 5 {
				return ngLoiRaGiaMbps("JP", m.IP, 20, 8.0), nil
			}
			select {
			case <-time.After(hanTreo):
				return nil, context.DeadlineExceeded
			case <-ctx.Done():
				return nil, ctx.Err()
			}
		}

		t0 := time.Now()
		lr, err := ng.Mo(context.Background(), "JP", nil)
		dur := time.Since(t0)
		if err != nil {
			t.Fatalf("lẽ ra máy thứ 5 thành công nhanh, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if lr.TT().Loai != "vpn" {
			t.Fatalf("phải trả đường VPN, nhận %+v", lr.TT())
		}
		if dur >= 3*ngTreNghiNgo {
			t.Fatalf("phải có kết quả trước 3 × ngTreNghiNgo (%v) thay vì chờ máy treo (%v), thực tế %v", 3*ngTreNghiNgo, hanTreo, dur)
		}

		// Không phạt sớm máy nghi chết trước ngHanNghiChet.
		ng.ds.mu.Lock()
		for _, m := range ng.ds.may {
			if !m.phatDen.IsZero() {
				ng.ds.mu.Unlock()
				t.Fatalf("máy %s không được bị phạt sớm trước ngHanNghiChet, phatDen=%v", m.IP, m.phatDen)
			}
		}
		ng.ds.mu.Unlock()
	})

	t.Run("TongDangChayKhongVuotToiDaDuaTong", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTachDua = 15 * time.Millisecond
		ngTreNghiNgo = 30 * time.Millisecond
		ngToiDaDuaTong = 8
		ngHanNghiChet = 2 * time.Second

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 12)...)
		defer ng.Close()

		torCoNuoc = func(*torQuanLy, string) bool { return false }
		var dang, dinh int32
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			cur := atomic.AddInt32(&dang, 1)
			for {
				old := atomic.LoadInt32(&dinh)
				if cur <= old || atomic.CompareAndSwapInt32(&dinh, old, cur) {
					break
				}
			}
			defer atomic.AddInt32(&dang, -1)
			<-ctx.Done()
			return nil, ctx.Err()
		}

		ctx, huy := context.WithTimeout(context.Background(), 260*time.Millisecond)
		defer huy()
		_, _ = ng.Mo(ctx, "JP", nil)

		got := atomic.LoadInt32(&dinh)
		if got > int32(ngToiDaDuaTong) {
			t.Fatalf("tổng đang chạy vượt ngToiDaDuaTong (%d): đỉnh = %d", ngToiDaDuaTong, got)
		}
		if got != int32(ngToiDaDuaTong) {
			t.Fatalf("kỳ vọng mở tới đúng ngToiDaDuaTong (%d) khi các máy đầu nghi chết, thực tế đỉnh = %d", ngToiDaDuaTong, got)
		}
	})

	t.Run("MayNghiChetThanhCongMuonVanDungDuoc", func(t *testing.T) {
		defer nhanhLuuBien()()
		ngTachDua = 20 * time.Millisecond
		ngTreNghiNgo = 45 * time.Millisecond
		ngHanNghiChet = 2 * time.Second

		ng := nhanhTaoNguon(t, taoNhieuMay("JP", 6)...)
		defer ng.Close()

		torCoNuoc = func(*torQuanLy, string) bool { return false }
		var thuTu int32
		var ipMay1 atomic.Value
		may5BatDau := make(chan struct{})
		vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
			k := atomic.AddInt32(&thuTu, 1)
			if k == 1 {
				ipMay1.Store(m.IP)
				select {
				case <-may5BatDau:
					return ngLoiRaGiaMbps("JP", m.IP, 25, 7.5), nil
				case <-ctx.Done():
					return nil, ctx.Err()
				}
			}
			if k == 5 {
				close(may5BatDau)
			}
			<-ctx.Done()
			return nil, ctx.Err()
		}

		ctx, huy := context.WithTimeout(context.Background(), 2*time.Second)
		defer huy()
		lr, err := ng.Mo(ctx, "JP", nil)
		if err != nil {
			t.Fatalf("máy 1 nghi chết nhưng thành công sau vẫn phải dùng được, nhận lỗi: %v", err)
		}
		defer lr.Close()
		if got, want := lr.TT().IP, ipMay1.Load().(string); got != want {
			t.Fatalf("phải dùng kết quả của máy 1 (%s), nhận %s", want, got)
		}
	})
}

// nguon_test.go — kiểm thử danh sách VPN Gate, xếp ứng viên, phạt, đổi nước thật và đua mở.
// 02/01r5 · #173
package main

import (
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"math/rand"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func ngOvpnB64(ip string) string {
	raw := fmt.Sprintf("dev tun\nproto tcp\nremote %s 1194\ncipher AES-128-CBC\nauth SHA1\n", ip)
	return base64.StdEncoding.EncodeToString([]byte(raw))
}

func ngTaoMay(ip, cc string, ping int, mbps float64) *vgMay {
	b64 := ngOvpnB64(ip)
	c, err := parseOvpn(fmt.Sprintf("dev tun\nproto tcp\nremote %s 1194\ncipher AES-128-CBC\nauth SHA1\n", ip))
	if err != nil {
		panic(err)
	}
	c.Host = ip
	return &vgMay{
		Ten:  "m-" + ip,
		IP:   ip,
		CC:   cc,
		Ping: ping,
		Mbps: mbps,
		B64:  b64,
		Conf: c,
	}
}

type ngLoiRaGia struct {
	tt    TTLoiRa
	done  chan struct{}
	doneO sync.Once
}

func ngLoiRaGiaMoi(cc, ip string, ms int) *ngLoiRaGia {
	return &ngLoiRaGia{
		tt:   TTLoiRa{Loai: "vpn", Ten: "vpn:" + ip, CC: cc, IP: ip, Ms: ms, Tu: time.Now()},
		done: make(chan struct{}),
	}
}

func (g *ngLoiRaGia) Dial(context.Context, string, uint16) (net.Conn, error) { return nil, errDich }
func (g *ngLoiRaGia) DialUDP(netip.AddrPort) (net.Conn, error)               { return nil, errKhongUDP }
func (g *ngLoiRaGia) TT() TTLoiRa                                            { return g.tt }
func (g *ngLoiRaGia) Done() <-chan struct{}                                  { return g.done }
func (g *ngLoiRaGia) Close()                                                 { g.doneO.Do(func() { close(g.done) }) }

func TestVgDanhSachGopLuuDocVaHong(t *testing.T) {
	// Kiểm tra lọc gương từ trang sites.aspx.
	html := `
		<a href="http://198.51.100.10:12345/">m1</a>
		<a href="http://198.51.100.10:12345/">trung</a>
		<a href="http://203.0.113.20:8080/">m2</a>
		<a href="http://999.1.1.1:80/">sai_ip</a>
		<a href="http://198.51.100.11:99999/">sai_cong</a>
	`
	gs := vgTimGuong(html)
	if len(gs) != 2 {
		t.Fatalf("cần 2 gương hợp lệ, nhận %v", gs)
	}

	dir := t.TempDir()
	ds := vgDanhSachMoi(dir, nil)
	now := time.Now()
	ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.100.1", "JP", 40, 20),
		ngTaoMay("198.51.100.2", "KR", 60, 15),
	}, now)
	// Gắn thêm thông tin đã kiểm thật để xác nhận gộp không làm mất.
	ds.mu.Lock()
	ds.may["198.51.100.1"].CCThat = "KR"
	ds.may["198.51.100.1"].ThanhCong = now.Unix()
	ds.may["198.51.100.1"].MsThat = 35
	ds.may["198.51.100.2"].ThayLuc = now.Add(-25 * time.Hour).Unix() // quá 24 giờ
	ds.mu.Unlock()

	// Gộp lại: máy .1 giữ nguyên CCThat/ThanhCong/MsThat, máy .2 bị xoá vì quá 24h, thêm máy .3.
	ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.100.1", "JP", 45, 25),
		ngTaoMay("198.51.100.3", "US", 120, 80),
	}, now)
	if err := ds.luuTep(); err != nil {
		t.Fatalf("lưu tệp lỗi: %v", err)
	}

	// Đọc lại từ đĩa.
	ds2 := vgDanhSachMoi(dir, nil)
	ds2.mu.Lock()
	if len(ds2.may) != 2 {
		ds2.mu.Unlock()
		t.Fatalf("cần 2 máy sau khi đọc lại, nhận %d", len(ds2.may))
	}
	m1 := ds2.may["198.51.100.1"]
	if m1 == nil || m1.CCThat != "KR" || m1.MsThat != 35 || m1.conf == nil || m1.conf.Host != "198.51.100.1" {
		ds2.mu.Unlock()
		t.Fatalf("dữ liệu đọc lại sai: %+v", m1)
	}
	ds2.mu.Unlock()

	// Tệp hỏng → bỏ qua sạch sẽ.
	if err := os.WriteFile(filepath.Join(dir, "vpngate.json"), []byte("{hong!!!"), 0600); err != nil {
		t.Fatal(err)
	}
	dsHong := vgDanhSachMoi(dir, nil)
	if len(dsHong.may) != 0 {
		t.Fatalf("tệp hỏng phải bỏ qua, nhưng vẫn có %d máy", len(dsHong.may))
	}

	// Kiểm tra singleflight + giữ danh sách cũ khi lỗi mạng.
	cuTai := vgTaiNguon
	defer func() { vgTaiNguon = cuTai }()
	var dem int32
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand) ([]*vgMay, error) {
		atomic.AddInt32(&dem, 1)
		time.Sleep(120 * time.Millisecond)
		return []*vgMay{ngTaoMay("198.51.100.9", "JP", 30, 40)}, nil
	}
	var wg sync.WaitGroup
	for i := 0; i < 5; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			dsHong.lamMoi(context.Background(), true)
		}()
	}
	wg.Wait()
	if atomic.LoadInt32(&dem) != 1 {
		t.Fatalf("nhiều nơi gọi LamMoi cùng lúc chỉ được tải 1 lượt, thực tế %d", dem)
	}
	// Chưa quá 20 phút và ep=false → không tải lại.
	dsHong.lamMoi(context.Background(), false)
	if atomic.LoadInt32(&dem) != 1 {
		t.Fatalf("chưa quá 20 phút không được tải lại, thực tế %d", dem)
	}
	// Lỗi mạng khi ép tải lại → giữ nguyên danh sách cũ.
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand) ([]*vgMay, error) {
		return nil, errors.New("mất mạng")
	}
	dsHong.lamMoi(context.Background(), true)
	if len(dsHong.may) != 1 {
		t.Fatalf("lỗi mạng phải giữ danh sách cũ, nhận %d máy", len(dsHong.may))
	}
}

func TestNgXepUngVienPhatVaDoiNuoc(t *testing.T) {
	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()

	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.1.1", "JP", 50, 20),  // sẽ là vừa thành công
		ngTaoMay("198.51.1.2", "JP", 50, 20),  // chưa thử (cùng /16)
		ngTaoMay("198.51.1.3", "JP", 50, 20),  // chưa thử (cùng /16)
		ngTaoMay("203.0.113.1", "JP", 50, 20), // chưa thử (khác /16)
		ngTaoMay("203.0.113.2", "JP", 50, 20), // từng lỗi (hết phạt)
		ngTaoMay("198.51.2.9", "JP", 50, 99),  // khai JP nhưng nước thật là KR
	}, now)

	ng.ds.mu.Lock()
	ng.ds.may["198.51.1.1"].ThanhCong = now.Unix()
	ng.ds.may["203.0.113.2"].tungLoi = true
	ng.ds.may["198.51.2.9"].CCThat = "KR"
	ng.ds.mu.Unlock()

	uvJP, _, _ := ng.ngXepUngVien("JP", nil)
	if len(uvJP) != 5 {
		t.Fatalf("JP phải có 5 ứng viên (bỏ máy đã kiểm là KR), nhận %d", len(uvJP))
	}
	if uvJP[0].IP != "198.51.1.1" {
		t.Fatalf("hạng đầu phải là máy vừa thành công, nhận %s", uvJP[0].IP)
	}
	if uvJP[len(uvJP)-1].IP != "203.0.113.2" {
		t.Fatalf("hạng cuối phải là máy từng lỗi, nhận %s", uvJP[len(uvJP)-1].IP)
	}
	// Trong nhóm chưa thử (index 1..3 gồm 2 máy 198.51 và 1 máy 203.0), phải xen kẽ khác /16 ở 2 vị trí đầu.
	if ngDai16(uvJP[1].IP) == ngDai16(uvJP[2].IP) {
		t.Fatalf("chưa xen kẽ dải /16: %s và %s", uvJP[1].IP, uvJP[2].IP)
	}

	uvKR, _, _ := ng.ngXepUngVien("KR", nil)
	if len(uvKR) != 1 || uvKR[0].IP != "198.51.2.9" {
		t.Fatalf("KR phải nhận máy đổi nước thật, nhận %v", uvKR)
	}

	// Kiểm tra phạt: từ chối đăng nhập = 10 phút; lỗi thường = 30 phút gấp đôi dần tới trần 6 giờ; thành công xoá phạt.
	mAuth := ng.ds.may["198.51.1.2"]
	ng.phatMay(mAuth, errors.New("máy VPN từ chối đăng nhập"))
	dAuth := time.Until(mAuth.phatDen)
	if dAuth < 9*time.Minute || dAuth > 11*time.Minute {
		t.Fatalf("phạt từ chối đăng nhập phải ~10 phút, nhận %v", dAuth)
	}

	mLoi := ng.ds.may["198.51.1.3"]
	ng.phatMay(mLoi, errors.New("quá giờ"))
	d1 := time.Until(mLoi.phatDen)
	if d1 < 29*time.Minute || d1 > 31*time.Minute {
		t.Fatalf("phạt lần 1 phải ~30 phút, nhận %v", d1)
	}
	ng.phatMay(mLoi, errors.New("quá giờ"))
	d2 := time.Until(mLoi.phatDen)
	if d2 < 59*time.Minute || d2 > 61*time.Minute {
		t.Fatalf("phạt lần 2 phải ~60 phút, nhận %v", d2)
	}
	for i := 0; i < 6; i++ {
		ng.phatMay(mLoi, errors.New("quá giờ"))
	}
	dMax := time.Until(mLoi.phatDen)
	if dMax > 6*time.Hour+time.Minute {
		t.Fatalf("phạt vượt trần 6 giờ: %v", dMax)
	}
	ng.ghiThanhCong(mLoi, TTLoiRa{IP: "198.51.1.3", CC: "JP", Ms: 42})
	if !mLoi.phatDen.IsZero() || mLoi.loiLien != 0 || mLoi.tungLoi {
		t.Fatalf("thành công phải xoá phạt: %+v", mLoi)
	}

	// Kiểm tra Nuoc() cắt trần Mbps = 50.
	nuoc := ng.Nuoc()
	foundKR := false
	for _, x := range nuoc {
		if x.CC == "KR" {
			foundKR = true
			if x.Mbps != 50 {
				t.Fatalf("tốc độ danh sách khai phải cắt trần 50, nhận %v", x.Mbps)
			}
			if x.Loai != "nhanh" {
				t.Fatalf("KR có máy VPN không bị phạt phải là nhanh, nhận %s", x.Loai)
			}
		}
	}
	if !foundKR {
		t.Fatal("không thấy KR trong Nuoc()")
	}
}

func TestNgDuaMayDauTreoMaySauThang(t *testing.T) {
	cuMo := vgMo
	defer func() { vgMo = cuMo }()

	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()

	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.10.1", "JP", 20, 40),
		ngTaoMay("203.0.113.2", "JP", 30, 30),
	}, now)
	// Ép máy .1 đứng đầu bằng ThanhCong.
	ng.ds.mu.Lock()
	ng.ds.may["198.51.10.1"].ThanhCong = now.Unix()
	ng.ds.mu.Unlock()

	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		if m.IP == "198.51.10.1" {
			<-ctx.Done()
			return nil, ctx.Err()
		}
		return ngLoiRaGiaMoi("JP", "203.0.113.2", 25), nil
	}

	t0 := time.Now()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	lr, err := ng.Mo(ctx, "JP", nil)
	dur := time.Since(t0)
	if err != nil {
		t.Fatalf("lẽ ra máy sau thắng, nhận lỗi: %v", err)
	}
	defer lr.Close()
	if lr.TT().IP != "203.0.113.2" {
		t.Fatalf("sai máy thắng: %+v", lr.TT())
	}
	if dur >= 3*time.Second {
		t.Fatalf("máy sau phải thắng trong < 3 giây, thực tế %v", dur)
	}
}

func TestNgDuaMoiMayLoiVaTranhIP(t *testing.T) {
	cuMo := vgMo
	cuTai := vgTaiNguon
	defer func() {
		vgMo = cuMo
		vgTaiNguon = cuTai
	}()

	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()

	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.20.1", "JP", 20, 30),
		ngTaoMay("203.0.113.20", "JP", 25, 30),
	}, now)

	// 1. Nước lạ → nuoc_la.
	if _, err := ng.Mo(context.Background(), "ZZ", nil); err == nil {
		t.Fatal("nước lạ phải báo lỗi")
	} else {
		var lm *LoiMa
		if !errors.As(err, &lm) || lm.Ma != "nuoc_la" {
			t.Fatalf("cần mã nuoc_la, nhận %v", err)
		}
	}

	// 2. IP trong tranh bị bỏ → chỉ còn IP trong tranh → het_ip_moi.
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		return ngLoiRaGiaMoi("JP", "198.51.99.99", 20), nil
	}
	_, err := ng.Mo(context.Background(), "JP", map[string]bool{"198.51.99.99": true})
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_ip_moi" {
		t.Fatalf("cần mã het_ip_moi, nhận %v", err)
	}

	// 3. Mọi máy lỗi → het_may.
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.21.1", "KR", 20, 30),
		ngTaoMay("203.0.113.21", "KR", 25, 30),
	}, now)
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		return nil, errors.New("không nối được")
	}
	_, err = ng.Mo(context.Background(), "KR", nil)
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("cần mã het_may, nhận %v", err)
	}

	// 4. Hết ctx → qua_gio.
	cHet, huy := context.WithCancel(context.Background())
	huy()
	_, err = ng.Mo(cHet, "KR", nil)
	if !errors.As(err, &lm) || lm.Ma != "qua_gio" {
		t.Fatalf("cần mã qua_gio, nhận %v", err)
	}

	// 5. Không có mạng (không tải được danh sách) → mang.
	ngRong := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ngRong.Close()
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand) ([]*vgMay, error) {
		return nil, errors.New("mất mạng")
	}
	_, err = ngRong.Mo(context.Background(), "JP", nil)
	if !errors.As(err, &lm) || lm.Ma != "mang" {
		t.Fatalf("cần mã mang, nhận %v", err)
	}
}

func TestNgChayThat(t *testing.T) {
	if os.Getenv("CBVPN_THAT") != "1" {
		t.Skip("bỏ qua khi không đặt CBVPN_THAT=1")
	}
	cc := os.Getenv("CBVPN_THAT_CC")
	if cc == "" {
		cc = "JP,KR,US,DE"
	}
	args := []string{"-cc", cc}
	if tor := strings.TrimSpace(os.Getenv("CBVPN_THAT_TOR")); tor != "" {
		args = append(args, "-tor", tor)
	}
	if dir := strings.TrimSpace(os.Getenv("CBVPN_THAT_DIR")); dir != "" {
		args = append(args, "-dir", dir)
	}
	lenhThuNuoc(args)
}

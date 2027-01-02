// nguon_test.go — kiểm thử danh sách VPN Gate, xếp ứng viên, phạt, đổi nước thật và đua mở.
// 02/01r5 · #173
package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"errors"
	"fmt"
	"math/rand"
	"net"
	"net/http"
	"net/http/httptest"
	"net/netip"
	"os"
	"os/exec"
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
	tt     TTLoiRa
	done   chan struct{}
	doneO  sync.Once
	daDong int32
}

func ngLoiRaGiaMoi(cc, ip string, ms int) *ngLoiRaGia {
	return &ngLoiRaGia{
		tt:   TTLoiRa{Loai: "vpn", Ten: "vpn:" + ip, CC: cc, IP: ip, Ms: ms, Tu: time.Now()},
		done: make(chan struct{}),
	}
}

func ngLoiRaGiaMbps(cc, ip string, ms int, mbps float64) *ngLoiRaGia {
	return &ngLoiRaGia{
		tt:   TTLoiRa{Loai: "vpn", Ten: "vpn:" + ip, CC: cc, IP: ip, Ms: ms, Mbps: mbps, Tu: time.Now()},
		done: make(chan struct{}),
	}
}

func (g *ngLoiRaGia) Dial(context.Context, string, uint16) (net.Conn, error) { return nil, errDich }
func (g *ngLoiRaGia) DialUDP(netip.AddrPort) (net.Conn, error)               { return nil, errKhongUDP }
func (g *ngLoiRaGia) TT() TTLoiRa                                            { return g.tt }
func (g *ngLoiRaGia) Done() <-chan struct{}                                  { return g.done }
func (g *ngLoiRaGia) Close() {
	g.doneO.Do(func() {
		atomic.StoreInt32(&g.daDong, 1)
		close(g.done)
	})
}
func (g *ngLoiRaGia) daBiDong() bool { return atomic.LoadInt32(&g.daDong) == 1 }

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
	ds.may["198.51.100.2"].ThayLuc = now.Add(-vgHanGiuMay - time.Hour).Unix() // quá hạn giữ máy (02/01r7 · #180)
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
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand, _ func([]*vgMay)) ([]*vgMay, error) {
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
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand, _ func([]*vgMay)) ([]*vgMay, error) {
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
	vgTaiNguon = func(ctx context.Context, rng *rand.Rand, _ func([]*vgMay)) ([]*vgMay, error) {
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

func TestDoMbps(t *testing.T) {
	cuURL := ngSpeedURL
	cuHan := ngHanDoMbps
	defer func() {
		ngSpeedURL = cuURL
		ngHanDoMbps = cuHan
	}()

	var cheDo int32 // 0: bình thường 128KB/100ms · 1: gửi 64KB rồi treo quá giờ · 2: gửi 10KB (quá ít) · 3: HTTP 500
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fl, _ := w.(http.Flusher)
		switch atomic.LoadInt32(&cheDo) {
		case 0:
			w.WriteHeader(200)
			_, _ = w.Write([]byte{'A'})
			if fl != nil {
				fl.Flush()
			}
			time.Sleep(100 * time.Millisecond)
			_, _ = w.Write(bytes.Repeat([]byte{'B'}, 128*1024-1))
		case 1:
			w.WriteHeader(200)
			_, _ = w.Write(bytes.Repeat([]byte{'C'}, 64*1024))
			if fl != nil {
				fl.Flush()
			}
			select {
			case <-r.Context().Done():
			case <-time.After(2 * time.Second):
			}
		case 2:
			w.WriteHeader(200)
			_, _ = w.Write(bytes.Repeat([]byte{'D'}, 10*1024))
		case 3:
			w.WriteHeader(500)
		case 4: // gửi 10KB rồi treo
			w.WriteHeader(200)
			_, _ = w.Write(bytes.Repeat([]byte{'E'}, 10*1024))
			if fl != nil {
				fl.Flush()
			}
			<-r.Context().Done()
		case 5: // treo từ đầu
			<-r.Context().Done()
		}
	}))
	defer srv.Close()

	ngSpeedURL = srv.URL
	ngHanDoMbps = 220 * time.Millisecond
	cl := srv.Client()

	// 0. Tải đủ 128KB trong ~100ms → ~10 Mbps.
	mb := doMbps(context.Background(), cl, 128*1024)
	if mb < 2 || mb > 30 {
		t.Fatalf("tốc độ đo thường sai bất thường: %.2f Mbps", mb)
	}

	// 1. Quá giờ nhưng đã nhận 64KB (>= 32KB) → vẫn tính ra > 0 Mbps.
	atomic.StoreInt32(&cheDo, 1)
	mb = doMbps(context.Background(), cl, 384*1024)
	if mb <= 0 {
		t.Fatalf("quá giờ sau khi nhận >= 32KB phải tính theo số đã nhận, nhận %.2f", mb)
	}

	// 2. Nhận quá ít (< 32KB) → 0.
	atomic.StoreInt32(&cheDo, 2)
	if mb := doMbps(context.Background(), cl, 384*1024); mb != 0 {
		t.Fatalf("nhận < 32KB phải trả 0, nhận %.2f", mb)
	}

	// 3. Lỗi HTTP 500 → 0.
	atomic.StoreInt32(&cheDo, 3)
	if mb := doMbps(context.Background(), cl, 384*1024); mb != 0 {
		t.Fatalf("HTTP 500 phải trả 0, nhận %.2f", mb)
	}

	// 4 + 5. Hết giờ mà chưa tải nổi 32KB / chưa có byte nào → « rất chậm », không được coi là chưa rõ.
	for _, c := range []int32{4, 5} {
		atomic.StoreInt32(&cheDo, c)
		if mb := doMbps(context.Background(), cl, 384*1024); mb != ngMbpsRatCham {
			t.Fatalf("chế độ %d: đường quá chậm phải trả %.2f, nhận %.2f", c, ngMbpsRatCham, mb)
		}
	}
	// Khách bỏ giữa chừng thì không kết luận máy chậm.
	ctxHuy, huy := context.WithTimeout(context.Background(), 60*time.Millisecond)
	defer huy()
	if mb := doMbps(ctxHuy, cl, 384*1024); mb != 0 {
		t.Fatalf("khách huỷ giữa chừng phải trả 0, nhận %.2f", mb)
	}
}

func TestDuaVPNDuPhongVaTorVaCtxHetHan(t *testing.T) {
	cuMo := vgMo
	cuGian := vgGianLuu
	cuTach := ngTachDua
	cuChoDP := ngChoDuPhong
	cuTrace := torTraceURL
	cuSpeed := ngSpeedURL
	cuLenh := torTaoLenh
	cuChoVong := torChoVongThem
	defer func() {
		vgMo = cuMo
		vgGianLuu = cuGian
		ngTachDua = cuTach
		ngChoDuPhong = cuChoDP
		torTraceURL = cuTrace
		ngSpeedURL = cuSpeed
		torTaoLenh = cuLenh
		torChoVongThem = cuChoVong
	}()

	vgGianLuu = 0
	ngTachDua = 20 * time.Millisecond
	ngChoDuPhong = 400 * time.Millisecond

	// A. Máy 0.5 Mbps tới trước (dự phòng), máy 0.9 Mbps tới sau (thay dự phòng, đóng 0.5),
	//    máy 2.5 Mbps tới sau nữa (thắng, đóng 0.9). Không rò đường nào.
	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()
	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.30.1", "JP", 20, 30),
		ngTaoMay("203.0.113.30", "JP", 20, 30),
		ngTaoMay("198.51.31.1", "JP", 20, 30),
	}, now)

	var taoMu sync.Mutex
	var cacGia []*ngLoiRaGia
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		var g *ngLoiRaGia
		switch m.IP {
		case "198.51.30.1":
			g = ngLoiRaGiaMbps("JP", "198.51.30.1", 30, 0.5)
		case "203.0.113.30":
			time.Sleep(40 * time.Millisecond)
			g = ngLoiRaGiaMbps("JP", "203.0.113.30", 30, 0.9)
		default:
			time.Sleep(90 * time.Millisecond)
			g = ngLoiRaGiaMbps("JP", "198.51.31.1", 25, 2.5)
		}
		taoMu.Lock()
		cacGia = append(cacGia, g)
		taoMu.Unlock()
		return g, nil
	}

	lr, err := ng.Mo(context.Background(), "JP", nil)
	if err != nil {
		t.Fatalf("Mo lỗi: %v", err)
	}
	if lr.TT().Mbps != 2.5 {
		t.Fatalf("phải chọn máy >= 1.2 Mbps (2.5), nhận %+v", lr.TT())
	}
	lr.Close()
	// Kiểm tra mọi đường không dùng đều đã Close.
	time.Sleep(30 * time.Millisecond)
	taoMu.Lock()
	for _, g := range cacGia {
		if !g.daBiDong() {
			t.Fatalf("rò đường %s chưa Close", g.TT().IP)
		}
	}
	taoMu.Unlock()

	// Kiểm tra đã lưu mbps_that + do_mbps_luc vào vpngate.json và đọc lại được.
	time.Sleep(50 * time.Millisecond)
	dsDoc := vgDanhSachMoi(dir, nil)
	dsDoc.mu.Lock()
	mLuu := dsDoc.may["198.51.31.1"]
	dsDoc.mu.Unlock()
	if mLuu == nil || mLuu.MbpsThat != 2.5 || mLuu.DoMbpsLuc == 0 {
		t.Fatalf("chưa lưu mbps_that/do_mbps_luc vào vpngate.json: %+v", mLuu)
	}

	// Kiểm tra đọc lại file vpngate.json cũ KHÔNG có trường mbps_that / do_mbps_luc.
	dirCu := t.TempDir()
	cuJSON := fmt.Sprintf(`{"t":%d,"may":[{"ten":"old","ip":"198.51.40.1","cc":"JP","ping":40,"mbps":10,"b64":%q,"thay":%d}]}`,
		now.Unix(), ngOvpnB64("198.51.40.1"), now.Unix())
	if err := os.WriteFile(filepath.Join(dirCu, "vpngate.json"), []byte(cuJSON), 0600); err != nil {
		t.Fatal(err)
	}
	dsCu := vgDanhSachMoi(dirCu, nil)
	if len(dsCu.may) != 1 || dsCu.may["198.51.40.1"].DoMbpsLuc != 0 {
		t.Fatalf("đọc file vpngate.json cũ thất bại: %+v", dsCu.may)
	}

	// B. ctx của khách hết hạn khi đang giữ dự phòng → trả dự phòng, không báo lỗi.
	ngCtx := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ngCtx.Close()
	ngCtx.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.50.1", "KR", 20, 30),
		ngTaoMay("203.0.113.50", "KR", 20, 30),
	}, now)
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		if m.IP == "198.51.50.1" {
			return ngLoiRaGiaMbps("KR", "198.51.50.1", 40, 0.7), nil
		}
		<-ctx.Done()
		return nil, ctx.Err()
	}
	cHet, huy := context.WithTimeout(context.Background(), 120*time.Millisecond)
	defer huy()
	lrDP, err := ngCtx.Mo(cHet, "KR", nil)
	if err != nil {
		t.Fatalf("hết ctx nhưng đang có dự phòng phải trả dự phòng, nhận lỗi: %v", err)
	}
	if lrDP.TT().IP != "198.51.50.1" {
		t.Fatalf("sai dự phòng trả về: %+v", lrDP.TT())
	}
	lrDP.Close()

	// C. Chỉ có dự phòng rất chậm 0.3 Mbps (< ngMbpsTamDuoc = 0.5) mà nước có Tor → lấy Tor, đóng dự phòng VPN (03.01a: bỏ so Mbps với Tor).
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngSpeedURL = "http://speed.test:80/__down"
	torChoVongThem = 300 * time.Millisecond
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}
	ngTor := nguonMoi(NguonConf{Dir: t.TempDir(), Tor: exe, VPNGate: true, TorOn: true, ToiDaTor: 2}, nil)
	defer ngTor.Close()
	ngTor.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.60.1", "DE", 30, 20),
	}, now)
	var dpVPN *ngLoiRaGia
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		dpVPN = ngLoiRaGiaMbps("DE", "198.51.60.1", 40, 0.3)
		return dpVPN, nil
	}
	lrTor, err := ngTor.Mo(context.Background(), "DE", nil)
	if err != nil {
		t.Fatalf("Mo DE với dự phòng + Tor lỗi: %v", err)
	}
	defer lrTor.Close()
	if lrTor.TT().Loai != "tor" {
		t.Fatalf("dự phòng 0.3 Mbps (< ngMbpsTamDuoc) mà Tor mở được phải chọn Tor, nhận %+v", lrTor.TT())
	}
	if !dpVPN.daBiDong() {
		t.Fatal("dự phòng VPN phải được đóng khi chọn Tor")
	}
}

func TestNuocPhanLoaiVaTrungVi(t *testing.T) {
	cuMo := vgMo
	defer func() { vgMo = cuMo }()
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		return nil, errors.New("tắt gọi mạng thật trong test")
	}

	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()

	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		// JP: 3 máy sống đã đo 1.0, 2.0, 10.0 → nhanh, trung vị = 2.0
		ngTaoMay("198.51.70.1", "JP", 30, 20),
		ngTaoMay("198.51.70.2", "JP", 40, 20),
		ngTaoMay("198.51.70.3", "JP", 50, 20),
		// TH: 2 máy sống đều chậm 0.4, 0.8 (< 1.2) → cham, trung vị = 0.6
		ngTaoMay("198.51.71.1", "TH", 30, 20),
		ngTaoMay("198.51.71.2", "TH", 35, 20),
		// SG: 1 máy sống chưa đo → nhanh
		ngTaoMay("198.51.72.1", "SG", 25, 15),
		// BR: 1 máy nhưng bị phạt (coi như chết) và Tor tắt → KHÔNG liệt kê
		ngTaoMay("198.51.73.1", "BR", 60, 10),
	}, now)

	ng.ds.mu.Lock()
	ng.ds.may["198.51.70.1"].MbpsThat = 1.0
	ng.ds.may["198.51.70.2"].MbpsThat = 10.0
	ng.ds.may["198.51.70.3"].MbpsThat = 2.0
	ng.ds.may["198.51.71.1"].MbpsThat = 0.4
	ng.ds.may["198.51.71.2"].MbpsThat = 0.8
	ng.ds.may["198.51.73.1"].phatDen = now.Add(time.Hour)
	ng.ds.mu.Unlock()

	ds := ng.Nuoc()
	tim := func(cc string) (NuocTT, bool) {
		for _, x := range ds {
			if x.CC == cc {
				return x, true
			}
		}
		return NuocTT{}, false
	}

	jp, ok := tim("JP")
	if !ok || jp.Loai != "nhanh" || jp.Mbps != 2.0 {
		t.Fatalf("JP phải là nhanh với trung vị 2.0, nhận %+v (ok=%v)", jp, ok)
	}
	th, ok := tim("TH")
	if !ok || th.Loai != "cham" || th.Mbps != 0.6 {
		t.Fatalf("TH toàn máy < 1.2 phải là cham với trung vị 0.6, nhận %+v (ok=%v)", th, ok)
	}
	sg, ok := tim("SG")
	if !ok || sg.Loai != "nhanh" {
		t.Fatalf("SG có máy chưa đo phải là nhanh, nhận %+v (ok=%v)", sg, ok)
	}
	if _, ok := tim("BR"); ok {
		t.Fatal("BR không còn máy VPN sống và Tor tắt thì không được liệt kê")
	}
	if _, ok := tim("DE"); ok {
		t.Fatal("DE chỉ có Tor mà Tor đang tắt thì không được liệt kê")
	}
}

func TestKiemNgam(t *testing.T) {
	cuMo := vgMo
	cuGian := ngGianKiemNgam
	defer func() {
		vgMo = cuMo
		ngGianKiemNgam = cuGian
	}()
	// Tắt tự kích từ Nuoc() để chủ động test KiemNgam trực tiếp.
	ngGianKiemNgam = 24 * time.Hour

	dir := t.TempDir()
	ng := nguonMoi(NguonConf{Dir: dir, VPNGate: true, TorOn: false}, nil)
	defer ng.Close()

	now := time.Now()
	var list []*vgMay
	// 2 máy cho nước ít máy "SG" (<= 6 máy)
	list = append(list, ngTaoMay("198.51.80.1", "SG", 20, 10))
	list = append(list, ngTaoMay("198.51.80.2", "SG", 20, 10))
	// 1 máy đã đo gần đây (< 6h) → phải bị bỏ qua
	list = append(list, ngTaoMay("198.51.80.3", "SG", 20, 10))
	// 28 máy cho nước nhiều máy "JP" (> 6 máy) để kiểm tra ưu tiên nước ít máy + giới hạn 24 máy
	for i := 1; i <= 28; i++ {
		list = append(list, ngTaoMay(fmt.Sprintf("203.0.113.%d", i), "JP", 30, 20))
	}
	ng.ds.gopDanhSach(list, now)

	ng.ds.mu.Lock()
	ng.ds.may["198.51.80.3"].DoMbpsLuc = now.Add(-1 * time.Hour).Unix()
	ng.ds.may["198.51.80.3"].MbpsThat = 5.0
	ng.ds.mu.Unlock()

	var dem, dang, maxDang int32
	var thuTuMu sync.Mutex
	var thuTu []string

	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		cur := atomic.AddInt32(&dang, 1)
		for {
			old := atomic.LoadInt32(&maxDang)
			if cur <= old || atomic.CompareAndSwapInt32(&maxDang, old, cur) {
				break
			}
		}
		defer atomic.AddInt32(&dang, -1)
		atomic.AddInt32(&dem, 1)

		thuTuMu.Lock()
		thuTu = append(thuTu, m.IP)
		thuTuMu.Unlock()

		time.Sleep(15 * time.Millisecond)
		if m.IP == "198.51.80.2" {
			return nil, errors.New("hỏng")
		}
		return ngLoiRaGiaMbps(m.CC, m.IP, 25, 3.2), nil
	}

	// Chưa gọi Nuoc() → KiemNgam không chạy.
	ng.KiemNgam(context.Background())
	if atomic.LoadInt32(&dem) != 0 {
		t.Fatalf("chưa hỏi Nuoc() thì KiemNgam không được chạy, thực tế thử %d", dem)
	}

	// Ghi mốc đã hỏi Nuoc() (không kích tự động do ngGianKiemNgam lớn).
	ng.mu.Lock()
	ng.hoiNuocCuoi = time.Now()
	ng.kiemTuDongCuoi = time.Now()
	ng.mu.Unlock()

	ng.KiemNgam(context.Background())

	if got := atomic.LoadInt32(&dem); got != ngToiDaKiemNgam {
		t.Fatalf("mỗi vòng phải thử tối đa %d máy, thực tế %d", ngToiDaKiemNgam, got)
	}
	if atomic.LoadInt32(&maxDang) > ngSongKiemNgam {
		t.Fatalf("tối đa %d máy chạy cùng lúc, thực tế %d", ngSongKiemNgam, maxDang)
	}
	// 2 máy đầu tiên phải thuộc nước ít máy SG (và bỏ qua .3 đã đo trong 6h).
	thuTuMu.Lock()
	for _, ip := range thuTu {
		if ip == "198.51.80.3" {
			t.Fatal("máy đã đo trong 6 giờ phải bị bỏ qua")
		}
	}
	if !strings.HasPrefix(thuTu[0], "198.51.80.") || !strings.HasPrefix(thuTu[1], "198.51.80.") {
		t.Fatalf("phải ưu tiên nước ít máy (<=6) trước, thứ tự đầu: %v", thuTu[:4])
	}
	thuTuMu.Unlock()

	// Kiểm tra kết quả cập nhật: .1 thành công có MbpsThat, .2 bị phạt.
	ng.ds.mu.Lock()
	m1 := ng.ds.may["198.51.80.1"]
	m2 := ng.ds.may["198.51.80.2"]
	ng.ds.mu.Unlock()
	if m1.MbpsThat != 3.2 || m1.DoMbpsLuc == 0 {
		t.Fatalf("máy kiểm đạt phải cập nhật MbpsThat/DoMbpsLuc: %+v", m1)
	}
	if !time.Now().Before(m2.phatDen) {
		t.Fatalf("máy kiểm hỏng phải bị phạt: %+v", m2)
	}

	// Kiểm tra Close() dừng KiemNgam đang chạy ngay lập tức.
	ngDung := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	ngDung.ds.gopDanhSach([]*vgMay{ngTaoMay("198.51.81.1", "VN", 20, 10)}, now)
	ngDung.mu.Lock()
	ngDung.hoiNuocCuoi = time.Now()
	ngDung.mu.Unlock()

	batDauCh := make(chan struct{}, 1)
	vgMo = func(ctx context.Context, m *vgMuc) (LoiRa, error) {
		select {
		case batDauCh <- struct{}{}:
		default:
		}
		<-ctx.Done()
		return nil, ctx.Err()
	}
	xongCh := make(chan struct{})
	go func() {
		ngDung.KiemNgam(context.Background())
		close(xongCh)
	}()
	<-batDauCh
	t0 := time.Now()
	ngDung.Close()
	select {
	case <-xongCh:
		if time.Since(t0) > time.Second {
			t.Fatalf("Close() dừng KiemNgam quá chậm: %v", time.Since(t0))
		}
	case <-time.After(2 * time.Second):
		t.Fatal("Close() không dừng được KiemNgam")
	}
}

func TestVgCanhSongPhatHienChetNhanhVaTTDongThoi(t *testing.T) {
	cuChuKy := ngChuKyCanhSong
	cuHan := ngHanThuSong
	cuThuLai := ngChoThuLaiSong
	defer func() {
		ngChuKyCanhSong = cuChuKy
		ngHanThuSong = cuHan
		ngChoThuLaiSong = cuThuLai
	}()

	ngChuKyCanhSong = 15 * time.Second
	ngHanThuSong = 80 * time.Millisecond
	ngChoThuLaiSong = 50 * time.Millisecond
	cuMang := ngMangThuong
	ngMangThuong = func() bool { return true }
	defer func() { ngMangThuong = cuMang }()

	var soThuSong int32
	ovDone := make(chan struct{})
	lr := &vgLoiRa{
		dialFn: func(ctx context.Context, host string, port uint16) (net.Conn, error) {
			if host == "1.1.1.1" && port == 443 {
				atomic.AddInt32(&soThuSong, 1)
			}
			return nil, context.DeadlineExceeded
		},
		ovDone: ovDone,
		done:   make(chan struct{}),
		thuCh:  make(chan struct{}, 1),
		tt:     TTLoiRa{Loai: "vpn", Ten: "vpn:198.51.90.1", CC: "JP", IP: "198.51.90.1", Ms: 30, Mbps: 4.5, Tu: time.Now()},
		okCuoi: time.Now(),
	}
	xongCanh := make(chan struct{})
	go func() {
		defer close(xongCanh)
		lr.vongCanhSong()
	}()
	defer func() {
		lr.Close()
		<-xongCanh
	}()

	// Đọc TT() đồng thời từ nhiều goroutine (kiểm an toàn đa luồng).
	var wg sync.WaitGroup
	for i := 0; i < 8; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for j := 0; j < 50; j++ {
				tt := lr.TT()
				if tt.IP != "198.51.90.1" {
					t.Errorf("TT sai: %+v", tt)
				}
			}
		}()
	}

	// 1 lần quá giờ chưa kích canh sống.
	_, _ = lr.Dial(context.Background(), "example.com", 443)
	time.Sleep(40 * time.Millisecond)
	if atomic.LoadInt32(&soThuSong) != 0 {
		t.Fatalf("1 lần quá giờ không được kích canh sống ngay, nhận %d", soThuSong)
	}

	// Lần quá giờ thứ 2 liên tiếp → kích canh sống ngay; hỏng lần 1 → thử lại sau 50ms → hỏng lần 2 → đóng.
	t0 := time.Now()
	_, _ = lr.Dial(context.Background(), "example.com", 443)
	select {
	case <-lr.Done():
		dur := time.Since(t0)
		if dur > time.Second {
			t.Fatalf("phát hiện máy chết quá chậm: %v", dur)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("2 lần quá giờ + 2 lần thử canh sống hỏng phải đóng đường ngay")
	}
	if atomic.LoadInt32(&soThuSong) != 2 {
		t.Fatalf("phải thử canh sống đúng 2 lần rồi đóng, thực tế %d", soThuSong)
	}
	wg.Wait()
}

// goiTCP dựng gói IPv4 + TCP tối giản (20 + 20 byte đầu) với cờ và số byte dữ liệu cho trước.
func goiTCP(co byte, duLieu int) []byte {
	b := make([]byte, 40+duLieu)
	b[0], b[9] = 0x45, 6
	b[32], b[33] = 5<<4, co
	return b
}

func TestCanDapVaImLang(t *testing.T) {
	udp := func(cong uint16) []byte {
		b := make([]byte, 40)
		b[0], b[9] = 0x45, 17
		b[22], b[23] = byte(cong>>8), byte(cong)
		return b
	}
	tuyChon := append([]byte(nil), goiTCP(0x10, 12)...) // ACK trơn có 12 byte tuỳ chọn (dấu thời gian)
	tuyChon[32] = 8 << 4
	v6 := make([]byte, 60)
	v6[0] = 0x60
	for _, c := range []struct {
		ten string
		b   []byte
		co  bool
	}{
		{"SYN", goiTCP(0x02, 0), true}, {"có dữ liệu", goiTCP(0x18, 10), true}, {"FIN", goiTCP(0x11, 0), true},
		{"ACK trơn", goiTCP(0x10, 0), false}, {"ACK trơn có tuỳ chọn", tuyChon, false}, {"RST", goiTCP(0x14, 0), false},
		{"DNS", udp(53), true}, {"UDP game", udp(7777), false}, {"IPv6", v6, false}, {"cụt", []byte{0x45, 0}, false}, {"rỗng", nil, false},
		{"đầu IP sai", append([]byte{0x41}, goiTCP(0x02, 0)[1:]...), false},
	} {
		if canDap(c.b) != c.co {
			t.Errorf("canDap(%s) = %v, muốn %v", c.ten, !c.co, c.co)
		}
	}
	o := &ovConn{}
	o.ghiGui(goiTCP(0x10, 0))
	if o.ImLang() != 0 {
		t.Fatal("chỉ gửi ACK trơn thì không tính là im")
	}
	o.ghiGui(goiTCP(0x02, 0))
	time.Sleep(30 * time.Millisecond)
	moc := o.no.Load()
	o.ghiGui(goiTCP(0x18, 5))
	if o.no.Load() != moc {
		t.Fatal("gói sau không được dời mốc của gói đầu tiên chưa ai trả lời")
	}
	if im := o.ImLang(); im < 20*time.Millisecond || im > 5*time.Second {
		t.Fatalf("ImLang = %v", im)
	}
	o.ghiNhan()
	if o.ImLang() != 0 {
		t.Fatal("nhận được gói thì hết im")
	}
}

func TestCanhSongDuongDung(t *testing.T) {
	cu := []time.Duration{ngChuKyCanhSong, ngHanThuSong, ngChoThuLaiSong, ngChuKyXemIm, ngHanIm, ngGianThuIm, ngChoMangThuong}
	cuMang := ngMangThuong
	var chay sync.WaitGroup
	var cacLr []*vgLoiRa
	defer func() {
		for _, lr := range cacLr {
			lr.Close()
		}
		chay.Wait()
		ngChuKyCanhSong, ngHanThuSong, ngChoThuLaiSong, ngChuKyXemIm, ngHanIm, ngGianThuIm, ngChoMangThuong = cu[0], cu[1], cu[2], cu[3], cu[4], cu[5], cu[6]
		ngMangThuong = cuMang
	}()
	ngChuKyCanhSong, ngHanThuSong, ngChoThuLaiSong = 30*time.Second, 60*time.Millisecond, 20*time.Millisecond
	ngChuKyXemIm, ngHanIm, ngGianThuIm, ngChoMangThuong = 10*time.Millisecond, 100*time.Millisecond, 150*time.Millisecond, 40*time.Millisecond

	var mangOn, duongOn atomic.Bool
	var imMs, soThu int64
	ngMangThuong = func() bool { return mangOn.Load() }
	moi := func() *vgLoiRa {
		atomic.StoreInt64(&soThu, 0)
		lr := &vgLoiRa{
			dialFn: func(ctx context.Context, host string, port uint16) (net.Conn, error) {
				atomic.AddInt64(&soThu, 1)
				if duongOn.Load() {
					a, b := net.Pipe()
					go b.Close()
					return a, nil
				}
				<-ctx.Done()
				return nil, ctx.Err()
			},
			imFn:   func() time.Duration { return time.Duration(atomic.LoadInt64(&imMs)) * time.Millisecond },
			ovDone: make(chan struct{}),
			done:   make(chan struct{}),
			thuCh:  make(chan struct{}, 1),
			tt:     TTLoiRa{Loai: "vpn", CC: "JP", IP: "198.51.90.2", Tu: time.Now()},
			okCuoi: time.Now(),
		}
		cacLr = append(cacLr, lr)
		chay.Add(1)
		go func() {
			defer chay.Done()
			lr.vongCanhSong()
		}()
		return lr
	}
	dong := func(lr *vgLoiRa) bool {
		select {
		case <-lr.Done():
			return true
		default:
			return false
		}
	}

	// 1. Không im (rảnh hoặc vẫn có trả lời) → không thử gì.
	mangOn.Store(true)
	lr := moi()
	time.Sleep(200 * time.Millisecond)
	if atomic.LoadInt64(&soThu) != 0 || dong(lr) {
		t.Fatalf("đường bình thường mà bị thử %d lần / đóng %v", soThu, dong(lr))
	}
	// 2. Im nhưng thử vẫn được (một trang đích không trả lời) → giữ đường, thử thưa.
	duongOn.Store(true)
	atomic.StoreInt64(&imMs, 500)
	time.Sleep(400 * time.Millisecond)
	if n := atomic.LoadInt64(&soThu); n < 1 || n > 4 || dong(lr) {
		t.Fatalf("im mà đường vẫn sống: thử %d lần (muốn 1–4), đóng %v", n, dong(lr))
	}
	lr.Close()
	// 3. Im + thử hỏng + mạng của máy chủ vẫn chạy → đóng ngay sau 1 lần thử.
	duongOn.Store(false)
	t0 := time.Now()
	lr = moi()
	select {
	case <-lr.Done():
	case <-time.After(3 * time.Second):
		t.Fatal("đường đứng mà không được phát hiện")
	}
	if n := atomic.LoadInt64(&soThu); n != 1 || time.Since(t0) > 1500*time.Millisecond {
		t.Fatalf("đường đứng: thử %d lần sau %v, muốn đúng 1 lần và nhanh", n, time.Since(t0))
	}
	// 4. Mạng của chính máy chủ rớt → KHÔNG bỏ đường (giữ IP); mạng có lại thì mới kết luận.
	mangOn.Store(false)
	lr = moi()
	time.Sleep(500 * time.Millisecond)
	if dong(lr) {
		t.Fatal("mạng máy chủ rớt mà lại bỏ đường VPN")
	}
	duongOn.Store(true)
	atomic.StoreInt64(&imMs, 0)
	mangOn.Store(true)
	time.Sleep(300 * time.Millisecond)
	if dong(lr) {
		t.Fatal("mạng có lại, đường vẫn sống mà bị đóng")
	}
	duongOn.Store(false)
	atomic.StoreInt64(&imMs, 500)
	select {
	case <-lr.Done():
	case <-time.After(3 * time.Second):
		t.Fatal("mạng có lại mà đường chết thì phải đóng")
	}
}

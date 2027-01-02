// chon_test.go — kiểm thử chọn nhanh XR / XA, thuRoblox, đếm IP Tor, Nuoc(), kiểm ngầm rảnh và 30 lượt XR song song (02/01r7 · #180).
package main

import (
	"context"
	"encoding/json"
	"fmt"
	"net"
	"net/http"
	"net/http/httptest"
	"net/netip"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// chonLoiRaGia: đường ra giả chuyển tiếp mọi kết nối tới địa chỉ httptest nội bộ.
type chonLoiRaGia struct {
	tt      TTLoiRa
	dich    string
	done    chan struct{}
	doneO   sync.Once
	daDong  int32
	demDial int32
}

func chonLoiRaMoi(loai, cc, ip, dich string) *chonLoiRaGia {
	ten := "vpn:" + ip
	if loai == "tor" {
		ten = "tor:" + cc
	}
	return &chonLoiRaGia{
		tt:   TTLoiRa{Loai: loai, Ten: ten, CC: cc, IP: ip, Ms: 25, Mbps: 12, Tu: time.Now()},
		dich: dich,
		done: make(chan struct{}),
	}
}

func (l *chonLoiRaGia) Dial(ctx context.Context, _ string, _ uint16) (net.Conn, error) {
	select {
	case <-l.done:
		return nil, errKhongDuong
	default:
	}
	atomic.AddInt32(&l.demDial, 1)
	if l.dich == "" {
		return nil, errDich
	}
	var d net.Dialer
	return d.DialContext(ctx, "tcp", l.dich)
}

func (l *chonLoiRaGia) DialUDP(netip.AddrPort) (net.Conn, error) { return nil, errKhongUDP }
func (l *chonLoiRaGia) TT() TTLoiRa                              { return l.tt }
func (l *chonLoiRaGia) Done() <-chan struct{}                    { return l.done }
func (l *chonLoiRaGia) Close() {
	l.doneO.Do(func() {
		atomic.StoreInt32(&l.daDong, 1)
		close(l.done)
	})
}

// chonNguonGia: Nguon giả linh hoạt cho kiểm thử Be / QuanLy với XR và XA.
type chonNguonGia struct {
	mu      sync.Mutex
	nuoc    []NuocTT
	thuTuFn func(ma, boNuoc string) []string
	moFn    func(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error)
	ghiKQ   []ghiTrangMuc
	boNuocs []string
}

type ghiTrangMuc struct {
	tt    TTLoiRa
	trang string
	ok    bool
}

func (n *chonNguonGia) Nuoc() []NuocTT {
	n.mu.Lock()
	defer n.mu.Unlock()
	return append([]NuocTT(nil), n.nuoc...)
}

func (n *chonNguonGia) Mo(ctx context.Context, cc string, tranh map[string]bool) (LoiRa, error) {
	if n.moFn != nil {
		return n.moFn(ctx, cc, tranh)
	}
	return nil, loiMa("het_may", "hết")
}

func (n *chonNguonGia) LamMoi(context.Context, bool) {}

func (n *chonNguonGia) ThuTu(ma, boNuoc string) []string {
	n.mu.Lock()
	if boNuoc != "" {
		n.boNuocs = append(n.boNuocs, boNuoc)
	}
	fn := n.thuTuFn
	n.mu.Unlock()
	if fn != nil {
		return fn(ma, boNuoc)
	}
	return nil
}

func (n *chonNguonGia) GhiTrang(tt TTLoiRa, trang string, ok bool) {
	n.mu.Lock()
	n.ghiKQ = append(n.ghiKQ, ghiTrangMuc{tt: tt, trang: trang, ok: ok})
	n.mu.Unlock()
}

func (n *chonNguonGia) TT() map[string]any { return map[string]any{"gia": true} }
func (n *chonNguonGia) Close()             {}

func clientToi(addr string) *http.Client {
	return &http.Client{
		Transport: &http.Transport{
			DialContext: func(ctx context.Context, _, _ string) (net.Conn, error) {
				var d net.Dialer
				return d.DialContext(ctx, "tcp", addr)
			},
		},
	}
}

func TestThuRobloxCacTruongHop(t *testing.T) {
	cuURL, cuHan := ngRbxURL, ngHanThuRbx
	defer func() { ngRbxURL, ngHanThuRbx = cuURL, cuHan }()

	ngHanThuRbx = 400 * time.Millisecond

	var cheDo atomic.Int32
	var uaNhan, langNhan, methodNhan string
	var hdrMu sync.Mutex
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		hdrMu.Lock()
		uaNhan = r.Header.Get("User-Agent")
		langNhan = r.Header.Get("Accept-Language")
		methodNhan = r.Method
		hdrMu.Unlock()

		switch cheDo.Load() {
		case 0: // 200 đúng trên www.roblox.com
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html><title>Log in to RoBlOx</title></html>"))
		case 1: // Chuyển hướng sang tên miền con auth.roblox.com -> vẫn đúng
			if r.Host == "www.roblox.com" {
				http.Redirect(w, r, "http://auth.roblox.com/login", http.StatusFound)
				return
			}
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html>Roblox auth</html>"))
		case 2: // 200 nhưng bị chuyển sang tên miền khác -> sai
			if r.Host == "www.roblox.com" {
				http.Redirect(w, r, "http://chan.nhamang.vn/login", http.StatusFound)
				return
			}
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html>roblox bi chan</html>"))
		case 3: // 200 nhưng tên miền giả mạo evilroblox.com -> sai
			if r.Host == "www.roblox.com" {
				http.Redirect(w, r, "http://evilroblox.com/login", http.StatusFound)
				return
			}
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html>roblox fake</html>"))
		case 4: // 403 -> sai
			w.WriteHeader(http.StatusForbidden)
			_, _ = w.Write([]byte("roblox forbidden"))
		case 5: // Treo quá hạn -> sai
			select {
			case <-r.Context().Done():
			case <-time.After(3 * time.Second):
			}
		case 6: // 200 đúng tên miền nhưng thân không có chữ roblox -> sai
			w.WriteHeader(http.StatusOK)
			_, _ = w.Write([]byte("<html>trang rong khong lien quan</html>"))
		}
	}))
	defer srv.Close()

	ngRbxURL = "http://www.roblox.com/login"
	cl := clientToi(srv.Listener.Addr().String())
	defer cl.CloseIdleConnections()

	// 1) 200 đúng + kiểm tra tiêu đề GET / User-Agent Chrome Windows / Accept-Language en-US.
	cheDo.Store(0)
	if !thuRoblox(context.Background(), cl) {
		t.Fatal("HTTP 200 đúng phải trả true")
	}
	hdrMu.Lock()
	if methodNhan != "GET" || !strings.Contains(uaNhan, "Windows") || !strings.Contains(uaNhan, "Chrome/") || !strings.Contains(langNhan, "en-US") {
		t.Fatalf("tiêu đề yêu cầu sai: method=%q ua=%q lang=%q", methodNhan, uaNhan, langNhan)
	}
	hdrMu.Unlock()

	// 2) Chuyển sang tên miền con *.roblox.com -> vẫn true.
	cheDo.Store(1)
	if !thuRoblox(context.Background(), cl) {
		t.Fatal("chuyển hướng sang auth.roblox.com phải trả true")
	}

	// 3) 200 nhưng bị chuyển sang tên miền khác -> false.
	cheDo.Store(2)
	if thuRoblox(context.Background(), cl) {
		t.Fatal("chuyển sang tên miền khác phải trả false")
	}
	cheDo.Store(3)
	if thuRoblox(context.Background(), cl) {
		t.Fatal("chuyển sang evilroblox.com phải trả false")
	}

	// 4) 403 -> false.
	cheDo.Store(4)
	if thuRoblox(context.Background(), cl) {
		t.Fatal("HTTP 403 phải trả false")
	}

	// 5) Treo -> false đúng hạn.
	cheDo.Store(5)
	t0 := time.Now()
	if thuRoblox(context.Background(), cl) {
		t.Fatal("treo phải trả false")
	}
	if time.Since(t0) > 2*time.Second {
		t.Fatalf("treo thoát quá chậm: %v", time.Since(t0))
	}

	// 6) 200 không có chữ roblox -> false.
	cheDo.Store(6)
	if thuRoblox(context.Background(), cl) {
		t.Fatal("thân không có chữ roblox phải trả false")
	}
}

func TestXRBoQuaNuocKhongDatVaGhiKetQua(t *testing.T) {
	cuURL := ngRbxURL
	defer func() { ngRbxURL = cuURL }()

	srvHong := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusForbidden)
	}))
	defer srvHong.Close()

	var demDat atomic.Int32
	srvDat := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		demDat.Add(1)
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("<html>Welcome to Roblox</html>"))
	}))
	defer srvDat.Close()

	ngRbxURL = "http://www.roblox.com/login"

	ng := &chonNguonGia{
		nuoc: []NuocTT{
			{CC: "KR", Loai: "nhanh", VPN: 2, Rbx: 1},
			{CC: "JP", Loai: "nhanh", VPN: 2, Rbx: 1},
		},
		thuTuFn: func(ma, _ string) []string {
			if ma == ccRoblox {
				return []string{"KR", "JP"}
			}
			return nil
		},
		moFn: func(_ context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			if cc == "KR" {
				return chonLoiRaMoi("vpn", "KR", "198.51.1.10", srvHong.Listener.Addr().String()), nil
			}
			return chonLoiRaMoi("vpn", "JP", "198.51.2.20", srvDat.Listener.Addr().String()), nil
		},
	}

	be := beMoi(ng, 3, 20)
	defer be.Close()

	d, err := be.Lay(context.Background(), ccRoblox, nil)
	if err != nil {
		t.Fatalf("XR phải nối sang JP: %v", err)
	}
	if d.TT().CC != "JP" || d.TT().IP != "198.51.2.20" {
		t.Fatalf("XR trả sai nước/IP: %+v", d.TT())
	}

	ng.mu.Lock()
	if len(ng.ghiKQ) != 2 {
		ng.mu.Unlock()
		t.Fatalf("phải ghi kết quả cho cả KR (false) và JP (true), nhận %+v", ng.ghiKQ)
	}
	if ng.ghiKQ[0].tt.CC != "KR" || ng.ghiKQ[0].trang != "rbx" || ng.ghiKQ[0].ok {
		ng.mu.Unlock()
		t.Fatalf("ghi kết quả KR sai: %+v", ng.ghiKQ[0])
	}
	if ng.ghiKQ[1].tt.CC != "JP" || ng.ghiKQ[1].trang != "rbx" || !ng.ghiKQ[1].ok {
		ng.mu.Unlock()
		t.Fatalf("ghi kết quả JP sai: %+v", ng.ghiKQ[1])
	}
	ng.mu.Unlock()

	// Trả đường JP về rảnh, gọi XR lần nữa: phải bỏ qua KR (đường rảnh JP đã đạt trong 30 phút -> không gọi lại thuRoblox).
	be.Tra(d)
	ng.mu.Lock()
	ng.thuTuFn = func(ma, _ string) []string { return []string{"JP"} }
	ng.mu.Unlock()
	d2, err := be.Lay(context.Background(), ccRoblox, nil)
	if err != nil || d2 != d {
		t.Fatalf("phải dùng lại đường rảnh JP: err=%v cung=%v", err, d2 == d)
	}
	if demDat.Load() != 1 {
		t.Fatalf("đường vừa đạt trong 30 phút phải bỏ qua thử lại, thực tế hỏi %d lần", demDat.Load())
	}
	be.Tra(d2)

	// Tất cả nước đều hỏng -> báo *LoiMa het_may đúng câu.
	ngHet := &chonNguonGia{
		nuoc:    []NuocTT{{CC: "KR", Loai: "nhanh", VPN: 1, Rbx: 1}},
		thuTuFn: func(string, string) []string { return []string{"KR"} },
		moFn: func(_ context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			return chonLoiRaMoi("vpn", cc, "198.51.1.99", srvHong.Listener.Addr().String()), nil
		},
	}
	beHet := beMoi(ngHet, 3, 10)
	defer beHet.Close()
	_, err = beHet.Lay(context.Background(), ccRoblox, nil)
	lm, ok := err.(*LoiMa)
	if !ok || lm.Ma != "het_may" || lm.Loi != "Chưa tìm được IP vào web Roblox, thử lại sau ít phút." {
		t.Fatalf("lỗi hết máy XR sai: %v", err)
	}
}

func TestXRKhongTraVN(t *testing.T) {
	cuURL := ngRbxURL
	defer func() { ngRbxURL = cuURL }()

	srvDat := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("<html>roblox</html>"))
	}))
	defer srvDat.Close()
	ngRbxURL = "http://www.roblox.com/login"

	// 1) Trên nguonThat: VN phải có Rbx = -1 và không bao giờ xuất hiện trong ThuTu("XR", "").
	ng := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ng.Close()
	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.10.1", "VN", 5, 90),
		ngTaoMay("198.51.10.2", "SG", 40, 20),
		ngTaoMay("198.51.10.3", "JP", 50, 20),
	}, now)
	for _, x := range ng.Nuoc() {
		if x.CC == "VN" && x.Rbx != -1 {
			t.Fatalf("VN phải có Rbx=-1, nhận %+v", x)
		}
	}
	for i := 0; i < 20; i++ {
		for _, cc := range ng.ThuTu(ccRoblox, "") {
			if cc == "VN" {
				t.Fatalf("ThuTu(XR) không được trả VN")
			}
		}
		for _, cc := range ng.ThuTu(ccNgauNhien, "") {
			if cc == "VN" {
				t.Fatalf("ThuTu(XA) không được trả VN")
			}
		}
	}

	// 2) Kể cả nguồn giả trả VN đầu danh sách, Be.Lay(XR) vẫn phải bỏ qua VN.
	ngGia := &chonNguonGia{
		nuoc:    []NuocTT{{CC: "VN", Loai: "nhanh", VPN: 2}, {CC: "SG", Loai: "nhanh", VPN: 2, Rbx: 1}},
		thuTuFn: func(string, string) []string { return []string{"VN", "SG"} },
		moFn: func(_ context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			return chonLoiRaMoi("vpn", cc, "198.51.20.1", srvDat.Listener.Addr().String()), nil
		},
	}
	be := beMoi(ngGia, 3, 10)
	defer be.Close()
	d, err := be.Lay(context.Background(), ccRoblox, nil)
	if err != nil {
		t.Fatalf("XR phải bỏ VN lấy SG: %v", err)
	}
	if d.TT().CC != "SG" {
		t.Fatalf("XR không được trả VN, nhận %s", d.TT().CC)
	}
	be.Tra(d)
}

func TestXADoiNuocKhiDoiIP(t *testing.T) {
	cacNuoc := []string{"JP", "SG", "US"}
	var seq atomic.Int32
	ng := &chonNguonGia{
		nuoc: []NuocTT{
			{CC: "JP", Loai: "nhanh", VPN: 3},
			{CC: "SG", Loai: "nhanh", VPN: 3},
			{CC: "US", Loai: "cham", Tor: 5},
		},
		thuTuFn: func(ma, boNuoc string) []string {
			if ma != ccNgauNhien {
				return nil
			}
			var out []string
			for _, cc := range cacNuoc {
				if cc != boNuoc {
					out = append(out, cc)
				}
			}
			return out
		},
		moFn: func(_ context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			n := seq.Add(1)
			return chonLoiRaMoi("vpn", cc, fmt.Sprintf("198.51.30.%d", n), ""), nil
		},
	}

	be := beMoi(ng, 3, 20)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()

	tt1, err := ql.Dat(context.Background(), DatReq{May: "m1", MK: "matkhau_1234", CC: ccNgauNhien})
	if err != nil {
		t.Fatalf("Dat XA lỗi: %v", err)
	}
	if tt1.Chon != ccNgauNhien || tt1.CC == "" || tt1.CC == ccNgauNhien {
		t.Fatalf("trạng thái XA lần đầu sai: %+v", tt1)
	}

	cuCC := tt1.CC
	for i := 0; i < 4; i++ {
		tt2, err := ql.Doi(context.Background(), "m1")
		if err != nil {
			t.Fatalf("Doi XA lần %d lỗi: %v", i+1, err)
		}
		if tt2.Chon != ccNgauNhien {
			t.Fatalf("phải giữ chon=XA, nhận %+v", tt2)
		}
		if tt2.CC == cuCC {
			t.Fatalf("XA đổi IP lần %d vẫn ra đúng nước cũ %s", i+1, cuCC)
		}
		cuCC = tt2.CC
	}

	// Khi chỉ còn đúng 1 nước, XA đổi IP vẫn nối được (không bắt buộc né nước duy nhất).
	cacNuoc = []string{"JP"}
	tt3, err := ql.Doi(context.Background(), "m1")
	if err != nil || tt3.CC != "JP" || tt3.Chon != ccNgauNhien {
		t.Fatalf("chỉ còn 1 nước thì XA vẫn phải nối được: err=%v tt=%+v", err, tt3)
	}

	// Kiểm tra ThuTu(XA) trên nguonThat không bốc nước chỉ có 1 IP.
	ngThat := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ngThat.Close()
	now := time.Now()
	ngThat.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.40.1", "TR", 20, 10), // chỉ 1 IP -> XA không được bốc
		ngTaoMay("198.51.41.1", "JP", 20, 10),
		ngTaoMay("198.51.41.2", "JP", 20, 10), // 2 IP -> hợp lệ
	}, now)
	for i := 0; i < 20; i++ {
		tt := ngThat.ThuTu(ccNgauNhien, "")
		if len(tt) != 1 || tt[0] != "JP" {
			t.Fatalf("XA chỉ được bốc nước >= 2 IP (JP), nhận %v", tt)
		}
	}
}

func TestTrangThaiChonVaCCLucNoiDaNoiVaKhoiPhuc(t *testing.T) {
	cuURL := ngRbxURL
	defer func() { ngRbxURL = cuURL }()

	var demRbx atomic.Int32
	srvDat := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		demRbx.Add(1)
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("<html>roblox login</html>"))
	}))
	defer srvDat.Close()
	ngRbxURL = "http://www.roblox.com/login"

	choMo := make(chan struct{})
	dangMo := make(chan struct{}, 4)
	var seq atomic.Int32
	var lrCuoi *chonLoiRaGia
	var lrMu sync.Mutex

	taoNguon := func(chanDau bool) *chonNguonGia {
		var daChan atomic.Bool
		return &chonNguonGia{
			nuoc:    []NuocTT{{CC: "SG", Loai: "nhanh", VPN: 2, Rbx: 1}, {CC: "JP", Loai: "nhanh", VPN: 2, Rbx: 1}},
			thuTuFn: func(string, string) []string { return []string{"SG", "JP"} },
			moFn: func(ctx context.Context, cc string, _ map[string]bool) (LoiRa, error) {
				if chanDau && daChan.CompareAndSwap(false, true) {
					dangMo <- struct{}{}
					select {
					case <-choMo:
					case <-ctx.Done():
						return nil, ctx.Err()
					}
				}
				n := seq.Add(1)
				lr := chonLoiRaMoi("vpn", cc, fmt.Sprintf("198.51.50.%d", n), srvDat.Listener.Addr().String())
				lrMu.Lock()
				lrCuoi = lr
				lrMu.Unlock()
				return lr, nil
			},
		}
	}

	dir := t.TempDir()
	var logMu sync.Mutex
	var logs []string
	ghiLog := func(f string, a ...any) {
		logMu.Lock()
		logs = append(logs, fmt.Sprintf(f, a...))
		logMu.Unlock()
	}

	ng1 := taoNguon(true)
	be1 := beMoi(ng1, 3, 20)
	ql1 := quanLyMoi(ng1, be1, dir, ghiLog)
	ql1.buocThuLai = []time.Duration{10 * time.Millisecond, 20 * time.Millisecond}

	// 1) Trong lúc đang nối XR lần đầu: Chon="XR", CC="" (rỗng), Trang="noi".
	ketQuaDat := make(chan TTMay, 1)
	go func() {
		tt, err := ql1.Dat(context.Background(), DatReq{May: "p1", MK: "matkhau_1234", CC: ccRoblox})
		if err != nil {
			t.Errorf("Dat XR lỗi: %v", err)
		}
		ketQuaDat <- tt
	}()

	<-dangMo
	ttDangNoi := ql1.TTMay("p1")
	if ttDangNoi.Trang != "noi" || ttDangNoi.Chon != ccRoblox || ttDangNoi.CC != "" {
		t.Fatalf("lúc đang nối XR sai: %+v", ttDangNoi)
	}
	close(choMo)

	// 2) Đã nối xong: Chon="XR", CC="SG", Trang="dang".
	ttDaNoi := <-ketQuaDat
	if ttDaNoi.Trang != "dang" || ttDaNoi.Chon != ccRoblox || ttDaNoi.CC != "SG" {
		t.Fatalf("sau khi nối XR sai: %+v", ttDaNoi)
	}
	lrMu.Lock()
	lr1 := lrCuoi
	lrMu.Unlock()

	// Kiểm tra JSON của nước thường không có trường "chon".
	ttThuong, err := ql1.Dat(context.Background(), DatReq{May: "p2", MK: "matkhau_5678", CC: "JP"})
	if err != nil {
		t.Fatalf("Dat JP lỗi: %v", err)
	}
	rawThuong, _ := json.Marshal(ttThuong)
	if strings.Contains(string(rawThuong), `"chon"`) {
		t.Fatalf("nước thường không được có trường chon: %s", rawThuong)
	}

	// 3) Đường XR chết -> giữ CC gần nhất ("SG") lúc đang nối lại, và nối lại vẫn kiểm Roblox.
	demTruoc := demRbx.Load()
	// Đảm bảo mở đường mới thay vì đường cũ.
	lr1.Close()

	han := time.Now().Add(3 * time.Second)
	for time.Now().Before(han) {
		tt := ql1.TTMay("p1")
		if tt.Trang == "dang" && tt.IP != ttDaNoi.IP {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	ttSauNoiLai := ql1.TTMay("p1")
	if ttSauNoiLai.Trang != "dang" || ttSauNoiLai.Chon != ccRoblox || ttSauNoiLai.CC != "SG" {
		t.Fatalf("sau tự nối lại XR sai: %+v", ttSauNoiLai)
	}
	if demRbx.Load() <= demTruoc {
		t.Fatalf("tự nối lại XR phải kiểm lại web Roblox (trước=%d sau=%d)", demTruoc, demRbx.Load())
	}

	// Nhật ký phải ghi nước thật ("SG"), không ghi "đặt nước XR".
	logMu.Lock()
	toanLog := strings.Join(logs, "\n")
	logMu.Unlock()
	if strings.Contains(toanLog, "đặt nước XR") || !strings.Contains(toanLog, "SG") {
		t.Fatalf("nhật ký phải ghi nước thật SG, thực tế:\n%s", toanLog)
	}

	ql1.Close()
	be1.Close()

	// Kiểm tra may.json lưu "XR".
	bMay, err := os.ReadFile(filepath.Join(dir, "may.json"))
	if err != nil || !strings.Contains(string(bMay), `"XR"`) {
		t.Fatalf("may.json phải lưu XR: err=%v raw=%s", err, string(bMay))
	}

	// 4) Khôi phục sau khi khởi động lại: đang nối có Chon="XR", CC=""; nối xong có Chon="XR", CC="SG".
	choMo = make(chan struct{})
	ng2 := taoNguon(true)
	be2 := beMoi(ng2, 3, 20)
	defer be2.Close()
	ql2 := quanLyMoi(ng2, be2, dir, nil)
	defer ql2.Close()
	ql2.gianKhoiPhuc = 5 * time.Millisecond
	ql2.buocThuLai = []time.Duration{10 * time.Millisecond}

	if err := ql2.KhoiPhuc(); err != nil {
		t.Fatalf("KhoiPhuc lỗi: %v", err)
	}
	ttKP := ql2.TTMay("p1")
	if ttKP.Chon != ccRoblox || ttKP.CC != "" || ttKP.Trang != "noi" {
		t.Fatalf("sau KhoiPhuc lúc chưa có đường sai: %+v", ttKP)
	}
	close(choMo)

	han2 := time.Now().Add(3 * time.Second)
	for time.Now().Before(han2) {
		if ql2.TTMay("p1").Trang == "dang" {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	ttKPXong := ql2.TTMay("p1")
	if ttKPXong.Trang != "dang" || ttKPXong.Chon != ccRoblox || ttKPXong.CC != "SG" {
		t.Fatalf("sau KhoiPhuc nối xong sai: %+v", ttKPXong)
	}
}

func TestTorDemIPKhacNhauTuJSONMau(t *testing.T) {
	mau := `{
		"relays": [
			{"country":"us","exit_addresses":["198.51.100.1"],"or_addresses":["203.0.113.1:9001"]},
			{"country":"US","exit_addresses":["198.51.100.1"],"or_addresses":["203.0.113.2:9001"]},
			{"country":"us","exit_addresses":["198.51.100.2","198.51.100.3"],"or_addresses":["203.0.113.3:9001"]},
			{"country":"de","or_addresses":["[2001:db8::1]:9001","198.51.101.10:9001","198.51.101.11:9001"]},
			{"country":"de","or_addresses":["198.51.101.10:443"]},
			{"country":"tr","or_addresses":["198.51.102.5:9001"]}
		]
	}`
	kq := torDemIPOnionoo(mau)
	if kq["US"] != 3 {
		t.Fatalf("US phải có 3 IP khác nhau, nhận %d (%v)", kq["US"], kq)
	}
	if kq["DE"] != 1 {
		t.Fatalf("DE phải lấy IPv4 đầu của or_addresses và gộp trùng còn 1, nhận %d (%v)", kq["DE"], kq)
	}
	if kq["TR"] != 1 {
		t.Fatalf("TR có 1 IP vẫn phải được giữ lại, nhận %d (%v)", kq["TR"], kq)
	}

	// Kiểm tra torNutMacDinh và ngưỡng 1 ở bangNuoc / coNuoc / lamMoiNut.
	cuURL := torUrlOnionoo
	defer func() { torUrlOnionoo = cuURL }()

	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = w.Write([]byte(mau))
	}))
	defer srv.Close()
	torUrlOnionoo = srv.URL

	fakeBin := filepath.Join(t.TempDir(), "tor.exe")
	_ = os.WriteFile(fakeBin, []byte("x"), 0600)
	tq := torQuanLyMoi(fakeBin, t.TempDir(), true, 4, nil)
	defer tq.Close()

	if !tq.coNuoc("TR") || tq.bangNuoc()["US"] != 534 || tq.bangNuoc()["TR"] != 1 {
		t.Fatalf("torNutMacDinh / ngưỡng 1 sai: TR=%v US=%d", tq.coNuoc("TR"), tq.bangNuoc()["US"])
	}
	tq.lamMoiNut(context.Background(), true)
	bn := tq.bangNuoc()
	if bn["US"] != 3 || bn["DE"] != 1 || bn["TR"] != 1 || !tq.coNuoc("TR") {
		t.Fatalf("sau lamMoiNut sai: %v", bn)
	}
}

func TestNuocKhongDemMayCuVaAPINuoc(t *testing.T) {
	cuGian := ngGianKiemNgam
	ngGianKiemNgam = 24 * time.Hour
	defer func() { ngGianKiemNgam = cuGian }()

	ng := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ng.Close()
	now := time.Now()
	ng.ds.gopDanhSach([]*vgMay{
		ngTaoMay("198.51.60.1", "JP", 20, 10), // mới thấy -> tính
		ngTaoMay("198.51.60.2", "JP", 20, 10), // cũ > 24h, chưa từng thành công -> KHÔNG tính
		ngTaoMay("198.51.60.3", "JP", 20, 10), // cũ > 24h nhưng thành công < 24h -> tính
		ngTaoMay("198.51.60.4", "JP", 20, 10), // đang bị phạt -> KHÔNG tính
		ngTaoMay("198.51.61.1", "KR", 30, 10), // 2 máy đều Rbx=-1 -> nước KR Rbx=-1
		ngTaoMay("198.51.61.2", "KR", 30, 10),
		ngTaoMay("198.51.62.1", "AQ", 40, 10), // nước không có trong bảng mặc định -> Rbx=0
	}, now)

	ng.ds.mu.Lock()
	ng.ds.may["198.51.60.2"].ThayLuc = now.Add(-25 * time.Hour).Unix()
	ng.ds.may["198.51.60.3"].ThayLuc = now.Add(-25 * time.Hour).Unix()
	ng.ds.may["198.51.60.3"].ThanhCong = now.Add(-2 * time.Hour).Unix()
	ng.ds.may["198.51.60.4"].phatDen = now.Add(time.Hour)
	ng.ds.may["198.51.61.1"].Rbx = -1
	ng.ds.may["198.51.61.1"].RbxLuc = now.Add(-time.Hour).Unix()
	ng.ds.may["198.51.61.2"].Rbx = -1
	ng.ds.may["198.51.61.2"].RbxLuc = now.Add(-time.Hour).Unix()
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
	if !ok || jp.VPN != 2 || jp.Rbx != 1 {
		t.Fatalf("JP phải có 2 máy tin được và Rbx=1 (mặc định), nhận %+v", jp)
	}
	kr, ok := tim("KR")
	if !ok || kr.Rbx != -1 {
		t.Fatalf("KR có 2 máy thử đều hỏng phải có Rbx=-1, nhận %+v", kr)
	}
	aq, ok := tim("AQ")
	if !ok || aq.Rbx != 0 {
		t.Fatalf("AQ chưa thử và không có trong bảng phải có Rbx=0, nhận %+v", aq)
	}

	// Kiểm tra xuLyNuoc trả thêm "tong" và "chon": ["XR","XA"].
	be := beMoi(ng, 3, 10)
	defer be.Close()
	ql := quanLyMoi(ng, be, t.TempDir(), nil)
	defer ql.Close()
	api := apiMoi("khoa_kiem_thu_1234567890123456", ql, be, ng, nil, nil, func() int64 { return now.Unix() })

	rr := httptest.NewRecorder()
	req := httptest.NewRequest("GET", "/nuoc", nil)
	req.Header.Set("X-Khoa", "khoa_kiem_thu_1234567890123456")
	api.ServeHTTP(rr, req)

	var body struct {
		OK   bool     `json:"ok"`
		Tong int      `json:"tong"`
		Chon []string `json:"chon"`
		Nuoc []NuocTT `json:"nuoc"`
	}
	if err := json.Unmarshal(rr.Body.Bytes(), &body); err != nil {
		t.Fatalf("giải JSON /nuoc lỗi: %v", err)
	}
	if !body.OK || body.Tong != 5 {
		t.Fatalf("GET /nuoc tong sai (2+2+1=5): %+v", body)
	}
	if len(body.Chon) != 2 || body.Chon[0] != "XR" || body.Chon[1] != "XA" {
		t.Fatalf("GET /nuoc chon sai: %v", body.Chon)
	}
}

func TestKiemNgamRbxVaNhipRanhLuon(t *testing.T) {
	cuMo, cuURL, cuGian, cuRanh := vgMo, ngRbxURL, ngGianKiemNgam, ngGianKiemRanh
	defer func() {
		vgMo, ngRbxURL, ngGianKiemNgam, ngGianKiemRanh = cuMo, cuURL, cuGian, cuRanh
	}()
	ngGianKiemNgam = 24 * time.Hour
	ngGianKiemRanh = 30 * time.Millisecond

	var demWebRbx atomic.Int32
	srvDat := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		demWebRbx.Add(1)
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("<html>roblox</html>"))
	}))
	defer srvDat.Close()
	ngRbxURL = "http://www.roblox.com/login"

	var dang, maxDang, demMo atomic.Int32
	var thuTuMu sync.Mutex
	var thuTu []string
	vgMo = func(_ context.Context, m *vgMuc) (LoiRa, error) {
		cur := dang.Add(1)
		for {
			old := maxDang.Load()
			if cur <= old || maxDang.CompareAndSwap(old, cur) {
				break
			}
		}
		defer dang.Add(-1)
		demMo.Add(1)
		thuTuMu.Lock()
		thuTu = append(thuTu, m.IP)
		thuTuMu.Unlock()
		time.Sleep(5 * time.Millisecond)
		return chonLoiRaMoi("vpn", m.CC, m.IP, srvDat.Listener.Addr().String()), nil
	}

	ng := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false, Luon: true}, nil)
	now := time.Now()
	var list []*vgMay
	// 1 máy VN chưa kiểm -> phải ghi Rbx=-1 mà KHÔNG gọi thuRoblox.
	list = append(list, ngTaoMay("198.51.70.1", "VN", 10, 20))
	// 2 máy chưa từng kiểm khác.
	list = append(list, ngTaoMay("198.51.70.2", "JP", 20, 20))
	list = append(list, ngTaoMay("198.51.70.3", "SG", 20, 20))
	// 1 máy máy chủ bạn vừa kiểm trong 6h -> phải bỏ qua.
	list = append(list, ngTaoMay("198.51.70.4", "US", 20, 20))
	// 8 máy có kết quả quá 12h -> đứng sau nhóm chưa từng kiểm, tổng mỗi nhịp tối đa 8 máy.
	for i := 1; i <= 8; i++ {
		list = append(list, ngTaoMay(fmt.Sprintf("198.51.71.%d", i), "DE", 30, 20))
	}
	ng.ds.gopDanhSach(list, now)
	ng.ds.mu.Lock()
	ng.ds.may["198.51.70.4"].ThanhCong = now.Add(-2 * time.Hour).Unix()
	ng.ds.may["198.51.70.4"].BanLuc = now.Add(-2 * time.Hour).Unix()
	for i := 1; i <= 8; i++ {
		m := ng.ds.may[fmt.Sprintf("198.51.71.%d", i)]
		m.ThanhCong = now.Add(-15 * time.Hour).Unix()
		m.RbxLuc = now.Add(-15 * time.Hour).Unix()
	}
	ng.ds.mu.Unlock()

	// Chờ nhịp rảnh chạy xong ít nhất 1 vòng (8 máy).
	han := time.Now().Add(3 * time.Second)
	for time.Now().Before(han) && demMo.Load() < 8 {
		time.Sleep(15 * time.Millisecond)
	}
	ng.Close()

	if demMo.Load() < 8 {
		t.Fatalf("nhịp rảnh Luon=true phải kiểm được ít nhất 8 máy, thực tế %d", demMo.Load())
	}
	if maxDang.Load() > 1 {
		t.Fatalf("nhịp rảnh chỉ được chạy 1 luồng, thực tế %d", maxDang.Load())
	}

	thuTuMu.Lock()
	// 3 máy đầu phải là 3 máy chưa từng kiểm (198.51.70.1..3), và 198.51.70.4 phải bị bỏ qua.
	for _, ip := range thuTu {
		if ip == "198.51.70.4" {
			thuTuMu.Unlock()
			t.Fatal("máy vừa được máy chủ bạn kiểm trong 6 giờ phải bị bỏ qua")
		}
	}
	for i := 0; i < 3; i++ {
		if !strings.HasPrefix(thuTu[i], "198.51.70.") {
			thuTuMu.Unlock()
			t.Fatalf("3 máy đầu phải là máy chưa từng kiểm, nhận %v", thuTu[:5])
		}
	}
	thuTuMu.Unlock()

	ng.ds.mu.Lock()
	mVN := ng.ds.may["198.51.70.1"]
	mJP := ng.ds.may["198.51.70.2"]
	ng.ds.mu.Unlock()
	if mVN.Rbx != -1 || mVN.RbxLuc == 0 {
		t.Fatalf("máy VN phải ghi Rbx=-1, nhận %+v", mVN)
	}
	if mJP.Rbx != 1 || mJP.RbxLuc == 0 {
		t.Fatalf("máy JP mở được Roblox phải ghi Rbx=1, nhận %+v", mJP)
	}
	if demWebRbx.Load() >= demMo.Load() {
		t.Fatalf("máy VN không được gọi thuRoblox (web=%d, mo=%d)", demWebRbx.Load(), demMo.Load())
	}
}

func Test30LuotXRSongSongKhongKet(t *testing.T) {
	cuURL := ngRbxURL
	defer func() { ngRbxURL = cuURL }()

	srvDat := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		time.Sleep(15 * time.Millisecond)
		w.WriteHeader(http.StatusOK)
		_, _ = w.Write([]byte("<html>roblox ok</html>"))
	}))
	defer srvDat.Close()
	ngRbxURL = "http://www.roblox.com/login"

	var seq atomic.Int32
	ccs := []string{"JP", "SG", "US", "DE", "NL"}
	ng := &chonNguonGia{
		nuoc: []NuocTT{
			{CC: "JP", Loai: "nhanh", VPN: 10, Rbx: 1},
			{CC: "SG", Loai: "nhanh", VPN: 10, Rbx: 1},
			{CC: "US", Loai: "nhanh", VPN: 10, Rbx: 1},
			{CC: "DE", Loai: "nhanh", VPN: 10, Rbx: 1},
			{CC: "NL", Loai: "nhanh", VPN: 10, Rbx: 1},
		},
		thuTuFn: func(string, string) []string {
			idx := int(seq.Add(1)) % len(ccs)
			out := make([]string, 0, len(ccs))
			for i := 0; i < len(ccs); i++ {
				out = append(out, ccs[(idx+i)%len(ccs)])
			}
			return out
		},
		moFn: func(_ context.Context, cc string, _ map[string]bool) (LoiRa, error) {
			time.Sleep(20 * time.Millisecond)
			n := seq.Add(1)
			return chonLoiRaMoi("vpn", cc, fmt.Sprintf("198.51.%d.%d", (n/200)+80, (n%200)+1), srvDat.Listener.Addr().String()), nil
		},
	}

	be := beMoi(ng, 3, 20)
	defer be.Close()

	const soKhach = 30
	var wg sync.WaitGroup
	errs := make(chan error, soKhach)
	t0 := time.Now()
	for i := 0; i < soKhach; i++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			defer cancel()
			d, err := be.Lay(ctx, ccRoblox, nil)
			if err != nil {
				errs <- err
				return
			}
			if d.TT().CC == "VN" || d.TT().CC == "" {
				errs <- fmt.Errorf("nước ra sai: %+v", d.TT())
			}
			time.Sleep(10 * time.Millisecond)
			be.Tra(d)
		}()
	}
	wg.Wait()
	close(errs)
	for err := range errs {
		t.Fatalf("lượt XR song song lỗi: %v", err)
	}
	// Nếu bị khoá tuần tự 30 lượt * (20+15+10)ms > 1.35s; chạy song song phải xong rất nhanh.
	if dt := time.Since(t0); dt > 3*time.Second {
		t.Fatalf("30 lượt XR song song quá chậm (có dấu hiệu khoá nhau): %v", dt)
	}
}

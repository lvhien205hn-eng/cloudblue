// danhsach_test.go — kiểm thử tải đầy đủ/đi vòng gương, giữ 7 ngày/bỏ sớm, lưu gọn/phạt, chia sẻ /ds /gop và chạy nền luon=true.
// 02/01r7 · #180
package main

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func dsTaoCSV(rows ...struct {
	ip   string
	cc   string
	cong int
	udp  bool
}) string {
	var sb strings.Builder
	sb.WriteString("*vpn_servers\n#HostName,IP,Score,Ping,Speed,CountryLong,CountryShort,NumVpnSessions,Uptime,TotalUsers,TotalTraffic,LogType,Operator,Message,OpenVPN_ConfigData_Base64\n")
	for _, r := range rows {
		proto := "tcp"
		if r.udp {
			proto = "udp"
		}
		ovpn := fmt.Sprintf("proto %s\nremote %s %d\n%s\n", proto, r.ip, r.cong, vgMauMacDinh)
		b64 := base64.StdEncoding.EncodeToString([]byte(ovpn))
		sb.WriteString(fmt.Sprintf("vpn-%s,%s,100000,25,25000000,Country,%s,10,1000,100,1000,2weeks,op,,%s\n",
			r.ip, r.ip, r.cc, b64))
	}
	return sb.String()
}

func dsTaoMayThat(ip, cc string, cong int, udp bool) *vgMay {
	proto := "tcp"
	if udp {
		proto = "udp"
	}
	ovpn := fmt.Sprintf("proto %s\nremote %s %d\n%s\n", proto, ip, cong, vgMauMacDinh)
	c, err := parseOvpn(ovpn)
	if err != nil {
		panic(err)
	}
	c.Host = ip
	return &vgMay{
		Ten:  "vpn-" + ip,
		IP:   ip,
		CC:   cc,
		Ping: 25,
		Mbps: 25,
		B64:  base64.StdEncoding.EncodeToString([]byte(ovpn)),
		Conf: c,
	}
}

func TestTaiDayDuDiVongVaSitesHong(t *testing.T) {
	cuChinhS, cuChinhH, cuGuong := vgUrlChinhS, vgUrlChinhH, vgUrlGuongList
	cuChoHTTPS := vgChoHTTPS
	defer func() {
		vgUrlChinhS, vgUrlChinhH, vgUrlGuongList = cuChinhS, cuChinhH, cuGuong
		vgChoHTTPS = cuChoHTTPS
	}()
	vgChoHTTPS = 50 * time.Millisecond

	// Tạo trang chính + 8 gương httptest để kiểm tra: đầy đủ gọi đủ 8 gương (song song <= 6),
	// thường đi vòng hết mọi gương, và sites.aspx hỏng vẫn dùng gương đã lưu trong vpngate.json.
	chinhSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, dsTaoCSV(struct {
			ip   string
			cc   string
			cong int
			udp  bool
		}{"198.51.100.1", "JP", 443, false}))
	}))
	defer chinhSrv.Close()

	const soGuong = 8
	var dangChay, maxSong int32
	demGuong := make([]int32, soGuong)
	guongSrvs := make([]*httptest.Server, soGuong)
	var htmlBuilder strings.Builder
	for i := 0; i < soGuong; i++ {
		idx := i
		srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if strings.Contains(r.Header.Get("Accept-Encoding"), "gzip") {
				// Gương thật treo hẳn khi bị hỏi kiểu nén: trả 200 rồi không gửi byte nào (đo 02/01/2027).
				w.WriteHeader(http.StatusOK)
				w.(http.Flusher).Flush()
				select {
				case <-r.Context().Done():
				case <-time.After(3 * time.Second):
				}
				return
			}
			cur := atomic.AddInt32(&dangChay, 1)
			for {
				old := atomic.LoadInt32(&maxSong)
				if cur <= old || atomic.CompareAndSwapInt32(&maxSong, old, cur) {
					break
				}
			}
			defer atomic.AddInt32(&dangChay, -1)
			atomic.AddInt32(&demGuong[idx], 1)
			time.Sleep(35 * time.Millisecond)
			ip := fmt.Sprintf("203.0.113.%d", idx+10)
			_, _ = io.WriteString(w, dsTaoCSV(struct {
				ip   string
				cc   string
				cong int
				udp  bool
			}{ip, "US", 1194 + idx, idx%2 == 1}))
		}))
		guongSrvs[idx] = srv
		defer srv.Close()
		htmlBuilder.WriteString(fmt.Sprintf(`<a href="%s/">mirror %d</a>`, srv.URL, idx))
	}

	var sitesHong atomic.Bool
	sitesSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if sitesHong.Load() {
			w.WriteHeader(http.StatusInternalServerError)
			return
		}
		_, _ = io.WriteString(w, htmlBuilder.String())
	}))
	defer sitesSrv.Close()

	vgUrlChinhS = chinhSrv.URL
	vgUrlChinhH = chinhSrv.URL
	vgUrlGuongList = sitesSrv.URL

	dir := t.TempDir()
	ds := vgDanhSachMoi(dir, nil)
	defer ds.dongLuu()

	// 1) Lượt đầu tiên (chưa có máy) → ĐẦY ĐỦ: phải gọi mọi gương, song song <= 6.
	ds.lamMoiSo(context.Background(), false, 2)
	ds.mu.Lock()
	soMay := len(ds.may)
	soGoc := len(ds.goc)
	coDu := !ds.taiDuCuoi.IsZero()
	ds.mu.Unlock()
	if soMay != 1+soGuong {
		t.Fatalf("lượt đầy đủ phải gộp đủ %d máy, nhận %d", 1+soGuong, soMay)
	}
	if soGoc != soGuong || !coDu {
		t.Fatalf("phải lưu đủ %d gương và mốc đầy đủ, goc=%d coDu=%v", soGuong, soGoc, coDu)
	}
	if atomic.LoadInt32(&maxSong) > vgSongGuong {
		t.Fatalf("tối đa %d gương chạy cùng lúc, thực tế %d", vgSongGuong, maxSong)
	}
	for i := 0; i < soGuong; i++ {
		if atomic.LoadInt32(&demGuong[i]) != 1 {
			t.Fatalf("lượt đầy đủ phải gọi gương %d đúng 1 lần, nhận %d", i, demGuong[i])
		}
	}

	// 2) Lượt THƯỜNG (soGuong=2): chạy 4 lượt liên tiếp → mỗi gương được gọi thêm đúng 1 lần (đi vòng đủ 8 gương).
	for i := 0; i < soGuong; i++ {
		atomic.StoreInt32(&demGuong[i], 0)
	}
	for luot := 0; luot < 4; luot++ {
		ds.lamMoiSo(context.Background(), true, 2)
	}
	for i := 0; i < soGuong; i++ {
		if got := atomic.LoadInt32(&demGuong[i]); got != 1 {
			t.Fatalf("4 lượt thường (2 gương/lượt) phải đi vòng qua gương %d đúng 1 lần, nhận %d", i, got)
		}
	}

	// Lượt thường với soGuong=1 (rảnh): 1 lượt chỉ gọi đúng 1 gương kế tiếp.
	for i := 0; i < soGuong; i++ {
		atomic.StoreInt32(&demGuong[i], 0)
	}
	ds.lamMoiSo(context.Background(), true, 1)
	tongGoi := int32(0)
	for i := 0; i < soGuong; i++ {
		tongGoi += atomic.LoadInt32(&demGuong[i])
	}
	if tongGoi != 1 {
		t.Fatalf("lượt rảnh soGuong=1 phải gọi đúng 1 gương, thực tế %d", tongGoi)
	}

	// 3) Khởi tạo kho mới đọc lại vpngate.json + làm hỏng sites.aspx → vẫn dùng gương đã lưu!
	ds.dongLuu()
	sitesHong.Store(true)
	for i := 0; i < soGuong; i++ {
		atomic.StoreInt32(&demGuong[i], 0)
	}
	ds2 := vgDanhSachMoi(dir, nil)
	defer ds2.dongLuu()
	ds2.mu.Lock()
	if len(ds2.goc) != soGuong {
		ds2.mu.Unlock()
		t.Fatalf("đọc lại vpngate.json phải giữ %d gương, nhận %d", soGuong, len(ds2.goc))
	}
	// Ép mốc đầy đủ quá 12 giờ để buộc thử sites.aspx (sẽ lỗi 500) rồi lùi về gương đã lưu.
	ds2.taiDuCuoi = time.Now().Add(-13 * time.Hour)
	ds2.mu.Unlock()

	ds2.lamMoiSo(context.Background(), false, 2)
	for i := 0; i < soGuong; i++ {
		if got := atomic.LoadInt32(&demGuong[i]); got != 1 {
			t.Fatalf("sites.aspx hỏng vẫn phải dùng gương đã lưu (gương %d gọi %d lần)", i, got)
		}
	}
}

func TestTrangChamKhongChanChoCoVaKhongBiHuy(t *testing.T) {
	cuChinhS, cuChinhH, cuGuong := vgUrlChinhS, vgUrlChinhH, vgUrlGuongList
	cuTrang, cuLuotDu, cuChoHTTPS := vgHanTaiTrang, vgHanLuotDu, vgChoHTTPS
	defer func() {
		vgUrlChinhS, vgUrlChinhH, vgUrlGuongList = cuChinhS, cuChinhH, cuGuong
		vgHanTaiTrang, vgHanLuotDu, vgChoHTTPS = cuTrang, cuLuotDu, cuChoHTTPS
	}()
	vgChoHTTPS = 30 * time.Millisecond
	vgHanTaiTrang = 4 * time.Second
	vgHanLuotDu = 5 * time.Second

	// Trang chính trả ngay lập tức.
	chinhSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, dsTaoCSV(struct {
			ip   string
			cc   string
			cong int
			udp  bool
		}{"198.51.100.10", "JP", 443, false}))
	}))
	defer chinhSrv.Close()

	// Gương chậm 350ms (sau khi choCo đã trả về nhưng vẫn hoàn thành và KHÔNG bị huỷ).
	var biHuy atomic.Bool
	nhaGuong := make(chan struct{})
	guongCham := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		select {
		case <-nhaGuong:
		case <-r.Context().Done():
			biHuy.Store(true)
			return
		}
		_, _ = io.WriteString(w, dsTaoCSV(struct {
			ip   string
			cc   string
			cong int
			udp  bool
		}{"203.0.113.55", "KR", 1194, true}))
	}))
	defer guongCham.Close()

	sitesSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, fmt.Sprintf(`<a href="%s/">slow</a>`, guongCham.URL))
	}))
	defer sitesSrv.Close()

	vgUrlChinhS = chinhSrv.URL
	vgUrlChinhH = chinhSrv.URL
	vgUrlGuongList = sitesSrv.URL

	ds := vgDanhSachMoi(t.TempDir(), nil)
	defer ds.dongLuu()

	// Gọi choCo với ctx ngắn; phải trả về ngay khi có trang chính (< 400ms).
	cNgan, huyNgan := context.WithTimeout(context.Background(), 2*time.Second)
	t0 := time.Now()
	ds.choCo(cNgan)
	huyNgan() // huỷ luôn ctx của khách sau khi choCo trả về
	if dt := time.Since(t0); dt > 400*time.Millisecond {
		t.Fatalf("choCo bị trang chậm chặn quá lâu: %v", dt)
	}

	ds.mu.Lock()
	co1 := ds.may["198.51.100.10"] != nil
	ds.mu.Unlock()
	if !co1 {
		t.Fatal("choCo trả về nhưng chưa có máy từ trang chính")
	}

	// Chờ chút rồi nhả gương chậm → lượt tải đang dở KHÔNG được bị huỷ và phải gộp thêm máy từ gương chậm.
	time.Sleep(120 * time.Millisecond)
	close(nhaGuong)

	deadline := time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		ds.mu.Lock()
		co2 := ds.may["203.0.113.55"] != nil
		tai := ds.dangTai
		ds.mu.Unlock()
		if co2 && !tai {
			break
		}
		time.Sleep(20 * time.Millisecond)
	}
	if biHuy.Load() {
		t.Fatal("gương chậm bị huỷ khi choCo trả về")
	}
	ds.mu.Lock()
	co2 := ds.may["203.0.113.55"] != nil
	ds.mu.Unlock()
	if !co2 {
		t.Fatal("lượt tải đang dở phải gộp nốt máy từ gương chậm")
	}

	// Kiểm tra trang treo quá hạn lượt đầy đủ thì bị bỏ, nhưng máy về kịp vẫn được giữ.
	vgHanTaiTrang = 120 * time.Millisecond
	vgHanLuotDu = 180 * time.Millisecond
	treoSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		<-r.Context().Done()
	}))
	defer treoSrv.Close()
	sitesTreo := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		_, _ = io.WriteString(w, fmt.Sprintf(`<a href="%s/">hang</a>`, treoSrv.URL))
	}))
	defer sitesTreo.Close()
	vgUrlGuongList = sitesTreo.URL

	dsTreo := vgDanhSachMoi(t.TempDir(), nil)
	defer dsTreo.dongLuu()
	t1 := time.Now()
	dsTreo.lamMoiSo(context.Background(), true, 2)
	if dt := time.Since(t1); dt > time.Second {
		t.Fatalf("lượt đầy đủ có gương treo phải kết thúc đúng hạn, thực tế %v", dt)
	}
	dsTreo.mu.Lock()
	coChinh := dsTreo.may["198.51.100.10"] != nil
	dsTreo.mu.Unlock()
	if !coChinh {
		t.Fatal("gương treo bị bỏ nhưng máy từ trang chính vẫn phải được giữ")
	}
}

func TestGiu7NgayBoSomGioiHan6000VaConTinDuoc(t *testing.T) {
	ds := vgDanhSachMoi(t.TempDir(), nil)
	defer ds.dongLuu()

	now := time.Now()
	ds.gopDanhSach([]*vgMay{
		dsTaoMayThat("198.51.100.1", "JP", 443, false), // thấy 5 ngày trước, chưa lỗi → giữ
		dsTaoMayThat("198.51.100.2", "JP", 443, false), // thấy 8 ngày trước, nhưng nối được 2 ngày trước → giữ
		dsTaoMayThat("198.51.100.3", "JP", 443, false), // thấy 8 ngày trước, nối được 8 ngày trước → bỏ (> 7 ngày)
		dsTaoMayThat("198.51.100.4", "JP", 443, false), // vắng 25h, loiLien=4, không nối được trong 24h → bỏ sớm
		dsTaoMayThat("198.51.100.5", "JP", 443, false), // vắng 25h, loiLien=4, nhưng nối được 2h trước → giữ
		dsTaoMayThat("198.51.100.6", "JP", 443, false), // vắng 25h, loiLien=3 → giữ
	}, now)

	ds.mu.Lock()
	ds.may["198.51.100.1"].ThayLuc = now.Add(-5 * 24 * time.Hour).Unix()
	ds.may["198.51.100.2"].ThayLuc = now.Add(-8 * 24 * time.Hour).Unix()
	ds.may["198.51.100.2"].ThanhCong = now.Add(-2 * 24 * time.Hour).Unix()
	ds.may["198.51.100.3"].ThayLuc = now.Add(-8 * 24 * time.Hour).Unix()
	ds.may["198.51.100.3"].ThanhCong = now.Add(-8 * 24 * time.Hour).Unix()
	ds.may["198.51.100.4"].ThayLuc = now.Add(-25 * time.Hour).Unix()
	ds.may["198.51.100.4"].loiLien = 4
	ds.may["198.51.100.4"].ThanhCong = now.Add(-30 * time.Hour).Unix()
	ds.may["198.51.100.5"].ThayLuc = now.Add(-25 * time.Hour).Unix()
	ds.may["198.51.100.5"].loiLien = 4
	ds.may["198.51.100.5"].ThanhCong = now.Add(-2 * time.Hour).Unix()
	ds.may["198.51.100.6"].ThayLuc = now.Add(-25 * time.Hour).Unix()
	ds.may["198.51.100.6"].loiLien = 3

	ds.catGiamLocked(now)

	co := func(ip string) bool { return ds.may[ip] != nil }
	if !co("198.51.100.1") || !co("198.51.100.2") || !co("198.51.100.5") || !co("198.51.100.6") {
		t.Fatalf("bỏ nhầm máy phải giữ: .1=%v .2=%v .5=%v .6=%v", co("198.51.100.1"), co("198.51.100.2"), co("198.51.100.5"), co("198.51.100.6"))
	}
	if co("198.51.100.3") {
		t.Fatal("máy quá 7 ngày phải bị bỏ")
	}
	if co("198.51.100.4") {
		t.Fatal("máy vắng >24h + loiLien>=4 + không nối được trong 24h phải bị bỏ sớm")
	}

	// Kiểm tra conTinDuoc.
	if ds.may["198.51.100.1"].conTinDuoc(now) {
		t.Fatal("máy vắng 5 ngày và không nối được trong 24h không được conTinDuoc")
	}
	if !ds.may["198.51.100.5"].conTinDuoc(now) {
		t.Fatal("máy nối được 2h trước và không đang bị phạt phải conTinDuoc")
	}
	ds.may["198.51.100.5"].phatDen = now.Add(10 * time.Minute)
	if ds.may["198.51.100.5"].conTinDuoc(now) {
		t.Fatal("máy đang bị phạt không được conTinDuoc")
	}

	// Kiểm tra giới hạn 6000 máy: vượt thì bỏ máy cũ nhất.
	ds.may = make(map[string]*vgMuc, 6005)
	mauConf := vgLayMauMacDinhConf()
	for i := 0; i < 6005; i++ {
		ip := fmt.Sprintf("198.%d.%d.%d", 51+(i/65536), (i/256)%256, i%256)
		ds.may[ip] = &vgMuc{
			IP:      ip,
			CC:      "JP",
			Cong:    443,
			ThayLuc: now.Add(-time.Duration(6005-i) * time.Second).Unix(),
			conf:    vgDungConfTuMau(mauConf, ip, 443, false),
		}
	}
	ds.catGiamLocked(now)
	if len(ds.may) != vgToiDaMay {
		t.Fatalf("giới hạn phải đúng %d máy, nhận %d", vgToiDaMay, len(ds.may))
	}
	// 5 máy cũ nhất (i=0..4) phải bị loại, máy mới nhất (i=6004) phải còn.
	if ds.may["198.51.0.0"] != nil || ds.may["198.51.0.4"] != nil {
		t.Fatal("các máy có mốc cũ nhất phải bị bỏ khi vượt 6000")
	}
	if ds.may["198.51.23.116"] == nil { // 6004 = 23*256 + 116
		t.Fatal("máy mới nhất phải được giữ lại")
	}
	ds.mu.Unlock()
}

func TestLuuDocPhatTepGonTepCuVaGopLuu(t *testing.T) {
	cuGian := vgGianLuu
	defer func() { vgGianLuu = cuGian }()
	vgGianLuu = 200 * time.Millisecond

	dir := t.TempDir()
	ds := vgDanhSachMoi(dir, nil)
	now := time.Now()
	ds.gopDanhSach([]*vgMay{
		dsTaoMayThat("198.51.100.11", "JP", 443, false),
		dsTaoMayThat("198.51.100.12", "US", 1194, true),
	}, now)

	ds.mu.Lock()
	ds.may["198.51.100.11"].phatDen = now.Add(2 * time.Hour)
	ds.may["198.51.100.11"].loiLien = 2
	// Đặt mốc phạt quá 6 giờ để kiểm tra đọc lại tự cắt về <= 6 giờ.
	ds.may["198.51.100.12"].phatDen = now.Add(20 * time.Hour)
	ds.may["198.51.100.12"].loiLien = 5
	ds.goc = []string{"http://203.0.113.1:8080/api/iphone/"}
	ds.taiDuCuoi = now
	ds.mu.Unlock()

	// Lần 1 ghi ngay.
	if err := ds.luuTep(); err != nil {
		t.Fatalf("luuTep lần 1 lỗi: %v", err)
	}
	// Kiểm tra tệp lưu gọn: có "mau", "cong", "udp", "guong", "du", KHÔNG có "b64".
	rawBytes, err := os.ReadFile(filepath.Join(dir, "vpngate.json"))
	if err != nil {
		t.Fatal(err)
	}
	rawStr := string(rawBytes)
	if strings.Contains(rawStr, `"b64"`) {
		t.Fatalf("tệp kiểu mới không được ghi b64 từng máy: %s", rawStr)
	}
	if !strings.Contains(rawStr, `"mau"`) || !strings.Contains(rawStr, `"cong"`) || !strings.Contains(rawStr, `"guong"`) || !strings.Contains(rawStr, `"du"`) {
		t.Fatalf("tệp kiểu mới thiếu trường bắt buộc: %s", rawStr)
	}

	// Kiểm tra gộp lời gọi luuTep dồn dập: tự ghi ra tệp sau vgGianLuu và dongLuu ghi nốt lần cuối.
	ds.gopDanhSach([]*vgMay{dsTaoMayThat("198.51.100.13", "DE", 1195, true)}, now)
	_ = ds.luuTep() // trong vòng vgGianLuu → hoãn lại, đánh dấu luuBan
	_ = ds.luuTep()
	// Chưa hết vgGianLuu nên máy .13 chưa có trên đĩa.
	bTruoc, _ := os.ReadFile(filepath.Join(dir, "vpngate.json"))
	if strings.Contains(string(bTruoc), "198.51.100.13") {
		t.Fatal("luuTep dồn dập trong cửa sổ gộp phải hoãn ghi")
	}
	// Sau vgGianLuu, bộ hẹn phải tự ghi máy .13 ra tệp mà không cần gọi thêm.
	hanGhi := time.Now().Add(vgGianLuu + 500*time.Millisecond)
	for time.Now().Before(hanGhi) {
		bHen, _ := os.ReadFile(filepath.Join(dir, "vpngate.json"))
		if strings.Contains(string(bHen), "198.51.100.13") {
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	bHen, _ := os.ReadFile(filepath.Join(dir, "vpngate.json"))
	if !strings.Contains(string(bHen), "198.51.100.13") {
		t.Fatal("luuTep hoãn phải tự ghi ra tệp trong vòng vgGianLuu")
	}
	// Gọi thêm 1 thay đổi trong cửa sổ mới rồi dongLuu() → phải ghi nốt ngay lập tức.
	ds.gopDanhSach([]*vgMay{dsTaoMayThat("198.51.100.14", "FR", 1196, false)}, now)
	_ = ds.luuTep()
	ds.dongLuu()
	bSau, _ := os.ReadFile(filepath.Join(dir, "vpngate.json"))
	if !strings.Contains(string(bSau), "198.51.100.14") {
		t.Fatal("dongLuu() phải ghi nốt thay đổi chưa lưu")
	}

	// Đọc lại từ đĩa: kiểm tra trạng thái phạt và conf.
	dsDoc := vgDanhSachMoi(dir, nil)
	defer dsDoc.dongLuu()
	dsDoc.mu.Lock()
	m11 := dsDoc.may["198.51.100.11"]
	m12 := dsDoc.may["198.51.100.12"]
	m13 := dsDoc.may["198.51.100.13"]
	dsDoc.mu.Unlock()
	if m11 == nil || m11.loiLien != 2 || !time.Now().Before(m11.phatDen) || m11.conf == nil || m11.conf.Port != 443 || m11.conf.Proto != "tcp" {
		t.Fatalf("đọc lại máy .11 sai: %+v", m11)
	}
	if m12 == nil || m12.loiLien != 5 || time.Until(m12.phatDen) > 6*time.Hour+5*time.Second || m12.conf == nil || m12.conf.Proto != "udp" || m12.conf.Port != 1194 {
		t.Fatalf("đọc lại máy .12 (cắt phạt <= 6h + udp) sai: %+v", m12)
	}
	if m13 == nil || m13.conf == nil || m13.conf.Port != 1195 || m13.conf.Proto != "udp" {
		t.Fatalf("đọc lại máy .13 sai: %+v", m13)
	}

	// Đọc tệp kiểu cũ (có b64, không có mau/cong/udp).
	dirCu := t.TempDir()
	ovpnCu := fmt.Sprintf("proto udp\nremote 198.51.100.88 1888\n%s\n", vgMauMacDinh)
	b64Cu := base64.StdEncoding.EncodeToString([]byte(ovpnCu))
	tepCu := fmt.Sprintf(`{"t":%d,"may":[{"ten":"cu","ip":"198.51.100.88","cc":"SG","b64":%q,"thay":%d,"phat":%d,"loi":3}]}`,
		now.Unix(), b64Cu, now.Unix(), now.Add(30*time.Minute).Unix())
	if err := os.WriteFile(filepath.Join(dirCu, "vpngate.json"), []byte(tepCu), 0600); err != nil {
		t.Fatal(err)
	}
	dsCu := vgDanhSachMoi(dirCu, nil)
	defer dsCu.dongLuu()
	dsCu.mu.Lock()
	mCu := dsCu.may["198.51.100.88"]
	dsCu.mu.Unlock()
	if mCu == nil || mCu.conf == nil || mCu.conf.Host != "198.51.100.88" || mCu.conf.Port != 1888 || mCu.conf.Proto != "udp" || mCu.loiLien != 3 || !time.Now().Before(mCu.phatDen) {
		t.Fatalf("đọc tệp kiểu cũ (b64) thất bại: %+v", mCu)
	}
}

func TestXuatGopKhoKhacLocDongXauVaTinCuKhongDeTinMoi(t *testing.T) {
	now := time.Now()
	dsA := vgDanhSachMoi(t.TempDir(), nil)
	defer dsA.dongLuu()

	mGoc1 := dsTaoMayThat("198.51.100.21", "JP", 443, false)
	mGoc2 := dsTaoMayThat("203.0.113.22", "KR", 1195, true)
	mPhat := dsTaoMayThat("198.51.100.23", "US", 443, false)
	dsA.gopDanhSach([]*vgMay{mGoc1, mGoc2, mPhat}, now)

	dsA.mu.Lock()
	dsA.may["198.51.100.21"].ThanhCong = now.Add(-10 * time.Minute).Unix()
	dsA.may["198.51.100.21"].MsThat = 45
	dsA.may["198.51.100.21"].MbpsThat = 18.5
	dsA.may["198.51.100.21"].CCThat = "JP"
	dsA.may["198.51.100.21"].IPRa = "198.51.100.21"
	dsA.may["198.51.100.21"].Rbx = 1
	dsA.may["198.51.100.21"].RbxLuc = now.Add(-5 * time.Minute).Unix()

	dsA.may["203.0.113.22"].ThanhCong = now.Add(-2 * time.Minute).Unix() // mới hơn → phải đứng trước
	dsA.may["203.0.113.22"].MsThat = 30
	dsA.may["203.0.113.22"].MbpsThat = 22.0
	dsA.may["203.0.113.22"].CCThat = "SG"
	dsA.may["203.0.113.22"].IPRa = "203.0.113.99"

	dsA.may["198.51.100.23"].phatDen = now.Add(time.Hour) // đang bị phạt → không xuất
	dsA.mu.Unlock()

	rows := dsA.xuatGon(now)
	if len(rows) != 2 {
		t.Fatalf("xuatGon phải xuất đúng 2 máy conTinDuoc, nhận %d", len(rows))
	}
	r0 := rows[0].([]any)
	if r0[0].(string) != "203.0.113.22" {
		t.Fatalf("xuatGon phải xếp ok_luc mới trước, đầu danh sách là %v", r0[0])
	}

	// Mô phỏng truyền qua JSON như thật rồi gộp vào kho B chưa có bản mẫu nào.
	raw, err := json.Marshal(rows)
	if err != nil {
		t.Fatal(err)
	}
	var rowsJSON []any
	if err := json.Unmarshal(raw, &rowsJSON); err != nil {
		t.Fatal(err)
	}

	dsB := vgDanhSachMoi(t.TempDir(), nil)
	defer dsB.dongLuu()
	them := dsB.gopGon(rowsJSON, now)
	if them != 2 {
		t.Fatalf("kho B phải thêm 2 máy mới, nhận %d", them)
	}

	// So khớp conf dựng từ bản mẫu nhúng sẵn với cấu hình gốc (host, cổng, proto, ca, cert, key).
	dsB.mu.Lock()
	b1 := dsB.may["198.51.100.21"]
	b2 := dsB.may["203.0.113.22"]
	dsB.mu.Unlock()
	if b1 == nil || b1.conf == nil || b1.BanLuc == 0 || b1.Rbx != 1 || b1.DoMbpsLuc != b1.ThanhCong {
		t.Fatalf("máy b1 sau gộp sai: %+v", b1)
	}
	if b1.conf.Host != mGoc1.Conf.Host || b1.conf.Port != mGoc1.Conf.Port || b1.conf.Proto != mGoc1.Conf.Proto ||
		!bytes.Equal(b1.conf.CA, mGoc1.Conf.CA) || !bytes.Equal(b1.conf.Cert, mGoc1.Conf.Cert) || !bytes.Equal(b1.conf.Key, mGoc1.Conf.Key) {
		t.Fatal("conf của b1 dựng từ bản mẫu không khớp bản gốc (host/port/proto/ca/cert/key)")
	}
	if b2 == nil || b2.conf == nil || b2.conf.Host != "203.0.113.22" || b2.conf.Port != 1195 || b2.conf.Proto != "udp" ||
		b2.CCThat != "SG" || b2.IPRa != "203.0.113.99" || !bytes.Equal(b2.conf.CA, mGoc2.Conf.CA) {
		t.Fatalf("máy b2 sau gộp sai: %+v", b2)
	}

	// Kiểm tra dòng xấu bị loại sạch.
	ts := now.Unix()
	dongXau := []any{
		[]any{"127.0.0.1", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                  // loopback
		[]any{"10.0.0.1", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                   // nội bộ
		[]any{"192.168.1.5", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                // nội bộ
		[]any{"224.0.0.1", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                  // multicast
		[]any{"2001:db8::1", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                // IPv6 không phải IPv4
		[]any{"198.51.100.30", 0, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},                // cổng 0
		[]any{"198.51.100.31", 70000, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},            // cổng > 65535
		[]any{"198.51.100.32", 443, 2, "JP", "", "", 10.0, 20, ts, 0, 0, 0},              // udp != 0/1
		[]any{"198.51.100.33", 443, 0, "jp", "", "", 10.0, 20, ts, 0, 0, 0},              // cc chữ thường
		[]any{"198.51.100.34", 443, 0, "JPN", "", "", 10.0, 20, ts, 0, 0, 0},             // cc 3 ký tự
		[]any{"198.51.100.35", 443, 0, "JP", "", "khong_phai_ip", 10.0, 20, ts, 0, 0, 0}, // ip_ra sai
		[]any{"198.51.100.36", 443, 0, "JP", "", "", -1.0, 20, ts, 0, 0, 0},              // mbps âm
		[]any{"198.51.100.37", 443, 0, "JP", "", "", math.NaN(), 20, ts, 0, 0, 0},        // mbps NaN
		[]any{"198.51.100.38", 443, 0, "JP", "", "", 10.0, -5, ts, 0, 0, 0},              // ms âm
		[]any{"198.51.100.39", 443, 0, "JP", "", "", 10.0, 20, ts + 700, 0, 0, 0},        // tương lai > 10 phút
		[]any{"198.51.100.40", 443, 0, "JP", "", "", 10.0, 20, ts - 8*86400, 0, 0, 0},    // cũ > 7 ngày
		[]any{"198.51.100.41", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 2, ts},             // rbx ngoài -1,0,1
		[]any{"198.51.100.42", 443, 0, "JP"},                                             // thiếu cột
		"khong_phai_mang",                                                                // sai kiểu dòng
		[]any{"198.51.100.43", 443, 0, "JP", "", "", 10.0, 20, ts, 0, 0, 0},              // 1 dòng đúng duy nhất
	}
	if got := dsB.gopGon(dongXau, now); got != 1 {
		t.Fatalf("phải loại hết 19 dòng xấu và chỉ nhận 1 dòng đúng, nhận %d", got)
	}

	// Kiểm tra tin cũ không đè tin mới, và tin mới hơn lần mình thấy hỏng thì cập nhật + gỡ phạt.
	dsB.mu.Lock()
	// Máy .21 vừa bị chính mình đánh hỏng cách đây 3 phút (loiLien=1 → phatDen = now - 3m + 30m = now + 27m).
	b1.phatDen = now.Add(-3 * time.Minute).Add(ngPhatLoiGoc)
	b1.loiLien = 1
	b1.tungLoi = true
	dsB.mu.Unlock()

	// Tin bạn cũ hơn lần mình thấy hỏng (ok_luc = now - 6 phút) và rbx_luc cũ hơn (-8 phút) → KHÔNG đè, KHÔNG gỡ phạt.
	dsB.gopGon([]any{
		[]any{"198.51.100.21", 443, 0, "JP", "US", "198.51.100.99", 99.0, 5, ts, now.Add(-6 * time.Minute).Unix(), -1, now.Add(-8 * time.Minute).Unix()},
	}, now)
	dsB.mu.Lock()
	if b1.CCThat != "JP" || b1.MbpsThat != 18.5 || b1.Rbx != 1 || b1.phatDen.IsZero() {
		dsB.mu.Unlock()
		t.Fatalf("tin cũ hơn lần thấy hỏng không được đè hoặc gỡ phạt: %+v", b1)
	}
	dsB.mu.Unlock()

	// Tin bạn MỚI HƠN cả ThanhCong lẫn lần thấy hỏng (ok_luc = now - 1 phút) và rbx_luc mới hơn (-1 phút) → cập nhật + gỡ phạt.
	okMoi := now.Add(-1 * time.Minute).Unix()
	dsB.gopGon([]any{
		[]any{"198.51.100.21", 443, 0, "JP", "KR", "198.51.100.77", 31.5, 19, ts, okMoi, -1, okMoi},
	}, now)
	dsB.mu.Lock()
	if b1.ThanhCong != okMoi || b1.CCThat != "KR" || b1.IPRa != "198.51.100.77" || b1.MbpsThat != 31.5 || b1.DoMbpsLuc != okMoi || b1.MsThat != 19 || b1.Rbx != -1 || !b1.phatDen.IsZero() || b1.loiLien != 0 {
		dsB.mu.Unlock()
		t.Fatalf("tin mới hơn phải cập nhật đầy đủ và gỡ phạt: %+v", b1)
	}
	dsB.mu.Unlock()
}

func TestAPIDsGopKhoaKhongDungLanGoiCuoiVaQuaCo(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	khoa := strings.Repeat("d", 24)

	ng0 := nguonGiaMoi(echoAddr)
	defer ng0.Close()
	be0 := beMoi(ng0, 3, 10)
	defer be0.Close()
	ql0 := quanLyMoi(ng0, be0, t.TempDir(), nil)
	defer ql0.Close()

	// 1) layDS / nhanDS nil → trả 404.
	apiNil := apiMoi(khoa, ql0, be0, ng0, nil, nil, nil)
	for _, tc := range []struct{ m, p string }{{"GET", "/ds"}, {"POST", "/gop"}} {
		rec := httptest.NewRecorder()
		req := httptest.NewRequest(tc.m, tc.p, strings.NewReader(`{"v":1,"may":[]}`))
		req.Header.Set("X-Khoa", khoa)
		apiNil.ServeHTTP(rec, req)
		if rec.Code != http.StatusNotFound {
			t.Fatalf("%s %s khi nil phải trả 404, nhận %d", tc.m, tc.p, rec.Code)
		}
	}

	// 2) Chạy thật với *nguonThat qua chayVoi: kiểm khoá, GET /ds → POST /gop, 400 khi hỏng/quá 2MB, không đụng lanGoiCuoi.
	ds := vgDanhSachMoi(t.TempDir(), nil)
	defer ds.dongLuu()
	now := time.Now()
	ds.gopDanhSach([]*vgMay{dsTaoMayThat("198.51.100.61", "JP", 443, false)}, now)

	api := apiMoi(khoa, ql0, be0, ng0, nil, nil, nil)
	api.layDS = func() []any { return ds.xuatGon(time.Now()) }
	api.nhanDS = func(rows []any) (int, int) {
		them := ds.gopGon(rows, time.Now())
		ds.mu.Lock()
		tong := len(ds.may)
		ds.mu.Unlock()
		return them, tong
	}

	// Lùi lastAPI về 1 giờ trước để kiểm tra /ds và /gop KHÔNG cập nhật lanGoiCuoi.
	mocCu := time.Now().Add(-time.Hour)
	api.lastAPI = mocCu.UnixNano()

	// Sai khoá → 403.
	rec := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/ds", nil)
	req.Header.Set("X-Khoa", "sai")
	api.ServeHTTP(rec, req)
	if rec.Code != http.StatusForbidden {
		t.Fatalf("GET /ds sai khoá phải trả 403, nhận %d", rec.Code)
	}

	// Đúng khoá → GET /ds trả v=1 và 1 máy; lanGoiCuoi giữ nguyên.
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodGet, "/ds", nil)
	req.Header.Set("X-Khoa", khoa)
	api.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("GET /ds lỗi: %d %s", rec.Code, rec.Body.String())
	}
	var kqDS map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &kqDS); err != nil {
		t.Fatal(err)
	}
	if kqDS["ok"] != true || int(kqDS["v"].(float64)) != 1 || len(kqDS["may"].([]any)) != 1 {
		t.Fatalf("GET /ds trả sai cấu trúc: %v", kqDS)
	}
	if !api.lanGoiCuoi().Equal(mocCu) {
		t.Fatalf("GET /ds không được cập nhật lanGoiCuoi: %v != %v", api.lanGoiCuoi(), mocCu)
	}

	// POST /gop với thân hợp lệ thêm 1 máy mới; lanGoiCuoi vẫn giữ nguyên.
	thanGop := fmt.Sprintf(`{"ok":true,"v":1,"t":%d,"may":[["203.0.113.62",1194,1,"KR","","",12.5,33,%d,%d,1,%d]]}`,
		now.Unix(), now.Unix(), now.Unix(), now.Unix())
	rec = httptest.NewRecorder()
	req = httptest.NewRequest(http.MethodPost, "/gop", strings.NewReader(thanGop))
	req.Header.Set("X-Khoa", khoa)
	api.ServeHTTP(rec, req)
	if rec.Code != http.StatusOK {
		t.Fatalf("POST /gop lỗi: %d %s", rec.Code, rec.Body.String())
	}
	var kqGop map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &kqGop)
	if kqGop["ok"] != true || int(kqGop["them"].(float64)) != 1 || int(kqGop["tong"].(float64)) != 2 {
		t.Fatalf("POST /gop trả sai: %v", kqGop)
	}
	if !api.lanGoiCuoi().Equal(mocCu) {
		t.Fatalf("POST /gop không được cập nhật lanGoiCuoi: %v != %v", api.lanGoiCuoi(), mocCu)
	}

	// POST /gop hỏng JSON / thiếu may / quá 2 MB → 400 « Dữ liệu không hợp lệ. ».
	for _, body := range []string{`{hong`, `{}`, `{"v":2,"may":[]}`, `{"v":1,"may":"` + strings.Repeat("a", apiMaxBodyGop+10) + `"}`} {
		rec = httptest.NewRecorder()
		req = httptest.NewRequest(http.MethodPost, "/gop", strings.NewReader(body))
		req.Header.Set("X-Khoa", khoa)
		api.ServeHTTP(rec, req)
		if rec.Code != http.StatusBadRequest {
			t.Fatalf("POST /gop dữ liệu xấu phải trả 400, nhận %d", rec.Code)
		}
		var errMap map[string]any
		_ = json.Unmarshal(rec.Body.Bytes(), &errMap)
		if errMap["loi"] != "Dữ liệu không hợp lệ." {
			t.Fatalf("thông báo lỗi sai: %v", errMap)
		}
	}

	// 3) Kiểm tra gắn tự động api.layDS / api.nhanDS trong chayVoi với *nguonThat.
	cuTai := vgTaiNguon
	defer func() { vgTaiNguon = cuTai }()
	vgTaiNguon = func(_ context.Context, _ *rand.Rand, _ func([]*vgMay)) ([]*vgMay, error) {
		return []*vgMay{dsTaoMayThat("198.51.100.71", "JP", 443, false)}, nil
	}
	ngThat := nguonMoi(NguonConf{Dir: t.TempDir(), VPNGate: true, TorOn: false}, nil)
	defer ngThat.Close()
	ngThat.ds.gopDanhSach([]*vgMay{dsTaoMayThat("198.51.100.71", "JP", 443, false)}, now)

	apiAddr := timCongRanh(t)
	ctxChay, cancelChay := context.WithCancel(context.Background())
	doneChay := make(chan error, 1)
	go func() {
		doneChay <- chayVoi(ctxChay, Conf{
			Khoa:  khoa,
			Socks: []string{timCongRanh(t)},
			API:   apiAddr,
			Dir:   t.TempDir(),
		}, ngThat)
	}()
	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(15 * time.Millisecond)
	}
	code, mDS, rawDS := goiAPI(t, apiAddr, khoa, "GET", "/ds", nil)
	if code != 200 || mDS["ok"] != true || len(mDS["may"].([]any)) != 1 {
		t.Fatalf("chayVoi GET /ds lỗi: %d %s", code, rawDS)
	}
	code, mGop, rawGop := goiAPI(t, apiAddr, khoa, "POST", "/gop", map[string]any{
		"v":   1,
		"may": []any{[]any{"203.0.113.72", 1194, 1, "SG", "", "", 15.0, 28, now.Unix(), now.Unix(), 1, now.Unix()}},
	})
	if code != 200 || mGop["ok"] != true || int(mGop["them"].(float64)) != 1 || int(mGop["tong"].(float64)) != 2 {
		t.Fatalf("chayVoi POST /gop lỗi: %d %s", code, rawGop)
	}
	cancelChay()
	if err := <-doneChay; err != nil {
		t.Fatalf("chayVoi tắt lỗi: %v", err)
	}
}

func TestLuonTrueKhongTuThoatVaChayDinhKy(t *testing.T) {
	cuDonVi := chayDonViNghi
	cuBan, cuRanh, cuHan := chayChuKyBan, chayChuKyRanh, chayHanKhach
	defer func() {
		chayDonViNghi = cuDonVi
		chayChuKyBan, chayChuKyRanh, chayHanKhach = cuBan, cuRanh, cuHan
	}()
	chayDonViNghi = 60 * time.Millisecond
	chayChuKyBan = 80 * time.Millisecond
	chayChuKyRanh = 80 * time.Millisecond
	chayHanKhach = 120 * time.Millisecond

	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	khoa := strings.Repeat("l", 24)

	// 1) luon=false + nghi_phut=1 → tự thoát khi rảnh.
	ngTat := nguonGiaMoi(echoAddr)
	defer ngTat.Close()
	ctxTat, cancelTat := context.WithCancel(context.Background())
	defer cancelTat()
	doneTat := make(chan error, 1)
	go func() {
		doneTat <- chayVoi(ctxTat, Conf{
			Khoa:     khoa,
			Socks:    []string{timCongRanh(t)},
			API:      timCongRanh(t),
			Dir:      t.TempDir(),
			NghiPhut: 1,
			Luon:     false,
		}, ngTat)
	}()
	select {
	case err := <-doneTat:
		if err != nil {
			t.Fatalf("luon=false thoát có lỗi: %v", err)
		}
	case <-time.After(2 * time.Second):
		t.Fatal("luon=false với nghi_phut>0 phải tự thoát khi rảnh")
	}

	// 2) luon=true + nghi_phut=1 → KHÔNG tự thoát khi rảnh, và vòng làm mới đổi từ 2 gương (có khách) sang 1 gương (rảnh).
	ngLuon := nguonGiaMoi(echoAddr)
	defer ngLuon.Close()
	var muSo sync.Mutex
	var cacSoGuong []int
	ngLuon.lamMoiHook = func(ctx context.Context, ep bool) {
		if ep {
			muSo.Lock()
			cacSoGuong = append(cacSoGuong, vgLaySoGuong(ctx))
			muSo.Unlock()
		}
	}

	apiAddr := timCongRanh(t)
	ctxLuon, cancelLuon := context.WithCancel(context.Background())
	doneLuon := make(chan error, 1)
	go func() {
		doneLuon <- chayVoi(ctxLuon, Conf{
			Khoa:     khoa,
			Socks:    []string{timCongRanh(t)},
			API:      apiAddr,
			Dir:      t.TempDir(),
			NghiPhut: 1,
			Luon:     true,
		}, ngLuon)
	}()

	// Chờ API sẵn sàng.
	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(15 * time.Millisecond)
	}

	// Chờ quá thời gian nghỉ (60ms * 5 = 300ms): vẫn phải đang chạy và có lượt làm mới khi rảnh (soGuong=1).
	select {
	case err := <-doneLuon:
		t.Fatalf("luon=true không được tự thoát dù nghi_phut>0 (err=%v)", err)
	case <-time.After(360 * time.Millisecond):
	}
	cancelLuon()
	if err := <-doneLuon; err != nil {
		t.Fatalf("luon=true tắt có lỗi: %v", err)
	}

	muSo.Lock()
	co1 := false
	for _, s := range cacSoGuong {
		if s == 1 {
			co1 = true
		}
	}
	muSo.Unlock()
	if !co1 {
		t.Fatalf("luon=true khi rảnh phải gọi làm mới với 1 gương, đã gọi: %v", cacSoGuong)
	}
}

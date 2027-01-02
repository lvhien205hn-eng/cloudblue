package main

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func timCongRanh(t *testing.T) string {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	addr := ln.Addr().String()
	_ = ln.Close()
	return addr
}

func goiAPI(t *testing.T, base, khoa, method, path string, body any) (int, map[string]any, string) {
	t.Helper()
	var r io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			t.Fatal(err)
		}
		r = bytes.NewReader(b)
	}
	req, err := http.NewRequest(method, "http://"+base+path, r)
	if err != nil {
		t.Fatal(err)
	}
	if khoa != "" {
		req.Header.Set("X-Khoa", khoa)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	var m map[string]any
	_ = json.Unmarshal(raw, &m)
	return resp.StatusCode, m, string(raw)
}

func TestAPIVaChayVoiNguonGia(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	apiAddr := timCongRanh(t)
	socksAddr := timCongRanh(t)
	khoa := "khoa_bi_mat_kiem_thu_1234567890"
	dir := t.TempDir()

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoi(ctx, Conf{
			Khoa:     khoa,
			Socks:    []string{socksAddr},
			API:      apiAddr,
			Dir:      dir,
			MoiHam:   3,
			ToiDaHam: 10,
		}, ng)
	}()

	// Chờ API sẵn sàng.
	deadline := time.Now().Add(4 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(25 * time.Millisecond)
	}

	// 1) Sai khoá → 403; đường lạ → 404.
	code, m, _ := goiAPI(t, apiAddr, "sai_khoa", "GET", "/tt", nil)
	if code != 403 || m["ok"] != false {
		t.Fatalf("sai khoá phải trả 403, nhận %d %v", code, m)
	}
	code, _, _ = goiAPI(t, apiAddr, khoa, "GET", "/khong_co", nil)
	if code != 404 {
		t.Fatalf("đường lạ phải trả 404, nhận %d", code)
	}

	// 2) GET /tt (kèm nghe + pid) và GET /nuoc (xếp nhanh trước).
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/tt", nil)
	if code != 200 || m["ok"] != true || m["ver"] != VER {
		t.Fatalf("GET /tt sai: %d %v", code, m)
	}
	if int(m["pid"].(float64)) != os.Getpid() {
		t.Fatalf("GET /tt pid sai: %v != %d", m["pid"], os.Getpid())
	}
	ngheList, ok := m["nghe"].([]any)
	if !ok || len(ngheList) != 1 || ngheList[0].(string) != socksAddr {
		t.Fatalf("GET /tt nghe sai: %v (kỳ vọng [%s])", m["nghe"], socksAddr)
	}
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/nuoc", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("GET /nuoc sai: %d %v", code, m)
	}
	nuocList := m["nuoc"].([]any)
	if len(nuocList) < 3 {
		t.Fatalf("thiếu danh sách nước: %v", nuocList)
	}
	dau := nuocList[0].(map[string]any)
	if dau["loai"] != "nhanh" {
		t.Fatalf("nước nhanh phải xếp trước: %v", nuocList)
	}

	// 3) GET /may?ten=chua_co → on=false, trang="tat".
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/may?ten=chua_co", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("GET /may sai: %d %v", code, m)
	}
	mayChua := m["may"].(map[string]any)
	if mayChua["on"] != false || mayChua["trang"] != "tat" {
		t.Fatalf("máy chưa có trả sai: %v", mayChua)
	}

	// 4) POST /dat → kiểm tra SOCKS5 hoạt động thật.
	code, m, raw := goiAPI(t, apiAddr, khoa, "POST", "/dat", map[string]any{
		"may":  "phone1",
		"mk":   "pass_phone_123",
		"cc":   "JP",
		"xoay": "phien",
		"ngat": true,
	})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /dat lỗi: %d %s", code, raw)
	}
	c, rep, err := socksDial(socksAddr, "phone1", "pass_phone_123", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x00 {
		t.Fatalf("SOCKS5 qua chayVoi lỗi: rep=%#x err=%v", rep, err)
	}
	_, _ = c.Write([]byte("hello"))
	var buf [5]byte
	if _, err := io.ReadFull(c, buf[:]); err != nil || string(buf[:]) != "hello" {
		t.Fatalf("SOCKS5 echo lỗi: %v %q", err, string(buf[:]))
	}
	c.Close()

	// 5) POST /cai, POST /doi, POST /mo, GET /may, POST /bo.
	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/cai", map[string]any{
		"may":  "phone1",
		"xoay": "giu",
		"ngat": false,
	})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /cai lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/doi", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /doi lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/mo", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true || m["xoay"] != false {
		t.Fatalf("POST /mo lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/may", nil)
	if code != 200 || m["ok"] != true || len(m["ds"].([]any)) != 1 {
		t.Fatalf("GET /may ds lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/bo", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /bo lỗi: %d %v", code, m)
	}

	// 6) POST /tat → tắt êm.
	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/tat", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /tat lỗi: %d %v", code, m)
	}
	select {
	case err := <-doneCh:
		if err != nil {
			t.Fatalf("chayVoi thoát có lỗi: %v", err)
		}
	case <-time.After(4 * time.Second):
		t.Fatal("POST /tat không tắt chayVoi trong 4 giây")
	}
}

func TestConfVaNhatKyCat1MB(t *testing.T) {
	// Kiểm tra conf không hợp lệ.
	c1 := Conf{Khoa: "ngan", API: "127.0.0.1:12098", Socks: []string{"127.0.0.1:12099"}}
	if err := kiemConf(&c1); err == nil {
		t.Fatal("khoa < 24 phải báo lỗi")
	}
	c2 := Conf{Khoa: strings.Repeat("a", 24), API: "127.0.0.1:12098", Socks: []string{"0.0.0.0:12099"}}
	if err := kiemConf(&c2); err == nil {
		t.Fatal("socks 0.0.0.0 không có mo_lan phải báo lỗi")
	}
	c2.MoLan = true
	if err := kiemConf(&c2); err != nil {
		t.Fatalf("socks 0.0.0.0 có mo_lan phải hợp lệ: %v", err)
	}

	// Kiểm tra cắt nhật ký ở 1 MB (giữ 1 tệp cũ .1).
	dir := t.TempDir()
	nk := nhatKyMoi(dir)
	nk.max = 256
	for i := 0; i < 20; i++ {
		nk.Log("dong log thu %d voi noi dung dai de vuot nguong cat", i)
	}
	nk.Close()

	if _, err := os.Stat(filepath.Join(dir, "cbvpn.log")); err != nil {
		t.Fatalf("thiếu cbvpn.log: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "cbvpn.log.1")); err != nil {
		t.Fatalf("thiếu tệp xoay vòng cbvpn.log.1: %v", err)
	}
}

func TestChayVoiNKChungNhatKy(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	dir := t.TempDir()
	nk := nhatKyMoi(dir)

	ng := nguonGiaMoi(echoAddr)
	ng.lamMoiHook = func(ctx context.Context, ep bool) {
		nk.Log("dong log tu nguon duong ra")
	}
	defer ng.Close()

	apiAddr := timCongRanh(t)
	socksAddr := timCongRanh(t)
	khoa := strings.Repeat("k", 24)

	ctx, cancel := context.WithCancel(context.Background())
	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoiNK(ctx, Conf{
			Khoa:  khoa,
			Socks: []string{socksAddr},
			API:   apiAddr,
			Dir:   dir,
		}, ng, nk)
	}()

	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	// Chờ LamMoi chạy xong.
	deadline = time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) && atomic.LoadInt32(&ng.lamMoiDem) == 0 {
		time.Sleep(20 * time.Millisecond)
	}
	cancel()
	if err := <-doneCh; err != nil {
		t.Fatalf("chayVoiNK lỗi: %v", err)
	}
	nk.Close()

	b, err := os.ReadFile(filepath.Join(dir, "cbvpn.log"))
	if err != nil {
		t.Fatal(err)
	}
	s := string(b)
	if !strings.Contains(s, "dong log tu nguon duong ra") || !strings.Contains(s, "đã khởi động") {
		t.Fatalf("cbvpn.log phải có cả log của nguồn và chayVoiNK, nhận:\n%s", s)
	}
}

func TestSocksKhongLoopbackThuLaiVaLoopbackLoiDung(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	khoa := strings.Repeat("s", 24)

	// 1) Địa chỉ loopback bị chiếm → lỗi dừng hẳn.
	banLn, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer banLn.Close()
	ctxFail, cancelFail := context.WithTimeout(context.Background(), 200*time.Millisecond)
	defer cancelFail()
	err = chayVoi(ctxFail, Conf{
		Khoa:  khoa,
		Socks: []string{banLn.Addr().String()},
		API:   timCongRanh(t),
		Dir:   t.TempDir(),
	}, ng)
	if err == nil {
		t.Fatal("cổng loopback bị chiếm phải báo lỗi dừng hẳn")
	}

	// 2) Địa chỉ không phải loopback không mở được lúc đầu → không dừng, ghi log và thử lại định kỳ tới khi mở được.
	origChuKy := chuKyThuLaiSocks
	chuKyThuLaiSocks = 80 * time.Millisecond
	defer func() { chuKyThuLaiSocks = origChuKy }()

	// Chiếm tạm 1 cổng trên 0.0.0.0 rồi nhả sau 180ms để kiểm tra thử lại thành công;
	// đồng thời thêm 192.0.2.1:12099 (TEST-NET không có trên máy) để kiểm tra không dừng.
	tmpLn, err := net.Listen("tcp", "0.0.0.0:0")
	if err != nil {
		t.Fatal(err)
	}
	_, portStr, _ := net.SplitHostPort(tmpLn.Addr().String())
	lanAddr := "0.0.0.0:" + portStr

	apiAddr := timCongRanh(t)
	loAddr := timCongRanh(t)
	dir := t.TempDir()

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoi(ctx, Conf{
			Khoa:  khoa,
			Socks: []string{loAddr, lanAddr, "192.0.2.1:12099"},
			API:   apiAddr,
			Dir:   dir,
			MoLan: true,
		}, ng)
	}()

	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(25 * time.Millisecond)
	}

	// Lúc đầu chỉ có loAddr nghe được; hệ thống vẫn chạy bình thường.
	code, m, _ := goiAPI(t, apiAddr, khoa, "GET", "/tt", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("API phải chạy dù cổng không phải loopback lỗi: %d %v", code, m)
	}

	// Nhả cổng 0.0.0.0:<port> → vòng thử lại phải mở được và xuất hiện trong GET /tt "nghe".
	_ = tmpLn.Close()
	daMoLai := false
	deadline = time.Now().Add(2 * time.Second)
	for time.Now().Before(deadline) {
		_, m2, _ := goiAPI(t, apiAddr, khoa, "GET", "/tt", nil)
		if ds, ok := m2["nghe"].([]any); ok && len(ds) >= 2 {
			daMoLai = true
			break
		}
		time.Sleep(40 * time.Millisecond)
	}
	cancel()
	if err := <-doneCh; err != nil {
		t.Fatalf("chayVoi lỗi: %v", err)
	}
	if !daMoLai {
		t.Fatal("vòng thử lại không mở được cổng SOCKS không phải loopback sau khi cổng rảnh")
	}
	logBytes, err := os.ReadFile(filepath.Join(dir, "cbvpn.log"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(logBytes), "192.0.2.1:12099") {
		t.Fatalf("nhật ký phải ghi lỗi cổng không phải loopback: %s", string(logBytes))
	}
}

func TestConfTunVaSauKhiChay(t *testing.T) {
	// 1) Tun=true cho phép socks rỗng; Tun=false thì không.
	c1 := Conf{Khoa: strings.Repeat("t", 24), API: "127.0.0.1:12098", Tun: false}
	if err := kiemConf(&c1); err == nil {
		t.Fatal("Tun=false và socks rỗng phải báo lỗi")
	}
	c2 := Conf{Khoa: strings.Repeat("t", 24), API: "127.0.0.1:12098", Tun: true}
	if err := kiemConf(&c2); err != nil {
		t.Fatalf("Tun=true và socks rỗng phải hợp lệ: %v", err)
	}

	// 2) sauKhiChay được gọi 1 lần sau khi API + KhoiPhuc đã chạy; dung được gọi TRƯỚC ql.Close().
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	dir := t.TempDir()
	// Tạo sẵn may.json để chắc chắn KhoiPhuc đã chạy trước sauKhiChay.
	if err := os.WriteFile(filepath.Join(dir, "may.json"), []byte(`[{"ten":"mayKP","mk":"matkhau1234","cc":"JP","xoay":"giu"}]`), 0600); err != nil {
		t.Fatal(err)
	}

	origHook := sauKhiChay
	defer func() { sauKhiChay = origHook }()

	var goiDem int32
	var thayMayKP int32
	var dungTruocQLDong int32
	var dungDem int32

	sauKhiChay = func(ctx context.Context, c Conf, ql *QuanLy, log func(string, ...any)) (dung func()) {
		atomic.AddInt32(&goiDem, 1)
		if ql.SoMay() == 1 {
			atomic.StoreInt32(&thayMayKP, 1)
		}
		return func() {
			atomic.AddInt32(&dungDem, 1)
			ql.mu.RLock()
			daDong := ql.daDong.Load()
			ql.mu.RUnlock()
			if !daDong {
				atomic.StoreInt32(&dungTruocQLDong, 1)
			}
		}
	}

	apiAddr := timCongRanh(t)
	khoa := strings.Repeat("t", 24)
	ctx, cancel := context.WithCancel(context.Background())
	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoi(ctx, Conf{
			Khoa: khoa,
			API:  apiAddr,
			Dir:  dir,
			Tun:  true,
		}, ng)
	}()

	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(25 * time.Millisecond)
	}
	cancel()
	if err := <-doneCh; err != nil {
		t.Fatalf("chayVoi với Tun=true lỗi: %v", err)
	}
	if atomic.LoadInt32(&goiDem) != 1 {
		t.Fatalf("sauKhiChay phải được gọi đúng 1 lần, nhận %d", goiDem)
	}
	if atomic.LoadInt32(&thayMayKP) != 1 {
		t.Fatal("sauKhiChay phải được gọi sau khi KhoiPhuc đã nạp may.json")
	}
	if atomic.LoadInt32(&dungDem) != 1 || atomic.LoadInt32(&dungTruocQLDong) != 1 {
		t.Fatalf("hàm dung phải được gọi 1 lần TRƯỚC ql.Close(): dungDem=%d truoc=%d", dungDem, dungTruocQLDong)
	}
}

func TestAPIHttpTimeoutsVaNuocChoTaiLanDau(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	khoa := strings.Repeat("a", 24)

	// 1) Kiểm tra cấu hình httpServer.
	ng0 := nguonGiaMoi(echoAddr)
	defer ng0.Close()
	be0 := beMoi(ng0, 3, 10)
	defer be0.Close()
	ql0 := quanLyMoi(ng0, be0, t.TempDir(), nil)
	defer ql0.Close()

	api := apiMoi(khoa, ql0, be0, ng0, nil, nil, nil)
	hs := api.httpServer()
	if hs.ReadHeaderTimeout != 5*time.Second ||
		hs.ReadTimeout != 10*time.Second ||
		hs.IdleTimeout != 60*time.Second ||
		hs.MaxHeaderBytes != 16*1024 ||
		hs.WriteTimeout != 0 {
		t.Fatalf("cấu hình httpServer sai: ReadHeader=%v Read=%v Idle=%v MaxHdr=%d Write=%v",
			hs.ReadHeaderTimeout, hs.ReadTimeout, hs.IdleTimeout, hs.MaxHeaderBytes, hs.WriteTimeout)
	}

	// 2) /nuoc chờ tải lần đầu khi danh sách đang rỗng rồi trả đủ danh sách.
	ng := nguonGiaMoi(echoAddr)
	ng.nuocDS = nil
	ng.lamMoiHook = func(ctx context.Context, ep bool) {
		time.Sleep(180 * time.Millisecond)
		ng.mu.Lock()
		ng.nuocDS = []NuocTT{
			{CC: "JP", Loai: "nhanh", VPN: 3, Ms: 40, Mbps: 20},
			{CC: "DE", Loai: "cham", Tor: 4},
		}
		ng.mu.Unlock()
	}
	defer ng.Close()

	apiAddr := timCongRanh(t)
	socksAddr := timCongRanh(t)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoi(ctx, Conf{
			Khoa:  khoa,
			Socks: []string{socksAddr},
			API:   apiAddr,
			Dir:   t.TempDir(),
		}, ng)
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

	code, m, raw := goiAPI(t, apiAddr, khoa, "GET", "/nuoc", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("GET /nuoc lỗi: %d %s", code, raw)
	}
	nuocList := m["nuoc"].([]any)
	if len(nuocList) != 2 {
		t.Fatalf("/nuoc phải chờ tải lần đầu để trả đủ 2 nước, nhận: %s", raw)
	}
	cancel()
	if err := <-doneCh; err != nil {
		t.Fatalf("chayVoi lỗi: %v", err)
	}

	// 3) Kiểm tra /nuoc tôn trọng giới hạn chờ tối đa (choTaiDau) nếu tải quá lâu.
	ngCh := nguonGiaMoi(echoAddr)
	ngCh.nuocDS = nil
	defer ngCh.Close()
	apiCh := apiMoi(khoa, ql0, be0, ngCh, nil, nil, func() int64 { return 0 })
	apiCh.taiDauXong = make(chan struct{}) // không bao giờ đóng
	if apiCh.choTaiDau != 8*time.Second {
		t.Fatalf("choTaiDau mặc định phải là 8s, nhận %v", apiCh.choTaiDau)
	}
	apiCh.choTaiDau = 120 * time.Millisecond

	rec := httptest.NewRecorder()
	req := httptest.NewRequest(http.MethodGet, "/nuoc", nil)
	req.Header.Set("X-Khoa", khoa)
	t0 := time.Now()
	apiCh.ServeHTTP(rec, req)
	dt := time.Since(t0)
	if rec.Code != 200 {
		t.Fatalf("GET /nuoc hết giờ chờ phải vẫn trả 200, nhận %d", rec.Code)
	}
	if dt < 100*time.Millisecond || dt > 500*time.Millisecond {
		t.Fatalf("thời gian chờ giới hạn /nuoc không đúng: %v", dt)
	}
}

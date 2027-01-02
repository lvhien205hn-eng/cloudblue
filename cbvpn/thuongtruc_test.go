// thuongtruc_test.go — bài kiểm cho lõi chạy thường trực trên máy chủ (02/01r7 · #180).
package main

import (
	"context"
	"encoding/json"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"reflect"
	"strings"
	"sync"
	"testing"
	"time"
)

// TestTorTreoGiaProcess đóng vai tor.exe bị mạng chặn: chạy mãi mà không bao giờ báo Bootstrapped 100%.
func TestTorTreoGiaProcess(t *testing.T) {
	if os.Getenv("CBVPN_FAKE_TOR_TREO") != "1" {
		return
	}
	time.Sleep(30 * time.Second)
	os.Exit(0)
}

// Lệnh « chay » phải chuyển đủ mọi trường cấu hình xuống nguồn — thiếu « luon » thì nhịp tự kiểm lúc rảnh không chạy.
func TestNguonConfTuDuTruong(t *testing.T) {
	var c Conf
	if err := json.Unmarshal([]byte(`{"khoa":"x","dir":"D","tor":"T","vpngate":true,"tor_on":true,"toi_da_tor":7,"luon":true}`), &c); err != nil {
		t.Fatal(err)
	}
	nc := nguonConfTu(c)
	v := reflect.ValueOf(nc)
	for i := 0; i < v.NumField(); i++ {
		if v.Field(i).IsZero() {
			t.Fatalf("trường %s của NguonConf bị rơi: %+v", v.Type().Field(i).Name, nc)
		}
	}
}

// LamMoi trả về là ctx của lượt bị huỷ ngay; bảng IP Tor vẫn phải tải xong, và không tải lại khi chưa quá 12 giờ dù ep.
func TestLamMoiVanTaiXongBangTor(t *testing.T) {
	cuURL, cuLenh, cuPhu := torUrlOnionoo, torTaoLenh, torChoTaiPhu
	defer func() { torUrlOnionoo, torTaoLenh, torChoTaiPhu = cuURL, cuLenh, cuPhu }()
	torChoTaiPhu = 20 * time.Millisecond

	var mu sync.Mutex
	dem := 0
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		mu.Lock()
		dem++
		mu.Unlock()
		select {
		case <-time.After(250 * time.Millisecond):
		case <-r.Context().Done():
			return
		}
		_, _ = w.Write([]byte(`{"relays":[{"country":"us","exit_addresses":["198.51.100.1"]},{"country":"us","exit_addresses":["198.51.100.2"]},{"country":"jp","exit_addresses":["198.51.100.9"]}]}`))
	}))
	defer srv.Close()
	torUrlOnionoo = srv.URL

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	ng := nguonMoi(NguonConf{Dir: t.TempDir(), Tor: exe, TorOn: true, ToiDaTor: 2}, nil)
	defer ng.Close()
	ctx, huy := context.WithTimeout(context.Background(), 5*time.Second)
	ng.LamMoi(ctx, true)
	huy() // giống chay.go: huỷ ngay khi LamMoi trả về

	han := time.Now().Add(4 * time.Second)
	for time.Now().Before(han) && ng.tor.bangNuoc()["US"] != 2 {
		time.Sleep(20 * time.Millisecond)
	}
	bn := ng.tor.bangNuoc()
	if bn["US"] != 2 || bn["JP"] != 1 || len(bn) != 2 {
		t.Fatalf("bảng IP Tor chưa được tải lại: %v", bn)
	}

	ctx2, huy2 := context.WithTimeout(context.Background(), 5*time.Second)
	ng.LamMoi(ctx2, true)
	huy2()
	time.Sleep(450 * time.Millisecond)
	mu.Lock()
	n := dem
	mu.Unlock()
	if n != 1 {
		t.Fatalf("chưa quá 12 giờ thì không được hỏi lại máy chủ Tor, đã hỏi %d lần", n)
	}
}

// Mạng chặn Tor: tiến trình làm nóng phải bị tắt khi quá hạn chứ không nằm lại mãi.
func TestLamNongQuaHanThiTat(t *testing.T) {
	cuHan, cuLenh := torHanNong, torTaoLenh
	defer func() { torHanNong, torTaoLenh = cuHan, cuLenh }()
	torHanNong = 300 * time.Millisecond

	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	var muCmd sync.Mutex
	var cmd *exec.Cmd
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		c := exec.Command(exe, "-test.run=^TestTorTreoGiaProcess$")
		c.Env = append(os.Environ(), "CBVPN_FAKE_TOR_TREO=1")
		muCmd.Lock()
		cmd = c
		muCmd.Unlock()
		return c
	}
	ql := torQuanLyMoi(exe, t.TempDir(), true, 2, nil)
	defer ql.Close()

	t0 := time.Now()
	ql.lamNong(context.Background())
	if d := time.Since(t0); d > 10*time.Second {
		t.Fatalf("lamNong phải dừng khi quá hạn, mất %v", d)
	}
	muCmd.Lock()
	c := cmd
	muCmd.Unlock()
	if c == nil || c.ProcessState == nil {
		t.Fatal("tiến trình Tor treo chưa bị tắt hẳn")
	}
	ql.mu.Lock()
	dangNong, loi := ql.dangNong, ql.loiNongCuoi
	ql.mu.Unlock()
	if dangNong || loi.IsZero() {
		t.Fatalf("sau khi quá hạn phải nhả cờ và ghi mốc lỗi: dangNong=%v loi=%v", dangNong, loi)
	}
	if _, err := os.Stat(filepath.Join(ql.dir, "tor", "_mau", "cached-microdesc-consensus")); err == nil {
		t.Fatal("chưa vào được mạng Tor thì không được tạo danh bạ mẫu")
	}
}

// Người canh máy chủ hỏi /tt mỗi phút: không được coi là khách, nếu không lõi sẽ tải danh sách dày gấp 3.
func TestNguoiCanhHoiTTKhongTinhLaKhach(t *testing.T) {
	cuBan, cuRanh, cuHan := chayChuKyBan, chayChuKyRanh, chayHanKhach
	defer func() { chayChuKyBan, chayChuKyRanh, chayHanKhach = cuBan, cuRanh, cuHan }()
	chayChuKyBan = 60 * time.Millisecond
	chayChuKyRanh = 60 * time.Millisecond
	chayHanKhach = 400 * time.Millisecond

	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	khoa := strings.Repeat("c", 24)
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()
	var mu sync.Mutex
	var cacLuot []int
	ng.lamMoiHook = func(ctx context.Context, ep bool) {
		if ep {
			mu.Lock()
			cacLuot = append(cacLuot, vgLaySoGuong(ctx))
			mu.Unlock()
		}
	}
	apiAddr := timCongRanh(t)
	ctx, huy := context.WithCancel(context.Background())
	xong := make(chan error, 1)
	go func() {
		xong <- chayVoi(ctx, Conf{Khoa: khoa, Socks: []string{timCongRanh(t)}, API: apiAddr, Dir: t.TempDir(), Luon: true}, ng)
	}()
	han := time.Now().Add(3 * time.Second)
	for time.Now().Before(han) {
		if c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond); err == nil {
			c.Close()
			break
		}
		time.Sleep(10 * time.Millisecond)
	}
	goi := func(duong string) {
		rq, _ := http.NewRequest("GET", "http://"+apiAddr+duong, nil)
		rq.Header.Set("X-Khoa", khoa)
		r, err := http.DefaultClient.Do(rq)
		if err != nil {
			t.Fatalf("%s: %v", duong, err)
		}
		r.Body.Close()
		if r.StatusCode != 200 {
			t.Fatalf("%s: HTTP %d", duong, r.StatusCode)
		}
	}
	for i := 0; i < 15; i++ {
		goi("/tt")
		time.Sleep(30 * time.Millisecond)
	}
	mu.Lock()
	ranh := append([]int(nil), cacLuot...)
	cacLuot = nil
	mu.Unlock()
	if len(ranh) == 0 {
		t.Fatal("chưa có lượt làm mới nào")
	}
	for _, s := range ranh {
		if s != 1 {
			t.Fatalf("chỉ có người canh hỏi /tt thì phải theo nhịp rảnh (1 gương), nhận %v", ranh)
		}
	}
	goi("/nuoc")
	time.Sleep(200 * time.Millisecond)
	mu.Lock()
	ban := append([]int(nil), cacLuot...)
	mu.Unlock()
	co2 := false
	for _, s := range ban {
		if s == 2 {
			co2 = true
		}
	}
	if !co2 {
		t.Fatalf("khách vừa xem danh sách nước thì phải theo nhịp có khách (2 gương), nhận %v", ban)
	}
	huy()
	if err := <-xong; err != nil {
		t.Fatal(err)
	}
}

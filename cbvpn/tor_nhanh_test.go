// tor_nhanh_test.go — kiểm thử tiến trình Tor chờ sẵn, cổng điều khiển SETCONF, cuốn chiếu, phạt nước và tạm nghỉ (03.01a).
package main

import (
	"context"
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func torNhanhLuuBien() func() {
	cuTrace := torTraceURL
	cuLenh := torTaoLenh
	cuChep := torChep
	cuMang := ngMangThuong
	cuNhip := torNhipThem
	cuChoVong := torChoVongThem
	cuHanMo := torHanMo
	cuHanKhoi := torHanKhoiDong
	cuHanKhoiLanDau := torHanKhoiLanDau
	cuHanChoSan := torHanChoSan
	cuChuKyDon := torChuKyDon
	cuHanNghi := torHanNghi
	cuPhatItGoc := torPhatItGoc
	cuPhatItToiDa := torPhatItToiDa
	cuPhatNhieu := torPhatNhieu
	cuChoPhu := torChoTaiPhu
	cuGianKiem := ngGianKiemNgam
	return func() {
		torTraceURL = cuTrace
		torTaoLenh = cuLenh
		torChep = cuChep
		ngMangThuong = cuMang
		torNhipThem = cuNhip
		torChoVongThem = cuChoVong
		torHanMo = cuHanMo
		torHanKhoiDong = cuHanKhoi
		torHanKhoiLanDau = cuHanKhoiLanDau
		torHanChoSan = cuHanChoSan
		torChuKyDon = cuChuKyDon
		torHanNghi = cuHanNghi
		torPhatItGoc = cuPhatItGoc
		torPhatItToiDa = cuPhatItToiDa
		torPhatNhieu = cuPhatNhieu
		torChoTaiPhu = cuChoPhu
		ngGianKiemNgam = cuGianKiem
	}
}

func torNhanhExe(t *testing.T) string {
	t.Helper()
	exe, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	return exe
}

func torNhanhTaoMauMoi(t *testing.T, dir string) {
	t.Helper()
	mau := filepath.Join(dir, "tor", "_mau")
	if err := os.MkdirAll(mau, 0755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(mau, "cached-microdesc-consensus"), []byte("mau"), 0600); err != nil {
		t.Fatal(err)
	}
}

func torNhanhChoDieuKien(t *testing.T, han time.Duration, dk func() bool, msg string) {
	t.Helper()
	den := time.Now().Add(han)
	for time.Now().Before(den) {
		if dk() {
			return
		}
		time.Sleep(15 * time.Millisecond)
	}
	t.Fatal(msg)
}

// 1. Hỏi danh sách → có tiến trình chờ sẵn; mở FR dùng đúng nó, setconf.log có ExitNodes={fr}; sau đó tự có tiến trình chờ sẵn mới.
func TestTorNhanh1ChoSanVaSetconfVaBuChoSan(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }
	ngGianKiemNgam = 24 * time.Hour

	var demKhe int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		if strings.Contains(torrc, "_khe") {
			atomic.AddInt32(&demKhe, 1)
		}
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	dir := t.TempDir()
	torNhanhTaoMauMoi(t, dir)
	ng := nguonMoi(NguonConf{Dir: dir, Tor: exe, VPNGate: false, TorOn: true, ToiDaTor: 4}, nil)
	defer ng.Close()

	_ = ng.Nuoc()
	torNhanhChoDieuKien(t, 2*time.Second, func() bool {
		return ng.TT()["tor_san"] == 1
	}, "sau khi hỏi danh sách phải có tiến trình chờ sẵn (tor_san=1)")

	if got := atomic.LoadInt32(&demKhe); got != 1 {
		t.Fatalf("chỉ được mở 1 tiến trình chờ sẵn, thực tế %d", got)
	}
	ng.tor.mu.Lock()
	pChoSan := ng.tor.choSan
	ng.tor.mu.Unlock()
	if pChoSan == nil {
		t.Fatal("choSan phải khác nil")
	}

	rc0, err := os.ReadFile(filepath.Join(pChoSan.dataDir, "torrc"))
	if err != nil {
		t.Fatal(err)
	}
	if strings.Contains(string(rc0), "ExitNodes") || !strings.Contains(string(rc0), "ControlPort") || !strings.Contains(string(rc0), "CookieAuthentication 1") {
		t.Fatalf("torrc chờ sẵn sai:\n%s", string(rc0))
	}

	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()
	lr, err := ng.Mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mở FR lỗi: %v", err)
	}
	defer lr.Close()

	ng.tor.mu.Lock()
	pFR := ng.tor.chay["FR"]
	ng.tor.mu.Unlock()
	if pFR != pChoSan {
		t.Fatalf("mở FR phải dùng đúng tiến trình chờ sẵn (pFR=%p, pChoSan=%p)", pFR, pChoSan)
	}
	scLog, err := os.ReadFile(filepath.Join(pChoSan.dataDir, "setconf.log"))
	if err != nil || !strings.Contains(string(scLog), "ExitNodes={fr}") {
		t.Fatalf("setconf.log thiếu ExitNodes={fr}: err=%v nội dung=%q", err, string(scLog))
	}

	// Sau khi nhận tiến trình chờ sẵn cho FR → tự mở tiến trình chờ sẵn mới.
	torNhanhChoDieuKien(t, 2*time.Second, func() bool {
		if ng.TT()["tor_san"] != 1 {
			return false
		}
		ng.tor.mu.Lock()
		moi := ng.tor.choSan
		ng.tor.mu.Unlock()
		return moi != nil && moi != pChoSan
	}, "sau khi dùng tiến trình chờ sẵn phải tự mở tiến trình chờ sẵn mới")
}

// 2. Tiến trình chờ sẵn đang khởi động thì mở FR chờ nó, không mở nguội.
func TestTorNhanh2ChoSanDangKhoiDong(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_BOOT_DELAY_MS=220")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		ql.mu.Lock()
		ok := ql.choSan != nil
		ql.mu.Unlock()
		return ok
	}, "chưa thấy tiến trình chờ sẵn bắt đầu khởi động")

	ql.mu.Lock()
	pChoSan := ql.choSan
	ql.mu.Unlock()
	if ql.coChoSan() {
		t.Fatal("tiến trình chờ sẵn lẽ ra vẫn đang khởi động")
	}

	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()
	lr, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mở FR lỗi: %v", err)
	}
	defer lr.Close()

	ql.mu.Lock()
	pFR := ql.chay["FR"]
	ql.mu.Unlock()
	if pFR != pChoSan {
		t.Fatalf("phải chờ tiến trình chờ sẵn đang khởi động thay vì mở nguội (pFR=%p, pChoSan=%p)", pFR, pChoSan)
	}
	scLog, err := os.ReadFile(filepath.Join(pChoSan.dataDir, "setconf.log"))
	if err != nil || !strings.Contains(string(scLog), "ExitNodes={fr}") {
		t.Fatalf("setconf.log thiếu ExitNodes={fr}: err=%v nội dung=%q", err, string(scLog))
	}
}

// 3. Tiến trình rảnh của FR được chuyển sang DE khi không có tiến trình chờ sẵn; đang có khách dùng thì KHÔNG bị chuyển.
func TestTorNhanh3ChuyenTienTrinhRanhKhongChuyenDangDung(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	var dem int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&dem, 1)
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()

	// Mở FR (mở nguội vì không có chờ sẵn).
	lrFR, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mở FR lỗi: %v", err)
	}
	ql.mu.Lock()
	pFR := ql.chay["FR"]
	ql.mu.Unlock()

	// Đang có khách dùng FR → mở NL KHÔNG được lấy tiến trình của FR.
	lrNL, err := ql.mo(ctx, "NL", nil)
	if err != nil {
		t.Fatalf("mở NL lỗi: %v", err)
	}
	defer lrNL.Close()
	ql.mu.Lock()
	pNL := ql.chay["NL"]
	pFRSau := ql.chay["FR"]
	ql.mu.Unlock()
	if pNL == pFR || pFRSau != pFR {
		t.Fatalf("tiến trình FR đang có khách dùng không được bị chuyển sang NL")
	}

	// Đóng FR → FR thành rảnh → mở DE phải dùng lại đúng tiến trình pFR (không mở tiến trình mới).
	lrFR.Close()
	truoc := atomic.LoadInt32(&dem)
	lrDE, err := ql.mo(ctx, "DE", nil)
	if err != nil {
		t.Fatalf("mở DE lỗi: %v", err)
	}
	defer lrDE.Close()

	if atomic.LoadInt32(&dem) != truoc {
		t.Fatalf("phải chuyển tiến trình rảnh của FR sang DE, không mở thêm (trước=%d sau=%d)", truoc, atomic.LoadInt32(&dem))
	}
	ql.mu.Lock()
	pDE := ql.chay["DE"]
	_, conFR := ql.chay["FR"]
	ql.mu.Unlock()
	if pDE != pFR || conFR {
		t.Fatalf("DE phải dùng lại pFR và gỡ FR khỏi map (pDE=%p pFR=%p conFR=%v)", pDE, pFR, conFR)
	}
	scLog, err := os.ReadFile(filepath.Join(pFR.dataDir, "setconf.log"))
	if err != nil || !strings.Contains(string(scLog), "ExitNodes={de}") {
		t.Fatalf("setconf.log thiếu ExitNodes={de}: err=%v nội dung=%q", err, string(scLog))
	}
}

// 4. 2 khách cùng xin FR một lúc → 1 tiến trình, 1 lần SETCONF.
func TestTorNhanh4HaiKhachCungXinMotNuoc(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")
	ql.mu.Lock()
	pChoSan := ql.choSan
	ql.mu.Unlock()

	batDau := make(chan struct{})
	var wg sync.WaitGroup
	errs := make([]error, 2)
	lrs := make([]LoiRa, 2)
	for i := 0; i < 2; i++ {
		wg.Add(1)
		go func(idx int) {
			defer wg.Done()
			<-batDau
			ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
			defer huy()
			lrs[idx], errs[idx] = ql.mo(ctx, "FR", nil)
		}(i)
	}
	close(batDau)
	wg.Wait()

	for i := 0; i < 2; i++ {
		if errs[i] != nil {
			t.Fatalf("khách %d lỗi: %v", i, errs[i])
		}
		defer lrs[i].Close()
	}

	ql.mu.Lock()
	pFR := ql.chay["FR"]
	soChay := len(ql.chay)
	ql.mu.Unlock()
	if soChay != 1 || pFR != pChoSan {
		t.Fatalf("2 khách cùng xin FR phải dùng chung 1 tiến trình (soChay=%d, pFR=%p, pChoSan=%p)", soChay, pFR, pChoSan)
	}
	scLog, err := os.ReadFile(filepath.Join(pChoSan.dataDir, "setconf.log"))
	if err != nil {
		t.Fatal(err)
	}
	dong := strings.Split(strings.TrimSpace(string(scLog)), "\n")
	if len(dong) != 1 || !strings.Contains(dong[0], "ExitNodes={fr}") {
		t.Fatalf("chỉ được gửi đúng 1 lệnh SETCONF cho FR, nhận %d dòng: %q", len(dong), string(scLog))
	}
}

// 5. SETCONF bị từ chối → giết tiến trình cũ, mở nguội với ExitNodes trong torrc, vẫn thành công.
func TestTorNhanh5SetconfTuChoiMoNguoi(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_SETCONF_FAIL=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")
	ql.mu.Lock()
	pCu := ql.choSan
	ql.mu.Unlock()

	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()
	lr, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("SETCONF bị từ chối phải mở nguội thành công, nhận lỗi: %v", err)
	}
	defer lr.Close()

	if !pCu.daXong() {
		t.Fatal("tiến trình bị lỗi SETCONF phải bị giết")
	}
	ql.mu.Lock()
	pMoi := ql.chay["FR"]
	ql.mu.Unlock()
	if pMoi == nil || pMoi == pCu {
		t.Fatal("phải là tiến trình mở nguội mới")
	}
	rc, err := os.ReadFile(filepath.Join(pMoi.dataDir, "torrc"))
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(string(rc), "ExitNodes {fr}") || !strings.Contains(string(rc), "StrictNodes 1") {
		t.Fatalf("torrc mở nguội phải có ExitNodes {fr} và StrictNodes 1:\n%s", string(rc))
	}
}

// 6. 3 vòng đầu treo → vòng cuốn chiếu thành công, tổng thời gian ≈ torNhipThem.
func TestTorNhanh6CuonChieu3VongDauTreo(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }
	torNhipThem = 220 * time.Millisecond
	torChoVongThem = 60 * time.Millisecond
	torHanMo = 2 * time.Second

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_HANG_FIRST_N=3")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 2, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")

	t0 := time.Now()
	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()
	lr, err := ql.mo(ctx, "FR", nil)
	dur := time.Since(t0)
	if err != nil {
		t.Fatalf("vòng cuốn chiếu phải thành công, nhận lỗi: %v", err)
	}
	defer lr.Close()

	if dur < 160*time.Millisecond || dur > 1500*time.Millisecond {
		t.Fatalf("thời gian phải gần torNhipThem (~220ms), thực tế %v", dur)
	}
}

// 7. Mọi vòng treo → het_may đúng hạn torHanMo, bị phạt, biến khỏi bangNuoc, hết phạt hiện lại, hỏng lần 2 gấp đôi;
// nước > 5 IP phạt ngắn; khách huỷ giữa chừng / biTranh / mạng thường rớt → không phạt.
func TestTorNhanh7MoiVongTreoPhatVaKhongPhat(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torHanMo = 180 * time.Millisecond
	torNhipThem = 60 * time.Millisecond
	torChoVongThem = 40 * time.Millisecond
	torPhatItGoc = 180 * time.Millisecond
	torPhatItToiDa = 1 * time.Second
	torPhatNhieu = 140 * time.Millisecond

	var hangAll int32 = 1
	var sameIP int32 = 0
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		env := append(os.Environ(), "CBVPN_FAKE_TOR=1")
		if atomic.LoadInt32(&hangAll) == 1 {
			env = append(env, "CBVPN_FAKE_HANG_ALL=1")
		}
		if atomic.LoadInt32(&sameIP) == 1 {
			env = append(env, "CBVPN_FAKE_SAME_IP=1")
		}
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = env
		return cmd
	}

	var mangOn int32 = 1
	ngMangThuong = func() bool { return atomic.LoadInt32(&mangOn) == 1 }

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	// Làm sẵn tiến trình chờ sẵn để đo đúng hạn torHanMo.
	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")

	// A. Nước <= 5 IP ("JP" có 3 IP): hết torHanMo → het_may, phạt 180ms, ẩn khỏi bangNuoc, hết phạt hiện lại, lần 2 gấp đôi (360ms).
	t0 := time.Now()
	_, err := ql.mo(context.Background(), "JP", nil)
	dur := time.Since(t0)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("mọi vòng treo phải trả het_may, nhận %v", err)
	}
	if dur < 130*time.Millisecond || dur > 1200*time.Millisecond {
		t.Fatalf("phải hết hạn đúng khoảng torHanMo (~180ms), thực tế %v", dur)
	}
	if !ql.dangPhat("JP") || ql.coNuoc("JP") || ql.bangNuoc()["JP"] != 0 {
		t.Fatal("JP hỏng phải bị phạt và biến khỏi bangNuoc / coNuoc")
	}

	// Chờ hết phạt lần 1 → hiện lại.
	torNhanhChoDieuKien(t, 600*time.Millisecond, func() bool {
		return !ql.dangPhat("JP") && ql.coNuoc("JP") && ql.bangNuoc()["JP"] > 0
	}, "hết phạt JP phải hiện lại trong bangNuoc")

	// Hỏng lần 2 → phạt gấp đôi (~360ms).
	_, err = ql.mo(context.Background(), "JP", nil)
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("lần 2 phải trả het_may, nhận %v", err)
	}
	time.Sleep(220 * time.Millisecond)
	if !ql.dangPhat("JP") {
		t.Fatal("hỏng lần 2 phải phạt gấp đôi (~360ms), nhưng sau 220ms đã hết phạt")
	}
	torNhanhChoDieuKien(t, 600*time.Millisecond, func() bool { return !ql.dangPhat("JP") }, "phạt lần 2 phải hết sau ~360ms")

	// B. Nước > 5 IP ("DE" có 222 IP): phạt ngắn (140ms) và không gấp đôi.
	_, _ = ql.mo(context.Background(), "DE", nil)
	if !ql.dangPhat("DE") {
		t.Fatal("DE hỏng phải bị phạt ngắn")
	}
	torNhanhChoDieuKien(t, 500*time.Millisecond, func() bool { return !ql.dangPhat("DE") }, "phạt DE lần 1 phải hết sớm")
	_, _ = ql.mo(context.Background(), "DE", nil)
	time.Sleep(180 * time.Millisecond)
	if ql.dangPhat("DE") {
		t.Fatal("nước > 5 IP không được gấp đôi thời gian phạt")
	}

	// C. Khách huỷ giữa chừng → qua_gio, KHÔNG phạt.
	cHuy, huy := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer huy()
	_, err = ql.mo(cHuy, "SE", nil)
	if !errors.As(err, &lm) || lm.Ma != "qua_gio" {
		t.Fatalf("khách huỷ phải trả qua_gio, nhận %v", err)
	}
	if ql.dangPhat("SE") {
		t.Fatal("khách huỷ giữa chừng không được phạt nước")
	}

	// D. Mạng thường rớt → KHÔNG phạt.
	atomic.StoreInt32(&mangOn, 0)
	_, err = ql.mo(context.Background(), "AT", nil)
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("cần het_may, nhận %v", err)
	}
	if ql.dangPhat("AT") {
		t.Fatal("mạng thường đang rớt không được phạt nước Tor")
	}
	atomic.StoreInt32(&mangOn, 1)

	// E. Bị tránh (biTranh) → het_ip_moi, KHÔNG phạt.
	ql.dungTatCa()
	atomic.StoreInt32(&hangAll, 0)
	atomic.StoreInt32(&sameIP, 1)
	_, err = ql.mo(context.Background(), "CH", map[string]bool{"198.51.100.77": true})
	if !errors.As(err, &lm) || lm.Ma != "het_ip_moi" {
		t.Fatalf("trùng IP cần tránh phải trả het_ip_moi, nhận %v", err)
	}
	if ql.dangPhat("CH") {
		t.Fatal("biTranh không được phạt nước")
	}
}

// 8. Không đạt 100 % 2 lần liên tiếp → tạm nghỉ cả Tor; hết hạn tạm nghỉ thử lại được.
func TestTorNhanh8KhongDat100TamNghiVaThuLai(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torHanKhoiDong = 160 * time.Millisecond
	torHanNghi = 260 * time.Millisecond
	ngMangThuong = func() bool { return true }

	var noBoot int32 = 1
	var demMo int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&demMo, 1)
		env := append(os.Environ(), "CBVPN_FAKE_TOR=1")
		if atomic.LoadInt32(&noBoot) == 1 {
			env = append(env, "CBVPN_FAKE_NO_BOOT=1")
		}
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = env
		return cmd
	}

	dir := t.TempDir()
	torNhanhTaoMauMoi(t, dir)
	ql := torQuanLyMoi(exe, dir, true, 2, nil)
	defer ql.Close()

	// Lần 1 không đạt 100% (tiến trình chờ sẵn quá hạn bị giết và tính 1 lần).
	ql.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		ql.mu.Lock()
		ok := ql.loiKhoiLien == 1 && ql.choSan == nil
		ql.mu.Unlock()
		return ok
	}, "lần 1 quá hạn phải ghi loiKhoiLien=1 và tắt tiến trình chờ sẵn")
	if ql.dangNghi() || len(ql.bangNuoc()) == 0 {
		t.Fatal("mới hỏng 1 lần chưa được tạm nghỉ")
	}

	// Lần 2 không đạt 100% → tạm nghỉ cả Tor.
	ql.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, ql.dangNghi, "hỏng 2 lần liên tiếp phải vào trạng thái tạm nghỉ")
	if len(ql.bangNuoc()) != 0 || ql.coNuoc("FR") {
		t.Fatal("khi tạm nghỉ bangNuoc phải rỗng và coNuoc phải false")
	}

	// Trong lúc tạm nghỉ, canChoSan không được mở thêm tiến trình.
	truoc := atomic.LoadInt32(&demMo)
	ql.canChoSan()
	time.Sleep(50 * time.Millisecond)
	if atomic.LoadInt32(&demMo) != truoc {
		t.Fatal("trong lúc tạm nghỉ canChoSan không được mở tiến trình mới")
	}

	// Hết hạn tạm nghỉ → mở tiến trình chờ sẵn thử lại thành công và xoá tạm nghỉ.
	atomic.StoreInt32(&noBoot, 0)
	torNhanhChoDieuKien(t, 1*time.Second, func() bool { return !ql.dangNghi() }, "hết hạn tạm nghỉ phải tự thoát nghỉ")
	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "sau khi hết tạm nghỉ phải khởi động lại tiến trình chờ sẵn được")
	if !ql.coNuoc("FR") || len(ql.bangNuoc()) == 0 {
		t.Fatal("sau khi đạt 100% danh sách nước Tor phải hoạt động lại")
	}
}

// 9. dungTatCa và Close tắt cả tiến trình chờ sẵn, không còn tiến trình con, khe được trả.
func TestTorNhanh9DungTatCaVaCloseTatChoSanTraKhe(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	var mu sync.Mutex
	var cacCmd []*exec.Cmd
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		mu.Lock()
		cacCmd = append(cacCmd, cmd)
		mu.Unlock()
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")
	lr, err := ql.mo(context.Background(), "FR", nil)
	if err != nil {
		t.Fatalf("mở FR lỗi: %v", err)
	}
	defer lr.Close()
	// Đợi tiến trình chờ sẵn mới mở xong để có cả 2 tiến trình (FR + chờ sẵn mới).
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chưa thấy tiến trình chờ sẵn mới")

	ql.dungTatCa()
	if ql.soDangChay() != 0 || ql.coChoSan() {
		t.Fatalf("sau dungTatCa không được còn tiến trình chạy hoặc chờ sẵn")
	}
	ql.mu.Lock()
	soKhe := len(ql.kheDung)
	ql.mu.Unlock()
	if soKhe != 0 {
		t.Fatalf("sau dungTatCa mọi khe phải được trả, còn %d", soKhe)
	}
	mu.Lock()
	for i, c := range cacCmd {
		if c.ProcessState == nil {
			mu.Unlock()
			t.Fatalf("tiến trình #%d chưa thoát hẳn sau dungTatCa", i)
		}
	}
	mu.Unlock()

	// Mở lại sau dungTatCa phải dùng lại khe 0; Close() tắt sạch cả chờ sẵn.
	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "mở lại chờ sẵn sau dungTatCa thất bại")
	ql.mu.Lock()
	kheMoi := ql.choSan.khe
	ql.mu.Unlock()
	if kheMoi != 0 {
		t.Fatalf("khe đã trả phải được dùng lại từ 0, nhận %d", kheMoi)
	}

	ql.Close()
	ql.mu.Lock()
	soKhe = len(ql.kheDung)
	ql.mu.Unlock()
	if soKhe != 0 || ql.coChoSan() {
		t.Fatalf("sau Close phải tắt chờ sẵn và trả hết khe (soKhe=%d)", soKhe)
	}
	mu.Lock()
	for i, c := range cacCmd {
		if c.ProcessState == nil {
			mu.Unlock()
			t.Fatalf("tiến trình #%d chưa thoát hẳn sau Close", i)
		}
	}
	mu.Unlock()
}

// 10. Hết torHanChoSan không ai hỏi danh sách → tắt tiến trình chờ sẵn.
func TestTorNhanh10HetHanChoSanTat(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torHanChoSan = 140 * time.Millisecond
	torChuKyDon = 25 * time.Millisecond
	ngMangThuong = func() bool { return true }

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 2, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 2*time.Second, ql.coChoSan, "chờ sẵn chưa sẵn sàng")
	ql.mu.Lock()
	cmd := ql.choSan.cmd
	ql.mu.Unlock()

	torNhanhChoDieuKien(t, 1500*time.Millisecond, func() bool {
		ql.mu.Lock()
		het := ql.choSan == nil && len(ql.kheDung) == 0
		ql.mu.Unlock()
		return het && cmd.ProcessState != nil
	}, "hết torHanChoSan không ai hỏi thì phải tắt tiến trình chờ sẵn và trả khe")
}

// 11. Dọn thư mục kiểu cũ: fr/torrc, de/torrc bị xoá; tor/, data/, xx/ không có torrc, _mau còn nguyên.
func TestTorNhanh11DonThuMucCu(t *testing.T) {
	dir := t.TempDir()
	goc := filepath.Join(dir, "tor")
	tao := func(rel, tep string) {
		p := filepath.Join(goc, rel)
		if err := os.MkdirAll(p, 0755); err != nil {
			t.Fatal(err)
		}
		if tep != "" {
			if err := os.WriteFile(filepath.Join(p, tep), []byte("x"), 0600); err != nil {
				t.Fatal(err)
			}
		}
	}
	tao("fr", "torrc")
	tao("de", "torrc")
	tao("tor", "torrc")
	tao("data", "torrc")
	tao("xx", "khac.txt")
	tao("_mau", "cached-microdesc-consensus")
	tao("_nong", "torrc")
	tao("_khe0", "torrc")

	ql := torQuanLyMoi("", dir, false, 2, nil)
	defer ql.Close()

	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		_, errFR := os.Stat(filepath.Join(goc, "fr"))
		_, errDE := os.Stat(filepath.Join(goc, "de"))
		return os.IsNotExist(errFR) && os.IsNotExist(errDE)
	}, "thư mục kiểu cũ fr/, de/ có torrc phải bị xoá")

	for _, giu := range []string{"tor", "data", "xx", "_mau", "_nong", "_khe0"} {
		if _, err := os.Stat(filepath.Join(goc, giu)); err != nil {
			t.Fatalf("không được xoá thư mục %s: %v", giu, err)
		}
	}
}

// 12. consensus_weight < 200 bị bỏ, thiếu trường thì giữ; bảng torNutMacDinh bỏ IN và AZ.
func TestTorNhanh12ConsensusWeight(t *testing.T) {
	mau := `{
		"relays": [
			{"country":"in","exit_addresses":["198.51.100.1"],"consensus_weight":100},
			{"country":"de","exit_addresses":["198.51.100.2"],"consensus_weight":199},
			{"country":"de","exit_addresses":["198.51.100.3"],"consensus_weight":200},
			{"country":"fr","exit_addresses":["198.51.100.4"]},
			{"country":"us","exit_addresses":["198.51.100.5"],"consensus_weight":0}
		]
	}`
	kq := torDemIPOnionoo(mau)
	if kq["IN"] != 0 || kq["US"] != 0 {
		t.Fatalf("nút có consensus_weight < 200 phải bị bỏ, nhận %v", kq)
	}
	if kq["DE"] != 1 {
		t.Fatalf("DE chỉ được giữ 1 nút >= 200, nhận %d (%v)", kq["DE"], kq)
	}
	if kq["FR"] != 1 {
		t.Fatalf("nút thiếu trường consensus_weight phải được giữ, nhận %v", kq)
	}
	if torNutMacDinh["IN"] != 0 || torNutMacDinh["AZ"] != 0 {
		t.Fatalf("torNutMacDinh phải bỏ IN và AZ (IN=%d AZ=%d)", torNutMacDinh["IN"], torNutMacDinh["AZ"])
	}
}

// 13. Chọn vòng có ms nhỏ nhất (ms = 0 coi như lớn nhất), Mbps = 0.
func TestTorNhanh13ChonVongMsNhoNhat(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torChoVongThem = 350 * time.Millisecond
	ngMangThuong = func() bool { return true }

	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_MS_DIFF=1")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 2, nil)
	defer ql.Close()

	ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy()
	lr, err := ql.mo(ctx, "FR", nil)
	if err != nil {
		t.Fatalf("mo() lỗi: %v", err)
	}
	defer lr.Close()

	tt := lr.TT()
	if tt.Mbps != 0 || tt.Ms <= 0 || tt.Ms >= 90 {
		t.Fatalf("phải chọn vòng có ms nhỏ nhất (~15ms) và Mbps=0, nhận %+v", tt)
	}
}

// 14. nguonThat.Mo() với nước chỉ có Tor bị phạt hoặc Tor đang tạm nghỉ trả het_may (không phải nuoc_la).
func TestTorNhanh14MoNuocTorBiPhatTraHetMay(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	ngMangThuong = func() bool { return true }

	dir := t.TempDir()
	torNhanhTaoMauMoi(t, dir)
	ng := nguonMoi(NguonConf{Dir: dir, Tor: exe, VPNGate: false, TorOn: true, ToiDaTor: 2}, nil)
	defer ng.Close()

	// Phạt nước FR.
	ng.tor.ghiPhatNuoc("FR")
	_, err := ng.Mo(context.Background(), "FR", nil)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" || lm.Loi != "Nước này đang hết máy rảnh, thử lại sau ít phút hoặc chọn nước khác." {
		t.Fatalf("nước Tor bị phạt phải trả het_may đúng câu cũ, nhận %v", err)
	}

	// Tor tạm nghỉ: nước có trong bảng (DE) trả het_may, nước không hỗ trợ (ZZ) vẫn trả nuoc_la.
	ng.tor.mu.Lock()
	ng.tor.nghiDen = time.Now().Add(time.Minute)
	ng.tor.mu.Unlock()

	_, err = ng.Mo(context.Background(), "DE", nil)
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("khi Tor tạm nghỉ nước DE phải trả het_may, nhận %v", err)
	}
	_, err = ng.Mo(context.Background(), "ZZ", nil)
	if !errors.As(err, &lm) || lm.Ma != "nuoc_la" {
		t.Fatalf("nước lạ ZZ vẫn phải trả nuoc_la, nhận %v", err)
	}
}

// 15. torChep chậm 400 ms: gọi canChoSan() rồi bangNuoc()/coNuoc() trả lời < 50 ms (không giữ q.mu khi chép).
func TestTorNhanh15TorChepChamKhongChanBangNuoc(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	vaoChep := make(chan struct{})
	var vaoOnce sync.Once
	torChep = func(tu, den string) {
		vaoOnce.Do(func() { close(vaoChep) })
		time.Sleep(400 * time.Millisecond)
		torChepDanhBa(tu, den)
	}
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	dir := t.TempDir()
	torNhanhTaoMauMoi(t, dir)
	ql := torQuanLyMoi(exe, dir, true, 2, nil)
	defer ql.Close()

	ql.canChoSan()
	select {
	case <-vaoChep:
	case <-time.After(1 * time.Second):
		t.Fatal("torChep không được gọi khi canChoSan()")
	}

	t0 := time.Now()
	bn := ql.bangNuoc()
	ok := ql.coNuoc("FR")
	dur := time.Since(t0)
	if len(bn) == 0 || !ok {
		t.Fatalf("bangNuoc/coNuoc trả kết quả sai: len=%d ok=%v", len(bn), ok)
	}
	if dur >= 50*time.Millisecond {
		t.Fatalf("bangNuoc()/coNuoc() bị chậm khi đang chép danh bạ: %v (>= 50ms)", dur)
	}
}

// 16. dungTatCa() và Close() gọi lúc đang chép tệp → không mở tiến trình nào sau đó, khe được trả, trả về < 2 s.
func TestTorNhanh16DungTatCaVaCloseLucDangChep(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	ngMangThuong = func() bool { return true }

	var demStart int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&demStart, 1)
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1")
		return cmd
	}

	vaoChep := make(chan struct{}, 4)
	torChep = func(tu, den string) {
		select {
		case vaoChep <- struct{}{}:
		default:
		}
		time.Sleep(200 * time.Millisecond)
		torChepDanhBa(tu, den)
	}

	dir := t.TempDir()
	torNhanhTaoMauMoi(t, dir)
	ql := torQuanLyMoi(exe, dir, true, 2, nil)
	defer ql.Close()

	// a) dungTatCa() lúc đang chép tệp.
	ql.canChoSan()
	select {
	case <-vaoChep:
	case <-time.After(1 * time.Second):
		t.Fatal("torChep chưa chạy trước dungTatCa()")
	}
	t0 := time.Now()
	ql.dungTatCa()
	if dur := time.Since(t0); dur >= 2*time.Second {
		t.Fatalf("dungTatCa() trả về quá chậm: %v", dur)
	}
	if got := atomic.LoadInt32(&demStart); got != 0 {
		t.Fatalf("không được mở tiến trình nào sau dungTatCa(), thực tế %d", got)
	}
	ql.mu.Lock()
	soKhe := len(ql.kheDung)
	cs := ql.choSan
	ql.mu.Unlock()
	if soKhe != 0 || cs != nil {
		t.Fatalf("sau dungTatCa() khe phải được trả và choSan == nil (soKhe=%d, choSan=%v)", soKhe, cs)
	}

	// Xoá consensus trong _khe0 để lần mở tiếp theo cũng đi qua torChep.
	_ = os.Remove(filepath.Join(dir, "tor", "_khe0", "cached-microdesc-consensus"))

	// b) Close() lúc đang chép tệp.
	ql.canChoSan()
	select {
	case <-vaoChep:
	case <-time.After(1 * time.Second):
		t.Fatal("torChep chưa chạy trước Close()")
	}
	t0 = time.Now()
	ql.Close()
	if dur := time.Since(t0); dur >= 2*time.Second {
		t.Fatalf("Close() trả về quá chậm: %v", dur)
	}
	if got := atomic.LoadInt32(&demStart); got != 0 {
		t.Fatalf("không được mở tiến trình nào sau Close(), thực tế %d", got)
	}
	ql.mu.Lock()
	soKhe = len(ql.kheDung)
	cs = ql.choSan
	ql.mu.Unlock()
	if soKhe != 0 || cs != nil {
		t.Fatalf("sau Close() khe phải được trả và choSan == nil (soKhe=%d, choSan=%v)", soKhe, cs)
	}
}

// 17. ctx huỷ lúc tiến trình chờ sẵn đang khởi động → tiến trình còn sống, thành rảnh ở q.chay[cc], lần sau dùng lại và người thứ hai cùng cc vẫn dùng được, không mở thêm.
func TestTorNhanh17HuyCtxLucChoSanDangKhoiDongGiuTienTrinh(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	ngMangThuong = func() bool { return true }

	var demMo int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&demMo, 1)
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_BOOT_DELAY_MS=260")
		return cmd
	}

	ql := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		ql.mu.Lock()
		ok := ql.choSan != nil
		ql.mu.Unlock()
		return ok
	}, "chưa thấy tiến trình chờ sẵn")

	ql.mu.Lock()
	pChoSan := ql.choSan
	ql.mu.Unlock()

	// Khách 1 huỷ ctx khi tiến trình chờ sẵn còn đang khởi động → nhận qua_gio ngay, không giết tiến trình.
	ctx1, huy1 := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer huy1()
	_, err := ql.mo(ctx1, "FR", nil)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "qua_gio" {
		t.Fatalf("khách huỷ giữa chừng phải nhận qua_gio, nhận %v", err)
	}
	if pChoSan.daXong() {
		t.Fatal("huỷ ctx lúc đang nhận tiến trình chờ sẵn không được giết tiến trình")
	}

	// Chờ goroutine nền làm nốt sanSang + SETCONF + giamDung() → tiến trình rảnh ở q.chay["FR"].
	torNhanhChoDieuKien(t, 2*time.Second, func() bool {
		ql.mu.Lock()
		p := ql.chay["FR"]
		ql.mu.Unlock()
		if p != pChoSan || !p.daSanSang() {
			return false
		}
		p.mu.Lock()
		ns := p.nuocSan
		ranh := p.soDung == 0 && !p.nhanTu.IsZero()
		p.mu.Unlock()
		if !ranh || ns == nil {
			return false
		}
		select {
		case <-ns:
			return true
		default:
			return false
		}
	}, "tiến trình phải hoàn tất nền và thành rảnh ở q.chay[FR]")

	if got := atomic.LoadInt32(&demMo); got != 1 {
		t.Fatalf("chỉ được mở đúng 1 tiến trình, thực tế %d", got)
	}

	// Lần mở kế tiếp cùng nước FR dùng lại đúng tiến trình đó, không mở thêm.
	ctx2, huy2 := context.WithTimeout(context.Background(), 3*time.Second)
	defer huy2()
	lr, err := ql.mo(ctx2, "FR", nil)
	if err != nil {
		t.Fatalf("mở lại FR lỗi: %v", err)
	}
	defer lr.Close()

	ql.mu.Lock()
	pFR := ql.chay["FR"]
	ql.mu.Unlock()
	if pFR != pChoSan {
		t.Fatalf("lần mở kế tiếp phải dùng lại đúng pChoSan (pFR=%p, pChoSan=%p)", pFR, pChoSan)
	}
	if got := atomic.LoadInt32(&demMo); got != 1 {
		t.Fatalf("lần mở kế tiếp không được mở thêm tiến trình, thực tế %d", got)
	}
	scLog, err := os.ReadFile(filepath.Join(pChoSan.dataDir, "setconf.log"))
	if err != nil || !strings.Contains(string(scLog), "ExitNodes={fr}") {
		t.Fatalf("setconf.log thiếu ExitNodes={fr}: err=%v nội dung=%q", err, string(scLog))
	}

	// Kiểm tra thêm: người thứ hai đang chờ cùng nước DE vẫn dùng được khi người đầu huỷ ctx giữa chừng.
	atomic.StoreInt32(&demMo, 0)
	ql2 := torQuanLyMoi(exe, t.TempDir(), true, 4, nil)
	defer ql2.Close()

	ql2.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		ql2.mu.Lock()
		ok := ql2.choSan != nil
		ql2.mu.Unlock()
		return ok
	}, "chưa thấy tiến trình chờ sẵn cho ql2")
	ql2.mu.Lock()
	p2 := ql2.choSan
	ql2.mu.Unlock()

	err1Ch := make(chan error, 1)
	go func() {
		c1, h1 := context.WithTimeout(context.Background(), 50*time.Millisecond)
		defer h1()
		_, e := ql2.mo(c1, "DE", nil)
		err1Ch <- e
	}()
	// Đợi khách 1 gắn p2 vào ql2.chay["DE"] rồi khách 2 cùng chờ DE.
	torNhanhChoDieuKien(t, 500*time.Millisecond, func() bool {
		ql2.mu.Lock()
		ok := ql2.chay["DE"] == p2
		ql2.mu.Unlock()
		return ok
	}, "khách 1 chưa nhận p2 cho DE")

	c2, h2 := context.WithTimeout(context.Background(), 3*time.Second)
	defer h2()
	lr2, err2 := ql2.mo(c2, "DE", nil)
	if err2 != nil {
		t.Fatalf("khách 2 cùng nước DE phải thành công sau khi khách 1 huỷ, nhận %v", err2)
	}
	defer lr2.Close()

	err1 := <-err1Ch
	if !errors.As(err1, &lm) || lm.Ma != "qua_gio" {
		t.Fatalf("khách 1 phải nhận qua_gio, nhận %v", err1)
	}
	if got := atomic.LoadInt32(&demMo); got != 1 {
		t.Fatalf("khách 1 huỷ + khách 2 cùng nước chỉ được mở 1 tiến trình, thực tế %d", got)
	}
}

// 18. Tiến trình không bao giờ đạt 100 % → mo() trả het_may trong khoảng torHanKhoiDong (+20 %), chỉ 1 tiến trình được mở.
func TestTorNhanh18KhongDat100TraHetMayMotTienTrinh(t *testing.T) {
	defer torNhanhLuuBien()()
	exe := torNhanhExe(t)
	torTraceURL = "http://trace.test:80/cdn-cgi/trace"
	torHanKhoiDong = 500 * time.Millisecond
	ngMangThuong = func() bool { return true }

	var demMo int32
	torTaoLenh = func(bin, torrc string) *exec.Cmd {
		atomic.AddInt32(&demMo, 1)
		cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
		cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_NO_BOOT=1")
		return cmd
	}

	// Trường hợp nhận tiến trình chờ sẵn đang khởi động (không được mở nguội thêm lần 2).
	dir1 := t.TempDir()
	torNhanhTaoMauMoi(t, dir1)
	ql := torQuanLyMoi(exe, dir1, true, 2, nil)
	defer ql.Close()

	ql.canChoSan()
	torNhanhChoDieuKien(t, 1*time.Second, func() bool {
		return atomic.LoadInt32(&demMo) == 1
	}, "chờ tiến trình chờ sẵn bắt đầu")
	tStart := time.Now()
	time.Sleep(120 * time.Millisecond)

	_, err := ql.mo(context.Background(), "FR", nil)
	tong := time.Since(tStart)
	var lm *LoiMa
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("không đạt 100%% phải trả het_may, nhận %v", err)
	}
	if got := atomic.LoadInt32(&demMo); got != 1 {
		t.Fatalf("chỉ được mở 1 tiến trình cho lượt đó, thực tế %d", got)
	}
	hanToiDa := torHanKhoiDong + torHanKhoiDong/5
	if tong > hanToiDa {
		t.Fatalf("thời gian chờ vượt quá torHanKhoiDong+20%% (%v > %v)", tong, hanToiDa)
	}

	// Trường hợp mở nguội trực tiếp.
	atomic.StoreInt32(&demMo, 0)
	dir2 := t.TempDir()
	torNhanhTaoMauMoi(t, dir2)
	ql2 := torQuanLyMoi(exe, dir2, true, 2, nil)
	defer ql2.Close()

	t0 := time.Now()
	_, err = ql2.mo(context.Background(), "DE", nil)
	dur := time.Since(t0)
	if !errors.As(err, &lm) || lm.Ma != "het_may" {
		t.Fatalf("mở nguội không đạt 100%% phải trả het_may, nhận %v", err)
	}
	if got := atomic.LoadInt32(&demMo); got != 1 {
		t.Fatalf("mở nguội chỉ được mở 1 tiến trình, thực tế %d", got)
	}
	if dur > hanToiDa {
		t.Fatalf("mở nguội trả về quá chậm: %v > %v", dur, hanToiDa)
	}
}

// 19. Khởi động lỗi trước Start (bin trỏ tới tệp không chạy được) → het_may ngay, không bị tính tạm nghỉ.
func TestTorNhanh19LoiStartKhongTinhTamNghi(t *testing.T) {
	defer torNhanhLuuBien()()
	ngMangThuong = func() bool { return true }

	dir := t.TempDir()
	badBin := filepath.Join(dir, "khong_chay_duoc.txt")
	if err := os.WriteFile(badBin, []byte("khong phai tep thuc thi"), 0600); err != nil {
		t.Fatal(err)
	}

	ql := torQuanLyMoi(badBin, dir, true, 2, nil)
	defer ql.Close()
	if !ql.dangBat() {
		t.Fatal("tệp badBin tồn tại nên Tor phải ở trạng thái bật để kiểm lỗi Start")
	}

	for lan := 1; lan <= 3; lan++ {
		t0 := time.Now()
		_, err := ql.mo(context.Background(), "FR", nil)
		dur := time.Since(t0)
		var lm *LoiMa
		if !errors.As(err, &lm) || lm.Ma != "het_may" {
			t.Fatalf("lần %d: phải trả het_may, nhận %v", lan, err)
		}
		if dur >= 2*time.Second {
			t.Fatalf("lần %d: lỗi Start phải trả về ngay, mất %v", lan, dur)
		}
		ql.mu.Lock()
		loiLien := ql.loiKhoiLien
		soKhe := len(ql.kheDung)
		ql.mu.Unlock()
		if loiLien != 0 || ql.dangNghi() {
			t.Fatalf("lần %d: lỗi trước Start không được tính vào tạm nghỉ (loiKhoiLien=%d dangNghi=%v)", lan, loiLien, ql.dangNghi())
		}
		if soKhe != 0 {
			t.Fatalf("lần %d: lỗi trước Start phải trả khe ngay, còn %d", lan, soKhe)
		}
	}
	if !ql.coNuoc("FR") || len(ql.bangNuoc()) == 0 {
		t.Fatal("sau lỗi Start danh sách nước Tor không được bị tắt bởi tạm nghỉ")
	}
}

// 20. Hạn khởi động lần đầu khi chưa có danh bạ (hoặc tệp 0 byte) dùng torHanKhoiLanDau; đã có danh bạ vẫn dùng torHanKhoiDong.
func TestTorNhanh20HanKhoiLanDauDanhBa(t *testing.T) {
	t.Run("chua_co_danh_ba", func(t *testing.T) {
		defer torNhanhLuuBien()()
		exe := torNhanhExe(t)
		torTraceURL = "http://trace.test:80/cdn-cgi/trace"
		torHanKhoiDong = 150 * time.Millisecond
		torHanKhoiLanDau = 1200 * time.Millisecond
		ngMangThuong = func() bool { return true }

		torTaoLenh = func(bin, torrc string) *exec.Cmd {
			cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
			cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_BOOT_DELAY_MS=350")
			return cmd
		}

		// Chưa có danh bạ trong _mau và trong khe → dùng torHanKhoiLanDau, thành công và không đếm lỗi.
		dir := t.TempDir()
		ql := torQuanLyMoi(exe, dir, true, 2, nil)
		defer ql.Close()

		ctx, huy := context.WithTimeout(context.Background(), 3*time.Second)
		defer huy()
		lr, err := ql.mo(ctx, "FR", nil)
		if err != nil {
			t.Fatalf("chưa có danh bạ phải theo torHanKhoiLanDau và thành công, nhận lỗi: %v", err)
		}
		lr.Close()

		ql.mu.Lock()
		loiLien := ql.loiKhoiLien
		ql.mu.Unlock()
		if loiLien != 0 || ql.dangNghi() {
			t.Fatalf("khởi động lần đầu thành công không được đếm lỗi (loiKhoiLien=%d dangNghi=%v)", loiLien, ql.dangNghi())
		}

		// Tệp consensus 0 byte trong khe (không có _mau) cũng phải dùng torHanKhoiLanDau.
		dir0 := t.TempDir()
		khe0 := filepath.Join(dir0, "tor", "_khe0")
		if err := os.MkdirAll(khe0, 0755); err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(filepath.Join(khe0, "cached-microdesc-consensus"), nil, 0600); err != nil {
			t.Fatal(err)
		}
		ql0 := torQuanLyMoi(exe, dir0, true, 2, nil)
		defer ql0.Close()

		lr0, err := ql0.mo(ctx, "DE", nil)
		if err != nil {
			t.Fatalf("tệp danh bạ 0 byte phải theo torHanKhoiLanDau và thành công, nhận lỗi: %v", err)
		}
		lr0.Close()
		ql0.mu.Lock()
		loiLien0 := ql0.loiKhoiLien
		ql0.mu.Unlock()
		if loiLien0 != 0 || ql0.dangNghi() {
			t.Fatalf("tệp danh bạ 0 byte thành công không được đếm lỗi (loiKhoiLien=%d dangNghi=%v)", loiLien0, ql0.dangNghi())
		}
	})

	t.Run("da_co_danh_ba", func(t *testing.T) {
		defer torNhanhLuuBien()()
		exe := torNhanhExe(t)
		torTraceURL = "http://trace.test:80/cdn-cgi/trace"
		torHanKhoiDong = 200 * time.Millisecond
		torHanKhoiLanDau = 2 * time.Second
		ngMangThuong = func() bool { return true }

		torTaoLenh = func(bin, torrc string) *exec.Cmd {
			cmd := exec.Command(exe, "-test.run=^TestTorHelperProcess$", "--", "-f", torrc)
			cmd.Env = append(os.Environ(), "CBVPN_FAKE_TOR=1", "CBVPN_FAKE_BOOT_DELAY_MS=700")
			return cmd
		}

		dir := t.TempDir()
		torNhanhTaoMauMoi(t, dir)
		ql := torQuanLyMoi(exe, dir, true, 2, nil)
		defer ql.Close()

		t0 := time.Now()
		_, err := ql.mo(context.Background(), "FR", nil)
		dur := time.Since(t0)
		var lm *LoiMa
		if !errors.As(err, &lm) || lm.Ma != "het_may" {
			t.Fatalf("đã có danh bạ và trễ quá torHanKhoiDong phải trả het_may, nhận %v", err)
		}
		if dur >= 600*time.Millisecond {
			t.Fatalf("đã có danh bạ phải cắt theo torHanKhoiDong (~200ms), thực tế mất %v", dur)
		}
		ql.mu.Lock()
		loiLien := ql.loiKhoiLien
		ql.mu.Unlock()
		if loiLien != 1 {
			t.Fatalf("quá torHanKhoiDong khi đã có danh bạ phải đếm 1 lỗi, thực tế %d", loiLien)
		}
	})
}

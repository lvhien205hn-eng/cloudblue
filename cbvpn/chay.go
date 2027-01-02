// chay.go — lệnh « cbvpn chay -c conf.json », đọc cấu hình, nhật ký tự cắt 1 MB, làm mới danh sách và tắt êm (02/01r5 · #173).
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"net"
	"net/http"
	"net/netip"
	"os"
	"os/signal"
	"path/filepath"
	"runtime/debug"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"
)

// Conf là cấu hình từ tệp conf.json.
type Conf struct {
	Khoa     string   `json:"khoa"`
	Socks    []string `json:"socks"`
	API      string   `json:"api"`
	Dir      string   `json:"dir"`
	Tor      string   `json:"tor"`
	VPNGate  bool     `json:"vpngate"`
	TorOn    bool     `json:"tor_on"`
	MoiHam   int      `json:"moi_ham"`
	ToiDaHam int      `json:"toi_da_ham"`
	ToiDaTor int      `json:"toi_da_tor"`
	NghiPhut int      `json:"nghi_phut"`
	MoLan    bool     `json:"mo_lan"`
	Tun      bool     `json:"tun"`
}

// sauKhiChay dành cho chế độ card mạng (tun): khác nil thì gọi 1 lần sau khi API + KhoiPhuc đã chạy;
// hàm dung trả về (nếu khác nil) được gọi khi tắt, TRƯỚC ql.Close().
var sauKhiChay func(ctx context.Context, c Conf, ql *QuanLy, log func(string, ...any)) (dung func())

var chuKyThuLaiSocks = 15 * time.Second

func laLoopbackAddr(addr string) bool {
	h, _, err := net.SplitHostPort(strings.TrimSpace(addr))
	if err != nil {
		return false
	}
	h = strings.TrimSpace(h)
	if strings.EqualFold(h, "localhost") {
		return true
	}
	if a, err := netip.ParseAddr(h); err == nil {
		return a.Unmap().IsLoopback()
	}
	return false
}

func kiemDiaChiCong(addr string) (string, int, error) {
	h, ps, err := net.SplitHostPort(strings.TrimSpace(addr))
	if err != nil {
		return "", 0, fmt.Errorf("địa chỉ cổng không hợp lệ (%s): %v", addr, err)
	}
	p, err := strconv.Atoi(ps)
	if err != nil || p < 1 || p > 65535 {
		return "", 0, fmt.Errorf("số cổng không hợp lệ (%s)", addr)
	}
	return h, p, nil
}

func kiemConf(c *Conf) error {
	if len(c.Khoa) < 24 {
		return errors.New("khoa phải dài ít nhất 24 ký tự")
	}
	if _, _, err := kiemDiaChiCong(c.API); err != nil {
		return fmt.Errorf("cổng api: %v", err)
	}
	if !c.Tun && len(c.Socks) == 0 {
		return errors.New("thiếu địa chỉ cổng socks")
	}
	for _, s := range c.Socks {
		h, _, err := kiemDiaChiCong(s)
		if err != nil {
			return fmt.Errorf("cổng socks: %v", err)
		}
		hl := strings.TrimSpace(h)
		if !c.MoLan && (hl == "" || hl == "0.0.0.0" || hl == "::" || hl == "*") {
			return fmt.Errorf("không cho phép mở socks trên %s khi chưa bật mo_lan", s)
		}
	}
	if c.MoiHam <= 0 {
		c.MoiHam = 3
	}
	if c.ToiDaHam <= 0 {
		c.ToiDaHam = 40
	}
	if c.ToiDaTor <= 0 {
		c.ToiDaTor = 12
	}
	return nil
}

func docConf(path string) (Conf, error) {
	var c Conf
	b, err := os.ReadFile(path)
	if err != nil {
		return c, err
	}
	if err := json.Unmarshal(b, &c); err != nil {
		return c, err
	}
	if err := kiemConf(&c); err != nil {
		return c, err
	}
	return c, nil
}

// nhatKy ghi log ra <dir>/cbvpn.log, tự cắt ở 1 MB và giữ 1 tệp cũ (.1).
type nhatKy struct {
	mu   sync.Mutex
	path string
	f    *os.File
	size int64
	max  int64
}

func nhatKyMoi(dir string) *nhatKy {
	nk := &nhatKy{max: 1 << 20}
	if dir == "" {
		return nk
	}
	if err := os.MkdirAll(dir, 0700); err != nil {
		return nk
	}
	nk.path = filepath.Join(dir, "cbvpn.log")
	nk.moLocked()
	return nk
}

func (n *nhatKy) moLocked() {
	if n.path == "" {
		return
	}
	f, err := os.OpenFile(n.path, os.O_CREATE|os.O_APPEND|os.O_WRONLY, 0600)
	if err != nil {
		return
	}
	n.f = f
	if st, err := f.Stat(); err == nil {
		n.size = st.Size()
	} else {
		n.size = 0
	}
}

func (n *nhatKy) Log(format string, args ...any) {
	line := fmt.Sprintf("%s %s\n", time.Now().Format("2006-01-02 15:04:05"), fmt.Sprintf(format, args...))
	n.mu.Lock()
	defer n.mu.Unlock()
	if n.f == nil {
		return
	}
	if n.size+int64(len(line)) > n.max {
		_ = n.f.Close()
		n.f = nil
		old := n.path + ".1"
		_ = os.Remove(old)
		_ = os.Rename(n.path, old)
		n.moLocked()
		if n.f == nil {
			return
		}
	}
	k, _ := n.f.WriteString(line)
	n.size += int64(k)
}

func (n *nhatKy) Close() {
	n.mu.Lock()
	defer n.mu.Unlock()
	if n.f != nil {
		_ = n.f.Close()
		n.f = nil
	}
}

func moCong(ctx context.Context, addr string) (net.Listener, error) {
	var last error
	for i := 0; i < 10; i++ {
		ln, err := net.Listen("tcp", addr)
		if err == nil {
			return ln, nil
		}
		last = err
		if i == 9 {
			break
		}
		t := time.NewTimer(time.Second)
		select {
		case <-ctx.Done():
			t.Stop()
			return nil, ctx.Err()
		case <-t.C:
		}
	}
	return nil, last
}

// chayVoi chạy toàn bộ cbvpn (API + SOCKS5 + QuanLy + Be) với nguồn cho sẵn; giữ chữ ký cũ cho test.
func chayVoi(ctx context.Context, c Conf, ng Nguon) error {
	nk := nhatKyMoi(c.Dir)
	defer nk.Close()
	return chayVoiNK(ctx, c, ng, nk)
}

// chayVoiNK chạy toàn bộ cbvpn dùng chung 1 đối tượng nhatKy (tránh 2 tay cầm file trên Windows).
func chayVoiNK(ctx context.Context, c Conf, ng Nguon, nk *nhatKy) error {
	if err := kiemConf(&c); err != nil {
		return err
	}
	if ng == nil {
		return errors.New("chưa có nguồn đường ra")
	}

	debug.SetMemoryLimit(600 << 20)
	debug.SetGCPercent(60)

	if nk == nil {
		nk = nhatKyMoi(c.Dir)
		defer nk.Close()
	}

	runCtx, cancel := context.WithCancel(ctx)
	defer cancel()

	be := beMoi(ng, c.MoiHam, c.ToiDaHam)
	ql := quanLyMoi(ng, be, c.Dir, nk.Log)
	socks := socksMoi(ql, nk.Log)

	var lucTai int64
	var dangTai int32
	taiDauXong := make(chan struct{})
	var taiDauOnce sync.Once
	lamMoiNgam := func(ep bool) {
		if !atomic.CompareAndSwapInt32(&dangTai, 0, 1) {
			return
		}
		go func() {
			defer atomic.StoreInt32(&dangTai, 0)
			tctx, tcancel := context.WithTimeout(runCtx, 30*time.Second)
			ng.LamMoi(tctx, ep)
			tcancel()
			atomic.StoreInt64(&lucTai, time.Now().Unix())
			taiDauOnce.Do(func() { close(taiDauXong) })
		}()
	}

	// Mở cổng API (thử lại 10 lần × 1s nếu bận).
	apiLn, err := moCong(runCtx, c.API)
	if err != nil {
		ql.Close()
		be.Close()
		return fmt.Errorf("không mở được cổng API %s: %v", c.API, err)
	}

	// Mở các cổng SOCKS5: loopback không mở được → dừng hẳn; không phải loopback → ghi nhật ký và thử lại mỗi 15 giây.
	var socksLns []net.Listener
	var socksThuLai []string
	for _, addr := range c.Socks {
		if laLoopbackAddr(addr) {
			ln, err := moCong(runCtx, addr)
			if err != nil {
				_ = apiLn.Close()
				for _, sl := range socksLns {
					_ = sl.Close()
				}
				ql.Close()
				be.Close()
				return fmt.Errorf("không mở được cổng SOCKS %s: %v", addr, err)
			}
			socksLns = append(socksLns, ln)
			continue
		}
		ln, err := net.Listen("tcp", addr)
		if err != nil {
			nk.Log("chưa mở được cổng SOCKS %s (%v), sẽ thử lại định kỳ", addr, err)
			socksThuLai = append(socksThuLai, addr)
			continue
		}
		socksLns = append(socksLns, ln)
	}

	api := apiMoi(
		c.Khoa,
		ql,
		be,
		ng,
		func() { cancel() },
		func() { lamMoiNgam(false) },
		func() int64 { return atomic.LoadInt64(&lucTai) },
	)
	api.layNghe = socks.Nghe
	api.taiDauXong = taiDauXong
	srv := api.httpServer()

	// Khôi phục danh sách máy từ may.json và làm mới danh sách nước lúc bật.
	if err := ql.KhoiPhuc(); err != nil {
		nk.Log("lỗi đọc may.json: %v", err)
	}
	lamMoiNgam(false)

	for _, ln := range socksLns {
		l := ln
		if socks.dangKyLn(l) {
			go socks.phucVuLn(l)
		}
	}

	// Thử lại mở các cổng SOCKS không phải loopback mỗi 15 giây tới khi được.
	for _, addr := range socksThuLai {
		a := addr
		go func() {
			buoc := chuKyThuLaiSocks
			if buoc <= 0 {
				buoc = 15 * time.Second
			}
			tk := time.NewTicker(buoc)
			defer tk.Stop()
			for {
				select {
				case <-runCtx.Done():
					return
				case <-tk.C:
					ln, err := net.Listen("tcp", a)
					if err != nil {
						continue
					}
					nk.Log("đã mở được cổng SOCKS %s", a)
					go socks.PhucVu(ln)
					return
				}
			}
		}()
	}

	apiErr := make(chan error, 1)
	go func() {
		err := srv.Serve(apiLn)
		if err != nil && !errors.Is(err, http.ErrServerClosed) {
			apiErr <- err
			return
		}
		apiErr <- nil
	}()

	var dungSau func()
	if hook := sauKhiChay; hook != nil {
		dungSau = hook(runCtx, c, ql, nk.Log)
	}

	// Vòng làm mới định kỳ 30 phút khi có máy đang bật.
	go func() {
		tk := time.NewTicker(30 * time.Minute)
		defer tk.Stop()
		for {
			select {
			case <-runCtx.Done():
				return
			case <-tk.C:
				if ql.SoMay() > 0 {
					lamMoiNgam(false)
				}
			}
		}
	}()

	// Vòng tự thoát khi rảnh theo nghi_phut.
	if c.NghiPhut > 0 {
		han := time.Duration(c.NghiPhut) * time.Minute
		go func() {
			buoc := 15 * time.Second
			if han/2 < buoc {
				buoc = han / 2
			}
			if buoc < 100*time.Millisecond {
				buoc = 100 * time.Millisecond
			}
			tk := time.NewTicker(buoc)
			defer tk.Stop()
			for {
				select {
				case <-runCtx.Done():
					return
				case <-tk.C:
					if ql.SoMay() == 0 && time.Since(api.lanGoiCuoi()) >= han {
						nk.Log("không có máy bật và hết thời gian nghỉ (%d phút), tự thoát", c.NghiPhut)
						cancel()
						return
					}
				}
			}
		}()
	}

	nk.Log("cbvpn %s đã khởi động (api=%s)", VER, c.API)

	var retErr error
	select {
	case <-runCtx.Done():
	case err := <-apiErr:
		if err != nil {
			retErr = err
		}
		cancel()
	}

	// Đóng êm: tắt API, tắt SOCKS5, gọi hàm dung của sauKhiChay (trước ql.Close), lưu và đóng QuanLy, đóng bể đường.
	shCtx, shCancel := context.WithTimeout(context.Background(), 5*time.Second)
	_ = srv.Shutdown(shCtx)
	shCancel()
	socks.Close()
	if dungSau != nil {
		dungSau()
	}
	ql.Close()
	be.Close()
	nk.Log("cbvpn đã tắt êm")
	return retErr
}

func lenhChay(args []string) {
	f := flag.NewFlagSet("chay", flag.ExitOnError)
	confPath := f.String("c", "conf.json", "tệp cấu hình JSON")
	_ = f.Parse(args)

	c, err := docConf(*confPath)
	if err != nil {
		fmt.Fprintln(os.Stderr, "lỗi cấu hình:", err)
		os.Exit(2)
	}

	nk := nhatKyMoi(c.Dir)
	defer nk.Close()
	ng := nguonMoi(NguonConf{
		Dir:      c.Dir,
		Tor:      c.Tor,
		VPNGate:  c.VPNGate,
		TorOn:    c.TorOn,
		ToiDaTor: c.ToiDaTor,
	}, nk.Log)
	defer ng.Close()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	if err := chayVoiNK(ctx, c, ng, nk); err != nil {
		fmt.Fprintln(os.Stderr, "lỗi chạy cbvpn:", err)
		os.Exit(1)
	}
}

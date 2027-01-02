// may.go — quản lý từng máy khách, đổi nước/IP không đứt kết nối, tự nối lại, xoay IP và lưu may.json (02/01r5 · #173).
package main

import (
	"context"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"fmt"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

// TTMay là trạng thái 1 máy khách trả qua API.
type TTMay struct {
	Ten   string  `json:"ten,omitempty"`
	On    bool    `json:"on"`
	CC    string  `json:"cc,omitempty"`
	Chon  string  `json:"chon,omitempty"` // 02/01r7 · #180: "XR" | "XA" khi khách chọn kiểu đặc biệt
	IP    string  `json:"ip,omitempty"`
	Loai  string  `json:"loai,omitempty"`
	Ms    int     `json:"ms,omitempty"`
	Mbps  float64 `json:"mbps,omitempty"`
	Tu    int64   `json:"tu,omitempty"`
	Trang string  `json:"trang"`
	Loi   string  `json:"loi,omitempty"`
	Xoay  string  `json:"xoay,omitempty"`
	Phut  int     `json:"phut,omitempty"`
	Ngat  bool    `json:"ngat"` // 02/01r7 · #181: LUÔN false (đã bỏ chế độ ngắt mạng), giữ trường cho app cũ
	Ke    int64   `json:"ke"`
	Dem   int     `json:"dem,omitempty"`
}

// DatReq là tham số của POST /dat.
type DatReq struct {
	May  string `json:"may"`
	MK   string `json:"mk"`
	CC   string `json:"cc"`
	Xoay string `json:"xoay"`
	Phut int    `json:"phut"`
	Ngat bool   `json:"ngat"` // 02/01r7 · #181: app cũ còn gửi; nhận mà bỏ qua
}

// CaiReq là tham số của POST /cai.
type CaiReq struct {
	May  string `json:"may"`
	Xoay string `json:"xoay"`
	Phut int    `json:"phut"`
	Ngat bool   `json:"ngat"` // 02/01r7 · #181: app cũ còn gửi; nhận mà bỏ qua
}

type mayLuu struct {
	Ten  string   `json:"ten"`
	MK   string   `json:"mk"`
	CC   string   `json:"cc"`
	Xoay string   `json:"xoay"`
	Phut int      `json:"phut"`
	IPCu []string `json:"ip_cu,omitempty"`
}

var (
	camV4 = []netip.Prefix{
		netip.MustParsePrefix("0.0.0.0/8"),
		netip.MustParsePrefix("10.0.0.0/8"),
		netip.MustParsePrefix("100.64.0.0/10"),
		netip.MustParsePrefix("127.0.0.0/8"),
		netip.MustParsePrefix("169.254.0.0/16"),
		netip.MustParsePrefix("172.16.0.0/12"),
		netip.MustParsePrefix("192.168.0.0/16"),
		netip.MustParsePrefix("224.0.0.0/4"),
		netip.MustParsePrefix("240.0.0.0/4"),
		netip.MustParsePrefix("255.255.255.255/32"),
	}
	camV6 = []netip.Prefix{
		netip.MustParsePrefix("::/128"),
		netip.MustParsePrefix("::1/128"),
		netip.MustParsePrefix("100::/64"),
		netip.MustParsePrefix("2001:db8::/32"),
		netip.MustParsePrefix("fc00::/7"),
		netip.MustParsePrefix("fe80::/10"),
		netip.MustParsePrefix("fec0::/10"),
		netip.MustParsePrefix("ff00::/8"),
	}
	noiBoV4 = []netip.Prefix{
		netip.MustParsePrefix("127.0.0.0/8"),
		netip.MustParsePrefix("10.0.0.0/8"),
		netip.MustParsePrefix("172.16.0.0/12"),
		netip.MustParsePrefix("192.168.0.0/16"),
		netip.MustParsePrefix("100.64.0.0/10"),
		netip.MustParsePrefix("169.254.0.0/16"),
	}
	noiBoV6 = []netip.Prefix{
		netip.MustParsePrefix("::1/128"),
		netip.MustParsePrefix("fc00::/7"),
		netip.MustParsePrefix("fe80::/10"),
	}
)

// diaChiCam trả về true nếu địa chỉ IP thuộc vùng cấm (nội bộ, loopback, multicast, broadcast...).
func diaChiCam(a netip.Addr) bool {
	if !a.IsValid() {
		return true
	}
	a = a.Unmap()
	if a.Is4() {
		for _, p := range camV4 {
			if p.Contains(a) {
				return true
			}
		}
		return false
	}
	for _, p := range camV6 {
		if p.Contains(a) {
			return true
		}
	}
	return false
}

// diaChiNoiBo trả về true nếu địa chỉ người gọi SOCKS5 thuộc loopback hoặc mạng nội bộ.
func diaChiNoiBo(a netip.Addr) bool {
	if !a.IsValid() {
		return false
	}
	a = a.Unmap()
	if a.Is4() {
		for _, p := range noiBoV4 {
			if p.Contains(a) {
				return true
			}
		}
		return false
	}
	for _, p := range noiBoV6 {
		if p.Contains(a) {
			return true
		}
	}
	return false
}

func kiemRemoteAddr(addr net.Addr) error {
	if addr == nil {
		return nil
	}
	switch v := addr.(type) {
	case *net.TCPAddr:
		if a, ok := netip.AddrFromSlice(v.IP); ok {
			if diaChiCam(a) {
				return errCam
			}
		}
	case *net.UDPAddr:
		if a, ok := netip.AddrFromSlice(v.IP); ok {
			if diaChiCam(a) {
				return errCam
			}
		}
	default:
		h, _, err := net.SplitHostPort(addr.String())
		if err == nil {
			if a, err := netip.ParseAddr(h); err == nil && diaChiCam(a) {
				return errCam
			}
		}
	}
	return nil
}

// nhomKetNoi theo dõi các kết nối đang mở trên 1 đường ra để chờ đóng êm (tối đa 30 giây) khi đổi đường.
type nhomKetNoi struct {
	mu    sync.Mutex
	conns map[net.Conn]struct{}
	het   chan struct{}
	dang  bool
}

func nhomMoi() *nhomKetNoi {
	return &nhomKetNoi{
		conns: make(map[net.Conn]struct{}),
		het:   make(chan struct{}),
	}
}

// them thêm c vào nhóm; trả false nếu nhóm đã bắt đầu xả (02/01r9 · #186).
func (n *nhomKetNoi) them(c net.Conn) bool {
	n.mu.Lock()
	if n.dang {
		n.mu.Unlock()
		return false
	}
	n.conns[c] = struct{}{}
	n.mu.Unlock()
	return true
}

func (n *nhomKetNoi) xoa(c net.Conn) {
	n.mu.Lock()
	delete(n.conns, c)
	if n.dang && len(n.conns) == 0 {
		select {
		case <-n.het:
		default:
			close(n.het)
		}
	}
	n.mu.Unlock()
}

func (n *nhomKetNoi) batDauXa() (conLai int) {
	n.mu.Lock()
	n.dang = true
	conLai = len(n.conns)
	if conLai == 0 {
		select {
		case <-n.het:
		default:
			close(n.het)
		}
	}
	n.mu.Unlock()
	return conLai
}

func (n *nhomKetNoi) dongHet() {
	n.mu.Lock()
	ds := make([]net.Conn, 0, len(n.conns))
	for c := range n.conns {
		ds = append(ds, c)
	}
	n.mu.Unlock()
	for _, c := range ds {
		_ = c.Close()
	}
}

const (
	chieuNhan int32 = 1 // 02/01r9 · #186: vừa NHẬN dữ liệu từ đích về
	chieuGui  int32 = 2 // 02/01r9 · #186: vừa GỬI đi (hoặc mới mở)
)

// nenDongRanh quyết định có đóng kết nối cũ đang rảnh hay không (02/01r9 · #186).
func nenDongRanh(chieu int32, imLang, ranhNhan, ranhGui time.Duration) bool {
	if chieu == chieuNhan && imLang >= ranhNhan {
		return true
	}
	return imLang >= ranhGui
}

// dongRanh đóng mọi kết nối đang rảnh theo luật nenDongRanh; chép danh sách dưới khoá, đóng ngoài khoá (02/01r9 · #186).
func (n *nhomKetNoi) dongRanh(ranhNhan, ranhGui time.Duration) (daDong, conLai int) {
	now := time.Now().UnixNano()
	var canDong []net.Conn

	n.mu.Lock()
	for c := range n.conns {
		tc, ok := c.(*theoDoiConn)
		if !ok {
			continue
		}
		// Đọc chieu trước rồi mới đọc cuoi (ngược thứ tự ghi trong Read/Write) để không ghép chieu mới với cuoi cũ.
		ch := tc.chieu.Load()
		cuoi := tc.cuoi.Load()
		if nenDongRanh(ch, time.Duration(now-cuoi), ranhNhan, ranhGui) {
			canDong = append(canDong, c)
		}
	}
	n.mu.Unlock()

	for _, c := range canDong {
		_ = c.Close()
	}

	n.mu.Lock()
	conLai = len(n.conns)
	n.mu.Unlock()
	return len(canDong), conLai
}

type theoDoiConn struct {
	net.Conn
	nhom  *nhomKetNoi
	once  sync.Once
	cuoi  atomic.Int64 // 02/01r9 · #186: UnixNano lần cuối có dữ liệu
	chieu atomic.Int32 // 02/01r9 · #186: 1 = vừa nhận từ đích về, 2 = vừa gửi đi
}

func theoDoiConnMoi(conn net.Conn, nhom *nhomKetNoi) *theoDoiConn {
	tc := &theoDoiConn{
		Conn: conn,
		nhom: nhom,
	}
	tc.cuoi.Store(time.Now().UnixNano())
	tc.chieu.Store(chieuGui)
	return tc
}

func (c *theoDoiConn) Read(p []byte) (int, error) {
	n, err := c.Conn.Read(p)
	if n > 0 {
		c.cuoi.Store(time.Now().UnixNano())
		c.chieu.Store(chieuNhan)
	}
	return n, err
}

func (c *theoDoiConn) Write(p []byte) (int, error) {
	n, err := c.Conn.Write(p)
	if n > 0 {
		c.cuoi.Store(time.Now().UnixNano())
		c.chieu.Store(chieuGui)
	}
	return n, err
}

func (c *theoDoiConn) Close() error {
	c.once.Do(func() {
		if c.nhom != nil {
			c.nhom.xoa(c)
		}
	})
	return c.Conn.Close()
}

func (c *theoDoiConn) CloseWrite() error {
	if cw, ok := c.Conn.(interface{ CloseWrite() error }); ok {
		return cw.CloseWrite()
	}
	return nil
}

// May giữ trạng thái của 1 máy khách.
type May struct {
	ten  string
	opMu sync.Mutex // khoá thao tác tuần tự trên từng máy (Dat/Cai/Doi/Bo)

	mu         sync.Mutex
	mk         string
	cc         string
	ccThat     string // 02/01r7 · #180: nước thật gần nhất đã dùng (giữ để báo CC khi mất đường và tránh lặp nước với XA)
	xoay       string
	phut       int
	trang      string
	loi        string
	duong      *Duong
	nhom       *nhomKetNoi
	nhomThang  *nhomKetNoi // 02/01r9 · #186: các kết nối đi mạng thường mở trong lúc VPN rớt
	dungXem    chan struct{}
	tu         time.Time
	matTu      time.Time
	ke         int64
	dem        int
	ipCu       []string
	lanDoiCuoi time.Time
	daBo       bool

	opCancel  context.CancelFunc // huỷ lượt nối / đổi đang chạy
	noiLaiHuy context.CancelFunc // huỷ vòng tự nối lại đang chạy
	henXoay   *time.Timer
	coDuong   chan struct{}
}

func (m *May) baoCoDuongLocked() {
	if m.coDuong != nil {
		close(m.coDuong)
		m.coDuong = make(chan struct{})
	}
}

func (m *May) nhoIPLocked(ip string) {
	if ip == "" {
		return
	}
	for i, x := range m.ipCu {
		if x == ip {
			m.ipCu = append(m.ipCu[:i], m.ipCu[i+1:]...)
			break
		}
	}
	m.ipCu = append(m.ipCu, ip)
	if len(m.ipCu) > 10 {
		m.ipCu = m.ipCu[len(m.ipCu)-10:]
	}
}

func (m *May) ttLocked() TTMay {
	t := TTMay{
		Ten:   m.ten,
		On:    !m.daBo,
		CC:    m.cc,
		Trang: m.trang,
		Loi:   m.loi,
		Xoay:  m.xoay,
		Phut:  m.phut,
		Ke:    m.ke,
		Dem:   m.dem,
	}
	var dtt TTLoiRa
	if m.duong != nil {
		dtt = m.duong.TT()
		t.IP = dtt.IP
		t.Loai = dtt.Loai
		t.Ms = dtt.Ms
		t.Mbps = dtt.Mbps
	}
	// 02/01r7 · #180: lựa chọn đặc biệt thì Chon = m.cc, CC = nước thật của đường đang dùng (hoặc nước gần nhất đã dùng).
	if laChonDacBiet(m.cc) {
		t.Chon = m.cc
		if m.duong != nil && dtt.CC != "" {
			t.CC = dtt.CC
		} else {
			t.CC = m.ccThat
		}
	}
	if !m.tu.IsZero() {
		t.Tu = m.tu.Unix()
	}
	return t
}

func (m *May) tt() TTMay {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.ttLocked()
}

// QuanLy quản lý toàn bộ máy khách.
type QuanLy struct {
	nguon Nguon
	be    *Be
	dir   string
	log   func(string, ...any)

	// Các mốc thời gian có thể thu nhỏ khi chạy test.
	choNoiLai     time.Duration
	thoiGianGiuCu time.Duration
	ranhNhan      time.Duration // 02/01r9 · #186: im sau khi nhận từ đích về → đóng
	ranhGui       time.Duration // 02/01r9 · #186: im sau khi gửi / mới mở → đóng
	nhipXa        time.Duration // 02/01r9 · #186: nhịp quét đóng kết nối rảnh
	donViPhut     time.Duration
	gianPhien     time.Duration
	gianKhoiPhuc  time.Duration
	buocThuLai    []time.Duration

	mu     sync.RWMutex
	mays   map[string]*May
	daDong atomic.Bool

	luuMu  sync.Mutex
	ctx    context.Context
	cancel context.CancelFunc
}

func quanLyMoi(ng Nguon, be *Be, dir string, logFn func(string, ...any)) *QuanLy {
	if logFn == nil {
		logFn = func(string, ...any) {}
	}
	ctx, cancel := context.WithCancel(context.Background())
	return &QuanLy{
		nguon:         ng,
		be:            be,
		dir:           dir,
		log:           logFn,
		choNoiLai:     6 * time.Second,
		thoiGianGiuCu: 30 * time.Second,
		ranhNhan:      1 * time.Second,
		ranhGui:       3 * time.Second,
		nhipXa:        200 * time.Millisecond,
		donViPhut:     time.Minute,
		gianPhien:     20 * time.Second,
		gianKhoiPhuc:  300 * time.Millisecond,
		buocThuLai: []time.Duration{
			0,
			3 * time.Second,
			6 * time.Second,
			12 * time.Second,
			30 * time.Second,
			60 * time.Second,
		},
		mays:   make(map[string]*May),
		ctx:    ctx,
		cancel: cancel,
	}
}

func kiemXoay(xoay string, phut int) (string, int, error) {
	if xoay == "" {
		xoay = "giu"
	}
	switch xoay {
	case "giu", "phien":
		return xoay, phut, nil
	case "phut":
		if phut < 5 || phut > 240 {
			return "", 0, loiMa("sai_yc", "Thời gian xoay phải từ 5 đến 240 phút.")
		}
		return xoay, phut, nil
	default:
		return "", 0, loiMa("sai_yc", "Chế độ xoay không hợp lệ.")
	}
}

func kiemCC(cc string) (string, error) {
	cc = strings.ToUpper(strings.TrimSpace(cc))
	if len(cc) != 2 {
		return "", loiMa("nuoc_la", "Mã nước không hợp lệ.")
	}
	for i := 0; i < 2; i++ {
		if cc[i] < 'A' || cc[i] > 'Z' {
			return "", loiMa("nuoc_la", "Mã nước không hợp lệ.")
		}
	}
	return cc, nil
}

// Dat đặt nước và cài đặt cho 1 máy khách (nối mới xong mới bỏ cũ).
func (q *QuanLy) Dat(ctx context.Context, req DatReq) (TTMay, error) {
	ten := strings.TrimSpace(req.May)
	if ten == "" {
		return TTMay{}, loiMa("sai_yc", "Thiếu tên máy.")
	}
	if len(req.MK) < 8 || len(req.MK) > 64 {
		return TTMay{}, loiMa("sai_mk", "Mật khẩu phải từ 8 đến 64 ký tự.")
	}
	cc, err := kiemCC(req.CC)
	if err != nil {
		return TTMay{}, err
	}
	xoay, phut, err := kiemXoay(req.Xoay, req.Phut)
	if err != nil {
		return TTMay{}, err
	}

	if _, hasDeadline := ctx.Deadline(); !hasDeadline {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, 45*time.Second)
		defer cancel()
	}

	// Lấy hoặc tạo mục máy dưới khoá nhẹ.
	q.mu.Lock()
	if q.daDong.Load() {
		q.mu.Unlock()
		return TTMay{}, loiMa("mang", "Hệ thống đang tắt.")
	}
	m, tonTai := q.mays[ten]
	moiTao := false
	if !tonTai {
		m = &May{
			ten:     ten,
			mk:      req.MK,
			cc:      cc,
			xoay:    xoay,
			phut:    phut,
			trang:   "noi",
			matTu:   time.Now(),
			coDuong: make(chan struct{}),
		}
		q.mays[ten] = m
		moiTao = true
	}
	q.mu.Unlock()

	m.opMu.Lock()
	defer m.opMu.Unlock()

	// Kiểm tra lại xem máy có vừa bị Bo trong lúc chờ opMu không.
	m.mu.Lock()
	if m.daBo {
		m.mu.Unlock()
		// Máy cũ đã bị Bo; tạo lại như máy mới.
		q.mu.Lock()
		if q.daDong.Load() {
			q.mu.Unlock()
			return TTMay{}, loiMa("mang", "Hệ thống đang tắt.")
		}
		mMoi := &May{
			ten:     ten,
			mk:      req.MK,
			cc:      cc,
			xoay:    xoay,
			phut:    phut,
			trang:   "noi",
			matTu:   time.Now(),
			coDuong: make(chan struct{}),
		}
		q.mays[ten] = mMoi
		q.mu.Unlock()
		return q.datTrenMay(ctx, mMoi, req.MK, cc, xoay, phut, true)
	}
	m.mu.Unlock()

	return q.datTrenMay(ctx, m, req.MK, cc, xoay, phut, moiTao)
}

func (q *QuanLy) datTrenMay(ctx context.Context, m *May, mk, cc, xoay string, phut int, moiTao bool) (TTMay, error) {
	m.mu.Lock()
	if !moiTao && m.cc == cc && (m.duong != nil || m.noiLaiHuy != nil) {
		// Gọi lại cùng nước đang dùng → giữ đường đang có, chỉ cập nhật cài đặt.
		m.mk = mk
		m.xoay = xoay
		m.phut = phut
		q.henXoayLocked(m)
		tt := m.ttLocked()
		m.mu.Unlock()
		q.luu()
		return tt, nil
	}
	opCtx, opCancel := context.WithCancel(ctx)
	m.opCancel = opCancel
	m.mu.Unlock()

	defer func() {
		opCancel()
		m.mu.Lock()
		m.opCancel = nil
		m.mu.Unlock()
	}()

	dMoi, err := q.be.Lay(opCtx, cc, nil)
	if err != nil {
		if moiTao {
			q.xoaMayNeuTrung(m)
		}
		return TTMay{}, chuanHoaLoi(err)
	}

	m.mu.Lock()
	if m.daBo || q.daDong.Load() {
		m.mu.Unlock()
		q.be.Tra(dMoi)
		return TTMay{}, loiMa("mang", "Đã huỷ yêu cầu.")
	}
	// Dừng vòng nối lại cũ nếu có.
	if m.noiLaiHuy != nil {
		m.noiLaiHuy()
		m.noiLaiHuy = nil
	}
	dCu, nhomCu := q.thayDuongLocked(m, dMoi)
	dtt := dMoi.TT()
	m.mk = mk
	m.cc = cc
	m.xoay = xoay
	m.phut = phut
	m.trang = "dang"
	m.loi = ""
	m.tu = time.Now()
	m.lanDoiCuoi = m.tu
	m.dem++
	m.nhoIPLocked(dtt.IP)
	q.henXoayLocked(m)
	tt := m.ttLocked()
	m.mu.Unlock()

	if dCu != nil {
		go q.xaDuongCu(dCu, nhomCu)
	}
	q.luu()
	nuocLog := dtt.CC
	if nuocLog == "" {
		nuocLog = cc
	}
	q.log("máy %s đặt nước %s (%s)", m.ten, nuocLog, dtt.Loai)
	return tt, nil
}

// Cai đổi cài đặt tự đổi IP (xoay / phút) mà không đổi IP.
func (q *QuanLy) Cai(req CaiReq) (TTMay, error) {
	ten := strings.TrimSpace(req.May)
	if ten == "" {
		return TTMay{}, loiMa("sai_yc", "Thiếu tên máy.")
	}
	xoay, phut, err := kiemXoay(req.Xoay, req.Phut)
	if err != nil {
		return TTMay{}, err
	}
	m := q.layMay(ten)
	if m == nil {
		return TTMay{}, loiMa("khong_may", "Máy chưa bật đổi IP.")
	}
	m.opMu.Lock()
	defer m.opMu.Unlock()

	m.mu.Lock()
	if m.daBo {
		m.mu.Unlock()
		return TTMay{}, loiMa("khong_may", "Máy chưa bật đổi IP.")
	}
	m.xoay = xoay
	m.phut = phut
	q.henXoayLocked(m)
	tt := m.ttLocked()
	m.mu.Unlock()

	q.luu()
	return tt, nil
}

// Doi đổi sang IP khác cùng nước (khác 10 IP gần nhất). Hết IP mới → giữ IP cũ + het_ip_moi.
func (q *QuanLy) Doi(ctx context.Context, ten string) (TTMay, error) {
	ten = strings.TrimSpace(ten)
	m := q.layMay(ten)
	if m == nil {
		return TTMay{}, loiMa("khong_may", "Máy chưa bật đổi IP.")
	}
	if _, hasDeadline := ctx.Deadline(); !hasDeadline {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, 45*time.Second)
		defer cancel()
	}

	m.opMu.Lock()
	defer m.opMu.Unlock()

	return q.doiTrenMay(ctx, m)
}

func (q *QuanLy) doiTrenMay(ctx context.Context, m *May) (TTMay, error) {
	m.mu.Lock()
	if m.daBo {
		m.mu.Unlock()
		return TTMay{}, loiMa("khong_may", "Máy chưa bật đổi IP.")
	}
	cc := m.cc
	tranh := make(map[string]bool, len(m.ipCu)+1)
	for _, ip := range m.ipCu {
		tranh[ip] = true
	}
	// 02/01r7 · #180: với XA, truyền nước hiện tại qua khoaBoNuoc để đổi IP sang nước khác.
	boNuoc := ""
	if m.duong != nil {
		dttCu := m.duong.TT()
		if dttCu.IP != "" {
			tranh[dttCu.IP] = true
		}
		if cc == ccNgauNhien && dttCu.CC != "" {
			boNuoc = dttCu.CC
		}
	} else if cc == ccNgauNhien && m.ccThat != "" {
		boNuoc = m.ccThat
	}
	opCtx, opCancel := context.WithCancel(ctx)
	m.opCancel = opCancel
	m.mu.Unlock()

	defer func() {
		opCancel()
		m.mu.Lock()
		m.opCancel = nil
		m.mu.Unlock()
	}()

	layCtx := opCtx
	if boNuoc != "" {
		layCtx = voiBoNuoc(opCtx, boNuoc)
	}
	dMoi, err := q.be.Lay(layCtx, cc, tranh)
	if err != nil {
		return TTMay{}, chuanHoaLoi(err)
	}

	m.mu.Lock()
	if m.daBo || q.daDong.Load() {
		m.mu.Unlock()
		q.be.Tra(dMoi)
		return TTMay{}, loiMa("mang", "Đã huỷ yêu cầu.")
	}
	if m.noiLaiHuy != nil {
		m.noiLaiHuy()
		m.noiLaiHuy = nil
	}
	dCu, nhomCu := q.thayDuongLocked(m, dMoi)
	dtt := dMoi.TT()
	m.trang = "dang"
	m.loi = ""
	m.tu = time.Now()
	m.lanDoiCuoi = m.tu
	m.dem++
	m.nhoIPLocked(dtt.IP)
	q.henXoayLocked(m)
	tt := m.ttLocked()
	m.mu.Unlock()

	if dCu != nil {
		go q.xaDuongCu(dCu, nhomCu)
	}
	q.luu()
	nuocLog := dtt.CC
	if nuocLog == "" {
		nuocLog = cc
	}
	q.log("máy %s đổi IP mới ở nước %s", m.ten, nuocLog)
	return tt, nil
}

// Mo báo khách vừa mở máy: nếu đặt xoay "phien" và lần đổi trước cách >= 20 giây thì đổi ngầm.
func (q *QuanLy) Mo(ten string) (bool, error) {
	ten = strings.TrimSpace(ten)
	m := q.layMay(ten)
	if m == nil {
		return false, loiMa("khong_may", "Máy chưa bật đổi IP.")
	}
	m.mu.Lock()
	if m.daBo || m.xoay != "phien" {
		m.mu.Unlock()
		return false, nil
	}
	if !m.lanDoiCuoi.IsZero() && time.Since(m.lanDoiCuoi) < q.gianPhien {
		m.mu.Unlock()
		return false, nil
	}
	m.lanDoiCuoi = time.Now()
	m.mu.Unlock()

	go func(may *May) {
		ctx, cancel := context.WithTimeout(q.ctx, 45*time.Second)
		defer cancel()
		_, _ = q.Doi(ctx, may.ten)
	}(m)
	return true, nil
}

// Bo tắt VPN của máy và quên luôn; nếu máy đang nối thì huỷ lượt nối ngay.
func (q *QuanLy) Bo(ten string) error {
	ten = strings.TrimSpace(ten)
	if ten == "" {
		return loiMa("sai_yc", "Thiếu tên máy.")
	}
	m := q.layMay(ten)
	if m == nil {
		return nil
	}

	// Huỷ ngay lượt nối / tự nối lại trước khi chờ opMu.
	m.mu.Lock()
	m.daBo = true
	if m.opCancel != nil {
		m.opCancel()
	}
	if m.noiLaiHuy != nil {
		m.noiLaiHuy()
		m.noiLaiHuy = nil
	}
	if m.henXoay != nil {
		m.henXoay.Stop()
		m.henXoay = nil
	}
	m.baoCoDuongLocked()
	m.mu.Unlock()

	m.opMu.Lock()
	m.mu.Lock()
	dCu := m.duong
	nhomCu := m.nhom
	nhomThangCu := m.nhomThang // 02/01r9 · #186
	if m.dungXem != nil {
		close(m.dungXem)
		m.dungXem = nil
	}
	m.duong = nil
	m.nhom = nil
	m.nhomThang = nil
	m.mu.Unlock()
	m.opMu.Unlock()

	q.xoaMayNeuTrung(m)
	if nhomCu != nil {
		nhomCu.dongHet()
	}
	if nhomThangCu != nil {
		nhomThangCu.dongHet()
	}
	if dCu != nil {
		q.be.Tra(dCu)
	}
	q.luu()
	q.log("máy %s đã tắt đổi IP", ten)
	return nil
}

// TTMay trả trạng thái 1 máy; chưa có → on=false, trang="tat".
func (q *QuanLy) TTMay(ten string) TTMay {
	m := q.layMay(strings.TrimSpace(ten))
	if m == nil {
		return TTMay{On: false, Trang: "tat"}
	}
	return m.tt()
}

// DS trả danh sách trạng thái mọi máy đang bật.
func (q *QuanLy) DS() []TTMay {
	q.mu.RLock()
	mays := make([]*May, 0, len(q.mays))
	for _, m := range q.mays {
		mays = append(mays, m)
	}
	q.mu.RUnlock()

	out := make([]TTMay, 0, len(mays))
	for _, m := range mays {
		t := m.tt()
		if t.On {
			out = append(out, t)
		}
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Ten < out[j].Ten })
	return out
}

// SoMay trả số máy đang bật.
func (q *QuanLy) SoMay() int {
	q.mu.RLock()
	defer q.mu.RUnlock()
	return len(q.mays)
}

// XacThuc kiểm tra tên máy và mật khẩu SOCKS5 theo hằng thời gian.
func (q *QuanLy) XacThuc(ten, mk string) bool {
	m := q.layMay(ten)
	if m == nil {
		return false
	}
	m.mu.Lock()
	if m.daBo {
		m.mu.Unlock()
		return false
	}
	dung := m.mk
	m.mu.Unlock()
	if len(dung) == 0 {
		return false
	}
	return subtle.ConstantTimeCompare([]byte(mk), []byte(dung)) == 1
}

// Noi mở kết nối TCP cho máy khách qua đường ra của nó. VPN rớt: chờ nối lại tối đa 6 giây rồi LUÔN đi mạng thường,
// không bao giờ cắt mạng của máy (02/01r7 · #181: khách từng lo mất điều khiển).
func (q *QuanLy) Noi(ctx context.Context, ten, host string, port uint16) (net.Conn, error) {
	if port == 25 {
		return nil, errCam
	}
	if a, err := netip.ParseAddr(host); err == nil {
		if diaChiCam(a) {
			return nil, errCam
		}
	}

	m := q.layMay(ten)
	if m == nil {
		return nil, errKhongDuong
	}

	for lan := 0; lan < 2; lan++ {
		d, nhom := q.layDuongHoacCho(ctx, m)
		if d == nil {
			return q.noiThangTheoDoi(ctx, m, host, port)
		}

		conn, err := d.Dial(ctx, host, port)
		if err == nil {
			if err := kiemRemoteAddr(conn.RemoteAddr()); err != nil {
				_ = conn.Close()
				return nil, err
			}
			tc := theoDoiConnMoi(conn, nhom)
			if nhom != nil && !nhom.them(tc) {
				// 02/01r9 · #186: nhóm cũ đã bắt đầu xả đúng lúc Dial xong → xả riêng theo luật rảnh.
				nhomRieng := nhomMoi()
				tc.nhom = nhomRieng
				nhomRieng.them(tc)
				go q.xaNhom(nhomRieng)
			}
			return tc, nil
		}

		// Nếu lỗi do đường vừa chết và ctx còn hạn → dọn đường chết rồi thử lại ĐÚNG 1 lần.
		if ctx.Err() == nil && (d.daChet() || errors.Is(err, errKhongDuong)) {
			q.xuLyDuongChet(m, d)
			if lan == 0 {
				continue
			}
			return q.noiThangTheoDoi(ctx, m, host, port) // cả đường thử lại cũng vừa chết → mạng thường, không để máy mất mạng
		}
		return nil, err
	}
	return nil, errKhongDuong
}

// noiThangTheoDoi mở kết nối mạng thường và ghi vào m.nhomThang để đóng êm khi VPN nối lại (02/01r9 · #186).
func (q *QuanLy) noiThangTheoDoi(ctx context.Context, m *May, host string, port uint16) (net.Conn, error) {
	conn, err := noiThang(ctx, host, port)
	if err != nil {
		return nil, err
	}

	m.mu.Lock()
	if m.daBo || q.daDong.Load() {
		m.mu.Unlock()
		_ = conn.Close()
		return nil, errKhongDuong
	}
	if m.duong != nil && !m.duong.daChet() {
		// Chạy đua: đường mới vừa được gắn đúng lúc kết nối đi thẳng mở xong → ghi vào nhóm riêng và xả ngay.
		m.mu.Unlock()
		nhom := nhomMoi()
		tc := theoDoiConnMoi(conn, nhom)
		nhom.them(tc)
		go q.xaNhom(nhom)
		return tc, nil
	}
	if m.nhomThang == nil {
		m.nhomThang = nhomMoi()
	}
	nhom := m.nhomThang
	tc := theoDoiConnMoi(conn, nhom)
	nhom.them(tc)
	m.mu.Unlock()
	return tc, nil
}

// NoiUDP mở kết nối UDP cho máy khách qua đường ra của nó.
func (q *QuanLy) NoiUDP(ten string, ap netip.AddrPort) (net.Conn, error) {
	if ap.Port() == 25 || diaChiCam(ap.Addr()) {
		return nil, errCam
	}
	m := q.layMay(ten)
	if m == nil {
		return nil, errKhongDuong
	}
	m.mu.Lock()
	d := m.duong
	nhom := m.nhom
	m.mu.Unlock()
	if d == nil {
		return nil, errKhongDuong
	}
	conn, err := d.DialUDP(ap)
	if err != nil {
		return nil, err
	}
	tc := theoDoiConnMoi(conn, nhom)
	if nhom != nil && !nhom.them(tc) {
		nhomRieng := nhomMoi()
		tc.nhom = nhomRieng
		nhomRieng.them(tc)
		go q.xaNhom(nhomRieng)
	}
	return tc, nil
}

// layDuongHoacCho trả đường đang dùng; đang rớt thì chờ nối lại (tối đa choNoiLai tính từ lúc mất đường).
// Trả nil = hết chờ → bên gọi cho đi mạng thường.
func (q *QuanLy) layDuongHoacCho(ctx context.Context, m *May) (*Duong, *nhomKetNoi) {
	m.mu.Lock()
	if m.daBo {
		m.mu.Unlock()
		return nil, nil
	}
	if m.duong != nil && !m.duong.daChet() {
		d, nhom := m.duong, m.nhom
		m.mu.Unlock()
		return d, nhom
	}
	ch := m.coDuong
	trang := m.trang
	matTu := m.matTu
	m.mu.Unlock()

	if trang == "loi" {
		return nil, nil
	}
	cho := q.choNoiLai
	if !matTu.IsZero() {
		if cho -= time.Since(matTu); cho <= 0 {
			return nil, nil
		}
	}

	hetGio := time.NewTimer(cho)
	defer hetGio.Stop()

	for {
		select {
		case <-ch:
			m.mu.Lock()
			if m.daBo {
				m.mu.Unlock()
				return nil, nil
			}
			if m.duong != nil && !m.duong.daChet() {
				d, nhom := m.duong, m.nhom
				m.mu.Unlock()
				return d, nhom
			}
			if m.trang == "loi" {
				m.mu.Unlock()
				return nil, nil
			}
			ch = m.coDuong
			m.mu.Unlock()
		case <-hetGio.C:
			m.mu.Lock()
			d, nhom := m.duong, m.nhom
			if d != nil && d.daChet() {
				d = nil
				nhom = nil
			}
			m.mu.Unlock()
			return d, nhom
		case <-ctx.Done():
			return nil, nil
		}
	}
}

func noiThang(ctx context.Context, host string, port uint16) (net.Conn, error) {
	if port == 25 {
		return nil, errCam
	}
	if a, err := netip.ParseAddr(host); err == nil {
		if diaChiCam(a) {
			return nil, errCam
		}
		addr := net.JoinHostPort(a.Unmap().String(), strconv.Itoa(int(port)))
		return goiNgoai(ctx, "tcp", addr)
	}
	as, err := net.DefaultResolver.LookupNetIP(ctx, "ip", host)
	if err != nil || len(as) == 0 {
		if err == nil {
			err = errors.New("không tìm thấy địa chỉ")
		}
		return nil, fmt.Errorf("%w: %v", errDich, err)
	}
	var chon netip.Addr
	for _, a := range as {
		u := a.Unmap()
		if diaChiCam(u) {
			return nil, errCam
		}
		if !chon.IsValid() || (chon.Is6() && u.Is4()) {
			chon = u
		}
	}
	if !chon.IsValid() {
		return nil, errCam
	}
	addr := net.JoinHostPort(chon.String(), strconv.Itoa(int(port)))
	conn, err := goiNgoai(ctx, "tcp", addr)
	if err != nil {
		return nil, fmt.Errorf("%w: %v", errDich, err)
	}
	if err := kiemRemoteAddr(conn.RemoteAddr()); err != nil {
		_ = conn.Close()
		return nil, err
	}
	return conn, nil
}

func (q *QuanLy) thayDuongLocked(m *May, dMoi *Duong) (*Duong, *nhomKetNoi) {
	dCu := m.duong
	nhomCu := m.nhom
	var nhomThangCu *nhomKetNoi
	if m.dungXem != nil {
		close(m.dungXem)
	}
	dungXem := make(chan struct{})
	m.dungXem = dungXem
	m.duong = dMoi
	if dMoi != nil {
		if ccThat := strings.ToUpper(strings.TrimSpace(dMoi.TT().CC)); ccThat != "" {
			m.ccThat = ccThat
		}
		// 02/01r9 · #186: đường VPN đã lên → lấy nhomThang ra để xả nền, không khoá lại m.mu.
		nhomThangCu = m.nhomThang
		m.nhomThang = nil
	}
	m.nhom = nhomMoi()
	m.matTu = time.Time{}
	m.baoCoDuongLocked()

	// Theo dõi nếu đường mới chết bất ngờ.
	go q.theoDoiChet(m, dMoi, dungXem)
	if nhomThangCu != nil {
		go q.xaNhom(nhomThangCu)
	}
	return dCu, nhomCu
}

// xaNhom xả dần các kết nối trong nhom: quét đóng ngay kết nối rảnh theo nhịp nhipXa,
// vẫn cho kết nối đang tải dở chạy tiếp tới tối đa thoiGianGiuCu (02/01r9 · #186).
func (q *QuanLy) xaNhom(nhom *nhomKetNoi) {
	if nhom == nil {
		return
	}
	if q.ctx.Err() != nil {
		nhom.dongHet()
		return
	}
	if nhom.batDauXa() == 0 {
		return
	}
	// Lượt dongRanh đầu tiên chạy NGAY, không chờ nhịp đầu.
	_, conLai := nhom.dongRanh(q.ranhNhan, q.ranhGui)
	if conLai == 0 {
		return
	}

	nhip := q.nhipXa
	if nhip <= 0 {
		nhip = 200 * time.Millisecond
	}
	han := time.NewTimer(q.thoiGianGiuCu)
	defer han.Stop()
	tk := time.NewTicker(nhip)
	defer tk.Stop()

	for {
		select {
		case <-nhom.het:
			return
		case <-q.ctx.Done():
			nhom.dongHet()
			return
		case <-han.C:
			nhom.dongHet()
			return
		case <-tk.C:
			_, conLai = nhom.dongRanh(q.ranhNhan, q.ranhGui)
			if conLai == 0 {
				return
			}
		}
	}
}

func (q *QuanLy) xaDuongCu(dCu *Duong, nhomCu *nhomKetNoi) {
	q.xaNhom(nhomCu)
	q.be.Tra(dCu)
}

func (q *QuanLy) theoDoiChet(m *May, d *Duong, dungXem chan struct{}) {
	select {
	case <-dungXem:
		return
	case <-q.ctx.Done():
		return
	case <-d.Done():
	}
	q.xuLyDuongChet(m, d)
}

func (q *QuanLy) xuLyDuongChet(m *May, d *Duong) {
	m.mu.Lock()
	if m.daBo || m.duong != d {
		m.mu.Unlock()
		return
	}
	nhomCu := m.nhom
	if m.dungXem != nil {
		close(m.dungXem)
		m.dungXem = nil
	}
	m.duong = nil
	m.nhom = nil
	m.matTu = time.Now()
	m.trang = "noi"
	m.loi = "Đang nối lại đường ra..."
	if m.noiLaiHuy != nil {
		m.noiLaiHuy()
	}
	nlCtx, nlCancel := context.WithCancel(q.ctx)
	m.noiLaiHuy = nlCancel
	m.mu.Unlock()

	if nhomCu != nil {
		nhomCu.dongHet()
	}
	q.be.Tra(d)
	q.log("máy %s mất đường ra, bắt đầu tự nối lại", m.ten)

	go q.vongNoiLai(nlCtx, m)
}

func (q *QuanLy) vongNoiLai(ctx context.Context, m *May) {
	lanHong := 0
	for {
		var cho time.Duration
		if lanHong < len(q.buocThuLai) {
			cho = q.buocThuLai[lanHong]
		} else if len(q.buocThuLai) > 0 {
			cho = q.buocThuLai[len(q.buocThuLai)-1]
		}
		if cho > 0 {
			t := time.NewTimer(cho)
			select {
			case <-ctx.Done():
				t.Stop()
				return
			case <-t.C:
			}
		} else if ctx.Err() != nil {
			return
		}

		m.mu.Lock()
		if m.daBo || m.duong != nil {
			m.mu.Unlock()
			return
		}
		cc := m.cc
		m.mu.Unlock()

		layCtx, layCancel := context.WithTimeout(ctx, 30*time.Second)
		dMoi, err := q.be.Lay(layCtx, cc, nil)
		layCancel()
		if err != nil {
			if ctx.Err() != nil {
				return
			}
			lanHong++
			m.mu.Lock()
			if !m.daBo && m.duong == nil {
				if lanHong >= 2 {
					m.trang = "loi"
					m.loi = "Chưa nối lại được, đang tự thử lại."
					m.baoCoDuongLocked()
				} else {
					m.trang = "noi"
					m.loi = "Đang nối lại đường ra..."
				}
			}
			m.mu.Unlock()
			continue
		}

		m.mu.Lock()
		if m.daBo || q.daDong.Load() || m.duong != nil {
			m.mu.Unlock()
			q.be.Tra(dMoi)
			return
		}
		q.thayDuongLocked(m, dMoi)
		dtt := dMoi.TT()
		m.noiLaiHuy = nil
		m.trang = "dang"
		m.loi = ""
		m.tu = time.Now()
		m.nhoIPLocked(dtt.IP)
		q.henXoayLocked(m)
		m.mu.Unlock()

		q.luu()
		nuocLog := dtt.CC
		if nuocLog == "" {
			nuocLog = cc
		}
		q.log("máy %s đã nối lại thành công (%s)", m.ten, nuocLog)
		return
	}
}

func (q *QuanLy) henXoayLocked(m *May) {
	if m.henXoay != nil {
		m.henXoay.Stop()
		m.henXoay = nil
	}
	if m.daBo || m.xoay != "phut" || m.phut <= 0 {
		m.ke = 0
		return
	}
	dur := time.Duration(m.phut) * q.donViPhut
	m.ke = time.Now().Add(dur).Unix()
	m.henXoay = time.AfterFunc(dur, func() {
		q.xoayTheoPhut(m)
	})
}

func (q *QuanLy) xoayTheoPhut(m *May) {
	if q.ctx.Err() != nil {
		return
	}
	m.mu.Lock()
	if m.daBo || m.xoay != "phut" {
		m.mu.Unlock()
		return
	}
	m.mu.Unlock()

	ctx, cancel := context.WithTimeout(q.ctx, 45*time.Second)
	_, err := q.Doi(ctx, m.ten)
	cancel()

	if err != nil {
		// Xoay ngầm lỗi → hẹn lại sau 1 phút, không báo lỗi khách.
		m.mu.Lock()
		if !m.daBo && m.xoay == "phut" && q.ctx.Err() == nil {
			if m.henXoay != nil {
				m.henXoay.Stop()
			}
			dur := q.donViPhut
			m.ke = time.Now().Add(dur).Unix()
			m.henXoay = time.AfterFunc(dur, func() {
				q.xoayTheoPhut(m)
			})
		}
		m.mu.Unlock()
	}
}

func (q *QuanLy) layMay(ten string) *May {
	q.mu.RLock()
	defer q.mu.RUnlock()
	return q.mays[ten]
}

func (q *QuanLy) xoaMayNeuTrung(m *May) {
	q.mu.Lock()
	if q.mays[m.ten] == m {
		delete(q.mays, m.ten)
	}
	q.mu.Unlock()
}

// luu ghi danh sách máy ra <dir>/may.json theo kiểu file tạm + đổi tên (0600).
func (q *QuanLy) luu() {
	if q.dir == "" {
		return
	}
	q.luuMu.Lock()
	defer q.luuMu.Unlock()

	q.mu.RLock()
	if q.daDong.Load() {
		q.mu.RUnlock()
		return
	}
	ds := make([]mayLuu, 0, len(q.mays))
	for _, m := range q.mays {
		m.mu.Lock()
		if !m.daBo {
			ipCopy := append([]string(nil), m.ipCu...)
			ds = append(ds, mayLuu{
				Ten:  m.ten,
				MK:   m.mk,
				CC:   m.cc,
				Xoay: m.xoay,
				Phut: m.phut,
				IPCu: ipCopy,
			})
		}
		m.mu.Unlock()
	}
	q.mu.RUnlock()

	sort.Slice(ds, func(i, j int) bool { return ds[i].Ten < ds[j].Ten })

	b, err := json.MarshalIndent(ds, "", "  ")
	if err != nil {
		q.log("lỗi mã hoá may.json: %v", err)
		return
	}
	if err := os.MkdirAll(q.dir, 0700); err != nil {
		q.log("lỗi tạo thư mục lưu: %v", err)
		return
	}
	p := filepath.Join(q.dir, "may.json")
	tmp := p + ".tmp"
	if err := os.WriteFile(tmp, b, 0600); err != nil {
		q.log("lỗi ghi may.json.tmp: %v", err)
		return
	}
	if err := os.Rename(tmp, p); err != nil {
		q.log("lỗi đổi tên may.json: %v", err)
	}
}

// KhoiPhuc đọc may.json và tự nối ngầm từng máy (giãn 300 ms).
func (q *QuanLy) KhoiPhuc() error {
	if q.dir == "" {
		return nil
	}
	p := filepath.Join(q.dir, "may.json")
	b, err := os.ReadFile(p)
	if err != nil {
		if os.IsNotExist(err) {
			return nil
		}
		return err
	}
	var ds []mayLuu
	if err := json.Unmarshal(b, &ds); err != nil {
		return err
	}

	var canNoi []*May
	q.mu.Lock()
	for _, item := range ds {
		if item.Ten == "" || item.CC == "" || len(item.MK) < 8 {
			continue
		}
		if _, daCo := q.mays[item.Ten]; daCo {
			continue
		}
		xoay := item.Xoay
		if xoay == "" {
			xoay = "giu"
		}
		m := &May{
			ten:     item.Ten,
			mk:      item.MK,
			cc:      strings.ToUpper(item.CC),
			xoay:    xoay,
			phut:    item.Phut,
			trang:   "noi",
			matTu:   time.Now(),
			ipCu:    append([]string(nil), item.IPCu...),
			coDuong: make(chan struct{}),
		}
		q.mays[m.ten] = m
		canNoi = append(canNoi, m)
	}
	q.mu.Unlock()

	if len(canNoi) == 0 {
		return nil
	}

	go func() {
		for i, m := range canNoi {
			if i > 0 {
				t := time.NewTimer(q.gianKhoiPhuc)
				select {
				case <-q.ctx.Done():
					t.Stop()
					return
				case <-t.C:
				}
			}
			m.mu.Lock()
			if m.daBo || m.duong != nil {
				m.mu.Unlock()
				continue
			}
			nlCtx, nlCancel := context.WithCancel(q.ctx)
			m.noiLaiHuy = nlCancel
			m.mu.Unlock()

			go q.vongNoiLai(nlCtx, m)
		}
	}()
	return nil
}

// Close lưu may.json, dừng mọi goroutine và đóng đường ra của các máy.
func (q *QuanLy) Close() {
	q.luu()

	q.mu.Lock()
	if q.daDong.Load() {
		q.mu.Unlock()
		return
	}
	q.daDong.Store(true)
	mays := make([]*May, 0, len(q.mays))
	for _, m := range q.mays {
		mays = append(mays, m)
	}
	q.mu.Unlock()

	// Chờ lượt luu() đang chạy dở (nếu có) ghi xong trước khi trả về.
	q.luuMu.Lock()
	q.luuMu.Unlock()

	q.cancel()

	for _, m := range mays {
		m.mu.Lock()
		if m.opCancel != nil {
			m.opCancel()
		}
		if m.noiLaiHuy != nil {
			m.noiLaiHuy()
			m.noiLaiHuy = nil
		}
		if m.henXoay != nil {
			m.henXoay.Stop()
			m.henXoay = nil
		}
		if m.dungXem != nil {
			close(m.dungXem)
			m.dungXem = nil
		}
		d := m.duong
		nhom := m.nhom
		nhomThang := m.nhomThang // 02/01r9 · #186
		m.duong = nil
		m.nhom = nil
		m.nhomThang = nil
		m.baoCoDuongLocked()
		m.mu.Unlock()

		if nhom != nil {
			nhom.dongHet()
		}
		if nhomThang != nil {
			nhomThang.dongHet()
		}
		if d != nil {
			q.be.Tra(d)
		}
	}
}

func chuanHoaLoi(err error) error {
	if err == nil {
		return nil
	}
	var lm *LoiMa
	if errors.As(err, &lm) {
		return lm
	}
	if errors.Is(err, context.DeadlineExceeded) {
		return loiMa("qua_gio", "Kết nối quá thời gian chờ, vui lòng thử lại.")
	}
	if errors.Is(err, context.Canceled) {
		return loiMa("mang", "Yêu cầu đã bị huỷ.")
	}
	return loiMa("mang", "Không nối được đường ra, vui lòng thử lại.")
}

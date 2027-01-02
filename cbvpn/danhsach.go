// danhsach.go — tải, gộp, lưu, chia sẻ và làm mới danh sách máy VPN Gate.
// 02/01r5 · #173 · 02/01r7 · #180
package main

import (
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"math"
	"math/rand"
	"net"
	"net/http"
	"net/netip"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	vgGioiHanTai   = 6 << 20 // 6 MB mỗi trang
	vgHanCuDS      = 20 * time.Minute
	vgHanGiuMay    = 7 * 24 * time.Hour // 02/01r7 · #180: giữ máy tối đa 7 ngày
	vgHanBoSom     = 24 * time.Hour     // bỏ sớm nếu vắng > 24h, lỗi liên tiếp >= 4 và không nối được trong 24h
	vgLoiBoSom     = 4
	vgToiDaMay     = 6000
	vgToiDaXuat    = 3000
	vgToiDaGuong   = 30
	vgSongGuong    = 6
	vgHanTaiDu     = 12 * time.Hour
	vgHanTuongLai  = 10 * time.Minute
	vgPhatLuuToiDa = 6 * time.Hour
)

// Các biến có thể đổi trong bài kiểm (02/01r7 · #180).
var (
	vgHanTaiTrang   = 25 * time.Second
	vgHanLuotDu     = 60 * time.Second
	vgHanLuotThuong = 30 * time.Second
	vgChoHTTPS      = 4 * time.Second
	vgGianLuu       = 5 * time.Second
	vgUrlChinhS     = "https://www.vpngate.net/api/iphone/"
	vgUrlChinhH     = "http://www.vpngate.net/api/iphone/"
	vgUrlGuongList  = "https://www.vpngate.net/en/sites.aspx"
)

var (
	vgReGuong    = regexp.MustCompile(`http://(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)/`)
	vgReGuongLuu = regexp.MustCompile(`^http://(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}):(\d+)/api/iphone/$`)
)

// vgMauMacDinh là bản mẫu cấu hình OpenVPN công khai của VPN Gate (trích từ danh sách thật, đã bỏ chú thích).
// Chứng chỉ + khoá bên dưới KHÔNG phải bí mật: VPN Gate phát cùng một cặp này cho mọi người trong mọi tệp cấu hình.
// 02/01r7 · #180
const vgMauMacDinh = `dev tun
cipher AES-128-CBC
data-ciphers AES-128-CBC
auth SHA1
resolv-retry infinite
nobind
persist-key
persist-tun
client
verb 3
<ca>
-----BEGIN CERTIFICATE-----
MIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw
TzELMAkGA1UEBhMCVVMxKTAnBgNVBAoTIEludGVybmV0IFNlY3VyaXR5IFJlc2Vh
cmNoIEdyb3VwMRUwEwYDVQQDEwxJU1JHIFJvb3QgWDEwHhcNMTUwNjA0MTEwNDM4
WhcNMzUwNjA0MTEwNDM4WjBPMQswCQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJu
ZXQgU2VjdXJpdHkgUmVzZWFyY2ggR3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBY
MTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAK3oJHP0FDfzm54rVygc
h77ct984kIxuPOZXoHj3dcKi/vVqbvYATyjb3miGbESTtrFj/RQSa78f0uoxmyF+
0TM8ukj13Xnfs7j/EvEhmkvBioZxaUpmZmyPfjxwv60pIgbz5MDmgK7iS4+3mX6U
A5/TR5d8mUgjU+g4rk8Kb4Mu0UlXjIB0ttov0DiNewNwIRt18jA8+o+u3dpjq+sW
T8KOEUt+zwvo/7V3LvSye0rgTBIlDHCNAymg4VMk7BPZ7hm/ELNKjD+Jo2FR3qyH
B5T0Y3HsLuJvW5iB4YlcNHlsdu87kGJ55tukmi8mxdAQ4Q7e2RCOFvu396j3x+UC
B5iPNgiV5+I3lg02dZ77DnKxHZu8A/lJBdiB3QW0KtZB6awBdpUKD9jf1b0SHzUv
KBds0pjBqAlkd25HN7rOrFleaJ1/ctaJxQZBKT5ZPt0m9STJEadao0xAH0ahmbWn
OlFuhjuefXKnEgV4We0+UXgVCwOPjdAvBbI+e0ocS3MFEvzG6uBQE3xDk3SzynTn
jh8BCNAw1FtxNrQHusEwMFxIt4I7mKZ9YIqioymCzLq9gwQbooMDQaHWBfEbwrbw
qHyGO0aoSCqI3Haadr8faqU9GY/rOPNk3sgrDQoo//fb4hVC1CLQJ13hef4Y53CI
rU7m2Ys6xt0nUW7/vGT1M0NPAgMBAAGjQjBAMA4GA1UdDwEB/wQEAwIBBjAPBgNV
HRMBAf8EBTADAQH/MB0GA1UdDgQWBBR5tFnme7bl5AFzgAiIyBpY9umbbjANBgkq
hkiG9w0BAQsFAAOCAgEAVR9YqbyyqFDQDLHYGmkgJykIrGF1XIpu+ILlaS/V9lZL
ubhzEFnTIZd+50xx+7LSYK05qAvqFyFWhfFQDlnrzuBZ6brJFe+GnY+EgPbk6ZGQ
3BebYhtF8GaV0nxvwuo77x/Py9auJ/GpsMiu/X1+mvoiBOv/2X/qkSsisRcOj/KK
NFtY2PwByVS5uCbMiogziUwthDyC3+6WVwW6LLv3xLfHTjuCvjHIInNzktHCgKQ5
ORAzI4JMPJ+GslWYHb4phowim57iaztXOoJwTdwJx4nLCgdNbOhdjsnvzqvHu7Ur
TkXWStAmzOVyyghqpZXjFaH3pO3JLF+l+/+sKAIuvtd7u+Nxe5AW0wdeRlN8NwdC
jNPElpzVmbUq4JUagEiuTDkHzsxHpFKVK7q4+63SM1N95R1NbdWhscdCb+ZAJzVc
oyi3B43njTOQ5yOf+1CceWxG1bQVs5ZufpsMljq4Ui0/1lvh+wjChP4kqKOJ2qxq
4RgqsahDYVvTH9w7jXbyLeiNdd8XM2w9U/t7y0Ff/9yi0GE44Za4rF2LN9d11TPA
mRGunUHBcnWEvgJBQl9nJEiU0Zsnvgc/ubhPgXRR4Xq37Z0j4r7g1SgEEzwxA57d
emyPxgcYxn/eR44/KJ4EBs+lVDR3veyJm+kXQ99b21/+jh5Xos1AnX5iItreGCc=
-----END CERTIFICATE-----
</ca>
<cert>
-----BEGIN CERTIFICATE-----
MIICxjCCAa4CAQAwDQYJKoZIhvcNAQEFBQAwKTEaMBgGA1UEAxMRVlBOR2F0ZUNs
aWVudENlcnQxCzAJBgNVBAYTAkpQMB4XDTEzMDIxMTAzNDk0OVoXDTM3MDExOTAz
MTQwN1owKTEaMBgGA1UEAxMRVlBOR2F0ZUNsaWVudENlcnQxCzAJBgNVBAYTAkpQ
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA5h2lgQQYUjwoKYJbzVZA
5VcIGd5otPc/qZRMt0KItCFA0s9RwReNVa9fDRFLRBhcITOlv3FBcW3E8h1Us7RD
4W8GmJe8zapJnLsD39OSMRCzZJnczW4OCH1PZRZWKqDtjlNca9AF8a65jTmlDxCQ
CjntLIWk5OLLVkFt9/tScc1GDtci55ofhaNAYMPiH7V8+1g66pGHXAoWK6AQVH67
XCKJnGB5nlQ+HsMYPV/O49Ld91ZN/2tHkcaLLyNtywxVPRSsRh480jju0fcCsv6h
p/0yXnTB//mWutBGpdUlIbwiITbAmrsbYnjigRvnPqX1RNJUbi9Fp6C2c/HIFJGD
ywIDAQABMA0GCSqGSIb3DQEBBQUAA4IBAQChO5hgcw/4oWfoEFLu9kBa1B//kxH8
hQkChVNn8BRC7Y0URQitPl3DKEed9URBDdg2KOAz77bb6ENPiliD+a38UJHIRMqe
UBHhllOHIzvDhHFbaovALBQceeBzdkQxsKQESKmQmR832950UCovoyRB61UyAV7h
+mZhYPGRKXKSJI6s0Egg/Cri+Cwk4bjJfrb5hVse11yh4D9MHhwSfCOH+0z4hPUT
Fku7dGavURO5SVxMn/sL6En5D+oSeXkadHpDs+Airym2YHh15h0+jPSOoR6yiVp/
6zZeZkrN43kuS73KpKDFjfFPh8t4r1gOIjttkNcQqBccusnplQ7HJpsk
-----END CERTIFICATE-----
</cert>
<key>
-----BEGIN RSA PRIVATE KEY-----
MIIEpAIBAAKCAQEA5h2lgQQYUjwoKYJbzVZA5VcIGd5otPc/qZRMt0KItCFA0s9R
wReNVa9fDRFLRBhcITOlv3FBcW3E8h1Us7RD4W8GmJe8zapJnLsD39OSMRCzZJnc
zW4OCH1PZRZWKqDtjlNca9AF8a65jTmlDxCQCjntLIWk5OLLVkFt9/tScc1GDtci
55ofhaNAYMPiH7V8+1g66pGHXAoWK6AQVH67XCKJnGB5nlQ+HsMYPV/O49Ld91ZN
/2tHkcaLLyNtywxVPRSsRh480jju0fcCsv6hp/0yXnTB//mWutBGpdUlIbwiITbA
mrsbYnjigRvnPqX1RNJUbi9Fp6C2c/HIFJGDywIDAQABAoIBAERV7X5AvxA8uRiK
k8SIpsD0dX1pJOMIwakUVyvc4EfN0DhKRNb4rYoSiEGTLyzLpyBc/A28Dlkm5eOY
fjzXfYkGtYi/Ftxkg3O9vcrMQ4+6i+uGHaIL2rL+s4MrfO8v1xv6+Wky33EEGCou
QiwVGRFQXnRoQ62NBCFbUNLhmXwdj1akZzLU4p5R4zA3QhdxwEIatVLt0+7owLQ3
lP8sfXhppPOXjTqMD4QkYwzPAa8/zF7acn4kryrUP7Q6PAfd0zEVqNy9ZCZ9ffho
zXedFj486IFoc5gnTp2N6jsnVj4LCGIhlVHlYGozKKFqJcQVGsHCqq1oz2zjW6LS
oRYIHgECgYEA8zZrkCwNYSXJuODJ3m/hOLVxcxgJuwXoiErWd0E42vPanjjVMhnt
KY5l8qGMJ6FhK9LYx2qCrf/E0XtUAZ2wVq3ORTyGnsMWre9tLYs55X+ZN10Tc75z
4hacbU0hqKN1HiDmsMRY3/2NaZHoy7MKnwJJBaG48l9CCTlVwMHocIECgYEA8jby
dGjxTH+6XHWNizb5SRbZxAnyEeJeRwTMh0gGzwGPpH/sZYGzyu0SySXWCnZh3Rgq
5uLlNxtrXrljZlyi2nQdQgsq2YrWUs0+zgU+22uQsZpSAftmhVrtvet6MjVjbByY
DADciEVUdJYIXk+qnFUJyeroLIkTj7WYKZ6RjksCgYBoCFIwRDeg42oK89RFmnOr
LymNAq4+2oMhsWlVb4ejWIWeAk9nc+GXUfrXszRhS01mUnU5r5ygUvRcarV/T3U7
TnMZ+I7Y4DgWRIDd51znhxIBtYV5j/C/t85HjqOkH+8b6RTkbchaX3mau7fpUfds
Fq0nhIq42fhEO8srfYYwgQKBgQCyhi1N/8taRwpk+3/IDEzQwjbfdzUkWWSDk9Xs
H/pkuRHWfTMP3flWqEYgW/LW40peW2HDq5imdV8+AgZxe/XMbaji9Lgwf1RY005n
KxaZQz7yqHupWlLGF68DPHxkZVVSagDnV/sztWX6SFsCqFVnxIXifXGC4cW5Nm9g
va8q4QKBgQCEhLVeUfdwKvkZ94g/GFz731Z2hrdVhgMZaU/u6t0V95+YezPNCQZB
wmE9Mmlbq1emDeROivjCfoGhR3kZXW1pTKlLh6ZMUQUOpptdXva8XxfoqQwa3enA
M7muBbF0XN7VO80iJPv+PmIZdEIAkpwKfi201YB+BafCIuGxIF50Vg==
-----END RSA PRIVATE KEY-----
</key>`

var (
	vgMauMacDinhOnce sync.Once
	vgMauMacDinhConf *OvConf
)

func vgLayMauMacDinhConf() *OvConf {
	vgMauMacDinhOnce.Do(func() {
		c, err := vgDocMauConf(vgMauMacDinh)
		if err == nil {
			vgMauMacDinhConf = c
		}
	})
	return vgMauMacDinhConf
}

// vgTrichMau bỏ chú thích, dòng trống và dòng remote/proto để lấy bản mẫu chung.
// 02/01r7 · #180
func vgTrichMau(raw string) string {
	var out []string
	inBlock := ""
	for _, ln := range strings.Split(strings.ReplaceAll(raw, "\r", ""), "\n") {
		s := strings.TrimSpace(ln)
		if inBlock != "" {
			if s == "</"+inBlock+">" {
				inBlock = ""
			}
			if s != "" {
				out = append(out, s)
			}
			continue
		}
		if s == "" || s[0] == '#' || s[0] == ';' {
			continue
		}
		if s[0] == '<' && strings.HasSuffix(s, ">") && !strings.HasPrefix(s, "</") {
			inBlock = s[1 : len(s)-1]
			out = append(out, s)
			continue
		}
		f := strings.Fields(s)
		if len(f) > 0 && (f[0] == "remote" || f[0] == "proto") {
			continue
		}
		out = append(out, s)
	}
	return strings.Join(out, "\n")
}

func vgDocMauConf(mau string) (*OvConf, error) {
	if strings.TrimSpace(mau) == "" {
		return nil, errors.New("bản mẫu rỗng")
	}
	return parseOvpn("remote 1.1.1.1 443\n" + mau)
}

func vgDungConfTuMau(mau *OvConf, ip string, cong int, udp bool) *OvConf {
	if mau == nil {
		mau = vgLayMauMacDinhConf()
	}
	c := *mau
	c.Host = ip
	c.Port = cong
	if udp {
		c.Proto = "udp"
	} else {
		c.Proto = "tcp"
	}
	return &c
}

// vgMuc = 1 máy VPN Gate trong danh sách (lưu vào vpngate.json + giữ trạng thái phạt trong RAM).
type vgMuc struct {
	Ten       string  `json:"ten"`
	IP        string  `json:"ip"`
	CC        string  `json:"cc"`
	CCThat    string  `json:"cc_that,omitempty"`
	IPRa      string  `json:"ip_ra,omitempty"`
	Nuoc      string  `json:"nuoc,omitempty"`
	Diem      int64   `json:"diem,omitempty"`
	Ping      int     `json:"ping,omitempty"`
	Mbps      float64 `json:"mbps,omitempty"`
	Phien     int     `json:"phien,omitempty"`
	B64       string  `json:"b64,omitempty"`  // kiểu cũ; bản mới lưu cong + udp + mau chung
	Cong      int     `json:"cong,omitempty"` // 02/01r7 · #180: cổng VPN
	UDP       bool    `json:"udp,omitempty"`  // 02/01r7 · #180: true = udp, false = tcp
	ThayLuc   int64   `json:"thay"`
	ThanhCong int64   `json:"ok_luc,omitempty"`
	MsThat    int     `json:"ms_that,omitempty"`
	MbpsThat  float64 `json:"mbps_that,omitempty"`
	DoMbpsLuc int64   `json:"do_mbps_luc,omitempty"`
	Rbx       int     `json:"rbx,omitempty"`     // 02/01r7 · #180: 1 = đã mở được trang đăng nhập web Roblox qua máy này, -1 = không mở được
	RbxLuc    int64   `json:"rbx_luc,omitempty"` // lần thử gần nhất (Unix)
	PhatLuu   int64   `json:"phat,omitempty"`    // phatDen ghi ra tệp (Unix) để khởi động lại không gọi lại máy vừa hỏng
	LoiLuu    int     `json:"loi,omitempty"`     // loiLien ghi ra tệp
	BanLuc    int64   `json:"ban,omitempty"`     // biết nhờ máy chủ bạn chia sẻ (mốc nhận, Unix); 0 = tự thấy trong danh sách

	conf    *OvConf
	phatDen time.Time
	loiLien int
	tungLoi bool
}

func (m *vgMuc) nuocHieuLuc() string {
	if m.CCThat != "" {
		return m.CCThat
	}
	return m.CC
}

// mocMoiNhat trả về mốc mới hơn giữa ThayLuc và ThanhCong.
// 02/01r7 · #180
func (m *vgMuc) mocMoiNhat() int64 {
	if m.ThanhCong > m.ThayLuc {
		return m.ThanhCong
	}
	return m.ThayLuc
}

// conTinDuoc trả về true nếu máy không đang bị phạt VÀ thấy trong danh sách hoặc nối được trong 24 giờ qua.
// 02/01r7 · #180
func (m *vgMuc) conTinDuoc(now time.Time) bool {
	if m == nil {
		return false
	}
	if now.Before(m.phatDen) {
		return false
	}
	han := now.Add(-vgHanBoSom).Unix()
	return m.ThayLuc >= han || m.ThanhCong >= han
}

// nenBo kiểm tra máy đã hết hạn 7 ngày hoặc đủ điều kiện bỏ sớm.
// 02/01r7 · #180
func (m *vgMuc) nenBo(now time.Time) bool {
	if m == nil {
		return true
	}
	han := now.Add(-vgHanGiuMay).Unix()
	if m.mocMoiNhat() < han {
		return true
	}
	han24 := now.Add(-vgHanBoSom).Unix()
	if m.ThayLuc < han24 && m.loiLien >= vgLoiBoSom && m.ThanhCong < han24 {
		return true
	}
	return false
}

// lucHong ước lượng mốc lần gần nhất máy này bị đánh dấu hỏng từ phatDen và loiLien.
// 02/01r7 · #180
func (m *vgMuc) lucHong() int64 {
	if m == nil || m.phatDen.IsZero() {
		return 0
	}
	var dur time.Duration
	if m.loiLien <= 0 {
		dur = ngPhatAuth
	} else {
		sh := m.loiLien - 1
		if sh > 5 {
			sh = 5
		}
		dur = ngPhatLoiGoc << uint(sh)
		if dur > ngPhatLoiToiDa {
			dur = ngPhatLoiToiDa
		}
	}
	return m.phatDen.Add(-dur).Unix()
}

type vgTepLuu struct {
	CapNhat int64    `json:"t"`
	TaiDu   int64    `json:"du,omitempty"`    // 02/01r7 · #180: mốc lượt tải đầy đủ gần nhất
	Guong   []string `json:"guong,omitempty"` // 02/01r7 · #180: danh sách gương đã lưu
	Mau     string   `json:"mau,omitempty"`   // 02/01r7 · #180: bản mẫu cấu hình OpenVPN chung
	May     []*vgMuc `json:"may"`
}

type vgDanhSach struct {
	mu         sync.Mutex
	dir        string
	may        map[string]*vgMuc
	goc        []string // 02/01r7 · #180: địa chỉ các gương tìm được lần gần nhất
	guongKe    int      // 02/01r7 · #180: vị trí gương kế tiếp để đi vòng
	taiDuCuoi  time.Time
	mau        string
	mauConf    *OvConf
	capNhat    time.Time
	loiGanNhat error
	dangTai    bool
	choTai     chan struct{}
	log        func(string, ...any)
	rng        *rand.Rand

	taiCtx context.Context
	taiHuy context.CancelFunc
	daDong bool
	huyTai context.CancelFunc

	luuMu   sync.Mutex // mỗi lúc chỉ 1 lượt ghi tệp (bản cũ không đè bản mới)
	luuDong bool       // đã tắt → thôi ghi
	luuCuoi time.Time  // 02/01r7 · #180: mốc ghi tệp gần nhất
	luuBan  bool       // còn thay đổi chưa ghi
	luuHen  *time.Timer
}

// dongLuu ghi nốt lần cuối nếu còn thay đổi chưa lưu, huỷ lượt tải ngầm và cấm ghi tiếp.
// 02/01r7 · #180
func (d *vgDanhSach) dongLuu() {
	d.mu.Lock()
	d.daDong = true
	huy := d.huyTai
	d.mu.Unlock()
	if huy != nil {
		huy()
	}
	if d.taiHuy != nil {
		d.taiHuy()
	}
	d.luuMu.Lock()
	if d.luuHen != nil {
		d.luuHen.Stop()
		d.luuHen = nil
	}
	if !d.luuDong && d.luuBan {
		d.luuBan = false
		_ = d.ghiTepLocked()
		d.luuCuoi = time.Now()
	}
	d.luuDong = true
	d.luuMu.Unlock()
}

func vgDanhSachMoi(dir string, log func(string, ...any)) *vgDanhSach {
	if log == nil {
		log = func(string, ...any) {}
	}
	tCtx, tHuy := context.WithCancel(context.Background())
	ds := &vgDanhSach{
		dir:    dir,
		may:    make(map[string]*vgMuc),
		log:    log,
		rng:    rand.New(rand.NewSource(time.Now().UnixNano())),
		taiCtx: tCtx,
		taiHuy: tHuy,
	}
	ds.docTep()
	return ds
}

// Các khoá context nội bộ để truyền soGuong và tuỳ chọn lượt tải mà không đổi chữ ký Nguon.LamMoi / vgTaiNguon.
// 02/01r7 · #180
type vgCtxSoGuongKey struct{}
type vgCtxTaiOptKey struct{}

type vgTaiTuyChon struct {
	dayDu     bool
	soGuong   int
	goc       []string
	guongKe   int
	nhanGuong func(goc []string, ke int)
}

func vgVoiSoGuong(ctx context.Context, soGuong int) context.Context {
	return context.WithValue(ctx, vgCtxSoGuongKey{}, soGuong)
}

func vgLaySoGuong(ctx context.Context) int {
	if ctx != nil {
		if v, ok := ctx.Value(vgCtxSoGuongKey{}).(int); ok && v > 0 {
			return v
		}
	}
	return 2
}

func vgHttpClient(han time.Duration) *http.Client { return vgHttpClientNen(han, true) }

// vgHttpClientGuong dành cho các trang gương của VPN Gate: phần mềm gương TREO hẳn (trả 200 rồi không gửi byte nào)
// nếu được hỏi kiểu nén gzip mà thư viện http của Go tự thêm vào → phải tắt nén. 02/01r7 · #180
func vgHttpClientGuong(han time.Duration) *http.Client { return vgHttpClientNen(han, false) }

func vgHttpClientNen(han time.Duration, nen bool) *http.Client {
	return &http.Client{
		Timeout: han,
		Transport: &http.Transport{
			DisableCompression: !nen,
			DialContext: func(ctx context.Context, network, addr string) (net.Conn, error) {
				return goiNgoai(ctx, network, addr)
			},
			TLSHandshakeTimeout: 12 * time.Second,
			DisableKeepAlives:   true,
		},
	}
}

func vgTaiChuoi(ctx context.Context, cl *http.Client, u string, gioiHan int64) (string, error) {
	c, cancel := context.WithTimeout(ctx, vgHanTaiTrang)
	defer cancel()
	rq, err := http.NewRequestWithContext(c, "GET", u, nil)
	if err != nil {
		return "", err
	}
	rq.Header.Set("User-Agent", "cbvpn/"+VER)
	r, err := cl.Do(rq)
	if err != nil {
		return "", err
	}
	defer r.Body.Close()
	if r.StatusCode < 200 || r.StatusCode >= 300 {
		return "", fmt.Errorf("HTTP %d", r.StatusCode)
	}
	b, err := io.ReadAll(io.LimitReader(r.Body, gioiHan))
	if err != nil {
		return "", err
	}
	return string(b), nil
}

// vgTimGuong lọc các gương dạng http://<ipv4>:<cổng>/ từ trang sites.aspx, tối đa 30.
func vgTimGuong(html string) []string {
	matches := vgReGuong.FindAllStringSubmatch(html, -1)
	seen := make(map[string]bool)
	var out []string
	for _, m := range matches {
		if len(m) < 3 {
			continue
		}
		ip := net.ParseIP(m[1])
		if ip == nil || ip.To4() == nil {
			continue
		}
		p, err := strconv.Atoi(m[2])
		if err != nil || p < 1 || p > 65535 {
			continue
		}
		u := fmt.Sprintf("http://%s:%d/api/iphone/", ip.To4().String(), p)
		if !seen[u] {
			seen[u] = true
			out = append(out, u)
			if len(out) >= vgToiDaGuong {
				break
			}
		}
	}
	return out
}

// vgLocGuong lọc danh sách gương đọc từ tệp theo đúng dạng vgTimGuong, tối đa 30.
// 02/01r7 · #180
func vgLocGuong(ds []string) []string {
	seen := make(map[string]bool)
	var out []string
	for _, s := range ds {
		m := vgReGuongLuu.FindStringSubmatch(strings.TrimSpace(s))
		if len(m) < 3 {
			continue
		}
		ip := net.ParseIP(m[1])
		if ip == nil || ip.To4() == nil {
			continue
		}
		p, err := strconv.Atoi(m[2])
		if err != nil || p < 1 || p > 65535 {
			continue
		}
		u := fmt.Sprintf("http://%s:%d/api/iphone/", ip.To4().String(), p)
		if !seen[u] {
			seen[u] = true
			out = append(out, u)
			if len(out) >= vgToiDaGuong {
				break
			}
		}
	}
	return out
}

// vgTaiNguon tải trang chính + gương (đầy đủ hoặc đi vòng) rồi gộp theo IP.
// Giữ nguyên chữ ký biến hàm để bài kiểm cũ thay được.
var vgTaiNguon = vgTaiNguonThat

// Trang nào về trước thì đưa ngay cho nhan (khách khỏi chờ trang chậm nhất); kết quả trả về là tất cả gộp lại.
// 02/01r7 · #180
func vgTaiNguonThat(ctx context.Context, rng *rand.Rand, nhan func([]*vgMay)) ([]*vgMay, error) {
	opt, _ := ctx.Value(vgCtxTaiOptKey{}).(*vgTaiTuyChon)
	if opt == nil {
		opt = &vgTaiTuyChon{soGuong: 2}
	}

	cl := vgHttpClient(vgHanTaiTrang)
	defer cl.CloseIdleConnections()

	type kq struct {
		ds  []*vgMay
		err error
	}

	chKQ := make(chan []*vgMay, 8)
	var wgTong sync.WaitGroup
	var loiMu sync.Mutex
	var loiChinh error

	// Luồng 1: tải trang chính (https -> quá vgChoHTTPS hoặc lỗi thì hỏi thêm http).
	wgTong.Add(1)
	go func() {
		defer wgTong.Done()
		chinhCtx, huyChinh := context.WithCancel(ctx)
		defer huyChinh()
		ch := make(chan kq, 2)
		tai := func(u string) {
			s, err := vgTaiChuoi(chinhCtx, cl, u, vgGioiHanTai)
			if err != nil {
				ch <- kq{err: err}
				return
			}
			ch <- kq{ds: docCSV(s)}
		}
		go tai(vgUrlChinhS)
		con, daHTTP := 1, false
		hen := time.NewTimer(vgChoHTTPS)
		defer hen.Stop()
		var cuoi kq
		for con > 0 {
			select {
			case r := <-ch:
				con--
				if len(r.ds) > 0 {
					chKQ <- r.ds
					return
				}
				cuoi = r
				if !daHTTP && ctx.Err() == nil {
					daHTTP = true
					con++
					go tai(vgUrlChinhH)
				}
			case <-hen.C:
				if !daHTTP && ctx.Err() == nil {
					daHTTP = true
					con++
					go tai(vgUrlChinhH)
				}
			case <-ctx.Done():
				loiMu.Lock()
				loiChinh = ctx.Err()
				loiMu.Unlock()
				return
			}
		}
		if cuoi.err != nil {
			loiMu.Lock()
			loiChinh = cuoi.err
			loiMu.Unlock()
		}
	}()

	// Luồng 2: tìm/dùng gương đã lưu rồi tải đầy đủ (tối đa 6 gương cùng lúc) hoặc đi vòng soGuong gương.
	wgTong.Add(1)
	go func() {
		defer wgTong.Done()
		gs := opt.goc
		if opt.dayDu || len(gs) == 0 {
			html, err := vgTaiChuoi(ctx, cl, vgUrlGuongList, vgGioiHanTai)
			if err == nil {
				if tim := vgTimGuong(html); len(tim) > 0 {
					gs = tim
				}
			}
		}
		if len(gs) == 0 {
			return
		}
		var chon []string
		keMoi := opt.guongKe
		if opt.dayDu {
			chon = gs
			if len(gs) > 0 {
				keMoi = keMoi % len(gs)
				if keMoi < 0 {
					keMoi = 0
				}
			}
		} else {
			k := opt.soGuong
			if k <= 0 {
				k = 2
			}
			if k > len(gs) {
				k = len(gs)
			}
			ke := opt.guongKe
			if ke < 0 || ke >= len(gs) {
				ke = 0
			}
			chon = make([]string, 0, k)
			for i := 0; i < k; i++ {
				chon = append(chon, gs[(ke+i)%len(gs)])
			}
			keMoi = (ke + k) % len(gs)
		}
		if opt.nhanGuong != nil {
			cp := make([]string, len(gs))
			copy(cp, gs)
			opt.nhanGuong(cp, keMoi)
		}

		clGuong := vgHttpClientGuong(vgHanTaiTrang)
		defer clGuong.CloseIdleConnections()
		sem := make(chan struct{}, vgSongGuong)
		var wg sync.WaitGroup
		for _, u := range chon {
			u := u
			select {
			case <-ctx.Done():
				wg.Wait()
				return
			case sem <- struct{}{}:
			}
			wg.Add(1)
			go func() {
				defer wg.Done()
				defer func() { <-sem }()
				s, err := vgTaiChuoi(ctx, clGuong, u, vgGioiHanTai)
				if err != nil {
					return
				}
				if d := docCSV(s); len(d) > 0 {
					chKQ <- d
				}
			}()
		}
		wg.Wait()
	}()

	go func() {
		wgTong.Wait()
		close(chKQ)
	}()

	var all []*vgMay
	for ds := range chKQ {
		if len(ds) > 0 {
			all = append(all, ds...)
			if nhan != nil {
				nhan(ds)
			}
		}
	}
	if len(all) == 0 {
		loiMu.Lock()
		err := loiChinh
		loiMu.Unlock()
		if err != nil {
			return nil, err
		}
		return nil, errors.New("không tải được danh sách VPN Gate")
	}
	return all, nil
}

// capNhatMauLocked cập nhật bản mẫu cấu hình chung nếu chưa có hoặc bản mới đầy đủ hơn (có <ca>).
// 02/01r7 · #180
func (d *vgDanhSach) capNhatMauLocked(raw string) {
	if raw == "" {
		return
	}
	coCA := strings.Contains(raw, "<ca>")
	if d.mau != "" && (strings.Contains(d.mau, "<ca>") || !coCA) {
		return
	}
	mau := vgTrichMau(raw)
	if mau == "" {
		return
	}
	c, err := vgDocMauConf(mau)
	if err != nil {
		return
	}
	d.mau = mau
	d.mauConf = c
}

func (d *vgDanhSach) layMauConfLocked() *OvConf {
	if d.mauConf != nil {
		return d.mauConf
	}
	return vgLayMauMacDinhConf()
}

// catGiamLocked xoá máy quá hạn 7 ngày / đủ điều kiện bỏ sớm và cắt về tối đa 6000 máy.
// 02/01r7 · #180
func (d *vgDanhSach) catGiamLocked(now time.Time) {
	for ip, m := range d.may {
		if m.nenBo(now) {
			delete(d.may, ip)
		}
	}
	if len(d.may) <= vgToiDaMay {
		return
	}
	all := make([]*vgMuc, 0, len(d.may))
	for _, m := range d.may {
		all = append(all, m)
	}
	sort.Slice(all, func(i, j int) bool {
		mi := all[i].mocMoiNhat()
		mj := all[j].mocMoiNhat()
		if mi != mj {
			return mi < mj
		}
		return all[i].IP < all[j].IP
	})
	bo := len(all) - vgToiDaMay
	for i := 0; i < bo; i++ {
		delete(d.may, all[i].IP)
	}
}

// gopDanhSach gộp máy mới vào bản đồ hiện có, giữ máy tối đa 7 ngày (bỏ sớm máy hỏng lâu) và trần 6000 máy.
func (d *vgDanhSach) gopDanhSach(moi []*vgMay, luc time.Time) int {
	now := luc.Unix()
	d.mu.Lock()
	defer d.mu.Unlock()
	for _, m := range moi {
		if m == nil || m.IP == "" || m.Conf == nil {
			continue
		}
		if m.B64 != "" {
			if d.mau == "" || !strings.Contains(d.mau, "<ca>") {
				if raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(m.B64)); err == nil {
					d.capNhatMauLocked(string(raw))
				}
			}
		}
		udp := m.Conf.Proto == "udp"
		if cu, ok := d.may[m.IP]; ok {
			cu.Ten = m.Ten
			cu.CC = m.CC
			cu.Nuoc = m.Nuoc
			cu.Diem = m.Diem
			cu.Ping = m.Ping
			cu.Mbps = m.Mbps
			cu.Phien = m.Phien
			cu.Cong = m.Conf.Port
			cu.UDP = udp
			cu.B64 = ""
			cu.conf = m.Conf
			cu.ThayLuc = now
		} else {
			d.may[m.IP] = &vgMuc{
				Ten:     m.Ten,
				IP:      m.IP,
				CC:      m.CC,
				Nuoc:    m.Nuoc,
				Diem:    m.Diem,
				Ping:    m.Ping,
				Mbps:    m.Mbps,
				Phien:   m.Phien,
				Cong:    m.Conf.Port,
				UDP:     udp,
				ThayLuc: now,
				conf:    m.Conf,
			}
		}
	}
	d.catGiamLocked(luc)
	d.capNhat = luc
	d.loiGanNhat = nil
	return len(d.may)
}

// lamMoi tải lại danh sách nếu cũ quá 20 phút (hoặc ep=true); gom nhiều lời gọi cùng lúc thành 1 lượt.
func (d *vgDanhSach) lamMoi(ctx context.Context, ep bool) {
	d.lamMoiSo(ctx, ep, vgLaySoGuong(ctx))
}

// lamMoiSo tải danh sách với số gương chỉ định cho lượt thường (2 khi có khách, 1 khi rảnh).
// Tự động chọn lượt ĐẦY ĐỦ khi chưa có máy nào hoặc lượt đầy đủ trước đã quá 12 giờ.
// 02/01r7 · #180
func (d *vgDanhSach) lamMoiSo(ctx context.Context, ep bool, soGuong int) {
	if soGuong <= 0 {
		soGuong = 2
	}
	d.mu.Lock()
	if d.daDong {
		d.mu.Unlock()
		return
	}
	dayDu := len(d.may) == 0 || d.taiDuCuoi.IsZero() || time.Since(d.taiDuCuoi) >= vgHanTaiDu
	if !ep && !dayDu && len(d.may) > 0 && time.Since(d.capNhat) < vgHanCuDS {
		d.mu.Unlock()
		return
	}
	if d.dangTai {
		ch := d.choTai
		d.mu.Unlock()
		select {
		case <-ch:
		case <-ctx.Done():
		}
		return
	}
	d.dangTai = true
	ch := make(chan struct{})
	d.choTai = ch
	gocBanDau := make([]string, len(d.goc))
	copy(gocBanDau, d.goc)
	keBanDau := d.guongKe
	d.mu.Unlock()

	defer func() {
		d.mu.Lock()
		d.dangTai = false
		d.huyTai = nil
		close(ch)
		d.mu.Unlock()
	}()

	hanLuot := vgHanLuotThuong
	if dayDu {
		hanLuot = vgHanLuotDu
	}
	opt := &vgTaiTuyChon{
		dayDu:   dayDu,
		soGuong: soGuong,
		goc:     gocBanDau,
		guongKe: keBanDau,
		nhanGuong: func(gs []string, ke int) {
			d.mu.Lock()
			d.goc = gs
			d.guongKe = ke
			d.mu.Unlock()
		},
	}
	luotCtx, huyLuot := context.WithTimeout(context.WithValue(ctx, vgCtxTaiOptKey{}, opt), hanLuot)
	defer huyLuot()
	d.mu.Lock()
	d.huyTai = huyLuot
	daDong := d.daDong
	d.mu.Unlock()
	if daDong {
		huyLuot()
		return
	}

	moi, err := vgTaiNguon(luotCtx, d.rng, func(phan []*vgMay) { d.gopDanhSach(phan, time.Now()) })
	if err != nil {
		d.mu.Lock()
		d.loiGanNhat = err
		d.mu.Unlock()
		d.log("vpngate: lỗi tải danh sách: %v", err)
		return
	}
	now := time.Now()
	n := d.gopDanhSach(moi, now)
	if dayDu {
		d.mu.Lock()
		d.taiDuCuoi = now
		d.mu.Unlock()
	}
	d.log("vpngate: cập nhật %d máy", n)
	if err := d.luuTep(); err != nil {
		d.log("vpngate: lỗi lưu tệp: %v", err)
	}
}

// choCo tải danh sách nếu chưa có; có phần đầu tiên là trả về ngay (lượt tải đang dở KHÔNG bị huỷ).
// 02/01r7 · #180
func (d *vgDanhSach) choCo(ctx context.Context) {
	coMay := func() bool {
		d.mu.Lock()
		defer d.mu.Unlock()
		return len(d.may) > 0 || d.daDong
	}
	if coMay() {
		return
	}
	xong := make(chan struct{})
	go func() {
		defer close(xong)
		bg := d.taiCtx
		if bg == nil {
			bg = context.Background()
		}
		d.lamMoiSo(bg, false, 2)
	}()
	tk := time.NewTicker(40 * time.Millisecond)
	defer tk.Stop()
	for {
		select {
		case <-xong:
			return
		case <-ctx.Done():
			return
		case <-tk.C:
			if coMay() {
				return
			}
		}
	}
}

func (d *vgDanhSach) duongDan() string {
	if d.dir == "" {
		return ""
	}
	return filepath.Join(d.dir, "vpngate.json")
}

func (d *vgDanhSach) docTep() {
	p := d.duongDan()
	if p == "" {
		return
	}
	b, err := os.ReadFile(p)
	if err != nil {
		return
	}
	var t vgTepLuu
	if err := json.Unmarshal(b, &t); err != nil {
		d.log("vpngate: tệp danh sách hỏng, bỏ qua")
		return
	}
	now := time.Now()
	maxPhat := now.Add(vgPhatLuuToiDa)

	d.mu.Lock()
	defer d.mu.Unlock()

	if len(t.Guong) > 0 {
		d.goc = vgLocGuong(t.Guong)
	}
	if t.Mau != "" {
		d.capNhatMauLocked(t.Mau)
	}
	mauConf := d.layMauConfLocked()

	for _, m := range t.May {
		if m == nil || net.ParseIP(m.IP) == nil || len(m.CC) != 2 {
			continue
		}
		// Dựng lại trạng thái phạt từ tệp trước khi kiểm tra điều kiện bỏ sớm.
		if m.LoiLuu > 0 {
			m.loiLien = m.LoiLuu
			m.tungLoi = true
		}
		if m.PhatLuu > 0 {
			pDen := time.Unix(m.PhatLuu, 0)
			if pDen.After(maxPhat) {
				pDen = maxPhat
			}
			if pDen.After(now) {
				m.phatDen = pDen
				m.tungLoi = true
			}
		}
		if m.nenBo(now) {
			continue
		}

		var c *OvConf
		if m.B64 != "" {
			raw, err := base64.StdEncoding.DecodeString(strings.TrimSpace(m.B64))
			if err != nil {
				continue
			}
			c, err = parseOvpn(string(raw))
			if err != nil {
				continue
			}
			c.Host = m.IP // không tin địa chỉ lạ trong tệp
			m.Cong = c.Port
			m.UDP = c.Proto == "udp"
			d.capNhatMauLocked(string(raw))
			mauConf = d.layMauConfLocked()
			m.B64 = ""
		} else if m.Cong >= 1 && m.Cong <= 65535 {
			c = vgDungConfTuMau(mauConf, m.IP, m.Cong, m.UDP)
		} else {
			continue
		}
		m.CC = strings.ToUpper(m.CC)
		if m.CCThat != "" {
			m.CCThat = strings.ToUpper(m.CCThat)
		}
		m.conf = c
		d.may[m.IP] = m
	}
	d.catGiamLocked(now)
	if len(d.may) > 0 && t.CapNhat > 0 {
		d.capNhat = time.Unix(t.CapNhat, 0)
	}
	if t.TaiDu > 0 {
		d.taiDuCuoi = time.Unix(t.TaiDu, 0)
	}
}

// luuTep ghi tệp tạm rồi đổi tên sang <dir>/vpngate.json; gộp nhiều lời gọi dồn dập cách nhau >= 5 giây.
// 02/01r7 · #180
func (d *vgDanhSach) luuTep() error {
	p := d.duongDan()
	if p == "" {
		return nil
	}
	d.luuMu.Lock()
	defer d.luuMu.Unlock()
	if d.luuDong {
		return nil
	}
	now := time.Now()
	if vgGianLuu > 0 && !d.luuCuoi.IsZero() && now.Sub(d.luuCuoi) < vgGianLuu {
		d.luuBan = true
		if d.luuHen == nil {
			cho := vgGianLuu - now.Sub(d.luuCuoi)
			if cho < time.Millisecond {
				cho = time.Millisecond
			}
			d.luuHen = time.AfterFunc(cho, func() {
				d.luuMu.Lock()
				defer d.luuMu.Unlock()
				d.luuHen = nil
				if d.luuDong || !d.luuBan {
					return
				}
				d.luuBan = false
				if err := d.ghiTepLocked(); err != nil {
					d.log("vpngate: lỗi lưu tệp: %v", err)
				}
				d.luuCuoi = time.Now()
			})
		}
		return nil
	}
	if d.luuHen != nil {
		d.luuHen.Stop()
		d.luuHen = nil
	}
	d.luuBan = false
	err := d.ghiTepLocked()
	if err == nil {
		d.luuCuoi = time.Now()
	}
	return err
}

// ghiTepLocked thực hiện ghi nguyên tử (phải đang giữ d.luuMu).
// 02/01r7 · #180
func (d *vgDanhSach) ghiTepLocked() error {
	p := d.duongDan()
	if p == "" {
		return nil
	}
	if err := os.MkdirAll(d.dir, 0755); err != nil {
		return err
	}
	now := time.Now()
	d.mu.Lock()
	mauLuu := d.mau
	if mauLuu == "" {
		mauLuu = vgMauMacDinh
	}
	var guongLuu []string
	if len(d.goc) > 0 {
		guongLuu = make([]string, len(d.goc))
		copy(guongLuu, d.goc)
	}
	t := vgTepLuu{
		CapNhat: d.capNhat.Unix(),
		Guong:   guongLuu,
		Mau:     mauLuu,
		May:     make([]*vgMuc, 0, len(d.may)),
	}
	if !d.taiDuCuoi.IsZero() {
		t.TaiDu = d.taiDuCuoi.Unix()
	}
	for _, m := range d.may {
		cp := *m
		cp.conf = nil
		cp.B64 = ""
		if m.conf != nil {
			cp.Cong = m.conf.Port
			cp.UDP = m.conf.Proto == "udp"
		}
		if now.Before(m.phatDen) {
			cp.PhatLuu = m.phatDen.Unix()
		} else {
			cp.PhatLuu = 0
		}
		cp.LoiLuu = m.loiLien
		t.May = append(t.May, &cp)
	}
	d.mu.Unlock()

	b, err := json.Marshal(t)
	if err != nil {
		return err
	}
	tmp := fmt.Sprintf("%s.tmp.%d", p, time.Now().UnixNano())
	if err := os.WriteFile(tmp, b, 0600); err != nil {
		return err
	}
	if err := os.Rename(tmp, p); err != nil {
		_ = os.Remove(tmp)
		return err
	}
	return nil
}

// xuatGon xuất tối đa 3000 máy conTinDuoc theo đúng thứ tự cột chia sẻ giữa máy chủ, xếp ok_luc mới trước.
// Thứ tự cột: [ip, cong, udp(0|1), cc, cc_that, ip_ra, mbps, ms, thay, ok_luc, rbx, rbx_luc].
// 02/01r7 · #180
func (d *vgDanhSach) xuatGon(now time.Time) []any {
	d.mu.Lock()
	ds := make([]*vgMuc, 0, len(d.may))
	for _, m := range d.may {
		if !m.conTinDuoc(now) {
			continue
		}
		cong := m.Cong
		if m.conf != nil && m.conf.Port >= 1 && m.conf.Port <= 65535 {
			cong = m.conf.Port
		}
		if cong < 1 || cong > 65535 || !ngMaNuocHopLe(m.CC) {
			continue
		}
		a, err := netip.ParseAddr(m.IP)
		if err != nil || !a.Is4() || diaChiCam(a) {
			continue
		}
		cp := *m
		cp.Cong = cong
		if m.conf != nil {
			cp.UDP = m.conf.Proto == "udp"
		}
		cp.conf = nil
		ds = append(ds, &cp)
	}
	d.mu.Unlock()

	sort.Slice(ds, func(i, j int) bool {
		if ds[i].ThanhCong != ds[j].ThanhCong {
			return ds[i].ThanhCong > ds[j].ThanhCong
		}
		if ds[i].ThayLuc != ds[j].ThayLuc {
			return ds[i].ThayLuc > ds[j].ThayLuc
		}
		return ds[i].IP < ds[j].IP
	})
	if len(ds) > vgToiDaXuat {
		ds = ds[:vgToiDaXuat]
	}
	out := make([]any, 0, len(ds))
	for _, m := range ds {
		udpInt := 0
		if m.UDP {
			udpInt = 1
		}
		out = append(out, []any{
			m.IP,
			m.Cong,
			udpInt,
			m.CC,
			m.CCThat,
			m.IPRa,
			m.MbpsThat,
			m.MsThat,
			m.ThayLuc,
			m.ThanhCong,
			m.Rbx,
			m.RbxLuc,
		})
	}
	return out
}

func vgDocStr(v any) (string, bool) {
	s, ok := v.(string)
	return s, ok
}

func vgDocInt64(v any) (int64, bool) {
	switch x := v.(type) {
	case int:
		return int64(x), true
	case int64:
		return x, true
	case float64:
		if math.IsNaN(x) || math.IsInf(x, 0) || math.Trunc(x) != x || x < -1e15 || x > 1e15 {
			return 0, false
		}
		return int64(x), true
	case json.Number:
		n, err := strconv.ParseInt(string(x), 10, 64)
		return n, err == nil
	default:
		return 0, false
	}
}

func vgDocFloat64(v any) (float64, bool) {
	switch x := v.(type) {
	case float64:
		if math.IsNaN(x) || math.IsInf(x, 0) {
			return 0, false
		}
		return x, true
	case int:
		return float64(x), true
	case int64:
		return float64(x), true
	case json.Number:
		f, err := strconv.ParseFloat(string(x), 64)
		if err != nil || math.IsNaN(f) || math.IsInf(f, 0) {
			return 0, false
		}
		return f, true
	default:
		return 0, false
	}
}

// gopGon kiểm chặt từng dòng chia sẻ từ máy chủ bạn và gộp vào danh sách.
// 02/01r7 · #180
func (d *vgDanhSach) gopGon(rows []any, now time.Time) (them int) {
	if len(rows) == 0 {
		return 0
	}
	hanCu := now.Add(-vgHanGiuMay).Unix()
	hanMoi := now.Add(vgHanTuongLai).Unix()
	nowUnix := now.Unix()
	kiemMoc := func(t int64, choZero bool) bool {
		if t == 0 {
			return choZero
		}
		return t >= hanCu && t <= hanMoi
	}

	gioiHan := len(rows)
	if gioiHan > vgToiDaMay {
		gioiHan = vgToiDaMay
	}

	coSua := false
	d.mu.Lock()
	mauConf := d.layMauConfLocked()
	for i := 0; i < gioiHan; i++ {
		row, ok := rows[i].([]any)
		if !ok || len(row) != 12 {
			continue
		}
		ip, ok := vgDocStr(row[0])
		if !ok {
			continue
		}
		a, err := netip.ParseAddr(ip)
		if err != nil || !a.Is4() || a.Zone() != "" || diaChiCam(a) || ip != a.String() {
			continue
		}
		cong, ok := vgDocInt64(row[1])
		if !ok || cong < 1 || cong > 65535 {
			continue
		}
		udpV, ok := vgDocInt64(row[2])
		if !ok || (udpV != 0 && udpV != 1) {
			continue
		}
		cc, ok := vgDocStr(row[3])
		if !ok || !ngMaNuocHopLe(cc) {
			continue
		}
		ccThat, ok := vgDocStr(row[4])
		if !ok || (ccThat != "" && !ngMaNuocHopLe(ccThat)) {
			continue
		}
		ipRa, ok := vgDocStr(row[5])
		if !ok {
			continue
		}
		if ipRa != "" {
			ra, err := netip.ParseAddr(ipRa)
			if err != nil || ra.Zone() != "" || diaChiCam(ra) || ipRa != ra.String() {
				continue
			}
		}
		mbps, ok := vgDocFloat64(row[6])
		if !ok || mbps < 0 {
			continue
		}
		ms, ok := vgDocInt64(row[7])
		if !ok || ms < 0 || ms > 600000 {
			continue
		}
		thay, ok := vgDocInt64(row[8])
		if !ok || !kiemMoc(thay, false) {
			continue
		}
		okLuc, ok := vgDocInt64(row[9])
		if !ok || !kiemMoc(okLuc, true) {
			continue
		}
		rbx, ok := vgDocInt64(row[10])
		if !ok || (rbx != -1 && rbx != 0 && rbx != 1) {
			continue
		}
		rbxLuc, ok := vgDocInt64(row[11])
		if !ok || !kiemMoc(rbxLuc, true) {
			continue
		}

		udp := udpV == 1
		if cu, tonTai := d.may[ip]; !tonTai {
			m := &vgMuc{
				IP:      ip,
				CC:      cc,
				Cong:    int(cong),
				UDP:     udp,
				ThayLuc: thay,
				BanLuc:  nowUnix,
				conf:    vgDungConfTuMau(mauConf, ip, int(cong), udp),
			}
			if okLuc > 0 {
				m.ThanhCong = okLuc
				m.CCThat = ccThat
				m.IPRa = ipRa
				if ms > 0 {
					m.MsThat = int(ms)
				}
				if mbps > 0 {
					m.MbpsThat = mbps
					m.DoMbpsLuc = okLuc
				}
			}
			if rbx != 0 && rbxLuc > 0 {
				m.Rbx = int(rbx)
				m.RbxLuc = rbxLuc
			}
			d.may[ip] = m
			them++
			coSua = true
		} else {
			if thay > cu.ThayLuc {
				cu.ThayLuc = thay
				coSua = true
			}
			if okLuc > 0 && okLuc > cu.ThanhCong && okLuc > cu.lucHong() {
				cu.ThanhCong = okLuc
				if ms > 0 {
					cu.MsThat = int(ms)
				}
				if mbps > 0 {
					cu.MbpsThat = mbps
					cu.DoMbpsLuc = okLuc
				}
				if ccThat != "" {
					cu.CCThat = ccThat
				}
				if ipRa != "" {
					cu.IPRa = ipRa
				}
				cu.phatDen = time.Time{}
				cu.loiLien = 0
				cu.tungLoi = false
				coSua = true
			}
			if rbx != 0 && rbxLuc > cu.RbxLuc {
				cu.Rbx = int(rbx)
				cu.RbxLuc = rbxLuc
				coSua = true
			}
		}
	}
	if coSua {
		d.catGiamLocked(now)
	}
	d.mu.Unlock()
	if coSua {
		_ = d.luuTep()
	}
	return them
}

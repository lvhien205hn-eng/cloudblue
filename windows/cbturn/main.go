// cbturn — máy chủ TURN UDP (pion/turn v5) cho "trung chuyển nhà" trên Windows (bản sao coturn trên VPS r1).
//
//   - Lắng nghe UDP (mặc định 0.0.0.0:3478), trả lời cả STUN Binding Request (RFC 5389) lẫn TURN Allocate/CreatePermission/ChannelBind.
//   - Xác thực REST (use-auth-secret) giống coturn: username = "<unix_exp>:<user>", credential = base64(HMAC-SHA1(secret, username)).
//     Khoá đọc từ file (-secret-file), KHÔNG nhận trên dòng lệnh, KHÔNG in ra log.
//   - Địa chỉ relay: RelayAddressGeneratorPortRange{RelayAddress: -public-ip, Address: "0.0.0.0", MinPort, MaxPort}.
//     Chỉ relay UDP: TURN-TCP (RFC 6062) bị từ chối như coturn no-tcp-relay (udpOnlyGen).
//   - PermissionHandler: BẮT BUỘC chặn mọi peer IP nội bộ / đặc biệt (không cho TURN lọt vào mạng nhà) và chặn IPv6.
//   - Quota: pion/turn v5 có ServerConfig.QuotaHandler + EventHandler (OnAllocationCreated / OnAllocationDeleted).
//     Lưu ý: LongTermTURNRESTAuthHandler trả userID là phần sau dấu ':' (với cbrtc mọi máy đều dùng ":cb"), nên ta bọc
//     AuthHandler trả về nguyên username ("<exp>:cb") khớp cách coturn tính user-quota, tránh việc 14 máy chủ chung 1 userID "cb"
//     bị kẹt ở mức 12. Dải cổng [min-port..max-port] vẫn là trần cứng tự nhiên.
package main

import (
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net"
	"os"
	"os/signal"
	"strings"
	"sync"
	"syscall"

	"github.com/pion/logging"
	"github.com/pion/turn/v5"
)

const ver = "11.12i"

// Các dải IPv4 peer BẮT BUỘC bị chặn — khớp coturn denied-peer-ip trên VPS r1 + PLAN 5.1.
var deniedPeerCIDRs = []string{
	"0.0.0.0/8",
	"10.0.0.0/8",
	"100.64.0.0/10",
	"127.0.0.0/8",
	"169.254.0.0/16",
	"172.16.0.0/12",
	"192.0.0.0/24",
	"192.168.0.0/16",
	"198.18.0.0/15",
	"224.0.0.0/3",
}

var deniedPeerNets = mustParseCIDRs(deniedPeerCIDRs)

func mustParseCIDRs(list []string) []*net.IPNet {
	out := make([]*net.IPNet, 0, len(list))
	for _, s := range list {
		_, n, err := net.ParseCIDR(s)
		if err != nil {
			panic("bad CIDR: " + s)
		}
		out = append(out, n)
	}
	return out
}

// peerAllowed trả về true CHỈ khi peerIP là IPv4 công khai không nằm trong danh sách cấm.
// Chặn mọi IPv4 nội bộ/đặc biệt và chặn thuần IPv6 để TURN không bao giờ chạm vào mạng LAN nhà.
func peerAllowed(_ net.Addr, peerIP net.IP) bool {
	if peerIP == nil {
		return false
	}
	ip4 := peerIP.To4()
	if ip4 == nil {
		return false
	}
	for _, n := range deniedPeerNets {
		if n.Contains(ip4) {
			return false
		}
	}
	return true
}

// errNoTCPRelay: chỉ cấp relay UDP — giống coturn "no-tcp-relay" trên VPS r1.
var errNoTCPRelay = errors.New("cbturn chỉ cấp relay UDP (không TURN-TCP)")

// udpOnlyGen: bộ cấp địa chỉ relay theo dải cổng nhưng TỪ CHỐI cấp phát TURN-TCP (RFC 6062: AllocateListener / Connect).
// pion/turn v5 nhận REQUESTED-TRANSPORT=TCP kể cả khi khách nói chuyện qua UDP → không chặn thì cbturn thành đường
// nối TCP ra ngoài bằng IP nhà (coturn trên r1 tắt bằng no-tcp-relay).
type udpOnlyGen struct {
	*turn.RelayAddressGeneratorPortRange
}

func (udpOnlyGen) AllocateListener(turn.AllocateListenerConfig) (net.Listener, net.Addr, error) {
	return nil, nil, errNoTCPRelay
}

func (udpOnlyGen) AllocateConn(turn.AllocateConnConfig) (net.Conn, error) {
	return nil, errNoTCPRelay
}

// maskIP che 2 octet cuối khi ghi log, vd "203.0.113.7" → "203.0.x.x".
func maskIP(ip net.IP) string {
	ip4 := ip.To4()
	if ip4 == nil {
		return "x.x.x.x"
	}
	return fmt.Sprintf("%d.%d.x.x", ip4[0], ip4[1])
}

// readSecretFile đọc khoá REST từ file, cắt khoảng trắng / xuống dòng ở 2 đầu.
func readSecretFile(path string) (string, error) {
	if strings.TrimSpace(path) == "" {
		return "", errors.New("thiếu -secret-file")
	}
	raw, err := os.ReadFile(path)
	if err != nil {
		return "", fmt.Errorf("không đọc được file khoá: %w", err)
	}
	sec := strings.TrimSpace(string(raw))
	if sec == "" {
		return "", errors.New("file khoá rỗng")
	}
	if strings.ContainsAny(sec, "\r\n") {
		return "", errors.New("file khoá phải nằm trên 1 dòng")
	}
	return sec, nil
}

// quotaTracker theo dõi số cấp phát hiện hành (theo từng username đầy đủ và tổng) qua QuotaHandler + EventHandler của pion/turn v5.
type quotaTracker struct {
	mu         sync.Mutex
	userQuota  int
	totalQuota int
	total      int
	perUser    map[string]int
}

func newQuotaTracker(userQuota, totalQuota int) *quotaTracker {
	return &quotaTracker{
		userQuota:  userQuota,
		totalQuota: totalQuota,
		perUser:    make(map[string]int),
	}
}

func (q *quotaTracker) Allow(username, _ string, _ net.Addr) bool {
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.totalQuota > 0 && q.total >= q.totalQuota {
		return false
	}
	if q.userQuota > 0 && q.perUser[username] >= q.userQuota {
		return false
	}
	return true
}

func (q *quotaTracker) OnCreated(_, _ net.Addr, _, userID, _ string, _ net.Addr, _ int) {
	q.mu.Lock()
	defer q.mu.Unlock()
	q.total++
	q.perUser[userID]++
}

func (q *quotaTracker) OnDeleted(_, _ net.Addr, _, userID, _ string) {
	q.mu.Lock()
	defer q.mu.Unlock()
	if q.total > 0 {
		q.total--
	}
	if n := q.perUser[userID]; n <= 1 {
		delete(q.perUser, userID)
	} else {
		q.perUser[userID] = n - 1
	}
}

type config struct {
	Listen     string
	PublicIP   net.IP
	Secret     string
	Realm      string
	MinPort    uint16
	MaxPort    uint16
	UserQuota  int
	TotalQuota int
	RelayBind  string // mặc định "0.0.0.0"; bài thử có thể truyền "127.0.0.1"
}

// newRESTAuthHandler bọc turn.LongTermTURNRESTAuthHandler (cùng công thức HMAC-SHA1 / hết hạn với coturn),
// giữ nguyên username đầy đủ ("<exp>:cb") làm userID để QuotaHandler tính đúng theo từng credential như coturn.
func newRESTAuthHandler(secret string, logger logging.LeveledLogger) turn.AuthHandler {
	base := turn.LongTermTURNRESTAuthHandler(secret, logger)
	return func(ra *turn.RequestAttributes) (string, []byte, bool) {
		_, key, ok := base(ra)
		if !ok {
			return "", nil, false
		}
		return ra.Username, key, true
	}
}

func startServer(cfg config) (*turn.Server, net.PacketConn, error) {
	if cfg.PublicIP == nil || cfg.PublicIP.To4() == nil {
		return nil, nil, errors.New("public-ip phải là IPv4 hợp lệ")
	}
	if cfg.Secret == "" {
		return nil, nil, errors.New("thiếu khoá TURN")
	}
	if cfg.MinPort == 0 || cfg.MaxPort == 0 || cfg.MinPort > cfg.MaxPort {
		return nil, nil, fmt.Errorf("dải cổng relay không hợp lệ: %d-%d", cfg.MinPort, cfg.MaxPort)
	}
	bindAddr := cfg.RelayBind
	if bindAddr == "" {
		bindAddr = "0.0.0.0"
	}
	pc, err := net.ListenPacket("udp4", cfg.Listen)
	if err != nil {
		return nil, nil, fmt.Errorf("không mở được UDP %s: %w", cfg.Listen, err)
	}

	lf := logging.NewDefaultLoggerFactory()
	lf.DefaultLogLevel = logging.LogLevelWarn
	qt := newQuotaTracker(cfg.UserQuota, cfg.TotalQuota)

	srv, err := turn.NewServer(turn.ServerConfig{
		Realm:         cfg.Realm,
		AuthHandler:   newRESTAuthHandler(cfg.Secret, lf.NewLogger("turn-auth")),
		QuotaHandler:  qt.Allow,
		LoggerFactory: lf,
		EventHandler: turn.EventHandler{
			OnAllocationCreated: qt.OnCreated,
			OnAllocationDeleted: qt.OnDeleted,
		},
		PacketConnConfigs: []turn.PacketConnConfig{{
			PacketConn: pc,
			RelayAddressGenerator: udpOnlyGen{&turn.RelayAddressGeneratorPortRange{
				RelayAddress: cfg.PublicIP.To4(),
				Address:      bindAddr,
				MinPort:      cfg.MinPort,
				MaxPort:      cfg.MaxPort,
				MaxRetries:   50,
			}},
			PermissionHandler: peerAllowed,
		}},
	})
	if err != nil {
		_ = pc.Close()
		return nil, nil, fmt.Errorf("không khởi tạo được máy chủ TURN: %w", err)
	}
	return srv, pc, nil
}

func main() {
	listen := flag.String("listen", "0.0.0.0:3478", "địa chỉ UDP lắng nghe")
	publicIPStr := flag.String("public-ip", "", "IPv4 công khai trả về trong XOR-RELAYED-ADDRESS (bắt buộc)")
	secretFile := flag.String("secret-file", "", "đường dẫn file chứa khoá REST TURN (bắt buộc)")
	realm := flag.String("realm", "cloudblue", "TURN realm")
	minPort := flag.Int("min-port", 40000, "cổng relay nhỏ nhất")
	maxPort := flag.Int("max-port", 40999, "cổng relay lớn nhất")
	userQuota := flag.Int("user-quota", 12, "giới hạn số cấp phát mỗi tài khoản (0 = không giới hạn)")
	totalQuota := flag.Int("total-quota", 1500, "giới hạn tổng số cấp phát (0 = không giới hạn)")
	logFile := flag.String("log", "", "file ghi log (tuỳ chọn)")
	flag.Parse()

	if *logFile != "" {
		f, err := os.OpenFile(*logFile, os.O_CREATE|os.O_WRONLY|os.O_APPEND, 0o600)
		if err != nil {
			fmt.Fprintf(os.Stderr, "cbturn: không mở được file log %s: %v\n", *logFile, err)
			os.Exit(2)
		}
		defer f.Close()
		log.SetOutput(io.MultiWriter(os.Stderr, f))
	}
	log.SetFlags(log.LstdFlags)

	pubIP := net.ParseIP(strings.TrimSpace(*publicIPStr))
	if pubIP == nil || pubIP.To4() == nil {
		log.Fatalf("cbturn: -public-ip không hợp lệ (bắt buộc là IPv4)")
	}
	if *minPort < 1 || *maxPort > 65535 || *minPort > *maxPort {
		log.Fatalf("cbturn: dải cổng -min-port=%d -max-port=%d không hợp lệ", *minPort, *maxPort)
	}
	if *userQuota < 0 || *totalQuota < 0 {
		log.Fatalf("cbturn: quota không được âm")
	}
	secret, err := readSecretFile(*secretFile)
	if err != nil {
		log.Fatalf("cbturn: %v", err)
	}

	srv, pc, err := startServer(config{
		Listen:     *listen,
		PublicIP:   pubIP.To4(),
		Secret:     secret,
		Realm:      *realm,
		MinPort:    uint16(*minPort),
		MaxPort:    uint16(*maxPort),
		UserQuota:  *userQuota,
		TotalQuota: *totalQuota,
	})
	if err != nil {
		log.Fatalf("cbturn: %v", err)
	}
	log.Printf("cbturn %s: đang chạy UDP %s · public=%s · realm=%s · relay=%d-%d · quota=%d/%d",
		ver, pc.LocalAddr(), maskIP(pubIP), *realm, *minPort, *maxPort, *userQuota, *totalQuota)

	sigs := make(chan os.Signal, 2)
	signal.Notify(sigs, os.Interrupt, syscall.SIGTERM)
	sig := <-sigs
	log.Printf("cbturn: nhận tín hiệu %v — đang tắt êm", sig)
	if err := srv.Close(); err != nil {
		log.Printf("cbturn: lỗi khi đóng: %v", err)
	}
}

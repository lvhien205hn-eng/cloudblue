package main

import (
	"crypto/hmac"
	crand "crypto/rand"
	"crypto/sha1" //nolint:gosec // TURN REST (coturn use-auth-secret) bắt buộc HMAC-SHA1
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"testing"
	"time"

	"github.com/pion/turn/v5"
)

func randSecret(t *testing.T) string {
	t.Helper()
	b := make([]byte, 20)
	if _, err := crand.Read(b); err != nil {
		t.Fatal(err)
	}
	return hex.EncodeToString(b)
}

func makeRESTCred(secret string, exp time.Time, tag string) (string, string) {
	user := strconv.FormatInt(exp.Unix(), 10) + ":" + tag
	m := hmac.New(sha1.New, []byte(secret))
	m.Write([]byte(user))
	return user, base64.StdEncoding.EncodeToString(m.Sum(nil))
}

func startTestTURN(t *testing.T, secret string, minPort, maxPort uint16, userQ, totalQ int) (string, *turn.Server) {
	t.Helper()
	srv, pc, err := startServer(config{
		Listen:     "127.0.0.1:0",
		PublicIP:   net.ParseIP("203.0.113.10"),
		Secret:     secret,
		Realm:      "cloudblue",
		MinPort:    minPort,
		MaxPort:    maxPort,
		UserQuota:  userQ,
		TotalQuota: totalQ,
		RelayBind:  "127.0.0.1",
	})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { _ = srv.Close() })
	return pc.LocalAddr().String(), srv
}

func newTestClient(t *testing.T, srvAddr, user, pass string) (*turn.Client, net.PacketConn) {
	t.Helper()
	cc, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	c, err := turn.NewClient(&turn.ClientConfig{
		STUNServerAddr: srvAddr,
		TURNServerAddr: srvAddr,
		Conn:           cc,
		Username:       user,
		Password:       pass,
		Realm:          "cloudblue",
		RTO:            100 * time.Millisecond,
	})
	if err != nil {
		cc.Close()
		t.Fatal(err)
	}
	if err := c.Listen(); err != nil {
		c.Close()
		cc.Close()
		t.Fatal(err)
	}
	t.Cleanup(func() {
		c.Close()
		_ = cc.Close()
	})
	return c, cc
}

func TestPermissionHandler(t *testing.T) {
	denied := []string{
		"0.0.0.1",
		"10.0.0.1",
		"100.64.0.1",
		"100.127.255.254",
		"127.0.0.1",
		"169.254.1.5",
		"169.254.169.254",     // metadata
		"::ffff:192.168.1.10", // IPv4 ánh xạ IPv6 vẫn phải bị chặn
		"::ffff:127.0.0.1",
		"64:ff9b::c0a8:10a", // NAT64 → IPv6 thuần: chặn
		"172.16.0.1",
		"172.31.255.254",
		"192.0.0.1",
		"192.168.1.10",
		"198.18.0.1",
		"198.19.255.254",
		"224.0.0.1",
		"239.255.255.250",
		"255.255.255.255",
		"::1",
		"fc00::1",
		"fe80::1",
	}
	for _, s := range denied {
		ip := net.ParseIP(s)
		if peerAllowed(nil, ip) {
			t.Fatalf("peerAllowed(%s) = true, phải chặn", s)
		}
	}
	if peerAllowed(nil, nil) {
		t.Fatal("peerAllowed(nil) = true, phải chặn")
	}

	allowed := []string{
		"8.8.8.8",
		"203.0.113.7",
		"198.51.100.20",
		"192.0.2.55",
		"1.1.1.1",
	}
	for _, s := range allowed {
		ip := net.ParseIP(s)
		if !peerAllowed(nil, ip) {
			t.Fatalf("peerAllowed(%s) = false, phải cho phép", s)
		}
	}
}

func TestRESTAuthAllocateAndPortRange(t *testing.T) {
	secret := randSecret(t)
	const minP, maxP uint16 = 45100, 45199
	addr, _ := startTestTURN(t, secret, minP, maxP, 12, 100)

	// 1. Mật khẩu REST đúng → cấp phát thành công, cổng relay trong dải [minP..maxP], IP relay = 203.0.113.10
	user, pass := makeRESTCred(secret, time.Now().Add(time.Hour), "cb")
	c, _ := newTestClient(t, addr, user, pass)
	relayConn, err := c.Allocate()
	if err != nil {
		t.Fatalf("cấp phát với mật khẩu đúng thất bại: %v", err)
	}
	defer relayConn.Close()

	ra, ok := relayConn.LocalAddr().(*net.UDPAddr)
	if !ok {
		t.Fatalf("địa chỉ relay không phải UDPAddr: %T", relayConn.LocalAddr())
	}
	if ra.IP.String() != "203.0.113.10" {
		t.Fatalf("RelayAddress = %s, cần 203.0.113.10", ra.IP)
	}
	if ra.Port < int(minP) || ra.Port > int(maxP) {
		t.Fatalf("cổng relay %d nằm ngoài dải %d-%d", ra.Port, minP, maxP)
	}

	// PermissionHandler thật trên máy chủ: chặn IP nội bộ, cho phép IP TEST-NET công khai
	if err := c.CreatePermission(&net.UDPAddr{IP: net.ParseIP("192.168.1.10"), Port: 9999}); err == nil {
		t.Fatal("CreatePermission cho 192.168.1.10 phải bị từ chối")
	}
	if err := c.CreatePermission(&net.UDPAddr{IP: net.ParseIP("127.0.0.1"), Port: 9999}); err == nil {
		t.Fatal("CreatePermission cho 127.0.0.1 phải bị từ chối")
	}
	if err := c.CreatePermission(&net.UDPAddr{IP: net.ParseIP("203.0.113.7"), Port: 9999}); err != nil {
		t.Fatalf("CreatePermission cho 203.0.113.7 phải được phép, gặp lỗi: %v", err)
	}

	// 2. Sai mật khẩu → bị từ chối
	cBad, _ := newTestClient(t, addr, user, "c2FpLW1hdC1raGF1")
	if rc, err := cBad.Allocate(); err == nil {
		rc.Close()
		t.Fatal("sai mật khẩu mà vẫn cấp phát được")
	}

	// 3. Tên tài khoản đã hết hạn → bị từ chối
	expUser, expPass := makeRESTCred(secret, time.Now().Add(-time.Minute), "cb")
	cExp, _ := newTestClient(t, addr, expUser, expPass)
	if rc, err := cExp.Allocate(); err == nil {
		rc.Close()
		t.Fatal("credential đã hết hạn mà vẫn cấp phát được")
	}
}

// Như coturn "no-tcp-relay" trên r1: chỉ cấp relay UDP — xin cấp phát TURN-TCP (RFC 6062) phải bị từ chối,
// để cbturn không thành đường nối TCP ra ngoài bằng IP nhà.
func TestNoTCPRelay(t *testing.T) {
	secret := randSecret(t)
	addr, _ := startTestTURN(t, secret, 45300, 45349, 12, 100)
	user, pass := makeRESTCred(secret, time.Now().Add(time.Hour), "cb")
	c, _ := newTestClient(t, addr, user, pass)
	if a, err := c.AllocateTCP(); err == nil {
		_ = a.Close()
		t.Fatal("cấp phát TURN-TCP phải bị từ chối (chỉ relay UDP như coturn no-tcp-relay)")
	}
	// Relay UDP vẫn cấp bình thường trên cùng máy chủ
	c2, _ := newTestClient(t, addr, user, pass)
	rc, err := c2.Allocate()
	if err != nil {
		t.Fatalf("relay UDP phải vẫn cấp được: %v", err)
	}
	_ = rc.Close()
}

func TestSTUNBinding(t *testing.T) {
	secret := randSecret(t)
	addr, _ := startTestTURN(t, secret, 45200, 45249, 12, 100)

	uaddr, err := net.ResolveUDPAddr("udp4", addr)
	if err != nil {
		t.Fatal(err)
	}
	conn, err := net.DialUDP("udp4", nil, uaddr)
	if err != nil {
		t.Fatal(err)
	}
	defer conn.Close()
	_ = conn.SetDeadline(time.Now().Add(2 * time.Second))

	req := make([]byte, 20)
	binary.BigEndian.PutUint16(req[0:2], 0x0001)     // Binding Request
	binary.BigEndian.PutUint16(req[2:4], 0)          // Length 0
	binary.BigEndian.PutUint32(req[4:8], 0x2112A442) // Magic Cookie
	if _, err := crand.Read(req[8:20]); err != nil {
		t.Fatal(err)
	}
	if _, err := conn.Write(req); err != nil {
		t.Fatal(err)
	}
	buf := make([]byte, 512)
	n, err := conn.Read(buf)
	if err != nil {
		t.Fatalf("không nhận được STUN Binding Response: %v", err)
	}
	if n < 20 || binary.BigEndian.Uint16(buf[0:2]) != 0x0101 || binary.BigEndian.Uint32(buf[4:8]) != 0x2112A442 {
		t.Fatalf("gói trả về không phải STUN Binding Success hợp lệ (n=%d)", n)
	}
	for i := 8; i < 20; i++ {
		if buf[i] != req[i] {
			t.Fatal("TxID không khớp")
		}
	}
}

func TestQuotaEnforcement(t *testing.T) {
	secret := randSecret(t)
	addr, _ := startTestTURN(t, secret, 45250, 45299, 1, 2)

	u1, p1 := makeRESTCred(secret, time.Now().Add(time.Hour), "cb")
	c1a, _ := newTestClient(t, addr, u1, p1)
	r1a, err := c1a.Allocate()
	if err != nil {
		t.Fatalf("cấp phát đầu tiên thất bại: %v", err)
	}
	defer r1a.Close()

	// Cùng username đầy đủ vượt user-quota=1 → từ chối
	c1b, _ := newTestClient(t, addr, u1, p1)
	if r1b, err := c1b.Allocate(); err == nil {
		r1b.Close()
		t.Fatal("vượt user-quota=1 mà vẫn cấp phát được")
	}

	// Username khác (timestamp khác, cùng hậu tố :cb như máy chủ khác) → ĐƯỢC phép (không bị gộp chung "cb")
	u2, p2 := makeRESTCred(secret, time.Now().Add(2*time.Hour), "cb")
	c2, _ := newTestClient(t, addr, u2, p2)
	r2, err := c2.Allocate()
	if err != nil {
		t.Fatalf("username khác (cùng :cb) phải được phép, gặp lỗi: %v", err)
	}
	defer r2.Close()

	// Username thứ 3 vượt total-quota=2 → từ chối
	u3, p3 := makeRESTCred(secret, time.Now().Add(3*time.Hour), "cb")
	c3, _ := newTestClient(t, addr, u3, p3)
	if r3, err := c3.Allocate(); err == nil {
		r3.Close()
		t.Fatal("vượt total-quota=2 mà vẫn cấp phát được")
	}
}

func TestReadSecretFileAndMaskIP(t *testing.T) {
	dir := t.TempDir()
	p := filepath.Join(dir, "turn.secret")
	if err := os.WriteFile(p, []byte("  abcdef0123456789  \r\n"), 0o600); err != nil {
		t.Fatal(err)
	}
	got, err := readSecretFile(p)
	if err != nil || got != "abcdef0123456789" {
		t.Fatalf("readSecretFile = (%q, %v)", got, err)
	}
	empty := filepath.Join(dir, "empty.secret")
	_ = os.WriteFile(empty, []byte("  \n"), 0o600)
	if _, err := readSecretFile(empty); err == nil {
		t.Fatal("file rỗng phải báo lỗi")
	}
	multi := filepath.Join(dir, "multi.secret")
	_ = os.WriteFile(multi, []byte("dong1\ndong2\n"), 0o600)
	if _, err := readSecretFile(multi); err == nil {
		t.Fatal("file nhiều dòng phải báo lỗi")
	}
	if m := maskIP(net.ParseIP("203.0.113.42")); m != "203.0.x.x" {
		t.Fatalf("maskIP = %q, cần 203.0.x.x", m)
	}
}

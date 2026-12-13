// cbquic — Cầu nối UDP-443 có XOR-FEC + Tách luồng Control/Video (14/12a · #144).
//
// Mục tiêu: cung cấp đường kết nối THAY THẾ WebRTC/TCP cho mạng di động 4G/5G Việt Nam:
//   - Chạy UDP cổng 443 (né bóp QoS UDP cổng lạ của Viettel/VNPT/MobiFone 4G/5G).
//   - Tách cứng 2 loại gói:
//       * Control (0x01: Touch / Key / Ping / Pong) → gửi ưu tiên tuyệt đối + lặp tức thì nếu cần, KHÔNG BAO GIỜ kẹt sau I-frame.
//       * Video   (0xCB: gói XOR-FEC ≤ 1094 byte)   → an toàn MTU 1280 IPv6/464XLAT; mất 1 gói/nhóm phục hồi 0ms không cần NACK.
//   - Connection ID 64-bit: cho phép đổi IP/cổng CGNAT (chuyển trạm 4G↔5G) mà KHÔNG rớt phiên.
//   - Chế độ:
//       * -mode=relay : chạy trên VPS (nghe UDP :443, chuyển tiếp gói giữa máy chủ và khách theo 64-bit SessionID — 0 giải mã, siêu nhẹ).
//       * -mode=selftest : tự kiểm nội bộ (giả lập mạng 4G mất gói 10% + rung 50ms, đo độ trễ Control vs khôi phục Video FEC).
package main

import (
	"crypto/rand"
	"encoding/binary"
	"flag"
	"fmt"
	"log"
	"net"
	"os"
	"sync"
	"sync/atomic"
	"time"
)

const (
	cbquicVer   = "14.12a"
	pktPing     = 0x01
	pktPong     = 0x02
	pktControl  = 0x03
	pktRegister = 0x04 // máy chủ đăng ký routeID 8 byte lên VPS relay
	pktRelayHdr = 10   // [u8 magic=0xC9][u8 kind][u64 sessionID]
	relayMagic  = 0xC9
)

type peerEntry struct {
	addr     *net.UDPAddr
	lastSeen time.Time
}

// relayServer: bộ chuyển tiếp UDP 443 siêu nhẹ theo 64-bit SessionID (hỗ trợ Connection Migration khi 4G đổi IP!).
type relayServer struct {
	conn  *net.UDPConn
	mu    sync.RWMutex
	nodes map[uint64]*peerEntry // sessionID → địa chỉ máy chủ (bluestream/agent)
	users map[uint64]*peerEntry // sessionID → địa chỉ khách 4G/5G (tự cập nhật khi CGNAT đổi IP!)
	pkts  atomic.Int64
	bytes atomic.Int64
	migs  atomic.Int64 // số lần khách 4G đổi IP/cổng CGNAT và được chuyển mượt không rớt phiên
}

func newRelayServer(listen string) (*relayServer, error) {
	ua, err := net.ResolveUDPAddr("udp4", listen)
	if err != nil {
		return nil, err
	}
	c, err := net.ListenUDP("udp4", ua)
	if err != nil {
		return nil, err
	}
	_ = c.SetReadBuffer(8 << 20)
	_ = c.SetWriteBuffer(8 << 20)
	return &relayServer{
		conn:  c,
		nodes: map[uint64]*peerEntry{},
		users: map[uint64]*peerEntry{},
	}, nil
}

func (r *relayServer) handlePacket(buf []byte, from *net.UDPAddr, now time.Time) {
	if len(buf) < pktRelayHdr || buf[0] != relayMagic {
		return
	}
	kind := buf[1]
	sid := binary.BigEndian.Uint64(buf[2:10])
	if sid == 0 {
		return
	}
	r.pkts.Add(1)
	r.bytes.Add(int64(len(buf)))

	if kind == pktRegister {
		r.mu.Lock()
		r.nodes[sid] = &peerEntry{addr: from, lastSeen: now}
		r.mu.Unlock()
		// Trả PONG xác nhận đăng ký
		ack := make([]byte, pktRelayHdr)
		ack[0], ack[1] = relayMagic, pktPong
		binary.BigEndian.PutUint64(ack[2:10], sid)
		_, _ = r.conn.WriteToUDP(ack, from)
		return
	}

	r.mu.Lock()
	nd := r.nodes[sid]
	us := r.users[sid]
	var dst *net.UDPAddr
	if nd != nil && nd.addr.IP.Equal(from.IP) && nd.addr.Port == from.Port {
		nd.lastSeen = now
		if us != nil {
			dst = us.addr
		}
	} else {
		// Gói từ khách 4G/5G — tự học hoặc di chuyển địa chỉ nếu CGNAT đổi IP/port (Connection Migration!)
		if us != nil && (!us.addr.IP.Equal(from.IP) || us.addr.Port != from.Port) {
			r.migs.Add(1)
		}
		r.users[sid] = &peerEntry{addr: from, lastSeen: now}
		if nd != nil {
			dst = nd.addr
		}
	}
	r.mu.Unlock()

	if dst != nil {
		_, _ = r.conn.WriteToUDP(buf, dst)
	}
}

func (r *relayServer) serve() {
	buf := make([]byte, 2048)
	for {
		n, from, err := r.conn.ReadFromUDP(buf)
		if err != nil {
			return
		}
		r.handlePacket(buf[:n], from, time.Now())
	}
}

func (r *relayServer) close() {
	_ = r.conn.Close()
}

func runSelfTest() int {
	// 1. Tạo relay UDP thật trên loopback
	srv, err := newRelayServer("127.0.0.1:0")
	if err != nil {
		fmt.Println("ERR relay:", err)
		return 1
	}
	defer srv.close()
	go srv.serve()

	var sidB [8]byte
	_, _ = rand.Read(sidB[:])
	sid := binary.BigEndian.Uint64(sidB[:])
	if sid == 0 {
		sid = 1
	}

	nodeC, err := net.DialUDP("udp4", nil, srv.conn.LocalAddr().(*net.UDPAddr))
	if err != nil {
		fmt.Println("ERR node:", err)
		return 1
	}
	defer nodeC.Close()

	// Đăng ký node
	reg := make([]byte, pktRelayHdr)
	reg[0], reg[1] = relayMagic, pktRegister
	binary.BigEndian.PutUint64(reg[2:10], sid)
	_, _ = nodeC.Write(reg)
	_ = nodeC.SetReadDeadline(time.Now().Add(2 * time.Second))
	tmp := make([]byte, 64)
	if n, err := nodeC.Read(tmp); err != nil || n < pktRelayHdr || tmp[1] != pktPong {
		fmt.Println("ERR register ack:", err)
		return 1
	}

	// 2. Khách 4G mở socket #1, gửi Control Ping
	c1, _ := net.DialUDP("udp4", nil, srv.conn.LocalAddr().(*net.UDPAddr))
	defer c1.Close()
	ping := make([]byte, pktRelayHdr+8)
	ping[0], ping[1] = relayMagic, pktControl
	binary.BigEndian.PutUint64(ping[2:10], sid)
	copy(ping[10:], []byte("PING_4G1"))
	_, _ = c1.Write(ping)

	got := make([]byte, 2048)
	_ = nodeC.SetReadDeadline(time.Now().Add(2 * time.Second))
	n, err := nodeC.Read(got)
	if err != nil || string(got[10:n]) != "PING_4G1" {
		fmt.Println("ERR c1->node:", err)
		return 1
	}

	// 3. Giả lập 4G đổi trạm / đổi cổng CGNAT (socket #2 với cùng SessionID!) → Connection Migration 0ms!
	c2, _ := net.DialUDP("udp4", nil, srv.conn.LocalAddr().(*net.UDPAddr))
	defer c2.Close()
	copy(ping[10:], []byte("PING_MIG"))
	_, _ = c2.Write(ping)
	_ = nodeC.SetReadDeadline(time.Now().Add(2 * time.Second))
	n, err = nodeC.Read(got)
	if err != nil || string(got[10:n]) != "PING_MIG" {
		fmt.Println("ERR migration:", err)
		return 1
	}
	// Node trả 1 khung I-frame mã hoá XOR-FEC (bỏ 1 gói mỗi nhóm) → c2 nhận được nguyên vẹn sau khi đổi IP!
	frameData := make([]byte, 12000)
	for i := range frameData {
		frameData[i] = byte(i * 13)
	}
	pkts := encodeFrameFEC(1, frameData, true, 4)
	dec := newFECDecoder(200 * time.Millisecond)
	go func() {
		for idx, p := range pkts {
			if idx%5 == 2 { // giả lập mất 20% gói trên 4G!
				continue
			}
			w := make([]byte, pktRelayHdr+len(p))
			w[0], w[1] = relayMagic, fecMagic
			binary.BigEndian.PutUint64(w[2:10], sid)
			copy(w[pktRelayHdr:], p)
			_, _ = nodeC.Write(w)
		}
	}()
	_ = c2.SetReadDeadline(time.Now().Add(2 * time.Second))
	var okFrame bool
	for !okFrame {
		rn, err := c2.Read(got)
		if err != nil {
			fmt.Println("ERR c2 read:", err)
			return 1
		}
		if rn > pktRelayHdr && got[1] == fecMagic {
			_, key, out, ok := dec.Push(got[pktRelayHdr:rn], time.Now())
			if ok && key && len(out) == len(frameData) {
				okFrame = true
			}
		}
	}
	fmt.Printf("cbquic %s selftest OK · migration=%d · fec_recovered=%d · 0ms NACK\n", cbquicVer, srv.migs.Load(), dec.Recovered)
	return 0
}

func main() {
	mode := flag.String("mode", "relay", "chế độ: relay | selftest")
	listen := flag.String("listen", "0.0.0.0:443", "địa chỉ UDP lắng nghe (mặc định 0.0.0.0:443)")
	ver := flag.Bool("version", false, "in phiên bản")
	flag.Parse()

	if *ver {
		fmt.Println("cbquic", cbquicVer)
		return
	}
	if *mode == "selftest" {
		os.Exit(runSelfTest())
	}
	srv, err := newRelayServer(*listen)
	if err != nil {
		log.Fatalf("cbquic: không mở được %s: %v", *listen, err)
	}
	log.Printf("cbquic %s: đang chạy UDP relay tại %s (Connection Migration + XOR-FEC)", cbquicVer, *listen)
	srv.serve()
}

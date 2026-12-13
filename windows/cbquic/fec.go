// Package main (cbquic) — Giao thức kết nối thế hệ mới cho mạng di động 4G/5G (14/12a · #144):
//   - Chạy UDP cổng 443 (QUIC / WebTransport — né 100% bộ lọc QoS cổng UDP lạ của nhà mạng 4G/5G).
//   - Tách cứng 2 luồng: Control (Touch/Key/Ping — độ trễ 20–45ms, không bao giờ bị I-frame chặn) và Video (Datagrams + XOR-FEC).
//   - XOR-FEC nội tuyến: mất 1 gói bất kỳ trong nhóm K gói (K=4 cho I-frame, K=6 cho P-frame) → khôi phục TỨC THÌ 0ms,
//     không tốn 1 RTT chờ NACK, không kích hoạt bão PLI trên 4G/5G.
package main

import (
	"encoding/binary"
	"errors"
	"time"
)

const (
	fecMagic      = 0xCB
	fecHdrSize    = 14
	fecMaxPayload = 1080 // 14 + 1080 = 1094 byte (an toàn tuyệt đối cho MTU 1280 của 4G/5G IPv6/464XLAT + QUIC header)
	fecFlagKey    = 1 << 0
	fecFlagParity = 1 << 1
)

var (
	errShortPacket = errors.New("gói FEC quá ngắn")
	errBadPacket   = errors.New("gói FEC sai định dạng")
)

// fecPacket: 1 mảnh dữ liệu hoặc mảnh parity XOR đi trong 1 QUIC Datagram / gói UDP 443.
type fecPacket struct {
	FrameID    uint32
	GroupID    uint8
	Idx        uint8 // 0..K-1 = data, K = parity
	K          uint8 // số mảnh data trong nhóm này
	Flags      uint8
	TotalFrags uint16 // tổng số mảnh data của cả khung
	GlobalIdx  uint16 // chỉ số mảnh data đầu tiên của nhóm trong khung
	OrigLen    uint16 // độ dài payload thật (dùng khi khôi phục mảnh cuối ngắn hơn)
	Payload    []byte
}

func (p fecPacket) Marshal() []byte {
	b := make([]byte, fecHdrSize+len(p.Payload))
	b[0] = fecMagic
	b[1] = p.Flags
	binary.BigEndian.PutUint32(b[2:6], p.FrameID)
	b[6] = p.GroupID
	b[7] = p.Idx
	b[8] = p.K
	b[9] = 0
	binary.BigEndian.PutUint16(b[10:12], p.TotalFrags)
	binary.BigEndian.PutUint16(b[12:14], p.OrigLen)
	copy(b[fecHdrSize:], p.Payload)
	return b
}

func unmarshalFEC(b []byte) (fecPacket, error) {
	if len(b) < fecHdrSize {
		return fecPacket{}, errShortPacket
	}
	if b[0] != fecMagic {
		return fecPacket{}, errBadPacket
	}
	k := b[8]
	idx := b[7]
	if k == 0 || idx > k {
		return fecPacket{}, errBadPacket
	}
	return fecPacket{
		Flags:      b[1],
		FrameID:    binary.BigEndian.Uint32(b[2:6]),
		GroupID:    b[6],
		Idx:        idx,
		K:          k,
		TotalFrags: binary.BigEndian.Uint16(b[10:12]),
		OrigLen:    binary.BigEndian.Uint16(b[12:14]),
		Payload:    append([]byte(nil), b[fecHdrSize:]...),
	}, nil
}

// encodeFrameFEC chia 1 khung H.264 thành các gói ≤ 1094 byte và sinh thêm gói parity XOR cho mỗi nhóm K mảnh.
// key=true → K=4 (+25% dư thừa bảo vệ I-frame); key=false → K=6 (+16.7% dư thừa cho P-frame).
// Nếu fecGroup > 0 thì dùng đúng giá trị đó.
func encodeFrameFEC(frameID uint32, data []byte, key bool, fecGroup int) [][]byte {
	if len(data) == 0 {
		return nil
	}
	kDef := fecGroup
	if kDef <= 0 {
		if key {
			kDef = 4
		} else {
			kDef = 6
		}
	}
	if kDef > 16 {
		kDef = 16
	}
	// Chia thành các mảnh data kích thước ≤ fecMaxPayload
	total := (len(data) + fecMaxPayload - 1) / fecMaxPayload
	if total > 65000 {
		return nil
	}
	frags := make([][]byte, total)
	for i := 0; i < total; i++ {
		s := i * fecMaxPayload
		e := s + fecMaxPayload
		if e > len(data) {
			e = len(data)
		}
		frags[i] = data[s:e]
	}
	baseFlags := uint8(0)
	if key {
		baseFlags |= fecFlagKey
	}
	out := make([][]byte, 0, total+(total+kDef-1)/kDef)
	gid := uint8(0)
	for off := 0; off < total; off += kDef {
		end := off + kDef
		if end > total {
			end = total
		}
		k := end - off
		maxLen := 0
		for i := off; i < end; i++ {
			if len(frags[i]) > maxLen {
				maxLen = len(frags[i])
			}
		}
		parity := make([]byte, maxLen)
		var lenXOR uint16
		for i := 0; i < k; i++ {
			fg := frags[off+i]
			lenXOR ^= uint16(len(fg))
			for j := 0; j < len(fg); j++ {
				parity[j] ^= fg[j]
			}
			out = append(out, fecPacket{
				FrameID:    frameID,
				GroupID:    gid,
				Idx:        uint8(i),
				K:          uint8(k),
				Flags:      baseFlags,
				TotalFrags: uint16(total),
				OrigLen:    uint16(len(fg)),
				Payload:    fg,
			}.Marshal())
		}
		// Gửi kèm 1 mảnh parity XOR (khôi phục bất kỳ 1 mảnh nào bị mất trong nhóm trong 0ms!)
		out = append(out, fecPacket{
			FrameID:    frameID,
			GroupID:    gid,
			Idx:        uint8(k),
			K:          uint8(k),
			Flags:      baseFlags | fecFlagParity,
			TotalFrags: uint16(total),
			OrigLen:    lenXOR, // XOR của tất cả độ dài → suy ra chính xác độ dài mảnh bị mất!
			Payload:    parity,
		}.Marshal())
		gid++
	}
	return out
}

type fecGroupBuf struct {
	k         int
	data      [][]byte
	gotData   int
	parity    []byte
	parityLen uint16
	hasParity bool
	recovered bool
}

type fecFrameBuf struct {
	frameID    uint32
	key        bool
	totalFrags int
	createdAt  time.Time
	groups     map[uint8]*fecGroupBuf
	done       bool
}

// fecDecoder lắp ghép khung từ các gói UDP/QUIC có thể mất & đảo thứ tự, tự khôi phục bằng XOR-FEC.
type fecDecoder struct {
	maxAge    time.Duration
	frames    map[uint32]*fecFrameBuf
	lastOutID uint32
	Recovered int64 // số gói đã khôi phục thành công nhờ FEC (0ms NACK!)
	Dropped   int64 // số khung cũ bị bỏ quá hạn
}

func newFECDecoder(maxAge time.Duration) *fecDecoder {
	if maxAge <= 0 {
		maxAge = 90 * time.Millisecond
	}
	return &fecDecoder{
		maxAge: maxAge,
		frames: map[uint32]*fecFrameBuf{},
	}
}

// Push nhận 1 gói FEC; nếu khung hoàn chỉnh (trực tiếp hoặc sau khôi phục XOR) trả về (frameID, key, data, true).
func (d *fecDecoder) Push(raw []byte, now time.Time) (uint32, bool, []byte, bool) {
	p, err := unmarshalFEC(raw)
	if err != nil || p.TotalFrags == 0 {
		return 0, false, nil, false
	}
	d.prune(now)
	if d.lastOutID > 0 && p.FrameID <= d.lastOutID {
		return 0, false, nil, false
	}
	fb := d.frames[p.FrameID]
	if fb == nil {
		fb = &fecFrameBuf{
			frameID:    p.FrameID,
			key:        p.Flags&fecFlagKey != 0,
			totalFrags: int(p.TotalFrags),
			createdAt:  now,
			groups:     map[uint8]*fecGroupBuf{},
		}
		d.frames[p.FrameID] = fb
	}
	if fb.done {
		return 0, false, nil, false
	}
	g := fb.groups[p.GroupID]
	if g == nil {
		g = &fecGroupBuf{k: int(p.K), data: make([][]byte, int(p.K))}
		fb.groups[p.GroupID] = g
	}
	if int(p.K) != g.k {
		return 0, false, nil, false
	}
	if p.Flags&fecFlagParity != 0 {
		if !g.hasParity {
			g.parity = p.Payload
			g.parityLen = p.OrigLen
			g.hasParity = true
		}
	} else if int(p.Idx) < g.k && g.data[p.Idx] == nil {
		g.data[p.Idx] = p.Payload
		g.gotData++
	}
	// Thử khôi phục nếu thiếu đúng 1 mảnh data và đã có mảnh parity
	if !g.recovered && g.hasParity && g.gotData == g.k-1 {
		miss := -1
		recLen := g.parityLen
		rec := make([]byte, len(g.parity))
		copy(rec, g.parity)
		for i := 0; i < g.k; i++ {
			if g.data[i] == nil {
				miss = i
				continue
			}
			recLen ^= uint16(len(g.data[i]))
			for j := 0; j < len(g.data[i]) && j < len(rec); j++ {
				rec[j] ^= g.data[i][j]
			}
		}
		if miss >= 0 && int(recLen) <= len(rec) {
			g.data[miss] = rec[:recLen]
			g.gotData++
			g.recovered = true
			d.Recovered++
		}
	}
	// Kiểm tra đã đủ toàn bộ mảnh data của cả khung chưa
	gotTotal := 0
	for _, grp := range fb.groups {
		gotTotal += grp.gotData
	}
	if gotTotal < fb.totalFrags {
		return 0, false, nil, false
	}
	// Ghép theo thứ tự GroupID 0, 1, 2...
	var assembled []byte
	for gid := uint8(0); ; gid++ {
		grp := fb.groups[gid]
		if grp == nil {
			break
		}
		for i := 0; i < grp.k; i++ {
			if grp.data[i] == nil {
				return 0, false, nil, false
			}
			assembled = append(assembled, grp.data[i]...)
		}
	}
	if len(assembled) == 0 {
		return 0, false, nil, false
	}
	fb.done = true
	d.lastOutID = p.FrameID
	// Xoá khung hiện tại và các khung cũ hơn
	for id := range d.frames {
		if id <= p.FrameID {
			delete(d.frames, id)
		}
	}
	return p.FrameID, fb.key, assembled, true
}

func (d *fecDecoder) prune(now time.Time) {
	for id, fb := range d.frames {
		if now.Sub(fb.createdAt) > d.maxAge {
			delete(d.frames, id)
			d.Dropped++
		}
	}
}

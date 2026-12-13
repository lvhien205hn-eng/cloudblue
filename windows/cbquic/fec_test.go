package main

import (
	"bytes"
	"math/rand/v2"
	"testing"
	"time"
)

func TestFECRecoversLossAndReorder(t *testing.T) {
	// Giả lập 1 I-frame 36 KB (34 gói data → 9 nhóm FEC) trên mạng 4G mất gói + đảo thứ tự
	orig := make([]byte, 36*1024+137)
	for i := range orig {
		orig[i] = byte((i*31 + 17) & 0xff)
	}
	pkts := encodeFrameFEC(42, orig, true, 0)
	if len(pkts) == 0 {
		t.Fatal("encodeFrameFEC trả rỗng")
	}
	// Mọi gói phải ≤ 1100 byte (an toàn MTU 1280 4G/5G IPv6/464XLAT)
	for i, p := range pkts {
		if len(p) > 1100 {
			t.Fatalf("gói %d nặng %d byte (> 1100)", i, len(p))
		}
	}
	// Bỏ ĐÚNG 1 gói ngẫu nhiên trong MỖI nhóm 5 gói (4 data + 1 parity) → mất 20% gói!
	rng := rand.New(rand.NewPCG(14, 12))
	var kept [][]byte
	for i := 0; i < len(pkts); {
		p0, _ := unmarshalFEC(pkts[i])
		grpSize := int(p0.K) + 1
		dropIdx := rng.IntN(grpSize)
		for j := 0; j < grpSize && i+j < len(pkts); j++ {
			if j != dropIdx {
				kept = append(kept, pkts[i+j])
			}
		}
		i += grpSize
	}
	// Xáo trộn thứ tự như jitter 4G/5G
	rng.Shuffle(len(kept), func(i, j int) { kept[i], kept[j] = kept[j], kept[i] })

	dec := newFECDecoder(100 * time.Millisecond)
	now := time.Now()
	var out []byte
	var got bool
	var gotKey bool
	for _, p := range kept {
		id, key, data, ok := dec.Push(p, now)
		if ok {
			if id != 42 {
				t.Fatalf("sai frameID: %d", id)
			}
			got = true
			gotKey = key
			out = data
		}
	}
	if !got || !gotKey {
		t.Fatalf("FEC không khôi phục được khung khi mất 1 gói mỗi nhóm (got=%v key=%v recovered=%d)", got, gotKey, dec.Recovered)
	}
	if !bytes.Equal(out, orig) {
		t.Fatalf("dữ liệu sau khôi phục lệch byte (len %d vs %d)", len(out), len(orig))
	}
	if dec.Recovered == 0 {
		t.Fatalf("kỳ vọng dec.Recovered > 0")
	}
	t.Logf("Khôi phục hoàn hảo I-frame %d byte khi mất 20%% gói + đảo thứ tự (0ms NACK, recovered=%d mảnh)", len(orig), dec.Recovered)
}

func TestFECPrunesStaleFrame(t *testing.T) {
	dec := newFECDecoder(80 * time.Millisecond)
	t0 := time.Now()
	f1 := encodeFrameFEC(1, bytes.Repeat([]byte("A"), 8000), false, 4)
	// Chỉ gửi 1 gói của khung 1 → không thể lắp xong
	dec.Push(f1[0], t0)
	// 120 ms sau gửi đủ khung 2 → khung 1 tự bị dọn không chặn khung 2
	f2 := encodeFrameFEC(2, bytes.Repeat([]byte("B"), 3000), false, 4)
	var got2 bool
	for _, p := range f2 {
		if id, _, data, ok := dec.Push(p, t0.Add(120*time.Millisecond)); ok && id == 2 && len(data) == 3000 {
			got2 = true
		}
	}
	if !got2 || dec.Dropped != 1 {
		t.Fatalf("kỳ vọng bỏ khung 1 quá hạn và xuất khung 2 (got2=%v dropped=%d)", got2, dec.Dropped)
	}
}

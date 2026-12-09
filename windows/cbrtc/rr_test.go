package main

import (
	"testing"
	"time"

	"github.com/pion/rtcp"
)

// 10/12a: RTT + mất gói lấy từ Receiver Report của khách (pion v4.2.29 GetStats không có RemoteInboundRTP → trước giờ rtt rỗng, loss = 0).
func TestNtpMidRoundTrip(t *testing.T) {
	t0 := time.Date(2026, 12, 10, 6, 0, 0, 0, time.UTC)
	a, b := ntpMid(t0), ntpMid(t0.Add(500*time.Millisecond))
	if d := b - a; d < 32760 || d > 32776 { // 0,5 giây = 32768 / 65536
		t.Fatalf("0,5 giây phải ~32768 đơn vị, được %d", d)
	}
}

func TestRRRTT(t *testing.T) {
	sent := time.Date(2026, 12, 10, 6, 0, 0, 0, time.UTC)
	lsr := ntpMid(sent)
	dlsr := uint32(65536 / 10) // khách giữ 100 ms rồi mới báo
	now := sent.Add(180 * time.Millisecond)
	ms := rrRTTms(ntpMid(now), lsr, dlsr)
	if ms < 78 || ms > 82 {
		t.Fatalf("RTT phải ~80 ms, được %d", ms)
	}
	if rrRTTms(ntpMid(now), 0, dlsr) != -1 {
		t.Fatal("LSR = 0 (khách chưa nhận SR) → không có RTT")
	}
	if rrRTTms(ntpMid(sent), lsr, 65536) != -1 {
		t.Fatal("DLSR lớn hơn thời gian đã trôi → số âm → bỏ")
	}
	// qua mốc tràn 32 bit giây NTP vẫn đúng
	w := time.Unix(int64(1<<16)-2208988800+(1<<16)*40000-1, 900_000_000)
	if ms := rrRTTms(ntpMid(w.Add(50*time.Millisecond)), ntpMid(w), 0); ms < 48 || ms > 52 {
		t.Fatalf("qua mốc tràn: RTT phải ~50 ms, được %d", ms)
	}
}

func TestOnRR(t *testing.T) {
	ss := newSess(1, nil)
	now := time.Date(2026, 12, 10, 6, 0, 0, 0, time.UTC)
	ss.onRR(&rtcp.ReceiverReport{}, now) // không có khối báo cáo → bỏ qua
	if ss.rrN.Load() != 0 {
		t.Fatal("RR rỗng không được tính")
	}
	ss.onRR(&rtcp.ReceiverReport{Reports: []rtcp.ReceptionReport{{FractionLost: 64, TotalLost: 37,
		LastSenderReport: ntpMid(now.Add(-60 * time.Millisecond)), Delay: 65536 / 50}}}, now)
	if ss.rrN.Load() != 1 || ss.rrLoss.Load() != 64 || ss.rrLost.Load() != 37 {
		t.Fatalf("đọc sai RR: n=%d loss=%d lost=%d", ss.rrN.Load(), ss.rrLoss.Load(), ss.rrLost.Load())
	}
	if r := ss.rrRTT.Load(); r < 38 || r > 42 {
		t.Fatalf("RTT phải ~40 ms (60 − 20), được %d", r)
	}
	ss.onRR(&rtcp.ReceiverReport{Reports: []rtcp.ReceptionReport{{FractionLost: 0}}}, now.Add(time.Second))
	if ss.rrRTT.Load() < 38 || ss.rrLoss.Load() != 0 {
		t.Fatal("RR không có LSR: giữ RTT cũ, cập nhật mất gói")
	}
}

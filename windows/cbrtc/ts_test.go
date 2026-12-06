package main

import (
	"testing"
	"time"
)

// 06/12k: nhãn thời gian RTP sau khoảng nghỉ dài / bộ nén bật lại phải theo đồng hồ thật.
func TestNextTimingWallClockAfterLongGap(t *testing.T) {
	base := time.Date(2026, 12, 6, 21, 0, 0, 0, time.UTC)
	now := base
	old := nowFn
	nowFn = func() time.Time { return now }
	defer func() { nowFn = old }()

	ss := newSess(1, &recTrack{})
	step := func(pts uint64, wall time.Duration) (time.Duration, uint32) {
		now = now.Add(wall)
		return ss.nextTiming(pts)
	}
	if d, ts := step(1_000_000, 0); ts != 0 || d != 16*time.Millisecond {
		t.Fatalf("khung đầu: ts=%d d=%v, muốn 0 / 16ms", ts, d)
	}
	// khung đều 16,667 ms → theo pts
	if d, ts := step(1_016_667, 17*time.Millisecond); ts != 1500 || d != 16667*time.Microsecond {
		t.Fatalf("khung đều: ts=%d d=%v, muốn 1500 / 16.667ms", ts, d)
	}
	// màn đứng yên 3 giây (pts cũng cách 3 giây) → theo đồng hồ thật 3,01 giây (trước: +16 ms = 1440)
	if d, ts := step(4_016_667, 3010*time.Millisecond); ts != 1500+270900 || d != 3010*time.Millisecond {
		t.Fatalf("nghỉ 3 giây: ts=%d d=%v, muốn %d / 3.01s", ts, d, 1500+270900)
	}
	// khoảng pts 1,5 giây (< 2 giây) vẫn theo pts dù đồng hồ lệch
	if d, ts := step(5_516_667, 1400*time.Millisecond); ts != 272400+135000 || d != 1500*time.Millisecond {
		t.Fatalf("nghỉ 1,5 giây: ts=%d d=%v", ts, d)
	}
	// bộ nén bật lại: pts lùi về 0, khung tới sau 40 ms → +40 ms (3600)
	if d, ts := step(0, 40*time.Millisecond); ts != 407400+3600 || d != 40*time.Millisecond {
		t.Fatalf("pts lùi: ts=%d d=%v", ts, d)
	}
	// pts trùng khung trước → 16 ms như cũ (1440)
	if d, ts := step(0, 5*time.Millisecond); ts != 411000+1440 || d != 16*time.Millisecond {
		t.Fatalf("pts trùng: ts=%d d=%v", ts, d)
	}
	// nghỉ 2 giờ → kẹp 10 phút (54.000.000)
	if d, ts := step(7_200_000_000, 2*time.Hour); ts != 412440+54_000_000 || d != 10*time.Minute {
		t.Fatalf("nghỉ 2 giờ: ts=%d d=%v", ts, d)
	}
}

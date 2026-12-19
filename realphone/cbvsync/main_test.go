package main

import "testing"

func TestPanel(t *testing.T) {
	for s, want := range map[string]bool{"a lcdtype=-1 b": false, "lcdtype=0": false, "x lcdtype=8388627 y": true, "lcdtype=0x800023": true, "khong co muc": true, "lcdtype=abc": true} {
		if hasPanel(s) != want {
			t.Errorf("%q: %v", s, !want)
		}
	}
}

func TestMounted(t *testing.T) {
	m := "proc /sys/devices/platform/1.decon_f/vsync proc rw 0 0\nx /y z"
	if !mounted(m, "/sys/devices/platform/1.decon_f/vsync") || mounted(m, "/sys/devices/platform/2.decon_f/vsync") {
		t.Fatal("mounted")
	}
}

func TestSchedule(t *testing.T) {
	var tm, start int64 = 1000, 1000
	n, gaps, run := 0, 0, 0
	for i := 0; i < 20000; i++ {
		k := next(tm, start, &n)
		if (k-tm)%periodNs != 0 {
			t.Fatal("lệch pha")
		}
		if k-tm > periodNs {
			if run < 32 && gaps > 0 {
				t.Fatal("2 khoảng nghỉ trong 32 mẫu")
			}
			gaps++
			run = 0
		} else {
			run++
		}
		tm = k
	}
	if gaps == 0 {
		t.Fatal("không có khoảng nghỉ")
	}
}

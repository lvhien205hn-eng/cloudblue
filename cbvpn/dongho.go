// dongho.go — đồng hồ cho ngăn xếp mạng trong tiến trình. 02/01r5 · #173
//
// Đồng hồ mặc định trên Windows nhảy từng nấc 1–15,6 ms, nên độ trễ của đường ngắn (card mạng ảo ↔ Windows) đo ra đúng bằng 0:
// bản gVisor cũ (dùng cho Server 2012 R2) chia cho 0 khi tính cửa sổ gửi « cubic » → kết nối đứng vĩnh viễn; bản mới thì gửi lại thừa.
// Ở đây: đếm bằng bộ đếm chính xác cao và LUÔN tăng, nên độ trễ đo được không bao giờ bằng 0.
package main

import (
	"sync/atomic"
	"time"

	"gvisor.dev/gvisor/pkg/tcpip"
)

type dongHoMang struct {
	goc  int64 // mốc bộ đếm lúc tạo (ns)
	cuoi int64 // giá trị đã trả gần nhất (ns)
}

func dongHoMoi() *dongHoMang { return &dongHoMang{goc: demNano()} }

func (*dongHoMang) Now() time.Time { return time.Now() }

func (d *dongHoMang) NowMonotonic() tcpip.MonotonicTime {
	n := demNano() - d.goc
	for {
		cu := atomic.LoadInt64(&d.cuoi)
		if n <= cu {
			n = cu + 1
		}
		if atomic.CompareAndSwapInt64(&d.cuoi, cu, n) {
			return tcpip.MonotonicTime{}.Add(time.Duration(n))
		}
	}
}

func (*dongHoMang) AfterFunc(d time.Duration, f func()) tcpip.Timer {
	return &henGio{time.AfterFunc(d, f)}
}

type henGio struct{ t *time.Timer }

func (h *henGio) Stop() bool            { return h.t.Stop() }
func (h *henGio) Reset(d time.Duration) { h.t.Reset(d) }

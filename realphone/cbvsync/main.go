// cbvsync — nhịp quét 60 Hz cho bo máy thật KHÔNG có tấm nền (bo trong Box chạy ROM gốc Samsung).
//
// Không tấm nền → kernel không bao giờ báo vsync → SurfaceFlinger chờ 1 giây mới "Faking VSYNC due to driver stall"
// → cả máy chỉ vẽ ~1–3 khung/giây, chạm xong 0,3–1 giây hình mới đổi (#392, đo thật SM-G965F 19/12/2026).
//
// Cách làm: trình điều khiển hiển thị (composer HAL) chờ POLLPRI trên /sys/devices/platform/<địa chỉ>.decon_f/vsync rồi đọc mốc giờ (ns).
// Kernel có sẵn một tệp cư xử y hệt: /proc/sys/kernel/domainname (ghi vào là đánh thức bên chờ; Android không dùng tên miền NIS này).
// → gắn (bind) tệp đó đè lên tệp vsync, rồi ghi mốc giờ mới mỗi 16,67 ms. Không FUSE, không sửa phân vùng: chương trình chết thì bên
// chờ chỉ đứng chờ như khi chưa có, không treo máy.
//
//	cbvsync -check   in "PANEL=0|1 NODE=<tệp>" rồi thoát
//	cbvsync -mount   chỉ gắn tệp (post-fs-data, trước khi composer mở tệp)
//	cbvsync -run     phát nhịp (chạy nền)
package main

import (
	"os"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"unsafe"
)

const (
	version  = "19.12v2"
	src      = "/proc/sys/kernel/domainname"
	periodNs = 16666667
	warmNs   = 120 * 1000000000 // 2 phút đầu phát liên tục (Android học nhịp lúc khởi động)
	burst    = 64               // sau đó mỗi đợt 64 nhịp liền (Android chỉ giữ 32 mẫu → mỗi lần học dính tối đa 1 khoảng nghỉ, tự bỏ)
	restNs   = 8 * 1000000000   // rồi nghỉ 8 giây: Android đã tự chạy theo nhịp đã học, chỉ cần nhắc lại sau khi bật / tắt màn
)

func mono() int64 {
	var ts syscall.Timespec
	syscall.RawSyscall(syscall.SYS_CLOCK_GETTIME, 1, uintptr(unsafe.Pointer(&ts)), 0)
	return int64(ts.Sec)*1e9 + int64(ts.Nsec)
}

func sleepTo(t int64) {
	ts := syscall.Timespec{Sec: t / 1e9, Nsec: t % 1e9}
	for {
		if _, _, e := syscall.Syscall6(syscall.SYS_CLOCK_NANOSLEEP, 1, 1, uintptr(unsafe.Pointer(&ts)), 0, 0, 0); e != syscall.EINTR {
			return
		}
	}
}

// hasPanel: kernel Samsung ghi lcdtype=<mã tấm nền>; không gắn tấm nền thì ≤ 0. Không thấy / không đọc được mục này → coi như CÓ (không đụng).
func hasPanel(cmdline string) bool {
	for _, w := range strings.Fields(cmdline) {
		if strings.HasPrefix(w, "lcdtype=") {
			v, err := strconv.ParseInt(w[8:], 0, 64)
			return err != nil || v > 0
		}
	}
	return true
}

func findNode(dir string) string {
	d, err := os.Open(dir)
	if err != nil {
		return ""
	}
	defer d.Close()
	names, _ := d.Readdirnames(-1)
	for _, n := range names {
		if strings.HasSuffix(n, ".decon_f") {
			p := dir + "/" + n + "/vsync"
			if _, err := os.Stat(p); err == nil {
				return p
			}
		}
	}
	return ""
}

func mounted(mounts, node string) bool {
	for _, l := range strings.Split(mounts, "\n") {
		f := strings.Fields(l)
		if len(f) > 1 && f[1] == node {
			return true
		}
	}
	return false
}

// next: mốc nhịp kế tiếp sau t (giữ pha) theo lịch: 2 phút đầu liên tục, sau đó từng đợt `burst` nhịp rồi nghỉ.
func next(t, start int64, n *int) int64 {
	t += periodNs
	if t-start < warmNs {
		return t
	}
	*n++
	if *n >= burst {
		*n = 0
		t += restNs / periodNs * periodNs
	}
	return t
}

func run() {
	runtime.LockOSThread()
	syscall.Setpriority(syscall.PRIO_PROCESS, 0, -8)
	fd, err := syscall.Open(src, syscall.O_WRONLY|syscall.O_CLOEXEC, 0)
	if err != nil {
		println("cbvsync: mo", src, err.Error())
		os.Exit(1)
	}
	t := mono()
	start, n := t, 0
	var b [24]byte
	for {
		t = next(t, start, &n)
		if now := mono(); now > t+20*periodNs {
			t += (now - t) / periodNs * periodNs // vừa ngủ sâu dậy → nhảy tới hiện tại, giữ pha
		}
		sleepTo(t)
		syscall.Pwrite(fd, strconv.AppendInt(b[:0], t, 10), 0)
	}
}

func main() {
	cl, _ := os.ReadFile("/proc/cmdline")
	nd := findNode("/sys/devices/platform")
	none := nd != "" && !hasPanel(string(cl))
	mode := ""
	if len(os.Args) > 1 {
		mode = os.Args[1]
	}
	switch {
	case mode == "-check":
		p := "1"
		if none {
			p = "0"
		}
		os.Stdout.WriteString("cbvsync " + version + " PANEL=" + p + " NODE=" + nd + "\n")
	case !none:
		os.Stdout.WriteString("cbvsync " + version + ": khong can\n")
	case mode == "-mount":
		mt, _ := os.ReadFile("/proc/self/mounts")
		if mounted(string(mt), nd) {
			os.Stdout.WriteString("cbvsync: da gan san\n")
			return
		}
		if err := syscall.Mount(src, nd, "", syscall.MS_BIND, ""); err != nil {
			os.Stdout.WriteString("cbvsync: mount: " + err.Error() + "\n")
			os.Exit(1)
		}
		os.Stdout.WriteString("cbvsync " + version + ": gan " + nd + "\n")
	case mode == "-run":
		run()
	}
}

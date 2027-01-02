package main

import (
	"time"
	"unsafe"

	"golang.org/x/sys/windows"
)

var (
	dhKernel = windows.NewLazySystemDLL("kernel32.dll")
	dhDem    = dhKernel.NewProc("QueryPerformanceCounter")
	dhTanSo  = dhKernel.NewProc("QueryPerformanceFrequency")
	dhHz     = func() int64 {
		var f int64
		if r, _, _ := dhTanSo.Call(uintptr(unsafe.Pointer(&f))); r == 0 {
			return 0
		}
		return f
	}()
	dhGoc = time.Now()
)

// demNano = bộ đếm chính xác cao, đổi ra nano giây.
func demNano() int64 {
	var c int64
	if dhHz <= 0 {
		return int64(time.Since(dhGoc))
	}
	if r, _, _ := dhDem.Call(uintptr(unsafe.Pointer(&c))); r == 0 {
		return int64(time.Since(dhGoc))
	}
	return c/dhHz*1e9 + c%dhHz*1e9/dhHz
}

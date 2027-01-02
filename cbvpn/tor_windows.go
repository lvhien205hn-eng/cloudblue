// tor_windows.go — chạy tiến trình Tor ẩn cửa sổ và tự chết theo cbvpn trên Windows.
// 02/01r5 · #173
//go:build windows

package main

import (
	"os/exec"
	"sync"
	"syscall"
	"unsafe"
)

const (
	torCreateNoWindow           = 0x08000000
	torJobObjExtLimitInfo       = 9
	torJobLimitKillOnJobClose   = 0x00002000
	torProcSetQuotaAndTerminate = 0x0100 | 0x0001
)

var (
	torK32             = syscall.NewLazyDLL("kernel32.dll")
	torCreateJobObj    = torK32.NewProc("CreateJobObjectW")
	torSetInfoJobObj   = torK32.NewProc("SetInformationJobObject")
	torAssignProcToJob = torK32.NewProc("AssignProcessToJobObject")

	torJobOnce sync.Once
	torJobH    syscall.Handle
)

type torJobBasicLimit struct {
	PerProcessUserTimeLimit int64
	PerJobUserTimeLimit     int64
	LimitFlags              uint32
	MinimumWorkingSetSize   uintptr
	MaximumWorkingSetSize   uintptr
	ActiveProcessLimit      uint32
	Affinity                uintptr
	PriorityClass           uint32
	SchedulingClass         uint32
}

type torIOCounters struct {
	ReadOperationCount  uint64
	WriteOperationCount uint64
	OtherOperationCount uint64
	ReadTransferCount   uint64
	WriteTransferCount  uint64
	OtherTransferCount  uint64
}

type torJobExtLimit struct {
	BasicLimitInformation torJobBasicLimit
	IoInfo                torIOCounters
	ProcessMemoryLimit    uintptr
	JobMemoryLimit        uintptr
	PeakProcessMemoryUsed uintptr
	PeakJobMemoryUsed     uintptr
}

func torDatThuocTinh(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{
		HideWindow:    true,
		CreationFlags: torCreateNoWindow,
	}
}

func torLayJob() syscall.Handle {
	torJobOnce.Do(func() {
		h, _, _ := torCreateJobObj.Call(0, 0)
		if h == 0 {
			return
		}
		var info torJobExtLimit
		info.BasicLimitInformation.LimitFlags = torJobLimitKillOnJobClose
		r, _, _ := torSetInfoJobObj.Call(h, torJobObjExtLimitInfo, uintptr(unsafe.Pointer(&info)), unsafe.Sizeof(info))
		if r == 0 {
			_ = syscall.CloseHandle(syscall.Handle(h))
			return
		}
		torJobH = syscall.Handle(h)
	})
	return torJobH
}

func torGanJob(cmd *exec.Cmd) {
	if cmd == nil || cmd.Process == nil {
		return
	}
	jh := torLayJob()
	if jh == 0 {
		return
	}
	ph, err := syscall.OpenProcess(torProcSetQuotaAndTerminate, false, uint32(cmd.Process.Pid))
	if err != nil {
		return
	}
	defer syscall.CloseHandle(ph)
	_, _, _ = torAssignProcToJob.Call(uintptr(jh), uintptr(ph))
}

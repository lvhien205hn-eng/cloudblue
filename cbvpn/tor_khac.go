// tor_khac.go — chạy tiến trình Tor và tự chết theo cbvpn trên hệ khác Windows.
// 02/01r5 · #173
//go:build !windows

package main

import (
	"os/exec"
	"syscall"
)

func torDatThuocTinh(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{
		Pdeathsig: syscall.SIGTERM,
	}
}

func torGanJob(cmd *exec.Cmd) {}

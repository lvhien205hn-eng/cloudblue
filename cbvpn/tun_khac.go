// tun_khac.go — bản rút gọn cho hệ điều hành không phải Windows để vẫn biên dịch được.
// 02/01r5 · #173
//go:build !windows

package main

import (
	"fmt"
	"os"
)

func lenhTun(_ []string) {
	fmt.Fprintln(os.Stderr, "chế độ tun chỉ chạy trên Windows")
	os.Exit(2)
}

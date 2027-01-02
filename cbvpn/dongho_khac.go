//go:build !windows

package main

import "time"

var dhGoc = time.Now()

func demNano() int64 { return int64(time.Since(dhGoc)) }

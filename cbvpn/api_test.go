package main

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func timCongRanh(t *testing.T) string {
	t.Helper()
	ln, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	addr := ln.Addr().String()
	_ = ln.Close()
	return addr
}

func goiAPI(t *testing.T, base, khoa, method, path string, body any) (int, map[string]any, string) {
	t.Helper()
	var r io.Reader
	if body != nil {
		b, err := json.Marshal(body)
		if err != nil {
			t.Fatal(err)
		}
		r = bytes.NewReader(b)
	}
	req, err := http.NewRequest(method, "http://"+base+path, r)
	if err != nil {
		t.Fatal(err)
	}
	if khoa != "" {
		req.Header.Set("X-Khoa", khoa)
	}
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	raw, err := io.ReadAll(resp.Body)
	if err != nil {
		t.Fatal(err)
	}
	var m map[string]any
	_ = json.Unmarshal(raw, &m)
	return resp.StatusCode, m, string(raw)
}

func TestAPIVaChayVoiNguonGia(t *testing.T) {
	echoAddr, stopEcho := startEchoServer(t)
	defer stopEcho()
	ng := nguonGiaMoi(echoAddr)
	defer ng.Close()

	apiAddr := timCongRanh(t)
	socksAddr := timCongRanh(t)
	khoa := "khoa_bi_mat_kiem_thu_1234567890"
	dir := t.TempDir()

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	doneCh := make(chan error, 1)
	go func() {
		doneCh <- chayVoi(ctx, Conf{
			Khoa:     khoa,
			Socks:    []string{socksAddr},
			API:      apiAddr,
			Dir:      dir,
			MoiHam:   3,
			ToiDaHam: 10,
		}, ng)
	}()

	// Chờ API sẵn sàng.
	deadline := time.Now().Add(4 * time.Second)
	for time.Now().Before(deadline) {
		c, err := net.DialTimeout("tcp", apiAddr, 100*time.Millisecond)
		if err == nil {
			c.Close()
			break
		}
		time.Sleep(25 * time.Millisecond)
	}

	// 1) Sai khoá → 403; đường lạ → 404.
	code, m, _ := goiAPI(t, apiAddr, "sai_khoa", "GET", "/tt", nil)
	if code != 403 || m["ok"] != false {
		t.Fatalf("sai khoá phải trả 403, nhận %d %v", code, m)
	}
	code, _, _ = goiAPI(t, apiAddr, khoa, "GET", "/khong_co", nil)
	if code != 404 {
		t.Fatalf("đường lạ phải trả 404, nhận %d", code)
	}

	// 2) GET /tt và GET /nuoc (xếp nhanh trước).
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/tt", nil)
	if code != 200 || m["ok"] != true || m["ver"] != VER {
		t.Fatalf("GET /tt sai: %d %v", code, m)
	}
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/nuoc", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("GET /nuoc sai: %d %v", code, m)
	}
	nuocList := m["nuoc"].([]any)
	if len(nuocList) < 3 {
		t.Fatalf("thiếu danh sách nước: %v", nuocList)
	}
	dau := nuocList[0].(map[string]any)
	if dau["loai"] != "nhanh" {
		t.Fatalf("nước nhanh phải xếp trước: %v", nuocList)
	}

	// 3) GET /may?ten=chua_co → on=false, trang="tat".
	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/may?ten=chua_co", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("GET /may sai: %d %v", code, m)
	}
	mayChua := m["may"].(map[string]any)
	if mayChua["on"] != false || mayChua["trang"] != "tat" {
		t.Fatalf("máy chưa có trả sai: %v", mayChua)
	}

	// 4) POST /dat → kiểm tra SOCKS5 hoạt động thật.
	code, m, raw := goiAPI(t, apiAddr, khoa, "POST", "/dat", map[string]any{
		"may":  "phone1",
		"mk":   "pass_phone_123",
		"cc":   "JP",
		"xoay": "phien",
		"ngat": true,
	})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /dat lỗi: %d %s", code, raw)
	}
	c, rep, err := socksDial(socksAddr, "phone1", "pass_phone_123", 0x01, []byte{198, 51, 100, 10}, 80)
	if err != nil || rep != 0x00 {
		t.Fatalf("SOCKS5 qua chayVoi lỗi: rep=%#x err=%v", rep, err)
	}
	_, _ = c.Write([]byte("hello"))
	var buf [5]byte
	if _, err := io.ReadFull(c, buf[:]); err != nil || string(buf[:]) != "hello" {
		t.Fatalf("SOCKS5 echo lỗi: %v %q", err, string(buf[:]))
	}
	c.Close()

	// 5) POST /cai, POST /doi, POST /mo, GET /may, POST /bo.
	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/cai", map[string]any{
		"may":  "phone1",
		"xoay": "giu",
		"ngat": false,
	})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /cai lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/doi", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /doi lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/mo", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true || m["xoay"] != false {
		t.Fatalf("POST /mo lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "GET", "/may", nil)
	if code != 200 || m["ok"] != true || len(m["ds"].([]any)) != 1 {
		t.Fatalf("GET /may ds lỗi: %d %v", code, m)
	}

	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/bo", map[string]any{"may": "phone1"})
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /bo lỗi: %d %v", code, m)
	}

	// 6) POST /tat → tắt êm.
	code, m, _ = goiAPI(t, apiAddr, khoa, "POST", "/tat", nil)
	if code != 200 || m["ok"] != true {
		t.Fatalf("POST /tat lỗi: %d %v", code, m)
	}
	select {
	case err := <-doneCh:
		if err != nil {
			t.Fatalf("chayVoi thoát có lỗi: %v", err)
		}
	case <-time.After(4 * time.Second):
		t.Fatal("POST /tat không tắt chayVoi trong 4 giây")
	}
}

func TestConfVaNhatKyCat1MB(t *testing.T) {
	// Kiểm tra conf không hợp lệ.
	c1 := Conf{Khoa: "ngan", API: "127.0.0.1:12098", Socks: []string{"127.0.0.1:12099"}}
	if err := kiemConf(&c1); err == nil {
		t.Fatal("khoa < 24 phải báo lỗi")
	}
	c2 := Conf{Khoa: strings.Repeat("a", 24), API: "127.0.0.1:12098", Socks: []string{"0.0.0.0:12099"}}
	if err := kiemConf(&c2); err == nil {
		t.Fatal("socks 0.0.0.0 không có mo_lan phải báo lỗi")
	}
	c2.MoLan = true
	if err := kiemConf(&c2); err != nil {
		t.Fatalf("socks 0.0.0.0 có mo_lan phải hợp lệ: %v", err)
	}

	// Kiểm tra cắt nhật ký ở 1 MB (giữ 1 tệp cũ .1).
	dir := t.TempDir()
	nk := nhatKyMoi(dir)
	nk.max = 256
	for i := 0; i < 20; i++ {
		nk.Log("dong log thu %d voi noi dung dai de vuot nguong cat", i)
	}
	nk.Close()

	if _, err := os.Stat(filepath.Join(dir, "cbvpn.log")); err != nil {
		t.Fatalf("thiếu cbvpn.log: %v", err)
	}
	if _, err := os.Stat(filepath.Join(dir, "cbvpn.log.1")); err != nil {
		t.Fatalf("thiếu tệp xoay vòng cbvpn.log.1: %v", err)
	}
}

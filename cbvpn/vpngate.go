// vpngate.go — danh sách máy VPN Gate (Đại học Tsukuba, Nhật): miễn phí, không cần đăng ký, máy do tình nguyện viên khắp nơi góp.
package main

import (
	"context"
	"encoding/base64"
	"encoding/csv"
	"io"
	"net"
	"strconv"
	"strings"
)

type vgMay struct {
	Ten   string
	IP    string
	CC    string
	Nuoc  string
	Diem  int64
	Ping  int
	Mbps  float64
	Phien int
	B64   string
	Conf  *OvConf
}

func docCSV(s string) []*vgMay {
	var out []*vgMay
	r := csv.NewReader(strings.NewReader(s))
	r.FieldsPerRecord = -1
	r.LazyQuotes = true
	for {
		f, err := r.Read()
		if err == io.EOF {
			break
		}
		if err != nil || len(f) < 15 || strings.HasPrefix(f[0], "*") || strings.HasPrefix(f[0], "#") {
			continue
		}
		cc := strings.ToUpper(strings.TrimSpace(f[6]))
		if len(cc) != 2 || net.ParseIP(f[1]) == nil {
			continue
		}
		b64 := strings.TrimSpace(f[14])
		raw, err := base64.StdEncoding.DecodeString(b64)
		if err != nil {
			continue
		}
		c, err := parseOvpn(string(raw))
		if err != nil {
			continue
		}
		c.Host = f[1] // chỉ tin IP trong danh sách, không tin địa chỉ lạ ghi trong tệp
		m := &vgMay{Ten: f[0], IP: f[1], CC: cc, Nuoc: f[5], B64: b64, Conf: c}
		m.Diem, _ = strconv.ParseInt(f[2], 10, 64)
		m.Ping, _ = strconv.Atoi(f[3])
		sp, _ := strconv.ParseInt(f[4], 10, 64)
		m.Mbps = float64(sp) / 1e6
		m.Phien, _ = strconv.Atoi(f[7])
		out = append(out, m)
	}
	return out
}

// Ham = 1 đường VPN đang mở (OpenVPN + mạng trong tiến trình).
type Ham struct {
	ov  *ovConn
	net *vnet
}

func (h *Ham) Close() {
	h.ov.Close()
	h.net.Close()
}

func moHam(ctx context.Context, c *OvConf) (*Ham, error) {
	o, err := dialOvpn(ctx, c, nil)
	if err != nil {
		return nil, err
	}
	v, err := newVnet(o.push.IP, o.push.DNS, 1380, o.sendData)
	if err != nil {
		o.Close()
		return nil, err
	}
	o.recv = v.in
	return &Ham{o, v}, nil
}

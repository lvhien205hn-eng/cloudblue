// thu.go — lệnh « cbvpn thu »: nối thử hàng loạt máy VPN, in mỗi máy 1 dòng JSON (nước thật, IP ra, trễ, tốc độ).
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"math"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"
)

type KetQuaThu struct {
	Ten   string  `json:"ten"`
	CC    string  `json:"cc"`
	Proto string  `json:"proto"`
	OK    bool    `json:"ok"`
	Loc   string  `json:"loc,omitempty"`
	IP    string  `json:"ip,omitempty"`
	Noi   int     `json:"noi_ms"`
	Ms    int     `json:"ms,omitempty"`
	Mbps  float64 `json:"mbps,omitempty"`
	Loi   string  `json:"loi,omitempty"`
}

func httpVia(dial func(ctx context.Context, host string, port uint16) (net.Conn, error)) *http.Client {
	return &http.Client{Transport: &http.Transport{DisableKeepAlives: false, TLSHandshakeTimeout: 10 * time.Second,
		DialContext: func(ctx context.Context, _, addr string) (net.Conn, error) {
			h, ps, err := net.SplitHostPort(addr)
			if err != nil {
				return nil, err
			}
			var p uint16
			if _, err = fmt.Sscan(ps, &p); err != nil {
				return nil, err
			}
			return dial(ctx, h, p)
		}}}
}

// traceVia hỏi Cloudflare « IP ra là gì, nước nào ».
func traceVia(ctx context.Context, cl *http.Client) (ip, loc string, err error) {
	rq, _ := http.NewRequestWithContext(ctx, "GET", "https://www.cloudflare.com/cdn-cgi/trace", nil)
	r, err := cl.Do(rq)
	if err != nil {
		return "", "", err
	}
	defer r.Body.Close()
	b, err := io.ReadAll(io.LimitReader(r.Body, 8192))
	if err != nil {
		return "", "", err
	}
	for _, l := range strings.Split(string(b), "\n") {
		if v, ok := strings.CutPrefix(l, "ip="); ok {
			ip = v
		}
		if v, ok := strings.CutPrefix(l, "loc="); ok {
			loc = v
		}
	}
	if ip == "" {
		err = fmt.Errorf("trang kiểm IP trả lời lạ (%d)", r.StatusCode)
	}
	return
}

func thuMot(m *vgMay, tai int) KetQuaThu {
	k := KetQuaThu{Ten: m.Ten, CC: m.CC, Proto: m.Conf.Proto}
	ctx, cancel := context.WithTimeout(context.Background(), 25*time.Second)
	defer cancel()
	t0 := time.Now()
	h, err := moHam(ctx, m.Conf)
	k.Noi = int(time.Since(t0).Milliseconds())
	if err != nil {
		k.Loi = err.Error()
		return k
	}
	defer h.Close()
	cl := httpVia(h.net.Dial)
	defer cl.CloseIdleConnections()
	if k.IP, k.Loc, err = traceVia(ctx, cl); err != nil {
		k.Loi = "trace: " + err.Error()
		return k
	}
	t1 := time.Now()
	if _, _, err = traceVia(ctx, cl); err == nil {
		k.Ms = int(time.Since(t1).Milliseconds())
	}
	k.OK = true
	if tai > 0 {
		c2, cc := context.WithTimeout(context.Background(), 12*time.Second)
		defer cc()
		rq, _ := http.NewRequestWithContext(c2, "GET", fmt.Sprintf("https://speed.cloudflare.com/__down?bytes=%d", tai), nil)
		if r, err := cl.Do(rq); err == nil {
			t2 := time.Now()
			n, _ := io.Copy(io.Discard, r.Body)
			r.Body.Close()
			k.Mbps = float64(int(float64(n)*8/time.Since(t2).Seconds()/1e5)) / 10
		}
	}
	return k
}

func lenhThu(csv string, cc string, song, toi, tai int) {
	b, err := os.ReadFile(csv)
	if err != nil {
		fmt.Println(err)
		os.Exit(2)
	}
	ds := docCSV(string(b))
	var wg sync.WaitGroup
	sem := make(chan struct{}, song)
	var mu sync.Mutex
	n := 0
	for _, m := range ds {
		if cc != "" && m.CC != cc {
			continue
		}
		if n++; toi > 0 && n > toi {
			break
		}
		m := m
		wg.Add(1)
		go func() {
			defer wg.Done()
			sem <- struct{}{}
			defer func() { <-sem }()
			k := thuMot(m, tai)
			j, _ := json.Marshal(k)
			mu.Lock()
			fmt.Println(string(j))
			mu.Unlock()
		}()
	}
	wg.Wait()
}

type ngKetQuaThuNuoc struct {
	Loai string  `json:"loai,omitempty"`
	IP   string  `json:"ip,omitempty"`
	CC   string  `json:"cc"`
	Ms   int     `json:"ms,omitempty"`
	MoS  float64 `json:"mo_s"`
	Mbps float64 `json:"mbps,omitempty"`
	Loi  string  `json:"loi,omitempty"`
}

func ngCheIP(ip string) string {
	p := strings.Split(ip, ".")
	if len(p) == 4 {
		return p[0] + "." + p[1] + ".x.x"
	}
	if strings.Contains(ip, ":") {
		parts := strings.Split(ip, ":")
		if len(parts) > 2 {
			return parts[0] + ":" + parts[1] + ":x:x"
		}
	}
	return ip
}

// lenhThuNuoc chạy thử mở đường ra thật cho danh sách nước và đo tốc độ tải 3 MB.
func lenhThuNuoc(args []string) {
	f := flag.NewFlagSet("thu-nuoc", flag.ContinueOnError)
	ccFlag := f.String("cc", "JP,KR,US,DE", "danh sách mã nước cách nhau bằng dấu phẩy")
	torFlag := f.String("tor", "", "đường dẫn tor.exe")
	dirFlag := f.String("dir", "", "thư mục dữ liệu")
	if err := f.Parse(args); err != nil {
		return
	}
	ng := nguonMoi(NguonConf{
		Dir:      *dirFlag,
		Tor:      *torFlag,
		VPNGate:  true,
		TorOn:    *torFlag != "",
		ToiDaTor: 12,
	}, func(format string, a ...any) {
		fmt.Fprintf(os.Stderr, "[cbvpn] "+format+"\n", a...)
	})
	defer ng.Close()

	cTai, huyTai := context.WithTimeout(context.Background(), 35*time.Second)
	ng.LamMoi(cTai, false)
	huyTai()

	for _, raw := range strings.Split(*ccFlag, ",") {
		cc := strings.ToUpper(strings.TrimSpace(raw))
		if cc == "" {
			continue
		}
		kq := ngKetQuaThuNuoc{CC: cc}
		t0 := time.Now()
		cMo, huyMo := context.WithTimeout(context.Background(), 75*time.Second)
		lr, err := ng.Mo(cMo, cc, nil)
		huyMo()
		kq.MoS = math.Round(time.Since(t0).Seconds()*100) / 100
		if err != nil {
			kq.Loi = err.Error()
		} else {
			tt := lr.TT()
			kq.Loai = tt.Loai
			kq.IP = ngCheIP(tt.IP)
			kq.Ms = tt.Ms
			cl := httpVia(lr.Dial)
			cDown, huyDown := context.WithTimeout(context.Background(), 25*time.Second)
			rq, _ := http.NewRequestWithContext(cDown, "GET", "https://speed.cloudflare.com/__down?bytes=3000000", nil)
			if r, err2 := cl.Do(rq); err2 == nil {
				t2 := time.Now()
				n, _ := io.Copy(io.Discard, r.Body)
				_ = r.Body.Close()
				dur := time.Since(t2).Seconds()
				if dur > 0 && n > 0 {
					kq.Mbps = math.Round(float64(n)*8/dur/1e5) / 10
				}
			}
			huyDown()
			cl.CloseIdleConnections()
			lr.Close()
		}
		j, _ := json.Marshal(kq)
		fmt.Println(string(j))
	}
}

// api.go — máy chủ HTTP/1.1 JSON điều khiển cbvpn (02/01r5 · #173).
package main

import (
	"bytes"
	"context"
	"crypto/subtle"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"os"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

const apiMaxBody = 16 * 1024

type apiServer struct {
	khoa       []byte
	ql         *QuanLy
	be         *Be
	nguon      Nguon
	batDau     time.Time
	onTat      func()
	onLamMoi   func()
	layLucTai  func() int64
	layNghe    func() []string
	taiDauXong <-chan struct{}
	choTaiDau  time.Duration
	lastAPI    int64 // unix nano lần gọi API gần nhất
	muTai      sync.Mutex
}

func apiMoi(khoa string, ql *QuanLy, be *Be, ng Nguon, onTat, onLamMoi func(), layLucTai func() int64) *apiServer {
	return &apiServer{
		khoa:      []byte(khoa),
		ql:        ql,
		be:        be,
		nguon:     ng,
		batDau:    time.Now(),
		onTat:     onTat,
		onLamMoi:  onLamMoi,
		layLucTai: layLucTai,
		choTaiDau: 8 * time.Second,
		lastAPI:   time.Now().UnixNano(),
	}
}

func (a *apiServer) lanGoiCuoi() time.Time {
	return time.Unix(0, atomic.LoadInt64(&a.lastAPI))
}

func (a *apiServer) httpServer() *http.Server {
	return &http.Server{
		Handler:           a,
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		IdleTimeout:       60 * time.Second,
		MaxHeaderBytes:    16 * 1024,
	}
}

func (a *apiServer) ServeHTTP(w http.ResponseWriter, r *http.Request) {
	// Kiểm tra khoá truy cập theo hằng thời gian.
	k := r.Header.Get("X-Khoa")
	if len(k) == 0 || subtle.ConstantTimeCompare([]byte(k), a.khoa) != 1 {
		ghiJSON(w, http.StatusForbidden, map[string]any{
			"ok":  false,
			"ma":  "sai_mk",
			"loi": "Sai khoá truy cập.",
		})
		return
	}

	atomic.StoreInt64(&a.lastAPI, time.Now().UnixNano())

	switch r.URL.Path {
	case "/tt":
		if r.Method != http.MethodGet {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyTT(w)
	case "/nuoc":
		if r.Method != http.MethodGet {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyNuoc(w, r)
	case "/may":
		if r.Method != http.MethodGet {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyMay(w, r)
	case "/dat":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyDat(w, r)
	case "/cai":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyCai(w, r)
	case "/doi":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyDoi(w, r)
	case "/mo":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyMo(w, r)
	case "/bo":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyBo(w, r)
	case "/tat":
		if r.Method != http.MethodPost {
			ghiLoi(w, http.StatusMethodNotAllowed, loiMa("sai_yc", "Phương thức không hợp lệ."))
			return
		}
		a.xuLyTat(w)
	default:
		ghiJSON(w, http.StatusNotFound, map[string]any{
			"ok":  false,
			"ma":  "sai_yc",
			"loi": "Đường dẫn không tồn tại.",
		})
	}
}

func (a *apiServer) xuLyTT(w http.ResponseWriter) {
	var nguonTT map[string]any
	if a.nguon != nil {
		nguonTT = a.nguon.TT()
	}
	if nguonTT == nil {
		nguonTT = map[string]any{}
	}
	nghe := []string{}
	if a.layNghe != nil {
		if ds := a.layNghe(); ds != nil {
			nghe = ds
		}
	}
	ghiJSON(w, http.StatusOK, map[string]any{
		"ok":    true,
		"ver":   VER,
		"chay":  int64(time.Since(a.batDau).Seconds()),
		"may":   a.ql.SoMay(),
		"ham":   a.be.SoHam(),
		"nghe":  nghe,
		"pid":   os.Getpid(),
		"nguon": nguonTT,
	})
}

func (a *apiServer) xuLyNuoc(w http.ResponseWriter, r *http.Request) {
	var t int64
	if a.layLucTai != nil {
		t = a.layLucTai()
	}
	// Nếu danh sách cũ quá 20 phút → tải ngầm.
	if a.onLamMoi != nil && (t == 0 || time.Since(time.Unix(t, 0)) > 20*time.Minute) {
		go a.onLamMoi()
	}
	var ds []NuocTT
	if a.nguon != nil {
		raw := a.nguon.Nuoc()
		ds = append(ds, raw...)
	}
	// Nếu danh sách còn rỗng và đang tải lần đầu → chờ tối đa choTaiDau (8 giây) cho tải xong rồi mới trả.
	if len(ds) == 0 && t == 0 && a.choTaiDau > 0 && (a.taiDauXong != nil || a.onLamMoi != nil) {
		if a.taiDauXong != nil {
			tm := time.NewTimer(a.choTaiDau)
			select {
			case <-a.taiDauXong:
				tm.Stop()
			case <-tm.C:
			case <-r.Context().Done():
				tm.Stop()
				return
			}
		} else {
			han := time.NewTimer(a.choTaiDau)
			tk := time.NewTicker(40 * time.Millisecond)
			choXong := false
			for !choXong {
				select {
				case <-han.C:
					choXong = true
				case <-r.Context().Done():
					han.Stop()
					tk.Stop()
					return
				case <-tk.C:
					if a.layLucTai != nil && a.layLucTai() != 0 {
						choXong = true
					} else if a.nguon != nil && len(a.nguon.Nuoc()) > 0 {
						choXong = true
					}
				}
			}
			han.Stop()
			tk.Stop()
		}
		if a.layLucTai != nil {
			t = a.layLucTai()
		}
		ds = nil
		if a.nguon != nil {
			raw := a.nguon.Nuoc()
			ds = append(ds, raw...)
		}
	}
	if ds == nil {
		ds = []NuocTT{}
	}
	// Xếp nước nhanh trước, nước chậm sau.
	sort.Slice(ds, func(i, j int) bool {
		ni := ds[i].Loai == "nhanh"
		nj := ds[j].Loai == "nhanh"
		if ni != nj {
			return ni
		}
		if ds[i].VPN != ds[j].VPN {
			return ds[i].VPN > ds[j].VPN
		}
		return ds[i].CC < ds[j].CC
	})
	ghiJSON(w, http.StatusOK, map[string]any{
		"ok":   true,
		"t":    t,
		"nuoc": ds,
	})
}

func (a *apiServer) xuLyMay(w http.ResponseWriter, r *http.Request) {
	if r.URL.Query().Has("ten") {
		ten := r.URL.Query().Get("ten")
		ghiJSON(w, http.StatusOK, map[string]any{
			"ok":  true,
			"may": a.ql.TTMay(ten),
		})
		return
	}
	ds := a.ql.DS()
	if ds == nil {
		ds = []TTMay{}
	}
	ghiJSON(w, http.StatusOK, map[string]any{
		"ok": true,
		"ds": ds,
	})
}

func (a *apiServer) xuLyDat(w http.ResponseWriter, r *http.Request) {
	var req DatReq
	if err := docJSON(r, &req); err != nil {
		ghiLoi(w, http.StatusBadRequest, err)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 45*time.Second)
	defer cancel()
	tt, err := a.ql.Dat(ctx, req)
	if err != nil {
		ghiLoi(w, http.StatusOK, err)
		return
	}
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true, "may": tt})
}

func (a *apiServer) xuLyCai(w http.ResponseWriter, r *http.Request) {
	var req CaiReq
	if err := docJSON(r, &req); err != nil {
		ghiLoi(w, http.StatusBadRequest, err)
		return
	}
	tt, err := a.ql.Cai(req)
	if err != nil {
		ghiLoi(w, http.StatusOK, err)
		return
	}
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true, "may": tt})
}

func (a *apiServer) xuLyDoi(w http.ResponseWriter, r *http.Request) {
	var req struct {
		May string `json:"may"`
	}
	if err := docJSON(r, &req); err != nil {
		ghiLoi(w, http.StatusBadRequest, err)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 45*time.Second)
	defer cancel()
	tt, err := a.ql.Doi(ctx, req.May)
	if err != nil {
		ghiLoi(w, http.StatusOK, err)
		return
	}
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true, "may": tt})
}

func (a *apiServer) xuLyMo(w http.ResponseWriter, r *http.Request) {
	var req struct {
		May string `json:"may"`
	}
	if err := docJSON(r, &req); err != nil {
		ghiLoi(w, http.StatusBadRequest, err)
		return
	}
	xoay, err := a.ql.Mo(req.May)
	if err != nil {
		ghiLoi(w, http.StatusOK, err)
		return
	}
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true, "xoay": xoay})
}

func (a *apiServer) xuLyBo(w http.ResponseWriter, r *http.Request) {
	var req struct {
		May string `json:"may"`
	}
	if err := docJSON(r, &req); err != nil {
		ghiLoi(w, http.StatusBadRequest, err)
		return
	}
	if err := a.ql.Bo(req.May); err != nil {
		ghiLoi(w, http.StatusOK, err)
		return
	}
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true})
}

func (a *apiServer) xuLyTat(w http.ResponseWriter) {
	ghiJSON(w, http.StatusOK, map[string]any{"ok": true})
	if a.onTat != nil {
		go a.onTat()
	}
}

func docJSON(r *http.Request, dst any) error {
	defer r.Body.Close()
	b, err := io.ReadAll(io.LimitReader(r.Body, apiMaxBody+1))
	if err != nil {
		return loiMa("sai_yc", "Không đọc được dữ liệu gửi lên.")
	}
	if len(b) > apiMaxBody {
		return loiMa("sai_yc", "Dữ liệu gửi lên quá lớn.")
	}
	if len(bytes.TrimSpace(b)) == 0 {
		return loiMa("sai_yc", "Thiếu dữ liệu yêu cầu.")
	}
	if err := json.Unmarshal(b, dst); err != nil {
		return loiMa("sai_yc", "Dữ liệu JSON không hợp lệ.")
	}
	return nil
}

func ghiLoi(w http.ResponseWriter, status int, err error) {
	var lm *LoiMa
	if errors.As(err, &lm) {
		ghiJSON(w, status, map[string]any{
			"ok":  false,
			"ma":  lm.Ma,
			"loi": lm.Loi,
		})
		return
	}
	ghiJSON(w, status, map[string]any{
		"ok":  false,
		"ma":  "mang",
		"loi": err.Error(),
	})
}

func ghiJSON(w http.ResponseWriter, status int, v any) {
	var buf bytes.Buffer
	enc := json.NewEncoder(&buf)
	enc.SetEscapeHTML(false)
	_ = enc.Encode(v)
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(buf.Bytes())
}

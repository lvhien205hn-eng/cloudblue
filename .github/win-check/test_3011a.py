# -*- coding: utf-8 -*-
"""30/11a · 🛰 VPS TRUNG CHUYỂN NỘI ĐỊA TỰ CÀI (user 30/11: "để nó tự update cho các sv mới") — thử bằng Windows / web / VPS giả:
   1. vnrelay · đọc / ghi frpc.toml · số N của máy chủ
   2. vnrelay · web chưa chạy SQL / mất mạng / chưa có cấu hình → không đụng gì
   3. vnrelay · máy chủ đã cài tay chép cấu hình lên web (chỉ khi đường đang thông) — không in mã FRP / địa chỉ VPS
   4. vnrelay · máy chủ MỚI tự cài: tải frpc đúng SHA-256, ghi toml, tạo tác vụ, thử thông rồi mới ghi RELAY_* (giữ nguyên dòng khác)
   5. vnrelay · đổi mã FRP · admin tắt / bật lại · VPS hỏng → tạm về đường cũ → sống lại tự bật · frpc chết → bật lại · chỉ kiểm · khoá lượt
   6. cloudphoned / bluestream / sua-tat-ca: gọi 30 phút / lần + báo web · tự đọc lại RELAY_* · bước 3d + dấu bản 30/11a
   Chạy: python3 .github/win-check/test_3011a.py"""
import ast, contextlib, hashlib, importlib.util, io, json, os, re, shutil, sys, tempfile, time as _tm, types, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = [0, 0]


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name, flush=True)
    else: print("  ✗", name, "→", str(extra)[:1500], flush=True)


VNR = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
BSS = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
TOKEN = 'mã-FRP#bí"mật\\1'                       # có # " \ để thử ghi / đọc toml
ADDR = "203.0.113.9"                             # dải địa chỉ tài liệu (RFC 5737)
HOST = "r1.example.net"
EXE = b"MZ-frpc-gia-" + b"x" * 500
CONF0 = "﻿NODE_ID={node}\r\nSUPABASE_URL=https://web.example\r\nSUPABASE_SERVICE_KEY=khoa-may-chu-bi-mat\r\n# ghi chú giữ nguyên\r\nSTREAM_PORT=8189\r\n"


def pick(mod, names, g, src="x.py"):
    for node in mod.body:
        if isinstance(node, (ast.FunctionDef, ast.Assign)) and (getattr(node, "name", None) in names or
                                                               (isinstance(node, ast.Assign) and any(getattr(t, "id", "") in names for t in node.targets))):
            exec(compile(ast.Module(body=[node], type_ignores=[]), src, "exec"), g)
    return g


class World:
    """1 máy chủ Windows giả + web giả (bảng cloud_relay, cloud_nodes) + VPS giả."""
    def __init__(s, node="sv-7", admin=True, conf_extra=""):
        s.home = tempfile.mkdtemp(prefix="vnr-")
        os.environ["CB_HOME"] = s.home
        spec = importlib.util.spec_from_file_location("vnrelay_t%d" % id(s), os.path.join(ROOT, "windows", "vnrelay.py"))
        m = s.m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        with open(m.CONF_F, "wb") as f: f.write((CONF0.format(node=node) + conf_extra).encode("utf-8"))
        s.node = node; s.admin = admin; s.calls = []; s.task = False; s.task_on = True; s.running = False; s.reg_ok = True
        s.table = True; s.net = True; s.row = None; s.nodes = [{"id": node, "updated_at": s.iso(0)}]; s.posts = []
        s.vps_token = TOKEN; s.vps_up = True; s.bs_up = True; s.cert_bad = False; s.exe = EXE; s.sums_ok = True; s.dl = 0; s.clock = [_tm.time()]
        s.bw = None; s.rv = None
        m.WIN = True; m.sb = s.sb; m.run2 = s.run2; m.ps = s.ps; m.is_admin = lambda: s.admin; m.probe = s.probe; m.http_get = s.http_get; m.bw_get = s.bw_get; m.stun_probe = lambda *a, **k: None
        m.time = types.SimpleNamespace(time=lambda: s.clock[0], sleep=lambda x: None, strftime=_tm.strftime, gmtime=_tm.gmtime)

    @staticmethod
    def iso(days_ago): return _tm.strftime("%Y-%m-%dT%H:%M:%S", _tm.gmtime(_tm.time() - days_ago * 86400)) + ".123456+00:00"

    def base_row(s, **kw):
        return dict({"id": 1, "enabled": True, "host": HOST, "wss_path": "/v2/stream", "addr": ADDR, "port": 7000, "direct_host": ADDR,
                     "token": TOKEN, "ws_base": 18000, "tls_base": 19000, "frp_ver": "0.61.1", "frp_sha": hashlib.sha256(EXE).hexdigest(),
                     "extra": None, "seeded_by": "sv-5", "updated_at": "2026-11-30T03:00:00+00:00"}, **kw)

    # ---- web giả
    def sb(s, c, method, q, body=None, prefer=None):
        s.calls.append(("sb", method, q))
        if not s.net: return 0, None
        if c.get("SUPABASE_SERVICE_KEY") != "khoa-may-chu-bi-mat": return 401, None
        if q.startswith("cloud_nodes"): return 200, list(s.nodes)
        if q.startswith("settings"): return (200, [{"rv": s.rv}]) if s.rv is not None else (404, None)
        if not q.startswith("cloud_relay"): return 404, None
        if not s.table: return 404, None
        if method == "GET": return 200, ([dict(s.row)] if s.row else [])
        if method == "POST":
            s.posts.append((dict(body), prefer))
            if s.row is None: s.row = dict(body, updated_at="2026-11-30T04:00:00+00:00")
            return 201, None
        if method == "PATCH":
            s.posts.append((dict(body), q))
            if s.row is not None and "token=is.null" in q and not s.row.get("token"): s.row.update(body, updated_at="2026-11-30T04:00:00+00:00")
            return 204, None
        return 405, None

    # ---- Windows giả
    def run2(s, cmd, t=30):
        s.calls.append(("run", " ".join(str(x) for x in cmd)))
        m = s.m
        if cmd[0] == m.FRPC: return (0, "0.61.1\n") if os.path.isfile(m.FRPC) else (-1, "FileNotFoundError")
        if cmd[0] == "schtasks":
            if "/Query" in cmd: return (0 if s.task else 1), ""
            if "/Create" in cmd: s.task = True; return 0, ""
            if "/End" in cmd: s.running = False; return 0, ""
            if "/Change" in cmd: s.task_on = "/ENABLE" in cmd; return 0, ""
            if "/Run" in cmd:
                if s.task and s.task_on and os.path.isfile(m.FRPC) and os.path.isfile(m.TOML): s.running = True
                return 0, ""
        if cmd[0] == "tasklist": return 0, ("frpc.exe   1234 Services  0  20,000 K" if s.running else "INFO: No tasks are running")
        return 0, ""

    def ps(s, script, t=90):
        s.calls.append(("ps", script))
        if "Register-ScheduledTask" in script and s.reg_ok: s.task = True
        if "Stop-Process" in script: s.running = False
        return 0, ""

    # ---- VPS giả: đường thông khi frpc chạy với đúng mã + đúng cổng, phát hình đang chạy
    def probe(s, host, n, path="/v2/stream", t=8):
        s.calls.append(("probe", host, n, path))
        if s.cert_bad: return None
        if not (s.vps_up and s.bs_up and s.running and host == HOST): return False
        try: t_ = s.m.toml_read(open(s.m.TOML, encoding="utf-8").read())
        except OSError: return False
        return t_["token"] == s.vps_token and t_["addr"] == ADDR and (t_["proxies"].get("n%d-ws" % n) or (0, 0))[1] == 18000 + n

    def http_get(s, url, t=180, cap=0):
        s.calls.append(("get", url)); s.dl += 1
        if url.endswith(".zip"):
            b = io.BytesIO()
            with zipfile.ZipFile(b, "w") as z:
                z.writestr("frp_0.61.1_windows_amd64/frps.exe", b"khong-dung"); z.writestr("frp_0.61.1_windows_amd64/frpc.exe", s.exe)
            s.zip = b.getvalue(); return s.zip
        if url.endswith("checksums.txt"):
            return ((hashlib.sha256(s.zip).hexdigest() if s.sums_ok else "0" * 64) + "  frp_0.61.1_windows_amd64.zip\n").encode()
        return None

    def bw_get(s, url, t=8, cap=4096):
        s.calls.append(("bw", url))
        if isinstance(s.bw, dict): return json.dumps(s.bw).encode()
        if isinstance(s.bw, bytes): return s.bw
        return None

    # ---- chạy 1 lượt
    def go(s, check=False):
        s.calls.clear(); s.m.ONLY_CHECK = check
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): s.m.main()
        s.out = buf.getvalue()
        return s.m.state_read()

    def conf(s): return s.m.conf()
    def toml(s): return s.m.toml_read(open(s.m.TOML, encoding="utf-8").read()) if os.path.isfile(s.m.TOML) else None
    def ran(s, word): return any(word in c[1] for c in s.calls if c[0] in ("run", "ps"))

    def manual(s, n=5):
        """Cài tay như lệnh cũ: frpc.exe + frpc.toml (kiểu [auth]) + tác vụ đang chạy + RELAY_* trong cloudphone.conf."""
        m = s.m; os.makedirs(m.FRP_DIR, exist_ok=True)
        open(m.FRPC, "wb").write(EXE)
        open(m.TOML, "w", encoding="utf-8").write(
            'serverAddr = "%s"\nserverPort = 7000\ntransport.tls.enable = true   # giữ\n\n[auth]\nmethod = "token"\ntoken = %s\n\n'
            '[[proxies]]\nname = "n%d-ws"\ntype = "tcp"\nlocalIP = "127.0.0.1"\nlocalPort = 8020\nremotePort = %d\n\n'
            '[[proxies]]\nname = "n%d-tls"\ntype = "tcp"\nlocalIP = "127.0.0.1"\nlocalPort = 8189\nremotePort = %d\n'
            % (ADDR, json.dumps(TOKEN, ensure_ascii=False), n, 18000 + n, n, 19000 + n))
        m.conf_set({"RELAY_WSS": "wss://%s/n%d/v2/stream" % (HOST, n), "RELAY_DIRECT": "%s:%d" % (ADDR, 19000 + n)})
        s.task = True; s.running = True

    def close(s): shutil.rmtree(s.home, ignore_errors=True)


def secret_free(out): return TOKEN not in out and ADDR not in out and "khoa-may-chu-bi-mat" not in out


print("1. vnrelay · đọc / ghi frpc.toml · số N của máy chủ")
w = World()
m = w.m
row = w.base_row(extra='transport.tls.enable = true\nserverAddr = "198.51.100.1"\n[bay]\nx = 1')
txt = m.toml_make(row, 7, 8020, 8189); t = m.toml_read(txt)
ck("ghi rồi đọc lại: địa chỉ · cổng · mã (có # \" \\) · 2 đường n7-ws → 18007, n7-tls → 19007",
   t["addr"] == ADDR and t["port"] == 7000 and t["token"] == TOKEN and t["proxies"] == {"n7-ws": (8020, 18007), "n7-tls": (8189, 19007)}, t)
ck("file ghi ra: loginFailExit = false (VPS tắt lúc máy chủ bật vẫn tự nối lại) + nhật ký riêng 3 ngày + dòng thêm của máy chủ mẫu",
   "loginFailExit = false" in txt and "log.maxDays = 3" in txt and "frpc.log" in txt and "transport.tls.enable = true" in txt)
ck("dòng thêm KHÔNG được ghi đè địa chỉ / mã / mở mục mới", txt.count("serverAddr") == 1 and "[bay]" not in txt and "198.51.100.1" not in txt, txt)
old = 'token = "cũ"   # kiểu cũ\nserverAddr = \'10.0.0.1\'\nserverPort = 7001 # cổng\n[[proxies]]\nname="a"\ntype="udp"\nlocalPort=1\nremotePort=2\n[[visitors]]\nname="v"\n'
t2 = m.toml_read(old)
ck("đọc kiểu cũ: token ở đầu file · nháy đơn · chú thích cuối dòng · giữ đường tcp / udp (06/12e: n<N>-udp), bỏ mục khác",
   t2["token"] == "cũ" and t2["addr"] == "10.0.0.1" and t2["port"] == 7001 and t2["proxies"] == {"a": (1, 2)}, t2)
ck("số N = phần số của NODE_ID (1–99)", [m.node_n(x) for x in ("sv-7", "node12", "n099", "may", "sv-100", "0", None, "a1b2")] == [7, 12, 99, None, None, None, None, 12])
ck("toml_n: 2 đường cùng số → số đó · lệch số / không có → None",
   m.toml_n({"proxies": {"n5-ws": (1, 2), "n5-tls": (3, 4)}}) == 5 and m.toml_n({"proxies": {"n5-ws": (1, 2), "n6-tls": (3, 4)}}) is None and m.toml_n(None) is None)
ck("row_bad: đủ → '' · tên miền / cổng / mã sai → tên trường", m.row_bad(w.base_row()) == "" and m.row_bad(w.base_row(host="a b")) == "host"
   and m.row_bad(w.base_row(port=0)) == "port" and m.row_bad(w.base_row(token="a\nb")) == "token" and m.row_bad(w.base_row(ws_base=80)) == "ws_base"
   and m.row_bad(w.base_row(wss_path="v2")) == "wss_path" and m.row_bad(w.base_row(direct_host=None)) == "")
w.close()

print("2. vnrelay · web chưa chạy SQL / mất mạng / chưa có cấu hình → không đụng gì")
w = World(); before = open(w.m.CONF_F, "rb").read()
w.table = False; st = w.go()
ck("web chưa chạy SQL v73 → báo 'nosql', không tải / không tạo tác vụ / không sửa cloudphone.conf",
   st.get("st") == "nosql" and "SQL v73" in w.out and w.dl == 0 and not w.task and open(w.m.CONF_F, "rb").read() == before, (st, w.out))
w.table = True; st = w.go()
ck("web trống + máy chủ chưa cài gì → 'none', không đụng gì", st.get("st") == "none" and w.dl == 0 and not os.path.isdir(w.m.FRP_DIR), (st, w.out))
w.row = w.base_row(); st = w.go(); ck("(chuẩn bị) máy chủ tự cài xong", st.get("st") == "on", (st, w.out))
w.net = False; snap = (open(w.m.CONF_F, "rb").read(), open(w.m.TOML, "rb").read()); st2 = w.go()
ck("mất mạng tới web → GIỮ NGUYÊN (không tắt đường đang chạy, trạng thái cũ còn)", st2.get("st") == "on" and w.running
   and (open(w.m.CONF_F, "rb").read(), open(w.m.TOML, "rb").read()) == snap and "giữ nguyên" in w.out, (st2, w.out))
w.close()
w = World(conf_extra="")
open(w.m.CONF_F, "wb").write(b"NODE_ID=sv-7\n"); st = w.go()
ck("máy chủ chưa dán khoá web → bỏ qua, không gọi web", st.get("st") == "none" and not any(c[0] == "sb" for c in w.calls), (st, w.out))
w.close()

print("3. vnrelay · máy chủ đã cài tay chép cấu hình lên web")
w = World(node="sv-5"); w.manual(5); w.m.conf_set({"VPS_UDP": "0"})     # 06/12e: UDP qua VPS bật thì thêm n5-udp (1 lần) — xem test_0612e
snap = (open(w.m.TOML, "rb").read(), open(w.m.CONF_F, "rb").read())
w.vps_up = False; st = w.go()
ck("đường qua VPS đang KHÔNG thông → CHƯA chép lên web", w.row is None and st.get("st") == "none" and "CHƯA chép" in w.out, (st, w.out))
w.vps_up = True; st = w.go(check=True)
ck("--chi-kiem → không chép", w.row is None and not w.posts, w.out)
st = w.go(); r = w.row or {}
ck("đường thông → chép 1 dòng: tên miền · đuôi · địa chỉ · cổng · mã · gốc cổng 18000 / 19000 · bản frp + SHA-256 · dòng thêm · máy chép",
   r.get("host") == HOST and r.get("wss_path") == "/v2/stream" and r.get("addr") == ADDR and r.get("port") == 7000 and r.get("token") == TOKEN
   and r.get("ws_base") == 18000 and r.get("tls_base") == 19000 and r.get("direct_host") == ADDR and r.get("frp_ver") == "0.61.1"
   and r.get("frp_sha") == hashlib.sha256(EXE).hexdigest() and "transport.tls.enable = true" in (r.get("extra") or "") and r.get("seeded_by") == "sv-5"
   and r.get("enabled") is True, {k: v for k, v in r.items() if k != "token"})
ck("chép bằng 'chỉ thêm nếu chưa có' (2 máy chủ chép cùng lúc không đè nhau)", w.posts and "ignore-duplicates" in (w.posts[0][1] or ""), w.posts and w.posts[0][1])
ck("máy chủ đã cài tay: KHÔNG ghi lại toml / conf, KHÔNG tắt bật frpc → khách không bị ngắt",
   (open(w.m.TOML, "rb").read(), open(w.m.CONF_F, "rb").read()) == snap and not w.ran("/End") and not w.ran("/Run") and st.get("st") == "on" and st.get("n") == 5, (st, w.out))
ck("không in mã FRP / địa chỉ VPS / khoá máy chủ", secret_free(w.out) and "chép cấu hình" in w.out, w.out)
w.row["token"] = None; w.posts.clear(); st = w.go()
ck("web có dòng nhưng chưa có mã (admin tạo trước) → điền bằng PATCH token=is.null", w.row.get("token") == TOKEN and "token=is.null" in str(w.posts[0][1]), w.posts)
w.close()
w = World(node="sv-5"); w.manual(5); w.m.conf_set({"RELAY_WSS": ""}); st = w.go()
ck("cài tay dở (chưa có RELAY_WSS) → không chép", w.row is None and st.get("st") == "none", (st, w.out))
w.close()

print("4. vnrelay · máy chủ MỚI tự cài")
w = World(node="sv-7"); w.row = w.base_row(extra="transport.tls.enable = true"); st = w.go()
c = w.conf(); t = w.toml()
ck("tải frpc đúng bản máy chủ mẫu (0.61.1) từ GitHub, đặt đúng frpc.exe (không lấy frps)", w.dl == 1 and any("v0.61.1/frp_0.61.1_windows_amd64.zip" in x[1] for x in w.calls if x[0] == "get")
   and open(w.m.FRPC, "rb").read() == EXE, w.calls)
ck("ghi frpc.toml: đúng VPS + mã + n7-ws 8020 → 18007 + n7-tls 8189 → 19007 + (06/12e) n7-udp 8189 → 19007/udp + dòng thêm",
   t and t["addr"] == ADDR and t["token"] == TOKEN and t["proxies"] == {"n7-ws": (8020, 18007), "n7-tls": (8189, 19007), "n7-udp": (8189, 19007)}
   and "transport.tls.enable = true" in t["extra"], t)
ck("tạo tác vụ CloudBlue-FRP (SYSTEM · lúc khởi động · tự chạy lại) rồi bật", w.task and w.running
   and any("Register-ScheduledTask" in x[1] and "'SYSTEM'" in x[1] and "AtStartup" in x[1] and "RestartCount" in x[1] for x in w.calls if x[0] == "ps") and w.ran("/Run"))
ck("thử đường thông RỒI MỚI ghi RELAY_WSS / RELAY_DIRECT", c.get("RELAY_WSS") == "wss://%s/n7/v2/stream" % HOST and c.get("RELAY_DIRECT") == ADDR + ":19007"
   and st.get("st") == "on" and st.get("n") == 7, (c.get("RELAY_WSS"), st))
raw = open(w.m.CONF_F, "rb").read()
ck("cloudphone.conf: giữ BOM + xuống dòng Windows + khoá bí mật + ghi chú; có bản lưu .bak",
   raw.startswith(b"\xef\xbb\xbf") and b"SUPABASE_SERVICE_KEY=khoa-may-chu-bi-mat\r\n" in raw and "# ghi chú giữ nguyên\r\n".encode() in raw
   and b"\r\nRELAY_WSS=" in raw and b"\n\n" not in raw.replace(b"\r\n", b"\n") and os.path.isfile(w.m.CONF_F + ".bak"), raw[:200])
ck("không in mã FRP / địa chỉ VPS / khoá", secret_free(w.out) and "đang đi " + HOST in w.out, w.out)
w.calls.clear(); st = w.go()
ck("lượt sau: đã đủ → không tải lại, không tắt bật frpc, không ghi lại file", w.dl == 1 and not w.ran("/End") and not w.ran("/Run") and not w.ran("Stop-Process")
   and st.get("st") == "on", w.calls)
w.close()

w = World(node="sv-7"); w.row = w.base_row(); w.exe = EXE + b"-la"; st = w.go()
ck("frpc tải về KHÁC SHA-256 của máy chủ mẫu → KHÔNG cài, không để lại frpc.exe, không ghi RELAY_*",
   st.get("st") == "err" and "SHA-256" in st.get("msg", "") and not os.path.isfile(w.m.FRPC) and not w.task and not w.conf().get("RELAY_WSS"), (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(frp_sha=None); st = w.go()
ck("web chưa ghi SHA-256 → đối chiếu tệp mã kiểm của chính bản phát hành: khớp → cài", st.get("st") == "on" and w.dl == 2, (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(frp_sha=None); w.sums_ok = False; st = w.go()
ck("… không khớp → KHÔNG cài", st.get("st") == "err" and not os.path.isfile(w.m.FRPC) and not w.conf().get("RELAY_WSS"), (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(frp_ver="0.61.1; rm -rf"); st = w.go()
ck("bản frp trên web không phải dạng số.số.số → không tải gì", st.get("st") == "err" and w.dl == 0, (st, w.out))
w.close()
w = World(node="sv-7", admin=False); w.row = w.base_row(); st = w.go()
ck("không có quyền Admin → báo rõ, không tải / không ghi gì", st.get("st") == "err" and "Admin" in st.get("msg", "") and w.dl == 0 and not os.path.isdir(w.m.FRP_DIR), (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(); w.vps_token = "mã-khác"; st = w.go()
ck("cài xong nhưng đường KHÔNG thông (mã không khớp VPS) → KHÔNG ghi RELAY_* (khách vẫn đi đường cũ)",
   st.get("st") == "err" and "chưa bật cho khách" in st.get("msg", "") and not w.conf().get("RELAY_WSS") and w.running, (st, w.out))
w.vps_token = TOKEN; st = w.go()
ck("… lượt sau thông → tự bật cho khách", st.get("st") == "on" and w.conf().get("RELAY_WSS", "").endswith("/n7/v2/stream"), (st, w.out))
w.close()
w = World(node="may-chu"); w.row = w.base_row(); st = w.go()
ck("tên máy chủ không có số → không tự cài", st.get("st") == "err" and "1–99" in st.get("msg", "") and w.dl == 0, (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(); w.nodes.append({"id": "cu-07", "updated_at": w.iso(0.1)}); st = w.go()
ck("trùng số với máy chủ khác còn sống → không tự cài (tránh 2 máy chủ tranh 1 cổng VPS)", st.get("st") == "err" and "trùng" in st.get("msg", "") and w.dl == 0, (st, w.out))
w.nodes[-1]["updated_at"] = w.iso(10); st = w.go()
ck("máy chủ trùng số đã nghỉ > 2 ngày → cài bình thường", st.get("st") == "on", (st, w.out))
w.close()
w = World(node="sv-7"); w.row = w.base_row(host="r1 example"); st = w.go()
ck("cấu hình trên web sai (tên miền) → báo trường sai, không cài", st.get("st") == "err" and "host" in st.get("msg", "") and w.dl == 0, (st, w.out))
w.close()
w = World(node="sv-7", conf_extra="STREAM_WS_PORT=8021\r\n"); w.row = w.base_row(); w.reg_ok = False; st = w.go()
ck("máy chủ đổi cổng WebSocket (STREAM_WS_PORT) → toml theo cổng đó · PowerShell không tạo được tác vụ → schtasks /Create",
   st.get("st") == "on" and w.toml()["proxies"]["n7-ws"] == (8021, 18007) and w.ran("/Create"), (st, w.out))
w.close()

print("5. vnrelay · đổi mã · tắt / bật · VPS hỏng · frpc chết · chỉ kiểm · khoá lượt")
w = World(node="sv-7"); w.row = w.base_row(); w.go()
old_toml = open(w.m.TOML, "rb").read()
w.vps_token = "mã-MỚI-2"; w.row.update(token="mã-MỚI-2", updated_at="2026-12-01T00:00:00+00:00"); st = w.go()
ck("admin đổi mã FRP trên web → ghi lại frpc.toml (bản cũ giữ ở .truoc), tắt bật frpc, đường thông, RELAY_* giữ nguyên",
   st.get("st") == "on" and w.toml()["token"] == "mã-MỚI-2" and open(w.m.TOML + ".truoc", "rb").read() == old_toml and w.ran("/End") and w.ran("/Run")
   and w.running and "mã-MỚI-2" not in w.out, (st, w.out))
w.row.update(enabled=False, updated_at="2026-12-02T00:00:00+00:00"); st = w.go(); c = w.conf()
ck("admin TẮT trên web → RELAY_* để trống (khách đi đường cũ), dừng frpc, tắt tác vụ", st.get("st") == "off" and c.get("RELAY_WSS") == "" and c.get("RELAY_DIRECT") == ""
   and not w.running and not w.task_on, (st, w.out))
w.row.update(enabled=True, updated_at="2026-12-03T00:00:00+00:00"); st = w.go()
ck("admin BẬT lại → bật tác vụ + frpc, thông → ghi lại RELAY_*", st.get("st") == "on" and w.task_on and w.running and w.conf().get("RELAY_WSS", "").startswith("wss://"), (st, w.out))
w.vps_up = False; st1 = w.go(); c1 = w.conf().get("RELAY_WSS")
ck("VPS hỏng lượt 1 → báo lỗi, CHƯA đổi đường", st1.get("st") == "err" and st1.get("fails") == 1 and c1.startswith("wss://"), (st1, w.out))
st2 = w.go()
ck("VPS hỏng 2 lượt liền → TẠM quay về đường cũ (RELAY_* trống)", st2.get("st") == "err" and st2.get("parked") == 1 and w.conf().get("RELAY_WSS") == "" and "TẠM" in w.out, (st2, w.out))
st3 = w.go()
ck("VPS vẫn hỏng → giữ tạm tắt, không lỗi thêm", st3.get("st") == "err" and st3.get("parked") == 1 and w.conf().get("RELAY_WSS") == "", (st3, w.out))
w.vps_up = True; st4 = w.go()
ck("VPS sống lại → tự bật lại cho khách", st4.get("st") == "on" and not st4.get("parked") and w.conf().get("RELAY_WSS", "").startswith("wss://"), (st4, w.out))
w.running = False; st = w.go()
ck("frpc chết → bật lại", st.get("st") == "on" and w.running and w.ran("/Run"), (st, w.out))
w.cert_bad = True
os.makedirs(w.m.FRP_DIR, exist_ok=True); open(w.m.FLOG, "w").write("login to server success\n[n7-ws] start proxy success\n[n7-tls] start proxy success\n")
st = w.go()
ck("máy chủ không kiểm được chứng chỉ (Windows cũ) → tin nhật ký frpc 'start proxy success'", st.get("st") == "on", (st, w.out))
open(w.m.FLOG, "w").write("login to server success\nstart proxy success\nlogin to the server failed: token in login doesn't match token from configuration\n")
st = w.go()
ck("… nhật ký báo sai mã → lỗi, nói rõ 'mã FRP không khớp'", st.get("st") == "err" and "mã FRP không khớp" in st.get("msg", ""), (st, w.out))
w.cert_bad = False; w.go()
snap = (open(w.m.TOML, "rb").read(), open(w.m.CONF_F, "rb").read(), open(w.m.STATE_F, "rb").read())
w.row.update(token="mã-3", updated_at="2026-12-04T00:00:00+00:00"); st = w.go(check=True)
ck("--chi-kiem: chỉ nói còn thiếu gì, KHÔNG ghi file / trạng thái / tắt bật gì",
   (open(w.m.TOML, "rb").read(), open(w.m.CONF_F, "rb").read(), open(w.m.STATE_F, "rb").read()) == snap and "frpc.toml" in w.out and not w.ran("/End") and not w.ran("/Run"), w.out)
w.row.update(token="mã-MỚI-2"); os.makedirs(w.m.LOGS, exist_ok=True); open(w.m.LOCK_F, "w").write("1"); w.go()
ck("đang có lượt khác chạy (khoá < 15 phút) → thôi, không gọi web", "lượt khác" in w.out and not any(c_[0] == "sb" for c_ in w.calls), w.out)
w.clock[0] += 1000; os.utime(w.m.LOCK_F, (_tm.time() - 1000, _tm.time() - 1000)); w.clock[0] = _tm.time(); w.go()
ck("khoá cũ quá 15 phút (lượt trước chết giữa chừng) → chạy lại bình thường, xong gỡ khoá", any(c_[0] == "sb" for c_ in w.calls) and not os.path.isfile(w.m.LOCK_F), w.out)
def boom(*a, **k): raise RuntimeError("lỗi có mã " + TOKEN)
w.m.sb = boom; w.go()
ck("lỗi bất ngờ → chỉ in LOẠI lỗi + dòng (không in nội dung lỗi có thể dính mã), gỡ khoá", "RuntimeError" in w.out and TOKEN not in w.out and not os.path.isfile(w.m.LOCK_F), w.out)
w.close()
ck("mã nguồn: thử đường thật bằng trang 'BlueRoblox stream' của phát hình qua https://<tên>/n<N>/… · không nơi nào in mã / địa chỉ",
   'b"BlueRoblox stream" in body' in VNR and '"https://%s/n%d%s" % (host, n, path)' in VNR and not re.search(r"say\([^\n]*(row\[.token.\]|\[.addr.\]|TOKEN)", VNR))

print("6. cloudphoned / bluestream / sua-tat-ca")
CPM, BSM, SUM = ast.parse(CPD), ast.parse(BSS), ast.parse(SUA)
td = tempfile.mkdtemp(prefix="cpd-rl-")
runs = []
g = pick(CPM, {"relay_info", "_bg_relay"}, {"os": os, "json": json, "sys": sys, "subprocess": types.SimpleNamespace(run=lambda *a, **k: runs.append((a, k)), STDOUT=-2, DEVNULL=-3),
                                             "WIN": True, "HOME": td, "RELAY_FILE": os.path.join(td, "vnrelay.py"), "RELAY_STATE_F": os.path.join(td, "logs", "relay.json"),
                                             "RELAY_LOG_F": os.path.join(td, "logs", "relay.log"), "print": lambda *a: None})
ck("cloudphoned: chưa có vnrelay.py → không chạy gì · chưa có sổ → không báo web", g["_bg_relay"]() is False and not runs and g["relay_info"]() is None)
open(os.path.join(td, "vnrelay.py"), "w").write("#")
ok = g["_bg_relay"]()
ck("cloudphoned: có file → chạy `vnrelay.py --tu-dong` (ẩn cửa sổ, tối đa 10 phút, nhật ký logs/relay.log)", ok is True and len(runs) == 1
   and runs[0][0][0][1:] == ["-u", os.path.join(td, "vnrelay.py"), "--tu-dong"] and runs[0][1].get("timeout") == 600 and runs[0][1].get("creationflags") == 0x08000000, runs)
json.dump({"t": 5, "ver": "30/11a", "st": "on", "n": 7, "msg": "đang đi r1 (n7)" + "x" * 300, "rev": "bỏ", "fails": 0}, open(os.path.join(td, "logs", "relay.json"), "w"))
ri = g["relay_info"]()
ck("cloudphoned: báo web trạng thái gọn (st · n · t · ver · msg ≤ 160 ký tự), không kèm trường khác", ri and ri["st"] == "on" and ri["n"] == 7 and len(ri["msg"]) == 160
   and set(ri) == {"st", "n", "t", "ver", "msg"}, ri)
ck("cloudphoned 30/11a: ~3 phút sau khi bật rồi ~30 phút / lần (luồng riêng) · tắt riêng bằng RELAY_AUTO=0 · heartbeat ghi metrics.relay",
   'if WIN and RELAY_AUTO and relay_due(n, time.time()):' in CPD and "def relay_due(" in CPD and 'bg_job("relay", _bg_relay)' in CPD and 'CFG.get("RELAY_AUTO", "1")' in CPD
   and 'if _ri: metrics["relay"] = _ri' in CPD and 'CPD_VER = "10/12z"' in CPD and "cloudphoned bản 10/12z chạy" in CPD)
shutil.rmtree(td, ignore_errors=True)

td = tempfile.mkdtemp(prefix="bs-rl-"); cf = os.path.join(td, "cloudphone.conf"); open(cf, "w").write("NODE_ID=sv-7\n")
logs = []; conf_now = {}
import urllib.parse as _up
g = {"os": os, "time": _tm, "urllib": types.SimpleNamespace(parse=_up), "B": td, "log": lambda *a: logs.append(" ".join(str(x) for x in a)),
     "load_conf": lambda: dict(conf_now), "RELAY_WSS": "", "RELAY_HOST": "", "RELAY_DIRECT": "", "RELAY_UDP": ""}
pick(BSM, {"_conf_mt"}, g); pick(BSM, {"_relay", "relay_now"}, g)
r0 = g["relay_now"](now=1000.0)
conf_now.update(RELAY_WSS="wss://R1.Example.net/n7/v2/stream", RELAY_DIRECT="203.0.113.9:19007"); os.utime(cf, (5, 5))
r1 = g["relay_now"](now=1005.0); r2 = g["relay_now"](now=1021.0)
ck("bluestream: cloudphone.conf đổi → tự đọc lại RELAY_* (xem file ≤ 20 giây / lần), tên miền về chữ thường, ghi 1 dòng nhật ký",
   r0 == ("", "", "") and r1 == ("", "", "") and r2 == ("wss://R1.Example.net/n7/v2/stream", "r1.example.net", "203.0.113.9:19007") and len(logs) == 1 and "r1.example.net" in logs[0], (r0, r1, r2, logs))
conf_now.clear(); os.utime(cf, (9, 9)); r3 = g["relay_now"](now=1050.0)
ck("bluestream: vnrelay để trống RELAY_* (admin tắt / VPS hỏng) → về đường cũ ngay, không phải bật lại phát hình", r3 == ("", "", "") and "TẮT" in logs[-1], (r3, logs))
r4 = g["relay_now"](now=1100.0)
ck("bluestream: file không đổi → không đọc lại, không ghi nhật ký thêm", r4 == ("", "", "") and len(logs) == 2)
shutil.rmtree(td, ignore_errors=True)
ck("bluestream 30/11a: vòng báo web gọi relay_now() trước khi dựng đường nối · khách qua VPS (Host = tên miền VPS) tính như đi thẳng",
   re.search(r"direct = \[\]\n\s+relay_now\(\)", BSS) and "via_relay = bool(RELAY_HOST and req_host == RELAY_HOST)" in BSS and 'wss = RELAY_WSS or web_url(pip_)' in BSS
   and 'BS_SUB = "06/12g"' in BSS and BSS.endswith("\n"))

spec = importlib.util.spec_from_file_location("sua_t", os.path.join(ROOT, "windows", "sua-tat-ca.py"))
os.environ["CB_HOME"] = td2 = tempfile.mkdtemp(prefix="sua-rl-")
sua = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(sua)
ck("sua-tat-ca 30/11a: tải vnrelay.py (file mới, cài kèm cloudphoned) + bluestream / cloudphoned 30/11a + phonectl 28/11h giữ nguyên",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and ("windows/vnrelay.py", "vnrelay.py", 'VNRELAY_VER = "06/12e"', None) in sua.FILES and sua.NEW_WITH.get("vnrelay.py") == "cloudphoned.py"
   and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES and ("cloudphoned.py", "cloudphoned.py", "cloudphoned bản 10/12z", "cloudphoned") in sua.FILES
   and ("windows/phonectl.py", "phonectl.py", 'PCTL_SUB = "10/12j"', None) in sua.FILES and 'VNRELAY_VER = "06/12e"' in VNR)
ck("dấu bản + dòng khởi động có thật trong file mới (không còn cảnh 'GitHub CHƯA có bản mới')",
   all(mark in {"cloudphoned.py": CPD, "bluestream.py": BSS, "vnrelay.py": VNR}[local] for gp, local, mark, svc in sua.FILES if local in ("cloudphoned.py", "bluestream.py", "vnrelay.py"))
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén" and 'log("' + sua.MARK_RUN["bluestream"] in BSS and sua.MARK_RUN["cloudphoned"] in CPD)
ck("dòng 'trạm máy PC cho thuê' đọc đúng dòng của trạm (không nhầm sang dòng VPS trung chuyển)", 'if "trạm trung chuyển máy PC" in x), "")' in SUA)
said = []; calls = []
sua.say = lambda *a: said.append(" ".join(str(x) for x in a))
sua.run2 = lambda cmd, t=30: (calls.append(cmd), (0, "   ✓ đã chép cấu hình…\n   ✓ VPS trung chuyển: đang đi r1.example.net (n7)\n"))[1]
sua.relay_step({}); n_no = len(calls)
open(os.path.join(td2, "vnrelay.py"), "w").write("#"); sua.relay_step({})
ck("bước 3d: chưa có vnrelay.py → bỏ qua · có → chạy, in lại các dòng, giữ dòng trạng thái cho phần TÓM TẮT",
   n_no == 0 and len(calls) == 1 and calls[0][1:] == ["-u", os.path.join(td2, "vnrelay.py")] and sua.RELAY["line"] == "✓ VPS trung chuyển: đang đi r1.example.net (n7)"
   and any("3d/6" in x for x in said), (calls, sua.RELAY, said))
sua.ONLY_CHECK = True; sua.relay_step({})
ck("bước 3d khi --chi-kiem → gọi vnrelay.py --chi-kiem", calls[-1][-1] == "--chi-kiem", calls[-1])
i_hw, i_rl, i_en = SUA.index("probs += hw_report(c)"), SUA.index("try: relay_step(c)"), SUA.index("e = ensure_running(c)")
ck("bước 3d chạy SAU 3b (thư mục CloudBlue đã trong ngoại lệ Defender), lỗi không tính là cập nhật hỏng, có dòng 🛰 ở TÓM TẮT",
   i_hw < i_rl < i_en and "probs" not in SUA[i_rl:SUA.index("\n", SUA.index("except", i_rl))] and 'say("   🛰 " + RELAY["line"]' in SUA)
shutil.rmtree(td2, ignore_errors=True)

print("7. cloudphoned 30/11b · trần RAM tự theo RAM thật của máy (không còn cứng 112 GB)")
def caps_ns(total, avail, auto=True, cap=112.0):
    H = {"MEMU_MAX_RAM": 16.0, "MEMU_MAX_CPU": 32.0, "WIN_RESERVE": 3.0, "CPU_OVER": 1.8, "CAP_CPU": 100.0, "CPU_SELL_X": 2.0, "CPU_KEEP": 4.0, "WIN_VCPU_OVER": 1.8,
         "CAP_RAM": cap, "CAP_RAM_AUTO": auto, "CAP_RAM_PCT": 87.5, "RAM_BUSY": 98, "CPU_BUSY": 85, "MEMU_MAX_VMS": 0, "meminfo": lambda: (total, avail),
         "cpu_threads": lambda: 72, "sleep_reserve": lambda st: (0.0, 0.0, 0), "cpu_avg5": lambda: 7.6, "cpu_hot5": lambda: None, "CPU_HOT": 95.0,
         "disk_full": lambda: False, "gpu_busy": lambda: "", "gpu_hot": lambda: False}
    return pick(CPM, ("caps_stop", "cap_ram", "win_caps"), H, "cloudphoned.py")
ST = [{"name": "cp_%d" % i, "ram": 8, "cpu": 4} for i in range(5)]             # đã cấp 40 GB
ck("không đặt CAP_RAM → trần = 87,5 % RAM thật: máy 128 GB vẫn 112 GB (như cũ) · 160 GB → 140 GB · 256 GB → 224 GB",
   [caps_ns(t, t)["cap_ram"]() for t in (127.9, 159.9, 255.9)] == [112.0, 140.0, 224.0], [caps_ns(t, t)["cap_ram"]() for t in (127.9, 159.9, 255.9)])
ck("máy nhỏ hơn 128 GB không bị hạ trần so với trước: máy 96 GB / 64 GB vẫn bán tới RAM thật còn trống − phần của Windows − 1 (91,9 / 59,9 GB)",
   caps_ns(95.9, 95.9)["win_caps"]([])[2] == 91.9 and caps_ns(63.9, 63.9)["win_caps"]([])[2] == 59.9
   and caps_ns(95.9, 95.9, auto=False)["win_caps"]([])[2] == 91.9, (caps_ns(95.9, 95.9)["win_caps"]([]), caps_ns(63.9, 63.9)["win_caps"]([])))
ck("máy 160 GB còn trống nhiều → sức chứa lên 140 GB (trước: 112 GB)", caps_ns(159.9, 150.0)["win_caps"](ST)[2] == 140.0 and caps_ns(159.9, 150.0, auto=False)["win_caps"](ST)[2] == 112.0,
   caps_ns(159.9, 150.0)["win_caps"](ST))
ck("trần chỉ là mức chặn trên: RAM thật còn trống ít thì vẫn chỉ nhận theo RAM thật (40 đã cấp + 24 trống − 3 − 1 = 60 GB)", caps_ns(159.9, 24.0)["win_caps"](ST)[2] == 60.0, caps_ns(159.9, 24.0)["win_caps"](ST))
ck("admin tự ghi CAP_RAM=<số> → dùng đúng số đó (kể cả 0 = bỏ trần)", caps_ns(159.9, 150.0, auto=False, cap=128.0)["cap_ram"]() == 128.0
   and caps_ns(159.9, 150.0, auto=False, cap=128.0)["win_caps"](ST)[2] == 128.0 and caps_ns(159.9, 150.0, auto=False, cap=0.0)["win_caps"](ST)[2] == 40 + 150.0 - 3 - 1)
ck("không đọc được RAM thật → giữ mức 112 GB", caps_ns(0, 0)["cap_ram"]() == 112.0 and caps_ns(0, 0)["cap_ram"](0) == 112.0)
ck("cloudphoned 30/11b: CAP_RAM không ghi trong cloudphone.conf mới tự tính · báo web metrics.ram_rule · dòng khởi động ghi trần đang dùng",
   'CAP_RAM_AUTO = str(CFG.get("CAP_RAM", "") or "").strip() == ""' in CPD and 'metrics["ram_rule"] = [round(cap_ram(), 1), CAP_RAM_PCT if CAP_RAM_AUTO else 0]' in CPD
   and "{cap_ram():g}GB RAM" in CPD and 'CPD_VER = "10/12z"' in CPD and "cap_r = cap_ram(t_r)" in CPD)
ck("sua-tat-ca 30/11b: dòng kiểm 'đã cấp … (trần …)' cũng tính trần theo RAM thật khi không đặt CAP_RAM", 'if not str(c.get("CAP_RAM") or "").strip():' in SUA
   and "TotalPhysicalMemory / 1GB" in SUA and sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1"))

print("8. vnrelay 11/12a (#73) · VPS có TURN chết 2 lượt liền vẫn đỗ, xoá cả 5 RELAY_*, sống lại bật lại TURN")
w = World(node="sv-7", conf_extra="STREAM_RTC_PORT=8189\r\n")
w.row = w.base_row()
w.m.stun_probe = lambda *a, **k: (12.0 if w.vps_up else None)
st0 = w.go()
c0 = w.conf()
ck("VPS sống + TURN chạy → ghi RELAY_TURN bắt đầu bằng 'turn:' và RELAY_TURN_KEY",
   st0.get("st") == "on" and (c0.get("RELAY_TURN") or "").startswith("turn:") and bool(c0.get("RELAY_TURN_KEY")), (st0, c0.get("RELAY_TURN")))
w.vps_up = False
st1 = w.go()
c1 = w.conf()
ck("VPS chết lượt 1 (STUN hỏng làm RELAY_TURN khác) → báo lỗi, CHƯA đỗ, không gắn 'chưa bật cho khách'",
   st1.get("st") == "err" and st1.get("fails") == 1 and not st1.get("parked") and "chưa bật cho khách" not in st1.get("msg", "")
   and (c1.get("RELAY_TURN") or "").startswith("turn:"), (st1, w.out))
st2 = w.go()
c2 = w.conf()
rk5 = ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP", "RELAY_TURN", "RELAY_TURN_KEY")
ck("VPS chết lượt 2 → đỗ (parked == 1) và cả 5 khoá RELAY_* đều trống · nhật ký 'TẠM quay về đường cũ'",
   st2.get("st") == "err" and st2.get("parked") == 1 and all((c2.get(k) or "") == "" for k in rk5) and "TẠM quay về đường cũ" in st2.get("msg", ""),
   (st2, {k: c2.get(k) for k in rk5}))
with open(w.m.CONF_F, "rb") as _f: conf_b2 = _f.read()
st2b = w.go()
with open(w.m.CONF_F, "rb") as _f: conf_b3 = _f.read()
ck("VPS chết lượt 3 → VẪN đỗ (parked == 1, fails = 3), KHÔNG ghi lại cloudphone.conf",
   st2b.get("st") == "err" and st2b.get("parked") == 1 and st2b.get("fails") == 3 and conf_b3 == conf_b2, (st2b, conf_b3 == conf_b2))
w.vps_up = True
st3 = w.go()
c3 = w.conf()
ck("VPS sống lại → st 'on', RELAY_TURN lại bắt đầu bằng 'turn:'",
   st3.get("st") == "on" and not st3.get("parked") and (c3.get("RELAY_TURN") or "").startswith("turn:") and bool(c3.get("RELAY_TURN_KEY")),
   (st3, {k: c3.get(k) for k in rk5}))
w.close()

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

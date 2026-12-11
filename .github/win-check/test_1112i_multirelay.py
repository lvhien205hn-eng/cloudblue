# -*- coding: utf-8 -*-
"""11/12i — #93/#94 NHIỀU trung chuyển: máy chủ tự chọn giữa VPS r1 và trung chuyển NHÀ h1 (đường FPT nhà) — thử bằng Windows / web / trung chuyển giả.
   1. chỉ có id=1 (web chưa chạy SQL v96) → y hệt trước: câu báo · bật / lỗi / tạm đỗ sau 2 lượt · không dò sức khoẻ · không gọi Cloudflare
   2. id=1 (VPS, prio 100) + id=2 (nhà, prio 10, sống) → chọn 2: frpc.toml · RELAY_WSS · RELAY_TURN / KEY theo dòng 2 · relay.json không có địa chỉ / mã
   3. đang đi 2 mà 2 chết → sang 1 NGAY trong lượt · fell_t · next_s 120 rồi 300
   4. đang đi 1, 2 sống lại → lượt 1 up = 1 ở lại · lượt 2 còn khách ở lại · vắng khách → về 2 · sổ đường nối (quiet)
   5. đã đi dự phòng ≥ 6 giờ / 02–06 giờ VN → về 2 dù còn khách
   6. nodes = '23' → máy chủ n5 không bao giờ chọn dòng 2
   7. băng thông: trung chuyển nhà không bị chặn dù báo 99% · VPS 99% = hỏng → chọn dòng khác
   8. IP nhà đổi → ghi lại toml + bật lại frpc trên CÙNG dòng 2 (không nhảy sang 1)
   9. https_port 8443 → RELAY_WSS :8443 · probe :8443 · /cb-ok SNI là tên trần
   10. DDNS bản ghi A (Cloudflare giả): sửa / tạo đúng 1 lần · 600 giây · không mã → không gọi · không lộ mã / IP
   11. mọi dòng tắt / không dòng nào cho máy chủ này → st off, xoá RELAY_*
   12. --chi-kiem → báo sẽ chọn dòng nào, không ghi gì
   13. cloudphoned: relay_due theo next_s (kẹp 120..1800) · dò nhanh hỏng 2 lần mới kích (≤ 1 lần / 300 giây) · relay_info không gửi địa chỉ / mã
   14. đổi trung chuyển mà đường mới chưa thông → bỏ RELAY_* đang chỉ trung chuyển cũ (frpc đã rời) · kiểm tĩnh (VNRELAY_VER · CPD_VER · cb-gen · guard)
   15. nhiều dòng → còn 1 dòng (admin tắt h1): đường r1 chưa thông thì bỏ RELAY_* đang chỉ h1 ngay · không mang mốc dự phòng (fell_t) cũ qua lượt 1 dòng
   18. 11/12i·d: DÒ THỬ trung chuyển nhà (cả dòng đang TẮT / không áp dụng) ≤ 1 lần / 600 giây → relay.json seen · nhớ trong lượt (mỗi dòng dò 1 lần)
       · máy nhà không dò · xoá dòng → bỏ seen · lượt trả về sớm giữ seen · relay_info chỉ gửi {rid: {ok, t}}
   Địa chỉ trong bài thử chỉ dùng dải tài liệu (RFC 5737).   Chạy: python3 .github/win-check/test_1112i_multirelay.py"""
import ast, contextlib, io, json, os, re, shutil, ssl, sys, tempfile, time as _tm, types, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "test_3011a.py"), encoding="utf-8").read()
G = {"__file__": os.path.join(HERE, "test_3011a.py"), "__name__": "h3011a"}
exec(compile(_src[:_src.index('print("1. vnrelay')], "test_3011a.py", "exec"), G)   # máy chủ / web / VPS giả của 30/11a
World, ck, OK, ROOT, ADDR, HOST, TOKEN, pick = G["World"], G["ck"], G["OK"], G["ROOT"], G["ADDR"], G["HOST"], G["TOKEN"], G["pick"]

VNR = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()
CPD = open(os.path.join(ROOT, "cloudphoned.py"), encoding="utf-8").read()
RK5 = ("RELAY_WSS", "RELAY_DIRECT", "RELAY_UDP", "RELAY_TURN", "RELAY_TURN_KEY")
H1 = "h1.cloudblue.vn"                     # trung chuyển nhà (tên miền công khai)
A2, A2B, A9 = "198.51.100.20", "198.51.100.77", "198.51.100.99"     # IP nhà (giả) · IP nhà sau khi đổi · IP cũ trên DNS
TOK2 = 'mã-nhà#2"x\\y'
CFTOK = "cf-ma-dns-bi-mat-123"
SECRETS = (TOKEN, TOK2, ADDR, A2, A2B, "khoa-may-chu-bi-mat", CFTOK)
DAY0 = int(_tm.time() // 86400) * 86400
T_DAY = DAY0 + 3 * 3600                    # 10:00 giờ VN
T_NIGHT = DAY0 + 20 * 3600                 # 03:00 giờ VN (hôm sau)


def clean(out): return not any(x in out for x in SECRETS)


class W2(World):
    """World 30/11a + bảng cloud_relay NHIỀU dòng + trung chuyển giả theo địa chỉ + sổ đường nối + Cloudflare giả."""
    def __init__(s, node="sv-23", conf_extra="", clock=T_DAY, **kw):
        World.__init__(s, node=node, conf_extra=conf_extra, **kw)
        s.rows = {}                        # id → dòng cloud_relay
        s.up = {}                          # địa chỉ → trung chuyển sống (frps + Caddy /cb-ok)
        s.path = {}                        # tên miền → đường đầy đủ qua trung chuyển thông (mặc định thông)
        s.bwh = {}                         # tên miền → cb-bw.json
        s.hc, s.tc, s.cfc = [], [], []     # lần kiểm /cb-ok · lần nối TCP · lệnh Cloudflare
        s.dns = []                         # bản ghi A trên Cloudflare giả (vùng cloudblue.vn)
        s.clock[0] = clock
        m = s.m
        s.orig = {k: getattr(m, k) for k in ("tcp_rtt", "https_ok", "cf_api", "loop_speed", "stun_probe")}   # bản thật (thử riêng ở 9 / 10)
        m.tcp_rtt = s.tcp_rtt; m.https_ok = s.https_ok; m.cf_api = s.cf_api; m.loop_speed = lambda *a, **k: None
        m.stun_probe = lambda h, *a, **k: (9.0 if s.up.get(h) else None)
        m.my_pub_ip = lambda *a, **k: None   # 11/12j: không hỏi 1.1.1.1 thật trong bài thử (seen không có same)

    def r1(s, **kw):
        return s.base_row(**dict({"prio": 100, "kind": "vps", "nodes": None, "https_port": None, "label": "VPS r1"}, **kw))

    def r2(s, **kw):
        return s.base_row(**dict({"id": 2, "host": H1, "addr": A2, "direct_host": A2, "token": TOK2, "prio": 10, "kind": "home", "nodes": None,
                                  "https_port": None, "label": "Nhà FPT", "updated_at": "2026-12-11T08:00:00+00:00"}, **kw))

    def sb(s, c, method, q, body=None, prefer=None):
        if q.startswith("cloud_relay") and method == "GET":
            s.calls.append(("sb", method, q))
            if not s.net: return 0, None
            if not s.table: return 404, None
            return 200, [dict(s.rows[k]) for k in sorted(s.rows)]
        return World.sb(s, c, method, q, body, prefer)

    def tcp_rtt(s, addr, port, tries=3, t=4, conn=None):
        s.tc.append((addr, port, tries))
        return 4.0 if s.up.get(str(addr)) else None

    def https_ok(s, addr, host, port=443, t=6, conn=None, ctx=None):
        s.hc.append((addr, host, port))
        return bool(s.up.get(str(addr)))

    def probe(s, host, n, path="/v2/stream", t=8):
        s.calls.append(("probe", host, n, path))
        if s.cert_bad: return None
        r = next((x for x in s.rows.values() if x["host"] == host.split(":")[0]), None)
        if not (r and s.running and s.bs_up and s.path.get(r["host"], True) and host == s.m.hostp(r)): return False
        try: t_ = s.m.toml_read(open(s.m.TOML, encoding="utf-8").read())
        except OSError: return False
        return (s.up.get(t_["addr"]) is True and t_["addr"] == str(r["addr"]) and t_["token"] == r["token"]
                and (t_["proxies"].get("n%d-ws" % n) or (0, 0))[1] == int(r["ws_base"]) + n)

    def bw_get(s, url, t=8, cap=4096):
        s.calls.append(("bw", url))
        d = s.bwh.get(url.split("/")[2])
        return json.dumps(d).encode() if d else None

    def cf_api(s, c, method, path, body=None):
        s.cfc.append((method, path, body))
        if not (c.get("CF_DNS_TOKEN") or "").strip(): return None
        if path.startswith("/zones?"):
            return {"success": True, "result": [{"id": "z-ex", "name": "example.net"}, {"id": "z-cb", "name": "cloudblue.vn"}]}
        if method == "GET" and path.startswith("/zones/z-cb/dns_records?"):
            return {"success": True, "result": [dict(x) for x in s.dns]}
        if method == "PATCH" and path.startswith("/zones/z-cb/dns_records/"):
            rec = next(x for x in s.dns if x["id"] == path.rsplit("/", 1)[1]); rec.update(body); return {"success": True}
        if method == "POST" and path == "/zones/z-cb/dns_records":
            s.dns.append(dict(body, id="rec%d" % (len(s.dns) + 1))); return {"success": True}
        return {"success": False}

    def go(s, check=False, dt=0, rt=None):
        s.clock[0] += dt; s.hc.clear(); s.tc.clear(); s.cfc.clear()
        if rt is not None: s.routes(**rt)           # sổ đường nối ghi ĐÚNG lúc chạy (phát hình ghi 60 giây / lần)
        return World.go(s, check)

    def routes(s, vps=0, pc=0, turn=0, frp=0, age=10):
        os.makedirs(s.m.LOGS, exist_ok=True)
        json.dump({"t": int(s.clock[0] - age), "v": {"vps": vps, "lan": 2}, "pc": {"vps": pc}, "vt": {"turn": turn, "frp": frp, "tcp": 3}},
                  open(s.m.ROUTES_F, "w"))

    def raw_state(s): return open(s.m.STATE_F, encoding="utf-8").read() if os.path.isfile(s.m.STATE_F) else ""
    def snap(s): return tuple(open(p, "rb").read() if os.path.isfile(p) else None for p in (s.m.TOML, s.m.CONF_F, s.m.STATE_F))


def mk_bw(w, used, quota=3500):
    return {"t": w.clock[0], "month": _tm.strftime("%Y-%m", _tm.gmtime(w.clock[0] + 7 * 3600)), "used_gb": used, "quota_gb": quota}


def no_leak(w): return clean(w.out) and clean(w.raw_state())


def okt(sn):
    """11/12j: seen giờ có thêm u / same / ut (bài 1112j thử riêng) — các bài 11/12i chỉ so ok + t."""
    return {k: {x: v[x] for x in ("ok", "t") if x in v} for k, v in (sn or {}).items()} if isinstance(sn, dict) else sn


# ========================================================================= 1
print("1. chỉ có id=1, chưa chạy SQL v96 → y hệt trước")
w = W2(conf_extra="CF_DNS_TOKEN=%s\r\n" % CFTOK)
w.rows = {1: w.base_row()}                                          # dòng cũ: không prio / kind / nodes / https_port
w.up = {ADDR: True}
st = w.go()
DID = ("đã tải frpc 0.61.1, ghi frpc.toml, tạo tác vụ tự chạy, bật frpc, "
       "ghi RELAY_WSS / RELAY_DIRECT / RELAY_UDP / RELAY_TURN (phát hình tự đọc lại ≤ 1 phút)")
ck("lượt đầu: câu báo y hệt bản cũ · đường qua r1 · TURN · số đo",
   st.get("st") == "on" and st.get("msg") == "đang đi r1.example.net (n23) · UDP qua VPS — vừa làm: " + DID
   and w.out.splitlines() == ["   · TURN trên VPS: trả lời sau 9 ms", "   · đường tới VPS: trễ 4.0 ms",
                              "   ✓ VPS trung chuyển: đang đi r1.example.net (n23) · UDP qua VPS — vừa làm: " + DID], (st, w.out))
ck("không dò sức khoẻ (không /cb-ok, không TCP 2 lần) · không gọi Cloudflare dù máy chủ có CF_DNS_TOKEN · đọc MỌI dòng cloud_relay",
   not w.hc and all(x[2] != 2 for x in w.tc) and not w.cfc and ("sb", "GET", "cloud_relay?select=*&order=id.asc") in w.calls, (w.hc, w.tc, w.cfc))
ck("relay.json thêm rid 1 · kind vps · host · next_s 1800 — không có up / fell_t / địa chỉ / mã",
   st.get("rid") == 1 and st.get("kind") == "vps" and st.get("host") == HOST and st.get("next_s") == 1800 and "up" not in st and "fell_t" not in st
   and no_leak(w), st)
w.up[ADDR] = False; st1 = w.go(dt=1800)
ck("r1 hỏng lượt 1 → câu báo cũ, fails 1, chưa đỗ", st1.get("st") == "err" and st1.get("fails") == 1 and not st1.get("parked")
   and st1.get("msg") == "n23: đường qua VPS chưa thông — phát hình (bluestream) có đang chạy không?"
   and w.conf().get("RELAY_WSS") == "wss://r1.example.net/n23/v2/stream" and st1.get("next_s") == 1800, (st1, w.out))
st2 = w.go(dt=1800)
ck("hỏng lượt 2 → TẠM quay về đường cũ (câu báo cũ), xoá cả 5 RELAY_*",
   st2.get("parked") == 1 and st2.get("fails") == 2 and all(not w.conf().get(k) for k in RK5)
   and st2.get("msg") == "n23: đường qua VPS không thông 2 lượt liền → TẠM quay về đường cũ (thông lại sẽ tự bật) — phát hình (bluestream) có đang chạy không?",
   (st2, w.out))
w.up[ADDR] = True; st3 = w.go(dt=1800)
ck("r1 sống lại → tự bật lại (câu báo cũ) · không dò sức khoẻ ở lượt nào", st3.get("st") == "on" and not st3.get("parked")
   and st3.get("msg") == "đang đi r1.example.net (n23) · UDP qua VPS — vừa làm: ghi RELAY_WSS / RELAY_DIRECT / RELAY_UDP / RELAY_TURN (phát hình tự đọc lại ≤ 1 phút)"
   and not w.hc and not w.cfc and no_leak(w), (st3, w.out))
w.close()


# ========================================================================= 2
print("2. id=1 (VPS, prio 100) + id=2 (nhà, prio 10, sống) → chọn 2")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
st = w.go(); c = w.conf(); t = w.toml()
ck("chọn dòng 2 (trung chuyển nhà): relay.json rid 2 · kind home · host h1 · next_s 1800",
   st.get("st") == "on" and st.get("rid") == 2 and st.get("kind") == "home" and st.get("host") == H1 and st.get("next_s") == 1800
   and "fell_t" not in st and "up" not in st, st)
ck("frpc.toml mang địa chỉ + mã của dòng 2 (n23-ws / tls / udp)", t and t["addr"] == A2 and t["token"] == TOK2 and t["port"] == 7000
   and t["proxies"] == {"n23-ws": (8020, 18023), "n23-tls": (8189, 19023), "n23-udp": (8189, 19023)}, t)
ck("RELAY_WSS trỏ h1 · RELAY_DIRECT / RELAY_UDP = IP nhà (direct_host dòng 2)",
   c.get("RELAY_WSS") == "wss://h1.cloudblue.vn/n23/v2/stream" and c.get("RELAY_DIRECT") == A2 + ":19023" and c.get("RELAY_UDP") == A2 + ":19023",
   {k: c.get(k) for k in RK5[:3]})
ck("RELAY_TURN dùng direct_host dòng 2 · RELAY_TURN_KEY = turn_key(mã dòng 2) (không phải mã r1)",
   c.get("RELAY_TURN") == "turn:%s:3478?transport=udp" % A2 and c.get("RELAY_TURN_KEY") == w.m.turn_key(TOK2) != w.m.turn_key(TOKEN), c.get("RELAY_TURN"))
ck("câu báo 'đang đi h1.cloudblue.vn (n23) · trung chuyển nhà · UDP qua nhà' (không nói 'qua VPS') · TURN trên trung chuyển nhà · web vẫn thấy udp = 1",
   st.get("msg", "").startswith("đang đi h1.cloudblue.vn (n23) · trung chuyển nhà · UDP qua nhà") and "VPS" not in st.get("msg", "")
   and st.get("udp") == 1 and "TURN trên trung chuyển nhà: trả lời" in w.out, (st, w.out))
ck("dò sức khoẻ lười: chỉ kiểm h1 (/cb-ok nối thẳng IP nhà, SNI h1, cổng 443) — h1 thông thì không cần kiểm r1",
   w.hc == [(A2, H1, 443)] and [x[:2] for x in w.tc if x[2] == 2] == [(A2, 7000)], (w.hc, w.tc))
ck("không in / không ghi relay.json địa chỉ hay mã của dòng nào", no_leak(w), (w.out, w.raw_state()))
st = w.go(dt=1800)
ck("lượt sau: đủ rồi → ở lại, không tắt bật frpc", st.get("rid") == 2 and st.get("st") == "on" and not w.ran("/End") and not w.ran("/Run")
   and st.get("next_s") == 1800, (st, w.calls))


# ========================================================================= 3
print("3. đang đi 2 mà 2 chết → sang 1 ngay trong lượt")
w.up[A2] = False
st = w.go(dt=60); c = w.conf()
ck("h1 không thông → chuyển NGAY sang r1 (cùng lượt): toml r1 · bật lại frpc · RELAY_* r1 · st on",
   st.get("st") == "on" and st.get("rid") == 1 and w.toml()["addr"] == ADDR and w.toml()["token"] == TOKEN and w.ran("/End") and w.ran("/Run")
   and c.get("RELAY_WSS") == "wss://r1.example.net/n23/v2/stream" and c.get("RELAY_TURN_KEY") == w.m.turn_key(TOKEN), (st, w.out))
ck("câu báo 'h1.cloudblue.vn không thông → chuyển sang r1.example.net (dự phòng)'",
   "h1.cloudblue.vn không thông → chuyển sang r1.example.net (dự phòng)" in w.out and "(dự phòng)" in st.get("msg", ""), w.out)
ck("fell_t = lúc chuyển · next_s 120 (vừa chuyển)", st.get("fell_t") == int(w.clock[0]) and st.get("next_s") == 120, st)
f0 = st.get("fell_t")
st = w.go(dt=120)
ck("lượt sau: ở lại r1 (h1 vẫn chết) · next_s 300 (đang đi dự phòng) · giữ fell_t · câu báo '· dự phòng'",
   st.get("rid") == 1 and st.get("next_s") == 300 and st.get("fell_t") == f0 and " · dự phòng" in st.get("msg", "") and not w.ran("/Run"), st)
ck("không lộ địa chỉ / mã", no_leak(w))


# ========================================================================= 4
print("4. đang đi 1, 2 sống lại → chờ 2 lượt + vắng khách mới về 2")
w.up[A2] = True
st = w.go(dt=300, rt=dict(vps=1))
ck("lượt 1: up = {'2': 1} → ở lại r1 · câu báo chờ vắng khách · next_s 300 · không đụng frpc",
   st.get("rid") == 1 and st.get("up") == {"2": 1} and st.get("next_s") == 300 and not w.ran("/End") and not w.ran("/Run")
   and "h1.cloudblue.vn đã thông lại — chờ vắng khách trung chuyển rồi chuyển về" in st.get("msg", ""), st)
st = w.go(dt=300, rt=dict(vps=1))
ck("lượt 2: up = 2 nhưng còn khách đi trung chuyển (v.vps = 1) → ở lại", st.get("rid") == 1 and st.get("up") == {"2": 2} and not w.ran("/Run"), st)
st = w.go(dt=300, rt=dict(turn=1))
ck("còn phiên UDP đi TURN (vt.turn = 1) → ở lại", st.get("rid") == 1 and st.get("up") == {"2": 3}, st)
st = w.go(dt=300, rt=dict(vps=0, age=400))
ck("sổ đường nối cũ (> 180 giây — phát hình không ghi nữa) → không tin là vắng → ở lại", st.get("rid") == 1 and st.get("up") == {"2": 4}, st)
st = w.go(dt=300, rt={}); c = w.conf()
ck("vắng khách trung chuyển → về h1: toml dòng 2 · RELAY_WSS h1 · xoá up + fell_t · next_s 120",
   st.get("st") == "on" and st.get("rid") == 2 and w.toml()["addr"] == A2 and c.get("RELAY_WSS") == "wss://h1.cloudblue.vn/n23/v2/stream"
   and "up" not in st and "fell_t" not in st and st.get("next_s") == 120 and "vắng khách trung chuyển → chuyển về h1.cloudblue.vn" in st.get("msg", ""), st)
st = w.go(dt=120)
ck("lượt sau trên h1 (dòng tốt nhất) → next_s 1800", st.get("rid") == 2 and st.get("next_s") == 1800, st)
w.close()
qf = tempfile.mkdtemp(prefix="quiet-"); qp = os.path.join(qf, "routes.json")
gq = W2().m
def qy(d, now=1000):
    json.dump(d, open(qp, "w")); return gq.quiet(now, qp)
ck("quiet(): vắng = sổ mới + v.vps + pc.vps = 0 + vt.turn + vt.frp = 0 · thiếu mục = 0 · sổ hỏng / thiếu / chữ → KHÔNG vắng",
   qy({"t": 990, "v": {"lan": 3}, "vt": {"tcp": 2, "udp": 1}}) is True and qy({"t": 990, "pc": {"vps": 1}}) is False and qy({"t": 990, "vt": {"frp": 1}}) is False
   and qy({"t": 800}) is False and qy({"t": 990, "v": {"vps": "0"}}) is False and qy({"t": 990, "v": [1]}) is False and qy([1]) is False
   and gq.quiet(1000, os.path.join(qf, "khong-co.json")) is False and qy({"t": True}) is False and qy({"t": float("nan")}) is False)
shutil.rmtree(qf, ignore_errors=True)


# ========================================================================= 5
print("5. đã dự phòng ≥ 6 giờ / 02–06 giờ VN → về 2 dù còn khách")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
st = w.go()
ck("(chuẩn bị) cài lần đầu lúc h1 chết → r1 (dự phòng) · fell_t", st.get("rid") == 1 and st.get("fell_t") == int(w.clock[0]) and st.get("next_s") == 300, st)
w.up[A2] = True
st = w.go(dt=300, rt=dict(vps=2))
ck("h1 sống lại lượt 1 → ở lại", st.get("rid") == 1 and st.get("up") == {"2": 1}, st)
w.clock[0] += 6 * 3600
st = w.go(dt=1, rt=dict(vps=2))
ck("đã đi dự phòng ≥ 6 giờ → về h1 dù đang có khách", st.get("rid") == 2 and "đã đi dự phòng ≥ 6 giờ" in st.get("msg", "") and w.toml()["addr"] == A2, st)
w.close()
w = W2(clock=T_NIGHT - 900); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
w.go()
w.up[A2] = True
st1 = w.go(dt=600, rt=dict(vps=3)); st2 = w.go(dt=600, rt=dict(vps=3))
ck("02–06 giờ sáng giờ VN → về h1 dù đang có khách (vẫn cần 2 lượt thông)",
   st1.get("rid") == 1 and st1.get("up") == {"2": 1} and st2.get("rid") == 2 and "02–06 giờ sáng" in st2.get("msg", ""), (st1, st2))
w.close()
ck("night_vn: 02:00 / 05:59 giờ VN đúng · 01:59 / 06:00 sai", [w.m.night_vn(DAY0 + h * 60 - 7 * 3600) for h in (120, 359, 119, 360)] == [True, True, False, False])


# ========================================================================= 6
print("6. nodes = '23' → máy chủ n5 không bao giờ chọn dòng 2")
w = W2(node="sv-5"); w.rows = {1: w.r1(), 2: w.r2(nodes="23")}; w.up = {ADDR: True, A2: True}
sts = [w.go(dt=300) for _ in range(3)]
ck("n5: luôn r1 (còn 1 ứng viên → không dò sức khoẻ r1, next_s 1800), không bao giờ ghi h1 · 11/12i·d: chỉ DÒ THỬ h1 (seen) cho admin xem",
   all(x.get("rid") == 1 and x.get("next_s") == 1800 for x in sts) and all(h[0] != ADDR for h in w.hc) and w.toml()["addr"] == ADDR
   and w.conf().get("RELAY_WSS") == "wss://r1.example.net/n5/v2/stream" and all(((x.get("seen") or {}).get("2") or {}).get("ok") is True for x in sts)
   and "1" not in (sts[-1].get("seen") or {}), sts)
w.close()
w = W2(node="sv-23"); w.rows = {1: w.r1(), 2: w.r2(nodes="5,23")}; w.up = {ADDR: True, A2: True}
ck("n23 nằm trong '5,23' → chọn h1", w.go().get("rid") == 2)
w.close()
al = w.m.allowed
ck("allowed: trống / null / khoảng trắng → mọi máy chủ · '23,54' → chỉ 23, 54",
   al({"nodes": None}, 7) and al({"nodes": ""}, 7) and al({"nodes": " "}, 7) and al({"nodes": "23,54"}, 54) and not al({"nodes": "23,54"}, 5)
   and not al({"nodes": "23"}, 2))


# ========================================================================= 7
print("7. băng thông: nhà không bị chặn · VPS 99% = hỏng")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.rv = {"bw_pct": 90}; w.bwh = {HOST: mk_bw(w, 3465), H1: mk_bw(w, 3465)}
st = w.go()
ck("trung chuyển nhà: không đọc cb-bw.json của h1, không đỗ dù settings / cb-bw báo 99%",
   st.get("st") == "on" and st.get("rid") == 2 and not st.get("bw_park") and "bw" not in st
   and not any(x[0] == "bw" and H1 in x[1] for x in w.calls), (st, [x for x in w.calls if x[0] == "bw"]))
w.close()
w = W2(); w.rows = {1: w.r1(enabled=False), 2: w.r2()}; w.up = {A2: True}
w.bwh = {H1: mk_bw(w, 3465)}
st = w.go()
ck("chỉ còn dòng nhà (r1 tắt) mà 'báo' 99% → vẫn bật", st.get("st") == "on" and st.get("rid") == 2 and not st.get("parked"), st)
w.close()
w = W2(); w.rows = {1: w.r1(prio=5), 2: w.r2(prio=50)}; w.up = {ADDR: True, A2: True}
w.bwh = {HOST: mk_bw(w, 3465)}
st = w.go()
ck("VPS ưu tiên hơn nhưng 99% hạn mức → coi là hỏng → chọn trung chuyển nhà", st.get("st") == "on" and st.get("rid") == 2 and st.get("fell_t"), st)
w.close()
w = W2(); w.rows = {1: w.r1(prio=5), 2: w.r2(prio=50)}; w.up = {ADDR: True, A2: True}
w.bwh = {HOST: mk_bw(w, 2000)}
st0 = w.go()
w.bwh = {HOST: mk_bw(w, 3480)}
st1 = w.go(dt=1800)
ck("đang đi VPS, VPS lên 99% → chuyển NGAY sang nhà (không đỗ, khách vẫn đi trung chuyển)",
   st0.get("rid") == 1 and st1.get("rid") == 2 and st1.get("st") == "on" and not st1.get("bw_park")
   and w.conf().get("RELAY_WSS") == "wss://h1.cloudblue.vn/n23/v2/stream", (st0, st1))
w.bwh = {HOST: mk_bw(w, 3350)}
st2 = w.go(dt=300, rt={}); st3 = w.go(dt=300, rt={})
ck("VPS về 95.7% (< 97%; chỉ chuyển đi chứ chưa từng đỗ băng thông → không áp ngưỡng hồi, PLAN 4) → thông 2 lượt + vắng khách → về VPS",
   st2.get("rid") == 2 and st2.get("up") == {"1": 1} and st3.get("rid") == 1, (st2, st3))
w.close()


# ========================================================================= 8
print("8. IP nhà đổi → cùng dòng 2, không nhảy sang r1")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.go()
w.rows[2].update(addr=A2B, direct_host=A2B, updated_at="2026-12-11T09:00:00+00:00"); w.up = {ADDR: True, A2: False, A2B: True}
st = w.go(dt=1800); c = w.conf(); t = w.toml()
ck("frpc.toml ghi lại địa chỉ mới · bật lại frpc · vẫn rid 2 (không 'chuyển sang') · RELAY_DIRECT / TURN theo IP mới",
   st.get("st") == "on" and st.get("rid") == 2 and t["addr"] == A2B and t["token"] == TOK2 and w.ran("/End") and w.ran("/Run")
   and c.get("RELAY_DIRECT") == A2B + ":19023" and c.get("RELAY_TURN") == "turn:%s:3478?transport=udp" % A2B
   and c.get("RELAY_WSS") == "wss://h1.cloudblue.vn/n23/v2/stream" and "chuyển sang" not in w.out and "fell_t" not in st, (st, w.out))
ck("kiểm sức khoẻ theo IP MỚI (nối thẳng, không hỏi DNS) · không lộ IP", w.hc == [(A2B, H1, 443)] and no_leak(w), w.hc)
w.close()


# ========================================================================= 9
print("9. https_port 8443")
w = W2(); w.rows = {1: w.r1(), 2: w.r2(https_port=8443)}; w.up = {ADDR: True, A2: True}
st = w.go()
ck("RELAY_WSS = wss://h1.cloudblue.vn:8443/n23/v2/stream", w.conf().get("RELAY_WSS") == "wss://h1.cloudblue.vn:8443/n23/v2/stream", w.conf().get("RELAY_WSS"))
ck("probe gọi h1.cloudblue.vn:8443 · /cb-ok kiểm cổng 8443 với tên trần h1 · câu báo dùng tên trần",
   ("probe", "h1.cloudblue.vn:8443", 23, "/v2/stream") in w.calls and w.hc == [(A2, H1, 8443)] and st.get("msg", "").startswith("đang đi h1.cloudblue.vn (n23)")
   and st.get("host") == H1, (st, w.hc))
w.close()
m, HOK, CFA = w.m, w.orig["https_ok"], w.orig["cf_api"]
ck("hostp: 443 / trống → tên trần · 8443 → tên:8443 · row_bad: https_port 0 / 70000 / chữ → 'https_port', trống / 8443 → ''",
   m.hostp({"host": H1}) == H1 and m.hostp({"host": H1, "https_port": 443}) == H1 and m.hostp({"host": H1, "https_port": 8443}) == H1 + ":8443"
   and [m.row_bad(w.r2(https_port=x)) for x in (0, 70000, "abc", None, 8443, "")] == ["https_port", "https_port", "https_port", "", "", ""])


class FakeSSL:
    def __init__(s, resp): s.resp, s.sent, s.timeout = [resp], b"", None
    def settimeout(s, t): s.timeout = t
    def sendall(s, b): s.sent += b
    def recv(s, n): return s.resp.pop(0) if s.resp else b""
    def close(s): pass


class FakeCtx:
    def __init__(s, resp, err=None): s.resp, s.err, s.sni, s.sock = resp, err, [], None
    def wrap_socket(s, raw, server_hostname=None):
        s.sni.append(server_hostname)
        if s.err: raise s.err
        s.sock = FakeSSL(s.resp); return s.sock


class FakeRaw:
    def __init__(s): s.closed = False
    def close(s): s.closed = True


def hok(resp, port=8443, err=None, conn_err=None):
    tg, raw = [], FakeRaw()
    def conn(a, timeout=0):
        tg.append((a, timeout))
        if conn_err: raise conn_err
        return raw
    cx = FakeCtx(resp, err)
    r = HOK(A2, H1, port, conn=conn, ctx=cx)
    return r, tg, cx, raw


r, tg, cx, raw = hok(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok")
ck("https_ok: nối THẲNG tới IP:8443 · SNI = tên trần h1 (không kèm cổng) · GET /cb-ok · Host có cổng · 200 + 'ok' → True · đóng kết nối",
   r is True and tg == [((A2, 8443), 6)] and cx.sni == [H1] and cx.sock.sent.startswith(b"GET /cb-ok HTTP/1.1\r\n")
   and b"\r\nHost: h1.cloudblue.vn:8443\r\n" in cx.sock.sent and raw.closed, (r, tg, cx.sni, cx.sock and cx.sock.sent))
r443 = hok(b"HTTP/1.1 200 OK\r\n\r\nok", port=443)
ck("cổng 443 → Host không kèm cổng", r443[0] is True and b"\r\nHost: h1.cloudblue.vn\r\n" in r443[2].sock.sent)
ck("404 / thân khác 'ok' / chunked 'ok' / chứng chỉ sai (SSLError) / không nối được → đúng kết quả, không ném lỗi",
   [hok(b"HTTP/1.1 404 Not Found\r\n\r\nok")[0], hok(b"HTTP/1.1 200 OK\r\n\r\nno")[0],
    hok(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n2\r\nok\r\n0\r\n\r\n")[0],
    hok(b"", err=ssl.SSLCertVerificationError("hostname mismatch"))[0], hok(b"", conn_err=OSError("refused"))[0],
    hok(b"HTTP/1.1 200\r\n\r\nok")[0], hok(b"garbage")[0]] == [False, False, True, False, False, True, False])
ck("chứng chỉ sai → vẫn đóng kết nối TCP", hok(b"", err=ssl.SSLError("x"))[3].closed)
R1_EMPTY = b"HTTP/1.1 200 OK\r\nAlt-Svc: h3=\":443\"; ma=2592000\r\nServer: Caddy\r\nDate: Fri, 11 Dec 2026 19:29:20 GMT\r\nContent-Length: 0\r\n\r\n"
ck("12/12b: VPS r1 thật trả /cb-ok = 200 + Content-Length: 0 (thân rỗng) → True · thiếu Content-Length: 0 / thân chưa về / Content-Length 02 / 404 rỗng / "
   "chứng chỉ sai / trang lạ → False (r1 không còn bị coi là chết khi có nhiều trung chuyển)",
   [hok(R1_EMPTY)[0], hok(b"HTTP/1.1 200 OK\r\ncontent-length:0\r\n\r\n")[0], hok(b"HTTP/1.1 200 OK\r\n\r\n")[0],
    hok(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n")[0], hok(b"HTTP/1.1 200 OK\r\nContent-Length: 02\r\n\r\n")[0],
    hok(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")[0], hok(R1_EMPTY, err=ssl.SSLCertVerificationError("hostname mismatch"))[0],
    hok(b"HTTP/1.1 200 OK\r\nContent-Length: 12\r\n\r\n<html></html>")[0]] == [True, True, False, False, False, False, False, False])


class DripSSL(FakeSSL):
    """Trung chuyển trả lời nhỏ giọt: mỗi lần recv đồng hồ (giả) trôi `step` giây."""
    def __init__(s, parts, clock, step): FakeSSL.__init__(s, b""); s.resp, s.clock, s.step, s.tmo = list(parts), clock, step, []
    def settimeout(s, t): s.tmo.append(t)
    def recv(s, n): s.clock[0] += s.step; return s.resp.pop(0) if s.resp else b""


class DripCtx:
    def __init__(s, parts, clock, step): s.parts, s.clock, s.step, s.sock = parts, clock, step, None
    def wrap_socket(s, raw, server_hostname=None): s.sock = DripSSL(s.parts, s.clock, s.step); return s.sock


PARTS = [b"HTTP/1.1 200 OK\r\n", b"Content-Length: 2\r\n", b"\r\n", b"o", b"k"]
dslow, dfast = DripCtx(PARTS, w.clock, 2.5), DripCtx(PARTS, w.clock, 1.0)
r_slow = HOK(A2, H1, 443, conn=lambda a, timeout=0: FakeRaw(), ctx=dslow)
r_fast = HOK(A2, H1, 443, conn=lambda a, timeout=0: FakeRaw(), ctx=dfast)
ck("https_ok: đọc trả lời tối đa 6 giây TỔNG — nhỏ giọt 2,5 giây / mẩu → thôi đọc → False · 1 giây / mẩu (5 giây) → đủ 'ok' → True · timeout từng lần ≤ 6",
   r_slow is False and r_fast is True and dslow.sock.tmo and max(dslow.sock.tmo) <= 6 and min(dslow.sock.tmo) < 6, (r_slow, r_fast, dslow.sock.tmo))


# ========================================================================= 10
print("10. DDNS bản ghi A của trung chuyển nhà")
w = W2(conf_extra="CF_DNS_TOKEN=%s\r\n" % CFTOK); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.dns = [{"id": "rec1", "type": "A", "name": H1, "content": A9, "proxied": False, "ttl": 60}]
st = w.go()
pt = [x for x in w.cfc if x[0] in ("PATCH", "POST")]
ck("có mã + DNS lệch IP nhà → đúng 1 lần PATCH bản ghi của h1: content = addr · ttl 60 · proxied false (vùng cloudblue.vn, không nhầm example.net)",
   pt == [("PATCH", "/zones/z-cb/dns_records/rec1", {"content": A2, "ttl": 60, "proxied": False})] and w.dns[0]["content"] == A2
   and st.get("ddns_t") == int(w.clock[0]) and "DDNS h1.cloudblue.vn: đã sửa bản ghi A" in w.out, (w.cfc, w.out))
ck("tìm bản ghi đúng tên h1 (GET …dns_records?type=A&name=h1.cloudblue.vn)",
   ("GET", "/zones/z-cb/dns_records?type=A&name=h1.cloudblue.vn", None) in w.cfc, w.cfc)
w.rows[2].update(addr=A2B, direct_host=A2B); w.up[A2B] = True
st = w.go(dt=120)
ck("giới hạn 600 giây: lượt sau 120 giây không gọi Cloudflare (dù IP đã đổi) · giữ ddns_t", not w.cfc and st.get("ddns_t") == int(w.clock[0] - 120), (w.cfc, st))
st = w.go(dt=481)
ck("quá 600 giây → sửa theo IP mới", [x for x in w.cfc if x[0] == "PATCH"] == [("PATCH", "/zones/z-cb/dns_records/rec1", {"content": A2B, "ttl": 60, "proxied": False})], w.cfc)
st = w.go(dt=601)
ck("DNS đã khớp → chỉ đọc, không sửa", w.cfc and not [x for x in w.cfc if x[0] in ("PATCH", "POST")], w.cfc)
w.dns.clear()
st = w.go(dt=601)
ck("chưa có bản ghi → POST 1 bản ghi A mới (type A · name h1 · content IP nhà · ttl 60 · proxied false)",
   [x for x in w.cfc if x[0] == "POST"] == [("POST", "/zones/z-cb/dns_records", {"type": "A", "name": H1, "content": A2B, "ttl": 60, "proxied": False,
                                                                                    "comment": "CloudBlue trung chuyen nha"})], w.cfc)
w.rows[2]["enabled"] = False; w.rows[2]["addr"] = A2; w.dns[0]["content"] = A9
st = w.go(dt=601)
ck("dòng nhà đang TẮT vẫn được sửa DNS (homerelay đã ghi IP mới)", [x[0] for x in w.cfc if x[0] == "PATCH"] == ["PATCH"] and st.get("rid") == 1, (w.cfc, st))
ck("mã Cloudflare + IP không bao giờ hiện trong stdout / relay.json", no_leak(w), w.out)
w.close()
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.go()
ck("máy chủ KHÔNG có CF_DNS_TOKEN → không gọi Cloudflare", not w.cfc and "ddns_t" not in w.m.state_read())
w.close()
w = W2(conf_extra="CF_DNS_TOKEN=%s\r\n" % CFTOK); w.rows = {1: w.r1(), 2: w.r2(addr="192.168.1.20", direct_host="192.168.1.20")}; w.up = {ADDR: True}
w.go()
ck("addr của dòng nhà là IP nội bộ → không sửa DNS", not w.cfc)
w.rows = {1: w.r1()}; w.go(dt=601)
ck("không có dòng nhà nào → không gọi Cloudflare", not w.cfc)
w.close()
cfg = {"CF_DNS_TOKEN": CFTOK}
got = []
class _R:
    status = 200
    def __init__(s, b): s.b = b
    def read(s, n=-1): return s.b
    def __enter__(s): return s
    def __exit__(s, *a): return False
def _uo(req, timeout=0):
    got.append((req.full_url, req.get_method(), req.get_header("Authorization"), req.data, timeout))
    if "boom" in req.full_url: raise urllib.error.HTTPError(req.full_url, 403, "Forbidden", {}, io.BytesIO(b'{"success": false, "errors": [{"code": 9109}]}'))
    return _R(b'{"success": true, "result": []}')
_old_uo = urllib.request.urlopen; urllib.request.urlopen = _uo
try:
    r1_ = CFA(cfg, "GET", "/zones?per_page=50"); r2_ = CFA(cfg, "PATCH", "/zones/z/dns_records/boom", {"content": "x"})
    r3_ = CFA({}, "GET", "/zones?per_page=50")
finally:
    urllib.request.urlopen = _old_uo
ck("cf_api thật (urlopen giả): Bearer mã · đúng API v4 · lỗi HTTP → success False · không mã → không gọi",
   got[0][:3] == ("https://api.cloudflare.com/client/v4/zones?per_page=50", "GET", "Bearer " + CFTOK) and r1_ == {"success": True, "result": []}
   and got[1][1] == "PATCH" and json.loads(got[1][3]) == {"content": "x"} and r2_.get("success") is False and r3_ is None and len(got) == 2, (got, r1_, r2_))
ck("pub_ipv4: IP công khai / dải tài liệu → True · nội bộ / CGNAT / loopback / multicast / IPv6 / rác → False",
   [m.pub_ipv4(x) for x in (A2, "192.0.2.8", "10.1.2.3", "192.168.1.1", "100.64.0.9", "127.0.0.1", "224.0.0.1", "2001:db8::1", "abc", None, "172.20.0.1")]
   == [True, True, False, False, False, False, False, False, False, False, False])


# ========================================================================= 11
print("11. mọi dòng tắt → st off, xoá RELAY_*")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.go()
for k in (1, 2): w.rows[k]["enabled"] = False
st = w.go(dt=300); c = w.conf()
ck("admin tắt cả 2 → st off · RELAY_* trống · dừng frpc · tắt tác vụ · câu báo cũ",
   st.get("st") == "off" and all(c.get(k) == "" for k in RK5) and not w.running and not w.task_on
   and st.get("msg") == "admin đang TẮT trên web — máy chủ này đi đường cũ (vừa tắt)" and "rid" not in st, (st, w.out))
w.rows[1]["enabled"] = True; w.rows[1]["nodes"] = "54"; w.rows[2]["enabled"] = True; w.rows[2]["nodes"] = "7"
st = w.go(dt=300)
ck("còn dòng bật nhưng không dòng nào áp dụng cho n23 → off 'không có trung chuyển nào bật cho máy chủ này (n23)'",
   st.get("st") == "off" and st.get("msg", "").startswith("không có trung chuyển nào bật cho máy chủ này (n23) — máy chủ này đi đường cũ"), st)
w.rows[2]["nodes"] = None
st = w.go(dt=300)
ck("bật lại cho n23 → tự cài lại (bật tác vụ + frpc) qua h1", st.get("st") == "on" and st.get("rid") == 2 and w.running and w.task_on, st)
w.close()


# ========================================================================= 12
print("12. --chi-kiem → không ghi gì")
w = W2(conf_extra="CF_DNS_TOKEN=%s\r\n" % CFTOK); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
w.dns = [{"id": "rec1", "type": "A", "name": H1, "content": A9}]
w.go()
w.up = {ADDR: False, A2: True}
before = w.snap()
st = w.go(check=True, dt=300)
ck("chỉ báo 'sẽ chọn: h1.cloudblue.vn (trung chuyển nhà…)' — KHÔNG ghi toml / conf / relay.json, không tắt bật frpc, không gọi Cloudflare",
   "sẽ chọn: h1.cloudblue.vn (trung chuyển nhà, ưu tiên 10)" in w.out and w.snap() == before and not w.ran("/End") and not w.ran("/Run")
   and not w.cfc and st.get("rid") == 1, (w.out, st))      # relay.json vẫn là lượt thật trước (rid 1)
w.close()


# ========================================================================= 13
print("13. cloudphoned · relay_due theo next_s · dò nhanh · relay_info")
CPM = ast.parse(CPD)
td = tempfile.mkdtemp(prefix="cpd-1112i-"); os.makedirs(os.path.join(td, "logs")); os.makedirs(os.path.join(td, "frp"))
SF = os.path.join(td, "logs", "relay.json"); TF = os.path.join(td, "frp", "frpc.toml")
PR = []
gc = pick(CPM, {"RELAY_EVERY_S", "RELAY_MIN_S", "_relay_t", "_relay_nx", "relay_every", "relay_due", "RELAY_TOML_F", "RELAY_FAST_BAD", "RELAY_FAST_GAP",
                "_relay_fast", "relay_frps", "relay_fast", "relay_info", "_bg_relayfast"},
          {"os": os, "json": json, "re": re, "time": _tm, "socket": types.SimpleNamespace(create_connection=None), "HOME": td, "RELAY_STATE_F": SF,
           "print": lambda *a: PR.append(" ".join(str(x) for x in a))}, "cloudphoned.py")
def put(d): json.dump(d, open(SF, "w"))
def fresh(): gc["_relay_nx"].update(t=None, p=None, s=1800); gc["_relay_t"][0] = 0.0
t0 = 1_700_000_000.0
put({"st": "on", "next_s": 120}); fresh()
rd = gc["relay_due"]
ck("next_s 120 → vòng 12 chạy · +60 giây chưa · +121 giây chạy", [rd(12, t0), rd(13, t0 + 60), rd(14, t0 + 121)] == [True, False, True])
ev = {}
for v in (60, 5000, "300", True, float("nan"), 300, None):
    put({"st": "on", "next_s": v} if v is not None else {"st": "on"}); fresh(); ev[repr(v)] = gc["relay_every"](t0)
ck("kẹp 120..1800: 60 → 120 · 5000 → 1800 · chữ / True / NaN / thiếu → 1800 · 300 → 300",
   ev == {"60": 120, "5000": 1800, "'300'": 1800, "True": 1800, "nan": 1800, "300": 300, "None": 1800}, ev)
os.remove(SF); fresh()
ck("chưa có relay.json → 1800 (như 11/12h)", gc["relay_every"](t0) == 1800 and rd(12, t0) and not rd(13, t0 + 1799) and rd(13, t0 + 1800))
put({"next_s": 120}); fresh()
a = gc["relay_every"](t0); put({"next_s": 1800}); b = gc["relay_every"](t0 + 10); c_ = gc["relay_every"](t0 + 16)
ck("đọc relay.json tối đa 1 lần / 15 giây", (a, b, c_) == (120, 120, 1800), (a, b, c_))
ck("relay_due không đọc được next_s (vd hàm lỗi) → vẫn 1800 như cũ",
   pick(CPM, {"RELAY_EVERY_S", "_relay_t", "relay_due"}, {}, "cloudphoned.py")["relay_due"](13, t0 + 1800) is True)

open(TF, "w", encoding="utf-8").write('# x\nserverAddr = "203.0.113.9"\nserverPort = 7000\nauth.token = "bi-mat"\n')
CON = []
def c_bad(a, timeout=0): CON.append((a, timeout)); raise OSError("timed out")
class _S:
    def close(self): pass
def c_ok(a, timeout=0): CON.append((a, timeout)); return _S()
rf = gc["relay_fast"]
put({"st": "on"}); gc["_relay_fast"].update(bad=0, kick=None); gc["_relay_t"][0] = 5555.0; PR.clear()
k1 = rf(t0, conn=c_bad); k2 = rf(t0 + 60, conn=c_bad)
ck("dò nhanh: nối TCP 3 giây tới serverAddr:serverPort của frpc.toml · hỏng lần 1 chưa kích · lần 2 kích → _relay_t = 0 (vnrelay chạy vòng kế)",
   CON == [(("203.0.113.9", 7000), 3)] * 2 and (k1, k2) == (False, True) and gc["_relay_t"][0] == 0.0 and rd(500, t0 + 61), (CON, k1, k2))
ck("lời báo không có địa chỉ", PR and all("203.0.113" not in x and "bi-mat" not in x for x in PR), PR)
gc["_relay_t"][0] = 7777.0
k3 = [rf(t0 + 60 + 60 * i, conn=c_bad) for i in range(1, 4)]
k4 = rf(t0 + 60 + 300, conn=c_bad)
ck("đã kích → trong 300 giây không kích lại dù vẫn hỏng · đủ 300 giây + 2 lần hỏng → kích lần nữa", k3 == [False, False, False] and k4 is True, (k3, k4))
gc["_relay_fast"].update(bad=0, kick=None)
ck("hỏng, thông, hỏng → không kích (phải 2 lần LIỀN)", [rf(t0 + 1000, conn=c_bad), rf(t0 + 1060, conn=c_ok), rf(t0 + 1120, conn=c_bad)] == [False, False, False])
CON.clear(); put({"st": "err"}); gc["_relay_fast"].update(bad=0, kick=None)
ck("relay.json không phải 'on' (đang đỗ / tắt) → không dò", [rf(t0 + 2000, conn=c_bad) for _ in range(3)] == [False] * 3 and not CON)
put({"st": "on"}); os.remove(TF)
ck("chưa có frpc.toml → không dò", rf(t0 + 3000, conn=c_bad) is False and not CON)
fr = gc["relay_frps"]
def tml(x):
    open(TF, "w", encoding="utf-8").write(x); return fr(TF)
ck("relay_frps: nháy kép / đơn · thiếu cổng → 7000 · IPv6 bỏ [] · không có địa chỉ / cổng sai → None",
   tml('serverAddr = "203.0.113.5"\nserverPort = 7001\n') == ("203.0.113.5", 7001) and tml("serverAddr='r1.example.net'\n") == ("r1.example.net", 7000)
   and tml('serverAddr = "[2001:db8::1]"\nserverPort = 7000\n') == ("2001:db8::1", 7000) and tml("serverPort = 7000\n") is None
   and tml('serverAddr = "a"\nserverPort = 99999\n') is None)
ck("vòng chính: ~1 phút (n % 4 == 3) gọi bg_job('relayfast') khi WIN và RELAY_AUTO, TRƯỚC relay_due",
   "        if WIN and RELAY_AUTO and n % 4 == 3:" in CPD and 'bg_job("relayfast", _bg_relayfast)' in CPD
   and CPD.index('bg_job("relayfast", _bg_relayfast)') < CPD.index("if WIN and RELAY_AUTO and relay_due(n, time.time()):"))

ri = gc["relay_info"]
put({"t": 5, "ver": "06/12e", "st": "on", "n": 23, "msg": "đang đi h1.cloudblue.vn (n23)", "rid": 2, "kind": "home", "host": "h1.cloudblue.vn",
     "next_s": 300, "up": {"2": 1}, "fell_t": 4, "ddns_t": 3, "fails": 0, "rev": "x", "addr": "203.0.113.9", "direct_host": "203.0.113.9", "token": "bi-mat"})
o = ri(SF)
ck("relay_info gửi thêm rid · kind · host · next_s — KHÔNG gửi addr / direct_host / token / up / fell_t / ddns_t",
   o == {"st": "on", "n": 23, "t": 5, "ver": "06/12e", "msg": "đang đi h1.cloudblue.vn (n23)", "rid": 2, "kind": "home", "host": "h1.cloudblue.vn", "next_s": 300}, o)
bad = {}
for k, vals in (("rid", (0, 1001, True, "2", 2.0)), ("kind", ("x", "HOME", 1)), ("host", ("203.0.113.9", "198.51.100.20", "h1.cloudblue.123", "H1.cloudblue.vn", "a b.vn", "x" * 78 + ".vn", "h1", "h1.cloudblue.vn/x", "h1.cloudblue.vn.")),
                ("next_s", ("300", True, 0, -5, 1e9, 300.5))):
    for v in vals:
        put({"st": "on", k: v})
        if k in ri(SF): bad[k] = v
ck("giá trị sai bị bỏ: rid ngoài 1..1000 / không phải số nguyên · kind lạ · host là IP / hoa / có dấu cách / > 80 ký tự / không có dấu chấm · next_s chữ / ≤ 0 / quá lớn",
   not bad, bad)
shutil.rmtree(td, ignore_errors=True)

w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.go()
gi = pick(CPM, {"relay_info"}, {"os": os, "json": json, "re": re, "RELAY_STATE_F": w.m.STATE_F}, "cloudphoned.py")["relay_info"]()
ck("relay.json do vnrelay thật ghi → cloudphoned gửi web đúng các khoá cho phép, không địa chỉ / mã",
   set(gi) <= {"st", "n", "t", "ver", "msg", "parked", "rtt", "mbps", "rtt_max", "mbps_min", "udp", "rid", "kind", "host", "next_s", "seen"}
   and gi.get("rid") == 2 and gi.get("kind") == "home" and gi.get("host") == H1 and gi.get("next_s") == 1800 and clean(json.dumps(gi, ensure_ascii=False))
   and okt(gi.get("seen")) == {"2": {"ok": True, "t": int(w.clock[0])}}, gi)
w.close()


# ========================================================================= 14
print("14. đổi trung chuyển mà đường mới chưa thông · kiểm tĩnh")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
w.go()
w.up[A2] = True; w.path[H1] = False
w.go(dt=300, rt={}); st = w.go(dt=300, rt={}); c = w.conf()
ck("vắng khách → về h1 nhưng đường qua h1 chưa thông (frpc đã rời r1) → xoá RELAY_* ngay (khách tạm đi đường cũ, không chờ 2 lượt) · next_s 120",
   st.get("st") == "err" and st.get("rid") == 2 and st.get("parked") == 1 and st.get("fails") == 1 and all(c.get(k) == "" for k in RK5)
   and "frpc đã rời r1.example.net" in st.get("msg", "") and st.get("next_s") == 120, (st, {k: c.get(k) for k in RK5}))
st = w.go(dt=120)
ck("lượt sau (đang đỗ): vẫn h1 (đang thông) → lỗi lượt 2, giữ đỗ, next_s 300", st.get("rid") == 2 and st.get("parked") == 1 and st.get("fails") == 2
   and st.get("next_s") == 300 and all(w.conf().get(k) == "" for k in RK5), st)
w.up[A2] = False
st = w.go(dt=300)
ck("đang đỗ mà h1 chết hẳn → chọn r1 (đang thông) → bật lại cho khách qua r1", st.get("st") == "on" and st.get("rid") == 1 and not st.get("parked")
   and w.conf().get("RELAY_WSS") == "wss://r1.example.net/n23/v2/stream", st)
w.up[A2] = True; w.path[H1] = True
w.go(dt=300, rt={}); st = w.go(dt=300, rt={})
ck("h1 sửa xong → thông 2 lượt + vắng khách → về h1, bật cho khách", st.get("st") == "on" and st.get("rid") == 2
   and w.conf().get("RELAY_WSS") == "wss://h1.cloudblue.vn/n23/v2/stream" and no_leak(w), st)
w.close()
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: False, A2: False}
st1 = w.go(); st2 = w.go(dt=120); st3 = w.go(dt=120)
ck("mọi trung chuyển đều chết lúc cài → dòng đầu (h1), đếm lỗi như cũ (chưa bật cho khách) · không đỗ oan · next_s 120",
   [x.get("rid") for x in (st1, st2, st3)] == [2, 2, 2] and [x.get("fails") for x in (st1, st2, st3)] == [1, 2, 3]
   and all(x.get("st") == "err" and "chưa bật cho khách" in x.get("msg", "") and not x.get("parked") for x in (st1, st2, st3)) and st3.get("next_s") == 120, (st1, st2, st3))
w.close()

# ========================================================================= 15
print("15. nhiều dòng → còn 1 dòng (admin tắt h1) · không mang mốc dự phòng cũ")
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
w.go()                                                              # đang đi h1
w.rows[2]["enabled"] = False; w.path[HOST] = False                  # admin tắt h1 → n23 chỉ còn r1, mà đường qua r1 lượt này chưa thông
st = w.go(dt=300); c = w.conf()
ck("tắt h1 lúc đang đi h1 → ghi toml r1 · đường r1 chưa thông → xoá RELAY_* (đang chỉ h1, frpc đã rời) NGAY, không chờ 2 lượt · 1 dòng → next_s 1800",
   st.get("st") == "err" and st.get("rid") == 1 and st.get("parked") == 1 and st.get("fails") == 1 and all(c.get(k) == "" for k in RK5)
   and w.toml()["addr"] == ADDR and "frpc đã rời h1.cloudblue.vn" in st.get("msg", "") and st.get("next_s") == 1800 and no_leak(w), (st, w.out))
w.path[HOST] = True
st = w.go(dt=1800)
ck("lượt sau đường r1 thông → bật lại cho khách qua r1 (câu báo 1 dòng như cũ)", st.get("st") == "on" and st.get("rid") == 1 and not st.get("parked")
   and w.conf().get("RELAY_WSS") == "wss://r1.example.net/n23/v2/stream"
   and st.get("msg", "").startswith("đang đi r1.example.net (n23) · UDP qua VPS — vừa làm: ghi RELAY_WSS"), (st, w.out))
w.close()
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
st0 = w.go()                                                        # h1 chết lúc cài → r1 dự phòng (fell_t)
w.rows[2]["enabled"] = False
st1 = w.go(dt=1800)                                                 # chỉ còn r1 → 1 ứng viên
w.clock[0] += 7 * 3600                                              # 7 giờ sau bật lại h1 (đang thông) lúc máy chủ còn khách đi trung chuyển
w.rows[2]["enabled"] = True; w.up[A2] = True
st2 = w.go(dt=1, rt=dict(vps=2)); st3 = w.go(dt=300, rt=dict(vps=2))
ck("1 ứng viên → bỏ fell_t · bật lại h1 → mốc dự phòng tính lại từ lúc đó → còn khách thì CHƯA về h1 (không tính oan 'đã đi dự phòng ≥ 6 giờ')",
   st0.get("fell_t") == int(T_DAY) and st1.get("st") == "on" and st1.get("rid") == 1 and "fell_t" not in st1
   and st2.get("fell_t") == st3.get("fell_t") == int(w.clock[0] - 300) and st3.get("rid") == 1 and st3.get("up") == {"2": 2}
   and "đã đi dự phòng" not in st3.get("msg", ""), (st0, st1, st2, st3))
w.close()

# ========================================================================= 16
print("16. rev = băm trường kết nối: ghi stat / admin sửa ưu tiên · máy chủ áp dụng · tên KHÔNG làm bộ đếm lỗi về 0 · đổi địa chỉ thì đếm lại")
m16 = W2().m
b16 = W2().r2(stat=None)
same = [dict(b16, **kw) for kw in ({"stat": {"t": 9, "ok": False}}, {"updated_at": "2026-12-11T11:11:11+00:00"}, {"prio": 3}, {"nodes": "23"},
                                   {"label": "Nhà FPT 2"}, {"enabled": False}, {"seeded_by": "x"})]
diff = [dict(b16, **kw) for kw in ({"host": "h2.cloudblue.vn"}, {"addr": A2B}, {"port": 7001}, {"token": "mã-khác-123"}, {"frp_ver": "0.73.0"},
                                   {"https_port": 8443}, {"kind": "vps"}, {"direct_host": A2B}, {"ws_base": 18100}, {"tls_base": 19100})]
ck("rrev: không đổi khi chỉ đổi stat / updated_at / prio / nodes / label / enabled · đổi khi host / addr / port / token / frp_ver / https_port / kind /"
   " direct_host / ws_base / tls_base đổi · là mã băm 16 ký tự, không chứa mã / địa chỉ",
   all(m16.rrev(x) == m16.rrev(b16) for x in same) and all(m16.rrev(x) != m16.rrev(b16) for x in diff)
   and re.fullmatch(r"[0-9a-f]{16}", m16.rrev(b16)) and m16.rrev(None) == "" and clean(m16.rrev(b16)),
   [m16.rrev(x) == m16.rrev(b16) for x in same + diff])
w = W2(); w.rows = {1: w.r1(enabled=False), 2: w.r2()}; w.up = {A2: True}       # chỉ còn h1 (1 ứng viên) — kiểu "chỉ bật trung chuyển nhà"
st0 = w.go()
w.path[H1] = False
st1 = w.go(dt=1800)
w.rows[2].update(stat={"t": int(w.clock[0]), "ok": False, "frps": True}, updated_at="2026-12-11T10:05:00+00:00", prio=11, nodes="23", label="Nhà FPT 2")
st2 = w.go(dt=300)
ck("h1 hỏng lượt 1 → homerelay ghi stat + admin sửa ưu tiên / máy chủ áp dụng / tên (updated_at đổi) → lượt 2 vẫn đếm 2 → TẠM về đường cũ",
   st0.get("st") == "on" and st1.get("fails") == 1 and not st1.get("parked") and st2.get("fails") == 2 and st2.get("parked") == 1
   and all(not w.conf().get(k) for k in RK5) and st1.get("rev") == st2.get("rev") == m16.rrev(w.rows[2]), (st1, st2))
w.rows[2].update(addr=A2B, direct_host=A2B, updated_at="2026-12-11T10:10:00+00:00"); w.up[A2B] = True
st3 = w.go(dt=300)
ck("địa chỉ đổi (IP nhà đổi / vpsrelay đổi VPS) → rev đổi → đếm lại từ 1 (không cộng dồn từ đường cũ) · relay.json không có địa chỉ / mã",
   st3.get("fails") == 1 and st3.get("rev") != st2.get("rev") and w.toml()["addr"] == A2B and no_leak(w), (st2, st3))
w.close()
w = W2(); w.rows = {1: w.r1()}; w.up = {ADDR: True}
w.go(); w.path[HOST] = False
s1 = w.go(dt=1800)
w.rows[1].update(updated_at="2026-12-11T12:00:00+00:00", label="VPS r1 (sửa tên)", prio=90)
s2 = w.go(dt=1800)
w.rows[1].update(addr="203.0.113.77", direct_host="203.0.113.77", host="r2.example.net")
s3 = w.go(dt=1800)
ck("chỉ có r1: admin sửa tên / ưu tiên giữa 2 lượt hỏng → vẫn tạm đỗ ở lượt 2 · vpsrelay thay VPS (addr + host đổi) → rev đổi, đếm lại",
   s1.get("fails") == 1 and s2.get("fails") == 2 and s2.get("parked") == 1 and s3.get("fails") == 1 and s3.get("rev") != s2.get("rev"), (s1, s2, s3))
w.close()
ck("vnrelay không còn lấy rev từ updated_at", 'rev = str(row.get("updated_at")' not in VNR and '.get("updated_at") or "")' not in VNR.split("def step(")[1])

# ========================================================================= 17
print("17. vnrelay chạy trên CHÍNH máy nhà (có homerelay\\frps.toml hoặc MAY_CHINH=1) → bỏ qua mọi dòng kind 'home'")
for how in ("frps.toml", "MAY_CHINH"):
    w = W2(conf_extra="MAY_CHINH=1\r\n" if how == "MAY_CHINH" else "")
    if how == "frps.toml":
        os.makedirs(os.path.join(w.m.B, "homerelay"), exist_ok=True)
        open(os.path.join(w.m.B, "homerelay", "frps.toml"), "w", encoding="utf-8").write('bindPort = 7000\n')
    w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}            # h1 ưu tiên hơn và đang sống
    st = w.go()
    ck(f"máy nhà ({how}): chọn r1, không bao giờ ghi / dò h1 (không /cb-ok, không TCP tới IP nhà) · báo đã bỏ qua 1 dòng trung chuyển nhà",
       st.get("st") == "on" and st.get("rid") == 1 and w.toml()["addr"] == ADDR and w.conf().get("RELAY_WSS") == "wss://r1.example.net/n23/v2/stream"
       and not w.hc and not any(x[0] == A2 for x in w.tc) and "bỏ qua 1 dòng trung chuyển nhà" in w.out and "2" not in (st.get("pr") or {}),
       (st, w.hc, w.tc, w.out))
    w.rows[1]["enabled"] = False
    st = w.go(dt=300)
    ck(f"máy nhà ({how}) chỉ còn dòng nhà bật → coi như không có trung chuyển (st off), không đi qua chính mình",
       st.get("st") == "off" and all(not w.conf().get(k) for k in RK5) and not w.hc, (st, w.out))
    w.close()
w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: True}
ck("máy chủ thường (không frps.toml, không MAY_CHINH) vẫn chọn h1 như cũ", w.go().get("rid") == 2)
w.close()

# ========================================================================= 18
print("18. 11/12i·d · máy chủ DÒ THỬ trung chuyển nhà (cả dòng đang TẮT / không áp dụng) → relay.json seen → cloudphoned gửi web")
w = W2(); w.rows = {1: w.r1(), 2: w.r2(enabled=False)}; w.up = {ADDR: True, A2: True}
st = w.go()
ck("h1 đang TẮT + r1 bật → vẫn chọn r1 như trước · seen chỉ có '2' (ok, t = lúc dò) · r1 không bị dò (1 ứng viên) · in 1 dòng chỉ tên miền",
   st.get("st") == "on" and st.get("rid") == 1 and w.toml()["addr"] == ADDR and okt(st.get("seen")) == {"2": {"ok": True, "t": int(w.clock[0])}}
   and w.hc == [(A2, H1, 443)] and "   · dò trung chuyển nhà h1.cloudblue.vn: nối được" in w.out.splitlines() and no_leak(w), (st, w.hc, w.out))
t18 = int(w.clock[0])
st = w.go(dt=100)
ck("lượt sau 100 giây (< 600) → KHÔNG dò lại h1 · seen giữ mốc cũ", not w.hc and not any(x[0] == A2 for x in w.tc)
   and okt(st.get("seen")) == {"2": {"ok": True, "t": t18}} and "dò trung chuyển nhà" not in w.out, (st, w.hc, w.tc))
w.up[A2] = False
st = w.go(dt=600)
ck("700 giây sau lần dò trước → dò lại · h1 chết → seen ok False · vẫn r1 · in 'chưa nối được'",
   st.get("rid") == 1 and okt(st.get("seen")) == {"2": {"ok": False, "t": int(w.clock[0])}} and [x[:2] for x in w.tc if x[0] == A2] == [(A2, 7000)]
   and "   · dò trung chuyển nhà h1.cloudblue.vn: chưa nối được" in w.out.splitlines() and no_leak(w), (st, w.tc, w.out))
del w.rows[2]
st = w.go(dt=1800)
ck("admin xoá dòng nhà khỏi web → seen bỏ '2' (không báo mãi số cũ)", st.get("rid") == 1 and "2" not in (st.get("seen") or {}), st)
w.rows[2] = w.r2(enabled=False); w.up[A2] = True
w.go(dt=1800)
s_old = json.loads(w.raw_state()).get("seen")
w.table = False
st = w.go(dt=1800)
ck("web chưa có bảng (404 → nosql, lượt trả về sớm) → relay.json vẫn giữ seen cũ", st.get("st") == "nosql" and s_old and st.get("seen") == s_old
   and json.loads(w.raw_state()).get("seen") == s_old, (st, s_old))
w.close()

w = W2(); w.rows = {1: w.r1(), 2: w.r2()}; w.up = {ADDR: True, A2: False}
st = w.go()
cnt18 = lambda a: sum(1 for x in w.tc if x[0] == a and x[2] == 2)
ck("nhiều ứng viên: h1 dò thử 1 lần, phần chọn trung chuyển dùng lại kết quả (mỗi dòng đúng 1 lần dò TCP 2 lượt) · h1 chết → r1 · seen có cả 1 và 2",
   st.get("rid") == 1 and cnt18(A2) == 1 and cnt18(ADDR) == 1 and w.hc == [(ADDR, HOST, 443)]
   and okt(st.get("seen")) == {"1": {"ok": True, "t": int(w.clock[0])}, "2": {"ok": False, "t": int(w.clock[0])}}, (st, w.tc, w.hc))
w.close()

w = W2(conf_extra="MAY_CHINH=1\r\n"); w.rows = {1: w.r1(), 2: w.r2(enabled=False)}; w.up = {ADDR: True, A2: True}
st = w.go()
ck("máy nhà (MAY_CHINH=1): không dò thử dòng nhà (không TCP / không /cb-ok tới IP nhà) · seen không có '2'",
   st.get("rid") == 1 and not w.hc and not any(x[0] == A2 for x in w.tc) and "2" not in (st.get("seen") or {}) and "dò trung chuyển nhà" not in w.out,
   (st, w.tc, w.out))
w.close()

w = W2(node="sv-5"); w.rows = {1: w.r1(), 2: w.r2(enabled=False, token=None)}; w.up = {ADDR: True, A2: True}
st = w.go()
ck("dòng nhà chưa có mã (chưa chạy homerelay setup) → không dò", not w.hc and "seen" not in st and st.get("rid") == 1, (st, w.hc))
w.close()

m18 = W2().m
big = {str(i): {"ok": True, "t": 1796900000 + i} for i in range(1, 26)}
mm = m18.seen_merge(dict(big, x={"ok": "yes", "t": 5}, y=[1], z={"ok": True, "t": True}, q=None), None, {}, 1796999999)
ck("seen_merge: giữ tối đa 20 dòng MỚI nhất · bỏ dòng hỏng (ok không phải bool / t là bool / không phải dict) · dữ liệu cũ hỏng không làm lỗi",
   len(mm) == 20 and set(mm) == {str(i) for i in range(6, 26)} and m18.seen_merge(None, None, {}, 1) == {}
   and m18.seen_merge([1], {"1"}, {1: True}, 7) == {"1": {"ok": True, "t": 7}}
   and m18.seen_merge({"1": {"ok": True, "t": 3}, "2": {"ok": True, "t": 4}}, {"2"}, {}, 9) == {"2": {"ok": True, "t": 4}}, mm)

td = tempfile.mkdtemp(prefix="cpd-1112id-"); SF2 = os.path.join(td, "relay.json")
ri2 = pick(CPM, {"relay_info"}, {"os": os, "json": json, "re": re, "RELAY_STATE_F": SF2}, "cloudphoned.py")["relay_info"]
T0 = 1796950000
json.dump({"st": "on", "seen": {"2": {"ok": True, "t": T0, "addr": "203.0.113.9", "token": "bi-mat"}, "1": {"ok": False, "t": T0 - 5},
                                "x": {"ok": True, "t": T0}, "0": {"ok": True, "t": T0}, "1001": {"ok": True, "t": T0}, "3": {"ok": "yes", "t": T0},
                                "4": {"ok": True, "t": True}, "5": {"ok": True, "t": "1796950000"}, "6": {"ok": True, "t": 5}, "7": [True, T0],
                                "8": None, "9": {"ok": 1, "t": T0}, "١٢": {"ok": True, "t": T0}}}, open(SF2, "w", encoding="utf-8"))
o18 = ri2(SF2)
ck("relay_info: seen chỉ nhận rid 1..1000 + {ok bool, t hợp lệ} · bỏ khoá / giá trị sai · bỏ trường thừa (addr / token) · giá trị không phải dict không làm lỗi",
   o18.get("seen") == {"2": {"ok": True, "t": T0}, "1": {"ok": False, "t": T0 - 5}} and "bi-mat" not in json.dumps(o18), o18)
json.dump({"st": "on", "seen": {str(i): {"ok": True, "t": T0} for i in range(1, 40)}}, open(SF2, "w"))
o2 = ri2(SF2)
json.dump({"st": "on", "seen": {"x": {"ok": True, "t": T0}}}, open(SF2, "w"))
o3 = ri2(SF2)
json.dump({"st": "on", "seen": [1, 2]}, open(SF2, "w"))
o4 = ri2(SF2)
ck("relay_info: tối đa 20 dòng seen · không còn dòng hợp lệ / seen không phải dict → không gửi khoá seen (các khoá khác vẫn gửi)",
   len(o2.get("seen") or {}) == 20 and "seen" not in o3 and "seen" not in o4 and o4.get("st") == "on", (len(o2.get("seen") or {}), o3, o4))
shutil.rmtree(td, ignore_errors=True)

gen = lambda s: int(re.search(r"cb-gen:\s*(\d+)", s).group(1))
ck('VNRELAY_VER = "06/12e" và CPD_VER = "10/12z" giữ nguyên · cb-gen 2 file ≥ 2026121103',
   'VNRELAY_VER = "06/12e"' in VNR and 'CPD_VER = "10/12z"' in CPD and gen(VNR) >= 2026121103 and gen(CPD) >= 2026121103, (gen(VNR), gen(CPD)))
ck("guard MUST của vnrelay còn (def udp_port( · VNRELAY_VER) · đọc MỌI dòng cloud_relay · không còn chỉ đọc id=1",
   "def udp_port(" in VNR and 'cloud_relay?select=*&order=id.asc' in VNR and 'cloud_relay?id=eq.1&select=*' not in VNR)
ck("không dòng say() nào in mã / địa chỉ (row['token'] · ['addr'] · ['direct_host'] · TOKEN · ip)",
   not re.search(r"say\([^\n]*(\[.token.\]|\[.addr.\]|\[.direct_host.\]|TOKEN|\bip\b)", VNR))
ck("relay.json: vnrelay chỉ thêm rid / kind / host / up / fell_t / next_s / ddns_t / seen (không addr / direct_host / token)",
   re.search(r'sel\.update\(rid=rid\(row\), kind=rkind\(row\), host=str\(row\["host"\]\)\[:80\],', VNR) is not None
   and not re.search(r'sel\[["\'](addr|direct_host|token)', VNR))
src_ok = True
for nd in ast.walk(ast.parse(VNR)):
    if isinstance(nd, ast.FunctionDef) and nd.name in ("https_ok", "alive", "quiet", "ddns_home", "cf_api", "bw_get"):
        seg = ast.get_source_segment(VNR, nd).lower()
        if any(x in seg for x in ("curl", "powershell", "http_get(")): src_ok = False
ck("dò sức khoẻ / DDNS chỉ dùng thư viện chuẩn (không curl / PowerShell)", src_ok)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

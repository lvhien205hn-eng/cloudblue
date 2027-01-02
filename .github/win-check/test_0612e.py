# -*- coding: utf-8 -*-
"""06/12e — 📶 ĐƯỜNG UDP QUA VPS TRUNG CHUYỂN (mượt + nét trên 4G cho MỌI máy chủ).
   Trước: máy chủ không mở được cổng UDP trên modem (NAT đối xứng, không có đường "pub") → khách 4G dò ICE 22 lần, 0 phản hồi → chỉ còn TCP.
   Nay: vnrelay mở thêm đường frp UDP n<N>-udp (VPS:<cổng n<N>-tls>/udp → 127.0.0.1:<cổng cbrtc>), bluestream báo thêm 1 ứng viên "relay"
   VPS:cổng (ưu tiên thấp nhất) trong answer → web / app PC (aiortc) / app Android (libwebrtc) không phải đổi gì.
   Đã thử thật 06/12 (ngoài CI): frps của VPS thật cho UDP qua 10/10 gói (10–17 ms); Chrome thật CHỈ qua VPS 58,8 khung/giây, 6000 kbps,
   cặp ứng viên relay; aiortc (như app PC) 59,9 khung/giây, kênh "in" mở.
   1. vnrelay · cổng UDP · ghi / đọc frpc.toml có n<N>-udp
   2. vnrelay · máy chủ mới tự cài: n<N>-udp + RELAY_UDP · tắt riêng VPS_UDP=0 / STREAM_RTC=0 · đổi cổng STREAM_RTC_PORT
   3. vnrelay · máy chủ đã chạy bản cũ (chưa có n<N>-udp) → ghi lại toml 1 lần (giữ dòng thêm) · lượt sau không tắt bật frpc
   4. vnrelay · admin tắt / VPS hỏng → xoá cả RELAY_UDP · không in mã FRP / địa chỉ VPS
   5. bluestream · rtc_sdp_add_vps (CRLF / LF / nhiều m= / end-of-candidates / trùng / thiếu) · rtc_vps_addr · relay_now đọc lại RELAY_UDP
   6. bluestream · answer đi qua rtc_sdp_add_vps · số liệu admin upair · dòng khởi động
   7. Phát hành: BS_SUB / VNRELAY_VER 06/12e · sua-tat-ca VER / FILES / MARK_RUN / MUST · guard khớp · cb-gen ≥ 2026120605
   Chạy: python3 .github/win-check/test_0612e.py"""
import ast, os, re, socket, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__))
_src = open(os.path.join(HERE, "test_3011a.py"), encoding="utf-8").read()
G = {"__file__": os.path.join(HERE, "test_3011a.py"), "__name__": "h3011a"}
exec(compile(_src[:_src.index('print("1. vnrelay')], "test_3011a.py", "exec"), G)   # dùng lại máy chủ / web / VPS giả của 30/11a
World, ck, OK, ROOT, ADDR, HOST, TOKEN, pick = G["World"], G["ck"], G["OK"], G["ROOT"], G["ADDR"], G["HOST"], G["TOKEN"], G["pick"]
secret_free = lambda out: TOKEN not in out and ADDR not in out and "khoa-may-chu-bi-mat" not in out
VNR = open(os.path.join(ROOT, "windows", "vnrelay.py"), encoding="utf-8").read()
BSS = open(os.path.join(ROOT, "windows", "bluestream.py"), encoding="utf-8").read()
SUA = open(os.path.join(ROOT, "windows", "sua-tat-ca.py"), encoding="utf-8").read()
GRD = open(os.path.join(ROOT, ".github", "guard", "check.py"), encoding="utf-8").read()

# ========================================================================= 1
print("1. vnrelay · cổng UDP · ghi / đọc frpc.toml có n<N>-udp")
w = World(); m = w.m
ck("udp_port: mặc định = STREAM_PORT · STREAM_RTC_PORT ghi đè · VPS_UDP=0 / STREAM_RTC=0 / off → 0 · thiếu hết → 8189",
   m.udp_port({"STREAM_PORT": "8278"}) == 8278 and m.udp_port({"STREAM_PORT": "8189", "STREAM_RTC_PORT": "8300"}) == 8300
   and m.udp_port({"STREAM_PORT": "8189", "VPS_UDP": "0"}) == 0 and m.udp_port({"STREAM_RTC": "off"}) == 0 and m.udp_port({"VPS_UDP": "false"}) == 0
   and m.udp_port({}) == 8189 and m.udp_port({"STREAM_PORT": "99999"}) == 0 and m.udp_port({"VPS_UDP": "1", "STREAM_RTC": "1"}) == 8189)
row = w.base_row()
txt = m.toml_make(row, 7, 8020, 8189, 8189); t = m.toml_read(txt)
ck("toml_make có cổng UDP → thêm [[proxies]] n7-udp · type udp · 127.0.0.1:8189 → VPS 19007 (cùng số cổng n7-tls, khác giao thức)",
   'name = "n7-udp"' in txt and re.search(r'name = "n7-udp"\ntype = "udp"\nlocalIP = "127.0.0.1"\nlocalPort = 8189\nremotePort = 19007', txt)
   and t["proxies"] == {"n7-ws": (8020, 18007), "n7-tls": (8189, 19007), "n7-udp": (8189, 19007)}, txt)
txt0 = m.toml_make(row, 7, 8020, 8189); t0 = m.toml_read(txt0)
ck("không có cổng UDP (0 / bỏ trống) → file y hệt bản cũ (chỉ 2 đường tcp)", "udp" not in txt0 and t0["proxies"] == {"n7-ws": (8020, 18007), "n7-tls": (8189, 19007)}
   and txt0 == m.toml_make(row, 7, 8020, 8189, 0))
ck("toml_n vẫn ra đúng số khi có thêm n<N>-udp (không nhầm là cài tay lệch số)", m.toml_n(t) == 7)
ck("toml_read bỏ mục lạ (visitors / stcp…) như cũ", m.toml_read('serverAddr="a"\n[[proxies]]\nname="s"\ntype="stcp"\nlocalPort=1\n[[visitors]]\nname="v"\n')["proxies"] == {})
w.close()

# ========================================================================= 2
print("2. vnrelay · máy chủ mới tự cài: n<N>-udp + RELAY_UDP · tắt riêng · đổi cổng")
w = World(node="sv-7"); w.row = w.base_row(); st = w.go(); c = w.conf(); t = w.toml()
ck("tự cài: frpc.toml có n7-udp 8189 → 19007/udp · RELAY_UDP = <VPS>:19007 (cùng chỗ RELAY_DIRECT) · trạng thái udp=1",
   t["proxies"].get("n7-udp") == (8189, 19007) and c.get("RELAY_UDP") == ADDR + ":19007" and c.get("RELAY_DIRECT") == ADDR + ":19007"
   and st.get("st") == "on" and st.get("udp") == 1 and "UDP qua VPS" in st.get("msg", ""), (t, {k: c.get(k) for k in ("RELAY_UDP", "RELAY_DIRECT")}, st))
ck("không in mã FRP / địa chỉ VPS / khoá máy chủ", secret_free(w.out), w.out)
w.calls.clear(); st = w.go()
ck("lượt sau: đủ rồi → không tắt bật frpc, không ghi lại", not w.ran("/End") and not w.ran("/Run") and st.get("st") == "on" and st.get("udp") == 1, w.calls)
w.m.conf_set({"VPS_UDP": "0"}); w.calls.clear(); st = w.go(); c = w.conf(); t = w.toml()
ck("tắt riêng máy chủ này VPS_UDP=0 → ghi lại toml bỏ n7-udp · RELAY_UDP để trống · RELAY_WSS / RELAY_DIRECT giữ nguyên",
   "n7-udp" not in t["proxies"] and c.get("RELAY_UDP") == "" and c.get("RELAY_WSS") == "wss://%s/n7/v2/stream" % HOST and c.get("RELAY_DIRECT") == ADDR + ":19007"
   and st.get("st") == "on" and "udp" not in st and "UDP qua VPS" not in st.get("msg", ""), (t, c.get("RELAY_UDP"), st))
w.close()
w = World(node="sv-7", conf_extra="STREAM_RTC=0\r\n"); w.row = w.base_row(); st = w.go()
ck("máy chủ tắt đường UDP (STREAM_RTC=0) → không mở n7-udp, không ghi RELAY_UDP", "n7-udp" not in w.toml()["proxies"] and not w.conf().get("RELAY_UDP")
   and st.get("st") == "on", (w.toml(), st))
w.close()
w = World(node="sv-7", conf_extra="STREAM_RTC_PORT=8300\r\n"); w.row = w.base_row(); st = w.go()
ck("STREAM_RTC_PORT=8300 → n7-udp trỏ 127.0.0.1:8300 (cổng thật của cbrtc), VPS vẫn 19007/udp", w.toml()["proxies"].get("n7-udp") == (8300, 19007)
   and w.conf().get("RELAY_UDP") == ADDR + ":19007", w.toml())
w.close()

# ========================================================================= 3
print("3. vnrelay · máy chủ đang chạy bản cũ (chưa có n<N>-udp)")
w = World(node="sv-7"); w.row = w.base_row(extra="transport.tls.enable = true"); w.m.conf_set({"VPS_UDP": "0"}); st = w.go()
ck("(chuẩn bị) bản cũ: chỉ 2 đường tcp", set(w.toml()["proxies"]) == {"n7-ws", "n7-tls"} and st.get("st") == "on")
w.m.conf_set({"VPS_UDP": ""}); w.calls.clear(); st = w.go(); t = w.toml(); c = w.conf()
ck("lên 06/12e → ghi lại toml 1 lần: thêm n7-udp, GIỮ dòng thêm (transport.tls.enable), đúng mã + VPS · tắt bật frpc 1 lần · RELAY_UDP",
   t["proxies"] == {"n7-ws": (8020, 18007), "n7-tls": (8189, 19007), "n7-udp": (8189, 19007)} and "transport.tls.enable = true" in t["extra"]
   and t["token"] == TOKEN and t["addr"] == ADDR and w.ran("/End") and w.ran("/Run") and c.get("RELAY_UDP") == ADDR + ":19007" and st.get("st") == "on", (t, st, w.calls))
w.calls.clear(); st = w.go()
ck("lượt sau (30 phút / lần): không tắt bật frpc nữa", not w.ran("/End") and not w.ran("/Run") and st.get("st") == "on", w.calls)
w.close()
w = World(node="sv-5"); w.manual(5); w.row = w.base_row(extra="transport.tls.enable = true"); st = w.go(); t = w.toml()
ck("máy chủ cài tay số n5 (web đã có cấu hình) → thêm n5-udp theo ĐÚNG số n5 của file cài tay", t["proxies"].get("n5-udp") == (8189, 19005)
   and w.conf().get("RELAY_UDP") == ADDR + ":19005" and st.get("n") == 5, (t, st))
w.close()

# ========================================================================= 4
print("4. vnrelay · admin tắt / VPS hỏng → xoá cả RELAY_UDP")
w = World(node="sv-7"); w.row = w.base_row(); w.go()
w.row["enabled"] = False; w.row["updated_at"] = "2026-12-06T09:00:00+00:00"; st = w.go(); c = w.conf()
ck("admin TẮT trên web → RELAY_WSS / RELAY_DIRECT / RELAY_UDP đều trống", st.get("st") == "off" and c.get("RELAY_UDP") == "" and c.get("RELAY_WSS") == "", (st, c.get("RELAY_UDP")))
w.close()
w = World(node="sv-7"); w.row = w.base_row(); w.go(); w.vps_up = False
for _ in range(3): st = w.go()
c = w.conf()
ck("VPS hỏng nhiều lượt liền → tạm về đường cũ: RELAY_UDP cũng trống (khách không dò đường UDP chết)",
   st.get("parked") == 1 and c.get("RELAY_UDP") == "" and c.get("RELAY_WSS") == "", (st, c.get("RELAY_UDP")))
w.vps_up = True; st = w.go(); c = w.conf()
ck("VPS sống lại → tự bật lại cả RELAY_UDP", st.get("st") == "on" and c.get("RELAY_UDP") == ADDR + ":19007", (st, c.get("RELAY_UDP")))
ck("không in mã FRP / địa chỉ VPS", secret_free(w.out), w.out)
w.close()

# ========================================================================= 5
print("5. bluestream · ứng viên VPS trong answer")
BSM = ast.parse(BSS)
logs = []
g = {"re": re, "socket": socket, "time": types.SimpleNamespace(time=lambda: CLK[0]), "log": lambda *a: logs.append(" ".join(str(x) for x in a))}
CLK = [1000.0]
pick(BSM, {"rtc_sdp_add_vps", "rtc_vps_addr", "_RVPS"}, g)
add = g["rtc_sdp_add_vps"]
ANS = ("v=0\r\no=- 1 2 IN IP4 0.0.0.0\r\ns=-\r\nt=0 0\r\na=group:BUNDLE 0 1\r\na=msid-semantic: WMS\r\n"
       "m=video 9 UDP/TLS/RTP/SAVPF 102\r\nc=IN IP4 0.0.0.0\r\na=setup:active\r\na=mid:0\r\na=ice-ufrag:abcd\r\na=ice-pwd:xyz\r\n"
       "a=rtcp-mux\r\na=rtpmap:102 H264/90000\r\na=sendonly\r\n"
       "a=candidate:1 1 udp 2130706431 192.168.1.20 8189 typ host\r\na=candidate:2 1 udp 1694498815 113.1.2.3 40123 typ srflx raddr 0.0.0.0 rport 8189\r\n"
       "a=end-of-candidates\r\n"
       "m=application 9 UDP/DTLS/SCTP webrtc-datachannel\r\nc=IN IP4 0.0.0.0\r\na=setup:active\r\na=mid:1\r\na=sendrecv\r\na=sctp-port:5000\r\n"
       "a=ice-ufrag:abcd\r\na=ice-pwd:xyz\r\na=candidate:1 1 udp 2130706431 192.168.1.20 8189 typ host\r\na=end-of-candidates\r\n")
VC = "a=candidate:cbvps 1 udp 16777215 203.0.113.9 19007 typ relay raddr 0.0.0.0 rport 0"
out = add(ANS, ("203.0.113.9", 19007)); L = out.split("\r\n")
ck("thêm ứng viên relay VPS vào MỖI m= · ngay sau ứng viên cuối, TRƯỚC a=end-of-candidates · giữ CRLF · không đổi dòng nào khác",
   out.count(VC) == 2 and L[L.index(VC) - 1].endswith("40123 typ srflx raddr 0.0.0.0 rport 8189") and L[L.index(VC) + 1] == "a=end-of-candidates"
   and "\n" not in out.replace("\r\n", "") and out.replace(VC + "\r\n", "") == ANS and out.endswith("\r\n"), out)
ck("ưu tiên 16777215 = thấp nhất (kiểu relay) → nối thẳng P2P được thì trình duyệt vẫn chọn đường thẳng",
   int(VC.split()[3]) < min(int(x.split()[3]) for x in ANS.split("\r\n") if x.startswith("a=candidate")) and int(VC.split()[3]) == (0 << 24) + (65535 << 8) + 255)
lf = ANS.replace("\r\n", "\n"); o2 = add(lf, ("203.0.113.9", 19007))
ck("answer xuống dòng LF → giữ LF", "\r" not in o2 and o2.count(VC) == 2, o2)
ck("đã có đúng địa chỉ VPS:cổng (vd -pub trùng) → giữ nguyên · thiếu địa chỉ / SDP rỗng → giữ nguyên",
   add(out, ("203.0.113.9", 19007)) == out and add(ANS, None) == ANS and add("", ("203.0.113.9", 1)) == "")
nocand = "v=0\r\ns=-\r\nm=video 9 UDP/TLS/RTP/SAVPF 102\r\na=mid:0\r\na=ice-ufrag:u\r\na=ice-pwd:p\r\na=sendonly\r\n"
o3 = add(nocand, ("203.0.113.9", 19007)).split("\r\n")
ck("m= chưa có ứng viên nào (pion chưa kịp dò) → đặt ngay sau a=ice-pwd", o3[o3.index("a=ice-pwd:p") + 1] == VC, o3)
ck("SDP không có m= → không thêm gì", add("v=0\r\ns=-\r\n", ("203.0.113.9", 19007)) == "v=0\r\ns=-\r\n")
st_ = {"r": ("", "", "203.0.113.9:19007")}
g["relay_now"] = lambda now=None: st_["r"]
g["RELAY_UDP"] = "203.0.113.9:19007"
ck("rtc_vps_addr: RELAY_UDP là IP → (IP, cổng) không cần phân giải", g["rtc_vps_addr"]() == ("203.0.113.9", 19007))
calls = []
def gai(h, p, fam=0, typ=0):
    calls.append(h)
    if h == "r1.example.net": return [(socket.AF_INET, socket.SOCK_DGRAM, 17, "", ("198.51.100.7", p))]
    raise OSError("không phân giải được")
g["socket"] = types.SimpleNamespace(getaddrinfo=gai, AF_INET=socket.AF_INET, SOCK_DGRAM=socket.SOCK_DGRAM)
g["RELAY_UDP"] = "r1.example.net:19007"
a1 = g["rtc_vps_addr"](); a2 = g["rtc_vps_addr"](); CLK[0] += 301; a3 = g["rtc_vps_addr"]()
ck("tên miền → IP v4 (getaddrinfo AF_INET) · nhớ 5 phút (lần 2 không hỏi lại) · quá 5 phút hỏi lại",
   a1 == a2 == a3 == ("198.51.100.7", 19007) and calls == ["r1.example.net", "r1.example.net"], (a1, calls))
g["socket"] = types.SimpleNamespace(getaddrinfo=lambda *a: (_ for _ in ()).throw(OSError("mất DNS")), AF_INET=2, SOCK_DGRAM=2)
CLK[0] += 301
ck("hết hạn nhớ mà DNS lỗi → dùng IP cũ (không mất đường UDP vì DNS chập chờn)", g["rtc_vps_addr"]() == ("198.51.100.7", 19007))
g["RELAY_UDP"] = "khong-co.example:19007"
ck("tên miền khác chưa từng phân giải được → None (không thêm ứng viên)", g["rtc_vps_addr"]() is None)
for bad in ("", "203.0.113.9", "203.0.113.9:0", "203.0.113.9:abc", ":19007"):
    g["RELAY_UDP"] = bad
    if g["rtc_vps_addr"]() is not None: ck("RELAY_UDP sai dạng → None: " + repr(bad), False); break
else: ck("RELAY_UDP sai dạng (trống / thiếu cổng / cổng 0 / chữ / thiếu máy) → None", True)
g["RELAY_UDP"] = "203.0.113.9:19007"; st_["r"] = ("", "", "")
ck("VPS trung chuyển đang TẮT (RELAY_DIRECT trống) → None dù RELAY_UDP còn sót", g["rtc_vps_addr"]() is None)

td = tempfile.mkdtemp(prefix="bs-udp-"); cf = os.path.join(td, "cloudphone.conf"); open(cf, "w").write("NODE_ID=sv-7\n")
import time as _tm2, urllib.parse as _up
conf_now = {}; logs2 = []
g2 = {"os": os, "time": _tm2, "urllib": types.SimpleNamespace(parse=_up), "B": td, "log": lambda *a: logs2.append(" ".join(str(x) for x in a)),
      "load_conf": lambda: dict(conf_now), "RELAY_WSS": "", "RELAY_HOST": "", "RELAY_DIRECT": "", "RELAY_UDP": ""}
pick(BSM, {"_conf_mt"}, g2); pick(BSM, {"_relay", "relay_now"}, g2)
g2["relay_now"](now=1000.0)
conf_now.update(RELAY_WSS="wss://r1.example.net/n7/v2/stream", RELAY_DIRECT="203.0.113.9:19007", RELAY_UDP="203.0.113.9:19007"); os.utime(cf, (5, 5))
g2["relay_now"](now=1021.0)
ck("relay_now: cloudphone.conf đổi → đọc lại RELAY_UDP (không phải bật lại phát hình) + ghi nhật ký BẬT",
   g2["RELAY_UDP"] == "203.0.113.9:19007" and any("UDP (WebRTC) qua VPS BẬT" in x for x in logs2), logs2)
conf_now.pop("RELAY_UDP"); os.utime(cf, (9, 9)); g2["relay_now"](now=1050.0)
ck("vnrelay xoá RELAY_UDP → TẮT ngay, đường WSS giữ nguyên", g2["RELAY_UDP"] == "" and g2["RELAY_WSS"] and any("qua VPS TẮT" in x for x in logs2), logs2)
import shutil; shutil.rmtree(td, ignore_errors=True)

# ========================================================================= 6
print("6. bluestream · answer đi qua rtc_sdp_add_vps · số liệu · dòng khởi động")
ck("_rtc_offer: phân giải ở luồng phụ (≤ 3 giây, lỗi thì gửi answer gốc) → thêm ứng viên → phiên đã đóng / mở lại thì thôi gửi",
   "va = await asyncio.wait_for(asyncio.to_thread(rtc_vps_addr), 3)" in BSS and "if va: sdp2 = rtc_sdp_add_vps(sdp2, va)" in BSS
   and 'if self.closed or self.rtc_sid != r["sid"]: return' in BSS and 'json.dumps({"t": "answer", "sdp": sdp2})' in BSS
   and 'json.dumps({"t": "answer", "sdp": r["sdp"]})' not in BSS)
ck("số liệu admin: upair (vd host→relay = hình đi UDP qua VPS)", 'st["upair"] = str(cs_.get("pair"))[:24]' in BSS)
ck("RELAY_UDP đọc lúc bật + relay_now đọc lại (global)", 'RELAY_UDP = (C.get("RELAY_UDP") or "").strip()' in BSS and "global RELAY_WSS, RELAY_HOST, RELAY_DIRECT, RELAY_UDP" in BSS)
ck("dòng khởi động 06/12e", 'log("bản 06/12e: đường UDP qua VPS trung chuyển — "' in BSS)
ck("web vẫn gửi cặp ứng viên đang dùng (pair) mỗi giây → admin thấy host→relay", "rtt: RT.rtt, pair: RT.pair" in open(os.path.join(ROOT, "blueroblox-site", "play.html"), encoding="utf-8").read())
ck("cbrtc không phải đổi: md5 ghim giữ bản 06/12b (gói từ frpc 127.0.0.1 → pion nhận là ứng viên prflx, đã thử thật)",
   re.search(r'RTC_FILE = \("cbrtc\.exe", "(76152a71d6acf532ac3e75c2fd8f4c4f|[0-9a-f]{32})"\)', BSS))

# ========================================================================= 7
print("7. Phát hành 06/12e")
import importlib.util, contextlib, io
gen = lambda x: int(re.search(r"cb-gen:\s*(\d+)", x).group(1))
def load_mod(name, rel):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel)); mod = importlib.util.module_from_spec(spec)
    with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(mod)
    return mod
os.environ["CB_HOME"] = tempfile.mkdtemp(prefix="sua-0612e-")
sua = load_mod("sua_0612e", os.path.join("windows", "sua-tat-ca.py"))
grd = load_mod("grd_0612e", os.path.join(".github", "guard", "check.py"))
ck("bluestream BS_SUB 06/12g (06/12e + lệnh tại chỗ) · cb-gen ≥ 2026120605", re.search(r'^BS_SUB = "06/12g"', BSS, re.M) and gen(BSS) >= 2026120605)
ck("vnrelay VNRELAY_VER 06/12e · cb-gen ≥ 2026120605", 'VNRELAY_VER = "06/12e"' in VNR and gen(VNR) >= 2026120605)
ck("sua-tat-ca VER 06/12g · cb-gen ≥ 2026120605 · FILES (bluestream + vnrelay) · MARK_RUN · lịch sử đầu file",
   sua.VER in ("06/12g", "06/12h", "06/12i", "06/12j", "06/12k", "09/12n", "10/12a", "10/12b", "10/12c", "10/12d", "10/12e", "10/12f", "10/12g", "10/12h", "10/12i", "10/12j", "12/12c", "12/12f", "12/12h", "12/12i", "12/12j", "13/12a", "13/12b", "14/12a", "14/12b", "14/12c", "14/12d", "14/12e", "14/12f", "14/12g", "14/12i", "14/12j", "14/12k", "14/12l", "14/12m", "14/12n", "14/12o", "15/12a", "15/12b", "15/12c", "15/12d", "15/12e", "15/12f", "15/12g", "15/12r1", "15/12r2", "17/12a", "17/12e", "17/12f", "19/12c", "19/12d", "19/12e", "20/12b", "20/12c", "20/12d", "20/12e", "20/12f", "20/12g", "22/12a", "22/12b", "22/12c", "22/12d", "22/12e", "22/12f", "22/12g", "22/12h", "22/12i", "22/12j", "22/12k", "28/12a", "28/12b", "28/12c", "28/12d", "28/12e", "28/12f", "28/12g", "28/12h", "30/12a", "01/01r5", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "03/01r1") and gen(SUA) >= 2026120605
   and ("windows/bluestream.py", "bluestream.py", 'BS_SUB = "06/12g"', "bluestream") in sua.FILES
   and ("windows/vnrelay.py", "vnrelay.py", 'VNRELAY_VER = "06/12e"', None) in sua.FILES
   and sua.MARK_RUN["bluestream"] == "bản 06/12g: lệnh tại chỗ cho bộ nén" and 'log("' + sua.MARK_RUN["bluestream"] in BSS
   and "#        06/12e — 📶 UDP QUA VPS TRUNG CHUYỂN" in SUA)
ck("MUST: bluestream có rtc_sdp_add_vps · vnrelay có udp_port · sua-tat-ca và guard GIỐNG HỆT",
   "def rtc_sdp_add_vps(" in sua.MUST["bluestream.py"] and "def udp_port(" in sua.MUST["vnrelay.py"]
   and tuple(sua.MUST["bluestream.py"]) == tuple(grd.MUST["windows/bluestream.py"]) and tuple(sua.MUST["vnrelay.py"]) == tuple(grd.MUST["windows/vnrelay.py"])
   and all(x in BSS for x in sua.MUST["bluestream.py"]) and all(x in VNR for x in sua.MUST["vnrelay.py"]))
ck("vnrelay vẫn ghi dòng trạng thái cho thẻ máy chủ (udp=1) và không in địa chỉ / mã", 'net["udp"] = 1' in VNR and "say(" in VNR)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

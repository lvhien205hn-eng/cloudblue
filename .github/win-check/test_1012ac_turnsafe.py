# -*- coding: utf-8 -*-
"""10/12ac — TURN cài an toàn + đọc nhật ký UDP từ xa (phần cpapi + web):
   1. cpapi: relay_host_ip (đọc lại cloudphone.conf · IPv4 · phân giải DNS hạn 2 giây · nhớ 60 giây · đổi RELAY_DIRECT tính lại)
   2. cpapi: rtclog_parse & rtclog_read (lọc dòng UDP · bỏ dòng có khoá · che IPv4/IPv6/tên miền/turn: · sum đủ 6 khoá · cắt 300 ký tự · giới hạn n · ưu tiên phat-hinh.log → bluestream.log · đuôi ≤ 6 MB · thân ≤ 600 KB)
   3. cpapi nguồn: CPAPI_CAPS · GET admin/node có caps + relay_host · GET admin/rtclog nằm sau kiểm tra admin
   4. index.html: vraTurnOk · vraTurn chặn thiếu caps · vra-turn-note · vra-fill · web-3.44 · 10/12ac
   5. cb-gen của cpapi.py ≥ 2026121022
   Chạy: python .github/win-check/test_1012ac_turnsafe.py"""
import ast, concurrent.futures, ipaddress, json, os, re, shutil, socket, sys, tempfile, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond:
        OK += 1; print("  ✓", name)
    else:
        FAIL += 1; print("  ✗", name, "→", str(extra)[:900])


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")


def pick(tree, names, g, fname="cpapi.py"):
    keep = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.name in names)
            or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=keep, type_ignores=[]), fname, "exec"), g)
    return g


CPA = rd("cpapi.py")
CPAM = ast.parse(CPA)
IDX = rd("blueroblox-site", "index.html")

td = tempfile.mkdtemp(prefix="ts1012ac-")
try:
    # ========================================================================= 1
    print("1. cpapi — relay_host_ip")
    gr = {
        "os": os, "re": re, "time": time, "socket": socket, "ipaddress": ipaddress,
        "concurrent": concurrent, "CONF": os.path.join(td, "missing.conf"),
    }
    pick(CPAM, {"_RHIP", "_RHIP_HOST_RX", "_conf_read", "_rhip_first_v4", "relay_host_ip"}, gr)
    relay_host_ip = gr["relay_host_ip"]

    f_ip = os.path.join(td, "c_ip.conf")
    open(f_ip, "w", encoding="utf-8").write("RELAY_DIRECT=203.0.113.10\n")
    ck("conf tạm RELAY_DIRECT=203.0.113.10 → '203.0.113.10'",
       relay_host_ip(path=f_ip, now=1000.0) == "203.0.113.10", relay_host_ip(path=f_ip, now=1000.0))

    f_port = os.path.join(td, "c_port.conf")
    open(f_port, "w", encoding="utf-8").write("﻿# máy chủ\nRELAY_DIRECT = 203.0.113.10:19090 \n")
    ck("RELAY_DIRECT thật dạng IP:cổng (vnrelay ghi '<IP>:<tls_base+N>', có BOM + dấu cách) → '203.0.113.10'",
       relay_host_ip(path=f_port, now=1100.0) == "203.0.113.10", relay_host_ip(path=f_port, now=1100.0))
    f_dport = os.path.join(td, "c_dport.conf")
    open(f_dport, "w", encoding="utf-8").write("RELAY_DIRECT=R2.Example.NET:19007\n")
    calls_p = []
    r_dp = relay_host_ip(path=f_dport, now=1200.0, resolve=lambda h: (calls_p.append(h), [(2, 1, 6, "", ("198.51.100.7", 0))])[1])
    ck("tên miền:cổng (chữ hoa) → bỏ cổng, đổi chữ thường rồi mới phân giải (dạng getaddrinfo thật)",
       r_dp == "198.51.100.7" and calls_p == ["r2.example.net"], (r_dp, calls_p))
    calls_b, got_b = [], {}
    for i, bad in enumerate(("999.1.1.1", "1.2.3", "999.1.1.1:19007", "1.2.3:19007", "203.0.113.10:99999", "[2001:db8::1]:19007")):
        f_bad = os.path.join(td, "c_bad%d.conf" % i)
        open(f_bad, "w", encoding="utf-8").write("RELAY_DIRECT=%s\n" % bad)
        got_b[bad] = relay_host_ip(path=f_bad, now=1300.0 + i, resolve=lambda h: (calls_b.append(h), [(2, 1, 6, "", ("198.51.100.8", 0))])[1])
    ck("số không phải IPv4 chuẩn (999.1.1.1, 1.2.3, có / không cổng), cổng 6 chữ số, IPv6 → '' và KHÔNG đưa DNS",
       all(v == "" for v in got_b.values()) and calls_b == [], (got_b, calls_b))

    f_dom = os.path.join(td, "c_dom.conf")
    open(f_dom, "w", encoding="utf-8").write("RELAY_DIRECT=r2.example.net\n")
    calls = []

    def res_ok(h):
        calls.append(h)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("198.51.100.7", 0))]

    r1 = relay_host_ip(path=f_dom, now=2000.0, resolve=res_ok)
    ck("RELAY_DIRECT=r2.example.net + resolve giả → '198.51.100.7'",
       r1 == "198.51.100.7" and calls == ["r2.example.net"], (r1, calls))

    r2 = relay_host_ip(path=f_dom, now=2030.0, resolve=res_ok)
    ck("nhớ 60 giây: gọi 2 lần (cách 30 giây) chỉ phân giải 1 lần",
       r2 == "198.51.100.7" and len(calls) == 1, (r2, calls))

    r3 = relay_host_ip(path=f_dom, now=2061.0, resolve=res_ok)
    ck("quá 60 giây → phân giải lại",
       r3 == "198.51.100.7" and len(calls) == 2, (r3, calls))

    open(f_dom, "w", encoding="utf-8").write("RELAY_DIRECT=r3.example.net\n")
    r4 = relay_host_ip(path=f_dom, now=2070.0, resolve=lambda h: (calls.append(h), [(socket.AF_INET, 0, 0, "", ("203.0.113.55", 0))])[1])
    ck("đổi RELAY_DIRECT trong file → tính lại ngay dù chưa hết 60 giây",
       r4 == "203.0.113.55" and calls[-1] == "r3.example.net", (r4, calls))

    f_err = os.path.join(td, "c_err.conf")
    open(f_err, "w", encoding="utf-8").write("RELAY_DIRECT=bad.example.net\n")

    def res_err(h):
        raise OSError("dns failed")

    ck("resolve ném lỗi → '' (không ném ngoại lệ)",
       relay_host_ip(path=f_err, now=3000.0, resolve=res_err) == "")

    f_slow = os.path.join(td, "c_slow.conf")
    open(f_slow, "w", encoding="utf-8").write("RELAY_DIRECT=slow.example.net\n")

    ev_slow = threading.Event()

    def res_slow(h):
        ev_slow.wait(5.0)                                        # DNS treo 5 giây
        return [(socket.AF_INET, 0, 0, "", ("198.51.100.9", 0))]

    t0 = time.monotonic()
    r_slow = relay_host_ip(path=f_slow, now=4000.0, resolve=res_slow)
    dt_slow = time.monotonic() - t0
    ev_slow.set()
    ck("DNS treo 5 giây → '' sau ~2 giây (hạn 2 giây chạy thật, không chờ luồng DNS)",
       r_slow == "" and 1.8 <= dt_slow < 2.5, (r_slow, round(dt_slow, 3)))
    calls_c = []
    r_c = relay_host_ip(path=f_slow, now=4030.0, resolve=lambda h: (calls_c.append(h), [(2, 1, 6, "", ("198.51.100.9", 0))])[1])
    ck("kết quả '' (DNS hỏng / quá giờ) cũng nhớ 60 giây → mở hộp liên tục không tạo luồng DNS mới",
       r_c == "" and calls_c == [], (r_c, calls_c))

    f_empty = os.path.join(td, "c_empty.conf")
    open(f_empty, "w", encoding="utf-8").write("RELAY_DIRECT=\n")
    ck("RELAY_DIRECT rỗng hoặc không có file → ''",
       relay_host_ip(path=f_empty, now=5000.0) == ""
       and relay_host_ip(path=os.path.join(td, "khong-ton-tai.conf"), now=5000.0) == "")

    # ========================================================================= 2
    print("2. cpapi — rtclog_parse + rtclog_read")
    gl = {"os": os, "re": re, "json": json, "ipaddress": ipaddress, "HOME": td, "NODE_ID": "test-node"}
    pick(CPAM, {
        "RTCLOG_MAX_BYTES", "RTCLOG_MAX_BODY", "RTCLOG_KEEP", "RTCLOG_DROP", "RTCLOG_SUM_PAT",
        "_RTCLOG_TURN_RX", "_RTCLOG_DOM_RX", "_RTCLOG_V6B_RX", "_RTCLOG_V6_RX", "_RTCLOG_V4_RX",
        "_rtclog_sub_v6", "_rtclog_sub_v4", "rtclog_parse", "rtclog_read",
    }, gl)
    rtclog_parse = gl["rtclog_parse"]
    rtclog_read = gl["rtclog_read"]

    sample = "\n".join([                                         # dòng mô phỏng ĐÚNG mẫu chữ bluestream in ra (xem kiểm "chuỗi khớp bluestream" bên dưới)
        "04:01:00 dòng thường không liên quan tới mạng",
        "04:01:01   Máy 1: hình đi đường UDP ✓ (web thấy hình sau 812 ms · qua 203.0.113.10:19007)",
        "04:01:02 đường UDP: gửi TURN turn:r1.cloudblue.vn:3478?transport=udp tới fast.blueroblox.shop và foo.trycloudflare.com",
        "04:01:03 đường UDP: RELAY_TURN_KEY=secret12345",
        "04:01:04 TURN Key=abc123 không được lọt",
        "04:01:05 cbrtc TOKEN=xyz789 không được lọt",
        "04:01:06 đường UDP password=pw123 không được lọt",
        "04:01:07 TURN pass=pw456 không được lọt",
        "04:01:08   Máy 1: đường UDP — GCC báo nghẽn (trễ tăng · đang gửi 2900 kbps) → hạ ngay 3000 → 2400 kbps (tại chỗ) từ 198.51.100.7",
        "04:01:09   Máy 1: đường UDP trễ dồn +312 ms · peer 2001:db8::1 và [2001:db8::]:3478 → hạ ngay 2400 → 1200 kbps (tại chỗ)",
        "04:01:10   Máy 1: đường UDP yên (trễ dồn 3 ms, mất 0.0%) → tăng 1200 → 1430 kbps",
        "04:01:11   Máy 1: đường UDP chập chờn (3 lần hạ / 10 phút) → giữ trần 1900 kbps trong 120 giây",
        "04:01:12   Máy 1: hình về đường TCP (timeout)",
        "04:01:13   Máy 1: mức mạng yếu đã nhớ (1800 kbps, 3 phút trước) → bắt đầu 1800 kbps, không giữ trần cũ",
        "04:01:14 cbrtc " + ("A" * 400),
    ])
    lines_all, s_all = rtclog_parse(sample, 100)
    joined = "\n".join(lines_all)
    ck("rtclog_parse: lọc đúng dòng (giữ 8 dòng hợp lệ, bỏ dòng thường, dòng TCP '… không giữ trần cũ' và 5 dòng có khoá — không phân biệt hoa thường)",
       len(lines_all) == 8 and "dòng thường" not in joined and "không giữ trần cũ" not in joined
       and not any(k in joined.lower() for k in ("relay_turn_key", "secret12345", "key=", "token=", "password=", "pass=")),
       (len(lines_all), lines_all))
    ck("rtclog_parse: che đủ IPv4 (+cổng), IPv6, tên miền, turn: và giữ dấu giờ 04:01:01",
       "203.0.113.10" not in joined and "19007" not in joined and "198.51.100.7" not in joined
       and "2001:db8" not in joined
       and "cloudblue.vn" not in joined and "blueroblox.shop" not in joined and "trycloudflare.com" not in joined
       and "turn:<host>" in joined and "<host>" in joined and "x.x.x.x" in joined and "x:x" in joined
       and lines_all[0].startswith("04:01:01"),
       lines_all)
    ck("rtclog_parse: sum đếm đúng 6 khoá (cut=1 — dòng R_CONG chỉ tính cong như vt2h · up=1 · cong=1 · fall=1 · on=1 · hold=1 — không tính dòng cũ 'không giữ trần cũ')",
       s_all == {"cut": 1, "up": 1, "cong": 1, "fall": 1, "on": 1, "hold": 1}, s_all)
    BSS_ = rd("windows", "bluestream.py")
    pats = [p for _, p in gl["RTCLOG_SUM_PAT"]]
    ck("chuỗi đếm khớp ĐÚNG chữ bluestream in ra (cùng dạng NFC): " + " · ".join(pats),
       all(p in BSS_ for p in pats) and all(__import__("unicodedata").is_normalized("NFC", p) for p in pats + list(gl["RTCLOG_KEEP"])),
       [p for p in pats if p not in BSS_])
    mk, _ = rtclog_parse("04:00:12 đường UDP [2001:db8::1]:8189 · ::ffff:203.0.113.5 · 2001:db8::5 · 203.0.113.9 · 198.51.100.4:3478 lúc 04:00:12", 10)
    ck("che IPv6 trong [] có cổng · ::ffff:IPv4 · IPv6 trần · IPv4 có / không cổng — giờ '04:00:12' giữ nguyên",
       mk == ["04:00:12 đường UDP x:x · x:x · x:x · x.x.x.x · x.x.x.x lúc 04:00:12"], mk)
    mp, _ = rtclog_parse("đường UDP ::ffff:10.0.0.1:443 · fe80::1%12 · 12:30:45 · 2001:db8::1.", 10)
    ck("::ffff:IPv4 có cổng không lọt đuôi IPv4 · IPv6 có %card · giờ 12:30:45 giữ nguyên · dấu chấm cuối câu giữ nguyên",
       mp == ["đường UDP x:x · x:x · 12:30:45 · x:x."], mp)
    edge, _ = rtclog_parse("đường UDP " + "a" * 285 + " 203.0.113.77:19007 r9.cloudblue.vn", 10)
    ck("che xong rồi mới cắt 300 ký tự (IP ở mép dòng không lọt nửa số)",
       len(edge) == 1 and len(edge[0]) <= 300 and "203" not in edge[0] and "113" not in edge[0], edge)
    lines_3, s_3 = rtclog_parse(sample, 3)
    ck("rtclog_parse: giới hạn n=3 trả đúng 3 dòng cuối nhưng sum vẫn đếm trên toàn bộ dòng đã lọc",
       len(lines_3) == 3 and lines_3 == lines_all[-3:] and s_3 == s_all, (len(lines_3), s_3))
    ck("rtclog_parse: dòng dài bị cắt ≤ 300 ký tự",
       all(len(x) <= 300 for x in lines_all) and len(lines_all[-1]) == 300, [len(x) for x in lines_all])

    # rtclog_read: ưu tiên phat-hinh.log → bluestream.log → không có file
    r_none = rtclog_read(td, 50)
    ck("rtclog_read: không có log → file='', lines=[], sum toàn 0, có error",
       r_none["file"] == "" and r_none["lines"] == [] and all(v == 0 for v in r_none["sum"].values()) and r_none.get("error"), r_none)
    log_dir = os.path.join(td, "logs"); os.makedirs(log_dir, exist_ok=True)
    open(os.path.join(log_dir, "bluestream.log"), "w", encoding="utf-8").write("04:02:00 cbrtc fallback\n")
    r_fb = rtclog_read(td, 50)
    ck("rtclog_read: chỉ có bluestream.log → đọc bluestream.log",
       r_fb["file"] == "bluestream.log" and len(r_fb["lines"]) == 1, r_fb)
    open(os.path.join(log_dir, "phat-hinh.log"), "w", encoding="utf-8").write("04:03:00 hình đi đường UDP ✓\n")
    r_pri = rtclog_read(td, 50)
    ck("rtclog_read: có cả hai → ưu tiên phat-hinh.log",
       r_pri["file"] == "phat-hinh.log" and r_pri["sum"]["on"] == 1, r_pri)

    # ========================================================================= 3
    print("3. Nguồn cpapi.py — CPAPI_CAPS · GET node · GET rtclog")
    gver = {}
    pick(CPAM, {"CPAPI_VER", "CPAPI_CAPS"}, gver)
    ck("CPAPI_VER giữ nguyên '10/12j' · CPAPI_CAPS bắt đầu bằng ('turn', 'rtclog') (11/12j thêm 'relaycheck')",
       gver["CPAPI_VER"] == "10/12j" and tuple(gver["CPAPI_CAPS"][:2]) == ("turn", "rtclog"), {k: gver.get(k) for k in ("CPAPI_VER", "CPAPI_CAPS")})

    i_node = CPA.index('if act == "node" and self.command == "GET":')
    node_blk = CPA[i_node:i_node + 650]
    ck('GET admin/node có "caps": list(CPAPI_CAPS) và "relay_host": relay_host_ip()',
       '"caps": list(CPAPI_CAPS)' in node_blk and '"relay_host": relay_host_ip()' in node_blk, node_blk)

    i_adm = CPA.index('if parts and parts[0] == "admin":')
    i_chk = CPA.index('if not me["admin"]:', i_adm)
    i_rtc = CPA.index('if act == "rtclog" and self.command == "GET":')
    ck("nhánh GET admin/rtclog nằm SAU kiểm tra admin",
       i_adm < i_chk < i_rtc, (i_adm, i_chk, i_rtc))

    i_ph = CPA.index('"phat-hinh.log"')
    i_bs = CPA.index('"bluestream.log"')
    ck("rtclog đọc phat-hinh.log trước rồi mới tới bluestream.log · tối đa 6 MB",
       i_ph < i_bs and gl["RTCLOG_MAX_BYTES"] == 6 * 1024 * 1024 and gl["RTCLOG_MAX_BODY"] == 600 * 1024,
       (i_ph, i_bs, gl["RTCLOG_MAX_BYTES"], gl["RTCLOG_MAX_BODY"]))

    # ========================================================================= 4
    print("4. blueroblox-site/index.html — khoá nút TURN + gợi ý điền IP VPS + web-3.44")
    i_tok = IDX.index("function vraTurnOk()")
    tok_blk = IDX[i_tok:i_tok + 220]
    ck("vraTurnOk dùng NMG.caps (Array.isArray + includes('turn'))",
       "NMG.caps" in tok_blk and "Array.isArray(NMG.caps)" in tok_blk and '.includes("turn")' in tok_blk, tok_blk)

    i_vt = IDX.index("async function vraTurn()")
    vt_blk = IDX[i_vt:i_vt + 220]
    ck("vraTurn chặn ở đầu hàm khi thiếu caps (!vraTurnOk() → toast + return)",
       "if (!vraTurnOk())" in vt_blk and "toast(" in vt_blk and "return;" in vt_blk, vt_blk)

    ck("có phần tử vra-turn-note, nút vra-fill và chuỗi 'web-3.44 · 10/12ac' (vẫn giữ 'web-3.43 · 10/12aa')",
       'id="vra-turn-note"' in IDX and 'id="vra-fill"' in IDX
       and "web-3.44 · 10/12ac" in IDX and "web-3.43 · 10/12aa" in IDX
       and '$("vra-fill")' in IDX)

    # ========================================================================= 5
    print("5. cb-gen của cpapi.py")
    m_gen = re.search(r"cb-gen:\s*(\d+)", CPA.splitlines()[1])
    gen_val = int(m_gen.group(1)) if m_gen else 0
    ck("cb-gen ở dòng 2 của cpapi.py ≥ 2026121022", gen_val >= 2026121022, CPA.splitlines()[1])
finally:
    shutil.rmtree(td, ignore_errors=True)

print(f"\n{OK}/{OK + FAIL} đạt")
sys.exit(1 if FAIL else 0)

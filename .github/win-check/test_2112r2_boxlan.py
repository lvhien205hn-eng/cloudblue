# -*- coding: utf-8 -*-
"""21/12r2 · #35: Box P30 về LAN mà 0 bo lên — kiểm realnet.py (DHCP DISCOVER/parse/IPv4/judge/box_net_check) + tích hợp real_api/sua-may-that (không cần mạng/Admin)."""
import importlib.util
import json
import os
import re
import socket
import struct
import sys

R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(R, "realphone"))
import realnet as RN

n = 0


def ok(cond, msg):
    global n
    if not cond:
        print("✗", msg)
        sys.exit(1)
    n += 1


def _mk_dhcp(op=1, mtype=1, xid=b"\x11\x22\x33\x44", mac=b"\xaa\xbb\xcc\xdd\xee\xff",
             yiaddr="0.0.0.0", server="", want="", host="", vendor="", extra_opts=b""):
    head = (
        struct.pack("!BBBB", op, 1, 6, 0)
        + xid
        + struct.pack("!HH", 0, 0x8000)
        + b"\x00\x00\x00\x00"
        + socket.inet_aton(yiaddr)
        + b"\x00" * 8
        + mac + b"\x00" * 10
        + b"\x00" * 192
        + b"\x63\x82\x53\x63"
    )
    opts = bytearray()
    if mtype is not None:
        opts += bytes([53, 1, mtype])
    if server:
        opts += bytes([54, 4]) + socket.inet_aton(server)
    if want:
        opts += bytes([50, 4]) + socket.inet_aton(want)
    if host:
        hb = host.encode("utf-8")
        opts += bytes([12, len(hb)]) + hb
    if vendor:
        vb = vendor.encode("utf-8")
        opts += bytes([60, len(vb)]) + vb
    opts += extra_opts
    opts.append(255)
    pkt = head + bytes(opts)
    if len(pkt) < 300:
        pkt += b"\x00" * (300 - len(pkt))
    return pkt


def _mk_ipv4_udp(payload, src="192.0.2.10", dst="255.255.255.255", sport=68, dport=67,
                 proto=17, ihl_bytes=20):
    assert ihl_bytes >= 20 and ihl_bytes % 4 == 0
    ihl_words = ihl_bytes // 4
    udp = struct.pack("!HHHH", sport, dport, 8 + len(payload), 0) + payload if proto == 17 else payload
    tot_len = ihl_bytes + len(udp)
    ip_hdr = struct.pack(
        "!BBHHHBBH4s4s",
        (4 << 4) | ihl_words,
        0,
        tot_len,
        0,
        0,
        64,
        proto,
        0,
        socket.inet_aton(src),
        socket.inet_aton(dst),
    ) + b"\x00" * (ihl_bytes - 20)
    return ip_hdr + udp


# 1) build_discover <-> parse_dhcp
xid = b"\xde\xad\xbe\xef"
mac = b"\x02\x11\x22\x33\x44\x55"
disc = RN.build_discover(xid, mac)
ok(len(disc) >= 300, "build_discover đệm tối thiểu 300 byte")
ok(struct.unpack("!H", disc[10:12])[0] == 0x8000, "build_discover bật cờ broadcast 0x8000")
ok(disc[236:240] == b"\x63\x82\x53\x63", "build_discover có magic DHCP")
ok(bytes([55, 3, 1, 3, 6]) in disc[240:], "build_discover có option 55=(1,3,6)")
p = RN.parse_dhcp(disc)
ok(
    p is not None
    and p["op"] == 1
    and p["type"] == 1
    and p["xid"] == xid
    and p["mac"] == "02:11:22:33:44:55"
    and p["yiaddr"] == "0.0.0.0",
    "build_discover <-> parse_dhcp khớp đầy đủ",
)

# 2) parse_dhcp: gói đầy đủ + pad 0 + stop ở 255 + gói cụt / rác / rỗng
full = _mk_dhcp(
    op=2,
    mtype=2,
    xid=b"\x01\x02\x03\x04",
    mac=b"\xaa\xbb\xcc\x11\x22\x33",
    yiaddr="192.0.2.55",
    server="192.0.2.1",
    want="192.0.2.55",
    host="android-box01",
    vendor="android-dhcp-12",
    extra_opts=b"\x00\x00",
)
pf = RN.parse_dhcp(full)
ok(
    pf is not None
    and pf["op"] == 2
    and pf["type"] == 2
    and pf["yiaddr"] == "192.0.2.55"
    and pf["server"] == "192.0.2.1"
    and pf["want"] == "192.0.2.55"
    and pf["host"] == "android-box01"
    and pf["vendor"] == "android-dhcp-12",
    "parse_dhcp đọc đủ các option 53/54/50/12/60",
)

# pad 0 trước option 53 và option sau 255 bị bỏ qua
pad_pkt = _mk_dhcp(mtype=None, extra_opts=b"\x00\x00\x35\x01\x03\xff\x0c\x04igno")
pp = RN.parse_dhcp(pad_pkt)
ok(pp is not None and pp["type"] == 3 and pp["host"] == "", "parse_dhcp bỏ qua pad 0 và dừng tại 255")

# Cắt gói ở mọi độ dài 0..len: không bao giờ văng lỗi; ngắn hơn 243 (chưa đủ opt 53) phải trả None
for k in range(len(disc) + 1):
    r_cut = RN.parse_dhcp(disc[:k])
    if k < 243:
        ok(r_cut is None, f"parse_dhcp gói cụt len={k} phải là None")
    else:
        ok(r_cut is None or isinstance(r_cut, dict), f"parse_dhcp len={k} hợp lệ")

# Gói cụt ngay giữa chiều dài option và thân option
trunc_opt = full[:240] + bytes([12, 10]) + b"abc"  # thiếu opt 53 + cắt ngang opt 12
ok(RN.parse_dhcp(trunc_opt) is None, "parse_dhcp chịu được option cụt thiếu opt 53")
trunc_after53 = full[:240] + bytes([53, 1, 1, 60, 20]) + b"android"
ta = RN.parse_dhcp(trunc_after53)
ok(ta is not None and ta["type"] == 1 and ta["vendor"] == "", "parse_dhcp chịu được option cụt sau opt 53")

# Rỗng, rác, sai magic, op sai, thiếu opt 53
ok(RN.parse_dhcp(b"") is None and RN.parse_dhcp(b"\xff" * 400) is None, "rỗng và rác → None")
ok(RN.parse_dhcp(None) is None, "None → None")
bad_magic = bytearray(disc)
bad_magic[236:240] = b"\x00\x00\x00\x00"
ok(RN.parse_dhcp(bytes(bad_magic)) is None, "sai magic → None")
bad_op = bytearray(disc)
bad_op[0] = 3
ok(RN.parse_dhcp(bytes(bad_op)) is None, "op không phải 1/2 → None")
no_opt53 = _mk_dhcp(mtype=None)
ok(RN.parse_dhcp(no_opt53) is None, "thiếu option 53 → None")

# 3) parse_ip_packet: IHL=20, IHL=24, TCP → None, cổng khác → None, rác → None
ip20 = _mk_ipv4_udp(disc, src="192.0.2.20", dst="255.255.255.255", sport=68, dport=67, ihl_bytes=20)
p20 = RN.parse_ip_packet(ip20)
ok(p20 is not None and p20["src"] == "192.0.2.20" and p20["dst"] == "255.255.255.255" and p20["type"] == 1, "parse_ip_packet IHL=20")

ip24 = _mk_ipv4_udp(full, src="192.0.2.1", dst="192.0.2.55", sport=67, dport=68, ihl_bytes=24)
p24 = RN.parse_ip_packet(ip24)
ok(p24 is not None and p24["src"] == "192.0.2.1" and p24["dst"] == "192.0.2.55" and p24["type"] == 2, "parse_ip_packet IHL=24")

ip_tcp = _mk_ipv4_udp(disc, proto=6, ihl_bytes=20)
ok(RN.parse_ip_packet(ip_tcp) is None, "parse_ip_packet TCP → None")

ip_dns = _mk_ipv4_udp(disc, sport=5353, dport=53, proto=17, ihl_bytes=20)
ok(RN.parse_ip_packet(ip_dns) is None, "parse_ip_packet UDP cổng khác → None")

ok(RN.parse_ip_packet(b"") is None and RN.parse_ip_packet(b"\x60" + b"\x00" * 60) is None, "parse_ip_packet rỗng/IPv6 → None")
for k in range(0, min(60, len(ip20))):
    ok(RN.parse_ip_packet(ip20[:k]) is None, f"parse_ip_packet cụt len={k} → None")

# 4) is_phone
ok(RN.is_phone({"vendor": "android-dhcp-12", "host": ""}) is True, "is_phone vendor android-dhcp")
ok(RN.is_phone({"vendor": "ANDROID-DHCP-14", "host": ""}) is True, "is_phone vendor hoa/thường")
ok(RN.is_phone({"vendor": "dhcpcd-5.5.6", "host": ""}) is True, "is_phone vendor dhcpcd")
ok(RN.is_phone({"vendor": "", "host": "android-abc123"}) is True, "is_phone host android")
ok(RN.is_phone({"vendor": "", "host": "Galaxy-S9"}) is True, "is_phone host galaxy")
ok(RN.is_phone({"vendor": "MSFT 5.0", "host": "DESKTOP-XYZ"}) is False, "is_phone không nhận máy tính Windows")
ok(RN.is_phone({}) is False and RN.is_phone(None) is False, "is_phone an toàn với rỗng/None")

# 5) judge — đủ 7 nhánh
def _ev(tp, mac_s="aa:bb:cc:dd:ee:01", vendor="android-dhcp-12", host="", op=1):
    return {"t": 1.0, "op": op, "type": tp, "mac": mac_s, "src": "0.0.0.0", "server": "", "want": "", "host": host, "vendor": vendor}

# Nhánh 1: mode == "none"
j1 = RN.judge({"mode": "none", "listened_s": 0.0, "offers": [], "events": []})
ok(j1["state"] == "khong_nghe_duoc" and j1["action"] == "" and "Admin" in j1["text"], "judge nhánh 1: khong_nghe_duoc")

# Nhánh 2: n_req > 0 and n_open == 0 (gồm cả REQUEST và ACK không có vendor nhưng trùng MAC bo)
j2 = RN.judge({
    "mode": "raw",
    "listened_s": 30.0,
    "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
    "events": [
        _ev(1, "aa:bb:cc:dd:ee:01"),
        _ev(3, "aa:bb:cc:dd:ee:01"),
        _ev(1, "aa:bb:cc:dd:ee:02"),
        _ev(5, "aa:bb:cc:dd:ee:02", vendor="", op=2),
    ],
}, n_open=0)
ok(j2["state"] == "co_ip_chua_mo_adb" and j2["n_ask"] == 2 and j2["n_req"] == 2 and "5555" in j2["text"] and "ĐÚP" in j2["action"], "judge nhánh 2: co_ip_chua_mo_adb")

# Nhánh 3: n_ask > 0, n_req == 0, có offers
j3 = RN.judge({
    "mode": "raw",
    "listened_s": 40.0,
    "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
    "events": [_ev(1, "aa:bb:cc:dd:ee:01"), _ev(1, "aa:bb:cc:dd:ee:02")],
})
ok(j3["state"] == "modem_khong_tra_loi_bo" and j3["n_ask"] == 2 and j3["n_req"] == 0 and "modem" in j3["action"].lower(), "judge nhánh 3: modem_khong_tra_loi_bo")

# Nhánh 4: n_ask > 0, không offers
j4 = RN.judge({
    "mode": "raw",
    "listened_s": 40.0,
    "offers": [],
    "events": [_ev(1, "aa:bb:cc:dd:ee:01")],
})
ok(j4["state"] == "modem_im" and j4["n_ask"] == 1 and j4["n_req"] == 0 and "DHCP" in j4["action"], "judge nhánh 4: modem_im")

# Nhánh 5: n_ask == 0, có offers
j5 = RN.judge({
    "mode": "raw",
    "listened_s": 150.0,
    "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
    "events": [_ev(1, "11:22:33:44:55:66", vendor="MSFT 5.0", host="PC-1")],
})
ok(j5["state"] == "chua_nghe_du" and j5["n_ask"] == 0 and "150" in j5["text"] and "9 phút" in j5["text"] and "ĐÚP" in j5["action"], "judge nhánh 5 (150s): chua_nghe_du")

j5_569 = RN.judge({
    "mode": "raw",
    "listened_s": 569.0,
    "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
    "events": [],
})
ok(j5_569["state"] == "chua_nghe_du" and j5_569["n_ask"] == 0 and "569" in j5_569["text"] and "9 phút" in j5_569["text"] and "ĐÚP" in j5_569["action"], "judge nhánh 5 (569s): chua_nghe_du")

for _sec in (570.0, 600.0):
    j5_long = RN.judge({
        "mode": "raw",
        "listened_s": _sec,
        "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
        "events": [],
    })
    ok(
        j5_long["state"] == "day_box_chua_thong"
        and j5_long["n_ask"] == 0
        and str(int(_sec)) in j5_long["text"]
        and "Dây LAN" in j5_long["action"],
        f"judge nhánh 5 ({int(_sec)}s): day_box_chua_thong",
    )

# Nhánh 6: còn lại (không thấy bo, không thấy offer)
j6 = RN.judge({
    "mode": "raw",
    "listened_s": 60.0,
    "offers": [],
    "events": [],
})
ok(j6["state"] == "khong_thay_gi" and j6["n_ask"] == 0 and j6["n_req"] == 0 and "DHCP" in j6["action"], "judge nhánh 6: khong_thay_gi")

# Nhánh 7: mode == "udp67" thêm hậu tố chế độ hạn chế
j7 = RN.judge({
    "mode": "udp67",
    "listened_s": 25.0,
    "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
    "events": [],
})
ok(j7["state"] == "chua_nghe_du" and j7["text"].endswith(" (nghe chế độ hạn chế, có thể sót)"), "judge nhánh 7: hậu tố udp67")

# 6) listen với IP không có quyền (TEST-NET-1 192.0.2.1) trong thời gian nhỏ -> dict hợp lệ & json.dumps được
lr = RN.listen("192.0.2.1", seconds=1, min_s=0)
ok(
    isinstance(lr, dict)
    and lr.get("mode") in ("none", "udp67", "raw")
    and isinstance(lr.get("offers"), list)
    and isinstance(lr.get("events"), list)
    and isinstance(lr.get("probe"), bool)
    and isinstance(lr.get("listened_s"), (int, float)),
    "listen trả dict đúng cấu trúc",
)
ok(isinstance(json.dumps(lr), str), "listen json.dumps được (không có bytes)")

# 7) box_net_check: không ném lỗi khi listen hỏng + MAC in ra đã che + giới hạn 20 bo
_orig_listen = RN.listen
try:
    RN.listen = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom-test"))
    eb = RN.box_net_check("192.0.2.1", seconds=1)
    ok(eb["judge"]["state"] == "loi" and "boom-test" in eb["judge"]["text"] and eb["lines"][0].startswith("🔎 Mạng Box:"), "box_net_check bắt lỗi không ném ra ngoài")

    fake_evs = [_ev(1, f"aa:bb:cc:dd:ee:{i:02x}", vendor="android-dhcp-12") for i in range(25)]
    RN.listen = lambda *a, **k: {
        "mode": "raw",
        "listened_s": 25.0,
        "probe": True,
        "offers": [{"server": "192.0.2.1", "ip": "192.0.2.99"}],
        "events": fake_evs,
        "error": "",
    }
    mb = RN.box_net_check("192.0.2.1", seconds=25)
    joined = "\n".join(mb["lines"])
    ok("🔎 Mạng Box:" in joined and "👉 " in joined, "box_net_check có dòng kết luận và gợi ý")
    ok("aa:bb:cc:dd:ee:00" not in joined and "aa:bb:cc…00" in joined, "MAC in ra đã được che (3 byte đầu + … + byte cuối)")
    bo_lines = [ln for ln in mb["lines"] if ln.strip().startswith("• Bo ")]
    ok(len(bo_lines) == 20, f"box_net_check giới hạn tối đa 20 dòng bo (got {len(bo_lines)})")
finally:
    RN.listen = _orig_listen

# 8) Kiểm tra sua-may-that.py, real_api.py, realnet.py và tách biệt hoàn toàn khỏi windows/sua-tat-ca.py
rd = lambda *p: open(os.path.join(R, *p), encoding="utf-8").read()
sua_src = rd("realphone", "sua-may-that.py")
api_src = rd("realphone", "real_api.py")
net_src = rd("realphone", "realnet.py")
cp_sua_src = rd("windows", "sua-tat-ca.py")

spec = importlib.util.spec_from_file_location("sua_may_that_mod", os.path.join(R, "realphone", "sua-may-that.py"))
sua = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sua)

ok(sua.VER in ("21/12r3", "21/12r4", "21/12r5", "21/12r6", "21/12r7", "21/12r8", "21/12r9", "21/12r10", "22/12r1", "22/12r2", "22/12r3", "22/12r4", "22/12r5", "22/12r6", "22/12r7", "22/12r8", "22/12r9", "23/12r1", "23/12r2", "26/12r1", "27/12r1", "29/12r1", "29/12r2", "30/12r1", "30/12r2", "30/12r3", "30/12r4", "31/12r1", "31/12r2", "31/12r3", "31/12r4", "01/01r1", "01/01r2", "01/01r3", "01/01r4", "01/01r6", "01/01r7", "01/01r8", "02/01r5", "02/01r6", "02/01r7", "02/01r8", "02/01r9", "02/01r10", "02/01r1", "02/01r2", "03/01r1"), f"sua-may-that.py VER phải là 21/12r3..21/12r9 (got {sua.VER!r})")
ok(RN.REALNET_VER == "21/12r3", f"realnet.py REALNET_VER phải là 21/12r3 (got {RN.REALNET_VER!r})")
ok(any(row[0] == "realphone/realnet.py" and row[1] == "realnet.py" and row[2] == 'REALNET_VER = "21/12r3"' and row[3] == "cpapi" for row in sua.FILES), "FILES có realnet.py")
ok("realnet.py" in sua.MUST, "MUST có realnet.py")
ok("realnet.box_net_check(" in sua.MUST["cpapi.py"], "MUST['cpapi.py'] có realnet.box_net_check(")
ok(sua.NEW_WITH.get("realnet.py") == "realphone.py", "NEW_WITH có realnet.py -> realphone.py")

for mk in sua.MUST["realnet.py"]:
    ok(mk in net_src, f"realnet.py thiếu dấu MUST: {mk}")
for mk in sua.MUST["cpapi.py"]:
    ok(mk in api_src, f"real_api.py thiếu dấu MUST: {mk}")

sua_gen = sua.gen_of(sua_src.encode("utf-8"))
ok("cb-gen: 2026122103" in net_src and sua.gen_of(api_src.encode("utf-8")) >= 2026122103 and sua_gen >= 2026122103, f"số đời cb-gen đồng bộ (sua={sua_gen})")
ok("_REALNET_LOCK" in api_src and "Đang có lượt nghe mạng khác, bỏ qua." in api_src, "real_api.py có khoá chống chạy chồng realnet")
ok("min(600.0, net_s)" in api_src, "real_api.py có trần net_s 600 giây")
ok("realnet" not in cp_sua_src, "windows/sua-tat-ca.py KHÔNG chứa realnet (cô lập Cloud Phone)")

print(f"OK test_2112r2_boxlan: {n} phép kiểm")

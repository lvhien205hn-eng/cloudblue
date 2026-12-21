# -*- coding: utf-8 -*-
# cb-gen: 2026122103
"""realnet.py — Nghe gói xin IP (DHCP) của Box P30 ngay trên máy chủ máy thật (CHỈ MÁY THẬT, KHÔNG ĐỤNG CLOUD PHONE).

Chỉ nghe thụ động (và tuỳ chọn gửi tối đa 3 gói DHCP DISCOVER thăm dò với MAC cục bộ ngẫu nhiên — KHÔNG bao giờ gửi
DHCP REQUEST, KHÔNG làm máy chủ DHCP, KHÔNG lưu gói nào ngoài DHCP). Dùng để phân biệt dây LAN của Box chưa thông
vào mạng máy chủ hay modem không cấp IP cho các bo điện thoại.
"""
import secrets
import socket
import struct
import sys
import time

REALNET_VER = "21/12r3"
_DHCP_MAGIC = b"\x63\x82\x53\x63"
RETRY_MAX_S = 570.0  # Android 10 xin DHCP thưa gấp đôi dần tới 512 s ±10% (đo thật 543 s): nghe ngắn hơn thì chưa được kết luận hỏng dây
_MSG_NAMES = {
    1: "DISCOVER",
    2: "OFFER",
    3: "REQUEST",
    4: "DECLINE",
    5: "ACK",
    6: "NAK",
    7: "RELEASE",
    8: "INFORM",
}


def mask_mac(mac: str) -> str:
    """Che bớt MAC khi in/ghi log: chỉ giữ 3 byte đầu + '…' + byte cuối (vd aa:bb:cc…ff)."""
    s = str(mac or "").strip().lower()
    if not s:
        return "?"
    parts = s.split(":")
    if len(parts) >= 4:
        return f"{parts[0]}:{parts[1]}:{parts[2]}…{parts[-1]}"
    return s


def build_discover(xid: bytes, mac: bytes) -> bytes:
    """Tạo gói DHCP DISCOVER (chỉ thăm dò, cờ broadcast 0x8000, tối thiểu 300 byte)."""
    if not isinstance(xid, (bytes, bytearray)) or len(xid) != 4:
        raise ValueError("xid phải dài đúng 4 byte")
    if not isinstance(mac, (bytes, bytearray)) or len(mac) != 6:
        raise ValueError("mac phải dài đúng 6 byte")
    head = (
        struct.pack("!BBBB", 1, 1, 6, 0)   # op=1, htype=1, hlen=6, hops=0
        + bytes(xid)
        + struct.pack("!HH", 0, 0x8000)    # secs=0, flags=broadcast
        + b"\x00" * 16                     # ciaddr, yiaddr, siaddr, giaddr
        + bytes(mac) + b"\x00" * 10        # chaddr (16 byte)
        + b"\x00" * 192                    # sname (64) + file (128)
        + _DHCP_MAGIC
    )
    opts = bytes([53, 1, 1, 55, 3, 1, 3, 6, 255])
    pkt = head + opts
    if len(pkt) < 300:
        pkt += b"\x00" * (300 - len(pkt))
    return pkt


def parse_dhcp(b: bytes) -> dict | None:
    """Phân tích thân UDP DHCP. Trả None nếu gói ngắn, sai magic, op không phải 1/2 hoặc thiếu option 53."""
    if not isinstance(b, (bytes, bytearray, memoryview)):
        return None
    try:
        raw = bytes(b)
    except Exception:
        return None
    n = len(raw)
    if n < 240:
        return None
    if raw[236:240] != _DHCP_MAGIC:
        return None
    op = raw[0]
    if op not in (1, 2):
        return None
    hlen = raw[2]
    mac_len = min(hlen, 16) if hlen > 0 else 6
    mac = ":".join(f"{x:02x}" for x in raw[28:28 + mac_len])
    xid = raw[4:8]
    yiaddr = socket.inet_ntoa(raw[16:20])

    msg_type = None
    server = ""
    want = ""
    host = ""
    vendor = ""

    i = 240
    while i < n:
        opt = raw[i]
        if opt == 0:
            i += 1
            continue
        if opt == 255:
            break
        if i + 1 >= n:
            break
        ln = raw[i + 1]
        i += 2
        if i + ln > n:
            break
        val = raw[i:i + ln]
        i += ln
        if opt == 53 and ln >= 1:
            msg_type = val[0]
        elif opt == 54 and ln == 4:
            server = socket.inet_ntoa(val)
        elif opt == 50 and ln == 4:
            want = socket.inet_ntoa(val)
        elif opt == 12:
            host = val.decode("utf-8", "replace").strip("\x00").strip()
        elif opt == 60:
            vendor = val.decode("utf-8", "replace").strip("\x00").strip()

    if msg_type is None:
        return None
    return {
        "op": op,
        "type": msg_type,
        "xid": xid,
        "mac": mac,
        "yiaddr": yiaddr,
        "server": server,
        "want": want,
        "host": host,
        "vendor": vendor,
    }


def parse_ip_packet(d: bytes) -> dict | None:
    """Phân tích gói IPv4 thô; chỉ giữ gói UDP cổng 67/68 có nội dung DHCP hợp lệ."""
    if not isinstance(d, (bytes, bytearray, memoryview)):
        return None
    try:
        raw = bytes(d)
        n = len(raw)
        if n < 28:
            return None
        ver = raw[0] >> 4
        if ver != 4:
            return None
        ihl = (raw[0] & 0x0F) * 4
        if ihl < 20 or n < ihl + 8:
            return None
        if raw[9] != 17:  # UDP
            return None
        tot_len = struct.unpack("!H", raw[2:4])[0]
        if tot_len >= ihl + 8:
            ip_end = min(n, tot_len)
        elif tot_len == 0:
            ip_end = n
        else:
            return None
        if ip_end < ihl + 8:
            return None
        sport, dport, ulen, _ = struct.unpack("!HHHH", raw[ihl:ihl + 8])
        if sport not in (67, 68) and dport not in (67, 68):
            return None
        udp_end = min(ip_end, ihl + ulen) if ulen >= 8 else ip_end
        ev = parse_dhcp(raw[ihl + 8:udp_end])
        if ev is None:
            return None
        ev["src"] = socket.inet_ntoa(raw[12:16])
        ev["dst"] = socket.inet_ntoa(raw[16:20])
        return ev
    except Exception:
        return None


def is_phone(ev) -> bool:
    """Đoán xem gói DHCP có phải từ bo điện thoại Android hay không."""
    if not isinstance(ev, dict):
        return False
    vendor = str(ev.get("vendor") or "").strip().lower()
    host = str(ev.get("host") or "").strip().lower()
    if vendor.startswith(("android-dhcp", "dhcpcd")):
        return True
    if host.startswith(("android", "galaxy")):
        return True
    return False


def listen(ip, seconds=150.0, min_s=20.0, enough=3, now=time.time, log=None) -> dict:
    """Nghe gói DHCP trên card mạng `ip` (ưu tiên raw socket Windows, dự phòng UDP 67).

    Trả dict thuần JSON (không có bytes). Luôn tắt RCVALL_OFF và đóng socket trong finally.
    """
    def _log(msg):
        if callable(log):
            try:
                log(msg)
            except Exception:
                pass

    raw_sock = None
    udp67_sock = None
    probe_sock = None
    mode = "none"
    err = ""
    probe = False
    offers = []
    offer_keys = set()
    events = []
    seen_dedup = {}
    phone_macs = set()

    try:
        seconds = max(0.0, float(seconds))
    except Exception:
        seconds = 150.0
    try:
        min_s = max(0.0, float(min_s))
    except Exception:
        min_s = 20.0
    try:
        enough = max(0, int(enough))
    except Exception:
        enough = 3

    t0 = now()
    try:
        # 1) Ưu tiên mở raw socket (Windows Admin + SIO_RCVALL)
        try:
            sio = getattr(socket, "SIO_RCVALL", None)
            rcvall_on = getattr(socket, "RCVALL_ON", None)
            if sio is None or rcvall_on is None:
                raise OSError("SIO_RCVALL không có trên hệ điều hành này")
            s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IP)
            try:
                s.bind((str(ip), 0))
                s.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
                except OSError:
                    pass
                s.settimeout(0.5)
                s.ioctl(sio, rcvall_on)
                raw_sock = s
                mode = "raw"
            except Exception:
                try:
                    s.close()
                except Exception:
                    pass
                raise
        except Exception as e_raw:
            err = f"raw: {e_raw}"

        # 2) Dự phòng UDP cổng 67 nếu không mở được raw socket
        if mode == "none":
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    try:
                        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                    except OSError:
                        pass
                    s.bind(("0.0.0.0", 67))
                    s.settimeout(0.5)
                    udp67_sock = s
                    mode = "udp67"
                    err = ""
                except Exception:
                    try:
                        s.close()
                    except Exception:
                        pass
                    raise
            except Exception as e_udp:
                err = (err + "; " if err else "") + f"udp67: {e_udp}"

        if mode == "none":
            return {
                "mode": "none",
                "listened_s": round(max(0.0, now() - t0), 1),
                "probe": False,
                "offers": [],
                "events": [],
                "error": err,
            }

        # 3) Socket thăm dò cổng 68: chỉ gửi DISCOVER (không bao giờ gửi REQUEST)
        my_xid = secrets.token_bytes(4)
        my_mac = bytes([0x02]) + secrets.token_bytes(5)
        discover_pkt = build_discover(my_xid, my_mac)
        try:
            ps = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                ps.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                ps.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                ps.bind((str(ip), 68))
                ps.setblocking(False)
                probe_sock = ps
                probe = True
            except Exception:
                try:
                    ps.close()
                except Exception:
                    pass
                probe = False
        except Exception:
            probe = False

        _log(f"[realnet] Bắt đầu nghe DHCP ({mode}, thăm dò={'có' if probe else 'không'}, tối đa {int(round(seconds))}s)…")

        def _handle_ev(ev, t_cur):
            if not ev:
                return
            xid = ev.get("xid", b"")
            if xid == my_xid:
                if ev.get("type") == 2:  # OFFER cho gói thăm dò của mình
                    srv = str(ev.get("server") or ev.get("src") or "")
                    yip = str(ev.get("yiaddr") or "")
                    ok_key = (srv, yip)
                    if ok_key not in offer_keys:
                        offer_keys.add(ok_key)
                        offers.append({"server": srv, "ip": yip})
                return

            dk = (ev.get("mac", ""), xid, ev.get("type"), ev.get("op"))
            prev_t = seen_dedup.get(dk)
            if prev_t is not None and (t_cur - prev_t) < 1.0:
                return
            if len(seen_dedup) > 2000:
                cutoff = t_cur - 2.0
                for k_old in [k for k, tv in seen_dedup.items() if tv < cutoff]:
                    seen_dedup.pop(k_old, None)
            seen_dedup[dk] = t_cur

            if is_phone(ev) and ev.get("mac"):
                phone_macs.add(ev["mac"])

            if len(events) < 300:
                events.append({
                    "t": round(max(0.0, t_cur - t0), 2),
                    "op": int(ev.get("op") or 0),
                    "type": int(ev.get("type") or 0),
                    "mac": str(ev.get("mac") or ""),
                    "src": str(ev.get("src") or ""),
                    "server": str(ev.get("server") or ""),
                    "want": str(ev.get("want") or ""),
                    "host": str(ev.get("host") or ""),
                    "vendor": str(ev.get("vendor") or ""),
                })

        main_sock = raw_sock if raw_sock is not None else udp67_sock
        probe_times = (0.0, 4.0, 10.0)
        probe_idx = 0

        while True:
            t_cur = now()
            elapsed = t_cur - t0
            if elapsed >= seconds:
                break
            if elapsed >= min_s and enough > 0 and len(phone_macs) >= enough:
                break

            if probe_sock is not None and not offers and probe_idx < len(probe_times) and elapsed >= probe_times[probe_idx]:
                try:
                    probe_sock.sendto(discover_pkt, ("255.255.255.255", 67))
                except OSError:
                    pass
                probe_idx += 1

            if probe_sock is not None:
                for _ in range(16):
                    try:
                        pkt, addr = probe_sock.recvfrom(4096)
                    except (BlockingIOError, OSError):
                        break
                    ev = parse_dhcp(pkt)
                    if ev is not None:
                        ev["src"] = addr[0] if addr else ""
                        ev["dst"] = str(ip)
                        _handle_ev(ev, now())

            if probe_sock is not None and (offers or elapsed >= 15.0):      # hỏi xong → trả cổng 68 cho Windows (còn gia hạn IP của chính máy chủ)
                try:
                    probe_sock.close()
                except Exception:
                    pass
                probe_sock = None

            rem = seconds - (now() - t0)
            if rem <= 0:
                break
            try:
                main_sock.settimeout(min(0.5, max(0.01, rem)))
                pkt, addr = main_sock.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                time.sleep(0.05)      # card mạng vừa rớt → không quay vòng ăn hết CPU
                continue

            t_rx = now()
            if mode == "raw":
                ev = parse_ip_packet(pkt)
            else:
                ev = parse_dhcp(pkt)
                if ev is not None:
                    ev["src"] = addr[0] if addr else ""
                    ev["dst"] = "255.255.255.255"
            if ev is not None:
                _handle_ev(ev, t_rx)

        return {
            "mode": mode,
            "listened_s": round(max(0.0, now() - t0), 1),
            "probe": bool(probe),
            "offers": offers,
            "events": events,
            "error": err,
        }
    finally:
        if raw_sock is not None:
            try:
                sio = getattr(socket, "SIO_RCVALL", None)
                rcvall_off = getattr(socket, "RCVALL_OFF", None)
                if sio is not None and rcvall_off is not None:
                    raw_sock.ioctl(sio, rcvall_off)
            except Exception:
                pass
            try:
                raw_sock.close()
            except Exception:
                pass
        if udp67_sock is not None:
            try:
                udp67_sock.close()
            except Exception:
                pass
        if probe_sock is not None:
            try:
                probe_sock.close()
            except Exception:
                pass


def judge(res: dict, n_open: int = 0) -> dict:
    """Hàm thuần: từ kết quả listen() và số cổng 5555 mở, kết luận lỗi ở dây Box hay ở modem."""
    res = res if isinstance(res, dict) else {}
    mode = str(res.get("mode") or "none")
    events = res.get("events") or ()
    offers = res.get("offers") or ()
    listened_s = int(round(float(res.get("listened_s") or 0)))

    # Gom MAC bo điện thoại (kể cả gói ACK do modem trả không chứa vendor/host nhưng trùng MAC bo đã thấy)
    phone_macs = set()
    for ev in events:
        if isinstance(ev, dict) and ev.get("mac") and is_phone(ev):
            phone_macs.add(str(ev["mac"]).lower())

    ask_macs = set()
    req_macs = set()
    for ev in events:
        if not isinstance(ev, dict):
            continue
        mac = str(ev.get("mac") or "").lower()
        if not mac:
            continue
        if mac not in phone_macs and not is_phone(ev):
            continue
        tp = ev.get("type")
        if tp == 1:
            ask_macs.add(mac)
        elif tp in (3, 5):
            req_macs.add(mac)

    n_ask = len(ask_macs)
    n_req = len(req_macs)
    has_offers = len(offers) > 0

    if mode == "none":
        state = "khong_nghe_duoc"
        text = "Máy chủ không nghe được gói mạng (cần chạy bằng quyền Admin)."
        action = ""
    elif n_req > 0 and n_open == 0:
        state = "co_ip_chua_mo_adb"
        text = f"Bo đã được modem cấp IP ({n_req} bo) nhưng chưa mở cổng điều khiển 5555."
        action = "Chờ thêm 1–2 phút; vẫn 0 bo thì bấm ĐÚP nút Box về USB cho máy chủ mở lại cổng rồi bấm ĐÚP về LAN."
    elif n_req > 0 and n_open > 0:
        state = "co_ip"
        text = f"Bo đã được modem cấp IP ({n_req} bo) và đã mở cổng điều khiển 5555 ({n_open} bo)."
        action = ""
    elif n_ask > 0 and n_req == 0 and has_offers:
        state = "modem_khong_tra_loi_bo"
        text = f"Nghe thấy {n_ask} bo đang xin mạng nhưng modem chưa cấp, dù modem vẫn cấp cho máy chủ."
        action = "Khởi động lại modem/switch của Box; modem đầy chỗ (quá nhiều thiết bị) thì xoá bớt hoặc tăng dải cấp IP."
    elif n_ask > 0 and not has_offers:
        state = "modem_im"
        text = f"Nghe thấy {n_ask} bo đang xin mạng nhưng modem không trả lời ai."
        action = "Khởi động lại modem (mục DHCP phải đang bật)."
    elif n_ask == 0 and has_offers:
        if listened_s >= RETRY_MAX_S:
            state = "day_box_chua_thong"
            text = f"Modem vẫn cấp IP bình thường nhưng không nghe thấy bo nào của Box xin mạng trong {listened_s} giây."
            action = "Dây LAN của Box chưa vào chung mạng với máy chủ: cắm dây vào đúng modem/switch của máy chủ, đổi dây hoặc đổi cổng khác."
        else:
            state = "chua_nghe_du"
            text = f"Modem vẫn cấp IP bình thường; nghe {listened_s} giây chưa thấy bo nào của Box xin mạng (bo mất mạng lâu thì khoảng 9 phút mới xin lại một lần)."
            action = "Xem Box còn điện, đèn LAN sáng và dây cắm đúng modem/switch của máy chủ. Muốn biết ngay: bấm ĐÚP nút Box về USB, chờ 1 phút, bấm ĐÚP về LAN rồi bấm kiểm lại trong vòng 1 phút."
    else:
        state = "khong_thay_gi"
        text = f"Không nghe thấy bo nào xin mạng trong {listened_s} giây, modem cũng không trả lời máy chủ."
        action = "Kiểm dây Box và mục DHCP của modem."

    if mode == "udp67":
        text += " (nghe chế độ hạn chế, có thể sót)"

    return {
        "state": state,
        "n_ask": n_ask,
        "n_req": n_req,
        "text": text,
        "action": action,
    }


def box_net_check(ip, seconds=150.0, n_open=0, log=None) -> dict:
    """Chạy nghe gói DHCP + kết luận + dựng danh sách dòng hiển thị (không bao giờ ném lỗi)."""
    try:
        res = listen(ip, seconds=seconds, log=log)
        j = judge(res, n_open=n_open)
        lines = [f"🔎 Mạng Box: {j['text']}"]
        if j.get("action"):
            lines.append(f"👉 {j['action']}")
        offers = res.get("offers") or []
        offer_s = f"{len(offers)} OFFER"
        if offers:
            srvs = sorted({str(o.get("server") or "?") for o in offers if o.get("server")})
            if srvs:
                offer_s += f" (modem {', '.join(srvs[:3])})"
        lines.append(
            f"  · Đã nghe {res.get('listened_s', 0)} giây · chế độ: {res.get('mode')} · "
            f"thăm dò: {'có' if res.get('probe') else 'không'} · {offer_s}"
        )

        # Tổng hợp tối đa 20 bo điện thoại đã nghe (MAC luôn che)
        events = res.get("events") or ()
        phone_macs = set()
        for ev in events:
            if isinstance(ev, dict) and ev.get("mac") and is_phone(ev):
                phone_macs.add(str(ev["mac"]).lower())

        by_mac = {}
        order = []
        for ev in events:
            if not isinstance(ev, dict):
                continue
            mac = str(ev.get("mac") or "").lower()
            if not mac or (mac not in phone_macs and not is_phone(ev)):
                continue
            info = by_mac.get(mac)
            if info is None:
                if len(order) >= 20:
                    continue
                info = {"types": [], "vendor": "", "host": "", "want": ""}
                by_mac[mac] = info
                order.append(mac)
            tname = _MSG_NAMES.get(ev.get("type"), str(ev.get("type") or "?"))
            if tname not in info["types"]:
                info["types"].append(tname)
            if not info["vendor"] and ev.get("vendor"):
                info["vendor"] = str(ev["vendor"])
            if not info["host"] and ev.get("host"):
                info["host"] = str(ev["host"])
            if not info["want"] and ev.get("want"):
                info["want"] = str(ev["want"])

        for mac in order:
            info = by_mac[mac]
            tag = info["vendor"] or info["host"] or "?"
            extra = f" · xin {info['want']}" if info["want"] else ""
            lines.append(f"  • Bo {mask_mac(mac)} · {'/'.join(info['types'])} · {tag}{extra}")

        return {"ver": REALNET_VER, "listen": res, "judge": j, "lines": lines}
    except Exception as e:
        err_s = str(e)[:160]
        j = {
            "state": "loi",
            "n_ask": 0,
            "n_req": 0,
            "text": f"Lỗi khi nghe mạng Box: {err_s}",
            "action": "",
        }
        return {
            "ver": REALNET_VER,
            "listen": {
                "mode": "none",
                "listened_s": 0.0,
                "probe": False,
                "offers": [],
                "events": [],
                "error": err_s,
            },
            "judge": j,
            "lines": [f"🔎 Mạng Box: {j['text']}"],
        }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Cách dùng: python realnet.py <ip> [giây]")
        sys.exit(2)
    _ip = sys.argv[1]
    try:
        _sec = float(sys.argv[2]) if len(sys.argv) >= 3 else 150.0
    except ValueError:
        _sec = 150.0
    _out = box_net_check(_ip, seconds=_sec)
    for _ln in _out.get("lines") or ():
        print(_ln)

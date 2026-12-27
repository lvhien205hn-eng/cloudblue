#!/usr/bin/env python3
# Thử THẬT cbhost 28/12b trên CI (root): VPS cùng máy chủ nối proxy qua IP CÔNG KHAI của chính máy chủ — bắt ngay trên cầu, không vòng modem.
#
#   netns "hp_modem" (modem nhà mạng)                 netns "hp_host" (máy chủ Proxmox)
#   192.168.77.1/24 · 203.0.113.50 (IP ngoài)   ═══  vmbr0 192.168.77.10/24 (MAC cố định), mặc định qua .1
#   nghe 203.0.113.50:443 (trả "MODEM")              "cbpool" giả: nghe :8899 + :22, trả lại địa chỉ người nối
#   đếm gói SYN tới cổng 18899 (modem KHÔNG          ├─ tap100i0 ═══ netns "hp_vps1" 192.168.77.100 (card thường)
#   được thấy gói nào khi luật đang bật)             └─ fwpr101p0 ═ fwln101i0 ─ cầu fwbr101i0 ─ tap101i0 ═══ netns "hp_vps2" 192.168.77.101
#                                                       (card có tường lửa Proxmox: VPS → fwbr → veth → vmbr0)
#   Khách nối 203.0.113.50:18899 (cổng ngoài web đưa khách) — modem chuyển 18899 → máy chủ :8899.
#
#   (a) VPS → 203.0.113.50:18899 tới được cbpool, cbpool thấy nguồn 198.18.x (máy NGOÀI), modem không thấy SYN nào
#   (b) VPS → 192.168.77.10:22 và → 192.168.77.10:8899 (nối thẳng IP nội bộ) vẫn bị cách ly chặn
#   (c) VPS → 203.0.113.50:443 (cổng khác) vẫn đi ra modem như cũ
#   (d) gỡ luật → (a) không còn bắt trên cầu (gói đi ra modem)
#   (e) máy chủ KHÔNG cần ARP địa chỉ VPS (cách ly chặn ARP của VPS): gói trả lời theo dấu kết nối → « cổng » giả → cầu đổi về MAC VPS
#   Chạy 2 lượt: không br_netfilter (Proxmox mặc định) và có br_netfilter (bật tường lửa Proxmox).
#
# Dùng: sudo python3 .github/cbpool-check/test_vps_hairpin.py
import importlib.util, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("cbhost", os.path.join(ROOT, "proxmox", "cbhost.py"))
cb = importlib.util.module_from_spec(spec); spec.loader.exec_module(cb)

NS = ("hp_host", "hp_modem", "hp_vps1", "hp_vps2")
PUB, EXT, POOL, HOST, GW = "203.0.113.50", 18899, 8899, "192.168.77.10", "192.168.77.1"
MAC = "02:00:5e:00:53:10"
VMAC = {100: "bc:24:11:00:01:00", 101: "bc:24:11:00:01:01"}          # MAC card net0 « trong cấu hình Proxmox » của 2 VPS
IFS = {"tap100i0", "fwpr100p0", "tap101i0", "fwpr101p0"}
SRV = "/tmp/hp_srv.py"; CLI = "/tmp/hp_cli.py"; IPW = "/tmp/hp_ip"
results = []; BG = []


def sh(cmd, check=True, ns=None, timeout=60, inp=None):
    if ns: cmd = "ip netns exec %s %s" % (ns, cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, input=inp)
    if check and r.returncode != 0:
        raise RuntimeError("lệnh lỗi (%d): %s\n%s\n%s" % (r.returncode, cmd, r.stdout[-1500:], r.stderr[-1500:]))
    return r


def ok(name, cond, info=""):
    results.append((name, bool(cond), info))
    print(("✓ " if cond else "✗ ") + name + ((" — " + str(info)) if info else ""), flush=True)
    return cond


def nft(ns, text):
    return sh("nft -f -", ns=ns, check=False, inp=text)


def conn(ns, host, port):
    """→ 'OK <dòng máy chủ trả>' / 'TIMEOUT' / 'REFUSED' / 'ERR …'."""
    return sh("python3 %s %s %d" % (CLI, host, port), ns=ns, check=False, timeout=20).stdout.strip()


def blocked(r):
    """Bị cách ly chặn: hết giờ chờ, hoặc « No route to host » (VPS hỏi ARP máy chủ không ai trả lời — ARP cũng bị chặn)."""
    return r == "TIMEOUT" or r.startswith("ERR [Errno 113]")


def syn_count():
    out = sh("nft list chain ip rec pre", ns="hp_modem", check=False).stdout
    m = re.search(r"packets (\d+)", out)
    return int(m.group(1)) if m else -1


def setup():
    for n in NS: sh("ip netns del %s" % n, check=False)
    for n in NS: sh("ip netns add %s" % n); sh("ip link set lo up", ns=n)
    open(SRV, "w").write(
        "import socket, sys, threading\n"
        "tag = sys.argv[1]\n"
        "def serve(ip, port):\n"
        "    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind((ip, port)); s.listen(64)\n"
        "    while True:\n"
        "        c, a = s.accept()\n"
        "        try: c.sendall(('%s %s %d\\n' % (tag, a[0], a[1])).encode())\n"
        "        except OSError: pass\n"
        "        c.close()\n"
        "for x in sys.argv[2:]:\n"
        "    ip, port = x.rsplit(':', 1); threading.Thread(target=serve, args=(ip, int(port)), daemon=True).start()\n"
        "threading.Event().wait()\n")
    open(CLI, "w").write(
        "import socket, sys\n"
        "try:\n"
        "    s = socket.create_connection((sys.argv[1], int(sys.argv[2])), timeout=3); s.settimeout(3)\n"
        "    print('OK ' + s.recv(200).decode().strip())\n"
        "except socket.timeout: print('TIMEOUT')\n"
        "except ConnectionRefusedError: print('REFUSED')\n"
        "except OSError as e: print('ERR %s' % e)\n")
    # máy chủ: cầu vmbr0 (MAC cố định), card ra modem
    sh("ip link add vmbr0 type bridge", ns="hp_host")
    sh("ip link set vmbr0 address %s" % MAC, ns="hp_host")
    sh("ip link add m1 type veth peer name m0", ns="hp_host")
    sh("ip link set m0 netns hp_modem", ns="hp_host")
    sh("ip link set m1 master vmbr0", ns="hp_host"); sh("ip link set m1 up", ns="hp_host")
    # VPS 1: card thường (tap100i0 trên vmbr0)
    sh("ip link add tap100i0 type veth peer name v0", ns="hp_host")
    sh("ip link set v0 netns hp_vps1", ns="hp_host")
    sh("ip link set tap100i0 master vmbr0", ns="hp_host"); sh("ip link set tap100i0 up", ns="hp_host")
    # VPS 2: card có tường lửa Proxmox (tap101i0 ─ fwbr101i0 ─ fwln101i0 ═ fwpr101p0 ─ vmbr0)
    sh("ip link add fwbr101i0 type bridge", ns="hp_host")
    sh("ip link add fwln101i0 type veth peer name fwpr101p0", ns="hp_host")
    sh("ip link add tap101i0 type veth peer name v0", ns="hp_host")
    sh("ip link set v0 netns hp_vps2", ns="hp_host")
    sh("ip link set tap101i0 master fwbr101i0", ns="hp_host"); sh("ip link set fwln101i0 master fwbr101i0", ns="hp_host")
    sh("ip link set fwpr101p0 master vmbr0", ns="hp_host")
    for i in ("tap101i0", "fwln101i0", "fwpr101p0", "fwbr101i0"): sh("ip link set %s up" % i, ns="hp_host")
    sh("ip addr add %s/24 dev vmbr0" % HOST, ns="hp_host"); sh("ip link set vmbr0 up", ns="hp_host")
    sh("ip route add default via %s" % GW, ns="hp_host")
    # modem
    sh("ip addr add %s/24 dev m0" % GW, ns="hp_modem"); sh("ip link set m0 up", ns="hp_modem")
    sh("ip addr add %s/32 dev lo" % PUB, ns="hp_modem")
    r = nft("hp_modem", "table ip rec {\n  chain pre { type filter hook prerouting priority -400; policy accept;\n"
                        "    tcp dport %d tcp flags syn counter\n  }\n}\n" % EXT)
    if r.returncode != 0: raise RuntimeError("nft modem lỗi: " + r.stderr)
    # VPS
    for n, ip, vid in (("hp_vps1", "192.168.77.100", 100), ("hp_vps2", "192.168.77.101", 101)):
        sh("ip link set v0 address %s" % VMAC[vid], ns=n)
        sh("ip addr add %s/24 dev v0" % ip, ns=n); sh("ip link set v0 up", ns=n); sh("ip route add default via %s" % GW, ns=n)
    open(IPW, "w").write("#!/bin/sh\nexec ip netns exec hp_host ip \"$@\"\n"); os.chmod(IPW, 0o755)
    cb.IPCMD = IPW                                                    # cbhost.vpx_route chạy « ip » trong netns máy chủ
    BG.append(subprocess.Popen("ip netns exec hp_host python3 %s POOL 0.0.0.0:%d 0.0.0.0:22" % (SRV, POOL), shell=True))
    BG.append(subprocess.Popen("ip netns exec hp_modem python3 %s MODEM %s:443" % (SRV, PUB), shell=True))
    time.sleep(1.5)
    for n in ("hp_vps1", "hp_vps2"): sh("ping -c 2 -W 1 %s" % GW, ns=n, check=False)   # học MAC (fdb / ARP)


def apply_on():
    """Đặt luật như cbhost: cách ly CÓ lỗ + bảng VPS → proxy (thử ánh xạ dải trước, nhân / nft không nhận thì 1 địa chỉ)."""
    mac = sh("cat /sys/class/net/vmbr0/address", ns="hp_host").stdout.strip()
    r = nft("hp_host", cb.iso_ruleset(IFS, GW, True))
    if r.returncode != 0: raise RuntimeError("nft cách ly lỗi: " + r.stderr)
    err = cb.vpx_route("vmbr0", True)
    if err: raise RuntimeError("đường trả lời lỗi: " + err)
    mode = "prefix"
    r = nft("hp_host", cb.vps_px_ruleset("vmbr0", mac, VMAC, [PUB], EXT, POOL, "prefix"))
    if r.returncode != 0:
        print("  (nft không nhận « snat ip prefix »: %s → thử 1 địa chỉ)" % r.stderr.strip()[-200:], flush=True)
        mode = "one"
        r = nft("hp_host", cb.vps_px_ruleset("vmbr0", mac, VMAC, [PUB], EXT, POOL, "one"))
    if r.returncode != 0: raise RuntimeError("nft VPS → proxy lỗi: " + r.stderr + "\n" + cb.vps_px_ruleset("vmbr0", mac, VMAC, [PUB], EXT, POOL, mode))
    return mode


def apply_off():
    r = nft("hp_host", cb.vps_px_clear())
    cb.vpx_route("vmbr0", False)
    r2 = nft("hp_host", cb.iso_ruleset(IFS, GW, False))
    rules = sh("ip -4 rule show", ns="hp_host", check=False).stdout
    return r.returncode == 0 and r2.returncode == 0 and "7799" not in rules


def run_mode(label, brnf):
    print("\n— %s —" % label, flush=True)
    if brnf:
        sh("modprobe br_netfilter", check=False)
        r = sh("sysctl -w net.bridge.bridge-nf-call-iptables=1", ns="hp_host", check=False)
        if r.returncode != 0:
            print("⚠ không bật được br_netfilter trong netns (%s) → bỏ lượt này" % r.stderr.strip()[:160], flush=True)
            return
    else:
        sh("sysctl -w net.bridge.bridge-nf-call-iptables=0", ns="hp_host", check=False)   # chưa nạp br_netfilter thì không có khoá này: đúng ý
    cur = sh("sysctl -n net.bridge.bridge-nf-call-iptables", ns="hp_host", check=False).stdout.strip() or "không có"
    mode = apply_on()
    print("  bridge-nf-call-iptables = %s · ánh xạ nguồn: %s" % (cur, mode), flush=True)
    want_net = re.compile(r"^OK POOL 198\.1[89]\.\d{1,3}\.\d{1,3} \d+$")
    s0 = syn_count()
    a1 = conn("hp_vps1", PUB, EXT); a2 = conn("hp_vps2", PUB, EXT)
    s1 = syn_count()
    ok("[%s] (a) VPS card thường → %s:%d tới cbpool, nguồn 198.18.x (máy ngoài)" % (label, PUB, EXT), want_net.match(a1), a1)
    if mode == "prefix": ok("[%s] (a) ánh xạ dải giữ đuôi địa chỉ VPS (192.168.77.100 → 198.18.77.100)" % label, a1.startswith("OK POOL 198.18.77.100 "), a1)
    ok("[%s] (a) VPS card có tường lửa Proxmox (fwbr → fwpr) → cũng tới cbpool, nguồn 198.18.x" % label, want_net.match(a2), a2)
    ok("[%s] (a) modem KHÔNG thấy gói SYN nào tới cổng %d (không vòng modem)" % (label, EXT), s0 >= 0 and s1 == s0, "%d → %d" % (s0, s1))
    b1 = conn("hp_vps1", HOST, 22); b2 = conn("hp_vps1", HOST, POOL); b3 = conn("hp_vps2", HOST, POOL)
    ok("[%s] (b) VPS → IP nội bộ máy chủ :22 vẫn bị cách ly chặn" % label, blocked(b1), b1)
    ok("[%s] (b) VPS → IP nội bộ máy chủ :%d (nối thẳng, không qua IP công khai) vẫn bị chặn" % (label, POOL), blocked(b2) and blocked(b3), "%s · %s" % (b2, b3))
    nb = sh("ip -4 neigh show", ns="hp_host", check=False).stdout
    ok("[%s] (e) máy chủ không có MAC nào của VPS trong bảng ARP (trả lời qua « cổng » giả, cầu đổi MAC)" % label,
       not any(re.search(r"^192\.168\.77\.10[01] .*lladdr", ln) for ln in nb.splitlines()), nb.strip().replace("\n", " | ")[:300])
    c1 = conn("hp_vps1", PUB, 443); c2 = conn("hp_vps2", PUB, 443)
    ok("[%s] (c) VPS → %s:443 (cổng khác) vẫn đi ra modem" % (label, PUB), c1.startswith("OK MODEM 192.168.77.100 ") and c2.startswith("OK MODEM 192.168.77.101 "), "%s · %s" % (c1, c2))
    ok("[%s] gỡ luật thành công" % label, apply_off())
    d0 = syn_count(); d1 = conn("hp_vps1", PUB, EXT); d2 = syn_count()
    ok("[%s] (d) gỡ luật → không còn bắt trên cầu: gói đi ra modem (modem thấy SYN, modem không mở cổng → từ chối)" % label,
       not d1.startswith("OK POOL") and d2 > d0, "%s · SYN %d → %d" % (d1, d0, d2))
    e1 = conn("hp_vps1", HOST, POOL)
    ok("[%s] (d) gỡ luật VPS → proxy nhưng cách ly vẫn chặn VPS → IP nội bộ :%d" % (label, POOL), blocked(e1), e1)


def main():
    if os.geteuid() != 0: print("cần root"); return 2
    if not sh("command -v nft", check=False).stdout.strip(): print("thiếu nft (apt install nftables)"); return 2
    try:
        setup()
        run_mode("không br_netfilter", False)
        run_mode("có br_netfilter", True)
    except Exception as e:
        ok("dựng mạng / đặt luật", False, str(e)[-1500:])
    finally:
        for p in BG:
            try: p.kill()
            except Exception: pass
        sh("pkill -f %s" % SRV, check=False)
        for n in NS: sh("ip netns del %s" % n, check=False)
    good = sum(1 for _, c, _ in results if c)
    print("\n%d/%d đạt" % (good, len(results)), flush=True)
    return 0 if results and good == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())

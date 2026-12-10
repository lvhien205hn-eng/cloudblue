# -*- coding: utf-8 -*-
"""03/12k · 🛰 THAY VPS TRUNG CHUYỂN BẰNG SSH — windows/vpsrelay.py + cpapi admin/relay-add + sua-tat-ca cài file mới.
   Không có VPS / Windows thật ở đây: thử phần thuần, luồng add() với SSH / Cloudflare / web giả, và CHẠY THẬT kịch bản cài VPS (bash) trong thư mục
   gốc giả với các lệnh hệ thống giả (apt-get, curl, systemctl, caddy…) để bắt lỗi cú pháp / biến / heredoc.
   python3 .github/win-check/test_0312k.py"""
import ast, contextlib, importlib.util, io, json, os, re, stat, subprocess, sys, tempfile, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OK = FAIL = 0
def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:900])
def rd(p): return open(os.path.join(ROOT, p), encoding="utf-8").read()
def quiet(fn, *a, **k):
    buf = io.StringIO(); r = e = None
    with contextlib.redirect_stdout(buf):
        try: r = fn(*a, **k)
        except Exception as x: e = x
    return r, e, buf.getvalue()

home = tempfile.mkdtemp(prefix="vps0312k-"); os.environ["CB_HOME"] = home
spec = importlib.util.spec_from_file_location("vpsrelay_t", os.path.join(ROOT, "windows", "vpsrelay.py")); V = importlib.util.module_from_spec(spec); spec.loader.exec_module(V)
VPS, CPA, SUA, GRD = rd("windows/vpsrelay.py"), rd("cpapi.py"), rd("windows/sua-tat-ca.py"), rd(".github/guard/check.py")
PW = "Mat-Khau#VPS 9z"; GOOD = {"host": "203.0.113.10", "port": 22, "user": "root", "pass": PW, "domain": ""}
ROW = {"id": 1, "host": "r1.example.net", "port": 7000, "ws_base": 18000, "tls_base": 19000, "wss_path": "/v2/stream", "frp_ver": "0.61.1"}

print("1. kiểm thứ admin nhập")
def bad(**o):
    try: V.chk_params(dict(GOOD, **o)); return ""
    except V.Stop as e: return str(e)
ck("đủ + đúng dạng → nhận; cổng mặc định 22, tài khoản mặc định root, tên miền viết thường",
   V.chk_params({"host": " 203.0.113.10 ", "pass": PW, "domain": "R2.Example.NET."}) == {"host": "203.0.113.10", "port": 22, "user": "root", "pass": PW, "domain": "r2.example.net"})
ck("địa chỉ không phải IPv4 / là IP nội bộ / có ký tự lệnh → từ chối",
   all(bad(host=h) for h in ("", "vps.example.com", "10.0.0.5", "192.168.0.9", "127.0.0.1", "172.20.1.1", "100.64.0.1", "203.0.113.10; reboot", "999.1.1.1", "169.254.1.1")))
ck("cổng sai / tài khoản lạ / không phải root / thiếu mật khẩu / mật khẩu nhiều dòng / tên miền có ký tự lệnh → từ chối, lời báo KHÔNG chứa mật khẩu",
   all(bad(**o) for o in ({"port": -1}, {"port": 70000}, {"port": "abc"}, {"user": "root; id"}, {"user": "ubuntu"}, {"pass": ""}, {"pass": "a\nb"}, {"pass": None},
                          {"domain": "r2.example.net;id"}, {"domain": "khongcocham"}))
   and PW not in bad(port=70000) + bad(user="x y") + bad(domain="a b.c"))
ck("cổng để trống / 0 → dùng cổng SSH mặc định 22", V.chk_params(dict(GOOD, port=0))["port"] == 22 and V.chk_params(dict(GOOD, port=""))["port"] == 22)

print("2. cài Y HỆT VPS đang dùng")
pl = V.plan_of(ROW)
ck("thông số lấy từ dòng cloud_relay đang dùng (cổng frps, 2 dải cổng, đường wss, bản frp)",
   (pl["port"], pl["ws_base"], pl["tls_base"], pl["wss_path"], pl["frp_ver"], pl["cur_host"], pl["has_row"]) == (7000, 18000, 19000, "/v2/stream", "0.61.1", "r1.example.net", True))
ck("dòng thiếu / sai số → về mặc định an toàn; chưa có dòng nào → has_row False (sẽ thêm dòng mới)",
   V.plan_of({"frp_ver": "v0.58.0", "port": "x", "ws_base": 5, "wss_path": "khong/"})["port"] == 7000 and V.plan_of({"frp_ver": "0.58.0", "ws_base": 5})["ws_base"] == 18000
   and V.plan_of({"frp_ver": "0.58.0", "wss_path": "a b"})["wss_path"] == "/v2/stream" and V.plan_of({"frp_ver": "0.58.0"})["has_row"] is False)
def stop(fn, *a):
    try: fn(*a); return ""
    except V.Stop as e: return str(e)
ck("không biết bản frp máy chủ đang chạy / dải cổng chồng nhau → dừng, nói rõ (không cài bừa bản khác)",
   "frp" in stop(V.plan_of, {"id": 1}) and "frp" in stop(V.plan_of, {"frp_ver": "moi nhat; rm"}) and "chồng" in stop(V.plan_of, dict(ROW, tls_base=18050)))
TOK = "T0k_" + "a-B9" * 11
sh = V.bootstrap(pl, "r2.example.net", TOK, 2222)
ck("kịch bản cài: đủ giá trị, không còn chỗ trống; mã FRP chỉ nằm trong file cấu hình frps (quyền 600), không nằm trên dòng lệnh nào",
   not re.search(r"@[A-Z0-9_]+@", sh) and sh.count(TOK) == 1 and 'auth.token = "%s"' % TOK in sh and "umask 077" in sh and "bindPort = 7000" in sh
   and "{ start = 18001, end = 18099 }, { start = 19001, end = 19099 }" in sh and "frp_0.61.1_linux_$FA" in sh and "sha256sum -c" in sh)
ck("… chặn dải cổng WebSocket từ ngoài (chỉ Caddy trong máy gọi) · ufw đang bật thì mở thêm cổng SSH đang dùng (không tự khoá mình ra ngoài) · không bật ufw nếu đang tắt",
   "--dport 18001:18099 -j DROP" in sh and "ufw allow 2222/tcp" in sh and "ufw allow 19001:19099/tcp" in sh and "ufw enable" not in sh and "ufw --force" not in sh)
ck("giá trị lạ không chèn được vào kịch bản (tên miền / mã có ký tự lệnh → dừng)",
   stop(V.bootstrap, pl, "r2.example.net;reboot", TOK, 22) and stop(V.bootstrap, pl, "r2.example.net", "abc$(id)" + "x" * 30, 22) and stop(V.bootstrap, pl, "r2.example.net", "ngan", 22))

print("3. CHẠY THẬT kịch bản cài VPS trong thư mục gốc giả (lệnh hệ thống giả)")
fake = tempfile.mkdtemp(prefix="vpsroot-"); bind = os.path.join(fake, "bin"); os.makedirs(bind); log = os.path.join(fake, "calls.log")
for d in ("etc/systemd/system", "etc/apt/sources.list.d", "usr/local/bin", "usr/share/keyrings", "tmp", "etc/caddy"): os.makedirs(os.path.join(fake, d), exist_ok=True)
open(os.path.join(fake, "etc/caddy/Caddyfile"), "w").write("# mac dinh cua goi caddy\n")
SH = {"id": 'echo 0', "uname": 'echo x86_64',
      "apt-get": 'echo "apt-get $*" >> "$CB_LOG"',
      "curl": 'o=""; while [ $# -gt 0 ]; do [ "$1" = "-o" ] && { o="$2"; shift; }; u="$1"; shift; done; echo "curl $u" >> "$CB_LOG"; '
              'if [ -n "$o" ]; then case "$u" in *checksums.txt) echo "abc  frp_0.61.1_linux_amd64.tar.gz" > "$o";; *) echo data > "$o";; esac; else echo "khoa-hoac-danh-sach"; fi',
      "sha256sum": 'cat >/dev/null; echo "sha256sum $*" >> "$CB_LOG"', "tar": 'mkdir -p frp_0.61.1_linux_amd64; echo bin > frp_0.61.1_linux_amd64/frps',
      "install": 'cp "$3" "$4"; chmod 755 "$4"', "gpg": 'cat >/dev/null; echo "gpg $*" >> "$CB_LOG"', "sleep": ':',
      "systemctl": 'echo "systemctl $*" >> "$CB_LOG"', "iptables": 'echo "iptables $*" >> "$CB_LOG"', "journalctl": ':',
      "ufw": 'if [ "$1" = status ]; then echo "Status: active"; else echo "ufw $*" >> "$CB_LOG"; fi',
      "caddy": 'if [ "$1" = version ]; then echo "v2.8.4 h1:x"; else echo "caddy $*" >> "$CB_LOG"; fi'}
for k, body in SH.items():
    p = os.path.join(bind, k); open(p, "w").write("#!/bin/bash\n" + body + "\n"); os.chmod(p, 0o755)
os.symlink(os.path.join(bind, "caddy"), os.path.join(fake, "usr/local/bin/frps-ver"))
t = sh
for a_, b_ in (("/etc/", fake + "/etc/"), ("/usr/local/bin/", fake + "/usr/local/bin/"), ("/usr/share/keyrings/", fake + "/usr/share/keyrings/"), ("cd /tmp;", "cd %s/tmp;" % fake)):
    t = t.replace(a_, b_)
t = t.replace(". %s/etc/os-release" % fake, ". /etc/os-release")
scr = os.path.join(fake, "cai.sh"); open(scr, "w", encoding="utf-8").write(t)
r = subprocess.run(["bash", scr], capture_output=True, text=True, timeout=120, env=dict(os.environ, PATH=bind + ":" + os.environ["PATH"], CB_LOG=log))
calls = open(log, encoding="utf-8").read() if os.path.isfile(log) else ""
frps = open(os.path.join(fake, "etc/frp/frps.toml"), encoding="utf-8").read() if os.path.isfile(os.path.join(fake, "etc/frp/frps.toml")) else ""
cad = open(os.path.join(fake, "etc/caddy/Caddyfile"), encoding="utf-8").read()
ck("kịch bản chạy hết, thoát 0, in CB_RELAY_OK + các bước CB_VPS (không lỗi cú pháp / biến chưa đặt / heredoc)",
   r.returncode == 0 and "CB_RELAY_OK" in r.stdout and r.stdout.count("CB_VPS ") >= 5 and "CB_ERR" not in r.stdout, (r.returncode, r.stdout[-400:], r.stderr[-400:]))
ck("frps.toml đúng nội dung (cổng, mã, 2 dải cổng) + chỉ chủ đọc được (600)",
   'bindPort = 7000' in frps and ('auth.token = "%s"' % TOK) in frps and "start = 18001, end = 18099" in frps and "start = 19001, end = 19099" in frps
   and stat.S_IMODE(os.stat(os.path.join(fake, "etc/frp/frps.toml")).st_mode) == 0o600, frps[:300])
ck("Caddyfile: tên miền mới, /cb-ok, đủ 99 đường /n<N>/ → cổng ws_base + N (n1 → 18001 … n99 → 18099), giữ bản cũ của Caddyfile",
   cad.startswith("r2.example.net {") and cad.count("handle_path /n") == 99 and "handle_path /n1/* {\n\t\treverse_proxy 127.0.0.1:18001" in cad
   and "handle_path /n99/* {\n\t\treverse_proxy 127.0.0.1:18099" in cad and "handle /cb-ok" in cad and cad.rstrip().endswith("}")
   and os.path.isfile(os.path.join(fake, "etc/caddy/Caddyfile.truoc-cloudblue")), cad[:300])
ck("dịch vụ: frps + tường lửa dải cổng + Caddy được bật và chạy lại; ufw đang bật → mở 2222, 80, 443, 7000, 19001:19099; cấu hình Caddy được kiểm trước khi chạy",
   all(x in calls for x in ("systemctl enable cb-frps", "systemctl restart cb-frps", "systemctl restart cb-relay-fw", "systemctl restart caddy", "caddy validate",
                            "ufw allow 2222/tcp", "ufw allow 80/tcp", "ufw allow 443/tcp", "ufw allow 7000/tcp", "ufw allow 19001:19099/tcp"))
   and os.path.isfile(os.path.join(fake, "etc/systemd/system/cb-frps.service")) and os.path.isfile(os.path.join(fake, "etc/systemd/system/cb-relay-fw.service")), calls[-500:])
ck("tải frp đúng bản + tệp mã kiểm của bản phát hành đó (đối chiếu trước khi cài)",
   "releases/download/v0.61.1/frp_0.61.1_linux_amd64.tar.gz" in calls and "releases/download/v0.61.1/frp_sha256_checksums.txt" in calls and "sha256sum -c -" in calls)

print("4. tên miền (Cloudflare) + lời báo lỗi SSH + che bí mật")
ck("tên miền mới: r2 nếu chưa có; đã có r2, r3 → r4; r2 đã trỏ sẵn đúng IP này → dùng lại (bấm lại lần 2 không tạo thêm)",
   V.pick_name("example.net", set()) == ("r2.example.net", False) and V.pick_name("example.net", {"r2.example.net", "r3.example.net"}) == ("r4.example.net", False)
   and V.pick_name("example.net", {"r2.example.net"}, {"r2.example.net": "203.0.113.10"}, "203.0.113.10") == ("r2.example.net", True))
CFL = []
def cf_fake(c, method, path, body=None):
    CFL.append((method, path, body))
    if path.startswith("/zones?"): return {"success": True, "result": [{"id": "z1", "name": "example.net"}, {"id": "z2", "name": "khac.vn"}]}
    if method == "GET": return {"success": True, "result": [{"name": "r1.example.net", "content": "198.51.100.7"}, {"name": "r2.example.net", "content": "198.51.100.8"}]}
    return {"success": True, "result": {"id": "rec9"}}
V.cf = cf_fake
nm = V.dns_make({"CF_DNS_TOKEN": "cf-bi-mat"}, "r1.example.net", "203.0.113.10")
ck("dns_make: chọn đúng vùng của tên miền đang dùng, tạo bản ghi A r3 → IP VPS, MÂY XÁM (proxied false), TTL ngắn",
   nm == "r3.example.net" and CFL[-1][0] == "POST" and CFL[-1][1] == "/zones/z1/dns_records"
   and {k: CFL[-1][2][k] for k in ("type", "name", "content", "proxied", "ttl")} == {"type": "A", "name": "r3.example.net", "content": "203.0.113.10", "proxied": False, "ttl": 60}, CFL[-1])
ck("máy chủ chưa có mã Cloudflare DNS → dừng, hướng dẫn nhập sẵn tên miền (không đoán bừa)", "Tên miền" in stop(V.dns_make, {}, "r1.example.net", "203.0.113.10"))
ck("lời báo SSH dễ hiểu: sai mật khẩu · khoá máy đổi · sai cổng · quá giờ",
   "mật khẩu" in V.ssh_why(255, "root@203.0.113.10: Permission denied (publickey,password).") and "vps_known_hosts" in V.ssh_why(255, "Host key verification failed.")
   and "cổng" in V.ssh_why(255, "ssh: connect to host 203.0.113.10 port 22: Connection refused") and "quá giờ" in V.ssh_why(124, "quá giờ"))
ck("clean(): mọi chuỗi bí mật bị che trước khi in", V.clean("mk=%s tok=%s" % (PW, TOK), [PW, TOK]) == "mk=*** tok=***")

print("5. luồng add() — SSH / web / Cloudflare giả")
class Env:
    def __init__(s, **o):
        s.sb = []; s.ssh = []; s.row = dict(ROW); s.hello = "CB_HELLO uid=0 os=ubuntu cpu=x86_64"; s.inst = "CB_VPS cài gói cần thiết\nCB_RELAY_OK frps=0.61.1 caddy=v2.8.4"
        s.probe = (True, ""); s.patch = 204; s.get = 200
        for k, v in o.items(): setattr(s, k, v)
    def sbf(s, c, method, q, body=None, prefer=None):
        s.sb.append((method, q, body))
        if method == "GET": return s.get, ([s.row] if s.row else [])
        return s.patch, None
    def run(s, ssh, p, cmd, data=None, timeout=0):
        s.ssh.append((cmd, data, dict(p)))
        return (0, s.hello) if cmd.startswith("echo CB_HELLO") else (0, s.inst)
def go(env, p=None):
    V.sb = env.sbf; V.find_ssh = lambda: "ssh.exe"; V.probe = lambda d, ip, **k: env.probe; V.cf = cf_fake
    return quiet(V.add, dict(p or GOOD), {"CF_DNS_TOKEN": "cf-bi-mat", "SUPABASE_URL": "https://x", "SUPABASE_SERVICE_KEY": "sv-bi-mat"}, env.run)
E = Env(); (dom, err, out) = go(E)
wr = [x for x in E.sb if x[0] == "PATCH"]
ck("đủ 7 bước theo thứ tự, xong in CB_DONE; ghi cloud_relay (dòng 1): tên miền + địa chỉ MỚI, mã FRP MỚI (không phải mã cũ), giữ nguyên cổng / dải cổng / bản frp",
   err is None and dom == "r3.example.net" and [int(x) for x in re.findall(r"CB_STEP (\d)/7", out)] == [1, 2, 3, 4, 5, 6, 7] and "CB_DONE" in out and len(wr) == 1
   and wr[0][1] == "cloud_relay?id=eq.1" and {k: wr[0][2][k] for k in ("host", "addr", "direct_host", "port", "ws_base", "tls_base", "frp_ver", "enabled")}
   == {"host": "r3.example.net", "addr": "203.0.113.10", "direct_host": "203.0.113.10", "port": 7000, "ws_base": 18000, "tls_base": 19000, "frp_ver": "0.61.1", "enabled": True}
   and re.fullmatch(r"[A-Za-z0-9_-]{40,}", wr[0][2]["token"]), (err, out[-300:], wr))
tok_new = wr[0][2]["token"]; scr_sent = E.ssh[1][1].decode("utf-8")
ck("kịch bản gửi sang VPS qua STDIN của ssh (bash -s) mang đúng mã vừa ghi lên web; mật khẩu SSH / mã FRP / mã Cloudflare / khoá máy chủ KHÔNG xuất hiện ở bất kỳ dòng nào in ra",
   E.ssh[1][0] == "bash -s" and ('auth.token = "%s"' % tok_new) in scr_sent and "r3.example.net {" in scr_sent
   and not any(s_ in out for s_ in (PW, tok_new, "cf-bi-mat", "sv-bi-mat")) and all(PW not in c for c, _, _ in E.ssh), out[-300:])
E = Env(); (dom, err, out) = go(E, dict(GOOD, domain="vn2.example.org"))
ck("admin nhập sẵn tên miền → dùng đúng tên đó, không gọi Cloudflare", err is None and dom == "vn2.example.org" and [x for x in E.sb if x[0] == "PATCH"][0][2]["host"] == "vn2.example.org")
def fails(env, p=None):
    (dom, err, out) = go(env, p); return (str(err) if isinstance(err, V.Stop) else "KHONG-DUNG:" + repr(err)), env, out
m, E, out = fails(Env(hello="root@203.0.113.10: Permission denied (password)."))
ck("sai mật khẩu → dừng ở bước 3, CHƯA cài gì, CHƯA ghi gì lên web", "mật khẩu" in m and len(E.ssh) == 1 and not [x for x in E.sb if x[0] != "GET"] and PW not in m + out, m)
m, E, out = fails(Env(hello="CB_HELLO uid=0 os=centos cpu=x86_64"))
ck("VPS không phải Ubuntu / Debian → dừng, chưa cài", "Ubuntu" in m and len(E.ssh) == 1, m)
m, E, out = fails(Env(inst="CB_VPS tải frp 0.61.1\nCB_ERR frp tải về sai mã kiểm"))
ck("cài trên VPS lỗi → báo đúng lý do của VPS, KHÔNG ghi cấu hình (máy chủ vẫn đi VPS cũ)", "sai mã kiểm" in m and not [x for x in E.sb if x[0] != "GET"], m)
m, E, out = fails(Env(probe=(False, "chưa có chứng chỉ")))
ck("cài xong nhưng https://<tên miền>/cb-ok chưa thông → KHÔNG chuyển máy chủ sang (không làm hỏng đường khách đang đi), nói rõ cần kiểm DNS / tường lửa", "chưa thông" in m and "chưa đổi gì" in m and not [x for x in E.sb if x[0] != "GET"], m)
m, E, out = fails(Env(row={"id": 1, "host": "r1.example.net"}))
ck("không biết bản frp đang chạy → dừng TRƯỚC khi nối SSH", "frp" in m and E.ssh == [], m)
m, E, out = fails(Env(get=0))
ck("không đọc được cấu hình trên web (mất mạng / thiếu khoá) → dừng trước khi nối SSH", "cấu hình" in m and E.ssh == [], m)
m, E, out = fails(Env(patch=500))
ck("ghi cấu hình lên web lỗi → báo rõ VPS mới đã sẵn sàng, bấm lại được", "bấm lại" in m, m)
E = Env(row=None, get=200)
V.plan_of_real = V.plan_of
m, E, out = fails(E)
ck("web chưa có dòng cấu hình nào → không biết bản frp → dừng (không tự bịa cấu hình)", "frp" in m, m)

print("5b. giữ VPS trước + ↩ quay lại")
OLD = "Ma-FRP-cu_" + "z9" * 16
E = Env(row=dict(ROW, addr="198.51.100.7", direct_host="198.51.100.7", token=OLD)); (dom, err, out) = go(E)
w = [x for x in E.sb if x[0] == "PATCH"][0][2]; ex = json.loads(w.get("extra") or "{}")
ck("thay VPS: VPS đang dùng (tên miền, địa chỉ, cổng, mã) được GIỮ làm 'VPS trước' trong bảng riêng; mã cũ / mới không in ra",
   err is None and ex.get("prev") == {"host": "r1.example.net", "addr": "198.51.100.7", "direct_host": "198.51.100.7", "token": OLD, "port": 7000} and isinstance(ex.get("at"), int)
   and OLD not in out and w["token"] not in out and w["token"] != OLD, (err, list(ex)))
E = Env(row=dict(ROW, host="vn2.example.org", addr="203.0.113.10", token=OLD)); (dom, err, out) = go(E, dict(GOOD, domain="vn2.example.org"))
ck("cài lại CÙNG VPS mới (bấm lần 2) → KHÔNG ghi đè 'VPS trước' bằng chính nó", err is None and "extra" not in [x for x in E.sb if x[0] == "PATCH"][0][2])
NEW = "Ma-FRP-moi_" + "k3" * 16
cur = {"host": "r3.example.net", "addr": "203.0.113.10", "direct_host": "203.0.113.10", "token": NEW, "port": 7000,
       "extra": json.dumps({"prev": {"host": "r1.example.net", "addr": "198.51.100.7", "direct_host": "198.51.100.7", "token": OLD, "port": 7000}, "at": 1})}
E = Env(row=cur); V.sb = E.sbf; (h, err, out) = quiet(V.back, {"SUPABASE_URL": "https://x", "SUPABASE_SERVICE_KEY": "sv-bi-mat"})
w = ([x for x in E.sb if x[0] == "PATCH"] or [(0, 0, {})])[0][2]; ex = json.loads(w.get("extra") or "{}")
ck("↩ quay lại: ghi lại tên miền / địa chỉ / mã của VPS trước, bật; VPS vừa rời thành 'VPS trước' (bấm lần nữa là về lại); không SSH, không in mã",
   err is None and h == "r1.example.net" and {k: w.get(k) for k in ("host", "addr", "direct_host", "token", "port", "enabled")}
   == {"host": "r1.example.net", "addr": "198.51.100.7", "direct_host": "198.51.100.7", "token": OLD, "port": 7000, "enabled": True}
   and ex.get("prev", {}).get("host") == "r3.example.net" and ex["prev"].get("token") == NEW and "CB_DONE" in out and "CB_STEP 2/2" in out
   and OLD not in out and NEW not in out and E.ssh == [], (err, out[-200:]))
def back_stop(row, **o):
    E = Env(row=row, **o); V.sb = E.sbf; (h, err, out) = quiet(V.back, {}); return (str(err) if isinstance(err, V.Stop) else "KHONG-DUNG:" + repr(err)), E
m, E = back_stop(dict(cur, extra=None))
ck("chưa từng thay VPS bằng ô này → báo 'chưa có VPS trước', không ghi gì", "Chưa có VPS trước" in m and not [x for x in E.sb if x[0] != "GET"], m)
m2, E2 = back_stop(dict(cur, extra="hong{")); m3, E3 = back_stop(cur, patch=500); m4, E4 = back_stop(cur, get=0)
ck("cột lưu bị hỏng → coi như chưa có; ghi lỗi / đọc lỗi → báo rõ, bấm lại được", "Chưa có VPS trước" in m2 and "bấm lại" in m3 and "cấu hình" in m4, (m2, m3, m4))
r3 = subprocess.run([sys.executable, os.path.join(ROOT, "windows", "vpsrelay.py")], input='{"do": "back"}\n', capture_output=True, text=True, timeout=60, cwd=tempfile.gettempdir())
ck("KHÓI: chạy thật vpsrelay.py chế độ quay lại trên máy chưa có cấu hình → CB_ERR dễ hiểu, không Traceback", r3.returncode == 2 and "CB_ERR" in r3.stdout and "Traceback" not in r3.stdout + r3.stderr, (r3.returncode, r3.stdout[-200:], r3.stderr[-200:]))

print("6. ssh_run: mật khẩu qua SSH_ASKPASS (file tạm), không nằm trên dòng lệnh; dọn sạch sau lệnh")
seen = {}
_r = V.subprocess.run
def fake_run(args, **kw):
    seen["args"] = list(args); seen["env"] = dict(kw.get("env") or {}); ask = seen["env"].get("SSH_ASKPASS", "")
    seen["ask_exists"] = os.path.isfile(ask); seen["dir"] = os.path.dirname(ask)
    seen["pw_file"] = open(os.path.join(os.path.dirname(ask), "p.txt"), encoding="utf-8").read() if ask else ""
    seen["askpass_out"] = _r([ask], capture_output=True, text=True).stdout if (ask and os.name != "nt") else ""
    seen["stdin"] = kw.get("stdin"); seen["input"] = kw.get("input")
    return types.SimpleNamespace(returncode=0, stdout=b"ok", stderr=b"")
V.subprocess.run = fake_run
try: rc, o = V.ssh_run("ssh", dict(GOOD), "echo hi", data=b"kich ban", timeout=5)
finally: V.subprocess.run = _r
ck("mật khẩu KHÔNG nằm trong tham số dòng lệnh; ssh nhận qua chương trình SSH_ASKPASS (đọc file tạm) — chạy thử chương trình đó in đúng mật khẩu",
   rc == 0 and PW not in " ".join(seen["args"]) and seen["ask_exists"] and seen["pw_file"] == PW and seen["askpass_out"] == PW and seen["env"].get("SSH_ASKPASS_REQUIRE") == "force"
   and seen["env"].get("DISPLAY"), seen.get("args"))
ck("… chỉ đăng nhập bằng mật khẩu, khoá máy lạ lần đầu thì ghi nhớ (accept-new) vào file riêng, lần sau khác khoá là từ chối; kịch bản đi qua STDIN",
   "StrictHostKeyChecking=accept-new" in seen["args"] and any(a.startswith("UserKnownHostsFile=") and "vps_known_hosts" in a for a in seen["args"])
   and "PubkeyAuthentication=no" in seen["args"] and seen["args"][-2:] == ["root@203.0.113.10", "echo hi"] and seen["input"] == b"kich ban" and "-p" in seen["args"])
ck("… xong lệnh: thư mục tạm chứa mật khẩu đã bị xoá", not os.path.exists(seen["dir"]))

print("7. cpapi admin/relay-add")
def pick(src, names, g, fname="x.py"):
    tree = ast.parse(src); keep = [n for n in tree.body if (isinstance(n, (ast.FunctionDef, ast.ClassDef)) and n.name in names)
                                   or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names for t in n.targets))]
    exec(compile(ast.Module(body=keep, type_ignores=[]), fname, "exec"), g); return g
JOBS = {"j1": {"msg": "", "out": ""}}
class FakeP:
    def __init__(s, lines, rc): s.stdin = io.BytesIO(); s._w = b""; s.stdout = [l.encode("utf-8") + b"\n" for l in lines]; s.rc = rc; s.stdin.close = lambda: setattr(s, "_w", s.stdin.getvalue())
    def wait(s, timeout=None): return s.rc
C = pick(CPA, {"relay_add_params", "relay_add_run", "TOOL_ENV"}, {"json": json, "os": os, "sys": sys, "subprocess": subprocess, "HOME": home, "IS_WIN": False, "JOBS": JOBS}, "cpapi.py")
line = C["relay_add_params"]({"host": " 203.0.113.10 ", "port": "2222", "pass": PW, "domain": "", "la": "x" * 9999})
ck("cpapi chuyển đúng 5 trường cho vpsrelay (1 dòng JSON), bỏ trường lạ; thiếu địa chỉ / mật khẩu / cổng không phải số → lời báo, không chạy gì",
   json.loads(line) == {"host": "203.0.113.10", "port": 2222, "user": "root", "pass": PW, "domain": ""} and "\n" not in line
   and not C["relay_add_params"]({"pass": PW}).startswith("{") and not C["relay_add_params"]({"host": "203.0.113.10"}).startswith("{")
   and not C["relay_add_params"]({"host": "203.0.113.10", "pass": PW, "port": "abc"}).startswith("{") and not C["relay_add_params"](None).startswith("{"))
ck("↩ quay lại: web gửi {back: true} → vpsrelay nhận {do: back}, không cần IP / mật khẩu; 'back' không phải đúng true → vẫn đòi IP",
   json.loads(C["relay_add_params"]({"back": True})) == {"do": "back"} and not C["relay_add_params"]({"back": "true"}).startswith("{"))
ck("📡 cài TURN (10/12aa): web gửi {turn: true, host, port, pass} → vpsrelay nhận {do: turn, host, port, user, pass}, không kèm domain",
   json.loads(C["relay_add_params"]({"turn": True, "host": "203.0.113.10", "port": 2222, "pass": PW, "domain": "bo.example.net"}))
   == {"do": "turn", "host": "203.0.113.10", "port": 2222, "user": "root", "pass": PW}
   and not C["relay_add_params"]({"turn": True, "pass": PW}).startswith("{"))
P = {}
def popen_ok(args, **kw): P["args"] = args; P["p"] = FakeP(["CB_STEP 1/7 Tìm công cụ SSH của Windows", "   VPS: ubuntu · x86_64", "CB_STEP 7/7 Ghi cấu hình", "CB_DONE VPS mới r3.example.net đã sẵn sàng."], 0); return P["p"]
res = C["relay_add_run"]("j1", line, popen_ok)
ck("relay_add_run: mật khẩu chỉ đi qua STDIN của vpsrelay (không nằm trên dòng lệnh); tiến độ CB_STEP → msg, mọi dòng → out; xong trả lời báo CB_DONE",
   PW not in " ".join(map(str, P["args"])) and P["args"][-1].endswith("vpsrelay.py") and json.loads(P["p"]._w.decode("utf-8"))["pass"] == PW
   and JOBS["j1"]["msg"].startswith("7/7") and "CB_STEP 1/7" in JOBS["j1"]["out"] and res.startswith("VPS mới r3.example.net"), (P.get("args"), JOBS))
def popen_bad(args, **kw): return FakeP(["CB_STEP 3/7 Nối SSH tới VPS", "CB_ERR VPS từ chối mật khẩu (sai mật khẩu, hoặc VPS không cho root đăng nhập bằng mật khẩu)."], 2)
try: C["relay_add_run"]("j1", line, popen_bad); em = ""
except RuntimeError as e: em = str(e)
ck("vpsrelay báo lỗi → việc trên web báo đúng lời đó", em.startswith("VPS từ chối mật khẩu"), em)
ck("đường admin/relay-add: chỉ admin (nằm trong khối admin), chỉ Windows, cần file vpsrelay.py, 1 việc 1 lúc, không ghi thân yêu cầu vào nhật ký",
   'if act == "relay-add" and self.command == "POST":' in CPA and CPA.index('if parts and parts[0] == "admin":') < CPA.index('if act == "relay-add"')
   and 'log("admin thay VPS trung chuyển:", me["uid"])' in CPA and "relay_add_run(j, pj)" in CPA and 'if not pj.startswith("{")' in CPA)

print("8. cài file mới + lớp bảo vệ")
spec2 = importlib.util.spec_from_file_location("sua_k", os.path.join(ROOT, "windows", "sua-tat-ca.py")); sua = importlib.util.module_from_spec(spec2)
with contextlib.redirect_stdout(io.StringIO()): spec2.loader.exec_module(sua)
ck("sua-tat-ca tải vpsrelay.py (file MỚI, cài kèm cpapi) với đúng dấu bản có thật trong file; lớp bảo vệ của nó có ở CẢ sua-tat-ca lẫn guard và giống nhau",
   ("windows/vpsrelay.py", "vpsrelay.py", 'VPSRELAY_VER = "03/12l"', None) in sua.FILES and 'VPSRELAY_VER = "03/12l"' in VPS and sua.NEW_WITH.get("vpsrelay.py") == "cpapi.py"
   and sua.MUST["vpsrelay.py"] == ("def bootstrap(", "def chk_params(", "def clean(") and all(m in VPS for m in sua.MUST["vpsrelay.py"])
   and '"windows/vpsrelay.py": ("def bootstrap(", "def chk_params(", "def clean("),' in GRD)
ck("vpsrelay có dòng số đời (cb-gen) ≥ bản gốc; không tải thêm chương trình nào về máy chủ Windows; không in bí mật",
   sua.gen_of(SUA.encode("utf-8")) >= 2026120312 and sua.gen_of(VPS.encode("utf-8")) >= 2026120312 and sua.gen_of(CPA.encode("utf-8")) >= 2026120312 and "plink" not in VPS.lower() and "putty" not in VPS.lower()
   and 'say("CB_ERR " + str(e))' in VPS)
r2 = subprocess.run([sys.executable, os.path.join(ROOT, "windows", "vpsrelay.py")], input="{}\n", capture_output=True, text=True, timeout=60, cwd=tempfile.gettempdir())
ck("KHÓI: chạy thật vpsrelay.py với đầu vào rỗng → không Traceback, báo CB_ERR dễ hiểu, thoát mã 2", r2.returncode == 2 and "CB_ERR" in r2.stdout and "Traceback" not in r2.stdout + r2.stderr, (r2.returncode, r2.stdout, r2.stderr[-200:]))

print("\n%d/%d đạt" % (OK, OK + FAIL)); sys.exit(1 if FAIL else 0)

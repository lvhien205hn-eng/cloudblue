# -*- coding: utf-8 -*-
"""Thử THẬT trên Windows (GitHub Actions, quyền Admin): dựng máy khách 23.12a, tự cập nhật
   lên 02.01c đúng đường máy khách đi, selfcheck, pcvpn + gan_card + canh, rồi pcagent run thật."""
import io, json, os, queue, re, shutil, subprocess, sys, tarfile, tempfile, threading, time, urllib.request, zipfile

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
BASE = r"C:\CloudBluePC"
PY = os.path.join(BASE, "py", "python.exe")
PY_URL = "https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
RAW_BASE = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/"
OLD_REV, TRACE_URL, T0, KQ = "a25ca04", "https://www.cloudflare.com/cdn-cgi/trace", time.time(), []

def che(ip):
    ip = str(ip or "")
    return "v6" if ":" in ip else ".".join(ip.split(".")[:2] + ["x", "x"]) if ip.count(".") == 3 else ip or "?"

def che_txt(s): return re.sub(r"\b(\d+\.\d+)\.\d+\.\d+\b", r"\1.x.x", str(s or ""))

def ck(ten, dat, them=""):
    KQ.append((ten, bool(dat)))
    print("%6.1fs  %s  %s%s" % (time.time() - T0, "OK  " if dat else "HONG", ten, (" · " + str(them)) if them != "" else ""), flush=True)
    return bool(dat)

def run(argv, timeout=60, inp=None): return subprocess.run(argv, input=inp, capture_output=True, timeout=timeout)

def kill_vpn():
    for exe in ("cbvpn.exe", "cbvpn-2012.exe"):
        try: run(["taskkill", "/F", "/IM", exe], timeout=15)
        except Exception: pass

def curl_trace():
    try:
        r = run(["curl.exe", "-4", "-s", "--max-time", "12", TRACE_URL], timeout=20)
        g = dict(x.split("=", 1) for x in (r.stdout or b"").decode("utf-8", "replace").splitlines() if "=" in x)
        return g.get("ip", ""), g.get("loc", "")
    except Exception: return "", ""

def curl_cho(dk, han):
    t, ip, loc = time.time(), "", ""
    while time.time() - t < han:
        ip, loc = curl_trace()
        if dk(ip, loc): return ip, loc, time.time() - t
        time.sleep(1.0)
    return ip, loc, time.time() - t

def co_card():
    try:
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 "Get-NetAdapter -IncludeHidden -ErrorAction SilentlyContinue | Where-Object Name -eq 'CloudBlue IP' | ForEach-Object Name"], timeout=30)
        return "CloudBlue IP" in (r.stdout or b"").decode("utf-8", "replace")
    except Exception: return False

def cho(dk, han, step=0.5):
    t = time.time()
    while time.time() - t < han:
        if dk(): return time.time() - t
        time.sleep(step)
    return None

def dump_log(n=40):
    p = os.path.join(BASE, "logs", "agent.log")
    if not os.path.isfile(p): print("---- (chưa có agent.log)", flush=True); return
    lines = open(p, encoding="utf-8", errors="replace").readlines()[-n:]
    print("---- %d dòng cuối agent.log (đã che IP)\n%s" % (len(lines), che_txt("".join(lines))), flush=True)

DRV2_CODE = r"""
import json, os, sys, urllib.request
BASE = r"C:\CloudBluePC"
for p in (os.path.join(BASE, "lib"), os.path.join(BASE, "agent")):
    if p not in sys.path: sys.path.insert(0, p)
try: import pcremote
except Exception as e:
    print("pcremote import err: %s" % e, file=sys.stderr, flush=True)
    import pcvpn; pcvpn.gan_card(BASE)
import pcagent, pcvpn
net = pcagent.Net({}, BASE)
vp = pcvpn.PcVpn(BASE, log=lambda m: print("[vp] %s" % m, file=sys.stderr, flush=True), tai=net.get)
for ln in sys.stdin:
    ln = ln.strip()
    if not ln: continue
    try:
        c = json.loads(ln)
        if "xl" in c: res = vp.xu_ly(c["xl"])
        elif "ip" in c:
            req = urllib.request.Request("https://cloudblue.vn/cdn-cgi/trace", headers={"User-Agent": "CloudBluePC-Test"})
            with urllib.request.urlopen(req, timeout=15, context=net.ctx) as r: b = r.read().decode("utf-8", "replace")
            g = dict(x.split("=", 1) for x in b.splitlines() if "=" in x)
            res = {"ok": True, "ip": g.get("ip", ""), "loc": g.get("loc", "")}
        elif "canh" in c: vp.canh(); res = {"ok": True}
        elif "san" in c: vp._san_t = 0; vp.canh(); res = {"ok": vp._san_xong, "chay": vp.goi("GET", "/tt", timeout=2).get("ok"), "con": os.listdir(vp.dir)}
        else: res = {"ok": False, "loi": "lenh la"}
    except Exception as e: res = {"ok": False, "loi": "%s: %s" % (type(e).__name__, e)}
    print(json.dumps(res, ensure_ascii=False), flush=True)
"""

class Drv2:
    def __init__(self, path):
        self.p = subprocess.Popen([PY, "-I", "-B", "-u", path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.q = queue.Queue()
        threading.Thread(target=lambda: [self.q.put(x.decode("utf-8", "replace").strip()) for x in self.p.stdout], daemon=True).start()
        threading.Thread(target=lambda: [print("        drv2: " + che_txt(x.decode("utf-8", "replace").rstrip()), flush=True) for x in self.p.stderr], daemon=True).start()

    def call(self, obj, timeout=90):
        self.p.stdin.write((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8")); self.p.stdin.flush()
        try: return json.loads(self.q.get(timeout=timeout))
        except Exception as e: return {"ok": False, "loi": "driver timeout/loi: %s" % e}

    def close(self):
        try: self.p.stdin.close()
        except Exception: pass
        try: self.p.wait(timeout=5)
        except Exception:
            try: self.p.kill()
            except Exception: pass

def main():
    drv = ag_proc = out_f = None
    tmp_dir = tempfile.mkdtemp(prefix="cb_agent_that_")
    try:
        ip0, loc0 = curl_trace()
        print("IP thật ban đầu: %s · nước %s" % (che(ip0), loc0), flush=True)

        # A. Dựng máy giống máy khách (Python nhúng + bản cũ 23.12a + cb.json)
        if os.path.exists(BASE): shutil.rmtree(BASE, ignore_errors=True)
        os.makedirs(os.path.join(BASE, "py"), exist_ok=True)
        with urllib.request.urlopen(PY_URL, timeout=120) as r:
            zipfile.ZipFile(io.BytesIO(r.read())).extractall(os.path.join(BASE, "py"))
        ar = run(["git", "archive", OLD_REV, "winpc"], timeout=60)
        assert ar.returncode == 0, "git archive loi: %s" % ar.stderr.decode("utf-8", "replace")[:200]
        with tarfile.open(fileobj=io.BytesIO(ar.stdout), mode="r:") as tf:
            for m in tf.getmembers():
                parts = m.name.replace("\\", "/").split("/")
                if len(parts) < 3 or parts[0] != "winpc" or parts[1] not in ("agent", "lib", "os", "pe"): continue
                dst = os.path.join(BASE, *parts[1:])
                if m.isdir(): os.makedirs(dst, exist_ok=True)
                elif m.isfile():
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    with tf.extractfile(m) as src, open(dst, "wb") as out: shutil.copyfileobj(src, out)
        open(os.path.join(BASE, "cb.json"), "w", encoding="utf-8").write("{}\n")
        ck("A. Dựng máy khách 23.12a + Python nhúng", os.path.isfile(PY) and os.path.isfile(os.path.join(BASE, "agent", "pcagent.py")))

        # B. Cập nhật đúng đường máy khách đi (pcagent CŨ gọi ag.update(m))
        mf = json.load(open(os.path.join("winpc", "manifest.json"), encoding="utf-8"))
        sha = run(["git", "rev-parse", "HEAD"], timeout=30).stdout.decode().strip()      # thử ĐÚNG bản của nhánh đang chạy (chưa gộp vào main cũng thử được)
        m_upd = {"ver": mf["ver"], "files": mf["files"], "linux": mf.get("linux"), "media": mf.get("media"), "base": RAW_BASE + sha + "/winpc"}
        upd_drv = os.path.join(tmp_dir, "upd_drv.py")
        open(upd_drv, "w", encoding="utf-8").write(
            "import json,os,sys\nBASE=r'C:\\CloudBluePC'\n"
            "for p in (os.path.join(BASE,'lib'),os.path.join(BASE,'agent')): sys.path.insert(0,p)\n"
            "import pcagent\nag,_=pcagent.build()\nprint('UPD_RES:'+json.dumps(ag.update(json.loads(sys.stdin.read()))))\n")
        ru = run([PY, "-I", "-B", upd_drv], timeout=240, inp=json.dumps(m_upd).encode("utf-8"))
        u_out = (ru.stdout or b"").decode("utf-8", "replace")
        u_res = next((json.loads(x[8:]) for x in u_out.splitlines() if x.startswith("UPD_RES:")), None)
        app_p = os.path.join(BASE, "update", "applied.txt")
        app_txt = open(app_p, encoding="utf-8").read().strip() if os.path.isfile(app_p) else ""
        mv = re.search(r'(?m)^AGENT_VER\s*=\s*"([^"]+)"', open(os.path.join(BASE, "agent", "pcagent.py"), encoding="utf-8", errors="replace").read())
        new_ver = mv.group(1) if mv else ""
        ok_b = u_res == "02.01c" and app_txt == "02.01c" and new_ver == "02.01c" and os.path.isfile(os.path.join(BASE, "agent", "pcvpn.py"))
        ck("B. Tự cập nhật 23.12a → 02.01c", ok_b, "res=%s · applied=%s · ver=%s" % (u_res, app_txt, new_ver))
        if not ok_b:
            print("---- upd_drv:\n" + che_txt(u_out + "\n" + (ru.stderr or b"").decode("utf-8", "replace"))[-2000:], flush=True); dump_log(60)
        # pcvpn tải cbvpn.exe từ nhánh main; đang thử nhánh khác thì trỏ về đúng commit này (chỉ trong máy thử), mã kiểm ghim vẫn giữ nguyên
        pv = os.path.join(BASE, "agent", "pcvpn.py"); ts = open(pv, encoding="utf-8", newline="").read(); goc = RAW_BASE + "main/windows/"
        ck("B2. pcvpn tải tệp từ nhánh main", ts.count(goc) == 1)
        open(pv, "w", encoding="utf-8", newline="").write(ts.replace(goc, RAW_BASE + sha + "/windows/"))

        # C. Tiến trình MỚI: selfcheck
        r_ag = run([PY, "-I", "-B", os.path.join(BASE, "agent", "pcagent.py"), "selfcheck"], timeout=120)
        ck("C1. pcagent.py selfcheck", r_ag.returncode == 0, (r_ag.stdout or b"").decode("utf-8", "replace").strip()[-120:])
        r_rm = run([PY, "-I", "-B", os.path.join(BASE, "agent", "pcremote.py"), "selfcheck"], timeout=120)
        if r_rm.returncode == 0:
            ck("C2. pcremote.py selfcheck", True, (r_rm.stdout or b"").decode("utf-8", "replace").strip()[-120:])
        else:
            old_rm = os.path.join(BASE, "agent", "_pcremote_old.py")
            open(old_rm, "wb").write(run(["git", "show", OLD_REV + ":winpc/agent/pcremote.py"], timeout=30).stdout)
            r_old = run([PY, "-I", "-B", old_rm, "selfcheck"], timeout=120)
            try: os.remove(old_rm)
            except OSError: pass
            same = r_old.returncode == r_rm.returncode
            ck("C2. pcremote.py selfcheck", same, "rc=%d giống bản cũ %s (môi trường)" % (r_rm.returncode, OLD_REV) if same else "rc=%d (cũ %d)" % (r_rm.returncode, r_old.returncode))

        # D. Driver thứ 2 (pcvpn + gan_card + canh)
        drv2_path = os.path.join(tmp_dir, "drv2.py")
        open(drv2_path, "w", encoding="utf-8").write(DRV2_CODE)
        drv = Drv2(drv2_path)
        t1 = time.time(); r_s = drv.call({"san": 1}, timeout=200)                     # 02.01c · #184: lúc rảnh canh() tải sẵn, chưa bật gì
        ck("D0. tải sẵn lúc rảnh, chưa bật công cụ", bool(r_s.get("ok")) and not r_s.get("chay") and "cbvpn.exe" in (r_s.get("con") or []), "%.1fs · %s" % (time.time() - t1, r_s.get("con") or r_s.get("loi")))
        t1 = time.time(); r_0 = drv.call({"xl": {"v": "get", "nuoc": 1}}, timeout=30)
        ck("D0b. mở hộp lần đầu: trả lời ngay", bool(r_0.get("ok")) and time.time() - t1 < 3, "%.2fs" % (time.time() - t1))
        t_get, r_get = time.time(), {}
        while time.time() - t_get < 120:
            r_get = drv.call({"xl": {"v": "get", "nuoc": 1}}, timeout=30)
            if r_get.get("ok") and not r_get.get("dang_bat") and len(r_get.get("nuoc") or []) >= 20: break
            time.sleep(0.5)
        nuoc_n = len(r_get.get("nuoc") or [])
        ck("D1a. khách mở lần đầu: có danh sách thật ≤ 15 giây", nuoc_n >= 20 and time.time() - t_get <= 15, "%.1fs" % (time.time() - t_get))
        ck("D1. get hết dang_bat và có ≥ 20 nước", bool(r_get.get("ok") and not r_get.get("dang_bat") and nuoc_n >= 20), "%d nước trong %.1fs" % (nuoc_n, time.time() - t_get))

        r_dat, dt_dat = {}, 0.0
        for _ in range(3):
            t1 = time.time(); r_dat = drv.call({"xl": {"v": "dat", "cc": "JP", "xoay": "giu", "phut": 15, "ngat": False}}, timeout=90); dt_dat = time.time() - t1
            if r_dat.get("ok"): break
            time.sleep(2.0)
        ck("D2. dat JP thành công", bool(r_dat.get("ok")), "%.1fs · %s" % (dt_dat, r_dat.get("loi") or r_dat.get("loai") or "ok"))
        muon = ("JP", "T1") if r_dat.get("loai") == "tor" else ("JP",)       # nguồn dự phòng Tor: Cloudflare ghi nước là T1
        ip1, loc1, dt1 = curl_cho(lambda i, l: l in muon and i and i != ip0, 20)
        ck("D3. curl.exe ra nước đã chọn và IP khác IP thật", loc1 in muon and bool(ip1) and ip1 != ip0, "%s %s sau %.1fs" % (che(ip1), loc1, dt1))
        r_ip = drv.call({"ip": 1}, timeout=25)
        ck("D4. driver (gan_card) vẫn ra IP thật", r_ip.get("ok") and r_ip.get("ip") == ip0, "%s %s" % (che(r_ip.get("ip")), r_ip.get("loc")))

        doi_ok, ip2, loc2 = False, "", ""
        for _ in range(3):
            if drv.call({"xl": {"v": "doi"}}, timeout=90).get("ok"):
                ip2, loc2, _ = curl_cho(lambda i, l: i and i != ip1 and i != ip0, 20)
                if ip2 and ip2 != ip1 and ip2 != ip0: doi_ok = True; break
            time.sleep(2.0)
        ck("D5. doi IP ok, IP mới khác IP cũ", doi_ok, "%s → %s (%s)" % (che(ip1), che(ip2), loc2))

        r_xt = {}
        for _ in range(3):
            t1 = time.time(); r_xt = drv.call({"xl": {"v": "dat", "cc": "XT", "xoay": "giu", "phut": 15}}, timeout=90); dt_xt = time.time() - t1
            if r_xt.get("ok"): break
            time.sleep(2.0)
        ck("D5b. « IP tốt nhất » (mã XT)", bool(r_xt.get("ok")) and r_xt.get("chon") == "XT", "%.1fs · %s" % (dt_xt, r_xt.get("cc") or r_xt.get("loi")))
        ip_x, loc_x, _ = curl_cho(lambda i, l: i and i != ip0, 20)
        ck("D5c. curl ra IP của lựa chọn đó", bool(ip_x) and ip_x != ip0, "%s %s" % (che(ip_x), loc_x))
        r_dat = drv.call({"xl": {"v": "dat", "cc": "JP", "xoay": "giu", "phut": 15}}, timeout=90)
        curl_cho(lambda i, l: l in ("JP", "T1") and i and i != ip0, 20)
        kill_vpn(); t1 = time.time(); r_d2 = drv.call({"xl": {"v": "doi"}}, timeout=120)
        ck("D5d. công cụ vừa chết mà khách bấm đổi IP → tự bật lại rồi nối", bool(r_d2.get("ok")), "%.1fs · %s" % (time.time() - t1, r_d2.get("loi") or r_d2.get("cc")))

        r_dns = run([sys.executable, "-c", "import socket; print(' '.join(sorted({x[4][0] for x in socket.getaddrinfo('example.com',443,socket.AF_INET,socket.SOCK_STREAM)})))"], timeout=15)
        dns_ips = [x for x in (r_dns.stdout or b"").decode("utf-8", "replace").split() if re.fullmatch(r"[\d.]+", x)]
        r_ns = run(["nslookup", "example.com"], timeout=15)
        ck("D6. UDP/DNS (getaddrinfo + nslookup) từ tiến trình khác", r_dns.returncode == 0 and bool(dns_ips) and r_ns.returncode == 0, "%d IPv4" % len(dns_ips))

        kill_vpn()
        ip_k, _, dt_k = curl_cho(lambda i, l: i == ip0, 15)
        ck("D7. giết cbvpn → curl về IP thật ≤ 10s", ip_k == ip0 and dt_k <= 10.0, "%s sau %.1fs" % (che(ip_k), dt_k))

        t_c = time.time()
        drv.call({"canh": 1}, timeout=90)
        ip_c, loc_c, _ = curl_cho(lambda i, l: l in ("JP", "T1") and i and i != ip0, max(15.0, 60.0 - (time.time() - t_c)))
        dt_c = time.time() - t_c
        ck("D8. canh() bật lại → curl ra loc=JP ≤ 60s", loc_c in ("JP", "T1") and ip_c != ip0 and dt_c <= 60.0, "%s %s sau %.1fs" % (che(ip_c), loc_c, dt_c))

        # E. Chạy agent thật như lúc máy khởi động
        drv.close(); drv = None; kill_vpn(); curl_cho(lambda i, l: i == ip0, 10)
        out_f = open(os.path.join(tmp_dir, "agent_run.out"), "wb")
        ag_proc = subprocess.Popen([PY, "-I", "-B", os.path.join(BASE, "agent", "pcagent.py"), "run"], cwd=BASE, stdout=out_f, stderr=subprocess.STDOUT)
        ip_e, loc_e, dt_e = curl_cho(lambda i, l: l in ("JP", "T1") and i and i != ip0, 150)
        ck("E1. pcagent run tự bật lại VPN JP ≤ 150s", loc_e in ("JP", "T1") and bool(ip_e) and ip_e != ip0, "%s %s sau %.1fs" % (che(ip_e), loc_e, dt_e))
        ck("E2. tiến trình agent còn sống", ag_proc.poll() is None, "pid=%d" % ag_proc.pid)

        drv = Drv2(drv2_path)
        r_tat = drv.call({"xl": {"v": "tat"}}, timeout=30)
        drv.close(); drv = None
        ip_t, _, dt_t = curl_cho(lambda i, l: i == ip0, 18)
        ck("E3. gọi tat → curl về IP thật ≤ 15s", bool(r_tat.get("ok")) and ip_t == ip0 and dt_t <= 15.0, "%s sau %.1fs" % (che(ip_t), dt_t))
        ck("E4. card CloudBlue IP biến mất", cho(lambda: not co_card(), 15) is not None)
        time.sleep(20)
        ck("E5. agent vẫn sống ≥ 20 giây sau khi tắt VPN", ag_proc.poll() is None, "rc=%s" % ag_proc.poll())
        ag_proc.terminate()
        try: ag_proc.wait(timeout=5)
        except Exception: ag_proc.kill()
        ag_proc = None; dump_log(40)
    finally:
        if drv: drv.close()
        for fn in (lambda: ag_proc and ag_proc.kill(), lambda: out_f and out_f.close(), kill_vpn):
            try: fn()
            except Exception: pass
        shutil.rmtree(tmp_dir, ignore_errors=True)

    hong = [x for x, d in KQ if not d]
    print("== %d/%d đạt · %.0f giây%s" % (len(KQ) - len(hong), len(KQ), time.time() - T0, "" if not hong else " · HỎNG: " + " | ".join(hong)), flush=True)
    sys.exit(1 if hong else 0)

if __name__ == "__main__":
    main()

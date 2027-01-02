# -*- coding: utf-8 -*-
"""Dựng cbvpn.exe (Windows 10 / Server 2016 trở lên) và cbvpn-2012.exe (Windows 8.1 / Server 2012 R2). 02/01r5 · #173
   python dung.py --ra <thư mục> --go120 <đường dẫn go.exe bản 1.20.14> [--go go]
   Bản 2012 phải dùng Go 1.20 (Go 1.21 trở lên không chạy trên 2012 R2) + gVisor cũ (go.legacy.mod, thẻ dựng « cu »)."""
import argparse, hashlib, os, subprocess, sys, tempfile, threading
GOC = os.path.dirname(os.path.abspath(__file__))


def dung(go, ra, ten, them, env_them):
    env = dict(os.environ, CGO_ENABLED="0", GOOS="windows", GOARCH="amd64", **env_them)
    ra_f = os.path.join(ra, ten)
    r = subprocess.run([go, "build", *them, "-trimpath", "-buildvcs=false", "-ldflags", "-s -w", "-o", ra_f, "."],
                       cwd=GOC, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if r.returncode:
        return "%s: HỎNG\n%s" % (ten, r.stdout.decode("utf-8", "replace")[-3000:]), False
    d = open(ra_f, "rb").read()
    return "%s · %d byte · sha256 %s" % (ten, len(d), hashlib.sha256(d).hexdigest()), True


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ra", required=True); p.add_argument("--go", default="go"); p.add_argument("--go120", default="")
    a = p.parse_args(); ra = os.path.abspath(a.ra); os.makedirs(ra, exist_ok=True)
    viec = [(a.go, "cbvpn.exe", [], {})]
    if a.go120:
        viec.append((a.go120, "cbvpn-2012.exe", ["-modfile=go.legacy.mod", "-mod=mod", "-tags", "cu"], {"GOTOOLCHAIN": "local", "GOFLAGS": ""}))
    kq = [None] * len(viec)
    def chay(i): kq[i] = dung(viec[i][0], ra, *viec[i][1:])
    ts = [threading.Thread(target=chay, args=(i,)) for i in range(len(viec))]
    [t.start() for t in ts]; [t.join() for t in ts]
    for c, _ in kq: print(c)
    sys.exit(0 if all(ok for _, ok in kq) else 1)


if __name__ == "__main__": main()

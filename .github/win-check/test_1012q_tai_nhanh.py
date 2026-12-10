# -*- coding: utf-8 -*-
"""10/12q · cài từ link: tải song song nhiều kết nối (HTTP Range) + tải tiếp khi rớt + quay về 1 kết nối khi nguồn không cho chia đoạn."""
import os, sys, threading, time, http.server, socketserver, hashlib, urllib.request
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CP = open(os.path.join(ROOT, "cpapi.py"), encoding="utf-8").read()
OK = [0, 0]
def ck(n, c):
    OK[1] += 1; OK[0] += bool(c); print(("  ✓ " if c else "  ✗ ") + n)
ns = {"os": os, "time": time, "threading": threading, "urllib": urllib, "JOBS": {"j": {}}, "MAX_FILE": 4 * 1024 ** 3, "log": lambda *a: None}
exec(CP[CP.index("DL_CONNS = 8"):CP.index("def wait_ready(")], ns)
ns["DL_SEG"] = 64 * 1024
DATA = os.urandom(1_000_003); FAIL = {"n": 0}; HITS = []
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        rg = self.headers.get("Range")
        if self.path.startswith("/norange") or not rg:
            self.send_response(200); self.send_header("Content-Length", str(len(DATA))); self.end_headers(); self.wfile.write(DATA); return
        a, b = rg.split("=")[1].split("-"); a, b = int(a), int(b or len(DATA) - 1); HITS.append(a)
        body = DATA[a:b + 1]
        self.send_response(206); self.send_header("Content-Range", f"bytes {a}-{b}/{len(DATA)}"); self.send_header("Content-Length", str(len(body))); self.end_headers()
        if self.path.startswith("/flaky") and FAIL["n"] < 3 and len(body) > 1000:      # rớt giữa đoạn 3 lần
            FAIL["n"] += 1; self.wfile.write(body[:700]); self.wfile.flush(); self.connection.shutdown(2); return
        self.wfile.write(body)
class TS(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True
srv = TS(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f"http://127.0.0.1:{srv.server_address[1]}"
op = urllib.request.build_opener(); P = os.path.join(os.environ.get("TEMP", "/tmp"), "cbpdl_test.bin")
ns["pdl"](op, U + "/ok", P, len(DATA), "j", conns=8)
ck("8 kết nối: đúng từng byte", open(P, "rb").read() == DATA)
ck("chia đủ đoạn 64KB", len(set(HITS)) >= len(DATA) // (64 * 1024))
ck("báo tiến độ có MB/s", "MB/s" in ns["JOBS"]["j"].get("msg", "") or "MB" in ns["JOBS"]["j"].get("msg", ""))
ns["pdl"](op, U + "/flaky", P, len(DATA), "j", conns=4)
ck("rớt giữa đoạn → tải tiếp đúng chỗ, file vẫn đúng", FAIL["n"] == 3 and open(P, "rb").read() == DATA)
try: ns["pdl"](op, U + "/norange", P, len(DATA), "j"); e = None
except Exception as x: e = x
ck("nguồn không trả 206 → _NotRanged", type(e).__name__ == "_NotRanged")
ns["download_one"](op, U + "/norange", P, "x", "j")
ck("1 kết nối (dự phòng) đúng file", open(P, "rb").read() == DATA)
os.remove(P); srv.shutdown()
D = CP[CP.index("def download(url, jid"):CP.index("DL_CONNS = 8")]
ck("download: file ≥ 8MB + Accept-Ranges không phải none → pdl, lỗi → download_one", "total >= DL_SPLIT_MIN" in D and "pdl(opener, final, path, total, jid, name)" in D
   and "return download_one(opener, final, path, name, jid)" in D and 'log("tải song song lỗi' in D)
ck("vẫn chặn trang web / Drive riêng tư TRƯỚC khi chia đoạn", D.index("text/html") < D.index("DL_SPLIT_MIN"))
ck("link chuyển hướng vẫn qua SafeRedirect (cùng opener)", "opener = urllib.request.build_opener(SafeRedirect)" in D)
i = CP.find('if act == "dlspeed"'); B = CP[i:i + 700]
ck("dlspeed: chỉ admin, link riêng phải https công khai", 'if not me["admin"]: return self.send_json(403' in B and "public_host(" in B)
print(f"\n{OK[0]}/{OK[1]} đạt"); sys.exit(0 if OK[0] == OK[1] else 1)

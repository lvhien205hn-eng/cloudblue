# -*- coding: utf-8 -*-
"""05/12 · app Android: nối máy SO LE như web (StreamClient.race) — trước đây thử lần lượt LAN 0,4 s → IP công khai 2 s → Cloudflare 8 s.
   Kiểm tĩnh mã nguồn.  Chạy:  python test_android_race.py [thư mục gốc repo]"""
import os, re, sys
try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass
ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
F = os.path.join(ROOT, "android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")
S = open(F, encoding="utf-8").read().replace("\r\n", "\n")

OK = [0, 0]
def ck(n, c, x=""):
    OK[1] += 1
    if c: OK[0] += 1; print("  ✓", n)
    else: print("  ✗", n, "→", str(x)[:300])

def body(sig):
    i = S.find(sig); j = S.find("{", i); d = 0
    for k in range(j, len(S)):
        d += S[k] == "{"; d -= S[k] == "}"
        if d == 0: return S[j:k + 1]
    return ""

op = body("private Session open(JSONObject ep)")
rc = body("private Session race(final List<Path> paths, final String cert)")
ck("open() giao cho race(), không còn vòng thử lần lượt", "return race(paths, cert);" in op and "for (Path p : paths)" not in op, op[-400:])
ck("RACE_GAP_MS = 500 (so le 0,5 giây như app PC)", "private static final long RACE_GAP_MS = 500;" in S)
ck("mỗi đường nối ở luồng riêng (dialWs / dialDirect)", 'new Thread(() -> {' in rc and "p.ws ? dialWs(p) : dialDirect(p, cert)" in rc and '"BRS-dial"' in rc)
ck("chỉ 1 đường thắng (khoá chung) · đã đóng thì không nhận", "if (got != null && win[0] == null && !closed)" in rc)
ck("đường thua / nối xong muộn bị cắt (kill)", "if (got != null && !won) kill(got);" in rc)
ck("đường trước hỏng hết → mở đường kế ngay (không chờ đủ 0,5 giây)", "done[0] < started" in rc and "lk.wait(left);" in rc)
ck("vẫn nhớ 'đường trực tiếp hỏng' 6 giờ khi Cloudflare thắng sau lỗi trực tiếp",
   "wsAfterFail = s != null && winP[0].ws && dfail[0];" in rc and "putLong(failKey(), System.currentTimeMillis())" in rc)
ck("mọi đường hỏng → ném lỗi cuối (IOException), đã đóng → 'closed'",
   'if (closed) throw new IOException("closed");' in rc and "if (e instanceof IOException) throw (IOException) e;" in rc)
ck("chờ có khoá + notifyAll (không bận vòng)", "synchronized (lk)" in rc and "lk.notifyAll();" in rc and "lk.wait(250);" in rc)

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

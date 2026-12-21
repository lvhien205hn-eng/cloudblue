# Dựng cbvsync (Go → linux/arm64) rồi đóng gói vào realphone/realvsync.py. Chạy: python realphone/cbvsync/dong-goi.py
import base64, hashlib, lzma, os, re, subprocess, sys, tempfile, textwrap
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(os.path.dirname(H), "realvsync.py")
b = os.path.join(tempfile.mkdtemp(), "cbvsync")
subprocess.run(["go", "build", "-trimpath", "-buildvcs=false", "-ldflags", "-s -w -buildid=", "-o", b, "."], cwd=H, check=True, env=dict(os.environ, GOOS="linux", GOARCH="arm64", CGO_ENABLED="0"))
raw = open(b, "rb").read(); pk = base64.b64encode(lzma.compress(raw, preset=9 | lzma.PRESET_EXTREME)).decode()
sh = open(os.path.join(H, "cb_vsync.sh"), encoding="utf-8").read().replace("\r\n", "\n")
s = open(OUT, encoding="utf-8").read()
s = re.sub(r'BIN_SHA = "[0-9a-f]*"', f'BIN_SHA = "{hashlib.sha256(raw).hexdigest()}"', s)
s = re.sub(r"(# >>> SCRIPT\n).*?(# <<< SCRIPT\n)", lambda m: m[1] + "SCRIPT = " + repr(sh) + "\n" + m[2], s, flags=re.S)
s = re.sub(r"(# >>> BIN\n).*?(# <<< BIN\n)", lambda m: m[1] + 'BIN_XZ64 = """\n' + "\n".join(textwrap.wrap(pk, 4000)) + '\n"""\n' + m[2], s, flags=re.S)
open(OUT, "w", encoding="utf-8", newline="\n").write(s); print("đã đóng gói", len(raw), "byte →", os.path.getsize(OUT), "byte", OUT)

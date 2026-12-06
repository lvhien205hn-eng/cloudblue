# -*- coding: utf-8 -*-
"""06/12f · kiểm bộ UDP (WebRTC .so) của BẢN WEB trước khi phát hành APK — lỗi là DỪNG (app tải về sẽ không nạp được):
    1. số bản stream-webrtc-android trong build.gradle == RtcLib.VER (bản web) — đổi bản thư viện mà quên tải lại .so là hỏng UDP
    2. PINS (abi, sha256, cỡ) trong src/web/.../RtcLib.java khớp .so trong AAR thật (gradle cache) — nếu tìm được AAR
    3. blueroblox-site/download/webrtc/<VER>-<abi>.so.gz giải nén ra đúng sha256 + cỡ đã ghim
    4. APK web (nếu đã build) KHÔNG còn chứa libjingle_peerconnection_so.so (cỡ APK gọn)
Dùng: python3 android-app/check-rtclib.py [đường dẫn APK web]
"""
import glob, gzip, hashlib, io, os, re, sys, zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "android-app", "app")
bad = []


def say(ok, msg):
    print(("  ✓ " if ok else "  ✗ ") + msg)
    if not ok: bad.append(msg)


gr = open(os.path.join(APP, "build.gradle"), encoding="utf-8").read()
lib = open(os.path.join(APP, "src", "web", "java", "shop", "blueroblox", "app", "RtcLib.java"), encoding="utf-8").read()
m = re.search(r"io\.getstream:stream-webrtc-android:([0-9][0-9A-Za-z.\-]*)'", gr)
gver = m.group(1) if m else ""
m = re.search(r'static final String VER = "([^"]+)"', lib)
lver = m.group(1) if m else ""
pins = re.findall(r'\{"([a-z0-9_\-]+)", "([0-9a-f]{64})", "(\d+)"\}', lib)
print("bộ UDP bản web: stream-webrtc-android %s · RtcLib.VER %s · %d loại CPU" % (gver, lver, len(pins)))
say(gver and gver == lver, "build.gradle stream-webrtc-android == RtcLib.VER")
say({p[0] for p in pins} == {"arm64-v8a", "armeabi-v7a", "x86_64"}, "PINS có arm64-v8a · armeabi-v7a · x86_64")
say(re.search(r'variant\.flavorName == "web"\) variant\.packaging\.jniLibs\.excludes\.add\("\*\*/libjingle_peerconnection_so\.so"\)', gr),
    "build.gradle: bản web loại libjingle_peerconnection_so.so khỏi APK")

aars = sorted(glob.glob(os.path.expanduser("~/.gradle/caches/**/stream-webrtc-android-%s.aar" % gver), recursive=True)) if gver else []
if aars:
    z = zipfile.ZipFile(aars[0])
    for abi, sha, size in pins:
        try: b = z.read("jni/%s/libjingle_peerconnection_so.so" % abi)
        except KeyError: b = b""
        say(len(b) == int(size) and hashlib.sha256(b).hexdigest() == sha, "AAR %s khớp PINS (%d byte)" % (abi, len(b)))
else:
    print("  (không thấy AAR trong gradle cache — bỏ qua đối chiếu AAR)")

for abi, sha, size in pins:
    p = os.path.join(ROOT, "blueroblox-site", "download", "webrtc", "%s-%s.so.gz" % (lver, abi))
    try:
        raw = open(p, "rb").read(); b = gzip.decompress(raw)
        say(len(b) == int(size) and hashlib.sha256(b).hexdigest() == sha, "web/download/webrtc/%s-%s.so.gz (%.1f MB) khớp PINS" % (lver, abi, len(raw) / 1e6))
    except Exception as e:
        say(False, "thiếu / hỏng %s: %s" % (os.path.relpath(p, ROOT), e))

apk = sys.argv[1] if len(sys.argv) > 1 else os.path.join(APP, "build", "outputs", "apk", "web", "release", "app-web-release.apk")
if os.path.exists(apk):
    names = zipfile.ZipFile(apk).namelist()
    so = [n for n in names if n.endswith("libjingle_peerconnection_so.so")]
    say(not so, "APK web không chứa .so WebRTC (%.2f MB)%s" % (os.path.getsize(apk) / 1e6, (" — còn: " + ", ".join(so)) if so else ""))
    say(any(n.startswith("classes") and n.endswith(".dex") for n in names), "APK web có classes.dex")
else:
    print("  (chưa có APK web — bỏ qua kiểm APK)")

print("LỖI: " + " · ".join(bad) if bad else "bộ UDP bản web: ĐỦ")
sys.exit(1 if bad else 0)

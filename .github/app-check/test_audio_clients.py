# -*- coding: utf-8 -*-
"""05/12c · H — Kiểm thử 3 client âm thanh: app Android (tĩnh) · app PC (PyAV Opus, hàng đợi, âm lượng, bản dịch EN) · web play.html (chạy thật trong Node).
   Chạy: python .github/app-check/test_audio_clients.py [thư mục gốc repo]"""
import json, math, os, re, shutil, struct, subprocess, sys, tempfile, time

try: sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception: pass

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
OK = [0, 0]
def ck(name, cond, extra=""):
    OK[1] += 1
    if cond: OK[0] += 1; print("  ✓", name)
    else: print("  ✗", name, "→", str(extra)[:500])

def rd(*p): return open(os.path.join(ROOT, *p), encoding="utf-8").read().replace("\r\n", "\n")

print("1. app Android (StreamClient.java + ControlActivity.java)")
SC = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "StreamClient.java")
CA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "ControlActivity.java")
ck("StreamClient: mã 0x1D AUDIO_CTL · 0x89 AUDIO_INFO · 0x8A AUDIO",
   "C_AUDIO_CTL = 0x1D" in SC and "S_AUDIO_INFO = 0x89" in SC and "S_AUDIO = 0x8A" in SC)
ck("StreamClient: HELLO gửi audio:1 (chỉ điện thoại, không preview/pc) + audioCtl() + AudioSink",
   'hello.put("audio", 1)' in SC and "public void audioCtl(boolean on)" in SC and "public interface AudioSink" in SC)
ck("ControlActivity: MediaCodec audio/opus + csd-0/csd-1/csd-2 + AudioTrack USAGE_GAME/CONTENT_TYPE_MUSIC",
   'MediaCodec.createDecoderByType("audio/opus")' in CA
   and '"csd-0"' in CA and '"csd-1"' in CA and '"csd-2"' in CA
   and "AudioAttributes.USAGE_GAME" in CA and "AudioAttributes.CONTENT_TYPE_MUSIC" in CA
   and "AudioTrack" in CA)
ck("ControlActivity: phím âm lượng chỉnh STREAM_MUSIC + nút 🔊/🔇 nhớ SharedPreferences + gửi AUDIO_CTL + bỏ gói trễ > 300ms",
   "setVolumeControlStream(AudioManager.STREAM_MUSIC)" in CA
   and 'pref.getBoolean("audio_on", true)' in CA
   and "client.audioCtl(audioOn)" in CA
   and "MAX_LAG_MS = 300L" in CA)

print("2. app PC (brstream.py + bluepc.py + bluepc_en.py)")
BRS = rd("pc-client", "brstream.py")
BPC = rd("pc-client", "bluepc.py")
ck("brstream.py: C_AUDIO_CTL=0x1D · S_AUDIO_INFO=0x89 · S_AUDIO=0x8A · HELLO audio:1 · audio_ctl()",
   re.search(r"C_MOUSE, C_MACRO, C_AUDIO_CTL(, C_RTC)? = 0x1B, 0x1C, 0x1D\b", BRS) and "S_AUDIO_INFO, S_AUDIO" in BRS   # 06/12a: dòng có thêm C_RTC = 0x1E
   and 'hello["audio"] = 1' in BRS and "def audio_ctl(self, on):" in BRS)
ck("bluepc.py: nút âm thanh trong thanh công cụ + thanh trượt 0–100% + lưu prefs + truyền audio=not self.pc",
   '("audio", "Âm thanh")' in BPC and "audio_vol" in BPC and "audio_on" in BPC
   and "audio=not self.pc" in BPC and "class AudioPlayer:" in BPC)

sys.path.insert(0, os.path.join(ROOT, "pc-client"))
tmpd = tempfile.mkdtemp()
os.environ["APPDATA"] = tmpd; os.environ["HOME"] = tmpd
os.makedirs(os.path.join(tmpd, "BlueRobloxPC"), exist_ok=True)
import bluepc as B
import bluepc_en as EN

ap = B.AudioPlayer(volume=75, muted=False, max_q=10)
ap.set_volume(130); v_hi = ap.vol
ap.set_volume(-5); v_lo = ap.vol
ap.set_volume(65); v_mid = ap.vol
ck("AudioPlayer: kẹp âm lượng 0..100%", (v_hi, v_lo, v_mid) == (100, 0, 65), (v_hi, v_lo, v_mid))
for i in range(20):
    ap.feed(i * 20_000, f"pkt{i}".encode())
ck("AudioPlayer: hàng đợi giới hạn max_q=10, tự bỏ gói cũ nhất",
   len(ap.q) == 10 and ap.q[0][1] == b"pkt10" and ap.q[-1][1] == b"pkt19", (len(ap.q), ap.q[0] if ap.q else None))
ap.set_muted(True)
ck("AudioPlayer: tắt tiếng → xoá sạch hàng đợi & không nạp thêm", len(ap.q) == 0 and ap.muted)
ap.feed(999, b"ignored")
ck("AudioPlayer: đang tắt tiếng → bỏ gói mới", len(ap.q) == 0)
ap.configure({"off": "Máy Android <11 chưa hỗ trợ truyền tiếng"})
ck("AudioPlayer: nhận AUDIO_INFO off → đánh dấu dead + lưu lý do", ap.dead and "<11" in ap.off_reason)
ap.close()

# Kiểm giải mã Opus bằng PyAV trên gói giả do CHÍNH PyAV mã hoá (bắt buộc trên CI nơi có av)
has_av = False
try:
    import av, numpy as np
    has_av = True
except ImportError:
    has_av = False

if has_av:
    enc = av.CodecContext.create("libopus", "w")
    enc.sample_rate = 48000
    enc.layout = "stereo"
    enc.format = "s16"
    enc.bit_rate = 64000
    enc.open()
    fsz = enc.frame_size or 960
    t = np.arange(fsz, dtype=np.float64) / 48000.0
    sig = (np.sin(2.0 * np.pi * 440.0 * t) * 16000.0).astype(np.int16)
    stereo = np.stack([sig, sig], axis=1).reshape(1, -1)
    pkts = []
    for i in range(5):
        fr = av.AudioFrame.from_ndarray(stereo, format="s16", layout="stereo")
        fr.sample_rate = 48000; fr.pts = i * fsz
        for p in enc.encode(fr):
            pkts.append(bytes(p))
    for p in enc.encode(None):
        pkts.append(bytes(p))
    ap2 = B.AudioPlayer(volume=80, muted=False)
    pcm_total = b"".join(ap2.decode_packet(p) for p in pkts if p)
    ap2.close()
    ck(f"PyAV mã hoá → AudioPlayer.decode_packet giải mã Opus ra PCM 48kHz stereo ({len(pkts)} gói → {len(pcm_total)} byte)",
       len(pkts) > 0 and len(pcm_total) >= fsz * 4, (len(pkts), len(pcm_total)))
else:
    if os.environ.get("CI"):
        ck("CI bắt buộc có PyAV (av) để kiểm giải mã Opus", False, "missing av in CI")
    else:
        print("  (bỏ qua vòng giải mã PyAV tại máy cục bộ vì chưa cài gói 'av' — chạy đầy đủ trên CI app-check.yml)")

new_vi = [
    "Âm thanh", "Âm lượng", "Đang bật", "Đang tắt", "Tắt tiếng", "Bật tiếng",
    "🔊 Đã bật âm thanh máy.", "🔇 Đã tắt âm thanh máy.",
    "Máy Android <11 chưa hỗ trợ truyền tiếng", "Máy chủ đang tắt truyền tiếng",
    "Không bật được âm thanh trên máy này", "Chưa có âm thanh",
]
bad_tr = [(s, EN.tr(s)) for s in new_vi if EN.has_vi(EN.tr(s))]
ck(f"bluepc_en.py: đủ bản dịch tiếng Anh cho {len(new_vi)} chuỗi âm thanh mới (has_vi=False)", not bad_tr, bad_tr)
shutil.rmtree(tmpd, ignore_errors=True)

print("3. web blueroblox-site/play.html (kiểm tĩnh + chạy trích hàm trong Node)")
WEB = rd("blueroblox-site", "play.html")
ck("play.html: mã T.AUDIO_CTL=0x1D · T.AUDIO_INFO=0x89 · T.AUDIO=0x8A · HELLO audio:1 khi có HAS_AUD",
   "AUDIO_CTL: 0x1D" in WEB and "AUDIO_INFO: 0x89" in WEB and "AUDIO: 0x8A" in WEB
   and "HAS_AUD) ? { audio: 1 }" in WEB)
ck("play.html: AudioDecoder + AudioContext + GainNode + nút '🔊 Bấm để nghe tiếng' + localStorage + song ngữ",
   "new AudioDecoder(" in WEB and "createGain()" in WEB and "🔊 Bấm để nghe tiếng" in WEB
   and "🔊 Tap to enable sound" in WEB and "cb_aud_on" in WEB and "cb_aud_vol" in WEB)

m = re.search(
    r"/\* ---------- 05/12c · H: ÂM THANH OPUS.*?/\* ---------- HẾT ÂM THANH OPUS \(05/12c · H\) ---------- \*/",
    WEB, re.S,
)
ck("trích được khối hàm âm thanh từ play.html", bool(m))
node = shutil.which("node")
if m and node:
    harness = r'''
const store = {};
const lsGet = k => (k in store ? store[k] : null);
const lsSet = (k, v) => { store[k] = String(v); };
let LANG = "vi";
const L = (vi, en) => LANG === "en" ? en : vi;
const PREVIEW = false;
const P = { kind: "phone", ws: {} };
const T = { AUDIO_CTL: 0x1D, AUDIO_INFO: 0x89, AUDIO: 0x8A };
const sent = [], toasts = [];
const send = (t, p) => sent.push([t, Array.from(p || [])]);
const toast = m => toasts.push(m);
const els = {};
const mkEl = () => ({ hidden: true, textContent: "", value: "", style: {}, attrs: {}, cls: {},
  setAttribute(k, v) { this.attrs[k] = v; }, classList: { toggle(k, v) {} } });
const $ = id => (els[id] = els[id] || mkEl());
const decCalls = [];
class FakeAudioDecoder {
  constructor(cb) { this.cb = cb; this.state = "unconfigured"; this.decodeQueueSize = 0; }
  configure(c) { this.state = "configured"; decCalls.push({ op: "cfg", c }); }
  decode(ch) { decCalls.push({ op: "dec", ch }); }
  close() { this.state = "closed"; }
}
class FakeEncodedAudioChunk { constructor(o) { Object.assign(this, o); } }
let ctxInst = null;
class FakeAudioContext {
  constructor(o) { this.sampleRate = (o && o.sampleRate) || 48000; this.state = "suspended"; this.currentTime = 1.0; ctxInst = this; }
  createGain() { return { gain: { value: 1 }, connect() {} }; }
  resume() { this.state = "running"; return Promise.resolve(); }
}
const window = { AudioDecoder: FakeAudioDecoder, AudioContext: FakeAudioContext, isSecureContext: true };
const AudioDecoder = FakeAudioDecoder, EncodedAudioChunk = FakeEncodedAudioChunk;
''' + m.group(0) + r'''
const s1 = audSchedTime(0, 1.0, 0.02);
const s2 = audSchedTime(1.06, 1.0, 0.02);
const s3 = audSchedTime(1.50, 1.0, 0.02);   // trễ 500ms > 300ms → bỏ gói
const headB64 = Buffer.from("OpusHead\x01\x02\x38\x01\x80\xbb\x00\x00\x00\x00\x00", "binary").toString("base64");
audOnInfo({ codec: "opus", rate: 48000, ch: 2, head: headB64 });
const pillBeforeTap = !$("aud-unmute").hidden;
audResume();
const pillAfterTap = !$("aud-unmute").hidden;
audSetVol(45);
audStepVol(10);   // 05/12d: nút To tiếng chỉnh AUD +10% (→ 55%) + toast "🔊 55%"
const volAfterUp = AUD.vol, toastAfterUp = toasts[toasts.length - 1];
audStepVol(-10);  // về 45%
audToggle();   // tắt tiếng → gửi 0x1D [0]
audStepVol(10);   // đang tắt tiếng → báo "Máy chính luôn im…"
const toastWhenMuted = toasts[toasts.length - 1];
audToggle();   // bật lại → gửi 0x1D [1]
const pkt = new Uint8Array(12);
new DataView(pkt.buffer).setBigUint64(0, 20000n);
pkt.set([0xf8, 1, 2, 3], 8);
audOnPkt(pkt);
audOnInfo({ off: "Máy Android <11 chưa hỗ trợ truyền tiếng" });
console.log(JSON.stringify({
  s1, s2, s3,
  cfgCodec: decCalls[0] && decCalls[0].c.codec,
  cfgDescLen: decCalls[0] && decCalls[0].c.description && decCalls[0].c.description.length,
  pillBeforeTap, pillAfterTap,
  vol: AUD.vol, lsVol: store.cb_aud_vol, gain: AUD.gain && AUD.gain.gain.value,
  volAfterUp, toastAfterUp, toastWhenMuted,
  sent,
  decCount: decCalls.filter(x => x.op === "dec").length,
  off: AUD.off,
}));
'''
    d = tempfile.mkdtemp()
    jf = os.path.join(d, "aud_test.js")
    open(jf, "w", encoding="utf-8").write(harness)
    r = subprocess.run([node, jf], capture_output=True, text=True, encoding="utf-8")
    shutil.rmtree(d, ignore_errors=True)
    res = json.loads(r.stdout) if r.returncode == 0 else {"err": r.stderr}
    ck("Node: audSchedTime lên lịch đúng & bỏ gói khi trễ > 300 ms",
       not res.get("err") and not res["s1"]["drop"] and not res["s2"]["drop"] and res["s3"]["drop"], res)
    ck("Node: audOnInfo cấu hình AudioDecoder opus + description OpusHead (19 byte)",
       res.get("cfgCodec") == "opus" and res.get("cfgDescLen") == 19, res)
    ck("Node: chưa chạm hiện nút 'Bấm để nghe tiếng', chạm xong gọi AudioContext.resume() và ẩn nút",
       res.get("pillBeforeTap") is True and res.get("pillAfterTap") is False, res)
    ck("Node: audSetVol + audToggle lưu localStorage, chỉnh GainNode, gửi AUDIO_CTL 0x1D [0]/[1], nhận gói Opus & xử lý off",
       res.get("vol") == 45 and res.get("lsVol") == "45" and abs((res.get("gain") or 0) - 0.45) < 1e-6
       and res.get("sent") == [[0x1D, [0]], [0x1D, [1]]]
       and res.get("decCount") == 1 and "<11" in (res.get("off") or ""), res)
    ck("Node (05/12d): audStepVol(±10) chỉnh AUD + hiện '🔊 55%' · tắt tiếng → báo 'Máy chính luôn im…'",
       res.get("volAfterUp") == 55 and res.get("toastAfterUp") == "🔊 55%"
       and "Máy chính luôn im" in (res.get("toastWhenMuted") or ""), res)


# 05/12c · duyệt của Claude
ck("Android: nhận lại phiên đậu → phát lại AUDIO_INFO gần nhất cho bộ phát mới · đậu → AUDIO_CTL 0 · nhận lại → AUDIO_CTL theo nút",
   "lastAudioInfo = j;" in SC and "if (s != null && j != null && !closed) s.onAudioInfo(j);" in SC
   and "if (c != null && !pc) c.audioCtl(false);" in CA
   and ("if (!pc) { startAudio(client); client.audioCtl(audioOn); }" in CA      # 06/12a: khối if (!pc) tách dòng để thêm rtc.attach
        or re.search(r"if \(!pc\) \{\s*startAudio\(client\);\s*client\.audioCtl\(audioOn\);", CA)))
ck("PC: bộ trộn tiếng đặt 48 kHz TRƯỚC pygame.init() · giải mã theo tần số / số kênh THẬT của pygame.mixer (app mở 44,1 kHz không làm tiếng chậm / trầm)",
   "pygame.mixer.pre_init(48000, -16, 2, 1024)" in BPC and "fr, sz, chs = pygame.mixer.get_init()" in BPC
   and 'av.AudioResampler(format="s16", layout="stereo" if chs >= 2 else "mono", rate=int(fr))' in BPC)


ck("PC: máy chính im tuyệt đối → bỏ 2 nút phím âm lượng của MÁY, gộp thành 1 nút 🔊 Âm thanh (tiếng ở máy khách) · lăn chuột trên nút = to / nhỏ · 16 nút: màn 720 px nút vẫn cao ≥ 38 px",
   '("recents", "Đa nhiệm"), ("audio", "Âm thanh"),' in BPC and '("volup", "Âm +")' not in BPC
   and 'self._audio_set_vol(self.audio_vol + (5 if e.y > 0 else -5), save=True)' in BPC)

# 05/12d · máy khách không còn gửi volup / voldown xuống máy chính
MA = rd("android-app", "app", "src", "main", "java", "shop", "blueroblox", "app", "MultiActivity.java")
ck("05/12d Web (play.html): bỏ volup / voldown khỏi SY_CMDS, nút To/Nhỏ tiếng & bảng nhiều máy chỉnh AUD ±10% (không gửi xuống máy)",
   'const SY_CMDS = ["back", "home", "recents", "power", "notif"];' in WEB
   and 'case "volup": return audStepVol(10);' in WEB
   and 'case "voldown": return audStepVol(-10);' in WEB
   and 'muCmd("volup")' not in WEB and 'muCmd("voldown")' not in WEB)
ck("05/12d Web (nghiệm thu): màn Nhiều máy — To/Nhỏ tiếng gửi {k:'vol'} vào TỪNG ô (ô chỉnh âm lượng phát của chính nó, chặn ±50)",
   'muSendTargets({ k: "vol", d: 10 })' in WEB and 'muSendTargets({ k: "vol", d: -10 })' in WEB
   and 'else if (d.k === "vol" && !PREVIEW) { const dv = Math.max(-50, Math.min(50, Math.round(Number(d.d) || 0))); if (dv) audStepVol(dv); }' in WEB)
ck("05/12d Android (ControlActivity + MultiActivity): nút Tăng/Giảm âm chỉnh AudioManager.STREAM_MUSIC trên máy khách, KHÔNG gửi cmd('volup'/'voldown')",
   'cmd("volup")' not in CA and 'cmd("voldown")' not in CA
   and 'cmd("volup")' not in MA and 'cmd("voldown")' not in MA
   and "adjustStreamVolume(AudioManager.STREAM_MUSIC" in CA
   and "AudioManager.ADJUST_RAISE" in CA and "AudioManager.ADJUST_LOWER" in CA and "AudioManager.FLAG_SHOW_UI" in CA)
ck("05/12d PC (bluepc.py): không còn volup / voldown trong SY_CMDS hay _tool",
   'SY_CMDS = ("back", "home", "recents")' in BPC
   and '"volup"' not in BPC.split("def _tool", 1)[1].split("\n    def ", 1)[0])

print(f"\n{OK[0]}/{OK[1]} đạt")
sys.exit(0 if OK[0] == OK[1] else 1)

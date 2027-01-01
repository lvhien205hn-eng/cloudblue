# -*- coding: utf-8 -*-
"""02/01 · #166 — Kiểm thử Playwright WebKit cho app CloudBlue iOS (CBiOS/1.0):
   (a) audioSession: "auto" khi mới mở, "playback" sau khi bấm viên nghe tiếng / bật tay, "auto" sau khi tắt
   (b) iOS cũ không có AudioDecoder: tải /opus-decoder.min.js + giải mã 100 gói Opus thật (440 Hz 48 kHz stereo 64k 20ms) → ≥90 khung, biên độ > 0.05, tần số 430–450 Hz
   (c) Ở lại trong app: P.kind = "pc" rồi toList() → không đổi location, view = v-list
   (d) Quét chữ nhìn thấy trong app App Store (đăng nhập, 3 mục, màn máy, menu, hộp Đổi máy, lúc hết hạn): không có gia hạn / nạp / thuê thêm / mua / renew / top up / rent more / buy
   (e) Xoay màn hình: CBN.rot = true + hình ngang → body KHÔNG có class rot; CBN.rot = false → có class rot như cũ
   Chạy: python .github/app-check/test_web_ios_app2.py [thư mục gốc repo]"""
import base64
import functools
import http.server
import json
import os
import re
import shutil
import socketserver
import struct
import subprocess
import sys
import tempfile
import threading
import time

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
SITE_DIR = os.path.join(ROOT, "blueroblox-site")

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(extra)[:360])


def gen_opus_frames(count=105):
    """Tạo tín hiệu sine 440 Hz 48 kHz stereo bằng ffmpeg (libopus 64k, khung 20 ms) và bóc từng gói Opus từ Ogg."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("Không tìm thấy ffmpeg trong PATH")
    tmpd = tempfile.mkdtemp(prefix="cb-opus-")
    ogg_path = os.path.join(tmpd, "sine440.ogg")
    try:
        dur = max(2.4, (count + 10) * 0.02)
        cmd = [
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"sine=frequency=440:sample_rate=48000:duration={dur:.2f}",
            "-ac", "2", "-ar", "48000",
            "-c:a", "libopus", "-b:a", "64k", "-frame_duration", "20",
            "-f", "ogg", ogg_path,
        ]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"ffmpeg lỗi: {r.stderr}")
        data = open(ogg_path, "rb").read()
    finally:
        shutil.rmtree(tmpd, ignore_errors=True)

    # Bóc gói từ container Ogg (RFC 3533)
    packets = []
    cur = bytearray()
    pos = 0
    n = len(data)
    while pos + 27 <= n:
        if data[pos:pos + 4] != b"OggS":
            pos += 1
            continue
        nseg = data[pos + 26]
        if pos + 27 + nseg > n:
            break
        segs = data[pos + 27:pos + 27 + nseg]
        body_pos = pos + 27 + nseg
        for seg_len in segs:
            cur.extend(data[body_pos:body_pos + seg_len])
            body_pos += seg_len
            if seg_len < 255:
                packets.append(bytes(cur))
                cur = bytearray()
        pos = body_pos

    head = b""
    audio = []
    for pkt in packets:
        if pkt.startswith(b"OpusHead"):
            head = pkt
        elif pkt.startswith(b"OpusTags"):
            continue
        elif len(pkt) > 0:
            audio.append(pkt)
    return head, audio[:count]


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def start_server(directory):
    handler = functools.partial(QuietHandler, directory=directory)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    httpd.allow_reuse_address = True
    port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd, port


INIT_SCRIPT = r"""
(() => {
  // 1) Giả lập iPhone dưới iOS 26: xoá AudioDecoder / EncodedAudioChunk
  try { delete window.AudioDecoder; } catch {}
  try { delete window.EncodedAudioChunk; } catch {}
  try { Object.defineProperty(window, "AudioDecoder", { value: undefined, configurable: true, writable: true }); } catch {}
  try { Object.defineProperty(window, "EncodedAudioChunk", { value: undefined, configurable: true, writable: true }); } catch {}

  // 2) Theo dõi navigator.audioSession.type
  window.__audSessionLog = [];
  let _asType = "auto";
  const fakeAS = {
    get type() { return _asType; },
    set type(v) { _asType = String(v); window.__audSessionLog.push(_asType); }
  };
  try {
    Object.defineProperty(navigator, "audioSession", { value: fakeAS, configurable: true });
  } catch {}

  // 3) Chặn âm thanh thật & ghi lại PCM đi qua AudioBuffer.copyToChannel
  window.__pcmOut = { calls: 0, frames: [], rate: 48000 };
  const OrigAC = window.AudioContext || window.webkitAudioContext;
  class SpyAudioContext {
    constructor(opts) {
      this.sampleRate = (opts && opts.sampleRate) || 48000;
      this.state = "suspended";
      this._t0 = performance.now();
      this.destination = {};
      this.onstatechange = null;
    }
    get currentTime() { return (performance.now() - this._t0) / 1000; }
    createGain() { return { gain: { value: 1 }, connect() {} }; }
    resume() {
      this.state = "running";
      if (typeof this.onstatechange === "function") this.onstatechange();
      return Promise.resolve();
    }
    createBuffer(ch, nf, sr) {
      const chans = [];
      for (let i = 0; i < ch; i++) chans.push(new Float32Array(nf));
      return {
        numberOfChannels: ch, length: nf, sampleRate: sr,
        getChannelData(i) { return chans[i]; },
        copyToChannel(arr, i) {
          chans[i].set(arr.subarray(0, nf));
          if (i === 0) {
            window.__pcmOut.calls++;
            window.__pcmOut.rate = sr;
            window.__pcmOut.frames.push(Array.from(chans[0]));
          }
        }
      };
    }
    createBufferSource() {
      return { buffer: null, connect() {}, start() {} };
    }
  }
  window.AudioContext = SpyAudioContext;
  window.webkitAudioContext = SpyAudioContext;

  // 4) Cầu nối WKWebView giả lập (CBiOS/1.0)
  window.__bridgeLog = [];
  window.webkit = {
    messageHandlers: {
      cb: {
        postMessage(msg) {
          window.__bridgeLog.push(msg);
          if (msg && msg.a === "hello") {
            return Promise.resolve({
              v: 1, app: "1.0", build: "1", ios: "16.6", model: "iPhone14,5",
              pad: false, bio: "face", lock: false, notif: "off", hz: 60, rot: true
            });
          }
          if (msg && msg.a === "clip.get") return Promise.resolve({ s: "" });
          return Promise.resolve(true);
        }
      }
    }
  };

  // 5) Giả lập Supabase để play-app.js dựng đủ 3 mục (Trang chủ / Máy của tôi / Tài khoản)
  const fakePhone1 = {
    id: "11111111-1111-4111-8111-111111111111",
    name: "Cloud Phone 1",
    android: "12",
    ram: 4,
    cpu: 4,
    fps: 30,
    status: "active",
    expires_at: new Date(Date.now() + 2 * 3600 * 1000).toISOString(),
    locked: false,
    real_device: null,
    is_free: false,
    trial_hours: 0
  };
  const fakePhone2 = {
    id: "22222222-2222-4222-8222-222222222222",
    name: "Cloud Phone Exp",
    android: "12",
    ram: 4,
    cpu: 4,
    fps: 30,
    status: "expired",
    expires_at: new Date(Date.now() - 3600 * 1000).toISOString(),
    locked: false,
    real_device: null,
    is_free: false,
    trial_hours: 0
  };
  function mkQuery(table) {
    const q = {
      select() { return q; },
      eq() { return q; },
      in() { return q; },
      not() { return q; },
      gte() { return q; },
      order() { return q; },
      limit() { return q; },
      maybeSingle() {
        if (table === "profiles") return Promise.resolve({ data: { balance: 150000, username: "demo", email: "demo@example.com", role: "user", ctv_status: null, ctv_discount: 0, locked: false }, error: null });
        if (table === "settings") return Promise.resolve({ data: { data: { notice_on: false, play_share: true } }, error: null });
        if (table === "cloudphone_pricing") return Promise.resolve({ data: { id: 1, android_versions: "12,9" }, error: null });
        return Promise.resolve({ data: null, error: null });
      },
      then(res, rej) {
        let data = [];
        if (table === "cloud_phones") data = [fakePhone1, fakePhone2];
        return Promise.resolve({ data, error: null }).then(res, rej);
      }
    };
    return q;
  }
  window.supabase = {
    createClient() {
      return {
        auth: {
          getSession() {
            return Promise.resolve({ data: { session: { access_token: "tok", user: { id: "u-1", email: "demo@example.com" } } } });
          },
          onAuthStateChange() { return { data: { subscription: { unsubscribe() {} } } }; },
          signOut() { return Promise.resolve({ error: null }); }
        },
        from(t) { return mkQuery(t); },
        rpc(name) {
          if (name === "pc_my") return Promise.resolve({ data: { list: [], meta: {} }, error: null });
          if (name === "vm_my") return Promise.resolve({ data: { list: [], meta: {} }, error: null });
          if (name === "my_session_ok") return Promise.resolve({ data: true, error: null });
          if (name === "my_sessions") return Promise.resolve({ data: [], error: null });
          return Promise.resolve({ data: null, error: null });
        }
      };
    }
  };
})();
"""

FORBIDDEN_RE = re.compile(r"(gia\s*hạn|\bnạp\b|thuê\s*thêm|\bmua\b|\brenew\b|\btop[\s-]*up\b|\brent\s*more\b|\bbuy\b)", re.I)


def visible_text(page):
    return page.evaluate(r"""() => {
      function vis(el) {
        if (!el || el.nodeType !== 1) return false;
        let cur = el;
        while (cur && cur.nodeType === 1) {
          if (cur.hidden) return false;
          const cs = getComputedStyle(cur);
          if (cs.display === "none" || cs.visibility === "hidden" || cs.opacity === "0") return false;
          cur = cur.parentElement;
        }
        const r = el.getBoundingClientRect();
        return r.width > 0 || r.height > 0;
      }
      const out = [];
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      let n;
      while ((n = w.nextNode())) {
        const t = (n.nodeValue || "").trim();
        if (!t) continue;
        const p = n.parentElement;
        if (!p) continue;
        const tag = p.tagName;
        if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT") continue;
        if (vis(p)) out.push(t);
      }
      return out.join(" \n ");
    }""")


def main():
    t0 = time.time()
    from playwright.sync_api import sync_playwright

    head, opus_pkts = gen_opus_frames(105)
    ck(f"ffmpeg tạo {len(opus_pkts)} gói Opus thật (OpusHead {len(head)} byte)", len(opus_pkts) >= 100 and len(head) >= 19)

    httpd, port = start_server(SITE_DIR)
    base_url = f"http://localhost:{port}"
    try:
        with sync_playwright() as pw:
            dev = dict(pw.devices["iPhone 13"])
            dev["user_agent"] = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 CBiOS/1.0"
            dev["locale"] = "vi-VN"

            browser = pw.webkit.launch()
            ctx = browser.new_context(**dev)
            ctx.add_init_script(INIT_SCRIPT)
            page = ctx.new_page()

            # Chặn mọi request ra ngoài internet, chỉ cho localhost
            def route_handler(route):
                url = route.request.url
                if url.startswith(base_url) or url.startswith("http://127.0.0.1:"):
                    route.continue_()
                else:
                    route.fulfill(status=200, content_type="application/javascript", body="")

            page.route("**/*", route_handler)
            page.goto(base_url + "/play.html", wait_until="load")
            page.wait_for_function("() => !!window.CBApp && !!window.CBN && document.body.dataset.view === 'v-list'", timeout=10000)

            # Kiểm cờ môi trường app iOS cũ
            env = page.evaluate("""() => ({
              IOSAPP: typeof IOSAPP !== "undefined" ? IOSAPP : null,
              CBA_STORE: typeof CBA_STORE !== "undefined" ? CBA_STORE : null,
              AUD_NATIVE: typeof AUD_NATIVE !== "undefined" ? AUD_NATIVE : null,
              AUD_SOFT: typeof AUD_SOFT !== "undefined" ? AUD_SOFT : null,
              HAS_AUD: typeof HAS_AUD !== "undefined" ? HAS_AUD : null,
              PHONE: typeof PHONE !== "undefined" ? PHONE : null,
              storeCls: document.documentElement.classList.contains("cba-store")
            })""")
            ck("Môi trường WebKit CBiOS/1.0 không AudioDecoder: IOSAPP=true, CBA_STORE=true, AUD_NATIVE=false, AUD_SOFT=true, HAS_AUD=true",
               env["IOSAPP"] is True and env["CBA_STORE"] is True and env["AUD_NATIVE"] is False
               and env["AUD_SOFT"] is True and env["HAS_AUD"] is True and env["storeCls"] is True, env)

            # ==================== (a) audioSession ====================
            print("\n(a) Kiểm audioSession (không tắt nhạc nền của khách)")
            page.evaluate("""() => {
              P.id = "11111111-1111-4111-8111-111111111111";
              P.name = "Cloud Phone 1";
              P.kind = "";
              P.vw = 540; P.vh = 960;
              P.stopped = false;
              view("v-play");
            }""")
            head_b64 = base64.b64encode(head).decode("ascii")
            a_open = page.evaluate("""(headB64) => {
              audOnInfo({ codec: "opus", rate: 48000, ch: 2, head: headB64 });
              // Chạm vào màn hình gọi audResume() (như listener pointerdown) — KHÔNG được đổi sang playback
              audResume();
              return {
                type: navigator.audioSession.type,
                loud: AUD.loud,
                active: AUD.active,
                on: AUD.on
              };
            }""", head_b64)
            ck('(a1) Mới mở & chạm trang: audioSession là "auto" và AUD.loud=false',
               a_open["type"] == "auto" and a_open["loud"] is False and a_open["active"] is True, a_open)

            # Bấm viên "🔊 Bấm để nghe tiếng" (#aud-unmute)
            a_pill = page.evaluate("""() => {
              const pill = $("aud-unmute");
              pill.hidden = false;
              pill.click();
              return { type: navigator.audioSession.type, loud: AUD.loud, ls: lsGet("cb_aud_loud") };
            }""")
            ck('(a2) Bấm viên #aud-unmute: audioSession là "playback", AUD.loud=true, lưu cb_aud_loud="1"',
               a_pill["type"] == "playback" and a_pill["loud"] is True and a_pill["ls"] == "1", a_pill)

            # Tắt tiếng bằng tay → "auto", rồi bật lại bằng tay → "playback"
            a_tog = page.evaluate("""() => {
              audToggle();
              const offState = { type: navigator.audioSession.type, on: AUD.on, loud: AUD.loud, ls: lsGet("cb_aud_loud") };
              audToggle();
              const onState = { type: navigator.audioSession.type, on: AUD.on, loud: AUD.loud, ls: lsGet("cb_aud_loud") };
              audToggle();
              const offAgain = { type: navigator.audioSession.type, on: AUD.on, loud: AUD.loud };
              audToggle(); // bật lại để chạy phần (b)
              return { offState, onState, offAgain };
            }""")
            ck('(a3) Tắt bằng tay → "auto", bật lại bằng tay → "playback", tắt lần nữa → "auto"',
               a_tog["offState"]["type"] == "auto" and a_tog["offState"]["loud"] is False and a_tog["offState"]["ls"] == "0"
               and a_tog["onState"]["type"] == "playback" and a_tog["onState"]["loud"] is True and a_tog["onState"]["ls"] == "1"
               and a_tog["offAgain"]["type"] == "auto", a_tog)

            # ==================== (b) OpusSoft WASM decode 100 gói thật ====================
            print("\n(b) Kiểm OpusSoft (WASM) giải mã 100 gói Opus thật 440 Hz")
            page.wait_for_function("() => !!(AUD.dec && AUD.dec._ready)", timeout=15000)

            pkts_b64 = [base64.b64encode(p).decode("ascii") for p in opus_pkts[:100]]
            pcm_res = page.evaluate("""(pktsB64) => {
              window.__pcmOut.calls = 0;
              window.__pcmOut.frames = [];
              AUD.nextT = 0;
              for (let i = 0; i < pktsB64.length; i++) {
                const bin = atob(pktsB64[i]);
                const pkt = new Uint8Array(8 + bin.length);
                new DataView(pkt.buffer).setBigUint64(0, BigInt(i * 20000));
                for (let j = 0; j < bin.length; j++) pkt[8 + j] = bin.charCodeAt(j);
                // Giữ cho audSchedTime không bỏ gói vì tốc độ nạp nhanh hơn thời gian thực
                if (AUD.ctx) AUD.nextT = AUD.ctx.currentTime + 0.02;
                audOnPkt(pkt);
              }
              const frames = window.__pcmOut.frames;
              const rate = window.__pcmOut.rate || 48000;
              // Bỏ 5 khung đầu (pre-skip / khởi động Opus) để đo phần sóng sin ổn định
              const steady = [];
              for (let k = Math.min(5, frames.length); k < frames.length; k++) {
                const f = frames[k];
                for (let j = 0; j < f.length; j++) steady.push(f[j]);
              }
              let peak = 0, zc = 0;
              for (let i = 0; i < steady.length; i++) {
                const a = Math.abs(steady[i]);
                if (a > peak) peak = a;
                if (i > 0 && steady[i - 1] <= 0 && steady[i] > 0) zc++;
              }
              const dur = steady.length / rate;
              const freq = dur > 0 ? zc / dur : 0;
              return {
                calls: window.__pcmOut.calls,
                sampleCount: steady.length,
                peak,
                freq,
                dead: AUD.dead,
                scriptCount: document.querySelectorAll('script[src*="opus-decoder.min.js"]').length
              };
            }""", pkts_b64)
            ck(
                f'(b) OpusSoft giải mã: {pcm_res["calls"]} khung (>=90), đỉnh={pcm_res["peak"]:.3f} (>0.05), tần số={pcm_res["freq"]:.1f} Hz (430–450), tải script 1 lần',
                pcm_res["calls"] >= 90 and pcm_res["peak"] > 0.05 and 430.0 <= pcm_res["freq"] <= 450.0
                and not pcm_res["dead"] and pcm_res["scriptCount"] == 1,
                pcm_res,
            )

            # ==================== (c) Ở lại trong app khi P.kind = "pc" + toList() ====================
            print('\n(c) Kiểm P.kind = "pc" rồi toList() → không đổi location, view = v-list')
            c_res = page.evaluate("""() => {
              const before = location.href;
              P.kind = "pc";
              P.id = "33333333-3333-4333-8333-333333333333";
              view("v-play");
              toList();
              return {
                before,
                after: location.href,
                view: document.body.dataset.view
              };
            }""")
            ck('(c) toList() với P.kind="pc" không đổi location và về view="v-list"',
               c_res["before"] == c_res["after"] and c_res["view"] == "v-list", c_res)

            # ==================== (e) Xoay màn hình CBN.rot ====================
            print("\n(e) Kiểm xoay màn hình với CBN.rot = true / false")
            e_res = page.evaluate("""() => {
              PHONE = true; LAND = true;
              P.id = "11111111-1111-4111-8111-111111111111";
              P.kind = "";
              P.vw = 1280; P.vh = 720; // hình máy ngang
              view("v-play");

              CBN.rot = false;
              fitApp();
              const hasRotWhenFalse = document.body.classList.contains("rot");

              CBN.rot = true;
              fitApp();
              const hasRotWhenTrue = document.body.classList.contains("rot");
              const tfWhenTrue = document.body.style.transform;

              CBN.rot = false;
              fitApp();
              const hasRotBack = document.body.classList.contains("rot");
              CBN.rot = true;
              fitApp();
              return { hasRotWhenFalse, hasRotWhenTrue, tfWhenTrue, hasRotBack };
            }""")
            ck('(e) CBN.rot=false + hình ngang → body có class "rot"; CBN.rot=true → gỡ sạch class "rot" và transform',
               e_res["hasRotWhenFalse"] is True and e_res["hasRotWhenTrue"] is False
               and e_res["tfWhenTrue"] == "" and e_res["hasRotBack"] is True, e_res)

            # ==================== (d) Quét chữ nhìn thấy trong app App Store ====================
            print("\n(d) Quét chữ nhìn thấy trong app App Store (VI + EN)")
            bad_hits = []

            def scan(label):
                txt = visible_text(page)
                ms = [m.group(0) for m in FORBIDDEN_RE.finditer(txt)]
                if ms:
                    bad_hits.append((label, ms[:6]))

            for lang in ("vi", "en"):
                page.evaluate("""(lg) => {
                  LANG = lg;
                  lsSet("br_lang", lg);
                  if (typeof langPaint === "function") langPaint();
                  if (lg === "en" && typeof i18xScan === "function") i18xScan(document.body);
                  if (lg === "vi" && typeof i18xRestore === "function") i18xRestore();
                }""", lang)
                page.wait_for_timeout(120)

                # 1. Đăng nhập
                page.evaluate('() => view("v-login")')
                scan(f"{lang}:v-login")

                # 2. 3 mục (Trang chủ, Máy của tôi, Tài khoản)
                for tab in ("home", "mine", "account"):
                    page.evaluate(f'() => CBApp.open("{tab}")')
                    page.wait_for_timeout(120)
                    scan(f"{lang}:tab-{tab}")

                # 3. Màn điều khiển máy + dải trên (hết hạn) + toast sắp hết hạn
                page.evaluate("""() => {
                  P.id = "22222222-2222-4222-8222-222222222222";
                  P.name = "Cloud Phone Exp";
                  P.kind = "";
                  P.vw = 540; P.vh = 960;
                  lsSet("cb_tbar", "1");
                  BLEED.mode = "off";
                  view("v-play");
                  topPaint();
                  expRemind(new Date(Date.now() + 3600000).toISOString(), 3600000);
                }""")
                page.wait_for_timeout(80)
                scan(f"{lang}:v-play+expired-tbar+toast")

                # 4. Lớp phủ hết hạn (statusMsg("expired"))
                page.evaluate('() => overlay("err", statusMsg("expired"), [["Thử lại", retryNow], ["Về danh sách", toList]])')
                scan(f"{lang}:expired-overlay")
                page.evaluate('() => overlay(null)')

                # 5. Menu Công cụ (gồm drw-info hết hạn + nút menu)
                page.evaluate('() => { $("menu").hidden = false; topPaint(); }')
                page.wait_for_timeout(80)
                scan(f"{lang}:menu")
                page.evaluate('() => { $("menu").hidden = true; }')

                # 6. Hộp Đổi máy (1 máy đang chạy)
                page.evaluate('() => TL.swphone()')
                page.wait_for_timeout(100)
                scan(f"{lang}:swphone")
                page.evaluate('() => { $("tooldlg").hidden = true; }')

                # 7. Hộp Thông tin máy (minfoOpen)
                page.evaluate('() => minfoOpen()')
                page.wait_for_timeout(80)
                scan(f"{lang}:minfo")
                page.evaluate('() => { $("tooldlg").hidden = true; }')

            ck("(d) Không có chữ cấm (gia hạn / nạp / thuê thêm / mua / renew / top up / rent more / buy) ở mọi màn hình VI & EN",
               len(bad_hits) == 0, bad_hits)

            # ==================== (f) Đăng nhập không tự focus trong app iOS + dải an toàn mép trên ====================
            print("\n(f) Kiểm showLogin không tự focus trong app iOS & dải vùng an toàn mép trên (cb-iosapp)")
            page.evaluate("""() => {
              if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
              showLogin();
            }""")
            page.wait_for_timeout(400)
            f_app_login = page.evaluate("""() => ({
              view: document.body.dataset.view,
              activeId: document.activeElement ? document.activeElement.id : "",
              hasIosAppCls: document.documentElement.classList.contains("cb-iosapp")
            })""")
            ck('(f1) UA app (CBiOS/): vào màn đăng nhập sau 400 ms document.activeElement KHÔNG phải #le',
               f_app_login["view"] == "v-login" and f_app_login["activeId"] != "le" and f_app_login["hasIosAppCls"] is True,
               f_app_login)

            f_strip = page.evaluate("""() => {
              const read = () => {
                const cs = getComputedStyle(document.body, "::before");
                return { content: cs.content, position: cs.position, height: cs.height, pointerEvents: cs.pointerEvents, zIndex: cs.zIndex, bg: cs.backgroundColor };
              };
              const zero = read();
              document.documentElement.style.setProperty("--ios-top", "47px");
              const onLogin = read();
              document.documentElement.setAttribute("data-theme", "dark");
              const onDark = read();
              document.documentElement.setAttribute("data-theme", "light");
              view("v-list");
              const onList = read();
              view("v-play");
              const onPlay = read();
              view("v-multi");
              const onMulti = read();
              view("v-login");
              return { zero, onLogin, onDark, onList, onPlay, onMulti };
            }""")
            ck('(f2) UA app: dải trên cao = --sat (0px → 47px), position:fixed, pointer-events:none, đổi màu sáng/tối, ẩn ở v-play & v-multi',
               f_strip["zero"]["height"] == "0px"
               and f_strip["onLogin"]["content"] != "none"
               and f_strip["onLogin"]["position"] == "fixed"
               and f_strip["onLogin"]["height"] == "47px"
               and f_strip["onLogin"]["pointerEvents"] == "none"
               and f_strip["onLogin"]["bg"] != f_strip["onDark"]["bg"]
               and f_strip["onList"]["height"] == "47px"
               and f_strip["onPlay"]["content"] == "none"
               and f_strip["onMulti"]["content"] == "none",
               f_strip)

            # Bấm nút đổi ngôn ngữ phía dưới dải vẫn ăn
            lang_before = page.evaluate("() => LANG")
            page.locator("#v-login .langb").click()
            page.wait_for_timeout(100)
            lang_after = page.evaluate("() => LANG")
            ck('(f3) UA app: bấm nút đổi ngôn ngữ (#v-login .langb) khi dải trên cao 47px vẫn ăn',
               lang_after != lang_before, {"before": lang_before, "after": lang_after})
            page.evaluate('() => document.documentElement.style.setProperty("--ios-top", "0px")')

            # Kiểm tra với UA Safari iPhone thường (không có CBiOS/)
            dev_web = dict(pw.devices["iPhone 13"])
            dev_web["locale"] = "vi-VN"
            ctx_web = browser.new_context(**dev_web)
            page_web = ctx_web.new_page()
            page_web.route("**/*", route_handler)
            page_web.goto(base_url + "/play.html", wait_until="load")
            page_web.wait_for_function("() => typeof showLogin === 'function'", timeout=10000)
            page_web.evaluate("""() => {
              if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
              showLogin();
            }""")
            page_web.wait_for_timeout(400)
            f_web = page_web.evaluate("""() => {
              document.documentElement.style.setProperty("--ios-top", "47px");
              const cs = getComputedStyle(document.body, "::before");
              return {
                IOSAPP: typeof IOSAPP !== "undefined" ? IOSAPP : null,
                hasIosAppCls: document.documentElement.classList.contains("cb-iosapp"),
                view: document.body.dataset.view,
                activeId: document.activeElement ? document.activeElement.id : "",
                beforeContent: cs.content
              };
            }""")
            ck('(f4) UA Safari iPhone thường: sau 400 ms document.activeElement VẪN là #le và không có dải trên',
               f_web["IOSAPP"] is False and f_web["hasIosAppCls"] is False
               and f_web["view"] == "v-login" and f_web["activeId"] == "le"
               and f_web["beforeContent"] == "none",
               f_web)
            ctx_web.close()

            browser.close()
    finally:
        httpd.shutdown()

    dt = time.time() - t0
    print(f"\n{PASS} đạt · {FAIL} lỗi ({dt:.1f}s)")
    sys.exit(0 if FAIL == 0 else 1)


if __name__ == "__main__":
    main()

# BlueRoblox Stream v2 (BRS2) — giao thức phát hình cho app PC + app Android

The web no longer streams. Customers control their phone only from the native apps (Windows PC app and Android app).
Every Windows server ("node") runs `bluestream.py`. The streamer captures the emulator window on the host with
Windows Graphics Capture, encodes it with NVENC (or x264 as a fallback), and sends one H.264 frame per message.
Input goes back to Android through scrcpy-server 2.4 running in control-only mode.

All integers are **big-endian**. Text is **UTF-8**. JSON is UTF-8 JSON without BOM.

---------------------------------------------------------------------------------------------------

## 1. Discovery (which server, how to connect)

The app logs in with Supabase (unchanged: `POST {SB}/auth/v1/token?grant_type=password`, publishable key).

Then it calls the RPC (user token):

```
POST {SB}/rest/v1/rpc/cloudphone_endpoint      body: {"p_id": "<phone uuid>"}
```

Response:

```json
{
  "node": "win1",
  "online": true,
  "status": "active",
  "name": "Máy 8GB",
  "android": "9",
  "engine": "ld",
  "stream": {
    "direct": [ {"host": "192.168.1.6", "port": 8189, "lan": true},
                {"host": "1.54.69.205", "port": 8189} ],
    "cert":   "5f1c…e2",                                  // sha256 of the server TLS cert (DER), hex lowercase
    "ws":     "wss://stream.cloudblue.vn/v2/stream",      // may be null/missing
    "api":    "https://phone.cloudblue.vn"                // cpapi base for actions (reboot, upload…)
  }
}
```

Errors (PostgREST error message): `NOT_LOGGED_IN`, `NOT_FOUND`, `NOT_ALLOWED`.
If `online` is false or `stream.direct` is empty and `stream.ws` is empty, show "Máy chủ đang bảo trì / offline".

## 2. Transports (try in this order)

1. Every `direct` entry with `"lan": true`. TCP connect timeout **400 ms**.
2. Every other `direct` entry. TCP connect timeout **2000 ms**.
3. `ws` (WebSocket over Cloudflare). Connect timeout 8 s.

Remember which path worked last time per node and try it first next time (but keep the list order otherwise).

### 2a. Direct = TLS over TCP

* Plain TCP to `host:port`, then a TLS client handshake. Do **not** verify the CA chain or hostname.
  Instead compute SHA-256 over the **leaf certificate DER bytes** and compare it (case-insensitive hex)
  with `stream.cert`. If it differs, close and try the next path. If `cert` is empty, skip direct paths.
* After the handshake every message is framed as:

```
[length u32][type u8][payload …]      length = 1 + payload length   (max 8 MiB)
```

* Set TCP_NODELAY on the socket.

### 2b. WebSocket

* Standard RFC 6455 client to the `ws` URL (wss). Each **binary** message is `[type u8][payload …]`.
  Ignore text messages. No extra length prefix (the WebSocket frame gives the length).

## 3. Messages

### Client → server

| type | name | payload |
|---|---|---|
| `0x01` | HELLO | JSON, must be the **first** message (within 10 s): `{"v":2,"token":"<supabase access token>","phone":"<uuid>","client":"pc"\|"android"\|"web","ver":"1.0.0","q":"auto"\|"eco"\|"bal"\|"hd","fps":60,"maxh":1280,"audio":1}` — `fps`, `maxh`, `audio` optional (`"audio":1` = client can play Opus audio; omitted by old clients → server sends no audio) |
| `0x10` | TOUCH | `action u8` (0 down · 1 up · 2 move · 3 cancel) · `pointer u8` (0–9) · `x u16` · `y u16` |
| `0x11` | KEY | `action u8` (0 down · 1 up) · `keycode u32` (Android KeyEvent code) · `meta u32` (Android meta state) |
| `0x12` | TEXT | UTF-8 text to type (server splits long text) |
| `0x13` | SCROLL | `x u16` · `y u16` · `h i16` · `v i16` — 120 = one wheel notch; v > 0 = wheel away from user (scroll up) |
| `0x14` | CMD | JSON `{"cmd": "back"\|"home"\|"recents"\|"power"\|"volup"\|"voldown"\|"rotate"\|"notif"\|"menu"}` |
| `0x15` | PING | `client_ms u64` |
| `0x16` | QUALITY | JSON `{"q":"eco"\|"bal"\|"hd"\|"auto", "fps": 60, "kbps": 4000}` — fps/kbps optional |
| `0x17` | KEYFRAME | empty — ask for a new keyframe (decoder error) |
| `0x18` | CLIP_SET | `paste u8` (1 = paste right away) · UTF-8 text → sets the phone clipboard |
| `0x19` | BYE | empty — client is closing on purpose |
| `0x1A` | ACK | `pts_us u64` = the `pts_us` of the newest VIDEO message received so far. Send it every ~100 ms while video flows (and right after each keyframe). The server uses it to measure how far behind the client is and drops frames instead of building up delay. |
| `0x1D` | AUDIO_CTL | (phone sessions, 05/12c) `on u8` — `1` = send Opus audio packets, `0` = client muted (server stops SENDING `AUDIO` packets but keeps capturing audio on Android so the phone speaker stays silent). (`0x1C` stays `C_MACRO` of PC relay sessions.) |

* `x`,`y` are normalized over the **decoded video frame**: 0 = left/top, 65535 = right/bottom.
  The client letterboxes the video and must drop touches outside the picture.
* Multi-touch: send each pointer separately (down → moves → up) with its own `pointer` id.
  On ACTION_CANCEL send `3` for every pointer that is down.
* Moves: send at most one MOVE per pointer per ~8 ms (coalesce).

### Server → client

| type | name | payload |
|---|---|---|
| `0x81` | WELCOME | JSON `{"ok":true,"w":540,"h":960,"fps":60,"kbps":4000,"codec":"h264","enc":"nvenc"\|"x264","name":"…","android":"9","q":"bal"}` |
| `0x82` | VIDEO | `flags u8` (bit0 = keyframe, bit1 = contains SPS/PPS) · `pts_us u64` (server monotonic clock when the frame was encoded — opaque for the client, just echo it in ACK) · H.264 **Annex-B access unit** (start codes `00 00 00 01`) |
| `0x83` | SIZE | JSON `{"w":960,"h":540}` — the video size changed (rotation). A keyframe with SPS/PPS follows. Reconfigure the decoder. |
| `0x84` | CLIPBOARD | UTF-8 text the phone copied → put it on the PC/phone clipboard |
| `0x85` | PONG | `client_ms u64` (echo of PING) |
| `0x86` | ERROR | JSON `{"code":"AUTH"\|"NOT_YOURS"\|"OFFLINE"\|"LOCKED"\|"MAINT"\|"KICKED"\|"BUSY"\|"BAD"\|"INTERNAL","msg":"Vietnamese text for the user"}` — then the server closes |
| `0x87` | STATS | JSON `{"fps":59.8,"kbps":2100,"drop":0,"enc":"nvenc","q":"bal"}` every 2 s (admin sessions add `"au"` = audio packets/s when audio is active) |
| `0x89` | AUDIO_INFO | (05/12c) JSON `{"codec":"opus","rate":48000,"ch":2,"head":"<base64 OpusHead>"}` when audio starts, or `{"off":"<Vietnamese reason>"}` when audio is unavailable (e.g. Android < 11, server disabled `STREAM_AUDIO=0`, or capture failed). |
| `0x8A` | AUDIO | (05/12c) `pts_us u64` · 1 raw Opus packet. Only sent when HELLO had `"audio":1` and client has not muted via `AUDIO_CTL 0`. |

### Rules

* The first VIDEO after WELCOME and after every SIZE is a keyframe that starts with SPS + PPS.
* Each VIDEO message is **exactly one frame**. Decode it immediately and present it immediately
  (no jitter buffer, no timestamp pacing). H.264 profile: constrained baseline or main, **no B-frames**.
* One viewer per phone: a new HELLO for the same phone kicks the old session (`ERROR KICKED`).
  A client that receives `KICKED` must **not** auto-reconnect; show "Máy đang được mở ở nơi khác".
* Keepalive: client sends PING every 2 s. The server closes a session after 15 s without any client message.
  The client treats 6 s without any server message as a dead link and reconnects (backoff 0.5 s, 1 s, 2 s, 4 s, max 5 s).
  On `AUTH`, refresh the Supabase token once and reconnect; if it fails again, go back to login.
* After a reconnect the client must clear its decoder state and wait for the next keyframe.
* **Audio (05/12c)**: only enabled for non-preview phone sessions when HELLO includes `"audio":1`, the phone runs Android ≥ 11, and `STREAM_AUDIO != 0`. Audio uses a small separate queue (≤ 25 packets ≈ 0.5 s, dropping oldest when full) and is dropped before video on network congestion so audio never delays or breaks video. Decode errors on the client must disable audio for that session without affecting video.

### Android key codes used

BACK 4 · HOME 3 · APP_SWITCH 187 · MENU 82 · POWER 26 · VOLUME_UP 24 · VOLUME_DOWN 25 · DEL 67 · FORWARD_DEL 112 ·
ENTER 66 · TAB 61 · ESCAPE 111 · SPACE 62 · DPAD_UP 19 · DPAD_DOWN 20 · DPAD_LEFT 21 · DPAD_RIGHT 22 ·
MOVE_HOME 122 · MOVE_END 123 · PAGE_UP 92 · PAGE_DOWN 93 · A–Z 29–54 · 0–9 7–16.
Meta: SHIFT_ON 0x1 · ALT_ON 0x2 · CTRL_ON 0x1000 · META_ON 0x10000.

## 4. Actions that do not need the video link

Unchanged cpapi endpoints, called with `Authorization: Bearer <access token>` on `stream.api` (fallback `https://phone.cloudblue.vn`):

* `GET  {api}/cpapi/<phone id>/info` → status / online / booting
* `POST {api}/cpapi/<phone id>/reboot`
* `POST {api}/cpapi/<phone id>/upload?name=<file>` (APK/file, raw body, 8 MiB chunks with `&off=` like before)

## 5. Quality presets (server side)

| q | long side | fps | bitrate |
|---|---|---|---|
| eco | 960 | 30 | 1.5 Mbps |
| bal | 1280 | 60 | 3 Mbps |
| hd | 1600 | 60 | 6 Mbps |
| auto | same as bal (default) | | |

The server never upscales: the long side is min(window size, preset). `fps` is also capped by the FPS the customer bought.

**Bitrate adapts automatically in every mode** (the preset/requested value is only the ceiling):
the server measures what the client really received from the ACKs. On congestion it drops to
goodput × 0.8 (at least 250 kbps, at most 0.7 × current); after 10 s without congestion it steps back up × 1.3
until the ceiling. Below 1.4 Mbps the frame rate is capped at 30 fps, below 0.7 Mbps at 20 fps.
Every change restarts the encoder, so the client gets a fresh keyframe with SPS/PPS (same size → no SIZE message).

---------------------------------------------------------------------------------------------------

## 6. Real PC machines (VPS GPU) — relay mode (pcrelay 21/11a · SQL v43 · agent 21.11d+)

A rented Windows PC sits behind the shop's router, so nobody can connect to it. The helper `pcremote.py` on the PC
connects **out** to the stream port of one cloud-phone server and waits there. The viewer (web `play.html?pc=…`,
Android app, PC app) connects to the same server exactly like for a phone; the server (`pcrelay.py` inside
`bluestream.py`) pairs both links and only forwards packets (it never decodes video or reads keys).

### 6a. Discovery

```
POST {SB}/rest/v1/rpc/pc_endpoint      body: {"p_id": "<pc uuid>"}          (user token)
```

Same shape as `cloudphone_endpoint` plus `"kind": "pc"`, `"engine": "pc"`, `"android": "pc"`, `"os": "22h2"|"1511"`,
`"code"` (machine number) and `"until"` (rental end, unix seconds or null). `online` = the PC is connected to a live relay;
`stream` describes that relay node. Errors: `NOT_LOGGED_IN`, `NOT_FOUND`, `NOT_ALLOWED` (only the assigned customer
— `pc_machines.user_id` — or an admin). Function missing (`PGRST202`) = the shop has not run SQL v43 yet.
Offline: show "Máy PC đang tắt / chưa nối máy chủ" and retry every 10 s.

### 6b. Session

* HELLO is the same as section 3 but with `"pc": "<pc uuid>"` **instead of** `"phone"`.
* WELCOME adds `"kind": "pc"`; `w`/`h` = the PC screen scaled (long side ≤ 1920, `eco` 1280, or `maxh`). Errors: `AUTH` · `NOT_YOURS` ·
  `LOCKED` (rental expired, or remote control turned off for this PC / for all PCs) · `OFFLINE` (PC not connected,
  or nobody logged in / screen locked) · `MAINT` (site maintenance) · `KICKED` (opened somewhere else — one viewer
  per PC, like phones) · `BUSY` / `BAD`. Admins are never blocked by `LOCKED`.
* Video, PING/PONG, ACK, QUALITY, KEYFRAME, CLIP_SET, CLIPBOARD, STATS: unchanged.
* When an admin who is **not** the machine's customer opens it, the PC shows a message box so the customer knows.
* The PC only captures the screen while a viewer is connected (the relay sends start / stop to the PC).

### 6c. Input (client → server)

| type | name | payload |
|---|---|---|
| `0x1B` | MOUSE | `action u8` (0 move · 1 down · 2 up) · `button u8` (0 left · 1 right · 2 middle · 3 back/X1 · 4 forward/X2) · `x u16` · `y u16` |
| `0x10` | TOUCH | still accepted (touch screens / phone app): tap = left click · hold still 0.55 s = right click · tap and drag = drag · double tap = double click · two-finger swipe = wheel |
| `0x13` | SCROLL | real mouse wheel at `x`,`y` (120 = one notch; `h` = horizontal wheel) |
| `0x11` | KEY | Android key code as in section 3 → Windows virtual key on the PC (table below). Send down **and** up; the PC releases every key still held when the session closes |
| `0x12` | TEXT | Unicode text typed on the PC |
| `0x14` | CMD | `back` Esc · `home` / `desktop` Win+D · `recents` Win+Tab · `win` Win · `alttab` Alt+Tab · `altf4` Alt+F4 · `taskmgr` Ctrl+Shift+Esc · `explorer` Win+E · `notif` Win+A · `menu` context menu · `enter` · `mute` · `volup` · `voldown` (`power`, `rotate` ignored) |

`x`,`y` are normalized over the decoded video like TOUCH (0…65535). Send MOVE at most every ~8 ms while the pointer
moves (with or without a button held). Release all keys and buttons when the window loses focus.

Extra key codes for a real PC (besides section 3): F1–F12 131–142 · SHIFT_LEFT 59 · SHIFT_RIGHT 60 · CTRL_LEFT 113 ·
CTRL_RIGHT 114 · ALT_LEFT 57 · ALT_RIGHT 58 · META_LEFT (Win) 117 · META_RIGHT 118 · INSERT 124 · CAPS_LOCK 115 ·
NUM_LOCK 143 · SCROLL_LOCK 116 · SYSRQ (Print Screen) 120 · BREAK 121 · NUMPAD_0–9 144–153 · NUMPAD ÷ × − + . 154–158 ·
NUMPAD_ENTER 160 · GRAVE 68 · MINUS 69 · EQUALS 70 · [ 71 · ] 72 · \ 73 · ; 74 · ' 75 · , 55 · . 56 · / 76 · MUTE 164 ·
MEDIA play/pause 85 · next 87 · previous 88.

### 6d. PC ⇄ relay (internal, `windows/pcrelay.py` + `winpc/agent/pcremote.py`)

The PC asks Supabase where to connect (`pc_relay_where`, machine id + machine token), connects to that node with the
same framing as section 2, then sends `P_HELLO 0x02` `{"pc", "token", …}`. The relay checks it with `pc_relay_auth`
(service key, never on the PC) and answers `R_OK 0x90`. When a viewer arrives: `R_START 0x91` → the PC starts capture
and sends `P_INFO 0x03` `{sid, w, h, …}` → the relay sends WELCOME. `R_STOP 0x92` = no viewer left (capture stops),
`R_SLOW 0x93` = the viewer is behind (lower the bitrate). Relays report live PCs with `pc_relay_seen` every 40 s;
a PC not reported for 100 s counts as offline. Disable the relay on a server: `PC_RELAY=0` in `cloudphone.conf`.

## 7. UDP video path (WebRTC) — 06/12a (bluestream `BS_SUB 06/12a` + `cbrtc.exe`)

Why: over TCP (direct TLS or WebSocket through Cloudflare) one lost packet stalls the whole stream until it is resent
(head-of-line blocking), and web clients detour through Cloudflare. GenPlay (real phones, WebRTC) feels "like a real phone"
on 4G because video goes RTP/UDP peer-to-peer: a lost packet is re-requested alone (NACK), the GCC bandwidth estimator lowers
the rate *before* queues build up, and the receiver plays out with zero jitter buffer.

Server side: `windows/cbrtc/` (Go + pion, built to `windows/cbrtc.exe`, md5 pinned in bluestream `RTC_FILE`; bluestream
downloads it from GitHub like `cbvideo.jar`). One UDP port for all viewers (`STREAM_RTC_PORT`, default = `STREAM_PORT`;
UPnP opens it as UDP; Windows firewall rule by program). bluestream keeps the encoder untouched and forwards every
H.264 access unit to cbrtc; cbrtc packetizes RTP (H.264, packetization-mode 1, NACK, PLI/FIR, TWCC + GCC).
Kill switch: `STREAM_RTC=0` in `cloudphone.conf`.

### 7a. Handshake (over the existing authenticated link — no extra auth)

| Step | Who | Message |
|---|---|---|
| 1 | client | `C_HELLO` adds `"rtc": 1` (not for previews / grid tiles / PC machines) |
| 2 | server | `S_WELCOME` contains `"rtc": 1` when cbrtc is running |
| 3 | client | creates a PeerConnection: STUN `stun:stun.l.google.com:19302` + `stun:stun.cloudflare.com:3478`, one **recvonly video** transceiver (H.264 packetization-mode=1 first), one DataChannel **`"in"`** (ordered, reliable); waits for ICE gathering complete (≤ 1.2 s, no trickle); sends `C_RTC 0x1E` JSON `{"t":"offer","sdp":"…"}` |
| 4 | server | `S_RTC 0x8B` JSON `{"t":"answer","sdp":"…"}` or `{"t":"err","why":"…"}` |
| 5 | client | after **3 decoded RTC frames**: `C_RTC {"t":"on","ms":<ms since offer>}` → from now on the server **stops sending `S_VIDEO`** on TCP (audio, clipboard, stats, pong stay on TCP) and ignores `C_ACK` |
| 6 | client | every 1 s while on: `C_RTC {"t":"st","fps":…,"frz":<freezes since last>,"lost":<packets lost since last>,"jb":<jitter-buffer ms>,"jb_t":<adaptive jitter-buffer target ms, 06/12b>,"rtt":<ms>,"pair":"srflx→host"}` |

`C_RTC` / `S_RTC` payloads are UTF-8 JSON in the normal frame of each transport (`[u32 len][u8 type][payload]` direct,
`[u8 type][payload]` WebSocket).

### 7b. Input over the DataChannel

While on, input messages **0x10 TOUCH, 0x11 KEY, 0x12 TEXT, 0x13 SCROLL, 0x14 CMD, 0x18 CLIP** are sent on DataChannel `"in"`
as binary `[u8 type][payload]` — exactly the WebSocket framing, same payloads as §3. Anything else (PING, QUALITY, KEYFRAME,
ACK, BYE, AUDIO_CTL, MACRO…) and any message > 60000 bytes stays on TCP. The server only accepts the six types above on `"in"`.

### 7c. Falling back to TCP (must never leave the user without video)

- Client, before on: TCP video keeps arriving (> 2 s after the offer) but no 3 RTC frames within 6 s → `{"t":"off","why":"…"}`.
- Client, while on: no RTC frame for 2.5 s while the server still reports sending (`S_STATS.fps ≥ 3`, stats < 4.5 s old) or the
  PeerConnection is `disconnected` / `failed` (ignore the first 3 s after the app/tab comes back to foreground) → `{"t":"off"}`.
- Server: `{"t":"down","why":"…"}` (cbrtc died, peer failed) — client just closes its PeerConnection.
- After any fallback: close the PeerConnection, set "need keyframe", send `C_KEYFRAME`, decode TCP video again (server waits for
  the next keyframe before sending). Retry the UDP path after 15 s, then 60 s, then every 5 min (reset after 60 s healthy).
- Reconnect / leave the phone / park the connection → close the PeerConnection (send `off` first if the link stays open).

### 7d. Rate control while on (server)

Auto quality may go up to `STREAM_RTC_AUTO_KBPS` (6000). Lowered when loss ≥ 8 % or the client reports freezes or GCC estimate
< 0.6 × current, 3 reports in a row; raised only when loss < 2 % and the estimate ≥ 1.25 × the new rate; one quick boost 5 s
after switching (start rate on the Cloudflare path is low). Admin `S_STATS` adds `u` (on UDP), `urtt`, `ubwe`, `uloss`, `uin`,
and (06/12b) `uq`, `uqdrop`, `upace_ms`, `ujb_t`.

In 06/12b, `cbrtc.exe` paces large frames (> 8 RTP packets) in 6-packet batches over a 6-frame per-session queue (dropping frames
and sending PLI when full) and web `play.html` (`web-3.25`) adapts `jitterBufferTarget` / `playoutDelayHint` between 0 and 150 ms.

### 7e. UDP through the domestic relay VPS — 06/12e (bluestream `BS_SUB 06/12e` + `vnrelay 06/12e`)

Nodes whose router does not forward the UDP port (symmetric NAT, no "pub" route) could not be reached over UDP at all
(real test 06/12: Chrome → win61, 22 ICE checks, 0 answers). The relay VPS (frps, see `vnrelay.py`) already carries the WSS / TLS
paths, so `vnrelay` now adds a third frp proxy per node:

    n<N>-udp   type = "udp"   127.0.0.1:<STREAM_RTC_PORT>  →  VPS:<tls_base + N>/udp   (same port number as n<N>-tls, other protocol)

and writes `RELAY_UDP=<VPS host>:<tls_base + N>` to `cloudphone.conf` (cleared with `RELAY_WSS` / `RELAY_DIRECT` when the admin
disables the relay or the VPS is parked; per-node opt-out `VPS_UDP=0`; `STREAM_RTC=0` also disables it). bluestream re-reads it
(`relay_now`) and appends one candidate to every `m=` section of cbrtc's answer:

    a=candidate:cbvps 1 udp 16777215 <VPS IPv4> <tls_base + N> typ relay raddr 0.0.0.0 rport 0

Priority 16777215 is the lowest (relay type preference 0), so a working direct P2P pair still wins; otherwise the client's checks
go client → VPS (UDP) → frps → frpc → cbrtc, which learns the frpc socket (127.0.0.1:x) as a peer-reflexive candidate and answers
along the same path. Clients (web, PC aiortc, Android libwebrtc) need no change and no TURN credentials. cbrtc is unchanged.
Admin `S_STATS` adds `upair` (e.g. `host→relay` = video is going through the VPS). Measured 06/12 through the real VPS:
UDP echo 10/10 (RTT 10–17 ms); Chrome VPS-only 58.8 fps at up to 6000 kbps; aiortc VPS-only 59.9 fps.

### 7f. Low latency on 4G/5G + sharper "hd" — 06/12k (`cbrtc 06.12k` · bluestream cb-gen 2026120610 · web `web-3.38`)

Wi-Fi was smooth but 4G/5G felt laggy because the **receiver jitter buffer** grew: web `play.html` raised `jitterBufferTarget`
up to 150 ms (250 ms when loss > 3 %) and lowered it by only 20 ms per 10 good seconds; libwebrtc (Android app) grows its own
buffer with network jitter, unbounded.

- **Playout-delay header extension.** bluestream adds `"pd":[min,max]` (ms) to the cbrtc offer JSON
  (`STREAM_RTC_PD`, default `10,100`; `off` = not sent). cbrtc registers
  `http://www.webrtc.org/experiments/rtp-hdrext/playout-delay` (video) only when asked, takes the ID the client offered
  (Chrome / Android libwebrtc offer it; aiortc does not → no-op), stamps **every** RTP packet with it, and echoes `"pd"` in the
  answer JSON when active. Receivers then keep the jitter buffer between min and max (Chrome: target = max(min, `jitterBufferTarget`),
  clamped to max). **min must not be 0**: min 0 + max ≤ 500 ms switches libwebrtc to "low-latency rendering" (no buffering at all);
  measured in real Chrome on a jittery 4G profile, the Android-like receiver went 56 → 28 ms delay but ~10× more stutter.
- **Web `web-3.38`.** Same rules as 06/12b, but the target is capped at `RTC_JB_CAP` = 60 ms (was 150 / 250) and lowered by 20 ms
  after 5 good seconds (was 10). If the video still freezes at least twice within 30 s while the network is jittery and the target
  is already at 60, the cap becomes `RTC_JB_CAP_HI` = 100 ms (= playout-delay max) until 30 s pass without such a freeze.
  Measured (real Chrome, cbrtc network emulation, 30 s per case, 60 fps; buffer delay = `jitterBufferDelay` per frame):
  congested 4G 110 → 60–66 ms, weak Wi-Fi 102 → 61–79 ms with similar stutter; clean Wi-Fi 15 → 19 ms; a fixed 40 ms cap
  doubled stutter on weak Wi-Fi.
- **RTP timestamps after pauses.** cbrtc used to advance the RTP timestamp by only 16 ms when the pts gap was ≥ 2 s (static
  screen: scrcpy sends nothing) or pts went backwards (encoder restart). Receivers then saw a frame "3 s late" and inflated their
  jitter estimate (real S10 on LAN: RTP jitter 207 ms, Chrome target 89 ms on a 1 ms path). Since 06/12k those cases use the wall
  clock (capped at 10 min); pts gaps < 2 s still follow the pts.
- **Static screen is not a freeze.** Chrome / libwebrtc `freezeCount` also counts a static screen (no frame sent for 0.15–5 s).
  The web now uses a freeze from `getStats` only if, in the last 2.5 s, either a frame arrived more than 150 ms after the previous
  one *and* more than 100 ms later than its RTP timestamp says (`VideoFrame.timestamp`; no usable timestamp → counted as before),
  or packets were lost / NACKed (lost frames freeze the picture without making the next frame "late").
  This gate applies both to its own jitter buffer and to the `frz` it reports. bluestream additionally ignores `frz` from
  any client (web / Android app) for `RTC_SGAP_HOLD` (4.5 s) after it resumes sending from a gap longer than `RTC_SGAP_S`
  (150 ms). Before this, a real S10 on a static screen raised the web buffer 0 → 100 ms and could trigger bitrate cuts.
- **Rate control.** Also lowered when the UDP RTT (cbrtc RTCP) is ≥ `STREAM_RTC_BLOAT_MS` (100) above its 30-second minimum for 3
  reports in a row — deep 4G/5G queues add delay without losing packets. The RTT history is cleared after such a cut, so a path
  that is simply longer (stable high RTT) is not cut again; a queue that keeps growing is.
- **"hd" (Siêu nét) preset:** 10000 kbps (was 6000); real phones (hardware encoder) use long edge `STREAM_REAL_HD_MAXH` = 1920
  (was 1600); Android 9 / software encoder keeps 6000 kbps. Low bandwidth still steps down via `AUTO_TIERS`.

### 7g. 4G/5G queueing delay — 10/12a (`cbrtc 10.12a` · bluestream cb-gen 2026121001 · sua-tat-ca `10/12a`)

The 06/12k RTT rule never fired: pion v4.2.29 `PeerConnection.GetStats()` returns no `RemoteInboundRTPStreamStats`, so the
per-second cbrtc stats (`0x84` on the control link) never had `rtt`, and `loss` was always 0. Only the GCC estimate (`bwe`) was
used, and it is noisy (0.8 → 30 Mbps on an unchanged link). The one-time "boost" to 3000 kbps trusted it, so a 4G cell slower
than the stream queued the video: real Chrome + cbrtc emulation (2.5 Mbps bottleneck, 800 ms deep queue) measured
**~1.5 s extra end-to-end delay** and a 7 s freeze. Home Wi-Fi has spare bandwidth, so it never showed.

- **cbrtc 10.12a** reads the client's RTCP Receiver Reports itself (`rtcpLoop` → `onRR`): `rtt` = now − LSR − DLSR
  (RFC 3550 §6.4.1, 1/65536 s units; no LSR / negative / > 10 s → ignored, stale > 5 s → not sent), `loss` = fraction lost of
  the last RR (0..1), `lost` = cumulative lost. All clients send RRs (Chrome, Android libwebrtc, aiortc).
- **bluestream `_rtc_fast`** (used when the stats carry `loss` — cbrtc 10.12a — and the encoder accepts the in-place `B`
  bitrate command): queueing delay `d` = RTT − its 30 s minimum.
  - `d` ≥ `STREAM_RTC_Q_SEV` (200 ms) or loss ≥ 15 % → cut to ½ at once; `d` ≥ `STREAM_RTC_Q_MOD` (60 ms), loss ≥ 5 % or a
    client freeze for 2 s in a row → cut to 0.7. Cuts are clamped by GCC (≥ 0.85 × `bwe`, never below 0.4 × current).
  - For 3.5 s after a cut no new cut unless `d` grew by ≥ 100 ms (the RR-based RTT lags ~1 s while the queue drains).
  - If 5 s after a delay cut `d` is still ≥ 75 % of what triggered it, the base RTT changed (not our queue) → new baseline.
  - Calm (`d` < 25 ms, loss < 1 %) → step up: ×1.15 + 50 every 5 s on cellular (`net=c`), ×1.25 + 50 every 4 s otherwise; no step
    for 10 s after a cut, and for 60 s not above 0.95 × the rate that congested. The 45 s GCC-gated raise and the boost are off.
  - Encoders without `B`, or an old cbrtc → the 06/12k rules (which now also get a real `rtt` / `loss`). `STREAM_RTC_FAST=0` disables.
- Measured (same harness, 60 s, start 1500 kbps, cap 6000): 2.5 Mbps deep queue: median extra delay 1536 → 20 ms; bandwidth
  cycling 8 / 2.5 / 6 / 2 Mbps: 1871 → 18–37 ms; jittery 4G without congestion: no false cuts, average bitrate 1948 → 3515 kbps.
- **Sparse keyframes on the UDP path** (`key_base_s`, `STREAM_RTC_KEY_S`, default 4 s, cap 5 as before): a keyframe is ~9× a P
  frame (~300 KB on a real S10), so a narrow 4G link queues it and the picture hitches each time. Measured (Chrome, 4.5 Mbps link,
  3000 kbps fixed, 60 s): keyframe every 1 s → 50 gaps > 50 ms and 6 > 100 ms; every 10 s → 5 and 0. Periodic keyframes are only a
  fallback once the encoder accepts `K` (PLI, `_dropx` and the wait-for-key loop already request an IDR at once), so sessions that
  asked for UDP (`HELLO rtc`) on a phone whose scrcpy reported `CBCMD on` use 4 s; everything else keeps `SCRCPY_KEY_EVERY_S`.
  `STREAM_RTC_KEY_S=0` disables.
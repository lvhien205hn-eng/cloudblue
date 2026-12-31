# -*- coding: utf-8 -*-
"""THỬ bằng TRÌNH DUYỆT THẬT: web-3.92 · #143 — Kho app trong play.html.
   Kiểm ở 2 cỡ màn 390×844 (di động cảm ứng) và 1280×760 (máy tính):
   1) bấm Cài ở game g-kgvn (running → done « ✅ Đã mở CH Play: … ») → bảng tự đóng, câu báo hiện đủ chữ không cắt (#toast-t), màn 390 px rộng > 300 px & không tràn ngang, z-index câu báo > bảng
   2) bấm Cài ở g-petit (error câu dài) → bảng còn mở, .knote.bad đủ câu không bị cắt, nằm trong khung bảng, nút về « Cài »
   3) đóng bảng trong lúc đang mở → lỗi hiện bằng câu báo nổi
   4) chuyển máy khác (đổi P.id) trong lúc đang mở → không hiện gì
   5) app thường (termux): lỗi → .knote.bad ; xong → bảng nạp lại (GET store lần 2) và câu báo hiện ở mép trên
   6) mở #rootdlg gọi toast("thử") → câu báo ở nửa trên màn, không chồng .in ở 390×844 ; đóng hết → mép dưới ; chỉ mở #menu → mép dưới
   7) nhánh nhận game mở CH Play: game có src "play" không có grp (7a) và máy chủ cũ thiếu src nhưng grp "game" (7b) → xong đều tự đóng bảng và báo
   8) tiếng Anh (LANG = "en") → nút tiếng Anh, lúc đang mở hiện "Opening…" + ghi chú tiếng Anh ; api thật gửi Accept-Language đúng (fetch giả)
   9) luồng bấm nút thật: .bar [data-a="menu"] → #menu [data-a="store"] → #menu ẩn, #storedlg hiện ; bấm Cài g-kgvn xong → cả #menu lẫn #storedlg đều ẩn
  10) bấm Cài 2 lần liền ở cùng 1 game khi đang mở → chỉ gửi 1 POST store ; bấm Cài ở game khác trong lúc đó → gửi được, mỗi dòng giữ nút « Đang mở… » & ghi chú riêng, xong hết không kẹt nút bận
   Chạy: python winpc/tests/web/test_play_kho_game.py [play.html]"""
import http.server, json, os, shutil, sys, tempfile, threading, urllib.parse
from playwright.sync_api import sync_playwright

sys.dont_write_bytecode = True
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
PID = "00000000-0000-4000-8000-000000000002"
PID2 = "00000000-0000-4000-8000-000000000099"
OK = [0, 0]

PETIT_ERR = (
    "Hành Tinh Bé (Petit Planet): nhà phát hành không cho dòng máy này (SM-G965F) cài. "
    "Đây là giới hạn của game, không phải lỗi máy. "
    "Game cần Galaxy S10 trở lên; bản tải từ nơi khác cũng không vào được. "
    "Có bản cho máy tính (PC)."
)
KGVN_OK = "✅ Đã mở CH Play: Liên Quân Mobile. Bấm « Cài đặt » trên màn hình máy để tải về."


def ck(name, cond, extra=""):
    OK[1] += 1
    if cond:
        OK[0] += 1
        print("  ✓", name, flush=True)
    else:
        print("  ✗", name, "→", json.dumps(extra, ensure_ascii=False, default=str)[:700], flush=True)


ALLOW = ("localhost", "127.0.0.1", "fonts.googleapis.com", "fonts.gstatic.com", "cdn.jsdelivr.net")
BLOCKED = []


def guard(route):
    if (urllib.parse.urlsplit(route.request.url).hostname or "") in ALLOW:
        return route.continue_()
    BLOCKED.append(route.request.url)
    return route.abort()


SRC = open(PLAY, encoding="utf-8").read()
site = tempfile.mkdtemp(prefix="cbsite-kho-")
open(os.path.join(site, "play.html"), "w", encoding="utf-8").write(SRC)


class Q(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=site, **k)
    def log_message(self, *a): pass


hs = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Q)
threading.Thread(target=hs.serve_forever, daemon=True).start()
URL = f"http://localhost:{hs.server_address[1]}/play.html?test=1&id={PID}&ws=ws://127.0.0.1:9/v2/stream&api=http://127.0.0.1:9&name=S9%2B%2001"

HOOK = """() => {
  const origST = window.setTimeout.bind(window);
  window.setTimeout = (fn, ms, ...a) => origST(fn, ms === 2000 ? 35 : ms, ...a);
  window.__origApi = api;
  clearTimeout(P.timer); P.cseq++; connect = async () => {}; overlay = () => {};
  $("ovl").hidden = true; P.first = true; P.real = true;
  window.__storeGet = 0;
  window.__storePost = {};
  window.__storeData = null;
  window.__jobs = {};
  window.__jobSeq = 0;
  window.__jobPlan = {};
  window.__gates = {};
  window.__openGate = id => {
    const g = window.__gates[id];
    if (g) { delete window.__gates[id]; g.resolve(); }
  };
  api = async (path, opt) => {
    opt = opt || {};
    if (path.endsWith("/store") && opt.method === "GET") {
      window.__storeGet++;
      return JSON.parse(JSON.stringify(window.__storeData));
    }
    if (path.endsWith("/store")) {
      const id = opt.json && (opt.json.id || opt.json.name);
      window.__storePost[id] = (window.__storePost[id] || 0) + 1;
      const jid = "j" + (++window.__jobSeq);
      const plan = (window.__jobPlan[id] && window.__jobPlan[id].length) ? window.__jobPlan[id].shift() : [{ state: "done", msg: "Xong" }];
      window.__jobs[jid] = { steps: plan.slice(), idx: 0 };
      return { job: jid };
    }
    if (path.startsWith("job?id=")) {
      const jid = decodeURIComponent(path.slice(7));
      const st = window.__jobs[jid];
      if (!st) return { state: "error", msg: "Không có việc" };
      const i = Math.min(st.idx, st.steps.length - 1);
      const cur = st.steps[i];
      if (cur.waitGate) {
        if (!window.__gates[cur.waitGate]) {
          let resolve;
          const p = new Promise(r => { resolve = r; });
          window.__gates[cur.waitGate] = { p, resolve };
        }
        await window.__gates[cur.waitGate].p;
      }
      st.idx++;
      if (typeof cur.hook === "function") cur.hook();
      if (cur.closeDlg) $("storedlg").hidden = true;
      if (cur.switchPid) P.id = cur.switchPid;
      return { state: cur.state, msg: cur.msg };
    }
    return {};
  };
}"""

STORE_VI = {
    "groups": [{"id": "tool", "name": "Công cụ", "icon": "🧰"}, {"id": "game", "name": "Game", "icon": "🎮"}],
    "apps": [
        {"id": "termux", "name": "Termux", "icon": "⌨️", "pkg": "com.termux", "desc": "Dòng lệnh Linux", "installed": False, "grp": "tool"},
        {"id": "g-kgvn", "name": "Liên Quân Mobile", "icon": "⚔️", "pkg": "com.garena.game.kgvn", "desc": "Mở CH Play đúng bản dùng được ở Việt Nam", "installed": False, "grp": "game"},
        {"id": "g-petit", "name": "Hành Tinh Bé (Petit Planet)", "icon": "🪐", "pkg": "com.HoYoverse.PlanetVn",
         "desc": "Cần Galaxy S10 trở lên, S9+ chưa đủ chip · có bản cho máy tính", "installed": False,
         "grp": "game"},
        {"id": "g-src", "name": "Game Play Only", "icon": "🎮", "pkg": "com.play.only", "desc": "Chỉ có src play", "installed": False, "src": "play"},
        {"id": "g-old", "name": "Game Old Server", "icon": "🎮", "pkg": "com.old.game", "desc": "Máy chủ cũ", "installed": False, "grp": "game"},
    ],
    "files": [],
    "installed": [],
}

STORE_EN = {
    "groups": [{"id": "tool", "name": "Tools", "icon": "🧰"}, {"id": "game", "name": "Games", "icon": "🎮"}],
    "apps": [
        {"id": "termux", "name": "Termux", "icon": "⌨️", "pkg": "com.termux", "desc": "Linux terminal", "installed": False, "grp": "tool"},
        {"id": "g-petit", "name": "Hành Tinh Bé (Petit Planet)", "icon": "🪐", "pkg": "com.HoYoverse.PlanetVn",
         "desc": "Needs a Galaxy S10 or newer (S9+ chip is too old) · PC version available", "installed": False,
         "grp": "game"},
    ],
    "files": [],
    "installed": [],
}


def launch_browser(pw):
    try:
        return pw.chromium.launch(headless=True)
    except Exception:
        return pw.chromium.launch(channel="chrome", headless=True)


def run_suite(br, tag, vp, mobile):
    print(f"— {tag} ({vp['width']}×{vp['height']})", flush=True)
    ctx_kw = {"viewport": vp, "locale": "vi-VN"}
    if mobile:
        ctx_kw.update(device_scale_factor=3, is_mobile=True, has_touch=True)
    ctx = br.new_context(**ctx_kw)
    ctx.route("**/*", guard)
    ctx.add_init_script("try { localStorage.setItem('br_lang', 'vi'); localStorage.setItem('br_theme', 'dark'); localStorage.setItem('cb_fs', '0'); } catch (e) {}")
    page = ctx.new_page()
    errs = []
    page.on("pageerror", lambda e: errs.append(str(e)[:300]))
    page.goto(URL)
    page.wait_for_timeout(800)
    page.evaluate(HOOK)
    page.evaluate("(d) => { window.__storeData = d; }", STORE_VI)

    # Kịch bản 1: g-kgvn (running 1 lần rồi done) → bảng tự đóng, câu báo hiện đủ chữ không cắt, màn 390 px rộng > 300 px & không tràn, z-index câu báo > bảng
    page.evaluate("""(okMsg) => {
      window.__jobPlan["g-kgvn"] = [[
        { state: "running", msg: "Đang mở CH Play…" },
        { state: "done", msg: okMsg }
      ]];
    }""", KGVN_OK)
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Liên Quân Mobile'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r1 = page.evaluate("""() => {
      const dlg = $("storedlg"), t = $("toast"), tt = $("toast-t");
      const tr = t.getBoundingClientRect();
      return {
        dlgHidden: dlg.hidden,
        toastVis: !t.hidden && tr.width > 0 && tr.height > 0,
        toastRaw: tt.textContent,
        toastTxt: tt.textContent.replace(/\u00a0/g, " "),
        toastNotClipped: tt.scrollHeight <= tt.clientHeight + 1,
        toastScrollH: tt.scrollHeight,
        toastClientH: tt.clientHeight,
        toastW: Math.round(tr.width * 10) / 10,
        toastLeft: Math.round(tr.left * 10) / 10,
        toastRight: Math.round(tr.right * 10) / 10,
        innerW: innerWidth,
        toastFitX: tr.left >= 0 && tr.right <= innerWidth,
        zToast: parseInt(getComputedStyle(t).zIndex, 10) || 0,
        zSheet: parseInt(getComputedStyle(dlg).zIndex, 10) || 0,
        noteEmpty: ST_.note.size === 0,
      };
    }""")
    ck(f"[{tag}] (1) g-kgvn mở xong: bảng tự đóng, câu báo đủ chữ không cắt" + (" & rộng > 300 px" if mobile else "") + ", không tràn màn, z-index > bảng",
       r1["dlgHidden"] and r1["toastVis"] and r1["toastTxt"] == KGVN_OK
       and r1["toastNotClipped"] and r1["toastFitX"]
       and (r1["toastW"] > 300 if mobile else True)
       and r1["zToast"] > r1["zSheet"] and r1["noteEmpty"], r1)
    ck(f"[{tag}] (1b) chữ gốc câu báo sau khi cài g-kgvn chứa «\\u00a0Cài đặt\\u00a0»",
       "«\u00a0Cài đặt\u00a0»" in r1["toastRaw"], r1["toastRaw"])

    # Kịch bản 2: g-petit (error câu dài) → bảng còn mở, .knote.bad đủ câu không cắt, gọn ngang, nút về « Cài »
    page.evaluate("""(errMsg) => {
      $("toast").hidden = true;
      window.__jobPlan["g-petit"] = [[
        { state: "running", msg: "Đang mở CH Play…" },
        { state: "error", msg: errMsg }
      ]];
    }""", PETIT_ERR)
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Hành Tinh Bé'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r2 = page.evaluate("""() => {
      const dlg = $("storedlg"), box = dlg.querySelector(".in");
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Hành Tinh Bé'));
      const note = row ? row.querySelector(".knote.bad") : null;
      const btn = row ? row.querySelector("button.btn") : null;
      if (note) note.scrollIntoView({ block: "center" });
      const br = box.getBoundingClientRect(), nr = note ? note.getBoundingClientRect() : null;
      return {
        dlgOpen: !dlg.hidden,
        hasNote: !!note,
        role: note ? note.getAttribute("role") : null,
        txt: note ? note.textContent.replace(/\u00a0/g, " ") : "",
        notClipped: note ? (note.scrollHeight <= note.clientHeight + 1) : false,
        fitX: nr ? (nr.left >= br.left - 1 && nr.right <= br.right + 1) : false,
        btnTxt: btn ? btn.textContent : null,
        btnDisabled: btn ? btn.disabled : null,
      };
    }""")
    ck(f"[{tag}] (2) g-petit lỗi: bảng mở, .knote.bad đủ câu không cắt & gọn ngang, nút về « Cài »",
       r2["dlgOpen"] and r2["hasNote"] and r2["role"] == "status" and r2["txt"] == PETIT_ERR
       and r2["notClipped"] and r2["fitX"]
       and r2["btnTxt"] == "Cài" and r2["btnDisabled"] is False, r2)

    # Kịch bản 3: khách đóng bảng trong lúc đang mở → lỗi hiện bằng câu báo nổi
    page.evaluate("""(errMsg) => {
      $("toast").hidden = true;
      window.__jobPlan["g-petit"] = [[
        { state: "running", msg: "Đang mở CH Play…", closeDlg: true },
        { state: "error", msg: errMsg }
      ]];
    }""", PETIT_ERR)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Hành Tinh Bé'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r3 = page.evaluate("""() => ({
      dlgHidden: $("storedlg").hidden,
      toastVis: !$("toast").hidden,
      toastTxt: $("toast-t").textContent.replace(/\u00a0/g, " ")
    })""")
    ck(f"[{tag}] (3) đóng bảng lúc đang mở → lỗi hiện bằng câu báo nổi",
       r3["dlgHidden"] and r3["toastVis"] and r3["toastTxt"] == PETIT_ERR, r3)

    # Kịch bản 4: khách chuyển máy khác (đổi P.id) trong lúc đang mở → không hiện gì
    page.evaluate("""([pid2, errMsg]) => {
      $("toast").hidden = true;
      window.__jobPlan["g-kgvn"] = [[
        { state: "running", msg: "Đang mở CH Play…", switchPid: pid2 },
        { state: "error", msg: errMsg }
      ]];
    }""", [PID2, "Lỗi không được hiện"])
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Liên Quân Mobile'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r4 = page.evaluate("""() => ({
      toastHidden: $("toast").hidden,
      notes: document.querySelectorAll('#s-list .knote').length
    })""")
    ck(f"[{tag}] (4) chuyển máy khác (đổi P.id) lúc đang mở → không hiện câu báo / ghi chú",
       r4["toastHidden"] and r4["notes"] == 0, r4)
    page.evaluate("(pid) => { P.id = pid; }", PID)

    # Kịch bản 5: app thường (termux) lỗi → .knote.bad ; xong → bảng nạp lại (GET store lần 2) và câu báo ở mép trên
    page.evaluate("""() => {
      $("toast").hidden = true;
      window.__storeGet = 0;
      window.__jobPlan["termux"] = [
        [{ state: "running", msg: "Đang tải Termux…" }, { state: "error", msg: "Hết bộ nhớ máy." }],
        [{ state: "running", msg: "Đang cài Termux…" }, { state: "done", msg: "✅ Đã cài Termux — mở trên màn hình chính của máy." }]
      ];
    }""")
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Termux'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r5a = page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Termux'));
      const n = row ? row.querySelector('.knote.bad') : null;
      return { open: !$("storedlg").hidden, txt: n ? n.textContent.replace(/\u00a0/g, " ") : "", gets: window.__storeGet };
    }""")
    ck(f"[{tag}] (5a) app thường (termux) lỗi → .knote.bad dưới tên app",
       r5a["open"] and r5a["txt"] == "Hết bộ nhớ máy." and r5a["gets"] == 1, r5a)

    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Termux'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(400)
    r5b = page.evaluate("""() => {
      const t = $("toast"), r = t.getBoundingClientRect();
      return {
        open: !$("storedlg").hidden,
        gets: window.__storeGet,
        toastVis: !t.hidden,
        toastTxt: $("toast-t").textContent.replace(/\u00a0/g, " "),
        topHalf: (r.top + r.height / 2) < innerHeight / 2,
        notes: document.querySelectorAll('#s-list .knote').length,
      };
    }""")
    ck(f"[{tag}] (5b) app thường (termux) xong → nạp lại kho (GET lần 2), hết ghi chú tiến độ, câu báo ở mép trên",
       r5b["open"] and r5b["gets"] == 2 and r5b["toastVis"] and "Đã cài Termux" in r5b["toastTxt"]
       and r5b["topHalf"] and r5b["notes"] == 0, r5b)

    # Kịch bản 6: #rootdlg mở → toast nửa trên (và không chồng .in ở 390×844) ; đóng hết → mép dưới ; chỉ mở #menu → mép dưới
    page.evaluate("() => { $('storedlg').hidden = true; $('menu').hidden = true; $('rootdlg').hidden = false; toast('thử', null, 9000); }")
    page.wait_for_timeout(150)
    r6a = page.evaluate("""() => {
      const tr = $("toast").getBoundingClientRect(), rr = document.querySelector("#rootdlg .in").getBoundingClientRect();
      return {
        topHalf: (tr.top + tr.height / 2) < innerHeight / 2,
        noOverlap: tr.bottom <= rr.top + 1,
        tr: [Math.round(tr.top), Math.round(tr.bottom)],
        rr: [Math.round(rr.top), Math.round(rr.bottom)],
      };
    }""")
    ck(f"[{tag}] (6a) mở #rootdlg gọi toast('thử') → câu báo ở nửa trên" + (" và không chồng .in" if mobile else ""),
       r6a["topHalf"] and (r6a["noOverlap"] if mobile else True), r6a)

    page.evaluate("() => { $('rootdlg').hidden = true; $('menu').hidden = true; toast('thử', null, 9000); }")
    page.wait_for_timeout(150)
    r6b = page.evaluate("""() => {
      const tr = $("toast").getBoundingClientRect();
      return { bottomHalf: (tr.top + tr.height / 2) > innerHeight / 2, top: Math.round(tr.top), h: innerHeight };
    }""")
    ck(f"[{tag}] (6b) đóng hết bảng → câu báo về mép dưới như cũ", r6b["bottomHalf"], r6b)

    page.evaluate("() => { $('menu').hidden = false; toast('thử', null, 9000); }")
    page.wait_for_timeout(150)
    r6c = page.evaluate("""() => {
      const tr = $("toast").getBoundingClientRect();
      return { bottomHalf: (tr.top + tr.height / 2) > innerHeight / 2, top: Math.round(tr.top), h: innerHeight };
    }""")
    ck(f"[{tag}] (6c) chỉ mở #menu → câu báo vẫn ở mép dưới", r6c["bottomHalf"], r6c)
    page.evaluate("() => { $('menu').hidden = true; $('toast').hidden = true; }")

    # Kịch bản 7: nhánh nhận game mở CH Play: (7a) game chỉ có src "play" không có grp ; (7b) máy chủ cũ thiếu src nhưng grp "game"
    page.evaluate("""() => {
      window.__jobPlan["g-src"] = [[
        { state: "running", msg: "Đang mở CH Play…" },
        { state: "done", msg: "✅ Đã mở CH Play: Game Play Only." }
      ]];
      window.__jobPlan["g-old"] = [[
        { state: "running", msg: "Đang mở CH Play…" },
        { state: "done", msg: "✅ Đã mở CH Play: Game Old Server." }
      ]];
    }""")
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Game Play Only'));
      row.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r7a = page.evaluate("""() => ({ dlgHidden: $("storedlg").hidden, toastVis: !$("toast").hidden, toastTxt: $("toast-t").textContent.replace(/\u00a0/g, " ") })""")
    ck(f"[{tag}] (7a) game chỉ có src 'play' không có grp → xong tự đóng bảng và báo",
       r7a["dlgHidden"] and r7a["toastVis"] and "Game Play Only" in r7a["toastTxt"], r7a)

    page.evaluate("() => { $('toast').hidden = true; openStore(); }")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const old = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Game Old Server'));
      old.querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(350)
    r7b = page.evaluate("""() => ({ dlgHidden: $("storedlg").hidden, toastVis: !$("toast").hidden, toastTxt: $("toast-t").textContent.replace(/\u00a0/g, " ") })""")
    ck(f"[{tag}] (7b) máy chủ cũ thiếu src nhưng grp 'game' → xong vẫn tự đóng bảng và báo",
       r7b["dlgHidden"] and r7b["toastVis"] and "Game Old Server" in r7b["toastTxt"], r7b)

    # Kịch bản 9: bấm nút thật .bar [data-a="menu"] → #menu [data-a="store"] → #menu ẩn, #storedlg hiện ; bấm Cài g-kgvn xong → cả #menu lẫn #storedlg đều ẩn
    page.evaluate("""(okMsg) => {
      $("menu").hidden = true;
      $("storedlg").hidden = true;
      $("toast").hidden = true;
      window.__jobPlan["g-kgvn"] = [[
        { state: "running", msg: "Đang mở CH Play…" },
        { state: "done", msg: okMsg }
      ]];
    }""", KGVN_OK)
    page.locator('.bar [data-a="menu"]').click()
    page.wait_for_timeout(200)
    page.locator('#menu [data-a="store"]').click()
    page.wait_for_timeout(250)
    r9a = page.evaluate("""() => ({
      menuHidden: $("menu").hidden,
      storeOpen: !$("storedlg").hidden,
      hasKgvn: Array.from(document.querySelectorAll('#s-list .kapp')).some(r => r.textContent.includes('Liên Quân Mobile')),
    })""")
    ck(f"[{tag}] (9a) bấm thật .bar [data-a='menu'] → #menu [data-a='store'] → #menu ẩn, #storedlg hiện",
       r9a["menuHidden"] and r9a["storeOpen"] and r9a["hasKgvn"], r9a)

    page.locator('#s-list .kapp', has_text="Liên Quân Mobile").locator("button.btn").click()
    page.wait_for_timeout(350)
    r9b = page.evaluate("""() => ({
      menuHidden: $("menu").hidden,
      storeHidden: $("storedlg").hidden,
      toastVis: !$("toast").hidden,
      toastTxt: $("toast-t").textContent.replace(/\u00a0/g, " "),
    })""")
    ck(f"[{tag}] (9b) bấm Cài ở g-kgvn xong → cả #menu lẫn #storedlg đều ẩn (thấy được màn máy)",
       r9b["menuHidden"] and r9b["storeHidden"] and r9b["toastVis"] and r9b["toastTxt"] == KGVN_OK, r9b)

    # Kịch bản 10: bấm Cài 2 lần liền ở cùng 1 game khi đang mở → chỉ 1 POST store ; bấm Cài ở game khác trong lúc đó → gửi được,
    # mỗi dòng hiện đúng « Đang mở… » & ghi chú riêng, xong hết không nút nào kẹt bận
    page.evaluate("""([okMsg, errMsg]) => {
      $("toast").hidden = true;
      window.__storePost = {};
      window.__gates = {};
      window.__jobPlan["g-kgvn"] = [[
        { state: "running", msg: "Đang mở Liên Quân…", waitGate: "g1" },
        { state: "done", msg: okMsg }
      ]];
      window.__jobPlan["g-petit"] = [[
        { state: "running", msg: "Đang mở Hành Tinh Bé…", waitGate: "g2" },
        { state: "error", msg: errMsg }
      ]];
    }""", [KGVN_OK, PETIT_ERR])
    page.evaluate("() => openStore()")
    page.wait_for_timeout(200)
    page.evaluate("""() => {
      const find = nm => Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes(nm));
      const b1 = find('Liên Quân Mobile').querySelector('button.btn');
      b1.click();
      // bấm lần 2 ngay lập tức (cả DOM click lẫn gọi storeInstall trực tiếp khi đang bận)
      const b1b = find('Liên Quân Mobile').querySelector('button.btn');
      b1b.click();
      storeInstall("g-kgvn", false, "Liên Quân Mobile", b1b);
      // bấm Cài ở game khác trong lúc g-kgvn đang mở
      find('Hành Tinh Bé').querySelector('button.btn').click();
    }""")
    page.wait_for_timeout(120)
    r10a = page.evaluate("""() => {
      const find = nm => Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes(nm));
      const r1 = find('Liên Quân Mobile'), r2 = find('Hành Tinh Bé');
      return {
        postKgvn: window.__storePost["g-kgvn"] || 0,
        postPetit: window.__storePost["g-petit"] || 0,
        b1Txt: r1.querySelector('button.btn').textContent,
        b1Dis: r1.querySelector('button.btn').disabled,
        n1Txt: r1.querySelector('.knote') ? r1.querySelector('.knote').textContent.replace(/\u00a0/g, " ") : null,
        b2Txt: r2.querySelector('button.btn').textContent,
        b2Dis: r2.querySelector('button.btn').disabled,
        n2Txt: r2.querySelector('.knote') ? r2.querySelector('.knote').textContent.replace(/\u00a0/g, " ") : null,
      };
    }""")
    ck(f"[{tag}] (10a) bấm 2 lần g-kgvn chỉ gửi 1 POST ; bấm thêm g-petit gửi được, cả 2 đều hiện « Đang mở… » & ghi chú riêng",
       r10a["postKgvn"] == 1 and r10a["postPetit"] == 1
       and r10a["b1Txt"] == "Đang mở…" and r10a["b1Dis"] is True and bool(r10a["n1Txt"])
       and r10a["b2Txt"] == "Đang mở…" and r10a["b2Dis"] is True and bool(r10a["n2Txt"]), r10a)

    # Cho g-petit xong (lỗi) trước trong lúc g-kgvn vẫn đang mở → g-petit hiện lỗi riêng, g-kgvn vẫn giữ ghi chú & nút Đang mở…
    page.evaluate("() => window.__openGate('g2')")
    page.wait_for_timeout(200)
    r10b = page.evaluate("""() => {
      const find = nm => Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes(nm));
      const r1 = find('Liên Quân Mobile'), r2 = find('Hành Tinh Bé');
      return {
        b1Txt: r1.querySelector('button.btn').textContent,
        b1Dis: r1.querySelector('button.btn').disabled,
        n1Txt: r1.querySelector('.knote') ? r1.querySelector('.knote').textContent.replace(/\u00a0/g, " ") : null,
        n1Bad: r1.querySelector('.knote') ? r1.querySelector('.knote').classList.contains('bad') : null,
        b2Txt: r2.querySelector('button.btn').textContent,
        b2Dis: r2.querySelector('button.btn').disabled,
        n2Txt: r2.querySelector('.knote.bad') ? r2.querySelector('.knote.bad').textContent.replace(/\u00a0/g, " ") : null,
      };
    }""")
    ck(f"[{tag}] (10b) g-petit lỗi trước không đè ghi chú của g-kgvn đang mở",
       r10b["b1Txt"] == "Đang mở…" and r10b["b1Dis"] is True and bool(r10b["n1Txt"]) and r10b["n1Bad"] is False
       and r10b["b2Txt"] == "Cài" and r10b["b2Dis"] is False and r10b["n2Txt"] == PETIT_ERR, r10b)

    # Mở lại openStore() trong lúc g-kgvn đang bận → xoá ghi chú lỗi cũ của g-petit, giữ ghi chú của g-kgvn đang bận
    page.evaluate("() => openStore()")
    page.wait_for_timeout(150)
    r10c = page.evaluate("""() => {
      const find = nm => Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes(nm));
      const r1 = find('Liên Quân Mobile'), r2 = find('Hành Tinh Bé');
      return {
        n1Has: !!r1.querySelector('.knote'),
        n2Has: !!r2.querySelector('.knote'),
      };
    }""")
    ck(f"[{tag}] (10c) openStore() xoá ghi chú cũ của app rảnh, giữ ghi chú của app đang bận",
       r10c["n1Has"] is True and r10c["n2Has"] is False, r10c)

    # Cho g-kgvn xong nốt → không còn nút nào kẹt ở trạng thái bận
    page.evaluate("() => window.__openGate('g1')")
    page.wait_for_timeout(250)
    r10d = page.evaluate("""() => {
      const btns = Array.from(document.querySelectorAll('#s-list .kapp button.btn'));
      return {
        busySize: ST_.busy.size,
        anyDisabled: btns.some(b => b.disabled),
        anyOpening: btns.some(b => b.textContent !== "Cài"),
        dlgHidden: $("storedlg").hidden,
      };
    }""")
    ck(f"[{tag}] (10d) xong hết không còn nút nào kẹt ở trạng thái bận",
       r10d["busySize"] == 0 and r10d["anyDisabled"] is False and r10d["anyOpening"] is False and r10d["dlgHidden"] is True, r10d)

    ck(f"[{tag}] không lỗi trang (vi)", not errs, errs)
    ctx.close()

    # Kịch bản 8: tiếng Anh (LANG = "en") → nút là tiếng Anh ; lúc đang mở là "Opening…" ; api thật gửi Accept-Language đúng
    ctx_en_kw = {"viewport": vp, "locale": "en-US"}
    if mobile:
        ctx_en_kw.update(device_scale_factor=3, is_mobile=True, has_touch=True)
    ctx_en = br.new_context(**ctx_en_kw)
    ctx_en.route("**/*", guard)
    ctx_en.add_init_script("try { localStorage.setItem('br_lang', 'en'); localStorage.setItem('br_theme', 'dark'); localStorage.setItem('cb_fs', '0'); } catch (e) {}")
    page_en = ctx_en.new_page()
    errs_en = []
    page_en.on("pageerror", lambda e: errs_en.append(str(e)[:300]))
    page_en.goto(URL)
    page_en.wait_for_timeout(800)
    page_en.evaluate(HOOK)
    page_en.evaluate("(d) => { window.__storeData = d; }", STORE_EN)
    page_en.evaluate("() => openStore()")
    page_en.wait_for_timeout(250)
    r8a = page_en.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Petit Planet'));
      const bt = row ? row.querySelector('button.btn') : null;
      return {
        lang: LANG,
        btnTxt: bt ? bt.textContent : null,
      };
    }""")
    ck(f"[{tag}] (8a) tiếng Anh: nút là tiếng Anh",
       r8a["lang"] == "en" and r8a["btnTxt"] == "Install", r8a)

    # Kiểm tra nút đang mở ở tiếng Anh ("Opening…")
    page_en.evaluate("""() => {
      let release;
      window.__release = () => release && release();
      const origA = api;
      api = async (path, opt) => {
        if (path.endsWith("/store") && (!opt || opt.method !== "GET")) {
          await new Promise(r => { release = r; });
        }
        return origA(path, opt);
      };
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Petit Planet'));
      row.querySelector('button.btn').click();
    }""")
    page_en.wait_for_timeout(120)
    r8_open = page_en.evaluate("""() => {
      const row = Array.from(document.querySelectorAll('#s-list .kapp')).find(r => r.textContent.includes('Petit Planet'));
      const bt = row ? row.querySelector('button.btn') : null;
      const nt = row ? row.querySelector('.knote') : null;
      window.__release();
      return { btn: bt ? bt.textContent : null, note: nt ? nt.textContent.replace(/\u00a0/g, " ") : null };
    }""")
    ck(f"[{tag}] (8b) tiếng Anh: lúc đang mở game hiện 'Opening…' và ghi chú tiếng Anh",
       r8_open["btn"] == "Opening…" and r8_open["note"] == "Opening Google Play on the phone…", r8_open)

    # Kiểm tra hàm api THẬT gửi Accept-Language đúng với fetch giả
    r8_hdr = page_en.evaluate("""async () => {
      const seen = [];
      const origFetch = window.fetch;
      session = async () => ({ access_token: "tok-test" });
      window.fetch = async (url, init) => {
        seen.push({ url, al: init && init.headers ? init.headers["Accept-Language"] : null });
        return { ok: true, status: 200, json: async () => ({ ok: true }) };
      };
      try {
        LANG = "en";
        await window.__origApi(P.id + "/store", { method: "GET" });
        LANG = "vi";
        await window.__origApi(P.id + "/store", { method: "GET" });
      } finally {
        window.fetch = origFetch;
      }
      return seen;
    }""")
    ck(f"[{tag}] (8c) hàm api thật gửi Accept-Language: 'en' khi LANG='en' và 'vi' khi LANG='vi'",
       len(r8_hdr) == 2 and r8_hdr[0]["al"] == "en" and r8_hdr[1]["al"] == "vi", r8_hdr)

    ck(f"[{tag}] không lỗi trang (en)", not errs_en, errs_en)
    ctx_en.close()


try:
    with sync_playwright() as pw:
        br = launch_browser(pw)
        try:
            run_suite(br, "di-dong-390x844", {"width": 390, "height": 844}, mobile=True)
            run_suite(br, "may-tinh-1280x760", {"width": 1280, "height": 760}, mobile=False)
        finally:
            br.close()
finally:
    hs.shutdown()
    hs.server_close()
    shutil.rmtree(site, ignore_errors=True)

ck("bài thử không gọi máy chủ thật", not [u for u in BLOCKED if "127.0.0.1:9" not in u], BLOCKED[:5])
print(f"\n== {OK[0]}/{OK[1]} đạt ==")
sys.exit(0 if OK[0] == OK[1] else 1)

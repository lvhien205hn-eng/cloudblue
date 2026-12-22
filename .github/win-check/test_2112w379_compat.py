# -*- coding: utf-8 -*-
"""web-3.79 · 21/12 · #51 — Kiểm thử hộp giải thích game cần điện thoại nguyên bản trên MÁY THẬT đã root:
  1. Chạy thực tế khối realCompat tách từ blueroblox-site/play.html bằng Node (mock P, api, localStorage, $, toast, L, kbHide, document).
  2. Kiểm tra tĩnh: VER == web-3.79, #rcdlg trong play.html, không có innerHTML trong khối realCompat, index.html không đổi so với origin/main.
  3. Playwright Python (nếu có; không có thì in « bỏ qua »): kiểm hiển thị & đóng hộp ở 360×640, 640×360, 1280×800 và chụp ảnh Sáng/Tối vào E:\\tmp\\w379\\.
"""
import functools
import http.server
import json
import os
import re
import socketserver
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PLAY_P = os.path.join(ROOT, "blueroblox-site", "play.html")
INDEX_P = os.path.join(ROOT, "blueroblox-site", "index.html")
SHOT_DIR = r"E:\tmp\w379"

PLAY_SRC = open(PLAY_P, encoding="utf-8").read()


def extract_realcompat_block(src):
    m = re.search(
        r"(/\* 17/12r3[\s\S]*?)async function loadRealPif\(",
        src,
    )
    assert m, "Không tách được khối realCompat từ play.html"
    return m.group(1)


NODE_HARNESS = r"""
"use strict";
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");

const blockPath = process.argv[2];
const blockSrc = fs.readFileSync(blockPath, "utf8");

function makeEnv(opts) {
  opts = opts || {};
  const els = opts.noDlg ? {} : {
    rcdlg: { id: "rcdlg", hidden: true },
    "rc-t": { id: "rc-t", textContent: "" },
    "rc-h": { id: "rc-h", textContent: "" },
    "rc-ok": { id: "rc-ok", textContent: "" },
  };
  for (const el of Object.values(els)) {
    Object.defineProperty(el, "innerHTML", {
      set() { throw new Error("FORBIDDEN_INNER_HTML"); },
      get() { return ""; },
    });
  }
  const store = Object.assign({}, opts.ls || {});
  const lsThrow = !!opts.lsThrow;
  const localStorage = {
    getItem(k) {
      if (lsThrow) throw new Error("SecurityError");
      return Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null;
    },
    setItem(k, v) {
      if (lsThrow) throw new Error("SecurityError");
      store[k] = String(v);
    },
    removeItem(k) {
      if (lsThrow) throw new Error("SecurityError");
      delete store[k];
    },
    _store: store,
  };
  const listeners = { keydown: [], keyup: [] };
  const document = {
    addEventListener(ev, fn) {
      if (!listeners[ev]) listeners[ev] = [];
      listeners[ev].push(fn);
    },
  };
  const calls = { api: [], pif: 0, info: 0, toast: [], kbHide: 0, openCount: 0 };
  const P = Object.assign({ real: true, id: "p1", stopped: false }, opts.P || {});
  const api = async (path, opt) => {
    calls.api.push(path);
    if (path.endsWith("/pif")) calls.pif++;
    if (path.includes("/info")) calls.info++;
    if (opts.api) return await opts.api(path, opt, P);
    return {};
  };
  const $ = id => els[id] || null;
  const toast = (msg, btn, ms) => { calls.toast.push({ msg, btn, ms }); };
  const L = (vi, en) => (opts.lang === "en" ? en : vi);
  const kbHide = () => { calls.kbHide++; };

  const ctx = {
    P, api, localStorage, $, toast, L, kbHide, document,
    TILE: !!opts.TILE,
    PREVIEW: !!opts.PREVIEW,
    Date, Number, String, Array, Object, Promise, RegExp, Error,
    setTimeout, clearTimeout, setInterval, clearInterval,
    console,
  };
  vm.createContext(ctx);
  vm.runInContext(blockSrc, ctx, { filename: "realCompat.js" });

  // Wrap realCompatOpen once to count opens while keeping real behavior
  ctx._onOpen = () => { calls.openCount++; };
  vm.runInContext(
    "realCompatOpen = (function(orig){ return function(item){ _onOpen(item); return orig(item); }; })(realCompatOpen);",
    ctx
  );

  const RC_ = vm.runInContext("RC_", ctx);
  return { ctx, RC_, els, store, calls, P, listeners };
}

(async () => {
  const results = [];
  async function runCase(name, fn) {
    await fn();
    results.push(name);
  }

  // 1. rooted true + cert ok + đúng game -> mở hộp đúng 1 lần, dù gọi 5 lần liền
  await runCase("rooted_true_cert_ok_opens_once_in_5_calls", async () => {
    const env = makeEnv({
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    for (let i = 0; i < 5; i++) await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 1);
    assert.strictEqual(env.calls.pif, 1);
    assert.strictEqual(env.els.rcdlg.hidden, false);
    assert.strictEqual(env.calls.kbHide, 1);
    assert.ok(env.els["rc-t"].textContent.includes("«Realm of Legends»"));
    assert.ok(env.els["rc-h"].textContent.includes("Máy này đã mở khoá hoặc root"));
    assert.strictEqual(env.els["rc-ok"].textContent, "Đã hiểu");
    const saved = env.store["cb_rcert_warn_p1_app.realmoflegends.game"];
    assert.ok(/^\d+$/.test(saved) && Number(saved) > 1e11);
  });

  // 2. rooted false + cert ok -> không mở
  await runCase("rooted_false_cert_ok_no_open", async () => {
    const env = makeEnv({
      api: async path => path.endsWith("/pif") ? { rooted: false } : { cert: { cert: "ok" } },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.els.rcdlg.hidden, true);
    assert.strictEqual(env.calls.pif, 1);
  });

  // 3. rooted lỗi (api ném) + cert ok -> không mở; gọi /pif tối đa 3 lần
  await runCase("rooted_err_cert_ok_max_3_pif", async () => {
    const env = makeEnv({
      api: async path => {
        if (path.endsWith("/pif")) throw new Error("network fail");
        return { cert: { cert: "ok" } };
      },
    });
    for (let i = 0; i < 6; i++) await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.calls.pif, 3);
    assert.strictEqual(env.els.rcdlg.hidden, true);
  });

  // 4. cert "no" + rooted lỗi -> mở
  await runCase("cert_no_rooted_err_opens", async () => {
    const env = makeEnv({
      api: async path => {
        if (path.endsWith("/pif")) throw new Error("timeout");
        return { cert: { cert: "no" } };
      },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 1);
    assert.strictEqual(env.els.rcdlg.hidden, false);
  });

  // 5. game không có trong danh sách -> không mở và KHÔNG gọi /pif
  await runCase("unlisted_game_no_open_no_pif", async () => {
    const env = makeEnv({
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "no" } },
    });
    await env.ctx.realCompatCheckPkg("com.example.other");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.calls.pif, 0);
    assert.strictEqual(env.els.rcdlg.hidden, true);
  });

  // 6. không phải máy thật -> không mở, không gọi /pif
  await runCase("not_real_phone_no_open_no_pif", async () => {
    const env = makeEnv({
      P: { real: false, id: "c1" },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "no" } },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.calls.pif, 0);
  });

  // 7. đổi P.id giữa lúc chờ /pif -> không mở
  await runCase("switch_pid_during_pif_no_open", async () => {
    const env = makeEnv({
      P: { real: true, id: "p1" },
      api: async (path, opt, P) => {
        if (path.endsWith("/pif")) {
          await new Promise(r => setTimeout(r, 15));
          P.id = "p2";
          return { rooted: true };
        }
        return { cert: { cert: "ok" } };
      },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.els.rcdlg.hidden, true);
  });

  // 8a. khoá cũ "1" -> vẫn mở
  await runCase("legacy_key_1_still_opens", async () => {
    const env = makeEnv({
      ls: { "cb_rcert_warn_p1_app.realmoflegends.game": "1" },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 1);
    assert.strictEqual(env.els.rcdlg.hidden, false);
  });

  // 8b. mốc 1 giờ trước -> không mở
  await runCase("ts_1h_ago_no_open", async () => {
    const oneHourAgo = String(Date.now() - 3600 * 1000);
    const env = makeEnv({
      ls: { "cb_rcert_warn_p1_app.realmoflegends.game": oneHourAgo },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 0);
    assert.strictEqual(env.els.rcdlg.hidden, true);
  });

  // 8c. mốc 25 giờ trước -> mở; mốc tương lai & giá trị rác -> mở
  await runCase("ts_25h_ago_and_future_open", async () => {
    const ts25h = String(Date.now() - 25 * 3600 * 1000);
    const env1 = makeEnv({
      ls: { "cb_rcert_warn_p1_app.realmoflegends.game": ts25h },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env1.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env1.calls.openCount, 1);

    const future = String(Date.now() + 3600 * 1000);
    const env2 = makeEnv({
      ls: { "cb_rcert_warn_p1_app.realmoflegends.game": future },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env2.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env2.calls.openCount, 1);

    const env3 = makeEnv({
      ls: { "cb_rcert_warn_p1_app.realmoflegends.game": "not-a-ts" },
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env3.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env3.calls.openCount, 1);
  });

  // 8d. localStorage ném lỗi -> mở đúng 1 lần (nhờ RC_.shown)
  await runCase("localStorage_throws_opens_once", async () => {
    const env = makeEnv({
      lsThrow: true,
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    await env.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(env.calls.openCount, 1);
    assert.strictEqual(env.els.rcdlg.hidden, false);
  });

  // 9. 2 lời gọi song song -> chỉ 1 lượt /pif
  await runCase("concurrent_calls_single_pif", async () => {
    const env = makeEnv({
      api: async path => {
        if (path.endsWith("/pif")) {
          await new Promise(r => setTimeout(r, 30));
          return { rooted: true };
        }
        return { cert: { cert: "ok" } };
      },
    });
    await Promise.all([
      env.ctx.realCompatCheckPkg("app.realmoflegends.game"),
      env.ctx.realCompatCheckPkg("app.realmoflegends.game"),
    ]);
    assert.strictEqual(env.calls.pif, 1);
    assert.strictEqual(env.calls.openCount, 1);
  });

  // 10. tên game chứa <img src=x onerror=1> -> hiện nguyên dạng chữ (không innerHTML)
  await runCase("xss_game_name_rendered_as_plain_text", async () => {
    const env = makeEnv({
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    const xss = "<img src=x onerror=1>";
    env.RC_.list = [{ pkg: "com.xss.game", name: xss, need: "integrity" }];
    await env.ctx.realCompatCheckPkg("com.xss.game");
    assert.strictEqual(env.calls.openCount, 1);
    assert.strictEqual(env.els["rc-t"].textContent, "«" + xss + "» không vào được trên máy này");
  });

  // Bonus: fallback toast khi không có #rcdlg, TILE/PREVIEW thoát sớm, Esc đóng hộp
  await runCase("fallback_toast_and_tile_and_esc", async () => {
    const envNo = makeEnv({
      noDlg: true,
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await envNo.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(envNo.calls.toast.length, 1);
    assert.strictEqual(envNo.calls.toast[0].ms, 9000);

    const envTile = makeEnv({
      TILE: true,
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await envTile.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(envTile.calls.pif, 0);
    assert.strictEqual(envTile.calls.openCount, 0);

    const envEsc = makeEnv({
      api: async path => path.endsWith("/pif") ? { rooted: true } : { cert: { cert: "ok" } },
    });
    await envEsc.ctx.realCompatCheckPkg("app.realmoflegends.game");
    assert.strictEqual(envEsc.els.rcdlg.hidden, false);
    let prev = false, stop = false;
    for (const fn of envEsc.listeners.keydown) {
      fn({ key: "Escape", preventDefault() { prev = true; }, stopPropagation() { stop = true; } });
    }
    assert.strictEqual(envEsc.els.rcdlg.hidden, true);
    assert.strictEqual(prev, true);
    assert.strictEqual(stop, true);
  });

  console.log(JSON.stringify({ ok: true, count: results.length, cases: results }));
})().catch(e => {
  console.error(e && e.stack ? e.stack : String(e));
  process.exit(1);
});
"""


def test_1_node_realcompat_logic():
    block = extract_realcompat_block(PLAY_SRC)
    with tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf_blk, \
         tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False) as tf_run:
        tf_blk.write(block)
        tf_run.write(NODE_HARNESS)
        blk_p, run_p = tf_blk.name, tf_run.name
    try:
        r = subprocess.run(["node", run_p, blk_p], capture_output=True, text=True, timeout=30)
        assert r.returncode == 0, f"Node test thất bại:\nSTDOUT: {r.stdout}\nSTDERR: {r.stderr}"
        data = json.loads(r.stdout.strip().splitlines()[-1])
        assert data.get("ok") is True and data.get("count", 0) >= 13, data
    finally:
        for p in (blk_p, run_p):
            try:
                os.unlink(p)
            except OSError:
                pass


def test_2_static_checks():
    assert re.search(r'const VER = "web-3\.(79|[89]\d|\d{3,})";', PLAY_SRC), "VER phải là web-3.79 trở lên"
    assert "web-3.79 · 21/12 · #51" in PLAY_SRC, "Thiếu chú thích web-3.79 · 21/12 · #51 ở dòng VER"
    m_dlg = re.search(r'<div class="sheet" id="rcdlg"[^>]*>[\s\S]*?</div>\s*</div>', PLAY_SRC)
    assert m_dlg, "Thiếu hộp #rcdlg trong play.html"
    dlg_html = m_dlg.group(0)
    for token in ('role="dialog"', 'aria-modal="true"', 'aria-labelledby="rc-t"', "hidden", "data-noi18n", 'id="rc-t"', 'id="rc-h"', 'id="rc-ok"'):
        assert token in dlg_html, f"#rcdlg thiếu thuộc tính/phần tử: {token}"

    block = extract_realcompat_block(PLAY_SRC)
    assert "innerHTML" not in block, "Khối realCompat KHÔNG được dùng innerHTML"

    # Kiểm tra index.html không đổi so với origin/main
    r = subprocess.run(
        ["git", "-C", ROOT, "show", "origin/main:blueroblox-site/index.html"],
        capture_output=True,
    )
    assert r.returncode == 0, f"git show origin/main:blueroblox-site/index.html lỗi: {r.stderr.decode('utf-8', 'replace')}"
    cur_idx = open(INDEX_P, "rb").read()
    # Chuẩn hoá CRLF/LF phòng git checkout autocrlf nhưng vẫn kiểm nội dung y nguyên
    assert cur_idx.replace(b"\r\n", b"\n") == r.stdout.replace(b"\r\n", b"\n"), "blueroblox-site/index.html bị thay đổi so với origin/main!"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


def test_3_playwright_visual_and_interaction():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("  - Playwright không có trên máy -> bỏ qua")
        return

    os.makedirs(SHOT_DIR, exist_ok=True)
    site_dir = os.path.join(ROOT, "blueroblox-site")
    handler = functools.partial(_QuietHandler, directory=site_dir)
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    port = httpd.server_address[1]
    srv_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    srv_thread.start()

    viewports = [
        ("360x640", 360, 640),
        ("640x360", 640, 360),
        ("1280x800", 1280, 800),
    ]
    url = f"http://127.0.0.1:{port}/play.html"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                for label, vw, vh in viewports:
                    context = browser.new_context(viewport={"width": vw, "height": vh}, locale="vi-VN")
                    page = context.new_page()

                    def _block_ext(route):
                        u = route.request.url
                        if u.startswith(f"http://127.0.0.1:{port}/") or u.startswith("data:") or u.startswith("about:"):
                            route.continue_()
                        else:
                            route.abort()

                    page.route("**/*", _block_ext)
                    page.goto(url, wait_until="domcontentloaded", timeout=15000)

                    for theme in ("light", "dark"):
                        page.evaluate(
                            """(t) => {
                                try { localStorage.setItem("br_theme", t); } catch (e) {}
                                document.documentElement.setAttribute("data-theme", t);
                                realCompatOpen({ pkg: "app.realmoflegends.game", name: "Realm of Legends" });
                            }""",
                            theme,
                        )
                        page.wait_for_selector("#rcdlg:not([hidden])", timeout=5000)

                        box = page.locator("#rcdlg .in").bounding_box()
                        btn = page.locator("#rc-ok").bounding_box()
                        assert box and box["width"] > 0 and box["height"] > 0, f"{label}/{theme}: thiếu kích thước hộp"
                        assert btn and btn["width"] > 0 and btn["height"] > 0, f"{label}/{theme}: thiếu kích thước nút"
                        assert box["x"] >= -1 and box["y"] >= -1, f"{label}/{theme}: hộp tràn trái/trên {box}"
                        assert box["x"] + box["width"] <= vw + 1 and box["y"] + box["height"] <= vh + 1, (
                            f"{label}/{theme}: hộp tràn phải/dưới {box} trong {vw}x{vh}"
                        )
                        assert btn["x"] >= 0 and btn["y"] >= 0, f"{label}/{theme}: nút tràn trái/trên {btn}"
                        assert btn["x"] + btn["width"] <= vw + 1 and btn["y"] + btn["height"] <= vh + 1, (
                            f"{label}/{theme}: nút tràn phải/dưới {btn} trong {vw}x{vh}"
                        )

                        shot_path = os.path.join(SHOT_DIR, f"rcdlg_{label}_{theme}.png")
                        page.screenshot(path=shot_path)

                    # Bấm nút Đã hiểu -> đóng
                    page.locator("#rc-ok").click()
                    assert page.evaluate('document.getElementById("rcdlg").hidden') is True, f"{label}: bấm nút không đóng"

                    # Mở lại rồi bấm Esc -> đóng
                    page.evaluate('realCompatOpen({ pkg: "app.realmoflegends.game", name: "Realm of Legends" })')
                    assert page.evaluate('document.getElementById("rcdlg").hidden') is False
                    page.keyboard.press("Escape")
                    assert page.evaluate('document.getElementById("rcdlg").hidden') is True, f"{label}: bấm Esc không đóng"

                    # Mở lại rồi bấm nền ngoài (góc trên-trái 2,2) -> đóng (ở 640x360 & 1280x800 luôn có nền ngoài hộp)
                    if vw >= 640:
                        page.evaluate('realCompatOpen({ pkg: "app.realmoflegends.game", name: "Realm of Legends" })')
                        page.mouse.click(4, 4)
                        assert page.evaluate('document.getElementById("rcdlg").hidden') is True, f"{label}: bấm nền không đóng"

                    context.close()
            finally:
                browser.close()
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    ok = fail = 0
    for fn in tests:
        try:
            fn()
            ok += 1
            print(f"  ✓ {fn.__name__}")
        except Exception as e:
            fail += 1
            print(f"  ✗ {fn.__name__} :: {e}")
    print(f"\nTổng kết web-3.79 (#51 compat): {ok}/{ok + fail} đạt" + ("" if not fail else f" ({fail} lỗi)"))
    sys.exit(1 if fail else 0)

# -*- coding: utf-8 -*-
"""web-3.0 (30/11) · khách NGOÀI Việt Nam thử đường trung chuyển trước, khách trong nước thử đường thẳng trước (play.html + /api/geo).
   Chrome thật (Playwright), WebSocket giả. python3 winpc/tests/web/test_play_geo.py [play.html]"""
import json, os, subprocess, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PLAY = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "blueroblox-site", "play.html")
GEOJS = os.path.join(os.path.dirname(os.path.abspath(PLAY)), "api", "geo.js")
ORIGIN = "https://cloudblue.test"
OK = FAIL = 0
EP = {"stream": {"ws": "wss://s1.example.test/v2/stream", "wss": "wss://r.example.test/n1/v2/stream"}}
FAKE_WS = """window.__open = {};            // url → mili giây sau thì 'mở' (không có = treo mãi)
window.WebSocket = class { constructor(u) { this.url = u; this.readyState = 0; const ms = Object.entries(window.__open).find(([k]) => u.includes(k));
    if (ms) setTimeout(() => { if (this.readyState === 0) { this.readyState = 1; this.onopen && this.onopen({}); } }, ms[1]); }
  close() { this.readyState = 3; } send() {} };"""


def ck(name, cond, extra=""):
    global OK, FAIL
    if cond: OK += 1; print("  ✓", name)
    else: FAIL += 1; print("  ✗", name, "→", str(extra)[:700])


def page_for(br, html, geo):
    """geo: dict trả về của /api/geo · None = lỗi 500. Trả (page, hits)."""
    ctx = br.new_context(viewport={"width": 1100, "height": 800}, locale="vi-VN"); hits = []
    ctx.add_init_script(FAKE_WS)
    pg = ctx.new_page()

    def route(r):
        u = r.request.url
        if u.split("?")[0] == ORIGIN + "/play.html": return r.fulfill(status=200, content_type="text/html; charset=utf-8", body=html)
        if u.split("?")[0] == ORIGIN + "/api/geo":
            hits.append(u)
            return r.fulfill(status=500, body="x") if geo is None else r.fulfill(status=200, content_type="application/json", body=json.dumps(geo))
        return r.fulfill(status=204, body="")
    pg.route("**/*", route)
    pg.goto(ORIGIN + "/play.html?id=00000000-0000-4000-8000-000000000001", wait_until="load"); pg.wait_for_timeout(400)
    pg.evaluate("() => GEO.ready")
    return pg, hits


CANDS = "ep => buildCands(ep).map(c => [c.k, c.direct, c.hold])"
RACE = """([ep, open]) => new Promise(res => { window.__open = open; const t0 = Date.now(); const c = buildCands(ep);
  race(c, (w) => res([w.k, Date.now() - t0]), () => res(['hỏng', Date.now() - t0])); })"""


def main():
    html = open(PLAY, encoding="utf-8").read()
    out = subprocess.run(["node", "-e", "const f=require(process.argv[1]);const r=[];for(const c of ['VN','vn','US','SG','',undefined,'<x>']){let o,h={};"
                          "f({headers:{'x-vercel-ip-country':c,'x-forwarded-for':'203.0.113.7'}},{setHeader(k,v){h[k]=v},status(){return this},json(x){o=x}});r.push([o,h])}"
                          "console.log(JSON.stringify(r))", GEOJS], capture_output=True, text=True).stdout
    r = json.loads(out or "[]")
    print("1. /api/geo")
    ck("chỉ trả đúng 1 số: VN → 1 · nước khác → 0 · không rõ / lạ → -1; không kèm IP, tên nước hay gì khác; không cho lưu đệm",
       [x[0] for x in r] == [{"vn": 1}, {"vn": 1}, {"vn": 0}, {"vn": 0}, {"vn": -1}, {"vn": -1}, {"vn": -1}] and all(x[1].get("Cache-Control") == "private, no-store" for x in r), out[:300])
    with sync_playwright() as pw:
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome" if os.path.exists("/usr/bin/google-chrome") else None, args=["--no-sandbox"])
        print("2. khách trong nước")
        pg, hits = page_for(br, html, {"vn": 1})
        c = pg.evaluate(CANDS, EP)
        ck("hỏi /api/geo đúng 1 lần; thứ tự như cũ: thẳng trước (được chờ thêm), rồi các đường trung chuyển", len(hits) == 1 and c[0] == ["thẳng", True, True]
           and [x[0] for x in c[1:]] == ["trung chuyển", "trung chuyển 2"] and pg.evaluate("() => GEO.abroad") is False, (hits, c))
        w = pg.evaluate(RACE, [EP, {"s1.example.test": 300}])
        ck("đường trung chuyển mở trước nhưng vẫn CHỜ đường thẳng thêm ~2,5 giây rồi mới dùng (như cũ)", w[0].startswith("trung chuyển") and w[1] >= 2300, w)
        pg.evaluate("() => { P.bad = {}; Object.keys(localStorage).filter(k => /^cb_(wsd_bad|pbad):/.test(k)).forEach(k => localStorage.removeItem(k)); }")
        w = pg.evaluate(RACE, [EP, {"r.example.test": 200, "s1.example.test": 1600}])
        ck("đường thẳng vào được → dùng đường thẳng", w[0] == "thẳng" and w[1] < 1000, w)
        pg.context.close()

        print("3. khách ngoài Việt Nam")
        pg, hits = page_for(br, html, {"vn": 0})
        c = pg.evaluate(CANDS, EP)
        ck("thứ tự đổi: các đường trung chuyển TRƯỚC, đường thẳng sau cùng (dự phòng, không được chờ thêm)", [x[0] for x in c] == ["trung chuyển", "trung chuyển 2", "thẳng"]
           and c[-1] == ["thẳng", True, False] and pg.evaluate("() => GEO.abroad") is True, c)
        w = pg.evaluate(RACE, [EP, {"s1.example.test": 300}])
        ck("đường trung chuyển mở là dùng NGAY (không chờ đường thẳng)", w[0] == "trung chuyển" and w[1] < 1200, w)
        pg.evaluate("() => { P.bad = {}; Object.keys(localStorage).filter(k => /^cb_(wsd_bad|pbad):/.test(k)).forEach(k => localStorage.removeItem(k)); }")
        w = pg.evaluate(RACE, [EP, {"r.example.test": 100}])
        ck("các đường trung chuyển đều không vào → vẫn tự sang đường thẳng", w[0] == "thẳng", w)
        c2 = pg.evaluate(CANDS, {"stream": {"wss": EP["stream"]["wss"]}})
        ck("máy chủ không có đường trung chuyển → vẫn đi đường thẳng như thường", c2 == [["thẳng", True, True]], c2)
        ck("không ghi chú gì về nước / nhà cung cấp cho khách (dòng 'đường:' không kèm lý do khi đổi thứ tự)",
           pg.evaluate("""ep => { P.bad = {}; const c = buildCands(ep); P.cands = c; const x = c[0], d = c.find(y => y.direct); return x.direct || !d || !d.hold ? (x.direct || d ? '' : 'x') : 'y'; }""", EP) == "")
        # nhớ 12 giờ: tải lại trang không hỏi lại
        n = len(hits); pg.reload(wait_until="load"); pg.wait_for_timeout(400); pg.evaluate("() => GEO.ready")
        ck("kết quả được nhớ trên máy khách (12 giờ): tải lại trang không hỏi /api/geo nữa, vẫn đúng thứ tự", len(hits) == n and pg.evaluate("() => GEO.abroad") is True
           and json.loads(pg.evaluate("() => localStorage.getItem('cb_geo')")).get("vn") == 0, hits)
        pg.context.close()

        print("4. không rõ nước")
        for name, geo in (("máy chủ web lỗi (500)", None), ("trả -1 (không rõ)", {"vn": -1})):
            pg, hits = page_for(br, html, geo)
            c = pg.evaluate(CANDS, EP)
            ck(f"{name} → coi như trong nước (thẳng trước), không nhớ kết quả, lần sau hỏi lại", c[0] == ["thẳng", True, True] and pg.evaluate("() => localStorage.getItem('cb_geo')") is None
               and pg.evaluate("() => GEO.known") is False, c)
            pg.context.close()
        ck("lượt mở máy đầu tiên chờ tối đa 1,5 giây để biết trong / ngoài nước rồi mới chọn đường", "if (!GEO.known) { await GEO.ready; if (!mine()) return; }" in html
           and 'timed(fetch("/api/geo", { cache: "no-store" })' in html and ", 1500)" in html and 'const VER = "web-3.0"' in html)
        br.close()
    print(f"\n{OK}/{OK + FAIL} đạt")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()

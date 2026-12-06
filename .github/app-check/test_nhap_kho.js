// Kiểm phần Nhập kho của blueroblox-site/index.html (06/12 web-3.31) — chạy code THẬT trích từ file, giả lập trang + máy chủ Supabase. Chạy: node .github/app-check/test_nhap_kho.js
const fs = require("fs"), path = require("path"), crypto = require("crypto");
const H = fs.readFileSync(path.join(__dirname, "..", "..", "blueroblox-site", "index.html"), "utf8");
const a = H.indexOf("let skFile = [], skNames = [], skBad = 0;"), b = H.indexOf("let clearArm = false;", a);
if (a < 0 || b < 0) throw new Error("không tìm thấy đoạn nhập kho");
const CODE = H.slice(a, b);
const BS = String.fromCharCode(92);
let pass = 0, fail = 0;
const ok = (c, m) => { if (c) { pass++; console.log("  ĐẠT  " + m); } else { fail++; console.log("  HỎNG " + m); } };

/* ---------- máy chủ giả: làm y như SQL v87 / bản cũ ---------- */
function makeServer(opt) {
  const S = { v87: opt.v87, free: new Set(opt.free || []), sold: new Set(opt.sold || []), calls: 0, maxLines: 0, maxBytes: 0, nul: 0 };
  const clean = l => l.replace(/[\x01-\x08\x0B\x0C\x0E-\x1F\x7F\u00a0\u200b-\u200d\u2060\ufeff]/g, "").replace(/^[ \t]+|[ \t]+$/g, "");
  const key = d => /^[A-Za-z0-9_]{3,20}:[^:]*:/.test(d) ? d.split(":")[0].toLowerCase() : null;
  const keysOf = set => { const k = new Set(); for (const d of set) { const x = key(d); if (x) k.add(x); } return k; };
  function add(lines) {
    if (lines.includes("\u0000")) { S.nul++; return { error: { code: "22P05", message: "unsupported Unicode escape sequence" } }; }
    const ls = lines.replace(/\r\n|\r/g, "\n").split("\n").map(clean).filter(Boolean);
    const sk = keysOf(S.sold), fk = keysOf(S.free), seenD = new Set(), seenK = new Set();
    let n = 0, bad = 0, file = 0, sold = 0, have = 0;
    for (const d of ls) {
      if (d.includes("\ufffd") || d.length > 20000) { bad++; continue; }
      const k = key(d);
      if (seenD.has(d) || (k && seenK.has(k))) { file++; continue; }
      seenD.add(d); if (k) seenK.add(k);
      if (S.sold.has(d) || (S.v87 && k && sk.has(k))) { sold++; continue; }
      if (S.free.has(d) || (S.v87 && k && fk.has(k))) { have++; continue; }
      S.free.add(d); n++;
    }
    return { n, lines: ls.length, bad, dup_file: file, dup_sold: sold, dup_have: have, v: 87 };
  }
  S.sb = {
    rpc(name, args) {
      const run = async () => {
        S.calls++;
        if (name === "admin_add_stock2" && !S.v87) return { data: null, error: { code: "PGRST202", message: "Could not find the function" } };
        if (name === "admin_stock_guard") return S.v87 ? { data: { over: 0, dup: 0, dup_kho: 0, bu: 0, thieu: 0, err: null, free: S.free.size, old_dup: 6392, log: [] }, error: null } : { data: null, error: { code: "PGRST202", message: "Could not find" } };
        const nl = args.p_lines.split("\n").length; S.maxLines = Math.max(S.maxLines, nl); S.maxBytes = Math.max(S.maxBytes, args.p_lines.length);
        const r = add(args.p_lines);
        if (r.error) return { data: null, error: r.error };
        return { data: name === "admin_add_stock2" ? r : r.n, error: null };
      };
      return { then: (res, rej) => run().then(res, rej), abortSignal: () => run() };   // giống supabase-js: await thẳng hoặc .abortSignal()
    },
    from() { const q = { select: () => q, eq: () => q, abortSignal: () => q, maybeSingle: async () => ({ data: { stock: S.free.size }, error: null }) }; return q; },
  };
  return S;
}

/* ---------- trang giả ---------- */
function makePage(S) {
  const els = {};
  const el = id => els[id] || (els[id] = { id, value: "", textContent: "", innerHTML: "", hidden: false, files: [], onclick: null, onchange: null, oninput: null });
  const G = {
    $: el, sb: S.sb, stockFor: "pid-1", P: [{ id: "pid-1", name: "ACCOUNT ROBLOX", stock: 0 }],
    busy: (btn, fn) => fn(), toast: m => { G.lastToast = m; }, show: () => {}, esc: s => String(s),
    errMsg: e => (e && (e.message || e.code)) || String(e), loadProducts: async () => { G.P[0].stock = S.free.size; },
    vsSnap: () => null, vsAfterImport: async () => "", vsStockInfo: () => {}, lastToast: "",
  };
  const names = Object.keys(G);
  const fn = new Function(...names, CODE + "\n;return { get skFile(){return skFile}, set skFile(v){skFile=v}, get skNames(){return skNames}, get skBad(){return skBad}, skRead, skSplit, skClean, skCount, SK_MAX };");
  const api = fn(...names.map(k => G[k]));
  // gán lại setTimeout nhanh cho skWait (SK_PAUSE 150ms × hàng trăm đợt)
  return { G, els, api };
}
const fileOf = (bytes) => ({ name: "acc.txt", arrayBuffer: async () => bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) });
const u16le = (s, bom) => { const b = Buffer.from(s, "utf16le"); return bom ? Buffer.concat([Buffer.from([0xFF, 0xFE]), b]) : b; };
const u16be = (s) => { const b = Buffer.from(s, "utf16le"); for (let i = 0; i + 1 < b.length; i += 2) { const t = b[i]; b[i] = b[i + 1]; b[i + 1] = t; } return Buffer.concat([Buffer.from([0xFE, 0xFF]), b]); };
const acc = i => `user_${String(i).padStart(6, "0")}:Pw${i}x:` + crypto.createHash("sha256").update("c" + i).digest("hex").repeat(18) + "|_|WARNING:-DO-NOT-SHARE";
const waitIdle = async (G) => { /* hàm nút đã await xong khi trả về */ };

(async () => {
  global.setTimeout = ((orig) => (f, ms, ...r) => orig(f, Math.min(ms || 0, 1), ...r))(setTimeout);   // chạy nhanh

  console.log("1. Đọc file đúng mã chữ");
  {
    const S = makeServer({ v87: true }); const { api } = makePage(S);
    const txt = "abc_1:p:x|y|z\r\nabc_2:p:x|y|z\r\n\r\n  abc_3:p:x|y|z  \n";
    for (const [nm, bytes, want] of [
      ["UTF-16 LE có BOM", u16le(txt, true), "utf-16le"], ["UTF-16 LE không BOM", u16le(txt, false), "utf-16le"], ["UTF-16 BE có BOM", u16be(txt), "utf-16be"],
      ["UTF-8 có BOM", Buffer.concat([Buffer.from([0xEF, 0xBB, 0xBF]), Buffer.from(txt)]), "utf-8"], ["UTF-8", Buffer.from(txt), "utf-8"],
      ["ANSI (byte 0xE0 lẻ)", Buffer.concat([Buffer.from(txt), Buffer.from([0x61, 0x62, 0x63, 0x5f, 0x34, 0x3a, 0x70, 0xE0, 0x3a, 0x78, 0x0a])]), "ANSI"],
    ]) {
      const { t, enc } = await api.skRead(fileOf(bytes)); const ls = api.skSplit(t, { n: 0 });
      ok(enc === want && ls[0] === "abc_1:p:x|y|z" && ls[2] === "abc_3:p:x|y|z" && !ls.some(l => /[\u0000\ufeff]/.test(l)), `${nm}: mã ${enc}, ${ls.length} dòng sạch`);
    }
    const bad = { n: 0 };
    const ls = api.skSplit("a:b:c\u200b\r\ufeffd:e:f\u0000\rg:h\ufffdi\n\ud800x:y:z\u2028k:l:m\u00a0", bad);
    ok(JSON.stringify(ls) === JSON.stringify(["a:b:c", "d:e:f", "x:y:z", "k:l:m"]) && bad.n === 1, "dán tay: bỏ ký tự vô hình / ký tự 0 / nửa ký tự, tách \\r và U+2028, 1 dòng hỏng mã chữ → " + JSON.stringify(ls));
  }

  console.log("2. File UTF-16 6.435 dòng như ảnh chụp: trước đây lỗi dòng 1 · nay vào đủ, loại hàng khách đã mua");
  {
    const lines = []; for (let i = 0; i < 6435; i++) lines.push(acc(i));
    const sold = lines.slice(0, 1977), free = lines.slice(1977, 4009);          // giống 10:09: 4.009 dòng đã vào, 1.977 đã giao cho 4 đơn chờ
    const fileTxt = lines.concat(lines.slice(100, 110)).join("\r\n") + "\r\n"; // + 10 dòng lặp trong file
    const S = makeServer({ v87: true, sold, free }); const { G, els, api } = makePage(S);
    els["sk-file"].files = [fileOf(u16le(fileTxt, true))];
    await els["sk-file"].onchange();
    ok(api.skFile.length === 6445 && !api.skFile.some(l => l.includes("\u0000")), "đọc file UTF-16: 6.445 dòng, không còn ký tự 0");
    await els["sk-save"].onclick();
    ok(S.nul === 0, "máy chủ không nhận ký tự 0 nào (hết lỗi unsupported Unicode escape)");
    ok(S.free.size === 2032 + 2426, `thêm đúng 2.426 dòng mới (kho ${S.free.size})`);
    ok(/Đã thêm 2\.426 tài khoản/.test(G.lastToast) && /1\.977 khách đã mua/.test(G.lastToast) && /2\.032 đang có sẵn/.test(G.lastToast) && /10 trùng nhau trong file/.test(G.lastToast), "báo: " + G.lastToast);
    ok(/không có sai sót/.test(G.lastToast), "nhập xong tự quét giao nhầm");
    ok(S.maxBytes <= 300000 + 2000, `mỗi đợt ≤ 300.000 ký tự (lớn nhất ${S.maxBytes})`);
    for (const d of sold) if (S.free.has(d)) { ok(false, "hàng khách đã mua lọt vào kho"); break; }
  }

  console.log("3. 25.000 dòng: nhập 20.000, giữ 5.000 trong ô");
  {
    const lines = []; for (let i = 0; i < 25000; i++) lines.push(acc(100000 + i));
    const S = makeServer({ v87: true }); const { G, els, api } = makePage(S);
    els["sk-file"].files = [fileOf(Buffer.from(lines.join("\n")))];
    await els["sk-file"].onchange();
    await els["sk-save"].onclick();
    ok(S.free.size === 20000 && api.skFile.length === 5000 && api.skFile[0] === lines[20000], `lần 1: kho ${S.free.size}, còn giữ ${api.skFile.length}`);
    ok(/Còn 5\.000 dòng/.test(G.lastToast), "báo còn dòng: " + G.lastToast.slice(-110));
    await els["sk-save"].onclick();
    ok(S.free.size === 25000 && api.skFile.length === 0, `lần 2: kho ${S.free.size}, còn giữ ${api.skFile.length}`);
  }

  console.log("4. Máy chủ CHƯA chạy SQL v87 → tự dùng hàm cũ, vẫn nhập được");
  {
    const lines = []; for (let i = 0; i < 1200; i++) lines.push(acc(300000 + i));
    const S = makeServer({ v87: false, sold: lines.slice(0, 200) }); const { G, els, api } = makePage(S);
    els["sk-file"].files = [fileOf(u16le(lines.join("\r\n"), false))];
    await els["sk-file"].onchange();
    await els["sk-save"].onclick();
    ok(S.free.size === 1000, `kho ${S.free.size} (bỏ 200 đã bán)`);
    ok(/Đã thêm 1\.000 tài khoản/.test(G.lastToast) && /200 dòng trùng/.test(G.lastToast), "báo: " + G.lastToast);
    els["sk-guard"].onclick && await els["sk-guard"].onclick();
    ok(/SQL v87/.test(els["sk-gres"].innerHTML), "nút Quét báo cần chạy SQL v87: " + els["sk-gres"].innerHTML);
  }

  console.log("5. Nút 🛡️ Quét trùng & thu hồi (đã có v87)");
  {
    const S = makeServer({ v87: true, free: ["a_b1:x:y"] }); const { els } = makePage(S);
    await els["sk-guard"].onclick();
    ok(/không có sai sót/.test(els["sk-gres"].innerHTML) && /6\.392/.test(els["sk-gres"].innerHTML), "kết quả: " + els["sk-gres"].innerHTML.replace(/<[^>]+>/g, "").slice(0, 200));
  }

  console.log(`\nKẾT QUẢ: ${pass} đạt · ${fail} hỏng`);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.error("LỖI", e); process.exit(2); });

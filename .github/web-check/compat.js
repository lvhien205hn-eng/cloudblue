// 07/12 · Quét cú pháp JS quá mới cho Safari / iPhone cũ trong mọi khối <script> nội tuyến (lỗi cú pháp = chết cả khối: không tải sản phẩm, không đăng nhập)
//   node compat.js safari14 blueroblox-site/index.html ...   (cần: npm i esbuild)
const fs = require("fs"), esbuild = require("esbuild");
const [target, ...files] = process.argv.slice(2);
let bad = 0, blocks = 0;
for (const f of files) {
  const s = fs.readFileSync(f, "utf8");
  const list = /\.js$/i.test(f) ? [{ attrs: "", code: s, line: 1 }] : [];
  if (!/\.js$/i.test(f)) {
    const re = /<script\b([^>]*)>([\s\S]*?)<\/script>/gi;
    let m;
    while ((m = re.exec(s))) {
      const attrs = m[1], code = m[2];
      if (/\bsrc=/.test(attrs) || !code.trim()) continue;
      if (/type=["']?(application\/(ld\+)?json|text\/(template|html|plain)|importmap)/i.test(attrs)) continue;
      list.push({ attrs, code, line: s.slice(0, m.index).split("\n").length });
    }
  }
  for (const item of list) {
    const { attrs, code, line } = item;
    if (!code.trim()) continue;
    blocks++;
    try {
      const r = esbuild.transformSync(code, { target, loader: "js", format: /type=["']?module/.test(attrs) ? "esm" : undefined, logLevel: "silent" });
      for (const w of r.warnings) { bad++; console.log(`${f}:${line + (w.location ? w.location.line - 1 : 0)} CẢNH BÁO ${w.text}`); }
      // esbuild tự hạ regex không hỗ trợ thành new RegExp(...) → vẫn chết lúc chạy trên Safari cũ: bắt bằng so sánh
      const lowered = (r.code.match(/new RegExp\(/g) || []).length - (code.match(/new RegExp\(/g) || []).length;
      if (lowered > 0) { bad++; console.log(`${f}:${line} REGEX QUÁ MỚI (esbuild phải đổi ${lowered} regex sang new RegExp)`); }
    } catch (e) {
      for (const er of e.errors || [{ text: String(e) }]) { bad++; console.log(`${f}:${line + (er.location ? er.location.line - 1 : 0)} LỖI ${er.text}`); }
    }
  }
}
console.log(`khối script: ${blocks} · vấn đề: ${bad}`);
process.exit(bad ? 1 : 0);

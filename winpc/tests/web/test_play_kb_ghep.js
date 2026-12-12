// 12/12f (web-3.52) · #119: ô gõ ẩn của play.html khi bộ gõ đang GHÉP chữ (Gboard Telex / VNI, gợi ý, bộ gõ Trung · Nhật…).
// Lấy đúng đoạn mã ô gõ trong play.html, chạy với ô giả + "ô chữ trong máy" giả (áp phím xoá / chữ gõ) → chữ trong máy phải đúng chữ khách thấy.
// Chạy: node winpc/tests/web/test_play_kb_ghep.js [đường dẫn play.html]   (mặc định blueroblox-site/play.html)
"use strict";
const fs = require("fs"), path = require("path");
const ROOT = path.resolve(__dirname, "..", "..", "..");
const FILE = process.argv[2] || path.join(ROOT, "blueroblox-site", "play.html");
const SRC = fs.readFileSync(FILE, "utf8").replace(/\r\n/g, "\n");
let OK = 0, FAIL = 0;
const ck = (name, cond, extra) => { if (cond) { OK++; console.log("  ✓", name); } else { FAIL++; console.log("  ✗", name, "→", extra === undefined ? "" : JSON.stringify(extra)); } };

// đoạn mã: từ khai báo SENT tới hết bộ nghe "input" của ô gõ
const a = SRC.indexOf('const kb = $("kb"), SENT = ');
if (a < 0) { console.log("  ✗ không thấy đoạn mã ô gõ"); process.exit(1); }
const NL = String.fromCharCode(10);
const lineAt = i => SRC.slice(i, SRC.indexOf(NL, i) + 1);
const kbDecl = lineAt(a) + lineAt(SRC.indexOf("let kbPrev", a));
const pasteEnd = SRC.indexOf(NL + "});", SRC.indexOf('kb.addEventListener("paste"', a)) + 4;
const handler = SRC.slice(pasteEnd, SRC.indexOf('document.addEventListener("keydown"', pasteEnd));

function make() {
  const L = {}, ops = [];
  const kb = { value: "", addEventListener: (t, f) => { (L[t] = L[t] || []).push(f); } };
  const env = new Function("$", "key", "typeText", "setTimeout",
    kbDecl + handler + "\nreturn { get prev() { return kbPrev; }, set prev(v) { kbPrev = v; }, SENT };");
  const timers = [];
  const api = env(() => kb, code => ops.push(code === 67 ? "DEL" : code === 66 ? "ENTER" : "K" + code), s => { if (s) ops.push("T:" + s); }, f => timers.push(f));
  kb.value = api.SENT;
  const fire = (t, ev) => (L[t] || []).forEach(f => f(ev || {}));
  const flush = () => { while (timers.length) timers.shift()(); };
  return { kb, ops, api, fire, flush, L };
}
// ô chữ trong máy giả: áp ops lên chữ có sẵn (con trỏ cuối)
function cloud(start, ops) {
  let t = [...start];
  for (const o of ops) { if (o === "DEL") t.pop(); else if (o === "ENTER") t.push("\n"); else if (o.startsWith("T:")) t.push(...o.slice(2)); }
  return t.join("");
}
const SENT = "​​";

console.log("1. Gõ tiếng Việt Telex (Gboard ghép chữ)");
{
  const k = make(); k.fire("compositionstart");
  for (const v of ["m", "ma", "mà"]) { k.kb.value = SENT + v; k.fire("input", { isComposing: true, inputType: "insertCompositionText" }); }
  k.fire("compositionend"); k.flush();
  ck("'maf' → máy có 'mà' (m · a · xoá · à)", cloud("", k.ops) === "mà", k.ops);
}
console.log("2. Bộ gõ thay cả từ KÈM ký tự giữ chỗ (vùng ghép ăn cả 2 ký tự giữ chỗ)");
{
  const k = make(); k.fire("compositionstart");
  k.kb.value = SENT + "m"; k.fire("input", { isComposing: true }); k.kb.value = SENT + "ma"; k.fire("input", { isComposing: true });
  k.kb.value = "mà"; k.fire("input", { isComposing: true });            // bộ gõ thay "​​ma" bằng "mà"
  k.fire("compositionend"); k.flush();
  ck("chữ có sẵn trong máy 'Chào ' + gõ 'ma' → 'mà' không xoá dư → 'Chào mà'", cloud("Chào ", k.ops) === "Chào mà", { ops: k.ops, got: cloud("Chào ", k.ops) });
  ck("ghép xong → ô gõ đặt lại về ký tự giữ chỗ", k.kb.value === SENT && k.api.prev === SENT, k.kb.value);
}
console.log("3. Xoá cả từ (vuốt phím xoá / Ctrl+Backspace) khi ô gõ còn 'ab'");
{
  const k = make();
  k.kb.value = SENT + "ab"; k.fire("input", { inputType: "insertText" });
  k.kb.value = ""; k.fire("input", { inputType: "deleteWordBackward" });
  ck("máy 'xin ' + 'ab' → xoá từ → còn 'xin ' (không xoá dư 2 chữ)", cloud("xin ", k.ops) === "xin ", { ops: k.ops, got: cloud("xin ", k.ops) });
}
console.log("4. Bấm xoá trên ô gõ trống (xoá chữ có sẵn trong máy)");
{
  const k = make();
  k.kb.value = "​"; k.fire("input", { inputType: "deleteContentBackward" });
  ck("1 lần xoá → 1 phím xoá trong máy, ô đặt lại", k.ops.join() === "DEL" && k.kb.value === SENT, k.ops);
  k.kb.value = "​"; k.fire("input", { inputType: "deleteContentBackward" });
  ck("xoá tiếp → thêm 1 phím xoá", k.ops.join() === "DEL,DEL", k.ops);
}
console.log("5. Câu dài > 48 ký tự: KHÔNG đặt lại giữa lúc đang ghép chữ");
{
  const k = make();
  const long = "Hôm nay trời đẹp quá các bạn ơi mình đi chơi không nhé";
  let typed = "";
  for (const w of long.split(" ")) {
    k.fire("compositionstart");
    for (let j = 1; j <= w.length; j++) { k.kb.value = SENT + typed + w.slice(0, j); k.fire("input", { isComposing: true }); }
    k.fire("compositionend"); k.flush();
    typed = k.kb.value === SENT ? "" : typed + w;                         // ô gõ đặt lại → gõ tiếp từ đầu
    k.kb.value = (k.kb.value === SENT ? SENT : SENT + typed) + " "; typed += " "; k.fire("input", { inputType: "insertText" });
    if (k.kb.value === SENT) typed = "";
  }
  ck("gõ hết câu → chữ trong máy đúng nguyên câu", cloud("", k.ops) === long + " ", { got: cloud("", k.ops) });
}
{
  const k = make(); k.fire("compositionstart");
  const w = "x".repeat(60);
  let resetMid = false;
  for (let j = 1; j <= w.length; j++) { k.kb.value = SENT + w.slice(0, j); k.fire("input", { isComposing: true }); if (k.kb.value === SENT) resetMid = true; }
  ck("đang ghép 60 ký tự liền → ô gõ KHÔNG bị đặt lại giữa chừng", !resetMid);
  k.fire("compositionend"); k.flush();
  ck("ghép xong → đặt lại, máy có đủ 60 ký tự", k.kb.value === SENT && cloud("", k.ops) === w, cloud("", k.ops).length);
}
console.log("6. Bộ gõ Trung (pinyin) / Nhật");
{
  const k = make(); k.fire("compositionstart");
  for (const v of ["n", "ni", "nih", "niha", "nihao"]) { k.kb.value = SENT + v; k.fire("input", { isComposing: true }); }
  k.kb.value = SENT + "你好"; k.fire("input", { isComposing: true });
  k.fire("compositionend"); k.flush();
  ck("'nihao' → chọn '你好' → máy có '你好'", cloud("", k.ops) === "你好", k.ops);
}
{
  const k = make(); k.fire("compositionstart");
  for (const v of ["k", "か", "かn", "かん", "かんj", "かんじ"]) { k.kb.value = SENT + v; k.fire("input", { isComposing: true }); }
  k.kb.value = SENT + "漢字"; k.fire("input", { isComposing: true }); k.fire("compositionend"); k.flush();
  ck("Nhật 'kanji' → '漢字' → máy có '漢字'", cloud("", k.ops) === "漢字", k.ops);
}
console.log("7. Enter / dán / gợi ý");
{
  const k = make();
  k.kb.value = SENT + "ok\n"; k.fire("input", { inputType: "insertLineBreak" });
  ck("Enter → chữ + phím Enter, ô đặt lại", k.ops.join() === "T:ok,ENTER" && k.kb.value === SENT, k.ops);
  k.kb.value = SENT + "đi"; k.fire("input", { inputType: "insertText" });
  k.kb.value = SENT + "đi chơi "; k.fire("input", { inputType: "insertReplacementText" });
  ck("chọn gợi ý 'đi chơi ' → máy 'đi chơi '", cloud("", k.ops.slice(2)) === "đi chơi ", k.ops);
}

console.log(`\n== ${OK} đạt, ${FAIL} lỗi ==`);
process.exit(FAIL ? 1 : 0);

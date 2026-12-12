// 12/12a (#111) · Thử thư nhắc KHÁCH trong blueroblox-site/api/vps-expiry-cron.js bằng Node, thay ./_lib bằng bản giả (không gọi mạng thật).
//   node test_api_expiry_mail.js <đường dẫn tới vps-expiry-cron.js>
const fs = require("fs"), os = require("os"), path = require("path");
const src = process.argv[2];
if (!src || !fs.existsSync(src)) { console.error("Cách dùng: node test_api_expiry_mail.js <vps-expiry-cron.js>"); process.exit(2); }
const dir = fs.mkdtempSync(path.join(os.tmpdir(), "xmail-"));
fs.copyFileSync(src, path.join(dir, "vps-expiry-cron.js"));
fs.writeFileSync(path.join(dir, "_lib.js"), `
const F = () => global.__F;                    // mỗi phép thử thay global.__F mới → luôn đọc lại
module.exports = {
  sb: async (p, opt) => { F().sb.push([p, opt || null]); for (const [re, fn] of F().onSb) if (re.test(p)) return fn(p, opt); throw new Error(p + " 404 not found"); },
  tg: async text => { F().tg.push(text); return { ok: true }; },
  mail: async (to, subject, html) => { F().mail.push([to, subject, html]); return F().onMail(to); },
  esc: s => String(s ?? "").replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c])),
  whoAmI: async () => null,
  same: (a, b) => { const x = String(a ?? ""), y = String(b ?? ""); return x.length > 0 && x === y; },
};`);
// Không cho gọi mạng thật (phần kiểm VPS trung chuyển có fetch tới máy ngoài)
global.fetch = async () => { const e = new Error("offline"); e.name = "AbortError"; throw e; };
// Gom mọi dòng log để kiểm không lộ địa chỉ thư / khoá
const LOGS = [];
for (const k of ["log", "error", "warn", "info"]) { const o = console[k].bind(console); console[k] = (...a) => { LOGS.push(a.map(x => String(x && x.stack || x)).join(" ")); if (k === "log") o(...a); }; }

let OK = 0, FAIL = 0;
const ck = (name, cond, extra) => { if (cond) { OK++; console.log("  ✓", name); } else { FAIL++; console.log("  ✗", name, "→", JSON.stringify(extra === undefined ? null : extra).slice(0, 900)); } };
const H = 3600000, NOW = () => Date.now(), iso = ms => new Date(NOW() + ms).toISOString();
function reset(env, data) {
  for (const k of ["RESEND_API_KEY", "CRON_SECRET", "EXP_MAIL_GAP_MS"]) delete process.env[k];
  Object.assign(process.env, { CRON_SECRET: "sec", EXP_MAIL_GAP_MS: "0" }, env || {});
  const d = Object.assign({ warn: [], expd: [], cps: [], vps: [], prof: [] }, data || {});
  global.__F = {
    sb: [], tg: [], mail: [], onMail: () => ({ id: "m" + Math.random() }),
    onSb: [
      [/^\/rest\/v1\/vps_machines\?select=id,machine_name,expires_at,user_id,product_name,profiles\(username\).*notified_warn=eq\.false/, () => d.warn],
      [/^\/rest\/v1\/vps_machines\?select=id,machine_name,expires_at,user_id,product_name,profiles\(username\).*notified_exp=eq\.false/, () => d.expd],
      [/^\/rest\/v1\/vps_machines\?id=in\./, () => null],
      [/^\/rest\/v1\/settings\?/, () => []],
      [/^\/rest\/v1\/cloud_nodes\?/, () => []],
      [/^\/rest\/v1\/cloud_phones\?/, () => (typeof d.cps === "function" ? d.cps() : d.cps)],
      [/^\/rest\/v1\/vps_machines\?select=id,machine_name,expires_at,user_id,product_name&status=eq\.active&expires_at=gt\./, () => (typeof d.vps === "function" ? d.vps() : d.vps)],
      [/^\/rest\/v1\/profiles\?select=id,email,username,locked&id=in\./, (p) => (typeof d.prof === "function" ? d.prof(p) : d.prof)],
    ],
  };
  return global.__F;
}
async function call(req) {
  const h = require(path.join(dir, "vps-expiry-cron.js"));
  const out = { status: 0, json: null };
  const res = { status(c) { out.status = c; return res; }, json(j) { out.json = j; return res; } };
  await h(Object.assign({ method: "GET", headers: { authorization: "Bearer sec" }, query: {} }, req || {}), res);
  return out;
}
const cpQ = F => F.sb.map(x => x[0]).filter(p => p.startsWith("/rest/v1/cloud_phones?"));
const prQ = F => F.sb.map(x => x[0]).filter(p => p.startsWith("/rest/v1/profiles?"));

(async () => {
  console.log("1. Bảo vệ + chưa cấu hình gửi thư");
  let F = reset(), r = await call({ headers: {} });
  ck("không có CRON_SECRET đúng → 401, không đọc gì", r.status === 401 && F.sb.length === 0 && F.mail.length === 0, r);
  F = reset({}, { cps: [{ id: "c1", user_id: "u1", name: "A", expires_at: iso(5 * H), status: "active" }], prof: [{ id: "u1", email: "a@x.test" }] });
  r = await call();
  ck("chưa đặt RESEND_API_KEY → bỏ qua êm: không đọc cloud_phones/profiles, không gửi thư, vẫn 200", r.status === 200 && r.json.ok === true && JSON.stringify(r.json.mail) === '{"off":true}' && cpQ(F).length === 0 && prQ(F).length === 0 && F.mail.length === 0, [r, F.sb.map(x => x[0])]);
  ck("phần Telegram cũ vẫn chạy (kiểm VPS trung chuyển báo không trả lời)", F.tg.length === 1 && /VPS TRUNG CHUYỂN/.test(F.tg[0]), F.tg);

  console.log("2. Gửi thư: gộp 1 thư / khách, đúng máy, đúng thứ tự");
  const cps = [
    { id: "c-a1", user_id: "u1", name: "Máy <b>01</b>", android: "12", expires_at: iso(5 * H), status: "active" },
    { id: "c-a2", user_id: "u1", name: "S10 & bạn", real_device: true, expires_at: iso(30 * H), status: "active" },
    { id: "c-b1", user_id: "u2", name: "", expires_at: iso(40 * H), status: "active" },
    { id: "c-c1", user_id: "u3", name: "Bị khoá", locked: true, expires_at: iso(10 * H), status: "active" },
    { id: "c-d1", user_id: "u4", name: "Miễn phí", is_free: true, expires_at: iso(10 * H), status: "active" },
  ];
  const vps = [{ id: "v-1", user_id: "u1", machine_name: "VPS-01", product_name: "GTX 1080", expires_at: iso(20 * H) }];
  const prof = [{ id: "u1", email: "an@khach.test", username: "an<script>" }, { id: "u2", email: "binh@khach.test", username: "binh" },
    { id: "u3", email: "c@khach.test" }, { id: "u4", email: "d@khach.test" }];
  F = reset({ RESEND_API_KEY: "re_test_key" }, { warn: [{ id: 9, machine_name: "VPS-09", expires_at: iso(20 * H), user_id: "u9", profiles: { username: "chin" } }], cps, vps, prof });
  r = await call();
  const q = cpQ(F)[0] || "";
  const m1 = /expires_at=gt\.([^&]+)&expires_at=lte\.([^&]+)/.exec(q);
  const win = m1 ? (new Date(m1[2]) - new Date(m1[1])) / H : -1;
  ck("đọc cloud_phones: đang chạy, không miễn phí, hết hạn trong đúng 48 giờ tới, xếp theo hạn", /status=eq\.active/.test(q) && /is_free=not\.is\.true/.test(q) && Math.abs(win - 48) < 0.01 && /order=expires_at/.test(q) && Math.abs(new Date(m1[1]) - Date.now()) < 60000, [q, win]);
  ck("đọc VPS GPU (vps_machines) cùng cửa sổ 48 giờ", F.sb.some(x => /^\/rest\/v1\/vps_machines\?select=id,machine_name,expires_at,user_id,product_name&status=eq\.active&expires_at=gt\..+&expires_at=lte\./.test(x[0])), F.sb.map(x => x[0]));
  ck("đúng 2 thư: khách u1 (máy hết hạn sớm nhất) trước, rồi u2; máy bị khoá / miễn phí không được nhắc", F.mail.length === 2 && F.mail[0][0] === "an@khach.test" && F.mail[1][0] === "binh@khach.test", F.mail.map(x => x[0]));
  ck("hỏi hồ sơ 1 lần, chỉ các khách cần nhắc", prQ(F).length === 1 && /id=in\.\(u1,u2\)$/.test(prQ(F)[0]), prQ(F));
  const t1 = (F.mail[0] || [])[2] || "", t2 = (F.mail[1] || [])[2] || "";
  ck("tiêu đề đúng", F.mail.every(x => x[1] === "[CloudBlue] Máy của bạn sắp hết hạn"), F.mail.map(x => x[1]));
  const i1 = t1.indexOf("#renew=c-a1"), iv = t1.indexOf("#renew=vps:v-1"), i2 = t1.indexOf("#renew=c-a2");
  ck("thư u1 gộp đủ 3 máy (Cloud Phone + VPS GPU + Cloud thật), xếp theo hạn gần nhất", i1 > 0 && iv > i1 && i2 > iv, [i1, iv, i2]);
  ck("liên kết gia hạn đúng dạng https://cloudblue.vn/#renew=<id> và #renew=vps:<id>", t1.includes('href="https://cloudblue.vn/#renew=c-a1"') && t1.includes('href="https://cloudblue.vn/#renew=vps:v-1"'), t1.slice(0, 400));
  ck("ghi loại máy: Cloud Phone · Android 12 / VPS GPU · GTX 1080 / Cloud thật", t1.includes("Cloud Phone · Android 12") && t1.includes("VPS GPU · GTX 1080") && t1.includes("Cloud thật"), "");
  ck("tên máy + tên khách đã khử thẻ HTML", t1.includes("Máy &lt;b&gt;01&lt;/b&gt;") && !t1.includes("<b>01") && t1.includes("S10 &amp; bạn") && t1.includes("an&lt;script&gt;") && !t1.includes("<script"), "");
  ck("thời gian còn lại: máy ≤ 24 giờ chữ đỏ, > 24 giờ chữ vàng", /còn 4 giờ 5\d phút|còn 5 giờ/.test(t1) && /color:#e0354f[^>]*>còn (4|5) giờ/.test(t1) && /color:#b26b00[^>]*>còn 29 giờ|color:#b26b00[^>]*>còn 30 giờ/.test(t1), t1.match(/còn [^<]+/g));
  ck("thư u2 chỉ có máy của u2 (không lộ máy khách khác); máy chưa đặt tên có tên dự phòng", t2.includes("#renew=c-b1") && !t2.includes("c-a1") && !t2.includes("v-1") && t2.includes("Máy c-b1") && t2.includes("Bạn có <b>1 máy</b>"), "");
  ck("trả lời có số liệu thư, không lộ địa chỉ thư", r.status === 200 && r.json.ok === true && r.json.mail && r.json.mail.sent === 2 && r.json.mail.users === 2 && r.json.mail.machines === 4 && r.json.mail.failed === 0 && !JSON.stringify(r.json).includes("@"), r.json);
  ck("phần Telegram VPS sắp hết hạn vẫn chạy như cũ", F.tg.some(t => /VPS SẮP HẾT HẠN/.test(t) && t.includes("VPS-09")), F.tg);
  ck("log không có địa chỉ thư hay khoá", !LOGS.some(l => /@khach\.test|re_test_key/.test(l)), LOGS.filter(l => /@|re_/.test(l)));

  console.log("3. Hồ sơ thiếu thư / thư lỗi / đọc lỗi");
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps, vps: [], prof: [{ id: "u1", email: "khong-phai-thu" }, { id: "u2", email: "binh@khach.test", locked: true }] });
  r = await call();
  ck("thư sai dạng / tài khoản bị khoá → bỏ qua, không gửi", F.mail.length === 0 && r.json.mail.skipped === 2 && r.json.mail.sent === 0, r.json);
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps, vps, prof });
  let n = 0; F.onMail = () => { n++; if (n === 1) throw new Error("fetch failed for an@khach.test"); return { statusCode: 403, message: "domain not verified" }; };
  r = await call();
  ck("dịch vụ thư lỗi mạng / từ chối → đếm failed, vẫn 200, phần trên không hỏng", r.status === 200 && r.json.ok === true && r.json.mail.failed === 2 && r.json.mail.sent === 0, r.json);
  ck("lỗi dịch vụ thư không bị ghi ra log (có thể chứa địa chỉ thư)", !LOGS.some(l => /@khach\.test|domain not verified/.test(l)), LOGS.slice(-5));
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps: () => { throw new Error("/rest/v1/cloud_phones 500 boom"); }, vps, prof });
  r = await call();
  ck("đọc cloud_phones lỗi → vẫn gửi thư VPS GPU, ghi read_error", r.status === 200 && r.json.mail.read_error && r.json.mail.read_error.includes("cloud_phones") && F.mail.length === 1 && F.mail[0][2].includes("#renew=vps:v-1"), r.json);
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps, vps, prof: () => { throw new Error("/rest/v1/profiles 500"); } });
  r = await call();
  ck("đọc hồ sơ lỗi → không gửi, đếm skipped, vẫn 200", r.status === 200 && F.mail.length === 0 && r.json.mail.skipped === 2 && r.json.mail.read_error.includes("profiles"), r.json);
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps: [{ id: "x", user_id: "u1", expires_at: Symbol("hỏng") }], vps: [], prof });
  r = await call();
  ck("lỗi bất ngờ trong phần thư → mail:{error:true}, trả 200, phần Telegram đã chạy", r.status === 200 && r.json.ok === true && r.json.mail && r.json.mail.error === true && F.tg.length >= 1, r.json);
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps: [], vps: [], prof });
  r = await call();
  ck("không có máy nào sắp hết hạn → không hỏi hồ sơ, không gửi", r.json.mail.users === 0 && prQ(F).length === 0 && F.mail.length === 0, r.json);

  console.log("4. Giới hạn số thư mỗi lần chạy");
  const many = [], manyP = [];
  for (let i = 0; i < 65; i++) { many.push({ id: "m" + i, user_id: "k" + i, name: "M" + i, expires_at: iso((1 + i * 0.5) * H), status: "active" }); manyP.push({ id: "k" + i, email: `k${i}@khach.test` }); }
  F = reset({ RESEND_API_KEY: "re_test_key" }, { cps: many, vps: [], prof: manyP });
  r = await call();
  ck("65 khách → gửi 60 thư (khách hết hạn sớm nhất trước), còn lại 5", F.mail.length === 60 && r.json.mail.sent === 60 && r.json.mail.left === 5 && F.mail[0][0] === "k0@khach.test" && F.mail[59][0] === "k59@khach.test", r.json);
  ck("hồ sơ chỉ hỏi 60 khách được chọn", prQ(F).length === 1 && (prQ(F)[0].match(/k\d+/g) || []).length === 60, prQ(F)[0].length);

  console.log("\n%d/%d đạt", OK, OK + FAIL);
  try { fs.rmSync(dir, { recursive: true, force: true }); } catch (e) {}
  process.exit(FAIL ? 1 : 0);
})();

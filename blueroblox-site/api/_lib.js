// Hàm dùng chung cho các API (file bắt đầu bằng "_" không thành đường dẫn web)
const SB = process.env.SUPABASE_URL;
const KEY = process.env.SUPABASE_SERVICE_ROLE_KEY;
const H = { apikey: KEY, Authorization: `Bearer ${KEY}`, "Content-Type": "application/json" };

async function sb(path, opt = {}) {
  const r = await fetch(SB + path, { ...opt, headers: { ...H, ...(opt.headers || {}) } });
  const t = await r.text();
  if (!r.ok) throw new Error(`${path} ${r.status} ${t}`);
  return t ? JSON.parse(t) : null;
}
const rpc = (fn, args) => sb(`/rest/v1/rpc/${fn}`, { method: "POST", body: JSON.stringify(args) });
const userOf = async id => (await sb(`/rest/v1/profiles?select=username,email&id=eq.${encodeURIComponent(id)}`))[0] || {};

// IP thật của khách. 26/12 (#69): web đi qua Cloudflare (từ 17/12) nên Vercel chỉ thấy IP máy Cloudflare trong x-forwarded-for / x-real-ip
// → mọi bộ đếm chống spam theo IP bị gộp chung (cả nước chung vài IP Cloudflare: kẻ spam làm khách thật bị chặn, còn hạn mức thì vô dụng).
// Chỉ tin cf-connecting-ip khi kết nối tới Vercel ĐÚNG là từ dải IP của Cloudflare (gọi thẳng Vercel thì không giả được IP qua header này).
const { BlockList, isIP } = require("net");
const CF_NETS = new BlockList();
for (const c of ["173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20",
                 "188.114.96.0/20", "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13", "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22"])
  CF_NETS.addSubnet(c.split("/")[0], +c.split("/")[1], "ipv4");
for (const c of ["2400:cb00::/32", "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32"])
  CF_NETS.addSubnet(c.split("/")[0], +c.split("/")[1], "ipv6");
function isCloudflare(ip) {
  const v = isIP(ip = String(ip || "").replace(/^::ffff:/i, ""));
  try { return v ? CF_NETS.check(ip, v === 6 ? "ipv6" : "ipv4") : false; } catch (e) { return false; }
}
function clientIp(req) {
  const h = req.headers || {};
  const peer = String(h["x-real-ip"] || String(h["x-forwarded-for"] || "").split(",")[0] || "").trim();
  const cf = String(h["cf-connecting-ip"] || "").trim();
  if (cf && isIP(cf) && isCloudflare(peer)) return cf;
  return peer || "unknown";
}
// Giới hạn tần suất theo IP: trả về true nếu ĐƯỢC phép, false nếu vượt hạn mức.
// Lỗi kết nối DB → không chặn (tránh tự khoá web khi DB chập chờn).
async function rateLimit(req, action, limit, windowSec) {
  try {
    const ok = await rpc("rl_hit", { p_key: `${action}:${clientIp(req)}`, p_limit: limit, p_window: windowSec });
    return ok === true;
  } catch (e) { return true; }
}

// Giới hạn tần suất theo 1 khoá tự đặt (VD theo tài khoản). Lỗi DB → không chặn.
async function rateLimitKey(key, limit, windowSec) {
  try { return (await rpc("rl_hit", { p_key: key, p_limit: limit, p_window: windowSec })) === true; }
  catch (e) { return true; }
}

// So 2 chuỗi bí mật không lộ thời gian (chống dò từng ký tự). Rỗng → luôn sai.
function same(a, b) {
  const x = Buffer.from(String(a ?? "")), y = Buffer.from(String(b ?? ""));
  return x.length > 0 && x.length === y.length && require("crypto").timingSafeEqual(x, y);
}

// Người gọi là ai? Đọc "Authorization: Bearer <mã đăng nhập Supabase>" → hỏi Supabase mã còn hạn không → đọc hồ sơ.
// Trả { uid, email, username, admin, locked } hoặc null (không có / sai / hết hạn). admin = đúng hàm SQL is_admin() của phiên người gọi (kể cả xác minh 2 bước).
async function whoAmI(req) {
  const m = String((req.headers || {}).authorization || "").match(/^Bearer\s+(\S+)$/i);
  if (!m || m[1].split(".").length !== 3) return null;          // chỉ nhận mã đăng nhập (JWT), không nhận khoá khác
  try {
    const r = await fetch(SB + "/auth/v1/user", { headers: { apikey: KEY, Authorization: "Bearer " + m[1] } });
    if (!r.ok) return null;
    const u = await r.json();
    if (!u || !u.id) return null;
    const p = (await sb(`/rest/v1/profiles?select=username,email,role,locked&id=eq.${encodeURIComponent(u.id)}`))[0] || {};
    let admin = p.role === "admin" && !p.locked;
    if (admin) {          // 21.11l: hỏi đúng hàm SQL is_admin() bằng CHÍNH phiên của người gọi → admin đã bật xác minh 2 bước mà phiên chưa nhập mã 6 số (aal1) thì KHÔNG là admin
      try {
        const a = await fetch(SB + "/rest/v1/rpc/is_admin", { method: "POST", headers: { apikey: KEY, Authorization: "Bearer " + m[1], "Content-Type": "application/json" }, body: "{}" });
        admin = a.ok && (await a.json()) === true;
      } catch (e) { admin = false; }                                    // hỏi không được → coi như không phải admin (chặn chứ không mở)
    }
    return { uid: u.id, email: p.email || u.email || "", username: p.username || "", locked: !!p.locked, admin };
  } catch (e) { return null; }
}

const esc = s => String(s ?? "").replace(/[&<>]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c]));
const vnd = n => Math.round(+n || 0).toLocaleString("vi-VN") + "đ";
const body = req => typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {});

async function tgTo(chatId, text, extra = {}) {
  const T = process.env.TELEGRAM_BOT_TOKEN; if (!T || !chatId) return null;
  const r = await fetch(`https://api.telegram.org/bot${T}/sendMessage`, {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text, parse_mode: "HTML", disable_web_page_preview: true, ...extra })
  });
  return r.json();
}
const tg = (text, extra) => tgTo(process.env.TELEGRAM_CHAT_ID, text, extra);

async function mail(to, subject, html) {
  const K = process.env.RESEND_API_KEY; if (!K || !to) return null;
  const from = process.env.MAIL_FROM || "CloudBlue <no-reply@cloudblue.vn>";
  const r = await fetch("https://api.resend.com/emails", {
    method: "POST", headers: { Authorization: `Bearer ${K}`, "Content-Type": "application/json" },
    body: JSON.stringify({ from, to: [to], subject, html })
  });
  return r.json();
}

module.exports = { sb, rpc, userOf, esc, vnd, body, tg, tgTo, mail, clientIp, rateLimit, rateLimitKey, same, whoAmI };

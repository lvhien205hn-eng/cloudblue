// Gửi 1 tin nhắn Telegram về cho admin (shop) — dùng cho báo thay đổi + nút Test bot.
// POST /api/notify-admin  body { text }
// Chỉ nhận từ 3 nguồn (còn lại trả 401):
//   1. Admin đã đăng nhập (web gửi kèm mã đăng nhập)  → gửi nguyên văn.
//   2. Khách đã đăng nhập (đơn mới, nhận máy tặng, đăng ký CTV) → ghi rõ tên khách, lọc chữ, tối đa 6 tin / 10 phút.
//   3. Máy chủ của shop (cloudphoned / play_track) → header x-notify-key đúng NOTIFY_KEY,
//      hoặc chữ ký HMAC-SHA256 (x-notify-ts + x-notify-sig), hoặc IP công khai trong bảng cloud_nodes.
//      Khoá ký: SUPABASE_SERVICE_ROLE_KEY hoặc mã bí mật trong bảng notify_secret (SQL v116 — máy theo dõi chỉ có
//      khoá dịch vụ kiểu mới nên dùng mã này; chỉ khoá dịch vụ đọc được bảng).
const crypto = require("crypto");
const { body, tgTo, rateLimit, rateLimitKey, whoAmI, clientIp, sb, esc, same } = require("./_lib");

const normIp = ip => String(ip || "").trim().toLowerCase().replace(/^::ffff:/, "");
let ipCache = { t: 0, set: new Set() };
async function serverIps() {
  if (Date.now() - ipCache.t < 60000) return ipCache.set;
  const rows = await sb("/rest/v1/cloud_nodes?select=stream");
  const set = new Set();
  for (const r of rows || []) for (const d of ((r && r.stream && r.stream.direct) || [])) if (d && d.host && !d.lan) set.add(normIp(d.host));
  ipCache = { t: Date.now(), set };
  return set;
}
// SQL v116: mã bí mật ký tin báo (bảng notify_secret, 1 dòng). Nhớ 10 phút; lỗi đọc thì dùng bản đã nhớ.
let nsCache = { t: 0, v: "" };
async function notifySecret() {
  if (nsCache.v && Date.now() - nsCache.t < 600000) return nsCache.v;
  try {
    const rows = await sb("/rest/v1/notify_secret?id=eq.1&select=secret");
    const v = String((rows && rows[0] && rows[0].secret) || "");
    nsCache = { t: Date.now(), v };
    return v;
  } catch (e) { return nsCache.v; }
}
const hmacHex = (k, ts, text) => crypto.createHmac("sha256", k).update(ts + "." + text, "utf8").digest("hex");

// Chữ của khách: bỏ hết thẻ HTML, chỉ giữ <b> <i> <code> trơn (không thuộc tính).
const safeHtml = s => esc(s).replace(/&lt;(\/?)(b|i|code)&gt;/g, "<$1$2>");
const plain = s => String(s).replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

async function send(text) {
  const chat = process.env.TELEGRAM_CHAT_ID;
  let r = await tgTo(chat, text);
  if (r && !r.ok && /parse|entit/i.test(r.description || "")) r = await tgTo(chat, plain(text), { parse_mode: undefined });
  return r;
}

module.exports = async (req, res) => {
  // /api/pc-notify (cảnh báo máy PC cho thuê về mail + Telegram): vercel.json chuyển địa chỉ đó sang đây kèm ?pc=1 rồi giao cho _pc-notify.js.
  // Làm vậy vì gói Vercel đang dùng chỉ cho tối đa 12 hàm API — thêm file hàm thứ 13 thì cả lần đưa web lên bị từ chối.
  if (req.query && req.query.pc === "1") return require("./_pc-notify")(req, res);
  // 27/11h · /api/px-check (🔎 kiểm tra proxy cho khách) cũng đi đường này: ?px=1 → _px-check.js
  if (req.query && req.query.px === "1") return require("./_px-check")(req, res);
  if (req.method !== "POST") return res.status(405).json({ error: "method" });
  if (!(await rateLimit(req, "notify-admin", 30, 60))) return res.status(429).json({ error: "slow" });
  const b = body(req) || {};
  const origText = typeof b.text === "string" ? b.text : "";
  const raw = String(b.text || "").slice(0, 1500);
  if (!raw) return res.status(400).json({ error: "empty" });

  let text = null;
  const who = await whoAmI(req);
  if (who && who.admin) {
    text = raw;
  } else if (who && !who.locked) {
    if (!(await rateLimitKey(`notify-user:${who.uid}`, 6, 600))) return res.status(429).json({ error: "slow" });
    text = `👤 Khách <b>${esc(who.username || who.email || who.uid.slice(0, 8))}</b>\n` + safeHtml(raw).slice(0, 900);
  } else {
    const h = req.headers || {};
    const key = process.env.NOTIFY_KEY, given = h["x-notify-key"];
    let server = !!(key && given && same(given, key));
    if (!server) {
      const sk = process.env.SUPABASE_SERVICE_ROLE_KEY;
      const ts = String(h["x-notify-ts"] ?? "").trim();
      const sig = String(h["x-notify-sig"] ?? "").trim();
      if (/^\d+$/.test(ts) && /^[0-9a-f]{64}$/.test(sig) && Math.abs(Math.floor(Date.now() / 1000) - Number(ts)) <= 300) {
        if (sk) {
          const expected = crypto.createHmac("sha256", sk).update(ts + "." + origText, "utf8").digest("hex");
          if (same(sig, expected)) server = true;
        }
        if (!server) {
          const ns = await notifySecret();
          if (ns && ns.length >= 32 && same(sig, hmacHex(ns, ts, origText))) server = true;
        }
      }
    }
    if (!server) { try { server = (await serverIps()).has(normIp(clientIp(req))); } catch (e) { server = false; } }
    if (server) text = raw;
  }
  if (!text) return res.status(401).json({ ok: false, error: "unauthorized", reason: "Cần đăng nhập" });

  if (!process.env.TELEGRAM_BOT_TOKEN || !process.env.TELEGRAM_CHAT_ID)
    return res.status(200).json({ ok: false, reason: "Chưa cài TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID trên Vercel" });
  try { const r = await send(text); return res.status(200).json({ ok: !!(r && r.ok), reason: (r && r.description) || "" }); }
  catch (e) { return res.status(200).json({ ok: false, reason: String(e && e.message || e) }); }
};

// Quét máy VPS sắp/đã hết hạn → nhắn về Telegram của shop. Chạy tự động mỗi ngày (Vercel Cron).
// 12/12a (#111): thêm thư nhắc KHÁCH có máy hết hạn trong 48 giờ tới (chỉ khi đã cấu hình gửi thư — RESEND_API_KEY).
// Biến môi trường: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, (CRON_SECRET), (RESEND_API_KEY, MAIL_FROM)
// Lịch đặt trong vercel.json. Vercel tự gửi header Authorization: Bearer <CRON_SECRET> khi chạy cron.
const { sb, tg, esc, whoAmI, same, mail } = require("./_lib");

const vnDate = iso => new Date(iso).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" });
const daysLeft = iso => Math.ceil((new Date(iso).getTime() - Date.now()) / 86400000);

// 11/12d · Kiểm tra VPS trung chuyển (băng thông · hết hạn · máy chủ lỗi) — chạy độc lập trong try/catch, tổng ≤ 8 giây
const RV_DEF_BW = "https://r1.cloudblue.vn/cb-bw.json";
function rvHttps(u) {
  const s = String(u || "").trim();
  if (!s || s.length > 200 || !/^https:\/\//i.test(s) || /\s/.test(s)) return false;
  try { const p = new URL(s); return p.protocol === "https:" && !!p.hostname; } catch (e) { return false; }
}
function rvExpDays(exp, nowMs) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(exp || "").trim());
  if (!m) return null;
  const y = +m[1], mo = +m[2], da = +m[3];
  const target = Date.UTC(y, mo - 1, da), chk = new Date(target);
  if (!isFinite(target) || chk.getUTCFullYear() !== y || chk.getUTCMonth() !== mo - 1 || chk.getUTCDate() !== da) return null;
  const d = new Date(nowMs + 7 * 3600000);
  const today = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate());
  return Math.round((target - today) / 86400000);
}
function rvFmtDate(exp) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(exp || "").trim());
  return m ? `${m[3]}/${m[2]}/${m[1]}` : "";
}
async function relayCheck() {
  const t0 = Date.now(), DEADLINE = 8000;
  const acAll = new AbortController();
  const tmAll = setTimeout(() => { try { acAll.abort(); } catch (e) {} }, DEADLINE);
  try {
    const [sRows, nRows] = await Promise.all([
      sb("/rest/v1/settings?id=eq.1&select=data", { signal: acAll.signal }),
      sb("/rest/v1/cloud_nodes?select=name,enabled,updated_at,relay:metrics->relay", { signal: acAll.signal })
    ]);
    const raw = (Array.isArray(sRows) && sRows[0] && sRows[0].data && sRows[0].data.relay_vps) || {};
    const exp = rvExpDays(raw.exp, Date.now()) != null ? String(raw.exp).trim() : "";
    const qNum = Number(raw.quota_gb);
    const quotaCfg = isFinite(qNum) && qNum > 0 && qNum <= 1000000 ? qNum : 0;
    const bwUrl = rvHttps(raw.bw_url) ? String(raw.bw_url).trim() : RV_DEF_BW;

    // Đọc bộ đếm trên VPS (AbortController 6 giây, không vượt quá tổng 8 giây)
    const rem = Math.max(500, DEADLINE - (Date.now() - t0));
    const acBw = new AbortController();
    const onAllAbort = () => { try { acBw.abort(); } catch (e) {} };
    acAll.signal.addEventListener("abort", onAllAbort, { once: true });
    const tmBw = setTimeout(() => { try { acBw.abort(); } catch (e) {} }, Math.min(6000, rem));
    let j = null, bwErr = null;
    try {
      const sep = bwUrl.includes("?") ? "&" : "?";
      const r = await fetch(bwUrl + sep + "t=" + Date.now(), { cache: "no-store", signal: acBw.signal });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      if (!d || typeof d !== "object" || !isFinite(Number(d.used_gb)) || Number(d.used_gb) < 0 || !isFinite(Number(d.t)) || Number(d.t) <= 0) {
        throw new Error("JSON sai định dạng");
      }
      j = d;
    } catch (e) {
      bwErr = e && e.name === "AbortError" ? "quá thời gian chờ" : String((e && e.message) || e || "lỗi kết nối");
    } finally {
      clearTimeout(tmBw);
      acAll.signal.removeEventListener("abort", onAllAbort);
    }

    const now = Date.now();
    const alerts = [];
    let bwPct = null;
    if (bwErr || !j) {
      alerts.push(["r", "🔴 <b>VPS trung chuyển không trả lời</b> — có thể VPS tắt / hết băng thông / hết hạn.", "down"]);
    } else {
      const used = Number(j.used_gb);
      const jq = Number(j.quota_gb);
      const quota = quotaCfg > 0 ? quotaCfg : (isFinite(jq) && jq > 0 ? jq : 0);
      const pct = quota > 0 ? (used / quota) * 100 : 0;
      const left = quota > 0 ? Math.max(0, quota - used) : 0;
      const vnMs = now + 7 * 3600000, vnD = new Date(vnMs);
      const mStart = Date.UTC(vnD.getUTCFullYear(), vnD.getUTCMonth(), 1);
      const elapsed = Math.max((vnMs - mStart) / 86400000, 1);
      const rate = used / elapsed;
      const days = quota > 0 && rate > 0 ? left / rate : null;
      const ageMin = Math.max(0, (now - Number(j.t) * 1000) / 60000);
      if (quota > 0) bwPct = Math.round(pct * 10) / 10;
      if (ageMin > 40) {
        alerts.push(["r", `🔴 <b>Số đo cũ ${Math.round(ageMin)} phút</b> — bộ đếm trên VPS có thể đã dừng / VPS treo.`, "stale"]);
      }
      if (quota > 0) {
        const pTxt = pct.toFixed(1).replace(".", ",");
        const dTxt = days != null ? ` ≈ ${days.toFixed(1).replace(".", ",")} ngày` : "";
        if (pct >= 95) {
          alerts.push(["r", `🔴 <b>Sắp hết băng thông (${esc(pTxt)}%)</b> — ${Math.round(used)} / ${Math.round(quota)} GB (còn ${Math.round(left)} GB${esc(dTxt)}).`, "bw"]);
        } else if (pct >= 80 || (days != null && days < 3)) {
          alerts.push(["y", `🟡 <b>Băng thông cao (${esc(pTxt)}%)</b> — ${Math.round(used)} / ${Math.round(quota)} GB (còn ${Math.round(left)} GB${esc(dTxt)}).`, "bw"]);
        }
      }
    }

    const ed = rvExpDays(exp, now);
    if (ed != null) {
      const dt = esc(rvFmtDate(exp));
      if (ed <= 3) {
        const why = ed < 0 ? `ĐÃ HẾT HẠN ${-ed} ngày` : ed === 0 ? "HẾT HẠN HÔM NAY" : `sắp hết hạn — còn ${ed} ngày`;
        alerts.push(["r", `🔴 <b>VPS ${why}</b> (${dt}).`, "exp"]);
      } else if (ed <= 7) {
        alerts.push(["y", `🟡 <b>VPS sắp hết hạn — còn ${ed} ngày</b> (${dt}).`, "exp"]);
      }
    }

    const nodes = Array.isArray(nRows) ? nRows : [];
    const on = [], err = [];
    for (const n of nodes) {
      if (!n || !n.enabled || !n.updated_at) continue;
      const age = (now - new Date(n.updated_at).getTime()) / 60000;
      if (!isFinite(age) || age > 3) continue;
      const r = n.relay || (n.metrics && n.metrics.relay);
      if (!r || !r.st || r.st === "off") continue;
      if (r.st === "on") on.push(n);
      else if (r.st === "err") err.push(n);
    }
    const reported = on.length + err.length;
    if (err.length >= 1) {
      const redN = err.length >= 2 && err.length * 2 >= reported;
      const names = err.map(x => esc(x.name || "?")).join(", ");
      alerts.push([redN ? "r" : "y", `${redN ? "🔴" : "🟡"} <b>${err.length}/${reported} máy chủ lỗi đường VPS</b> (${names}).`, "nodes"]);
    }

    if (alerts.length) {
      await tg(`🛰 <b>VPS TRUNG CHUYỂN cần chú ý</b>\n• ${alerts.map(a => a[1]).join("\n• ")}\nXem: Quản trị › 📱 ĐT đám mây › 🛰 VPS trung chuyển`);
    }
    return { ok: alerts.length === 0, alerts: alerts.map(a => ({ lv: a[0], key: a[2] })), bw_pct: bwPct, exp_days: ed, nodes_on: on.length, nodes_err: err.length, notified: alerts.length > 0 };
  } finally {
    clearTimeout(tmAll);
  }
}

// 12/12a (#111) · Thư nhắc KHÁCH: máy hết hạn trong 48 giờ tới (Cloud Phone · Cloud thật · VPS GPU) — gộp 1 thư / khách / lần chạy.
// Cron chạy 08:00 mỗi ngày → mỗi máy được nhắc 1–2 lần trước hạn (khoảng 1–2 ngày và trong ngày cuối).
// Chỉ chạy khi đã cấu hình gửi thư (RESEND_API_KEY — đúng điều kiện của mail() trong _lib). Cả khối nằm trong try/catch riêng ở dưới:
// lỗi ở đây KHÔNG làm hỏng phần báo Telegram. KHÔNG ghi địa chỉ thư, khoá hay nội dung lỗi của dịch vụ thư ra log.
const XM_WIN = 48 * 3600000;                 // cửa sổ nhắc
const XM_MAX = 60;                           // tối đa 60 thư / lần chạy (giữ trong hạn mức dịch vụ thư); ưu tiên khách có máy hết hạn sớm nhất
const XM_BUDGET = 35000;                     // tổng thời gian dành cho phần thư (hàm được chạy tối đa 60 giây — vercel.json)
const XM_SITE = "https://cloudblue.vn";
const XM_SUBJECT = "[CloudBlue] Máy của bạn sắp hết hạn";
const xmGap = () => { const g = Number(process.env.EXP_MAIL_GAP_MS); return process.env.EXP_MAIL_GAP_MS !== undefined && isFinite(g) && g >= 0 && g <= 5000 ? g : 550; };   // dịch vụ thư nhận ~2 thư/giây
const xmOkEmail = s => typeof s === "string" && s.length <= 254 && /^[^\s@<>"',;]+@[^\s@<>"',;]+\.[^\s@<>"',;]+$/.test(s);
function xmLeft(iso, nowMs) {
  const ms = new Date(iso).getTime() - nowMs;
  if (!(ms > 0)) return "sắp hết hạn";
  const h = Math.floor(ms / 3600000), m = Math.floor((ms % 3600000) / 60000);
  return h >= 1 ? `còn ${h} giờ${m ? ` ${m} phút` : ""}` : `còn ${Math.max(1, m)} phút`;
}
function xmHtml(user, items, nowMs) {
  const F = "font-family:'Be Vietnam Pro','Segoe UI',Roboto,'Helvetica Neue',Arial,sans-serif";
  const rows = items.map(it => {
    const red = new Date(it.exp).getTime() - nowMs <= 86400000;
    return `<tr><td style="padding:12px 16px;border-top:1px solid #e3ecfa;${F}">`
      + `<div style="font-size:12px;line-height:1.4;color:#4a5d82;font-weight:600">${esc(it.kind)}</div>`
      + `<div style="font-size:16px;line-height:1.4;color:#0a1a3a;font-weight:700">${esc(it.name)}</div>`
      + `<div style="font-size:14px;line-height:1.4;color:${red ? "#e0354f" : "#b26b00"};font-weight:700">${esc(xmLeft(it.exp, nowMs))}</div>`
      + `<div style="font-size:12px;line-height:1.4;color:#4a5d82">Hết hạn lúc ${esc(vnDate(it.exp))}</div></td>`
      + `<td style="padding:12px 16px;border-top:1px solid #e3ecfa;text-align:right;white-space:nowrap;${F}">`
      + `<a href="${esc(it.link)}" style="display:inline-block;background:#2b6ef0;color:#ffffff;text-decoration:none;font-weight:700;font-size:14px;line-height:1.3;padding:10px 16px;border-radius:10px">Gia hạn ngay</a></td></tr>`;
  }).join("");
  return `<div style="background:#e6f3ff;padding:24px 12px;${F}">`
    + `<div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #d6e6fb;border-radius:16px;overflow:hidden">`
    + `<div style="background-color:#2b6ef0;background-image:linear-gradient(135deg,#2b6ef0,#1b7fd6);color:#ffffff;padding:18px 20px">`
    + `<div style="font-size:13px;line-height:1.4;font-weight:600">CloudBlue</div>`
    + `<div style="font-size:20px;line-height:1.3;font-weight:800">Máy của bạn sắp hết hạn</div></div>`
    + `<div style="padding:16px 20px 8px;font-size:14px;line-height:1.5;color:#0a1a3a">Chào ${esc(user || "bạn")},<br>`
    + `Bạn có <b>${items.length} máy</b> sẽ hết hạn trong 48 giờ tới. Gia hạn sớm để máy chạy liên tục, không bị gián đoạn.</div>`
    + `<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="border-collapse:collapse">${rows}</table>`
    + `<div style="padding:14px 20px 18px;font-size:12px;line-height:1.5;color:#4a5d82">Máy hết hạn sẽ bị tạm dừng; quá thời gian giữ máy thì máy và dữ liệu trên máy có thể bị xoá.<br>`
    + `Bạn nhận thư này vì đang thuê máy tại <a href="${XM_SITE}" style="color:#2b6ef0">cloudblue.vn</a>.</div></div></div>`;
}
async function expiryMail(nowMs) {
  if (!process.env.RESEND_API_KEY) return { off: true };            // chưa cấu hình gửi thư → bỏ qua êm, không đọc gì thêm
  const t0 = Date.now(), from = new Date(nowMs).toISOString(), to = new Date(nowMs + XM_WIN).toISOString();
  const err = [];
  const [cps, vps] = await Promise.all([
    // Cloud Phone + Cloud thật (bảng cloud_phones): đang chạy, không phải máy miễn phí; user_id = CHỦ máy (người được chia sẻ không nằm ở đây)
    sb(`/rest/v1/cloud_phones?select=*&status=eq.active&is_free=not.is.true&expires_at=gt.${from}&expires_at=lte.${to}&order=expires_at&limit=1000`)
      .catch(() => { err.push("cloud_phones"); return []; }),
    // VPS GPU của khách (bảng vps_machines — cùng bảng phần báo Telegram ở dưới đang đọc)
    sb(`/rest/v1/vps_machines?select=id,machine_name,expires_at,user_id,product_name&status=eq.active&expires_at=gt.${from}&expires_at=lte.${to}&order=expires_at&limit=1000`)
      .catch(() => { err.push("vps_machines"); return []; })
  ]);
  const by = new Map();
  const add = (uid, it) => {
    if (!uid || !it.id || !isFinite(new Date(it.exp).getTime())) return;
    if (!by.has(uid)) by.set(uid, []);
    by.get(uid).push(it);
  };
  for (const p of Array.isArray(cps) ? cps : []) {
    if (!p || p.is_free || p.locked) continue;                       // máy bị khoá / miễn phí: không nhắc
    add(p.user_id, { id: p.id, exp: p.expires_at, kind: p.real_device ? "Cloud thật · Điện thoại thật" : `Cloud Phone${p.android ? ` · Android ${p.android}` : ""}`,
      name: String(p.name || "").trim() || `Máy ${String(p.id).slice(0, 8)}`, link: `${XM_SITE}/#renew=${encodeURIComponent(p.id)}` });
  }
  for (const m of Array.isArray(vps) ? vps : []) {
    if (!m) continue;
    add(m.user_id, { id: m.id, exp: m.expires_at, kind: `VPS GPU${m.product_name ? ` · ${m.product_name}` : ""}`,
      name: String(m.machine_name || "").trim() || `VPS ${String(m.id).slice(0, 8)}`, link: `${XM_SITE}/#renew=vps:${encodeURIComponent(m.id)}` });
  }
  const groups = [...by.entries()].map(([uid, items]) => {
    items.sort((a, b) => new Date(a.exp) - new Date(b.exp));
    return { uid, items, first: new Date(items[0].exp).getTime() };
  }).sort((a, b) => a.first - b.first);
  const machines = groups.reduce((s, g) => s + g.items.length, 0);
  const out = { users: groups.length, machines, sent: 0, failed: 0, skipped: 0, left: 0 };
  if (err.length) out.read_error = err;
  if (!groups.length) return out;
  const pick = groups.slice(0, XM_MAX);
  out.left = groups.length - pick.length;
  let prof = [];
  try {
    prof = await sb(`/rest/v1/profiles?select=id,email,username,locked&id=in.(${pick.map(g => encodeURIComponent(g.uid)).join(",")})`);
  } catch (e) { out.read_error = (out.read_error || []).concat("profiles"); out.skipped = pick.length; return out; }
  const P = new Map((Array.isArray(prof) ? prof : []).map(p => [p.id, p]));
  const gap = xmGap();
  for (let i = 0; i < pick.length; i++) {
    if (Date.now() - t0 > XM_BUDGET) { out.left += pick.length - i; break; }
    const g = pick[i], p = P.get(g.uid);
    if (!p || p.locked || !xmOkEmail(p.email)) { out.skipped++; continue; }
    try {
      const r = await mail(p.email, XM_SUBJECT, xmHtml(p.username, g.items, nowMs));
      if (r && r.id) out.sent++; else out.failed++;
    } catch (e) { out.failed++; }
    if (gap && i < pick.length - 1) await new Promise(ok => setTimeout(ok, gap));
  }
  return out;
}

module.exports = async (req, res) => {
  // Bảo vệ LUÔN BẬT: đúng CRON_SECRET (Vercel Cron tự gửi kèm; chạy tay thì ?key=) hoặc tài khoản admin đã đăng nhập.
  // Chưa đặt CRON_SECRET trên Vercel → lịch tự chạy hằng ngày bị chặn (đặt biến này là xong).
  const secret = process.env.CRON_SECRET;
  let ok = !!secret && (same(req.headers.authorization, `Bearer ${secret}`) || same(req.query && req.query.key, secret));
  if (!ok) { const who = await whoAmI(req); ok = !!(who && who.admin); }
  if (!ok) return res.status(401).json({ error: secret ? "unauthorized" : "Chưa đặt CRON_SECRET trên Vercel" });
  try {
    const nowIso = new Date().toISOString();
    const in2d = new Date(Date.now() + 2 * 86400000).toISOString();

    // Sắp hết hạn (còn ≤2 ngày, chưa báo)
    const warn = await sb(`/rest/v1/vps_machines?select=id,machine_name,expires_at,user_id,product_name,profiles(username)` +
      `&status=eq.active&notified_warn=eq.false&expires_at=gt.${nowIso}&expires_at=lte.${in2d}&order=expires_at`);
    // Đã hết hạn (chưa báo)
    const expd = await sb(`/rest/v1/vps_machines?select=id,machine_name,expires_at,user_id,product_name,profiles(username)` +
      `&status=eq.active&notified_exp=eq.false&expires_at=lte.${nowIso}&order=expires_at`);

    const nameOf = m => (m.profiles && m.profiles.username) || m.user_id;
    let sent = 0;

    if (warn.length) {
      const body = warn.map(m => `• 🖥 <b>${m.machine_name}</b> — khách <b>${nameOf(m)}</b>\n   Hạn: ${vnDate(m.expires_at)} (còn ${daysLeft(m.expires_at)} ngày)`).join("\n");
      await tg(`⏰ <b>VPS SẮP HẾT HẠN (≤2 ngày) — ${warn.length} máy</b>\n${body}`);
      await sb(`/rest/v1/vps_machines?id=in.(${warn.map(m => m.id).join(",")})`, { method: "PATCH", headers: { Prefer: "return=minimal" }, body: JSON.stringify({ notified_warn: true }) });
      sent += warn.length;
    }
    if (expd.length) {
      const body = expd.map(m => `• 🖥 <b>${m.machine_name}</b> — khách <b>${nameOf(m)}</b>\n   Hết hạn: ${vnDate(m.expires_at)}`).join("\n");
      await tg(`🚨 <b>VPS ĐÃ HẾT HẠN — ${expd.length} máy</b>\n${body}`);
      await sb(`/rest/v1/vps_machines?id=in.(${expd.map(m => m.id).join(",")})`, { method: "PATCH", headers: { Prefer: "return=minimal" }, body: JSON.stringify({ notified_exp: true }) });
      sent += expd.length;
    }
    // 11/12d · Kiểm tra VPS trung chuyển trong try/catch riêng (không làm hỏng phần báo VPS khách)
    let relay = null;
    try { relay = await relayCheck(); }
    catch (re) { console.error("vps-expiry-cron relayCheck", re); relay = { error: String((re && re.message) || re) }; }
    // 12/12a (#111) · Thư nhắc khách trong try/catch riêng (không làm hỏng phần báo ở trên; log không chứa địa chỉ thư)
    let mailRes = null;
    try { mailRes = await expiryMail(Date.now()); }
    catch (me) { console.error("vps-expiry-cron expiryMail", String((me && me.message) || me).replace(/[^\s@<>"']+@[^\s@<>"']+/g, "<email>").slice(0, 200)); mailRes = { error: true }; }
    return res.status(200).json({ ok: true, warned: warn.length, expired: expd.length, sent, relay, mail: mailRes });
  } catch (e) {
    console.error("vps-expiry-cron", e);
    return res.status(500).json({ error: String(e && e.message || e) });
  }
};

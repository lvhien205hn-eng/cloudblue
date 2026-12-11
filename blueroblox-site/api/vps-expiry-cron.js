// Quét máy VPS sắp/đã hết hạn → nhắn về Telegram của shop. Chạy tự động mỗi ngày (Vercel Cron).
// Biến môi trường: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, (CRON_SECRET)
// Lịch đặt trong vercel.json. Vercel tự gửi header Authorization: Bearer <CRON_SECRET> khi chạy cron.
const { sb, tg, esc, whoAmI, same } = require("./_lib");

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
    return res.status(200).json({ ok: true, warned: warn.length, expired: expd.length, sent, relay });
  } catch (e) {
    console.error("vps-expiry-cron", e);
    return res.status(500).json({ error: String(e && e.message || e) });
  }
};

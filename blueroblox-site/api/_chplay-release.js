// 28/12 · #107: API đưa bản app CH Play (.aab ở GitHub Release "chplay-latest") lên Google Play từ trang quản trị.
// Đi qua /api/chplay-release → /api/notify-admin?cr=1 (gói Vercel giới hạn 12 hàm API). Chỉ admin đã xác minh 2 bước.
const { whoAmI, rateLimitKey, body, sb } = require("./_lib");
const { PKG, gp, accessToken } = require("./_play");

const GH_REL_API = "https://api.github.com/repos/lvhien205hn-eng/cloudblue/releases/tags/chplay-latest";
const GH_REL_PAGE = "https://github.com/lvhien205hn-eng/cloudblue/releases/tag/chplay-latest";
const GH_AAB_URL ="https://github.com/lvhien205hn-eng/cloudblue/releases/download/chplay-latest/cloudblue-chplay.aab";
const UP_API = "https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications/" + encodeURIComponent(PKG);
const UA = "CloudBlue-CHPlayRelease/1.0";
const MIN_AAB_BYTES = 1024 * 1024;

// 28/12 · #107: tách số bản & kích thước tệp .aab từ JSON GitHub Release
function parseBuilt(releaseJson) {
  if (!releaseJson || typeof releaseJson !== "object") return null;
  const m = /ban\s+1\.(\d+)/i.exec(String(releaseJson.body || ""));
  if (!m) return null;
  const code = parseInt(m[1], 10);
  if (!Number.isFinite(code) || code <= 0) return null;
  const assets = Array.isArray(releaseJson.assets) ? releaseJson.assets : [];
  const aab = assets.find(a => a && a.name === "cloudblue-chplay.aab") || null;
  const size = aab && Number.isFinite(Number(aab.size)) ? Number(aab.size) : 0;
  const at = String((aab && aab.updated_at) || releaseJson.published_at || "");
  return { ver: "1." + code, code, size, at };
}

// 28/12 · #107: tách số bản đang phát từ chuỗi dạng "245 (1.245)" trong bảng play_track
function parseLive(release) {
  const m = /\((\d+(?:\.\d+)+)\)/.exec(String(release || ""));
  return m ? m[1] : null;
}

// 28/12 · #107: tìm versionCode lớn nhất hiện có trên 1 track Google Play (0 nếu chưa có)
function maxCode(tracksJson, track) {
  const list = Array.isArray(tracksJson)
    ? tracksJson
    : (tracksJson && Array.isArray(tracksJson.tracks) ? tracksJson.tracks : []);
  const t = list.find(x => x && x.track === track);
  if (!t || !Array.isArray(t.releases)) return 0;
  let best = 0;
  for (const r of t.releases) {
    for (const vc of (r && Array.isArray(r.versionCodes) ? r.versionCodes : [])) {
      const n = parseInt(vc, 10);
      if (Number.isFinite(n) && n > best) best = n;
    }
  }
  return best;
}

// 28/12 · #107: dịch mã HTTP + thông báo lỗi Google Play sang mã dễ hiểu
function errCode(status, text) {
  const st = Number(status) || 0;
  const msg = String(text || "");
  if (/version\s*code/i.test(msg) && /already\s+been\s+used/i.test(msg)) return "ALREADY_ON_PLAY";
  if (st === 401 || st === 403) return "PLAY_NO_PERMISSION";
  if (/PLAY_NOT_SETUP|PLAY_SA_JSON/i.test(msg)) return "PLAY_NOT_SETUP";
  return "PLAY_ERR";
}

function gpMsg(j) {
  if (!j) return "";
  if (j.error && typeof j.error === "object" && j.error.message) return String(j.error.message);
  if (typeof j.error === "string") return j.error;
  if (typeof j.raw === "string") return j.raw;
  try { return JSON.stringify(j); } catch (e) { return ""; }
}

function cleanDetail(s) {
  return String(s || "")
    .replace(/Bearer\s+\S+/gi, "Bearer ***")
    .replace(/ya29\.[A-Za-z0-9._-]+/g, "***")
    .replace(/(access_token["']?\s*[:=]\s*["']?)[^\s"',}]+/gi, "$1***")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, 300);
}

function simplifyTracks(tracksJson) {
  const list = tracksJson && Array.isArray(tracksJson.tracks) ? tracksJson.tracks : [];
  return list.map(t => ({
    track: String((t && t.track) || ""),
    releases: (t && Array.isArray(t.releases) ? t.releases : []).map(r => ({
      name: String((r && r.name) || ""),
      versionCodes: Array.isArray(r && r.versionCodes) ? r.versionCodes.map(String) : [],
      status: String((r && r.status) || "")
    }))
  }));
}

async function fetchBuilt() {
  try {
    const r = await fetch(GH_REL_API, {
      headers: { Accept: "application/vnd.github+json", "User-Agent": UA }
    });
    if (r.ok) { const b = parseBuilt(await r.json().catch(() => null)); if (b) return b; }
  } catch (e) {}
  // API GitHub không đăng nhập chỉ 60 lần/giờ mỗi IP (Vercel dùng chung IP) → dự phòng: đọc trang release (có câu "ban 1.xxx")
  try {
    const r = await fetch(GH_REL_PAGE, { headers: { "User-Agent": UA } });
    if (r.ok) return parseBuilt({ body: (await r.text()).slice(0, 400000), assets: [] });
  } catch (e) {}
  return null;
}

async function readPlayTrack() {
  const rows = await sb("/rest/v1/play_track?select=data&id=eq.1");
  const data = (Array.isArray(rows) && rows[0] && rows[0].data) || {};
  const alpha = parseLive(data && data.closed && data.closed.release);
  const prod_locked = (data && data.prod_access && data.prod_access.state) === "locked";
  return { alpha, prod_locked };
}

async function deleteEdit(editId) {
  if (!editId) return;
  try { await gp(`/edits/${encodeURIComponent(editId)}`, { method: "DELETE" }); } catch (e) {}
}

function sendPlayErr(res, status, j, extraCode) {
  const msg = gpMsg(j);
  const code = errCode(status, msg);
  if (code === "ALREADY_ON_PLAY") {
    const out = { ok: false, error: "ALREADY_ON_PLAY" };
    if (extraCode) out.code = extraCode;
    return res.status(409).json(out);
  }
  if (code === "PLAY_NO_PERMISSION") return res.status(403).json({ ok: false, error: "PLAY_NO_PERMISSION" });
  if (code === "PLAY_NOT_SETUP") return res.status(503).json({ ok: false, error: "PLAY_NOT_SETUP" });
  return res.status(502).json({ ok: false, error: "PLAY_ERR", detail: cleanDetail(msg) });
}

// 28/12 · #107: xử lý POST /api/chplay-release ({ do: "info" | "release" })
module.exports = async (req, res) => {
  res.setHeader("Cache-Control", "no-store");
  if (req.method !== "POST") return res.status(405).json({ ok: false, error: "METHOD" });

  let me;
  try { me = await whoAmI(req); } catch (e) { me = null; }
  if (!me || !me.admin || me.locked) return res.status(403).json({ ok: false, error: "NOT_ADMIN" });

  let b;
  try { b = body(req) || {}; } catch (e) { return res.status(400).json({ ok: false, error: "BAD_BODY" }); }

  try {
    if (b.do === "info") {
      const [built, pt] = await Promise.all([
        fetchBuilt().catch(() => null),
        readPlayTrack().catch(() => ({ alpha: null, prod_locked: false }))
      ]);

      let tracks = [], play_err = null, play_detail = "", editId = "";
      try {
        const cr = await gp("/edits", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!cr.ok || !cr.j || !cr.j.id) {
          const msg = gpMsg(cr.j);
          play_err = errCode(cr.status, msg);
          if (play_err === "PLAY_ERR") play_detail = cleanDetail(msg);
        } else {
          editId = String(cr.j.id);
          const tr = await gp(`/edits/${encodeURIComponent(editId)}/tracks`, { method: "GET" });
          if (!tr.ok) {
            const msg = gpMsg(tr.j);
            play_err = errCode(tr.status, msg);
            if (play_err === "PLAY_ERR") play_detail = cleanDetail(msg);
          } else {
            tracks = simplifyTracks(tr.j);
          }
        }
      } catch (e) {
        if (e && e.code === "PLAY_NOT_SETUP") play_err = "PLAY_NOT_SETUP";
        else { play_err = "PLAY_ERR"; play_detail = cleanDetail((e && e.message) || e); }
      } finally {
        await deleteEdit(editId);
      }

      const out = { ok: true, built, live: { alpha: pt.alpha }, prod_locked: pt.prod_locked, tracks };
      if (play_err) { out.play_err = play_err; if (play_detail) out.detail = play_detail; }
      return res.status(200).json(out);
    }

    if (b.do === "release") {
      const track = String(b.track || "").trim();
      if (track !== "alpha" && track !== "production") {
        return res.status(400).json({ ok: false, error: "BAD_TRACK" });
      }
      if (track === "production") {
        const pt = await readPlayTrack();
        if (pt.prod_locked) return res.status(400).json({ ok: false, error: "PROD_LOCKED" });
      }
      if (!(await rateLimitKey("chplay-rel:" + me.uid, 6, 3600))) {
        return res.status(429).json({ ok: false, error: "SLOW_DOWN" });
      }

      const built = await fetchBuilt();
      const expect = String(b.expect || "").trim();
      if (!built || expect !== built.ver) {
        return res.status(409).json({ ok: false, error: "BUILT_CHANGED", built });
      }

      let editId = "", committed = false;
      try {
        const cr = await gp("/edits", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        if (!cr.ok || !cr.j || !cr.j.id) return sendPlayErr(res, cr.status, cr.j, built.code);
        editId = String(cr.j.id);
        const eid = encodeURIComponent(editId);

        const tr = await gp(`/edits/${eid}/tracks`, { method: "GET" });
        if (!tr.ok) return sendPlayErr(res, tr.status, tr.j, built.code);
        const curMax = maxCode(tr.j, track);
        if (curMax >= built.code) {
          return res.status(409).json({ ok: false, error: "ALREADY_ON_PLAY", code: curMax });
        }

        // Tải tệp .aab từ GitHub Release (kiểm kích thước > 1 MB và chữ ký ZIP "PK")
        let aabBuf;
        try {
          const ar = await fetch(GH_AAB_URL, { redirect: "follow", headers: { "User-Agent": UA } });
          if (!ar.ok) return res.status(502).json({ ok: false, error: "AAB_BAD" });
          aabBuf = Buffer.from(await ar.arrayBuffer());
        } catch (e) {
          return res.status(502).json({ ok: false, error: "AAB_BAD" });
        }
        if (aabBuf.length <= MIN_AAB_BYTES || aabBuf[0] !== 0x50 || aabBuf[1] !== 0x4b) {
          return res.status(502).json({ ok: false, error: "AAB_BAD" });
        }

        // Đẩy tệp .aab lên Google Play
        const tok = await accessToken();
        const ur = await fetch(`${UP_API}/edits/${eid}/bundles?uploadType=media`, {
          method: "POST",
          headers: {
            Authorization: "Bearer " + tok,
            "Content-Type": "application/octet-stream",
            Accept: "application/json"
          },
          body: aabBuf
        });
        const ut = await ur.text();
        let uj = {};
        try { uj = ut ? JSON.parse(ut) : {}; } catch (e) { uj = { raw: ut.slice(0, 300) }; }
        if (!ur.ok) return sendPlayErr(res, ur.status, uj, built.code);

        const vc = parseInt(uj && uj.versionCode, 10);
        if (!Number.isFinite(vc) || vc !== built.code) {
          return res.status(409).json({ ok: false, error: "BUILT_CHANGED", built });
        }

        // Gắn versionCode vào kênh phát hành
        const note = typeof b.note === "string" ? b.note.trim().slice(0, 480) : "";
        const rel = {
          versionCodes: [String(vc)],
          status: "completed",
          releaseNotes: note ? [{ language: "vi-VN", text: note }] : undefined
        };
        const putRes = await gp(`/edits/${eid}/tracks/${encodeURIComponent(track)}`, {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ track, releases: [rel] })
        });
        if (!putRes.ok) return sendPlayErr(res, putRes.status, putRes.j, vc);

        // Chốt edit (nếu Google yêu cầu admin tự bấm "Gửi để xem xét" → thử lại với changesNotSentForReview=true)
        let need_send = false;
        let comRes = await gp(`/edits/${eid}:commit`, { method: "POST" });
        if (!comRes.ok && /changesNotSentForReview/i.test(gpMsg(comRes.j))) {
          comRes = await gp(`/edits/${eid}:commit?changesNotSentForReview=true`, { method: "POST" });
          if (comRes.ok) need_send = true;
        }
        if (!comRes.ok) return sendPlayErr(res, comRes.status, comRes.j, vc);

        committed = true;
        return res.status(200).json({ ok: true, code: vc, ver: "1." + vc, track, need_send });
      } catch (e) {
        if (e && e.code === "PLAY_NOT_SETUP") return res.status(503).json({ ok: false, error: "PLAY_NOT_SETUP" });
        return res.status(500).json({ ok: false, error: "SERVER" });
      } finally {
        if (editId && !committed) await deleteEdit(editId);
      }
    }

    return res.status(400).json({ ok: false, error: "BAD_ACTION" });
  } catch (e) {
    return res.status(500).json({ ok: false, error: "SERVER" });
  }
};

module.exports._t = { parseBuilt, parseLive, maxCode, errCode };

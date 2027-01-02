/* google.js — trang /google: « Tiếp tục với Google » (02/01/2027 · #169 + #178)
   Nút ở web / app mở /google?ve=<đường quay về> → sang Google chọn Gmail → Google trả về /google#id_token=… → đổi lấy phiên CloudBlue → quay về.
   Giữ chắc: state + nonce dùng 1 lần, mã xoá khỏi thanh địa chỉ ngay, chỉ quay về trong chính trang này, chữ hiện ra luôn qua textContent, không thư viện ngoài. */
(function () {
  "use strict";
  const SB = "https://nprftgodswlpzomcttal.supabase.co", KEY = "sb_publishable_qfNcnOMv70nq5LIlYXDJzg_UtdWHVze";        // khoá công khai, giống play.html (config.js không được đưa lên web)
  const CID = "358719362498-plm7des1it5j93iigv8urte8dn7akg9l.apps.googleusercontent.com";
  const LUU = "sb-" + new URL(SB).hostname.split(".")[0] + "-auth-token", TT = "cbgg:", HAN = 15 * 60000;
  const may = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);                       // chỉ máy thử mới được đổi địa chỉ Google
  const IDP = may && window.CB_IDP || "https://accounts.google.com/o/oauth2/v2/auth";
  const $ = id => document.getElementById(id), ua = navigator.userAgent;
  const ls = { get: k => { try { return localStorage.getItem(k); } catch (e) { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); return true; } catch (e) { return false; } }, del: k => { try { localStorage.removeItem(k); } catch (e) {} } };
  const q = new URLSearchParams(location.search), h = new URLSearchParams(location.hash.slice(1));
  const LANG = (v => v === "en" || v === "vi" ? v : /^vi\b/i.test(navigator.language || "") ? "vi" : "en")(ls.get("br_lang"));
  const L = (vi, en) => LANG === "en" ? en : vi;
  document.documentElement.lang = LANG; document.title = L("Đăng nhập bằng Google — CloudBlue", "Sign in with Google — CloudBlue");

  /* ---------- vẽ ---------- */
  const cho = t => { $("tin").hidden = true; $("cho").hidden = false; $("cho-t").textContent = t; };
  function tin(tieu, cau, nut) {
    $("cho").hidden = true; $("tin").hidden = false; $("f-mk").hidden = true; $("tin-h").textContent = tieu; $("tin-p").textContent = cau || ""; $("tin-p").hidden = !cau;
    const o = $("nut"); o.textContent = "";
    for (const [chu, lam, lop] of nut || []) { const b = document.createElement("button"); b.type = "button"; b.className = lop || ""; b.textContent = chu; b.onclick = lam; o.appendChild(b); }
  }
  /* chỉ cho quay về trang trong chính website này */
  function duongVe(v) { try { const u = new URL(String(v || "/"), location.origin); return u.origin === location.origin && !/^\/google(\.html|\/|$)/i.test(u.pathname) ? u.pathname + u.search + u.hash : "/"; } catch (e) { return "/"; } }
  const veTrang = v => location.replace(duongVe(v));
  const hex = n => Array.from(crypto.getRandomValues(new Uint8Array(n)), x => x.toString(16).padStart(2, "0")).join("");
  const sha = async s => Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s))), x => x.toString(16).padStart(2, "0")).join("");

  /* ---------- gọi máy chủ ---------- */
  async function goi(duong, than, the, cach) {
    const ac = new AbortController(), t = setTimeout(() => ac.abort(), 20000);
    try {
      const r = await fetch(SB + duong, { method: cach || "POST", signal: ac.signal, cache: "no-store", headers: Object.assign({ apikey: KEY, "Content-Type": "application/json" }, the ? { Authorization: "Bearer " + the } : {}), body: than === undefined ? undefined : JSON.stringify(than) });
      let j = null; try { j = await r.json(); } catch (e) {}
      return { ok: r.ok, ma: r.status, j };
    } catch (e) { return { ok: false, ma: 0, j: null }; } finally { clearTimeout(t); }
  }
  const rpc = (ten, than, the) => goi("/rest/v1/rpc/" + ten, than || {}, the);
  const ra = the => { try { fetch(SB + "/auth/v1/logout?scope=local", { method: "POST", keepalive: true, headers: { apikey: KEY, Authorization: "Bearer " + the } }).catch(() => {}); } catch (e) {} };   // keepalive: rời trang rồi vẫn gửi xong
  const loiChu = r => String((r.j && (r.j.msg || r.j.message || r.j.error_description)) || "");

  /* ---------- lỗi → câu dễ hiểu ---------- */
  function baoLoi(r, st) {
    const m = loiChu(r), k = /\[([A-Z_]+)(?::([^\]]*))?\]/.exec(m), ma = k ? k[1] : "", them = k && k[2] || "", ve = st && st.ve;
    const lai = [L("Chọn Gmail khác", "Choose another Gmail"), () => batDau(st), "chinh"], thoi = [L("Quay lại", "Go back"), () => veTrang(ve)];
    if (ma === "MAIL_TRUNG") return tin(L("Hộp thư này đã có tài khoản", "This mailbox already has an account"),
      them ? L("Tài khoản của bạn đang dùng địa chỉ " + them + ". Hãy đăng nhập bằng địa chỉ đó và mật khẩu, rồi vào Bảo mật, bấm Liên kết Google.", "Your account uses the address " + them + ". Log in with it and your password, then open Security and tap Link Google.")
        : L("Hãy đăng nhập hoặc bấm Quên mật khẩu.", "Log in or use Forgot password."), [[L("Về trang đăng nhập", "Go to log in"), () => veTrang(ve), "chinh"], [L("Chọn Gmail khác", "Choose another Gmail"), () => batDau(st)]]);
    if (ma === "QUA_NHIEU") return tin(L("Mạng của bạn vừa tạo nhiều tài khoản", "Too many new accounts from your network"), L("Thử lại sau 1 giờ, hoặc đổi sang mạng khác.", "Try again in an hour, or switch to another network."), [thoi]);
    if (ma === "DANG_CHAN") return tin(L("Shop đang chặn tạo tài khoản hàng loạt", "We are blocking mass sign-ups right now"), L("Thử lại sau ít phút.", "Please try again in a few minutes."), [lai, thoi]);
    if (ma === "TAM_DUNG") return tin(L("Shop đang tạm dừng nhận tài khoản mới", "New sign-ups are paused"), L("Thử lại sau nhé.", "Please try again later."), [thoi]);
    if (ma === "TEN_CAM") return tin(L("Gmail này không dùng được", "This Gmail can't be used"), L("Tên hoặc mail này giống tên của shop. Hãy chọn Gmail khác.", "This name or email looks like the shop's name. Please choose another one."), [lai, thoi]);
    if (/identity_already_exists|already linked/i.test(m + (r.j && r.j.error_code || ""))) return tin(L("Gmail này đã nối với tài khoản khác", "This Gmail is linked to another account"), L("Hãy chọn Gmail khác.", "Please choose another one."), [lai, thoi]);
    if (r.ma === 0) return tin(L("Mạng đang chập chờn", "Your connection dropped"), L("Kiểm tra mạng rồi bấm thử lại.", "Check your connection and try again."), [[L("Thử lại", "Try again"), () => batDau(st), "chinh"], thoi]);
    if (r.ma === 429) return tin(L("Thử quá nhiều lần", "Too many attempts"), L("Đợi vài phút rồi thử lại.", "Wait a few minutes and try again."), [thoi]);
    if (/ban|locked/i.test((r.j && r.j.error_code) || "")) return biKhoa(ve);
    if (/provider.*(disabled|not enabled)/i.test(m)) return tin(L("Đăng nhập Google đang tạm tắt", "Google sign-in is off right now"), L("Hãy dùng email và mật khẩu.", "Please use your email and password."), [thoi]);
    return tin(L("Chưa nối được Google với tài khoản này", "Couldn't connect Google to this account"),
      L("Nếu mail này đã có tài khoản, hãy đăng nhập bằng mật khẩu rồi vào Bảo mật, bấm Liên kết Google.", "If this email already has an account, log in with your password, then open Security and tap Link Google."), [lai, thoi]);
  }
  const biKhoa = ve => tin(L("Tài khoản đang bị khoá", "This account is locked"), L("Liên hệ hỗ trợ của CloudBlue để được mở lại.", "Contact CloudBlue support to reopen it."), [[L("Quay lại", "Go back"), () => veTrang(ve)]]);

  /* ---------- 1. sang Google ---------- */
  const trongApp = () => /FBAN|FBAV|FB_IAB|Instagram|Zalo|MicroMessenger|\bLine\/|TikTok|musical_ly|Bytedance|Snapchat|Messenger|; wv\)/i.test(ua) || (/iPhone|iPad|iPod/.test(ua) && !/Safari\//.test(ua) && navigator.standalone !== true);
  function moNgoai() {
    const u = location.origin + "/google" + location.search, and = /Android/i.test(ua);
    const mo = () => { location.href = and ? "intent://" + u.replace(/^https?:\/\//, "") + "#Intent;scheme=https;package=com.android.chrome;S.browser_fallback_url=" + encodeURIComponent(u) + ";end" : "x-safari-" + u; };
    const chep = async e => { const b = e.currentTarget; try { await navigator.clipboard.writeText(u); } catch (x) { const i = document.createElement("input"); i.value = u; document.body.appendChild(i); i.select(); try { document.execCommand("copy"); } catch (y) {} i.remove(); } b.textContent = L("Đã chép, mở trình duyệt rồi dán", "Copied. Open your browser and paste"); };
    tin(and ? L("Mở bằng Chrome để dùng Google", "Open in Chrome to use Google") : L("Mở bằng Safari để dùng Google", "Open in Safari to use Google"),
      L("Google không cho đăng nhập trong trình duyệt của Facebook, Zalo và các app khác.", "Google blocks sign-in inside the browsers of Facebook, Zalo and other apps."),
      [[and ? L("Mở bằng Chrome", "Open in Chrome") : L("Mở bằng Safari", "Open in Safari"), mo, "chinh"], [L("Chép đường dẫn", "Copy the link"), chep], [L("Dùng email và mật khẩu", "Use email and password"), () => veTrang(q.get("ve"))]]);
  }
  async function batDau(cu) {
    cho(L("Đang mở Google…", "Opening Google…"));
    let app = null;
    if (cu) app = cu.app;
    else if (q.get("app")) {
      const pk = q.get("pk");                                                                // 02/01 · #169 + #178: phân biệt bản web / CH Play khi trả về Android
      app = { k: q.get("app"), c: q.get("c") || "", s: q.get("s") || "", p: +q.get("p") || 0, pk: pk === "play" || pk === "web" ? pk : "" };
      if (!/^(android|pc)$/.test(app.k) || !/^[A-Za-z0-9_-]{43}$/.test(app.c) || !/^[A-Za-z0-9_-]{8,64}$/.test(app.s) || (app.k === "pc" && !(app.p >= 1024 && app.p <= 65535))) return tin(L("Đường dẫn không đúng", "This link isn't valid"), L("Mở lại từ app CloudBlue giúp mình.", "Please open it again from the CloudBlue app."));
    }
    if (!window.crypto || !crypto.subtle) return tin(L("Trình duyệt quá cũ", "Your browser is too old"), L("Hãy dùng email và mật khẩu, hoặc mở bằng Chrome / Safari mới.", "Use your email and password, or a current Chrome / Safari."), [[L("Quay lại", "Go back"), () => veTrang(q.get("ve"))]]);
    try { for (let i = localStorage.length - 1; i >= 0; i--) { const k = localStorage.key(i); if (k && k.startsWith(TT)) { let o = {}; try { o = JSON.parse(ls.get(k)) || {}; } catch (e) {} if (!(Date.now() - o.t < HAN)) ls.del(k); } } } catch (e) {}
    const st = hex(16), n = hex(24), tt = { t: Date.now(), n, ve: cu ? cu.ve : duongVe(q.get("ve")), noi: cu ? cu.noi : q.get("noi") === "1", app };
    if (!ls.set(TT + st, JSON.stringify(tt))) return tin(L("Trình duyệt đang chặn lưu dữ liệu", "Your browser is blocking storage"), L("Tắt chế độ riêng tư rồi thử lại, hoặc dùng email và mật khẩu.", "Turn off private mode and try again, or use email and password."), [[L("Quay lại", "Go back"), () => veTrang(tt.ve)]]);
    const u = new URL(IDP);
    for (const [k, v] of Object.entries({ client_id: CID, redirect_uri: location.origin + "/google", response_type: "id_token", scope: "openid email profile", nonce: await sha(n), state: st, prompt: "select_account", hl: LANG })) u.searchParams.set(k, v);
    location.replace(u.href);
  }

  /* ---------- 2. Google trả về ---------- */
  async function nhan() {
    const the = h.get("id_token"), st = h.get("state") || "", loi = h.get("error");
    history.replaceState(null, "", "/google");                                               // mã không nằm lại trên thanh địa chỉ / lịch sử
    let tt = null; if (/^[0-9a-f]{32}$/.test(st)) { try { tt = JSON.parse(ls.get(TT + st)); } catch (e) {} ls.del(TT + st); }
    if (!tt || !(Date.now() - tt.t < HAN)) return tin(L("Lượt đăng nhập đã hết hạn", "This sign-in has expired"), L("Bấm lại để chọn Gmail.", "Tap again to choose your Gmail."), [[L("Tiếp tục với Google", "Continue with Google"), () => batDau(), "gg"], [L("Quay lại", "Go back"), () => veTrang("/")]]);
    if (loi || !the) return loi === "access_denied" ? veTrang(tt.ve) : tin(L("Google chưa cho đăng nhập", "Google didn't sign you in"), L("Bấm thử lại giúp mình.", "Please try again."), [[L("Thử lại", "Try again"), () => batDau(tt), "chinh"], [L("Quay lại", "Go back"), () => veTrang(tt.ve)]]);
    cho(tt.noi ? L("Đang nối Google…", "Linking Google…") : L("Đang vào tài khoản…", "Signing you in…"));
    const than = { provider: "google", id_token: the, nonce: tt.n }; let phien = null;
    if (tt.noi) {
      try { phien = JSON.parse(ls.get(LUU)); } catch (e) {}
      if (!phien || !phien.access_token) return tin(L("Bạn chưa đăng nhập", "You're not logged in"), L("Đăng nhập rồi vào Bảo mật, bấm Liên kết Google.", "Log in, then open Security and tap Link Google."), [[L("Quay lại", "Go back"), () => veTrang(tt.ve), "chinh"]]);
      than.link_identity = true;
    }
    const r = await goi("/auth/v1/token?grant_type=id_token", than, phien && phien.access_token);
    if (!r.ok || !r.j || !r.j.access_token) return baoLoi(r, tt);
    await sauKhiVao(r.j, tt);
  }
  async function sauKhiVao(p, tt) {
    let a = await rpc("google_after", {}, p.access_token); if (!a.ok) a = await rpc("google_after", {}, p.access_token);
    if (!a.ok || !a.j) { ra(p.access_token); return baoLoi({ ma: a.ma === 429 ? 429 : 0 }, tt); }
    if (a.j.khoa) { ra(p.access_token); return biKhoa(tt.ve); }
    if (a.j.can_hoi) return hoi(p, tt, a.j);
    await xong(p, tt, a.j);
  }

  /* ---------- 3. mail đã có tài khoản từ trước: chứng minh 1 lần ---------- */
  function hoi(p, tt, a) {
    let moi = false; const f = $("f-mk"), p1 = $("f-p1"), p2 = $("f-p2"), er = $("f-loi"), ok = $("f-ok");
    $("f-mail").value = a.email || "";
    const ve = () => {
      tin(moi ? L("Đặt mật khẩu mới", "Set a new password") : L("Mail này đã có tài khoản CloudBlue", "This email already has a CloudBlue account"),
        moi ? L("Google đã xác nhận bạn là chủ hộp thư này. Đặt mật khẩu mới là vào được ngay, các thiết bị khác đang đăng nhập sẽ bị đăng xuất.", "Google confirmed that this mailbox is yours. Set a new password to get in. Other signed-in devices will be signed out.")
          : L("Nhập mật khẩu của " + (a.email || "tài khoản") + " một lần để nối với Google. Những lần sau chỉ cần bấm Google là vào.", "Enter the password of " + (a.email || "your account") + " once to link it with Google. After that, one tap is enough."));
      f.hidden = false; er.textContent = ""; p1.value = p2.value = "";
      $("f-l1").firstElementChild.textContent = moi ? L("Mật khẩu mới (ít nhất 8 ký tự)", "New password (at least 8 characters)") : L("Mật khẩu", "Password"); p1.autocomplete = moi ? "new-password" : "current-password"; p1.minLength = moi ? 8 : 1;
      $("f-l2").hidden = !moi; $("f-l2").firstElementChild.textContent = L("Nhập lại mật khẩu mới", "Repeat new password"); p2.required = moi;
      ok.textContent = moi ? L("Lưu và vào", "Save and continue") : L("Nối và vào", "Link and continue");
      $("f-doi").textContent = moi ? L("Mình nhớ mật khẩu cũ", "I remember my password") : L("Không nhớ mật khẩu", "I forgot my password"); p1.focus();
    };
    $("f-doi").onclick = () => { moi = !moi; ve(); };
    f.onsubmit = async e => {
      e.preventDefault(); er.textContent = ""; ok.disabled = true;
      try {
        if (!moi) {
          const r = await goi("/auth/v1/token?grant_type=password", { email: a.email, password: p1.value });
          if (!r.ok || !r.j || !r.j.access_token) { er.textContent = r.ma === 429 ? L("Thử quá nhiều lần. Đợi vài phút rồi thử lại.", "Too many attempts. Wait a few minutes and try again.") : r.ma ? L("Mật khẩu không đúng.", "Wrong password.") : L("Mạng đang chập chờn, thử lại giúp mình.", "Connection problem, please try again."); return; }
          const x = await rpc("google_xong", { p_cach: "mk" }, r.j.access_token); if (!x.ok) { er.textContent = L("Chưa lưu được, thử lại giúp mình.", "Couldn't save, please try again."); return; }
          ra(p.access_token); await xong(r.j, tt, a);
        } else {
          if (p1.value.length < 8) { er.textContent = L("Mật khẩu mới cần ít nhất 8 ký tự.", "The new password needs at least 8 characters."); return; }
          if (p1.value !== p2.value) { er.textContent = L("Hai mật khẩu không khớp.", "The passwords don't match."); return; }
          const r = await goi("/auth/v1/user", { password: p1.value }, p.access_token, "PUT"), trung = r.j && r.j.error_code === "same_password";
          if (!r.ok) { er.textContent = trung ? L("Đây chính là mật khẩu đang dùng. Bấm « Mình nhớ mật khẩu cũ » rồi nhập lại là xong.", "That is your current password. Tap « I remember my password » and enter it.") : r.j && r.j.error_code === "weak_password" ? L("Mật khẩu quá yếu. Dùng ít nhất 8 ký tự, có cả chữ và số.", "That password is too weak. Use at least 8 characters with letters and numbers.") : L("Chưa lưu được, thử lại giúp mình.", "Couldn't save, please try again."); return; }
          const x = await rpc("google_xong", { p_cach: "moi" }, p.access_token); if (!x.ok) { er.textContent = L("Chưa lưu được, thử lại giúp mình.", "Couldn't save, please try again."); return; }
          await xong(p, tt, a);
        }
      } finally { ok.disabled = false; }
    };
    ve();
  }

  /* ---------- 4. xong: ghi phiên rồi quay về (hoặc trao cho app) ---------- */
  async function xong(p, tt, a) {
    if (tt.app) return traoApp(p, tt);
    cho(L("Xong, đang vào CloudBlue…", "Done, opening CloudBlue…"));
    if (!p.expires_at) p.expires_at = Math.floor(Date.now() / 1000) + (+p.expires_in || 3600);
    ls.del("cb_list_v1");                                                                    // danh sách máy lưu tạm của tài khoản trước
    if (!ls.set(LUU, JSON.stringify(p))) return tin(L("Trình duyệt đang chặn lưu dữ liệu", "Your browser is blocking storage"), L("Tắt chế độ riêng tư rồi thử lại.", "Turn off private mode and try again."), [[L("Quay lại", "Go back"), () => veTrang(tt.ve)]]);
    try { sessionStorage.setItem("cb_gg", JSON.stringify({ k: tt.noi ? "noi" : a.moi ? "moi" : "vao", ten: a.ten || "", t: Date.now() })); } catch (e) {}
    veTrang(tt.ve);
  }
  async function traoApp(p, tt) {
    cho(L("Đang trả về app CloudBlue…", "Returning to the CloudBlue app…"));
    const r = await rpc("app_vao_gui", { p_khoa: tt.app.c, p_rt: p.refresh_token, p_app: tt.app.k }, p.access_token);
    if (!r.ok || typeof r.j !== "string") return baoLoi({ ma: r.ma === 429 ? 429 : 0 }, tt);
    const t = "?code=" + encodeURIComponent(r.j) + "&s=" + encodeURIComponent(tt.app.s);
    if (tt.app.k === "pc") return location.replace("http://127.0.0.1:" + tt.app.p + "/cb" + t);
    const pk = tt.app.pk === "play" || tt.app.pk === "web" ? tt.app.pk : "";
    const u = pk && ua.includes("Chrome/") ? "intent://google" + t + "#Intent;scheme=blueroblox;package=" + (pk === "play" ? "vn.cloudblue.app" : "shop.blueroblox.app") + ";end" : "blueroblox://google" + t;
    const mo = () => { location.href = u; };
    tin(L("Đã đăng nhập", "You're signed in"), L("Bấm nút dưới để về app CloudBlue.", "Tap below to return to the CloudBlue app."), [[L("Mở app CloudBlue", "Open the CloudBlue app"), mo, "chinh"]]); mo();
  }

  if (h.has("id_token") || h.has("error") || h.has("state")) nhan(); else if (trongApp()) moNgoai(); else batDau();
})();

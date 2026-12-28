# -*- coding: utf-8 -*-
"""28/12 · #107: Kiểm tĩnh + kiểm động (Node, mock toàn bộ mạng & _lib) cho tính năng tự đẩy CH Play (.aab).
   Chạy:  python .github/app-check/test_chplay_release.py [thư mục gốc repo]"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
API_REL = os.path.join(ROOT, "blueroblox-site", "api", "_chplay-release.js")
API_PLAY = os.path.join(ROOT, "blueroblox-site", "api", "_play.js")
API_NOTIFY = os.path.join(ROOT, "blueroblox-site", "api", "notify-admin.js")
VERCEL_JSON = os.path.join(ROOT, "blueroblox-site", "vercel.json")
IDX_PATH = os.path.join(ROOT, "blueroblox-site", "index.html")

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✓", name)
    else:
        FAIL += 1
        print("  ✗", name, "→", str(detail)[:300])


def rd(path):
    if not os.path.isfile(path):
        return ""
    with open(path, encoding="utf-8") as f:
        return f.read().replace("\r\n", "\n")


print("1. Kiểm tĩnh các tệp CH Play release (#107)")
ck("Tồn tại blueroblox-site/api/_chplay-release.js", os.path.isfile(API_REL), API_REL)
src_rel = rd(API_REL)
src_play = rd(API_PLAY)
src_notify = rd(API_NOTIFY)
src_vercel = rd(VERCEL_JSON)
src_idx = rd(IDX_PATH)

ck('notify-admin.js có dispatch cr === "1" → _chplay-release',
   'req.query.cr === "1"' in src_notify and 'require("./_chplay-release")' in src_notify)

vc_obj = None
try:
    vc_obj = json.loads(src_vercel)
except Exception as exc:
    vc_obj = None
ck("vercel.json hợp lệ JSON", isinstance(vc_obj, dict))
if isinstance(vc_obj, dict):
    rws = vc_obj.get("rewrites") or []
    has_rw = any(
        isinstance(x, dict)
        and x.get("source") == "/api/chplay-release"
        and x.get("destination") == "/api/notify-admin?cr=1"
        for x in rws
    )
    ck("vercel.json có rewrite /api/chplay-release → /api/notify-admin?cr=1", has_rw, rws)
    md = ((vc_obj.get("functions") or {}).get("api/notify-admin.js") or {}).get("maxDuration")
    ck("vercel.json đặt maxDuration của api/notify-admin.js = 60", md == 60, md)

m_exp = re.search(r"module\.exports\s*=\s*\{[^}]*\}", src_play)
ck("_play.js export accessToken", bool(m_exp) and "accessToken" in m_exp.group(0), m_exp.group(0) if m_exp else "")

ck('index.html có đủ phần tử #cr-go, #cr-track, #cr-info',
   'id="cr-go"' in src_idx and 'id="cr-track"' in src_idx and 'id="cr-info"' in src_idx)
# 28/12 · #107: id của khối mới KHÔNG được trùng id có sẵn trong trang ($(id) chỉ lấy phần tử đầu tiên)
for _id in ("cr-box", "cr-info", "cr-track", "crp-note", "cr-go", "cr-reload", "cr-msg"):
    ck("id #" + _id + " chỉ có 1 lần trong index.html", src_idx.count('id="' + _id + '"') == 1, src_idx.count('id="' + _id + '"'))
ck('ô « Có gì mới » đọc đúng #crp-note', '$("crp-note").value' in src_idx and '$("cr-note").value' not in src_idx)
ck('index.html gọi "/api/chplay-release"', '"/api/chplay-release"' in src_idx)
ck("index.html có xác nhận confirm(...) trước khi đẩy",
   re.search(r"confirm\s*\(\s*`Đưa bản ", src_idx) is not None)

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
IPV4_RE = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b")
ck("_chplay-release.js không lộ email hay địa chỉ IP",
   not EMAIL_RE.findall(src_rel) and not IPV4_RE.findall(src_rel))

node_bin = shutil.which("node")
if node_bin:
    print("2. Kiểm động bằng Node (hàm thuần _t + mô phỏng đầy đủ handler)")
    node_script = r"""
const crypto = require("crypto");
const path = require("path");

const relPath = path.resolve(process.argv[1]);
const libPath = path.resolve(path.dirname(relPath), "_lib.js");

// Tạo khoá RSA tạm trong bộ nhớ để _play.accessToken() ký JWT thật mà không đụng mạng
const { privateKey } = crypto.generateKeyPairSync("rsa", { modulusLength: 2048 });
const pem = privateKey.export({ type: "pkcs8", format: "pem" });
process.env.PLAY_SA_JSON = JSON.stringify({ client_email: "sa-unit-test", private_key: pem });
process.env.PLAY_PACKAGE = "vn.cloudblue.app";
process.env.SUPABASE_URL = "https://mock-sb.invalid";
process.env.SUPABASE_SERVICE_ROLE_KEY = "mock-key";

const state = {
  who: { uid: "adm-1", admin: true, locked: false },
  rlAllow: true,
  prodLocked: true,
  liveRelease: "245 (1.245)",
  builtBody: "CloudBlue cho CH Play (vn.cloudblue.app) - ban 1.248. Tai file cloudblue-chplay.aab.",
  tracksOnPlay: [{ track: "alpha", releases: [{ name: "1.245", versionCodes: ["245"], status: "completed" }] }],
  uploadStatus: 200,
  uploadBody: { versionCode: 248 },
  putStatus: 200,
  putBody: {},
  commitFailOnce: false,
  calls: [],
};

// Mock _lib.js trong require.cache trước khi require _chplay-release.js
require.cache[libPath] = {
  id: libPath,
  filename: libPath,
  loaded: true,
  exports: {
    whoAmI: async () => state.who,
    rateLimitKey: async () => state.rlAllow,
    body: req => typeof req.body === "string" ? JSON.parse(req.body || "{}") : (req.body || {}),
    sb: async p => {
      if (String(p).includes("play_track")) {
        return [{
          data: {
            closed: { release: state.liveRelease },
            prod_access: { state: state.prodLocked ? "locked" : "open" },
          }
        }];
      }
      return [];
    },
  },
};

// Tạo buffer .aab giả bắt đầu bằng "PK" dài 2 MB
const fakeAab = Buffer.alloc(2 * 1024 * 1024, 0x41);
fakeAab[0] = 0x50; fakeAab[1] = 0x4b;

function mkRes(status, data, isBuf) {
  return {
    ok: status >= 200 && status < 300,
    status,
    async json() { return data; },
    async text() { return typeof data === "string" ? data : JSON.stringify(data); },
    async arrayBuffer() { return data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength); },
  };
}

let commitTry = 0;
global.fetch = async (url, opt = {}) => {
  const u = String(url);
  const m = String(opt.method || "GET").toUpperCase();
  state.calls.push(m + " " + u);

  if (u === "https://oauth2.googleapis.com/token") {
    return mkRes(200, { access_token: "fake-google-tok", expires_in: 3600 });
  }
  if (u.includes("api.github.com/repos/") && u.includes("/releases/tags/chplay-latest")) {
    return mkRes(200, {
      body: state.builtBody,
      assets: [{ name: "cloudblue-chplay.aab", size: fakeAab.length, updated_at: "2026-12-28T06:00:00Z" }],
    });
  }
  if (u.includes("github.com/") && u.endsWith("/cloudblue-chplay.aab")) {
    return mkRes(200, fakeAab, true);
  }
  if (m === "POST" && u.endsWith("/edits")) {
    return mkRes(200, { id: "edit-107" });
  }
  if (m === "GET" && u.endsWith("/edits/edit-107/tracks")) {
    return mkRes(200, { tracks: state.tracksOnPlay });
  }
  if (m === "DELETE" && u.endsWith("/edits/edit-107")) {
    return mkRes(204, "");
  }
  if (m === "POST" && u.includes("/upload/") && u.includes("/edits/edit-107/bundles")) {
    return mkRes(state.uploadStatus, state.uploadBody);
  }
  if (m === "PUT" && /\/edits\/edit-107\/tracks\/(alpha|production)$/.test(u)) {
    return mkRes(state.putStatus, state.putBody);
  }
  if (m === "POST" && u.includes("/edits/edit-107:commit")) {
    commitTry++;
    if (state.commitFailOnce && !u.includes("changesNotSentForReview=true")) {
      return mkRes(400, { error: { message: "Changes cannot be sent for review automatically. Please set changesNotSentForReview." } });
    }
    return mkRes(200, { id: "edit-107" });
  }
  return mkRes(404, { error: { message: "UNMOCKED " + m + " " + u } });
};

const handler = require(relPath);
const T = handler._t;

function makeRes() {
  const out = { status: 0, body: null, headers: {} };
  const res = {
    setHeader(k, v) { out.headers[k] = v; },
    status(c) { out.status = c; return res; },
    json(d) { out.body = d; return res; },
  };
  return { res, out };
}

(async () => {
  const out = {};

  // Kiểm hàm thuần _t
  out.pure = {
    built: T.parseBuilt({
      body: "CloudBlue cho CH Play (vn.cloudblue.app) - ban 1.248. Tai file ...",
      assets: [{ name: "cloudblue-chplay.aab", size: 18874368, updated_at: "2026-12-28T05:30:00Z" }],
    }),
    live: T.parseLive("245 (1.245)"),
    maxA: T.maxCode({ tracks: [{ track: "alpha", releases: [{ versionCodes: ["240", "245"] }, { versionCodes: ["247"] }] }] }, "alpha"),
    maxEmpty: T.maxCode({ tracks: [] }, "alpha"),
    err403: T.errCode(403),
    errUsed: T.errCode(403, "Version code 248 has already been used."),
    errOther: T.errCode(500, "Internal"),
  };

  // (1) Không phải admin → 403
  state.who = { uid: "u-1", admin: false, locked: false };
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "info" } }, r.res);
    out.notAdmin = { status: r.out.status, body: r.out.body };
  }

  // (2) info → built.ver "1.248", live.alpha "1.245", có DELETE edit
  state.who = { uid: "adm-1", admin: true, locked: false };
  state.calls.length = 0;
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "info" } }, r.res);
    out.info = {
      status: r.out.status,
      body: r.out.body,
      deleted: state.calls.some(c => c.startsWith("DELETE ") && c.endsWith("/edits/edit-107")),
    };
  }

  // (3) release đúng → 200 code 248, đúng thứ tự edits → upload → PUT tracks/alpha → :commit
  state.calls.length = 0;
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "alpha", expect: "1.248", note: "Cap nhat moi" } }, r.res);
    const iEdit = state.calls.findIndex(c => c.startsWith("POST ") && c.endsWith("/edits"));
    const iUp = state.calls.findIndex(c => c.startsWith("POST ") && c.includes("/upload/") && c.includes("/bundles"));
    const iPut = state.calls.findIndex(c => c.startsWith("PUT ") && c.endsWith("/edits/edit-107/tracks/alpha"));
    const iCom = state.calls.findIndex(c => c.startsWith("POST ") && c.endsWith("/edits/edit-107:commit"));
    out.releaseOk = {
      status: r.out.status,
      body: r.out.body,
      orderOk: iEdit >= 0 && iEdit < iUp && iUp < iPut && iPut < iCom,
      deleted: state.calls.some(c => c.startsWith("DELETE ")),
    };
  }

  // (3b) commit báo changesNotSentForReview → tự thử lại ?changesNotSentForReview=true → need_send: true
  state.calls.length = 0;
  state.commitFailOnce = true;
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "alpha", expect: "1.248" } }, r.res);
    out.needSend = { status: r.out.status, body: r.out.body };
  }
  state.commitFailOnce = false;

  // (4) expect sai → 409 BUILT_CHANGED
  state.calls.length = 0;
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "alpha", expect: "1.247" } }, r.res);
    out.expectWrong = { status: r.out.status, body: r.out.body };
  }

  // (5) track đã có 248 → 409 ALREADY_ON_PLAY + có DELETE edit
  state.calls.length = 0;
  state.tracksOnPlay = [{ track: "alpha", releases: [{ versionCodes: ["248"], status: "completed" }] }];
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "alpha", expect: "1.248" } }, r.res);
    out.already = {
      status: r.out.status,
      body: r.out.body,
      deleted: state.calls.some(c => c.startsWith("DELETE ") && c.endsWith("/edits/edit-107")),
    };
  }
  state.tracksOnPlay = [{ track: "alpha", releases: [{ versionCodes: ["245"], status: "completed" }] }];

  // (6) Google 403 ở bước upload → PLAY_NO_PERMISSION + có gọi DELETE edit
  state.calls.length = 0;
  state.uploadStatus = 403;
  state.uploadBody = { error: { message: "The caller does not have permission" } };
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "alpha", expect: "1.248" } }, r.res);
    out.google403 = {
      status: r.out.status,
      body: r.out.body,
      deleted: state.calls.some(c => c.startsWith("DELETE ") && c.endsWith("/edits/edit-107")),
    };
  }
  state.uploadStatus = 200;
  state.uploadBody = { versionCode: 248 };

  // (7) production khi prod_access.state === "locked" → 400 PROD_LOCKED
  state.calls.length = 0;
  state.prodLocked = true;
  {
    const r = makeRes();
    await handler({ method: "POST", body: { do: "release", track: "production", expect: "1.248" } }, r.res);
    out.prodLocked = { status: r.out.status, body: r.out.body };
  }

  process.stdout.write(JSON.stringify(out));
})().catch(e => {
  process.stderr.write(String((e && e.stack) || e));
  process.exit(2);
});
"""
    proc = subprocess.run(
        [node_bin, "-e", node_script, API_REL],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
    )
    ck("Chạy kiểm động Node không lỗi", proc.returncode == 0, proc.stderr or proc.stdout)
    if proc.returncode == 0:
        res = json.loads(proc.stdout)
        p = res["pure"]
        ck('_t.parseBuilt("…ban 1.248…") → ver "1.248", code 248',
           bool(p["built"]) and p["built"]["ver"] == "1.248" and p["built"]["code"] == 248, p["built"])
        ck('_t.parseLive("245 (1.245)") → "1.245"', p["live"] == "1.245", p["live"])
        ck("_t.maxCode tìm đúng versionCode lớn nhất (247) và 0 khi rỗng",
           p["maxA"] == 247 and p["maxEmpty"] == 0, (p["maxA"], p["maxEmpty"]))
        ck("_t.errCode(403) → PLAY_NO_PERMISSION; version code already used → ALREADY_ON_PLAY",
           p["err403"] == "PLAY_NO_PERMISSION" and p["errUsed"] == "ALREADY_ON_PLAY" and p["errOther"] == "PLAY_ERR",
           (p["err403"], p["errUsed"], p["errOther"]))

        na = res["notAdmin"]
        ck("Không phải admin → 403 NOT_ADMIN",
           na["status"] == 403 and (na["body"] or {}).get("error") == "NOT_ADMIN", na)

        inf = res["info"]
        ib = inf["body"] or {}
        ck('info → 200, built.ver "1.248", live.alpha "1.245", prod_locked true, đã DELETE edit',
           inf["status"] == 200 and ib.get("ok") is True
           and (ib.get("built") or {}).get("ver") == "1.248"
           and (ib.get("live") or {}).get("alpha") == "1.245"
           and ib.get("prod_locked") is True and inf["deleted"] is True, inf)

        rok = res["releaseOk"]
        rb = rok["body"] or {}
        ck("release đúng → 200 code 248, đúng thứ tự edits → upload → PUT tracks/alpha → :commit",
           rok["status"] == 200 and rb.get("ok") is True and rb.get("code") == 248
           and rb.get("ver") == "1.248" and rb.get("track") == "alpha"
           and rok["orderOk"] is True and rok["deleted"] is False, rok)

        ns = res["needSend"]
        ck("commit báo changesNotSentForReview → thử lại thành công và trả need_send: true",
           ns["status"] == 200 and (ns["body"] or {}).get("ok") is True
           and (ns["body"] or {}).get("need_send") is True, ns)

        ew = res["expectWrong"]
        ck("expect sai → 409 BUILT_CHANGED kèm built",
           ew["status"] == 409 and (ew["body"] or {}).get("error") == "BUILT_CHANGED"
           and ((ew["body"] or {}).get("built") or {}).get("ver") == "1.248", ew)

        al = res["already"]
        ck("track đã có 248 → 409 ALREADY_ON_PLAY + có DELETE edit",
           al["status"] == 409 and (al["body"] or {}).get("error") == "ALREADY_ON_PLAY"
           and (al["body"] or {}).get("code") == 248 and al["deleted"] is True, al)

        g4 = res["google403"]
        ck("Google 403 → PLAY_NO_PERMISSION + có gọi DELETE edit",
           (g4["body"] or {}).get("error") == "PLAY_NO_PERMISSION" and g4["deleted"] is True, g4)

        pl = res["prodLocked"]
        ck("production khi prod_access locked → 400 PROD_LOCKED",
           pl["status"] == 400 and (pl["body"] or {}).get("error") == "PROD_LOCKED", pl)

    print("3. Kiểm cú pháp <script> nội tuyến trong blueroblox-site/index.html")
    scripts = [
        m.group(1)
        for m in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", src_idx, re.S | re.I)
        if not re.search(r"\bsrc\s*=", m.group(0)[:m.group(0).find(">")], re.I)
        and m.group(1).strip()
    ]
    bad_scripts = []
    for i, sc in enumerate(scripts, 1):
        tf = tempfile.NamedTemporaryFile("w", suffix=".js", encoding="utf-8", delete=False)
        try:
            tf.write(sc)
            tf.close()
            p_ck = subprocess.run([node_bin, "--check", tf.name], capture_output=True, text=True, encoding="utf-8", errors="replace")
            if p_ck.returncode != 0:
                bad_scripts.append((i, (p_ck.stderr or p_ck.stdout).strip()[:200]))
        finally:
            try:
                os.unlink(tf.name)
            except Exception:
                pass
    ck(f"Tất cả {len(scripts)} khối <script> nội tuyến qua node --check",
       len(scripts) > 0 and not bad_scripts, bad_scripts)
else:
    print("2. Bỏ qua kiểm động và node --check (máy không có node)")

print(f"\nKết quả: {PASS}/{PASS + FAIL}")
sys.exit(0 if FAIL == 0 else 1)

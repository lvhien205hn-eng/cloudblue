package shop.blueroblox.app;

import android.app.Dialog;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

/** 📱 BlueReal (28/11 · SQL v70): thuê điện thoại THẬT (Samsung Galaxy S9 / S10…) đặt tại shop — không phải giả lập. Giống web và app PC.
 *  realphone_catalog() → {name, on, max_days, models[{id, name, android, ram, cpu, res, price_day, note, stock, total}]} (stock = máy sẵn sàng).
 *  realphone_order(p_model, p_days, p_name[, p_promo, p_blue, p_qty]): giá / ngày × số ngày × số máy (giá CTV, mã giảm giá, 💎 Blue — SQL v71),
 *  trừ số dư → máy chủ đang cắm máy đó giao máy (thường dưới 1 phút). realphone_promo_check: kiểm mã cho đơn máy thật.
 *  realphone_renew(p_id, p_days[, p_promo, p_blue]): cộng thêm ngày, máy giữ nguyên app / dữ liệu.
 *  Máy thật = 1 dòng cloud_phones có real_device / real_model: không nâng RAM / CPU, đổi Android / máy chủ, đổi FPS, Root, Proxy,
 *  khởi động lại. Web chưa chạy SQL v70 → cat = null, app ẩn hết phần máy thật (chạy như cũ). */
final class RealPhone {
    private RealPhone() { }

    static volatile JSONObject cat = null;
    static volatile JSONObject qtyMap = null;      // 05/12: số lượng HIỆN cho khách (admin tự nhập trên web, settings.real_qty = {mã mẫu: số})
    static volatile long at = 0;
    static final int[] DAYS = {1, 3, 7, 15, 30}, QTY = {1, 2, 3, 5, 10};

    interface Done { void run(); }

    /** Dòng máy này là máy THẬT (cột real_device của SQL v70)? */
    static boolean isReal(JSONObject p) {
        if (p == null || p.isNull("real_device")) return false;
        String d = p.optString("real_device", "").trim();
        return !d.isEmpty() && !"null".equals(d);
    }

    /** Tải danh mục ở luồng nền. Web chưa chạy SQL v70 → cat = null · lỗi mạng → giữ danh mục cũ. */
    static JSONObject fetch() {
        try {
            Object r = Api.rpc("realphone_catalog", new JSONObject());
            cat = r instanceof JSONObject ? (JSONObject) r : null;
            try {                                    // 05/12: số lượng hiện do admin nhập (web + app PC đọc cùng chỗ) — lỗi đọc thì hiện số máy thật
                Object q = Api.get("settings?id=eq.1&select=q:data->real_qty");
                JSONObject row = q instanceof JSONArray ? ((JSONArray) q).optJSONObject(0) : null;
                qtyMap = row == null ? null : row.optJSONObject("q");
            } catch (Exception ignored) { }
            QtyDisc.fetch(false);                    // 05/12 · G: tải bậc giảm theo số lượng (nhớ 60 giây)
        } catch (Exception e) {
            String m = String.valueOf(e.getMessage());
            if (m.contains("realphone_catalog") || m.contains("schema cache") || m.contains("Could not find")) cat = null;
        }
        at = System.currentTimeMillis();
        return cat;
    }

    static void load(Done done) {
        Api.bg(RealPhone::fetch, r -> { if (done != null) done.run(); }, m -> { if (done != null) done.run(); });
    }

    /** Các mẫu máy đang bán (giá / ngày > 0), đúng thứ tự admin xếp. */
    static java.util.List<JSONObject> models() {
        java.util.List<JSONObject> l = new java.util.ArrayList<>();
        JSONObject c = cat;
        JSONArray a = c == null ? null : c.optJSONArray("models");
        if (a != null) for (int i = 0; i < a.length(); i++) {
            JSONObject m = a.optJSONObject(i);
            if (m != null && m.optDouble("price_day", 0) > 0) l.add(m);
        }
        return l;
    }

    /** Hiện thẻ BlueReal ở trang Thuê máy: admin bật bán + có ≥ 1 mẫu có giá. */
    static boolean on() { JSONObject c = cat; return c != null && c.optBoolean("on", true) && !models().isEmpty(); }

    static String name() {
        JSONObject c = cat;
        String n = c == null ? "" : c.optString("name", "").trim();
        return n.isEmpty() || "null".equals(n) ? "BlueReal" : n;
    }

    static int maxDays() {
        JSONObject c = cat;
        int m = c == null ? 90 : c.optInt("max_days", 90);
        return Math.max(1, Math.min(90, m <= 0 ? 90 : m));
    }

    /** 16/12 · #199 (SQL v101) + 17/12 · #239 (SQL v104) + 17/12 · #246 (SQL v107): Giá theo mốc ngày + nút số ngày tuỳ chỉnh. */
    static final class Price {
        final double total;
        final double perDay;
        final String kind; // "pkg" | "short" | "long" | "def" | "legacy"
        final int pct;
        final int tierDays;
        final String err;
        final int minDays;
        final int splitDays;
        final long unitDay;

        Price(double total, double perDay, String kind, int pct, int tierDays, String err, int minDays, int splitDays, long unitDay) {
            this.total = total;
            this.perDay = perDay;
            this.kind = kind;
            this.pct = pct;
            this.tierDays = tierDays;
            this.err = err == null ? "" : err;
            this.minDays = minDays;
            this.splitDays = splitDays;
            this.unitDay = unitDay;
        }
    }

    static int splitDays(JSONObject dp) {
        if (dp == null || !dp.has("split_days") || dp.isNull("split_days")) return 0;
        int sd = dp.optInt("split_days", 0);
        return (sd >= 2 && sd <= 365) ? sd : 0;
    }

    static boolean customDaysOn(JSONObject dp) {
        if (dp == null || splitDays(dp) < 2) return true;
        return dp.optBoolean("custom", true);
    }

    static JSONObject dayPriceCfg() {
        JSONObject c = cat;
        JSONObject dp = c == null ? null : c.optJSONObject("day_price");
        if (dp == null || !dp.optBoolean("on", false)) return null;
        if (splitDays(dp) >= 2) return dp;
        double p1 = dp.optDouble("price_1", 0);
        JSONArray rs = dp.optJSONArray("rules");
        boolean defOn = dp.optBoolean("def_on", false);
        JSONArray ts = dp.optJSONArray("tiers");
        if (p1 <= 0 && (rs == null || rs.length() == 0) && !defOn && (ts == null || ts.length() == 0)) return null;
        return dp;
    }

    static int minDays(JSONObject dp) {
        if (dp == null || splitDays(dp) >= 2 || !dp.optBoolean("def_on", false)) return 1;
        int md = dp.optInt("min_days", 1);
        return (md >= 1 && md <= 90) ? md : 1;
    }

    static long clampPrice(long v) {
        return (v >= 0L && v <= 10000000L) ? v : 0L;
    }

    static long shortDay(JSONObject m, JSONObject dp) {
        long b = m == null ? 0L : Math.max(0L, Math.round(m.optDouble("price_day", 0)));
        if (b <= 0) return 0L;
        if (dp == null || splitDays(dp) < 2) return Math.round(effDay(m));
        String mid = m.optString("id", "").trim();
        JSONObject mp = dp.optJSONObject("model_prices");
        JSONObject mm = (mp != null && !mid.isEmpty()) ? mp.optJSONObject(mid) : null;
        long ms = mm != null ? clampPrice(mm.optLong("short", 0L)) : 0L;
        if (ms > 0L) return ms;
        long ps = clampPrice(dp.optLong("price_short", 0L));
        return ps > 0L ? ps : b;
    }

    static long longDay(JSONObject m, JSONObject dp) {
        long b = m == null ? 0L : Math.max(0L, Math.round(m.optDouble("price_day", 0)));
        if (b <= 0) return 0L;
        if (dp == null || splitDays(dp) < 2) return Math.round(effDay(m));
        String mid = m.optString("id", "").trim();
        JSONObject mp = dp.optJSONObject("model_prices");
        JSONObject mm = (mp != null && !mid.isEmpty()) ? mp.optJSONObject(mid) : null;
        long ml = mm != null ? clampPrice(mm.optLong("long", 0L)) : 0L;
        if (ml > 0L) return ml;
        long pl = clampPrice(dp.optLong("price_long", 0L));
        return pl > 0L ? pl : b;
    }

    static long disc(long x, int pct) {
        if (pct <= 0) return x;
        return ((x * (100L - pct)) / 10000L) * 100L;
    }

    /** Trả về {days, pct} của bậc giảm lớn nhất có days <= d, hoặc null. */
    static int[] tierFor(int days) {
        JSONObject dp = dayPriceCfg();
        if (dp == null || days < 2) return null;
        JSONArray ts = dp.optJSONArray("tiers");
        if (ts == null || ts.length() == 0) return null;
        int bestD = 0, bestP = 0;
        java.util.HashSet<Integer> seen = new java.util.HashSet<>();
        int count = 0;
        for (int i = 0; i < ts.length() && count < 8; i++) {
            JSONObject t = ts.optJSONObject(i);
            if (t == null) continue;
            int td = t.optInt("days", 0);
            int tp = t.optInt("pct", 0);
            if (td < 2 || td > 365 || tp < 1 || tp > 70 || !seen.add(td)) continue;
            count++;
            if (td <= days && tp > bestP) {
                bestD = td;
                bestP = tp;
            }
        }
        return bestP > 0 ? new int[]{bestD, bestP} : null;
    }

    static double dayRulePrice(String mid, int days) {
        JSONObject dp = dayPriceCfg();
        if (dp == null || days < 1) return 0;
        JSONArray rs = dp.optJSONArray("rules");
        if (rs == null) return 0;
        String id = mid == null ? "" : mid.trim();
        double glob = 0;
        for (int i = 0; i < rs.length(); i++) {
            JSONObject r = rs.optJSONObject(i);
            if (r == null) continue;
            int dy = r.optInt("days", 0);
            double pr = r.optDouble("price", 0);
            if (dy != days || pr <= 0) continue;
            String rm = r.optString("model", "").trim();
            if (rm.equals(id) && !id.isEmpty()) return pr;
            if (rm.isEmpty() && glob <= 0) glob = pr;
        }
        return glob;
    }

    static double effDay(JSONObject m) {
        double b = m == null ? 0 : m.optDouble("price_day", 0);
        if (b <= 0) return 0;
        JSONObject dp = dayPriceCfg();
        if (dp == null) return b;
        if (splitDays(dp) >= 2) return (double) longDay(m, dp);
        double p1 = dp.optDouble("price_1", 0);
        if (p1 <= 0) return b;
        String p1m = dp.optString("price_1_model", "").trim();
        String id = m.optString("id", "").trim();
        return (p1m.isEmpty() || p1m.equals(id)) ? p1 : b;
    }

    static Price price(JSONObject m, int days) {
        int dy = Math.max(1, days);
        long rawDay = m == null ? 0L : Math.max(0L, Math.round(m.optDouble("price_day", 0)));
        JSONObject dp = dayPriceCfg();
        if (dp == null) {
            return new Price(rawDay * dy, rawDay, "legacy", 0, 0, "", 1, 0, rawDay);
        }
        String mid = m == null ? "" : m.optString("id", "").trim();
        double pkD = dayRulePrice(mid, dy);
        boolean hasPk = pkD > 0;
        long pk = hasPk ? Math.round(pkD) : 0L;
        int[] tr = tierFor(dy);
        int pct = tr == null ? 0 : tr[1];
        int tDays = tr == null ? 0 : tr[0];

        int sd = splitDays(dp);
        if (sd >= 2) {
            long sDay = shortDay(m, dp);
            long lDay = longDay(m, dp);
            if (dy < sd) {
                long calc = sDay * (long) dy;
                if (hasPk) {
                    return new Price(pk, (double) pk / dy, "pkg", 0, 0, "", 1, sd, sDay);
                }
                return new Price(calc, sDay, "short", 0, 0, "", 1, sd, sDay);
            }
            long calc = disc(lDay * (long) dy, pct);
            if (hasPk && pk <= calc) {
                return new Price(pk, (double) pk / dy, "pkg", 0, 0, "", 1, sd, lDay);
            }
            return new Price(calc, (double) calc / dy, "long", pct, tDays, "", 1, sd, lDay);
        }

        long baseDay = Math.round(effDay(m));
        long discTot = disc(baseDay * (long) dy, pct);
        boolean defOn = dp.optBoolean("def_on", false);
        if (defOn) {
            int md = minDays(dp);
            boolean hasDp = dy >= md;
            if (!hasPk && !hasDp) {
                return new Price(0, 0, "def", 0, 0, "REAL_MIN_DAYS:" + md, md, 0, baseDay);
            }
            if (hasPk && (!hasDp || pk <= discTot)) {
                return new Price(pk, (double) pk / dy, "pkg", 0, 0, "", md, 0, baseDay);
            }
            return new Price(discTot, (double) discTot / dy, "def", pct, tDays, "", md, 0, baseDay);
        }
        if (hasPk) {
            return new Price(pk, (double) pk / dy, "pkg", 0, 0, "", 1, 0, baseDay);
        }
        return new Price(discTot, (double) discTot / dy, pct > 0 ? "def" : "legacy", pct, tDays, "", 1, 0, baseDay);
    }

    static double unitTotal(JSONObject m, int days) {
        return price(m, days).total;
    }

    static double fromDay(JSONObject m) {
        double pday = m == null ? 0 : m.optDouble("price_day", 0);
        if (pday <= 0) return 0;
        double srv = m.optDouble("from_day", 0);
        if (srv > 0) return Math.floor(srv);
        JSONObject dp = dayPriceCfg();
        if (dp == null) return pday;
        int mx = maxDays();
        int[] maxTr = tierFor(mx);
        int maxPct = maxTr == null ? 0 : maxTr[1];
        int sd = splitDays(dp);
        double best;
        if (sd >= 2) {
            best = (double) shortDay(m, dp);
            if (sd <= mx) {
                double ld = (double) disc(longDay(m, dp), maxPct);
                if (ld < best) best = ld;
            }
        } else {
            long base = Math.round(effDay(m));
            best = (double) disc(base, maxPct);
        }
        String id = m.optString("id", "").trim();
        JSONArray rs = dp.optJSONArray("rules");
        if (rs != null) {
            java.util.HashMap<Integer, Double> byDay = new java.util.HashMap<>();
            for (int i = 0; i < rs.length(); i++) {
                JSONObject r = rs.optJSONObject(i);
                if (r == null) continue;
                int dy = r.optInt("days", 0);
                double pr = r.optDouble("price", 0);
                String rm = r.optString("model", "").trim();
                if (dy >= 1 && (sd < 2 || dy <= mx) && pr > 0 && rm.isEmpty()) byDay.put(dy, pr);
            }
            for (int i = 0; i < rs.length(); i++) {
                JSONObject r = rs.optJSONObject(i);
                if (r == null) continue;
                int dy = r.optInt("days", 0);
                double pr = r.optDouble("price", 0);
                String rm = r.optString("model", "").trim();
                if (dy >= 1 && (sd < 2 || dy <= mx) && pr > 0 && !id.isEmpty() && rm.equals(id)) byDay.put(dy, pr);
            }
            for (java.util.Map.Entry<Integer, Double> e : byDay.entrySet()) {
                double per = e.getValue() / e.getKey();
                if (per < best) best = per;
            }
        }
        return Math.max(100.0, Math.floor(best / 100.0) * 100.0);
    }

    static String minErrText(String mid, int md) {
        JSONObject dp = dayPriceCfg();
        java.util.TreeSet<Integer> shorts = new java.util.TreeSet<>();
        JSONArray rs = dp == null ? null : dp.optJSONArray("rules");
        String id = mid == null ? "" : mid.trim();
        if (rs != null) for (int i = 0; i < rs.length(); i++) {
            JSONObject r = rs.optJSONObject(i);
            if (r == null) continue;
            int dy = r.optInt("days", 0);
            double pr = r.optDouble("price", 0);
            String rm = r.optString("model", "").trim();
            if (dy >= 1 && dy < md && pr > 0 && (rm.isEmpty() || rm.equals(id))) shorts.add(dy);
        }
        if (!shorts.isEmpty()) {
            StringBuilder sb = new StringBuilder();
            for (int d : shorts) {
                if (sb.length() > 0) sb.append("/");
                sb.append(d);
            }
            return Ui.L("Thuê tối thiểu " + md + " ngày (hoặc chọn gói " + sb + " ngày).",
                    "Minimum " + md + " days (or pick a " + sb + "-day package).");
        }
        return Ui.L("Thuê tối thiểu " + md + " ngày.", "Minimum " + md + " days.");
    }

    static String errMsg(String raw) {
        String s = raw == null ? "" : raw;
        int idx = s.indexOf("REAL_MIN_DAYS:");
        if (idx >= 0) {
            StringBuilder num = new StringBuilder();
            for (int i = idx + 14; i < s.length() && Character.isDigit(s.charAt(i)); i++) num.append(s.charAt(i));
            String n = num.length() > 0 ? num.toString() : "1";
            return Ui.L("Thuê tối thiểu " + n + " ngày (hoặc chọn gói ngày ngắn có sẵn).",
                    "Minimum " + n + " days (or pick an available short package).");
        }
        if (s.contains("REAL_MIN_DAYS")) {
            return Ui.L("Số ngày thuê chưa đạt mức tối thiểu — hãy tăng số ngày hoặc chọn gói ngày ngắn có sẵn.",
                    "Rental duration is below the minimum — increase days or pick an available short package.");
        }
        return s;
    }

    static int[] dayOptions(String mid, int mx) {
        java.util.TreeSet<Integer> s = new java.util.TreeSet<>();
        JSONObject dp = dayPriceCfg();
        if (dp != null && splitDays(dp) >= 2) {
            JSONArray ch = dp.optJSONArray("chips");
            if (ch != null) {
                for (int i = 0; i < ch.length(); i++) {
                    int v = ch.optInt(i, 0);
                    if (v >= 1 && v <= mx) s.add(v);
                }
            }
            if (!s.isEmpty()) {
                int lim = Math.min(10, s.size());
                int[] out = new int[lim];
                int k = 0;
                for (int v : s) {
                    if (k >= lim) break;
                    out[k++] = v;
                }
                return out;
            }
            for (int d : DAYS) if (d >= 1 && d <= mx) s.add(d);
            JSONArray rs = dp.optJSONArray("rules");
            String id = mid == null ? "" : mid.trim();
            if (rs != null) for (int i = 0; i < rs.length(); i++) {
                JSONObject r = rs.optJSONObject(i);
                if (r == null) continue;
                int dy = r.optInt("days", 0);
                double pr = r.optDouble("price", 0);
                String rm = r.optString("model", "").trim();
                if (dy >= 1 && dy <= mx && pr > 0 && (rm.isEmpty() || rm.equals(id))) s.add(dy);
            }
            int[] out = new int[s.size()];
            int k = 0;
            for (int v : s) out[k++] = v;
            return out;
        }
        int md = minDays(dp);
        for (int d : DAYS) if (d >= md && d <= mx) s.add(d);
        java.util.HashSet<Integer> pkgDays = new java.util.HashSet<>();
        JSONArray rs = dp == null ? null : dp.optJSONArray("rules");
        String id = mid == null ? "" : mid.trim();
        if (rs != null) for (int i = 0; i < rs.length(); i++) {
            JSONObject r = rs.optJSONObject(i);
            if (r == null) continue;
            int dy = r.optInt("days", 0);
            double pr = r.optDouble("price", 0);
            String rm = r.optString("model", "").trim();
            if (dy >= 1 && dy <= mx && pr > 0 && (rm.isEmpty() || rm.equals(id))) {
                s.add(dy);
                pkgDays.add(dy);
            }
        }
        JSONArray ts = dp == null ? null : dp.optJSONArray("tiers");
        if (ts != null) for (int i = 0; i < ts.length(); i++) {
            JSONObject t = ts.optJSONObject(i);
            if (t == null) continue;
            int td = t.optInt("days", 0);
            int tp = t.optInt("pct", 0);
            if (td >= 2 && td <= mx && tp >= 1 && tp <= 70 && (td >= md || pkgDays.contains(td))) s.add(td);
        }
        int[] out = new int[s.size()];
        int k = 0;
        for (int v : s) out[k++] = v;
        return out;
    }

    static double lowDay() {
        double lo = 0;
        for (JSONObject m : models()) { double v = fromDay(m); if (v > 0 && (lo == 0 || v < lo)) lo = v; }
        return lo;
    }

    static int stock() { int n = 0; for (JSONObject m : models()) n += shown(m); return n; }

    /** 05/12: số "Còn N máy" khách thấy — admin nhập ở web (trống = số máy thật · 0 = Hết máy). Máy thật hết thì luôn 0.
     *  Số máy tối đa / đơn vẫn theo máy thật (stock). */
    static int shown(JSONObject m) {
        int r = m == null ? 0 : Math.max(0, m.optInt("stock", 0));
        if (r <= 0) return 0;
        JSONObject q = qtyMap;
        if (q == null || !q.has(m.optString("id")) || q.isNull(m.optString("id"))) return r;
        String v = q.optString(m.optString("id"), "").trim();
        try { return v.isEmpty() ? r : Math.max(0, (int) Math.round(Double.parseDouble(v))); } catch (Exception e) { return r; }
    }

    static JSONObject model(String id) {
        JSONObject c = cat;
        JSONArray a = c == null ? null : c.optJSONArray("models");
        if (a != null && id != null) for (int i = 0; i < a.length(); i++) {
            JSONObject m = a.optJSONObject(i);
            if (m != null && id.equals(m.optString("id"))) return m;
        }
        return null;
    }

    static String mName(String id) {
        JSONObject m = model(id);
        String n = m == null ? "" : m.optString("name", "").trim();
        if (!n.isEmpty() && !"null".equals(n)) return n;
        return id == null || id.trim().isEmpty() || "null".equals(id) ? Ui.L("Máy thật", "Real phone") : id.toUpperCase(java.util.Locale.ROOT);
    }

    /** "📱 Máy thật · Galaxy S10" */
    static String tag(JSONObject p) { return "📱 " + Ui.L("Máy thật", "Real phone") + " · " + mName(p.optString("real_model", "")); }

    /** Dòng thông tin ở thẻ máy / màn điều khiển: "📱 Máy thật · Galaxy S10 · Android 12 · 8GB RAM". */
    static String info(JSONObject p) {
        String av = p.optString("android", "").trim();
        return tag(p) + (av.isEmpty() || "null".equals(av) ? "" : " · Android " + av) + " · " + p.optInt("ram") + "GB RAM";
    }

    static String desc() {
        return Ui.L("Điện thoại Samsung THẬT đặt tại shop — không phải giả lập: chạy game / app y như máy thật, điều khiển bằng app này, web hoặc app PC.",
                "A REAL Samsung phone hosted at our shop — not an emulator. Games and apps run like on a real phone; control it from this app, the web or the PC app.");
    }

    static String pendingNote() {
        return Ui.L("Đang chuẩn bị máy thật (đánh thức, mở khoá) — thường dưới 1 phút. Trang tự cập nhật.",
                "Getting your real phone ready (waking it, unlocking) — usually under a minute. This page updates by itself.");
    }

    static String limitsNote() {
        return Ui.L("📱 Máy thật: đầy đủ Auto-click 24/7, Root, Proxy, FPS, khởi động lại — chỉ không nâng phần cứng RAM / CPU hay đổi Android / máy chủ.",
                "📱 Real phone: full 24/7 Auto-click, Root, Proxy, FPS, restart — only hardware RAM / CPU upgrade and Android / server switch are unavailable.");
    }

    private static String soon() { return Ui.L("Tính năng đang cập nhật — thử lại sau ít phút.", "Coming soon — try again in a few minutes."); }

    private static JSONObject pick(java.util.List<JSONObject> ms, String id) {
        for (JSONObject m : ms) if (m.optString("id").equals(id)) return m;
        return ms.get(0);
    }

    private static String left(int s) { return s > 0 ? Ui.L("còn " + s + " máy", s + " left") : Ui.L("hết máy", "sold out"); }

    // ---------------------------------------------------------------- thẻ ở trang Thuê máy
    /** Thẻ "📱 BlueReal" ở trang Thuê máy (MainActivity.renderRent) — chỉ gọi khi on(). */
    static View card(MainActivity a) {
        LinearLayout c = Ui.card(a);
        LinearLayout r1 = Ui.row(a, 10);
        r1.addView(Ui.text(a, "📱 " + name(), 18, Ui.FG, true), Ui.weight(1));
        final int st = stock();
        r1.addView(Ui.pill(a, st > 0 ? Ui.L("Còn " + st + " máy", st + " left") : Ui.L("Hết máy", "Sold out"), st > 0 ? Ui.OK : Ui.BAD), Ui.wrap());
        c.addView(r1, Ui.fill());
        String qdb = QtyDisc.badge("real");          // 05/12 · G: nhãn giảm giá theo số lượng
        if (!qdb.isEmpty()) c.addView(Ui.pill(a, qdb, Ui.OK), Ui.wrap());
        c.addView(Ui.muted(a, desc()), Ui.fill());
        boolean hasQd = QtyDisc.best("real") != null;
        JSONObject dpCard = dayPriceCfg();
        int sdCard = splitDays(dpCard);
        for (JSONObject m : models()) {
            int s = shown(m);
            double pd = QtyDisc.low(fromDay(m), "real");
            String splitSub = sdCard >= 2
                    ? " · " + Ui.L("Thuê dưới " + sdCard + " ngày: " + Ui.vnd(shortDay(m, dpCard)) + "/ngày · từ " + sdCard + " ngày: " + Ui.vnd(longDay(m, dpCard)) + "/ngày",
                            "Under " + sdCard + "d: " + Ui.vnd(shortDay(m, dpCard)) + "/day · " + sdCard + "d+: " + Ui.vnd(longDay(m, dpCard)) + "/day")
                    : "";
            c.addView(Ui.text(a, "• " + m.optString("name") + " · Android " + m.optString("android") + " · " + m.optInt("ram") + "GB — "
                    + Ui.L("chỉ từ ", "from ") + Ui.vnd(pd) + Ui.L("/ngày", "/day") + splitSub + " · " + left(s), 13.5f, s > 0 ? Ui.FG : Ui.MUTED, false), Ui.fill());
        }
        boolean ok = st > 0 || a.isAdmin();
        Button b = Ui.button(a, ok ? "📲 " + Ui.L("Thuê máy thật · chỉ từ ", "Rent a real phone · from ") + Ui.vnd(QtyDisc.low(lowDay(), "real")) + Ui.L("/ngày", "/day")
                : Ui.L("Hết máy — quay lại sau ít phút", "Sold out — check back soon"), Ui.PRIMARY);
        b.setEnabled(ok);
        b.setAlpha(ok ? 1f : .45f);
        b.setOnClickListener(v -> order(a, null));
        c.addView(b, Ui.fill());
        return c;
    }

    // ---------------------------------------------------------------- thuê
    /** Mở hộp thuê máy thật: tải lại danh mục + số dư rồi mới hiện (còn máy / giá luôn mới). pre = mã mẫu máy chọn sẵn (null = tự chọn). */
    static void order(MainActivity a, String pre) {
        Ui.toast(a, Ui.L("Đang tải mẫu máy…", "Loading models…"));
        Api.bg(() -> { fetch(); return Api.profile(); }, prof -> { if (!a.isFinishing()) orderSheet(a, pre, prof); }, m -> Ui.toast(a, m));
    }

    /** Hộp thuê y hệt trang thuê ĐT đám mây (28/11f): ① mẫu máy · ② số ngày & số máy · 🏷️ mã giảm giá + 💎 trả bằng Blue · khung tổng tiền
     *  (giá CTV, giảm giá, Blue, số dư) · hỏi xác nhận rồi mới trừ tiền. Mã giảm giá kiểm bằng realphone_promo_check (giá theo mẫu máy). */
    private static void orderSheet(MainActivity a, String pre, JSONObject prof) {
        final java.util.List<JSONObject> ms = models();
        if (ms.isEmpty()) {
            Ui.toast(a, cat == null ? soon() : Ui.L("Chưa có mẫu máy thật nào mở bán — quay lại sau nhé.", "No real phone models are for sale yet."));
            return;
        }
        final boolean admin = "admin".equals(prof.optString("role")) || a.isAdmin();
        final int mx = maxDays();
        final double bal = prof.optDouble("balance", 0);
        final String[] sel = {null};
        for (JSONObject m : ms) if (m.optString("id").equals(pre) && shown(m) > 0) sel[0] = pre;
        if (sel[0] == null) for (JSONObject m : ms) if (shown(m) > 0) { sel[0] = m.optString("id"); break; }
        if (sel[0] == null) sel[0] = ms.get(0).optString("id");
        final int[] days = {Math.min(7, mx)}, qty = {1}, qmx = {0};
        {
            int[] opts0 = dayOptions(sel[0], mx);
            boolean inOpts = false;
            for (int opt : opts0) if (opt == days[0]) { inOpts = true; break; }
            if (!price(pick(ms, sel[0]), days[0]).err.isEmpty() || (!customDaysOn(dayPriceCfg()) && !inOpts)) {
                for (int opt : opts0) {
                    if (price(pick(ms, sel[0]), opt).err.isEmpty()) { days[0] = opt; break; }
                }
            }
        }
        final boolean[] busy = {false};
        final String[] se = {""};                         // lỗi máy chủ trả về (xoá khi khách đổi đơn)
        final Promo[] pr = new Promo[1];                  // 🏷️ mã giảm giá · 💎 trả bằng Blue (như trang thuê ĐT đám mây)
        final Blue.Pay[] bp = new Blue.Pay[1];
        final Runnable[] draw = new Runnable[1];

        LinearLayout c = Ui.col(a, 12);
        // ① Chọn mẫu máy
        LinearLayout s1 = Ui.col(a, 10);
        s1.addView(a.stepHead("1", Ui.L("Chọn mẫu máy", "Choose a model"), desc()), Ui.fill());
        final Ui.Wrap wm = new Ui.Wrap(a, 8);
        s1.addView(wm, Ui.fill());
        final TextView note = Ui.muted(a, "");
        s1.addView(note, Ui.fill());
        c.addView(a.boxed(s1), Ui.fill());
        // ② Số ngày & số máy
        LinearLayout s2 = Ui.col(a, 14);
        s2.addView(a.stepHead("2", Ui.L("Số ngày & số máy", "Days & phones"), ""), Ui.fill());
        final Ui.Wrap wd = new Ui.Wrap(a, 8);
        s2.addView(wd, Ui.fill());
        int minIn = minDays(dayPriceCfg());
        final EditText dx = Ui.input(a, minIn > 1
                ? Ui.L("Hoặc tự nhập số ngày (từ " + minIn + "–" + mx + ")", "Or type days (" + minIn + "–" + mx + ")")
                : Ui.L("Hoặc tự nhập số ngày (1–" + mx + ")", "Or type days (1–" + mx + ")"), InputType.TYPE_CLASS_NUMBER);
        if (!customDaysOn(dayPriceCfg())) dx.setVisibility(View.GONE);
        s2.addView(dx, Ui.fill());
        final String[] lastDayMid = {""};
        final Runnable fillDays = () -> {
            if (sel[0].equals(lastDayMid[0]) && wd.getChildCount() > 0) return;
            lastDayMid[0] = sel[0];
            wd.removeAllViews();
            JSONObject md = pick(ms, sel[0]);
            JSONObject dpNow = dayPriceCfg();
            boolean isV7 = splitDays(dpNow) >= 2;
            for (int dOpt : dayOptions(sel[0], mx)) {
                Price prOpt = price(md, dOpt);
                if (!prOpt.err.isEmpty()) continue;
                String lbl = dOpt + Ui.L(" ngày", "d");
                if (dpNow != null) {
                    String tag = (isV7 && "pkg".equals(prOpt.kind)) ? " (" + Ui.L("gói", "pkg") + ")"
                            : (prOpt.pct > 0 ? " (−" + prOpt.pct + "%)" : "");
                    lbl += " · " + Ui.vnd(a.ctv(prOpt.total)) + tag;
                }
                TextView ch = Ui.chip(a, lbl, false);
                ch.setTag(dOpt);
                ch.setOnClickListener(v -> { if (busy[0]) return; days[0] = (int) v.getTag(); se[0] = ""; dx.setText(""); draw[0].run(); });
                wd.addView(ch);
            }
        };
        dx.addTextChangedListener(new MainActivity.Simple(() -> {
            try { int v = Integer.parseInt(dx.getText().toString().trim()); if (v >= 1 && v <= mx && !busy[0]) { days[0] = v; se[0] = ""; draw[0].run(); } } catch (Exception ignored) { }
        }));
        final LinearLayout qb = Ui.col(a, 0);            // số máy: tối đa = số máy rảnh của mẫu đang chọn (≤ 10) → vẽ lại khi đổi mẫu
        s2.addView(qb, Ui.fill());
        final EditText nm = Ui.input(a, Ui.L("Tên máy (tuỳ chọn)", "Phone name (optional)"), InputType.TYPE_CLASS_TEXT);
        nm.setFilters(new InputFilter[]{new InputFilter.LengthFilter(40)});
        s2.addView(nm, Ui.fill());
        c.addView(a.boxed(s2), Ui.fill());
        // 🏷️ Mã giảm giá + 💎 Trả bằng Blue
        if (Api.SHOP) {
            pr[0] = new Promo(a, "cp_new", () -> new JSONObject().put("p_model", sel[0]).put("p_days", days[0]).put("p_qty", qty[0]), () -> draw[0].run())
                    .rpc("realphone_promo_check");
            bp[0] = new Blue.Pay(a, false, () -> draw[0].run());
            LinearLayout pz = Ui.col(a, 10);
            pz.addView(pr[0].view, Ui.fill());
            pz.addView(bp[0].view, Ui.fill());
            c.addView(a.boxed(pz), Ui.fill());
        }
        // Khung tổng tiền
        final TextView sumL = Ui.text(a, "", 12, Ui.MUTED, true);
        final TextView total = Ui.text(a, "", 22, Ui.MONEY, true);
        final TextView qdTxt = Ui.text(a, "", 12, Ui.OK, true);
        qdTxt.setVisibility(View.GONE);
        final TextView calc = Ui.text(a, "", 11.5f, Ui.MUTED, false);
        LinearLayout sb = Ui.card(a);
        sb.addView(sumL);
        sb.addView(total);
        sb.addView(qdTxt);
        sb.addView(calc);
        sb.addView(Ui.muted(a, Ui.L("Hạn tính từ lúc máy giao cho bạn (thường dưới 1 phút). Hết hạn máy tạm dừng; không gia hạn trong 30 phút thì app + dữ liệu của bạn bị xoá, máy về lại shop.",
                "Time starts when the phone is handed to you (usually under a minute). When it expires it pauses; if not renewed within 30 minutes your apps and data are wiped.")));
        c.addView(sb, Ui.fill());
        final TextView err = Ui.text(a, "", 13, Ui.BAD, false);
        err.setVisibility(View.GONE);
        c.addView(err, Ui.fill());
        final Button go = Ui.button(a, "", Ui.PRIMARY);
        c.addView(go, Ui.fill());

        final Runnable fillQty = () -> {
            JSONObject md = pick(ms, sel[0]);
            int m = admin ? 10 : Math.max(1, Math.min(10, md.optInt("stock", 0)));
            if (m == qmx[0]) return;
            qmx[0] = m;
            if (qty[0] > m) qty[0] = m;
            qb.removeAllViews();
            if (m > 1) qb.addView(a.group(Ui.L("Số lượng máy (cùng mẫu)", "Phones (same model)"), QTY, 1, m, Ui.L(" máy", ""), v -> { qty[0] = v; se[0] = ""; draw[0].run(); }, () -> qty[0]), Ui.fill());
        };
        draw[0] = () -> {
            fillDays.run();
            fillQty.run();
            JSONObject md = pick(ms, sel[0]);
            for (int i = 0; i < wm.getChildCount(); i++) Ui.setChip((TextView) wm.getChildAt(i), sel[0].equals(wm.getChildAt(i).getTag()));
            for (int i = 0; i < wd.getChildCount(); i++) Ui.setChip((TextView) wd.getChildAt(i), (int) wd.getChildAt(i).getTag() == days[0]);
            String n = md.optString("note", "").trim();
            boolean hasNote = !n.isEmpty() && !"null".equals(n);
            note.setText(hasNote ? n : "");
            note.setVisibility(hasNote ? View.VISIBLE : View.GONE);
            Price up = price(md, days[0]);
            boolean minBad = !up.err.isEmpty();
            double sub0 = minBad ? 0 : a.ctv(up.total * qty[0]);
            double t0 = minBad ? 0 : QtyDisc.apply(sub0, "real", qty[0]);            // 05/12 · G: giảm theo số lượng trước mã & Blue
            boolean out = shown(md) <= 0 && !admin;
            if (pr[0] != null) pr[0].onOrderChanged();
            double pay = minBad ? 0 : (pr[0] == null ? t0 : pr[0].price(t0));
            long bu = minBad ? 0 : (bp[0] == null ? 0 : bp[0].use(pay));
            if (bp[0] != null) bp[0].paint(pay, out || minBad);
            double t = pay - bu;
            sumL.setText(md.optString("name") + " · Android " + md.optString("android") + " · " + days[0] + Ui.L(" ngày", "d") + (qty[0] > 1 ? " × " + qty[0] + Ui.L(" máy", "") : ""));
            total.setText(minBad ? "—" : Ui.vnd(t));
            String qh = minBad ? "" : QtyDisc.hint("real", qty[0], sub0);
            qdTxt.setText(qh);
            qdTxt.setVisibility(qh.isEmpty() ? View.GONE : View.VISIBLE);
            String baseCalc;
            if (minBad) {
                baseCalc = "—";
            } else if (up.splitDays >= 2) {
                if ("pkg".equals(up.kind)) {
                    baseCalc = Ui.L("Gói " + days[0] + " ngày", days[0] + "-day package") + " · " + Ui.vnd(up.total);
                } else if ("short".equals(up.kind)) {
                    baseCalc = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(up.unitDay) + " (" + Ui.L("thuê dưới " + up.splitDays + " ngày", "under " + up.splitDays + " days") + ")";
                } else if (up.pct > 0) {
                    baseCalc = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(up.unitDay) + " − " + up.pct + "% (" + Ui.L("thuê từ " + up.tierDays + " ngày", "from " + up.tierDays + " days") + ")";
                } else {
                    baseCalc = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(up.unitDay) + " (" + Ui.L("thuê từ " + up.splitDays + " ngày", "from " + up.splitDays + " days") + ")";
                }
            } else if ("pkg".equals(up.kind)) {
                baseCalc = Ui.vnd(up.total) + " (" + Ui.L("Giá gói " + days[0] + " ngày", days[0] + "-day package") + " · ≈ " + Ui.vnd(Math.round(up.perDay)) + Ui.L("/ngày", "/day") + ")";
            } else if (up.pct > 0) {
                baseCalc = Ui.vnd(Math.round(up.perDay)) + Ui.L("/ngày × ", "/day × ") + days[0] + Ui.L(" ngày", " days")
                        + " (" + Ui.L("Đã giảm " + up.pct + "% vì thuê ≥ " + up.tierDays + " ngày", up.pct + "% off for ≥ " + up.tierDays + " days") + ")";
            } else {
                baseCalc = Ui.vnd(up.perDay) + Ui.L(" / ngày × ", " / day × ") + days[0] + Ui.L(" ngày", " days");
            }
            calc.setText((minBad ? "—" : baseCalc + (qty[0] > 1 ? " × " + qty[0] + Ui.L(" máy", " phones") : "")
                    + (a.isCtv() ? " − " + prof.optInt("ctv_discount") + "% CTV" : "")
                    + (t0 < sub0 ? "  ·  🏷️ −" + Ui.vnd(sub0 - t0) : ""))
                    + "\n" + Ui.L("Số dư: ", "Balance: ") + Ui.vnd(bal)
                    + (!minBad && pay < t0 ? "  ·  🏷️ −" + Ui.vnd(t0 - pay) : "") + (!minBad && bu > 0 ? "  ·  💎 −" + Blue.n(bu) + " Blue" : ""));
            String e = out ? Ui.L("Mẫu này vừa hết máy — chọn mẫu khác hoặc quay lại sau ít phút.", "This model just sold out — pick another or come back later.")
                    : minBad ? minErrText(sel[0], up.minDays)
                    : !se[0].isEmpty() ? errMsg(se[0])
                    : bal < t ? Ui.L("Số dư không đủ — cần nạp thêm ", "Not enough balance — top up ") + Ui.vnd(t - bal) : "";
            err.setText(e);
            err.setVisibility(e.isEmpty() ? View.GONE : View.VISIBLE);
            go.setText(busy[0] ? Ui.L("Đang thuê…", "Renting…") : out ? Ui.L("Mẫu này đang hết máy", "This model is sold out")
                    : !minBad && bal < t ? Ui.L("Nạp thêm tiền", "Top up") : !minBad && t <= 0 && bu > 0 ? Ui.L("💎 Thuê bằng Blue", "💎 Rent with Blue")
                    : Ui.L("Thuê ngay", "Rent now") + (qty[0] > 1 ? " " + qty[0] + Ui.L(" máy", " phones") : "") + (minBad ? "" : " · " + Ui.vnd(t)));
            boolean can = !busy[0] && !out && !minBad;
            go.setEnabled(can);
            go.setAlpha(can ? 1f : .45f);
        };
        JSONObject dpMod = dayPriceCfg();
        int sdMod = splitDays(dpMod);
        for (JSONObject m : ms) {
            int s = shown(m);
            double pd = QtyDisc.low(a.ctv(fromDay(m)), "real");
            String splitLine = sdMod >= 2
                    ? "\n" + Ui.L("Thuê dưới " + sdMod + " ngày: " + Ui.vnd(a.ctv(shortDay(m, dpMod))) + "/ngày · từ " + sdMod + " ngày: " + Ui.vnd(a.ctv(longDay(m, dpMod))) + "/ngày",
                            "Under " + sdMod + "d: " + Ui.vnd(a.ctv(shortDay(m, dpMod))) + "/day · " + sdMod + "d+: " + Ui.vnd(a.ctv(longDay(m, dpMod))) + "/day")
                    : "";
            TextView ch = Ui.chip(a, m.optString("name") + "\nAndroid " + m.optString("android") + " · " + m.optInt("ram") + "GB · "
                    + Ui.L("chỉ từ ", "from ") + Ui.vnd(pd) + Ui.L("/ngày", "/day") + " · " + left(s) + splitLine, false);
            ch.setTextSize(Ui.sp(13));
            ch.setTag(m.optString("id"));
            boolean en = s > 0 || admin;
            ch.setEnabled(en);
            ch.setAlpha(en ? 1f : .45f);
            ch.setOnClickListener(v -> { if (busy[0]) return; sel[0] = (String) v.getTag(); se[0] = ""; draw[0].run(); });
            wm.addView(ch);
        }
        final Dialog d = Ui.sheet(a, "📲 " + Ui.L("Thuê điện thoại thật · ", "Rent a real phone · ") + name(), c);
        go.setOnClickListener(v -> {
            if (busy[0]) return;
            Runnable run = () -> {
                final JSONObject md = pick(ms, sel[0]);
                final int dd = days[0], qq = qty[0];
                final Price up = price(md, dd);
                if (!up.err.isEmpty()) { draw[0].run(); return; }
                final double sub0 = a.ctv(up.total * qq);
                final double t0 = QtyDisc.apply(sub0, "real", qq);
                final double pay = pr[0] == null ? t0 : pr[0].price(t0);
                final long bu = bp[0] == null ? 0 : bp[0].use(pay);
                final double t = pay - bu;
                if (bal < t) { d.dismiss(); a.openTopup(t - bal); return; }
                final String code = pr[0] == null ? null : pr[0].send();
                final String mid = sel[0], nmv = nm.getText().toString().trim();
                Ui.confirm(a, Ui.L("Xác nhận thuê máy thật", "Confirm"),
                        md.optString("name") + " · Android " + md.optString("android") + " · " + qq + Ui.L(" máy · ", " phone(s) · ") + dd + Ui.L(" ngày", " days") + "\n"
                                + (t0 < sub0 ? "🏷️ " + Ui.L("Giảm số lượng: −", "Bulk discount: −") + Ui.vnd(sub0 - t0) + "\n" : "")
                                + (code != null ? "🏷️ " + code + "  −" + Ui.vnd(t0 - pay) + "\n" : "")
                                + (bu > 0 ? "💎 " + Ui.L("Trả ", "Pay ") + Blue.n(bu) + " Blue\n" : "")
                                + Ui.L("Trừ ", "Charge ") + Ui.vnd(t) + Ui.L(" từ số dư.", " from balance."),
                        Ui.L("Thanh toán", "Pay"), () -> {
                            busy[0] = true;
                            se[0] = "";
                            draw[0].run();
                            Api.bg(() -> {
                                JSONObject args = new JSONObject().put("p_model", mid).put("p_days", dd).put("p_name", nmv.isEmpty() ? JSONObject.NULL : nmv);
                                if (qq > 1) args.put("p_qty", qq);
                                if (code != null) args.put("p_promo", code);
                                if (bu > 0) args.put("p_blue", true);
                                try { return Api.rpc("realphone_order", args); }
                                catch (Exception e) { String m = String.valueOf(e.getMessage()); if (pr[0] != null && m.contains("PROMO_")) Api.ui(() -> pr[0].fail(m)); throw e; }
                            }, r -> {
                                busy[0] = false;
                                try { d.dismiss(); } catch (Exception ignored) { }
                                Ui.toast(a, Ui.L("Đã thuê " + (qq > 1 ? qq + " máy " : "") + md.optString("name") + " · " + dd + " ngày — máy đang được chuẩn bị (thường dưới 1 phút).",
                                        "Rented " + (qq > 1 ? qq + " × " : "") + md.optString("name") + " for " + dd + " days — getting it ready (usually under a minute)."));
                                Blue.at = 0;
                                load(null);
                                a.afterRealBuy();
                            }, m -> {
                                busy[0] = false;
                                se[0] = m;
                                draw[0].run();
                            });
                        });
            };
            if (pr[0] == null) run.run(); else pr[0].ensure(run);
        });
        draw[0].run();
        d.show();
    }

    // ---------------------------------------------------------------- gia hạn
    /** Gia hạn máy thật: số ngày × giá / ngày HIỆN TẠI của mẫu máy (realphone_renew) — máy giữ nguyên app, dữ liệu. */
    static void renew(MainActivity a, JSONObject p) { renew(a, p, 0); }

    /** 12/12a (VTX2 · 2.4 gia hạn nhanh): pre = số ngày chọn sẵn (+7 / +30 ở thẻ máy) — 0 = như cũ (7 ngày). */
    static void renew(MainActivity a, JSONObject p, int pre) {
        Api.bg(() -> { fetch(); return Api.profile(); }, prof -> { if (!a.isFinishing()) renewSheet(a, p, prof, pre); }, m -> Ui.toast(a, m));
    }

    /** Giá gia hạn n ngày đúng như hộp gia hạn (CTV + đợt giảm giá, chưa mã / Blue) — mẫu máy chưa có giá → -1. */
    static double renewPrice(MainActivity a, JSONObject p, int days) {
        JSONObject md = model(p.optString("real_model", ""));
        double per = effDay(md);
        if (per <= 0 || days > maxDays()) return -1;
        Price up = price(md, days);
        // 02/01 · #172: SQL v128 — gia hạn máy thật cũng qua đợt giảm giá
        return !up.err.isEmpty() ? -1 : QtyDisc.rn(a.ctv(up.total), "real");
    }

    /** Hộp gia hạn như ĐT đám mây (28/11f): giá CTV · 🏷️ mã giảm giá (realphone_promo_check, cp_renew) · 💎 trả bằng Blue. */
    private static void renewSheet(MainActivity a, JSONObject p, JSONObject prof, int pre) {
        final JSONObject md = model(p.optString("real_model", ""));
        final double per = effDay(md);
        if (per <= 0) {
            Ui.toast(a, cat == null ? soon() : Ui.L("Mẫu máy này tạm ngừng gia hạn — nhắn shop.", "This model can't be renewed right now — contact support."));
            return;
        }
        final int mx = maxDays();
        final double bal = prof.optDouble("balance", 0);
        final int[] days = {pre > 0 && pre <= mx ? pre : Math.min(7, mx)};
        {
            int[] opts0 = dayOptions(p.optString("real_model", ""), mx);
            boolean inOpts = false;
            for (int opt : opts0) if (opt == days[0]) { inOpts = true; break; }
            if (!price(md, days[0]).err.isEmpty() || (!customDaysOn(dayPriceCfg()) && !inOpts)) {
                for (int opt : opts0) {
                    if (price(md, opt).err.isEmpty()) { days[0] = opt; break; }
                }
            }
        }
        final boolean[] busy = {false};
        final String[] se = {""};
        final long exp = MainActivity.parseTime(p.optString("expires_at"));
        final Promo[] pr = new Promo[1];
        final Blue.Pay[] bp = new Blue.Pay[1];
        final Runnable[] draw = new Runnable[1];

        LinearLayout c = Ui.col(a, 12);
        c.addView(Ui.muted(a, tag(p) + (exp > 0 ? " · " + MainActivity.left(exp) : "")), Ui.fill());
        final Ui.Wrap wd = new Ui.Wrap(a, 8);
        c.addView(wd, Ui.fill());
        int minIn = minDays(dayPriceCfg());
        final EditText dx = Ui.input(a, minIn > 1
                ? Ui.L("Hoặc tự nhập số ngày (từ " + minIn + "–" + mx + ")", "Or type days (" + minIn + "–" + mx + ")")
                : Ui.L("Hoặc tự nhập số ngày (1–" + mx + ")", "Or type days (1–" + mx + ")"), InputType.TYPE_CLASS_NUMBER);
        if (!customDaysOn(dayPriceCfg())) dx.setVisibility(View.GONE);
        c.addView(dx, Ui.fill());
        if (Api.SHOP) {
            pr[0] = new Promo(a, "cp_renew", () -> new JSONObject().put("p_phone", p.optString("id")).put("p_days", days[0]), () -> draw[0].run())
                    .rpc("realphone_promo_check");
            bp[0] = new Blue.Pay(a, false, () -> draw[0].run());
            c.addView(pr[0].view, Ui.fill());
            c.addView(bp[0].view, Ui.fill());
        }
        final TextView sum = Ui.text(a, "", 14, Ui.FG, false);
        LinearLayout sb = Ui.card(a);
        sb.addView(sum);
        c.addView(sb, Ui.fill());
        final TextView err = Ui.text(a, "", 13, Ui.BAD, false);
        err.setVisibility(View.GONE);
        c.addView(err, Ui.fill());
        final Button go = Ui.button(a, "", Ui.PRIMARY);
        c.addView(go, Ui.fill());

        final JSONObject dpRen = dayPriceCfg();
        final boolean isV7Ren = splitDays(dpRen) >= 2;
        draw[0] = () -> {
            for (int i = 0; i < wd.getChildCount(); i++) {
                TextView ch = (TextView) wd.getChildAt(i);
                int dOpt = (int) ch.getTag();
                if (dpRen != null) {
                    Price prOpt = price(md, dOpt);
                    String tag = (isV7Ren && "pkg".equals(prOpt.kind)) ? " (" + Ui.L("gói", "pkg") + ")"
                            : (prOpt.pct > 0 ? " (−" + prOpt.pct + "%)" : "");
                    ch.setText(dOpt + Ui.L(" ngày", "d") + " · " + Ui.vnd(QtyDisc.rn(a.ctv(prOpt.total), "real")) + tag);
                }
                Ui.setChip(ch, dOpt == days[0]);
            }
            Price up = price(md, days[0]);
            boolean minBad = !up.err.isEmpty();
            // 02/01 · #172: SQL v128 — gia hạn máy thật qua đợt giảm giá (trước mã & Blue)
            double raw0 = minBad ? 0 : a.ctv(up.total);
            double t0 = minBad ? 0 : QtyDisc.rn(raw0, "real");
            String rnSav = minBad ? "" : QtyDisc.rnSave(raw0, t0, "real");
            if (pr[0] != null) pr[0].onOrderChanged();
            double pay = minBad ? 0 : (pr[0] == null ? t0 : pr[0].price(t0));
            long bu = minBad ? 0 : (bp[0] == null ? 0 : bp[0].use(pay));
            if (bp[0] != null) bp[0].paint(pay, minBad);
            double t = pay - bu;
            long base = Math.max(System.currentTimeMillis(), exp);
            if (minBad) {
                sum.setText(Ui.L("Số dư: ", "Balance: ") + Ui.vnd(bal));
            } else {
                String unitLine;
                if (up.splitDays >= 2) {
                    if ("pkg".equals(up.kind)) {
                        unitLine = Ui.L("Gói " + days[0] + " ngày: ", days[0] + "-day package: ") + Ui.vnd(a.ctv(up.total));
                    } else if ("short".equals(up.kind)) {
                        unitLine = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(a.ctv(up.unitDay)) + " (" + Ui.L("thuê dưới " + up.splitDays + " ngày", "under " + up.splitDays + " days") + ")";
                    } else if (up.pct > 0) {
                        unitLine = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(a.ctv(up.unitDay)) + " − " + up.pct + "% (" + Ui.L("thuê từ " + up.tierDays + " ngày", "from " + up.tierDays + " days") + ")";
                    } else {
                        unitLine = days[0] + Ui.L(" ngày × ", " days × ") + Ui.vnd(a.ctv(up.unitDay)) + " (" + Ui.L("thuê từ " + up.splitDays + " ngày", "from " + up.splitDays + " days") + ")";
                    }
                } else if ("pkg".equals(up.kind)) {
                    unitLine = Ui.L("Giá gói " + days[0] + " ngày: ", days[0] + "-day package: ") + Ui.vnd(a.ctv(up.total))
                            + " (≈ " + Ui.vnd(Math.round(a.ctv(up.perDay))) + Ui.L("/ngày", "/day") + ")";
                } else if (up.pct > 0) {
                    unitLine = Ui.L("Đơn giá: ", "Price: ") + Ui.vnd(Math.round(a.ctv(up.perDay))) + Ui.L("/ngày", "/day")
                            + " (" + Ui.L("Đã giảm " + up.pct + "% vì thuê ≥ " + up.tierDays + " ngày", up.pct + "% off for ≥ " + up.tierDays + " days") + ")";
                } else {
                    unitLine = Ui.L("Đơn giá: ", "Price: ") + Ui.vnd(a.ctv(up.perDay)) + Ui.L(" / ngày", " / day");
                }
                sum.setText(unitLine + (a.isCtv() ? " (CTV −" + prof.optInt("ctv_discount") + "%)" : "")
                        + "\n" + Ui.L("Hạn mới: ", "New expiry: ") + MainActivity.fdate(base + days[0] * 86400000L)
                        + "\n" + Ui.L("Số dư: ", "Balance: ") + Ui.vnd(bal)
                        + "\n" + Ui.L("Thanh toán: ", "Total: ") + Ui.vnd(t)
                        + (rnSav.isEmpty() ? "" : "  ·  " + rnSav)
                        + (pay < t0 ? "  (🏷️ −" + Ui.vnd(t0 - pay) + ")" : "") + (bu > 0 ? "  (💎 −" + Blue.n(bu) + " Blue)" : "")
                        + "\n" + Ui.L("Cộng thêm vào hạn đang có — máy giữ nguyên app, dữ liệu.", "Added to the current expiry — apps and data are kept."));
            }
            String e = minBad ? minErrText(p.optString("real_model", ""), up.minDays)
                    : !se[0].isEmpty() ? errMsg(se[0])
                    : bal < t ? Ui.L("Số dư không đủ — cần nạp thêm ", "Not enough balance — top up ") + Ui.vnd(t - bal) : "";
            err.setText(e);
            err.setVisibility(e.isEmpty() ? View.GONE : View.VISIBLE);
            go.setText(busy[0] ? Ui.L("Đang gia hạn…", "Renewing…") : !minBad && bal < t ? Ui.L("Nạp thêm tiền", "Top up")
                    : !minBad && t <= 0 && bu > 0 ? Ui.L("💎 Gia hạn " + days[0] + " ngày bằng Blue", "💎 Renew " + days[0] + " days with Blue")
                    : Ui.L("Gia hạn " + days[0] + " ngày", "Renew " + days[0] + " days") + (minBad ? "" : " · " + Ui.vnd(t)));
            boolean can = !busy[0] && !minBad;
            go.setEnabled(can);
            go.setAlpha(can ? 1f : .45f);
        };
        for (int dOpt : dayOptions(p.optString("real_model", ""), mx)) {
            Price prOpt = price(md, dOpt);
            if (!prOpt.err.isEmpty()) continue;
            String tag = (isV7Ren && "pkg".equals(prOpt.kind)) ? " (" + Ui.L("gói", "pkg") + ")"
                    : (prOpt.pct > 0 ? " (−" + prOpt.pct + "%)" : "");
            String lbl = dOpt + Ui.L(" ngày", "d")
                    + (dpRen != null ? " · " + Ui.vnd(QtyDisc.rn(a.ctv(prOpt.total), "real")) + tag : "");
            TextView ch = Ui.chip(a, lbl, false);
            ch.setTag(dOpt);
            ch.setOnClickListener(v -> { if (busy[0]) return; days[0] = (int) v.getTag(); se[0] = ""; dx.setText(""); draw[0].run(); });
            wd.addView(ch);
        }
        dx.addTextChangedListener(new MainActivity.Simple(() -> {
            try { int v = Integer.parseInt(dx.getText().toString().trim()); if (v >= 1 && v <= mx && !busy[0]) { days[0] = v; se[0] = ""; draw[0].run(); } } catch (Exception ignored) { }
        }));
        final Dialog d = Ui.sheet(a, "🔄 " + Ui.L("Gia hạn máy thật — ", "Renew real phone — ") + p.optString("name"), c);
        go.setOnClickListener(v -> {
            if (busy[0]) return;
            Runnable run = () -> {
                final int dd = days[0];
                final Price up = price(md, dd);
                if (!up.err.isEmpty()) { draw[0].run(); return; }
                final double t0 = QtyDisc.rn(a.ctv(up.total), "real");
                final double pay = pr[0] == null ? t0 : pr[0].price(t0);
                final long bu = bp[0] == null ? 0 : bp[0].use(pay);
                final double t = pay - bu;
                if (bal < t) { d.dismiss(); a.openTopup(t - bal); return; }
                final String code = pr[0] == null ? null : pr[0].send();
                busy[0] = true;
                se[0] = "";
                draw[0].run();
                Api.bg(() -> {
                    JSONObject args = new JSONObject().put("p_id", p.optString("id")).put("p_days", dd);
                    if (code != null) args.put("p_promo", code);
                    if (bu > 0) args.put("p_blue", true);
                    try { return Api.rpc("realphone_renew", args); }
                    catch (Exception e) { String m = String.valueOf(e.getMessage()); if (pr[0] != null && m.contains("PROMO_")) Api.ui(() -> pr[0].fail(m)); throw e; }
                }, r -> {
                    busy[0] = false;
                    try { d.dismiss(); } catch (Exception ignored) { }
                    Ui.toast(a, Ui.L("Đã gia hạn +" + dd + " ngày — máy chủ ghi hạn mới trong ít giây.", "Renewed +" + dd + " days — the new expiry shows in a few seconds."));
                    Blue.at = 0;
                    a.reloadSoon();
                }, m -> {
                    busy[0] = false;
                    se[0] = m;
                    draw[0].run();
                });
            };
            if (pr[0] == null) run.run(); else pr[0].ensure(run);
        });
        draw[0].run();
        d.show();
        if (System.currentTimeMillis() - QtyDisc.at > 60_000L) QtyDisc.load(() -> { if (!a.isFinishing() && d.isShowing()) draw[0].run(); });
    }

    // ---------------------------------------------------------------- trả máy sớm
    /** Trả máy thật sớm (cloudphone_cancel): máy chủ dọn máy (gỡ app khách cài, xoá ảnh / file) rồi trả lại cửa hàng. Không hoàn tiền. */
    static void giveBack(MainActivity a, JSONObject p) {
        Ui.confirm(a, Ui.L("Trả máy ", "Return ") + p.optString("name") + Ui.L(" sớm?", " early?"),
                Ui.L("Máy thật sẽ được trả lại cửa hàng: app bạn đã cài, tài khoản đã đăng nhập, ảnh và file trong máy đều bị XOÁ. Không hoàn tiền những ngày còn lại.",
                        "The real phone goes back to the shop: apps you installed, signed-in accounts, photos and files on it are ERASED. The remaining days are not refunded."),
                Ui.L("Trả máy", "Return it"), () -> Api.bg(() -> Api.rpc("cloudphone_cancel", new JSONObject().put("p_id", p.optString("id"))),
                        r -> { Ui.toast(a, Ui.L("Đang trả máy — máy sẽ biến mất khỏi danh sách trong ít phút.", "Returning — it will disappear from your list shortly.")); a.reloadSoon(); },
                        m -> Ui.toast(a, m)));
    }
}

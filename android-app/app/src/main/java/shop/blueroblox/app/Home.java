package shop.blueroblox.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Locale;

/** 12/12a (#107–#111 · SPEC VTX2) · Giao diện mới "Ví Thẻ Xếp" — phần dùng chung, KHÔNG giữ trạng thái:
 *  4 sản phẩm (#109: tên · thứ tự · màu cố định), giá "Từ X đ/ngày" (1 máy, sau CTV + Noel — KHÔNG bậc giảm số lượng mà 1 đơn không đạt, bài học #95),
 *  tồn kho, danh sách máy cho chồng thẻ Trang chủ + mức cảnh báo hết hạn (#111), so chữ bỏ dấu cho ô tìm. */
final class Home {
    private Home() { }

    /** 4 sản phẩm — ĐÚNG thứ tự cố định Cloud Phone → VPS GPU → VPS ảo hoá → Cloud thật (SPEC 1.2).
     *  {biểu tượng, tên, dòng phụ, tên tiếng Anh, dòng phụ tiếng Anh} · màu dải: Ui.prodColor(chỉ số). */
    static final String[][] PROD = {
            {"☁️", "Cloud Phone", "Điện thoại đám mây", "Cloud Phone", "Cloud phone"},
            {"🖥️", "VPS GPU", "Máy tính có card đồ hoạ", "GPU VPS", "PC with a graphics card"},
            {"⚡", "VPS ảo hoá", "Máy chủ ảo ổ NVMe", "Virtual VPS (NVMe)", "NVMe virtual server"},
            {"📱", "Cloud thật", "Điện thoại thật", "Real Phone", "Real phone"}};
    /** Tab của từng sản phẩm trong MainActivity — giữ số cũ 1 / 3 / 4 cho mọi lối nhảy cũ (vpsAuto, "Thuê thêm"…); Cloud thật là tab mới. */
    static final int[] TAB = {1, 3, 4, MainActivity.T_REAL};

    /** "Phù hợp cho…" của đầu mục sản phẩm — đúng phần sau dấu "—" trong câu mô tả mặc định của SPEC 1.2 (không bịa tính năng). */
    static final String[][][] FITS = {
            {{"Treo game", "Idle games"}, {"Nuôi tài khoản", "Farm accounts"}},
            {{"Chơi game", "Gaming"}, {"Làm đồ hoạ", "Design work"}},
            {{"Chạy tool", "Run tools"}, {"Treo phần mềm", "Keep software running 24/7"}},
            {{"Điện thoại thật", "A real phone"}, {"Điều khiển từ xa", "Remote control"}}};

    static String name(int k) { return Ui.L(PROD[k][1], PROD[k][3]); }
    static String sub(int k) { return Ui.L(PROD[k][2], PROD[k][4]); }
    /** Tab t thuộc sản phẩm nào của trang Thuê máy (-1 = không phải trang Thuê máy). */
    static int prodOfTab(int t) { for (int k = 0; k < TAB.length; k++) if (TAB[k] == t) return k; return -1; }

    /** Mô tả 1 dòng — lấy từ dữ liệu sản phẩm đang có; chưa có thì câu mặc định của SPEC 1.2 (không bịa tính năng). */
    static String desc(MainActivity a, int k) {
        if (k == 0) {
            StringBuilder v = new StringBuilder();
            try { for (String s : a.andList()) v.append(v.length() > 0 ? " · " : "").append(s); } catch (Exception ignored) { }
            String av = v.length() > 0 ? v.toString() : "9 · 12 · 15";
            return Ui.L("Android " + av + " chạy 24/7 — treo game, nuôi tài khoản", "Android " + av + " running 24/7 — idle games, farm accounts");
        }
        if (k == 1) {
            String d = PcVps.pDesc();
            if (d != null && !d.isEmpty()) {
                d = d.split("\n")[0].trim();
                if (d.length() > 110) d = d.substring(0, 108).trim() + "…";
                if (!d.isEmpty()) return d;
            }
            return Ui.L("Windows có card đồ hoạ rời — chơi game, làm đồ hoạ", "Windows with a dedicated graphics card — gaming, design work");
        }
        if (k == 2) return Ui.L("Máy chủ ảo ổ NVMe — chạy tool, treo phần mềm", "NVMe virtual server — run tools and software 24/7");
        return Ui.L("Điện thoại thật, điều khiển từ xa", "A real phone you control remotely");
    }

    /** Giá "Từ X đ/ngày" khách MUA ĐƯỢC: 1 máy, sau CTV và Noel, theo đúng hàm giá của từng trang. ≤ 0 = chưa tải được số. */
    static double from(MainActivity a, int k) {
        try {
            if (k == 0) {                                                   // Cloud Phone: cấu hình nhỏ nhất admin cho thuê (như web m3From), 1 máy
                if (a.price == null || a.price.length() == 0) return -1;
                int minR = a.price.optInt("min_ram", 1), minC = a.price.optInt("min_cpu", 1);
                return QtyDisc.xsLow(a.ctv(a.perDay(minR, minC)), "cp");
            }
            if (k == 1) {                                                   // VPS GPU: gói rẻ nhất theo ngày — đúng phép tính đầu trang PcVps.tab
                int[][] pl = PcVps.plans();
                if (PcVps.prod == null || pl.length == 0) return -1;
                int best = 0;
                for (int i = 1; i < pl.length; i++) if ((double) pl[i][1] / pl[i][0] < (double) pl[best][1] / pl[best][0]) best = i;
                return PcVps.xsLow(a.ctv(pl[best][1]) / (double) pl[best][0]);
            }
            if (k == 2) {                                                   // VPS ảo hoá: như đầu trang VmNvme.tab
                double low = VmNvme.lowDay();
                return low > 0 ? QtyDisc.xsLow(a.ctv(low), "vm") : -1;
            }
            double lo = 0;                                                  // Cloud thật: mẫu rẻ nhất CÒN MÁY (hết hết → mẫu rẻ nhất)
            for (JSONObject m : RealPhone.models()) {
                double v = m.optDouble("price_day", 0);
                if (RealPhone.shown(m) > 0 && v > 0 && (lo == 0 || v < lo)) lo = v;
            }
            if (lo == 0) lo = RealPhone.lowDay();
            return lo > 0 ? QtyDisc.xsLow(a.ctv(lo), "real") : -1;
        } catch (Exception e) { return -1; }
    }

    /** Tồn kho: {chữ, mức "ok" | "wait" | "bad" | "muted"} theo dữ liệu đang có (SPEC 1.2). */
    static String[] stock(MainActivity a, int k) {
        String load = "…";
        try {
            if (k == 0) {
                if (a.status.optBoolean("maint", false) && !a.isAdmin()) return new String[]{"🛠 " + Ui.L("Bảo trì", "Maintenance"), "wait"};
                if (a.price == null || a.price.length() == 0) return new String[]{load, "muted"};
                int minR = a.price.optInt("min_ram", 1), minC = a.price.optInt("min_cpu", 1);
                for (String v : a.andList()) if (a.andWhy(v, minR, minC).isEmpty()) return new String[]{"● " + Ui.L("Còn hàng", "In stock"), "ok"};
                return new String[]{Ui.L("Hết hàng", "Sold out"), "bad"};
            }
            if (k == 1) {
                if (PcVps.info == null) return new String[]{load, "muted"};
                if (!PcVps.maint(a).isEmpty()) return new String[]{"🛠 " + Ui.L("Bảo trì", "Maintenance"), "wait"};
                if (!PcVps.info.optBoolean("on") || PcVps.prod == null || PcVps.plans().length == 0) return new String[]{Ui.L("Hết hàng", "Sold out"), "bad"};
                return PcVps.info.optBoolean("ready") ? new String[]{"● " + Ui.L("Còn hàng", "In stock"), "ok"} : new String[]{"⏳ " + Ui.L("Đặt trước", "Pre-order"), "wait"};
            }
            if (k == 2) {
                if (VmNvme.missing) return new String[]{Ui.L("Chưa mở bán", "Not on sale"), "muted"};
                if (VmNvme.info == null) return new String[]{load, "muted"};
                if (!VmNvme.maint(a).isEmpty()) return new String[]{"🛠 " + Ui.L("Bảo trì", "Maintenance"), "wait"};
                for (JSONObject p : VmNvme.plans()) if (p.optBoolean("free")) return new String[]{"● " + Ui.L("Còn hàng", "In stock"), "ok"};
                return new String[]{Ui.L("Hết hàng", "Sold out"), "bad"};
            }
            if (RealPhone.cat == null) return RealPhone.at > 0 ? new String[]{Ui.L("Chưa mở bán", "Not on sale"), "muted"} : new String[]{load, "muted"};
            if (!RealPhone.on()) return new String[]{Ui.L("Chưa mở bán", "Not on sale"), "muted"};
            int n = RealPhone.stock();
            return n > 0 ? new String[]{"● " + Ui.L("Còn " + n + " máy", n + " left"), "ok"} : new String[]{Ui.L("Hết hàng", "Sold out"), "bad"};
        } catch (Exception e) { return new String[]{load, "muted"}; }
    }

    static int levelColor(String lv) {
        return "ok".equals(lv) ? Ui.OK : "wait".equals(lv) ? Ui.WAIT : "bad".equals(lv) ? Ui.BAD : Ui.MUTED;
    }

    // ================================================================ chồng thẻ "Máy của bạn"
    static final long H24 = 86400000L, H48 = 2 * 86400000L;

    /** 1 máy trong chồng thẻ (Cloud Phone · Cloud thật · VPS GPU · VPS ảo hoá). */
    static final class Mach {
        String key = "";           // mở đúng máy: mã Cloud Phone · "pc:<mã máy PC>" · "vm:<mã VPS ảo hoá>"
        int prod;                  // 0 Cloud Phone · 1 VPS GPU · 2 VPS ảo hoá · 3 Cloud thật
        int order;                 // thứ tự gốc (giữ khi cùng nhóm)
        JSONObject o;              // dữ liệu gốc
        String name = "", sub = "", stTxt = "", code = "";
        int stCol;
        long exp, hold;            // hết hạn · quá hạn nhưng còn giữ máy tới (0 = không)
        boolean run, shared, renewable;
        int lv;                    // mức lúc vẽ (đổi mức → Trang chủ vẽ lại để xếp lại chồng thẻ)
        /** 2 = ĐỎ (≤ 24 giờ / quá hạn còn giữ) · 1 = VÀNG (≤ 48 giờ) · 0 = thường. */
        int lvl() {
            long now = System.currentTimeMillis(), rem = exp - now;
            if (exp > 0 && rem > 0 && rem <= H24) return 2;
            if (exp > 0 && rem <= 0 && hold > now) return 2;
            if (exp > 0 && rem > 0 && rem <= H48) return 1;
            return 0;
        }
        /** Hiện ở thanh cảnh báo hết hạn: máy của chính khách, gia hạn được, ≤ 48 giờ. */
        boolean warn() { return !shared && renewable && lvl() > 0; }
    }

    /** Mọi máy của khách cho chồng thẻ: Cloud Phone + Cloud thật (danh sách máy) · VPS GPU · VPS ảo hoá (danh sách đã tải trong app). */
    static List<Mach> machines(MainActivity a) {
        List<Mach> out = new ArrayList<>();
        long now = System.currentTimeMillis();
        JSONArray ps = a.phones;
        for (int i = 0; ps != null && i < ps.length(); i++) {
            JSONObject p = ps.optJSONObject(i);
            if (p == null) continue;
            Mach m = new Mach();
            m.o = p; m.key = p.optString("id"); m.code = m.key;
            boolean real = RealPhone.isReal(p);
            m.prod = real ? 3 : 0;
            m.name = p.optString("name", Ui.L("Máy", "Phone"));
            String av = p.optString("android", "").trim();
            String os = av.isEmpty() || "null".equals(av) ? "" : "Android " + av;
            m.sub = real ? RealPhone.mName(p.optString("real_model", "")) + (os.isEmpty() ? "" : " · " + os) + " · " + p.optInt("ram") + "GB RAM"
                    : (os.isEmpty() ? "" : os + " · ") + p.optInt("ram") + "GB · " + p.optInt("cpu") + Ui.L(" nhân", " cores") + " · " + p.optInt("fps", 30) + " FPS";
            m.exp = MainActivity.parseTime(p.optString("expires_at"));
            String st = p.optString("status");
            if ("expired".equals(st) && m.exp > 0) m.hold = m.exp + 30 * 60000L;   // Cloud Phone quá hạn còn giữ 30 phút (như thẻ cũ)
            m.shared = p.optBoolean("shared", false);
            m.run = a.canCtl(p);
            boolean lk = MainActivity.locked(p);
            if (lk) { m.stTxt = "🔒 " + Ui.L("Bị khoá", "Locked"); m.stCol = Ui.BAD; }
            else if ("active".equals(st) && Reboots.active(a, m.key)) { m.stTxt = "🔄 " + Ui.L("Đang khởi động lại…", "Restarting…"); m.stCol = Ui.WAIT; }
            else if ("active".equals(st)) { m.stTxt = a.maintBlocks() ? "🛠 " + Ui.L("Bảo trì", "Maintenance") : "● " + Ui.L("Đang chạy", "Running"); m.stCol = a.maintBlocks() ? Ui.WAIT : Ui.OK; }
            else if ("pending".equals(st)) { m.stTxt = "◌ " + Ui.L("Đang tạo…", "Creating…"); m.stCol = Ui.WAIT; }
            else if ("expired".equals(st)) { m.stTxt = "⏸ " + Ui.L("Tạm dừng", "Paused"); m.stCol = Ui.BAD; }
            else { m.stTxt = Ui.L("Lỗi", "Error"); m.stCol = Ui.BAD; }
            m.renewable = Api.SHOP && !m.shared && !lk && ("active".equals(st) || "expired".equals(st)) && p.optInt("trial_hours", 0) <= 0;
            m.order = out.size();
            out.add(m);
        }
        try {
            JSONArray it = PcVps.mineItems();                               // VPS GPU (đúng như mục "VPS GPU của bạn")
            for (int i = 0; i < it.length(); i++) {
                JSONObject x = it.optJSONObject(i);
                if (x == null) continue;
                JSONObject pc = x.optJSONObject("pc");
                String[] s = PcVps.state(x);
                Mach m = new Mach();
                m.o = x; m.prod = 1;
                m.key = pc != null && !pc.optString("id").isEmpty() ? "pc:" + pc.optString("id") : "pcr:" + x.optString("id", String.valueOf(i));
                String lb = x.optString("label", "").trim();
                m.name = !lb.isEmpty() && !"null".equals(lb) ? lb : pc == null ? Ui.L("VPS GPU", "GPU VPS") : pc.optString("name", "VPS GPU");
                StringBuilder sp = new StringBuilder(x.optString("os_name"));
                if (pc != null) {
                    JSONArray g = pc.optJSONArray("gpus");
                    if (g != null && g.length() > 0 && !g.optString(0).isEmpty() && !PcVps.lin(pc.optString("os"))) sp.append(sp.length() > 0 ? " · " : "").append(g.optString(0));
                    if (pc.optDouble("ram_gb", 0) > 0) sp.append(sp.length() > 0 ? " · " : "").append(Math.round(pc.optDouble("ram_gb"))).append("GB RAM");
                    m.code = pc.optString("code", "");
                }
                m.sub = sp.toString();
                m.exp = MainActivity.parseTime(x.optString("until", ""));
                long gu = MainActivity.parseTime(x.optString("grace_until", ""));
                if (m.exp > 0 && m.exp <= now && gu > now) m.hold = gu;
                m.run = PcVps.liveNow(a, x);
                m.stTxt = s[1];
                m.stCol = "run".equals(s[0]) ? Ui.OK : "exp".equals(s[0]) || "warn".equals(s[0]) ? Ui.BAD : "end".equals(s[0]) ? Ui.MUTED : Ui.WAIT;
                boolean act = "active".equals(x.optString("state"));
                if (!act) { m.exp = act ? m.exp : 0; m.hold = 0; }             // đang chờ máy / đã kết thúc: không đếm hạn
                m.renewable = act && pc != null && !x.isNull("rental") && Api.SHOP;
                m.order = out.size();
                out.add(m);
            }
            JSONArray vm = VmNvme.items();                                  // VPS ảo hoá
            for (int i = 0; i < vm.length(); i++) {
                JSONObject v = vm.optJSONObject(i);
                if (v == null) continue;
                String[] s = VmNvme.state(v);
                Mach m = new Mach();
                m.o = v; m.prod = 2;
                m.key = "vm:" + v.optString("id");
                m.code = v.optString("name", "");
                m.name = VmNvme.name(v);
                m.sub = VmNvme.spec(v);
                m.exp = MainActivity.parseTime(v.optString("until", ""));
                if (v.optBoolean("expired")) { long da = MainActivity.parseTime(v.optString("delete_at", "")); if (da > now) m.hold = da; }
                m.run = "run".equals(s[0]);
                m.stTxt = s[1];
                m.stCol = "run".equals(s[0]) ? Ui.OK : "exp".equals(s[0]) || "warn".equals(s[0]) ? Ui.BAD : Ui.WAIT;
                JSONArray pa = v.optJSONArray("prices");
                m.renewable = Api.SHOP && pa != null && pa.length() > 0 && !"inst".equals(s[0]);
                m.order = out.size();
                out.add(m);
            }
        } catch (Exception ignored) { }
        return out;
    }

    /** Màn điều khiển (#111): máy đang mở → Mach (hạn · giữ máy · gia hạn được · mã) cho dải trên ĐỎ / VÀNG và "Thông tin máy".
     *  pc = máy PC (VPS GPU / VPS ảo hoá) tìm theo mã máy PC trong danh sách app đã tải · chưa có dữ liệu → null (không báo, không gọi API). */
    static Mach ctl(JSONObject p, boolean pc, String id) {
        if (id == null || id.isEmpty()) return null;
        long now = System.currentTimeMillis();
        Mach m = new Mach();
        if (!pc) {
            if (p == null || !id.equals(p.optString("id"))) return null;
            m.o = p; m.key = id; m.code = id;
            m.prod = RealPhone.isReal(p) ? 3 : 0;
            m.name = p.optString("name", Ui.L("Máy", "Phone"));
            m.exp = MainActivity.parseTime(p.optString("expires_at"));
            String st = p.optString("status"), ow = p.optString("user_id", "");
            if ("expired".equals(st) && m.exp > 0) m.hold = m.exp + 30 * 60000L;
            m.shared = p.optBoolean("shared", false) || (!ow.isEmpty() && !Api.uid.isEmpty() && !ow.equals(Api.uid));
            m.renewable = Api.SHOP && !m.shared && !MainActivity.locked(p) && ("active".equals(st) || "expired".equals(st)) && p.optInt("trial_hours", 0) <= 0;
            return m;
        }
        try {
            JSONArray it = PcVps.mineItems();
            for (int i = 0; i < it.length(); i++) {
                JSONObject x = it.optJSONObject(i), c = x == null ? null : x.optJSONObject("pc");
                if (c == null || !id.equals(c.optString("id"))) continue;
                m.o = x; m.key = "pc:" + id; m.prod = 1; m.code = c.optString("code", "");
                String lb = x.optString("label", "").trim();
                m.name = !lb.isEmpty() && !"null".equals(lb) ? lb : c.optString("name", "VPS GPU");
                boolean act = "active".equals(x.optString("state"));
                if (act) {
                    m.exp = MainActivity.parseTime(x.optString("until", ""));
                    long gu = MainActivity.parseTime(x.optString("grace_until", ""));
                    if (m.exp > 0 && m.exp <= now && gu > now) m.hold = gu;
                }
                m.renewable = act && !x.isNull("rental") && Api.SHOP;
                return m;
            }
            JSONArray vm = VmNvme.items();
            for (int i = 0; i < vm.length(); i++) {
                JSONObject v = vm.optJSONObject(i);
                if (v == null || !id.equals(v.optString("pc"))) continue;
                m.o = v; m.key = "pc:" + id; m.prod = 2; m.code = v.optString("name", "");   // MainActivity.renewKey: "pc:" khớp cả VPS ảo hoá theo mã máy PC
                m.name = VmNvme.name(v);
                m.exp = MainActivity.parseTime(v.optString("until", ""));
                if (v.optBoolean("expired")) { long da = MainActivity.parseTime(v.optString("delete_at", "")); if (da > now) m.hold = da; }
                JSONArray pa = v.optJSONArray("prices");
                m.renewable = Api.SHOP && pa != null && pa.length() > 0 && !"inst".equals(VmNvme.state(v)[0]);
                return m;
            }
        } catch (Exception ignored) { }
        return null;
    }

    /** Sắp xếp chồng thẻ: ĐỎ → VÀNG → đang chạy → còn lại (cùng nhóm giữ thứ tự gốc). */
    static void sort(List<Mach> l) {
        Collections.sort(l, (x, y) -> {
            int a = x.shared ? 0 : x.lvl(), b = y.shared ? 0 : y.lvl();
            if (a != b) return b - a;
            if (x.run != y.run) return x.run ? -1 : 1;
            return Integer.compare(x.order, y.order);
        });
    }

    /** Dấu vân tay những gì chồng thẻ đang hiện (giống lần trước → không vẽ lại, chỉ cập nhật chữ thời hạn). */
    static String sig(List<Mach> l) {
        StringBuilder b = new StringBuilder(256);
        for (Mach m : l) b.append(m.key).append('|').append(m.name).append('|').append(m.sub).append('|').append(m.stTxt).append('|')
                .append(m.exp).append('|').append(m.hold).append('|').append(m.run).append('|').append(m.lvl()).append('|').append(m.renewable).append('\n');
        return b.toString();
    }

    /** "HH:MM:SS" (giờ có thể > 24 — đếm ngược ≤ 48 giờ). */
    static String hms(long ms) {
        long s = Math.max(0, ms / 1000);
        return String.format(Locale.ROOT, "%02d:%02d:%02d", s / 3600, (s / 60) % 60, s % 60);
    }

    /** Chữ thời hạn bên phải thẻ gập: ≤ 48 giờ đếm ngược "Còn HH:MM:SS"; xa hơn "còn N ngày". */
    static String leftText(Mach m) {
        long now = System.currentTimeMillis();
        if (m.exp <= 0) return "";
        long rem = m.exp - now;
        if (rem <= 0) return m.hold > now ? Ui.L("Quá hạn · còn ", "Expired · ") + hms(m.hold - now) + Ui.L("", " left") : Ui.L("Đã hết hạn", "Expired");
        if (rem <= H48) return Ui.L("Còn ", "") + hms(rem) + Ui.L("", " left");
        long d = rem / H24;
        return Ui.L("còn " + d + " ngày", d + " days left");
    }

    /** Dòng của thanh cảnh báo: "⚠ Máy 02 hết hạn sau 18:42:10". */
    static String warnText(Mach m) {
        long now = System.currentTimeMillis(), rem = m.exp - now;
        if (rem <= 0) return "⛔ " + m.name + Ui.L(" đã hết hạn — còn " + hms(m.hold - now) + " để gia hạn", " expired — " + hms(m.hold - now) + " left to renew");
        return (m.lvl() == 2 ? "⚠ " : "⏳ ") + m.name + Ui.L(" hết hạn sau ", " expires in ") + hms(rem);
    }

    /** So chữ bỏ dấu ("xoay" khớp "Xoay màn", "dan chu" khớp "Dán chữ"): chữ thường, bỏ dấu (NFD), đ → d. */
    static String fold(String s) {
        if (s == null) return "";
        String n = java.text.Normalizer.normalize(s.toLowerCase(Locale.ROOT), java.text.Normalizer.Form.NFD);
        StringBuilder b = new StringBuilder(n.length());
        for (int i = 0; i < n.length(); i++) {
            char ch = n.charAt(i);
            if (Character.getType(ch) == Character.NON_SPACING_MARK) continue;
            b.append(ch == 'đ' ? 'd' : ch);
        }
        return b.toString();
    }
}

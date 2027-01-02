package shop.blueroblox.app;

import android.app.Activity;
import android.app.Dialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.DisplayMetrics;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.Space;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** 02/01 · #173–#177 · 🌍 THAY ĐỔI IP MÁY — giống hệt hộp #vpdlg trên web (blueroblox-site/play.html).
 *  Điện thoại: GET/POST cpapi <id>/vpn (+ host.job chờ việc). Máy PC: host.pc({"do":"vpn","v":"get|dat|doi|cai|tat",…}, 70).
 *  02/01r7 · #180: 2 nút chọn nhanh « Vào web Roblox » / « Ngẫu nhiên », tổng số IP, ghi chú web Roblox từng nước.
 *  02/01r7 · #181: bỏ công tắc « rớt VPN thì ngắt mạng » — VPN rớt thì máy luôn tự về mạng thường. */
final class IpTool {
    interface Host {
        String phoneId();
        boolean isPc();
        String base();
        JSONObject pc(JSONObject body, int giay) throws Exception;
        String job(String base, String job) throws Exception;
        boolean alive();
    }

    private static final String[] XOAY_KEYS = {"giu", "phien", "phut"};
    private static final int[] PHUT_VALS = {5, 10, 15, 30, 60};
    private static final Pattern IPV4_RX = Pattern.compile("\\b(\\d{1,3}(?:\\.\\d{1,3}){3})\\b");
    private static final Locale VI_LOC = new Locale("vi");
    // #184 · lưu danh sách nước trên thiết bị (chung cho mọi máy), giữ tối đa 14 ngày, ghi tối đa 1 lần / phút
    private static final String CACHE_KEY = "vp_ds";
    private static final long CACHE_TTL_MS = 14L * 86400_000L;
    private static final long CACHE_SAVE_GAP_MS = 60_000L;
    private static final String[] DEF_FAST = {"JP", "KR", "TH"};
    private static final String[] DEF_SLOW = {"US", "DE", "NL", "FR", "GB", "CA", "SE", "CH", "PL", "RO", "AT", "FI", "NO", "CZ", "UA", "AU", "IN", "ID", "BR", "SG", "HK"};
    private static final String[] DEF_QUICK = {"XR", "XA"};
    private static long lastCacheSave = 0L;

    private final Activity a;
    private final Host host;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final SharedPreferences sp;

    private Dialog dlg;
    private ScrollView sheetSv;
    private LinearLayout cardBox, bodyBox, quickBox, minsBox, listBox;
    private TextView cdView, sumTv;
    private Button[] xoayBtns;
    private Button[] phutBtns;
    private EditText qIn;

    private String pid = "";
    private JSONObject st = null;
    private final List<JSONObject> nuoc = new ArrayList<>();
    private final List<Cell> cells = new ArrayList<>();
    private final List<String> chonNhanh = new ArrayList<>();         // 02/01r7 · #180: lựa chọn nhanh máy chủ cho dùng (máy chủ cũ: rỗng → ẩn nút)
    private final List<Cell> quicks = new ArrayList<>();
    private int tong = 0;                                             // 02/01r7 · #180: tổng số IP dùng được
    private String lastListSig = "", lastQuickSig = "";
    private String errMsg = null;
    private String loiCuoi = "";
    private int loiN = 0;
    private boolean errTam = false;
    private boolean busy = false;
    private String viec = "";
    private String pickCc = "";
    private String xoay = "giu";
    private int phut = 15;
    private boolean touched = false;
    private boolean gotReal = false;                                  // #184: đã nhận danh sách thật (không rỗng) từ máy chủ của máy này chưa
    private String boPid = "";                                        // 02/01r7 · #181: máy đã được gỡ chế độ ngắt mạng cũ trong lượt mở hộp này
    private int gen = 0;

    private static final class Cell {
        final String cc, loai;
        final int vpn, tor;
        final double ms;
        final LinearLayout root;
        final TextView subTv, ckTv;
        final ProgressBar spin;
        boolean act;

        Cell(String cc, String loai, int vpn, int tor, double ms, LinearLayout root, TextView subTv, TextView ckTv, ProgressBar spin) {
            this.cc = cc; this.loai = loai; this.vpn = vpn; this.tor = tor; this.ms = ms;
            this.root = root; this.subTv = subTv; this.ckTv = ckTv; this.spin = spin;
        }
    }

    /** 02/01r7 · #180, #183: lựa chọn nhanh dùng thay mã nước. « code » CHỈ để gửi máy chủ, không bao giờ hiện ra màn hình. */
    private static final class Spec {
        final String code, key, ic, t, d, tag, conn, name, loi;

        Spec(String code, String key, String ic, String t, String d, String tag, String conn, String name, String loi) {
            this.code = code; this.key = key; this.ic = ic; this.t = t; this.d = d; this.tag = tag; this.conn = conn; this.name = name; this.loi = loi;
        }
    }

    /** #183 · XT (mới) và XR (máy chủ cũ) là MỘT lựa chọn nhanh (cùng key "XT"), gửi máy chủ đúng mã máy chủ đã đưa · XA = ngẫu nhiên · mã nước thường / rỗng → null. */
    private static Spec spec(String code) {
        String c = code == null ? "" : code.trim().toUpperCase(Locale.ROOT);
        if ("XT".equals(c) || "XR".equals(c)) return new Spec(c, "XT", "⭐",
                Ui.L("⭐ IP tốt nhất", "⭐ Best IP"),
                Ui.L("Nhanh, mở được nhiều web", "Fast, opens the most sites"),
                Ui.L("⭐ tốt nhất", "⭐ best"),
                Ui.L("Đang tìm IP tốt nhất…", "Finding the best IP…"),
                Ui.L("IP tốt nhất", "the best IP"),
                Ui.L("Chưa tìm được IP phù hợp, thử lại sau ít phút.", "No suitable IP found yet. Try again in a few minutes."));
        if ("XA".equals(c)) return new Spec(c, "XA", "🎲",
                Ui.L("🎲 Ngẫu nhiên", "🎲 Random"),
                Ui.L("Mỗi lần một nước khác", "A different country each time"),
                Ui.L("🎲 ngẫu nhiên", "🎲 random"),
                Ui.L("Đang nối một nước ngẫu nhiên…", "Connecting to a random country…"),
                Ui.L("nước ngẫu nhiên", "a random country"),
                Ui.L("Chưa nối được, thử lại giúp mình.", "Couldn't connect. Please try again."));
        return null;
    }

    /** #183 · So sánh 2 mã (nước hoặc chọn nhanh): XT và XR là BẰNG nhau để dấu ✓ hiện đúng dù máy chủ cũ hay mới. */
    static boolean sameCode(String a, String b) {
        if (a == null || b == null) return false;
        String ua = a.trim().toUpperCase(Locale.ROOT), ub = b.trim().toUpperCase(Locale.ROOT);
        if (ua.isEmpty() || ub.isEmpty()) return false;
        if (ua.equals(ub)) return true;
        Spec sa = spec(ua), sb = spec(ub);
        return sa != null && sb != null && sa.key.equals(sb.key);
    }

    /** #184 · Danh sách nước có sẵn khi khách chưa từng lưu: hiện ngay không chờ mạng, tong = 0 (ẩn dòng tổng). */
    static JSONObject presetList() {
        JSONObject o = new JSONObject();
        try {
            o.put("tong", 0);
            JSONArray cn = new JSONArray();
            for (String c : DEF_QUICK) cn.put(c);
            o.put("chon", cn);
            JSONArray arr = new JSONArray();
            for (String cc : DEF_FAST) arr.put(new JSONObject().put("cc", cc).put("loai", "nhanh"));
            for (String cc : DEF_SLOW) arr.put(new JSONObject().put("cc", cc).put("loai", "cham"));
            o.put("nuoc", arr);
        } catch (Exception ignored) { }
        return o;
    }

    /** #184 · Đóng gói danh sách nước để lưu vào SharedPreferences khoá "vp_ds". */
    static String encodeCache(long nowMs, int tongVal, List<String> chon, List<JSONObject> list) {
        if (list == null || list.isEmpty()) return null;
        try {
            JSONObject o = new JSONObject();
            o.put("t", nowMs);
            o.put("tong", Math.max(0, tongVal));
            JSONArray cn = new JSONArray();
            if (chon != null) for (int i = 0; i < chon.size(); i++) cn.put(chon.get(i));
            o.put("chon", cn);
            JSONArray arr = new JSONArray();
            for (int i = 0; i < list.size(); i++) {
                JSONObject x = list.get(i);
                if (x == null) continue;
                String cc = x.optString("cc", "").trim().toUpperCase(Locale.ROOT);
                if (cc.isEmpty()) continue;
                JSONObject it = new JSONObject();
                it.put("cc", cc);
                it.put("loai", x.optString("loai", ""));
                it.put("vpn", x.optInt("vpn", 0));
                it.put("tor", x.optInt("tor", 0));
                it.put("ms", x.optDouble("ms", 0));
                arr.put(it);
            }
            if (arr.length() == 0) return null;
            o.put("nuoc", arr);
            return o.toString();
        } catch (Exception ignored) {
            return null;
        }
    }

    /** #184 · Đọc danh sách nước đã lưu; quá 14 ngày hoặc hỏng / rỗng → null (dùng danh sách có sẵn). */
    static JSONObject decodeCache(String raw, long nowMs) {
        if (raw == null || raw.trim().isEmpty()) return null;
        try {
            JSONObject o = new JSONObject(raw);
            long t = o.optLong("t", 0L);
            if (t <= 0L || nowMs - t > CACHE_TTL_MS || t > nowMs + 86400_000L) return null;
            JSONArray arr = o.optJSONArray("nuoc");
            if (arr == null || arr.length() == 0) return null;
            return o;
        } catch (Exception ignored) {
            return null;
        }
    }

    private void loadCacheOrPreset() {
        JSONObject c = decodeCache(sp.getString(CACHE_KEY, ""), System.currentTimeMillis());
        if (c == null) c = presetList();
        nuoc.clear();
        JSONArray arr = c.optJSONArray("nuoc");
        for (int i = 0; arr != null && i < arr.length(); i++) {
            JSONObject item = arr.optJSONObject(i);
            if (item != null) nuoc.add(item);
        }
        chonNhanh.clear();
        JSONArray cn = c.optJSONArray("chon");
        for (int i = 0; cn != null && i < cn.length(); i++) {
            Spec sp_ = spec(cn.optString(i));
            if (sp_ != null) {
                boolean dup = false;
                for (int k = 0; k < chonNhanh.size(); k++) if (sameCode(chonNhanh.get(k), sp_.code)) { dup = true; break; }
                if (!dup) chonNhanh.add(sp_.code);
            }
        }
        tong = Math.max(0, c.optInt("tong", 0));
    }

    private void saveCache() {
        if (nuoc.isEmpty()) return;
        long now = System.currentTimeMillis();
        if (lastCacheSave > 0L && now - lastCacheSave < CACHE_SAVE_GAP_MS) return;
        String s = encodeCache(now, tong, chonNhanh, nuoc);
        if (s != null) {
            sp.edit().putString(CACHE_KEY, s).apply();
            lastCacheSave = now;
        }
    }

    /** 02/01r7 · #180: mã nước THẬT đang dùng; rỗng khi khách chọn nhanh mà máy chủ còn đang tìm. */
    private static String realCc(JSONObject j) {
        String c = j == null ? "" : j.optString("cc", "").trim().toUpperCase(Locale.ROOT);
        return spec(c) != null ? "" : c;
    }

    /** 02/01r7 · #180: lựa chọn nhanh đang dùng (trường chon); khách chọn nước thường → null. */
    private static Spec chonOf(JSONObject j) {
        if (j == null) return null;
        Spec s = spec(j.optString("chon", ""));
        return s != null ? s : spec(j.optString("cc", ""));          // phòng máy chủ lùi bản: mã đặc biệt còn nằm ở cc
    }

    /** 02/01r7 · #180: 1894 → « 1.894 » (tiếng Anh « 1,894 »). */
    static String fmtNum(long n) {
        String s = String.format(Locale.US, "%,d", Math.max(0L, n));
        return Ui.vi() ? s.replace(',', '.') : s;
    }

    IpTool(Activity a, Host host) {
        this.a = a;
        this.host = host;
        this.sp = a.getSharedPreferences("control", Context.MODE_PRIVATE);
    }

    /** 02/01 · #173: settings.data.vpn = {on:false, thu:["8 ký tự đầu mã máy"…]} → ẩn với khách, máy thử vẫn hiện. */
    static boolean tatVoiKhach(String id) {
        JSONObject sd = Api.siteData;
        if (sd == null) return false;
        Object raw = sd.opt("vpn");
        if (!(raw instanceof JSONObject)) return false;
        JSONObject s = (JSONObject) raw;
        if (!Boolean.FALSE.equals(s.opt("on"))) return false;
        String lowId = id == null ? "" : id.toLowerCase(Locale.ROOT);
        JSONArray thu = s.optJSONArray("thu");
        if (thu != null) {
            for (int i = 0; i < thu.length(); i++) {
                Object item = thu.opt(i);
                if (item == null || item == JSONObject.NULL) continue;
                String x = String.valueOf(item);
                if (x.length() >= 8 && lowId.startsWith(x.toLowerCase(Locale.ROOT))) return false;
            }
        }
        return true;
    }

    static String flagEmoji(String cc) {
        if (cc == null || cc.length() != 2) return "🌐";
        Spec sp = spec(cc);
        if (sp != null) return sp.ic;                                 // 02/01r7 · #180: không có cờ cho lựa chọn nhanh
        char c0 = Character.toUpperCase(cc.charAt(0)), c1 = Character.toUpperCase(cc.charAt(1));
        if (c0 < 'A' || c0 > 'Z' || c1 < 'A' || c1 > 'Z') return "🌐";
        return new String(Character.toChars(0x1F1E6 + (c0 - 'A')))
                + new String(Character.toChars(0x1F1E6 + (c1 - 'A')));
    }

    static String countryNameLang(String cc, boolean en) {
        String c = cc == null ? "" : cc.trim().toUpperCase(Locale.ROOT);
        if (c.isEmpty() || spec(c) != null) return "";                // 02/01r7 · #180: không để lộ mã lựa chọn nhanh
        try {
            String n = new Locale("", c).getDisplayCountry(en ? Locale.ENGLISH : VI_LOC);
            if (n != null && !n.trim().isEmpty() && !n.equalsIgnoreCase(c)) return n;
        } catch (Exception ignored) { }
        return c;
    }

    static String countryName(String cc) {
        return countryNameLang(cc, !Ui.vi());
    }

    static String norm(String s) {
        if (s == null) return "";
        String n = Normalizer.normalize(s, Normalizer.Form.NFD);
        StringBuilder b = new StringBuilder(n.length());
        for (int i = 0; i < n.length(); i++) {
            char ch = n.charAt(i);
            if (Character.getType(ch) == Character.NON_SPACING_MARK) continue;
            if (ch == 'đ' || ch == 'Đ') b.append('d');
            else b.append(Character.toLowerCase(ch));
        }
        return b.toString().trim();
    }

    static String fmtCd(long sec) {
        long s = Math.max(0L, sec);
        long hr = s / 3600L, m = (s % 3600L) / 60L, r = s % 60L;
        if (hr > 0) return String.format(Locale.ROOT, "%d:%02d:%02d", hr, m, r);
        return String.format(Locale.ROOT, "%d:%02d", m, r);
    }

    static String errText(String ma, String raw) { return errText(ma, raw, ""); }

    static String errText(String ma, String raw, String chon) {
        String m = ma == null ? "" : ma.trim().toLowerCase(Locale.ROOT);
        Spec sp = spec(chon);                                         // 02/01r7 · #180: 🎮 / 🎲 không gắn với 1 nước → không báo « nước này hết máy »
        if (sp != null && "het_may".equals(m)) return sp.loi;
        if ("het_may".equals(m))
            return Ui.L("Nước này hiện tạm hết máy trống, hãy chọn nước khác hoặc thử lại sau ít phút.",
                    "No servers are available in this country right now — pick another country or try again in a few minutes.");
        if ("het_ip_moi".equals(m))
            return Ui.L("Nước này hiện chưa có IP khác, máy vẫn giữ IP hiện tại.",
                    "No other IP is available in this country right now — keeping your current IP.");
        if ("qua_gio".equals(m))
            return Ui.L("Kết nối quá lâu, hãy thử lại hoặc chọn nước khác.",
                    "Connection timed out — try again or pick another country.");
        if ("mang".equals(m))
            return Ui.L("Lỗi mạng trên máy chủ, thử lại sau vài giây.",
                    "Server network error — try again in a few seconds.");
        if ("nuoc_la".equals(m))
            return Ui.L("Nước này chưa được hỗ trợ.",
                    "This country isn't supported.");
        if (raw != null && !raw.trim().isEmpty()) {
            String t = Srv.cleanVp(raw.trim());
            String lo = t.toLowerCase(Locale.ROOT);
            if (sp != null && (lo.contains("het_may") || lo.contains("hết máy"))) return sp.loi;
            if (lo.contains("het_may") || lo.contains("hết máy"))
                return Ui.L("het_may".equals(lo)
                        ? "Nước này hiện tạm hết máy trống, hãy chọn nước khác hoặc thử lại sau ít phút." : t,
                        "No servers are available in this country right now — pick another country or try again in a few minutes.");
            if (lo.contains("het_ip_moi") || lo.contains("chưa có ip khác"))
                return Ui.L("Nước này hiện chưa có IP khác, máy vẫn giữ IP hiện tại.",
                        "No other IP is available in this country right now — keeping your current IP.");
            if (lo.contains("qua_gio"))
                return Ui.L("Kết nối quá lâu, hãy thử lại hoặc chọn nước khác.",
                        "Connection timed out — try again or pick another country.");
            if ("mang".equals(lo) || lo.contains("\"mang\""))
                return Ui.L("Lỗi mạng trên máy chủ, thử lại sau vài giây.",
                        "Server network error — try again in a few seconds.");
            if (lo.contains("nuoc_la"))
                return Ui.L("Nước này chưa được hỗ trợ.",
                        "This country isn't supported.");
            return Srv.cleanVp(Ui.srv(t));
        }
        return "";
    }

    private static boolean isOld409(String msg) {
        if (msg == null) return false;
        String lo = msg.toLowerCase(Locale.ROOT);
        return lo.contains("old") || lo.contains("chưa cập nhật") || lo.contains("thay đổi ip máy");
    }

    private static String old409Msg() {
        return Ui.L("Máy chủ này chưa cập nhật, thử lại sau ít phút",
                "This server hasn't been updated yet, try again in a few minutes");
    }

    private static String err403Msg() {
        return Ui.L("Chỉ chủ máy mới xem / đổi được IP của máy này.",
                "Only the phone's owner can view or change this phone's IP.");
    }

    private static String cellSub(String loai, int vpn, int tor, double ms, boolean act) {
        int soIp = vpn + tor;
        if ("nhanh".equals(loai)) {
            StringBuilder sb = new StringBuilder();
            if (vpn > 0) sb.append(vpn).append(" IP");
            if (ms >= 30 && !act) {                                  // dưới 30 ms là số nguồn tự khai, không đúng với máy ở VN → bỏ
                if (sb.length() > 0) sb.append(" · ");
                sb.append("~").append(Math.round(ms)).append(" ms");
            }
            return sb.toString();
        }
        return soIp > 0 ? (soIp + " IP") : "";
    }

    private boolean isOpen() {
        return dlg != null && dlg.isShowing() && host.alive();
    }

    private final Runnable pollRun = new Runnable() {
        @Override public void run() {
            if (!isOpen()) return;
            if (busy) { pollSched(); return; }
            boolean prep = st != null && st.optBoolean("dang_bat", false);
            load(!prep && gotReal && hasFast());                     // #184: tiếp tục xin danh sách thật tới khi có nhóm Nhanh thật
        }
    };

    private final Runnable cdRun = new Runnable() {
        @Override public void run() {
            if (!isOpen() || cdView == null || st == null || !st.optBoolean("on", false)) { cdStop(); return; }
            long ke = st.optLong("ke", 0L);
            if (ke <= 0L) { cdStop(); return; }
            long left = Math.max(0L, Math.round(ke - System.currentTimeMillis() / 1000.0));
            cdView.setText(Ui.tnum(Ui.L("Tự đổi IP sau ", "Auto IP change in ") + fmtCd(left)));
            h.postDelayed(this, 1000L);
        }
    };

    private boolean hasFast() {
        for (int i = 0; i < nuoc.size(); i++) if ("nhanh".equals(nuoc.get(i).optString("loai"))) return true;
        return false;
    }

    private void pollStop() { h.removeCallbacks(pollRun); }
    private void cdStop() { h.removeCallbacks(cdRun); }

    void stopTimers() {
        pollStop();
        cdStop();
    }

    void resumeIfOpen() {
        if (isOpen()) {
            cdStart();
            pollSched();
        }
    }

    void close() {
        gen++;
        stopTimers();
        Dialog d = dlg;
        dlg = null;
        sheetSv = null;
        loiCuoi = "";
        if (d != null) {
            try { d.dismiss(); } catch (Exception ignored) { }
        }
    }

    void destroy() {
        close();
        busy = false;
        viec = "";
        pickCc = "";
        h.removeCallbacksAndMessages(null);
    }

    private void pollSched() {
        pollStop();
        if (!isOpen() || (errMsg != null && !errTam) || (st != null && st.has("bat") && !st.optBoolean("bat", true))) return;
        boolean prep = st != null && st.optBoolean("dang_bat", false);
        h.postDelayed(pollRun, errMsg != null ? 10000L : (prep || !gotReal) ? 2000L : 5000L);
    }

    private void cdStart() {
        cdStop();
        if (isOpen() && cdView != null && st != null && st.optBoolean("on", false) && st.optLong("ke", 0L) > 0L) {
            cdRun.run();
        }
    }

    void open() {
        String curId = host.phoneId();
        if (curId == null || curId.isEmpty() || tatVoiKhach(curId) || !host.alive()) return;
        close();
        if (!curId.equals(pid)) {
            pid = curId;
            st = null;
            nuoc.clear();
            chonNhanh.clear();
            tong = 0;
            gotReal = false;
            touched = false;
            busy = false;
            viec = "";
            pickCc = "";
        }
        if (nuoc.isEmpty()) loadCacheOrPreset();                     // #184: hiện ngay danh sách đã lưu hoặc có sẵn, không chờ mạng
        errMsg = null;
        loiCuoi = "";
        loiN = 0;
        errTam = false;
        boPid = "";
        lastListSig = "";
        lastQuickSig = "";
        cells.clear();
        quicks.clear();

        LinearLayout root = Ui.col(a, 10);
        String subTxt = host.isPc()
                ? Ui.L("Chọn nước, máy đổi IP ngay và không mất kết nối điều khiển",
                        "Pick a country — the PC switches IP immediately without losing remote control")
                : Ui.L("Chọn nước, máy đổi IP ngay và không mất kết nối",
                        "Pick a country — the phone switches IP immediately without disconnecting");
        root.addView(Ui.muted(a, subTxt), Ui.fill());

        // Thẻ trạng thái
        cardBox = Ui.col(a, 8);
        cardBox.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
        cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
        root.addView(cardBox, Ui.fill());

        // Thân tuỳ chọn + danh sách nước (ẩn khi lỗi / tạm tắt / đang chuẩn bị lần đầu)
        bodyBox = Ui.col(a, 10);

        // 02/01r7 · #180, #183: chọn nhanh « IP tốt nhất » / « Ngẫu nhiên » (máy chủ cũ không có chon_nhanh → ẩn cả hàng)
        quickBox = Ui.row(a, 8);
        quickBox.setBaselineAligned(false);
        quickBox.setVisibility(View.GONE);
        bodyBox.addView(quickBox, Ui.fill());

        // Tự đổi IP
        TextView rotH = Ui.text(a, Ui.L("Tự đổi IP", "Auto IP rotation"), 12.5f, Ui.MUTED, true);
        bodyBox.addView(rotH, Ui.fill());

        LinearLayout xoayRow = Ui.row(a, 6);
        String[] xoayLabels = {
                Ui.L("Giữ nguyên", "Keep same"),
                Ui.L("Mỗi lần mở máy", "Every session"),
                Ui.L("Theo phút", "Every N min")
        };
        xoayBtns = new Button[3];
        for (int i = 0; i < 3; i++) {
            final String key = XOAY_KEYS[i];
            Button b = Ui.button(a, xoayLabels[i], Ui.GHOST);
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, Ui.sp(12.5f));
            b.setPadding(Ui.dp(6), Ui.dp(6), Ui.dp(6), Ui.dp(6));
            b.setMinHeight(Ui.dp(44));
            b.setMinimumHeight(Ui.dp(44));
            b.setMaxLines(2);
            b.setOnClickListener(v -> {
                if (busy || key.equals(xoay)) return;
                xoay = key;
                saveCfg();
            });
            xoayBtns[i] = b;
            xoayRow.addView(b, Ui.weight(1));
        }
        bodyBox.addView(xoayRow, Ui.fill());

        // Đổi sau mỗi (phút): 5 · 10 · 15 · 30 · 60
        minsBox = Ui.col(a, 6);
        minsBox.addView(Ui.text(a, Ui.L("Đổi sau mỗi (phút)", "Change every (min)"), 12f, Ui.MUTED, true), Ui.fill());
        LinearLayout minsRow = Ui.row(a, 6);
        phutBtns = new Button[PHUT_VALS.length];
        for (int i = 0; i < PHUT_VALS.length; i++) {
            final int pv = PHUT_VALS[i];
            Button b = Ui.button(a, String.valueOf(pv), Ui.GHOST);
            b.setTextSize(TypedValue.COMPLEX_UNIT_SP, Ui.sp(13f));
            b.setPadding(Ui.dp(4), 0, Ui.dp(4), 0);
            b.setMinHeight(Ui.dp(44));
            b.setMinimumHeight(Ui.dp(44));
            b.setOnClickListener(v -> {
                if (busy || pv == phut) return;
                phut = pv;
                saveCfg();
            });
            phutBtns[i] = b;
            minsRow.addView(b, Ui.weight(1));
        }
        minsBox.addView(minsRow, Ui.fill());
        bodyBox.addView(minsBox, Ui.fill());

        // Ô tìm nước (không dấu, tên Việt + Anh + mã 2 chữ)
        qIn = Ui.input(a, Ui.L("Tìm nước…", "Search country…"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        qIn.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
        qIn.setMinHeight(Ui.dp(46));
        qIn.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int start, int count, int after) { }
            @Override public void onTextChanged(CharSequence s, int start, int before, int count) { }
            @Override public void afterTextChanged(Editable s) { renderList(); }
        });
        bodyBox.addView(qIn, Ui.fill());

        // 02/01r7 · #180: tổng số IP + số nước (ẩn khi máy chủ cũ không báo)
        sumTv = Ui.text(a, "", 12f, Ui.MUTED, false);
        sumTv.setVisibility(View.GONE);
        bodyBox.addView(sumTv, Ui.fill());

        // Danh sách nước 2 nhóm
        listBox = Ui.col(a, 8);
        bodyBox.addView(listBox, Ui.fill());
        root.addView(bodyBox, Ui.fill());

        // Lưu ý cuối hộp (#183: bỏ câu đầu)
        TextView note = Ui.text(a, Ui.L(
                "Miễn phí. Máy chủ do tình nguyện viên khắp thế giới góp: đừng đăng nhập ngân hàng, ví tiền khi đang bật. Nhóm chậm hơn có thể bị vài trang web chặn. Game dùng UDP vẫn đi mạng thường để không bị lag. VPN rớt thì máy tự về mạng thường, không mất điều khiển. Nguồn: VPN Gate (Đại học Tsukuba, Nhật Bản) và mạng Tor.",
                "Free. Servers are run by volunteers worldwide: do not sign into banks or wallets while on. The slower group may be blocked by some websites. UDP games still use the normal network to avoid lag. If the VPN drops, the machine goes back to the normal network and you keep control of it. Sources: VPN Gate (University of Tsukuba, Japan) and the Tor network."
        ), 12f, Ui.MUTED, false);
        root.addView(note, Ui.fill());

        Dialog d = Ui.sheet(a, Ui.L("🌍 THAY ĐỔI IP MÁY", "🌍 CHANGE DEVICE IP"), root);
        d.setOnDismissListener(di -> {
            if (dlg == d) {
                stopTimers();
                dlg = null;
                sheetSv = null;
                loiCuoi = "";
            }
        });
        dlg = d;
        d.show();
        sheetSv = null;
        for (ViewParent p = root.getParent(); p != null; p = p.getParent()) {
            if (p instanceof ScrollView) {
                final ScrollView sv = (ScrollView) p;
                sheetSv = sv;
                sv.setDescendantFocusability(ViewGroup.FOCUS_BEFORE_DESCENDANTS);
                sv.setFocusableInTouchMode(true);
                if (Build.VERSION.SDK_INT >= 26) sv.setDefaultFocusHighlightEnabled(false);
                sv.requestFocus();
                sv.post(() -> sv.scrollTo(0, 0));
                break;
            }
        }

        paintCard();
        renderQuick();
        renderSum();
        if (!nuoc.isEmpty()) renderList();
        else syncListState();
        load(false);
    }

    private void paintControls() {
        if (xoayBtns == null || phutBtns == null || minsBox == null) return;
        boolean dis = busy || errMsg != null || (st != null && st.has("bat") && !st.optBoolean("bat", true)); // #184: dang_bat không khoá nút
        for (int i = 0; i < xoayBtns.length; i++) {
            boolean on = XOAY_KEYS[i].equals(xoay);
            xoayBtns[i].setBackground(Ui.round(on ? Ui.BLUE : Ui.CARD2, 12, on ? Ui.BLUE : Ui.LINE));
            xoayBtns[i].setTextColor(on ? Color.WHITE : Ui.FG);
            xoayBtns[i].setEnabled(!dis);
            xoayBtns[i].setAlpha(dis ? 0.5f : 1f);
        }
        minsBox.setVisibility("phut".equals(xoay) ? View.VISIBLE : View.GONE);
        for (int i = 0; i < phutBtns.length; i++) {
            boolean on = PHUT_VALS[i] == phut;
            phutBtns[i].setBackground(Ui.round(on ? Ui.BLUE : Ui.CARD2, 10, on ? Ui.BLUE : Ui.LINE));
            phutBtns[i].setTextColor(on ? Color.WHITE : Ui.FG);
            phutBtns[i].setEnabled(!dis);
            phutBtns[i].setAlpha(dis ? 0.5f : 1f);
        }
    }

    private void paintCard() {
        if (cardBox == null || bodyBox == null) return;
        cardBox.removeAllViews();
        cdView = null;
        cdStop();

        if (errMsg != null) {
            bodyBox.setVisibility(View.GONE);
            cardBox.setBackground(Ui.round(Ui.alpha(Ui.WAIT, Ui.LIGHT ? 24 : 36), 14, Ui.WAIT));
            cardBox.addView(Ui.text(a, errMsg, 14.5f, Ui.FG, true), Ui.fill());
            paintControls();
            return;
        }

        if (st == null) {
            bodyBox.setVisibility(View.VISIBLE);
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            LinearLayout r = Ui.row(a, 10);
            r.addView(miniSpin(), new LinearLayout.LayoutParams(Ui.dp(20), Ui.dp(20)));
            r.addView(Ui.text(a, Ui.L("Đang đọc…", "Loading…"), 15f, Ui.FG, true), Ui.weight(1));
            cardBox.addView(r, Ui.fill());
            addLastErr();
            paintControls();
            return;
        }

        if (st.has("bat") && !st.optBoolean("bat", true)) {
            bodyBox.setVisibility(View.GONE);
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            cardBox.addView(Ui.text(a, Ui.L("Công cụ đang tạm tắt", "This tool is temporarily disabled"), 15f, Ui.FG, true), Ui.fill());
            paintControls();
            return;
        }

        if (st.optBoolean("dang_bat", false) && !st.optBoolean("on", false)) {
            bodyBox.setVisibility(View.VISIBLE);                     // #184: vẫn hiện thân hộp để khách chọn nước ngay
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            LinearLayout r = Ui.row(a, 10);
            r.addView(miniSpin(), new LinearLayout.LayoutParams(Ui.dp(20), Ui.dp(20)));
            LinearLayout tx = Ui.col(a, 2);
            tx.addView(Ui.text(a, Ui.L("Công cụ đang khởi động", "The tool is starting"), 14.5f, Ui.FG, true), Ui.fill());
            tx.addView(Ui.text(a, Ui.L("Cứ chọn nước, máy sẽ tự nối.", "Pick a country, it will connect by itself."), 12.5f, Ui.MUTED, false), Ui.fill());
            r.addView(tx, Ui.weight(1));
            cardBox.addView(r, Ui.fill());
            addLastErr();
            paintControls();
            return;
        }

        if (busy && !viec.isEmpty()) {
            bodyBox.setVisibility(View.VISIBLE);
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            String tl;
            if ("doi".equals(viec)) {
                tl = Ui.L("Đang đổi sang IP mới…", "Switching to a new IP…");
            } else if ("tat".equals(viec)) {
                tl = Ui.L("Đang trả về IP thường…", "Switching back to the normal IP…");
            } else {
                Spec sp = spec(pickCc);
                if (sp != null) tl = sp.conn;
                else if (pickCc == null || pickCc.isEmpty()) tl = Ui.L("Đang nối…", "Connecting…");
                else tl = Ui.L("Đang nối ", "Connecting to ") + countryName(pickCc) + "…";
            }
            LinearLayout r = Ui.row(a, 10);
            r.addView(miniSpin(), new LinearLayout.LayoutParams(Ui.dp(20), Ui.dp(20)));
            LinearLayout tx = Ui.col(a, 2);
            tx.addView(Ui.text(a, tl, 15f, Ui.FG, true), Ui.fill());
            tx.addView(Ui.text(a, Ui.L("Máy vẫn dùng bình thường trong lúc đổi.", "You can keep using it while it switches."), 12.5f, Ui.MUTED, false), Ui.fill());
            r.addView(tx, Ui.weight(1));
            cardBox.addView(r, Ui.fill());
            paintControls();
            return;
        }

        bodyBox.setVisibility(View.VISIBLE);
        boolean on = st.optBoolean("on", false);
        String trang = st.optString("trang", "");
        if (!on || "tat".equals(trang)) {
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            cardBox.addView(Ui.text(a, Ui.L("Máy đang dùng IP thường", "Using normal IP"), 15f, Ui.FG, true), Ui.fill());
            addLastErr();
            paintControls();
            return;
        }

        // 02/01r7 · #180: tên + cờ theo nước THẬT; khách chọn nhanh mà chưa có nước thì dùng tên + biểu tượng của lựa chọn, không hiện mã
        Spec sp = chonOf(st);
        String cc = realCc(st);
        boolean tim = sp != null && cc.isEmpty();
        String nm = tim ? sp.t.substring(sp.t.indexOf(' ') + 1) : countryName(cc);
        String fl = tim ? sp.ic : flagEmoji(cc);
        String ip = st.optString("ip", "").trim();
        String loai = st.optString("loai", "");
        double ms = st.optDouble("ms", 0);
        long ke = st.optLong("ke", 0L);
        boolean isFast = "vpn".equals(loai) || "nhanh".equals(loai);

        LinearLayout top = Ui.row(a, 10);
        LinearLayout info = Ui.col(a, 4);

        if ("noi".equals(trang)) {
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.LINE));
            top.addView(miniSpin(), new LinearLayout.LayoutParams(Ui.dp(20), Ui.dp(20)));
            top.addView(Ui.text(a, fl, 24f, Ui.FG, false), Ui.wrap());
            String tl = tim ? sp.conn : cc.isEmpty() ? Ui.L("Đang nối…", "Connecting…") : Ui.L("Đang nối ", "Connecting to ") + nm + "…";
            info.addView(Ui.text(a, tl, 15f, Ui.FG, true), Ui.fill());
            if (sp != null && !tim) info.addView(badge(sp.tag, Ui.SKY), Ui.wrap());
        } else if ("loi".equals(trang)) {
            cardBox.setBackground(Ui.round(Ui.alpha(Ui.WAIT, Ui.LIGHT ? 24 : 36), 14, Ui.WAIT));
            top.addView(Ui.text(a, fl, 24f, Ui.FG, false), Ui.wrap());
            LinearLayout titleRow = Ui.row(a, 6);
            titleRow.addView(Ui.text(a, nm, 15f, Ui.FG, true), Ui.wrap());
            if (!loai.isEmpty()) titleRow.addView(tagBadge(isFast), Ui.wrap());
            info.addView(titleRow, Ui.fill());
            if (sp != null) info.addView(badge(sp.tag, Ui.SKY), Ui.wrap());
            String et = errText(st.optString("ma", ""), st.optString("loi", ""), st.optString("chon", ""));
            if (et.isEmpty()) et = Ui.L("Chưa nối được", "Connection failed");
            info.addView(Ui.text(a, et + " · " + Ui.L("đang tự thử lại", "retrying automatically"), 13f, Ui.WAIT, false), Ui.fill());
        } else {
            cardBox.setBackground(Ui.round(Ui.CARD2, 14, Ui.OK));
            top.addView(Ui.text(a, fl, 26f, Ui.FG, false), Ui.wrap());
            info.addView(Ui.text(a, nm, 15.5f, Ui.FG, true), Ui.fill());
            Ui.Wrap meta = new Ui.Wrap(a, 6);
            if (!ip.isEmpty()) {
                TextView ipBtn = Ui.text(a, ip, 13.5f, Ui.FG, true);
                ipBtn.setTypeface(Typeface.MONOSPACE, Typeface.BOLD);
                ipBtn.setGravity(Gravity.CENTER_VERTICAL);
                ipBtn.setPadding(Ui.dp(10), Ui.dp(8), Ui.dp(10), Ui.dp(8));
                ipBtn.setMinHeight(Ui.dp(44));
                ipBtn.setContentDescription(Ui.L("Sao chép IP ", "Copy IP ") + ip);
                Ui.ripple(ipBtn, Ui.PANEL, 10, Ui.LINE2);
                ipBtn.setClickable(true);
                ipBtn.setOnClickListener(v -> copyIp(ip));
                meta.addView(ipBtn, Ui.wrap());
            }
            if (ms > 0) {
                TextView msTv = Ui.text(a, Math.round(ms) + " ms", 13f, Ui.MUTED, false);
                msTv.setPadding(0, Ui.dp(10), 0, Ui.dp(10));
                meta.addView(msTv, Ui.wrap());
            }
            if (!loai.isEmpty()) meta.addView(tagBadge(isFast), Ui.wrap());
            if (sp != null) meta.addView(badge(sp.tag, Ui.SKY), Ui.wrap());
            info.addView(meta, Ui.fill());
        }

        if (ke > 0L) {
            cdView = Ui.text(a, "", 12.5f, Ui.SKY, true);
            Ui.num(cdView);
            info.addView(cdView, Ui.fill());
        }
        top.addView(info, Ui.weight(1));
        cardBox.addView(top, Ui.fill());

        LinearLayout acts = Ui.row(a, 8);
        Button bDoi = Ui.button(a, Ui.L("🔄 Đổi IP ngay", "🔄 Change IP now"), Ui.PRIMARY);
        Button bTat = Ui.button(a, Ui.L("Tắt, dùng IP thường", "Turn off, use normal IP"), Ui.GHOST);
        bDoi.setTextSize(TypedValue.COMPLEX_UNIT_SP, Ui.sp(13f));
        bTat.setTextSize(TypedValue.COMPLEX_UNIT_SP, Ui.sp(13f));
        bDoi.setPadding(Ui.dp(8), 0, Ui.dp(8), 0);
        bTat.setPadding(Ui.dp(8), 0, Ui.dp(8), 0);
        bDoi.setEnabled(!busy); bDoi.setAlpha(busy ? 0.55f : 1f);
        bTat.setEnabled(!busy); bTat.setAlpha(busy ? 0.55f : 1f);
        bDoi.setOnClickListener(v -> doAction("doi", null, true));
        bTat.setOnClickListener(v -> doAction("tat", null, true));
        acts.addView(bDoi, Ui.weight(1));
        acts.addView(bTat, Ui.weight(1));
        cardBox.addView(acts, Ui.fill());
        addLastErr();

        cdStart();
        paintControls();
    }

    private void addLastErr() {
        if (!busy && loiCuoi != null && !loiCuoi.isEmpty()) {
            cardBox.addView(Ui.text(a, "⚠️ " + loiCuoi, 12.5f, Ui.WAIT, false), Ui.fill());
        }
    }

    private TextView tagBadge(boolean isFast) {
        return badge(isFast ? Ui.L("Nhanh", "Fast") : Ui.L("Chậm hơn", "Slower"), isFast ? Ui.OK : Ui.WAIT);
    }

    private TextView badge(String s, int col) {
        TextView t = Ui.text(a, s, 11.5f, col, true);
        t.setPadding(Ui.dp(8), Ui.dp(2), Ui.dp(8), Ui.dp(3));
        t.setBackground(Ui.round(Ui.alpha(col, 36), 99, 0));
        return t;
    }

    private ProgressBar miniSpin() {
        ProgressBar pb = new ProgressBar(a, null, android.R.attr.progressBarStyleSmall);
        pb.setIndeterminate(true);
        return pb;
    }

    private void copyIp(String ip) {
        try {
            ClipboardManager cm = (ClipboardManager) a.getSystemService(Context.CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("IP", ip));
            Ui.toast(a, Ui.L("Đã chép vào bộ nhớ tạm.", "Copied to clipboard."));
        } catch (Exception ignored) { }
    }

    private int gridCols() {
        DisplayMetrics dm = a.getResources().getDisplayMetrics();
        float wDp = dm.density > 0 ? dm.widthPixels / dm.density : 360f;
        return wDp >= 600f ? 3 : 2;
    }

    /** 02/01r7 · #180: 2 nút chọn nhanh chia đôi chiều ngang; chỉ dựng lại khi máy chủ đổi danh sách, lúc hỏi lại chỉ tô trạng thái. */
    private void renderQuick() {
        if (quickBox == null) return;
        String sig = chonNhanh.toString();
        if (!sig.equals(lastQuickSig)) {
            lastQuickSig = sig;
            quickBox.removeAllViews();
            quicks.clear();
            for (int i = 0; i < chonNhanh.size(); i++) {
                Spec sp = spec(chonNhanh.get(i));
                if (sp != null) quickBox.addView(buildQuick(sp), new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
            }
        }
        quickBox.setVisibility(quicks.isEmpty() ? View.GONE : View.VISIBLE);
    }

    private View buildQuick(Spec sp) {
        final String code = sp.code;
        LinearLayout b = Ui.row(a, 8);
        b.setPadding(Ui.dp(10), Ui.dp(8), Ui.dp(10), Ui.dp(8));
        b.setMinimumHeight(Ui.dp(56));
        b.setBackground(Ui.round(Ui.CARD2, 12, Ui.LINE));
        b.setClickable(true);
        b.setFocusable(true);

        LinearLayout tx = Ui.col(a, 2);                               // chữ dài thì xuống dòng, không cắt
        tx.addView(Ui.text(a, sp.t, 13.5f, Ui.FG, true), Ui.fill());
        tx.addView(Ui.text(a, sp.d, 11.5f, Ui.MUTED, false), Ui.fill());
        b.addView(tx, Ui.weight(1));

        TextView ck = Ui.text(a, "✓", 15f, Ui.OK, true);
        ck.setVisibility(View.GONE);
        b.addView(ck, Ui.wrap());

        ProgressBar spn = miniSpin();
        spn.setVisibility(View.GONE);
        b.addView(spn, new LinearLayout.LayoutParams(Ui.dp(18), Ui.dp(18)));

        b.setOnClickListener(v -> {
            if (busy) return;
            doAction("dat", code, false);
        });
        quicks.add(new Cell(code, "", 0, 0, 0, b, null, ck, spn));
        return b;
    }

    /** 02/01r7 · #180, #183: « 2.063 IP · 57 nước » (ẩn khi tong = 0). */
    private String sumText() {
        if (tong <= 0) return "";
        String ip = fmtNum(tong), n = fmtNum(nuoc.size());
        return Ui.L(ip + " IP · " + n + " nước", ip + " IPs · " + n + " countries");
    }

    private void renderSum() {
        if (sumTv == null) return;
        String s = sumText();
        if (!s.equals(sumTv.getText().toString())) sumTv.setText(s);
        sumTv.setVisibility(s.isEmpty() ? View.GONE : View.VISIBLE);
    }

    private void renderList() {
        if (listBox == null) return;
        String q = norm(qIn == null ? "" : qIn.getText().toString());
        int cols = gridCols();
        StringBuilder sig = new StringBuilder();
        sig.append(Ui.vi() ? 'v' : 'e').append('|').append(cols).append('|').append(q).append('|');
        for (int i = 0; i < nuoc.size(); i++) {
            JSONObject x = nuoc.get(i);
            sig.append(x.optString("cc")).append(',').append(x.optString("loai")).append(',')
                    .append(x.optInt("vpn")).append(',').append(x.optInt("tor")).append(',')
                    .append(Math.round(x.optDouble("ms", 0))).append(';');
        }
        String newSig = sig.toString();
        if (newSig.equals(lastListSig) && listBox.getChildCount() > 0) {
            syncListState();
            return;
        }
        lastListSig = newSig;
        listBox.removeAllViews();
        cells.clear();

        List<JSONObject> fast = new ArrayList<>(), slow = new ArrayList<>();
        for (int i = 0; i < nuoc.size(); i++) {
            JSONObject x = nuoc.get(i);
            String cc = x.optString("cc", "").toUpperCase(Locale.ROOT);
            if (cc.isEmpty()) continue;
            if (!q.isEmpty()) {
                boolean match = cc.toLowerCase(Locale.ROOT).contains(q)
                        || norm(countryNameLang(cc, false)).contains(q)
                        || norm(countryNameLang(cc, true)).contains(q);
                if (!match) continue;
            }
            if ("nhanh".equals(x.optString("loai"))) fast.add(x);
            else slow.add(x);
        }

        if (!fast.isEmpty()) {
            listBox.addView(groupHead(Ui.L("⚡ Nhanh", "⚡ Fast")), Ui.fill());
            addGrid(fast, cols);
        }
        if (!slow.isEmpty()) {
            listBox.addView(groupHead(Ui.L("🌐 Thêm nhiều nước (chậm hơn)", "🌐 More countries (slower)")), Ui.fill());
            addGrid(slow, cols);
        }
        if (fast.isEmpty() && slow.isEmpty()) {
            String empty = !nuoc.isEmpty()
                    ? Ui.L("Không tìm thấy nước phù hợp.", "No matching countries found.")
                    : Ui.L("Chưa có danh sách nước.", "No countries available yet.");
            TextView tv = Ui.text(a, empty, 13f, Ui.MUTED, false);
            tv.setPadding(Ui.dp(4), Ui.dp(8), Ui.dp(4), Ui.dp(8));
            listBox.addView(tv, Ui.fill());
        }
        syncListState();
    }

    private TextView groupHead(String text) {
        TextView t = Ui.text(a, text, 12.5f, Ui.MUTED, true);
        t.setPadding(Ui.dp(2), Ui.dp(4), Ui.dp(2), Ui.dp(2));
        return t;
    }

    private void addGrid(List<JSONObject> items, int cols) {
        for (int i = 0; i < items.size(); i += cols) {
            LinearLayout r = Ui.row(a, 8);
            r.setBaselineAligned(false);
            for (int c = 0; c < cols; c++) {
                int idx = i + c;
                // 02/01r7 · #180: ô có dòng « không vào web Roblox » cao hơn → cả hàng cao bằng nhau (chỗ trống dùng Space: View thường có thể kéo giãn hàng)
                r.addView(idx < items.size() ? buildCell(items.get(idx)) : new Space(a),
                        new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f));
            }
            listBox.addView(r, Ui.fill());
        }
    }

    private View buildCell(JSONObject x) {
        final String cc = x.optString("cc", "").toUpperCase(Locale.ROOT);
        String loai = x.optString("loai", "");
        int vpn = x.optInt("vpn", 0), tor = x.optInt("tor", 0);
        double ms = x.optDouble("ms", 0);

        LinearLayout cell = Ui.row(a, 8);
        cell.setPadding(Ui.dp(10), Ui.dp(8), Ui.dp(10), Ui.dp(8));
        cell.setMinimumHeight(Ui.dp(50));
        cell.setBackground(Ui.round(Ui.CARD2, 12, Ui.LINE));
        cell.setClickable(true);
        cell.setFocusable(true);

        TextView fl = Ui.text(a, flagEmoji(cc), 19f, Ui.FG, false);
        cell.addView(fl, Ui.wrap());

        LinearLayout tx = Ui.col(a, 1);
        TextView nm = Ui.text(a, countryName(cc), 13.5f, Ui.FG, true);
        nm.setTypeface(Ui.font(Ui.W600));
        nm.setSingleLine(true);
        nm.setEllipsize(TextUtils.TruncateAt.END);
        tx.addView(nm, Ui.fill());

        TextView sub = Ui.text(a, cellSub(loai, vpn, tor, ms, false), 11.5f, Ui.MUTED, false);
        sub.setSingleLine(true);
        sub.setEllipsize(TextUtils.TruncateAt.END);
        tx.addView(sub, Ui.fill());
        cell.addView(tx, Ui.weight(1));

        TextView ck = Ui.text(a, "✓", 15f, Ui.OK, true);
        ck.setVisibility(View.GONE);
        cell.addView(ck, Ui.wrap());

        ProgressBar spn = miniSpin();
        spn.setVisibility(View.GONE);
        cell.addView(spn, new LinearLayout.LayoutParams(Ui.dp(18), Ui.dp(18)));

        cell.setOnClickListener(v -> {
            if (busy) return;
            doAction("dat", cc, false);
        });
        cells.add(new Cell(cc, loai, vpn, tor, ms, cell, sub, ck, spn));
        return cell;
    }

    private void paintPick(Cell c, boolean act) {
        boolean spin = busy && sameCode(c.cc, pickCc);
        if (c.act != act) {
            c.act = act;
            c.root.setSelected(act);
            c.root.setBackground(act
                    ? Ui.round(Ui.alpha(Ui.BLUE, Ui.LIGHT ? 24 : 44), 12, Ui.SKY)
                    : Ui.round(Ui.CARD2, 12, Ui.LINE));
        }
        c.root.setEnabled(!busy);
        c.root.setAlpha(busy ? 0.55f : 1f);
        c.spin.setVisibility(spin ? View.VISIBLE : View.GONE);
        c.ckTv.setVisibility(!spin && act ? View.VISIBLE : View.GONE);
    }

    private void syncListState() {
        boolean on = st != null && st.optBoolean("on", false);
        Spec cur = on ? chonOf(st) : null;
        for (int i = 0; i < quicks.size(); i++) {
            Cell c = quicks.get(i);
            paintPick(c, cur != null && sameCode(cur.code, c.cc));
        }
        String curCc = on ? realCc(st) : "";
        for (int i = 0; i < cells.size(); i++) {
            Cell c = cells.get(i);
            boolean act = !curCc.isEmpty() && curCc.equals(c.cc);
            paintPick(c, act);
            String s = cellSub(c.loai, c.vpn, c.tor, c.ms, act);
            if (!s.equals(c.subTv.getText().toString())) c.subTv.setText(s);
        }
    }

    // ---------------- Gọi máy chủ (điện thoại: cpapi · máy PC: pcRpc 70s) ----------------
    private JSONObject callApi(boolean post, boolean noList, JSONObject body) throws Exception {
        String id = host.phoneId();
        if (host.isPc()) {
            JSONObject q = new JSONObject();
            if (post && body != null) {
                Iterator<String> it = body.keys();
                while (it.hasNext()) {
                    String k = it.next();
                    q.put(k, body.opt(k));
                }
                q.put("v", body.optString("do", "get"));
                q.put("do", "vpn");
            } else {
                q.put("do", "vpn");
                q.put("v", "get");
                q.put("nuoc", noList ? 0 : 1);
            }
            JSONObject res;
            try {
                res = host.pc(q, 70);
            } catch (Exception e) {
                String m = e.getMessage() == null ? "" : e.getMessage();
                if ("OFFLINE".equals(m))
                    throw new Exception(Ui.L("Máy chưa kết nối, mở lại màn hình rồi thử.",
                            "The PC isn't connected — reopen the screen and try again."));
                if ("TIMEOUT".equals(m))
                    throw new Exception(Ui.L("Máy trả lời chậm, thử lại.",
                            "The PC responded slowly, please try again."));
                throw e;
            }
            if (res == null)
                throw new Exception(Ui.L("Máy trả lời chậm, thử lại.",
                        "The PC responded slowly, please try again."));
            if (!res.optBoolean("ok", true) && "UNKNOWN".equals(res.optString("err")))
                throw new Exception(Ui.L("Máy này đang chờ tự cập nhật (trong vài phút tới), hoặc là máy Ubuntu chưa dùng được công cụ này.",
                        "This PC is waiting to auto-update (within a few minutes), or it's an Ubuntu PC which doesn't support this tool yet."));
            return res;
        }
        String base = host.base();
        if (post) return Api.cpAt(base, "POST", id + "/vpn", body);
        return Api.cpAt(base, "GET", id + "/vpn" + (noList ? "?nuoc=0" : ""), null);
    }

    private interface Task { JSONObject run() throws Exception; }
    private interface Done { void ok(JSONObject j); void fail(Exception e); }

    private void bg(Task t, Done cb) {
        Thread th = new Thread(() -> {
            try {
                JSONObject r = t.run();
                h.post(() -> { if (host.alive()) cb.ok(r); });
            } catch (Exception e) {
                h.post(() -> { if (host.alive()) cb.fail(e); });
            }
        }, "BRS-vpn");
        th.setDaemon(true);
        th.start();
    }

    private static JSONObject merge(JSONObject old, JSONObject patch) {
        JSONObject out = new JSONObject();
        try {
            if (old != null) {
                Iterator<String> it = old.keys();
                while (it.hasNext()) { String k = it.next(); out.put(k, old.opt(k)); }
            }
            if (patch != null) {
                if (patch.has("on")) out.remove("chon");              // 02/01r7 · #180: trạng thái mới không có « chon » = khách đã chọn nước thường
                Iterator<String> it = patch.keys();
                while (it.hasNext()) { String k = it.next(); out.put(k, patch.opt(k)); }
            }
        } catch (Exception ignored) { }
        return out;
    }

    /** Cài đặt gửi kèm « dat » / « cai ». 02/01r7 · #181: « ngat » LUÔN false — VPN rớt thì máy về mạng thường, không mất điều khiển. */
    private static JSONObject withCfg(JSONObject body, String x, int p) throws Exception {
        return body.put("xoay", x).put("phut", p).put("ngat", false);
    }

    /** 02/01r7 · #181: máy còn giữ chế độ ngắt mạng do bản cũ bật → lặng lẽ tắt giúp, mỗi máy 1 lần trong 1 lượt mở hộp. */
    private void boNgat(String curPid) {
        if (busy || st == null || !st.optBoolean("on", false) || !Boolean.TRUE.equals(st.opt("ngat")) || curPid.equals(boPid)) return;
        boPid = curPid;
        final String sx = xoay;
        final int sp_ = phut;
        bg(() -> callApi(true, false, withCfg(new JSONObject().put("do", "cai"), sx, sp_)), new Done() {
            @Override public void ok(JSONObject j) { }
            @Override public void fail(Exception e) { }
        });
    }

    /** 02/01r7 · #180, #183: chon_nhanh + tong chỉ có ở lần đọc kèm danh sách nước; lần đọc gọn (nuoc=0) không có thì giữ số đang hiện. */
    private void readQuick(JSONObject j, boolean noList) {
        JSONArray cn = j.optJSONArray("chon_nhanh");
        if (cn != null || !noList) {
            chonNhanh.clear();
            for (int i = 0; cn != null && i < cn.length(); i++) {
                Spec sp = spec(cn.optString(i));
                if (sp != null) {
                    boolean dup = false;
                    for (int k = 0; k < chonNhanh.size(); k++) if (sameCode(chonNhanh.get(k), sp.code)) { dup = true; break; }
                    if (!dup) chonNhanh.add(sp.code);
                }
            }
        }
        int t = Math.max(0, j.optInt("tong", 0));
        if (t > 0 || !noList) tong = t;
    }

    private void load(final boolean noList) {
        final int g = ++gen;
        final String curPid = host.phoneId();
        if (curPid == null || curPid.isEmpty()) return;
        bg(() -> callApi(false, noList, null), new Done() {
            @Override public void ok(JSONObject j) {
                if (g != gen || !curPid.equals(host.phoneId()) || !isOpen()) return;
                if (j != null && !j.optBoolean("ok", true)) {
                    String em = errText(j.optString("ma", ""), j.optString("loi", j.optString("error", "")));
                    errMsg = em.isEmpty() ? Ui.L("Không đọc được trạng thái đổi IP.", "Couldn't read IP status.") : em;
                    errTam = false;
                    paintCard();
                    return;
                }
                pid = curPid;
                loiN = 0;
                errMsg = null;
                errTam = false;
                st = j != null ? j : new JSONObject();
                if (st.optBoolean("on", false) || !touched) {
                    String x = st.optString("xoay", "");
                    if ("giu".equals(x) || "phien".equals(x) || "phut".equals(x)) xoay = x;
                    int ph = st.optInt("phut", 0);
                    if (ph >= 5) phut = ph;
                }
                boNgat(curPid);
                paintCard();
                JSONArray arr = !noList ? st.optJSONArray("nuoc") : null;
                if (arr != null && arr.length() > 0) {               // #184: có danh sách thật → thay danh sách tạm + lưu lại
                    nuoc.clear();
                    for (int i = 0; i < arr.length(); i++) {
                        JSONObject item = arr.optJSONObject(i);
                        if (item != null) nuoc.add(item);
                    }
                    gotReal = true;
                    readQuick(st, false);
                    saveCache();
                    renderQuick();
                    renderList();
                } else if (noList) {
                    readQuick(st, true);
                    renderQuick();
                    syncListState();
                } else {                                             // #184: máy chủ trả rỗng (đang khởi động) → giữ danh sách tạm, không xoá trắng
                    syncListState();
                }
                renderSum();
                pollSched();
            }

            @Override public void fail(Exception e) {
                if (g != gen || !curPid.equals(host.phoneId()) || !isOpen()) return;
                int code = (e instanceof Api.ApiError) ? ((Api.ApiError) e).status : 0;
                boolean tam = code == 0 || code == 408 || code == 429 || code >= 500;
                loiN++;
                if (tam && st != null && loiN < 3) {
                    pollSched();
                    return;
                }
                errMsg = formatLoadErr(e);
                errTam = tam;
                paintCard();
                if (tam) pollSched();
            }
        });
    }

    private String formatLoadErr(Exception e) {
        if (e instanceof Api.ApiError) {
            int code = ((Api.ApiError) e).status;
            String raw = Srv.cleanVp(e.getMessage() == null ? "" : e.getMessage());
            if (code == 403) return err403Msg();
            if (code == 409 && isOld409(raw)) return old409Msg();
            String t = errText("", raw);
            return Ui.L("Không đọc được: ", "Couldn't read it: ") + (t.isEmpty() ? Api.friendly(e) : t);
        }
        if (e instanceof java.io.IOException) {
            return Ui.L("Không đọc được: ", "Couldn't read it: ") + Api.friendly(e);
        }
        String raw = Srv.cleanVp(e.getMessage() == null ? "" : e.getMessage());
        return Ui.L("Không đọc được: ", "Couldn't read it: ") + (raw.isEmpty() ? Api.friendly(e) : raw);
    }

    private String formatActErr(Exception e, String chon) {
        if (e instanceof Api.ApiError) {
            int code = ((Api.ApiError) e).status;
            String raw = e.getMessage() == null ? "" : e.getMessage();
            if (code == 403) return err403Msg();
            if (code == 409 && isOld409(raw)) return old409Msg();
            String t = errText("", raw, chon);
            if (!t.isEmpty()) return t;
        } else if (e instanceof java.io.IOException) {
            return Api.friendly(e);
        } else {
            String t = errText("", e.getMessage(), chon);
            if (!t.isEmpty()) return t;
        }
        return Ui.L("Không đổi được IP.", "Couldn't change IP.");
    }

    private void saveCfg() {
        paintControls();
        if (st == null || !st.optBoolean("on", false)) { touched = true; return; }
        if (busy) return;
        busy = true;
        loiCuoi = "";
        paintControls();
        syncListState();
        final String sx = xoay;
        final int sp_ = phut;
        bg(() -> callApi(true, false, withCfg(new JSONObject().put("do", "cai"), sx, sp_)), new Done() {
            @Override public void ok(JSONObject j) {
                busy = false;
                viec = "";
                if (j != null && !j.optBoolean("ok", true)) {
                    String em = errText(j.optString("ma", ""), j.optString("loi", j.optString("error", "")));
                    String msg = Ui.L("Không lưu được: ", "Couldn't save: ") + em;
                    loiCuoi = msg;
                    Ui.toast(a, msg);
                    if (isOpen()) paintCard();
                } else {
                    loiCuoi = "";
                    st = merge(st, j);
                    touched = false;
                    if (isOpen()) paintCard();
                }
                if (isOpen()) { paintControls(); syncListState(); }
            }

            @Override public void fail(Exception e) {
                busy = false;
                viec = "";
                String msg = Ui.L("Không lưu được: ", "Couldn't save: ") + formatActErr(e, "");
                loiCuoi = msg;
                Ui.toast(a, msg);
                if (isOpen()) { paintCard(); paintControls(); syncListState(); }
            }
        });
    }

    /** 02/01r7 · #180: tên báo cho khách — nước thật máy chủ trả về, chưa có thì nước vừa bấm / tên lựa chọn nhanh (không bao giờ là mã). */
    private static String doneName(String real, String picked) {
        Spec sp = spec(picked);
        return !real.isEmpty() ? countryName(real) : sp != null ? sp.name : countryName(picked);
    }

    private void doAction(final String what, final String cc, boolean confirmed) {
        final String curPid = host.phoneId();
        if (busy || curPid == null || curPid.isEmpty()) return;
        if ("dat".equals(what) && host.isPc() && !(st != null && st.optBoolean("on", false)) && !confirmed) {
            final String prefKey = "cb_vp_pc_ok_" + curPid;
            if (!"1".equals(sp.getString(prefKey, ""))) {
                Ui.confirm(a,
                        Ui.L("🌍 Đổi IP máy", "🌍 Change PC IP"),
                        Ui.L("Mọi phần mềm trong máy sẽ ra mạng bằng IP nước ngoài. Kết nối điều khiển vẫn giữ nguyên. Trang đang mở có thể phải tải lại.",
                                "All apps on this PC will connect through a foreign IP. Remote control stays connected. Open web pages may need to reload."),
                        Ui.L("Đổi IP", "Change IP"),
                        () -> {
                            sp.edit().putString(prefKey, "1").apply();
                            doAction(what, cc, true);
                        });
                return;
            }
        }

        busy = true;
        viec = what;
        pickCc = "dat".equals(what) && cc != null ? cc.toUpperCase(Locale.ROOT) : "";
        loiCuoi = "";
        paintCard();
        if (qIn != null && qIn.hasFocus()) {
            qIn.clearFocus();
            InputMethodManager imm = (InputMethodManager) a.getSystemService(Context.INPUT_METHOD_SERVICE);
            if (imm != null) imm.hideSoftInputFromWindow(qIn.getWindowToken(), 0);
        }
        if (sheetSv != null && sheetSv.getScrollY() > 0) {
            sheetSv.smoothScrollTo(0, 0);
        }
        syncListState();

        final String selCc = pickCc, sx = xoay, base = host.base();
        final String chon = "dat".equals(what) ? selCc : st == null ? "" : st.optString("chon", "");      // 02/01r7 · #180: để báo lỗi đúng câu cho 🎮 / 🎲
        final int sp_ = phut;
        final boolean pcMode = host.isPc();

        bg(() -> {
            JSONObject body = new JSONObject().put("do", what);
            if ("dat".equals(what)) withCfg(body.put("cc", selCc), sx, sp_);
            JSONObject j = callApi(true, false, body);
            if (!pcMode && j != null && !j.optString("job").isEmpty()) {
                String jmsg = host.job(base, j.optString("job"));
                return new JSONObject().put("_job_done", true).put("_msg", jmsg == null ? "" : jmsg);
            }
            return j;
        }, new Done() {
            @Override public void ok(JSONObject j) {
                busy = false;
                viec = "";
                String doneCc = pickCc;
                pickCc = "";
                touched = false;
                if (pcMode) {
                    if (j != null && !j.optBoolean("ok", true)) {
                        String em = errText(j.optString("ma", ""), j.optString("loi", j.optString("error", "")), chon);
                        String msg = em.isEmpty() ? Ui.L("Không đổi được IP.", "Couldn't change IP.") : em;
                        loiCuoi = msg;
                        Ui.toast(a, msg);
                    } else if (j != null) {
                        loiCuoi = "";
                        st = merge(st, j);
                        String nm = doneName(realCc(j), doneCc);
                        String ip = j.optString("ip", "").trim();
                        String ipTxt = ip.isEmpty() ? "" : " (" + ip + ")";
                        if ("dat".equals(what)) Ui.toast(a, Ui.L("Đã đổi IP sang " + nm + ipTxt + ".", "IP changed to " + nm + ipTxt + "."));
                        else if ("doi".equals(what)) Ui.toast(a, Ui.L("Đã đổi sang IP mới" + (ip.isEmpty() ? "" : " " + ip) + ".", "Changed to new IP" + (ip.isEmpty() ? "" : " " + ip) + "."));
                        else if ("tat".equals(what)) Ui.toast(a, Ui.L("Đã tắt, máy dùng IP thường.", "Turned off, using normal IP."));
                    }
                } else if (j != null && j.optBoolean("_job_done", false)) {
                    loiCuoi = "";
                    String jmsg = Srv.cleanVp(j.optString("_msg", ""));
                    if ("dat".equals(what) && !(spec(doneCc) != null && Srv.hasVi(jmsg))) {      // 02/01r7 · #180: chọn nhanh → câu của máy chủ đã ghi sẵn nước thật
                        String nm = doneName("", doneCc);
                        Matcher m = IPV4_RX.matcher(jmsg);
                        String ipTxt = m.find() ? " (" + m.group(1) + ")" : "";
                        Ui.toast(a, Ui.L("Đã đổi IP sang " + nm + ipTxt + ".", "IP changed to " + nm + ipTxt + "."));
                    } else {
                        Ui.toast(a, jmsg.isEmpty() ? Ui.L("Đã cập nhật IP.", "IP updated.") : jmsg);
                    }
                } else if (j != null && !j.optBoolean("ok", true)) {
                    String em = errText(j.optString("ma", ""), j.optString("loi", j.optString("error", "")), chon);
                    String msg = em.isEmpty() ? Ui.L("Không đổi được IP.", "Couldn't change IP.") : em;
                    loiCuoi = msg;
                    Ui.toast(a, msg);
                } else {
                    loiCuoi = "";
                }
                if (isOpen()) { paintCard(); syncListState(); load(gotReal && !nuoc.isEmpty()); }
                else { paintControls(); syncListState(); }
            }

            @Override public void fail(Exception e) {
                busy = false;
                viec = "";
                pickCc = "";
                String msg = formatActErr(e, chon);
                loiCuoi = msg;
                Ui.toast(a, msg);
                if (isOpen()) { paintCard(); syncListState(); load(gotReal && !nuoc.isEmpty()); }
                else { paintControls(); syncListState(); }
            }
        });
    }
}

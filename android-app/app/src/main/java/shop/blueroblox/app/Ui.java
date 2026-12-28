package shop.blueroblox.app;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.RadialGradient;
import android.graphics.Rect;
import android.graphics.Shader;
import android.graphics.drawable.Drawable;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.os.Build;
import android.text.InputType;
import android.text.method.HideReturnsTransformationMethod;
import android.text.method.PasswordTransformationMethod;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.widget.ImageView;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.text.NumberFormat;
import java.util.Locale;

/** Màu, chữ, nút, thẻ… dùng chung cho mọi màn hình.
 *  Giao diện CLOUD BLUE (mệnh Thuỷ) giống web: 2 chế độ Sáng (« Trời xanh ») / Tối (« Đêm xanh »), viền xanh neon. */
public final class Ui {
    public static int BG, PANEL, PANEL2, LINE, LINE2, FG, MUTED, BLUE, SKY, OK, WAIT, BAD, SUNK, RING, HINT, MONEY;   // MONEY: màu tiền & ưu đãi
    public static int BG2, CARD2, BLUE2, CYAN;                                                // 12/12a · token web thêm (SPEC VTX2 1.3)
    public static boolean LIGHT;
    static { apply(false); }

    /** Đổi bảng màu. light = Thuỷ ngày (nền trời), ngược lại = Thuỷ đêm (xanh mực).
     *  12/12a (#107–#111 · SPEC VTX2 1.3): ĐÚNG token web (index.html html[data-theme=light|dark]) — bg / bg2 / panel / card2 / panel2 / sunk /
     *  line / line2 / fg / muted / blue / blue2 / cyan / money(deep) / ok / warn / bad / ring. */
    public static void apply(boolean light) {
        LIGHT = light;
        if (light) {
            BG = Color.rgb(230, 243, 255); BG2 = Color.rgb(214, 235, 255);                                    // #e6f3ff · #d6ebff
            PANEL = Color.rgb(255, 255, 255); CARD2 = Color.rgb(242, 248, 255); PANEL2 = Color.rgb(238, 245, 255); // #fff · #f2f8ff · #eef5ff
            LINE = Color.argb(41, 43, 110, 240); LINE2 = Color.argb(77, 43, 110, 240);                        // rgba(43,110,240,.16 / .30)
            FG = Color.rgb(10, 26, 58); MUTED = Color.rgb(74, 93, 130);                                       // #0a1a3a · #4a5d82
            BLUE = Color.rgb(43, 110, 240); BLUE2 = Color.rgb(31, 95, 224); CYAN = Color.rgb(27, 127, 214);    // #2b6ef0 · #1f5fe0 · #1b7fd6
            SKY = Color.rgb(15, 63, 179); MONEY = Color.rgb(15, 63, 179);                                     // deep / money #0f3fb3
            OK = Color.rgb(14, 159, 116); WAIT = Color.rgb(178, 107, 0); BAD = Color.rgb(224, 53, 79);         // #0e9f74 · #b26b00 · #e0354f
            SUNK = Color.rgb(238, 244, 252); RING = Color.argb(77, 70, 165, 255); HINT = Color.argb(150, 74, 93, 130); // #eef4fc · rgba(70,165,255,.30)
        } else {
            BG = Color.rgb(7, 18, 38); BG2 = Color.rgb(11, 26, 54);                                           // #071226 · #0b1a36
            PANEL = Color.rgb(13, 29, 61); CARD2 = Color.rgb(16, 36, 74); PANEL2 = Color.rgb(16, 36, 74);      // #0d1d3d · #10244a
            LINE = Color.argb(56, 90, 175, 255); LINE2 = Color.argb(92, 90, 175, 255);                        // rgba(90,175,255,.22 / .36)
            FG = Color.rgb(232, 241, 255); MUTED = Color.rgb(159, 180, 216);                                  // #e8f1ff · #9fb4d8
            BLUE = Color.rgb(61, 134, 255); BLUE2 = Color.rgb(43, 110, 240); CYAN = Color.rgb(140, 196, 255);  // #3d86ff · #2b6ef0 · #8cc4ff
            SKY = Color.rgb(140, 196, 255); MONEY = Color.rgb(242, 247, 255);                                 // deep #8cc4ff · money #f2f7ff
            OK = Color.rgb(60, 224, 176); WAIT = Color.rgb(255, 214, 102); BAD = Color.rgb(255, 107, 129);     // #3ce0b0 · #ffd666 · #ff6b81
            SUNK = Color.rgb(6, 17, 42); RING = Color.argb(77, 90, 175, 255); HINT = Color.argb(150, 159, 180, 216);
        }
    }

    /** 12/12a (#109 · bảng 1.2) · màu dải của 4 sản phẩm, đúng thứ tự cố định: 0 Cloud Phone · 1 VPS GPU · 2 VPS ảo hoá · 3 Cloud thật. */
    public static int prodColor(int k) {
        switch (k) {
            case 1: return LIGHT ? Color.rgb(27, 127, 214) : Color.rgb(140, 196, 255);   // #1b7fd6 / #8cc4ff
            case 2: return LIGHT ? Color.rgb(15, 63, 179) : Color.rgb(43, 110, 240);     // #0f3fb3 / #2b6ef0
            case 3: return LIGHT ? Color.rgb(14, 159, 116) : Color.rgb(60, 224, 176);    // #0e9f74 / #3ce0b0
            default: return LIGHT ? Color.rgb(43, 110, 240) : Color.rgb(61, 134, 255);   // #2b6ef0 / #3d86ff
        }
    }

    /** 12/12a (#108 · 2.1) · Thẻ ví: chuyển màu 135° #2b6ef0 → #1b7fd6, chữ trắng — dùng y hệt ở cả Sáng lẫn Tối. */
    public static GradientDrawable wallet(int radius) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TL_BR, new int[]{Color.rgb(43, 110, 240), Color.rgb(27, 127, 214)});
        g.setCornerRadius(dp(rad(radius)));
        return g;
    }

    /** Màu c với độ trong a (0–255). */
    public static int alpha(int c, int a) { return Color.argb(a, Color.red(c), Color.green(c), Color.blue(c)); }

    // ---------------- Giao diện cũ (12/12a · SPEC VTX2 1.8) ----------------
    /** SharedPreferences "ui" › ui_classic = true → app chạy Y NGUYÊN bố cục cũ (thanh dưới cũ, trang máy cũ, bảng công cụ cũ).
     *  Mặc định (chưa chọn) = giao diện mới "Ví Thẻ Xếp". Đổi ở Tài khoản › Giao diện. */
    public static boolean classic(Context c) {
        try { return c.getSharedPreferences("ui", Context.MODE_PRIVATE).getBoolean("ui_classic", false); } catch (Exception e) { return false; }
    }
    public static void setClassic(Context c, boolean on) {
        c.getSharedPreferences("ui", Context.MODE_PRIVATE).edit().putBoolean("ui_classic", on).apply();
    }

    // ---------------- Chuyển động (12/12a · #110 · SPEC VTX2 1.5) ----------------
    /** Đường cong chung của web và app: cubic-bezier(.2,.8,.2,1) — nhanh lúc đầu, êm lúc dừng. */
    public static final android.view.animation.Interpolator EASE = new android.view.animation.PathInterpolator(.2f, .8f, .2f, 1f);
    /** Khách TẮT hoạt ảnh (Tuỳ chọn nhà phát triển / Trợ năng: ANIMATOR_DURATION_SCALE = 0) → app không chạy hoạt ảnh nào. */
    public static boolean motion(Context c) {
        try { return android.provider.Settings.Global.getFloat(c.getContentResolver(), android.provider.Settings.Global.ANIMATOR_DURATION_SCALE, 1f) > 0f; }
        catch (Exception e) { return true; }
    }
    /** Hiện dần (đổi tab: crossfade 150ms). Tắt hoạt ảnh → hiện ngay. */
    public static void fadeIn(View v, int ms) {
        if (v == null) return;
        v.animate().cancel();
        if (!motion(v.getContext())) { v.setAlpha(1f); return; }
        v.setAlpha(0f);
        v.animate().alpha(1f).setDuration(ms).setInterpolator(EASE).start();
    }
    /** Bung / gập mượt (thẻ bung): đổi chiều cao bằng LayoutTransition.CHANGING; tắt hoạt ảnh → đổi ngay. */
    public static void smooth(ViewGroup g) {
        if (g == null || !motion(g.getContext())) return;
        android.animation.LayoutTransition lt = new android.animation.LayoutTransition();
        lt.enableTransitionType(android.animation.LayoutTransition.CHANGING);
        lt.setDuration(200);
        lt.setInterpolator(android.animation.LayoutTransition.CHANGING, EASE);
        lt.setInterpolator(android.animation.LayoutTransition.CHANGE_APPEARING, EASE);
        lt.setInterpolator(android.animation.LayoutTransition.CHANGE_DISAPPEARING, EASE);
        g.setLayoutTransition(lt);
    }

    /** Lưu lựa chọn Sáng/Tối (lần đầu: theo cài đặt của máy). */
    public static void setLight(Context c, boolean light) {
        c.getSharedPreferences("ui", Context.MODE_PRIVATE).edit().putString("theme", light ? "light" : "dark").apply();
        apply(light);
    }

    // 16/11c · NGÔN NGỮ do khách chọn (màn đăng nhập / Tài khoản › Giao diện): "vi" | "en" · chưa chọn → theo ngôn ngữ của máy
    public static volatile String lang = null;
    public static void loadLang(Context c) { try { lang = c.getSharedPreferences("ui", Context.MODE_PRIVATE).getString("lang", null); } catch (Exception ignored) { } }
    public static void setLang(Context c, String l) { lang = l; c.getSharedPreferences("ui", Context.MODE_PRIVATE).edit().putString("lang", l).apply(); }
    public static boolean vi() { String l = lang; return l != null ? "vi".equals(l) : "vi".equals(Locale.getDefault().getLanguage()); }
    public static String L(String vi, String en) { return vi() ? vi : en; }
    /** Câu MÁY CHỦ (luôn tiếng Việt) theo ngôn ngữ khách chọn: English → bảng dịch Srv, không có → câu tiếng Anh chung. */
    public static String srv(String s) { return vi() ? s : Srv.en(s, false, null); }
    /** Như srv cho câu của VIỆC (tiến độ / kết quả): không có trong bảng → fbEn. */
    public static String srvJob(String s, String fbEn) { if (vi()) return s; String t = Srv.en(s, true, null); return t != null ? t : fbEn; }
    public static String srvJob(String s) { return srvJob(s, "Working on it…"); }

    private static float density = 3f;
    // 16/11 · CỠ GIAO DIỆN do khách tự chỉnh (Tài khoản › Giao diện): 80–130%, nhớ theo máy. Mọi kích thước (dp) + cỡ chữ (text / button /
    // input) của app đều đi qua lớp này nên chỉ cần nhân 1 hệ số ở đây — không đụng cài đặt hệ thống, không cần quyền gì. 100% = y như cũ.
    public static final int SCALE_MIN = 80, SCALE_MAX = 130, SCALE_STEP = 5;
    // 23/12p (#21) · khách CHƯA tự chỉnh → mặc định NHỎ 80 % (trước là 100 %): nhiều máy màn nhỏ / máy phóng to sẵn bị cắt chữ « Trang… · Máy c… ».
    // Khách đã tự kéo thanh (đã lưu "scale") thì giữ nguyên cỡ đã chọn.
    public static final int SCALE_DEF = 80;
    private static float scale = 1f;
    public static int scalePct(Context c) {
        int v = SCALE_DEF;
        try { v = c.getSharedPreferences("ui", Context.MODE_PRIVATE).getInt("scale", SCALE_DEF); } catch (Exception ignored) { }
        return Math.max(SCALE_MIN, Math.min(SCALE_MAX, v));
    }
    /** Lưu cỡ giao diện (%). Màn đang mở phải vẽ lại (recreate) mới thấy. */
    public static void setScale(Context c, int pct) {
        int v = Math.max(SCALE_MIN, Math.min(SCALE_MAX, Math.round(pct / (float) SCALE_STEP) * SCALE_STEP));
        c.getSharedPreferences("ui", Context.MODE_PRIVATE).edit().putInt("scale", v).apply();
    }
    /** Cỡ chữ (sp) đã nhân cỡ giao diện — cho những chỗ tự gọi setTextSize. */
    public static float sp(float v) { return v * scale; }
    /** 23/12p (#21) · máy khách PHÓNG TO chữ hệ thống (Cài đặt › Cỡ chữ lớn hơn 100 %) làm cả app to, chữ ở thanh dưới bị cắt (« Trang… · Máy c… »)
     *  → app KHÔNG phóng theo chữ hệ thống nữa: cỡ chữ của app chỉ theo thanh « Cỡ chữ & nút » (80–130 %). Gọi ĐẦU attachBaseContext của từng
     *  màn (trước super — khi đó chắc chắn màn chưa đọc tài nguyên). Chỉ ghi đè ĐÚNG 1 trường fontScale (Configuration rỗng) → xoay màn / đổi cỡ cửa sổ vẫn cập nhật như cũ.
     *  Chữ hệ thống nhỏ hơn 100 % thì giữ nguyên. */
    public static void fitFont(android.view.ContextThemeWrapper w, Context base) {
        try {
            if (base.getResources().getConfiguration().fontScale > 1.001f) {
                Configuration o = new Configuration();
                o.fontScale = 1f;
                w.applyOverrideConfiguration(o);
            }
        } catch (Exception ignored) { }
    }
    public static void init(Context c) {
        loadFonts(c);
        loadLang(c);
        scale = scalePct(c) / 100f;
        density = c.getResources().getDisplayMetrics().density * scale; Api.init(c);
        if (c instanceof Activity) Guard.gate((Activity) c);         // 🔒 app bị sửa → hộp chặn (Guard.java)
        String t = c.getSharedPreferences("ui", Context.MODE_PRIVATE).getString("theme", null);
        boolean light = t != null ? "light".equals(t)
                : (c.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK) != Configuration.UI_MODE_NIGHT_YES;
        apply(light);
    }
    public static int dp(float v) { return Math.round(v * density); }

    public static String vnd(double v) {
        return NumberFormat.getInstance(new Locale("vi", "VN")).format(Math.round(v)) + "đ";
    }

    // ---------------- Hình nền ----------------
    /** 16/11c · BO TRÒN mượt hơn: mọi góc ×1,3 (0 giữ vuông · ≥ 99 = viên thuốc). */
    public static int rad(int r) { return r <= 0 ? 0 : r >= 99 ? 999 : Math.round(r * 1.3f); }

    public static GradientDrawable round(int fill, int radius, int stroke) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(fill);
        g.setCornerRadius(dp(rad(radius)));
        if (stroke != 0) g.setStroke(dp(1), stroke);
        return g;
    }

    public static void ripple(View v, int fill, int radius, int stroke) {
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(Color.argb(60, 143, 208, 255)), round(fill, radius, stroke), null));
    }

    /** Nút xanh bóng (chuyển màu từ trên xuống, như web). */
    public static GradientDrawable gloss(int radius) {
        GradientDrawable g = new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{Color.rgb(61, 134, 255), Color.rgb(11, 95, 255)});
        g.setCornerRadius(dp(rad(radius)));
        return g;
    }

    public static void glossy(View v, int radius) {
        v.setBackground(new RippleDrawable(ColorStateList.valueOf(Color.argb(70, 255, 255, 255)), gloss(radius), null));
    }

    /** Thẻ: nền trắng/mực + viền neon xanh 1.5dp, bo 20dp. */
    public static GradientDrawable ringed(int fill, int radius) {
        GradientDrawable g = round(fill, radius, 0);
        g.setStroke(Math.max(2, dp(1.5f)), RING);
        return g;
    }

    /** Nền màn hình chính / đăng nhập: Sáng → « Trời xanh » (Sky), Tối → « Đêm xanh » (Night). */
    public static Drawable bubbles(Context c) {
        return LIGHT ? new Sky() : new Night();
    }

    /** Vẽ 1 đám mây (khung 120 × 60) dùng chung cho Sky (Sáng) và Night (Tối). */
    static void cloud(Canvas cv, Paint p, Path path, float x, float y, float k, int color) {
        path.reset(); path.moveTo(x + 20 * k, y + 52 * k);
        path.cubicTo(x + 6 * k, y + 52 * k, x + 2 * k, y + 36 * k, x + 16 * k, y + 32 * k);
        path.cubicTo(x + 14 * k, y + 16 * k, x + 38 * k, y + 10 * k, x + 46 * k, y + 24 * k);
        path.cubicTo(x + 54 * k, y + 8 * k, x + 84 * k, y + 10 * k, x + 84 * k, y + 30 * k);
        path.cubicTo(x + 102 * k, y + 26 * k, x + 112 * k, y + 46 * k, x + 96 * k, y + 52 * k);
        path.close(); p.setColor(color); cv.drawPath(path, p);
    }

    /** Vẽ 1 lớp sóng biển ở đáy màn, dùng chung cho Sky (Sáng) và Night (Tối). */
    static void wave(Canvas cv, Paint p, Path path, Rect b, float y, float amp, int n, int color) {
        float seg = b.width() / (float) n; path.reset(); path.moveTo(b.left, b.top + y);
        for (int i = 0; i < n; i++) {
            float x0 = b.left + seg * i, sg = (i % 2 == 0) ? -1f : 1f;
            path.cubicTo(x0 + seg / 3f, b.top + y + amp * sg, x0 + seg * 2f / 3f, b.top + y + amp * sg, x0 + seg, b.top + y);
        }
        path.lineTo(b.right, b.bottom); path.lineTo(b.left, b.bottom); path.close(); p.setColor(color); cv.drawPath(path, p);
    }

    /** 28/12 · #116 · Nền màn hình VẼ SẴN 1 LẦN vào ảnh (theo cỡ màn + kiểu Sáng / Tối, dùng chung mọi màn) → mỗi khung chỉ dán 1 ảnh.
     *  Trước: mỗi khung Skia dựng lại 6 Path lớn (mây + sóng; Path.reset() đổi số đời nên không dùng lại bộ đệm) trên RenderThread
     *  ~14 ms + GPU ~10 ms → đo trên S10: cuộn trang chủ 82 % khung trễ (27 ms/khung). Thiếu bộ nhớ làm ảnh → vẽ thẳng như cũ. */
    abstract static class CachedBg extends Drawable {
        private static Bitmap bmp; private static int bw, bh; private static Class<?> bk;
        abstract void paint(Canvas cv, Rect b);
        private static synchronized Bitmap cache(CachedBg d, int w, int h) {
            if (bmp != null && bw == w && bh == h && bk == d.getClass()) return bmp;
            try {
                Bitmap n = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
                d.paint(new Canvas(n), new Rect(0, 0, w, h));
                bmp = n; bw = w; bh = h; bk = d.getClass();          // ảnh cũ để GC dọn (không recycle: khung đang vẽ có thể còn giữ)
                return n;
            } catch (OutOfMemoryError | RuntimeException e) { return null; }
        }
        @Override public final void draw(Canvas cv) {
            Rect b = getBounds(); int w = b.width(), h = b.height(); if (w <= 0 || h <= 0) return;
            Bitmap m = cache(this, w, h);
            if (m != null) cv.drawBitmap(m, b.left, b.top, null); else paint(cv, b);
        }
        @Override public void setAlpha(int a) { }
        @Override public void setColorFilter(ColorFilter cf) { }
        @Override public int getOpacity() { return PixelFormat.OPAQUE; }
    }

    /** 03/12 · Nền "Trời xanh" của giao diện Sáng (đồng bộ web 3.27): trời chuyển màu, vài đám mây, 3 lớp sóng biển ở đáy màn.
     *  Vẽ bằng Path (không cần ảnh, nhẹ); đáy màn có thanh thẻ nổi nên sóng nằm ngay sau thanh đó. */
    static final class Sky extends CachedBg {
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        @Override void paint(Canvas cv, Rect b) {
            float w = b.width(), h = b.height(); if (w <= 0 || h <= 0) return;
            p.setColor(Color.WHITE);
            p.setShader(new LinearGradient(0, b.top, 0, b.bottom, new int[]{Color.rgb(191, 228, 255), Color.rgb(216, 238, 255), Color.rgb(230, 244, 255)},   // 12/12a: #BFE4FF → #D8EEFF → #E6F4FF (web)
                    new float[]{0f, .55f, 1f}, Shader.TileMode.CLAMP));
            cv.drawRect(b, p); p.setShader(null);
            float u = dp(1);
            Ui.cloud(cv, p, path, b.left + w * .60f, b.top + u * 30, u * 1.2f, Color.argb(235, 255, 255, 255));
            Ui.cloud(cv, p, path, b.left + w * .05f, b.top + u * 150, u * .8f, Color.argb(190, 255, 255, 255));
            Ui.cloud(cv, p, path, b.left + w * .74f, b.top + h * .40f, u * .9f, Color.argb(150, 255, 255, 255));
            Ui.wave(cv, p, path, b, h - u * 150, u * 9, 3, Color.argb(140, 143, 216, 223));
            Ui.wave(cv, p, path, b, h - u * 118, u * 8, 4, Color.rgb(159, 223, 230));
            Ui.wave(cv, p, path, b, h - u * 82, u * 7, 5, Color.rgb(105, 191, 204));
        }
        @Override public void setAlpha(int a) { }
        @Override public void setColorFilter(ColorFilter cf) { }
        @Override public int getOpacity() { return PixelFormat.OPAQUE; }
    }

    /** 23/12g (#15) · Nền "Đêm xanh" của giao diện Tối: trời đêm chuyển màu, 56 sao cố định, trăng có quầng, 3 đám mây mờ, 3 lớp sóng xanh đêm. */
    static final class Night extends CachedBg {
        private static final int[] STAR_COL = {Color.rgb(255, 255, 255), Color.rgb(223, 233, 255), Color.rgb(207, 224, 255)};   // #FFFFFF · #DFE9FF · #CFE0FF
        private final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Path path = new Path();
        @Override void paint(Canvas cv, Rect b) {
            float w = b.width(), h = b.height(); if (w <= 0 || h <= 0) return;
            p.setColor(Color.WHITE);
            p.setShader(new LinearGradient(0, b.top, 0, b.bottom,
                    new int[]{Color.rgb(6, 16, 42), Color.rgb(11, 28, 68), Color.rgb(10, 25, 60)},   // #06102A → #0B1C44 (0.55) → #0A193C
                    new float[]{0f, .55f, 1f}, Shader.TileMode.CLAMP));
            cv.drawRect(b, p); p.setShader(null);
            float u = dp(1);
            long s = 2027L;
            for (int i = 0; i < 56; i++) {
                s = (s * 1103515245L + 12345L) & 0x7FFFFFFFL;
                float x = b.left + (s % 10000L) / 10000f * w;
                s = (s * 1103515245L + 12345L) & 0x7FFFFFFFL;
                float y = b.top + (s % 10000L) / 10000f * h * 0.78f;
                s = (s * 1103515245L + 12345L) & 0x7FFFFFFFL;
                float r = (0.6f + (s % 100L) / 100f * 0.9f) * u;
                s = (s * 1103515245L + 12345L) & 0x7FFFFFFFL;
                int a = (int) (110 + (s % 146L));
                int col = STAR_COL[i % 3];
                if (i % 9 == 0) {
                    p.setColor(alpha(col, 40));
                    cv.drawCircle(x, y, r * 2.6f, p);
                }
                p.setColor(alpha(col, a));
                cv.drawCircle(x, y, r, p);
            }
            float mx = b.left + w * 0.66f, my = b.top + 46f * u;
            p.setColor(Color.WHITE);
            p.setShader(new RadialGradient(mx, my, 46f * u, Color.argb(77, 190, 210, 255), Color.argb(0, 190, 210, 255), Shader.TileMode.CLAMP));
            cv.drawCircle(mx, my, 46f * u, p); p.setShader(null);
            p.setColor(Color.rgb(233, 238, 255));                                         // #E9EEFF
            cv.drawCircle(mx, my, 13f * u, p);
            Ui.cloud(cv, p, path, b.left + w * .60f, b.top + u * 96, u * 1.2f, Color.argb(40, 185, 200, 238));    // #B9C8EE
            Ui.cloud(cv, p, path, b.left + w * .05f, b.top + u * 170, u * .8f, Color.argb(32, 185, 200, 238));
            Ui.cloud(cv, p, path, b.left + w * .74f, b.top + h * .40f, u * .9f, Color.argb(26, 185, 200, 238));
            Ui.wave(cv, p, path, b, h - u * 150, u * 9, 3, Color.argb(120, 27, 90, 122));
            Ui.wave(cv, p, path, b, h - u * 118, u * 8, 4, Color.rgb(19, 74, 102));                               // #134A66
            Ui.wave(cv, p, path, b, h - u * 82, u * 7, 5, Color.rgb(14, 58, 82));                                 // #0E3A52
        }
        @Override public void setAlpha(int a) { }
        @Override public void setColorFilter(ColorFilter cf) { }
        @Override public int getOpacity() { return PixelFormat.OPAQUE; }
    }

    /** Logo cá voi Cloud Blue (ảnh nét). */
    public static ImageView whale(Context c, int heightDp) {
        ImageView v = new ImageView(c);
        v.setImageBitmap(Brand.whale());
        v.setAdjustViewBounds(true);
        v.setScaleType(ImageView.ScaleType.FIT_CENTER);
        v.setMaxHeight(dp(heightDp));
        return v;
    }

    // ---------------- Phông chữ (12/12a · #107 · SPEC VTX2 1.4) ----------------
    // MỘT phông cho mọi chữ: Be Vietnam Pro (SIL OFL 1.1 — assets/fonts/OFL.txt), nhúng ĐỦ 5 nét 400/500/600/700/800.
    // Trước đây chữ đậm = phông "medium" của máy + BOLD → mỗi hãng máy tự làm đậm giả 1 kiểu, dấu tiếng Việt lệch / vỡ.
    // Chiều cao dòng: phông này cao 1,265 em (hhea) → hệ số 1,05 = 1,33 em ≥ 1,3 cho chữ nội dung; tiêu đề lớn 1,0 = 1,265 em ≥ 1,2.
    // Giữ includeFontPadding mặc định (bật) → chữ HOA có dấu (MÀN HÌNH, ÂM THANH…) không bị cắt dấu ở mép trên.
    public static final int W400 = 0, W500 = 1, W600 = 2, W700 = 3, W800 = 4;
    private static final String[] FONT_FILE = {"Regular", "Medium", "SemiBold", "Bold", "ExtraBold"};
    private static final Typeface[] FONTS = new Typeface[5];
    /** Nạp 5 nét 1 lần cho cả tiến trình (Ui.init gọi). Thiếu tệp / lỗi → phông hệ thống, không làm sập app. */
    static synchronized void loadFonts(Context c) {
        for (int i = 0; i < FONTS.length; i++) {
            if (FONTS[i] != null) continue;
            try { FONTS[i] = Typeface.createFromAsset(c.getApplicationContext().getAssets(), "fonts/BeVietnamPro-" + FONT_FILE[i] + ".ttf"); }
            catch (Exception ignored) { }
        }
    }
    /** Phông theo nét W400 … W800. */
    public static Typeface font(int w) {
        int k = Math.max(W400, Math.min(W800, w));
        Typeface t = FONTS[k];
        return t != null ? t : Typeface.create(Typeface.SANS_SERIF, k >= W600 ? Typeface.BOLD : Typeface.NORMAL);
    }
    /** Đặt nét cho 1 chữ đã tạo. */
    public static <T extends TextView> T face(T t, int w) { t.setTypeface(font(w)); return t; }

    /** Số thẳng cột (#107): bật "tnum" — máy / phông nào có bảng tnum thì dùng ngay. */
    public static <T extends TextView> T num(T t) { t.setFontFeatureSettings("tnum"); return t; }
    /** Be Vietnam Pro bản tĩnh KHÔNG có bảng tnum (chữ số rộng hẹp khác nhau) → số đổi liên tục (đếm ngược, ping, số dư) bọc thêm
     *  tnum(chuỗi): mỗi chữ số đứng giữa 1 ô rộng bằng chữ số rộng nhất → không còn "nhảy" chữ mỗi giây. Màu: dùng setTextColor. */
    public static CharSequence tnum(CharSequence s) {
        if (s == null) return "";
        android.text.SpannableString sp = null;
        int n = s.length(), i = 0;
        while (i < n) {
            char ch = s.charAt(i);
            if (ch < '0' || ch > '9') { i++; continue; }
            int j = i;
            while (j < n && s.charAt(j) >= '0' && s.charAt(j) <= '9') j++;
            if (sp == null) sp = new android.text.SpannableString(s);
            sp.setSpan(new Tnum(), i, j, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            i = j;
        }
        return sp != null ? sp : s;
    }
    static final class Tnum extends android.text.style.ReplacementSpan {
        private static float cell(Paint p) {
            float w = 0;
            for (char d = '0'; d <= '9'; d++) w = Math.max(w, p.measureText(String.valueOf(d)));
            return w;
        }
        @Override public int getSize(Paint p, CharSequence s, int a, int b, Paint.FontMetricsInt fm) {
            if (fm != null) {
                Paint.FontMetricsInt m = p.getFontMetricsInt();
                fm.ascent = m.ascent; fm.descent = m.descent; fm.top = m.top; fm.bottom = m.bottom; fm.leading = m.leading;
            }
            return (int) Math.ceil(cell(p) * (b - a));
        }
        @Override public void draw(Canvas cv, CharSequence s, int a, int b, float x, int top, int y, int bottom, Paint p) {
            float w = cell(p);
            for (int i = a; i < b; i++) {
                float cw = p.measureText(s, i, i + 1);
                cv.drawText(s, i, i + 1, x + (w - cw) / 2f, y, p);
                x += w;
            }
        }
    }

    // ---------------- Chữ ----------------
    public static TextView text(Context c, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, sp * scale);
        t.setTextColor(color);
        t.setTypeface(font(bold ? W700 : W400));
        t.setLineSpacing(0, 1.05f);
        return t;
    }

    public static TextView h1(Context c, String s) { TextView t = text(c, s, 24, FG, true); t.setTypeface(font(W800)); t.setLineSpacing(0, 1f); return t; }
    public static TextView h2(Context c, String s) { TextView t = text(c, s, 17, FG, true); t.setLineSpacing(0, 1f); return t; }
    public static TextView muted(Context c, String s) { return text(c, s, 13.5f, MUTED, false); }

    public static TextView pill(Context c, String s, int color) {
        TextView t = text(c, s, 12, color, true);
        num(t);
        t.setPadding(dp(10), dp(3), dp(10), dp(4));
        t.setBackground(round(Color.argb(30, Color.red(color), Color.green(color), Color.blue(color)), 99,
                Color.argb(110, Color.red(color), Color.green(color), Color.blue(color))));
        return t;
    }

    // ---------------- Nút ----------------
    public static final int PRIMARY = 0, GHOST = 1, DANGER = 2;

    public static Button button(Context c, String s, int kind) {
        Button b = new Button(c);
        b.setText(s);
        b.setAllCaps(false);
        b.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15 * scale);
        b.setTypeface(font(W700));
        b.setFontFeatureSettings("tnum");
        b.setStateListAnimator(null);
        b.setMinHeight(dp(46));
        b.setMinimumHeight(dp(46));
        b.setPadding(dp(16), 0, dp(16), 0);
        if (kind == PRIMARY) { b.setTextColor(Color.WHITE); glossy(b, 99); }                       // 16/11c: nút viên thuốc
        else if (kind == DANGER) { b.setTextColor(BAD); ripple(b, Color.argb(20, 255, 107, 129), 99, Color.argb(110, 255, 107, 129)); }
        else { b.setTextColor(FG); ripple(b, PANEL, 99, RING); }
        press(b);
        return b;
    }

    /** Nút nhỏ có biểu tượng chữ (emoji) + nhãn, dùng cho thanh công cụ. */
    public static LinearLayout tool(Context c, String icon, String label, View.OnClickListener on) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        l.setGravity(Gravity.CENTER);
        l.setPadding(dp(4), dp(8), dp(4), dp(8));
        TextView i = text(c, icon, 20, FG, false);
        i.setGravity(Gravity.CENTER);
        TextView t = text(c, label, 11.5f, MUTED, false);
        t.setTypeface(font(W500));
        t.setGravity(Gravity.CENTER);
        t.setMaxLines(2);
        l.addView(i);
        l.addView(t);
        l.setClickable(true);
        l.setFocusable(true);
        l.setContentDescription(label);
        ripple(l, Color.TRANSPARENT, 12, 0);
        l.setOnClickListener(on);
        press(l);
        return l;
    }

    // ---------------- Ô nhập ----------------
    /** 24/12 · #38: kiểu nhập là mật khẩu (phải che chữ)? VISIBLE_PASSWORD (ô tên đăng nhập) KHÔNG tính. */
    public static boolean isPassword(int type) {
        int cls = type & InputType.TYPE_MASK_CLASS, v = type & InputType.TYPE_MASK_VARIATION;
        return (cls == InputType.TYPE_CLASS_TEXT && (v == InputType.TYPE_TEXT_VARIATION_PASSWORD || v == InputType.TYPE_TEXT_VARIATION_WEB_PASSWORD))
            || (cls == InputType.TYPE_CLASS_NUMBER && v == InputType.TYPE_NUMBER_VARIATION_PASSWORD);
    }

    public static EditText input(Context c, String hint, int type) {
        EditText e = new EditText(c);
        e.setHint(hint);
        e.setHintTextColor(HINT);
        e.setTextColor(FG);
        e.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16 * scale);
        e.setTypeface(font(W400));
        e.setInputType(type);
        e.setSingleLine(type != (InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE));
        if (isPassword(type)) e.setTransformationMethod(PasswordTransformationMethod.getInstance());   // 24/12 · #38: setSingleLine vừa bỏ lớp che chữ
        e.setTypeface(font(W400));                                                                      // setInputType(mật khẩu) ép monospace → đặt lại phông app
        e.setPadding(dp(14), dp(12), dp(14), dp(12));
        e.setBackground(round(SUNK, 14, LINE2));
        e.setMinHeight(dp(48));
        return e;
    }

    /** 24/12 · #38: khung bọc ô mật khẩu kèm nút 👁 hiện / ẩn (vùng chạm 48dp). */
    public static FrameLayout passField(Context c, EditText e) {
        FrameLayout f = new FrameLayout(c);
        f.addView(e, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        e.setPadding(e.getPaddingLeft(), e.getPaddingTop(), dp(52), e.getPaddingBottom());
        TextView eye = new TextView(c);
        eye.setText("👁");
        eye.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18 * scale);
        eye.setGravity(Gravity.CENTER);
        eye.setAlpha(0.55f);
        eye.setContentDescription(L("Hiện mật khẩu", "Show password"));
        eye.setOnClickListener(v -> {
            if (e.getTransformationMethod() instanceof PasswordTransformationMethod) {
                e.setTransformationMethod(HideReturnsTransformationMethod.getInstance());
                eye.setAlpha(1f);
                eye.setContentDescription(L("Ẩn mật khẩu", "Hide password"));
            } else {
                e.setTransformationMethod(PasswordTransformationMethod.getInstance());
                eye.setAlpha(0.55f);
                eye.setContentDescription(L("Hiện mật khẩu", "Show password"));
            }
            e.setTypeface(font(W400));
            e.setSelection(e.length());
        });
        f.addView(eye, new FrameLayout.LayoutParams(dp(48), dp(48), Gravity.END | Gravity.CENTER_VERTICAL));
        return f;
    }

    // ---------------- Bố cục ----------------
    public static LinearLayout col(Context c, int gapDp) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.VERTICAL);
        if (gapDp > 0) {
            l.setShowDividers(LinearLayout.SHOW_DIVIDER_MIDDLE);
            GradientDrawable d = new GradientDrawable();
            d.setSize(1, dp(gapDp));
            d.setColor(Color.TRANSPARENT);
            l.setDividerDrawable(d);
        }
        return l;
    }

    public static LinearLayout row(Context c, int gapDp) {
        LinearLayout l = new LinearLayout(c);
        l.setOrientation(LinearLayout.HORIZONTAL);
        l.setGravity(Gravity.CENTER_VERTICAL);
        if (gapDp > 0) {
            l.setShowDividers(LinearLayout.SHOW_DIVIDER_MIDDLE);
            GradientDrawable d = new GradientDrawable();
            d.setSize(dp(gapDp), 1);
            d.setColor(Color.TRANSPARENT);
            l.setDividerDrawable(d);
        }
        return l;
    }

    public static LinearLayout card(Context c) {
        LinearLayout l = col(c, 10);
        l.setPadding(dp(16), dp(16), dp(16), dp(16));
        l.setBackground(ringed(PANEL, 20));
        return l;
    }

    public static LinearLayout.LayoutParams wrap() { return new LinearLayout.LayoutParams(-2, -2); }
    public static LinearLayout.LayoutParams fill() { return new LinearLayout.LayoutParams(-1, -2); }
    public static LinearLayout.LayoutParams weight(float w) { return new LinearLayout.LayoutParams(0, -2, w); }

    public static ScrollView scroll(Context c, View child) {
        ScrollView s = new ScrollView(c);
        s.setFillViewport(true);
        s.setClipToPadding(false);
        s.addView(child, new FrameLayout.LayoutParams(-1, -2));
        return s;
    }

    /** Chừa chỗ cho thanh trạng thái / điều hướng / bàn phím (Android 15+ vẽ tràn viền). */
    public static void insets(View v, boolean top, boolean bottom) {
        final int l = v.getPaddingLeft(), t = v.getPaddingTop(), r = v.getPaddingRight(), b = v.getPaddingBottom();
        v.setOnApplyWindowInsetsListener((view, in) -> {
            int it, ib, il, ir;
            if (Build.VERSION.SDK_INT >= 30) {
                android.graphics.Insets s = in.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                android.graphics.Insets k = in.getInsets(WindowInsets.Type.ime());
                it = s.top; ib = Math.max(s.bottom, k.bottom); il = s.left; ir = s.right;
            } else {
                it = in.getSystemWindowInsetTop(); ib = in.getSystemWindowInsetBottom();
                il = in.getSystemWindowInsetLeft(); ir = in.getSystemWindowInsetRight();
            }
            view.setPadding(l + il, t + (top ? it : 0), r + ir, b + (bottom ? ib : 0));
            return in;
        });
        v.requestApplyInsets();
    }

    public static void edgeToEdge(Activity a) {
        Window w = a.getWindow();
        if (Build.VERSION.SDK_INT >= 30) w.setDecorFitsSystemWindows(false);
        else w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        if (Build.VERSION.SDK_INT < 35) { w.setStatusBarColor(Color.TRANSPARENT); w.setNavigationBarColor(BG); }
        w.getDecorView().setBackgroundColor(BG);
        // chữ/biểu tượng thanh trạng thái: tối khi nền sáng, sáng khi nền tối
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController ic = w.getInsetsController();
            int m = WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS | WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS;
            if (ic != null) ic.setSystemBarsAppearance(LIGHT ? m : 0, m);
        } else if (Build.VERSION.SDK_INT >= 23) {
            View d = w.getDecorView(); int f = d.getSystemUiVisibility();
            int m = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | (Build.VERSION.SDK_INT >= 26 ? View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR : 0);
            d.setSystemUiVisibility(LIGHT ? (f | m) : (f & ~m));
        }
    }

    // ---------------- Thông báo nhanh / hộp thoại ----------------
    public static void toast(Context c, String s) { Toast.makeText(c, s, s.length() > 60 ? Toast.LENGTH_LONG : Toast.LENGTH_SHORT).show(); }

    /** 23/11e · Thông báo có NÚT nằm ngay trong màn (không chặn thao tác, tự ẩn sau ms): VD "🖼 Vừa khung" sau khi thu nhỏ game.
     *  Không gắn được vào màn (màn đang đóng…) → thông báo thường. */
    public static void snack(Activity a, String msg, String action, Runnable run, int ms) {
        try {
            final ViewGroup root = a == null || a.isFinishing() ? null : (ViewGroup) a.findViewById(android.R.id.content);
            if (root == null) { if (a != null) toast(a, msg); return; }
            final View old = root.findViewWithTag("cb_snack");
            if (old != null) root.removeView(old);
            final LinearLayout box = row(a, 10);
            box.setTag("cb_snack");
            box.setGravity(Gravity.CENTER_VERTICAL);
            box.setPadding(dp(14), dp(10), dp(10), dp(10));
            box.setBackground(ringed(PANEL, 18));
            box.setElevation(dp(10));
            box.addView(text(a, msg, 13.5f, FG, false), weight(1));
            Button b = button(a, action, PRIMARY);
            box.addView(b, wrap());
            FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.BOTTOM);
            lp.setMargins(dp(12), dp(12), dp(12), dp(76));
            root.addView(box, lp);
            final Runnable hide = () -> { try { root.removeView(box); } catch (Exception ignored) { } };
            b.setOnClickListener(v -> { hide.run(); run.run(); });
            box.postDelayed(hide, ms);
        } catch (Exception e) { try { toast(a, msg); } catch (Exception ignored) { } }
    }

    /** Hộp thoại kiểu "tấm trượt từ dưới lên" với nội dung tuỳ ý. */
    public static Dialog sheet(Activity a, String title, View content) {
        Dialog d = new Dialog(a);
        d.requestWindowFeature(Window.FEATURE_NO_TITLE);
        LinearLayout box = col(a, 14);
        box.setPadding(dp(20), dp(10), dp(20), dp(20));
        box.setBackground(ringed(PANEL, 24));
        View grip = new View(a);
        grip.setBackground(round(LINE2, 99, 0));
        LinearLayout.LayoutParams gp = new LinearLayout.LayoutParams(dp(40), dp(4));
        gp.gravity = Gravity.CENTER_HORIZONTAL;
        box.addView(grip, gp);
        if (title != null) box.addView(h2(a, title));
        box.addView(content, fill());
        ScrollView sv = scroll(a, box);
        d.setContentView(sv);
        Window w = d.getWindow();
        if (w != null) {
            w.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
            w.setLayout(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            w.setGravity(Gravity.BOTTOM);
            w.setDimAmount(0.6f);
            w.getAttributes().windowAnimations = android.R.style.Animation_InputMethod;
        }
        return d;
    }

    public interface Yes { void run(); }

    public static void confirm(Activity a, String title, String msg, String yes, Yes onYes) {
        LinearLayout c = col(a, 16);
        c.addView(muted(a, msg));
        LinearLayout r = row(a, 10);
        Button no = button(a, L("Huỷ", "Cancel"), GHOST);
        Button ok = button(a, yes, PRIMARY);
        r.addView(no, weight(1));
        r.addView(ok, weight(1));
        c.addView(r, fill());
        Dialog d = sheet(a, title, c);
        no.setOnClickListener(v -> d.dismiss());
        ok.setOnClickListener(v -> { d.dismiss(); onYes.run(); });
        d.show();
    }

    /** 13/12a · #131: đổi User-Agent phiên đăng nhập thành nhãn dễ hiểu (cùng quy tắc với web). */
    public static String uaLabel(String ua) {
        String s = ua == null ? "" : ua.trim();
        if (s.isEmpty()) return L("Thiết bị không rõ", "Unknown device");
        java.util.regex.Matcher m = java.util.regex.Pattern.compile("^BlueRobloxApp/([\\d.]+)").matcher(s);
        if (m.find()) {
            // 28/12 · #106: bản CH Play gắn dấu " CBPlay" trong UA → nhãn riêng
            if (java.util.regex.Pattern.compile("\\bCBPlay\\b").matcher(s).find())
                return "▶️ " + L("App CH Play ", "Play Store app ") + m.group(1);
            return "📱 " + L("App Android ", "Android app ") + m.group(1);
        }
        m = java.util.regex.Pattern.compile("^BlueRobloxPC/([\\d.]+)").matcher(s);
        if (m.find()) return "💻 " + L("App máy tính ", "PC app ") + m.group(1);
        String lo = s.toLowerCase(Locale.US);
        String os = lo.contains("iphone") ? "iPhone"
                : lo.contains("ipad") ? "iPad"
                : lo.contains("android") ? "Android"
                : lo.contains("windows") ? "Windows"
                : (lo.contains("mac os x") || lo.contains("macintosh")) ? "Mac"
                : lo.contains("cros") ? "Chromebook"
                : lo.contains("linux") ? "Linux" : "";
        String br = lo.contains("edg/") ? "Edge"
                : (lo.contains("opr/") || lo.contains("opera")) ? "Opera"
                : (lo.contains("crios") || lo.contains("chrome/")) ? "Chrome"
                : (lo.contains("fxios") || lo.contains("firefox/")) ? "Firefox"
                : lo.contains("safari/") ? "Safari" : L("Trình duyệt", "Browser");
        String ic = ("iPhone".equals(os) || "iPad".equals(os) || "Android".equals(os)) ? "📱" : "💻";
        return ic + " " + br + (os.isEmpty() ? "" : " · " + os);
    }

    // ---------------- Bố cục xếp chip tự xuống dòng ----------------
    public static class Wrap extends ViewGroup {
        private final int gap;
        public Wrap(Context c, int gapDp) { super(c); gap = dp(gapDp); }

        @Override protected void onMeasure(int ws, int hs) {
            int max = MeasureSpec.getSize(ws), x = 0, y = 0, lineH = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View ch = getChildAt(i);
                if (ch.getVisibility() == GONE) continue;
                measureChild(ch, MeasureSpec.makeMeasureSpec(max, MeasureSpec.AT_MOST), hs);
                int w = ch.getMeasuredWidth(), h = ch.getMeasuredHeight();
                if (x > 0 && x + w > max) { x = 0; y += lineH + gap; lineH = 0; }
                x += w + gap;
                lineH = Math.max(lineH, h);
            }
            setMeasuredDimension(max, y + lineH);
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int max = r - l, x = 0, y = 0, lineH = 0;
            for (int i = 0; i < getChildCount(); i++) {
                View ch = getChildAt(i);
                if (ch.getVisibility() == GONE) continue;
                int w = ch.getMeasuredWidth(), h = ch.getMeasuredHeight();
                if (x > 0 && x + w > max) { x = 0; y += lineH + gap; lineH = 0; }
                ch.layout(x, y, x + w, y + h);
                x += w + gap;
                lineH = Math.max(lineH, h);
            }
        }
    }

    // ---------------- Đầu trang tự xếp (16/11): tên thương hiệu KHÔNG BAO GIỜ bị che ----------------
    /** 3 phần: [trái: logo + tên] [giữa: các ô số dư / Blue] [phải: nút Sáng/Tối].
     *  Đủ chỗ → 1 hàng như cũ. Không đủ (màn hẹp, số dư dài, khách chỉnh giao diện to) → các ô ở giữa tự xuống hàng 2 (canh phải);
     *  phần trái luôn được đo trước với đủ bề rộng của nó — chữ "CloudBlue" không còn bị cắt thành "Clo…" như trước. */
    public static class Head extends ViewGroup {
        private final int gap, rowGap;
        private boolean two;
        public Head(Context c, int gapDp, int rowGapDp) { super(c); gap = dp(gapDp); rowGap = dp(rowGapDp); }
        /** Đang xếp 2 hàng? */
        public boolean twoRows() { return two; }
        private static boolean shown(View v) { return v != null && v.getVisibility() != GONE; }
        private View kid(int i) { return getChildCount() > i ? getChildAt(i) : null; }

        @Override protected void onMeasure(int ws, int hs) {
            int W = MeasureSpec.getSize(ws), in = Math.max(0, W - getPaddingLeft() - getPaddingRight()), free = MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED);
            View a = kid(0), m = kid(1), z = kid(2);
            int zw = 0, zh = 0, aw = 0, ah = 0, mw = 0, mh = 0;
            if (shown(z)) {
                LayoutParams lp = z.getLayoutParams();
                z.measure(lp != null && lp.width > 0 ? MeasureSpec.makeMeasureSpec(Math.min(lp.width, in), MeasureSpec.EXACTLY) : MeasureSpec.makeMeasureSpec(in, MeasureSpec.AT_MOST),
                        lp != null && lp.height > 0 ? MeasureSpec.makeMeasureSpec(lp.height, MeasureSpec.EXACTLY) : free);
                zw = z.getMeasuredWidth(); zh = z.getMeasuredHeight();
            }
            int zs = zw > 0 ? zw + gap : 0;
            if (shown(a)) {                                               // logo + tên: đo TRƯỚC, được hết chỗ còn lại của hàng 1
                a.measure(MeasureSpec.makeMeasureSpec(Math.max(0, in - zs), MeasureSpec.AT_MOST), free);
                aw = a.getMeasuredWidth(); ah = a.getMeasuredHeight();
            }
            two = false;
            if (shown(m)) {
                m.measure(free, free);                                    // bề rộng tự nhiên của các ô
                mw = m.getMeasuredWidth(); mh = m.getMeasuredHeight();
                if (mw > 0 && mw > in - zs - aw - (aw > 0 ? gap : 0)) {   // không đủ chỗ cùng hàng → xuống hàng 2
                    two = true;
                    m.measure(MeasureSpec.makeMeasureSpec(in, MeasureSpec.AT_MOST), free);
                    mh = m.getMeasuredHeight();
                }
            }
            int h1 = Math.max(ah, Math.max(zh, two ? 0 : mh));
            setMeasuredDimension(W, getPaddingTop() + h1 + (two ? rowGap + mh : 0) + getPaddingBottom());
        }

        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            int W = r - l, pl = getPaddingLeft(), pr = getPaddingRight(), pt = getPaddingTop();
            View a = kid(0), m = kid(1), z = kid(2);
            int ah = shown(a) ? a.getMeasuredHeight() : 0, zh = shown(z) ? z.getMeasuredHeight() : 0, mh = shown(m) ? m.getMeasuredHeight() : 0;
            int h1 = Math.max(ah, Math.max(zh, two ? 0 : mh)), right = W - pr;
            if (shown(z)) { int w = z.getMeasuredWidth(), y = pt + (h1 - zh) / 2; z.layout(right - w, y, right, y + zh); right -= w + gap; }
            if (shown(a)) { int y = pt + (h1 - ah) / 2; a.layout(pl, y, pl + a.getMeasuredWidth(), y + ah); }
            if (shown(m)) {
                int w = m.getMeasuredWidth();
                if (two) { int y = pt + h1 + rowGap; m.layout(W - pr - w, y, W - pr, y + mh); }
                else { int y = pt + (h1 - mh) / 2; m.layout(right - w, y, right, y + mh); }
            }
        }
    }

    /** Chip chọn 1 trong nhiều (VD: 2GB / 4GB / 8GB). */
    public static TextView chip(Context c, String s, boolean on) {
        TextView t = text(c, s, 14, on ? Color.WHITE : FG, on);
        t.setTypeface(font(W600));                                    // 12/12a: 1 nét cho cả 2 trạng thái → chọn / bỏ chọn không đổi bề rộng chip
        num(t);
        t.setGravity(Gravity.CENTER);
        t.setMinWidth(dp(64));
        t.setPadding(dp(14), dp(10), dp(14), dp(10));
        t.setClickable(true);
        t.setFocusable(true);
        setChip(t, on);
        press(t);
        return t;
    }

    public static void setChip(TextView t, boolean on) {
        t.setSelected(on);
        t.setTextColor(on ? Color.WHITE : FG);
        if (on) glossy(t, 99); else ripple(t, PANEL, 99, RING);                     // 16/11c: chip viên thuốc
    }

    /** 16/11c · bấm → hơi lún (96%) rồi bật lại: cảm giác mượt, không đổi bố cục, không chặn cú bấm. */
    @SuppressLint("ClickableViewAccessibility")
    public static void press(View v) {
        v.setOnTouchListener((x, e) -> {
            int a = e.getActionMasked();
            if (a == MotionEvent.ACTION_DOWN && x.isEnabled()) x.animate().scaleX(.96f).scaleY(.96f).setDuration(90).start();
            else if (a == MotionEvent.ACTION_UP || a == MotionEvent.ACTION_CANCEL) x.animate().scaleX(1f).scaleY(1f).setDuration(150).start();
            return false;
        });
    }

    /** 16/11c · CÔNG TẮC bật / tắt (thay dòng chữ "Đang hiện / Đang ẩn"): chữ bên trái, công tắc bên phải, bấm cả dòng cũng đổi. */
    public interface OnToggle { void set(boolean on); }
    public static LinearLayout toggle(Context c, String label, String sub, boolean on, OnToggle cb) {
        LinearLayout r = row(c, 10);
        r.setPadding(0, dp(6), 0, dp(6));
        LinearLayout t = col(c, 2);
        t.addView(text(c, label, 15, FG, false));
        if (sub != null && !sub.isEmpty()) t.addView(muted(c, sub));
        r.addView(t, weight(1));
        android.widget.Switch s = new android.widget.Switch(c);
        s.setChecked(on);
        s.setContentDescription(label);
        int[][] st = {{android.R.attr.state_checked}, {}};
        s.setThumbTintList(new ColorStateList(st, new int[]{BLUE, LIGHT ? Color.WHITE : Color.rgb(200, 214, 240)}));
        s.setTrackTintList(new ColorStateList(st, new int[]{Color.argb(140, Color.red(BLUE), Color.green(BLUE), Color.blue(BLUE)), LINE2}));
        s.setOnCheckedChangeListener((b, v) -> cb.set(v));
        r.addView(s, wrap());
        r.setOnClickListener(v -> s.toggle());
        return r;
    }
}

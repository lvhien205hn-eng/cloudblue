package vn.cloudblue.launcher;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.Menu;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.AdapterView;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.PopupMenu;
import android.widget.TextClock;
import android.widget.TextView;
import android.widget.Toast;

import java.text.Collator;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Pattern;

/**
 * CloudBlue Home — màn hình chính riêng của điện thoại đám mây CloudBlue.
 *  · Màn chính: đồng hồ, ô tìm, lưới app đã ghim, thanh dưới (dock) + nút mở tất cả ứng dụng (hoặc vuốt lên).
 *  · Tất cả ứng dụng: lưới A–Z có ô tìm (không dấu cũng ra).
 *  · Giữ lâu 1 app: ghim / bỏ ghim, đưa xuống thanh dưới, đổi chỗ, thông tin, gỡ cài đặt.
 *  · App mới cài tự ra màn chính. App mang nhãn của giả lập (cửa hàng / màn hình chính của giả lập…) không hiện.
 * Không dùng thư viện ngoài, không cần quyền mạng, không gửi gì đi đâu.
 */
public class Home extends Activity {
    static final String PREF = "cb_home";
    static final String[] HIDE_PREFIX = {"vn.cloudblue.launcher", "vn.cloudblue.wp", "com.mumu.", "com.netease.mumu", "com.netease.nemu", "com.nemu.", "app.lawnchair", "com.microvirt.",
            "com.ldmnq.", "com.android.ld.", "com.changzhi.ld", "com.vphone.", "com.bignox.", "com.bluestacks.", "com.android.launcher3", "com.android.launcher"};
    static final Pattern BRAND = Pattern.compile("(?i)(mumu|ld ?player|ld ?store|memu|\\bnox\\b|bluestacks)");
    static final String[] DEF_DOCK = {"com.android.chrome", "com.android.browser", "org.chromium.chrome", "com.android.vending", "com.android.documentsui",
            "com.google.android.documentsui", "com.android.settings"};
    static final String[] DEF_PINS = {"com.roblox.client", "com.roblox.client.vnggames", "com.android.vending", "com.android.chrome", "com.android.browser",
            "com.android.documentsui", "com.google.android.documentsui", "com.android.gallery3d", "com.google.android.apps.photos", "com.android.camera2", "com.android.settings"};
    static final int NAVY = 0xFF0B1026, BLUE = 0xFF2B6BFF, CYAN = 0xFF28C7FA, VIOLET = 0xFF7B61FF;

    static final class App {
        String pkg, cls, label, key, fold; boolean system; Bitmap icon;
        ComponentName cn() { return new ComponentName(pkg, cls); }
    }

    SharedPreferences sp;
    float dp;
    boolean vi;
    final ArrayList<App> all = new ArrayList<>(), pins = new ArrayList<>(), dock = new ArrayList<>();
    final Handler ui = new Handler(Looper.getMainLooper());
    Root root; Bg bg; LinearLayout homeBox, dockRow; View drawer; GridView homeGrid, drawerGrid; GridAdapter homeAd, drawerAd; EditText search;
    TextView banner, drawerCount, emptyHint, brandPill;
    Bitmap wallFit; int wallW, wallH; boolean wallMissing;
    int iconPx, loadSeq;
    long lastLoad;
    boolean drawerOpen, loadedOnce;

    // ------------------------------------------------------------------ vòng đời
    static final float[] SCALES = {0.86f, 1f, 1.16f, 1.34f};      // cỡ hiển thị: Nhỏ · Vừa · To · Rất to
    static boolean reopenSettings;

    // 04/12e · MÁY ĐANG KHỞI ĐỘNG (người dùng 0 CHƯA mở khoá). Đo 04/12 trên MuMu Android 15: CloudBlue Home là màn hình chính mà KHÔNG được chạy
    // trước khi mở khoá → Android vẫn chọn nó lúc khởi động, rồi từ chối mở ("Package vn.cloudblue.launcher is not encryption aware!") → không có
    // màn chính nào → Android không bao giờ khởi động xong (sys.boot_completed rỗng, màn đen chỉ còn thanh trạng thái, khởi động lại vẫn vậy).
    // Giờ màn chính chạy được trước khi mở khoá (directBootAware trong AndroidManifest): lúc đó CHỈ hiện màn chờ (không đọc / ghi cài đặt —
    // vùng nhớ đó chưa mở; không liệt kê app — danh sách lúc này thiếu app, ghi lại sẽ mất app đã ghim) → Android khởi động xong, mở khoá →
    // màn chính tự dựng lại đầy đủ.
    static boolean unlocked(Context c) {
        try { return ((android.os.UserManager) c.getSystemService(Context.USER_SERVICE)).isUserUnlocked(); } catch (Throwable e) { return true; }
    }
    boolean locked;
    final BroadcastReceiver unlockRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { afterUnlock(); } };
    final Runnable unlockPoll = new Runnable() { @Override public void run() {
        if (!locked || isFinishing()) return;
        if (unlocked(Home.this)) afterUnlock(); else ui.postDelayed(this, 1500);     // lưới an toàn: lỡ hụt tin "đã mở khoá"
    } };
    void lockedScreen() {
        locked = true;
        try { android.util.Log.i("CBHome", "locked"); } catch (Throwable e) { }
        try {
            Window w = getWindow();
            w.setStatusBarColor(Color.TRANSPARENT); w.setNavigationBarColor(Color.TRANSPARENT);
            TextView t = new TextView(this);
            t.setText("CloudBlue\n\nĐang khởi động…");
            t.setTextColor(Color.WHITE); t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18); t.setGravity(Gravity.CENTER);
            t.setBackgroundColor(Color.rgb(4, 10, 26));
            setContentView(t);
        } catch (Throwable e) { }
        try {
            IntentFilter f = new IntentFilter(Intent.ACTION_USER_UNLOCKED);
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(unlockRx, f, 2 /* RECEIVER_EXPORTED: tin của hệ thống */); else registerReceiver(unlockRx, f);
        } catch (Throwable e) { }
        ui.postDelayed(unlockPoll, 1500);
    }
    void afterUnlock() {
        if (!locked) return;
        locked = false;
        try { android.util.Log.i("CBHome", "unlocked"); } catch (Throwable e) { }
        ui.removeCallbacks(unlockPoll);
        try { unregisterReceiver(unlockRx); } catch (Throwable e) { }
        ui.post(new Runnable() { @Override public void run() { try { if (!isFinishing() && !isDestroyed()) recreate(); } catch (Throwable e) { } } });
    }

    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        if (!unlocked(base)) return;                               // 04/12e: chưa mở khoá → không đọc cài đặt (cỡ hiển thị mặc định của máy)
        try {
            int k = base.getSharedPreferences(PREF, MODE_PRIVATE).getInt("scale", 1);
            if (k != 1 && k >= 0 && k < SCALES.length) {
                Configuration c = new Configuration();
                c.densityDpi = Math.max(80, Math.round(base.getResources().getConfiguration().densityDpi * SCALES[k]));
                applyOverrideConfiguration(c);
            }
        } catch (Throwable e) { /* không đổi được thì giữ cỡ của máy */ }
    }

    /** Công cụ của CloudBlue chỉnh hộ khách: am start -n vn.cloudblue.launcher/.Home --ei cb_scale 0..3 [--ei cb_bg 0..2]. Chỉ là cỡ + nền — không có gì nhạy cảm. */
    void extras(Intent i) {
        try {
            boolean ch = applyCfg(sp, i);
            // 04/12c: dùng 1 lần rồi bỏ — Android giữ intent mở màn → mỗi lần dựng lại màn (recreate / đổi cỡ / đổi tiếng) lại cộng "To hơn" thêm 1
            for (String k : CFG_KEYS) { if (i != null) i.removeExtra(k); Intent g = getIntent(); if (g != null) g.removeExtra(k); }
            // dựng lại SAU khi màn mở xong: Android 12 bỏ qua recreate() gọi ngay trong onCreate (màn mở lạnh giữ cỡ cũ — đo 04/12 trên API 31)
            if (ch) ui.post(new Runnable() { @Override public void run() { try { if (!isFinishing() && !isDestroyed()) recreate(); } catch (Throwable e) { } } });
        } catch (Throwable e) { }
    }
    static final String[] CFG_KEYS = {"cb_lang", "cb_scale", "cb_scale_step", "cb_bg"};

    /** Ghi cài đặt gửi từ ngoài (chỉ cỡ / nền / ngôn ngữ, giá trị ngoài khoảng bị bỏ). true = có đổi → màn chính cần dựng lại.
     *  cb_lang vi|en · cb_scale 0..3 · cb_scale_step ±1 · cb_bg 0..2 */
    static boolean applyCfg(SharedPreferences sp, Intent i) {
        if (i == null || sp == null) return false;
        boolean ch = false; SharedPreferences.Editor e = sp.edit();
        String lang = i.getStringExtra("cb_lang");
        if (("vi".equals(lang) || "en".equals(lang)) && !lang.equals(sp.getString("lang", ""))) { e.putString("lang", lang); ch = true; }
        int cur = Math.max(0, Math.min(SCALES.length - 1, sp.getInt("scale", 1))), k = i.getIntExtra("cb_scale", -1), st = i.getIntExtra("cb_scale_step", 0);
        if (st == 1 || st == -1) k = Math.max(0, Math.min(SCALES.length - 1, cur + st));
        if (k >= 0 && k < SCALES.length && k != cur) { e.putInt("scale", k); ch = true; }
        int g = i.getIntExtra("cb_bg", -1), bg = sp.contains("bg") ? sp.getInt("bg", 1) : 1;
        if (g >= 0 && g <= 2 && g != bg) { e.putInt("bg", g); ch = true; }
        if (ch) e.commit();
        return ch;
    }

    /** Máy chủ CloudBlue gửi cài đặt mà KHÔNG kéo màn chính lên trước (khách đang mở app không bị gián đoạn):
     *  am broadcast -a vn.cloudblue.launcher.CFG -n 'vn.cloudblue.launcher/.Home$Cfg' --es cb_lang vi */
    public static class Cfg extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            try {
                if (!applyCfg(c.getSharedPreferences(PREF, MODE_PRIVATE), i)) return;
                final Home h = self;
                if (h != null) h.ui.post(new Runnable() { @Override public void run() { try { h.recreate(); } catch (Throwable e) { } } });
            } catch (Throwable e) { }
        }
    }
    static Home self;
    int sysDpi;

    /** Ngôn ngữ: MẶC ĐỊNH TIẾNG VIỆT; trang web CloudBlue báo "en" khi khách dùng web tiếng Anh (khách nước ngoài); khách tự đổi được trong Tuỳ chỉnh. */
    static boolean isVi(SharedPreferences sp) { return !"en".equals(sp.getString("lang", "")); }
    void paintDate() {
        if (dateTv == null) return;
        try { dateTv.setText(new java.text.SimpleDateFormat("EEEE, d MMMM", vi ? new Locale("vi", "VN") : Locale.ENGLISH).format(new java.util.Date())); } catch (Throwable e) { }
    }
    TextView dateTv;
    final BroadcastReceiver tickRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { paintDate(); } };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!unlocked(this)) { lockedScreen(); return; }           // 04/12e: máy đang khởi động → màn chờ, mở khoá xong tự dựng lại
        sp = getSharedPreferences(PREF, MODE_PRIVATE);
        dp = getResources().getDisplayMetrics().density;
        vi = isVi(sp); self = this; sysDpi = android.content.res.Resources.getSystem().getDisplayMetrics().densityDpi;
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        w.setStatusBarColor(Color.TRANSPARENT); w.setNavigationBarColor(Color.TRANSPARENT);
        w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        build();
        IntentFilter f = new IntentFilter();
        f.addAction(Intent.ACTION_PACKAGE_ADDED); f.addAction(Intent.ACTION_PACKAGE_REMOVED); f.addAction(Intent.ACTION_PACKAGE_CHANGED); f.addAction(Intent.ACTION_PACKAGE_REPLACED);
        f.addDataScheme("package");
        try {
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(pkgRx, f, 2 /* RECEIVER_EXPORTED: tin của hệ thống */); else registerReceiver(pkgRx, f);
        } catch (Exception e) { /* không đăng ký được thì onResume vẫn tải lại */ }
        try { IntentFilter tf = new IntentFilter(Intent.ACTION_TIME_TICK); tf.addAction(Intent.ACTION_DATE_CHANGED); tf.addAction(Intent.ACTION_TIMEZONE_CHANGED); registerReceiver(tickRx, tf); } catch (Exception e) { }
        loadApps();
        if (b == null) extras(getIntent());      // 04/12c: màn dựng lại (b != null — recreate / hệ thống mở lại sau khi tắt app vì thiếu RAM) → KHÔNG áp lại lệnh cũ
        if (reopenSettings) { reopenSettings = false; ui.post(new Runnable() { @Override public void run() { try { settings(); } catch (Throwable e) { } } }); }
    }

    @Override protected void onDestroy() {
        ui.removeCallbacks(unlockPoll);
        if (locked) { try { unregisterReceiver(unlockRx); } catch (Throwable e) { } }
        try { unregisterReceiver(pkgRx); } catch (Exception e) { }
        try { unregisterReceiver(tickRx); } catch (Exception e) { }
        if (self == this) self = null;
        super.onDestroy();
    }

    @Override protected void onResume() {
        super.onResume();
        if (locked) { if (unlocked(this)) afterUnlock(); return; }
        if (loadedOnce && android.os.SystemClock.elapsedRealtime() - lastLoad > 45000) loadApps();     // lưới an toàn: lỡ hụt tin "app vừa cài / gỡ"
        showBanner(); paintDate();
    }

    @Override protected void onNewIntent(Intent i) {              // bấm nút Home lúc đang ở màn chính
        super.onNewIntent(i);
        if (locked) return;
        extras(i);
        if (drawerOpen) closeDrawer(); else if (homeGrid != null) homeGrid.smoothScrollToPosition(0);
    }

    @Override public void onBackPressed() { if (drawerOpen) closeDrawer(); }      // màn hình chính không thoát

    @Override public boolean onKeyDown(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_MENU && !locked) { mainMenu(root); return true; }
        return super.onKeyDown(code, e);
    }

    @Override public void onTrimMemory(int level) {                // máy thiếu RAM lúc màn chính không hiện → trả ảnh nền, lần hiện sau dựng lại
        super.onTrimMemory(level);
        if (level >= TRIM_MEMORY_BACKGROUND && wallFit != null) { wallFit.recycle(); wallFit = null; wallW = wallH = 0; if (bg != null) bg.invalidate(); }
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        if (locked) return;
        int sys = android.content.res.Resources.getSystem().getDisplayMetrics().densityDpi;
        if (sysDpi != 0 && sys != sysDpi) { sysDpi = sys; recreate(); return; }      // khách đổi DPI của máy (nút Hiển thị to / nhỏ) → dựng lại theo cỡ mới
        dp = getResources().getDisplayMetrics().density;
        applyGrid();
    }

    final BroadcastReceiver pkgRx = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) { ui.removeCallbacks(reload); ui.postDelayed(reload, 600); }
    };
    final Runnable reload = new Runnable() { @Override public void run() { loadApps(); } };

    // ------------------------------------------------------------------ tiện ích nhỏ
    int px(float v) { return Math.round(v * dp); }
    String t(String a, String b) { return vi ? a : b; }
    boolean on(String k, boolean d) { return sp.getBoolean(k, d); }
    /** nền: 1 = hình nền của máy (MẶC ĐỊNH — máy chủ đặt sẵn ảnh CloudBlue, khách tự đổi thì giữ ảnh của khách) · 0 = ảnh CloudBlue nằm sẵn trong app · 2 = nền màu CloudBlue */
    int bgMode() { return sp.contains("bg") ? sp.getInt("bg", 1) : 1; }
    boolean hasWall() { return !wallMissing && getResources().getIdentifier("cb_wall", "drawable", getPackageName()) != 0; }
    /** Ảnh CloudBlue đã cắt + co vừa khít màn w×h (giữ sẵn, đổi cỡ màn mới làm lại). Không có ảnh / hết bộ nhớ → null (vẽ nền màu). */
    Bitmap wallFor(int w, int h) {
        if (wallFit != null && wallW == w && wallH == h) return wallFit;
        if (wallMissing || w <= 0 || h <= 0) return null;
        try {
            int id = getResources().getIdentifier("cb_wall", "drawable", getPackageName());
            Bitmap src = id == 0 ? null : android.graphics.BitmapFactory.decodeResource(getResources(), id);
            if (src == null) { wallMissing = true; return null; }
            float sc = Math.max(w / (float) src.getWidth(), h / (float) src.getHeight());
            int cw = Math.max(1, Math.min(src.getWidth(), Math.round(w / sc))), ch = Math.max(1, Math.min(src.getHeight(), Math.round(h / sc)));
            Bitmap out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(out);
            int sx = (src.getWidth() - cw) / 2, sy = (src.getHeight() - ch) / 2;
            c.drawBitmap(src, new android.graphics.Rect(sx, sy, sx + cw, sy + ch), new android.graphics.Rect(0, 0, w, h), new Paint(Paint.FILTER_BITMAP_FLAG | Paint.DITHER_FLAG));
            src.recycle();
            if (wallFit != null && wallFit != out) wallFit.recycle();
            wallFit = out; wallW = w; wallH = h;
            return out;
        } catch (Throwable e) { wallMissing = true; return null; }
    }
    /** Chỉ kiểu "hình nền của máy" mới cần hệ thống vẽ lớp hình nền phía sau; 2 kiểu còn lại cửa sổ che kín → bớt 1 lớp phải ghép mỗi khung hình. */
    void applyWindowBg() {
        try {
            Window w = getWindow();
            if (bgMode() == 1) { w.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER); w.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)); }
            else { w.clearFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER); w.setBackgroundDrawable(new android.graphics.drawable.ColorDrawable(NAVY)); }
        } catch (Throwable e) { }
    }
    int iconDp() { int s = sp.getInt("icon", 1); return s == 0 ? 44 : s == 2 ? 62 : 52; }
    static String fold(String s) {
        String n = Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "");
        return n.replace('đ', 'd').replace('Đ', 'D').toLowerCase(Locale.ROOT);
    }
    static GradientDrawable pill(int color, float radius) { GradientDrawable g = new GradientDrawable(); g.setColor(color); g.setCornerRadius(radius); return g; }
    void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    static boolean hidden(String pkg, String label, boolean system) {
        String p = pkg == null ? "" : pkg.toLowerCase(Locale.US);
        for (String x : HIDE_PREFIX) if (p.startsWith(x)) return true;
        return system && label != null && BRAND.matcher(label).find();
    }

    // ------------------------------------------------------------------ dựng giao diện (toàn bộ bằng mã, không file layout)
    void build() {
        root = new Root(this);
        bg = new Bg(this);
        root.addView(bg, new FrameLayout.LayoutParams(-1, -1));

        homeBox = new LinearLayout(this); homeBox.setOrientation(LinearLayout.VERTICAL);
        root.addView(homeBox, new FrameLayout.LayoutParams(-1, -1));

        // hàng trên: nhãn CloudBlue + nút ⋮
        LinearLayout top = new LinearLayout(this); top.setGravity(Gravity.CENTER_VERTICAL); top.setPadding(px(20), px(10), px(8), 0);
        TextView brand = new TextView(this); brand.setText("CloudBlue"); brand.setTextColor(Color.WHITE); brand.setTextSize(13); brand.setTypeface(Typeface.DEFAULT_BOLD);
        brand.setLetterSpacing(0.04f); brand.setPadding(px(12), px(5), px(12), px(5)); brand.setBackground(pill(0x332B6BFF, px(14)));
        top.addView(brand); brandPill = brand;
        View gap = new View(this); top.addView(gap, new LinearLayout.LayoutParams(0, 1, 1));
        Dots more = new Dots(this); more.setContentDescription(t("Tuỳ chọn", "Options"));
        more.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { mainMenu(v); } });
        top.addView(more, new LinearLayout.LayoutParams(px(44), px(44)));
        homeBox.addView(top);

        // đồng hồ + ngày
        TextClock clock = new TextClock(this); clock.setFormat24Hour("HH:mm"); clock.setFormat12Hour("h:mm");
        clock.setTextColor(Color.WHITE); clock.setTextSize(TypedValue.COMPLEX_UNIT_SP, 54); clock.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        clock.setShadowLayer(px(6), 0, px(2), 0x66000000); clock.setPadding(px(22), 0, px(22), 0); clock.setIncludeFontPadding(false);
        homeBox.addView(clock);
        TextView date = dateTv = new TextView(this); paintDate();          // thứ / ngày theo ngôn ngữ của GIAO DIỆN (máy để tiếng Anh vẫn hiện "Thứ Năm, 3 tháng 12")
        date.setTextColor(0xE6FFFFFF); date.setTextSize(15); date.setShadowLayer(px(4), 0, px(1), 0x66000000); date.setPadding(px(24), px(2), px(22), px(12));
        homeBox.addView(date);

        // ô tìm
        LinearLayout pillRow = new LinearLayout(this); pillRow.setGravity(Gravity.CENTER_VERTICAL); pillRow.setPadding(px(16), px(11), px(16), px(11));
        pillRow.setBackground(pill(0x26FFFFFF, px(24)));
        Glass gl = new Glass(this); pillRow.addView(gl, new LinearLayout.LayoutParams(px(20), px(20)));
        TextView hint = new TextView(this); hint.setText(t("Tìm ứng dụng", "Search apps")); hint.setTextColor(0xCCFFFFFF); hint.setTextSize(15); hint.setPadding(px(10), 0, 0, 0);
        pillRow.addView(hint);
        pillRow.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openDrawer(true); } });
        LinearLayout.LayoutParams plp = new LinearLayout.LayoutParams(-1, -2); plp.setMargins(px(18), 0, px(18), px(8));
        homeBox.addView(pillRow, plp);

        banner = new TextView(this); banner.setTextColor(Color.WHITE); banner.setTextSize(13); banner.setPadding(px(14), px(9), px(14), px(9));
        banner.setBackground(pill(0xCC2B6BFF, px(12))); banner.setVisibility(View.GONE);
        banner.setText(t("Đặt CloudBlue làm màn hình chính mặc định ›", "Set CloudBlue as the default home ›"));
        banner.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openHomeSettings(); } });
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(-1, -2); blp.setMargins(px(18), 0, px(18), px(6));
        homeBox.addView(banner, blp);

        // lưới app đã ghim
        FrameLayout mid = new FrameLayout(this);
        homeGrid = grid(); homeAd = new GridAdapter(pins, 0); homeGrid.setAdapter(homeAd);
        mid.addView(homeGrid, new FrameLayout.LayoutParams(-1, -1));
        emptyHint = new TextView(this); emptyHint.setTextColor(0xCCFFFFFF); emptyHint.setTextSize(14); emptyHint.setGravity(Gravity.CENTER); emptyHint.setPadding(px(30), 0, px(30), 0);
        emptyHint.setText(t("Vuốt lên để xem tất cả ứng dụng.\nGiữ lâu 1 ứng dụng để ghim ra đây.", "Swipe up for all apps.\nLong-press an app to pin it here."));
        emptyHint.setVisibility(View.GONE);
        mid.addView(emptyHint, new FrameLayout.LayoutParams(-1, -1));
        homeBox.addView(mid, new LinearLayout.LayoutParams(-1, 0, 1));

        // thanh dưới
        dockRow = new LinearLayout(this); dockRow.setGravity(Gravity.CENTER); dockRow.setPadding(px(6), px(8), px(6), px(8));
        dockRow.setBackground(pill(0x24FFFFFF, px(26)));
        LinearLayout.LayoutParams dlp = new LinearLayout.LayoutParams(-1, -2); dlp.setMargins(px(14), px(4), px(14), px(10));
        homeBox.addView(dockRow, dlp);

        // tấm "tất cả ứng dụng"
        LinearLayout dr = new LinearLayout(this); dr.setOrientation(LinearLayout.VERTICAL); dr.setBackgroundColor(0xF20B1026); dr.setClickable(true);
        View grab = new View(this); grab.setBackground(pill(0x66FFFFFF, px(3)));
        LinearLayout.LayoutParams glp = new LinearLayout.LayoutParams(px(42), px(5)); glp.gravity = Gravity.CENTER_HORIZONTAL; glp.setMargins(0, px(8), 0, px(8));
        dr.addView(grab, glp);
        search = new EditText(this); search.setSingleLine(true); search.setHint(t("Tìm ứng dụng", "Search apps")); search.setHintTextColor(0x99FFFFFF); search.setTextColor(Color.WHITE);
        search.setTextSize(16); search.setPadding(px(18), px(11), px(18), px(11)); search.setBackground(pill(0x26FFFFFF, px(24)));
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b2, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b2, int c) { }
            @Override public void afterTextChanged(Editable e) { drawerAd.filter(e.toString()); countLabel(); }
        });
        search.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override public boolean onEditorAction(TextView v, int id, KeyEvent ev) {
                if (drawerAd.getCount() == 1) { launch((App) drawerAd.getItem(0)); return true; }       // chỉ còn 1 kết quả → Enter là mở
                hideKeys(); return true;
            }
        });
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(-1, -2); slp.setMargins(px(18), 0, px(18), px(4));
        dr.addView(search, slp);
        drawerCount = new TextView(this); drawerCount.setTextColor(0x99FFFFFF); drawerCount.setTextSize(12); drawerCount.setPadding(px(24), px(4), px(24), px(4));
        dr.addView(drawerCount);
        drawerGrid = grid(); drawerAd = new GridAdapter(all, 1); drawerGrid.setAdapter(drawerAd);
        dr.addView(drawerGrid, new LinearLayout.LayoutParams(-1, 0, 1));
        dr.setVisibility(View.GONE);
        drawer = dr;
        root.addView(dr, new FrameLayout.LayoutParams(-1, -1));

        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets in) {
                int l = in.getSystemWindowInsetLeft(), tp = in.getSystemWindowInsetTop(), r = in.getSystemWindowInsetRight(), bt = in.getSystemWindowInsetBottom();
                homeBox.setPadding(l, tp, r, bt); drawer.setPadding(l, tp, r, bt);
                return in;
            }
        });
        setContentView(root);
        applyGrid();
    }

    GridView grid() {
        GridView g = new GridView(this);
        g.setSelector(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT)); g.setVerticalScrollBarEnabled(false); g.setOverScrollMode(View.OVER_SCROLL_NEVER);
        g.setStretchMode(GridView.STRETCH_COLUMN_WIDTH); g.setVerticalSpacing(px(10)); g.setPadding(px(10), px(8), px(10), px(8)); g.setClipToPadding(false);
        g.setOnItemClickListener(new AdapterView.OnItemClickListener() {
            @Override public void onItemClick(AdapterView<?> p, View v, int pos, long id) { launch((App) p.getItemAtPosition(pos)); }
        });
        g.setOnItemLongClickListener(new AdapterView.OnItemLongClickListener() {
            @Override public boolean onItemLongClick(AdapterView<?> p, View v, int pos, long id) { appMenu((App) p.getItemAtPosition(pos), v, p == homeGrid ? 0 : 1); return true; }
        });
        return g;
    }

    int columns() {
        int want = sp.getInt("cols", 0);
        if (want >= 3 && want <= 8) return want;
        float wdp = getResources().getDisplayMetrics().widthPixels / dp;
        return Math.max(4, Math.min(8, (int) (wdp / (iconDp() + 38))));
    }

    void applyGrid() {
        iconPx = px(iconDp());
        int c = columns();
        if (homeGrid != null) { homeGrid.setNumColumns(c); drawerGrid.setNumColumns(c); homeAd.notifyDataSetChanged(); drawerAd.notifyDataSetChanged(); }
        if (bg != null) bg.invalidate();
        if (brandPill != null) brandPill.setVisibility(bgMode() == 0 && hasWall() ? View.INVISIBLE : View.VISIBLE);     // ảnh nền đã có chữ CloudBlue
        applyWindowBg();
        fillDock();
    }

    // ------------------------------------------------------------------ danh sách ứng dụng
    void loadApps() {
        final int seq = ++loadSeq;
        final int ipx = px(iconDp());
        new Thread(new Runnable() {
            @Override public void run() {
                final ArrayList<App> list = new ArrayList<>();
                try {
                    android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
                    PackageManager pm = getPackageManager();
                    Intent q = new Intent(Intent.ACTION_MAIN, null); q.addCategory(Intent.CATEGORY_LAUNCHER);
                    List<ResolveInfo> ris = pm.queryIntentActivities(q, 0);
                    HashSet<String> seen = new HashSet<>();
                    for (ResolveInfo r : ris) {
                        ActivityInfo a = r.activityInfo;
                        if (a == null || a.packageName == null || a.name == null) continue;
                        App x = new App(); x.pkg = a.packageName; x.cls = a.name; x.key = x.pkg + "/" + x.cls;
                        if (!seen.add(x.key)) continue;
                        CharSequence lb = null; try { lb = r.loadLabel(pm); } catch (Exception e) { }
                        x.label = lb == null ? x.pkg : lb.toString().trim(); if (x.label.length() == 0) x.label = x.pkg;
                        x.fold = fold(x.label) + " " + x.pkg.toLowerCase(Locale.US);
                        x.system = a.applicationInfo != null && (a.applicationInfo.flags & ApplicationInfo.FLAG_SYSTEM) != 0
                                && (a.applicationInfo.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0;
                        if (hidden(x.pkg, x.label, a.applicationInfo != null && (a.applicationInfo.flags & ApplicationInfo.FLAG_SYSTEM) != 0)) continue;
                        // 04/12c: Throwable (cả OutOfMemoryError của app có biểu tượng cực to) → biểu tượng mặc định, KHÔNG làm hỏng cả lượt tải
                        Drawable d = null; try { d = r.loadIcon(pm); } catch (Throwable e) { }
                        try { x.icon = bitmap(d != null ? d : pm.getDefaultActivityIcon(), ipx); } catch (Throwable e) { x.icon = null; }
                        list.add(x);
                    }
                    final Collator co = Collator.getInstance();
                    Collections.sort(list, new Comparator<App>() { @Override public int compare(App p, App q2) { return co.compare(p.label, q2.label); } });
                } catch (Throwable e) { list.clear(); /* 04/12c: danh sách dở dang → bỏ (onLoaded giữ danh sách cũ, không ghi đè app đã ghim) — lần sau tải lại */ }
                ui.post(new Runnable() { @Override public void run() { if (seq == loadSeq) onLoaded(list); } });
            }
        }, "cb-apps").start();
    }

    static Bitmap bitmap(Drawable d, int s) {
        Bitmap b = Bitmap.createBitmap(Math.max(1, s), Math.max(1, s), Bitmap.Config.ARGB_8888);
        try { Canvas c = new Canvas(b); d.setBounds(0, 0, s, s); d.draw(c); } catch (Throwable e) { }
        return b;
    }

    void onLoaded(ArrayList<App> list) {
        if (list.isEmpty()) return;                               // lỗi tạm lúc hỏi hệ thống → giữ danh sách cũ, không ghi gì
        lastLoad = android.os.SystemClock.elapsedRealtime();
        all.clear(); all.addAll(list);
        HashMap<String, App> by = new HashMap<>();
        for (App a : all) by.put(a.key, a);
        boolean first = !sp.contains("pins");
        ArrayList<String> pk = first ? defaults(DEF_PINS, true) : keys("pins"), dk = first ? defaults(DEF_DOCK, false) : keys("dock");
        while (dk.size() > 4) dk.remove(dk.size() - 1);
        pins.clear(); dock.clear();
        for (String k : dk) { App a = by.get(k); if (a != null && !dock.contains(a)) dock.add(a); }
        for (String k : pk) { App a = by.get(k); if (a != null && !pins.contains(a) && !dock.contains(a)) pins.add(a); }
        Set<String> known = sp.getStringSet("known", null);
        if (!first && known != null && on("auto_add", true))      // app mới cài từ lần xem trước → tự ra màn chính
            for (App a : all) if (!known.contains(a.key) && !pins.contains(a) && !dock.contains(a)) pins.add(a);
        HashSet<String> now = new HashSet<>(by.keySet());
        sp.edit().putStringSet("known", now).apply();
        save();
        loadedOnce = true;
        homeAd.filter(""); drawerAd.filter(search == null ? "" : search.getText().toString());
        fillDock(); countLabel();
        emptyHint.setVisibility(pins.isEmpty() ? View.VISIBLE : View.GONE);
        try { android.util.Log.i("CBHome", "loaded apps=" + all.size() + " pins=" + pins.size() + " dock=" + dock.size()); } catch (Throwable e) { }   // chỉ đếm (thử tự động đọc)
    }

    ArrayList<String> defaults(String[] pkgs, boolean plusUser) {
        ArrayList<String> out = new ArrayList<>();
        for (String p : pkgs) for (App a : all) if (a.pkg.equals(p) && !out.contains(a.key)) { out.add(a.key); break; }
        if (plusUser) for (App a : all) if (!a.system && !out.contains(a.key)) out.add(a.key);            // app người dùng cài (vd game cài sẵn) ra màn chính luôn
        return out;
    }

    ArrayList<String> keys(String name) {
        ArrayList<String> out = new ArrayList<>();
        String s = sp.getString(name, "");
        if (s != null) for (String k : s.split("\n")) if (k.length() > 2 && !out.contains(k)) out.add(k);
        return out;
    }

    void save() {
        StringBuilder a = new StringBuilder(), b = new StringBuilder();
        for (App x : pins) a.append(x.key).append('\n');
        for (App x : dock) b.append(x.key).append('\n');
        sp.edit().putString("pins", a.toString()).putString("dock", b.toString()).apply();
    }

    void refresh() {
        save(); homeAd.filter(""); drawerAd.filter(search.getText().toString()); fillDock(); countLabel();
        emptyHint.setVisibility(pins.isEmpty() ? View.VISIBLE : View.GONE);
    }

    void countLabel() {
        int n = drawerAd.getCount();
        drawerCount.setText(search.getText().length() > 0 ? (n == 0 ? t("Không có ứng dụng nào khớp", "No matching apps") : n + t(" kết quả", n == 1 ? " result" : " results"))
                : n + t(" ứng dụng", " apps"));
    }

    // ------------------------------------------------------------------ thanh dưới
    void fillDock() {
        if (dockRow == null) return;
        dockRow.removeAllViews();
        int n = dock.size(), mid = (n + 1) / 2;
        for (int i = 0; i <= n; i++) {
            if (i == mid) {                                       // nút mở tất cả ứng dụng nằm giữa
                AppsBtn ab = new AppsBtn(this); ab.setContentDescription(t("Tất cả ứng dụng", "All apps"));
                ab.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openDrawer(false); } });
                dockRow.addView(ab, new LinearLayout.LayoutParams(0, iconPx + px(8), 1));
            }
            if (i == n) break;
            final App a = dock.get(i);
            ImageView iv = new ImageView(this); iv.setImageBitmap(a.icon); iv.setScaleType(ImageView.ScaleType.CENTER_INSIDE); iv.setContentDescription(a.label);
            iv.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { launch(a); } });
            iv.setOnLongClickListener(new View.OnLongClickListener() { @Override public boolean onLongClick(View v) { appMenu(a, v, 2); return true; } });
            dockRow.addView(iv, new LinearLayout.LayoutParams(0, iconPx + px(8), 1));
        }
    }

    // ------------------------------------------------------------------ mở app / bảng chọn
    void launch(App a) {
        if (a == null) return;
        try {
            Intent i = new Intent(Intent.ACTION_MAIN); i.addCategory(Intent.CATEGORY_LAUNCHER); i.setComponent(a.cn());
            i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
            startActivity(i);
            if (drawerOpen) ui.postDelayed(new Runnable() { @Override public void run() { closeDrawer(); } }, 350);
        } catch (Exception e) {
            toast(t("Không mở được ứng dụng này", "Can't open this app")); loadApps();
        }
    }

    /** where: 0 = màn chính · 1 = tất cả ứng dụng · 2 = thanh dưới */
    void appMenu(final App a, View anchor, final int where) {
        if (a == null) return;
        PopupMenu m = new PopupMenu(this, anchor);
        Menu mn = m.getMenu();
        final boolean pinned = pins.contains(a), docked = dock.contains(a);
        if (where == 1 && !pinned && !docked) mn.add(0, 1, 0, t("Ghim ra màn chính", "Pin to home"));
        if (where == 0) mn.add(0, 2, 0, t("Bỏ khỏi màn chính", "Remove from home"));
        if (where == 2) { mn.add(0, 3, 0, t("Bỏ khỏi thanh dưới", "Remove from dock")); mn.add(0, 4, 0, t("Đưa lên màn chính", "Move to home")); }
        if (!docked && dock.size() < 4) mn.add(0, 5, 0, t("Ghim xuống thanh dưới", "Pin to dock"));
        if (where == 0 || where == 2) { mn.add(0, 6, 0, t("Chuyển lên trước", "Move earlier")); mn.add(0, 7, 0, t("Chuyển ra sau", "Move later")); }
        mn.add(0, 8, 0, t("Thông tin ứng dụng", "App info"));
        if (!a.system) mn.add(0, 9, 0, t("Gỡ cài đặt", "Uninstall"));
        m.setOnMenuItemClickListener(new PopupMenu.OnMenuItemClickListener() {
            @Override public boolean onMenuItemClick(android.view.MenuItem it) {
                ArrayList<App> l = where == 2 ? dock : pins; int i = l.indexOf(a);
                switch (it.getItemId()) {
                    case 1: pins.add(a); toast(t("Đã ghim ra màn chính", "Pinned to home")); break;
                    case 2: pins.remove(a); break;
                    case 3: dock.remove(a); break;
                    case 4: dock.remove(a); if (!pins.contains(a)) pins.add(0, a); break;
                    case 5: pins.remove(a); if (!dock.contains(a)) dock.add(a); break;
                    case 6: if (i > 0) Collections.swap(l, i, i - 1); break;
                    case 7: if (i >= 0 && i < l.size() - 1) Collections.swap(l, i, i + 1); break;
                    case 8: try { startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + a.pkg)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
                            catch (Exception e) { toast(t("Không mở được", "Can't open")); } return true;
                    case 9: try { startActivity(new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + a.pkg)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
                            catch (Exception e) { toast(t("Không gỡ được", "Can't uninstall")); } return true;
                    default: return false;
                }
                refresh(); return true;
            }
        });
        m.show();
    }

    void mainMenu(View anchor) {
        PopupMenu m = new PopupMenu(this, anchor);
        Menu mn = m.getMenu();
        mn.add(0, 1, 0, t("Tất cả ứng dụng", "All apps"));
        mn.add(0, 2, 0, t("Đổi hình nền", "Change wallpaper"));
        mn.add(0, 3, 0, t("Tuỳ chỉnh màn hình chính", "Home settings"));
        mn.add(0, 4, 0, t("Cài đặt máy", "Device settings"));
        m.setOnMenuItemClickListener(new PopupMenu.OnMenuItemClickListener() {
            @Override public boolean onMenuItemClick(android.view.MenuItem it) {
                switch (it.getItemId()) {
                    case 1: openDrawer(false); break;
                    case 2: wallpaper(); break;
                    case 3: settings(); break;
                    case 4: try { startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); } catch (Exception e) { } break;
                    default: return false;
                }
                return true;
            }
        });
        m.show();
    }

    void wallpaper() {
        try {
            startActivity(Intent.createChooser(new Intent(Intent.ACTION_SET_WALLPAPER), t("Đổi hình nền", "Change wallpaper")));
            sp.edit().putInt("bg", 1).apply(); applyGrid();                        // chọn hình riêng → hiện hình nền của máy thay ảnh CloudBlue
        } catch (Exception e) { toast(t("Máy này không có trình chọn hình nền", "No wallpaper picker on this device")); }
    }

    void settings() {
        final String[] sizes = {t("Nhỏ", "Small"), t("Vừa", "Medium"), t("Lớn", "Large")};
        int cols = sp.getInt("cols", 0);
        final String[] scales = {t("Nhỏ", "Small"), t("Vừa", "Medium"), t("To", "Large"), t("Rất to", "Extra large")};
        final int sc = Math.max(0, Math.min(3, sp.getInt("scale", 1)));
        String[] items = {
                t("Cỡ hiển thị: ", "Display size: ") + scales[sc],
                t("Cỡ biểu tượng: ", "Icon size: ") + sizes[Math.max(0, Math.min(2, sp.getInt("icon", 1)))],
                t("Số cột: ", "Columns: ") + (cols == 0 ? t("Tự động", "Auto") : String.valueOf(cols)),
                t("Tên ứng dụng: ", "App names: ") + (on("labels", true) ? t("Hiện", "Shown") : t("Ẩn", "Hidden")),
                t("Nền: ", "Background: ") + (bgMode() == 1 ? t("Hình nền của máy", "Device wallpaper") : bgMode() == 2 ? t("Màu CloudBlue", "CloudBlue colour") : t("Ảnh CloudBlue", "CloudBlue picture")),
                t("App mới cài tự ra màn chính: ", "Add new apps to home: ") + (on("auto_add", true) ? t("Bật", "On") : t("Tắt", "Off")),
                vi ? "Ngôn ngữ: Tiếng Việt  (bấm để đổi sang English)" : "Language: English  (tap for Tiếng Việt)",
        };
        new AlertDialog.Builder(this).setTitle(t("Tuỳ chỉnh màn hình chính", "Home settings")).setItems(items, new android.content.DialogInterface.OnClickListener() {
            @Override public void onClick(android.content.DialogInterface d, int which) {
                SharedPreferences.Editor e = sp.edit();
                if (which == 0) { e.putInt("scale", (sc + 1) % 4).commit(); reopenSettings = true; recreate(); return; }      // dựng lại cả màn theo cỡ mới rồi mở lại bảng này
                else if (which == 1) e.putInt("icon", (sp.getInt("icon", 1) + 1) % 3);
                else if (which == 2) { int c = sp.getInt("cols", 0); e.putInt("cols", c == 0 ? 4 : c >= 6 ? 0 : c + 1); }
                else if (which == 3) e.putBoolean("labels", !on("labels", true));
                else if (which == 4) e.putInt("bg", (bgMode() + 2) % 3);                          // 1 → 0 → 2 → 1
                else if (which == 5) e.putBoolean("auto_add", !on("auto_add", true));
                else if (which == 6) { e.putString("lang", vi ? "en" : "vi").commit(); reopenSettings = true; recreate(); return; }
                e.apply();
                if (which == 1) loadApps();                        // cỡ biểu tượng đổi → vẽ lại ảnh biểu tượng
                applyGrid(); settings();
            }
        }).setPositiveButton(t("Xong", "Done"), null).show();
    }

    boolean isDefaultHome() {
        try {
            Intent i = new Intent(Intent.ACTION_MAIN); i.addCategory(Intent.CATEGORY_HOME);
            ResolveInfo r = getPackageManager().resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY);
            return r != null && r.activityInfo != null && getPackageName().equals(r.activityInfo.packageName);
        } catch (Exception e) { return true; }
    }
    void showBanner() { if (banner != null) banner.setVisibility(isDefaultHome() ? View.GONE : View.VISIBLE); }
    void openHomeSettings() {
        try { startActivity(new Intent(Settings.ACTION_HOME_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
        catch (Exception e) { try { startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); } catch (Exception e2) { } }
    }

    // ------------------------------------------------------------------ tấm tất cả ứng dụng
    void openDrawer(boolean typing) {
        if (drawer == null) return;
        if (!drawerOpen) {
            drawerOpen = true;
            drawer.animate().cancel();
            drawer.setVisibility(View.VISIBLE); drawer.setAlpha(0f); drawer.setTranslationY(root.getHeight() * 0.08f);
            drawer.animate().alpha(1f).translationY(0).setDuration(110).withLayer().withEndAction(new Runnable() {
                @Override public void run() { if (drawerOpen) homeBox.setVisibility(View.INVISIBLE); }       // tấm đã che kín → khỏi vẽ / khỏi đọc màn chính phía sau
            }).start();
            drawerGrid.setSelection(0);
        }
        if (typing) {
            search.requestFocus();
            ui.postDelayed(new Runnable() { @Override public void run() {
                try { ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).showSoftInput(search, InputMethodManager.SHOW_IMPLICIT); } catch (Exception e) { }
            } }, 200);
        }
    }

    void closeDrawer() {
        if (!drawerOpen) return;
        drawerOpen = false; hideKeys(); homeBox.setVisibility(View.VISIBLE);
        drawer.animate().cancel();
        drawer.animate().alpha(0f).translationY(root.getHeight() * 0.08f).setDuration(90).withLayer().withEndAction(new Runnable() {
            @Override public void run() { if (!drawerOpen) { drawer.setVisibility(View.GONE); search.setText(""); search.clearFocus(); } }
        }).start();
    }

    void hideKeys() {
        try { ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(root.getWindowToken(), 0); } catch (Exception e) { }
    }

    // ------------------------------------------------------------------ lưới
    final class GridAdapter extends BaseAdapter {
        final ArrayList<App> src, show = new ArrayList<>(); final int kind;
        GridAdapter(ArrayList<App> s, int k) { src = s; kind = k; }
        void filter(String q) {
            String f = fold(q == null ? "" : q.trim());
            show.clear();
            for (App a : src) if (f.length() == 0 || a.fold.contains(f)) show.add(a);
            notifyDataSetChanged();
        }
        @Override public int getCount() { return show.size(); }
        @Override public Object getItem(int i) { return i >= 0 && i < show.size() ? show.get(i) : null; }
        @Override public long getItemId(int i) { return i; }
        @Override public View getView(int i, View v, ViewGroup p) {
            Cell c = v instanceof Cell ? (Cell) v : new Cell(Home.this);
            c.bind(show.get(i));
            return c;
        }
    }

    final class Cell extends LinearLayout {
        final ImageView iv; final TextView tv;
        Cell(Context c) {
            super(c);
            setOrientation(VERTICAL); setGravity(Gravity.CENTER_HORIZONTAL); setPadding(px(2), px(6), px(2), px(4));
            iv = new ImageView(c); iv.setScaleType(ImageView.ScaleType.FIT_CENTER);
            addView(iv);
            tv = new TextView(c); tv.setTextColor(Color.WHITE); tv.setTextSize(12); tv.setSingleLine(true); tv.setEllipsize(TextUtils.TruncateAt.END); tv.setGravity(Gravity.CENTER);
            tv.setShadowLayer(px(3), 0, px(1), 0x99000000); tv.setPadding(px(2), px(5), px(2), 0);
            addView(tv, new LayoutParams(-1, -2));
        }
        void bind(App a) {
            LayoutParams lp = (LayoutParams) iv.getLayoutParams();
            if (lp == null || lp.width != iconPx) iv.setLayoutParams(new LayoutParams(iconPx, iconPx));
            iv.setImageBitmap(a.icon); tv.setText(a.label); tv.setVisibility(on("labels", true) ? VISIBLE : GONE);
            setContentDescription(a.label);
        }
    }

    // ------------------------------------------------------------------ vuốt lên mở · vuốt xuống đóng
    final class Root extends FrameLayout {
        float x0, y0; boolean took; final int slop;
        Root(Context c) { super(c); slop = ViewConfiguration.get(c).getScaledTouchSlop(); }
        @Override public boolean onInterceptTouchEvent(MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN: x0 = e.getX(); y0 = e.getY(); took = false; break;
                case MotionEvent.ACTION_MOVE:
                    float dx = e.getX() - x0, dy = e.getY() - y0;
                    if (Math.abs(dy) > slop * 4 && Math.abs(dy) > Math.abs(dx) * 1.6f) {
                        if (!drawerOpen && dy < 0 && !homeGrid.canScrollVertically(1)) { took = true; openDrawer(false); return true; }
                        if (drawerOpen && dy > 0 && !drawerGrid.canScrollVertically(-1)) { took = true; closeDrawer(); return true; }
                    }
                    break;
                default: break;
            }
            return false;
        }
        @Override public boolean onTouchEvent(MotionEvent e) { return took || super.onTouchEvent(e); }
    }

    // ------------------------------------------------------------------ hình vẽ riêng (không dùng ảnh ngoài)
    final class Bg extends View {
        final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        Bg(Context c) { super(c); }
        @Override protected void onDraw(Canvas c) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            int mode = bgMode();
            Bitmap b = mode == 0 ? wallFor(w, h) : null;
            if (b != null) { p.setShader(null); c.drawBitmap(b, 0, 0, null); }      // ảnh CloudBlue đã cắt + co sẵn đúng cỡ màn
            if (mode == 1 || b != null) {                         // ảnh / hình nền của máy: phủ mờ nhẹ trên + dưới cho đồng hồ và thanh dưới dễ đọc
                p.setShader(new LinearGradient(0, 0, 0, h, new int[]{0x55000000, 0x00000000, 0x00000000, 0x66000000}, new float[]{0f, 0.28f, 0.7f, 1f}, Shader.TileMode.CLAMP));
                c.drawRect(0, 0, w, h, p); p.setShader(null); return;
            }
            p.setShader(new LinearGradient(0, 0, w * 0.35f, h, new int[]{0xFF0B1026, 0xFF14215C, 0xFF1B2A7A}, null, Shader.TileMode.CLAMP));
            c.drawRect(0, 0, w, h, p);
            float r1 = Math.max(w, h) * 0.55f;
            p.setShader(new RadialGradient(w * 0.92f, h * 0.10f, r1, new int[]{0x5528C7FA, 0x0028C7FA}, null, Shader.TileMode.CLAMP));
            c.drawRect(0, 0, w, h, p);
            p.setShader(new RadialGradient(w * 0.05f, h * 0.82f, r1, new int[]{0x557B61FF, 0x007B61FF}, null, Shader.TileMode.CLAMP));
            c.drawRect(0, 0, w, h, p);
            p.setShader(new RadialGradient(w * 0.60f, h * 0.48f, r1 * 0.8f, new int[]{0x222B6BFF, 0x002B6BFF}, null, Shader.TileMode.CLAMP));
            c.drawRect(0, 0, w, h, p);
            p.setShader(null);
        }
    }

    /** nút ⋮ */
    final class Dots extends View {
        final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        Dots(Context c) { super(c); p.setColor(Color.WHITE); setClickable(true); }
        @Override protected void onDraw(Canvas c) {
            float cx = getWidth() / 2f, cy = getHeight() / 2f, r = px(2.2f), g = px(7);
            for (int i = -1; i <= 1; i++) c.drawCircle(cx, cy + i * g, r, p);
        }
    }

    /** kính lúp */
    final class Glass extends View {
        final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        Glass(Context c) { super(c); p.setColor(0xE6FFFFFF); p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(px(2)); p.setStrokeCap(Paint.Cap.ROUND); }
        @Override protected void onDraw(Canvas c) {
            float s = Math.min(getWidth(), getHeight()), r = s * 0.32f, cx = s * 0.42f, cy = s * 0.42f;
            c.drawCircle(cx, cy, r, p);
            c.drawLine(cx + r * 0.72f, cy + r * 0.72f, s * 0.9f, s * 0.9f, p);
        }
    }

    /** nút "tất cả ứng dụng": ô tròn xanh + lưới 3×3 chấm */
    final class AppsBtn extends View {
        final Paint p = new Paint(Paint.ANTI_ALIAS_FLAG); final RectF rf = new RectF();
        AppsBtn(Context c) { super(c); setClickable(true); }
        @Override protected void onDraw(Canvas c) {
            float s = Math.min(getWidth(), getHeight()) - px(8), cx = getWidth() / 2f, cy = getHeight() / 2f;
            if (s <= 0) return;
            rf.set(cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2);
            p.setShader(new LinearGradient(rf.left, rf.top, rf.right, rf.bottom, BLUE, VIOLET, Shader.TileMode.CLAMP));
            c.drawRoundRect(rf, s * 0.3f, s * 0.3f, p);
            p.setShader(null); p.setColor(Color.WHITE);
            float g = s * 0.2f, r = s * 0.055f;
            for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) c.drawCircle(cx + i * g, cy + j * g, r, p);
        }
    }
}

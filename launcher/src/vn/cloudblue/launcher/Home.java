package vn.cloudblue.launcher;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ActivityOptions;
import android.app.AlertDialog;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.content.pm.LauncherActivityInfo;
import android.content.pm.LauncherApps;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.content.res.ColorStateList;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.BitmapDrawable;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.PowerManager;
import android.os.UserHandle;
import android.os.UserManager;
import android.provider.Settings;
import android.text.Editable;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.DisplayMetrics;
import android.util.LruCache;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.Menu;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.animation.DecelerateInterpolator;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.AbsListView;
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

import java.io.FileInputStream;
import java.text.Collator;
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.regex.Pattern;

/**
 * CloudBlue Home 2.0 — màn hình chính riêng của điện thoại đám mây CloudBlue.
 *  · Một màn duy nhất: đồng hồ, ngày, ô tìm lọc ngay trên lưới, dòng đếm và lưới cuộn chứa TẤT CẢ ứng dụng.
 *  · Thứ tự: app hay dùng (FAV) → app khách đưa lên đầu (top2) → các bản clone (viền màu tím–xanh + chấm số) → còn lại A–Z.
 *  · Nền vẽ 1 lần ra bitmap cửa sổ, cache icon LruCache, tải + vẽ trên luồng nền để cuộn mượt nhất và nhẹ nhất.
 * Không dùng thư viện ngoài, không cần quyền mạng, không gửi gì đi đâu.
 */
public class Home extends Activity {
    static final String PREF = "cb_home";
    static final String TOP_KEY = "top2";
    static final String[] HIDE_PREFIX = {"vn.cloudblue.launcher", "vn.cloudblue.wp", "com.mumu.", "com.netease.mumu", "com.netease.nemu", "com.nemu.", "app.lawnchair", "com.microvirt.",
            "com.ldmnq.", "com.android.ld.", "com.changzhi.ld", "com.vphone.", "com.bignox.", "com.bluestacks.", "com.android.launcher3", "com.android.launcher"};
    static final Pattern BRAND = Pattern.compile("(?i)(mumu|ld ?player|ld ?store|memu|\\bnox\\b|bluestacks)");
    static final String[] FAV = {
            "com.android.chrome", "com.android.chromium", "org.chromium.chrome", "com.android.browser",
            "com.android.vending",
            "com.roblox.client", "com.roblox.client.vnggames",
            "com.android.documentsui", "com.google.android.documentsui",
            "com.google.android.apps.nbu.files", "com.sec.android.app.myfiles",
            "com.android.gallery3d", "com.android.apps.photos",
            "com.android.settings"
    };
    static final HashSet<String> FAV_SET = new HashSet<>();
    static { Collections.addAll(FAV_SET, FAV); }
    static final int NAVY = 0xFF0B1026, BLUE = 0xFF2B6BFF, CYAN = 0xFF28C7FA, VIOLET = 0xFF7B61FF;
    static final DecelerateInterpolator DECEL = new DecelerateInterpolator();
    static final float[] SCALES = {0.86f, 1f, 1.16f, 1.34f};      // cỡ hiển thị: Nhỏ · Vừa · To · Rất to
    static final String[] CFG_KEYS = {"cb_lang", "cb_scale", "cb_scale_step", "cb_bg", "cb_ram", "cb_note", "cb_note_pkgs"}; // 01/01 · #164 · 02/01 · #165
    static final int[] RAM_TIERS = {1, 2, 3, 4, 6, 8, 10, 12, 16, 18, 24}; // 01/01 · #164 · các mức RAM thật danh nghĩa (GB)
    static final long RAM_MIN_SWAP_KB = 3L * 1024L * 1024L;       // 01/01 · #164 · tự nhận máy thật khi SwapTotal >= 3 GiB
    static boolean reopenSettings;
    static Home self;

    static final class App {
        String pkg, cls, label, key, fold;
        boolean system;
        UserHandle user;          // null = người dùng chính · khác null = hồ sơ bản clone
        long userSerial;
        int cloneIdx;             // 0 = bản chính · 1, 2, 3… = bản clone
        Bitmap icon;
        ComponentName cn() { return new ComponentName(pkg, cls); }
    }

    static final LruCache<String, Bitmap> iconCache = new LruCache<String, Bitmap>(
            (int) Math.min(Integer.MAX_VALUE, Math.max(1024L * 1024, Runtime.getRuntime().maxMemory() / 8L))) {
        @Override protected int sizeOf(String key, Bitmap value) { return value == null ? 0 : value.getByteCount(); }
    };

    SharedPreferences sp;
    float dp;
    boolean vi;
    int sysDpi;
    final ArrayList<App> mainApps = new ArrayList<>(), cloneApps = new ArrayList<>(), ordered = new ArrayList<>();
    final Handler ui = new Handler(Looper.getMainLooper());
    FrameLayout root;
    LinearLayout homeBox;
    GridView grid;
    GridAdapter gridAd;
    EditText search;
    TextView dateTv, countTv, banner, brandPill, clearBtn;
    // 01/01 · #164 · khung tổng RAM (chỉ dựng trên máy thật hoặc khi cb_ram=1)
    LinearLayout ramCard;
    TextView ramTitleTv, ramSubTv, ramFreeTv;
    RamBar ramBar;
    int ramCfg = -1;
    long[] lastMem;
    HandlerThread ramThread;
    Handler ramBg;
    volatile boolean ramRunning;
    AlertDialog ramDlg;
    Bitmap wallFit;
    int wallW, wallH;
    boolean wallMissing;
    int iconPx, cellH, loadSeq;
    long lastLoad;
    boolean loadedOnce, showLabels = true;
    LauncherApps launcherApps;
    boolean laCbRegistered;

    // ------------------------------------------------------------------ directBoot (khởi động trước khi mở khoá)
    static boolean unlocked(Context c) {
        try { return ((UserManager) c.getSystemService(Context.USER_SERVICE)).isUserUnlocked(); } catch (Throwable e) { return true; }
    }
    boolean locked;
    final BroadcastReceiver unlockRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { afterUnlock(); } };
    final Runnable unlockPoll = new Runnable() { @Override public void run() {
        if (!locked || isFinishing()) return;
        if (unlocked(Home.this)) afterUnlock(); else ui.postDelayed(this, 1500);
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
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(unlockRx, f, 2 /* RECEIVER_EXPORTED */); else registerReceiver(unlockRx, f);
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

    // ------------------------------------------------------------------ vòng đời & cấu hình từ ngoài
    @Override protected void attachBaseContext(Context base) {
        super.attachBaseContext(base);
        if (!unlocked(base)) return;
        try {
            int k = base.getSharedPreferences(PREF, MODE_PRIVATE).getInt("scale", 1);
            if (k != 1 && k >= 0 && k < SCALES.length) {
                Configuration c = new Configuration();
                c.densityDpi = Math.max(80, Math.round(base.getResources().getConfiguration().densityDpi * SCALES[k]));
                applyOverrideConfiguration(c);
            }
        } catch (Throwable e) { /* giữ cỡ của máy */ }
    }

    /** Công cụ của CloudBlue chỉnh hộ khách: am start -n vn.cloudblue.launcher/.Home --ei cb_scale 0..3 [--ei cb_bg 0..2]. */
    void extras(Intent i) {
        try {
            boolean ch = applyCfg(sp, i);
            for (String k : CFG_KEYS) { if (i != null) i.removeExtra(k); Intent g = getIntent(); if (g != null) g.removeExtra(k); }
            if (ch) ui.post(new Runnable() { @Override public void run() { try { if (!isFinishing() && !isDestroyed()) recreate(); } catch (Throwable e) { } } });
        } catch (Throwable e) { }
    }

    /** Ghi cài đặt gửi từ ngoài: cb_lang vi|en · cb_scale 0..3 · cb_scale_step ±1 · cb_bg 0..2 · cb_ram -1|0|1 · cb_note 0|1 · cb_note_pkgs. */
    static boolean applyCfg(SharedPreferences sp, Intent i) {
        if (i == null || sp == null) return false;
        boolean ch = false, dirty = false; SharedPreferences.Editor e = sp.edit();
        String lang = i.getStringExtra("cb_lang");
        if (("vi".equals(lang) || "en".equals(lang)) && !lang.equals(sp.getString("lang", ""))) { e.putString("lang", lang); ch = dirty = true; }
        int cur = Math.max(0, Math.min(SCALES.length - 1, sp.getInt("scale", 1))), k = i.getIntExtra("cb_scale", -1), st = i.getIntExtra("cb_scale_step", 0);
        if (st == 1 || st == -1) k = Math.max(0, Math.min(SCALES.length - 1, cur + st));
        if (k >= 0 && k < SCALES.length && k != cur) { e.putInt("scale", k); ch = dirty = true; }
        int g = i.getIntExtra("cb_bg", -1), bg = sp.contains("bg") ? sp.getInt("bg", 1) : 1;
        if (g >= 0 && g <= 2 && g != bg) { e.putInt("bg", g); ch = dirty = true; }
        // 01/01 · #164 · cb_ram: 1 = luôn hiện · 0 = luôn ẩn · -1 = tự nhận máy thật
        int r = i.getIntExtra("cb_ram", -2), ram = sp.getInt("ram", -1);
        if (r >= -1 && r <= 1 && r != ram) { e.putInt("ram", r); ch = dirty = true; }
        // 02/01 · #165 · cb_note (1 = bật, 0 = tắt) · cb_note_pkgs (gói thêm, rỗng/khoảng trắng = xoá) — không dựng lại màn chính
        int nt = i.getIntExtra("cb_note", -1);
        if ((nt == 0 || nt == 1) && nt != sp.getInt("note", 1)) { e.putInt("note", nt); dirty = true; }
        if (i.hasExtra("cb_note_pkgs")) {
            String np = i.getStringExtra("cb_note_pkgs");
            String tr = np == null ? "" : np.trim();
            if (tr.length() == 0) {
                if (!"".equals(sp.getString("note_pkgs", ""))) { e.putString("note_pkgs", ""); dirty = true; }
            } else if (tr.length() <= 400 && tr.matches("[A-Za-z0-9._, ]+")) {
                if (!tr.equals(sp.getString("note_pkgs", ""))) { e.putString("note_pkgs", tr); dirty = true; }
            }
        }
        if (dirty) e.commit();
        if (nt == 0 || r == 0) RamNote.stop();
        return ch;
    }

    /** Máy chủ CloudBlue gửi cài đặt mà KHÔNG kéo màn chính lên trước. */
    public static class Cfg extends BroadcastReceiver {
        @Override public void onReceive(Context c, Intent i) {
            try {
                if (!applyCfg(c.getSharedPreferences(PREF, MODE_PRIVATE), i)) return;
                final Home h = self;
                if (h != null) h.ui.post(new Runnable() { @Override public void run() { try { h.recreate(); } catch (Throwable e) { } } });
            } catch (Throwable e) { }
        }
    }

    static boolean isVi(SharedPreferences sp) { return !"en".equals(sp.getString("lang", "")); }

    void paintDate() {
        if (dateTv == null) return;
        try { dateTv.setText(new java.text.SimpleDateFormat("EEEE, d MMMM", vi ? new Locale("vi", "VN") : Locale.ENGLISH).format(new java.util.Date())); } catch (Throwable e) { }
    }

    final BroadcastReceiver tickRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { paintDate(); } };
    final Runnable reload = new Runnable() { @Override public void run() { loadApps(); } };
    void scheduleReload() { ui.removeCallbacks(reload); ui.postDelayed(reload, 600); }

    final BroadcastReceiver pkgRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { scheduleReload(); } };
    final BroadcastReceiver profileRx = new BroadcastReceiver() { @Override public void onReceive(Context c, Intent i) { scheduleReload(); } };
    final LauncherApps.Callback laCb = new LauncherApps.Callback() {
        @Override public void onPackageRemoved(String p, UserHandle u) { scheduleReload(); }
        @Override public void onPackageAdded(String p, UserHandle u) { scheduleReload(); }
        @Override public void onPackageChanged(String p, UserHandle u) { scheduleReload(); }
        @Override public void onPackagesAvailable(String[] p, UserHandle u, boolean r) { scheduleReload(); }
        @Override public void onPackagesUnavailable(String[] p, UserHandle u, boolean r) { scheduleReload(); }
    };

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (!unlocked(this)) { lockedScreen(); return; }
        sp = getSharedPreferences(PREF, MODE_PRIVATE);
        dp = getResources().getDisplayMetrics().density;
        vi = isVi(sp); self = this; sysDpi = android.content.res.Resources.getSystem().getDisplayMetrics().densityDpi;
        ramCfg = sp.getInt("ram", -1);                            // 01/01 · #164
        showLabels = on("labels", true);
        Window w = getWindow();
        w.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
        w.clearFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        w.setStatusBarColor(Color.TRANSPARENT); w.setNavigationBarColor(Color.TRANSPARENT);
        w.getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        DisplayMetrics dm = getResources().getDisplayMetrics();
        applyWindowBg(dm.widthPixels, dm.heightPixels);
        build();
        registerReceivers();
        loadApps();
        if (b == null) extras(getIntent());
        if (reopenSettings) { reopenSettings = false; ui.post(new Runnable() { @Override public void run() { try { settings(); } catch (Throwable e) { } } }); }
    }

    void registerReceivers() {
        try {
            IntentFilter f = new IntentFilter();
            f.addAction(Intent.ACTION_PACKAGE_ADDED);
            f.addAction(Intent.ACTION_PACKAGE_REMOVED);
            f.addAction(Intent.ACTION_PACKAGE_CHANGED);
            f.addAction(Intent.ACTION_PACKAGE_REPLACED);
            f.addDataScheme("package");
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(pkgRx, f, 2 /* RECEIVER_EXPORTED */); else registerReceiver(pkgRx, f);
        } catch (Throwable e) { }
        try {
            IntentFilter pf = new IntentFilter();
            pf.addAction(Intent.ACTION_MANAGED_PROFILE_ADDED);
            pf.addAction(Intent.ACTION_MANAGED_PROFILE_REMOVED);
            if (Build.VERSION.SDK_INT >= 24) {
                pf.addAction(Intent.ACTION_MANAGED_PROFILE_AVAILABLE);
                pf.addAction(Intent.ACTION_MANAGED_PROFILE_UNAVAILABLE);
                pf.addAction(Intent.ACTION_MANAGED_PROFILE_UNLOCKED);
            }
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(profileRx, pf, 2 /* RECEIVER_EXPORTED */); else registerReceiver(profileRx, pf);
        } catch (Throwable e) { }
        try {
            launcherApps = (LauncherApps) getSystemService(Context.LAUNCHER_APPS_SERVICE);
            if (launcherApps != null) { launcherApps.registerCallback(laCb, ui); laCbRegistered = true; }
        } catch (Throwable e) { }
        try {
            IntentFilter tf = new IntentFilter(Intent.ACTION_TIME_TICK);
            tf.addAction(Intent.ACTION_DATE_CHANGED);
            tf.addAction(Intent.ACTION_TIMEZONE_CHANGED);
            if (Build.VERSION.SDK_INT >= 33) registerReceiver(tickRx, tf, 2 /* RECEIVER_EXPORTED */); else registerReceiver(tickRx, tf);
        } catch (Throwable e) { }
    }

    @Override protected void onDestroy() {
        stopRamPoll();                                            // 01/01 · #164
        if (ramDlg != null) { try { ramDlg.dismiss(); } catch (Throwable e) { } ramDlg = null; }
        if (ramThread != null) { try { ramThread.quitSafely(); } catch (Throwable e) { } ramThread = null; ramBg = null; }
        ui.removeCallbacks(unlockPoll);
        ui.removeCallbacks(reload);
        if (locked) { try { unregisterReceiver(unlockRx); } catch (Throwable e) { } }
        try { unregisterReceiver(pkgRx); } catch (Throwable e) { }
        try { unregisterReceiver(profileRx); } catch (Throwable e) { }
        try { unregisterReceiver(tickRx); } catch (Throwable e) { }
        if (laCbRegistered && launcherApps != null) {
            try { launcherApps.unregisterCallback(laCb); } catch (Throwable e) { }
            laCbRegistered = false;
        }
        if (self == this) self = null;
        super.onDestroy();
    }

    @Override protected void onPause() {
        stopRamPoll();                                            // 01/01 · #164
        if (!locked) RamNote.watch(this);                         // 02/01 · #165
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        RamNote.stop();                                           // 02/01 · #165
        if (locked) { if (unlocked(this)) afterUnlock(); return; }
        if (wallFit == null && root != null && root.getWidth() > 0 && root.getHeight() > 0) applyWindowBg(root.getWidth(), root.getHeight());
        if (loadedOnce && android.os.SystemClock.elapsedRealtime() - lastLoad > 45000) loadApps();
        showBanner(); paintDate();
        if (ramCard != null) startRamPoll();                      // 01/01 · #164
    }

    @Override protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        if (locked) return;
        extras(i);
        if (search != null && search.getText().length() > 0) { search.setText(""); search.clearFocus(); hideKeys(); }
        if (grid != null) grid.smoothScrollToPosition(0);
        if (loadedOnce && android.os.SystemClock.elapsedRealtime() - lastLoad > 3000) loadApps();
    }

    @Override public void onBackPressed() {
        if (search != null && (search.getText().length() > 0 || search.hasFocus())) {
            search.setText(""); search.clearFocus(); hideKeys();
        }
        // màn hình chính không thoát
    }

    @Override public boolean onKeyDown(int code, KeyEvent e) {
        if (code == KeyEvent.KEYCODE_MENU && !locked) { mainMenu(root); return true; }
        return super.onKeyDown(code, e);
    }

    @Override public void onTrimMemory(int level) {
        super.onTrimMemory(level);
        if (level >= TRIM_MEMORY_BACKGROUND && wallFit != null) {
            try { getWindow().setBackgroundDrawable(new ColorDrawable(NAVY)); } catch (Throwable e) { }
            try { wallFit.recycle(); } catch (Throwable e) { }
            wallFit = null; wallW = wallH = 0;
        }
        if (level >= TRIM_MEMORY_MODERATE) iconCache.evictAll();
    }

    @Override public void onConfigurationChanged(Configuration c) {
        super.onConfigurationChanged(c);
        if (locked) return;
        int sys = android.content.res.Resources.getSystem().getDisplayMetrics().densityDpi;
        if (sysDpi != 0 && sys != sysDpi) { sysDpi = sys; recreate(); return; }
        dp = getResources().getDisplayMetrics().density;
        applyGrid();
        DisplayMetrics dm = getResources().getDisplayMetrics();
        applyWindowBg(dm.widthPixels, dm.heightPixels);
    }

    // ------------------------------------------------------------------ tiện ích & nền tĩnh 1 lần
    int px(float v) { return Math.round(v * dp); }
    String t(String a, String b) { return vi ? a : b; }
    boolean on(String k, boolean d) { return sp.getBoolean(k, d); }
    int bgMode() { return hasWall() ? 0 : 2; }
    boolean hasWall() { return !wallMissing && getResources().getIdentifier("cb_wall", "drawable", getPackageName()) != 0; }

    /** Vẽ nền 1 LẦN ra bitmap đúng cỡ màn (ảnh CloudBlue + lớp mờ trên / dưới, hoặc gradient dự phòng) → đặt làm nền cửa sổ. */
    Bitmap wallFor(int w, int h) {
        if (wallFit != null && wallW == w && wallH == h) return wallFit;
        if (w <= 0 || h <= 0) return null;
        try {
            Bitmap out = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(out);
            Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
            boolean drewWall = false;
            if (!wallMissing) {
                int id = getResources().getIdentifier("cb_wall", "drawable", getPackageName());
                Bitmap src = id == 0 ? null : BitmapFactory.decodeResource(getResources(), id);
                if (src != null) {
                    float sc = Math.max(w / (float) src.getWidth(), h / (float) src.getHeight());
                    int cw = Math.max(1, Math.min(src.getWidth(), Math.round(w / sc)));
                    int ch = Math.max(1, Math.min(src.getHeight(), Math.round(h / sc)));
                    int sx = (src.getWidth() - cw) / 2, sy = (src.getHeight() - ch) / 2;
                    Paint bp = new Paint(Paint.FILTER_BITMAP_FLAG | Paint.DITHER_FLAG);
                    c.drawBitmap(src, new Rect(sx, sy, sx + cw, sy + ch), new Rect(0, 0, w, h), bp);
                    src.recycle();
                    p.setShader(new LinearGradient(0, 0, 0, h, new int[]{0x55000000, 0x00000000, 0x00000000, 0x66000000}, new float[]{0f, 0.28f, 0.72f, 1f}, Shader.TileMode.CLAMP));
                    c.drawRect(0, 0, w, h, p);
                    p.setShader(null);
                    drewWall = true;
                } else if (id != 0) {
                    wallMissing = true;
                }
            }
            if (!drewWall) {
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
            return out;
        } catch (Throwable e) {
            wallMissing = true;
            return null;
        }
    }

    void applyWindowBg(int w, int h) {
        if (w <= 0 || h <= 0) return;
        if (wallFit != null && wallW == w && wallH == h) return;
        try {
            Window win = getWindow();
            win.clearFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
            Bitmap old = wallFit;
            Bitmap bmp = wallFor(w, h);
            if (bmp != null) {
                wallFit = bmp; wallW = w; wallH = h;
                win.setBackgroundDrawable(new BitmapDrawable(getResources(), bmp));
                if (old != null && old != bmp) { try { old.recycle(); } catch (Throwable ignored) { } }
            } else {
                win.setBackgroundDrawable(new ColorDrawable(NAVY));
            }
        } catch (Throwable e) { }
    }

    int iconDp() { int s = sp.getInt("icon", 1); return s == 0 ? 44 : s == 2 ? 62 : 52; }

    static String fold(String s) {
        String n = Normalizer.normalize(s == null ? "" : s, Normalizer.Form.NFD).replaceAll("\\p{M}+", "");
        return n.replace('đ', 'd').replace('Đ', 'D').toLowerCase(Locale.ROOT);
    }

    static GradientDrawable pill(int color, float radius) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(radius);
        return g;
    }

    void toast(String s) { Toast.makeText(this, s, Toast.LENGTH_SHORT).show(); }

    static boolean hidden(String pkg, String label, boolean system) {
        String p = pkg == null ? "" : pkg.toLowerCase(Locale.US);
        for (String x : HIDE_PREFIX) if (p.startsWith(x)) return true;
        return system && label != null && BRAND.matcher(label).find();
    }

    static boolean isFav(App a) { return a != null && a.user == null && FAV_SET.contains(a.pkg); }

    /** Vẽ biểu tượng tĩnh 1 lần cho nút ⋮ (không cần View tự vẽ onDraw khi cuộn). */
    Bitmap makeDotsBmp(int sz) {
        Bitmap b = Bitmap.createBitmap(Math.max(1, sz), Math.max(1, sz), Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(b);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(Color.WHITE);
        float cx = sz / 2f, cy = sz / 2f, r = px(2.2f), g = px(7);
        for (int i = -1; i <= 1; i++) c.drawCircle(cx, cy + i * g, r, p);
        return b;
    }

    /** Vẽ biểu tượng tĩnh 1 lần cho kính lúp trong ô tìm. */
    Bitmap makeGlassBmp(int sz) {
        Bitmap b = Bitmap.createBitmap(Math.max(1, sz), Math.max(1, sz), Bitmap.Config.ARGB_8888);
        Canvas c = new Canvas(b);
        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
        p.setColor(0xE6FFFFFF); p.setStyle(Paint.Style.STROKE); p.setStrokeWidth(Math.max(2f, px(1.8f))); p.setStrokeCap(Paint.Cap.ROUND);
        float s = sz, r = s * 0.30f, cx = s * 0.42f, cy = s * 0.42f;
        c.drawCircle(cx, cy, r, p);
        c.drawLine(cx + r * 0.72f, cy + r * 0.72f, s * 0.88f, s * 0.88f, p);
        return b;
    }

    // ------------------------------------------------------------------ dựng giao diện (1 màn duy nhất)
    void build() {
        root = new FrameLayout(this);
        root.addOnLayoutChangeListener(new View.OnLayoutChangeListener() {
            @Override public void onLayoutChange(View v, int l, int tp, int r, int bt, int ol, int otp, int or2, int obt) {
                int w = r - l, h = bt - tp;
                if (w > 0 && h > 0 && (w != wallW || h != wallH || wallFit == null)) applyWindowBg(w, h);
            }
        });

        homeBox = new LinearLayout(this);
        homeBox.setOrientation(LinearLayout.VERTICAL);
        homeBox.setFocusable(true);
        homeBox.setFocusableInTouchMode(true);
        root.addView(homeBox, new FrameLayout.LayoutParams(-1, -1));

        // hàng trên: nhãn CloudBlue (ẩn khi có ảnh nền) + nút ⋮
        LinearLayout top = new LinearLayout(this); top.setGravity(Gravity.CENTER_VERTICAL); top.setPadding(px(20), px(8), px(8), 0);
        TextView brand = new TextView(this); brand.setText("CloudBlue"); brand.setTextColor(Color.WHITE); brand.setTextSize(13); brand.setTypeface(Typeface.DEFAULT_BOLD);
        brand.setLetterSpacing(0.04f); brand.setPadding(px(12), px(5), px(12), px(5)); brand.setBackground(pill(0x332B6BFF, px(14)));
        top.addView(brand); brandPill = brand;
        top.addView(new View(this), new LinearLayout.LayoutParams(0, 1, 1));
        int msz = px(44);
        ImageView more = new ImageView(this);
        more.setImageBitmap(makeDotsBmp(msz));
        more.setScaleType(ImageView.ScaleType.CENTER);
        more.setContentDescription(t("Tuỳ chọn", "Options"));
        more.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { mainMenu(v); } });
        top.addView(more, new LinearLayout.LayoutParams(msz, msz));
        homeBox.addView(top);

        // đồng hồ + ngày
        TextClock clock = new TextClock(this);
        clock.setFormat24Hour("HH:mm"); clock.setFormat12Hour("h:mm");
        clock.setTextColor(Color.WHITE); clock.setTextSize(TypedValue.COMPLEX_UNIT_SP, 54);
        clock.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        clock.setShadowLayer(px(2), 0, px(1), 0x55000000);
        clock.setPadding(px(22), 0, px(22), 0); clock.setIncludeFontPadding(false);
        homeBox.addView(clock);

        TextView date = dateTv = new TextView(this); paintDate();
        date.setTextColor(0xE6FFFFFF); date.setTextSize(15);
        date.setShadowLayer(px(2), 0, px(1), 0x55000000);
        date.setPadding(px(24), px(2), px(22), px(10));
        homeBox.addView(date);

        // 01/01 · #164 · khung tổng RAM (máy thật Exynos + SwapTotal >= 3 GiB, hoặc bật bằng cb_ram=1; máy ảo mặc định không thêm view)
        if (ramCfg == 1 || (ramCfg == -1 && isExynosHw(Build.HARDWARE))) {
            buildRamCard();
            LinearLayout.LayoutParams rlp = new LinearLayout.LayoutParams(-1, -2);
            rlp.setMargins(px(18), 0, px(18), px(8));
            homeBox.addView(ramCard, rlp);
        }

        // ô tìm viên thuốc kính mờ — gõ là lọc NGAY trên lưới chính
        LinearLayout searchPill = new LinearLayout(this);
        searchPill.setOrientation(LinearLayout.HORIZONTAL);
        searchPill.setGravity(Gravity.CENTER_VERTICAL);
        searchPill.setPadding(px(14), px(4), px(8), px(4));
        GradientDrawable sbg = new GradientDrawable();
        sbg.setColor(0x22FFFFFF);
        sbg.setStroke(Math.max(1, px(1)), 0x33FFFFFF);
        sbg.setCornerRadius(px(26));
        searchPill.setBackground(sbg);

        int gsz = px(20);
        ImageView glass = new ImageView(this);
        glass.setImageBitmap(makeGlassBmp(gsz));
        glass.setScaleType(ImageView.ScaleType.CENTER);
        LinearLayout.LayoutParams glp = new LinearLayout.LayoutParams(gsz, gsz);
        glp.setMargins(0, 0, px(8), 0);
        searchPill.addView(glass, glp);

        search = new EditText(this);
        search.setSingleLine(true);
        search.setHint(t("Tìm ứng dụng", "Search apps"));
        search.setHintTextColor(0xB3FFFFFF);
        search.setTextColor(Color.WHITE);
        search.setTextSize(15);
        search.setBackgroundColor(Color.TRANSPARENT);
        search.setPadding(0, px(7), 0, px(7));
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b2, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b2, int c) { }
            @Override public void afterTextChanged(Editable e) {
                String q = e == null ? "" : e.toString();
                if (clearBtn != null) clearBtn.setVisibility(q.length() > 0 ? View.VISIBLE : View.GONE);
                if (gridAd != null) gridAd.filter(q);
                countLabel();
            }
        });
        search.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override public boolean onEditorAction(TextView v, int id, KeyEvent ev) {
                if (gridAd != null && gridAd.getCount() == 1) { launch((App) gridAd.getItem(0), null); return true; }
                hideKeys(); return true;
            }
        });
        searchPill.addView(search, new LinearLayout.LayoutParams(0, -2, 1));

        clearBtn = new TextView(this);
        clearBtn.setText("✕");
        clearBtn.setTextColor(0xCCFFFFFF);
        clearBtn.setTextSize(15);
        clearBtn.setGravity(Gravity.CENTER);
        clearBtn.setPadding(px(10), px(4), px(10), px(4));
        clearBtn.setContentDescription(t("Xoá", "Clear"));
        clearBtn.setVisibility(View.GONE);
        clearBtn.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { search.setText(""); search.clearFocus(); hideKeys(); }
        });
        searchPill.addView(clearBtn, new LinearLayout.LayoutParams(-2, -2));

        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(-1, -2);
        slp.setMargins(px(18), 0, px(18), px(6));
        homeBox.addView(searchPill, slp);

        // dải nhắc đặt làm màn hình chính mặc định
        banner = new TextView(this); banner.setTextColor(Color.WHITE); banner.setTextSize(13); banner.setPadding(px(14), px(9), px(14), px(9));
        banner.setBackground(pill(0xCC2B6BFF, px(12))); banner.setVisibility(View.GONE);
        banner.setText(t("Đặt CloudBlue làm màn hình chính mặc định ›", "Set CloudBlue as the default home ›"));
        banner.setOnClickListener(new View.OnClickListener() { @Override public void onClick(View v) { openHomeSettings(); } });
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(-1, -2); blp.setMargins(px(18), 0, px(18), px(4));
        homeBox.addView(banner, blp);

        // dòng đếm: "N ứng dụng" / "N kết quả"
        countTv = new TextView(this);
        countTv.setTextColor(0xB3FFFFFF);
        countTv.setTextSize(12);
        countTv.setPadding(px(24), px(2), px(24), px(4));
        homeBox.addView(countTv);

        // MỘT lưới cuộn duy nhất chứa TẤT CẢ ứng dụng
        grid = new GridView(this);
        grid.setSelector(new ColorDrawable(Color.TRANSPARENT));
        grid.setVerticalScrollBarEnabled(false);
        grid.setScrollingCacheEnabled(false);
        grid.setOverScrollMode(View.OVER_SCROLL_NEVER);
        grid.setVerticalFadingEdgeEnabled(true);
        grid.setFadingEdgeLength(px(16));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setVerticalSpacing(px(8));
        grid.setPadding(px(10), px(4), px(10), px(16));
        grid.setClipToPadding(false);
        grid.setAlpha(0f);
        gridAd = new GridAdapter();
        grid.setAdapter(gridAd);
        grid.setOnItemClickListener(new AdapterView.OnItemClickListener() {
            @Override public void onItemClick(AdapterView<?> p, View v, int pos, long id) { launch((App) p.getItemAtPosition(pos), v); }
        });
        grid.setOnItemLongClickListener(new AdapterView.OnItemLongClickListener() {
            @Override public boolean onItemLongClick(AdapterView<?> p, View v, int pos, long id) { appMenu((App) p.getItemAtPosition(pos), v); return true; }
        });
        homeBox.addView(grid, new LinearLayout.LayoutParams(-1, 0, 1));

        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets in) {
                homeBox.setPadding(in.getSystemWindowInsetLeft(), in.getSystemWindowInsetTop(), in.getSystemWindowInsetRight(), in.getSystemWindowInsetBottom());
                return in;
            }
        });
        setContentView(root);
        homeBox.requestFocus();
        applyGrid();
    }

    int columns() {
        int want = sp.getInt("cols", 0);
        if (want >= 3 && want <= 8) return want;
        float wdp = getResources().getDisplayMetrics().widthPixels / dp;
        return Math.max(4, Math.min(8, (int) (wdp / (iconDp() + 38))));
    }

    void applyGrid() {
        showLabels = on("labels", true);
        iconPx = px(iconDp());
        cellH = iconPx + (showLabels ? px(32) : px(14));
        int c = columns();
        if (grid != null) { grid.setNumColumns(c); gridAd.notifyDataSetChanged(); }
        if (brandPill != null) brandPill.setVisibility(bgMode() == 0 && hasWall() ? View.INVISIBLE : View.VISIBLE);
    }

    // ------------------------------------------------------------------ tải danh sách app + bản clone (luồng nền)
    void loadApps() {
        final int seq = ++loadSeq;
        final int ipx = px(iconDp());
        new Thread(new Runnable() {
            @Override public void run() {
                final ArrayList<App> mains = new ArrayList<>();
                final ArrayList<App> clones = new ArrayList<>();
                try {
                    android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
                    PackageManager pm = getPackageManager();
                    UserManager um = (UserManager) getSystemService(Context.USER_SERVICE);
                    UserHandle me = android.os.Process.myUserHandle();
                    long mySerial = 0L;
                    try { if (um != null) mySerial = um.getSerialNumberForUser(me); } catch (Throwable e) { }

                    // 1) App của người dùng chính
                    Intent q = new Intent(Intent.ACTION_MAIN, null); q.addCategory(Intent.CATEGORY_LAUNCHER);
                    List<ResolveInfo> ris = pm.queryIntentActivities(q, 0);
                    HashSet<String> seen = new HashSet<>();
                    for (ResolveInfo r : ris) {
                        ActivityInfo a = r.activityInfo;
                        if (a == null || a.packageName == null || a.name == null) continue;
                        App x = new App();
                        x.pkg = a.packageName; x.cls = a.name; x.key = x.pkg + "/" + x.cls;
                        x.user = null; x.userSerial = mySerial; x.cloneIdx = 0;
                        if (!seen.add(x.key)) continue;
                        CharSequence lb = null; try { lb = r.loadLabel(pm); } catch (Throwable e) { }
                        x.label = lb == null ? x.pkg : lb.toString().trim();
                        if (x.label.length() == 0) x.label = x.pkg;
                        boolean isSys = a.applicationInfo != null && (a.applicationInfo.flags & ApplicationInfo.FLAG_SYSTEM) != 0;
                        x.system = isSys && (a.applicationInfo.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0;
                        if (hidden(x.pkg, x.label, isSys)) continue;
                        x.fold = fold(x.label) + " " + x.pkg.toLowerCase(Locale.US);
                        String ckey = x.pkg + "/" + x.cls + "/" + mySerial + "/" + ipx;
                        Bitmap cached = iconCache.get(ckey);
                        if (cached != null && !cached.isRecycled()) {
                            x.icon = cached;
                        } else {
                            Drawable d = null; try { d = r.loadIcon(pm); } catch (Throwable e) { }
                            try {
                                x.icon = bitmap(d != null ? d : pm.getDefaultActivityIcon(), ipx);
                                if (x.icon != null) iconCache.put(ckey, x.icon);
                            } catch (Throwable e) { x.icon = null; }
                        }
                        mains.add(x);
                    }

                    // 2) Các bản clone trong hồ sơ khác (hồ sơ Công việc / CloneTab)
                    LauncherApps la = (LauncherApps) getSystemService(Context.LAUNCHER_APPS_SERVICE);
                    if (la != null) {
                        List<UserHandle> profs = null;
                        try {
                            if (Build.VERSION.SDK_INT >= 26) profs = la.getProfiles();
                            else if (um != null) profs = um.getUserProfiles();
                        } catch (Throwable e) { }
                        if (profs != null && profs.size() > 1) {
                            ArrayList<UserHandle> others = new ArrayList<>();
                            for (UserHandle u : profs) if (u != null && !me.equals(u)) others.add(u);
                            final UserManager umf = um;
                            Collections.sort(others, new Comparator<UserHandle>() {
                                @Override public int compare(UserHandle a, UserHandle b) {
                                    long sa = umf != null ? umf.getSerialNumberForUser(a) : 0L;
                                    long sb = umf != null ? umf.getSerialNumberForUser(b) : 0L;
                                    return Long.compare(sa, sb);
                                }
                            });
                            int idx = 0;
                            for (UserHandle u : others) {
                                idx++;
                                long serial = um != null ? um.getSerialNumberForUser(u) : idx;
                                List<LauncherActivityInfo> acts = null;
                                try { acts = la.getActivityList(null, u); } catch (Throwable e) { }
                                if (acts == null) continue;
                                HashSet<String> cseen = new HashSet<>();
                                // 10/12w · hồ sơ có app khách tự cài (Clone tab chỉ clone app tự cài) → chỉ hiện các app đó, ẩn app hệ thống có sẵn
                                //   trong hồ sơ (Camera, Danh bạ, CH Play…). Hồ sơ chỉ có app hệ thống (clone app hệ thống) → hiện như cũ.
                                boolean userApps = false;
                                for (LauncherActivityInfo info : acts) {
                                    ApplicationInfo ai0 = null; try { ai0 = info.getApplicationInfo(); } catch (Throwable e) { }
                                    if (ai0 != null && (ai0.flags & ApplicationInfo.FLAG_SYSTEM) == 0) { userApps = true; break; }
                                }
                                for (LauncherActivityInfo info : acts) {
                                    ComponentName cn = info.getComponentName();
                                    if (cn == null || cn.getPackageName() == null || cn.getClassName() == null) continue;
                                    String pkg = cn.getPackageName(), cls = cn.getClassName();
                                    String key = pkg + "/" + cls + "#" + serial;
                                    if (!cseen.add(key)) continue;
                                    CharSequence lb = null; try { lb = info.getLabel(); } catch (Throwable e) { }
                                    String rawLabel = lb == null ? pkg : lb.toString().trim();
                                    if (rawLabel.length() == 0) rawLabel = pkg;
                                    ApplicationInfo ai = null; try { ai = info.getApplicationInfo(); } catch (Throwable e) { }
                                    boolean isSys = ai != null && (ai.flags & ApplicationInfo.FLAG_SYSTEM) != 0;
                                    if (hidden(pkg, rawLabel, isSys)) continue;
                                    // 10/12u · app hệ thống vẫn để nguyên trong hồ sơ (CH Play cần cho mua trong game), chỉ không vẽ biểu tượng
                                    if (isSys && userApps) continue;
                                    App x = new App();
                                    x.pkg = pkg; x.cls = cls; x.key = key;
                                    x.user = u; x.userSerial = serial; x.cloneIdx = idx;
                                    x.system = isSys && (ai.flags & ApplicationInfo.FLAG_UPDATED_SYSTEM_APP) == 0;
                                    x.label = rawLabel + " · Clone " + idx;
                                    x.fold = fold(x.label) + " " + pkg.toLowerCase(Locale.US);
                                    String ckey = pkg + "/" + cls + "/" + serial + "/" + ipx + "/c" + idx;
                                    Bitmap cached = iconCache.get(ckey);
                                    if (cached != null && !cached.isRecycled()) {
                                        x.icon = cached;
                                    } else {
                                        Drawable d = null;
                                        try { d = info.getBadgedIcon(0); } catch (Throwable e) { }
                                        if (d == null) try { d = info.getIcon(0); } catch (Throwable e) { }
                                        try {
                                            x.icon = cloneBitmap(d != null ? d : pm.getDefaultActivityIcon(), ipx, idx);
                                            if (x.icon != null) iconCache.put(ckey, x.icon);
                                        } catch (Throwable e) { x.icon = null; }
                                    }
                                    clones.add(x);
                                }
                            }
                        }
                    }

                    final Collator co = Collator.getInstance();
                    Collections.sort(mains, new Comparator<App>() { @Override public int compare(App p, App q2) { return co.compare(p.label, q2.label); } });
                    Collections.sort(clones, new Comparator<App>() {
                        @Override public int compare(App p, App q2) {
                            if (p.cloneIdx != q2.cloneIdx) return Integer.compare(p.cloneIdx, q2.cloneIdx);
                            return co.compare(p.label, q2.label);
                        }
                    });
                } catch (Throwable e) { mains.clear(); clones.clear(); }
                ui.post(new Runnable() { @Override public void run() { if (seq == loadSeq) onLoaded(mains, clones); } });
            }
        }, "cb-apps").start();
    }

    static Bitmap bitmap(Drawable d, int s) {
        int sz = Math.max(1, s);
        Bitmap b = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        try { Canvas c = new Canvas(b); d.setBounds(0, 0, sz, sz); d.draw(c); } catch (Throwable e) { }
        return b;
    }

    /** Icon bản clone: getBadgedIcon + vòng viền gradient VIOLET→CYAN quanh icon + chấm tròn số bản góc dưới phải (vẽ trên luồng nền). */
    static Bitmap cloneBitmap(Drawable d, int s, int idx) {
        int sz = Math.max(1, s);
        Bitmap b = Bitmap.createBitmap(sz, sz, Bitmap.Config.ARGB_8888);
        try {
            Canvas c = new Canvas(b);
            float sw = Math.max(2f, sz * 0.065f);
            int pad = Math.max(2, Math.round(sz * 0.13f));
            d.setBounds(pad, pad, sz - pad, sz - pad);
            d.draw(c);

            // vòng viền gradient tím → xanh quanh icon
            Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG);
            ring.setStyle(Paint.Style.STROKE);
            ring.setStrokeWidth(sw);
            ring.setShader(new LinearGradient(0, 0, sz, sz, VIOLET, CYAN, Shader.TileMode.CLAMP));
            c.drawCircle(sz / 2f, sz / 2f, sz / 2f - sw / 2f - 0.5f, ring);

            // chấm tròn có số bản (1, 2…) góc dưới phải
            float r = Math.max(7f, sz * 0.19f);
            float bx = sz - r - 1f, by = sz - r - 1f;
            Paint bg = new Paint(Paint.ANTI_ALIAS_FLAG);
            bg.setShader(new LinearGradient(bx - r, by - r, bx + r, by + r, VIOLET, CYAN, Shader.TileMode.CLAMP));
            c.drawCircle(bx, by, r, bg);
            Paint rim = new Paint(Paint.ANTI_ALIAS_FLAG);
            rim.setStyle(Paint.Style.STROKE);
            rim.setStrokeWidth(Math.max(1f, sz * 0.025f));
            rim.setColor(0xEE0B1026);
            c.drawCircle(bx, by, r, rim);

            Paint tx = new Paint(Paint.ANTI_ALIAS_FLAG);
            tx.setColor(Color.WHITE);
            tx.setTypeface(Typeface.DEFAULT_BOLD);
            tx.setTextAlign(Paint.Align.CENTER);
            tx.setTextSize(r * 1.25f);
            Paint.FontMetrics fm = tx.getFontMetrics();
            float ty = by - (fm.ascent + fm.descent) / 2f;
            c.drawText(String.valueOf(idx), bx, ty, tx);
        } catch (Throwable e) { }
        return b;
    }

    void onLoaded(ArrayList<App> mains, ArrayList<App> clones) {
        if (mains.isEmpty() && clones.isEmpty()) return;          // lỗi tạm → giữ danh sách cũ, không xoá lưới
        lastLoad = android.os.SystemClock.elapsedRealtime();
        mainApps.clear(); mainApps.addAll(mains);
        cloneApps.clear(); cloneApps.addAll(clones);
        int topCount = rebuildOrdered();
        gridAd.setData(ordered, search == null ? "" : search.getText().toString());
        countLabel();
        if (!loadedOnce) {
            loadedOnce = true;
            if (grid != null) grid.animate().alpha(1f).setDuration(150).start();
        }
        try { android.util.Log.i("CBHome", "loaded apps=" + ordered.size() + " clones=" + cloneApps.size() + " top=" + topCount); } catch (Throwable e) { }
    }

    /** Xếp thứ tự: 1) FAV → 2) top2 (khách đưa lên đầu) → 3) bản clone → 4) còn lại A–Z. Trả về số app đang có trong top2. */
    int rebuildOrdered() {
        ordered.clear();
        HashSet<String> added = new HashSet<>();
        HashMap<String, App> byKey = new HashMap<>();
        for (App a : mainApps) byKey.put(a.key, a);
        for (App a : cloneApps) byKey.put(a.key, a);

        // 1. FAV (chỉ app người dùng chính)
        for (String p : FAV) {
            for (App a : mainApps) {
                if (a.pkg.equals(p) && added.add(a.key)) ordered.add(a);
            }
        }
        // 2. App khách tự "Đưa lên đầu" (key MỚI "top2", không đọc pins/dock cũ)
        ArrayList<String> topKeys = topKeys();
        int topCount = 0;
        for (String k : topKeys) {
            App a = byKey.get(k);
            if (a != null && added.add(a.key)) { ordered.add(a); topCount++; }
        }
        // 3. Các bản clone
        for (App a : cloneApps) {
            if (added.add(a.key)) ordered.add(a);
        }
        // 4. Phần còn lại A–Z (mainApps đã xếp Collator)
        for (App a : mainApps) {
            if (added.add(a.key)) ordered.add(a);
        }
        return topCount;
    }

    ArrayList<String> topKeys() {
        ArrayList<String> out = new ArrayList<>();
        String s = sp.getString(TOP_KEY, "");
        if (s != null) for (String k : s.split("\n")) if (k.length() > 2 && !out.contains(k)) out.add(k);
        return out;
    }

    void saveTopKeys(ArrayList<String> list) {
        StringBuilder sb = new StringBuilder();
        for (String k : list) sb.append(k).append('\n');
        sp.edit().putString(TOP_KEY, sb.toString()).apply();
    }

    void countLabel() {
        if (countTv == null || gridAd == null) return;
        int n = gridAd.getCount();
        boolean q = search != null && search.getText().length() > 0;
        countTv.setText(q
                ? (n == 0 ? t("Không có ứng dụng nào khớp", "No matching apps") : n + t(" kết quả", n == 1 ? " result" : " results"))
                : n + t(" ứng dụng", " apps"));
    }

    // ------------------------------------------------------------------ mở app & bản clone
    static Rect boundsOf(View v) {
        if (v == null || v.getWidth() <= 0 || v.getHeight() <= 0) return null;
        int[] loc = new int[2];
        v.getLocationOnScreen(loc);
        return new Rect(loc[0], loc[1], loc[0] + v.getWidth(), loc[1] + v.getHeight());
    }

    static Bundle scaleOpts(View v) {
        if (v == null || v.getWidth() <= 0 || v.getHeight() <= 0) return null;
        try { return ActivityOptions.makeScaleUpAnimation(v, 0, 0, v.getWidth(), v.getHeight()).toBundle(); } catch (Throwable e) { return null; }
    }

    void launch(App a, View v) {
        if (a == null) return;
        hideKeys();
        if (a.user != null) {
            warnLowRamForClone();
            launchClone(a, boundsOf(v), scaleOpts(v), true);
            return;
        }
        try {
            Intent i = new Intent(Intent.ACTION_MAIN);
            i.addCategory(Intent.CATEGORY_LAUNCHER);
            i.setComponent(a.cn());
            i.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
            Bundle opts = scaleOpts(v);
            if (opts != null) startActivity(i, opts); else startActivity(i);
            RamNote.opened(this, a.pkg);                          // 02/01 · #165
        } catch (Throwable e) {
            toast(t("Không mở được ứng dụng này", "Can't open this app"));
            loadApps();
        }
    }

    /** Trước khi mở bản clone: kiểm RAM; nếu totalMem < 5.5 GB và availMem < 1200 MB → toast dài rồi VẪN mở. */
    void warnLowRamForClone() {
        try {
            ActivityManager am = (ActivityManager) getSystemService(Context.ACTIVITY_SERVICE);
            if (am == null) return;
            ActivityManager.MemoryInfo mi = new ActivityManager.MemoryInfo();
            am.getMemoryInfo(mi);
            if (mi.totalMem > 0 && mi.totalMem < 5905580032L /* 5.5 GB */ && mi.availMem < 1200L * 1024L * 1024L) {
                long availMb = Math.max(0L, mi.availMem / (1024L * 1024L));
                String msg = t(
                        "Máy còn ít RAM (~" + availMb + " MB trống) — chạy 2 bản game cùng lúc dễ bị văng / mất hình. Đóng bản chính trước, hoặc nâng RAM lên 6GB+.",
                        "Low RAM (~" + availMb + " MB free) — running 2 game copies at once may crash / lose display. Close the main app first, or upgrade RAM to 6GB+.");
                Toast.makeText(this, msg, Toast.LENGTH_LONG).show();
            }
        } catch (Throwable e) { }
    }

    void launchClone(final App a, final Rect bounds, final Bundle opts, final boolean canRetry) {
        LauncherApps la = launcherApps != null ? launcherApps : (LauncherApps) getSystemService(Context.LAUNCHER_APPS_SERVICE);
        if (la == null) { toast(t("Không mở được bản clone", "Can't open clone")); return; }
        UserManager um = (UserManager) getSystemService(Context.USER_SERVICE);
        boolean quiet = false, isUnl = true;
        try { if (um != null) quiet = um.isQuietModeEnabled(a.user); } catch (Throwable e) { }
        try { if (um != null) isUnl = um.isUserUnlocked(a.user); } catch (Throwable e) { }
        if (quiet || !isUnl) {
            wakeAndRetryClone(a, um, bounds, opts, canRetry);
            return;
        }
        try {
            la.startMainActivity(a.cn(), a.user, bounds, opts);
        } catch (SecurityException | IllegalStateException e) {
            wakeAndRetryClone(a, um, bounds, opts, canRetry);
        } catch (Throwable e) {
            toast(t("Không mở được ứng dụng này", "Can't open this app"));
            loadApps();
        }
    }

    void wakeAndRetryClone(final App a, UserManager um, final Rect bounds, final Bundle opts, boolean canRetry) {
        if (Build.VERSION.SDK_INT >= 28 && um != null) {
            try { um.requestQuietModeEnabled(false, a.user); } catch (Throwable e) { }
        }
        toast(t("Bản clone đang khởi động — chờ vài giây rồi bấm lại", "Clone is starting — wait a few seconds and tap again"));
        if (canRetry) {
            ui.postDelayed(new Runnable() {
                @Override public void run() {
                    if (!isFinishing() && !isDestroyed()) launchClone(a, bounds, opts, false);
                }
            }, 3000);
        }
    }

    // ------------------------------------------------------------------ menu giữ lâu & tuỳ chọn
    void appMenu(final App a, final View anchor) {
        if (a == null) return;
        PopupMenu m = new PopupMenu(this, anchor);
        Menu mn = m.getMenu();
        final ArrayList<String> tops = topKeys();
        final boolean inTop = tops.contains(a.key);
        if (!isFav(a)) mn.add(0, 1, 0, inTop ? t("Bỏ khỏi đầu", "Remove from top") : t("Đưa lên đầu", "Move to top"));
        mn.add(0, 2, 0, t("Thông tin ứng dụng", "App info"));
        if (!a.system && (a.user == null || Build.VERSION.SDK_INT >= 26)) mn.add(0, 3, 0, t("Gỡ cài đặt", "Uninstall"));
        m.setOnMenuItemClickListener(new PopupMenu.OnMenuItemClickListener() {
            @Override public boolean onMenuItemClick(android.view.MenuItem it) {
                switch (it.getItemId()) {
                    case 1:
                        if (inTop) tops.remove(a.key); else tops.add(0, a.key);
                        saveTopKeys(tops);
                        rebuildOrdered();
                        gridAd.setData(ordered, search == null ? "" : search.getText().toString());
                        countLabel();
                        return true;
                    case 2:
                        try {
                            if (a.user != null && launcherApps != null) {
                                launcherApps.startAppDetailsActivity(a.cn(), a.user, boundsOf(anchor), null);
                            } else {
                                startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:" + a.pkg)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                            }
                        } catch (Throwable e) { toast(t("Không mở được", "Can't open")); }
                        return true;
                    case 3:
                        try {
                            Intent di = new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + a.pkg)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                            if (a.user != null && Build.VERSION.SDK_INT >= 26) di.putExtra(Intent.EXTRA_USER, a.user);
                            startActivity(di);
                        } catch (Throwable e) { toast(t("Không gỡ được", "Can't uninstall")); }
                        return true;
                    default: return false;
                }
            }
        });
        m.show();
    }

    void mainMenu(View anchor) {
        PopupMenu m = new PopupMenu(this, anchor);
        Menu mn = m.getMenu();
        mn.add(0, 1, 0, t("Tuỳ chỉnh màn hình chính", "Home settings"));
        mn.add(0, 2, 0, t("Cài đặt máy", "Device settings"));
        m.setOnMenuItemClickListener(new PopupMenu.OnMenuItemClickListener() {
            @Override public boolean onMenuItemClick(android.view.MenuItem it) {
                if (it.getItemId() == 1) settings();
                else if (it.getItemId() == 2) { try { startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); } catch (Throwable e) { } }
                return true;
            }
        });
        m.show();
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
                vi ? "Ngôn ngữ: Tiếng Việt  (bấm để đổi sang English)" : "Language: English  (tap for Tiếng Việt)",
        };
        new AlertDialog.Builder(this).setTitle(t("Tuỳ chỉnh màn hình chính", "Home settings")).setItems(items, new android.content.DialogInterface.OnClickListener() {
            @Override public void onClick(android.content.DialogInterface d, int which) {
                SharedPreferences.Editor e = sp.edit();
                if (which == 0) { e.putInt("scale", (sc + 1) % 4).commit(); reopenSettings = true; recreate(); return; }
                else if (which == 1) e.putInt("icon", (sp.getInt("icon", 1) + 1) % 3);
                else if (which == 2) { int c = sp.getInt("cols", 0); e.putInt("cols", c == 0 ? 4 : c >= 6 ? 0 : c + 1); }
                else if (which == 3) e.putBoolean("labels", !on("labels", true));
                else if (which == 4) { e.putString("lang", vi ? "en" : "vi").commit(); reopenSettings = true; recreate(); return; }
                e.apply();
                if (which == 1) loadApps();
                applyGrid(); settings();
            }
        }).setPositiveButton(t("Xong", "Done"), null).show();
    }

    boolean isDefaultHome() {
        try {
            Intent i = new Intent(Intent.ACTION_MAIN); i.addCategory(Intent.CATEGORY_HOME);
            ResolveInfo r = getPackageManager().resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY);
            return r != null && r.activityInfo != null && getPackageName().equals(r.activityInfo.packageName);
        } catch (Throwable e) { return true; }
    }

    void showBanner() { if (banner != null) banner.setVisibility(isDefaultHome() ? View.GONE : View.VISIBLE); }

    void openHomeSettings() {
        try { startActivity(new Intent(Settings.ACTION_HOME_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); }
        catch (Throwable e) { try { startActivity(new Intent(Settings.ACTION_SETTINGS).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)); } catch (Throwable e2) { } }
    }

    void hideKeys() {
        try { if (root != null) ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(root.getWindowToken(), 0); } catch (Throwable e) { }
    }

    // ------------------------------------------------------------------ 01/01 · #164 · khung tổng RAM (RAM thật + RAM ảo từ /proc/meminfo)
    static boolean isExynosHw(String hw) {
        if (hw == null) return false;
        String s = hw.toLowerCase(Locale.US);
        return s.startsWith("samsungexynos") || s.startsWith("exynos") || s.startsWith("s5e");
    }

    static boolean shouldShowRam(int cfg, String hw, long swapTotalKb) {
        if (cfg == 1) return true;
        if (cfg == 0) return false;
        return isExynosHw(hw) && swapTotalKb >= RAM_MIN_SWAP_KB;
    }

    /** 01/01 · #164 · tách /proc/meminfo → {MemTotal, MemFree, Cached, SwapTotal, SwapFree} (kB, thiếu = 0; không lẫn SwapCached). */
    static long[] memParse(String meminfo) {
        long[] out = new long[5];
        if (meminfo == null || meminfo.length() == 0) return out;
        int len = meminfo.length(), pos = 0;
        while (pos < len) {
            int nl = meminfo.indexOf('\n', pos);
            int end = nl < 0 ? len : nl;
            if (end > pos && meminfo.charAt(end - 1) == '\r') end--;
            int idx = -1, klen = 0;
            if (meminfo.startsWith("MemTotal:", pos)) { idx = 0; klen = 9; }
            else if (meminfo.startsWith("MemFree:", pos)) { idx = 1; klen = 8; }
            else if (meminfo.startsWith("Cached:", pos)) { idx = 2; klen = 7; }
            else if (meminfo.startsWith("SwapTotal:", pos)) { idx = 3; klen = 10; }
            else if (meminfo.startsWith("SwapFree:", pos)) { idx = 4; klen = 9; }
            if (idx >= 0) {
                int p = pos + klen;
                while (p < end && (meminfo.charAt(p) == ' ' || meminfo.charAt(p) == '\t')) p++;
                long v = 0L;
                boolean any = false;
                while (p < end) {
                    char ch = meminfo.charAt(p);
                    if (ch < '0' || ch > '9') break;
                    v = v * 10L + (ch - '0');
                    any = true;
                    p++;
                }
                if (any) out[idx] = v;
            }
            if (nl < 0) break;
            pos = nl + 1;
        }
        return out;
    }

    /** RAM thật danh nghĩa: số nhỏ nhất trong RAM_TIERS >= MemTotal (GiB). */
    static int ramRealGb(long memTotalKb) {
        if (memTotalKb <= 0L) return 0;
        double gib = memTotalKb / 1048576.0;
        for (int tier : RAM_TIERS) if (tier >= gib) return tier;
        return (int) Math.ceil(gib);
    }

    /** RAM ảo: làm tròn SwapTotal (GiB) tới số nguyên gần nhất. */
    static int ramVirtGb(long swapTotalKb) {
        if (swapTotalKb <= 0L) return 0;
        return (int) Math.round(swapTotalKb / 1048576.0);
    }

    /** Trống thật = MemFree + Cached (đúng cách CPU‑Z tính Available RAM). */
    static long ramFreeRealKb(long[] m) {
        if (m == null || m.length < 3) return 0L;
        long f = Math.max(0L, m[1]) + Math.max(0L, m[2]);
        return m[0] > 0L ? Math.min(m[0], f) : f;
    }

    static long ramFreeVirtKb(long[] m) {
        if (m == null || m.length < 5) return 0L;
        long f = Math.max(0L, m[4]);
        return m[3] > 0L ? Math.min(m[3], f) : 0L;
    }

    /** GB hiển thị = kB / 1048576, 1 chữ số lẻ (tiếng Việt dấu phẩy, tiếng Anh dấu chấm). */
    static String ramGb1(long kb, boolean vi) {
        long tenths = Math.round(Math.max(0L, kb) * 10.0 / 1048576.0);
        return (tenths / 10L) + (vi ? "," : ".") + (tenths % 10L);
    }

    static int ramFreePct(long[] m) {
        if (m == null || m.length < 5) return 0;
        long memTot = Math.max(0L, m[0]);
        long swapTot = ramVirtGb(m[3]) > 0 ? Math.max(0L, m[3]) : 0L;
        long tot = memTot + swapTot;
        if (tot <= 0L) return 0;
        long free = ramFreeRealKb(m) + (swapTot > 0L ? ramFreeVirtKb(m) : 0L);
        return Math.max(0, Math.min(100, (int) Math.round(free * 100.0 / tot)));
    }

    /** Trả về {tỉ lệ RAM thật đang dùng, tỉ lệ RAM ảo đang dùng} trên tổng (thật + ảo). */
    static float[] ramBarFracs(long[] m) {
        if (m == null || m.length < 5) return new float[]{0f, 0f};
        long memTot = Math.max(0L, m[0]);
        long swapTot = ramVirtGb(m[3]) > 0 ? Math.max(0L, m[3]) : 0L;
        long tot = memTot + swapTot;
        if (tot <= 0L) return new float[]{0f, 0f};
        long usedReal = Math.max(0L, memTot - ramFreeRealKb(m));
        long usedVirt = swapTot > 0L ? Math.max(0L, swapTot - ramFreeVirtKb(m)) : 0L;
        float rf = Math.max(0f, Math.min(1f, (float) usedReal / (float) tot));
        float vf = Math.max(0f, Math.min(1f - rf, (float) usedVirt / (float) tot));
        return new float[]{rf, vf};
    }

    /** Trả về {tiêu đề trái, mô tả giữa, phần trống phải, contentDescription đọc màn hình}. */
    static String[] ramLine(long[] m, boolean vi) {
        long memTot = m != null && m.length > 0 ? Math.max(0L, m[0]) : 0L;
        long swapTot = m != null && m.length > 3 ? Math.max(0L, m[3]) : 0L;
        int realGb = ramRealGb(memTot);
        int virtGb = ramVirtGb(swapTot);
        boolean hasVirt = virtGb > 0;
        int totGb = realGb + (hasVirt ? virtGb : 0);
        long freeKb = ramFreeRealKb(m) + (hasVirt ? ramFreeVirtKb(m) : 0L);
        String freeStr = ramGb1(freeKb, vi);
        String title = "RAM " + totGb + " GB";
        String sub = hasVirt
                ? (vi ? (realGb + " GB thật + " + virtGb + " GB ảo") : (realGb + " GB real + " + virtGb + " GB virtual"))
                : "";
        String free = vi ? ("trống " + freeStr + " GB") : (freeStr + " GB free");
        String desc = hasVirt
                ? (vi ? ("Bộ nhớ RAM " + totGb + " GB, gồm " + realGb + " GB thật và " + virtGb + " GB ảo, còn trống " + freeStr + " GB")
                      : ("Memory " + totGb + " GB RAM, " + realGb + " GB real and " + virtGb + " GB virtual, " + freeStr + " GB free"))
                : (vi ? ("Bộ nhớ RAM " + totGb + " GB, còn trống " + freeStr + " GB")
                      : ("Memory " + totGb + " GB RAM, " + freeStr + " GB free"));
        return new String[]{title, sub, free, desc};
    }

    /** Nội dung hộp thoại « Bộ nhớ RAM » khi chạm vào khung. */
    static String ramDialogText(long[] m, boolean vi) {
        long memTot = m != null && m.length > 0 ? Math.max(0L, m[0]) : 0L;
        long swapTot = m != null && m.length > 3 ? Math.max(0L, m[3]) : 0L;
        int realGb = ramRealGb(memTot);
        int virtGb = ramVirtGb(swapTot);
        boolean hasVirt = virtGb > 0;
        long freeReal = ramFreeRealKb(m);
        long freeVirt = hasVirt ? ramFreeVirtKb(m) : 0L;
        long freeTot = freeReal + freeVirt;
        int pct = ramFreePct(m);
        StringBuilder sb = new StringBuilder();
        if (vi) {
            sb.append("RAM thật: ").append(realGb).append(" GB (Android dùng được ").append(ramGb1(memTot, true))
              .append(" GB) · trống ").append(ramGb1(freeReal, true)).append(" GB\n");
            if (hasVirt) {
                sb.append("RAM ảo: ").append(virtGb).append(" GB · trống ").append(ramGb1(freeVirt, true)).append(" GB\n");
                sb.append("Tổng: ").append(realGb + virtGb).append(" GB · trống ").append(ramGb1(freeTot, true))
                  .append(" GB (").append(pct).append(" %)\n");
            } else {
                sb.append("Tổng: ").append(realGb).append(" GB · trống ").append(ramGb1(freeReal, true))
                  .append(" GB (").append(pct).append(" %)\n");
            }
            sb.append("\nRAM ảo là bộ nhớ nén và bộ nhớ trong của máy, dùng thay RAM khi mở nhiều app. CPU‑Z và các app kiểm tra phần cứng chỉ đếm RAM thật nên hiện số nhỏ hơn.");
        } else {
            sb.append("Real RAM: ").append(realGb).append(" GB (Android usable ").append(ramGb1(memTot, false))
              .append(" GB) · ").append(ramGb1(freeReal, false)).append(" GB free\n");
            if (hasVirt) {
                sb.append("Virtual RAM: ").append(virtGb).append(" GB · ").append(ramGb1(freeVirt, false)).append(" GB free\n");
                sb.append("Total: ").append(realGb + virtGb).append(" GB · ").append(ramGb1(freeTot, false))
                  .append(" GB free (").append(pct).append("%)\n");
            } else {
                sb.append("Total: ").append(realGb).append(" GB · ").append(ramGb1(freeReal, false))
                  .append(" GB free (").append(pct).append("%)\n");
            }
            sb.append("\nVirtual RAM is compressed memory and internal storage used as extra RAM when opening many apps. CPU‑Z and hardware info apps only count real RAM, so they show a smaller number.");
        }
        return sb.toString();
    }

    static long[] readMemInfo() {
        FileInputStream in = null;
        try {
            in = new FileInputStream("/proc/meminfo");
            byte[] buf = new byte[4096];
            StringBuilder sb = new StringBuilder(2048);
            int n;
            while ((n = in.read(buf)) > 0 && sb.length() < 32768) {
                sb.append(new String(buf, 0, n, "US-ASCII"));
            }
            return memParse(sb.toString());
        } catch (Throwable e) {
            return new long[5];
        } finally {
            if (in != null) try { in.close(); } catch (Throwable ignored) { }
        }
    }

    void buildRamCard() {
        ramCard = new LinearLayout(this);
        ramCard.setOrientation(LinearLayout.VERTICAL);
        ramCard.setPadding(px(14), px(8), px(14), px(8));
        GradientDrawable rbg = new GradientDrawable();
        rbg.setColor(0x22FFFFFF);
        rbg.setStroke(Math.max(1, px(1)), 0x33FFFFFF);
        rbg.setCornerRadius(px(18));
        GradientDrawable rmask = new GradientDrawable();
        rmask.setColor(Color.WHITE);
        rmask.setCornerRadius(px(18));
        ramCard.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33FFFFFF), rbg, rmask));
        ramCard.setClickable(true);
        ramCard.setFocusable(true);
        ramCard.setVisibility(View.GONE);
        ramCard.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { showRamDialog(); }
        });

        // hàng 1: 1 dòng không xuống dòng — phần giữa có weight=1 + ellipsize để không bao giờ đè / cắt phần trống bên phải
        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        row1.setGravity(Gravity.CENTER_VERTICAL);

        ramTitleTv = new TextView(this);
        ramTitleTv.setTextColor(Color.WHITE);
        ramTitleTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        ramTitleTv.setTypeface(Typeface.DEFAULT_BOLD);
        ramTitleTv.setSingleLine(true);
        ramTitleTv.setMaxLines(1);
        row1.addView(ramTitleTv, new LinearLayout.LayoutParams(-2, -2));

        ramSubTv = new TextView(this);
        ramSubTv.setTextColor(0xB3FFFFFF);
        ramSubTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        ramSubTv.setSingleLine(true);
        ramSubTv.setMaxLines(1);
        ramSubTv.setEllipsize(TextUtils.TruncateAt.END);
        LinearLayout.LayoutParams subLp = new LinearLayout.LayoutParams(0, -2, 1f);
        subLp.setMargins(px(6), 0, px(6), 0);
        row1.addView(ramSubTv, subLp);

        ramFreeTv = new TextView(this);
        ramFreeTv.setTextColor(0xFF8FE3FF);
        ramFreeTv.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        ramFreeTv.setTypeface(Typeface.DEFAULT_BOLD);
        ramFreeTv.setSingleLine(true);
        ramFreeTv.setMaxLines(1);
        ramFreeTv.setGravity(Gravity.END);
        row1.addView(ramFreeTv, new LinearLayout.LayoutParams(-2, -2));

        ramCard.addView(row1, new LinearLayout.LayoutParams(-1, -2));

        // hàng 2: thanh 5dp bo tròn tự vẽ
        ramBar = new RamBar(this);
        LinearLayout.LayoutParams barLp = new LinearLayout.LayoutParams(-1, px(5));
        barLp.setMargins(0, px(6), 0, 0);
        ramCard.addView(ramBar, barLp);
    }

    boolean isScreenOn() {
        try {
            PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
            return pm == null || pm.isInteractive();
        } catch (Throwable e) { return true; }
    }

    final Runnable ramPollTask = new Runnable() {
        @Override public void run() {
            if (!ramRunning || isFinishing() || isDestroyed()) return;
            final long[] m = readMemInfo();
            final boolean show = shouldShowRam(ramCfg, Build.HARDWARE, m[3]);
            ui.post(new Runnable() {
                @Override public void run() {
                    if (isFinishing() || isDestroyed() || ramCard == null) return;
                    if (!show) { ramCard.setVisibility(View.GONE); return; }
                    applyRam(m);
                }
            });
            if (ramRunning && ramBg != null && isScreenOn()) {
                ramBg.postDelayed(this, show ? 4000L : 20000L);
            }
        }
    };

    void startRamPoll() {
        if (ramCard == null) return;
        if (ramThread == null) {
            ramThread = new HandlerThread("cb-ram", android.os.Process.THREAD_PRIORITY_BACKGROUND);
            ramThread.start();
            ramBg = new Handler(ramThread.getLooper());
        }
        ramRunning = true;
        ramBg.removeCallbacks(ramPollTask);
        ramBg.post(ramPollTask);
    }

    void stopRamPoll() {
        ramRunning = false;
        if (ramBg != null) ramBg.removeCallbacks(ramPollTask);
    }

    void applyRam(long[] m) {
        lastMem = m;
        String[] parts = ramLine(m, vi);
        ramTitleTv.setText(parts[0]);
        ramSubTv.setText(parts[1]);
        ramFreeTv.setText(parts[2]);
        ramCard.setContentDescription(parts[3]);
        float[] f = ramBarFracs(m);
        ramBar.setFracs(f[0], f[1]);
        if (ramCard.getVisibility() != View.VISIBLE) ramCard.setVisibility(View.VISIBLE);
    }

    void showRamDialog() {
        if (lastMem == null || isFinishing() || isDestroyed()) return;
        if (ramDlg != null) { try { ramDlg.dismiss(); } catch (Throwable e) { } }
        ramDlg = new AlertDialog.Builder(this)
                .setTitle(t("Bộ nhớ RAM", "Memory (RAM)"))
                .setMessage(ramDialogText(lastMem, vi))
                .setPositiveButton(t("Đóng", "Close"), null)
                .show();
    }

    /** 01/01 · #164 · thanh RAM 5dp bo tròn: BLUE→CYAN (thật đang dùng) nối tiếp VIOLET (ảo đang dùng), không cấp phát trong onDraw. */
    static final class RamBar extends View {
        final Paint bgPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Paint realPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Paint virtPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        final RectF bgRect = new RectF();
        final RectF segRect = new RectF();
        final Path clipPath = new Path();
        float realFrac, virtFrac;
        float lastShaderW = -1f;

        RamBar(Context c) {
            super(c);
            bgPaint.setColor(0x26FFFFFF);
            realPaint.setColor(BLUE);
            virtPaint.setColor(VIOLET);
        }

        void setFracs(float rf, float vf) {
            realFrac = Math.max(0f, Math.min(1f, rf));
            virtFrac = Math.max(0f, Math.min(1f - realFrac, vf));
            updateShader(getWidth());
            invalidate();
        }

        void updateShader(int w) {
            if (w <= 0) return;
            float rw = Math.max(1f, w * realFrac);
            if (Math.abs(rw - lastShaderW) > 0.5f) {
                lastShaderW = rw;
                realPaint.setShader(new LinearGradient(0f, 0f, rw, 0f, BLUE, CYAN, Shader.TileMode.CLAMP));
            }
        }

        @Override protected void onSizeChanged(int w, int h, int oldw, int oldh) {
            super.onSizeChanged(w, h, oldw, oldh);
            bgRect.set(0f, 0f, w, h);
            float r = h * 0.5f;
            clipPath.reset();
            clipPath.addRoundRect(bgRect, r, r, Path.Direction.CW);
            lastShaderW = -1f;
            updateShader(w);
        }

        @Override protected void onDraw(Canvas c) {
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            float r = h * 0.5f;
            c.drawRoundRect(bgRect, r, r, bgPaint);
            float rw = w * realFrac;
            float vw = w * virtFrac;
            float tw = Math.min((float) w, rw + vw);
            if (tw <= 0.5f) return;
            c.save();
            c.clipPath(clipPath);
            if (vw > 0.5f) {
                segRect.set(0f, 0f, tw, h);
                c.drawRoundRect(segRect, r, r, virtPaint);
                if (rw > 0.5f) c.drawRect(0f, 0f, rw, h, realPaint);
            } else {
                segRect.set(0f, 0f, rw, h);
                c.drawRoundRect(segRect, r, r, realPaint);
            }
            c.restore();
        }
    }

    // ------------------------------------------------------------------ lưới (ô cố định chiều cao · tái dùng · co 0.93 khi chạm)
    final class GridAdapter extends BaseAdapter {
        final ArrayList<App> src = new ArrayList<>(), show = new ArrayList<>();
        void setData(List<App> next, String q) {
            src.clear();
            src.addAll(next);
            filter(q);
        }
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
        final ImageView iv;
        final TextView tv;
        Cell(Context c) {
            super(c);
            setOrientation(VERTICAL);
            setGravity(Gravity.CENTER_HORIZONTAL);
            setPadding(px(2), px(6), px(2), px(4));
            setLayoutParams(new AbsListView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, cellH));
            iv = new ImageView(c);
            iv.setScaleType(ImageView.ScaleType.FIT_CENTER);
            addView(iv, new LayoutParams(iconPx, iconPx));
            tv = new TextView(c);
            tv.setTextColor(Color.WHITE);
            tv.setTextSize(12);
            tv.setSingleLine(true);
            tv.setEllipsize(TextUtils.TruncateAt.END);
            tv.setGravity(Gravity.CENTER);
            tv.setShadowLayer(px(1.5f), 0, px(1), 0x88000000);
            tv.setPadding(px(2), px(5), px(2), 0);
            addView(tv, new LayoutParams(-1, -2));
            setOnTouchListener(new OnTouchListener() {
                @Override public boolean onTouch(View v, MotionEvent ev) {
                    int act = ev.getActionMasked();
                    if (act == MotionEvent.ACTION_DOWN) {
                        v.animate().scaleX(0.93f).scaleY(0.93f).setDuration(80).setInterpolator(DECEL).start();
                    } else if (act == MotionEvent.ACTION_UP || act == MotionEvent.ACTION_CANCEL) {
                        v.animate().scaleX(1f).scaleY(1f).setDuration(80).setInterpolator(DECEL).start();
                    }
                    return false;
                }
            });
        }
        void bind(App a) {
            animate().cancel();
            setScaleX(1f); setScaleY(1f);
            ViewGroup.LayoutParams clp = getLayoutParams();
            if (clp == null || clp.height != cellH) setLayoutParams(new AbsListView.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, cellH));
            LayoutParams lp = (LayoutParams) iv.getLayoutParams();
            if (lp == null || lp.width != iconPx) iv.setLayoutParams(new LayoutParams(iconPx, iconPx));
            iv.setImageBitmap(a.icon);
            tv.setText(a.label);
            tv.setVisibility(showLabels ? VISIBLE : GONE);
            setContentDescription(a.label);
        }
    }
}

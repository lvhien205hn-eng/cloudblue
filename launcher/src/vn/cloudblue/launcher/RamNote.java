package vn.cloudblue.launcher;

import android.app.AppOpsManager;
import android.app.usage.UsageEvents;
import android.app.usage.UsageStatsManager;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.PowerManager;
import android.os.Process;
import android.os.SystemClock;
import android.provider.Settings;
import android.text.TextUtils;
import android.util.DisplayMetrics;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/**
 * 02/01 · #165 · Khung nổi nhỏ ở đáy màn khi khách mở CPU‑Z hoặc app kiểm tra phần cứng,
 * ghi rõ tổng RAM (RAM thật + RAM ảo) của máy. Chỉ là ghi chú mang logo CloudBlue,
 * không can thiệp hay sửa số liệu app khác đọc được.
 */
final class RamNote {
    static final String[] CHECK = {
            "com.cpuid.cpu_z", "com.finalwire.aida64", "flar2.devcheck",
            "ru.andr7e.deviceinfohw", "com.ytheekshana.deviceinfo",
            "com.kgurgul.cpuinfo", "com.inkwired.droidinfo",
            "com.abs.cpu_z_advance", "com.toralabs.deviceinfo",
            "com.liuzh.deviceinfo"
    };
    static final String[] STORE = {
            "com.android.vending", "com.sec.android.app.samsungapps",
            "com.google.android.packageinstaller", "com.android.packageinstaller",
            "com.samsung.android.packageinstaller"
    };
    static final String TITLE = "CloudBlueRamNote";
    static final int SHOW = 1, HIDE = 2, STOP = 4;

    private static final Object LOCK = new Object();
    private static Context app;
    private static Handler ui;
    private static HandlerThread thread;
    private static Handler bg;
    private static volatile int gen;
    private static volatile boolean watching;
    private static volatile boolean shown;
    private static volatile boolean dismissed;
    private static volatile String guessedPkg;

    // chỉ dùng trên luồng nền (cb-note)
    private static long startMs;
    private static long lastActiveMs;
    private static long lastQueryWall;
    private static long lastMemMs;
    private static long[] lastMem;
    private static String curFg = "";
    private static String lastShownPkg = "";
    private static int toastCount;
    private static long lastToastMs;

    // chỉ dùng trên luồng UI
    private static LinearLayout box;
    private static TextView titleTv, subTv, hintTv, closeBtn;
    private static boolean loggedShown;

    private RamNote() { }

    // ------------------------------------------------------------------ hàm thuần (không đụng Android)
    static boolean isCheck(String pkg, String extra) {
        if (pkg == null || pkg.length() == 0) return false;
        for (String c : CHECK) {
            if (pkg.equals(c)) return true;
        }
        if (extra != null && extra.length() > 0) {
            int len = extra.length(), i = 0;
            while (i < len) {
                while (i < len && isSep(extra.charAt(i))) i++;
                int start = i;
                while (i < len && !isSep(extra.charAt(i))) i++;
                if (i > start && pkg.length() == (i - start) && extra.regionMatches(start, pkg, 0, pkg.length())) {
                    return true;
                }
            }
        }
        return false;
    }

    private static boolean isSep(char c) {
        return c == ',' || c == ' ' || c == '\t' || c == '\n' || c == '\r';
    }

    static boolean isStore(String pkg) {
        if (pkg == null || pkg.length() == 0) return false;
        for (String s : STORE) {
            if (pkg.equals(s)) return true;
        }
        return false;
    }

    static long realMb(long memTotalKb) {
        return memTotalKb <= 0L ? 0L : (memTotalKb / 1024L);
    }

    static long virtMb(long swapTotalKb) {
        return swapTotalKb <= 0L ? 0L : Math.round(swapTotalKb / 1024.0);
    }

    static String num(long n, boolean vi) {
        if (n <= 0L) return "0";
        String s = Long.toString(n);
        int len = s.length();
        if (len <= 3) return s;
        char sep = vi ? '.' : ',';
        StringBuilder sb = new StringBuilder(len + len / 3);
        int head = len % 3;
        if (head == 0) head = 3;
        sb.append(s, 0, head);
        for (int i = head; i < len; i += 3) {
            sb.append(sep).append(s, i, i + 3);
        }
        return sb.toString();
    }

    private static long freeRealKb(long[] m) {
        if (m == null || m.length < 3) return 0L;
        long f = Math.max(0L, m[1]) + Math.max(0L, m[2]);
        return m[0] > 0L ? Math.min(m[0], f) : f;
    }

    private static long freeVirtKb(long[] m) {
        if (m == null || m.length < 5) return 0L;
        long f = Math.max(0L, m[4]);
        return m[3] > 0L ? Math.min(m[3], f) : 0L;
    }

    static String[] lines(long[] m, String pkg, boolean vi) {
        long memTot = (m != null && m.length > 0) ? Math.max(0L, m[0]) : 0L;
        long swapTot = (m != null && m.length > 3) ? Math.max(0L, m[3]) : 0L;
        long real = realMb(memTot);
        long virt = virtMb(swapTot);
        boolean hasVirt = virt >= 512L;
        long freeReal = freeRealKb(m) / 1024L;
        long freeVirt = hasVirt ? (freeVirtKb(m) / 1024L) : 0L;

        String title, sub, hint;
        if (hasVirt) {
            long tot = real + virt;
            long free = freeReal + freeVirt;
            title = "RAM " + num(tot, vi) + " MB";
            sub = vi
                    ? (num(real, true) + " MB thật + " + num(virt, true) + " MB ảo")
                    : (num(real, false) + " MB real + " + num(virt, false) + " MB virtual");
            if ("com.cpuid.cpu_z".equals(pkg)) {
                hint = vi
                        ? ("CPU\u2011Z chỉ đếm RAM thật · đang trống " + num(free, true) + " MB")
                        : ("CPU\u2011Z counts real RAM only · " + num(free, false) + " MB free");
            } else {
                hint = vi
                        ? ("Đang trống " + num(free, true) + " MB (thật " + num(freeReal, true) + " + ảo " + num(freeVirt, true) + ")")
                        : (num(free, false) + " MB free (" + num(freeReal, false) + " real + " + num(freeVirt, false) + " virtual)");
            }
        } else {
            title = "RAM " + num(real, vi) + " MB";
            sub = "";
            hint = vi
                    ? ("Đang trống " + num(freeReal, true) + " MB")
                    : (num(freeReal, false) + " MB free");
        }
        String desc = sub.length() > 0 ? (title + ". " + sub + ". " + hint) : (title + ". " + hint);
        return new String[]{title, sub, hint, desc};
    }

    static int step(String fg, String extra, boolean shown, boolean dismissed, long idleMs, long totalMs) {
        if (isCheck(fg, extra)) {
            return dismissed ? (shown ? HIDE : 0) : SHOW;
        }
        if (isStore(fg)) {
            return (shown ? HIDE : 0) | (totalMs > 30L * 60000L ? STOP : 0);
        }
        return (shown ? HIDE : 0) | (idleMs > 12000L ? STOP : 0);
    }

    // ------------------------------------------------------------------ phần Android
    private static Handler uiHandler() {
        if (ui == null) ui = new Handler(Looper.getMainLooper());
        return ui;
    }

    private static boolean canStartFast(SharedPreferences sp) {
        if (sp == null) return false;
        if (sp.getInt("note", 1) == 0) return false;
        int ramCfg = sp.getInt("ram", -1);
        if (ramCfg == 0) return false;
        if (ramCfg == -1 && !Home.isExynosHw(Build.HARDWARE)) return false;
        return true;
    }

    static void opened(Context c, String pkg) {
        try {
            if (c == null || pkg == null || pkg.length() == 0) return;
            Context ap = c.getApplicationContext();
            if (ap == null) return;
            SharedPreferences sp = ap.getSharedPreferences(Home.PREF, Context.MODE_PRIVATE);
            if (!canStartFast(sp)) return;
            String extra = sp.getString("note_pkgs", "");
            if (!isCheck(pkg, extra)) return;
            startInternal(ap, pkg, 700L, true);
        } catch (Throwable e) { }
    }

    static void watch(Context c) {
        try {
            if (c == null) return;
            Context ap = c.getApplicationContext();
            if (ap == null) return;
            SharedPreferences sp = ap.getSharedPreferences(Home.PREF, Context.MODE_PRIVATE);
            if (!canStartFast(sp)) return;
            startInternal(ap, null, 700L, false);
        } catch (Throwable e) { }
    }

    private static void startInternal(Context ap, String guess, long firstDelay, boolean restart) {
        final int myGen;
        final Handler h;
        synchronized (LOCK) {
            app = ap;
            if (watching && !restart) return;
            if (thread != null) {
                try { if (bg != null) bg.removeCallbacksAndMessages(null); } catch (Throwable e) { }
                try { thread.quitSafely(); } catch (Throwable e) { }
                thread = null;
                bg = null;
            }
            myGen = ++gen;
            watching = true;
            dismissed = false;
            guessedPkg = guess;
            HandlerThread ht = new HandlerThread("cb-note", Process.THREAD_PRIORITY_BACKGROUND);
            ht.start();
            thread = ht;
            h = new Handler(ht.getLooper());
            bg = h;
        }
        final String initGuess = guess;
        h.postDelayed(new Runnable() {
            boolean first = true;

            @Override public void run() {
                if (myGen != gen) return;
                try {
                    if (first) {
                        first = false;
                        long now = SystemClock.elapsedRealtime();
                        startMs = now;
                        lastActiveMs = now;
                        lastQueryWall = 0L;
                        lastMemMs = 0L;
                        lastMem = null;
                        curFg = initGuess != null ? initGuess : "";
                        lastShownPkg = "";
                        toastCount = 0;
                        lastToastMs = 0L;
                    }
                    long delay = tickBg(myGen);
                    if (delay > 0L && myGen == gen) {
                        h.postDelayed(this, delay);
                    }
                } catch (Throwable e) {
                    stopBg(myGen);
                }
            }
        }, firstDelay);
    }

    static void stop() {
        try {
            synchronized (LOCK) {
                gen++;
                watching = false;
                dismissed = false;
                guessedPkg = null;
                if (bg != null) {
                    try { bg.removeCallbacksAndMessages(null); } catch (Throwable e) { }
                    bg = null;
                }
                if (thread != null) {
                    try { thread.quitSafely(); } catch (Throwable e) { }
                    thread = null;
                }
            }
            Runnable r = new Runnable() {
                @Override public void run() {
                    removeOverlayUi();
                }
            };
            if (Looper.myLooper() == Looper.getMainLooper()) {
                r.run();
            } else {
                uiHandler().post(r);
            }
        } catch (Throwable e) { }
    }

    private static void stopBg(int myGen) {
        synchronized (LOCK) {
            if (myGen != gen) return;
            gen++;
            watching = false;
            guessedPkg = null;
            if (bg != null) {
                try { bg.removeCallbacksAndMessages(null); } catch (Throwable e) { }
                bg = null;
            }
            if (thread != null) {
                try { thread.quitSafely(); } catch (Throwable e) { }
                thread = null;
            }
        }
        uiHandler().post(new Runnable() {
            @Override public void run() {
                removeOverlayUi();
            }
        });
    }

    private static boolean screenOn(Context c) {
        try {
            PowerManager pm = (PowerManager) c.getSystemService(Context.POWER_SERVICE);
            return pm == null || pm.isInteractive();
        } catch (Throwable e) { return true; }
    }

    private static boolean hasUsageAccess(Context c) {
        try {
            AppOpsManager aom = (AppOpsManager) c.getSystemService(Context.APP_OPS_SERVICE);
            if (aom != null) {
                int mode = aom.checkOpNoThrow("android:get_usage_stats", Process.myUid(), c.getPackageName());
                if (mode == AppOpsManager.MODE_ALLOWED) return true;
            }
            if (c.checkSelfPermission("android.permission.PACKAGE_USAGE_STATS") == PackageManager.PERMISSION_GRANTED) {
                return true;
            }
        } catch (Throwable e) { }
        return false;
    }

    private static String queryFg(Context c, long totalMs) {
        if (hasUsageAccess(c)) {
            try {
                UsageStatsManager usm = (UsageStatsManager) c.getSystemService(Context.USAGE_STATS_SERVICE);
                if (usm != null) {
                    long wallNow = System.currentTimeMillis();
                    long begin = lastQueryWall == 0L ? Math.max(0L, wallNow - 60000L) : Math.max(0L, lastQueryWall - 2000L);
                    long end = wallNow + 1000L;
                    UsageEvents evs = usm.queryEvents(begin, end);
                    lastQueryWall = wallNow;
                    if (evs != null) {
                        UsageEvents.Event ev = new UsageEvents.Event();
                        String found = null;
                        while (evs.hasNextEvent()) {
                            evs.getNextEvent(ev);
                            if (ev.getEventType() == 1 /* MOVE_TO_FOREGROUND / ACTIVITY_RESUMED */) {
                                String p = ev.getPackageName();
                                if (p != null && p.length() > 0) found = p;
                            }
                        }
                        if (found != null) curFg = found;
                        return curFg;
                    }
                }
            } catch (Throwable e) { /* rơi xuống nhánh không có quyền */ }
        }
        String g = guessedPkg;
        if (g != null && g.length() > 0 && totalMs <= 60000L) {
            return g;
        }
        return null; // báo hiệu không có quyền / hết hạn đoán → STOP + HIDE
    }

    /** Chạy 1 nhịp trên luồng nền; trả về số ms chờ nhịp kế tiếp, hoặc <= 0 nếu dừng. */
    private static long tickBg(final int myGen) {
        final Context ap = app;
        if (ap == null || myGen != gen) return 0L;

        SharedPreferences sp = ap.getSharedPreferences(Home.PREF, Context.MODE_PRIVATE);
        if (sp.getInt("note", 1) == 0) {
            stopBg(myGen);
            return 0L;
        }
        int ramCfg = sp.getInt("ram", -1);
        long now = SystemClock.elapsedRealtime();
        if (lastMem == null || now - lastMemMs >= 3000L) {
            lastMem = Home.readMemInfo();
            lastMemMs = now;
        }
        if (!Home.shouldShowRam(ramCfg, Build.HARDWARE, lastMem[3])) {
            stopBg(myGen);
            return 0L;
        }

        String extra = sp.getString("note_pkgs", "");
        long totalMs = Math.max(0L, now - startMs);
        if (!screenOn(ap)) {
            // 02/01 · #165 · màn tắt: không hỏi app đang mở; đang ở app kiểm tra / cửa hàng thì giữ, còn lại quá 12 giây thì dừng hẳn
            boolean keep = isCheck(curFg, extra) || (isStore(curFg) && totalMs <= 30L * 60000L);
            if (keep) {
                lastActiveMs = now;
            } else if (now - lastActiveMs > 12000L) {
                stopBg(myGen);
                return 0L;
            }
            return 10000L;
        }
        String fg = queryFg(ap, totalMs);
        if (fg == null) {
            stopBg(myGen);
            return 0L;
        }

        boolean chk = isCheck(fg, extra);
        boolean st = !chk && isStore(fg);
        if (chk || st) {
            lastActiveMs = now;
        }
        if (!chk) {
            dismissed = false;
            toastCount = 0;
        }
        long idleMs = Math.max(0L, now - lastActiveMs);
        int act = step(fg, extra, shown, dismissed, idleMs, totalMs);

        if ((act & STOP) != 0) {
            stopBg(myGen);
            return 0L;
        }

        if ((act & HIDE) != 0) {
            lastShownPkg = "";
            uiHandler().post(new Runnable() {
                @Override public void run() {
                    if (myGen != gen) return;
                    removeOverlayUi();
                }
            });
        } else if ((act & SHOW) != 0) {
            final boolean vi = Home.isVi(sp);
            final String pkg = fg;
            final String[] parts = lines(lastMem, pkg, vi);
            boolean canOverlay = false;
            try { canOverlay = Settings.canDrawOverlays(ap); } catch (Throwable e) { }
            if (canOverlay) {
                lastShownPkg = pkg;
                uiHandler().post(new Runnable() {
                    @Override public void run() {
                        if (myGen != gen || dismissed) return;
                        if (!showOrUpdateOverlayUi(ap, pkg, parts, vi)) {
                            maybeToastUi(ap, parts);
                        }
                    }
                });
            } else {
                if (toastCount < 2 && (lastToastMs == 0L || now - lastToastMs >= 3600L)) {
                    toastCount++;
                    lastToastMs = now;
                    uiHandler().post(new Runnable() {
                        @Override public void run() {
                            if (myGen != gen || dismissed) return;
                            try {
                                String msg = parts[1].length() > 0 ? (parts[0] + "\n" + parts[1]) : parts[0];
                                Toast.makeText(ap, msg, Toast.LENGTH_LONG).show();
                            } catch (Throwable e) { }
                        }
                    });
                }
            }
        }

        if (chk || shown) return 1000L;
        if (st) return 2000L;
        return 1000L;
    }

    private static void maybeToastUi(Context ap, String[] parts) {
        long now = SystemClock.elapsedRealtime();
        if (toastCount < 2 && (lastToastMs == 0L || now - lastToastMs >= 3600L)) {
            toastCount++;
            lastToastMs = now;
            try {
                String msg = parts[1].length() > 0 ? (parts[0] + "\n" + parts[1]) : parts[0];
                Toast.makeText(ap, msg, Toast.LENGTH_LONG).show();
            } catch (Throwable e) { }
        }
    }

    private static int dp(DisplayMetrics dm, float v) {
        return Math.round(v * dm.density);
    }

    private static boolean showOrUpdateOverlayUi(Context ap, String pkg, String[] parts, boolean vi) {
        try {
            if (box != null) {
                bindOverlayUi(parts, vi);
                return true;
            }
            WindowManager wm = (WindowManager) ap.getSystemService(Context.WINDOW_SERVICE);
            if (wm == null) return false;
            DisplayMetrics dm = ap.getResources().getDisplayMetrics();

            LinearLayout root = new LinearLayout(ap);
            root.setOrientation(LinearLayout.HORIZONTAL);
            root.setGravity(Gravity.CENTER_VERTICAL);
            root.setPadding(dp(dm, 14), dp(dm, 10), dp(dm, 6), dp(dm, 10));
            GradientDrawable bgd = new GradientDrawable(
                    GradientDrawable.Orientation.TL_BR,
                    new int[]{0xF50B1A3F, 0xF5102C6B});
            bgd.setCornerRadius(dp(dm, 18));
            bgd.setStroke(Math.max(1, dp(dm, 1)), 0x6628C7FA);
            root.setBackground(bgd);
            root.setElevation(10f * dm.density);

            ImageView iv = new ImageView(ap);
            iv.setScaleType(ImageView.ScaleType.FIT_CENTER);
            try {
                Drawable icon = ap.getPackageManager().getApplicationIcon(ap.getPackageName());
                if (icon != null) iv.setImageDrawable(icon);
            } catch (Throwable e) { }
            int isz = dp(dm, 34);
            LinearLayout.LayoutParams ilp = new LinearLayout.LayoutParams(isz, isz);
            ilp.setMargins(0, 0, dp(dm, 10), 0);
            root.addView(iv, ilp);

            LinearLayout col = new LinearLayout(ap);
            col.setOrientation(LinearLayout.VERTICAL);

            TextView t1 = new TextView(ap);
            t1.setTextColor(Color.WHITE);
            t1.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17f);
            t1.setTypeface(Typeface.DEFAULT_BOLD);
            t1.setSingleLine(true);
            t1.setEllipsize(TextUtils.TruncateAt.END);
            col.addView(t1, new LinearLayout.LayoutParams(-1, -2));

            TextView t2 = new TextView(ap);
            t2.setTextColor(0xFF8FE3FF);
            t2.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13.5f);
            t2.setTypeface(Typeface.DEFAULT_BOLD);
            t2.setSingleLine(true);
            t2.setEllipsize(TextUtils.TruncateAt.END);
            col.addView(t2, new LinearLayout.LayoutParams(-1, -2));

            TextView t3 = new TextView(ap);
            t3.setTextColor(0xB3FFFFFF);
            t3.setTextSize(TypedValue.COMPLEX_UNIT_SP, 11.5f);
            t3.setMaxLines(2);
            t3.setEllipsize(TextUtils.TruncateAt.END);
            col.addView(t3, new LinearLayout.LayoutParams(-1, -2));

            root.addView(col, new LinearLayout.LayoutParams(0, -2, 1f));

            TextView cls = new TextView(ap);
            cls.setText("✕");
            cls.setTextColor(0xCCFFFFFF);
            cls.setTextSize(TypedValue.COMPLEX_UNIT_SP, 16f);
            cls.setGravity(Gravity.CENTER);
            cls.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) {
                    dismissed = true;
                    removeOverlayUi();
                }
            });
            int csz = dp(dm, 40);
            root.addView(cls, new LinearLayout.LayoutParams(csz, csz));

            box = root;
            titleTv = t1;
            subTv = t2;
            hintTv = t3;
            closeBtn = cls;
            bindOverlayUi(parts, vi);

            int width = Math.min(Math.max(dp(dm, 200), dm.widthPixels - dp(dm, 24)), dp(dm, 400));
            int type = Build.VERSION.SDK_INT >= 26
                    ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                    : WindowManager.LayoutParams.TYPE_PHONE;
            WindowManager.LayoutParams lp = new WindowManager.LayoutParams(
                    width,
                    WindowManager.LayoutParams.WRAP_CONTENT,
                    type,
                    WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                    PixelFormat.TRANSLUCENT);
            lp.gravity = Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL;
            lp.y = dp(dm, 20);
            lp.setTitle(TITLE);

            root.setAlpha(0f);
            root.setTranslationY(12f * dm.density);
            wm.addView(root, lp);
            root.animate().alpha(1f).translationY(0f).setDuration(180L).start();

            shown = true;
            if (!loggedShown) {
                loggedShown = true;
                try { Log.i("CBHome", "note show " + pkg); } catch (Throwable e) { }
            }
            return true;
        } catch (Throwable e) {
            box = null;
            titleTv = subTv = hintTv = closeBtn = null;
            shown = false;
            return false;
        }
    }

    private static void bindOverlayUi(String[] parts, boolean vi) {
        if (box == null || parts == null || parts.length < 4) return;
        titleTv.setText(parts[0]);
        if (parts[1].length() > 0) {
            subTv.setText(parts[1]);
            subTv.setVisibility(View.VISIBLE);
        } else {
            subTv.setText("");
            subTv.setVisibility(View.GONE);
        }
        hintTv.setText(parts[2]);
        box.setContentDescription(parts[3]);
        closeBtn.setContentDescription(vi ? "Đóng" : "Close");
    }

    private static void removeOverlayUi() {
        LinearLayout v = box;
        box = null;
        titleTv = subTv = hintTv = closeBtn = null;
        shown = false;
        if (v != null) {
            try { v.animate().cancel(); } catch (Throwable e) { }
            try {
                Context ap = app;
                if (ap != null) {
                    WindowManager wm = (WindowManager) ap.getSystemService(Context.WINDOW_SERVICE);
                    if (wm != null) wm.removeViewImmediate(v);
                }
            } catch (Throwable e) { }
        }
        if (loggedShown) {
            loggedShown = false;
            try { Log.i("CBHome", "note hide"); } catch (Throwable e) { }
        }
    }
}

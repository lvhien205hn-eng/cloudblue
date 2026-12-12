package shop.blueroblox.app;

import android.app.Activity;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.text.Editable;
import android.text.InputType;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;

/**
 * 12/12a · VTX2 (#109 · SPEC 2.7): NGĂN KÉO Công cụ của màn điều khiển — thay bảng lưới cũ khi dùng giao diện mới
 * (giao diện cũ vẫn giữ bảng lưới, xem ControlActivity.tools()).
 * - Trượt từ phải (~82% bề rộng, tối đa 420dp) + lớp nền mờ: ViewPropertyAnimator + withLayer() + Ui.EASE;
 *   khách tắt hoạt ảnh (Ui.motion) → hiện / ẩn ngay.
 * - Ô "Tìm công cụ…" so bỏ dấu (Home.fold: "xoay" khớp "Xoay màn") · KHÔNG tự focus.
 * - Hàng "Hay dùng": 4 khoá dùng gần nhất (SharedPreferences "control", máy PC và điện thoại nhớ riêng).
 * - Nhóm có nhãn (GROUPS) · mỗi dòng: biểu tượng + tên + Bật/Tắt nếu là công tắc.
 * Không có AndroidX: FrameLayout tự làm, gắn vào android.R.id.content (đè cả dải trên lẫn thanh dưới, chạm không lọt xuống hình).
 */
final class ToolDrawer {
    static final String[][] GROUPS = {
            {"Màn hình", "Screen"}, {"Âm thanh", "Audio"}, {"Bàn phím & chữ", "Keyboard & text"}, {"Tệp & ứng dụng", "Files & apps"},
            {"Cửa sổ / Tab", "Windows / Tabs"}, {"Máy", "Machine"}, {"Kết nối", "Connection"}, {"Tự động (macro)", "Automation (macro)"}};
    static final int G_SCREEN = 0, G_AUDIO = 1, G_TEXT = 2, G_FILES = 3, G_WIN = 4, G_MACH = 5, G_NET = 6, G_AUTO = 7;
    static final int RECENT_MAX = 4;

    /** 1 công cụ — key: khoá ổn định (lọc ẩn/hiện · Hay dùng · bài kiểm) · on: trạng thái công tắc (null = nút thường). */
    static final class Tool {
        final String key, icon, label;
        final int group;
        final Boolean on;
        final Runnable run;
        Tool(String key, String icon, String label, int group, Boolean on, Runnable run) {
            this.key = key; this.icon = icon; this.label = label; this.group = group; this.on = on; this.run = run;
        }
        /** Nhãn trong ngăn kéo: công tắc bỏ đuôi ": BẬT / TẮT" của bảng cũ (trạng thái hiện ở chip bên phải). */
        String name() {
            int c = label.lastIndexOf(':');
            return on != null && c > 0 ? label.substring(0, c).trim() : label;
        }
    }

    interface Host {
        /** Danh sách ĐÃ LỌC theo loại máy (gọi lại mỗi lần vẽ → nhãn / trạng thái công tắc luôn mới). */
        List<Tool> tools();
        /** Tên máy đang điều khiển (dòng nhỏ dưới chữ "Công cụ"). */
        String title();
        /** Máy PC (VPS GPU / VPS ảo hoá) → "Hay dùng" nhớ riêng. */
        boolean pc();
    }

    private final Activity a;
    private final SharedPreferences pref;
    private final Host host;
    private FrameLayout root;          // null = đang đóng
    private View scrim;
    private LinearLayout panel, list;
    private EditText search;

    ToolDrawer(Activity a, SharedPreferences pref, Host host) {
        this.a = a;
        this.pref = pref;
        this.host = host;
    }

    boolean isOpen() { return root != null; }

    /** Khách đang gõ ô tìm → màn điều khiển không giành / tắt bàn phím. */
    boolean searching() { return root != null && search != null && search.hasFocus(); }

    void open() {
        if (root != null || a.isFinishing()) return;
        ViewGroup content = a.findViewById(android.R.id.content);
        if (content == null) return;
        int sw = content.getWidth() > 0 ? content.getWidth() : a.getResources().getDisplayMetrics().widthPixels;
        final int pw0 = panelWidth(sw);
        final LinearLayout pn = Ui.col(a, 0);
        final FrameLayout r = new FrameLayout(a) {
            @Override protected void onMeasure(int ws, int hs) {          // xoay điện thoại khi đang mở → rộng lại đúng 82%
                ViewGroup.LayoutParams lp = pn.getLayoutParams();
                int pw = panelWidth(MeasureSpec.getSize(ws));
                if (lp != null && lp.width != pw) lp.width = pw;
                super.onMeasure(ws, hs);
            }
        };
        r.setClickable(true);
        View sc = new View(a);
        sc.setBackgroundColor(Color.argb(Ui.LIGHT ? 96 : 140, 0, 0, 0));
        sc.setClickable(true);
        sc.setContentDescription(Ui.L("Đóng công cụ", "Close tools"));
        sc.setOnClickListener(v -> close());
        r.addView(sc, new FrameLayout.LayoutParams(-1, -1));

        float rd = Ui.dp(22);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Ui.BG);
        bg.setCornerRadii(new float[]{rd, rd, 0, 0, 0, 0, rd, rd});
        pn.setBackground(bg);
        pn.setElevation(Ui.dp(18));
        pn.setClickable(true);                                            // chạm chỗ trống của ngăn kéo không lọt xuống hình máy
        pn.setPadding(0, 0, 0, Ui.dp(6));

        LinearLayout head = Ui.row(a, 8);
        head.setGravity(Gravity.CENTER_VERTICAL);
        head.setPadding(Ui.dp(18), Ui.dp(14), Ui.dp(8), Ui.dp(6));
        LinearLayout ht = Ui.col(a, 1);
        TextView h1 = Ui.text(a, Ui.L("Công cụ", "Tools"), 19, Ui.FG, true);
        h1.setTypeface(Ui.font(Ui.W800));
        ht.addView(h1);
        String nm = host.title();
        if (nm != null && !nm.trim().isEmpty() && !"…".equals(nm.trim())) {
            TextView sub = Ui.text(a, nm.trim(), 12, Ui.MUTED, false);
            sub.setSingleLine(true);
            sub.setEllipsize(TextUtils.TruncateAt.END);
            ht.addView(sub);
        }
        head.addView(ht, Ui.weight(1));
        TextView x = Ui.text(a, "✕", 18, Ui.MUTED, false);
        x.setGravity(Gravity.CENTER);
        x.setContentDescription(Ui.L("Đóng", "Close"));
        Ui.ripple(x, Color.TRANSPARENT, 99, 0);
        x.setClickable(true);
        x.setOnClickListener(v -> close());
        head.addView(x, new LinearLayout.LayoutParams(Ui.dp(44), Ui.dp(44)));
        pn.addView(head, Ui.fill());

        final EditText s = Ui.input(a, "🔍  " + Ui.L("Tìm công cụ…", "Search tools…"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        s.setImeOptions(EditorInfo.IME_ACTION_SEARCH | EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN);
        s.setMinHeight(Ui.dp(44));
        s.setPadding(Ui.dp(14), Ui.dp(9), Ui.dp(14), Ui.dp(9));
        s.setOnEditorActionListener((v, act, e) -> { hideIme(); return true; });
        s.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence c, int st, int n, int af) { }
            @Override public void onTextChanged(CharSequence c, int st, int bf, int n) { }
            @Override public void afterTextChanged(Editable e) { if (root == r) render(); }
        });
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(-1, -2);
        slp.setMargins(Ui.dp(14), Ui.dp(2), Ui.dp(14), Ui.dp(6));
        pn.addView(s, slp);

        ScrollView sv = new ScrollView(a);
        sv.setFillViewport(true);
        sv.setVerticalScrollBarEnabled(false);
        LinearLayout ls = Ui.col(a, 0);
        ls.setPadding(Ui.dp(6), 0, Ui.dp(6), Ui.dp(10));
        sv.addView(ls, new FrameLayout.LayoutParams(-1, -2));
        pn.addView(sv, new LinearLayout.LayoutParams(-1, 0, 1));

        r.addView(pn, new FrameLayout.LayoutParams(pw0, -1, Gravity.END));
        Ui.insets(pn, true, true);                                        // chừa thanh trạng thái / điều hướng / tai thỏ

        root = r; scrim = sc; panel = pn; list = ls; search = s;
        render();
        content.addView(r, new FrameLayout.LayoutParams(-1, -1));
        pn.requestApplyInsets();                                          // đã gắn vào cửa sổ → nhận lại phần chừa thanh hệ thống
        if (Ui.motion(a)) {
            sc.setAlpha(0f);
            pn.setTranslationX(pw0);
            sc.animate().alpha(1f).setDuration(200).setInterpolator(Ui.EASE).start();
            pn.animate().translationX(0f).setDuration(220).setInterpolator(Ui.EASE).withLayer().start();
        }
    }

    void close() { close(true); }

    void close(boolean anim) {
        final FrameLayout r = root;
        if (r == null) return;
        hideIme();
        if (search != null) search.clearFocus();
        root = null;
        final View sc = scrim, pn = panel;
        if (anim && Ui.motion(a) && pn != null && sc != null) {
            r.setClickable(false);
            sc.setClickable(false);
            sc.animate().alpha(0f).setDuration(180).setInterpolator(Ui.EASE).start();
            pn.animate().translationX(Math.max(pn.getWidth(), Ui.dp(200))).setDuration(200).setInterpolator(Ui.EASE).withLayer()
                    .withEndAction(() -> detach(r)).start();
        } else detach(r);
    }

    private static void detach(View r) {
        if (r != null && r.getParent() instanceof ViewGroup) ((ViewGroup) r.getParent()).removeView(r);
    }

    private void hideIme() {
        try {
            if (search == null) return;
            InputMethodManager im = (InputMethodManager) a.getSystemService(Context.INPUT_METHOD_SERVICE);
            if (im != null && search.hasFocus()) im.hideSoftInputFromWindow(search.getWindowToken(), 0);
        } catch (Exception ignored) { }
    }

    private static int panelWidth(int screenW) {
        return Math.max(Math.min(screenW, Ui.dp(260)), Math.min(Ui.dp(420), Math.round(screenW * 0.82f)));
    }

    // ---------------- vẽ danh sách ----------------
    private void render() {
        if (list == null) return;
        list.removeAllViews();
        List<Tool> all;
        try { all = host.tools(); } catch (Exception e) { all = new ArrayList<>(); }
        String q = search == null ? "" : Home.fold(search.getText().toString().trim());
        if (q.isEmpty()) {
            List<Tool> rec = recent(all);
            if (!rec.isEmpty()) {
                list.addView(label(Ui.L("Hay dùng", "Recent")));
                LinearLayout rw = Ui.row(a, 6);
                rw.setPadding(Ui.dp(8), 0, Ui.dp(8), Ui.dp(4));
                for (Tool t : rec) rw.addView(tile(t), new LinearLayout.LayoutParams(0, -2, 1));
                for (int i = rec.size(); i < RECENT_MAX; i++) rw.addView(new View(a), new LinearLayout.LayoutParams(0, 1, 1));
                list.addView(rw, Ui.fill());
            }
        }
        int shown = 0;
        for (int g = 0; g < GROUPS.length; g++) {
            boolean head = false;
            String gn = Ui.L(GROUPS[g][0], GROUPS[g][1]);
            for (Tool t : all) {
                if (t.group != g) continue;
                if (!q.isEmpty() && !Home.fold(t.name() + " " + gn).contains(q)) continue;
                if (!head) { list.addView(label(gn)); head = true; }
                list.addView(row(t), Ui.fill());
                shown++;
            }
        }
        if (shown == 0) {
            TextView no = Ui.text(a, Ui.L("Không thấy công cụ nào khớp “", "No tool matches “") + search.getText().toString().trim() + "”.", 13.5f, Ui.MUTED, false);
            no.setPadding(Ui.dp(14), Ui.dp(18), Ui.dp(14), Ui.dp(18));
            list.addView(no, Ui.fill());
        }
    }

    private TextView label(String s) {
        TextView t = Ui.text(a, s.toUpperCase(java.util.Locale.ROOT), 11.5f, Ui.MUTED, true);
        t.setTypeface(Ui.font(Ui.W700));
        t.setLetterSpacing(0.04f);
        t.setPadding(Ui.dp(12), Ui.dp(14), Ui.dp(12), Ui.dp(5));
        return t;
    }

    private View row(final Tool t) {
        LinearLayout r = Ui.row(a, 10);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setMinimumHeight(Ui.dp(46));
        r.setPadding(Ui.dp(10), Ui.dp(8), Ui.dp(12), Ui.dp(8));
        TextView ic = Ui.text(a, t.icon, 19, Ui.FG, false);
        ic.setGravity(Gravity.CENTER);
        r.addView(ic, new LinearLayout.LayoutParams(Ui.dp(34), -2));
        TextView lb = Ui.text(a, t.name(), 14.5f, Ui.FG, false);
        lb.setTypeface(Ui.font(Ui.W500));
        lb.setMaxLines(2);
        lb.setEllipsize(TextUtils.TruncateAt.END);
        r.addView(lb, Ui.weight(1));
        if (t.on != null) {
            TextView st = Ui.pill(a, t.on ? Ui.L("Bật", "On") : Ui.L("Tắt", "Off"), t.on ? Ui.OK : Ui.MUTED);
            r.addView(st, Ui.wrap());
        }
        r.setClickable(true);
        r.setFocusable(true);
        r.setContentDescription(t.name() + (t.on == null ? "" : " · " + (t.on ? Ui.L("Bật", "On") : Ui.L("Tắt", "Off"))));
        Ui.ripple(r, Color.TRANSPARENT, 12, 0);
        r.setOnClickListener(v -> pick(t));
        return r;
    }

    private View tile(final Tool t) {
        LinearLayout l = Ui.col(a, 2);
        l.setGravity(Gravity.CENTER);
        l.setPadding(Ui.dp(4), Ui.dp(8), Ui.dp(4), Ui.dp(8));
        TextView ic = Ui.text(a, t.icon, 19, Ui.FG, false);
        ic.setGravity(Gravity.CENTER);
        TextView lb = Ui.text(a, t.name(), 11, Ui.MUTED, false);
        lb.setTypeface(Ui.font(Ui.W500));
        lb.setGravity(Gravity.CENTER);
        lb.setMaxLines(2);
        lb.setEllipsize(TextUtils.TruncateAt.END);
        l.addView(ic, Ui.fill());
        l.addView(lb, Ui.fill());
        l.setClickable(true);
        l.setFocusable(true);
        l.setContentDescription(t.name());
        Ui.ripple(l, Ui.PANEL, 14, Ui.LINE);
        Ui.press(l);
        l.setOnClickListener(v -> pick(t));
        return l;
    }

    /** Bấm 1 công cụ: nhớ vào "Hay dùng" · công tắc → đổi tại chỗ, ngăn kéo vẫn mở · việc khác → đóng ngăn kéo rồi chạy. */
    private void pick(Tool t) {
        if (root == null) return;
        remember(t.key);
        if (t.on != null) {
            try { t.run.run(); } catch (Exception ignored) { }
            if (root != null) render();
            return;
        }
        close();
        try { t.run.run(); } catch (Exception ignored) { }
    }

    // ---------------- Hay dùng ----------------
    private String recentKey() { return host.pc() ? "vtx_recent_pc" : "vtx_recent"; }

    private List<Tool> recent(List<Tool> all) {
        List<Tool> out = new ArrayList<>();
        String raw = pref == null ? "" : pref.getString(recentKey(), "");
        if (raw == null || raw.isEmpty()) return out;
        for (String k : raw.split(",")) {
            if (out.size() >= RECENT_MAX) break;
            for (Tool t : all) if (t.key.equals(k)) { out.add(t); break; }
        }
        return out;
    }

    private void remember(String key) {
        if (pref == null || key == null || key.isEmpty()) return;
        List<String> l = new ArrayList<>();
        l.add(key);
        String raw = pref.getString(recentKey(), "");
        if (raw != null && !raw.isEmpty()) for (String k : raw.split(",")) if (!k.isEmpty() && !l.contains(k) && l.size() < 8) l.add(k);
        pref.edit().putString(recentKey(), TextUtils.join(",", l)).apply();
    }
}

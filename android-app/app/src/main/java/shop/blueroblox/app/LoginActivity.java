package shop.blueroblox.app;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** Màn đăng nhập / đăng ký / quên mật khẩu (dùng chung tài khoản với web cloudblue.vn). */
public class LoginActivity extends Activity {
    private int mode = 0; // 0 đăng nhập · 1 đăng ký · 2 quên mật khẩu
    private LinearLayout form;
    private TextView err, title, sub;
    private EditText user, mail, pass, pass2;
    private View passBox, pass2Box;
    private Button go;
    private TextView[] tabs = new TextView[2];
    private LinearLayout gg;      // 02/01 · #169 + #178: nút « Tiếp tục với Google » + dòng « hoặc dùng email »
    private View ggBtn;
    private boolean ggOff, ggBusy;
    private boolean webOut;   // vừa mở trang chính sách / đăng nhập Google bằng trình duyệt → lần rời app này không đổi biểu tượng

    @Override protected void attachBaseContext(android.content.Context base) { Ui.fitFont(this, base); super.attachBaseContext(base); }   // 23/12p (#21): app không phóng theo chữ hệ thống

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        Ui.init(this);
        StreamPool.init(this);                      // 02/01: đếm màn hình đang mở từ màn đăng nhập (xem StreamPool.doiLogoSau)
        if (Api.loggedIn()) { Api.prefetch(); openMain(); return; }
        Ui.edgeToEdge(this);

        LinearLayout root = Ui.col(this, 18);
        root.setPadding(Ui.dp(24), Ui.dp(36), Ui.dp(24), Ui.dp(28));
        root.setGravity(Gravity.CENTER_HORIZONTAL);

        // 16/11c: chọn ngôn ngữ ngay từ màn đăng nhập (nhớ cho cả app)
        TextView lg = Ui.pill(this, Ui.vi() ? "🌐 English" : "🌐 Tiếng Việt", Ui.SKY);
        lg.setPadding(Ui.dp(14), Ui.dp(7), Ui.dp(14), Ui.dp(8));
        lg.setContentDescription(Ui.vi() ? "Switch to English" : "Chuyển sang tiếng Việt");
        lg.setOnClickListener(v -> { Ui.setLang(this, Ui.vi() ? "en" : "vi"); recreate(); });
        Ui.press(lg);
        LinearLayout.LayoutParams lgp = Ui.wrap();
        lgp.gravity = Gravity.END;
        root.addView(lg, lgp);

        ImageView logo = Ui.whale(this, 120);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(Ui.dp(176), Ui.dp(120));
        lp.gravity = Gravity.CENTER_HORIZONTAL;
        root.addView(logo, lp);

        title = Ui.h1(this, "");
        android.text.SpannableString bn = new android.text.SpannableString("CloudBlue");   // "Blue" màu xanh giống logo
        bn.setSpan(new android.text.style.ForegroundColorSpan(Ui.LIGHT ? Ui.BLUE : Color.rgb(90, 168, 255)), 5, 9, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        title.setText(bn);
        title.setGravity(Gravity.CENTER);
        root.addView(title, Ui.fill());
        sub = Ui.muted(this, !Api.SHOP                    // bản không bán gì trong app → không nói "thuê"
                ? Ui.L("Điện thoại Android chạy 24/7 trên cloud — xem và điều khiển ngay trên điện thoại của bạn.",
                       "Android phones running 24/7 in the cloud — view and control them right from your phone.")
                : Ui.L("Điện thoại Android chạy 24/7 trên cloud — thuê và điều khiển ngay trên điện thoại của bạn.",
                       "Android phones running 24/7 in the cloud — rent and control them right from your phone."));
        sub.setGravity(Gravity.CENTER);
        root.addView(sub, Ui.fill());

        // Thanh chọn Đăng nhập / Đăng ký
        LinearLayout seg = Ui.row(this, 6);
        seg.setPadding(Ui.dp(4), Ui.dp(4), Ui.dp(4), Ui.dp(4));
        seg.setBackground(Ui.ringed(Ui.PANEL, 99));
        for (int i = 0; i < 2; i++) {
            final int m = i;
            tabs[i] = Ui.chip(this, i == 0 ? Ui.L("Đăng nhập", "Log in") : Ui.L("Đăng ký", "Sign up"), i == 0);
            tabs[i].setOnClickListener(v -> setMode(m));
            seg.addView(tabs[i], Ui.weight(1));
        }
        root.addView(seg, Ui.fill());

        // 02/01 · #169 + #178: nút « Tiếp tục với Google » + dòng kẻ « hoặc dùng email » (ẩn khi mode 2 hoặc máy chủ tắt)
        gg = Ui.col(this, 12);
        String ggTxt = Ui.L("Tiếp tục với Google", "Continue with Google");
        LinearLayout gb = Ui.row(this, 10);
        gb.setGravity(Gravity.CENTER);
        gb.setMinimumHeight(Ui.dp(50));
        gb.setPadding(Ui.dp(16), Ui.dp(10), Ui.dp(16), Ui.dp(10));
        gb.setClickable(true);
        gb.setFocusable(true);
        gb.setContentDescription(ggTxt);
        Ui.ripple(gb, Color.WHITE, 99, Color.rgb(218, 220, 224));
        ImageView gi = new ImageView(this);
        gi.setImageResource(R.drawable.ic_google_g);
        gi.setScaleType(ImageView.ScaleType.FIT_CENTER);
        gb.addView(gi, new LinearLayout.LayoutParams(Ui.dp(20), Ui.dp(20)));
        gb.addView(Ui.text(this, ggTxt, 15, Color.rgb(31, 31, 31), true), Ui.wrap());
        Ui.press(gb);
        gb.setOnClickListener(v -> ggStart());
        ggBtn = gb;
        gg.addView(gb, new LinearLayout.LayoutParams(-1, Ui.dp(50)));

        LinearLayout sep = Ui.row(this, 10);
        sep.setGravity(Gravity.CENTER_VERTICAL);
        View l1 = new View(this), l2 = new View(this);
        l1.setBackgroundColor(Ui.LINE2);
        l2.setBackgroundColor(Ui.LINE2);
        sep.addView(l1, new LinearLayout.LayoutParams(0, Math.max(1, Ui.dp(1)), 1f));
        sep.addView(Ui.text(this, Ui.L("hoặc dùng email", "or use email"), 12.5f, Ui.MUTED, false), Ui.wrap());
        sep.addView(l2, new LinearLayout.LayoutParams(0, Math.max(1, Ui.dp(1)), 1f));
        gg.addView(sep, Ui.fill());
        root.addView(gg, Ui.fill());

        form = Ui.col(this, 12);
        user = Ui.input(this, Ui.L("Tên đăng nhập (VD: hien123)", "Username"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD);
        mail = Ui.input(this, "Email", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
        pass = Ui.input(this, Ui.L("Mật khẩu", "Password"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        pass2 = Ui.input(this, Ui.L("Nhập lại mật khẩu", "Repeat password"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_PASSWORD);
        form.addView(user, Ui.fill());
        form.addView(mail, Ui.fill());
        passBox = Ui.passField(this, pass);
        pass2Box = Ui.passField(this, pass2);
        form.addView(passBox, Ui.fill());
        form.addView(pass2Box, Ui.fill());
        err = Ui.text(this, "", 13.5f, Ui.BAD, false);
        form.addView(err, Ui.fill());
        go = Ui.button(this, "", Ui.PRIMARY);
        go.setOnClickListener(v -> submit());
        form.addView(go, Ui.fill());
        TextView forgot = Ui.text(this, Ui.L("Quên mật khẩu?", "Forgot password?"), 14, Ui.SKY, false);
        forgot.setGravity(Gravity.CENTER);
        forgot.setPadding(0, Ui.dp(6), 0, Ui.dp(6));
        forgot.setOnClickListener(v -> setMode(mode == 2 ? 0 : 2));
        form.addView(forgot, Ui.fill());
        root.addView(form, Ui.fill());

        TextView policy = Ui.text(this, Ui.L("Dùng app là bạn đồng ý Điều khoản & Chính sách của CloudBlue.",
                "By using the app you agree to CloudBlue Terms & Policy."), 12, Ui.MUTED, false);
        policy.setGravity(Gravity.CENTER);
        policy.setOnClickListener(v -> { webOut = true; startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(Api.policyUrl()))); });
        root.addView(policy, Ui.fill());

        ScrollView sv = Ui.scroll(this, root);
        sv.setBackground(Ui.bubbles(this));
        Ui.insets(sv, true, true);
        setContentView(sv);
        setMode(0);
        ggNhan(getIntent());
        // 02/01 · #169 + #178: kiểm công tắc Google trên máy chủ (trả false → ẩn hẳn; lỗi mạng → giữ nguyên)
        Api.bg(Api::ggBat, on -> {
            if (isFinishing() || isDestroyed()) return;
            if (!Boolean.TRUE.equals(on)) {
                ggOff = true;
                if (gg != null) gg.setVisibility(View.GONE);
            }
        }, e -> { });
    }

    @Override protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        if (intent == null) return;
        Intent old = getIntent();
        if (old != null) {
            if (!intent.hasExtra("open_phone") && old.hasExtra("open_phone"))
                intent.putExtra("open_phone", old.getStringExtra("open_phone"));
            if (!intent.hasExtra("open_pc") && old.hasExtra("open_pc"))
                intent.putExtra("open_pc", old.getBooleanExtra("open_pc", false));
        }
        setIntent(intent);
        if (Api.loggedIn()) { Api.prefetch(); openMain(); return; }
        ggNhan(intent);
    }

    @Override protected void onResume() { super.onResume(); webOut = false; StreamPool.giuLogo = false; NoelIcon.load(); }

    @Override protected void onStop() {
        super.onStop();
        // Đổi biểu tượng (StreamPool.doiLogoSau) làm Android dọn app khỏi danh sách gần đây, nên khách đang gõ dở / đang chờ email xác nhận /
        // vừa sang trình duyệt chọn Gmail thì để yên.
        boolean trong = user != null && blank(user) && blank(mail) && blank(pass) && blank(pass2);
        StreamPool.giuLogo = !isFinishing() && (webOut || !trong);
    }

    private static boolean blank(EditText e) { return e == null || e.getText() == null || e.getText().length() == 0; }

    private void setMode(int m) {
        mode = m;
        Ui.setChip(tabs[0], m == 0 || m == 2);
        Ui.setChip(tabs[1], m == 1);
        user.setVisibility(m == 1 ? View.VISIBLE : View.GONE);
        passBox.setVisibility(m == 2 ? View.GONE : View.VISIBLE);
        pass2Box.setVisibility(m == 1 ? View.VISIBLE : View.GONE);
        if (gg != null) gg.setVisibility(m == 2 || ggOff ? View.GONE : View.VISIBLE);
        go.setText(m == 0 ? Ui.L("Đăng nhập", "Log in") : m == 1 ? Ui.L("Tạo tài khoản", "Create account") : Ui.L("Gửi email đặt lại mật khẩu", "Send reset email"));
        err.setText("");
        err.setTextColor(Ui.BAD);
    }

    private void submit() {
        final String u = user.getText().toString().trim(), e = mail.getText().toString().trim(), p = pass.getText().toString();
        if (!e.contains("@")) { err.setText(Ui.L("Nhập email hợp lệ.", "Enter a valid email.")); return; }
        if (mode != 2 && p.length() < 6) { err.setText(Ui.L("Mật khẩu phải từ 6 ký tự.", "Password must be at least 6 characters.")); return; }
        if (mode == 1) {
            if (!u.matches("^[A-Za-z0-9_.]{3,24}$")) { err.setText(Ui.L("Tên đăng nhập 3–24 ký tự: chữ, số, _ .", "Username: 3–24 letters, numbers, _ .")); return; }
            if (!p.equals(pass2.getText().toString())) { err.setText(Ui.L("Hai mật khẩu không khớp.", "Passwords do not match.")); return; }
        }
        go.setEnabled(false);
        go.setAlpha(.6f);
        if (ggBtn != null) { ggBtn.setEnabled(false); ggBtn.setAlpha(.6f); }
        err.setText("");
        if (mode == 0) {
            Api.bg(() -> { Api.login(e, p); Api.prefetch(); return true; }, ok -> openMain(), this::fail);
        } else if (mode == 1) {
            Api.bg(() -> { boolean in = Api.signup(u, e, p); if (Api.loggedIn()) Api.prefetch(); return in; }, in -> {
                if (in) { openMain(); return; }
                done();
                setMode(0);
                mail.setText(e);
                err.setTextColor(Ui.OK);
                err.setText(Ui.L("Đã tạo tài khoản! Mở email để xác nhận, rồi đăng nhập.", "Account created! Confirm your email, then log in."));
            }, this::fail);
        } else {
            Api.bg(() -> { Api.recover(e); return true; }, ok -> {
                done();
                err.setTextColor(Ui.OK);
                err.setText(Ui.L("Đã gửi email đặt lại mật khẩu. Mở hộp thư để làm tiếp.", "Reset email sent. Check your inbox."));
            }, this::fail);
        }
    }

    /** 02/01 · #169 + #178: mở trang /google trong tab trình duyệt (Custom Tabs) để khách chọn Gmail. */
    private void ggStart() {
        if (ggBusy) return;
        String[] cs = Api.ggMoi();
        String url = Api.WEB + "/google?app=android&pk=" + (Api.PLAY ? "play" : "web") + "&c=" + cs[0] + "&s=" + cs[1];
        Intent it = new Intent(Intent.ACTION_VIEW, Uri.parse(url));
        it.addCategory(Intent.CATEGORY_BROWSABLE);
        Bundle ex = new Bundle();
        ex.putBinder("android.support.customtabs.extra.SESSION", null);
        ex.putInt("android.support.customtabs.extra.TOOLBAR_COLOR", Color.rgb(7, 18, 38));
        it.putExtras(ex);
        webOut = true;
        try {
            startActivity(it);
            err.setTextColor(Ui.FG);
            err.setText(Ui.L("Chọn Gmail trong trình duyệt rồi quay lại app…",
                    "Choose your Gmail in the browser, then return to the app…"));
        } catch (ActivityNotFoundException e) {
            webOut = false;
            err.setTextColor(Ui.BAD);
            err.setText(Ui.L("Máy chưa có trình duyệt. Cài Chrome rồi bấm lại giúp mình.",
                    "No browser found on this device. Install Chrome and try again."));
        }
    }

    /** 02/01 · #169 + #178: nhận mã trả về từ GoogleBack, kiểm state trước rồi mới gọi máy chủ đổi phiên. */
    private void ggNhan(Intent it) {
        if (it == null || (!it.hasExtra("gg_code") && !it.hasExtra("gg_s"))) return;
        final String code = it.getStringExtra("gg_code");
        final String s = it.getStringExtra("gg_s");
        it.removeExtra("gg_code");
        it.removeExtra("gg_s");
        if (ggBusy) return;
        if (!Api.ggHop(code, s)) {
            fail(Api.friendly(new Api.ApiError(400, "APP_MA_SAI")));
            return;
        }
        ggBusy = true;
        go.setEnabled(false);
        go.setAlpha(.6f);
        if (ggBtn != null) { ggBtn.setEnabled(false); ggBtn.setAlpha(.6f); }
        err.setTextColor(Ui.FG);
        err.setText(Ui.L("Đang vào tài khoản…", "Signing you in…"));
        Api.bg(() -> { Api.ggVao(code); Api.prefetch(); return true; },
                ok -> { if (!isFinishing() && !isDestroyed()) openMain(); },
                this::fail);
    }

    private void done() {
        ggBusy = false;
        go.setEnabled(true); go.setAlpha(1f);
        if (ggBtn != null) { ggBtn.setEnabled(true); ggBtn.setAlpha(1f); }
    }

    private void fail(String m) { if (isFinishing() || isDestroyed()) return; done(); err.setTextColor(Ui.BAD); err.setText(m); }

    private void openMain() {
        Intent main = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        String pid = getIntent() != null ? getIntent().getStringExtra("open_phone") : null;   // mở từ link blueroblox://phone/… → đăng nhập xong vào thẳng máy đó
        boolean pc = getIntent() != null && getIntent().getBooleanExtra("open_pc", false);    // 21/11: link blueroblox://pc/… → mở máy PC
        if (pid != null && !pid.isEmpty()) startActivities(new Intent[]{main, new Intent(this, ControlActivity.class).putExtra(pc ? "pc" : "id", pid)});
        else startActivity(main);
        finish();
    }
}

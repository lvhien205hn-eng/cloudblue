package shop.blueroblox.app;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;

import org.json.JSONObject;

import java.nio.charset.StandardCharsets;

/** 24/12 · 🎁 Quà người thử nghiệm CH Play (Gói Q2 · src/play):
 *  CHỈ có trong bản CH Play (flavor play, gói vn.cloudblue.app). Bản web hoàn toàn không chứa lớp này.
 *  Mỗi tài khoản / mỗi điện thoại nhận miễn phí 1 máy Blue Plus (mặc định 5GB RAM · 8 nhân · Android 12 · 14 ngày). */
final class PlayTrial {
    private PlayTrial() { }

    static final String PKG = "vn.cloudblue.app";
    private static volatile JSONObject st = null;      // kết quả play_trial_status gần nhất
    private static volatile String stUid = "";         // trạng thái này của tài khoản nào
    private static volatile long at = 0;               // lúc hỏi máy chủ gần nhất
    private static boolean shown = false;              // đã tự mời trong lần chạy app này chưa
    private static Dialog dlg = null;                  // hộp quà đang mở

    private static Object call(String fn) throws Exception {
        Api.Res r = Api.http(
                "POST",
                Api.SB + "/rest/v1/rpc/" + fn,
                "application/json",
                "{}".getBytes(StandardCharsets.UTF_8),
                new String[][]{
                        {"apikey", Api.KEY},
                        {"Authorization", "Bearer " + Api.token()},
                        {"x-cb-pkg", PKG}
                }
        );
        String raw = r.text();
        String t = raw == null ? "" : raw.trim();
        if (r.code >= 300) {
            String msg = t;
            try {
                JSONObject o = new JSONObject(t);
                String m = o.optString("message", "");
                if (!m.isEmpty()) msg = m;
            } catch (Exception ignored) { }
            if (msg.isEmpty()) msg = "HTTP " + r.code;
            throw new Api.ApiError(r.code, msg);
        }
        return t.startsWith("{") ? new JSONObject(t) : null;
    }

    /** Có quà để hiện: chỉ bản CH Play + đúng tài khoản đang đăng nhập + chương trình đang bật và đủ điều kiện. */
    static boolean live() {
        JSONObject s = st;
        String u = Api.uid;
        return Api.PLAY && s != null && u != null && !u.isEmpty() && u.equals(stUid)
                && s.optBoolean("on") && s.optBoolean("ok");
    }

    /** Gọi từ PlayPay.resume mỗi khi màn chính hiện lại. */
    static void resume(final Activity a, final Runnable reload) {
        if (!Api.PLAY || a == null || a.isFinishing() || !Api.loggedIn()) return;
        final String curUid = Api.uid == null ? "" : Api.uid;
        if (!curUid.equals(stUid)) {
            st = null;
            stUid = "";
            shown = false;
            at = 0;
        }
        long now = System.currentTimeMillis();
        if (at > 0 && now - at < 60_000L) {
            offer(a, reload);
            return;
        }
        at = now;
        Api.bg(() -> {
            try {
                Object r = call("play_trial_status");
                return r instanceof JSONObject ? (JSONObject) r : new JSONObject();
            } catch (Exception ignored) {
                return new JSONObject();
            }
        }, r -> {
            if (!curUid.equals(Api.uid)) return;
            st = r;
            stUid = curUid;
            offer(a, reload);
        }, null);
    }

    private static void offer(final Activity a, final Runnable reload) {
        if (!live() || shown || a == null || a.isFinishing() || a.isDestroyed()
                || Api.mustUpdate() || (dlg != null && dlg.isShowing())) return;
        long laterUntil = 0L;
        try {
            laterUntil = a.getSharedPreferences("play_trial", Context.MODE_PRIVATE)
                    .getLong("later_" + Api.uid, 0L);
        } catch (Exception ignored) { }
        if (laterUntil > System.currentTimeMillis()) return;
        shown = true;
        new Handler(Looper.getMainLooper()).postDelayed(() -> {
            if (a.isFinishing() || a.isDestroyed() || !live() || Api.mustUpdate()
                    || (dlg != null && dlg.isShowing())) return;
            open(a, reload);
        }, 1200L);
    }

    private static String note(JSONObject s) {
        if (s == null) return "";
        String vi = s.isNull("note") ? "" : s.optString("note", "").trim();
        String en = s.isNull("note_en") ? "" : s.optString("note_en", "").trim();
        if ("null".equalsIgnoreCase(vi)) vi = "";
        if ("null".equalsIgnoreCase(en)) en = "";
        return Ui.vi() ? vi : (en.isEmpty() ? vi : en);
    }

    private static String androidVer(JSONObject s) {
        if (s == null || s.isNull("android")) return "12";
        String v = s.optString("android", "").trim();
        return v.isEmpty() || "null".equalsIgnoreCase(v) ? "12" : v;
    }

    /** Mở hộp thoại nhận máy dùng thử CH Play. */
    static void open(final Activity a, final Runnable reload) {
        if (a == null || a.isFinishing() || a.isDestroyed()) return;
        if (dlg != null && dlg.isShowing()) return;

        final JSONObject s = st;
        final int ram = s == null ? 5 : s.optInt("ram", 5);
        final int cpu = s == null ? 8 : s.optInt("cpu", 8);
        final String android = androidVer(s);
        final int days = s == null ? 14 : s.optInt("days", 14);
        final int left = s == null ? 0 : Math.max(0, s.optInt("left", 0));

        LinearLayout box = Ui.col(a, 12);
        box.addView(Ui.text(a, Ui.L(
                "Nhận miễn phí 1 máy Blue Plus · " + ram + "GB RAM · " + cpu + " nhân · Android " + android + " · dùng " + days + " ngày.",
                "Claim 1 free Blue Plus phone · " + ram + "GB RAM · " + cpu + " cores · Android " + android + " · " + days + " days."
        ), 14.5f, Ui.FG, false), Ui.fill());

        String sub = Ui.L(
                "Mỗi tài khoản và mỗi điện thoại chỉ nhận 1 lần · còn " + left + " suất. Hết hạn bạn có thể gia hạn theo giá thường.",
                "One per account and per phone · " + left + " left. When it expires, you can renew at the regular price."
        );
        String extra = note(s);
        box.addView(Ui.muted(a, extra.isEmpty() ? sub : sub + "\n" + extra), Ui.fill());

        LinearLayout acts = Ui.row(a, 10);
        final Button later = Ui.button(a, Ui.L("Để sau", "Later"), Ui.GHOST);
        final Button claim = Ui.button(a, Ui.L("🎁 Nhận máy miễn phí", "🎁 Claim free phone"), Ui.PRIMARY);
        acts.addView(later, Ui.weight(1));
        acts.addView(claim, Ui.weight(1.4f));
        box.addView(acts, Ui.fill());

        final Dialog d = Ui.sheet(a, Ui.L("🎁 Quà người thử nghiệm CH Play", "🎁 Google Play tester gift"), box);
        dlg = d;
        d.setOnDismissListener(z -> { if (dlg == d) dlg = null; });

        final boolean[] busy = {false};
        later.setOnClickListener(v -> {
            if (busy[0]) return;
            try {
                a.getSharedPreferences("play_trial", Context.MODE_PRIVATE)
                        .edit()
                        .putLong("later_" + Api.uid, System.currentTimeMillis() + 6L * 3600_000L)
                        .apply();
            } catch (Exception ignored) { }
            try { d.dismiss(); } catch (Exception ignored) { }
        });

        claim.setOnClickListener(v -> {
            if (busy[0]) return;
            busy[0] = true;
            later.setEnabled(false);
            later.setAlpha(.45f);
            claim.setEnabled(false);
            claim.setAlpha(.45f);
            claim.setText(Ui.L("Đang nhận…", "Claiming…"));

            final boolean[] doneErr = {false};
            Api.bg(() -> {
                try {
                    call("cloudphone_play_trial");
                    return "";
                } catch (Exception e) {
                    String raw = e.getMessage() == null ? "" : e.getMessage();
                    doneErr[0] = raw.contains("TRIAL_USED")
                            || raw.contains("TRIAL_DEVICE_USED")
                            || raw.contains("TRIAL_FULL")
                            || raw.contains("TRIAL_OFF");
                    return why(e);
                }
            }, err -> {
                busy[0] = false;
                if (err == null || err.isEmpty()) {
                    try { d.dismiss(); } catch (Exception ignored) { }
                    st = null;
                    at = 0;
                    if (!a.isFinishing()) {
                        Ui.toast(a, Ui.L(
                                "🎉 Đã nhận máy! Máy đang được tạo, khoảng 1–2 phút là dùng được.",
                                "🎉 Phone claimed! Creating your phone — ready in 1–2 minutes."
                        ));
                        if (a instanceof MainActivity) ((MainActivity) a).show(MainActivity.T_HOME);
                        if (reload != null) reload.run();
                    }
                    return;
                }
                if (!a.isFinishing()) Ui.toast(a, err);
                if (doneErr[0]) {
                    st = null;
                    try { d.dismiss(); } catch (Exception ignored) { }
                } else {
                    later.setEnabled(true);
                    later.setAlpha(1f);
                    claim.setEnabled(true);
                    claim.setAlpha(1f);
                    claim.setText(Ui.L("🎁 Nhận máy miễn phí", "🎁 Claim free phone"));
                }
            }, null);
        });

        try {
            d.show();
        } catch (Exception ignored) {
            if (dlg == d) dlg = null;
        }
    }

    private static String why(Exception e) {
        String m = e == null || e.getMessage() == null ? "" : e.getMessage();
        String[][] map = {
                {"TRIAL_DEVICE_USED",
                        "Điện thoại này đã nhận máy dùng thử rồi (bằng tài khoản khác).",
                        "This phone has already claimed a trial phone (with another account)."},
                {"TRIAL_USED",
                        "Tài khoản này đã nhận máy dùng thử rồi.",
                        "This account has already claimed its trial phone."},
                {"TRIAL_FULL",
                        "Đã hết suất máy dùng thử — cảm ơn bạn đã tham gia thử nghiệm!",
                        "All trial phones have been claimed — thanks for testing!"},
                {"TRIAL_OFF",
                        "Chương trình máy dùng thử đã kết thúc.",
                        "The trial-phone program has ended."},
                {"TRIAL_PLAY_ONLY",
                        "Quà này chỉ dành cho app CloudBlue tải từ CH Play.",
                        "This gift is only for the CloudBlue app from Google Play."},
                {"TRIAL_NO_DEVICE",
                        "Không nhận diện được điện thoại — mở lại app rồi thử lại.",
                        "Couldn't identify this phone — reopen the app and try again."},
                {"TRIAL_TOPUP",
                        "Tài khoản cần nạp tiền trước khi nhận máy dùng thử.",
                        "Please top up your account before claiming a trial phone."}
        };
        for (String[] k : map) {
            if (m.contains(k[0])) return Ui.L(k[1], k[2]);
        }
        if (m.contains("cloudphone_play_trial") || m.contains("Could not find the function")) {
            return Ui.L(
                    "Quà dùng thử chưa sẵn sàng — vui lòng thử lại sau.",
                    "The trial gift isn't ready yet — please try again later."
            );
        }
        return Api.friendly(e);
    }

    /** Thẻ gọn đặt trong bảng nạp tiền PlayPay khi tài khoản còn suất quà. */
    static View card(final Activity a, final Runnable reload) {
        final JSONObject s = st;
        final int ram = s == null ? 5 : s.optInt("ram", 5);
        final int cpu = s == null ? 8 : s.optInt("cpu", 8);
        final String android = androidVer(s);
        final int days = s == null ? 14 : s.optInt("days", 14);

        LinearLayout c = Ui.card(a);
        GradientDrawable bg = Ui.round(
                Ui.LIGHT ? Color.rgb(235, 245, 255) : Color.rgb(16, 40, 82),
                20,
                0
        );
        bg.setStroke(Math.max(2, Ui.dp(1.5f)), Ui.BLUE);
        c.setBackground(bg);

        LinearLayout head = Ui.row(a, 8);
        head.addView(Ui.text(a, Ui.L("🎁 Quà người thử nghiệm CH Play", "🎁 Google Play tester gift"), 15.5f, Ui.FG, true), Ui.weight(1));
        head.addView(Ui.pill(a, Ui.L("Miễn phí", "Free"), Ui.OK), Ui.wrap());
        c.addView(head, Ui.fill());

        c.addView(Ui.muted(a, Ui.L(
                "Nhận miễn phí 1 máy Blue Plus · " + ram + "GB RAM · " + cpu + " nhân · Android " + android + " · " + days + " ngày.",
                "Claim 1 free Blue Plus phone · " + ram + "GB RAM · " + cpu + " cores · Android " + android + " · " + days + " days."
        )), Ui.fill());

        Button btn = Ui.button(a, Ui.L("🎁 Nhận máy miễn phí", "🎁 Claim free phone"), Ui.PRIMARY);
        btn.setOnClickListener(v -> open(a, reload));
        c.addView(btn, Ui.fill());
        return c;
    }
}

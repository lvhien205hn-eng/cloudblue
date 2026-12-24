package shop.blueroblox.app;

import android.app.Dialog;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;

import org.json.JSONObject;

/** 24/12 · 🎁 Quà người thử nghiệm CH Play (Gói Q · SQL v110):
 *  Mỗi tài khoản / mỗi điện thoại nhận miễn phí 1 máy Blue Plus (mặc định 5GB RAM · 8 nhân · Android 12 · 14 ngày),
 *  CHỈ hiện và CHỈ nhận được trên bản app tải từ CH Play (Api.PLAY = true, gói vn.cloudblue.app). */
final class PlayTrial {
    private PlayTrial() { }

    static volatile JSONObject st = null;
    static volatile long at = 0;

    /** Tải trạng thái chương trình ở nền (play_trial_status). Chưa có SQL v110 → st = null (ẩn). */
    static void load(Runnable done) {
        if (!Api.PLAY || !Api.loggedIn()) return;
        at = System.currentTimeMillis();
        Api.bg(() -> {
            try {
                Object r = Api.rpc("play_trial_status", new JSONObject());
                st = r instanceof JSONObject ? (JSONObject) r : null;
            } catch (Exception e) {
                String m = String.valueOf(e.getMessage());
                if (m.contains("play_trial_status") || m.contains("Could not find the function")
                        || m.contains("Could not find") || m.contains("schema cache")) {
                    st = null;
                }
            }
            at = System.currentTimeMillis();
            return Boolean.TRUE;
        }, r -> { if (done != null) done.run(); }, m -> { if (done != null) done.run(); });
    }

    /** Hiện thẻ quà tặng: chỉ bản CH Play + chương trình đang bật + tài khoản/máy hiện tại nhận được. */
    static boolean live() {
        JSONObject s = st;
        return Api.PLAY && s != null && s.optBoolean("on") && s.optBoolean("ok");
    }

    private static String note(JSONObject s) {
        if (s == null) return "";
        String vi = s.isNull("note") ? "" : s.optString("note", "").trim();
        String en = s.isNull("note_en") ? "" : s.optString("note_en", "").trim();
        if ("null".equals(vi)) vi = "";
        if ("null".equals(en)) en = "";
        return Ui.vi() ? vi : (en.isEmpty() ? vi : en);
    }

    /** Thẻ nổi bật « 🎁 Quà người thử nghiệm CH Play » trên màn Thuê máy / Máy của tôi / Trang chủ. */
    static View card(final MainActivity a) {
        final JSONObject s = st;
        final int ram = s == null ? 5 : s.optInt("ram", 5);
        final int cpu = s == null ? 8 : s.optInt("cpu", 8);
        final String android = s == null || s.optString("android", "").trim().isEmpty() ? "12" : s.optString("android", "12").trim();
        final int days = s == null ? 14 : s.optInt("days", 14);
        final int left = s == null ? 0 : Math.max(0, s.optInt("left", 0));

        LinearLayout c = Ui.card(a);
        GradientDrawable bg = Ui.round(
                Ui.LIGHT ? Color.rgb(235, 245, 255) : Color.rgb(16, 40, 82),
                20,
                0
        );
        bg.setStroke(Math.max(2, Ui.dp(1.5f)), Ui.BLUE);
        c.setBackground(bg);

        LinearLayout head = Ui.row(a, 8);
        head.addView(Ui.text(a, Ui.L("🎁 Quà người thử nghiệm CH Play", "🎁 Google Play tester gift"), 16.5f, Ui.FG, true), Ui.weight(1));
        head.addView(Ui.pill(a, Ui.L("Miễn phí", "Free"), Ui.OK), Ui.wrap());
        c.addView(head, Ui.fill());

        c.addView(Ui.text(a, Ui.L(
                "Nhận miễn phí 1 máy Blue Plus · " + ram + "GB RAM · " + cpu + " nhân · Android " + android + " · dùng " + days + " ngày.",
                "Claim 1 free Blue Plus phone · " + ram + "GB RAM · " + cpu + " cores · Android " + android + " · " + days + " days."
        ), 14, Ui.FG, false), Ui.fill());

        String extra = note(s);
        String sub = Ui.L(
                "Mỗi tài khoản và mỗi điện thoại chỉ nhận 1 lần · còn " + left + " suất.",
                "One per account and per phone · " + left + " left."
        );
        c.addView(Ui.muted(a, extra.isEmpty() ? sub : sub + "\n" + extra), Ui.fill());

        final boolean[] busy = {false};
        final Button btn = Ui.button(a, Ui.L("🎁 Nhận máy miễn phí", "🎁 Claim free phone"), Ui.PRIMARY);
        btn.setOnClickListener(v -> {
            if (busy[0]) return;
            LinearLayout box = Ui.col(a, 14);
            box.addView(Ui.muted(a, Ui.L(
                    "Nhận 1 máy Blue Plus miễn phí " + days + " ngày? Hết hạn bạn có thể gia hạn theo giá thường.",
                    "Claim 1 free Blue Plus phone for " + days + " days? When it expires, you can renew at the regular price."
            )), Ui.fill());
            LinearLayout acts = Ui.row(a, 10);
            Button later = Ui.button(a, Ui.L("Để sau", "Later"), Ui.GHOST);
            Button ok = Ui.button(a, Ui.L("Nhận máy", "Claim"), Ui.PRIMARY);
            acts.addView(later, Ui.weight(1));
            acts.addView(ok, Ui.weight(1));
            box.addView(acts, Ui.fill());

            final Dialog dlg = Ui.sheet(a, Ui.L("🎁 Quà người thử nghiệm CH Play", "🎁 Google Play tester gift"), box);
            later.setOnClickListener(x -> { if (!busy[0]) dlg.dismiss(); });
            ok.setOnClickListener(x -> {
                if (busy[0]) return;
                busy[0] = true;
                btn.setEnabled(false);
                btn.setAlpha(.45f);
                ok.setEnabled(false);
                ok.setAlpha(.45f);
                later.setEnabled(false);
                ok.setText(Ui.L("Đang nhận…", "Claiming…"));
                Api.bg(() -> Api.rpc("cloudphone_play_trial", new JSONObject()), r -> {
                    busy[0] = false;
                    try { dlg.dismiss(); } catch (Exception ignored) { }
                    st = null;
                    at = 0;
                    if (!a.isFinishing()) {
                        Ui.toast(a, Ui.L(
                                "🎉 Đã nhận máy! Máy đang được tạo, khoảng 1–2 phút là dùng được.",
                                "🎉 Phone claimed! Creating your phone — ready in 1–2 minutes."
                        ));
                        a.show(0);
                        a.refresh();
                    }
                }, m -> {
                    busy[0] = false;
                    btn.setEnabled(true);
                    btn.setAlpha(1f);
                    ok.setEnabled(true);
                    ok.setAlpha(1f);
                    later.setEnabled(true);
                    ok.setText(Ui.L("Nhận máy", "Claim"));
                    if (!a.isFinishing()) Ui.toast(a, m);
                });
            });
            dlg.show();
        });
        c.addView(btn, Ui.fill());
        return c;
    }
}

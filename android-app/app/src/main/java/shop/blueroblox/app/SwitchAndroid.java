package shop.blueroblox.app;

import android.app.Activity;
import android.app.Dialog;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.view.View;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

/** 🤖 Đổi Android 9 / 12 / 15 cho máy đang thuê (SQL v24 + v28: cloudphone_switch_android — v28 xoá máy cũ TRƯỚC rồi mới tạo máy mới).
 *  Máy chủ tạo 1 máy MỚI bản Android khác, giữ nguyên hạn còn lại + RAM/CPU (vượt trần bản mới thì tự hạ), miễn phí, tối đa 3 lần / 24 giờ.
 *  Máy mới chạy xong → máy cũ và TOÀN BỘ dữ liệu cũ tự xoá. Dùng chung ở danh sách máy (MainActivity) và màn điều khiển (ControlActivity). */
final class SwitchAndroid {
    private SwitchAndroid() { }

    /** Các bản Android admin đang bán (đúng thứ tự admin nhập, VD "9,12,15"). */
    static java.util.List<String> versions(JSONObject price) {
        java.util.List<String> l = new java.util.ArrayList<>();
        String s = price == null ? "9" : price.optString("android_versions", "9");
        for (String v : s.split(",")) { v = v.trim(); if (v.matches("\\d{1,2}") && !l.contains(v)) l.add(v); }
        if (l.isEmpty()) l.add("9");
        return l;
    }

    /** Trần 1 máy của bản v → {RAM GB, nhân} (giống MainActivity.andLim · 11/12d: ngừng bán 32 nhân, trần 16 nhân). */
    static int[] lim(JSONObject price, String v) {
        int r = "9".equals(v) ? 8 : 16, c = "9".equals(v) ? 8 : 16;
        JSONObject al = price == null ? null : price.optJSONObject("android_limits");
        JSONObject x = al == null ? null : al.optJSONObject(v);
        if (x != null) { r = x.optInt("ram", r); c = x.optInt("cpu", c); }
        int gr = price == null ? r : price.optInt("max_ram", r), gc = price == null ? c : price.optInt("max_cpu", c);
        return new int[]{Math.max(1, Math.min(Math.min(r, gr <= 0 ? r : gr), 16)), Math.max(1, Math.min(Math.min(c, gc <= 0 ? c : gc), 16))};
    }

    /** 22/11 · SQL v49: cấu hình ĐÃ MUA {RAM GB, nhân} — đổi sang bản Android trần thấp chỉ TẠM hạ, đổi về bản cao hơn thì trả đủ.
     *  Chưa chạy v49 (không có cột paid_ram) → = cấu hình đang chạy. */
    static int[] paid(JSONObject p) {
        return new int[]{Math.max(p.optInt("ram"), p.optInt("paid_ram")), Math.max(p.optInt("cpu"), p.optInt("paid_cpu"))};
    }

    /** " (đã mua 12 nhân)" khi máy đang tạm chạy thấp hơn cấu hình đã mua; không thì "". */
    static String paidTag(JSONObject p) {
        int[] q = paid(p);
        int r = p.optInt("ram"), c = p.optInt("cpu");
        if (q[0] <= r && q[1] <= c) return "";
        String w = (q[0] > r ? q[0] + "GB" : "") + (q[0] > r && q[1] > c ? " · " : "") + (q[1] > c ? q[1] + Ui.L(" nhân", " cores") : "");
        return " (" + Ui.L("đã mua ", "bought ") + w + ")";
    }

    /** Các bản Android chạy được ĐỦ cấu hình đã mua, VD "Android 12 / 15" ("" nếu không bản nào). */
    static String fullAnd(JSONObject price, JSONObject p) {
        int[] q = paid(p);
        StringBuilder b = new StringBuilder();
        for (String v : versions(price)) {
            int[] l = lim(price, v);
            if (l[0] >= q[0] && l[1] >= q[1]) b.append(b.length() > 0 ? " / " : "").append("Android ").append(v);
        }
        return b.toString();
    }

    /** "" = còn chỗ · "off" = bản này bảo trì / chưa có máy chủ · "full" = không đủ RAM/CPU (giống MainActivity.andWhy). */
    static String why(JSONObject status, String v, int ram, int cpu, boolean admin) {
        if (admin || status == null) return "";
        JSONObject m = status.optJSONObject("android");
        if (m == null) return "";
        JSONObject a = m.optJSONObject(v);
        if (a == null || !a.optBoolean("online", true)) return "off";
        return CpFit.fits(a, ram, cpu, 1) ? "" : "full";      // 11/12e · SQL v95: theo TỪNG máy chủ (rooms)
    }

    static String cur(JSONObject p) {
        String a = p.optString("android", "").trim();
        return a.isEmpty() || "null".equals(a) ? "9" : a;
    }

    /** Máy p đang đổi Android? → trả về dòng máy MỚI đang tạo (null = không đổi). */
    static JSONObject switching(JSONObject p, JSONArray phones) {
        String to = p == null ? "" : p.optString("switch_to", "");
        if (to.isEmpty() || "null".equals(to) || phones == null) return null;
        for (int i = 0; i < phones.length(); i++) {
            JSONObject x = phones.optJSONObject(i);
            if (x != null && to.equals(x.optString("id")) && ("pending".equals(x.optString("status")) || "creating".equals(x.optString("status")))) return x;
        }
        return null;
    }

    /** Dòng máy mới sinh ra từ lệnh đổi Android (đang tạo). */
    static boolean isNewFromSwitch(JSONObject p) {
        String r = p.optString("replaces", "");
        return !r.isEmpty() && !"null".equals(r) && ("pending".equals(p.optString("status")) || "creating".equals(p.optString("status")));
    }

    /** Dòng chữ cho máy MỚI của lệnh đổi Android (SQL v28: máy cũ bị xoá TRƯỚC, xoá xong mới tạo máy mới). */
    static String newNote(JSONObject p, JSONArray phones) {
        String v = cur(p), old = p.optString("replaces", "");
        if (phones != null) for (int i = 0; i < phones.length(); i++) {        // đổi kiểu cũ (trước v28): máy cũ còn chạy song song
            JSONObject x = phones.optJSONObject(i);
            if (x != null && old.equals(x.optString("id")) && ("active".equals(x.optString("status")) || "expired".equals(x.optString("status"))))
                return Ui.L("Máy mới đổi sang Android " + v + " — đang tạo (2–5 phút). Xong thì máy cũ và dữ liệu cũ tự xoá.",
                        "New Android " + v + " phone — being created (2–5 min). The old phone and its data are then removed.");
        }
        boolean other = !p.isNull("avoid_node") && !p.optString("avoid_node", "").isEmpty();   // SQL v67: đổi sang máy chủ khác
        if ("wait-old".equals(p.optString("node")))
            return Ui.L("Đang xoá máy cũ… xoá xong tự tạo máy Android " + v + (other ? " ở máy chủ khác" : "") + " (2–5 phút).",
                    "Deleting the old phone… the Android " + v + " phone is created" + (other ? " on another server" : "") + " right after (2–5 min).");
        String e = p.optString("error", "");
        return Ui.L("Máy cũ đã xoá — đang tạo máy Android " + v + (other ? " ở máy chủ khác" : "") + " (2–5 phút).",
                    "Old phone deleted — creating the Android " + v + " phone" + (other ? " on another server" : "") + " (2–5 min).")
                + (e.startsWith("Đổi Android:") ? "\n" + Ui.srv(e) : "");
    }

    /** Ghi chú lỗi đổi Android còn lưu trên máy cũ (máy vẫn chạy) — null nếu không có. */
    static String failNote(JSONObject p) {
        String e = p.optString("error", "");
        return "active".equals(p.optString("status")) && (e.startsWith("Đổi Android") || e.startsWith("Đổi máy chủ")) ? Ui.srv(e) : null;
    }

    /** Mở hộp thoại đổi Android. done chạy sau khi máy chủ nhận lệnh (tải lại danh sách / rời màn điều khiển). */
    /** Số lần đổi tối đa trong 24 giờ (SQL v67: settings.switch_limit, mặc định 3). */
    static int limit(JSONObject site) {
        String x = site == null ? "" : site.optString("switch_limit", "").trim();
        try { return x.matches("\\d{1,2}") ? Math.max(1, Math.min(50, Integer.parseInt(x))) : 3; } catch (Exception e) { return 3; }
    }

    /** Đã đổi bao nhiêu lần trong 24 giờ (máy MỚI của lệnh đổi — cột replaces — tạo trong 24 giờ, mọi trạng thái; như SQL đếm). Lỗi mạng → 0. */
    static int used() {
        try {
            String since = new java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", java.util.Locale.US) {{ setTimeZone(java.util.TimeZone.getTimeZone("UTC")); }}
                    .format(new java.util.Date(System.currentTimeMillis() - 86400000L));
            Object r = Api.get("cloud_phones?user_id=eq." + Api.uid + "&replaces=not.is.null&created_at=gte." + since + "&select=id");
            return r instanceof JSONArray ? ((JSONArray) r).length() : 0;
        } catch (Exception e) { return 0; }
    }

    static final String SRV = "srv";                                 // 28/11 · SQL v67: giữ Android đang dùng, chỉ sang máy chủ khác

    static void open(Activity a, JSONObject p, JSONObject price, JSONObject status, boolean admin, Runnable done) {
        open(a, p, price, status, admin, done, false);
    }

    static void open(Activity a, JSONObject p, JSONObject price, JSONObject status, boolean admin, Runnable done, boolean srvFirst) {
        final String now = cur(p), pid = p.optString("id");
        final int R0 = p.optInt("ram"), C0 = p.optInt("cpu");
        final int[] Q = paid(p);                                    // 22/11 · v49: máy mới lấy theo cấu hình ĐÃ MUA
        final boolean keep = p.has("paid_ram");                      // đã chạy SQL v49
        final String full = fullAnd(price, p);
        java.util.List<String> vs = versions(price);
        final boolean canSrv = vs.contains(now);
        final String[] sel = {srvFirst && canSrv ? SRV : null};
        vs.remove(now);

        LinearLayout c = Ui.col(a, 12);
        long exp = MainActivity.parseTime(p.optString("expires_at"));
        c.addView(Ui.muted(a, Ui.L("Đang chạy: Android ", "Now: Android ") + now + " · " + R0 + "GB · " + C0 + Ui.L(" nhân", " cores") + paidTag(p)
                + (exp > 0 ? " · " + MainActivity.left(exp) : "")));
        if (vs.isEmpty() && !canSrv) {
            c.addView(Ui.text(a, Ui.L("Hiện chưa có bản Android nào khác để đổi.", "No other Android version is available right now."), 14, Ui.FG, false));
            Ui.sheet(a, "🤖 " + Ui.L("Đổi Android", "Switch Android"), c).show();
            return;
        }
        TextView left = Ui.muted(a, "");
        if (!admin) c.addView(left);
        c.addView(Ui.text(a, Ui.L("Chọn bản Android mới, hoặc giữ Android này mà sang máy chủ khác", "Pick a new Android version, or keep this one on another server"), 14, Ui.FG, true));
        Ui.Wrap w = new Ui.Wrap(a, 8);
        c.addView(w, Ui.fill());
        TextView note = Ui.text(a, "", 13.5f, Ui.FG, false);
        LinearLayout nb = Ui.card(a);
        nb.addView(note, Ui.fill());
        c.addView(nb, Ui.fill());

        // Cảnh báo mất dữ liệu: viền đỏ, chữ đỏ
        LinearLayout warn = Ui.col(a, 6);
        warn.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
        warn.setBackground(Ui.round(Color.argb(28, 255, 107, 129), 14, Color.argb(170, 255, 107, 129)));
        warn.addView(Ui.text(a, "⚠️ " + Ui.L("Đổi Android / máy chủ = máy MỚI, mất sạch dữ liệu", "Switching Android / server = a NEW phone, all data is lost"), 15, Ui.BAD, true));
        warn.addView(Ui.text(a, Ui.L("Bấm Đổi là máy cũ bị XOÁ NGAY cùng TOÀN BỘ dữ liệu trong máy (app đã cài, tài khoản, game đã đăng nhập, ảnh, tệp) — không mở được nữa, không khôi phục được. Xoá xong mới tạo máy mới. Hãy sao lưu / ghi lại tài khoản trước khi đổi.",
                "The old phone and ALL its data (installed apps, accounts, logged-in games, photos, files) are DELETED RIGHT AWAY — it can't be opened any more and can't be recovered. The new phone is created after that. Back up / note your accounts first."), 13.5f, Ui.BAD, false));
        c.addView(warn, Ui.fill());
        CheckBox ok = new CheckBox(a);
        ok.setText(Ui.L("Tôi hiểu, toàn bộ dữ liệu trong máy sẽ bị xoá", "I understand all data on this phone will be erased"));
        ok.setTextColor(Ui.FG);
        ok.setTextSize(Ui.sp(14));
        ok.setButtonTintList(ColorStateList.valueOf(Ui.BAD));
        c.addView(ok, Ui.fill());
        c.addView(Ui.muted(a, Ui.L("Miễn phí · giữ nguyên hạn còn lại · tối đa " + limit(Api.siteData) + " lần / 24 giờ (đổi Android và đổi máy chủ tính chung). Máy mới tự vào máy chủ còn trống nhất, có sau khoảng 2–5 phút.",
                "Free · keeps the remaining time · up to " + limit(Api.siteData) + " times / 24 hours (Android and server switches count together). The new phone goes to the emptiest server, ready in about 2–5 minutes.")));
        TextView err = Ui.text(a, "", 13, Ui.BAD, false);
        err.setVisibility(View.GONE);
        c.addView(err, Ui.fill());
        Button go = Ui.button(a, Ui.L("Chọn bản Android", "Pick a version"), Ui.DANGER);
        c.addView(go, Ui.fill());

        Runnable draw = () -> {
            for (int i = 0; i < w.getChildCount(); i++) {
                TextView ch = (TextView) w.getChildAt(i);
                String v = (String) ch.getTag();
                if (SRV.equals(v)) { Ui.setChip(ch, SRV.equals(sel[0])); continue; }
                int[] l = lim(price, v);
                String y = why(status, v, Math.min(Q[0], l[0]), Math.min(Q[1], l[1]), admin);
                ch.setText("Android " + v + "\n" + ("off".equals(y) ? Ui.L("Bảo trì", "Unavailable") : "full".equals(y) ? Ui.L("Hết chỗ", "Full") : MainActivity.andHint(v)));
                Ui.setChip(ch, v.equals(sel[0]));
                ch.setEnabled(y.isEmpty());
                ch.setAlpha(y.isEmpty() ? 1f : .4f);
            }
            if (sel[0] == null) {
                note.setText(Ui.L("Máy mới giữ nguyên RAM, CPU, độ phân giải, FPS và hạn còn lại.", "The new phone keeps RAM, CPU, resolution, FPS and the remaining time."));
            } else {
                final boolean srv = SRV.equals(sel[0]);
                final String av = srv ? now : sel[0];
                int[] l = lim(price, av);
                int nr = Math.min(Q[0], l[0]), nc = Math.min(Q[1], l[1]);
                StringBuilder s = new StringBuilder();
                s.append(Ui.L("Máy mới: Android ", "New phone: Android ")).append(av).append(" · ").append(nr).append("GB · ").append(nc).append(Ui.L(" nhân", " cores"))
                        .append(srv ? Ui.L(" · ở máy chủ khác (không tạo lại ở máy chủ đang dùng)", " · on another server (never back on the current one)") : "")
                        .append(exp > 0 ? Ui.L(" · hạn đến ", " · until ") + MainActivity.fdate(exp) : "");
                if ((nr < Q[0] || nc < Q[1]) && keep)
                    s.append("\n").append(Ui.L("Android " + sel[0] + " tối đa " + l[0] + "GB · " + l[1] + " nhân mỗi máy → máy mới TẠM chạy " + nr + "GB · " + nc + " nhân. Cấu hình đã mua " + Q[0] + "GB · " + Q[1] + " nhân vẫn được giữ" + (full.isEmpty() ? "." : " — đổi sang " + full + " là trả đủ."),
                            "Android " + sel[0] + " allows up to " + l[0] + "GB · " + l[1] + " cores per phone → the new phone TEMPORARILY runs " + nr + "GB · " + nc + " cores. The " + Q[0] + "GB · " + Q[1] + " cores you bought are kept" + (full.isEmpty() ? "." : " — switch to " + full + " to get them back.")));
                else if (nr < Q[0] || nc < Q[1])
                    s.append("\n").append(Ui.L("Android " + sel[0] + " tối đa " + l[0] + "GB · " + l[1] + " nhân mỗi máy → máy mới tự hạ còn " + nr + "GB · " + nc + " nhân (không hoàn tiền phần chênh).",
                            "Android " + sel[0] + " allows up to " + l[0] + "GB · " + l[1] + " cores per phone → the new phone is reduced to " + nr + "GB · " + nc + " cores (no refund for the difference)."));
                else if (nr > R0 || nc > C0)
                    s.append("\n").append(Ui.L("✅ Trả đủ cấu hình đã mua.", "✅ Full config you bought is restored."));
                if ("15".equals(av) && !srv)
                    s.append("\n").append(Ui.L("💡 Android 15 có máy chưa vào được Google / Play Store — cần Google thì chọn Android 12.",
                            "💡 Google / Play Store may not work on Android 15 — pick Android 12 if you need Google."));
                note.setText(s.toString());
            }
            boolean can = sel[0] != null && ok.isChecked();
            go.setText(sel[0] == null ? Ui.L("Chọn bản Android", "Pick a version")
                    : SRV.equals(sel[0]) ? Ui.L("Đổi sang máy chủ khác", "Move to another server") : Ui.L("Đổi sang Android ", "Switch to Android ") + sel[0]);
            go.setEnabled(can);
            go.setAlpha(can ? 1f : .45f);
        };
        if (canSrv) {
            TextView ch = Ui.chip(a, "🔀 " + Ui.L("Giữ Android " + now + "\nmáy chủ khác", "Keep Android " + now + "\nother server"), false);
            ch.setTextSize(Ui.sp(13));
            ch.setTag(SRV);
            ch.setOnClickListener(x -> { sel[0] = SRV; err.setVisibility(View.GONE); draw.run(); });
            w.addView(ch);
        }
        for (String v : vs) {
            TextView ch = Ui.chip(a, "Android " + v, false);
            ch.setTextSize(Ui.sp(13));
            ch.setTag(v);
            ch.setOnClickListener(x -> { sel[0] = (String) x.getTag(); err.setVisibility(View.GONE); draw.run(); });
            w.addView(ch);
        }
        ok.setOnCheckedChangeListener((b, on) -> draw.run());
        Dialog d = Ui.sheet(a, (srvFirst ? "🔀 " + Ui.L("Đổi máy chủ — ", "Switch server — ") : "🤖 " + Ui.L("Đổi Android / máy chủ — ", "Switch Android / server — ")) + p.optString("name"), c);
        if (!admin) Api.bg(() -> new int[]{limit(Api.siteData), used()}, r -> {
            int[] q = (int[]) r;
            left.setText(Ui.L("Còn " + Math.max(0, q[0] - q[1]) + "/" + q[0] + " lượt đổi trong 24 giờ.", Math.max(0, q[0] - q[1]) + "/" + q[0] + " switches left in 24 hours."));
        }, m -> left.setText(""));
        go.setOnClickListener(v -> {
            if (sel[0] == null || !ok.isChecked()) return;
            final boolean srv = SRV.equals(sel[0]);
            final String to = srv ? now : sel[0];
            go.setEnabled(false);
            go.setText(Ui.L("Đang gửi lệnh…", "Sending…"));
            Api.bg(() -> srv ? Api.rpc("cloudphone_change_server", new JSONObject().put("p_id", pid))
                             : Api.rpc("cloudphone_switch_android", new JSONObject().put("p_id", pid).put("p_android", to)), r -> {
                d.dismiss();
                JSONObject o = r instanceof JSONObject ? (JSONObject) r : new JSONObject();
                String cfg = o.optInt("ram", Math.min(Q[0], lim(price, to)[0])) + "GB · " + o.optInt("cpu", Math.min(Q[1], lim(price, to)[1]));
                Ui.toast(a, Ui.L("🤖 Đang xoá máy cũ… xoá xong tự tạo máy Android " + to + " (" + cfg + " nhân)" + (srv ? " ở máy chủ khác" : "") + ", khoảng 2–5 phút.",
                        "🤖 Deleting the old phone… then creating the Android " + to + " phone (" + cfg + " cores)" + (srv ? " on another server" : "") + ", about 2–5 minutes."));
                if (done != null) done.run();
            }, m -> {
                if (srv && m != null && m.matches("(?s).*(cloudphone_change_server|schema cache|does not exist|Could not find).*"))
                    m = Ui.L("Tính năng đang cập nhật — thử lại sau ít phút.", "This option is being updated — try again in a few minutes.");
                err.setText(m);
                err.setVisibility(View.VISIBLE);
                draw.run();
            });
        });
        draw.run();
        d.show();
    }
}

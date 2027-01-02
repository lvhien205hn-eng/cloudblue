package shop.blueroblox.app;

import android.app.Activity;
import android.app.Dialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.drawable.GradientDrawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.InputType;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.widget.Button;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.RadioGroup;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.ImageView;
import android.util.Base64;
import android.graphics.BitmapFactory;
import android.graphics.Bitmap;
import android.graphics.RectF;
import android.graphics.Paint;
import android.graphics.Color;
import android.graphics.Canvas;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * 30/11 v2 · ⚡ TỰ ĐỘNG CLICK (OSLink-style) cho App Android CloudBlue.
 * - Sửa màu theo giao diện Sáng / Tối (Ui.PANEL2 / Ui.FG / Ui.MUTED).
 * - Hỗ trợ chạy đơn (ControlActivity) & chạy đồng bộ nhiều máy (MultiActivity).
 * - Tự đồng bộ kịch bản lên tài khoản Supabase (user_macros_get / user_macros_save — SQL v75) để dùng chung Web / PC / Android.
 */
final class MacroTool {
    interface Host {
        List<StreamClient> targets();
        List<String> targetIds();
        String apiBase(String phoneId);
        default boolean isPc() { return false; }
        default boolean sendPcMacro(JSONObject body) { return false; }
        void toast(String msg);
    }
    private final java.util.concurrent.ConcurrentHashMap<Integer, java.util.concurrent.CountDownLatch> pcWait = new java.util.concurrent.ConcurrentHashMap<>();
    private final java.util.concurrent.ConcurrentHashMap<Integer, JSONObject> pcRes = new java.util.concurrent.ConcurrentHashMap<>();
    private final java.util.concurrent.atomic.AtomicInteger pcSeq = new java.util.concurrent.atomic.AtomicInteger(1);

    public void onRelayReply(JSONObject r) {
        if (r == null || !r.has("_req")) return;
        int req = r.optInt("_req", -1);
        java.util.concurrent.CountDownLatch l = pcWait.get(req);
        if (l != null) { pcRes.put(req, r); l.countDown(); }
    }

    private JSONObject pcRpc(JSONObject body) {
        return pcRpc(body, 8);
    }

    // 02/01 · #173: gọi lệnh sang máy PC có thời gian chờ dài (VD đổi IP cần 70 giây)
    JSONObject pcRpc(JSONObject body, int giay) {
        try {
            int rid = pcSeq.getAndIncrement();
            JSONObject q = new JSONObject(body.toString());
            q.put("_req", rid);
            java.util.concurrent.CountDownLatch l = new java.util.concurrent.CountDownLatch(1);
            pcWait.put(rid, l);
            if (!host.sendPcMacro(q)) { pcWait.remove(rid); return null; }
            l.await(giay > 0 ? giay : 8, java.util.concurrent.TimeUnit.SECONDS);
            pcWait.remove(rid);
            return pcRes.remove(rid);
        } catch (Exception e) { return null; }
    }

    private static final String PREF = "cb_macros_pref";
    private static final String KEY_LIST = "list_v1";
    private static final String KEY_IMGS = "imgs_v1";

    private final Activity ctx;
    private final Host host;
    private final Handler h = new Handler(Looper.getMainLooper());
    private final SharedPreferences sp;
    private final List<JSONObject> list = new ArrayList<>();
    private final List<JSONObject> imgs = new ArrayList<>();
    private int curTab = 0;

    private LinearLayout bar;
    private TextView barDot, barTxt, barPause, barStop;
    private View ovlView;
    private boolean showOvl = false;
    private float cropX0 = -1f, cropY0 = -1f, cropX1 = -1f, cropY1 = -1f;
    private float hitNx = -1f, hitNy = -1f, hitNw = 0.09f, hitNh = 0.07f;
    private String hitLabel = "";
    private JSONObject draftSample = null;
    private final Runnable clearHitR = () -> { hitNx = -1f; if (ovlView != null) ovlView.invalidate(); };

    private String mode = "";
    private boolean paused = false;

    private long recT0 = 0, recPauseT = 0, recPauseSum = 0;
    private final long[] recLastMove = new long[10];
    private JSONArray recEv = new JSONArray();

    private int playRunId = 0;
    private int playLoop = 0;
    private int playIdx = 0;
    private long playStartWall = 0;
    private JSONObject playCur = null;
    private boolean srvPlay = false;
    private final List<String> srvIds = new ArrayList<>();
    private final Runnable pollSrvR = this::pollServerStatus;
    private final Set<Integer> playDown = new HashSet<>();

    private final Runnable tickRec = new Runnable() {
        @Override public void run() {
            if (!"rec".equals(mode)) return;
            updateBar();
            h.postDelayed(this, 400);
        }
    };

    MacroTool(Activity ctx, FrameLayout stage, Host host) {
        this.ctx = ctx;
        this.host = host;
        this.sp = ctx.getSharedPreferences(PREF, Context.MODE_PRIVATE);
        load();
        buildOverlay(stage);
        buildBar(stage);
        pullCloud(null);
        h.postDelayed(pollSrvR, 1500);
    }

    private void load() {
        list.clear();
        try {
            JSONArray a = new JSONArray(sp.getString(KEY_LIST, "[]"));
            for (int i = 0; i < a.length(); i++) {
                JSONObject o = a.optJSONObject(i);
                if (o != null) list.add(o);
            }
        } catch (Exception ignored) { }
        imgs.clear();
        try {
            JSONArray a2 = new JSONArray(sp.getString(KEY_IMGS, "[]"));
            for (int i = 0; i < a2.length(); i++) {
                JSONObject o = a2.optJSONObject(i);
                if (o != null) imgs.add(o);
            }
        } catch (Exception ignored) { }
    }

    private void save() {
        JSONArray a = new JSONArray();
        for (JSONObject o : list) a.put(o);
        JSONArray a2 = new JSONArray();
        for (JSONObject o : imgs) a2.put(o);
        sp.edit().putString(KEY_LIST, a.toString()).putString(KEY_IMGS, a2.toString()).apply();
        pushCloud(a, a2);
    }

    private void pushCloud(final JSONArray snap, final JSONArray snapImgs) {
        new Thread(() -> {
            try {
                JSONObject payload = new JSONObject();
                payload.put("v", 1);
                payload.put("macros", snap);
                payload.put("imgs", snapImgs);
                JSONObject args = new JSONObject();
                args.put("p_data", payload);
                Api.rpc("user_macros_save", args);
            } catch (Exception ignored) { }
        }).start();
    }

    private void pullCloud(final Runnable onUpdated) {
        new Thread(() -> {
            try {
                Object res = Api.rpc("user_macros_get", new JSONObject());
                if (!(res instanceof JSONObject)) return;
                JSONArray remote = ((JSONObject) res).optJSONArray("macros");
                if (remote == null || remote.length() == 0) return;
                h.post(() -> {
                    boolean changed = false;
                    Set<String> seen = new HashSet<>();
                    for (JSONObject o : list) seen.add(o.optString("id", ""));
                    for (int i = 0; i < remote.length(); i++) {
                        JSONObject r = remote.optJSONObject(i);
                        if (r == null) continue;
                        String rid = r.optString("id", "");
                        if (!rid.isEmpty() && !seen.contains(rid)) {
                            list.add(r);
                            seen.add(rid);
                            changed = true;
                        }
                    }
                    JSONArray remoteImgs = ((JSONObject) res).optJSONArray("imgs");
                    if (remoteImgs != null) {
                        Set<String> seenI = new HashSet<>();
                        for (JSONObject o : imgs) seenI.add(o.optString("id", ""));
                        for (int i = 0; i < remoteImgs.length(); i++) {
                            JSONObject r = remoteImgs.optJSONObject(i);
                            if (r != null && !r.optString("id", "").isEmpty() && !seenI.contains(r.optString("id"))) {
                                imgs.add(r); seenI.add(r.optString("id")); changed = true;
                            }
                        }
                    }
                    if (changed) {
                        JSONArray a = new JSONArray();
                        for (JSONObject o : list) a.put(o);
                        JSONArray a2 = new JSONArray();
                        for (JSONObject o : imgs) a2.put(o);
                        sp.edit().putString(KEY_LIST, a.toString()).putString(KEY_IMGS, a2.toString()).apply();
                        if (onUpdated != null) onUpdated.run();
                    }
                });
            } catch (Exception ignored) { }
        }).start();
    }

    private void buildOverlay(FrameLayout stage) {
        ovlView = new View(ctx) {
            private final Paint pBox = new Paint(Paint.ANTI_ALIAS_FLAG);
            private final Paint pFill = new Paint(Paint.ANTI_ALIAS_FLAG);
            private final Paint pTxt = new Paint(Paint.ANTI_ALIAS_FLAG);
            private final Paint pBg = new Paint(Paint.ANTI_ALIAS_FLAG);
            @Override protected void onDraw(Canvas cv) {
                super.onDraw(cv);
                int W = getWidth(), H = getHeight();
                if (W <= 0 || H <= 0) return;
                float m = Math.min(W, H);
                pTxt.setTextSize(Ui.dp(11));
                pTxt.setTypeface(Ui.font(Ui.W700));                       // 12/12a: Be Vietnam Pro nét đậm thật (không làm đậm giả)
                pBg.setStyle(Paint.Style.FILL);
                pBg.setColor(0xDD060C22);

                if (showOvl || "img".equals(mode)) {
                    for (int i = 0; i < imgs.size(); i++) {
                        JSONObject r = imgs.get(i);
                        if (!r.optBoolean("on", true)) continue;
                        float nx = (float) r.optDouble("nx", 0.5), ny = (float) r.optDouble("ny", 0.5);
                        float nw = (float) r.optDouble("nw", 0.09), nh = (float) r.optDouble("nh", 0.07);
                        float bw = Math.max(Ui.dp(28), nw * m), bh = Math.max(Ui.dp(28), nh * m);
                        float l = Math.max(2f, Math.min(W - bw - 2f, nx * W - bw / 2f));
                        float t = Math.max(2f, Math.min(H - bh - 2f, ny * H - bh / 2f));
                        RectF rc = new RectF(l, t, l + bw, t + bh);
                        pFill.setStyle(Paint.Style.FILL); pFill.setColor(0x2830D158);
                        pBox.setStyle(Paint.Style.STROKE); pBox.setStrokeWidth(Ui.dp(2)); pBox.setColor(0xFF30D158);
                        cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pFill);
                        cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pBox);
                        String lbl = "#" + (i + 1) + " " + r.optString("name", "Hình");
                        float tw = pTxt.measureText(lbl) + Ui.dp(10);
                        float ly = Math.max(Ui.dp(18), t - Ui.dp(4));
                        cv.drawRoundRect(new RectF(l, ly - Ui.dp(15), l + tw, ly + Ui.dp(2)), Ui.dp(4), Ui.dp(4), pBg);
                        pTxt.setColor(0xFF7EE787);
                        cv.drawText(lbl, l + Ui.dp(5), ly - Ui.dp(3), pTxt);
                        if ("click_xy".equals(r.optString("act", ""))) {
                            float tx = (float) r.optDouble("tx", nx) * W, ty = (float) r.optDouble("ty", ny) * H;
                            pFill.setColor(0x44FF453A); pBox.setColor(0xFFFF453A);
                            cv.drawCircle(tx, ty, Ui.dp(12), pFill);
                            cv.drawCircle(tx, ty, Ui.dp(12), pBox);
                            pTxt.setColor(0xFFFFB4AE);
                            cv.drawText("🎯 #" + (i + 1), tx + Ui.dp(14), ty + Ui.dp(4), pTxt);
                        }
                    }
                }
                if (cropX0 >= 0f && cropX1 >= 0f) {
                    float l = Math.min(cropX0, cropX1) * W, t = Math.min(cropY0, cropY1) * H;
                    float r2 = Math.max(cropX0, cropX1) * W, b2 = Math.max(cropY0, cropY1) * H;
                    if (r2 - l < Ui.dp(32)) { float cx = (l + r2) / 2f; l = cx - Ui.dp(24); r2 = cx + Ui.dp(24); }
                    if (b2 - t < Ui.dp(32)) { float cy = (t + b2) / 2f; t = cy - Ui.dp(20); b2 = cy + Ui.dp(20); }
                    RectF rc = new RectF(l, t, r2, b2);
                    pFill.setStyle(Paint.Style.FILL); pFill.setColor(0x3364D2FF);
                    pBox.setStyle(Paint.Style.STROKE); pBox.setStrokeWidth(Ui.dp(2)); pBox.setColor(0xFF64D2FF);
                    cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pFill);
                    cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pBox);
                }
                if (hitNx >= 0f) {
                    float bw = Math.max(Ui.dp(32), hitNw * m), bh = Math.max(Ui.dp(32), hitNh * m);
                    float l = Math.max(2f, Math.min(W - bw - 2f, hitNx * W - bw / 2f));
                    float t = Math.max(2f, Math.min(H - bh - 2f, hitNy * H - bh / 2f));
                    RectF rc = new RectF(l, t, l + bw, t + bh);
                    pFill.setStyle(Paint.Style.FILL); pFill.setColor(0x5530D158);
                    pBox.setStyle(Paint.Style.STROKE); pBox.setStrokeWidth(Ui.dp(3)); pBox.setColor(0xFF30D158);
                    cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pFill);
                    cv.drawRoundRect(rc, Ui.dp(6), Ui.dp(6), pBox);
                    if (!hitLabel.isEmpty()) {
                        float tw = pTxt.measureText(hitLabel) + Ui.dp(10);
                        float ly = Math.max(Ui.dp(18), t - Ui.dp(4));
                        cv.drawRoundRect(new RectF(l, ly - Ui.dp(15), l + tw, ly + Ui.dp(2)), Ui.dp(4), Ui.dp(4), pBg);
                        pTxt.setColor(0xFF7EE787);
                        cv.drawText(hitLabel, l + Ui.dp(5), ly - Ui.dp(3), pTxt);
                    }
                }
            }
        };
        ovlView.setClickable(false);
        ovlView.setFocusable(false);
        stage.addView(ovlView, new FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT));
    }

    private void refreshOvl() {
        if (ovlView != null) ovlView.invalidate();
    }

    private void testRuleLive(final JSONObject rule) {
        List<String> ids = host.targetIds();
        if (ids == null || ids.isEmpty()) { host.toast(Ui.L("Chưa xác định được máy.", "No phone.")); return; }
        final String pid = ids.get(0);
        host.toast(Ui.L("⏳ Đang chụp màn hình và kiểm tra độ khớp…", "⏳ Testing image match…"));
        new Thread(() -> {
            try {
                JSONObject body = new JSONObject();
                body.put("do", "test_rule");
                body.put("rule", rule);
                JSONObject r = host.isPc() ? pcRpc(body) : Api.cpAt(resolveBase(pid), "POST", pid + "/macro", body);
                h.post(() -> {
                    if (r != null && r.optBoolean("ok", false)) {
                        boolean ok = r.optBoolean("found", false);
                        double sim = r.optDouble("sim", 0);
                        double msim = r.optDouble("min_sim", 78);
                        double fx = r.optDouble("nx", 0.5), fy = r.optDouble("ny", 0.5);
                        if (ok) {
                            hitNx = (float) fx; hitNy = (float) fy;
                            hitNw = (float) rule.optDouble("nw", 0.09); hitNh = (float) rule.optDouble("nh", 0.07);
                            hitLabel = "✅ Khớp " + Math.round(sim) + "%";
                            refreshOvl();
                            h.removeCallbacks(clearHitR);
                            h.postDelayed(clearHitR, 3000);
                            host.toast("✅ Phát hiện! Độ giống " + sim + "% tại X=" + Math.round(fx * 100) + "%, Y=" + Math.round(fy * 100) + "%");
                        } else {
                            host.toast("❌ Chưa thấy (cao nhất " + sim + "% / cần ≥" + msim + "%) — thử hạ Độ giống xuống ~70% hoặc khoanh lại.");
                        }
                    } else {
                        host.toast(Ui.L("Chưa thử được — hãy cập nhật máy chủ lên 30/11i.", "Update server to 30/11i first."));
                    }
                });
            } catch (Exception e) {
                h.post(() -> host.toast(Ui.L("Chưa thử được — kiểm tra máy chủ 30/11i.", "Test failed.")));
            }
        }).start();
    }

    private void buildBar(FrameLayout stage) {
        bar = Ui.row(ctx, 8);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(Ui.dp(12), Ui.dp(6), Ui.dp(8), Ui.dp(6));
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(0xEB070C22);
        bg.setCornerRadius(Ui.dp(20));
        bg.setStroke(Ui.dp(1), 0x706EA0FF);
        bar.setBackground(bg);

        barDot = Ui.text(ctx, "●", 12, 0xFFFF453A, true);
        barTxt = Ui.text(ctx, "", 13, 0xFFEAF1FF, true);
        barPause = makePillBtn("⏸", 0x22FFFFFF, 0xFFFFFFFF);
        barPause.setOnClickListener(v -> togglePause());
        barStop = makePillBtn("⏹ " + Ui.L("Dừng", "Stop"), 0x44FF453A, 0xFFFFD5D2);
        barStop.setOnClickListener(v -> stopAll(false));

        bar.addView(barDot, Ui.wrap());
        bar.addView(barTxt, Ui.wrap());
        bar.addView(barPause, Ui.wrap());
        bar.addView(barStop, Ui.wrap());
        bar.setVisibility(View.GONE);

        bar.setOnTouchListener(new View.OnTouchListener() {
            float sx, sy, ox, oy; boolean moved;
            @Override public boolean onTouch(View v, MotionEvent e) {
                switch (e.getActionMasked()) {
                    case MotionEvent.ACTION_DOWN:
                        sx = e.getRawX(); sy = e.getRawY(); ox = v.getX(); oy = v.getY(); moved = false;
                        return true;
                    case MotionEvent.ACTION_MOVE: {
                        float dx = e.getRawX() - sx, dy = e.getRawY() - sy;
                        if (!moved && Math.hypot(dx, dy) < ViewConfiguration.get(ctx).getScaledTouchSlop()) return true;
                        moved = true;
                        v.setX(Math.max(0, Math.min(Math.max(0, stage.getWidth() - v.getWidth()), ox + dx)));
                        v.setY(Math.max(0, Math.min(Math.max(0, stage.getHeight() - v.getHeight()), oy + dy)));
                        return true;
                    }
                    case MotionEvent.ACTION_UP:
                    case MotionEvent.ACTION_CANCEL:
                        if (moved) {
                            int W = stage.getWidth() - v.getWidth(), H = stage.getHeight() - v.getHeight();
                            if (W > 0 && H > 0) sp.edit().putFloat("mcbar_x", v.getX() / W).putFloat("mcbar_y", v.getY() / H).apply();
                        }
                        return true;
                }
                return false;
            }
        });
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START);
        stage.addView(bar, lp);
        Runnable restoreBar = () -> {
            int W = stage.getWidth() - bar.getWidth(), H = stage.getHeight() - bar.getHeight();
            if (W <= 0 || H <= 0) return;
            bar.setX(W * Math.max(0f, Math.min(1f, sp.getFloat("mcbar_x", 0.5f))));
            bar.setY(H * Math.max(0f, Math.min(1f, sp.getFloat("mcbar_y", 0.02f))));
        };
        bar.post(restoreBar);
        stage.addOnLayoutChangeListener((v, l, t, r, bt, ol, ot, or, ob) -> {
            if (r - l != or - ol || bt - t != ob - ot) bar.post(restoreBar);
        });
    }

    private TextView makePillBtn(String t, int bgCol, int fgCol) {
        TextView tv = Ui.text(ctx, t, 12, fgCol, true);
        tv.setPadding(Ui.dp(10), Ui.dp(5), Ui.dp(10), Ui.dp(5));
        GradientDrawable d = new GradientDrawable();
        d.setColor(bgCol);
        d.setCornerRadius(Ui.dp(10));
        tv.setBackground(d);
        return tv;
    }

    void onMirrorTouch(int action, int pointer, float nx, float ny) {
        if ("pickxy".equals(mode)) {
            if (action == StreamClient.TOUCH_DOWN && draftSample != null) {
                try {
                    draftSample.put("tx", Math.round(clamp(nx) * 10000.0) / 10000.0);
                    draftSample.put("ty", Math.round(clamp(ny) * 10000.0) / 10000.0);
                    draftSample.put("_forceAct", "click_xy");
                } catch (Exception ignored) { }
                mode = ""; updateBar(); refreshOvl();
                host.toast("📍 Đã chọn điểm bấm X=" + Math.round(clamp(nx) * 100) + "%, Y=" + Math.round(clamp(ny) * 100) + "%");
                openImgRuleSheet(draftSample);
            }
            return;
        }
        if ("pick".equals(mode)) {
            float cx = clamp(nx), cy = clamp(ny);
            if (action == StreamClient.TOUCH_DOWN) {
                cropX0 = cx; cropY0 = cy; cropX1 = cx; cropY1 = cy;
                refreshOvl();
            } else if (action == StreamClient.TOUCH_MOVE && cropX0 >= 0f) {
                cropX1 = cx; cropY1 = cy;
                refreshOvl();
            } else if (action == StreamClient.TOUCH_UP && cropX0 >= 0f) {
                float dx = Math.abs(cx - cropX0), dy = Math.abs(cy - cropY0);
                boolean dragged = (dx > 0.03f || dy > 0.03f);
                final float sx = dragged ? (cropX0 + cx) / 2f : cx;
                final float sy = dragged ? (cropY0 + cy) / 2f : cy;
                final float nw = dragged ? Math.max(0.05f, Math.min(0.40f, dx)) : 0.09f;
                final float nh = dragged ? Math.max(0.05f, Math.min(0.40f, dy)) : 0.07f;
                cropX0 = cropY0 = cropX1 = cropY1 = -1f;
                mode = ""; updateBar(); refreshOvl();
                final List<String> ids = host.targetIds();
                if (ids == null || ids.isEmpty()) { host.toast(Ui.L("Chưa xác định được máy.", "No phone.")); return; }
                final String pid = ids.get(0);
                host.toast(Ui.L("📷 Đang chụp ảnh mẫu từ màn hình máy…", "📷 Capturing image sample…"));
                new Thread(() -> {
                    try {
                        String q = String.format(Locale.US, "%.4f,%.4f&nw=%.4f&nh=%.4f", sx, sy, nw, nh);
                        JSONObject r = host.isPc() ? pcRpc(new JSONObject().put("do", "sample").put("x", nx).put("y", ny).put("nw", nw).put("nh", nh)) : Api.cpAt(resolveBase(pid), "GET", pid + "/macro?sample=" + q, null);
                        h.post(() -> {
                            if (r != null && r.optBoolean("ok", false)) openImgRuleSheet(r);
                            else host.toast(Ui.L("Máy chủ chưa cập nhật bản 30/11i hoặc chưa chụp được hình.", "Server needs update 30/11i."));
                        });
                    } catch (Exception e) {
                        h.post(() -> host.toast(Ui.L("Chưa lấy được mẫu hình (hãy cập nhật máy chủ lên 30/11i).", "Couldn't sample image (update server to 30/11i).")));
                    }
                }).start();
            }
            return;
        }
        if (!"rec".equals(mode) || paused) return;
        if (pointer < 0 || pointer >= 10) return;
        long t = Math.max(0, SystemClock.uptimeMillis() - recT0 - recPauseSum);
        if (action == StreamClient.TOUCH_MOVE) {
            if (t - recLastMove[pointer] < 25) return;
            recLastMove[pointer] = t;
        }
        try {
            JSONArray ev = new JSONArray();
            ev.put(t);
            ev.put(action);
            ev.put(pointer);
            ev.put(Math.round(clamp(nx) * 10000.0) / 10000.0);
            ev.put(Math.round(clamp(ny) * 10000.0) / 10000.0);
            recEv.put(ev);
        } catch (Exception ignored) { }
    }

    StreamView.Mirror mirror() {
        return new StreamView.Mirror() {
            @Override public void touch(int action, int pointer, float nx, float ny) {
                onMirrorTouch(action, pointer, nx, ny);
            }
            @Override public void scroll(float nx, float ny, int hScroll, int vScroll) { }
        };
    }

    private static float clamp(float v) { return v < 0f ? 0f : (v > 1f ? 1f : v); }

    private static String fmtTime(long ms) {
        long s = Math.max(0, ms / 1000);
        return String.format(Locale.US, "%02d:%02d", s / 60, s % 60);
    }

    private static JSONObject defCfg() {
        JSONObject c = new JSONObject();
        try {
            c.put("mode", "count");
            c.put("count", 1);
            c.put("mins", 30);
            c.put("gap", 1.0);
            c.put("speed", 1.0);
        } catch (Exception ignored) { }
        return c;
    }

    private static String cfgDesc(JSONObject c) {
        if (c == null) c = defCfg();
        String m = c.optString("mode", "count");
        String lm = "forever".equals(m) ? Ui.L("Lặp vô hạn", "Loop forever")
                : "time".equals(m) ? Ui.L("Lặp " + c.optInt("mins", 30) + " phút", "Run " + c.optInt("mins", 30) + "m")
                : Ui.L("Lặp " + c.optInt("count", 1) + " lần", "Loop " + c.optInt("count", 1) + "x");
        return lm + " · " + Ui.L("nghỉ ", "gap ") + c.optDouble("gap", 1.0) + "s · " + c.optDouble("speed", 1.0) + "x";
    }

    private void updateBar() {
        if (mode.isEmpty()) {
            bar.setVisibility(View.GONE);
            return;
        }
        bar.setVisibility(View.VISIBLE);
        barPause.setText(paused ? "▶" : "⏸");
        if ("rec".equals(mode)) {
            barDot.setTextColor(paused ? 0x88FF453A : 0xFFFF453A);
            long extra = paused ? (SystemClock.uptimeMillis() - recPauseT) : 0;
            long el = Math.max(0, SystemClock.uptimeMillis() - recT0 - recPauseSum - extra);
            barTxt.setText((paused ? Ui.L("Tạm dừng ghi ", "Paused ") : Ui.L("Đang ghi ", "Recording "))
                    + fmtTime(el) + " · " + recEv.length());
        } else if ("play".equals(mode)) {
            barDot.setTextColor(paused ? 0x8830D158 : 0xFF30D158);
            List<StreamClient> ts = host.targets();
            int cnt = srvPlay ? srvIds.size() : (ts == null ? 0 : ts.size());
            String nStr = cnt > 1 ? (" (" + cnt + " " + Ui.L("máy", "phones") + ")") : "";
            String tag = srvPlay ? " 24/7" : "";
            barTxt.setText((paused ? Ui.L("Tạm dừng" + tag + " · lần ", "Paused" + tag + " · #") : Ui.L("Đang chạy" + tag + " lần ", "Running" + tag + " #")) + playLoop + nStr);
        } else if ("pick".equals(mode) || "pickxy".equals(mode)) {
            barDot.setTextColor(0xFF64D2FF);
            barPause.setVisibility(View.GONE);
            barTxt.setText(Ui.L("Chạm vào vị trí nút/hình cần canh…", "Tap target point on screen…"));
            return;
        } else if ("img".equals(mode)) {
            barDot.setTextColor(0xFF64D2FF);
            barPause.setVisibility(View.GONE);
            barTxt.setText(Ui.L("Canh hình 24/7 · đã bấm ", "Image watch 24/7 · ") + playLoop);
            return;
        }
        barPause.setVisibility(View.VISIBLE);
    }

    private void sendTouchAll(int act, int ptr, float nx, float ny) {
        List<StreamClient> ts = host.targets();
        if (ts == null) return;
        float cx = clamp(nx), cy = clamp(ny);
        for (StreamClient c : ts) {
            if (c != null) c.touch(act, ptr, cx, cy);
        }
    }

    private void releaseHeld() {
        for (int ptr : playDown) sendTouchAll(StreamClient.TOUCH_UP, ptr, 0.5f, 0.5f);
        playDown.clear();
    }

    void startRec() {
        stopAll(true);
        mode = "rec";
        paused = false;
        recT0 = SystemClock.uptimeMillis();
        recPauseSum = 0;
        for (int i = 0; i < recLastMove.length; i++) recLastMove[i] = -999;
        recEv = new JSONArray();
        updateBar();
        h.removeCallbacks(tickRec);
        h.postDelayed(tickRec, 400);
        host.toast(Ui.L("Bắt đầu ghi thao tác — bấm ⏹ Dừng trên đầu màn hình khi xong.", "Recording started — tap Stop when done."));
    }

    private void togglePause() {
        if ("rec".equals(mode)) {
            if (!paused) { paused = true; recPauseT = SystemClock.uptimeMillis(); }
            else { recPauseSum += SystemClock.uptimeMillis() - recPauseT; paused = false; }
            updateBar();
        } else if ("play".equals(mode)) {
            paused = !paused;
            if (srvPlay) {
                final String act = paused ? "pause" : "resume";
                final List<String> ids = new ArrayList<>(srvIds);
                new Thread(() -> {
                    for (String pid : ids) {
                        try { JSONObject b = new JSONObject().put("do", act); if (host.isPc()) pcRpc(b); else Api.cpAt(resolveBase(pid), "POST", pid + "/macro", b); } catch (Exception ignored) { }
                    }
                }).start();
            } else {
                if (paused) { playRunId++; releaseHeld(); }
                else { stepPlay(++playRunId); }
            }
            updateBar();
        }
    }

    /** Đang ghi / chạy macro / canh hình / chọn vùng CỤC BỘ (không tính macro 24/7 trên máy chủ). */
    String localBusy() {
        if ("rec".equals(mode)) return "rec";
        if (("play".equals(mode) || "img".equals(mode)) && !srvPlay) return mode;
        if ("pick".equals(mode) || "pickxy".equals(mode)) return "pick";
        return "";
    }

    void stopAll(boolean silent) {
        h.removeCallbacks(tickRec);
        playRunId++;
        String was = mode;
        if ("rec".equals(was)) {
            long extra = paused ? (SystemClock.uptimeMillis() - recPauseT) : 0;
            long dur = Math.max(0, SystemClock.uptimeMillis() - recT0 - recPauseSum - extra);
            JSONArray ev = recEv;
            mode = ""; paused = false; recEv = new JSONArray();
            updateBar();
            if (ev.length() > 0) {
                try {
                    String stamp = new SimpleDateFormat("MM-dd HH:mm", Locale.US).format(new Date());
                    JSONObject item = new JSONObject();
                    item.put("id", "m_" + System.currentTimeMillis());
                    item.put("name", Ui.L("Lịch sử thao tác ", "Recording ") + stamp);
                    item.put("created", System.currentTimeMillis());
                    item.put("dur", dur);
                    item.put("ev", ev);
                    item.put("cfg", defCfg());
                    if (ovlView != null && ovlView.getWidth() > 0 && ovlView.getHeight() > 0) { item.put("src_w", ovlView.getWidth()); item.put("src_h", ovlView.getHeight()); }
                    list.add(0, item);
                    save();
                    if (!silent) {
                        host.toast(Ui.L("Đã ghi hoàn tất (" + ev.length() + " bước)", "Recorded (" + ev.length() + " steps)"));
                        openSheet();
                    }
                } catch (Exception ignored) { }
            } else if (!silent) {
                host.toast(Ui.L("Chưa ghi nhận thao tác chạm nào.", "No touch actions recorded."));
            }
            return;
        }
        h.removeCallbacks(pollSrvR);
        if ("play".equals(was) || "img".equals(was)) {
            if (srvPlay && !silent) {
                final List<String> ids = new ArrayList<>(srvIds);
                new Thread(() -> {
                    for (String pid : ids) {
                        try { JSONObject b = new JSONObject().put("do", "stop"); if (host.isPc()) pcRpc(b); else Api.cpAt(resolveBase(pid), "POST", pid + "/macro", b); } catch (Exception ignored) { }
                    }
                }).start();
            }
            if (!srvPlay) releaseHeld();
        }
        srvPlay = false; srvIds.clear();
        mode = ""; paused = false; playCur = null;
        updateBar();
        if (!silent && "play".equals(was)) host.toast(Ui.L("Đã dừng tự động click.", "Auto click stopped."));
    }

    void pollServerStatus() {
        List<String> ids = host.targetIds();
        if (ids == null || ids.isEmpty()) return;
        final String firstId = ids.get(0);
        new Thread(() -> {
            try {
                JSONObject r = host.isPc() ? pcRpc(new JSONObject().put("do", "status")) : Api.cpAt(host.apiBase(firstId), "GET", firstId + "/macro", null);
                if (r == null) return;
                boolean run = r.optBoolean("running", false);
                h.post(() -> {
                    if (run) {
                        if (!"rec".equals(mode)) {
                            mode = "img".equals(r.optString("kind")) ? "img" : "play"; srvPlay = true; paused = r.optBoolean("paused", false);
                            playLoop = Math.max(1, r.optInt("loop", 1));
                            if (srvIds.isEmpty()) srvIds.addAll(host.targetIds());
                            updateBar();
                            h.removeCallbacks(pollSrvR);
                            h.postDelayed(pollSrvR, 3000);
                        }
                    } else if (srvPlay) {
                        srvPlay = false; srvIds.clear(); mode = ""; paused = false;
                        updateBar();
                    }
                });
            } catch (Exception ignored) { }
        }).start();
    }

    private final java.util.Map<String, String> srvBases = new java.util.HashMap<>();

    private String resolveBase(String pid) {
        String b = host.apiBase(pid);
        if (b != null && !b.isEmpty()) return b;
        b = srvBases.get(pid);
        if (b != null && !b.isEmpty()) return b;
        try {
            Object o = Api.rpc("cloudphone_endpoint", new JSONObject().put("p_id", pid));
            if (o instanceof JSONObject) {
                JSONObject st = ((JSONObject) o).optJSONObject("stream");
                String a = st == null ? "" : st.optString("api", "");
                if (a.startsWith("https://")) { srvBases.put(pid, a); return a; }
            }
        } catch (Exception ignored) { }
        return "";
    }

    private void startPlay(final JSONObject item) {
        JSONArray evs = item.optJSONArray("ev");
        if (evs == null || evs.length() == 0) {
            host.toast(Ui.L("Kịch bản trống.", "Empty script."));
            return;
        }
        new Thread(() -> {
            final List<String[]> activeList = new ArrayList<>();
            try {
                JSONArray all = Api.phones();
                if (all != null) {
                    for (int i = 0; i < all.length(); i++) {
                        JSONObject p = all.optJSONObject(i);
                        if (p != null && "active".equals(p.optString("status"))) {
                            activeList.add(new String[]{p.optString("id"), p.optString("name", "Cloud Phone")});
                        }
                    }
                }
            } catch (Exception ignored) { }
            h.post(() -> {
                if (activeList.size() > 1) showPickPhonesSheet(item, activeList);
                else runOnPhoneIds(item, host.targetIds());
            });
        }).start();
    }

    private void showPickPhonesSheet(final JSONObject item, final List<String[]> phones) {
        LinearLayout body = Ui.col(ctx, 8);
        final Set<String> curSet = new HashSet<>(host.targetIds() != null ? host.targetIds() : new ArrayList<>());
        final List<CheckBox> boxes = new ArrayList<>();

        final CheckBox cbAll = new CheckBox(ctx);
        cbAll.setText(Ui.L("Chọn tất cả (" + phones.size() + " máy)", "Select all (" + phones.size() + ")"));
        cbAll.setTextColor(Ui.FG);
        body.addView(cbAll, Ui.fill());

        LinearLayout col = Ui.col(ctx, 4);
        for (String[] p : phones) {
            CheckBox cb = new CheckBox(ctx);
            boolean isCur = curSet.contains(p[0]);
            cb.setText(p[1] + (isCur ? Ui.L(" (đang mở)", " (current)") : ""));
            cb.setTextColor(Ui.FG);
            cb.setChecked(isCur);
            cb.setTag(p[0]);
            boxes.add(cb);
            col.addView(cb, Ui.fill());
        }
        cbAll.setOnCheckedChangeListener((b, ch) -> { for (CheckBox x : boxes) x.setChecked(ch); });

        ScrollView sv = new ScrollView(ctx);
        sv.addView(col);
        body.addView(sv, new LinearLayout.LayoutParams(-1, Ui.dp(240)));

        final Dialog[] d = new Dialog[1];
        Button go = Ui.button(ctx, "▶ " + Ui.L("Vận hành ngay (24/7)", "Run now (24/7)"), 0);
        go.setOnClickListener(v -> {
            List<String> chosen = new ArrayList<>();
            for (CheckBox x : boxes) if (x.isChecked()) chosen.add((String) x.getTag());
            if (chosen.isEmpty()) { host.toast(Ui.L("Hãy chọn ít nhất 1 máy.", "Select at least 1 phone.")); return; }
            if (d[0] != null) d[0].dismiss();
            runOnPhoneIds(item, chosen);
        });
        body.addView(go, Ui.fill());
        d[0] = Ui.sheet(ctx, "▶ " + Ui.L("Chọn máy chạy chung Auto click", "Choose phones to run"), body);
        d[0].show();
    }

    private void runOnPhoneIds(final JSONObject item, final List<String> ids) {
        final JSONArray evs = item.optJSONArray("ev");
        stopAll(true);
        if (ids != null && !ids.isEmpty()) {
            new Thread(() -> {
                int okCount = 0;
                List<String> started = new ArrayList<>();
                String lastErr = "";
                for (String pid : ids) {
                    try {
                        String base = resolveBase(pid);
                        JSONObject body = new JSONObject();
                        body.put("do", "start");
                        body.put("name", item.optString("name", "Auto click"));
                        body.put("ev", evs);
                        JSONObject cfgS = new JSONObject((item.optJSONObject("cfg") != null ? item.optJSONObject("cfg") : defCfg()).toString()); cfgS.put("src_w", item.optInt("src_w", 0)); cfgS.put("src_h", item.optInt("src_h", 0)); body.put("cfg", cfgS);
                        JSONObject r = host.isPc() ? pcRpc(body) : Api.cpAt(base, "POST", pid + "/macro", body);
                        if (r != null && r.optBoolean("ok", false)) { okCount++; started.add(pid); }
                        else if (r != null && !r.optString("error", "").isEmpty()) { lastErr = r.optString("error"); }
                    } catch (Exception e) {
                        if (e.getMessage() != null && !e.getMessage().isEmpty()) lastErr = e.getMessage();
                    }
                }
                final int okF = okCount;
                final List<String> stF = started;
                final String errF = lastErr;
                h.post(() -> {
                    if (okF > 0) {
                        mode = "play"; srvPlay = true; paused = false; playLoop = 1;
                        srvIds.clear(); srvIds.addAll(stF);
                        updateBar();
                        h.removeCallbacks(pollSrvR);
                        h.postDelayed(pollSrvR, 3000);
                        host.toast(Ui.L("Đã bật chạy ngầm 24/7 trên máy chủ (" + okF + " máy) — thoát app máy vẫn tự chạy!",
                                "Running 24/7 on server (" + okF + ") — stays active when you leave!"));
                    } else {
                        // Dự phòng chạy cục bộ nếu máy chủ tạm lỗi — báo rõ cho khách biết
                        mode = "play"; srvPlay = false; paused = false; playCur = item; playLoop = 1; playIdx = 0;
                        playStartWall = SystemClock.uptimeMillis();
                        updateBar();
                        if (!errF.isEmpty()) {
                            host.toast(Ui.L("⚠ Máy chủ tạm không nhận chạy ngầm 24/7 (" + errF + ") — đang chạy tạm trên điện thoại (thoát app sẽ dừng).",
                                    "⚠ Server 24/7 unavailable (" + errF + ") — running locally (stops when leaving app)."));
                        }
                        stepPlay(++playRunId);
                    }
                });
            }).start();
            return;
        }
        mode = "play"; srvPlay = false; paused = false; playCur = item; playLoop = 1; playIdx = 0;
        playStartWall = SystemClock.uptimeMillis();
        updateBar();
        stepPlay(++playRunId);
    }

    private void stepPlay(final int rid) {
        if (rid != playRunId || !"play".equals(mode) || paused || playCur == null) return;
        JSONArray evs = playCur.optJSONArray("ev");
        if (evs == null) { stopAll(true); return; }
        JSONObject cfg = playCur.optJSONObject("cfg");
        if (cfg == null) cfg = defCfg();
        double spd = Math.max(0.25, cfg.optDouble("speed", 1.0));

        if (playIdx >= evs.length()) {
            releaseHeld();
            String lm = cfg.optString("mode", "count");
            boolean doneCnt = "count".equals(lm) && playLoop >= Math.max(1, cfg.optInt("count", 1));
            boolean doneTime = "time".equals(lm) && (SystemClock.uptimeMillis() - playStartWall) >= Math.max(1, cfg.optInt("mins", 1)) * 60000L;
            if (doneCnt || doneTime) {
                String nm = playCur.optString("name", "");
                int lp = playLoop;
                stopAll(true);
                host.toast(Ui.L("Đã thi hành xong “" + nm + "” (" + lp + " lần).", "Finished “" + nm + "” (" + lp + "x)."));
                return;
            }
            playLoop++;
            playIdx = 0;
            updateBar();
            long gapMs = Math.max(50, Math.round(cfg.optDouble("gap", 1.0) * 1000.0));
            h.postDelayed(() -> stepPlay(rid), gapMs);
            return;
        }

        JSONArray cur = evs.optJSONArray(playIdx);
        long prevT = (playIdx == 0) ? 0 : evs.optJSONArray(playIdx - 1).optLong(0, 0);
        long wait = Math.max(0, Math.round((cur.optLong(0, 0) - prevT) / spd));
        h.postDelayed(() -> {
            if (rid != playRunId || !"play".equals(mode) || paused) return;
            int act = cur.optInt(1, 0);
            int ptr = cur.optInt(2, 0);
            float nx = (float) cur.optDouble(3, 0.5);
            float ny = (float) cur.optDouble(4, 0.5);
            if (act == StreamClient.TOUCH_DOWN) playDown.add(ptr);
            else if (act == StreamClient.TOUCH_UP || act == StreamClient.TOUCH_CANCEL) playDown.remove(ptr);
            sendTouchAll(act, ptr, nx, ny);
            playIdx++;
            stepPlay(rid);
        }, wait);
    }

    void openSheet() {
        final Dialog[] d = new Dialog[1];
        LinearLayout body = Ui.col(ctx, 10);

        LinearLayout tabs = Ui.row(ctx, 6);
        Button t1 = Ui.button(ctx, "🎬 " + Ui.L("Ghi thao tác", "Recorder"), curTab == 0 ? 0 : 1);
        Button t2 = Ui.button(ctx, "🎯 " + Ui.L("Canh hình", "Image click"), curTab == 1 ? 0 : 1);
        t1.setOnClickListener(v -> { curTab = 0; if (d[0] != null) d[0].dismiss(); openSheet(); });
        t2.setOnClickListener(v -> { curTab = 1; if (d[0] != null) d[0].dismiss(); openSheet(); });
        tabs.addView(t1, Ui.weight(1));
        tabs.addView(t2, Ui.weight(1));
        body.addView(tabs, Ui.fill());

        if (curTab == 1) {
            TextView guide = Ui.text(ctx,
                    Ui.L("📖 Cách dùng nhanh (3 bước):\n1. Mở game đang hiện nút cần bấm → bấm 📷 Khoanh hình mẫu → kéo khung (hoặc chạm 1 cái) lên nút đó.\n2. Xem ảnh mẫu + bấm 🧪 Thử để chắc chắn máy tìm thấy → Lưu.\n3. Bấm ▶ Bắt đầu canh 24/7 — khung xanh sẽ hiện ngay trên màn hình game, thoát app máy vẫn tự canh!",
                         "📖 3 easy steps:\n1. Tap 📷 Capture image → drag a box (or tap) on the button.\n2. Preview + tap 🧪 Test → Save.\n3. Tap ▶ Start 24/7 — green boxes show live on screen!"),
                    12, 0xFF7EE787, false);
            GradientDrawable gbg = new GradientDrawable();
            gbg.setColor(0x1A30D158); gbg.setCornerRadius(Ui.dp(10)); gbg.setStroke(Ui.dp(1), 0x5530D158);
            guide.setBackground(gbg);
            guide.setPadding(Ui.dp(10), Ui.dp(8), Ui.dp(10), Ui.dp(8));
            body.addView(guide, Ui.fill());

            LinearLayout topI = Ui.row(ctx, 6);
            Button pickBtn = Ui.button(ctx, "📷 " + Ui.L("Khoanh hình mẫu", "Capture image"), 0);
            pickBtn.setOnClickListener(v -> {
                if (d[0] != null) d[0].dismiss();
                stopAll(true);
                mode = "pick"; cropX0 = cropY0 = cropX1 = cropY1 = -1f;
                updateBar(); refreshOvl();
                host.toast(Ui.L("📷 Kéo khung quanh nút cần canh (hoặc chạm 1 cái lên nút đó).", "📷 Drag a box (or tap) on the button to watch."));
            });
            Button runI = Ui.button(ctx, "img".equals(mode) ? ("⏹ " + Ui.L("Dừng canh", "Stop")) : ("▶ " + Ui.L("Bắt đầu canh 24/7", "Start 24/7")), 1);
            runI.setOnClickListener(v -> {
                if (d[0] != null) d[0].dismiss();
                if ("img".equals(mode)) { showOvl = false; stopAll(false); refreshOvl(); }
                else { showOvl = true; startImgWatch(); refreshOvl(); }
            });
            topI.addView(pickBtn, Ui.weight(1));
            topI.addView(runI, Ui.weight(1));
            body.addView(topI, Ui.fill());

            LinearLayout row2I = Ui.row(ctx, 6);
            Button ovlBtn = Ui.button(ctx, showOvl ? ("🙈 " + Ui.L("Ẩn khung", "Hide frames")) : ("👁 " + Ui.L("Hiện khung", "Show frames")), 1);
            ovlBtn.setOnClickListener(v -> {
                showOvl = !showOvl;
                refreshOvl();
                if (showOvl && d[0] != null) d[0].dismiss();
                host.toast(showOvl ? Ui.L("Đã hiện các khung canh hình ngay trên màn hình!", "Showing watch frames on screen!") : Ui.L("Đã ẩn khung.", "Frames hidden."));
            });
            Button wcfgBtn = Ui.button(ctx, "⚙ " + Ui.L("Thiết lập chạy", "Run settings"), 1);
            wcfgBtn.setOnClickListener(v -> { if (d[0] != null) d[0].dismiss(); openWatchCfgSheet(); });
            row2I.addView(ovlBtn, Ui.weight(1));
            row2I.addView(wcfgBtn, Ui.weight(1));
            body.addView(row2I, Ui.fill());

            LinearLayout imgCol = Ui.col(ctx, 8);
            if (imgs.isEmpty()) {
                TextView emp = Ui.text(ctx, Ui.L("Chưa có hình mẫu nào — bấm “📷 Khoanh hình mẫu” ở trên rồi kéo khung lên nút trong game.",
                        "No image steps yet — tap Capture image above."), 13, Ui.MUTED, false);
                emp.setPadding(Ui.dp(4), Ui.dp(10), Ui.dp(4), Ui.dp(10));
                imgCol.addView(emp);
            } else {
                for (int i = 0; i < imgs.size(); i++) {
                    final JSONObject r = imgs.get(i);
                    LinearLayout card = Ui.row(ctx, 8);
                    card.setGravity(Gravity.CENTER_VERTICAL);
                    card.setPadding(Ui.dp(10), Ui.dp(10), Ui.dp(8), Ui.dp(10));
                    GradientDrawable cbg = new GradientDrawable();
                    cbg.setColor(Ui.PANEL2); cbg.setCornerRadius(Ui.dp(12)); cbg.setStroke(Ui.dp(1), Ui.LINE2);
                    card.setBackground(cbg);

                    String b64 = r.optString("thumb", "");
                    Bitmap bm = null;
                    if (!b64.isEmpty()) {
                        try { byte[] raw = Base64.decode(b64, Base64.DEFAULT); bm = BitmapFactory.decodeByteArray(raw, 0, raw.length); } catch (Exception ignored) { }
                    }
                    if (bm != null) {
                        ImageView iv = new ImageView(ctx);
                        iv.setImageBitmap(bm);
                        iv.setScaleType(ImageView.ScaleType.CENTER_CROP);
                        card.addView(iv, new LinearLayout.LayoutParams(Ui.dp(44), Ui.dp(44)));
                    } else {
                        JSONArray avg = r.optJSONArray("avg");
                        int swCol = avg != null && avg.length() >= 3 ? Color.rgb(avg.optInt(0), avg.optInt(1), avg.optInt(2)) : Ui.BLUE;
                        View sw = new View(ctx);
                        GradientDrawable swd = new GradientDrawable(); swd.setColor(swCol); swd.setCornerRadius(Ui.dp(6));
                        sw.setBackground(swd);
                        card.addView(sw, new LinearLayout.LayoutParams(Ui.dp(32), Ui.dp(32)));
                    }

                    LinearLayout info = Ui.col(ctx, 2);
                    info.addView(Ui.text(ctx, "#" + (i + 1) + " " + r.optString("name", "Hình"), 14, Ui.FG, true));
                    String cond = r.optString("cond", "match");
                    String cTxt = "absent".equals(cond) ? Ui.L("Khi mất", "Absent") : "change".equals(cond) ? Ui.L("Khi đổi", "Changed") : Ui.L("Khi thấy", "Found");
                    String act = r.optString("act", "click_found");
                    String aTxt = "click_found".equals(act) ? Ui.L("Bấm đúng hình", "Tap found")
                            : "click_xy".equals(act) ? ("Bấm X=" + Math.round(r.optDouble("tx", 0.5) * 100) + "%,Y=" + Math.round(r.optDouble("ty", 0.5) * 100) + "%")
                            : "click".equals(act) ? Ui.L("Bấm tại chỗ", "Tap point") : Ui.L("Chạy kịch bản", "Run script");
                    String xy = "X=" + Math.round(r.optDouble("nx", 0.5) * 100) + "%,Y=" + Math.round(r.optDouble("ny", 0.5) * 100) + "%";
                    info.addView(Ui.text(ctx, cTxt + " (" + xy + ") · " + aTxt + " · ≥" + r.optInt("sim", 78) + "%", 11.5f, Ui.MUTED, false));
                    card.addView(info, Ui.weight(1));

                    TextView testB = makePillBtn("🧪", 0x223B82F6, Ui.BLUE);
                    testB.setOnClickListener(v -> { if (d[0] != null) d[0].dismiss(); testRuleLive(r); });
                    TextView editB = makePillBtn("⚙", Ui.PANEL, Ui.FG);
                    editB.setOnClickListener(v -> { if (d[0] != null) d[0].dismiss(); openImgRuleSheet(r); });
                    TextView delB = makePillBtn("🗑", 0x26FF453A, 0xFFE53935);
                    delB.setOnClickListener(v -> { imgs.remove(r); save(); refreshOvl(); if (d[0] != null) d[0].dismiss(); openSheet(); });
                    card.addView(testB);
                    card.addView(editB);
                    card.addView(delB);
                    imgCol.addView(card, Ui.fill());
                }
            }
            ScrollView svI = new ScrollView(ctx);
            svI.addView(imgCol);
            body.addView(svI, new LinearLayout.LayoutParams(-1, Ui.dp(270)));
            d[0] = Ui.sheet(ctx, "🎯 " + Ui.L("Canh hình / màu 24/7", "Image Auto Click 24/7"), body);
            d[0].show();
            pullCloud(null);
            return;
        }

        Button recBtn = Ui.button(ctx, "🔴 " + Ui.L("Quay ngay", "Record now"), 0);
        recBtn.setOnClickListener(v -> {
            if (d[0] != null) d[0].dismiss();
            startRec();
        });
        body.addView(recBtn, Ui.fill());

        final LinearLayout listCol = Ui.col(ctx, 8);
        Runnable fillList = () -> {
            listCol.removeAllViews();
            if (list.isEmpty()) {
                TextView emp = Ui.text(ctx, Ui.L("Chưa có kịch bản nào — bấm “🔴 Quay ngay” để ghi thao tác trên màn hình.",
                        "No scripts yet — tap Record now to capture your screen taps."), 13, Ui.MUTED, false);
                emp.setPadding(Ui.dp(4), Ui.dp(12), Ui.dp(4), Ui.dp(12));
                listCol.addView(emp);
            } else {
                for (int i = 0; i < list.size(); i++) {
                    final JSONObject item = list.get(i);
                    LinearLayout card = Ui.row(ctx, 6);
                    card.setGravity(Gravity.CENTER_VERTICAL);
                    card.setPadding(Ui.dp(10), Ui.dp(10), Ui.dp(8), Ui.dp(10));
                    GradientDrawable cbg = new GradientDrawable();
                    cbg.setColor(Ui.PANEL2);
                    cbg.setCornerRadius(Ui.dp(12));
                    cbg.setStroke(Ui.dp(1), Ui.LINE2);
                    card.setBackground(cbg);

                    LinearLayout info = Ui.col(ctx, 2);
                    TextView nm = Ui.text(ctx, item.optString("name", "Macro"), 14, Ui.FG, true);
                    nm.setSingleLine(true);
                    JSONArray ev = item.optJSONArray("ev");
                    String sub = String.format(Locale.US, "%.1fs · %d %s · %s",
                            item.optLong("dur", 0) / 1000.0,
                            ev == null ? 0 : ev.length(),
                            Ui.L("bước", "steps"),
                            cfgDesc(item.optJSONObject("cfg")));
                    TextView sb = Ui.text(ctx, sub, 11.5f, Ui.MUTED, false);
                    info.addView(nm);
                    info.addView(sb);
                    card.addView(info, Ui.weight(1));

                    TextView bPlay = makePillBtn("▶", Ui.BLUE, 0xFFFFFFFF);
                    bPlay.setOnClickListener(v -> { if (d[0] != null) d[0].dismiss(); startPlay(item); });

                    TextView bRen = makePillBtn("✏", Ui.PANEL, Ui.FG);
                    bRen.setOnClickListener(v -> renameDialog(item, d[0]));

                    TextView bCfg = makePillBtn("⚙", Ui.PANEL, Ui.FG);
                    bCfg.setOnClickListener(v -> { if (d[0] != null) d[0].dismiss(); openCfgSheet(item); });

                    TextView bDel = makePillBtn("🗑", 0x26FF453A, 0xFFE53935);
                    bDel.setOnClickListener(v -> {
                        list.remove(item);
                        save();
                        if (d[0] != null) d[0].dismiss();
                        openSheet();
                    });

                    card.addView(bPlay, Ui.wrap());
                    card.addView(bRen, Ui.wrap());
                    card.addView(bCfg, Ui.wrap());
                    card.addView(bDel, Ui.wrap());
                    listCol.addView(card, Ui.fill());
                }
            }
        };
        fillList.run();

        ScrollView sv = new ScrollView(ctx);
        sv.addView(listCol);
        body.addView(sv, new LinearLayout.LayoutParams(-1, Ui.dp(300)));

        d[0] = Ui.sheet(ctx, "⚡ " + Ui.L("Tự động click", "Auto click"), body);
        d[0].show();
        pullCloud(fillList);
    }

    private void renameDialog(JSONObject item, Dialog parent) {
        LinearLayout c = Ui.col(ctx, 10);
        EditText ed = Ui.input(ctx, Ui.L("Tên kịch bản", "Script name"), InputType.TYPE_CLASS_TEXT);
        ed.setText(item.optString("name", ""));
        c.addView(ed, Ui.fill());
        final Dialog[] d = new Dialog[1];
        Button ok = Ui.button(ctx, Ui.L("Lưu tên", "Save"), 0);
        ok.setOnClickListener(v -> {
            String nn = ed.getText().toString().trim();
            if (!nn.isEmpty()) {
                try { item.put("name", nn); } catch (Exception ignored) { }
                save();
            }
            if (d[0] != null) d[0].dismiss();
            if (parent != null) parent.dismiss();
            openSheet();
        });
        c.addView(ok, Ui.fill());
        d[0] = Ui.sheet(ctx, "✏ " + Ui.L("Đổi tên kịch bản", "Rename script"), c);
        d[0].show();
    }

    private void openCfgSheet(JSONObject item) {
        JSONObject cfg = item.optJSONObject("cfg");
        if (cfg == null) cfg = defCfg();
        String curMode = cfg.optString("mode", "count");

        LinearLayout c = Ui.col(ctx, 8);
        RadioGroup rg = new RadioGroup(ctx);
        rg.setOrientation(RadioGroup.VERTICAL);

        RadioButton rbCnt = new RadioButton(ctx);
        rbCnt.setText(Ui.L("Thi hành tuần hoàn (số lần)", "Loop N times"));
        rbCnt.setTextColor(Ui.FG);
        rbCnt.setId(101);

        RadioButton rbInf = new RadioButton(ctx);
        rbInf.setText(Ui.L("Thi hành tuần hoàn tới khi ngắt thủ công (vô hạn lần)", "Loop until manual stop (infinite)"));
        rbInf.setTextColor(Ui.FG);
        rbInf.setId(102);

        RadioButton rbTime = new RadioButton(ctx);
        rbTime.setText(Ui.L("Tổng thời lượng tuần hoàn (phút)", "Run for N minutes"));
        rbTime.setTextColor(Ui.FG);
        rbTime.setId(103);

        rg.addView(rbCnt);
        rg.addView(rbInf);
        rg.addView(rbTime);
        rg.check("forever".equals(curMode) ? 102 : "time".equals(curMode) ? 103 : 101);
        c.addView(rg, Ui.fill());

        EditText edCnt = Ui.input(ctx, Ui.L("Số lần lặp (vd: 1, 10)", "Loop count"), InputType.TYPE_CLASS_NUMBER);
        LinearLayout presetRow = Ui.row(ctx, 6);
        TextView pInf = Ui.button(ctx, Ui.L("∞ Vô hạn", "∞ Infinite"), 1);
        pInf.setTextColor(Ui.FG);
        pInf.setOnClickListener(v -> rg.check(102));
        TextView p10 = Ui.button(ctx, "10", 1);
        p10.setTextColor(Ui.FG);
        p10.setOnClickListener(v -> { rg.check(101); edCnt.setText("10"); });
        TextView p100 = Ui.button(ctx, "100", 1);
        p100.setTextColor(Ui.FG);
        p100.setOnClickListener(v -> { rg.check(101); edCnt.setText("100"); });
        TextView p1000 = Ui.button(ctx, "1000", 1);
        p1000.setTextColor(Ui.FG);
        p1000.setOnClickListener(v -> { rg.check(101); edCnt.setText("1000"); });
        presetRow.addView(pInf, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.5f));
        presetRow.addView(p10, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        presetRow.addView(p100, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        presetRow.addView(p1000, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        c.addView(Ui.text(ctx, Ui.L("Chọn nhanh (bấm ∞ Vô hạn để chạy tới khi tự bấm Dừng):", "Quick select (tap ∞ Infinite to run until Stop):"), 12, Ui.MUTED, false));
        c.addView(presetRow, Ui.fill());
        edCnt.setText(String.valueOf(cfg.optInt("count", 1)));

        EditText edMins = Ui.input(ctx, Ui.L("Tổng thời lượng (phút, vd: 30)", "Total minutes"), InputType.TYPE_CLASS_NUMBER);
        edMins.setText(String.valueOf(cfg.optInt("mins", 30)));

        EditText edGap = Ui.input(ctx, Ui.L("Khoảng nghỉ giữa mỗi vòng (giây, vd: 1)", "Gap between loops (sec)"),
                InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        edGap.setText(String.valueOf(cfg.optDouble("gap", 1.0)));

        EditText edSpd = Ui.input(ctx, Ui.L("Tốc độ thi hành (0.5 / 1 / 1.5 / 2 / 3)", "Playback speed"),
                InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        edSpd.setText(String.valueOf(cfg.optDouble("speed", 1.0)));

        c.addView(Ui.text(ctx, Ui.L("Số lần lặp:", "Loop count:"), 12, Ui.MUTED, false));
        c.addView(edCnt, Ui.fill());
        c.addView(Ui.text(ctx, Ui.L("Tổng thời lượng (phút):", "Total minutes:"), 12, Ui.MUTED, false));
        c.addView(edMins, Ui.fill());
        c.addView(Ui.text(ctx, Ui.L("Khoảng nghỉ giữa mỗi vòng (giây):", "Gap (sec):"), 12, Ui.MUTED, false));
        c.addView(edGap, Ui.fill());
        c.addView(Ui.text(ctx, Ui.L("Tốc độ (0.5 – 3.0):", "Speed (0.5 – 3.0):"), 12, Ui.MUTED, false));
        c.addView(edSpd, Ui.fill());

        final Dialog[] d = new Dialog[1];
        Button saveBtn = Ui.button(ctx, Ui.L("Lưu cài đặt", "Save settings"), 0);
        saveBtn.setOnClickListener(v -> {
            try {
                int checked = rg.getCheckedRadioButtonId();
                String nm = checked == 102 ? "forever" : checked == 103 ? "time" : "count";
                JSONObject nc = new JSONObject();
                nc.put("mode", nm);
                nc.put("count", Math.max(1, parseInt(edCnt.getText().toString(), 1)));
                nc.put("mins", Math.max(1, parseInt(edMins.getText().toString(), 30)));
                nc.put("gap", Math.max(0.0, parseDouble(edGap.getText().toString(), 1.0)));
                nc.put("speed", Math.max(0.5, Math.min(3.0, parseDouble(edSpd.getText().toString(), 1.0))));
                item.put("cfg", nc);
                save();
                Toast.makeText(ctx, Ui.L("Sửa thành công", "Saved"), Toast.LENGTH_SHORT).show();
            } catch (Exception ignored) { }
            if (d[0] != null) d[0].dismiss();
            openSheet();
        });
        c.addView(saveBtn, Ui.fill());

        ScrollView sv = new ScrollView(ctx);
        sv.addView(c);
        d[0] = Ui.sheet(ctx, "⚙ " + Ui.L("Cài đặt thông số thi hành", "Execution settings"), sv);
        d[0].show();
    }

    private void openImgRuleSheet(final JSONObject sample) {
        LinearLayout c = Ui.col(ctx, 8);
        LinearLayout prevRow = Ui.row(ctx, 10);
        String b64 = sample.optString("thumb", "");
        if (!b64.isEmpty()) {
            try {
                byte[] raw = Base64.decode(b64, Base64.DEFAULT);
                Bitmap bm = BitmapFactory.decodeByteArray(raw, 0, raw.length);
                if (bm != null) {
                    ImageView iv = new ImageView(ctx);
                    iv.setImageBitmap(bm);
                    iv.setScaleType(ImageView.ScaleType.CENTER_CROP);
                    prevRow.addView(iv, new LinearLayout.LayoutParams(Ui.dp(54), Ui.dp(54)));
                }
            } catch (Exception ignored) { }
        }
        int xp = (int) Math.round(sample.optDouble("nx", 0.5) * 100);
        int yp = (int) Math.round(sample.optDouble("ny", 0.5) * 100);
        prevRow.addView(Ui.text(ctx, Ui.L("Ảnh mẫu · Hình ở X=" + xp + "%, Y=" + yp + "%", "Sample · X=" + xp + "%, Y=" + yp + "%"), 13, Ui.FG, true));
        c.addView(prevRow, Ui.fill());
        EditText edNm = Ui.input(ctx, Ui.L("Tên bước (vd: Nút hồi sinh)", "Step name"), InputType.TYPE_CLASS_TEXT);
        edNm.setText(sample.optString("name", Ui.L("Hình " + (imgs.size() + 1), "Image " + (imgs.size() + 1))));
        c.addView(edNm, Ui.fill());

        RadioGroup rgC = new RadioGroup(ctx);
        RadioButton rbM = new RadioButton(ctx); rbM.setText(Ui.L("Khi thấy hình (giống mẫu)", "When image appears")); rbM.setTextColor(Ui.FG); rbM.setId(201);
        RadioButton rbAb = new RadioButton(ctx); rbAb.setText(Ui.L("Khi mất hình", "When image disappears")); rbAb.setTextColor(Ui.FG); rbAb.setId(203);
        RadioButton rbCh = new RadioButton(ctx); rbCh.setText(Ui.L("Khi hình / chữ thay đổi", "When image changes")); rbCh.setTextColor(Ui.FG); rbCh.setId(202);
        String c0 = sample.optString("cond", "match"); rgC.addView(rbM); rgC.addView(rbAb); rgC.addView(rbCh); rgC.check("change".equals(c0) ? 202 : ("absent".equals(c0) ? 203 : 201));
        c.addView(rgC, Ui.fill());

        RadioGroup rgZ = new RadioGroup(ctx);
        RadioButton rbZN = new RadioButton(ctx); rbZN.setText(Ui.L("Quanh vị trí (±22% — khớp Adr 9/12/15)", "Near point (±22% — cross-res)")); rbZN.setTextColor(Ui.FG); rbZN.setId(251);
        RadioButton rbZF = new RadioButton(ctx); rbZF.setText(Ui.L("Tìm toàn màn hình", "Search full screen")); rbZF.setTextColor(Ui.FG); rbZF.setId(252);
        RadioButton rbZE = new RadioButton(ctx); rbZE.setText(Ui.L("Đúng 1 điểm cố định", "Exact point only")); rbZE.setTextColor(Ui.FG); rbZE.setId(253);
        String z0 = sample.optString("zone", "near"); rgZ.addView(rbZN); rgZ.addView(rbZF); rgZ.addView(rbZE); rgZ.check("full".equals(z0) ? 252 : ("exact".equals(z0) ? 253 : 251));
        c.addView(rgZ, Ui.fill());

        RadioGroup rgA = new RadioGroup(ctx);
        RadioButton rbTapF = new RadioButton(ctx); rbTapF.setText(Ui.L("Click đúng vào hình tìm thấy", "Click found image")); rbTapF.setTextColor(Ui.FG); rbTapF.setId(299);
        RadioButton rbTapXY = new RadioButton(ctx);
        String xyLbl = sample.has("tx") ? ("Bấm vị trí khác (X=" + Math.round(sample.optDouble("tx", 0.5) * 100) + "%, Y=" + Math.round(sample.optDouble("ty", 0.5) * 100) + "%)") : Ui.L("Bấm vào vị trí khác (tự chọn X, Y)", "Tap another spot (X, Y)");
        rbTapXY.setText(xyLbl); rbTapXY.setTextColor(Ui.FG); rbTapXY.setId(298);
        RadioButton rbTap = new RadioButton(ctx); rbTap.setText(Ui.L("Click tại vị trí cố định", "Click fixed point")); rbTap.setTextColor(Ui.FG); rbTap.setId(300);
        rgA.addView(rbTapF); rgA.addView(rbTapXY); rgA.addView(rbTap);
        for (int i = 0; i < Math.min(list.size(), 6); i++) {
            RadioButton rbSc = new RadioButton(ctx);
            rbSc.setText(Ui.L("Chạy kịch bản: ", "Run: ") + list.get(i).optString("name", "Macro"));
            rbSc.setTextColor(Ui.FG);
            rbSc.setId(301 + i);
            rgA.addView(rbSc);
        }
        rgA.check("click_xy".equals(sample.optString("_forceAct", "")) ? 298 : 299);
        c.addView(rgA, Ui.fill());

        EditText edSim = Ui.input(ctx, Ui.L("Độ giống % (60–98, mặc định 82)", "Min similarity % (82)"), InputType.TYPE_CLASS_NUMBER);
        edSim.setText(String.valueOf(sample.optInt("sim", 78)));
        c.addView(edSim, Ui.fill());

        final Dialog[] d = new Dialog[1];
        LinearLayout actBtns = Ui.row(ctx, 6);
        Button pickXYB = Ui.button(ctx, "📍 " + Ui.L("Chọn điểm bấm", "Pick tap X,Y"), 1);
        pickXYB.setOnClickListener(v -> {
            draftSample = sample;
            if (d[0] != null) d[0].dismiss();
            mode = "pickxy"; updateBar(); refreshOvl();
            host.toast(Ui.L("📍 Chạm vào vị trí bạn muốn bấm khi thấy hình này.", "📍 Tap where to click when image is found."));
        });
        Button testNowB = Ui.button(ctx, "🧪 " + Ui.L("Thử nhận diện", "Test now"), 1);
        testNowB.setOnClickListener(v -> {
            try {
                JSONObject tr = new JSONObject();
                tr.put("nx", sample.optDouble("nx", 0.5)); tr.put("ny", sample.optDouble("ny", 0.5));
                tr.put("nw", sample.optDouble("nw", 0.09)); tr.put("nh", sample.optDouble("nh", 0.07));
                tr.put("g", sample.optInt("g", 10));
                if (sample.has("tpl")) tr.put("tpl", sample.optJSONArray("tpl"));
                tr.put("rgb", sample.optJSONArray("rgb"));
                int cId = rgC.getCheckedRadioButtonId();
                tr.put("cond", cId == 202 ? "change" : (cId == 203 ? "absent" : "match"));
                int zId = rgZ.getCheckedRadioButtonId();
                tr.put("zone", zId == 252 ? "full" : (zId == 253 ? "exact" : "near"));
                tr.put("sim", Math.max(60, Math.min(98, parseInt(edSim.getText().toString(), 78))));
                testRuleLive(tr);
            } catch (Exception ignored) { }
        });
        actBtns.addView(pickXYB, Ui.weight(1));
        actBtns.addView(testNowB, Ui.weight(1));
        c.addView(actBtns, Ui.fill());
        Button saveB = Ui.button(ctx, "💾 " + Ui.L("Lưu bước này", "Save step"), 0);
        saveB.setOnClickListener(v -> {
            try {
                JSONObject r = new JSONObject();
                String existId = sample.optString("id", ""); r.put("id", existId.isEmpty() ? ("i_" + System.currentTimeMillis()) : existId);
                r.put("name", edNm.getText().toString().trim().isEmpty() ? "Hình canh" : edNm.getText().toString().trim());
                r.put("nx", sample.optDouble("nx", 0.5));
                r.put("ny", sample.optDouble("ny", 0.5));
                r.put("nw", sample.optDouble("nw", 0.07));
                r.put("nh", sample.optDouble("nh", 0.07));
                r.put("g", sample.optInt("g", 10));
                if (sample.has("tpl")) r.put("tpl", sample.optJSONArray("tpl"));
                if (sample.has("thumb")) r.put("thumb", sample.optString("thumb", ""));
                r.put("rgb", sample.optJSONArray("rgb"));
                r.put("avg", sample.optJSONArray("avg"));
                int cId = rgC.getCheckedRadioButtonId();
                r.put("cond", cId == 202 ? "change" : (cId == 203 ? "absent" : "match"));
                int zId = rgZ.getCheckedRadioButtonId();
                r.put("zone", zId == 252 ? "full" : (zId == 253 ? "exact" : "near"));
                int aId = rgA.getCheckedRadioButtonId();
                String act = (aId >= 301 && (aId - 301) < list.size()) ? ("macro:" + list.get(aId - 301).optString("id"))
                        : (aId == 298 ? "click_xy" : (aId == 300 ? "click" : "click_found"));
                r.put("act", act);
                r.put("tx", sample.optDouble("tx", sample.optDouble("nx", 0.5)));
                r.put("ty", sample.optDouble("ty", sample.optDouble("ny", 0.5)));
                int sim = Math.max(60, Math.min(98, parseInt(edSim.getText().toString(), 82)));
                r.put("sim", sim);
                r.put("cool", 2.5);
                r.put("tol", Math.max(10, Math.min(80, (int) Math.round((100 - sim) * 2.55))));
                r.put("on", true);
                int eIdx = -1; if (!existId.isEmpty()) { for (int k = 0; k < imgs.size(); k++) { if (existId.equals(imgs.get(k).optString("id"))) { eIdx = k; break; } } } if (eIdx >= 0) imgs.set(eIdx, r); else imgs.add(0, r);
                save();
                host.toast(Ui.L("Đã lưu điểm canh hình.", "Image point saved."));
            } catch (Exception ignored) { }
            if (d[0] != null) d[0].dismiss();
            curTab = 1;
            openSheet();
        });
        c.addView(saveB, Ui.fill());
        ScrollView sv = new ScrollView(ctx); sv.addView(c);
        d[0] = Ui.sheet(ctx, "🎯 " + Ui.L("Cài đặt điểm canh hình", "Image point settings"), sv);
        d[0].show();
    }

    private JSONObject getWatchCfg() {
        JSONObject c = new JSONObject();
        try {
            String raw = sp.getString("wcfg_v1", "");
            if (!raw.isEmpty()) c = new JSONObject(raw);
        } catch (Exception ignored) { }
        try {
            if (!c.has("mode")) c.put("mode", "forever");
            if (!c.has("count")) c.put("count", 100);
            if (!c.has("mins")) c.put("mins", 60);
            if (!c.has("interval")) c.put("interval", 1.0);
            if (!c.has("miss_act")) c.put("miss_act", "wait");
        } catch (Exception ignored) { }
        return c;
    }

    private void openWatchCfgSheet() {
        JSONObject c0 = getWatchCfg();
        LinearLayout c = Ui.col(ctx, 8);
        RadioGroup rgM = new RadioGroup(ctx);
        RadioButton rbInf = new RadioButton(ctx); rbInf.setText(Ui.L("Chạy vô hạn (tới khi tự bấm Dừng)", "Run forever (until Stop)")); rbInf.setTextColor(Ui.FG); rbInf.setId(401);
        RadioButton rbCnt = new RadioButton(ctx); rbCnt.setText(Ui.L("Giới hạn số lần kích hoạt", "Limit trigger count")); rbCnt.setTextColor(Ui.FG); rbCnt.setId(402);
        RadioButton rbTim = new RadioButton(ctx); rbTim.setText(Ui.L("Giới hạn tổng thời gian (phút)", "Limit total time (min)")); rbTim.setTextColor(Ui.FG); rbTim.setId(403);
        rgM.addView(rbInf); rgM.addView(rbCnt); rgM.addView(rbTim);
        String m0 = c0.optString("mode", "forever");
        rgM.check("count".equals(m0) ? 402 : ("time".equals(m0) ? 403 : 401));
        c.addView(rgM, Ui.fill());

        EditText edCnt = Ui.input(ctx, Ui.L("Số lần kích hoạt (vd: 100)", "Count"), InputType.TYPE_CLASS_NUMBER);
        edCnt.setText(String.valueOf(c0.optInt("count", 100)));
        EditText edMins = Ui.input(ctx, Ui.L("Tổng thời gian (phút, vd: 60)", "Minutes"), InputType.TYPE_CLASS_NUMBER);
        edMins.setText(String.valueOf(c0.optInt("mins", 60)));
        EditText edInt = Ui.input(ctx, Ui.L("Chu kỳ quét (giây/lần, vd: 1)", "Scan interval (sec)"), InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        edInt.setText(String.valueOf(c0.optDouble("interval", 1.0)));
        c.addView(Ui.text(ctx, Ui.L("Số lần kích hoạt:", "Count:"), 12, Ui.MUTED, false)); c.addView(edCnt, Ui.fill());
        c.addView(Ui.text(ctx, Ui.L("Tổng thời gian (phút):", "Minutes:"), 12, Ui.MUTED, false)); c.addView(edMins, Ui.fill());
        c.addView(Ui.text(ctx, Ui.L("Chu kỳ quét màn hình (giây/lần):", "Scan interval (sec):"), 12, Ui.MUTED, false)); c.addView(edInt, Ui.fill());

        c.addView(Ui.text(ctx, Ui.L("Khi không thấy hình mẫu nào:", "When no image matches:"), 12, Ui.MUTED, false));
        RadioGroup rgMiss = new RadioGroup(ctx);
        RadioButton rbWait = new RadioButton(ctx); rbWait.setText(Ui.L("Chỉ chờ tới khi thấy hình mới bấm", "Wait until image appears")); rbWait.setTextColor(Ui.FG); rbWait.setId(500);
        rgMiss.addView(rbWait);
        String curMiss = c0.optString("miss_act", "wait");
        int missChk = 500;
        for (int i = 0; i < Math.min(list.size(), 6); i++) {
            String mid = "macro:" + list.get(i).optString("id");
            RadioButton rbSc = new RadioButton(ctx);
            rbSc.setText(Ui.L("Bỏ qua hình & chạy: ", "Skip & run: ") + list.get(i).optString("name", "Macro"));
            rbSc.setTextColor(Ui.FG); rbSc.setId(501 + i);
            rgMiss.addView(rbSc);
            if (mid.equals(curMiss)) missChk = 501 + i;
        }
        rgMiss.check(missChk);
        c.addView(rgMiss, Ui.fill());

        final Dialog[] d = new Dialog[1];
        Button sv = Ui.button(ctx, "💾 " + Ui.L("Lưu thiết lập chạy", "Save settings"), 0);
        sv.setOnClickListener(v -> {
            try {
                JSONObject nc = new JSONObject();
                int mid = rgM.getCheckedRadioButtonId();
                nc.put("mode", mid == 402 ? "count" : (mid == 403 ? "time" : "forever"));
                nc.put("count", Math.max(1, parseInt(edCnt.getText().toString(), 100)));
                nc.put("mins", Math.max(1, parseInt(edMins.getText().toString(), 60)));
                nc.put("interval", Math.max(0.5, Math.min(60.0, parseDouble(edInt.getText().toString(), 1.0))));
                int msId = rgMiss.getCheckedRadioButtonId();
                String ma = (msId >= 501 && (msId - 501) < list.size()) ? ("macro:" + list.get(msId - 501).optString("id")) : "wait";
                nc.put("miss_act", ma);
                sp.edit().putString("wcfg_v1", nc.toString()).apply();
                host.toast(Ui.L("✅ Đã lưu thiết lập chạy CloudBlueClick!", "✅ Saved!"));
                if (d[0] != null) d[0].dismiss();
                openSheet();
            } catch (Exception ignored) { }
        });
        c.addView(sv, Ui.fill());
        ScrollView svw = new ScrollView(ctx); svw.addView(c);
        d[0] = Ui.sheet(ctx, "⚙ " + Ui.L("Thiết lập chạy CloudBlueClick", "CloudBlueClick settings"), svw);
        d[0].show();
    }

    private void startImgWatch() {
        if (imgs.isEmpty()) { host.toast(Ui.L("Hãy thêm ít nhất 1 điểm canh trước.", "Add at least 1 point first.")); return; }
        final List<String> ids = host.targetIds();
        if (ids == null || ids.isEmpty()) return;
        stopAll(true);
        final JSONArray rulesArr = new JSONArray();
        for (JSONObject r : imgs) if (r.optBoolean("on", true)) rulesArr.put(r);
        final JSONArray macArr = new JSONArray();
        for (JSONObject m : list) macArr.put(m);
        new Thread(() -> {
            int okCnt = 0;
            List<String> started = new ArrayList<>();
            for (String pid : ids) {
                try {
                    JSONObject body = new JSONObject();
                    body.put("do", "watch_start");
                    body.put("rules", rulesArr);
                    body.put("macros", macArr);
                    body.put("cfg", getWatchCfg());
                    JSONObject r = host.isPc() ? pcRpc(body) : Api.cpAt(resolveBase(pid), "POST", pid + "/macro", body);
                    if (r != null && r.optBoolean("ok", false)) { okCnt++; started.add(pid); }
                } catch (Exception ignored) { }
            }
            final int okF = okCnt;
            final List<String> stF = started;
            h.post(() -> {
                if (okF > 0) {
                    mode = "img"; srvPlay = true; paused = false; playLoop = 0;
                    srvIds.clear(); srvIds.addAll(stF);
                    updateBar();
                    h.removeCallbacks(pollSrvR);
                    h.postDelayed(pollSrvR, 3000);
                    host.toast(Ui.L("Đã bật Canh hình 24/7 trên máy chủ (" + okF + " máy)!", "Image watch 24/7 ON (" + okF + ")!"));
                } else {
                    host.toast(Ui.L("Chưa bật được — hãy cập nhật máy chủ lên bản 30/11i trước.", "Update server to 30/11i first."));
                }
            });
        }).start();
    }

    private static int parseInt(String s, int def) {
        try { return Integer.parseInt(s.trim()); } catch (Exception e) { return def; }
    }

    private static double parseDouble(String s, double def) {
        try { return Double.parseDouble(s.trim()); } catch (Exception e) { return def; }
    }
}

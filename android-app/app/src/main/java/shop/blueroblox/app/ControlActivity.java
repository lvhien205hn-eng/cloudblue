package shop.blueroblox.app;
import android.widget.ScrollView;

import android.app.Activity;
import android.app.Dialog;
import android.content.ClipData;
import android.content.ClipDescription;
import android.content.ClipboardManager;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioTrack;
import android.media.MediaCodec;
import android.media.MediaFormat;
import android.util.Base64;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.text.Editable;
import android.text.InputType;
import android.text.TextPaint;
import android.text.TextUtils;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputConnectionWrapper;
import android.view.inputmethod.InputMethodManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.InputStream;
import java.io.OutputStream;
import java.net.URLEncoder;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Random;
import java.util.regex.Pattern;

/** Màn điều khiển máy ảo: hình máy (trình phát gốc, giao thức v2) ở giữa, thanh nút Android + công cụ bằng giao diện app. */
public class ControlActivity extends Activity {
    private static final int REQ_APK = 51;
    private static final String[][] QUAL = {{"auto", "Tự động", "Auto"}, {"eco", "Tiết kiệm", "Saver"}, {"bal", "Cân bằng", "Balanced"}, {"hd", "Siêu nét", "Ultra HD"},
            {"2k", "Nét 2K", "2K"}};                       // 12/12i · #124: Nét 2K — gửi {q:"hd", uhd:2} (máy chủ 12/12i: cạnh dài tới 2560, máy thật tới 3200)
    private static final Pattern RES_RX = Pattern.compile("^(\\d{3,4})x(\\d{3,4})$");
    private boolean resBusy = false, resRs = false;          // 12/12i · #124: đang đổi độ phân giải máy · lần nối tới gửi HELLO rs=1
    // 21.11k · máy PC (VPS GPU): thêm Siêu nét 2K (agent 21.11g) + khách tự chọn khung hình/giây
    private static final String[][] PC_QUAL = {{"auto", "Tự động", "Auto"}, {"uhd", "Siêu nét (2K)", "Ultra (2K)"}, {"hd", "Nét", "Sharp"}, {"bal", "Cân bằng", "Balanced"}, {"eco", "Tiết kiệm", "Saver"}};
    private static final int[] PC_FPS = {0, 30, 60, 120};
    private int pcf = 0;                                   // FPS khách chọn cho máy PC (0 = theo mức nét)
    private static final Pattern UUID = Pattern.compile("[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}");
    private static final int META_CTRL = 0x1000;

    private final Handler h = new Handler(Looper.getMainLooper());
    private FrameLayout stage;
    private StreamView screen;
    private StreamClient client;
    private RtcLink rtc;                                     // 06/12a: đường UDP (WebRTC) cho màn điều khiển 1 máy (pc = null)
    private MacroTool macro;
    private IpTool ipTool;                                   // 02/01 · #173–#177: 🌍 Thay đổi IP máy
    private LinearLayout topBar, navBar, veil, mini;
    private TextView title, info, veilText, stats, ball, kbFab;
    // Ẩn thanh (toàn màn): nút nổi tròn hiện độ trễ mạng (kéo để dời chỗ) · bấm → thanh nút nhỏ ◁ ○ ▢ 🔄 ⋯ ⤢
    // Xoay: máy cloud ngang → app tự xoay ngang + ẩn thanh cho hình to nhất; về dọc → trả lại (tắt được trong menu Xoay màn)
    private Object backCb;                                   // Android 13+: Back qua OnBackInvokedDispatcher (kiểu Object: máy cũ không nạp lớp mới)
    private boolean autoRot = true, streamLand = false, haveSize = false, autoFull = false;
    private int ping = -1;
    private ProgressBar veilSpin;
    private Button veilBtn;
    private Runnable veilAct;
    private JSONObject phone = new JSONObject();
    private String id;
    private boolean pc = false;              // 21/11: điều khiển MÁY PC THẬT (VPS GPU) — extra "pc" hoặc link blueroblox://pc/<mã>
    private boolean real = false;            // 28/11 · SQL v70: 📱 điện thoại THẬT (BlueReal) · 14/12h: bật đủ dải vuốt chuyển máy + tab cửa sổ nhỏ như Cloud Phone
    private View winTop, winMini;            // nút 🗗 thu nhỏ tab (thanh trên + thanh nổi) — dùng cho cả Cloud Phone và máy thật
    // 05/12c · H: âm thanh Opus từ máy (MediaCodec → AudioTrack, nút 🔊/🔇 nhớ trong SharedPreferences)
    private TextView audioTop, audioMini;
    private boolean audioOn = true;
    private String audioOffMsg = "";
    private AudioPlayer audioPlayer;
    private String api = "";                 // stream.api của máy chủ đang giữ máy (rỗng = máy chủ mặc định)
    private String quality = "bal";
    private boolean full = false, loaded = false, resumed = false, kicked = false, stopped = false, showStats = false;
    private long rebootUntil = 0;
    // 16/11 · màn chờ: giữ ĐÚNG câu máy chủ vừa báo (không nháy sang "Đang kết nối lại…"), máy chủ gợi ý thì hiện nút Khởi động lại máy
    private String srvMsg = "";
    private boolean srvFix = false, srvBoot = false, fixing = false;
    private long srvAt = 0;
    private int probN = 0;                   // số lần liền máy chủ báo lỗi chung chung (máy chủ bản cũ) → đủ 3 lần cũng cho khởi động lại
    // 16/11 · mạng yếu: ô chữ nhỏ trên hình ("mạng yếu — đã giảm nét" / "mạng chậm — đang chờ hình")
    private TextView netChip;
    private boolean weakOn = false;
    private boolean statsAdm = false;        // 06/12i: máy chủ gửi "ctl" trong số liệu = phiên admin (is_admin + mã 2 bước) → bảng Thông số đầy đủ; khách: fps · kbps · ms
    private boolean gfxOn = false;          // 28/11b: máy chủ đang báo màn máy bị vẽ hỏng (đã hỏi khách khởi động lại)
    private long weakT = 0;
    private SharedPreferences pref;
    // Bàn phím: máy cloud mở bàn phím (bấm vào ô nhập) → bật bàn phím điện thoại vào 1 ô gõ vô hình, gõ tới đâu gửi tới đó
    private ImeSink sink;
    private String mirror = "";              // chữ đang có trong ô gõ vô hình = phần đã gửi sang máy
    private boolean sinkMute = false, kbOpen = false, kbBusy = false, kbDead = false, remoteIme = false, imeUp = false, kbManual = false;
    private boolean imeSrv = false;                 // 12/12c · #112: máy chủ tự báo ô nhập chữ (S_IME) → thôi hỏi cpapi /ime
    private long imeTapAt = 0;                      // lúc khách chạm màn máy gần nhất (uptimeMillis)
    private long kbHideAt = 0;                      // 25/12 · #51: lúc app gọi kbShow(false) gần nhất
    private String imeSq = "";
    private int imeIt = 1;
    private boolean kbDis = false;
    private int kbDisIt = 0;
    private String kbDisSq = "";
    private int kbDisN = 0;
    private long kbDisAt = 0;
    private boolean kbDisHinted = false;
    private int kbOff = 0;
    // chữ app vừa dán sang máy (máy báo copy lại đúng chữ đó thì không đưa về điện thoại)
    private final java.util.LinkedHashMap<String, Long> sentClips = new java.util.LinkedHashMap<>();
    // 14/12j · #159: nhớ nội dung clipboard lấy ra từ máy + ô hiện hộp "Copy từ máy"
    private String lastPhoneClip = "";
    private long clipWantAt = 0L;
    private boolean clipSyncOn;
    private long clipSeenTs = -1L;
    private String clipPushed = "";
    private final Runnable clipSyncRun = this::clipSyncIn;
    private EditText clipOutBox;
    private TextView clipOutHint;
    // Dải vuốt chuyển máy ở mép TRÁI (giống web PR #157)
    private static final int SWR_W_DP = 30;
    private static final long SWR_LOCK_MS = 700L;
    private static final float SWR_DIST_DP = 56f;
    private static final float SWR_FAST_DP = 24f;
    private static final float SWR_VEL_DP_MS = 0.5f;
    private boolean swrOn = true, swrLoading = false, swrBusy = false, swrFirstLoaded = false;
    private boolean keepOn = true;                                   // 04/12d · giữ kết nối máy vừa rời 5 phút (StreamPool)
    private long swrLastGo = 0L;
    private final List<JSONObject> swrList = new ArrayList<>();
    private LinearLayout swr, swrCard;
    private TextView swrBtn, swrCnt, swrPill, swrCardTitle, swrCardSub;
    private VLabel swrNx;
    private final Rect swrExcl = new Rect();
    // 12/12a · VTX2 (#109 · #111 · SPEC 2.7): giao diện mới — thanh dưới 6 nút · ngăn kéo Công cụ · dải trên (ping · FPS · số dư · hạn đỏ / vàng)
    private boolean vtx = true;                  // false = khách chọn "Dùng giao diện cũ" (Ui.classic) → màn điều khiển y như cũ
    private ToolDrawer drawer;
    private TextView vLine, vBal, vExp;
    private LinearLayout vBalBox;
    private String vSig = "", vExpSig = "";

    @Override protected void attachBaseContext(android.content.Context base) { Ui.fitFont(this, base); super.attachBaseContext(base); }   // 23/12p (#21): app không phóng theo chữ hệ thống

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        try {                                                   // 06/12j: tần số màn hình điện thoại khách → số khung xin máy chủ (60 / 90 / 120)
            android.view.Display dp = getWindowManager().getDefaultDisplay(); float hz = dp.getRefreshRate();
            if (android.os.Build.VERSION.SDK_INT >= 23) for (android.view.Display.Mode md : dp.getSupportedModes()) hz = Math.max(hz, md.getRefreshRate());
            StreamClient.uiHz = hz >= 105f ? 120 : hz >= 80f ? 90 : 60;
        } catch (Throwable ignored) { }
        Ui.init(this);
        vtx = !Ui.classic(this);                                // 12/12a · VTX2: Tài khoản › Giao diện › "Dùng giao diện cũ" → giữ màn cũ
        id = phoneId(getIntent());
        pc = isPcLink(getIntent());
        if (!Api.loggedIn()) {                   // mở từ link blueroblox://phone/… khi chưa đăng nhập → đăng nhập trước, xong tự mở lại máy này
            Intent i = new Intent(this, LoginScreen.class);
            if (id != null) i.putExtra("open_phone", id);
            if (pc) i.putExtra("open_pc", true);
            startActivity(i);
            finish();
            return;
        }
        if (id == null) { Ui.toast(this, Ui.L("Link máy không hợp lệ.", "Invalid phone link.")); finish(); return; }
        Ui.edgeToEdge(this);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);           // 05/12c · H: phím âm lượng điện thoại khách chỉnh to nhỏ tiếng máy
        pref = getSharedPreferences("control", MODE_PRIVATE);
        audioOn = pref.getBoolean("audio_on", true);
        // Điện thoại: mặc định TỰ ĐỘNG — máy chủ đo mạng thật (app báo đã nhận khung nào) rồi tự chọn độ nét + khung/giây:
        // 4G yếu → nhẹ, ít trễ; wifi khoẻ → 60 FPS. Bản cũ đang để Cân bằng (mặc định trước đây) → chuyển sang Tự động 1 lần;
        // khách đã tự chọn Tiết kiệm / Siêu nét thì giữ nguyên.
        if (!pref.getBoolean("q_auto_v4", false)) {
            String old = pref.getString("q", "bal");
            pref.edit().putBoolean("q_auto_v4", true).putBoolean("q_bal_v3", true).putString("q", "bal".equals(old) ? "auto" : old).apply();
        }
        quality = pref.getString("q", "auto");
        if (!"auto".equals(quality) && !"eco".equals(quality) && !"bal".equals(quality) && !"hd".equals(quality) && !"2k".equals(quality)) quality = "auto";
        if (pc) {                                          // 21.11k: máy PC nhớ riêng mức nét + FPS
            quality = pref.getString("pcq", "auto");
            boolean okq = false; for (String[] q : PC_QUAL) if (q[0].equals(quality)) okq = true;
            if (!okq) quality = "auto";
            pcf = pref.getInt("pcf", 0);
            if (pcf != 0 && pcf != 30 && pcf != 60 && pcf != 120) pcf = 0;
        }
        showStats = pref.getBoolean("stats", false);
        autoRot = pref.getBoolean("auto_rot", true);
        swrOn = pref.getBoolean("swr_on", true);
        clipSyncOn = pref.getBoolean("clipsync", true);
        StreamPool.init(this);                                       // 04/12d · theo dõi nền/hiện cho bể giữ kết nối
        keepOn = StreamPool.isEnabled(this);

        LinearLayout root = Ui.col(this, 0);
        root.setBackgroundColor(Color.BLACK);

        // Thanh trên (gọn): quay lại · tên máy · chất lượng · ⛶ ẩn thanh
        topBar = Ui.row(this, 6);
        topBar.setPadding(Ui.dp(4), Ui.dp(3), Ui.dp(6), Ui.dp(3));
        topBar.setBackgroundColor(Ui.BG);
        TextView back = Ui.text(this, "‹", 28, Ui.FG, false);
        back.setPadding(Ui.dp(10), 0, Ui.dp(8), Ui.dp(3));
        back.setContentDescription(Ui.L("Quay lại danh sách máy", "Back to phones"));
        back.setOnClickListener(v -> finish());
        topBar.addView(back, Ui.wrap());
        LinearLayout tt = Ui.col(this, 0);
        title = Ui.text(this, "…", 15, Ui.FG, true);
        title.setSingleLine(true);
        info = Ui.text(this, "", 11, Ui.MUTED, false);
        info.setSingleLine(true);
        tt.addView(title);
        tt.addView(info);
        topBar.addView(tt, Ui.weight(1));
        TextView q = Ui.pill(this, "", Ui.SKY);
        q.setOnClickListener(v -> pickQuality());
        q.setTag("q");
        if (vtx) vtxTop(tt);                     // 12/12a · VTX2: dòng ping · FPS · mức nét (bấm = chọn chất lượng) + số dư · Nạp
        else topBar.addView(q, Ui.wrap());
        if (!pc) topBar.addView(audioTop = barBtn(audioOn ? "🔊" : "🔇", Ui.L("Âm thanh máy", "Phone audio"), v -> toggleAudio()),   // 05/12c · H
                new LinearLayout.LayoutParams(Ui.dp(40), Ui.dp(40)));
        if (!pc && !vtx) topBar.addView(winTop = WinTab.button(this, Ui.FG, v -> winTab("mini"), v -> { winMenu(); return true; }),   // 23/11: 🗗 thu nhỏ tab (app trong máy) · VTX2: ngăn kéo › Cửa sổ / Tab
                new LinearLayout.LayoutParams(Ui.dp(40), Ui.dp(40)));
        topBar.addView(barBtn("⛶", Ui.L("Ẩn thanh — hình to hết màn", "Hide bars — full screen"), v -> { autoFull = false; setFull(true); }),
                new LinearLayout.LayoutParams(Ui.dp(40), Ui.dp(40)));
        root.addView(topBar, Ui.fill());
        if (vtx) root.addView(vExp, Ui.fill());  // #111: dải hạn máy đang dùng (≤ 24 giờ ĐỎ · ≤ 48 giờ VÀNG) ngay dưới dải trên

        // Màn hình máy (SurfaceView + bộ giải mã phần cứng)
        stage = new FrameLayout(this);
        stage.setBackgroundColor(Color.BLACK);
        screen = new StreamView(this);
        screen.setDisplayMode(dispToInt(dispMode()));             // 11/12a · #74: kiểu hiển thị (auto / fit / fill)
        screen.setEvents(new StreamView.Events() {
            @Override public void onFirstFrame() { frameShown(); }
            @Override public void onTouchDown() { touchedScreen(); }
            @Override public void onVideoSize(int w, int h) { videoSized(w, h); }
        });
        stage.addView(screen, new FrameLayout.LayoutParams(-1, -1));
        if (!pc) {
            rtc = new RtcLink(this, screen);                         // 06/12a: khởi tạo lười thư viện WebRTC ở luồng nền
            RtcLink.warmup(this);
        }
        macro = new MacroTool(this, stage, new MacroTool.Host() {
            @Override public java.util.List<StreamClient> targets() { return client == null ? java.util.Collections.emptyList() : java.util.Collections.singletonList(client); }
            @Override public java.util.List<String> targetIds() { return id == null ? java.util.Collections.emptyList() : java.util.Collections.singletonList(id); }
            @Override public String apiBase(String phoneId) { return api; }
            @Override public boolean isPc() { return pc; }
            @Override public boolean sendPcMacro(JSONObject body) { return client != null && client.sendMacro(body); }
            @Override public void toast(String msg) { Ui.toast(ControlActivity.this, msg); }
        });
        screen.setMirror(macro.mirror());
        if (pc) { screen.setPcInput(true); screen.setInputMode(pref.getInt("pc_in", StreamView.IN_TOUCH)); pcOrient(); }      // 21/11f · kiểu chạm + xoay màn đã chọn · 22/11 cử chỉ xử lý ngay trên điện thoại

        sink = new ImeSink(this);
        sink.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        sink.setImeOptions(EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN | EditorInfo.IME_FLAG_NO_ENTER_ACTION);
        sink.setAlpha(0f);
        sink.setCursorVisible(false);
        sink.setBackground(null);
        sink.setTextColor(Color.TRANSPARENT);
        sink.setFocusable(false);
        sink.setFocusableInTouchMode(false);
        sink.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        if (Build.VERSION.SDK_INT >= 26) sink.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        sink.onEmptyDelete = n -> { for (int i = 0; i < n; i++) press(KeyEvent.KEYCODE_DEL); };
        sink.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int st, int c, int a) { }
            @Override public void onTextChanged(CharSequence s, int st, int bf, int c) { }
            @Override public void afterTextChanged(Editable s) { if (!sinkMute) sinkChanged(s); }
        });
        sink.setOnKeyListener((v, code, e) -> sinkKey(code, e));
        sink.setOnEditorActionListener((v, a, e) -> {
            if (e == null) { press(KeyEvent.KEYCODE_ENTER); h.post(this::resetSink); }   // nút Enter/Gửi của bàn phím (phím thật đã qua sinkKey)
            return true;
        });
        stage.addView(sink, new FrameLayout.LayoutParams(1, 1, Gravity.TOP | Gravity.START));

        stats = Ui.text(this, "", 11, Color.WHITE, false);
        stats.setTypeface(Ui.font(Ui.W500));                    // 12/12a: chuỗi có chữ Việt → Be Vietnam Pro + số thẳng cột (hết monospace)
        Ui.num(stats);
        stats.setBackground(Ui.round(Color.argb(150, 0, 0, 0), 6, 0));
        stats.setPadding(Ui.dp(6), Ui.dp(2), Ui.dp(6), Ui.dp(2));
        stats.setVisibility(showStats ? View.VISIBLE : View.GONE);
        stats.setOnTouchListener(new FreeDrag("stats", false));
        stage.addView(stats, new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START));
        stats.post(() -> restorePos(stats, "stats", 0.02f, 0.02f));

        netChip = Ui.text(this, "", 12.5f, Color.WHITE, true);     // nằm dưới màn chờ; không nhận chạm (chạm lọt xuống màn hình máy)
        netChip.setBackground(Ui.round(Color.argb(205, 10, 22, 46), 99, Color.argb(130, 255, 214, 102)));
        netChip.setPadding(Ui.dp(12), Ui.dp(5), Ui.dp(12), Ui.dp(6));
        netChip.setVisibility(View.GONE);
        netChip.setOnTouchListener(new FreeDrag("netchip", false));
        stage.addView(netChip, new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.START));
        netChip.post(() -> restorePos(netChip, "netchip", 0.5f, 0.02f));

        veil = Ui.col(this, 12);
        veil.setGravity(Gravity.CENTER);
        veil.setPadding(Ui.dp(28), Ui.dp(28), Ui.dp(28), Ui.dp(28));
        veil.setBackgroundColor(Ui.LIGHT ? Color.argb(242, 243, 247, 252) : Color.argb(238, 7, 18, 38));
        veil.setClickable(true);                 // đang chờ / báo lỗi: chạm không lọt xuống màn hình máy
        veilSpin = new ProgressBar(this);
        veil.addView(veilSpin, Ui.wrap());
        veilText = Ui.text(this, Ui.L("Đang kết nối…", "Connecting…"), 15, Ui.FG, false);
        veilText.setGravity(Gravity.CENTER);
        veil.addView(veilText, Ui.fill());
        veilBtn = Ui.button(this, Ui.L("Thử lại", "Retry"), Ui.PRIMARY);
        veilBtn.setOnClickListener(v -> { Runnable r = veilAct; if (r != null) r.run(); });
        veilBtn.setVisibility(View.GONE);
        veil.addView(veilBtn, Ui.wrap());
        stage.addView(veil, new FrameLayout.LayoutParams(-1, -1));

        // Dải vuốt chuyển máy ở mép TRÁI (30dp): không đè hình, chặn cử chỉ Quay lại của Android 10+ (200dp quanh nút ⇅)
        swr = new LinearLayout(this) {
            private final Paint borderP = new Paint();
            {
                setWillNotDraw(false);
                borderP.setColor(Color.argb(72, 90, 175, 255));
                borderP.setStyle(Paint.Style.FILL);
            }
            @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
                super.onLayout(changed, l, t, r, b);
                if (Build.VERSION.SDK_INT >= 29) {
                    int hPx = b - t, wPx = r - l, maxH = Ui.dp(200);
                    int cy = hPx / 2;
                    int top = Math.max(0, cy - maxH / 2);
                    int bot = Math.min(hPx, top + maxH);
                    swrExcl.set(0, top, wPx, bot);
                    setSystemGestureExclusionRects(Collections.singletonList(swrExcl));
                }
            }
            @Override protected void onDraw(Canvas cv) {
                super.onDraw(cv);
                int w = getWidth(), hPx = getHeight();
                if (w > 0 && hPx > 0) cv.drawRect(w - Math.max(1, Ui.dp(1)), 0, w, hPx, borderP);
            }
        };
        swr.setOrientation(LinearLayout.VERTICAL);
        swr.setGravity(Gravity.CENTER);
        swr.setBackgroundColor(Color.rgb(6, 10, 28));
        swr.setContentDescription(Ui.L("Dải vuốt chuyển máy — vuốt lên / xuống hoặc chạm", "Swipe switcher strip — swipe up/down or tap"));
        swrBtn = Ui.text(this, "⇅", 13, Color.WHITE, true);
        swrBtn.setGravity(Gravity.CENTER);
        GradientDrawable swrBg = new GradientDrawable();
        swrBg.setShape(GradientDrawable.OVAL);
        swrBg.setColor(Color.argb(65, Color.red(Ui.BLUE), Color.green(Ui.BLUE), Color.blue(Ui.BLUE)));
        swrBg.setStroke(Math.max(1, Ui.dp(1)), Color.argb(135, Color.red(Ui.SKY), Color.green(Ui.SKY), Color.blue(Ui.SKY)));
        swrBtn.setBackground(swrBg);
        swr.addView(swrBtn, new LinearLayout.LayoutParams(Ui.dp(24), Ui.dp(24)));
        swrCnt = Ui.text(this, "", 10, Ui.MUTED, true);
        swrCnt.setGravity(Gravity.CENTER);
        swrCnt.setSingleLine(true);
        LinearLayout.LayoutParams cntLp = new LinearLayout.LayoutParams(-1, -2);
        cntLp.topMargin = Ui.dp(6);
        swr.addView(swrCnt, cntLp);
        swrNx = new VLabel(this);
        LinearLayout.LayoutParams nxLp = new LinearLayout.LayoutParams(-2, -2);
        nxLp.topMargin = Ui.dp(6);
        swr.addView(swrNx, nxLp);
        swr.setVisibility(View.GONE);
        swr.setOnTouchListener(new SwrTouch());
        stage.addView(swr, new FrameLayout.LayoutParams(Ui.dp(SWR_W_DP), FrameLayout.LayoutParams.MATCH_PARENT, Gravity.START | Gravity.FILL_VERTICAL));

        swrCard = Ui.col(this, 4);
        swrCard.setGravity(Gravity.CENTER);
        swrCard.setPadding(Ui.dp(16), Ui.dp(10), Ui.dp(16), Ui.dp(10));
        swrCard.setBackground(Ui.round(Color.argb(228, 10, 18, 38), 16, Color.argb(150, 90, 175, 255)));
        swrCardTitle = Ui.text(this, "", 14, Color.WHITE, true);
        swrCardTitle.setGravity(Gravity.CENTER);
        swrCardSub = Ui.text(this, "", 12, Ui.MUTED, false);
        swrCardSub.setGravity(Gravity.CENTER);
        swrCard.addView(swrCardTitle, Ui.wrap());
        swrCard.addView(swrCardSub, Ui.wrap());
        swrCard.setVisibility(View.GONE);
        stage.addView(swrCard, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));

        swrPill = Ui.text(this, "", 13, Color.WHITE, true);
        swrPill.setBackground(Ui.round(Color.argb(222, 10, 22, 46), 99, Color.argb(165, 90, 175, 255)));
        swrPill.setPadding(Ui.dp(14), Ui.dp(6), Ui.dp(14), Ui.dp(6));
        swrPill.setVisibility(View.GONE);
        FrameLayout.LayoutParams pillLp = new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL);
        pillLp.topMargin = Ui.dp(12);
        stage.addView(swrPill, pillLp);

        // Nút nổi (khi ẩn thanh): tròn, hiện độ trễ mạng như app cloud phone lớn · bấm = hiện/ẩn thanh nút nhỏ · giữ kéo = dời chỗ
        ball = Ui.text(this, "", 11, Color.WHITE, true);
        ball.setGravity(Gravity.CENTER);
        ball.setLineSpacing(0, 0.85f);
        ball.setContentDescription(Ui.L("Nút điều khiển — bấm để hiện các nút", "Controls — tap to show buttons"));
        ball.setVisibility(View.GONE);
        ball.setOnTouchListener(new BallDrag());
        ball.setOnClickListener(v -> toggleMini());
        stage.addView(ball, new FrameLayout.LayoutParams(Ui.dp(48), Ui.dp(48), Gravity.TOP | Gravity.START));
        mini = Ui.row(this, 0);
        mini.setBackground(Ui.round(Color.argb(225, 10, 16, 30), 24, Color.argb(90, 120, 160, 255)));
        mini.setPadding(Ui.dp(4), 0, Ui.dp(4), 0);
        mini.addView(miniBtn("◁", pc ? "Esc" : Ui.L("Quay lại", "Back"), () -> cmd("back")));
        mini.addView(miniBtn(pc ? "⊞" : "○", pc ? Ui.L("Nút Windows", "Windows key") : Ui.L("Màn chính", "Home"), () -> cmd(pc ? "win" : "home")));
        mini.addView(miniBtn("▢", pc ? Ui.L("Chuyển cửa sổ (Win+Tab)", "Switch windows") : Ui.L("Đa nhiệm", "Recents"), () -> cmd("recents")));
        mini.addView(miniBtn(pc ? "🖐" : "🔄", pc ? Ui.L("Kiểu chạm · xoay màn", "Touch & rotation") : Ui.L("Xoay ngang / dọc", "Rotate"), () -> { if (pc) pcView(); else quickRotate(); }));
        if (!pc) mini.addView(audioMini = miniBtn(audioOn ? "🔊" : "🔇", Ui.L("Âm thanh máy", "Phone audio"), this::toggleAudio));
        if (!pc) mini.addView(winMini = miniBtn("↙", Ui.L("Thu nhỏ tab", "Minimize tab"), () -> winTab("mini")));
        mini.addView(miniBtn("⋯", Ui.L("Công cụ", "Tools"), () -> { hideMini(); tools(); }));
        mini.addView(miniBtn("⤢", Ui.L("Hiện thanh", "Show bars"), () -> { autoFull = false; setFull(false); }));
        mini.setVisibility(View.GONE);
        stage.addView(mini, new FrameLayout.LayoutParams(-2, Ui.dp(48), Gravity.TOP | Gravity.START));
        kbFab = Ui.text(this, "⌨️", 18, Color.WHITE, false);
        kbFab.setGravity(Gravity.CENTER);
        kbFab.setBackground(Ui.round(Color.argb(190, 14, 22, 46), 24, Color.argb(160, 90, 175, 255)));
        kbFab.setContentDescription(Ui.L("Bàn phím — chạm để mở, kéo để dời chỗ", "Keyboard — tap to open, drag to move"));
        kbFab.setOnTouchListener(new FreeDrag("kbfab", true));
        kbFab.setOnClickListener(v -> kbToggleManual());
        kbFab.setVisibility(pref.getBoolean("show_kbfab", true) ? View.VISIBLE : View.GONE);
        stage.addView(kbFab, new FrameLayout.LayoutParams(Ui.dp(44), Ui.dp(44), Gravity.TOP | Gravity.START));
        kbFab.post(() -> restorePos(kbFab, "kbfab", 0.96f, 0.94f));
        paintBall();
        stage.addOnLayoutChangeListener((v, l, t, r, bt, ol, ot, or, ob) -> {   // xoay điện thoại / đổi cỡ → đặt lại các nút nổi đúng chỗ đã lưu
            if (r - l != or - ol || bt - t != ob - ot) h.post(this::restoreFloats);
        });
        stage.setOnApplyWindowInsetsListener((v, in) -> {      // biết bàn phím điện thoại đang hiện hay không
            boolean up = Build.VERSION.SDK_INT >= 30 ? in.isVisible(WindowInsets.Type.ime()) : in.getSystemWindowInsetBottom() > Ui.dp(120);
            if (imeUp && !up) kbManual = false;                // 17/12f · #248: khách vuốt / bấm cụp bàn phím → bỏ cờ mở tay
            if (imeUp && !up && kbOpen) {                      // 25/12 · #51: khách tự cụp (nút Quay lại / vuốt)
                long now = SystemClock.uptimeMillis();
                if (now - kbHideAt > 800) {
                    kbDis = true;
                    kbDisIt = imeIt;
                    kbDisSq = imeSq;
                    kbDisN = (now - kbDisAt < 60000L) ? kbDisN + 1 : 1;
                    kbDisAt = now;
                    kbOffState();
                }
            }
            imeUp = up;
            return in;
        });
        root.addView(stage, new LinearLayout.LayoutParams(-1, 0, 1));

        // Thanh nút Android (gọn: chỉ biểu tượng, giữ lâu hiện tên)
        navBar = Ui.row(this, 0);
        navBar.setBackgroundColor(Ui.BG);
        navBar.setPadding(Ui.dp(6), 0, Ui.dp(6), 0);
        if (vtx) vtxNav();                       // 12/12a · VTX2 (#109): 6 nút Quay lại · Màn chính · Đa nhiệm · Bàn phím · Dán chữ · Công cụ
        else {
            navBar.addView(barBtn(pc ? "Esc" : "◁", pc ? "Esc" : Ui.L("Quay lại", "Back"), v -> cmd("back")), new LinearLayout.LayoutParams(0, Ui.dp(44), 1));
            navBar.addView(barBtn(pc ? "⊞" : "○", pc ? Ui.L("Nút Windows", "Windows key") : Ui.L("Màn chính", "Home"), v -> cmd(pc ? "win" : "home")), new LinearLayout.LayoutParams(0, Ui.dp(44), 1));
            navBar.addView(barBtn("▢", pc ? Ui.L("Chuyển cửa sổ (Win+Tab)", "Switch windows") : Ui.L("Đa nhiệm", "Recents"), v -> cmd("recents")), new LinearLayout.LayoutParams(0, Ui.dp(44), 1));
            navBar.addView(barBtn(pc ? "🖐" : "🔄", pc ? Ui.L("Kiểu chạm · xoay màn", "Touch & rotation") : Ui.L("Xoay ngang / dọc", "Rotate"),
                    v -> { if (pc) pcView(); else quickRotate(); }), new LinearLayout.LayoutParams(0, Ui.dp(44), 1));
            navBar.addView(barBtn("⋯", Ui.L("Công cụ", "Tools"), v -> tools()), new LinearLayout.LayoutParams(0, Ui.dp(44), 1));
        }
        root.addView(navBar, Ui.fill());

        Ui.insets(root, true, true);
        setContentView(root);
        updQ();
        if (pref.getBoolean("full", false)) setFull(true);     // lần trước khách để ẩn thanh → mở lại vẫn ẩn
        if (pc && !full && getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE) { autoFull = true; setFull(true); }   // 21/11f
        if (Build.VERSION.SDK_INT >= 33) {                    // Android 16 + targetSdk 36: hệ thống KHÔNG gọi onBackPressed nữa → Back đi qua đây
            android.window.OnBackInvokedCallback cb = () -> { if (!handleBack()) finish(); };
            backCb = cb;
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, cb);
        }
        load();
    }

    /** Nút chỉ có biểu tượng (thanh trên / thanh dưới): giữ lâu hiện tên nút. */
    private TextView barBtn(String icon, String desc, View.OnClickListener on) {
        TextView t = Ui.text(this, icon, 19, Ui.FG, false);
        t.setGravity(Gravity.CENTER);
        t.setContentDescription(desc);
        t.setClickable(true);
        t.setFocusable(true);
        if (Build.VERSION.SDK_INT >= 26) t.setTooltipText(desc);
        else t.setOnLongClickListener(v -> { Ui.toast(this, desc); return true; });
        Ui.ripple(t, Color.TRANSPARENT, 12, 0);
        t.setOnClickListener(on);
        return t;
    }

    private TextView miniBtn(String icon, String desc, Runnable act) {
        TextView t = barBtn(icon, desc, v -> { act.run(); armMini(); });
        t.setTextColor(Color.WHITE);
        t.setLayoutParams(new LinearLayout.LayoutParams(Ui.dp(44), Ui.dp(48)));
        return t;
    }

    /** Mã máy: từ màn danh sách (extra "id") hoặc từ link blueroblox://phone/<uuid>. */
    private static String phoneId(Intent it) {
        if (it == null) return null;
        String s = it.getStringExtra("id");
        if (s == null || s.isEmpty()) s = it.getStringExtra("pc");
        Uri d = it.getData();
        if ((s == null || s.isEmpty()) && d != null && "blueroblox".equalsIgnoreCase(d.getScheme()) && "pc".equalsIgnoreCase(d.getHost()))
            s = d.getLastPathSegment();
        if ((s == null || s.isEmpty()) && d != null && "blueroblox".equalsIgnoreCase(d.getScheme()) && "phone".equalsIgnoreCase(d.getHost()))
            s = d.getLastPathSegment();
        return cleanId(s);
    }

    /** 21/11: màn này mở MÁY PC (extra "pc" / link blueroblox://pc/<mã>)? */
    private static boolean isPcLink(Intent it) {
        if (it == null) return false;
        String s = it.getStringExtra("pc");
        if (s != null && !s.isEmpty()) return true;
        Uri d = it.getData();
        return d != null && "blueroblox".equalsIgnoreCase(d.getScheme()) && "pc".equalsIgnoreCase(d.getHost());
    }

    private static String cleanId(String s) {
        if (s == null) return null;
        s = s.trim();
        return UUID.matcher(s).matches() ? s.toLowerCase(Locale.ROOT) : null;
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        if (rtc != null) rtc.onForeground(true);                     // 06/12a: bỏ qua canh đứng hình UDP trong 3 giây đầu sau khi quay lại app
        keepOn = StreamPool.isEnabled(this);
        Reboots.visible++;
        if (loaded && !kicked && !stopped && client == null && !fixing) connect();     // đang khởi động lại máy → chờ xong mới nối (fixReboot)
        h.removeCallbacks(kbPoll);
        h.postDelayed(kbPoll, 1500);
        h.removeCallbacks(netTick);
        h.postDelayed(netTick, 1000);
        h.removeCallbacks(swrPoll);
        if (swrFirstLoaded) h.postDelayed(swrPoll, 60000L);
        Api.onOutdated = () -> { if (!isFinishing()) Updater.check(this, false); };   // máy chủ báo app cũ → hộp bắt buộc cập nhật
        Updater.check(this, false);
        if (ipTool != null) ipTool.resumeIfOpen();
    }

    @Override protected void onPause() {
        super.onPause();
        resumed = false;
        kbManual = false;
        kbDis = false; kbDisN = 0; kbDisAt = 0; imeSq = ""; kbDisHinted = false;
        if (rtc != null) rtc.onForeground(false);
        if (ipTool != null) ipTool.stopTimers();             // 02/01 · #173–#177: dừng hỏi lại trạng thái IP khi tạm rời màn
        Reboots.visible = Math.max(0, Reboots.visible - 1);
        h.removeCallbacks(kbPoll);
        h.removeCallbacks(netTick);
        h.removeCallbacks(swrPoll);
        h.removeCallbacks(clipSyncRun);
        if (isChangingConfigurations()) stopStream();                // 04/12d · rời màn / ra nền → đậu vào StreamPool giữ 5 phút
        else parkStream();
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            h.removeCallbacks(clipSyncRun);
            h.postDelayed(clipSyncRun, 250);
        }
    }

    @Override protected void onDestroy() {
        if (ipTool != null) { ipTool.destroy(); ipTool = null; }
        Reboots.unlisten(rbWatch);
        if (Build.VERSION.SDK_INT >= 33 && backCb != null)
            getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback((android.window.OnBackInvokedCallback) backCb);
        h.removeCallbacksAndMessages(null);
        if (isChangingConfigurations()) stopStream();
        else parkStream();
        if (isTaskRoot() && isFinishing() && !isChangingConfigurations()) StreamPool.closeAll();
        if (rtc != null) { rtc.release(); rtc = null; }
        if (screen != null) screen.release();
        super.onDestroy();
    }

    // ---------------- Kết nối ----------------
    private void load() {
        if (ipTool != null) ipTool.close();
        parkStream();                                                // 04/12d · chuyển máy → đậu máy cũ vào StreamPool thay vì đóng
        loaded = false;
        kicked = false;
        kbManual = false;
        kbDis = false; kbDisN = 0; kbDisAt = 0; imeSq = ""; kbDisHinted = false;
        stopped = false;
        api = "";
        fixing = false; srvMsg = ""; probN = 0;          // 16/11: đổi sang máy khác → bỏ trạng thái "đang khởi động lại" của máy trước
        real = false;                                    // 28/11: biết lại khi đọc xong máy mới (máy thật / ĐT đám mây)
        final String pid = id;
        if (!pc && keepOn && !Reboots.running(pid)) {    // 04/12d · máy đang đậu sống trong bể → nhận lại ngay, bỏ màn "Đang mở máy…"
            StreamPool.Entry pe = StreamPool.peek(pid);
            if (pe != null && pe.phoneMeta != null && pid.equals(pe.phoneMeta.optString("id"))) {
                applyPhoneMeta(pe.phoneMeta);
                loaded = true;
                veil.setVisibility(View.GONE);
                if (resumed) connect();
                return;
            }
        }
        showVeil(Ui.L("Đang mở máy…", "Opening phone…"), true, null, null);
        if (pc) {                                // 21/11: máy PC — không có dòng cloud_phones; tên lấy từ danh sách, máy chủ phát hình báo lại tên thật
            String nm = getIntent().getStringExtra("name");
            try { phone = new JSONObject().put("name", nm == null || nm.isEmpty() ? Ui.L("Máy PC", "PC") : nm).put("status", "active"); } catch (Exception ignored) { }
            title.setText(phone.optString("name"));
            info.setText(Ui.L("Máy PC · Windows", "PC · Windows"));
            try { screen.setVideoSize(1920, 1080); } catch (Exception ignored) { }
            kbDead = true;                       // máy PC không có cổng "bàn phím Android đang mở" — khách tự bấm ⌨️ khi cần gõ
            Api.<String>bg(() -> {                 // 21/11f · bảo trì riêng VPS GPU (admin bật trên web) → khách thường chưa vào được, admin vẫn vào
                Api.site();
                String m = Api.pcMaintMsg();
                if (m.isEmpty()) return "";
                return "admin".equals(Api.profile().optString("role")) ? "" : m;
            }, m -> {
                if (!pid.equals(id) || isFinishing()) return;
                if (m != null && !m.isEmpty()) { fail(m); return; }
                loaded = true;
                if (resumed) connect();
            }, e -> {                              // không đọc được (mạng) → cho vào như thường; máy chủ phát hình vẫn tự kiểm quyền
                if (!pid.equals(id) || isFinishing()) return;
                loaded = true;
                if (resumed) connect();
            });
            return;
        }
        Api.bg(() -> {
            JSONArray a = (JSONArray) Api.get("cloud_phones?id=eq." + pid + "&select=*");
            if (a.length() == 0) throw new Exception(Ui.L("Không tìm thấy máy.", "Phone not found."));
            return a.getJSONObject(0);
        }, p -> {
            if (!pid.equals(id) || isFinishing()) return;
            applyPhoneMeta(p);
            if (!"active".equals(phone.optString("status"))) { fail(Ui.L("Máy chưa chạy (đang tạo hoặc đã hết hạn).", "This phone is not running.")); return; }
            loaded = true;
            if (Reboots.running(pid)) { waitReboot(); return; }      // 16/11c: máy đang khởi động lại (app đang theo dõi) → chờ xong rồi tự vào
            if (resumed) connect();
        }, m -> { if (pid.equals(id)) fail(m); });
    }

    /** 04/12d · Điền tiêu đề / thông số / chế độ máy thật từ JSON máy (dùng chung cho load mới và nhận lại phiên đậu). */
    private void applyPhoneMeta(JSONObject p) {
        phone = p;
        title.setText(phone.optString("name"));
        String res = phone.optString("res", "720x1280");
        try {
            String[] wh = res.split("x");
            if (wh.length == 2) screen.setVideoSize(Integer.parseInt(wh[0].trim()), Integer.parseInt(wh[1].trim()));   // đoán tỉ lệ trước khi có hình
        } catch (Exception ignored) { }
        real = RealPhone.isReal(phone);
        if (kbFab != null) kbFab.setVisibility(!real && pref.getBoolean("show_kbfab", true) ? View.VISIBLE : View.GONE);
        if (real && kbOpen) kbShow(false);
        swrSync();
        info.setText(real ? RealPhone.info(phone)
                : phone.optInt("ram") + "GB · " + phone.optInt("cpu") + Ui.L(" nhân · ", " cores · ") + res + " · " + phone.optInt("fps", 30) + " FPS");
        if (winTop != null) winTop.setVisibility(View.VISIBLE);
        if (winMini != null) winMini.setVisibility(View.VISIBLE);
        vtxTick();                                                     // 12/12a · VTX2: dải trên (FPS · hạn máy) theo máy vừa đọc
    }

    /** Mở phiên phát hình (04/12d · ưu tiên nhận lại phiên đang đậu trong StreamPool; chưa có thì nối mới). */
    private void connect() {
        if (id == null) return;
        if (!loaded) { load(); return; }
        stopStream();
        kicked = false;
        stopped = false;
        srvMsg = ""; probN = 0; weakOn = false;
        if (!pc && keepOn && !rebooting()) {
            StreamPool.Entry e = StreamPool.take(id);
            if (e != null) { adopt(e); return; }
        }
        if (!rebooting()) showVeil(Ui.L("Đang kết nối…", "Connecting…"), true, null, null);
        client = new StreamClient(this, id, quality, net);
        client.setPc(pc);
        if (resRs) { client.setRs(true); resRs = false; }         // 12/12i · #124: vừa đổi độ phân giải máy → máy chủ đọc lại cỡ màn hình
        if (pc) client.fpsx(pcf);
        if (!pc) {
            startAudio(client);                                      // 05/12c · H
            if (rtc != null && RtcLink.isEnabled(this) && RtcLink.isSupported()) {
                client.setRtc(true);                                 // 06/12a: HELLO thêm "rtc":1
                rtc.attach(client);
            }
        }
        screen.attach(client);
        client.start();
    }

    /** 04/12d · Đóng hẳn (cả phiên đậu nếu có) rồi nối mới từ đầu — dùng cho nút "Mở lại" / "Tải lại hình" / khởi động lại. */
    private void forceConnect() {
        if (id != null) StreamPool.drop(id);
        stopStream();
        connect();
    }

    /** 04/12d · Nhận lại phiên đang đậu trong StreamPool: gắn lại màn hình, trả mức nét, xin khung khoá, phát lại endpoint/welcome. */
    private void adopt(StreamPool.Entry e) {
        client = e.client;
        client.setParked(false);
        client.setListener(net);
        if (!pc) {
            startAudio(client);
            client.audioCtl(audioOn);                                // 05/12c · H: nhận lại phiên đậu → bật lại gửi tiếng (nếu khách không tắt)
            if (rtc != null && RtcLink.isEnabled(this) && RtcLink.isSupported()) {
                rtc.attach(client);                                  // 06/12a: nhận lại phiên đậu → mở lại đường UDP sau onWelcome
            }
        }
        screen.attach(client);
        int w = client.lastWidth() > 0 ? client.lastWidth() : e.w;
        int hh = client.lastHeight() > 0 ? client.lastHeight() : e.h;
        if (w > 0 && hh > 0) screen.onVideoFormat(w, hh);
        client.limit(0, 0);
        if (!quality.equals(client.quality())) client.quality(quality);
        client.requestKeyframe();
        if (e.ep != null) net.onEndpoint(e.ep);
        JSONObject wel = client.lastWelcome() != null ? client.lastWelcome() : e.welcome;
        if (wel != null) net.onWelcome(wel, client.lastDirect());
        veil.setVisibility(View.GONE);
        if (!swrFirstLoaded) { swrFirstLoaded = true; swrRefresh(null); }
        h.removeCallbacks(swrPoll);
        h.postDelayed(swrPoll, 60000L);
    }

    /** 04/12d · Đậu phiên đang sống vào StreamPool (giữ 5 phút) nếu hợp lệ; còn lại đóng hẳn bằng stopStream(). */
    private void parkStream() {
        stopAudio();
        if (macro != null) macro.stopAll(true);
        StreamClient c = client;
        if (c != null && !pc) c.audioCtl(false);                     // 05/12c · H: phiên đậu (không ai nghe) → máy chủ thôi gửi tiếng
        boolean canPark = c != null && !pc && !kicked && !stopped && !fixing && !rebooting() && keepOn && c.isLive();
        if (rtc != null) rtc.detach(canPark, "đỗ nền");              // 06/12a: đỗ nền giữ TCP → báo "off" trước khi đóng đường UDP
        if (canPark && StreamPool.park(this, c.phoneId(), c, phone)) {
            client = null;
            if (screen != null) screen.attach(null);
            return;
        }
        stopStream();
    }

    private void stopStream() {
        stopAudio();
        if (rtc != null) rtc.detach(false, "");                      // 06/12a: đóng sạch PeerConnection + trả màn hình về TCP
        if (macro != null) macro.stopAll(true);
        if (client != null) { client.close(); client = null; }
        if (screen != null) screen.attach(null);
    }

    private final StreamClient.Listener net = new StreamClient.Listener() {
        @Override public void onConnecting(int attempt, String why) {
            if (rebooting() || fixing) return;
            if (attempt > 0 && srvRecent()) { showSrv(); return; }     // máy chủ vừa nói rõ tình trạng → giữ câu đó (không nháy qua lại)
            if (attempt <= 0) showVeil(Ui.L("Đang kết nối…", "Connecting…"), true, null, null);
            else showVeil(Ui.L("Đang kết nối lại… (lần " + attempt + ")", "Reconnecting… (attempt " + attempt + ")")
                    + (why == null || why.isEmpty() ? "" : "\n" + why), true, Ui.L("Mở lại", "Reopen"), ControlActivity.this::forceConnect);
        }

        @Override public void onEndpoint(JSONObject ep) {
            JSONObject s = ep.optJSONObject("stream");
            String a = s == null || s.isNull("api") ? "" : s.optString("api", "").trim();
            api = a.startsWith("https://") ? a : "";
            if (!pc && !real && id != null && !api.isEmpty()) WinTab.homeLang(api, id);      // 03/12e: báo ngôn ngữ của khách cho màn hình chính CloudBlue trong máy
            if (macro != null) macro.pollServerStatus();
            Api.direct(api, s);                          // công cụ máy (cài APK, clone, khởi động lại…) đi thẳng tới máy chủ, không cần tên miền
        }

        @Override public void onWelcome(JSONObject w, boolean direct) {
            if (!pc && !audioOn && client != null) client.audioCtl(false);   // 05/12c · H: khách đang tắt tiếng → báo máy chủ thôi gửi
            if (!pc && !real && client != null) {                             // 12/12c · #112 (14/12l · #168: máy thật giữ bàn phím ảo trên máy, không bật bàn phím khách đè lên)
                imeSrv = w.optInt("ime", 0) == 1;
                h.removeCallbacks(kbPoll);
                if (imeSrv) client.imeWatch(true);
                else if (resumed && !kbDead) h.postDelayed(kbPoll, 1500);
            } else if (real) {
                imeSrv = false;
                h.removeCallbacks(kbPoll);
            }
            if (!pc && rtc != null && client != null) rtc.onWelcome(client, w);   // 06/12a: WELCOME có "rtc":1 → mở đường UDP song song
            if (hasWindowFocus()) {
                h.removeCallbacks(clipSyncRun);
                h.postDelayed(clipSyncRun, 700);
            }
            if (stats.getVisibility() == View.VISIBLE) {
                String line = direct ? Ui.L("trực tiếp", "direct") : Ui.L("trung chuyển", "relay");   // 28/11: không nêu nhà cung cấp
                if (!pc && rtc != null) line += "\n" + rtc.statusLine();
                stats.setText(statsAdm ? line : "…");          // 06/12i: khách không thấy đường đi / UDP
            }
            // màn chờ ẩn khi khung hình đầu tiên hiện (StreamView báo)
        }

        @Override public void onClipboard(String text) { phoneCopied(text); }

        @Override public void onRemoteIme(boolean on, boolean pw) { if (pc) pcIme(on); }
        @Override public void onPhoneIme(JSONObject j) { if (!pc && !real) phoneIme(j); }
        @Override public void onMacro(JSONObject res) { if (macro != null) macro.onRelayReply(res); }

        @Override public void onStats(int fps, int kbps, int ping, boolean direct, JSONObject server) {
            if (ControlActivity.this.ping != ping) { ControlActivity.this.ping = ping; paintBall(); }   // nút nổi: độ trễ mạng
            boolean weak = server != null && server.optInt("weak", 0) == 1;      // 16/11: máy chủ đang phải giảm nét vì mạng của khách yếu
            if (weak && !weakOn) weakT = SystemClock.uptimeMillis();
            weakOn = weak;
            boolean gfx = server != null && server.optInt("gfx", 0) == 1;        // 28/11b: màn THẬT của máy đang bị vẽ hỏng (rác màu) → hỏi khởi động lại
            if (gfx && !gfxOn && !fixing && !rebooting() && !isFinishing()) gfxAsk();
            gfxOn = gfx;
            netBadge();
            if (server != null) statsAdm = server.has("ctl");
            if (stats.getVisibility() != View.VISIBLE) return;
            String line = fps + " fps · " + kbps + " kbps · " + (ping >= 0 ? ping + " ms" : "– ms");
            if (statsAdm) {                                       // 06/12i: đường đi · mạng yếu · dòng UDP CHỈ cho admin
                line += " · " + (direct ? Ui.L("trực tiếp", "direct") : Ui.L("trung chuyển", "relay"))
                        + (weak ? Ui.L(" · mạng yếu", " · weak net") : "");
                if (!pc && rtc != null) line += "\n" + rtc.statusLine();
            }
            stats.setText(line);
        }

        @Override public void onProblem(String code, String msg) { onProblemX(code, msg, null); }

        @Override public void onProblemX(String code, String msg, JSONObject x) {
            if (rebooting() || fixing) return;
            boolean fix = x != null && "reboot".equals(x.optString("fix", "")), boot = x != null && x.optInt("boot", 0) == 1;
            probN = "INTERNAL".equals(code) ? probN + 1 : 0;
            String m = msg == null ? "" : Ui.srv(msg);
            if (!fix && !boot && probN >= 3) {           // máy chủ bản cũ báo lỗi chung chung 3 lần liền → vẫn cho khách tự khởi động lại máy
                fix = true;
                m += "\n" + Ui.L("Vẫn chưa vào được? Bấm “Khởi động lại máy” (1–2 phút, dữ liệu giữ nguyên).",
                        "Still stuck? Tap “Restart phone” (1–2 minutes, your data is kept).");
            }
            srvMsg = m; srvFix = fix; srvBoot = boot; srvAt = SystemClock.uptimeMillis();
            showSrv();
        }

        @Override public void onStopped(String code, String msg) { streamStopped(code, msg); }
    };


    // ------------------------------------------------------------------ 05/12c · H: phát âm thanh Opus (MediaCodec → AudioTrack)
    private void updateAudioUi() {
        String ic = audioOn ? "🔊" : "🔇";
        String desc = audioOn ? Ui.L("Tắt tiếng máy", "Mute phone audio") : Ui.L("Bật tiếng máy", "Unmute phone audio");
        if (audioTop != null) {
            audioTop.setText(ic);
            audioTop.setAlpha(audioOffMsg.isEmpty() ? 1f : 0.45f);
            audioTop.setContentDescription(desc);
        }
        if (audioMini != null) {
            audioMini.setText(ic);
            audioMini.setAlpha(audioOffMsg.isEmpty() ? 1f : 0.45f);
            audioMini.setContentDescription(desc);
        }
    }

    private void toggleAudio() {
        if (!audioOffMsg.isEmpty()) {
            Ui.toast(this, audioOffMsg);
            return;
        }
        audioOn = !audioOn;
        if (pref != null) pref.edit().putBoolean("audio_on", audioOn).apply();
        updateAudioUi();
        if (client != null) client.audioCtl(audioOn);
        if (audioPlayer != null) audioPlayer.setEnabled(audioOn);
        Ui.toast(this, audioOn ? Ui.L("🔊 Đã bật âm thanh máy", "🔊 Phone audio ON") : Ui.L("🔇 Đã tắt âm thanh máy", "🔇 Phone audio muted"));
    }

    private void startAudio(StreamClient c) {
        stopAudio();
        if (pc || c == null) return;
        audioOffMsg = "";
        updateAudioUi();
        audioPlayer = new AudioPlayer(audioOn, off -> h.post(() -> {
            audioOffMsg = off == null ? "" : off;
            updateAudioUi();
        }));
        c.setAudio(true);
        c.setAudioSink(audioPlayer);
    }

    private void stopAudio() {
        AudioPlayer ap = audioPlayer;
        audioPlayer = null;
        if (ap != null) ap.release();
    }

    /** 05/12c · H: Giải mã Opus bằng MediaCodec("audio/opus") + phát qua AudioTrack (USAGE_GAME / CONTENT_TYPE_MUSIC, 48 kHz stereo).
     *  Trễ > 300 ms tự bỏ bớt gói cho đuổi kịp; mọi lỗi giải mã chỉ tắt tiếng phiên này, tuyệt đối không làm hỏng luồng hình. */
    private static final class AudioPlayer implements StreamClient.AudioSink {
        private static final byte[] DEFAULT_OPUS_HEAD = new byte[]{
                'O', 'p', 'u', 's', 'H', 'e', 'a', 'd', 1, 2, 0x38, 1, (byte) 0x80, (byte) 0xbb, 0, 0, 0, 0, 0
        };
        private static final long SEEK_PREROLL_NS = 80_000_000L;     // 80 ms seek pre-roll (little-endian)
        private static final long MAX_LAG_MS = 300L;                 // trễ > 300 ms → bỏ bớt gói cho đuổi kịp
        private static final int MAX_Q = 18;

        interface OffCb { void onOff(String reason); }

        private static final class Pkt {
            final long ptsUs, atMs;
            final byte[] data;
            Pkt(long p, long a, byte[] d) { ptsUs = p; atMs = a; data = d; }
        }

        private final Object lock = new Object();
        private final ArrayDeque<Pkt> q = new ArrayDeque<>();
        private final OffCb offCb;
        private volatile boolean enabled;
        private volatile boolean closed = false;
        private volatile boolean dead = false;
        private JSONObject pendingCfg = null;
        private Thread worker;
        private MediaCodec codec;
        private AudioTrack track;

        AudioPlayer(boolean enabled, OffCb offCb) {
            this.enabled = enabled;
            this.offCb = offCb;
        }

        void setEnabled(boolean on) {
            enabled = on;
            if (!on) {
                synchronized (lock) { q.clear(); }
                AudioTrack t = track;
                if (t != null) { try { t.pause(); t.flush(); } catch (Throwable ignored) { } }
            } else {
                AudioTrack t = track;
                if (t != null) { try { t.play(); } catch (Throwable ignored) { } }
            }
        }

        @Override public void onAudioInfo(JSONObject info) {
            if (closed || dead || info == null) return;
            String off = info.optString("off", "");
            if (!off.isEmpty()) {
                dead = true;
                if (offCb != null) offCb.onOff(off);
                release();
                return;
            }
            if (offCb != null) offCb.onOff("");
            synchronized (lock) {
                pendingCfg = info;
                q.clear();
                if (worker == null && !closed) {
                    worker = new Thread(this::loop, "BRS-audio");
                    worker.start();
                }
                lock.notifyAll();
            }
        }

        @Override public void onAudioFrame(long ptsUs, byte[] buf, int off, int len) {
            if (closed || dead || !enabled || len <= 0) return;
            byte[] copy = new byte[len];
            System.arraycopy(buf, off, copy, 0, len);
            long now = SystemClock.uptimeMillis();
            synchronized (lock) {
                while (q.size() >= MAX_Q) q.pollFirst();
                q.addLast(new Pkt(ptsUs, now, copy));
                lock.notifyAll();
            }
        }

        private static ByteBuffer leLong(long v) {
            ByteBuffer b = ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN);
            b.putLong(v);
            b.flip();
            return b;
        }

        private void configure(JSONObject info) throws Exception {
            closeCodec();
            int rate = info.optInt("rate", 48000);
            int ch = info.optInt("ch", 2);
            if (rate <= 0) rate = 48000;
            if (ch < 1 || ch > 2) ch = 2;
            byte[] head = DEFAULT_OPUS_HEAD;
            String h64 = info.optString("head", "");
            if (!h64.isEmpty()) {
                try {
                    byte[] dec = Base64.decode(h64, Base64.DEFAULT);
                    if (dec != null && dec.length >= 19) head = dec;
                } catch (Throwable ignored) { }
            }
            long preSkipSamples = 312L;
            if (head.length >= 12) {
                preSkipSamples = ((head[10] & 0xFFL) | ((head[11] & 0xFFL) << 8));
            }
            long preSkipNs = (preSkipSamples * 1_000_000_000L) / 48000L;

            MediaFormat fmt = MediaFormat.createAudioFormat("audio/opus", rate, ch);
            fmt.setByteBuffer("csd-0", ByteBuffer.wrap(head));
            fmt.setByteBuffer("csd-1", leLong(preSkipNs));
            fmt.setByteBuffer("csd-2", leLong(SEEK_PREROLL_NS));
            MediaCodec mc = MediaCodec.createDecoderByType("audio/opus");
            mc.configure(fmt, null, null, 0);
            mc.start();

            int chMask = ch == 1 ? AudioFormat.CHANNEL_OUT_MONO : AudioFormat.CHANNEL_OUT_STEREO;
            int minBuf = AudioTrack.getMinBufferSize(rate, chMask, AudioFormat.ENCODING_PCM_16BIT);
            int bufSize = Math.max(Math.max(minBuf, 4096), rate * ch * 2 / 10);
            AudioTrack tr = new AudioTrack.Builder()
                    .setAudioAttributes(new AudioAttributes.Builder()
                            .setUsage(AudioAttributes.USAGE_GAME)
                            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                            .build())
                    .setAudioFormat(new AudioFormat.Builder()
                            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                            .setSampleRate(rate)
                            .setChannelMask(chMask)
                            .build())
                    .setBufferSizeInBytes(bufSize)
                    .setTransferMode(AudioTrack.MODE_STREAM)
                    .build();
            if (enabled) tr.play();
            codec = mc;
            track = tr;
        }

        private void loop() {
            MediaCodec.BufferInfo bi = new MediaCodec.BufferInfo();
            try {
                while (!closed && !dead) {
                    JSONObject cfg = null;
                    Pkt pkt = null;
                    synchronized (lock) {
                        while (!closed && !dead && pendingCfg == null && q.isEmpty()) {
                            lock.wait(200);
                        }
                        if (closed || dead) break;
                        if (pendingCfg != null) { cfg = pendingCfg; pendingCfg = null; }
                        else {
                            long now = SystemClock.uptimeMillis();
                            while (q.size() > 1 && now - q.peekFirst().atMs > MAX_LAG_MS) q.pollFirst();
                            pkt = q.pollFirst();
                        }
                    }
                    if (cfg != null) { configure(cfg); continue; }
                    if (pkt == null || !enabled || codec == null || track == null) continue;
                    if (SystemClock.uptimeMillis() - pkt.atMs > MAX_LAG_MS) continue;
                    int inIdx = codec.dequeueInputBuffer(15000);
                    if (inIdx >= 0) {
                        ByteBuffer inBuf = codec.getInputBuffer(inIdx);
                        if (inBuf != null) {
                            inBuf.clear();
                            inBuf.put(pkt.data, 0, Math.min(pkt.data.length, inBuf.remaining()));
                            codec.queueInputBuffer(inIdx, 0, Math.min(pkt.data.length, inBuf.capacity()), pkt.ptsUs, 0);
                        }
                    }
                    while (!closed && !dead) {
                        int outIdx = codec.dequeueOutputBuffer(bi, 2000);
                        if (outIdx >= 0) {
                            if (bi.size > 0 && enabled) {
                                ByteBuffer outBuf = codec.getOutputBuffer(outIdx);
                                if (outBuf != null) {
                                    outBuf.position(bi.offset);
                                    outBuf.limit(bi.offset + bi.size);
                                    byte[] pcm = new byte[bi.size];
                                    outBuf.get(pcm);
                                    track.write(pcm, 0, pcm.length);
                                }
                            }
                            codec.releaseOutputBuffer(outIdx, false);
                        } else {
                            break;
                        }
                    }
                }
            } catch (Throwable ignored) {
                dead = true;                                         // lỗi giải mã → chỉ tắt tiếng phiên này, hình vẫn chạy
            } finally {
                closeCodec();
            }
        }

        private void closeCodec() {
            MediaCodec mc = codec; codec = null;
            if (mc != null) { try { mc.stop(); } catch (Throwable ignored) { } try { mc.release(); } catch (Throwable ignored) { } }
            AudioTrack tr = track; track = null;
            if (tr != null) { try { tr.stop(); } catch (Throwable ignored) { } try { tr.release(); } catch (Throwable ignored) { } }
        }

        void release() {
            closed = true;
            synchronized (lock) { q.clear(); lock.notifyAll(); }
            Thread w = worker; worker = null;
            if (w != null) w.interrupt();
            closeCodec();
        }
    }

    private void streamStopped(String code, String msg) {
        stopStream();
        if ("KICKED".equals(code)) {
            kicked = true;
            showVeil("📱 " + Ui.L("Máy đang được mở ở nơi khác", "This phone is open somewhere else") + "\n\n"
                            + Ui.L("Mỗi máy chỉ xem được ở 1 nơi (app, máy tính…) để hình luôn mượt.", "A phone can only be viewed in one place at a time."),
                    false, Ui.L("Mở lại tại đây", "Open here"), this::forceConnect);
            return;
        }
        if ("LOGIN".equals(code)) { StreamPool.closeAll(); Api.logout(); toLogin(); return; }
        stopped = true;
        if ("AUTH".equals(code) && msg != null && (msg.contains("đổi mật khẩu") || msg.contains("đăng xuất khỏi mọi thiết bị"))) {   // 13/12a · #131
            StreamPool.closeAll(); Api.logout(); Ui.toast(this, Ui.srv(msg)); toLogin(); return;
        }
        if ("AUTH".equals(code)) {
            showVeil(Ui.srv(msg), false, Ui.L("Đăng nhập lại", "Log in again"), () -> { StreamPool.closeAll(); Api.logout(); toLogin(); });
            return;
        }
        showVeil(Ui.srv(msg), false, Ui.L("Thử lại", "Retry"), this::forceConnect);
    }

    private void toLogin() {
        Intent i = new Intent(this, LoginScreen.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        if (id != null) i.putExtra("open_phone", id);
        startActivity(i);
        finish();
    }

    /** Khung hình đầu tiên đã lên → ẩn màn chờ. */
    private void frameShown() {
        if (pc && !pref.getBoolean("pc_tip", false)) {                // 21/11f · lần đầu: chỉ chỗ đổi kiểu chạm / xoay màn
            pref.edit().putBoolean("pc_tip", true).apply();
            Ui.toast(this, Ui.L("Mẹo: bấm 🖐 để chọn kiểu chạm (bàn di chuột, phóng to) và xoay màn.", "Tip: tap 🖐 to pick touch mode (trackpad, zoom) and rotation."));
        }
        if (kicked || stopped || rebooting() || client == null) return;
        srvMsg = ""; probN = 0;
        veil.setVisibility(View.GONE);
        maybeDispHint();
        Blue.playTask(this);                     // 💎 nhiệm vụ "mở máy đám mây" (SQL v27) — mỗi ngày 1 lần, im lặng nếu đã nhận / chưa bật
        if (!swrFirstLoaded) { swrFirstLoaded = true; swrRefresh(null); }
        h.removeCallbacks(swrPoll);
        h.postDelayed(swrPoll, 60000L);
    }

    private boolean rebooting() { return rebootUntil > SystemClock.uptimeMillis(); }

    // ---------------- 16/11 · màn chờ theo câu máy chủ báo + nút Khởi động lại máy ----------------
    private boolean srvRecent() { return !srvMsg.isEmpty() && SystemClock.uptimeMillis() - srvAt < 30000; }

    /** Máy đang được bật lại (boot) → chỉ chờ, tự vào · cần sửa (fix) → nút "Khởi động lại máy" · còn lại → "Đang thử lại…" như cũ. */
    private void showSrv() {
        String t = srvMsg + (srvBoot ? "" : "\n" + Ui.L("Đang thử lại…", "Retrying…"));
        if (srvFix && !real) showVeil(t, true, "⚡ " + Ui.L("Khởi động lại máy", "Restart phone"), this::fixAsk);
        else showVeil(t, true, null, null);
    }

    /** 28/11b: máy chủ báo màn máy đang lỗi hiển thị (giả lập vẽ hỏng — khởi động lại là hết) → hỏi khách 1 lần mỗi lần màn hỏng. */
    private void gfxAsk() {
        if (real) return;                            // máy thật: không có giả lập để khởi động lại
        Ui.confirm(this, Ui.L("Màn hình máy đang lỗi hiển thị", "The phone's screen isn't drawing correctly"),
                Ui.L("Hình trong máy đang bị nhiễu màu. Khởi động lại máy là hết — khoảng 1–2 phút, app đang mở sẽ tắt, dữ liệu vẫn giữ nguyên.",
                        "The picture inside the phone is garbled. Restarting the phone fixes it — about 1–2 minutes; running apps close, your data is kept."),
                Ui.L("Khởi động lại", "Restart"), this::fixReboot);
    }

    private void fixAsk() {
        if (real) { realNo(); return; }
        rebootAsk();
    }

    private void rebootAsk() {
        Ui.confirm(this, Ui.L("Khởi động lại máy?", "Restart this phone?"),
                Ui.L("Máy tắt rồi bật lại, khoảng 1–2 phút. App đang mở trong máy sẽ tắt — dữ liệu vẫn giữ nguyên.",
                        "The phone restarts in 1–2 minutes. Running apps will close — your data is kept."),
                Ui.L("Khởi động lại", "Restart"), this::fixReboot);
    }

    /** Khởi động lại máy rồi CHỜ máy chủ làm xong mới nối lại (trước đây đoán 45 giây — máy treo cần lâu hơn thì quay mãi).
     *  Trong lúc chờ không nối phát hình (máy đang tắt / bật). Xong → tự vào máy; lỗi → báo rõ + nút Thử lại. */
    private String rbStep = "";
    private final Runnable rbTick = new Runnable() { @Override public void run() {
        if (!fixing || isFinishing()) return;
        long t = Reboots.since(ControlActivity.this, id);
        int s = t > 0 ? (int) ((System.currentTimeMillis() - t) / 1000) : 0;
        showVeil("🔄 " + Ui.L("Đang khởi động lại máy… đã " + s + " giây (thường 1–2 phút).", "Restarting the phone… " + s + " s so far (usually 1–2 minutes).")
                        + (rbStep.isEmpty() ? "" : "\n" + rbStep)
                        + "\n\n" + Ui.L("Bạn có thể thoát app — máy vẫn tự khởi động, xong sẽ có thông báo.", "You can leave the app — it keeps restarting and you'll get a notification."),
                true, "← " + Ui.L("Về danh sách", "Back to list"), ControlActivity.this::finish);
        h.postDelayed(this, 1000);
    } };

    private final Reboots.Watch rbWatch = (p, done, ok, msg) -> {        // 16/11c: theo dõi việc khởi động lại (bấm ở đây hay ở danh sách)
        if (!done || p == null || !p.equals(id) || isFinishing()) return;
        Reboots.unlisten(this.rbWatch);
        h.removeCallbacks(rbTick);
        fixing = false;
        if (ok) { if (resumed && loaded) forceConnect(); }
        else showVeil(Ui.L("Chưa khởi động lại được: ", "Couldn't restart: ") + msg + "\n" + Ui.L("Bấm Thử lại; vẫn lỗi thì báo hỗ trợ kèm tên máy.", "Tap Retry; if it keeps failing, contact support with the phone name."),
                false, Ui.L("Thử lại", "Retry"), this::forceConnect);
    };
    /** 16/11c: máy đang khởi động lại → màn chờ có giây đếm + nút về danh sách; xong tự vào (rbWatch). */
    private void waitReboot() {
        fixing = true; srvMsg = ""; probN = 0;
        if (id != null) StreamPool.drop(id);
        stopStream();
        Reboots.listen(rbWatch);
        h.removeCallbacks(rbTick);
        rbTick.run();
    }

    private void fixReboot() {
        if (fixing || id == null) return;
        rbStep = "";
        final String pid = id, nm = phone == null ? "" : phone.optString("name");
        Reboots.start(this, pid, nm, api, msg -> { if (pid.equals(id)) rbStep = msg; }, null, null);    // 16/11c: chạy ngầm (thoát màn / app vẫn theo dõi)
        waitReboot();
    }

    /** (cũ, giữ để đối chiếu — không dùng nữa) */
    private void fixRebootOld() {
        if (fixing || id == null) return;
        fixing = true; srvMsg = ""; probN = 0;
        stopStream();
        showVeil(Ui.L("Đang khởi động lại máy… (1–2 phút)", "Restarting the phone… (1–2 minutes)"), true, null, null);
        final String base = api, pid = id;
        Api.bgLong(() -> {
            JSONObject j = Api.cpAt(base, "POST", pid + "/reboot", new JSONObject());
            String job = j.optString("job", "");
            if (job.isEmpty()) { Thread.sleep(45000); return ""; }             // máy chủ rất cũ (không trả mã việc) → chờ như trước
            int miss = 0;
            for (int i = 0; i < 200; i++) {                                    // tối đa ~5 phút
                Thread.sleep(1500);
                JSONObject q;
                try { q = Api.cpAt(base, "GET", "job?id=" + job, null); miss = 0; }
                catch (Exception e) { if (++miss >= 8) throw e; continue; }    // mạng chập chờn lúc hỏi → hỏi lại, 8 lần liền mới bỏ
                String st = q.optString("state"), msg = q.optString("msg");
                if ("done".equals(st)) return msg;
                if ("error".equals(st)) throw new Exception(msg.isEmpty() ? Ui.L("Chưa khởi động lại được.", "Couldn't restart.") : msg);
                if (!msg.isEmpty()) Api.ui(() -> { if (fixing && pid.equals(id) && !isFinishing()) showVeil(msg, true, null, null); });
            }
            return "";
        }, msg -> {
            if (!pid.equals(id) || isFinishing()) return;
            fixing = false;
            if (resumed && loaded) connect();
        }, m -> {
            if (!pid.equals(id) || isFinishing()) return;
            fixing = false;
            showVeil(Ui.L("Chưa khởi động lại được: ", "Couldn't restart: ") + m + "\n" + Ui.L("Bấm Thử lại; vẫn lỗi thì báo hỗ trợ kèm tên máy.", "Tap Retry; if it keeps failing, contact support with the phone name."),
                    false, Ui.L("Thử lại", "Retry"), this::connect);
        });
    }

    /** Ô chữ nhỏ trên hình: mạng im lặng quá 2,5 giây → "đang chờ hình" · máy chủ vừa phải giảm nét vì mạng yếu → báo 8 giây. */
    private void netBadge() {
        if (netChip == null || veil == null) return;
        String t = null;
        if (veil.getVisibility() != View.VISIBLE && client != null) {
            long quiet = client.silentMs(), now = SystemClock.uptimeMillis();
            if (quiet > 2500) t = "⏳ " + Ui.L("Mạng chậm — đang chờ hình…", "Slow network — waiting for video…");
            else if (weakOn && now - weakT < 8000) t = "📶 " + Ui.L("Mạng yếu — đã giảm nét cho hình mượt", "Weak network — quality lowered to stay smooth");
        }
        if (t == null) { if (netChip.getVisibility() != View.GONE) netChip.setVisibility(View.GONE); return; }
        if (!t.contentEquals(netChip.getText())) netChip.setText(t);
        if (netChip.getVisibility() != View.VISIBLE) netChip.setVisibility(View.VISIBLE);
    }

    private final Runnable netTick = new Runnable() {
        @Override public void run() {
            netBadge();
            vtxTick();                                                 // 12/12a · VTX2: dải trên đếm ngược hạn từng giây
            if (resumed) h.postDelayed(this, 1000);
        }
    };

    private void showVeil(String t, boolean spin, String btn, Runnable act) {
        veil.setVisibility(View.VISIBLE);
        veilText.setText(t);
        veilSpin.setVisibility(spin ? View.VISIBLE : View.GONE);
        veilAct = act;
        if (btn != null && act != null) { veilBtn.setText(btn); veilBtn.setVisibility(View.VISIBLE); }
        else veilBtn.setVisibility(View.GONE);
    }

    private void fail(String m) {
        Runnable again = loaded ? this::connect : this::load;
        showVeil(m, false, Ui.L("Thử lại", "Retry"), again);
    }

    /** Máy vừa copy chữ → đưa vào bộ nhớ copy của điện thoại + cập nhật hộp "Copy từ máy" nếu đang mở. */
    private void phoneCopied(String text) {
        if (text == null || text.isEmpty()) return;
        boolean asked = SystemClock.uptimeMillis() - clipWantAt < 6000L;
        if (!asked && ownClip(text)) return;                          // chính chữ app vừa dán sang
        lastPhoneClip = text;
        clipWantAt = 0L;
        try {
            ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
            if (cm != null) {
                cm.setPrimaryClip(ClipData.newPlainText("Cloud Phone", text));
                if (Build.VERSION.SDK_INT >= 26) {
                    ClipDescription d = cm.getPrimaryClipDescription();
                    if (d != null) clipSeenTs = d.getTimestamp();
                }
            }
        } catch (Exception ignored) { }
        if (clipOutBox != null) {
            try {
                clipOutBox.setText(text);
                if (clipOutHint != null) clipOutHint.setText(Ui.L("✓ Đã lấy nội dung mới từ máy và chép sẵn vào điện thoại của bạn.",
                        "✓ Fetched latest text and copied to your phone's clipboard."));
            } catch (Exception ignored) { }
        }
        Ui.toast(this, "📋 " + Ui.L("Đã copy từ máy ra điện thoại: ", "Copied from phone: ") + (text.length() > 60 ? text.substring(0, 60) + "…" : text));
    }

    private void rememberClip(String t) {
        sentClips.remove(t);
        sentClips.put(t, SystemClock.uptimeMillis());
        while (sentClips.size() > 16) sentClips.remove(sentClips.keySet().iterator().next());
    }

    private boolean ownClip(String t) {
        Long at = sentClips.get(t);
        return at != null && SystemClock.uptimeMillis() - at < 15000;
    }

    /** Tự đẩy chữ khách vừa copy trên điện thoại vào bộ nhớ copy của máy cloud (chỉ đặt, không dán) khi quay lại màn điều khiển. */
    private void clipSyncIn() {
        if (!clipSyncOn || client == null || !client.isLive() || !hasWindowFocus()) return;
        try {
            ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
            if (cm == null) return;
            ClipDescription d = cm.getPrimaryClipDescription();
            if (d == null) return;
            long ts = Build.VERSION.SDK_INT >= 26 ? d.getTimestamp() : 0L;
            if (ts != 0 && ts == clipSeenTs) return;
            clipSeenTs = ts;
            if (!d.hasMimeType("text/*")) return;
            ClipData cd = cm.getPrimaryClip();
            if (cd == null || cd.getItemCount() <= 0) return;
            CharSequence cs = cd.getItemAt(0).coerceToText(this);
            if (cs == null) return;
            String text = cs.toString().replace("\r\n", "\n").replace("\r", "\n");
            if (text.trim().isEmpty() || text.length() > 16000) return;
            if (text.equals(lastPhoneClip) || text.equals(clipPushed) || ownClip(text)) return;
            clipPushed = text;
            rememberClip(text);
            client.clipSet(text, false);
            Ui.toast(this, pc
                    ? Ui.L("📋 Đã đưa chữ bạn vừa copy vào máy — chuột phải → Dán hoặc Ctrl+V", "📋 Your copied text is now on the PC — right-click → Paste or Ctrl+V")
                    : Ui.L("📋 Đã đưa chữ bạn vừa copy vào máy — giữ tay vào ô nhập trong máy → Dán", "📋 Your copied text is now on the phone — press and hold a text field → Paste"));
        } catch (Exception ignored) { }
    }

    private boolean live() {
        if (client != null && client.isLive()) return true;
        Ui.toast(this, Ui.L("Đang kết nối máy, thử lại sau giây lát.", "Still connecting, try again in a moment."));
        return false;
    }

    // ---------------- Phím / lệnh Android ----------------
    private void cmd(String name) { if (live()) client.cmd(name); }

    private void press(int code) { if (client != null) client.press(code, 0); }

    /** Phím thật (bàn phím Bluetooth / USB) khi không gõ vào ô vô hình → gửi thẳng sang máy cloud. */
    @Override public boolean dispatchKeyEvent(KeyEvent e) {
        if (client != null && client.isLive() && hardwareKey(e)) return true;
        return super.dispatchKeyEvent(e);
    }

    private boolean hardwareKey(KeyEvent e) {
        if (sink != null && sink.hasFocus()) return false;
        if (drawer != null && drawer.isOpen()) return false;    // 12/12a · VTX2: ngăn kéo Công cụ đang mở → không gửi phím sang máy
        InputDevice d = e.getDevice();
        if (d == null || d.isVirtual() || d.getKeyboardType() != InputDevice.KEYBOARD_TYPE_ALPHABETIC) return false;
        if ((e.getSource() & InputDevice.SOURCE_KEYBOARD) != InputDevice.SOURCE_KEYBOARD) return false;
        int k = e.getKeyCode();
        if (k == KeyEvent.KEYCODE_BACK || k == KeyEvent.KEYCODE_VOLUME_UP || k == KeyEvent.KEYCODE_VOLUME_DOWN
                || k == KeyEvent.KEYCODE_VOLUME_MUTE || k == KeyEvent.KEYCODE_POWER || k == KeyEvent.KEYCODE_HOME) return false;
        if (e.getAction() == KeyEvent.ACTION_DOWN) client.key(StreamClient.KEY_DOWN, k, e.getMetaState());
        else if (e.getAction() == KeyEvent.ACTION_UP) client.key(StreamClient.KEY_UP, k, e.getMetaState());
        else return false;
        return true;
    }

    // ---------------- Bàn phím: ô gõ vô hình ----------------
    /** Hỏi máy cloud mỗi ~1 giây: có đang chờ gõ chữ không → tự hiện / ẩn bàn phím điện thoại (máy chủ không có /ime thì thôi hỏi). */
    private final Runnable kbPoll = new Runnable() {
        @Override public void run() {
            if (real) return;
            if (!resumed || id == null || kbDead || imeSrv) return;
            if (kbBusy || client == null) { h.postDelayed(this, 1200); return; }        // cả khi ẩn thanh / màn ngang (chat trong game)
            kbBusy = true;
            final String pid = id, base = api;
            Api.bg(() -> {
                try { return Api.cpAt(base, "GET", pid + "/ime", null); }
                catch (Api.ApiError e) { if (e.status == 404 || e.status == 405 || e.status == 501) return null; throw e; }
            }, j -> {
                kbBusy = false;
                if (j == null) { kbDead = true; return; }
                if (pid.equals(id)) {
                    boolean on = j.optBoolean("shown");
                    if (on) { kbOff = 0; if (!remoteIme) kbShow(true); remoteIme = true; }
                    else { remoteIme = false; if (kbOpen && !kbManual && ++kbOff >= 2) kbShow(false); }
                }
                if (resumed) h.postDelayed(this, 1000);
            }, m -> { kbBusy = false; if (resumed) h.postDelayed(this, 4000); });
        }
    };

    /** 17/12f · #248: khách chủ động bấm ⌨️ / Bàn phím để mở hoặc đóng — mở tay thì máy báo ime:0 không tự cụp. */
    private void kbToggleManual() {
        boolean open = !(kbOpen && imeUp);
        kbManual = open;
        if (open) kbDis = false;
        kbShow(open);
    }

    /** 25/12 · #51: đưa ô gõ về trạng thái tắt (dùng chung cho kbShow(false) và khi khách tự cụp bàn phím). */
    private void kbOffState() {
        kbOpen = false;
        kbManual = false;
        resetSink();
        if (sink != null) {
            sink.clearFocus();
            sink.setFocusable(false);
            sink.setFocusableInTouchMode(false);
        }
    }

    private void kbShow(boolean on) {
        if (drawer != null && drawer.searching()) return;       // 12/12a · VTX2: khách đang gõ ô "Tìm công cụ…" → không giành / tắt bàn phím
        if (!on) kbHideAt = SystemClock.uptimeMillis();
        kbOpen = on;
        if (!on) kbManual = false;
        InputMethodManager im = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        if (on) {
            sink.setFocusable(true);
            sink.setFocusableInTouchMode(true);
            sink.requestFocus();
            h.postDelayed(() -> { if (im != null && kbOpen) im.showSoftInput(sink, 0); }, 120);
        } else {
            if (im != null) im.hideSoftInputFromWindow(sink.getWindowToken(), 0);
            kbOffState();
        }
    }

    /** Chạm vào hình: chỗ gõ trên máy có thể đã đổi → làm trống ô gõ; máy vẫn đang chờ gõ mà bàn phím đã bị ẩn → bật lại. */
    private void touchedScreen() {
        imeTapAt = SystemClock.uptimeMillis();
        if (!mirror.isEmpty() || sink.length() > 0) resetSink();
        // 23/12c · #8 (chủ shop: điều khiển VPS « hở tý là hiện bàn phím »): Windows gần như lúc nào cũng có 1 ô chữ giữ con trỏ → máy PC / VPS
        // KHÔNG bật lại bàn phím theo từng cú chạm (khách đã cụp thì thôi, muốn gõ tiếp bấm ⌨ hoặc chạm sang ô chữ khác).
        if (!pc && remoteIme && kbOpen && !imeUp) h.postDelayed(() -> { if (remoteIme && kbOpen && !imeUp && !kbDis && pref.getBoolean("phone_autokb", true)) kbShow(true); }, 350);
    }

    /** Ô gõ đổi chữ → so với phần đã gửi: gửi phím Xoá cho phần bị sửa + gõ phần mới (bộ gõ Telex / tự sửa chữ vẫn đúng). */
    private void sinkChanged(Editable e) {
        String now = e.toString(), old = mirror;
        int n = Math.min(old.length(), now.length()), p = 0;
        while (p < n && old.charAt(p) == now.charAt(p)) p++;
        if (p > 0 && p < Math.max(old.length(), now.length()) && Character.isHighSurrogate(now.charAt(p - 1))) p--;   // không cắt đôi emoji
        int dels = old.codePointCount(p, old.length());
        String add = now.substring(p);
        mirror = now;
        for (int i = 0; i < dels; i++) press(KeyEvent.KEYCODE_DEL);
        typeRemote(add);
        if (now.indexOf('\n') >= 0 || (now.length() > 64 && BaseInputConnection.getComposingSpanStart(e) < 0)) h.post(this::resetSink);
    }

    /** Gõ sang máy: chữ thường (ASCII) gõ bằng TEXT; chữ có dấu / emoji dán qua bộ nhớ copy để giữ dấu; xuống dòng = phím Enter. */
    private void typeRemote(String s) {
        if (s.isEmpty() || client == null) return;
        int i = 0;
        while (i < s.length()) {
            int nl = s.indexOf('\n', i);
            String part = nl < 0 ? s.substring(i) : s.substring(i, nl);
            if (!part.isEmpty()) {
                if (ascii(part)) client.text(part);
                else { rememberClip(part); client.clipSet(part, true); }
            }
            if (nl < 0) break;
            press(KeyEvent.KEYCODE_ENTER);
            i = nl + 1;
        }
    }

    private static boolean ascii(String s) {
        for (int i = 0; i < s.length(); i++) if (s.charAt(i) >= 0x80) return false;
        return true;
    }

    /** Phím từ bàn phím (ảo / thật) khi đang gõ vào ô vô hình. */
    private boolean sinkKey(int code, KeyEvent e) {
        boolean down = e.getAction() == KeyEvent.ACTION_DOWN;
        switch (code) {
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_NUMPAD_ENTER:
                if (down) { press(KeyEvent.KEYCODE_ENTER); h.post(this::resetSink); }
                return true;
            case KeyEvent.KEYCODE_DEL:
                if (sink.length() > 0) return false;               // ô còn chữ → ô tự xoá, phần so sánh gửi phím Xoá
                if (down) press(KeyEvent.KEYCODE_DEL);
                return true;
            case KeyEvent.KEYCODE_FORWARD_DEL:
            case KeyEvent.KEYCODE_TAB:
            case KeyEvent.KEYCODE_ESCAPE:
            case KeyEvent.KEYCODE_DPAD_UP:
            case KeyEvent.KEYCODE_DPAD_DOWN:
            case KeyEvent.KEYCODE_DPAD_LEFT:
            case KeyEvent.KEYCODE_DPAD_RIGHT:
            case KeyEvent.KEYCODE_MOVE_HOME:
            case KeyEvent.KEYCODE_MOVE_END:
            case KeyEvent.KEYCODE_PAGE_UP:
            case KeyEvent.KEYCODE_PAGE_DOWN:
                if (client != null) client.key(down ? StreamClient.KEY_DOWN : StreamClient.KEY_UP, code, e.getMetaState());
                if (down) h.post(this::resetSink);                 // con trỏ trên máy đã dời → làm trống ô gõ
                return true;
            default:
                return false;
        }
    }

    private void resetSink() {
        if (sink == null || (mirror.isEmpty() && sink.length() == 0)) return;
        sinkMute = true;
        sink.setText("");
        sinkMute = false;
        mirror = "";
        InputMethodManager im = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        if (im != null && sink.hasFocus()) im.restartInput(sink);
    }

    /** Ô gõ vô hình: xoá khi ô đã trống vẫn báo ra để gửi phím Xoá sang máy cloud. */
    static final class ImeSink extends EditText {
        interface Deleter { void delete(int n); }
        Deleter onEmptyDelete;

        ImeSink(Context c) { super(c); }

        @Override public InputConnection onCreateInputConnection(EditorInfo out) {
            InputConnection ic = super.onCreateInputConnection(out);
            if (out != null) out.imeOptions |= EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN;
            if (ic == null) return null;
            return new InputConnectionWrapper(ic, true) {
                @Override public boolean deleteSurroundingText(int before, int after) {
                    beyond(before);
                    return super.deleteSurroundingText(before, after);
                }

                @Override public boolean deleteSurroundingTextInCodePoints(int before, int after) {
                    beyond(before);
                    return super.deleteSurroundingTextInCodePoints(before, after);
                }
            };
        }

        private void beyond(int before) {
            int s = getSelectionStart(), e = getSelectionEnd();
            if (s != e) return;
            int n = before - Math.max(0, s);
            if (n > 0 && onEmptyDelete != null) onEmptyDelete.delete(n);
        }
    }

    // ---------------- Công cụ ----------------
    private void adjustClientVolume(int dir) {
        try {
            AudioManager am = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
            if (am != null) am.adjustStreamVolume(AudioManager.STREAM_MUSIC, dir, AudioManager.FLAG_SHOW_UI);
        } catch (Throwable ignored) {}
    }

    private void tools() {
        if (vtx) { toolDrawer(); return; }                // 12/12a · VTX2 (#109): ngăn kéo Công cụ — giao diện cũ giữ bảng lưới dưới đây
        Ui.Wrap g = new Ui.Wrap(this, 6);
        final Dialog[] d = new Dialog[1];
        int w = (getResources().getDisplayMetrics().widthPixels - Ui.dp(64)) / 4;
        for (Object[] it : toolItems()) {
            if (!toolShown((String) it[0])) continue;
            Runnable r = (Runnable) it[4];
            LinearLayout t = Ui.tool(this, (String) it[1], (String) it[2], v -> { if (d[0] != null) d[0].dismiss(); r.run(); });
            t.setLayoutParams(new FrameLayout.LayoutParams(w, -2));
            t.setMinimumWidth(w);
            g.addView(t, new android.view.ViewGroup.LayoutParams(w, -2));
        }
        d[0] = Ui.sheet(this, Ui.L("Công cụ", "Tools"), g);
        d[0].show();
    }

    /** 12/12a · VTX2 (#109): DANH MỤC công cụ có KHOÁ ổn định — bảng lưới cũ (tools) và ngăn kéo mới dùng chung, đúng thứ tự + nhãn cũ.
     *  Mỗi dòng: {khoá, biểu tượng, nhãn, nhóm ngăn kéo, việc, trạng thái công tắc (null = nút thường)} · ẩn / hiện: toolShown(khoá). */
    private Object[][] toolItems() {
        final int SC = ToolDrawer.G_SCREEN, AU = ToolDrawer.G_AUDIO, TX = ToolDrawer.G_TEXT, FI = ToolDrawer.G_FILES,
                WI = ToolDrawer.G_WIN, MA = ToolDrawer.G_MACH, NE = ToolDrawer.G_NET, AT = ToolDrawer.G_AUTO;
        final boolean kf = pref.getBoolean("show_kbfab", true);
        final boolean ka = pref.getBoolean("phone_autokb", true);
        return pc ? new Object[][]{           // 21/11: máy PC thật — phím Windows thay cho công cụ Android
                {"pcview", "🖐", Ui.L("Kiểu chạm · xoay", "Touch & rotate"), SC, (Runnable) this::pcView, null},
                {"swr", "⇅", Ui.L("Dải vuốt: " + (swrOn ? "BẬT" : "TẮT"), "Swipe bar: " + (swrOn ? "ON" : "OFF")), MA, (Runnable) this::toggleSwr, swrOn},
                {"win", "⊞", Ui.L("Nút Windows", "Windows key"), WI, (Runnable) () -> cmd("win"), null},
                {"alttab", "⇄", "Alt + Tab", WI, (Runnable) () -> cmd("alttab"), null},
                {"altf4", "✕", "Alt + F4", WI, (Runnable) () -> cmd("altf4"), null},
                {"taskmgr", "📊", "Task Manager", FI, (Runnable) () -> cmd("taskmgr"), null},
                {"macro", "⚡", Ui.L("Tự động click", "Auto click"), AT, (Runnable) () -> { if (macro != null) macro.openSheet(); }, null},
                {"explorer", "📁", "File Explorer", FI, (Runnable) () -> cmd("explorer"), null},
                {"desktop", "🖥", Ui.L("Màn hình nền", "Desktop"), WI, (Runnable) () -> cmd("desktop"), null},
                {"enter", "↵", "Enter", TX, (Runnable) () -> cmd("enter"), null},
                {"mute", "🔇", Ui.L("Tắt tiếng", "Mute"), AU, (Runnable) () -> cmd("mute"), null},
                {"vol_up", "🔊", Ui.L("Tăng âm", "Vol +"), AU, (Runnable) () -> adjustClientVolume(AudioManager.ADJUST_RAISE), null},
                {"vol_down", "🔉", Ui.L("Giảm âm", "Vol −"), AU, (Runnable) () -> adjustClientVolume(AudioManager.ADJUST_LOWER), null},
                {"kb", "⌨️", Ui.L("Bàn phím", "Keyboard"), TX, (Runnable) this::kbToggleManual, null},
                {"kbfab", "🔘", Ui.L("Nút ⌨️ nổi", "Floating ⌨️"), TX, (Runnable) this::toggleKbFab, kf},
                {"paste", "📋", Ui.L("Dán chữ vào máy", "Paste into PC"), TX, (Runnable) this::pasteFromPhone, null},
                {"copyin", "📄", Ui.L("Copy từ máy", "Copy out"), TX, (Runnable) this::copyFromPhone, null},
                {"clipsync", "🔁", Ui.L("Tự chuyển chữ đã copy: " + (clipSyncOn ? "BẬT" : "TẮT"), "Auto clipboard: " + (clipSyncOn ? "ON" : "OFF")), TX, (Runnable) this::toggleClipSync, clipSyncOn},
                {"typetx", "📝", Ui.L("Gõ chữ", "Type text"), TX, (Runnable) this::typeText, null},
                {"quality", "✨", Ui.L("Chất lượng · FPS", "Quality · FPS"), SC, (Runnable) this::pickQuality, null},
                {"vpn", "🌍", Ui.L("Thay đổi IP máy", "Change device IP"), NE, (Runnable) this::ipTool, null},   // 02/01 · #173–#177
                {"stats", "📊", Ui.L("Thông số", "Stats"), NE, (Runnable) this::toggleStats, showStats},
                {"disp", "📺", dispMenuLabel(), SC, (Runnable) this::pickDisplay, null},
                {"hide", "⛶", Ui.L("Ẩn thanh", "Hide bars"), SC, (Runnable) () -> { autoFull = false; setFull(true); }, null},
                {"multi", "🎮", Ui.L("Nhiều máy", "Multi"), MA, (Runnable) this::openMulti, null},
                {"reload", "↻", Ui.L("Tải lại hình", "Reload"), NE, (Runnable) this::connect, null},
        } : new Object[][]{
                {"macro", "⚡", Ui.L("Tự động click", "Auto click"), AT, (Runnable) () -> { if (macro != null) macro.openSheet(); }, null},
                {"vol_up", "🔊", Ui.L("Tăng âm", "Vol +"), AU, (Runnable) () -> adjustClientVolume(AudioManager.ADJUST_RAISE), null},
                {"vol_down", "🔉", Ui.L("Giảm âm", "Vol −"), AU, (Runnable) () -> adjustClientVolume(AudioManager.ADJUST_LOWER), null},
                {"power", "⏻", Ui.L("Tắt/mở màn", "Power"), MA, (Runnable) () -> cmd("power"), null},
                {"rotate", "🔄", Ui.L("Xoay màn", "Rotate"), SC, (Runnable) this::rotateMenu, null},
                {"swr", "⇅", Ui.L("Dải vuốt: " + (swrOn ? "BẬT" : "TẮT"), "Swipe bar: " + (swrOn ? "ON" : "OFF")), MA, (Runnable) this::toggleSwr, swrOn},
                {"keep", "🔋", Ui.L("Giữ kết nối 5p: " + (keepOn ? "BẬT" : "TẮT"), "Keep 5m: " + (keepOn ? "ON" : "OFF")), NE, (Runnable) this::toggleKeep, keepOn},
                {"swidth", "📐", Ui.L("Độ rộng nhỏ nhất", "Smallest width"), SC, (Runnable) this::smallestWidth, null},
                {"notif", "🔔", Ui.L("Thông báo", "Notifications"), MA, (Runnable) () -> cmd("notif"), null},
                {"shot", "📷", Ui.L("Chụp màn", "Screenshot"), SC, (Runnable) this::shot, null},
                {"kb", "⌨️", Ui.L("Bàn phím", "Keyboard"), TX, (Runnable) this::kbToggleManual, null},
                {"kbfab", "🔘", Ui.L("Nút ⌨️ nổi", "Floating ⌨️"), TX, (Runnable) this::toggleKbFab, kf},
                {"kbauto", "⌨️", Ui.L("Chạm ô chữ là hiện bàn phím", "Auto keyboard on text fields"), TX, (Runnable) this::toggleKbAuto, ka},
                {"paste", "📋", Ui.L("Dán chữ vào máy", "Paste into phone"), TX, (Runnable) this::pasteFromPhone, null},
                {"copyin", "📄", Ui.L("Copy từ máy", "Copy out"), TX, (Runnable) this::copyFromPhone, null},
                {"clipsync", "🔁", Ui.L("Tự chuyển chữ đã copy: " + (clipSyncOn ? "BẬT" : "TẮT"), "Auto clipboard: " + (clipSyncOn ? "ON" : "OFF")), TX, (Runnable) this::toggleClipSync, clipSyncOn},
                {"typetx", "📝", Ui.L("Gõ chữ", "Type text"), TX, (Runnable) this::typeText, null},
                {"web", "🌐", Ui.L("Mở web", "Open link"), FI, (Runnable) this::openUrl, null},
                {"apkfile", "📦", Ui.L("Cài APK", "Install APK"), FI, (Runnable) this::pickApk, null},
                {"apklink", "🔗", Ui.L("Cài từ link", "From link"), FI, (Runnable) this::fromLink, null},
                {"store", "🛍", Ui.L("Kho app", "App store"), FI, (Runnable) this::store, null},
                {"apps", "▦", Ui.L("Ứng dụng", "Apps"), FI, (Runnable) this::apps, null},
                {"clone", "🧬", "Clone tab", FI, (Runnable) this::cloneTab, null},
                {"winmini", "↙️", Ui.L("Thu nhỏ tab", "Minimize tab"), WI, (Runnable) () -> winTab("mini"), null},
                {"winsplit", "◫", Ui.L("Chia đôi màn hình", "Split screen"), WI, (Runnable) () -> winTab("split"), null},
                {"wintile", "🔲", Ui.L("Sắp xếp tab", "Arrange tabs"), WI, (Runnable) () -> winTab("tile"), null},
                {"winfull", "↗️", Ui.L("Phóng to tab", "Maximize tab"), WI, (Runnable) () -> winTab("full"), null},
                {"winrefit", "🖼️", Ui.L("Vừa khung", "Refit"), WI, (Runnable) () -> { if (!pc && id != null) WinTab.refit(this, api, id); }, null},   // 23/11b
                {"wingrow", "➕", Ui.L("Cửa sổ to", "Bigger"), WI, (Runnable) () -> winTab("grow"), null},                                             // 23/11c
                {"winshrink", "➖", Ui.L("Cửa sổ nhỏ", "Smaller"), WI, (Runnable) () -> winTab("shrink"), null},
                {"dpibig", "🔎", Ui.L("Hiển thị to", "Bigger"), SC, (Runnable) () -> homeUi(true), null},                                            // 03/12: cỡ hiển thị của CẢ máy (DPI) to / nhỏ hơn 1 nấc
                {"dpismall", "🔍", Ui.L("Hiển thị nhỏ", "Smaller"), SC, (Runnable) () -> homeUi(false), null},
                {"winwide", "🖥", Ui.L("Màn rộng", "Wide"), WI, (Runnable) () -> { if (!pc && id != null) WinTab.wide(this, api, id); }, null},
                {"gps", "📍", Ui.L("Vị trí GPS", "GPS"), NE, (Runnable) this::gps, null},
                {"device", "🎲", Ui.L("Đổi thông tin máy", "Change device info"), MA, (Runnable) this::deviceTool, null},
                {"root", "🔓", "Root", MA, (Runnable) this::root, null},
                {"rootall", "🔓", Ui.L("Root toàn máy", "Root all apps"), MA, (Runnable) this::rootAll, null},
                {"vpn", "🌍", Ui.L("Thay đổi IP máy", "Change device IP"), NE, (Runnable) this::ipTool, null},   // 02/01 · #173–#177
                {"proxy", "🌐", "Proxy", NE, (Runnable) this::proxy, null},
                {"quality", "✨", Ui.L("Chất lượng", "Quality"), SC, (Runnable) this::pickQuality, null},
                {"fps", "🎞", Ui.L("Tăng FPS (" + fpsCur() + ")", "Boost FPS (" + fpsCur() + ")"), SC, (Runnable) this::pickFps, null},   // 12/12l · #130
                {"stats", "📊", Ui.L("Thông số", "Stats"), NE, (Runnable) this::toggleStats, showStats},
                {"disp", "📺", dispMenuLabel(), SC, (Runnable) this::pickDisplay, null},
                {"hide", "⛶", Ui.L("Ẩn thanh", "Hide bars"), SC, (Runnable) () -> { autoFull = false; setFull(true); }, null},
                {"swphone", "📱", Ui.L("Đổi máy", "Switch"), MA, (Runnable) this::switchPhone, null},
                {"multi", "🎮", Ui.L("Nhiều máy", "Multi"), MA, (Runnable) this::openMulti, null},
                {"android", "🤖", Ui.L("Đổi Android / máy chủ", "Android / server"), MA, (Runnable) this::switchAndroid, null},
                {"chgsrv", "🔀", Ui.L("Đổi máy chủ", "Switch server"), MA, (Runnable) () -> switchAndroid(true), null},
                {"reload", "↻", Ui.L("Tải lại hình", "Reload"), NE, (Runnable) this::forceConnect, null},
                {"reboot", "⚡", Ui.L("Khởi động lại", "Reboot"), MA, (Runnable) this::reboot, null},
        };
    }

    /** Mục CHỈ ngăn kéo có (giao diện cũ để ở chỗ khác): Xoay nhanh (nút 🔄 thanh dưới cũ) · Âm thanh máy (🔊 dải trên) ·
     *  Menu tab cửa sổ (giữ lâu 🗗 dải trên cũ) · Gia hạn máy này · Thông tin máy · Về danh sách máy (‹ dải trên). */
    private Object[][] toolExtras() {
        final int SC = ToolDrawer.G_SCREEN, AU = ToolDrawer.G_AUDIO, WI = ToolDrawer.G_WIN, MA = ToolDrawer.G_MACH;
        Object[][] own = {
                {"renew", "⏳", Ui.L("Gia hạn máy này", "Renew this machine"), MA, (Runnable) this::vtxRenew, null},
                {"minfo", "ℹ️", Ui.L("Thông tin máy", "Machine info"), MA, (Runnable) this::vtxInfo, null},
                {"list", "↩️", Ui.L("Về danh sách máy", "Back to machine list"), MA, (Runnable) this::vtxList, null},
        };
        if (pc) return own;
        Object[][] ph = {
                {"qrot", "🔄", Ui.L("Xoay nhanh ngang / dọc", "Quick rotate"), SC, (Runnable) this::quickRotate, null},
                {"aud", audioOn ? "🔊" : "🔇", Ui.L("Âm thanh máy", "Phone audio"), AU, (Runnable) this::toggleAudio, audioOn},
                {"winmenu", "🗂️", Ui.L("Menu tab cửa sổ", "Window tab menu"), WI, (Runnable) this::winMenu, null},
        };
        Object[][] all = new Object[ph.length + own.length][];
        System.arraycopy(ph, 0, all, 0, ph.length);
        System.arraycopy(own, 0, all, ph.length, own.length);
        return all;
    }

    /** Ẩn / hiện theo KHOÁ ổn định (trước 12/12a so theo chữ nhãn đã dịch) — luật giữ nguyên như bảng cũ. */
    private boolean toolShown(String k) {
        if (Api.PLAY && ("clone".equals(k) || "root".equals(k) || "rootall".equals(k) || "proxy".equals(k))) return false;   // bản CH Play: ẩn Clone + Root + Proxy (đặt proxy trên web)
        if ("vpn".equals(k) && (Api.PLAY || IpTool.tatVoiKhach(id))) return false;   // 02/01 · #173–#177: ẩn trên CH Play hoặc khi tắt với khách
        if ("device".equals(k) && (real || pc || Api.PLAY)) return false;   // Đổi thông tin máy: chỉ ĐT đám mây ảo (ẩn máy thật / máy PC / bản CH Play)
        if ((!real || pc) && "rootall".equals(k)) return false;         // 05/12 · F: Root toàn máy chỉ có ở máy thật (Magisk)
        if (real && !pc && ("android".equals(k) || "chgsrv".equals(k))) return false;   // 14/12h · 📱 máy thật: chỉ ẩn Đổi Android / máy chủ (bật Dải vuốt + Tab cửa sổ nhỏ như Cloud Phone)
        if (real && !pc && ("kbfab".equals(k) || "kbauto".equals(k))) return false;      // 14/12l · #168 + 25/12 · #51: máy thật giữ bàn phím ảo trên máy, ẩn nút ⌨️ nổi & tự bật bàn phím
        if (pc && "winmenu".equals(k)) return false;          // menu tab cửa sổ: chỉ ẩn trên máy PC (cả Cloud Phone và máy thật đều dùng)
        if ("fps".equals(k) && !fpsCan()) return false;                // 12/12l · #130: Tăng FPS chỉ máy cloud của chính khách
        if (!Api.SHOP && "renew".equals(k)) return false;               // bản CH Play: gia hạn trên web
        return true;
    }

    /** Ngăn kéo = bảng cũ (cùng khoá, cùng luật ẩn / hiện) + mục riêng của ngăn kéo — đã lọc theo loại máy. */
    private List<ToolDrawer.Tool> toolList() {
        List<ToolDrawer.Tool> l = new ArrayList<>();
        for (Object[][] src : new Object[][][]{toolItems(), toolExtras()})
            for (Object[] it : src)
                if (toolShown((String) it[0]))
                    l.add(new ToolDrawer.Tool((String) it[0], (String) it[1], (String) it[2], (Integer) it[3], (Boolean) it[5], (Runnable) it[4]));
        return l;
    }

    private void toolDrawer() {
        if (drawer == null) drawer = new ToolDrawer(this, pref, new ToolDrawer.Host() {
            @Override public List<ToolDrawer.Tool> tools() { return toolList(); }
            @Override public String title() { return ControlActivity.this.title == null ? "" : ControlActivity.this.title.getText().toString(); }
            @Override public boolean pc() { return ControlActivity.this.pc; }
        });
        hideMini();
        drawer.open();
    }

    // ---------------- 12/12a · VTX2 (#109 · #111 · SPEC 2.7): dải trên + thanh dưới 6 nút ----------------
    /** Dải trên giao diện mới: [‹] [tên máy / ● ping · FPS · mức nét] [số dư · Nạp] [🔊] [⛶] — cấu hình máy chuyển vào
     *  ngăn kéo › Thông tin máy · dải hạn ĐỎ / VÀNG (vExp) nằm ngay dưới. */
    private void vtxTop(LinearLayout tt) {
        info.setVisibility(View.GONE);
        title.setEllipsize(TextUtils.TruncateAt.END);
        vLine = Ui.text(this, "", 11.5f, Ui.MUTED, false);
        vLine.setTypeface(Ui.font(Ui.W500));
        vLine.setSingleLine(true);
        vLine.setEllipsize(TextUtils.TruncateAt.END);
        vLine.setContentDescription(Ui.L("Độ trễ · khung hình · chất lượng — bấm để đổi", "Latency · FPS · quality — tap to change"));
        vLine.setOnClickListener(v -> pickQuality());
        tt.addView(vLine);
        vBalBox = Ui.row(this, 6);
        vBalBox.setGravity(Gravity.CENTER_VERTICAL);
        vBalBox.setPadding(Ui.dp(10), Ui.dp(3), Ui.dp(3), Ui.dp(3));
        vBalBox.setBackground(Ui.round(Ui.alpha(Ui.SKY, 22), 99, Ui.alpha(Ui.SKY, 90)));
        vBal = Ui.text(this, "", 12, Ui.MONEY, true);
        vBal.setSingleLine(true);
        TextView nap = Ui.text(this, Ui.L("Nạp", "Top up"), 11.5f, Color.WHITE, true);
        nap.setPadding(Ui.dp(9), Ui.dp(2), Ui.dp(9), Ui.dp(3));
        Ui.glossy(nap, 99);
        vBalBox.addView(vBal, Ui.wrap());
        vBalBox.addView(nap, Ui.wrap());
        vBalBox.setClickable(true);
        vBalBox.setContentDescription(Ui.L("Số dư — bấm để nạp tiền", "Balance — tap to top up"));
        vBalBox.setOnClickListener(v -> vtxTopup());
        Ui.press(vBalBox);
        vBalBox.setVisibility(View.GONE);
        topBar.addView(vBalBox, Ui.wrap());
        vExp = Ui.text(this, "", 12.5f, Color.WHITE, true);
        vExp.setSingleLine(true);
        vExp.setEllipsize(TextUtils.TruncateAt.END);
        vExp.setGravity(Gravity.CENTER_VERTICAL);
        vExp.setPadding(Ui.dp(14), Ui.dp(6), Ui.dp(14), Ui.dp(7));
        vExp.setOnClickListener(v -> vtxRenew());
        vExp.setVisibility(View.GONE);
    }

    /** Thanh dưới 6 nút: Quay lại · Màn chính · Đa nhiệm · Bàn phím · Dán chữ · Công cụ (nổi bật). Máy PC: 3 nút đầu như cũ
     *  (Esc · ⊞ Windows · ▢ Win+Tab). Xoay nhanh (nút 🔄 cũ) → ngăn kéo › Màn hình + GIỮ LÂU nút Công cụ (máy PC: kiểu chạm · xoay). */
    private void vtxNav() {
        navBar.setPadding(Ui.dp(4), Ui.dp(3), Ui.dp(4), Ui.dp(3));
        Object[][] b = {
                {pc ? "Esc" : "◁", pc ? "Esc" : Ui.L("Quay lại", "Back"), (Runnable) () -> cmd("back")},
                {pc ? "⊞" : "○", pc ? "Windows" : Ui.L("Màn chính", "Home"), (Runnable) () -> cmd(pc ? "win" : "home")},
                {"▢", pc ? "Win+Tab" : Ui.L("Đa nhiệm", "Recents"), (Runnable) () -> cmd("recents")},
                {"⌨️", Ui.L("Bàn phím", "Keyboard"), (Runnable) this::kbToggleManual},
                {"📋", Ui.L("Dán chữ", "Paste"), (Runnable) this::pasteFromPhone},
                {"🛠️", Ui.L("Công cụ", "Tools"), (Runnable) this::tools},
        };
        for (int i = 0; i < b.length; i++) {
            final Runnable r = (Runnable) b[i][2];
            final boolean hot = i == b.length - 1;
            LinearLayout k = Ui.col(this, 0);
            k.setGravity(Gravity.CENTER);
            TextView ic = Ui.text(this, (String) b[i][0], pc && i == 0 ? 13 : 17, hot ? Color.WHITE : Ui.FG, pc && i == 0);
            ic.setGravity(Gravity.CENTER);
            ic.setSingleLine(true);
            TextView lb = Ui.text(this, (String) b[i][1], 10, hot ? Color.WHITE : Ui.MUTED, false);
            lb.setTypeface(Ui.font(Ui.W600));
            lb.setGravity(Gravity.CENTER);
            lb.setSingleLine(true);
            lb.setEllipsize(TextUtils.TruncateAt.END);
            k.addView(ic, Ui.fill());
            k.addView(lb, Ui.fill());
            k.setClickable(true);
            k.setFocusable(true);
            k.setContentDescription((String) b[i][1]);
            if (hot) {
                k.setBackground(new android.graphics.drawable.RippleDrawable(android.content.res.ColorStateList.valueOf(Color.argb(70, 255, 255, 255)), Ui.gloss(14), null));
                k.setContentDescription(Ui.L("Công cụ (giữ lâu: xoay nhanh)", "Tools (long-press: quick rotate)"));
                k.setOnLongClickListener(v -> { if (pc) pcView(); else quickRotate(); return true; });
            } else Ui.ripple(k, Color.TRANSPARENT, 12, 0);
            k.setOnClickListener(v -> r.run());
            Ui.press(k);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, Ui.dp(46), 1);
            lp.setMargins(Ui.dp(2), 0, Ui.dp(2), 0);
            navBar.addView(k, lp);
        }
    }

    /** Dải trên (mỗi giây qua netTick + khi ping đổi): ● ping · FPS · mức nét · số dư (CHỈ đọc Api.lastProfile đã có, không gọi API thêm)
     *  · hạn máy đang dùng ≤ 24 giờ ĐỎ / ≤ 48 giờ VÀNG "Hết hạn sau HH:MM:SS · Gia hạn" (#111). Ẩn thanh (toàn màn) → ẩn dải hạn. */
    private void vtxTick() {
        if (!vtx || vLine == null) return;
        int f = pc ? pcf : phone.optInt("fps", real ? 0 : 30);
        String ql = "";
        for (String[] q : (pc ? PC_QUAL : QUAL)) if (q[0].equals(quality)) ql = Ui.L(q[1], q[2]);
        String t = (ping >= 0 ? ping + " ms" : "– ms") + (f > 0 ? " · " + f + " FPS" : "") + (ql.isEmpty() ? "" : " · " + ql);
        int col = ping < 0 ? Ui.MUTED : ping < 80 ? Ui.OK : ping < 160 ? Ui.WAIT : Ui.BAD;
        String sig = t + "|" + col;
        if (!sig.equals(vSig)) {
            vSig = sig;
            android.text.SpannableStringBuilder sb = new android.text.SpannableStringBuilder("● ");
            sb.setSpan(new android.text.style.ForegroundColorSpan(col), 0, 1, android.text.Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
            sb.append(Ui.tnum(t));
            vLine.setText(sb);
        }
        if (vBalBox != null) {
            JSONObject pf = Api.lastProfile;
            boolean has = Api.SHOP && pf != null && pf.has("balance") && !pf.isNull("balance");
            if (has) {
                String bs = Ui.vnd(pf.optDouble("balance", 0));
                if (!bs.contentEquals(vBal.getText())) vBal.setText(Ui.tnum(bs));
            }
            int vis = has ? View.VISIBLE : View.GONE;
            if (vBalBox.getVisibility() != vis) vBalBox.setVisibility(vis);
        }
        if (vExp != null) {
            Home.Mach m = Home.ctl(phone, pc, id);
            int lv = m != null && m.warn() ? m.lvl() : 0;
            if (lv > 0) {
                long now = System.currentTimeMillis(), rem = m.exp - now;
                String s = (rem > 0 ? (lv == 2 ? "⚠ " : "⏳ ") + Ui.L("Hết hạn sau ", "Expires in ") + Home.hms(rem)
                        : "⛔ " + Ui.L("Đã hết hạn — còn ", "Expired — ") + Home.hms(m.hold - now) + Ui.L(" để gia hạn", " left to renew"))
                        + "  ·  " + Ui.L("Gia hạn ›", "Renew ›");
                int c = lv == 2 ? Ui.BAD : Ui.WAIT;
                String es = s + "|" + lv;
                if (!es.equals(vExpSig)) {
                    if (!vExpSig.endsWith("|" + lv)) {
                        GradientDrawable g = new GradientDrawable();
                        g.setColor(vMix(Ui.BG, c, Ui.LIGHT ? 0.14f : 0.22f));
                        g.setStroke(Math.max(1, Ui.dp(1)), Ui.alpha(c, 170));
                        vExp.setBackground(g);
                        vExp.setTextColor(c);
                    }
                    vExpSig = es;
                    vExp.setText(Ui.tnum(s));
                }
            } else vExpSig = "";
            int vis = lv > 0 && !full ? View.VISIBLE : View.GONE;
            if (vExp.getVisibility() != vis) vExp.setVisibility(vis);
        }
    }

    private static int vMix(int a, int b, float k) {
        return Color.rgb(Math.round(Color.red(a) * (1 - k) + Color.red(b) * k), Math.round(Color.green(a) * (1 - k) + Color.green(b) * k),
                Math.round(Color.blue(a) * (1 - k) + Color.blue(b) * k));
    }

    /** ⏳ Gia hạn máy đang dùng: mở app ở Trang chủ + đúng hộp gia hạn của máy ("renew" — như nút trên thông báo nhắc hạn).
     *  Màn điều khiển đóng lại, phiên vẫn được giữ 5 phút (StreamPool) nên mở lại máy vẫn nhanh. */
    private void vtxRenew() {
        if (!Api.SHOP || id == null) return;
        try { startActivity(new Intent(this, MainActivity.class).putExtra("tab", MainActivity.T_HOME).putExtra("renew", pc ? "pc:" + id : id)); }
        catch (Exception ignored) { }
    }

    /** Nạp tiền (nút Nạp ở dải trên): mở hộp nạp của app như cũ. */
    private void vtxTopup() {
        if (!Api.SHOP) return;
        try { startActivity(new Intent(this, MainActivity.class).putExtra("topup", true)); } catch (Exception ignored) { }
    }

    /** ↩️ Về danh sách máy (như nút ‹): mở từ link / thông báo (không có danh sách phía sau) → mở danh sách trước. */
    private void vtxList() {
        if (isTaskRoot()) { try { startActivity(new Intent(this, MainActivity.class)); } catch (Exception ignored) { } }
        finish();
    }

    /** ℹ️ Thông tin máy (SPEC 2.7): tên · loại · hệ điều hành · cấu hình · hạn dùng · ping / FPS · sao chép mã máy. */
    private void vtxInfo() {
        Home.Mach m = Home.ctl(phone, pc, id);
        LinearLayout c = Ui.col(this, 10);
        String kind = m != null ? Home.name(m.prod) : pc ? Ui.L("Máy PC", "PC") : Home.name(real ? 3 : 0);
        String os;
        if (pc) {
            String on = m != null && m.o != null ? m.o.optString("os_name", "") : "";
            os = on.isEmpty() || "null".equals(on) ? "Windows" : on;
        } else {
            String av = phone.optString("android", "").trim();
            os = av.isEmpty() || "null".equals(av) ? "Android" : "Android " + av;
        }
        int f = pc ? pcf : phone.optInt("fps", real ? 0 : 30);
        String[][] rows = {
                {Ui.L("Tên máy", "Name"), title.getText().toString()},
                {Ui.L("Loại", "Type"), kind},
                {Ui.L("Hệ điều hành", "OS"), os},
                {Ui.L("Cấu hình", "Specs"), info.getText().toString()},
                {Ui.L("Hạn dùng", "Expires"), m != null && m.exp > 0 ? MainActivity.fdate(m.exp) + " · " + Home.leftText(m) : ""},
                {Ui.L("Mạng", "Network"), (ping >= 0 ? ping + " ms" : "– ms") + (f > 0 ? " · " + f + " FPS" : "")},
        };
        for (String[] r : rows) {
            if (r[1] == null || r[1].trim().isEmpty()) continue;
            LinearLayout l = Ui.row(this, 10);
            l.addView(Ui.text(this, r[0], 13, Ui.MUTED, false), new LinearLayout.LayoutParams(Ui.dp(104), -2));
            TextView v = Ui.text(this, "", 14, Ui.FG, false);
            v.setTypeface(Ui.font(Ui.W500));
            v.setText(Ui.tnum(r[1]));
            l.addView(v, Ui.weight(1));
            c.addView(l, Ui.fill());
        }
        final String code = m != null && m.code != null && !m.code.isEmpty() ? m.code : id;
        if (code != null && !code.isEmpty()) {
            Button cp = Ui.button(this, "📋 " + Ui.L("Sao chép mã máy", "Copy machine code"), Ui.GHOST);
            cp.setOnClickListener(v -> {
                try {
                    ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("code", code));
                    Ui.toast(this, Ui.L("Đã sao chép mã máy.", "Machine code copied."));
                } catch (Exception ignored) { }
            });
            c.addView(cp, Ui.fill());
        }
        Ui.sheet(this, "ℹ️ " + Ui.L("Thông tin máy", "Machine info"), c).show();
    }

    // ---------------- 🗗 Tab cửa sổ nhỏ (23/11): app trong máy thành cửa sổ nhỏ / sắp xếp / phóng to — xem WinTab ----------------
    private void winTab(String what) { if (!pc && id != null) WinTab.run(this, api, id, what); }
    private void homeUi(boolean bigger) { if (!pc && id != null) WinTab.home(this, api, id, bigger); }

    /** 📱 Máy thật bấm vào công cụ chỉ giả lập mới có (Đổi Android / máy chủ…). */
    private void realNo() {
        Ui.toast(this, Ui.L("📱 Máy thật không dùng được mục này.",
                "📱 This feature is not available on real phones."));
    }

    private void winMenu() { if (!pc && id != null) WinTab.menu(this, api, id); }

    private void toggleStats() {
        showStats = !showStats;
        pref.edit().putBoolean("stats", showStats).apply();
        stats.setText("…");
        stats.setVisibility(showStats ? View.VISIBLE : View.GONE);
    }

    private void cpPost(String path, JSONObject body, String okMsg) {
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "POST", pid + "/" + path, body), r -> { if (okMsg != null) Ui.toast(this, okMsg); }, m -> Ui.toast(this, m));
    }

    private void shot() {
        Ui.toast(this, Ui.L("Đang chụp…", "Capturing…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpBytesAt(base, pid + "/shot?fresh=1"), png -> {          // fresh=1: luôn ảnh mới (máy chủ cũ bỏ qua)
            if (Build.VERSION.SDK_INT < 29) { Ui.toast(this, Ui.L("Cần Android 10 trở lên để lưu ảnh.", "Android 10+ required to save.")); return; }
            try {
                ContentValues cv = new ContentValues();
                cv.put(MediaStore.MediaColumns.DISPLAY_NAME, "cloudphone_" + System.currentTimeMillis() + ".png");
                cv.put(MediaStore.MediaColumns.MIME_TYPE, "image/png");
                cv.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_PICTURES + "/CloudBlue");
                Uri u = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, cv);
                if (u == null) throw new Exception();
                try (OutputStream o = getContentResolver().openOutputStream(u)) { if (o != null) o.write(png); }
                Ui.toast(this, Ui.L("Đã lưu ảnh vào Thư viện › Pictures/CloudBlue", "Saved to Pictures/CloudBlue"));
            } catch (Exception e) { Ui.toast(this, Ui.L("Không lưu được ảnh.", "Could not save.")); }
        }, m -> Ui.toast(this, m));
    }

    private void askText(String title, String hint, String okLabel, int type, Api.Cb<String> on) {
        LinearLayout c = Ui.col(this, 12);
        EditText e = Ui.input(this, hint, type);
        c.addView(e, Ui.fill());
        Button ok = Ui.button(this, okLabel, Ui.PRIMARY);
        c.addView(ok, Ui.fill());
        Dialog d = Ui.sheet(this, title, c);
        ok.setOnClickListener(v -> { String s = e.getText().toString(); if (s.trim().isEmpty()) return; d.dismiss(); on.ok(s); });
        d.show();
        e.requestFocus();
    }

    private void typeText() {
        askText(Ui.L("Gõ chữ vào máy", "Type into phone"), Ui.L("Nội dung (bấm vào ô nhập trên máy trước)", "Text (tap an input on the phone first)"),
                Ui.L("Gửi vào máy", "Send"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE,
                this::pasteText);
    }

    /** Dán chữ vào máy ảo (giữ được chữ có dấu): đặt bộ nhớ copy của máy + dán luôn (CLIP_SET paste = 1). */
    private void pasteText(String text) {
        if (!live()) return;
        clipPushed = text;
        rememberClip(text);
        client.clipSet(text, true);
        String pv = text.length() > 40 ? text.substring(0, 40) + "…" : text;
        Ui.toast(this, Ui.L("📋 Đã dán: “" + pv + "”", "📋 Pasted: “" + pv + "”"));
    }

    /** "Dán chữ vào máy": lấy chữ trong bộ nhớ copy của điện thoại dán sang máy cloud. */
    private void pasteFromPhone() {
        ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
        String text = "";
        try {
            if (cm != null && cm.hasPrimaryClip() && cm.getPrimaryClip() != null && cm.getPrimaryClip().getItemCount() > 0) {
                CharSequence c = cm.getPrimaryClip().getItemAt(0).coerceToText(this);
                if (c != null) text = c.toString();
            }
        } catch (Exception ignored) { }
        if (text.isEmpty()) { Ui.toast(this, Ui.L("Bộ nhớ copy của điện thoại đang trống — gõ chữ ở đây.", "Your clipboard is empty — type it here.")); typeText(); return; }
        pasteText(text);
    }

    /** 14/12j · #159: Lấy nội dung đã copy bên trong máy ra điện thoại khách (gửi lệnh getclip + mở hộp xem & chép). */
    private void copyFromPhone() {
        if (!live()) return;
        clipWantAt = SystemClock.uptimeMillis();
        client.cmd("getclip");
        LinearLayout c = Ui.col(this, 10);
        TextView hint = Ui.text(this, lastPhoneClip.isEmpty()
                ? Ui.L("⏳ Đang lấy nội dung từ bộ nhớ tạm của máy…\nTrong máy: bấm Sao chép (Copy) chữ bất kỳ rồi bấm « Lấy lại từ máy ».",
                       "⏳ Fetching clipboard from the phone…\nTap Copy inside the phone, then tap Refresh.")
                : Ui.L("Nội dung vừa sao chép từ máy (đã chép sẵn vào điện thoại bạn — có thể chỉnh hoặc bấm Chép lại):",
                       "Text copied from the phone (already in your clipboard — edit or tap Copy again):"), 13, Ui.MUTED, false);
        c.addView(hint, Ui.fill());
        EditText box = Ui.input(this, Ui.L("Chữ copy từ máy sẽ hiện ở đây…", "Copied text will appear here…"),
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        box.setMinLines(4);
        box.setMaxLines(8);
        box.setGravity(Gravity.TOP | Gravity.START);
        if (!lastPhoneClip.isEmpty()) box.setText(lastPhoneClip);
        c.addView(box, Ui.fill());
        LinearLayout btns = Ui.row(this, 8);
        Button refresh = Ui.button(this, Ui.L("🔄 Lấy lại", "🔄 Refresh"), Ui.CARD2);
        Button copyBtn = Ui.button(this, Ui.L("📋 Chép ra máy", "📋 Copy"), Ui.PRIMARY);
        btns.addView(refresh, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        btns.addView(copyBtn, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1.3f));
        c.addView(btns, Ui.fill());
        Dialog d = Ui.sheet(this, Ui.L("📋 Copy nội dung từ máy ra ngoài", "📋 Copy text from phone"), c);
        clipOutBox = box;
        clipOutHint = hint;
        d.setOnDismissListener(di -> {
            if (clipOutBox == box) { clipOutBox = null; clipOutHint = null; }
        });
        refresh.setOnClickListener(v -> {
            if (!live()) return;
            clipWantAt = SystemClock.uptimeMillis();
            client.cmd("getclip");
            hint.setText(Ui.L("⏳ Đang lấy lại nội dung mới từ máy…", "⏳ Refreshing from phone…"));
        });
        copyBtn.setOnClickListener(v -> {
            String s = box.getText().toString();
            if (s.isEmpty()) {
                Ui.toast(this, Ui.L("Chưa có chữ — hãy bấm Copy chữ bên trong máy trước.", "No text yet — copy text inside the phone first."));
                return;
            }
            try {
                ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("Cloud Phone", s));
                Ui.toast(this, Ui.L("📋 Đã sao chép ra điện thoại của bạn.", "📋 Copied to your phone."));
                d.dismiss();
            } catch (Exception e) {
                Ui.toast(this, Ui.L("Không chép được — hãy bôi đen chữ ở ô trên rồi chọn Sao chép.", "Couldn't copy — select the text above and tap Copy."));
            }
        });
        d.show();
    }

    private void openUrl() {
        askText(Ui.L("Mở link trên máy", "Open link on phone"), "https://…", Ui.L("Mở", "Open"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI,
                s -> { try { cpPost("url", new JSONObject().put("url", s.trim()), Ui.L("Đã mở trên máy.", "Opened.")); } catch (Exception ignored) { } });
    }

    private void fromLink() {
        askText(Ui.L("Cài APK từ link", "Install APK from link"), Ui.L("Link tải trực tiếp file .apk", "Direct .apk link"), Ui.L("Tải & cài", "Install"),
                InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI, s -> {
                    Dialog[] pd = progress(Ui.L("Máy chủ đang tải file…", "Downloading on server…"));
                    final String base = api, pid = id;
                    Api.bg(() -> {
                        JSONObject j = Api.cpAt(base, "POST", pid + "/fromurl", new JSONObject().put("url", s.trim()));
                        return waitJob(base, j.optString("job"), pd);
                    }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
                });
    }

    private void reboot() { rebootAsk(); }      // 05/12: chạy được cả máy thật (cpapi trả 429 khi < 5 phút → hiện lỗi qua Reboots)

    private final Runnable afterReboot = () -> {
        rebootUntil = 0;
        if (resumed && loaded) forceConnect();
    };

    private void pickQuality() {
        if (pc) { pickQualityPc(); return; }
        LinearLayout c = Ui.col(this, 10);
        final Dialog[] d = new Dialog[1];
        String[] desc = {Ui.L("Tự đo mạng, chọn độ nét + khung hình hợp lý — khuyên dùng", "Measures your network, picks sharpness + FPS — recommended"),
                Ui.L("Nhẹ nhất, 30 FPS — mạng 4G/wifi yếu", "Lightest, 30 FPS — weak 4G/wifi"),
                Ui.L("Mượt, nét vừa", "Smooth, medium sharpness"),                // 12/12l · #130: bỏ "60 FPS" — FPS thật theo FPS của máy (hàng dưới)
                Ui.L("Nét nhất — cần mạng khoẻ", "Sharpest — needs a fast network"),
                Ui.L("Nét 2K cho màn điện thoại 2K (máy 1440×2560) — cần mạng khoẻ, ít khung hơn", "2K for 2K screens (phone 1440×2560) — needs a fast network, fewer FPS")};
        for (int i = 0; i < QUAL.length; i++) {
            final String k = QUAL[i][0];
            Button b = Ui.button(this, Ui.L(QUAL[i][1], QUAL[i][2]) + " — " + desc[i], k.equals(quality) ? Ui.PRIMARY : Ui.GHOST);
            b.setOnClickListener(v -> {
                d[0].dismiss();
                quality = k;
                pref.edit().putString("q", k).apply();
                updQ();
                if (client != null) client.quality(k);
                if ("2k".equals(k)) offer2k();                                   // 12/12i · #124: máy dưới 2K → hỏi nâng lên 2K
            });
            c.addView(b, Ui.fill());
        }
        if (resCan()) {                                                          // 17/12d · #206: luôn hiện mục Độ phân giải máy (4 mức, luôn về lại được)
            final String cur = curRes();
            c.addView(Ui.muted(this, Ui.L("Độ phân giải máy: ", "Phone resolution: ") + (cur.isEmpty() ? "?" : resX(cur))), Ui.fill());
            for (int r = 0; r < RES_OPTS.length; r += 2) {
                LinearLayout rr = Ui.row(this, 6);
                for (int j = r; j < Math.min(r + 2, RES_OPTS.length); j++) {
                    final String to = resForOpt(cur, RES_OPTS[j][0], RES_OPTS[j][1]);
                    final String lbl = Ui.L(RES_OPT_LABELS[j][0], RES_OPT_LABELS[j][1]);
                    final boolean active = resSame(cur, to);
                    Button b = Ui.button(this, lbl, active ? Ui.PRIMARY : Ui.GHOST);
                    b.setOnClickListener(v -> { d[0].dismiss(); if (!active) askResPick(to, lbl); });
                    rr.addView(b, Ui.weight(1));
                }
                c.addView(rr, Ui.fill());
            }
        }
        if (fpsCan()) {                                                          // 12/12l · #130: FPS CỦA MÁY — 30 thường · 60 tối đa
            final int cur = fpsCur();
            c.addView(Ui.muted(this, Ui.L("Khung hình / giây của máy: " + cur + " FPS", "Phone frame rate: " + cur + " FPS")
                    + (cur < 60 ? Ui.L(" — mọi mức chất lượng tối đa " + cur + " khung/giây. Chọn 60 FPS để mượt gấp đôi.",
                                       " — every quality tops out at " + cur + " FPS. Pick 60 FPS for twice the smoothness.") : "")), Ui.fill());
            LinearLayout fr = Ui.row(this, 6);
            for (final int f : fpsOpts(cur)) {
                Button b = Ui.button(this, f + " FPS", f == cur ? Ui.PRIMARY : Ui.GHOST);
                b.setOnClickListener(v -> { d[0].dismiss(); if (f != cur) askFps(cur, f); });
                fr.addView(b, Ui.weight(1));
            }
            c.addView(fr, Ui.fill());
        }
        d[0] = Ui.sheet(this, Ui.L("Chất lượng hình", "Video quality"), c);
        d[0].show();
    }

    // ---------------- 12/12i · #124 + 17/12d · #206: Độ phân giải máy (4 mức, luôn về lại được) ----------------
    private static final int[][] RES_OPTS = {
            {540, 960},
            {720, 1280},
            {1080, 1920},
            {1440, 2560},
    };
    private static final String[][] RES_OPT_LABELS = {
            {"540×960 · Nhẹ", "540×960 · Light"},
            {"720×1280 · Chuẩn", "720×1280 · Standard"},
            {"1080×1920 · Full HD", "1080×1920 · Full HD"},
            {"1440×2560 · 2K", "1440×2560 · 2K"},
    };

    /** Máy cloud đổi được độ phân giải: không phải máy PC / máy thật / Android 9. */
    private boolean resCan() { return !pc && !real && id != null && !"9".equals(phone.optString("android")); }

    private String curRes() { return phone.optString("res", "").replace(" ", "").toLowerCase(Locale.ROOT); }

    private static String resX(String r) { return r == null ? "" : r.replace("x", "×"); }

    /** Giữ đúng chiều dọc / ngang hiện tại của máy khi chọn 1 trong 4 mức chuẩn. */
    static String resForOpt(String cur, int w, int hh) {
        java.util.regex.Matcher m = RES_RX.matcher(cur == null ? "" : cur);
        if (m.matches()) {
            int cw = Integer.parseInt(m.group(1)), ch = Integer.parseInt(m.group(2));
            if (cw > ch) return hh + "x" + w;
        }
        return w + "x" + hh;
    }

    static boolean resSame(String a, String b) {
        java.util.regex.Matcher ma = RES_RX.matcher(a == null ? "" : a);
        java.util.regex.Matcher mb = RES_RX.matcher(b == null ? "" : b);
        if (!ma.matches() || !mb.matches()) return false;
        int aw = Integer.parseInt(ma.group(1)), ah = Integer.parseInt(ma.group(2));
        int bw = Integer.parseInt(mb.group(1)), bh = Integer.parseInt(mb.group(2));
        return Math.min(aw, ah) == Math.min(bw, bh) && Math.max(aw, ah) == Math.max(bw, bh);
    }

    /** Màn hình thiết bị hiện tại có cạnh ngắn >= 1440px (màn 2K thật) không — dưới 1440 thì không ép chất lượng 2K. */
    private boolean screenIs2k() {
        android.util.DisplayMetrics dm = getResources().getDisplayMetrics();
        return Math.min(dm.widthPixels, dm.heightPixels) >= 1440;
    }

    /** Cỡ 2K cùng tỉ lệ: cạnh ngắn 1440, cạnh dài ≤ 2560 (trần bộ nén mềm của máy cloud) · đã đủ / sai dạng → null (như res2k của web). */
    static int[] res2k(String res) {
        java.util.regex.Matcher m = RES_RX.matcher(res == null ? "" : res);
        if (!m.matches()) return null;
        int w = Integer.parseInt(m.group(1)), hh = Integer.parseInt(m.group(2));
        double k = Math.min(1440.0 / Math.min(w, hh), 2560.0 / Math.max(w, hh));
        if (!(k > 1.05)) return null;
        return new int[]{(int) Math.round(w * k / 8) * 8, (int) Math.round(hh * k / 8) * 8};
    }

    /** Vừa chọn Nét 2K: máy dưới 2K → hỏi nâng · đã 2K → nói rõ khung hình (máy ảo nén bằng CPU). */
    private void offer2k() {
        if (!resCan()) return;
        String cur = curRes();
        int[] up = res2k(cur);
        if (up != null) { askRes2k(cur, up); return; }
        if (!cur.isEmpty()) Ui.toast(this, Ui.L("Nét 2K — máy ảo nén hình bằng CPU nên ít khung hơn (khoảng 15–30 khung/giây); game nhanh nên chọn Siêu nét.",
                "2K — cloud phones encode on the CPU, so fewer frames (about 15–30 FPS); for fast games pick Ultra HD."));
    }

    private void askResPick(String to, String lbl) {
        if (isFinishing() || isDestroyed() || to == null || to.isEmpty()) return;
        new android.app.AlertDialog.Builder(this)
                .setTitle(Ui.L("Đổi độ phân giải sang " + resX(to) + "?", "Change resolution to " + resX(to) + "?"))
                .setMessage(Ui.L("Không mất dữ liệu, app đang mở có thể tự mở lại. Bạn luôn có thể đổi lại bất kỳ mức nào trong mục Chất lượng hình.",
                        "No data lost; open apps may reload. You can switch to any level anytime in Video quality."))
                .setPositiveButton(Ui.L("Đổi ngay", "Change"), (dd, w) -> setRes(to, false))
                .setNegativeButton(Ui.L("Huỷ", "Cancel"), null)
                .show();
    }

    private void askRes2k(String cur, int[] up) {
        if (isFinishing() || isDestroyed() || up == null) return;
        final String to = up[0] + "x" + up[1];
        new android.app.AlertDialog.Builder(this)
                .setTitle(Ui.L("Nâng máy lên 2K?", "Upgrade the phone to 2K?"))
                .setMessage(Ui.L("Máy đang " + resX(cur) + " nên chọn Nét 2K chưa nét thêm được. Nâng lên " + resX(to) + " (2K):\n\n"
                                + "• Nét nhất — hợp màn điện thoại 2K.\n• Miễn phí · giữ nguyên dữ liệu · thường không phải khởi động lại máy.\n"
                                + "• Máy ảo nén hình bằng CPU: ở 2K khoảng 15–30 khung/giây — hợp xem chữ, app, game nhẹ. Game nhanh nên dùng Siêu nét.\n"
                                + "• App / game đang mở có thể tự tải lại 1 lần · máy chạy nặng hơn.\n• Muốn đổi lại: Chất lượng → Độ phân giải máy.",
                        "The phone runs at " + resX(cur) + ", so 2K can't add detail yet. Upgrade to " + resX(to) + " (2K):\n\n"
                                + "• Sharpest — made for 2K phone screens.\n• Free · data kept · usually no restart.\n"
                                + "• Cloud phones encode video on the CPU: at 2K about 15–30 FPS — great for text, apps, light games. For fast games use Ultra HD.\n"
                                + "• Open apps / games may reload once · heavier.\n• To change back: Quality → Phone resolution."))
                .setPositiveButton(Ui.L("Nâng lên 2K", "Upgrade"), (dd, w) -> setRes(to, false))
                .setNegativeButton(Ui.L("Để sau", "Later"), null)
                .show();
    }

    private void askResBack(String old) {
        if (isFinishing() || isDestroyed()) return;
        new android.app.AlertDialog.Builder(this)
                .setTitle(Ui.L("Trả máy về " + resX(old) + "?", "Set the phone back to " + resX(old) + "?"))
                .setMessage(Ui.L("Hình sẽ kém nét hơn; app / game đang mở có thể tự tải lại 1 lần.", "The picture gets softer; open apps / games may reload once."))
                .setPositiveButton(Ui.L("Trả về", "Set back"), (dd, w) -> setRes(old, true))
                .setNegativeButton(Ui.L("Huỷ", "Cancel"), null)
                .show();
    }

    /** Đổi độ phân giải máy qua cpapi /display (đổi ngay, không khởi động lại; đổi nóng lỗi thì máy chủ tự khởi động lại máy) rồi nối lại với HELLO rs=1. */
    private void setRes(String to, boolean back) {
        if (id == null || resBusy) return;
        resBusy = true;
        final String base = api, pid = id, cur = curRes();
        Ui.toast(this, Ui.L("Đang đổi độ phân giải máy…", "Changing the phone resolution…"));
        Api.bgLong(() -> {
            JSONObject j = Api.cpAt(base, "POST", pid + "/display", new JSONObject().put("res", to));
            String job = j.optString("job", "");
            if (job.isEmpty()) return "";
            int miss = 0;
            for (int i = 0; i < 200; i++) {                                    // tối đa ~5 phút (đổi nóng lỗi → máy chủ khởi động lại máy 1–3 phút)
                Thread.sleep(1500);
                JSONObject q;
                try { q = Api.cpAt(base, "GET", "job?id=" + job, null); miss = 0; }
                catch (Exception e) { if (++miss >= 8) throw e; continue; }
                String st = q.optString("state"), msg = q.optString("msg");
                if ("done".equals(st)) return msg;
                if ("error".equals(st)) throw new Exception(msg.isEmpty() ? Ui.L("Chưa đổi được độ phân giải.", "Couldn't change the resolution.") : msg);
            }
            return "";
        }, msg -> {
            resBusy = false;
            if (!pid.equals(id) || isFinishing()) return;
            try { phone.put("res", to); } catch (Exception ignored) { }
            // 17/12d · #206: không lưu cỡ gốc cũ, KHÔNG tự ép chất lượng 2K khi màn thiết bị < 1440px
            if (!back && res2k(to) == null && screenIs2k() && !"2k".equals(quality)) {
                quality = "2k"; pref.edit().putString("q", "2k").apply(); updQ();
            }
            applyPhoneMeta(phone);
            Ui.toast(this, msg == null || msg.isEmpty() ? Ui.L("Đã đổi sang ", "Changed to ") + resX(to) : Ui.srvJob(msg));
            resRs = true;
            forceConnect();                                                    // nối lại: máy chủ đọc lại cỡ màn hình mới (HELLO rs=1)
        }, m -> { resBusy = false; Ui.toast(this, m); });
    }

    // ---------------- 12/12l · #130: TĂNG FPS CỦA MÁY (30 thường · 60 tối đa) — như web-3.58 ----------------
    // Chủ shop 23:35: "thêm cái phần tăng fps … tối đa 60 fps và trung bình 30 fps … nhiều khách bấm vào 60 fps mà nó cứ mặc định mãi 30fps".
    // Hộp Chất lượng ghi "Cân bằng — Mượt 60 FPS" / "Siêu nét — 60 FPS" nhưng chỉ đổi HÌNH TRUYỀN: máy mua 30 FPS thì giả lập vẽ 30 khung và máy
    // chủ không phát quá ô fps (bluestream _dims) → khách bấm "60 FPS" mà dải trên vẫn "30 FPS". Nay: Công cụ → Tăng FPS + hàng FPS trong
    // Chất lượng → hỏi 1 bước → cloudphone_set_fps (như 🎞 Đổi FPS ở danh sách: miễn phí, giữ dữ liệu) → máy cần khởi động lại (Android 12 / 15:
    // MuMu chỉ ghi khung / giây lúc máy tắt) thì TỰ khởi động lại luôn (fixReboot: màn chờ đếm giây → xong tự vào) · không cần thì nối lại ngay.
    /** 15/12r2: Cả máy cloud lẫn máy thật của khách (trừ máy PC / máy được chia sẻ). */
    private boolean fpsCan() { return !pc && id != null && phone != null && !phone.optBoolean("shared", false); }

    private int fpsCur() { int f = phone == null ? 30 : phone.optInt("fps", 30); return f > 0 ? f : 30; }

    /** 30 · 60 (+ số máy đang dùng nếu khác, VD 45), tăng dần. */
    static int[] fpsOpts(int cur) {
        java.util.TreeSet<Integer> t = new java.util.TreeSet<>(java.util.Arrays.asList(30, 60));
        if (cur > 0) t.add(cur);
        int[] a = new int[t.size()]; int i = 0;
        for (int x : t) a[i++] = x;
        return a;
    }

    private boolean fpsBusy = false;

    /** Công cụ → 🎞 Tăng FPS: hộp riêng [30 FPS] [60 FPS] + lời nhắc. */
    private void pickFps() {
        if (!fpsCan()) return;
        final int cur = fpsCur();
        LinearLayout c = Ui.col(this, 10);
        c.addView(Ui.muted(this, cur >= 60
                ? Ui.L("Máy đang " + cur + " FPS — mức tối đa, mượt nhất. Treo game cả ngày nên để 30 FPS cho máy nhẹ, đỡ tốn mạng.",
                       "The phone runs at " + cur + " FPS — the maximum, smoothest. For all-day idling use 30 FPS: lighter and uses less data.")
                : Ui.L("Máy đang " + cur + " FPS (thường). Chọn 60 FPS để hình mượt gấp đôi — miễn phí, giữ nguyên dữ liệu; máy tự khởi động lại 1 lần (1–2 phút).",
                       "The phone runs at " + cur + " FPS (normal). Pick 60 FPS for twice the smoothness — free, data kept; the phone restarts once (1–2 minutes).")), Ui.fill());
        final Dialog[] d = new Dialog[1];
        LinearLayout r = Ui.row(this, 8);
        for (final int f : fpsOpts(cur)) {
            Button b = Ui.button(this, f + " FPS", f == cur ? Ui.PRIMARY : Ui.GHOST);
            b.setOnClickListener(v -> { d[0].dismiss(); if (f != cur) askFps(cur, f); });
            r.addView(b, Ui.weight(1));
        }
        c.addView(r, Ui.fill());
        c.addView(Ui.muted(this, Ui.L("30 FPS = thường (treo game, nhẹ máy) · 60 FPS = tối đa (mượt nhất).", "30 FPS = normal (idling, light) · 60 FPS = maximum (smoothest).")), Ui.fill());
        d[0] = Ui.sheet(this, "🎞 " + Ui.L("FPS của máy", "Phone FPS"), c);
        d[0].show();
    }

    private void askFps(int cur, int want) {
        if (isFinishing() || isDestroyed() || fpsBusy || !fpsCan()) return;
        final boolean up = want > cur;
        Ui.confirm(this, up ? Ui.L("Tăng máy lên " + want + " FPS?", "Raise the phone to " + want + " FPS?") : Ui.L("Đổi máy về " + want + " FPS?", "Set the phone to " + want + " FPS?"),
                up ? Ui.L("• Hình mượt hơn: " + cur + " → " + want + " khung/giây — game, vuốt, cuộn trơn hơn.\n• Miễn phí · giữ nguyên dữ liệu · không tạo máy mới.\n"
                                + "• Máy tự khởi động lại 1 lần (1–2 phút) để áp dụng — app / game đang mở sẽ tắt.\n• Máy chạy nặng hơn và tốn mạng hơn; treo game cả ngày nên để 30 FPS.",
                        "• Smoother: " + cur + " → " + want + " frames per second — games, swipes and scrolling feel smoother.\n• Free · data kept · same phone.\n"
                                + "• The phone restarts once (1–2 minutes) to apply it — open apps / games will close.\n• Heavier on the phone and your data; for all-day idling use 30 FPS.")
                   : Ui.L("• Máy nhẹ hơn, đỡ tốn mạng — hợp treo game cả ngày.\n• Miễn phí · giữ nguyên dữ liệu.\n• Máy tự khởi động lại 1 lần (1–2 phút) để áp dụng — app / game đang mở sẽ tắt.",
                        "• Lighter and uses less data — good for all-day idling.\n• Free · data kept.\n• The phone restarts once (1–2 minutes) to apply it — open apps / games will close."),
                up ? Ui.L("Tăng lên " + want + " FPS", "Raise to " + want + " FPS") : Ui.L("Đổi về " + want + " FPS", "Set " + want + " FPS"),
                () -> setFps(want));
    }

    /** Lưu FPS: máy thật đổi nóng qua /display (không cần khởi động lại); máy cloud giữ nguyên cloudphone_set_fps. */
    private void setFps(final int want) {
        if (fpsBusy || !fpsCan()) return;
        fpsBusy = true;
        final String pid = id;
        if (real) {
            final String base = api;
            Ui.toast(this, Ui.L("Đang đổi máy thật sang " + want + " FPS…", "Setting real phone to " + want + " FPS…"));
            Api.bgLong(() -> {
                JSONObject j = Api.cpAt(base, "POST", pid + "/display", new JSONObject().put("fps", want));
                String job = j.optString("job", "");
                if (!job.isEmpty()) {
                    for (int i = 0; i < 40; i++) {
                        Thread.sleep(1000);
                        JSONObject q = Api.cpAt(base, "GET", "job?id=" + job, null);
                        String st = q.optString("state");
                        if ("done".equals(st)) return q.optString("msg", "");
                        if ("error".equals(st)) throw new Exception(q.optString("msg", Ui.L("Chưa đổi được FPS.", "Couldn't change FPS.")));
                    }
                }
                return "";
            }, msg -> {
                fpsBusy = false;
                if (!pid.equals(id) || isFinishing()) return;
                try { phone.put("fps", want); } catch (Exception ignored) { }
                applyPhoneMeta(phone);
                Ui.toast(this, Ui.L("Đã đổi máy thật sang " + want + " FPS (áp dụng ngay, không cần khởi động lại).",
                        "Real phone set to " + want + " FPS (instant, no restart)."));
            }, m -> { fpsBusy = false; Ui.toast(this, m); });
            return;
        }
        Ui.toast(this, Ui.L("Đang lưu " + want + " FPS…", "Saving " + want + " FPS…"));
        Api.bg(() -> Api.rpc("cloudphone_set_fps", new JSONObject().put("p_id", pid).put("p_fps", want)), r -> {
            fpsBusy = false;
            if (!pid.equals(id) || isFinishing()) return;
            try { phone.put("fps", want); } catch (Exception ignored) { }
            applyPhoneMeta(phone);
            JSONObject j = r instanceof JSONObject ? (JSONObject) r : new JSONObject();
            if (j.optBoolean("reboot", false)) {
                Ui.toast(this, Ui.L("Đã lưu " + want + " FPS — đang khởi động lại máy để áp dụng (1–2 phút)…", "Saved " + want + " FPS — restarting the phone to apply it (1–2 minutes)…"));
                fixReboot();
            } else {
                Ui.toast(this, Ui.L("Đã đổi sang " + want + " FPS.", "Changed to " + want + " FPS."));
                forceConnect();                                                // máy chủ đọc FPS mới mỗi lần mở
            }
        }, m -> { fpsBusy = false; Ui.toast(this, m); });
    }

    /** 21.11k · máy PC (VPS GPU): chọn độ nét (thêm Siêu nét 2K) + khung hình/giây (Mặc định · 30 · 60 · 120). Máy PC cần agent 21.11g. */
    private void pickQualityPc() {
        LinearLayout c = Ui.col(this, 10);
        final Dialog[] d = new Dialog[1];
        String[] desc = {Ui.L("Tự đo mạng — mạng yếu tự giảm nét cho mượt", "Adapts to your network"),
                Ui.L("Nét nhất: 2K, 16 Mbps — cần mạng khoẻ", "Sharpest: 2K, 16 Mbps — needs a fast network"),
                Ui.L("1080p 60 FPS — giữ nét kể cả mạng chập chờn", "1080p 60 FPS — stays sharp"),
                Ui.L("1080p 30 FPS", "1080p 30 FPS"),
                Ui.L("720p — mạng 4G yếu", "720p — weak 4G")};
        c.addView(Ui.muted(this, Ui.L("Độ nét", "Sharpness")), Ui.fill());
        for (int i = 0; i < PC_QUAL.length; i++) {
            final String k = PC_QUAL[i][0];
            Button b = Ui.button(this, Ui.L(PC_QUAL[i][1], PC_QUAL[i][2]) + " — " + desc[i], k.equals(quality) ? Ui.PRIMARY : Ui.GHOST);
            b.setOnClickListener(v -> {
                d[0].dismiss();
                quality = k;
                pref.edit().putString("pcq", k).apply();
                updQ();
                if (client != null) client.quality(k, pcf);
            });
            c.addView(b, Ui.fill());
        }
        c.addView(Ui.muted(this, Ui.L("Khung hình / giây", "Frame rate")), Ui.fill());
        LinearLayout fr = Ui.row(this, 6);
        for (final int f : PC_FPS) {
            Button b = Ui.button(this, f == 0 ? Ui.L("Mặc định", "Default") : f + " FPS", f == pcf ? Ui.PRIMARY : Ui.GHOST);
            b.setOnClickListener(v -> {
                d[0].dismiss();
                pcf = f;
                pref.edit().putInt("pcf", f).apply();
                updQ();
                if (client != null) client.quality(quality, f);
                Ui.toast(this, f == 0 ? Ui.L("Khung hình: theo mức nét", "Frame rate: per quality") : Ui.L("Khung hình: ", "Frame rate: ") + f + " FPS");
            });
            fr.addView(b, Ui.weight(1));
        }
        c.addView(fr, Ui.fill());
        d[0] = Ui.sheet(this, Ui.L("Chất lượng hình · FPS", "Video quality · FPS"), c);
        d[0].show();
    }

    private void updQ() {
        View v = topBar.findViewWithTag("q");
        for (String[] q : (pc ? PC_QUAL : QUAL)) if (q[0].equals(quality) && v instanceof TextView)
            ((TextView) v).setText("✨ " + Ui.L(q[1], q[2]) + (pc && pcf > 0 ? " · " + pcf : ""));
    }

    /** 🤖 Đổi Android 9 / 12 / 15 (chỉ chủ máy, SQL v24): máy mới giữ hạn còn lại; máy mới chạy xong thì máy cũ + dữ liệu cũ tự xoá. */
    private void switchAndroid() {
        switchAndroid(false);
    }

    private void switchAndroid(boolean srvFirst) {
        if (real) { realNo(); return; }
        final String pid = id;
        Api.<Object[]>bg(() -> {
            JSONArray a = (JSONArray) Api.get("cloud_phones?id=eq." + pid + "&select=*");
            if (a.length() == 0) throw new Exception(Ui.L("Không tìm thấy máy.", "Phone not found."));
            return new Object[]{a.getJSONObject(0), MainActivity.clampHard(Api.pricing()), Api.status(), Api.phones(), Api.profile()};
        }, r -> {
            if (!pid.equals(id) || isFinishing()) return;
            JSONObject p = (JSONObject) r[0];
            if (!Api.uid.equals(p.optString("user_id"))) {
                Ui.toast(this, srvFirst
                        ? Ui.L("Chỉ chủ máy mới đổi máy chủ được.", "Only the owner can switch servers.")
                        : Ui.L("Chỉ chủ máy mới đổi Android được.", "Only the owner can switch Android."));
                return;
            }
            if (SwitchAndroid.switching(p, (JSONArray) r[3]) != null) { Ui.toast(this, Api.friendly(new Exception("SWITCHING"))); return; }
            if (!"active".equals(p.optString("status")) || MainActivity.locked(p)) { Ui.toast(this, Api.friendly(new Exception(MainActivity.locked(p) ? "PHONE_LOCKED" : "PHONE_NOT_ACTIVE"))); return; }
            boolean admin = "admin".equals(((JSONObject) r[4]).optString("role"));
            SwitchAndroid.open(this, p, (JSONObject) r[1], (JSONObject) r[2], admin, () -> {
                if (isTaskRoot()) startActivity(new Intent(this, MainActivity.class));     // mở từ link → về danh sách máy xem máy mới đang tạo
                finish();
            }, srvFirst);
        }, m -> Ui.toast(this, m));
    }

    /** 18/11 · sang màn điều khiển NHIỀU máy cùng lúc (MultiActivity) — máy đang xem được chọn sẵn. Màn này tự đóng phiên khi rời
     *  (onPause); bấm Back ở màn nhiều máy là về lại đây và tự nối lại. */
    private void openMulti() {
        try {
            startActivity(new Intent(this, MultiActivity.class).putExtra("focus", id).putExtra("pc", pc)      // 21.11k: cả máy PC (VPS GPU)
                    .addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP));
        } catch (Exception e) { Ui.toast(this, Ui.L("Chưa mở được màn nhiều máy — cập nhật app rồi thử lại.", "Couldn't open multi-control — update the app and try again.")); }
    }

    // ---------------- Dải vuốt chuyển máy (giống web PR #157) ----------------
    private static int swrWrapIdx(int cur, int delta, int len) {
        if (len <= 0) return -1;
        return (((cur + delta) % len) + len) % len;
    }

    private static int swrShouldSwitchDp(float dyDp, long dtMs) {
        float dist = Math.abs(dyDp);
        float vel = dtMs > 0 ? dist / (float) dtMs : 0f;
        if (dist >= SWR_DIST_DP || (dist >= SWR_FAST_DP && vel >= SWR_VEL_DP_MS)) return dyDp < 0 ? 1 : -1;
        return 0;
    }

    private static float swrDragOffset(float dyPx, int viewH) {
        float lim = Math.max(Ui.dp(80), (viewH > 0 ? viewH : Ui.dp(600)) * 0.4f);
        float a = Math.abs(dyPx);
        return (dyPx < 0 ? -1f : 1f) * (a * lim) / (a + lim);
    }

    private int swrCurIdx() {
        for (int i = 0; i < swrList.size(); i++) {
            String cid = cleanId(swrList.get(i).optString("id"));
            if (cid != null && cid.equals(id)) return i;
        }
        return -1;
    }

    private void swrSync() {
        if (swr == null || screen == null) return;
        boolean show = swrOn && swrList.size() >= 2;
        swr.setVisibility(show ? View.VISIBLE : View.GONE);
        FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) screen.getLayoutParams();
        int want = show ? Ui.dp(SWR_W_DP) : 0;
        if (lp.leftMargin != want) {
            lp.leftMargin = want;
            screen.setLayoutParams(lp);
            screen.requestLayout();
            h.post(this::restoreFloats);
        }
        if (show) {
            int idx = swrCurIdx();
            if (swrCnt != null) swrCnt.setText((idx >= 0 ? idx + 1 : 1) + "/" + swrList.size());
            if (swrNx != null) {
                int nxt = swrWrapIdx(idx >= 0 ? idx : 0, 1, swrList.size());
                String nm = nxt >= 0 ? swrList.get(nxt).optString("name", pc ? "VPS GPU" : Ui.L("Máy", "Phone")) : "";
                swrNx.setText(nm.isEmpty() ? "" : "▲ " + nm);
                swrNx.setVisibility(nm.isEmpty() ? View.GONE : View.VISIBLE);
            }
        } else {
            if (swrNx != null) {
                swrNx.setText("");
                swrNx.setHot(false);
                swrNx.setVisibility(View.GONE);
            }
            if (swrCard != null) swrCard.setVisibility(View.GONE);
        }
    }

    private final Runnable swrPillHide = () -> { if (swrPill != null) swrPill.setVisibility(View.GONE); };

    private void swrShowPill(String text) {
        if (swrPill == null) return;
        h.removeCallbacks(swrPillHide);
        swrPill.setText(text);
        swrPill.setVisibility(View.VISIBLE);
        h.postDelayed(swrPillHide, 1600L);
    }

    private void swrSnapBack() {
        if (swrCard != null) swrCard.setVisibility(View.GONE);
        if (screen != null) screen.animate().translationY(0f).setDuration(150).start();
    }

    private void toggleSwr() {
        swrOn = !swrOn;
        pref.edit().putBoolean("swr_on", swrOn).apply();
        swrSync();
        Ui.toast(this, swrOn
                ? Ui.L("Đã bật dải vuốt chuyển máy (hiện khi có ≥ 2 máy chạy).", "Swipe switcher strip ON (shown with 2+ running phones).")
                : Ui.L("Đã tắt dải vuốt chuyển máy.", "Swipe switcher strip OFF."));
    }

    /** 04/12d · Công tắc "Giữ kết nối máy vừa rời 5 phút" (mặc định BẬT; tắt → đóng hết các máy đang đậu). */
    private void toggleKeep() {
        keepOn = !keepOn;
        StreamPool.setEnabled(this, keepOn);
        Ui.toast(this, keepOn
                ? Ui.L("Đã bật: Giữ kết nối máy vừa rời 5 phút.", "Keep recently left phones connected (5 min): ON.")
                : Ui.L("Đã tắt: Giữ kết nối máy vừa rời 5 phút.", "Keep recently left phones connected (5 min): OFF."));
    }

    private void toggleClipSync() {
        clipSyncOn = !clipSyncOn;
        pref.edit().putBoolean("clipsync", clipSyncOn).apply();
        Ui.toast(this, clipSyncOn
                ? Ui.L("Bật: copy ở điện thoại bạn → giữ ô nhập trong máy → Dán là ra đúng chữ đó. Copy trong máy tự chép ra điện thoại bạn.",
                       "On: text you copy is sent to the phone automatically.")
                : Ui.L("Đã tắt tự chuyển chữ đã copy (vẫn dùng được nút Dán chữ / Copy từ máy).",
                       "Off: auto clipboard sync disabled (you can still use Paste / Copy out)."));
    }

    private final Runnable swrPoll = new Runnable() {
        @Override public void run() {
            if (!resumed || isFinishing()) return;
            swrRefresh(null);
            h.postDelayed(this, 60000L);
        }
    };

    private void swrRefresh(Api.Cb<List<JSONObject>> onDone) {
        if (swrLoading && onDone == null) return;
        swrLoading = true;
        final boolean isPc = pc;
        Api.<List<JSONObject>>bg(() -> {
            List<JSONObject> out = new ArrayList<>();
            if (isPc) {
                Object o = Api.rpc("pc_my_vps", new JSONObject());
                JSONArray it = o instanceof JSONObject ? ((JSONObject) o).optJSONArray("items") : null;
                for (int i = 0; it != null && i < it.length(); i++) {
                    JSONObject x = it.optJSONObject(i), p = x == null ? null : x.optJSONObject("pc");
                    if (p == null || !"active".equals(x.optString("state"))) continue;
                    String cid = cleanId(p.optString("id"));
                    if (cid == null || !p.optBoolean("online") || p.optBoolean("lock") || !p.optBoolean("remote", true)) continue;
                    out.add(new JSONObject().put("id", cid).put("name", p.optString("name", "VPS GPU")).put("until", x.optString("until", "")));
                }
            } else {
                JSONArray list = Api.phones();
                for (int i = 0; i < list.length(); i++) {
                    JSONObject p = list.optJSONObject(i);
                    if (p == null) continue;
                    String cid = cleanId(p.optString("id"));
                    if (cid == null || !"active".equals(p.optString("status")) || MainActivity.locked(p)) continue;
                    out.add(p);
                }
            }
            return out;
        }, ok -> {
            swrLoading = false;
            if (isFinishing()) return;
            swrList.clear();
            swrList.addAll(ok);
            swrSync();
            if (onDone != null) onDone.ok(swrList);
        }, m -> {
            swrLoading = false;
            if (onDone != null && !isFinishing()) {
                if (!swrList.isEmpty()) onDone.ok(swrList);
                else Ui.toast(this, m);
            }
        });
    }

    private boolean swrStep(int dir) {
        if (swrList.size() < 2) return false;
        int cur = swrCurIdx();
        int nxt = swrWrapIdx(cur >= 0 ? cur : 0, dir > 0 ? 1 : -1, swrList.size());
        if (nxt < 0) return false;
        JSONObject t = swrList.get(nxt);
        String nid = cleanId(t.optString("id"));
        if (nid == null) return false;
        return goPhone(nid, t.optString("name", pc ? "VPS GPU" : Ui.L("Máy", "Phone")), dir > 0 ? 1 : -1);
    }

    /** Đổi máy tại chỗ (dùng chung cho bảng chọn nhanh & dải vuốt): kiểm tra macro cục bộ, trượt màn, khoá 700ms, KHÔNG gửi stop lên máy chủ. */
    private boolean goPhone(String nid, String name, int dir) {
        nid = cleanId(nid);
        if (nid == null || nid.equals(id)) return false;
        long now = SystemClock.uptimeMillis();
        if (swrBusy || now - swrLastGo < SWR_LOCK_MS) return false;
        final String fid = nid;
        final String fname = (name == null || name.isEmpty()) ? (pc ? "VPS GPU" : Ui.L("Máy", "Phone")) : name;
        final int fdir = dir;
        String loc = macro != null ? macro.localBusy() : "";
        if (!loc.isEmpty()) {
            swrSnapBack();
            String what = "rec".equals(loc) ? Ui.L("ghi thao tác", "macro recording")
                    : "img".equals(loc) ? Ui.L("canh hình cục bộ", "local image watch")
                    : "pick".equals(loc) ? Ui.L("chọn vùng canh hình", "picking a watch area")
                    : Ui.L("tự động click cục bộ", "local auto-click");
            Ui.confirm(this, Ui.L("Chuyển máy?", "Switch phone?"),
                    Ui.L("Chuyển máy sẽ dừng " + what + ". Vẫn chuyển?", "Switching phones will stop " + what + ". Switch anyway?"),
                    Ui.L("Chuyển máy", "Switch"),
                    () -> doGoPhone(fid, fname, fdir));
            return true;
        }
        doGoPhone(fid, fname, fdir);
        return true;
    }

    private void doGoPhone(String nid, String name, int dir) {
        long now = SystemClock.uptimeMillis();
        if (swrBusy || now - swrLastGo < SWR_LOCK_MS) return;
        swrBusy = true;
        swrLastGo = now;
        if (swrCard != null) swrCard.setVisibility(View.GONE);
        int idx = -1;
        for (int i = 0; i < swrList.size(); i++) {
            String cid = cleanId(swrList.get(i).optString("id"));
            if (nid.equals(cid)) { idx = i; break; }
        }
        if (idx >= 0 && swrList.size() >= 2) swrShowPill(name + " · " + (idx + 1) + "/" + swrList.size());
        else swrShowPill(name);
        Runnable finishGo = () -> {
            try {
                if (isFinishing()) return;
                if (kbOpen) kbShow(false);
                resetSink();
                remoteIme = false;
                kbDis = false; kbDisN = 0; kbDisAt = 0; imeSq = ""; kbDisHinted = false;
                id = nid;
                getIntent().putExtra(pc ? "pc" : "id", nid).putExtra("name", name);
                swrSync();
                load();
                if (screen != null) {
                    screen.animate().cancel();
                    screen.setTranslationY(0f);
                }
            } finally {
                swrBusy = false;
            }
        };
        if (dir != 0 && stage != null && stage.getHeight() > 0 && screen != null) {
            float dist = Math.max(Ui.dp(240), stage.getHeight() * 0.9f);
            float targetY = (dir > 0 ? -1f : 1f) * dist;
            screen.animate().translationY(targetY).setDuration(150).start();
            h.postDelayed(finishGo, 155L);
        } else {
            if (screen != null) screen.setTranslationY(0f);
            finishGo.run();
        }
    }

    private final class SwrTouch implements View.OnTouchListener {
        private float downX, downY, lastDy;
        private long downT;
        private boolean moved;

        @Override public boolean onTouch(View v, MotionEvent e) {
            int act = e.getActionMasked();
            float dens = getResources().getDisplayMetrics().density;
            if (dens <= 0f) dens = 1f;
            switch (act) {
                case MotionEvent.ACTION_DOWN:
                    downX = e.getRawX(); downY = e.getRawY(); lastDy = 0f;
                    downT = SystemClock.uptimeMillis(); moved = false;
                    if (swrNx != null) swrNx.setHot(true);
                    if (screen != null) screen.animate().cancel();
                    return true;
                case MotionEvent.ACTION_MOVE: {
                    if (swrBusy || swrList.size() < 2) return true;
                    float dx = e.getRawX() - downX, dy = e.getRawY() - downY;
                    lastDy = dy;
                    if (!moved && Math.hypot(dx, dy) / dens >= 8f) moved = true;
                    if (!moved) return true;
                    int dir = dy < 0 ? 1 : -1;
                    int cur = swrCurIdx();
                    int nxt = swrWrapIdx(cur >= 0 ? cur : 0, dir, swrList.size());
                    if (screen != null) screen.setTranslationY(swrDragOffset(dy, stage != null ? stage.getHeight() : 0));
                    if (nxt >= 0 && swrCard != null) {
                        JSONObject target = swrList.get(nxt);
                        String nm = target.optString("name", pc ? "VPS GPU" : Ui.L("Máy", "Phone"));
                        boolean ready = Math.abs(dy / dens) >= SWR_DIST_DP;
                        swrCardTitle.setText((dir > 0 ? "▲ " : "▼ ") + nm + " · " + (nxt + 1) + "/" + swrList.size());
                        swrCardSub.setText(ready ? Ui.L("Thả tay để chuyển máy", "Release to switch")
                                : Ui.L("Kéo thêm để chuyển máy", "Swipe further to switch"));
                        swrCard.setVisibility(View.VISIBLE);
                    }
                    return true;
                }
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL: {
                    long dt = Math.max(1L, SystemClock.uptimeMillis() - downT);
                    float dyDp = lastDy / dens;
                    if (swrNx != null) swrNx.setHot(false);
                    if (swrCard != null) swrCard.setVisibility(View.GONE);
                    if (act == MotionEvent.ACTION_CANCEL) { swrSnapBack(); return true; }
                    if (!moved && Math.abs(dyDp) < 8f && dt < 250L) {
                        if (screen != null) screen.setTranslationY(0f);
                        switchPhone();
                        return true;
                    }
                    int dir = swrShouldSwitchDp(dyDp, dt);
                    if (dir != 0) {
                        if (!swrStep(dir)) swrSnapBack();
                    } else {
                        swrSnapBack();
                    }
                    return true;
                }
                default:
                    return true;
            }
        }
    }

    /** Nhãn chữ dọc đọc từ dưới lên (xoay -90°) trên dải vuốt: hiện tên máy kế tiếp, tự cắt dấu "…". */
    static final class VLabel extends View {
        private final TextPaint paint = new TextPaint(Paint.ANTI_ALIAS_FLAG);
        private String text = "";
        private boolean hot = false;

        VLabel(Context c) {
            super(c);
            paint.setColor(Ui.MUTED);
            paint.setTextSize(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_SP, Ui.sp(10f), c.getResources().getDisplayMetrics()));
            paint.setTypeface(Ui.font(Ui.W500));
        }

        void setText(String s) {
            String v = s == null ? "" : s;
            if (v.equals(text)) return;
            text = v;
            requestLayout();
            invalidate();
        }

        void setHot(boolean on) {
            if (hot == on) return;
            hot = on;
            paint.setColor(on ? Color.WHITE : Ui.MUTED);
            invalidate();
        }

        @Override protected void onMeasure(int wSpec, int hSpec) {
            if (text.isEmpty()) {
                setMeasuredDimension(0, 0);
                return;
            }
            Paint.FontMetrics fm = paint.getFontMetrics();
            int w = (int) Math.ceil(fm.descent - fm.ascent) + Ui.dp(2);
            int wantH = (int) Math.ceil(paint.measureText(text)) + Ui.dp(4);
            int hMode = MeasureSpec.getMode(hSpec);
            int hSize = MeasureSpec.getSize(hSpec);
            int avail = (hMode != MeasureSpec.UNSPECIFIED && hSize > 0) ? hSize
                    : (getParent() instanceof View && ((View) getParent()).getHeight() > 0 ? ((View) getParent()).getHeight() : 0);
            int maxH = avail > 0 ? Math.max(Ui.dp(24), Math.round(avail * 0.45f)) : Ui.dp(200);
            int h = Math.min(wantH, maxH);
            if (hMode == MeasureSpec.AT_MOST && hSize > 0) h = Math.min(h, hSize);
            else if (hMode == MeasureSpec.EXACTLY) h = hSize;
            int wMode = MeasureSpec.getMode(wSpec);
            int wSize = MeasureSpec.getSize(wSpec);
            if (wMode == MeasureSpec.AT_MOST && wSize > 0) w = Math.min(w, wSize);
            else if (wMode == MeasureSpec.EXACTLY) w = wSize;
            setMeasuredDimension(Math.max(0, w), Math.max(0, h));
        }

        @Override protected void onDraw(Canvas canvas) {
            if (text.isEmpty()) return;
            int w = getWidth(), h = getHeight();
            if (w <= 0 || h <= 0) return;
            float pad = Ui.dp(2);
            float avail = Math.max(0f, h - Ui.dp(4));
            if (avail <= 0f) return;
            CharSequence shown = TextUtils.ellipsize(text, paint, avail, TextUtils.TruncateAt.END);
            if (shown == null || shown.length() == 0) return;
            Paint.FontMetrics fm = paint.getFontMetrics();
            float baseline = w / 2f - (fm.ascent + fm.descent) / 2f;
            canvas.save();
            canvas.translate(0f, h);
            canvas.rotate(-90f);
            canvas.drawText(shown, 0, shown.length(), pad, baseline, paint);
            canvas.restore();
        }
    }

    private void switchPhone() {
        swrRefresh(list -> {
            LinearLayout c = Ui.col(this, 10);
            final Dialog[] d = new Dialog[1];
            int curIdx = swrCurIdx();
            for (int i = 0; i < list.size(); i++) {
                JSONObject p = list.get(i);
                String cid = cleanId(p.optString("id"));
                if (cid == null) continue;
                boolean me = cid.equals(id);
                String nm = p.optString("name", pc ? "VPS GPU" : Ui.L("Máy", "Phone"));
                String untilStr = p.optString("expires_at", p.optString("until", ""));
                long expMs = MainActivity.parseTime(untilStr);
                String extra = "";
                if (!pc && RealPhone.isReal(p)) extra += " · 📱 " + RealPhone.mName(p.optString("real_model", ""));
                else if (!pc && p.optInt("ram") > 0) extra += " · " + p.optInt("ram") + "GB";
                if (expMs > 0) extra += " · ⏱ " + MainActivity.left(expMs);
                final int rowIdx = i;
                Button b = Ui.button(this, (me ? "● " : (i + 1) + ". ") + nm + extra, me ? Ui.PRIMARY : Ui.GHOST);
                b.setOnClickListener(v -> {
                    if (d[0] != null) d[0].dismiss();
                    if (me) return;
                    goPhone(cid, nm, curIdx >= 0 && rowIdx < curIdx ? -1 : 1);
                });
                c.addView(b, Ui.fill());
            }
            if (c.getChildCount() == 0) c.addView(Ui.muted(this, Ui.L("Không có máy nào đang chạy.", "No running phones.")));
            d[0] = Ui.sheet(this, Ui.L("Chuyển nhanh máy", "Quick switch"), c);
            d[0].show();
        });
    }

    private void apps() {
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/apps", null), j -> {
            JSONArray a = j.optJSONArray("apps");
            LinearLayout c = Ui.col(this, 8);
            if (a == null || a.length() == 0) c.addView(Ui.muted(this, Ui.L("Chưa có ứng dụng nào do bạn cài.", "No user-installed apps.")));
            else for (int i = 0; i < a.length(); i++) {
                String pkg = a.optString(i);
                LinearLayout r = Ui.row(this, 6);
                TextView n = Ui.text(this, pkg, 13, Ui.FG, false);
                n.setSingleLine(true);
                n.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
                r.addView(n, Ui.weight(1));
                Button open = Ui.button(this, Ui.L("Mở", "Open"), Ui.GHOST);
                open.setMinWidth(0);
                open.setOnClickListener(v -> { try { cpPost("launch", new JSONObject().put("pkg", pkg), Ui.L("Đã mở ", "Opened ") + pkg); } catch (Exception ignored) { } });
                r.addView(open, Ui.wrap());
                Button stop = Ui.button(this, Ui.L("Dừng", "Stop"), Ui.GHOST);
                stop.setMinWidth(0);
                stop.setOnClickListener(v -> { try { cpPost("stop", new JSONObject().put("pkg", pkg), Ui.L("Đã dừng ", "Stopped ") + pkg); } catch (Exception ignored) { } });
                r.addView(stop, Ui.wrap());
                Button del = Ui.button(this, Ui.L("Gỡ", "Remove"), Ui.DANGER);
                del.setMinWidth(0);
                del.setOnClickListener(v -> Ui.confirm(this, Ui.L("Gỡ ứng dụng?", "Uninstall?"), pkg, Ui.L("Gỡ", "Remove"), () -> {
                    try { cpPost("uninstall", new JSONObject().put("pkg", pkg), Ui.L("Đã gỡ ", "Removed ") + pkg); r.setVisibility(View.GONE); } catch (Exception ignored) { }
                }));
                r.addView(del, Ui.wrap());
                c.addView(r, Ui.fill());
            }
            Ui.sheet(this, Ui.L("Ứng dụng trên máy", "Apps on phone"), c).show();
        }, m -> Ui.toast(this, m));
    }


    // ---------------- 🛍 Kho app: Termux, MT Manager, ZArchiver… — máy chủ tải từ trang CHÍNH CHỦ rồi cài 1 chạm ----------------
    private void store() {
        Dialog[] pd = progress(Ui.L("Đang mở kho app…", "Opening the app store…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/store", null), j -> { pd[0].dismiss(); storeSheet(j); },
                m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private void storeSheet(JSONObject j) {
        LinearLayout c = Ui.col(this, 8);
        c.addView(Ui.muted(this, Ui.L("Máy chủ tải từ trang chính chủ rồi cài vào máy. Lần đầu mất vài chục giây, máy sau cài ngay.",
                "The server downloads from the official site and installs it. The first time takes a few seconds.")));
        final Dialog[] d = new Dialog[1];
        JSONArray apps = j.optJSONArray("apps"), files = j.optJSONArray("files");
        int n = 0;
        if (apps != null) for (int i = 0; i < apps.length(); i++) {
            JSONObject a = apps.optJSONObject(i);
            if (a == null || a.optString("id").isEmpty()) continue;
            n++;
            final String aid = a.optString("id"), nm = a.optString("name");
            c.addView(storeRow(a.optString("icon", "📦"), nm, a.optString("desc"), a.optBoolean("installed"), v -> {
                if (d[0] != null) d[0].dismiss();
                storeInstall("id", aid, nm);
            }), Ui.fill());
        }
        if (files != null) for (int i = 0; i < files.length(); i++) {
            JSONObject f = files.optJSONObject(i);
            if (f == null || f.optString("name").isEmpty()) continue;
            n++;
            final String fn = f.optString("name");
            final String nm = fn.replaceAll("(?i)\\.(apk|apks|xapk|apkm)$", "");
            c.addView(storeRow("📦", nm, Ui.L("App shop thêm sẵn", "Added by the shop") + String.format(java.util.Locale.US, " · %.1f MB", f.optLong("size") / 1048576.0),
                    false, v -> { if (d[0] != null) d[0].dismiss(); storeInstall("name", fn, nm); }), Ui.fill());
        }
        if (n == 0) c.addView(Ui.muted(this, Ui.L("Máy chủ chưa cập nhật bản có Kho app — báo admin cập nhật.", "The server doesn't have the app store yet.")));
        c.addView(Ui.text(this, Ui.L("Cần root cho Termux / MT Manager → mở 🔓 Root và bật cho app đó.", "Need root for Termux / MT Manager? Open 🔓 Root and switch it on for that app."),
                12.5f, Ui.MUTED, false), Ui.fill());
        d[0] = Ui.sheet(this, "🛍 " + Ui.L("Kho app", "App store"), c);
        d[0].show();
    }

    private LinearLayout storeRow(String icon, String name, String desc, boolean installed, View.OnClickListener on) {
        LinearLayout r = Ui.row(this, 10);
        r.setBackground(Ui.round(Ui.PANEL2, 14, Ui.LINE));
        r.setPadding(Ui.dp(12), Ui.dp(10), Ui.dp(12), Ui.dp(10));
        TextView ic = Ui.text(this, icon, 20, Ui.FG, false);
        ic.setGravity(android.view.Gravity.CENTER);
        ic.setBackground(Ui.round(0x1F8FD0FF, 12, 0));
        r.addView(ic, new LinearLayout.LayoutParams(Ui.dp(40), Ui.dp(40)));
        LinearLayout tx = Ui.col(this, 2);
        tx.addView(Ui.text(this, name, 15, Ui.FG, true));
        tx.addView(Ui.text(this, installed ? desc + " · ✓ " + Ui.L("Đã cài", "Installed") : desc, 12.5f, Ui.MUTED, false));
        r.addView(tx, Ui.weight(1));
        Button b = Ui.button(this, installed ? Ui.L("Cài lại", "Reinstall") : Ui.L("Cài", "Install"), installed ? Ui.GHOST : Ui.PRIMARY);
        b.setOnClickListener(on);
        r.addView(b, Ui.wrap());
        return r;
    }

    private void storeInstall(String key, String val, String name) {
        Dialog[] pd = progress(Ui.L("Đang chuẩn bị ", "Preparing ") + name + "…");
        final String base = api, pid = id;
        Api.bg(() -> {
            JSONObject r = Api.cpAt(base, "POST", pid + "/store", new JSONObject().put(key, val));
            return waitJob(base, r.optString("job"), pd);
        }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private void openClone(String base, String pid, String pkg, int ci, boolean closeMain) {
        final String okMsg = Ui.L("Đang mở bản clone ", "Opening clone ") + ci + "…";
        Api.bg(() -> {
            JSONObject body = new JSONObject().put("pkg", pkg).put("open", ci);
            if (closeMain) body.put("close_main", 1);
            try {
                return Api.cpAt(base, "POST", pid + "/clone", body);
            } catch (Api.ApiError e) {
                if (!closeMain && e.status == 409 && e.getMessage() != null && e.getMessage().contains("RAM")) {   // 10/12j: chỉ lỗi "không đủ RAM" (need_close)
                    return new JSONObject().put("_need_close", true).put("error", e.getMessage() == null ? "" : e.getMessage());
                }
                throw e;
            }
        }, r -> {
            if (r != null && r.optBoolean("_need_close", false)) {
                if (isFinishing() || isDestroyed()) return;
                String err = r.optString("error", "");
                new android.app.AlertDialog.Builder(this)
                        .setTitle(Ui.L("Mở bản clone", "Open clone"))
                        .setMessage(err)
                        .setPositiveButton(Ui.L("Tắt bản chính & mở", "Close main & open"), (dlg, wh) -> openClone(base, pid, pkg, ci, true))
                        .setNegativeButton(Ui.L("Huỷ", "Cancel"), null)
                        .show();
                return;
            }
            Ui.toast(this, okMsg);
        }, m -> Ui.toast(this, m));
    }

    // ---------------- Clone tab: chạy thêm bản của 1 app (game…) để đăng nhập acc khác ----------------
    private void cloneTab() {
        if (isFinishing() || isDestroyed()) return;
        Dialog[] pd = progress(Ui.L("Đang tải danh sách app…", "Loading apps…"));
        final String base = api, pid = id;
        Api.bg(() -> new JSONObject[]{Api.cpAt(base, "GET", pid + "/apps", null), Api.cpAt(base, "GET", pid + "/clone", null)}, js -> {
            pd[0].dismiss();
            if (isFinishing() || isDestroyed()) return;
            JSONArray a = js[0] != null ? js[0].optJSONArray("apps") : null;
            JSONObject cnt = js[1] != null ? js[1].optJSONObject("counts") : null;
            int mx = js[1] != null ? js[1].optInt("max", 4) : 4;
            LinkedHashSet<String> seen = new LinkedHashSet<>();
            if (a != null) {
                for (int i = 0; i < a.length(); i++) {
                    String s = a.optString(i, "");
                    if (!s.isEmpty()) seen.add(s);
                }
            }
            if (cnt != null) {
                Iterator<String> it = cnt.keys();
                while (it.hasNext()) {
                    String k0 = it.next();
                    if (k0 != null && !k0.isEmpty()) seen.add(k0);
                }
            }
            ArrayList<String> list = new ArrayList<>(seen);
            LinearLayout c = Ui.col(this, 10);
            final Dialog[] d = new Dialog[1];
            c.addView(Ui.muted(this, Ui.L("Tạo thêm bản của app (VD game) để đăng nhập acc khác, chạy song song bản chính. Bản clone hiện thành biểu tượng \"Clone 1, 2…\" trên màn hình chính của máy, hoặc bấm ▶ ở đây.",
                    "Make extra copies of an app (e.g. a game) for other accounts. Clones show as \"Clone 1, 2…\" icons on the phone's home screen, or tap ▶ here.")));
            if (list.isEmpty()) c.addView(Ui.muted(this, Ui.L("Chưa có app nào. Cài app (VD game từ CH Play) trước.", "No apps yet. Install one first (e.g. a game from Play Store).")));
            else for (int i = 0; i < list.size(); i++) {
                String pkg = list.get(i);
                int k = cnt != null ? cnt.optInt(pkg, 0) : 0;
                LinearLayout card = Ui.card(this);
                TextView n = Ui.text(this, (k > 0 ? "🧬 " : "") + pkg + (k > 0 ? Ui.L("  ·  " + k + " bản clone", "  ·  " + k + " clone(s)") : ""), 13, Ui.FG, k > 0);
                n.setSingleLine(true); n.setEllipsize(android.text.TextUtils.TruncateAt.MIDDLE);
                card.addView(n, Ui.fill());
                Ui.Wrap w = new Ui.Wrap(this, 6);
                for (int x = 1; x <= k; x++) {
                    final int ci = x;
                    Button op = Ui.button(this, "▶ " + Ui.L("Mở ", "Open ") + ci, Ui.PRIMARY);
                    op.setMinWidth(0);
                    op.setOnClickListener(v -> { openClone(base, pid, pkg, ci, false); if (d[0] != null) d[0].dismiss(); });
                    w.addView(op);
                }
                // SỐ BẢN CLONE muốn có (tổng): chọn 1…mx rồi bấm Tạo
                final int[] want = {Math.min(mx, k + 1)};
                Ui.Wrap qn = new Ui.Wrap(this, 6);
                Button add = Ui.button(this, "", Ui.PRIMARY);
                add.setMinWidth(0);
                Runnable paint = () -> {
                    for (int z = 0; z < qn.getChildCount(); z++) Ui.setChip((TextView) qn.getChildAt(z), (int) qn.getChildAt(z).getTag() == want[0]);
                    boolean more = want[0] > k;
                    add.setText(more ? Ui.L("Tạo " + want[0] + " bản clone", "Make " + want[0] + " clone(s)") : Ui.L("Đã có " + k + " bản", k + " already"));
                    add.setEnabled(more); add.setAlpha(more ? 1f : .5f);
                };
                for (int q = 1; q <= mx; q++) {
                    TextView ch = Ui.chip(this, q + Ui.L(" bản", ""), q == want[0]);
                    ch.setTag(q);
                    ch.setOnClickListener(v -> { want[0] = (int) v.getTag(); paint.run(); });
                    qn.addView(ch);
                }
                card.addView(Ui.text(this, Ui.L("Số bản clone muốn có (tổng, tối đa " + mx + ")", "Total clones wanted (max " + mx + ")"), 12, Ui.MUTED, false), Ui.fill());
                card.addView(qn, Ui.fill());
                add.setOnClickListener(v -> {
                    if (d[0] != null) d[0].dismiss();
                    final int nWant = want[0];
                    Dialog[] p2 = progress(Ui.L("Đang tạo " + nWant + " bản clone (mỗi bản ~20 giây)…", "Creating " + nWant + " clone(s) (~20s each)…"));
                    Api.bg(() -> {
                        JSONObject j = Api.cpAt(base, "POST", pid + "/clone", new JSONObject().put("pkg", pkg).put("n", nWant));
                        return waitJob(base, j.optString("job"), p2);
                    }, msg -> {
                        p2[0].dismiss();
                        Ui.toast(this, msg);
                        if (msg != null && msg.startsWith("✅") && !isFinishing())
                            new Handler(Looper.getMainLooper()).postDelayed(this::cloneTab, 2000);
                    }, m -> { p2[0].dismiss(); Ui.toast(this, m); });
                });
                paint.run();
                w.addView(add);
                if (k > 0) {
                    Button rm = Ui.button(this, Ui.L("Bỏ clone", "Remove"), Ui.DANGER);
                    rm.setMinWidth(0);
                    rm.setOnClickListener(v -> Ui.confirm(this, Ui.L("Bỏ tất cả bản clone?", "Remove all clones?"),
                            Ui.L("Acc đăng nhập trong các bản clone sẽ bị xoá.", "Accounts signed in to the clones will be removed."), Ui.L("Bỏ clone", "Remove"), () -> {
                                try { cpPost("clone", new JSONObject().put("pkg", pkg).put("remove", true), Ui.L("Đã bỏ bản clone.", "Clones removed.")); if (d[0] != null) d[0].dismiss(); } catch (Exception ignored) { }
                            }));
                    w.addView(rm);
                }
                card.addView(w, Ui.fill());
                c.addView(card, Ui.fill());
            }
            android.widget.ScrollView sv = new android.widget.ScrollView(this);
            sv.addView(c);
            d[0] = Ui.sheet(this, "🧬 Clone tab", sv);
            d[0].show();
        }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    // ---------------- Vị trí GPS giả ----------------
    private void gps() {
        String last = getSharedPreferences("cp", MODE_PRIVATE).getString("gps_" + id, "");
        LinearLayout c = Ui.col(this, 10);
        c.addView(Ui.muted(this, Ui.L("Nhập toạ độ dạng: vĩ độ, kinh độ (lấy trên Google Maps: giữ tay vào 1 điểm → copy số). VD Hà Nội: 21.0285, 105.8542",
                "Enter: latitude, longitude (from Google Maps). E.g. 21.0285, 105.8542")));
        EditText e = Ui.input(this, "21.0285, 105.8542", InputType.TYPE_CLASS_TEXT);
        e.setText(last);
        c.addView(e, Ui.fill());
        LinearLayout r = Ui.row(this, 10);
        Button off = Ui.button(this, Ui.L("Tắt vị trí giả", "Turn off"), Ui.GHOST);
        Button ok = Ui.button(this, Ui.L("Đặt vị trí", "Set location"), Ui.PRIMARY);
        r.addView(off, Ui.weight(1)); r.addView(ok, Ui.weight(1));
        c.addView(r, Ui.fill());
        Dialog d = Ui.sheet(this, "📍 " + Ui.L("Vị trí GPS", "GPS location"), c);
        ok.setOnClickListener(v -> {
            java.util.regex.Matcher m = java.util.regex.Pattern.compile("(-?\\d+(?:\\.\\d+)?)\\s*[,; ]\\s*(-?\\d+(?:\\.\\d+)?)").matcher(e.getText().toString());
            if (!m.find()) { Ui.toast(this, Ui.L("Nhập dạng: 21.0285, 105.8542", "Format: 21.0285, 105.8542")); return; }
            try {
                getSharedPreferences("cp", MODE_PRIVATE).edit().putString("gps_" + id, m.group(1) + ", " + m.group(2)).apply();
                cpPost("gps", new JSONObject().put("lat", Double.parseDouble(m.group(1))).put("lng", Double.parseDouble(m.group(2))), Ui.L("Đã đặt vị trí. Mở lại app cần vị trí.", "Location set."));
            } catch (Exception ignored) { }
            d.dismiss();
        });
        off.setOnClickListener(v -> { try { cpPost("gps", new JSONObject().put("off", true), Ui.L("Đã tắt vị trí giả.", "Mock location off.")); } catch (Exception ignored) { } d.dismiss(); });
        d.show();
    }

    // ---------------- 🎲 Đổi thông tin máy (chỉ ĐT đám mây ảo · GET/POST /cpapi/<id>/device) ----------------
    private static boolean deviceLuhnOk(String s) {
        if (s == null || !s.matches("\\d{15}")) return false;
        int sum = 0;
        for (int i = 0; i < 15; i++) {
            int d = s.charAt(i) - '0';
            if ((i & 1) == 1) { d *= 2; if (d > 9) d -= 9; }
            sum += d;
        }
        return sum % 10 == 0;
    }

    private static String deviceFmtVal(String key, String raw) {
        String s = raw == null ? "" : raw.trim();
        if (!s.isEmpty()) return s;
        if ("number".equals(key)) return Ui.L("chưa đặt", "not set");
        if ("imei".equals(key) || "android_id".equals(key) || "mac".equals(key)) return Ui.L("mặc định của máy", "device default");
        return "—";
    }

    private void deviceTool() {
        if (pc || Api.PLAY) return;
        if (real) {
            Ui.toast(this, Ui.L("Máy thật không dùng được chức năng này (chỉ ĐT đám mây mới có).",
                    "Real phones don't support this feature (cloud phones only)."));
            return;
        }
        Dialog[] pd = progress(Ui.L("Đang đọc thông tin máy…", "Loading device info…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/device", null),
                j -> { pd[0].dismiss(); deviceSheet(j, null, false); },
                m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private void deviceRun(JSONObject body, JSONObject before) {
        Dialog[] pd = progress(Ui.L("Đang tắt máy để đổi thông tin máy…", "Shutting down the phone to change device info…"));
        final String base = api, pid = id;
        Api.bgLong(() -> {
            JSONObject r = Api.cpAt(base, "POST", pid + "/device", body);
            String job = r.optString("job");
            if (job.isEmpty()) return Ui.srvJob(r.optString("msg"), "Device info changed.");
            return waitJob(base, job, pd);
        }, msg -> {
            pd[0].dismiss();
            Ui.toast(this, msg);
            if (pid != null && pid.equals(id) && resumed && loaded) forceConnect();
            if (pid != null && pid.equals(id) && !isFinishing()) {
                Api.bg(() -> Api.cpAt(base, "GET", pid + "/device", null),
                        fresh -> {
                            if (pid.equals(id) && !isFinishing()) deviceSheet(fresh, before, true);
                        },
                        err -> { /* GET lỗi → chỉ giữ toast kết quả ở trên */ });
            }
        }, m -> {
            pd[0].dismiss();
            Ui.toast(this, m);
        });
    }

    private void deviceSheet(JSONObject j) {
        deviceSheet(j, null, false);
    }

    private void deviceSheet(JSONObject j, JSONObject before, boolean done) {
        if (j != null && !j.optBoolean("can", true)) {
            LinearLayout c = Ui.col(this, 10);
            String why = j.optString("why", Ui.L("Máy này chưa hỗ trợ đổi thông tin máy.", "This phone doesn't support changing device info."));
            c.addView(Ui.muted(this, Ui.srv(why)), Ui.fill());
            Ui.sheet(this, "🎲 " + Ui.L("Đổi thông tin máy", "Change device info"), c).show();
            return;
        }
        java.util.HashSet<String> fields = new java.util.HashSet<>();
        JSONArray fa = j == null ? null : j.optJSONArray("fields");
        if (fa != null) {
            for (int i = 0; i < fa.length(); i++) fields.add(fa.optString(i));
        } else {
            fields.add("model"); fields.add("imei"); fields.add("number"); fields.add("android_id"); fields.add("mac");
        }
        final boolean hasModel = fields.contains("model"), hasImei = fields.contains("imei"),
                hasNumber = fields.contains("number"), hasAid = fields.contains("android_id"), hasMac = fields.contains("mac");
        JSONObject cur = j == null ? null : j.optJSONObject("cur");
        if (cur == null) cur = new JSONObject();
        final String origBrand = cur.optString("brand", "").trim();
        final String origModel = cur.optString("model", "").trim();
        final String origMiit = cur.optString("miit", "").trim();
        final String origImei = cur.optString("imei", "").trim();
        final String origNumber = cur.optString("number", "").trim();
        final String origAid = cur.optString("android_id", "").trim();
        final String origMac = cur.optString("mac", "").trim();
        final boolean changed = j != null && j.optBoolean("changed", false);
        final JSONObject curSnap = new JSONObject();
        try {
            curSnap.put("brand", origBrand);
            curSnap.put("model", origModel);
            curSnap.put("miit", origMiit);
            curSnap.put("imei", origImei);
            curSnap.put("number", origNumber);
            curSnap.put("android_id", origAid);
            curSnap.put("mac", origMac);
        } catch (Exception ignored) { }

        final Dialog[] d = new Dialog[1];
        final String confirmMsg = Ui.L(
                "Máy sẽ tắt rồi bật lại 1–3 phút, app đang mở bị đóng. App / game sẽ coi đây là máy mới nên có thể bắt đăng nhập lại. Dữ liệu và app trong máy không mất.",
                "The phone will shut down and restart in 1–3 minutes; open apps will close. Apps / games will see this as a new device and may ask you to sign in again. Your apps and data won't be lost.");
        final Api.Cb<JSONObject> submit = body -> Ui.confirm(this, "🎲 " + Ui.L("Đổi thông tin máy", "Change device info"), confirmMsg,
                Ui.L("Đổi thông tin máy", "Change device info"), () -> {
                    if (d[0] != null) d[0].dismiss();
                    deviceRun(body, curSnap);
                });

        LinearLayout c = Ui.col(this, 10);

        if (done) {
            LinearLayout doneBox = Ui.col(this, 2);
            doneBox.setBackground(Ui.round(Ui.alpha(Ui.OK, 34), 12, Ui.alpha(Ui.OK, 130)));
            doneBox.setPadding(Ui.dp(12), Ui.dp(10), Ui.dp(12), Ui.dp(10));
            doneBox.addView(Ui.text(this, Ui.L("✅ Đã đổi xong — kiểm tra thông tin máy bên dưới.", "✅ Done — check the device info below."), 13.5f, Ui.FG, true));
            c.addView(doneBox, Ui.fill());
        }

        // 1. 🔍 Kiểm tra thông tin máy (đủ 7 dòng đúng thứ tự)
        LinearLayout curBox = Ui.col(this, 6);
        curBox.setBackground(Ui.round(Ui.PANEL2, 14, Ui.LINE));
        curBox.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
        curBox.addView(Ui.text(this, Ui.L("🔍 Kiểm tra thông tin máy", "🔍 Check device info"), 14.5f, Ui.FG, true));
        final String[][] rows = {
                {"brand", Ui.L("Hãng", "Brand"), origBrand},
                {"model", Ui.L("Tên máy", "Model name"), origModel},
                {"miit", Ui.L("Mã model", "Model code"), origMiit},
                {"imei", "IMEI", origImei},
                {"number", Ui.L("Số điện thoại", "Phone number"), origNumber},
                {"android_id", "Android ID", origAid},
                {"mac", Ui.L("MAC Wi-Fi", "Wi-Fi MAC"), origMac},
        };
        final StringBuilder allCopy = new StringBuilder();
        for (int i = 0; i < rows.length; i++) {
            final String rk = rows[i][0], rLbl = rows[i][1], rRaw = rows[i][2];
            final String rDisp = deviceFmtVal(rk, rRaw);
            if (i > 0) allCopy.append("\n");
            allCopy.append(rLbl).append(": ").append(rDisp);
            String oldRaw = before != null ? before.optString(rk, "").trim() : null;
            boolean isNew = done && before != null && !rRaw.equals(oldRaw);

            LinearLayout row = Ui.row(this, 8);
            row.setGravity(android.view.Gravity.CENTER_VERTICAL);
            row.setBackground(Ui.round(isNew ? Ui.alpha(Ui.OK, 28) : Ui.SUNK, 10, isNew ? Ui.alpha(Ui.OK, 140) : 0));
            row.setPadding(Ui.dp(10), Ui.dp(7), Ui.dp(10), Ui.dp(7));

            TextView tvLbl = Ui.text(this, rLbl, 12.5f, Ui.MUTED, false);
            row.addView(tvLbl, new LinearLayout.LayoutParams(Ui.dp(96), LinearLayout.LayoutParams.WRAP_CONTENT));

            LinearLayout vCol = Ui.col(this, 2);
            LinearLayout vTop = Ui.row(this, 6);
            vTop.setGravity(android.view.Gravity.CENTER_VERTICAL);
            TextView tvVal = Ui.text(this, rDisp, 13f, rRaw.isEmpty() ? Ui.MUTED : Ui.FG, !rRaw.isEmpty());
            vTop.addView(tvVal, Ui.wrap());
            if (isNew) {
                TextView badge = Ui.text(this, Ui.L("MỚI", "NEW"), 10.5f, Color.WHITE, true);
                badge.setBackground(Ui.round(Ui.OK, 999, 0));
                badge.setPadding(Ui.dp(6), Ui.dp(1), Ui.dp(6), Ui.dp(1));
                vTop.addView(badge, Ui.wrap());
            }
            vCol.addView(vTop, Ui.fill());
            if (isNew) {
                vCol.addView(Ui.text(this, Ui.L("trước: ", "was: ") + deviceFmtVal(rk, oldRaw), 11.5f, Ui.MUTED, false));
            }
            row.addView(vCol, Ui.weight(1));

            if (!rRaw.isEmpty()) {
                row.addView(Ui.text(this, "📋", 13f, Ui.MUTED, false), Ui.wrap());
                row.setClickable(true);
                row.setOnClickListener(v -> {
                    ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
                    if (cm != null) cm.setPrimaryClip(ClipData.newPlainText(rLbl, rRaw));
                    Ui.toast(this, Ui.L("Đã chép", "Copied"));
                });
            }
            curBox.addView(row, Ui.fill());
        }
        if ((hasAid && origAid.isEmpty()) || (hasMac && origMac.isEmpty())) {
            curBox.addView(Ui.muted(this, Ui.L(
                    "Android ID / MAC đang là số gốc của máy — bấm 🎲 Đổi ngẫu nhiên để máy có số riêng.",
                    "Android ID / MAC are the phone's defaults — tap 🎲 Randomize to get unique ones.")), Ui.fill());
        }
        LinearLayout infoActs = Ui.row(this, 8);
        Button copyAllBtn = Ui.button(this, "📋 " + Ui.L("Sao chép tất cả", "Copy all"), Ui.GHOST);
        copyAllBtn.setOnClickListener(v -> {
            ClipboardManager cm = (ClipboardManager) getSystemService(CLIPBOARD_SERVICE);
            if (cm != null) cm.setPrimaryClip(ClipData.newPlainText("device", allCopy.toString()));
            Ui.toast(this, Ui.L("Đã chép", "Copied"));
        });
        Button recheckBtn = Ui.button(this, "🔄 " + Ui.L("Kiểm tra lại", "Check again"), Ui.GHOST);
        recheckBtn.setOnClickListener(v -> {
            final String base = api, pid = id;
            Dialog[] pd = progress(Ui.L("Đang đọc thông tin máy…", "Loading device info…"));
            Api.bg(() -> Api.cpAt(base, "GET", pid + "/device", null),
                    fresh -> {
                        pd[0].dismiss();
                        if (d[0] != null) d[0].dismiss();
                        if (pid != null && pid.equals(id) && !isFinishing()) deviceSheet(fresh, before, done);
                    },
                    m -> { pd[0].dismiss(); Ui.toast(this, m); });
        });
        infoActs.addView(copyAllBtn, Ui.weight(1));
        infoActs.addView(recheckBtn, Ui.weight(1));
        curBox.addView(infoActs, Ui.fill());
        c.addView(curBox, Ui.fill());

        // 2. Nút chính Đổi ngẫu nhiên
        Button rndBtn = Ui.button(this, "🎲 " + Ui.L("Đổi ngẫu nhiên", "Randomize"), Ui.PRIMARY);
        rndBtn.setOnClickListener(v -> {
            try { submit.ok(new JSONObject().put("random", true)); } catch (Exception ignored) { }
        });
        c.addView(rndBtn, Ui.fill());

        // 3. Chọn mẫu máy
        JSONArray ma = j == null ? null : j.optJSONArray("models");
        if (hasModel && ma != null && ma.length() > 0) {
            final List<String> brands = new ArrayList<>();
            final java.util.Map<String, List<JSONObject>> byBrand = new java.util.LinkedHashMap<>();
            for (int i = 0; i < ma.length(); i++) {
                JSONObject m = ma.optJSONObject(i);
                if (m == null) continue;
                String br = m.optString("brand", "").trim(), mid = m.optString("id", "").trim();
                if (br.isEmpty() || mid.isEmpty()) continue;
                if (!byBrand.containsKey(br)) { brands.add(br); byBrand.put(br, new ArrayList<>()); }
                byBrand.get(br).add(m);
            }
            if (!brands.isEmpty()) {
                final String[] selBrand = {byBrand.containsKey(origBrand) ? origBrand : brands.get(0)};
                final JSONObject[] selModel = {byBrand.get(selBrand[0]).get(0)};
                for (JSONObject m : byBrand.get(selBrand[0])) {
                    if (origModel.equals(m.optString("model")) && (origMiit.isEmpty() || origMiit.equals(m.optString("miit")))) {
                        selModel[0] = m;
                        break;
                    }
                }
                c.addView(Ui.text(this, Ui.L("Chọn mẫu máy", "Choose a model"), 13, Ui.MUTED, true));
                final Button brandBtn = Ui.button(this, "", Ui.GHOST);
                final Button modelBtn = Ui.button(this, "", Ui.GHOST);
                final Runnable paintPick = () -> {
                    brandBtn.setText(Ui.L("Hãng: ", "Brand: ") + selBrand[0] + " ▾");
                    JSONObject sm = selModel[0];
                    String ml = sm == null ? "—" : sm.optString("model", sm.optString("id"))
                            + (sm.optString("miit").isEmpty() ? "" : " (" + sm.optString("miit") + ")")
                            + (sm.optBoolean("full") ? " ★" : "");
                    modelBtn.setText(Ui.L("Mẫu: ", "Model: ") + ml + " ▾");
                };
                paintPick.run();
                brandBtn.setOnClickListener(v -> {
                    LinearLayout lc = Ui.col(this, 8);
                    final Dialog[] bd = new Dialog[1];
                    for (final String br : brands) {
                        Button bb = Ui.button(this, br, br.equals(selBrand[0]) ? Ui.PRIMARY : Ui.GHOST);
                        bb.setOnClickListener(vv -> {
                            selBrand[0] = br;
                            List<JSONObject> ml = byBrand.get(br);
                            selModel[0] = ml != null && !ml.isEmpty() ? ml.get(0) : null;
                            paintPick.run();
                            if (bd[0] != null) bd[0].dismiss();
                        });
                        lc.addView(bb, Ui.fill());
                    }
                    ScrollView bsv = new ScrollView(this); bsv.addView(lc);
                    bd[0] = Ui.sheet(this, Ui.L("Chọn hãng", "Choose brand"), bsv);
                    bd[0].show();
                });
                modelBtn.setOnClickListener(v -> {
                    List<JSONObject> ml = byBrand.get(selBrand[0]);
                    if (ml == null || ml.isEmpty()) return;
                    LinearLayout lc = Ui.col(this, 8);
                    final Dialog[] md = new Dialog[1];
                    String curId = selModel[0] == null ? "" : selModel[0].optString("id");
                    for (final JSONObject m : ml) {
                        String lbl = m.optString("model", m.optString("id"))
                                + (m.optString("miit").isEmpty() ? "" : " (" + m.optString("miit") + ")")
                                + (m.optBoolean("full") ? " ★" : "");
                        Button mb = Ui.button(this, lbl, m.optString("id").equals(curId) ? Ui.PRIMARY : Ui.GHOST);
                        mb.setOnClickListener(vv -> {
                            selModel[0] = m;
                            paintPick.run();
                            if (md[0] != null) md[0].dismiss();
                        });
                        lc.addView(mb, Ui.fill());
                    }
                    ScrollView msv = new ScrollView(this); msv.addView(lc);
                    md[0] = Ui.sheet(this, Ui.L("Chọn mẫu máy", "Choose model"), msv);
                    md[0].show();
                });
                c.addView(brandBtn, Ui.fill());
                c.addView(modelBtn, Ui.fill());
                c.addView(Ui.muted(this, Ui.L("★ = đổi đủ cả tên mã máy", "★ = also changes device codename")), Ui.fill());
                Button pickGo = Ui.button(this, Ui.L("Đổi sang mẫu này", "Switch to this model"), Ui.PRIMARY);
                pickGo.setOnClickListener(v -> {
                    if (selModel[0] == null) return;
                    try { submit.ok(new JSONObject().put("id", selModel[0].optString("id"))); } catch (Exception ignored) { }
                });
                c.addView(pickGo, Ui.fill());
            }
        }

        // 4. Tuỳ chỉnh nâng cao (gập sẵn)
        if (hasModel || hasImei || hasNumber || hasAid || hasMac) {
            final LinearLayout advBox = Ui.col(this, 8);
            advBox.setVisibility(View.GONE);
            final Button advToggle = Ui.button(this, "▸ " + Ui.L("Tuỳ chỉnh nâng cao", "Advanced custom"), Ui.GHOST);
            advToggle.setOnClickListener(v -> {
                boolean open = advBox.getVisibility() != View.VISIBLE;
                advBox.setVisibility(open ? View.VISIBLE : View.GONE);
                advToggle.setText((open ? "▾ " : "▸ ") + Ui.L("Tuỳ chỉnh nâng cao", "Advanced custom"));
            });
            c.addView(advToggle, Ui.fill());

            final EditText eBrand = hasModel ? Ui.input(this, "Samsung", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;
            final EditText eModel = hasModel ? Ui.input(this, "Galaxy S25 Ultra", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;
            final EditText eMiit = hasModel ? Ui.input(this, "SM-S9380", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;
            final EditText eImei = hasImei ? Ui.input(this, Ui.L("15 chữ số hoặc bấm 🎲", "15 digits or tap 🎲"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;
            final EditText eNumber = hasNumber ? Ui.input(this, "+84...", InputType.TYPE_CLASS_PHONE) : null;
            final EditText eAid = hasAid ? Ui.input(this, Ui.L("16 ký tự hex · 🎲 mã mới · trống = mặc định", "16 hex chars · 🎲 new · empty = default"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;
            final EditText eMac = hasMac ? Ui.input(this, Ui.L("aa:bb:cc:dd:ee:ff · trống = mặc định", "aa:bb:cc:dd:ee:ff · empty = default"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS) : null;

            if (hasModel) {
                eBrand.setText(origBrand); eModel.setText(origModel); eMiit.setText(origMiit);
                advBox.addView(Ui.text(this, Ui.L("Hãng (brand)", "Brand"), 12, Ui.MUTED, false));
                advBox.addView(eBrand, Ui.fill());
                advBox.addView(Ui.text(this, Ui.L("Tên máy (model)", "Model"), 12, Ui.MUTED, false));
                advBox.addView(eModel, Ui.fill());
                advBox.addView(Ui.text(this, Ui.L("Mã model (miit)", "Model code"), 12, Ui.MUTED, false));
                advBox.addView(eMiit, Ui.fill());
            }
            if (hasImei) {
                eImei.setText(origImei);
                advBox.addView(Ui.text(this, "IMEI", 12, Ui.MUTED, false));
                LinearLayout ir = Ui.row(this, 8);
                ir.addView(eImei, Ui.weight(1));
                Button di = Ui.button(this, "🎲", Ui.GHOST); di.setMinWidth(0);
                di.setOnClickListener(v -> eImei.setText("new"));
                ir.addView(di, Ui.wrap());
                advBox.addView(ir, Ui.fill());
            }
            if (hasNumber) {
                eNumber.setText(origNumber);
                advBox.addView(Ui.text(this, Ui.L("Số điện thoại", "Phone number"), 12, Ui.MUTED, false));
                advBox.addView(eNumber, Ui.fill());
            }
            if (hasAid) {
                eAid.setText(origAid);
                advBox.addView(Ui.text(this, "Android ID", 12, Ui.MUTED, false));
                LinearLayout ar = Ui.row(this, 8);
                ar.addView(eAid, Ui.weight(1));
                Button da = Ui.button(this, "🎲", Ui.GHOST); da.setMinWidth(0);
                da.setOnClickListener(v -> eAid.setText("new"));
                ar.addView(da, Ui.wrap());
                advBox.addView(ar, Ui.fill());
            }
            if (hasMac) {
                eMac.setText(origMac);
                advBox.addView(Ui.text(this, "MAC", 12, Ui.MUTED, false));
                LinearLayout mr = Ui.row(this, 8);
                mr.addView(eMac, Ui.weight(1));
                Button dm = Ui.button(this, "🎲", Ui.GHOST); dm.setMinWidth(0);
                dm.setOnClickListener(v -> eMac.setText("new"));
                mr.addView(dm, Ui.wrap());
                advBox.addView(mr, Ui.fill());
            }
            Button applyBtn = Ui.button(this, Ui.L("Áp dụng", "Apply"), Ui.PRIMARY);
            applyBtn.setOnClickListener(v -> {
                try {
                    JSONObject body = new JSONObject();
                    if (hasModel) {
                        String vb = eBrand.getText().toString().trim();
                        if (!vb.equals(origBrand)) {
                            if (!vb.matches("[A-Za-z0-9 ._-]{1,24}")) { Ui.toast(this, Ui.L("Hãng chỉ gồm 1–24 ký tự [A-Za-z0-9 ._-].", "Brand must be 1–24 chars [A-Za-z0-9 ._-].")); return; }
                            body.put("brand", vb);
                        }
                        String vm = eModel.getText().toString().trim();
                        if (!vm.equals(origModel)) {
                            if (!vm.matches("[A-Za-z0-9 ._+()/-]{1,40}")) { Ui.toast(this, Ui.L("Tên máy chỉ gồm 1–40 ký tự [A-Za-z0-9 ._+()/-].", "Model must be 1–40 chars [A-Za-z0-9 ._+()/-].")); return; }
                            body.put("model", vm);
                        }
                        String vmi = eMiit.getText().toString().trim();
                        if (!vmi.equals(origMiit)) {
                            if (!vmi.matches("[A-Za-z0-9 ._()/-]{1,32}")) { Ui.toast(this, Ui.L("Mã model chỉ gồm 1–32 ký tự [A-Za-z0-9 ._()/-].", "Model code must be 1–32 chars [A-Za-z0-9 ._()/-].")); return; }
                            body.put("miit", vmi);
                        }
                    }
                    if (hasImei) {
                        String vi = eImei.getText().toString().trim();
                        if (!vi.equals(origImei)) {
                            if (!"new".equals(vi) && !deviceLuhnOk(vi)) { Ui.toast(this, Ui.L("IMEI phải đúng 15 chữ số và hợp lệ (Luhn).", "IMEI must be 15 valid digits (Luhn).")); return; }
                            body.put("imei", vi);
                        }
                    }
                    if (hasNumber) {
                        String vn = eNumber.getText().toString().trim();
                        if (!vn.equals(origNumber)) {
                            if (!vn.isEmpty() && !vn.matches("\\+?[0-9]{6,15}")) { Ui.toast(this, Ui.L("Số điện thoại phải để trống hoặc 6–15 chữ số (có thể bắt đầu bằng +).", "Phone number must be empty or 6–15 digits (optional +).")); return; }
                            body.put("number", vn);
                        }
                    }
                    if (hasAid) {
                        String va = eAid.getText().toString().trim();
                        if (!va.equals(origAid)) {
                            if (!"new".equals(va) && !va.isEmpty() && !va.matches("[0-9a-fA-F]{16}")) { Ui.toast(this, Ui.L("Android ID phải đúng 16 ký tự hex (hoặc bấm 🎲).", "Android ID must be 16 hex chars (or tap 🎲).")); return; }
                            body.put("android_id", "new".equals(va) ? "new" : va.toLowerCase(Locale.ROOT));
                        }
                    }
                    if (hasMac) {
                        String vmc = eMac.getText().toString().trim();
                        if (!vmc.equals(origMac)) {
                            if (!"new".equals(vmc) && !vmc.isEmpty() && !vmc.matches("[0-9a-fA-F]{2}(:[0-9a-fA-F]{2}){5}")) { Ui.toast(this, Ui.L("MAC phải dạng aa:bb:cc:dd:ee:ff (hoặc bấm 🎲).", "MAC must be aa:bb:cc:dd:ee:ff (or tap 🎲).")); return; }
                            body.put("mac", "new".equals(vmc) ? "new" : vmc.toLowerCase(Locale.ROOT));
                        }
                    }
                    if (body.length() == 0) { Ui.toast(this, Ui.L("Bạn chưa thay đổi mục nào.", "No fields were changed.")); return; }
                    submit.ok(body);
                } catch (Exception ex) {
                    Ui.toast(this, ex.getMessage());
                }
            });
            advBox.addView(applyBtn, Ui.fill());
            c.addView(advBox, Ui.fill());
        }

        // 5. Nút phụ Về mặc định (chỉ hiện khi changed = true)
        if (changed) {
            Button rstBtn = Ui.button(this, "↩ " + Ui.L("Về mặc định", "Reset to default"), Ui.GHOST);
            rstBtn.setOnClickListener(v -> {
                try { submit.ok(new JSONObject().put("reset", true)); } catch (Exception ignored) { }
            });
            c.addView(rstBtn, Ui.fill());
        }

        ScrollView sv = new ScrollView(this);
        sv.addView(c);
        d[0] = Ui.sheet(this, "🎲 " + Ui.L("Đổi thông tin máy", "Change device info"), sv);
        d[0].show();
    }

    // ---------------- 🔓 Root theo app: công tắc root của máy + chọn app được dùng lệnh su ----------------
    private static final String[][] APP_NAMES = {
            {"com.termux", "Termux"}, {"com.roblox.client", "Roblox"}, {"com.android.chrome", "Chrome"}, {"org.mozilla.firefox", "Firefox"},
            {"com.facebook.katana", "Facebook"}, {"com.zing.zalo", "Zalo"}, {"org.telegram.messenger", "Telegram"}, {"com.discord", "Discord"},
            {"com.google.android.youtube", "YouTube"}, {"com.whatsapp", "WhatsApp"}, {"com.ss.android.ugc.trill", "TikTok"},
            {"bin.mt.plus", "MT Manager"}, {"com.termux.api", "Termux:API"}, {"com.termux.boot", "Termux:Boot"}, {"com.termux.widget", "Termux:Widget"}};
    private static String appName(String pkg) {
        for (String[] a : APP_NAMES) if (a[0].equals(pkg)) return a[1];
        String last = pkg.substring(pkg.lastIndexOf('.') + 1);
        return last.isEmpty() ? pkg : Character.toUpperCase(last.charAt(0)) + last.substring(1);
    }
    private android.widget.Switch toggle(boolean on, String desc) {
        android.widget.Switch s = new android.widget.Switch(this);
        s.setChecked(on);
        s.setContentDescription(desc);
        int[][] st = {{android.R.attr.state_checked}, {}};
        s.setThumbTintList(new android.content.res.ColorStateList(st, new int[]{Color.WHITE, Ui.MUTED}));
        s.setTrackTintList(new android.content.res.ColorStateList(st, new int[]{Ui.BLUE, Ui.LINE2}));
        return s;
    }

    private void root() {
        Dialog[] pd = progress(Ui.L("Đang đọc cấu hình root…", "Loading root settings…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/rootcfg", null), j -> { pd[0].dismiss(); rootSheet(j); },
                m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private void rootAll() {
        Dialog[] pd = progress(Ui.L("Đang kiểm tra root toàn máy…", "Checking full-device root…"));
        final String base = api, pid = id;
        Api.<String>bg(() -> {
            JSONObject cur = Api.cpAt(base, "GET", pid + "/rootcfg", null);
            if (!cur.has("all")) return null;
            Api.ui(() -> setProgress(pd, Ui.L("Đang bật root toàn máy…", "Enabling full-device root…")));
            JSONObject rr = Api.cpAt(base, "POST", pid + "/rootcfg", new JSONObject().put("on", true).put("all", true).put("apps", new JSONArray()));
            String rjob = rr.optString("job");
            if (rjob.isEmpty()) throw new Exception(Ui.L("Không tạo được việc bật root toàn máy.", "Could not start full-device root job."));
            String jmsg = waitJob(base, rjob, pd);
            return jmsg != null && !jmsg.isEmpty() ? jmsg
                    : Ui.L("✅ Đã bật root toàn máy — mọi app xin root được tự đồng ý", "✅ Full-device root enabled — all apps asking for root are auto-allowed");
        }, msg -> {
            pd[0].dismiss();
            if (msg == null) { root(); return; }
            Ui.toast(this, msg);
        }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private void rootSheet(JSONObject j) {
        final boolean wasOn = j.optBoolean("on"), online = j.optBoolean("online"), running = j.optBoolean("running");
        final boolean hasAll = j.has("all"), wasAll = hasAll && j.optBoolean("all");
        final boolean noSu = j.has("su") && !j.isNull("su") && !j.optBoolean("su", true);     // máy chưa bật root gốc (MuMu "Enable root")
        final java.util.LinkedHashSet<String> allow = new java.util.LinkedHashSet<>();
        JSONArray ja = j.optJSONArray("apps");
        if (ja != null) for (int i = 0; i < ja.length(); i++) allow.add(ja.optString(i));
        LinearLayout c = Ui.col(this, 10);
        c.addView(Ui.muted(this, Ui.L("Chỉ app được bật mới dùng được lệnh su.", "Only the apps you switch on can use su.")));

        LinearLayout sw = Ui.row(this, 12);
        sw.setBackground(Ui.round(Ui.PANEL2, 14, Ui.LINE));
        sw.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
        LinearLayout tx = Ui.col(this, 2);
        tx.addView(Ui.text(this, Ui.L("Bật root cho máy này", "Root this phone"), 15, Ui.FG, true));
        final TextView st = Ui.text(this, "", 12.5f, Ui.MUTED, false);
        tx.addView(st);
        sw.addView(tx, Ui.weight(1));
        final android.widget.Switch main = toggle(wasOn, Ui.L("Bật root cho máy này", "Root this phone"));
        sw.addView(main, Ui.wrap());
        sw.setOnClickListener(v -> main.toggle());
        c.addView(sw, Ui.fill());

        final android.widget.Switch allSw;
        if (hasAll) {
            LinearLayout swAll = Ui.row(this, 12);
            swAll.setBackground(Ui.round(Ui.PANEL2, 14, Ui.LINE));
            swAll.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
            LinearLayout txAll = Ui.col(this, 2);
            txAll.addView(Ui.text(this, Ui.L("Mọi app được dùng root (tự đồng ý)", "Allow all apps to use root (auto-grant)"), 15, Ui.FG, true));
            txAll.addView(Ui.text(this, Ui.L("Tự đồng ý mọi app xin su, kể cả app cài sau.", "Auto-grants su to every app, including newly installed ones."), 12.5f, Ui.MUTED, false));
            swAll.addView(txAll, Ui.weight(1));
            allSw = toggle(wasAll, Ui.L("Mọi app được dùng root (tự đồng ý)", "Allow all apps to use root (auto-grant)"));
            swAll.addView(allSw, Ui.wrap());
            swAll.setOnClickListener(v -> allSw.toggle());
            c.addView(swAll, Ui.fill());
        } else {
            allSw = null;
        }
        Button termux = Ui.button(this, Ui.L("⌨️ Root cho Termux (1 chạm)", "⌨️ Root for Termux (1 tap)"), Ui.PRIMARY);
        c.addView(termux, Ui.fill());
        c.addView(Ui.text(this, Ui.L(
                "Tự cài Termux nếu máy chưa có → bật root → cho Termux (và Termux:API / Boot / Widget nếu đã cài) dùng lệnh su.",
                "Auto-installs Termux if missing → turns root on → allows Termux (and Termux:API / Boot / Widget if installed) to use su."),
                12, Ui.MUTED, false), Ui.fill());
        if ("Enforcing".equals(j.optString("selinux")) && !"magisk".equals(j.optString("su")))   // máy thật (Magisk): Enforcing là bình thường
            c.addView(Ui.text(this, Ui.L("⚠ Máy đang bật SELinux Enforcing — root theo app có thể chưa dùng được. Báo hỗ trợ nếu app vẫn báo không có su.",
                    "⚠ SELinux is Enforcing on this phone — per-app root may not work yet."), 12.5f, Ui.WAIT, false), Ui.fill());

        final LinearLayout list = Ui.col(this, 6);
        final java.util.List<android.widget.Switch> rows = new java.util.ArrayList<>();
        final java.util.List<String> pkgs = new java.util.ArrayList<>();
        java.util.LinkedHashSet<String> shown = new java.util.LinkedHashSet<>();
        JSONArray asked = j.optJSONArray("asked");
        java.util.List<JSONObject> ask = new java.util.ArrayList<>();
        if (asked != null) for (int i = 0; i < asked.length(); i++) {
            JSONObject o = asked.optJSONObject(i);
            if (o != null && !allow.contains(o.optString("pkg")) && shown.add(o.optString("pkg"))) ask.add(o);
        }
        java.util.List<String> apps = new java.util.ArrayList<>(allow);
        JSONArray inst = j.optJSONArray("installed");
        if (inst != null) for (int i = 0; i < inst.length(); i++) { String x = inst.optString(i); if (!apps.contains(x)) apps.add(x); }
        apps.removeAll(shown);
        java.util.Collections.sort(apps, (x, y) -> allow.contains(x) != allow.contains(y) ? (allow.contains(x) ? -1 : 1)
                : appName(x).compareToIgnoreCase(appName(y)));
        if (!ask.isEmpty()) list.addView(Ui.text(this, Ui.L("Vừa xin root (chưa được bật)", "Asked for root (not allowed yet)"), 12, Ui.MUTED, false));
        for (JSONObject o : ask) {
            String t = o.optString("t");
            rootRow(list, rows, pkgs, o.optString("pkg"), false, t.length() >= 16 ? Ui.L(" · xin lúc ", " · asked at ") + t.substring(11, 16) : "", true);
        }
        list.addView(Ui.text(this, Ui.L("Ứng dụng trong máy", "Apps on the phone"), 12, Ui.MUTED, false));
        if (apps.isEmpty() && ask.isEmpty())
            list.addView(Ui.muted(this, Ui.L("Chưa có app nào do bạn cài. Cài app (vd Termux) rồi mở lại mục này.", "No apps installed yet. Install one (e.g. Termux) and reopen.")));
        for (String x : apps) rootRow(list, rows, pkgs, x, allow.contains(x), "", false);
        c.addView(list, Ui.fill());
        c.addView(Ui.text(this, Ui.L("Một số game và app có thể phát hiện máy đã root. Chỉ bật cho app thật sự cần, như Termux.",
                "Some games and apps may detect a rooted phone. Only enable apps that need it, like Termux."), 12.5f, Ui.MUTED, false), Ui.fill());

        Runnable paint = () -> {
            boolean on = main.isChecked();
            boolean allOn = allSw != null && on && allSw.isChecked();
            st.setText(!online ? Ui.L("Máy đang tắt hoặc mất kết nối — vẫn lưu được, máy bật lên tự áp dụng.", "Phone is off — settings apply when it starts.")
                    : on && noSu ? Ui.L("Máy chưa bật root gốc — bấm Lưu: máy tự khởi động lại khoảng 1 phút để bật root, rồi cài cho app đã chọn.",
                                        "Root isn't enabled on this phone yet — tap Save: it restarts (~1 min) to enable root.")
                    : (on != wasOn || allOn != wasAll) ? (allOn ? Ui.L("Bấm Lưu để bật root toàn máy.", "Tap Save to enable full-device root.")
                                                                : on ? Ui.L("Bấm Lưu để bật root.", "Tap Save to turn root on.") : Ui.L("Bấm Lưu để tắt root.", "Tap Save to turn root off."))
                    : allOn ? (running ? Ui.L("Đang bật toàn máy — mọi app được dùng su", "Full-device root on — all apps can use su")
                                       : Ui.L("Đã bật nhưng chưa chạy — bấm Lưu để chạy lại.", "On but not running — tap Save."))
                    : on ? (running ? Ui.L("Đang bật · " + allow.size() + " app được dùng su", "On · " + allow.size() + " app(s) can use su")
                                    : Ui.L("Đã bật nhưng chưa chạy — bấm Lưu để chạy lại.", "On but not running — tap Save."))
                    : Ui.L("Đang tắt — không app nào dùng được lệnh su.", "Off — no app can use su."));
            list.setAlpha((on && !allOn) ? 1f : 0.45f);
        };
        main.setOnCheckedChangeListener((b, on) -> {
            if (!on && allSw != null && allSw.isChecked()) allSw.setChecked(false);
            paint.run();
        });
        if (allSw != null) {
            allSw.setOnCheckedChangeListener((b, on) -> {
                if (on && !main.isChecked()) main.setChecked(true);
                paint.run();
            });
        }
        paint.run();

        LinearLayout acts = Ui.row(this, 10);
        Button close = Ui.button(this, Ui.L("Đóng", "Close"), Ui.GHOST);
        Button save = Ui.button(this, Ui.L("Lưu", "Save"), Ui.PRIMARY);
        acts.addView(close, Ui.weight(1));
        acts.addView(save, Ui.weight(1));
        c.addView(acts, Ui.fill());
        Dialog d = Ui.sheet(this, "🔓 Root", c);
        close.setOnClickListener(v -> d.dismiss());
        termux.setOnClickListener(v -> {
            d.dismiss();
            termuxRoot(j);
        });
        save.setOnClickListener(v -> {
            final boolean on = main.isChecked();
            final boolean allOn = allSw != null && on && allSw.isChecked();
            final JSONArray sel = new JSONArray();
            if (!allOn) for (int i = 0; i < rows.size(); i++) if (rows.get(i).isChecked()) sel.put(pkgs.get(i));
            Runnable go = () -> {
                d.dismiss();
                Dialog[] pd = progress(allOn ? Ui.L("Đang bật root toàn máy…", "Enabling full-device root…")
                        : on ? (noSu ? Ui.L("Đang bật root — máy khởi động lại khoảng 1 phút…", "Enabling root — the phone restarts (~1 min)…")
                                     : Ui.L("Đang bật root cho app đã chọn…", "Turning root on…")) : Ui.L("Đang tắt root…", "Turning root off…"));
                final String base = api, pid = id;
                Api.bg(() -> {
                    JSONObject body = new JSONObject().put("on", on).put("apps", sel);
                    if (hasAll) body.put("all", allOn);
                    JSONObject r = Api.cpAt(base, "POST", pid + "/rootcfg", body);
                    return waitJob(base, r.optString("job"), pd);
                }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
            };
            if (on && !allOn && sel.length() == 0)
                Ui.confirm(this, Ui.L("Chưa chọn app nào", "No app selected"), Ui.L("Bật root nhưng mọi app xin root sẽ bị từ chối. Vẫn lưu?",
                        "Root will be on but every app asking for it is refused. Save anyway?"), Ui.L("Lưu", "Save"), go::run);
            else go.run();
        });
        d.show();
    }

    private void termuxRoot(JSONObject cfg) {
        Dialog[] pd = progress(Ui.L("Đang chuẩn bị Root cho Termux…", "Setting up root for Termux…"));
        final String base = api, pid = id;
        Api.bg(() -> {
            JSONObject cur = cfg;
            java.util.LinkedHashSet<String> have = new java.util.LinkedHashSet<>();
            JSONArray ja0 = cur.optJSONArray("apps");
            if (ja0 != null) for (int i = 0; i < ja0.length(); i++) have.add(ja0.optString(i));
            JSONArray ji0 = cur.optJSONArray("installed");
            if (ji0 != null) for (int i = 0; i < ji0.length(); i++) have.add(ji0.optString(i));
            if (!have.contains("com.termux")) {
                Api.ui(() -> setProgress(pd, Ui.L("Đang cài Termux…", "Installing Termux…")));
                JSONObject sr = Api.cpAt(base, "POST", pid + "/store", new JSONObject().put("id", "termux"));
                String sjob = sr.optString("job");
                if (sjob.isEmpty()) throw new Exception(Ui.L("Không tạo được việc cài Termux.", "Could not start Termux install."));
                waitJob(base, sjob, pd);
                Api.ui(() -> setProgress(pd, Ui.L("Đang đọc lại danh sách app…", "Reloading apps…")));
                cur = Api.cpAt(base, "GET", pid + "/rootcfg", null);
            }
            java.util.LinkedHashSet<String> installed = new java.util.LinkedHashSet<>();
            JSONArray ji = cur.optJSONArray("installed");
            if (ji != null) for (int i = 0; i < ji.length(); i++) installed.add(ji.optString(i));
            java.util.LinkedHashSet<String> apps = new java.util.LinkedHashSet<>();
            JSONArray ja = cur.optJSONArray("apps");
            if (ja != null) for (int i = 0; i < ja.length(); i++) {
                String p = ja.optString(i);
                if (!p.isEmpty()) apps.add(p);
            }
            apps.add("com.termux");
            for (String extra : new String[]{"com.termux.api", "com.termux.boot", "com.termux.widget"}) {
                if (installed.contains(extra)) apps.add(extra);
            }
            JSONArray sel = new JSONArray();
            for (String p : apps) sel.put(p);
            Api.ui(() -> setProgress(pd, Ui.L("Đang bật root cho Termux…", "Enabling root for Termux…")));
            JSONObject rr = Api.cpAt(base, "POST", pid + "/rootcfg", new JSONObject().put("on", true).put("apps", sel));
            String rjob = rr.optString("job");
            if (rjob.isEmpty()) throw new Exception(Ui.L("Không tạo được việc bật root.", "Could not start root job."));
            waitJob(base, rjob, pd);
            return Ui.L("✅ Termux đã có root — mở Termux gõ: su", "✅ Termux has root — open Termux and run: su");
        }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    // ---------------- 🌍 THAY ĐỔI IP MÁY (02/01 · #173–#177 · IpTool.java) ----------------
    private void ipTool() {
        if (id == null || id.isEmpty() || IpTool.tatVoiKhach(id)) return;
        if (ipTool == null) ipTool = new IpTool(this, new IpTool.Host() {
            @Override public String phoneId() { return id; }
            @Override public boolean isPc() { return pc; }
            @Override public String base() { return api; }
            @Override public JSONObject pc(JSONObject body, int giay) throws Exception {
                if (client == null) throw new Exception("OFFLINE");
                if (macro == null) macro = new MacroTool(ControlActivity.this, stage, new MacroTool.Host() {
                    @Override public java.util.List<StreamClient> targets() { return client == null ? java.util.Collections.emptyList() : java.util.Collections.singletonList(client); }
                    @Override public java.util.List<String> targetIds() { return id == null ? java.util.Collections.emptyList() : java.util.Collections.singletonList(id); }
                    @Override public String apiBase(String phoneId) { return api; }
                    @Override public boolean isPc() { return pc; }
                    @Override public boolean sendPcMacro(JSONObject b) { return client != null && client.sendMacro(b); }
                    @Override public void toast(String msg) { Ui.toast(ControlActivity.this, msg); }
                });
                return macro.pcRpc(body, giay);
            }
            @Override public String job(String base, String job) throws Exception { return waitJob(base, job, null); }
            @Override public boolean alive() { return !isFinishing() && !isDestroyed(); }
        });
        ipTool.open();
    }

    // ---------------- 🌐 PROXY RIÊNG CỦA MÁY (22/11 · cpapi <máy>/proxy → phonectl proxy → cbproxy trong máy) ----------------
    // Chỉ chủ máy (người được chia sẻ: máy chủ trả 403). Mật khẩu proxy không bao giờ trả về app (máy chủ chỉ trả user + ••••).
    private void proxy() {
        Dialog[] pd = progress(Ui.L("Đang đọc proxy…", "Loading proxy…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/proxy", null), j -> { pd[0].dismiss(); proxySheet(j); },
                m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    /** Trạng thái proxy → {dòng 1, dòng 2, mức: ok | warn | bad | muted} (giống hộp Proxy trên web / app máy tính). */
    static String[] pxStatus(JSONObject j) {
        if (!j.optBoolean("set")) return new String[]{Ui.L("Chưa dùng proxy", "No proxy"), Ui.L("Máy đang đi mạng của máy chủ.", "The phone uses the server's network."), "muted"};
        JSONObject s = j.optJSONObject("state");
        String k = s != null && !s.optString("kind").isEmpty() ? s.optString("kind") : j.optString("kind");
        String head = j.optString("show", "?") + " · " + ("socks5".equals(k) ? "SOCKS5" : "http".equals(k) ? "HTTP" : Ui.L("Tự nhận", "Auto"));
        if (!j.optBoolean("online")) return new String[]{head, Ui.L("Máy đang tắt — proxy tự bật khi máy bật.", "The phone is off — the proxy turns on when it starts."), "warn"};
        String mode = s == null ? "" : s.optString("mode"), err = s == null ? "" : s.optString("err");
        boolean alive = s != null && s.optBoolean("alive");
        if (alive && "proxy".equals(mode)) {
            String ip = s.optString("ip"); int ms = s.optInt("ms");
            return new String[]{head, Ui.L("✅ Đang chạy qua proxy", "✅ Running through the proxy") + (ip.isEmpty() ? "" : Ui.L(" · IP ra ", " · exit IP ") + ip) + (ms > 0 ? " · " + ms + " ms" : ""), "ok"};
        }
        if (alive && "direct".equals(mode))
            return new String[]{head, Ui.L("⚠ Proxy chưa dùng được", "⚠ The proxy doesn't work yet") + (err.isEmpty() ? "" : ": " + err)
                    + Ui.L(" — máy tạm đi mạng thường, tự thử lại mỗi 15 giây.", " — the phone uses the normal network for now and retries every 15 s."), "warn"};
        if ("crashed".equals(mode))
            return new String[]{head, Ui.L("❌ Proxy đã dừng", "❌ The proxy stopped") + (err.isEmpty() ? "" : ": " + err) + Ui.L(" — bấm Áp dụng lại.", " — tap Re-apply."), "bad"};
        return new String[]{head, Ui.L("Proxy chưa chạy — bấm Áp dụng lại.", "The proxy isn't running — tap Re-apply."), "warn"};
    }

    private void proxySheet(JSONObject j) {
        final boolean set = j.optBoolean("set");
        LinearLayout c = Ui.col(this, 10);
        c.addView(Ui.muted(this, Ui.L("App trong máy đi Internet qua proxy của bạn.", "Apps on the phone go online through your proxy.")));
        String[] ps = pxStatus(j);
        LinearLayout box = Ui.col(this, 2);
        box.setBackground(Ui.round(Ui.PANEL2, 14, Ui.LINE));
        box.setPadding(Ui.dp(14), Ui.dp(12), Ui.dp(14), Ui.dp(12));
        TextView head = Ui.text(this, ps[0], 15, Ui.FG, true);
        head.setTextIsSelectable(false);
        box.addView(head);
        box.addView(Ui.text(this, ps[1], 12.5f, "ok".equals(ps[2]) ? Ui.OK : "warn".equals(ps[2]) ? Ui.WAIT : "bad".equals(ps[2]) ? Ui.BAD : Ui.MUTED, false));
        c.addView(box, Ui.fill());
        c.addView(Ui.text(this, Ui.L("Proxy mới", "New proxy"), 12, Ui.MUTED, false));
        final EditText e = Ui.input(this, "IP:Port:User:Pass", android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI
                | android.text.InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        e.setSingleLine(true);
        c.addView(e, Ui.fill());
        final String[] kinds = {"auto", "socks5", "http"};
        final String[] kind = {set && java.util.Arrays.asList(kinds).contains(j.optString("kind")) ? j.optString("kind") : "auto"};
        LinearLayout seg = Ui.row(this, 8);
        final Button[] kb = new Button[3];
        final Runnable paintK = () -> {
            for (int i = 0; i < 3; i++) {
                boolean on = kinds[i].equals(kind[0]);
                kb[i].setBackground(Ui.round(on ? Ui.BLUE : Ui.PANEL, 12, on ? Ui.BLUE : Ui.LINE));
                kb[i].setTextColor(on ? Color.WHITE : Ui.FG);
            }
        };
        String[] names = {Ui.L("Tự nhận", "Auto"), "SOCKS5", "HTTP"};
        for (int i = 0; i < 3; i++) {
            final int ii = i;
            kb[i] = Ui.button(this, names[i], Ui.GHOST);
            kb[i].setOnClickListener(v -> { kind[0] = kinds[ii]; paintK.run(); });
            seg.addView(kb[i], Ui.weight(1));
        }
        paintK.run();
        c.addView(seg, Ui.fill());
        c.addView(Ui.text(this, Ui.L("Dán 1 trong các dạng: IP:Port · IP:Port:User:Pass · User:Pass@IP:Port · socks5://… · http://… — “Tự nhận” tự thử SOCKS5 rồi HTTP.",
                "Paste one of: IP:Port · IP:Port:User:Pass · User:Pass@IP:Port · socks5://… · http://… — “Auto” tries SOCKS5, then HTTP."), 12, Ui.MUTED, false), Ui.fill());
        c.addView(Ui.text(this, Ui.L("Proxy chết hoặc sai mật khẩu → máy tự đi mạng thường (không mất mạng), proxy sống lại thì tự dùng lại. Web, app và game kết nối TCP đi qua proxy; gọi video / game dùng UDP vẫn đi mạng máy chủ. Đổi Android là máy mới — nhập lại proxy.",
                "If the proxy is down or the password is wrong, the phone falls back to the normal network (it never loses Internet) and switches back when the proxy works again. Web, apps and games over TCP go through the proxy; video calls / UDP games still use the server's network. Switching Android creates a new phone — enter the proxy again."),
                12, Ui.MUTED, false), Ui.fill());
        LinearLayout acts = Ui.row(this, 10);
        Button off = Ui.button(this, Ui.L("Tắt proxy", "Turn off"), Ui.GHOST);
        Button again = Ui.button(this, Ui.L("Áp dụng lại", "Re-apply"), Ui.GHOST);
        Button save = Ui.button(this, Ui.L("Lưu & bật", "Save"), Ui.PRIMARY);
        if (set) { acts.addView(off, Ui.weight(1)); acts.addView(again, Ui.weight(1)); }
        acts.addView(save, Ui.weight(1));
        c.addView(acts, Ui.fill());
        Dialog d = Ui.sheet(this, "🌐 Proxy", c);
        save.setOnClickListener(v -> {
            String u = e.getText().toString().trim();
            if (u.isEmpty()) { Ui.toast(this, Ui.L("Dán proxy vào ô trước (vd 1.2.3.4:8080:user:pass).", "Paste the proxy first (e.g. 1.2.3.4:8080:user:pass).")); return; }
            if (!u.matches("(?s).*[:@].*") || u.matches("(?s).*\\s.*")) {
                Ui.toast(this, Ui.L("Proxy phải có dạng IP:Port hoặc IP:Port:User:Pass (không có dấu cách).", "The proxy must look like IP:Port or IP:Port:User:Pass (no spaces).")); return;
            }
            e.setText("");                                         // không giữ mật khẩu proxy trong ô sau khi đã gửi
            d.dismiss();
            try { pxRun(new JSONObject().put("do", "set").put("url", u).put("kind", kind[0]), Ui.L("Đang bật proxy…", "Turning the proxy on…"), true); }
            catch (Exception ex) { Ui.toast(this, ex.getMessage()); }
        });
        again.setOnClickListener(v -> {
            d.dismiss();
            try { pxRun(new JSONObject().put("do", "again"), Ui.L("Đang áp dụng lại proxy…", "Applying the proxy again…"), true); }
            catch (Exception ex) { Ui.toast(this, ex.getMessage()); }
        });
        off.setOnClickListener(v -> Ui.confirm(this, Ui.L("Tắt proxy?", "Turn the proxy off?"), Ui.L("Máy quay về mạng của máy chủ.", "The phone goes back to the server's network."),
                Ui.L("Tắt proxy", "Turn off"), () -> {
                    d.dismiss();
                    try { pxRun(new JSONObject().put("do", "off"), Ui.L("Đang tắt proxy…", "Turning the proxy off…"), false); }
                    catch (Exception ex) { Ui.toast(this, ex.getMessage()); }
                }));
        d.show();
    }

    private void pxRun(JSONObject body, String wait, boolean reopen) {
        Dialog[] pd = progress(wait);
        final String base = api, pid = id;
        Api.bg(() -> {
            JSONObject r = Api.cpAt(base, "POST", pid + "/proxy", body);
            return waitJob(base, r.optString("job"), pd);
        }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); if (reopen) proxy(); }, m -> { pd[0].dismiss(); Ui.toast(this, m); if (reopen) proxy(); });
    }

    private void rootRow(LinearLayout list, java.util.List<android.widget.Switch> rows, java.util.List<String> pkgs,
                         String pkg, boolean on, String extra, boolean asked) {
        LinearLayout r = Ui.row(this, 10);
        r.setBackground(Ui.round(Ui.PANEL, 12, asked ? Ui.WAIT : Ui.LINE));
        r.setPadding(Ui.dp(12), Ui.dp(8), Ui.dp(12), Ui.dp(8));
        LinearLayout nm = Ui.col(this, 0);
        TextView n = Ui.text(this, appName(pkg), 14, Ui.FG, true);
        n.setSingleLine(true);
        n.setEllipsize(android.text.TextUtils.TruncateAt.END);
        nm.addView(n);
        nm.addView(Ui.text(this, pkg + extra, 11.5f, Ui.MUTED, false));
        r.addView(nm, Ui.weight(1));
        android.widget.Switch s = toggle(on, Ui.L("Cho ", "Allow ") + appName(pkg) + Ui.L(" dùng root", " to use root"));
        r.addView(s, Ui.wrap());
        r.setOnClickListener(v -> s.toggle());
        rows.add(s);
        pkgs.add(pkg);
        list.addView(r, Ui.fill());
    }

    // ---------------- Cài APK / gửi file từ điện thoại ----------------
    private void pickApk() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("*/*");
        try { startActivityForResult(i, REQ_APK); }
        catch (Exception e) { Ui.toast(this, Ui.L("Không mở được trình chọn file.", "Cannot open file picker.")); }
    }

    @Override
    protected void onActivityResult(int req, int res, Intent data) {
        super.onActivityResult(req, res, data);
        if (req != REQ_APK || res != RESULT_OK || data == null || data.getData() == null) return;
        Uri u = data.getData();
        String name = "file";
        long size = -1;
        try (Cursor c = getContentResolver().query(u, null, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                int ni = c.getColumnIndex(OpenableColumns.DISPLAY_NAME), si = c.getColumnIndex(OpenableColumns.SIZE);
                if (ni >= 0) name = c.getString(ni);
                if (si >= 0) size = c.getLong(si);
            }
        } catch (Exception ignored) { }
        if (size <= 0) { Ui.toast(this, Ui.L("Không đọc được file.", "Cannot read file.")); return; }
        if (size > 4L * 1073741824L) { Ui.toast(this, Ui.L("File lớn hơn 4GB.", "File larger than 4GB.")); return; }
        upload(u, name, size);
    }

    private void upload(Uri u, String name, long size) {
        boolean apk = name.toLowerCase(java.util.Locale.ROOT).endsWith(".apk");
        Dialog[] pd = progress(Ui.L("Đang gửi ", "Uploading ") + name);
        final String fname = name, base = api, pid = id;
        Api.bg(() -> {
            String upid = Long.toString(System.currentTimeMillis(), 36) + Integer.toString(new Random().nextInt(1 << 30), 36);
            int CH = 8 * 1024 * 1024;
            long off = 0;
            String job = null;
            try (InputStream in = getContentResolver().openInputStream(u)) {
                if (in == null) throw new Exception(Ui.L("Không đọc được file.", "Cannot read file."));
                byte[] buf = new byte[CH];
                while (off < size) {
                    int n = 0;
                    while (n < CH) { int k = in.read(buf, n, CH - n); if (k < 0) break; n += k; }
                    if (n == 0) break;
                    byte[] chunk = n == CH ? buf : java.util.Arrays.copyOf(buf, n);
                    String path = pid + "/upload?id=" + upid + "&name=" + URLEncoder.encode(fname, "UTF-8") + "&total=" + size + "&off=" + off;
                    JSONObject j = null;
                    for (int t = 1; ; t++) {
                        try { j = Api.cpUploadAt(base, path, chunk); break; }
                        catch (Api.ApiError e) { if (e.status < 500 || t > 4) throw e; Thread.sleep(1500L * t); }
                        catch (java.io.IOException e) { if (t > 4) throw e; Thread.sleep(1500L * t); }
                    }
                    off += n;
                    final int pct = (int) (off * 100 / size);
                    Api.ui(() -> setProgress(pd, Ui.L("Đang gửi ", "Uploading ") + fname + " · " + pct + "%"));
                    if (j.has("job")) { job = j.optString("job"); break; }
                }
            }
            if (job == null) throw new Exception(Ui.L("Gửi file chưa xong, thử lại.", "Upload incomplete, retry."));
            Api.ui(() -> setProgress(pd, apk ? Ui.L("Đang cài ứng dụng…", "Installing…") : Ui.L("Đang chép vào máy…", "Copying…")));
            return waitJob(base, job, pd);
        }, msg -> { pd[0].dismiss(); Ui.toast(this, msg); }, m -> { pd[0].dismiss(); Ui.toast(this, m); });
    }

    private String waitJob(String base, String job, Dialog[] pd) throws Exception {
        for (int i = 0; i < 900; i++) {
            Thread.sleep(1500);
            JSONObject j = Api.cpAt(base, "GET", "job?id=" + job, null);
            String st = j.optString("state"), msg = j.optString("msg");
            Api.ui(() -> setProgress(pd, Ui.srvJob(msg)));
            if ("done".equals(st)) return "✅ " + Ui.srvJob(msg, "Done.");
            if ("error".equals(st)) throw new Exception(Ui.srv(msg));
        }
        throw new Exception(Ui.L("Quá lâu, kiểm tra lại trên máy.", "Timed out."));
    }

    private Dialog[] progress(String text) {
        LinearLayout c = Ui.col(this, 12);
        ProgressBar pb = new ProgressBar(this);
        c.addView(pb, Ui.wrap());
        TextView t = Ui.text(this, text, 14, Ui.FG, false);
        t.setTag("ptext");
        c.addView(t, Ui.fill());
        Dialog d = Ui.sheet(this, null, c);
        d.setCancelable(false);
        d.show();
        return new Dialog[]{d};
    }

    private void setProgress(Dialog[] pd, String text) {
        try {
            View v = pd[0].getWindow().getDecorView().findViewWithTag("ptext");
            if (v instanceof TextView) ((TextView) v).setText(text);
        } catch (Exception ignored) { }
    }

    // ---------------- Xoay màn: máy cloud ngang / dọc ↔ app điện thoại ----------------
    /** Máy chủ báo cỡ hình. Đổi hướng (ngang ↔ dọc) → app xoay theo (nếu bật) — khỏi phải nghiêng đầu xem màn ngang. */
    private void videoSized(int w, int h) {
        if (w <= 0 || h <= 0) return;
        if (!pc && id != null) WallGrid.saveOrient(this, id, w, h);  // 04/12d · nhớ hướng cho lưới "Xem tất cả"
        boolean land = w > h;
        if (haveSize && land == streamLand) { if (veil != null && veil.getVisibility() == View.GONE) maybeDispHint(); return; }                 // chỉ đổi độ nét (cùng hướng) → thôi
        haveSize = true;
        streamLand = land;
        applyRotation();
        if (veil != null && veil.getVisibility() == View.GONE) maybeDispHint();
    }

    private void applyRotation() {
        if (pc) { pcOrient(); return; }                              // 21/11f · máy PC: xoay theo lựa chọn của khách (🖐)
        if (!autoRot) {                                              // tắt: app xoay theo cách khách cầm điện thoại (như trước)
            setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_FULL_USER);
            if (autoFull && full) setFull(false);
            autoFull = false;
            return;
        }
        if (!haveSize) return;
        setRequestedOrientation(streamLand ? ActivityInfo.SCREEN_ORIENTATION_USER_LANDSCAPE : ActivityInfo.SCREEN_ORIENTATION_USER_PORTRAIT);
        if (streamLand && !full) { autoFull = true; setFull(true); }              // ngang: ẩn thanh → hình to hết màn, còn nút nổi
        else if (!streamLand && full && autoFull) { setFull(false); autoFull = false; }   // về dọc: trả thanh (nếu do app tự ẩn)
    }

    // ---------------- 21/11f · MÁY PC: kiểu chạm + xoay màn (như Chrome Remote Desktop) — nút 🖐 ở thanh dưới / nút nổi / Công cụ ----------------
    private static final String[][] PC_IN = {
            {"👆", "Chạm trực tiếp", "Direct touch", "Chạm = bấm · vuốt = cuộn trang · giữ rồi kéo = bôi đen chữ / kéo thả · giữ yên rồi nhả = chuột phải",
                    "Tap = click · swipe = scroll · hold then drag = select text / drag · hold and release = right click"},
            {"🖱️", "Bàn di chuột", "Trackpad", "Kéo ngón để di con trỏ · chạm = bấm · 2 ngón chạm = chuột phải · 2 ngón kéo = cuộn · chạm 2 lần rồi giữ = kéo thả",
                    "Drag to move the pointer · tap = click · 2-finger tap = right click · 2-finger drag = scroll · double-tap & hold = drag"},
            {"🔍", "Chạm + 2 ngón kéo / phóng to", "Touch + 2-finger pan / zoom", "1 ngón như Chạm trực tiếp (vuốt = cuộn) · 2 ngón kéo / phóng to hình (chỉ trên điện thoại của bạn)",
                    "1 finger works like Direct touch (swipe = scroll) · 2 fingers pan / zoom the picture (only on your phone)"},
            {"🔍", "Chạm + 3 ngón kéo / phóng to", "Touch + 3-finger pan / zoom", "1 ngón như Chạm trực tiếp · 2 ngón vuốt = cuộn, chạm = chuột phải · 3 ngón kéo / phóng to hình",
                    "1 finger like Direct touch · 2-finger swipe = scroll, tap = right click · 3 fingers pan / zoom the picture"},
            {"📱", "Chạm như điện thoại (chơi game)", "Phone touch (gaming)", "Chạm đâu bấm ngay đó · kéo 1 ngón = kéo trực tiếp như điện thoại (không trễ, không cuộn) · 2 ngón phóng to / kéo màn",
                    "Instant tap & direct 1-finger drag like a phone touchscreen (ideal for games) · 2 fingers pan / zoom"}};
    private static final String[][] PC_OR = {
            {"auto", "🔄", "Tự xoay theo điện thoại", "Follow my phone", "Cầm ngang hay dọc, màn điều khiển xoay theo", "Rotates with how you hold the phone"},
            {"land", "▭", "Luôn màn ngang", "Always landscape", "Hình máy PC to nhất", "Biggest picture"},
            {"port", "▯", "Luôn màn dọc", "Always portrait", "Cầm dọc một tay", "One-handed, upright"}};

    private void pcOrient() {
        String o = pref.getString("pc_orient", "auto");
        setRequestedOrientation("land".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                : "port".equals(o) ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_PORTRAIT : ActivityInfo.SCREEN_ORIENTATION_FULL_SENSOR);
    }

    @Override public void onConfigurationChanged(Configuration nc) {
        super.onConfigurationChanged(nc);
        if (!pc) return;                                                // máy PC: cầm ngang → ẩn thanh cho hình to hết màn (còn nút nổi); cầm dọc → hiện lại
        boolean land = nc.orientation == Configuration.ORIENTATION_LANDSCAPE;
        if (land && !full) { autoFull = true; setFull(true); }
        else if (!land && full && autoFull) { autoFull = false; setFull(false); }
    }

    private LinearLayout pcOpt(String ic, String t, String d, boolean on, Runnable act) {
        LinearLayout r = Ui.row(this, 12);
        r.setGravity(Gravity.CENTER_VERTICAL);
        r.setPadding(Ui.dp(12), Ui.dp(10), Ui.dp(12), Ui.dp(10));
        r.setBackground(Ui.round(on ? (Ui.LIGHT ? Color.argb(30, 43, 110, 240) : Color.argb(50, 90, 175, 255)) : Color.TRANSPARENT, 14,
                on ? Ui.SKY : (Ui.LIGHT ? Color.argb(40, 10, 26, 58) : Color.argb(60, 159, 180, 216))));
        r.addView(Ui.text(this, on ? "◉" : "○", 18, on ? Ui.SKY : Ui.MUTED, true), Ui.wrap());
        LinearLayout tx = Ui.col(this, 2);
        tx.addView(Ui.text(this, ic + "  " + t, 15, Ui.FG, true));
        if (d != null && !d.isEmpty()) tx.addView(Ui.text(this, d, 12.5f, Ui.MUTED, false));
        r.addView(tx, Ui.weight(1));
        r.setClickable(true);
        r.setOnClickListener(v -> act.run());
        return r;
    }

    private void pcView() {
        if (!pc) { quickRotate(); return; }
        final LinearLayout c = Ui.col(this, 8);
        final Dialog[] d = new Dialog[1];
        final Runnable[] paint = new Runnable[1];
        paint[0] = () -> {
            c.removeAllViews();
            int m = screen == null ? 0 : screen.inputMode();
            String o = pref.getString("pc_orient", "auto");
            c.addView(Ui.text(this, Ui.L("Kiểu chạm", "Touch input"), 13, Ui.MUTED, true));
            for (int i = 0; i < PC_IN.length; i++) {
                final int k = i;
                c.addView(pcOpt(PC_IN[i][0], Ui.L(PC_IN[i][1], PC_IN[i][2]), Ui.L(PC_IN[i][3], PC_IN[i][4]), m == i, () -> {
                    pref.edit().putInt("pc_in", k).apply();
                    if (screen != null) screen.setInputMode(k);
                    paint[0].run();
                }), Ui.fill());
            }
            if (screen != null && screen.zoomed()) {
                Button z = Ui.button(this, "⤢  " + Ui.L("Thu hình về vừa màn", "Fit picture to screen"), Ui.GHOST);
                z.setOnClickListener(v -> { screen.resetZoom(); paint[0].run(); });
                c.addView(z, Ui.fill());
            }
            TextView h2 = Ui.text(this, Ui.L("Xoay màn hình", "Screen rotation"), 13, Ui.MUTED, true);
            h2.setPadding(0, Ui.dp(8), 0, 0);
            c.addView(h2);
            for (String[] x : PC_OR) {
                final String k = x[0];
                c.addView(pcOpt(x[1], Ui.L(x[2], x[3]), Ui.L(x[4], x[5]), k.equals(o), () -> {
                    pref.edit().putString("pc_orient", k).apply();
                    pcOrient();
                    paint[0].run();
                }), Ui.fill());
            }
            TextView h3 = Ui.text(this, Ui.L("Bàn phím", "Keyboard"), 13, Ui.MUTED, true);      // 22/11 · tự bật bàn phím khi bấm vào ô nhập chữ trên máy PC
            h3.setPadding(0, Ui.dp(8), 0, 0);
            c.addView(h3);
            boolean ak = pref.getBoolean("pc_autokb", false);
            c.addView(pcOpt("⌨️", Ui.L("Tự bật bàn phím khi bấm vào ô nhập chữ", "Show the keyboard when you tap a text box"),
                    Ui.L("Máy PC báo đang gõ ở đâu → bàn phím điện thoại tự hiện / tự ẩn (cần máy PC bản 22.11b)",
                            "The PC tells the app when a text box is selected → your keyboard shows / hides by itself (PC software 22.11b)"), ak, () -> {
                pref.edit().putBoolean("pc_autokb", !pref.getBoolean("pc_autokb", false)).apply();
                paint[0].run();
            }), Ui.fill());
        };
        paint[0].run();
        android.widget.ScrollView sv = new android.widget.ScrollView(this);
        sv.addView(c);
        d[0] = Ui.sheet(this, "🖐 " + Ui.L("Kiểu chạm · xoay màn", "Touch & rotation"), sv);
        d[0].show();
    }

    /** 22/11 · máy PC báo (ngay khi đổi) con trỏ đang đứng trong ô nhập chữ (on) / đã rời (off) → tự hiện / ẩn bàn phím như máy Android.
     *  Rời ô: 1,5 giây sau vẫn rời mới ẩn — bấm từ ô này sang ô khác / trang web vừa tải lại thì bàn phím không nháy. */
    private void pcIme(boolean on) {
        if (!pref.getBoolean("pc_autokb", false)) return;
        h.removeCallbacks(pcImeOff);
        if (on) {
            // 23/12c · #8: chỉ BẬT khi máy vừa chuyển sang ô chữ NGAY SAU cú chạm của khách (≤ 1,5 giây). App trên máy tự mở ô chữ / tự lấy con trỏ
            // (trang web tải xong, hộp thoại bật lên…) mà khách không chạm → không bật. Bàn phím đang mở thì giữ (bấm từ ô này sang ô khác).
            kbOff = 0;
            boolean tap = SystemClock.uptimeMillis() - imeTapAt <= 1500;
            if (tap && (!kbOpen || !imeUp)) kbShow(true);
            if (tap || kbOpen) remoteIme = true;
        }
        else { remoteIme = false; if (kbOpen) h.postDelayed(pcImeOff, 1500); }
    }

    private final Runnable pcImeOff = () -> { if (pc && !remoteIme && kbOpen && !kbManual && pref.getBoolean("pc_autokb", false)) kbShow(false); };   // khách tự bấm ⌨ → không tự cụp

    /** 12/12c · #112 / #113: bluestream báo ô nhập chữ trong máy (S_IME, đọc 0,3 giây sau cú chạm) → bàn phím điện thoại TỰ HIỆN, gõ thẳng
     *  vào ô; chạm ra ngoài (máy báo tắt) → tự cụp. Bàn phím đổi theo kiểu ô của máy (số · điện thoại · email · web). Chạy cả máy thật
     *  (cpapi /ime trả 404 cho máy thật nên trước đây app không tự bật). Chỉ bật theo cú chạm vừa rồi (≤ 3 giây). */
    private void phoneIme(JSONObject j) {
        if (real) return;
        if (!imeSrv || id == null || isFinishing()) return;
        if (j.optInt("ime", 0) == 1) {
            String sq = j.optString("sq", "");
            boolean fresh = !sq.isEmpty() && !sq.equals(imeSq);
            if (!sq.isEmpty()) imeSq = sq;
            int it = j.optInt("it", 1);
            boolean wasOn = remoteIme;
            if (!pref.getBoolean("phone_autokb", true)) { remoteIme = true; imeIt = it; return; }
            if (!remoteIme && SystemClock.uptimeMillis() - imeTapAt > 3000) return;
            if (kbDis) {
                long now = SystemClock.uptimeMillis();
                if (kbDisN >= 2 && now - kbDisAt < 180000L) {
                    remoteIme = true; imeIt = it;
                    if (!kbDisHinted) {
                        kbDisHinted = true;
                        Ui.toast(this, Ui.L("Đã tạm thôi tự bật bàn phím (bạn vừa cụp 2 lần). Cần gõ thì bấm ⌨️.", "Auto keyboard paused (you closed it twice). Tap ⌨️ to type."));
                    }
                    return;
                }
                if (!fresh && it == kbDisIt && wasOn) { remoteIme = true; imeIt = it; return; }
                kbDis = false;
            }
            sinkType(j.optInt("it", 1));
            imeIt = it;
            kbOff = 0;
            if (!remoteIme || !kbOpen || !imeUp) kbShow(true);
            remoteIme = true;
        } else {
            remoteIme = false;
            if (kbOpen && !kbManual) kbShow(false);
        }
    }

    /** Kiểu bàn phím theo inputType ô của máy: terminal (TYPE_NULL = 0) gõ từng ký tự không ghép; số / điện thoại / email / web; còn lại chữ như cũ (gõ Telex, nhiều dòng, không gợi ý). */
    private void sinkType(int it) {
        int cls = it & InputType.TYPE_MASK_CLASS, v = it & InputType.TYPE_MASK_VARIATION, t;
        if (it == 0) t = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        else if (cls == InputType.TYPE_CLASS_NUMBER) t = InputType.TYPE_CLASS_NUMBER | (it & (InputType.TYPE_NUMBER_FLAG_DECIMAL | InputType.TYPE_NUMBER_FLAG_SIGNED));
        else if (cls == InputType.TYPE_CLASS_PHONE) t = InputType.TYPE_CLASS_PHONE;
        else if (cls == InputType.TYPE_CLASS_TEXT && (v == InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS || v == InputType.TYPE_TEXT_VARIATION_WEB_EMAIL_ADDRESS))
            t = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        else if (cls == InputType.TYPE_CLASS_TEXT && v == InputType.TYPE_TEXT_VARIATION_URI)
            t = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        else t = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
        if (sink == null || sink.getInputType() == t) return;
        sink.setInputType(t);
        InputMethodManager im = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        if (im != null && sink.hasFocus()) im.restartInput(sink);
    }

    /** Nút 🔄: đổi sang hướng kia. */
    private void quickRotate() { rotateTo(!streamLand); }

    /** Khoá màn máy cloud ngang / dọc qua cổng công cụ (mọi máy chủ đều có); không tới được thì gửi qua luồng hình. */
    private void rotateTo(boolean land) {
        if (id == null || !live()) return;
        Ui.toast(this, land ? Ui.L("Đang xoay ngang…", "Rotating to landscape…") : Ui.L("Đang xoay dọc…", "Rotating to portrait…"));
        final String base = api, pid = id, to = land ? "land" : "port";
        final JSONObject b = new JSONObject();
        try { b.put("to", to).put("dir", land ? 1 : 0); } catch (Exception ignored) { }
        Api.bg(() -> Api.cpAt(base, "POST", pid + "/rotate", b), r -> {
            if (r != null && r.has("turned")) {           // 23/11d: máy chủ mới XOAY THẬT (máy bỏ qua khoá xoay → cửa sổ phủ ép màn ngang) + tự báo kết quả
                if (!r.optBoolean("turned")) Ui.toast(this, Ui.srvJob(r.optString("msg"), land
                        ? "This phone's home screen can't turn landscape yet — apps / games that need landscape still show landscape."
                        : "Back to portrait — the open app / game needs landscape, so it still shows landscape."));
                return;
            }
            checkRotated(land);
        }, m -> {
            if (client != null && client.isLive()) { client.rotate(to); checkRotated(land); }
            else Ui.toast(this, m);
        });
    }

    /** 3,5 giây sau hình vẫn chưa đổi hướng: app đang mở trên máy chỉ chạy 1 hướng → nói rõ cho khách (khỏi tưởng nút hỏng). */
    private void checkRotated(boolean land) {
        h.postDelayed(() -> {
            if (isFinishing() || client == null || streamLand == land) return;
            Ui.toast(this, land ? Ui.L("Đã khoá màn NGANG. App đang mở chỉ chạy màn dọc nên chưa xoay — mở game / app hỗ trợ ngang là tự ngang.",
                            "Landscape is locked. The open app is portrait-only — apps that support landscape will rotate.")
                    : Ui.L("Đã khoá màn DỌC. App đang mở chỉ chạy màn ngang nên chưa xoay.", "Portrait is locked. The open app is landscape-only."));
        }, 3500);
    }

    private void rotateMenu() {
        LinearLayout c = Ui.col(this, 10);
        final Dialog[] d = new Dialog[1];
        c.addView(Ui.muted(this, Ui.L("Khoá màn máy cloud theo hướng bạn chọn (giữ luôn cả khi tắt app). Game cần màn ngang vẫn tự xoay ngang.",
                "Locks the cloud phone's orientation (kept after you leave). Landscape games still rotate by themselves.")));
        LinearLayout r = Ui.row(this, 10);
        Button land = Ui.button(this, "▭  " + Ui.L("Màn ngang", "Landscape"), streamLand ? Ui.PRIMARY : Ui.GHOST);
        Button port = Ui.button(this, "▯  " + Ui.L("Màn dọc", "Portrait"), streamLand ? Ui.GHOST : Ui.PRIMARY);
        r.addView(land, Ui.weight(1));
        r.addView(port, Ui.weight(1));
        c.addView(r, Ui.fill());
        Button auto = Ui.button(this, "", Ui.GHOST);
        Runnable paint = () -> auto.setText((autoRot ? "✓  " : "✗  ") + Ui.L("App tự xoay theo máy: ", "Follow the cloud phone: ") + (autoRot ? Ui.L("BẬT", "ON") : Ui.L("TẮT", "OFF")));
        paint.run();
        c.addView(auto, Ui.fill());
        c.addView(Ui.muted(this, Ui.L("BẬT: máy cloud ngang thì app cũng ngang + ẩn thanh cho hình to nhất. TẮT: app xoay theo cách bạn cầm điện thoại.",
                "ON: when the cloud phone turns landscape, this app turns too and hides the bars. OFF: the app follows how you hold your phone.")));
        land.setOnClickListener(v -> { d[0].dismiss(); rotateTo(true); });
        port.setOnClickListener(v -> { d[0].dismiss(); rotateTo(false); });
        auto.setOnClickListener(v -> { autoRot = !autoRot; pref.edit().putBoolean("auto_rot", autoRot).apply(); paint.run(); applyRotation(); });
        d[0] = Ui.sheet(this, "🔄 " + Ui.L("Xoay màn", "Rotate"), c);
        d[0].show();
    }

    // ---------------- Độ rộng nhỏ nhất (Smallest width / DPI) ----------------
    private void smallestWidth() {
        if (id == null) return;
        Dialog[] pd = progress(Ui.L("Đang đọc màn hình máy…", "Reading the screen…"));
        final String base = api, pid = id;
        Api.bg(() -> Api.cpAt(base, "GET", pid + "/density", null), j -> {
            pd[0].dismiss();
            final int sw = j.optInt("sw"), def = j.optInt("sw_default");
            LinearLayout c = Ui.col(this, 10);
            final Dialog[] d = new Dialog[1];
            c.addView(Ui.muted(this, Ui.L("Như \"Độ rộng nhỏ nhất\" trong Tuỳ chọn nhà phát triển: số càng LỚN thì chữ, biểu tượng, cửa sổ app càng NHỎ — màn chứa được nhiều hơn (VD xếp nhiều tab clone). Mặc định của máy: ",
                    "Like \"Smallest width\" in Developer options: a BIGGER number makes text, icons and app windows SMALLER. Default: ") + def + " dp."));
            c.addView(Ui.text(this, Ui.L("Đang dùng: ", "Current: ") + sw + " dp", 15, Ui.FG, true), Ui.fill());
            Ui.Wrap g = new Ui.Wrap(this, 6);
            for (int v : new int[]{320, 360, 411, 480, 540, 600, 720, 800}) {
                TextView ch = Ui.chip(this, v + " dp", v == sw);
                ch.setOnClickListener(x -> { d[0].dismiss(); setDensity(v, false); });
                g.addView(ch);
            }
            c.addView(g, Ui.fill());
            LinearLayout r = Ui.row(this, 8);
            EditText e = Ui.input(this, Ui.L("Số khác, VD 450", "Other, e.g. 450"), InputType.TYPE_CLASS_NUMBER);
            r.addView(e, Ui.weight(1));
            Button ok = Ui.button(this, Ui.L("Đặt", "Set"), Ui.PRIMARY);
            r.addView(ok, Ui.wrap());
            c.addView(r, Ui.fill());
            Button reset = Ui.button(this, Ui.L("Trả về mặc định", "Reset to default") + " (" + def + " dp)", Ui.GHOST);
            c.addView(reset, Ui.fill());
            ok.setOnClickListener(x -> {
                int v;
                try { v = Integer.parseInt(e.getText().toString().trim()); } catch (Exception ex) { v = 0; }
                if (v < 240 || v > 1600) { Ui.toast(this, Ui.L("Nhập từ 240 đến 1600 dp.", "Enter 240–1600 dp.")); return; }
                d[0].dismiss();
                setDensity(v, false);
            });
            reset.setOnClickListener(x -> { d[0].dismiss(); setDensity(0, true); });
            d[0] = Ui.sheet(this, "📐 " + Ui.L("Độ rộng nhỏ nhất", "Smallest width"), c);
            d[0].show();
        }, m -> { pd[0].dismiss(); Ui.toast(this, missing(m)); });
    }

    private void setDensity(int sw, boolean reset) {
        Dialog[] pd = progress(Ui.L("Đang đổi…", "Applying…"));
        final String base = api, pid = id;
        final JSONObject b = new JSONObject();
        try { if (reset) b.put("reset", true); else b.put("sw", sw); } catch (Exception ignored) { }
        Api.bg(() -> Api.cpAt(base, "POST", pid + "/density", b), j -> { pd[0].dismiss(); Ui.toast(this, Ui.srvJob(j.optString("msg", Ui.L("Đã đổi.", "Done.")), "Done.")); },
                m -> { pd[0].dismiss(); Ui.toast(this, missing(m)); });
    }

    /** Máy chủ chưa lên bản có chức năng này → nói rõ thay vì lỗi khó hiểu. */
    private static String missing(String m) {
        return m != null && m.contains("Không có chức năng") ? Ui.L("Máy chủ của máy này chưa có tính năng này — đang được cập nhật, thử lại sau.",
                "This phone's server doesn't have this feature yet — try again later.") : m;
    }

    // ---------------- Nút nổi + thanh nút nhỏ (khi ẩn thanh) ----------------
    private final Runnable hideMiniR = this::hideMini;

    private void paintBall() {
        if (ball == null) return;
        int ring = ping < 0 ? Color.rgb(140, 150, 170) : ping < 80 ? Color.rgb(46, 204, 113) : ping < 160 ? Color.rgb(255, 196, 61) : Color.rgb(255, 92, 108);
        ball.setText(ping < 0 ? "•••" : ping + "\nms");
        ball.setTextColor(ring);
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(Color.argb(200, 8, 12, 22));
        g.setStroke(Ui.dp(2), ring);
        ball.setBackground(g);
        vtxTick();                                                     // 12/12a · VTX2: ping trên dải trên đổi cùng lúc
    }

    private void restoreBall() {
        int bs = Ui.dp(48), W = stage.getWidth() - bs, H = stage.getHeight() - bs;
        if (W <= 0 || H <= 0) return;
        ball.setX(swrClampX(ball, W * Math.max(0f, Math.min(1f, pref.getFloat("ball_x", 0f)))));
        ball.setY(H * Math.max(0f, Math.min(1f, pref.getFloat("ball_y", 0.3f))));
    }

    private void saveBall() {
        int bs = Ui.dp(48), W = stage.getWidth() - bs, H = stage.getHeight() - bs;
        if (W > 0 && H > 0) pref.edit().putFloat("ball_x", ball.getX() / W).putFloat("ball_y", ball.getY() / H).apply();
    }

    private void restorePos(View v, String key, float defX, float defY) {
        if (v == null || stage == null) return;
        int vw = v.getWidth() > 0 ? v.getWidth() : Ui.dp(44);
        int vh = v.getHeight() > 0 ? v.getHeight() : Ui.dp(44);
        int W = stage.getWidth() - vw, H = stage.getHeight() - vh;
        if (W <= 0 || H <= 0) return;
        v.setX(swrClampX(v, W * Math.max(0f, Math.min(1f, pref.getFloat(key + "_x", defX)))));
        v.setY(H * Math.max(0f, Math.min(1f, pref.getFloat(key + "_y", defY))));
    }

    /** Đặt lại mọi nút / chữ nổi đúng chỗ đã lưu (xoay máy, đổi cỡ, bật / tắt dải vuốt). */
    private void restoreFloats() {
        if (stage == null) return;
        if (ball != null) restoreBall();
        restorePos(kbFab, "kbfab", 0.96f, 0.94f);
        restorePos(stats, "stats", 0.02f, 0.02f);
        restorePos(netChip, "netchip", 0.5f, 0.02f);
        if (mini != null && mini.getVisibility() == View.VISIBLE) placeMini();
    }

    /** 3.21c: bề rộng mép trái đang dành cho dải vuốt (0 khi dải ẩn). */
    private int swrLeft() {
        return swr != null && swr.getVisibility() == View.VISIBLE ? Ui.dp(SWR_W_DP) : 0;
    }

    /** 3.21c: toạ độ X của nút nổi — không đè lên dải vuốt mép trái, không lọt ra ngoài mép phải. */
    private float swrClampX(View v, float x) {
        int w = v.getWidth() > 0 ? v.getWidth() : Ui.dp(44);
        float max = Math.max(0, stage.getWidth() - w);
        return Math.max(Math.min(swrLeft(), max), Math.min(max, x));
    }

    private void savePos(View v, String key) {
        if (v == null || stage == null) return;
        int W = stage.getWidth() - v.getWidth(), H = stage.getHeight() - v.getHeight();
        if (W > 0 && H > 0) pref.edit().putFloat(key + "_x", v.getX() / W).putFloat(key + "_y", v.getY() / H).apply();
    }

    private void toggleKbFab() {
        boolean on = !pref.getBoolean("show_kbfab", true);
        pref.edit().putBoolean("show_kbfab", on).apply();
        if (kbFab != null) {
            boolean show = on && !real;
            kbFab.setVisibility(show ? View.VISIBLE : View.GONE);
            if (show) kbFab.post(() -> restorePos(kbFab, "kbfab", 0.96f, 0.94f));
        }
        Ui.toast(this, on ? Ui.L("Đã bật nút ⌨️ nổi — kéo để dời chỗ", "Floating ⌨️ on — drag to move")
                : Ui.L("Đã ẩn nút ⌨️ nổi (bật lại trong Công cụ)", "Floating ⌨️ hidden (re-enable in Tools)"));
    }

    private void toggleKbAuto() {
        boolean on = !pref.getBoolean("phone_autokb", true);
        pref.edit().putBoolean("phone_autokb", on).apply();
        if (!on && kbOpen && !kbManual) kbShow(false);
        Ui.toast(this, on ? Ui.L("Đã bật tự hiện bàn phím khi chạm ô chữ", "Auto keyboard on text fields enabled")
                : Ui.L("Đã tắt tự hiện bàn phím (cần gõ thì bấm ⌨️)", "Auto keyboard disabled (tap ⌨️ to type)"));
    }

    /** Kéo mọi công cụ nổi trên màn hình để dời chỗ tùy ý khách (nhớ vị trí cho lần sau). */
    private final class FreeDrag implements View.OnTouchListener {
        private final String key;
        private final boolean allowClick;
        private float sx, sy, ox, oy;
        private boolean moved;

        FreeDrag(String key, boolean allowClick) { this.key = key; this.allowClick = allowClick; }

        @Override public boolean onTouch(View v, MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    sx = e.getRawX(); sy = e.getRawY(); ox = v.getX(); oy = v.getY(); moved = false;
                    return true;
                case MotionEvent.ACTION_MOVE: {
                    float dx = e.getRawX() - sx, dy = e.getRawY() - sy;
                    if (!moved && Math.hypot(dx, dy) < ViewConfiguration.get(ControlActivity.this).getScaledTouchSlop()) return true;
                    moved = true;
                    v.setX(swrClampX(v, ox + dx));
                    v.setY(Math.max(0, Math.min(Math.max(0, stage.getHeight() - v.getHeight()), oy + dy)));
                    return true;
                }
                case MotionEvent.ACTION_UP:
                    if (moved) savePos(v, key); else if (allowClick) v.performClick();
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    if (moved) savePos(v, key);
                    return true;
            }
            return false;
        }
    }

    /** Thanh nút nhỏ nằm cạnh nút nổi (bên phải nếu nút ở nửa trái màn, ngược lại bên trái). */
    private void placeMini() {
        mini.measure(View.MeasureSpec.UNSPECIFIED, View.MeasureSpec.UNSPECIFIED);
        int mw = mini.getMeasuredWidth(), bs = Ui.dp(48), gap = Ui.dp(6), W = stage.getWidth(), H = stage.getHeight();
        float bx = ball.getX();
        float x = bx + bs / 2f < W / 2f ? bx + bs + gap : bx - mw - gap;
        mini.setX(Math.max(0, Math.min(Math.max(0, W - mw), x)));
        mini.setY(Math.max(0, Math.min(Math.max(0, H - bs), ball.getY())));
    }

    private void toggleMini() {
        if (mini.getVisibility() == View.VISIBLE) { hideMini(); return; }
        mini.setVisibility(View.VISIBLE);
        placeMini();
        armMini();
    }

    /** Thanh nút nhỏ tự ẩn sau 5 giây không bấm (bấm nút nào cũng tính lại từ đầu — bấm Quay lại liên tiếp được). */
    private void armMini() {
        h.removeCallbacks(hideMiniR);
        if (mini != null && mini.getVisibility() == View.VISIBLE) h.postDelayed(hideMiniR, 5000);
    }

    private void hideMini() {
        h.removeCallbacks(hideMiniR);
        if (mini != null) mini.setVisibility(View.GONE);
    }

    /** Kéo nút nổi để dời chỗ (nhớ chỗ cho lần sau); chạm nhẹ = bấm. */
    private final class BallDrag implements View.OnTouchListener {
        private float sx, sy, ox, oy;
        private boolean moved;

        @Override public boolean onTouch(View v, MotionEvent e) {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    sx = e.getRawX(); sy = e.getRawY(); ox = v.getX(); oy = v.getY(); moved = false;
                    return true;
                case MotionEvent.ACTION_MOVE: {
                    float dx = e.getRawX() - sx, dy = e.getRawY() - sy;
                    if (!moved && Math.hypot(dx, dy) < ViewConfiguration.get(ControlActivity.this).getScaledTouchSlop()) return true;
                    moved = true;
                    v.setX(swrClampX(v, ox + dx));
                    v.setY(Math.max(0, Math.min(Math.max(0, stage.getHeight() - v.getHeight()), oy + dy)));
                    if (mini.getVisibility() == View.VISIBLE) { placeMini(); armMini(); }
                    return true;
                }
                case MotionEvent.ACTION_UP:
                    if (moved) saveBall(); else v.performClick();
                    return true;
                case MotionEvent.ACTION_CANCEL:
                    if (moved) saveBall();
                    return true;
                default:
                    return false;
            }
        }
    }

    // ---------------- 11/12a · #74: Kiểu hiển thị (auto / fit / fill) ----------------
    private String dispMode() {
        String d = pref != null ? pref.getString("disp", "auto") : "auto";
        return ("fit".equals(d) || "fill".equals(d)) ? d : "auto";
    }

    private static int dispToInt(String d) {
        if ("fit".equals(d)) return StreamView.DISP_FIT;
        if ("fill".equals(d)) return StreamView.DISP_FILL;
        return StreamView.DISP_AUTO;
    }

    private String dispMenuLabel() {
        String d = dispMode();
        String name = "fit".equals(d) ? Ui.L("Giữ tỉ lệ", "Keep ratio")
                : "fill".equals(d) ? Ui.L("Kéo giãn", "Stretch")
                : Ui.L("Tự động", "Auto");
        return Ui.L("Kiểu hiển thị: " + name, "Display: " + name);
    }

    private void pickDisplay() {
        if (isFinishing() || isDestroyed()) return;
        final String[] keys = {"auto", "fit", "fill"};
        String cur = dispMode();
        int checked = "fit".equals(cur) ? 1 : "fill".equals(cur) ? 2 : 0;
        CharSequence[] items = new CharSequence[]{
                Ui.L("Tự động — tự nhận màn hình, kéo vừa toàn màn khi lệch ít",
                        "Auto — detects screen, stretches to full when close"),
                Ui.L("Giữ tỉ lệ — đúng hình, có viền đen",
                        "Keep ratio — true aspect, black bars"),
                Ui.L("Kéo giãn — luôn đầy màn hình",
                        "Stretch — always fill screen")
        };
        new android.app.AlertDialog.Builder(this)
                .setTitle(Ui.L("Kiểu hiển thị", "Display"))
                .setSingleChoiceItems(items, checked, (dlg, which) -> {
                    if (which >= 0 && which < keys.length) {
                        String k = keys[which];
                        pref.edit().putString("disp", k).apply();
                        if (screen != null) screen.setDisplayMode(dispToInt(k));
                    }
                    dlg.dismiss();
                })
                .setNegativeButton(Ui.L("Đóng", "Close"), null)
                .show();
    }

    private void maybeDispHint() {
        if (screen == null || pref == null || isFinishing() || isDestroyed()) return;
        if (pref.getBoolean("disp_hint", false) || !"auto".equals(dispMode())) return;
        screen.post(() -> {
            if (screen == null || pref == null || isFinishing() || isDestroyed()) return;
            if (pref.getBoolean("disp_hint", false) || !"auto".equals(dispMode())) return;
            if (screen.isStretched()) {
                pref.edit().putBoolean("disp_hint", true).apply();
                Ui.toast(ControlActivity.this, Ui.L(
                        "Đã tự kéo hình vừa toàn màn hình — đổi trong ⋯ Công cụ ▸ 📺 Kiểu hiển thị",
                        "Picture stretched to full screen — change in ⋯ Tools ▸ 📺 Display"));
            }
        });
    }

    // ---------------- Ẩn / hiện thanh (toàn màn hình) ----------------
    private void setFull(boolean on) {
        full = on;
        if (!autoFull) pref.edit().putBoolean("full", on).apply();   // khách tự bấm ẩn / hiện → nhớ cho lần mở sau (tự ẩn khi máy ngang thì không nhớ)
        topBar.setVisibility(on ? View.GONE : View.VISIBLE);
        navBar.setVisibility(on ? View.GONE : View.VISIBLE);
        ball.setVisibility(on ? View.VISIBLE : View.GONE);
        if (on) ball.post(this::restoreBall);
        else hideMini();
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams lp = getWindow().getAttributes();
            lp.layoutInDisplayCutoutMode = on
                    ? WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
                    : WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_DEFAULT;
            getWindow().setAttributes(lp);
        }
        if (Build.VERSION.SDK_INT >= 30) {
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                if (on) { c.hide(WindowInsets.Type.systemBars()); c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE); }
                else c.show(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(on ? View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                    | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                    : View.SYSTEM_UI_FLAG_LAYOUT_STABLE | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
        vtxTick();                                                     // 12/12a · VTX2: ẩn thanh → ẩn luôn dải hạn · hiện thanh → hiện lại
    }

    @SuppressWarnings("deprecation")
    @Override
    public void onBackPressed() {                                     // Android 15 trở xuống (16 + targetSdk 36 dùng backCb)
        if (!handleBack()) super.onBackPressed();
    }

    /** Back khi đang ẩn thanh: đóng thanh nút nhỏ / hiện lại thanh — không thoát màn điều khiển (game ngang tự ẩn thanh, vuốt nhầm mép màn rất hay gặp). */
    private boolean handleBack() {
        if (drawer != null && drawer.isOpen()) { drawer.close(); return true; }    // 12/12a · VTX2: Back đóng ngăn kéo Công cụ trước
        if (!full) return false;
        if (mini.getVisibility() == View.VISIBLE) { hideMini(); return true; }
        autoFull = false;
        setFull(false);
        return true;
    }
}

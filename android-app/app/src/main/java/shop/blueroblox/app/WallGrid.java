package shop.blueroblox.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.view.View;
import android.view.ViewGroup;

import org.json.JSONObject;

/**
 * 04/12d · Lưới "Xem tất cả" cho các ô Cloud Phone: tự theo hướng dọc / ngang bên trong từng máy.
 *  - Ô dọc: 1 cột, khung hình cao = cellW * 16 / 9.
 *  - Ô ngang: gộp 2 cột (hoặc cả hàng khi chỉ có 1–2 cột), khung hình rộng = 2*cellW + gap, cao = boxW * 9 / 16.
 *  - Xếp theo đúng thứ tự danh sách máy, từng hàng một; ô 2 cột không vừa phần còn lại của hàng thì sang hàng mới.
 *  - Đổi hướng 1 ô chỉ đổi cỡ + xếp lại (requestLayout), KHÔNG dựng lại lưới hay tắt các ô xem trước khác.
 */
final class WallGrid extends ViewGroup {
    static final String PREFS = "wall_orient";
    static final String KEY_PREFIX = "wor_";

    private int cols;
    private int gap;
    private int lastCellW = 0;

    static final class LayoutParams extends ViewGroup.LayoutParams {
        boolean land;
        View box;
        int l, t, r, b;

        LayoutParams(boolean land, View box) {
            super(MATCH_PARENT, WRAP_CONTENT);
            this.land = land;
            this.box = box;
        }
    }

    WallGrid(Context c, int cols, int gap) {
        super(c);
        this.cols = Math.max(1, cols);
        this.gap = Math.max(0, gap);
    }

    /** 04/12d · Quy tắc trễ (hysteresis 1.1): ngang khi w > h * 1.1, dọc khi h > w * 1.1, còn lại giữ hướng cũ. */
    static boolean orientOf(int w, int h, boolean prev) {
        if (w <= 0 || h <= 0) return prev;
        if (w > h * 1.1f) return true;
        if (h > w * 1.1f) return false;
        return prev;
    }

    private static SharedPreferences sp(Context c) {
        return c.getApplicationContext().getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** 04/12d · Lưu hướng gần nhất của máy ("wor_<id>" = "l" | "p") khi tỉ lệ vượt ngưỡng trễ 1.1. */
    static void saveOrient(Context c, String id, int w, int h) {
        if (c == null || id == null || id.isEmpty() || w <= 0 || h <= 0) return;
        String val;
        if (w > h * 1.1f) val = "l";
        else if (h > w * 1.1f) val = "p";
        else return;
        SharedPreferences p = sp(c);
        String k = KEY_PREFIX + id;
        if (!val.equals(p.getString(k, ""))) p.edit().putString(k, val).apply();
    }

    /** 04/12d · Đọc hướng đã nhớ của máy ("l" → true, "p" → false, chưa có → null). */
    static Boolean savedOrient(Context c, String id) {
        if (c == null || id == null || id.isEmpty()) return null;
        String v = sp(c).getString(KEY_PREFIX + id, "");
        if ("l".equals(v)) return Boolean.TRUE;
        if ("p".equals(v)) return Boolean.FALSE;
        return null;
    }

    /** 04/12d · Hướng ban đầu của ô máy: giá trị đã nhớ "wor_<id>" → độ phân giải đã mua (res) → dọc. */
    static boolean initialLand(Context c, String id, JSONObject phone) {
        Boolean saved = savedOrient(c, id);
        if (saved != null) return saved;
        if (phone != null) {
            int[] wh = MainActivity.resWH(phone);
            return orientOf(wh[0], wh[1], false);
        }
        return false;
    }

    void addCell(View cell, View box, boolean land) {
        addView(cell, new LayoutParams(land, box));
    }

    boolean isLand(View cell) {
        if (cell == null) return false;
        ViewGroup.LayoutParams p = cell.getLayoutParams();
        return p instanceof LayoutParams && ((LayoutParams) p).land;
    }

    /** 04/12d · Đổi ngang / dọc tại chỗ cho 1 ô: cập nhật chiều cao khung hình + requestLayout(), không nháy các ô khác. */
    boolean setLand(View cell, boolean land) {
        if (cell == null) return false;
        ViewGroup.LayoutParams p = cell.getLayoutParams();
        if (!(p instanceof LayoutParams)) return false;
        LayoutParams lp = (LayoutParams) p;
        if (lp.land == land) return false;
        lp.land = land;
        if (lastCellW > 0 && lp.box != null) {
            int span = land ? Math.min(2, cols) : 1;
            int boxW = span * lastCellW + gap * (span - 1);
            int boxH = land ? (boxW * 9 / 16) : (lastCellW * 16 / 9);
            ViewGroup.LayoutParams blp = lp.box.getLayoutParams();
            if (blp != null) blp.height = boxH;
        }
        cell.requestLayout();
        requestLayout();
        return true;
    }

    @Override protected void onMeasure(int ws, int hs) {
        int W = MeasureSpec.getSize(ws);
        int pl = getPaddingLeft(), pr = getPaddingRight(), pt = getPaddingTop(), pb = getPaddingBottom();
        int avail = Math.max(0, W - pl - pr);
        int c = Math.max(1, cols);
        int cellW = Math.max(1, (avail - gap * (c - 1)) / c);
        lastCellW = cellW;

        int col = 0, y = pt, rowH = 0;
        int n = getChildCount();
        for (int i = 0; i < n; i++) {
            View ch = getChildAt(i);
            if (ch.getVisibility() == GONE) continue;
            LayoutParams lp = ch.getLayoutParams() instanceof LayoutParams
                    ? (LayoutParams) ch.getLayoutParams() : new LayoutParams(false, null);
            int span = lp.land ? Math.min(2, c) : 1;
            if (col > 0 && col + span > c) {
                y += rowH + gap;
                col = 0;
                rowH = 0;
            }
            int boxW = span * cellW + gap * (span - 1);
            int boxH = lp.land ? (boxW * 9 / 16) : (cellW * 16 / 9);
            if (lp.box != null) {
                ViewGroup.LayoutParams blp = lp.box.getLayoutParams();
                if (blp != null && blp.height != boxH) blp.height = boxH;
            }
            ch.measure(MeasureSpec.makeMeasureSpec(boxW, MeasureSpec.EXACTLY),
                    MeasureSpec.makeMeasureSpec(0, MeasureSpec.UNSPECIFIED));
            int chH = ch.getMeasuredHeight();
            lp.l = pl + col * (cellW + gap);
            lp.t = y;
            lp.r = lp.l + boxW;
            lp.b = y + chH;
            if (chH > rowH) rowH = chH;
            col += span;
            if (col >= c) {
                y += rowH + gap;
                col = 0;
                rowH = 0;
            }
        }
        if (col > 0) y += rowH;
        else if (y > pt) y -= gap;
        setMeasuredDimension(W, resolveSize(y + pb, hs));
    }

    @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
        int n = getChildCount();
        for (int i = 0; i < n; i++) {
            View ch = getChildAt(i);
            if (ch.getVisibility() == GONE) continue;
            ViewGroup.LayoutParams p = ch.getLayoutParams();
            if (p instanceof LayoutParams) {
                LayoutParams lp = (LayoutParams) p;
                ch.layout(lp.l, lp.t, lp.r, lp.b);
            }
        }
    }
}

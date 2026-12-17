package vn.cloudblue.gsfid;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;

/**
 * BroadcastReceiver đọc mã GSF (android_id) từ GservicesProvider trên máy thật không root.
 * Chỉ nhận broadcast từ tiến trình có quyền android.permission.DUMP (adb shell / hệ thống).
 * Không ghi mã GSF ra logcat.
 */
public class Gsf extends BroadcastReceiver {

    private static final String URI_MAIN = "content://com.google.android.gsf.gservices";
    private static final String URI_PREFIX = "content://com.google.android.gsf.gservices/prefix";

    @Override
    public void onReceive(Context context, Intent intent) {
        try {
            if (context == null) {
                setResultCode(0);
                setResultData("");
                return;
            }
            String id = queryId(context, URI_MAIN);
            if (id.isEmpty()) {
                id = queryId(context, URI_PREFIX);
            }
            if (!id.isEmpty()) {
                setResultCode(1);
                setResultData(id);
            } else {
                setResultCode(0);
                setResultData("");
            }
        } catch (Throwable ignored) {
            try {
                setResultCode(0);
                setResultData("");
            } catch (Throwable ignored2) {
            }
        }
    }

    private static String queryId(Context ctx, String uriStr) {
        Cursor c = null;
        try {
            c = ctx.getContentResolver().query(
                    Uri.parse(uriStr),
                    null,
                    null,
                    new String[]{"android_id"},
                    null
            );
            if (c == null || c.getColumnCount() < 2) {
                return "";
            }
            String fallback = "";
            while (c.moveToNext()) {
                String k = c.getString(0);
                String v = c.getString(1);
                if (v == null) {
                    continue;
                }
                v = v.trim();
                if (!isDecimal(v)) {
                    continue;
                }
                if ("android_id".equals(k)) {
                    return v;
                }
                if (fallback.isEmpty()) {
                    fallback = v;
                }
            }
            return fallback;
        } catch (Throwable ignored) {
            return "";
        } finally {
            if (c != null) {
                try {
                    c.close();
                } catch (Throwable ignored) {
                }
            }
        }
    }

    private static boolean isDecimal(String s) {
        int len = s.length();
        if (len < 6 || len > 25) {
            return false;
        }
        for (int i = 0; i < len; i++) {
            char ch = s.charAt(i);
            if (ch < '0' || ch > '9') {
                return false;
            }
        }
        return true;
    }
}

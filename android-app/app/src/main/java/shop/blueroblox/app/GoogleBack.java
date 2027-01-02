package shop.blueroblox.app;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;

/** 02/01 · #169 + #178: nhận link blueroblox://google từ trình duyệt rồi trao lại cho LoginScreen (không tự đổi mã). */
public class GoogleBack extends Activity {
    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        String code = null, s = null;
        try {
            Uri u = getIntent() != null ? getIntent().getData() : null;
            if (u != null) {
                code = u.getQueryParameter("code");
                s = u.getQueryParameter("s");
            }
        } catch (Exception ignored) { }
        try {
            Intent i = new Intent(this, LoginScreen.class)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP | Intent.FLAG_ACTIVITY_SINGLE_TOP);
            if (code != null) i.putExtra("gg_code", code);
            if (s != null) i.putExtra("gg_s", s);
            startActivity(i);
        } catch (Exception ignored) { }
        finish();
    }
}

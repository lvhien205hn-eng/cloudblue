package com.cloudblue.sectest;

import android.app.Activity;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;

/** Màn đỏ toàn màn hình + FLAG_SECURE: chụp / quay bằng màn ảo KHÔNG bảo mật → đen; màn ảo bảo mật → đỏ. */
public class Main extends Activity {
    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        if (getIntent() == null || !getIntent().getBooleanExtra("plain", false)) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        View v = new View(this);
        v.setBackgroundColor(0xFFFF0000);
        setContentView(v);
    }
}

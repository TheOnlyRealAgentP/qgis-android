// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.qtabgis;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

/** First start and updates: unpack the data and ask for file access, then hand over to the desktop. */
public class SetupActivity extends Activity {
    private static final String ASKED = "asked_for_files";
    private TextView text;
    private ProgressBar bar;
    private Button allow, skip, privacy;
    private boolean unpacked, asking;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        unpacked = !Install.needed(this);
        if (unpacked && !shouldAsk()) { start(); return; }
        build();
        if (unpacked) ask(); else unpack();
    }

    private void build() {
        int pad = Math.round(32 * getResources().getDisplayMetrics().density);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER);
        box.setPadding(pad, pad, pad, pad);
        text = new TextView(this);
        text.setTextSize(18);
        text.setGravity(Gravity.CENTER);
        bar = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        bar.setMax(1000);
        allow = new Button(this);
        allow.setText(R.string.allow);
        allow.setOnClickListener(v -> openSettings());
        skip = new Button(this);
        skip.setText(R.string.not_now);
        skip.setOnClickListener(v -> start());
        privacy = new Button(this, null, android.R.attr.borderlessButtonStyle);
        privacy.setText(R.string.privacy);
        privacy.setOnClickListener(v -> openPrivacy());
        LinearLayout.LayoutParams wide = new LinearLayout.LayoutParams(pad * 14, LinearLayout.LayoutParams.WRAP_CONTENT);
        wide.topMargin = pad / 2;
        box.addView(text, new LinearLayout.LayoutParams(wide));
        for (View v : new View[] {bar, allow, skip, privacy}) { v.setVisibility(View.GONE); box.addView(v, new LinearLayout.LayoutParams(wide)); }
        setContentView(box);
    }

    private void unpack() {
        text.setText(R.string.unpacking);
        bar.setVisibility(View.VISIBLE);
        new Thread(() -> {
            try {
                Install.unpack(getApplicationContext(), (n, total) -> bar.setProgress((int) (1000L * n / total)));
                runOnUiThread(() -> { unpacked = true; bar.setVisibility(View.GONE); if (shouldAsk()) ask(); else start(); });
            } catch (Exception e) {
                runOnUiThread(() -> { bar.setVisibility(View.GONE); text.setText(getString(R.string.failed, e.getMessage())); });
            }
        }, "unpack").start();
    }

    private boolean hasFiles() {
        return Build.VERSION.SDK_INT >= 30 ? Environment.isExternalStorageManager()
                : checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean shouldAsk() { return !hasFiles() && !getPreferences(MODE_PRIVATE).getBoolean(ASKED, false); }

    private void ask() {
        text.setText(R.string.files_why);
        allow.setVisibility(View.VISIBLE);
        skip.setVisibility(View.VISIBLE);
        privacy.setVisibility(View.VISIBLE);
    }

    private void openPrivacy() {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(getString(R.string.privacy_url))));
        } catch (android.content.ActivityNotFoundException e) {
            text.setText(R.string.privacy_url); // no browser: show the address instead
        }
    }

    private void openSettings() {
        asking = true;
        if (Build.VERSION.SDK_INT >= 30) {
            startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:" + getPackageName())));
        } else {
            requestPermissions(new String[] {Manifest.permission.WRITE_EXTERNAL_STORAGE}, 1);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (asking && unpacked && hasFiles()) start();
    }

    private void start() {
        getPreferences(MODE_PRIVATE).edit().putBoolean(ASKED, true).apply();
        startActivity(new Intent(this, DesktopActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION));
        finish();
    }
}

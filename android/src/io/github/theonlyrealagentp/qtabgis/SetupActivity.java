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
import android.os.storage.StorageManager;
import android.provider.Settings;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

/**
 * First start and updates: unpack the data and ask for file access, then hand over to the desktop.
 * It also stands in for DesktopActivity when that is opened from Android's list of recent apps after an update, see Factory.
 */
public class SetupActivity extends Activity {
    private static final String ASKED = "asked_for_files";
    private TextView text;
    private ProgressBar bar;
    private Button allow, skip, privacy;
    private boolean unpacked, asking, freeing, front, ready;

    @Override
    protected void onCreate(Bundle state) {
        setTheme(R.style.SetupTheme);
        super.onCreate(state);
        unpacked = !Install.needed(this);
        boolean full = unpacked && Install.full(this);
        if (unpacked && !full && !shouldAsk()) { start(); return; }
        build();
        if (full) noRoom(R.string.full_start); else next();
    }

    private void next() {
        freeing = false;
        if (!unpacked) unpack(); else if (Install.full(this)) noRoom(R.string.full_start); else if (shouldAsk()) ask(); else start();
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
        skip = new Button(this);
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
        allow.setVisibility(View.GONE);
        skip.setVisibility(View.GONE);
        bar.setProgress(0);
        bar.setVisibility(View.VISIBLE);
        new Thread(() -> {
            try {
                Install.unpack(getApplicationContext(), (n, total) -> bar.setProgress((int) (1000L * n / total)));
                runOnUiThread(() -> { unpacked = true; bar.setVisibility(View.GONE); next(); });
            } catch (Exception e) {
                runOnUiThread(() -> failed(e));
            }
        }, "unpack").start();
    }

    private void failed(Exception e) {
        bar.setVisibility(View.GONE);
        if (String.valueOf(e.getMessage()).contains("ENOSPC")) { noRoom(R.string.full); return; }
        text.setText(getString(R.string.failed, e.getMessage()));
        show(allow, R.string.again, this::next);
    }

    private void noRoom(int why) {
        text.setText(why);
        show(allow, R.string.make_room, this::makeRoom);
        show(skip, R.string.again, this::next);
        privacy.setVisibility(View.GONE);
    }

    /** Android's own screen for it; coming back tries again. */
    private void makeRoom() {
        freeing = true;
        for (String screen : new String[] {StorageManager.ACTION_MANAGE_STORAGE, Settings.ACTION_INTERNAL_STORAGE_SETTINGS, Settings.ACTION_SETTINGS}) {
            try { startActivity(new Intent(screen)); return; } catch (android.content.ActivityNotFoundException | SecurityException e) { /* the next one */ }
        }
    }

    private static void show(Button b, int name, Runnable action) {
        b.setText(name);
        b.setOnClickListener(v -> action.run());
        b.setVisibility(View.VISIBLE);
    }

    private boolean hasFiles() {
        return Build.VERSION.SDK_INT >= 30 ? Environment.isExternalStorageManager()
                : checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED;
    }

    private boolean shouldAsk() { return !hasFiles() && !getPreferences(MODE_PRIVATE).getBoolean(ASKED, false); }

    private void ask() {
        text.setText(R.string.files_why);
        show(allow, R.string.allow, this::openSettings);
        show(skip, R.string.not_now, this::start);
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
            try {
                startActivity(new Intent(Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION, Uri.parse("package:" + getPackageName())));
            } catch (android.content.ActivityNotFoundException e) {       // some devices only have the list of all apps
                startActivity(new Intent(Settings.ACTION_MANAGE_ALL_FILES_ACCESS_PERMISSION));
            }
        } else {
            requestPermissions(new String[] {Manifest.permission.WRITE_EXTERNAL_STORAGE}, 1);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        front = true;
        if (ready || asking && unpacked && hasFiles()) start(); else if (freeing) next();
    }

    @Override
    protected void onPause() {
        front = false;
        super.onPause();
    }

    private void start() {
        if (isFinishing() || isDestroyed()) return;       // left with Back while it was busy
        ready = true;
        if (!front && getWindow().getDecorView().isAttachedToWindow()) return;     // Android opens nothing from the background: wait for onResume
        getPreferences(MODE_PRIVATE).edit().putBoolean(ASKED, true).apply();
        if (getComponentName().getClassName().equals(DesktopActivity.class.getName())) { recreate(); return; }
        startActivity(new Intent(this, DesktopActivity.class).addFlags(Intent.FLAG_ACTIVITY_NO_ANIMATION));
        finish();
    }
}

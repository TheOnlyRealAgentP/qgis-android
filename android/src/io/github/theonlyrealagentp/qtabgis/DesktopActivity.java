// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.qtabgis;

import android.Manifest;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;

import org.qtproject.qt.android.QtDensity;
import org.qtproject.qt.android.bindings.QtActivity;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.lang.ref.WeakReference;
import java.nio.charset.StandardCharsets;

/** Runs the desktop application. Everything it reads from the environment has to be set before Qt loads. */
public class DesktopActivity extends QtActivity {
    @Override
    public void onCreate(Bundle state) {
        try {
            Install.link(this);
            File prefix = Install.prefix(this);
            String share = prefix + "/share", libs = getApplicationInfo().nativeLibraryDir;
            set("QGIS_PREFIX_PATH", prefix.getPath());
            set("PYTHONHOME", prefix + "/python");
            set("PYTHONNOUSERSITE", "1");
            set("GDAL_DATA", share + "/gdal");
            set("PROJ_DATA", share + "/proj");
            set("SSL_CERT_FILE", share + "/ssl/cacert.pem");
            set("CURL_CA_BUNDLE", share + "/ssl/cacert.pem");
            // A server that takes the call and then says nothing would hold the program for ever
            set("GDAL_HTTP_CONNECTTIMEOUT", "20");
            set("GDAL_HTTP_LOW_SPEED_TIME", "30");
            set("GDAL_HTTP_LOW_SPEED_LIMIT", "1");
            set("PGCONNECT_TIMEOUT", "20");
            // "Home" in the file dialogs and the Browser is the user's own storage; settings and caches stay inside the app.
            // Without file access it is Android/data/APP/files, which a computer can reach over USB.
            File own = getFilesDir(), reachable = getExternalFilesDir(null);
            boolean files = Build.VERSION.SDK_INT >= 30 ? Environment.isExternalStorageManager() : checkSelfPermission(Manifest.permission.WRITE_EXTERNAL_STORAGE) == PackageManager.PERMISSION_GRANTED;
            set("HOME", files ? "/sdcard" : (reachable != null ? reachable : own).getPath());
            set("XDG_CONFIG_HOME", own + "/config");
            set("XDG_DATA_HOME", own + "/data");
            set("XDG_CACHE_HOME", getCacheDir().getPath());
            if (files) shortcuts(new File(own, "config/QtProject.conf"));
            set("TMPDIR", getCacheDir().getPath());
            set("PATH", prefix + "/bin:" + System.getenv("PATH"));   // Processing starts GDAL's tools from here
            set("QGIS_WRENCH_EXECUTABLE", prefix + "/bin/pdal_wrench");      // point cloud tools
            set("QGIS_UNTWINE_EXECUTABLE", prefix + "/bin/untwine");
            set("LD_LIBRARY_PATH", libs);                            // ... and they need the app's libraries
            set("QT_ANDROID_ENABLE_RIGHT_MOUSE_FROM_LONG_PRESS", "1");   // a long press opens the right-click menus
        } catch (IOException | ErrnoException e) {
            Log.e("qTabGIS", "start-up", e);
        }
        super.onCreate(state);
        current = new WeakReference<>(this);
        findViewById(android.R.id.content).setOnApplyWindowInsetsListener(this::fit);
        density = getResources().getDisplayMetrics().density;
    }

    private float density;

    @Override
    public void onConfigurationChanged(Configuration to) {
        super.onConfigurationChanged(to);
        if (density == getResources().getDisplayMetrics().density) return;
        density = getResources().getDisplayMetrics().density;
        ViewGroup content = findViewById(android.R.id.content);
        content.postDelayed(() -> { if (content.getChildCount() > 0) QtDensity.update(this, content.getChildAt(0)); }, 300);
    }

    /** Android's status bar gives its strip of the screen to the program. Swiping down from the top edge shows it. */
    @Override
    public void onWindowFocusChanged(boolean focus) {
        super.onWindowFocusChanged(focus);
        if (focus) hideStatusBar();
    }

    private void hideStatusBar() {
        if (Build.VERSION.SDK_INT < 30) return;
        WindowInsetsController bars = getWindow().getInsetsController();
        if (bars == null) return;
        bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        bars.hide(WindowInsets.Type.statusBars());
    }

    /** The places listed at the side of every file dialog. Written once, so changes made there are kept. */
    private static void shortcuts(File conf) throws IOException {
        if (conf.exists()) return;
        conf.getParentFile().mkdirs();
        try (FileOutputStream out = new FileOutputStream(conf)) {
            out.write("[FileDialog]\nshortcuts=file:///sdcard, file:///sdcard/Documents, file:///sdcard/Download\n".getBytes(StandardCharsets.UTF_8));
        }
    }

    // Where the text cursor is, in pixels from the top of the program, and whether that is in the main window. From typingAt().
    private int cursor;
    private boolean inMainWindow = true;
    private int covered;                  // height of the part of the program behind the keyboard
    private static WeakReference<DesktopActivity> current = new WeakReference<>(null);

    /**
     * Android draws apps behind its own bars; a desktop window has to fit between them. The keyboard is another matter:
     * the main window gets smaller when enough of it is left, so that all of it stays in reach. A dialog, or a small
     * screen, keeps its size and moves up, just far enough to see the line that is being typed.
     */
    private WindowInsets fit(View v, WindowInsets w) {
        if (Build.VERSION.SDK_INT >= 30) {
            if (hasWindowFocus() && w.isVisible(WindowInsets.Type.statusBars())) v.post(this::hideStatusBar);   // Qt shows it again while starting
            Insets bars = w.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
            int keyboard = Math.max(bars.bottom, w.getInsets(WindowInsets.Type.ime()).bottom);
            boolean shrink = inMainWindow && v.getHeight() - bars.top - keyboard >= 480 * getResources().getDisplayMetrics().density;
            v.setPadding(bars.left, bars.top, bars.right, shrink ? keyboard : bars.bottom);
            covered = shrink ? 0 : keyboard - bars.bottom;
            slide();
            return WindowInsets.CONSUMED;
        }
        v.setPadding(w.getSystemWindowInsetLeft(), w.getSystemWindowInsetTop(), w.getSystemWindowInsetRight(), w.getSystemWindowInsetBottom());
        return w.consumeSystemWindowInsets();
    }

    /** Moves the program up behind the keyboard, or back. */
    private void slide() {
        ViewGroup content = findViewById(android.R.id.content);
        View program = content.getChildAt(0);
        if (program == null) return;
        int room = content.getHeight() - content.getPaddingTop() - content.getPaddingBottom() - covered;
        program.setTranslationY(covered > 0 ? -Math.max(0, Math.min(covered, cursor - room)) : 0);
    }

    /** From the program (qgstouchmode.cpp), whenever the text cursor moves or another window comes to the front. */
    public static void typingAt(int cursor, boolean inMainWindow) {
        DesktopActivity a = current.get();
        if (a != null) a.runOnUiThread(() -> {
            boolean other = a.inMainWindow != inMainWindow;
            a.cursor = cursor;
            a.inMainWindow = inMainWindow;
            if (other) a.findViewById(android.R.id.content).requestApplyInsets();
            a.slide();
        });
    }

    static { System.loadLibrary("qtabgis_environment"); }

    /** Android's own part of the process and the translated ARM part on Intel devices each have an environment. */
    private static void set(String name, String value) throws ErrnoException {
        Os.setenv(name, value, true);
        setNative(name, value);
    }

    /** android/native/environment.c */
    private static native void setNative(String name, String value);
}

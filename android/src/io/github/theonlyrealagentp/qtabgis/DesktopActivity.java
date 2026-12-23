// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.qtabgis;

import android.graphics.Insets;
import android.os.Build;
import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;
import android.view.View;
import android.view.WindowInsets;

import org.qtproject.qt.android.bindings.QtActivity;

import java.io.File;
import java.io.IOException;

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
            set("HOME", getFilesDir().getPath());
            set("TMPDIR", getCacheDir().getPath());
            set("PATH", prefix + "/bin:" + System.getenv("PATH"));   // Processing starts GDAL's tools from here
            set("LD_LIBRARY_PATH", libs);                            // ... and they need the app's libraries
            set("QT_ANDROID_ENABLE_RIGHT_MOUSE_FROM_LONG_PRESS", "1");   // a long press opens the right-click menus
        } catch (IOException | ErrnoException e) {
            Log.e("qTabGIS", "start-up", e);
        }
        super.onCreate(state);
        findViewById(android.R.id.content).setOnApplyWindowInsetsListener(DesktopActivity::fit);
    }

    /** Android draws apps behind its own bars; a desktop window has to fit between them and above the keyboard. */
    private static WindowInsets fit(View v, WindowInsets w) {
        if (Build.VERSION.SDK_INT >= 30) {
            Insets i = w.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(i.left, i.top, i.right, i.bottom);
            return WindowInsets.CONSUMED;
        }
        v.setPadding(w.getSystemWindowInsetLeft(), w.getSystemWindowInsetTop(), w.getSystemWindowInsetRight(), w.getSystemWindowInsetBottom());
        return w.consumeSystemWindowInsets();
    }

    private static void set(String name, String value) throws ErrnoException { Os.setenv(name, value, true); }
}

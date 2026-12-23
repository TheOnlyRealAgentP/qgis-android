// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.deskgis;

import android.os.Bundle;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;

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
        } catch (IOException | ErrnoException e) {
            Log.e("DeskGIS", "start-up", e);
        }
        super.onCreate(state);
    }

    private static void set(String name, String value) throws ErrnoException { Os.setenv(name, value, true); }
}

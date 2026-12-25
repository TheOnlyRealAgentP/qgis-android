// SPDX-License-Identifier: GPL-2.0-or-later
package io.github.theonlyrealagentp.qtabgis;

import android.content.Context;
import android.os.storage.StorageManager;
import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;

import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Where the desktop's files live, and how they get there from the APK. */
final class Install {
    interface Progress { void done(int files, int total); }

    private static final long ROOM = 20L << 20;

    /** Works as the "install prefix" the desktop build expects: share/, lib/, bin/, python/. */
    static File prefix(Context c) { return new File(c.getFilesDir(), "desktop"); }

    private static File stamp(Context c) { return new File(prefix(c), ".version"); }

    private static String read(InputStream in) throws IOException {
        try (BufferedReader r = new BufferedReader(new InputStreamReader(in, StandardCharsets.UTF_8))) {
            StringBuilder s = new StringBuilder();
            for (String line; (line = r.readLine()) != null; ) s.append(line).append('\n');
            return s.toString().trim();
        }
    }

    /** "id total": changes whenever the packed data changes. */
    private static String packed(Context c) throws IOException { return read(c.getAssets().open("desktop.version")); }

    static boolean needed(Context c) {
        try {
            return !stamp(c).exists() || !read(new FileInputStream(stamp(c))).equals(packed(c));
        } catch (IOException e) {
            return true;
        }
    }

    /**
     * Not even room for settings and QGIS's own small databases? Then a start ends in messages nobody can make sense of.
     * Android first clears what other apps have cached, if that helps.
     */
    static boolean full(Context c) {
        File d = c.getFilesDir();
        if (d.getUsableSpace() >= ROOM) return false;
        try {
            StorageManager storage = c.getSystemService(StorageManager.class);
            storage.allocateBytes(storage.getUuidForPath(d), ROOM);
        } catch (IOException | RuntimeException e) {
            return true;
        }
        return d.getUsableSpace() < ROOM;
    }

    /**
     * One at a time: whoever leaves during the set-up and comes back starts it again while the first one is still busy, and
     * two of them would delete each other's files. The second one waits, and finds the work done.
     */
    static synchronized void unpack(Context c, Progress progress) throws IOException {
        if (!needed(c)) return;
        try {
            copy(c, progress);
        } catch (IOException e) {
            delete(new File(c.getFilesDir(), "desktop.new"));     // half of it only fills the storage further
            throw e;
        }
    }

    private static void copy(Context c, Progress progress) throws IOException {
        String version = packed(c);
        int total = Integer.parseInt(version.split(" ")[1]), n = 0;
        File root = prefix(c), next = new File(c.getFilesDir(), "desktop.new");
        delete(next);
        String base = next.getCanonicalPath() + File.separator;
        byte[] buf = new byte[1 << 16];
        try (ZipInputStream zip = new ZipInputStream(new BufferedInputStream(c.getAssets().open("desktop.zip"), 1 << 18))) {
            for (ZipEntry e; (e = zip.getNextEntry()) != null; ) {
                File f = new File(next, e.getName());
                if (!f.getCanonicalPath().startsWith(base)) throw new IOException("bad entry " + e.getName());
                if (e.isDirectory()) { f.mkdirs(); continue; }
                f.getParentFile().mkdirs();
                try (FileOutputStream out = new FileOutputStream(f)) {
                    for (int k; (k = zip.read(buf)) > 0; ) out.write(buf, 0, k);
                }
                if (f.getName().endsWith(".so")) f.setReadOnly();   // Android only loads read-only code
                if (++n % 50 == 0) progress.done(n, total);
            }
        }
        if (n != total) throw new IOException("unpacked " + n + " of " + total + " files");
        try (FileOutputStream out = new FileOutputStream(new File(next, ".version"))) {
            out.write(version.getBytes(StandardCharsets.UTF_8));
        }
        // Settings and plugins are kept elsewhere, so the old copy can go.
        delete(root);
        if (!next.renameTo(root)) throw new IOException("could not move the new files into place");
        progress.done(total, total);
    }

    /** Links that point into the APK's library folder, which moves on every update. */
    static void link(Context c) throws IOException, ErrnoException {
        String libs = c.getApplicationInfo().nativeLibraryDir;
        symlink(libs, new File(prefix(c), "lib"));
        File bin = new File(prefix(c), "bin");
        bin.mkdirs();
        for (String tool : read(c.getAssets().open("desktop.tools")).split("\n")) {
            String[] n = tool.split("=");   // "gdalwarp", or "gdal_merge.py=python3": another name for the same program
            if (!tool.isEmpty()) symlink(libs + "/libtool_" + n[n.length - 1] + ".so", new File(bin, n[0]));
        }
    }

    private static void symlink(String target, File link) throws ErrnoException {
        try {
            if (Os.readlink(link.getPath()).equals(target)) return;
            Os.remove(link.getPath());
        } catch (ErrnoException e) {
            if (e.errno != OsConstants.ENOENT) throw e;
        }
        Os.symlink(target, link.getPath());
    }

    private static void delete(File f) {
        boolean isLink = false;
        try { isLink = OsConstants.S_ISLNK(Os.lstat(f.getPath()).st_mode); } catch (ErrnoException e) { return; }
        File[] children = isLink ? null : f.listFiles();
        if (children != null) for (File child : children) delete(child);
        f.delete();
    }

    private Install() { }
}

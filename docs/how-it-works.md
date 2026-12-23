# How it works

QGIS is a C++ and Python desktop program. This repository doesn't fork it: it builds the official
source for Android and adds the parts a phone operating system needs.

```
 qgis.org tarball ──► patches/ ──► build-qgis.sh ──► libqgis_app.so, libprovider_*.so, _core.so …
 qt.io, python.org, vcpkg ports ──► setup-tools.sh, build-deps.sh, build-pyqt.sh ──► libraries
                                              │
                                      collect.py (rename, trim, check)
                                              │
                               android/ (Java shell) ──► APK / AAB
```

## 1. Starting up

Android runs a Java class, not a program with `main()`. `SetupActivity` opens first. It unpacks QGIS's
data once, asks for file access, then hands over to `DesktopActivity`, which tells QGIS where everything
is before any of its code loads:

```java
// android/src/.../DesktopActivity.java
set("QGIS_PREFIX_PATH", prefix.getPath());
set("PYTHONHOME", prefix + "/python");
set("GDAL_DATA", share + "/gdal");
set("PROJ_DATA", share + "/proj");
set("PATH", prefix + "/bin:" + System.getenv("PATH"));   // Processing starts GDAL's tools from here
```

QGIS already reads `QGIS_PREFIX_PATH`, so its own path code is unchanged. After that,
`super.onCreate()` lets Qt load `libqgis.so` and call the same `main()` the desktop uses.

## 2. Where files live

| Desktop Linux | Android |
|---|---|
| `/usr/share/qgis` | `files/desktop/share/qgis` |
| `/usr/lib/qgis/plugins` | `files/desktop/lib`, a link to the app's library folder |
| `/usr/bin/gdalwarp` | `files/desktop/bin/gdalwarp`, a link to `libtool_gdalwarp.so` |
| `~/.local/share/QGIS` | `files/QGIS`, kept across updates |

Two of those are links because of Android's rules. Programs may only run from the library folder, only
files called `lib*.so` are installed there, and the folder moves on every update. So the links are
remade at each start:

```java
// android/src/.../Install.java
symlink(libs, new File(prefix(c), "lib"));
for (String tool : read(c.getAssets().open("desktop.tools")).split("\n")) {
    if (!tool.isEmpty()) symlink(libs + "/libtool_" + tool + ".so", new File(bin, tool));
}
```

An update unpacks into `desktop.new` and swaps it in only when every file is there, so an interrupted
update can't leave half an installation.

## 3. Changes to QGIS

All of them are in `patches/`. The two that matter most:

**Plugins and web map dialogs didn't load.** QGIS's Android filter expected names ending in
`provider.so`; its libraries are called `libprovider_wms.so`.

```diff
 #elif defined( ANDROID )
-  mLibraryDirectory.setNameFilters( QStringList( "*provider.so" ) );
+  mLibraryDirectory.setNameFilters( QStringList( "*provider_*.so" ) );
```

**Open and save.** Android's file picker returns `content://` links, which GDAL can't open. Qt's own
dialogs show real folders:

```diff
+#if defined( ANDROID )
+  QCoreApplication::setAttribute( Qt::AA_DontUseNativeDialogs, true );
+#endif
```

## 4. Python, plugins and Processing

Plugins need CPython, PyQt6 and QGIS's own bindings, all compiled for ARM.

PyQt6's build normally runs small test programs to see which Qt features exist, which is impossible when
building for another device. Those programs contain only `#if` checks, so `pyqt_android.py` lets the
Android compiler answer them:

```python
done = subprocess.run([CXX, '-E', '-P', *FLAGS, path], capture_output=True, text=True)
main = done.stdout[done.stdout.rindex('int main('):]
found = re.findall(r'(if \(sizeof[^;]*?\)\s*)?out << "([^"]*)"', main)
```

The result for Android is that only `PyQt_XCB` and `PyQt_Wayland` are off.

## 5. Packing

`collect.py` starts from QGIS and follows every library's dependencies. Android ignores versioned names, so
they are renamed and every reference is updated:

```python
def plain(name):
    """libfoo.so.1.2 -> libfoo.so ; foo.so -> libfoo.so"""
    name = re.sub(r'\.so(\.\d+)+$', '.so', name)
    name = name if name.startswith('lib') else 'lib' + name
    return RENAME.get(name, name)
```

It stops with an error if a library is missing, and lists any that aren't aligned to 16 KB pages, which
Google Play requires.

## 6. What differs from desktop QGIS

| Feature | Why |
|---|---|
| HTML frames in layouts, HTML to PDF, documentation panel | Need Qt WebEngine, which doesn't exist for Android |
| GRASS tools | GRASS is a separate program that hasn't been ported |
| OpenCL acceleration | Off for now |

QField's build removes three Processing tools (snap geometries, B3DM to glTF, glTF to vector). This one keeps them.

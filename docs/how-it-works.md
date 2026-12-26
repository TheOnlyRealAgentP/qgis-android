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

On Chromebooks and emulators with an Intel processor, Android translates ARM programs while they run. The translated
part has a C library and an environment of its own, so it saw none of these values and started without Python and
plugins. A few lines of C set them there as well:

```c
// android/native/environment.c
const char *n = (*env)->GetStringUTFChars(env, name, 0), *v = (*env)->GetStringUTFChars(env, value, 0);
if (n && v)
  setenv(n, v, 1);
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

"Home" in the file dialogs is the shared storage. If someone refuses file access it is `Android/data/<app>/files`, which
needs no permission and can still be reached from a computer over USB.

Two of those are links because of Android's rules. Programs may only run from the library folder, only
files called `lib*.so` are installed there, and the folder moves on every update. So the links are
remade at each start:

```java
// android/src/.../Install.java
symlink(libs, new File(prefix(c), "lib"));
for (String tool : read(c.getAssets().open("desktop.tools")).split("\n")) {
    String[] n = tool.split("=");   // "gdalwarp", or "gdal_merge.py=python3": another name for the same program
    if (!tool.isEmpty()) symlink(libs + "/libtool_" + n[n.length - 1] + ".so", new File(bin, n[0]));
}
```

Scripts are not programs, so Android won't start `gdal_merge.py`. A small one written in C stands in for all of
them. It looks at the name it was started with and runs that module, or acts as plain `python3` for plugins:

```c
// android/native/python3.c
if (strncmp(name, "python", 6) == 0)
  return Py_BytesMain(argc, argv);
snprintf(module, sizeof module, "osgeo_utils.%s", name);
```

An update unpacks into `desktop.new` and swaps it in only when every file is there, so an interrupted
update can't leave half an installation.

People don't always wait for that. Who leaves during the set-up and comes back would start a second one, and the two would delete each
other's files. So there is only ever one, and the second visitor waits for it:

```java
static synchronized void unpack(Context c, Progress progress) throws IOException {
    if (!needed(c)) return;
```

After an update, Android's list of recent apps opens the desktop directly, past the set-up: the new program would run with the old
data. `Factory.java` lets the set-up take the desktop's place until the data is there:

```java
if (name.equals(DesktopActivity.class.getName()) && Install.needed(app)) name = SetupActivity.class.getName();
```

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

### One copy of every type

C++ describes each class in a small record, and `catch` and `dynamic_cast` compare the addresses of those records.
Desktop Linux merges the copies that different libraries carry. Android gives every library that is loaded
separately its own. A rule-based style then "doesn't implement a graphical interface", and a plugin gets
`Exception: unknown` in place of a QGIS error. The four main libraries are therefore marked global, so all
others use their copy:

```cmake
# patches/common/0015
target_link_options(${_lib} PRIVATE "LINKER:-z,global")
```

## 4. Touch

QGIS expects a mouse, a wheel and a right button. `qgis-additions/src/gui/qgstouchmode.cpp` gives fingers
the same reach, and leaves mouse and pen events alone. It is one event filter for the whole application,
on by default, with a switch at **View ▸ Touch Mode**.

| Fingers | What happens |
|---|---|
| Tap, double tap | Click, double click |
| One finger on a map or layout | Works the current tool: pan, select, digitize, measure |
| Two fingers | Move and zoom, whatever the tool |
| Two-finger tap | Zoom out |
| Long press | Right click: finishes a line, opens a layer's menu |
| Swipe on a list, table, panel or code | Scrolls it |
| Hold a moment, then move | Drags, for example to reorder layers |
| Back | Closes the menu or window in front, puts a floating panel back, or cancels the tool. It never quits |

When a finger comes down on a list, nobody knows yet whether it is a tap, a swipe, a drag or a long press.
So the press is kept back until the finger tells:

```cpp
case State::Pending:
  if ( distance( mPress->globalPosition(), global ) <= MOVE_DISTANCE )
    return true;                                    // still only wobbling
  mHoldTimer.stop();
  if ( mArea && mPressed.elapsed() < DRAG_DELAY )   // moved at once: scroll
  {
    mState = State::Scrolling;
    toScroller( QScroller::InputMove );
    return true;
  }
  toScroller( QScroller::InputRelease );
  deliverPress();                                   // held first: hand the press on, and drag
  return false;
```

On a map, both fingers' place on the ground has to stay under them. The picture follows the fingers, and
QGIS is asked for the new extent once, when they lift:

```cpp
const QgsPointXY from = mapToPixel->toMapCoordinates( mPinchStart.x(), mPinchStart.y() );
const QgsPointXY to = mapToPixel->toMapCoordinates( mPinchCenter.x(), mPinchCenter.y() );
QgsRectangle extent = canvas->mapSettings().extent();
extent.scale( 1 / scale, &from );
extent += QgsVector( ( from.x() - to.x() ) / scale, ( from.y() - to.y() ) / scale );
canvas->setExtent( extent, true );
```

### Sizes

QGIS should look as it does on a computer, and still work with a finger. The two don't have to be the same size. Text, icons,
rows and margins are those of a desktop, set in one place by the application style (`patches/*/0012-touch-mode.patch`,
`0032`), so every dialog and plugin follows. Text grows with Android's own font size setting.

What is thin on a desktop is hard to hit. The borders between panels stay thin, but a finger that comes down up to 8 points
beside one still gets it. Moving across the border resizes, moving along it scrolls the list as usual:

```cpp
const bool nearHandle = handleNear( widget, global );   // a border within HANDLE_REACH
```

On a phone held upright the panels at the side take at most 42% of the width, so that the map stays the largest part. Turned
sideways, they get their own width back. Whoever drags the border decides for themselves.

![The same map on a phone, upright and sideways](images/qgis-4.4.1-phone.jpg)

### Tests

`tests/touch` runs the same source on a computer, with real Qt touch events:

```bash
qt-cmake -S tests/touch -B build/touch -G Ninja && cmake --build build/touch && ctest --test-dir build/touch
```

### Windows and the keyboard

Android draws no frames around windows, so dialogs had no title and couldn't be moved or closed with a tap. Touch
mode adds a title bar, opens large dialogs at 80% of the screen or more, and keeps them on it.

The on-screen keyboard takes half of the screen. On a large tablet the main window gets smaller, so that all of it stays
in reach. A dialog, or the window of a small tablet, would have nothing left. That one keeps its size and moves up, just
far enough to see the line that is being typed. The C++ side tells where the text cursor is, `DesktopActivity.java` moves the window:

```java
int room = content.getHeight() - content.getPaddingTop() - content.getPaddingBottom() - covered;
program.setTranslationY(covered > 0 ? -Math.max(0, Math.min(covered, cursor - room)) : 0);
```

The panels together ask for more height than a small window has, and it would lose its lower end, where the typing
happens. Once the keyboard has been seen, the panels share what there is:

```cpp
connect( QGuiApplication::inputMethod(), &QInputMethod::visibleChanged, window, [window] {
  window->setMinimumHeight( 1 );
```

Small tablets have the same problem with the width. A window that once asked for more than the screen has would keep
its right side out of reach, so it is set back to the screen's width. A narrow status bar leaves out its captions, and
below 900 points magnifier and rotation too:

```cpp
const int width = window->screen()->availableGeometry().width();
if ( window->width() > width )
{
  window->setMinimumWidth( 1 );      // its parts share what there is
  window->resize( width, window->height() );
}
```

Layouts, the Model Designer and a second map open in windows of their own, as large as the screen. Without a frame there was
no way out of them. *Back* closes them, and there is a **Close** button at the top right.

The program follows when the screen changes: rotation, split screen, Android's screen zoom, dark theme in the middle of a session.
Two things had to be added for that. Qt 6.11 can ask for the new pixel density a moment before Android has it, and never asks
again; `QtDensity.java` tells it once more. And QGIS sets some of its colors once, at the start, so they are set again when the theme changes.

### Typing

Android hands over typed text while its own thread waits for the app. If that text opens a window, such as
the Python console's list of suggestions, Qt 6.11 asks the waiting thread for a surface to draw on, sees it
can't have one, and aborts. `patches/qtbase/0001` asks for it and carries on; the window is drawn when the
surface arrives.

```diff
 if (!protector.acquire()) {
-    qFatal("Failed to acquire deadlock protector for %s.", funcName);
+    createSurface();
     return m_eglSurface;
 }
```

## 5. Unsaved work

Desktop systems ask before they end a program. Android doesn't: an app in the background is stopped as soon as the memory is
needed, and QGIS would lose everything since the last save. `qgis-additions/src/app/qgssessionkeeper.cpp` makes a copy whenever the
app goes to the background, and every three minutes. It holds the project, the contents of temporary layers and the edits
that were not committed yet. Saving or closing the project deletes it. If it is still there at the next start, QGIS asks:

![The question after a session that Android ended](images/qgis-4.4.1-restore-your-work.jpg)

Android can also stop the app while it writes. So the copy is written to a new folder first, and takes the old one's place in one step:

```cpp
if ( QDir().mkpath( fresh ) && write( fresh ) )
{
  QDir( mFolder ).removeRecursively();
  QDir().rename( fresh, mFolder );
}
```

Restored edits are edits again, in an open editing session: they can be undone, saved or thrown away. Temporary layers with more than
300,000 features in total are left out, because Android gives an app only a few seconds after it leaves the screen. A message names them after the restore.

## 6. Python, plugins and Processing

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

NumPy, SciPy, pandas, matplotlib, shapely, pyproj, Pillow, psycopg2 and lxml come with the app, because Android can't
compile them on the spot. `build-python-packages.sh` builds them.

### Plugins written for Qt 5

QGIS 3.44 runs on Qt 5 on most desktops, and its plugins are written for that. This build has only Qt 6, where
many names moved: `Qt.AlignLeft` became `Qt.AlignmentFlag.AlignLeft`, `QAction` left `QtWidgets`, `exec_()` is gone.
Half of the popular plugins stopped at their first line. `qt5names.py` puts the old names back before any plugin is
loaded. The second line lets `start("prog a b")` split the text into program and arguments again:

```python
_same(m.QProcess, "error_", "error")
m.QProcess.start = _start(m.QProcess.start, m.QProcess.startCommand)
_new(m.QTextStream, "setCodec", _set_codec)
```

Of the 160 most downloaded plugins for 3.44, 130 load with it, about twice as many as without. The current version
doesn't have this layer: QGIS 4 plugins use the new names.

## 7. Packing

`collect.py` starts from QGIS and follows every library's dependencies. Android ignores versioned names, so
they are renamed and every reference is updated:

```python
def plain(name):
    """libfoo.so.1.2 -> libfoo.so ; foo.so -> libfoo.so"""
    name = re.sub(r'\.so(\.\d+)+$', '.so', name)
    name = name if name.startswith('lib') else 'lib' + name
    return RENAME.get(name, name)
```

Six libraries have the same name as one of Android's own: `curl`, `jpeg`, `lz4`, `lzma`, `tinyxml2` and `xml2`. Inside the
app that is no problem. But a program it starts looks in the app's folder first, and hands ours to Android's
libraries, which then don't load. `gdalwarp` ended before it began. They are called `libxml2_app.so` and so on now.

Compilers write the full name of every source file into a library, and with it the name of whoever built it. The
names are replaced by others of the same length, so nothing inside the library moves. If one is left, packing stops:

```python
SWAP = {home: home[:-len(user)] + (b'build' * len(user))[:len(user)], kernel: b'x86_64'.ljust(len(kernel))}
if home in blob or b'/' + user + b'/' in blob:
    sys.exit(f'{p} still names the user of this computer')
```

It stops with an error if a library is missing, and lists any that aren't aligned to 16 KB pages, which
Google Play requires.

QGIS 3 draws maps as if every monitor had 72 dots per inch, unless told to look. On a tablet that makes labels tiny
and the scale wrong, so `collect.py` turns on its own option for it, *Respect screen DPI*. QGIS 4 does that by itself.

## 8. Stress tests

`tests/stress` tries to break the app: on an emulator, or on a tablet with nothing important in it. Each stage runs inside the
real app and notes every test before it starts, so a crash is found even when nothing is left to report it. The driver then
starts the app again and goes on with the next test.

| Stage | What it does |
|---|---|
| `upstream` | QGIS's own tests of the Processing tools, compared with the answers in QGIS's source |
| `ui` | Presses every menu and toolbar entry with each kind of layer, opens every tool and turns every page of the settings. A window larger than the screen or a button outside it is a failure |
| `map` | Taps, double taps and drags, also on a turned map: the place under the finger has to stay there |
| `fuzz` | Opens files that were cut off, emptied or changed at random: vector, raster, mesh, point cloud, tiles, projects, styles |
| `heavy` | A million points, a raster of 400 megapixels, 400 layers, an A0 sheet at 1200 dpi, 60,000 undo steps, files deleted while they are open; and the same thing many times, to see if memory grows |
| `full` | A full storage while projects, edits, tool results and pictures are being saved |
| `net` | Online layers from servers that answer with rubbish, half an answer, an error, too slowly or never |
| `life.sh` | What Android does to an app: rotation, home, screen off, dark theme, font size, screen zoom, low memory, no network, and thousands of random taps |
| `session.sh` | Unsaved work of every kind, then Android stops the app. Afterwards each value is compared |

```bash
cd tests/stress
adb push . "/sdcard/Documents/stress/stress"                   # and QGIS's tests/testdata beside it
TAP="1400 1374" ./run.sh emulator-5580 $APP setup /sdcard/Documents/stress     # once: types one line into the Python console
./run.sh emulator-5580 $APP ui /sdcard/Documents/stress
./life.sh emulator-5580 $APP
```

Build 9 on an emulated tablet with 4 GB of memory, after the corrections below:

| Stage | 4.4.1 | LTS |
|---|---|---|
| `ui` | 1,938 passed | 1,972 passed |
| `fuzz` | 1,817 passed | 1,790 passed |
| `net` | 118 passed; one test was wrong itself | 119 passed |
| `full` | 19 passed | 19 passed |
| `heavy`, on build 10 | 36 passed | 36 passed |

The touch code's own tests: 20 of 20. The first four stages ran before the last changes to sizes and panels, and have not been
repeated in full on build 11 yet. In build 9 GeoTIFFs compressed with ZSTD, WebP or LERC didn't work, because the TIFF library was built without them; the
`heavy` stage found it, and now writes and reads each kind of compression. An A0 sheet at 1200 dpi is refused with a message when the
device hasn't enough memory for it. No test can show that a program has no errors left: reports are welcome.

What it found, and what was done about it:

| Found | Now |
|---|---|
| 400 layers on a large tablet used so much memory that Android ended the app; adding them took minutes | All layers share one picture, and the panel is painted once (patches 0033, 0034): 9 seconds and 244 MB |
| Damaged mesh and point cloud files ended the app | They are refused with a message (patches 0020, 0021) |
| Interpolation gave values like 1e18 where the desktop reports an error; some results differed in the last digits | Same rounding as on a desktop: `-ffp-contract=off`, patch 0019 |
| Work was lost when Android stopped the app | [Kept and offered again](#5-unsaved-work) |
| A plugin was switched off when Android stopped the app during its start | Only after two such starts in a row (patch 0023) |
| A poster too large for the memory ended the app | A message asks for a lower resolution (patch 0025) |
| Meshes and rasters with one single value, and the first tap of the measuring tool in degrees, ended the app, on ARM processors only | A normal number of decimals (patch 0028) |
| The sign-in page of a hotel network, in place of an ArcGIS map, ended the app | An error message (patch 0029) |
| A damaged netCDF file of 4 KB took 4 GB of memory | Refused at once (`deps/ports/netcdf-c/damaged-header.patch`) |
| Saving a project on a full storage lost the old project too | The old one stays until the new one is complete and on the storage (patches 0026, 0030) |
| Saving edits on a full storage took minutes and could store features twice | It stops at the first failure (patch 0027), and what was reported as not saved doesn't come back later (`deps/ports/sqlite3/failed-commit-stays-failed.patch`) |
| Nothing said that the storage was full, and Android loses what is written then | A warning above the map below 100 MB, and a clear message when the app starts without any room |
| A database server that never answers held the app | It gives up after 20 seconds; web servers that stop answering, after 30 |
| Leaving during the set-up, or opening the app from the recent apps after an update, left it half unpacked or with old files | One set-up at a time, and always before the program starts (`Factory.java`) |
| Messages above the map were cut off after one line | Up to four lines |
| No way out of a second map window or the Model Designer | *Back* and a **Close** button |
| Half of the program stayed light when Android turned dark | All of it follows |
| A part of the screen stayed empty after a change of the screen zoom | `QtDensity.java` |
| The line being typed could be behind the keyboard | The program moves up |

## 9. What differs from desktop QGIS

| Feature | Why |
|---|---|
| HTML frames in layouts, HTML to PDF, documentation panel | Need Qt WebEngine, which doesn't exist for Android |
| GRASS tools | GRASS is a separate program that hasn't been ported |
| OpenCL acceleration | Off for now |
| 3D view | Its shaders are written for desktop OpenGL |

QField's build removes three Processing tools (snap geometries, B3DM to glTF, glTF to vector). This one keeps them.

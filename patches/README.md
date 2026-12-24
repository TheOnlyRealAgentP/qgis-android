Applied in name order: `common/` to both versions, then the folder for that version.

`common/0001`, `qgis-4.4/0001` and `qgis-4.4/0002` come from QField (GPL-2.0-or-later, OPENGIS.ch).
QField's `processing.patch` is left out on purpose: it removes three Processing tools
(snap geometries, B3DM to glTF, glTF to vector) that desktop QGIS has.

`common/0004` turns off a dummy X11 method in the Python bindings; Android's Qt has no `XEvent`.

`0005` removes an old Android workaround that ignored a layer's text encoding when reading field names.

`0006` stops Android from asking for the desktop Linux services (D-Bus notifications, file manager). Qt counts Android as Linux, but that class is not built for it.

`0007` takes the OpenGL ES header in the 3D code; the clip-plane limit has the same number under another name there.

`0008` keeps the plugin folder Qt sets up on Android. The desktop code rebuilds that list from a path on the build computer.

`0009` (LTS only) brings two later upstream changes back: owned pointers returned to Python are marked movable, which current sip requires, and a flag is printed as a number, which Qt 6.11 requires.

`0010` asks for OpenGL ES on Android instead of desktop OpenGL 4.3, which Android does not have. Without this every window with a map or web view in it stays blank. The program asks for version 3.0, so older tablets work too; the 3D view needs 3.2.

`0011` gives the code editors Android's fixed-width font at the size of the rest of the app. The desktop default comes out tiny there.

`0012` connects touch mode: the menu switch, the toolbar and the larger sizes. The code itself is in `qgis-additions/`, because it is the same new file for both versions.

`qtbase/0001` keeps the app alive when typing on the on-screen keyboard opens a window. Only Qt's Android platform plugin is rebuilt for it (`build-qt-libs.sh qtforandroid`).

`qtbase/0002` gives hints in empty boxes and links a color that can be read on Android's dark theme. Qt left both at the light theme's values.

`qtbase/0003` stops Qt from showing the status bar again each time a window opens. The app decides that itself.

`qtbase/0004` keeps typed keys in order. Opening a window made Qt deliver every waiting key at once, in the middle of the key that opened it. In the Python console, closing brackets then landed in the wrong place.

`qscintilla/0001` keeps the window of a code hint until it has finished opening. Opening it lets the next typed key in, which closes it again. It was then deleted while still in use, and the app crashed. Two hints can overlap that way, so the patch keeps a list.

`0013` (LTS only) loads the Qt 5 names for older plugins, see [how it works](../docs/how-it-works.md#plugins-written-for-qt-5). `0014` fits the welcome page, panels and dialogs to the screen and to fingers.

`common/0015` makes all libraries share one copy of QGIS's C++ type descriptions, see [how it works](../docs/how-it-works.md#one-copy-of-every-type).

`0016` lists the general `QgsException` first. SIP 6.17 writes that list to the code in reverse, so it came to be caught before the specific ones, and `except QgsCsException` in a plugin never matched.

`0017` gives the scroll bar beside the pages of a dialog its normal color. That list is see-through, and Qt took "no color" for black.

`0018` adds *Privacy Policy* to the Help menu, on Android only. Google Play wants the policy to be reachable inside the app, so the first-start screen links it too.

`python/scipy.patch` leaves out a call that Android only has from version 16 on.

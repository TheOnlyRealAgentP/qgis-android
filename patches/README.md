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

`0019` (4.4 only) calls a matrix singular when it nearly is. GSL waits for a pivot of exactly zero; with ARM's rounding that zero comes out as 1e-16, and interpolation through points on one line gave values like 1e18 in place of an error. The LTS has no such code.

`0020` and `0021` keep a damaged mesh or point cloud file from ending the program. Such a file is refused with a message now, or read as far as it makes sense. Found by changing and cutting real files at random, see [stress tests](../docs/how-it-works.md#8-stress-tests).

`0022` keeps unsaved work when Android stops the app, see [how it works](../docs/how-it-works.md#5-unsaved-work). The code itself is in `qgis-additions/`.

`0023` switches a plugin off only when two starts in a row ended while it was loading. QGIS does it after one, but on Android a start also ends when somebody swipes the app away.

`0024` (4.4 only) shows the notice about DB Manager once instead of at every start.

`0025` refuses to draw a picture that doesn't fit into the free memory. Android hands out more memory than there is and ends the app once it is used. Now QGIS's own message appears and asks for a lower resolution.

`0026` keeps the old project when saving fails. QGIS emptied or removed the old file before the new one was complete, so a full storage cost both. The new file is now written beside the old one and takes its place at the end.

`0030` checks that a saved project really is on the storage before it replaces the old one. In Android's shared folders, writing to a full storage doesn't fail. The data is dropped later, and only a program that asks (`fsync`) hears about it.

`common/0027` stops saving edits at the first failure. QGIS went on with every remaining feature. On a full storage SQLite has ended the transaction by then, so the rest was saved one by one, and once more at the next try.

`0028` shows a sensible number of decimals when all values are equal, or a distance is zero. The formula gives infinity there. Turned into an integer that is "the default" on Intel processors, but two billion on ARM, and writing that many digits ended the app.

`0029` adds a missing `return` after an error in the legend of an ArcGIS map layer. The sign-in page of a hotel network was enough to end the app.

`0031` counts the features again after a commit has failed. GDAL still included the ones that had been taken back.

`0032` gives QGIS the sizes it has on a computer: the text size Android itself uses instead of Qt's, which is a third larger, and toolbar icons of 24 pixels instead of 32. The sizes themselves are in `qgstouchmode.cpp`.

`0033` draws maps with very many layers one layer after the other. QGIS keeps a full picture of each layer, 22 MB on a large tablet, and Android ended the app at a few hundred. When the pictures would take more than a fifth of the memory, all layers share one.

`0034` paints the Layers panel once when many layers are added together, not once for each of them. On the test device, adding 20 layers took 3 seconds and now takes 0.1.

`0035` leaves room for the icons of the settings tree in a narrow window. Only their left edge could be seen.

`0036` (4.4 only) leaves out most of the margins of the welcome page beside the panels of a phone.

`0037` keeps the place under the finger when two taps zoom in. QGIS centres the map at the first tap, zooms at the second and centres again when the finger is lifted, so the map ended somewhere else. The `map` stage of `tests/stress` checks it.

The library netCDF has a patch of its own, `deps/ports/netcdf-c/damaged-header.patch`. A damaged file of 4 KB can claim a name of 4 GB, and the library asked for that much memory. Now a count is compared with the size of the file first.

SQLite has one too, `deps/ports/sqlite3/failed-commit-stays-failed.patch`. When a commit fails while the file is being synced, and the file is closed while the storage is still full, the changes came back at the next opening, although the program had reported them as not saved. Saving again then stored them twice.

`python/scipy.patch` leaves out a call that Android only has from version 16 on.

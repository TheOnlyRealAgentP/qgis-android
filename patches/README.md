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

`0010` asks for OpenGL ES 3.2 on Android instead of desktop OpenGL 4.3. Android has no desktop OpenGL, so without this every window with a map or web view in it stays blank.

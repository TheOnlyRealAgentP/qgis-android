# QGIS desktop on Android (unofficial port)

An unofficial build of the full QGIS desktop application for Android tablets.
Not made, endorsed or supported by the QGIS project. QGIS itself: https://qgis.org

Two apps are built from the same scripts:

| App | QGIS version |
|---|---|
| Current release | 4.4.1 |
| Long-term release | 3.44.17 |

The QGIS source is not copied into this repository. `scripts/fetch-sources.sh` downloads the
official release, checks its SHA-256, and the small changes needed for Android are kept as
patches in `patches/`. Exact versions of everything are in `versions.env`.

![QGIS 4.4.1 with an OpenStreetMap layer on a Galaxy Tab S11 Ultra](docs/images/qgis-4.4.1-openstreetmap-tablet.png)

*QGIS 4.4.1 running natively on a Galaxy Tab S11 Ultra. A real screenshot, cropped to the app.*

**Status:** QGIS 4.4.1 starts on the tablet, shows the full desktop and draws online maps. The LTS (3.44.17) builds and installs, but hasn't been tested on a device yet. The 3D view compiles but doesn't draw yet: its shaders are still for desktop OpenGL.

## License

GPL-2.0-or-later, the same as QGIS. QGIS is a trademark of QGIS.ORG.

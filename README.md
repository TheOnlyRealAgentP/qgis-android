# TabGIS: QGIS desktop on Android (unofficial port)

An unofficial build of the full QGIS desktop application for Android tablets.
Not made, endorsed or supported by the QGIS project. QGIS itself: https://qgis.org

Two apps are built from the same scripts:

| App | QGIS version |
|---|---|
| TabGIS | 4.4.1, the current release |
| TabGIS LTS | 3.44.17, the long-term release |

The QGIS source is not copied into this repository. `scripts/fetch-sources.sh` downloads the
official release, checks its SHA-256, and the small changes needed for Android are kept as
patches in `patches/`. Exact versions of everything are in `versions.env`.

![A 100-year flood depth map open in QGIS 4.4.1](docs/images/qgis-4.4.1-flood-map-tablet.jpg)

*QGIS 4.4.1 on a Galaxy Tab S11 Ultra, with a flood depth map. All pictures are real screenshots, cropped to the app.*

| Print layouts, exported to PDF on the tablet | The Processing toolbox |
|---|---|
| ![Print layout](docs/images/qgis-4.4.1-print-layout-tablet.jpg) | ![Processing toolbox](docs/images/qgis-4.4.1-processing-tablet.jpg) |

| A flood map in three taps: river, how much water, *Map the flood* | The LTS with a topographic map |
|---|---|
| ![HAND Flood Modeler, easy mode](docs/images/qgis-4.4.1-easy-flood.jpg) | ![Topographic map](docs/images/qgis-3.44.17-topography.jpg) |

<img src="docs/images/qgis-3.44.17-phone-flood.jpg" width="300" alt="The LTS on a phone-sized screen, with the flood panel below the map">

*These three come from the same app packages on an emulated tablet and an emulated phone.*

## What works

| | 4.4.1 | 3.44.17 LTS |
|---|---|---|
| Opens projects, draws maps and online layers | Yes | Yes |
| Print layouts and PDF export | Yes, 17 sheets made on the tablet | Yes |
| Processing toolbox, Python console, plugins | Yes | Yes; 130 of the 160 most downloaded plugins load |
| [Touch mode](docs/how-it-works.md#4-touch) | Yes | Yes |
| Small tablets, portrait, Intel processors as in many Chromebooks | Tried on an emulator | Same |
| 3D view | No: its shaders are still for desktop OpenGL | No |
| GRASS, web pages in layouts | No | No |

## Install it

Download the APK from the Releases page on the tablet and tap it. It needs a 64-bit ARM device with Android 9 or
later and about 1 GB of free space. Both apps can be installed side by side. The first start unpacks QGIS's data
once and then asks for access to files, so projects can stay in your own folders.

The three [hydrology plugins](https://github.com/TheOnlyRealAgentP/qgis-hydrology-plugins) are included and switched on.

## Build it

```bash
scripts/build-qt-libs.sh qtkeychain qscintilla qca qwt qtforandroid   # Qt add-ons
scripts/build-qgis.sh current                                         # or: lts
scripts/package.sh current apk                                        # or: aab, for Google Play
```

That is after `setup-tools.sh`, `fetch-sources.sh`, `build-deps.sh` and the Python scripts have run once;
each says at its top what it does and what it needs. The first build takes hours, mostly GDAL and PyQt.

[How it works](docs/how-it-works.md) explains each part with its code. [patches/](patches/README.md) lists every
change to QGIS, Qt and QScintilla.

## Author and license

Port by Harrison Stewart. QGIS is made by the [QGIS community](https://qgis.org); the first Android patches come from
[QField](https://github.com/opengisch/QField) (OPENGIS.ch).

GPL-2.0-or-later, the same as QGIS. QGIS is a trademark of QGIS.ORG.

#!/usr/bin/env python3
"""The Play Store text of both apps, from one source, checked against Google's length limits."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPS = {
    'qtabgis': dict(title='qTabGIS: Desktop GIS', version='4.4.1', kind='the current release',
                    short='The full QGIS desktop on your Android tablet. An unofficial port.',
                    other='Prefer the version that changes least? qTabGIS LTS is built from the long-term release.'),
    'qtabgis-lts': dict(title='qTabGIS LTS: Desktop GIS', version='3.44.17', kind='the long-term release',
                        short='The long-term QGIS desktop on your Android tablet. An unofficial port.',
                        other='Want the newest features instead? qTabGIS is built from the current release. Both can be installed side by side.'),
}
FULL = '''qTabGIS is desktop GIS for Android tablets: the real desktop program with its menus, toolbars, panels and dialogs, not a cut-down viewer.

It is an unofficial port of QGIS {version}, {kind}, built from the original source code. It is not made, endorsed or supported by QGIS.ORG.

WHAT YOU CAN DO
• Open and save the same project files (.qgz) you use on a computer
• Work with GeoPackage, Shapefile, GeoTIFF, GeoJSON, KML, DXF, CSV and the many other formats GDAL reads
• Connect to WMS, WMTS, WFS, XYZ tiles and PostGIS databases
• Style and label layers, edit features, and join and query tables
• Run the Processing toolbox: vector, raster, terrain, network and GDAL tools
• Lay out maps for print and export them as PDF, SVG or images
• Write Python in the console and install plugins

ALSO INCLUDED
Three hydrology plugins by Harrison Stewart:
• HAND Flood Modeler: from an elevation raster to flood depth, with a live water-level slider
• Bathymetry: river beds from soundings, storage curves, survey change and cross sections
• Engineering Map Sheet: a finished sheet with title block, legend, scale and notes from the map on screen

GOOD TO KNOW
• Made for large screens. A 10-inch or bigger tablet is best, with a mouse or pen and a keyboard for long work. It runs on phones, but the desktop layout is cramped there.
• Buttons and lists are sized for fingers, and a long press opens right-click menus. With a mouse you can go back to the normal sizes: View menu, Touch Mode.
• Needs a 64-bit ARM device with Android 9 or later and about 1 GB of free space.
• Not working yet: 3D map views, web pages inside print layouts, and the GRASS tools.
• {other}

YOUR FILES AND PRIVACY
The app asks for access to files so you can open and save projects and data in your own folders, the way a desktop program does. You can say no and still use the app's own folder. Location is used only if you turn on the GPS panel. There are no accounts, ads or tracking, and the developer receives nothing.

FREE SOFTWARE
QGIS is made by the QGIS community and released under the GNU General Public License, version 2 or later. The added plugins are under the GNU AGPL, version 3 or later. The complete source code of this app is at https://github.com/TheOnlyRealAgentP/qgis-android and that of the plugins at https://github.com/TheOnlyRealAgentP/qgis-hydrology-plugins
QGIS is a trademark of QGIS.ORG. This app is independent of it.
'''
for name, a in APPS.items():
    d = HERE / name; d.mkdir(exist_ok=True); full = FULL.format(**a)
    for file, text, limit in (('title.txt', a['title'], 30), ('short.txt', a['short'], 80), ('full.txt', full, 4000)):
        assert len(text) <= limit, (name, file, len(text)); (d / file).write_text(text.rstrip('\n') + '\n'); print(name, file, len(text), 'of', limit)

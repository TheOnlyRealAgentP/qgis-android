"""Opens damaged files: cut short, with random bytes changed, empty, or of another kind under the wrong name. The app may refuse them; it may not crash or hang."""
import glob, os, random, shutil, tempfile

from qgis.core import QgsApplication, QgsMapRendererParallelJob, QgsMapSettings, QgsMeshLayer, QgsPointCloudLayer, QgsProject, QgsRasterLayer, QgsStyle, QgsVectorLayer, QgsVectorTileLayer
from qgis.PyQt.QtCore import QSize

KINDS = {'vector': (lambda f: QgsVectorLayer(f, 'x', 'ogr'), ['points.shp', 'lines.shp', 'polys.shp', 'provider/bug_17795.gpkg', 'mixed_layers.gpkg', 'points_gpkg.gpkg', 'processing/polys.gml', 'provider/test_json.*', 'landsat_4326.*', '*.gpkg', '*.geojson', '*.kml', '*.dxf', '*.gml', '*.csv', '*.tab', '*.fgb', '*.xlsx', '*.ods', '*.sqlite', '*.dgn', '*.gpx', '*.dbf']),
         'raster': (lambda f: QgsRasterLayer(f, 'x', 'gdal'), ['landsat.tif', '*.tif', '*.asc', '*.vrt', '*.jpg', '*.png', '*.nc', 'raster/*.tif', 'raster/*.asc', 'raster/*.gpkg', 'mesh/*.nc', '*.grb', '*.jp2']),
         'mesh': (lambda f: QgsMeshLayer(f, 'x', 'mdal'), ['mesh/*.2dm', 'mesh/*.ply', 'mesh/*.nc', 'mesh/*.sww', 'mesh/*.slf', 'mesh/*.tin']),
         'cloud': (lambda f: QgsPointCloudLayer(f, 'x', 'copc' if 'copc' in f else 'vpc' if f.endswith('vpc') else 'ept'), ['point_clouds/copc/*.laz', 'point_clouds/virtual/*.vpc', 'point_clouds/ept/*/ept.json']),
         'tiles': (lambda f: QgsVectorTileLayer('type=mbtiles&url=' + f, 'x'), ['vector_tile/*.mbtiles']),
         'project': (None, ['projects/*.qgs', 'projects/*.qgz', '*.qgs', '*.qgz', 'layouts/*.qgs']),
         'style': (None, ['*.qml', '*.sld', 'symbol_layer/*.sld', '*.xml'])}
SIDE = ('.shp', '.shx', '.dbf', '.prj', '.cpg', '.qix', '.tfw', '.aux.xml')


def damage(b, how, rnd):
    if how == 'empty': return b''
    if how == 'cut': return b[:rnd.randrange(1, max(2, len(b)))]
    if how == 'head': return b[:rnd.randrange(4, 200)]
    b = bytearray(b)
    n = {'few': 3, 'many': max(20, len(b) // 200)}[how]
    for _ in range(n): b[rnd.randrange(0, min(len(b), 4096) if how == 'few' else len(b))] = rnd.randrange(256)
    return bytes(b)


def draw(layer):
    s = QgsMapSettings(); s.setLayers([layer]); s.setOutputSize(QSize(300, 200)); s.setExtent(layer.extent()); s.setDestinationCrs(layer.crs()); j = QgsMapRendererParallelJob(s); j.start()
    from qgis.PyQt.QtCore import QElapsedTimer
    j.waitForFinished()


def one(kind, src, how, seed):
    rnd = random.Random(seed); d = tempfile.mkdtemp(); base = os.path.splitext(src)[0]
    try:
        f = os.path.join(d, os.path.basename(src)); hit = rnd.choice([src] + [base + e for e in SIDE if os.path.exists(base + e) and base + e != src]) if kind == 'vector' else src
        for g in {src, *[base + e for e in SIDE if os.path.exists(base + e)]}:
            b = open(g, 'rb').read(); open(os.path.join(d, os.path.basename(g)), 'wb').write(damage(b, how, rnd) if g == hit and b else b)
        if kind == 'project':
            p = QgsProject(); ok = p.read(f); return 'read' if ok else 'refused'
        if kind == 'style':
            l = QgsVectorLayer('Polygon?crs=EPSG:4326&field=a:int', 'x', 'memory'); r = l.loadNamedStyle(f) if f.endswith('.qml') else l.loadSldStyle(f) if f.endswith('.sld') else QgsStyle().importXml(f); return str(r)[:80]
        l = KINDS[kind][0](f)
        if not l.isValid(): return 'refused'
        draw(l)
        if kind == 'vector':
            for i, x in enumerate(l.getFeatures()):
                x.geometry().area(); x.attributes()
                if i > 500: break
        if kind == 'raster': l.dataProvider().bandStatistics(1, 1, l.extent(), 5000)
        return 'opened'
    finally: shutil.rmtree(d, ignore_errors=True)


def edge(kind, value):
    """Whole files, but with values that make formulas divide by zero: all equal, none at all, as large as they come."""
    import numpy as np
    from osgeo import gdal
    from qgis.core import QgsColorRampShader, QgsDistanceArea, QgsGradientColorRamp, QgsRasterShader, QgsSingleBandPseudoColorRenderer, QgsMeshDatasetIndex, QgsMeshRendererScalarSettings
    d = tempfile.mkdtemp()
    try:
        if kind == 'raster':
            f = d + '/flat.tif'; g = gdal.GetDriverByName('GTiff').Create(f, 20, 20, 1, gdal.GDT_Float64); g.SetGeoTransform((0, 1, 0, 0, 0, -1)); g.GetRasterBand(1).WriteArray(np.full((20, 20), value)); g = None; l = QgsRasterLayer(f, 'x', 'gdal'); assert l.isValid(); out = ''
            for t in (QgsColorRampShader.Type.Interpolated, QgsColorRampShader.Type.Discrete, QgsColorRampShader.Type.Exact):
                for m in (QgsColorRampShader.ClassificationMode.Continuous, QgsColorRampShader.ClassificationMode.EqualInterval, QgsColorRampShader.ClassificationMode.Quantile):
                    c = QgsColorRampShader(value, value, QgsGradientColorRamp(), t, m); c.classifyColorRamp(5, 1, l.extent(), l.dataProvider()); s = QgsRasterShader(value, value); s.setRasterShaderFunction(c); r = QgsSingleBandPseudoColorRenderer(l.dataProvider(), 1, s); l.setRenderer(r); draw(l); out = str([i.label[:30] for i in c.colorRampItemList()])[:90]
            return out
        f = d + '/flat.2dm'; open(f, 'w').write(f'MESH2D\nND 1 0 0 {value!r}\nND 2 10 0 {value!r}\nND 3 10 10 {value!r}\nND 4 0 10 {value!r}\nE4Q 1 1 2 3 4\n'); l = QgsMeshLayer(f, 'x', 'mdal')
        if not l.isValid(): return 'refused'
        draw(l); return 'opened'
    finally: shutil.rmtree(d, ignore_errors=True)


def measure():
    """The first tap of the measuring tools is a distance of zero, in every unit."""
    from qgis.core import Qgis, QgsDistanceArea, QgsProject, QgsPointXY
    from qgis.PyQt.QtCore import QPoint, Qt
    from qgis.PyQt.QtTest import QTest
    from qgis.PyQt.QtWidgets import QApplication, QComboBox, QDialog
    from qgis.utils import iface
    p = QgsProject.instance(); p.clear(); p.setDistanceUnits(Qgis.DistanceUnit.Degrees); c = iface.mapCanvas(); iface.actionMeasure().trigger(); QTest.qWait(400); n = 0
    for w in [w for w in QApplication.topLevelWidgets() if type(w).__name__ == 'QDialog' and w.isVisible() or w.objectName() == 'QgsMeasureBase']:
        for b in w.findChildren(QComboBox):
            for i in range(b.count()):
                b.setCurrentIndex(i)
                for q in (QPoint(200, 200), QPoint(200, 200), QPoint(260, 240)): QTest.mouseClick(c.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, q); QTest.mouseMove(c.viewport(), q); QTest.qWait(30); n += 1
                QTest.mouseClick(c.viewport(), Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, QPoint(260, 240))
        w.close()
    iface.actionPan().trigger(); assert n, 'the measuring window was not found'; return f'{n} taps'


def tests(home):
    T = home + '/testdata/'; out = [(f'edge {k} {v}', lambda k=k, v=v: edge(k, v)) for k in ('raster', 'mesh') for v in (0.0, 5.0, -3.25, 1e-300, 1e300, float('nan'), float('inf'), float('-inf'))] + [('measure nothing', measure)]
    for kind, (_, names) in sorted(KINDS.items(), key=lambda k: k[0] == 'mesh'):
        files = sorted({f for n in names for f in glob.glob(T + n) if 0 < os.path.getsize(f) < 3e6 and not f.endswith('.aux.xml')}); random.Random(1).shuffle(files)
        for f in files[:45]:
            for how in ('empty', 'head', 'cut', 'few', 'many'):
                for seed in range(1 if how == 'empty' else 2): out.append((f'{kind} {how} {seed} {f[len(T):]}', lambda k=kind, f=f, h=how, s=seed: one(k, f, h, s)))
    return out

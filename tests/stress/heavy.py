"""Large data and long sessions: a million points, a 400-megapixel raster, hundreds of layers, sheets of paper as large as they come, the same thing many times.

Everything is made by the test itself, in the app's temporary folder. Times and memory are in the log; a test fails when the result is wrong, when memory keeps growing, or when the app dies.
"""
import os, random, shutil, tempfile, time

from osgeo import gdal, ogr
import numpy as np
from qgis.core import QgsApplication, QgsCategorizedSymbolRenderer, QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsHeatmapRenderer, QgsHillshadeRenderer, QgsLayoutExporter, QgsLayoutItemMap, QgsLayoutSize, QgsPalLayerSettings, QgsPointClusterRenderer, QgsPointXY, QgsPrintLayout, QgsProcessingAlgRunnerTask, QgsProcessingContext, QgsProcessingFeedback, QgsProject, QgsRasterLayer, QgsRectangle, QgsSymbol, QgsRendererCategory, QgsSingleSymbolRenderer, QgsUnitTypes, QgsVectorLayer, QgsVectorLayerSimpleLabeling
from qgis.PyQt.QtCore import QCoreApplication, QEvent, QEventLoop, QTimer
from qgis.PyQt.QtWidgets import QApplication, QDialog
from qgis.utils import iface

D = os.path.join(tempfile.gettempdir(), 'heavy'); POINTS = 1_000_000; SIDE = 20000


def wait(s):
    l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def until(f, most):
    end = time.time() + most
    while time.time() < end:
        if f(): return True
        wait(.1)
    return bool(f())


def rss(): return int(open('/proc/self/statm').read().split()[1]) * os.sysconf('SC_PAGE_SIZE') >> 20


def drawn(most=120):
    c = iface.mapCanvas(); c.refresh(); wait(.2); t = time.time(); assert until(lambda: not c.isDrawing(), most), 'still drawing after %d s' % most
    return round(time.time() - t, 1)


def colors():
    im = iface.mapCanvas().grab().toImage(); return len({im.pixel(x, y) for x in range(0, im.width(), 17) for y in range(0, im.height(), 17)})


def fresh(*layers):
    p = QgsProject.instance(); p.clear()
    for l in layers: assert l.isValid(), l.name(); p.addMapLayer(l)
    if layers: iface.mapCanvas().setDestinationCrs(layers[0].crs()); iface.mapCanvas().setExtent(layers[0].extent())
    p.setDirty(False)


def points(): return QgsVectorLayer(D + '/points.gpkg', 'a million points', 'ogr')
def raster(): return QgsRasterLayer(D + '/large.tif', 'large raster', 'gdal')


def make_points():
    shutil.rmtree(D, ignore_errors=True); os.makedirs(D); r = np.random.default_rng(1); n = POINTS
    with open(D + '/p.csv', 'w') as f:
        f.write('id,x,y,value,kind\n')
        for a in range(0, n, 100000):
            x, y, v = r.uniform(400000, 460000, 100000), r.uniform(4400000, 4500000, 100000), r.gamma(2, 3, 100000)
            f.write('\n'.join(f'{a + i},{x[i]:.2f},{y[i]:.2f},{v[i]:.3f},k{(a + i) % 12}' for i in range(100000)) + '\n')
    gdal.UseExceptions(); gdal.VectorTranslate(D + '/points.gpkg', gdal.OpenEx(D + '/p.csv', open_options=['X_POSSIBLE_NAMES=x', 'Y_POSSIBLE_NAMES=y', 'AUTODETECT_TYPE=YES']), format='GPKG', dstSRS='EPSG:26912', srcSRS='EPSG:26912', layerName='points'); gdal.DontUseExceptions(); os.remove(D + '/p.csv')
    l = points(); assert l.featureCount() == n, l.featureCount(); return '%d MB file' % (os.path.getsize(D + '/points.gpkg') >> 20)


def make_raster():
    d = gdal.GetDriverByName('GTiff').Create(D + '/large.tif', SIDE, SIDE, 1, gdal.GDT_Int16, ['TILED=YES', 'COMPRESS=ZSTD', 'BIGTIFF=YES', 'NUM_THREADS=ALL_CPUS']); assert d, gdal.GetLastErrorMsg() + ' %d MB free' % (shutil.disk_usage(D).free >> 20)
    d.SetGeoTransform((400000, 5, 0, 4500000, 0, -5)); d.SetProjection(QgsCoordinateReferenceSystem('EPSG:26912').toWkt())
    x = np.arange(SIDE, dtype='f4')
    for y in range(0, SIDE, 1024):
        yy = np.arange(y, min(SIDE, y + 1024), dtype='f4')[:, None]; d.GetRasterBand(1).WriteArray((1500 + 400 * np.sin(x / 900) * np.cos(yy / 700) + 60 * np.sin(x / 37 + yy / 53)).astype('i2'), 0, y)
    d = None; return '%d MB file' % (os.path.getsize(D + '/large.tif') >> 20)


def packed(kind):
    # every way to compress a GeoTIFF that QGIS on a computer has: written, and read back by the app itself
    lossy = kind in ('JPEG', 'WEBP'); f = f'{D}/packed-{kind}.tif'; os.makedirs(D, exist_ok=True); y, x = np.mgrid[0:512, 0:512]; a = (np.stack([x // 3, y // 3, (x + y) // 5]) if lossy else (1500 + 400 * np.sin(x / 90) + y)[None]).astype('u1' if lossy else 'i2')
    opt = ['TILED=YES', f'COMPRESS={kind}'] + (['WEBP_LOSSLESS=YES'] if kind == 'WEBP' else []); d = gdal.GetDriverByName('GTiff').Create(f, 512, 512, len(a), gdal.GDT_Byte if lossy else gdal.GDT_Int16, opt); assert d, gdal.GetLastErrorMsg()
    d.SetGeoTransform((400000, 5, 0, 4500000, 0, -5)); [d.GetRasterBand(i + 1).WriteArray(b) for i, b in enumerate(a)]; d = None
    l = QgsRasterLayer(f, kind, 'gdal'); assert l.isValid(), 'does not open'; b = l.dataProvider().block(1, l.extent(), 512, 512); got = np.array([[b.value(r, c) for c in range(0, 512, 37)] for r in range(0, 512, 37)]); off = abs(got - a[0, ::37, ::37]).max(); assert off <= (6 if kind == 'JPEG' else 0), f'off by {off}'
    return f'{os.path.getsize(f)} bytes'


def show_points():
    fresh(points()); t = drawn(); assert colors() > 1, 'nothing drawn'; return f'{t} s, {rss()} MB'


def pan(layer, times=40):
    fresh(layer()); c = iface.mapCanvas(); full = layer().extent(); r = random.Random(3)
    for _ in range(times):
        w = full.width() * r.choice((.8, .2, .03, .004)); x, y = r.uniform(full.xMinimum(), full.xMaximum()), r.uniform(full.yMinimum(), full.yMaximum()); c.setExtent(QgsRectangle(x - w, y - w / 2, x + w, y + w / 2)); c.refresh(); wait(r.choice((.01, .05, .3)))
    return f'{drawn()} s for the last one, {rss()} MB'


def style(renderer, most=20):
    l = points(); l.setRenderer(renderer(l)); fresh(l); c = iface.mapCanvas(); c.refresh(); wait(.3); done = until(lambda: not c.isDrawing(), most)
    if not done: c.stopRendering(); assert until(lambda: not c.isDrawing(), 15), 'drawing can not be stopped'
    return ('drawn' if done else 'stopped after %d s' % most) + f', {rss()} MB'


def symbol(l): return QgsSymbol.defaultSymbol(l.geometryType())


def cluster(l): r = QgsPointClusterRenderer(); r.setTolerance(5); r.setEmbeddedRenderer(QgsSingleSymbolRenderer(symbol(l))); return r


def labels():
    l = points(); s = QgsPalLayerSettings(); s.fieldName = 'value'; l.setLabeling(QgsVectorLayerSimpleLabeling(s)); l.setLabelsEnabled(True); fresh(l); c = iface.mapCanvas(); c.refresh(); wait(.3); done = until(lambda: not c.isDrawing(), 20)
    if not done: c.stopRendering(); assert until(lambda: not c.isDrawing(), 30), 'labels can not be stopped'
    return 'drawn' if done else 'stopped'


def table():
    l = points(); fresh(l); t = time.time(); before = rss(); d = iface.showAttributeTable(l); wait(1); took = time.time() - t; assert d, 'no table'; seen = rss()
    from qgis.PyQt.QtWidgets import QTableView
    v = max(d.findChildren(QTableView), key=lambda v: v.model().rowCount() if v.model() else 0); n = v.model().rowCount(); v.scrollToBottom(); wait(.5); v.sortByColumn(3, v.horizontalHeader().sortIndicatorOrder()); wait(.5); d.close(); wait(.5)
    return f'{n} rows in {took:.1f} s, memory {before} -> {seen} -> {rss()} MB'


def select():
    l = points(); fresh(l); t = time.time(); l.selectByExpression('"value" > 10 and "kind" in (\'k1\',\'k2\')'); n = l.selectedFeatureCount(); a = time.time() - t; l.selectAll(); assert l.selectedFeatureCount() == POINTS; drawn(); l.removeSelection()
    return f'{n} found in {a:.1f} s, {rss()} MB'


def edits():
    shutil.copy(D + '/points.gpkg', D + '/edit.gpkg'); l = QgsVectorLayer(D + '/edit.gpkg', 'edits', 'ogr'); fresh(l); l.startEditing(); r = random.Random(1); had = l.featureCount()
    new = []
    for i in range(50000):
        f = QgsFeature(l.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(r.uniform(4e5, 4.6e5), r.uniform(4.4e6, 4.5e6)))); f['value'] = i; new.append(f)
    assert l.addFeatures(new); l.beginEditCommand('many')
    for i in range(1, 20001): l.changeAttributeValue(i, l.fields().indexFromName('value'), -i)
    l.endEditCommand(); l.deleteFeatures(list(range(30001, 40001))); assert l.featureCount() == had + 40000, l.featureCount()
    n = 0
    while l.undoStack().canUndo(): l.undoStack().undo(); n += 1
    assert l.featureCount() == had
    while l.undoStack().canRedo(): l.undoStack().redo()
    drawn(); assert l.commitChanges(), l.commitErrors(); assert QgsVectorLayer(D + '/edit.gpkg', 'x', 'ogr').featureCount() == had + 40000; return f'{n} steps undone and done again, saved'


def big_polygon():
    a = np.linspace(0, 2 * np.pi, 1_000_001); k = 20000 + 900 * np.sin(a * 4000); xy = np.column_stack((430000 + k * np.cos(a), 4450000 + k * np.sin(a))); xy[-1] = xy[0]
    ring = np.empty(4 + 1, 'u4'); wkb = b'\x01' + np.array([3, 1, len(xy)], '<u4').tobytes() + xy.astype('<f8').tobytes(); g = QgsGeometry(); g.fromWkb(wkb); assert g.constGet().nCoordinates() == len(xy)
    l = QgsVectorLayer('Polygon?crs=EPSG:26912', 'polygon', 'memory'); f = QgsFeature(); f.setGeometry(g); l.dataProvider().addFeatures([f]); l.updateExtents(); fresh(l); t = drawn(); s = g.simplify(50); assert 0 < s.constGet().nCoordinates() < len(xy); b = s.buffer(200, 5); assert b.area() > s.area(); half = g.clipped(QgsRectangle(400000, 4400000, 430000, 4500000)); assert abs(half.area() / g.area() - .5) < .01
    return f'{t} s, {s.constGet().nCoordinates()} corners when simplified'


def layers(n=400):
    l = QgsVectorLayer('Point?crs=EPSG:26912&field=a:int', 'x', 'memory'); fs = []
    for i in range(50): f = QgsFeature(l.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(4e5 + i * 1000, 4.4e6 + i * 1500))); fs.append(f)
    l.dataProvider().addFeatures(fs); l.updateExtents(); fresh(l); t = time.time(); QgsProject.instance().addMapLayers([l.clone() for _ in range(n)]); wait(.2); a = time.time() - t; b = drawn(); before = rss(); QgsProject.instance().clear(); wait(1)
    return f'added in {a:.1f} s, drawn in {b} s, {before} -> {rss()} MB'


def sheet(dpi, kind, name='A0'):
    fresh(raster(), points()); p = QgsProject.instance(); lay = QgsPrintLayout(p); lay.initializeDefaults(); w, h = {'A0': (1189, 841), 'A3': (420, 297)}[name]; lay.pageCollection().page(0).setPageSize(QgsLayoutSize(w, h, QgsUnitTypes.LayoutUnit.LayoutMillimeters)); m = QgsLayoutItemMap(lay); m.attemptSetSceneRect(QgsRectangle(10, 10, w - 10, h - 10).toRectF()); m.setLayers([p.mapLayersByName('large raster')[0]]); m.zoomToExtent(raster().extent()); lay.addLayoutItem(m)
    e = QgsLayoutExporter(lay); f = f'{D}/sheet.{kind}'; t = time.time()
    if kind == 'pdf': s = QgsLayoutExporter.PdfExportSettings(); s.dpi = dpi; r = e.exportToPdf(f, s)
    else: s = QgsLayoutExporter.ImageExportSettings(); s.dpi = dpi; r = e.exportToImage(f, s)
    size = os.path.getsize(f) >> 20 if os.path.exists(f) else 0; os.path.exists(f) and os.remove(f); ok = r == QgsLayoutExporter.ExportResult.Success; assert ok and size or r == QgsLayoutExporter.ExportResult.MemoryError, r
    return ('%d MB file' % size if ok else 'refused: ' + 'needs too much memory') + f' in {time.time() - t:.0f} s, {rss()} MB'


def tasks(n=24):
    fresh(points()); alg = QgsApplication.processingRegistry().algorithmById('native:buffer'); left = [n]; ctx = [QgsProcessingContext() for _ in range(n)]; fb = [QgsProcessingFeedback() for _ in range(n)]; all_ = []; bad = []
    for i in range(n):
        ctx[i].setProject(QgsProject.instance()); t = QgsProcessingAlgRunnerTask(alg, {'INPUT': D + '/points.gpkg|subset=fid<%d' % (2000 * (i + 1)), 'DISTANCE': 50, 'OUTPUT': f'{D}/task{i}.gpkg'}, ctx[i], fb[i]); t.executed.connect(lambda ok, res, i=i: (left.__setitem__(0, left[0] - 1), bad.append(i) if not ok and i % 2 else None)); all_.append(t); QgsApplication.taskManager().addTask(t)
    wait(.5)
    for t in all_[::2]: t.cancel()
    assert until(lambda: QgsApplication.taskManager().countActiveTasks() == 0, 180), 'tasks still running'; assert not bad, bad; return f'{n // 2} finished, {n // 2} cancelled, {rss()} MB'


def pull_away(times=60):
    r = random.Random(5)
    for i in range(times): fresh(raster(), points()); iface.mapCanvas().refresh(); wait(r.choice((0, .01, .05, .15))); QgsProject.instance().clear()
    wait(1); return f'{rss()} MB'


def again(times=60):
    p = QgsProject.instance(); fresh(raster(), points()); f = D + '/again.qgz'; p.write(f); marks = []
    for i in range(times):
        assert iface.addProject(f); drawn(); p.setDirty(False)
        if i % 10 == 9: marks.append(rss())
    p.clear(); grew = marks[-1] - marks[1]; assert grew < 4 * (times - 20) , f'memory grows: {marks} MB'; return f'{marks} MB'


def windows(times=40):
    l = QgsVectorLayer(D + '/points.gpkg|subset=fid<100', 'few', 'ogr'); fresh(l); marks = []
    for i in range(times):
        QTimer.singleShot(300, lambda: [w.reject() for w in QApplication.topLevelWidgets() if isinstance(w, QDialog) and w.isVisible()]); iface.showLayerProperties(l); d = iface.showAttributeTable(l); wait(.1); d.close(); m = QgsPrintLayout(QgsProject.instance()); m.initializeDefaults(); m.setName(str(i)); QgsProject.instance().layoutManager().addLayout(m); w = iface.openLayoutDesigner(m); wait(.1); w.close(); QgsProject.instance().layoutManager().removeLayout(m)
        # closed windows go when their event loop comes round; this test keeps it busy, so 40 of them would pile up
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete); wait(.05)
        if i % 10 == 9: marks.append(rss())
    grew = marks[-1] - marks[1]; assert grew < 6 * (times - 20), f'memory grows: {marks} MB'; return f'{marks} MB'


def vanish():
    assert os.path.exists(D + '/large.tif'), 'no large raster to delete'
    shutil.copy(D + '/points.gpkg', D + '/gone.gpkg'); l = QgsVectorLayer(D + '/gone.gpkg', 'gone', 'ogr'); fresh(l); drawn(); l.startEditing(); l.changeAttributeValue(5, 3, 1.5); shutil.copy(D + '/large.tif', D + '/gone.tif'); r = QgsRasterLayer(D + '/gone.tif', 'gone', 'gdal'); QgsProject.instance().addMapLayer(r); drawn()
    for f in os.listdir(D):
        if f.startswith('gone'): os.remove(D + '/' + f)
    iface.mapCanvas().zoomByFactor(.3); drawn(); l.selectByExpression('"value" > 20'); saved = l.commitChanges(); l.rollBack(); l.reload(); r.reload(); drawn(); return f'saved: {saved}'


def replaced():
    f = D + '/other.gpkg'; shutil.copy(D + '/points.gpkg', f); l = QgsVectorLayer(f, 'other', 'ogr'); fresh(l); iface.mapCanvas().refresh(); wait(.05)
    with open(f, 'r+b') as h: h.truncate(os.path.getsize(f) // 3)
    drawn(); n = sum(1 for _ in zip(range(2000), l.getFeatures())); l.reload(); drawn(); return f'{n} features still read'


def clean(): QgsProject.instance().clear(); wait(.5); shutil.rmtree(D, ignore_errors=True); return f'{rss()} MB'


def tests(home):
    kinds = lambda l: QgsCategorizedSymbolRenderer('kind', [QgsRendererCategory(f'k{i}', symbol(l), f'k{i}') for i in range(12)])
    return [(f'GeoTIFF with {k}', lambda k=k: packed(k)) for k in ('NONE', 'DEFLATE', 'LZW', 'PACKBITS', 'LZMA', 'ZSTD', 'WEBP', 'LERC', 'LERC_DEFLATE', 'LERC_ZSTD', 'JPEG')] + [('make a million points', make_points), ('make a large raster', make_raster), ('show the points', show_points), ('pan over the points', lambda: pan(points)), ('pan over the raster', lambda: pan(raster)),
            ('categories', lambda: style(kinds)), ('heatmap', lambda: style(lambda l: QgsHeatmapRenderer())), ('clusters', lambda: style(cluster)), ('labels', labels), ('select', select), ('attribute table', table), ('edits', edits), ('polygon with a million corners', big_polygon), ('400 layers', layers),
            ('A0 as PDF, 300 dpi', lambda: sheet(300, 'pdf')), ('A0 as PNG, 300 dpi', lambda: sheet(300, 'png')), ('A0 as PNG, 1200 dpi', lambda: sheet(1200, 'png')), ('A3 as PNG, 600 dpi', lambda: sheet(600, 'png', 'A3')), ('24 tasks at once', tasks), ('project closed while it draws, 60 times', pull_away), ('project opened 60 times', again), ('windows opened 40 times', windows),
            ('files deleted while in use', vanish), ('file cut short while in use', replaced), ('clean up', clean)]

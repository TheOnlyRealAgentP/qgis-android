"""The storage is full. Saving has to say so, and what was saved before has to stay as it was. Fills the device's storage for a few seconds: for an emulator. Quicker when most of it is taken before: adb shell fallocate -l 1500M /data/local/tmp/ballast"""
import os, shutil, sqlite3

from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsProject, QgsVectorFileWriter, QgsVectorLayer, QgsRasterLayer
from qgis.PyQt.QtCore import QEventLoop, QStandardPaths, QTimer
from qgis.utils import iface

D = FILL = ''        # on the shared storage, where people keep their projects: not the same file system as the app's own folder


def wait(s): l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def fill(left=0):
    with open(FILL, 'ab', buffering=0) as f:
        for size in (1 << 24, 1 << 16, 1 << 10, 1):
            try:
                while True: f.write(b'x' * size)
            except OSError: pass
        if left: f.truncate(max(0, f.tell() - left))


def empty(): os.path.exists(FILL) and os.remove(FILL)


def begin():
    shutil.rmtree(D, ignore_errors=True); os.makedirs(D); p = QgsProject.instance(); [x.rollBack() for x in p.mapLayers().values() if isinstance(x, QgsVectorLayer) and x.isEditable()]; p.setDirty(False); p.clear(); l = QgsVectorLayer('Point?crs=EPSG:26912&field=name:string', 'points', 'memory'); fs = []
    for i in range(3000): f = QgsFeature(l.fields()); f.setAttributes([f'point {i} ' + 'x' * 200]); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(i, i))); fs.append(f)
    l.dataProvider().addFeatures(fs); o = QgsVectorFileWriter.SaveVectorOptions(); o.driverName = 'GPKG'; assert QgsVectorFileWriter.writeAsVectorFormatV3(l, D + '/data.gpkg', p.transformContext(), o)[0] == QgsVectorFileWriter.WriterError.NoError
    s = QgsVectorLayer(D + '/data.gpkg', 'data', 'ogr'); p.addMapLayer(s); p.setTitle('first'); assert p.write(D + '/project.qgz'); return s


def project(left, ending):
    begin(); p = QgsProject.instance(); f = D + '/project.' + ending; assert p.write(f); fill(left)
    try: p.setTitle('second'); [p.writeEntry('stress', f'k{i}', os.urandom(300).hex()) for i in range(3000)]; ok = p.write(f); err = p.error()
    finally: empty()
    q = QgsProject(); readable = q.read(f); assert readable, f'saved: {ok}, and the old project is gone ({os.path.getsize(f) if os.path.exists(f) else "no file"})'; assert q.title() == ('second' if ok else 'first'), (ok, q.title()); assert ok or err, 'no message'; return f'saved: {ok}, on the disk: {q.title()}, {err[:80]!r}'


def rows(f):
    c = sqlite3.connect(f); n = c.execute('SELECT count(*) FROM ' + os.path.basename(f)[:-5]).fetchone()[0]; assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok', 'damaged'; c.close(); return n


def edits(left):
    s = begin(); s.startEditing(); fs = []
    for i in range(5000): f = QgsFeature(s.fields()); f['name'] = 'n' * 400; f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(i, 0))); fs.append(f)
    s.addFeatures(fs); fill(left)
    try: ok = s.commitChanges(); err = s.commitErrors()
    finally: empty()
    n = s.featureCount(); disk = QgsVectorLayer(D + '/data.gpkg', 'x', 'ogr').featureCount(); assert rows(D + '/data.gpkg') == disk, 'counted wrong'; assert ok or (err and s.isEditable() and n == 8000 and disk == 3000), f'saved {ok}, {len(err)} messages, still editing {s.isEditable()}, {n} here, {disk} on the disk'
    if not ok: assert s.commitChanges(), ('second try', str(s.commitErrors())[:300])
    assert QgsVectorLayer(D + '/data.gpkg', 'x', 'ogr').featureCount() == rows(D + '/data.gpkg') == 8000; return f'first try: {ok}, {len(err)} messages {err[-1][:100] if err else ""}'


def tool(left):
    begin(); import processing
    from qgis.core import QgsProcessingException
    fill(left)
    try: processing.run('native:densifygeometries', {'INPUT': D + '/data.gpkg', 'VERTICES': 1, 'OUTPUT': D + '/out.gpkg'}); r = 'done'
    except Exception as e: r = f'{type(e).__name__}: {str(e)[:120]}'
    try: processing.run('native:createconstantrasterlayer', {'EXTENT': '0,3000,0,3000', 'TARGET_CRS': 'EPSG:26912', 'PIXEL_SIZE': .5, 'NUMBER': 3, 'OUTPUT': D + '/out.tif'}); r += ', done'
    except Exception as e: r += f', {type(e).__name__}: {str(e)[:120]}'
    finally: empty()
    if r.startswith('done'): assert rows(D + '/out.gpkg') == 3000, 'said done, but the result is not complete'
    return r


def picture():
    begin(); fill(); f = D + '/map.png'
    try: iface.mapCanvas().saveAsImage(f); wait(1)
    finally: empty()
    return f'{os.path.getsize(f) if os.path.exists(f) else "no"} bytes'


def drawing():
    s = begin(); fill(); c = iface.mapCanvas()
    try:
        c.setExtent(s.extent()); c.refresh(); wait(1); iface.showAttributeTable(s).close(); c.zoomByFactor(.5); wait(1)
    finally: empty()


def tests(home):
    global D, FILL; D = home + '/full'; FILL = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation) + '/fill'     # in the app's own folder: on the shared one, writing to a full storage never fails
    empty()
    return [(f'project .{e}, {left} bytes left', lambda e=e, left=left: project(left, e)) for e in ('qgz', 'qgs') for left in (0, 5000, 200000, 1500000, 3000000)] + [(f'edits, {left} bytes left', lambda left=left: edits(left)) for left in (0, 100000, 1500000)] + [(f'tools, {left} bytes left', lambda left=left: tool(left)) for left in (0, 100000, 1000000)] + [('picture', picture), ('drawing', drawing), ('clean up', lambda: (QgsProject.instance().clear(), shutil.rmtree(D, ignore_errors=True)) and None)]

"""Is unsaved work still there after Android has stopped the app? PART = 'make' does work of every kind without saving it, PART = 'check' answers the question at the next start and compares. See session.sh."""
import json, os, shutil, time, traceback

from qgis.core import Qgis, QgsFeature, QgsField, QgsGeometry, QgsPointXY, QgsProject, QgsVectorFileWriter, QgsVectorLayer
from qgis.PyQt.QtCore import QByteArray, QDate, QDateTime, QEventLoop, QMetaType, QTime, QTimer, QVariant
from qgis.PyQt.QtWidgets import QApplication, QMessageBox
from qgis.utils import iface

P, T = QgsProject.instance(), QMetaType.Type
FIELDS = [('whole', T.Int), ('long', T.LongLong), ('real', T.Double), ('text', T.QString), ('yes', T.Bool), ('day', T.QDate), ('moment', T.QDateTime), ('hour', T.QTime), ('list', T.QStringList), ('bytes', T.QByteArray)]
log = open(f'{HOME}/log-session-{PART}.txt', 'w')
def say(*a): log.write(' '.join(map(str, a)) + '\n'); log.flush(); os.fsync(log.fileno())
def wait(s): l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def values(i):
    if i % 10 == 9: return [None] * len(FIELDS)
    return [i, 2 ** 40 + i, i / 7, f'Zürich "{i}" \n 東京 \'', i % 2 == 0, QDate(2026, 1, 1).addDays(i), QDateTime(QDate(1999, 12, 31), QTime(23, 59, i % 60)), QTime(1, i % 60), ['a', f'b,{i}'], QByteArray(bytes([0, 255, i % 256]))]


def state():
    """Everything that can be compared, as text. What a layer holds, with its open edits."""
    out = {'title': P.title(), 'file': P.fileName(), 'dirty': P.isDirty(), 'crs': P.crs().authid()}
    for l in sorted(P.mapLayers().values(), key=lambda l: l.name()):
        rows = sorted(repr([(bytes(f[n]).hex() if isinstance(f[n], QByteArray) else str(f[n])) if f[n] is not None else None for n in l.fields().names() if n != 'fid'] + [f.geometry().asWkt(6)]) for f in l.getFeatures())
        out[l.name()] = {'fields': [(f.name(), f.typeName()) for f in l.fields()], 'edited': l.isEditable() and l.isModified() and l.dataProvider().name() != 'memory', 'rows': rows, 'crs': l.crs().authid()}
    return out


def make():
    P.clear(); home = f'{HOME}/session'; shutil.rmtree(home, ignore_errors=True); os.makedirs(home)
    memory = QgsVectorLayer('Point?crs=EPSG:26912', 'temporary', 'memory'); memory.dataProvider().addAttributes([QgsField(n, t, subType=T.QString) if t == T.QStringList else QgsField(n, t) for n, t in FIELDS]); memory.updateFields(); rows = []
    for i in range(500): f = QgsFeature(memory.fields()); f.setAttributes(values(i)); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(440000 + i, 4450000 - i)) if i % 7 else QgsGeometry()); rows.append(f)
    done, _ = memory.dataProvider().addFeatures(rows); assert done and memory.featureCount() == 500, (memory.featureCount(), memory.dataProvider().lastError()); o = QgsVectorFileWriter.SaveVectorOptions(); o.driverName, o.layerName = 'GPKG', 'saved'
    table = QgsVectorLayer('Polygon?crs=EPSG:4326&field=name:string&field=size:double', 'x', 'memory'); rows = []
    for i in range(50): f = QgsFeature(table.fields()); f.setAttributes([f'n{i}', i * 1.5]); f.setGeometry(QgsGeometry.fromWkt(f'Polygon(({i} 0,{i + 1} 0,{i + 1} 1,{i} 0))')); rows.append(f)
    table.dataProvider().addFeatures(rows); r = QgsVectorFileWriter.writeAsVectorFormatV3(table, f'{home}/saved.gpkg', P.transformContext(), o); assert r[0] == QgsVectorFileWriter.WriterError.NoError, r
    saved = QgsVectorLayer(f'{home}/saved.gpkg|layername=saved', 'saved', 'ogr'); assert saved.isValid(); P.addMapLayers([memory, saved]); P.setTitle('before'); assert P.write(f'{home}/project.qgz')
    P.setTitle('after "the" save'); saved.startEditing(); ids = sorted(f.id() for f in saved.getFeatures())
    saved.changeAttributeValue(ids[0], saved.fields().indexOf('name'), 'changed'); saved.changeGeometry(ids[1], QgsGeometry.fromWkt('Polygon((9 9,10 9,10 10,9 9))')); saved.deleteFeatures(ids[2:5]); saved.addAttribute(QgsField('extra', T.QString)); saved.updateFields()
    f = QgsFeature(saved.fields()); f.setGeometry(QgsGeometry.fromWkt('Polygon((20 20,21 20,21 21,20 20))')); f['name'], f['size'], f['extra'] = 'added', 3.25, 'more'; saved.addFeature(f); saved.changeAttributeValue(ids[7], saved.fields().indexOf('extra'), 'seven')
    wait(2)      # QGIS takes over the coordinate system of the first layer a moment later
    json.dump(state(), open(f'{home}/state.json', 'w')); say('unsaved work made:', len(state()['temporary']['rows']), 'and', len(state()['saved']['rows']), 'rows')


def check():
    box = QApplication.activeModalWidget()
    if not isinstance(box, QMessageBox):
        check.n = getattr(check, 'n', 0) + 1
        if check.n > 40: say('FAIL: nothing was offered'); say('END'); return
        QTimer.singleShot(1000, check); return
    say('asked:', box.windowTitle(), '|', box.text().replace('\n', ' ')); say('READY'); wait(3); QTimer.singleShot(6000, compare); box.button(QMessageBox.StandardButton.Yes).click()


def compare():
    try:
        old, new = json.load(open(f'{HOME}/session/state.json')), json.loads(json.dumps(state())); bad = 0
        for k in sorted(set(old) | set(new)):
            if old.get(k) == new.get(k): say('ok', k); continue
            bad += 1; a, b = old.get(k), new.get(k)
            if isinstance(a, dict) and isinstance(b, dict):
                for q in a:
                    if a[q] != b[q]: d = [(x, y) for x, y in zip(a[q], b[q]) if x != y] if isinstance(a[q], list) else [(a[q], b[q])]; say('FAIL', k, q, len(a[q]) if isinstance(a[q], list) else '', len(b[q]) if isinstance(b[q], list) else '', *d[:2])
            else: say('FAIL', k, a, b)
        l = P.mapLayersByName('saved')[0]; say('commit', l.commitChanges(), l.commitErrors()); say('project saved', P.write()); say('bars', [i.text() for i in iface.messageBar().items()]); say('ALL THE SAME' if not bad else f'{bad} DIFFERENT')
    except Exception: say(traceback.format_exc())
    say('END')


try: make() if PART == 'make' else check()
except Exception: say(traceback.format_exc())
if PART == 'make': say('END')

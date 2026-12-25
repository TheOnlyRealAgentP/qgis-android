"""Presses everything: each menu and toolbar entry with each kind of layer, each tool window, each page of each settings window.

A window is a problem when it is larger than the screen, when its buttons lie outside the screen, or when opening it raises an error.
Run this on an emulator or a spare device: it also presses "Remove", "New" and "Toggle".
"""
import os, re, sys, time

from qgis.core import Qgis, QgsApplication, QgsMeshLayer, QgsPointCloudLayer, QgsProject, QgsRasterLayer, QgsSettings, QgsVectorLayer, QgsVectorTileLayer
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QEventLoop, QObject, QPoint, QTimer, QUrl, Qt, pyqtSlot
from qgis.PyQt.QtGui import QDesktopServices
from qgis.PyQt.QtWidgets import QAbstractButton, QApplication, QDialog, QDialogButtonBox, QListWidget, QMainWindow, QMenu, QMessageBox, QStackedWidget, QToolBar, QWidget
from qgis.utils import iface

W = iface.mainWindow(); APP = QApplication.instance()
ANSWERS = re.compile(r'Resulting geometry type \(multipart\) is incompatible')      # what QGIS rightly says to what is asked here
LEAVE = re.compile(r'exit|quit|whatsthis|mActionQgisHomePage|restart', re.I)


def key(w):
    return sip.unwrapinstance(w)    # not id(): Python hands the same id to the next window


class Web(QObject):
    """Links are noted instead of opened, or the browser would come to the front."""
    seen = []
    @pyqtSlot(QUrl)
    def open(self, u): Web.seen.append(u.toString())


class Watch(QObject):
    """Looks at every window that opens, then closes it the way a person would (Cancel)."""
    def __init__(self):
        super().__init__(); self.found, self.errors, self.first, self.known, self.pages = [], [], {}, set(), False
        self.timer = QTimer(self); self.timer.timeout.connect(self.look); QgsApplication.messageLog().messageReceived.connect(self.message)
        self.hook = sys.excepthook

    def message(self, text, tag, level):
        if int(getattr(level, 'value', level)) == 2 and not ANSWERS.search(text) and not re.search(r'Network|timed out|Host|grid|proj', text, re.I): self.errors.append(f'{tag}: {text[-400:]}')

    def begin(self, pages=False):
        self.found, self.errors, self.first, self.pages = [], [], {}, pages; self.known = {key(w) for w in APP.topLevelWidgets() if w.isVisible()}; self.timer.start(150)
        sys.excepthook = lambda *e: self.errors.append('python: %s: %s' % (e[0].__name__, str(e[1])[:300]))

    def end(self):
        for _ in range(60):
            if not self.open_windows(): break
            wait(.15)
        self.timer.stop(); sys.excepthook = self.hook

    def open_windows(self):
        return [w for w in APP.topLevelWidgets() if w.isVisible() and key(w) not in self.known and w is not W and not isinstance(w, QMenu) and (w.isModal() or isinstance(w, (QDialog, QMainWindow))) and w.width() > 60]

    def look(self):
        while APP.activePopupWidget(): APP.activePopupWidget().close()
        ws = self.open_windows(); top = APP.activeModalWidget(); ws = [top] if top in ws else ws
        for w in ws[-1:]:
            if key(w) not in self.first: self.first[key(w)] = time.time(); return
            if time.time() - self.first[key(w)] < .3: return
            self.measure(w)
            if self.pages: self.turn_pages(w)
            self.close(w)

    def measure(self, w, page=''):
        s = w.screen().availableGeometry(); g = w.frameGeometry(); name = f'{type(w).__name__} "{w.windowTitle()[:50]}"{page}'
        if g.width() > s.width() + 2 or g.height() > s.height() + 2: self.found.append(f'TOO BIG {name} {g.width()}x{g.height()} on {s.width()}x{s.height()}')
        elif not s.adjusted(-2, -2, 2, 2).contains(g): self.found.append(f'OFF SCREEN {name} {g.getRect()} on {s.getRect()}')
        for box in w.findChildren(QDialogButtonBox):
            for b in box.buttons():
                if b.isVisible():
                    r = b.rect().translated(b.mapToGlobal(QPoint(0, 0)))
                    if not s.adjusted(-4, -4, 4, 4).contains(r): self.found.append(f'BUTTON OUT OF REACH {name} "{b.text()}" {r.getRect()}')
        if isinstance(w, QMessageBox) and w.icon() == QMessageBox.Icon.Critical: self.errors.append(f'message: {w.text()[:300]}')
        self.found.append(f'window {name} {g.width()}x{g.height()}')

    def turn_pages(self, w):
        for l in w.findChildren(QStackedWidget):
            if l.objectName() in ('mOptionsStackedWidget',):
                for i in range(l.count()): l.setCurrentIndex(i); wait(.05); self.measure(w, f' page {i + 1} {l.widget(i).objectName()}')

    def close(self, w):
        if isinstance(w, QMessageBox):
            for r in (QMessageBox.ButtonRole.RejectRole, QMessageBox.ButtonRole.NoRole, QMessageBox.ButtonRole.DestructiveRole):
                for b in w.buttons():
                    if w.buttonRole(b) == r: b.click(); return
            w.done(QMessageBox.StandardButton.Cancel.value); return
        if type(w).__name__ == 'QgsDatumTransformDialog' or 'Select Transformation' in w.windowTitle(): w.accept()   # this one has to be answered
        elif isinstance(w, QDialog): w.reject()
        else: w.close()


def wait(s):
    l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def layers(home):
    T = home + '/testdata/'
    first = lambda *names: next(T + n for n in names if os.path.exists(T + n))
    return {'polygons': lambda: QgsVectorLayer(T + 'polys.shp', 'polygons', 'ogr'), 'points': lambda: QgsVectorLayer(T + 'points.shp', 'points', 'ogr'), 'lines': lambda: QgsVectorLayer(T + 'lines.shp', 'lines', 'ogr'),
            'raster': lambda: QgsRasterLayer(T + 'landsat.tif', 'raster', 'gdal'), 'mesh': lambda: QgsMeshLayer(T + 'mesh/quad_and_triangle.2dm', 'mesh', 'mdal'),
            'cloud': lambda: QgsPointCloudLayer(first('point_clouds/copc/sunshine-coast.copc.laz', 'point_clouds/copc/rgb.copc.laz'), 'cloud', 'copc'),
            'tiles': lambda: QgsVectorTileLayer('type=mbtiles&url=' + T + 'vector_tile/mbtiles_vt.mbtiles', 'tiles')}


def tests(home):
    QgsSettings().setValue('/projections/promptWhenMultipleTransformsExist', False, QgsSettings.Section.App); QgsSettings().setValue('/projections/unknownCrsBehavior', 'NoAction', QgsSettings.Section.App)
    watch = Watch(); web = Web(); out = []; make = layers(home); state = {'n': 0}
    for s in ('http', 'https', 'mailto'): QDesktopServices.setUrlHandler(s, web, 'open')

    def project(kind, edit=False):
        p = QgsProject.instance(); have = {l.name(): l for l in p.mapLayers().values()}
        if set(have) != set(make):
            p.clear(); have = {}
            for n, f in make.items():
                l = f(); assert l.isValid(), n; p.addMapLayer(l); have[n] = l
            iface.mapCanvas().setExtent(have['polygons'].extent())
        l = have[kind]; iface.setActiveLayer(l)
        if edit and not l.isEditable(): l.startEditing()
        if isinstance(l, QgsVectorLayer): l.selectAll()
        p.setDirty(False); return l

    def checked(f, pages=False, settle=.35):
        watch.begin(pages); web.seen.clear(); state['n'] += 1
        try: f(); wait(settle)
        finally: watch.end()
        bad = [x for x in watch.found if not x.startswith('window ')] + watch.errors
        if watch.open_windows(): bad.append('STAYS OPEN %s' % [type(w).__name__ for w in watch.open_windows()])
        assert not bad, ' || '.join(dict.fromkeys(bad))
        return ' '.join(dict.fromkeys(watch.found))[:200] + (' web ' + web.seen[0] if web.seen else '')

    def walk(owner, seen, path=''):
        for a in owner.actions():
            m = a.menu()
            if m:
                if id(m) not in seen: seen.add(id(m)); m.aboutToShow.emit(); yield from walk(m, seen, path + a.text().replace('&', '') + ' > ')
            elif not a.isSeparator() and id(a) not in seen: seen.add(id(a)); yield path + a.text().replace('&', ''), a

    def press(a, kind, edit):
        project(kind, edit)
        if not a.isEnabled(): return 'greyed out'
        before = a.isChecked(); r = checked(a.trigger)
        if a.isCheckable() and a.isChecked() != before and a.actionGroup() is None: a.trigger(); wait(.05)
        l = QgsProject.instance().mapLayersByName(kind)
        if edit and l and l[0].isEditable(): l[0].rollBack()
        return r

    project('polygons'); wait(1); acts, seen = [], set()
    for t, a in walk(W.menuBar(), seen): acts.append((t, a))
    for b in W.findChildren(QToolBar):
        for t, a in walk(b, seen, b.windowTitle() + ' : '): acts.append((t, a))
    acts = [(t, a) for t, a in acts if not LEAVE.search(a.objectName() + ' ' + t)]
    recent = re.compile(r'Open Recent|New from Template')
    acts = [(t, a) for t, a in acts if not recent.search(t)]
    for kind, edit in (('polygons', False), ('polygons', True), ('raster', False), ('points', True), ('lines', True), ('mesh', False), ('cloud', False), ('tiles', False)):
        for t, a in acts: out.append((f'press {kind}{" editing" if edit else ""} | {t} [{a.objectName()}]', lambda a=a, kind=kind, edit=edit: press(a, kind, edit)))
    for kind in make: out.append((f'properties {kind}', lambda kind=kind: checked(lambda: iface.showLayerProperties(project(kind)), pages=True, settle=1)))
    out.append(('options', lambda: checked(lambda: iface.showOptionsDialog(W), pages=True, settle=1)))
    out.append(('project properties', lambda: checked(iface.showProjectPropertiesDialog, pages=True, settle=1)))
    import processing
    def tool(id):
        project('polygons'); d = processing.createAlgorithmDialog(id, {}); assert d is not None, 'no window'
        r = checked(d.show, settle=.2)
        if not sip.isdeleted(d): d.close(); d.deleteLater()      # the LTS deletes its window itself
        return r
    for p in QgsApplication.processingRegistry().providers():
        for a in p.algorithms(): out.append((f'tool {a.id()}', lambda id=a.id(): tool(id)))
    def rss(): return '%d MB after %d windows' % (int(open('/proc/self/statm').read().split()[1]) * os.sysconf('SC_PAGE_SIZE') >> 20, state['n'])
    for i in range(len(out) // 100, 0, -1): out.insert(i * 100, (f'memory {i}', rss))
    return out

"""Steps the app through the screens shown in the store and the docs. Runs in the app's own Python console, on the
sample projects (maps/pack.sh in qgis-hydrology-plugins). screens.sh starts it and takes a picture at every stop."""
import os, time, traceback
from qgis.core import QgsProject, QgsPointXY, QgsRectangle
from qgis.PyQt.QtCore import QTimer, QObject
from qgis.PyQt.sip import isdeleted
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QDialog
from qgis.utils import iface, plugins

S = '/sdcard/Documents/qTabGIS samples/'
WAIT = 3.5                                        # seconds per screen; screens.sh can ask for more
win, canvas, prj = iface.mainWindow(), iface.mapCanvas(), QgsProject.instance()
layer = lambda name: prj.mapLayersByName(name)[0]
docks = lambda *words: [d for d in win.findChildren(QDockWidget) if any(w in d.objectName() + d.windowTitle() for w in words)]
later = lambda f: QTimer.singleShot(0, f)          # a dialog that waits for an answer must not hold up the steps


def project(name):
    iface.addProject(S + name); iface.messageBar().clearWidgets()


def close_dialogs():
    for w in QApplication.topLevelWidgets():
        # closing one window can delete others that are still on this list
        if not isdeleted(w) and w.isVisible() and w is not win and (isinstance(w, QDialog) or w.objectName().startswith(('QgsAttributeTable', 'QgsLayoutDesigner'))):
            w.close()


def layout():
    d = iface.openLayoutDesigner(prj.layoutManager().layouts()[0]); QTimer.singleShot(1500, d.view().zoomFull); keep.append(d)


def toolbox():
    import processing
    for d in docks('ProcessingToolbox'):
        d.show(); d.raise_()
    d = processing.createAlgorithmDialog('native:zonalstatisticsfb', {'INPUT': layer('Buildings'), 'INPUT_RASTER': layer('Flood depth')}); keep.append(d); d.show()


def hand():
    project('HAND Kickapoo River.qgz'); p = plugins['hand_modeler']; p.show(True); a = p.dock.widget(); panel = a.widget(); panel.guess(); panel.table.setFilePath(S + 'kickapoo_rating.csv')
    canvas.setExtent(QgsRectangle(669500, 4793000, 680500, 4803000)); panel.stage.setValue(3.5); panel.choose(QgsPointXY(674900, 4798000)); iface.messageBar().clearWidgets(); a.verticalScrollBar().setValue(0)


def bathymetry():
    plugins['hand_modeler'].show(False); project('BA-1 bathymetry.qgz'); p = plugins['bathymetry']; p.show(True); panel = p.dock.widget().widget()
    panel.bed.setLayer(layer('Depth')); canvas.setExtent(QgsRectangle(577000, 4056000, 600000, 4079000))
    panel.end(QgsPointXY(584200, 4070500)); panel.end(QgsPointXY(590800, 4070000)); panel.slope.setValue(0); panel.level.setValue(1000); QTimer.singleShot(1500, iface.messageBar().clearWidgets)


STEPS = [('flood-map', lambda: project('FL-1 flood depth.qgz')),
         ('symbology', lambda: later(lambda: iface.showLayerProperties(layer('Roads'), 'mOptsPage_Style'))),
         ('print-layout', layout), ('processing', toolbox),
         ('topography', lambda: project('TP-1 topography.qgz')), ('earthquakes', lambda: project('EQ-1 earthquakes.qgz')),
         ('attribute-table', lambda: iface.showAttributeTable(layer('Earthquake, by magnitude'))),
         ('hand-flood-modeler', hand), ('bathymetry', bathymetry)]
keep = []


class Steps(QObject):
    def __init__(self):
        super().__init__(win)
        self.away = [d for d in docks('PythonConsole', 'QMS', 'ProcessingToolbox') if d.isVisible()]
        for d in self.away:
            d.hide()
        self.i, self.since, self.said = -1, 0, False
        self.timer = QTimer(self); self.timer.timeout.connect(self.look); self.timer.start(200); self.next()

    def next(self):
        close_dialogs(); self.i += 1; self.since = time.time(); self.said = False
        if self.i > [n for n, _ in STEPS].index('processing'):
            for d in docks('ProcessingToolbox'):
                d.hide()
        if self.i == len(STEPS):
            self.end(); return
        try: STEPS[self.i][1]()
        except Exception: open(S + '_error', 'a').write(STEPS[self.i][0] + '\n' + traceback.format_exc())

    def look(self):
        name = STEPS[self.i][0] if self.i < len(STEPS) else ''
        if not self.said and time.time() - self.since > WAIT and not canvas.isDrawing():
            g = win.windowHandle(); open(S + '_ready', 'w').write('%s %d %d' % (name, round(g.width() * g.devicePixelRatio()), round(g.height() * g.devicePixelRatio()))); self.said = True
        elif self.said and os.path.exists(S + '_taken'):
            os.remove(S + '_taken'); os.remove(S + '_ready'); self.next()

    def end(self):
        self.timer.stop(); plugins['bathymetry'].show(False)
        for d in self.away:
            if 'Console' not in d.objectName(): d.show()
        project('FL-1 flood depth.qgz'); open(S + '_ready', 'w').write('END')


win._steps = Steps()

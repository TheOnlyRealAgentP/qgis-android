"""Lets the app pick up a test by itself when it starts, so that a crash needs nobody to type. Run once in the Python console; run it again with OFF = True to take it away."""
import os
from qgis.PyQt.QtCore import QStandardPaths
_f = os.path.join(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation), 'startup.py')
_mark = '# qTabGIS stress test'
if globals().get('OFF'):
    if os.path.exists(_f) and open(_f).read().startswith(_mark): os.remove(_f)
    print('stress startup', 'still there' if os.path.exists(_f) else 'removed')
elif os.path.exists(_f) and not open(_f).read().startswith(_mark): print('there is a startup.py of your own, left alone')
else:
    os.makedirs(os.path.dirname(_f), exist_ok=True)
    open(_f, 'w').write(_mark + '''
import os
from qgis.PyQt.QtCore import QTimer
def _go(n=0):
    from qgis.utils import iface
    f = %r + '/go.py'
    if not os.path.exists(f): return
    text = open(f).read(); from qgis.PyQt.QtWidgets import QApplication, QMessageBox
    if text.startswith('# at once'): exec(compile(text, f, 'exec'), {'__name__': 'stress'}); return
    box = QApplication.activeModalWidget()
    if isinstance(box, QMessageBox) and (box.objectName() == 'mRestoreSession' or box.windowTitle() == 'Restore Your Work'): box.button(QMessageBox.StandardButton.No).click()      # left by a test that was cut off
    # QGIS handles events while it is still starting. A test that began then would keep the start from ending, with a map that is held still.
    if iface is None or not iface.mainWindow().isVisible() or iface.mapCanvas().isFrozen(): QTimer.singleShot(1000, lambda: _go(n + 1)); return
    exec(compile(text, f, 'exec'), {'__name__': 'stress'})
QTimer.singleShot(2500, _go)
''' % HOME)
    print('stress startup installed', _f)

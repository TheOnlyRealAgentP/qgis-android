"""Stage `map`: a tap, two taps and a drag move the map to where the finger is, not somewhere else."""
from qgis.core import QgsPointXY, QgsProject, QgsRasterLayer
from qgis.PyQt.QtCore import QEvent, QEventLoop, QPointF, Qt, QTimer
from qgis.PyQt.QtGui import QMouseEvent
from qgis.PyQt.QtWidgets import QApplication
from qgis.utils import iface


def wait(s):
    l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def tests(home):
    c = iface.mapCanvas(); v = c.viewport(); T = QEvent.Type; L, N = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    QgsProject.instance().clear(); QgsProject.instance().addMapLayer(QgsRasterLayer(home + '/testdata/landsat.tif', 'raster', 'gdal'))

    def send(kind, x, y, button, buttons):
        QApplication.sendEvent(v, QMouseEvent(kind, QPointF(x, y), v.mapToGlobal(QPointF(x, y)), button, buttons, Qt.KeyboardModifier.NoModifier))

    def click(x, y): send(T.MouseMove, x, y, N, N); send(T.MouseButtonPress, x, y, L, L); send(T.MouseButtonRelease, x, y, L, N)
    def twice(x, y): click(x, y); send(T.MouseButtonDblClick, x, y, L, L); send(T.MouseButtonRelease, x, y, L, N)
    def at(x, y): return QgsPointXY(c.getCoordinateTransform().toMapCoordinates(x, y))

    def begin():
        iface.actionPan().trigger(); c.setRotation(0); c.zoomToFullExtent(); wait(.3); w, h = v.width(), v.height(); return w, h, w // 5, h // 4

    def near(a, b):
        off = a.distance(b) / c.mapUnitsPerPixel(); assert off < 2, f'{off:.1f} pixels off'; return f'{off:.2f} pixels off'

    def tap():
        w, h, x, y = begin(); p = at(x, y); u = c.mapUnitsPerPixel(); click(x, y); wait(.2); assert abs(c.mapUnitsPerPixel() / u - 1) < .01; return near(c.center(), p)

    def double(turn=0, times=1):
        w, h, x, y = begin(); c.setRotation(turn); wait(.2); p = at(x, y); u = c.mapUnitsPerPixel()
        for i in range(times): twice(x, y); wait(.2)
        zoom = u / c.mapUnitsPerPixel(); assert zoom > 1.2 ** times, f'zoomed {zoom:.2f} times'; r = near(at(x, y), p); c.setRotation(0); return f'{r}, {zoom:.1f} times closer'

    def drag():
        w, h, x, y = begin(); p = at(x, y); send(T.MouseButtonPress, x, y, L, L)
        for i in range(1, 6): send(T.MouseMove, x + 30 * i, y + 20 * i, N, L)
        send(T.MouseButtonRelease, x + 150, y + 100, L, N); wait(.2); return near(at(x + 150, y + 100), p)

    def then_tap():
        """After two taps, one more tap is a plain tap again."""
        w, h, x, y = begin(); twice(x, y); wait(.2); p = at(x, y); click(x, y); wait(.2); return near(c.center(), p)

    def after_a_drag():
        drag(); x, y = v.width() // 5, v.height() // 4; p = at(x, y); twice(x, y); wait(.2); return near(at(x, y), p)

    return [('one tap brings the place to the middle', tap), ('two taps zoom in where they are', double), ('four times two taps', lambda: double(times=4)),
            ('two taps on a turned map', lambda: double(turn=30)), ('a drag keeps the place under the finger', drag), ('two taps, then one', then_tap), ('two taps after a drag', after_a_drag)]

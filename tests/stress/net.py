"""Servers that misbehave: no answer, half an answer, rubbish, errors, answers for another question. A small web server inside the test plays all of them.

Every kind of online layer is opened against every kind of trouble, drawn and thrown away. The app may refuse the layer or leave the map empty. It may not hang, crash or lose the layers beside it.
"""
import random, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from qgis.core import QgsDataSourceUri, QgsNetworkAccessManager, QgsProject, QgsRasterLayer, QgsRectangle, QgsSettings, QgsVectorLayer, QgsVectorTileLayer, QgsCoordinateReferenceSystem, QgsPointCloudLayer
from qgis.PyQt.QtCore import QEventLoop, QTimer
from qgis.PyQt.QtWidgets import QApplication
from qgis.utils import iface

PNG = bytes.fromhex('89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f00050001ffa2d3a1c20000000049454e44ae426082')
WMS = '''<?xml version="1.0"?><WMS_Capabilities version="1.3.0" xmlns="http://www.opengis.net/wms" xmlns:xlink="http://www.w3.org/1999/xlink"><Service><Name>WMS</Name><Title>t</Title></Service><Capability><Request><GetCapabilities><Format>text/xml</Format><DCPType><HTTP><Get><OnlineResource xlink:href="{u}?"/></Get></HTTP></DCPType></GetCapabilities><GetMap><Format>image/png</Format><DCPType><HTTP><Get><OnlineResource xlink:href="{u}?"/></Get></HTTP></DCPType></GetMap></Request><Layer><Title>r</Title><CRS>EPSG:3857</CRS><Layer queryable="1"><Name>a</Name><Title>a</Title><CRS>EPSG:3857</CRS><EX_GeographicBoundingBox><westBoundLongitude>-180</westBoundLongitude><eastBoundLongitude>180</eastBoundLongitude><southBoundLatitude>-85</southBoundLatitude><northBoundLatitude>85</northBoundLatitude></EX_GeographicBoundingBox><BoundingBox CRS="EPSG:3857" minx="-20037508" miny="-20037508" maxx="20037508" maxy="20037508"/></Layer></Layer></Capability></WMS_Capabilities>'''
WFS = '''<?xml version="1.0"?><wfs:WFS_Capabilities version="2.0.0" xmlns:wfs="http://www.opengis.net/wfs/2.0" xmlns:ows="http://www.opengis.net/ows/1.1" xmlns:xlink="http://www.w3.org/1999/xlink"><ows:OperationsMetadata><ows:Operation name="GetFeature"><ows:DCP><ows:HTTP><ows:Get xlink:href="{u}?"/></ows:HTTP></ows:DCP></ows:Operation></ows:OperationsMetadata><wfs:FeatureTypeList><wfs:FeatureType><wfs:Name>a</wfs:Name><wfs:Title>a</wfs:Title><wfs:DefaultCRS>urn:ogc:def:crs:EPSG::3857</wfs:DefaultCRS><ows:WGS84BoundingBox><ows:LowerCorner>-180 -85</ows:LowerCorner><ows:UpperCorner>180 85</ows:UpperCorner></ows:WGS84BoundingBox></wfs:FeatureType></wfs:FeatureTypeList></wfs:WFS_Capabilities>'''
ESRI = '{{"currentVersion":10.9,"id":0,"name":"a","type":"Feature Layer","geometryType":"esriGeometryPoint","maxRecordCount":1000,"capabilities":"Map,Query,Data","singleFusedMapCache":false,"supportedImageFormatTypes":"PNG32","objectIdField":"id","extent":{{"xmin":-1000,"ymin":-1000,"xmax":1000,"ymax":1000,"spatialReference":{{"wkid":3857}}}},"fields":[{{"name":"id","type":"esriFieldTypeOID"}}],"layers":[{{"id":0,"name":"a"}}],"spatialReference":{{"wkid":3857}},"objectIdFieldName":"id","objectIds":[1,2,3],"count":3}}'
OAPIF = '{{"links":[{{"rel":"data","href":"{u}/collections","type":"application/json"}},{{"rel":"conformance","href":"{u}/conformance"}},{{"rel":"service-desc","type":"application/vnd.oai.openapi+json;version=3.0","href":"{u}/api"}},{{"rel":"items","type":"application/geo+json","href":"{u}/collections/a/items"}}],"id":"a","title":"a","conformsTo":["http://www.opengis.net/spec/ogcapi-features-1/1.0/conf/core"],"collections":[{{"id":"a","links":[]}}],"extent":{{"spatial":{{"bbox":[[-10,-10,10,10]]}}}},"openapi":"3.0.0","info":{{"version":"1"}},"paths":{{}},"type":"FeatureCollection","features":[{{"type":"Feature","id":"1","properties":{{"x":1}},"geometry":{{"type":"Point","coordinates":[1,1]}}}}]}}'
TROUBLE = ('fine', 'rubbish', 'half', 'empty', '404', '500', 'slow', 'never', 'hang up', 'other', 'loop', 'broken numbers', 'long')


class Server(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass

    def do_GET(self):
        try: _, kind, how, rest = self.path.split('/', 3)
        except ValueError: kind, how, rest = 'xyz', 'fine', self.path
        how = how.split('?')[0].replace('_', ' '); url = f'http://127.0.0.1:{self.server.server_address[1]}/{kind}/{how.replace(" ", "_")}/x'; head = 'text/xml'
        if kind == 'wms': body = PNG if 'GetMap' in self.path else WMS.format(u=url).encode(); head = 'image/png' if 'GetMap' in self.path else head
        elif kind == 'wfs': body = WFS.format(u=url).encode() if 'GetCapab' in self.path else b'<schema/>'
        elif kind == 'oapif': body, head = OAPIF.format(u=url).encode(), 'application/geo+json'
        elif kind.startswith('esri'): body, head = (PNG, 'image/png') if 'export' in self.path else (ESRI.format().encode(), 'application/json')
        else: body, head = PNG, 'image/png'
        status = 200; r = random.Random(self.path)
        if how == 'rubbish': body = bytes(r.randrange(256) for _ in range(3000))
        elif how == 'other': body, head = b'<html><body>Please sign in to the hotel network</body></html>', 'text/html'
        elif how == 'empty': body = b''
        elif how in ('404', '500'): status, body = int(how), b'no'
        elif how == 'broken numbers':
            b = bytearray(body)
            for i in range(len(b)):
                if 48 <= b[i] <= 57 and r.random() < .5: b[i] = r.choice(b'0123456789-.eNx')
            body = bytes(b)
        elif how == 'long': body = body + b' ' * 30_000_000
        try:
            if how == 'hang up': self.connection.shutdown(socket.SHUT_RDWR); return
            if how == 'never': time.sleep(25); return
            if how == 'loop': self.send_response(302); self.send_header('Location', self.path + '0'); self.send_header('Content-Length', '0'); self.end_headers(); return
            self.send_response(status); self.send_header('Content-Type', head); self.send_header('Content-Length', str(len(body))); self.end_headers()
            if how == 'half': self.wfile.write(body[:len(body) // 2]); self.wfile.flush(); self.connection.shutdown(socket.SHUT_RDWR); return
            if how == 'slow':
                for i in range(0, len(body), max(1, len(body) // 12)): self.wfile.write(body[i:i + max(1, len(body) // 12)]); self.wfile.flush(); time.sleep(.3)
                return
            self.wfile.write(body)
        except OSError: pass
        finally: self.close_connection = True
    do_POST = do_GET


def wait(s):
    l = QEventLoop(); QTimer.singleShot(int(s * 1000), l.quit); l.exec()


def source(kind, u):
    if kind == 'wms': return QgsRasterLayer(f'crs=EPSG:3857&format=image/png&layers=a&styles=&url={u}?', kind, 'wms')
    if kind == 'xyz': return QgsRasterLayer(f'type=xyz&zmax=19&url={u}/%7Bz%7D/%7Bx%7D/%7By%7D.png', kind, 'wms')
    if kind == 'wfs': return QgsVectorLayer(f"pagingEnabled='true' srsname='EPSG:3857' typename='a' url='{u}' version='auto'", kind, 'WFS')
    if kind == 'oapif': return QgsVectorLayer(f"typename='a' url='{u}'", kind, 'OAPIF')
    if kind == 'esrivector': return QgsVectorLayer(f"crs='EPSG:3857' url='{u}/FeatureServer/0'", kind, 'arcgisfeatureserver')
    if kind == 'esrimap': return QgsRasterLayer(f"crs='EPSG:3857' format='PNG32' layer='0' url='{u}/MapServer'", kind, 'arcgismapserver')
    if kind == 'tiles': return QgsVectorTileLayer(f'type=xyz&zmin=0&zmax=14&url={u}/%7Bz%7D/%7Bx%7D/%7By%7D.pbf', kind)
    if kind == 'copc': return QgsPointCloudLayer(f'{u}/a.copc.laz', kind, 'copc')
    if kind == 'geojson': return QgsVectorLayer(f'/vsicurl/{u}/a.geojson', kind, 'ogr')
    if kind == 'postgres':      # no answer in time: QGIS asks for another password, which stays away here
        t = QTimer(iface.mainWindow()); t.timeout.connect(lambda: [w.reject() for w in QApplication.topLevelWidgets() if w.isVisible() and w.inherits('QgsCredentialDialog')]); t.start(300); QTimer.singleShot(40000, t.deleteLater)
        d = QgsDataSourceUri(); d.setConnection('127.0.0.1', u.split(':')[2].split('/')[0], 'db', 'u', 'p'); d.setDataSource('public', 'a', 'geom', '', 'id'); return QgsVectorLayer(d.uri(False) + ' connect_timeout=3', kind, 'postgres')


def tests(home):
    server = ThreadingHTTPServer(('127.0.0.1', 0), Server); server.daemon_threads = True; threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_address[1]}'; QgsNetworkAccessManager.setTimeout(6000); own = QgsVectorLayer(home + '/testdata/points.shp', 'own', 'ogr'); out = []; most = {}

    def one(kind, how):
        p = QgsProject.instance(); c = iface.mapCanvas(); p.clear(); p.addMapLayer(own.clone()); t = time.time(); l = source(kind, f'{base}/{kind}/{how.replace(" ", "_")}/x'); made = time.time() - t; ok = l.isValid()
        if ok or kind in ('xyz', 'tiles'): p.addMapLayer(l)
        c.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:3857')); c.setExtent(QgsRectangle(-2e6, -2e6, 2e6, 2e6)); c.refresh(); wait(1.2); drawing = c.isDrawing(); t = time.time(); c.stopRendering(); p.clear(); stopped = time.time() - t; wait(.05); assert stopped < 8, f'took {stopped:.0f} s to stop'
        assert made < 45, f'held the program for {made:.0f} s'; p.setDirty(False); return f'{"opened" if ok else "refused"} in {made:.1f} s' + (', still drawing after a second' if drawing else '')
    for kind in ('wms', 'xyz', 'wfs', 'oapif', 'esrivector', 'esrimap', 'tiles', 'copc', 'geojson', 'postgres'):
        for how in TROUBLE:
            if kind == 'postgres' and how != 'fine': continue
            out.append((f'{kind}: {how}', lambda kind=kind, how=how: one(kind, how)))
    out.append(('server gone', lambda: (server.shutdown(), server.server_close(), QgsNetworkAccessManager.setTimeout(60000), one('wms', 'fine'))[-1])); return out

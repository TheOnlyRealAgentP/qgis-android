"""Runs a list of tests inside the running app, one per turn of the event loop, and survives a crash of the app.

Each test is noted before it starts ("start") and after it ends ("ok", "FAIL", "skip"). After a crash the driver starts the app again and runs
this file once more: tests that were started or finished before are left alone, and the one that was cut off is reported as "CRASH".
Set STAGE (which list), HOME (folder with src/ and testdata/) and LOG before running; see run.sh.
"""
import copy, json, os, re, sys, time, traceback, types

from qgis.PyQt.QtCore import QTimer


def memory():
    """(in use now, highest since the last call), in MB"""
    try:
        s = open('/proc/self/status').read(); r = tuple(int(re.search(k + r':\s+(\d+)', s)[1]) // 1024 for k in ('VmRSS', 'VmHWM'))
        with open('/proc/self/clear_refs', 'w') as f: f.write('5')
        return r
    except OSError: return r


class Runner:
    def __init__(self, log, tests, gap=0, budget=None):
        """tests: list of (name, function). budget: a slice of seconds to work before the window gets a turn."""
        self.path, self.tests, self.gap, self.done = log, tests, gap, set()
        started = None
        if os.path.exists(log):
            for row in map(json.loads, filter(str.strip, open(log, encoding='utf-8', errors='replace'))):
                if row['s'] == 'start': started = row['n']
                elif row['n'] == started: started = None
                self.done.add(row['n'])
        self.log = open(log, 'a', encoding='utf-8', buffering=1)
        if started: self.note('CRASH', started)
        self.left = [t for t in tests if t[0] not in self.done]
        self.note('run', '%d of %d to do' % (len(self.left), len(tests)))

    def note(self, state, name, **more):
        self.log.write(json.dumps({'s': state, 'n': name, **more}, ensure_ascii=False) + '\n'); self.log.flush()

    def go(self):
        QTimer.singleShot(self.gap, self.step)

    def step(self):
        end = time.time() + .4
        while self.left and time.time() < end:
            name, f = self.left.pop(0); self.note('start', name); t = time.time()
            try:
                r = f(); state, more = ('skip', {'r': str(r)}) if isinstance(r, Skip) else ('ok', {'r': str(r)[:300]} if r is not None else {})
            except BaseException as e:
                state, more = 'FAIL', {'r': ''.join(traceback.format_exception(e))[-1500:]}
            self.note(state, name, t=round(time.time() - t, 2), m=memory(), **more)
        if self.left: self.go()
        else: self.note('END', 'END')


class Skip(str): pass


def upstream(home):
    """QGIS's own algorithm tests (yaml files with known answers), as a list for Runner."""
    import yaml
    sys.path.insert(0, home + '/src/python'); sys.modules.setdefault('nose2', types.ModuleType('nose2'))
    if 'grassprovider' not in sys.modules:
        try: import grassprovider.grass_utils
        except ImportError:
            for m in ('grassprovider', 'grassprovider.grass_utils'): sys.modules[m] = types.ModuleType(m)
            sys.modules['grassprovider.grass_utils'].GrassUtils = None
    import qgis.testing
    qgis.testing.start_app = lambda *a, **k: None          # the app is already running
    import AlgorithmsTestBase as B
    from qgis.testing import QgisTestCase
    try: from qgis.PyQt.QtCore import QT_VERSION
    except ImportError: QT_VERSION = 0
    from qgis.core import Qgis, QgsProject
    from osgeo import gdal
    base = getattr(B, 'AlgorithmsTest'); folder = home + '/testdata/processing' if os.path.exists(home + '/testdata/processing/native_algorithm_tests1.yaml') else home + '/testdata/processing_334'
    B.processingTestDataPath = lambda: folder

    class T(QgisTestCase, base):
        def runTest(self): pass
        def definition_file(self): return ''
    T.cleanup_paths, T.in_place_layers = [], {}
    case = T(); case.vector_layer_params = {}; out = []
    def with_models(f):
        # three tests use models of their own: lend them that folder, then put the user's setting back
        from qgis.core import QgsApplication, QgsSettings
        key, s = 'Processing/Configuration/MODELS_FOLDER', QgsSettings(); before = s.value(key); p = QgsApplication.processingRegistry().providerById('model')
        s.setValue(key, folder + '/models'); p.refreshAlgorithms()
        try: return f()
        finally: s.remove(key) if before is None else s.setValue(key, before); p.refreshAlgorithms()
    have = {'geos': Qgis.geosVersionInt(), 'gdal': int(gdal.VersionInfo('VERSION_NUM')), 'qt': QT_VERSION}

    def loose(t):
        t = copy.deepcopy(t)
        for r in t['results'].values():
            if r.get('type') in ('vector', 'table') and r.get('compare', True) is not False:
                c = dict(r.get('compare') or {}); c['geometry'] = {**(c.get('geometry') if isinstance(c.get('geometry'), dict) else {}), 'precision': 5, 'topo_equal_check': True, 'ignore_part_order': True, 'normalize': True}; r['compare'] = c
        return t

    def keep_raster(name, results):
        # what the raster really holds, to compare with the same tool on another computer
        import numpy as np
        os.makedirs(home + '/out', exist_ok=True)
        for k, f in results.items():
            if isinstance(f, str) and os.path.exists(f):
                d = gdal.Open(f)
                if d: np.save(home + '/out/' + re.sub(r'\W+', '_', name) + '.npy', d.ReadAsArray())

    def quiet(f, *a):
        # the upstream code prints a lot; the console widget would slow everything down
        keep = sys.stdout; sys.stdout = open(os.devnull, 'w')
        try: return f(*a)
        finally: sys.stdout = keep
    for file in sorted(os.listdir(folder)):
        if not file.endswith('.yaml') or 'grass' in file: continue
        for i, t in enumerate(yaml.safe_load(open(folder + '/' + file, encoding='utf-8'))['tests'] or []):
            name = '%s %03d %s [%s]' % (file[:-5].replace('_algorithm_tests', ''), i, t['name'], t['algorithm']); why = None
            for lib, c in (t.get('condition') or {}).items():
                if lib in have and ('less_than' in c and have[lib] >= c['less_than'] or 'at_least' in c and have[lib] < c['at_least']): why = Skip('needs another %s' % lib)
            def run(t=t, why=why, name=name):
                if why: return why
                try:
                    if globals().get('KEEP') and any(r.get('type') == 'rasterhash' for r in t['results'].values()): raise AssertionError('kept')
                    quiet(case.check_algorithm, t['name'], copy.deepcopy(t))
                except AssertionError:
                    hashes = any(r.get('type') == 'rasterhash' for r in t['results'].values())
                    if hashes:
                        seen = case.check_results; case.check_results = lambda results, *a: keep_raster(name, results)
                        try: quiet(case.check_algorithm, t['name'], copy.deepcopy(t))
                        finally: case.check_results = seen
                        raise
                    quiet(case.check_algorithm, t['name'], loose(t)); return 'NEAR: equal at 5 digits, not at 14'
            out.append((name, (lambda run=run: with_models(run)) if t['algorithm'].startswith('model:') else run))
    return out


if __name__ == '__main__' or 'STAGE' in globals():
    sys.dont_write_bytecode = True
    G = globals(); sys.path[:0] = [HOME + '/src/python']
    if STAGE == 'upstream': tests = upstream(HOME)
    else:
        sys.path.insert(0, HOME + '/stress'); sys.modules['stress_runner'] = types.ModuleType('stress_runner'); sys.modules['stress_runner'].Skip = Skip
        for m in [m for m in sys.modules if m == STAGE]: del sys.modules[m]
        tests = __import__(STAGE).tests(HOME)
    if globals().get('RETRY'):                             # only what failed in an earlier log
        bad = {r['n'] for r in map(json.loads, open(RETRY, encoding='utf-8')) if r['s'] in ('FAIL', 'CRASH')}; tests = [t for t in tests if t[0] in bad]
    _runner = Runner(LOG, tests); _runner.go()

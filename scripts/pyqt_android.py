"""Run sip-build for Android without needing a device.

PyQt normally builds small test programs and runs them to learn which Qt features exist.
Those programs only contain preprocessor checks, so here the Android compiler answers them.
Everything else is PyQt's own build, unmodified. Used by build-pyqt.sh.
"""
import os
import re
import subprocess
import sys

from pyqtbuild import bindings as b

CXX, QT = os.environ['PYQT_CXX'], os.environ['PYQT_QT']
INC = [f'-I{QT}/include'] + [f'-I{QT}/include/{d}' for d in sorted(os.listdir(f'{QT}/include'))]
FLAGS = ['-std=c++17', '-fPIC', '-D__ANDROID_UNAVAILABLE_SYMBOLS_ARE_WEAK__'] + INC


def features(path):
    """The lines a config test would print."""
    done = subprocess.run([CXX, '-E', '-P', *FLAGS, path], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f'{path}: {done.stderr[-2000:]}')
    main = done.stdout[done.stdout.rindex('int main('):]
    found = re.findall(r'(if \(sizeof[^;]*?\)\s*)?out << "([^"]*)"', main)
    # The one runtime check is sizeof(qreal) != sizeof(double), which is false on 64-bit Android.
    return [text.strip().replace('\\n', '') for runtime, text in found if not runtime]


def is_buildable(self):
    qt_modules = [m for m in getattr(self, 'qmake_QT', []) if not m.startswith('-')]
    lib = self.name
    if not os.path.isdir(f'{QT}/include/{lib}'):
        self.project.progress(f'{lib}: not in Qt for Android')
        return False
    test = os.path.join(self.project.tests_dir, f'cfgtest_{self.name}.cpp')
    if os.path.isfile(test):
        out = features(test)
        self.project.progress(f'{lib}: {" ".join(out) or "all features"}')
        return self.handle_test_output(out)
    if self.test_statement:
        source = ''.join(f'#include <{h}>\n' for h in self.test_headers) + f'int main() {{ {self.test_statement}; }}\n'
        done = subprocess.run([CXX, '-fsyntax-only', *FLAGS, '-xc++', '-'], input=source, capture_output=True, text=True)
        self.project.progress(f'{lib}: {"ok" if not done.returncode else "does not compile, skipped"} {qt_modules}')
        return done.returncode == 0
    return True


b.PyQtBindings.is_buildable = is_buildable

if __name__ == '__main__':
    from sipbuild.tools.build import main
    sys.exit(main())

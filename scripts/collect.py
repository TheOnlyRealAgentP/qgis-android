"""Gather everything the app ships and lay it out the way Android wants it.

    collect.py WORKSPACE QGIS_VERSION OUTPUT_DIR

Output:
  libs/        native libraries for the APK. Android only installs files named lib*.so, so
               versioned names (libecpg.so.6) are renamed and every reference to them updated.
  assets/      desktop.zip      share/, python/ : unpacked on first start by Install.java
               desktop.version  "id file-count", tells the app when to unpack again
               desktop.tools    command-line programs, shipped as libtool_NAME.so; NAME=PROGRAM is another name for one
  report.txt   what was collected and why
"""
import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

work, version, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
qt = next((work / 'qt').glob('6.*/android_arm64_v8a'))
deps = work / 'build/deps/arm64-android-qgis'
inst = work / f'build/qgis-{version}-install'
pyhome = work / 'build/python-android/prefix'
site = work / 'build/python-site'
ndk = Path(os.environ['ANDROID_NDK_ROOT']) / 'toolchains/llvm/prebuilt/linux-x86_64'
patchelf = str(work / 'tools/env/bin/patchelf')
strip = str(ndk / 'bin/llvm-strip')

# Part of Android itself: never bundled.
SYSTEM = {f'lib{n}.so' for n in ('c m dl log android z EGL GLESv1_CM GLESv2 GLESv3 jnigraphics OpenSLES vulkan '
                                 'mediandk camera2ndk aaudio nativewindow binder_ndk OpenMAXAL sync neuralnetworks').split()}
# GDAL and PDAL programs that Processing and the raster menus start as separate processes.
TOOLS = ('gdalwarp gdal_translate gdalbuildvrt gdaldem gdalinfo gdaladdo gdal_contour gdal_grid gdal_rasterize gdaltindex '
         'gdal_viewshed gdallocationinfo gdaltransform gdalsrsinfo gdalmanage gdalenhance nearblack ogr2ogr ogrinfo '
         'ogrtindex gdal_footprint gdal pdal pdal_wrench untwine').split()
# Qt plugins, by folder. Qt finds them by file name in the library folder.
QT_PLUGINS = ('platforms/*qtforandroid* imageformats/* iconengines/* sqldrivers/* tls/*openssl* tls/*certonly* networkinformation/* '
              'position/* multimedia/* styles/* sceneparsers/* geometryloaders/* renderers/* renderplugins/* generic/*').split()
# Qt looks for OpenSSL under these names; the plain ones belong to Android's own, different library.
RENAME = {
    # Android has libraries of these names itself, built differently. A program started by the app (gdalwarp)
    # would hand ours to the system's own libraries, and those then don't load.
    **{f'lib{n}.so': f'lib{n}_app.so' for n in ('curl', 'jpeg', 'lz4', 'lzma', 'tinyxml2', 'xml2')},
    'libssl.so': 'libssl_3.so', 'libcrypto.so': 'libcrypto_3.so', 'libqgis.so': 'libqgis_arm64-v8a.so'}
report = []


def run(*a):
    return subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True).stdout


def needed(path):
    return run(patchelf, '--print-needed', path).split()


def plain(name):
    """libfoo.so.1.2 -> libfoo.so ; foo.so -> libfoo.so"""
    name = re.sub(r'\.so(\.\d+)+$', '.so', name)
    name = name if name.startswith('lib') else 'lib' + name
    return RENAME.get(name, name)


def is_elf(p):
    with open(p, 'rb') as f:
        return f.read(4) == b'\x7fELF'


search = [inst / 'lib', work / 'build/qtlibs/lib', deps / 'lib', qt / 'lib', pyhome / 'lib', work / 'build/openblas/out/lib',
          ndk / 'sysroot/usr/lib/aarch64-linux-android']


def find(name):
    for d in search:
        if (d / name).exists():
            return (d / name).resolve() if not (d / name).is_symlink() else (d / name)
    return None


libs = out / 'libs/arm64-v8a'
shutil.rmtree(out, ignore_errors=True)
libs.mkdir(parents=True)
(out / 'assets').mkdir()
queue, done, missing = [], {}, {}


def add(path, name, why):
    if name in done:
        return
    done[name] = str(path)
    dst = libs / name
    shutil.copy2(Path(path).resolve(), dst)
    dst.chmod(0o755)
    report.append(f'{name:48} {why}')
    queue.append(dst)


# 1. QGIS: the app, its libraries, data providers, plugins and login methods
for p in sorted((inst / 'lib').glob('*.so')):
    add(p, plain(p.name), 'QGIS')
# 2. programs
tools = []
for t in TOOLS:
    p = next((c for c in (deps / f'tools/gdal/{t}', deps / f'tools/pdal/{t}', inst / f'bin/{t}', inst / f'lib/qgis/{t}',
                          inst / f'lib/{t}') if c.is_file() and is_elf(c)), None)
    if p:
        add(p, f'libtool_{t}.so', 'program'); tools.append(t)
    else:
        report.append(f'-- program not built: {t}')
# python3, which also stands in for GDAL's Python tools (gdal_merge.py): see android/native/python3.c
def compiled(source, target, *flags):
    run(ndk / 'bin/aarch64-linux-android28-clang', '-O2', '-Wall', '-Wl,-z,max-page-size=16384', '-o', target,
        Path(__file__).parent.parent / 'android/native' / source, *flags)
    return target


launcher = compiled('python3.c', out / 'python3', pyhome / 'lib/libpython3.14.so')
add(launcher, 'libtool_python3.so', 'program'); tools.append('python3'); launcher.unlink()
# passes the environment on to the translated program on Intel devices: see android/native/environment.c
setter = compiled('environment.c', out / 'environment.so', '-shared')
add(setter, 'libqtabgis_environment.so', 'start-up'); setter.unlink()
# 3. Qt plugins, and OpenSSL, which Qt opens by name while running
for pattern in QT_PLUGINS:
    for p in sorted((qt / 'plugins').glob(pattern + '.so' if pattern.endswith('*') else pattern)):
        ours = work / 'build/qtlibs/plugins' / p.relative_to(qt / 'plugins')   # rebuilt with patches/qtbase
        add(ours if ours.exists() else p, p.name, 'Qt plugin, patched' if ours.exists() else 'Qt plugin')
for n in ('libssl.so', 'libcrypto.so'):
    add(find(n), plain(n), 'opened by Qt')
# 4. Python itself, and what its own modules and PyQt need
add(pyhome / 'lib/libpython3.14.so', 'libpython3.14.so', 'Python')

# --- data -------------------------------------------------------------------
data = out / 'data'
IGN = shutil.ignore_patterns('__pycache__', '*.a', '*.pyi', '*.sip', '*.toml', 'bindings', 'test', 'tests', 'idlelib', 'tkinter',
                             'turtledemo', 'config-3*', '*.whl')
shutil.copytree(inst / 'share', data / 'share', ignore=shutil.ignore_patterns('__pycache__', '*.pyi', 'doc', 'man', 'applications', 'icons'))
for name in ('gdal', 'proj'):
    shutil.copytree(deps / 'share' / name, data / 'share' / name, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('*.cmake', 'usage', 'copyright', 'vcpkg*', '*.spdx.json'))
std = data / 'python/lib/python3.14'
shutil.copytree(pyhome / 'lib/python3.14', std, ignore=IGN)
shutil.copytree(site, std / 'site-packages', dirs_exist_ok=True, ignore=IGN)
extra = work / 'build/python-pure'
if extra.exists():
    shutil.copytree(extra, std / 'site-packages', dirs_exist_ok=True, ignore=IGN)
for p in sorted((std / 'site-packages/osgeo_utils').glob('[a-z]*.py')):
    tools += [f'{p.stem}=python3', f'{p.name}=python3']
(data / 'share/ssl').mkdir(parents=True)
shutil.copy2(extra / 'certifi/cacert.pem', data / 'share/ssl/cacert.pem')

# Plugins that come with the app and start switched on. Optional: without them the app is plain QGIS.
plugins = sorted((work / 'hydro-plugins/dist').glob('*.zip'))
for p in plugins:
    with zipfile.ZipFile(p) as z:
        for n in z.namelist():
            if '/bin/' not in n or '/bin/android-aarch64/' in n:
                z.extract(n, data / 'share/qgis/python/plugins')
    report.append(f'plugin {p.stem}')
if plugins:
    with open(data / 'share/qgis/resources/qgis_global_settings.ini', 'a') as f:
        f.write('\n[PythonPlugins]\n' + ''.join(f'{p.stem}=true\n' for p in plugins))

if version.startswith('3.'):
    # QGIS 4 draws maps for the real resolution of the screen. QGIS 3 can, but takes an old monitor for granted unless
    # told otherwise, and everything on the map gets tiny. Settings > Options > Canvas and Legend has the switch.
    ini = data / 'share/qgis/resources/qgis_global_settings.ini'
    text = ini.read_text()
    ini.write_text(text.replace('[gui]\n', '[gui]\nrespect-screen-dpi=true\n', 1) if '[gui]\n' in text else text + '\n[gui]\nrespect-screen-dpi=true\n')

modules = [p for p in data.rglob('*.so') if is_elf(p)]
for m in modules:
    m.chmod(0o755)
    queue.append(m)

# --- follow dependencies until nothing new turns up -----------------------------
while queue:
    f = queue.pop()
    for n in needed(f):
        if n in SYSTEM:
            continue
        target = plain(n)
        if target != n:
            run(patchelf, '--replace-needed', n, target, f)
        if target in done:
            continue
        src = find(n) or find(target)
        if src is None:
            missing.setdefault(n, []).append(f.name); continue
        add(src, target, f'needed by {f.name}')

for p in sorted(libs.glob('*.so')):
    if not p.name.startswith('libtool_'):
        run(patchelf, '--set-soname', p.name, p)
for p in list(libs.glob('*.so')) + modules:
    run(strip, '--strip-unneeded', p)

# --- nothing about the computer it was built on
# Compilers write the full name of source files into libraries (for error messages), and with it the user's name.
# The stand-ins are exactly as long, so nothing inside a library moves.
home, kernel = str(Path.home()).encode(), platform.release().encode()
user = Path.home().name.encode()
SWAP = {home: home[:-len(user)] + (b'build' * len(user))[:len(user)], kernel: b'x86_64'.ljust(len(kernel))}
cleaned = 0
for p in [*libs.glob('*.so'), *(p for p in data.rglob('*') if p.is_file() and not p.is_symlink())]:
    blob = p.read_bytes()
    if any(word in blob for word in SWAP):
        for word, other in SWAP.items():
            blob = blob.replace(word, other)
        p.write_bytes(blob); cleaned += 1
    if home in blob or b'/' + user + b'/' in blob:
        sys.exit(f'{p} still names the user of this computer')
report.append(f'-- names of this computer taken out of {cleaned} files')

# --- 16 KB pages: a Google Play rule, and Android refuses misaligned files on such devices
bad = []
for p in list(libs.glob('*.so')) + modules:
    for line in run(ndk / 'bin/llvm-readelf', '-lW', p).splitlines():
        if line.strip().startswith('LOAD') and int(line.split()[-1], 16) < 0x4000:
            bad.append(p.name); break

files = sorted(p for p in data.rglob('*') if p.is_file())
digest = hashlib.sha256()
with zipfile.ZipFile(out / 'assets/desktop.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in files:
        rel = p.relative_to(data).as_posix()
        info = zipfile.ZipInfo(rel, (2026, 1, 1, 0, 0, 0))     # fixed time: same input, same zip
        info.compress_type = zipfile.ZIP_DEFLATED
        blob = p.read_bytes()
        digest.update(rel.encode()); digest.update(hashlib.sha256(blob).digest())
        z.writestr(info, blob)
(out / 'assets/desktop.version').write_text(f'{digest.hexdigest()[:16]} {len(files)}\n')
(out / 'assets/desktop.tools').write_text('\n'.join(tools) + '\n')
(out / 'report.txt').write_text('\n'.join(report) + '\n')

size = lambda ps: sum(p.stat().st_size for p in ps) / 1e6
print(f'{len(done)} libraries, {size(libs.glob("*.so")):.0f} MB; {len(tools)} programs; '
      f'{len(files)} data files, {size(files):.0f} MB, zipped {size([out / "assets/desktop.zip"]):.0f} MB')
if bad:
    print('NOT 16 KB aligned:', ', '.join(sorted(bad)))
if missing:
    print('MISSING:')
    for n, by in missing.items():
        print(f'  {n}  (for {", ".join(by[:4])})')
    sys.exit(1)

#!/usr/bin/env python3
"""sdist.py NAME VERSION DIR: download a source package from PyPI and check its SHA-256."""
import hashlib, json, pathlib, sys, time, urllib.request
name, version, folder = sys.argv[1:]
def get(url):
    for i in range(8):
        try: return urllib.request.urlopen(url, timeout=40).read()
        except OSError as e: err = e; time.sleep(2 + i)
    raise err
for f in json.loads(get(f'https://pypi.org/pypi/{name}/{version}/json'))['urls']:
    if f['packagetype'] == 'sdist':
        out = pathlib.Path(folder) / f'{name}-{version}.tar.gz'
        if not (out.exists() and hashlib.sha256(out.read_bytes()).hexdigest() == f['digests']['sha256']):
            data = get(f['url'])
            assert hashlib.sha256(data).hexdigest() == f['digests']['sha256'], 'checksum mismatch'
            out.write_bytes(data)
        print(out); break
else: sys.exit(f'{name} {version}: no source package')

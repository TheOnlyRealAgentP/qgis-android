#!/usr/bin/env python3
"""Fail if docs/ quotes a line of our code that is no longer in the code."""
import pathlib, re, sys
root = pathlib.Path(__file__).resolve().parent.parent
norm = lambda s: re.sub(r'\s+', ' ', re.sub(r'\s//.*$', '', s)).strip()      # the docs may explain a line in a comment of their own
files = [*root.glob('android/src/**/*.java'), *root.glob('scripts/*.*'), *root.glob('patches/*/*.patch'),
         *root.glob('android/native/*.c'), *(p for p in root.glob('qgis-additions/**/*.*') if p.is_file())]
have = {norm(l.lstrip('+') if p.suffix == '.patch' and cut else l) for p in files for l in p.read_text(encoding='utf-8').splitlines() for cut in (0, 1)}
bad = [f'{d.name}: {l}' for d in root.glob('docs/*.md')
       for b in re.findall(r'```(?:java|python|diff|cpp|c|cmake)\n(.*?)```', d.read_text(), re.S)
       for l in b.splitlines() if norm(l) and not re.match(r'(//|#) (android|patches)/', l) and norm(l) not in have]
print('\n'.join(bad) or 'every quoted line is in the code'); sys.exit(bool(bad))

#!/usr/bin/env python3
"""Fail if docs/ quotes a line of our code that is no longer in the code."""
import pathlib, re, sys
root = pathlib.Path(__file__).resolve().parent.parent
norm = lambda s: re.sub(r'\s+', ' ', s).strip()
files = [*root.glob('android/src/**/*.java'), *root.glob('scripts/*.*'), *root.glob('patches/*/*.patch')]
have = {norm(l) for p in files for l in p.read_text(encoding='utf-8').splitlines()}
bad = [f'{d.name}: {l}' for d in root.glob('docs/*.md')
       for b in re.findall(r'```(?:java|python|diff|bash)\n(.*?)```', d.read_text(), re.S)
       for l in b.splitlines() if norm(l) and not l.startswith('// android/') and norm(l) not in have]
print('\n'.join(bad) or 'every quoted line is in the code'); sys.exit(bool(bad))

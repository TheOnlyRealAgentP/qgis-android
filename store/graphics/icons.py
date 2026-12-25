"""Draws the app icons once, and writes each as SVG (store, Linux) and as Android vector drawables. All shapes are our own.
usage: icons.py OUT [NAME...]   (qtabgis, qtabgis-lts, mapwindow)"""
import sys, os
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)

def rr(x, y, w, h, r, ccw=False):
    if ccw: return f'M{x+r},{y} A{r},{r} 0 0 0 {x},{y+r} V{y+h-r} A{r},{r} 0 0 0 {x+r},{y+h} H{x+w-r} A{r},{r} 0 0 0 {x+w},{y+h-r} V{y+r} A{r},{r} 0 0 0 {x+w-r},{y} Z'
    return f'M{x+r},{y} H{x+w-r} A{r},{r} 0 0 1 {x+w},{y+r} V{y+h-r} A{r},{r} 0 0 1 {x+w-r},{y+h} H{x+r} A{r},{r} 0 0 1 {x},{y+h-r} V{y+r} A{r},{r} 0 0 1 {x+r},{y} Z'
def circle(x, y, r): return f'M{x-r},{y} A{r},{r} 0 1 1 {x+r},{y} A{r},{r} 0 1 1 {x-r},{y} Z'
def diag(a, b, h, c=54):      # a bar along the diagonal, from a to b (both x = y), h to each side
    h = round(h * .7071, 2); return f'M{a+h},{a-h} L{b+h},{b-h} L{b-h},{b+h} L{a-h},{a+h} Z'

# path: (data, fill, stroke, stroke width); a fill can be ('grad', x1, y1, x2, y2, from, to); 'clip' starts a clipped group, 'end' closes it
def qtab(bg, lts):
    ring = rr(26, 26, 52, 52, 16) + ' ' + rr(34, 34, 36, 36, 8, True)
    if lts: ring_c = ('grad', 26, 26, 78, 78, '#B4D335', '#5FA52E')
    else: ring_c = ('grad', 26, 26, 78, 78, '#93B023', '#4F8F2B')
    p = [('clip', rr(33, 33, 38, 38, 9)), (rr(33, 33, 38, 38, 9), '#F3F1E2', None, 0),
         ('M33,33 H56 C55,39 50,42 46,45 C42,48 38,48 33,49 Z', '#CFE3A4', None, 0),
         ('M33,33 H48 C47,37 44,39 41,41 C38,43 36,43 33,43 Z', '#A9CC6B', None, 0),
         ('M71,43 C66,45 63,49 61,52 C59,56 64,60 71,60 Z', '#CFE3A4', None, 0),
         ('M61,30 C58,38 62,42 56,47 C50,52 44,51 42,57 C40,63 43,67 40,74', None, '#3E9BD6', 4.2),
         ('M30,60 C38,58 46,63 54,62 C62,61 66,66 74,66', None, '#F2A53A', 2.2),
         ('end',), (ring, ring_c, None, 0)]
    p += [('M46.4,46.4 L60.6,51.3 L88.7,79.4 L79.4,88.7 L51.3,60.6 Z', bg, None, 0)]
    a, b, c, h = 56.5, 73.6, 77.4, 4.1; k = round(h * .7071, 2)
    p += [(f'M49.6,49.6 L{a+k},{a-k} L{a-k},{a+k} Z', '#F7D9A8', None, 0), ('M49.6,49.6 L53.2,50.8 L50.8,53.2 Z', '#33413A', None, 0),
          (diag(a, b, h), '#EF7B1A', None, 0), (f'M{a+k},{a-k} L{b+k},{b-k} L{b},{b} L{a},{a} Z', '#F79A45', None, 0),
          (diag(b, c, h), '#F6E04B', None, 0)]
    if lts:      # L T S, drawn as strokes so that no font is needed
        p += [(rr(24, 67.4, 29, 13.6, 4), bg, None, 0), (rr(25.4, 68.8, 26.2, 10.8, 3), '#F6E04B', None, 0)]
        p += [(d, None, '#20352A', 1.9) for d in ('M30.4,71 V77.4 H34', 'M36.2,71 H41 M38.6,71 V78.3', 'M47.2,71.9 C46.4,70.6 43.2,70.7 43.2,72.6 C43.2,74.6 47.4,73.9 47.4,76 C47.4,78 43.9,78 43,76.6')]
    return p
def ell(x, y, a, b): return f'M{x-a},{y} A{a},{b} 0 1 1 {x+a},{y} A{a},{b} 0 1 1 {x-a},{y} Z'
def window(bg):
    x, y, r = 67.5, 65.5, 16
    p = [(rr(24, 28, 53, 46, 6), '#FFFFFF', None, 0), ('M24,38.5 V34 A6,6 0 0 1 30,28 H71 A6,6 0 0 1 77,34 V38.5 Z', ('grad', 24, 28, 77, 38, '#12A5E8', '#1E3F95'), None, 0)]
    p += [(circle(a, 33.3, 1.7), '#FFFFFF', None, 0) for a in (62.4, 67.2, 72)]
    p += [('clip', rr(27.2, 41.5, 46.6, 29.3, 2.5)), (rr(27.2, 41.5, 46.6, 29.3, 2.5), ('grad', 27, 41, 27, 71, '#8FDDF8', '#E4F6FD'), None, 0),
          ('M24,66 L38,47.5 L45,56.5 L52,45 L70,72 H24 Z', '#2F78C4', None, 0), ('M38,47.5 L42,52.7 L39.6,54.6 L37.4,52.6 L34.6,53.4 L33.8,53.1 Z', '#FFFFFF', None, 0), ('M52,45 L56.4,51.6 L53.6,53.4 L51.2,51 L48,51.6 Z', '#FFFFFF', None, 0),
          ('M24,65 C34,59 42,66 50,63 C58,60 66,62 76,60 V74 H24 Z', '#58B368', None, 0), ('end',)]
    p += [(circle(x, y, r + 2), bg, None, 0), (circle(x, y, r), ('grad', x - r, y - r, x + r, y + r, '#19B2F0', '#1E3F95'), None, 0),
          ('clip', circle(x, y, r)), (ell(x, y, 7, r), None, '#FFFFFF', 1.7), (f'M{x-r},{y} H{x+r}', None, '#FFFFFF', 1.7), (f'M{x-r},{y-10} Q{x},{y-5.5} {x+r},{y-10}', None, '#FFFFFF', 1.7), (f'M{x-r},{y+10} Q{x},{y+5.5} {x+r},{y+10}', None, '#FFFFFF', 1.7), ('end',)]
    return [('scale', .92)] + p + [('end',)]
def mono_q(): return [(rr(26, 26, 52, 52, 16) + ' ' + rr(34, 34, 36, 36, 8, True), '#FFFFFF', None, 0), ('M49.6,49.6 L59.4,53.6 L77.4,71.6 L71.6,77.4 L53.6,59.4 Z', '#FFFFFF', None, 0)]
def mono_w():
    x, y, r = 67.5, 65.5, 16
    return [('scale', .92), ('M30,28 H71 A6,6 0 0 1 77,34 V47.2 A20.5,20.5 0 0 0 73,45.8 V38.5 H28 V70 H47.5 A20.5,20.5 0 0 0 48.6,74 H30 A6,6 0 0 1 24,68 V34 A6,6 0 0 1 30,28 Z', '#FFFFFF', None, 0),
            (circle(x, y, r - 1), None, '#FFFFFF', 2), (ell(x, y, 6.5, r - 1), None, '#FFFFFF', 1.7), (f'M{x-r+1},{y} H{x+r-1}', None, '#FFFFFF', 1.7), ('end',)]

def svg(paths, back, crop=18, shape=None):
    o, defs, n = [], [], 0
    def col(f):
        nonlocal n
        if not isinstance(f, tuple): return f or 'none'
        n += 1; _, a, b, c, d, u, v = f; defs.append(f'<linearGradient id="g{n}" gradientUnits="userSpaceOnUse" x1="{a}" y1="{b}" x2="{c}" y2="{d}"><stop offset="0" stop-color="{u}"/><stop offset="1" stop-color="{v}"/></linearGradient>'); return f'url(#g{n})'
    for q in paths:
        if q[0] == 'scale': o.append(f'<g transform="translate(54 54) scale({q[1]}) translate(-54 -54)">')
        elif q[0] == 'clip': n += 1; defs.append(f'<clipPath id="c{n}"><path d="{q[1]}"/></clipPath>'); o.append(f'<g clip-path="url(#c{n})">')
        elif q[0] == 'end': o.append('</g>')
        else: o.append(f'<path d="{q[0]}" fill="{col(q[1])}"' + (f' stroke="{q[2]}" stroke-width="{q[3]}" stroke-linecap="round" stroke-linejoin="round"' if q[2] else '') + '/>')
    w = 108 - 2 * crop; b = f'<path d="{shape or f"M0,0 H108 V108 H0 Z"}" fill="{col(back)}"/>' if back else ''
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="512" height="512" viewBox="{crop} {crop} {w} {w}"><defs>{"".join(defs)}</defs>{b}{"".join(o)}</svg>'
def drawable(paths, note):
    o = []; ind = '    '
    for q in paths:
        if q[0] == 'scale': o.append(f'{ind}<group android:pivotX="54" android:pivotY="54" android:scaleX="{q[1]}" android:scaleY="{q[1]}">')
        elif q[0] == 'clip': o.append(f'{ind}<group>\n{ind}    <clip-path android:pathData="{q[1]}" />')
        elif q[0] == 'end': o.append(f'{ind}</group>')
        else:
            f = q[1]; s = f' android:strokeColor="{q[2]}" android:strokeWidth="{q[3]}" android:strokeLineCap="round" android:strokeLineJoin="round"' if q[2] else ''
            if isinstance(f, tuple): o.append(f'{ind}<path{s} android:pathData="{q[0]}">\n{ind}    <aapt:attr name="android:fillColor">\n{ind}        <gradient android:type="linear" android:startX="{f[1]}" android:startY="{f[2]}" android:endX="{f[3]}" android:endY="{f[4]}" android:startColor="{f[5]}" android:endColor="{f[6]}" />\n{ind}    </aapt:attr>\n{ind}</path>')
            else: o.append(f'{ind}<path' + (f' android:fillColor="{f}"' if f else '') + s + f' android:pathData="{q[0]}" />')
    return f'<?xml version="1.0" encoding="utf-8"?>\n<!-- {note} -->\n<vector xmlns:android="http://schemas.android.com/apk/res/android" xmlns:aapt="http://schemas.android.com/aapt" android:width="108dp" android:height="108dp" android:viewportWidth="108" android:viewportHeight="108">\n' + '\n'.join(o) + '\n</vector>\n'
W, DARK, SKY = '#FFFFFF', '#17382B', '#DDF1FB'
SET = {'qtabgis': (qtab(W, False), W, mono_q(), 'Our own icon: a tablet shaped like a Q, with a map and a pen. Not the logo of QGIS.ORG.'),
       'qtabgis-lts': (qtab(DARK, True), DARK, mono_q(), 'Our own icon: a tablet shaped like a Q, with a map and a pen. Not the logo of QGIS.ORG.'),
       'mapwindow': (window(SKY), SKY, mono_w(), 'Our own icon: a window with a globe in it. Not the logo of the MapWindow project.')}
for name, (fg, bg, mono, note) in SET.items():
    if sys.argv[2:] and name not in sys.argv[2:]: continue
    open(f'{OUT}/{name}.svg', 'w').write(svg(fg, bg)); open(f'{OUT}/{name}-round.svg', 'w').write(svg(fg, bg, 18, circle(54, 54, 36)))
    open(f'{OUT}/{name}-app.svg', 'w').write(svg(fg, bg, 18, rr(18, 18, 72, 72, 16)))
    d = f'{OUT}/{name}'; os.makedirs(d, exist_ok=True)
    open(d + '/ic_foreground.xml', 'w').write(drawable(fg, note)); open(d + '/ic_monochrome.xml', 'w').write(drawable(mono, note)); open(d + '/ic_background.xml', 'w').write(drawable([('M0,0 H108 V108 H0 Z', bg, None, 0)], note))

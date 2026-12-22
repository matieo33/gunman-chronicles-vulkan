"""Stage D, round 2: blends, hybrids and colour lock from the round 1 pictures. Uses no model and no GPU.

    <venv python> -I tools/texture_remaster/round2.py <output folder> recipes
    <venv python> -I tools/texture_remaster/round2.py <output folder> sheets <name> <variant,variant,...>
"""
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enhance as e  # noqa: E402
from round1 import tests  # noqa: E402

BASE = 'texel4+lz'
# name: (base, detail model, strength, colour lock sigma in source pixels or None)
RECIPES = {'base_lock': (BASE, None, 0, 1.5), 'base2_lock': ('texel4x2', None, 0, 1.5)}
for _d in ('manga', 'riven', 'rgt', 'dat2'):
    RECIPES[_d + '_lock'] = (_d, None, 0, 1.5)
    RECIPES['hyb_%s_50' % _d] = (BASE, _d, .5, 1.5)
RECIPES['blend_dat2_50'] = (BASE, 'dat2', -.5, None)        # plain average, for comparison


def combine(a, b, s, k=4):
    """Low band from a. High band moves from a towards b, less where the picture is flat."""
    if s < 0:
        return a * (1 + s) - b * s
    fa, fb = (np.stack([e.fine(np.repeat(x[..., c:c + 1], 3, 2), k) for c in range(3)], -1) for x in (a, b))
    act = e.blur(np.abs(e.luma(a) - e.blur(e.luma(a), 4)), 6)
    return (a + s * np.clip(act / .03, 0, 1)[..., None] * (fb - fa)).clip(0, 1)


def read(out, v, base):
    for d in ('round1', 'round2'):
        f = '%s/working/%s/%s/%s.png' % (out, d, v, base)
        if os.path.exists(f):
            return np.asarray(Image.open(f).convert('RGB'), np.float32) / 255
    raise FileNotFoundError(v + ' ' + base)


def one(a):
    out, r = a
    base = os.path.splitext(os.path.basename(r['file']))[0]
    src, _ = e.load(os.path.join(out, r['file']), r['transparency'])
    rows = []
    for name, (b, d, s, sigma) in RECIPES.items():
        try:
            y = read(out, b, base)
            if d:
                y = combine(y, read(out, d, base), s)
        except FileNotFoundError:
            continue
        if sigma is not None:
            y = e.lock(y, src, sigma, r['repeats'])
        e.save(y, '%s/working/round2/%s/%s.png' % (out, name, base))
        rows.append(dict(id=r['id'], name=r['name'], profile=r['profile'], variant=name, **e.measure(y, src, r['repeats'])))
    return rows


def sheets(out, name, variants, cell=384):
    """Same crop of every variant at 100%, three textures per sheet."""
    T = list(tests(out))
    for i in range(0, len(T), 3):
        im = Image.new('RGB', ((cell + 4) * (len(variants) + 1), (cell + 18) * 3), (40, 40, 44))
        dr = ImageDraw.Draw(im)
        for j, r in enumerate(T[i:i + 3]):
            base = os.path.splitext(os.path.basename(r['file']))[0]
            src, _ = e.load(os.path.join(out, r['file']), r['transparency'])
            for n, v in enumerate(['original'] + variants):
                a = np.repeat(np.repeat(src, 4, 0), 4, 1) if v == 'original' else read(out, v, base)
                y0, x0 = max(0, (a.shape[0] - cell) // 2), max(0, (a.shape[1] - cell) // 2)
                c = Image.fromarray((a[y0:y0 + cell, x0:x0 + cell] * 255 + .5).astype(np.uint8))
                im.paste(c, (n * (cell + 4), j * (cell + 18)))
                dr.text((n * (cell + 4) + 2, j * (cell + 18) + cell + 2), '%s  %s' % (r['name'], v), fill=(255, 224, 128))
        f = '%s/working/sheets/%s_%d.png' % (out, name, i // 3 + 1)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        im.save(f)


def main():
    out = sys.argv[1]
    if sys.argv[2] == 'sheets':
        return sheets(out, sys.argv[3], sys.argv[4].split(','))
    with ProcessPoolExecutor(3) as p:
        rows = [x for r in p.map(one, [(out, r) for r in tests(out)]) for x in r]
    with open(out + '/working/round2/stats.csv', 'w', newline='') as fh:
        c = csv.DictWriter(fh, rows[0].keys())
        c.writeheader()
        c.writerows(rows)
    for v in RECIPES:
        q = [r for r in rows if r['variant'] == v]
        if q:
            print('%-14s' % v, ' '.join('%s %.2f' % (k, np.mean([abs(r[k]) for r in q])) for k in ('rms', 'shift', 'saturation', 'fine', 'rhythm')),
                  'worst seam %.1f' % max(r['seam'] for r in q))


if __name__ == '__main__':
    main()

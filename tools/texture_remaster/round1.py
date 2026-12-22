"""Stage D, round 1: every suitable model on the 24 test textures, 4x, no correction. Also the known-answer test.

    <venv python> -I tools/texture_remaster/round1.py <output folder> [model ...]

Results are kept in <out>/working/round1 and reused, so it can be stopped and started again.
"""
import csv
import os
import sys
import time

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enhance as e  # noqa: E402

VARIANTS = {'lanczos': None, 'texel4+lz': ['Texel-4'], 'texel4x2': ['Texel-4'] * 2, 'texel42x2': ['Texel-4.2'] * 2,
            'manga': ['Manga109Attempt'], 'fsd': ['FSDedither'], 'riven': ['FSDedither_Riven'],
            'rgt_f': ['GTAV_RGT-S_dither'], 'dat2_f': ['TextureDAT2'],      # after faded joins were added
            'rgt': ['GTAV_RGT-S_dither'], 'dat2': ['TextureDAT2']}


def tests(out):
    use = {r['name'].lower(): r['repeats'] for r in csv.DictReader(open(out + '/reports/world_textures.csv', encoding='utf-8'))}
    for r in csv.DictReader(open(out + '/testset/testset.csv', encoding='utf-8')):
        r['repeats'] = use.get(r['name'].lower(), 'none') if r['profile'] != 'decal' else 'none'
        yield r


def upscale(models, variant, src):
    """src is already padded. Returns it four times larger."""
    h, w = src.shape[:2]
    a = src
    for m in VARIANTS[variant] or []:
        a = e.run(models, m, a)
    return e.resize(a, w * 4, h * 4).clip(0, 1)


def known_answer(out, models, variant):
    """Shrink real 256 px textures to 64, limit them to 256 colours, enlarge, compare with the truth."""
    rows = [r for r in csv.DictReader(open(out + '/reports/world_textures.csv', encoding='utf-8'))
            if r['width'] == r['height'] == '256' and r['transparency'] == 'opaque' and r['category'] in
            ('rock', 'metal', 'masonry', 'wood', 'foliage')][:14]
    res = []
    for r in rows:
        t, _ = e.load(os.path.join(out, r['file']), 'opaque')
        s = Image.fromarray((e.resize(t, 64, 64, Image.BOX) * 255 + .5).astype(np.uint8)).quantize(256).convert('RGB')
        y = e.crop(upscale(models, variant, e.pad(np.asarray(s, np.float32) / 255, r['repeats'])), 4)
        a, b = e.fine(y, 4), e.fine(t, 4)
        res.append((-10 * np.log10(((y - t) ** 2).mean()), np.corrcoef(a.ravel(), b.ravel())[0, 1], a.std() / b.std()))
    return np.mean(res, 0)


def main():
    out = sys.argv[1]
    models = out + '/models'
    if sys.argv[2:3] == ['help']:               # second process for one slow model: works from the other end
        for r in list(tests(out))[::-1 if sys.argv[4:] else 1]:
            f = '%s/working/round1/%s/%s.png' % (out, sys.argv[3], os.path.splitext(os.path.basename(r['file']))[0])
            if not os.path.exists(f):
                src, _ = e.load(os.path.join(out, r['file']), r['transparency'])
                e.save(e.join(upscale(models, sys.argv[3], e.pad(src, r['repeats'])), 4, r['repeats']), f)
        return
    for v in sys.argv[2:] or VARIANTS:
        if any(not os.path.exists('%s/%s.onnx' % (models, m)) for m in VARIANTS[v] or []):
            print(v, 'model missing, skipped')
            continue
        t0 = time.time()
        stat = []
        for r in tests(out):
            base = os.path.splitext(os.path.basename(r['file']))[0]
            f = '%s/working/round1/%s/%s.png' % (out, v, base)
            src, alpha = e.load(os.path.join(out, r['file']), r['transparency'])
            if os.path.exists(f):
                y = np.asarray(Image.open(f).convert('RGB'), np.float32) / 255
            else:
                y = e.join(upscale(models, v, e.pad(src, r['repeats'])), 4, r['repeats'])
                e.save(y, f)
            stat.append(dict(id=r['id'], name=r['name'], profile=r['profile'], variant=v, **e.measure(y, src, r['repeats'])))
        psnr, corr, energy = known_answer(out, models, v)
        with open('%s/working/round1/%s/stats.csv' % (out, v), 'w', newline='') as fh:
            c = csv.DictWriter(fh, stat[0].keys())
            c.writeheader()
            c.writerows(stat)
        q = {k: np.mean([s[k] for s in stat]) for k in ('rms', 'shift', 'fine', 'rhythm')}
        print('%-10s rms %5.1f shift %4.1f |sat| %4.1f fine %4.1f rhythm %.2f worst seam %.1f || known answer: PSNR %.2f, true detail %.2f, detail amount %.2f | %.0fs'
              % (v, q['rms'], q['shift'], np.mean([abs(s['saturation']) for s in stat]), q['fine'], q['rhythm'],
                 max(s['seam'] for s in stat), psnr, corr, energy, time.time() - t0), flush=True)
        if e.guard:
            print('           ' + e.guard.report(), flush=True)


if __name__ == '__main__':
    main()

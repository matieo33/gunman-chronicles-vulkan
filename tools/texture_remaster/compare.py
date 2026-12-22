"""Comparison pictures for people: one per test texture with every version labelled, one overview, and in-game pairs.

    <venv python> -I tools/texture_remaster/compare.py <output folder> textures
    <venv python> -I tools/texture_remaster/compare.py <output folder> game <folder with before_NN.png and after_NN.png>
"""
import glob
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enhance as e  # noqa: E402
from round1 import tests  # noqa: E402

SHOW = [('original', 'ORIGINAL (2000)'), ('lanczos', 'Plain enlargement, no AI'), ('pack2019', '2019 fan pack'),
        ('texel4+lz', 'Texel-4'), ('texel42x2', 'Texel-4.2'), ('manga', 'Manga109'), ('fsd', 'FSDedither'),
        ('riven', 'FSDedither Riven'), ('rgt_f', 'GTAV RGT-S'), ('dat2_f', 'TextureDAT2'),
        ('mix', 'RGT-S + DAT2 mixed'), ('final', 'PROPOSED FINAL')]
CELL, GAP, TOP, BG = 512, 10, 34, (28, 28, 32)


def font(size):
    try:
        return ImageFont.truetype('C:/Windows/Fonts/segoeuib.ttf', size)
    except OSError:
        return ImageFont.load_default()


def picture(out, v, base, r, src):
    h, w = src.shape[0] * 4, src.shape[1] * 4
    if v == 'original':
        return Image.fromarray((src * 255 + .5).astype(np.uint8)).resize((w, h), Image.NEAREST)
    files = ['%s/working/%s/%s/%s.png' % (out, d, v, base) for d in ('round1', 'round2')]
    if v == 'pack2019':
        files = [f for f in glob.glob(out + '/testset/pack2019/*.png')
                 if base.endswith('_' + os.path.splitext(os.path.basename(f))[0])]
    for f in files:
        if os.path.exists(f):
            return Image.open(f).convert('RGB').resize((w, h), Image.LANCZOS)
    return None


def crop(im):
    """The middle 512 px at 100%, or the whole small texture enlarged by a whole number."""
    w, h = im.size
    x, y = max(0, (w - CELL) // 2), max(0, (h - CELL) // 2)
    im = im.crop((x, y, min(w, x + CELL), min(h, y + CELL)))
    k = max(1, CELL // max(im.size))
    return im.resize((im.width * k, im.height * k), Image.NEAREST), k


def one(job):
    out, r = job
    base = os.path.splitext(os.path.basename(r['file']))[0]
    src, _ = e.load(os.path.join(out, r['file']), r['transparency'])
    cells = [(label, picture(out, v, base, r, src), v) for v, label in SHOW]
    cells = [(label, *crop(p), v) for label, p, v in cells if p is not None]
    ch = max(c[1].height for c in cells)
    cols = 4
    rows = -(-len(cells) // cols)
    im = Image.new('RGB', (cols * (CELL + GAP) + GAP, 60 + rows * (ch + TOP + GAP)), BG)
    dr = ImageDraw.Draw(im)
    dr.text((GAP, 10), '%s   %s   %sx%s to %dx%d   shown at %d%%' % (r['name'], r['profile'], r['width'], r['height'],
            src.shape[1] * 4, src.shape[0] * 4, 100 * cells[0][2]), fill=(255, 255, 255), font=font(26))
    for n, (label, p, _, v) in enumerate(cells):
        x, y = GAP + n % cols * (CELL + GAP), 60 + n // cols * (ch + TOP + GAP)
        dr.text((x, y), label, fill=(120, 230, 140) if v == 'final' else (255, 214, 110) if v == 'original' else (210, 210, 215), font=font(20))
        im.paste(p, (x, y + TOP))
    f = '%s/compare/textures/%s.png' % (out, base)
    os.makedirs(os.path.dirname(f), exist_ok=True)
    im.save(f)
    return r['name'], cells[0][1], cells[-1][1]


def textures(out):
    with ProcessPoolExecutor(4) as p:
        done = list(p.map(one, [(out, r) for r in tests(out)]))
    s, cols = 400, 3
    for part in range(0, len(done), 12):
        q = done[part:part + 12]
        im = Image.new('RGB', (cols * (2 * s + 30) + 10, 50 + -(-len(q) // cols) * (s + 40)), BG)
        dr = ImageDraw.Draw(im)
        dr.text((10, 8), 'Left: original.  Right: proposed final.', fill=(255, 255, 255), font=font(24))
        for n, (name, a, b) in enumerate(q):
            x, y = 10 + n % cols * (2 * s + 30), 50 + n // cols * (s + 40)
            dr.text((x, y), name, fill=(255, 214, 110), font=font(18))
            for i, p in enumerate((a, b)):
                z = min(p.width, s), min(p.height, s)
                x0, y0 = (p.width - z[0]) // 2, (p.height - z[1]) // 2
                im.paste(p.crop((x0, y0, x0 + z[0], y0 + z[1])), (x + i * (s + 4), y + 28))
        im.save('%s/compare/overview_%d.png' % (out, part // 12 + 1))


def game(out, shots):
    os.makedirs(out + '/compare/game', exist_ok=True)
    for i, c in enumerate(json.load(open(out + '/reports/cameras.json'))):
        a, b = (Image.open('%s/%s_%02d.png' % (shots, v, i)).convert('RGB') for v in ('before', 'after'))
        im = Image.new('RGB', (a.width * 2 + GAP, a.height + 44), BG)
        dr = ImageDraw.Draw(im)
        im.paste(a, (0, 44))
        im.paste(b, (a.width + GAP, 44))
        dr.text((8, 5), 'ORIGINAL   %s' % c['map'], fill=(255, 214, 110), font=font(26))
        dr.text((a.width + GAP + 8, 5), 'PROPOSED FINAL   (%s)' % ', '.join(c['ours']), fill=(120, 230, 140), font=font(26))
        im.save('%s/compare/game/%02d_%s.png' % (out, i, c['texture']))


if __name__ == '__main__':
    textures(sys.argv[1]) if sys.argv[2] == 'textures' else game(sys.argv[1], sys.argv[3])

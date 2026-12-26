"""Build the stand-alone converter folder: originals, job list, models, program. No downloads.

    <venv python> -I tools/texture_remaster/make_converter.py <output folder of unpack.py> <new folder> [retail rewolf folder]

The retail folder defaults to reference/original-game/rewolf.

Run again to update the program and the job list; finished textures and settings.txt are kept.
"""
import csv
import glob
import os
import re
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGES = ('numpy', 'numpy.libs', 'PIL', 'pillow.libs', 'onnxruntime', 'flatbuffers', 'google', 'packaging')
MODELS = ('GTAV_RGT-S_dither', 'TextureDAT2', 'Texel-4')
# recipe and share of plain enlargement; tested ones are explained in docs/research/TEXTURE_REMASTER.md
WORLD = {'rock': ('mix', .2), 'metal': ('mix', .15), 'masonry': ('mix', .2), 'wood': ('mix', .15), 'foliage': ('mix', .35),
         'fabric': ('mix', .2), 'emissive': ('mix', .1), 'liquid': ('agree', .4), 'screen': ('texel', 0), 'text': ('texel', 0),
         'ice': ('mix', .35), 'organic': ('mix', .2), 'review': ('mix', .35)}
OTHER = {'model': ('mix', .15), 'sky': ('agree', .4), 'sprite': ('mix', .35), 'decal': ('texel', 0)}
SAND = re.compile('sand|dirt', re.I)
LETTERS = re.compile('text|logo|font', re.I)


def is_hud(name, listed):
    """The game never replaces sprites that the HUD loads (engine/client/cl_sprite.c)."""
    n = os.path.splitext(os.path.basename(name))[0].lower()
    return n in listed or re.match(r'(320|640)', n) is not None


def tint(path):
    p = Image.open(path).getpalette('RGB') or []
    return p[765:768] if len(p) >= 768 else p[-3:]


def jobs(out, game):
    world = {r['name'].lower(): r for r in csv.DictReader(open(out + '/reports/world_textures.csv', encoding='utf-8'))}
    rows = list(csv.DictReader(open(out + '/reports/inventory.csv', encoding='utf-8')))
    listed = set()
    for f in glob.glob(game + '/sprites/*.txt'):
        listed |= {w.lower() for w in re.findall(r'[\w.-]+', open(f, encoding='latin-1').read())}
    mdl = {r['container'].lower() for r in rows if r['kind'] == 'model'}
    made, skipped = {}, {}
    for r in rows:
        kind, name, mode, box = r['kind'], r['name'], r['transparency'], r['container']
        area, colour, repeats = 0.0, '', 'none'
        low = box.lower()
        if kind == 'wad':
            w = world.get(name.lower())
            if 'decal' in low:
                what, target = 'decals', 'materials/decals/%s.tga' % name
                recipe = OTHER['decal']
                colour = tint(out + '/' + r['file'])
                mode = 'masked' if colour == [0, 0, 255] else 'tint'
            elif not w or w['category'] == 'tool':
                skipped['wad: tool, menu and font pictures'] = skipped.get('wad: tool, menu and font pictures', 0) + 1
                continue
            else:
                what, target, area, repeats = 'world', 'materials/common/%s.tga' % name, float(w['area_percent']), w['repeats']
                recipe = WORLD[w['category']]
                if recipe[0] == 'mix' and SAND.search(name):
                    recipe = ('rgt', .35)
                elif recipe[0] == 'mix' and float(r['neighbour_step']) < 2:
                    recipe = ('lanczos', 0)                 # deliberately plain
        elif kind == 'model':
            base = low[:-4]
            if base.endswith('t') and base[:-1] + '.mdl' in mdl:
                box = box[:-5] + '.mdl'                     # pictures kept in a companion file belong to the main model
            what, recipe = 'models', OTHER['model']
            target = 'materials/%s/%s.tga' % (box[:-4], os.path.splitext(name)[0])
        elif kind == 'sky' and low.endswith('.tga'):
            what, recipe, target = 'skies', OTHER['sky'], box[:-4] + '.tga'
        elif kind == 'sprite' and not is_hud(box, listed):
            what, recipe = 'sprites', ('texel', 0) if LETTERS.search(box) else OTHER['sprite']
            frame, _, part = name[1:].partition('_')
            n = int(part or frame)
            target = 'materials/%s/%s%d%d.tga' % (box[:-4], 'group' if part else 'frame', n // 10, n % 10)
            if mode == 'indexalpha':
                mode, colour = 'tint', tint(out + '/' + r['file'])
        else:
            why = {'sky': '8-bit copies of skies', 'sprite': 'HUD sprites', 'ui': 'menu pictures'}.get(kind, kind)
            skipped[why] = skipped.get(why, 0) + 1
            continue
        mode = 'opaque' if mode in ('chrome', 'additive', 'alpha') else mode
        brighten = int(mode == 'opaque' and what != 'skies')
        key = (r['hash'], recipe, repeats, mode, brighten, tuple(colour))
        j = made.setdefault(key, dict(kind=what, source=r['file'][len('source/'):], width=r['width'], height=r['height'], mode=mode,
                                      repeats=repeats, recipe=recipe[0], soft=recipe[1], brighten=brighten,
                                      tint=' '.join(map(str, colour)), area=0.0, targets=[]))
        j['area'] = max(j['area'], area)
        if target.lower() not in (t.lower() for t in j['targets']):
            j['targets'].append(target)
    order = ('world', 'models', 'skies', 'sprites', 'decals')
    result = sorted(made.values(), key=lambda j: (order.index(j['kind']), -j['area'], j['source'].lower()))
    seen, final = set(), []
    for j in result:                                        # two pictures can never write the same file: the first wins
        j['targets'] = [t for t in j['targets'] if t.lower() not in seen]
        seen |= {t.lower() for t in j['targets']}
        if j['targets']:
            j['preview'] = j['kind'] + '/' + re.sub(r'^materials/(common/)?|\.tga$', '', j['targets'][0]).replace('/', '_')
            j['targets'] = '|'.join(j['targets'])
            final.append(j)
    return final, skipped


def main():
    out, new = (os.path.abspath(a) for a in sys.argv[1:3])
    os.makedirs(new + '/program', exist_ok=True)
    retail = sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, '..', '..', 'reference', 'original-game', 'rewolf')
    rows, skipped = jobs(out, os.path.abspath(retail))
    for r in rows:
        f = os.path.join(new, 'originals', r['source'])
        if not os.path.exists(f):
            os.makedirs(os.path.dirname(f), exist_ok=True)
            shutil.copy2(os.path.join(out, 'source', r['source']), f)
    with open(new + '/program/jobs.csv', 'w', newline='', encoding='utf-8') as fh:
        c = csv.DictWriter(fh, rows[0].keys())
        c.writeheader()
        c.writerows(rows)
    for f in ('converter/converter.py', 'converter/heat.py', 'converter/pacer.py', 'converter/cut_models.py',
              'converter/cpu_temperature.ps1', 'enhance.py', 'gpu_guard.py'):
        shutil.copy2(os.path.join(HERE, f), new + '/program')
    for f in ('README.txt', 'START.bat', 'settings.txt'):
        if f != 'settings.txt' or not os.path.exists(new + '/' + f):
            with open(os.path.join(HERE, 'converter', f), encoding='utf-8') as a, open(new + '/' + f, 'w', encoding='utf-8', newline='\r\n') as b:
                b.write(a.read())
    os.makedirs(new + '/models', exist_ok=True)
    for m in MODELS:
        if not os.path.exists('%s/models/%s.onnx' % (new, m)):
            shutil.copy2('%s/models/%s.onnx' % (out, m), new + '/models')
    site = out + '/venv/Lib/site-packages/'
    for p in PACKAGES:
        if os.path.exists(site + p) and not os.path.exists(new + '/program/packages/' + p):
            shutil.copytree(site + p, new + '/program/packages/' + p, ignore=shutil.ignore_patterns('__pycache__', 'tests'))
    for k in dict.fromkeys(r['kind'] for r in rows):
        q = [r for r in rows if r['kind'] == k]
        print('%-8s %4d pictures, %4d files' % (k, len(q), sum(r['targets'].count('|') + 1 for r in q)))
    print('left out:', skipped)


if __name__ == '__main__':
    main()

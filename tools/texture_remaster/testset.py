"""Copy the approved Stage C test textures out of the unpacked set and make a contact sheet.

    python -I tools/texture_remaster/testset.py <output folder>
"""
import csv
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unpack import sheet  # noqa: E402

# container, texture, profile, why it is in the set
TESTS = [
    ('rewolf.wad', 'z_clif1', 'rock', 'largest visible area in the game'),
    ('rewolf.wad', 'cliff7', 'rock', 'dark, low contrast; models tend to invent crystals'),
    ('rewolf.wad', 'grayston', 'rock', '64 px source, smooth forms'),
    ('gmdemo.wad', 'sanddirt', 'rock', 'fine grain that must not become scratches'),
    ('gmdemo.wad', 'rustrand', 'metal', 'most used metal; plate seams and rust'),
    ('gmdemo.wad', 'rebsmoth', 'simple', 'deliberately plain; any added detail is a failure'),
    ('gmdemo.wad', 'rebgenrc', 'metal', 'painted, riveted, streaked'),
    ('rewolf.wad', 'rusthull', 'machinery', 'dense small mechanics'),
    ('gmdemo.wad', 'mayajumb', 'masonry', 'most used masonry; hard block edges'),
    ('gmdemo.wad', 'rebcmnt7', 'masonry', 'cracked concrete, not a power of two (128x160)'),
    ('gmdemo.wad', 'mayacarv', 'carving', 'carved shapes a model may reinterpret'),
    ('rewolf.wad', 'barnwood', 'wood', 'grain direction and nail heads'),
    ('gmdemo.wad', 'jnglroot', 'foliage', 'high-frequency organic noise'),
    ('rewolf.wad', '{climber', 'foliage', 'cut-out alpha and colour bleed'),
    ('rewolf.wad', 'rebunk1', 'fabric', 'folds; must stay soft'),
    ('rewolf.wad', '!w_blue2', 'liquid', 'repeats both ways, warped by the engine'),
    ('rewolf.wad', 'lightred', 'dither', 'regular dither pattern: artwork or damage?'),
    ('rewolf.wad', 'generic71', 'text', 'worn painted lettering'),
    ('rewolf.wad', 'rebsin08', 'text', 'smallest lettering on a sign, plus an arrow'),
    ('rewolf.wad', '+0scrblu', 'screen', '32 px animated screen; frames must match'),
    ('decals.wad', '{exitemr', 'decal', 'index is opacity; lettering'),
    ('model', 'v_shotgun/shotgun', 'weapon', 'always close to the camera'),
    ('model', 'demomanhead', 'skin', 'face; hallucination risk'),
    ('sky', 'm_fnk_ft', 'sky', 'painted scene, edges join other faces'),
]


def main():
    out = sys.argv[1]
    rows = list(csv.DictReader(open(os.path.join(out, 'reports', 'inventory.csv'), encoding='utf-8')))
    dst = os.path.join(out, 'testset', '00_original')
    os.makedirs(dst, exist_ok=True)
    listed, cells, bad = [], [], 0
    for i, (cont, name, profile, why) in enumerate(TESTS, 1):
        def hit(r):
            n = r['name'].lower().rsplit('.', 1)[0]
            if cont == 'model':
                mdl = r['container'].lower().rsplit('/', 1)[-1][:-4]
                return r['kind'] == 'model' and name in (n, mdl + '/' + n)
            if cont == 'sky':
                return r['kind'] == 'sky' and n == name and r['container'].lower().endswith('.tga')
            return r['container'].lower() == cont and n == name
        found = sorted(filter(hit, rows), key=lambda r: -int(r['width']) * int(r['height']))
        if not found:
            print('NOT FOUND', cont, name)
            bad += 1
            continue
        r = found[0]
        f = os.path.join(dst, '%02d_%s_%s.png' % (i, profile, name.strip('{!+').replace('/', '_')))
        shutil.copyfile(os.path.join(out, r['file']), f)
        listed.append([i, r['container'], r['name'], r['width'], r['height'], r['colours'], r['transparency'], profile, why,
                       os.path.relpath(f, out).replace('\\', '/')])
        cells.append((f, '%02d %s' % (i, name)))
        print(*listed[-1][:8])
    with open(os.path.join(out, 'testset', 'testset.csv'), 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f)
        c.writerow('id container name width height colours transparency profile why file'.split())
        c.writerows(listed)
    sheet((os.path.join(out, 'testset', 'testset_originals.png'), cells, 256, 6))
    sys.exit(bad)


if __name__ == '__main__':
    main()

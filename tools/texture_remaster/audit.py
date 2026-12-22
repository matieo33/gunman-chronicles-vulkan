"""Classify the world textures and measure how the maps use them.

Standard library only. Run unpack.py first.

    python -I tools/texture_remaster/audit.py <retail rewolf folder> <output folder> [upscaled pack folder]

Writes <out>/reports/world_textures.csv: category (first pass, from the name), animation and recolour
groups, map usage, which axes repeat, dithering score and the proposed output size.
"""
import csv
import os
import re
import struct
import sys
from collections import Counter, defaultdict
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unpack import load_png, safe  # noqa: E402

TOOL = r'skip|clip|origin|hint|trigger|sky|black|solid\w+|grad_\w+|\{no_see|neutral'
TEXT = (r'generic71|rebsin\d+|rebfuses|speaker|trapper6|woodangr|woodkeep|hero|cityfir\w|citybri\w|rust_plassign\d|'
        r'quarzone|lowgrav|cageacce|\+.anti|\+.batry|\+.powo\w+|\+.queen|\+.rebdk|\+.reblst|\+.secure|aiscreen|aerialdrone|'
        r'bigsren1|screen_beak|screenhuman|rewolf|lightsgn|error|wingleft|tankpstr|wepnlokr|\+arebco1|\+araptr|tank7|mouse[78]|orca2')
RULES = [
    ('tool', TOOL), ('text', TEXT),
    ('liquid', r'!.*|\+.(water|lava).*|scroll_(b|k|l|s)|coollava|coolav2'),
    ('screen', r'\+.*(scr|raptr|core|static|statiz|grnstc|train|copter|shield|globe$|energy|ff$|bandit|generl|goggle|orca).*|'
               r'screen.*|radar.*|space.*|reb_tv|rebxra.*|monitor|lenz'),
    ('emissive', r'glasdark|.*lite.*|.*light.*|litgr.*|litrm.*|listr.*|kata\d|orbiter\d|beacon|.*neon|cloud\d|plasma|glas_.*|glassred|'
                 r'rebdark[24]|redcross|manta10|mouse10|\+.plasma'),
    ('foliage', r'.*(pine|vine|tree|grass|jungle|jngl|weed|fallen|root|web|climb|swiss|sandgras|moss|bark|trunk|trnk|trn\d|treedge|lowrain|highrain).*'),
    ('wood', r'.*(wood|barn|barl|plank|hutch|piano|shutter|siding|shingle|slat|crate|log_|growring|ladder|ladr|house\d|bridgew|'
             r'mine|wagon|cargcrat|eves|westr|westn|shng|jaildor|windml|dirtytrm|fancytrm|tripcros|horsedor|sidburn|sidebrn|step\d|step_|\{wo|clock|grndcl).*'),
    ('organic', r'guts1|general'),
    ('fabric', r'.*(tent|rug|couch|bunk|coat|rope|blanana|chain).*'),
    ('ice', r'.*(ice|icicle|glacier|snow|sno$|rebcold).*'),
    ('masonry', r'.*(brick|brik|stone|ston$|ston|murm|castle|white_|whiteflr|maya|mayan|tomb|petro|pots_|wall$|cement|cmn|'
                r'asphalt|concr|plaster|pillar|pilr|tile|ceil|zig_zag|spirt|indian|jag|fossil|fosil|mummy|skull|skel|face|'
                r'roof|basement|filth|border|imbed|layer|plaincei|petrchip|horse2|rose|wallcap|nails|lacedbrk|damaged|dissipat|goldfl|goldbird|swiss).*'),
    ('rock', r'.*(rock|rok|clif|cave|crater|cratr|dune|desert|sand|mud|gravel|canyon|bryce|zion|impact|footpr|crack|z_|'
             r'granite|lead|ferrin|slope|rubl|volcano|mgm|alien|floor6|bone|rootyrok|shells|xenome|randbone|crabs).*'),
    ('metal', r'(\{|\+.)?(rust|reb|red|metal|metl|tank|train|door|drop|mars|rivet|pipe|tech|blu|city|bridge|cargo|cage|claw|'
              r'crane|crush|gear|grid|hal|hatch|heavy|hex|lydro|mouse|orca|plat|randm|scum|sheet|ship|vent|west|wind|gal|'
              r'garage|hull|brwn|gray|cor|dark|diamond|porthole|small?hol|boiler|kettle|ket|conveyr|escal|enrg|transpor|'
              r'breather|blak|circlebm|zapatron|tread|rstheal|grastrut|grdacid|plasbrn|rstrail|metstrip|globegr|ramp|rdesctrm|plasbust|dot-dash|safe|rockets|mechagun|dynamit|trim|scroll|speaker|button|btn|vials|bust|health|anti|gutter|'
              r'motr|mrbl|orig|oil|weather|weathr|wiring|wing|valv|therm|energy|guard|jail|rail|widegr|gouged|scratch|'
              r'simplwal|solidmet|stinkdrn|sidn|slider|smal|spir|spong|squig|swiss|gold|fuse|ladder|pill|brown|bl).*'),
]
RULES = [(c, re.compile('(?:%s)$' % r)) for c, r in RULES]


def classify(name):
    n = name.lower()
    for cat, rx in RULES:
        if rx.match(n):
            return cat
    return 'review'


def read_map(path):
    """Per texture: faces, area in square units, area on faces that cross a repeat, unit per texel."""
    d = open(path, 'rb').read()
    lump = [struct.unpack_from('<ii', d, 4 + 8 * i) for i in range(15)]

    def items(i, fmt):
        return list(struct.iter_unpack(fmt, d[lump[i][0]:lump[i][0] + lump[i][1]]))
    t0 = lump[2][0]
    n, = struct.unpack_from('<i', d, t0)
    names = []
    for o in struct.unpack_from('<%di' % n, d, t0 + 4):
        nm, w, h = struct.unpack_from('<16sII', d, t0 + o) if o >= 0 else (b'', 16, 16)
        names.append((nm.split(b'\0')[0].decode('latin-1').lower(), w, h))
    verts, edges = items(3, '<3f'), items(12, '<HH')
    surf = [e[0] for e in items(13, '<i')]
    info = items(6, '<8fii')
    out = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
    for _, _, first, cnt, ti, _, _ in items(7, '<HHiHH4si'):
        v = info[ti]
        name, w, h = names[v[8]]
        pts = [verts[edges[e][0]] if e >= 0 else verts[edges[-e][1]] for e in surf[first:first + cnt]]
        ax = ay = az = 0.0
        x0, y0, z0 = pts[0]
        for (x1, y1, z1), (x2, y2, z2) in zip(pts[1:], pts[2:]):
            a, b, c, p, q, r = x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0
            ax += b * r - c * q
            ay += c * p - a * r
            az += a * q - b * p
        area = (ax * ax + ay * ay + az * az) ** .5 / 2
        o = out[name]
        o[0] += 1
        o[1] += area
        for k, size in ((0, w), (4, h)):
            c = [(x * v[k] + y * v[k + 1] + z * v[k + 2] + v[k + 3]) / size for x, y, z in pts]
            lo, hi = min(c) + .02, max(c) - .02
            if hi > lo and int(lo // 1) != int(hi // 1):
                o[2 + k // 4] += area
        o[4] += area / max(1e-6, (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** .5)
    return os.path.basename(path)[:-4].lower(), {k: tuple(v) for k, v in out.items()}


def look(a):
    """Checker score (0 smooth, about 0.7 noise, near 1 dither pattern) and a 16x16 normalised thumbnail."""
    w, h, _, rows, pal, tr = load_png(a)
    lum = bytes((pal[i] * 299 + pal[i + 1] * 587 + pal[i + 2] * 114) // 1000 for i in range(0, len(pal), 3)).ljust(256, b'\0')
    g = [r.translate(lum) for r in rows]
    num = den = 0
    for y in range(0, h - 1, max(1, h // 64)):
        p, q = g[y], g[y + 1]
        for x in range(w - 1):
            a1, b, c, e = p[x], p[x + 1], q[x], q[x + 1]
            num += abs(a1 + e - b - c)
            den += abs(a1 - b) + abs(a1 - c)
    t = []
    for j in range(16):
        for i in range(16):
            ys = range(j * h // 16, max(j * h // 16 + 1, (j + 1) * h // 16))
            xs = range(i * w // 16, max(i * w // 16 + 1, (i + 1) * w // 16))
            t.append(sum(g[y][x] for y in ys for x in xs) / (len(ys) * len(xs)))
    m = sum(t) / 256
    s = sum((v - m) ** 2 for v in t) ** .5
    return round(num / den, 2) if den else 0.0, [(v - m) / s for v in t] if s > 24 else None


def pack_sizes(folder):
    out = {}
    for f in os.listdir(folder) if folder else []:
        if f.lower().endswith('.wad'):
            with open(os.path.join(folder, f), 'rb') as fh:
                _, n, o = struct.unpack('<4sii', fh.read(12))
                fh.seek(o)
                d = fh.read(32 * n)
                for i in range(n):
                    fh.seek(struct.unpack_from('<i', d, 32 * i)[0])
                    nm, w, h = struct.unpack('<16sII', fh.read(24))
                    key = d[32 * i + 16:32 * i + 32].split(b'\0')[0].decode('latin-1').lower()
                    out[key] = max(out.get(key, (0, 0)), (w, h))
    return out


def main():
    root, out = sys.argv[1], sys.argv[2]
    pack = pack_sizes(sys.argv[3] if len(sys.argv) > 3 else None)
    rows = [r for r in csv.DictReader(open(os.path.join(out, 'reports', 'inventory.csv'), encoding='utf-8'))
            if r['kind'] == 'wad' and r['container'].lower() in ('rewolf.wad', 'update.wad', 'gmdemo.wad')]
    tex = {}
    for r in rows:
        tex.setdefault(r['name'].lower(), r)
    names = sorted(tex)
    maps = [os.path.join(root, 'maps', f) for f in os.listdir(os.path.join(root, 'maps')) if f.lower().endswith('.bsp')]
    maps.sort(key=lambda p: -os.path.getsize(p))
    with Pool() as pool:
        a = pool.map_async(read_map, maps, chunksize=1)
        looks = dict(zip(names, pool.map(look, [os.path.join(out, tex[n]['file']) for n in names], chunksize=16)))
        a = a.get()
    use = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0, 0])
    missing = Counter()
    for _, m in a:
        for n, v in m.items():
            for i in range(5):
                use[n][i] += v[i]
            use[n][5] += 1
            if n not in tex:
                missing[n] += 1
    # Animated frames share the area of the frame the map names
    anim = defaultdict(list)
    for n in names:
        if n[0] == '+':
            anim[n[2:]].append(n)
    for g in anim.values():
        best = max((use[n] for n in g), key=lambda v: v[1])
        for n in g:
            if use[n][1] == 0:
                use[n] = list(best)
    # Recolours: same size, same normalised picture
    boss = {n: n for n in names}

    def find(n):
        while boss[n] != n:
            n = boss[n]
        return n
    by = defaultdict(list)
    for n in names:
        if looks[n][1] and n[0] != '+':
            by[tex[n]['width'], tex[n]['height']].append(n)
    for g in by.values():
        for i, n in enumerate(g):
            for m in g[i + 1:]:
                if sum(x * y for x, y in zip(looks[n][1], looks[m][1])) > .96:
                    boss[find(m)] = find(n)
    fam = defaultdict(list)
    for n in names:
        fam[find(n)].append(n)
    total = sum(v[1] for n, v in use.items() if n in tex and classify(n) != 'tool')
    out_rows = []
    for n in names:
        r, u = tex[n], use[n]
        w, h = int(r['width']), int(r['height'])
        cat = classify(n)
        area = u[1]
        scale = u[4] / area if area else 0
        tile = ''.join(ax for ax, v in (('x', u[2]), ('y', u[3])) if area and v / area > .02) or 'none'
        k = 0 if cat == 'tool' else 4
        p = pack.get(n)
        out_rows.append([r['container'], r['name'], w, h, cat, r['transparency'],
                         'anim:' + n[2:] if n[0] == '+' else 'recolour:' + find(n) if len(fam[find(n)]) > 1 else '',
                         u[5], u[0], round(area), round(100 * area / total, 3) if cat != 'tool' else 0, tile, round(scale, 2),
                         looks[n][0], r['seam_x'], r['seam_y'], w * k or w, h * k or h,
                         '%dx%d' % p if p else '', r['file']])
    out_rows.sort(key=lambda r: -r[10])
    with open(os.path.join(out, 'reports', 'world_textures.csv'), 'w', newline='', encoding='utf-8') as f:
        c = csv.writer(f)
        c.writerow('container name width height category transparency group maps faces area_units area_percent repeats '
                   'units_per_texel checker seam_x seam_y out_width out_height upscale_pack_2019 file'.split())
        c.writerows(out_rows)
    R = [r for r in out_rows if r[4] != 'tool']
    print('%d maps, %d textures, %d used in a map, %d names in maps but in no WAD: %s'
          % (len(maps), len(names), sum(r[8] > 0 for r in out_rows), len(missing), sorted(missing)[:8]))
    print('categories', dict(Counter(r[4] for r in out_rows)))
    print('area by category', {c: round(sum(r[10] for r in R if r[4] == c), 1) for c in {r[4] for r in R}})
    print('review:', ' '.join(r[1] for r in out_rows if r[4] == 'review'))
    s = 0
    for i, r in enumerate(R):
        s += r[10]
        if i + 1 in (50, 100, 200, 400):
            print('top %d cover %.0f%% of the visible area' % (i + 1, s))
    print('repeats', dict(Counter(r[11] for r in R if r[8])))
    print('repeats and seam > 2:', sum(('x' in r[11] and float(r[14]) > 2) or ('y' in r[11] and float(r[15]) > 2) for r in R))
    print('units per texel, area weighted: %.2f' % (sum(r[12] * r[9] for r in R) / sum(r[9] for r in R)))
    q = [v for v in fam.values() if len(v) > 1]
    print('recolour groups %d (%d textures):' % (len(q), sum(map(len, q))), ' | '.join(' '.join(v) for v in q))
    print('checker > 0.75:', ' '.join(r[1] for r in R if r[13] > .75))
    print('4x output: %.0f MB as RGBA8 with mipmaps' % (sum(r[16] * r[17] for r in R) * 4 * 4 / 3 / 2 ** 20))
    if pack:
        print('2019 pack factors', dict(Counter(round(int(r[18].split('x')[0]) / r[2], 2) if r[18] else 'missing' for r in out_rows)))
    print('top 60:', ' '.join('%s(%s,%s)' % (r[1], r[4], r[10]) for r in R[:60]))


if __name__ == '__main__':
    main()

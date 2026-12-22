"""In-game before and after pictures. Standard library only, except "textures", which needs Pillow.

    python -I tools/texture_remaster/gametest.py cameras  <retail rewolf folder> <output folder>
    python -I tools/texture_remaster/gametest.py maps     <retail rewolf folder> <output folder> <scratch rewolf folder>
    <venv python> -I tools/texture_remaster/gametest.py textures <output folder> <scratch rewolf folder>

cameras: finds a spot in the maps that shows each test texture well. maps: writes copies of those maps whose player start is
that spot, without monsters, triggers or intro. Never point the scratch folder at run/ or at the retail game.
"""
import csv
import json
import math
import os
import re
import struct
import sys
from collections import Counter
from multiprocessing import Pool

W, H = 16, 9                # rays per view
KEEP = re.compile(r'light|func_wall$|func_illusionary|func_water|func_door|func_breakable|func_conveyor|env_sprite$|env_glow')


class Map:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        self.lump = [struct.unpack_from('<ii', d, 4 + 8 * i) for i in range(15)]
        self.planes = self.items(1, '<4fi')
        self.nodes = self.items(5, '<ihh6hHH')
        self.leafs = [x[0] for x in self.items(10, '<ii6hHH4B')]
        self.verts, self.edges = self.items(3, '<3f'), self.items(12, '<HH')
        self.surf = [x[0] for x in self.items(13, '<i')]
        self.info, self.faces = self.items(6, '<8fii'), self.items(7, '<HHiHH4Bi')
        self.world = self.items(14, '<9f4i3i')[0]
        t0 = self.lump[2][0]
        n, = struct.unpack_from('<i', d, t0)
        self.tex = [d[t0 + o:t0 + o + 16].split(b'\0')[0].decode('latin-1').lower() if o >= 0 else ''
                    for o in struct.unpack_from('<%di' % n, d, t0 + 4)]

    def items(self, i, fmt):
        o, n = self.lump[i]
        size = struct.calcsize(fmt)
        return list(struct.iter_unpack(fmt, self.d[o:o + n // size * size]))

    def points(self, f):
        return [self.verts[self.edges[e][0]] if e >= 0 else self.verts[self.edges[-e][1]]
                for e in self.surf[f[2]:f[2] + f[3]]]

    def name(self, f):
        return self.tex[self.info[f[4]][8]]

    def light(self, f):
        o = f[9]
        if o < 0:
            return 0
        s = self.d[self.lump[8][0] + o:self.lump[8][0] + o + 48]
        return sum(s) / max(1, len(s))

    def contents(self, p):
        n = self.world[9]
        while n >= 0:
            q = self.nodes[n]
            a = self.planes[q[0]]
            n = q[1] if a[0] * p[0] + a[1] * p[1] + a[2] * p[2] - a[3] >= 0 else q[2]
        return self.leafs[-1 - n]

    def trace(self, a, b):
        """First solid hit from a to b: (fraction, face or None)."""
        def go(n, p, q, t0, t1):
            if n < 0:
                return (t0, None) if self.leafs[-1 - n] == -2 else None
            nd = self.nodes[n]
            pl = self.planes[nd[0]]
            u, v = (pl[0] * x[0] + pl[1] * x[1] + pl[2] * x[2] - pl[3] for x in (p, q))
            if u >= 0 and v >= 0:
                return go(nd[1], p, q, t0, t1)
            if u < 0 and v < 0:
                return go(nd[2], p, q, t0, t1)
            s = u / (u - v)
            m = tuple(p[i] + s * (q[i] - p[i]) for i in range(3))
            tm = t0 + s * (t1 - t0)
            near, far = (1, 2) if u >= 0 else (2, 1)
            r = go(nd[near], p, m, t0, tm)
            if r:
                return r
            for f in self.faces[nd[9]:nd[9] + nd[10]]:
                if self.inside(f, m, pl):
                    return tm, f
            return go(nd[far], m, q, tm, t1)
        return go(self.world[9], a, b, 0.0, 1.0)

    def inside(self, f, p, pl):
        ax = max(range(3), key=lambda i: abs(pl[i]))
        i, j = [k for k in range(3) if k != ax]
        pts = self.points(f)
        side = 0
        for a, b in zip(pts, pts[1:] + pts[:1]):
            c = (b[i] - a[i]) * (p[j] - a[j]) - (b[j] - a[j]) * (p[i] - a[i])
            if abs(c) > 1e-3:
                if side and (c > 0) != (side > 0):
                    return False
                side = c
        return True


def search(job):
    path, wanted = job
    m = Map(path)
    if not wanted & set(m.tex):
        return []
    best = {}
    todo = {}
    for f in m.faces[m.world[14]:m.world[14] + m.world[15]]:
        n = m.name(f)
        if n in wanted and m.light(f) > 25:
            pts = m.points(f)
            c = tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))
            r = max(math.dist(p, c) for p in pts)
            todo.setdefault(n, []).append((r, c, f))
    for n, q in todo.items():
        q.sort(key=lambda x: -x[0])
        for r, c, f in q[::max(1, len(q) // 10)][:10]:
            pl = m.planes[f[0]]
            nrm = [(-v if f[1] else v) for v in pl[:3]]
            for dist in (130, 300):
                for yaw, pitch in ((38, 8), (-38, 8)):
                    # step back along the face normal, turned a little so the wall is not seen flat on
                    ya = math.atan2(nrm[1], nrm[0]) + math.radians(yaw)
                    flat = math.hypot(nrm[0], nrm[1])
                    el = math.atan2(nrm[2], flat) if flat > .1 else math.copysign(math.radians(50), nrm[2])
                    el = max(-1.0, min(1.0, el + math.radians(pitch)))
                    d = (math.cos(el) * math.cos(ya), math.cos(el) * math.sin(ya), math.sin(el))
                    eye = tuple(c[i] + d[i] * dist for i in range(3))
                    if m.contents(eye) != -1:
                        continue
                    low = (eye[0], eye[1], eye[2] - 400)             # stand on the ground below, or the player falls
                    h = m.trace(eye, low)
                    if not h or not h[1] or abs(m.planes[h[1][0]][2]) < .99:
                        continue
                    eye = (eye[0], eye[1], eye[2] - 400 * h[0] + 65)
                    far = math.dist(eye, c)
                    d = [(eye[i] - c[i]) / far for i in range(3)]
                    if m.contents(eye) != -1 or any(m.contents((eye[0] + x, eye[1] + y, eye[2] + z)) != -1
                                                   for x, y, z in ((18, 0, 0), (-18, 0, 0), (0, 18, 0), (0, -18, 0), (0, 0, 10), (0, 0, -60))):
                        continue
                    fw = [-v for v in d]
                    rt = (fw[1], -fw[0], 0)
                    k = math.hypot(rt[0], rt[1]) or 1
                    rt = [v / k for v in rt]
                    up = (rt[1] * fw[2], -rt[0] * fw[2], rt[0] * fw[1] - rt[1] * fw[0])
                    seen, lit = Counter(), 0
                    for y in range(H):
                        for x in range(W):
                            u, v = (x + .5) / W * 2 - 1, 1 - (y + .5) / H * 2
                            e = [eye[i] + 3000 * (fw[i] + u * rt[i] + v * .5625 * up[i]) for i in range(3)]
                            h = m.trace(eye, e)
                            if h and h[1]:
                                seen[m.name(h[1])] += 1
                                lit += min(m.light(h[1]), 120)
                    ours = sum(v for k2, v in seen.items() if k2 in wanted)
                    mine = seen[n]
                    if mine < W * H * .15:
                        continue
                    # a scene with several materials beats a wall that fills the screen
                    variety = sum(min(v, W * H * .4) for k2, v in seen.items() if k2 in wanted) + .25 * sum(min(v, W * H * .2) for v in seen.values())
                    score = variety * (lit / (W * H)) ** .5
                    if n not in best or score > best[n][0]:
                        best[n] = (score, os.path.basename(path), eye, math.degrees(math.atan2(fw[1], fw[0])),
                                   -math.degrees(math.asin(fw[2])), round(ours / W / H, 2), dict(seen.most_common(4)))
    return [(n,) + v for n, v in best.items()]


def cameras(root, out):
    wanted = {r['name'].lower() for r in csv.DictReader(open(out + '/testset/testset.csv', encoding='utf-8'))}
    maps = [os.path.join(root, 'maps', f) for f in os.listdir(root + '/maps') if f.lower().endswith('.bsp')]
    maps.sort(key=lambda p: -os.path.getsize(p))
    best = {}
    with Pool(4) as pool:
        for res in pool.imap_unordered(search, [(p, wanted) for p in maps]):
            for r in res:
                if r[0] not in best or r[1] > best[r[0]][1]:
                    best[r[0]] = r
    shots = []
    for n, r in sorted(best.items(), key=lambda x: -x[1][1]):
        shots.append(dict(texture=n, map=r[2], eye=r[3], yaw=r[4], pitch=r[5], share=r[6], seen=r[7], ours=[k for k in r[7] if k in wanted]))
        print(n, r[2], [round(v) for v in r[3]], 'share', r[6], r[7])
    json.dump(shots, open(out + '/reports/cameras.json', 'w'), indent=1)


def maps(root, out, game):
    os.makedirs(game + '/maps', exist_ok=True)
    for i, s in enumerate(json.load(open(out + '/reports/cameras.json'))):
        d = open(os.path.join(root, 'maps', s['map']), 'rb').read()
        o, n = struct.unpack_from('<ii', d, 4)
        ents = re.findall(r'\{[^{}]*\}', d[o:o + n].split(b'\0')[0].decode('latin-1'))
        keep = [re.sub(r'"(startdark|gametitle|message|newunit)"\s*"[^"]*"\n?', '', ents[0])]
        keep += [e for e in ents[1:] if KEEP.match((re.findall(r'"classname"\s*"([^"]*)"', e) or [''])[-1])]
        x, y, z = s['eye']
        keep.append('{\n"origin" "%.0f %.0f %.0f"\n"angles" "%.0f %.0f 0"\n"classname" "info_player_start"\n}' % (x, y, z - 28, s['pitch'], s['yaw']))
        t = ('\n'.join(keep) + '\n').encode('latin-1') + b'\0'
        d = bytearray(d + b'\0' * (-len(d) % 4))
        struct.pack_into('<ii', d, 4, len(d), len(t))
        open('%s/maps/tex_%02d.bsp' % (game, i), 'wb').write(d + t)
    print(i + 1, 'maps written')


def textures(out, game, which='final'):
    """The engine brightens opaque WAD textures by its "texgamma" table (engine/client/gamma.c) but loads replacement files as
    they are, so the same curve is baked in here. It fits the default gamma of 2.5. Names starting with { do not get it."""
    from PIL import Image
    folder = game + ('/materials/common' if which == 'final' else '/materials/original')
    os.makedirs(folder, exist_ok=True)
    curve = [int((i / 255) ** (2.0 / 2.5) * 255) for i in range(256)] * 3
    n = 0
    for r in csv.DictReader(open(out + '/testset/testset.csv', encoding='utf-8')):
        if r['container'].lower().endswith('.wad') and r['transparency'] == 'opaque':
            f = '%s/testset/final/%s.png' % (out, os.path.splitext(os.path.basename(r['file']))[0]) if which == 'final' else out + '/' + r['file']
            Image.open(f).convert('RGB').point(curve).save('%s/%s.tga' % (folder, r['name']))
            n += 1
    print(n, 'textures written')


if __name__ == '__main__':
    {'cameras': cameras, 'maps': maps, 'textures': textures}[sys.argv[1]](*sys.argv[2:])

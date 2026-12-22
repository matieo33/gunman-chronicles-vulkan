"""Stage D, round 3: finalists with faded tile joins, and one final per texture chosen by material. No model, no GPU.

    <venv python> -I tools/texture_remaster/round3.py <output folder>
"""
import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import enhance as e  # noqa: E402
from round1 import tests  # noqa: E402
from round2 import read  # noqa: E402

# final recipe by material profile: (recipe, share of plain Lanczos mixed back in to keep it smooth)
FINAL = {'rock': ('mix', .2), 'metal': ('mix', .15), 'machinery': ('mix', .1), 'masonry': ('mix', .2),
         'carving': ('mix', .15), 'wood': ('mix', .15), 'foliage': ('mix', .35), 'fabric': ('mix', .2),
         'weapon': ('mix', .1), 'skin': ('mix', .2), 'dither': ('mix', .1), 'liquid': ('agree', .4),
         'sky': ('agree', .4), 'simple': ('lanczos', 0), 'screen': ('texel4+lz', 0), 'text': ('texel4+lz', 0),
         'decal': ('texel4+lz', 0)}
BY_NAME = {'sanddirt': ('rgt_f_lock', .35)}         # fine grain: DAT2 turns it into pebbles


def one(job):
    out, r = job
    base = os.path.splitext(os.path.basename(r['file']))[0]
    src, alpha = e.load(os.path.join(out, r['file']), r['transparency'])
    plain, a, b = (read(out, v, base) for v in ('lanczos', 'rgt_f', 'dat2_f'))
    mix = (a + b) / 2
    w = e.agreement(a, b, plain)
    made = {'rgt_f_lock': a, 'dat2_f_lock': b, 'mix': mix, 'agree': plain + w * (mix - plain),
            'lanczos': plain, 'texel4+lz': read(out, 'texel4+lz', base)}
    recipe, soft = BY_NAME.get(r['name'].lower(), FINAL[r['profile']])
    made['final'] = made[recipe] * (1 - soft) + plain * soft
    rows = []
    for v in ('rgt_f_lock', 'dat2_f_lock', 'mix', 'agree', 'final'):
        y = e.lock(made[v], src, 1.5, r['repeats'])
        e.save(y, '%s/working/round2/%s/%s.png' % (out, v, base))
        rows.append(dict(id=r['id'], name=r['name'], variant=v, agree=float(w.mean()), **e.measure(y, src, r['repeats'])))
    if r['transparency'] == 'decal':            # stays one grey channel: opacity, not colour
        e.save(y, '%s/testset/final/%s.png' % (out, base))
    else:
        e.save(y, '%s/testset/final/%s.png' % (out, base), None if alpha is None else e.cover(alpha))
    return rows


def main():
    out = sys.argv[1]
    with ProcessPoolExecutor(3) as p:
        rows = [x for r in p.map(one, [(out, r) for r in tests(out)]) for x in r]
    with open(out + '/working/round2/stats3.csv', 'w', newline='') as fh:
        c = csv.DictWriter(fh, rows[0].keys())
        c.writeheader()
        c.writerows(rows)
    for v in dict.fromkeys(r['variant'] for r in rows):
        q = [r for r in rows if r['variant'] == v]
        print('%-12s' % v, ' '.join('%s %.2f' % (k, np.mean([abs(r[k]) for r in q])) for k in ('rms', 'shift', 'saturation', 'fine')),
              'worst seam %.1f' % max(r['seam'] for r in q))
    for r in rows:
        if r['variant'] == 'final':
            print('%-3s%-16s agree %.2f rms %5.1f shift %.2f sat %5.1f fine %5.1f seam %.1f' % (
                r['id'], r['name'], r['agree'], r['rms'], r['shift'], r['saturation'], r['fine'], r['seam']))


if __name__ == '__main__':
    main()

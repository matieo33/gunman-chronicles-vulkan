"""Convert every texture listed in jobs.csv. Started by START.bat; it can be stopped at any time and continues where it was.

The pictures are cut into small tiles. The graphics card, and the CPU if settings.txt allows it, take tiles from the same queue;
heat.py decides how hard each may work. A separate worker process does all CPU work, so that Windows can limit it as a whole.
"""
import collections
import configparser
import csv
import ctypes
import math
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(HERE, 'packages')]

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import enhance as e  # noqa: E402

RGT, DAT, TEXEL = 'GTAV_RGT-S_dither', 'TextureDAT2', 'Texel-4'
NEEDS = {'mix': (RGT, DAT), 'agree': (RGT, DAT), 'rgt': (RGT,), 'texel': (TEXEL,), 'lanczos': ()}
TILE, CTX, CORE, SOFT = 96, 16, 64, 6
PIECES = {RGT: 10, DAT: 10, TEXEL: 2}   # each piece of RGT and DAT keeps about 0.5 GB of video memory, so only one of the two is loaded
LARGEST = 1024
ON_THE_WAY = 14             # textures started but not finished; all that a stop can lose
LIMITS = {'hotspot': (100, 60, 105), 'gpu': (85, 50, 90), 'cpu': (85, 50, 90)}      # default, lowest, highest accepted


# --- Tiles ------------------------------------------------------------------------

class Axis:
    """Where the tiles of one picture axis lie. A repeating axis is a ring, so its ends meet like any two tiles."""

    def __init__(self, n, ring):
        self.n = n
        count = math.ceil(n / CORE)
        if ring:
            self.starts = [round(i * n / count) - CTX for i in range(count)]
        elif n <= CORE:
            self.starts = [(n - CORE) // 2 - CTX]
        else:
            self.starts = [min(i * CORE, n - CORE) - CTX for i in range(count)]
        self.take, self.parts = [], []
        for s in self.starts:
            i = np.arange(s, s + TILE)
            if ring:
                self.take.append(i % n)
            else:
                i %= 2 * n
                self.take.append(np.where(i < n, i, 2 * n - 1 - i))
            parts, at = [], s
            while at < s + TILE:                                        # (first, last) in the tile, first in the picture
                size = min(s + TILE - at, n - at % n)
                if ring or 0 <= at < n:
                    parts.append((at - s, at - s + size, at % n))
                at += size
            self.parts.append(parts)

    def ramp(self, k):
        i = np.arange(TILE * k) + .5
        r = np.clip((np.minimum(i, i[::-1]) / k - (CTX - SOFT)) / (2 * SOFT), 0, 1).astype(np.float32)
        total = np.zeros(self.n * k, np.float32)
        for parts in self.parts:
            for a, b, to in parts:
                total[to * k:(to + b - a) * k] += r[a * k:b * k]
        return r, total


class Canvas:
    """Puts the enlarged tiles of one model back together."""

    def __init__(self, ys, xs):
        self.ys, self.xs, self.sum, self.left = ys, xs, None, len(ys.starts) * len(xs.starts)

    def add(self, iy, ix, tile):
        if self.sum is None:
            self.k = tile.shape[0] // TILE
            self.sum = np.zeros((self.ys.n * self.k, self.xs.n * self.k, 3), np.float32)
            self.ry, self.rx = self.ys.ramp(self.k), self.xs.ramp(self.k)
        k = self.k
        tile = tile * (self.ry[0][:, None, None] * self.rx[0][None, :, None])
        for a, b, to in self.ys.parts[iy]:
            for c, d, at in self.xs.parts[ix]:
                self.sum[to * k:(to + b - a) * k, at * k:(at + d - c) * k] += tile[a * k:b * k, c * k:d * k]
        self.left -= 1

    def result(self):
        return (self.sum / (self.ry[1][:, None, None] * self.rx[1][None, :, None])).clip(0, 1)


def axes(shape, repeats):
    return Axis(shape[0], 'y' in repeats), Axis(shape[1], 'x' in repeats)


def tile_of(src, ys, xs, iy, ix):
    return src[np.ix_(ys.take[iy], xs.take[ix])].transpose(2, 0, 1)[None]


# --- One texture ------------------------------------------------------------------

def load(job):
    mode = job['mode']
    return e.load(os.path.join(ROOT, 'originals', job['source']), 'decal' if mode == 'tint' else mode)


def finish(job, made):
    """Combine the model results, return to the original colours, write the files the game reads."""
    src, alpha = load(job)
    h, w = src.shape[:2]
    p = min(8, h, w)
    plain = e.crop(e.resize(e.pad(src, job['repeats'], p), (w + 2 * p) * 4, (h + 2 * p) * 4), 4, p).clip(0, 1)
    made = {m: a if a.shape == plain.shape else e.resize(a, w * 4, h * 4).clip(0, 1) for m, a in made.items()}
    recipe, soft = job['recipe'], float(job['soft'])
    if recipe == 'lanczos':
        y = plain
    elif recipe in ('mix', 'agree'):
        y = (made[RGT] + made[DAT]) / 2
        if recipe == 'agree':
            y = plain + e.agreement(made[RGT], made[DAT], plain) * (y - plain)
    else:
        y = made[NEEDS[recipe][0]]
    y = e.lock(y * (1 - soft) + plain * soft, src, 1.5, job['repeats'])
    q = e.measure(y, src, job['repeats'])
    a = None if alpha is None else e.cover(alpha)
    big = max(h, w) * 4
    if big > LARGEST:
        size = max(1, round(w * 4 * LARGEST / big)), max(1, round(h * 4 * LARGEST / big))
        y = e.resize(y, *size, Image.BOX if big % LARGEST == 0 else Image.LANCZOS).clip(0, 1)
        a = a if a is None else e.resize(a, *size, Image.BOX).clip(0, 1)
    b = (y * 255 + .5).astype(np.uint8)
    if job['mode'] == 'tint':                                           # one colour; the picture is the opacity
        im = Image.new('RGBA', (b.shape[1], b.shape[0]), tuple(int(v) for v in job['tint'].split()) + (0,))
        im.putalpha(Image.fromarray(b[..., 0].copy()))
    else:
        im = Image.fromarray(b)
        if job['brighten'] == '1':                                      # see gametest.py: the engine skips this for our files
            im = im.point([int((i / 255) ** .8 * 255) for i in range(256)] * 3)
        if a is not None:
            im.putalpha(Image.fromarray((a * 255 + .5).astype(np.uint8)))
    preview(job, src, b, alpha, a)
    for f in job['targets'].split('|'):
        f = os.path.join(ROOT, 'finished', f)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        im.save(f + '.tmp', 'TGA')
        os.replace(f + '.tmp', f)                                       # never leaves half a file
    return q


def preview(job, src, b, alpha, a):
    """Original left, new right."""
    f = os.path.join(ROOT, 'previews', job['preview'] + '.jpg')
    os.makedirs(os.path.dirname(f), exist_ok=True)
    left = (src * 255 + .5).astype(np.uint8)
    if a is not None:
        left, b = left * (alpha[..., None] > .5).astype(np.uint8), (b * a[..., None]).astype(np.uint8)
    k = max(1, 512 // max(src.shape[:2]))
    im = Image.fromarray(left)
    im = im.resize((im.width * k, im.height * k), Image.NEAREST)
    im.thumbnail((512, 512))
    out = Image.new('RGB', (im.width * 2 + 8, im.height), (40, 40, 40))
    out.paste(im, (0, 0))
    out.paste(Image.fromarray(b).resize(im.size, Image.LANCZOS), (im.width + 8, 0))
    out.save(f, quality=90)


# --- Models -----------------------------------------------------------------------

def session(name, gpu):
    """The model as a function. It works in pieces and asks before() and after() around each."""
    import onnxruntime as ort

    from cut_models import pieces
    parts = []
    for f in pieces(os.path.join(ROOT, 'models'), name, TILE, PIECES[name]):
        o = ort.SessionOptions()
        o.log_severity_level = 3
        o.enable_mem_pattern = False
        o.enable_cpu_mem_arena = gpu
        o.intra_op_num_threads = 1
        o.add_session_config_entry('session.intra_op.allow_spinning', '0')
        s = ort.InferenceSession(f, o, providers=(['DmlExecutionProvider'] if gpu else []) + ['CPUExecutionProvider'])
        if gpu and 'DmlExecutionProvider' not in s.get_providers():
            raise RuntimeError('the graphics card is not available to the models')
        parts.append((s, [i.name for i in s.get_inputs()], [i.name for i in s.get_outputs()]))

    def run(tile, before=None, after=None):
        have = {parts[0][1][0]: tile}
        for i, (s, ins, outs) in enumerate(parts):
            if before and not before((name, i)):
                return None                                 # time to stop
            a = time.perf_counter()
            have.update(zip(outs, s.run(outs, {n: have[n] for n in ins})))
            if after:
                after((name, i), a)
        r = have[outs[0]][0].transpose(1, 2, 0)
        if not np.isfinite(r).all():
            raise ValueError(name + ' returned invalid numbers')
        return r.clip(0, 1)
    return run


def worker(pipe, threads):
    """The CPU process: tiles and finishing work, one thread for each piece."""
    import signal
    from concurrent.futures import ThreadPoolExecutor
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)        # below normal: the PC stays usable
    models, lock, sending = {}, threading.Lock(), threading.Lock()

    def do(what, key, data):
        try:
            if what == 'tile':
                with lock:
                    if data[0] not in models:
                        models[data[0]] = session(data[0], False)
                r = models[data[0]](data[1])
            else:
                r = finish(*data)
            reply = (what, key, r, None)
        except Exception as x:
            reply = (what, key, None, '%s: %s' % (type(x).__name__, x))
        with sending:
            pipe.send(reply)
    with ThreadPoolExecutor(threads + 2) as pool:
        while True:
            try:
                pool.submit(do, *pipe.recv())
            except (EOFError, OSError):
                os._exit(0)


# --- The run ----------------------------------------------------------------------

class Texture:
    def __init__(self, job):
        self.job = job
        self.src, _ = load(job)
        self.ys, self.xs = axes(self.src.shape, job['repeats'])
        self.canvas = {m: Canvas(self.ys, self.xs) for m in NEEDS[job['recipe']]}

    def tiles(self):
        for m in self.canvas:
            for iy in range(len(self.ys.starts)):
                for ix in range(len(self.xs.starts)):
                    yield self, m, iy, ix


def weight(job):
    return math.ceil(int(job['width']) / CORE) * math.ceil(int(job['height']) / CORE) * len(NEEDS[job['recipe']])


class Run:
    def __init__(self, jobs, regulator, pipe, threads, use_gpu, use_cpu, log):
        self.waiting, self.regulator, self.pipe, self.log = collections.deque(jobs), regulator, pipe, log
        self.threads = threads if use_cpu else 0
        self.queue, self.lock, self.stop = collections.deque(), threading.RLock(), threading.Event()
        self.open, self.at_cpu, self.finishing, self.next = 0, {}, {}, 0
        self.total = sum(map(weight, jobs))
        self.done = self.by_gpu = self.textures = self.failed = 0
        self.history = collections.deque([(time.time(), 0)], maxlen=600)
        self.use_gpu, self.gpu_problem = use_gpu, None
        self.gpu_thread = threading.Thread(target=self.gpu, daemon=True)

    def fill(self):
        while self.waiting and self.open < ON_THE_WAY and len(self.queue) < 400:
            job = self.waiting.popleft()
            try:
                t = Texture(job)
            except Exception as x:
                self.fail(job, x)
                continue
            self.open += 1
            if t.canvas:
                with self.lock:
                    self.queue.extend(t.tiles())
            else:
                self.finish(t)

    def fail(self, job, why):
        self.failed += 1
        self.log('FAILED %s: %s' % (job['preview'], why))

    def send(self, what, key, data):
        with self.lock:                         # both threads send
            self.pipe.send((what, key, data))

    def finish(self, t):
        with self.lock:
            self.next += 1
            self.finishing[self.next] = t
            self.send('finish', self.next, (t.job, {m: c.result() for m, c in t.canvas.items()}))

    def got(self, item, tile, gpu):
        t, m, iy, ix = item
        with self.lock:
            t.canvas[m].add(iy, ix, tile)
            self.done += 1
            self.by_gpu += gpu
            ready = all(c.left == 0 for c in t.canvas.values())
        if ready:
            self.finish(t)

    def gpu(self):
        try:
            models, now = {}, None
            while not self.stop.is_set() and not self.regulator.problem:
                with self.lock:                             # first everything for the model that is loaded
                    item = next((i for i in self.queue if i[1] == now), self.queue[0] if self.queue else None)
                    if item:
                        self.queue.remove(item)
                if item is None:
                    time.sleep(.02)
                    continue
                t, m, iy, ix = item
                try:
                    if m not in models:
                        if m != TEXEL:
                            models = {k: v for k, v in models.items() if k == TEXEL}       # frees the video memory
                        models[m] = session(m, True)
                    now = m
                    r = models[m](tile_of(t.src, t.ys, t.xs, iy, ix), lambda k: self.regulator.wait(k, self.stop), self.regulator.did)
                except Exception:
                    with self.lock:
                        self.queue.appendleft(item)
                    raise
                if r is None:
                    break
                self.got(item, r, 1)
        except Exception as x:
            self.gpu_problem = str(x)
            self.log('GRAPHICS CARD OFF: %s' % x)

    def cpu(self):
        """Hand out tiles from the far end and collect results."""
        # Saving comes first. The CPU takes tiles only with cores to spare, or when the graphics card is not there to do it.
        gpu = self.use_gpu and not self.gpu_problem
        busy = 0 if gpu and self.regulator.cpu.held else min(self.threads, self.regulator.cap.cores - (2 if gpu else 0))
        if len(self.finishing) > 4:
            busy = 0
        if self.gpu_problem and not self.threads:
            raise SystemExit('The graphics card stopped working and the CPU is switched off: ' + self.gpu_problem)
        while len(self.at_cpu) < busy:
            with self.lock:
                if not self.queue:
                    break
                item = self.queue.popleft()
                self.next += 1
                key = self.next
            self.at_cpu[key] = item
            self.send('tile', key, (item[1], tile_of(item[0].src, item[0].ys, item[0].xs, *item[2:])))
        while self.pipe.poll(.02):
            what, key, r, error = self.pipe.recv()
            if what == 'tile':
                item = self.at_cpu.pop(key)
                if error:
                    raise SystemExit('The CPU worker failed: ' + error)
                self.got(item, r, 0)
            else:
                t = self.finishing.pop(key)
                self.open -= 1
                if error:
                    self.fail(t.job, error)
                else:
                    self.textures += 1
                    self.log('done %s  difference %.1f  colour %.2f  saturation %+.1f%%' % (
                        t.job['preview'], r['rms'], r['shift'], r['saturation']), False)

    def left(self):
        a, n = self.history[0]
        speed = (self.done - n) / max(1, time.time() - a)
        return (self.total - self.done) / speed if speed > .01 and self.done > 20 else None

    def go(self, show, seconds=None):
        start = shown = time.time()
        if self.use_gpu:
            self.gpu_thread.start()
        while self.waiting or self.open:
            if self.regulator.problem:
                raise SystemExit('STOPPED FOR SAFETY: ' + self.regulator.problem)
            self.fill()
            self.cpu()
            if time.time() - shown > 1:
                shown = time.time()
                self.history.append((shown, self.done))
                show(self)
            if seconds and time.time() - start > seconds:
                break
        self.stop.set()


def settings():
    c = configparser.ConfigParser(inline_comment_prefixes=('#', ';'))
    c.read(os.path.join(ROOT, 'settings.txt'), encoding='utf-8-sig')
    s = c['settings'] if c.has_section('settings') else {}
    limits = {}
    for k, (normal, low, high) in LIMITS.items():
        limits[k] = min(high, max(low, int(float(s.get(k + '_limit', normal)))))
    on = {k: str(s.get(k, 'no' if k == 'use_cpu' else 'yes')).strip().lower() in ('yes', 'y', '1', 'true', 'on')
          for k in ('use_gpu', 'use_cpu', 'world', 'models', 'skies', 'sprites', 'decals')}
    return limits, on


def main():
    import multiprocessing as mp
    from heat import CpuCap, CpuTemperature, Regulator, calm_down
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW(None, False, 'GunmanTextureConverter')
    if k32.GetLastError() == 183:
        raise SystemExit('The converter is already running.')
    limits, on = settings()
    seconds = int(sys.argv[sys.argv.index('--seconds') + 1]) if '--seconds' in sys.argv else None
    everything = [r for r in csv.DictReader(open(os.path.join(HERE, 'jobs.csv'), encoding='utf-8')) if on[r['kind']]]
    jobs = [r for r in everything if not all(os.path.exists(os.path.join(ROOT, 'finished', f)) for f in r['targets'].split('|'))]
    if '--only' in sys.argv:                    # names separated by commas
        names = sys.argv[sys.argv.index('--only') + 1].lower().split(',')
        jobs = [r for r in jobs if any(r['preview'].lower().endswith(n) for n in names)]
    if '--sample' in sys.argv:                  # a quick mixed test: every n-th texture
        jobs = jobs[::int(sys.argv[sys.argv.index('--sample') + 1])]
    print('%d of %d textures are finished, %d to do.' % (len(everything) - len(jobs), len(everything), len(jobs)))
    if not jobs:
        return
    if not (on['use_gpu'] or on['use_cpu']):
        raise SystemExit('settings.txt switches off both the graphics card and the CPU.')
    os.makedirs(os.path.join(ROOT, 'log'), exist_ok=True)
    fh = open(os.path.join(ROOT, 'log', 'log.txt'), 'a', encoding='utf-8')

    def log(text, loud=True):
        fh.write(time.strftime('%Y-%m-%d %H:%M:%S  ') + text + '\n')
        fh.flush()
        if loud:
            print('\n' + text)

    temperature = CpuTemperature(os.path.join(ROOT, 'log'))
    print('Limits: graphics card %d C, its hotspot %d C, CPU %d C.' % (limits['gpu'], limits['hotspot'], limits['cpu']))
    if '--no-admin' not in sys.argv:
        print('Windows now asks for permission to read the CPU temperature (PowerShell). Please answer Yes.')
        if temperature.start():
            for _ in range(60):
                if temperature.read():
                    break
                time.sleep(.25)
    if temperature.read() is None:
        log('CPU temperature unknown: the CPU works at %d%% at most.' % (Regulator.CAREFUL * 100))

    threads = max(1, (os.cpu_count() or 4) - 1)
    here, there = mp.Pipe()
    p = mp.Process(target=worker, args=(there, threads), daemon=True)
    p.start()
    there.close()
    cap = CpuCap(int(p._popen._handle))
    calm_down()
    cap.set(.1)
    from cut_models import pieces
    if not all(os.path.isdir(os.path.join(ROOT, 'models', 'pieces', '%s-%d-%d' % (m, TILE, n))) for m, n in PIECES.items()):
        print('First start: preparing the models. This takes up to a minute.')
    for m, n in PIECES.items():
        pieces(os.path.join(ROOT, 'models'), m, TILE, n)
    try:
        regulator = Regulator(limits, temperature, cap, on['use_gpu'])
    except OSError as x:                        # no sensor, no GPU work
        log('GRAPHICS CARD OFF, its temperature cannot be read: %s' % x)
        if not on['use_cpu']:
            raise SystemExit(1)
        on['use_gpu'] = False
        regulator = Regulator(limits, temperature, cap, False)
    regulator.start()
    k32.SetThreadExecutionState(ctypes.c_uint(0x80000001))          # the PC does not go to sleep meanwhile
    run = Run(jobs, regulator, here, threads, on['use_gpu'], on['use_cpu'], log)
    log('START %d textures, limits %s' % (len(jobs), limits), False)
    print('Close this window or press Ctrl+C to stop. START.bat continues later from the same place.\n')
    every = [0]
    table = os.path.join(ROOT, 'log', 'temperatures2.csv')          # the first version wrote other columns
    new = not os.path.exists(table)
    th = open(table, 'a', encoding='utf-8')
    if new:
        th.write('time,gpu,hotspot,gpu work %,cpu,cpu cores,cpu work %,cpu cooling,tiles at cpu,waiting to be saved,tiles done,watts,aim,degrees per second of work\n')

    def show(r):
        n, left = regulator.now, r.left()

        def deg(k):
            return '--' if n[k] is None else '%d' % n[k]
        line = '%5.1f%%  %d/%d textures | GPU %s C, hotspot %s C, work %3d%%%s | CPU %s C, work %3d%%%s | %s left' % (
            100 * r.done / max(1, r.total), r.textures, len(jobs), deg('edge'), deg('hotspot'),
            100 * regulator.share() if r.use_gpu and not r.gpu_problem else 0, ' cooling' if regulator.gpu.held else '',
            deg('cpu'), 100 * regulator.cpu.share, ' cooling' if regulator.cpu.held else '',
            '...' if left is None else '%d h %02d min' % (left // 3600, left % 3600 // 60))
        print('\r' + line.ljust(130)[:150], end='', flush=True)
        ctypes.windll.kernel32.SetConsoleTitleW('Textures %.1f%%' % (100 * r.done / max(1, r.total)))
        every[0] += 1
        th.write('%s,%s,%s,%d,%s,%d,%d,%d,%d,%d,%d,%s,%.1f,%d\n' % (
            time.strftime('%Y-%m-%d %H:%M:%S'), n['edge'], n['hotspot'], 100 * regulator.share(), n['cpu'], cap.cores,
            100 * regulator.cpu.share, regulator.cpu.held, len(r.at_cpu), len(r.finishing), r.done,
            n['watts'], regulator.gpu.aim, regulator.gpu.rate))
        th.flush()
        if every[0] % 10 == 0:
            log('status ' + line, False)
    ended = 'stopped'
    try:
        run.go(show, seconds)
        if not run.waiting and not run.open:
            ended = 'finished'
    except KeyboardInterrupt:
        pass
    except SystemExit as x:
        ended = str(x)
    except Exception as x:
        ended = 'ERROR %s: %s' % (type(x).__name__, x)
    finally:
        run.stop.set()
        if run.use_gpu and run.gpu_thread.is_alive():
            run.gpu_thread.join(5)
        regulator.quit.set()
        log('%s: %d textures made, %d failed, %d of %d tiles by the graphics card. Hottest: GPU hotspot %s C, CPU %s C. Paused for cooling: GPU %d, CPU %d.' % (
            ended, run.textures, run.failed, run.by_gpu, run.done, regulator.gpu.top or '--', regulator.cpu.top or '--',
            regulator.gpu.holds, regulator.cpu.holds))
        fh.close()
        os._exit(0 if ended in ('finished', 'stopped') else 1)      # the job object closes the worker with us


if __name__ == '__main__':
    main()

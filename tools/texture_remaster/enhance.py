"""Image steps shared by the texture tests: padding, models, colour lock, measurements.

Needs the packages listed in docs/research/TEXTURE_REMASTER.md. Pictures are float32 arrays, height x width x 3, 0 to 1.
"""
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
PAD = 24
_sessions = {}
guard = None
ON_CPU = ('GTAV_RGT-S_dither', 'TextureDAT2')     # too much heat for one short burst on an RX 6650 XT


def resize(a, w, h, how=Image.LANCZOS):
    if a.ndim == 2:
        return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), how))
    return np.stack([resize(a[..., c], w, h, how) for c in range(a.shape[2])], -1)


def load(path, mode):
    """Colour and coverage. Decals: the index is the opacity, so it is returned as grey."""
    im = Image.open(path)
    if mode == 'decal':
        g = np.asarray(im, np.float32) / 255
        return np.repeat(g[..., None], 3, 2), None
    alpha = None
    if mode == 'masked':
        alpha = (np.asarray(im) != 255).astype(np.float32)
    rgb = np.asarray(im.convert('RGB'), np.float32) / 255
    if alpha is not None:                       # grow colour into the holes so the key colour cannot bleed
        known = alpha.copy()
        rgb = rgb * known[..., None]
        while known.min() == 0 and known.max() > 0:
            s, n = np.zeros_like(rgb), np.zeros_like(known)
            for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
                s += np.roll(rgb * known[..., None], d, ax)
                n += np.roll(known, d, ax)
            new = (known == 0) & (n > 0)
            rgb[new] = s[new] / n[new][:, None]
            known[new] = 1
    return rgb, alpha


def pad(a, repeats, p=PAD):
    """Repeat the picture on the axes that repeat in the maps, mirror it on the others."""
    more = [(0, 0)] * (a.ndim - 2)
    a = np.pad(a, [(p, p), (0, 0)] + more, 'wrap' if 'y' in repeats else 'symmetric')
    return np.pad(a, [(0, 0), (p, p)] + more, 'wrap' if 'x' in repeats else 'symmetric')


def crop(a, k, p=PAD):
    return a[p * k:-p * k, p * k:-p * k]


def join(a, k, repeats, p=PAD, soft=10):
    """Crop like crop(), but fade the first pixels from the picture's own continuation past the far edge,
    so that opposite edges meet exactly on the axes that repeat."""
    for ax, n in ((0, 'y'), (1, 'x')):
        a = np.moveaxis(a, ax, 0)
        size = a.shape[0] - 2 * p * k
        c = a[p * k:p * k + size].copy()
        if n in repeats:
            m = min(soft * k, size // 4)
            t = ((np.arange(m) + .5) / m).reshape(-1, *[1] * (a.ndim - 1)).astype(np.float32)
            c[:m] = c[:m] * t + a[p * k + size:p * k + size + m] * (1 - t)
        a = np.moveaxis(c, 0, ax)
    return a


def run(models, name, a):
    """Run a model in small tiles of one fixed size, paced by the temperature guard."""
    global guard
    import onnxruntime as ort
    cpu = name in ON_CPU
    if not _sessions:
        import ctypes
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), 0x4000)      # below normal
    if guard is None and not cpu:
        from gpu_guard import Guard
        guard = Guard()
    core, ctx = (64, 16) if cpu else (32, 16)                          # bigger pieces make the hotspot jump: 77 ms took it from 50 to 77 C
    if name not in _sessions:
        o = ort.SessionOptions()
        o.enable_mem_pattern = False
        o.log_severity_level = 3
        o.intra_op_num_threads = 3 if cpu else 2
        o.add_session_config_entry('session.intra_op.allow_spinning', '0')
        _sessions.clear()                       # keep one model in video memory
        _sessions[name] = ort.InferenceSession(os.path.join(models, name + '.onnx'), o,
                                               providers=['CPUExecutionProvider'] if cpu else
                                               ['DmlExecutionProvider', 'CPUExecutionProvider'])
    s = _sessions[name]
    key = s.get_inputs()[0].name
    h, w = a.shape[:2]
    q = np.pad(a, ((ctx, ctx + -h % core), (ctx, ctx + -w % core), (0, 0)), 'symmetric').astype(np.float32)
    out = None
    for y in range(0, h, core):
        for x in range(0, w, core):
            t = q[y:y + core + 2 * ctx, x:x + core + 2 * ctx].transpose(2, 0, 1)[None]
            r = (s.run(None, {key: t}) if cpu else guard.run(lambda: s.run(None, {key: t})))[0][0].transpose(1, 2, 0)
            k = r.shape[0] // t.shape[2]
            if out is None:                     # neighbours fade into each other over 2 * soft source pixels
                soft = 6
                out = np.zeros(((h + -h % core + 2 * ctx) * k, (w + -w % core + 2 * ctx) * k, 3), np.float32)
                total = np.zeros(out.shape[:2] + (1,), np.float32)
                i = np.arange((core + 2 * ctx) * k) + .5
                ramp = np.clip((np.minimum(i, i[::-1]) / k - (ctx - soft)) / (2 * soft), 0, 1)
                ramp = np.outer(ramp, ramp)[..., None].astype(np.float32)
            at = np.s_[y * k:(y + core + 2 * ctx) * k, x * k:(x + core + 2 * ctx) * k]
            out[at] += r * ramp
            total[at] += ramp
    out = (out / np.maximum(total, 1e-6))[ctx * k:, ctx * k:]
    if not np.isfinite(out).all():
        raise ValueError(name + ' returned invalid numbers')
    return out[:h * k, :w * k].clip(0, 1)


def blur(a, sigma):
    if sigma <= 0:
        return a
    r = int(sigma * 3 + 1)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma))
    k /= k.sum()
    for ax in (0, 1):
        q = np.pad(a, [(r, r) if i == ax else (0, 0) for i in range(a.ndim)], 'symmetric')
        a = sum(w * np.take(q, range(i, i + a.shape[ax]), ax) for i, w in enumerate(k))
    return a.astype(np.float32)


def lock(out, src, sigma, repeats='none', times=3):
    """Move the result back to the original. sigma 0: every source pixel. sigma 2: colour and shading only."""
    k = out.shape[0] // src.shape[0]
    p = min(8, *src.shape[:2])
    out, src = pad(out, repeats, p * k), pad(src, repeats, p)
    h, w = src.shape[:2]
    for _ in range(times):
        d = blur(src - resize(out, w, h, Image.BOX), sigma)
        out = (out + resize(d, out.shape[1], out.shape[0], Image.BICUBIC)).clip(0, 1)
    return crop(out, k, p)


def agreement(a, b, plain):
    """1 where two models add the same new detail, 0 where each invents its own."""
    x, y = luma(a) - luma(plain), luma(b) - luma(plain)
    xy, xx, yy = (blur(v, 6) for v in (x * y, x * x, y * y))
    return np.clip((xy / np.sqrt(xx * yy + 1e-9) - .2) / .5, 0, 1)[..., None]


def cover(alpha):
    """Cut-out edge at four times the size: smooth curve, still crisp."""
    a = blur(resize(alpha, alpha.shape[1] * 4, alpha.shape[0] * 4, Image.BICUBIC), 1.5)
    return np.clip((a - .5) * 3 + .5, 0, 1)


def luma(a):
    return a @ np.array([.299, .587, .114], np.float32)


def fine(a, k):
    """The part of the picture that the original resolution could not hold."""
    g = luma(a)
    h, w = g.shape
    return g - resize(resize(g, w // k, h // k, Image.BOX), w, h, Image.BICUBIC)


def seam(a, ax):
    g = np.moveaxis(luma(a), ax, 0)
    return float(np.abs(g[0] - g[-1]).mean() / (np.abs(np.diff(g, axis=0)).mean() + .002))


def measure(out, src, repeats):
    h, w = src.shape[:2]
    k = out.shape[0] // h
    d = resize(out, w, h, Image.BOX) - src

    def sat(a):
        return float((a.max(-1) - a.min(-1)).mean())
    f = fine(out, k)
    peak = 0.0
    e = float((f * f).mean()) + 1e-9
    for ax in (0, 1):
        c = [float((f * np.roll(f, s, ax)).mean()) / e for s in range(1, 10)]
        peak = max(peak, max(c[s - 1] - (c[s - 2] + c[s]) / 2 for s in (2, 4, 8)))
    s = [seam(out, ax) / max(.3, seam(np.repeat(np.repeat(src, k, 0), k, 1), ax) / k) for ax, n in ((1, 'x'), (0, 'y')) if n in repeats]
    return {'rms': float((d * d).mean() ** .5 * 255), 'shift': float(np.abs(d.mean((0, 1))).max() * 255),
            'saturation': 100 * (sat(out) / max(sat(src), 1e-3) - 1) if sat(src) > .01 else 0.0,
            'fine': float(f.std() * 255), 'rhythm': peak, 'seam': max(s) if s else 0.0}


def save(a, path, alpha=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im = Image.fromarray((a.clip(0, 1) * 255 + .5).astype(np.uint8))
    if alpha is not None:
        im.putalpha(Image.fromarray((alpha.clip(0, 1) * 255 + .5).astype(np.uint8)))
    tmp = '%s.%d.tmp' % (path, os.getpid())
    im.save(tmp, 'PNG', compress_level=1)
    os.replace(tmp, path)       # an interrupted run never leaves half a picture

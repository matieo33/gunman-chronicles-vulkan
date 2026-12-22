"""Unpack every original Gunman Chronicles image to PNG and write an inventory.

Standard library only. The source folder is only ever read.

    python -I tools/texture_remaster/unpack.py <retail rewolf folder> <output folder>

Output:
    <out>/source/<kind>/<container>/<name>.png   lossless; indexed images keep their exact palette
    <out>/reports/inventory.csv                  one row per image
    <out>/reports/contact/*.png                  labelled contact sheets

Every PNG written is decoded again and compared with the bytes from the game file.
"""
import csv
import hashlib
import os
import struct
import sys
import zlib
from collections import Counter, defaultdict
from multiprocessing import Pool

BAD = '<>:"/\\|?*'


def safe(name):
    return ''.join('%%%02x' % ord(c) if c in BAD or ord(c) < 32 else c for c in name)


def cstr(b):
    return b.split(b'\0')[0].decode('latin-1')


# --- PNG -------------------------------------------------------------------

def png_write(path, w, h, bpp, data, pal=None, trns=None):
    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    ctype = {1: 3 if pal else 0, 3: 2, 4: 6}[bpp]
    s = w * bpp
    raw = b''.join(b'\0' + data[y * s:y * s + s] for y in range(h))
    out = [b'\x89PNG\r\n\x1a\n', chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ctype, 0, 0, 0))]
    if pal:
        out.append(chunk(b'PLTE', pal))
    if trns:
        out.append(chunk(b'tRNS', trns))
    out += [chunk(b'IDAT', zlib.compress(raw, 6)), chunk(b'IEND', b'')]
    with open(path, 'wb') as f:
        f.write(b''.join(out))


def png_verify(path, w, h, bpp, data, pal):
    """Decode a PNG written by png_write (filter 0 only) and compare it."""
    d = open(path, 'rb').read()
    pos, idat, plte = 8, b'', None
    while pos < len(d):
        n, t = struct.unpack_from('>I4s', d, pos)
        body = d[pos + 8:pos + 8 + n]
        if t == b'IHDR' and struct.unpack_from('>II', body) != (w, h):
            return False
        if t == b'PLTE':
            plte = body
        if t == b'IDAT':
            idat += body
        pos += 12 + n
    raw = zlib.decompress(idat)
    s = w * bpp
    return plte == pal and b''.join(raw[y * (s + 1) + 1:(y + 1) * (s + 1)] for y in range(h)) == data


# --- Readers: each yields (name, w, h, bpp, pixels, palette, mode) ------------

def miptex(d, off):
    name = cstr(d[off:off + 16])
    w, h, o = struct.unpack_from('<III', d, off + 16)
    if not o:
        return name, w, h, None, None          # stored in a WAD, not in this file
    p = off + o
    end = p + w * h + (w // 2) * (h // 2) + (w // 4) * (h // 4) + (w // 8) * (h // 8)
    n, = struct.unpack_from('<H', d, end)
    return name, w, h, d[p:p + w * h], d[end + 2:end + 2 + n * 3]


def read_wad(d, decals=False):
    _, n, dirofs = struct.unpack_from('<4sii', d)
    for i in range(n):
        off, _, _, typ, comp, _, nm = struct.unpack_from('<iiibbh16s', d, dirofs + 32 * i)
        name = cstr(nm)
        if comp:
            raise ValueError('compressed lump ' + name)
        if typ == 67:
            _, w, h, px, pal = miptex(d, off)
            # Decals: the pixel index is the opacity and palette entry 255 the colour, unless that
            # entry is pure blue (same test as the engine's img_wad.c).
            mode = 'masked' if name[0] == '{' else 'opaque'
            if decals and pal[765:768] != b'\0\0\xff':
                mode = 'decal'
            yield name, w, h, 1, px, pal, mode
        elif typ == 66:
            w, h = struct.unpack_from('<II', d, off)
            p = off + 8 + w * h
            n2, = struct.unpack_from('<H', d, p)
            yield name, w, h, 1, d[off + 8:p], d[p + 2:p + 2 + n2 * 3], 'masked'
        elif typ == 70:
            w, h = 256, struct.unpack_from('<II', d, off)[1]
            p = off + 16 + 1024 + w * h
            n2, = struct.unpack_from('<H', d, p)
            # fonts.wad stores the palette size in bytes (768) here, gfx.wad the colour count (256)
            yield name, w, h, 1, d[p - w * h:p], d[p + 2:p + 2 + min(n2, 256) * 3], 'masked'
        else:
            raise ValueError('unknown lump type %d: %s' % (typ, name))


def read_bsp(d):
    off, ln = struct.unpack_from('<ii', d, 4 + 8 * 2)
    if not ln:
        return
    n, = struct.unpack_from('<i', d, off)
    for o in struct.unpack_from('<%di' % n, d, off + 4):
        if o >= 0:
            name, w, h, px, pal = miptex(d, off + o)
            if px:
                yield name, w, h, 1, px, pal, 'masked' if name[0] == '{' else 'opaque'


def read_mdl(d):
    if d[:4] != b'IDST':
        return
    n, ofs = struct.unpack_from('<ii', d, 180)
    for i in range(n):
        nm, flags, w, h, idx = struct.unpack_from('<64siiii', d, ofs + 80 * i)
        p = idx + w * h
        mode = 'masked' if flags & 0x40 else 'additive' if flags & 0x20 else 'chrome' if flags & 2 else 'opaque'
        yield cstr(nm), w, h, 1, d[idx:p], d[p:p + 768], mode


def read_spr(d):
    _, _, _, fmt, _, _, _, frames = struct.unpack_from('<4siiifiii', d)
    n, = struct.unpack_from('<H', d, 40)
    pal = d[42:42 + n * 3]
    p = 42 + n * 3
    mode = ('opaque', 'additive', 'indexalpha', 'masked')[fmt]
    for i in range(frames):
        group, = struct.unpack_from('<i', d, p)
        p += 4
        count = 1
        if group:
            count, = struct.unpack_from('<i', d, p)
            p += 4 + 4 * count
        for j in range(count):
            _, _, w, h = struct.unpack_from('<iiii', d, p)
            p += 16
            yield 'f%03d' % i + ('_%d' % j if group else ''), w, h, 1, d[p:p + w * h], pal, mode
            p += w * h


def read_bmp(d):
    off, hs, w, h, _, bits, comp = struct.unpack_from('<IIiiHHI', d, 10)
    flip, h = h > 0, abs(h)
    if comp or bits not in (4, 8, 24, 32):
        raise ValueError('bmp bits=%d compression=%d' % (bits, comp))
    s = ((w * bits + 31) // 32) * 4
    rows = [d[off + y * s:off + y * s + (w * bits + 7) // 8] for y in range(h)]
    if bits == 4:
        rows = [bytes(v for b in r for v in (b >> 4, b & 15))[:w] for r in rows]
    data = b''.join(reversed(rows) if flip else rows)
    if bits <= 8:
        n = struct.unpack_from('<I', d, 46)[0] or 1 << bits
        q = d[14 + hs:14 + hs + 4 * n]
        return w, h, 1, data, b''.join(bytes((q[i + 2], q[i + 1], q[i])) for i in range(0, len(q), 4))
    b = bytearray(data)
    k = bits // 8
    b[0::k], b[2::k] = b[2::k], b[0::k]
    if k == 4:                                  # the fourth BMP byte is padding
        del b[3::4]
    return w, h, 3, bytes(b), None


def read_tga(d):
    idlen, cmap, typ, _, cmlen, cmbits = struct.unpack_from('<BBBHHB', d)
    w, h, bits, desc = struct.unpack_from('<HHBB', d, 12)
    k = bits // 8
    p = 18 + idlen
    pal = None
    if cmap:
        q = d[p:p + cmlen * cmbits // 8]
        c = cmbits // 8
        pal = b''.join(bytes((q[i + 2], q[i + 1], q[i])) for i in range(0, len(q), c))
        p += cmlen * c
    if typ in (9, 10, 11):
        out = bytearray()
        while len(out) < w * h * k:
            c = d[p]
            n = (c & 127) + 1
            if c & 128:
                out += d[p + 1:p + 1 + k] * n
                p += 1 + k
            else:
                out += d[p + 1:p + 1 + k * n]
                p += 1 + k * n
        data = bytes(out)
    elif typ in (1, 2, 3):
        data = d[p:p + w * h * k]
    else:
        raise ValueError('tga type %d' % typ)
    if not desc & 0x20:
        data = b''.join(data[y * w * k:(y + 1) * w * k] for y in range(h - 1, -1, -1))
    b = bytearray(data)
    if k >= 3:
        b[0::k], b[2::k] = b[2::k], b[0::k]
    return w, h, k, bytes(b), pal


# --- Measurements -------------------------------------------------------------

def measure(w, h, bpp, px, pal, mode):
    """Cheap numbers for sorting. seam_*: jump across the wrap divided by the usual jump
    between neighbours, so about 1 tiles and well above 1 has a visible seam."""
    if bpp == 1:
        table = [(pal[i] * 299 + pal[i + 1] * 587 + pal[i + 2] * 114) // 1000 for i in range(0, len(pal) - 2, 3)] \
            if pal else list(range(256))
        table += [0] * (256 - len(table))
        g = px.translate(bytes(table))
        colours = len(set(px))
        clear = px.count(255) / len(px) if mode == 'masked' else 0
    else:
        g = bytes((r * 299 + gg * 587 + b * 114) // 1000 for r, gg, b in zip(px[0::bpp], px[1::bpp], px[2::bpp]))
        colours = len(set(zip(*(px[c::bpp] for c in range(bpp)))))
        clear = 1 - sum(px[3::4]) / 255 / (w * h) if bpp == 4 else 0
    n = w * h
    mean = sum(g) / n
    std = (sum(v * v for v in g) / n - mean * mean) ** .5 if n else 0

    def diff(a, b):
        return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))
    step = max(1, h // 64)
    rows = range(0, h, step)
    dx = sum(diff(g[y * w:y * w + w - 1], g[y * w + 1:y * w + w]) for y in rows) / len(rows)
    cols = range(0, w, max(1, w // 64))
    dy = sum(diff(g[x:n - w:w], g[x + w::w]) for x in cols) / len(cols)
    sx = diff(g[0::w], g[w - 1::w]) / (dx + .5)
    sy = diff(g[:w], g[n - w:]) / (dy + .5)
    return colours, round(clear, 3), round(mean, 1), round(std, 1), round((dx + dy) / 2, 2), round(sx, 2), round(sy, 2)


# --- Work ---------------------------------------------------------------------

def kind_of(rel):
    low = rel.replace('\\', '/').lower()
    ext = low.rsplit('.', 1)[-1]
    if ext in ('wad', 'bsp', 'mdl', 'spr'):
        return {'wad': 'wad', 'bsp': 'map', 'mdl': 'model', 'spr': 'sprite'}[ext]
    return 'sky' if '/env/' in low else 'ui'


def job(a):
    root, out, rel = a
    kind = kind_of(rel)
    d = open(os.path.join(root, rel), 'rb').read()
    ext = rel.rsplit('.', 1)[-1].lower()
    rows, errors, used = [], [], set()
    base = os.path.join(out, 'source', kind, *rel.replace('\\', '/').split('/'))
    try:
        if ext in ('bmp', 'tga'):
            w, h, bpp, px, pal = (read_bmp if ext == 'bmp' else read_tga)(d)
            items = [('', w, h, bpp, px, pal, 'alpha' if bpp == 4 else 'opaque')]
        else:
            items = read_wad(d, True) if 'decal' in rel.lower() else {'wad': read_wad, 'bsp': read_bsp, 'mdl': read_mdl, 'spr': read_spr}[ext](d)
        for name, w, h, bpp, px, pal, mode in items:
            if len(px) != w * h * bpp or not px:
                errors.append('%s: %s: bad size %dx%d' % (rel, name, w, h))
                continue
            f = base + '.png' if not name else os.path.join(base, safe(name) + '.png')
            while f.lower() in used:
                f = f[:-4] + '~dup.png'
            used.add(f.lower())
            os.makedirs(os.path.dirname(f), exist_ok=True)
            pal = pal or None
            png_write(f, w, h, bpp, px, pal, b'\xff' * 255 + b'\0' if mode == 'masked' and pal and len(pal) == 768 else None)
            if not png_verify(f, w, h, bpp, px, pal):
                errors.append('%s: %s: PNG does not match the source' % (rel, name))
            digest = hashlib.sha1(struct.pack('<II', w, h) + px + (pal or b'')).hexdigest()[:16]
            rows.append([kind, rel.replace('\\', '/'), name or os.path.basename(rel), w, h, bpp * 8, mode, digest]
                        + list(measure(w, h, bpp, px, pal, mode)) + [os.path.relpath(f, out).replace('\\', '/')])
    except Exception as e:
        errors.append('%s: %s: %s' % (rel, type(e).__name__, e))
    return rows, errors


# --- Contact sheets -------------------------------------------------------------

FONT = {
    '0': '75557', '1': '26227', '2': '71747', '3': '71717', '4': '55711', '5': '74717', '6': '74757', '7': '71222',
    '8': '75757', '9': '75717', 'A': '75755', 'B': '65656', 'C': '74447', 'D': '65556', 'E': '74747', 'F': '74744',
    'G': '74557', 'H': '55755', 'I': '72227', 'J': '11157', 'K': '55655', 'L': '44447', 'M': '57755', 'N': '75555',
    'O': '75557', 'P': '75744', 'Q': '75573', 'R': '75655', 'S': '34216', 'T': '72222', 'U': '55557', 'V': '55552',
    'W': '55775', 'X': '55255', 'Y': '55222', 'Z': '71247', '_': '00007', '-': '00700', '+': '02720', '~': '03600',
    '!': '22202', '{': '32623', '@': '75547', '.': '00002', '#': '57575', '/': '11244'}


def text(buf, stride, x, y, s):
    for c in s.upper():
        for r, bits in enumerate(FONT.get(c, '00000')):
            for b in range(3):
                if int(bits) & (4 >> b):
                    for yy in (0, 1):
                        o = ((y + r * 2 + yy) * stride + x + b * 2) * 3
                        buf[o:o + 6] = b'\xff\xe0\x80' * 2
        x += 8


def load_png(path):
    d = open(path, 'rb').read()
    pos, idat, pal, tr = 8, b'', None, None
    while pos < len(d):
        n, t = struct.unpack_from('>I4s', d, pos)
        body = d[pos + 8:pos + 8 + n]
        if t == b'IHDR':
            w, h, _, ct = struct.unpack_from('>IIBB', body)
        elif t == b'PLTE':
            pal = body
        elif t == b'tRNS':
            tr = body
        elif t == b'IDAT':
            idat += body
        pos += 12 + n
    bpp = {3: 1, 0: 1, 2: 3, 6: 4}[ct]
    raw = zlib.decompress(idat)
    s = w * bpp
    return w, h, bpp, [raw[y * (s + 1) + 1:(y + 1) * (s + 1)] for y in range(h)], pal, tr


def sheet(a):
    path, files, cell, cols = a
    rows = (len(files) + cols - 1) // cols
    ch = cell + 16
    W, H = cols * (cell + 6), rows * ch
    buf = bytearray(b'\x28\x28\x2c' * (W * H))
    for i, (f, label) in enumerate(files):
        w, h, bpp, px, pal, tr = load_png(f)
        k = min(cell / w, cell / h, 4)
        nw, nh = max(1, int(w * k)), max(1, int(h * k))
        if bpp == 1:
            lut = [pal[j:j + 3] if pal else bytes((j // 3,) * 3) for j in range(0, len(pal) if pal else 768, 3)]
            if tr:
                lut[255] = b'\xff\x00\xff'
        xs = [int(x / k) for x in range(nw)]
        x0, y0 = i % cols * (cell + 6), i // cols * ch
        for y in range(nh):
            r = px[int(y / k)]
            line = b''.join([lut[r[x]] for x in xs] if bpp == 1 else [r[x * bpp:x * bpp + 3] for x in xs])
            o = ((y0 + y) * W + x0) * 3
            buf[o:o + nw * 3] = line
        text(buf, W, x0, y0 + cell + 3, label[:(cell + 4) // 8])
    png_write(path, W, H, 3, bytes(buf))


def main():
    root, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    if (out + os.sep).lower().startswith((root + os.sep).lower()):
        sys.exit('The output folder must not be inside the source folder.')
    files = []
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.lower().endswith(('.wad', '.bsp', '.mdl', '.spr', '.bmp', '.tga')):
                files.append(os.path.relpath(os.path.join(dp, f), root))
    files.sort(key=lambda f: -os.path.getsize(os.path.join(root, f)))
    with Pool() as pool:
        res = pool.map(job, [(root, out, f) for f in files], chunksize=1)
        rows = sorted((r for rr, _ in res for r in rr), key=lambda r: (r[0], r[1].lower(), r[2].lower()))
        errors = [e for _, ee in res for e in ee]
        count = Counter(r[7] for r in rows)
        rep = os.path.join(out, 'reports')
        os.makedirs(os.path.join(rep, 'contact'), exist_ok=True)
        with open(os.path.join(rep, 'inventory.csv'), 'w', newline='', encoding='utf-8') as f:
            c = csv.writer(f)
            c.writerow('kind container name width height bits transparency hash colours clear_fraction mean_luma '
                       'std_luma neighbour_step seam_x seam_y file copies'.split())
            c.writerows(r + [count[r[7]]] for r in rows)
        with open(os.path.join(rep, 'unpack_errors.txt'), 'w', encoding='utf-8') as f:
            f.write('\n'.join(errors))
        jobs, seen, groups = [], set(), defaultdict(list)
        for r in rows:
            if r[7] in seen:
                continue
            seen.add(r[7])
            g = r[1].split('/')[-1].split('.')[0].lower() if r[0] == 'wad' else r[0]
            groups[g].append((os.path.join(out, r[15]), r[2].rsplit('.', 1)[0] if r[0] != 'sprite' else
                              os.path.basename(r[1])[:-4] + r[2][1:]))
        for g, fl in groups.items():
            for i in range(0, len(fl), 96):
                jobs.append((os.path.join(rep, 'contact', '%s_%02d.png' % (g, i // 96 + 1)), fl[i:i + 96], 112, 12))
        pool.map(sheet, jobs, chunksize=1)
    print('%d game files, %d images, %d unique, %d problems, %d contact sheets'
          % (len(files), len(rows), len(count), len(errors), len(jobs)))
    for e in errors[:20]:
        print('  ' + e.encode('ascii', 'replace').decode())


if __name__ == '__main__':
    main()

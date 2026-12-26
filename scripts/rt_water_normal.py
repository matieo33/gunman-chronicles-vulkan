"""Make the wave texture of the path tracing renderer: python -I scripts/rt_water_normal.py <file.ktx2>

RayTracedGL1 looks for rt/WaterNormal_n.ktx2 and has flat water without it. The waves are a sum of sines that repeats at the edges, made
here so that nothing has to be taken from another game.
"""
import math, random, struct, sys

N = 256
rnd = random.Random(1999)
waves = []
while len(waves) < 40:
    kx, ky = rnd.randint(-14, 14), rnd.randint(-14, 14)
    k = math.hypot(kx, ky)
    if 1.5 < k <= 14:
        waves.append((kx, ky, rnd.random() * 2 * math.pi, k ** -0.6))   # slope of the wave, not its height
S = [math.sin(2 * math.pi * i / N) for i in range(N)]
C = [math.cos(2 * math.pi * i / N) for i in range(N)]
gx, gy = [0.0] * (N * N), [0.0] * (N * N)
for kx, ky, phase, a in waves:
    k = math.hypot(kx, ky); cp, sp = math.cos(phase), math.sin(phase); ax, ay = a * kx / k, a * ky / k
    for y in range(N):
        for x in range(N):
            t = (kx * x + ky * y) % N
            c = C[t] * cp - S[t] * sp
            gx[y * N + x] += ax * c; gy[y * N + x] += ay * c
rms = math.sqrt(sum(a * a + b * b for a, b in zip(gx, gy)) / (N * N))
f = 0.25 / rms   # mean slope

levels, n = [], N
while True:
    out = bytearray()
    for a, b in zip(gx, gy):
        a *= f; b *= f; l = 127.5 / math.sqrt(a * a + b * b + 1)
        out += bytes((int(127.5 - a * l + .5), int(127.5 - b * l + .5), int(127.5 + l + .5), 255))
    levels.append(bytes(out))
    if n == 1: break
    h = n // 2
    half = lambda g: [(g[2*y*n+2*x] + g[2*y*n+2*x+1] + g[(2*y+1)*n+2*x] + g[(2*y+1)*n+2*x+1]) / 4 for y in range(h) for x in range(h)]
    gx, gy, n = half(gx), half(gy), h

# KTX2 container: VK_FORMAT_R8G8B8A8_UNORM, data format descriptor of four 8-bit channels, smallest level first
dfd = struct.pack('<IHHBBBB4B8B', 0, 2, 24 + 16 * 4, 1, 1, 1, 0, 0, 0, 0, 0, 4, 0, 0, 0, 0, 0, 0, 0)
for i, ch in enumerate((0, 1, 2, 15)):
    dfd += struct.pack('<HBB4BII', i * 8, 7, ch, 0, 0, 0, 0, 0, 255)
dfd = struct.pack('<I', len(dfd) + 4) + dfd
key = b'KTXwriter\0Gunman Chronicles Remake\0'
kvd = struct.pack('<I', len(key)) + key; kvd += b'\0' * (-len(kvd) % 4)
o_dfd = 80 + 24 * len(levels); o_kvd = o_dfd + len(dfd); pos = o_kvd + len(kvd)
pos += -pos % 4
index, body = [None] * len(levels), b'\0' * (pos - o_kvd - len(kvd))
for i in reversed(range(len(levels))):
    index[i] = struct.pack('<QQQ', pos, len(levels[i]), len(levels[i])); body += levels[i]; pos += len(levels[i])
head = b'\xabKTX 20\xbb\r\n\x1a\n' + struct.pack('<9I', 37, 1, N, N, 0, 0, 1, len(levels), 0) + struct.pack('<4IQQ', o_dfd, len(dfd), o_kvd, len(kvd), 0, 0)
with open(sys.argv[1], 'wb') as h: h.write(head + b''.join(index) + dfd + kvd + body)
print('%s: %d bytes' % (sys.argv[1], pos))

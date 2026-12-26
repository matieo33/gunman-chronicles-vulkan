"""Fix the input size of the models and cut them into short consecutive pieces. The converter does this once, at its first start.

Fixed size: the models then no longer work out sizes for every tile. Pieces: one whole tile heats the hotspot of an RX 6650 XT by
33 C before anything can stop it, one piece by far less. The result is the same as that of the whole model.
Reads and writes the few ONNX (protobuf) fields it needs itself, because the onnx package is not installed.
"""
import glob
import os


def number(b, i):
    r = s = 0
    while True:
        c = b[i]
        i += 1
        r |= (c & 127) << s
        s += 7
        if c < 128:
            return r, i


def fields(b):
    """(number, value, raw bytes) of every field of a message."""
    b, i = memoryview(b), 0
    while i < len(b):
        start = i
        k, i = number(b, i)
        if k & 7 == 0:
            v, i = number(b, i)
        else:
            if k & 7 == 2:
                n, i = number(b, i)
            else:
                n = 8 if k & 7 == 1 else 4
            v = b[i:i + n]
            i += n
        yield k >> 3, v, b[start:i]


def enc(n):
    out = bytearray()
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def field(no, data):
    return enc(no << 3 | 2) + enc(len(data)) + bytes(data)


def names(b, no):
    return [bytes(v).decode() for k, v, _ in fields(b) if k == no]


def options(ort, level):
    o = ort.SessionOptions()
    o.graph_optimization_level, o.log_severity_level, o.intra_op_num_threads = level, 3, 1
    return o


def fix(ort, source, target, size):
    o = options(ort, ort.GraphOptimizationLevel.ORT_ENABLE_BASIC)
    for n, v in ('batch_size', 1), ('batch', 1), ('height', size), ('width', size):
        o.add_free_dimension_override_by_name(n, v)
    o.optimized_model_filepath = target
    shape = ort.InferenceSession(source, o, providers=['CPUExecutionProvider']).get_inputs()[0].shape
    if shape != [1, 3, size, size]:
        raise ValueError('%s: the input size could not be fixed: %s' % (source, shape))


def split(ort, path, out, count):
    model = list(fields(open(path, 'rb').read()))
    graph = list(fields(next(v for k, v, _ in model if k == 7)))
    nodes = [(raw, [x for x in names(v, 1) if x], [x for x in names(v, 2) if x]) for k, v, raw in graph if k == 1]
    weights = {names(v, 8)[0]: raw for k, v, raw in graph if k == 5}
    info = {names(v, 1)[0]: v for k, v, _ in graph if k in (11, 12, 13)}
    first = [names(v, 1)[0] for k, v, _ in graph if k == 11 and names(v, 1)[0] not in weights]
    last = [names(v, 1)[0] for k, v, _ in graph if k == 12]
    made, until = dict.fromkeys(first, -1), dict.fromkeys(last, len(nodes))
    for i, (_, ins, outs) in enumerate(nodes):
        made.update(dict.fromkeys(outs, i))
        until.update((n, max(i, until.get(n, -1))) for n in ins if n in made)

    def crossing(c):                                        # made before node c, needed at or after it
        return sorted(n for n in until if made[n] < c <= until[n])
    change, live = [0] * (len(nodes) + 2), []
    for n in until:
        change[made[n] + 1] += 1
        change[until[n] + 1] -= 1
    for d in change[:len(nodes)]:
        live.append(d + (live[-1] if live else 0))
    cuts, step = [0], len(nodes) / count
    for j in range(1, count):                               # near equal parts, where the fewest tensors cross
        near = range(max(int((j - .35) * step), cuts[-1] + 1), int((j + .35) * step))
        cuts.append(min(near, key=lambda c: (live[c], abs(c - j * step))))
    cuts.append(len(nodes))
    head = b''.join(bytes(raw) for k, _, raw in model if k != 7)
    # the file does not say what the tensors at the cuts look like: let the runtime work it out
    need = sorted({n for c in cuts[1:-1] for n in crossing(c)} - set(first) - set(last))
    probe = b''.join(bytes(raw) for _, _, raw in graph) + b''.join(field(12, field(1, n.encode())) for n in need)
    o = options(ort, ort.GraphOptimizationLevel.ORT_DISABLE_ALL)
    for t in ort.InferenceSession(head + field(7, probe), o, providers=['CPUExecutionProvider']).get_outputs():
        if t.name in need:
            if t.type != 'tensor(float)' or not all(isinstance(d, int) for d in t.shape):
                raise ValueError('%s cannot be cut at %s %s %s' % (path, t.name, t.type, t.shape))
            shape = b''.join(field(1, enc(1 << 3) + enc(d)) for d in t.shape)
            info[t.name] = field(1, t.name.encode()) + field(2, field(1, enc(1 << 3) + enc(1) + field(2, shape)))
    for j in range(count):
        part = nodes[cuts[j]:cuts[j + 1]]
        ins = first if j == 0 else crossing(cuts[j])
        outs = last if j == count - 1 else crossing(cuts[j + 1])
        own, used = {n for p in part for n in p[2]}, {n for p in part for n in p[1]}
        g = b''.join(bytes(p[0]) for p in part) + field(2, b'piece') + b''.join(bytes(weights[n]) for n in sorted(used) if n in weights)
        g += b''.join(field(11, info[n]) for n in ins if n in used) + b''.join(field(12, info[n]) for n in outs if n in own)
        with open('%s.%02d.onnx' % (out, j), 'wb') as fh:
            fh.write(head + field(7, g))


def pieces(folder, name, size, count):
    """Files of the pieces in order; makes them when they are not there."""
    out = os.path.join(folder, 'pieces', '%s-%d-%d' % (name, size, count))
    if not os.path.isdir(out):
        import shutil

        import onnxruntime as ort
        shutil.rmtree(out + '.tmp', ignore_errors=True)
        os.makedirs(out + '.tmp')
        whole = os.path.join(out + '.tmp', 'whole')
        fix(ort, os.path.join(folder, name + '.onnx'), whole, size)
        split(ort, whole, os.path.join(out + '.tmp', 'piece'), count)
        os.remove(whole)
        os.rename(out + '.tmp', out)                        # never leaves half a set
    return sorted(glob.glob(os.path.join(glob.escape(out), 'piece.*.onnx')))

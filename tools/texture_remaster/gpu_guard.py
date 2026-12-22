"""Read the AMD GPU sensors and keep model runs cool. Standard library only; it never changes a GPU setting.

    python -I tools/texture_remaster/gpu_guard.py        print the sensors once
"""
import ctypes
import time

EDGE, FAN, LOAD, POWER, HOTSPOT = 8, 14, 19, 23, 27      # ADL_PMLOG_* in AMD's adl_defines.h


class _Info(ctypes.Structure):
    _fields_ = [('size', ctypes.c_int), ('index', ctypes.c_int), ('udid', ctypes.c_char * 256), ('bus', ctypes.c_int),
                ('device', ctypes.c_int), ('function', ctypes.c_int), ('vendor', ctypes.c_int), ('name', ctypes.c_char * 256),
                ('display', ctypes.c_char * 256), ('present', ctypes.c_int), ('exist', ctypes.c_int),
                ('driver', ctypes.c_char * 256), ('driver_ext', ctypes.c_char * 256), ('pnp', ctypes.c_char * 256),
                ('os_index', ctypes.c_int)]


class _Log(ctypes.Structure):
    _fields_ = [('size', ctypes.c_int), ('sensors', (ctypes.c_int * 2) * 256)]


_alloc_type = ctypes.WINFUNCTYPE(ctypes.c_void_p, ctypes.c_int)
_keep = []


@_alloc_type
def _alloc(n):
    b = ctypes.create_string_buffer(n)
    _keep.append(b)
    return ctypes.addressof(b)


class Sensors:
    def __init__(self):
        self.adl = ctypes.WinDLL('atiadlxx.dll')
        self.ctx = ctypes.c_void_p()
        if self.adl.ADL2_Main_Control_Create(_alloc, 1, ctypes.byref(self.ctx)):
            raise OSError('AMD driver library did not start')
        n = ctypes.c_int()
        self.adl.ADL2_Adapter_NumberOfAdapters_Get(self.ctx, ctypes.byref(n))
        info = (_Info * n.value)()
        self.adl.ADL2_Adapter_AdapterInfo_Get(self.ctx, info, ctypes.sizeof(info))
        self.name = None
        for a in info:
            self.index = a.index
            try:
                if self.read()['hotspot'] > 0:
                    self.name = a.name.decode('latin-1')
                    break
            except OSError:
                pass
        if not self.name:
            raise OSError('no GPU reports a hotspot temperature')

    def read(self):
        log = _Log()
        if self.adl.ADL2_New_QueryPMLogData_Get(self.ctx, self.index, ctypes.byref(log)):
            raise OSError('cannot read the GPU sensors')
        s = log.sensors
        return {k: s[i][1] if s[i][0] else -1 for k, i in
                (('hotspot', HOTSPOT), ('edge', EDGE), ('fan', FAN), ('load', LOAD), ('watts', POWER))}


class Guard:
    """Call run() for each small piece of GPU work. It rests after every piece. The rests shrink slowly
    while the hotspot is cool and grow quickly when it is warm. Hot: wait. Too hot: stop the program."""
    COOL, WARM, WAIT, RESUME, STOP = 68, 72, 76, 64, 85
    SHORTEST = .15               # rest at least this share of the time worked

    def __init__(self, rest=3.0):
        self.sensors, self.rest = Sensors(), rest          # no sensor, no GPU work
        self.top = self.pieces = self.waits = 0
        self.longest = self.busy = 0.0
        self.start = time.time()

    def check(self):
        t = self.sensors.read()['hotspot']
        if t <= 0:
            raise SystemExit('GPU GUARD: the temperature cannot be read, stopping')
        self.top = max(self.top, t)
        if t >= self.STOP:
            raise SystemExit('GPU GUARD: hotspot %d C, stopping' % t)
        return t

    def run(self, work):
        t = self.check()
        if t >= self.WAIT:
            self.waits += 1
            while t > self.RESUME:
                time.sleep(1)
                t = self.check()
        a = time.perf_counter()
        r = work()
        d = time.perf_counter() - a
        t = self.check()
        self.pieces += 1
        self.busy += d
        self.longest = max(self.longest, d)
        self.rest = max(self.SHORTEST, self.rest * .985) if t < self.COOL else min(6, self.rest * 1.15) if t > self.WARM else self.rest
        time.sleep(max(.05 * min(1, self.rest), min(d, 1) * self.rest))
        return r

    def report(self):
        return 'GPU hotspot max %d C, now %s, %d pieces, longest %.0f ms, busy %.0f%%, %d waits, rest now %.1fx' % (
            self.top, self.sensors.read(), self.pieces, self.longest * 1000,
            100 * self.busy / max(.001, time.time() - self.start), self.waits, self.rest)


if __name__ == '__main__':
    g = Sensors()
    print(g.name)
    for _ in range(3):
        print(g.read())
        time.sleep(1)

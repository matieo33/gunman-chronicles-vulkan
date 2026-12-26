"""Keep the CPU and the graphics card below the owner's temperature limits while using as much of them as possible.

Graphics card: pacer.py decides before every short piece of work, from sensor readings 20 times a second.
CPU: four times a second the hottest reading of the last two seconds is compared with a target a little below the limit. Cool: the
allowed share of work rises slowly. Warm: it falls quickly. At the limit: only one slow core until things have cooled down.
"""
import collections
import ctypes
import math
import os
import shutil
import threading
import time
from ctypes import wintypes as w

from gpu_guard import Sensors
from pacer import Pacer

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
k32.CreateJobObjectW.restype = w.HANDLE
k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
k32.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
k32.SetProcessAffinityMask.argtypes = [w.HANDLE, ctypes.c_size_t]


class _Extended(ctypes.Structure):          # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
    _fields_ = [('process_time', ctypes.c_int64), ('job_time', ctypes.c_int64), ('flags', w.DWORD), ('min_ws', ctypes.c_size_t),
                ('max_ws', ctypes.c_size_t), ('active', w.DWORD), ('affinity', ctypes.c_size_t), ('priority', w.DWORD),
                ('scheduling', w.DWORD), ('io', ctypes.c_uint64 * 6), ('memory', ctypes.c_size_t * 4)]


class CpuCap:
    """Windows itself limits the worker process to a share of the whole CPU, and closes it together with the converter.

    The share is given as a few steadily working cores. A plain limit makes all cores work in short bursts, and every burst
    drives the temperature up."""

    def __init__(self, process_handle):
        self.job, self.process = k32.CreateJobObjectW(None, None), process_handle
        self.count, self.cores = os.cpu_count() or 4, 0
        x = _Extended(flags=0x2000)                                                     # kill on close
        if not (k32.SetInformationJobObject(self.job, 9, ctypes.byref(x), ctypes.sizeof(x))
                and k32.AssignProcessToJobObject(self.job, process_handle)):
            raise ctypes.WinError(ctypes.get_last_error())

    def set(self, share):
        n = max(1, min(self.count, math.ceil(share * self.count)))
        if n != self.cores:
            order = [*range(0, self.count, 2), *range(1, self.count, 2)]                # one thread per real core first
            k32.SetProcessAffinityMask(self.process, sum(1 << i for i in order[:n]))
            self.cores = n
        x = (w.DWORD * 2)(1 | 4, max(100, min(10000, int(share * 10000))))              # enabled, hard cap
        if not k32.SetInformationJobObject(self.job, 15, x, 8):
            raise ctypes.WinError(ctypes.get_last_error())


class CpuTemperature:
    """The value written by cpu_temperature.ps1, or None when there is no fresh one."""

    def __init__(self, folder):
        self.file = os.path.join(folder, 'cpu_temperature.txt')
        self.script = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cpu_temperature.ps1')

    def start(self):
        if os.path.exists(self.file):
            os.remove(self.file)
        shell = shutil.which('pwsh')
        if not shell:
            return False
        args = '-NoProfile -ExecutionPolicy Bypass -File "%s" -OutFile "%s" -ConverterId %d' % (self.script, self.file, os.getpid())
        f = ctypes.windll.shell32.ShellExecuteW
        f.restype = ctypes.c_ssize_t
        return f(None, 'runas', shell, args, None, 0) > 32          # shows the Windows question; False when it is declined

    def read(self):
        try:
            with open(self.file) as fh:
                stamp, value = fh.read().split()[:2]
            if abs(time.time() - float(stamp) / 1000) < 4 and float(value) > 0:
                return float(value)
        except (OSError, ValueError):
            pass
        return None


def calm_down():
    """The main program itself: low priority and two real cores, because loading a model would otherwise use all of them."""
    n = os.cpu_count() or 4
    k32.SetPriorityClass(w.HANDLE(-1), 0x4000)
    if n > 4:
        k32.SetProcessAffinityMask(w.HANDLE(-1), 0b1111 << (n - 4))


class Part:
    """The allowed share of work of one device."""

    def __init__(self, share, least, resume):
        self.share, self.least, self.resume = share, least, resume      # resume: degrees below the target
        self.held, self.top, self.holds = False, 0, 0
        self.recent = collections.deque(maxlen=8)

    def update(self, readings):
        """readings: (temperature, target, limit) for every sensor of the device."""
        self.recent.append(readings)
        self.top = max(self.top, readings[0][0])
        room = min(g - t for r in self.recent for t, g, _ in r)
        if any(t >= m - 1 for t, _, m in readings):
            self.holds += not self.held
            if not self.held:
                self.share *= .7
            self.held = True
        elif self.held and room > self.resume:
            self.held = False
        if not self.held:
            self.share += min(room, 10) * .0004 if room > 0 else self.share * max(room, -10) * .01
        self.share = min(1.0, max(self.least, self.share))


class Regulator(threading.Thread):
    CAREFUL = .35           # share of the CPU when its temperature is unknown

    def __init__(self, limits, cpu_temperature, cap, use_gpu=True):
        super().__init__(daemon=True)
        self.limits, self.cpu_temperature, self.cap = limits, cpu_temperature, cap
        self.gpu, self.cpu = Pacer(limits['hotspot'], limits['gpu']), Part(.10, .08, 0)
        self.now = {'cpu': None, 'edge': None, 'hotspot': None, 'watts': None}
        self.lock = threading.Lock()
        self.problem = None
        self.sensors = Sensors() if use_gpu else None
        self.quit = threading.Event()

    def step_cpu(self):
        limit = self.limits['cpu']
        t = self.cpu_temperature.read()
        self.now['cpu'] = t
        if t is None:
            self.cpu.share, self.cpu.held = min(self.CAREFUL, self.cpu.share + .001), False
            self.cpu.recent.clear()
        else:
            self.cpu.update([(t, limit - 3, limit)])
        # feeding the graphics card heats the CPU too: longer rests from 2 C below the limit, the longest from 2 C above it
        self.gpu.slow = 0.0 if t is None else min(1.0, max(0.0, (t - limit + 2) / 4))
        # one slow core stays on for saving, or the graphics card would soon wait; nothing far above the limit
        self.cap.set(self.cpu.share if not self.cpu.held else .05 if t < limit + 5 else .01)

    def step_gpu(self):
        r = self.sensors.read()
        if r['hotspot'] <= 0 or r['edge'] <= 0:
            raise OSError('the graphics card stopped reporting its temperature')
        self.now.update(edge=r['edge'], hotspot=r['hotspot'], watts=r['watts'])
        with self.lock:
            self.gpu.update(time.perf_counter(), r['hotspot'], r['edge'])
        if r['hotspot'] >= self.limits['hotspot'] + 6:
            raise OSError('the graphics card reached %d C' % r['hotspot'])

    def run(self):
        bad = turn = 0
        while not self.quit.wait(.05 if self.sensors else .25):
            try:
                if not self.sensors or turn % 5 == 0:
                    self.step_cpu()
                turn += 1
                if self.sensors:
                    self.step_gpu()
                bad = 0
            except OSError as e:                # nothing may keep running without a working sensor
                bad += 1
                if bad >= 10 or 'reached' in str(e):
                    self.problem = str(e)
                    return

    def wait(self, key, stop):
        """Call before every piece of GPU work. False when it is time to stop."""
        while not stop.is_set() and not self.problem:
            cpu, limit = self.now['cpu'], self.limits['cpu']
            with self.lock:
                if (cpu is None or cpu < limit + 5) and self.gpu.may_start(time.perf_counter(), key):
                    return True
            time.sleep(.003)
        return False

    def did(self, key, start):
        with self.lock:
            self.gpu.did(key, start, time.perf_counter())

    def share(self):
        with self.lock:
            return self.gpu.share(time.perf_counter())

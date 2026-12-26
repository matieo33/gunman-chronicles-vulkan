#!/usr/bin/env python3
"""Run the game on an invisible Windows desktop and take repeatable 1920x1080 screenshots. See docs/development/VISUAL_TESTING.md.

    python -I tools/visual_test/vtest.py shoot --run <staged folder> --out <folder> [--loc a,b] [--variants a,b]
    python -I tools/visual_test/vtest.py compare <folder> <left variant> <right variant>
    python -I tools/visual_test/vtest.py temp

The game gets its own desktop (CreateDesktop), so it cannot take the focus, the keyboard or the mouse of the desktop in use.
It is held at 20 fps and stopped when the GPU hotspot reaches the limit. Never point --run at run/.
"""
import argparse, ctypes, json, os, re, struct, sys, time
from ctypes import wintypes as w

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
FPS = 20   # the engine's own lower limit (MIN_FPS): fps_max below 20 has no effect
WIDTH, HEIGHT = 1920, 1080
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
u32 = ctypes.WinDLL('user32', use_last_error=True)

# ---------------------------------------------------------------- GPU sensors (AMD)
class Gpu:
    """Edge and hotspot temperature, load, clock and power through the AMD driver's atiadlxx.dll."""
    EDGE, HOTSPOT, LOAD, CLOCK, POWER = 8, 27, 19, 1, 23

    def __init__(self):
        self.ok = False
        try:
            self.dll = ctypes.CDLL('atiadlxx.dll')
        except OSError:
            return
        self.alloc_t = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_int)
        self.buffers = []
        def alloc(n):
            b = ctypes.create_string_buffer(n)
            self.buffers.append(b)
            return ctypes.addressof(b)
        self.alloc = self.alloc_t(alloc)
        self.ctx = ctypes.c_void_p()
        if self.dll.ADL2_Main_Control_Create(self.alloc, 1, ctypes.byref(self.ctx)) != 0:
            return
        for i in range(8):
            self.adapter = i
            if self.read().get('hotspot'):
                self.ok = True
                return

    def read(self):
        class Out(ctypes.Structure):
            _fields_ = [('size', ctypes.c_int), ('s', (ctypes.c_int * 2) * 256)]
        o = Out(); o.size = ctypes.sizeof(o)
        if self.dll.ADL2_New_QueryPMLogData_Get(self.ctx, self.adapter, ctypes.byref(o)) != 0:
            return {}
        g = lambda i: o.s[i][1] if o.s[i][0] else None
        return {'hotspot': g(self.HOTSPOT), 'edge': g(self.EDGE), 'load': g(self.LOAD), 'clock': g(self.CLOCK), 'power': g(self.POWER)}

# ---------------------------------------------------------------- process on its own desktop
class STARTUPINFO(ctypes.Structure):
    _fields_ = [('cb', w.DWORD), ('r', w.LPWSTR), ('desktop', w.LPWSTR), ('title', w.LPWSTR), ('x', w.DWORD), ('y', w.DWORD), ('cx', w.DWORD),
                ('cy', w.DWORD), ('ccx', w.DWORD), ('ccy', w.DWORD), ('fill', w.DWORD), ('flags', w.DWORD), ('show', w.WORD), ('cbr', w.WORD),
                ('r2', ctypes.c_void_p), ('i', w.HANDLE), ('o', w.HANDLE), ('e', w.HANDLE)]
class PROCINFO(ctypes.Structure):
    _fields_ = [('process', w.HANDLE), ('thread', w.HANDLE), ('pid', w.DWORD), ('tid', w.DWORD)]
class JOBLIMIT(ctypes.Structure):
    _fields_ = [('pt', ctypes.c_int64), ('jt', ctypes.c_int64), ('flags', w.DWORD), ('mn', ctypes.c_size_t), ('mx', ctypes.c_size_t), ('ap', w.DWORD),
                ('af', ctypes.c_size_t), ('pc', w.DWORD), ('sc', w.DWORD), ('io', ctypes.c_uint64 * 6), ('m', ctypes.c_size_t * 4)]

u32.CreateDesktopW.restype = w.HANDLE
u32.CreateDesktopW.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p, w.DWORD, w.DWORD, ctypes.c_void_p]
u32.CloseDesktop.argtypes = [w.HANDLE]
u32.GetForegroundWindow.restype = w.HWND
u32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
k32.CreateJobObjectW.restype = w.HANDLE
k32.CreateProcessW.argtypes = [w.LPCWSTR, w.LPWSTR, ctypes.c_void_p, ctypes.c_void_p, w.BOOL, w.DWORD, ctypes.c_void_p, w.LPCWSTR, ctypes.c_void_p, ctypes.c_void_p]
k32.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
for f in (k32.AssignProcessToJobObject, k32.TerminateJobObject):
    f.argtypes = [w.HANDLE, w.HANDLE if f is k32.AssignProcessToJobObject else w.UINT]
k32.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
k32.ResumeThread.argtypes = k32.CloseHandle.argtypes = [w.HANDLE]
k32.GetExitCodeProcess.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]

def clip_rect():
    r = w.RECT(); u32.GetClipCursor(ctypes.byref(r)); return r.left, r.top, r.right, r.bottom

def foreground_pid():
    pid = w.DWORD(); u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(pid)); return pid.value

def run_hidden(args, cwd, env, timeout, limit, visible=False):
    """Run a program on a desktop nobody sees. Watches temperature, focus and the mouse; returns a report."""
    gpu = Gpu()
    if not gpu.ok:
        print('WARNING: no GPU temperature available; relying on the 20 fps limit only')
    elif gpu.read()['hotspot'] >= limit - 10:
        raise SystemExit('GPU hotspot is already at %d C, not starting' % gpu.read()['hotspot'])
    name = 'gunman_visual_test'
    desk = None if visible else u32.CreateDesktopW(name, None, None, 0, 0x10000000, None)
    if not visible and not desk:
        raise ctypes.WinError(ctypes.get_last_error())
    job = k32.CreateJobObjectW(None, None)
    lim = JOBLIMIT(); lim.flags = 0x2000   # the game dies with this script
    k32.SetInformationJobObject(job, 9, ctypes.byref(lim), ctypes.sizeof(lim))
    si = STARTUPINFO(); si.cb = ctypes.sizeof(si)
    if not visible: si.desktop = 'WinSta0\\' + name
    pi = PROCINFO()
    import subprocess
    cmd = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
    block = ctypes.create_unicode_buffer(''.join('%s=%s\0' % kv for kv in sorted({**os.environ, **env}.items(), key=lambda x: x[0].upper())) + '\0')
    # suspended until it is in the job; Unicode environment; below normal priority, so that other programs come first
    if not k32.CreateProcessW(args[0], cmd, None, None, False, 0x4 | 0x400 | 0x4000, block, cwd, ctypes.byref(si), ctypes.byref(pi)):
        raise ctypes.WinError(ctypes.get_last_error())
    k32.AssignProcessToJobObject(job, pi.process)
    k32.ResumeThread(pi.thread)
    rep = {'max_hotspot': 0, 'max_power': 0, 'max_load': 0, 'focus_stolen': 0, 'mouse_clipped': 0, 'stopped': None}
    clip0, t0 = clip_rect(), time.time()
    while k32.WaitForSingleObject(pi.process, 250) != 0:
        if gpu.ok:
            s = gpu.read()
            for k in ('hotspot', 'power', 'load'):
                rep['max_' + k] = max(rep['max_' + k], s.get(k) or 0)
            if (s.get('hotspot') or 0) >= limit: rep['stopped'] = 'GPU hotspot reached %d C' % s['hotspot']
        rep['focus_stolen'] += foreground_pid() == pi.pid
        rep['mouse_clipped'] += clip_rect() != clip0 and foreground_pid() == pi.pid
        if time.time() - t0 > timeout: rep['stopped'] = 'timeout after %d s' % timeout
        if rep['stopped']:
            k32.TerminateJobObject(job, 1); k32.WaitForSingleObject(pi.process, 5000); break
    code = w.DWORD(); k32.GetExitCodeProcess(pi.process, ctypes.byref(code))
    rep['exit_code'], rep['seconds'] = code.value, round(time.time() - t0, 1)
    for h in (pi.thread, pi.process, job): k32.CloseHandle(h)
    if desk: u32.CloseDesktop(desk)
    return rep

# ---------------------------------------------------------------- viewpoints
def bsp_entities(path):
    with open(path, 'rb') as f: d = f.read()
    ofs, size = struct.unpack_from('<ii', d, 4)
    return d[ofs:ofs + size].split(b'\0')[0].decode('latin-1')

def place_camera(text, pos, pitch, yaw, without=()):
    """Entity script with the player start at the camera, without what would move the view or cover the screen."""
    drop = {'info_player_start', 'info_player_coop', 'info_player_deathmatch', 'trigger_camera', 'env_fade', 'game_text', 'trigger_changelevel',
            'trigger_hurt', 'env_message', 'player_loadsaved', 'player_weaponstrip', 'env_shake', *without}
    out = []
    for m in re.finditer(r'\{[^}]*\}', text):
        c = re.search(r'"classname"\s+"([^"]*)"', m.group(0))
        if not c or c.group(1) not in drop: out.append(m.group(0))
    out.append('{\n"classname" "info_player_start"\n"origin" "%g %g %g"\n"angles" "%g %g 0"\n}' % (pos[0], pos[1], pos[2] - 28, pitch, yaw))
    return '\n'.join(out) + '\n'

def blank_hud(game, rw):
    """Point every HUD sprite at a fully transparent one. The game has no cvar that hides the HUD."""
    d = os.path.join(rw, 'sprites'); os.makedirs(d, exist_ok=True)
    # version 2, facing the camera, alpha test: palette index 255 is transparent
    names = ['vt_blank.spr'] + [f for f in os.listdir(os.path.join(game, 'rewolf', 'sprites')) if re.match(r'(hud|\d+hud).*\.spr$', f, re.I)]
    for n in names:
      with open(os.path.join(d, n), 'wb') as f:
        f.write(b'IDSP' + struct.pack('<iiifiiifi', 2, 2, 3, 181.0, 256, 256, 1, 0.0, 0) + struct.pack('<h', 256) + b'\0' * 768
                + struct.pack('<iiiii', 0, -128, 128, 256, 256) + b'\xff' * 65536)
    with open(os.path.join(game, 'rewolf', 'sprites', 'hud.txt'), encoding='latin-1') as f: lines = f.read().splitlines()
    out = []
    for l in lines:
        t = l.split()
        if len(t) >= 7 and not l.lstrip().startswith('//'): t[2] = 'vt_blank'; t[3] = t[4] = '0'; l = ' '.join(t)
        out.append(l)
    with open(os.path.join(d, 'hud.txt'), 'w', encoding='latin-1', newline='\n') as f: f.write('\n'.join(out) + '\n')

    # the metal frame around it is a VGUI picture; its alpha is inverted when loaded
    v = os.path.join(rw, 'gfx', 'vgui'); os.makedirs(v, exist_ok=True)
    for n in ('640_metalhud', '640_metalhud_small', '640_temperature'):
        with open(os.path.join(v, n + '.tga'), 'wb') as f:
            f.write(struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0, 256, 128, 32, 8) + b'\0\0\0\0' * (256 * 128))

def find_map(game, name):
    for f in os.listdir(os.path.join(game, 'rewolf', 'maps')):
        if f.lower() == name.lower() + '.bsp': return os.path.join(game, 'rewolf', 'maps', f)
    raise SystemExit('no map ' + name)

def shoot(a):
    run = os.path.abspath(a.run)
    if os.path.normcase(run) == os.path.normcase(os.path.join(ROOT, 'run')): raise SystemExit('refusing to use run/: it holds saves and settings')
    game, out = os.path.abspath(a.game), os.path.abspath(a.out)
    with open(a.locations) as f: conf = json.load(f)
    locs = [l for l in conf['locations'] if not a.loc or l['id'] in a.loc.split(',')]
    variants = a.variants.split(',')
    for v in variants:
        if v not in conf['variants']: raise SystemExit('unknown variant ' + v)
    rw = os.path.join(run, 'rewolf')
    shots = os.path.join(rw, 'vt'); os.makedirs(shots, exist_ok=True); os.makedirs(os.path.join(rw, 'maps'), exist_ok=True)
    for f in os.listdir(shots): os.remove(os.path.join(shots, f))
    blank_hud(game, rw)
    # one map holds one player start, so spots on the same map need separate runs
    rounds = []
    for l in locs:
        for r in rounds:
            if l['map'] not in [x['map'] for x in r]: r.append(l); break
        else: rounds.append([l])
    failed = False
    for r in rounds:
        cfg = ['fps_max %d' % FPS, 'gl_vsync 0', 'showpause 0', 'crosshair 0', 'r_drawviewmodel 0', 'cl_showfps 0', 'con_notifytime 0', 'scr_drawversion 0', 'hud_saytext_time 0', 'scr_centertime 0', 'host_framerate %g' % (1 / FPS), 'name player', 'sv_cheats 1']
        for l in r:
            ent = os.path.join(rw, 'maps', os.path.splitext(os.path.basename(find_map(game, l['map'])))[0] + '.ent')
            with open(ent, 'w', encoding='latin-1', newline='\n') as f: f.write(place_camera(bsp_entities(find_map(game, l['map'])), l['pos'], l['pitch'], l['yaw'], l.get('without', ())))
            # no gravity until noclip, or the player falls a little, by an amount that depends on the loading time (maps reset sv_gravity).
            # noclip keeps the eye where it is put. The game is paused for the pictures: water, sprites and monsters stand still
            cfg += ['map ' + l['map'], 'sv_gravity 0', 'wait 5', 'noclip', 'god', 'notarget', 'wait %d' % l.get('settle', 50)] + l.get('commands', []) + ['pause', 'wait 3', 'clear']
            for v in variants:
                # r_adapt off and on starts the eye adaptation afresh, so the previous picture has no influence
                cfg += conf['variants'][v] + ['r_adapt 0', 'wait 3', 'r_adapt %d' % ('r_adapt 0' not in conf['variants'][v]), 'wait %d' % a.wait, 'clear', 'wait 2', 'screenshot vt/%s__%s.png' % (l['id'], v), 'wait 3']
            cfg += ['pause', 'wait 2']
        # two pictures 50 frames apart measure the real frame rate
        cfg += ['screenshot vt/fps__a.bmp', 'wait 50', 'screenshot vt/fps__b.bmp', 'wait 2', 'quit']
        # the console buffer is small: chain short files
        parts, cur = [], []
        for c in cfg:
            cur.append(c)
            if len(cur) >= 60 and c == 'wait 3': parts.append(cur); cur = []
        parts.append(cur)
        for i, p in enumerate(parts):
            with open(os.path.join(rw, 'vt%d.cfg' % i), 'w', newline='\n') as f:
                f.write('\n'.join(p + (['exec vt%d.cfg' % (i + 1)] if i + 1 < len(parts) else [])) + '\n')
        args = [os.path.join(run, 'xash3d.exe'), '-rodir', game, '-game', 'rewolf', '-ref', a.ref, '-windowed', '-width', str(WIDTH), '-height', str(HEIGHT),
                '-console', '-dev', '2', '-log', '-nosound', '-noenginemouse', '-nojoy', '-nointro', '-noip', '-noip6'] + a.args.split() + ['+exec', 'vt0.cfg']
        # in --visible mode the window opens without becoming the active one
        rep = run_hidden(args, run, {'SDL_WINDOW_NO_ACTIVATION_WHEN_SHOWN': '1', 'SDL_VIDEO_WINDOW_POS': '0,0'}, a.timeout, a.limit, a.visible)
        t = [os.path.join(shots, 'fps__%s.bmp' % x) for x in 'ab']
        if all(map(os.path.exists, t)):
            rep['fps'] = round(50 / (os.path.getmtime(t[1]) - os.path.getmtime(t[0])), 2)
            for x in t: os.remove(x)
        rep['locations'] = [l['id'] for l in r]
        print(json.dumps(rep))
        failed |= bool(rep['stopped'] or rep['exit_code'])
    made = {}
    for f in sorted(os.listdir(shots)):
        loc, v = os.path.splitext(f)[0].split('__')
        l = next(x for x in locs if x['id'] == loc)
        src = os.path.join(shots, f)
        with open(src, 'rb') as h: size = struct.unpack('>II', h.read(24)[16:24])
        if size != (WIDTH, HEIGHT): print('WRONG SIZE %s: %dx%d' % (f, *size)); failed = True
        made[f] = os.path.getmtime(src)
        d = os.path.join(out, l['map'], loc); os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, v + '.png')
        if os.path.exists(dst) and not a.overwrite: print('kept existing ' + dst); continue
        os.replace(src, dst)
    want = len(locs) * len(variants)
    print('%d of %d screenshots' % (len(made), want))
    sys.exit(1 if failed or len(made) != want else 0)

def compare(a):
    from PIL import Image, ImageDraw, ImageFont
    n = 0
    for dirpath, _, files in os.walk(a.folder):
        if a.left + '.png' in files and a.right + '.png' in files:
            l, r = (Image.open(os.path.join(dirpath, v + '.png')).convert('RGB') for v in (a.left, a.right))
            font = ImageFont.load_default(28)
            side = Image.new('RGB', (l.width * 2 + 8, l.height), 'white')
            side.paste(l, (0, 0)); side.paste(r, (l.width + 8, 0))
            d = ImageDraw.Draw(side)
            for x, t in ((0, a.left), (l.width + 8, a.right)):
                d.rectangle((x, 0, x + d.textlength(t, font=font) + 24, 44), fill='black'); d.text((x + 12, 6), t, font=font, fill='white')
            side.save(os.path.join(dirpath, 'compare_%s_%s.png' % (a.left, a.right))); n += 1
    print('%d comparisons' % n)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    q = s.add_parser('shoot')
    q.add_argument('--run', required=True); q.add_argument('--out', required=True)
    q.add_argument('--game', default=os.path.join(ROOT, 'gamedata'))
    q.add_argument('--locations', default=os.path.join(HERE, 'locations.json'))
    q.add_argument('--loc', default=''); q.add_argument('--variants', default='original')
    q.add_argument('--ref', default='vk'); q.add_argument('--args', default='', help='more engine options, for example "-vkvalidate"')
    q.add_argument('--wait', type=int, default=60, help='frames before each screenshot, for the eye adaptation')
    q.add_argument('--limit', type=int, default=85, help='stop at this GPU hotspot temperature')
    q.add_argument('--timeout', type=int, default=300); q.add_argument('--overwrite', action='store_true')
    q.add_argument('--visible', action='store_true', help='open the window on the normal desktop, without focus, to watch')
    q.set_defaults(f=shoot)
    q = s.add_parser('compare'); q.add_argument('folder'); q.add_argument('left'); q.add_argument('right'); q.set_defaults(f=compare)
    q = s.add_parser('temp'); q.set_defaults(f=lambda a: print(Gpu().read()))
    a = p.parse_args(); a.f(a)

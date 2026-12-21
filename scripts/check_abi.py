#!/usr/bin/env python3
"""Compare the structs shared by the engine and the game DLLs, as compiled for x64.

    python -I scripts/check_abi.py <engine dir>        (needs cl.exe on PATH; scripts/test.ps1 sets that up)

Both sides have their own copy of these headers. A field at a different offset corrupts memory silently. The engine
may append fields to a struct the game never allocates or strides over; anything else is an error.
"""
import os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAME = os.path.join(ROOT, 'src', 'game')

GAME_TU = '''#include "extdll.h"
#include "util.h"
#include "wrect.h"
typedef int (*pfnUserMsgHook)(const char *pszName, int iSize, void *pbuf);
#include "usercmd.h"
#include "entity_state.h"
#include "weaponinfo.h"
#include "pm_defs.h"
#include "event_args.h"
#include "cl_entity.h"
#include "ref_params.h"
#include "r_efx.h"
#include "cdll_int.h"
'''
ENGINE_TU = '''#include "const.h"
#include "xash3d_types.h"
#include "com_model.h"
#include "q_client.h"
#include "progdefs.h"
#include "edict.h"
#include "eiface.h"
#include "entity_state.h"
#include "weaponinfo.h"
#include "pmove.h"
#include "pm_defs.h"
#include "event_args.h"
#include "cdll_int.h"
#include "cl_entity.h"
#include "ref_params.h"
#include "r_efx.h"
'''
SAME_SIZE = ['entvars_s', 'edict_s', 'KeyValueData_s', 'saverestore_s', 'entity_state_s', 'clientdata_s', 'weapon_data_s',
             'usercmd_s', 'physent_s', 'pmtrace_s', 'event_args_s', 'cl_entity_s', 'client_data_s',
             'client_sprite_s', 'customization_s', 'tempent_s', 'beam_s', 'cvar_s']
MAY_GROW = ['playermove_s', 'enginefuncs_s', 'cl_enginefuncs_s', 'efx_api_s', 'ref_params_s']

def layouts(name, text, includes, extra, tmp):
    src = os.path.join(tmp, name + '.cpp')
    with open(src, 'w') as f: f.write(text)
    r = subprocess.run(['cl', '/nologo', '/c', '/w', '/Fo' + os.path.join(tmp, name + '.obj'), src, '/d1reportAllClassLayout']
                       + ['/I' + i for i in includes] + extra, capture_output=True)
    out = (r.stdout + r.stderr).decode('ascii', 'replace').replace('\ufffd', '?').replace('\r\n', '\n')
    if r.returncode:
        print('\n'.join(l for l in out.split('\n') if re.search(r'error C\d+', l))[:2000])
        sys.exit('ABI CHECK FAILED: %s headers do not compile' % name)
    res = {}
    for m in re.finditer(r'^class (\S+)\s+size\((\d+)\):\n(.*?)\n\t\+---\n(?=\n|\Z)', out, re.S | re.M):
        fields = {}
        for off, field in re.findall(r'^\s*(\d+)\t\|\s(.*\S)', m[3], re.M):
            fields.setdefault(field.split()[-1], int(off))
        res[m[1]] = (int(m[2]), fields)
    return res

def main():
    engine = sys.argv[1]
    e = lambda *p: os.path.join(engine, *p)
    g = lambda *p: os.path.join(GAME, *p)
    with tempfile.TemporaryDirectory() as tmp:
        game = layouts('game', GAME_TU, [g('engine'), g('common'), g('pm_shared'), g('dlls'), g('cl_dll')],
                       ['/DWIN32', '/D_WINDOWS', '/DQUIVER', '/DVOXEL', '/DQUAKE2', '/DVALVE_DLL', '/permissive',
                        '/FI' + os.path.join(ROOT, 'src', 'compat', 'gunman64_compat.h')], tmp)
        eng = layouts('engine', ENGINE_TU, [e('common'), e('public'), e('engine'), e('pm_shared'), e('filesystem'),
                                            e('3rdparty', 'library_suffix', 'include')], [], tmp)
    bad = 0
    for name in SAME_SIZE + MAY_GROW:
        if name not in game or name not in eng:
            print('%-18s NOT FOUND in the %s headers' % (name, 'game' if name not in game else 'engine')); bad += 1
            continue
        (gs, gf), (es, ef) = game[name], eng[name]
        moved = ['%s: game %d, engine %d' % (f, o, ef[f]) for f, o in gf.items() if f in ef and ef[f] != o]
        shared = sum(f in ef for f in gf)
        ok = not moved and shared and (gs == es or (name in MAY_GROW and gs < es))
        print('%-18s %-4s game %5d, engine %5d bytes, %d fields matched' % (name, 'ok' if ok else 'BAD', gs, es, shared))
        for m in moved: print('    ' + m)
        bad += not ok
    sys.exit('ABI CHECK FAILED: %d structs' % bad if bad else 0)

main()

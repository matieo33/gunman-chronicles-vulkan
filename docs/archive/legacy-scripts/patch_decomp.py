"""Make a patched COPY of the decomp tree that modern MSVC/GCC accept.
Usage: python -I patch_decomp.py <decomp_root> <out_dir>
Original tree is never modified. Fixes:
  * SetThink/SetTouch/SetUse/SetBlocked/SetMoveDone(Fn)  ->  (&CurrentClass::Fn)   (VC6 allowed the bare name)
  * HasWeapon( ... ) declared without a return type -> int
  * MAKE_STRING truncated pointers to int -> gc_MakeString() (int32 fast path, ALLOC_STRING fallback)
"""
import os, re, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
if os.path.exists(dst): shutil.rmtree(dst)
for d in ("dlls", "cl_dll", "engine", "common", "pm_shared", "utils"):
    s = os.path.join(src, d)
    if os.path.isdir(s):
        shutil.copytree(s, os.path.join(dst, d), ignore=shutil.ignore_patterns("*.obj", "*.pch"))
SET = r"Set(Think|Touch|Use|Blocked|MoveDone)"
bare = re.compile(r"\b" + SET + r"\s*\(\s*([A-Za-z_]\w*)\s*\)")
qual = re.compile(r"\b" + SET + r"\s*\(\s*([A-Za-z_]\w*)\s*::\s*([A-Za-z_]\w*)\s*\)")
func_def = re.compile(r"^[A-Za-z_][\w \t\*&:<>~,]*?\b([A-Za-z_]\w*)\s*::\s*~?\w+\s*\(")
cls_def = re.compile(r"^\s*(?:class|struct)\s+(?:\w+\s+)?([A-Za-z_]\w*)\s*(?::[^;{]*)?(\{.*)?$")
fixed = left = 0
for root, _, files in os.walk(os.path.join(dst, "dlls")):
    for fn in files:
        if not fn.lower().endswith((".cpp", ".h")): continue
        p = os.path.join(root, fn)
        txt = open(p, encoding="latin-1", newline="").read()
        out, cur, in_cls = [], None, None
        for line in txt.split("\n"):
            code = line.rstrip("\r")
            if code.startswith("#define"):
                out.append(line); continue
            m = cls_def.match(code)
            if m and not code.rstrip().endswith(";"): in_cls = m.group(1); cur = in_cls
            elif code.startswith("};"): in_cls = None; cur = None
            elif not in_cls:
                m = func_def.match(code)
                if m and not code.rstrip().endswith(";"): cur = m.group(1)
            def rb(mm):
                global fixed, left
                name = mm.group(2)
                if name in ("NULL",) or cur is None:
                    if name != "NULL": left += 1; print("UNRESOLVED", p, name)
                    return mm.group(0)
                fixed += 1
                return "Set%s(&%s::%s)" % (mm.group(1), cur, name)
            line = qual.sub(lambda mm: "Set%s(&%s::%s)" % mm.groups(), line)
            line = bare.sub(rb, line)
            out.append(line)
        txt2 = "\n".join(out)
        if fn == "weapons.h":
            txt2 = re.sub(r"^(\s*)HasWeapon\(", r"\1int HasWeapon(", txt2, flags=re.M)
        if txt2 != txt: open(p, "w", encoding="latin-1", newline="").write(txt2)
# 64-bit string_t: MAKE_STRING did ((int)str - (int)STRING(0)), truncating pointers. The 64-bit engine keeps its string
# pool on the heap (not near the DLL on Windows), so offsets can exceed 32 bits. Same approach as the engine's SV_MakeString:
# use the pointer difference when it fits in int32, otherwise ask the engine to allocate the string (ALLOC_STRING).
up = os.path.join(dst, "dlls", "util.h")
t = open(up, encoding="latin-1", newline="").read()
t2, n = re.subn(r"^#define\s+MAKE_STRING\(str\)[^\r\n]*", "int gc_MakeString(const char *s);\r\n#define MAKE_STRING(str)\tgc_MakeString(str)", t, count=1, flags=re.M)
assert n == 1, "MAKE_STRING define not found in dlls/util.h"
open(up, "w", encoding="latin-1", newline="").write(t2)
uc = os.path.join(dst, "dlls", "util.cpp")
t = open(uc, encoding="latin-1", newline="").read()
t += """

// ---- 64-bit port (patch_decomp.py): pointer-safe MAKE_STRING ----
#include <limits.h>
int gc_MakeString(const char *s)
{
	long long d = (long long)(s - STRING(0));
	if (d > INT_MAX || d < INT_MIN)
		return ALLOC_STRING(s);   // engine copies it into its string pool and returns a valid offset
	return (int)d;
}
"""
open(uc, "w", encoding="latin-1", newline="").write(t)
# x86 inline asm in common/mathlib.h cannot compile for x64: use the portable branch.
mp = os.path.join(dst, "common", "mathlib.h")
t = open(mp, encoding="latin-1", newline="").read()
t = t.replace("#ifdef _WIN32", "#if defined(_WIN32) && !defined(_WIN64)", 1)
open(mp, "w", encoding="latin-1", newline="").write(t)
# Client-side fixes (modern Windows SDK / C++ rules)
def edit(rel, pairs, regex=False):
    fp = os.path.join(dst, rel)
    if not os.path.exists(fp): return
    t = open(fp, encoding="latin-1", newline="").read()
    for a, b in pairs:
        t = re.sub(a, b, t) if regex else t.replace(a, b)
    open(fp, "w", encoding="latin-1", newline="").write(t)
# HSPRITE clashes with DECLARE_HANDLE(HSPRITE) in the Windows SDK's minwindef.h
for d in ("cl_dll", "engine", "common"):
    for root, _, files in os.walk(os.path.join(dst, d)):
        for fn in files:
            if fn.lower().endswith((".cpp", ".h", ".c")):
                fp = os.path.join(root, fn)
                t = open(fp, encoding="latin-1", newline="").read()
                t2 = re.sub(r"\bHSPRITE\b", "HSPRITE_GC", t)
                if t2 != t: open(fp, "w", encoding="latin-1", newline="").write(t2)
edit("cl_dll/hl/hl_baseentity.cpp", [("EHANDLE :: operator int ( ) { }", "EHANDLE :: operator int ( ) { return 0; }"),
                                     ("EHANDLE :: operator CBaseEntity *() { }", "EHANDLE :: operator CBaseEntity *() { return 0; }")])
edit("cl_dll/hud_redraw.cpp", [("static m_flShotTime = 0;", "static int m_flShotTime = 0;")])
# Node graphs (maps/graphs/*.nod) are raw memory dumps of CGraph/CNode/CLink, which contain pointers, so the 32-bit files the
# original game ships cannot be read by a 64-bit build (shifted fields -> garbage counts -> crash in FindNearestNode).
# 1) give 64-bit graphs their own version number so the existing version check rejects the 32-bit files (the game then rebuilds
#    the graph itself and saves it next to the engine's writable folder), 2) make any failed load leave a clean, empty graph.
edit("dlls/nodes.h", [(r"(#define\s+GRAPH_VERSION\s+)\(int\)16", r"\1(int)(16 + 0x6400)")], regex=True)
edit("dlls/nodes.cpp", [(r"ShortFile:(\r?\n)NoMemory:(\r?\n)\tFREE_FILE\(aMemFile\);",
                         r"ShortFile:\1NoMemory:\2\tFREE_FILE(aMemFile);\2\tInitGraph();  // 64-bit port: drop any half-loaded state")], regex=True)
_n = open(os.path.join(dst, "dlls", "nodes.cpp"), encoding="latin-1").read()
_h = open(os.path.join(dst, "dlls", "nodes.h"), encoding="latin-1").read()
assert "InitGraph();  // 64-bit port" in _n and "16 + 0x6400" in _h, "node graph patch did not apply"
# Save/restore function pointers: the SDK declares the engine callbacks with `unsigned long`, which is 32-bit on Win64 (LLP64),
# and reads/writes FIELD_FUNCTION through `int *`. Every function pointer was truncated to its low 32 bits (crash on restore).
edit("engine/eiface.h", [(r"unsigned long\s*\(\*pfnFunctionFromName\)", "void *(*pfnFunctionFromName)"),
                         (r"\(\*pfnNameForFunction\)(\s*)\(\s*unsigned long function\s*\)", r"(*pfnNameForFunction)\1( void *function )")], regex=True)
# the client-side stub assigned to g_engfuncs.pfnNameForFunction must match the new signature (hl_weapons.cpp)
edit("cl_dll/com_weapons.cpp", [(r"stub_NameForFunction(\s*)\(\s*unsigned long function\s*\)", r"stub_NameForFunction\1( void *function )")], regex=True)
edit("cl_dll/com_weapons.h", [(r"stub_NameForFunction(\s*)\(\s*unsigned long function\s*\)", r"stub_NameForFunction\1( void *function )")], regex=True)
# Save/restore of ARRAYS of entity pointers (FIELD_CLASSPTR / FIELD_EVARS / FIELD_EDICT, e.g. CBasePlayer::m_rgpPlayerItems): the save file stores a 4-byte entity index per element
# (gSizes), but the in-memory elements are 8-byte pointers on Win64. The restore code advanced the OUTPUT pointer by gSizes too, so array elements overlapped (player weapon list
# corrupted after a load / level change -> crash in GetWeaponData). DataEmpty/memset also only looked at half of such arrays. Input stride stays 4 (file format).
def _fix_saverestore():
    fp = os.path.join(dst, "dlls", "util.cpp")
    t = open(fp, encoding="latin-1", newline="").read()
    nl_ = "\r\n" if "\r\n" in t else "\n"
    t = t.replace("\r\n", "\n")
    helper = ("// gc: in-memory element size/stride of a saved field (the file stores 4-byte entity indices, memory holds real pointers)\n"
              "static int gcMemSize( int type )\n{\n"
              "\tswitch( type )\n\t{\n"
              "\tcase FIELD_CLASSPTR: return sizeof( CBaseEntity * );\n"
              "\tcase FIELD_EVARS: return sizeof( entvars_t * );\n"
              "\tcase FIELD_EDICT: return sizeof( edict_t * );\n"
              "\tcase FIELD_EHANDLE: return sizeof( EHANDLE );\n"
              "\tdefault: return gSizes[type];\n\t}\n}\n"
              "static int gcMemStride( int type ) { return ( type == FIELD_EHANDLE ) ? gSizes[type] : gcMemSize( type ); } // EHANDLE: restore adds the difference itself\n\n")
    marker = "int CSave :: WriteEntVars("
    assert t.count(marker) == 1, "util.cpp: WriteEntVars marker"
    t = t.replace(marker, helper + marker)
    for old, new_, n in (
        ("pFields[i].fieldSize * gSizes[pFields[i].fieldType]", "pFields[i].fieldSize * gcMemSize( pFields[i].fieldType )", 2),
        ("pTest->fieldSize * gSizes[pTest->fieldType] )", "pTest->fieldSize * gcMemSize( pTest->fieldType ) )", 1),
        ("pTest->fieldOffset + (j*gSizes[pTest->fieldType]) )", "pTest->fieldOffset + (j*gcMemStride( pTest->fieldType )) )", 1)):
        assert t.count(old) == n, "util.cpp: %r x%d (found %d)" % (old, n, t.count(old))
        t = t.replace(old, new_)
    open(fp, "w", encoding="latin-1", newline="").write(t.replace("\n", nl_))
_fix_saverestore()
edit("dlls/saverestore.h", [(r"WriteFunction\( const char \*pname, const int \*value, int count \)", "WriteFunction( const char *pname, void * const *value, int count )")], regex=True)
edit("dlls/util.cpp", [
    (r"WriteFunction\( const char \*pname, const int \*data, int count \)", "WriteFunction( const char *pname, void * const *data, int count )"),
    (r"WriteFunction\( pTest->fieldName, \(int \*\)\(char \*\)pOutputData, pTest->fieldSize \)", "WriteFunction( pTest->fieldName, (void **)(char *)pOutputData, pTest->fieldSize )"),
    (r"\*\(\(int \*\)pOutputData\) = 0;(\s*else\s*)\*\(\(int \*\)pOutputData\) = FUNCTION_FROM_NAME\(", r"*((void **)pOutputData) = NULL;\1*((void **)pOutputData) = FUNCTION_FROM_NAME("),
    ], regex=True)
edit("dlls/cbase.h", [(r"NAME_FOR_FUNCTION\(\(unsigned long\)\(pFunction\)\)", "NAME_FOR_FUNCTION((void *)(pFunction))")], regex=True)
# AI sound list: 64 slots overflowed ("Free Sound List is full!" x70 in a few minutes of tank/combat play). Bigger pool, same behaviour otherwise.
edit("dlls/soundent.h", [(r"(#define\s+MAX_WORLD_SOUNDS\s+)64", r"\g<1>256")], regex=True)
def _chk(rel, needle):
    t = open(os.path.join(dst, rel), encoding="latin-1").read()
    assert needle in t, "function-pointer patch did not apply: %s : %s" % (rel, needle)
_chk("cl_dll/com_weapons.h", "stub_NameForFunction"); assert "unsigned long function" not in open(os.path.join(dst, "cl_dll", "com_weapons.h"), encoding="latin-1").read(), "com_weapons.h stub not patched"
_chk("dlls/util.cpp", "gcMemStride");
_chk("engine/eiface.h", "void *(*pfnFunctionFromName)"); _chk("engine/eiface.h", "( void *function )")
_chk("dlls/saverestore.h", "void * const *value"); _chk("dlls/util.cpp", "void * const *data")
_chk("dlls/util.cpp", "(void **)(char *)pOutputData, pTest->fieldSize"); _chk("dlls/util.cpp", "*((void **)pOutputData) = FUNCTION_FROM_NAME(")
_chk("dlls/util.cpp", "*((void **)pOutputData) = NULL;"); _chk("dlls/cbase.h", "NAME_FOR_FUNCTION((void *)(pFunction))")
# HUD panels (ammo, metal frame, temperature, ID...) are created once with positions computed from ScreenWidth/ScreenHeight,
# so after a video mode change they stayed at the old coordinates (partly off screen). On a size change build a fresh viewport.
def _fix_viewport_resize():
    fp = os.path.join(dst, "cl_dll", "vgui_int.cpp")
    t = open(fp, encoding="latin-1", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    old1 = "void VGui_Startup()\n{"
    new1 = "static int gcViewW = 0, gcViewH = 0;\n\nvoid VGui_Startup()\n{"
    old2 = """\t\tgViewPort->Initialize();
\t}
\telse
\t{
\t\tgViewPort = new TeamFortressViewport(0,0,root->getWide(),root->getTall());
\t\tgViewPort->setParent(root);
\t}"""
    new2 = """\t\tif (gcViewW != ScreenWidth || gcViewH != ScreenHeight)
\t\t{
\t\t\t// video mode changed: detach the old viewport (not deleted on purpose, nothing may still touch it while we are inside a VidInit) and build a new one for the new size
\t\t\troot->removeChild(gViewPort);
\t\t\tgViewPort->setVisible(false);
\t\t\tgViewPort = new TeamFortressViewport(0,0,root->getWide(),root->getTall());
\t\t\tgViewPort->setParent(root);
\t\t\tgcViewW = ScreenWidth;
\t\t\tgcViewH = ScreenHeight;
\t\t}
\t\telse
\t\t\tgViewPort->Initialize();
\t}
\telse
\t{
\t\tgViewPort = new TeamFortressViewport(0,0,root->getWide(),root->getTall());
\t\tgViewPort->setParent(root);
\t\tgcViewW = ScreenWidth;
\t\tgcViewH = ScreenHeight;
\t}"""
    assert t.count(old1) == 1 and t.count(old2) == 1, "vgui_int.cpp VGui_Startup layout changed"
    t = t.replace(old1, new1).replace(old2, new2)
    if crlf: t = t.replace("\n", "\r\n")
    open(fp, "w", encoding="latin-1", newline="").write(t)
_fix_viewport_resize()
_chk("cl_dll/vgui_int.cpp", "gcViewW")
print("rewrote %d call sites, %d unresolved" % (fixed, left))

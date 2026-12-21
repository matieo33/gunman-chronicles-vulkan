> **Archived 2026-12-21.** Kept unchanged below for its investigation detail. Paths and script names are the old ones.
> Current information: [documentation index](../README.md).

# 64-bit porting notes (decomp -> 64-bit game DLLs)

Both DLLs now build and load. All fixes are applied to patched copies in `build\`; the decomp tree is never modified.

## Naming and loading
- The 64-bit engine appends a library suffix: server `rewolf\dlls\gunman_amd64.dll` (base name read from `liblist.gam` `gamedll`),
  client `rewolf\cl_dlls\client_amd64.dll`. Engine libs keep plain names. `04_stage_run_folder.ps1` copies the built DLLs under those names.
- `-rodir <game folder>` keeps the original install read-only; saves/configs go to `run\rewolf`.
- `ref_vk` loads shaders by bare name, so `*.spv` and `rt.meat` sit in the run folder root. `SDL2.dll` must sit next to `xash.dll`.

## Fixes (scripts\patch_decomp.py unless noted)
1. **Pointer-to-member macros**: `SetThink(Fn)` etc. rewritten to `SetThink(&CClass::Fn)`, 649 sites. MSVC 2026 rejects the VC6 form.
2. **Loop scope**: decomp relies on VC6 `for` scope, so `/Zc:forScope-` in `game\CMakeLists.txt`.
3. **x86 inline asm** in `mathlib.h` guarded to 32-bit; other small fixes (`HSPRITE` -> `HSPRITE_GC`, `EHANDLE` operators, `using std::abs`, ...).
4. **`MAKE_STRING` truncated pointers** (~155 call sites): original is `(int)str - (int)STRING(0)`. The 64-bit engine's string pool is
   heap-allocated, so the offset can exceed 32 bits. Replaced by `gc_MakeString()`: int32 offset when it fits, else `ALLOC_STRING`
   (engine `SV_AllocString`, deduplicating). The client has a stub in `game\compat\gc_makestring_client.cpp` (client prediction sources use the macro).

5. **Raw struct dumps to disk**: `maps/graphs/*.nod` stores `CGraph`/`CNode`/`CLink` verbatim (they contain pointers). 32-bit files are unreadable
   on 64-bit. `patch_decomp.py` bumps `GRAPH_VERSION` for 64-bit and resets the graph on a failed load; graphs are regenerated at run time.
   Check any future raw `fwrite`/`memcpy(this, ...)` of pointer-bearing structs the same way (save/restore itself goes through the engine's field tables).

6. **`unsigned long` is 32-bit on Win64**: `eiface.h` declares `pfnFunctionFromName`/`pfnNameForFunction` with `unsigned long`; the engine uses `void *`.
   Patched to `void *`, and the `FIELD_FUNCTION` save/restore paths now use `void **` instead of `int *`. Grep any remaining `unsigned long`/`(long)` pointer casts when adding features.

## Client / VGUI (route C, done)
Valve's `vgui.lib` is 32-bit only. The engine builds freevgui for x86 only, so for 64-bit the freevgui sources are compiled into
`client.dll` (CMake OBJECT library, `INTERNAL_VGUI_SUPPORT`). The engine finds `GetVGUISupportAPI` in the client module
("VGui_ProbeNewAPI: initialized API version 1 in client module"). It first probes an external `vgui_support.dll`; a 32-bit one in the
game folder gives a harmless "not a valid Win32 application" and the engine falls back.
- **freevgui static-init bug** (`scripts\patch_freevgui.py`): freevgui replaces global `operator new/delete`, which call `staticMalloc/staticFree`,
  which were dynamically initialised function pointers. Other globals allocated first and called NULL, so `LoadLibrary` failed with error 1114.
  The patched copy initialises them to null and falls back to the CRT.
- `tools\dllprobe.c` loads a DLL outside the engine with a vectored exception handler and prints a backtrace; use it for any future "initialization routine failed".

## Engine patches (scripts\patch_engine.py, applied by 02_build_engine.ps1; idempotent)
- `lib_common.c` / `lib_win.c`: **save/restore function naming**. FWGS names functions via the DLL export table; the decomp exports few. Enabled the engine's `ofs:` scheme (offset from `pfnGameInit`, signed) as fallback for unexported functions.
- `VStaging.c`: staging ring 512 MB -> 1 GB (upstream issue 746), plus an `ERR` line naming the staging user and request size before the assert.

- `sys_con.c`: `-quietlog` console filter (see `PLAN.md`), unfiltered copy in `engine_verbose.log`.

## Still to review (not yet checked)
- `FIELD`/save-restore tables on x64 (function-pointer fields), save/load round trip.
- Engine ABI structs (`edict_t`, `entvars_t`, `usercmd_t`, `weapon_data_t`): engine headers win if padding differs.
- Remaining `int`-holds-pointer patterns, `%d` with pointers, hard-coded offsets from the 32-bit reverse engineering.
- `pm_shared` / `wpn_shared` must stay in sync between server and client builds.

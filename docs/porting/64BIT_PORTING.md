# 64-bit porting

The game source was written for 32-bit Visual C++ 6. This records every change needed to run it as x64 DLLs, why, and what
to watch for. The complete diff is one commit: `refactor: apply the 64-bit fixes to the game source in place`.

Windows x64 is LLP64: pointers are 8 bytes, but `int` **and `long`** stay 4. Every bug below is a pointer squeezed into one
of those.

## Fixes in the game source

| # | Problem | Fix | Where |
|---|---|---|---|
| 1 | `SetThink(Fn)` and similar: VC6 accepted a bare member function name | `SetThink(&CClass::Fn)`, 649 call sites | `dlls/` |
| 2 | Loop variables used after their loop | Compiler switch `/Zc:forScope-` | `CMakeLists.txt` |
| 3 | x86 inline assembly | Portable branch used on x64 | `common/mathlib.h` |
| 4 | `MAKE_STRING` stored `(int)str - (int)base`, but the engine's string pool can be more than 2 GB away | `gc_MakeString()`: offset if it fits in 32 bits, otherwise the engine copies the string (`ALLOC_STRING`) | `dlls/util.h`, `dlls/util.cpp` |
| 5 | Node graph files are raw memory dumps containing pointers | New `GRAPH_VERSION` rejects 32-bit files; a failed load leaves an empty graph; the game rebuilds it | `dlls/nodes.h`, `dlls/nodes.cpp` |
| 6 | Think/touch/use pointers saved through `int *` and `unsigned long` | `void *` in the engine callbacks, `void **` in save/restore | `engine/eiface.h`, `dlls/util.cpp`, `dlls/saverestore.h`, `dlls/cbase.h` |
| 7 | Arrays of entity pointers restored with a 4-byte step | `gcMemSize` / `gcMemStride` use the real size in memory; the file still stores 4-byte indices | `dlls/util.cpp` |
| 8 | `HSPRITE` clashes with the Windows SDK | Renamed `HSPRITE_GC` | `cl_dll/`, `engine/`, `common/` |
| 9 | Missing return types and return values | Added | `dlls/weapons.h`, `cl_dll/hl/hl_baseentity.cpp`, `cl_dll/hud_redraw.cpp` |

Two changes in the same commit are not about 64-bit: `MAX_WORLD_SOUNDS` 64 -> 256, and rebuilding the HUD viewport when the
resolution changes (`cl_dll/vgui_int.cpp`).

`src/compat/gunman64_compat.h` is forced into every file for `stricmp`, `std::abs` overloads and similar. The client gets its
own `gc_MakeString` stub (`src/compat/gc_makestring_client.cpp`), because it compiles shared weapon code but has no string pool.

## VGUI

Valve's `vgui.lib` exists only for 32-bit. The client keeps Valve's headers and links freevgui, an open reimplementation with
the same class layout, compiled into `client.dll`. The engine finds it through the exported `GetVGUISupportAPI`.
Patch 07 fixes three freevgui problems:

- Its global `operator new` used function pointers that were not initialised yet while the DLL loaded (error 1114).
- It opened images with plain `fopen`, so files in the read-only game folder were never found.
- `fseek` results were inverted and arguments swapped.

## Engine side

- Library names: the engine loads `rewolf/dlls/gunman_amd64.dll` and `rewolf/cl_dlls/client_amd64.dll`. `stage.ps1` renames the
  build output; the base name comes from `gamedll` in the game's `liblist.gam`.
- Function names for saves: see below (patch 06).

## Save files

The engine saves a function pointer by name, normally looked up in the DLL's exports. `gunman.dll` exports only entity entry
points, so patch 06 enables the engine's fallback `ofs:<bytes from GameDLLInit>`.

**Consequence:** a save only works with a `gunman.dll` whose code layout is identical. Rebuilding unchanged source with the same
compiler gives the same layout (checked: 5,414 symbols at the same addresses). Almost any source change does not.

To check whether a change breaks saves, compare the `Rva+Base` column of `build/x64/bin/Release/gunman.map` before and after.

## Struct layout between engine and game

Both sides have their own copy of the interface headers. `scripts/check_abi.py` compiles both and compares every field offset of
23 shared structs. Result on 2026-12-21: no mismatch. The engine appends fields at the end of `playermove_s`, `enginefuncs_s`,
`cl_enginefuncs_s`, `efx_api_s` and `ref_params_s`, which is safe because the engine allocates them.

`local_state_s` differs in size (32 weapon slots in the game, 64 in the engine) and `resource_s` has one extra engine field in
what is padding for the game. Neither has a field at a different offset.

`FIELD_POINTER`, which would write a raw pointer to a save, is not used by any save table.

## Rules for new code

- Never store a pointer in `int`, `long` or `unsigned long`. Use `intptr_t` or `void *`.
- Never write a struct containing pointers to disk. Use the save tables (`TYPEDESCRIPTION`).
- Do not add, remove or reorder fields in `src/game/engine`, `src/game/common` or `src/game/pm_shared` headers. Run
  `scripts/test.ps1` after touching them.
- Do not assume hard-coded offsets from the 32-bit reverse engineering hold on x64.

## Unresolved

- Hard-coded 32-bit offsets in the game source have not been searched for systematically.
- Compiler warnings C4311/C4302 are clean except for `cl_dll/entity.cpp:653-654`, but casts written as `(int)(void *)` style
  chains or through `memcpy` would not be reported.

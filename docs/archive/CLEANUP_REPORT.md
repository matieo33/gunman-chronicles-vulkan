# Cleanup report

Restructuring of 2026-12-21. The state before it is the Git tag `baseline-original-layout`.

**No user file was deleted.** The restructuring did not touch `run/`. Old build output was removed afterwards (see below).

## Moved

| Before | After |
|---|---|
| `game/CMakeLists.txt` | `CMakeLists.txt`, `cmake/freevgui.cmake`, `src/game/{dlls,cl_dll}/CMakeLists.txt` |
| `game/compat/` | `src/compat/` |
| `patches/01, 02, 03, 05` | `patches/engine/` (line endings changed from CRLF to LF) |
| `patches/04` | `patches/ui/` |
| `src/xash3d-fwgs-vk/` (not in Git) | `external/xash3d-fwgs/` |
| `third_party/SDL2/` (not in Git) | `external/SDL2/` |
| `docs/PLAN.md`, `docs/PORTING_64BIT.md` | `docs/archive/`, contents split over the new documents |
| `scripts/04_stage_run_folder.ps1` | `scripts/stage.ps1` |

## Replaced

| Before | Now | Checked by |
|---|---|---|
| `patch_decomp.py` + external source folder | `src/game` | Byte comparison with the script's output: identical |
| `patch_engine.py` | `patches/engine/06_engine_64bit_fixes.patch` | Text comparison with the patched checkout: identical; three comments reworded afterwards |
| `patch_freevgui.py` | `patches/ui/07_freevgui_fixes.patch` | The same; one comment reworded |
| `patch_engine_remake.py` | `scripts/patches.py` | All 61 files identical |
| `00_check_tools`, `01_fetch_engine`, `01b_fetch_sdl2`, `02_build_engine`, `03_build_game_dlls`, `bootstrap_all` | `common`, `fetch_deps`, `build_engine`, `build_game`, `build`, `bootstrap` | Builds compared with the baseline |

The four Python scripts are in `docs/archive/legacy-scripts/`. The six PowerShell scripts are only in Git history.

## Imported

`dlls`, `cl_dll`, `engine`, `common`, `pm_shared`, `utils/vgui/include`, `utils/common/mathlib.h` and `Runtime-DSP-HUD-Notes.md` from
`sdk-decomps-gunman-chronicles`. Left out because nothing uses them: `Network`, `dedicated`, the rest of `utils`, and the binaries
`vgui.lib` and `procinfo.lib`. That folder itself was not changed.

## Classification

| Material | Class | Decision |
|---|---|---|
| 40 uncompiled files in `src/game/dlls`, `mp.dsp`, `mp.def`, `Makefile`, `*.dsp`, `*.dsw`, `cl_dll.mak` | Historical reference | Kept, documented as not compiled |
| Old plan, porting notes, Python patchers | Superseded, useful for history | Archived |
| `build/`, `logs/`, `*.spv`, `rt.meat` | Generated | Ignored by Git |
| `external/` | Reproducible | Ignored by Git, pinned |
| `run/` | User data and generated files | Ignored by Git, untouched |

## Deleted after the restructuring

Deleted on 2026-12-21 with the owner's approval, after a successful rebuild was staged. All of it was generated and ignored by Git (107 MB):
`build/decomp_patched`, `build/freevgui_patched`, `build/game`, `build/tools`, `build/game_build.log`, `logs/`.

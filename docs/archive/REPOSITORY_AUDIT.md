# Repository audit

Audit date: 2026-12-21. This describes the project **as it was before restructuring** (git tag
`baseline-original-layout`). Paths below are the old paths unless marked otherwise. For the current layout see
[README](../../README.md#layout); for what was moved see [CLEANUP_REPORT.md](CLEANUP_REPORT.md).

Method: every directory was inventoried, build scripts and patches were read, generated trees were regenerated in
a scratch folder and compared with the ones on disk, and the engine and game DLLs were rebuilt from clean copies.

## 1. Current project structure

816 MB, about 10,860 files, no Git repository at the root. Only 28 files were hand-written; everything else was
fetched, generated or runtime data.

```text
README.md  RUN_ME_bootstrap.bat  RUN_ME_rebuild_{all,engine,game}.bat
scripts/      PowerShell steps 00-04, bootstrap_all, config; four Python patchers
patches/      five unified diffs against the engine tree
game/         CMake project and two compatibility files for the game DLLs
tools/        dllprobe.c
docs/         PLAN.md, PORTING_64BIT.md
src/          xash3d-fwgs-vk: engine checkout with patches applied in place (own .git)
third_party/  SDL2 development package
build/        generated sources and binaries
logs/         build transcripts
run/          runnable game folder with the user's saves and configs
```

Outside the project, and required by the old build: `D:\Projects\sdk-decomps-gunman-chronicles` (game source,
not under version control) and `C:\MagiPacks\Gunman Chronicles` (retail game, read-only).

## 2. Directory-by-directory analysis

| Directory | Kind | Finding |
|---|---|---|
| `scripts/` | Authoritative | Whole build orchestration, plus source changes expressed as Python string edits |
| `patches/` | Authoritative | Engine and menu changes, 163 hunks |
| `game/` | Authoritative | CMake for both DLLs; reads source lists from the VC6 `.dsp` files |
| `tools/` | Authoritative | One diagnostic program |
| `docs/` | Authoritative | Two files; PLAN.md mixed plan, changelog, known issues and design notes |
| `src/xash3d-fwgs-vk` | Fetched + patched | 38 modified tracked files, 2 new; mainui submodule 17 modified, 2 new. No edits beyond the patches |
| `third_party/SDL2` | Fetched | SDL 2.32.10 VC package; the script did not pin the version |
| `build/decomp_patched` | Generated | Identical to a fresh `patch_decomp.py` run |
| `build/freevgui_patched` | Generated | Identical to a fresh `patch_freevgui.py` run |
| `build/{engine,game,tools}` | Generated | Binaries, PDBs, shaders |
| `logs/` | Generated | Transcripts |
| `run/` | **User data** | Saves, configs and font cache next to staged binaries. Not reproducible |

## 3. Important source files and responsibilities

| File | Responsibility |
|---|---|
| `scripts/config.ps1` | Engine repository, branch and pinned commit; all paths |
| `scripts/patch_decomp.py` | All 64-bit fixes to the game source, applied to a generated copy |
| `scripts/patch_engine.py` | Five engine files: staging ring, ring allocator, save function names, `-quietlog` |
| `scripts/patch_engine_remake.py` | Applies `patches/*.patch` |
| `scripts/patch_freevgui.py` | Two freevgui files: DLL load crash, image loading through `-rodir` |
| `scripts/04_stage_run_folder.ps1` | Fills `run/`, writes the launchers, cleans the controls config |
| `game/CMakeLists.txt` | Targets `gunman_server`, `gunman_client`, `freevgui_obj` |
| `game/compat/gunman64_compat.h` | Force-included into every game source file |
| Decomp `dlls/`, `cl_dll/`, `pm_shared/` | Server game logic, client/HUD, shared player movement |
| Engine `ref/vk/` | Vulkan renderer (upstream plus patch 05) |

## 4. Build system overview

Two independent build systems, tied together by PowerShell:

1. **Engine**: upstream's `waf` (Python). `configure -T release --64bits --sdl2=...`, then `build`. GLSL is compiled
   by `glslc`; ray tracing shaders are packed into `rt.meat` by upstream's `sebastian.py`.
2. **Game DLLs**: CMake with the default Visual Studio generator, `-A x64`. MSVC only.

Problems found:

- `vcvars64.bat` path for one Visual Studio version hard-coded in three `.bat` files.
- Decomp and game paths hard-coded in `config.ps1`, `04_stage_run_folder.ps1` and as a CMake default.
- `02_build_engine.ps1` did not check the exit code of `patch_engine.py`: a failed patch would still build.
- SDL2 version not pinned.
- Three different mechanisms for modifying source (regex on a copy, marker edits in place, unified diffs).
- Game code could not be edited directly: the compiled tree was regenerated from an unversioned external folder.
- `RUN_ME_rebuild_game.bat` ran staging even when the DLL build had failed.

## 5. Dependency inventory

See [DEPENDENCIES.md](../project/DEPENDENCIES.md), which holds the full table (origin, commit, licence, changes).

## 6. Vulkan implementation inventory

The renderer is upstream `ref_vk` (w23's branch): Vulkan 1.3, raster path and experimental hardware ray tracing.
This project changes 12 files in it with patch 05 and two with `patch_engine.py`. No project-owned Vulkan code exists
outside those patches. Details: [../rendering/OVERVIEW.md](../rendering/OVERVIEW.md).

## 7. Compatibility modifications

- 649 `SetThink`/`SetTouch`/... call sites rewritten to pointer-to-member syntax.
- `MAKE_STRING`, `FIELD_FUNCTION`, entity-pointer arrays in save/restore, node graph files: 64-bit fixes.
- `/Zc:forScope-`, `/permissive`, force-included compatibility header.
- Engine: offset-based function names for saves.

Details: [../porting/64BIT_PORTING.md](../porting/64BIT_PORTING.md).

## 8. Patch inventory

| Patch | Files | Hunks | Purpose |
|---|---|---|---|
| `01_tank_spawning` | 5 `engine/server` | 9 | `spawn_tank`, `bgcam` |
| `02_console_window` | `engine/client/console.c` | 22 | Movable, resizable console |
| `03_menu_subtitles_engine` | 17 | 46 | Subtitles, menu background map, video mode and sound fixes |
| `04_mainui_modern` | 19 in `3rdparty/mainui` | 49 | Modern menu |
| `05_ref_vk_fixes` | 12 in `ref/vk` | 37 | Renderer fixes, raster flashlight |
| `patch_engine.py` | 5 | n/a | See section 3. No file overlaps with the patches above |
| `patch_freevgui.py` | 2 | n/a | See section 3 |

Patches 01-04 derive from the 32-bit sibling project `Gunman Chronicles Remake` (`src_patches`).

## 9. Documentation inventory

- `README.md`: accurate.
- `docs/PORTING_64BIT.md`: accurate; its "still to review" list was partly outdated (function pointers are fixed).
- `docs/PLAN.md`: valuable but mixed. Contradictions found: M8a "builds untested" although built and played;
  the settings section says `rt_force_disable` goes to `video.cfg`, a later round corrects this to `vk.cfg`
  (the script confirms `vk.cfg`).
- `Runtime-DSP-HUD-Notes.md` in the decomp tree: VC6 byte-matching notes.

## 10. Obsolete or redundant material

- 40 game source files are in neither DLL's project (mostly Half-Life leftovers).
- `build/engine`, `build/game`, `logs/`: regenerable.
- Decomp `Network/`, `dedicated/` and most of `utils/`: not used by the build. `utils/` contains the 32-bit
  binaries `vgui.lib` (Valve) and `procinfo.lib`, also unused.
- Sibling project `Gunman Chronicles Reverse Engineering project`: annotated Ghidra output of a different lineage,
  not compilable. It is not a competing version of the source.

## 11. Restructuring risks

| Risk | Mitigation |
|---|---|
| Rebuilding `gunman.dll` with different code addresses invalidates existing saves | Compare the linker maps before and after |
| `run/` holds the user's saves and configs | Never moved, never staged into during the restructuring |
| Losing changes that exist only in generated trees | Trees regenerated and compared: none exist |
| The game source is derived from proprietary code | Repository stays private; no licence is claimed |
| Line endings (CRLF sources, exact patch contexts) | `.gitattributes` keeps imported source and patches byte-exact |
| Regressions only visible in play | Not testable automatically; listed for manual testing |

## 12. Recommended target structure

Adopted, with reasons in [ADR 0001](../decisions/0001-project-structure.md):

```text
src/game/       game source, now versioned here with the 64-bit fixes applied
src/compat/     compatibility layer
patches/        engine/ and ui/ diffs, one mechanism
external/       fetched, pinned dependencies (ignored by Git)
scripts/ tools/ docs/ CMakeLists.txt CMakePresets.json
build/ run/     generated output and the runnable folder (ignored by Git)
```

## Baseline build results

| Check | Result |
|---|---|
| Engine: pinned commit + patches, clean tree | Builds, 50 s, 30 `.spv` files and `rt.meat` |
| Engine: patched source compared with the existing checkout | All 60 changed files identical |
| Game DLLs, clean tree | Both build |
| `gunman.dll` against the existing build | Same size, all 5,414 symbols at the same address |
| `client.dll` against the existing build | Same size, 137 of 4,424 symbols at a different address; cause not investigated |
| Linux | Not verifiable here (no Linux toolchain); game CMake rejects anything but MSVC |
| In-game test | Not run during the audit |

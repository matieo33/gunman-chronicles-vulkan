# Instructions for AI agents

Gunman Chronicles (2000) on a 64-bit Xash3D engine with three renderers, OpenGL, Vulkan and path tracing. Two halves: an upstream engine fetched at a pinned commit and
patched, and the game's own DLLs built from decompiled source. Windows x64, C/C++, MSVC.

## Where things are

| Need | Go to |
|---|---|
| What works, what does not | [docs/project/OVERVIEW.md](docs/project/OVERVIEW.md), [KNOWN_ISSUES.md](docs/project/KNOWN_ISSUES.md) |
| All documentation, all folders | [docs/README.md](docs/README.md) · [layout](README.md#layout) |
| Server game code (weapons, monsters, saves) | `src/game/dlls` · [guide](docs/architecture/GAME_SERVER.md) |
| Client code (HUD, input, prediction) | `src/game/cl_dll` · [guide](docs/architecture/GAME_CLIENT.md) |
| Player movement, in both DLLs | `src/game/pm_shared` · [guide](docs/architecture/SHARED_CODE.md) |
| Both renderers: differences, where code goes | [guide](docs/rendering/OVERVIEW.md) |
| OpenGL renderer | `external/xash3d-fwgs/ref/gl` · `patches/renderer/gl` · [guide](docs/rendering/gl/OVERVIEW.md) |
| Vulkan renderer | `external/xash3d-fwgs/ref/vk` · `patches/renderer/vk` · [guide](docs/rendering/vk/OVERVIEW.md) |
| Path tracing renderer | `external/xash3d-fwgs/ref/rt` · `patches/renderer/rt` · its library `external/RayTracedGL1` · `patches/rtgl1` · [guide](docs/rendering/rt/OVERVIEW.md) |
| Engine, console, subtitles | `external/xash3d-fwgs/engine` · [guide](docs/architecture/ENGINE_INTEGRATION.md) |
| Main menu | `external/xash3d-fwgs/3rdparty/mainui` · [guide](docs/architecture/UI_INTEGRATION.md) |
| Original game files, code before the 64-bit fixes | `reference/` (read-only, local) · [guide](reference/README.md) |
| Why it is built this way | [docs/decisions](docs/decisions/README.md) |

## Finding things without reading too much

- **Authoritative:** `src/game` for game code, `patches/` for engine changes. `build/`, `run/` and `external/` are generated or fetched.
- Read engine code in `external/xash3d-fwgs`, not in the patches: some are thousands of lines. The
  [patch list](docs/architecture/ENGINE_INTEGRATION.md#engine-changes) says what each one does.
- Search tools skip folders that Git ignores. For `external/`, `reference/` and `gamedata/`, name the folder in the search.
- `src/game/dlls` contains 39 files that are **not compiled** (Half-Life leftovers). Check its `CMakeLists.txt` before editing a file.
- `reference/sdk-decomps-gunman-chronicles` has the same file names as `src/game`. Never edit or quote it as the current code.
- Skip `docs/research` unless the task is textures. Removed documents are in Git history.

## Hard rules

1. **Never write to `run/` without the user's agreement.** It holds saves and settings. Build with `-NoStage`, or stage to a scratch folder with
   `stage.ps1 -RunDir <folder>`. The `RUN_ME_rebuild_*` files stage into `run/`.
2. **Tell the user when a change to `src/game/dlls`, `pm_shared` or a shared header will break saves.** Almost all do
   ([why](docs/porting/64BIT_PORTING.md#save-files)).
3. **Engine edits are lost unless they are in a patch.** After editing `external/xash3d-fwgs`, run `patches.py refresh` and commit the patch. The same goes for
   `external/RayTracedGL1` (`patches.py refresh external\RayTracedGL1`).
   Do not edit patch files by hand. Do not use `apply --force` on edits you did not make.
4. **Do not change the layout of structs** in `src/game/engine`, `src/game/common` or `src/game/pm_shared` headers. The engine has its own copy.
5. **Never put a pointer in `int` or `long`.** Both are 32-bit here.
6. **Never write to `reference/`, `gamedata/`** or any other copy of the retail game.
7. **Do not push or add a licence unless the user asks.** The repository is public and has no licence ([details](docs/project/DEPENDENCIES.md)). Never commit game data
   or binaries, and never force `reference/` into Git.
8. **Do not work around a failure** by disabling a target, removing a source file or loosening a check. Report it.
9. **Keep the renderers apart.** `ref/gl` changes go in `patches/renderer/gl`, `ref/vk` changes in `patches/renderer/vk`, `ref/rt` changes in `patches/renderer/rt`; no other patch touches `ref/`.
10. Do not claim something works because it compiles. There are no automated gameplay or rendering tests; say what you did not test.

## Commands

All verified on 2026-12-22. Run from the project root in PowerShell; the scripts find Visual Studio themselves.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1 -Target game -NoStage     # about 1 minute
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build.ps1 -Target engine -NoStage   # about 1 minute when clean
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\test.ps1                            # seconds
python -I scripts\patches.py check external\xash3d-fwgs
python -I scripts\patches.py refresh external\xash3d-fwgs
```

- Logs: `build\logs\`. Compiler text is localised, so search for codes such as `C2065`.
- `cmake` and `cl` are not on `PATH`; use the scripts or an x64 Native Tools prompt.
- Agent shells often set `NoDefaultCurrentDirectoryInExePath`. It breaks `vcvars64.bat` and makes waf say that MSVC was not found. The scripts
  clear it.
- `python -I` ignores `PYTHONIOENCODING`; print ASCII only.

## What to test

Always `scripts\test.ps1`. Then the row for the area you changed in
[TESTING.md](docs/development/TESTING.md#what-to-test-after-a-change). If you cannot run the game, list the manual steps for the user.

## Style

Match the file you edit; no reformatting. `src/game` keeps its original line endings. Details:
[CODING_STANDARDS.md](docs/development/CODING_STANDARDS.md). Commits: `type: what changed`, one kind of change each
([CONTRIBUTING.md](docs/development/CONTRIBUTING.md)).

## Documentation

One fact lives in one place. Update the document your change makes wrong, add a line to
[CHANGELOG.md](docs/project/CHANGELOG.md), and move fixed items out of KNOWN_ISSUES. Never describe planned work as done.

## Report when finished

1. **Summary**: what changed and why.
2. **Modified files**, including patches.
3. **Architectural implications**: interfaces, save compatibility, dependencies.
4. **Build results**: exact command and outcome.
5. **Test results**: what ran, and what was not tested.
6. **Known problems**, separating old from new.
7. **Documentation updates**.

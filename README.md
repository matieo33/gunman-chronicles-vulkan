# Gunman Chronicles Vulkan (64-bit)

Runs Gunman Chronicles (2000) on a 64-bit Xash3D FWGS engine with the experimental Vulkan renderer `ref_vk`, using game DLLs rebuilt for x64
from decompiled source. You need your own copy of the game; it is only read.

**Status:** playable in raster mode on Windows. Ray tracing starts but maps are black. Details: [overview](docs/project/OVERVIEW.md),
[known issues](docs/project/KNOWN_ISSUES.md).

## Two versions

| Version | Branch | What it is |
|---|---|---|
| **Vulkan** | [`vulkan`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/vulkan) (you are here) | The base game on Vulkan: stock menu, fixes and a raster flashlight, cheats locked. [Releases](https://github.com/matieo33/gunman-chronicles-vulkan/releases) are made from it |
| **Remake** | [`remake`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/remake) | The same base plus custom features: new menu with a 3D background, movable console, subtitles, tank spawning, modern key binds |

## What differs from the original

This branch keeps the base game. On top of upstream Xash3D and `ref_vk` it only adds fixes:

- **64-bit:** saving and loading, renderer memory handling.
- **Renderer:** flashlight in raster mode, loading screens that keep the last frame, a first-person weapon that no longer clips into walls.
- **Window and sound:** resolution and maximise handling, HUD layout after resizing, repeated sounds dropped.
- **Menu:** the stock Xash3D menu without a background map, with OpenGL-only video options hidden.
- **Defaults:** the game's own default keys, with mouse look on.
- **Locked:** `sv_cheats` cannot be turned on, and the launchers do not enable the console.

The aim is to stay close to the original game, but it will not look or behave exactly like it. Every change is a patch in `patches/`; the
[patch list](docs/architecture/ENGINE_INTEGRATION.md#engine-changes) says what each one does.

## Build and play

Double-click:

1. `RUN_ME_bootstrap.bat`, first time only: installs tools, fetches the engine, builds everything.
2. `run\play_vulkan_raster.bat` to play.
3. After changes: `RUN_ME_rebuild_all.bat`, `RUN_ME_rebuild_engine.bat` or `RUN_ME_rebuild_game.bat`.

Your copy of the game can be in any folder. The first build asks where it is (the folder that contains `rewolf`) and saves the answer in
`scripts\config.local.ps1`; edit that file if you move the game ([setup](docs/development/WINDOWS_SETUP.md)). Rebuilding changed server code makes old saves unusable
([building](docs/development/BUILDING.md)).

## Layout

| Path | Contents |
|---|---|
| `src/` | Game source and compatibility layer |
| `patches/` | Changes to the engine, renderer and menu |
| `scripts/`, `tools/` | Build, test and diagnostic tools |
| `docs/` | [Documentation](docs/README.md) |
| `external/`, `build/` | Fetched and generated; not in Git |
| `run/` | The runnable game with **your saves and settings**; not in Git |

Working on the code: [contributing](docs/development/CONTRIBUTING.md). AI agents: [AGENTS.md](AGENTS.md).

## Rights

Non-commercial fan project. It contains decompiled game code and Valve SDK code, whose rights belong to their owners, and has no licence of its
own. No game data is included.
([details](docs/project/DEPENDENCIES.md)).

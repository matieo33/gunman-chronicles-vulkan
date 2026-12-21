# Gunman Chronicles Vulkan (64-bit)

Runs Gunman Chronicles (2000) on a 64-bit Xash3D FWGS engine with the experimental Vulkan renderer `ref_vk`, using game DLLs rebuilt for x64
from decompiled source. You need your own copy of the game; it is only read.

**Status:** playable in raster mode on Windows. Ray tracing starts but maps are black. Details: [overview](docs/project/OVERVIEW.md),
[known issues](docs/project/KNOWN_ISSUES.md).

## Build and play

Double-click:

1. `RUN_ME_bootstrap.bat`, first time only: installs tools, fetches the engine, builds everything.
2. `run\play_vulkan_raster.bat` to play.
3. After changes: `RUN_ME_rebuild_all.bat`, `RUN_ME_rebuild_engine.bat` or `RUN_ME_rebuild_game.bat`.

If the game is not in `C:\MagiPacks\Gunman Chronicles`, set the path in `scripts\config.local.ps1`
([setup](docs/development/WINDOWS_SETUP.md)). Rebuilding changed server code makes old saves unusable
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

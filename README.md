# Gunman Chronicles (64-bit)

Runs Gunman Chronicles (2000) on a 64-bit Xash3D FWGS engine, with an OpenGL renderer or the experimental Vulkan renderer `ref_vk`,
using game DLLs rebuilt for x64 from decompiled source. You need your own copy of the game; it is only read.

**Status:** playable with Vulkan in raster mode on Windows. OpenGL with the Remake's graphics effects runs but has not been play tested.
Vulkan ray tracing starts but maps are black. Details: [overview](docs/project/OVERVIEW.md),
[known issues](docs/project/KNOWN_ISSUES.md).

## Two renderers

`run\play.bat` starts the renderer chosen in the video menu. These start a particular one:

| Renderer | Start with | Guide |
|---|---|---|
| **Vulkan** | `run\play_vulkan_raster.bat` | [docs/rendering/vk](docs/rendering/vk/OVERVIEW.md) |
| **OpenGL** | `run\play_opengl.bat` | [docs/rendering/gl](docs/rendering/gl/OVERVIEW.md) |

What differs between them, and where each one's code lives: [rendering overview](docs/rendering/OVERVIEW.md).

## Two versions

| Version | Branch | What it is |
|---|---|---|
| **Base** | [`vulkan`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/vulkan) | The base game, Vulkan only: stock menu, fixes and a raster flashlight, cheats locked. [Releases](https://github.com/matieo33/gunman-chronicles-vulkan/releases) are made from it |
| **Remake** | [`remake`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/remake) (you are here) | The same base plus the OpenGL renderer and custom features: new menu with a 3D background, movable console, subtitles, tank spawning, modern key binds |

## What the Remake version changes

This branch is a modified build, not a plain port. On top of upstream Xash3D and its renderers it has custom UI patches and personal
customisation:

- **Menu:** reworked main menu with a live 3D map in the background.
- **Console:** movable, resizable console window.
- **Subtitles:** built into the engine, with adjustable size and opacity.
- **OpenGL renderer:** post-processing, world lighting and optional ray tracing.
- **Vulkan renderer:** flashlight in raster mode, loading screens that keep the last frame, a first-person weapon that no longer clips into
  walls, and other fixes.
- **Extras:** tank spawning from the console, modern key binds on first launch, quieter logs.

**Extra files needed:** several features read files that are not in this repository and are not part of the retail game, among them
`subtitles.txt`, the tank models and `controls_modern.cfg`. With a plain retail install those features are missing, the launcher's modern
key binds are not applied, and some menu labels show raw names. Use the `vulkan` branch for a plain install.

So it will not look or behave exactly like the original game or stock Xash3D. Every engine, renderer and menu change is a patch in
`patches/`; the [patch list](docs/architecture/ENGINE_INTEGRATION.md#engine-changes) says what each one does.

## Build and play

Double-click:

1. `RUN_ME_bootstrap.bat`, first time only: installs tools, fetches the engine, builds everything.
2. `run\play_vulkan_raster.bat` or `run\play_opengl.bat` to play.
3. After changes: `RUN_ME_rebuild_all.bat`, `RUN_ME_rebuild_engine.bat` or `RUN_ME_rebuild_game.bat`.

Your copy of the game can be in any folder, or in `gamedata\` inside the project (ignored by Git). Otherwise the first build asks where it is (the folder that contains `rewolf`) and saves the answer in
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

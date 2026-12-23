# Gunman Chronicles Remake

Runs Gunman Chronicles (2000) on a 64-bit [Xash3D FWGS](https://github.com/FWGS/xash3d-fwgs) engine, with an OpenGL and a Vulkan renderer and
game DLLs rebuilt for x64 from decompiled source. Windows x64 only. You need your own copy of the game; it is only read.

This is a modified build, not a plain port. It adds a new menu with a 3D background, a movable console window, subtitles, post-processing
effects, optional ray tracing, the CD soundtrack, tank spawning and modern key binds.

## Status

| Part | State |
|---|---|
| Vulkan, raster mode | Playable. The recommended way to play |
| OpenGL with the Remake's effects | Runs; not play tested |
| Vulkan ray tracing | Experimental, off by default |
| Co-op campaign, up to four players | Every level change and checkpoint works with two scripted players on one PC; not yet played through by people |
| Linux | Never tested |

No full playthrough has been done. More: [overview](docs/project/OVERVIEW.md), [known issues](docs/project/KNOWN_ISSUES.md),
[roadmap](docs/project/ROADMAP.md).

## Build and play

Needs 64-bit Windows (developed on Windows 10), Visual Studio C++ tools, the Vulkan SDK, Python 3 and Git; the first step installs what is missing.

1. Copy your game to `gamedata\`, so that `gamedata\rewolf` exists. Or leave it where it is; the first build asks.
2. Double-click `RUN_ME_bootstrap.bat`, first time only. It installs tools, fetches the engine and builds everything.
3. Play with `run\play_vulkan_raster.bat`, `run\play_opengl.bat`, or `run\play.bat` for the renderer chosen in the video menu.

After changing code, run `RUN_ME_rebuild_all.bat`, `_engine.bat` or `_game.bat`. **Rebuilding changed server code makes old saves unusable.**

Several features read files that neither this repository nor the retail game has, such as `subtitles.txt` and the tank models. Without them
those features are missing ([list](docs/development/BUILDING.md#files-the-retail-game-does-not-have)).

**Co-op**: in the game, Multiplayer > Co-op campaign; `run\coop_host.bat` and `run\coop_join.bat` do the same without the menu;
`run\play_server.bat` starts a dedicated server. Everyone needs the same build, and over the
internet the host opens UDP port 27015. More: [co-op](docs/architecture/GAME_SERVER.md#co-op).

Details: [setup](docs/development/WINDOWS_SETUP.md), [building](docs/development/BUILDING.md), [testing](docs/development/TESTING.md).

## How it fits together

- **Engine, renderers and menu**: an upstream engine, fetched at a pinned commit into `external/` and changed by the files in `patches/`.
- **Game**: `gunman.dll` (server) and `client.dll` (HUD, input), built from `src/game`.

More: [architecture](docs/architecture/OVERVIEW.md), [the two renderers](docs/rendering/OVERVIEW.md).

## Layout

| Path | Contents | In Git |
|---|---|---|
| `src/game/` | **Game source, edit here.** `dlls` is the server, `cl_dll` the client, `pm_shared` movement used by both | Yes |
| `src/compat/` | 64-bit compatibility header and menu text | Yes |
| `patches/` | Every change to the engine, menu and renderers | Yes |
| `scripts/`, `RUN_ME_*.bat` | Fetch, build, test and stage | Yes |
| `tools/` | `dllprobe` (DLL load test) and the texture remaster scripts | Yes |
| `cmake/`, `CMakeLists.txt`, `CMakePresets.json` | Game DLL build | Yes |
| `docs/` | [Documentation](docs/README.md) | Yes |
| `reference/` | [Read-only material](reference/README.md): the original game and the [decompiled SDK](docs/reference/DECOMPILATION.md) that `src/game` came from | README only |
| `gamedata/` | The game files the engine reads: the original plus soundtrack and extras | No |
| `external/` | Fetched dependencies, with the patched engine in `xash3d-fwgs` | README only |
| `build/` | Build output and logs; safe to delete | No |
| `texture_remaster/` | Working files of the texture research | No |
| `run/` | The runnable game with **your saves and settings** | No |

## Branches

| Branch | What it is |
|---|---|
| [`remake`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/remake) | Default branch: the Remake described here |
| [`feature/unified-renderers`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/feature/unified-renderers) | Ahead of `remake`: adds the OpenGL renderer and the work after it |
| `feature/coop` | Ahead of both: the co-op campaign |
| [`vulkan`](https://github.com/matieo33/gunman-chronicles-vulkan/tree/vulkan) | The base game for a plain install: Vulkan only, stock menu, cheats locked. [Releases](https://github.com/matieo33/gunman-chronicles-vulkan/releases) are made from it |

Workflow: [contributing](docs/development/CONTRIBUTING.md). AI agents: [AGENTS.md](AGENTS.md).

## Rights

Non-commercial fan project. It contains decompiled game code and Valve SDK code, whose rights belong to their owners, and has no licence of its
own. No game data is included ([details](docs/project/DEPENDENCIES.md)).

# Project overview

Gunman Chronicles (2000) is a single-player game on Valve's GoldSrc engine. This project runs it on a 64-bit
[Xash3D FWGS](https://github.com/FWGS/xash3d-fwgs) engine, with an OpenGL renderer (`ref_gl`) or the experimental
Vulkan renderer (`ref_vk`). See [rendering](../rendering/OVERVIEW.md).

A 64-bit engine cannot load the original 32-bit game libraries, so there are two halves:

1. **Engine**: w23's `vulkan` branch of xash3d-fwgs at a pinned commit, plus the patches in `patches/`.
2. **Game**: `gunman.dll` (server) and `client.dll` (client), rebuilt for x64 from decompiled source in `src/game`.

You need your own copy of the game. It is only read; saves and settings go to `run/rewolf`.

## Status (2026-12-22)

| Goal | State |
|---|---|
| 64-bit engine, both renderers and menu | Done |
| 64-bit server and client DLLs | Done; the client includes VGUI through freevgui |
| Playable with Vulkan in raster mode | Done. Several maps, death and reload, level changes were played |
| Menu, console window, subtitles, tank spawning from the 32-bit Remake | Done, built; no systematic play test recorded |
| OpenGL renderer with the Remake's effects | Built; first map and menu pages checked. Not play tested |
| Vulkan hardware ray tracing | Experimental, off by default, lit differently from the classic game |
| Post-processing effects on Vulkan | Ported from OpenGL; not play tested |
| Behaviour comparison with the 32-bit game | Not started |

"Done" means built and run on the development PC (Windows 10, AMD RX 6650 XT). Linux has never been built.

## Repository map

| Path | Contents |
|---|---|
| `src/game/` | Game source. Edit here. `dlls` = server, `cl_dll` = client, `pm_shared` = movement shared by both |
| `src/compat/` | Header forced into every game file, and one client-side stub |
| `patches/engine/`, `patches/ui/` | Changes to the engine, menu and freevgui |
| `patches/renderer/gl/`, `patches/renderer/vk/` | Changes to each renderer |
| `external/` | Fetched dependencies, ignored by Git |
| `scripts/` | Fetch, patch, build, test and stage |
| `tools/` | `dllprobe`, which loads a DLL outside the engine and explains failures |
| `cmake/`, `CMakeLists.txt`, `CMakePresets.json` | Game DLL build |
| `docs/` | This documentation |
| `gamedata/` | Optional: your own copy of the game. Ignored by Git; never commit it |
| `build/` | Generated; safe to delete |
| `run/` | The runnable game. Ignored by Git but **holds saves and settings** |

## Related folders outside the repository

- `sdk-decomps-gunman-chronicles`: the decompilation `src/game` was imported from. Not needed to build.
- `Gunman Chronicles Remake`: the 32-bit OpenGL project that patches 01-04 and 08 come from. Never modified from here.
- `Gunman Chronicles Reverse Engineering project`: annotated Ghidra output, for reference only.

# Gunman Chronicles Vulkan (64-bit)

Goal: run Gunman Chronicles on a 64-bit Xash3D FWGS engine with the experimental Vulkan renderer (`ref_vk`), using the
decompiled `gunman.dll` / `client.dll` sources from `..\sdk-decomps-gunman-chronicles` rebuilt as 64-bit game DLLs.

The existing 32-bit OpenGL work in `..\Gunman Chronicles Remake` is untouched and stays the fallback.

## Why this needs two halves
1. **Engine**: 64-bit `xash.dll` + `ref_vk.dll`. Source: w23's `vulkan` branch of xash3d-fwgs (pinned in `scripts\config.ps1`).
2. **Game logic**: the original `gunman.dll` / `client.dll` are 32-bit, and a 64-bit engine cannot load them.
   They must be rebuilt from the decomp sources as 64-bit DLLs. This is the hard part (see `docs\PORTING_64BIT.md`).

## Layout
- `scripts\`    PowerShell + Python patch scripts: check tools, fetch/patch/build engine, build game DLLs, stage a runnable folder.
- `game\`       CMake project that builds the 64-bit server and client DLLs from the decomp tree.
- `docs\PLAN.md`           milestones, risks, what is verified vs. not.
- `docs\PORTING_64BIT.md`  what was needed to get the decomp running as 64-bit DLLs.
- `tools\dllprobe.c`  loads a DLL outside the engine and reports crashes.
- `src\` (created by script)   engine checkout.  `build\` (created)  outputs.  `run\` (created)  runnable game folder.

## Status
The game runs on the 64-bit Vulkan engine (see `docs\PLAN.md` for the state of each milestone and the known issues).

## Use (double-click, in the project folder)
- `RUN_ME_bootstrap.bat`: first-time install and full build (asks for admin).
- `RUN_ME_rebuild_game.bat`: rebuild the 64-bit `gunman.dll`/`client.dll` and re-stage.
- `RUN_ME_rebuild_engine.bat`: rebuild the engine (applies `scripts\patch_engine.py`) and re-stage.
- `run\play_vulkan_raster.bat`: play in plain raster mode (recommended; ray tracing needs per-map light files Gunman lacks).
- `run\play_vulkan.bat`: play with ray tracing on. Engine log: `run\engine.log`.

The original game folder (`C:\MagiPacks\Gunman Chronicles`) is only read (`-rodir`); configs and saves go to `run\rewolf`.

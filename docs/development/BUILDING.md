# Building

Windows x64 only. First time: [Windows setup](WINDOWS_SETUP.md).

## Quick way

Double-click in the project folder:

| File | Does |
|---|---|
| `RUN_ME_bootstrap.bat` | First time: installs missing tools (asks for administrator rights), fetches, builds, stages |
| `RUN_ME_rebuild_all.bat` | Engine + game DLLs + stage |
| `RUN_ME_rebuild_engine.bat` | Engine, both renderers, menu + stage |
| `RUN_ME_rebuild_game.bat` | Game DLLs + stage |

Then start `run\play_vulkan_raster.bat` or `run\play_opengl.bat`. `run\play_server.bat` is the [co-op server](../architecture/GAME_SERVER.md#co-op).

> Staging a changed `gunman.dll` makes existing saves unusable. Copy `run\rewolf\save` first, or build without staging.

## From a shell

Any PowerShell works; the scripts find Visual Studio themselves.

```powershell
scripts\fetch_deps.ps1                  # external\ (incl. FFmpeg, ~78 MB) and patches; needed once and after changing a pin
scripts\build.ps1 -Target all -NoStage  # build only; run\ is not touched
scripts\test.ps1                        # automated checks
scripts\stage.ps1                       # copy the result into run\
```

If scripts are blocked: `powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -Target all`.

| Script | Notes |
|---|---|
| `build.ps1 -Target all\|engine\|game [-NoStage]` | Writes `build\logs\build_<target>.log`. Stops at the first failure and then does not stage |
| `build_engine.ps1 [-Type debug]` | waf. Output in `build\engine` |
| `build_rtgl1.ps1` | Library of the path tracing renderer, output in `build\rtgl1\dist` |
| `build_game.ps1` | CMake preset `x64`. Output in `build\x64\bin\Release`. Also runs the DLL load tests |
| `stage.ps1 [-GameDir ...] [-RunDir ...]` | Use another `-RunDir` to try a build without touching your saves |
| `build_nodes.ps1 [-GameDir ...] [-RunDir ...]` | Optional, once, after building: builds every map's AI node graph into the run folder, so maps do not stop to do it on the first visit. Takes several minutes |
| `patches.py apply\|check\|refresh <engine dir>` | See [Changing the engine](../architecture/ENGINE_INTEGRATION.md#changing-the-engine) |

On the development PC a clean engine build takes about 50 seconds and the game DLLs about the same.

### Path tracing library

`build_engine.ps1` calls `build_rtgl1.ps1` when `build\rtgl1\dist` is missing or was made from another commit or other patches (`source.txt` there). It applies `patches/rtgl1`, compiles RayTracedGL1 and 50 shaders once, which takes several minutes, and
downloads NVIDIA NRI while configuring. After editing `external/RayTracedGL1`, run `build_rtgl1.ps1` yourself. Licences: [dependencies](../project/DEPENDENCIES.md#fetched-dependencies).

## CMake directly

From an "x64 Native Tools" prompt or in Visual Studio (open the folder), after `fetch_deps.ps1`:

```powershell
cmake --preset x64
cmake --build --preset release --parallel
ctest --preset release
```

Targets: `gunman_server`, `gunman_client`, `freevgui_obj`, `dllprobe`. A Debug configuration builds and loads too:
`cmake --build build/x64 --config Debug`.

The engine is not a CMake target, because it has its own upstream build system
([ADR 0002](../decisions/0002-engine-dependency-management.md)).

## Machine-specific paths

Copy `scripts\config.local.example.ps1` to `scripts\config.local.ps1` (ignored by Git) and set what differs.

### Game folder

The game folder is the one that contains `rewolf\liblist.gam`. `run\` is not one: it holds only the build, saves and settings. `stage.ps1` takes the first of these:

1. `-GameDir`.
2. `$GameDir` in `scripts\config.local.ps1`.
3. `gamedata\` in the project, so `gamedata\rewolf` exists. Git ignores it. Copy your own install there; never commit it.
4. It asks, and saves the answer in `config.local.ps1`. In a non-interactive shell it stops instead.

With the game in `gamedata\`, the launchers use a relative path and keep working when the project folder is moved or renamed. With a game
folder elsewhere they keep its full path, so stage again after moving the game.

### Soundtrack

The music was audio tracks on the game CD. Put your rips in the game folder as `rewolf\media\Track 2.mp3` to `Track 12.mp3`; staging then
writes the playlist and uses track 12 as the menu music.

### Files the retail game does not have

Menu labels come from `src/compat/menu_strings_english.txt`, which staging copies. Staging also adds the cameras in
`src/compat/menu_bgcam.txt` to the menu backgrounds of the game folder, or to those the player has saved with `bgcam_save`. The subtitles
are `src/compat/subtitles.txt`; staging copies them over the ones in the run folder, so edit them in `src/compat`. The 1920 wide HUD text
scheme and fonts, the menu background camera (`scripts/menu_bgcam.txt`), tank models and `controls_modern.cfg` come from the 32-bit
Remake and are not in this repository. Put them in the game folder's `rewolf` (for example `gamedata\rewolf`) to have them.

## Clean build

Delete `build\` and `external\xash3d-fwgs\build\`. Never delete `run\`: it holds saves and settings.

After moving or renaming the project folder no cleaning is needed: the next build starts from scratch by itself.

## Problems

| Message | Cause |
|---|---|
| `PATCHES FAILED: edited by hand` | You changed engine files. Run `patches.py refresh` to keep the changes |
| `hunk ... does not match` | The engine is at another commit than the patches expect, or a patch was edited wrongly |
| waf cannot find MSVC | The variable `NoDefaultCurrentDirectoryInExePath` is set (common in agent shells) and breaks `vcvars64.bat`. The project scripts clear it; do so yourself if you call waf directly |
| `VULKAN_SDK is not set` | Install the SDK, then open a new shell |
| `freevgui is not patched` | Run `patches.py apply external\xash3d-fwgs` |
| Warnings D9035, LNK4070, C4005, C4091, C4251 | Known and harmless |

# Testing

## Automated

```powershell
scripts\build.ps1 -Target all -NoStage
scripts\test.ps1
```

`test.ps1` takes a few seconds and exits with 1 if anything fails.

| Check | Finds |
|---|---|
| Engine matches patches | Engine edits that would be lost because no patch contains them |
| Documentation links | Broken relative links and anchors |
| Engine/game ABI | A shared struct whose fields moved on one side |
| Game DLLs load | Crashes while loading, missing exports (`dllprobe`, through CTest) |
| SPIR-V validation | Invalid shaders |

There are **no automated gameplay or rendering tests**. A passing run does not mean the game works.

## What to test after a change

| Changed | At least |
|---|---|
| `src/game/dlls` | `test.ps1`; new game, save, load, die, change level. Old saves will not load |
| `src/game/cl_dll` | `test.ps1`; HUD, resolution change, weapon switching |
| `src/game/pm_shared` or a weapon file | Both rows above: this code is in both DLLs |
| Co-op rules, level changes, `patches/engine/17` | Two clients on one PC: join, die, respawn, change level, `coop_continue`; then single-player save and load |
| Permissions, `server_admin.cpp`, `patches/engine/22` | Dedicated server and two clients: a plain player tries `give`, `god`, `impulse 101`, `ent_create`, `admin give`; grant, reconnect, change level, revoke; then `god` in single player |
| Headers in `src/game/{engine,common,pm_shared}` | The ABI check must pass; rebuild both DLLs |
| `ref/gl` | `test.ps1`; one indoor and one outdoor map; also with `r_post 0` |
| `ref/vk` | `test.ps1`; one indoor and one outdoor map in raster mode; also `-vkvalidate`, and `r_enhance 0` and `1`. [Compare pictures](VISUAL_TESTING.md) |
| `ref/rt`, `src/compat/rt` | `test.ps1`; menu film, HUD, weapon, flashlight, water; switch to it and back during a game; rename `RayTracedGL1.dll` and start: a message, then the old renderer. `vtest.py shoot --ref rt` for pictures |
| Shaders | SPIR-V validation, then as above |
| `3rdparty/mainui` | Every menu page, change and reload settings |
| `engine/` | Under both renderers: start, new game, save and load, console, clean exit |
| `scripts/`, CMake | Build from a clean clone; stage into a scratch folder with `-RunDir` |

## Smoke test without touching `run/`

```powershell
scripts\stage.ps1 -RunDir D:\Temp\gunman-smoke
Set-Content D:\Temp\gunman-smoke\rewolf\vk.cfg 'rt_force_disable "1"'
```

Then, in that folder:
`xash3d.exe -rodir "<your game folder>" -game rewolf -ref vk -windowed -width 640 -height 480 -dev 2 -log -quietlog +map city1a`.
For OpenGL use `-ref gl`; `vk.cfg` does not matter. The log must reach `Game started` and contain only messages listed in [known issues](../project/KNOWN_ISSUES.md#not-bugs).

## Manual play test

Do it once with `run\play_vulkan_raster.bat` and once with `run\play_opengl.bat`.

1. Menu appears with its background map; settings survive a restart.
2. New game: HUD visible, weapon panel opens, text and subtitles readable (`sub_test`).
3. Fire each weapon; flashlight lights walls.
4. Save, load, die and reload, change level twice.
5. Change the resolution and the window mode; the HUD stays in place.
6. Maps that failed before: `city1a`, `rebar2a`, `rebar2b`, `west3a`, `rust7c` to `rust7d`.
7. Quit. Check `run\logs\engine_verbose.log` for `Error`, `staging exhausted`, `Invalid function pointer`.

## Engine unit tests

Upstream has tests for the renderer's allocator and hash map. The allocator is changed by patch 05, so run them after touching `ref/vk/std`.
**Use a copy of the engine folder**, because this reconfigures its build. In an x64 prompt:

```powershell
python .\waf configure -T release --64bits --enable-tests --sdl2=<path to external\SDL2>
python .\waf build --targets=test_alolcator,test_unordered_roadmap
```

Then run `build\ref\vk\test_alolcator.exe` and `build\ref\vk\test_unordered_roadmap.exe`; exit code 0 means passed. Both passed on
2026-12-21.

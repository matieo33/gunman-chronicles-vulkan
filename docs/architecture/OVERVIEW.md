# Architecture overview

```mermaid
flowchart TD
  exe[xash3d.exe] --> eng[xash.dll engine]
  eng --> fs[filesystem_stdio.dll]
  eng --> menu[menu.dll main menu]
  eng --> ref[ref_gl.dll or ref_vk.dll renderer]
  eng <--> srv[gunman_amd64.dll game server]
  eng <--> cl[client_amd64.dll HUD, input, prediction]
  cl --- vgui[freevgui, linked in]
  fs --> run[(run/rewolf: saves, configs)]
  fs --> data[(retail game folder, read-only)]
```

| Module | Built from | Build system |
|---|---|---|
| `xash3d.exe`, `xash.dll`, `filesystem_stdio.dll` | `external/xash3d-fwgs` + `patches/engine` | waf |
| `ref_gl.dll` | `external/xash3d-fwgs/ref/gl` + `patches/renderer/gl` | waf |
| `ref_vk.dll`, `*.spv`, `rt.meat` | `external/xash3d-fwgs/ref/vk` + `patches/renderer/vk` | waf, glslc |
| `menu.dll` | `external/xash3d-fwgs/3rdparty/mainui` + `patches/ui` | waf |
| `gunman_amd64.dll` | `src/game/dlls`, `src/game/pm_shared` | CMake |
| `client_amd64.dll` | `src/game/cl_dll`, eight weapon files from `dlls`, `pm_shared`, freevgui + patch 07 | CMake |

All modules live in one process. A single-player game runs the server and the client side by side; they communicate through the
engine as if over a network, which is why weapons exist twice (server logic and client prediction).

The boundaries are C interfaces inherited from GoldSrc: versioned tables of function pointers and shared structs. The engine and
the game each have their own headers for them, so **those headers are the most sensitive files in the project**.

- [Engine integration](ENGINE_INTEGRATION.md): loading, interfaces, how to change the engine
- [Game server](GAME_SERVER.md), [Game client](GAME_CLIENT.md), [Shared code](SHARED_CODE.md)
- [UI](UI_INTEGRATION.md): menu, HUD and console
- [Data flow](DATA_FLOW.md): what happens in a frame, a level change and a save
- [Rendering](../rendering/OVERVIEW.md)

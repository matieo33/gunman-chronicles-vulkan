# Known issues

## Open

| Issue | Detail |
|---|---|
| Rebuilding can invalidate saves | Saves store functions as an offset from `GameDLLInit` in `gunman.dll`. Any change that moves code in the server DLL breaks older saves. Client and engine rebuilds are safe. See [64-bit porting](../porting/64BIT_PORTING.md#save-files) |
| Vulkan ray tracing is black | The renderer takes its lights from per-map `.rad` files, which Gunman does not have. Play with `play_vulkan_raster.bat` |
| `vk/patch: Too many map target entities` | Logged 167 times in one run. A `ref_vk` limit; not investigated |
| Vulkan renderer gaps | Custom skyboxes, gamma, screen rotation and others only log `NOT_IMPLEMENTED`. See [Vulkan status](../rendering/vk/OVERVIEW.md) |
| Hidden video options | Overbright, detail textures, texture filtering, water ripples and VBO are OpenGL features and are hidden under Vulkan |
| OpenGL limitations | Ray tracing scope and cost, raw labels on the graphics pages: [OpenGL renderer](../rendering/gl/OVERVIEW.md#limitations) |
| Renderer menu choice does not stick | The launchers pass `-ref`, which wins over Video modes. Use the other launcher |
| First visit to a map is slower | The game builds its own node graph because the shipped 32-bit files cannot be read |
| `/Zc:forScope-` is deprecated | MSVC warns (D9035) that a future version will remove it. The game source depends on it |
| `printf` format mismatches | `src/game/dlls/nodes.cpp` lines 1276, 1885, 1890, 1895, 2008 (C4477, C4474), all in debug output |
| Pointer cast to `int` | `src/game/cl_dll/entity.cpp:653-654`. Only seeds a sine phase; harmless |
| Vulkan device selection | `vk_device_target_id` exists but the code that would use it is disabled. The first device that can be created is used |

## Not verified

- A full playthrough. Known play tests cover a handful of maps.
- Vulkan ray tracing after the ring allocator fix in patch 05.
- A play test with OpenGL: combat, save and load, level changes, resolution change, frame rate.
- The raster flashlight and the other round 9-12 fixes were built; no result of a play test is recorded.
- Multiplayer. Linux. Other GPUs.

## Not bugs

The original 32-bit game shows the same: missing `commandmenu.txt`, `sprites/640hud3.spr`, `glow_aicore_no.spr`,
`joystick.cfg`, `autoexec.cfg`, `userconfig.cfg`, `mainui.cfg`, `maps/*_load.cfg`, `ambience/tr1,tr5,tr6.wav`, the
`sprites/hud.txt` count mismatch and the `sk_MP5_bullet*` skill entries.

Harmless in the log:

- `vgui_support.dll ... not a valid Win32 application`: a 32-bit file in the game folder is probed and skipped.
- `Graph version is 16, expected 25616`: the shipped node graph is rejected on purpose.
- `Error opening .NOD file`, `Couldn't open save data file`: normal on the first visit to a map.
- `Unknown command s_refgain`, `hud_classautokill`, `can't register variable ... already defined`, missing `bluenoise/LDR_RGBA_0.png`.

# Known issues

## Open

| Issue | Detail |
|---|---|
| Rebuilding can invalidate saves | Saves store functions as an offset from `GameDLLInit` in `gunman.dll`. Any change that moves code in the server DLL breaks older saves. Client and engine rebuilds are safe. See [64-bit porting](../porting/64BIT_PORTING.md#save-files) |
| Vulkan ray tracing looks unlike the classic game | Gunman has no `.rad` light data. Light comes from map light entities, the sky and textures named "light" or "lamp", so rooms can be dim or lit differently; the picture is grainy |
| Path tracing: colours paler than OpenGL in places | Coloured lamps mix with bounced light. The orange and blue rocks of `rust2a` are tinted, but less than in OpenGL. `rt_light_color` makes the colours stronger |
| Path tracing: slow first start | About 20 seconds while the driver prepares the shaders; also after a driver update. Later starts take about 5 |
| Path tracing: no DLSS frame generation | Needs a file from NVIDIA that is not fetched. [Details](../rendering/rt/OVERVIEW.md#what-it-supports) |
| Vulkan: a large TriAPI batch is dropped | `vk TriApi: trying to emit more than 1024 vertices in one batch`, logged on `rust8a`. Which effect goes missing is not identified |
| Sounds missing from the game data | For example `ambience/tr1,tr5,tr6` and the `trainride_*` sounds of `city1a`/`city1b`, and the `tank_*` sounds of `mayan0b`. None of the retail, demo, E3 or archive copies searched on 2026-12-22 has them |
| Ceiling patch lighter under OpenGL | In the first room of `rebar2a` OpenGL shows a lighter four-sided area on the ceiling that Vulkan does not. Which one is right is not checked |
| `vk/patch: Too many map target entities` | Logged 167 times in one run. A `ref_vk` limit; not investigated |
| Vulkan renderer gaps | Screen rotation and others only log `NOT_IMPLEMENTED`. See [Vulkan status](../rendering/vk/OVERVIEW.md) |
| Vulkan texture assert, intermittent | Once, while loading a test map: `assert tex->vk.descriptor_unorm != VK_NULL_HANDLE` in `vk_textures.c`, which ends the game session. 14 reruns did not repeat it. Cause unknown; the log now names the texture |
| Hidden video options | Overbright, texture filtering and VBO are OpenGL features and are hidden under Vulkan |
| OpenGL limitations | Ray tracing scope and cost: [OpenGL renderer](../rendering/gl/OVERVIEW.md#limitations) |
| First visit to a map is slower | The game builds its own node graph because the shipped 32-bit files cannot be read |
| `mayan1`/`mayan0b`, and in co-op `mayan3a`/`mayan4` | No common landmark in the map data, so the players start at the first player start and nothing is carried over but gear. These links are outside the normal route |
| `/Zc:forScope-` is deprecated | MSVC warns (D9035) that a future version will remove it. The game source depends on it |
| `printf` format mismatches | `src/game/dlls/nodes.cpp` lines 1276, 1885, 1890, 1895, 2008 (C4477, C4474), all in debug output |
| Pointer cast to `int` | `src/game/cl_dll/entity.cpp:653-654`. Only seeds a sine phase; harmless |
| Vulkan device selection | `vk_device_target_id` exists but the code that would use it is disabled. The first device that can be created is used |

## Not verified

- Path tracing in play. It was tested with scripted runs under half a minute, at 20 fps, on one AMD card (RX 6650 XT): menu, HUD, weapons, flashlight, films,
  saves, renderer changes, missing files, 1920x1080 borderless. Not tested: frame rate without a cap, exclusive full screen, NVIDIA and Intel cards, DLSS,
  how generated frames look, under water, co-op, a long session, clicking through the new menu pages.
- A full playthrough. Known play tests cover a handful of maps.
- Vulkan ray tracing after the ring allocator fix in patch 05.
- Vulkan ray tracing after patch 24: a long session (switching it on and off and one map change passed a 7 second scripted run), `rt_gi_bounces`
  above 1 in play, and graphics cards without `VK_KHR_ray_tracing_pipeline`.
- Vulkan ray tracing after patch 25: play. It was tested with scripted runs of under half a minute, standing still and turning. Not tested: trails behind
  moving characters, doors and the weapon in hand, flickering lights, frame rate without a cap, Balanced and Quality at full 1920x1080, and the
  amount of extra video memory (calculated as about 430 MB at 1920x1080).
- `fps_max` with VSync on: measured at 20 to 30 only. Not tested: values near the refresh rate of the monitor, where VSync sets the pace.
- The ported Vulkan effects in play: dynamic lights, smoke, motion blur, depth of field, sky effects and sky fog.
- `r_enhance` in play: it was tested with still pictures at eight places, one shot fired and one view from under water, always at 20 fps. Not tested:
  movement (flicker of reflections and highlights), frame rate without a cap, other graphics cards, resolution change, Vulkan ray tracing after this change.
- `r_enhance`, known limits: things outside the screen are missing from reflections, and painted texture shadows can look like dents.
- Underwater fog with a player who is actually swimming. It was compared by forcing the water level in a test build.
- A play test with OpenGL: combat, save and load, level changes, resolution change, frame rate.
- The pushable block fix in play, and the scientist crash fix (the crash was not reproduced after the change).
- Raster frame rate in play. [Ray tracing frame rate](../rendering/vk/OVERVIEW.md#frame-rate) was measured standing still only.
- Multiplayer between two PCs or in a long session, and more than two players. Two scripted clients on one PC were used, partly through a relay
  that adds 200 ms delay, jitter and packet loss. Deathmatch was only run with scripted clients.
- The co-op campaign played by people. Every level change of the route was made with two scripted players, but they did not fight or solve
  anything on the way, so a script that stalls with several players could still be there. `trigger_gunmanteleport` was not tried.
- Co-op, 2026-12-23: dragging the window between two monitors by hand (only moved by a script); the
  protection of friendly characters against the tank; admin rights over a real network; an admin key on another Windows account (only a damaged one was tried); ID bans with two different computers.
- How hard `coop_monster_health` 0.5 is in play; only the arithmetic was checked.
- Linux. Other GPUs.

## Not bugs

The original 32-bit game shows the same: missing `commandmenu.txt`, `sprites/640hud3.spr`, `glow_aicore_no.spr`,
`joystick.cfg`, `autoexec.cfg`, `userconfig.cfg`, `mainui.cfg`, `maps/*_load.cfg`, `ambience/tr1,tr5,tr6.wav`, the
`sprites/hud.txt` count mismatch and the `sk_MP5_bullet*` skill entries.

Harmless in the log:

- `vgui_support.dll ... not a valid Win32 application`: a 32-bit file in the game folder is probed and skipped.
- `Graph version is 16, expected 25616`: the shipped node graph is rejected on purpose.
- `Error opening .NOD file`, `Couldn't open save data file`: normal on the first visit to a map.
- `Unknown command s_refgain`, `hud_classautokill`, `can't register variable ... already defined`, missing `bluenoise/LDR_RGBA_0.png`.

# Engine integration

## Interfaces

| Boundary | Entry point | Version | Engine side | Game side |
|---|---|---|---|---|
| Server DLL | `GiveFnptrsToDll`, `GetEntityAPI` | 140 | `engine/server/sv_game.c` | `src/game/dlls/h_export.cpp`, `cbase.cpp:34` (function table) |
| Server entities | One export per entity class (`LINK_ENTITY_TO_CLASS`) | n/a | `sv_game.c` | 440 uses across `dlls/` |
| Client DLL | `Initialize`, `HUD_*`, `CL_*`, `CAM_*`, `IN_*` exports | 7 | `engine/client/dll_int/cl_game.c` | `cl_dll/cdll_int.cpp`, `entity.cpp`, `input.cpp`, `view.cpp`, `hl/hl_weapons.cpp` |
| VGUI | `GetVGUISupportAPI` | 1 | client module probe | freevgui inside `client.dll` |
| Renderer | `GetRefAPI` | 20 | `engine/client/dll_int/ref_common.c` | `ref/vk/vk_rmain.c:676`, `ref/gl/gl_opengl.c` |
| Menu | menu API | n/a | `engine/client/dll_int/cl_gameui.c` | `3rdparty/mainui` |

Paths without a prefix are in `external/xash3d-fwgs` for the engine and `src/game` for the game. The server exports use a `.def`
file (`dlls/hl.def`). Shared struct layouts are checked by `scripts/check_abi.py`.

## Loading and folders

- 64-bit game libraries carry the suffix `_amd64`.
- `-rodir <game folder>` makes the retail install a read-only search path; everything written goes to `run/rewolf`.
- `ref_vk` opens shaders by bare file name, so `*.spv` and `rt.meat` sit in the root of `run/`.
- `rt_force_disable` is read before `+` commands from the command line run. It only works from `run/rewolf/vk.cfg`, where the
  launchers write it.

## Engine changes

| Patch | Contents |
|---|---|
| `engine/01_tank_spawning` | `spawn_tank`, `spawn_block`, menu background camera on the server |
| `engine/02_console_window` | Movable, resizable console: `con_window`, `con_winrect`, `con_winalpha`, `con_winreset`, `bgcam_save` |
| `engine/03_menu_subtitles_engine` | `subtitles.c` (`sub_*`), background map behaviour, no HUD behind the menu, video mode and window state, sound de-duplication (`s_dedupe_ms`, `s_logstart`), `hud_reinit`, startup videos |
| `engine/06_engine_64bit_fixes` | Function names in saves, `-quietlog` |
| `ui/04_mainui_modern` | Modern menu; effects page under both renderers, OpenGL's compute ray tracing page, Vulkan's ray tracing page, field of view slider |
| `ui/07_freevgui_fixes` | freevgui load crash, image loading, seek results |
| `engine/09_crash_dumps_to_logs` | Crash dumps go to `logs/` |
| `engine/14_unheard_sounds_continue` | `s_mix.c`: a sound out of earshot runs on silently instead of being dropped |
| `engine/16_accented_letters` | `cl_font.c`: draws Polish and other Latin letters the game font lacks from their base letter and an accent |
| `engine/17_coop_transitions` | Co-op: level changes that keep the state of the maps (`coop_changelevel`), checkpoints (`coop_save`, `coop_continue`), the pause until everyone has loaded. Single player: `mayan3a` leads to the same place in `mayan4` as `demo7`; any other level without a way back to the last one starts at the player start instead of stopping the game |
| `engine/19_smooth_movers` | Multiplayer: a player on a lift or train moves with it as it is drawn. Before, the view followed the server's 20 updates a second and the lift the interpolated position |
| `engine/20_window_monitors` | Per-monitor DPI awareness version 2, so that a window can be dragged between monitors of different scaling |
| `engine/21_join_dialogue` | Co-op: whoever joins hears the running dialogue from the right second (`SND_RESTORE_ELAPSED`), subtitles follow the sound, `coop_empty_pause` |
| `engine/22_server_security` | `COM_SecureRandom` for seeds and challenges. The rest of the server protection is in `engine/01`, `03` and `17`, which own those files: `SV_Permission`, `SV_MayCheat`, `SV_IsFlooding`, `SV_CheckAutoCheats` |
| `engine/23_turning_movers` | With `engine/03` and `16`: on a turning train or lift in multiplayer, the view turns with the train as it is drawn, not in steps with every server update |
| `engine/26_fps_limit_vsync` | With `engine/03`: `fps_max` also applies while VSync is on. Near the refresh rate VSync sets the pace (`Host_MaxFPS`) |
| `engine/28_path_tracer` | Builds `ref/rt`, flag `ref.path_tracer`. With `engine/03`: the renderer's entry in the list, the reason when one cannot start, `-refprev`, one held frame at level changes. With `engine/19`: the player's own body for `ref_rt` |
| `ui/30_path_tracing_menu` | Pages of the path tracing renderer (`PathTracing.cpp`). Their entries under Video are in `ui/04` |
| `renderer/rt/29_ref_rt` | [Path tracing renderer](../rendering/rt/OVERVIEW.md). `ref/rt` starts as a copy of `ref/gl` of Xash-RT Improved, made by `patches.py` |
| `ui/10_mainui_renderer_restart` | Video modes offers to restart when the renderer changes (command `vid_restart_renderer` in `engine/03`) |
| `ui/12_mainui_no_update` | No "Update" button in the Configuration menu |
| `ui/13_mainui_4k_font` | Font texture page grows to fit large fonts; 4K crashed without it |
| `ui/18_mainui_coop` | Page `CoopCampaign.cpp` under Multiplayer |
| `renderer/vk/05_ref_vk_fixes` | Vulkan: loading screens, late-loaded models, view model depth range, light pool, sky names and custom skies, studio events, staging ring, video textures, gamma, VSync, thumbnails |
| `renderer/gl/08_ref_gl_effects` | OpenGL: post-processing, world lighting, compute ray tracing, decal and texture guards |
| `renderer/vk/11_ref_vk_post` | Vulkan: the post-processing and world lighting port, water ripples, underwater fog, water seen from below |
| `renderer/vk/15_ref_vk_player_weapons` | Vulkan: the weapon model attached to another player |
| `renderer/vk/24_ref_vk_raytracing` | Vulkan ray tracing: shadow rays, bounced light, filter fixes, memory reserved on first use, optional extensions |
| `renderer/vk/25_ref_vk_light_reuse` | Vulkan ray tracing: light picking and reuse (ReSTIR), noise filter over many frames, temporal upscaling. `-vkvalidate_gpu` |
| `renderer/vk/27_ref_vk_enhance` | Shaders of the [enhanced raster path](../rendering/vk/ENHANCED_PATH.md). Its C code is in patches 05, 11 and 24, which own those files |

Renderer patches are kept apart; see [where to add code](../rendering/OVERVIEW.md#where-to-add-or-change-code).

## Changing the engine

The checkout in `external/xash3d-fwgs` is not versioned by this repository. **The patch files are the source of truth.**

1. Edit files in `external/xash3d-fwgs` and test.
2. Write the edits back: `python -I scripts/patches.py refresh external/xash3d-fwgs`. Each file goes back to the patch that already
   owns it. For files no patch owns yet, add `--new patches/engine/19_short_name.patch`.
3. Check and commit: `python -I scripts/patches.py check external/xash3d-fwgs`, then commit the patch files.

The path tracing library works the same way with `external/RayTracedGL1` as the folder; its patches are in `patches/rtgl1`. `01_faster_lighting` adds the
[speed options](../rendering/rt/OVERVIEW.md#where-the-time-goes) and the choice of the FSR version.

Rules the tool enforces: a file belongs to one patch only, and applying never overwrites an edit made by hand. If a build stops
with "edited by hand since the last apply", do step 2, or discard the edit with `apply --force`.

`check` and `refresh` look for edits in the engine and in submodules that already have a patch. The first change to any other
submodule is not detected.

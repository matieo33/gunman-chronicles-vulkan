# Engine integration

## Interfaces

| Boundary | Entry point | Version | Engine side | Game side |
|---|---|---|---|---|
| Server DLL | `GiveFnptrsToDll`, `GetEntityAPI` | 140 | `engine/server/sv_game.c` | `src/game/dlls/h_export.cpp`, `cbase.cpp:34` (function table) |
| Server entities | One export per entity class (`LINK_ENTITY_TO_CLASS`) | n/a | `sv_game.c` | 440 uses across `dlls/` |
| Client DLL | `Initialize`, `HUD_*`, `CL_*`, `CAM_*`, `IN_*` exports | 7 | `engine/client/dll_int/cl_game.c` | `cl_dll/cdll_int.cpp`, `entity.cpp`, `input.cpp`, `view.cpp`, `hl/hl_weapons.cpp` |
| VGUI | `GetVGUISupportAPI` | 1 | client module probe | freevgui inside `client.dll` |
| Renderer | `GetRefAPI` | 20 | `engine/client/dll_int/ref_common.c` | `ref/vk/vk_rmain.c:676` |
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
| `engine/03_video_sound_fixes` | Video mode and window state, HUD layout after resizing, saved renderer name, sound de-duplication (`s_dedupe_ms`) |
| `engine/05_ref_vk_fixes` | Renderer: loading screens, late-loaded models, view model depth range, raster flashlight, light pool, sky names, studio events, custom skies, built-in textures, gamma |
| `engine/06_engine_64bit_fixes` | Function names in saves, staging ring size and diagnostics, ring allocator fix |
| `engine/11_ref_vk_more_fixes` | Renderer: sky brightness, water seen from below, VSync switch, gamma in lightmaps, weapons of other players |
| `engine/14_unheard_sounds_continue` | `s_mix.c`: a sound out of earshot runs on silently instead of being dropped |
| `engine/17_level_change_without_way_back` | `mayan3a` leads to the same place in `mayan4` as `demo7`; any other level without a way back to the last one starts at the player start instead of stopping the game |
| `engine/20_window_monitors` | Per-monitor DPI awareness version 2, so that a window can be dragged between monitors of different scaling |
| `engine/22_server_security` | `COM_SecureRandom` for seeds and challenges |
| `engine/26_fps_limit_vsync` | With `engine/03`: `fps_max` also applies while VSync is on (`Host_MaxFPS`) |
| `ui/04_mainui_video_options` | Hides OpenGL-only video options |
| `ui/07_freevgui_fixes` | freevgui load crash, image loading, seek results |
| `ui/12_mainui_no_update` | No "Update" button in the Configuration menu |
| `ui/13_mainui_4k_font` | Font texture page grows to fit large fonts; 4K crashed without it |
| `ui/08_mainui_no_background_map` | The menu never loads a map behind itself, even if the game folder lists one |
| `engine/09_no_cheats` | `sv_cheats` is read-only and stays 0, also in developer mode |

## Changing the engine

The checkout in `external/xash3d-fwgs` is not versioned by this repository. **The patch files are the source of truth.**

1. Edit files in `external/xash3d-fwgs` and test.
2. Write the edits back: `python -I scripts/patches.py refresh external/xash3d-fwgs`. Each file goes back to the patch that already
   owns it. For files no patch owns yet, add `--new patches/engine/08_short_name.patch`.
3. Check and commit: `python -I scripts/patches.py check external/xash3d-fwgs`, then commit the patch files.

Rules the tool enforces: a file belongs to one patch only, and applying never overwrites an edit made by hand. If a build stops
with "edited by hand since the last apply", do step 2, or discard the edit with `apply --force`.

`check` and `refresh` look for edits in the engine and in submodules that already have a patch. The first change to any other
submodule is not detected.

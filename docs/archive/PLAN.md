> **Archived 2026-12-21.** Kept unchanged below for its investigation detail. Paths and script names are the old ones.
> Current information: [documentation index](../README.md).

# Plan: Gunman Chronicles on 64-bit Xash3D + Vulkan

Status date: 2026-12-21. "Done" means it was built and run on the target PC. Everything else is a plan.

## Where we are
The game runs. Raster mode (RT force-disabled) now plays through city1a, rebar2b, rebar2a and west3a with no crash and exits cleanly
(log of 2026-12-21 02:00, old engine). With the patched engine and DLLs (log 02:14) it also survives the rebar2a graph rebuild and the 1 GB staging ring; no `staging exhausted` line has appeared.
Save/restore needed three fixes (engine function naming, 64-bit function pointer width in the game DLL, 32-bit node graphs); all in, and a short play-test showed no crashes (dying/reloading included).

| # | Goal | State |
|---|------|-------|
| M0 | Toolchain (VS Build Tools, Vulkan SDK, Git/CMake/Python) | Done |
| M1 | 64-bit Vulkan engine (`xash.dll`, `ref_vk.dll`, `menu.dll`, `filesystem_stdio.dll`) | Done (commit `c3c8dad`) |
| M2 | Server DLL x64 (`gunman.dll`) | Done, builds and links |
| M3 | Server loads in the engine | Done (`dlls\gunman_amd64.dll`) |
| M4 | Client DLL x64 with VGUI | Done: freevgui compiled into `client.dll` (`INTERNAL_VGUI_SUPPORT`), engine finds it in the client module |
| M5 | First playable map | Done in raster mode (several maps, death/reload, level changes) |
| M6 | Renderer/content fixes | Open (see Known issues) |
| M7 | Parity with the 32-bit Remake | Open |
| M8a | Remake tier-1 engine patches on Vulkan (modern menu + background map, windowed console, subtitles, tank spawning) | Ported, builds untested (`patches\`, applied by `02_build_engine.ps1`) |
| M8b | Post-FX (bloom, FXAA, grade...) as Vulkan work | Open, after more testing |

## Known issues (from the logs)
0000. **Crash in `GetWeaponData` (`client.cpp:1386`) after a level transition (rust7c -> rust7d), found 2026-12-21 03:18 (FIXED in `patch_decomp.py`, needs `RUN_ME_rebuild_all.bat`)**:
    the SDK save/restore (`util.cpp`) stores arrays of entity pointers (`FIELD_CLASSPTR/EVARS/EDICT`, e.g. `CBasePlayer::m_rgpPlayerItems`) as 4-byte indices in the file, but the restore code also
    advanced the in-memory destination by 4 bytes per element, while 64-bit pointers are 8 bytes: array elements overlapped and the player's weapon list was garbage. `DataEmpty`/`memset` also only covered half
    of such arrays. Now the destination stride and sizes use the real pointer sizes (`gcMemSize`/`gcMemStride`); the file format is unchanged. Saves from older builds are invalid anyway (delete `run\rewolf\save`).
    Sound spam while attacking: not reproducible from the logs (no sound errors); use `s_show 1` in the console and send `engine_verbose.log`.
000. **Crash on death / autosave reload (FIXED; user play-test 2026-12-21 02:20: no crashes seen)**: jump to a 32-bit-truncated address (`0x94C83DA0`) in `DispatchThink`.
    The decomp's `eiface.h` declares `pfnFunctionFromName`/`pfnNameForFunction` with `unsigned long` (32-bit on Win64) and the SDK's
    `FIELD_FUNCTION` save/restore goes through `int *`, so every think/touch pointer was cut to 32 bits on save and restore. Fixed in
    `patch_decomp.py` (`void *` in eiface.h, `WriteFunction(void * const *)`, restore into `void **`). **Saves written by earlier builds
    are corrupt: delete `run\rewolf\save` before testing.** Verified so far (2026-12-21 02:14 log): engine patches applied, 32-bit graphs
    rejected and rebuilt (`Graph version is 16, expected 25616`), `Invalid function pointer` errors gone.
00. **Crash on rebar2a (FIXED, verified in the 02:14 log)**: `CGraph::FindNearestNode` access violation (`nodes.cpp:932`) after
    `Counldn't malloc -1016596480 hash link bytes!`. The original install ships 32-bit `maps/graphs/*.nod` files; they are raw dumps of
    `CGraph`/`CNode`/`CLink` (which hold pointers), so a 64-bit build misreads them, the load fails half-way and leaves a bogus
    "graph present" state. Fix in `patch_decomp.py`: 64-bit graph version number (so the 32-bit files are rejected) and `InitGraph()` on any
    failed load. The game then rebuilds each map's graph itself and saves it under `run\rewolf\maps\graphs` (first visit to a map is slower).
    Any other raw struct dumps? Checked `fwrite`/`LOAD_FILE_FOR_ME`: only nodes.cpp plus two text/list loads. Watch for the first runtime graph build.
0. **Save/restore function naming (FIXED, verified: no `Invalid function pointer` lines)**: the engine looks function names up in the DLL export table; the decomp DLL exports
   only the entity entry points. Fix in `patch_engine.py`: enable the engine's `ofs:<offset from GameDLLInit>` naming as a fallback.
   Side effect: saves are tied to the exact `gunman_amd64.dll` build; rebuilding the game DLL invalidates old saves.
   Test: new game, wait for an autosave, change level (city1a -> next), load the autosave; the "Invalid function pointer" lines must be gone.
1. **Raster crash on New Game** (`VStaging.c:93` staging ring exhausted; not seen again). Mitigated by `scripts\patch_engine.py` (ring 512 MB -> 1 GB, and an
   error line naming the user and request size). If it still fails, the new log line says which
   staging user (image upload, geometry, kusochki) is the one overflowing.
2. **`rt_force_disable` is read before `+` commands**: it only takes effect from `run\rewolf\vk.cfg`. The new launchers write it there explicitly. Written to `vk.cfg` (round 12: it used to go to `video.cfg`, where it was an unknown command, so only a value left in `vk.cfg` by an earlier run applied and `play_vulkan.bat` could never turn ray tracing on).
3. **RT mode is black**: Gunman has no `.rad` light files, so use `play_vulkan_raster.bat` for normal play.
4. **Log noise / renderer gaps**: `Too many lights` / `ran out of light slots` (point-light cap), zero normals in `bandit.mdl` and `cin_mouseship_jets.mdl`, `fonts/font0-2` upload canceled at startup, many `VK ... NOT_IMPLEMENTED` messages (custom sky, etc.). Missing `alpha_sky`/`solid_sky`.
5. **Remake-only features are absent**, as expected, because they are engine patches in the 32-bit tree: modern menu with 3D background,
   `sub_*` subtitles, `con_win*`, `menu_bgsway`, `s_refgain`..., GL post-processing. The log shows them as unknown commands.
6. Harmless: `vgui_support.dll ... not a valid Win32 application` (a 32-bit file in the game folder, probed then skipped), duplicate cvar
   registration warnings, `bluenoise/LDR_RGBA_0.png` missing (generated noise is used).

## Log noise (`-quietlog`, new)
The launchers now pass `-quietlog` (engine patch `GC_QUIETLOG` in `sys_con.c`, same switch name as the Remake). It hides known chatter
(`TalkMonster:`, `Found:`/`Firing:`, `Adding WAD:`, `Lightstyle`, monster AI lines, `loading ...`, ...) and prints any other line at most 3 times,
in `engine.log`, the console window and the in-game console. A replay of the 2,655-line log of 2026-12-21 showed 490 lines. The **unfiltered**
text is always written to `run\engine_verbose.log`. Crash reports and `Host_Error` lines are never filtered. To get the raw log, remove `-quietlog` from the bat.
Known real issue behind the loudest repeat: `vk/patch: Too many map target entities` (167x per run; ref_vk limit, not yet investigated).

## Porting the Remake's engine patches to the Vulkan engine (estimate)
Based on file lists and sizes of `Gunman Chronicles Remake\src_patches` (the patch bodies were not read in full, so treat as an estimate).
- **Tier 1, renderer-independent, should be cheap-to-moderate** (patch-by-patch, each play-tested): `mainui_modern.patch` (18 files under
  `3rdparty/mainui` + `cl_gameui.c`, +759/-193), `console_window.patch` (`engine/client/console.c`, +1082), `subtitles.c` (~600 lines, draws with `FillRGBA`),
  `spawn_tank.patch` (5 server files, +202), small guards, the menu background-map fade. Both engines are the same lineage (Remake build 4279 `8bf7e77`,
  Vulkan fork build 4281 `c3c8dad`), so expect small conflicts plus the usual 32->64-bit fixes. Caveat: the "Graphics effects" menu pages
  (`GraphicsFx.cpp`, `GraphicsExperimental.cpp`) drive GL-only cvars and need rewiring or hiding. ref_vk 2D has `NOT_IMPLEMENTED` gaps that may show up in the new UI.
- **Tier 2, cannot be applied, must be rewritten for Vulkan, the expensive part**: `renderer_all` (+2171 lines in 11 `ref/gl` files: FBO post chain, bloom, SSAO,
  FXAA, grade, vignette, sharpen, world lighting, GL compute ray tracing). ref_vk is a different architecture. Plan: one-time scaffolding (render the scene to an
  offscreen target, then a post-pass chain; shaders already build via glslc), then the simple full-screen effects one at a time (bloom, FXAA, grade, vignette,
  sharpen: moderate each), SSAO and world lighting later (heavier). The GL compute ray tracing should be dropped, not ported: ref_vk already has hardware RT,
  but Gunman has no `.rad` light data, so RT is a separate research item.
- Suggested order: tier 1 menu + console + subtitles first (visible gain, low risk), then post-FX scaffolding with bloom/FXAA/grade.

## Ported Remake patches (M8a, `patches\`)
Applied on every engine build by `scripts\patch_engine_remake.py` (idempotent, atomic per patch, CRLF-safe; a failing hunk prints `PATCH FAILED` and stops the build).
Dry-run applied to a pristine checkout of the pinned commit and syntax-checked with gcc/g++ in the sandbox; **not yet built or run on the PC**.
- `01_tank_spawning.patch`: server side (`spawn_tank`, `bgcam`) from `spawn_tank.patch`.
- `02_console_window.patch`: movable/resizable in-game console (`con_window`, `con_winrect`, `con_winalpha`, `con_winreset`, `menu_bgsway`, `bgcam_save`).
- `03_menu_subtitles_engine.patch`: `subtitles.c` + hooks (`sub_*` cvars, `sub_test`, `sub_reload`; reads `subtitles.txt`), menu background map behaviour (silent, black
  levelshot, camera sway, fade-in until the menu is visible, menu music only), `cl_gameui.c` changes for the modern menu. Left out on purpose: HUD re-init and `r_glow_lights` bits of the Remake `cl_scrn.c` (GL only).
- `05_ref_vk_fixes.patch`: ref_vk: loading screens keep the last gameplay frame (a second render pass with `loadOp = LOAD`, used only while connecting/loading and only for swapchain images that hold a rendered game frame; black if there is none), brush models precached after the map loaded (spawn_tank) are now loaded before the scene instead of failing every frame, `VGUI_SetupDrawing` sets alpha blending.
- `04_mainui_modern.patch`: modern main menu etc. (19 files in `3rdparty/mainui`); the window-corner minimize / X buttons are no longer added to the main menu. The Remake's "Graphics effects" and "Experimental" buttons are removed from the Video menu (the pages still compile but are unreachable), because they drive GL-only cvars that do nothing in ref_vk.

## Settings persistence (fixed 2026-12-21)
Launchers used to overwrite `video.cfg` and re-exec `controls_modern.cfg` plus `-windowed -width -height` on every start, so menu changes were lost. Now: window size and the
modern key binds are applied on the first launch only (`run\rewolf\.first_run`; delete it to re-apply them), `controls_always.cfg` carries the aliases that are not saved,
and `rt_force_disable` replaces just its own line in `video.cfg`. Video options that only exist in ref_gl (VBO, water ripples, overbright, detail textures, filtering) are hidden in the menu.
`devmenu.cfg` still runs every launch (its aliases are not saved), so F1-F5 are re-bound each start. `MAX_WORLD_SOUNDS` 64 -> 256 (`Free Sound List is full!`).

**Missing VGUI images (HUD outline, TEMP title, ammo icons) - cause found 2026-12-21:** freevgui's `FileInputStream` used plain `fopen("gfx/vgui/...tga")`, which only sees the writable
run folder, while the original `vgui.dll` read through the engine file system (which includes the read-only `-rodir` game folder). `patch_freevgui.py` now falls back to `<rodir>/<game>/<name>`
(taken from the command line) and also fixes the inverted `fseek` results. Needs `RUN_ME_rebuild_game.bat` (or `_all`).
Subtitles are cleared whenever all sounds are stopped (map change / load / disconnect). Launchers and rebuild scripts now close their window on success and only pause on an error.

## Video options that are hidden (VBO, water ripples, overbright, detail textures, filtering)
They are ref_gl features (OpenGL state / GL extensions); ref_vk has no equivalent cvars, so the buttons had nothing to drive. Not impossible, but each one is a renderer feature to write:
- overbright / detail textures: part of the lightmap + brush shaders (`ref/vk/shaders`), doable as shader-level options.
- texture filtering: sampler creation in ref_vk (`r_textures.c`), small.
- water ripples (`r_ripple`): a CPU-side dynamic texture effect in ref_gl; needs a Vulkan texture update path.
- VBO: not applicable (Vulkan always uses vertex buffers).
Planned together with the post-processing work (M8b).

## Round 7 fixes (2026-12-21, need `RUN_ME_rebuild_all.bat`)
- **Viewmodel clipping through walls**: `ref_vk` ignored the GL `glDepthRange` hack. `R_DrawViewModel` now queues `VK_RenderSetDepthRange( 0, 0.3 )` before the viewmodel and `( 0, 1 )` after; `VK_RenderEnd` applies it with `vkCmdSetViewport` (raster mode; the viewport is dynamic). Patch 05.
- **Video resolution not saving**: the saved `vid_maximized "1"` made the window start maximized, and a maximized SDL window ignores `SDL_SetWindowSize`, so a resolution picked in the menu did nothing and the old size was saved again. `R_ChangeDisplaySettings` now calls `SDL_RestoreWindow` first when the requested windowed size differs from the maximized size. Patch 03 (`vid_sdl2.c`).
- **HUD offset after a resolution change**: `SCR_VidInit` now schedules `pfnVidInit` of client.dll again a few frames later (passes at 4, 50 and 90 frames), like the Remake build, (REMOVED again in round 9, it hid the HUD). `hud_reinit` console command re-runs it by hand. Patch 03 (`cl_scrn.c`).
- **Sound spam (cause found from the `s_show` screenshot)**: dozens of `xenome_pain1.wav` / `xenome_diesimple.wav` channels, all `ent 1` (= `cl.viewentity`, the player) at the dead xenome's position. That is the client-side studio event path (event 5004 -> `pfnPlaySoundByNameAtLocation`, channel `CHAN_AUTO`, so every call takes a new channel). `R_StudioClientEvents` in `ref_vk` rescans the same frame window every drawn frame once a non-looping animation has stopped (a corpse keeps the same `animtime`, so the `start = -0.01` branch stays on and `end` stays clamped), replaying its sounds at 144 fps. Fix (patch 05, `vk_studio.c`): each entity remembers how far its non-looping sequence was already scanned and never scans the same part twice. Engine safety net (patch 03, `s_main.c`): identical (entity, channel, sound) restarts within `s_dedupe_ms` (default 80, `0` = off) are dropped; `s_logstart 1` logs every started sound. It affects any model with client-side sound events (other monsters and corpses, not only the xenome); sounds from server events (`EMIT_SOUND`, normal channels) were not affected. The `fvox/*` load warnings are separate and harmless (missing damage voice lines).

## Round 8 fixes (2026-12-21, need `RUN_ME_rebuild_all.bat`)
- **HUD partly missing after resizing**: the client's VGUI HUD panels (ammo, metal frame, temperature, ID, death notices) are created once with positions computed from the screen size, so after a mode change they stayed at the old coordinates (off screen when the window got smaller). `patch_decomp.py` now makes `VGui_Startup()` in `cl_dll/vgui_int.cpp` build a fresh `TeamFortressViewport` when `ScreenWidth/ScreenHeight` changed (the old one is detached and hidden, not deleted). The engine's `VGui_Startup` no longer rounds the root panel width up to 640/800/.../1600 (a 1366-wide screen got a 1600-wide root panel).
- **Windowed maximize / minimize**: `vid_maximized` is now taken from the real SDL window flags (the old code cleared it on the move/minimize/restore events that maximizing itself causes, so the maximized state was lost or saved wrongly); minimizing keeps it, restoring re-reads it. While maximized the saved width/height keep the last normal window size, so un-maximizing and the next start return to it. Resize events no longer re-run `VidInit` once per pixel while a window edge is dragged: it runs once, 0.25 s after the size settles (`vid_defer_vidinit`, `VID_FlushDeferredVidInit`).
- **Video menu said OpenGL**: the menu shows the saved `r_refdll`, which an older run had left at `gl` while the launcher starts `-ref vk`. After a renderer loads, the engine now writes the loaded renderer back into `r_refdll`, so the menu shows Vulkan and the config saves `vk`.
Patches: 03 (`vgui_draw.c`, `vid_common.c/.h`, `host_sdl2.c`, `cl_scrn.c`, `ref_common.c`), plus `patch_decomp.py`.

## Round 9 (2026-12-21 03:48 log, need `RUN_ME_rebuild_engine.bat`)
- **HUD hidden at game start (cause found in the log: three `HUD re-initialised` lines right after connect)**: the delayed extra client `VidInit` passes added in round 7 (copied from the Remake) ran after the server had opened the ammo panel. Gunman's `TeamFortressViewport::Initialize()` (called from every `VidInit`) runs `HideVGUIMenu()` and hides the weapon list, so the HUD stayed hidden. The automatic extra passes are removed (`cl_scrn.c`); the single `VidInit` per mode change remains, and `hud_reinit` still exists for manual use. Patch 03.
- Zero vertex normals (`xenome.mdl`, `computergibs.mdl`, `cin_mouseship_jets.mdl`: vertices that belong to no triangle) now get a valid fallback normal and no longer log. Patch 05 (`vk_studio.c`).
- Reviewed the rest of the log: `Could not load sound ambience/tr1,5,6`, `tube/tubecritter_hit2`, `ambience/training_wind_stops`, `range/impacts` are missing in the original install (cut content); `Error opening .NOD file` / `Couldn't open save data file save/cityNN.HL1` are the normal first visit of a map (the graph is built and saved); `Unknown command s_refgain/...`, `hud_classautokill`, `rt_force_disable` are harmless ordering warnings; `VK NOT_IMPLEMENTED ...` lines are renderer gaps without visible effect.
- **Light pool full (`Too many lights, MAX_POINT_LIGHTS=256`, `Cluster ... ran out of light slots`, throttle counters in the millions) - this one was a real bug, not noise**: the ray tracing light system ran in raster mode too. `RT_LightsFrameBegin()` (which drops last frame's dynamic lights) is only called for ray traced frames, but the player flashlight (`RT_LightAddFlashlight`, every frame while `EF_DIMLIGHT`) and `RT_LightsFrameEnd()` (muzzle flash / explosion dlights and elights) added their lights every raster frame, so the pool and the per-cluster slots filled up within seconds. Fix (patch 05): no flashlight and no dynamic-light work/upload unless the frame is ray traced (`vk_frame.rtx_enabled`); and without ray tracing support (`vk_core.rtx` false, which `rt_force_disable` causes) the static RT light data is not built at all (`.rad` loading, static point lights, `light` map entities), which also removes the `No RAD files loaded` and `Too many lights entities in map` errors. Ray tracing mode itself is unchanged.
- **Sky on interior maps (rust7c has no sky)**: `R_TextureSetupSky` now treats an empty or non-printable sky name (after a save load the engine's name buffer held garbage, `couldn't load "????"`) as "no sky" and goes straight to the default sky instead of trying to load a skybox with that name. Patch 05 (`r_textures.c`).
- **Flashlight in raster mode (round 11)**: the old flashlight was a ray-tracing light only, so in raster mode (`rt_force_disable`) it showed nothing once the pool bug was fixed. Raster now has a spotlight in `brush.frag`: the brush UBO gained `model` (for world position) and `flash_pos/dir/color`; `RT_LightAddFlashlight` fills it through `VK_RenderSetFlashlight()` when ray tracing is off (cone 10/30 degrees, 900 unit range, no normals so it is a flat add on top of the lightmap). `vk_scene.c` sets it before the world is drawn. Applies to brush and studio draws. Only the last flashlight set per frame is used (the local player's). Not compiled/tested yet: shaders were checked by eye only. Patch 05 (`vk_render.c/.h`, `vk_light.c`, `vk_scene.c`, `shaders/brush.vert/.frag`).
- **Crash in ray tracing mode on city1a (round 12 logs 04:21 and 04:27)**: `staging exhausted: user=rt lights buffer request=28160000 ... head=751800 tail=7755644`, with exactly the same head/tail at a 1 GB and at a 2 GB ring, and only 751,800 bytes actually allocated that frame, so memory size was NOT the cause (the 2 GB experiment is undone: `GC_STAGING_UNDO2GB`, back to 1 GB). Real cause: a bug in the upstream ring allocator. `aloRingFree(tag)` trusts the frame tag. The map load leaves two frames in flight with the same tag (head = 7,755,644). The first free resets the ring (head = 0), the second, stale, free then sets `tail` to 7,755,644, which is beyond the live data, so the ring believes everything outside [head, tail) is in use and only ~7 MB is free, whatever the ring size. Raster never asks for more than 7 MB at once so it never noticed; the first ray traced frame uploads a 28 MB light grid and fails. Fix (`patch_engine.py`, `GC_RING_STALE_FREE`, `std/alolcator.c`): a free with a tag newer than `head` is ignored while the ring is not wrapped. `GC_STAGING_DIAG2` stays (logs per-user allocation counts when staging runs out). Needs `RUN_ME_rebuild_engine.bat`.

## Roadmap: one game, two renderers (scoped 2026-12-21, not started)
Goal: one 64-bit game that ships both `ref_gl` (the Remake's OpenGL look) and `ref_vk`, one Video settings category for both, a renderer switch, quality presets, and Low/Medium/High ray tracing presets on Vulkan.
**Findings:** the Vulkan engine tree already contains `ref/gl` (stock 64-bit capable; our build just does not stage `ref_gl.dll` yet). The menu already lists the installed renderers and switches by writing `r_refdll` (a switch needs a restart, the menu already knows this). Each renderer keeps its own archived cvars (`opengl.cfg`, `vk.cfg`), and those cvars are unlinked when a renderer unloads, so shared settings must be defined with identical names in both renderers. The Remake graphics patch is `renderer_all_2026-12-20e.patch` (about 2,400 lines, 11 `ref/gl` files, engine build 4279 vs 4281 here). The game DLLs are shared (same decomp), so the 32-bit Remake can be retired as a runtime; its folder stays as the untouched reference/fallback.
| Phase | Work | Size | Risk |
|---|---|---|---|
| R1 | Build and stage `ref_gl.dll` (64-bit), apply the Remake renderer patch to `ref/gl`, resolve conflicts (4279 -> 4281), launcher takes `-ref gl|vk` from the saved choice | Medium | Patch conflicts; GL compute RT needs GL 4.3 |
| R2 | One Video page: renderer selector (restart), display/mode/vsync, quality preset (Low/Medium/High/Ultra/Custom), Custom opens the effect sliders. Controls bind to shared cvar names; a `r_gfx_caps` bitmask from each renderer hides what it does not support | Medium | Menu work only, testable early |
| R3 | RT presets on Vulkan, shown only when `rt_capable`: map Low/Medium/High to existing cvars (`rt_bounces` 1/2/3, `rt_denoise_gi_by_sh`, `rt_separated_reflection`, `rt_spatial_reconstruction`, `rt_disable_gi`) and probably a render-scale factor | Small | RT looks dark without `.rad`; the presets only matter once RT lighting is acceptable |
| R4 | Vulkan feature parity with the GL effects (post-FX framework, bloom/FXAA/colour, then depth-based effects, ripples, smoke, bump, flashlight cone) | Large (the post-FX work scoped earlier) | Shader port; exact pixel parity is not realistic, close visual parity is |
| R5 | GL-only items: the Remake `r_rt_*` / probe GI compute options stay GL-only (or are dropped); Vulkan uses hardware RT instead | Small | None |
Order: R1 and R2 first (the GL look comes back inside the 64-bit game and the menu is unified), R3 next, R4 over several rounds. Until R4 lands, the Vulkan side simply hides the effect controls it does not implement.
Open questions: whether to auto-restart the game on a renderer switch (launcher loop) or ask the player to restart; whether GL RT options should stay visible.

## Not bugs (same in the original 32-bit game)
`commandmenu.txt` is absent in the original install (the 32-bit run logs the same "Unable to open commandmenu.txt"), so is
`sprites/640hud3.spr` / `glow_aicore_no.spr` (cut content), `joystick.cfg`, `autoexec.cfg`, `userconfig.cfg`, `mainui.cfg`, `maps/*_load.cfg`,
`ambience/tr1,tr5,tr6.wav`, the `sprites/hud.txt` count mismatch, and the `sk_MP5_bullet*` skill entries.

## Working rules
- The original game folder (`C:\MagiPacks\Gunman Chronicles`) is read-only to this project (engine `-rodir`); output goes to `run\rewolf`.
- The 32-bit project `..\Gunman Chronicles Remake` and the decomp tree are never modified; source changes are patched copies
  (`patch_decomp.py`, `patch_freevgui.py`, `patch_engine.py`).
- The engine commit is pinned in `scripts\config.ps1`.

## How to rebuild
- Everything (engine + game DLLs): `RUN_ME_rebuild_all.bat`. Game DLLs only: `RUN_ME_rebuild_game.bat`. Engine (applies engine patches): `RUN_ME_rebuild_engine.bat`. First-time everything: `RUN_ME_bootstrap.bat`.
- Play: `run\play_vulkan_raster.bat` (recommended) or `run\play_vulkan.bat` (RT). Logs: `run\engine.log`.

## Next
1. Run `RUN_ME_rebuild_engine.bat` (adds `-quietlog` and the cleaned controls cfg), play, check `engine.log` is short and `engine_verbose.log` is complete. `+attack2` (obsolete Remake key setup) is removed: `04_stage_run_folder.ps1` writes a cleaned `controls_modern.cfg` into `run\rewolf` (the original stays untouched).
2. Run `RUN_ME_rebuild_engine.bat` for the ported Remake patches (M8a) and test: menu + background map, console window (`~`), subtitles (`sub_test`), `spawn_tank`.
   Post-FX (M8b) comes after further testing.
3. Compare behaviour against the 32-bit build with the `rdump_*` tooling.

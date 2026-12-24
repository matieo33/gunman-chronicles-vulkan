# Changelog

Work before 2026-12-21 (Git history starts that day) is summarised from the archived
[PLAN.md](../archive/PLAN.md), which has the full reasoning for each fix.

## 2026-12-24: release v0.2.0

- First release with ready-made builds. New since `v0.1.0`: the entry below.

## 2026-12-24: fixes from `remake`

**Saves made with an earlier `gunman.dll` do not load.**

- Fixed: crash when a scientist looked for friends, crash at startup at 3840x2160, and the game stopping on the way from `mayan3a` to `mayan4`.
- Pushable blocks move the same at any frame rate and pulling them cannot launch the player (`sv_pushfix`, default 1).
- Long sounds such as dialogue no longer stop for good when the player is out of earshot for a moment.
- Vulkan: the sky was too dark, the built-in textures had wrong colours, and the water surface was not drawn when seen from below. Custom skies,
  the gamma setting and the VSync switch work. The weapons of other players are drawn.
- `fps_max` also works while VSync is on.
- The window can be dragged between monitors with different scaling.
- `map city2a` starts with a HUD and `map city1b` with a moving train.
- Multiplayer: two players who join in the same second no longer get the same random numbers; a long unknown command cannot overflow a buffer.
- The "Update" button is gone from the Configuration menu.
- `build.ps1 -Target game` works after the project folder was moved.

## 2026-12-22: branches renamed

- `release` is now `vulkan` (the base game) and `main` is now `remake` (custom features, still the default). Older entries use the old names.

## 2026-12-22: game folder can be anywhere

- No default game path. `stage.ps1` asks for the folder the first time and saves it in `scripts\config.local.ps1`.

## 2026-12-22: two versions

- The README describes the two versions: `release` (original) and `main` (Remake).

## 2026-12-21: `release` branch

- Removed the custom features: modern menu, background map, console window, subtitles, `spawn_tank`, `-quietlog`, modern key binds, the added debug commands (`hud_reinit`, `s_logstart`).
- The menu no longer loads a background map.
- `sv_cheats` is locked at 0 and the launchers no longer pass `-console`.
- First start applies the game's own default keys; the menu has its own English labels.
- Kept the fixes and the raster flashlight. Patches 01 and 02 deleted; 03 and 04 reduced and renamed.
- Game DLL source unchanged.

## 2026-12-21: repository published

- The project owner decided to make the repository public. Documentation adjusted; no licence added.

## 2026-12-21: repository restructuring

- Project put under Git. Original layout tagged `baseline-original-layout`.
- Game source moved into the repository (`src/game`) with the 64-bit fixes applied.
- All engine, menu and freevgui changes are patch files, handled by `scripts/patches.py`.
- Root CMake project with presets and explicit source lists. SDL2 pinned with a checksum. Visual Studio found
  automatically. A failing step now always stops the build before staging.
- Automated checks in `scripts/test.ps1`: patches, documentation links, engine/game ABI, DLL loading, SPIR-V.
- Documentation rewritten and split by topic; decision records added.
- No change to game or renderer behaviour. `gunman.dll` has the same code addresses as before, so saves stay valid.
- Smoke test: staged to a scratch folder, `city1a` loaded in raster mode and ran for 35 seconds with only known log messages. No play
  test.

## 2026-12-21: before the restructuring

Rounds 11-12
- Ring allocator: ignore stale frees. This was the cause of the ray tracing crash on city1a (patch 06).
- `rt_force_disable` is written to `vk.cfg`; `video.cfg` never worked.
- Flashlight in raster mode, as a spotlight in `brush.frag` (patch 05).

Round 9
- HUD no longer hidden at game start: automatic extra `VidInit` passes from round 7 removed.
- Ray tracing light system no longer runs in raster mode; it filled the light pool within seconds.
- Fallback normals for unused model vertices; garbage sky names after loading a save are treated as "no sky".

Round 8
- HUD panels rebuilt after a resolution change. Window maximise and restore state saved correctly.
- `r_refdll` follows the renderer that was actually loaded.

Round 7
- View model no longer clips into walls (depth range). Resolution changes in a maximised window work and are saved.
- Corpses no longer replay their animation sounds every frame. `s_dedupe_ms` and `s_logstart` added.

Earlier
- Remake features ported: modern menu with background map, console window, subtitles, `spawn_tank`.
- Save/restore fixed for x64: function pointers, function naming, arrays of entity pointers.
- 32-bit node graph files rejected and rebuilt. Sound list 64 -> 256 entries. `-quietlog`.
- VGUI images load from the read-only game folder. Menu settings persist between launches.
- Client DLL with freevgui; server DLL; engine build.

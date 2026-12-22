# Changelog

Work before 2026-12-21 (Git history starts that day) is summarised from the archived
[PLAN.md](../archive/PLAN.md), which has the full reasoning for each fix.

## 2026-12-22: menu text, logs folder, renderer restart

- Menu labels no longer show raw names: staging installs the string file.
- Engine logs and crash dumps go to `run/logs/`.
- Changing renderer in Video modes restarts the game and returns there. New launcher `play.bat`.
- Fixed: Vulkan was missing from the renderer list (the code tested a macro the build does not define).

## 2026-12-22: game inside the project folder

- `stage.ps1` uses a copy of the game in `gamedata\` (ignored by Git) when no other game folder is set.

## 2026-12-22: OpenGL and Vulkan in one project

- The OpenGL Remake's renderer effects and its two graphics menu pages are in this build. New launcher: `play_opengl.bat`.
- Renderer patches are in `patches/renderer/gl` and `patches/renderer/vk`; `patches.py` enforces the split. Vulkan pages moved to
  `docs/rendering/vk`.
- Not brought over from the 32-bit Remake: glow lights (`r_glow_lights`, an engine feature) and the `pm_trace.c` log filter.

## 2026-12-22: branches renamed

- `release` is now `vulkan` (the base game) and `main` is now `remake` (custom features, still the default). Older entries use the old names.

## 2026-12-22: game folder can be anywhere

- No default game path. `stage.ps1` asks for the folder the first time and saves it in `scripts\config.local.ps1`.

## 2026-12-22: two versions

- The README describes the two versions: `main` (Remake) and `release` (original).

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

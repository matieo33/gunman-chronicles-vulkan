# Changelog

Work before 2026-12-21 (Git history starts that day) is summarised at the end. The full
reasoning for each of those fixes is in `docs/archive/PLAN.md` in Git history (commit `291ed8c`).

## Unreleased: path tracing renderer

- New third renderer, "Path tracing", from Xash-RT Improved: all light is traced, with FSR 4 upscaling, FSR frame generation, two noise filters, light in
  the air and more. Choose it under Video modes. OpenGL and Vulkan are unchanged. [Details](../rendering/rt/OVERVIEW.md).
- Video has three pages for it: Path tracing (with quality presets), Lighting and Picture. They are saved in `rt.cfg`, apart from the other renderers.
- A renderer that cannot start now says why, and the game goes on with the one used before.
- Water, lava, lamps and glass of Gunman's maps have materials for it (`src/compat/rt`). The glowing textures were found again from the lightmaps of the maps.
- Its lamps and sun have the colours of the map, holograms are see-through, and muzzle flashes and beams are as bright as under OpenGL.
- Faster: bounced light is traced for half the pixels and shared with their neighbours, its second bounce uses one ray, and the light grid is refreshed in
  halves. On the test card a frame takes 5 to 7 ms less, with no difference that could be seen. "FSR version" 3.1 in the menu saves another 4 to 5 ms, with rougher
  edges in motion; the Performance preset uses it. [Measurements](../rendering/rt/OVERVIEW.md#where-the-time-goes).
- Fixed: flames made of a model, such as the engines of the ships in `city1a`, were solid black.
- Fixed: Vulkan stopped with `assert slot->refcount == 0` on quit after a film in the menu. The renderer had no texture for films and used the slot for "no texture".
- The build needs about 1.5 GB more in `external/` and `build/`; the library is built once. [How](../development/BUILDING.md#path-tracing-library).

## Unreleased: better subtitles

- The subtitles of the Source version of this project replace the old ones: 686 sounds have a text instead of 510, many mishearings are
  corrected, and more long lines appear phrase by phrase. They are now in the repository (`src/compat/subtitles.txt`) and staging copies them.
- A line can name a speaker other than the usual one of its folder, and the speaker can change within a recording.
- A line that starts twice at once is shown once, also if its first phrase is short.

## Unreleased: enhanced look for Vulkan

- New `r_enhance` (default 1) for Vulkan without ray tracing: relief and highlights on surfaces, smoother baked light, moving and reflecting water,
  reflections on metal, better ambient occlusion and bloom, and bright places that keep their detail. `r_enhance 0` is the old picture.
  [Details](../rendering/vk/ENHANCED_PATH.md).
- `tools/visual_test`: repeatable screenshots for comparing renderer changes. [How](../development/VISUAL_TESTING.md).

## Unreleased: cooler and faster texture converter

- The converter cuts the AI models into short pieces and predicts the hotspot temperature before each one. The peaks are lower and it is a little
  faster, with the same pictures. The CPU limit is now 85 C, and a warm CPU slows the graphics card instead of stopping it.
  [Details](../research/TEXTURE_REMASTER.md#converter).

## 2026-12-24: release v0.2.0-remake

- First release of the Remake with ready-made builds. It holds everything below.

## 2026-12-24: branches merged

- `feature/coop` is merged into `remake`, and `feature/unified-renderers`, which it contained, is gone. Fixes that apply to the base game were copied
  to `vulkan`.
- The rejected upscaling models and the working files of the texture tests are no longer on the owner's disk ([how to get them back](../research/TEXTURE_REMASTER.md#models-on-disk)).

## 2026-12-23: level changes without a way back

- Fixed: walking from `mayan3a` to `mayan4` stopped the game with "Can't find connection". The player now
  arrives at the matching place, as from `demo7`.
- From `mayan1` to `mayan0b`, which have no place in common, the player arrives at the start of the level with the weapons.

## 2026-12-23: sharper and brighter ray tracing, menu backgrounds

- Fixed: the filters of patch 25 made the picture blurry and removed small shadows.
- Fixed: shade was too dark with the Quality preset, and where bounced light was reused.
- Four views of the anti-aircraft site (`mayan1`) as menu backgrounds. Staging adds them to the lists that are already there.

## 2026-12-23: frame rate limit with VSync

- `fps_max` also works while VSync is on. Before, it was ignored then. `fps_max 0` leaves the limit to VSync.

## 2026-12-23: Vulkan ray tracing, light reuse and upscaling

Settings and timings: [Vulkan renderer](../rendering/vk/OVERVIEW.md#ray-tracing).

- One shadow ray per pixel to a well chosen light instead of one to every light nearby (`rt_restir`).
- Bounced light is reused between pixels and frames (`rt_restir_gi`).
- A noise filter that collects light over many frames (`rt_temporal_filter`).
- Smooth edges, and upscaling from earlier frames for `rt_render_scale` below 1 (`rt_upscale`, `rt_sharpness`).
- Ray tracing images are created with the first ray traced frame, not at startup.
- Fixed: after ray tracing was switched off, the sky image was read in the wrong Vulkan image layout.
- `-vkvalidate` no longer checks inside shaders, which reset the graphics driver with ray tracing. `-vkvalidate_gpu` adds that.

## 2026-12-23: Vulkan ray tracing fixes

- Bright surfaces keep their detail instead of clipping to white (`rt_tonemap`, on by default).
- Light bounced off surfaces lit by lamps had the wrong strength: only a part of each lamp was used, at twice its area.
- The noise filter read past the end of its table and was off centre.
- Less wasted work: filtering of indirect light while it is off, matrices inverted for every pixel, two rays per shadow instead of one.
- `rt_gi_bounces` (1 to 8, default 1) sets the number of light bounces. `rt_bounces`, which did nothing, is gone.
- 640 MB of video memory are reserved when ray tracing is first used, not whenever the graphics card supports it.
- Ray tracing no longer requires two Vulkan extensions that it does not use.

## 2026-12-23: co-op shortcuts

- `stage.ps1` also writes `coop_host.bat` and `coop_join.bat`. A separate run folder for co-op is no longer needed.

## 2026-12-23: co-op, turning trains

- On a train that turns, the view of a player in multiplayer turns smoothly with it. Before, it jumped by up to 3.4 degrees with every server update.

## 2026-12-23: co-op, admin keys and bans

- Admin rights use a key pair. The secret never leaves the player's computer and is encrypted for the Windows account. Levels granted before have to be
  granted again.
- `admin banid`, `bans` and `unbanid`: bans by hardware ID, kept over a restart. Mutes go by the ID too.
- Weapons from an admin or a cheat are no longer handed to players who join later.
- Existing saves and co-op checkpoints do not load with the new `gunman.dll`.

## 2026-12-23: co-op, server authority and synchronisation

Guide: [running a co-op server](../development/SERVER_ADMINISTRATION.md).

- Lifts and trains no longer stutter for the players on them.
- Whoever joins hears the dialogue that is running, from the right second. Subtitles follow the sound instead of a clock of their own.
- An empty co-op server waits, so the opening is not missed (`coop_empty_pause`).
- New players get the weapons of the team or of the campaign so far, none at the very start (`coop_start_weapons`, `coop_banned_weapons`).
- Permission levels and admin commands with `admin help`. Players without rights can no longer cheat; `-dev` does not switch `sv_cheats` on in multiplayer.
- Friendly characters cannot be hurt by players (`coop_protect_friends`).
- Flood protection, chat limit, logging of refused commands and wrong passwords.
- Fixed: two players who joined in the same second both hung, because their games drew the same random numbers.
- Fixed: a buffer overflow in the server by a long unknown command, and a ghost player left by someone who disconnected while joining.
- The co-op page of the menu has the new settings as checkboxes.
- The game window can be dragged between monitors with different scaling.
- Existing saves do not load with the new `gunman.dll`.

## 2026-12-23: documentation review

- Removed the superseded `docs/archive` and the co-op feasibility study, and cut the texture research down to its results and how to repeat them.
- Corrected outdated branches, patch numbers, counts and paths.

## 2026-12-22: co-op campaign, whole route

Details: [game server](../architecture/GAME_SERVER.md#co-op).

- Level changes in co-op keep doors, monsters and story progress, and the team arrives at the exit it left through instead of the map's start.
- The opening train keeps going; whoever loads later, joins or respawns there lands on it.
- Checkpoints: a campaign can be continued on another day, a lost level restarts from the last one, and a player who rejoins gets their gear back.
- Cutscenes, item scripts, teleports and messages now act on the whole team. The tank comes along to the next level.
- Lag compensation for shots at monsters. Monsters withstand more with more players.
- Menu page Multiplayer > Co-op campaign. A warning when players have different builds. `play_server.bat continue`; its default map is now `city1a`.
- Vulkan draws the weapons of other players.
- Chat and console show Polish letters.
- Existing saves do not load with the new `gunman.dll`.

## 2026-12-22: co-op campaign, respawn options and dedicated server

- New server options: respawning on or off, a delay, a limit per level, and losing a weapon on death that others can pick up. Dead players watch
  a teammate meanwhile. When nobody is left, the level restarts ([details](../architecture/GAME_SERVER.md#co-op)).
- `stage.ps1` writes `play_server.bat`, a dedicated co-op server, and its settings `coop.cfg`.

## 2026-12-22: co-op campaign, loadouts

- In co-op, weapons, their customization, ammo, health and armor now carry over to the next level
  ([details](../architecture/GAME_SERVER.md#co-op)). Players keep their weapons and ammo when they
  die. A mission failure restarts the level with what they entered it with.
- Existing saves do not load with the new `gunman.dll`.

## 2026-12-22: co-op campaign, first step

- `coop 1` with more than one slot now has its own rules ([game server](../architecture/GAME_SERVER.md#co-op)): players start together with fists and
  Gauss pistol, pass through each other and each other's shots, and cannot hurt each other. They can still hurt themselves.
- Fixed in co-op: server crash when a level exit or a `player_speaker` narration ran while the first player slot was empty.
- In co-op a mission failure restarts the map instead of loading a single-player save.
- Existing saves do not load with the new `gunman.dll`.
- Long sounds such as dialogue no longer stop for good when the player is out of earshot for 0.1 s: they run on unheard and can be
  heard again on return. Engine change, also in single-player.

## 2026-12-22: cleanup after the folder rename

- Fixed: `build.ps1 -Target game` failed after the project folder was renamed, because CMake refuses a cache made in another folder. The
  script now notices and configures from scratch.
- Fixed: the launchers pointed at the old folder. With the game in `gamedata\` they now use a relative path. Existing launchers in `run\`
  change at the next staging.
- The original game and the decompiled SDK moved to `reference/`, which Git ignores ([decision 0006](../decisions/0006-local-reference-material.md)).
- README and AGENTS.md rewritten; branches explained in [contributing](../development/CONTRIBUTING.md#branches). Research documents
  moved to `docs/research/`; the audit and cleanup report of 2026-12-21 moved to `docs/archive/`.
- `make_converter.py` takes the game folder as an argument instead of a fixed path.

## 2026-12-22: texture remaster, research and test

- `tools/texture_remaster` unpacks the original textures, measures how the maps use them, tests upscaling models on 24 of them and takes
  before and after pictures in a separate copy of the game. `make_converter.py` builds a stand-alone
  converter with temperature control for the whole library. No textures are shipped and no production run has been made; see the
  [plan and results](../research/TEXTURE_REMASTER.md#test-results).

## 2026-12-22: 4K startup crash

- Fixed: the game crashed at startup at 3840x2160, because the menu title font did not fit its texture page.

## 2026-12-22: soundtrack, render scale, settings

- Music: staging uses CD track rips (`Track N.mp3`) for the maps' tracks and plays track 12 in the main menu.
- Ray tracing has a "Render scale" setting (`rt_render_scale`, menu: Video, Ray tracing).
- Fixed: keys bound to F2-F10, Insert, Home and End were unbound at every launch. No launch changes key binds now.
- The debug menu (F1) is listed on the Controls page and its key can be changed.
- The HUD is no longer drawn behind the in-game menu.
- New `scripts/build_nodes.ps1` builds all node graphs in advance.

## 2026-12-22: direct map loads, menu

- Fixed: `map city2a` (as from the F1 menu) started without a HUD. The map's one-time toggle is meant to show it after the train ride.
- Fixed: `map city1b` left the train, and so the lift, parked. It now starts by itself; arriving from `city1a` is unchanged.
- The "Update" button is gone from the Configuration menu (patch `ui/12`).
- Saves made before this build do not load.

## 2026-12-22: flashlight, videos, settings, ray tracing page

- The flashlight is Half-Life's again (the engine's distance-faded light) in both renderers. The shader cone and `r_flashlight` are gone.
  It did not appear at all on Vulkan.
- Intro and menu videos play: the engine is built with FFmpeg, and Vulkan can update video textures.
- Vulkan: gamma and brightness, the VSync switch, custom skyboxes, save thumbnails the same size as OpenGL's. Fixed: the sky was too
  dark, black built-in textures were white, eye adaptation washed out the first seconds.
- Vulkan: a "Ray tracing" menu page, off by default. Lamp textures emit light; brightness and fill light are new.
- Field of view slider (`default_fov`, saved).
- `sv_pushfix` (default 1): pushable blocks move the same at any frame rate and pulling them cannot launch the player.
- Fixed: a crash when a scientist looked for friends (read past the end of a list). Saves made before this build do not load.

## 2026-12-22: OpenGL's effects on Vulkan

- Vulkan now has OpenGL's post-processing, world lighting, per-pixel lights, flashlight cone, denser smoke and quality presets, and the
  "Graphics effects" menu page.
- Water ripples and underwater fog ported. Fixed: the water surface was not drawn when seen from under water.
- Effect, ripple and fog settings are shared between the renderers.

## 2026-12-22: in-game menu and renderer restart

- The game stays visible, dimmed, behind the in-game menu (`ui_renderworld` no longer matters).
- Changing renderer during a game saves, restarts, reloads and reopens Video modes. `engine_verbose.log` is kept over the restart.
- Fixed: a restart on the first launch ran the default binds again and undid changed controls.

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

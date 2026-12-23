# Game server (`gunman.dll`)

Source: `src/game/dlls`, 126 files listed in `src/game/dlls/CMakeLists.txt`. The structure is the Half-Life SDK's.

| Area | Files |
|---|---|
| Engine interface | `h_export.cpp`, `cbase.cpp` (function table, dispatch), `client.cpp` (connect, commands, weapon data), `game.cpp` (cvars) |
| Base classes | `cbase.h`, `animating.cpp`, `basemonster.h`, `monsters.cpp`, `schedule.cpp`, `defaultai.cpp`, `squadmonster.cpp`, `talkmonster.cpp` |
| Player | `player.cpp`; registers the user messages the HUD listens to |
| Gunman weapons | `gausspistol.cpp`, `shotgun.cpp`, `minigun.cpp`, `beamgun.cpp`, `dml.cpp` + `dmlgrenade.cpp` + `dmlrocket.cpp`, `spchemicalgun.cpp`, `fists.cpp` |
| Gunman vehicles | `vehicletank.cpp`, `vehicletankbsp.cpp`, `monstertank.cpp` |
| Gunman creatures | `bandit.cpp`, `xenome.cpp`, `raptor.cpp`, `microraptor.cpp`, `rustbot.cpp`, `rustflier.cpp`, `gator.cpp`, `endboss.cpp` and others |
| Game rules | `gamerules.cpp` (`InstallGameRules` picks one), `singleplay_gamerules.cpp`, `multiplay_gamerules.cpp`, `teamplay_gamerules.cpp`, `coop_gamerules.cpp` |
| World | `triggers.cpp`, `doors.cpp`, `plats.cpp`, `bmodels.cpp`, `func_break.cpp`, `scripted.cpp`, `world.cpp` |
| Navigation | `nodes.cpp`: node graph, built per map and stored in `run/rewolf/maps/graphs` |
| Save/restore | `util.cpp` (`CSave`, `CRestore`), `saverestore.h`, one `TYPEDESCRIPTION` table per class |

## Co-op

Main menu, **Multiplayer > Co-op campaign**: host a new campaign from a chapter, continue the last one, or join by address. In the console:
`maxplayers 4`, `coop 1`, `map city1a` to host, `coop_continue` to go on from the checkpoint, `connect <address>` to join. All players need the
same build; the game warns everyone when somebody's differs (`cmake/build_id.cmake`, a hash of the game sources and engine patches).

`play_server.bat [map]` in the run folder starts a **dedicated server**; `play_server.bat continue` goes on from its checkpoint. It reads
`rewolf\coop.cfg`, which `stage.ps1` writes once and never overwrites, and logs to `logs\server.log`. The options work on any co-op server, also
from the console while playing:

| Variable | Default | Effect |
|---|---|---|
| `coop_respawn` | 1 | 0: the dead watch a teammate and return in the next level |
| `coop_respawn_delay` | 0 | Seconds before a dead player can respawn |
| `coop_respawn_limit` | 0 | Respawns per player and level; 0 is no limit |
| `coop_drop_weapon` | 0 | 1: a player who dies loses a weapon, see below |
| `coop_monster_health` | 0.5 | How much more damage monsters withstand for every player after the first; 0.5 is half as much again |
| `coop_unlag` | 1 | Shots hit monsters where the shooter saw them (`coop_lagcomp.cpp`); 0 turns that off |

- `CCoopRules` (`coop_gamerules.cpp`) extends the **single-player** rules. `IsMultiplayer()` stays false in co-op, because the weapons use it to
  choose deathmatch balance. Code that needs to know about several players asks `IsCoOp()`.
- No collision between players, in three places: movement (`PM_IgnorePlayers` in `pm_shared.c`, switched by the `coop` physics key), server
  traces (`ShouldCollide`, exported through `GetNewDLLFunctions`), and shot effects on the client (`EV_SetSolidTargets`).
- No friendly fire: `CCoopRules::FPlayerCanTakeDamage`.
- Loadouts: every client connects to the next map afresh. `CoopSaveLoadouts`, called by `trigger_changelevel`, keeps each
  player's weapons, customization, ammo, health and armor in DLL memory, and `CCoopRules::PlayerSpawn` gives them back. They are kept **by player
  slot**: a level change reconnects every client and gives them a new user id. A new weapon setting must be added to `ExchangeSettings`.
- After a death, players respawn with what they carried when they died, and full health. After a mission failure everyone goes back to
  the last checkpoint.
- When nobody is alive and nobody may respawn, that happens after 5 seconds too.
- Watching: `CCoopCamera` follows a teammate from behind, starting 3 seconds after the death; fire goes to the next one.
- Dropped weapon: the one in hand, or a random other one; never the fists or the Gauss pistol. Its ammo goes along unless another weapon of the
  player uses the same. Anyone without that weapon can take it, the previous owner included; for others it stays. It is gone when the level
  ends or restarts. A new weapon must be added to `g_Droppable`.
- Level changes keep the state of the maps, as in single player ([engine side](ENGINE_INTEGRATION.md#engine-changes), patch 17). Anything that
  belongs to a player is left out (`CoopIsPlayersEntity`). The team arrives where the one who touched the exit would, or at the first
  `info_player_start` if there is no room. The world waits until everyone has loaded, 30 seconds at most.
- The train of `city1a`, `city1b` and `city2a` does not wait. Whoever loads later, joins or respawns there lands on it (`FindSpotOnTrain`).
- Someone who spawns inside a level exit has to step out before it works (`CoopSpawnedInExit`). Without that the team goes back and forth.
- Checkpoint: `save/campaign.coop`, written after a level change and by `trigger_autosave`. A new campaign writes its first one then and keeps
  the old file as `previous.coop` (`coop_continue previous`).
- Rejoining: a client is recognised by `coop_id`, a random number in its `config.cfg`, together with its name. It gets back its gear, its used
  respawns, and stays dead if it was (`g_Absent`). This is not a protection: whoever knows the number can pose as that player.
- Cameras, `player_giveitems`, `player_weaponstrip`, `player_togglehud` and `trigger_gunmanteleport` act on the whole team. As in single player
  only the camera started last counts; earlier ones may go on thinking.
- The tank has one driver. It is carried over with the level and stands there empty, next to the team.
- Lag compensation moves monsters back by the shooter's ping and interpolation time while the weapon code runs, 0.5 seconds at most. Projectiles
  fly in the present.
- Do not use entity 1 as "the player". `UTIL_EventPlayer( pActivator )` returns the right one, and may return NULL.

## Things to know

- **39 files in this folder are not compiled**, mostly Half-Life monsters and weapons (`hgrunt.cpp`, `barney.cpp`, `gauss.cpp`,
  `rpg.cpp` ...). The retail DLL does not contain them either. Check `CMakeLists.txt` before editing a file.
- `placeholder_object1.cpp`, `placeholder_object2.cpp` and `gunman_pending.cpp` are part of the decompilation's effort to match the
  layout of the retail DLL.
- Entities are created by name: the engine looks up an export named like the map entity. `LINK_ENTITY_TO_CLASS` creates it.
- New member variables that must survive a save need an entry in the class's `m_SaveData` table.
- `mp.dsp`, `mp.def` and `Makefile` are the original build files, kept for reference only.

# Game server (`gunman.dll`)

Source: `src/game/dlls`, 124 files listed in `src/game/dlls/CMakeLists.txt`. The structure is the Half-Life SDK's.

| Area | Files |
|---|---|
| Engine interface | `h_export.cpp`, `cbase.cpp` (function table, dispatch), `client.cpp` (connect, commands, weapon data), `game.cpp` (cvars) |
| Base classes | `cbase.h`, `animating.cpp`, `basemonster.h`, `monsters.cpp`, `schedule.cpp`, `defaultai.cpp`, `squadmonster.cpp`, `talkmonster.cpp` |
| Player | `player.cpp`; registers the user messages the HUD listens to |
| Gunman weapons | `gausspistol.cpp`, `shotgun.cpp`, `minigun.cpp`, `beamgun.cpp`, `dml.cpp` + `dmlgrenade.cpp` + `dmlrocket.cpp`, `spchemicalgun.cpp`, `fists.cpp` |
| Gunman vehicles | `vehicletank.cpp`, `vehicletankbsp.cpp`, `monstertank.cpp` |
| Gunman creatures | `bandit.cpp`, `xenome.cpp`, `raptor.cpp`, `microraptor.cpp`, `rustbot.cpp`, `rustflier.cpp`, `gator.cpp`, `endboss.cpp` and others |
| World | `triggers.cpp`, `doors.cpp`, `plats.cpp`, `bmodels.cpp`, `func_break.cpp`, `scripted.cpp`, `world.cpp` |
| Navigation | `nodes.cpp`: node graph, built per map and stored in `run/rewolf/maps/graphs` |
| Save/restore | `util.cpp` (`CSave`, `CRestore`), `saverestore.h`, one `TYPEDESCRIPTION` table per class |

## Things to know

- **40 files in this folder are not compiled**, mostly Half-Life monsters and weapons (`hgrunt.cpp`, `barney.cpp`, `gauss.cpp`,
  `rpg.cpp` ...). The retail DLL does not contain them either. Check `CMakeLists.txt` before editing a file.
- `placeholder_object1.cpp`, `placeholder_object2.cpp` and `gunman_pending.cpp` are part of the decompilation's effort to match the
  layout of the retail DLL.
- Entities are created by name: the engine looks up an export named like the map entity. `LINK_ENTITY_TO_CLASS` creates it.
- New member variables that must survive a save need an entry in the class's `m_SaveData` table.
- `mp.dsp`, `mp.def` and `Makefile` are the original build files, kept for reference only.

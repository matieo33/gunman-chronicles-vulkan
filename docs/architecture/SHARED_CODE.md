# Shared code

Code compiled into **both** game DLLs. A change affects server logic and client prediction at once; if the two disagree, the view
jitters or weapons misfire on screen.

| Code | In the server | In the client |
|---|---|---|
| `src/game/pm_shared/*.c` | Authoritative movement (`PM_Move`) | Movement prediction (`HUD_PlayerMove`) |
| `beamgun`, `dml`, `dmlgrenade`, `fists`, `gausspistol`, `minigun`, `shotgun`, `spchemicalgun` (`src/game/dlls/*.cpp`) | Weapon logic | Weapon prediction, compiled with `CLIENT_DLL` |

Headers shared with the engine as well, each side with its own copy:

| Folder | Examples | Engine copy |
|---|---|---|
| `src/game/engine` | `eiface.h`, `edict.h`, `progdefs.h`, `cdll_int.h` | `engine/` |
| `src/game/common` | `entity_state.h`, `weaponinfo.h`, `ref_params.h`, `r_efx.h` | `common/` |
| `src/game/pm_shared` | `pm_defs.h` | `pm_shared/` |

`src/compat/gunman64_compat.h` is forced into every game file by CMake.

The folder names are the original SDK's because the source uses relative includes such as `"../engine/shake.h"`. See
[ADR 0001](../decisions/0001-project-structure.md).

Compile definitions: `VALVE_DLL` for the server, `CLIENT_DLL` for the client, `QUIVER VOXEL QUAKE2` for both. `NDEBUG` is set in
every configuration, as in the original project.

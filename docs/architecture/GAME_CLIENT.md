# Game client (`client.dll`)

Source: `src/game/cl_dll`, 72 files listed in `src/game/cl_dll/CMakeLists.txt`, eight of them weapon files from `../dlls` and three
from `../pm_shared`.

| Area | Files |
|---|---|
| Exports to the engine | `cdll_int.cpp` (init, frame, redraw), `entity.cpp`, `view.cpp`, `input.cpp`, `in_camera.cpp`, `demo.cpp`, `tri.cpp` |
| HUD | `hud.cpp`, `hud_redraw.cpp`, `hud_msg.cpp`, one file per element (`health.cpp`, `battery.cpp`, `ammo.cpp`, `ammo_secondary.cpp`, `tank.cpp`, `dmlcross.cpp`, `zoom.cpp` ...) |
| VGUI panels | `vgui_int.cpp` (start-up), `vgui_TeamFortressViewport.cpp` (root), `vgui_AmmoPanel.cpp`, `vgui_Temperature.cpp`, `vgui_HudWeaponStatus.cpp`, `vgui_HudID.cpp` |
| Events | `hl/hl_events.cpp:75` hooks 34 `events/*.sc`; effects in `ev_hldm.cpp`, `ev_common.cpp` |
| Weapon prediction | `hl/hl_weapons.cpp`, `hl/hl_objects.cpp`, `hl/hl_baseentity.cpp` (empty stand-ins for server classes), `com_weapons.cpp` |

## Things to know

- The HUD receives data through **user messages**. The server registers them in `player.cpp`; the client hooks them with
  `HOOK_MESSAGE`. Reader and writer must agree on every byte.
- `Initialize()` of the viewport hides the weapon list. Extra calls to `HUD_VidInit` after the server opened a panel make the HUD
  disappear. This was a real bug.
- VGUI panels compute their position once. `VGui_Startup()` builds a new viewport when the resolution changed; the old one is
  detached, not deleted, on purpose.
- Co-op needs two values from the client: `gunman_build`, the hash that exposes differing builds, and `coop_id`, made once and saved in
  `config.cfg`, by which a rejoining player is recognised ([co-op](GAME_SERVER.md#co-op)).
- `admin_key.cpp` makes and keeps the key pair of an admin level and signs the server's challenge ([levels](../development/SERVER_ADMINISTRATION.md#levels)).
- `tf_defs.h`, class menus and similar come from the SDK's Team Fortress code.

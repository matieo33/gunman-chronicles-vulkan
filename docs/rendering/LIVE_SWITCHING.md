# Scope: changing renderer during a game

Option A is built. Sizes for option B are estimates from reading `engine/client/dll_int/ref_common.c`, not from a prototype.

## Today (option A): save, restart, load

Changing renderer under Video modes during a game saves to `vidrestart`, restarts, loads that save and opens Video modes again, which
pauses the game. From the main menu it restarts straight to Video modes. Saves load under either renderer
([compatibility](COMPATIBILITY.md)).

If the game cannot be saved (for example while dead) it does not restart; the console says so and the renderer changes at the next start.
The window still closes and reopens.

## Option B: swap the renderer without restarting

| | |
|---|---|
| Work | Large. `R_Shutdown` calls `Mod_FreeAll`, which also frees the world the server is using, and says it must change for online switching. The window has to be recreated (OpenGL and Vulkan need different SDL window flags), and every texture, model, sprite and font reloaded, including handles that `client.dll` and `menu.dll` already hold |
| Risk | High: stale handles crash late and are hard to find. `ref_vk` does not finish unloading models today |
| Player sees | A short freeze instead of a restart |


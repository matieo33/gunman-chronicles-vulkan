# Scope: changing renderer during a game

Nothing here is built beyond "Today". Sizes are estimates from reading `engine/client/dll_int/ref_common.c`, not from a prototype.

## Today

Changing renderer under Video modes restarts the game and returns to that page. Unsaved progress is lost; the dialog says so. Saves load
under either renderer ([compatibility](COMPATIBILITY.md)).

## Option A: save, restart, load

The restart command saves first when a game is running and the new process loads that save.

| | |
|---|---|
| Work | Small: `R_RestartRenderer_f` adds `save` before and `+load` after. The menu waits for the load instead of opening Video modes first |
| Risk | Low. It uses the save system, which works across renderers |
| Player sees | The window closes and reopens, then the game continues where it was |
| Limits | Cannot save while dead, in a cutscene or in multiplayer; those cases must fall back to the warning |

## Option B: swap the renderer without restarting

| | |
|---|---|
| Work | Large. `R_Shutdown` calls `Mod_FreeAll`, which also frees the world the server is using, and says it must change for online switching. The window has to be recreated (OpenGL and Vulkan need different SDL window flags), and every texture, model, sprite and font reloaded, including handles that `client.dll` and `menu.dll` already hold |
| Risk | High: stale handles crash late and are hard to find. `ref_vk` does not finish unloading models today |
| Player sees | A short freeze instead of a restart |

**Recommendation:** option A. It gives nearly the same result for a fraction of the work and risk.

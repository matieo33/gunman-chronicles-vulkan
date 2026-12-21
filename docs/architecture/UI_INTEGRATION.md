# User interface

Four separate systems draw 2D. All of them end in the renderer's 2D path (`ref/vk/vk_overlay.c`).

| UI | Lives in | Notes |
|---|---|---|
| Main menu | `menu.dll`, `3rdparty/mainui` + patch 04 | Settings are engine cvars; new pages `GraphicsFx.cpp` and `GraphicsExperimental.cpp` compile but are not reachable, as they drive OpenGL-only cvars |
| Menu background map | Engine, patch 03 | A real map running behind the menu, muted, with camera sway (`menu_bgsway`) |
| HUD sprites | `client.dll`, `cl_dll/*.cpp` | Drawn in `HUD_Redraw` |
| HUD panels (VGUI) | `client.dll`, `vgui_*.cpp` + freevgui | Ammo panel, metal frame, temperature, target ID |
| Console, subtitles | Engine, patches 02 and 03 | Subtitles read `subtitles.txt`; test with `sub_test` |

## VGUI chain

1. The engine first tries an external `vgui_support.dll`. The game folder has a 32-bit one, which fails to load. This is expected.
2. It then finds `GetVGUISupportAPI` in `client_amd64.dll`. The log shows `initialized API version 1 in client module`.
3. `VGui_Startup()` in `cl_dll/vgui_int.cpp` builds the `TeamFortressViewport`.
4. Images are opened by freevgui itself, not by the engine file system. Patch 07 makes it look in the `-rodir` folder too.

## Settings

- Menu changes are saved in `run/rewolf/*.cfg` (`config.cfg`, `video.cfg`, `vk.cfg`).
- The launcher applies window size and modern key binds on the first start only. Delete `run/rewolf/.first_run` to repeat that.
- `controls_always.cfg` and `devmenu.cfg` run at every start, because the engine does not save aliases.

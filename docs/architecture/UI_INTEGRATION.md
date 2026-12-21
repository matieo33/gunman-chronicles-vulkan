# User interface

Four separate systems draw 2D. All of them end in the renderer's 2D path (`ref/vk/vk_overlay.c`).

| UI | Lives in | Notes |
|---|---|---|
| Main menu | `menu.dll`, `3rdparty/mainui` + patch 04 | The stock Xash3D menu; settings are engine cvars |
| HUD sprites | `client.dll`, `cl_dll/*.cpp` | Drawn in `HUD_Redraw` |
| HUD panels (VGUI) | `client.dll`, `vgui_*.cpp` + freevgui | Ammo panel, metal frame, temperature, target ID |
| Console | Engine | Stock console |

## VGUI chain

1. The engine first tries an external `vgui_support.dll`. The game folder has a 32-bit one, which fails to load. This is expected.
2. It then finds `GetVGUISupportAPI` in `client_amd64.dll`. The log shows `initialized API version 1 in client module`.
3. `VGui_Startup()` in `cl_dll/vgui_int.cpp` builds the `TeamFortressViewport`.
4. Images are opened by freevgui itself, not by the engine file system. Patch 07 makes it look in the `-rodir` folder too.

## Settings

- Menu changes are saved in `run/rewolf/*.cfg` (`config.cfg`, `video.cfg`, `vk.cfg`).
- The launcher applies the window size and the game's default keys (`gfx/shell/kb_def.lst`) on the first start only. Delete `run/rewolf/.first_run` to repeat that.
- The engine menu expects a Half-Life localisation file. `stage.ps1` installs `src/compat/menu_strings_english.txt` for it.

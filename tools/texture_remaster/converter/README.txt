GUNMAN CHRONICLES TEXTURE CONVERTER

HOW TO USE IT
  1. Double-click START.bat.
  2. Windows asks whether PowerShell may make changes. Answer Yes. That part only reads the CPU temperature.
     With No it still works, but the CPU then runs at a third of its power at most, without knowing its temperature.
  3. Leave it alone. It starts slowly and speeds up while the temperatures allow it.
  4. To stop, close the window or press Ctrl+C. START.bat continues later from the same place (up to 14 textures are redone).
  The PC may feel slow or jerky while it runs. Do not play games at the same time.

TEMPERATURES
  Limits: graphics card 85 C, its hotspot 100 C, CPU 80 C. It aims 3 to 9 degrees lower, so short peaks stay below the limit.
  At a limit it stops giving out work until things have cooled down. If a sensor of the graphics card fails, everything stops.
  You can change the limits, and what is converted, in settings.txt.

FOLDERS
  originals   the original textures, unpacked. Never changed.
  finished    the new textures, in the folders the game expects.
  previews    small pictures: original left, new right.
  log         log.txt: what was done. temperatures.csv: every second, opens in Excel.
  program, models   the converter itself.
  To redo a texture, delete its file in finished and run START.bat again.

USING THEM IN THE GAME
  Copy the contents of finished into the game's rewolf folder (so that rewolf\materials and rewolf\gfx exist) and type
  host_allow_materials 1 in the console. To undo it, delete rewolf\materials and the files you copied into rewolf\gfx\env.
  World textures, skies, sprites and decals: both renderers. Weapon and character textures: only OpenGL can load them now.
  The brightness is made for the default gamma of 2.5.

NOT CONVERTED
  Menu pictures, fonts and HUD pictures: the game needs their exact size or cannot replace them.
  Signs and screens with lettering are only enlarged carefully. Text that was unreadable stays unreadable.

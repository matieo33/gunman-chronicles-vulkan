GUNMAN CHRONICLES TEXTURE CONVERTER

HOW TO USE IT
  1. Double-click START.bat.
  2. Windows asks whether PowerShell may make changes. Answer Yes. That part only reads the CPU temperature.
     With No it still works, but the CPU then runs at a third of its power at most, without knowing its temperature.
  3. Leave it alone. It starts slowly and speeds up while the temperatures allow it.
  4. To stop, close the window or press Ctrl+C. START.bat continues later from the same place (up to 14 textures are redone).
  The PC may feel slow or jerky while it runs. Do not play games at the same time.

TEMPERATURES
  Limits: graphics card 85 C, its hotspot 100 C, CPU 85 C. The load rises steadily until the hotspot peaks at about 93 C.
  The work is cut into pieces of a twentieth of a second. Before each one the converter predicts how hot it will make the card, and waits
  if that is too hot. A warm CPU slows the graphics card down. If a sensor of the graphics card fails, everything stops.
  You can change the limits, and what is converted, in settings.txt.

FOLDERS
  originals   the original textures, unpacked. Never changed.
  finished    the new textures, in the folders the game expects.
  previews    small pictures: original left, new right.
  log         log.txt: what was done. temperatures2.csv: every second, opens in Excel.
  program, models   the converter itself. The first start prepares the models once, which takes up to a minute.
  To redo a texture, delete its file in finished and run START.bat again.

USING THEM IN THE GAME
  Copy the contents of finished into the game's rewolf folder (so that rewolf\materials and rewolf\gfx exist) and type
  host_allow_materials 1 in the console. To undo it, delete rewolf\materials and the files you copied into rewolf\gfx\env.
  World textures, skies, sprites and decals: both renderers. Weapon and character textures: only OpenGL can load them now.
  The brightness is made for the default gamma of 2.5.

NOT CONVERTED
  Menu pictures, fonts and HUD pictures: the game needs their exact size or cannot replace them.
  Signs and screens with lettering are only enlarged carefully. Text that was unreadable stays unreadable.

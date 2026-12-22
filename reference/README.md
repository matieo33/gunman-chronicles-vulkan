# Reference material

Read-only. Nothing here is built, and Git ignores everything except this file
([why](../docs/decisions/0006-local-reference-material.md)), so a fresh clone has an empty folder. **Keep your own backup.**

| Folder | What it is | Use it for |
|---|---|---|
| `original-game/` | An unmodified installation of Gunman Chronicles: 3,749 files, 648 MB | The baseline: original assets, configs and 32-bit binaries to compare with or extract from |
| `sdk-decomps-gunman-chronicles/` | The decompiled `gunman.dll` and `client.dll` with their SDK: 618 files, 7.8 MB | Seeing what a file looked like before the 64-bit fixes; the tools and dedicated server source. [Details](../docs/reference/DECOMPILATION.md) |

Rules:

- Never edit, add or delete anything in these folders. Write extracted or converted files somewhere else.
- Game code is changed in `src/game`, not here.
- The game does not run from `original-game/`. It reads `gamedata/`, a copy that also holds the soundtrack and the Remake's extra files
  ([game folder](../docs/development/BUILDING.md#game-folder)).

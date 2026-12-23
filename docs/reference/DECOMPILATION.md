# The decompiled SDK

`reference/sdk-decomps-gunman-chronicles` is source code recovered from the retail `gunman.dll` (server) and `client.dll` (HUD, input,
prediction), arranged like the Half-Life SDK. It includes the multiplayer rules. All game code in this project comes from it.

It is not in Git ([why](../decisions/0006-local-reference-material.md)). Its author and origin are not established; for rights see
[dependencies](../project/DEPENDENCIES.md).

## Relation to `src/game`

`src/game` is the **authoritative** copy: it has the 64-bit fixes and everything since. The SDK folder is only for looking things up.

| SDK folder | In this repository |
|---|---|
| `dlls`, `cl_dll`, `engine`, `common`, `pm_shared` | `src/game`. Commit `180b663` holds them byte for byte (checked again on 2026-12-22) |
| `utils/vgui/include`, `utils/common/mathlib.h` | `src/game/utils`, same commit |
| Rest of `utils` | Not imported: Valve's map, model and sprite tools, and two 32-bit libraries, `vgui.lib` and `procinfo.lib` |
| `dedicated` | Not imported: source of the dedicated server launcher |
| `Network` | Not imported: `delta.lst` and its description |

To see what changed in a file since the import:

```powershell
git diff 180b663 -- src/game/dlls/player.cpp
```

To bring in a newer decompilation, convert it with `patch_decomp.py` (`docs/archive/legacy-scripts/` in Git history, commit `291ed8c`) and merge by
hand, with `180b663` as the base
([decision 0001](../decisions/0001-project-structure.md)).

## Rebuilding the original 32-bit DLLs

These notes came with the SDK (`Runtime-DSP-HUD-Notes.md`). They describe how its author matched the retail DLLs byte for byte. Nobody has
repeated it in this project, and the tools it mentions ("v2 guard", object order profiles) are not in the folder.

- **Runtime:** Use VC6 compiler 12.00.8168 and LINK 6.00.8168 with the x86 release MSVCRT 6.00.8797.0. Configure private tool copies to import `VC6CRT.dll` instead of `MSVCRT.dll`; keep the original compiler kit unchanged. Compile with the original kit and link with the configured tools. The debug CRT caused assertions.
- **DSP:** Build Release from `dlls/hl.dsp` (124 sources) and `cl_dll/cl_dll.dsp` (70 sources). The client makefile is stale. Preserve per-file defines, PCH settings, library order and both measured object/source-order profiles. Together with audited metadata reproduction, this setup produced an identical server and 49 differing client bytes.
- **HUD external order:** `cdll_int.obj` lists the same 64 undefined HUD methods in different orders across saved checkouts. The v2 guard canonicalizes only that profiled group. Code, data, symbol types, definition order and typed relocation targets remain checked. Both checkout inputs passed; altered code, types and relocation targets were rejected.

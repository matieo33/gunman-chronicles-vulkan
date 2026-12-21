# Debugging

## Logs

| File | Contents |
|---|---|
| `run\engine.log` | Engine log. Add `-dev 2` to the launcher for developer messages |
| `build\logs\build_*.log` | Build output |

Compiler messages appear in the language of the Visual Studio installation. Search for the code (`C2065`, `LNK2019`).

## Crash in the game

1. Find the crash report in `engine.log`: module and address.
2. Symbols: `build\x64\bin\Release\*.pdb` for the game DLLs, `external\xash3d-fwgs\build\**\*.pdb` for the engine if produced. They only fit
   the exact build that was staged.
3. Attach Visual Studio to `xash3d.exe`, or start `run\xash3d.exe` from it with the arguments in `play_vulkan_raster.bat`.
4. An address with only its low 32 bits set, or a crash after loading a save, points to a truncated pointer: see
   [64-bit porting](../porting/64BIT_PORTING.md).

## A DLL does not load

```powershell
build\x64\bin\Release\dllprobe.exe run\rewolf\cl_dlls\client_amd64.dll
```

It loads the DLL without the engine and prints exceptions with module and offset. Extra arguments are names of exports to check.

## Useful console commands

The console is off by default: add `-console` to the launcher. Cheat commands stay blocked.

`developer 2`, `s_show 1` (playing sounds),
`r_speeds 1`. Renderer options: [rendering/DEBUGGING.md](../rendering/DEBUGGING.md).

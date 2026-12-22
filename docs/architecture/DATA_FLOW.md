# Data flow

## One frame

```mermaid
sequenceDiagram
  participant E as Engine
  participant C as client.dll
  participant S as gunman.dll
  participant R as ref_vk.dll
  E->>C: CL_CreateMove (input to usercmd)
  E->>S: PM_Move, PlayerPreThink, DispatchThink, StartFrame
  S-->>E: entity states, user messages, events
  E->>C: messages, events, HUD_PostRunCmd (prediction)
  E->>C: V_CalcRefdef (camera), HUD_AddEntity, HUD_CreateEntities
  E->>R: scene entities, then render
  E->>C: HUD_Redraw, VGUI paint
  E->>R: 2D quads, end of frame
```

The order shows who calls whom, not exact timing: the server runs at its own rate.

## Level change and save

1. The server fills save buffers from every entity's `TYPEDESCRIPTION` table (`CSave` in `dlls/util.cpp`).
2. Entity pointers become 4-byte indices. Function pointers become names, here `ofs:<offset from GameDLLInit>`.
3. The engine writes the file to `run/rewolf/save`.
4. On load the server creates each entity by class name and `CRestore` reverses the conversion.

Why saves depend on the DLL build: [64-bit porting](../porting/64BIT_PORTING.md#save-files).

## Files

| Data | Read from | Written to |
|---|---|---|
| Maps, models, sounds, sprites | Retail folder (`-rodir`) | Never |
| Settings, saves, node graphs | `run/rewolf`, then the retail folder | `run/rewolf` |
| Shaders | `run/` | Copied by `stage.ps1` |
| Logs | n/a | `run/logs/engine.log` (filtered), `run/logs/engine_verbose.log` (complete) |

## Build

```mermaid
flowchart LR
  cfg[scripts/config.ps1 pins] --> fetch[fetch_deps.ps1] --> ext[external/]
  pat[patches/] --> apply[patches.py apply] --> ext
  ext --> be[build_engine.ps1 waf] --> oe[build/engine]
  src[src/game + src/compat] --> bg[build_game.ps1 CMake] --> og[build/x64/bin]
  ext -- freevgui --> bg
  oe --> st[stage.ps1] --> run[run/]
  og --> st
```

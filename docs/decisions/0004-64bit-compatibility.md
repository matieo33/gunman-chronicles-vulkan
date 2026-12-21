# 0004: 64-bit approach and save compatibility

**Status:** Accepted, 2026-12-20; recorded 2026-12-21

## Context

A 64-bit engine cannot load the original 32-bit DLLs. Valve's VGUI library is 32-bit only. The engine saves functions by exported name, but
the game DLL exports few functions.

## Decision

- Rebuild both DLLs from the decompiled source for x64 with MSVC, keeping VC6 loop scope with `/Zc:forScope-`.
- Keep the save format's 4-byte entity indices, and use the real pointer size in memory only.
- Name functions in saves by their offset from `GameDLLInit`.
- Reject 32-bit node graphs by version number and rebuild them.
- Link freevgui into `client.dll`.

## Alternatives

- **32-bit engine and DLLs:** what the Remake does. It works but was not the goal.
- **Export every saved function:** saves would survive rebuilds, but hundreds of functions need exports or a name table. Still possible later.
- **Convert the 32-bit node graphs:** more code than letting the game rebuild them.
- **Separate `vgui_support.dll`:** the engine builds freevgui for x86 only.

## Consequences

- **Saves are tied to one build of `gunman.dll`.**
- Saves of the original game cannot be loaded.
- The first visit to a map takes longer.
- A future MSVC without `/Zc:forScope-` needs source changes.

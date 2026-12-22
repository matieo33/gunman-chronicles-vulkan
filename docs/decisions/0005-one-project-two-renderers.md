# 0005: One project, two renderers

**Status:** Accepted, 2026-12-22

## Context

The OpenGL Remake was a separate 32-bit folder with its own patches; this repository built the Vulkan version. The engine tree already
contains both renderers. The owner asked for one project in which it stays obvious which code belongs to which renderer.

## Decision

- One 64-bit build produces `ref_gl.dll` and `ref_vk.dll`. Game DLLs, engine and menu are shared.
- Renderer code and documentation are split by the names `gl` and `vk`: `ref/`, `patches/renderer/`, `docs/rendering/`.
- `patches.py` rejects a patch that mixes renderer code with anything else.
- Each renderer has its own launcher.
- Vulkan raster remains the recommended way to play until OpenGL has been play tested.

## Alternatives

- **Keep the 32-bit build as a second target:** two engines, two sets of game libraries and two sets of fixes.
- **Move renderer sources into `src/`:** they are upstream code; copying them would end easy upstream updates.
- **One launcher that follows the menu choice:** a saved value from an earlier run would decide silently.

## Consequences

- A feature wanted in both renderers is written twice unless it fits in the engine.
- The 32-bit folder is no longer needed to play; it stays untouched as a reference.
- Supersedes the "Alternatives: OpenGL" note in [0003](0003-vulkan-renderer-integration.md). The rest of 0003 stands.

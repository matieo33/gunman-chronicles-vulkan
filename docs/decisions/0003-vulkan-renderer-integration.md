# 0003: Use upstream `ref_vk`, raster mode by default

**Status:** Accepted, 2026-12-20; recorded 2026-12-21

## Context

The goal is Gunman Chronicles on Vulkan. Xash3D has a renderer interface, and w23's fork has a Vulkan renderer with raster and hardware ray
tracing paths.

## Decision

- Use `ref_vk` and fix what Gunman needs in patches 05 and 06. Do not write a renderer.
- Recommend raster mode. The launcher `play_vulkan_raster.bat` sets `rt_force_disable 1`; `play_vulkan.bat` keeps ray tracing available.

Since 2026-12-22 the other launchers keep ray tracing available too; it is off until switched on in the menu
([Vulkan](../rendering/vk/OVERVIEW.md#ray-tracing)).

## Alternatives

- **OpenGL (`ref_gl`):** works in the 32-bit Remake and remains an option as a second renderer (roadmap R1).
- **Ray tracing by default:** maps are black without `.rad` light data.
- **Port the Remake's OpenGL effects directly:** not possible, the architectures differ. They have to be rewritten.

## Consequences

- Upstream's limits apply: unimplemented functions, fixed VSync, no device choice.
- Upstream development can be picked up by moving the pin.

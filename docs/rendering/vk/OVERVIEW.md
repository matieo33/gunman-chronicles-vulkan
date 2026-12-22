# Vulkan renderer (`ref_vk`)

`ref_vk` is a Vulkan 1.3 renderer for Xash3D written by w23 and contributors. This project uses it at a pinned commit and changes it
with [patches/renderer/vk](../../../patches/renderer/vk). The other renderer is [OpenGL](../gl/OVERVIEW.md); how the two differ is in the
[rendering overview](../OVERVIEW.md).

Source paths in `docs/rendering/vk/` are relative to `external/xash3d-fwgs/ref/vk/`. The descriptions were made by reading the code
at commit `c3c8dad5` on 2026-12-21.

## Status

| Feature | Status | Notes |
|---|---|---|
| Raster: world, models, sprites, beams, particles, decals, lightmaps, sky | Implemented | The recommended way to play |
| 2D: HUD, menu, console, fonts | Implemented | Some calls log `NOT_IMPLEMENTED` without visible effect |
| Raster flashlight | Implemented by patch 05 | One spotlight, no shadows, no surface normals. Play test result not recorded |
| Loading screens that keep the last frame | Implemented by patch 05 | |
| Hardware ray tracing | Experimental | Needs KHR ray tracing extensions. Black maps in Gunman: no `.rad` light files |
| Ray traced denoising, reflections, spatial reconstruction | Experimental | Upstream, controlled by `rt_*` cvars |
| Gamma, screen rotation and scale, custom skybox calls, `GL_UpdateTexture` | Not implemented | Functions exist and only log |
| Choosing a GPU (`vk_device_target_id`) | Not implemented | The cvar exists, the selection code is disabled |
| VSync off, HDR output | Not implemented | Present mode and image format are fixed |
| Post-processing: bloom, FXAA, colour grading, SSAO | Planned | [OpenGL](../gl/OVERVIEW.md) has them; see the [roadmap](../../project/ROADMAP.md) |

47 places call `PRINT_NOT_IMPLEMENTED`, 38 of them in `vk_rmain.c`.

## Where to look

| Task | File |
|---|---|
| Engine calls into the renderer | `vk_rmain.c` (`GetRefAPI`, function table) |
| Frame begin, submit, present | `vk_framectl.c` |
| Scene and camera | `vk_scene.c` |
| Draw commands, raster pipelines, UBO | `vk_render.c` |
| World geometry and surfaces | `vk_brush.c`, `vk_lightmap.c` |
| Models | `vk_studio.c`, `vk_studio_model.c` |
| Sprites, beams, particles, triangle API | `vk_sprite.c`, `vk_beams.c`, `vk_rpart.c`, `vk_triapi.c` |
| 2D | `vk_overlay.c` |
| Textures, sky | `r_textures.c`, `vk_textures.c` |
| Ray tracing | `vk_rtx.c`, `vk_ray_model.c`, `vk_light.c`, `rt_kusochki.c`, `vulkan/VRayAccel.c` |
| Vulkan wrappers | `vulkan/V*.c` |

"Kusochki" (Russian for "little pieces") are per-geometry records the ray tracing shaders read.

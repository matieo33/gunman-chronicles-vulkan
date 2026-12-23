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
| Flashlight | Implemented | Half-Life's: a dynamic light lit into lightmaps and models |
| Loading screens that keep the last frame | Implemented by patch 05 | |
| Hardware ray tracing | Experimental, off by default | Menu: Video, Ray tracing. Needs KHR ray tracing extensions. See [ray tracing](#ray-tracing) |
| Ray traced denoising, reflections, spatial reconstruction | Experimental | Upstream, controlled by `rt_*` cvars |
| Gamma and brightness, custom skyboxes, video textures, VSync switch | Implemented | |
| Screen rotation and scale | Not implemented | Functions exist and only log |
| Choosing a GPU (`vk_device_target_id`) | Not implemented | The cvar exists, the selection code is disabled |
| HDR output | Not implemented | The image format is fixed |
| Post-processing, world lighting, per-pixel lights | Implemented | Ported from OpenGL, raster mode only. See below |
| Water ripples (`r_ripple`), underwater fog (`gl_fog`), water seen from below | Implemented | Ported from OpenGL. Water from below only when ray tracing is unavailable or disabled |

Most of what is missing calls `PRINT_NOT_IMPLEMENTED`, mainly in `vk_rmain.c`.

## Ray tracing

`vk_raytracing` (default 0) switches it at run time. `rt_force_disable 1` in `vk.cfg`, which `play_vulkan_raster.bat` sets, removes it
at startup and greys out the menu page.

| Cvar | Default | Effect |
|---|---|---|
| `rt_brightness` | 4 | Exposure of the traced picture |
| `rt_render_scale` | 1 | 0.25 to 1. Trace at this fraction of the screen width and height and upscale with a linear filter. Menu: Render scale |
| `rt_fill` | 0.02 | Ambient light, so unlit rooms are not black |
| `rt_lamps` | 1 | Light from textures named "light" or "lamp"; applies on map load. A `.rad` entry takes precedence |
| `rt_disable_gi`, `rt_only_diffuse_gi`, `rt_separated_reflection`, `rt_spatial_reconstruction`, `rt_denoise_gi_by_sh` | 0 | Upstream quality switches, set by the menu's presets |

### Frame rate

Measured 2026-12-22 on an RX 6650 XT, windowed, VSync off, standing at the start of `city2a` and `rebar2a`, one reading each:

| Ray tracing preset | 1920x1080 | 1280x720 |
|---|---|---|
| Performance | 28-31 fps | 61-64 fps |
| Balanced | 17-20 fps | 34-40 fps |
| Quality | 12-13 fps | 28-30 fps |

Raster mode on the same spots ran at several hundred fps. These were measured at full resolution; the cost follows the pixel count,
which `rt_render_scale` reduces. Performance preset on `city2a` at 1920x1080: 32 fps at scale 1, 62 fps at 0.67, about 127 fps at 0.5. The passes have not been profiled.

## Effects ported from OpenGL

Cvar names, defaults, presets (`gfx_preset 0` to `3`), pass order and constants are the same as in [OpenGL](../gl/OVERVIEW.md).

| Part | Vulkan | OpenGL original |
|---|---|---|
| Offscreen scene, effect passes, eye adaptation, light gathering | `vk_post.c` | `gl_fbo.c` |
| Shaders | `shaders/post_*.frag`, `post.vert`, `post_common.glsl` | GLSL strings in `gl_fbo.c` |
| Water ripples | `vk_ripple.c` | `gl_warp.c` |
| Underwater fog | `vk_fog.c`, `shaders/brush.frag`, `shaders/sky.frag` | `R_CheckFog` in `gl_rmain.c` |

The shader bodies are copies of the GLSL, with OpenGL's bottom-up texture coordinates emulated by the `T()` and `FRAGCOORD` macros in
`post_common.glsl`. **A change to an effect in `gl_fbo.c` has to be repeated in the matching shader here.**

Not ported: the compute-shader ray tracing (`gl_rt.c`, `r_rt_*`, `r_probe_gi*`), and the branches of the world lighting shader that read
its results. Vulkan has its own hardware ray tracing path, which does not run these effects.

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

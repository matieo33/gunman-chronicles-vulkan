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
| Enhanced raster path (`r_enhance`) | Implemented, on by default | Raster mode only. [Guide](ENHANCED_PATH.md) |
| Post-processing, world lighting, per-pixel lights | Implemented | Ported from OpenGL, raster mode only. See below |
| Water ripples (`r_ripple`), underwater fog (`gl_fog`), water seen from below | Implemented | Ported from OpenGL. Water from below only when ray tracing is unavailable or disabled |

Most of what is missing calls `PRINT_NOT_IMPLEMENTED`, mainly in `vk_rmain.c`.

## Ray tracing

`vk_raytracing` (default 0) switches it at run time. `rt_force_disable 1` in `vk.cfg`, which `play_vulkan_raster.bat` sets, removes it
at startup and greys out the menu page.

| Cvar | Default | Effect |
|---|---|---|
| `rt_brightness` | 4 | Exposure of the traced picture |
| `rt_render_scale` | 1 | 0.25 to 1. Trace at this fraction of the screen width and height and upscale. Menu: Render scale |
| `rt_restir` | 1 | Pick one light per pixel, reuse the choice from neighbours and earlier frames (ReSTIR), and trace a shadow ray only to that one. 0: a shadow ray to every light nearby |
| `rt_restir_gi` | 1 | Reuse bounced light between pixels and frames |
| `rt_temporal_filter` | 1 | Remove noise by collecting light over many frames. Replaces `rt_denoise_gi_by_sh` while on; that cvar then makes bounced light 1.9 times stronger, to look like the filter it replaces. Leave it on with `rt_restir`, which is grainy without it |
| `rt_upscale` | 1 | Smooth edges with earlier frames, and upscale when `rt_render_scale` is below 1. The same idea as FSR 2, but not AMD's code. 0: linear filter |
| `rt_sharpness` | 0.4 | 0 to 1. Sharpening after `rt_upscale`. Half as strong when `rt_render_scale` is 1 |
| `rt_tonemap` | 1 | Compress bright parts instead of clipping them to white. Darker parts do not change |
| `rt_gi_bounces` | 1 | 1 to 8 bounces of indirect light. The cost grows with each. No effect in the Performance preset |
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
which `rt_render_scale` reduces. Performance preset on `city2a` at 1920x1080: 32 fps at scale 1, 62 fps at 0.67, about 127 fps at 0.5. These
readings are from before patch 24.

GPU time per pass in milliseconds, measured 2026-12-23 on the same card at 1920x1080 with patch 24. One run per map, median of 8 frames. Single
passes vary by up to 2 ms between runs:

| Pass | `city2a` Performance | Balanced | Quality | `rebar2a` Performance | Balanced | Quality |
|---|---|---|---|---|---|---|
| Primary rays | 4.5 | 4.2 | 4.1 | 2.5 | 2.4 | 2.4 |
| Point lights | 13.3 | 12.9 | 12.9 | 10.0 | 9.8 | 9.7 |
| Lamp surfaces | 0.5 | 0.5 | 0.5 | 11.7 | 11.4 | 11.3 |
| Bounced light | 0 | 27.5 | 53.3 | 0 | 19.2 | 38.5 |
| Final filter | 5.6 | 7.5 | 5.2 | 3.8 | 5.4 | 5.3 |
| Whole frame | 25.3 | 58.4 | 82.8 | 29.3 | 51.3 | 73.2 |
| Whole frame before patch 24 | 28.4 | 57.9 | 92.6 | 33.1 | 54.4 | 76.3 |

In this table every light near a pixel gets its own shadow ray, which is most of the cost. Patch 25 changes that (`rt_restir`).

With patch 25, `city2a` at 1920x1080, measured 2026-12-23 **with a 30 fps cap** to keep the card cool, one run, about 30 frames per setting. The card
lowers its clock when it has little to do, so these times are longer than they would be without the cap, and are not directly comparable
with the table above:

| Preset, `rt_render_scale` | GPU time | GPU clock | Power |
|---|---|---|---|
| Performance, 0.5 | 17.0 ms | 700 MHz | 22 W |
| Balanced, 0.5 | 8.3 ms | 1700 MHz | 48 W |
| Balanced, 0.67 | 14.5 ms | 1820 MHz | 65 W |
| Performance, 1 | 18.9 ms | 2130 MHz | 88 W |
| Balanced, 1 | not measured, stopped at the 85 °C hotspot limit of the test | | |

Compared with tracing every light, on `city2a` at 960x540, scale 0.5, with bounced light: 9.6-11.3 ms at 694 MHz instead of 19.7 ms at
1124-1200 MHz. These readings are from before the filters were
made sharper on the same day.

To read these numbers in the game: `r_speeds 1`, then
`r_speeds_mlist gpuscope`.

## Effects ported from OpenGL

Cvar names, defaults, presets (`gfx_preset 0` to `3`), pass order and constants are the same as in [OpenGL](../gl/OVERVIEW.md).

| Part | Vulkan | OpenGL original |
|---|---|---|
| Offscreen scene, effect passes, eye adaptation, light gathering | `vk_post.c` | `gl_fbo.c` |
| Shaders | `shaders/post_*.frag`, `post.vert`, `post_common.glsl` | GLSL strings in `gl_fbo.c` |
| Water ripples | `vk_ripple.c` | `gl_warp.c` |
| Underwater fog | `vk_fog.c`, `shaders/brush.frag`, `shaders/sky.frag` | `R_CheckFog` in `gl_rmain.c` |

The shader bodies are copies of the GLSL, with OpenGL's bottom-up texture coordinates emulated by the `T()` and `FRAGCOORD` macros in
`post_common.glsl`. **A change to an effect in `gl_fbo.c` has to be repeated in the matching shader here.** `post_hd_world.frag` and
`post_hd_comp.frag` of the [enhanced path](ENHANCED_PATH.md) started as copies of `post_world.frag` and `post_comp.frag` and need it too.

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

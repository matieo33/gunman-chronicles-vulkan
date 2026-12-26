# Enhanced raster path (`r_enhance`)

A second set of shaders for the Vulkan renderer without ray tracing, added by `patches/renderer/vk/27_ref_vk_enhance.patch`. The original shader
files are unchanged and `r_enhance 0` uses them again, at once and without a restart. It needs `r_post 1`.

Test pictures: [visual testing](../../development/VISUAL_TESTING.md).

## Settings

All are saved in `vk.cfg`. The `r_hd_*` ones do nothing with `r_enhance 0`.

| Cvar | Default | Effect |
|---|---|---|
| `r_enhance` | 1 | The whole path. `gfx_preset 0` sets it to 0, the others to 1 |
| `r_hd_surface` | 1 | Relief and highlights on walls and models. Replaces `r_bump`. 0 to 2 |
| `r_hd_lightmap` | 1 | Baked light filtered over 4x4 samples: rounder shadow edges, no diamond shapes |
| `r_hd_water` | 1 | Waves that bend the water texture, sun on the waves, less transparent at a shallow angle. 0 to 2 |
| `r_hd_reflect` | 1 | Reflections on water, metal floors and faintly on metal walls. Needs `r_world 1`. Replaces `r_ssr`. 0 to 2 |
| `r_hd_ao` | 1 | Ambient occlusion from horizon angles. Needs `r_ssao`, which stays the strength |
| `r_hd_bloom` | 1 | Bloom over five sizes. Needs `r_bloom`, which stays the strength |
| `r_hd_tonemap` | 1 | Bright parts are compressed instead of cut off |

## How it works

1. The scene is drawn into 16-bit floating point colour, so light above "white" is kept. A second target gets, for each pixel, the view space normal,
   reflectivity, roughness and depth (`hd_surface.frag`). Blended things do not write it, except water.
2. `post_hd_world.frag`: the world lighting of `post_world.frag`, with reflections that march through the depth buffer. Where the
   reflected thing is not on the screen, a blurred copy of the scene stands in.
3. `post_hd_down.frag`, `post_hd_up.frag`: bloom. `post_hd_ao.frag`: ambient occlusion.
4. `post_hd_comp.frag`: the final picture.

| Decision | Reason |
|---|---|
| Light direction is estimated from how the lightmap brightens across a surface | GoldSrc lightmaps hold no direction |
| Relief only redistributes light | The brightness of a room stays as the level designer made it |
| Relief height is the brightness of the texture | The game has no normal maps. Painted shadows can be read as dents |
| Materials follow from texture names (`g_material_rules` in `vk_render.c`) | The game has no material data. Unknown names are treated as dull stone |
| The water surface stores its own depth | Transparent water does not write the depth buffer |
| All calculations stay in gamma space, like the original | Linear light would change the look of every map |

The place of each surface's light in the lightmap texture is stored in padding of `vk_vertex_t` (`lm_min`, `lm_max`). The size of the struct
is unchanged, and the ray tracing shaders do not read these fields.

If the GPU has no `independentBlend`, or a shader is missing, the renderer prints a message and draws the original way.

## Cost

Measured 2026-12-24 on an RX 6650 XT at 1920x1080 **with a 20 fps cap**, median GPU time of the frame over two runs of 95 frames. The card idles at
low and changing clocks at this load, so the times are long, vary by a third between runs, and are only good for comparing columns:

| Place | `r_enhance 0` | `r_enhance 1` |
|---|---|---|
| `flooded_hall` | 6.0 ms | 11.2 ms |
| `courtyard` | 8.1 ms | 8.6 ms |
| `command_centre` | 8.9 ms | 12.6 ms |

The cost of single effects is below this noise. Frame rate without a cap was not measured. The targets take about 40 MB more video memory at 1920x1080
(calculated from their formats).

## Considered and not used

| Technique | Why not |
|---|---|
| Real-time shadow maps for the sun | The sun is already in the lightmaps; a second shadow would double it. Needs a new light and shadow pass for all geometry |
| Distance fog | Changes sight lines and the mood of the maps. The game sets fog where it wants it |
| Temporal anti-aliasing | Needs motion vectors for models, sprites and beams, and smears without them |
| Volumetric light | `r_volumetric` and `r_shafts` already do this in the original path |
| Colour grading tables | Changes the game's palette. Saturation and contrast settings exist |
| Parallax or displacement | Without height maps, painted texture detail gives wrong depth |

## Sources

Ambient occlusion: [Jimenez et al., Practical Realtime Strategies for Accurate Indirect Occlusion](https://www.iryoku.com/downloads/Practical-Realtime-Strategies-for-Accurate-Indirect-Occlusion.pdf)
and [XeGTAO](https://github.com/GameTechDev/XeGTAO). Bloom: [Jimenez, Next Generation Post Processing in Call of Duty: Advanced Warfare](https://iryoku.com/?p=1707).
Highlights: after [Khronos PBR Neutral](https://modelviewer.dev/examples/tone-mapping), with a reachable white point. No code was copied.

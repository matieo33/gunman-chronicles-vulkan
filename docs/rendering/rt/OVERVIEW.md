# Path tracing renderer (`ref_rt`)

A third renderer, beside [OpenGL](../gl/OVERVIEW.md) and [Vulkan](../vk/OVERVIEW.md). It is Xash-RT Improved: the engine's OpenGL renderer with
its drawing calls sent to **RayTracedGL1**, a separate Vulkan path tracing library. All light in the picture is traced; lightmaps are not used.
It has nothing to do with the ray tracing of `ref_vk`, which is another program with other shaders and settings.

| | |
|---|---|
| Module | `ref_rt.dll`, `RayTracedGL1.dll`, the AMD and NVIDIA libraries beside it, and the folder `rt/` (shaders, noise, waves, materials) |
| Source | `ref/rt` in the engine folder: `ref/gl` of [boofiboi/xash-rt](https://github.com/boofiboi/xash-rt) v1.3.0, copied there by `scripts/patches.py` |
| Project changes | [patches/renderer/rt](../../../patches/renderer/rt) |
| Library | `external/RayTracedGL1` with [patches/rtgl1](../../../patches/rtgl1), built by `scripts/build_rtgl1.ps1` into `build/rtgl1/dist` |
| Gunman data | `src/compat/rt/data/textures.json`, written by `scripts/rt_materials.py`; the waves by `scripts/rt_water_normal.py` |
| Settings | `rt.cfg`; menu: Video, pages Path tracing, Lighting and Picture |
| Launcher | `play_pathtracing.bat`, or Video modes in the menu |

## What it needs

A graphics card with hardware ray tracing (`VK_KHR_ray_tracing_pipeline`), a current driver and a processor with AVX2. If something is missing, the game
says what, starts the renderer used before, and keeps running. The first start takes about 20 seconds, because the driver prepares the shaders; later ones about 5.
It used 2.1 GB of video memory at 1920x1080 (Balanced, RX 6650 XT, 2026-12-26).

## What it supports

| Feature | State |
|---|---|
| Path tracing: direct light, shadows, one or two bounces, reflections, refraction | Yes |
| Noise filters ReBLUR and RELAX (NVIDIA NRD) | Yes, on any card |
| Upscaling: AMD FSR 4 (the driver falls back to 3.1 or 2.3), or FSR 3.1 by choice | Yes |
| Frame generation: AMD FSR, 2x | Yes. The graphics device is set up for it at start, so turning it on asks for a restart |
| Upscaling: NVIDIA DLSS | Built in, needs a GeForce RTX card. **Not tested**: the development PC has an AMD card |
| Frame generation: NVIDIA DLSS, up to 4x | Not available: it needs NVIDIA's `sl.interposer.dll`, which this project does not fetch |
| Render scale, sharpening, volumetric light, bloom, eye adaptation, retro and screen effects | Yes |

The menu greys out what the card cannot do. It reads this from the renderer (`_rt_fsr3_available` and similar), not from a list of cards.

## How it fits in

- `ref/rt` is a copy with its own DLL, because the changes run through the whole renderer. `ref/gl` stays as it was.
- Three behaviours of the engine must differ, and depend on `ref.path_tracer`, which is set only while this renderer runs: the player's body is
  sent in first person (for shadows and reflections), and one frame is held during a level change. Nothing changes for the other renderers.
- `vid_restart_renderer` passes `-refprev <old renderer>`. A renderer that cannot start puts the reason in `r_init_error`.
- The library is loaded by hand (`RT_LoadLibrary`), so that a missing file is a message and not a crash.

## What was not taken over

| Part | Why |
|---|---|
| Our post-processing, world lighting, ripples (`r_post`, `r_enhance`, ...) | They repair or decorate lightmapped pictures. Here the light is computed, and the library has its own bloom, tone curve and waves. They stay in `ref/gl` and `ref/vk` |
| Shaders of `ref_vk`'s ray tracing | Other data layout and pipeline |
| Overbright, gamma, brightness, detail textures, VBO | Act on lightmaps or OpenGL. Their controls are hidden |
| Half-Life code of Xash-RT (portal, tram, chapter logos, lab coat, forced settings) | Belongs to another game |
| `rt/` content of Xash-RT releases (scenes, replacement textures) | Made for Half-Life. The dirt on the lens needs a picture from there, so it is not in the menu |

## Settings to know

- `textures.json` is where a texture becomes water, glass or a lamp. Names are lower case, without the map. Edit `scripts/rt_materials.py`, run it, stage.
- The list of glowing textures for the original light compiler is lost. A texture belongs to it if the lightmap of all its faces, in every map, is at
  full brightness in one colour. That is how the names in `rt_materials.py` were found.
- Colours of light: `rt_light_color` for lamps (power, 1 is as written in the map), 1.3 for the sun, which gives the colours of the lightmaps.
- A map without `light_environment` got no light from the sky, so its sky has only the part `rt_sky_nosun` of `rt_sky`.
- `rt_emis_flash` and `rt_emis_beam` are the glow of muzzle flashes and beams. With a glow of 0 the library draws them with a black background.
- Additive models (`rendermode 5`) need a glow and the see-through flag for the same reason; their strength is in the vertex colour only.
- The library ignores new pixels for a texture name it knows. Whatever updates a texture must release it first (`GL_UpdateTexture`).
- 2D drawing uses projection x modelview; `R_Set2DOffset` moves the HUD with the second one.
- `-rtdev` opens the library's developer window.

## Where the time goes

Milliseconds on the graphics card, 1920x1080, Balanced, RX 6650 XT, 2026-12-26. Measured at 20 fps with timestamps in a temporary copy of the library.
"Before" has the four options below off. The card changes its clock at this load, so whole frames vary by about 1 ms between runs.

| Part (`rust2a`) | Before | The defaults and FSR 3.1 |
|---|---|---|
| Indirect light | 10.8 | 4.7 |
| Upscaler and small passes: FSR 4.1.2, or 3.1.6 | 5.8 | 0.9 |
| Direct light, with the first choice of lights | 5.5 | 5.5 |
| Primary, reflection and refraction rays | 3.9 | 3.9 |
| Light grid | 2.6 | 1.3 |
| Whole frame, with the rest | 33.4 | 20.9 |

| Option | Default | Saves (`mayan1`, FSR on `rust2a`) | Effect on the picture |
|---|---|---|---|
| `rt_upscale_fsr 3`: FSR 3.1 instead of the newest | 0 | 4 to 5 ms | Jagged edges for a few frames after the view changes; the same when still |
| `rt_indir_half 1`: indirect rays for half the pixels, in a checkerboard that changes sides each frame; the rest start from a neighbour's sample. Glossy surfaces are traced in full | 1 | 2.1 ms | About a tenth more noise in the first two frames after a cut, then none that could be measured |
| `rt_indir2rays 1`: one ray for the second bounce instead of two | 1 | 1.4 ms | None that could be measured |
| `rt_lightgrid_half 1`: half the cells of the light grid get new samples each frame | 1 | 1.3 ms | None that could be measured |

The pictures were compared at 960x540 in four places: 2, 8 and 60 frames after dropping all history, against the full version, with the difference between two
runs of the full version as the yardstick. `rt_indir2bounces 0` saves about 2 ms more, but rooms get darker. `rt_shadowrays` and `rt_denoiser` make almost no difference.
The processor needed about 6.5 ms for a frame.

## Limits

See [known issues](../../project/KNOWN_ISSUES.md).

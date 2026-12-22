# OpenGL renderer (`ref_gl`)

`ref_gl` is the Xash3D FWGS OpenGL renderer. This project adds post-processing, lighting and compute-shader ray tracing to it with
[patches/renderer/gl](../../../patches/renderer/gl). The effects were written for the 32-bit OpenGL Remake and brought into this
project on 2026-12-22. The other renderer is [Vulkan](../vk/OVERVIEW.md); how the two differ is in the
[rendering overview](../OVERVIEW.md).

Source paths here are relative to `external/xash3d-fwgs/ref/gl/`.

## Status

Built for x64 and run on one PC (AMD RX 6650 XT, OpenGL 4.6) on 2026-12-22: the first map and the three menu pages drew correctly, and
the ray tracing options started without errors. No play test.

| Feature | Requirement | Default |
|---|---|---|
| Post-processing: bloom, SSAO, FXAA, grading, vignette, sharpening | Shader objects and framebuffer objects | On |
| World lighting: sun, light shafts, colour bounce, floor reflections, volumetric light, motion blur, depth of field | Same | On, depth of field off |
| Per-pixel dynamic lights, flashlight cone, relief shading, eye adaptation, thicker smoke | Same | On |
| Ray traced sun shadows, ambient occlusion, floor reflections; probe bounce lighting | OpenGL 4.3 compute shaders | Off |

## Where to look

| Task | File |
|---|---|
| Offscreen targets, post-processing, world lighting, quality presets, their cvars | `gl_fbo.c` (`GL_RunPost`, `GL_PostRegisterCvars`, `gfx_presets`) |
| Ray tracing: BVH, probes, compute shaders | `gl_rt.c` (`GL_RT_Frame`, `GL_RT_NewMap`, `GL_RT_RegisterCvars`) |
| Engine calls into the renderer | `gl_opengl.c` |
| World surfaces and lightmaps | `gl_rsurf.c` |
| Models, sprites, water | `gl_studio.c`, `gl_sprite.c`, `gl_warp.c` |
| Menu pages | `3rdparty/mainui/menus/GraphicsFx.cpp`, `GraphicsExperimental.cpp` (`patches/ui/`) |

## Settings

- Menu: Options > Video > Graphics effects (presets Low, Medium, High, Ultra, or each effect) and Experimental.
- Console: `gfx_preset 0` to `3`; `r_post 0` turns post-processing off.
- `r_rt_scale` (ray trace resolution divisor, default 2) is only in the console. `r_rt_debug 1` prints timings.
- Saved in `run/rewolf/opengl.cfg`.

## Shader rules

- Shaders are GLSL strings inside the C files. There is no build step and nothing to stage.
- The post-processing shaders have no `#version` line, so they are GLSL 1.10: no `texelFetch`, float literals need a decimal point.
  Compute shaders declare `#version 430`.
- Do not call a GL function pointer that was not loaded; load it first and check it.

## Limitations

| Limitation | Detail |
|---|---|
| Ray tracing sees only the static map | Brush entities (doors, lifts), models and monsters are not traced; glass, water and sky are skipped |
| Ray tracing cost | The 32-bit build fell from about 144 to 30 fps with everything on at full resolution. Not measured here |
| Probe lighting can leak | Probes that sit inside walls |
| First map with a ray tracing effect pauses briefly | The acceleration structure is built then |
| Menu pages | `GameUI_OK` and `GameUI_VSync` show as raw names and the OK button crowds the first column |

Debugging: `-dev 2` logs the GL version and extensions; `r_post 0` tells whether a fault is in post-processing.

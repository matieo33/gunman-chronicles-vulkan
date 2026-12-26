# Shaders

GLSL in `shaders/`, compiled to SPIR-V by `glslc` during the engine build. **`*.spv` and `rt.meat` are generated and never committed.**

| Group | Files |
|---|---|
| Raster | `brush.vert/.frag`, `sky.vert/.frag`, `2d.vert/.frag` |
| Post-processing | `post*.frag`, `post.vert` |
| [Enhanced path](ENHANCED_PATH.md) | `hd_surface.*`, `post_hd_*.frag` |
| Ray tracing, primary visibility | `ray_primary.comp` |
| Direct light | `ray_light_direct_poly.comp`, `ray_light_direct_point.comp` |
| Bounces and reflections | `bounce.comp`, `spatial_reconstruction_pass1/2.comp` |
| Denoising | `indirect_diffuse_atrous1.comp`, `diffuse_gi_sh_denoise_*.comp`, `denoiser.comp` |
| Hit and miss shaders | `ray_primary.rchit`, `ray_common_alphatest.rahit`, `ray_shadow.*` and others |
| Shared with C | `ray_interop.h` |

## Files at run time

`ref_vk` opens shaders by bare file name, so `stage.ps1` copies them to the root of `run/`. A wrong or missing file stops the renderer from
starting.

## Workflow

1. Edit in `external/xash3d-fwgs/ref/vk/shaders`.
2. `RUN_ME_rebuild_engine.bat`, or `scripts\build.ps1 -Target engine`.
3. `scripts\test.ps1` validates every module with `spirv-val` for Vulkan 1.3. On 2026-12-23 all 38 were valid.
4. Write the change into its patch: [Changing the engine](../../architecture/ENGINE_INTEGRATION.md#changing-the-engine).

Ray tracing shaders can be reloaded without a restart: rebuild, copy `rt.meat` to `run/`, and enter `rt_debug_reload_pipelines` in the
console. Raster shaders need a restart.

`ray_interop.h` is included from C and GLSL. Its structs must have the same layout in both; keep the explicit padding fields.

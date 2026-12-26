# Pipelines and descriptors

## Raster pipelines (`vk_render.c`)

All use `brush.vert` and `brush.frag`, for world and models alike. They differ in blending and depth writes.

| Pipeline | Use |
|---|---|
| Solid | Opaque |
| `AT` | Alpha test |
| `A_1mA_RW`, `A_1mA_R` | Alpha blending, with and without depth write |
| `A_1`, `A_1_R` | Additive scaled by alpha, without and with depth test |
| `1_1_R` | Additive, with depth test |
| Decal | Same state as `A_1mA_R`, kept separate for decals |
| Sky | Separate pipeline with `sky.vert` and `sky.frag` |

| Descriptor set | Contents |
|---|---|
| 0 | Uniform buffer with dynamic offset: matrices, lights, and from patch 05 the model matrix and flashlight |
| 1 | Texture |
| 2 | Lightmap |

With `r_enhance` the same states are created again with `hd_surface.vert` and `hd_surface.frag` and a second colour target. The material of a draw is a
push constant there. See [Enhanced path](ENHANCED_PATH.md).

The 2D overlay has its own pipelines with `2d.vert` and `2d.frag` (`vk_overlay.c`).

The viewport is dynamic state. Patch 05 uses this to give the first-person weapon the depth range 0-0.3
(`VK_RenderSetDepthRange`), so it does not clip into walls.

## Changing the uniform buffer

The C struct in `vk_render.c` and the blocks in `brush.vert` / `brush.frag` and `hd_surface_ubo.glsl` must match under `std140` rules. `vec3` takes 16 bytes unless a
scalar follows it. A mismatch shows as wrong lighting, not as an error.

## Ray tracing pipelines

Described by data, not code. `shaders/rt.json` lists the passes; `sebastian.py` reads the compiled SPIR-V, finds the resources
each pass uses by name, and writes everything into `rt.meat`. `vulkan/VMeatpipe.c` loads it and creates pipelines and descriptor sets, and
matches the names with the registry in `VResource.c`.

To add a pass: write the shader, add it to `rt.json`, name its images like existing resources or declare new ones, rebuild. No C code is
needed unless the pass needs a new input.

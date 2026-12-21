# Roadmap

Nothing below has been started. Order and sizes are the estimates made on 2026-12-21.

## Next

1. **Play test** the current build with the checklist in [TESTING.md](../development/TESTING.md#manual-play-test).
2. **Decide the OpenGL question**: phases R1 and R2 give one game with both renderers and one Video menu.

## One game, two renderers

The engine tree already contains `ref/gl`, and it builds for x64 with the current scripts (`ref_gl.dll` is produced but not
collected or staged). The menu already lists installed renderers and switches through `r_refdll`, which needs a restart.

| Phase | Work | Size | Risk |
|---|---|---|---|
| R1 | Stage `ref_gl.dll`, port the Remake's `renderer_all` patch (about 2,400 lines in 11 `ref/gl` files), launcher honours the saved choice | Medium | Conflicts between engine builds 4279 and 4281 |
| R2 | One Video page: renderer, display mode, quality presets. Each renderer reports what it supports so the rest is hidden | Medium | Menu work only |
| R3 | Low/Medium/High ray tracing presets mapped to existing `rt_*` cvars | Small | Pointless until ray traced maps are lit |
| R4 | Effects on Vulkan: offscreen scene target and a post-processing chain, then bloom, FXAA, grading, vignette, sharpen; later SSAO, ripples, detail textures | Large | Shader porting; exact pixel parity is not realistic |
| R5 | Keep the Remake's OpenGL compute ray tracing GL-only, or drop it | Small | None |

Open questions: restart the game automatically on a renderer switch or ask the player; keep the GL ray tracing options visible?

## Later

- Light data for ray tracing: research how to generate `.rad` files or an equivalent for Gunman maps.
- Compare behaviour with the 32-bit build using the Remake's `rdump_*` tools.
- Make saves survive rebuilds: name functions by symbol instead of offset, for example with a generated name table.
- Remove the dependency on `/Zc:forScope-` by declaring the affected loop variables outside their loops.
- Raise or fix the `Too many map target entities` limit.

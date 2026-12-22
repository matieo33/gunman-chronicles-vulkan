# Roadmap

Nothing below has been started. Order and sizes are the estimates made on 2026-12-21.

## Next

1. **Play test** both renderers with the checklist in [TESTING.md](../development/TESTING.md#manual-play-test).

## Two renderers

Both are built and staged ([decision 0005](../decisions/0005-one-project-two-renderers.md)). The remaining phases have not been started.

| Phase | Work | Size | Risk |
|---|---|---|---|
| R2 | One Video page: renderer, display mode, quality presets; a launcher that honours the saved renderer | Medium | Menu work only |
| R3 | Low/Medium/High ray tracing presets mapped to existing `rt_*` cvars | Small | Pointless until ray traced maps are lit |
| R4 | Effects on Vulkan: offscreen scene target and a post-processing chain, then bloom, FXAA, grading, vignette, sharpen; later SSAO, ripples, detail textures | Large | Shader porting; exact pixel parity is not realistic |

## Later

- Light data for ray tracing: research how to generate `.rad` files or an equivalent for Gunman maps.
- Compare behaviour with the 32-bit build using the Remake's `rdump_*` tools.
- Make saves survive rebuilds: name functions by symbol instead of offset, for example with a generated name table.
- Remove the dependency on `/Zc:forScope-` by declaring the affected loop variables outside their loops.
- Raise or fix the `Too many map target entities` limit.

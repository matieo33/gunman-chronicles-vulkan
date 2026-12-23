# Roadmap

Nothing below has been started.

## Next

1. **Play test** both renderers with the checklist in [TESTING.md](../development/TESTING.md#manual-play-test).
2. **Play co-op** on two PCs over a real network, through the whole campaign ([not verified](KNOWN_ISSUES.md#not-verified)).

## Later

- One Video page for renderer, display mode and quality presets.
- Light data for ray tracing: research how to generate `.rad` files or an equivalent for Gunman maps.
- Compare behaviour with the 32-bit build using the Remake's `rdump_*` tools.
- Make saves survive rebuilds: name functions by symbol instead of offset, for example with a generated name table.
- Remove the dependency on `/Zc:forScope-` by declaring the affected loop variables outside their loops.
- Raise or fix the `Too many map target entities` limit.
- Texture remaster: the [test results](../research/TEXTURE_REMASTER.md#test-results) wait for the owner's verdict.

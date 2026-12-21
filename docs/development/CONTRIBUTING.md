# Contributing

For people and AI agents alike. Agents also follow [AGENTS.md](../../AGENTS.md).

1. Read the [known issues](../project/KNOWN_ISSUES.md) and the document for the area you will change.
2. Branch from `remake`: `fix/hud-resize`, `feature/vk-bloom`.
3. Make one kind of change per commit. Moves and formatting are separate from behaviour.
4. Engine changes: `patches.py refresh`, and commit the patch.
5. Build, run `scripts\test.ps1`, and do the play test for your area ([testing](TESTING.md#what-to-test-after-a-change)).
6. Update the documentation the change makes wrong, and add a line to the [changelog](../project/CHANGELOG.md).
7. Commit messages: `type: what changed`, with types `fix`, `feat`, `refactor`, `build`, `docs`, `chore`. The body says why.

A decision that is hard to reverse or that others will question gets a [decision record](../decisions/README.md).

**Never commit**: game data, retail or Valve binaries, saves, `config.local.ps1`, anything from `build/`, `run/` or `external/`. The
repository is public, so everything pushed can be copied by anyone; see [licences](../project/DEPENDENCIES.md).

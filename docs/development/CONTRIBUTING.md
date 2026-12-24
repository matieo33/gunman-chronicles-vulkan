# Contributing

For people and AI agents alike. Agents also follow [AGENTS.md](../../AGENTS.md).

1. Read the [known issues](../project/KNOWN_ISSUES.md) and the document for the area you will change.
2. Pick the branch: see [branches](#branches).
3. Make one kind of change per commit. Moves and formatting are separate from behaviour.
4. Engine changes: `patches.py refresh`, and commit the patch.
5. Build, run `scripts\test.ps1`, and do the play test for your area ([testing](TESTING.md#what-to-test-after-a-change)).
6. Update the documentation the change makes wrong, and add a line to the [changelog](../project/CHANGELOG.md).
7. Commit messages: `type: what changed`, with types `fix`, `feat`, `refactor`, `build`, `docs`, `chore`. The body says why.

A decision that is hard to reverse or that others will question gets a [decision record](../decisions/README.md).

## Branches

| Branch | Role |
|---|---|
| `remake` | Default branch. Should always build and pass `test.ps1` |
| `feature/...`, `fix/...` | One piece of work, branched from `remake` and merged back when it builds and is play tested |
| `vulkan` | Release branch for the base game. It deliberately removes the Remake's features, so **never merge it with `remake`** in either direction; cherry-pick single fixes |

On 2026-12-24 `feature/coop`, which contained `feature/unified-renderers`, was merged into `remake`. Branch from `remake`.

Tags: `v0.1.0` is the first release, on `vulkan`, source only. From `v0.2.0` on there are builds: `v0.2.0` is on `vulkan`, `v0.2.0-remake` on `remake`. `baseline-original-layout` is the project before the restructuring of 2026-12-21.

## Never commit

Game data, retail or Valve binaries, saves, `config.local.ps1`, or anything Git ignores, such as `run/` and `reference/`. The
repository is public, so everything pushed can be copied by anyone; see [licences](../project/DEPENDENCIES.md).

# 0006: Reference material stays local, in `reference/`

**Status:** Accepted, 2026-12-22

## Context

The owner added two folders to the project: a clean installation of the original game (648 MB) and the decompiled SDK that `src/game` was
imported from (7.8 MB). Both are useful to have next to the code. The repository is public, and its complete history is under 3 MB.

## Decision

- Both folders live in `reference/` and are never modified.
- Git ignores them. Only `reference/README.md`, which says what belongs there, is tracked.

## Alternatives

- **Commit the original game:** publishes a commercial game. Its rights belong to others.
- **Git LFS:** solves the size, not the rights: LFS files of a public repository are public too.
- **Commit the SDK:** the parts the game needs are already in Git, unmodified, in commit `180b663`. The rest is Valve tool source and two binary
  libraries that nothing here uses. Pushing cannot be undone, while adding them later is easy.
- **A private repository or submodule for the SDK:** a good option if it needs history or a remote backup.
- **Use the original installation as the game folder:** the game needs extra files beside the originals, which would end the clean baseline.

## Consequences

- A clone does not contain the reference material, and the build does not need it.
- The unimported parts of the SDK (`dedicated`, `Network`, most of `utils`) exist only on the owner's disk. They need a backup.

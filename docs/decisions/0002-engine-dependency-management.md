# 0002: Engine as pinned checkout plus patches

**Status:** Accepted, 2026-12-21

## Context

The engine is a large, active project. Local changes touch 61 files in three repositories: the engine, its menu and freevgui. They were made by
three mechanisms: diffs, marker-based edits in place, and regular expressions on a copy.

## Decision

- Fetch the engine at a pinned commit into `external/`, which Git ignores.
- Keep every change as a patch in `patches/`, one owner per file, handled by `scripts/patches.py`.
- Refuse to overwrite engine edits that are not in a patch.
- Build the engine with its own waf scripts. CMake covers only the project's own code.

## Alternatives

- **Fork with branches:** the best tool for long-lived changes, but three forks would have to be hosted somewhere. Worth reconsidering if the
  renderer work of the [roadmap](../project/ROADMAP.md) starts.
- **Submodule:** pins the commit, but cannot hold the changes without a fork.
- **Copy the engine into the repository:** simple, but adds a lot of foreign code and hides what was changed.
- **`git apply`:** fails on checkouts with CRLF line endings, and cannot tell a hand edit from an applied patch.
- **CMake for the engine:** duplicates the upstream build and breaks at every update.

## Consequences

- What was changed and why is readable in one place.
- Engine work needs one extra step, `patches.py refresh`.
- Updating the pin is a deliberate porting task.

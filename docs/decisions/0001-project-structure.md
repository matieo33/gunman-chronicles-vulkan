# 0001: Project structure and game source in the repository

**Status:** Accepted, 2026-12-21

## Context

The game source lived in an unversioned folder outside the project. A script copied it and applied 200 lines of regular expressions on every
build. Nobody could edit the compiled code directly, see a diff, or build on another machine.

## Decision

- Import the needed source into `src/game`: first unmodified, then with all fixes, in two commits.
- Keep the SDK's folder names (`dlls`, `cl_dll`, `pm_shared`, `common`, `engine`).
- Keep fetched code in `external/`, changes to it in `patches/`, generated files in `build/`, and the user's game in `run/`.
- Leave out empty folders: no `assets/`, `tests/`, `.github/` or `.vscode/` until something belongs there.

## Alternatives

- **Rename to `client`, `server`, `shared`:** clearer names, but the source includes `"../engine/shake.h"` and similar, the names are what every
  SDK document uses, and comparison with the decompilation would be harder.
- **Keep generating the source:** keeps the external tree authoritative, but it had no history itself and every fix had to be a text substitution.
- **Git submodule:** the external tree is not a repository.

## Consequences

- Game code is edited like any other code.
- Later improvements to the external decompilation have to be merged by hand. The unmodified import commit is the merge base, and
  `patch_decomp.py`, kept in Git history under `docs/archive/legacy-scripts/`, can still convert a new version.
- The repository contains source whose rights belong to others. Publishing it was a separate decision by the project owner on 2026-12-21; see
  [licences](../project/DEPENDENCIES.md).

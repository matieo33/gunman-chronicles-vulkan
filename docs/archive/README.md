# Archive

Superseded material that still explains why something is the way it is. Nothing here is used by the build.

| Item | What it was | Replaced by |
|---|---|---|
| [PLAN.md](PLAN.md) | Plan, issue diary and round-by-round fixes up to 2026-12-21 | [CHANGELOG](../project/CHANGELOG.md), [KNOWN_ISSUES](../project/KNOWN_ISSUES.md), [ROADMAP](../project/ROADMAP.md) |
| [PORTING_64BIT.md](PORTING_64BIT.md) | Porting notes | [64BIT_PORTING.md](../porting/64BIT_PORTING.md) |
| [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) | State of the project before the restructuring of 2026-12-21 | [README](../../README.md#layout) |
| [CLEANUP_REPORT.md](CLEANUP_REPORT.md) | What that restructuring moved, replaced and deleted | [CHANGELOG](../project/CHANGELOG.md) for later changes |
| [patch_decomp.py](legacy-scripts/patch_decomp.py) | Applied all 64-bit fixes to a copy of the decompilation | The fixes are in `src/game`. Still useful for importing a newer decompilation: run it on that tree and compare |
| [patch_engine.py](legacy-scripts/patch_engine.py) | Marker-based edits to five engine files | `patches/engine/06_engine_64bit_fixes.patch` |
| [patch_freevgui.py](legacy-scripts/patch_freevgui.py) | Edits to a copy of freevgui | `patches/ui/07_freevgui_fixes.patch` |
| [patch_engine_remake.py](legacy-scripts/patch_engine_remake.py) | Previous patch applier | `scripts/patches.py` |

The complete original project is at the Git tag `baseline-original-layout`.

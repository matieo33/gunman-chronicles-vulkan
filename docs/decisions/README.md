# Decision records

| # | Decision | Status |
|---|---|---|
| [0001](0001-project-structure.md) | Project structure and game source in the repository | Accepted |
| [0002](0002-engine-dependency-management.md) | Engine as pinned checkout plus patches | Accepted |
| [0003](0003-vulkan-renderer-integration.md) | Use upstream `ref_vk`; raster mode by default | Accepted |
| [0004](0004-64bit-compatibility.md) | 64-bit approach and save compatibility | Accepted |
| [0005](0005-one-project-two-renderers.md) | One project with an OpenGL and a Vulkan renderer | Accepted |
| [0006](0006-local-reference-material.md) | Reference material stays local, in `reference/` | Accepted |

0003 and 0004, and the pinning in 0002, record choices made before 2026-12-21, reconstructed from the scripts and the old plan, which is now in Git history.
0001 and the single patch tool in 0002 were made during the restructuring that the owner requested; the owner has not reviewed them
individually. 0006 was made during the cleanup of 2026-12-22 and has not been reviewed by the owner either.

New record: next number, with the headings Status, Context, Decision, Alternatives, Consequences. Do not rewrite an accepted record;
supersede it.

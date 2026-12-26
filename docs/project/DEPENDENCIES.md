# Dependencies and licences

> This repository contains game source derived from a proprietary game and Valve SDK code under a non-commercial licence. The project owner
> decided on 2026-12-21 to publish it. No written permission is on file here, and the project itself has no licence.

## Source in this repository

| Component | Origin | Licence | Local changes |
|---|---|---|---|
| `src/game` | Decompiled SDK, imported 2026-12-21; its own origin and author are **not established** ([decompilation](../reference/DECOMPILATION.md)) | Valve SDK headers: use, distribution and modification restricted to non-commercial enhancements of Valve products. Gunman-specific code is decompiled from the retail DLLs; its rights belong to their owners | 64-bit fixes, commit `refactor: apply the 64-bit fixes to the game source in place` |
| `src/game/utils/vgui/include` | Valve VGUI1 headers, from the same tree | Valve | See the same commit |
| `src/compat`, `scripts`, `tools`, `docs`, `cmake` | Written for this project | None chosen | n/a |
| `patches/` | This project and the 32-bit Remake | They modify GPL and other code, so follow the licence of the file they change | n/a |

## Fetched dependencies

Pinned in `scripts/config.ps1`, fetched by `scripts/fetch_deps.ps1`.

| Component | Upstream | Version | Licence | Local changes |
|---|---|---|---|---|
| xash3d-fwgs | github.com/w23/xash3d-fwgs, branch `vulkan` | `c3c8dad5dbc6` | Source headers say GPL-3.0-or-later; no licence file in the tree root | `patches/engine`, `patches/renderer` |
| SDL2 | github.com/libsdl-org/SDL | 2.32.10 (VC package, SHA-256 checked) | zlib | None |
| FFmpeg | github.com/BtbN/FFmpeg-Builds, shared LGPL build | n8.1.3-1018-g945159fc5b (pinned in `scripts/config.ps1`, SHA-256 checked) | LGPL; `LICENSE.txt` is copied beside the DLLs | None |
| xash-rt (Xash-RT Improved) | github.com/boofiboi/xash-rt | `f1a5e3f9f6c4` (v1.3.0), `ref/gl` only | GPL-3.0-or-later in the source headers | `patches/renderer/rt` |
| RayTracedGL1 | github.com/boofiboi/RayTracedGL1, branch `hl1`, with its submodules | `5039266fcd21` | MIT. Contains AMD FidelityFX with ready-made AMD DLLs (`Source/FSR3/sdk/LICENSE.txt`) | `patches/rtgl1` |
| NRD (noise filters) | Submodule of RayTracedGL1; its build also fetches NVIDIA NRI | Pinned by RayTracedGL1 | **NVIDIA RTX SDKs licence**, not open source | None |
| DLSS SDK | github.com/NVIDIA/DLSS | `9981c6350dc5` | **NVIDIA RTX SDKs licence**. `$WithDlss = $false` leaves it out | None |
| Streamline (headers only) | github.com/NVIDIA-RTX/Streamline | `625db07d4bca` | MIT | None |

> Before publishing a build with `ref_rt`: the NVIDIA RTX SDKs licence sets conditions for passing on NRD and DLSS (section 2 and the supplement:
> own terms for users, notices, NVIDIA attribution), and forbids use that would put the SDK under an open source licence. How that fits with the GPL engine has **not**
> been cleared. Building for yourself is not affected. NRD cannot be left out: without it there is no noise filter.

Engine submodules, pinned by the engine commit. Folder names are inside `external/xash3d-fwgs/3rdparty/`.

| Submodule | Upstream | Commit | Licence file | Local changes |
|---|---|---|---|---|
| mainui | FWGS/mainui_cpp | `a247761a9c` | none found | `patches/ui`, all but 07 |
| freevgui | FWGS/freevgui | `410c35cd7e` | BSD-3-Clause | Patch 07; compiled into `client.dll` |
| library_suffix | FWGS/library-suffix | `15862369e1` | public-domain style, stated in the source | None |
| MultiEmulator | FWGS/MultiEmulator | `e369abc23c` | LICENSE | None |
| bzip2 | gitlab.com/bzip2/bzip2 | `66c46b8c94` | COPYING | None |
| extras/xash-extras | FWGS/xash-extras | `f1d05ec149` | none found | None |
| libbacktrace | ianlancetaylor/libbacktrace | `0b9b49cf4a` | LICENSE | None |
| libogg | xiph/ogg | `7cf42ea17a` | COPYING | None |
| mbedtls | FWGS/mbedtls-releases | `7238fc3a89` | LICENSE | None |
| mpg123 | libsdl-org/mpg123 | `20c59b0743` | COPYING | None |
| opus | xiph/opus | `82ac57d9f1` | COPYING | None |
| opusfile | xiph/opusfile | `3ecc22aa0a` | COPYING | None |
| vorbis | xiph/vorbis | `bb4047de4c` | COPYING | None |

Other submodules listed by the engine (gl4es, gl-wes-v2, glslang, maintui, nanogl, opengnm, openssl, zsign) are not
initialised in the working checkout and not needed for this build. `fetch_deps.ps1` does initialise them, as the old
script did.

## Tools

| Tool | Version used | Needed for |
|---|---|---|
| Visual Studio Build Tools, C++ workload | 18.7.3 (MSVC 14.51) | Everything. Brings its own CMake 4.3.1 and Ninja |
| Vulkan SDK | 1.4.370.0 | `glslc`, headers, `spirv-val`, validation layers |
| Python | 3.14.6 | waf and the project scripts |
| Git | 2.55 | Fetching and patching |

## Updating the engine

The patches are written against one commit, so an update is a porting task.

1. Commit everything. Run `python -I scripts/patches.py check external/xash3d-fwgs`; it must report no differences.
2. In `external/xash3d-fwgs`, reset the patched files (`git checkout -- .` there and in `3rdparty/mainui` and
   `3rdparty/freevgui`), and delete the files patches add (they show as untracked) and `.gunman_patches.json`.
3. Change `$EngineCommit` in `scripts/config.ps1` and run `scripts/fetch_deps.ps1`.
4. For every `hunk ... does not match`, make the change by hand and update the patch.
5. Build, run `scripts/test.ps1` (the ABI check matters most here), then play test. Record the update in the changelog.

Updating SDL2: change version and SHA-256 in `config.ps1`, delete `external/SDL2`, run `fetch_deps.ps1`.

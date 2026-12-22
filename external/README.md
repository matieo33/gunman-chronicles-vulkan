# Fetched dependencies

This folder is filled by `scripts/fetch_deps.ps1` and ignored by Git, except for this file.

- `xash3d-fwgs/`: engine checkout at the commit pinned in `scripts/config.ps1`, with `patches/` applied to it.
- `SDL2/`: SDL2 development package for Visual C++, pinned by version and checksum.
- `ffmpeg/`: FFmpeg shared libraries for the intro videos, pinned the same way.

Changes made in `xash3d-fwgs/` are not versioned until they are written back into a patch. See
[the engine workflow](../docs/architecture/ENGINE_INTEGRATION.md#changing-the-engine).

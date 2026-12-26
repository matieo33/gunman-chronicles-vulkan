# Texture remaster: research, audit and tests

Status on 2026-12-22: stages A to D are done and the [test results](#test-results) are waiting for the owner's approval. **No production run has
been made.** The candidates and test plan written before the tests are in Git history (commit `291ed8c`).

Each claim is marked: **[V]** read from a primary source or measured here, **[S]** second-hand or the author's own claim,
**[H]** hypothesis to test, **[R]** recommendation.

## Conclusions

1. The original WADs exist, so the source is lossless. `tools/texture_remaster/unpack.py` unpacks them. [V]
2. The folder `gunman chronicles ai upscaled text` is **not** a source. It is a 2019 ESRGAN pack; use it only as a comparison. [V]
3. World textures are 256 px at most and most are 64 or 128. A single 4x pass gives 256 to 1024 px, so 2K would only add size, even for artwork that is
   redrawn. The project owner set the ceiling at a smooth **1024 px** on 2026-12-22. [V sizes]
4. 100 textures cover 83% of the visible world surface. Manual work goes there first. [V]
5. Best in the tests: the average of GTAV RGT-S and TextureDAT2, softened with 10 to 35% plain Lanczos and corrected back to the original's colour.
   Texel-4 draws hard dark outlines and the older GANs invent cracks. [V, by eye]
6. Lettering is redrawn, never upscaled. The 2019 pack shows why. [V]
7. The GPU is an AMD RX 6650 XT, so CUDA tools do not apply. Use ONNX Runtime with DirectML. [R]

## Asset audit

Measured by `unpack.py` and `audit.py` on the retail `rewolf` folder. Every PNG was decoded again and matched the game data; 0 failures.

| Kind | Images | Unique | Notes |
|---|---:|---:|---|
| WAD (world, decals, fonts) | 1846 | 1502 | 8-bit, 256 colours each |
| Models | 929 | 698 | 8-bit; 29 chrome maps; many UV sheets with odd sizes |
| Sprites | 1591 | 1483 | 1193 additive, 243 index-alpha, 34 masked |
| Skies | 168 | 166 | 256x256; each face as 8-bit BMP and as TGA. Use the TGA (24-bit) |
| UI | 305 | 162 | 84 with real alpha |

World textures only (`rewolf.WAD`, `update.WAD`, `gmdemo.wad`): 1358 names, 1350 unique pictures, no name with two different pictures.

| Finding | Value | Consequence |
|---|---|---|
| Used by a map | 1059 of 1358 | The other 299 go last. Some may be used by code or be unused animation frames |
| Visible area by family | rock 34%, metal 30%, masonry 16%, liquid 7%, foliage 5%, wood 3% | Rock matters most, not machinery |
| Largest single textures | `Z_CLIF1` 10.8%, `Z_CLIF2` 7.6%, `rustrand` 3.7% | Finish these by hand |
| Repeat on a face | both axes 662, one axis 190, never 197 | Wrap padding is set **per axis** from this |
| Repeats, but the original already has a seam | 209 | Do not demand a perfect seam the original never had |
| Animated names (`+0` to `+9`, `+A`) | 299 | Same model, settings and seed for all frames of a group |
| Recolours of one drawing | 64 groups, 159 textures | Process one, transfer the detail to the rest |
| Scale | 1.37 map units per texel, area weighted | 4x stays below one texel per screen pixel when closer than about 440 units at 1440p |
| Memory at 4x | 1.2 GB for the whole set, uncompressed with mipmaps | One map uses a fraction. 8x for everything would be 4.8 GB: rejected |

Limits of the audit: categories come from names, checked by eye on contact sheets, not on each file. Area ignores visibility, so sealed or
distant faces count. A repeat is only counted inside one face.

Traps found in the data:

- **Decals are not pictures.** In `decals.WAD` the pixel index is opacity and palette entry 255 is the colour. Upscale the index as grey, never as RGB.
- **`{` textures** use index 255 as a hole, often pure blue. Fill holes from neighbours before upscaling or blue bleeds into the edge.
- **Tool textures** (`clip`, `origin`, `hint`, `skip`, `sky`, `trigger`, `solid*`): leave untouched.
- **Palettes.** Each image has 256 colours of its own, so noise is partly quantisation and varies per texture.
- **`lightred`, `lightyel`, `lightblu`, `lightwht`, `rebdark2`, `rebdark4`** contain a regular dot pattern.

### The 2019 pack as evidence

ModDB lists the "Gunman Chronicles HD Upscale Pack": ESRGAN with a Fallout 4 model and "falcoon300", then GIMP retouching
([page](https://www.moddb.com/games/gunman-chronicles/addons/gunman-chronicles-hd-upscale-pack)). [S: read through a search result, the page refuses automated reading]
Its textures were compared with the originals by averaging them back to the original size. The pack is palettised and retouched, so the
shift is not caused by the models alone. [V]

| Texture | Mean RGB shift | RMS error | Seen by eye |
|---|---|---:|---|
| `BARNWOOD` | +4.9 +4.7 +4.2 | 8.4 | Good grain and nails; lighter |
| `Z_CLIF1` | -4.9 -5.4 -5.3 | 8.5 | More contrast, darker cracks |
| `rebsmoth` | +1.9 +1.4 +2.9 | 2.6 | 17% less saturated; fake grain on a plain surface |
| `mayajumb` | +1.3 +0.2 +2.3 | 21.9 | Dotted noise removed, but so is the grit |
| `mayacarv` | +3.5 +4.4 +3.1 | 15.2 | Glyphs turned into invented squiggles |
| `LIGHTRED` | -6.2 +0.6 +2.4 | 21.2 | Dither dots became round blobs |
| `REBSIN08` | -2.1 -4.2 -3.3 | 10.8 | Letters broken: "XENOME REFRIGERATION" |

Of its 1358 world textures, 967 are 4x and 391 are still original size. [V] The new set has to beat this pack, not only the originals.

## Evaluation

There is no true high-resolution original, so no single number can pick a winner. Numbers reject; people choose.

**Automatic gates** (starting limits, to be tuned on the Lanczos control and the 2019 pack):

| Check | How | Reject when |
|---|---|---|
| Fidelity | Average the result back to source size, compare | RMS above 5 of 255, or mean shift above 1. Dithered textures: compare after a blur |
| Saturation | Same, saturation only | Change above 3% |
| Tiling | `seam_x`, `seam_y` on the axes in use | More than 10% worse than the original |
| Invented rhythm | Autocorrelation peaks at 2, 4 and 8 px | A peak that the control does not have |
| Alpha coverage | Share of opaque pixels | Change above 1% |
| Family consistency | Detail correlation between recolours and frames | Below 0.95 |

**Known-answer test.** Shrink the 256 px originals to 64, quantise to 256 colours, upscale, compare with the real 256 px picture. It shows invention
directly, but on coarser content than production, so it only ranks models.

**Blind viewing.** Shuffled letters instead of model names, with the original, the control and the 2019 pack always included.
Score 1 to 5 for fidelity, material, sharpness, consistency; mark any hallucination as a veto.

1. Native size, side by side.
2. 100% and 200% crops, same position in every variant.
3. 3x3 repeat, for textures that repeat.
4. In the game at about 64, 256 and 1024 units, in both renderers, from fixed positions. Mipmaps and lighting often hide or expose what a crop does not.

A recipe is accepted when it passes the gates, beats the control on material and is never vetoed. If nothing beats the control, the
control is used.

## Test results

24 textures, 9 single variants, 14 mixes, then 13 views in the game. Judged by one viewer (the AI agent), not blind; the owner's verdict is open.

**Single models.** Mean over the 24. Known answer: PSNR / correlation of the added detail with the real detail; higher is better.

| Variant | Colour shift | Known answer | By eye |
|---|---:|---|---|
| Lanczos (control) | 0.2 | 20.19 / 0.17 | Soft, pixel grid still visible |
| Texel-4, then Lanczos | 2.4 | 20.19 / 0.23 | Most faithful detail, but hard dark outlines; best for lettering |
| Texel-4 twice | 2.6 | 20.09 / 0.23 | Same, harsher |
| Texel-4.2 twice | 2.7 | 16.09 / 0.09 | Rejected: heavy false grain |
| Manga109Attempt | 2.9 | 19.59 / 0.17 | Rejected: invented cracks and webs |
| FSDedither | 5.0 | 18.82 / 0.16 | Rejected: scratches |
| FSDedither Riven | 3.6 | 18.90 / 0.16 | Rejected: scratches |
| GTAV RGT-S | 3.4 | 19.57 / 0.16 | Smooth, forms stay in place |
| TextureDAT2 | 5.5 | 18.74 / 0.12 | Cleanest look, but the most invented detail of the two finalists |

By the known-answer numbers alone, no model beats Texel-4 and none clearly beats Lanczos. RGT-S and DAT2 were chosen by eye.

**What helped.** The colour lock (shrink, compare, add the blurred difference back) cuts the shift to 0.1 or less in every variant. Averaging the two finalists
removes much of what only one of them invents. Keeping only the detail both agree on (`agree`) was too timid: rock looked like plain Lanczos.

**Recipe by material** (`FINAL` in `round3.py`; "soft" is the Lanczos share):

| Material | Recipe | Soft |
|---|---|---:|
| Rock, masonry | mix | 20% |
| Metal, wood, carving | mix | 15% |
| Machinery, weapon, dotted lights | mix | 10% |
| Fabric, face | mix | 20% |
| Foliage | mix; the models outline leaves | 35% |
| Fine sand | RGT-S only; DAT2 makes pebbles | 35% |
| Liquid, sky | agreement only | 40% |
| Deliberately plain | Lanczos | - |
| Lettering, screens, decals | Texel-4, until redrawn | - |

**In the game** (Vulkan raster, 1600x900): 13 of the 17 test textures that maps use appeared in the views, and all 13 loaded. Water, the
screen and the two signs did not appear.
A control run with the untouched originals sent through the same replacement path matched the normal game within 0.02 of 255 in 10 of 13 views; the
other three differ by small camera or map differences. So differences in the pictures come from the textures.

**Replacement files must be brightened.** The engine applies its `texgamma` table to WAD and model textures but not to files in `materials/`, so they
came out 5 to 20% too dark. `gametest.py textures` bakes the curve in (power 0.8). It fits the default gamma of 2.5 only; with another gamma setting
replaced and original textures drift apart unless the engine is patched.

**Not tested:** OpenGL, ray tracing, cut-outs, decals, model and sky textures in the game, weight interpolation (both parents were rejected),
2x against 4x, animated frames, family consistency, redrawn lettering. The gates above were not tuned; many finals miss the 1.1 seam limit, which plain Lanczos also
misses, and the repeats that were checked by eye were clean.

**Time.** Both finalists took about 15 minutes on the CPU for the 24 test textures. By tile count that means about 1.1 hours for the top 100 textures,
1.7 for the top 200, 5.4 for all used in maps and 6.9 for every world texture, with recolours done once. Models, sprites and skies are extra. [estimate]

## Converter

`tools/texture_remaster/make_converter.py` builds a stand-alone folder outside the repository: originals, models, Python packages, a job list and
`START.bat`. It converts 3538 pictures (world, models, skies, sprites, decals), can be stopped and continued, and leaves out menu, font and HUD
pictures. The owner's limits are 85 C for the GPU, 100 C for its hotspot and 85 C for the CPU.

- `converter/cut_models.py` fixes the models' input size (38,000 nodes become about 4,000) and cuts them into 10 consecutive pieces. One whole tile
  heats the hotspot by 32 to 37 C in 0.37 s, and nothing can stop it halfway.
- `converter/pacer.py` predicts the peak before every piece and learns the degrees per second. `test_pacer.py` runs it against a simulated card.
- Each piece of RGT-S and DAT2 keeps about 0.5 GB of video memory, so only one of the two is loaded and tiles are grouped by model. Switching the
  memory pools off costs a third of the speed. Tiles of 160 pixels would save 21% of the work but do not fit in 8 GB.
- Measured on 2026-12-24 in runs of up to 100 s: 1.4 to 1.6 tiles a second with the hotspot at 91 C at most; the first version made 1.3 at up to 95 C.
  12 of 14 repeated textures were identical to the first version's, one differed by 1 of 255, and one had been made with an older job list.

The graphics card does all
AI work: on the owner's PC one tile on one CPU core already passed 80 C and added under 5% speed. Results differ from the approved test pictures by
0.3 to 3.8 of 255 on average. Reading the CPU temperature needs administrator rights and the installed FanControl program.

Model textures (`materials/models/...`) are loaded by the OpenGL renderer only. Converted skies, sprites, decals, cut-outs and models have not been
tried in the game yet.

## Tools

Python with NumPy, Pillow and ONNX Runtime DirectML does the work; PyTorch (CPU) with [Spandrel](https://github.com/chaiNNer-org/spandrel) only
converts `.pth` models to ONNX. PyTorch on the graphics card is not an option: AMD does not support this card on Windows
([source](https://rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html)). Krita is for hand correction
and redrawing.

### Installation

Run on 2026-12-22 from the project root:

```powershell
py -3.14 -m venv texture_remaster\venv
texture_remaster\venv\Scripts\python -m pip install numpy pillow onnxruntime-directml
texture_remaster\venv\Scripts\python -m pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
texture_remaster\venv\Scripts\python -m pip install spandrel onnx onnxscript
```

`.pth` files are Python pickles and can contain code. `convert.py` loads them only through Spandrel's restricted unpickler; PyTorch's
`weights_only=True` refuses these old files.

### Models on disk

The three models in the recipe (GTAV RGT-S, TextureDAT2, Texel-4) are in `texture_remaster/models`. The rejected ones, `venv/`, `working/` and
`gametest/` were deleted on 2026-12-24; to repeat the tests, install the packages again, download the models from the table and compare them with `SHA256SUMS`. Every model with a published hash matched it; Texel publishes none.

| File | Source | Licence | State |
|---|---|---|---|
| Texel-4, Texel-4.2 (ONNX; 4.2 rejected) | [Hugging Face](https://huggingface.co/TheRizzlers) | Non-commercial; CC0 | Tested |
| [GTAV RGT-S Dither](https://openmodeldb.info/models/4x-Textures-GTAV-rgt-s-dither), [TextureDAT2](https://openmodeldb.info/models/4x-TextureDAT2-otf) (ONNX) | [Phhofm releases](https://github.com/Phhofm/models/releases) | CC-BY-4.0 | Tested |
| [FSDedither](https://openmodeldb.info/models/4x-FSDedither), [FSDedither Riven](https://openmodeldb.info/models/4x-FSDedither-Riven) | OpenModelDB links | GPL-3.0 | Converted to ONNX, rejected |
| [Manga109Attempt](https://openmodeldb.info/models/4x-Manga109Attempt) | OpenModelDB link | CC-BY-4.0 | Converted to ONNX, rejected |
| ThiefGold, ThiefGoldMod | Google Drive | None listed | **Not available**: the links are dead and no copy with the published hash was found |

### Heat

An unpaced model run took this PC's GPU hotspot to 110 C. `gpu_guard.py` reads the AMD sensors, rests between small pieces of work and stops at
85 C. RGT-S and DAT2 still jump too fast in single bursts, so they run on the CPU.

## Folders and scripts

```text
texture_remaster/            ignored by Git: game art must not be committed
  source/<kind>/<container>  untouched originals, never written to after unpacking
  reports/                   inventory.csv, world_textures.csv, contact/
  testset/                   test originals and comparisons
  models/  working/          models and intermediate results
  compare/                   pictures for people: overview, textures/, game/
  gametest/                  separate copy of the game for the pictures
```

```powershell
python -I tools\texture_remaster\unpack.py reference\original-game\rewolf texture_remaster
python -I tools\texture_remaster\audit.py reference\original-game\rewolf texture_remaster "<folder of the older upscaled pack, optional>"
python -I tools\texture_remaster\testset.py texture_remaster
```

Then, with the venv's Python: `round1.py`, `round2.py`, `round3.py`, `compare.py`, and `gametest.py` for the in-game pictures; each explains
its arguments at the top.

The first three need no packages and only read the game folder. `world_textures.csv` is the base of the production manifest: stage F adds model, weights
hash, settings, gate results and approval to each row. Characters that Windows forbids in file names are written as `%xx`.

## Stages

| Stage | State |
|---|---|
| A Research, B Audit, C Test set, D Experiments | Done |
| E Evaluation | Waiting for the owner's verdict on the comparison pictures |
| F Pipeline | After E |
| G Production, in order of visible area | Only after E is approved |
| H Final correction | Top 100 by hand, then family consistency |

## Open points

- **Licences.** Texel-4 is non-commercial. Whether that limits *outputs* is unclear, so ask the author before a public release. The original
  artwork belongs to its owners in any case.
- **Two decals**, `{human2` and `{human3`, are named in maps but are not in the world WADs; they are in `decals.WAD`.

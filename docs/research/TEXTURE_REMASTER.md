# Texture remaster: research, audit and test plan

Status on 2026-12-22: stages A to D are done and the [test results](#test-results) are waiting for the owner's approval. **No production run has
been made.** The model and pipeline sections below were written before the tests; where they differ, the results win.

Each claim is marked: **[V]** read from a primary source or measured here, **[S]** second-hand or the author's own claim,
**[H]** hypothesis to test, **[R]** recommendation.

## Conclusions

1. The original WADs exist, so the source is lossless. `tools/texture_remaster/unpack.py` unpacks them. [V]
2. The folder `gunman chronicles ai upscaled text` is **not** a source. It is a 2019 ESRGAN pack; use it only as a comparison. [V]
3. World textures are 256 px at most and most are 64 or 128. A single 4x pass gives 256 to 1024 px, so 2K would only add size, even for artwork that is
   redrawn. The project owner set the ceiling at a smooth **1024 px** on 2026-12-22. [V sizes]
4. 100 textures cover 83% of the visible world surface. Manual work goes there first. [V]
5. Best in the tests: the average of GTAV RGT-S and TextureDAT2, softened with 10 to 35% plain Lanczos and corrected back to the original's colour.
   The expected winner (Texel-4 plus a GAN) was not it: Texel-4 draws hard dark outlines, the older GANs invent cracks. [V, by eye]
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

## Models

All ESRGAN models below use the same network size (64nf23nb), which is what makes weight interpolation possible.

| Model | Type, scale | Trained on | Licence | Role here |
|---|---|---|---|---|
| [Texel-4](https://huggingface.co/TheRizzlers/Texel-4) | CNN, 2x, L1 only, **no GAN** | Breath of the Wild and Bonelab textures; JPEG, BC1, noise, banding | Non-commercial | Faithful base. Can look "slightly painted" on gravel [S] |
| [Texel-4.2](https://huggingface.co/TheRizzlers/Texel-4.2) | Same, plus texture-statistics loss | Adds Poly Haven, DIV2K | CC0 | Slightly more detail, some invented grain [S] |
| [Texel-4.5](https://huggingface.co/TheRizzlers/Texel-4.5) | Faster network, 2x | Distilled from 4.2 | CC0 | Skip: speed is its point, quality is below 4.2 [S] |
| [ThiefGold](https://openmodeldb.info/models/4x-ThiefGold) | ESRGAN, 4x | Community Thief textures: wood, metal, stone | **None listed** | Detail source, closest era and material match |
| [ThiefGoldMod](https://openmodeldb.info/models/4x-ThiefGoldMod) | ESRGAN, 4x, from Manga109 | Similar | **None listed** | Alternative; dotted artefacts on bright images [S] |
| [Manga109Attempt](https://openmodeldb.info/models/4x-Manga109Attempt) | ESRGAN, 4x | Not listed on its page | CC-BY-4.0 | Clean edges; parent of several game models |
| [FSDedither](https://openmodeldb.info/models/4x-FSDedither) | ESRGAN, 4x | DIV2K+Flickr2K, Floyd-Steinberg and ordered dither | GPL-3.0 | Dithered photos |
| [FSDedither Riven](https://openmodeldb.info/models/4x-FSDedither-Riven) | Fine-tune of the above | More dither types, stronger pixel loss | GPL-3.0 | First choice for the dithered group |
| FSDedither Manga | ESRGAN, 4x | Drawn, non-realistic images | GPL-3.0 [S] | Screens and flat graphics |
| [GTAV RGT-S Dither](https://openmodeldb.info/models/4x-Textures-GTAV-rgt-s-dither) | Transformer, 4x | 7061 GTA V textures, dither, JPEG to 80 | CC-BY-4.0 | Modern candidate made for this kind of damage |
| [TextureDAT2 otf](https://openmodeldb.info/models/4x-TextureDAT2-otf) | Transformer, 4x | 30122 GTA V images, JPEG, noise, blur | CC-BY-4.0 | Second modern candidate |
| [UniScale Restore](https://openmodeldb.info/models/4x-UniScale-Restore), [V2 Soft](https://openmodeldb.info/models/4x-UniScaleV2-Soft) | ESRGAN, 4x | Game frames, edited photos | CC-BY-NC-SA-4.0 | The author suggests a 50/50 weight mix for game textures [S] |

Not in the first round, with reasons:

- **RealESRGAN, RealESRNet, BSRGAN**: built for heavily degraded photos. Expect smoothing and plastic surfaces on clean 8-bit art. [H]
  One of them can serve as a negative control. Code: [Real-ESRGAN](https://github.com/xinntao/Real-ESRGAN) (BSD-3), [BSRGAN](https://github.com/cszn/BSRGAN) (Apache-2.0).
- **SwinIR, HAT, DAT** general weights: photo-trained and strong on PSNR. In the Texel author's own benchmark SwinIR-M (41.4) and HAT (36.4) scored below
  Lanczos (45.7) on visual score while beating it on PSNR. [S: self-reported] The architecture matters less than the training data, so
  they are represented by the texture-trained DAT2 and RGT-S. Code: [SwinIR](https://github.com/JingyunLiang/SwinIR),
  [HAT](https://github.com/XPixelGroup/HAT), [DAT](https://github.com/zhengchen1999/DAT), [RGT](https://github.com/zhengchen1999/RGT) (all Apache-2.0).
- **Diffusion upscalers**: they invent content, which the brief forbids.

Not established by any source: how any of these colour-shift, tile, or hallucinate on *our* art. Model pages do not say, so stage D measures it.
None of the 4x models is documented as tile-aware.

### Topaz Gigapixel

| Model | Topaz's description ([source](https://docs.topazlabs.com/topaz-gigapixel/enhancements/ai-models/core-models)) | Use here |
|---|---|---|
| Art & CG | Illustrations, renders; keeps clean edges, avoids photographic texture | Skies, UI |
| Text & Shapes | Typography, logos, geometric shapes | Only as a guide layer for redrawing |
| High Fidelity | Sources that are already high resolution | Unsuitable: our sources are not |
| Low Resolution | Small, compressed images | The only general candidate |

Subscription, listed at $149 a year; a reviewer says one-time licences ended in October 2025, which covers legacy Gigapixel AI. [S]
Black box, no weight mixing. **Recommendation: do not buy it for this project.** [R] Reconsider if skies or UI fail with the free models.

## What earlier projects teach

| Project | What worked | What failed |
|---|---|---|
| [Thief Gold ESRGAN pack](https://www.ttlg.com/forums/showthread.php?t=149825) (maker of ThiefGold) | 8 variants per texture, best one chosen by eye; Manga109 family, own models, a dedither model | Tiling fixed by hand; users reported desaturated colours; transparency, books, water and sky needed repair |
| [Half-Life ESRGAN, Cyril Paulus](https://www.dsogaming.com/news/classic-half-life-gets-esrgan-ai-enhanced-hd-textures-available-for-download/) | Praised for staying close to the originals | Liquids and chrome corrupted. Manga109 use is only claimed by an unreliable page [S] |
| [Half-Life: Source, Gigapixel](https://www.moddb.com/mods/ai-uspcaled-textures) | Whole game covered | Grew from 4x to 16x; normal maps guessed from colour, sources disagree on coverage [S] |
| [Riven model](https://openmodeldb.info/models/4x-FSDedither-Riven) | Training for one game's dithering | No published write-up of the results was found |

Lessons used: choose per texture, correct colour in code, treat liquids, chrome and alpha separately, and leave normal maps out. Maps
derived from painted colour turn painted shadows into dents.

## Techniques

| Technique | Verdict before testing |
|---|---|
| **Weight interpolation** (average the network weights) | Needs the same network size and related training. The [ESRGAN paper](https://arxiv.org/pdf/1809.00219) reports smooth transitions without artefacts between a PSNR and a GAN model. ThiefGold with FSDedither share an ESRGAN parent [S]; ThiefGold with ThiefGoldMod come from different parents, so a mix may fail [H] |
| **Output blending** (average the pictures) | Works between any models, Texel and ESRGAN included. The paper found it leaves blur or noise. Useful only per frequency band or with a mask |
| **Frequency separation** | Core of pipeline C. Low band from the original, high band from the GAN, limited in strength |
| **Back-projection** | Shrink the result, compare with the original, add the difference back, 3 to 5 times. Removes the colour drift measured above. Not for dithered textures: it would restore the dither |
| **Dedithering** | Only where a dither score or the eye says so. `mayajumb`-style grit is artwork |
| **Wrap padding** | Always, per axis: pad 16 px or more from the opposite edge, upscale, crop. Texel's author asks for the same |
| **Inpainting** | Manual repairs only, in Krita |
| **Sharpening** | None by default |
| **8x** | One 4x AI pass, then Lanczos. A second GAN pass is forbidden: it amplifies the first one's inventions |

## Pipelines to compare

Every pipeline starts with *index to RGB, alpha split, hole fill, wrap pad* and ends with *crop, alpha merge, resize, checks*. All work is in
16-bit or float RGB; the result is never put back into a 256-colour palette.

| | Pipeline | Steps | Meant for |
|---|---|---|---|
| **0** | Control | Lanczos 4x | Everything must clearly beat this |
| **A** | Faithful | Texel-4 2x, then (a) Lanczos 2x or (b) Texel-4 again; back-projection | Plain surfaces, painted metal, fabric, skins |
| **B** | Era specialist | ThiefGold / ThiefGoldMod / mixes at 0.3, 0.5, 0.7; back-projection | Wood, stone, metal |
| **C** | Frequency hybrid | Low band from A, high band from B or RGT-S at 30 to 60%, reduced on edges and in flat areas | Likely default for rock, masonry, machinery [H] |
| **D** | Dither-aware | FSDedither Riven or GTAV RGT-S Dither; compared with [DitherDeleter](https://openmodeldb.info/models/1x-DitherDeleterV3-Smooth) followed by A | Dithered lights, quantised skies |
| **E** | Rebuild | Redraw letters and shapes as vectors over the original, keep the upscaled original as wear and dirt | Signs, screens, decals with text |
| **F** | Data channels | Upscale opacity or additive intensity as grey with A | Decals, sprites, masks |

A(b) runs Texel twice. It has no GAN, so the risk is softness, not invention; the test decides whether it beats (a).

## Profiles by material

Starting values, not results. "Detail" is the high-band strength in pipeline C.

| Profile | Pipeline | Detail | Output | Watch for |
|---|---|---:|---|---|
| Rock, terrain | C | 50% | 4x | Crystal facets, regular cracks |
| Metal, painted | C | 40% | 4x | New scratches; rivets must stay round and in place |
| Machinery | C, edges from A | 30% | 4x | Pipes that merge |
| Masonry, concrete | C | 45% | 4x | Mortar lines straight; grit kept |
| Carvings | A, hand correction | 15% | 4x | Changed glyphs |
| Wood | B | 60% | 4x | Grain direction |
| Foliage | B or C | 40% | 4x | Leaves turning into noise |
| Fabric, skin, organic | A | 10 to 20% | 4x | Faces: compare eyes and mouth by overlay |
| Deliberately plain | A | 0% | 2x or 4x | Any new detail is a failure |
| Liquid | A | 0 to 20% | 4x | Perfect wrap on both axes |
| Lettering, signs | E | - | 4x, 8x for the smallest; 1024 px at most | Exact letter shapes and spacing |
| Screens | E, or A if not readable | 0% | 4x | Flicker between frames |
| Lights with dots | D | - | 4x | Decide first: is the pattern the artwork? |
| Cut-outs | Colour as material, alpha by F | - | 4x | Fringe colour; coverage equal to the original |
| Weapons | C, edges from A, hand work | 30% | 4x | Seen closest of all. UV borders must not move |
| Skies | A or D | 0 to 20% | 4x | Pad each face with its real neighbours, not by wrapping |
| Chrome maps | F or none | 0% | 2x | Reflections, not surfaces |

## Test plan

24 textures. `testset.py` copies them to `texture_remaster/testset/00_original`.

| # | Texture | Profile | Pipelines |
|---|---|---|---|
| 1 | `Z_CLIF1` 256x256 | Rock | 0 A B C D |
| 2 | `CLIFF7` 256x256 | Rock, dark | 0 A B C |
| 3 | `GRAYSTON` 64x64 | Rock, smooth | 0 A B C |
| 4 | `sanddirt` 128x128 | Fine grain | 0 A B C |
| 5 | `rustrand` 128x128 | Metal plates | 0 A B C D |
| 6 | `rebsmoth` 128x128 | Plain | 0 A B |
| 7 | `rebgenrc` 128x128 | Painted metal | 0 A B C |
| 8 | `RUSTHULL` 128x128 | Machinery | 0 A B C |
| 9 | `mayajumb` 256x256 | Masonry with grit | 0 A B C D |
| 10 | `rebcmnt7` 128x160 | Concrete | 0 A B C |
| 11 | `mayacarv` 128x128 | Carving | 0 A B C |
| 12 | `BARNWOOD` 128x128 | Wood | 0 A B C |
| 13 | `jnglroot` 256x256 | Foliage | 0 A B C |
| 14 | `{CLIMBER` 64x128 | Cut-out | 0 A B F |
| 15 | `REBUNK1` 128x64 | Fabric | 0 A B |
| 16 | `!W_BLUE2` 128x128 | Liquid | 0 A B |
| 17 | `LIGHTRED` 64x64 | Dots | 0 A D |
| 18 | `GENERIC71` 96x64 | Lettering | 0 A B E |
| 19 | `REBSIN08` 64x32 | Tiny lettering | 0 A B E |
| 20 | `+0SCRBLU` 32x32 | Screen, all frames | 0 A E |
| 21 | `{EXITEMR` 80x16 | Decal | 0 E F |
| 22 | `v_shotgun` 256x231 | Weapon | 0 A B C |
| 23 | `demomanhead` 128x95 | Face | 0 A B |
| 24 | `M_fnk_ft` 256x256 | Sky | 0 A D |

Order of the runs:

1. Single models, no correction: Texel-4, Texel-4.2, ThiefGold, ThiefGoldMod, FSDedither Riven, GTAV RGT-S Dither, TextureDAT2, only where the table allows.
2. 2x against 4x reduced to 2x, on 1, 5, 9 and 22.
3. The best two or three: weight mixes against output blends, at equal strength.
4. Pipelines C to F.
5. Hand-corrected finals.

## Evaluation

There is no true high-resolution original, so no single number can pick a winner. Numbers reject; people choose.

**Automatic gates** (starting limits, to be tuned on pipeline 0 and the 2019 pack):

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

A pipeline becomes a profile when it passes the gates, beats the control on material and is never vetoed. If nothing beats the control, the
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
pictures. `converter/heat.py` keeps the temperatures below the owner's limits (GPU 85 C, hotspot 100 C, CPU 80 C). The graphics card does all
AI work: on the owner's PC one tile on one CPU core already passed 80 C and added under 5% speed. Results differ from the approved test pictures by
0.3 to 3.8 of 255 on average. Reading the CPU temperature needs administrator rights and the installed FanControl program.

Model textures (`materials/models/...`) are loaded by the OpenGL renderer only. Converted skies, sprites, decals, cut-outs and models have not been
tried in the game yet.

## Tools

| Tool | Decision |
|---|---|
| Python with NumPy, Pillow, ONNX Runtime DirectML | **Main pipeline.** `onnxruntime-directml` 1.24.4 has a wheel for the installed Python 3.14 [V]. Whether RGT and DAT run fully on this GPU is untested [H]; they can fall back to the CPU |
| PyTorch (CPU) and [Spandrel](https://github.com/chaiNNer-org/spandrel) | Only to mix ESRGAN weights and convert `.pth` to ONNX |
| PyTorch on the GPU | No. AMD lists this card as unsupported on Windows and validates Windows 11 only ([source](https://rocm.docs.amd.com/projects/install-on-windows/en/latest/reference/system-requirements.html)); this PC runs Windows 10. Community builds exist [S] |
| [chaiNNer](https://github.com/chaiNNer-org/chaiNNer) 0.26.1 | Optional, for quick looks. On AMD under Windows it uses NCNN, so transformer models may not convert [H] |
| [Krita](https://krita.org) | Installed. Hand correction and redrawing |
| ComfyUI, Photoshop, ImageMagick, OpenCV | Not needed. ComfyUI is aimed at diffusion |
| [Upscayl](https://github.com/upscayl/upscayl) | No per-category models, mixing or wrap padding |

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

In `texture_remaster/models`, with `SHA256SUMS`. Every model with a published hash matched it; Texel publishes none.

| File | Source | State |
|---|---|---|
| Texel-4, Texel-4.2 (ONNX) | Hugging Face | Tested |
| GTAV RGT-S Dither, TextureDAT2 (ONNX) | [Phhofm releases](https://github.com/Phhofm/models/releases) | Tested |
| FSDedither, FSDedither Riven, Manga109Attempt | OpenModelDB links | Converted to ONNX, tested |
| **ThiefGold, ThiefGoldMod** | Google Drive | **Not available**: the links are dead and no copy with the published hash was found |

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

- **Licences.** ThiefGold and ThiefGoldMod have none listed; Texel-4 and UniScale are non-commercial. Whether that limits *outputs* is unclear, so
  ask the authors before a public release. The original artwork belongs to its owners in any case.
- **Second-hand details.** FSDedither Manga and the parents of ThiefGold come from an extract of the archived
  [upscale wiki](https://gwern.net/doc/www/upscale.wiki/6a2f0435ebdeb3191d4e17408c5367cef41312d4.html) that was not checked word for word.
- **Two decals**, `{human2` and `{human3`, are named in maps but are not in the world WADs; they are in `decals.WAD`.

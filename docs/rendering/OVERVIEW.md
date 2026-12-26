# Rendering overview

The game has three renderers. The third, [path tracing](rt/OVERVIEW.md) (`ref_rt.dll`, folder `ref/rt`, `patches/renderer/rt`,
`play_pathtracing.bat`, `rt.cfg`), needs a ray tracing graphics card and has its own guide; the tables here compare the other two. Each is a separate DLL that the engine loads at start; only one runs at a time.

| | OpenGL | Vulkan |
|---|---|---|
| Module | `ref_gl.dll` | `ref_vk.dll` |
| Launcher | `play_opengl.bat` | `play_vulkan_raster.bat`, `play_vulkan.bat` (ray tracing allowed) |
| Source | `external/xash3d-fwgs/ref/gl` | `external/xash3d-fwgs/ref/vk` |
| Project changes | [patches/renderer/gl](../../patches/renderer/gl) | [patches/renderer/vk](../../patches/renderer/vk) |
| Guide | [gl/](gl/OVERVIEW.md) | [vk/](vk/OVERVIEW.md) |
| Settings file in `run/rewolf` | `opengl.cfg` | `vk.cfg` |
| Cvars of its own | `gl_*`, `r_rt_*`, `r_probe_gi*` | `vk_*`, `rt_*` |

## Behaviour that differs

| | OpenGL | Vulkan |
|---|---|---|
| Post-processing, world lighting, per-pixel lights | Yes | Yes, ported from OpenGL ([how](vk/OVERVIEW.md#effects-ported-from-opengl)) |
| Enhanced surfaces, water and reflections (`r_enhance`) | No | Yes, without ray tracing ([guide](vk/ENHANCED_PATH.md)) |
| Flashlight, videos, gamma, brightness, custom skyboxes | Yes | Yes |
| Ray tracing | Compute shaders, optional, static map geometry only, off by default | Hardware ray tracing, optional, off by default ([Vulkan](vk/OVERVIEW.md#ray-tracing)) |
| Water ripples, underwater fog | Yes | Yes |
| Video menu | "Graphics effects" and "Experimental" | "Graphics effects" and "Ray tracing" |
| VSync | `gl_vsync`; switched on once at first start | `gl_vsync` |
| Frame rate limit | `fps_max`, with VSync on or off | The same |

Game logic, saves, HUD code, subtitles and the console are the same under both.

## Where to add or change code

| The change | Goes in | Patch folder |
|---|---|---|
| Only affects OpenGL drawing | `ref/gl` | `patches/renderer/gl/` |
| Only affects Vulkan drawing or shaders | `ref/vk` | `patches/renderer/vk/` |
| Should work under both | The engine (`engine/`) if it can be done there, otherwise once in each renderer | `patches/engine/` |
| Menu entry | `3rdparty/mainui` | `patches/ui/` |

Rules:

1. A patch in `patches/renderer/<gl, vk or rt>/` touches only `ref/<gl, vk or rt>/`, and no other patch touches `ref/`. `patches.py` rejects a
   patch that breaks this.
2. Engine and menu code that serves one renderer only must check the loaded renderer (`r_refdll_loaded`, value `gl`, `vk` or `rt`).
3. Neither renderer includes code from the other. `ref/gl` and `ref/vk` share only upstream's `ref/` headers and the engine interface.
4. A setting that both renderers should honour needs the same cvar name in both, because a renderer's cvars are removed when it unloads.
5. Test under both renderers after any change outside `ref/`.

A new patch for a renderer:

```powershell
python -I scripts\patches.py refresh external\xash3d-fwgs --new patches\renderer\gl\19_short_name.patch
```

`refresh` already puts edits to an owned file back into its patch. `--new` collects every unowned file into one patch, so create
renderer and engine patches one at a time.

## Choosing a renderer

Pick it under Options > Video > Video modes. The game restarts and returns to that page; a running game is saved and reloaded. `play.bat` starts with the saved choice (OpenGL
if nothing is saved). The other launchers force a renderer with `-ref` at each start.

More: [compatibility](COMPATIBILITY.md), [changing renderer during a game](LIVE_SWITCHING.md).

## Why the code lives where it does

`ref/gl` and `ref/vk` are upstream folders, so upstream updates stay easy to apply. The project adds the matching `patches/renderer/`
and `docs/rendering/` folders with the same two names. See [decision 0005](../decisions/0005-one-project-two-renderers.md).

# Visual testing

`tools/visual_test/vtest.py` takes the same pictures of the game again and again, to compare renderer changes. It needs Python, and Pillow for
`compare`. It runs a staged copy of the game, never `run/`.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\stage.ps1 -RunDir visual_tests\run_enhanced
python tools\visual_test\vtest.py shoot --run visual_tests\run_enhanced --out visual_tests\shots --variants enhanced
python tools\visual_test\vtest.py compare visual_tests\shots original enhanced
```

Copy a `vk.cfg` with `rt_force_disable "1"` into `<folder>\rewolf` first, or the menu's ray tracing setting decides.

| Option | Meaning |
|---|---|
| `--loc a,b` | Only these places |
| `--variants a,b` | Named sets of console commands from `locations.json`. All are photographed in the same paused game |
| `--overwrite` | Replace pictures. Without it existing ones are kept |
| `--visible` | Show the window. Normally it is on a hidden desktop |
| `--args="-vkvalidate"` | More engine options |

Everything is in `visual_tests/`, which Git ignores. Pictures are in `shots/<map>/<place>/<variant>.png`.

## What it guarantees, and how

| Requirement | How | Checked |
|---|---|---|
| 1920x1080 | `-width`, `-height`, windowed | The size of every PNG; an error if it differs |
| 20 fps | `fps_max 20`, `gl_vsync 0`. The engine does not accept less (`MIN_FPS`) | Two pictures 50 frames apart; the result line has `fps` |
| Vulkan | `-ref vk` | The log |
| No focus, no mouse | Separate Windows desktop, `-noenginemouse`, below-normal priority | `focus_stolen` and `mouse_clipped` in the result line |
| A cool GPU | Stops at a hotspot of 85 °C (AMD only) | `max_hotspot` |
| Clean picture | HUD sprites, crosshair, weapon and console text off | By eye |
| The same view | The map's entities are replaced by a `.ent` file with the player start at the camera; no gravity, `noclip`, then `pause`. Fixed time step of 1/20 s | See below |

Pictures of the same place from two runs of the same build are not always identical: birds, sparks, fire and moving water can be at another moment.
Variants of one run share the same moment. Monsters that would attack the camera are left out with `"without"`.

## Places

| Place | Map | Shows |
|---|---|---|
| `courtyard` | `mayan1` | Daylight, stone, grass, sky |
| `flooded_hall` | `mayan6` | Water in a dark room with one bright spot |
| `sunlit_ruins` | `demo7` | Pale stone in full sun, plants, a pond |
| `command_centre` | `city2a` | Metal floor, holograms, screens, people |
| `canyon_bridge`, `reactor_ring` | `rust2a` | Rusty grid and coloured light; round metal walls and a beam |
| `lava_walkway` | `rust8a` | Lava, sparks, lamps, dark metal |
| `desert_town` | `west4a` | Orange dusk, hard shadow edge |

To go there by hand: `map <map>`, `noclip`. Positions and angles are in `tools/visual_test/locations.json`.

A place is a line in that file: `pos` is the position of the eye, `pitch` is positive downwards. `commands` run before the pause.

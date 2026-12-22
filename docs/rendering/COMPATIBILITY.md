# Renderer compatibility

Checked on 2026-12-22 on one PC (AMD RX 6650 XT) by loading `city1a`, `rebar2a`, `west3a` and `rust1` under each renderer and comparing
screenshots and logs. Not a play test: no combat, no level change, no custom sky map looked at closely.

## The same under both

| Item | Result |
|---|---|
| World, lightmaps, HUD, subtitles, menu text, menu background map | Drew the same on the four maps (`rust1` was black under both when captured) |
| Saves | A save made under OpenGL loaded under Vulkan, and the reverse. Saves hold game state only |
| Game, engine and menu files | One copy, shared |

Missing sounds and HUD sprites in the log appeared under both: they are absent from the game data.

## Different

| Item | OpenGL | Vulkan |
|---|---|---|
| Custom skybox set by a map | Yes | Not implemented (`R_TextureSetupCustomSky`) |
| Gamma and brightness sliders | Yes | Logs `R_GammaChanged` as not implemented |
| Screen rotation and scale | Yes | Not implemented |
| Vertical sync switch | Works | Has no effect |
| Overbright, detail textures, filtering, water ripples, VBO | Yes | Not present; hidden in Video options |
| Post-processing and world lighting | Yes | No |
| Unloading models at a level change | Normal | Logs `Mod_ProcessRenderData destroy` and `FIXME Trying to unload brush model` |
| Settings | `opengl.cfg` | `vk.cfg`. A renderer's own settings do not carry to the other |

# Debugging the Vulkan renderer

Add options at the end of the launcher, for example `run\play_vulkan_raster.bat -vkdebug`.

| Option | Effect |
|---|---|
| `-vkvalidate` | Validation layer with synchronisation and best-practice checks. **Breaks into the debugger on an error**, so start the game from a debugger. Needs the Vulkan SDK |
| `-vkvalidate_gpu` | With `-vkvalidate`: also check inside shaders. **Not with ray tracing**: on an RX 6650 XT it became so slow that Windows reset the graphics driver (`VK_ERROR_DEVICE_LOST`) |
| `-vkdebug` | Object names and labels for RenderDoc and similar tools |
| `-vkverboselogs` | Verbose renderer log |
| `-vkdebugmem` | Log device memory allocations |
| `-vkperfquery` | GPU performance counters, if the device supports them |
| `-vkdbg_shaderprintf` | `debugPrintfEXT` in shaders |

| Console | Effect |
|---|---|
| `r_speeds 1` and up | Timings on screen. `r_speeds_graph`, `r_speeds_mlist` and `r_speeds_mtable` give details |
| `vk_debug_log <modules>` | Debug log for selected modules |
| `r_infotool 1` | Information about what is under the crosshair (cheat) |
| `r_lightmap 1` | Lightmap only (cheat) |
| `rt_debug_display_only`, `rt_debug_flags` | Show one part of the ray traced image |
| `rt_debug_lights_dump` | Log all lights of the next frame |
| `rt_debug_reload_pipelines` | Reload `rt.meat` |
| `texturelist` | Loaded textures |

## Symptoms

| Symptom | Look at |
|---|---|
| Dark rooms in ray tracing mode | No `.rad` light data; raise `rt_fill` or `rt_brightness` |
| Ray tracing cannot be switched on | `rt_force_disable` in `run/rewolf/vk.cfg` |
| `staging exhausted` | [Staging ring](RESOURCE_MANAGEMENT.md#staging-ring) |
| Renderer does not start after a shader change | Were `*.spv` and `rt.meat` staged? Does `spirv-val` accept them? |
| `NOT_IMPLEMENTED` lines | Known gaps; see [status](OVERVIEW.md#status) |

Send `run/logs/engine_verbose.log` with a report. `logs/engine.log` hides repeated lines.

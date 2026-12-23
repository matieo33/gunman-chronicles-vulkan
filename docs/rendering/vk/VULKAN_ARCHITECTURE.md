# Vulkan architecture

## Layers

```mermaid
flowchart TD
  rmain[vk_rmain.c engine interface] --> scene[vk_scene.c]
  scene --> geo[brush, studio, sprite, beams, particles]
  geo --> render[vk_render.c draw list]
  render --> raster[raster passes]
  render --> rtx[vk_rtx.c ray tracing]
  raster --> fc[vk_framectl.c]
  rtx --> fc
  fc --> wrap[vulkan/ device, memory, images, barriers, swapchain]
```

Geometry code does not record Vulkan commands. It writes vertices to a shared buffer and queues draws; `vk_render.c` turns the queue
into commands. The same models feed the ray tracing acceleration structures.

## Start-up order (`R_VkInit` in `vk_core.c`)

1. Console variables. `rt_force_disable` is read here, so it must already be in `vk.cfg`.
2. Window, Vulkan instance (API 1.3), surface, device: [device initialisation](DEVICE_INITIALIZATION.md).
3. Resources, images, command buffers, device memory, staging: [resources](RESOURCE_MANAGEMENT.md).
4. Pipelines, descriptors, frame control and swapchain, geometry buffer, render.
5. Models, scene, textures, overlay, brushes.
6. If ray tracing is available: lights, ray tracing.
7. Sprites, beams.

Order matters: each step uses the ones before it.

## A frame

| Phase | What happens |
|---|---|
| Idle -> FrameBegan | Wait for the fence of this frame slot, free its staging data, acquire a swapchain image |
| FrameBegan -> FrameRendered | `VK_RenderBegin`, scene, `VK_RenderEnd` (raster) or `VK_RenderEndRTX` (ray traced) |
| FrameRendered -> RenderingEnqueued | 2D overlay |
| RenderingEnqueued -> Submitted | Submit to the queue and present |

Two frames can be in flight. The number is defined three times: `MAX_CONCURRENT_FRAMES` in `vk_framectl.h` and in `vk_render.c`, and
`MAX_FRAMES_IN_FLIGHT` in `vk_rtx.c`. Change them together.

There are three render pass variants: clear and draw; keep the previous image (`raster_keep`, patch 05, loading screens); and draw 2D
after ray tracing wrote the image.

## Limits

| Constant | Value | File |
|---|---|---|
| `MAX_TEXTURES` | 4096 | `vk_const.h` |
| `MAX_SCENE_ENTITIES` | 2048 | `vk_const.h` |
| `MAX_POINT_LIGHTS`, `MAX_SURFACE_LIGHTS` | 256 each | `vk_const.h` |
| `MAX_DRAW_COMMANDS` | 8192 | `vk_render.c` |
| `MAX_UNIFORM_SLOTS` | 4097 | `vk_render.c` |
| Static / dynamic vertices | 131,072 / 262,144 | `vk_geometry.c` |
| Device memory slots | 128 | `vulkan/VDevmem.c` |
| Staging ring | 1 GB (patch 05; upstream 512 MB) | `vulkan/VStaging.c` |

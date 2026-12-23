# Synchronisation

## Between CPU and GPU

Two frame slots. Each has a command buffer and a fence. `R_BeginFrame` waits for the fence of the slot it is about to reuse (up to 10
seconds, then logs an error and keeps waiting), then frees the staging memory of that frame.

## Between submissions

| Semaphore | Signalled by | Waited on by |
|---|---|---|
| Image acquired (per frame) | Acquiring the swapchain image | This frame's submit |
| Present (per swapchain image) | This frame's submit | Present |
| `sem_done2` (per frame) | This frame's submit | The next frame's submit |

`sem_done2` makes consecutive frames run strictly one after another on the GPU, because they share resources such as the depth image and
acceleration structures. A comment in `vk_framectl.c:492` plans to replace it with barriers.

## Within a frame

Barriers go through `vulkan/VBarrier.c`, which uses `synchronization2`. Buffers and images remember their last stage, access and layout;
code states what it needs next and the module works out the barrier.

- Do not add direct `vkCmdPipelineBarrier` calls: the remembered state would become wrong. The existing exceptions are mip map and
  upload code in `vulkan/VImage.c` and `vulkan/VPerfQuery.c`.
- Swapchain images change layout inside the render passes.

## Checking

Run with `-vkvalidate`. It enables synchronisation validation, which reports missing barriers. It is slow, and the renderer stops in the
debugger on the first error.

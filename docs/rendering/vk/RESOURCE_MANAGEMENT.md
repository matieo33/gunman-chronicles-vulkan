# Resources and memory

| Module | Responsibility |
|---|---|
| `vulkan/VDevmem.c` | Device memory in 64 MB blocks (larger if one request needs it), at most 128 blocks. `-vkdebugmem` logs allocations |
| `std/alolcator.c` | Pool and ring allocators. Only bookkeeping, no Vulkan |
| `vulkan/VBuffer.c`, `VImage.c` | Buffers and images; images track their layout for barriers |
| `vulkan/VStaging.c` | One 1 GB ring for uploads, shared by up to 8 named users |
| `vk_geometry.c` | One vertex and index buffer: static part for the map, dynamic part per frame. 16-bit indices |
| `vulkan/VResource.c` | Registry of named resources the ray tracing passes ask for |
| `vk_textures.c`, `r_textures.c` | Texture table, loading, samplers, default and sky textures |

## Staging ring

Uploads are written to the ring and copied by the GPU. Space is freed when the frame that used it has finished, using the ring
position stored as the frame's tag.

If the ring is full, the log says who asked for how much (`staging exhausted: user=...`, patch 05) and the renderer asserts.

**The bug behind the ring fix in patch 05:** loading a map leaves two frames in flight with the same tag. The first free empties and resets
the ring. The second one then moved `tail` beyond the live data, so the ring believed almost everything was in use, at any size. A free
with a tag newer than `head` is now ignored while the ring has not wrapped. If you see "exhausted" with little actually allocated,
suspect the tags, not the size.

The upstream unit test for this allocator passes with the fix; see [testing](../../development/TESTING.md#engine-unit-tests).

## Adding a resource

- Create buffers and images through the wrappers, never with raw Vulkan calls, so barriers and debug names work.
- Give everything a `debug_name`; validation messages show it.
- Per-frame data must not be overwritten while the previous frame is still running: use the dynamic geometry or uniform ranges.

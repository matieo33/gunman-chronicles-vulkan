# Swapchain

`vulkan/VSwapchain.c`, used by `vk_framectl.c`.

| Property | Value |
|---|---|
| Format | `B8G8R8A8_UNORM`, fixed. sRGB is not used because the image needs storage usage |
| Present mode | FIFO with `gl_vsync 1`; otherwise immediate or mailbox if the driver offers one. The swapchain is rebuilt on change |
| Image count | Surface minimum + 1 |
| Depth | One image shared by all frames; `D32_SFLOAT` is the first choice |
| Usage | Colour attachment and transfer source; with ray tracing also transfer destination and storage |

The swapchain is recreated when the window size changes or when acquiring or presenting reports it as out of date. Creation destroys
the depth image, views and framebuffers and builds new ones.

Patch 05 adds a second framebuffer path with `loadOp = LOAD`. While connecting or loading it is used for swapchain images that already
hold a rendered game frame, so the last frame stays visible behind the loading text.

To add other present modes: query the surface's present modes and choose in `VSwapchain.c:109`; the alternatives are there as comments.

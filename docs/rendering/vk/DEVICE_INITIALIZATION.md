# Device initialisation

`vk_core.c` creates the instance, `vulkan/VDevice.c` the device.

## Instance

Vulkan API 1.3 with the extensions SDL2 asks for the window. With `-vkdebug`, `-gldebug` or `-vkvalidate` it adds
`VK_EXT_debug_utils`. With `-vkvalidate` it also enables the Khronos validation layer; see [debugging](DEBUGGING.md).

## Device extensions

| Group | Extensions | If missing |
|---|---|---|
| Required | `VK_KHR_swapchain` | Device not usable |
| Ray tracing | Acceleration structure, ray tracing pipeline, deferred host operations, ray query | Raster only |
| Debugging | Non-semantic shader info; NV diagnostic checkpoints and config | Feature off |
| Profiling | Calibrated timestamps, performance query (`-vkperfquery`) | Feature off |

`synchronization2` (Vulkan 1.3) is required: barriers use it.

`vk_core.rtx` is true if the device has the ray tracing extensions and `rt_force_disable` is 0. The read-only cvar `rt_capable` shows
the result. `vk_raytracing` switches ray tracing at run time.

## Device selection

The code goes through the devices and uses the first one that can be created. Two weaknesses, both upstream:

- `vk_device_target_id` is defined but the block that would honour it is disabled (`#if 0`).
- `vkGetDeviceQueue` is called with family 0 and index 0 whatever family was selected. This works when family 0 supports graphics
  and presentation, as on common desktop GPUs.

Tested on one device: AMD RX 6650 XT.

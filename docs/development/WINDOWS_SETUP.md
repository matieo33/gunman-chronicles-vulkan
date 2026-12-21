# Windows setup

Built and run on Windows 10 (19045).

`RUN_ME_bootstrap.bat` installs what is missing with winget. By hand:

| Tool | Used version | Notes |
|---|---|---|
| Visual Studio or Build Tools, workload "Desktop development with C++" | 18.7.3 | Any version with the x64 C++ tools and CMake 3.21 or newer should work; only this one was tested. Includes CMake |
| [Vulkan SDK](https://vulkan.lunarg.com/) | 1.4.370.0 | Sets `VULKAN_SDK`; open a new shell afterwards |
| Python 3 | 3.14.6 | Must be on `PATH` as `python` |
| Git | 2.55 | |
| Gunman Chronicles | retail | Any folder. Staging asks for it the first time and saves it as `$GameDir` in `scripts\config.local.ps1`. Needed for staging, not for building |

A GPU driver with Vulkan 1.3 is needed to play.

Then:

```powershell
scripts\fetch_deps.ps1
scripts\build.ps1 -Target all
```

`fetch_deps.ps1` downloads the engine with its submodules from GitHub and SDL2 (checked against a SHA-256).

> The restructured bootstrap and download steps were not run end to end: on the development PC all tools and dependencies were already
> present. Building from a fresh clone with copied dependencies was verified.

# Linux

**Not supported and never built.** This page lists what is known to be in the way.

| Part | State |
|---|---|
| Engine and `ref_vk` | Upstream supports Linux. The project's patches were written and tested on Windows only. The save-name fallback that patch 06 adds to the Windows loader already exists in the POSIX one (`lib_posix.c:370`) |
| Game DLLs | `CMakeLists.txt` accepts only MSVC. The source uses MSVC extensions: VC6 loop scope (`/Zc:forScope-`), `/permissive`, temporaries bound to non-const references |
| `long` | 8 bytes on Linux x64, 4 on Windows. The [porting notes](../porting/64BIT_PORTING.md) and the ABI check assume Windows |
| Client input | `inputw32.cpp` uses the Win32 API |
| Scripts | `scripts/*.py` are portable, except that `check_abi.py` needs `cl`. The rest is PowerShell with Windows tools |

A port would start with making the game source compile with `clang -fms-extensions`, and removing the reliance on VC6 loop scope.

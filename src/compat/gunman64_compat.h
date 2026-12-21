// Force-included (/FI) into every game source file by the root CMakeLists.txt.
// Holds shims for differences between the VC6 runtime and a current one.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <ctype.h>
#ifdef _WIN32
#  define stricmp  _stricmp
#  define strnicmp _strnicmp
#endif
#ifdef __cplusplus
#  include <cmath>
#  include <cstdlib>
using std::abs;   // old CRT had abs(float/double) overloads in global scope
#endif
// Pointer-sized integer for the (few) places the decomp stores pointers in 32-bit fields.
typedef uintptr_t gc_uintptr;

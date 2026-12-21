// Force-included into every decomp source file by game\CMakeLists.txt (/FI).
// Keeps edits to the decomp tree itself at zero: all 64-bit shims live here.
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

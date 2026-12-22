cmake_minimum_required(VERSION 3.21)
project(GunmanChronicles64 LANGUAGES C CXX)

# Builds the 64-bit game DLLs and the diagnostic tools. The engine has its own upstream build system (waf) and is
# built by scripts/build_engine.ps1; see docs/development/BUILDING.md.

if(NOT MSVC OR NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
  message(FATAL_ERROR "The game source needs the MSVC x64 compiler: it relies on MSVC extensions such as VC6 "
                      "for-loop scope and binding temporaries to non-const references.")
endif()

set(ENGINE_DIR "${PROJECT_SOURCE_DIR}/external/xash3d-fwgs" CACHE PATH
    "Patched xash3d-fwgs checkout; provides freevgui and the VGUI support API header")
set(CMAKE_CXX_STANDARD 14)
set(CMAKE_RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")   # build/x64/bin/<config>

# Settings shared by both game DLLs.
add_library(gunman_common INTERFACE)
target_compile_definitions(gunman_common INTERFACE
  WIN32 _WINDOWS NDEBUG QUIVER VOXEL QUAKE2 _CRT_SECURE_NO_WARNINGS _CRT_NONSTDC_NO_DEPRECATE)
target_include_directories(gunman_common INTERFACE src/game/engine src/game/common src/game/pm_shared src/game/dlls)
target_compile_options(gunman_common INTERFACE
  /MP /Zi /W3 /wd4244 /wd4267 /wd4305 /wd4018 /wd4996
  /Zc:forScope-   # VC6 scope: the source uses loop variables after the loop
  /permissive
  /FI "${PROJECT_SOURCE_DIR}/src/compat/gunman64_compat.h")
target_link_options(gunman_common INTERFACE /DEBUG /MAP)

# See cmake/build_id.cmake
set(GENERATED_DIR "${CMAKE_BINARY_DIR}/generated")
add_custom_target(gunman_build_id
  COMMAND "${CMAKE_COMMAND}" "-DSOURCE_DIR=${PROJECT_SOURCE_DIR}" "-DOUTPUT=${GENERATED_DIR}/gunman_build_id.h"
          -P "${PROJECT_SOURCE_DIR}/cmake/build_id.cmake"
  BYPRODUCTS "${GENERATED_DIR}/gunman_build_id.h"
  COMMENT "Build id" VERBATIM)
target_include_directories(gunman_common INTERFACE "${GENERATED_DIR}")

include(cmake/freevgui.cmake)
add_subdirectory(src/game/dlls)
add_subdirectory(src/game/cl_dll)
add_dependencies(gunman_server gunman_build_id)
add_dependencies(gunman_client gunman_build_id)

enable_testing()
add_subdirectory(tools)

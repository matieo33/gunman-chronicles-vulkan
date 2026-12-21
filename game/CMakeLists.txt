cmake_minimum_required(VERSION 3.20)
project(gunman64 C CXX)
if(NOT MSVC)
  message(FATAL_ERROR "Use the MSVC x64 toolchain (scripts/patch_decomp.py already rewrote SetThink-style calls; the decomp still relies on MSVC extensions such as binding temporaries to non-const references).")
endif()
set(DECOMP_ROOT "D:/Projects/sdk-decomps-gunman-chronicles" CACHE PATH "decomp tree")
set(CMAKE_CXX_STANDARD 14)

# Authoritative source lists come from the original VC6 projects (124 server / 70 client sources).
function(dsp_sources dsp base out)
  file(STRINGS "${dsp}" lines REGEX "^SOURCE=[^$]+\\.(cpp|c)$")
  set(res "")
  foreach(l ${lines})
    string(REGEX REPLACE "^SOURCE=" "" p "${l}")
    string(REPLACE "\\" "/" p "${p}")
    string(REGEX REPLACE "\r$" "" p "${p}")
    get_filename_component(abs "${base}/${p}" ABSOLUTE)
    list(APPEND res "${abs}")
  endforeach()
  list(REMOVE_DUPLICATES res)
  set(${out} "${res}" PARENT_SCOPE)
endfunction()

dsp_sources("${DECOMP_ROOT}/dlls/hl.dsp"        "${DECOMP_ROOT}/dlls"   SERVER_SRC)
dsp_sources("${DECOMP_ROOT}/cl_dll/cl_dll.dsp"  "${DECOMP_ROOT}/cl_dll" CLIENT_SRC)

set(COMMON_DEFS WIN32 _WINDOWS NDEBUG QUIVER VOXEL QUAKE2 _CRT_SECURE_NO_WARNINGS _CRT_NONSTDC_NO_DEPRECATE)
set(COMMON_INC "${DECOMP_ROOT}/engine" "${DECOMP_ROOT}/common" "${DECOMP_ROOT}/pm_shared" "${DECOMP_ROOT}/dlls")
# /Zc:forScope- reproduces VC6 for-loop variable scope (decomp uses loop vars after the loop).
set(COMMON_OPTS /MP /Zi /Zc:forScope- /W3 /wd4244 /wd4267 /wd4305 /wd4018 /wd4996 /permissive- /FI "${CMAKE_CURRENT_SOURCE_DIR}/compat/gunman64_compat.h")
# /permissive- would reject the old SetThink style, so relax it:
list(REMOVE_ITEM COMMON_OPTS /permissive-)
list(APPEND COMMON_OPTS /permissive)

add_library(gunman_server SHARED ${SERVER_SRC})
set_target_properties(gunman_server PROPERTIES OUTPUT_NAME gunman PREFIX "")
target_compile_definitions(gunman_server PRIVATE ${COMMON_DEFS} VALVE_DLL)
target_include_directories(gunman_server PRIVATE ${COMMON_INC})
target_compile_options(gunman_server PRIVATE ${COMMON_OPTS})
# hl.def exports only GiveFnptrsToDll; x64 has no name decoration so the name is unchanged.
target_link_options(gunman_server PRIVATE "/DEF:${DECOMP_ROOT}/dlls/hl.def" /DEBUG /MAP)

# --- freevgui: open-source 64-bit-capable VGUI1 (from the engine tree), compiled INTO client.dll ---
# The engine probes the client library for GetVGUISupportAPI / InitVGUISupportAPI (VGui_LoadProgs),
# which freevgui exports when built with INTERNAL_VGUI_SUPPORT. An OBJECT library (not a static lib)
# keeps those dllexport symbols from being dropped by the linker.
set(ENGINE_DIR "" CACHE PATH "xash3d-fwgs-vk source tree (provides 3rdparty/freevgui and engine/vgui_api.h)")
# scripts/03 passes -DFREEVGUI_DIR=<patched copy>; default to the engine tree's pristine copy.
if(NOT FREEVGUI_DIR)
  set(FREEVGUI_DIR "${ENGINE_DIR}/3rdparty/freevgui")
endif()
if(ENGINE_DIR AND EXISTS "${FREEVGUI_DIR}/vgui.h")
  file(GLOB FREEVGUI_SRC
    "${FREEVGUI_DIR}/*.cpp"
    "${FREEVGUI_DIR}/controls/*.cpp"
    "${FREEVGUI_DIR}/platform/common/*.cpp"
    "${FREEVGUI_DIR}/platform/win32/*.cpp"
    "${FREEVGUI_DIR}/platform/xash3d-fwgs/*.cpp")
  add_library(freevgui_obj OBJECT ${FREEVGUI_SRC})
  target_include_directories(freevgui_obj BEFORE PRIVATE "${FREEVGUI_DIR}" "${ENGINE_DIR}/engine" "${ENGINE_DIR}/common" "${ENGINE_DIR}/public")
  target_compile_definitions(freevgui_obj PRIVATE INTERNAL_VGUI_SUPPORT _CRT_SECURE_NO_WARNINGS NOMINMAX)
  target_compile_options(freevgui_obj PRIVATE /W3 /EHsc)
  set(HAVE_FREEVGUI ON)
else()
  message(WARNING "freevgui not found (set -DENGINE_DIR=...): client.dll will fail to link on vgui::* symbols")
  set(HAVE_FREEVGUI OFF)
endif()

if(HAVE_FREEVGUI)
  add_library(gunman_client SHARED ${CLIENT_SRC} "${CMAKE_CURRENT_SOURCE_DIR}/compat/gc_makestring_client.cpp" $<TARGET_OBJECTS:freevgui_obj>)
else()
  add_library(gunman_client SHARED ${CLIENT_SRC} "${CMAKE_CURRENT_SOURCE_DIR}/compat/gc_makestring_client.cpp")
endif()
set_target_properties(gunman_client PROPERTIES OUTPUT_NAME client PREFIX "")
target_compile_definitions(gunman_client PRIVATE ${COMMON_DEFS} CLIENT_DLL)
# Valve VGUI1 headers (the decomp client was written against these); freevgui keeps the same public API/vtable order.
target_include_directories(gunman_client PRIVATE ${COMMON_INC} "${DECOMP_ROOT}/utils/vgui/include")
target_compile_options(gunman_client PRIVATE ${COMMON_OPTS})
target_link_libraries(gunman_client PRIVATE winmm wsock32 user32 gdi32 advapi32)
target_link_options(gunman_client PRIVATE /DEBUG /MAP)

# freevgui: open-source VGUI1 from the engine tree, compiled into client.dll because Valve's vgui.lib is 32-bit only.
# The engine looks for GetVGUISupportAPI in the client module; INTERNAL_VGUI_SUPPORT makes freevgui export it. An
# OBJECT library keeps the linker from dropping those exports.
set(FREEVGUI_DIR "${ENGINE_DIR}/3rdparty/freevgui")
if(NOT EXISTS "${FREEVGUI_DIR}/vgui.h")
  message(FATAL_ERROR "freevgui not found in ${FREEVGUI_DIR}. Run scripts/fetch_deps.ps1 first or set ENGINE_DIR.")
endif()
# Without 07_freevgui_fixes.patch client.dll crashes while it is being loaded.
file(STRINGS "${FREEVGUI_DIR}/inputstream.cpp" _freevgui_patched REGEX "gc_openFile" LIMIT_COUNT 1)
if(NOT _freevgui_patched)
  message(FATAL_ERROR "freevgui is not patched. Run: python -I scripts/patches.py apply <engine dir>")
endif()

file(GLOB FREEVGUI_SRC CONFIGURE_DEPENDS
  "${FREEVGUI_DIR}/*.cpp"
  "${FREEVGUI_DIR}/controls/*.cpp"
  "${FREEVGUI_DIR}/platform/common/*.cpp"
  "${FREEVGUI_DIR}/platform/win32/*.cpp"
  "${FREEVGUI_DIR}/platform/xash3d-fwgs/*.cpp")
add_library(freevgui_obj OBJECT ${FREEVGUI_SRC})
target_include_directories(freevgui_obj BEFORE PRIVATE
  "${FREEVGUI_DIR}" "${ENGINE_DIR}/engine" "${ENGINE_DIR}/common" "${ENGINE_DIR}/public")
target_compile_definitions(freevgui_obj PRIVATE INTERNAL_VGUI_SUPPORT _CRT_SECURE_NO_WARNINGS NOMINMAX)
target_compile_options(freevgui_obj PRIVATE /W3 /EHsc)

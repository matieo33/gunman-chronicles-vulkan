# Writes a header with a short hash of the sources that both sides of a multiplayer game must share. The server compares
# it with the one of each player and says so if they differ. Run at every build; the header changes only with the hash.
# Usage: cmake -DSOURCE_DIR=<repository> -DOUTPUT=<header> -P build_id.cmake
file(GLOB_RECURSE files LIST_DIRECTORIES false RELATIVE "${SOURCE_DIR}"
  "${SOURCE_DIR}/src/*.cpp" "${SOURCE_DIR}/src/*.c" "${SOURCE_DIR}/src/*.h" "${SOURCE_DIR}/patches/engine/*.patch")
list(SORT files)
set(all "")
foreach(file IN LISTS files)
  file(SHA1 "${SOURCE_DIR}/${file}" hash)
  string(APPEND all "${file} ${hash}\n")
endforeach()
string(SHA1 id "${all}")
string(SUBSTRING "${id}" 0 8 id)
file(CONFIGURE OUTPUT "${OUTPUT}" CONTENT "#define GUNMAN_BUILD_ID \"@id@\"\n" @ONLY NEWLINE_STYLE UNIX)

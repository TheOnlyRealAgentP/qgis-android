# 64-bit Android, release only, shared libraries so both apps and Python load one copy of each.
set(VCPKG_TARGET_ARCHITECTURE arm64)
set(VCPKG_CRT_LINKAGE dynamic)
set(VCPKG_LIBRARY_LINKAGE dynamic)
# QField's Android build found these only work as static libraries.
if(PORT MATCHES "^(arrow|snappy|thrift|expat|libiconv|freexl|libspatialite|qhull|poppler)$")
    set(VCPKG_LIBRARY_LINKAGE static)
endif()
set(VCPKG_CMAKE_SYSTEM_NAME Android)
set(VCPKG_CMAKE_SYSTEM_VERSION 28)
set(VCPKG_BUILD_TYPE release)
set(VCPKG_MAKE_BUILD_TRIPLET "--host=aarch64-linux-android")
set(VCPKG_CMAKE_CONFIGURE_OPTIONS -DANDROID_ABI=arm64-v8a -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON)
set(VCPKG_C_FLAGS "-fstack-protector-strong")
set(VCPKG_CXX_FLAGS "-fstack-protector-strong")
# Google Play requires 16 KB page alignment.
set(VCPKG_LINKER_FLAGS "-Wl,-z,max-page-size=16384")

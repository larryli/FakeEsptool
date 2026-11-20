# CMakeLists.txt - Build configuration for tests
#
# Supported toolchains (same as the main project):
#   - MSVC (Visual Studio Build Tools)   : any CMake >= 3.20
#   - Pelles C (compiler id "PellesC")    : CMake >= 4.4.0 (native support added in 4.4)
#
# The toolchain is auto-detected; no extra flags are required to select it.
# This is a standalone project, so it uses its own build directory.
#
# MSVC (multi-config generator):
#   cmake -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded -B build_tests
#   cmake --build build_tests --config Release -j
#   cd build_tests && ctest
#
# Pelles C (single-config generator, CMake >= 4.4.0 + Ninja):
#   cmake -G Ninja -DCMAKE_BUILD_TYPE=Release -B build_tests
#   cmake --build build_tests
#   cd build_tests && ctest
#
# Note: CTest >= 4.4 does not accept -B/--test-dir; run ctest from the build dir.

cmake_minimum_required(VERSION 3.20)
project(FakeEsptoolTests C)

# Pelles C gained native CMake support in 4.4.0 (compiler id "PellesC").
if(CMAKE_C_COMPILER_ID STREQUAL "PellesC" AND CMAKE_VERSION VERSION_LESS 4.4.0)
    message(FATAL_ERROR "Pelles C builds require CMake >= 4.4.0 (found ${CMAKE_VERSION}).")
endif()

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)

# Test executable: test_deflate
add_executable(test_deflate
    test_deflate.c
    ../src/utils/deflate.c
    ../src/utils/mem.c
)

# Include directories
target_include_directories(test_deflate PRIVATE ../src)

# Compiler options
target_compile_options(test_deflate PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_deflate PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_slip
add_executable(test_slip
    test_slip.c
    ../src/fesptool/slip.c
)

# Include directories (stubs first to override real fesptool_hal.h)
target_include_directories(test_slip PRIVATE stubs ../src)

# Compiler options
target_compile_options(test_slip PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_slip PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_encrypt
add_executable(test_encrypt
    test_encrypt.c
    ../src/utils/encrypt.c
)

# Include directories
target_include_directories(test_encrypt PRIVATE ../src)

# Compiler options
target_compile_options(test_encrypt PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_encrypt PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_md5
add_executable(test_md5
    test_md5.c
    ../src/utils/md5.c
)

# Include directories
target_include_directories(test_md5 PRIVATE ../src)

# Compiler options
target_compile_options(test_md5 PRIVATE /utf-8)

# Link CryptoAPI
target_link_libraries(test_md5 PRIVATE advapi32)

# Preprocessor definitions
target_compile_definitions(test_md5 PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_flash
add_executable(test_flash
    test_flash.c
    ../src/fesptool/flash.c
    stubs/hal.c
)

# Include directories (stubs first to override real headers)
target_include_directories(test_flash PRIVATE stubs ../src)

# Compiler options
target_compile_options(test_flash PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_flash PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_chip
add_executable(test_chip
    test_chip.c
    ../src/fesptool/chip.c
    ../src/fesptool/efuse.c
    stubs/hal.c
)

# Include directories (stubs first to override real headers)
target_include_directories(test_chip PRIVATE stubs ../src)

# Compiler options
target_compile_options(test_chip PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_chip PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_efuse
add_executable(test_efuse
    test_efuse.c
    ../src/fesptool/chip.c
    ../src/fesptool/efuse.c
    stubs/hal.c
)

# Include directories (stubs first to override real headers)
target_include_directories(test_efuse PRIVATE stubs ../src)

# Compiler options
target_compile_options(test_efuse PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_efuse PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Test executable: test_esptool
add_executable(test_esptool
    test_esptool.c
    ../src/fesptool/esptool.c
    ../src/fesptool/stub_image.c
    ../src/fesptool/chip.c
    ../src/fesptool/efuse.c
    ../src/fesptool/flash.c
    ../src/fesptool/slip.c
    stubs/hal.c
)

# Include directories (stubs first to override real headers)
target_include_directories(test_esptool PRIVATE stubs ../src)

# Compiler options
target_compile_options(test_esptool PRIVATE /utf-8)

# Preprocessor definitions
target_compile_definitions(test_esptool PRIVATE
    UNICODE
    _UNICODE
    WIN32_LEAN_AND_MEAN
    _CRT_SECURE_NO_WARNINGS
)

# Enable testing
enable_testing()
add_test(NAME test_deflate COMMAND test_deflate)
add_test(NAME test_encrypt COMMAND test_encrypt)
add_test(NAME test_slip COMMAND test_slip)
add_test(NAME test_md5 COMMAND test_md5)
add_test(NAME test_flash COMMAND test_flash)
add_test(NAME test_chip COMMAND test_chip)
add_test(NAME test_efuse COMMAND test_efuse)
add_test(NAME test_esptool COMMAND test_esptool)

# --- Toolchain specific settings -------------------------------------------

set(TEST_TARGETS
    test_deflate
    test_slip
    test_encrypt
    test_md5
    test_flash
    test_chip
    test_efuse
    test_esptool
)

if(MSVC)
    message(STATUS "Test toolchain: MSVC (${CMAKE_C_COMPILER_VERSION})")
elseif(CMAKE_C_COMPILER_ID STREQUAL "PellesC")
    # Pelles C: explicitly link the system import libraries the tests need.
    # (MSVC links kernel32/user32/gdi32 implicitly; Pelles C does not.)
    foreach(t ${TEST_TARGETS})
        target_link_libraries(${t} PRIVATE
            kernel32
            user32
            gdi32
            advapi32
            uuid
        )
    endforeach()
    message(STATUS "Test toolchain: Pelles C (${CMAKE_C_COMPILER_VERSION})")
else()
    message(WARNING "Unsupported toolchain (${CMAKE_C_COMPILER_ID}); build may fail.")
endif()

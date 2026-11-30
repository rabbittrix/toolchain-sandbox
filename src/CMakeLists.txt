cmake_minimum_required(VERSION 3.16)

project(TcsToolchain VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if(UNIX AND NOT APPLE)
    set(CMAKE_INSTALL_RPATH "\$ORIGIN/../lib")
elseif(APPLE)
    set(CMAKE_INSTALL_RPATH "@loader_path/../lib")
endif()

set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/bin)
set(CMAKE_LIBRARY_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)
set(CMAKE_ARCHIVE_OUTPUT_DIRECTORY ${CMAKE_BINARY_DIR}/lib)

get_filename_component(TCS_REPO_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/.." ABSOLUTE)

function(tcs_warnings target)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive- /utf-8)
    else()
        target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic)
    endif()
endfunction()

configure_file(
    ${CMAKE_CURRENT_SOURCE_DIR}/common/version.hpp.in
    ${CMAKE_CURRENT_BINARY_DIR}/common/version.hpp
    @ONLY
)

add_library(tcs_format STATIC common/format.cpp)
target_include_directories(tcs_format PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/common>
    $<BUILD_INTERFACE:${CMAKE_CURRENT_BINARY_DIR}/common>
)
tcs_warnings(tcs_format)

add_subdirectory(compiler)
add_subdirectory(runtime)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

install(TARGETS tcs_compiler tcs_run
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
)
install(TARGETS tcs_runtime tcs_runtime_shared tcs_format
    EXPORT TcsTargets
    RUNTIME DESTINATION ${CMAKE_INSTALL_BINDIR}
    LIBRARY DESTINATION ${CMAKE_INSTALL_LIBDIR}
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR}
)
install(DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/include/tcs
    DESTINATION ${CMAKE_INSTALL_INCLUDEDIR}
)

configure_package_config_file(
    ${CMAKE_CURRENT_SOURCE_DIR}/TcsConfig.cmake.in
    ${CMAKE_CURRENT_BINARY_DIR}/TcsConfig.cmake
    INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/TCS
)
write_basic_package_version_file(
    ${CMAKE_CURRENT_BINARY_DIR}/TcsConfigVersion.cmake
    VERSION ${PROJECT_VERSION}
    COMPATIBILITY SameMajorVersion
)
install(FILES
    ${CMAKE_CURRENT_BINARY_DIR}/TcsConfig.cmake
    ${CMAKE_CURRENT_BINARY_DIR}/TcsConfigVersion.cmake
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/TCS
)
install(EXPORT TcsTargets
    NAMESPACE tcs::
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/TCS
)

enable_testing()
add_test(NAME roundtrip COMMAND $<TARGET_FILE:tcs_roundtrip>)
add_test(NAME shared_smoke COMMAND $<TARGET_FILE:tcs_shared_smoke>)

find_package(Python3 COMPONENTS Interpreter QUIET)
if(Python3_FOUND)
    add_test(
        NAME regression
        COMMAND ${Python3_EXECUTABLE}
                ${TCS_REPO_ROOT}/tests/regression/run_regression.py
                --compiler $<TARGET_FILE:tcs_compiler>
        WORKING_DIRECTORY ${TCS_REPO_ROOT}
    )
endif()

set(CPACK_PACKAGE_NAME "tcs-toolchain")
set(CPACK_PACKAGE_VENDOR "TCS Sandbox")
set(CPACK_PACKAGE_DESCRIPTION_SUMMARY "Training sandbox for an AI compiler toolchain")
set(CPACK_PACKAGE_VERSION ${PROJECT_VERSION})
set(CPACK_RESOURCE_FILE_LICENSE "${TCS_REPO_ROOT}/LICENSE")
set(CPACK_RESOURCE_FILE_README "${TCS_REPO_ROOT}/README.md")
set(CPACK_GENERATOR "TGZ;DEB")
set(CPACK_DEBIAN_PACKAGE_MAINTAINER "TCS Release Engineering <release@tcs.example>")
set(CPACK_DEBIAN_PACKAGE_SECTION "devel")
set(CPACK_PACKAGE_CONTACT "release@tcs.example")
set(CPACK_RPM_PACKAGE_LICENSE "MIT")
set(CPACK_RPM_PACKAGE_DESCRIPTION "Training sandbox for an AI compiler toolchain")
set(CPACK_PACKAGE_DIRECTORY "${CMAKE_BINARY_DIR}")
set(CPACK_PACKAGE_FILE_NAME
    "${CPACK_PACKAGE_NAME}-${PROJECT_VERSION}-${CMAKE_SYSTEM_NAME}")
include(CPack)

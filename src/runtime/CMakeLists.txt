set(TCS_RUNTIME_SOURCES runtime.cpp)

add_library(tcs_runtime STATIC ${TCS_RUNTIME_SOURCES})
target_include_directories(tcs_runtime PUBLIC
    $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)
target_link_libraries(tcs_runtime PUBLIC tcs_format)
tcs_warnings(tcs_runtime)

add_library(tcs_runtime_shared SHARED ${TCS_RUNTIME_SOURCES})
set_target_properties(tcs_runtime_shared PROPERTIES
    OUTPUT_NAME tcs_runtime
    ARCHIVE_OUTPUT_NAME tcs_runtime_shared
)
target_include_directories(tcs_runtime_shared PUBLIC
    $<BUILD_INTERFACE:${CMAKE_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)
target_compile_definitions(tcs_runtime_shared
    PRIVATE TCS_RUNTIME_BUILD TCS_RUNTIME_SHARED
    INTERFACE TCS_RUNTIME_SHARED
)
target_link_libraries(tcs_runtime_shared PRIVATE tcs_format)
tcs_warnings(tcs_runtime_shared)

add_executable(tcs_run tcs_run.cpp)
set_target_properties(tcs_run PROPERTIES OUTPUT_NAME tcs-run)
target_link_libraries(tcs_run PRIVATE tcs_runtime)
tcs_warnings(tcs_run)

add_executable(tcs_roundtrip ${CMAKE_SOURCE_DIR}/tests/roundtrip.cpp)
target_link_libraries(tcs_roundtrip PRIVATE tcs_runtime)
tcs_warnings(tcs_roundtrip)

add_executable(tcs_shared_smoke ${CMAKE_SOURCE_DIR}/tests/shared_smoke.cpp)
target_link_libraries(tcs_shared_smoke PRIVATE tcs_runtime_shared)
set_target_properties(tcs_shared_smoke PROPERTIES
    BUILD_RPATH "$<TARGET_FILE_DIR:tcs_runtime_shared>"
)
tcs_warnings(tcs_shared_smoke)
